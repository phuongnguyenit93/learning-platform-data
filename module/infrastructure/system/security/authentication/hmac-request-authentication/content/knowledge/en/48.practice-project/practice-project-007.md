# Spring Security Integration: Hands-on Project for HTTP Request HMAC Authentication

## 1. Project Assignment

The **Spring Security Integration** exercise belongs to the **Hands-On Project** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The project requires designing and implementing HTTP request authentication via **HMAC with a shared secret**, signing a **canonical request** comprising the HTTP method, URI, key ID, timestamp, nonce, and body-byte digest per contract. The system must verify the MAC, prevent replay, manage credential lifecycles, test proxies/gateways, and clearly separate **authentication** from **authorization**.

Rather than writing a standalone `verifyHmac(...)` function and calling it done, learners must integrate the verifier into the **Spring Security filter chain**, construct security principals from trusted sources, enforce endpoint authorization, and handle error paths cleanly. The lab selects **Spring Boot 3.x + Spring Security 6.x on Servlet/Spring MVC, Java 17+** as the primary implementation. WebFlux is covered separately as an extension; **never** copy Servlet body-reading code directly into WebFlux.

### Context

Build a `Partner Orders API` consisting of:

- `GET /api/partner/whoami`: returns the authenticated client's identity.
- `GET /api/partner/tenants/{tenantId}/orders/{orderId}`: requires `orders:read` scope and ownership of the corresponding tenant.
- `POST /api/partner/tenants/{tenantId}/orders`: requires `orders:write` scope; JSON body is MAC-protected; system prevents duplicate orders on HTTP retries.
- `GET /actuator/health`: governed by a separate policy, not business HMAC auth.
- An upstream gateway may rewrite paths or re-sign requests to an internal backend; both sides must agree on the **signing/verification point**.

Two test clients are `partner-a` and `partner-b`. Each client has an **independent key ID and secret** bound to tenant, audience, scopes, `ACTIVE/REVOKED` state, and signing algorithm. There is no global secret shared across clients.

**Deliverable goal:** a project structure containing filter, canonicalizer, verifier, credential repository, nonce guard, security configuration, controller, error writer, and test suite—accompanied by architectural decisions, test cases, operational guidance, and test evidence. Code snippets here are **building blocks for assembling a project**, requiring real secret-store implementations and configuration for production; never claim Gradle or tests were executed unless actually run.

### Completion Criteria

1. A valid request with an `ACTIVE` key, valid MAC, in-window timestamp, and fresh nonce enters Spring Security under the exact credential's principal.
2. Unknown/revoked keys, bad MACs, expired timestamps, or replays **never** create `Authentication` and never invoke business handlers.
3. A valid MAC lacking scope/tenant receives **403** (or 404 per policy), never masquerading as a 401 authentication failure.
4. Unavailable credential registry or Redis triggers **503/5xx fail-closed**, never treated as "nonce does not exist".
5. Altering method/URI/query/body/headers after signing causes signature failure; proxies and gateways must not mask this with ambiguous normalization.
6. Requests with invalid HMACs never claim nonces; valid nonces are claimed atomically and outlive the freshness window.
7. Secret A cannot impersonate credential B; key revocation/rotation and keep-alive/HTTP/2 never bypass authentication.
8. API is tested with `MockMvc`, unit tests, and Redis integration/chaos tests, including positive controls and negative assertions at the right hops.

## 2. Architecture and Trust Boundaries

```mermaid
flowchart TD
    C["Partner client + dedicated secret"] --> G["Gateway / TLS ingress"]
    G --> SF["Spring SecurityFilterChain"]
    SF --> HF["HmacAuthenticationFilter"]
    HF --> V["HmacVerifier"]
    V --> CR["Credential registry / secret store"]
    V --> CAN["Canonicalizer + HMAC-SHA256"]
    V --> NG["Redis atomic nonce guard"]
    HF --> SC["SecurityContext + authenticated principal"]
    SC --> AZ["AuthorizationFilter / method or resource policy"]
    AZ --> API["Partner Orders Controller"]
    API --> IDEM["Business idempotency + orders service"]
    G -. "re-sign with separate gateway credential" .-> B["Backend HMAC verifier"]
```

**Critical trust boundaries:**

- The client declares `X-Key-Id` so the verifier can **look up** the credential, but that value **does not prove identity on its own**.
- The trusted registry supplies `ownerClientId`, `tenantId`, `scopes`, `audience`, `algorithm`, `state`, and secret for the credential.
- Only when MAC, freshness, nonce, and policy all pass is `Authentication` created. Spring Security then enforces **authorization** based on the verified principal.
- A request can be authenticated yet unauthorized to act on the requested tenant or resource.
- Client-facing HMAC secrets differ from internal gateway→backend re-signing secrets. An ingress contract must never be reused after a proxy rewrite alters signed bytes.
- Nonce stores and policy/revocation states must provide cross-pod/cross-region consistency semantics; never rely on static fields or HTTP connection state.

### 2.1. Responsibility Assignment

| Component | Responsibility | Must Never Do |
|---|---|---|
| `SecurityFilterChain` | Select protected routes, filter order, stateless policy, and 401/403 | Accidentally `permitAll` business routes |
| `HmacAuthenticationFilter` | Read bounded request body bytes, invoke verifier, set security context | Trust client ID header as principal; create auth on error |
| `HmacVerifier` | Credential lookup, MAC, timestamp, nonce, return verified principal | Fall back to global secret or skip nonce on Redis timeout |
| `Canonicalizer` | Consistent method/raw URI/query/body representation | Auto-sort query or parse/re-serialize JSON against contract |
| `CredentialRepository` | Key ID → metadata/secret by owner, state, audience, expiry | Return shared secret across tenants; treat outage as unknown |
| `NonceGuard` | Atomic claim scoped to verified credential/client, adequate TTL | Use `GET` then `SET`; store locally per pod |
| `AuthorizationFilter`/business guard | Scope/tenant/resource permissions | Treat missing permission as invalid HMAC |
| `ProblemWriter`/entry points | Consistent status, challenge, and public error contract | Return expected MAC, raw secret, or key existence |
| `OrderService` | Idempotency and business logic | Use HMAC nonce as business idempotency key |

## 3. Standardizing the Signing Contract Before Writing the Filter

Pick a fixed **illustrative contract** rather than assuming Spring Security has a built-in "HMAC-REQ-1" standard:

```text
HMAC-REQ-1
<METHOD>
<RAW_REQUEST_PATH>
<RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_BODY_BYTES>
```

Lines are joined with **LF** (`\n`), UTF-8 encoded, **with no trailing LF**. Compute HMAC-SHA256 over the full canonical bytes:

```text
expectedMac = HMAC_SHA256(secret_of_keyId, UTF8(canonical))
X-Signature = Base64URL_NoPadding(expectedMac)
```

HMAC-SHA256 output is **32 bytes**, and unpadded Base64URL is **43 characters**. The SHA-256 body hash is **unkeyed**, yet protected by the HMAC because it sits inside the canonical string. Timestamp is in **Unix UTC seconds**, not milliseconds.

### 3.1. Request Example

```http
POST /api/partner/tenants/tenant-a/orders?source=mobile HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k1
X-Timestamp: 1795852800
X-Nonce: mZ9kqYQd77hS3kGJw8eBvQ
X-Signature: <BASE64URL_HMAC_SHA256>

{"sku":"book-42","quantity":2}
```

The contract permits **exact one** header of each type. Duplicate `X-Key-Id`/`X-Timestamp`/`X-Nonce`/`X-Signature` headers must be rejected to prevent the gateway from reading the first value while the backend reads the last. Timestamp and nonce must be signed; a client may re-sign a valid request with a fresh timestamp/nonce, but must never alter signed headers while keeping the old signature.

### 3.2. Decisions to Record as ADRs

- `RAW_REQUEST_PATH` is the raw request-target path at the **exact hop**. In Servlet containers, `getRequestURI()` can include the context path and reflect container/proxy behavior; verify with integration tests on real deployments. The example assumes an empty context path.
- `RAW_QUERY` preserves **exact ordering, percent-encoding, and equals signs** as received; never auto-sort query maps after signing.
- Body hash covers **received request body bytes**, not parsed and re-serialized JSON.
- Content-Encoding, signed headers, and trust-boundary rewrites must be specified whenever they affect request interpretation. If `Content-Encoding` alters payload decoding, bind it via a signed header or fixed policy. The project assumes uncompressed UTF-8 JSON only.
- `keyId` resolves to a credential with pinned `algorithm=HMAC-SHA256` and `canonicalVersion=HMAC-REQ-1`. Never let an `X-Alg` header dynamically select `Mac.getInstance(...)`.
- Enforce limits on methods, path/query, header sizes, body size, and `Content-Type`. The parser must reject CR/LF and duplicate signing fields.
- If a reverse proxy rewrites URIs, the gateway **verifies ingress before rewriting** or re-signs outbound requests with its own credential; never "tweak canonicalization to make tests pass".

## 4. Source Structure and Dependencies

A suggested layout (not all files need to be created inside this Markdown article):

```text
src/main/java/com/example/partner/
  PartnerApplication.java
  security/
    HmacSecurityConfig.java
    HmacAuthenticationFilter.java
    HmacVerifier.java
    HmacCanonicalizer.java
    HmacCredential.java
    CredentialRepository.java
    HmacPrincipal.java
    ReplayGuard.java
    RedisReplayGuard.java
    CachedBodyRequest.java
    AuthProblemWriter.java
    BadHmacException.java
    AuthDependencyException.java
  orders/
    PartnerOrdersController.java
    OrderService.java
    TenantAuthorization.java
src/main/resources/
  application.yml
src/test/java/com/example/partner/
  HmacVerifierTest.java
  PartnerHmacMvcTest.java
  RedisReplayGuardIntegrationTest.java
  GatewayReSignContractTest.java
```

Gradle dependencies using the managed Spring Boot plugin/BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    // Redis integration can use Testcontainers/Redis per CI configuration.
}
```

The example uses **Spring Boot 3.x, Java 17+, and the `jakarta.servlet` namespace**. Learners must verify dependency compatibility for their chosen Spring version and never mix Spring 5 `javax.servlet` with `jakarta.servlet`. Running Gradle is not required while authoring this guide.

### 4.1. Illustrative Operational Configuration

```yaml
spring:
  application:
    name: partner-orders-api
  data:
    redis:
      host: "\${REDIS_HOST:localhost}"
      port: 6379

partner:
  hmac:
    audience: orders-api
    past-window-seconds: 120
    future-window-seconds: 30
    nonce-margin-seconds: 20
    max-body-bytes: 1048576
```

Never place production secrets inside `application.yml`. Redis connections, the credential registry/vault, and all infrastructure variables should be managed via secret stores or environment variables with proper access controls. Production must configure timeouts, TLS, pooling, health/metrics, backpressure, and fail-closed defaults.

## 5. Credential Model: Identity Originates from the Registry

Each credential carries its **own secret**, producing a registry-backed principal upon verification:

```java
package com.example.partner.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Principal;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public record HmacPrincipal(
        String clientId,
        String tenantId,
        Set<String> scopes) implements Principal {

    @Override
    public String getName() {
        return clientId;
    }
}

public final class HmacCredential {
    private final String credentialId;
    private final String keyId;
    private final String clientId;
    private final String tenantId;
    private final String audience;
    private final Set<String> scopes;
    private final Instant notBefore;
    private final Instant expiresAt;
    private final boolean active;
    private final byte[] secret;

    public HmacCredential(
            String credentialId,
            String keyId,
            String clientId,
            String tenantId,
            String audience,
            Set<String> scopes,
            Instant notBefore,
            Instant expiresAt,
            boolean active,
            byte[] secret) {
        this.credentialId = Objects.requireNonNull(credentialId);
        this.keyId = Objects.requireNonNull(keyId);
        this.clientId = Objects.requireNonNull(clientId);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.audience = Objects.requireNonNull(audience);
        this.scopes = Set.copyOf(scopes);
        this.notBefore = Objects.requireNonNull(notBefore);
        this.expiresAt = Objects.requireNonNull(expiresAt);
        this.active = active;
        this.secret = Arrays.copyOf(
                Objects.requireNonNull(secret), secret.length);
        if (secret.length < 32) {
            throw new IllegalArgumentException("HMAC key too short");
        }
    }

    public boolean usableAt(Instant now, String expectedAudience) {
        return active
                && audience.equals(expectedAudience)
                && !now.isBefore(notBefore)
                && now.isBefore(expiresAt);
    }

    public String credentialId() { return credentialId; }
    public String keyId() { return keyId; }

    public HmacPrincipal principal() {
        return new HmacPrincipal(clientId, tenantId, scopes);
    }

    // No secret getter; never expose secret in toString or logs.
    public byte[] mac(byte[] canonicalBytes) {
        try {
            Mac hmac = Mac.getInstance("HmacSHA256");
            hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return hmac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException(
                    "Approved HMAC algorithm unavailable", failure);
        }
    }
}
```

**Note when converting to a real project:** Java allows only one `public` top-level type per matching filename; split `HmacPrincipal` and `HmacCredential` into **two separate files** as shown in Section 4. The code block combines them for readability. Although `byte[]` is copied into the object, the JVM may retain copies; production should leverage a vault/HSM/secret-handle, bounded caching, and avoid writing keys to logs, heap dumps, or API responses.

### 5.1. Repository Interface and Dependency Errors

```java
package com.example.partner.security;

import java.util.Optional;

public interface CredentialRepository {
    // Empty = keyId genuinely does not exist per trusted source.
    // DB/KMS/vault failures must throw a dedicated exception, NEVER Empty.
    Optional<HmacCredential> findByKeyId(String keyId);
}

public final class AuthDependencyException extends RuntimeException {
    public AuthDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class BadHmacException extends RuntimeException {
    public BadHmacException() {
        super("Invalid authentication proof");
    }
}
```

Split each `public` class/interface into its corresponding Java file. A production `CredentialRepository` must guarantee:

- Size/syntax-bounded key ID lookups to prevent query injection or cardinality abuse.
- Each credential belongs to one owner/tenant with an independent secret; never fall back to a `GLOBAL_SECRET`.
- Enforce `ACTIVE/REVOKED`, `notBefore/expiresAt`, `audience`, algorithm, and canonical version.
- Caches require freshness guarantees so revoked keys are never accepted on stale pods or DR nodes.
- When the registry is unavailable, **never** treat it as an unknown key and never allow the request to proceed.
- Enforce least-privilege access to the secret store; one client must never access another client's secret.

If multi-algorithm migration is supported, replace hard-coded `HmacSHA256` with a **per-credential pinned allowlist enum**, never reading arbitrary algorithm names from headers.

## 6. Canonicalizer: Exact Body Bytes and Actual Boundary URI

An illustrative class implementing HMAC-REQ-1:

```java
package com.example.partner.security;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Set;

import jakarta.servlet.http.HttpServletRequest;

public final class HmacCanonicalizer {
    private static final Set<String> METHODS = Set.of(
            "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");

    public byte[] bytes(
            HttpServletRequest request,
            byte[] bodyBytes,
            String keyId,
            String timestamp,
            String nonce) {
        String method = request.getMethod();
        String path = request.getRequestURI();
        String query = request.getQueryString() == null
                ? "" : request.getQueryString();

        if (!METHODS.contains(method)
                || path == null || !path.startsWith("/")) {
            throw new BadHmacException();
        }
        noLineBreaks(path);
        noLineBreaks(query);
        token(keyId, 1, 64);
        token(timestamp, 1, 13);
        token(nonce, 16, 128);

        final byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                    .digest(bodyBytes);
        } catch (NoSuchAlgorithmException failure) {
            throw new IllegalStateException(failure);
        }

        String canonical = String.join("\n",
                "HMAC-REQ-1",
                method,
                path,
                query,
                keyId,
                timestamp,
                nonce,
                HexFormat.of().formatHex(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static void noLineBreaks(String value) {
        if (value.indexOf('\n') >= 0 || value.indexOf('\r') >= 0) {
            throw new BadHmacException();
        }
    }

    private static void token(String text, int min, int max) {
        if (text == null
                || text.length() < min || text.length() > max
                || !text.matches("[A-Za-z0-9._-]+")) {
            throw new BadHmacException();
        }
    }
}
```

**Important constraints:**

- `getRequestURI()` must match what the signer considers the raw path. Test containers, reverse proxies, context paths, and percent-encoding rather than assuming uniformity across environments.
- `getQueryString()` does not auto-sort or decode, preserving received ordering. Two semantically equivalent queries with different bytes produce different MACs; that is contract behavior.
- Body digest covers `bodyBytes` extracted by the filter from the Servlet stream before the controller parses JSON. Never reformat `{"a":1}` into `{"a": 1}` and hash that.
- This demo does not sign `Content-Type`/`Content-Encoding`. Production must bind headers affecting body interpretation or enforce fixed values and test across proxies. This project assumes uncompressed UTF-8 JSON only.
- If a client sends requests along a path that may be rewritten, the gateway must verify at ingress prior to transformation and re-sign outbound under a dedicated secret.
- The contract specifies **one version** and pins HMAC-SHA256 in the service; never accept `alg=none`, unknown algorithms, or try MACs against multiple keys to "find the matching one".

## 7. Verifier: Selecting Credential, Checking MAC, Freshness, and Nonce

### 7.1. ReplayGuard Abstraction

```java
package com.example.partner.security;

import java.time.Duration;

public interface ReplayGuard {
    // Normal return: nonce claimed for the first time.
    // BadHmacException: nonce already exists.
    // AuthDependencyException: store unavailable / unknown outcome.
    void claim(String credentialId, String nonce, Duration ttl);
}
```

This interface intentionally omits `isUsed()` followed by `markUsed()`, because separating them creates race conditions across concurrent nodes.

### 7.2. Synchronous Verifier for Spring MVC

```java
package com.example.partner.security;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Enumeration;
import java.util.Optional;

import jakarta.servlet.http.HttpServletRequest;

public final class HmacVerifier {
    private static final Duration PAST = Duration.ofSeconds(120);
    private static final Duration FUTURE = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofSeconds(170);
    private static final String AUDIENCE = "orders-api";

    private final CredentialRepository repository;
    private final ReplayGuard nonceGuard;
    private final HmacCanonicalizer canonicalizer;
    private final Clock clock;

    public HmacVerifier(
            CredentialRepository repository,
            ReplayGuard nonceGuard,
            HmacCanonicalizer canonicalizer,
            Clock clock) {
        this.repository = repository;
        this.nonceGuard = nonceGuard;
        this.canonicalizer = canonicalizer;
        this.clock = clock;
    }

    public HmacPrincipal verify(
            HttpServletRequest request,
            byte[] body) {

        // Duplicate or missing headers fail immediately.
        String keyId = oneHeader(request, "X-Key-Id");
        String timestamp = oneHeader(request, "X-Timestamp");
        String nonce = oneHeader(request, "X-Nonce");
        String signature = oneHeader(request, "X-Signature");

        Optional<HmacCredential> resolved =
                repository.findByKeyId(keyId);
        HmacCredential credential = resolved
                .orElseThrow(BadHmacException::new);

        Instant now = Instant.ofEpochSecond(
                clock.instant().getEpochSecond());
        if (!credential.usableAt(now, AUDIENCE)) {
            throw new BadHmacException();
        }

        byte[] canonical = canonicalizer.bytes(
                request, body, keyId, timestamp, nonce);
        byte[] expected = credential.mac(canonical);

        byte[] received;
        try {
            if (signature.length() != 43) {
                throw new BadHmacException();
            }
            received = Base64.getUrlDecoder().decode(signature);
            if (received.length != 32
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(received)
                            .equals(signature)) {
                throw new BadHmacException();
            }
        } catch (IllegalArgumentException invalid) {
            throw new BadHmacException();
        }

        if (!MessageDigest.isEqual(expected, received)) {
            throw new BadHmacException();
        }

        final Instant signedAt;
        try {
            if (!timestamp.matches("[0-9]{1,13}")) {
                throw new BadHmacException();
            }
            signedAt = Instant.ofEpochSecond(
                    Long.parseLong(timestamp));
        } catch (RuntimeException malformed) {
            throw new BadHmacException();
        }

        // Check near nonce claim rather than header arrival time
        // while a slow body upload may still be in progress.
        Instant checkedAt = Instant.ofEpochSecond(
                clock.instant().getEpochSecond());
        if (signedAt.isBefore(checkedAt.minus(PAST))
                || signedAt.isAfter(checkedAt.plus(FUTURE))) {
            throw new BadHmacException();
        }

        // Claim only after MAC and timestamp are valid.
        nonceGuard.claim(
                credential.credentialId(), nonce, NONCE_TTL);

        // Principal comes from registry only after full verification.
        return credential.principal();
    }

    private static String oneHeader(
            HttpServletRequest request,
            String name) {
        Enumeration<String> values = request.getHeaders(name);
        if (values == null || !values.hasMoreElements()) {
            throw new BadHmacException();
        }
        String value = values.nextElement();
        if (values.hasMoreElements() || value == null
                || value.length() > 256) {
            throw new BadHmacException();
        }
        return value;
    }
}
```

**Why does order matter?**

1. Query the registry to obtain the **credential-specific secret**. Never build a principal from `X-Key-Id` or `X-Client-Id` before verification.
2. Compute the MAC from actual received canonical bytes. Never verify only the body signature while ignoring method/URI.
3. Use `MessageDigest.isEqual` over raw fixed-length MACs; never write a manual loop breaking at the first differing byte.
4. Check the **MAC-protected** timestamp. The demo uses P=120 s and F=30 s with inclusive bounds; these require an ADR rather than being a universal standard.
5. Claim the nonce atomically **after** MAC/freshness checks so an attacker sending bad MACs cannot burn nonces for legitimate clients.
6. Only then construct `HmacPrincipal` with tenant/scopes from the registry.

**Intentional limitations of the illustrative code:**

- The demo keeps P/F/TTL and `AUDIENCE` as constants to focus on integration; production pulls them from server-side policy per credential/audience and validates that requester headers cannot widen the window.
- `NONCE_TTL=170s` comes from `P+F+margin=120+30+20`. Changing P/F without updating TTL risks expiring nonces while timestamps are still valid; during rolling policy changes, protect previously recorded nonces under the old TTL.
- Harden error classification and pre-lookup bounds: the demo checks header lengths and the canonicalizer checks tokens, yet the registry lookup currently precedes token validation. Production should validate `keyId` syntax/length before querying the DB and standardize duplicate-header handling at the gateway.
- Body/header/path size bounds, timestamp overflow, revocation policy races, secret retrieval, and timing side channels must be tested individually.
- `repository.findByKeyId` must throw a dependency error when lookups fail, mapped by the upper layer to **503**, never returning `Optional.empty()`.
- If crypto, entropy, or Redis drivers fail, never assume MAC validity or "nonce is fresh".
- For revoked credentials, reject even when HMAC matches the old secret; cache policies require freshness and propagation guarantees.

### 7.3. Never Retry HMAC Verification Across Other Keys

The code below is an **anti-pattern**:

```java
// DO NOT DO THIS: letting a request try every client's secret.
for (byte[] secret : allPartnerSecrets) {
    if (hmacMatches(secret, request)) {
        return authenticationFromClaimedClientId();
    }
}
```

This destroys ownership boundaries, creates timing oracles, invites algorithm fallbacks, and hinders independent revocation. Select the exact credential from the key ID, enforce policy, and verify the MAC using **one** pinned algorithm for that credential.

## 8. Redis Nonce Guard: At-Most-One Atomic Claim

Using synchronous Spring Data Redis for the Servlet stack:

```java
package com.example.partner.security;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReplayGuard implements ReplayGuard {
    private final StringRedisTemplate redis;

    public RedisReplayGuard(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void claim(
            String credentialId,
            String nonce,
            Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("Invalid nonce TTL");
        }
        if (credentialId == null
                || !credentialId.matches("[A-Za-z0-9._-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid trusted credential ID");
        }
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{16,128}")) {
            throw new BadHmacException();
        }

        String key = "hmac:nonce:v1:"
                + credentialId + ":" + sha256Hex(nonce);

        try {
            // Redis SET key value NX EX / PX per ttl.
            Boolean inserted = redis.opsForValue()
                    .setIfAbsent(key, "1", ttl);
            if (inserted == null) {
                throw new AuthDependencyException(
                        "Indeterminate nonce claim", null);
            }
            if (!inserted) {
                throw new BadHmacException();
            }
        } catch (DataAccessException unavailable) {
            // Timeout may arrive after Redis already wrote the nonce.
            // Neither allow through nor assert it is a replay.
            throw new AuthDependencyException(
                    "Nonce store unavailable", unavailable);
        }
    }

    private static String sha256Hex(String nonce) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(
                            nonce.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException unavailable) {
            throw new IllegalStateException(unavailable);
        }
    }
}
```

`setIfAbsent(key, value, ttl)` leverages Redis `SET` with `NX` and expiration semantics in Spring Data Redis/driver. A single atomic command is essential rather than separate `GET` and `SET`. In real integrations, inspect driver behavior, timeouts, Redis topology, replication/failover, and version-specific semantics.

**Limitations:**

- Hashing the nonce in the Redis key keeps key length bounded; do not treat SHA-256 of a nonce as cryptographic secrecy. If nonces must be hidden from Redis keyspace viewers, consider keyed pseudonymization per your threat model.
- The demo namespaces by `credentialId`. If uniqueness must span old/new credentials of the same client, use `verifiedClientId+audience+nonce` and update the SDK contract.
- Multi-region setups may need a single authoritative store, strong consistency, or routing pinning uniqueness; two independent Redis masters **do not** enforce global at-most-once.
- Redis eviction, failover losing acknowledged writes, or `FLUSHDB` can wipe replay state; assess and test these failure modes.
- When a nonce is claimed and the client loses the response, retrying the **same proof** must fail. Clients must sign a new attempt with a fresh timestamp/nonce; business idempotency prevents duplicate order creation.
- Rate limiting and monitoring are absent in this sample class; production must add them to curb brute-force/nonce flooding without treating claimed key IDs as verified identities.

## 9. Reading the Body in a Servlet Filter While Preserving Downstream Reads

A classic integration bug: the filter calls `request.getInputStream().readAllBytes()` to compute SHA-256 and then calls `chain.doFilter(request,response)`. The controller's `@RequestBody` sees an **empty** body because the stream was already consumed. `ContentCachingRequestWrapper` typically caches **as downstream reads**, rather than making an already-drained input stream re-readable. This lab uses a dedicated wrapper to demonstrate replayable **synchronous MVC** requests.

### 9.1. Bounded CachedBodyRequest

```java
package com.example.partner.security;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

public final class CachedBodyRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    public CachedBodyRequest(
            HttpServletRequest request,
            int maxBodyBytes) throws IOException {
        super(request);
        if (maxBodyBytes <= 0) {
            throw new IllegalArgumentException("Invalid body limit");
        }
        if (request.getContentLengthLong() > maxBodyBytes) {
            throw new BodyTooLargeException();
        }
        byte[] loaded = request.getInputStream()
                .readNBytes(maxBodyBytes + 1);
        if (loaded.length > maxBodyBytes) {
            throw new BodyTooLargeException();
        }
        this.body = loaded;
    }

    public byte[] bodyBytes() {
        return body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override public int read() {
                return input.read();
            }

            @Override public boolean isFinished() {
                return input.available() == 0;
            }

            @Override public boolean isReady() {
                return true;
            }

            @Override public void setReadListener(
                    ReadListener listener) {
                // Demo supports synchronous MVC only.
                throw new UnsupportedOperationException(
                        "Async Servlet I/O requires dedicated wrapper");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String encoding = getCharacterEncoding();
        Charset charset = encoding == null
                ? StandardCharsets.ISO_8859_1
                : Charset.forName(encoding);
        return new BufferedReader(
                new InputStreamReader(getInputStream(), charset));
    }
}

final class BodyTooLargeException extends RuntimeException {
}
```

**Do not reuse this class as-is for async Servlet I/O or large uploads**: `setReadListener` is unimplemented and the entire body is buffered in RAM. For multi-MiB payloads under load, use bounded streaming digests, non-blocking backpressure, controlled spooling, or move the verification point. The practice project caps bodies at **1 MiB** with synchronous Servlet MVC. When content length is omitted (chunked), `readNBytes(max+1)` still prevents unbounded allocation; server/proxy layers also need upload timeouts, header/body caps, and cancellation handling.

`getReader()` honors the Servlet request's declared encoding; body hashing always uses **raw `byte[]`**, never the decoded text. If `Content-Encoding`/charset affects business semantics, enforce and sign it per contract.

## 10. Public Error Semantics: 401, 403, 413, and 503

Security filters execute **before controllers**, so `@RestControllerAdvice` cannot catch all filter exceptions reliably. Use `AuthenticationEntryPoint`/`AccessDeniedHandler` and a shared error writer; dependency errors in custom filters must be mapped explicitly.

### 10.1. Problem Writer

```java
package com.example.partner.security;

import java.io.IOException;
import jakarta.servlet.http.HttpServletResponse;

public final class AuthProblemWriter {
    private AuthProblemWriter() {}

    public static void unauthorized(
            HttpServletResponse response) throws IOException {
        write(response, 401, "Unauthorized",
                "AUTHENTICATION_FAILED", true);
    }

    public static void forbidden(
            HttpServletResponse response) throws IOException {
        write(response, 403, "Forbidden",
                "ACCESS_DENIED", false);
    }

    public static void unavailable(
            HttpServletResponse response) throws IOException {
        write(response, 503, "Service Unavailable",
                "AUTH_SERVICE_UNAVAILABLE", false);
    }

    public static void tooLarge(
            HttpServletResponse response) throws IOException {
        write(response, 413, "Content Too Large",
                "PAYLOAD_TOO_LARGE", false);
    }

    private static void write(
            HttpServletResponse response,
            int status,
            String title,
            String code,
            boolean challenge) throws IOException {
        response.resetBuffer(); // Call before response is committed.
        response.setStatus(status);
        response.setCharacterEncoding("UTF-8");
        response.setContentType("application/problem+json");
        response.setHeader("Cache-Control", "no-store");
        if (challenge) {
            response.setHeader("WWW-Authenticate",
                    "HMAC realm=\"partner-api\"");
        }
        // title/code/status values come only from server-controlled constants.
        response.getWriter().write(
                "{\"type\":\"about:blank\","
                + "\"title\":\"" + title + "\","
                + "\"status\":" + status + ","
                + "\"code\":\"" + code + "\"}");
    }
}
```

The `HMAC` scheme in `WWW-Authenticate` is an **API-defined custom scheme**. Document the header/realm and test SDKs against it. Never include `invalid_mac`, `unknown_key`, expected MAC, or detailed credential states in public responses when those details should stay hidden. Internal logs/metrics record finite reason codes and request IDs under access control.

| Condition | Public Status | Logical Outcome |
|---|---:|---|
| Missing/invalid header, bad MAC, unknown/revoked key | **401** | No principal created, no handler execution |
| Expired/future timestamp, nonce replay | **401** | No principal created, internal replay reason |
| MAC/freshness pass, insufficient scope or tenant | **403**/404 per policy | Authentication passed; authorization denied |
| Body exceeds limit | **413** | No unbounded buffering, verifier not invoked |
| Registry/secret store/Redis unavailable or indeterminate claim | **503/5xx** | Fail-closed, never misreport as invalid MAC |
| Rate limit | **429** | Separate traffic throttling |
| Gateway→backend internal HMAC failure | Internal error; appropriate public 5xx | Do not tell client to rotate secret for gateway fault |

## 11. HmacAuthenticationFilter and SecurityContext

### 11.1. Filter Runs Verifier Before Authorization

```java
package com.example.partner.security;

import java.io.IOException;
import java.util.List;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.authentication.preauth.PreAuthenticatedAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024;
    private final HmacVerifier verifier;

    public HmacAuthenticationFilter(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        final CachedBodyRequest buffered;
        try {
            buffered = new CachedBodyRequest(
                    request, MAX_BODY_BYTES);
        } catch (BodyTooLargeException tooLarge) {
            AuthProblemWriter.tooLarge(response);
            return;
        }

        final HmacPrincipal principal;
        try {
            principal = verifier.verify(
                    buffered, buffered.bodyBytes());
        } catch (BadHmacException invalid) {
            AuthProblemWriter.unauthorized(response);
            return;
        } catch (AuthDependencyException unavailable) {
            AuthProblemWriter.unavailable(response);
            return;
        }

        List<GrantedAuthority> authorities =
                principal.scopes().stream()
                        .map(s -> (GrantedAuthority)
                                new SimpleGrantedAuthority("SCOPE_" + s))
                        .toList();

        var authentication =
                new PreAuthenticatedAuthenticationToken(
                        principal, null, authorities);
        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(buffered, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Implementation note:** `PreAuthenticatedAuthenticationToken` in Spring Security 6 resides in `org.springframework.security.web.authentication.preauth`. The sample filter uses the exact right package import; you still must implement and test the full security chain in a real project.

To avoid accidentally mapping a `BadHmacException` thrown inside a **controller/service** to 401, catch exceptions strictly around `verifier.verify(...)`. `chain.doFilter(...)` runs outside that try/catch so downstream business exceptions are handled normally.

### 11.2. SecurityContext Lifecycle

- `SecurityContextHolder` is managed per request by Spring Security in Servlet chains. The filter builds a fresh context on authentication success rather than using a static field for the principal.
- After `chain.doFilter`, clear the context in `finally` to prevent principal leakage onto another request sharing a reused thread; Spring Security also manages context cleanup.
- An HTTP keep-alive connection never becomes an authenticated session. **Every request must carry and verify its own HMAC proof.**
- If using async Servlets or propagating security contexts to worker tasks, use Spring Security's context propagation support; the sample body wrapper and thread-local usage here target synchronous MVC only.
- Prevent **double filter registration**: when instantiating `new HmacAuthenticationFilter(verifier)` inside `SecurityFilterChain`, do not also declare it as a `@Component`/`@Bean` Servlet Filter that auto-registers on the container.

## 12. Configuring Spring SecurityFilterChain

The example uses two chains: one protecting partner routes and a fallback applying deny-by-default to everything else.

```java
package com.example.partner.security;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.AnonymousAuthenticationFilter;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration
@EnableWebSecurity
public class HmacSecurityConfig {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    HmacCanonicalizer hmacCanonicalizer() {
        return new HmacCanonicalizer();
    }

    @Bean
    ReplayGuard replayGuard(StringRedisTemplate redis) {
        return new RedisReplayGuard(redis);
    }

    @Bean
    HmacVerifier hmacVerifier(
            CredentialRepository credentials,
            ReplayGuard replayGuard,
            HmacCanonicalizer canonicalizer,
            Clock clock) {
        return new HmacVerifier(
                credentials, replayGuard, canonicalizer, clock);
    }

    @Bean
    @Order(1)
    SecurityFilterChain partnerApi(
            HttpSecurity http,
            HmacVerifier verifier) throws Exception {
        http.securityMatcher("/api/partner/**");
        http.csrf(csrf -> csrf.disable()); // Only for stateless HMAC APIs.
        http.sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS));
        http.httpBasic(basic -> basic.disable());
        http.formLogin(form -> form.disable());
        http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET,
                    "/api/partner/whoami")
                    .authenticated()
            .requestMatchers(HttpMethod.GET,
                    "/api/partner/tenants/*/orders/*")
                    .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST,
                    "/api/partner/tenants/*/orders")
                    .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll());
        http.exceptionHandling(errors -> errors
            .authenticationEntryPoint(
                (req, res, exception) ->
                    AuthProblemWriter.unauthorized(res))
            .accessDeniedHandler(
                (req, res, exception) ->
                    AuthProblemWriter.forbidden(res)));

        // Instantiate inside chain; do not also expose as a @Component Servlet Filter.
        http.addFilterBefore(
                new HmacAuthenticationFilter(verifier),
                AnonymousAuthenticationFilter.class);
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET,
                    "/actuator/health").permitAll()
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**Version note:** this configuration targets Spring Boot 3.x / Spring Security 6.x; confirm exact APIs and filter order for your chosen version, as well as `CredentialRepository` and Redis bean wiring.

**Key technical points:**

1. `http.securityMatcher("/api/partner/**")` scopes this chain to the partner API, preventing the HMAC filter from applying unintentionally to health routes.
2. Disable CSRF only for **stateless APIs that do not rely on cookies or browser sessions**. Never use this snippet to disable CSRF across a cookie-authenticated web app.
3. `SessionCreationPolicy.STATELESS` does not verify HMAC by itself; the filter must still execute on every request.
4. The filter sits before `AnonymousAuthenticationFilter`. Because `ExceptionTranslationFilter` occupies a different position in the chain, the filter maps verification errors to `401`/`503` directly; never assume controller advice catches exceptions from custom filters.
5. `anyRequest().denyAll()` ensures newly added routes do not open up accidentally.
6. Scopes govern operation types; **tenant/resource ownership** requires a dedicated guard in the controller/service or method security.
7. `GET /actuator/health` is merely an example health policy; production should separate readiness/liveness and avoid exposing sensitive details.
8. If an application defines multiple `SecurityFilterChain`s, test matcher ordering and fallbacks to confirm no `permitAll` chain accidentally captures partner routes.
9. Split the top-level `public` types in the sample blocks into separate Java files with complete imports and test fixtures. No build was executed while authoring this document.

### 12.1. About `AuthorizationFilter` and Ordering

Spring Security filters are not an arbitrary custom list. In the Servlet stack, `SecurityContextHolderFilter`, authentication filters, `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter`, and `AuthorizationFilter` follow framework-defined ordering. When inserting an HMAC filter, place it so **authentication precedes authorization**, and verify entry points, denied handlers, and context lifecycles against the real chain.

Never place the filter after `AuthorizationFilter` and wonder why permissions always deny; likewise, never replace Spring Security integration with a bare `HandlerInterceptor` when framework principals and authorities are required.

## 13. Controller and Tenant-Based Authorization

A demo controller:

```java
package com.example.partner.orders;

import java.util.Map;
import com.example.partner.security.HmacPrincipal;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/partner")
public class PartnerOrdersController {
    private final OrderService orders;

    public PartnerOrdersController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/whoami")
    public Map<String, String> whoami(
            @AuthenticationPrincipal HmacPrincipal principal) {
        return Map.of(
            "clientId", principal.clientId(),
            "tenantId", principal.tenantId());
    }

    @GetMapping("/tenants/{tenantId}/orders/{orderId}")
    public Object getOrder(
            @AuthenticationPrincipal HmacPrincipal principal,
            @PathVariable String tenantId,
            @PathVariable String orderId) {
        assertSameTenant(principal, tenantId);
        return orders.get(tenantId, orderId);
    }

    @ResponseStatus(HttpStatus.CREATED)
    @PostMapping("/tenants/{tenantId}/orders")
    public Object createOrder(
            @AuthenticationPrincipal HmacPrincipal principal,
            @PathVariable String tenantId,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestBody CreateOrderRequest body) {
        assertSameTenant(principal, tenantId);
        return orders.create(tenantId, idempotencyKey, body);
    }

    private static void assertSameTenant(
            HmacPrincipal principal,
            String requestedTenant) {
        if (!principal.tenantId().equals(requestedTenant)) {
            throw new AccessDeniedException("Tenant denied");
        }
    }
}

// Sample DTO/service interface to keep focus on security integration.
// Split into separate Java files in a real project.
record CreateOrderRequest(String sku, int quantity) {}

interface OrderService {
    Object get(String tenantId, String orderId);
    Object create(
            String tenantId, String idempotencyKey,
            CreateOrderRequest body);
}
```

**Project completion notes:**

- Here, `CreateOrderRequest` and `OrderService` are package-private; adjust visibility and imports when splitting files or packages.
- Authorization must never trust `tenantId` from the URL alone. It compares the URL tenant against **`HmacPrincipal.tenantId()`** from the registry; if a role needs cross-tenant access, implement a dedicated reviewed policy.
- `orders:read` and `orders:write` are enforced by `SecurityFilterChain`; the tenant check is the next layer. Never grant authorities from a client-supplied `X-Scope` header.
- The controller returns `Object` for brevity; production should use strongly typed DTOs, `@Valid` validation, a defined error contract, and tenant-enforced service/DB data access.
- `Idempotency-Key` stays stable across retries of the same operation; when this header influences order creation, **bind it into the HMAC** (signed headers or body) or an equivalent trusted mechanism. If a client can alter the idempotency key without breaking the MAC, they could trigger duplicate operations despite valid nonces.
- `AccessDeniedException` must be tested end-to-end to confirm a public **403** status; MVC exception resolution can interfere depending on configuration.
- Never treat HMAC success as proof that an end user is allowed to approve orders or view all tenant orders; add domain-level authorization wherever business rules require it.

## 14. First Tests: Functionality and Security Invariants

Before running end-to-end MockMvc tests, write unit tests with **positive controls** so a broken verifier always returning `false` does not pass negative tests falsely.

### 14.1. Mandatory Test Matrix

| Code | Condition | Expected |
|---|---|---|
| U01 | `ACTIVE` Key A, valid signature, valid timestamp, fresh nonce | Auth success and principal A |
| U02 | Flip one byte of signature | 401, nonce not claimed |
| U03 | Change `GET` to `POST` after signing | 401 |
| U04 | Change raw path/query after signing | 401 |
| U05 | Change body JSON bytes/whitespace after signing | 401 if exact bytes changed |
| U06 | Omit `X-Key-Id` or send duplicate signing headers | 401/400 per contract |
| U07 | A signs with KA yet claims keyId B | 401, never creates principal B |
| U08 | `REVOKED` key with valid MAC | 401 |
| U09 | Timestamp older than P or ahead by more than F | 401, nonce not claimed |
| U10 | Same signed request replayed within window | 401 replay, handler does not run twice |
| U11 | Redis timeout / unknown claim | 503/5xx fail-closed |
| U12 | Registry unavailable | 503/5xx fail-closed |
| U13 | Auth A succeeds, accesses tenant B | 403/404 per policy |
| U14 | Auth A succeeds, lacks `orders:write` | 403 |
| U15 | POST body > 1 MiB | 413, no unbounded buffering |
| U16 | Redis atomic claim with N concurrent requests | At most one `CLAIMED` |
| U17 | Old key revoked after keep-alive | New request with old key blocked |
| U18 | Proxy rewrites raw URI or body post-signing | MAC mismatch at appropriate hop |
| U19 | Gateway re-signs outbound with dedicated gateway key | Backend verifies; client key never leaks |
| U20 | HTTP/2 multiplexing multiple streams/principals | No authentication reuse across connection |

Tests must assert status, internal reason in test fixtures, **nonce claim count**, `SecurityContext`/principal, handler spies, and DB/outbox side effects. Seeing `401` alone does not prove the verifier works: a `401` might come from an old timestamp, wrong route, or an unexecuted handler.

### 14.2. Generating Signatures Independently in Tests

A simple test-only signer:

```java
package com.example.partner.security;

import java.util.Base64;

public final class TestHmacSigner {
    public static String sign(
            HmacCredential signerCredential,
            HmacCanonicalizer canonicalizer,
            jakarta.servlet.http.HttpServletRequest request,
            byte[] body,
            String timestamp,
            String nonce) {
        byte[] canonical = canonicalizer.bytes(
                request, body, signerCredential.keyId(),
                timestamp, nonce);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signerCredential.mac(canonical));
    }
}
```

This signer **intentionally shares the canonicalizer with the verifier**, making it useful for flow tests while **not proving cross-language contract compliance**. Add independent test vectors containing a test secret, exact canonical bytes, and expected MAC generated by another implementation or reviewed vector; never put production secrets in source.

### 14.3. Sample MockMvc Test Outline

This is a test skeleton with **test fixtures to implement** (test credential repository, test Redis container or mock replay guard, controller/service spies). Do not treat it as an already-executed test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PartnerHmacMvcTest {
    @Autowired MockMvc mvc;
    @Autowired HmacCanonicalizer canonicalizer;
    @Autowired TestHmacCredentials testKeys; // Test-provided fixture

    @Test
    void validSignatureCreatesExpectedPrincipal() throws Exception {
        String timestamp = Long.toString(
                Instant.now().getEpochSecond());
        String nonce = testKeys.newNonce();
        String keyId = "partner-a-k1";

        // Generate signature over the actual MockMvc request-target:
        String sig = testKeys.signRequest(
                "GET", "/api/partner/whoami", "",
                new byte[0], keyId, timestamp, nonce);

        mvc.perform(get("/api/partner/whoami")
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", sig))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.clientId").value("partner-a"));
    }

    @Test
    void wrongMacNeverReachesController() throws Exception {
        // Build valid fixture first, flip 1 byte of raw MAC,
        // re-encode as 43-char Base64URL.
        // Use fake clock + fresh nonce to rule out freshness/replay errors.
        // Assert HTTP 401, no handler call, nonce guard claim count = 0.
    }
}
```

JUnit/MockMvc/Instant imports and `TestHmacCredentials` are intentionally omitted because this is a **test skeleton**, not a standalone runnable file. Real tests must configure the authentication filter and fake/mock registry; calling controllers with `@WithMockUser` **skips the HMAC verifier** and proves nothing about project requirements.

### 14.4. Using a Shared Fixed Clock Across Tests

When testing boundaries, inject `Clock.fixed(Instant.parse("2026-11-28T10:00:00Z"), ZoneOffset.UTC)` into `HmacVerifier`. Derive `X-Timestamp` from the fixture clock alongside an independent test nonce. Calling `Instant.now()` inside the signer while the verifier uses a fixed clock at another instant will yield `401` due to timestamp rather than MAC mismatch.

Explicitly verify both bounds:

```text
P = 120s, F = 30s, now = T

Signed timestamp T - 120s → ACCEPT
Signed timestamp T - 121s → 401 TOO_OLD
Signed timestamp T + 30s  → ACCEPT
Signed timestamp T + 31s  → 401 TOO_FAR_IN_FUTURE
```

## 15. Redis Concurrency and TTL: Beyond "SET NX Works"

### 15.1. TTL Must Cover the Full Replay Window

The verifier accepts timestamps S in the range:

\[
T-F \le S \le T+P
\]

With `P=120`, `F=30`, the valid range spans **150 seconds**. If the first nonce is claimed at `T-30`, it must remain stored **at least until `T+120`**. The demo uses `TTL=170s` including a 20s margin for rounding, scheduling, and skew, though real values must reflect policy and inter-node clock drift.

If TTL were only `P=120s`, the nonce could expire at `T+90` while the timestamp stays valid until `T+120`. The identical signed proof could be re-claimed, creating a **replay bypass**. Never compensate by "adding more logging"—fix retention.

### 15.2. Concurrency Tests with Real Redis

An integration test should:

1. Provision an isolated Redis test container/instance and test key namespace.
2. Build one valid request with a matching MAC, valid timestamp, and fresh nonce N.
3. Dispatch 50 concurrent verification attempts across multiple verifiers sharing that keyspace.
4. Assert **at most one** claim of N succeeds and 49 fail deterministically as duplicates.
5. Verify zero duplicate handler/business side effects.
6. Simulate a Redis timeout after the server may have executed the command, verifying **503** rather than passing or guessing `401` replay.
7. Test Redis failover/lost acknowledged state per your failure model. Atomic `SET NX` in one keyspace does not guarantee global at-most-once across two independent regions.
8. Verify eviction and keyspace TTLs never drop state while timestamps remain valid.

**Never treat a local `ConcurrentHashMap` as sufficient proof** of distributed replay protection. Use it in unit tests to count claim invocations, but integration/chaos tests must exercise real Redis mechanics.

## 16. Gateway/Proxy Integration: Where to Sign and Where to Verify

A common topology:

```mermaid
sequenceDiagram
    participant C as Partner client
    participant G as API Gateway
    participant V as Spring Security HMAC verifier
    participant R as Redis nonce store
    participant B as Backend service
    C->>G: Client HMAC(method, raw URI, body)
    G->>V: Forward per ingress contract
    V->>V: Verify actual ingress canonical + credential
    V->>R: Claim client nonce
    R-->>V: CLAIMED / REPLAY / ERROR
    V->>V: Build trusted principal + authorize
    V->>B: Request protected by internal trust boundary
    B-->>V: Business result
    V-->>C: Public HTTP response
```

When the gateway itself verifies and re-signs outbound requests:

```text
Client → Gateway:
  HMAC(client KA, ingress method/raw URI/body, timestamp Tc, nonce Nc)
Gateway:
  verify KA + nonce Nc
  rewrite per policy
  sign HMAC(gateway KG, outbound method/raw URI/body, Tg, Ng)
Gateway → Backend:
  HMAC gateway KG + signed trusted identity/audience claims
Backend:
  verify KG + nonce Ng, authorize principal/tenant
```

**Never** copy client secrets to the backend, forward unfiltered `X-Verified-Client-Id` headers from the Internet, or trust gateway headers if the backend has an open direct Internet path. All internal claims affecting authorization must be bound by gateway credentials/audience, mTLS, or equivalent trust guarantees.

### 16.1. Gateway Matrix

| Case | Action | Expected |
|---|---|---|
| G01 | Forward raw path/query/body intact | Ingress MAC passes |
| G02 | Proxy appends a query param after client signs | MAC fails, or gateway verifies before rewrite |
| G03 | Proxy turns `%2F` into `/` | Contract test detects raw-path mismatch |
| G04 | Gateway changes POST→PUT keeping client signature | MAC fails |
| G05 | Gateway re-signs outbound post-rewrite with KG | Backend verifies exact key/hop |
| G06 | Gateway retries outbound with same Ng | Backend replay guard rejects |
| G07 | Gateway retries outbound with fresh Ng for same business op | Auth passes if valid; idempotency prevents double-submit |
| G08 | Gateway key revoked | Backend rejects; public 5xx per boundary mapping |
| G09 | Duplicate `X-Key-Id` or algorithm header | Rejected or uniquely canonicalized per contract |
| G10 | Direct backend path bypassing gateway | Backend still enforces boundary authentication |
| G11 | HTTP/2 multiplexes multiple clients | No mixed principals or nonces |
| G12 | Gateway uses stale credential cache after revocation | Never accepts old credential beyond freshness guarantee |

### 16.2. Using Testcontainers / Proxy Test Harnesses

- Test the API behind a production-like proxy path, not only internal Servlet `MockMvc`.
- Capture **method, raw URI/query, signed headers, and body digest** across both test boundaries under access controls; never log full production bodies or signatures.
- Test percent-encoding, empty queries, duplicate queries, JSON whitespace, `Content-Encoding`, chunked transfers, and HTTP/2.
- If the gateway authenticates upstream of the backend, the backend must recognize it is verifying the **gateway principal** rather than mistaking the gateway HMAC for the client HMAC.
- For large bodies, cap uploads and buffering at both gateway and backend so neither hop buffers unboundedly.
- Internal backend `401` errors must not leak internal `WWW-Authenticate` realms straight back to Internet clients by mistake.

## 17. Credential Rotation and Revocation in the Project

**Routine rotation** may run separate `old/new` credentials for one client across a short overlap deadline, whereas **compromise incidents** usually require revoking `old` immediately with zero grace period.

### 17.1. State Machine

```mermaid
flowchart LR
    P["PENDING"] --> A["ACTIVE"]
    A --> S["SUSPENDED"]
    S --> A
    A --> R["REVOKED"]
    S --> R
    A --> E["EXPIRED"]
    R --> X["Never restore ACTIVE if compromised"]
```

Use a new key ID and an independent secret for rotation. The registry stores `algorithm`, `canonicalVersion`, `audience`, `notBefore/expiresAt`, `ownerClientId`, `tenantId`, `state`, and `policyRevision`. Because stale caches can let a pod keep accepting revoked keys:

- Enforce policy revision/freshness per requirements rather than relying solely on invalidation events.
- Negative-test the old key with a **valid MAC and fresh nonce** post-revocation across all gateways, regions, and DR sites.
- Never allow an existing authenticated TCP/TLS connection to bypass post-revocation checks.
- When the credential store is unavailable, fail closed; never fall back to a global secret.
- Never emit new secrets in public errors, logs, tickets/chat, or CI output.
- When verifying with the new key, load scopes/tenant from the new registry record rather than blindly copying the old key's permissions.

### 17.2. Testing Cutover and Avoiding False Positives

An old-key request returning `401` could be due to an expired timestamp or reused nonce, which **does not** prove revocation. Post-revocation tests must sign a **brand-new request using the old test secret**, an in-window timestamp, and an unused nonce on a route where the verifier runs; assert internal `credential_revoked` and public `401`. A positive control with the new key must pass on the same route. Never rely solely on the count of newly created keys to declare migration complete.

## 18. Spring WebFlux: Separate Extension Path

For **Spring WebFlux** services, never copy `OncePerRequestFilter`, `HttpServletRequestWrapper`, thread-local `SecurityContextHolder`, and synchronous `StringRedisTemplate` and call `.block()` on the Netty event loop.

Logically equivalent WebFlux architecture:

```text
ServerWebExchange
  → WebFilter/AuthenticationWebFilter
  → read bounded DataBuffer stream (proper ownership/release)
  → canonicalize actual URI/method/body bytes
  → non-blocking credential lookup
  → reactive Mac verifier + timestamp check
  → reactive Redis SET NX TTL
  → ReactiveSecurityContextHolder context from verified principal
  → ServerHttpSecurity authorization rules
  → handler + business idempotency
```

Points to verify:

- Reading the body is a **single-consumption reactive stream**; if auth needs the body, wrap/cache it with a bounded decorator so downstream reads the exact bytes, releasing `DataBuffer`s cleanly on error or cancellation.
- Unbounded `DataBufferUtils.join` risks memory exhaustion; use the `maxByteCount` overload or bounded streaming.
- Never call `.subscribe()` manually inside the filter; compose `Mono`/`Flux` so the auth outcome gates invoking the chain.
- `ReactiveSecurityContextHolder` and Reactor Context follow subscriber/request scope, not `ThreadLocal` across streams.
- Use `ServerAuthenticationEntryPoint` for 401 and `ServerAccessDeniedHandler` for 403; map Redis failures to `503/5xx` fail-closed.
- Reactive cancellation after a Redis claim is not a reason to delete the nonce; it is uncertain whether downstream business logic started.
- `WebTestClient` tests must traverse the real `SecurityWebFilterChain` and verify body replay; never just mock the principal.

**Key takeaway:** Servlet MVC and WebFlux differ in I/O and security context mechanics, yet the **cryptographic invariants** never change: exact credential secret, signed canonical bytes, valid MAC, timestamp, nonce, authorization, and fault handling.

## 19. Observability, Logging, and Incident Response

A well-operated HMAC system tracks more than "401 count". Separate authentication, authorization, and dependency failures:

| Metric/Event | Suggested Finite Labels | Purpose |
|---|---|---|
| `hmac_auth_decisions_total` | `hop,outcome,reason` | 401 by `invalid_mac`/`unknown_key`/`timestamp`/`replay` |
| `hmac_nonce_claim_total` | `hop,result` | `claimed`/`already_exists`/`error` |
| `hmac_timestamp_delta_seconds` histogram | `hop,route_class` | Clock skew and sign-to-verify delay |
| `hmac_nonce_store_latency_seconds` | `region,operation` | Redis timeouts/latency |
| `hmac_credential_lookup_duration_seconds` | `result` | Registry cache/DB behavior |
| `hmac_revoked_credential_attempts_total` | `hop` | Revoked key attempts without blaming an actor |
| `hmac_policy_revision_lag_seconds` | `region` | Revocation/rotation propagation |
| `hmac_gateway_outbound_attempts_total` | `hop,outcome` | Internal retries/re-signing |
| `http_server_requests_seconds` | `route_template,status` | Availability and user-visible latency |
| `business_idempotency_conflicts_total` | `operation_type` | Retries of the same operation |

Never use raw key IDs, nonces, signatures, raw URIs, bodies, request IDs, or arbitrary client IDs as Prometheus labels due to cardinality and privacy/security risks. For per-client analysis, write to an access-controlled **protected event store**, attaching identity only when backed by verified MAC proof and clearly stating attribution confidence.

### 19.1. Triaging a Spike in 401s

1. `invalid_mac` spikes after gateway deploy → inspect canonical raw path/query/body rewrites, key IDs, and signature encoding.
2. `timestamp_window` spikes → inspect seconds vs. milliseconds, NTP, SDKs signing too early before queuing, clock skew, and P/F.
3. `nonce_replay` spikes → inspect SDK HTTP retries, gateway outbound re-signing, nonce generators, and namespaces; do not jump straight to assuming key compromise.
4. `credential_revoked` spikes → inspect rotation/cutover, stale caches, old key usage; never re-enable compromised keys.
5. `503` spikes → inspect registry/vault/Redis, pools, timeouts, and circuit breakers; **never** switch to fail-open.
6. `403` spikes after auth passes → inspect scope/tenant mappings and authorization policies; never tweak MACs to "fix 403s".
7. Replays drop to 0 after restart → run a negative canary; telemetry or nonce state may have been wiped rather than attacks stopping.

## 20. Full Acceptance Table

| ID | Scenario | Evidence to Collect |
|---|---|---|
| A01 | Valid HMAC `GET whoami` | 200, verified `clientId` |
| A02 | Valid HMAC `POST` JSON body | Handler receives exact body, not consumed by filter |
| A03 | Wrong first/last byte of MAC | 401, no principal, no nonce claim |
| A04 | Unknown key ID | Generic 401, no registry state leaked |
| A05 | Revoked key, valid MAC | 401, stale cache does not allow through |
| A06 | Key A signs under keyId B | 401, never creates principal B |
| A07 | Missing/duplicate signing headers | Rejected per contract |
| A08 | Old/future timestamp outside P/F | 401, no nonce claim |
| A09 | Resend same signed proof | 401 replay, no duplicate side effect |
| A10 | Redis timeout after possible claim | 503, fail-closed |
| A11 | Registry timeout | 503, fail-closed |
| A12 | Body > 1 MiB | 413, bounded memory |
| A13 | Modify method/path/query/body post-signing | 401, verifier at right hop |
| A14 | HMAC passes, lacks scope | 403 |
| A15 | HMAC passes, accesses another tenant | 403/404 per policy |
| A16 | HMAC passes with full scope/tenant | Handler permitted to run |
| A17 | Concurrent identical proof across two nodes | At most one accepted claim |
| A18 | Nonce TTL < P+F | Security test FAILS |
| A19 | Active-active regions not sharing nonce state | Test detects replay bypass |
| A20 | HTTP/2 requests for multiple principals | No auth context leakage |
| A21 | Gateway re-signs with dedicated key | Backend verifies exact audience |
| A22 | Gateway rewrites signed path/body | Canonical contract test |
| A23 | Old/new key rotation | Explicit per-credential policy |
| A24 | Old key revoked post-cutover | Old valid-MAC request blocked |
| A25 | POST retry with new nonce and same `Idempotency-Key` | Single logical order |
| A26 | Client auto-falls back across algorithms/keys on 401 | SDK test FAILS |
| A27 | Public error leaks secret/expected MAC | Security test FAILS |
| A28 | Prometheus labels contain raw nonce/clientId | Observability review FAILS |
| A29 | CORS OPTIONS or health route | Explicit route policy, no API bypass |
| A30 | Fallback chain accidentally `permitAll`s partner route | Security test FAILS |
| A31 | Global secret shared across A/B | Cross-client test FAILS |
| A32 | Request returns 404/405 from routing before verifier | Must exclude false-positive tests |
| A33 | Slow body upload exceeding time window | Freshness checked at final decision |
| A34 | Gateway/backend key revoked | Internal deny, accurate public mapping |
| A35 | Redis failover loses acknowledged write | Do not claim at-most-once without guarantees |
| A36 | Signed idempotency key altered between attempts | MAC fails or policy rejects if protected |
| A37 | WebFlux test reuses Servlet filter | Architecture review FAILS |
| A38 | CSRF disabled on browser-cookie routes | Security review FAILS |

### 20.1. Project Grading Breakdown

| Category | Suggested Weight | Standard |
|---|---:|---|
| Canonical contract and HMAC verifier | 25% | Byte-accurate, strict Base64URL MAC, per-key secret |
| Spring Security integration | 20% | Filter ordering, principal, scopes, 401/403 |
| Replay/freshness and Redis | 20% | Atomic NX TTL, clock boundaries, fail-closed |
| Cross-client isolation and authorization | 15% | Tenant/scope denial, never trust header claims |
| Tests/gateway/rotation | 15% | Positive+negative controls, proxy, revocation |
| Observability/runbook/documentation | 5% | Finite metrics, incident diagnosis, ADRs |

Weights are **learner guidelines**, not framework rules. Any severe fail-open flaw or cross-tenant impersonation must be treated as **failing security**, irredeemable by high documentation marks.

## 21. Phased Hands-On Execution

### Phase 1 — Build Skeleton and Signing Contract

1. Initialize Spring Boot MVC with Spring Security, Redis, and chosen test dependencies.
2. Define routes, credential metadata, canonical version, and 401/403/503 contracts.
3. Create golden fixtures: exact method/raw path/query/body bytes, timestamp, nonce, test secret, and expected HMAC-SHA256 Base64URL; compute vectors independently where possible.
4. Test that signer and server canonicalizer produce identical bytes across percent-encoding, empty queries, and JSON whitespace variants.

**Checkpoint:** changing a single byte in method/path/query/body/timestamp/nonce must fail the MAC.

### Phase 2 — Authentication in Spring Security

1. Build `CredentialRepository` with two distinct test credentials and `ACTIVE/REVOKED` states.
2. Build `HmacVerifier` checking strict headers/signatures, credential state, and MAC.
3. Build `CachedBodyRequest` so the filter hashes/verifies body bytes while controllers can still read them.
4. Build `HmacAuthenticationFilter` placed before `AnonymousAuthenticationFilter` in the partner chain.
5. Build `HmacPrincipal` and populate authorities from registry scopes.
6. Verify `GET /whoami` returns only the authenticated identity, ignoring self-declared `X-Client-Id`.

**Checkpoint:** A cannot sign under key ID B, bad MAC returns 401, valid MAC yields the exact principal.

### Phase 3 — Replay Protection and Infrastructure Faults

1. Configure `Clock` and P/F/TTL per ADR.
2. Add Redis atomic `ReplayGuard` scoped per credential matching the trust boundary.
3. Test fresh nonces, duplicate nonces, Redis timeouts, and body upload delays.
4. Test P/F boundaries and TTL retention against early expiry.
5. Never claim nonces on invalid MACs; separate 401 replay from 503 dependency errors.

**Checkpoint:** a validly signed request yields at most one accepted claim across verifiers; unavailable Redis never lets requests pass.

### Phase 4 — Authorization, Gateway, and Idempotency

1. Declare `hasAuthority("SCOPE_orders:read/write")` per HTTP method/route.
2. Enforce tenant/resource checks from the verified principal in controllers/services.
3. Add `Idempotency-Key` for POSTs; protect integrity per contract.
4. Route test requests through a real proxy/gateway, clarifying ingress verification vs. outbound re-signing.
5. Separate gateway→backend keys from client keys; test revoked gateway keys.

**Checkpoint:** valid HMAC lacking permission returns 403; POST retry with a fresh nonce does not duplicate orders.

### Phase 5 — Security Testing, Monitoring, and Hardening

1. Execute matrix A01–A38 and flag evidence vs. false positives.
2. Add metrics for reason enums, latency, Redis state, and client integration health.
3. Verify key rotation/revocation cache freshness across pods and DR.
4. Test Redis concurrency, failover, body size limits, duplicate headers, and HTTP/2.
5. Review secret handling, vault permissions, logging, scoping, CI configs, and rollbacks that never fail open.
6. Author ADRs: canonical bytes, P/F/TTL, namespaces, key lifecycle, error semantics, proxy rewriting, rate limiting, and idempotency.

**Checkpoint:** zero HMAC bypasses on business routes, zero 401s masking Redis outages, zero global secrets shared across clients.

## 22. Self-Assessment Questions

1. Why is placing a verifier in `OncePerRequestFilter` insufficient without setting `Authentication` and proper authorities?
2. When a request sends `X-Key-Id=B` yet computes the MAC with secret A, which principal must Spring Security create?
3. Why does `ContentCachingRequestWrapper` not automatically solve every case where a filter already read the full body?
4. How do you guarantee hashing the exact received bytes when JSON could be serialized differently?
5. For `GET /api/partner/whoami`, why must every request be authenticated even over a keep-alive connection?
6. Where in the filter order should authentication be placed relative to authorization?
7. Why shouldn't `@RestControllerAdvice` be the sole error-handling mechanism for security filters?
8. Distinguish `AuthenticationEntryPoint` from `AccessDeniedHandler`.
9. Why must a Redis timeout return `503/5xx` instead of `401` or accepting the request?
10. Can a valid signature with an expired timestamp ever create `Authentication`?
11. With `P=120`, `F=30`, why is a nonce TTL of `120` insufficient?
12. Why must requests with invalid MACs never claim a nonce?
13. When A uses its secret to sign under keyId B, why are per-client secrets mandatory?
14. Why is granting `orders:read` insufficient to let a client read any tenant?
15. Why must every HTTP retry attempt be re-signed with a fresh nonce and timestamp?
16. Do an HMAC nonce and a business idempotency key serve different roles?
17. When a gateway rewrites a URI after signing, can the client's signature stay valid unmodified?
18. Why must the backend never trust `X-Verified-Client-Id` arriving from the Internet?
19. If a Redis primary failover loses acknowledged nonces, does `SET NX` still prove global at-most-once?
20. Why shouldn't Servlet filter code be reused inside WebFlux?
21. Does a `401` from a revoked key automatically prove the MAC implementation works?
22. How do you test key rotation without timestamp/nonce false positives?
23. When a new route is added to the API, why does `anyRequest().denyAll()` lower risk?
24. When may CSRF be disabled, and why must it never be disabled globally for cookie-based browser apps?
25. Why should `Authentication` from a valid key lacking a scope return `403` rather than `401`?
26. Which fields belong in security audit events, and which must never be logged?
27. Why is a key ID insufficient as an identity before MAC verification?
28. How can retries/replays be measured per hop so gateway faults aren't blamed on clients?
29. Which tests could a verifier that always returns `401` pass falsely? How do positive controls prevent that?
30. What evidence proves the project is ready to integrate into a larger system?

**Target outcome:** learners build a **Spring Security project integrating HMAC authentication** over HTTP requests with a defined canonical contract, per-request filter and security context, per-client credentials/secrets, atomic Redis anti-replay, safe timestamp windows and TTLs, scope/tenant authorization, `401`/`403`/`503` semantics, gateway re-signing, and key rotation—verified by functional, security, and operational tests rather than a standalone HMAC function disconnected from the framework.
