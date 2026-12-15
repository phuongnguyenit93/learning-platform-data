# Authentication Filter in Spring Security for HMAC Request Authentication

## Learning Objectives

After completing this lesson, the learner will be able to:

- Explain the role of an **authentication filter** in Spring Security: turning an untrusted HTTP request into a verified `Authentication`, placed into `SecurityContext` for **the current request**, before Spring Security makes authorization decisions.
- Choose the right position for the filter inside **`SecurityFilterChain`**, distinguishing `FilterChainProxy`, `OncePerRequestFilter`, `SecurityContextHolderFilter`, `ExceptionTranslationFilter`, and `AuthorizationFilter`.
- Design an **HMAC authentication filter for the Servlet stack** (Spring Boot 3.x / Spring Security 6.x, `jakarta.servlet`): read `Authorization: HMAC-V1`, validate syntax, read the raw body with size bounds, construct the server canonical request, and verify HMAC-SHA256.
- Avoid the pitfall of reading the body before the controller: `ContentCachingRequestWrapper` **does not automatically create a re-readable input stream** once a filter has consumed the stream; understand when a **repeatable-body wrapper** or boundary verification prior to body transformation is needed.
- Use `Mac.getInstance("HmacSHA256")` and `MessageDigest.isEqual` over **32 raw tag bytes**, select secrets by exact `(environment,audience,tenantId,clientId,keyId)`, and enforce key state/expiration using the server clock.
- Prevent replay with signed timestamp + nonce, freshness validation, **atomic nonce claim** before business side effects, and choose namespaces/TTLs that do not inadvertently reset during key rotation.
- Configure a **stateless SecurityFilterChain** without relying on HTTP sessions, without double-registering the filter via auto-registration, and without silently permitting anonymous/fallback access when a signature is missing.
- Build a `VerifiedPrincipal` from the verified key record; separate **HMAC authentication** from **authorization by tenant, route, action, and resource owner**.
- Build a test matrix covering Spring `MockMvc`, filter ordering, duplicate headers, exception mapping, proxies/gateways, multi-replica nonce stores, and failure/rotation scenarios.

**Context:** This lesson belongs to the **Spring Security** chapter, topic **Authentication filter**, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers designing HTTP request authentication with **HMAC using a shared secret and canonical request** comprising HTTP method, URI, and signed headers/body per a signing contract; learners practice signature verification, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

> This lesson uses **Spring MVC/Servlet** with `jakarta.servlet` APIs and Spring Security 6.x `SecurityFilterChain` DSL, **not Spring WebFlux** (`SecurityWebFilterChain`/`WebFilter`). Newer Spring versions may alter DSL details; verify against your project's API when integrating. `HMAC-V1` and the canonical profile `hmac-spring-filter-v1` below are **illustrative self-designed protocols**, not a universal standard format for all HMAC APIs.

## 1. What Problem Does an Authentication Filter Solve?

A Spring MVC application serves `POST /api/hmac/orders`. Partners send requests with an HMAC tag; Spring Security must reject unauthenticated requests **before the controller creates an order**.

Desired flow:

```text
HTTPS request
   |
   v
Gateway / Servlet container
   |
   v
Spring Security FilterChainProxy
   |
   v
HmacAuthenticationFilter
   |- Validate HTTP framing/header cardinality (trusted adapter)
   |- Parse clientId, keyId, timestamp, nonce, signature
   |- Lookup secret/key state by exact scope
   |- Server canonical bytes + HMAC verification
   |- Shared nonce claim
   |- Set authenticated SecurityContext
   |
   v
AuthorizationFilter / @PreAuthorize
   |
   v
Controller -> Domain service -> Tenant/resource authorization
                                   -> Idempotency -> Transaction
```

**Authentication** answers "Who has demonstrated possession of the right HMAC secret for this request, under which key record?". **Authorization** answers "Is the authenticated principal allowed to perform this operation on this resource?".

If you only verify signatures inside controllers while bypassing Spring Security context:

- `@PreAuthorize`, authorization rules, and auditing layers struggle to rely on a consistent identity.
- Authentication errors easily get mixed up with business errors.
- Other endpoints or async/forward dispatches may miss verification checks.
- Code risks treating an unauthenticated `X-Client-Id` directly as the principal.

A filter is the right place to **establish a centralized authentication boundary**. However, the filter **does not make requests safe by itself** if HTTP parsing/canonicalization and backend authorization remain inconsistent.

## 2. Role of Each Spring Security Component

| Component | Role | Notes for HMAC |
|---|---|---|
| `DelegatingFilterProxy` | Bridge from Servlet filter registration to Spring Security | Not where HMAC logic belongs |
| `FilterChainProxy` | Selects the first `SecurityFilterChain` matching the request | Matchers and fallback must be configured explicitly |
| `SecurityFilterChain` | Ordered list of security filters | The HMAC filter must run **before authorization** |
| `OncePerRequestFilter` | Base class helping prevent duplicate filter execution within a dispatch per contract | Does **not** authenticate, cache bodies, or guarantee global exactly-once execution on its own |
| `SecurityContextHolderFilter` | Prepares and clears `SecurityContext` along the chain lifecycle | In Spring Security 6, does not persist context by default after code sets it |
| `UsernamePasswordAuthenticationFilter` | Handles form login when enabled | Used as an **ordering anchor**; does not imply the API enables form login |
| `ExceptionTranslationFilter` | Converts certain exceptions from downstream filters into entry-point/access-denied responses | Filters placed **before** it must handle their own authentication failures |
| `AuthorizationFilter` | Enforces the chain's authorization policy | Must observe the verified `Authentication` |
| `AuthenticationEntryPoint` | Generates authentication failure responses, typically 401 | Never leak secrets or key existence |
| `SecurityContextHolder` | Holds the context per current strategy, typically thread-local | Never store secrets in context; never assume automatic propagation across all async threads |

### How Does `OncePerRequestFilter` Differ from `AuthenticationFilter`?

A credential scheme can be implemented via:

1. **`OncePerRequestFilter`**: parses HTTP directly, calls the verifier, constructs `Authentication`, sets `SecurityContext`, and handles failures. Well suited for **seeing the entire pipeline clearly**, especially when preserving raw body bytes.
2. **`AuthenticationFilter` + `AuthenticationConverter` + `AuthenticationManager`/`AuthenticationProvider`**: the converter turns the request into an unauthenticated token, the provider verifies it; Spring's filter supports success/failure handlers. Well suited for modular separation in larger products.
3. **`AbstractAuthenticationProcessingFilter`**: base class combining a matcher and auth manager, usable for specialized protocols.

**This lesson uses `OncePerRequestFilter`** to expose every trust boundary clearly. Simply subclassing a filter does not make Spring invoke your verifier automatically; you must **register it in the right `SecurityFilterChain` and establish the context after verification succeeds**.

## 3. Filter Ordering and Common Pitfalls

### The Filter Must Run Before Authorization

```mermaid
flowchart TD
    A["Servlet request"] --> B["SecurityContextHolderFilter"]
    B --> C["HmacAuthenticationFilter<br/>added to SecurityFilterChain"]
    C --> D{"HMAC + nonce pass?"}
    D -- No --> E["AuthenticationEntryPoint: 401<br/>or 503 on dependency failure"]
    D -- Yes --> F["SecurityContext holds authenticated token"]
    F --> G["ExceptionTranslationFilter"]
    G --> H["AuthorizationFilter"]
    H --> I{"Authorized for endpoint?"}
    I -- No --> J["403 or 401 depending on auth state"]
    I -- Yes --> K["MVC Controller / method authorization"]
    K --> L["Resource-level authorization + idempotency"]
```

Common configuration pattern:

```java
http.addFilterBefore(
    new HmacAuthenticationFilter(verifier, entryPoint),
    UsernamePasswordAuthenticationFilter.class
);
```

This insertion point places the HMAC filter **ahead of standard form-login authentication filters** and ahead of `AuthorizationFilter` in the sample setup. Do not infer that `UsernamePasswordAuthenticationFilter` must actually exist in the chain: Spring Security maintains a known filter order table. **Inspect your actual chain configuration**, especially when adding OAuth2/Bearer/Basic/other custom filters.

### Why Might `ExceptionTranslationFilter` Miss Errors from a Custom HMAC Filter?

A filter placed **upstream** of `ExceptionTranslationFilter` invokes `chain.doFilter(...)`. `ExceptionTranslationFilter` only handles exceptions from **the portion of the chain running after its own position**, and does not reach backward to catch exceptions thrown before it was invoked.

Therefore, **do not** assume "throwing `BadCredentialsException` in an earlier filter always makes Spring return 401." In this lesson's filter:

- Catch `AuthenticationException` specifically from **the HMAC verification step**.
- Call `AuthenticationEntryPoint.commence` or write an intentional error response.
- `return`, **never invoking the controller or next chain** after failure.
- **Do not wrap `chain.doFilter` in a broad catch** that turns downstream permission or business errors into "invalid HMAC."

### Avoiding Double Filter Registration

If a `Filter` subclass is also a `@Component`/`@Bean` in Spring Boot, Boot can **auto-register** it as a Servlet filter **outside** the Spring Security chain. If you also pass that same instance to `addFilterBefore(...)`, requests can traverse it twice, leading to reading the body twice, claiming the nonce twice, and confusing 401 errors.

**In the example:** instantiate the filter **directly inside the `SecurityFilterChain` factory method**, and **do not** declare it as a standalone `@Bean Filter`. If you need it as an injectable bean, suppress Servlet auto-registration via a disabled `FilterRegistrationBean` and ensure only a single security filter path executes.

## 4. Locking Down the HMAC Contract Before Writing Spring Code

Illustrative HTTP request (all `<...>` values are placeholders):

```http
POST /api/hmac/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-alpha
Idempotency-Key: order-alpha-001
Authorization: HMAC-V1 client="integrator-7", keyid="k2", ts="<epoch-seconds>", nonce="<22-base64url-chars>", sig="<43-base64url-chars>"

{"orderId":"A-42","amountMinor":120000}
```

**Lesson profile:**

- Method must be `POST`; raw request URI must be `/api/hmac/orders`; **no query string**.
- Fixed public `Host` `api.example.test`; resolving Host behind a gateway is the responsibility of a **trusted boundary**.
- Exactly one occurrence required for `Authorization`, `Host`, `Content-Type`, `X-Tenant-Id`, `Idempotency-Key`.
- `Content-Type` must be exact `application/json`, without guessing/accepting arbitrary charset variants outside the protocol.
- `Content-Encoding` absent or `identity`; do not silently decompress/re-serialize bodies in ways that alter canonical bytes.
- Raw body must be between 1 and **16,384 bytes**, bounded at the filter/ingress before large allocations.
- `client`, `keyid`, and `X-Tenant-Id` are **case-sensitive** ASCII identifiers matching `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`.
- `ts` is Unix epoch seconds in ASCII decimal with no leading zeros, within a **±300-second** window of the server clock.
- `nonce` is 16 random bytes → unpadded Base64URL **22 chars**; `sig` is the full 32-byte HMAC-SHA256 tag → unpadded Base64URL **43 chars**.
- Scheme `HMAC-V1` and auth-param names are **case-insensitive**, while values are case-sensitive; the profile accepts only **one fixed order/spacing serialization** to prevent parser ambiguity.
- `environment=production` and `audience=orders-api` are configured **server-side**, never read from untrusted request headers.

### Canonical Text, Byte-Level

```text
hmac-spring-filter-v1
POST
/api/hmac/orders
host:api.example.test
content-type:application/json
x-tenant-id:tenant-alpha
idempotency-key:order-alpha-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:integrator-7
keyid:k2
ts:<epoch-seconds>
nonce:<22-base64url-chars>
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Rules that must never be silently altered:**

1. Lines are separated by **LF 0x0A**, with **no trailing newline**.
2. Canonical text is encoded as **UTF-8 without BOM**; never use `System.lineSeparator()`.
3. `body-sha256` is `SHA-256` over **exact raw HTTP body bytes** after HTTP framing ends, prior to any JSON parsing/serialization.
4. `host`, signed header values, and raw target must match **what the backend actually processes**; gateway rewrites require an explicit contract.
5. `environment`/`audience` provide server-side domain separation, binding policy to service/region.
6. `client`, `keyid`, `ts`, `nonce` are values after strict parsing; `sig` is **excluded** from canonical text since it is the value being computed.
7. There is no `alg=none`, `skipBody`, or client-controlled unsigned header option.

```text
digest  = SHA256(rawBodyBytes)
message = UTF8(canonicalText)
tag     = HMAC-SHA256(secretFromExactKeyRef, message)
sig     = Base64URL_NoPadding(tag)    // 32 bytes -> 43 chars
```

**Important:** the tenant ID is signed and the key directory looks up `(environment,audience,tenantId,clientId,keyId)`. Before HMAC passes, tenant/client/key ID are merely **candidate lookup hints**. Only afterward are the issuer-bound principal and tenant attached.

## 5. Why Is Reading the Request Body in a Filter Error-Prone?

In the Servlet API, `HttpServletRequest.getInputStream()` typically represents **a single-read body stream**. Once a filter reads it to EOF to compute SHA-256, a downstream controller's `@RequestBody` may see **an already consumed stream**.

### Anti-Pattern: Reading the Whole Body Then Passing the Original Request Downstream

```java
// WRONG: the controller typically cannot re-read the input stream.
byte[] raw = request.getInputStream().readAllBytes();
byte[] digest = MessageDigest.getInstance("SHA-256").digest(raw);
filterChain.doFilter(request, response); // @RequestBody may be empty
```

This snippet also reads without a size bound, creating memory-pressure/DoS risk.

### `ContentCachingRequestWrapper` Does Not Automatically Make the Stream Repeatable

`ContentCachingRequestWrapper` is useful for **observing content after downstream layers read it**, yet if a filter **reads the entire body upfront**, wrapping and calling `chain.doFilter(wrapper, ...)` does not automatically rewind downstream `getInputStream()` like a fresh input stream.

**Lesson choice:** the filter reads the body **with a size cap**, then passes an `HttpServletRequestWrapper` down the chain whose `getInputStream()` and `getReader()` return new streams over **the stored `byte[]`**.

### Explicit Limitations to Note

- Buffering the body this way suits **small synchronous JSON requests**; buffering entire payloads is unsuitable for streaming/file uploads or nonblocking Servlet I/O without a dedicated design.
- `getInputStream()` and `getReader()` have distinct contracts/encodings. The sample wrapper illustrates **UTF-8 JSON only**, not multipart/form-data or async read listeners.
- Upstream filters/proxies may already have consumed/decompressed/transformed the body; a filter cannot "recover exact bytes" once the trust boundary is broken.
- Even with a 16 KiB app cap, the gateway should still enforce matching connection/body/header limits; app-level checks **do not replace** edge limits.

## 6. Java/Spring Security Example Architecture

The example set consists of **four separate Java files** in package `com.example.orders.security`:

1. `HmacVerifier.java`: parses Authorization, checks key lifecycle/timestamp, canonical HMAC, nonce store, and produces an authenticated token.
2. `ReplayableBodyRequest.java`: wrapper enabling the controller to re-read the body verified by the filter.
3. `HmacAuthenticationFilter.java`: `OncePerRequestFilter`, bounded body read, invokes verifier, selects 401/413/503, and sets `SecurityContext`.
4. `HmacSecurityConfiguration.java`: selects the chain for `/api/hmac/**`, enables stateless mode, configures filter order, and denies other routes by default in the example.

**Trusted dependencies assumed available:** an `HmacVerifier.KeyDirectory` resolving keys by scope, and an `HmacVerifier.NonceStore` providing **atomic insert-if-absent + TTL**, shared across all verifier replicas. No disguised "production database/KMS/Redis code" is included in the examples.

### 6.1. Domain Model and Verifier — `HmacVerifier.java`

```java
package com.example.orders.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.Principal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;

public final class HmacVerifier {
    private static final String VERSION = "hmac-spring-filter-v1";
    private static final String ENV = "production";
    private static final String AUDIENCE = "orders-api";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/api/hmac/orders";
    private static final String TYPE = "application/json";
    private static final int MAX_BODY = 16 * 1024;
    private static final long CLOCK_WINDOW = 300;
    private static final long MAX_EPOCH = 253402300799L;
    private static final Duration NONCE_TTL = Duration.ofSeconds(605);
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEMPOTENCY =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    // Fixed-order, fixed-spacing, quoted profile. Names case-insensitive,
    // values case-sensitive. Duplicate/extra params cannot full-match.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public record KeyRef(
            String environment, String audience, String tenantId,
            String clientId, String keyId) {}

    // SecurityContext and Authentication NEVER store the raw secret.
    public record VerifiedPrincipal(
            String tenantId, String clientId,
            String account, String keyId) implements Principal {
        @Override
        public String getName() {
            return account;
        }
    }

    public record KeyRecord(
            KeyRef ref, String account, KeyState state,
            Instant notBefore, Instant verifyUntil,
            byte[] secret, Collection<? extends GrantedAuthority> authorities) {

        public KeyRecord {
            if (ref == null || account == null || account.isBlank() ||
                    state == null || notBefore == null ||
                    verifyUntil == null ||
                    !notBefore.isBefore(verifyUntil) ||
                    secret == null || secret.length != 32 ||
                    authorities == null) {
                throw new IllegalArgumentException("Invalid key record");
            }
            secret = secret.clone();
            authorities = List.copyOf(authorities);
        }

        @Override
        public byte[] secret() {
            return secret.clone(); // Caller cannot mutate stored secret.
        }

        public boolean mayVerify(Instant now) {
            return (state == KeyState.ACTIVE ||
                    state == KeyState.VERIFY_ONLY) &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(verifyUntil);
        }
    }

    public record NonceScope(
            String environment, String audience, String tenantId,
            String clientId) {}

    public record SignedRequest(
            String method, String rawUri, String query,
            String host, String contentType, String tenantId,
            String idempotencyKey, byte[] rawBody) {
        public SignedRequest {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    private record Claims(
            String clientId, String keyId, String timestamp, String nonce) {}
    private record Parsed(Claims claims, byte[] suppliedTag) {}

    public interface KeyDirectory {
        Optional<KeyRecord> find(KeyRef ref);
    }

    public interface NonceStore {
        // Production: shared atomic claim and TTL, not a local HashSet.
        boolean claim(NonceScope scope, String nonce, Duration ttl);
    }

    public static final class HmacInfrastructureException
            extends RuntimeException {
        public HmacInfrastructureException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private final KeyDirectory keys;
    private final NonceStore nonces;
    private final Clock serverClock;

    public HmacVerifier(
            KeyDirectory keys, NonceStore nonces, Clock serverClock) {
        this.keys = java.util.Objects.requireNonNull(keys);
        this.nonces = java.util.Objects.requireNonNull(nonces);
        this.serverClock = java.util.Objects.requireNonNull(serverClock);
    }

    private static BadCredentialsException badCredential() {
        return new BadCredentialsException("Invalid HMAC credential");
    }

    private static byte[] decodeStrict(
            String value, Pattern grammar, int size) {
        if (value == null || !grammar.matcher(value).matches()) {
            throw new IllegalArgumentException("Bad Base64URL grammar");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (decoded.length != size ||
                !B64.encodeToString(decoded).equals(value)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long epochSeconds(String raw) {
        if (raw == null || !TS.matcher(raw).matches()) {
            throw new IllegalArgumentException("Bad timestamp grammar");
        }
        long t = Long.parseLong(raw);
        if (t > MAX_EPOCH) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return t;
    }

    private static Parsed parse(String authorization) {
        if (authorization == null || authorization.length() > 512) {
            throw new IllegalArgumentException("Bad Authorization length");
        }
        Matcher m = AUTH.matcher(authorization);
        if (!m.matches()) {
            throw new IllegalArgumentException("Invalid HMAC auth-param");
        }
        Claims claims = new Claims(
                m.group(1), m.group(2), m.group(3), m.group(4));
        epochSeconds(claims.timestamp());
        decodeStrict(claims.nonce(), NONCE, 16);
        return new Parsed(
                claims, decodeStrict(m.group(5), TAG, 32));
    }

    private static void validate(SignedRequest r) {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawUri()) ||
                r.query() != null ||
                !HOST.equals(r.host()) ||
                !TYPE.equals(r.contentType()) ||
                r.tenantId() == null ||
                !ID.matcher(r.tenantId()).matches() ||
                r.idempotencyKey() == null ||
                !IDEMPOTENCY.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > MAX_BODY) {
            throw new IllegalArgumentException("Invalid signed request");
        }
    }

    private static byte[] canonical(SignedRequest r, Claims c)
            throws GeneralSecurityException {
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String message = String.join("\n",
                VERSION,
                "POST",
                TARGET,
                "host:" + r.host(),
                "content-type:" + r.contentType(),
                "x-tenant-id:" + r.tenantId(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENV,
                "audience:" + AUDIENCE,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(bodyHash));
        return message.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeTag(
            byte[] temporaryKey, SignedRequest r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(temporaryKey, "HmacSHA256"));
            return mac.doFinal(canonical(r, c));
        } finally {
            // Best effort for THIS clone, not a JVM-wide zeroization proof.
            Arrays.fill(temporaryKey, (byte) 0);
        }
    }

    public Authentication authenticate(
            SignedRequest request, String authorization) {
        final Parsed parsed;
        try {
            parsed = parse(authorization);
            validate(request);
        } catch (IllegalArgumentException malformed) {
            throw badCredential();
        }

        Instant now = serverClock.instant();
        long nowSec = now.getEpochSecond();
        long t = epochSeconds(parsed.claims().timestamp());
        long delta = t - nowSec;
        if (nowSec < 0 || nowSec > MAX_EPOCH ||
                delta < -CLOCK_WINDOW || delta > CLOCK_WINDOW) {
            throw badCredential();
        }

        // tenantId/clientId/keyId are untrusted lookup hints UNTIL MAC pass.
        KeyRef ref = new KeyRef(
                ENV, AUDIENCE, request.tenantId(),
                parsed.claims().clientId(), parsed.claims().keyId());
        final Optional<KeyRecord> candidate;
        try {
            candidate = keys.find(ref);
        } catch (RuntimeException sourceUnavailable) {
            throw new HmacInfrastructureException(
                    "Key registry unavailable", sourceUnavailable);
        }
        KeyRecord key = candidate.orElseThrow(HmacVerifier::badCredential);

        // Never accept a mismatched owner/state, nor fall back to other keys.
        if (!ref.equals(key.ref()) || !key.mayVerify(now)) {
            throw badCredential();
        }

        final byte[] expected;
        try {
            expected = computeTag(
                    key.secret(), request, parsed.claims());
        } catch (GeneralSecurityException cryptoError) {
            throw new HmacInfrastructureException(
                    "HMAC provider unavailable", cryptoError);
        }
        if (!MessageDigest.isEqual(expected, parsed.suppliedTag())) {
            throw badCredential();
        }

        // Nonce namespace is tenant+client, NOT keyId.
        NonceScope scope = new NonceScope(
                ENV, AUDIENCE, key.ref().tenantId(),
                key.ref().clientId());
        final boolean fresh;
        try {
            fresh = nonces.claim(
                    scope, parsed.claims().nonce(), NONCE_TTL);
        } catch (RuntimeException storeUnavailable) {
            throw new HmacInfrastructureException(
                    "Replay store unavailable", storeUnavailable);
        }
        if (!fresh) {
            throw badCredential();
        }

        // Principal/authorities ONLY from trusted verified key record.
        VerifiedPrincipal principal = new VerifiedPrincipal(
                key.ref().tenantId(), key.ref().clientId(),
                key.account(), key.ref().keyId());
        return UsernamePasswordAuthenticationToken.authenticated(
                principal, null, key.authorities());
    }
}
```

### 6.2. What `HmacVerifier` Guarantees and Does Not Guarantee

**Shown in the code:**

- Client/tenant/key IDs are format-validated prior to lookup; `ENV`/`AUDIENCE` come strictly from the server.
- `KeyRef` isolates multiple tenants and key versions, with no try-all or fallback secrets.
- `KeyRecord.mayVerify` enforces `ACTIVE`/`VERIFY_ONLY` and a hard `verifyUntil` against **server `Clock`**, never using the signed timestamp as key lifetime.
- 16-byte nonce and full 32-byte signature are decoded/re-encoded as canonical Base64URL; timestamp is strict decimal.
- Canonical text signs tenant, client, key ID, timestamp, nonce, method/URI/Host, Content-Type, Idempotency-Key, and exact raw body digest.
- HMAC-SHA256 is computed via JCA; full tag comparison uses `MessageDigest.isEqual` (avoiding application-level early-exit comparisons).
- Nonce claim happens **after valid MAC**, before constructing the authenticated token.
- The token receives principal/authorities from the **verified key record**, never caller-declared roles.

**Not yet solved by this code:** HTTP framing, gateway rewrites, duplicate header ambiguities, real secret injection sources, distributed nonce stores, business authorization, idempotency transactions, and consistent revocation state across replicas. Those tasks belong to other components in the architecture.

### 6.3. Repeatable Body — `ReplayableBodyRequest.java`

```java
package com.example.orders.security;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

public final class ReplayableBodyRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    public ReplayableBodyRequest(
            HttpServletRequest original, byte[] verifiedBody) {
        super(original);
        body = verifiedBody.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                // This teaching wrapper supports synchronous I/O only.
                throw new IllegalStateException(
                        "Async/nonblocking body read is unsupported");
            }
        };
    }

    @Override
    public BufferedReader getReader() {
        return new BufferedReader(new InputStreamReader(
                getInputStream(), StandardCharsets.UTF_8));
    }

    @Override
    public int getContentLength() {
        return body.length;
    }

    @Override
    public long getContentLengthLong() {
        return body.length;
    }
}
```

**Warning:** this wrapper illustrates **synchronous JSON endpoints only**. It intentionally does not support `setReadListener` for nonblocking Servlet I/O; do not apply it verbatim to async controllers, streaming uploads, multipart forms, or requests with other encodings. The body is kept in RAM and `body.clone()` creates an extra copy; that is why the filter/ingress caps it at 16 KiB. In real applications, consider appropriate framework/body APIs, streaming hashing at a trusted boundary, or a separate verification model for large payloads.

### 6.4. Authentication Filter — `HmacAuthenticationFilter.java`

```java
package com.example.orders.security;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Enumeration;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilter extends OncePerRequestFilter {
    private static final int MAX_BODY = 16 * 1024;
    private final HmacVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            HmacVerifier verifier, AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    private static boolean exactlyOneHeader(
            HttpServletRequest req, String name) {
        Enumeration<String> values = req.getHeaders(name);
        if (values == null || !values.hasMoreElements()) return false;
        values.nextElement();
        return !values.hasMoreElements();
    }

    private static boolean atMostOneHeader(
            HttpServletRequest req, String name) {
        Enumeration<String> values = req.getHeaders(name);
        if (values == null || !values.hasMoreElements()) return true;
        values.nextElement();
        return !values.hasMoreElements();
    }

    private static void validateHeaderCardinality(
            HttpServletRequest request) {
        for (String name : new String[] {
                "Authorization", "Host", "Content-Type",
                "X-Tenant-Id", "Idempotency-Key"}) {
            if (!exactlyOneHeader(request, name)) {
                throw new BadCredentialsException(
                        "Invalid signed HTTP headers");
            }
        }
        if (!atMostOneHeader(request, "Content-Encoding")) {
            throw new BadCredentialsException("Invalid content encoding");
        }
        String encoding = request.getHeader("Content-Encoding");
        if (encoding != null &&
                !"identity".equalsIgnoreCase(encoding)) {
            throw new BadCredentialsException(
                    "Unsupported content encoding");
        }
    }

    private static final class BodyTooLarge extends RuntimeException {}

    private static byte[] readBounded(InputStream input)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] block = new byte[4096];
        int n;
        while ((n = input.read(block)) != -1) {
            if (n > MAX_BODY - output.size()) {
                throw new BodyTooLarge();
            }
            output.write(block, 0, n);
        }
        return output.toByteArray();
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        final byte[] body;
        final Authentication verified;

        // Only verify block is caught. Do NOT catch all of chain.doFilter().
        try {
            validateHeaderCardinality(request);
            if (request.getContentLengthLong() > MAX_BODY) {
                throw new BodyTooLarge();
            }
            body = readBounded(request.getInputStream());

            HmacVerifier.SignedRequest signed =
                    new HmacVerifier.SignedRequest(
                            request.getMethod(),
                            request.getRequestURI(),
                            request.getQueryString(),
                            request.getHeader("Host"),
                            request.getHeader("Content-Type"),
                            request.getHeader("X-Tenant-Id"),
                            request.getHeader("Idempotency-Key"),
                            body);
            verified = verifier.authenticate(
                    signed, request.getHeader("Authorization"));

        } catch (BodyTooLarge oversized) {
            response.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        } catch (BadCredentialsException failed) {
            // This filter sits BEFORE ExceptionTranslationFilter.
            // Do not leak key existence, exact MAC, or secret to caller.
            entryPoint.commence(
                    request, response,
                    new BadCredentialsException("Authentication failed"));
            return;
        } catch (HmacVerifier.HmacInfrastructureException unavailable) {
            // Key directory / crypto provider / nonce store cannot be trusted.
            // Fail closed instead of forwarding an unauthenticated request.
            response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        // Never mutate a previously shared/anonymous context in place.
        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified);
        SecurityContextHolder.setContext(context);

        try {
            // The controller receives exactly the body whose hash was signed.
            chain.doFilter(
                    new ReplayableBodyRequest(request, body), response);
        } finally {
            // The security chain also has context lifecycle handling;
            // local cleanup makes this custom filter's ownership explicit.
            SecurityContextHolder.clearContext();
        }
    }
}
```

### 6.5. Observing the Filter's Three Response Branches

| Condition | Behavior | Calls `chain.doFilter`? |
|---|---|---|
| Malformed/missing Authorization, bad HMAC, revoked/expired key, stale timestamp, duplicate signed header, replay | Calls `AuthenticationEntryPoint` → generic 401 | **No** |
| Body exceeds limit | `413 Payload Too Large` | **No** |
| Trusted key directory, JCA provider, or nonce store fails to respond reliably | `503 Service Unavailable` / fail closed | **No** |
| Valid HMAC + key state + timestamp + nonce | Creates `SecurityContext` then calls chain with repeatable body | **Yes** |
| Downstream authorization denial | `AuthorizationFilter`/method security handles it | Filter **does not convert it into a 401 HMAC error** |
| Downstream business exception | Error returned via appropriate MVC/security mechanism | Filter only clears `SecurityContext` at completion |

**Do not catch `Exception` around the entire `chain.doFilter`**. If downstream code throws `AccessDeniedException` or a business logic error, the filter must never swallow it and report "bad signature"; doing so can mask authorization bugs and corrupt audit logs.

**If the Servlet `InputStream` throws `IOException`**, the filter lets the error propagate to container/error handling; the request is **not** forwarded to the controller. Production should apply a reasonable exception logging/response policy without printing raw bodies or credentials.

### 6.6. SecurityFilterChain — `HmacSecurityConfiguration.java`

```java
package com.example.orders.security;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class HmacSecurityConfiguration {

    @Bean
    Clock hmacServerClock() {
        return Clock.systemUTC();
    }

    @Bean
    HmacVerifier hmacVerifier(
            HmacVerifier.KeyDirectory keys,
            HmacVerifier.NonceStore nonces,
            Clock hmacServerClock) {
        return new HmacVerifier(keys, nonces, hmacServerClock);
    }

    @Bean
    @Order(1)
    SecurityFilterChain hmacApiChain(
            HttpSecurity http, HmacVerifier verifier) throws Exception {
        AuthenticationEntryPoint entryPoint =
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);

        http
            .securityMatcher("/api/hmac/**")
            // Scope CSRF change ONLY to this stateless HMAC API.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                    sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .securityContext(sc ->
                    sc.securityContextRepository(
                            new NullSecurityContextRepository()))
            .exceptionHandling(ex ->
                    ex.authenticationEntryPoint(entryPoint))
            .authorizeHttpRequests(auth ->
                    auth.anyRequest().authenticated())
            // Direct construction: do NOT @Bean/@Component this Filter.
            .addFilterBefore(
                    new HmacAuthenticationFilter(verifier, entryPoint),
                    UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }

    // Example fallback: do not accidentally leave unmatched routes open.
    // Real applications may have separate, deliberately secured chains.
    @Bean
    @Order(2)
    SecurityFilterChain denyOtherRoutes(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth ->
                auth.anyRequest().denyAll());
        return http.build();
    }
}
```

**Points to read carefully from the configuration:**

- `securityMatcher("/api/hmac/**")` specifies **which chain handles the request**, not an automatic requirement applying HMAC across the whole application.
- `@Order(1)` selects the HMAC chain first; fallback `@Order(2)` **denies all** in this lesson so unmatched routes never become public accidentally.
- `sessionCreationPolicy(STATELESS)` and `NullSecurityContextRepository` ensure `HttpSession` is not used to retain authentication. Every HTTP attempt must be signed; sessions cannot bypass HMAC.
- `new HmacAuthenticationFilter(...)` is constructed **inside the chain**, preventing Boot from auto-registering it as a standalone Servlet filter.
- `@EnableMethodSecurity` enables `@PreAuthorize` on services/controllers; this annotation **does not replace** resource-level checks.
- `csrf(disable)` applies only to the stateless HMAC chain where credentials are not automatically attached by browsers like cookies. If the application has cookie/session-based endpoints, never disable CSRF globally.
- `AuthenticationEntryPoint` returns 401 on authentication errors; on permission denials for an authenticated caller, Spring Security can return 403 per handler/policy.
- The configuration code **does not define production `KeyDirectory`/`NonceStore` beans** because each deployment must connect to its actual key and nonce storage systems. Without a trusted implementation, **startup should fail**, never falling back to a hardcoded dev secret or local replay set.

## 7. SecurityContext and Authentication Principal: Never Put Secrets in Context

`SecurityContextHolder` holds a `SecurityContext` typically **bound to the request-processing thread**. The lesson uses:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verifiedAuthentication);
SecurityContextHolder.setContext(context);

try {
    chain.doFilter(replayableRequest, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

### What Should `Authentication` Contain?

| Attribute | Trusted Source | Allowed in `Authentication`? |
|---|---|---|
| `VerifiedPrincipal.tenantId` | `KeyRecord.ref` verified by HMAC | Yes |
| `VerifiedPrincipal.clientId` | `KeyRecord.ref` verified by HMAC | Yes |
| `VerifiedPrincipal.account` | Issuer/identity mapping in key directory | Yes |
| `VerifiedPrincipal.keyId` | Verified key version | Yes if needed for bounded auditing |
| `GrantedAuthority` | Trusted server-side entitlement registry | Yes, after policy evaluation |
| Raw HMAC secret | Secret manager/KMS/JCA temporary use | **No** |
| Expected HMAC tag | Verifier calculation result | **No** |
| Raw `Authorization` header | HTTP input carrying signature/timestamp/nonce | **No** |
| Caller-sent role/tenant not yet cross-checked | Untrusted input | **No** |

`UsernamePasswordAuthenticationToken.authenticated(principal, null, authorities)` is one way to create an authenticated token in the example. **Never** set `authenticated=true` on a token containing unverified HMAC inputs, and never take authorities from `X-Roles` or client JSON content.

### Stateless and Thread-Local Do Not Mean "All Threads Are Automatically Protected"

- Spring Security filters manage context per request/thread; `OncePerRequestFilter` does not guarantee single execution across **every async/error dispatch**.
- If controllers/services use `@Async`, custom thread executors, or reactive bridges, use **controlled context propagation** (such as `DelegatingSecurityContext...` where appropriate), or pass an explicit verified identity object.
- Never blindly send raw `SecurityContext` over a message broker or async job queue; pass only verifiable claims bound to service identity and hop security.
- Never use `ThreadLocal` carelessly to store secrets, and never propagate inherited security contexts to child threads without lifecycle cleanup.
- `SecurityContextHolderFilter` in Spring Security 6 assists lifecycle management, yet calling `setAuthentication` does not mean the context will be saved into a session. This lesson intentionally chooses **stateless**.

## 8. Authorization After HMAC: From Endpoint to Resource Owner

Putting an identity into `SecurityContext` only solves the first step. The following snippet illustrates method security:

```java
// Illustrative snippet inside a configured @RestController / @Service.
@PreAuthorize("hasAuthority('orders:create')")
public OrderReceipt createOrder(
        @AuthenticationPrincipal HmacVerifier.VerifiedPrincipal caller,
        CreateOrderCommand command,
        String idempotencyKey) {

    // The service continues checking permissions by action/tenant/resource.
    // caller.tenantId() comes from the verified KeyRecord.
    // Never trust X-Tenant-Id alone to query tenant data.
    return orderService.createForVerifiedTenant(
            caller.tenantId(), caller.account(),
            command, idempotencyKey);
}
```

This is an **integration snippet**, not a complete source file: `OrderReceipt`, `CreateOrderCommand`, and `orderService` are defined by the application.

**Never rely solely on annotations while skipping data-level authz.** For endpoints reading or updating orders:

```sql
SELECT id, tenant_id, amount_minor
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` must come from `VerifiedPrincipal`/**trusted authorization context**, not a raw request header chosen by the caller. Even when the tenant matches, the backend must still check **principal role/scope/operation** and business constraints.

### Errors That Must Be Kept Distinct

- Bad HMAC / unknown key / expired key → **authentication failure** (typically 401).
- Valid HMAC, but principal lacks `orders:create` → **authorization failure** (typically 403).
- Valid HMAC and valid authority, but order belongs to another tenant → **resource authorization failure**; never return another tenant's data.
- Valid HMAC/nonce, yet retry with the same `Idempotency-Key` already committed → **idempotency outcome**, not a replay attack if the attempt carries a new nonce.

## 9. Does Replay Protection Belong in the Filter or a Separate Layer?

### Timestamp Freshness and Atomic Nonce Claim

The filter calls the verifier at the **authentication step**. The verifier checks the signed timestamp `t` against:

\[
now-300 \le t \le now+300
\]

After the MAC passes, claim the nonce in the store:

```text
ReplayScope = (
  environment,
  audience,
  verifiedTenantId,
  verifiedClientId,
  canonicalNonce
)
```

Do not include `keyId` in the namespace if nonces must remain **non-reusable across k1→k2** for the same tenant/client. With a ±W time window, the nonce may need to be retained for **at least `2W + margin`** from the moment of claim. This profile chooses `605 s` = 2×300 + 5 seconds for the lab; production must account for clock drift, store TTL resolution, and failover.

Redis example illustrating the atomic principle:

```redis
SET replay:<encoded-scope>:<nonce> 1 NX EX 605
```

`SET NX EX` is atomic within a matching single Redis instance/consistency domain, yet **asynchronous replication/failover can lose a claim**, so it does not automatically provide cross-region exactly-once guarantees. The shared nonce store must offer semantics strong enough for your threat model. If a timeout leaves the claim outcome uncertain, **fail closed** before any business side effect.

### Why Claim the Nonce After HMAC?

If claimed early using untrusted `clientId/nonce`, an attacker could send junk MACs to exhaust or pre-occupy nonces belonging to another client/tenant. Correct pipeline:

```text
strict parse -> key scoped lookup -> verify state/timestamp
  -> canonical HMAC comparison -> atomic nonce claim
  -> authenticated SecurityContext -> authorization -> business
```

**Do not try to roll back a nonce claim after a 403/429/5xx response** unless a dedicated protocol has been analyzed for safety. For signed attempts that already passed HMAC, retries require a **new nonce, new timestamp, and new HMAC**.

### Nonce vs. Idempotency-Key

`Nonce` prevents re-accepting **the same signed attempt**. `Idempotency-Key` prevents re-executing **the same logical business operation** after the client signs a new attempt. When rotating from k1 to k2:

```text
Operation = create-order-A-42
Idempotency-Key = order-alpha-001  // kept unchanged

Attempt 1: keyid=k1, nonce=N1, ts=T1, sig=HMAC(K1,M1)
Attempt 2: keyid=k2, nonce=N2, ts=T2, sig=HMAC(K2,M2)
```

Both attempts may pass the authentication/replay gate if both keys are valid at verification time; the backend must use **tenant/principal/operation/idempotency-key + business fingerprint** to create at most one order.

## 10. Key Rotation and Secret Injection in a Spring Application

### Versioned Secrets Rather Than Swapping Values Under the Same Key ID

Example key records:

```text
KeyRef(production, orders-api, tenant-alpha, integrator-7, k1)
  -> Secret K1
  -> VERIFY_ONLY, verifyUntil = T2

KeyRef(production, orders-api, tenant-alpha, integrator-7, k2)
  -> Secret K2 (new, independent)
  -> ACTIVE, verifyUntil = T3
```

- `KeyRef` must map immutably to the exact secret material/algorithm policy.
- Clients switch to signing with K2; the server continues verifying K1 during the overlap **with a hard deadline**.
- `VERIFY_ONLY` is a **policy restricting the signer**, not proof that holders of K1 cannot generate new MACs; anyone holding K1 can still sign until the verifier stops accepting it.
- Once `serverNow >= verifyUntil`, k1 is rejected **even if the HMAC is mathematically valid**.
- Compromised keys must be **REVOKED immediately**, without waiting for an overlap window.
- Never "rescue" a `keyid=k2` request with a bad tag by trying K1: an explicit key ID selects **only one secret**.

### Secret Injection

The `KeyDirectory` source must use **workload identity + allowlisted secret references**, such as a secret manager, KMS/HSM, or protected volume. Never:

- Hardcode K1/K2 in `@Configuration`, public `application.yml`, git, Docker images, or test logs.
- Take `X-Secret-Path`/`keyId` from HTTP and concatenate it into an arbitrary file path or provider resource name.
- Place raw secrets into `Authentication.credentials`/`principal` or metrics.
- Fall back to a dev secret when KMS is unavailable; if trusted key state cannot be determined, **fail closed**.

### Caching Key State Across Multiple Application Replicas

A local `Map<KeyRef, KeyRecord>` speeds up reads, yet if the key directory marks K1 `REVOKED`, a replica still caching `VERIFY_ONLY` will continue accepting a holder of K1. For reliable revocation:

1. Versioned policy/key snapshots and hard verification deadlines against the server clock.
2. Cache invalidation/push or bounded freshness; quarantine instances that fail to update past the revocation barrier.
3. Key rotation: **provision K2 across the entire fleet before the client signs with K2**.
4. Failover/restore must never resurrect K1 from an old backup for re-acceptance.
5. Monitor per-key acceptance after revocation; do not check only a single node.

**A stateless `SecurityContext` does not solve stale key caches**: a brand-new context for each request can still be built from an outdated key record.

## 11. Proxies/Gateways and Signed Request Semantics

Outside the Spring filter, HTTP may already have been altered:

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC Client
    participant G as Public Gateway
    participant F as Spring Authentication Filter
    participant K as Key Directory / Nonce Store
    participant A as Authorization + Controller
    C->>C: Build canonical request and HMAC signature
    C->>G: TLS HTTP request + Authorization
    G->>G: Validate HTTP framing, duplicates, limits
    G->>F: Forward trusted HTTP snapshot
    F->>K: Lookup scoped key/version
    K-->>F: Trusted key material + state
    F->>F: Rebuild canonical from received method/URI/headers/body
    F->>F: HMAC-SHA256 compare, timestamp window
    F->>K: Atomic nonce claim after MAC
    K-->>F: Fresh / duplicate
    alt Authentication fails
        F-->>G: 401 / 503, no chain continuation
        G-->>C: Error response
    else Authentication passes
        F->>A: Verified SecurityContext + replayable raw body
        A->>A: Tenant/resource authorization + idempotency
        A-->>G: Business response
        G-->>C: Response
    end
```

| Scenario | Dangerous Failure | Mitigation |
|---|---|---|
| Gateway replaces public Host with internal Host | Client signs a different host than verifier sees | Verify at edge or forward trusted public authority snapshot |
| Caller sends `X-Forwarded-Host` | Caller picks audience/host lookup | Strip/overwrite at ingress; never read untrusted forwarded headers |
| Path decoding/normalization mismatch | Spring controller runs route B while HMAC signed route A | Lock down raw target contract; reject ambiguity; test encoded slashes/`%2F` |
| Query parameter reordering | One side canonicalizes differently | This profile rejects queries; other profiles must define canonical query rules |
| HTTP/2 `:authority` differs from `Host` | Gateway routes differently from verifier lookup | Reject conflicts at protocol boundary |
| Two `Authorization` occurrences | Container/proxy picks first vs. last differently | Reject before merging; check downstream cardinality |
| Duplicate signed header | Verifier signs value A, controller uses value B | Reject; produce a single signed snapshot |
| Chunked/content-length smuggling | Proxy and backend disagree on byte count | Reject malformed framing at ingress; align request boundaries |
| JSON body re-serialized | SHA-256 differs or backend executes different JSON | Hash exact forwarded representation; never mutate after verification |
| Transparent compression/decompression | Signed raw bytes no longer match downstream | Enforce `Content-Encoding` contract; reject unsupported transforms |
| Proxy auto-retries POST | Re-sends identical tag/nonce | Shared replay gate rejects; client retries with new nonce |
| Backend reachable via another path bypassing filter | Endpoint skips HMAC authentication | Protect internal routes, chain matchers, and hop authorization |
| Caller supplies auth principal header | Backend trusts spoofed `X-Authenticated-User` | Strip external copies; accept context only from trusted filter |
| TLS terminated ahead of app | Servlet `isSecure` may not reflect public TLS | Enforce HTTPS at trusted gateway and secure internal hops |

**Do not assume `HttpServletRequest.getRequestURI()` is an infallible "raw wire target" behind every proxy/container.** The code locks down `/api/hmac/orders` with no query to reduce ambiguity; production must prove the container, reverse proxy, and executing endpoint see **the same target** (or verify at the boundary preserving the original protected target).

## 12. Alternative Spring Security Options

### `AuthenticationManager` + `AuthenticationProvider`

If you want to split the code further, you can structure it as:

```text
HmacAuthenticationConverter
  HTTP request -> HmacUnauthenticatedToken (claims, signed snapshot)

AuthenticationManager
  delegates to HmacAuthenticationProvider
    -> scoped key/state lookup
    -> canonical HMAC verification
    -> atomic nonce claim
    -> HmacAuthenticatedToken(principal, authorities)

AuthenticationFilter
  -> success context handler / failure entry point
```

Benefits: reuses Spring's authenticate/failure handling, unit-tests the provider independently, and fits multi-scheme setups. Yet you still need **bounded repeatable bodies**, HTTP cardinality checks, and raw target trust boundaries. Never use `UsernamePasswordAuthenticationToken` with `principal=clientId` and `credentials=raw secret from request`, turning HMAC into a password sent to the server.

### When to Use WebFlux?

`SecurityWebFilterChain` and `WebFilter` use a reactive body model (single subscription, `DataBuffer` ownership/retention) and `ReactiveSecurityContextHolder`. **Do not copy this lesson's `OncePerRequestFilter`, `HttpServletRequestWrapper`, or `ThreadLocal` into WebFlux**. Cryptographic HMAC canonicalization and security invariants remain the same, yet the implementation must manage reactive bodies and cancellation/backpressure separately.

### When to Verify at the API Gateway Instead of the Service?

If the gateway is trusted, you can verify HMAC at the edge and pass an authenticated identity to the Spring service. This requires **authenticating the service-to-service hop** (mTLS or signed/internal identity context), preserving request semantics, and blocking direct client connections to the backend or spoofed `X-Authenticated-*` headers. Never simultaneously trust an unprotected identity header and remove the backend filter.

## 13. Observability and Failure Policy in the Authentication Filter

| Event | Recommended Public Response | Safe Internal Log / Metric |
|---|---|---|
| Missing/malformed Authorization | Generic 401 | `hmac_auth_malformed` |
| Unknown client/tenant/key ID | Generic 401 | `hmac_key_not_found`, pseudonymized ID |
| HMAC mismatch | Generic 401 | `hmac_signature_mismatch` |
| Timestamp outside window | Generic 401 | `hmac_timestamp_invalid` |
| Key PREPARED/REVOKED/expired | Generic 401 | `hmac_key_state_rejected` |
| Duplicate nonce | Generic 401 | `hmac_nonce_replay` |
| Body >16 KiB | 413 | `hmac_body_oversize` |
| Key directory unavailable | 503 / fail closed | `hmac_key_source_unavailable` |
| Nonce store unavailable | 503 / fail closed | `hmac_nonce_store_unavailable` |
| Authenticated, lacks permission | 403 | `hmac_resource_forbidden` |
| Authenticated, exceeds quota | 429 | `hmac_rate_limited` |
| Idempotency fingerprint mismatch | 409 per API contract | `idempotency_conflict` |

**Public responses must not disclose whether a key exists, secret versions, expected signatures, nonce store keys, or other tenants.** Distinguishing 401/503 by dependency failure type is helpful, yet avoid creating timing, body, or header oracles.

### Secrets and Bodies in Logs

Never log:

- Shared secrets, secret manager/KMS responses, or provider tokens.
- Raw `Authorization` headers, full HMAC tags, or expected tags.
- Canonical requests containing personal data without controlled redaction.
- Raw order bodies containing PII.
- `SecurityContext` as an object exposing sensitive metadata when a logger calls `toString()`.

Log only reason categories, trace IDs, server-side policy revisions/hashed key refs, and required durations. `MessageDigest.isEqual` avoids early-exit tag comparisons; **never promise the entire pipeline runs in constant time**, since key lookups, parsers, KMS, nonce stores, and authorization have varying runtimes.

## 14. Testing Strategy for the Filter with MockMvc and Integration

An HMAC filter test does **not** merely verify `Mac.doFinal` returns true. It must prove **the Spring chain blocks/allows at the right moment** and the body is not consumed by the filter before reaching the controller.

### 14.1. Arranging Fixtures

- Use `Clock.fixed` and a 32-random-byte fixture key; never use production secrets.
- Fake `KeyDirectory` holding a single tenant/client/key ID with `ACTIVE` keyState and unexpired `verifyUntil`.
- Fake `NonceStore` supporting atomic claims within a single JVM to test logic conditions—**never for production**.
- An **independent** test signer constructing the canonical text and computing HMAC, rather than calling the verifier's own helper (which would replicate the same bug on both sides).
- `MockMvc` configured through the real Spring Security filter chain, not calling controllers directly bypassing filters.
- A test controller returning a checksum/body length (synthetic data) to confirm `@RequestBody` still receives exact raw bytes post-authentication.

### 14.2. A MockMvc Skeleton

```java
// Illustrates body and security filter testing; test fixture
// signedHeaderForFixture(...) is built by a separate test client using raw key.
@AutoConfigureMockMvc
@SpringBootTest
class SignedOrdersHttpTest {

    @Autowired MockMvc mvc;

    @Test
    void validSignedBodyReachesController() throws Exception {
        byte[] body =
                "{\"orderId\":\"A-42\",\"amountMinor\":120000}"
                    .getBytes(StandardCharsets.UTF_8);
        String nonce = fixtureFreshNonce();
        String authorization =
                signedHeaderForFixture(
                    "tenant-alpha", "integrator-7", "k2",
                    body, nonce, "order-alpha-001");

        mvc.perform(post("/api/hmac/orders")
                .header("Host", "api.example.test")
                .header("X-Tenant-Id", "tenant-alpha")
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", "order-alpha-001")
                .header("Authorization", authorization)
                .content(body))
            .andExpect(status().is2xxSuccessful());
    }
}
```

**This is a skeleton**, not runnable standalone because `fixtureFreshNonce`, `signedHeaderForFixture`, test beans, and the controller are not declared. For a full runnable test, implement a test signer following **the exact byte contract via an independent code path**, a fake key directory/nonce store, and an endpoint handler. Verify exact body bytes inside the controller using SHA-256 or byte-array comparison, not merely HTTP status 200.

### 14.3. What Tests Must Assert

- When signature is missing/invalid: **the controller must not execute**.
- When nonce is duplicated: the controller runs only on the first attempt.
- When the filter has already read the body: the controller's `@RequestBody byte[]` still receives the intact bytes.
- When the body is modified by 1 byte: HMAC mismatch, even if the JSON still parses.
- When the key is revoked or expired: rejected even if the MAC matches.
- When the filter populates the context: `@PreAuthorize`/controller sees account/tenant/authorities from the server key record; the request cannot declare its own role.
- When a handler throws `AccessDeniedException`: the filter **does not convert** it into "bad signature" via an overly broad catch.
- When authenticated user lacks permission: 403; when unauthenticated: 401.
- Exactly one `HmacAuthenticationFilter` in the security chain; no duplicate Servlet registration.

## 15. HMAC Authentication Filter Test Matrix

| Test Case | Action | Expectation |
|---|---|---|
| Missing Authorization | Omit auth header | 401, controller does not run |
| Wrong auth scheme | Use `Bearer` on HMAC-only route | 401, no fallback |
| Bad auth syntax | Invalid quotes/commas/order/extra param | Rejected |
| Duplicate Authorization | Two header occurrences | Rejected at gateway/filter |
| Duplicate `keyid` auth-param | `keyid=k1, KEYID=k2` | Rejected by parser |
| Uppercase scheme/names | `hmac-v1 CLIENT=...` | Names handled per grammar |
| Uppercase values | `tenant-alpha` → `TENANT-ALPHA` | Different ID, lookup/MAC fails |
| Unknown tenant | Unprovisioned tenant | 401, no tenant existence leak |
| Unknown client | Client has no key in tenant | 401 |
| Unknown keyId | `keyid=k999` | 401, no try-all keys |
| Same keyId across tenants | Both alpha and beta have k1 | Looks up right secret per tenant |
| Key ID modified | Change k1→k2, keep old HMAC | Rejected |
| Tenant modified | Change `X-Tenant-Id`, keep old HMAC | Rejected |
| Timestamp outside window | `ts=now−301` or `now+301` | Rejected |
| Timestamp at boundary | `now±300` | Passes freshness if other checks pass |
| Millisecond timestamp | `ts` has 13 digits | Rejected |
| Noncanonical nonce | Wrong Base64URL padding/pad bits | Rejected |
| Truncated MAC | Tag <32 raw bytes | Rejected |
| Body modified | Change amountMinor, keep tag | Rejected |
| Wrong Host | Not `api.example.test` | Rejected |
| Duplicate Host | Two occurrences | Rejected at ingress/filter |
| Raw target with query | `/api/hmac/orders?x=1` | Rejected per profile |
| Percent-encoded path ambiguity | Logically identical route with different raw URI | Rejected/canonical mismatch |
| Different `Content-Type` | `application/json; charset=utf-8` | Rejected per strict profile |
| Signed header duplicate | Two `X-Tenant-Id` headers | Rejected |
| Compressed body | `Content-Encoding: gzip` | Rejected per profile |
| 16 KiB body | Valid if HMAC matches and body non-empty | May pass |
| 16 KiB +1 byte | Exceeds bounded read | 413, no controller |
| Filter reads body first | Controller uses `@RequestBody` | Still receives exact body bytes |
| Key PREPARED | Secret exists but not yet activated | Rejected |
| Key VERIFY_ONLY | Valid HMAC, within deadline | Temporarily accepted |
| Key REVOKED | Valid HMAC/fresh nonce | Rejected |
| Key at verifyUntil | ServerNow equals exact deadline | Rejected (upper-exclusive) |
| Key lookup outage | Registry returns error | 503/fail closed |
| Nonce duplicate | Replay signed attempt | 401, no business side effect |
| Nonce store unavailable | Claim outcome uncertain | 503/fail closed |
| Nonce k1→k2 | Same nonce, different key ID | Rejected within same tenant/client |
| Same nonce text alpha/beta | Two valid credentials in different tenants | Independent namespaces |
| Valid HMAC, missing role | Principal lacks authority | 403 |
| Valid HMAC, wrong resource owner | Signed tenant alpha, order belongs to beta | Backend authorization denies |
| Request for non-HMAC route | Does not match HMAC chain | Fallback chain denies per lesson |
| Auto-registered duplicate filter | Filter both Servlet bean and in chain | Must detect and fix |
| Async/error dispatch | Re-dispatch or different executor | Explicit context propagation/lifecycle tested |
| Two concurrent identical nonces | Two verifier replicas | At most one atomic claim passes |
| Multi-region nonce failover | ACKed claim lost | Test replay risk/consistency |
| K1 revoked on one replica | Another replica holds stale cache | Must invalidate/quarantine/fail closed |
| Retry after timeout | Same Idempotency-Key, new timestamp/nonce/tag | Does not create duplicate order |
| Proxy rewrites Host/path/body | Different signed bytes/route | Rejected or verified at trusted boundary |
| Untrusted forwarded identity | Client injects `X-Authenticated-Tenant` | Cannot bypass |
| Secret logs | Log line contains raw key/Authorization | Test must fail/redact |

### Four Test Levels

1. **Unit:** strict parser, canonical Base64URL, time window, key lifecycle, canonical bytes/JCA HMAC, nonce scope.
2. **Filter/Web MVC:** `MockMvc` with Spring Security chain, 401/403/413/503, controller invocation count, body replay, authorization annotations.
3. **Integration:** secret manager/key directory, atomic TTL nonce store, key cache invalidation, multi-client/tenant policies, idempotency DB transactions.
4. **E2E/chaos:** HTTPS client through proxy/gateway and at least two verifier instances, clock skew, Redis/KMS outages, key rotation, node failover, and route bypass attempts.

### Avoid Falsely Concluding "Tests Pass = Production Safe"

- `MockMvc` may not fully reproduce HTTP/1.1 smuggling, HTTP/2 pseudo-headers, or reverse-proxy rewrites.
- A local `ConcurrentHashMap` does not prove atomic replay claims across multiple replicas.
- A filter succeeding on one API route does not prove **other routes** cannot bypass the security matcher.
- Testing `MessageDigest.isEqual` does not prove the entire HTTP endpoint responds in constant time.
- Any canonical contract change requires **cross-language test vectors**, not just Java client and server unit tests sharing a helper.

## 16. Hands-On Exercise: Authentication Filter for the Orders API

**Context:** A Spring Boot MVC service handles `POST /api/hmac/orders` for two tenants. A gateway terminates TLS externally and forwards requests to three Java replicas; clients sign using HMAC-SHA256, with ±300 s timestamp, random nonce, key rotation, and retries using Idempotency-Key. The service uses Spring Security method authorization and a multi-tenant database.

**Implementation requirements:**

1. **Lock down the HMAC profile:** method, raw target, trusted Host, Content-Type, X-Tenant-Id, Idempotency-Key, client/key ID, timestamp, nonce, raw body SHA-256, LF/UTF-8, HMAC-SHA256, unpadded Base64URL.
2. **Define `KeyDirectory` and `NonceStore` interfaces** backed by a trusted source of truth, key states with hard expiry, and atomic claim with TTL; never take secrets from HTTP.
3. **Implement `HmacVerifier`** using JCA `Mac` and `MessageDigest.isEqual`; strictly parse duplicate auth-params, look up keys by `(env,audience,tenant,client,keyId)`.
4. **Implement `ReplayableBodyRequest`** or an equivalent alternative: the filter reads a bounded body and the controller still receives exact bytes; never use unbounded `readAllBytes()`.
5. **Implement `HmacAuthenticationFilter`** extending `OncePerRequestFilter`, handling 401/413/503 branches properly, setting `SecurityContext` after MAC and nonce, and clearing it in `finally`.
6. **Register a stateless `SecurityFilterChain`** applying HMAC only to `/api/hmac/**`, `addFilterBefore` authorization, fallback deny with no open routes; verify the filter is not registered twice.
7. **Test negative cases:** malformed signature/nonce, stale timestamp, altered body, duplicate Authorization, wrong Host, revoked key, replay, and KMS outage.
8. **Verify principal:** strictly from verified key record and trusted authorities; test spoofed `X-Roles: ADMIN`/`X-Authenticated-Tenant` to confirm no privilege escalation.
9. **Combine authorization:** method permission `orders:create` and DB query predicate by verified tenant; valid HMAC attempting to access another tenant's order must still be denied.
10. **Multi-replica nonce:** send the same request concurrently through two instances and during failover; at most one nonce claim succeeds, with no double side effects.
11. **Key rotation:** provision k2 on verifiers before signer uses it; finite `VERIFY_ONLY` window for k1; emergency revocation of k1 must cause all replicas to reject with no fallback.
12. **Proxy/gateway:** test Host/`:authority`, raw path percent-encoding, request smuggling, duplicate signed headers, body re-serialization, forwarded metadata, and hop security.
13. **Retry/idempotency:** k1 request committed but response lost; client re-signs with k2 using new nonce/tag and same Idempotency-Key → only one logical order created.
14. **Async/streaming review:** explain why the synchronous wrapper fits only 16 KiB JSON; if Servlet async/WebFlux/large uploads are required, design proper body/event lifecycles instead of copying the sample.

**Completion criteria:** an unauthenticated HTTP request **cannot reach the controller with an authenticated `SecurityContext`**; a valid HMAC request produces a **`VerifiedPrincipal` from the trusted key record** after atomic nonce claim; the controller receives **the exact signed raw body**; Spring authorization and backend resource checks remain separate; key rotation, proxies, and multiple replicas leave no replay or bypass paths open.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, the **Authentication filter** bridges **HTTP HMAC verification** with **Spring `SecurityContext`**. A `OncePerRequestFilter` must be placed in the right `SecurityFilterChain`, verify **one valid `Authorization` + exact canonical bytes + exact scoped HMAC secret + key lifecycle + signed timestamp/nonce**, atomically claim the nonce **before creating an authenticated principal**, and only then let `AuthorizationFilter`/controllers run with the intact body. In the Servlet API, watch out for **single-read body streams**, filter ordering, 401/503 error handling at the right position, and avoiding double registration. **Authentication is not authorization**: tenant/resource rights, idempotency, multi-replica replay state, key rotation, and proxy/gateway consistency still require dedicated controls.
