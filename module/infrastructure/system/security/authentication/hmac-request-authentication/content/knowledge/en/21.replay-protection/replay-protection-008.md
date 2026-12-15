# Replay in a cluster

When an HTTP API uses HMAC, the client computes a signature from a **shared secret** and a **canonical request** including components defined by the signing contract, such as method, URI, signed headers, and body digest. If a signed request is re-sent verbatim, the HMAC can still match because the message bytes and secret have not changed. That is **replay**: an old request is accepted again when the system expects single use.

When an application runs on a **cluster of multiple JVMs, pods, gateways, or regions**, storing nonces in per-node memory easily fails: the first request hits node A, the duplicate hits node B; both see the nonce as "unused." The **Replay in a cluster** lesson focuses on building a **shared, atomic, and sufficiently durable admission decision**, while explaining limitations when Redis/SQL failovers and replication are inconsistent.

The lesson belongs to the **Replay protection** chapter in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers designing HTTP request authentication with HMAC, shared secrets, and canonical requests, alongside practicing timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

> **Principle:** Every verifier able to receive the same signed request must share **the same replay authority or an equivalently consistent ownership mechanism**. Checking that a nonce does not exist and recording it must be **atomic**. Nonce durability across failovers must be evaluated separately: an atomic `SET NX EX` on a Redis primary **does not automatically guarantee** acknowledged writes survive every failover.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish HMAC verification, timestamp freshness, replay admission, authorization, and idempotency.
2. Reproduce replays slipping past **per-node nonce caches** or non-atomic check-then-set logic.
3. Design a replay namespace using protocol version, audience, credential, and nonce.
4. Use an **atomic insert-if-absent with TTL** to prevent races across a cluster.
5. Compute nonce retention from maximum request age, future skew, and clock margins.
6. Analyze Redis Cluster hash slots, primary/replica replication, failover, and multi-region eventual consistency.
7. Design a Java 17 replay gate returning CLAIMED/REPLAY/UNKNOWN.
8. Test concurrency across nodes, crashes, outages, evictions, clock skew, and gateway retries.
9. Integrate key rotation, signed audiences, principals, and authorization.
10. Avoid confusing single-admission nonces with **business exactly-once effects**.

## 2. Why does HMAC remain valid when a request is replayed?

Sample request:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256-tag>

{"paymentId":"P42","amount":500000}
~~~

Illustrative signing contract:

~~~text
HMAC-REQUEST-V1
POST
/v1/payments

audience:payments-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1800000030
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<hex-sha256-of-exact-raw-body>
~~~

The verifier computes `expectedTag = HMAC-SHA256(secret, canonicalBytes)` and compares it against `presentedTag` after strict Base64URL decoding. If an attacker captures and re-sends **all exact bytes**:

~~~text
method + URI + signed headers -> unchanged
raw body bytes               -> unchanged
timestamp + nonce            -> unchanged
HMAC input                   -> unchanged
expectedTag                  -> unchanged
presentedTag                 -> unchanged
~~~

HMAC still matches. The timestamp may still sit inside the acceptance window. **Only the replay store knows the nonce was used previously**.

### 2.1. Defense layers do not replace each other

| Layer | Checks | Does not automatically guarantee |
| --- | --- | --- |
| HMAC | Caller possesses shared secret and signed request is unaltered | Request was never sent before |
| Signed timestamp | Signing time is inside freshness window | Not re-sent within the window |
| Signed nonce + shared replay store | Nonce has not been claimed in scope | Business action not repeated with a fresh nonce |
| Key status/audience | Credential is permitted for this service | Permission across all resources |
| Authorization | Principal has action/resource/tenant access | Operation ID is not double-executed |
| Idempotency | Same operation/event causes no duplicate policy-violating effects | Does not replace cryptographic authentication |

Signing the nonce is critical. If a nonce is merely placed in headers **outside the signed set**, an attacker can swap nonces while preserving the HMAC of everything else. Timestamps must likewise be bound into the signature.

## 3. Why do local nonce caches fail in a cluster?

~~~mermaid
flowchart LR
    C[HTTP client] --> G[Gateway / Load balancer]
    G --> A[Verifier A]
    G --> B[Verifier B]
    A --> CA[Nonce Map A]
    B --> CB[Nonce Map B]
~~~

Suppose each JVM holds:

~~~java
ConcurrentHashMap<String, Long> localSeen = new ConcurrentHashMap<>();
~~~

Timeline:

~~~text
T1: Request R with nonce N reaches node A
T2: A computes HMAC -> PASS
T3: N absent in map A
T4: A inserts N into map A and admits R

T5: Attacker or gateway re-sends R to node B
T6: B computes HMAC -> PASS
T7: N absent in map B
T8: B inserts N into map B and also admits R
~~~

The two JVMs share zero state. Even using `ConcurrentHashMap` properly **does not create cluster-wide visibility**.

### 3.1. Check-then-insert also races inside one JVM

~~~java
// Wrong: two threads can both observe missing.
if (!localSeen.containsKey(key)) {
    localSeen.put(key, nowSeconds);
    executeBusinessAction();
}
~~~

Within one JVM, `putIfAbsent` fixes local check-and-insert races. Yet multi-JVM production needs a **node-shared replay authority**.

### 3.2. Sticky sessions are not strong enough for replay protection

- Load balancers reroute on restarts, scaling, or failovers.
- Attackers can open fresh connections or route through different gateways.
- Gateway retries rarely guarantee hitting the same backend.
- Multiple regions/ingresses do not necessarily share sticky cookies.
- Clients can drop cookies, and cookies are not part of signed requests.

Sticky routing can assist an ownership scheme **if proven unbypassable**, yet by default never replaces a shared replay gate.

## 4. The admission problem: only one request may "win"

Conceptual API:

~~~text
claimOnce(namespace, nonce, ttl):
    if key is absent:
        atomically insert key with expiration
        return CLAIMED
    if key exists:
        leave its TTL unchanged
        return REPLAY
    if outcome is unknown or store cannot be trusted:
        return UNKNOWN
~~~

Expectation:

~~~text
Verifier A: claim(N) -> CLAIMED
Verifier B: claim(N) -> REPLAY
Verifier C: claim(N) -> REPLAY
~~~

Or B wins while A/C lose. What must never happen in a **consistent replay authority** is both A and B returning CLAIMED for the same key within the same validity window.

### 4.1. Properties to specify

1. **Atomicity:** The "absent → present" transition is an uninterruptible step.
2. **Shared visibility:** All relevant verifiers observe the same decision.
3. **Retention:** Keys are never lost while signed requests remain fresh.
4. **Durability:** If the system requires anti-replay across failovers, successful claims must survive failures per policy.
5. **Partition behavior:** Without a trusted authority, requests follow the published fail-closed/availability policy.
6. **Namespace correctness:** Zero delimiter collisions or cross-service confusion.
7. **Audit and monitoring:** Metrics separate MAC failures, REPLAY, UNKNOWN, and storage issues.

**Atomicity on a current primary** does not automatically imply **durability/linearizability across every replica failover**.

### 4.2. When is a nonce considered spent?

A clean, auditable policy: once HMAC is valid, timestamp is fresh, and the nonce is claimed successfully, **the nonce is spent**, even if authorization or business handlers fail afterward. Never delete nonces upon exceptions; a side effect may have committed before a timeout.

If complex retry semantics are needed, use operation status and transactional idempotency rather than weakening replay admission.

## 5. Properly scoped replay namespaces

A replay key:

~~~text
hmac-replay:v1:payments-api:partner-a-k3:6bfb21974a08417199273b09ca49a3ec
~~~

| Component | Meaning |
| --- | --- |
| `hmac-replay` | Prefix avoiding collisions with other caches |
| `v1` | Protocol/signing contract version |
| `payments-api` | Server-verified audience |
| `partner-a-k3` | Key ID selecting the exact record/secret |
| Nonce | 16-byte random nonce in lowercase hex |

### 5.1. Why is path usually omitted from the key?

If keys include `method + path + nonce`, the same nonce can be reused across different endpoints. If the contract wants **one unique nonce across all requests of a credential**, use `audience + keyId + nonce`. Use per-route nonce scopes only with clear justification and documentation.

### 5.2. Key ID vs. principal ID

- Scoped by **key ID**: k2 and k3 during rotation have separate replay namespaces.
- Scoped by **principal ID**: a nonce used under k2 is forbidden under k3 as well.

Both can be valid designs. This lesson uses **audience + key ID + nonce** so each key record selects an explicit secret. Requiring uniqueness across credentials calls for an explicitly versioned contract update and tests.

### 5.3. Never trust client-declared namespaces

Servers must obtain audience from trusted routing/key policies, check the HMAC-signed key ID, and validate the nonce (e.g., `[0-9a-f]{32}`). If key IDs permit `:` or arbitrary characters, use length-prefixing/structured encoding so distinct tuples cannot produce identical key strings.

## 6. Nonce TTL and timestamp windows in a cluster

Let:

- `t_s` be signed Unix seconds.
- `t_now` be the verifier's clock.
- `A` be **max past age**, e.g., 300 seconds.
- `F` be **allowed future skew**, e.g., 30 seconds.
- `M` be margin for clock drift, latency, and expiration jitter.

Freshness:

\[
t_{\mathrm{now}} - A \le t_s \le t_{\mathrm{now}} + F
\]

For a signed timestamp, the window during which it can be accepted is:

\[
t_s-F \le t_{\mathrm{now}} \le t_s+A
\]

Thus a conservative fixed TTL computed from claim time is typically:

\[
\text{nonceTtl} \ge A+F+M
\]

### 6.1. Replay gap when TTL is too short

~~~text
At first admission: server now = T0
Signed timestamp: ts = T0 + 30
Max age A = 300s
Future skew F = 30s

If nonce TTL=300:
  replay record expires at T0+300
  signed request is fresh through T0+330
~~~

From `T0+300` to `T0+330` the request remains fresh yet the nonce has vanished. Even a cluster with shared Redis and atomic claims can **re-admit the nonce**.

The example chooses `M=30` → TTL=360 seconds. Margins must be derived from clock-skew assumptions and real operations, never copied as a universal constant across APIs.

### 6.2. Inclusive boundaries

If freshness uses `≤`, a timestamp at exactly `t_s+A` is still fresh. Never let TTL expire right at the edge while a request can still pass. Budget for cross-node clock drift, storage clocks, and delay between timestamp check and claim.

### 6.3. Clocks and timezones

- Use UTC epoch seconds, independent of display timezones.
- Monitor NTP/clock synchronization across nodes.
- Never use `System.nanoTime()` for comparing Unix timestamps; that is monotonic/relative process time.
- Test skew across nodes and boundaries `t_s-F`, `t_s+A`.
- If a queue can hold a request long between freshness check and nonce claim, re-check at the admission boundary or enforce bounded timeouts/delays.

### 6.4. Absent nonce does not prove a timestamp is fresh

After TTL expiration, replay keys may be gone. Verifiers must still check **signed timestamps on every request**; never query the store and treat absence as a valid request.

## 7. Redis atomic claims using SET NX EX

One command:

~~~redis
SET hmac-replay:v1:payments-api:partner-a-k3:6bfb21974a08417199273b09ca49a3ec seen NX EX 360
~~~

- `SET` creates the key.
- `NX` creates only when the key does not exist.
- `EX 360` sets TTL **in the same operation**.
- Returns success when a fresh nonce is claimed; returns key-already-exists for spent nonces.
- Duplicates **do not extend TTL**.

### 7.1. Two wrong patterns

**Wrong:**

~~~text
GET nonceKey -> missing
SET nonceKey seen EX 360
~~~

Two nodes can both see missing before either writes.

**Wrong:**

~~~text
SETNX nonceKey seen
EXPIRE nonceKey 360
~~~

If the process crashes between the two commands, the key can live forever, breaking capacity plans. Single-command `SET NX EX` is simpler and safer.

### 7.2. Redis Cluster single-key atomicity

Redis Cluster distributes keys across hash slots. A `SET NX EX` on one key executes atomically on the primary owning that slot. Cluster-aware clients must follow `MOVED`/`ASK` redirects and route all requests for the same key to the proper authority.

That **does not** turn separate Redis clusters into one shared replay store, nor guarantee durability across failovers.

### 7.3. Replication/failover: ACKs can be lost

Timeline:

~~~text
1. Verifier A SET NX EX N on primary P -> OK.
2. A admits signed request R.
3. P fails before replica Q has received the nonce write.
4. Q becomes primary.
5. Verifier B retries same R.
6. Q has no nonce N -> SET NX EX -> OK.
7. R may be admitted twice across failover.
~~~

**Conclusion:** Atomicity on a single primary does not promise durable nonces across every failover under asynchronous replication.

Replication acknowledgment/persistence tools can **reduce exposure** depending on failure modes, yet do not automatically establish strong linearizability across all partitions. If business criticality demands high guarantees, choose storage/commit models with commensurate consistency/durability and test primary crashes right after ACK.

### 7.4. Premature eviction before TTL

If Redis evicts nonce keys under memory pressure, still-valid signed requests can pass again. Enforce capacity planning, monitor `evicted_keys`, and prohibit silently dropping live nonces. When the store lacks capacity to claim safely, **fail closed** for sensitive APIs.

## 8. Multi-region and eventual consistency

~~~mermaid
flowchart TB
    C[Client / replay actor] --> L[Global load balancer]
    L --> A[Verifier Region A]
    L --> B[Verifier Region B]
    A --> SA[Replay store A]
    B --> SB[Replay store B]
    SA <-->|Eventual replication| SB
~~~

If R reaches A and B before replication:

~~~text
T1: A sees N absent -> inserts N -> ACCEPT
T2: B has not yet received N
T3: B sees N absent -> inserts N -> ACCEPT
T4: A/B eventually converge, but two admissions already happened
~~~

**Eventual convergence cannot undo already executed business effects.**

### 8.1. Architectural options

| Design | Advantages | Limits/trade-offs |
| --- | --- | --- |
| Single global replay authority | One consistent decision | Network latency and availability |
| Home region per credential | One owner handles that scope | Routing, failover, and fencing complexity |
| Unique key in durable DB | Admission tied to DB commit | Storage/throughput/cleanup costs |
| Consensus/quorum authority | Can achieve strong consistency across partitions under assumptions | Complexity/availability trade-off |
| Independent regional stores | Low latency | Risk of double admission prior to replication |

When home-region ownership shifts from A to B, enforce **fencing** so the old owner stops admitting nonces. Without fencing, split-brain can leave both acting as authority.

## 9. SQL unique constraints as another authority

An illustrative replay table:

~~~sql
CREATE TABLE hmac_replay_nonce (
    namespace VARCHAR(200) NOT NULL,
    nonce_hex CHAR(32) NOT NULL,
    claimed_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    PRIMARY KEY (namespace, nonce_hex)
);
~~~

Use **INSERT** with a unique constraint as the arbiter. Of two transactions racing on the same key, only one commits per the chosen DB's guarantees. Never replace uniqueness with `SELECT` followed by `INSERT` because of races.

This is a conceptual model; SQL dialects, isolation levels, primary/replica failovers, and durability depend on the DB and configuration. Background cleanup must delete rows **after** the safe retention deadline; deleting early breaks replay protection.

### 9.1. Databases also require failover analysis

A unique constraint on a primary does not answer whether replica failover drops acknowledged commits. Inspect the real database's replication mode and consistency guarantees. Storage choice and business criticality govern trade-offs.

### 9.2. An admission record differs from a business operation record

A nonce key only states "signed request with nonce N was admitted." The same payment ID can be re-sent **with a fresh nonce**. A unique business operation ID and transactional idempotency store are still required to prevent double-charging.

## 10. Java 17: replay admission contract

Never couple business logic directly to a specific Redis client API. Extract a replay store interface with explicit outcomes:

~~~java
import java.time.Duration;

public interface ReplayStore {
    enum ClaimResult {
        CLAIMED,  // Fresh nonce, recorded with TTL.
        REPLAY,   // Nonce already claimed; TTL unchanged.
        UNKNOWN   // Store outage, timeout, or indeterminate write outcome.
    }

    ClaimResult claimOnce(String replayKey, Duration ttl);
}
~~~

**Prerequisite:** `CLAIMED` reflects the adapter outcome only at the **guarantee level actually delivered by the storage deployment**. Do not let a Redis adapter acknowledging from a single primary claim cluster-wide durability across every failover.

### 10.1. Namespace and TTL policy

~~~java
import java.time.Duration;
import java.util.regex.Pattern;

public final class ReplayPolicyV1 {
    public static final long MAX_PAST_AGE = 300;
    public static final long FUTURE_SKEW = 30;
    public static final long SAFETY_MARGIN = 30;

    public static final Duration NONCE_TTL = Duration.ofSeconds(
            MAX_PAST_AGE + FUTURE_SKEW + SAFETY_MARGIN);

    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,80}");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private ReplayPolicyV1() {}

    public static String storageKey(String keyId, String nonce) {
        if (keyId == null || !KEY_ID.matcher(keyId).matches()
                || nonce == null || !NONCE.matcher(nonce).matches()) {
            throw new IllegalArgumentException("Invalid replay identity");
        }
        // Trusted audience is resolved from service/key registry.
        return "hmac-replay:v1:payments-api:" + keyId + ":" + nonce;
    }
}
~~~

Illustrative code for service `payments-api`. In real systems, replay namespaces must align with how the verifier validates signed audiences and credential scopes.

### 10.2. Timestamp freshness with testable Clock

~~~java
import java.time.Clock;

public final class FreshnessV1 {
    private FreshnessV1() {}

    public static boolean isFresh(long signedTimestamp, Clock clock) {
        long now = clock.instant().getEpochSecond();
        if (signedTimestamp < 0 || now < 0) {
            return false;
        }

        try {
            long oldest = Math.subtractExact(
                    now, ReplayPolicyV1.MAX_PAST_AGE);
            long newest = Math.addExact(
                    now, ReplayPolicyV1.FUTURE_SKEW);
            return signedTimestamp >= oldest
                    && signedTimestamp <= newest;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }
}
~~~

`Clock.fixed(...)` is very helpful for boundary tests. Never use `LocalDateTime` and default timezones to interpret Unix epoch seconds.

The HTTP adapter must parse `X-Timestamp` using **the exact signed syntax** (e.g., rejecting leading zeros, `+` signs, extraneous characters, numbers overflowing `long`, or milliseconds mistaken for seconds). If the client signs `00123` while the server parses `123` and re-serializes, canonical bytes diverge.

### 10.3. Replay gate called only after MAC

~~~java
import java.time.Clock;

public final class ReplayGateV1 {
    public enum Decision {
        ALLOW, REPLAY, STALE, STORE_UNAVAILABLE
    }

    private final ReplayStore store;
    private final Clock clock;

    public ReplayGateV1(ReplayStore store, Clock clock) {
        this.store = store;
        this.clock = clock;
    }

    /**
     * PRECONDITION:
     * - HTTP request already validated and canonicalized.
     * - Key record, status, audience already verified.
     * - Expected HMAC tag already matched presented signature.
     * - keyId, timestamp, nonce are signed fields.
     */
    public Decision admitVerified(
            String keyId, String nonce, long signedTimestamp) {

        if (!FreshnessV1.isFresh(signedTimestamp, clock)) {
            return Decision.STALE;
        }

        String key = ReplayPolicyV1.storageKey(keyId, nonce);
        final ReplayStore.ClaimResult result;

        try {
            result = store.claimOnce(key, ReplayPolicyV1.NONCE_TTL);
        } catch (RuntimeException unknownFailure) {
            return Decision.STORE_UNAVAILABLE;
        }

        if (result == ReplayStore.ClaimResult.CLAIMED) {
            return Decision.ALLOW;
        }
        if (result == ReplayStore.ClaimResult.REPLAY) {
            return Decision.REPLAY;
        }
        return Decision.STORE_UNAVAILABLE;
    }
}
~~~

This is not a full HMAC verifier. The method **accepts only requests that have passed MAC** and consults the replay store to decide admission. If code invokes `admitVerified` right after parsing `X-Key-Id` and `X-Nonce` without verifying the MAC, an attacker can send self-declared values to **poison the replay store**, blocking legitimate requests.

### 10.4. Safe HTTP middleware order

~~~mermaid
flowchart TD
    A[HTTP Request] --> B[Validate framing, signed headers, limits]
    B --> C[Parse key ID, timestamp, nonce, signature]
    C --> D[Lookup exact trusted key record]
    D --> E[Canonicalize method, path, query, signed headers, raw body digest]
    E --> F[Compute expected HMAC and compare full tag]
    F --> G{HMAC valid?}
    G -- No --> X[Reject]
    G -- Yes --> H{Signed timestamp fresh?}
    H -- No --> X
    H -- Yes --> I[Atomic claim nonce in shared authority]
    I --> J{Result}
    J -- REPLAY or UNKNOWN --> X
    J -- CLAIMED --> K[Trusted principal from credential]
    K --> L{Authorize action, resource, tenant?}
    L -- No --> Y[Reject authorization]
    L -- Yes --> M[Business operation + idempotency]
~~~

Cheap checks (length, far-out timestamps) can run before HMAC to save CPU; yet **never record nonce state for unauthenticated requests**.

## 11. Java 17: illustrative Redis adapter

In a real Redis client, the command must have semantics equivalent to:

~~~redis
SET <replay-key> seen NX EX <ttl-seconds>
~~~

Application interface to avoid coupling the lesson to a specific library version:

~~~java
public interface RedisCommandAdapter {
    enum Status {
        INSERTED, ALREADY_EXISTS, UNCERTAIN
    }

    Status setNxEx(String key, String value, long seconds);
}
~~~

Adapter:

~~~java
import java.time.Duration;

public final class RedisReplayStore implements ReplayStore {
    private final RedisCommandAdapter redis;

    public RedisReplayStore(RedisCommandAdapter redis) {
        this.redis = redis;
    }

    @Override
    public ClaimResult claimOnce(String key, Duration ttl) {
        if (ttl == null || ttl.isZero() || ttl.isNegative()
                || ttl.getSeconds() < 1) {
            throw new IllegalArgumentException("Invalid TTL");
        }

        // MUST be ONE Redis SET ... NX EX ... operation
        var status = redis.setNxEx(key, "seen", ttl.getSeconds());

        return switch (status) {
            case INSERTED -> ClaimResult.CLAIMED;
            case ALREADY_EXISTS -> ClaimResult.REPLAY;
            case UNCERTAIN -> ClaimResult.UNKNOWN;
        };
    }
}
~~~

Redis libraries (Lettuce/Jedis/Spring Data Redis) differ in API; this code is an **integration skeleton**, not a copy-paste production client call.

Ensure the adapter handles:

- Redis Cluster `MOVED`/`ASK` redirects.
- Timeouts, reconnects, and retries.
- Primary promotion/failover.
- Indeterminate write outcomes if responses are lost.
- Real consistency/durability guarantees, not just return codes.

### 11.1. UNKNOWN does not mean "not written"

Example:

~~~text
T1 client sends SET NX EX N
T2 Redis writes N
T3 Redis response is lost
T4 client reports timeout
~~~

The application cannot know whether the nonce was recorded. Blindly retrying or granting admission undermines admission semantics. In sensitive APIs, treat the outcome as `UNKNOWN` and **never execute business actions**.

If clients need business retries, provide an operation-status lookup, fresh signed requests with new nonces, and business idempotency to prevent duplicate side effects.

### 11.2. Never fail open in catch blocks

~~~java
// Wrong if the API requires strong replay protection.
try {
    return replayStore.claimOnce(key, ttl);
} catch (RuntimeException ignored) {
    return ReplayStore.ClaimResult.CLAIMED;
}
~~~

This opens a bypass right when the system degrades. Implement error classification, metrics/alerts, and **fail closed** per security requirements, even if valid requests are rejected during outages.

## 12. Java 17: testing concurrency with a fake store

A test fake can use `ConcurrentHashMap.putIfAbsent` for **single-process unit tests**:

~~~java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryFakeReplayStore implements ReplayStore {
    private final ConcurrentHashMap<String, Boolean> used =
            new ConcurrentHashMap<>();

    @Override
    public ClaimResult claimOnce(String key, Duration ttl) {
        // Test-only: no TTL, no cluster visibility.
        return used.putIfAbsent(key, Boolean.TRUE) == null
                ? ClaimResult.CLAIMED
                : ClaimResult.REPLAY;
    }
}
~~~

Never ship this fake to multi-node production. It does not simulate Redis failover, eviction, replicas, or clocks.

### 12.1. Twenty threads racing on the same nonce

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ReplayClaimRaceDemo {
    public static void main(String[] args) throws Exception {
        ReplayStore store = new InMemoryFakeReplayStore();
        String key = "one-namespace:one-nonce";
        int workers = 20;

        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(workers);

        try {
            var futures =
                    new ArrayList<Future<ReplayStore.ClaimResult>>();

            for (int i = 0; i < workers; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return store.claimOnce(
                            key, Duration.ofSeconds(360));
                }));
            }

            ready.await();
            start.countDown();

            int winners = 0;
            for (var f : futures) {
                if (f.get() == ReplayStore.ClaimResult.CLAIMED) {
                    winners++;
                }
            }
            if (winners != 1) {
                throw new AssertionError(
                        "Expected exactly one winner: " + winners);
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This illustrates atomicity within one JVM. To test a **cluster**, run multiple app processes/containers submitting claims to **the same Redis/SQL authority**. A two-thread test on a shared map does not prove cross-pod replay protection.

### 12.2. Fake returning UNKNOWN for negative tests

Build a test double returning `UNKNOWN` or throwing an exception, then assert `ReplayGateV1` returns `STORE_UNAVAILABLE` and **the business handler does not run**. Also test stale timestamps: ensure the store is not called once freshness fails.

## 13. Crashes, retries, and business idempotency

Consider the sequence:

~~~text
T1  signed request R (nonce N1) -> HMAC valid
T2  replay store claims N1 -> success
T3  payment P42 committed
T4  server crashes before HTTP response
T5  client retries verbatim R (nonce N1)
T6  replay store sees N1 -> reject replay
~~~

This is valid behavior under a single-use nonce contract. Clients need operation status via idempotency keys or operation lookup.

If a client swaps nonce to N2 and signs a new request for the same `paymentId`, the replay gate can pass it through, so the business layer needs **durable idempotency**.

### 13.1. Comparing two key types

| Key | Where used | Meaning |
| --- | --- | --- |
| `audience:keyId:nonce` | Replay store | Signed request freshness/one-time admission |
| `principalId:paymentId` | Business store | Business operation runs at most once per policy |
| `eventId:consumerId` | Event consumer | Event deduplication |
| `keyId` | Credential registry | Secret, algorithm, principal, audience, lifecycle |

Since the idempotency key affects semantics, it **must be signed** or placed inside the signed body, and the server must enforce unique business keys/transactional outcomes.

### 13.2. Do not delete nonces on business failure

A timeout does not tell whether a payment committed. Deleting a nonce simply because an API returned 500 can let old requests re-run. Instead use operation status/idempotent retries or a dedicated business state machine.

### 13.3. Transactional outbox and external side effects

In workflows combining message publishing, DB writes, and downstream calls, idempotency must respect transaction boundaries. Transactional outboxes and unique operation IDs prevent duplicate events or enable safe reprocessing. A nonce store does not replace these mechanisms.

## 14. Gateways, reverse proxies, and replay ownership

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier cluster
    participant S as Replay store
    participant B as Business service

    C->>G: HTTPS signed request
    G->>V: Forward signed components
    V->>V: Canonicalize, HMAC verify, freshness
    V->>S: Atomic claim nonce
    S-->>V: CLAIMED / REPLAY / UNKNOWN
    V->>B: Authenticated principal if admitted
    B->>B: Authorization and idempotent operation
~~~

### 14.1. Verifier at the gateway

The gateway checks HMAC and claims the nonce **before** rewrites affecting signed method/path/body. The backend must trust the gateway's principal only across an authenticated internal channel; block direct bypasses and strip client-sent identity headers.

Gateways are also clustered: all gateway nodes must share a replay authority.

### 14.2. Verifier at the backend

The gateway must preserve signed fields or pass an explicit, versioned, trusted canonical mapping. Never trust Internet-sent `X-Original-URI` or `X-Forwarded-*`. Backend nodes share the replay authority.

### 14.3. Double verification must not mean double admission

If the gateway already claimed the nonce and the backend claims the same nonce again in the same namespace, the backend will reject valid requests as replays. Designate **one replay admission owner**. Downstream layers may re-verify signatures for defense in depth, yet must never re-claim without an explicit internal trust-boundary contract.

### 14.4. Gateway retrying verbatim signed requests

A gateway sends R to a backend, times out, and retries R on another node. If the first attempt claimed the nonce, the retry must be flagged as replay. That is not an HMAC bug. Business idempotency/operation-status APIs must help clients discover outcomes.

### 14.5. HTTP framing and canonical path/query

Proxies may alter `Content-Length`, translate HTTP/1.1 ↔ HTTP/2, or strip path prefixes. HMAC verifiers and routers must interpret **the exact same signed semantics**, hashing raw body content bytes per contract. If a proxy re-serializes JSON, canonical body digests diverge. Fix these mismatches directly; never relax the replay gate over signature mismatches.

## 15. Key rotation and cross-service replay

During rotation:

~~~text
partner-a-k2 -> RETIRING, secret v2
partner-a-k3 -> ACTIVE, secret v3
~~~

Each key ID maps to the **exact secret/algorithm/audience/principal** of its key record. Nonce namespaces scoped by key ID hold separate states for k2 and k3.

- While k2 is in overlap: retain k2 nonces for the full timestamp freshness window.
- Once k2 is globally revoked: reject k2 requests regardless of nonce entry state.
- New k3: uses new key record, new secret, and k3 nonce namespace.
- Never try multiple secrets under one key ID until a MAC matches; doing so muddies credentials and revocation.

### 15.1. Signed audience matters

If orders and payments share a secret yet canonical requests fail to bind audience, requests can be transplanted across services. Including audience in the replay key **does not fix** missing audience binding. Sign audience/authority per contract, verify key records authorize the target, and ensure actual routes match.

## 16. Authorization does not come from a replay claim

A tenant A client can sign:

~~~http
POST /v1/tenants/B/payments HTTP/1.1
X-Key-Id: tenant-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag-under-tenant-A-secret>
~~~

Valid HMAC, fresh timestamp, and unused nonce **do not grant tenant A permission to execute tenant B's payments**. The server must derive principal from the trusted key registry post-authentication, resolve the resource from validated routing/requests, and authorize action/resource/tenant.

Never treat caller-declared `X-Role`, `X-Tenant-Id`, or `X-Authenticated-User` as authorization grants, even if those headers are signed. HMAC authenticates the request; it **does not authorize the request's claims**.

## 17. Capacity planning and observability

Approximate active nonce entries:

\[
\mathrm{entries} \approx \mathrm{acceptedRequestsPerSecond}\times \mathrm{nonceTtlSeconds}
\]

For instance, 5,000 accepted requests/second with a 360-second TTL → roughly **1,800,000 entries**, before counting key bytes, values, TTL metadata, fragmentation, replicas, persistence, and peak bursts.

### 17.1. Running low on memory

Never lower TTL below the safe window. Scale capacity, design proper sharding, and set controlled eviction/fail-closed policies. Load-test at **peak** request rates and burst traffic, not merely averages.

### 17.2. Essential metrics

| Metric | Purpose |
| --- | --- |
| HMAC verify success/failure | Separates cryptographic authn from replay |
| Claim `CLAIMED`, `REPLAY`, `UNKNOWN` | Admission/replay/store health |
| Redis memory/`evicted_keys`/latency | Ensures retention |
| Failover/replication lag | Tracks risk of losing acknowledged nonces |
| Cross-node clock skew | Validates freshness and TTL correctness |
| Key rotation/revocation lag | Prevents nodes from accepting revoked credentials |
| Gateway retry counts | Diagnoses duplicate forwarding |
| Business idempotency conflicts | Spots fresh-nonce repeats of the same operation |

Never log shared secrets or complete still-unexpired signed requests that could be replayed; use redacted IDs and metrics.

## 18. Cluster replay test matrix

Testing must separate **cryptographic verification**, **atomic replay admission**, **failure semantics**, and **business idempotency**. Running two threads in one JVM proves only a tiny slice compared to multi-node deployments.

### 18.1. HMAC, timestamp, and namespace

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Valid HMAC | Right key, method, URI, body, signed headers | Passes MAC check |
| Invalid HMAC | Flip one body byte keeping signature | Rejected before claim |
| Nonce tampering | Edit `X-Nonce` keeping tag | HMAC fails |
| Timestamp tampering | Edit `X-Timestamp` keeping tag | HMAC fails |
| Wrong audience | Send payments signed request to orders | Policy/MAC rejection |
| Unknown key ID | Missing registry record | Reject |
| Revoked key | Valid tag with revoked secret | Reject |
| Timestamp `now-A` | Exact past boundary, inclusive policy | Fresh |
| Timestamp `now-A-1` | Too old | Reject |
| Timestamp `now+F` | Exact future boundary, inclusive policy | Fresh |
| Timestamp `now+F+1` | Too far in future | Reject |
| Malformed nonce | Not exact 32 lowercase hex | Reject |
| Duplicate `X-Nonce` | Two same-named headers differing in case | Reject at HTTP adapter |
| Signed key ID and nonce | Alter key ID/nonce manually | HMAC mismatch |
| Different namespaces | Same nonce under different key IDs | Follows explicit credential-scope policy |

### 18.2. Atomicity and retention

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| First claim | Nonce key absent | `CLAIMED` |
| Repeat claim | Same nonce within TTL | `REPLAY` |
| Concurrent pair | Two nodes race on same key | At most one `CLAIMED` |
| Concurrent burst | 100 workers on shared store | At most one `CLAIMED` |
| Separate namespaces | Identical nonces under different credentials | Follows defined scope |
| `GET` + `SET` race | Two nodes both read absent | Negative test exposing double admission |
| `SETNX` then `EXPIRE` | Crash between the two commands | Negative test showing TTL-less entry |
| Duplicate TTL | Repeated claim | Old TTL unchanged |
| `A=300,F=30,TTL=300` | Future-edge timestamp | Negative test: replay gap |
| `A=300,F=30,M=30,TTL=360` | Future-edge timestamp | Record survives full window under assumptions |
| Inclusive boundary | Replay at `ts+A` | Cannot pass a second time |
| Past freshness | `now>ts+A` | Reject stale even if replay key absent |
| Clock skew | Node A fast, B slow | Acceptance/TTL safe within margin |
| Clock drift beyond margin | Abnormal offset | Alert/fail policy; never claim safety |
| Redis eviction | Key evicted prior to TTL | Detects risk, no silent bypass |

### 18.3. Cluster failures and multi-region

| Test | Failure mode | What to verify |
| --- | --- | --- |
| Redis Cluster redirect | `MOVED`/`ASK` during rebalance | Client reaches rightful slot owner |
| Network timeout before write | No reliable ACK | `UNKNOWN`, fail closed |
| Network timeout after write | May have written yet response lost | Never assume CLAIMED |
| Primary crash after ACK | Nonce not yet replicated | Evaluate lost acknowledged writes |
| Replica promotion | Failover within nonce window | Do stated guarantees still hold? |
| Replica lag | ACK before replica sees nonce | Check post-failover replay risk |
| Store unavailable | No replay authority available | Never admit sensitive APIs |
| Memory full | Unable to claim nonce | Fail closed |
| Split-brain | Two primaries both accept | Detect double admission / need fencing |
| Regions A and B | Independent eventual stores | Negative test exposing dual accept |
| Home region failover | Owner moves from A to B | Old owner fenced before B takes over |
| Gateway retry | Same signed request hits another node | Replay rejected if nonce claimed |
| Gateway re-serializes body | Body bytes differ after proxy | MAC error or verify at right boundary |
| Gateway strips path prefix | Signed URI differs from received URI | Explicit contract; no arbitrary normalization |

### 18.4. Business/authorization

| Test | Scenario | Expectation |
| --- | --- | --- |
| Valid HMAC, wrong tenant | Principal A calls tenant B resource | Authorization denies |
| Same paymentId, nonces N1/N2 | Two signed requests with distinct nonces | Business idempotency prevents double charge |
| Crash after claim | Handler uncertain if committed | Never auto-release nonce; use operation status |
| Response lost | Client retries verbatim signed R | Replay rejects, business state queryable |
| Rotation k2/k3 | Both keys valid in overlap | Each key ID uses its secret/namespace |
| Key k2 revoked | Nonce entry expired | Key status still rejects |

### 18.5. Proper test execution method

Integration test outline:

1. Spin up two verifier processes/containers connected to **the same replay store**.
2. Create a test credential and signed request R with fresh timestamp and nonce N.
3. Use a barrier or test router to dispatch **the exact same R nearly simultaneously** to both.
4. Verify both compute valid HMACs.
5. Count admission outcomes: exactly one `CLAIMED` under a single shared atomic authority, the rest `REPLAY` or safe failure.
6. Ensure the business handler runs at most once for R.
7. Try a request with the same nonce and a newly re-signed timestamp: must still reject in the same namespace.
8. Try a fresh nonce with the same paymentId: replay gate may allow, idempotency protects business logic.
9. Repeat across gateway retries, rolling deploys, and supported HTTP versions.
10. Test failovers, network partitions, evictions, and multi-region setups in dedicated scenarios.

Never rely on `Thread.sleep` to manufacture races. Use concurrency barriers, shared storage, and inspect admission outcomes. A JVM-only `ConcurrentHashMap` test **never proves** cluster-wide correctness.

## 19. Real-world scenario: a payment processed twice

Suppose a payment API runs on two pods, each with a local nonce map:

~~~text
R: POST /v1/payments, paymentId=P42, nonce=N, HMAC valid

T1: R -> Pod A; N missing in A; execute payment P42
T2: replay R -> Pod B; N missing in B; execute payment P42 again
~~~

**Root cause:** Local, unshared replay state. HMAC and timestamps may both be working flawlessly.

### 19.1. Layered remediation

- Move nonce admission to a shared atomic replay authority.
- Choose retention TTL covering max-age, future skew, and clock margins.
- Ensure indeterminate store outcomes **fail closed**.
- Test cross-node replays, gateway retries, failovers, and evictions.
- Enforce business idempotency by principal + paymentId/operation ID.
- Authorize principal for the source account and payment action.

### 19.2. Residual risks after moving to Redis

Under normal operation, `SET NX EX` eliminates cross-pod races. Yet if an acknowledged nonce write is lost during primary failover, a replay can still be accepted. Thus when requirements demand "no double-charging even across store failovers," you need **durable business transactions/idempotency** and/or stronger consistency/durability on the replay authority.

Never write "exactly once guaranteed" without proving failure assumptions.

### 19.3. Replay gap example caused by wrong TTL

Suppose:

~~~text
maxPastAge       = 300s
futureSkew       = 30s
nonce TTL        = 300s
first server now = T0
signed timestamp = T0 + 30s
~~~

The nonce expires at `T0+300`, yet the request stays fresh until `T0+330`. Attacker replays at `T0+310`: valid HMAC, fresh timestamp, absent nonce. **Even a shared atomic store cannot fix a broken TTL policy.**

## 20. Common misconceptions

### 20.1. "Sharing one Redis is enough"

Not if TTL is too short, keys are evicted, failovers drop acknowledged writes, or multi-region lacks a strong authority.

### 20.2. "Every JVM uses ConcurrentHashMap so it is safe"

No. Local maps are not shared across nodes. Sticky sessions likewise fail to guarantee consistent routing across failovers.

### 20.3. "GET and SET are close together so races won't happen"

Wrong. Two concurrent requests can both read absent. Use atomic `SET NX EX` or an equivalent primitive.

### 20.4. "SETNX followed by EXPIRE is identical to SET NX EX"

Crashing between commands leaves keys with no expiration. Never split them without transactions/scripts preserving semantics.

### 20.5. "Redis Cluster means nonces can never be lost"

No. Redis Cluster slot routing/single-primary atomicity differs from durability under async replicas or failovers.

### 20.6. "Eventual sync between two regions is good enough"

Two admissions can already happen before replication completes. Eventual convergence never rolls back business effects.

### 20.7. "Nonce TTL only needs to equal max-age"

If future timestamps are allowed, the acceptance window extends by `F`. You need `A+F+M` or a verified equivalent deadline.

### 20.8. "Extend TTL whenever an existing nonce repeats"

Extending on every replay adds memory pressure and violates the original retention policy. Duplicates must reject and leave expiry intact.

### 20.9. "Let requests pass on store timeout to boost availability"

For sensitive APIs, that is a fail-open replay bypass. Decide per security policy and prefer rejecting without a trusted authority.

### 20.10. "Gateway retries of verbatim requests must always succeed"

Once a nonce is claimed, retrying the verbatim signed request is a replay per contract. Use operation-status/idempotent retries instead.

### 20.11. "Nonces guarantee exactly-once payments"

Clients can sign new requests with fresh nonces and the same `paymentId`. Idempotency/transactional business layers are separate requirements.

### 20.12. "Valid HMAC and nonce grant enough permission"

No. A valid credential can still sign requests demanding unauthorized access. Authorization by principal, resource, and tenant is independent.

## 21. Practice exercises

### Exercise 1 — Replay across two pods

Draw a timeline of two identical requests hitting pods A/B with local caches. Identify the missing shared state. Replace it with an atomic claim and describe the linearization point.

### Exercise 2 — Calculating TTL

Given `A=180` seconds, `F=20` seconds, and `M=25` seconds, calculate a conservative TTL. Prove a 180s TTL leaves a replay gap when the timestamp sits at the future bound.

### Exercise 3 — Java replay gate

Write JUnit tests for `ReplayGateV1`: CLAIMED, REPLAY, UNKNOWN, exceptions, stale/future timestamps, and malformed nonces. Assert that only CLAIMED leads to ALLOW.

### Exercise 4 — Redis integration

Use a real Redis client calling `SET key value NX EX ttl` from two application instances. Send the same nonce concurrently. Verify only one succeeds and duplicates do not reset TTL.

### Exercise 5 — Failover durability

Create a scenario where the primary returns ACK then dies before replicas reliably receive the write; replay the nonce through another node. Document what your system guarantees and what it does not.

### Exercise 6 — Multi-region

Set up two stores with delayed eventual replication. Send R concurrently to A and B. Explain why both can claim N and propose home-region ownership/fencing or a strong authority.

### Exercise 7 — Gateway retries

Simulate a lost response after nonce claim while the gateway retries R to another pod. Explain why replay rejection is contractually correct and design an operation-status lookup for the client.

### Exercise 8 — Business idempotency

Sign two requests with distinct nonces N1/N2 for the same `paymentId` P42. Use a unique business operation key to prevent double-charging.

### Exercise 9 — Authorization

Tenant A client with valid HMAC and fresh nonce calls tenant B's account. Test that credential identity and resource authorization remain independent.

## 22. Cluster replay implementation checklist

- [ ] HMAC contract signs method, canonical URI, signed headers, body digest, and meaningful authentication metadata.
- [ ] `X-Key-Id`, `X-Timestamp`, `X-Nonce` are bound into the signed canonical request.
- [ ] Verifier independently computes expected HMAC from trusted key records and actual received requests.
- [ ] Full-length signatures are decoded/compared safely; duplicate headers or ambiguity are rejected.
- [ ] Timestamp freshness enforces max-age/future skew with controlled clocks.
- [ ] Nonce TTL covers `A+F+M` or a proven safe deadline.
- [ ] Replay namespace unambiguously includes protocol version/audience/credential/nonce.
- [ ] All relevant verifiers share an authority or equivalent ownership/consistency scheme.
- [ ] Atomic insert-if-absent sets TTL in the same operation, never `GET` + `SET`.
- [ ] Duplicate nonces do not reset TTL.
- [ ] Nonces are claimed only after valid HMAC; forged requests never pollute the store.
- [ ] Store timeouts/UNKNOWN/outages never silently bypass the replay gate.
- [ ] Redis Cluster routing, replication lag, failovers, and evictions are evaluated.
- [ ] Architecture distinguishes single-primary atomicity from failover durability/linearizability.
- [ ] Multi-region setups do not use independent eventual stores when strong one-time admission is required.
- [ ] Key rotation/revocation enforce timely cache invalidation and overlap policies.
- [ ] Gateway routing/rewrites do not alter signed semantics outside contract; admission owner is explicit.
- [ ] Backends trust principal/gateway metadata only across a protected trust boundary.
- [ ] Authorization checks principal/action/resource/tenant independently.
- [ ] Business idempotency/transactional unique operation keys prevent duplicate effects.
- [ ] Metrics cover CLAIMED/REPLAY/UNKNOWN claims, store errors, evictions, clock drift, and failovers.
- [ ] Test coverage includes concurrency, TTL boundaries, multi-node, multi-region, failovers, and gateway retries.
- [ ] Architecture documentation states which failure modes the system **actually** survives.

## 23. Self-check questions

1. **Why does valid HMAC not stop replays?** Same secret and canonical bytes always generate the same tag.
2. **Why is a per-pod local map insufficient?** Other nodes cannot tell the nonce was already claimed.
3. **What does atomic nonce claim mean?** Only one caller can transition a key from absent to present in a shared authority.
4. **What does `SET NX EX` solve?** One insert-if-absent command with TTL, eliminating check-then-set races.
5. **Is `GET` followed by `SET` safe?** No, two nodes can both observe absent.
6. **Does Redis Cluster guarantee zero nonce loss across failovers?** Not by default; async replication can drop acknowledged writes.
7. **Why does TTL typically require `A+F+M`?** To cover the full freshness window, future skew, and clock margins.
8. **When a nonce entry expires, must the server still check timestamps?** Yes, on every request.
9. **May a nonce be claimed before verifying HMAC?** No, attackers could poison the replay namespace.
10. **Can a store timeout be treated as a fresh nonce?** No, outcomes are uncertain; fail closed per policy.
11. **Can eventual multi-region accept the same nonce twice?** Yes, prior to replication.
12. **Is replay rejection of a gateway's verbatim retry a bug?** Not necessarily; idempotency/operation-status is needed.
13. **Does a nonce replace business idempotency?** No, callers can generate fresh nonces for the same operation.
14. **May a revoked key succeed once its nonce entries expire?** No; key status still rejects it.
15. **Do valid HMAC/nonces grant access to another tenant?** No, authorization is an independent layer.
16. **What must be audited to prevent double-admission across failovers?** Durability/consistency of acknowledged writes, promotion, and partition behavior.

## 24. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Foundations of HMAC with shared secrets.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests.
- **RFC 9110 / RFC 9112 — HTTP Semantics / HTTP/1.1.** Signed request semantics and parsing.
- **RFC 3986 — URI Generic Syntax.** Canonical path/query nuances.
- **Redis SET command documentation.** Atomic `NX` and `EX`/`PX` expiration.
- **Redis Cluster / Redis replication documentation.** Hash slots, redirects, replication, and failovers.
- **Java SE 17 — `Clock`, `SecureRandom`, `javax.crypto.Mac`, `MessageDigest.isEqual`.** Time/crypto APIs for HMAC anti-replay.

**Conclusion:** **Replay in a cluster is a one-time admission problem over a sufficiently consistent replay authority**, not merely an HMAC calculation. Servers must accurately verify canonical requests, key records, and timestamps, then claim nonces atomically with safe TTLs—never admitting requests when store outcomes are uncertain. Redis `SET NX EX` prevents primary races yet does not automatically ensure durability across every failover or eventual multi-region deployment. Systems must additionally design key rotation, gateway trust boundaries, authorization, and transactional idempotency to protect both requests and business effects.
