# Testing an HMAC Custom Authentication Filter in Spring Security

## 1. Why Must a Custom Authentication Filter Be Tested?

A B2B system using HTTP request authentication with HMAC may receive requests such as:

```http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-test-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex characters>

{"paymentId":"P-42","amount":90000,"currency":"VND"}
```

Client and server use a provisioned **shared secret** to generate and verify `HmacSHA256` over a **canonical request** composed of method, URI, signed headers, and SHA-256 body. The server also validates an `ACTIVE` credential, audience/route, timestamp, and nonce to prevent replay. Once all checks pass, the **custom authentication filter** must place the **verified principal** into Spring Security's Context; `AuthorizationFilter` and the business layer check permissions separately.

Bugs in a custom filter do not merely reject valid requests. Several bugs are especially dangerous:

- Requests with a **wrong MAC** still get marked `authenticated=true`.
- A spoofed `X-Key-Id` header is used directly as the principal prior to verification.
- Two `X-Key-Id` headers are interpreted differently by the gateway and backend (header confusion).
- The body hashed for HMAC **differs** from the body passed to the controller.
- A valid nonce is accepted **twice** under concurrent load or across two JVMs.
- The filter is registered twice, causing valid requests to be rejected as replays or run out of order.
- Credential/nonce store outages are treated as authentication success, creating an auth bypass during incidents.
- An authenticated request lacking permissions still reaches the business handler.

This lesson, **Testing the custom filter**, belongs to the **Custom authentication filter** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers designing HTTP request authentication using **HMAC with shared secrets**, canonical requests containing method, URI, headers, or body per a signing contract; verifying MACs, resisting replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and **distinguishing authentication from authorization**. Testing must therefore span **crypto → HTTP adapter → Spring Security chain → business boundary → gateway/distributed state**, rather than stopping at a single HMAC unit test.

**Example scope:** Java 17+, Spring Boot 3.x, Spring Security 6.x, and **Servlet/MVC** (`jakarta.servlet` API). WebFlux uses `WebFilter`/`SecurityWebFilterChain`; do not copy `OncePerRequestFilter` directly onto a reactive stack. This lesson provides **test fixtures and snippets** for an illustrative HMAC profile, without claiming Spring Security ships a built-in HTTP HMAC protocol.

### Expected Learning Outcomes

Learners will be able to:

1. Design a **test pyramid** separating canonicalization/JCA bugs, verifier logic, Servlet adapters, filter chains, and end-to-end proxies.
2. Build **byte-for-byte golden fixtures**, sign requests using **test-only** secrets, and verify method/URI/headers/body/encoding.
3. Use **JUnit 5 + Mockito + MockMvc + spring-security-test** to verify the filter creates `Authentication` only after all conditions pass.
4. Test `401` authentication failures, `403` authorization failures, `400` malformed requests, `413` oversized bodies, `503` dependency outages, and 429 throttling policies.
5. Test timestamp/nonce boundaries, **atomic claims**, replays, key rotation, inactive keys, thread contexts, and filter registration.
6. Test body buffering, header duplication, proxy rewrites, network retries, multi-instance deployments, and failure injection without using production secrets.

## 2. What Does "Correct" Mean? Define Invariants Before Writing Tests

A strong test suite starts from **security invariants**, not from writing `assertEquals(200, response.status)`.

| Invariant | What Tests Must Prove |
| --- | --- |
| **No identity from untrusted data** | Self-declared `X-Key-Id`, `X-Client-Id`, or `X-Verified-Principal` headers are never enough to build an authenticated principal. |
| **Exact credential lookup** | One Key ID selects **one** shared secret; never scan all keys or fall back to a default secret. |
| **MAC binds exact bytes** | Changing method, URI, signed headers, body, or Key ID while keeping the signature is rejected. |
| **Credential lifecycle** | Valid MAC for a `SUSPENDED`/`REVOKED`/`EXPIRED` key still fails authentication. |
| **Freshness** | Timestamps outside the UTC window are rejected even when the MAC is valid. |
| **Anti-replay** | One `(immutableCredentialId, nonce)` is atomically claimed at most once within TTL. |
| **Proper SecurityContext lifecycle** | Authenticated principal is set only on PASS; never leaks across requests/threads/dispatches. |
| **Separate authorization** | A verified principal with a valid MAC lacking `payments:write` or merchant permissions is blocked. |
| **Body integrity to controller** | Handler reads the exact body snapshot hashed by the verifier, never different bytes or an empty stream. |
| **No bypass on dependency outage** | Credential registry, crypto provider, or replay cache errors fail closed without calling handlers. |
| **Single filter execution path** | Filter is not auto-registered outside `SecurityFilterChain` and does not claim nonces twice. |
| **Proxy preserves contract** | Gateway/container align on method, logical target, signed header values, and body; disagreements reject. |

### Which Test Layers Verify Which Invariants?

```mermaid
flowchart TD
    G["Golden byte fixtures (JCA + canonicalization)"] --> V["Verifier unit tests (key/state/time/nonce)"]
    V --> F["Filter unit tests (body + context + failure path)"]
    F --> M["MockMvc + Spring SecurityFilterChain integration"]
    M --> P["Real HTTP + proxy/gateway contract tests"]
    P --> D["Multi-node / region / chaos / load tests"]
```

| Test Layer | Speed & Isolation | Detects | Cannot Replace |
| --- | --- | --- | --- |
| **JCA/canonical unit** | Very fast, no Spring context. | Encoding/hex, LF delimiters, body digest, signed field ordering, constant-time comparator usage. | HTTP parser, filter ordering. |
| **Verifier unit** | Fast with fake clock/registry/replay store. | Unknown/revoked keys, bad MAC, timestamp/nonce boundaries, fail closed. | `SecurityContextHolder`, controller body, proxies. |
| **Filter unit** | Mock servlet request/filter chain. | Body wrapper, status mapping, context set/clear, chain invocation count. | Full Spring Security authorization chain. |
| **MockMvc integration** | Spring MVC + security filters, no real HTTP sockets. | 401/403, matchers, `Authentication`, controller reads, filter ordering. | Raw HTTP framing and proxy-specific normalization. |
| **Real network + gateway** | Slower, staging/test environment. | HTTP/1.1↔2, raw duplicate fields, URI rewrites, compression, trusted forwarded headers. | Cross-region exact-once if single-node. |
| **Distributed chaos/load** | Simulates outages/concurrency. | Atomic nonce claims across nodes, revocation propagation, store failover, resource exhaustion. | Golden crypto correctness if unit tests are skipped. |

Do not mock `HmacVerifier.verify() = success` across **all** tests: that misses canonicalization, MAC, replay, and state bugs. Conversely, you do not need a real proxy for every timestamp boundary variant; pick the cheapest layer that **genuinely verifies the invariant**.

## 3. Test HMAC Profile: Byte-for-Byte Contract

For reproducible examples, this document uses a **lesson-defined** profile named `hmac-test-v1`. This is **not** a standard HTTP authentication scheme or a format built into Spring Security.

| Component | Illustrative V1 Contract |
| --- | --- |
| Method | `POST` only (uppercase). |
| Raw target | `/api/payments` only, **no query** in V1. |
| Trusted audience | `https://api.example.test` from trusted config/ingress, **never from caller-supplied Host**. |
| Body | Exact UTF-8 JSON bytes, 1 MiB cap, no `Content-Encoding`. |
| Content-Type | Exact `application/json`; never auto-append `charset`. |
| Key ID | `kid_` + 22 canonical Base64URL no-padding chars from 16 random bytes; **case-sensitive value**. |
| Signature version | `hmac-test-v1` bound to `HmacSHA256` and exact canonical contract. |
| Timestamp | ISO-8601 UTC `YYYY-MM-DDTHH:mm:ssZ`, 1-second resolution; **inclusive** `now-300s <= issuedAt <= now+30s`. |
| Nonce | 24 CSPRNG bytes, 32-char Base64URL no-padding, fresh per HTTP attempt. |
| Signature | Full 32-byte HMAC-SHA256, encoded as 64 lowercase hex chars. |
| HTTP signed fields | Exactly one `Content-Type`, `Idempotency-Key`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, `X-Signature`; header names case-insensitive. |
| Idempotency-Key | Canonical lowercase UUID v4, signed; preserved across retries for the same logical payment. |
| Canonical framing | UTF-8 lines below, LF `0A` separated, **no trailing LF**; lowercase hex body digest. |

```text
HMAC-TEST-V1
POST
https://api.example.test
/api/payments
content-type:application/json
idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-test-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(exactBodyBytes))>
```

Values `kid_A...`, nonce `AAAA...`, and the last line are **placeholders** explaining the format, **not production-entropy fixtures**. Real tests must replace the body digest with **64 hex chars of SHA-256** of the actual body and use **test-only secrets**.

A request signed for `POST /api/payments` that a gateway rewrites to `POST /internal/payments` must **fail** unless the backend implements trusted logical-target normalization under the contract. Never "fix" this by dropping the path from the MAC; that weakens request binding.

### Credential State and Quotas Are Completely Separate

After parsing/canonicalizing, the verifier resolves `Key ID → Credential` server-side. Authentication passes only if:

```text
credential exists AND ACTIVE and valid at serverNow
AND credential audience/route/profile allowed
AND HMAC-SHA256(secret, canonicalRequestBytes) matches
AND timestamp within freshness window
AND nonce atomic claim succeeds
```

Quotas/rate limits may run post-authentication keyed by `verifiedClientId`; a rate-limited request gets `429` yet may still have claimed its nonce. Authorization based on authorities/resources must **never bleed into MAC check results**. Tests must distinguish **unauthenticated** failures from **authenticated but unauthorized** denials.

## 4. Test Fixtures: Generating Reproducible Signed HTTP Attempts

Avoid writing tests that accidentally sign with the **exact implementation under test** and then treat matching ends as proof the protocol is right. To prevent **common-mode bugs**, use:

- An **independent test signer** implementing the published contract.
- **Golden vectors** containing canonical bytes/hex, body digests, and expected MACs from an independently verified implementation.
- A **fake UTC Clock** pinned to fixed timestamps without calling `Thread.sleep`.
- **Test secrets** generated/fixed exclusively for tests; never pull from production vaults, shared staging, or live secrets.
- Test data builders that mutate **precisely one component**, e.g., signing body A while sending body B.

### 4.1 Simple Signed Request Generator in Java 17

The example below is self-contained at **JDK-only** level for a test source set, **not a server verifier**. To test the HMAC server, feed its outputs into the HTTP adapter/`MockMvc` without calling the server's canonicalizer to compute expected MACs.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestTestSigner {
    private static final HexFormat HEX = HexFormat.of();
    private static final String PROFILE = "hmac-test-v1";
    private static final String TARGET = "/api/payments";
    private static final String AUDIENCE = "https://api.example.test";

    public record SignedAttempt(
            String method, String target,
            Map<String, String> headers,
            byte[] body, byte[] canonicalBytes) {
        public SignedAttempt {
            headers = Map.copyOf(headers);
            body = body.clone();
            canonicalBytes = canonicalBytes.clone();
        }
        @Override public byte[] body() { return body.clone(); }
        @Override public byte[] canonicalBytes() {
            return canonicalBytes.clone();
        }
    }

    public static SignedAttempt sign(
            String keyId, byte[] secret, byte[] body,
            String idempotencyKey, Instant issuedAt, String nonce)
            throws GeneralSecurityException {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(secret);
        Objects.requireNonNull(body);
        Objects.requireNonNull(idempotencyKey);
        Objects.requireNonNull(issuedAt);
        Objects.requireNonNull(nonce);

        String timestamp = issuedAt
                .truncatedTo(ChronoUnit.SECONDS).toString();
        String digest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                "HMAC-TEST-V1",
                "POST",
                AUDIENCE,
                TARGET,
                "content-type:application/json",
                "idempotency-key:" + idempotencyKey,
                "x-key-id:" + keyId,
                "x-signature-version:" + PROFILE,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                digest);
        byte[] canonicalBytes = canonical.getBytes(
                StandardCharsets.UTF_8);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String signature = HEX.formatHex(
                mac.doFinal(canonicalBytes));

        Map<String, String> headers = new LinkedHashMap<>();
        headers.put("Content-Type", "application/json");
        headers.put("Idempotency-Key", idempotencyKey);
        headers.put("X-Key-Id", keyId);
        headers.put("X-Signature-Version", PROFILE);
        headers.put("X-Timestamp", timestamp);
        headers.put("X-Nonce", nonce);
        headers.put("X-Signature", signature);
        return new SignedAttempt(
                "POST", TARGET, headers, body, canonicalBytes);
    }

    public static String randomKeyId(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return "kid_" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);
    }

    public static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[24];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);
    }
}
```

In unit tests, fix `issuedAt = Instant.parse("2026-11-28T10:00:00Z")` and pass a **fixed 24-byte fixture** `nonce` so golden vectors reproduce deterministically; in real client runtime, `newNonce(SecureRandom)` must generate a fresh nonce per attempt. **Never use all-`A` nonces in production** just because test fixtures look readable.

### 4.2 HMAC-SHA256 JCA Primitive Test with Published Vector

Before debugging HTTP, verify `Mac` calls against a known vector from **RFC 4231**, test case 1:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class JcaHmacSha256Test {
    @Test void matchesRfc4231Case1() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] data = "Hi There"
                .getBytes(StandardCharsets.US_ASCII);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        String actual = HexFormat.of().formatHex(
                mac.doFinal(data));

        assertEquals(
                "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376"
                        + "c2e32cff7",
                actual);
    }
}
```

This vector tests the **primitive**, **not** HTTP canonicalization or credential validity. Write separate tests comparing `canonicalBytes` against independently computed canonical strings/hex: LF not CRLF, no trailing LF, signed headers in exact order, and body hash over **bytes** rather than JSON objects. Use `HexFormat.of().formatHex(canonicalBytes)` for diagnostics on non-sensitive test payloads; never enable hexdumps of production bodies.

### 4.3 "One Mutation, One Invariant" Testing

Alter **precisely one** part of a signed request while keeping the old signature:

| Post-Signing Mutation | Expected MAC | Why |
| --- | --- | --- |
| Body `amount:90000` to `amount:90001`. | FAIL | SHA-256 of body differs. |
| Method `POST` to `PUT`. | FAIL | Method is inside canonical string. |
| Path `/api/payments` to `/api/payments/`. | FAIL | Raw target is inside canonical string. |
| `Idempotency-Key` changed to another UUID. | FAIL | Business header is signed. |
| `X-Key-Id` A changed to B. | FAIL or credential lookup rejects | Key ID is signed and secret differs. |
| `X-Timestamp` incremented by one second, keeping MAC. | FAIL | Timestamp is signed. |
| `X-Nonce` one character altered, keeping MAC. | FAIL | Nonce is signed. |
| `Content-Type` appends `charset=UTF-8`. | Malformed/FAIL | V1 supports exact value only. |
| Changing only **header name** casing, keeping value. | May PASS | Field names are case-insensitive; canonical uses lowercase names. |
| Reordering non-duplicate header field lines. | May PASS | Canonical enforces fixed order per profile. |

**Never equate** "rejected" with "MAC mismatch": if a signed request has a valid MAC yet an out-of-profile path, the server can reject early at parser/route policy **before** computing the MAC. Tests must verify the **actual gate** rather than concluding cryptography was tested based on a generic HTTP 401.

## 5. Designing Test Seams: Decoupling the Filter from Cryptography

To make the custom filter easy to test, split responsibilities:

```text
HmacAuthenticationFilter
    |
    +-- Request adapter: bounded body + strict headers
    |
    +-- RequestAuthenticator.authenticate(snapshot)
             |
             +-- Canonicalizer + HmacSHA256
             +-- CredentialRegistry lookup + lifecycle
             +-- Timestamp policy (Clock)
             +-- NonceStore atomic claim
    |
    +-- SecurityContext / AuthenticationEntryPoint
```

In filter tests, replace `RequestAuthenticator` with a **test double** to observe SecurityContext setup, downstream call counts, response mapping, and the body wrapper. In verifier tests, use fake registry/clock/replay store to prove MAC/time/nonce/state logic. In Spring integration tests, use the **real verifier + test-only credentials** for happy paths and tampering—mocking success everywhere leaves the protocol untested.

Condensed contract example:

```java
public interface RequestAuthenticator {
    VerifiedIdentity authenticate(
            String method, String rawTarget,
            java.util.Map<String, String> signedFields,
            byte[] body)
            throws BadHmacCredentials,
                   MalformedSignedRequest,
                   AuthDependencyUnavailable;
}

public record VerifiedIdentity(
        String clientId,
        String principalId,
        String immutableCredentialId,
        java.util.Set<String> authorities) {}

public class BadHmacCredentials extends Exception {}
public class MalformedSignedRequest extends Exception {}
public class AuthDependencyUnavailable extends Exception {}
```

These classes serve as **test-seam contract illustrations**; place them in appropriate files/packages in real code. `VerifiedIdentity` is constructed **post-verification**, never copied verbatim from a caller-sent `X-Verified-Principal`. The test code below uses a compact yet runnable filter structure matching this seam.

## 6. Minimal Servlet Custom Filter for Testing

A test is meaningful only when **it is clear what the filter owns**. The code below illustrates `HmacRequestFilter` for an **HMAC-only Servlet chain**. It:

1. Runs only on `/api/payments`, rejecting methods other than `POST`.
2. Reads up to `1 MiB + 1` bytes to detect oversized bodies and constructs a replayable wrapper.
3. Rejects missing/duplicate/invalid signed headers at the HTTP adapter layer.
4. Calls `RequestAuthenticator` (stubbed in filter unit tests and backed by a **real HMAC verifier** in the security integration suite).
5. Constructs `Authentication` from verified identity, places it into `SecurityContextHolder`, and forwards the **wrapped request** to the controller.
6. Distinguishes 400/401/413/503 errors; clears context to prevent leaks.

This is a **practice component**, not a full production HMAC verifier: MAC computation, clock/nonce checks, and registry lookup live behind the interface. The sample supports **synchronous Servlet I/O** only and cannot recover raw proxy bytes already lost before the Servlet boundary.

```java
package example.hmac;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Enumeration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class HmacRequestFilter extends OncePerRequestFilter {
    static final String PATH = "/api/payments";
    static final int MAX_BODY = 1_048_576;
    static final List<String> REQUIRED_HEADERS = List.of(
            "Content-Type", "Idempotency-Key",
            "X-Key-Id", "X-Signature-Version",
            "X-Timestamp", "X-Nonce", "X-Signature");

    private final RequestAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    public HmacRequestFilter(
            RequestAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override protected boolean shouldNotFilter(
            HttpServletRequest request) {
        // Demo assumes empty Servlet context path; other routes
        // must be protected by appropriate security matchers/chains.
        return !PATH.equals(request.getRequestURI());
    }

    private static String exactlyOne(
            HttpServletRequest request, String name)
            throws MalformedSignedRequest {
        Enumeration<String> values = request.getHeaders(name);
        if (values == null || !values.hasMoreElements()) {
            throw new MalformedSignedRequest();
        }
        String raw = values.nextElement();
        if (raw == null || values.hasMoreElements()) {
            throw new MalformedSignedRequest();
        }
        // Reject CR/LF/control before trimming: String.trim() can
        // accidentally erase evidence of an ambiguous header value.
        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if ((ch < 0x20 && ch != '\t') || ch > 0x7e) {
                throw new MalformedSignedRequest();
            }
        }
        int begin = 0, end = raw.length();
        while (begin < end && (raw.charAt(begin) == ' '
                || raw.charAt(begin) == '\t')) begin++;
        while (end > begin && (raw.charAt(end - 1) == ' '
                || raw.charAt(end - 1) == '\t')) end--;
        String value = raw.substring(begin, end);
        if (value.isEmpty() || value.length() > 512) {
            throw new MalformedSignedRequest();
        }
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (ch < 0x21 || ch > 0x7e || ch == ',') {
                throw new MalformedSignedRequest();
            }
        }
        return value;
    }

    private static Map<String, String> signedFields(
            HttpServletRequest request)
            throws MalformedSignedRequest {
        Map<String, String> result = new LinkedHashMap<>();
        for (String name : REQUIRED_HEADERS) {
            result.put(name.toLowerCase(java.util.Locale.ROOT),
                    exactlyOne(request, name));
        }
        return Map.copyOf(result);
    }

    private static final class RepeatableBody
            extends HttpServletRequestWrapper {
        private final byte[] bytes;

        RepeatableBody(HttpServletRequest request)
                throws IOException {
            super(request);
            byte[] candidate = request.getInputStream()
                    .readNBytes(MAX_BODY + 1);
            if (candidate.length > MAX_BODY) {
                throw new BodyTooLarge();
            }
            bytes = candidate;
        }

        byte[] body() { return bytes.clone(); }

        @Override public ServletInputStream getInputStream() {
            ByteArrayInputStream stream =
                    new ByteArrayInputStream(bytes);
            return new ServletInputStream() {
                @Override public int read() {
                    return stream.read();
                }
                @Override public boolean isFinished() {
                    return stream.available() == 0;
                }
                @Override public boolean isReady() {
                    return true;
                }
                @Override public void setReadListener(
                        ReadListener readListener) {
                    throw new UnsupportedOperationException(
                            "Synchronous demo only");
                }
            };
        }

        @Override public BufferedReader getReader() {
            return new BufferedReader(new InputStreamReader(
                    getInputStream(), StandardCharsets.UTF_8));
        }
    }

    private static final class BodyTooLarge
            extends IOException {}

    @Override protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        // HMAC-only chain: do not inherit principal from another request.
        SecurityContextHolder.clearContext();

        if (!"POST".equals(request.getMethod())) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }
        if (request.getQueryString() != null
                || request.getHeader("Content-Encoding") != null) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }
        if (request.getContentLengthLong() > MAX_BODY) {
            response.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }

        final RepeatableBody wrapped;
        try {
            wrapped = new RepeatableBody(request);
        } catch (BodyTooLarge tooLarge) {
            response.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }
        if (wrapped.body().length == 0) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        final VerifiedIdentity verified;
        try {
            verified = authenticator.authenticate(
                    wrapped.getMethod(), wrapped.getRequestURI(),
                    signedFields(wrapped), wrapped.body());
        } catch (MalformedSignedRequest malformed) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        } catch (BadHmacCredentials rejected) {
            entryPoint.commence(wrapped, response,
                    new BadCredentialsException("Invalid HMAC"));
            return;
        } catch (AuthDependencyUnavailable unavailable) {
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        // Verifier must never return null as success.
        if (verified == null || verified.principalId() == null
                || verified.authorities() == null) {
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }
        List<SimpleGrantedAuthority> authorities =
                verified.authorities().stream()
                        .map(SimpleGrantedAuthority::new).toList();
        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        verified, null, authorities);
        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(wrapped, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

### Notes on Demo Code Boundaries

- `exactlyOne` is a **strict adapter for ASCII V1 profile**: it trims outer whitespace and forbids commas inside signed fields because V1 uses no list values. It **does not prove** upstream did not merge two raw HTTP field lines before the Servlet API saw them; the gateway must reject ambiguity early.
- `RepeatableBody` intentionally omits asynchronous servlet reading, multipart, or streaming. Production must reject ambiguous framing and verify `MAX_BODY + 1` on actual bytes rather than trusting `Content-Length` alone.
- `shouldNotFilter` skipping other routes **does not mean they are permitted**; another `SecurityFilterChain` or deny-all matcher must protect remaining routes.
- `SecurityContextHolder.clearContext()` at the start of the filter fits an **HMAC-only chain** assumption; when supporting multiple authentication schemes in one chain, define explicit authentication precedence rather than wiping context from another valid scheme.
- `BadHmacCredentials`, `MalformedSignedRequest`, `AuthDependencyUnavailable`, and `VerifiedIdentity` are test-seam contracts from Section 5; when moving to a project, place each `public` top-level type in its proper Java file.
- This Spring Security filter never invents roles: `verified.authorities()` **must** come from credential/server policy post-verification, never from an HTTP caller's `X-Authorities` header.

### Why Must the Filter Never Be Auto-Registered Twice?

When `HmacRequestFilter` is annotated `@Component` or exposed as a Servlet `Filter` bean, Spring Boot can **auto-register** it in the Servlet container outside `FilterChainProxy`. If the same instance is also added via `http.addFilterBefore(...)`, a signed request can pass through two filter layers, reading the body differently, claiming the nonce twice, or overwriting the security context.

**Simplest fix:** instantiate the filter via `new HmacRequestFilter(...)` **inside the `SecurityFilterChain` config** and do not register it as a global Servlet filter. If a filter bean is needed, configure `FilterRegistrationBean#setEnabled(false)` to disable servlet auto-registration. Tests must detect actual filter invocation counts.

## 7. Direct Unit Tests on the Filter: Body, SecurityContext, and Chain Invocation Count

At this layer, we **do not use a real HMAC verifier**: focus on the Servlet filter's own responsibilities. Unit tests use `MockHttpServletRequest`, `MockHttpServletResponse`, a fake `RequestAuthenticator`, and an observed `FilterChain`. When the fake returns a verified identity, the filter must:

- Place principal and authorities **from the fake verified result** into `SecurityContext`.
- Pass the wrapper downstream whose body **matches the exact bytes** passed to the authenticator.
- Call downstream **exactly once**.
- Clear context **after the chain finishes**, even when downstream throws.
- Never store raw secrets inside `Authentication.getCredentials()`.

### JUnit 5: Successfully Authenticated Request

```java
package example.hmac;

import jakarta.servlet.FilterChain;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class HmacRequestFilterUnitTest {
    private static final byte[] BODY = (
            "{\"paymentId\":\"P-42\",\"amount\":90000}")
            .getBytes(StandardCharsets.UTF_8);

    private static MockHttpServletRequest request(byte[] body) {
        MockHttpServletRequest req =
                new MockHttpServletRequest("POST", "/api/payments");
        req.setContent(body);
        req.addHeader("Content-Type", "application/json");
        req.addHeader("Idempotency-Key",
                "550e8400-e29b-41d4-a716-446655440000");
        req.addHeader("X-Key-Id", "kid_test-only");
        req.addHeader("X-Signature-Version", "hmac-test-v1");
        req.addHeader("X-Timestamp", "2026-11-28T10:00:00Z");
        req.addHeader("X-Nonce", "test-only-nonce");
        req.addHeader("X-Signature", "test-only-signature");
        return req;
    }

    private static final AuthenticationEntryPoint UNAUTHORIZED =
            (req, response, error) -> response.sendError(401);

    @Test void setsAndClearsSecurityContextAndReplaysBody()
            throws Exception {
        AtomicInteger authentications = new AtomicInteger();
        AtomicInteger downstreamCalls = new AtomicInteger();
        RequestAuthenticator fake =
                (method, target, signedFields, body) -> {
                    authentications.incrementAndGet();
                    assertEquals("POST", method);
                    assertEquals("/api/payments", target);
                    assertEquals("kid_test-only",
                            signedFields.get("x-key-id"));
                    assertArrayEquals(BODY, body);
                    return new VerifiedIdentity(
                            "integration-a", "merchant-a", "cred-test",
                            Set.of("payments:write"));
                };

        HmacRequestFilter filter =
                new HmacRequestFilter(fake, UNAUTHORIZED);
        MockHttpServletResponse response =
                new MockHttpServletResponse();
        FilterChain downstream = (req, resp) -> {
            downstreamCalls.incrementAndGet();
            Authentication auth = SecurityContextHolder
                    .getContext().getAuthentication();
            assertNotNull(auth);
            assertTrue(auth.isAuthenticated());
            assertEquals("merchant-a",
                    ((VerifiedIdentity) auth.getPrincipal())
                            .principalId());
            assertNull(auth.getCredentials());
            assertTrue(auth.getAuthorities().stream()
                    .anyMatch(a ->
                            "payments:write".equals(a.getAuthority())));
            assertArrayEquals(BODY,
                    req.getInputStream().readAllBytes());
        };

        filter.doFilter(request(BODY), response, downstream);
        assertEquals(1, authentications.get());
        assertEquals(1, downstreamCalls.get());
        assertNull(SecurityContextHolder
                .getContext().getAuthentication());
    }

    @Test void invalidHmacNeverRunsBusinessChain()
            throws Exception {
        AtomicInteger invoked = new AtomicInteger();
        RequestAuthenticator alwaysRejects =
                (method, target, fields, body) -> {
                    throw new BadHmacCredentials();
                };
        HmacRequestFilter filter =
                new HmacRequestFilter(alwaysRejects, UNAUTHORIZED);
        MockHttpServletResponse response =
                new MockHttpServletResponse();
        filter.doFilter(request(BODY), response,
                (req, resp) -> invoked.incrementAndGet());

        assertEquals(401, response.getStatus());
        assertEquals(0, invoked.get());
        assertNull(SecurityContextHolder
                .getContext().getAuthentication());
    }

    @Test void duplicateSignedHeaderFailsBeforeVerifier()
            throws Exception {
        AtomicInteger authentications = new AtomicInteger();
        RequestAuthenticator fake = (m, t, f, b) -> {
            authentications.incrementAndGet();
            return new VerifiedIdentity(
                    "a", "a", "cred-test", Set.of());
        };
        MockHttpServletRequest req = request(BODY);
        req.addHeader("x-key-id", "kid_other");
        MockHttpServletResponse response =
                new MockHttpServletResponse();

        new HmacRequestFilter(fake, UNAUTHORIZED)
                .doFilter(req, response, (r, s) ->
                        fail("Chain should not be called"));
        assertEquals(400, response.getStatus());
        assertEquals(0, authentications.get());
    }

    @Test void bodyLimitRejectsOversizeBeforeAuthentication()
            throws Exception {
        byte[] large = new byte[HmacRequestFilter.MAX_BODY + 1];
        MockHttpServletRequest req = request(large);
        MockHttpServletResponse response =
                new MockHttpServletResponse();

        new HmacRequestFilter(
                (m, t, f, b) -> {
                    fail("Oversize must not reach verifier");
                    return null;
                }, UNAUTHORIZED)
                .doFilter(req, response, (r, s) ->
                        fail("Oversize must not reach handler"));
        assertEquals(413, response.getStatus());
    }
}
```

**`kid_test-only`, `test-only-nonce`, and `test-only-signature` intentionally do not match V1 HMAC grammar** because these tests **isolate the filter with a fake authenticator**. Never feed them into a **real verifier test** and conclude the verifier is broken; Section 4 specifies how to create real HMAC fixtures.

### Test Downstream Throwing: Does Context Leak?

Add a test where the fake authenticator passes and downstream throws `ServletException`. The test must catch the exception **and** assert `SecurityContextHolder.getContext().getAuthentication() == null` after `filter.doFilter` finishes. `finally` must run even when the handler fails. Never test only the happy path.

```java
@Test void contextIsClearedWhenDownstreamThrows()
        throws Exception {
    RequestAuthenticator success = (m, t, f, b) ->
            new VerifiedIdentity("a", "merchant-a",
                    "cred-1", Set.of("payments:write"));
    HmacRequestFilter filter =
            new HmacRequestFilter(success,
                    (req, resp, error) -> resp.sendError(401));
    MockHttpServletRequest request =
            new MockHttpServletRequest("POST", "/api/payments");
    request.setContent("{}".getBytes(
            java.nio.charset.StandardCharsets.UTF_8));
    request.addHeader("Content-Type", "application/json");
    request.addHeader("Idempotency-Key",
            "550e8400-e29b-41d4-a716-446655440000");
    request.addHeader("X-Key-Id", "kid_test-only");
    request.addHeader("X-Signature-Version", "hmac-test-v1");
    request.addHeader("X-Timestamp", "2026-11-28T10:00:00Z");
    request.addHeader("X-Nonce", "test-only-nonce");
    request.addHeader("X-Signature", "test-only-signature");

    assertThrows(jakarta.servlet.ServletException.class,
            () -> filter.doFilter(
                    request,
                    new org.springframework.mock.web.MockHttpServletResponse(),
                    (req, res) -> {
                        throw new jakarta.servlet.ServletException(
                                "Simulated handler failure");
                    }));
    assertNull(org.springframework.security.core.context
            .SecurityContextHolder.getContext().getAuthentication());
}
```

This is an additional test method inside the **same JUnit 5 class** above (which already has static imports), not a standalone Java compilation unit. Also test parser/verifier/nonce-store failures returning statuses without calling `chain.doFilter`.

## 8. MockMvc + Spring SecurityFilterChain: Distinguishing 401 and 403

Direct filter unit tests prove context and body wrapper behavior, yet **do not prove** `AuthorizationFilter` in Spring Security actually ran, or that a route is protected by the right filter chain. For these invariants, run `MockMvc` with a Spring application context and `springSecurityFilterChain`.

For Spring Boot 3.x, test dependencies typically include:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

Do not pin separate Spring versions when the project uses **Spring Boot dependency management**. JUnit 5 comes via `starter-test` in standard Boot projects; `spring-security-test` provides security test utilities.

### 8.1 Test Application Intentionally Using a Fake Authenticator

The example below defines a **mini Spring Boot test context** for `/api/payments` only, with `FakeAuthenticator` replacing the real HMAC verifier. It **does not test HMAC**; its goal is verifying the **Spring filter chain, response mapping, authorities, and body**. Never treat a request carrying `X-Signature: test-ok` as proof that the production signer/verifier works.

```java
package example.hmac;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers
        .AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication
        .UsernamePasswordAuthenticationFilter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest(
        classes = HmacFilterMockMvcTest.TestApplication.class)
@AutoConfigureMockMvc
class HmacFilterMockMvcTest {
    @Autowired MockMvc mvc;
    @Autowired FakeAuthenticator fakeAuthenticator;

    private static final byte[] BODY =
            "{\"paymentId\":\"P-42\"}"
                    .getBytes(StandardCharsets.UTF_8);

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({SecurityConfig.class, ProbeController.class,
            TestBeans.class})
    static class TestApplication {}

    @Configuration
    static class SecurityConfig {
        @Bean
        @Order(1)
        SecurityFilterChain protectedApi(
                HttpSecurity http, FakeAuthenticator fake)
                throws Exception {
            AuthenticationEntryPoint entryPoint =
                    (req, resp, error) -> resp.sendError(401);
            return http
                    .securityMatcher("/api/**")
                    .csrf(AbstractHttpConfigurer::disable)
                    .sessionManagement(s -> s.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
                    .formLogin(AbstractHttpConfigurer::disable)
                    .httpBasic(AbstractHttpConfigurer::disable)
                    .authorizeHttpRequests(a -> a
                            .requestMatchers(
                                    HttpMethod.POST, "/api/payments")
                            .hasAuthority("payments:write")
                            .anyRequest().denyAll())
                    .exceptionHandling(e -> e
                            .authenticationEntryPoint(entryPoint))
                    .addFilterBefore(
                            new HmacRequestFilter(fake, entryPoint),
                            UsernamePasswordAuthenticationFilter.class)
                    .build();
        }

        @Bean
        @Order(2)
        SecurityFilterChain denyOtherRoutes(HttpSecurity http)
                throws Exception {
            return http
                    .authorizeHttpRequests(a -> a
                            .anyRequest().denyAll())
                    .build();
        }
    }

    @Configuration
    static class TestBeans {
        @Bean FakeAuthenticator fakeAuthenticator() {
            return new FakeAuthenticator();
        }
    }

    static class FakeAuthenticator implements RequestAuthenticator {
        final AtomicInteger calls = new AtomicInteger();

        @Override public VerifiedIdentity authenticate(
                String method, String target,
                java.util.Map<String, String> fields, byte[] body)
                throws BadHmacCredentials, AuthDependencyUnavailable {
            calls.incrementAndGet();
            String marker = fields.get("x-signature");
            if ("test-down".equals(marker)) {
                throw new AuthDependencyUnavailable();
            }
            if (!"test-ok".equals(marker)) {
                throw new BadHmacCredentials();
            }
            if ("kid_read".equals(fields.get("x-key-id"))) {
                return new VerifiedIdentity(
                        "integration-a", "merchant-a",
                        "cred-read", Set.of("payments:read"));
            }
            return new VerifiedIdentity(
                    "integration-a", "merchant-a",
                    "cred-write", Set.of("payments:write"));
        }
    }

    @RestController
    static class ProbeController {
        @PostMapping(path = "/api/payments",
                produces = MediaType.TEXT_PLAIN_VALUE)
        String accept(
                @AuthenticationPrincipal VerifiedIdentity principal,
                @RequestBody byte[] body) {
            return principal.principalId() + ":"
                    + new String(body, StandardCharsets.UTF_8);
        }
    }

    static HttpHeaders signedFields(String keyId, String signature) {
        HttpHeaders headers = new HttpHeaders();
        headers.add("Content-Type", "application/json");
        headers.add("Idempotency-Key",
                "550e8400-e29b-41d4-a716-446655440000");
        headers.add("X-Key-Id", keyId);
        headers.add("X-Signature-Version", "hmac-test-v1");
        headers.add("X-Timestamp", "2026-11-28T10:00:00Z");
        headers.add("X-Nonce", "test-only-nonce");
        headers.add("X-Signature", signature);
        return headers;
    }

    @BeforeEach void reset() {
        fakeAuthenticator.calls.set(0);
    }

    @Test void passesIdentityAndOriginalBodyToController()
            throws Exception {
        mvc.perform(post("/api/payments")
                    .headers(signedFields("kid_write", "test-ok"))
                    .content(BODY))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        "merchant-a:{\"paymentId\":\"P-42\"}"));
        assertEquals(1, fakeAuthenticator.calls.get());
    }

    @Test void rejectsInvalidAuthenticationBeforeController()
            throws Exception {
        mvc.perform(post("/api/payments")
                    .headers(signedFields("kid_write", "test-bad"))
                    .content(BODY))
                .andExpect(status().isUnauthorized());
        assertEquals(1, fakeAuthenticator.calls.get());
    }

    @Test void authenticatedButInsufficientAuthorityIsForbidden()
            throws Exception {
        mvc.perform(post("/api/payments")
                    .headers(signedFields("kid_read", "test-ok"))
                    .content(BODY))
                .andExpect(status().isForbidden());
        assertEquals(1, fakeAuthenticator.calls.get());
    }

    @Test void malformedDuplicateHeaderReturns400()
            throws Exception {
        HttpHeaders headers = signedFields("kid_write", "test-ok");
        headers.add("x-key-id", "kid_other");
        mvc.perform(post("/api/payments")
                    .headers(headers)
                    .content(BODY))
                .andExpect(status().isBadRequest());
        assertEquals(0, fakeAuthenticator.calls.get());
    }

    @Test void authDependencyOutageFailsClosed()
            throws Exception {
        mvc.perform(post("/api/payments")
                    .headers(signedFields("kid_write", "test-down"))
                    .content(BODY))
                .andExpect(status().isServiceUnavailable());
        assertEquals(1, fakeAuthenticator.calls.get());
    }

    @Test void overlyLargeBodyDoesNotReachAuthenticator()
            throws Exception {
        mvc.perform(post("/api/payments")
                    .headers(signedFields("kid_write", "test-ok"))
                    .content(new byte[HmacRequestFilter.MAX_BODY + 1]))
                .andExpect(status().is(413));
        assertEquals(0, fakeAuthenticator.calls.get());
    }
}
```

**How to interpret the results:**

| Test | What Is Proven | What Is NOT Proven |
| --- | --- | --- |
| `passesIdentityAndOriginalBodyToController` | Spring MVC receives verified principal; body is intact; filter ran once. | Valid HMAC signature, because test uses a fake. |
| `rejectsInvalidAuthenticationBeforeController` | Filter maps auth error to 401 and blocks handler. | Correct `HmacSHA256` algorithm. |
| `authenticatedButInsufficientAuthorityIsForbidden` | Spring Security blocks with 403 after successful `Authentication`. | Merchant's resource ownership of the payment. |
| `malformedDuplicateHeaderReturns400` | Adapter rejects duplicates representable in MockMvc. | Gateway not merging field lines on the HTTP wire. |
| `authDependencyOutageFailsClosed` | Dependency error returns 503 without auto-accepting. | Failover behavior of real production registry/nonce stores. |
| `overlyLargeBodyDoesNotReachAuthenticator` | Bounded body check works inside MockMvc. | Avoiding HTTP request smuggling/chunked framing at a real proxy. |

**Important:** `@SpringBootTest` with `@AutoConfigureMockMvc` exercises the configured Spring Security filter chain, yet **does not replace socket-level server tests**. The example test app uses `@Import` to stay isolated without loading configuration from other learning modules. When integrating into a real codebase, adjust package scanning, dependency versions, and `@Bean` definitions so only the intended security chain is built.

### 8.2 When to Use `@WebMvcTest` Instead of `@SpringBootTest`?

`@WebMvcTest` loads only a Spring MVC slice; it may omit credential/replay/filter beans or configure security differently than the real application. Use it to test controllers and partial authorization only when **explicitly importing the security config**. Use `@SpringBootTest` + `@AutoConfigureMockMvc` to test integration with the **real security config**. Use tests against a **real HTTP server/proxy** for wire-level behavior. Never assume `MockMvcBuilders.standaloneSetup(controller)` lacking `springSecurityFilterChain` tests HMAC security.

## 9. Verifier Unit Tests: Credential, MAC, and Timestamp

Filter unit tests use a fake authenticator; that is the right choice for isolating `SecurityContext`, yet **insufficient** to prove the HMAC verifier works. Real verifier tests must use a test credential registry, `Clock.fixed`, a deterministic nonce store, and the independent signer from Section 4. Every test should check:

- **Verdict** or internal exception reason.
- **Presence/absence of verified principal**.
- Whether the replay store **claimed the nonce**.
- Whether the business handler ran at the integration layer.
- No fallback to another secret or revoked key.

### 9.1 Valid Baseline Inputs Before Mutation

A stable fixture set:

```text
serverNow       = 2026-11-28T10:00:00Z
principal       = merchant-a
clientId        = integration-a
credentialId    = test-credential-1
keyId           = kid_AAAAAAAAAAAAAAAAAAAAAA    # 16 test bytes = 0
secret          = 32 test bytes with value 0x42    # NOT production
allowedAudience = https://api.example.test
allowedRoute    = POST /api/payments
allowedProfile  = hmac-test-v1
state           = ACTIVE
notBefore       = serverNow - 1 hour
expiresAt       = serverNow + 1 hour
nonce           = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
body            = exact UTF-8 {"paymentId":"P-42","amount":90000}
idempotencyKey  = 550e8400-e29b-41d4-a716-446655440000
```

These are **fixed test vectors**, not how production secrets or nonces are generated. Use `HmacRequestTestSigner.sign(...)` to produce the signed request, then pass it to the **real verifier** under development. Mutate only one field at a time to identify which check catches the error.

### 9.2 Timestamp Boundaries

With `MAX_AGE = 300s` and `MAX_FUTURE_SKEW = 30s`, the timestamp must **be HMAC-signed** and checked against the **server clock**:

| `issuedAt - serverNow` | Freshness Verdict | Reason |
| ---: | --- | --- |
| -301 seconds | REJECT | Older than max age. |
| **-300 seconds** | **ACCEPT** | Oldest inclusive boundary. |
| -299 seconds | ACCEPT | Inside window. |
| 0 seconds | ACCEPT | Matches server time. |
| **+30 seconds** | **ACCEPT** | Future skew inclusive boundary. |
| +31 seconds | REJECT | Too far ahead of server. |

Every case must be **re-signed with the timestamp under test**. Modifying `X-Timestamp` while keeping the old MAC fails with **BAD_MAC** before freshness runs; such a test **does not verify** the timestamp checker.

A focused unit test for boundary comparisons:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.time.Instant;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class FreshnessBoundaryTest {
    static Stream<Arguments> cases() {
        return Stream.of(
                Arguments.of(-301, false),
                Arguments.of(-300, true),
                Arguments.of(-299, true),
                Arguments.of(0, true),
                Arguments.of(30, true),
                Arguments.of(31, false));
    }

    static boolean fresh(Instant issued, Instant now) {
        return !issued.isBefore(now.minus(Duration.ofSeconds(300)))
                && !issued.isAfter(now.plus(Duration.ofSeconds(30)));
    }

    @ParameterizedTest
    @MethodSource("cases")
    void checksExactInclusiveBoundaries(
            int secondsFromServerNow, boolean expected) {
        Instant now = Instant.parse("2026-11-28T10:00:00Z");
        assertEquals(expected, fresh(
                now.plusSeconds(secondsFromServerNow), now));
    }
}
```

This `fresh(...)` test verifies the **policy expression**, not the real HMAC verifier: add integration cases proving the verifier uses the exact clock/expression, ordering, and signed timestamp.

### 9.3 Key State, Validity Window, and Exact Lookup

| Scenario | Which Secret Signs MAC? | Expectation |
| --- | --- | --- |
| K1 ACTIVE inside validity window | K1, Key ID1 | Authentication PASS if nonce fresh. |
| K1 SUSPENDED | **Real K1** | Authentication REJECT even with valid MAC. |
| K1 REVOKED | **Real K1** | REJECT; never permit old credential. |
| K1 not-yet-valid | K1, `serverNow < notBefore` | REJECT. |
| K1 expires right on boundary `serverNow == expiresAt` | K1 | REJECT with exclusive `acceptUntil`. |
| Unknown Key ID | Any | REJECT, no default secret. |
| Key ID1 yet client signs with secret K2 | K2 | MAC REJECT, no scanning/fallback. |
| Key ID2 yet keeps signature from ID1 | Old K1 MAC | MAC REJECT or policy reject. |
| K1/K2 for same principal during rotation | ID1/K1 and ID2/K2, separate attempts | Both can PASS per policy; **same verified principal**, different credential IDs. |
| Past retire cutoff, ID1/K1 still signs validly | K1 | REJECT even with fresh timestamp. |
| Principal suspended account-wide | Any credential | Account policy REJECT even if a credential remains ACTIVE. |

**State check boundary:** a client-sent signed timestamp does **not** prove the credential was valid at that moment. For instance, if a key is suspended at 10:00:00 and a client sends a request signed at 09:59:59 verified at 10:00:01 → **REJECT per authoritative state at decision time**. For strong cross-node revocation/suspension, implement policy freshness/epochs/fencing matching the designed guarantee.

### 9.4 MAC Mismatch Must Not Consume the Nonce

An attacker knowing a **public Key ID** without the secret can flood garbage signatures. If the verifier claims the nonce **before comparing the MAC**, the attacker could exhaust nonce slots of the real credential or fill up the replay store.

Tests should use a fake replay store recording call counts:

```java
// Pseudocode in verifier test:
var replay = new RecordingReplayStore();
var tampered = signedRequestWithOneChangedBodyByte();
assertEquals(BAD_MAC,
        realVerifier.verify(tampered, fixedClock, replay).verdict());
assertEquals(0, replay.claimCallCount());
```

**This is pseudocode using project verifier test seams**, not existing Spring Security method names. Recommended order: strict parse + key policy → HMAC compare → timestamp → atomic nonce claim → verified identity. If deliberately claiming nonces in another order, prove it causes no nonce poisoning or replay bypass.

### 9.5 Constant-Time MAC Comparison

Test helpers can check **outcomes** when differing at the first, middle, or last byte of the MAC; all must reject. Never use timing measurements in a small unit test to "prove constant-time": CPU scheduling, JIT, GC, caches, and OS jitter distort timings.

The verifier should strictly decode 64 lowercase hex characters into **32 bytes** and call `MessageDigest.isEqual(expected, supplied)`. This avoids early exit on the first differing byte, though it **does not make the whole HTTP pipeline constant-time**: Key ID lookups, lifecycle status, invalid lengths, body sizes, and database latencies can still vary.

Test leakage at appropriate layers via **log redaction, error response uniformity, key-enumeration rate controls**, and when strict side-channel assurance is required, use specialized assessment rather than asserting `assert(durationA == durationB)`.

## 10. Nonce and Replay: Testing Atomicity, TTL, and Failure Injection

With HMAC shared secrets, replay protection cannot simply be:

```java
// WRONG: separate check and insert create a race condition.
if (!usedNonces.contains(nonce)) {
    usedNonces.add(nonce);
    return ACCEPT;
}
```

Two threads or nodes could both observe the nonce absent and **both accept**. Use an atomic claim scoped by namespace and TTL:

```text
claim(immutableCredentialId, nonce, now, ttl)
  -> CLAIMED  (exactly one winner)
  -> DUPLICATE
  -> UNAVAILABLE/UNKNOWN (must fail closed)
```

Namespace by **immutable credential ID** to avoid colliding nonces across different keys. Exclude **timestamp/body digest/signature** from the replay key: reusing the same nonce with the same credential under a new timestamp or body must still be blocked per published contract. The HMAC timestamp must also be signed so an attacker cannot change freshness while keeping the signature.

### 10.1 Minimal Concurrency Unit Test

This tests **atomicity inside one JVM**, useful for verifying prototype implementations, yet **never replaces integration tests against Redis/databases/shared replay stores**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.time.Instant;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AtomicNonceStoreTest {
    record Key(String credentialId, String nonce) {}

    // In-memory demo: atomic per-key within ONE JVM only.
    static final class Store {
        final ConcurrentHashMap<Key, Instant> expiry =
                new ConcurrentHashMap<>();

        boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) {
            AtomicBoolean first = new AtomicBoolean(false);
            expiry.compute(new Key(credentialId, nonce),
                    (key, existing) -> {
                if (existing == null || !existing.isAfter(now)) {
                    first.set(true);
                    return now.plus(ttl);
                }
                return existing;
            });
            return first.get();
        }
    }

    @Test void exactlyOneOf32ConcurrentClaimsWins()
            throws Exception {
        Store store = new Store();
        Instant now = Instant.parse("2026-11-28T10:00:00Z");
        int threads = 32;
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger winners = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        try {
            java.util.List<Future<?>> futures =
                    new java.util.ArrayList<>();
            for (int i = 0; i < threads; i++) {
                futures.add(pool.submit((Callable<Void>) () -> {
                    ready.countDown();
                    start.await();
                    if (store.claim(
                            "cred-A", "nonce-N1", now,
                            Duration.ofSeconds(360))) {
                        winners.incrementAndGet();
                    }
                    return null;
                }));
            }
            ready.await();
            start.countDown();
            for (Future<?> future : futures) {
                future.get(); // never ignore worker exceptions
            }
            assertEquals(1, winners.get());
        } finally {
            pool.shutdownNow();
        }
    }

    @Test void sameNonceDifferentCredentialsUseDifferentNamespace() {
        Store store = new Store();
        Instant now = Instant.parse("2026-11-28T10:00:00Z");
        Duration ttl = Duration.ofSeconds(360);
        assertEquals(true,
                store.claim("cred-A", "nonce-X", now, ttl));
        assertEquals(true,
                store.claim("cred-B", "nonce-X", now, ttl));
        assertEquals(false,
                store.claim("cred-A", "nonce-X", now, ttl));
    }
}
```

**Do not use this fake Store to conclude multi-instance replay safety.** `ConcurrentHashMap.compute` is atomic **within one process**, without synchronizing across two JVMs, two gateways, or two regions. In real integration tests, send **the same signed request** to **two instances** concurrently, observe the nonce decision in the **shared storage authority**, and verify only one claim passes per the consistency guarantee. Configure the load balancer so requests genuinely reach **two distinct nodes** rather than hitting sticky sessions.

### 10.2 TTL Matching the Freshness Window

If timestamps up to 300 seconds old and 30 seconds in the future are accepted, a nonce claimed at `now` must be retained **at least until any request using that nonce is no longer fresh** per policy, plus an appropriate margin.

Suppose a client signs a **near-future** request at `now+30s`. It remains inside the freshness window until roughly `now + 30s + 300s`. Hence `NONCE_TTL=360s` covers **300 + 30 + 30 margin**. Never compute TTL from an untrusted client timestamp before verifying the MAC.

TTL tests:

| Condition | Expected Result |
| --- | --- |
| N1 claimed at T, replayed at T+1s. | DUPLICATE. |
| N1 replayed at T+299s, request still fresh. | DUPLICATE. |
| N1 replayed at T+330s with timestamp/signature still in window. | DUPLICATE if TTL covers window. |
| N1 entry evicted early while request remains fresh. | Test catches **replay vulnerability**. |
| N1 expires once no request using N1 can still be fresh. | Eviction valid per freshness contract. |
| Nonce store restart drops in-memory entries mid-window. | Replay could succeed; shared/durable policy must address. |

Fix `Clock` in every test and **re-sign with the exact target timestamp**, avoiding `Thread.sleep` or CI wall-clock flakiness. Once a timestamp becomes stale, freshness rejects it, so it cannot prove whether the nonce cache retained the entry.

### 10.3 Store Failures: Duplicate Differs from Unavailable

- **DUPLICATE:** Client may be reusing a signed attempt; server knows the nonce was claimed and returns auth/replay failure per API contract.
- **UNAVAILABLE:** Server does not know whether the nonce was used; **must not accept** and returns an appropriate service error (e.g. 503).
- **TIMEOUT AFTER COMMIT:** Store may have written the nonce yet dropped the response to the verifier. Still **fail closed**; retry with a **fresh nonce**, never deleting the old nonce to "compensate" for uncertainty.
- **PARTITIONED REGION:** One region may not see another region's nonces; policy must declare strong consistency, home-region pinning, or explicit bounded guarantees rather than calling every shared cache globally strict.

Failure injection:

```text
Scenario 1: replayStore.claim(...) -> false
Expected: no Authentication; no handler; replay-denied metric

Scenario 2: replayStore.claim(...) -> throws StoreUnavailable
Expected: no Authentication; no handler; HTTP 503 (profile choice)

Scenario 3: replayStore.claim(...) -> write succeeds, response lost
Expected: no Authentication from unknown outcome; retry new attempt

Scenario 4: two nodes claim same nonce concurrently
Expected: one winner per credential namespace/consistency scope
```

### 10.4 Nonce Claim vs. Rate Limiting and Idempotency

In the test profile:

```text
HMAC PASS -> timestamp PASS -> nonce claimed
    -> SecurityContext -> authorization -> per-client rate limit
    -> business idempotency -> commit
```

If a client receives `429` after the nonce was claimed, it **must not re-send the identical old request**; it must generate a new timestamp/nonce/MAC. For the same logical payment, preserve the **old `Idempotency-Key`** and matching payload. Nonces do not replace idempotency because two attempts with different nonces can still request **the same** side effect.

Trade-off: a client with a valid secret flooding millions of requests above quota can **bloat the replay cache** even though business quotas reject them. Systems need pre-auth resource caps, authenticated-abuse controls, replay-store sizing, and resource-exhaustion policies. Changing the order of rate limiting vs. nonce claiming requires re-documenting retry/replay semantics and testing races—never change ordering silently.

## 11. Testing HTTP Parsing, Duplicate Headers, and Body Boundaries

`MockMvc` is useful, yet **is not a raw HTTP parser**. Intermediate layers can merge headers, rewrite paths, de-chunk bodies, decompress payloads, or alter Content-Type before requests reach `HttpServletRequest`. Test at the **point where original HTTP field lines are still visible**, especially when verifying MAC/Key ID.

### 11.1 Signed Headers Must Have Exactly One Field Line

These two field names are the **same HTTP header** case-insensitively:

```http
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
x-key-id: kid_BBBBBBBBBBBBBBBBBBBBBB
```

If the proxy picks the first line and the backend picks the last, identities and canonical bytes diverge. Under this profile, **reject duplicate signed fields** at gateway/ingress before values are merged. Tests:

| Input from HTTP Client | Expectation at Ingress | Reason |
| --- | --- | --- |
| Single valid `X-Key-Id`. | Forward single value intact. | Deterministic canonicalization. |
| Two `X-Key-Id` with same case. | Reject. | Never pick first/last. |
| `X-Key-Id` and `x-key-id`. | Reject. | Header names are case-insensitive. |
| Two different `X-Timestamp` values. | Reject. | Prevent gateway and backend picking different timestamps. |
| Two `X-Signature` headers with different values. | Reject. | Prevent signature confusion. |
| Merged `X-Key-Id: kid_A...,kid_B...`. | Reject per single-value V1 grammar. | Never treat combined values as one valid Key ID. |
| Header value with CR/LF/control chars. | Reject at HTTP parser/adapter. | Prevent ambiguity and header injection. |
| Single header name written lowercase `x-key-id`. | May PASS if value unchanged. | Header names are case-insensitive. |
| Lowercased Key ID value. | Lookup/MAC FAIL. | Key IDs are opaque **case-sensitive** strings. |

`HttpServletRequest.getHeaders(name)` catches some duplicates **still retained by the Servlet container**, yet if a reverse proxy already merged them earlier, the servlet filter cannot "recover original field lines." Thus **wire-level integration tests** are mandatory—never rely solely on MockMvc.

### 11.2 Method, Raw URI, Context Path, and Query

Profile V1 accepts only `POST /api/payments` **with no query**. Tests:

```text
POST /api/payments           -> candidate for PASS
POST /api/payments?dryRun=1  -> reject unsupported query V1
POST /api/payments/          -> reject mismatched target
PUT  /api/payments           -> reject mismatched method
POST /api/%70ayments         -> reject/handle per explicit percent-encoding policy
POST /app/api/payments       -> reject unless deployment context path
                                and canonical profile explicitly account for it
```

**Never call `URLDecoder` to make paths "match easily"**: decoded `/`, `%2F`, dot segments, repeated slashes, and Unicode normalization can be interpreted differently by gateways and routers. If queries are needed, add a canonical query contract (percent encoding, duplicate keys, ordering) **in a versioned profile**—never strip queries just to make MACs pass.

### 11.3 Same-Body Guarantee: Filter and Controller See Identical Bytes

Common mistake:

```java
// WRONG: read body and pass original request to controller.
byte[] bytes = request.getInputStream().readAllBytes();
verifyMac(bytes);
chain.doFilter(request, response); // controller may hit EOF
```

Another mistake:

```java
// WRONG if nothing has read through the wrapper yet:
var wrapper = new ContentCachingRequestWrapper(request);
byte[] bytes = wrapper.getContentAsByteArray();
// bytes may be empty; wrapper does not guarantee input stream replay.
```

Real tests must prove simultaneously:

1. Verifier receives the **exact signed body bytes**.
2. Controller/service reads **that exact body**, never empty or a re-serialized JSON object.
3. Signing compact JSON differs from signing pretty-printed JSON, even when logically equivalent.
4. Body buffering never exceeds limits regardless of missing/spoofed low `Content-Length` or chunked streaming.
5. JSON parse errors after authentication **do not change the filter's MAC verdict**; business validation is a later layer.

### 11.4 Content-Length and Transfer-Encoding

An HTTP request with ambiguous framing can be parsed differently by gateway and backend. **Never rely on HMAC to fix request smuggling.** Ingress must reject malformed/conflicting framing under HTTP implementation/security policy, and tests must send traffic through a **real HTTP server/gateway** proving rejection ahead of handlers.

Unit tests using only `MockHttpServletRequest` can simulate byte arrays > 1 MiB. Yet a request **with no Content-Length using chunked transfer** can still exceed the cap; production must bound **actual bytes read**, never trusting size headers alone.

### 11.5 Content-Encoding and Proxies

V1 does not support compressed bodies. If a client sends:

```http
Content-Encoding: gzip
```

the server must reject per profile, or if gzip is supported in production, explicitly define whether the body digest hashes **compressed bytes** or **decompressed bytes** at the trust boundary. Never let a gateway silently decompress while the server hashes a different body than the client signed. Same applies to charset conversions, JSON reformatting, and Unicode normalization.

### 11.6 MIME Type and HMAC

Signed `Content-Type` is **strictly** `application/json` in the test profile. `application/json; charset=UTF-8` may be a valid HTTP media type elsewhere, yet is **not equivalent at V1 signature level** without a canonicalization rule. Tests must separate **HTTP semantics** from **signature contract semantics**.

### 11.7 HTTP/1.1 ↔ HTTP/2

In HTTP/2, field names are normally lowercase and a `:authority` pseudo-header is used; HTTP/1.1 uses `Host` differently. The profile uses an **audience from trusted server routing configuration**, so tests must preserve a consistent **logical canonical audience/target** across hops. Never treat caller-supplied `Host` as authoritative to pick another tenant's secret.

Specifically check the gateway:

- Lowercased header name `x-key-id` never lowercases the Key ID **value**.
- `:path` or raw request target is not rewritten outside the contract.
- Duplicate signed headers are still rejected across protocol hops.
- Gateway does not allow request smuggling/framing ambiguity merely because an HMAC filter runs downstream.
- `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Original-URI` from the Internet are stripped or ignored; accept only metadata generated by trusted ingress per configuration.

### 11.8 Cross-Proxy Test Table

| Real-World Test | Expectation |
| --- | --- |
| Client signs `POST /api/payments`; proxy preserves route/body. | Authentication PASS if credential/time/nonce valid. |
| Proxy rewrites to `/backend/payments` before HMAC verifier. | Must not silently pass MAC; verify before rewrite or use trusted signed logical-target contract. |
| HTTP/2 request to edge, HTTP/1.1 to Spring. | Canonical semantics preserved, header names case-insensitive. |
| Two `x-key-id` wire lines merged by edge. | Edge rejects; backend never silently picks one ID. |
| Proxy decompresses JSON body. | Reject or use an explicit signed transform contract. |
| Client spoofs `X-Forwarded-Host` to another tenant. | Does not alter trusted audience/credential scope. |
| Client sends `X-Verified-Principal: admin`. | Header never becomes Authentication; stripped/rejected. |
| Backend receives direct request bypassing gateway. | Network/service policy blocks or backend enforces HMAC itself; no bypass. |
| CDN serves private response from cache pre-auth. | No data leakage across principals; proper cache policy. |

## 12. Testing the Real Filter Chain: Order, Matchers, 401/403, and Double Registration

### 12.1 `SecurityFilterChain` Must Actually Protect the Route

A typical Spring Security configuration:

```java
@Bean
SecurityFilterChain hmacApi(
        HttpSecurity http,
        RequestAuthenticator authenticator,
        AuthenticationEntryPoint entryPoint) throws Exception {
    HmacRequestFilter filter =
            new HmacRequestFilter(authenticator, entryPoint);
    return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                    .requestMatchers(HttpMethod.POST, "/api/payments")
                    .hasAuthority("payments:write")
                    .anyRequest().denyAll())
            .addFilterBefore(filter,
                    UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

Disable **CSRF only on stateless machine-to-machine API chains** whose threat model involves no browser cookie authentication; **never disable CSRF application-wide** just because one route uses HMAC. Never confuse CORS with authentication: browser CORS `OPTIONS` preflights have their own protocol/policy.

With multiple chains:

```text
@Order(1)  /api/payments/** -> HMAC-only chain
@Order(2)  /api/users/**    -> OAuth2 bearer chain
@Order(3)  /**              -> deny-all / other explicitly secured routes
```

Spring Security **selects the first matching `SecurityFilterChain`** in configuration order—it does not combine rules across all chains. Tests must ensure a broad `permitAll` chain does not match ahead of the HMAC chain and **bypass the custom filter**.

### 12.2 `AuthenticationEntryPoint` Does Not Catch Every Error Thrown from Custom Filters Automatically

A custom filter placed **before `UsernamePasswordAuthenticationFilter`** may sit **ahead of `ExceptionTranslationFilter`**. A `BadCredentialsException` thrown from an earlier filter is not guaranteed to be caught and translated to 401 downstream. Therefore the sample code **invokes `AuthenticationEntryPoint` directly** for `BadHmacCredentials`, returns 400 for malformed, and 503 for security dependency unavailability.

Real tests should assert all of:

```text
HTTP status = 401
Spring Authentication = absent
Controller execution count = 0
Business idempotency write count = 0
No raw secret or expected MAC in public response
```

A test checking only `andExpect(status().isUnauthorized())` can miss **side effects that ran before the error returned**.

### 12.3 401 and 403 Are Distinct

| Authentication | Authorization | Outcome |
| --- | --- | --- |
| Invalid/Missing HMAC | Not yet evaluated | 401 or 400 per parser error. |
| HMAC PASS, principal lacks `payments:write` | FAIL | **403**, payment not executed. |
| HMAC PASS, has `payments:write` yet payment belongs to another tenant | FAIL in business resource authorization | **403** or equivalent resource-hiding policy error. |
| HMAC PASS, sufficient permissions | PASS | Business handler runs, followed by idempotency + validation/commit. |
| Nonce store error | No verified identity | 503 fail closed, never turn into anonymous allow. |

In MockMvc tests, a 403 test requires a **real authenticator or a fake returning a valid authenticated principal with read-only permissions**. Sending a bad MAC and getting 403 does not test authorization.

### 12.4 Double Registration and Filter Invocation Idempotence

If `HmacRequestFilter` is both a `@Component`/`@Bean` Servlet filter and added via `http.addFilterBefore`, Spring Boot may auto-register it in the Servlet container **outside** the Security chain. `OncePerRequestFilter` does not guarantee single verification across registrations in multiple layers. Test:

- Count `RequestAuthenticator.authenticate` calls per **single HTTP attempt**.
- Count `ReplayStore.claim` calls.
- Test both success and error dispatches; never treat an async dispatch as a new HTTP attempt.
- In staging, inspect redacted filter order/registration logs without printing raw credentials.

**Fix:** instantiate the filter solely inside `SecurityFilterChain` or disable Servlet auto-registration via `FilterRegistrationBean#setEnabled(false)` if a filter bean is required.

### 12.5 Stateless Does Not Mean Zero State

`SessionCreationPolicy.STATELESS` means subsequent requests **do not inherit Authentication from an HTTP session**. The system still relies on critical state: nonce caches, credential registries, rate limiters, idempotency ledgers, and audit events.

Test two consecutive requests on the same thread/connection:

```text
Request A: valid HMAC -> principal merchant-a -> 200
Request B: missing HMAC / invalid signature -> 401
Assert: B sees none of A's Authentication, runs zero business logic
```

Subsequent tests can use an `ExecutorService`/Servlet request pool to ensure `SecurityContextHolder` does not leak across threads. If using `@Async`, `Callable`, `DeferredResult`, or executors, test explicitly designed context propagation—never assume `ThreadLocal` propagates and cleans up automatically across async boundaries.

## 13. Property-Based, Fuzz, Mutation, and Contract Testing

Manual test cases check obvious scenarios, whereas HTTP HMAC parsers face arbitrary inputs from the Internet. Property-based and fuzz testing uncover combinations hard to enumerate manually.

### 13.1 Property Tests for Canonicalization

For **validly defined signed headers**, expected properties include:

```text
P1: Reordering distinct HTTP field lines
    must NOT change canonical bytes for V1 fixed header ordering.

P2: Changing case of header NAME only
    must NOT change canonical signed field name.

P3: Changing case/bytes of Key ID VALUE
    must change canonical bytes or fail strict validation.

P4: Changing any signed field value or body byte
    must change canonical bytes (or reject invalid input).

P5: Duplicate any signed header field line
    must be rejected at strict adapter/ingress.

P6: Any accepted canonical request
    has deterministic UTF-8 bytes and no unexpected trailing LF.

P7: Any accepted signature decodes to exactly 32 bytes.
```

**Distinguish two operations:** Permuting the **order of distinct HTTP field lines** may be accepted by V1 because the canonicalizer arranges them in a fixed list; permuting the **order of lines inside the canonical message** changes the protocol and changes the MAC.

### 13.2 Fuzzing Untrusted Inputs

Create data-driven tests for:

- Header names with mixed case, hyphens, invalid tokens, and non-ASCII Unicode.
- Header values empty, with outer OWS (spaces/tabs), control characters, CR/LF, commas, and internal whitespace.
- Very long Key IDs, padded Base64URL, noncanonical trailing bits, mixed case, and `+`/`/` characters.
- Signature hex lengths 0/1/31/32/33/63/64/65/1000, uppercase hex, non-hex, and null bytes if the adapter permits them.
- Malformed timestamps, missing `Z`, `+07:00` offsets, fractional seconds, invalid leap days, and out-of-range seconds.
- Overlong/short nonces, padding, reused nonces, and nonces mutated by one byte keeping the signature.
- URIs with encoded slashes, double encoding, dot segments, Unicode normalization, and query duplicates per profile.
- Empty JSON bytes, exact 1 MiB body, 1 byte over limit, zero bytes, invalid UTF-8, compressed bodies, and malformed JSON.

Run fuzzers in a **memory- and time-bounded** test environment so infinite request generation never hangs CI. Never log raw credentials or sensitive payloads. When using property-based libraries, run with a **reproducible seed** and save minimal failing inputs rather than relying on non-reproducible random runs.

### 13.3 Mutation Testing Against False Positives

Mutation testing can temporarily inject faulty verifier variants inside a **test environment**, e.g.:

```text
remove credential ACTIVE check
replace HMAC compare with unconditional true
skip timestamp comparison
skip nonce claim
accept duplicate X-Key-Id
read body but pass original request to controller
set authenticated token before verifier result
remove SecurityContext cleanup
remove authorization rule
```

A strong test suite must **fail** whenever any mutation is applied. If removing the nonce claim still leaves all tests passing, the suite only tested single-request success without a replay case. If removing the authority rule still passes, tests lacked an authenticated principal **without permission**.

**Never ship these mutations to production**; they verify test-suite quality in CI or isolated environments.

### 13.4 Contract Tests Between Two Signer Implementations

When Java, Go, or Node.js clients sign requests, never treat "client A signs and server A verifies" as sufficient proof. Build **independent golden fixtures** specifying:

```text
method, rawTarget, trustedAudience,
signed field names and raw values,
bodyBytesHex, bodySha256Hex,
canonicalBytesHex, sharedTestSecretHex, signatureHex
```

Every SDK must emit identical canonical bytes and identical HMAC bytes for the same fixture. Edge cases include Unicode JSON bodies, query encoding if supported, HTTP header ordering, ISO timestamp formatting, and Base64URL nonces. Ensure test outputs **contain only test-dedicated secrets**.

### 13.5 Never Let a Negative Test Pass for the Wrong Reason

Suppose a test aims to prove `SUSPENDED` keys are blocked:

```text
state          = SUSPENDED
key ID         = invalid
MAC            = invalid
timestamp      = stale
```

The request is naturally rejected, yet the test **fails to isolate the lifecycle gate**. Better:

```text
state          = SUSPENDED
key ID         = valid and registered
MAC            = valid for that exact secret
timestamp      = fresh
nonce          = new
other scopes   = valid
expected       = reject specifically because inactive credential
```

Likewise, replay tests must send **one valid-MAC request** twice within the freshness window; timestamp boundary tests must **re-sign** each timestamp; authorization tests must present an **authenticated** principal lacking the authority.

When the public API returns uniform errors to prevent enumeration, tests can verify **internal reason codes/spy calls** in the test environment instead of exposing those details over production HTTP responses.

## 14. Failure Injection: Dependency Timeouts, Partial Writes, and Backpressure

An HMAC filter service depends on multiple components beyond cryptography:

```text
Credential registry/secret manager -> locate exact secret + state
Shared nonce store                -> atomic insert-if-absent + TTL
Quota and abuse store             -> limit attempts/resources
Spring Security context           -> authenticated principal
Business idempotency store        -> avoid duplicate side effects
```

Critical failure modes:

| Injected Fault | Observation Point in Test | Safe Expectation |
| --- | --- | --- |
| Credential lookup timeout. | Verifier lacks secret/state. | No Authentication created; 503 or fail-closed policy. |
| Key revoked during lookup. | State changed/invalid revision. | Request blocked per published guarantee; add revision/epoch checks if needed. |
| Vault returns wrong secret for Key ID record. | MAC mismatch. | Never try other keys to rescue request. |
| HMAC provider fails to initialize. | `Mac.getInstance`/`init` exception. | Fail closed, never bypass crypto. |
| Replay store returns duplicate. | Nonce already used. | Authentication failure, handler not called. |
| Replay store times out **before** insert. | Outcome unavailable. | Grant no identity; retry must use a new attempt per contract. |
| Replay store times out **after** insert. | Outcome unknown, entry may exist. | Never accept; never delete nonce to "compensate." |
| Gateway/backend disconnects. | Ingress received signed request yet status lost to caller. | Client uses fresh nonce/time/MAC with same idempotency key; business prevents duplicates. |
| Controller throws exception. | Filter `finally` runs. | `SecurityContext` cleared, no principal leak. |
| Misconfigured security chain. | A route skips HMAC. | Integration test fails pre-deploy, deny by default. |
| Body stream breaks mid-read. | `IOException`/parse failure. | Never create Authentication or invoke business with partial body. |
| Quota store times out after nonce claim. | HMAC PASS, nonce used, quota unknown. | Block business if risk policy is fail-closed; retry signs new attempt. |
| Store partial regional partition. | Two nodes cannot see same nonce. | Test verifies stated consistency guarantee; otherwise block or explicitly bound risk. |

### 14.1 `CountDownLatch` Instead of `Thread.sleep`

To deterministically reproduce a race like "key suspended between verification and handler," avoid `Thread.sleep(100)`. Use latches/barriers:

```text
Thread 1 verifier:
  key lookup ACTIVE revision=7
  signal afterLookup latch
  await allowContinue latch

Thread 2 admin:
  await afterLookup
  suspend credential ACTIVE->SUSPENDED revision=8
  signal allowContinue

Thread 1:
  finish crypto, nonce, policy recheck if designed
  assert verdict matches cutoff semantics
```

**Tests must define the acceptance point.** A verifier performing only a pre-check on key state may let an in-flight request proceed if suspension occurs afterwards; that fits an **admission-time** policy, not an **execution-time fencing** policy. Reading state twice narrows the window yet can still race after the final check; enforce transactions/fencing at the business boundary if stronger guarantees are needed.

### 14.2 Concurrent Load and Resources

During fuzzing/concurrency tests, measure:

- Heap usage and pressure from bounded-body buffering (1 MiB × concurrent connections still grows large).
- SHA-256/HMAC CPU time on large payloads and flooded credential lookups.
- Replay-store memory/TTL, hot-key contention, and Redis/database latency.
- Thread pool exhaustion and connection timeouts when stores go down.
- Filter execution counts, nonce claim counts, and business handler invocations.
- Enforcement of body caps even for chunked/no-`Content-Length` streams.

**Per-request** size limits are necessary yet insufficient: add **concurrency caps, global memory budgets, and pre-auth rate limits** to defend against many max-sized requests arriving simultaneously.

### 14.3 Verifying Logs and Metrics on Failures

Security tests must assert that outputs **contain no raw secrets, expected MACs, full signatures, Authorization headers, or private bodies/PII**. In internal logs, emit normalized reasons like `BAD_MAC`, `STALE_TIMESTAMP`, `REPLAY_NONCE`, `CREDENTIAL_INACTIVE`, `STORE_UNAVAILABLE`, plus request ID/region **without secrets**.

Public HTTP responses generally avoid distinguishing "Key ID exists but revoked" from "Key ID does not exist" to prevent enumeration. Tests may assert internal reasons using fakes/spies without exposing that distinction over Internet HTTP responses.

## 15. Comprehensive Test Matrix: From HTTP Ingress to Business Boundary

This is a test-case checklist for a real custom HMAC authentication filter. The **Priority Layer** column indicates where to verify first, not that other layers should skip testing it.

### 15.1 HMAC, Canonicalization, and Credential Policy

| # | Scenario | Priority Layer | Verdict to Prove |
| --- | --- | --- | --- |
| 01 | Valid signed POST, ACTIVE, right audience/route, MAC, timestamp, nonce. | Verifier + MockMvc | Right authenticated principal; handler runs only with authority. |
| 02 | Sign body A, send body B differing by one byte. | Golden/Verifier | `BAD_MAC`, nonce not claimed. |
| 03 | Sign `POST`, send `PUT`. | Verifier/HTTP | Mismatched method, rejected. |
| 04 | Sign `/api/payments`, send `/api/payments/`. | Verifier/HTTP | Target rejected, no arbitrary normalization. |
| 05 | Sign `/api/payments`, append `?dryRun=1`. | Verifier/HTTP | Out-of-V1 query rejected. |
| 06 | Signed `Content-Type` is JSON yet request sends another value. | Verifier/HTTP | Malformed/MAC reject. |
| 07 | Change Key ID value keeping signature. | Verifier | Exact lookup not bypassed, MAC mismatch. |
| 08 | Right Key ID yet wrong secret. | Verifier | `BAD_MAC`; never scan all secrets. |
| 09 | Unknown Key ID matching grammar. | Verifier | Unauthenticated, no default key. |
| 10 | Client sends `X-Verified-Principal: admin`. | Filter/Proxy | Never granted admin principal. |
| 11 | Client sends `X-Roles: payments:write`. | Filter/MockMvc | Authorities come strictly from server metadata. |
| 12 | Valid HMAC, `SUSPENDED` credential. | Verifier | Lifecycle rejected despite valid MAC. |
| 13 | Valid HMAC, `REVOKED` credential. | Verifier | Lifecycle rejected, key never resurrected. |
| 14 | Valid HMAC while `serverNow < notBefore`. | Verifier | Time validity rejected. |
| 15 | Valid HMAC at `serverNow == expiresAt`. | Verifier | Exclusive end boundary rejected. |
| 16 | Valid HMAC, wrong audience from trusted route. | Verifier | `OUT_OF_SCOPE`, never trust forwarded host. |
| 17 | Valid HMAC, unsupported signature version. | Verifier | Rejected; never fall back to `HmacSHA1`. |
| 18 | Dual-accept ID1/K1 and ID2/K2 during rotation. | Verifier/MockMvc | Same verified principal, exact credential identity. |
| 19 | ID1 retired while ID2 remains ACTIVE. | Verifier | ID1 rejected, ID2 still passes. |
| 20 | Client sends truncated MAC or uppercase hex. | Parser/Verifier | Rejected by strict signature grammar. |
| 21 | Secret provisioned in Base64 yet code uses raw text bytes. | Golden/Verifier | Test catches mismatched HMAC key bytes. |

### 15.2 Timestamp, Nonce, Replay, and Retries

| # | Scenario | Priority Layer | Verdict to Prove |
| --- | --- | --- | --- |
| 22 | Timestamp `now - 300s`, MAC validly re-signed. | Verifier | Inclusive freshness PASS. |
| 23 | Timestamp `now - 301s`, MAC validly re-signed. | Verifier | Stale REJECT. |
| 24 | Timestamp `now + 30s`, MAC validly re-signed. | Verifier | Inclusive freshness PASS. |
| 25 | Timestamp `now + 31s`, MAC validly re-signed. | Verifier | Future skew REJECT. |
| 26 | Invalid UTC timestamp format or non-standard offset. | Parser/Verifier | Format rejected without silently parsing another profile. |
| 27 | Identical signed HTTP request replayed verbatim. | Verifier + Replay Store | Only first attempt claims nonce. |
| 28 | Two threads claim identical `credentialId,nonce`. | Concurrency | Exactly one winner within one JVM. |
| 29 | Two nodes claim identical `credentialId,nonce`. | Distributed | One winner per shared store consistency contract. |
| 30 | Nonce reused with changed timestamp/body and re-signed MAC. | Verifier | Rejected for same nonce/credential while entry lives. |
| 31 | Two different credential IDs using identical nonce. | Verifier/Store | Replay namespace scoped by credential per contract. |
| 32 | Nonce store times out before/after write. | Chaos | Fail closed, no Authentication issued. |
| 33 | Replay entry evicted before freshness expires. | Distributed | Test catches replay acceptance vulnerability. |
| 34 | Client retries same payment after timeout with new nonce/time/MAC, same idempotency key. | Integration/Business | Zero duplicate business side effects. |
| 35 | Client receives 429 post-nonce-claim and resends identical request. | Integration | Rejected as replay; must sign new attempt. |
| 36 | Quota keyed by raw `X-Key-Id` ahead of MAC. | Abuse/Security | Test catches key-owner quota poisoning. |

### 15.3 Spring Filter, SecurityContext, and Authorization

| # | Scenario | Priority Layer | Verdict to Prove |
| --- | --- | --- | --- |
| 37 | Fake authenticator returns verified identity. | Filter unit | SecurityContext holds right principal/authorities, downstream runs once. |
| 38 | Fake authenticator throws `BadHmacCredentials`. | Filter unit | 401; handler never runs, no identity in context. |
| 39 | Fake authenticator throws dependency unavailable. | Filter unit | 503; handler never runs, no fallback. |
| 40 | Malformed/duplicate header. | Filter unit | 400 before authenticator. |
| 41 | Empty body or body > 1 MiB. | Filter unit/MockMvc | 400 or 413; no business execution. |
| 42 | Handler reads `@RequestBody byte[]`. | MockMvc | Receives exact bytes hashed by verifier. |
| 43 | Handler throws `ServletException`. | Filter unit | `finally` clears SecurityContext. |
| 44 | Valid request A followed by bad-MAC request B on same thread. | MockMvc | No Authentication leaked from A to B. |
| 45 | HMAC PASS with `payments:read` calling POST needing `payments:write`. | MockMvc | **403**, not authentication failure. |
| 46 | HMAC PASS with authority targeting another principal's `merchantId` in body. | Business integration | Resource authorization rejects. |
| 47 | Filter registered in both Servlet and Spring Security. | Spring integration | Detects double invocation/nonce claim. |
| 48 | `permitAll` chain matches ahead of HMAC chain. | Spring integration | Test detects bypass; fix chain ordering. |
| 49 | Route skipped via `shouldNotFilter` lacking catch-all rule. | Spring integration | Test detects unprotected route. |
| 50 | Valid request under different context path/dispatcher. | Spring integration | Match/URI semantics obey deployment contract. |
| 51 | Async/error dispatch for one HTTP attempt. | Servlet integration | No second nonce claim or context leak; clear async profile. |
| 52 | Reusing old session only, new request lacks HMAC. | MockMvc | Denied due to `SessionCreationPolicy.STATELESS`. |

### 15.4 Wire-Level Gateway, Multi-Node, and Operations

| # | Scenario | Priority Layer | Verdict to Prove |
| --- | --- | --- | --- |
| 53 | Two raw `X-Key-Id` field lines with differing case. | Real gateway | Rejected before proxy merges. |
| 54 | HTTP/2 lowercased names with preserved values. | Real gateway | Consistent canonical verification. |
| 55 | `Host` and `:authority` reformatting across hops. | Real gateway | Trusted audience independent of self-declared headers. |
| 56 | Spoofed `X-Forwarded-Host` from Internet caller. | Real gateway | Does not alter tenant/audience. |
| 57 | Proxy rewrites `/api/payments` to another route. | Real gateway | Rejected or uses explicit signed logical-target contract. |
| 58 | Proxy decompresses or re-serializes JSON. | Real gateway | Rejects altered bytes or uses verified transform contract. |
| 59 | Conflicting/ambiguous HTTP framing. | Real gateway | Rejected ahead of handler; never rely on HMAC to fix framing. |
| 60 | Direct backend port access bypassing gateway. | Network/security integration | Blocked or enforces equivalent authentication. |
| 61 | CDN caches private auth response by shared URL. | Gateway/CDN | Never serves client A's data to B. |
| 62 | Registry revocation reaches only one region. | Distributed chaos | Tests propagation SLO/epoch, fails closed when needed. |
| 63 | Replay store regional partition. | Distributed chaos | Consistency matches stated guarantee. |
| 64 | Global secret manager/registry outage. | Failure injection | Never enables default secrets or anonymous allow. |
| 65 | Flood of invalid Key IDs, huge bodies/headers. | Load/DoS | Ingress caps ahead of crypto, bounded memory/latency. |
| 66 | Rate limiter down post-authentication. | Chaos | Follows approved fail-closed/degraded policy without corrupting business state. |
| 67 | Logs/traces at DEBUG during HMAC failure. | Security regression | Zero leakage of raw secrets, signatures/expected MACs, or sensitive bodies. |
| 68 | Concurrent rotation + client retry + nonce store failover. | E2E chaos | No auth/replay bypass; zero duplicate business payments. |

### Rules for Writing Assertions

On critical negative tests, never assert HTTP status alone. Assert a **vector of outcomes**:

```text
httpStatus
internalReasonCode (test-only / protected telemetry)
authenticatorCallCount
replayClaimCount
springAuthenticatedPrincipalPresent
authorizationDecision
businessHandlerCallCount
database/idempotency sideEffectCount
```

When the API intentionally hides internal causes externally, obtain `internalReasonCode` via a **test spy/verifier result** or authorized audit logs—never add it to public HTTP responses. This is the difference between **testing a security boundary** and "sending a request and checking an error code."

## 16. Debugging a Failing Test by Layer

| Symptom | Common Hypothesis | First Thing to Check |
| --- | --- | --- |
| JCA HMAC vector mismatch. | Wrong secret bytes, algorithm, or encoding. | Check key/message bytes and `HmacSHA256` against RFC vector without Spring. |
| Golden canonical hex differs. | CRLF vs. LF, trailing newline, body hash, header ordering. | Diff hex dumps of **test data**, not JSON objects. |
| Verifier unit PASS, MockMvc 400. | Duplicate/missing header, Content-Type, body cap, out-of-profile path/query. | Inspect HTTP adapter, `getHeaders`, and test-only status reasons. |
| Verifier unit PASS, MockMvc 401. | Key ID not provisioned in test, wrong secret, nonce already claimed by prior test, clock skew. | Fake clock/registry/replay isolation and exact lookup. |
| HMAC PASS, MockMvc 403. | Missing authority or URL/method authorization rule. | Check Spring Security Context and `hasAuthority`. |
| HMAC FAIL, MockMvc 200. | Filter bypassed by matcher/chain order or fake authenticator wired accidentally. | Ensure test invokes real verifier and inspect Spring `SecurityFilterChain`. |
| Handler sees empty body. | Filter read request input stream and forwarded original request. | Inspect replayable wrapper and body snapshot. |
| Valid request gets 401 replay on first attempt. | Filter claims nonce twice, client reused nonce, or shared store kept stale fixture. | Count filter/verifier/claim invocations; reset test namespace cleanly. |
| 401 test returns 500. | Exception from custom filter ahead of `ExceptionTranslationFilter` unhandled. | Verify `AuthenticationEntryPoint` is invoked directly on failure path. |
| Revoke works on node A, fails on B. | Stale credential state cache, propagation lag, missing fencing. | Test authoritative revision per region; never assume fresh cache. |
| Timeout test flaky/unreproducible. | Uses `sleep`, CI wall clock, or uncoordinated races. | Use `Clock.fixed`, latches/barriers, and deterministic store faults. |
| Payload >1 MiB accepted by filter. | Relies solely on `Content-Length`, chunked bodies, or unbounded wrapper. | Test raw HTTP chunked/no-`Content-Length` and actual byte caps. |
| HMAC passes locally, fails behind gateway. | Proxy rewrites URI/headers/body, context path, or HTTP/2 conversion. | Compare signed logical request at trusted ingress vs. backend. |
| Debug logs contain expected MAC/secret. | Overly verbose logging in interceptor/filter/exception handler. | Add redaction tests + secret scanning; never use real credentials. |

### Test Isolation and Avoiding Flaky Tests

- **Every test** needs an independent credential/nonce namespace or controlled replay-store reset; never let a prior test cause the next test's nonce to look duplicated.
- Pin `Clock.fixed` for freshness and `expiresAt` boundaries rather than `Instant.now()` in tight boundary assertions.
- Never use `Thread.sleep` to trigger races: use `CountDownLatch`/barriers and fake stores with deterministic blocking points.
- Concurrency tests must **await `Future.get()`** to surface worker-thread exceptions; count successes only after all workers finish.
- Never run test secrets or fixed nonces against environments **sharing replay storage with staging/production**; keep test fixtures isolated.
- Integration tests involving large bodies/DoS must cap timeouts, resources, and request rates so CI never becomes an unbounded load generator.

### Example of Misinterpreting Status Codes

A request missing `X-Signature` might receive `400 Bad Request` from a filter for malformed signed fields. A request with a **grammatically valid yet wrong** signature typically returns `401 Unauthorized`. A valid HMAC lacking `payments:write` typically returns `403 Forbidden`. A timed-out nonce store may return `503 Service Unavailable`. `429 Too Many Requests` comes from rate-limiting policy; it **does not prove** the caller was unauthenticated.

These HTTP codes are an **illustrative profile mapping**, not a mandate that every HMAC API return identical codes. Even when choosing different codes, the system must **never grant verified identity or execute side effects** when security conditions fail.

## 17. Tiered Hands-on Exercises

### Exercise A — Testing the Custom Filter Properly with a Fake Authenticator

Given `HmacRequestFilter` in Section 6, write JUnit 5 tests verifying:

1. Fake authenticator returns `VerifiedIdentity("integration-a","merchant-a",...)`; filter builds an authenticated `Authentication` with the right authorities.
2. Chain receives exact bytes `{"paymentId":"P-42"}` even though the filter read the input stream.
3. Chain runs **exactly once**.
4. After response or downstream exception, `SecurityContextHolder.getContext().getAuthentication()` no longer holds the request's principal.
5. Fake authenticator throws error → chain does **not** run, and response carries the expected status.

**Passing criteria:** assertions cover identity, authorities, downstream call count, body bytes, and cleanup—never merely HTTP 200.

### Exercise B — Valid Signature Yet Credential SUSPENDED

Create a test credential with a valid Key ID and secret. Set `state=SUSPENDED`; sign a request with the **exact secret**, valid MAC, fresh timestamp, and new nonce. The verifier must reject **for lifecycle state**, not `BAD_MAC` or stale timestamp.

After transitioning `SUSPENDED → ACTIVE` via a control plane with revision/approval, generate a **new signed HTTP attempt**. Explain why **resuming** cannot invalidate previously signed requests whose old nonces are unclaimed and timestamps remain fresh; if stronger guarantees are needed, design a **signed credential epoch** in a new profile.

### Exercise C — Testing Timestamps Properly

With `serverNow = 2026-11-28T10:00:00Z`, create six signed requests at -301s, -300s, -299s, 0s, +30s, and +31s. **Re-sign the MAC** for each timestamp using distinct nonces. Test inclusive boundaries and verify status/reason. Explain why editing the timestamp while keeping the old MAC does not properly test freshness policy.

### Exercise D — Replay Race Across 32 Threads

Holding credential ID and nonce fixed, have 32 threads call `ReplayStore.claim` concurrently at a fixed test timestamp. Prove exactly one winner **within one JVM**. Next, scale to two Spring Boot replicas sharing one nonce store and determine the consistency guarantee. If two standalone nodes both admit the request, where is the bug?

### Exercise E — Credential Rotation and Key ID Swapping

Provision two credentials ID1/K1 and ID2/K2 sharing `principalId=merchant-a`. Write tests:

```text
ID1/K1, ACTIVE                   -> authenticate
ID2/K2, ACTIVE                   -> authenticate
ID2 + signature created with K1 -> reject
ID1 + secret K2                 -> reject
ID1, REVOKED, correct K1 MAC     -> reject
ID2, ACTIVE, correct K2 MAC      -> authenticate
```

Both credentials yield the same authenticated principal yet carry **distinct immutable credential IDs**; replay namespaces and audits must record the exact signing credential.

### Exercise F — MockMvc Authentication vs. Authorization

Build `POST /api/payments` requiring authority `payments:write`. Prepare:

- A **bad-MAC** request for a real credential granted `payments:write`.
- A **valid-MAC** request for a credential granted only `payments:read`.
- A **valid-MAC** request with `payments:write` where the merchant in the payment belongs to another account.

Test outcomes **401**, **403 in Spring Security**, and **403/denial in business authorization** respectively. Prove the handler/payment processor creates zero side effects in every failure case.

### Exercise G — Header Confusion Across a Gateway

Send two field lines `X-Key-Id` and `x-key-id` with differing values through a reverse proxy to Spring Boot. Check:

1. Does the gateway reject before merging?
2. How many values does Servlet `getHeaders("X-Key-Id")` observe?
3. Can the filter detect wire-level duplicates once already merged?
4. If the proxy picks first and the backend picks last, does the identity/HMAC boundary break?

**Passing criteria:** configure and test at ingress as needed, never claiming MockMvc alone verifies raw HTTP framing.

### Exercise H — Exhausted Body Stream

Have a filter call `request.getInputStream().readAllBytes()` and forward the original `request` to a `@RequestBody` controller. Write a test proving the body is lost, then fix it with a **bounded repeatable wrapper**. Add cases for bodies > 1 MiB and chunked bodies lacking `Content-Length` through a real HTTP server.

### Exercise I — Double Filter Registration

A developer annotates `HmacRequestFilter` with `@Component` and also calls `http.addFilterBefore(filter,...)`. Count `authenticate()` and `ReplayStore.claim()` invocations per HTTP attempt. Fix the configuration so the filter lives strictly inside the Spring Security chain; if a filter bean is needed, use `FilterRegistrationBean#setEnabled(false)`.

### Exercise J — Failure Injection After Nonce Claim

The replay store claims a nonce, then the rate limiter or business dependency times out. The client receives 503/429 and retries. Design the flow:

```text
Attempt 1: idem=I1, timestamp=T1, nonce=N1, signature=S1
  -> HMAC PASS, N1 claimed, later layer fails

Attempt 2: idem=I1, timestamp=T2, nonce=N2, signature=S2
  -> HMAC/freshness/replay PASS, business idempotency handles I1
```

Explain why retrying Attempt 1 verbatim gets rejected as a replay, why you **never delete N1** to "allow retry," and why the idempotency key must not change to I2 when the logical payment is identical.

### Exercise K — Multiple SecurityFilterChains

An application uses HMAC on `/api/payments/**`, OAuth2 bearer on `/api/users/**`, and a catch-all deny rule. Test path/method combinations, bearer-only requests hitting HMAC-only paths, HMAC-only requests hitting bearer paths, requests missing both, and requests carrying both bearer and HMAC headers.

Diagram chain `@Order` and show why an overly broad `permitAll()` chain can cause an **auth bypass** even when the HMAC filter implementation itself is flawless.

### Exercise L — Designing a Practical Test Pyramid

Given a production service with 10 client SDKs, 3 Spring Boot replicas, a Redis nonce store, and an API gateway, propose:

1. Golden fixtures pinned across all SDKs.
2. Unit tests for verifier, `Clock`, credential lifecycle, and constant-time comparator usage.
3. Filter/MockMvc tests for context, 401/403, body, and chain ordering.
4. E2E proxy tests for HTTP/1.1/2, URIs, duplicate headers, and body transforms.
5. Chaos/distributed tests for nonce races, Redis failover, and key-revocation propagation.
6. Mandatory release gates before deploying a canonical signature version change.

Answers should specify **expected verdict, side-effect assertions, execution environment, and failure owner** for every layer. Do not turn every unit test into a slow E2E test, yet never substitute mock successes for cryptographic verification.

## 18. Checklist for Testing a Custom HMAC Authentication Filter

### A. Before Writing Tests

- [ ] Confirmed **Servlet/Spring MVC** vs. WebFlux and chose the matching filter abstraction.
- [ ] Defined a **signature profile/version** specifying method, URI/query, audience, signed fields, body digest, algorithm, encoding, and canonical separators.
- [ ] Prepared test-only secrets, canonical Key IDs, timestamp/nonce fixtures, and **golden expected canonical bytes** independent of the code under test.
- [ ] Defined status mapping (400/401/403/413/429/503) and where business logic must not execute.
- [ ] Set up `Clock.fixed` and fake registry/nonce stores for deterministic unit tests.
- [ ] Listed trust boundaries: client, ingress/gateway, servlet container, HMAC verifier, SecurityContext, authorization, and business transaction.

### B. Verifier Unit Tests

- [ ] Verified JCA `Mac.getInstance("HmacSHA256")` against known vectors and expected digests.
- [ ] Compared canonical bytes byte-for-byte, LF/CRLF, final newline, and signed header ordering.
- [ ] Treated Key ID as a public hint with **exact/case-sensitive** lookup to one credential; no default secret or scanning secrets on MAC failure.
- [ ] Changing method/path/Key ID/signed header/body while keeping MAC rejects.
- [ ] Compared full 32-byte HMAC using `MessageDigest.isEqual`, strict lowercase hex, no truncation.
- [ ] Credential `ACTIVE`/`SUSPENDED`/`REVOKED`, `notBefore`, `expiresAt`, audience, operation, and version all have negative cases **with valid MACs**.
- [ ] Timestamps signed and tested at -301/-300/0/+30/+31 seconds against server clock and documented inclusive bounds.
- [ ] Nonces follow grammar/Base64URL and are fresh per attempt; parser rejects malformed/padded/noncanonical values.
- [ ] Nonce is claimed only after MAC and timestamp/policy pass, never poisoned by bad-MAC requests.
- [ ] Shared replay store supports atomic claims, sufficient TTL, and credential namespacing, tested for duplicates, outages, eviction, and races.
- [ ] Key rotation ID1/K1 and ID2/K2 share principal without secret fallback.

### C. Filter and Servlet Adapter Unit Tests

- [ ] Filter reads body **within bounds**, rejects empty bodies if required by profile, and rejects over-cap bodies even with untrusted `Content-Length`.
- [ ] Adapter verifies all signed headers are present and non-duplicate; rejects control chars and out-of-grammar values.
- [ ] Filter passes a **wrapper holding exact verified body bytes** to controller/downstream.
- [ ] Fake authenticator PASS → authenticated `Authentication` carries server-derived principal/authorities and `null` credentials.
- [ ] Fake authenticator FAIL → 401 / malformed 400 / unavailable 503 per contract, **never** calls downstream.
- [ ] Context is cleared even when downstream throws; next request inherits no principal.
- [ ] Never creates `Authentication` from unverified Key ID/header principals.
- [ ] Filter runs exactly once per HTTP attempt under dispatch policy; never double-registered across servlet and security chains.
- [ ] Blocks unsupported methods/targets/queries/content encodings; no out-of-profile normalization.

### D. Spring Security + MockMvc

- [ ] `SecurityFilterChain` is loaded in the test context; `MockMvc` does not bypass filter chains via standalone setup.
- [ ] Tested matchers/`@Order`, multiple chains, catch-all rules, and `permitAll` bypasses.
- [ ] Real verifier integration test accepts a valid HMAC fixture with an ACTIVE credential and fresh nonce.
- [ ] Bad MAC, inactive key, stale/replayed request → unauthenticated, zero handler execution.
- [ ] Valid HMAC + missing authority → **403**, never confused with 401.
- [ ] Valid HMAC + authority yet not resource owner → business authorization rejects.
- [ ] Controller receives verified `@AuthenticationPrincipal` and exact body bytes.
- [ ] Custom filter calls `AuthenticationEntryPoint` appropriately rather than assuming downstream `ExceptionTranslationFilter` catches everything.
- [ ] Stateless session test: second request must sign itself and cannot reuse prior session/request to bypass.
- [ ] Filter errors never write raw secrets/signatures/bodies to responses or logs.

### E. Gateway, Distributed State, and Operations

- [ ] E2E tests cover raw duplicate signed headers, encoded paths, HTTP/1.1↔HTTP/2, `Host`/`:authority`, header case/values, and request framing.
- [ ] Trusted audience/route cannot be controlled by caller-supplied `X-Forwarded-Host`/`X-Original-URI`.
- [ ] Gateway/body transforms are explicitly versioned or rejected; never verify MAC on body A while handler processes body B.
- [ ] Direct backend access and post-gateway identity header spoofing are blocked.
- [ ] Real multi-instance nonce claiming uses a shared atomic store; tested for regional partitions/failover rather than just `ConcurrentHashMap`.
- [ ] Credential revocation/suspension propagation is tested against committed security SLAs; stale policy caches never keep accepting silently.
- [ ] Store unavailability/unknown outcomes **fail closed**; no anonymous allow or default secret.
- [ ] Pre-auth size/IP/global limits protect ahead of HMAC; never deduct authenticated client quotas by unverified Key ID.
- [ ] Retries after 429/timeout use fresh nonce/time/MAC and preserve business idempotency key; zero duplicate side effects.
- [ ] Tests verify log/metric redaction, cardinality, latency, memory pressure, and DoS scenarios in safe environments.
- [ ] Suite combines deterministic unit tests, MockMvc security integration, real gateway tests, and distributed failure-injection tests.
- [ ] Mutation tests removing MAC/state/nonce/authz checks cause tests to FAIL rather than merely inflating test counts.

## 19. Summary

**Testing a custom filter** for HMAC authentication in Spring Security means verifying **a chain of security decisions**, not checking that one function returns a boolean or one endpoint returns 200. Requests must progress from **untrusted HTTP fields** through bounded parsing, canonical bytes, exact credential lookup, HMAC-SHA256, and timestamp/nonce checks before becoming an **authenticated principal** inside `SecurityContextHolder`. Only afterwards may Spring Security and business logic perform **authorization and idempotency**.

Test layers complement one another: **golden fixtures** catch byte-level HMAC errors, **verifier unit tests** catch credential/time/nonce flaws, **filter unit tests** verify context/body/error behavior, **MockMvc** verifies filter chains and 401/403, and **real gateway/distributed tests** expose HTTP parser mismatches, double registration, replay races, and failures impossible to fully simulate inside a single JVM.

**Key takeaway:** a custom filter is only trustworthy when tests prove that **invalid MACs or invalid credentials never create an authenticated principal**, **valid MACs lacking permissions produce zero side effects**, **every nonce is admitted at most once under the consistency contract**, and **controllers process the exact signed bytes**. Any case that cannot be safely verified—from duplicate headers and stale policies to unavailable nonce stores—must be rejected under a tested and monitored fail-closed policy.
