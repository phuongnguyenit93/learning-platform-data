# Replay test: testing anti-replay for HMAC-signed HTTP requests

## 1. Context and objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to authenticate HTTP requests via HMAC over a **canonical request** covering HTTP method, URI/query, selected headers, and/or body per the signing contract. The receiver recomputes the HMAC to detect tampering in signed contents. The module also requires anti-replay protection via **timestamp/nonce**, key rotation management, proxy/gateway testing, and separating **authentication** from **authorization**.

A valid signature **does not mean a request can only be sent once**. If an observer or intermediary obtains a valid copy of an HTTP request, they can resend that copy **verbatim**. The MAC still matches because not a single byte of the signed data changed. On write endpoints, the exact same command could create duplicate orders, execute a transfer twice, or trigger unintended administrative actions.

A **Replay test** is a test suite proving that the verifier **rejects a previously accepted request**, even while the signature remains valid, even when requests hit **two different instances simultaneously**, and even when a gateway/proxy automatically retries a request. Replay tests must also verify that *legitimate new requests* still succeed, avoiding turning the anti-replay filter into a mechanism that rejects every business-similar request.

After this lesson, learners can:

1. Distinguish **signature integrity**, **freshness window**, **nonce uniqueness**, **business idempotency**, and **authorization**.
2. Write deterministic tests with `Clock.fixed` to verify time boundaries as well as stale and future requests.
3. Write tests for duplicate nonces, distinct nonces, distinct principals, altered bodies/methods, and re-signed requests.
4. Prove atomic check-and-record under concurrent load and across multiple backend instances.
5. Verify nonce record TTL, nonce store outages, and fail-closed requirements.
6. Evaluate replay during key rotation and across gateways/ingress.
7. Use `MockMvc`, `WebTestClient`, and real integration tests without bypassing `SecurityFilterChain`.

> Examples assume HMAC-SHA256 and headers `X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, and `X-Hmac-Signature`. This is an **illustrative protocol**, not a universal format across all HMAC APIs. Time-window policies, nonce formats, URI/header/body signing rules, and HTTP error responses must be consistently defined in each target system.

## 2. Threat analysis: a valid MAC can still be replayed

Consider the initial request:

```http
POST /internal/payments HTTP/1.1
Content-Type: application/json
X-Hmac-Key-Id: payments-key-03
X-Hmac-Timestamp: 2026-11-28T08:00:00Z
X-Hmac-Nonce: f069f071-504a-4e54-b926-f19ef2d0c858
X-Hmac-Signature: <signature-over-canonical-request>

{"paymentId":"PAY-1001","amount":500000}
```

The signature protects the fields included in the signing contract. If the request is accepted at 08:00:01, an attacker can resend those **exact headers, signature, and body** at 08:00:03. `HMAC(key, canonicalRequest)` yields the exact same result; signing answers "is this content valid under this secret?", not "has this request already been used?".

```mermaid
sequenceDiagram
    participant C as Client or replayer
    participant V1 as Verifier A
    participant S as Shared nonce store
    participant V2 as Verifier B
    C->>V1: Valid HMAC request (nonce N)
    V1->>V1: Check key, canonical MAC, timestamp
    V1->>S: Atomic reserve(client, N, TTL)
    S-->>V1: CREATED
    V1-->>C: Processed per permissions
    C->>V2: Resend exact request (nonce N)
    V2->>V2: MAC still valid, timestamp still fresh
    V2->>S: Atomic reserve(client, N, TTL)
    S-->>V2: ALREADY_EXISTS
    V2-->>C: Authentication rejected (replay)
```

**Two complementary conditions:**

- **Timestamp** bounds request age. An overly old or far-future copy must be rejected even if the nonce has never been seen.
- **Nonce** is a single-use value within a defined identity scope. While the timestamp remains in window, reusing a nonce within the same scope must be blocked atomically.

Checking only timestamps lets an attacker replay repeatedly **within the valid window**. Checking only nonces without TTL/freshness forces the nonce store to retain state forever, while letting attackers replay very old requests if nonce records are ever lost.

## 3. Defining precisely what is being tested

### 3.1. Nonce, idempotency key, and request ID are distinct

| Concept | Created by | Purpose | Replaces replay protection? |
| --- | --- | --- | --- |
| `X-Hmac-Nonce` | Client SDK per signing protocol | Prevents reuse of a signed request | **Plays the anti-replay role**, but requires an atomic store |
| `X-Hmac-Timestamp` | Client, signed | Bounds validity timeframe | **No**, without a nonce |
| `Idempotency-Key` | Client or business layer per API contract | Prevents repeating the same business operation on retry | **No**, does not prove identity or freshness by itself |
| `X-Request-Id` | Gateway/server or client per tracing policy | Request/log correlation | **No** |
| HMAC signature | Client computed with secret | Verifies integrity/authenticity of signed fields | **No**, identical request yields identical MAC |

Notably, a **re-signed request with a fresh nonce** passes the replay guard even with identical business content. Therefore a payment API still requires **business idempotency/transaction uniqueness** to prevent double transfers when a client legitimately submits two new valid requests.

### 3.2. Which identity source does the replay guard use?

Nonces must be bound to a **trusted scope**:

```text
trustedClientRef + nonce
```

`trustedClientRef` must come from the key registry **after HMAC verification**, never directly from unverified request headers like `X-Client-Id`, `X-Tenant`, or `X-Hmac-Key-Id`.

Two common options:

- Scope **per verified client**: a nonce may only be used once by that client, even across different key versions during rotation. This prevents replaying the same nonce across two key versions within the same window.
- Scope **per verified key version**: identical nonces across two distinct keys may be allowed. Use only when the contract has clear justification, security implications are understood, and separate idempotency exists.

Never use IP address alone as the nonce scope: legitimate clients may share NAT, and IPs change behind gateways. Never use the **entire signature** as the nonce scope, because altering any signed field yields a new signature, bypassing "single-use nonce" enforcement.

### 3.3. Nonces must be sufficiently random and signed

A strong nonce should be unpredictable, e.g., 128 CSPRNG bits encoded in a defined format (UUID v4 or Base64URL token). To prevent altering the nonce while keeping the MAC:

1. Timestamp and nonce must be inside the **signed canonical request**.
2. The nonce header must be **single-valued**, bounded in byte length/encoding, rejecting duplicates and malformed values.
3. Store keys must be namespaced with explicit escaping/encoding; never concatenate raw strings freely in a way that allows collisions.
4. Never include raw nonces/signatures in logs, metric labels, or error responses.

Do not treat a "random-looking" nonce as proof of replay protection. Tests must resend **that exact nonce**, including under concurrent load and across route/body variations.

## 4. Defining the freshness contract so tests have a clear oracle

An illustrative policy:

```text
serverNow       = instant from verifier's Clock
signedAt        = timestamp from verified canonical request
maxPast         = 5 minutes
maxFuture       = 2 minutes
replaySafety    = 30 seconds

ACCEPT_FRESHNESS iff:
    signedAt >= serverNow - maxPast
AND signedAt <= serverNow + maxFuture
```

Allowing timestamps slightly ahead of `serverNow` accommodates **clock skew**, not future signing. Reduce `maxFuture` if skew tolerance is unnecessary. Timestamps need a strict format (e.g., ISO-8601 UTC or Unix milliseconds); never mix seconds with milliseconds and never parse using local timezones.

### 4.1. Time boundaries are part of the contract

Suppose:

```text
serverNow = 2026-11-28T08:00:00Z
maxPast = PT5M
maxFuture = PT2M
```

| `signedAt` | Conclusion | Reason |
| --- | --- | --- |
| `07:55:00Z` | Fresh if nonce unused | Exact 5-minute past boundary |
| `07:54:59.999Z` | Rejected | Older than 5 minutes |
| `08:00:00Z` | Fresh if nonce unused | Matches server time |
| `08:02:00Z` | Fresh if nonce unused | Exact 2-minute future boundary |
| `08:02:00.001Z` | Rejected | Exceeds future tolerance |
| Missing/malformed timestamp | Rejected | No reliable instant to compare |
| Timestamp excluded from signed content | **Broken protocol design** | Attacker can alter freshness field |

**A strong test verifies equality** at both ends of the window. Using `isBefore`/`isAfter` versus `<=`/`>=` alters boundary semantics depending on implementation.

### 4.2. Compare timestamps against a test Clock, not wall-clock time

Never use `Thread.sleep` to "wait 5 minutes"; that makes tests slow and flaky. Inject `java.time.Clock` into the freshness validator, using `Clock.fixed(...)` per scenario and a controllable clock where TTL testing is needed.

In integration tests, verify that the **Clock actually used by the verifier** is the injected clock. A test that creates `Clock.fixed` only in test helpers while the production verifier calls `Instant.now()` will still flake on CI on other days.

## 5. Replay nonce store: which operation must be atomic?

### 5.1. "Check then insert" is insufficient

Classic race bug:

```java
// WRONG: two concurrent requests can both observe non-existence.
if (!nonceStore.exists(scope, nonce)) {
    nonceStore.save(scope, nonce);
    return ACCEPTED;
}
return REPLAY_DETECTED;
```

Two threads or two instances can execute `exists(...)` before either calls `save(...)`. Result: **both are accepted**.

Proper requirement:

```text
tryReserve(trustedClientRef, nonce, expiration):
    atomically:
        IF record does not exist:
            INSERT record with expiry
            RETURN CREATED
        ELSE:
            RETURN ALREADY_EXISTS
```

This is **atomic check-and-record** (or *reserve if absent*). Only the first succeeds; concurrent or later requests with the same scope/nonce are rejected. The TTL must be applied **in the same atomic operation**; separate `SETNX` and `EXPIRE` commands risk leaving a permanent record without TTL if a process crashes in between.

### 5.2. Keeping the nonce TTL long enough

If a timestamp `t` remains acceptable until `t + maxPast`, the nonce record must not expire **before** copies carrying that timestamp would no longer be accepted by any verifier. Illustrative calculation:

```text
nonceExpiresAt = signedAt + maxPast + safetyMargin
TTL_at_reserve = nonceExpiresAt - serverNow
```

Since `signedAt` may be up to `maxFuture` ahead of now, the reservation TTL may need to be up to roughly:

```text
maxFuture + maxPast + safetyMargin
```

For example, with 2 minutes future + 5 minutes past + 30 seconds safety, a request timestamped near the future boundary may require retention for **7 minutes 30 seconds**. A **fixed 5-minute TTL from first receipt** would fall short in that scenario.

Node/store clock drift, replication/failover, network delays, and expiration granularity also belong in the threat model. Never trust a client timestamp to set an **arbitrary TTL** without validating freshness first; otherwise an attacker could demand huge or negative TTLs.

### 5.3. Capacity bounds and durability of nonce state

A nonce store must withstand both legitimate traffic and probing:

- Enforce TTLs, resource caps, and monitor entry counts and latency.
- Never **evict still-valid keys** just to free memory if doing so permits replay: if guarantees cannot be preserved, fail closed or shed load per policy.
- All verifier instances authorized for the same scope must share a single atomic consistency domain.
- Under Redis failover or async cross-region replication, single-primary writes may not yield **global exactly-once guarantees**. Test failover/network partitions and document guarantee limits; for strict requirements, pick primitives/architectures with matching consistency.
- The replay store is not an **Authentication cache**: never reuse `SecurityContext` or authorities across HTTP requests.

## 6. Verification order and error codes

An HMAC verifier may order format/timestamp/lookup checks for performance, yet **must never grant Authentication** when any mandatory check fails.

Recommended flow to prevent attackers from poisoning the nonce store:

```mermaid
flowchart TD
    A["Request hits HMAC-required route"] --> B["Validate header formats, key ID, nonce, timestamp"]
    B --> C["Lookup key and check key state / scope"]
    C --> D["Build canonical request, verify body digest + HMAC"]
    D --> E{"Valid signature?"}
    E -- "No" --> X["Authentication rejected: 401"]
    E -- "Yes" --> F["Check timestamp window"]
    F --> G{"Fresh?"}
    G -- "No" --> X
    G -- "Yes" --> H["Atomic reserve nonce under verified client"]
    H --> I{"CREATED?"}
    I -- "ALREADY_EXISTS" --> X
    I -- "STORE_ERROR" --> Y["Fail closed: dependency error/5xx"]
    I -- "Yes" --> J["Authentication succeeded"]
    J --> K{"Authorized?"}
    K -- "No" --> L["403 Forbidden"]
    K -- "Yes" --> M["Controller/service executes"]
```

Because the nonce is **client-supplied**, do not reserve the nonce before MAC validation if doing so allows forged requests to "occupy" a real client's nonces and cause denial of service. You may validate **timestamp syntax** early to fail fast, yet never trust the header's time value until bound by signature verification.

When a request has already reserved a nonce and is later rejected at **authorization or business validation**, never automatically delete the reservation: resending an already-authenticated request is still a **replay** even if the controller returned 403, 400, 409, or 500. If business retries are required, use a new idempotency contract rather than deleting nonces to reuse credentials.

| Scenario | Outcome | Common HTTP code in HMAC APIs |
| --- | --- | --- |
| Missing/invalid HMAC or disallowed key | Authentication failed | **401** |
| Timestamp outside window | Freshness failed | **401** |
| Nonce already reserved | Replay detected | **401** or contract-specific replay code |
| Nonce store unreachable | Cannot prove uniqueness | **503/5xx**, fail closed |
| Valid MAC, freshness, nonce, lacking authority | Authentication succeeded, authorization denied | **403** |
| Authenticated request with invalid JSON body | Authentication succeeded, business/validation failed | **400** on input error |

Exact HTTP status codes are part of the API contract and vary across HMAC systems. Do not use `403` for replay when the API uses `401` for authentication failures; do not turn store outages into `INVALID_SIGNATURE`, masking infrastructure incidents.

## 7. Java: designing a testable ReplayGuard

A replay guard should accept **verified identity, signed timestamp, nonce**, and an atomic-reserve store interface. It must never extract identity from untrusted headers. Java 17+ example:

### 7.1. Contracts and error types

```java
import java.time.Instant;

// Construct only after key, signature, and canonical request
// have been verified by the HMAC verifier. This is a programming
// contract; the record itself does not prove data trustworthiness.
record VerifiedSignedRequest(
    String trustedClientRef,
    Instant signedAt,
    String nonce
) {}

interface ReplayNonceStore {
    // CREATED => true, ALREADY_EXISTS => false.
    // Store error => throw exception, NEVER return true.
    boolean reserve(
        String trustedClientRef,
        String nonce,
        Instant expiresAt
    );
}

enum ReplayRejectReason {
    TIMESTAMP_OUT_OF_WINDOW,
    NONCE_REPLAY
}

final class ReplayRejectedException extends RuntimeException {
    private final ReplayRejectReason reason;

    ReplayRejectedException(ReplayRejectReason reason) {
        super("HMAC request is not fresh");
        this.reason = reason;
    }

    ReplayRejectReason reason() {
        return reason;
    }
}

final class ReplayStoreUnavailableException extends RuntimeException {
    ReplayStoreUnavailableException(Throwable cause) {
        super("HMAC replay protection is unavailable", cause);
    }
}
```

This model is for illustration/testing, not built into Spring Security. `trustedClientRef` must be an internal identifier bound to a valid key; never use an unverified client-chosen header value.

### 7.2. Freshness and nonce reservation

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ReplayGuard {
    private final ReplayNonceStore nonceStore;
    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;
    private final Duration safetyMargin;

    ReplayGuard(
        ReplayNonceStore nonceStore,
        Clock clock,
        Duration maxPast,
        Duration maxFuture,
        Duration safetyMargin
    ) {
        this.nonceStore = Objects.requireNonNull(nonceStore);
        this.clock = Objects.requireNonNull(clock);
        this.maxPast = maxPast;
        this.maxFuture = maxFuture;
        this.safetyMargin = safetyMargin;
        // Production: validate durations >= 0 and sensible upper bounds.
    }

    void verifyAndReserve(VerifiedSignedRequest verified) {
        Instant now = clock.instant();
        Instant signedAt = verified.signedAt();

        if (signedAt.isBefore(now.minus(maxPast)) ||
            signedAt.isAfter(now.plus(maxFuture))) {
            throw new ReplayRejectedException(
                ReplayRejectReason.TIMESTAMP_OUT_OF_WINDOW
            );
        }

        Instant expiresAt =
            signedAt.plus(maxPast).plus(safetyMargin);

        if (!expiresAt.isAfter(now)) {
            throw new ReplayRejectedException(
                ReplayRejectReason.TIMESTAMP_OUT_OF_WINDOW
            );
        }

        final boolean created;
        try {
            created = nonceStore.reserve(
                verified.trustedClientRef(),
                verified.nonce(),
                expiresAt
            );
        } catch (RuntimeException storeError) {
            throw new ReplayStoreUnavailableException(storeError);
        }

        if (!created) {
            throw new ReplayRejectedException(
                ReplayRejectReason.NONCE_REPLAY
            );
        }
    }
}
```

In production code, validate `VerifiedSignedRequest` fields are non-null, nonce matches format/length rules, and durations are non-negative before running. Here `ReplayGuard` **does not compute HMAC**; the verifier must ensure `signedAt` and `nonce` are **signed fields** and invoke the guard only after MAC verification passes.

Inject the clock into the store as well when testing TTLs. `Instant` here is already parsed from a unified canonical format, never using local timezones or proxy-modified timestamps.

### 7.3. Unit-test-only in-memory store

To test simply and simulate atomicity within **one JVM**, use `ConcurrentHashMap.compute`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

final class InMemoryReplayNonceStore implements ReplayNonceStore {
    private final ConcurrentHashMap<String, Instant> entries =
        new ConcurrentHashMap<>();
    private final Clock clock;

    InMemoryReplayNonceStore(Clock clock) {
        this.clock = clock;
    }

    @Override
    public boolean reserve(
        String trustedClientRef,
        String nonce,
        Instant expiresAt
    ) {
        // Length-prefix avoids collisions when scope contains ':'.
        String scopedNonce =
            trustedClientRef.length() + ":" + trustedClientRef +
            ":" + nonce;
        AtomicBoolean created = new AtomicBoolean(false);

        entries.compute(scopedNonce, (key, previousExpiry) -> {
            if (previousExpiry == null ||
                !previousExpiry.isAfter(clock.instant())) {
                created.set(true);
                return expiresAt;
            }
            return previousExpiry;
        });
        return created.get();
    }
}
```

This store is strictly for **unit tests**: it has no background cleanup, no entry-count limit, and shares no state across JVMs. It is **not** a production anti-replay solution for a multi-instance cluster. In tests with unexpired keys, `compute` ensures at most one thread gets `created=true` for a given scope/nonce.

## 8. Unit tests: fixed Clock, duplicate nonces, and edge cases

### 8.1. Standalone JUnit 5 suite inside one JVM

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ReplayGuardTest {
    private static final Instant NOW =
        Instant.parse("2026-11-28T08:00:00Z");

    private Clock fixedClock;
    private ReplayGuard guard;

    @BeforeEach
    void setUp() {
        fixedClock = Clock.fixed(NOW, ZoneOffset.UTC);
        var store = new InMemoryReplayNonceStore(fixedClock);
        guard = new ReplayGuard(
            store,
            fixedClock,
            Duration.ofMinutes(5),
            Duration.ofMinutes(2),
            Duration.ofSeconds(30)
        );
    }

    private VerifiedSignedRequest req(
        String client, String nonce, Instant signedAt
    ) {
        return new VerifiedSignedRequest(client, signedAt, nonce);
    }

    @Test
    void firstUseSucceedsSecondIdenticalUseIsReplay() {
        var request = req("trusted-client-a", "nonce-a", NOW);
        assertDoesNotThrow(() -> guard.verifyAndReserve(request));

        ReplayRejectedException error = assertThrows(
            ReplayRejectedException.class,
            () -> guard.verifyAndReserve(request)
        );
        assertEquals(ReplayRejectReason.NONCE_REPLAY, error.reason());
    }

    @Test
    void distinctNoncesFromSameClientAreAllowed() {
        assertDoesNotThrow(() -> guard.verifyAndReserve(
            req("trusted-client-a", "nonce-a", NOW)
        ));
        assertDoesNotThrow(() -> guard.verifyAndReserve(
            req("trusted-client-a", "nonce-b", NOW)
        ));
    }

    @Test
    void sameNonceCanBelongToDifferentVerifiedClients() {
        guard.verifyAndReserve(req("client-a", "nonce-1", NOW));
        assertDoesNotThrow(() -> guard.verifyAndReserve(
            req("client-b", "nonce-1", NOW)
        ));
    }

    @Test
    void exactPastAndFutureBoundariesAreAccepted() {
        assertDoesNotThrow(() -> guard.verifyAndReserve(
            req("client-a", "past-boundary",
                NOW.minus(Duration.ofMinutes(5)))
        ));
        assertDoesNotThrow(() -> guard.verifyAndReserve(
            req("client-a", "future-boundary",
                NOW.plus(Duration.ofMinutes(2)))
        ));
    }

    @Test
    void timestampBeyondEitherBoundaryIsRejected() {
        ReplayRejectedException old = assertThrows(
            ReplayRejectedException.class,
            () -> guard.verifyAndReserve(
                req("client-a", "old",
                    NOW.minus(Duration.ofMinutes(5))
                        .minusMillis(1))
            )
        );
        ReplayRejectedException future = assertThrows(
            ReplayRejectedException.class,
            () -> guard.verifyAndReserve(
                req("client-a", "future",
                    NOW.plus(Duration.ofMinutes(2))
                        .plusMillis(1))
            )
        );
        assertEquals(
            ReplayRejectReason.TIMESTAMP_OUT_OF_WINDOW, old.reason()
        );
        assertEquals(
            ReplayRejectReason.TIMESTAMP_OUT_OF_WINDOW, future.reason()
        );
    }
}
```

These tests isolate **freshness and nonce state**, so they do not test HMAC signatures. The key precondition is that `VerifiedSignedRequest` is only constructed from **requests already verified by the MAC verifier**. Integration tests below must verify this precondition holds.

### 8.2. Why not test "same nonce" with a new timestamp?

Reusing scope and nonce while changing the timestamp invalidates the original signature if timestamp is signed. To test the guard directly, construct two `VerifiedSignedRequest` objects with different timestamps (assuming each was validly signed); to test real HTTP, **compute a new signature with the test secret** for the new timestamp and confirm nonce reuse is still rejected.

Do not merely replay **the old signature** and claim nonce checking works: the verifier might reject due to a different timestamp, body, method, or canonicalization. Tests must distinguish internal reason `NONCE_REPLAY` from `SIGNATURE_INVALID` and `TIMESTAMP_OUT_OF_WINDOW`.

## 9. Concurrency test: only one request reserves the nonce

A replay guard using `ConcurrentHashMap` or a distributed store must enforce **atomicity**, not just "most late requests get blocked."

### 9.1. Race test inside one JVM

The JUnit 5 snippet below shares a `ReplayGuard` and `InMemoryReplayNonceStore` from section 7; tasks launch simultaneously via a latch:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ReplayConcurrentTest {

    @Test
    void concurrentCallsWithSameNonceAllowExactlyOne() throws Exception {
        Instant now = Instant.parse("2026-11-28T08:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        ReplayNonceStore store = new InMemoryReplayNonceStore(clock);
        ReplayGuard guard = new ReplayGuard(
            store, clock,
            Duration.ofMinutes(5),
            Duration.ofMinutes(2),
            Duration.ofSeconds(30)
        );
        VerifiedSignedRequest req =
            new VerifiedSignedRequest("client-a", now, "one-nonce");

        var pool = Executors.newFixedThreadPool(16);
        var start = new CountDownLatch(1);
        List<Future<Boolean>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < 16; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    try {
                        guard.verifyAndReserve(req);
                        return true;
                    } catch (ReplayRejectedException replay) {
                        if (replay.reason() !=
                            ReplayRejectReason.NONCE_REPLAY) {
                            throw replay;
                        }
                        return false;
                    }
                }));
            }

            start.countDown();
            int accepted = 0;
            for (Future<Boolean> future : futures) {
                if (future.get(10, TimeUnit.SECONDS)) {
                    accepted++;
                }
            }
            assertEquals(1, accepted);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Run this suite repeatedly in CI across varying thread counts/concurrency levels. However, **in-memory tests do not prove distributed replay protection**; if each JVM holds its own map, two nodes can both accept the same nonce. To catch multi-instance bugs, test against a real shared store.

### 9.2. Testing interactions across multiple clients and key versions

With a nonce policy scoped to **trusted client**:

| Client | Key version | Nonce | Expectation |
| --- | --- | --- | --- |
| A | v1 | N | Accepted on first use |
| A | v1 | N | Rejected as replay |
| A | v2 (overlapping) | N | Rejected if sharing client scope |
| A | v2 | N2 | May be accepted if key/state and signature are valid |
| B | B's v1 | N | May be accepted because it is a distinct client |

Do not change the scope to `(keyId, nonce)` merely for implementation convenience: if the requirement is "one nonce per verified client," key rotation must never reopen reuse of old nonces.

## 10. Redis: integration testing atomic reserve and TTL

In multi-instance environments, one option is Redis using **a single SET command with NX and TTL**:

```text
SET replay:<opaque-scope-and-nonce-digest> 1 NX PX <ttl-millis>
```

Semantics:

- Redis returns success when the record did not exist and was created **with TTL**.
- Redis returns not-created when the nonce already exists.
- Timeouts/connection errors are **STORE_ERROR**; never assume the record does not exist and let the request proceed.

### 10.1. Illustrative Spring Data Redis adapter

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.data.redis.core.StringRedisTemplate;

interface ReplayRedisKeyCodec {
    // Produces an opaque/deterministic Redis key from verified scope + nonce,
    // e.g., using a separate HMAC for the replay-store namespace.
    // Never use the raw HTTP-signing secret as the codec key.
    String encode(String trustedClientRef, String nonce);
}

public final class RedisReplayNonceStore implements ReplayNonceStore {
    private final StringRedisTemplate redis;
    private final ReplayRedisKeyCodec codec;
    private final Clock clock;

    RedisReplayNonceStore(
        StringRedisTemplate redis,
        ReplayRedisKeyCodec codec,
        Clock clock
    ) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    @Override
    public boolean reserve(
        String trustedClientRef,
        String nonce,
        Instant expiresAt
    ) {
        Duration ttl = Duration.between(clock.instant(), expiresAt);
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalStateException("Invalid nonce expiration");
        }

        String redisKey = "hmac:replay:v1:" +
            codec.encode(trustedClientRef, nonce);

        // Spring Data Redis setIfAbsent(key, value, timeout)
        // performs reservation with expiry in a single operation.
        Boolean created = redis.opsForValue()
            .setIfAbsent(redisKey, "1", ttl);

        if (created == null) {
            throw new IllegalStateException("Redis reservation unavailable");
        }
        return created;
    }
}
```

This is an **illustrative adapter**: `ReplayRedisKeyCodec` must guarantee collision freedom within the namespace, bounded output, and avoid leaking sensitive raw nonces or verified client references. An HMAC using a **separate internal key distinct from HTTP-signing secrets**, managed in a secret manager, can produce stable opaque keys. Redis TTL and wall clocks across verifier/Redis must be tested under your skew policy.

A Redis key with TTL does not replace **consistency guarantees**. Asynchronous Redis replication/failover can lose a recently written reservation; for strict requirements, evaluate configuration, replication acknowledgments, failure modes, consistency domains, or a store with stronger guarantees.

### 10.2. Testcontainers and two verifier instances

In integration tests, spin up an isolated test Redis (e.g., via Testcontainers), and instantiate **two `ReplayGuard` instances with two independent `RedisReplayNonceStore` adapters** pointing to that Redis. Never inject a shared singleton in-memory map, which masks distributed bugs.

Minimum assertions:

1. Guard A reserves `client-A/N`: succeeds.
2. Guard B reserves `client-A/N` before TTL: `NONCE_REPLAY`.
3. Guard A and B submit the same nonce **concurrently**: exactly one reservation succeeds.
4. Guard B reserves `client-A/N2`: succeeds if HMAC/freshness are valid.
5. Guard B reserves `client-B/N`: succeeds under client-based scoping.
6. Inspect TTL via a **test-only API**: record has a valid positive TTL, not `-1` (no expiration).
7. Disconnect Redis prior to reservation: every verifier must fail closed, throw a store error, and create no `Authentication`.
8. Restart a guard or app instance: existing nonces in the store must still be rejected during the protection window.

Example integration test skeleton, with project-defined fixtures:

```java
@Test
void twoInstancesShareNonceReservation() {
    // redisStoreA and redisStoreB are two independent adapters
    // connected to the same Redis Testcontainers instance.
    ReplayGuard first = guard(redisStoreA, frozenClock);
    ReplayGuard second = guard(redisStoreB, frozenClock);

    VerifiedSignedRequest request =
        verifiedRequest("client-a", "nonce-001", signedAt);

    assertDoesNotThrow(() -> first.verifyAndReserve(request));
    assertThrows(ReplayRejectedException.class,
        () -> second.verifyAndReserve(request));
}
```

This is **test-class pseudocode** where `guard(...)`, `verifiedRequest(...)`, `redisStoreA/B`, and `frozenClock` are supplied by the test suite. An even stronger test fires parallel requests through **two real HTTP backend ports/instances** to exercise gateway, load balancer, and `SecurityFilterChain` end-to-end.

### 10.3. Testing TTL without introducing false replays

Tests should fix the clock and choose timestamps per policy:

- After the first reservation, duplicates must be blocked for as long as the request stays fresh.
- Once the old request passes `maxPast`, the verifier must reject on **timestamp**, even if the nonce record has expired.
- After TTL, creating a **new request with a new timestamp, new nonce, and new signature** succeeds if key/permissions remain valid.
- Never write a test expecting "wait out TTL and resend the exact same request to succeed," because if the timestamp is still fresh when the nonce record disappears, that indicates a replay vulnerability; such a test must **expect rejection**, not acceptance.

In practice, Redis TTL runs on the Redis server's clock, so `Clock.fixed` in the verifier **does not advance Redis TTL**. To test expiry quickly, use a controllable clock in in-memory store unit tests, while Redis integration tests use short TTLs in controlled test configs or test-specific expiry controls with tight timeouts; avoid long `Thread.sleep` calls across the suite.

## 11. Spring Security integration: verifying HTTP status and side effects

### 11.1. Servlet/Spring MVC

A `OncePerRequestFilter` or custom authentication filter should:

1. Run on all methods/paths requiring HMAC, even when signature headers are missing.
2. Validate key ID and signed fields; construct canonical bytes from the **exact raw request**.
3. Look up the key and enforce state/rotation policy.
4. Verify HMAC and freshness/nonce via injected services.
5. Only after all checks PASS, build `Authentication` and populate `SecurityContext`.
6. Let `AuthorizationFilter`/service authorization check authorities and tenant/resource access.

Integration test skeleton using `MockMvc`, a **test-secret** request signer, and a fixed clock:

```java
@Test
void sameSignedHttpRequestIsRejectedOnSecondSubmission()
    throws Exception {
    // signer computes signature from exact method, raw path/query,
    // signed headers, and raw body bytes per app contract.
    SignedTestRequest signed = signer.sign(
        "POST", "/internal/orders",
        "{\"orderId\":\"ORD-123\"}",
        "2026-11-28T08:00:00Z", "nonce-http-001"
    );

    mockMvc.perform(signed.toMockMvcRequest())
        .andExpect(status().isCreated());

    mockMvc.perform(signed.toMockMvcRequest())
        .andExpect(status().isUnauthorized());

    assertEquals(1, orderRepository.countByOrderId("ORD-123"));
}
```

This is a **contract test template**, not built-in Spring APIs: `SignedTestRequest`, `signer`, and `toMockMvcRequest()` are fixture helpers; `orderRepository` is a test repository. The test must load the **real `SecurityFilterChain`**, inject the test clock and nonce store, and build a **fresh request from the exact same bytes** for the second submission. Never use `@WithMockUser` and assume HMAC was tested: it can bypass the verifier.

Two essential assertions:

- The second request is blocked **before the controller/service**, creating zero duplicate business side effects.
- The test confirms the internal reason is **NONCE_REPLAY**, rather than a signature mismatch or expired timestamp caused by bad test setup.

Note: when the body is signed, filters reading the body to hash must wrap the request so handlers still receive the raw body; a Servlet `InputStream` cannot automatically replay once consumed. Body and canonical target must match the fixture.

### 11.2. Spring WebFlux

In WebFlux, authentication executes inside `SecurityWebFilterChain`; context propagates via `ReactiveSecurityContextHolder`. The nonce store also needs a non-blocking async API so the event loop is never blocked.

```java
// Illustrates the concept; helpers/beans are application-provided.
return reactiveHmacVerifier.verify(exchange)
    .flatMap(verified -> reactiveReplayGuard
        .verifyAndReserve(verified)
        .thenReturn(verified))
    .flatMap(verified ->
        chain.filter(exchange)
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    verified.authentication()
                )
            )
    );
```

This is integration-boundary pseudocode: `reactiveHmacVerifier` returns the MAC-verified result, `reactiveReplayGuard.verifyAndReserve` returns `Mono<Void>`, and `verified.authentication()` is the authenticated principal. **Never call `block()` on the Netty event loop**, and never manually `subscribe()` to reserve a nonce before invoking the chain without waiting for completion. If the verifier reads the raw body, buffer with a byte limit or stream carefully, manage `DataBuffer` lifecycles properly, and pass the body to the handler only after authentication.

With `WebTestClient`, test:

- Sending the exact same signed request twice; first succeeds, second is rejected.
- Two concurrent subscriptions sharing a nonce result in exactly one success on a shared store.
- Request cancellation while the nonce store is pending: downstream handlers must never execute before authentication completes.
- If reservation committed before client disconnect, **do not roll back the nonce** to "allow retry" unless a specialized protocol guarantees doing so opens no replay hole; retain the reservation by default.
- On nonce store timeout, the publisher emits an error and the security layer fails safely without emitting `Authentication`.

### 11.3. 401 and 403 must be tested separately

| Request | Authentication | Authorization | Expectation |
| --- | --- | --- | --- |
| Invalid signature | FAIL | Permissions not evaluated | 401 |
| Valid signature, nonce already used | FAIL (replay) | Permissions not evaluated | 401 per contract |
| Valid signature, fresh nonce, lacking authority | PASS | FAIL | 403 |
| Valid signature, fresh nonce, sufficient authority | PASS | PASS | Business response |

A test observing only HTTP 403 does not prove the nonce store works; that 403 could come from CSRF, WAF, CORS, or `AccessDeniedHandler`. Inspect test hooks/internal reason codes and assert side effects.

## 12. Gateways, reverse proxies, and automatic retries

### 12.1. Gateway retries may look like legitimate replays

Suppose the gateway sends a signed request to backend A, then loses the connection after A already reserved the nonce. The gateway retries the **exact same request** against backend B:

```text
T1: Gateway -> A: signed POST, nonce N
T2: A reserves N, executes business logic
T3: Connection gateway <-> A fails before response arrives
T4: Gateway -> B: retries exact same POST, nonce N
T5: B sees N already used -> replay rejected
```

This is **correct behavior for replay protection**, though client/gateway must recognize the indeterminate outcome of the first attempt. The solution is **never** to delete nonces or let B execute a second time. Instead:

- Do not configure blind retries for non-idempotent signed POSTs.
- For write APIs, use an **idempotency key bound inside the signed request**, persisting business outcomes and transaction state.
- On an intentional business retry, the client signs a **new request with a fresh nonce/timestamp**, while the idempotency layer returns the stored result instead of re-executing the mutation.
- Distinguish transport retries, signed-request replays, and duplicate logical business commands in telemetry.

### 12.2. Nonce verification point is part of gateway architecture

Two common architectures:

**Backend verifies:** Gateway forwards signed fields and raw target/body per contract; the backend executes HMAC + nonce reservation. All backend instances share the appropriate replay store domain.

**Gateway verifies:** Gateway checks HMAC + nonce **before** rewriting the request; the backend trusts an internal assertion strictly over an authenticated gateway → backend channel (e.g., mTLS, network policy, signed/verified metadata) and rejects any `X-Verified-Client` header injected by Internet clients.

**Double-reservation trap:** If gateway and backend **share the same nonce namespace** and reserve for the **same signed request**, the gateway reserves successfully and the backend immediately treats the request as a replay. When verifying at two hops, designate **a single authoritative nonce-consumption point** or use **separate hop-specific credentials/signatures/namespaces**. Never arbitrarily "ignore replay errors on the backend."

### 12.3. Proxies altering canonical representations

A proxy might:

- Rewrite `/public/orders` → `/internal/orders`.
- Modify `Host`/`Forwarded`/`X-Forwarded-*`.
- Reorder queries, percent-decode paths, or append charset to `Content-Type`.
- Merge duplicate headers or decompress/re-serialize bodies.

These edits can trigger **signature mismatch** before reaching the nonce check. Thus replay tests passing through a proxy must clarify external/internal target contracts and assert exact failure reasons. Never conclude "replay blocked" if the second attempt failed simply because the gateway broke the signature.

## 13. Key rotation, revocation, and replay across multiple keys

An HMAC system may accept both an old key (`RETIRING`) and a new key (`ACTIVE`) during a controlled overlap window.

Required tests:

1. A request signed with the old key and nonce N succeeds during overlap; replaying that same request is rejected.
2. Same **verified client**, same nonce N, yet another request validly signed with the **new key**: if nonce is scoped per client, still rejected.
3. Fresh nonce N2 + valid new key: accepted after checking signature, timestamp, and key state.
4. Old key is `REVOKED`: all requests using the old key are rejected **before creating `Authentication`**, even with a valid MAC and unseen nonce.
5. Node still caches old key as ACTIVE after revocation: must respect revocation freshness policy and never honor stale caches past allowed bounds.
6. Nonce store reset during rotation: ensure still-fresh old-key requests do **not** suddenly become replayable due to wiped replay state.
7. When two key versions sign the same business command, **idempotency** prevents duplicate side effects even with distinct nonces.

Never try every shared secret until a signature matches without strict bounds and a clear key-selection contract. Key ID must be signed per protocol format, map to an active/allowed key version, and resolve to the properly scoped verified client identity.

## 14. Comprehensive replay test matrix

| Group | Test case | Expected |
| --- | --- | --- |
| Signature | Valid HMAC, fresh timestamp, fresh nonce | Authn PASSES if key is valid |
| Basic replay | Resend exact previously accepted request | Reject `NONCE_REPLAY` |
| Fresh nonce | Same method/body, new nonce and new signature | May PASS; check business idempotency separately |
| Tampering | Alter body/method/path keeping old signature | Reject `SIGNATURE_INVALID` |
| Stale timestamp | Signed request older than `maxPast`, fresh nonce | Reject `TIMESTAMP_OUT_OF_WINDOW` |
| Future timestamp | Signed request beyond `maxFuture` | Reject `TIMESTAMP_OUT_OF_WINDOW` |
| Time boundaries | Exact `now - maxPast` and `now + maxFuture` | Follows defined inclusive policy |
| Timestamp format | Wrong ISO-8601/epoch unit, missing header | Reject before creating `Authentication` |
| Header ambiguity | Duplicate nonce/timestamp/signature/key ID | Reject per contract |
| Nonce format | Exceeds max length, forbidden chars, blank | Reject without querying store needlessly |
| Signature before store | Bad-HMAC request using unseen nonce | Does not "burn" legitimate request's nonce |
| Scope | Same nonce across two distinct verified clients | Independent under client-based scope |
| Rotation | Same verified client + nonce across key v1/v2 | Reject under client-based scope |
| Concurrent threads | N requests with same nonce, single JVM | Exactly 1 reservation succeeds |
| Distributed nodes | N requests with same nonce across multiple app instances | At most 1 accepted per store consistency |
| Redis TTL | Reservation includes atomic expiry | Zero records without TTL |
| Premature TTL | Record expires while timestamp is still fresh | **Must not** open a replay window |
| Store outage | Timeout/circuit open/Redis unavailable | Fail closed, create no `Authentication` |
| Store failover | Primary crash/replication lag | Matches stated guarantee; watch for lost reservations |
| Client disconnect | Cancel after committed reservation | Reservation not deleted arbitrarily |
| Side effects | Replay rejected after initial success | Business action executes at most once |
| Lost response | Gateway retries exact signed request | Reject replay; idempotency resolves outcome |
| Proxy rewrite | URI/header/body transformed | Do not confuse signature error with replay |
| Revoked key | Old key valid MAC yet revoked | 401 per key policy; create no `Authentication` |
| Authorization | Valid HMAC+nonce, lacking permission | 403; subsequent replay still rejected |
| Logs/metrics | Raw nonce/signature/secret present in test inputs | Never leaked in observability outputs |

### 14.1. Testing combined failure precedence

A request can be **simultaneously** expired and carrying a used nonce. If the verifier checks timestamp before nonce, the logical reason is `TIMESTAMP_OUT_OF_WINDOW`; if it checks nonce first, it may log `NONCE_REPLAY`. The API should fix a precedence order while avoiding over-disclosing details externally.

Tests must confirm the request is **never accepted**, without locking onto one arbitrary reason when policy permits multiple orderings. Once a project publishes a specific verification order, assert that exact reason to prevent regressions.

### 14.2. Load testing realistically

Do not test only 10 sequential requests. Exercise concurrent bursts, multiple instances, multiple regions, and slow nonce stores. Collect metrics:

- `hmac_authentication_total{outcome,reason}` with bounded labels.
- `hmac_replay_detected_total`.
- `nonce_reserve_duration_seconds` and `nonce_store_errors_total`.
- Rejection ratios across key/signature/timestamp/nonce.
- Business side-effect counts and idempotency collision counts.

Never use nonces, signatures, raw request-sent client IDs, full URLs, or request IDs as high-cardinality **Prometheus labels**. Logs may include **reason codes and trusted request IDs**, never raw shared secrets, raw nonces, sensitive raw bodies, or expected signatures.

## 15. Design flaws that make replay tests "false green"

### 15.1. Checking only the signature twice

If a test sends the same request twice and the MAC matches both times, that is normal HMAC behavior. You must verify the **replay guard's decision**, not just `Mac.doFinal(...)`.

### 15.2. Second attempt fails due to expired timestamp

Using an old timestamp and sending twice produces 401 on both calls without proving nonce uniqueness. Freeze the clock inside the valid window, send the first request to succeed, and then resend.

### 15.3. Second attempt fails due to a differing signature

If a test builder alters body/query on retry, the signature fails before reaching the nonce check. Reuse the **exact signed fixture bytes** and signed fields, and verify the `NONCE_REPLAY` reason.

### 15.4. Using an in-memory map and claiming distributed replay protection

Tests in one JVM pass even if production runs 10 instances each holding its own isolated map. Share a single atomic store/consistency domain and test across real instances.

### 15.5. Checking `exists` then `save` in two commands

Sequential tests pass while race tests fail. Use atomic `SET ... NX PX`, database unique constraints/transactions, or equivalent primitives; test both races and store outages.

### 15.6. Setting TTL to `maxPast` while ignoring `maxFuture`

A request near the future boundary stays fresh longer than `maxPast` if TTL is miscalculated. Account for both `maxPast` and `maxFuture`, plus safety margin/clock skew.

### 15.7. Reserving nonce before verifying MAC

An attacker could send bad-signature requests carrying nonces a legitimate client intends to use, locking out the legitimate client via replay rejections. Bind nonces to valid MACs before reserving; explicitly test "invalid MAC does not consume nonce."

### 15.8. Deleting nonces after 403, 400, or 500

Business outcomes never make an already-authenticated signed request "unused." Rolling back reservations on error responses can open replay of operations that already produced partial side effects.

### 15.9. Nonce cache evicted early under Redis memory pressure

A store configured with an eviction policy that drops still-fresh nonces silently breaks anti-replay guarantees without throwing HTTP 5xx. Test cache pressure, memory eviction, failover, and capacity; never assume LRU eviction substitutes for security TTLs.

### 15.10. Ignoring key rotation and authorities

An old key still accepted during overlap must not reset nonces. An authenticated request lacking authorities must receive 403, never be mislabeled as replay. Test each policy independently and then in combination.

## 16. Replay test implementation workflow for real systems

1. **Fix the HMAC contract:** method, raw URI/query, signed headers/body, timestamp/nonce, key ID, encoding, and canonicalization version. Nonce/timestamp must be signed.
2. **Define replay scope and window:** verified client or key version, `maxPast`, `maxFuture`, inclusive boundaries, and TTL with safety margin.
3. **Choose an atomic store:** `reserve-if-absent-with-expiry`, shared consistency domain across all verifiers; store failures must fail closed.
4. **Order the verifier:** verify key state and MAC before creating `Authentication`; enforce freshness and nonce reservation within a controlled pipeline.
5. **Write deterministic unit tests:** `Clock.fixed`, first/second use, fresh nonce, distinct scopes, both timestamp boundaries, and invalid timestamps.
6. **Write concurrency tests:** N threads sharing one nonce; exactly one reservation succeeds; test load and timeouts.
7. **Write distributed integration tests:** multiple Spring Boot instances or multiple adapters sharing real Redis/test stores; verify failover and lost-reservation behavior per stated guarantees.
8. **Write HTTP tests:** `MockMvc`/`WebTestClient` through `SecurityFilterChain`, assert 401/403, controller never runs on replay, and side effects never duplicate.
9. **Test proxies/gateways:** route rewrites, signed headers, bodies, retries, verification point, and avoiding double reservation between edge and backend.
10. **Test rotation/tenants:** nonce scoping holds across key versions, revoked keys cannot bypass, and distinct client tenants do not falsely collide.
11. **Test audit/privacy:** reason and latency metrics, zero leaked secrets/signatures/nonces, zero arbitrary inputs in metric labels.
12. **Pair with business idempotency:** protect write actions when clients send valid new requests with fresh nonces yet identical idempotency keys.

**Key takeaway:** A **Replay test** must prove that **a validly signed request is accepted only once within its defined scope and window**, not merely that its HMAC signature is valid. Timestamps bound time; atomic nonce stores block duplicates within the window; key rotation and proxies must preserve these guarantees. Combined with downstream authorization and business idempotency, the system defends against both **credential replay** and **duplicate business execution**.
