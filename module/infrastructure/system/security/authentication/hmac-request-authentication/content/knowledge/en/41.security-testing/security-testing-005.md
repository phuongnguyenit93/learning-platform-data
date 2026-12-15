# Replay Attack Testing: Testing Replay Protection for HMAC-Signed HTTP Requests

## 1. What Is a Replay Attack in HMAC Authentication?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a client signs an HTTP request using **HMAC with a shared secret** over a **canonical request** containing the method, URI, signed headers, and/or body digest per contract. The verifier selects the right secret by key ID, checks credential state, MAC, timestamp, and nonce, and then creates an authenticated principal. Authorization subsequently checks permissions against tenant, action, and resource.

A **replay attack** occurs when a party re-sends **a copy of an already validly signed request**. HMAC itself is not broken: an attacker does not need to know the shared secret if they have captured an HTTP request along with its signature. The signature on the old request remains mathematically valid, yet the request must not be allowed to trigger a second execution.

Example payment-creation request:

~~~http
POST /api/hmac/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 2a5c6e84-5f32-4a1f-a591-3ab96f0da55b
X-Signature: <base64-hmac-sha256>

{"paymentId":"pay-101","amount":250000}
~~~

If this request is sent once by the client, then copied and re-sent within the **still-valid timestamp window**, the server can still compute the **matching HMAC**. Anti-replay protection requires a **single-use nonce**, recorded via an atomic claim in a replay store, so the replayed attempt is rejected.

### Learning Outcomes

After completing the **Replay attack test** lesson in the **Security testing** chapter, learners will know how to:

1. Distinguish replay, invalid HMAC requests, expired timestamps, and legitimate business retries.
2. Design positive control + negative replay tests with **the exact same method, target, headers, raw body, timestamp, nonce, and signature**.
3. Prove the HMAC was valid yet the replay was blocked at the nonce guard rather than by another error.
4. Verify the order `verify MAC → atomic claim nonce → authorization → business`.
5. Test races across concurrent requests, nodes, gateways, and regions.
6. Test TTL, clock skew, key rotation, proxy canonicalization, idempotency, and fail-closed behavior.
7. Verify zero second **business side effects** and no security detail leakage via responses or logs.

**Rule:** A `401` on the second attempt is **not sufficient** to prove replay protection. You must know whether the first attempt actually succeeded, whether the timestamp is still valid, whether the nonce was claimed, and exactly where the second attempt was blocked.

## 2. Threats and Testing Boundaries

Assume a client has permission to create payments. An attacker simulated in the test harness holds a **copy** of a signed HTTP request, without **knowing the shared secret**. The model should cover:

| Attacker can | Attacker does not need to |
| --- | --- |
| Replay the exact request, headers, and body | Break HMAC-SHA256 |
| Send the request over a new connection | Know the secret |
| Resend through a different gateway/region | Modify canonical bytes |
| Replay multiple copies concurrently | Forge a new signature |
| Resend within the timestamp window | Make the timestamp valid forever |
| Probe bypasses via misconfigured internal backend routes | Hold legitimate business permissions |

Boundaries to protect:

~~~mermaid
flowchart LR
    C["HMAC Client"] --> G1["Gateway 1"]
    C -. "Copy signed request" .-> A["Replay Test Client"]
    A --> G1
    A --> G2["Gateway 2"]
    G1 --> V1["HMAC Verifier A"]
    G2 --> V2["HMAC Verifier B"]
    V1 --> N[("Shared atomic nonce store")]
    V2 --> N
    V1 --> B["Business Service"]
    V2 --> B
    B --> D[("Database / Events")]
~~~

If the gateway verifies HMAC, the backend must trust identity via **mTLS and/or a verified internal assertion**. If the backend verifies HMAC, the gateway must preserve the canonical target and signed bytes. Both architectures need replay testing, though the **nonce claim point** and evidence to inspect differ.

Never replay production data or real user requests. Conduct tests strictly against **authorized test environments/credentials and endpoints**, preferably a sandbox that creates no real payments.

## 3. What Mechanisms Must Exist for Replay Testing to Be Meaningful?

A secure HMAC design typically includes:

- **Key ID/version:** look up the registered secret, check ACTIVE/REVOKED state and client ownership.
- **Canonical contract:** identical byte sequence on signer and verifier for method, URI/query, signed headers, and body.
- **HMAC check:** verify signature using the exact secret for the declared key ID.
- **Timestamp:** falls within a defined **acceptance window** relative to the server clock.
- **Nonce:** signed alongside the timestamp and request; sufficient entropy, fresh per transmission.
- **Replay store:** keyed by verified scope, e.g., `(credentialId, nonce)`; **atomic insert-if-absent + TTL**.
- **Authentication outcome:** create principal only when MAC, state, timestamp, and nonce are all valid.
- **Authorization:** tenant/action/resource permissions **independent** of HMAC success.
- **Idempotency:** protects the same business intent when retrying with a fresh nonce after a timeout.

Distinguish the two meanings of "no duplicate":

| Protection | Evidence | Scope |
| --- | --- | --- |
| HMAC anti-replay | Claimed nonce | Single use of authentication evidence |
| Business idempotency | Idempotency key + payload/principal binding | One transaction intent across multiple HTTP attempts |
| Exactly-once business effect | Transaction/idempotency/outbox or equivalent | One business side effect by design |

A nonce store **does not by itself provide exactly-once business semantics**. Replay tests and idempotency tests have distinct goals, though they must cooperate on APIs with side effects.

## 4. The Canonical Request Must Protect Both Timestamp and Nonce

An illustrative signing contract `HMAC-REQUEST-V1` could produce the UTF-8 text below, `LF`-delimited with no trailing newline:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/payments
application/json
partner-a
partner-a-k4
2026-11-28T04:00:00Z
2a5c6e84-5f32-4a1f-a591-3ab96f0da55b
<sha256-hex-of-raw-body-bytes>
~~~

This is a **structural description**, not a golden vector with precomputed digest/signature. A real contract must specify characters, field order, HTTP method, raw URI/query, signed headers, duplicate policy, body encoding, and digest format.

Replay tests must verify:

1. `X-Timestamp` and `X-Nonce` are **actually inside the data protected by HMAC**.
2. `X-Key-Id` is also bound into the signature or an unambiguous secret-selection mechanism.
3. The gateway does not alter signed fields after client signing without an equivalent contract.
4. Changing one byte of the request body fails the MAC if body digest is in the contract.
5. When **resending the exact request**, HMAC remains mathematically valid, yet the nonce guard must reject.

If an attacker can alter the nonce while keeping the signature valid, that is a **canonicalization/signature coverage bug**. It cannot be patched with TTL or Redis.

### Minimal Test Set to Avoid Confusing Root Causes

| Case | What changes | Expectation |
| --- | --- | --- |
| First use | Valid signature, fresh nonce N | Accepted |
| Exact replay | **Not a single byte changed in signed fields** | Rejected because nonce already used |
| Nonce tampering | Change only nonce, keep signature | Rejected due to MAC mismatch |
| Timestamp tampering | Change only timestamp, keep signature | Rejected due to MAC mismatch |
| Body tampering | Change only raw body, keep signature | Rejected due to body integrity |
| Expired timestamp | Keep old signature, wait past window or use fixed Clock | Rejected by timestamp, not evidence of nonce guard |

## 5. Core Test Case: First Attempt Valid, Second Attempt Blocked

A **replay security test** should use a clear fixture:

~~~text
Credential:
  clientId: partner-a
  keyId: partner-a-k4
  keyStatus: ACTIVE
  secret: test-only-secret-A
  ownerTenant: tenant-a

Clock: 2026-11-28T04:00:00Z (fixed in unit/integration tests)
Request:
  method: POST
  rawTarget: /api/hmac/payments
  contentType: application/json
  timestamp: 2026-11-28T04:00:00Z
  nonce: 2a5c6e84-5f32-4a1f-a591-3ab96f0da55b
  body: {"paymentId":"pay-101","amount":250000}
Signature: HMAC-SHA256(test-only-secret-A, exact canonical bytes)
~~~

**Test sequence:**

1. Ensure the credential is ACTIVE, timestamp is valid, nonce **does not yet exist**, and the principal holds the test payment-creation grant.
2. Use an **independent signer** to compute the request signature; assert valid signature encoding.
3. Send request **R1**; confirm authentication passes and the nonce is claimed exactly once.
4. Record DB/event/business counter state after R1.
5. Resend **R1 verbatim** within the same timestamp window without re-signing.
6. Expect a generic authentication-failure response (typically 401), internal reason `REPLAY_DETECTED`, and **no second handler invocation**.
7. Compare DB/event/counters: **no increase** after replay.
8. Confirm no secret, expected MAC, raw canonical bytes, or detailed nonce state leaks to the caller.

**A positive control is mandatory**: if R1 also returns 401 due to expired timestamp, canonical mismatch, or missing key in registry, R2 returning 401 proves nothing about the replay guard.

### What "Exact Same Request" Means

It does not mean the same `Idempotency-Key`; in the core replay test, request R2 must preserve the exact **values and order of signed headers, URI/query, timestamp, nonce, raw body, and signature**. Transport may be a different HTTP connection, but content covered by the canonical contract must remain untouched.

If the system generates an unsigned `X-Request-Id` at the gateway, that changing ID should not fail the test; focus on **signed bytes** and confirm the gateway does not inadvertently mutate signed fields.

## 6. Safe Ordering: Never Claim Nonce Before Validating MAC

A recommended pipeline:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Cap bytes + parse headers"]
    B --> C{"Timestamp, nonce valid format and in window?"}
    C -->|No| X["Authentication failure"]
    C -->|Yes| D["Lookup exact credential/key state"]
    D --> E{"HMAC over canonical bytes valid?"}
    E -->|No| X
    E -->|Yes| F["Atomic claim (credentialId, nonce)"]
    F -->|ALREADY_USED| R["Replay rejected"]
    F -->|UNKNOWN| U["Fail closed: dependency unavailable"]
    F -->|FIRST_USE| G["Create authenticated principal"]
    G --> H{"Tenant/action/resource authorization?"}
    H -->|No| Y["403/404 per policy"]
    H -->|Yes| J["Business handler + transaction"]
~~~

**Record the nonce only after the HMAC signature verifies.** Claiming it beforehand allows an attacker without the secret to send predictable/observed nonces with invalid MACs to **pre-consume nonces** and deny legitimate client requests (*nonce poisoning*).

A crucial negative test:

~~~text
Clean store, nonce N unused.

1) Send request with key ID K4, N, wrong signature:
   → 401; nonce store DOES NOT contain N.

2) Send request with valid secret K4, still using N:
   → authentication passes; nonce claimed for the first time.

3) Resend request from step 2:
   → replay rejected.
~~~

If a test only checks that step 1 returns 401, it cannot tell whether the server accidentally recorded the nonce before rejecting.

### Claim Before or After Authorization?

In the illustrative pipeline, nonce claim runs after MAC and before authorization. A request with a valid HMAC lacking tenant permissions will **consume the nonce** and then receive 403/404. This is a reasonable policy choice: any used HMAC proof must not be replayed. If a product chooses a different order, evaluate races and ensure no side effects execute before the claim.

**Valid MAC ≠ authorized**: replay tests do not replace tenant access-control tests.

## 7. The Replay Store Must Support Atomic Operations and TTL

A suitable Redis primitive:

~~~redis
SET hmac:nonce:v1:<digest-key> 1 NX PX 660000
~~~

Here:

- `NX`: create key only if it does not already exist.
- `PX 660000`: set a 660,000 ms (= 11 minutes) TTL in **the same operation**.
- Return value indicating created → `FIRST_USE`.
- Key already exists → `ALREADY_USED`.
- Network error or indeterminate result → `UNKNOWN`, **fail closed**.

Do not implement as:

~~~text
if (!redis.exists(key)) {
    redis.set(key, "used");
}
~~~

Two concurrent requests can both observe `exists=false` and both proceed into business logic.

### Replay Key Scope

With rotatable secrets/key IDs, a typical namespace is:

~~~text
replayKey = (credentialIdFromRegistry, nonce)
~~~

`credentialId` must be resolved by the server-side registry, not taken arbitrarily from a client-supplied header. If scoping by `(clientId, nonce)` to block reuse across key versions, define clear client identity and key rotation rules. Never add `tenantId` to the scope in a way that lets the same nonce be reused across tenants under the same credential.

### Storage Keys and Privacy

You can use a digest of the canonicalized tuple instead of raw nonce/key ID in the Redis key:

~~~text
hmac:nonce:v1:SHA256(
    lengthPrefix(credentialId) || credentialId || nonce
)
~~~

Bound nonce length and charset prior to hashing/storage. Never place nonces, key IDs, or secrets into metric labels. Although a nonce is not a shared secret, it is still part of authentication evidence and needs appropriate log/retention hygiene.

## 8. Timestamp Window, TTL, and Boundary Tests

Suppose the verifier accepts timestamps within a symmetric window:

\[
t_{\mathrm{server}}-W \le t_{\mathrm{signed}} \le t_{\mathrm{server}}+W
\]

For example, `W = 5 minutes`. A request stamped **5 minutes in the future** when first received can remain acceptable for **nearly 10 minutes** into the future under the same contract. If the nonce record is kept for only 5 minutes, the replay key can expire while the signature is still valid.

With a fixed TTL measured from claim time, a conservative choice is:

\[
TTL_{\mathrm{nonce}} \ge 2W + \varepsilon
\]

Where `ε` is margin for clock skew/precision and practical latency. For instance, `W=5 minutes` gives `TTL=11 minutes` as an **illustrative configuration**, not a universal constant.

If setting expiry relative to the signed timestamp, ensure:

~~~text
recordExpiresAt >= signedTimestamp + W + safetyMargin
~~~

Never allow a nonce to expire before the last instant a verifier is permitted to accept the request under timestamp policy.

### Fixed Clock Table

Suppose `Clock.fixed(2026-11-28T04:00:00Z)`, `W=5 minutes`, and inclusive bounds:

| Signed timestamp | Request evaluated further? | Explanation |
| --- | --- | --- |
| 03:54:59Z | No | Too old |
| 03:55:00Z | Yes | Exact lower bound |
| 04:00:00Z | Yes | Within window |
| 04:05:00Z | Yes | Exact upper bound |
| 04:05:01Z | No | Too far in future |

**True nonce-guard tests** must perform the replay **while the timestamp is still valid**, rather than waiting past the window so the server returns 401 for an expired timestamp. Expired-timestamp tests are **separate, independent tests**.

### Testing an Under-Configured TTL

1. Claim a nonce when the signed timestamp is at the future boundary.
2. Advance the test `Clock` to the moment the record has just been purged.
3. Confirm the signed timestamp is **still inside the window**.
4. Resend R1; a secure implementation must **still reject**, or the test must FAIL to catch the insufficient TTL configuration.
5. Run across verifiers configured with permitted clock skew.

A fake store that does not simulate TTL **cannot prove** expiry safety. You need integration tests with a real store or a clock-controlled store implementing expiration semantics.

## 9. Java 17: Testing the Verifier with a Fake Atomic Nonce Store

We can isolate **HMAC + replay logic** from the HTTP framework with a Java 17 example. The classes below are for unit tests / illustrative architecture, **not a full production verifier**: there is no credential registry, signed-header parser, body capture, tenant policy, or timestamp validation.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record SignedEvidence(
    String credentialId,
    String nonce,
    byte[] canonicalBytes,
    byte[] signatureBytes
) {}

interface NonceStore {
    boolean claim(String credentialId, String nonce);
}

final class AtomicFakeNonceStore implements NonceStore {
    private final Set<String> seen = ConcurrentHashMap.newKeySet();
    final AtomicInteger claimCalls = new AtomicInteger();

    @Override
    public boolean claim(String credentialId, String nonce) {
        claimCalls.incrementAndGet();
        return seen.add(credentialId + ":" + nonce);
    }

    boolean contains(String credentialId, String nonce) {
        return seen.contains(credentialId + ":" + nonce);
    }
}

final class MiniHmacReplayVerifier {
    private final byte[] serverSecret;
    private final NonceStore nonceStore;

    MiniHmacReplayVerifier(
            byte[] serverSecret, NonceStore nonceStore) {
        this.serverSecret = serverSecret.clone();
        this.nonceStore = nonceStore;
    }

    boolean authenticate(SignedEvidence evidence) {
        // Preconditions of the example:
        // credentialId/nonce/canonicalBytes already parsed
        // and timestamp verified within window via test Clock.
        byte[] expected = hmacSha256(
            serverSecret, evidence.canonicalBytes());

        if (!MessageDigest.isEqual(
                expected, evidence.signatureBytes())) {
            return false; // Do not claim nonce on wrong MAC.
        }

        return nonceStore.claim(
            evidence.credentialId(), evidence.nonce());
    }

    static byte[] hmacSha256(byte[] key, byte[] content) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return mac.doFinal(content);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HmacSHA256 unavailable", ex);
        }
    }
}
~~~

**Important security limitation:** `SignedEvidence` can be arbitrarily constructed by the caller. In a real application, the verifier must **build canonical bytes itself from the HTTP request and use the secret for the key ID fetched from the registry**; never accept client-supplied `canonicalBytes` as trusted. `AtomicFakeNonceStore` holds data **in a single JVM with no TTL**, so never substitute it for a distributed production replay store.

The tests below use this helper to prove signature-before-nonce ordering and single-use semantics of the fake store, not to claim full HTTP contract coverage.

## 10. JUnit 5: Exact Replay and Zero Second Claims

A self-contained core-level test can use non-sensitive canonical byte fixtures and a test secret:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ReplayCoreTest {
    private static final byte[] SECRET =
        "unit-secret-replay-2026"
            .getBytes(StandardCharsets.UTF_8);

    private static final byte[] CANONICAL = String.join("\n",
        "HMAC-REQUEST-V1",
        "POST",
        "/api/hmac/payments",
        "application/json",
        "partner-a",
        "partner-a-k4",
        "2026-11-28T04:00:00Z",
        "2a5c6e84-5f32-4a1f-a591-3ab96f0da55b",
        "<fixture-body-digest>"
    ).getBytes(StandardCharsets.UTF_8);

    private SignedEvidence proof() {
        return new SignedEvidence(
            "partner-a-k4",
            "2a5c6e84-5f32-4a1f-a591-3ab96f0da55b",
            CANONICAL,
            MiniHmacReplayVerifier.hmacSha256(SECRET, CANONICAL)
        );
    }

    @Test
    void acceptsFirstUseAndRejectsExactReplay() {
        AtomicFakeNonceStore store = new AtomicFakeNonceStore();
        MiniHmacReplayVerifier verifier =
            new MiniHmacReplayVerifier(SECRET, store);
        SignedEvidence request = proof();

        assertTrue(verifier.authenticate(request));
        assertTrue(store.contains(
            request.credentialId(), request.nonce()));

        // Reuse the exact same evidence/signature object from first attempt.
        assertFalse(verifier.authenticate(request));
        assertEquals(2, store.claimCalls.get());
    }

    @Test
    void wrongMacCannotPoisonNonce() {
        AtomicFakeNonceStore store = new AtomicFakeNonceStore();
        MiniHmacReplayVerifier verifier =
            new MiniHmacReplayVerifier(SECRET, store);
        SignedEvidence valid = proof();

        byte[] wrong = valid.signatureBytes().clone();
        wrong[0] ^= 1; // Syntactically valid MAC but wrong value.
        SignedEvidence invalid = new SignedEvidence(
            valid.credentialId(), valid.nonce(),
            valid.canonicalBytes(), wrong
        );

        assertFalse(verifier.authenticate(invalid));
        assertEquals(0, store.claimCalls.get());

        // Nonce remains unconsumed.
        assertTrue(verifier.authenticate(valid));
        assertEquals(1, store.claimCalls.get());
    }
}
~~~

Here `<fixture-body-digest>` is a **placeholder inside test bytes**, not a real body SHA-256. The test only proves MAC/claim ordering and single-use behavior in the fake store. In **contract/integration tests**, replace it with actual canonical bytes independently computed/verified from method/URI/headers/raw body using an independent signer.

An integration test must also verify **the signature truly corresponds to the sent HTTP request** so canonicalization bugs are not missed.

### Why Not Assert 401 Directly in This Unit Test?

The sample verifier returns `boolean` to isolate the decision. HTTP 401 is the responsibility of the Spring Security adapter / `AuthenticationEntryPoint` and is tested in integration tests. Separating layers lets tests pinpoint replay bugs **even if HTTP error handling changes**.

## 11. Concurrency Testing: Exactly One Request Claims Successfully

An attacker can dispatch multiple copies simultaneously instead of waiting for the first response. If a system uses `GET` followed by `SET`, multiple requests can pass together.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Atomic Replay Store
    participant S as Business Service
    A->>R: Claim key N with SET NX + TTL
    B->>R: Claim same key N
    R-->>A: FIRST_USE
    R-->>B: ALREADY_USED
    A->>S: Proceed after authorization
    B-->>B: Do not invoke business
~~~

### Unit Concurrency Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ReplayConcurrencyTest {
    @Test
    void exactlyOneParallelClaimPasses() {
        byte[] secret =
            "test-replay-concurrency"
                .getBytes(StandardCharsets.UTF_8);
        byte[] canonical =
            "canonical-fixture".getBytes(StandardCharsets.UTF_8);

        SignedEvidence request = new SignedEvidence(
            "partner-a-k4", "nonce-parallel-0001",
            canonical,
            MiniHmacReplayVerifier.hmacSha256(
                secret, canonical)
        );

        AtomicFakeNonceStore store = new AtomicFakeNonceStore();
        MiniHmacReplayVerifier verifier =
            new MiniHmacReplayVerifier(secret, store);
        AtomicInteger accepted = new AtomicInteger();

        IntStream.range(0, 100).parallel().forEach(i -> {
            if (verifier.authenticate(request)) {
                accepted.incrementAndGet();
            }
        });

        assertEquals(1, accepted.get());
        assertEquals(100, store.claimCalls.get());
    }
}
~~~

This test **only proves atomicity of `ConcurrentHashMap` inside one JVM**. It **does not** prove multi-node behavior, Redis TTL, replication, or failover. To prove production guarantees, you need **integration concurrency tests against a real replay store** and independent verifiers/gateways.

### E2E Concurrency Assertions

- Send **100 real HTTP requests** carrying the same signed timestamp/nonce/signature.
- Exactly **one first-use authentication** among requests with valid MAC and state, per the atomic store model.
- Remaining requests are rejected as replay or infrastructure failures and never enter business logic.
- At most **one business transaction** commits from the same signed request, assuming the first request is authorized and valid.
- No two gateways both report "first-use" for the same replay scope when the product promises global anti-replay.
- If the test encounters store error `UNKNOWN`, **do not** count it as a successful first-use.

If you observe "one 2xx response" because an idempotent payment handler returned the same business result repeatedly, you must still inspect the internal replay decision; idempotency does not replace the nonce guard.

## 12. Multi-Node and Redis: Atomic on One Primary Is Not Enough for a Global Guarantee

A common design shares Redis across multiple gateways/instances:

~~~text
Gateway A ----\
               -> Redis primary (SET NX + TTL)
Gateway B ----/
~~~

Under normal operation and within the **same replay namespace**, `SET NX` on **one authoritative primary** permits at most one successful claim.

However, the following configurations can break a global anti-replay promise:

| Design/bug | Consequence |
| --- | --- |
| Each JVM stores nonces in its own `HashSet` | Replay against another node can pass |
| Gateway A uses region-A Redis, gateway B uses region-B Redis | Both places can grant first-use |
| Asynchronous replication, reading from stale replica | May falsely conclude "nonce absent" |
| Primary crash/failover loses an ACKed write | Claimed nonce can vanish |
| Eviction before TTL | Old request can be accepted again |
| Two verifiers use different namespaces | Same nonce claimed in two domains |
| Redis times out after executing the command | Caller cannot tell outcome, must fail closed |
| Credential routed across regions without consistent protocol | Cannot prove global at-most-once |

Saying "we use Redis so we don't have replay" is **not enough**. Tests must cover topology, write points, failover, consistency, credential routing, and store-unavailable policy.

### Strategies for Clear Boundaries

- One authoritative claim domain providing the required consistency for each credential.
- If using region affinity, never let the same credential span multiple independent domains while advertising global anti-replay.
- Enforce fail-closed handling whenever a claim cannot be proven.
- Focus testing on **the exact promised scope**, not just two processes on one machine.
- Test retention, eviction, and post-failover recovery.

Never automatically fall back to an in-memory cache when Redis errors. That helps short-term availability at the cost of destroying the very guarantee replay tests verify.

## 13. Spring Data Redis: Synchronous and Reactive Claims

### Spring MVC / Servlet Adapter

With `StringRedisTemplate`, `setIfAbsent(key, value, ttl)` performs a conditional set with expiry:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

enum ClaimOutcome {
    FIRST_USE, ALREADY_USED
}

final class ReplayStoreUnavailableException
        extends RuntimeException {
    ReplayStoreUnavailableException(String message) {
        super(message);
    }
}

final class RedisNonceStore {
    private final StringRedisTemplate redis;

    RedisNonceStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    ClaimOutcome claim(String key, Duration ttl) {
        Boolean inserted =
            redis.opsForValue().setIfAbsent(key, "1", ttl);

        if (inserted == null) {
            throw new ReplayStoreUnavailableException(
                "nonce_claim_unknown");
        }
        return inserted
            ? ClaimOutcome.FIRST_USE
            : ClaimOutcome.ALREADY_USED;
    }
}
~~~

Driver, connection, or timeout exceptions must also be classified as **dependency unavailable** and block the request rather than converting into `FIRST_USE`. This code illustrates only the claim method, omitting key-format bounds, Redis configuration, TTL calculation, retry policy, and credential lookup.

### Spring WebFlux / Reactive Adapter

In WebFlux, never use a blocking Redis client on the event loop:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

final class ReactiveRedisNonceStore {
    private final ReactiveStringRedisTemplate redis;

    ReactiveRedisNonceStore(
            ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<ClaimOutcome> claim(String key, Duration ttl) {
        return redis.opsForValue()
            .setIfAbsent(key, "1", ttl)
            .switchIfEmpty(Mono.error(
                new ReplayStoreUnavailableException(
                    "nonce_claim_unknown")))
            .map(inserted -> inserted
                ? ClaimOutcome.FIRST_USE
                : ClaimOutcome.ALREADY_USED);
    }
}
~~~

Crucially, **never** use `onErrorReturn(true)`, `defaultIfEmpty(true)`, or `onErrorResume(e -> Mono.just(FIRST_USE))` on store errors. Those turn replay protection into a "success path." Pipeline Redis errors must translate into a fail-closed response, typically 503 per the public contract.

### Why Not Arbitrarily Retry a SET NX?

When a request reaches Redis and the network reply is lost, retrying the claim command can observe key `EXISTS` even though **this very attempt wrote the key moments earlier**. Do not guess that it was an attacker replay or infer first-use from a retried call. Under security semantics, an **ambiguous** outcome must fail closed; business HTTP retries are handled with a fresh request and separate idempotency.

## 14. HTTP and Spring Security: Responses Must Match the Right Layer

An HMAC API can return a generic public response for authentication failures:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-7af20"
}
~~~

This is an **illustrative API contract**. `WWW-Authenticate: HMAC realm="api"` is valid only when the API has **defined the corresponding HMAC scheme/challenge**; Spring Security does not ship a standard HMAC challenge out of the box for every application.

Never return `NONCE_ALREADY_USED` as a public code if doing so creates an oracle revealing credential activity or whether a request was previously accepted. Log **internal reason `REPLAY_DETECTED`** in access-controlled security audits/metrics.

| Case | Semantics | Suggested public status |
| --- | --- | --- |
| Valid HMAC, fresh nonce, authorized | Authentication + authorization pass | Per business response |
| Valid HMAC, already-claimed nonce | Authentication replay failure | Generic 401 |
| Invalid HMAC | Authentication failure | Generic 401 |
| Timestamp too old / future | Authentication failure | Generic 401 |
| Key REVOKED/expired | Credential ineligible | Generic 401 |
| Valid HMAC, fresh nonce, missing tenant permission | Authorization denied | 403/404 per policy |
| Replay store timeout/unknown | Authentication dependency unavailable | 503, fail closed |
| Body too large | Not fully evaluated | 413 |
| Business idempotency key reused for different payload | Business conflict | 409 per contract |

**Do not confuse 401 with 403:** the replay guard blocks at authentication; 403 means an authenticated principal lacks permission. **Do not confuse 401 with 503:** a store error is insufficient evidence to classify a request as replay.

## 15. Testing Spring MVC with MockMvc and a Real SecurityFilterChain

With Spring Boot / Spring Security 6 on Servlet, replay tests must execute through the **real HMAC filter and AuthenticationManager/Provider**. Avoid `MockMvcBuilders.standaloneSetup` without Spring Security attached, as it can bypass the entire HMAC chain.

Integration structure:

~~~mermaid
sequenceDiagram
    participant T as MockMvc Test
    participant F as Hmac OncePerRequestFilter
    participant M as AuthenticationManager
    participant N as Replay Store
    participant P as PaymentService
    T->>F: R1 valid signed request
    F->>M: authenticate(proof)
    M->>N: claim N
    N-->>M: FIRST_USE
    M-->>F: authenticated
    F->>P: request passes authz
    P-->>T: 2xx / test success
    T->>F: R2 exact signed replay
    F->>M: authenticate(proof)
    M->>N: claim N
    N-->>M: ALREADY_USED
    M-->>F: AuthenticationException
    F-->>T: 401
    Note over P: Business not called on R2
~~~

### MockMvc Integration Test Skeleton

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacReplayMvcIT {

    @Autowired MockMvc mvc;
    @Autowired IndependentHmacSigner signer;
    @Autowired ReplayTestFixtures fixtures;

    @Test
    void exactSignedReplayCannotRunBusinessTwice()
            throws Exception {

        fixtures.resetNonceStore();
        fixtures.useFixedClock("2026-11-28T04:00:00Z");
        fixtures.activateCredential("partner-a-k4");

        byte[] body =
            "{\"paymentId\":\"pay-101\",\"amount\":250000}"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        String nonce = "2a5c6e84-5f32-4a1f-a591-3ab96f0da55b";
        String signature = signer.sign(
            "POST", "/api/hmac/payments", body,
            "partner-a-k4", "2026-11-28T04:00:00Z", nonce);

        // Do not recompute signature for the second submission.
        var first = fixtures.signedPost(
            "/api/hmac/payments", body, nonce, signature);
        var exactReplay = fixtures.signedPost(
            "/api/hmac/payments", body, nonce, signature);

        mvc.perform(first)
            .andExpect(status().is2xxSuccessful());

        long effectsAfterFirst =
            fixtures.businessCommitCount("pay-101");

        mvc.perform(exactReplay)
            .andExpect(status().isUnauthorized());

        org.junit.jupiter.api.Assertions.assertEquals(
            effectsAfterFirst,
            fixtures.businessCommitCount("pay-101"));
    }
}
~~~

**This is a test skeleton**: `IndependentHmacSigner`, `ReplayTestFixtures`, and the fixture methods are project components you build, not built-in Spring APIs. The positive request must pass authorization and business fixtures properly. The fixed 2026 timestamp applies only when the verifier uses `Clock.fixed`; running with a wall clock outside the window makes the replay 401 a **false PASS**.

Add assertions that the replay store claimed the nonce once, the internal reason matches, and the payment/event publisher was not invoked a second time. Counting DB rows alone can mask message-publishing side effects, so complex flows must verify **DB + outbox/events**.

### Filter Dispatch

A `OncePerRequestFilter` registered simultaneously as both a Servlet container filter and inside `SecurityFilterChain` can run twice and claim the nonce a second time **during R1 itself**, causing a valid request to fail with 401. Test filter registration/ordering and `REQUEST`/`ASYNC`/`ERROR` dispatches to catch configuration-induced false replays.

## 16. Testing Spring WebFlux with WebTestClient

In WebFlux, the body is a `Flux<DataBuffer>`. An HMAC `WebFilter` can perform bounded buffering, hash raw bytes, verify credential/MAC/timestamp/nonce, and replay the body via `ServerHttpRequestDecorator`. The security principal lives in the **Reactor Context**.

Test skeleton:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacReplayWebFluxIT {

    @Autowired WebTestClient client;
    @Autowired IndependentHmacSigner signer;
    @Autowired ReplayTestFixtures fixtures;

    @Test
    void rejectsSameSignedNonceOnSecondRequest() {
        fixtures.resetNonceStore();
        fixtures.useFixedClock("2026-11-28T04:00:00Z");

        String body = "{\"paymentId\":\"pay-201\"}";
        String nonce = "4a6123df-79bd-48a1-a4d1-2b535e5838b5";
        String signature = signer.sign(
            "POST", "/api/hmac/payments",
            body.getBytes(java.nio.charset.StandardCharsets.UTF_8),
            "partner-a-k4",
            "2026-11-28T04:00:00Z", nonce);

        send(body, nonce, signature)
            .expectStatus().is2xxSuccessful();

        send(body, nonce, signature)
            .expectStatus().isUnauthorized();

        fixtures.assertOneBusinessCommit("pay-201");
    }

    private WebTestClient.ResponseSpec send(
            String body, String nonce, String signature) {
        return client.post()
            .uri("/api/hmac/payments")
            .header("Content-Type", "application/json")
            .header("X-Client-Id", "partner-a")
            .header("X-Key-Id", "partner-a-k4")
            .header("X-Tenant-Id", "tenant-a")
            .header("X-Timestamp", "2026-11-28T04:00:00Z")
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .bodyValue(body)
            .exchange();
    }
}
~~~

In WebFlux integration tests, beyond status and business effects, verify:

- The body is verified and replayed with **exact bytes**; the controller never receives an empty body.
- No authenticated principal is created for R2; `ReactiveSecurityContextHolder` never leaks across requests.
- `DataBufferUtils.join(..., maxBytes)` enforces bounds and releases pooled buffers properly on success, error, and cancellation.
- No `block()` on the event loop calling Redis or a vault.
- Mid-flight request cancel/timeout never falsely reports first-use success if signature verification was incomplete.

A standalone `StepVerifier` test for body capture does not replace `WebTestClient` running the full `SecurityWebFilterChain`; both are needed.

## 17. How Legitimate Client Retries Differ from Replay Attacks

After a network timeout, a client may not know whether a payment committed. Resending the **exact** request with the same timestamp/nonce/signature must be rejected by the replay guard. However, that **does not mean** business retry is solved.

### Three Illustrative Submissions

~~~text
Business intent: CREATE_PAYMENT(pay-101)
Idempotency-Key: intent-pay-101

Attempt 1:
  Timestamp = T1
  Nonce = N1
  Signature = HMAC(request with T1, N1)
  Outcome = HTTP timeout; business outcome unknown

Attempt 2 (contract-compliant client retry):
  Timestamp = new T2
  Nonce = new N2
  Signature = HMAC(request with T2, N2)
  Idempotency-Key = intent-pay-101  (KEPT IDENTICAL)
  Outcome = same business result if server implements proper idempotency

Attack replay:
  Timestamp = T1
  Nonce = N1
  Signature = old signature
  Outcome = authentication rejected
~~~

**`Idempotency-Key` must be HMAC-signed and bound to principal, tenant, action, and payload digest** when used for sensitive operations. The server must store intent results atomically with a TTL policy and reject same key + different payload.

### Dedicated Tests

| Test | Objective |
| --- | --- |
| Retry exact signed R1 | Replay rejected |
| Retry with fresh nonce N2, keeping idempotency key and payload | Authentication passes; business effect not duplicated |
| Same idempotency key with different payload, signed with fresh nonce | Business conflict, typically 409 |
| Same nonce N1 with updated timestamp re-signed using valid secret | Replay rejected per nonce scope while record persists |
| Controller 500 after nonce N1 was claimed | N1 stays USED; no automatic "nonce rollback" |
| Redis claim UNKNOWN | Business does not run; retry needs policy for indeterminate outcomes |

The nonce is **per-transmission evidence**, whereas the idempotency key represents **business intent**. The two stores have different semantics and retention rules.

## 18. Never Roll Back a Nonce on Business Failure

A common mistake is deleting the nonce when the handler returns 500 so the client "can resend the same signature." That enables replay if business logic already produced a side effect before failing:

~~~text
T0: R1 valid HMAC, fresh nonce N1
T1: Replay store records N1
T2: Service publishes event to queue
T3: Database rollback / 500 response
T4: Code deletes N1 to allow retry
T5: R1 replayed, event published a second time
~~~

In a typical design, **a claimed nonce is never deleted due to authorization denial, JSON validation failure, DB rollback, or network disconnect**. A successful claim does not imply the transaction succeeded, yet that proof must not automatically become "reusable."

Tests must assert:

- Request R1 uses N1; after auth passes and controller fails → N1 still exists.
- Resending R1 with N1 → rejected at authentication.
- A client wishing to retry must use N2 and **business idempotency**.
- Never infer payment success merely from a nonce record existing in the store.

## 19. Key Rotation, Revoked Keys, and Cross-Version Nonce Scope

During secret rotation, the registry may contain:

| Key | State | Secret |
| --- | --- | --- |
| K3 | ACTIVE during overlap | secret-K3 |
| K4 | ACTIVE | secret-K4 |
| K2 | REVOKED | secret-K2 |

If a request declares `X-Key-Id: K4`, the verifier must use only **secret K4**, never trying K3 when the MAC fails. A request using K3 once REVOKED must be rejected even if its HMAC is mathematically valid.

### Replay Matrix Across Rotation

| Scenario | Expectation |
| --- | --- |
| R1 signed with K4, fresh nonce N | Eligible for first-use |
| Replay R1 signed with K4, N | Replay rejected |
| Request declares K4 yet signed with K3 | Signature mismatch |
| K3 still ACTIVE, sign separate new request, fresh nonce | Eligible to authenticate |
| K3 REVOKED, validly signed with K3, fresh nonce | Credential rejected |
| Reuse same nonce N on K3 and K4 | Depends on published `(credentialId,nonce)` vs `(clientId,nonce)` scope |
| Change `X-Key-Id` after signing, keep signature | Signature mismatch or binding rejected |
| Stale K3 state cached after REVOKED | Test must catch revocation-freshness violation |

If the replay namespace is `(credentialId, nonce)`, the same nonce could technically exist under two versions; however, **clients must still generate a fresh nonce per request**. If the requirement is "one unique nonce per client across all key versions," scope by `(clientId, nonce)` using the registry-resolved client identity, protecting against cross-version replay per contract.

Never let a user-supplied tenant ID open a fresh replay namespace for the same credential.

## 20. Multi-Tenancy: Never Confuse Anti-Replay with Authorization

A request validly signed with HMAC by principal `partner-a` may request `tenant-b`'s data. A valid signature and fresh nonce prove only **valid authentication evidence**; they do not prove A is authorized to access B.

Two independent tests:

**Replay negative:** R1 from partner-a to tenant-a succeeds; replaying R1 verbatim is blocked with no second side effect.

**Authorization negative:** a distinct R2, fresh nonce, valid HMAC, targeting tenant-b without a delegated grant; request gets 403/404 per policy, never reading or writing tenant-b resources.

If the system claims nonces **before** authorization, R2's nonce is consumed even though R2 receives 403. That is expected contract behavior, not a false replay.

### Protecting Identity Binding

- `X-Client-Id` and `X-Tenant-Id` are signed to protect claim integrity.
- Credential registry determines the trusted **owner principal/tenant**.
- Requested tenant must pass grant and resource-ownership checks.
- Effective tenant is resolved **after authorization**, never from headers alone.
- Replay-store key scope must not trust self-asserted tenants to prevent bypass.

Assert that the other tenant's resource **is not returned, modified, emitted in events, or affected by side effects**, not just the status code.

## 21. Gateways and Proxies: Replay Across Multiple Trust Boundaries

### Architecture A — HMAC Verification at the Gateway

The gateway verifies the MAC, key state, timestamp, and claims the nonce. It then issues a trusted identity assertion to the backend over mTLS or an equivalent channel. The backend **must never trust client-asserted headers** such as `X-Authenticated-Client`.

Tests:

1. Valid-MAC R1 through gateway A → accepted, nonce claimed.
2. Identical R2 through gateway B → rejected, no assertion minted for R2.
3. Client sends forged `X-Gateway-Assertion` or `X-Authenticated-Client` → gateway strips/rejects.
4. Direct backend call from a non-gateway workload → rejected.
5. Internal assertion with wrong issuer/audience/time/body binding → rejected.
6. Internal assertion replayed within TTL → blocked per threat model via `jti`/channel binding or equivalent.

**Do not claim the same client nonce twice** if the gateway already claimed it at the edge and the backend reuses the same replay key, or valid R1 will be flagged as a replay at the backend. If also protecting the gateway→backend hop, use a **separate internal nonce/`jti` namespace**.

### Architecture B — HMAC Verification at the Backend

The gateway only forwards the HTTP request per the canonical contract. The backend computes HMAC and claims the nonce using the shared replay store.

Tests:

- Gateway rewrites `/public/v1/payments` to `/internal/payments`: verifier knows clearly whether external or internal target is signed.
- Proxy alters signed body/headers outside contract → HMAC fails, must not be miscounted as replay success.
- Client spoofs `X-Original-URI` → cannot trick backend into using the spoofed target.
- Replay same signed request through a different gateway → backend rejects because nonce was used.
- HTTP/1.1 ↔ HTTP/2 and duplicate signed headers cause no parser disagreement.

**A positive control through the real proxy is mandatory**. If R1 already failed signature mismatch due to a rewrite, R2 returning 401 does not test replay.

## 22. Replay Detection and Error Semantics in Monitoring

A dashboard should clearly distinguish:

| Internal outcome | Public classification | Meaning |
| --- | --- | --- |
| `SIGNATURE_MISMATCH` | `AUTHENTICATION_FAILED` | Signed bytes/secret mismatch |
| `TIMESTAMP_OUT_OF_WINDOW` | `AUTHENTICATION_FAILED` | Invalid timestamp |
| `REPLAY_DETECTED` | `AUTHENTICATION_FAILED` | Valid MAC yet nonce already used |
| `CREDENTIAL_REVOKED` | `AUTHENTICATION_FAILED` | Key no longer permitted |
| `REPLAY_STORE_UNAVAILABLE` | `AUTHENTICATION_UNAVAILABLE` | Claim outcome cannot be determined |
| `ACCESS_DENIED` | Authorization failure | Valid HMAC, insufficient permissions |
| `IDEMPOTENCY_CONFLICT` | Business conflict | Same intent key with different payload |

Example metrics:

~~~text
hmac_authentication_attempts_total{
  route="payments", result="invalid", reason="replay"
}

hmac_replay_store_operations_total{
  operation="claim", outcome="already_used"
}
~~~

Metric names are **illustrative** and exporter-dependent; tags must be **low cardinality**. Never put raw nonces, shared secrets, full signatures, client IDs/tenant IDs, raw URIs, or bodies into Prometheus labels. Security audits may record correlation IDs and controlled reasons, but **never log secrets, expected MACs, or sensitive bodies**.

A replay spike does not automatically prove an attack: a client SDK might retry with the same nonce, a gateway filter might execute twice, or Redis might be stale/inconsistent. Correlate with deployments, retry/error rates, clock drift, and nonce store health.

### Avoiding Response Oracles

Do not expose fine-grained distinctions like `KEY_NOT_FOUND` vs `NONCE_USED` publicly if unauthenticated callers can probe credential activity. Return a generic public status/body per contract, enforce rate limits, and record internal reasons.

Evaluate timing side channels per threat model; `MessageDigest.isEqual` on MAC bytes does not make the entire HTTP path constant-time.

## 23. Security Tests Are More Than Just Status 401

A high-quality replay test should assert at least **four layers**:

| Layer | What to prove |
| --- | --- |
| Cryptographic | R1 and R2 carry exact same signed bytes; MAC matches under registered secret |
| Replay state | R1 claim = FIRST_USE; R2 = ALREADY_USED; atomic store and sufficient TTL |
| HTTP/security | R1 authenticated, R2 rejected; no principal created for R2 |
| Business | Zero second business effects: DB rows, events, queues, emails, payments |

If you check only that R2 gets 401, an implementation that "always rejects everything" also passes. If you check only that the DB holds one payment, idempotency may be masking a broken replay guard. If you check only `SET NX` in a unit fake, multi-region might still double-accept.

**A test suite must combine a success path, negative replay paths, state assertions, and side-effect assertions.**

### Replay Testing with Large Bodies

Body-size limits and bounded capture must hold on both R1 and R2. A client replaying a large payload could cause DoS if the server buffers unbounded bodies before detecting the duplicate nonce. You may reject malformed/oversized inputs early, yet never record a nonce before a valid MAC; when the body is signed, MAC verification typically completes only after receiving the body per contract.

## 24. Extended Security Replay Test Matrix

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| REPLAY-01 | R1 valid MAC, fresh nonce N | First-use accepted |
| REPLAY-02 | R2 exact copy of R1 within timestamp window | Replay rejected |
| REPLAY-03 | R2 over a different connection, signed bytes preserved | Replay rejected |
| REPLAY-04 | R2 sent concurrently with R1 | Only one claim succeeds |
| REPLAY-05 | 100 requests same nonce/signature in one JVM | One first-use |
| REPLAY-06 | Same signed request across two service instances | Replay rejected on other instance |
| REPLAY-07 | Same signed request across two gateways | Replay rejected domain-wide |
| REPLAY-08 | Same request to two regions | Per global anti-replay guarantee, no double-accept |
| REPLAY-09 | Fresh nonce yet wrong signature | HMAC rejects; nonce not claimed |
| REPLAY-10 | Wrong MAC first, then valid MAC, same nonce | Valid MAC first-use permitted |
| REPLAY-11 | Alter nonce after signing, keep signature | Signature mismatch |
| REPLAY-12 | Alter timestamp after signing, keep signature | Signature mismatch |
| REPLAY-13 | Alter raw body bytes, keep signature | Signature mismatch |
| REPLAY-14 | Alter signed URI/query/method, keep signature | Signature mismatch |
| REPLAY-15 | Too-short/malformed nonce or duplicate header | Parse rejection; no state written |
| REPLAY-16 | Timestamp at lower/upper bounds of W | Matches inclusive/exclusive contract |
| REPLAY-17 | Timestamp too old | Timestamp rejected, not attributed to nonce guard |
| REPLAY-18 | Future timestamp beyond W | Rejected |
| REPLAY-19 | Nonce TTL expires before signature expires | Test FAILS / warns of unsafe configuration |
| REPLAY-20 | Empty vs nonempty body | Raw bytes hashed accurately, R2 exact replay blocked |
| REPLAY-21 | Same nonce, body changed and **re-signed with valid key** | Nonce reuse rejected per scope |
| REPLAY-22 | Same nonce, fresh timestamp, re-signed with valid key | Nonce reuse rejected while record exists |
| REPLAY-23 | Request declares K4 yet signed with K3 | Signature mismatch; no fallback |
| REPLAY-24 | K3 REVOKED, fresh nonce | Key state rejected |
| REPLAY-25 | K3/K4 overlap during rotation | Nonce scoped per contract, revocation honored |
| REPLAY-26 | Client/tenant DISABLED | Rejected by credential/client policy |
| REPLAY-27 | Valid HMAC yet target tenant lacks grant | Authorization denied, no data leak |
| REPLAY-28 | Nonce claimed before business 500 | Nonce stays used; retry uses fresh nonce |
| REPLAY-29 | Retry intent with fresh nonce, same idempotency key | Business effect not duplicated |
| REPLAY-30 | Same idempotency key, different payload | Business conflict |
| REPLAY-31 | Redis `SET NX` times out | Fail closed; do not treat as first-use |
| REPLAY-32 | Redis write succeeds yet ACK lost | Outcome unknown; business not executed |
| REPLAY-33 | Redis failover loses write | Detects violation of global guarantee |
| REPLAY-34 | Redis eviction before TTL | Must not allow old request to replay |
| REPLAY-35 | Replica lag between two regions | No double-accept if global guarantee promised |
| REPLAY-36 | HMAC filter registered twice | Does not cause false replay on R1 itself |
| REPLAY-37 | Servlet ERROR/ASYNC dispatch | Does not re-claim against contract |
| REPLAY-38 | WebFlux `DataBuffer` cancel/error | No memory leak, no principal created |
| REPLAY-39 | Gateway path rewrite | Positive control passes, exact replay fails |
| REPLAY-40 | Client spoofs gateway identity header | Does not bypass HMAC/replay |
| REPLAY-41 | Direct backend access bypassing gateway | Blocked by network/mTLS/assertion policy |
| REPLAY-42 | Internal assertion `jti` replay | Blocked per internal assertion policy |
| REPLAY-43 | Body exceeds size limit | 413, no unbounded buffering or side effects |
| REPLAY-44 | Rate limit returns 429 before verifier | Not confused with replay failure |
| REPLAY-45 | Replay public response exposes `REPLAY_DETECTED`/key state | Security test rejects policy-violating leak |
| REPLAY-46 | Log contains raw secret/signature/body | Security test fails |
| REPLAY-47 | HMAC disabled on new route | Synthetic probe must detect bypass |
| REPLAY-48 | R1 succeeds yet event publisher fires twice from R2 | Test FAILS: duplicate business side effect |

### Layering Strategy

- **Unit:** REPLAY-01–05, 09–19, 21–22; fixed Clock, fake store, or pure verifier.
- **Integration:** REPLAY-06–07, 23–30, 36–38; Spring Security + real Redis + DB/event fixture.
- **Distributed/fault injection:** REPLAY-08, 31–35; proxy, Redis topology/failover.
- **Security/E2E:** REPLAY-39–48; gateway trust, side effects, leakage, protected-route bypass.

Do not force every test into a single JUnit class; what matters is that each security requirement has **independent evidence** and false positives are controlled.

## 25. Fault Injection: Distinguishing Replay from Dependency Unavailable

A hard problem: Redis receives `SET NX` and may have written the key, yet the response back to the verifier times out. The outcome is **indeterminate**; never treat the request as first-use and execute business logic.

~~~mermaid
sequenceDiagram
    participant V as HMAC Verifier
    participant R as Redis Primary
    participant B as Business
    V->>R: SET nonce NX PX
    R->>R: May have written
    R--xV: Network timeout / lost response
    V-->>V: UNKNOWN, fail closed
    Note over B: Never invoke business when outcome is unknown
~~~

Tests:

1. Real Redis unavailable **before receiving command** → 503, no business.
2. Command committed yet response dropped → 503/unknown, no business.
3. Redis explicitly returns `ALREADY_USED` → 401/replay, no business.
4. Redis restart/failover → verify nonce records are not lost before signatures expire if guaranteed.
5. Replay store full and evicting → test retention / fail closed.
6. Multiple instances claiming across production topology → no double first-use.

**Never** automatically re-send the claim command and interpret `false` as an attacker replay. The security outcome of the prior claim attempt is ambiguous; the public response should reflect a dependency failure per policy.

## 26. Implementation Bugs Replay Tests Must Catch

### 26.1. Not Signing the Nonce

An attacker can swap the nonce in the header while keeping the signature for method/body. Negative test `tamper nonce, keep signature` must reject.

### 26.2. Recording Nonce Before Verifying MAC

An attacker without the secret can hijack the nonce of a legitimate request. Test `wrong-MAC first, right-MAC second` must pass on the second step.

### 26.3. Using `GET` Then `SET`

Two concurrent requests both see the key missing. Concurrency/fault-injection tests must catch the double first-use.

### 26.4. Using a Per-Node Local `HashSet`

A request replayed to another node is accepted. Multi-instance tests with the same nonce must fail on this implementation.

### 26.5. TTL Shorter Than Timestamp Window

The nonce key expires while the request is still valid; replaying after TTL succeeds. Future-boundary tests expose this bug.

### 26.6. Failing Open on Replay Store Timeout

A pattern like `catch(Exception) { return authenticated(); }` is a critical vulnerability. Fault injection must verify zero business execution and 503/appropriate failure.

### 26.7. Caching "HMAC Valid" by Signature

If a repeated request with the same signature is marked authenticated from cache, the replay guard can be bypassed. R2 exact-copy tests must fail even on a cache hit.

### 26.8. Deleting Nonce on Controller Error

An event/DB side effect may already have occurred before the error. Testing a business 500 followed by replaying R1 must still reject.

### 26.9. Checking Only HTTP Status

An "always reject" filter also makes R2 return 401; a **positive control** must succeed first.

### 26.10. Trusting Self-Asserted Gateway Headers

Direct backend routes or spoofed `X-Authenticated-Client` headers can bypass HMAC altogether. Gateway-trust and direct-access negative tests are mandatory.

### 26.11. Skipping Authorization Because MAC/Nonce Passed

A valid HMAC does not grant access to another tenant. Dedicated grant/resource tests are required.

### 26.12. Double Registration of the HMAC Filter

R1 can be claimed twice within the same request; filter-registration and dispatch tests catch false replays.

### 26.13. Relying on Business Idempotency Instead of a Nonce Guard

Payments are not duplicated, yet HTTP replays still authenticate—exploitable on other endpoints lacking idempotency. Test the internal replay outcome independently.

### 26.14. Reusing Nonces Across Key Rotation

Clients should generate a fresh nonce per attempt; replay scope must be clearly defined across versions to avoid self-DoS or bypass via key ID switching.

## 27. Pre-Production Acceptance Test Checklist

- [ ] Defined HMAC canonical contract, signed method/URI/headers/body, timestamp, and nonce.
- [ ] Independent test signer creates signatures with the right secret, key ID, and raw bytes.
- [ ] Positive control R1 with a fresh nonce authenticates and is authorized for the sandbox action.
- [ ] Exact replay R2 uses **identical signed bytes and signature** while the timestamp is still valid.
- [ ] R2 is rejected at the nonce guard; no authenticated principal or business side effect is created.
- [ ] Internal reasons distinguish `REPLAY_DETECTED`, `SIGNATURE_MISMATCH`, and `TIMESTAMP_OUT_OF_WINDOW`.
- [ ] Nonce is never claimed on bad MAC; test wrong-MAC first → right-MAC same nonce.
- [ ] Nonce claim uses atomic insert-if-absent + TTL; never `GET` then `SET`.
- [ ] TTL covers the full timestamp acceptance window including future timestamps and clock skew.
- [ ] Replay scope uses verified credential/client identity, never opening arbitrary namespaces per tenant.
- [ ] Multi-node/gateway/region tests reflect real global guarantees and failover topology.
- [ ] Redis failure/timeout/unknown outcome always fails closed, never falling back to a local store.
- [ ] Key rotation looks up exact secret/version; REVOKED keys are rejected.
- [ ] Nonce is not deleted on authorization/business failures; retries use separate idempotency.
- [ ] Gateway rewrites/canonical targets are tested with both positive and negative cases on the same path.
- [ ] Backend distrusts client-supplied forwarded/identity headers; internal assertions bind to the request.
- [ ] Spring MVC filter is not double-registered; controller receives the exact replayable body.
- [ ] WebFlux `DataBuffer` enforces size limits and release/cancel handling; no blocking Redis on the event loop.
- [ ] No 2xx or business side effect on invalid MAC, replay, store error, or revoked key.
- [ ] Valid HMAC ≠ authorized: tenant/action/resource policies have dedicated tests.
- [ ] Public errors leak no key/nonce/replay state; logs/metrics contain no secrets/signatures/raw bodies.
- [ ] Security tests assert DB/events/outbox, not merely HTTP status codes.
- [ ] Synthetic probes detect new routes that bypass the HMAC filter.
- [ ] Concurrency and fault-injection tests run in CI / authorized test environments, never with production payments.
- [ ] Regression tests re-run after changes to gateway, signer SDK, key rotation, Redis topology, or framework.

**A replay attack test is not a test of recomputing an HMAC.** It must prove that **a validly signed request over valid data can be used at most once within the published anti-replay scope**; every subsequent copy, even arriving concurrently or through another gateway, must be rejected with zero side effects. A sound design combines a signed canonical request, timestamp window, atomic nonce claim/retention, fail-closed handling, key lifecycle, and independent authorization; for business retries, add idempotency rather than reusing old HMAC evidence.
