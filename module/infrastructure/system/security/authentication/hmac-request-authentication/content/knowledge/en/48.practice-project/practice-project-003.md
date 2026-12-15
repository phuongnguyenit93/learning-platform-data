# Writing a Server Verifier: Hands-On Project for HMAC HTTP Request Authentication

## 1. Problem Statement and Required Deliverables

In the **Hands-On Project** chapter, the **Writing a server verifier** exercise requires building the server side that receives signed HTTP requests, reconstructs the **canonical request**, verifies the HMAC, rejects expired or replayed requests, and establishes a Spring Security identity **only after all authentication conditions succeed**.

The learning scope of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` covers authenticating HTTP requests with a **shared secret**, signing method, URI, headers, or body per a contract; preventing replay via timestamp/nonce; managing key rotation; testing with proxies/gateways; and **distinguishing authentication from authorization**. This is a **hands-on server-side** project: beyond understanding the mechanics, learners must assemble the components into a working lab API and prove that failure cases are blocked before business logic executes.

**Demo context:** A partner `partner-a` calls `POST /api/partner/orders?source=partner` to create an order. The client holds `clientId`, `keyId`, and a secret. The Spring Boot backend verifies HMAC-SHA256, timestamp, and nonce in Redis; when valid, it constructs an `Authentication` carrying authorities granted from the server-side credential record. A request with a valid signature that lacks `orders:write` must still receive `403`.

### Mandatory Outcomes

Upon completion, the learner must have:

- A **byte-level** `HMAC-V1` signing contract clear enough for client and server in two languages to produce identical MACs.
- A verification suite comprising a parser/validator, client–key scoped credential lookup, canonicalizer, HMAC verifier, freshness checker, and replay guard.
- A `SecurityFilterChain` that introduces no bypasses on protected routes and never issues a principal from self-declared headers.
- Body/input bounds to prevent DoS and a request wrapper allowing controllers to re-read the **exact signed bytes**.
- Atomic Redis nonce reservation that **fails closed** whenever nonce freshness cannot be confirmed.
- A business endpoint enforcing authorization separately from authentication.
- Unit/integration/security tests with negative cases, side-effect assertions, and gateway tests.
- Short operational documentation: secret configuration, time/nonce policy, key rotation, observability, demo limitations, and production upgrade paths.

**Boundary:** All examples are **educational implementation patterns** using dummy secrets and test data. Never deploy verbatim to production without a secret manager, credential lifecycle/HA, real proxy testing, security review, and corresponding fault-injection testing. The document illustrates code across multiple Java files, but **this Knowledge article does not create project files automatically**.

## 2. Minimum Prerequisites and Recommended Tech Stack

Assumes Java 17+ and a Spring Boot 3.x application using Spring Security 6.x. The core APIs illustrated are Spring MVC/Servlet; WebFlux requires a dedicated reactive implementation—never copy a `OncePerRequestFilter` into a `WebFilter` assuming identical semantics.

| Component | Demo Technology | Role |
| --- | --- | --- |
| HTTP server | Spring Boot Web / Spring MVC | Receives HTTP traffic and dispatches to controllers. |
| Security | Spring Security `SecurityFilterChain`, `OncePerRequestFilter` | Protects routes, manages principals and authorization. |
| HMAC/JCA | `javax.crypto.Mac`, `SecretKeySpec` | Computes HMAC-SHA256 tags. |
| Body digest | `MessageDigest` SHA-256 | Produces lowercase hex from exact raw entity bytes. |
| Time | `Instant` and injectable `Clock` | Validates UTC timestamps within a defined time window. |
| Credential repository | In-memory demo from environment configuration | Looks up secrets and authorities by client/key, modeling a real secret manager. |
| Replay store | Spring Data Redis `StringRedisTemplate` | `SET NX` with TTL, shared across verifiers. |
| Tests | JUnit 5, Spring Boot Test, MockMvc, test Redis | Tests canonical/MAC, filter, replay, `401`/`403`/side effects. |
| Proxy test | Lab HTTPS ingress/nginx/gateway | Verifies signed targets/headers after TLS termination and rewrites. |

A `build.gradle` snippet might declare:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}
```

Declare a specific Spring Boot plugin/BOM version **compatible with the project** and Java 17+ toolchain outside this snippet. Never assume an arbitrary new version is compatible with a real system; check the migration guide for the chosen framework version. For Redis tests, use an isolated test instance or Testcontainers per project workflow—**never connect to production Redis**.

### Suggested Source Layout

```text
src/main/java/com/example/hmac/
  HmacDemoApplication.java
  HmacSecurityConfig.java
  CachedBodyRequest.java
  HmacAuthenticationFilter.java
  HmacRequestVerifier.java
  CredentialRepository.java
  DemoCredentialRepository.java
  NonceStore.java
  RedisNonceStore.java
  OrderController.java
  OrderService.java

src/test/java/com/example/hmac/
  HmacCanonicalVectorTest.java
  HmacRequestVerifierTest.java
  HmacMvcSecurityIntegrationTest.java
  ReplayStoreIntegrationTest.java
  GatewayContractTest.java
```

This is a **target lab layout**, not a list of auto-generated files. The code blocks below use package `com.example.hmac` and focus on core logic; add appropriate imports when moving into an IDE. Several auxiliary snippets are clearly marked as pseudocode/test skeletons and must not be treated as executed tests.

## 3. The HMAC-V1 Contract: Freeze Before Coding

This exercise picks **one** illustrative signing format so signer and verifier do not invent diverging normalizations. It is **not** a built-in Spring Security format.

### 3.1. HTTP Request

```http
POST /api/partner/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Version: HMAC-V1
X-Client-Id: partner-a
X-Key-Id: key-a-01
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 8f247364-7d4b-479e-8c36-b640f1ad39a0
X-Signature: <Base64 of 32-byte HMAC-SHA256 tag>

{"sku":"P100","quantity":2}
```

This is a **wire fixture with placeholders**, not yet a validly signed request. When running the lab, replace the timestamp with the current lab clock time, generate a fresh UUID v4, and compute the signature with the test secret.

Rules:

1. `X-Hmac-Version` must be exact `HMAC-V1`; the version is included in the first line of the canonical request.
2. `X-Client-Id` and `X-Key-Id` must each have exact one value matching a finite grammar and **are signed**; they are strictly lookup hints prior to verification.
3. `X-Timestamp` has exact one whole-second UTC value `yyyy-MM-dd'T'HH:mm:ss'Z'`, e.g., `2026-11-28T03:00:00Z`.
4. `X-Nonce` is a canonical lowercase UUID v4, must be fresh within the credential's namespace, and **is signed**.
5. `X-Signature` is standard **padded** Base64 of the 32-byte tag, thus 44 characters for SHA-256; do not sign the signature header itself.
6. HTTP method is uppercase ASCII; the public request-target uses the **raw path and raw query per contract**, without auto-sorting queries or decoding percent escapes.
7. Lab `Host` must be `api.example.test`, compared by the server against the expected authority; production requires proper public authority and trusted proxy policies.
8. `Content-Type` in the demo must be exact `application/json`, without adding `charset`. This is a demo rule to clarify signed header grammar.
9. Body hash is the SHA-256 of the **exact HTTP entity bytes consumed by the handler**, not a parsed and re-serialized JSON object.
10. Duplicate/CRLF headers, ambiguous URIs, non-canonical signatures, and oversized bodies are rejected before issuing a principal.

### 3.2. 10-Line Canonical Request

Sign the 10 lines below, joined by LF `0x0A`, **with no trailing LF**:

```text
HMAC-V1
POST
/api/partner/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-a-01
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<64 lowercase hex of SHA-256 over raw body bytes>
```

Exact count: 1 version + 1 method + 1 raw target + 7 field lines = **10 lines**. The final line always holds 64 lowercase hex characters from computing the actual digest, never a placeholder.

```text
rawBody       = UTF8('{"sku":"P100","quantity":2}')
bodyHash      = SHA256(rawBody)
canonical     = UTF8(join10LinesUsingLFWithoutTrailingLF)
tag           = HMAC_SHA256(sharedSecretBytes, canonical)
X-Signature   = standardBase64(tag)
```

For example, the SHA-256 of a **0-byte empty body** is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This is **not** the tag for the order-creation POST request. Final golden vectors must record test secret bytes, raw body bytes, expected canonical hex, and expected Base64 HMAC **cross-checked by an independent signer**, never using the production canonicalizer itself to compute expected outputs.

### 3.3. Distinguishing Wire Bytes from HTTP Semantics

The following pairs may share meaning in JSON/query parsers yet are **not byte-equivalent** under HMAC-V1:

| Input | Variant | Consequence |
| --- | --- | --- |
| Query | `?a=1&b=2` and `?b=2&a=1` | Different raw target, different MAC. |
| Encoding | `%20` and `+` | Do not convert representations before verification. |
| Duplicate query | `?tag=a&tag=b` and `?tag=b` | Do not use a Map that drops parameters. |
| JSON | `{"a":1}` and `{ "a": 1 }` | Different raw body digest. |
| Unicode | Precomposed vs. decomposed `é` | UTF-8 bytes can differ despite identical rendering. |
| Header | `application/json` and `application/json;charset=UTF-8` | Demo mandates exact value; do not relax grammar automatically. |
| Line endings | LF and CRLF/trailing LF | Different canonical bytes, different tag. |
| Body | Zero bytes and text `{}` | Different SHA-256. |

Successful HMAC verifies only the **signed scope**. If headers selecting tenant, idempotency key, or path routing are security-relevant, include them in the signed fields of the real contract or avoid trusting unsigned values as authoritative inputs.

## 4. Server Verifier Architecture and Trust Boundaries

```mermaid
flowchart LR
    C["Client signer"] -->|"HTTPS + HMAC headers + body"| G["TLS gateway"]
    G -->|"Trusted route/Host policy"| F["Spring Security HMAC filter"]
    F --> B["Bounded raw-body cache"]
    B --> P["Strict parser + scoped key lookup"]
    P --> M["Canonical bytes + HMAC compare"]
    M --> T["UTC timestamp freshness"]
    T --> R["Shared Redis atomic nonce reserve"]
    R --> A["Authenticated principal"]
    A --> Z["Authorization orders:write"]
    Z --> H["Order handler + business side effect"]

    P -.-> K[("Key repository / secret manager")]
    R -.-> S[("Redis")]
```

Every step from client to verifier handles **untrusted** data. The `X-Client-Id` header does not create a principal; buffered body bytes may not invoke business logic before MAC verification; a Redis timeout **is not** confirmation of a fresh nonce.

**Invariants to test:**

- The filter must execute on **every protected route**, not just a happy-path controller.
- Create `Authentication` only after MAC/key/timestamp/nonce all pass; authorities come from the server-side record.
- A request with a bad/missing tag, expired timestamp, replay, or revoked key **must never call the business service**.
- If the replay store fails, protected operations **fail closed**; e.g., return 503, never create a principal.
- If HMAC is valid but `orders:write` is missing, Spring Security returns **403** and never executes the controller.
- The gateway must preserve the public target or verify before rewriting and pass an authenticated assertion, never trusting client-supplied `X-Original-URI`.

### 4.1. Demo Status Semantics

| Outcome | Illustrative Status | Behavior |
| --- | --- | --- |
| Missing/bad signature, wrong/revoked key, expired/future timestamp, nonce replay | 401 | No identity issued, no handler execution. |
| Raw body exceeds limit | 413 | Stop reading; never buffer unboundedly. |
| Replay store unavailable or crypto infrastructure failure | 503 | **Fail closed**, no handler execution. |
| Valid HMAC principal lacking `orders:write` | 403 | Authenticated, denied by authorization. |
| Valid order, authn/authz pass | 201 | Single business creation; response includes ID. |
| Malformed JSON body after verification | 400 | Authentication may have passed; payload error differs from MAC failure. |

This is a **demo contract decision**, not a universal status code requirement for all APIs. `401` carries HTTP challenge semantics (`WWW-Authenticate`); when designing a custom HMAC header scheme, document the authentication challenge and return an appropriate response. Never leak details about key existence or revocation to unauthenticated callers.

## 5. Implementation Phases and Progress Gates

| Phase | Work | Completion Criteria |
| --- | --- | --- |
| P1 | Freeze HMAC-V1 contract, golden bytes/tag. | Two independent signers produce identical expected outputs; input mutation tests show clear results. |
| P2 | Bounded body reading, strict header parsing. | Duplicate/malformed headers and oversized bodies are rejected. |
| P3 | Scoped key repository and HMAC comparison. | Valid/mismatch tags, key state, and tenant isolation are all testable. |
| P4 | Timestamp, atomic nonce store + TTL. | Expired/future/replay and Redis failures fail closed. |
| P5 | Spring Security filter + controller. | 201 for valid, 401/403/413/503 for exact reasons, zero side effects when denied. |
| P6 | Full-chain/gateway/replay concurrency tests. | No bypass via proxy/route/method or across nodes. |
| P7 | Runbook, audit/metrics, key lifecycle. | Alert/fail-safe plans and rotation/revocation tests in place. |

Never declare "P5 complete" just because one request returns `201`: if the filter accidentally failed to run, the endpoint could still return 201. You need **negative canaries** and side-effect assertions.

## 6. Preparing the Application and Lab Data

### 6.1. Configuration

Use a randomly generated test secret (at least 32 bytes) supplied via environment variables or secret configuration. Never hard-code production secrets into Java, Git, Docker images, or logs.

```yaml
# application.yml - illustrative contents for learners to create in their lab project
server:
  port: 8080

spring:
  data:
    redis:
      host: localhost
      port: 6379

demo:
  hmac:
    secret-base64: ${DEMO_HMAC_SECRET_BASE64:}
```

Command to generate a test secret on systems with OpenSSL:

```bash
openssl rand -base64 32
```

Export the output into `DEMO_HMAC_SECRET_BASE64` **on a secure lab shell**; never commit or paste real secrets into logs or tickets. In production pipelines, use a secret manager/KMS with least-privilege access, key rotation, and auditing.

**Configuration note:** `demo.hmac.secret-base64` is an example; if unset, the application should **fail startup**, never falling back to a default secret like `password123`. Spring Boot Test may configure a dedicated fixed dummy secret for tests.

### 6.2. DemoApplication and Clock

```java
package com.example.hmac;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class HmacDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(HmacDemoApplication.class, args);
    }

    @Bean
    Clock utcClock() {
        return Clock.systemUTC();
    }
}
```

`Clock.systemUTC()` provides the host's UTC wall-clock, **which does not guarantee the host is synchronized**. NTP/chrony, clock skew limits, and verifier node readiness still require monitoring. In unit tests, inject `Clock.fixed` to verify time boundaries without altering the system clock.

## 7. Credential Repository: Never Turn Client ID Into Principal

### 7.1. Interface and Record

```java
package com.example.hmac;

import java.time.Instant;
import java.util.Optional;
import java.util.Set;

enum KeyStatus {
    ACTIVE, VERIFY_ONLY, REVOKED, EXPIRED
}

record Credential(
    String clientId,
    String keyId,
    byte[] secretBytes,
    KeyStatus status,
    Instant notBefore,
    Instant notAfter,
    Set<String> authorities
) {
    boolean canVerifyAt(Instant now) {
        return (status == KeyStatus.ACTIVE
                    || status == KeyStatus.VERIFY_ONLY)
                && !now.isBefore(notBefore)
                && now.isBefore(notAfter);
    }
}

interface CredentialRepository {
    Optional<Credential> findScoped(String clientId, String keyId);
}
```

**Note:** a record holding `byte[]` is used only for demo clarity; mutable byte arrays need lifecycle management and must never be included in `toString()`, debugger dumps, or logs. Switching to a data class that auto-logs all properties increases key exposure risk. Production secrets should be accessed via authorized mechanisms with cache policies, rotation/revocation, and platform-appropriate memory zeroization rules.

### 7.2. Lab-Only In-Memory Repository

```java
package com.example.hmac;

import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
final class DemoCredentialRepository implements CredentialRepository {
    private final Credential labKey;

    DemoCredentialRepository(
            @Value("${demo.hmac.secret-base64:}") String base64) {
        if (base64 == null || base64.isBlank()) {
            throw new IllegalStateException(
                "Lab HMAC secret must be configured");
        }
        byte[] bytes = Base64.getDecoder().decode(base64);
        if (bytes.length < 32) {
            throw new IllegalStateException(
                "Lab secret must contain at least 32 bytes");
        }

        this.labKey = new Credential(
            "partner-a", "key-a-01", bytes, KeyStatus.ACTIVE,
            Instant.parse("2020-01-01T00:00:00Z"),
            Instant.parse("2035-01-01T00:00:00Z"),
            Set.of("orders:write")
        );
    }

    @Override
    public Optional<Credential> findScoped(
            String clientId, String keyId) {
        if (labKey.clientId().equals(clientId)
                && labKey.keyId().equals(keyId)) {
            return Optional.of(labKey);
        }
        return Optional.empty();
    }
}
```

The wide validity window is a **lab simplification**, not a production key rotation policy. To test `403`, swap/inject a test credential granting only `orders:read` and send a request validly signed with that secret. Never edit `X-Roles` over HTTP to grant permissions, as authorities must originate from the repository **after verification**.

### 7.3. Credential Threat Model

- `clientId` and `keyId` before MAC are strictly lookup hints; validate their grammar, size, and rate limits.
- Key IDs may collide across tenants; the repository must query by **client/tenant scope + key ID**, never trying every secret system-wide.
- A `REVOKED` key must be rejected even if the MAC matches. `VERIFY_ONLY` means the server temporarily verifies during an overlap window; cryptographically, the server cannot tell whether a client **continues signing new requests with the old key** while holding the secret.
- In production, credential caches need bounded staleness, revocation invalidation, and policy change auditing; never fail open if the key store is untrusted.
- HMAC uses symmetric keys; both client and server hold the secret, so tags **lack non-repudiation** compared to asymmetric signatures.

## 8. Bounded Raw-Body Wrapper for Spring MVC

The verifier must hash the body before the controller reads `@RequestBody`. Reading `request.getInputStream()` without caching and replaying causes the controller to see an empty stream. `ContentCachingRequestWrapper` does not automatically make an already-consumed stream re-readable in the way needed here; thus the demo uses an explicit, bounded wrapper.

```java
package com.example.hmac;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

final class BodyTooLarge extends RuntimeException {}

final class CachedBodyRequest extends HttpServletRequestWrapper {

    private final byte[] body;

    private CachedBodyRequest(
            HttpServletRequest original, byte[] body) {
        super(original);
        this.body = body;
    }

    static CachedBodyRequest read(
            HttpServletRequest request, int maxBytes)
            throws IOException {

        if (request.getContentLengthLong() > maxBytes) {
            throw new BodyTooLarge();
        }

        byte[] bytes = request.getInputStream()
            .readNBytes(maxBytes + 1);

        if (bytes.length > maxBytes) {
            throw new BodyTooLarge();
        }
        return new CachedBodyRequest(request, bytes);
    }

    byte[] bodyBytes() {
        return body;
    }

    @Override
    public int getContentLength() {
        return body.length;
    }

    @Override
    public long getContentLengthLong() {
        return body.length;
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream cursor =
            new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override
            public int read() {
                return cursor.read();
            }

            @Override
            public boolean isFinished() {
                return cursor.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Synchronous MVC demo only");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        return new BufferedReader(new InputStreamReader(
            getInputStream(), StandardCharsets.UTF_8));
    }
}
```

**Explicit limitations:** this is a **synchronous Servlet MVC lab** wrapper, supporting neither asynchronous `ReadListener` semantics nor large streaming uploads. Never copy it into async processing or WebFlux. Production requires evaluating body limits, content encoding, Servlet container limits, request parsing, chunked transfers, cancellation, memory budgets, and error handling. `readNBytes(max+1)` creates a bounded buffer instead of allocating by attacker-declared `Content-Length`; however, you must still configure request/header limits and body read timeouts at the gateway and container.

**Invariant:** the controller receives the exact `bodyBytes()` the verifier just hashed. If a gateway alters the body (e.g., decompresses it), the contract must define which bytes are signed **at the verification point**, never silently parsing JSON and re-serializing differently.

## 9. HMAC Verifier: Parser, Canonicalizer, and HMAC Compare

### 9.1. Result and Error Types

```java
package com.example.hmac;

import java.util.Set;

final class HmacRejected extends RuntimeException {}
final class AuthDependencyUnavailable extends RuntimeException {
    AuthDependencyUnavailable(Throwable cause) { super(cause); }
}

record VerifiedIdentity(
    String clientId,
    Set<String> authorities
) {}
```

Only the trusted verifier may instantiate `VerifiedIdentity` after **all checks pass**. In larger projects, restrict constructors/factories and never build verification results from client payloads. Two exceptions let the demo filter map authentication rejections to `401` and infrastructure failures to `503`, while public responses never leak key existence, secret state, or expected MACs.

### 9.2. Reading Exactly One Header Value

```java
package com.example.hmac;

import java.util.Collections;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;

final class StrictHmacHeaders {
    private StrictHmacHeaders() {}

    static String one(
            HttpServletRequest request,
            String name, int maxChars) {

        List<String> values =
            Collections.list(request.getHeaders(name));

        if (values.size() != 1) {
            throw new HmacRejected();
        }

        String value = values.get(0);
        if (value == null || value.isBlank()
                || value.length() > maxChars
                || !value.equals(value.trim())
                || value.indexOf(',') >= 0
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new HmacRejected();
        }

        return value;
    }
}
```

This method rejects duplicates **that remain observable through the Servlet API** as well as certain comma-coalesced values. It is not a full HTTP parser/smuggling defense: gateway and container must block framing ambiguity (such as conflicting `Content-Length`/`Transfer-Encoding`), bound headers/URLs, and share identical request-target semantics. The Java Servlet API may normalize inputs before this code runs; run integration tests through the real stack.

### 9.3. Complete Lab Verifier

```java
package com.example.hmac;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.stereotype.Service;

@Service
final class HmacRequestVerifier {

    private static final String AUTHORITY = "api.example.test";
    private static final Duration MAX_PAST =
        Duration.ofSeconds(300);
    private static final Duration MAX_FUTURE =
        Duration.ofSeconds(30);

    // 300 + 30 + 10s skew bound + 20s margin.
    private static final Duration NONCE_TTL =
        Duration.ofSeconds(360);

    private static final Pattern CLIENT_ID =
        Pattern.compile("[a-z0-9-]{1,64}");
    private static final Pattern KEY_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");
    private static final Pattern UTC_SECONDS =
        Pattern.compile(
            "\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z");
    private static final Pattern UUID_V4 =
        Pattern.compile(
            "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-" +
            "[89ab][0-9a-f]{3}-[0-9a-f]{12}");

    private final CredentialRepository credentials;
    private final NonceStore nonceStore;
    private final Clock clock;

    HmacRequestVerifier(
            CredentialRepository credentials,
            NonceStore nonceStore,
            Clock clock) {
        this.credentials = credentials;
        this.nonceStore = nonceStore;
        this.clock = clock;
    }

    VerifiedIdentity verify(CachedBodyRequest request) {
        String version = StrictHmacHeaders.one(
            request, "X-Hmac-Version", 16);
        String clientId = StrictHmacHeaders.one(
            request, "X-Client-Id", 64);
        String keyId = StrictHmacHeaders.one(
            request, "X-Key-Id", 64);
        String timestamp = StrictHmacHeaders.one(
            request, "X-Timestamp", 30);
        String nonce = StrictHmacHeaders.one(
            request, "X-Nonce", 36);
        String signature = StrictHmacHeaders.one(
            request, "X-Signature", 44);
        String host = StrictHmacHeaders.one(
            request, "Host", 255);
        String contentType = StrictHmacHeaders.one(
            request, "Content-Type", 100);

        if (!"HMAC-V1".equals(version)
                || !CLIENT_ID.matcher(clientId).matches()
                || !KEY_ID.matcher(keyId).matches()
                || !UUID_V4.matcher(nonce).matches()
                || !AUTHORITY.equals(host)
                || !"application/json".equals(contentType)) {
            throw new HmacRejected();
        }

        String path = request.getRequestURI();
        String query = request.getQueryString();
        if (!"/api/partner/orders".equals(path)
                || (query != null && query.length() > 512)) {
            throw new HmacRejected();
        }

        String rawTarget =
            path + (query == null ? "" : "?" + query);

        String method = request.getMethod();
        if (!"POST".equals(method)) {
            throw new HmacRejected();
        }

        Instant signedAt = parseTimestamp(timestamp);
        Instant now = clock.instant();

        Credential credential = credentials
            .findScoped(clientId, keyId)
            .orElseThrow(HmacRejected::new);

        if (!credential.canVerifyAt(now)) {
            throw new HmacRejected();
        }

        byte[] receivedTag = parseTag(signature);

        try {
            String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(request.bodyBytes()));

            String canonical = String.join("\n",
                "HMAC-V1",
                method,
                rawTarget,
                "authority:" + AUTHORITY,
                "content-type:" + contentType,
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                "body-sha256:" + bodyHash);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                credential.secretBytes(), "HmacSHA256"));

            byte[] expected = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

            if (!MessageDigest.isEqual(expected, receivedTag)) {
                throw new HmacRejected();
            }
        } catch (GeneralSecurityException ex) {
            throw new AuthDependencyUnavailable(ex);
        }

        if (signedAt.isBefore(now.minus(MAX_PAST))
                || signedAt.isAfter(now.plus(MAX_FUTURE))) {
            throw new HmacRejected();
        }

        // Reserve nonce only after MAC/key/freshness pass.
        boolean isNew = nonceStore.reserve(
            credential.clientId(),
            credential.keyId(),
            nonce,
            NONCE_TTL);

        if (!isNew) {
            throw new HmacRejected();
        }

        return new VerifiedIdentity(
            credential.clientId(),
            credential.authorities());
    }

    private static Instant parseTimestamp(String wire) {
        if (!UTC_SECONDS.matcher(wire).matches()) {
            throw new HmacRejected();
        }
        try {
            Instant parsed = Instant.parse(wire);
            // Reject non-canonical / non-whole-second UTC forms.
            if (!parsed.toString().equals(wire)) {
                throw new HmacRejected();
            }
            return parsed;
        } catch (DateTimeParseException ex) {
            throw new HmacRejected();
        }
    }

    private static byte[] parseTag(String wire) {
        if (wire.length() != 44) {
            throw new HmacRejected();
        }
        try {
            byte[] decoded = Base64.getDecoder().decode(wire);
            if (decoded.length != 32
                    || !Base64.getEncoder().encodeToString(
                        decoded).equals(wire)) {
                throw new HmacRejected();
            }
            return decoded;
        } catch (IllegalArgumentException ex) {
            throw new HmacRejected();
        }
    }
}
```

**This is the heart of the project.** Every check is mandatory; failure at any later step must never create a temporary principal. `MessageDigest.isEqual` compares MAC byte arrays without short-circuiting on the first differing byte; it does not by itself make the entire endpoint constant-time. Never log the expected tag, canonical bytes, secret, body, or raw nonce.

### 9.4. Items to Review Before Production

- The demo hard-codes `AUTHORITY` and `path` to focus the lesson. In multi-route systems, use a reviewed **route policy table**, canonicalize targets accurately, and enforce per-route permissions; never widen to an arbitrary `startsWith("/api")`.
- `getRequestURI()` and `getQueryString()` reflect the **Servlet container's** view; across proxies or HTTP/2, raw bytes and normalization may differ. Test against the real public gateway; never trust client-sent `X-Original-URI`.
- A real key lookup/policy store requires error semantics, cache staleness bounds, and revocation/rotation support. The demo repository does not solve secret-store HA.
- Input validation and credential lookup before HMAC can create DoS or timing differences; apply rate limits, bounded parsers, generic responses, and key-enumeration mitigations. The parse–MAC–freshness order may be adjusted to reject clearly invalid requests before crypto operations, provided no erroneous principal or nonce reservation occurs.
- `Credential.canVerifyAt` must be reviewed for key overlap intervals, pending/revoked statuses, and **never** using `VERIFY_ONLY` keys to sign new requests.
- Never share a Java `Mac` instance across threads; the example instantiates one per request.
- `NonceStore.reserve` is an infrastructure-dependent step; timeouts or indeterminate outcomes **must not** be treated as a fresh nonce.
- Authentication success carries only authorities fetched from the credential; clients must never self-assign `ROLE_ADMIN` via headers, query parameters, or body.

## 10. Redis Replay Guard: Atomicity and Fail-Closed

### 10.1. Interface and Implementation

```java
package com.example.hmac;

import java.time.Duration;

interface NonceStore {
    boolean reserve(
        String clientId,
        String keyId,
        String nonce,
        Duration ttl);
}
```

```java
package com.example.hmac;

import java.time.Duration;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
final class RedisNonceStore implements NonceStore {

    private final StringRedisTemplate redis;

    RedisNonceStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public boolean reserve(
            String clientId,
            String keyId,
            String nonce,
            Duration ttl) {

        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException(
                "Nonce TTL must be positive");
        }

        String key = "hmac:replay:v1:" +
            clientId + ":" + keyId + ":" + nonce;

        try {
            Boolean inserted = redis.opsForValue()
                .setIfAbsent(key, "1", ttl);

            // null/unknown outcome must never be treated as success.
            if (inserted == null) {
                throw new AuthDependencyUnavailable(
                    new IllegalStateException(
                        "Redis nonce outcome unknown"));
            }
            return inserted;
        } catch (DataAccessException ex) {
            throw new AuthDependencyUnavailable(ex);
        }
    }
}
```

`setIfAbsent(key,value,ttl)` executes a Redis operation equivalent to a single **`SET key value NX PX ttl`** command. Unlike the hazardous `EXISTS` followed by `SET` pattern—where two verifiers can both read "not present" and both accept—Redis returning `false` means the nonce already exists → `401`; Redis timeout/null/error → **503 fail closed**, blocking handler execution.

### 10.2. Why Does the Demo Set a 360-Second TTL?

Demo freshness window:

```text
serverNow - 300s <= signedTimestamp <= serverNow + 30s
```

An initial request carrying a timestamp 30 seconds in the future remains acceptable for up to **330 seconds** on the same clock. To protect across multiple verifiers, account for **relative skew between nodes**, processing latency, and store delays:

```text
minimumTTL >= 300 + 30 + boundedRelativeClockSkew + safetyMargin
           = 300 + 30 + 10 + 20
           = 360 seconds (illustrative assumption)
```

If the topology does not guarantee relative offset stays within 10 seconds, this derivation **no longer holds**. Monitor clock sources/uncertainty, drain drifted nodes from protected traffic, or raise the bound **via security review** while increasing TTL/capacity accordingly. Never widen the window indefinitely just to eliminate `401`s.

### 10.3. Critical Redis Limitations

- **Eviction:** keys evicted early despite a long TTL create replay gaps. Check `maxmemory-policy`, capacity, and out-of-memory behavior; prefer failing closed when reservation is impossible.
- **Failover/replication:** Redis replication may be asynchronous. After failover, an acknowledged nonce write can be lost unless durability/topology guarantees prevent it; evaluate RPO against security requirements rather than just checking Redis `PING`.
- **Snapshot restore:** restoring an older snapshot can **forget previously used nonces**; never treat a replay store as an ordinary cache.
- **Multi-region:** an inconsistent store across regions can allow the same nonce across clusters. Define where verification is authoritative and its consistency model.
- **Indeterminate atomic reserve outcome:** if a Redis request times out after writing but before returning a response, the server must never assume "insert failed, allow"; fail closed.
- **TTL and key scope:** when changing namespaces during key/suite transitions, preserve protection for still-valid nonces and test cross-key/rolling migrations.
- **Idempotency:** nonces do not prevent two requests with **different** nonces from creating duplicate orders; use a dedicated business idempotency key or transaction rule.

## 11. Spring Security Filter: Creating Identity After the Verifier

### 11.1. Filter Handles 401/413/503 Without Swallowing Controller Errors

```java
package com.example.hmac;

import java.io.IOException;
import java.util.List;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final HmacRequestVerifier verifier;

    HmacAuthenticationFilter(HmacRequestVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        CachedBodyRequest wrapped;
        VerifiedIdentity verified;

        try {
            wrapped = CachedBodyRequest.read(
                request, MAX_BODY_BYTES);
            verified = verifier.verify(wrapped);
        } catch (BodyTooLarge ex) {
            response.sendError(413);
            return;
        } catch (HmacRejected ex) {
            response.sendError(401);
            return;
        } catch (AuthDependencyUnavailable ex) {
            response.sendError(503);
            return;
        }

        List<GrantedAuthority> granted =
            verified.authorities().stream()
                .map(SimpleGrantedAuthority::new)
                .map(a -> (GrantedAuthority) a)
                .toList();

        var authentication =
            UsernamePasswordAuthenticationToken
                .authenticated(
                    verified.clientId(),
                    null,
                    granted);

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            // Crucial: pass the wrapped request so handlers
            // read the exact signed body bytes.
            chain.doFilter(wrapped, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Why keep `chain.doFilter` outside the catch block?** A business/controller exception must never be misclassified as `SIGNATURE_INVALID` or swallowed by the filter to trigger an auth retry. Application exception handlers handle business errors separately.

**Why not annotate the filter with `@Component`?** In Spring Boot, a `Filter` bean may be auto-registered with the Servlet container. If also added via `addFilterBefore` in Spring Security, the filter risks executing **twice**, causing the second pass to fail with `NONCE_REPLAY`. The demo instantiates the filter directly when constructing `SecurityFilterChain` and **does not register an auto-wired `Filter` bean**. In projects with different DI lifecycles, use `FilterRegistrationBean#setEnabled(false)` or equivalent configuration, and verify via integration tests that verification runs only once.

**Servlet async/error dispatch:** the synchronous MVC pattern does not support async body reads/writes; `OncePerRequestFilter` also has specific behavior for ERROR/ASYNC dispatches. Inspect dispatch types, security context propagation, and filter idempotency when async/error routing is enabled; never reuse the same code for WebFlux.

### 11.2. Never Accept an Authenticated Principal from Another Mechanism

Within a chain requiring HMAC, enabling Basic/Form/session authentication can allow a principal with `isAuthenticated=true` to bypass request signing. The demo uses a stateless HMAC filter in its own chain; never rely on `@WithMockUser` in integration tests to prove HMAC verification works.

If the system must support JWT or mTLS on other routes, configure **SecurityFilterChains with non-overlapping scopes** or policies checking the specific authentication assurance rather than only checking the authenticated flag.

## 12. SecurityFilterChain: Protected Routes and Fallback Deny

```java
package com.example.hmac;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Configuration
class HmacSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain partnerHmacChain(
            HttpSecurity http,
            HmacRequestVerifier verifier) throws Exception {

        http
            .securityMatcher("/api/partner/**")
            // Appropriate only for stateless APIs not relying on cookies.
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/api/partner/orders")
                    .hasAuthority("orders:write")
                .anyRequest().denyAll())
            .addFilterBefore(
                new HmacAuthenticationFilter(verifier),
                AuthorizationFilter.class);

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {

        http
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/health/live")
                    .permitAll()
                .anyRequest().denyAll());

        return http.build();
    }
}
```

**Boundaries to verify with tests:**

- Only the first chain matching `/api/partner/**` executes the HMAC filter; the fallback chain denies all other routes except the published health check.
- `.hasAuthority("orders:write")` is **authorization** after authentication; it does not replace MAC verification. A user with a valid HMAC holding only `orders:read` must receive `403`.
- `permitAll` does not skip custom filters within the same chain; the demo places the health route in the **fallback chain**.
- `addFilterBefore(..., AuthorizationFilter.class)` specifies relative ordering. Never assume `ExceptionTranslationFilter` will catch every exception thrown by a custom filter. The demo handles `401`/`413`/`503` directly before `chain.doFilter`; downstream handlers process downstream exceptions.
- Disabling CSRF is appropriate only for stateless APIs that do not rely on browser cookies/sessions for authentication; if cookie-based credentials exist, the CSRF threat model differs.
- Context paths, MVC servlet paths, or proxy rewrites can change the path seen by `securityMatcher`; always test across the real topology rather than assuming source patterns suffice.
- New routes must be added intentionally; never change `anyRequest().denyAll()` to `permitAll()` for convenience.

### 12.1. Illustrative Controller Not Using Headers for Identity

```java
package com.example.hmac;

import java.util.concurrent.atomic.AtomicLong;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record CreateOrder(String sku, int quantity) {}
record CreatedOrder(String orderId, String clientId) {}

@Service
final class OrderService {
    private final AtomicLong counter = new AtomicLong();

    String create(String sku, int quantity, String clientId) {
        long id = counter.incrementAndGet();
        return "order-" + id;
    }

    long totalCreated() {
        return counter.get();
    }
}

@RestController
@RequestMapping("/api/partner")
final class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/orders")
    ResponseEntity<CreatedOrder> create(
            @RequestBody CreateOrder request,
            Authentication authentication) {

        if (request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid order");
        }

        String id = orders.create(
            request.sku(), request.quantity(),
            authentication.getName());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new CreatedOrder(
                id, authentication.getName()));
    }
}
```

`OrderService` merely counts creations to highlight **side effects** and assertions, not act as a real repository. The controller obtains `clientId` from `Authentication` established by the verifier, **never** from `X-Client-Id` or the JSON body. Production business logic requires transactions/idempotency, validated order inputs, tenant/resource authorization, and auditing.

A fresh `nonce` is not an idempotency key: two identical POSTs with different nonces can still create two orders; require a signed `Idempotency-Key` and persist transaction outcomes if the API permits retries.

## 13. Independent Client Signer for Fixtures

To test the verifier, you need a test signer that **does not call `HmacRequestVerifier` code**. This is an interoperability verification and valid-request generation tool, not part of the production server.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class LabSigner {
    static String sign(
            byte[] secret,
            String target,
            byte[] body,
            String timestamp,
            String nonce) throws Exception {

        String digest = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body));

        String canonical = String.join("\n",
            "HMAC-V1",
            "POST",
            target,
            "authority:api.example.test",
            "content-type:application/json",
            "x-client-id:partner-a",
            "x-key-id:key-a-01",
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "body-sha256:" + digest);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            secret, "HmacSHA256"));

        return Base64.getEncoder().encodeToString(
            mac.doFinal(canonical.getBytes(
                StandardCharsets.UTF_8)));
    }

    static String freshTimestamp() {
        return Instant.now()
            .truncatedTo(ChronoUnit.SECONDS).toString();
    }

    static String freshNonce() {
        return UUID.randomUUID().toString();
    }
}
```

**Independence:** `LabSigner` builds the canonical string and MAC independently without calling the server implementation. For a **strong golden vector**, expected canonical bytes and tag should still be **cross-checked against an additional independent source** (e.g., another crypto library script / reviewed known-answer vector) and pinned. Two Java implementations copying the same spec bug could both pass.

### 13.1. Sending Local Requests with curl

In the lab, start test Redis, Spring Boot on `localhost:8080`, and pass the contract Host header. Suppose the actual body sent is:

```text
{"sku":"P100","quantity":2}
```

Using `LabSigner.sign(...)`, compute a fresh timestamp/nonce and Base64 tag for the **exact body bytes**. Then run in a properly quoted shell:

```bash
curl -i 'http://localhost:8080/api/partner/orders?source=partner' \
  -X POST \
  -H 'Host: api.example.test' \
  -H 'Content-Type: application/json' \
  -H 'X-Hmac-Version: HMAC-V1' \
  -H 'X-Client-Id: partner-a' \
  -H 'X-Key-Id: key-a-01' \
  -H 'X-Timestamp: <FRESH_UTC_SECONDS>' \
  -H 'X-Nonce: <FRESH_UUID_V4>' \
  -H 'X-Signature: <BASE64_TAG_FROM_LABSIGNER>' \
  --data-binary '{"sku":"P100","quantity":2}'
```

**This command is a template**—it returns 401 before placeholders are replaced, and plaintext HTTP is **only for loopback testing**. Public routes must use HTTPS with certificate/hostname validation; never pass `-k` to skip TLS verification. Sending a body with a trailing newline, changing query ordering, or adding a charset to `Content-Type` will cause a mismatch against the signed bytes.

On PowerShell, shell quoting and `curl` behave differently from bash; use an appropriate HTTP client/IDE tool or MockMvc tests to guarantee exact bytes rather than copying bash commands and assuming identical wire bytes.

## 14. Unit Test 1: HMAC Primitive and Canonical Bytes

### 14.1. Known-Answer HMAC-SHA256

A known-answer vector for `HmacSHA256`: 20-byte key `0x0b`, message `Hi There` (ASCII) has hex tag:

```text
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

Two lines are for display only; concatenate into **64 hex characters**. Independent primitive test:

```java
@Test
void hmacSha256PrimitiveMatchesKnownAnswer()
        throws Exception {

    byte[] key = new byte[20];
    java.util.Arrays.fill(key, (byte) 0x0b);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(key, "HmacSHA256"));

    byte[] actual = mac.doFinal(
        "Hi There".getBytes(StandardCharsets.US_ASCII));

    assertEquals(
        "b0344c61d8db38535ca8afceaf0bf12b" +
        "881dc200c9833da726e9376c2e32cff7",
        HexFormat.of().formatHex(actual));
}
```

Passing the primitive test **does not prove** canonical URI/body logic is correct. Golden vector tests for the full canonical request are still required.

### 14.2. Canonical Regression Fixtures

Create a reviewed test fixture containing:

```yaml
scenarioId: post-order-001
contract: HMAC-V1
method: POST
rawTarget: /api/partner/orders?source=partner
authority: api.example.test
contentType: application/json
clientId: partner-a
keyId: key-a-01
timestamp: "2026-11-28T03:00:00Z"
nonce: "8f247364-7d4b-479e-8c36-b640f1ad39a0"
bodyUtf8: '{"sku":"P100","quantity":2}'
testSecretEncoding: base64
expectedCanonicalHex: "<REVIEWED_CANONICAL_HEX>"
expectedHmacBase64: "<REVIEWED_HMAC_BASE64>"
```

This is only a **data template**, not a pre-computed fixture. **Never** leave placeholders in CI and claim contract tests pass. Populate independently cross-checked expected values, then freeze them as a reviewed immutable snapshot. Tests must compare canonical bytes, body digest, and MAC against expected values, not merely check Base64 length or HTTP 201.

### 14.3. Byte-Level Mutation Tests

| Mutation | Expected |
| --- | --- |
| Keep signature of body A, send body B | 401, service not called. |
| Keep signature, alter raw URI/query | 401 assuming request still reaches verifier, not just router 404. |
| Keep signature, alter signed timestamp/nonce | 401 due to MAC mismatch; test freshness/replay separately. |
| Change `application/json` to `application/json;charset=UTF-8` | Demo rejects per grammar/contract. |
| Missing/duplicate signature header or truncated Base64 tag | Rejected, no principal created. |
| Empty body vs. JSON `{}` | Different digest, different signature. |
| Altered query order or percent encoding | Different MAC under V1 raw-target contract. |

## 15. Unit Test 2: Timestamp, Key State, and Nonce

### 15.1. Time Window

With `Clock.fixed(2026-11-28T03:00:00Z)`, `MAX_PAST=300s`, and `MAX_FUTURE=30s`:

| Validly signed timestamp | Expectation |
| --- | --- |
| `2026-11-28T02:55:00Z` | Pass at lower bound. |
| `2026-11-28T02:54:59Z` | Reject expired. |
| `2026-11-28T03:00:00Z` | Pass. |
| `2026-11-28T03:00:30Z` | Pass at upper bound. |
| `2026-11-28T03:00:31Z` | Reject future. |
| `2026-11-28T10:00:00+07:00` | Reject wire format despite identical instant. |
| `2026-11-28T03:00:00.000Z` | Reject because demo accepts only whole UTC seconds. |

**Expired/future tests must carry a valid MAC computed over that timestamp.** Merely mutating the timestamp header post-signing causes rejection by MAC mismatch and fails to prove the freshness check runs.

### 15.2. Key State

Test at minimum:

- `ACTIVE` + valid MAC + fresh nonce → pass.
- `VERIFY_ONLY` within validity window + valid MAC → server may accept under transition policy.
- `REVOKED` + **valid MAC computed with old secret** → 401, zero side effects.
- `EXPIRED` or outside `notBefore/notAfter` → 401.
- Tenant B key with request claiming tenant A → never create principal A.
- Secret store unavailable → never fall back to a default key; fail closed.

`VERIFY_ONLY` does not prove the client stopped signing new requests with the old secret. Server acceptance during overlap is a policy decision requiring a concrete sunset and post-cutoff invalidation/revocation.

### 15.3. Sequential Replay

A fake `NonceStore` for unit tests can use `ConcurrentHashMap.newKeySet()` to simulate atomic insertion within one process. **Never** use this fake as a multi-node production solution.

```java
final class FakeNonceStore implements NonceStore {
    private final java.util.Set<String> seen =
        java.util.concurrent.ConcurrentHashMap.newKeySet();

    @Override
    public boolean reserve(
            String clientId, String keyId,
            String nonce, java.time.Duration ttl) {
        return seen.add(clientId + ":" + keyId + ":" + nonce);
    }
}
```

Fixture:

1. Sign a valid request with nonce N.
2. Attempt 1: verifies and reserves N.
3. Attempt 2: resend the **exact same request** within the freshness window → `HmacRejected` due to duplicate nonce.
4. Use a fresh nonce M, valid timestamp, and recomputed MAC → verifier passes.
5. Stub `NonceStore` to throw `AuthDependencyUnavailable` → no `VerifiedIdentity` returned and handler does not run.

Run separate real-Redis tests to verify `SET NX TTL`, eviction, failover, and cross-node consistency. The fake store does not model TTL or replica behavior.

## 16. Integration Test: MockMvc with Real SecurityFilterChain

### 16.1. Test Configuration Harness

Use Spring Boot Test to load the full `SecurityFilterChain` and a test Redis instance. Configure a dedicated test secret, **never a production credential**. For example, Base64 of the 32 bytes 0..31 is:

```text
AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=
```

A test skeleton:

```java
@SpringBootTest(properties = {
    "demo.hmac.secret-base64=" +
    "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=",
    "spring.data.redis.host=localhost",
    "spring.data.redis.port=6379"
})
@AutoConfigureMockMvc
class HmacMvcSecurityIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired OrderService orders;

    @Test
    void unsignedOrderCannotCreateSideEffect()
            throws Exception {

        long before = orders.totalCreated();

        mvc.perform(post(
                "/api/partner/orders?source=partner")
                .header("Host", "api.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"sku\":\"P100\",\"quantity\":2}"))
            .andExpect(status().isUnauthorized());

        assertEquals(before, orders.totalCreated());
    }
}
```

This is a **test skeleton** requiring JUnit/MockMvc imports and a running test Redis instance to verify signed success/replay. The test above verifies "no signature → 401, no side effect", but you must add instrumentation/probes proving the HMAC filter **actually ran**, avoiding false-green passes from another chain returning 401.

### 16.2. Positive Signed Request

Add a test following these steps:

1. Using independent `LabSigner` and the same test secret, sign the **exact body bytes** and raw target `/api/partner/orders?source=partner`.
2. Generate a fresh in-window timestamp and UUID v4, avoiding nonces left over from other tests.
3. Send via MockMvc with `Host`, `Content-Type`, `X-Hmac-Version`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and `.content(bodyBytes)`.
4. Assert HTTP `201`, response `clientId=partner-a`, and `OrderService.totalCreated()` increments by **exact one**.
5. Resend the **exact same request** → HTTP `401`, `totalCreated` unchanged.
6. Create a new request with a different nonce → `201` if no idempotency constraint blocks it.

Illustrative MockMvc call pattern:

```java
byte[] body = "{\"sku\":\"P100\",\"quantity\":2}"
    .getBytes(StandardCharsets.UTF_8);
String timestamp = LabSigner.freshTimestamp();
String nonce = LabSigner.freshNonce();

String signature = LabSigner.sign(
    testSecret,
    "/api/partner/orders?source=partner",
    body, timestamp, nonce);

mvc.perform(post("/api/partner/orders?source=partner")
        .header("Host", "api.example.test")
        .header("X-Hmac-Version", "HMAC-V1")
        .header("X-Client-Id", "partner-a")
        .header("X-Key-Id", "key-a-01")
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .contentType(MediaType.APPLICATION_JSON)
        .content(body))
    .andExpect(status().isCreated());
```

`testSecret` is a fixture variable decoded from the Base64 test credential; this is a **test body snippet** placed inside a class with `mvc` and imports. For deterministic time boundary tests, replace the `Clock` bean in the test environment with `Clock.fixed` via a `@Primary` `@TestConfiguration`, signing with matching fixed timestamps. Never alter the CI machine's system clock.

### 16.3. Negative Integration Matrix

| ID | Request | Expectation and Observations |
| --- | --- | --- |
| `I01` | Missing `X-Signature` | 401; zero service/DB side effects. |
| `I02` | Malformed/truncated Base64 signature | 401; no crash or fallback. |
| `I03` | Signed body A, sent body B | 401; handler neither reads nor saves B. |
| `I04` | Signed query altered post-signing | 401 due to MAC mismatch; test route still reaches verifier. |
| `I05` | Valid MAC over expired past timestamp | 401 due to freshness, not mislabeled invalid signature. |
| `I06` | Valid MAC over out-of-window future timestamp | 401, nonce not stored. |
| `I07` | Already-reserved nonce | 401; side effect count unchanged. |
| `I08` | Revoked/expired key, valid MAC | 401 due to key policy. |
| `I09` | Client ID A, key B | 401; no cross-tenant identity. |
| `I10` | Duplicate `X-Timestamp`/signature | 401, no parser ambiguity. |
| `I11` | Unsupported `X-Hmac-Version`/algorithm | 401; no auto-fallback. |
| `I12` | Body larger than 64 KiB | 413; no OOM. |
| `I13` | Redis unavailable/timeout | 503; no authenticated principal or side effects. |
| `I14` | Valid HMAC with only `orders:read` | 403; separates authentication from authorization. |
| `I15` | Public `GET /health/live` | Per published public policy, bypasses HMAC route. |
| `I16` | Route alias/other HTTP method or Bearer/Basic auth | Never bypasses HMAC requirement on protected routes. |
| `I17` | Gateway forged identity/forwarded headers | Never creates principal from self-declared client headers. |
| `I18` | Same nonce across two concurrent nodes | **At most one** request passes the replay guard. |
| `I19` | Redis key evicted or old snapshot restored | Test detects lost anti-replay guarantee; never fails open. |
| `I20` | Valid HMAC, invalid JSON body | Authentication may pass, validation returns 400; do not lump into MAC failure. |

**Never assert only HTTP status.** A request might return 401 after a handler already created an order and hit an exception; verify service/DB/side-effect counts. `404`/`405` can occur before the verifier, proving nothing about signature integrity.

## 17. Testing Redis Atomicity, TTL, and Race Conditions

### 17.1. Concurrency Case

With two verifier nodes A and B receiving the same request signed with nonce N and an in-window timestamp:

```mermaid
sequenceDiagram
    participant A as Verifier A
    participant R as Shared Redis
    participant B as Verifier B
    A->>R: SET nonce-N 1 NX PX ttl
    B->>R: SET nonce-N 1 NX PX ttl
    R-->>A: true or false
    R-->>B: remaining result
    Note over A,B: At most one caller is accepted
```

Semantically, **only one** of the two commands can insert successfully when Redis guarantees atomicity. Measure end-to-end order creations and reason codes. If two independent Redis caches are used, both could return `true`, and the test must catch that vulnerability.

### 17.2. TTL Boundary

An important regression test:

- Past window 300s, future 30s, TTL 360s.
- Sign with timestamp at `now + 30s`, reserve immediately.
- Repeat the request while the timestamp is still valid yet close to TTL expiration.
- It **must be rejected as a replay**.
- Once the timestamp exits the window, even if the nonce key has expired, the freshness checker must still reject the request.

**Testing caution:** Injecting Java `Clock.fixed` does not advance real Redis time. Unit tests use a fake store with fake time; Redis TTL integration tests must coordinate real elapsed time or use a time-controllable test store. Never write a test advancing `Clock.offset(+360s)` and claim Redis TTL expired.

### 17.3. Never Treat Snapshot Restores as Harmless Rollbacks

Restoring a Redis snapshot can erase accepted nonces whose timestamps are still valid. Whenever replay state becomes untrustworthy, protected operations need containment/fail-closed behavior or a **designed and proven** recovery plan—never just checking Redis `PING`. Verify failover semantics when using asynchronous replication.

## 18. Testing Proxy/Gateway and TLS Termination

MockMvc tests only the application/Servlet stack, **not** the full reality of HTTP parsers, TLS gateways, and public target paths.

### 18.1. Demo Assumptions

- `Host=api.example.test` reaches the verifier intact per contract.
- The gateway does not strip/normalize `/api/partner/orders` and raw query before backend verification, or verification happens **at the gateway prior to rewrite**.
- `Content-Type` and raw body bytes are not rewritten or decompressed outside the contract.
- The gateway strips/overwrites trusted forwarding/identity headers supplied by clients.
- The backend has no public ingress bypassing the gateway, or still enforces mandatory HMAC verification.
- TLS certificates and hostnames are validated; mTLS protects edge-to-backend links if the trust boundary requires it.

### 18.2. Gateway Test Matrix

| Gateway Transformation | Risk | Result to Prove |
| --- | --- | --- |
| Strip path prefix | Signed public URI differs from backend URI. | Verify at right boundary; never drop path from MAC. |
| Query reorder/percent-decode | Client/server canonical bytes diverge. | Positive golden vectors and negative mutations honor contract. |
| Host/authority forwarding | Server sees internal host. | Trusted authority is preserved/validated. |
| Duplicate signed headers | Gateway/backend pick different values. | Reject ambiguity on the real wire path. |
| Body encoding rewrite | MAC computed over bytes different from handler's. | Signature protects the effective body. |
| HTTP/2 ↔ HTTP/1.1 | `:authority`/`Host` and framing differ. | No request smuggling or parser disagreement. |
| Upstream retry | Same nonce may be re-sent. | Replay guard and business idempotency work properly. |
| Forged `X-Authenticated-Client` | Backend trusts caller-supplied header. | Never bypasses filter or trust-boundary assertions. |
| Direct-to-backend request | Bypasses gateway policy. | Never reaches protected handler unverified. |
| Invalid TLS/mTLS cert | Untrusted peer/gateway. | Fail closed; never disable certificate verification. |

**Never "fix" mismatches by dropping URI, Host, or body from signed fields.** If a proxy must rewrite, choose an authoritative verification point/canonical target architecture and update the contract and verification tests.

## 19. Key Rotation and Contract Versioning in the Project

Even though the lab uses one credential, the project should show the extension path:

1. Provision a new `key-a-02` with a CSPRNG secret, proper client scope, and `ACTIVE` status.
2. Roll out support for the **new key** to all authorized verifiers/gateways.
3. During a finite overlap, old `VERIFY_ONLY` keys remain accepted by the server per policy.
4. Switch the client signer to the new key and monitor usage via enum/route metadata (never attach secrets or raw key IDs as unbounded metric labels).
5. After cutoff/revocation, the old key becomes `REVOKED`; valid MACs computed with the old secret must still be rejected.
6. Test cache invalidation, cross-tenant scope, Redis nonce namespacing, and safe rollback.

**Key rotation does not require changing `HMAC-V1`.** Changing from HMAC-SHA256 to SHA512 or altering canonical rules is a **signature contract/suite migration**, requiring explicit versioning, per-credential allowlists, golden vectors, and downgrade protection.

Never automatically try every old/new key on a request. The verifier selects a single credential from the signed client+key ID, checks state, and verifies **exact one key**. If a key may be compromised, revoke/rotate; widening the timestamp window does not mitigate key exposure.

## 20. Observability: Appropriate Metrics and Auditing

The verifier might be completely bypassed; in that case, metrics inside the filter could drop while business successes rise. Therefore, collect telemetry across ingress, verifier, authorization, and business operations.

| Source | Signal | Notes |
| --- | --- | --- |
| Gateway | Protected route requests, errors/statuses, upstream | Do not assume every 401 is a signature error. |
| Verifier | `accepted/rejected/error` by reason enum | Missing headers may fail before MAC comparison. |
| MAC compare | `match/mismatch` | Count only requests that actually compare MACs. |
| Freshness | expired/future/malformed timestamps | Never put raw timestamps into labels. |
| Replay store | `new/duplicate/error`, RTT, evictions | Never log nonces or full Redis keys. |
| Credential | key state rejections, lookup/cache health | Never expose secret/key existence in responses. |
| Authorization | allowed/denied | 403 differs from 401. |
| Business audit | Order created, verified client identity | Correlate with trusted auth decision/request ID. |
| Deployment | Spring/gateway version, policy generation | Detect drift across nodes. |

Example metric schema (illustrative names):

```text
hmac_authentication_requests_total{route="orders_create",outcome="accepted"} 100
hmac_authentication_requests_total{route="orders_create",outcome="rejected",reason="signature_invalid"} 7
hmac_authentication_requests_total{route="orders_create",outcome="error",reason="replay_store_unavailable"} 2
```

Example PromQL:

```promql
sum by (route, outcome, reason) (
  rate(hmac_authentication_requests_total[5m])
)
```

```promql
sum by (route) (
  increase(hmac_replay_store_errors_total[5m])
)
```

Metric names depend on actual Micrometer/Prometheus configuration. Never use raw `clientId`, `keyId`, `signature`, `nonce`, or URI query as labels due to data leakage and cardinality explosion.

### 20.1. Minimum Audit Event

```json
{
  "event": "hmac.authentication",
  "request_id": "lab-a05c2",
  "route_id": "orders_create",
  "contract_version": "HMAC-V1",
  "verification_point": "backend",
  "decision": "REJECTED",
  "reason": "SIGNATURE_INVALID"
}
```

`request_id` is generated and sanitized by trusted ingress or the application; `reason` is an internal enum. Never log shared secrets, expected MACs, full signatures, raw bodies, nonces, canonical text, or full headers. If a secret is discovered in logs or CI artifacts, treat it as a credential compromise and revoke/rotate immediately rather than merely deleting a log line.

## 21. Common Lab Failures and Diagnosis

| Symptom | Possible Cause | Proper Check |
| --- | --- | --- |
| All requests 401 | Wrong secret encoding, Host/URI/body differs from canonical, clock/key error. | Primitive test, golden bytes, fixture signed request test. |
| MockMvc passes, gateway 401 | Rewritten target/Host/Content-Type/body, different HTTP parser. | End-to-end public ingress vectors. |
| First request 201, second 401 same nonce | **Expected replay guard behavior**. | Use a fresh nonce and re-sign for positive tests. |
| Same nonce creates two orders on two nodes | Redis check-then-set / local store / lost state. | Atomicity/concurrency test + Redis topology check. |
| Controller receives empty body | Verifier consumed stream without replay wrapper. | Body wrapper/replay, integration payload assertion. |
| 403 despite valid MAC | Principal lacks `orders:write`. | Check server-side authorities; never disable HMAC. |
| 401 after key rotation | Stale cache, wrong key ID, verify-only/revoked policy. | Credential state and node deployment matrix. |
| 401 due to timestamp | Client clock/queue delay or signed timestamp format. | Valid MAC over old timestamp, `Clock.fixed`, clock health. |
| 503 on Redis timeout | **Expected fail-closed behavior**. | Restore store/HA; never switch to allow-all. |
| Filter executes twice | Bean auto-registration + `addFilterBefore`. | Check filter registration, event count, nonce claim count. |
| High memory/GC | Oversized body buffering or unreleased pooled buffers. | Limits, memory profiling, load tests. |
| Proxy identity header trusted | Broken trust boundary, direct backend bypass. | Header spoofing tests and mTLS/ingress ACLs. |

## 22. Acceptance Criteria and Project Grading

The lab passes when backed by **test evidence**, not merely the existence of Java classes.

| Category | Suggested Weight | Acceptance Criteria |
| --- | ---: | --- |
| Contract and golden vectors | 15% | 10-line canonical bytes, correct digest/tag, and UTF-8/URI rules. |
| HMAC verifier + strict parser | 20% | HMAC-SHA256, canonical Base64, scoped credential, body limit; no bypass. |
| Timestamp + replay | 20% | Window boundaries, atomic nonce/TTL, multi-node, and fail-closed behavior. |
| Spring Security + authorization | 15% | Protected chain, principal after verify, exact 201/401/403, zero side effects on rejection. |
| Security tests | 15% | Positive, negative, revoked, cross-tenant, body tampering, and failure injection. |
| Gateway/interoperability | 10% | Public target/TLS/proxy/trusted headers tested through a real HTTP stack. |
| Runbook and observability | 5% | Safe logs/metrics, key rotation, and proper incident response. |

**Automatic disqualifiers regardless of high score:** accepting requests without MAC, failing open on Redis/key store errors, using `X-Client-Id` directly as the principal, accepting revoked keys, non-atomic nonce reservation, omitting authorization checks, or signing one body while processing another.

### Final Checklist

- [ ] Clear `HMAC-V1` contract covering encoding, timestamp, nonce, and signed fields.
- [ ] Test secret lives in config/env; server fails startup if unconfigured.
- [ ] Scoped client/key lookup; tests for `REVOKED`/`EXPIRED` and cross-tenant isolation.
- [ ] Strict single-value header parsing for signed headers; signature Base64 checked for exact length/canonical form.
- [ ] Raw body read boundedly, SHA-256 hashed on exact bytes, and passed intact to the handler.
- [ ] Canonical request has exact 10 LF-joined lines, no trailing newline, 32-byte HMAC-SHA256 tag.
- [ ] MAC comparison uses a proper constant-time primitive and never logs expected tags.
- [ ] UTC timestamp and freshness window tested at boundaries using injectable `Clock`.
- [ ] Nonce is signed, reserved atomically in a shared store, with TTL covering past/future/skew.
- [ ] Redis unavailable/unknown outcomes fail closed with zero side effects.
- [ ] Filter runs exactly once in the right protected `SecurityFilterChain`.
- [ ] Authentication principal created only after verification; authorities sourced from server.
- [ ] Valid HMAC lacking `orders:write` receives `403`.
- [ ] Tests cover `201`/`401`/`403`/`413`/`503` and assert business side effects.
- [ ] Race test across two verifiers, nonce TTL boundary test, and Redis failover/eviction assessment present.
- [ ] Gateway TLS, public URI/Host, duplicate headers, and direct-backend bypass tested.
- [ ] Independently verified golden vectors; never auto-update expected outputs when tests turn red.
- [ ] Logging never leaks secrets, signatures, nonces, or sensitive body/canonical text.
- [ ] Plan exists for key rotation, revocation, version/suite migration, and rollback without lowering the security floor.

## 23. Extension Exercises

1. **Add a GET route with signed query:** design an `inventory:read` policy and verify read-only credentials cannot POST.
2. **Add `Idempotency-Key`:** sign the header, persist business outcomes per client/key, and verify retries with fresh nonces do not create duplicate orders.
3. **Add key rotation:** two key IDs, bounded `VERIFY_ONLY` overlap, revocation, and cache invalidation tests.
4. **Deploy multiple verifiers:** load balancer + shared Redis, concurrency test using the same nonce.
5. **Change gateway config:** strip path prefix or rewrite Host; select verification point/trusted metadata while preserving HMAC integrity.
6. **Build a WebFlux equivalent:** replace the Servlet wrapper with `ServerWebExchangeDecorator` / bounded `DataBuffer` handling, preserving Reactor Context and fault injection.
7. **Add `HMAC-V2` suite:** change algorithm/tag/version via allowlists, maintain V1/V2 golden vectors, and prevent downgrades.
8. **Add audit correlation:** link every authenticated business operation to a trusted HMAC decision ID without letting clients self-declare identity.
9. **Move credentials to a secret manager:** remove hard-coded lab repository, test revocation SLA, and fail closed when store is unavailable.
10. **Fault injection/soak:** Redis timeouts, gateway retries, client clock skew, partial body/cancellation, and authorized resource-exhaustion tests.

Every extension must preserve core **negative security tests**; new features must never cause the filter to skip HMAC verification.

## 24. Self-Check Questions

1. Why must the canonical contract be frozen before writing `HmacRequestVerifier`?
2. What does HMAC-SHA256 prove, and what falls outside the MAC's protection if left unsigned?
3. Why are `X-Client-Id`/`X-Key-Id` strictly lookup hints before authentication?
4. Is a `REVOKED` key accepted if its MAC is valid? Why?
5. Why can hashing a re-serialized JSON object differ from hashing the actual transmitted body?
6. Does `ContentCachingRequestWrapper` automatically make an already-read `ServletInputStream` re-readable?
7. Why must `bodyBytes()` be bounded and forwarded intact to the controller?
8. How can duplicate headers cause parser disagreements between a gateway and backend?
9. In the V1 demo, how many lines are in the canonical request, is the delimiter LF or CRLF, and is there a trailing LF?
10. How many bytes is a full HMAC-SHA256 tag, and how many characters is its standard padded Base64 encoding?
11. Why must canonical Base64 encoding be checked rather than only decoding into a byte array?
12. Does a proper expired-timestamp test require recomputing the MAC over the expired timestamp?
13. Does `Clock.systemUTC()` guarantee the host is NTP-synchronized?
14. Why must the nonce TTL account for both the future window and relative clock skew?
15. Why do separate Redis `EXISTS` and `SET` calls fail to stop concurrent replay?
16. If Redis `setIfAbsent(key,value,ttl)` returns `null` or throws an exception, what must the verifier do?
17. Why is restoring a nonce store from an old snapshot unsafe to treat as clean?
18. How do a nonce and an `Idempotency-Key` solve two distinct problems?
19. Why shouldn't the same HMAC filter be annotated as a Spring bean and also manually added to `SecurityFilterChain` without disabling auto-registration?
20. When a custom filter returns 401, why must you still test the real route chain and zero side effects?
21. Can a principal from Basic/Session/JWT satisfy the HMAC requirement on a route requiring signed requests?
22. Why does `hasAuthority("orders:write")` not replace `HmacRequestVerifier`?
23. When a client sends a validly signed request with only `orders:read`, what HTTP status is expected?
24. If the body, Host, or URI is rewritten by a gateway, where should HMAC verification occur?
25. If an HTTP request returns 404/405 before reaching the verifier, does that test prove MAC protection?
26. Why shouldn't signer and verifier share a single oracle to generate golden expected values?
27. Why is testing HTTP 503 when the replay store fails required, not just 201/401?
28. In production, what differences between an in-memory demo key repository and a real secret manager must be handled?
29. When HMAC succeeds yet the business operation retries, how do you prevent creating two orders with different nonces?
30. What components must be included in acceptance evidence when putting an HMAC verifier behind a real gateway?

**Key takeaway:** **Writing a server verifier** means building a **closed-loop authentication path**, not just calling `Mac.doFinal()`. Protect the exact bytes of method/URI/headers/body, bind secrets per client/key, verify MACs before creating identities, enforce replay prevention atomically with timestamp/nonce + TTL and fail-closed semantics, and apply Spring Security authorization separately. The project is complete only when positive and negative cases, multi-node replay, proxy/gateway behavior, and **zero side effects on rejection** are all proven by tests.
