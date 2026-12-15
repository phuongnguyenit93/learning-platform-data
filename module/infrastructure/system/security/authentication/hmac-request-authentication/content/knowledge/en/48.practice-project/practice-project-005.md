# Hands-on Project: Adding Timestamp and Nonce to HTTP HMAC Authentication

## 1. Project Problem and Required Deliverables

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, applications use a **shared secret** to sign HTTP requests with HMAC. Client and server must agree on how to construct a **canonical request** from the method, URI/query, signed headers, and/or body. The verifier checks the MAC, manages keys/versions, accounts for proxy/gateway effects, and builds an identity for the **authorization** layer to evaluate permissions. This project adds **timestamp and nonce replay protection**; it does not replace signature verification or authorization.

**Scenario:** A team already has a `POST /api/transfers` API that checks only HMAC-SHA256. An outsider captures a successfully signed HTTP request (for instance, from leaked logs or an unencrypted weak segment in transit). When replaying the exact request, the MAC remains valid because the bytes did not change. Without server-side time and nonce management, the transfer could execute a second time.

**Product requirements:** Upgrade the API so that every accepted request must:

1. Carry an `X-Hmac-Timestamp` within the allowed time window.
2. Carry a random `X-Hmac-Nonce` that has **never been used** within the verified client's scope while the timestamp remains valid.
3. Sign **both timestamp and nonce inside the canonical request** so an attacker cannot modify them while keeping the old MAC.
4. Be verified with the exact allowed key; key ID is only a **selector**, not a trusted identity.
5. Execute controllers or write data **only after** MAC, timestamp, atomic nonce reservation, and client policy checks all succeed.
6. Still enforce `GrantedAuthority`, tenant, and per-resource checks at the authorization layer.

**Lab deliverables:** A demo Spring Boot Java API, a JCA-based client signer, a Redis-backed nonce repository, unit/integration tests, distributed replay tests, core architecture diagrams, and the required verification report. Examples use dummy data and test keys—no real financial transactions.

### 1.1. Completion Criteria

| Condition | Behavior to Prove |
| --- | --- |
| Correctly signed request, fresh timestamp, new nonce | Authentication succeeds if key/client/scope are valid |
| Replay **the exact same signed request** within window | First attempt may succeed; subsequent attempt rejected `NONCE_REPLAY` |
| Old nonce with altered timestamp keeping old MAC | Rejected `SIGNATURE_INVALID` because signed bytes changed |
| Timestamp too old or too far in future | Rejected; creates **zero** business side effects |
| Two requests with same nonce hit two app instances concurrently | **At most one** request passes atomic reservation |
| Nonce store unavailable | **Fail closed**; never fall back to local cache or skip nonce check |
| Client A and Client B use the same nonce string | Independent **if** namespaced by verified client |
| Different key of the same client reuses a nonce | Still rejected **if** namespaced by verified client |
| Valid HMAC lacking `TRANSFER_CREATE` authority | **403**, transfer not created |
| Missing, ambiguous, or malformed HMAC HTTP headers | Never creates `Authentication` |

**Failing criteria:** Writing an in-memory `Map<String, Boolean>` for a demo and claiming multi-instance replay protection; letting clients pick a trusted key or role; logging raw shared secrets, signatures, or nonces; or disabling timestamp/nonce on a route to "reduce errors".

## 2. Background: Why Can a Valid Signature Still Be Replayed?

HMAC protects **message integrity and authenticity** while the secret remains uncompromised, yet it does not inherently prove a **message is used only once**.

```mermaid
sequenceDiagram
    participant C as Legitimate client
    participant A as Observer holding signed request
    participant V as HMAC verifier without replay guard
    participant B as Business service
    C->>V: POST body + valid MAC
    V->>B: Create operation #1
    Note over A: Captures exact copy of signed HTTP request
    A->>V: Resends same method/path/headers/body/MAC
    V->>V: MAC still matches
    V->>B: May create operation #2
```

To mitigate this risk, we add **two complementary layers**:

- **Timestamp:** Bounds how long a request remains eligible for consideration, shrinking the useful lifetime of a captured copy.
- **Nonce (number used once):** Identifies a single credential use within an agreed scope; the verifier records usage markers and **rejects reuse** while the timestamp remains valid.

**Timestamp alone is insufficient:** the exact same request can be replayed repeatedly within 5 minutes. **Nonce alone is insufficient** without expiration: preventing replay forever would require storing every nonce indefinitely. Combining timestamp and nonce enables **bounded-retention storage** with well-defined guarantees.

**Limitation:** If an attacker already holds the shared secret, they can generate **fresh nonces/timestamps and fresh MACs**. In that scenario, you must revoke the key/client, investigate, and provision a new secret. Timestamp/nonce prevent **replay of old signed requests**, not forgery using a compromised secret.

## 3. Freezing the Signing Contract Before Coding

### 3.1. Sample HTTP Request

For this lab, select a single contract prefixed with `HMAC-REQ-V1`:

```http
POST /api/transfers?mode=demo HTTP/1.1
Host: localhost:8080
Content-Type: application/json
X-Hmac-Key-Id: demo-client-v1
X-Hmac-Timestamp: 2026-11-28T08:00:00Z
X-Hmac-Nonce: 00112233445566778899aabbccddeeff
X-Hmac-Signature: <64-lowercase-hex-characters>

{"transferId":"demo-001","amount":100}
```

The timestamp and nonce above are strictly for **fixed-clock testing**. Real clients must read the current timestamp from a trusted clock and generate random nonces—**never** hard-code the example values.

### 3.2. Canonical Request Bytes

The lab protocol joins **exact 8 lines** with LF (`0A`) bytes, **with no trailing LF**:

```text
HMAC-REQ-V1
POST
/api/transfers?mode=demo
content-type:application/json
x-hmac-key-id:demo-client-v1
x-hmac-timestamp:2026-11-28T08:00:00Z
x-hmac-nonce:00112233445566778899aabbccddeeff
<sha256-hex-of-raw-body>
```

Where:

| Component | Lab Rule |
| --- | --- |
| Prefix | ASCII string `HMAC-REQ-V1`, fixed and signed |
| HTTP method | `POST`, uppercase per contract |
| Request target | `/api/transfers?mode=demo`; raw path/query **at the designated verification point** |
| `Content-Type` | **Exact one** value `application/json`; canonical lowercase header name |
| Key ID | `demo-client-v1`, **signed**, mapped to key owner from registry |
| Timestamp | ISO-8601 UTC **to the exact second**, format `yyyy-MM-ddTHH:mm:ssZ`, signed |
| Nonce | **16 CSPRNG bytes**, transmitted as **32 lowercase hex chars**, signed |
| Body digest | `SHA-256(rawBodyBytes)`, 64 lowercase hex characters |
| MAC | `HMAC-SHA256(secretBytes, UTF8(canonicalText))`, 32 bytes |
| Signature header | 64 lowercase hex characters; **never include signature in signed message** |

**Never re-serialize JSON** to compute the digest; semantically identical JSON with different bytes yields a different digest. `Content-Encoding`/compression is unsupported in the lab to avoid mismatches between raw and decoded bodies; if needed, define the signed representation and test across the gateway.

For URI/query, the lab uses the **raw target** received directly by a Servlet backend once ingress aligns with the client. If a reverse proxy rewrites paths or sets `Forwarded`/`X-Original-URI`, define the verification point and trusted metadata upfront; **never** use Internet-supplied external target headers as the canonical source.

### 3.3. Strict Parsing Requirements

On every protected request, the validator must enforce:

- Each of `X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, `X-Hmac-Signature`, and `Content-Type` has **exact one value** per contract, rejecting duplicate occurrences or comma-coalesced security headers.
- Key ID matches the defined format, max 64 characters; never treat key ID as client identity before MAC verification.
- Timestamp strictly matches UTC whole-seconds format; reject timezone offsets, fractional seconds, or extra whitespace outside the contract.
- Nonce matches `[0-9a-f]{32}`; signature matches `[0-9a-f]{64}`.
- Raw body capped at 1 MiB **before** buffering/hashing and invoking business handlers.
- URI/query/body/headers may contain untrusted input; validate all routes and formats before key lookup or Redis access.

The parser may return a generic public error to prevent key enumeration; internally emit finite reason codes for testing and observability. Formatting is **part of the protocol**—do not arbitrarily trim or normalize just to "accommodate more clients".

## 4. Designing the Timestamp Window and Nonce TTL

### 4.1. Choosing an Illustrative Window

For the lab:

```text
maxPast   = 5 minutes
maxFuture = 1 minute
ttlMargin = 30 seconds

Accept iff:
  serverNow - maxPast <= signedAt <= serverNow + maxFuture
```

The inequalities are intentional: exact boundaries are accepted, while crossing a boundary by one nanosecond or millisecond (depending on contract precision) is rejected. Because the example uses **second-precision** timestamps, unit tests must specify how server time is rounded; a request with `signedAt=08:00:00Z` and `serverNow=08:05:00.001Z` already exceeds the 5-minute boundary.

**Never read time from the client-signed timestamp to decide whether a key is revoked or active.** Key lifecycle states and `acceptUntil` must be evaluated against the server's clock and trusted policy. A request with an old timestamp and a valid MAC **must not** authenticate using a `REVOKED` key.

### 4.2. How Is Minimum TTL Calculated?

Suppose a request is accepted at `t0` with `signedAt <= t0+maxFuture`. That identical request remains fresh until `signedAt+maxPast`, at the latest:

\[
t_0+\mathrm{maxFuture}+\mathrm{maxPast}
\]

Therefore, retain the nonce in Redis from reservation for at least:

```text
nonceTtl = maxPast + maxFuture + ttlMargin
         = 5 minutes + 1 minute + 30 seconds
         = 6 minutes 30 seconds
```

Retaining some nonces slightly longer than strictly necessary is acceptable in the lab: it simplifies reasoning and avoids any gap where a request is still fresh after its nonce expired. When optimizing TTL per `signedAt`, base the calculation on **absolute expiry** and trusted `serverNow`, rounding **to never expire early**.

**Guarantee assumption:** The shared nonce store remains sufficiently consistent across the freshness window. If Redis failover can lose recently acknowledged reservations, correct TTL math **alone** does not guarantee replay safety across failover; evaluate consistency/durability against API risk.

### 4.3. Java Using Injectable `Clock`

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Objects;
import java.util.regex.Pattern;

final class TimestampPolicy {
    static final Duration MAX_PAST = Duration.ofMinutes(5);
    static final Duration MAX_FUTURE = Duration.ofMinutes(1);
    static final Duration TTL_MARGIN = Duration.ofSeconds(30);
    static final Duration NONCE_TTL =
        MAX_PAST.plus(MAX_FUTURE).plus(TTL_MARGIN);

    // UTC to the second; reject fractional seconds or non-Z offsets.
    private static final Pattern WIRE_TIMESTAMP = Pattern.compile(
        "\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z"
    );

    private final Clock clock;

    TimestampPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    Instant validateAndReturnNow(String value) {
        if (value == null ||
            !WIRE_TIMESTAMP.matcher(value).matches()) {
            throw new InvalidHmacRequest("TIMESTAMP_MALFORMED");
        }

        final Instant signedAt;
        try {
            signedAt = Instant.parse(value);
        } catch (DateTimeParseException exception) {
            throw new InvalidHmacRequest("TIMESTAMP_MALFORMED");
        }

        Instant now = clock.instant();
        if (signedAt.isBefore(now.minus(MAX_PAST)) ||
            signedAt.isAfter(now.plus(MAX_FUTURE))) {
            throw new InvalidHmacRequest("TIMESTAMP_OUT_OF_WINDOW");
        }
        return now;
    }
}
```

`InvalidHmacRequest` is a project-defined domain exception carrying an **internal reason code**, not a built-in Java/Spring class. Production also requires clock synchronization (NTP/chrony), time monitoring, and cross-region skew checks. **Never widen `maxPast` unboundedly when clocks drift**: fix the clock/client and follow a controlled rollout plan.

## 5. Nonce: Generation, Uniqueness Scope, and Anti-Patterns

### 5.1. Client-Side Random Nonce Generation

A nonce is not a password, but it must be unpredictable, collision-resistant, and cleanly formatted. For the lab, pick **16 bytes from `SecureRandom`**:

```java
import java.security.SecureRandom;
import java.util.HexFormat;

final class NonceGenerator {
    private final SecureRandom random = new SecureRandom();

    String nextNonceHex() {
        byte[] bytes = new byte[16];  // 128 bits
        random.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }
}
```

Never use `Math.random()`, millisecond clocks, local counters that reset on restart, custom malformed UUIDs, or hard-coded `"nonce-1"` strings in real clients. Tests may intentionally reuse a fixed nonce to verify replay rejection, but must stay **isolated from production**.

### 5.2. Scoping to Verified Identity

Lab design:

```text
trustedClientRef = keyRegistry.ownerOf(verifiedKey)
nonceNamespace   = (trustedClientRef, nonce)
```

Never use **unverified raw `X-Client-Id`** as the namespace. Do not scope solely by `keyId`, because during rotation a client could re-sign the same nonce under a different key version. Under client-wide anti-replay, both keys belonging to the same client compete for a single reservation.

Clients A and B may coincidentally generate the same nonce string and be processed independently when namespaced by `(client, nonce)`. However, once a request from A is accepted, A switching key, algorithm, or route within the window does not make that nonce reusable.

### 5.3. Redis Key Format Without Exposing Raw Nonces

Avoid placing raw nonces and raw client IDs in Redis keys if operational policies forbid it. In the lab, you can use:

```text
nonceRecordKey = "hmac:nonce:v1:" +
                 hex(SHA256(UTF8(trustedClientRef) || 0x00 ||
                            HEX_DECODE(nonceHex)))
```

Because the nonce is already validated as 16 random bytes, a SHA-256 fingerprint in the Redis key is not guessable like a small sequential ID. Nevertheless, if an organization treats `clientRef` as sensitive or nonces have low entropy, review hashing/dictionary risks and consider a **dedicated store/telemetry HMAC key**. Redis keys **must not** act as identities or audit IDs; never print raw nonces to logs or metrics.

### 5.4. Reservation Order Is an Invariant

**Correct:** Resource-bounded parsing → select valid key → build canonical bytes → compute and compare MAC → validate timestamp → **atomically reserve nonce** → create `Authentication` → authorization.

**Wrong:** Reserving the nonce immediately after reading headers, **before the MAC matches**. If an attacker learns a legitimate nonce without knowing the secret, they can pre-claim the real client's nonce and trigger availability failures.

**Wrong:** Calling `exists(nonce)` then `set(nonce)` as two separate operations. Two app instances can both observe "absent" and both accept.

## 6. Redis: Atomic Reserve-If-Absent with Expiry

### 6.1. Why Use Redis Instead of `ConcurrentHashMap`?

`ConcurrentHashMap` can demonstrate the concept in a **single-JVM** unit test, but if the gateway/backend runs multiple processes, each instance holding its own map **does not share replay state**. A central nonce store designed with an appropriate consistency domain and TTL bounds lets all instances decide against a single shared state source.

In Redis, the reference operation is:

```text
SET <nonce-record-key> "1" NX PX 390000
```

Redis `SET NX` creates the key only if it does not exist, and `PX` sets expiration atomically. **Never** run `GET` followed by `SET`, or separate `SETNX` and `EXPIRE`, because that introduces races and keys without TTL if a process crashes mid-way.

### 6.2. Spring Data Redis Repository

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisNonceStore {
    private final StringRedisTemplate redis;

    RedisNonceStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void reserveOrReject(
        String trustedClientRef,
        String nonceHex,
        Duration ttl
    ) {
        // Requires MAC, client policy, and timestamp already verified.
        if (trustedClientRef == null ||
            trustedClientRef.isBlank() ||
            nonceHex == null ||
            !nonceHex.matches("[0-9a-f]{32}") ||
            ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new InvalidHmacRequest("NONCE_MALFORMED");
        }

        String recordKey = recordKey(trustedClientRef, nonceHex);
        final Boolean created;
        try {
            // SET-if-absent with TTL in a single Redis operation.
            created = redis.opsForValue()
                .setIfAbsent(recordKey, "1", ttl);
        } catch (DataAccessException exception) {
            throw new HmacDependencyUnavailable(
                "NONCE_STORE_UNAVAILABLE", exception
            );
        }

        if (created == null) {
            throw new HmacDependencyUnavailable(
                "NONCE_STORE_UNAVAILABLE"
            );
        }
        if (!created) {
            throw new InvalidHmacRequest("NONCE_REPLAY");
        }
    }

    private static String recordKey(String clientRef, String nonceHex) {
        try {
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            sha.update(clientRef.getBytes(StandardCharsets.UTF_8));
            sha.update((byte) 0x00);
            sha.update(HexFormat.of().parseHex(nonceHex));
            return "hmac:nonce:v1:" +
                HexFormat.of().formatHex(sha.digest());
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 provider unavailable", exception
            );
        }
    }
}
```

`InvalidHmacRequest` and `HmacDependencyUnavailable` are application-level **domain exceptions**, not part of Spring Data Redis. The code does not need a `ByteBuffer` import (remove if unused during integration); the remainder demonstrates synchronous calls **suited to Spring MVC**—never call directly on a WebFlux Netty event loop.

**Redis limitation:** `SET NX PX` guarantees atomicity on a single Redis primary under normal operation. Under asynchronous replication/failover, an acknowledged reservation can be lost before replication per the chosen guarantees. For high-value APIs, evaluate Redis topology, durability/consistency, failure modes, and potentially stronger storage/transaction models; **never claim Redis alone provides exactly-once business execution**.

### 6.3. Fail Closed and Resource Bounds

- Redis timeout/network error → `HmacDependencyUnavailable`, never fall back to an in-memory nonce map.
- Redis returns `false` → `NONCE_REPLAY`, block controller execution.
- TTL must be positive and policy-driven; avoid `TTL = 0` or "store forever".
- Bound nonce/key ID lengths before Redis lookups to prevent input abuse and cache/cardinality pressure.
- Never log per-request Redis record keys or raw secrets/nonces.
- Avoid sharing a Redis namespace between test and production; separate logical deployments and credentials completely.

## 7. Canonicalizer and HMAC Signer in Java

### 7.1. Building Canonical Bytes Independently of System Time

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class HmacCanonicalizer {
    byte[] build(
        String method,
        String rawTarget,
        String contentType,
        String keyId,
        String timestamp,
        String nonce,
        byte[] rawBody
    ) {
        if (!"POST".equals(method) ||
            !"/api/transfers?mode=demo".equals(rawTarget) ||
            !"application/json".equals(contentType)) {
            throw new InvalidHmacRequest("SIGNED_FIELDS_INVALID");
        }
        try {
            String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody)
            );
            String canonicalText = String.join("\n",
                "HMAC-REQ-V1",
                method,
                rawTarget,
                "content-type:" + contentType,
                "x-hmac-key-id:" + keyId,
                "x-hmac-timestamp:" + timestamp,
                "x-hmac-nonce:" + nonce,
                bodyDigest
            );
            return canonicalText.getBytes(StandardCharsets.UTF_8);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 provider unavailable", exception
            );
        }
    }
}
```

To keep the snippet focused on canonicalization, format validation for key ID/timestamp/nonce and body-size checks belong in the outer strict parser. The lab intentionally uses **exact raw target matching**: only `/api/transfers?mode=demo` is valid. When adding endpoints, use a controlled routing contract/allowlist—never `startsWith("/api/transfers")`, which could accidentally admit `/api/transfers-evil`; never infer route validity solely from a prefix inside the canonicalizer.

### 7.2. MAC Signer and Signature Comparison

```java
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacSha256 {
    byte[] sign(byte[] secretBytes, byte[] canonicalBytes) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
            return mac.doFinal(canonicalBytes);
        } catch (Exception exception) {
            throw new IllegalStateException(
                "HMAC provider unavailable or key invalid",
                exception
            );
        }
    }

    boolean matches(
        byte[] secretBytes,
        byte[] canonicalBytes,
        String signatureHex
    ) {
        if (signatureHex == null ||
            !signatureHex.matches("[0-9a-f]{64}")) {
            return false;
        }
        byte[] supplied = HexFormat.of().parseHex(signatureHex);
        byte[] expected = sign(secretBytes, canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

`Mac` is a mutable object—never share an unsynchronized instance across requests. Never compare MACs with `String.equals` on raw strings, never construct `new String(macBytes)`, and never send the expected MAC back to the client on verification failure. `MessageDigest.isEqual` compares byte arrays more safely than an early-exit loop, though **it does not make the entire pipeline constant-time** due to key lookups, format checks, and policy branches.

As the project grows to support multiple keys/algorithms, enforce a per-algorithm **allowlist** and key metadata; never pass a raw algorithm header into `Mac.getInstance` and never try every secret until one matches.

### 7.3. Known-Answer Test Before HTTP Integration

A standard HMAC-SHA256 vector from RFC 4231 (case 1):

```text
Key bytes : 0x0b repeated 20 times
Message   : ASCII "Hi There"
Expected  : b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This tests the primitive/JCA layer. For HTTP, you also need **golden canonical bytes** covering method/URI/headers/body digest and an independently computed expected signature, never using the signer under test to generate expected values. Specifically test that altering one byte of timestamp or nonce changes the MAC.

## 8. Authentication Flow After Adding Timestamp and Nonce

```mermaid
flowchart TD
    A["POST /api/transfers"] --> B["Strict parser + bounded body"]
    B --> C["Resolve exactly one key candidate"]
    C --> D["Check key/client policy and accepted algorithm"]
    D --> E{"Key/client allowed?"}
    E -- "No" --> R["Reject authentication"]
    E -- "Registry unavailable" --> X["Fail closed / 503"]
    E -- "Yes" --> F["Canonical method/URI/headers/body"]
    F --> G["Compute HMAC-SHA256 & compare"]
    G --> H{"MAC valid?"}
    H -- "No" --> R
    H -- "Yes" --> I["Validate signed timestamp by Clock"]
    I --> J{"Fresh?"}
    J -- "No" --> R
    J -- "Yes" --> K["Atomic reserve nonce via shared Redis"]
    K --> L{"Created?"}
    L -- "Already exists" --> R
    L -- "Store error" --> X
    L -- "Yes" --> M["Authentication from trusted key registry"]
    M --> N{"Authorize transfer & tenant?"}
    N -- "No" --> O["403 Forbidden"]
    N -- "Yes" --> P["Business handler/idempotency"]
```

### 8.1. Service Orchestration Pseudocode

```java
// Pseudocode: project-defined interfaces and DTOs.
VerifiedClient authenticate(HmacHttpRequest request) {
    ParsedHmacHeaders headers = parser.parseStrict(request);
    byte[] body = bodyReader.readAtMost(request, 1_048_576);

    KeyMetadata key = keyRegistry
        .resolveExactlyOne(headers.keyId());
    keyPolicy.requireAcceptable(key, request.trustedRouteId());

    byte[] canonical = canonicalizer.build(
        request.method(),
        request.rawTarget(),
        headers.contentType(),
        headers.keyId(),
        headers.timestamp(),
        headers.nonce(),
        body
    );
    if (!hmacSha256.matches(
            key.secretBytes(), canonical, headers.signatureHex())) {
        throw new InvalidHmacRequest("SIGNATURE_INVALID");
    }

    timestampPolicy.validateAndReturnNow(headers.timestamp());
    ClientMetadata client = clientRegistry
        .requireActiveAndFresh(key.trustedClientRef());

    // Consume nonce ONLY AFTER MAC and freshness succeed.
    nonceStore.reserveOrReject(
        client.internalClientRef(),
        headers.nonce(),
        TimestampPolicy.NONCE_TTL
    );
    return verifiedClientFactory.fromRegistry(key, client);
}
```

`HmacHttpRequest`, `ParsedHmacHeaders`, `KeyMetadata`, `ClientMetadata`, and the helpers are project abstractions, **not built-in Spring APIs**. This is the reference order. If a system checks key/client state before MAC to save compute, it must never reveal key existence/state in responses, never create an early principal, and still ensure state is sufficiently fresh at the decision point.

### 8.2. Nonces Must Be Consumed Once, Never "Released" on Business Failure

Once Redis reservation succeeds, the nonce is considered **spent** even if the controller later returns `403`, validation `400`, or business `500`. **Never delete the nonce record after a business error** to let the client replay the exact request. A retry requires a fresh nonce/timestamp/signature and, for mutating operations, a separate **business idempotency** mechanism.

### 8.3. Error Rules at the Authn Boundary

| Scenario | Suggested HTTP for Lab | Must Never Happen |
| --- | --- | --- |
| Missing/malformed HMAC header | 401 (or 400 per consistent contract) | Continue to controller |
| Invalid signature | 401 | Leak expected MAC / key existence |
| Timestamp outside window | 401 | Skip check to reduce clock-skew errors |
| Nonce already used | 401 | Delete record and allow through |
| Revoked key/client | 401 | Fall back to another key/legacy algorithm |
| Redis/key registry unavailable | **503/5xx** and fail closed | Skip nonce or use in-memory fallback |
| Valid HMAC lacking authority/tenant | **403** | Grant `ROLE_ADMIN` from client headers |
| Valid HMAC + valid permissions | Business response | Duplicate side effects on retry |

Never return detailed reasons like `NONCE_REPLAY`/`KEY_REVOKED` to callers when credential enumeration is a risk; keep **internal reason codes** and a single generic public error.

## 9. Project Structure and Implementation Milestones

Do not create these files in the course repo; this is a **suggested layout for the hands-on project** for learners to build themselves:

```text
hmac-timestamp-nonce-lab/
  pom.xml
  src/main/java/lab/hmac/
    HmacLabApplication.java
    api/TransferController.java
    api/TransferRequest.java
    security/HmacAuthenticationFilter.java
    security/StrictHmacHeaderParser.java
    security/HmacCanonicalizer.java
    security/HmacSha256.java
    security/TimestampPolicy.java
    security/RedisNonceStore.java
    security/HmacKeyRegistry.java
    security/HmacAuthenticationService.java
    security/SecurityConfiguration.java
    business/TransferService.java
  src/test/java/lab/hmac/
    HmacPrimitiveTest.java
    TimestampPolicyTest.java
    RedisNonceStoreIntegrationTest.java
    HmacMvcSecurityTest.java
    HmacReplayConcurrencyTest.java
    GatewayCompatibilityTest.java
  client-demo/
    HmacClientSigner.java
```

### 9.1. Libraries and Environment

Recommended: **Java 17+**, Spring Boot compatible with Spring Security 6+, Spring MVC, Spring Data Redis, JUnit 5, Testcontainers Redis (depending on environment), and a test Redis instance. Functional dependencies:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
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
</dependencies>
```

This is a **dependencies snippet**, not a complete `pom.xml`; the project needs a Spring Boot parent/BOM, plugins, Java version, and optional test container setup. Never use production Redis for replay or fault-injection tests.

### 9.2. Breaking Down into Verifiable Milestones

| Milestone | Work | Deliverable Evidence |
| --- | --- | --- |
| M0 — Baseline | HMAC API signing method/target/body, key from registry | Valid requests succeed; golden vector |
| M1 — Contract | Add timestamp/nonce signed fields and strict parser | Byte-level canonical tests; tampering rejected |
| M2 — Freshness | Inject `Clock`, test both time bounds | Unit tests without `Thread.sleep` |
| M3 — Anti-replay | Redis atomic `SET NX PX`, client-scoped namespace | Sequential replay + TTL tests |
| M4 — Security chain | Filter/Web replayable request body, identity/authority | `MockMvc` tests for `401`/`403` and zero side effects |
| M5 — Distributed | Two instances, concurrency, and Redis outage | At-most-one reservation; fail closed |
| M6 — Operations | Gateway test, metrics, docs, incident plan | Dashboard/QA evidence and checklist |

**Definition of Done:** M0–M6 require both positive and negative evidence; do not merely count passing tests—verify **why requests were rejected** and the presence/absence of business side effects.

## 10. Integrating into Spring Security MVC and Preserving Raw Body

### 10.1. Designing the Protection Path

The lab uses Spring MVC and a stateless `SecurityFilterChain` for `/api/**`. The authentication filter must execute **even when a request lacks HMAC headers**, not only when a signature header is present; otherwise, an attacker can omit headers to bypass the matcher.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Bean
SecurityFilterChain transferSecurityChain(
    HttpSecurity http,
    HmacAuthenticationFilter hmacFilter
) throws Exception {
    return http.securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable()) // Only for reviewed stateless demos.
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/api/transfers")
                .hasAuthority("TRANSFER_CREATE")
            .anyRequest().denyAll())
        .addFilterBefore(
            hmacFilter, UsernamePasswordAuthenticationFilter.class)
        .build();
}
```

This is a configuration snippet to place in an appropriate `@Configuration` class with real bean wiring. `csrf.disable()` is **not** a safe default for cookie/session applications; use it only for stateless lab APIs after CSRF analysis. Avoid registering the same custom filter both as a **Servlet container filter** and inside `SecurityFilterChain`, as it may run twice and reserve the nonce twice, causing valid requests to fail as replays.

### 10.2. Bounded Body Reading and Replay to Controller

When the body is part of the signed bytes, the verifier must hash the **exact raw bytes** the handler will consume. A Servlet request input stream is normally single-read. The lab can:

1. Reject requests exceeding 1 MiB, reading at most **1 MiB + 1 byte** to detect overflow.
2. Cache bytes in a **request-scoped wrapper**; never cache globally, never write to disk/logs.
3. Use those bytes as `SHA-256(rawBody)` during canonicalization.
4. Pass the wrapper into `filterChain.doFilter(...)` so `@RequestBody` reads the exact verified bytes.
5. Release references when the request completes; async/streaming systems require a different design and `DataBuffer`/Servlet async lifecycle testing.

A minimal wrapper for **synchronous Servlets**:

```java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

final class CachedJsonBodyRequest extends HttpServletRequestWrapper {
    private final byte[] bytes;

    CachedJsonBodyRequest(
        HttpServletRequest request, byte[] body
    ) {
        super(request);
        this.bytes = body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream source = new ByteArrayInputStream(bytes);
        return new ServletInputStream() {
            @Override
            public int read() { return source.read(); }

            @Override
            public boolean isFinished() {
                return source.available() == 0;
            }

            @Override
            public boolean isReady() { return true; }

            @Override
            public void setReadListener(ReadListener listener) {
                // Intended only for the synchronous Servlet lab.
                throw new UnsupportedOperationException(
                    "Async IO not supported by lab wrapper"
                );
            }
        };
    }

    @Override
    public BufferedReader getReader() {
        return new BufferedReader(new InputStreamReader(
            getInputStream(), StandardCharsets.UTF_8
        ));
    }

    @Override
    public int getContentLength() { return bytes.length; }

    @Override
    public long getContentLengthLong() { return bytes.length; }
}
```

This wrapper does not support Servlet async read listeners, multipart uploads, or form-body parameter parsing. **Never copy it verbatim to production** handling streaming/async/large bodies. Always enforce limits before allocating and verify downstream never receives bytes **different** from what was signed.

A helper to bound the body:

```java
// Java 17+, synchronous Servlet demo.
static byte[] boundedBody(
    HttpServletRequest request
) throws IOException {
    final int maxBytes = 1_048_576;
    byte[] bytes = request.getInputStream().readNBytes(maxBytes + 1);
    if (bytes.length > maxBytes) {
        throw new RequestBodyTooLarge();
    }
    return bytes;
}
```

`RequestBodyTooLarge` is project-defined to map to **413 Payload Too Large**; do not catch it and report `SIGNATURE_INVALID`. Add ingress protections for `Content-Length`, transfer-encoding, request timeouts, and query/header size limits.

### 10.3. Authentication Filter Must Catch Errors at the Right Boundary

```java
// Pseudocode inside OncePerRequestFilter.doFilterInternal(...).
// Catch ONLY authentication-step errors, NEVER downstream errors.
final CachedJsonBodyRequest wrapped;
final VerifiedClient verified;
try {
    byte[] bytes = boundedBody(request);
    wrapped = new CachedJsonBodyRequest(request, bytes);
    verified = hmacAuthService.authenticate(wrapped, bytes);
} catch (RequestBodyTooLarge exception) {
    writeProblemResponse(response, 413, "Payload Too Large");
    return;
} catch (InvalidHmacRequest exception) {
    writeProblemResponse(response, 401, "Unauthorized");
    return;
} catch (HmacDependencyUnavailable exception) {
    writeProblemResponse(response, 503, "Service Unavailable");
    return;
}

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(new UsernamePasswordAuthenticationToken(
    verified.principal(), null, verified.authorities()
));
SecurityContextHolder.setContext(context);
try {
    filterChain.doFilter(wrapped, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

This snippet illustrates **control flow**, not standalone copy-paste code: `hmacAuthService`, `VerifiedClient`, `writeProblemResponse`, exceptions, and wiring are project-defined. Ensure `InvalidHmacRequest` never leaks raw secrets/nonces in client-facing messages. Exceptions from `filterChain.doFilter` **must not** be caught and converted into `401`. Spring Security `AuthenticationException` handling must match filter ordering; if a custom filter runs before `ExceptionTranslationFilter`, invoke the entry point/handler directly as appropriate during authentication.

**Cleanup limitation:** Managing `SecurityContextHolder` this way suits a synchronous demo; real applications must align with security context persistence and asynchronous request propagation. Never share a mutable singleton `Authentication` across requests.

### 10.4. Minimal Business Endpoint

```java
record CreateTransferRequest(
    String transferId,
    long amount
) {}

@RestController
final class TransferController {
    private final TransferService service;

    TransferController(TransferService service) {
        this.service = service;
    }

    @PostMapping(
        path = "/api/transfers",
        consumes = "application/json"
    )
    ResponseEntity<?> create(
        @RequestBody CreateTransferRequest input,
        Authentication authenticated
    ) {
        // Principal must originate from the trusted key registry/policy.
        VerifiedPrincipal principal =
            (VerifiedPrincipal) authenticated.getPrincipal();
        return ResponseEntity.status(201).body(
            service.createDemoTransfer(principal, input)
        );
    }
}
```

`TransferService` must check tenant/resource scope in multi-tenant systems and persist transactions or idempotency keys under proper constraints. **A valid HMAC does not authorize transferring another tenant's funds.** Lab examples use dummy amounts and make no real payments.

## 11. Client Signer: Signing Both Timestamp and Nonce with Exact Body Bytes

The client must use a canonicalizer **contract-compatible** with the server; avoid sharing a single implementation exclusively across contract tests, as both sides could share the same bug.

### 11.1. Preparing the Signer with `Clock` and `SecureRandom`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HexFormat;

final class DemoHmacClient {
    private final Clock clock;
    private final byte[] secret;
    private final String keyId;
    private final SecureRandom random = new SecureRandom();
    private final HmacCanonicalizer canonicalizer =
        new HmacCanonicalizer();
    private final HmacSha256 signer = new HmacSha256();

    DemoHmacClient(Clock clock, String keyId, byte[] secret) {
        this.clock = clock;
        this.keyId = keyId;
        this.secret = secret.clone();
    }

    HttpRequest signedPost(
        URI serverBase,
        byte[] jsonBody
    ) {
        String method = "POST";
        String rawTarget = "/api/transfers?mode=demo";
        String timestamp = Instant.now(clock)
            .truncatedTo(ChronoUnit.SECONDS)
            .toString();
        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);

        byte[] canonical = canonicalizer.build(
            method,
            rawTarget,
            "application/json",
            keyId,
            timestamp,
            nonce,
            jsonBody
        );
        String signature = HexFormat.of().formatHex(
            signer.sign(secret, canonical)
        );

        URI uri = serverBase.resolve(rawTarget);
        return HttpRequest.newBuilder(uri)
            .header("Content-Type", "application/json")
            .header("X-Hmac-Key-Id", keyId)
            .header("X-Hmac-Timestamp", timestamp)
            .header("X-Hmac-Nonce", nonce)
            .header("X-Hmac-Signature", signature)
            .POST(HttpRequest.BodyPublishers.ofByteArray(jsonBody))
            .build();
    }
}
```

Usage:

```java
// Test-only key from fixture/secret provider; never commit to Git.
DemoHmacClient client = new DemoHmacClient(
    Clock.systemUTC(),
    "demo-client-v1",
    testKeyBytes
);
byte[] body = "{\"transferId\":\"demo-001\",\"amount\":100}"
    .getBytes(StandardCharsets.UTF_8);
HttpRequest request = client.signedPost(
    URI.create("http://localhost:8080"),
    body
);
HttpResponse<String> response = HttpClient.newHttpClient()
    .send(request, HttpResponse.BodyHandlers.ofString());
```

This snippet **does not** print security headers to the console; production must use **HTTPS** and never send HMAC credentials over unencrypted HTTP. `localhost` is strictly for isolated lab work. Java `HttpClient` and the server may normalize URIs differently for complex queries; run golden vectors and real-proxy tests before expanding canonicalization rules.

### 11.2. Deliberately Triggering a Replay to Observe Behavior

Never call `client.signedPost(...)` twice for a replay test: each call generates a fresh nonce and timestamp, producing **two new requests** rather than replaying the same credential.

Correct:

```java
HttpRequest oneSignedRequest = client.signedPost(serverBase, body);
HttpResponse<String> first = http.send(
    oneSignedRequest,
    HttpResponse.BodyHandlers.ofString()
);
HttpResponse<String> replay = http.send(
    oneSignedRequest,
    HttpResponse.BodyHandlers.ofString()
);

// Lab expects 201 on first call and 401 on second.
// If client holds only READ authority, first returns 403 after authn;
// the nonce is still consumed, so the second call is still rejected as replay.
```

To verify the exact reason, inspect **server-side test reason events** on a test tenant; never require the public API to return `"NONCE_REPLAY"` explicitly.

## 12. Unit Tests for Timestamp and Canonical Binding

### 12.1. Testing Exact Time Boundaries Without `sleep`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampPolicyTest {
    private final Instant now =
        Instant.parse("2026-11-28T08:00:00Z");
    private final TimestampPolicy policy = new TimestampPolicy(
        Clock.fixed(now, ZoneOffset.UTC)
    );

    @Test
    void acceptsNowAndExactlyBothBounds() {
        assertDoesNotThrow(() ->
            policy.validateAndReturnNow(now.toString()));
        assertDoesNotThrow(() ->
            policy.validateAndReturnNow(
                now.minusSeconds(300).toString()));
        assertDoesNotThrow(() ->
            policy.validateAndReturnNow(
                now.plusSeconds(60).toString()));
    }

    @Test
    void rejectsOutsideBothBounds() {
        assertThrows(InvalidHmacRequest.class, () ->
            policy.validateAndReturnNow(
                now.minusSeconds(301).toString()));
        assertThrows(InvalidHmacRequest.class, () ->
            policy.validateAndReturnNow(
                now.plusSeconds(61).toString()));
    }

    @Test
    void rejectsNonContractTimestampFormats() {
        for (String value : new String[] {
            "2026-11-28T08:00:00+00:00",
            "2026-11-28T08:00:00.000Z",
            " 2026-11-28T08:00:00Z",
            "2026-11-28",
            ""
        }) {
            assertThrows(InvalidHmacRequest.class,
                () -> policy.validateAndReturnNow(value));
        }
    }
}
```

**Note:** The API accepts second-precision timestamps, whereas real `Clock` instances have nanosecond/millisecond precision. Testing a 1 ms overshoot requires controlling the **server clock** and distinguishing whole-second boundaries from disallowed fractional wire timestamps.

### 12.2. Testing That Timestamp and Nonce Are Covered by the MAC

```java
@Test
void modifyingTimestampOrNonceChangesMac() {
    byte[] body = "{\"transferId\":\"demo-001\",\"amount\":100}"
        .getBytes(StandardCharsets.UTF_8);
    byte[] key = "test-only-long-random-key-bytes".getBytes(
        StandardCharsets.UTF_8);

    byte[] original = canonicalizer.build(
        "POST", "/api/transfers?mode=demo", "application/json",
        "demo-client-v1", "2026-11-28T08:00:00Z",
        "00112233445566778899aabbccddeeff", body
    );
    byte[] changedTime = canonicalizer.build(
        "POST", "/api/transfers?mode=demo", "application/json",
        "demo-client-v1", "2026-11-28T08:00:01Z",
        "00112233445566778899aabbccddeeff", body
    );
    byte[] changedNonce = canonicalizer.build(
        "POST", "/api/transfers?mode=demo", "application/json",
        "demo-client-v1", "2026-11-28T08:00:00Z",
        "00112233445566778899aabbccddeefe", body
    );

    assertFalse(Arrays.equals(
        hmacSha256.sign(key, original),
        hmacSha256.sign(key, changedTime)
    ));
    assertFalse(Arrays.equals(
        hmacSha256.sign(key, original),
        hmacSha256.sign(key, changedNonce)
    ));
}
```

This test assumes `canonicalizer`/`hmacSha256` are initialized and `StandardCharsets`/`Arrays` are imported. It proves tampering changes the MAC in the current implementation; **independent golden vectors** are still needed to catch shared signer/verifier canonicalization bugs.

### 12.3. Verification Order Must Be Tested, Not Inferred from Code

An essential test:

1. A request with nonce N and an **invalid MAC** is sent first.
2. A new request with nonce N, a **valid MAC**, and a valid timestamp is sent second.
3. The valid request must succeed if N has not been used by another valid request.

If step 2 fails with `NONCE_REPLAY`, the verifier may have **reserved the nonce before MAC verification**, an availability vulnerability. Also test 63/65-character signatures, duplicate headers, body-size limits, and unknown key IDs to verify invalid inputs are rejected before hitting Redis unnecessarily.

## 13. Redis Integration Tests: Each Nonce Reserved Once

### 13.1. Basic Repository Tests

```java
@Test
void sameClientNonceCanOnlyBeReservedOnce() {
    String client = "test-client-01";
    String nonce = "00112233445566778899aabbccddeeff";
    Duration ttl = TimestampPolicy.NONCE_TTL;

    assertDoesNotThrow(() ->
        redisNonceStore.reserveOrReject(client, nonce, ttl));

    assertThrows(InvalidHmacRequest.class, () ->
        redisNonceStore.reserveOrReject(client, nonce, ttl));
}

@Test
void equalNonceAcrossDifferentVerifiedClientsIsIndependent() {
    String nonce = "11223344556677889900aabbccddeeff";
    Duration ttl = TimestampPolicy.NONCE_TTL;
    assertDoesNotThrow(() ->
        redisNonceStore.reserveOrReject("client-A", nonce, ttl));
    assertDoesNotThrow(() ->
        redisNonceStore.reserveOrReject("client-B", nonce, ttl));
}
```

Both tests require **real Redis in the test environment**, not a mocked `StringRedisTemplate` returning fixed booleans. Use isolated Testcontainers/Redis and isolate prefixes or flush test databases per organizational standard. After reserving a key, verify positive TTL and expiry presence; avoid `Thread.sleep(390000)` in routine suites.

### 13.2. Concurrency Test Against One Redis Instance

```java
@Test
void concurrentRequestsAllowAtMostOneReservation()
    throws Exception {
    int attempts = 24;
    CountDownLatch ready = new CountDownLatch(attempts);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(attempts);
    try {
        List<Future<Boolean>> results = new ArrayList<>();
        String nonce = "ffeeddccbbaa00998877665544332211";
        for (int i = 0; i < attempts; i++) {
            results.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                try {
                    redisNonceStore.reserveOrReject(
                        "client-A", nonce,
                        TimestampPolicy.NONCE_TTL);
                    return true;
                } catch (InvalidHmacRequest replay) {
                    return false;
                }
            }));
        }
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        int accepted = 0;
        for (Future<Boolean> result : results) {
            if (result.get(10, TimeUnit.SECONDS)) {
                accepted++;
            }
        }
        assertEquals(1, accepted);
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

This is a **fragment** for a test class holding a real `redisNonceStore`; import `java.util.*`, `java.util.concurrent.*`, and JUnit assertions. Catch only `InvalidHmacRequest` as replay; if Redis throws a dependency error, let the future fail so tests do not mistake an outage for "nonce already used". Use a fresh nonce per run or proper isolation/cleanup so re-runs do not yield `0` accepted.

### 13.3. Real Multi-Instance Test

Unit concurrency against a single repository object **does not prove** separate processes share nonce state. Run:

```text
Client signed request
      |
  Load balancer
    /      \
App A      App B      (two Java processes, separate caches)
    \      /
      Redis            (shared nonce reservation)
```

Plan:

1. Boot two backend instances pointing to the same test Redis.
2. Provision the same test client/key and policy revision.
3. Send the **exact same signed request** concurrently across both instances without generating a new nonce.
4. Expect **at most one** request to pass the replay guard; the other receives a contract rejection.
5. Verify total business side effects are **at most one**.
6. Repeat during K1/K2 key rotation overlap with the same verified client/nonce; the namespace must not split by key ID.
7. Test Redis timeouts/failover in the lab to determine actual consistency guarantees and verify fail-closed behavior.

A test trick sharing one `ConcurrentHashMap` across two objects **masks distributed replay bugs**. If Redis uses asynchronous replication and failover, measure guarantees explicitly; never treat 100 happy-path lab runs as formal proof across all failure modes.

## 14. End-to-End HTTP Tests Through Spring Security

### 14.1. Required Assertions

With `MockMvc` wired to the real filter chain:

- Positive baseline: `ACTIVE` key, valid MAC, fresh timestamp, new nonce, `TRANSFER_CREATE` authority → 201.
- Replay: resend the **same request** → 401, test-hook reason `NONCE_REPLAY`, no second transfer.
- Expired timestamp: signature **computed validly over the expired timestamp** → 401 reason `TIMESTAMP_OUT_OF_WINDOW`.
- Signature tampering: one signed field altered while keeping old MAC → 401 reason `SIGNATURE_INVALID`.
- Unknown/revoked key → 401; Redis/key registry outage → 503, controller never called.
- Client lacking authority → 403; distinct from credential failures.
- Duplicate header / malformed nonce / oversized body → rejected per parser/body policy.

**Never use `@WithMockUser` to prove the HMAC verifier runs**, as it can inject `Authentication` directly.

### 14.2. Sample MockMvc Test

```java
@Test
void replayedSignedTransferDoesNotExecuteAgain() throws Exception {
    // Clock.fixed in app test context and isolated test Redis.
    SignedFixture fixture = testSigner.signedTransfer(
        "demo-client-v1",
        "00112233445566778899aabbccddeeff",
        "{\"transferId\":\"demo-001\",\"amount\":100}"
    );

    mockMvc.perform(fixture.toMockMvcRequest())
        .andExpect(status().isCreated());
    mockMvc.perform(fixture.toMockMvcRequest())
        .andExpect(status().isUnauthorized());

    assertEquals(1, transferRepository
        .countByTransferId("demo-001"));
    assertEquals("NONCE_REPLAY", testSecurityEvents
        .lastFailureReasonFor(fixture.requestId()));
}
```

`SignedFixture`/`testSigner`/`testSecurityEvents` are **test helpers you build**, not Spring built-ins. `fixture.toMockMvcRequest()` must build **two independent request builders with identical bytes/headers**, avoiding reusing a consumed servlet request. `testSecurityEvents` records only reason codes and opaque request IDs, never raw signatures, nonces, or secrets.

### 14.3. Critical Regression: 401 Is Not Enough

If a fixture has an expired timestamp and invalid MAC, both attempts return 401; that **does not prove anti-replay**. Tests must ensure:

1. The first request returns 201 or at least passes authn and reserves the nonce.
2. The second request sends the **exact same nonce and signed bytes**.
3. The internal reason logs `NONCE_REPLAY` rather than `SIGNATURE_INVALID` or `TIMESTAMP_OUT_OF_WINDOW`.
4. Measured business side effects do not increase.

If the test identity holds only READ authority, the first request may return 403 after authn passes and reserves the nonce; to prove replay there, assert the **authn event** and verify the second attempt is blocked by replay, rather than relying only on `403`/`401` status codes.

## 15. Separating Replay Protection from Business Idempotency

Suppose a client successfully submits a simulated transfer but misses the response due to a proxy timeout.

```mermaid
sequenceDiagram
    participant C as Client
    participant V as HMAC verifier
    participant N as Nonce store
    participant B as Business
    C->>V: POST transfer K; nonce N1, MAC1
    V->>N: Reserve (client,N1)
    N-->>V: CREATED
    V->>B: Create transfer K
    B-->>V: Commit operation K
    Note over C,V: HTTP response lost
    C->>V: Retry same signed request N1/MAC1
    V->>N: Reserve (client,N1)
    N-->>V: ALREADY_EXISTS
    V-->>C: 401 replay
    C->>V: New signed request N2/MAC2 + same Idempotency-Key K
    V->>N: Reserve (client,N2)
    N-->>V: CREATED
    V->>B: Reconcile K, do not create a duplicate
```

**Nonces** bind single-use credentials. **Idempotency keys** represent a logical operation safely retriable across distinct signed requests. Never reuse nonces as business idempotency keys, and never bypass replay checks just so a gateway can retry POSTs.

For this lab, the service can maintain a unique constraint such as:

```text
UNIQUE (verified_client_ref, idempotency_key)
```

`Idempotency-Key` should be included in signed headers or bound equivalently to the request and verified client; otherwise a caller or intermediary could alter it unexpectedly. Business logic must also check the **request payload hash** when the same idempotency key arrives with different content instead of blindly returning the prior outcome.

Never claim **exactly-once business execution** solely because Redis `SET NX` works: database transactions, retries, queues, and idempotency remain distinct layers.

## 16. Optional Extension: Spring WebFlux and Reactive Nonce Store

The main project uses **Spring MVC**. If switching to WebFlux, never drop synchronous `StringRedisTemplate` onto the Netty event loop. Use `ReactiveStringRedisTemplate` or a non-blocking Redis driver with equivalent **set-if-absent + TTL** semantics while keeping the exact security order.

### 16.1. Reference Reactive Pipeline

```java
// WebFilter pseudocode: all helpers return Mono, never block/subscribe.
return reactiveHmacVerifier.verifySignatureAndKey(exchange)
    .flatMap(verified -> timestampPolicyReactive
        .requireFresh(verified.signedTimestamp())
        .thenReturn(verified))
    .flatMap(verified -> reactiveClientPolicy
        .requireActiveAndFresh(verified.trustedClientRef())
        .thenReturn(verified))
    .flatMap(verified -> reactiveNonceStore
        .reserveAtomicallyOrReject(
            verified.trustedClientRef(),
            verified.nonce(),
            TimestampPolicy.NONCE_TTL)
        .thenReturn(verified))
    .flatMap(verified ->
        chain.filter(verified.replayableExchange())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    verified.authentication()
                )
            )
    );
```

These helpers are project abstractions, **not built-in Spring APIs**. `verifySignatureAndKey` must verify the MAC against raw bytes before nonce reservation. Never call `.subscribe()` manually inside a filter to reserve nonces "in parallel"; keep all steps inside **one reactive chain**. Cancelled in-flight requests must never emit an `Authentication` before verification finishes.

### 16.2. Reactive Redis and Cancellation

Conceptual Spring Data Redis snippet:

```java
Mono<Void> reserve(
    String trustedClientRef,
    String nonceHex,
    Duration ttl
) {
    String key = secureRecordKey(trustedClientRef, nonceHex);
    return reactiveRedis.opsForValue()
        .setIfAbsent(key, "1", ttl)
        .switchIfEmpty(Mono.error(
            new HmacDependencyUnavailable("NONCE_STORE_UNAVAILABLE")))
        .flatMap(created -> {
            if (!created) {
                return Mono.<Void>error(
                    new InvalidHmacRequest("NONCE_REPLAY"));
            }
            return Mono.<Void>empty();
        })
        .onErrorMap(
            DataAccessException.class,
            error -> new HmacDependencyUnavailable(
                "NONCE_STORE_UNAVAILABLE", error)
        );
}
```

This illustrates the reactive adapter's responsibilities; `secureRecordKey` and `reactiveRedis` must be implemented/wired, and domain exceptions belong to the project. **Cancellation must never "roll back" a reservation** already committed in Redis. Once `setIfAbsent` succeeds and the client disconnects, the nonce must remain until expiry: the request credential was spent. Conversely, client cancellation **before** reservation succeeds does not guarantee the nonce was unused; reconcile via monitoring/idempotency rather than blindly replaying potentially processed requests.

### 16.3. WebFlux Body Lifecycle

`Flux<DataBuffer>` can be single-use. If the verifier reads the body to hash it and the handler receives nothing, business execution fails right after HMAC passes. You must:

- Buffer the body with a strict size limit, scoped solely to the request.
- Create a `ServerHttpRequestDecorator`/`ServerWebExchangeDecorator` replaying the exact verified bytes downstream.
- Release/ref-count `DataBuffer` properly per Reactor Netty/Spring contracts to prevent memory leaks or double-release errors.
- Never store body, signature, or secrets in Reactor `Context` or persistent telemetry.
- Test large bodies, streaming, client cancellation, and retries; if streaming is unsupported, reject cleanly.

**Never inject a principal into Reactor Context from a shadow verifier.** Only the active path after HMAC, timestamp, nonce, and client policy succeed issues `Authentication`; authorization continues checking authorities/tenants.

## 17. Gateways/Proxies and HTTP Protocol Versions

### 17.1. When the Backend Receives a Different Path Than Signed by the Client

Example:

```text
Client signs:    POST /api/transfers?mode=demo
Gateway rewrites: POST /internal/transfers?mode=demo
Backend sees:    POST /internal/transfers?mode=demo
```

If the client signs the **external raw target** while the backend computes HMAC over the **internal path**, signatures fail. This is a signing contract or verification-placement bug, never to be fixed by **removing the URI from the canonical request**.

Two standard models:

1. **Gateway verifies** the external target before rewriting; the backend trusts verified identity assertions over an authenticated, scope-bound gateway→backend channel.
2. **Backend verifies** using a trusted external target supplied by the gateway after stripping/overwriting spoofed client headers, ensuring the signed target maps cleanly to the backend operation.

Never treat Internet-supplied `X-Original-URI`, `X-Forwarded-*`, or `X-Verified-Client` headers as trusted input.

### 17.2. Gateway Verification Matrix

| Scenario | Expected |
| --- | --- |
| HTTP/1.1 header name `X-Hmac-Nonce` | Recognized case-insensitively, signed in canonical lowercase |
| HTTP/2 lowercase header names | Canonical bytes remain identical per contract |
| Gateway merges duplicate security headers | Edge/backend reject ambiguity rather than picking first/last |
| Gateway modifies `Content-Type` value | If signed bytes change, MAC mismatch per contract |
| Gateway re-serializes JSON body | MAC mismatch when digest signs raw bytes |
| Gateway rewrites raw target | Verify per trusted contract; never drop URI signing |
| Two verifiers both reserve nonce for one request | **Never** consume the same namespace twice |
| Gateway retries signed POST after upstream timeout | Never bypasses replay guard; business idempotency handles valid retries |
| Direct-to-backend ingress still open | Never bypasses HMAC chain and gateway trust boundary |
| Gateway sends `X-Verified-Client` header | Backend trusts it only over authenticated gateway connection/policy |

HTTP/1.1 and HTTP/2 differ in wire framing and header serialization; the signing protocol must define a **canonical representation** rather than assuming identical raw wire bytes across versions.

### 17.3. Single Authoritative Nonce Consumption Point

If the gateway already verified the HMAC and reserved the nonce in Redis, the backend **must not** reserve the same `(verifiedClientRef, nonce)` again "just to be safe": legitimate requests would immediately fail as replays on first arrival. Design either:

- One authoritative HMAC + replay check point; or
- Two explicit **hop-specific authentication contracts** with independent nonces/credentials/identity assertions and secured hop-to-hop links.

Never work around double reservation by "allowing the request if the backend sees the nonce already exists", as attackers could exploit that to bypass replay protection.

## 18. Observability and Incident Response

### 18.1. Metrics to Collect

| Illustrative Metric | Meaning | Suitable Labels |
| --- | --- | --- |
| `hmac_authentication_total` | Authn pass/reject/error | `outcome`, `reason_code`, `route_id` |
| `hmac_nonce_reservations_total` | Successful reserves, replays, store errors | `outcome`, `region` |
| `hmac_nonce_store_duration_seconds` | Atomic reservation latency | `outcome`, finite `region` |
| `hmac_timestamp_rejections_total` | Freshness failures | `reason=too_old/too_future/malformed` |
| `hmac_signature_mismatch_total` | MAC mismatches post-parsing | `route_id` |
| `hmac_key_lookup_errors_total` | Registry/secret provider outages | `source`, `reason` |
| `hmac_authorization_denied_total` | Authenticated client lacking permission | `route_id`, `policy_id` |
| `hmac_body_rejections_total` | Oversized requests | `route_id` |

Metric names are **not Micrometer/Spring Security defaults**. Never attach raw key IDs, nonces, signatures, secrets, request-specific paths/queries, or client IDs as Prometheus labels: doing so leaks data and causes per-request cardinality explosion.

### 18.2. Two Sample Observability Queries

Assuming counters exported with the names above:

```promql
# Ratio of rejected authn attempts over total authn attempts in 5m
sum(rate(hmac_authentication_total{outcome="rejected"}[5m]))
/
clamp_min(sum(rate(hmac_authentication_total[5m])), 0.000001)
```

```promql
# Blocked nonce replays per second
sum(rate(hmac_nonce_reservations_total{outcome="replay"}[5m]))
```

A post-rollout spike in `401`s could reflect client clock skew, gateway rewriting of canonical body/path, revoked keys, or a Redis outage **incorrectly mapped to 401**. Compare internal event reason codes and request paths instead of disabling replay protection.

### 18.3. Playbook for a Replay Spike

```text
Signal: Sharp rise in NONCE_REPLAY on POST /api/transfers.

1. Distinguish caller timeout retries from genuine replay via
   route-level metrics + trusted request/operation IDs.
2. Check whether the gateway retries identical signed POSTs.
3. Verify nonce scope uses trusted clientRef and does not split
   by key version or algorithm.
4. Inspect Redis latency, failover, TTL, eviction, and error rates.
5. Check signature mismatch and timestamp rejection metrics too.
6. Keep replay guard active; fail closed on dependency errors.
7. Reproduce with synthetic test keys; never log real nonces.
8. Fix retry/idempotency or key compromise per root cause.
```

### 18.4. Playbook When Redis Is Unavailable

```text
Signal: NONCE_STORE_UNAVAILABLE or spike in p95 nonce reserve latency.

Contain:
  - Block unverifiable authentication (503); never use a local map.
  - Shed or rate-limit edge concurrency per approved policy.
  - Page operations/security; never log raw credentials.

Investigate:
  - Redis connection pool, auth, network, memory, timeouts.
  - Eviction policy: nonce records must never be dropped before TTL.
  - Replication/failover: were acknowledged writes lost?
  - Confirm single authoritative store/namespace for verifier cluster.

Recover:
  - Restore store per runbook and verify consistency guarantees.
  - Re-run golden signed fixtures and multi-instance replay tests.
  - Monitor error/replay trends; never flush all nonce keys blindly.
```

An evicting Redis `maxmemory-policy` can delete fresh nonces under memory pressure. For critical replay stores, configure capacity and an appropriate eviction policy (e.g., **noeviction + fail-closed** on OOM rather than evicting active nonces), monitor capacity, and load-test before release.

## 19. Full-Project Acceptance Test Matrix

Each case specifies **precondition, mutation, expected HTTP/reason, and side effects**. All requests use **test-only keys**; fixed clocks are strictly for lab testing.

| ID | Scenario | Expectation |
| --- | --- | --- |
| PRJ-01 | Valid MAC, current timestamp, fresh nonce | Authn PASS; 201 only if authorized |
| PRJ-02 | Resend exact same signed request | Subsequent attempt rejected `NONCE_REPLAY` |
| PRJ-03 | Fresh nonce keeping old MAC | Rejected `SIGNATURE_INVALID` |
| PRJ-04 | Altered timestamp keeping old signature | Rejected `SIGNATURE_INVALID` |
| PRJ-05 | `signedAt` equals `serverNow-maxPast` | Boundary accepted if other checks pass |
| PRJ-06 | `signedAt` older by 1 second | `TIMESTAMP_OUT_OF_WINDOW` |
| PRJ-07 | `signedAt` equals `serverNow+maxFuture` | Boundary accepted |
| PRJ-08 | `signedAt` in future by 1 second | `TIMESTAMP_OUT_OF_WINDOW` |
| PRJ-09 | Timestamp outside ISO-UTC seconds contract | Rejected `TIMESTAMP_MALFORMED` |
| PRJ-10 | Missing timestamp/nonce header | Rejected, no principal created |
| PRJ-11 | Duplicate nonce/timestamp header | Ambiguity rejected |
| PRJ-12 | Nonce not 32 lowercase hex chars | Rejected before Redis lookup |
| PRJ-13 | Client nonce generated from 16 `SecureRandom` bytes | Valid format, not hard-coded |
| PRJ-14 | MAC not 64 lowercase hex chars | Rejected |
| PRJ-15 | Body altered by one byte keeping old signature | Rejected |
| PRJ-16 | Method/path/query altered keeping old MAC | Rejected per signed contract |
| PRJ-17 | `Content-Type` differs from canonical signed value | Rejected |
| PRJ-18 | Body larger than 1 MiB | 413; no unbounded allocation |
| PRJ-19 | Invalid MAC with nonce N; then valid MAC with N | Valid-MAC request is **not** blocked by pre-claimed N |
| PRJ-20 | Same nonce N from Client A and Client B | Independent under verified-client scope |
| PRJ-21 | Same nonce N under K1 and K2 of Client A | Second rejected under client scope |
| PRJ-22 | 24 concurrent reservations for same client/nonce | Exact one reservation succeeds |
| PRJ-23 | Two app processes, identical signed request | At most one authn PASS per consistency guarantee |
| PRJ-24 | Nonce store timeout/unavailable | 503/fail closed; controller not invoked |
| PRJ-25 | Redis key lost before timestamp expires | Test flags violation; fix TTL/eviction |
| PRJ-26 | Unknown/revoked key | 401, no key fallback |
| PRJ-27 | Revoked client despite `ACTIVE` key | Rejected at client-level gate |
| PRJ-28 | Valid HMAC lacking `TRANSFER_CREATE` | **403**, transfer not created |
| PRJ-29 | Valid HMAC accessing another tenant | 403/404 per resource policy |
| PRJ-30 | HTTP/2 lowercase security headers | Contract still works on canonical names |
| PRJ-31 | Gateway rewrites signed path/body | Rejected or verified at trusted target; never disable signing |
| PRJ-32 | Gateway retries signed POST | Replay blocked; no duplicate side effects |
| PRJ-33 | Client retries logical operation with fresh nonce | Idempotency returns original outcome, no duplicate |
| PRJ-34 | Two verifiers both reserve for one request | Test catches architectural double reservation |
| PRJ-35 | Client disconnects after Redis reserve | Never delete nonce to permit old request replay |
| PRJ-36 | Logs/metrics checked with sentinel nonce/secret | Redaction PASS, zero leakage |
| PRJ-37 | Misconfigured Spring Security chain matcher/`permitAll` | Test proves protected routes cannot be bypassed |
| PRJ-38 | Redis failover/eviction in staging | Accurately assess consistency guarantees without overclaiming |

**Result verification:** A `401` alone is insufficient to mark a security test PASS. For instance, PRJ-02 passes only if the first request truly authenticated and reserved the nonce while the second failed with `NONCE_REPLAY`; PRJ-26 must fail due to key policy rather than an expired timestamp; PRJ-28 must have a valid HMAC and prove `AuthorizationFilter` denied access.

## 20. Submission Guide and Self-Evaluation

### 20.1. Recommended Submission Package

Learners may submit:

1. **Lab project README:** Threat model, HMAC wire contract, signed fields, nonce scope, timestamp window, TTL derivation, and assumptions.
2. **Source code:** Client signer, canonicalizer, timestamp validator, Redis nonce store, Spring MVC filter, demo API, and configuration.
3. **Known-answer vectors:** Test key, expected canonical bytes, SHA-256 body digest, and independently verified expected HMAC.
4. **Unit test report:** Freshness boundaries, canonical timestamp/nonce binding, strict parser, and key states.
5. **Integration test report:** Redis `SET NX PX`, first request vs. replay, body replay wrapper, 401/403/503, and business side effects.
6. **Distributed test evidence:** Topology of two app instances, shared nonce store, request IDs, and at-most-one pass results.
7. **Gateway compatibility evidence:** Path/header/body profile, HTTP/1.1 and HTTP/2 if supported, trust boundaries.
8. **Operational checklist:** Monitoring reason codes, Redis outage, clock skew, key revocation/rotation, quotas, and privacy.

Never include **real secrets, live signatures, raw production nonces, or real tenant data** in submissions.

### 20.2. Self-Evaluation Rubric

| Criterion | Suggested Weight | Passing Bar |
| --- | ---: | --- |
| Canonical request and signed timestamp/nonce | 20% | Consistent bytes, tampering fails MAC |
| Timestamp freshness and boundary tests | 15% | Injectable `Clock`, old/future rejected, explainable TTL |
| Redis nonce atomicity and fault handling | 25% | `SET NX` + TTL, multi-instance, fail closed |
| Spring Security authentication/authorization | 15% | No bypass, accurate 401/403/503, zero erroneous side effects |
| Client signer and gateway compatibility | 10% | CSPRNG nonces, exact body bytes, proxy/HTTP contract |
| Security/operations evidence | 15% | Redaction, telemetry, key lifecycle, runbook, tests |

Total **100%**; atomic replay prevention, signature binding, and fail-closed behavior are **mandatory** and cannot be offset by documentation scores.

### 20.3. Optional Extensions for Extra Challenge

- Add signed `Idempotency-Key`, enforce a unique constraint on `verifiedClientRef` + operation key, and test retries after lost responses.
- Add K1/K2 key rotation, proving nonce uniqueness **per client** rather than per key ID.
- Run a real HTTP/2→HTTP/1.1 gateway and compare canonical targets across rewrites.
- Add `Testcontainers`/CI integration launching two app processes with isolated Redis.
- Test Redis failover in staging and document **cases where absolute guarantees cannot hold**.
- Build a dashboard distinguishing `SIGNATURE_INVALID`, `TIMESTAMP_OUT_OF_WINDOW`, `NONCE_REPLAY`, and `NONCE_STORE_UNAVAILABLE`.
- Port the MVC solution to WebFlux with `ReactiveSecurityContextHolder`, non-blocking Redis, and proper body lifecycle management.

## 21. Anti-Patterns to Avoid in Your Solution

| Anti-pattern | Why It Is Wrong | Replace With |
| --- | --- | --- |
| Nonce excluded from HMAC | Attacker swaps nonce while keeping old MAC | Sign both nonce and timestamp with method/path/body |
| Timestamp only, no nonce | Unlimited replays within window | Atomic nonce reservation |
| Nonce only, no expiry | Unbounded store growth or premature eviction | Timestamp window + proven TTL |
| `get` then `set` in Redis | Check-then-act race condition | Atomic `SET NX PX` |
| Per-node in-memory nonce map | Multi-instance replay | Shared consistency domain |
| Scope nonce by `keyId` under per-client policy | Nonce reuse across key rotation | Stable `verifiedClientRef` namespace |
| Reserve nonce before MAC verification | Attacker pre-claims valid client's nonce | Verify MAC first, then reserve |
| On Redis timeout, "allow through to keep uptime" | Fail-open opens replay window | Fail closed / 503 |
| Delete nonce when controller returns 500 | Old signed request becomes replayable | Keep nonce; use separate business idempotency |
| Short-circuit loop MAC comparison | Timing leaks | Appropriate constant-time byte comparison |
| `LocalDateTime.now()` without timezone | Unclear UTC/clock skew | `Clock` + UTC `Instant` |
| Counter/timestamp-only nonce generation | Collisions, predictability, or reset bugs | High-entropy CSPRNG |
| Hash JSON after deserialize/serialize | Body bytes can change | Hash raw body bytes |
| Trust client-sent `X-Original-URI` | Canonical target spoofing | Trusted ingress rewrite contract |
| Log signatures/nonces | Credential or sensitive data leak | Redacted reason codes, opaque IDs |
| Treat valid HMAC as permission for all routes | BOLA/cross-tenant access | Separate registry-backed authorization |

## 22. Final Project Checklist

1. **Fixed signing contract:** Method, raw target/query, signed Content-Type, key ID, timestamp, nonce, and SHA-256 raw body digest.
2. **Timestamp/nonce inside canonical bytes:** Impossible to alter either while keeping the old MAC.
3. **Whole-second UTC timestamps:** Strict parsing and injectable `Clock` to test both boundaries.
4. **Published time window:** `maxPast`, `maxFuture`; never auto-widened on client errors.
5. **High-entropy nonces:** 16-byte `SecureRandom`, 32 lowercase hex chars, format/length bounded.
6. **Trusted scope:** Verified `clientRef` from key registry post-MAC, never raw caller headers.
7. **Atomic reservation:** `SET NX` with TTL; no `exists` + `insert`, never delete nonces after business failure.
8. **Proven TTL:** Covers full freshness window plus safety margin; eviction/failover tested.
9. **Multi-instance protection:** All verifiers share one nonce consistency domain, no node-local fallback.
10. **Fail closed:** Redis/key registry errors never create `Authentication`; map dependency failures separately from credential failures.
11. **Proper filter order:** HMAC/freshness/nonce before controller; `Authentication` built from trusted metadata.
12. **Separate authorization:** `TRANSFER_CREATE`, tenant/resource ownership; 403 distinct from 401.
13. **Verified body equals processed body:** Bounded wrapper, no JSON re-serialization.
14. **Proxy coverage:** URI rewrites, HTTP versions, duplicate headers, and trusted identity assertions tested.
15. **No double reservation:** Gateway/backend clearly designate one authoritative nonce consumer.
16. **Baseline test:** First attempt authenticates, repeat of exact same signed request fails `NONCE_REPLAY`.
17. **Key rotation test:** Same nonce cannot be revived under a new key version of the same client.
18. **Client retry test:** New request uses new nonce; business idempotency avoids duplicate side effects.
19. **Secure telemetry:** Finite reason codes, no raw shared secrets/signatures/nonces/bodies.
20. **Operational evidence:** Clock/Redis monitoring, cleanup, failover, and rollbacks that never lower security standards.

**Hands-on conclusion:** Adding timestamp and nonce to HMAC is not merely appending two headers. You must **sign both values inside canonical bytes, verify the time window against the server clock, consume nonces atomically across all verifiers, never fail open on store errors, and enforce business authorization independently**. A passing submission reproduces valid requests, sequential replays, multi-instance concurrent replays, Redis outages, key rotation, and business retries—while proving **rejected requests trigger zero business side effects**. That is the line between an HMAC demo that "produces a valid signature" and an HTTP authentication system with verified replay protection.
