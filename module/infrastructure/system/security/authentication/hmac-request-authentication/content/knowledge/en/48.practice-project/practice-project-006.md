# Hands-on Project: Adding Replay Protection for HMAC-Authenticated HTTP Requests

## 1. Problem Statement and Required Deliverables

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, client and server use a **shared secret** to generate and verify an HMAC over a **canonical request**. Signed components may include HTTP method, URI, headers, and/or body per the contract. Requests with valid signatures authenticate, yet **a valid signature does not automatically prevent replay**: an observer can resend the exact captured bytes while the signature remains valid.

The **Hands-On Project** chapter tasks learners with adding a **replay protection** layer to an existing HMAC pipeline. The **Adding replay protection** project spans specification, data design, Java 17/Spring Security implementation, multi-instance concurrency testing, and operational runbooks. The goal is an HTTP API that permits only the **first use of a valid nonce within the verified scope**, while preserving all other guarantees: key rotation, canonical request binding across gateways/proxies, separation of authentication/authorization, and zero business execution upon rejection.

**Required project outcomes:**

1. The client generates a **cryptographically strong random nonce**, sends it with a timestamp, and includes both in the signed data.
2. The server validates timestamp format and range, yet **never issues `Authentication`** before MAC verification succeeds.
3. The nonce is **claimed atomically** in a store shared across replicas, strictly **after a valid MAC**.
4. Replays of the same nonce within the applicable scope are rejected; nonce store errors **fail closed**.
5. Positive, negative, race-condition, key rotation, key/tenant scoping, TTL, and gateway tests are included.
6. Evidence proves rejected requests **cause zero side effects**; anti-replay is not conflated with idempotency.

> **Work boundary:** Code here is a practical blueprint targeting Java 17, Spring Boot/Spring Security, and Redis. HTTP/security adapter interfaces must be wired into the learner's project. This is not a pre-deployed service, nor does it replace testing Redis failover, proxy configurations, and specific Spring versions in a real environment.

## 2. Attack Model: Why Is a Valid HMAC Still Not Enough?

Suppose the client sends:

~~~http
POST /public/v1/orders?mode=preview HTTP/1.1
Host: api.example.test
X-Key-Id: client-fixture-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AQIDBAUGBwgJCgsMDQ4PEA
X-Signature: D4TD+lq81gzVZKX8seubN7V+83JGXgMTsftMsYEMxGQ=
Content-Type: application/json

{"amount":125000}
~~~

This is a **synthetic** request with a dummy credential for illustration, not production data. An attacker who does not know the shared secret can still copy the **entire request**, including signature, timestamp, and nonce. If the server only recomputes the HMAC, the second request remains cryptographically valid.

Replay can cause:

- Duplicate order creation, money transfers, emails, or privilege grants.
- Abnormal surges in downstream API, queue, and database invocations.
- Exploitation of retries across regions or instances that do not share state.
- Reuse of valid credentials without possessing the secret.

**Timestamps** only narrow the replay window; **nonces** block reuse within that window. **Idempotency keys** handle logical business retries even when requests are re-signed with fresh timestamps and nonces. These three controls complement rather than replace one another.

### 2.1. Four Cases to Distinguish

| Case | HMAC | Timestamp | Nonce | Expected Outcome |
|---|---|---|---|---|
| Fresh request conforming to contract | Valid | Within window | Unused | Proceed to authentication/authorization |
| Exact replay of an already-succeeded request | Valid | Still within window | Claimed | **Reject as replay** |
| Old request outside window, nonce absent | Valid | Expired | Unused | **Reject on freshness** |
| Forged MAC paired with a real request's nonce | Invalid | Possibly valid | Possibly unused | **Reject MAC; do not claim nonce** |

The last case is especially critical. If the server records the nonce in Redis **before** verifying the HMAC, an attacker can pre-claim other clients' nonces and cause denial-of-service without knowing the secret.

## 3. Freezing the Signed Request Contract

There is no single default canonical HTTP HMAC format across all APIs. This lab assumes profile `HMAC-V1`, signing eight lines joined by **LF (0x0A)**, UTF-8 encoded, **with no trailing LF**:

~~~text
HMAC-V1
<UPPERCASE_METHOD>
<TRUSTED_PUBLIC_RAW_PATH>
<TRUSTED_PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE_BASE64URL_NO_PADDING>
<LOWERCASE_HEX_SHA256_OF_EXACT_BODY_BYTES>
~~~

Then:

~~~text
bodyDigest = lowercaseHex(SHA256(exactBodyBytes))
canonicalBytes = UTF8(joinWithLF(theEightFields))
macBytes = HMAC-SHA256(secretBytes, canonicalBytes)
signatureHeader = standardBase64WithPadding(macBytes)
~~~

Illustrative profile specifications:

| Component | Format | Mandatory Checks |
|---|---|---|
| `X-Key-Id` | ASCII token, bounded length | Exact one header; lookup is only a hint, not an identity |
| `X-Timestamp` | Canonical UTC `Instant.toString()`, e.g., `2026-11-28T10:00:00Z` | Signed, strict parse, validated against server clock |
| `X-Nonce` | **16 random bytes** → **22-char** Base64URL, no `=` | Signed, canonical decode/re-encode check; client uniqueness |
| `X-Signature` | Standard padded Base64, full 32-byte HMAC-SHA256 | Decode/length/canonical check per profile; byte-wise compare |
| URI | Trusted public raw path/query | Ignore client-spoofed forwarded headers |
| Body | Exact signed bytes | Size-bounded; never JSON-parse and re-serialize |

The value `AQIDBAUGBwgJCgsMDQ4PEA` in the example is a **fixed testing nonce**, not random enough for real requests. In production, every request must generate a fresh nonce using a CSPRNG.

**Nonce and timestamp are signed fields.** If a client resends a request with a new nonce while keeping the old signature, the MAC must fail. If signer and verifier omit timestamp/nonce from the canonical string, anti-replay has no trust boundary.

## 4. Golden Vector to Verify the Signer Before Adding the Nonce Store

To isolate faults, confirm the sample request produces the right HMAC **before** writing Redis logic. This vector uses a dummy secret:

~~~yaml
profile: HMAC-V1
algorithm: HmacSHA256
method: POST
public_raw_path: /public/v1/orders
public_raw_query: mode=preview
key_id: client-fixture-v1
timestamp: "2026-11-28T10:00:00Z"
nonce: AQIDBAUGBwgJCgsMDQ4PEA
body_utf8_no_trailing_newline: '{"amount":125000}'
body_bytes: 17
body_sha256_lowerhex: d54eaa73c7311358ffca8cc4b09475974cd2b0384840fefd75d8b4bde639fb85
secret_utf8_only_for_testing: test-replay-secret-for-fixture
canonical_utf8_bytes: 170
expected_signature_base64: D4TD+lq81gzVZKX8seubN7V+83JGXgMTsftMsYEMxGQ=
~~~

**Canonical text:**

~~~text
HMAC-V1
POST
/public/v1/orders
mode=preview
client-fixture-v1
2026-11-28T10:00:00Z
AQIDBAUGBwgJCgsMDQ4PEA
d54eaa73c7311358ffca8cc4b09475974cd2b0384840fefd75d8b4bde639fb85
~~~

The canonical string contains **exact 170 UTF-8 bytes**; the newline after the final code-fence line is **not part** of the signed message.

When running tests, pin the literal golden vector as an **independent expected value**, never generating expected values using the signer under test. For cross-language verification, run the same vector through independent Java, Go, or JavaScript SDKs.

## 5. Pipeline Design: Where Should the Nonce Be Claimed?

~~~mermaid
flowchart TD
    A[HTTP request arrives at ingress] --> B[Size limits, parse singleton headers, route policy]
    B --> C[Trusted public method/path/query + exact body]
    C --> D[Resolve key record + key/profile state]
    D --> E[Recompute canonical + verify HMAC]
    E -->|Bad MAC| X[401; do not claim nonce]
    E -->|Valid MAC| F[Validate signed timestamp freshness]
    F -->|Expired/future/malformed| X
    F -->|Valid| G[Atomic claim nonce in shared Redis]
    G -->|Key already exists| R[401 replay; no handler]
    G -->|Store unavailable| U[503 fail closed; no handler]
    G -->|Claim succeeded| H[Build Authentication from verified key record]
    H --> I{Authorization}
    I -->|403 insufficient permissions| J[403; no handler]
    I -->|Authorized| K[Handler + business idempotency]
~~~

**Critical invariant:**

~~~text
If the business handler executes:
  MAC was valid
  AND key/profile is currently allowed by the server
  AND timestamp was within the window
  AND nonce was claimed atomically
  AND principal holds required permissions on the effective resource.
~~~

Syntax and timestamps may be checked earlier to shed garbage traffic, but **never let an unauthenticated request's nonce block a legitimate request**, and never construct a principal solely from `X-Key-Id`.

**Authorization placement:** in this illustrative pipeline, the nonce is claimed **before** authorization checks. Thus a validly signed request lacking permissions consumes its nonce and receives `403`. These semantics are valid when documented; retries must use a new nonce but **cannot fix missing permissions**. Never roll back a nonce claim just because downstream returned `403` or `500`.

## 6. Designing Timestamp Window and TTL with Proof

Suppose the server accepts timestamps `T` within a symmetric window:

\[
now-W \le T \le now+W
\]

with `W = 300 s` (5 minutes). Both endpoints are inclusive under the **example contract**.

### 6.1. Which Timestamps Are Accepted?

Assuming the server clock is `2026-11-28T10:00:00Z`:

| Signed Timestamp | Freshness Result |
|---|---|
| `09:54:59Z` | Expired, rejected |
| `09:55:00Z` | Exact past boundary, accepted |
| `10:00:00Z` | Accepted |
| `10:05:00Z` | Exact future boundary, accepted |
| `10:05:01Z` | Too far in future, rejected |

In practice, window sizing balances real clock skew, network latency, and replay exposure. Never automatically widen the window merely to reduce `401`s.

### 6.2. Why `TTL = W` Is Not Necessarily Enough

A request stamped `T` can be accepted **at earliest** when server time is `T-W`, and remains valid until `T+W`. The span between those two instants is **2W**.

Example:

~~~text
T                = 10:00:00 UTC
First accepted   = 09:55:00 UTC
Last acceptable  = 10:05:00 UTC
Window           = ±5 minutes
Potential reuse interval = 10 minutes
~~~

If the nonce is stored for only 5 minutes from first acceptance, its TTL expires at 10:00 while the signature stays valid for another 5 minutes. An attacker could replay it once the entry disappears.

**Safe strategies:**

1. Use a fixed TTL of at least **`2W + safety margin`** for straightforward analysis; or
2. Compute the TTL from the **actual expiration instant of the timestamp**:

~~~text
lastAcceptableTime = signedTimestamp + W
ttl = lastAcceptableTime - now + storageSlack
~~~

With option 2, the nonce persists past the latest instant the request can still be accepted. `storageSlack` is a safety margin covering clock skew, latency, TTL precision, and replication; it must be tuned to real operations and data lifetimes. The lab uses 2 seconds purely as an example, **not** a production default.

### 6.3. Clock Skew Between Replicas

If replica A accepts a timestamp near the early edge while replica B accepts near the late edge due to clock skew, the TTL must also absorb the permitted skew. Nodes must synchronize time, monitor NTP/clock drift, and reject/fail closed whenever time cannot be trusted.

TTL cannot fix **nonce store data loss or premature eviction**. If a Redis restart or failover loses a claimed entry while the signature is still valid, replays may succeed. Configure persistence, replication, and eviction policies accordingly, or stop accepting requests when replay state cannot be guaranteed.

## 7. Client: Generating Nonces Properly

For a profile using 128-bit random nonces, Java 17 can generate 16 bytes via `SecureRandom` and send them in a header as unpadded Base64URL:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class HmacNonceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private HmacNonceGenerator() {}

    public static String freshNonce() {
        byte[] nonceBytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(nonceBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(nonceBytes); // 22 ASCII chars
    }
}
~~~

**Never use** a timestamp alone, non-cryptographic `Random`, an auto-incrementing ID, a UUID generated without contract-grade entropy, or a hard-coded `"nonce-1"` in real clients. `UUID.randomUUID()` uses a CSPRNG in standard Java runtimes, though unpadded Base64URL of 16 random bytes has a simpler format to validate in this example.

The server cannot prove a client-generated nonce has sufficient entropy from 22 characters alone. Ensure official SDKs generate nonces properly, publish test vectors, and apply rate limits; never treat "regex passes" as proof of randomness.

**Client-side sequence:**

~~~text
1. Prepare exact method, public URI/query, body bytes.
2. Obtain timestamp from UTC clock, fresh nonce from CSPRNG.
3. Build canonical request including timestamp + nonce.
4. Compute HMAC with secret of active key ID/profile.
5. Send exact signed bytes/headers; never re-serialize body.
6. On retry, generate fresh timestamp/nonce and re-sign entire request.
7. For writes, preserve business idempotency key per contract.
~~~

A pre-signed request whose header nonce is altered without re-signing will fail MAC verification; this is the intended behavior.

## 8. Backend: Decoupling Replay Policy from Storage

To simplify testing and Redis substitution, define a minimal interface:

~~~java
import java.time.Duration;

public interface NonceClaimStore {
    /**
     * @return true if first claim succeeds, false if already exists.
     * @throws RuntimeException if store cannot confirm atomic claim.
     */
    boolean claimOnce(
            String verifiedClientId,
            String nonce,
            Duration ttl);
}
~~~

**Input precondition:** `verifiedClientId` is the server-side identity after HMAC verification; it must never come directly from unverified tenant/role headers. If client IDs are unique only within a tenant, scope must include the **verified tenant identity**. The interface intentionally does not expose separate "check then insert" methods, as that invites race conditions.

### 8.1. Redis Implementation Using SET NX PX

With Spring Data Redis, an illustrative implementation:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisNonceClaimStore implements NonceClaimStore {
    private final StringRedisTemplate redis;

    public RedisNonceClaimStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static String replayKey(String clientId, String nonce) {
        // Length-prefix avoids ambiguity when joining clientId and nonce.
        String material =
                clientId.length() + ":" + clientId + ":" + nonce;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(material.getBytes(StandardCharsets.UTF_8));
            return "hmac:nonce:v1:" + HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossibleOnNormalJdk) {
            throw new IllegalStateException(
                    "Required SHA-256 unavailable",
                    impossibleOnNormalJdk);
        }
    }

    @Override
    public boolean claimOnce(
            String verifiedClientId, String nonce, Duration ttl) {
        if (ttl == null || ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        String key = replayKey(verifiedClientId, nonce);
        // Spring Data Redis: SET key value NX PX using Duration.
        Boolean created = redis.opsForValue()
                .setIfAbsent(key, "1", ttl);
        if (created == null) {
            throw new IllegalStateException(
                    "Nonce claim outcome unavailable");
        }
        return created;
    }
}
~~~

**Atomicity:** Redis checks absence and sets key + TTL as **a single command**; never write `exists()` followed by `set()`. The Redis store **must be shared** across all replicas serving traffic for that identity.

Equivalent Redis CLI example:

~~~text
SET hmac:nonce:v1:<sha256-of-scope-and-nonce> 1 NX PX 602000
~~~

The figure `602000 ms` illustrates `2×300s + 2s`; the next section's code calculates TTL dynamically from the timestamp. **Never store raw secrets or entire requests in Redis keys.** Hashing the verified scope and nonce yields fixed-length keys, reduces exposure, and bounds key size; never use unverified `X-Key-Id` as a tenant namespace.

**Failover warning:** a `SET` succeeding on an old primary yet un-replicated before failover can be lost under asynchronous Redis replication. When strict replay protection is required across failovers, evaluate consistency/durability, topology, fencing/replication acknowledgements, and fail-closed designs; `SET NX PX` alone does not guarantee exactly-once execution across all disasters.

### 8.2. TTL, Memory Eviction, and Namespace Policy

Configure Redis memory headroom and an eviction policy that prevents nonce keys from being dropped while timestamps remain valid. If Redis memory pressure evicts replay entries, old requests may be accepted again. Monitor memory, quotas, eviction counters, TTLs, and error rates; alert whenever state retention is at risk.

When changing key formats (`hmac:nonce:v1:...` → `v2`), **do not drop the old namespace** while previously signed requests remain valid. Any change in nonce encoding also requires testing equivalent forms so duplicate detection cannot diverge.

## 9. Java 17: ReplayGuard Checking Timestamp Then Claiming

The code below separates time logic from Redis so it can be unit-tested with `Clock.fixed`.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.regex.Pattern;

public final class ReplayGuard {
    private static final Pattern NONCE_TOKEN =
            Pattern.compile("[A-Za-z0-9_-]{22}");

    private final Clock clock;
    private final Duration window;
    private final Duration storageSlack;
    private final NonceClaimStore store;

    public static final class ReplayRejected extends RuntimeException {
        public ReplayRejected() {
            super("Invalid freshness or replay"); // generic public 401
        }
    }

    public ReplayGuard(
            Clock clock,
            Duration window,
            Duration storageSlack,
            NonceClaimStore store) {
        if (window.isNegative() || window.isZero()
                || storageSlack.isNegative() || storageSlack.isZero()) {
            throw new IllegalArgumentException("Invalid replay durations");
        }
        this.clock = clock;
        this.window = window;
        this.storageSlack = storageSlack;
        this.store = store;
    }

    public void assertFreshAndClaim(
            String verifiedClientId,
            String rawTimestamp,
            String rawNonce) {

        // Adapter already ensured singleton, length-bounded headers.
        Instant signedAt;
        try {
            signedAt = Instant.parse(rawTimestamp);
        } catch (DateTimeParseException | NullPointerException invalid) {
            throw new ReplayRejected();
        }
        // This profile requires canonical UTC Instant.toString() format.
        if (!signedAt.toString().equals(rawTimestamp)) {
            throw new ReplayRejected();
        }
        if (rawNonce == null
                || !NONCE_TOKEN.matcher(rawNonce).matches()) {
            throw new ReplayRejected();
        }
        byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(rawNonce);
        } catch (IllegalArgumentException malformed) {
            throw new ReplayRejected();
        }
        if (nonceBytes.length != 16
                || !Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(nonceBytes).equals(rawNonce)) {
            throw new ReplayRejected();
        }

        Instant now = clock.instant();
        if (signedAt.isBefore(now.minus(window))
                || signedAt.isAfter(now.plus(window))) {
            throw new ReplayRejected();
        }
        Duration ttl = Duration
                .between(now, signedAt.plus(window))
                .plus(storageSlack);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new ReplayRejected();
        }

        // Called only after MAC verification; false = replay.
        // If Redis throws/returns unknown: caller maps to 503,
        // NEVER convert exception into "true".
        if (!store.claimOnce(verifiedClientId, rawNonce, ttl)) {
            throw new ReplayRejected();
        }
    }
}
~~~

**Intentional limitations:**

- `window` and `storageSlack` come from **trusted configuration**, never from HTTP headers. Lab example: 300s and 2s.
- `verifiedClientId` must never be `null` in real invocations; the adapter must require a verified key record/principal beforehand.
- Strict timestamp parsing and canonical string matching belong to **this profile**; profiles using epoch seconds, other precisions, or offsets need dedicated parsers and vectors.
- `ReplayRejected` represents only credential/freshness rejection (usually 401); Redis errors must be classified as **unavailable** and return 503 via the Spring Security/HTTP error handler.
- Time checks should run close to reservation. If requests sit in a long queue, do not rely on a stale timestamp check performed much earlier.
- Across multiple nodes, add operational margin and verify against real latency and skew; the lab's 2 seconds is not sufficient proof for production.

### 9.1. Why Scope Nonces by Client Instead of Key ID?

During key rotation, one client may sign with both K1 and K2. If the anti-replay namespace is only `keyId + nonce`, the same nonce could pass under both keys. When policy requires nonce uniqueness per **client identity**, scoping by verified client protects across key versions.

However, if the system lets one client run multiple independent applications/tenants, an appropriate scope might be `verifiedTenantId + verifiedClientId + nonce` or another server-owned identity. **Never accidentally use a single global namespace for all clients**, allowing colliding nonces from two different partners to block each other.

Nonce scoping addresses **nonce reuse**, not two distinct-nonce requests executing the same payment; the business layer still needs idempotency.

## 10. Integrating into Spring Security: Right Order and Right Errors

An authentication service can orchestrate as follows:

~~~java
// Integration pseudocode: interfaces and HTTP adapter supplied by project.
public VerifiedPrincipal authenticate(SignedHttpRequest request) {
    validateSingletonAndBoundedHeaders(request);
    validateProtectedRouteAndBodySize(request);

    KeyRecord key = keyRepository.resolve(request.keyId());
    // Unknown/revoked/expired/profile disallowed -> 401.
    // Store unavailable -> 503; never treat timeout as NOT_FOUND.

    byte[] exactBody = request.exactBodyBytes();
    String canonical = canonicalizer.forTrustedPublicTarget(
            request, exactBody);
    if (!hmacVerifier.matches(
            key.secretBytes(), canonical, request.signature())) {
        throw genericUnauthorized();
    }

    // Client identity now rests on the verified key.
    replayGuard.assertFreshAndClaim(
            key.verifiedClientId(),
            request.timestamp(),
            request.nonce());

    return principalFactory.fromVerifiedKey(key);
}
~~~

**This is pseudocode**, not a complete class with imports. `SignedHttpRequest` must preserve raw canonical fields and exact body bytes. If the API signs additional headers, add them to the canonicalizer; never sign only path/body while dropping other contract fields.

### 10.1. Spring MVC/Servlet

Integrate via `OncePerRequestFilter` or `AuthenticationProvider` depending on architecture. On authentication success, populate `SecurityContext` with `Authentication` and continue the filter chain. On failure, invoke `AuthenticationEntryPoint`; never let handlers execute before `replayGuard` finishes.

A common pitfall: the HMAC filter reads `ServletInputStream` to hash the body and leaves nothing for the controller to read. `ContentCachingRequestWrapper` by default **does not provide stream replay** once the filter has already consumed it. Use bounded body buffering/replay or an appropriate streaming digest mechanism.

### 10.2. Spring WebFlux

`ServerWebExchange` and `Flux<DataBuffer>` require asynchronous processing. With reactive Redis, use `ReactiveStringRedisTemplate` or a reactive client supporting NX + TTL; **never block the event loop** with `StringRedisTemplate`/`.block()`. When consuming the body, manage pooled buffers properly and decorate the request so downstream reads the exact signed bytes.

In both stacks, **every protected route** must pass through the HMAC verifier and `replayGuard`; never let path aliases, gateway rewrites, or multiple security chains introduce a `permitAll` fallback.

### 10.3. 401, 403, and 503

| Condition | Illustrative HTTP | Rule |
|---|---|---|
| MAC mismatch, unknown/revoked key | **401** | Invalid credential; do not expose key existence |
| Out-of-window timestamp or nonce replay | **401** | Do not run handler, do not disclose nonce state |
| Malformed timestamp/nonce header | **400/401** per contract | Reject before side effects |
| Valid HMAC lacking authority/tenant access | **403** | Authentication succeeded, authorization failed |
| Redis/nonce store/key store unavailable | **503** | Cannot verify safely; fail closed |
| Oversized request body | **413** | Do not buffer unboundedly |

401 responses should include a `WWW-Authenticate` challenge matching the API's scheme. Never tell callers "nonce N for client A already exists", nor expose secrets, expected MACs, or sensitive canonical bytes.

## 11. Unit Tests with `Clock.fixed` and Fake Atomic Store

Before wiring Redis, use a fake store **for single-JVM tests**:

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeNonceClaimStore implements NonceClaimStore {
    private final Set<String> used = ConcurrentHashMap.newKeySet();
    private volatile boolean unavailable;

    @Override
    public boolean claimOnce(String clientId, String nonce, Duration ttl) {
        if (unavailable) {
            throw new IllegalStateException("NONCE_STORE_UNAVAILABLE");
        }
        return used.add(clientId.length() + ":" + clientId + ":" + nonce);
    }

    public void unavailable(boolean value) {
        this.unavailable = value;
    }

    public void reset() {
        used.clear();
        unavailable = false;
    }
}
~~~

This fake guarantees atomic claiming within one JVM via `ConcurrentHashMap.newKeySet().add(...)`, yet **does not expire by TTL** and does not prove multi-replica Redis/failover behavior. Test TTL and faults separately against a real backend or time-controlled expiry store.

### 11.1. Testing Fresh Requests, Replay, and Store Errors

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ReplayGuardTest {
    private FakeNonceClaimStore store;
    private ReplayGuard guard;
    private static final String T = "2026-11-28T10:00:00Z";
    private static final String N = "AQIDBAUGBwgJCgsMDQ4PEA";

    @BeforeEach
    void setup() {
        store = new FakeNonceClaimStore();
        guard = new ReplayGuard(
                Clock.fixed(Instant.parse(T), ZoneOffset.UTC),
                Duration.ofSeconds(300),
                Duration.ofSeconds(2),
                store);
    }

    @Test
    void firstUseSucceedsButSecondUseFails() {
        assertDoesNotThrow(
                () -> guard.assertFreshAndClaim("client-a", T, N));
        assertThrows(ReplayGuard.ReplayRejected.class,
                () -> guard.assertFreshAndClaim("client-a", T, N));
    }

    @Test
    void sameNonceOnAnotherVerifiedClientIsIndependent() {
        guard.assertFreshAndClaim("client-a", T, N);
        assertDoesNotThrow(
                () -> guard.assertFreshAndClaim("client-b", T, N));
    }

    @Test
    void expiredTimestampIsRejected() {
        assertThrows(ReplayGuard.ReplayRejected.class,
                () -> guard.assertFreshAndClaim(
                        "client-a", "2026-11-28T09:54:59Z", N));
    }

    @Test
    void futureTimestampIsRejected() {
        assertThrows(ReplayGuard.ReplayRejected.class,
                () -> guard.assertFreshAndClaim(
                        "client-a", "2026-11-28T10:05:01Z", N));
    }

    @Test
    void storeFailureMustNotBeTreatedAsSuccess() {
        store.unavailable(true);
        assertThrows(IllegalStateException.class,
                () -> guard.assertFreshAndClaim("client-a", T, N));
        // HTTP adapter must map store failure -> 503, not 2xx.
    }

    @Test
    void malformedNonceIsRejected() {
        assertThrows(ReplayGuard.ReplayRejected.class,
                () -> guard.assertFreshAndClaim(
                        "client-a", T, "nonce-001"));
    }
}
~~~

These tests pin the clock **on the server verifier**, not only in signer tests. Never use `Thread.sleep` to wait 5 minutes; test boundaries by injecting clocks or advancing fixture time.

### 11.2. Testing Both Freshness Boundaries

~~~java
@Test
void exactWindowBoundariesAreAccepted() {
    // Placed inside ReplayGuardTest, using two distinct nonces.
    String nonceA = "AQIDBAUGBwgJCgsMDQ4PEA";
    String nonceB = "ERITFBUWFxgZGhscHR4fIA";
    assertDoesNotThrow(() -> guard.assertFreshAndClaim(
            "client-a", "2026-11-28T09:55:00Z", nonceA));
    assertDoesNotThrow(() -> guard.assertFreshAndClaim(
            "client-a", "2026-11-28T10:05:00Z", nonceB));
}
~~~

In production, nonce standards cover character set, length, and generation method; these two strings are format-test fixtures. This test does not prove cross-replica skew tolerances, but it protects the **inclusive boundary** semantics of the illustrative policy.

## 12. Race Conditions: How to Prove Only One Claim Succeeds

A common bug:

~~~text
if (redis.get(key) == null) {
    redis.set(key, "1");
    allowRequest();
}
~~~

When two requests arrive in parallel:

~~~text
Replica A: GET nonce -> missing
Replica B: GET nonce -> missing
Replica A: SET nonce -> success
Replica B: SET nonce -> success
Both business handlers run!  # replay bug
~~~

The correct operation is an **atomic compare-and-set like Redis `SET NX PX`**. Tests must fire two requests with identical signature/nonce concurrently, not run request 1 then request 2 sequentially and call it a race test.

### 12.1. JUnit Concurrency Test for the Fake Atomic Store

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class NonceClaimConcurrencyTest {
    @Test
    void twoThreadsCannotClaimSameNonceTwice() throws Exception {
        FakeNonceClaimStore store = new FakeNonceClaimStore();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            java.util.concurrent.Callable<Boolean> attempt = () -> {
                start.await();
                return store.claimOnce(
                        "client-a", "AQIDBAUGBwgJCgsMDQ4PEA",
                        Duration.ofMinutes(10));
            };
            Future<Boolean> first = pool.submit(attempt);
            Future<Boolean> second = pool.submit(attempt);
            start.countDown();
            int successes =
                    (first.get() ? 1 : 0) + (second.get() ? 1 : 0);
            assertEquals(1, successes);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This tests the fake interface; it **does not test Redis or multiple pods**. For Testcontainers/Redis integration, spin up **one shared Redis**, two `ReplayGuard`s/two server contexts, send concurrent signed requests, and assert exact one nonce claim and at most one handler invocation.

### 12.2. Real Redis Integration Test

Scenario:

~~~text
Given:
  Real Redis in Testcontainers or staging
  2 application instances A/B, sharing nonce namespace
  active key, valid MAC, in-window timestamp
  unclaimed nonce N

When:
  concurrently send 2 identical requests through A and B

Then:
  exactly one claim succeeds
  at most one request reaches protected handler
  other request is rejected as replay
  nonce TTL > 0 and covers remaining accepted time
~~~

If **both** requests receive 401 due to bad MAC or expired timestamp, the test **does not PASS**; it failed to prove atomic replay protection. If both requests reach the handler, that is a **security failure**.

## 13. Testing Real TTLs and State-Loss Scenarios

Because the fake store does not expire keys, test backend TTL separately:

| Scenario | How to Test | Expected |
|---|---|---|
| Request at past edge `T=now-W` | Claim nonce with dynamic TTL | Entry remains present through slack |
| Request at future edge `T=now+W` | Claim nonce | TTL close to `2W+slack` |
| TTL expired **after** timestamp expired | Send replay with same signed T | Freshness rejects even after Redis key vanished |
| TTL lost **before** timestamp expired | Simulate early eviction | Test must FAIL/alert, never treat as replay-safe |
| Redis restart/failover | Run in staging, verify state persists | No replay accepted while still in window |
| Replica clock skew | Controlled clocks and shared Redis | Zero reuse gaps from overly short TTL |

An optimization may calculate TTL from `signedAt + window` plus margin, provided you test **Redis client precision** (ms vs. seconds) and timestamp granularity. Never use negative or zero TTLs, and never cache nonces in local maps when Redis disconnects to "maintain availability" across replicas.

**Note:** once time passes outside the window, requests with old timestamps must be rejected **even if Redis no longer holds the nonce entry**. Anti-replay combines **freshness + nonce**, not the TTL store alone.

## 14. Combining with Key Rotation and Signature Migration

Suppose a client holds keys K1 and K2 during rotation:

~~~text
K1 (active during overlap) -> verified client = partner-a
K2 (active during overlap) -> verified client = partner-a
                    |
                    v
          shared nonce scope = partner-a
~~~

Tests:

1. With K1, sign a request using nonce N; server accepts on first attempt.
2. With K2, sign a **cryptographically valid request** using the exact same N and an in-window timestamp.
3. When policy requires nonce uniqueness per verified client, K2's request must be blocked as replay, **never** returning 2xx a second time.
4. K1 revoked → requests signed with K1 must be rejected even with a valid MAC.
5. K2 active → new requests with different nonces still succeed.

If V1/V2 profiles use separate namespaces, evaluate **cross-version replay** and avoid unintentional nonce partitioning. Never fall back between algorithms: if a client is enforced as `v2-required`, V1 must be rejected even with a valid MAC and fresh nonce.

The key chosen from `X-Key-Id` is only a hint; principal/tenant/authorities must come from the **verified key record**. Never attach raw key IDs or nonces as high-cardinality metric labels.

## 15. Through a Gateway/Proxy: Valid Nonce Yet Broken Request

A gateway may alter paths, reorder queries, modify signed headers, or re-serialize bodies. If the verifier sees a different canonical form than the client, HMAC fails. Even worse, if the **verifier checks one URI while the router executes another**, that creates a route-confusion vulnerability.

**Real-ingress tests:**

- Client signs public method/path/query per contract and sends through gateway rewrite; valid requests still succeed.
- Modify signed path/query/header/body **after signing**, keeping MAC and a fresh nonce: request is rejected, and **nonce is not claimed** when policy claims post-MAC.
- Client sends spoofed `X-Original-URI`/`X-Forwarded-*`; gateway strips/overwrites metadata, and the service never treats spoofed headers as trusted signed targets.
- Encoded slashes `%2F`, dot segments `%2e`, double encoding `%252F`, and duplicate queries never bypass HMAC or authorization.
- Two replicas behind the gateway share the Redis nonce store; replay hitting the other replica is still rejected.

On Servlet, body capture must not starve the controller of the stream; on WebFlux, preserve exact bytes without blocking the event loop. Never work around mismatches by dropping path or body from the canonical string.

## 16. HTTP Contract Test: 401 Alone Does Not Prove Replay PASS

An integration test must observe:

~~~text
Request A: MAC valid, fresh timestamp, nonce N
    -> 2xx, exactly one handler execution

Request B: exact same request A (same MAC, N, T)
    -> 401 replay, zero additional handler executions

Request C: same client, fresh nonce N2, new signature
    -> 2xx if allowed, subject to business idempotency

Request D: bad MAC, nonce N3 not previously used
    -> 401, nonce N3 NOT claimed

Request E: valid MAC, principal lacks permission
    -> 403, zero protected handler executions

Request F: valid MAC, nonce store unavailable
    -> 503, zero protected handler executions
~~~

**D must not create a false positive:** if nonce N3 were claimed before MAC verification, an attacker could cause legitimate requests carrying N3 to be blocked. **E** may still claim the nonce per Section 5's design; this is valid when documented. **F** must fail closed, never returning 2xx by "skipping nonce checks if Redis is down".

### 16.1. MockMvc/WebTestClient Guidance

In Spring MVC, `MockMvc` tests the filter chain when security filters are enabled. In WebFlux, `WebTestClient` should run through the real `SecurityWebFilterChain`. Never use `@WithMockUser` to simulate HMAC authentication in **replay tests**; it can bypass the entire verifier.

A production-grade test suite should use a real HTTP client through ingress/proxy with business spy/DB assertions. On payment-creating endpoints, use **read-only fixtures or transactional tests** rather than creating real production transactions.

### 16.2. Separating 401s from MAC, Timestamp, and Replay

When testing altered path/body/query:

1. Generate a **fresh unclaimed nonce**.
2. Use a valid timestamp, active key, and right secret.
3. Sign the original request canonically.
4. Mutate only a single signed field on send.
5. Assert `401` **due to MAC mismatch** via internal audit reasons (never exposed in public responses).

When testing replay:

1. Send a valid request so it is **accepted and claimed**.
2. Resend the **exact signed request** while the timestamp remains in window.
3. Assert the internal rejection reason is replay and handler side effects did not increment.

If a replay test gets `401` because the test clock drifted past the window, the test never exercised the nonce store.

## 17. Observability and Operational Runbook

### 17.1. Metrics to Export

| Metric | Contents | Notes |
|---|---|---|
| `hmac_auth_total` | accepted/rejected/unavailable | Finite route templates and outcome enums |
| `hmac_replay_rejected_total` | Requests rejected due to duplicate nonce | Increment only when HMAC/freshness were valid |
| `hmac_timestamp_rejected_total` | Expired/future/malformed | Safe reason breakdown |
| `hmac_nonce_claim_duration_seconds` | p95/p99 Redis claim latency | Histogram; never tag nonce |
| `hmac_nonce_store_errors_total` | Timeout/unavailable/null result | Never lump into invalid credentials |
| `hmac_nonce_ttl_seconds` | Assigned/measured TTL in tests | Never log raw nonce keys |
| `hmac_key_lookup_total` | Found/not-found/unavailable | Never expose key existence externally |
| `hmac_authz_denied_total` | Valid MAC lacking permission | 403 and zero handler calls |

**Never use** raw nonces, signatures, body hashes, unverified key IDs, raw tenant headers, or full URLs/queries as metric labels. They may be sensitive and cause **cardinality explosions** under random attacker traffic.

### 17.2. Alerts and Safe Response

- Surge in replay rejections: inspect retries, SDK nonce reuse, and anomalous traffic; do not assume an attack succeeded.
- Surge in expired/future timestamps: check NTP, client clocks, and queue delays; never arbitrarily widen windows.
- Surge in Redis claim latency: inspect network, saturation, connection pools, and memory/evictions.
- Key/nonce store unavailable: **fail closed**; page on-call, never bypass HMAC/replay.
- Spike in `401`s right after gateway deploy: check canonical public URIs and signed headers; never silently alter the signing contract.
- If nonce keys were evicted or lost in failover: assess replay exposure, incident scope, and potentially duplicated transactions.

When suspecting replay caused side effects, investigate via **business transaction audits**, idempotency records, event IDs, DB writes, and protected downstream traces—not merely HTTP 2xx counts.

## 18. Implementation Bugs to Deliberately Inject to Prove Test Strength

| Bug Simulated in Staging | Consequence | Test That Must Catch It |
|---|---|---|
| `GET` then `SET`, non-atomic | Two replicas can both claim | Concurrency integration |
| Nonce claimed before MAC | Attacker pre-claims valid nonces | Invalid MAC must not increment claimed nonces |
| TTL equals `W` with `±W` timestamp | Replay after expiry while signature remains valid | TTL boundary |
| Pod-local nonce map | Replay against another pod succeeds | Multi-replica E2E |
| Catch Redis down and return `true` | Fail-open | Store-unavailable 503 |
| Nonce cache evicted early | Replay within window | Redis memory/failover test |
| Scoped by key ID during rotation | Cross-key reuse | K1/K2 same client + same nonce |
| Client uses sequential nonces | Predictable / collisions on restart | Client SDK contract tests |
| Nonce omitted from HMAC input | Attacker swaps nonce keeping MAC | Changed-nonce negative test |
| Timestamp omitted from HMAC input | Attacker alters freshness | Changed-timestamp negative test |
| 401 after handler invocation | Side effect before rejection | Handler/DB/event assertions |
| 403 treated as authn failure and skipped | Cross-resource access | Authorization test |
| Gateway trusts raw forwarded headers | Path/method confusion | Header spoofing E2E |
| Retry with different nonce creates 2 payments | Missing idempotency | Business idempotency test |

These are **mutation/fault tests in authorized environments**. Never inject these bugs into production to "see if they get exploited".

## 19. Environment-Specific Acceptance Matrix

| Test | Unit | Staging/Integration | Safe Production |
|---|---|---|---|
| Nonce generator format/uniqueness | Yes | Yes | Safe SDK telemetry |
| Golden HMAC+nonce vector | Yes | Yes | Synthetic signed probe |
| Timestamp boundary via fixed clock | Yes | Yes | Via clock/NTP health |
| Sequential first-use and replay | Yes | Yes via HTTP | Approved no-op probes only |
| Invalid MAC does not claim nonce | Yes | Yes | Bounded probe |
| Atomic Redis NX+TTL | Not proven by fake | **Real Redis mandatory** | Via metrics/health |
| Multi-replica same nonce | Fake threads | **Two replicas + shared Redis** | Never create real transactions |
| TTL/Redis eviction/failover | Modeled | **Staging fault injection** | Approved monitoring/chaos |
| Key rotation / cross-key replay | Yes | Yes | Scoped synthetic keys |
| Gateway/path/query/header mutation | Adapter tests | Real proxy | Approved spot-checks |
| Authn 401 vs. authz 403 | Yes | Real security chain | Synthetic restricted route |
| Store down → fail closed | Fake exception | Redis network fault | Never arbitrarily kill live Redis |
| Idempotency on new-nonce retry | Yes | Business integration | Never issue real writes |

**Never claim multi-replica replay protection based on unit tests using `ConcurrentHashMap`.** In-memory structures prove single-JVM atomicity only; Redis clusters/failover and network configurations are separate boundaries.

## 20. Hands-on Project Handover Checklist

### 20.1. Functional

- [ ] Client SDK generates 16-byte CSPRNG nonces → unpadded 22-character Base64URL.
- [ ] UTC timestamp and nonce are **signed fields** in the canonical request, not unsigned headers outside HMAC.
- [ ] Server parses strictly, enforces header length/duplicate limits, and validates active key/profile.
- [ ] Canonical method/path/query/body traverse the gateway without semantic drift.
- [ ] HMAC is verified **before claiming the nonce**; no `Authentication` created on bad MAC.
- [ ] Freshness window has explicit boundary policy, with injectable and synchronized server clock.
- [ ] Nonce scope rests on **verified identity**, supporting key rotation and multi-tenancy.
- [ ] Redis claim uses a **single atomic `NX + TTL` operation**, never check-then-set.
- [ ] TTL covers the full period a signature remains valid, including future-edge timestamps.
- [ ] Redis timeouts, nulls, or unexpected evictions never allow bypass; fail closed.
- [ ] Authentication and authorization are separate steps; `403` yields zero side effects.
- [ ] Business writes use dedicated idempotency rather than mistaking replay nonces for exactly-once delivery.

### 20.2. Testing and Operations

- [ ] Fixed golden vector covering MAC with timestamp and nonce.
- [ ] Unit tests for success/replay, timestamp boundaries, malformed nonces, and unavailable store.
- [ ] Test with invalid MAC and fresh nonce proves nonce **is not claimed before verification**.
- [ ] Concurrency tests on fake **and** real Redis across at least two instances.
- [ ] TTL/failover/eviction tests prove no replay gap while timestamps remain valid.
- [ ] Tests cover K1/K2 rotation, V1/V2 policies, and cross-version nonces where applicable.
- [ ] Gateway tests cover signed path/query/header/body and header spoofing.
- [ ] Every rejected request asserts **zero handler/DB write/event/downstream side effects**.
- [ ] Metrics use finite reason enums/route templates; logs never record secrets, nonces, signatures, or raw PII.
- [ ] Rollback/runbooks never delete nonce history, disable HMAC, or arbitrarily widen windows.
- [ ] Readiness/latency/`503` verified when nonce store goes down, plus safe recovery procedure.

## 21. Self-Assessment: Four Practical Scenarios

**Scenario A.** Window is ±5 minutes; Redis nonce TTL is only 5 minutes. A request with timestamp T arrives at T-5 minutes. Can it be replayed at T+1 minute?

**Answer:** There is a real risk. The Redis entry may expire at T while T+1 minute still falls inside the acceptance window up to T+5 minutes. The TTL must cover at least until the signed timestamp expires, plus operational margin.

**Scenario B.** An attacker learns nonce N from a valid request and sends a request with a bad MAC and nonce N ahead of the legitimate user. If the user gets a 401 replay, where is the bug?

**Answer:** The nonce was claimed **before valid MAC verification**, or the namespace/reason handling is broken. HMAC must be verified before writing the nonce to the store; forged requests must never consume nonces.

**Scenario C.** Two identical payment requests are signed with two different nonces and the same secret, both with valid MACs. Will `ReplayGuard` block the second transaction?

**Answer:** No. Anti-replay prevents **nonce reuse**; two different nonces are two authentically valid requests. You need a **business idempotency key** or deduplication at the business layer.

**Scenario D.** During K1→K2 rotation, the same client reuses nonce N under both keys. The Redis key is `keyId + nonce`. What is the risk?

**Answer:** Different namespaces allow both to claim successfully. If policy requires nonce uniqueness per client identity, scope by **verified client** across key versions and test cross-profile replay during overlap.

## 22. Summary

Adding **replay protection** is not merely adding `X-Nonce` to requests and caching a few values. A sound system combines **HMAC binding timestamp and nonce**, server-clock freshness validation, **atomic claiming** in a nonce store shared across replicas, a TTL spanning the full validity window, and **fail-closed** handling whenever state cannot be verified.

In this hands-on project, success means fresh requests authenticate and authorize properly, replayed requests are blocked **before side effects**, and tests clearly separate **bad MAC, bad timestamp, duplicate nonce, revoked key, missing permission, and store unavailable**. Continue maintaining canonical consistency across proxies, secure key rotation, and separate **business idempotency**. Good replay protection controls *reuse of signed messages*—it is not a promise that every distributed action can happen only once.
