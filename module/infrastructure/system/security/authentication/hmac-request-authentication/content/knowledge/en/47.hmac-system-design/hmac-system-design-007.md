# Choosing a Nonce Store for an HMAC HTTP Request Authentication System

## 1. What Problem Does a Nonce Store Solve?

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, clients sign HTTP requests using HMAC and a shared secret. The signed byte sequence (*canonical request*) may include method, URI/query, agreed headers, body digest, timestamp, and nonce. The server verifies the signature, establishes client identity, and then enforces API and resource permissions.

**A valid HMAC proves the sender can use the secret and the signed fields are intact**, yet does not by itself prove the request is processed only once. Anyone who obtains a validly signed HTTP request can replay the **exact signed bytes** for as long as the timestamp remains accepted. If that request is `POST /v1/transfers`, replaying it can execute the same action multiple times unless anti-replay and idempotency protections exist.

Timestamps bound the *time interval* during which a request is valid. A **nonce** (*number used once*) is a unique value signed alongside the request so the server can detect whether that request was already accepted. The **nonce store** records used nonces across a broad enough trust domain, accessible to every HMAC verifier instance, ensuring two concurrent requests with the same nonce cannot both succeed.

Choosing a nonce store is an **HMAC system design** decision: it directly affects replay resistance, authentication latency, fault tolerance, capacity, multi-region topology, and operations. Choosing poorly can leave signature verification intact while two replicas still accept the same nonce.

### Three Scenarios Illustrating the Need

1. **Single instance:** a request carrying nonce `N` arrives twice; the second arrival must be rejected within the time window even though the signature remains valid.
2. **Multiple replicas:** requests carrying nonce `N` hit replicas A and B almost simultaneously. If each replica tracks nonces only in its own local heap, both may process the request.
3. **Multiple versions/keys:** a client is rotating shared secrets or migrating from profile `hmac-v1` to `hmac-v2`. The same principal replays nonce `N` across both versions; if replay state is accidentally partitioned, the request can be accepted twice.

The goal is not to retain every request forever. The nonce store only needs to retain proof of use **across the entire interval where the timestamp remains acceptable**, using an atomic registration operation and safe failure handling.

## 2. Security Invariants Required Before Choosing a Technology

| Invariant | Meaning in an HMAC System | Consequence if Violated |
| --- | --- | --- |
| **MAC and body digest must pass before writing nonce** | Only genuinely authenticated requests may reserve a nonce. | Forged requests with bad MACs can poison legitimate nonces or fill the store. |
| **"If absent → write" must be atomic** | Across duplicate concurrent requests, at most one registration succeeds. | Race conditions let multiple copies pass. |
| **Shared scope across instances** | Verifiers serving the same principal observe the same replay state. | Replays against another instance or region succeed. |
| **Key nonces by trusted identity** | Derive scope from verified principal/credential bindings, not unverified client headers. | Swapping key ID or tenant headers bypasses checks or disrupts other clients. |
| **TTL covers entire timestamp acceptance range** | A nonce is not forgotten while an older request still passes time checks. | Late-window replay after the record expires. |
| **Store errors must fail closed** | Never authenticate successfully when unused status cannot be proven. | Redis/DB timeouts turn into an anti-replay bypass. |
| **Bounded storage/lookup cost** | High rates of legitimate requests with fresh nonces cannot grow state unboundedly. | Memory exhaustion, premature eviction, or auth bottlenecks. |
| **Does not replace authorization/idempotency** | Blocking replay of one nonce neither grants tenant permissions nor handles business retries. | Valid MAC with wrong permissions, or fresh nonces repeating side effects. |

To remain unpredictable and avoid accidental collisions, client nonces should come from a **CSPRNG**—e.g., at least 128 bits of randomness per design policy—encoded in an agreed format. Never use easily reset local counters, bare timestamps, or `java.util.Random` as nonce entropy. Across multi-process clients, guarantee uniqueness across the entire principal scope, not just one process.

**Nonces must reside inside the MAC-protected canonical request**. If a nonce sits only in an unsigned header, an attacker can swap the nonce on a replayed request while preserving the MAC, bypassing the replay store completely. Timestamp, key ID, and profile version also need binding under the signing contract.

## 3. Nonce Storage Key: How Should Uniqueness Scope Be Defined?

A common logical keying pattern:

```text
replay-scope = authenticatedPrincipalId
nonce-key    = SHA-256(lengthPrefix(principalId) || principalId || nonceBytes)
store-key    = "hmac:replay:schema1:" + lowercaseHex(nonce-key)
```

This is an **illustrative representation**, not a canonical request or universal nonce key standard. `lengthPrefix` denotes unambiguous framing to avoid concatenation collisions; `SHA-256` bounds storage key length and **does not replace HTTP HMAC verification**. If identifiers/nonces are sensitive, a server-side keyed HMAC can pseudonymize the store key—requiring lifecycle management for that key and careful handling during key rotation. Never log raw nonces, shared secrets, or sensitive request bodies inside cache keys/values exposed to logs.

### Principal, Key ID, Endpoint, or Version?

| Key Scope | Benefits | Risks / Conditions |
| --- | --- | --- |
| **Principal + nonce** | Preserves uniqueness across key rotations and signature versions for one client. | Client policy must ensure unique nonces across all requests; normalize principal accurately. |
| Principal + key ID + nonce | Isolates replay state per credential, handy for rotation stats. | Same nonce could be reused across a new key without linking; must be deliberate. |
| Principal + version + nonce | Distinguishes signing profiles cleanly. | Can let one nonce pass under both v1 and v2; usually undesirable across migrations. |
| Principal + endpoint + nonce | Reduces cross-endpoint collisions. | Nonce might replay against another endpoint if method/path/endpoint aren't tightly bound; needs threat review. |
| Global nonce only | Conceptually simple. | Cross-client collisions let one client accidentally or maliciously block another's nonces. |
| IP or unverified `X-Client-Id` only | Unsuitable. | Proxies/NAT and spoofed headers corrupt scope, causing DoS or bypasses. |

**A pragmatic default for client-based APIs is `(authenticated principal, nonce)`**, enforced consistently across all replicas and signature profiles the principal may use. Specific configurations must fit business and threat models; for example, two independent workloads sharing one principal with counter-based nonces may require separate principals rather than relaxing replay scope.

Never use the **request MAC alone** as the replay key: rotating secrets or profiles changes the MAC for the same nonce, and risks storing signature-derived data. The key must identify the *verified nonce within the principal's scope*, not the tag string.

## 4. Computing TTL from the Timestamp Window: A Common Trap

Suppose the server accepts timestamp `t` when server time `now` satisfies:

```text
t - futureTolerance <= now <= t + pastTolerance
```

Here `futureTolerance` specifies how far in the future a signed timestamp may lie, and `pastTolerance` specifies how long after signing a request stays valid. `t` is MAC-protected, and `now` comes from the verifier's trusted clock.

If policy is **±5 minutes**, `futureTolerance = pastTolerance = 300 seconds`. A request arriving at the **earliest** instant `now = t - 300` remains acceptable until `t + 300`: a total span of **600 seconds**. Hence, **retaining the nonce for only 300 seconds from first receipt is too short**, opening a late-window replay gap.

Safe TTL calculation from the verified timestamp:

```text
latestAcceptTime = signedAt + pastTolerance
expiresAt        = latestAcceptTime + operationalSafetyMargin
ttl              = expiresAt - now
```

With `t = 12:05:00`, `now = 12:00:00`, `pastTolerance = 300 s`, and `safetyMargin = 15 s`, keep the record until **12:10:15**—a TTL of **615 seconds** from 12:00. If received at 12:09:00, the remaining TTL is 75 seconds. The margin buffers clock drift and operational lag per policy; never use the margin to silently stretch the timestamp acceptance window.

**Separate the two mechanisms:** *authentication eligibility* remains capped at `latestAcceptTime`; the nonce record's TTL can be slightly conservative. Once the timestamp expires, the timestamp check must reject the request even if the nonce record was purged. Operations must also account for inter-replica clock drift, backend TTL precision, and clock adjustments.

### Mandatory Time-Boundary Tests

| Scenario | Expected Outcome |
|---|---|
| Request with `t = now`, fresh nonce | Proceeds to HMAC verification and nonce registration. |
| Request with `t = now + futureTolerance` | Valid at boundary per contract; TTL spans full `futureTolerance + pastTolerance`. |
| Request with `t > now + futureTolerance` | Rejected as too far in future; nonce not registered. |
| Request with `t = now - pastTolerance` | Valid at boundary; nonce retained at least past acceptance expiry + margin. |
| Request with `t < now - pastTolerance` | Rejected as expired. |
| Replay while `now` remains within window | Rejected because nonce exists, even across key/profile rotation. |
| Replicas A/B skewed within allowed bounds | Neither instance accepts a replay due to early record expiry relative to the other's clock. |

To keep tests deterministic, inject `Clock` or use a fake test clock; avoid `Thread.sleep()` or relying on CI wall time. When using stores with **asynchronous TTL deletion**, analyze cleanup lag and how conditional writes handle expired-but-unpurged records: lingering records can cause false rejections, while premature deletes enable replays.

## 5. Comparing Nonce Store Options

No single option fits every system. Selection depends on replica count, regional topology, throughput, state durability, and per-request cost.

| Store Type | Atomicity and Sharing | TTL / Cleanup | Strengths | Risks / When to Use |
| --- | --- | --- | --- | --- |
| **In-JVM map/cache** (`ConcurrentHashMap`, Caffeine) | Atomic put-if-absent *within one process*, **not shared across replicas**. | Self-managed expiry/eviction. | Cheap, handy for unit tests or strictly isolated single-instance setups. | Unsuitable for multi-node load balancing, rolling deploys, restarts, or multi-region shared principals. |
| **Redis** with `SET key value NX PX ttl` | Atomic on primary executing the command; shared across verifiers in topology. | Per-key TTL. | Low latency, tailored API for replay guards, practical for many APIs. | Eviction, failover losing ACKed writes, async replication, split-brain/multi-region need explicit design. |
| **SQL database** with unique constraint/transactional insert | Atomic uniqueness within a single DB authority. | Cleanup jobs / time-based partitioning. | Durability, transactions, audits, strict constraints. | Write/index overhead, lock contention, huge row counts, slow TTL pruning; requires capacity planning. |
| **Key-value/NoSQL with conditional insert** | Depends on **consistent conditional write** guarantees per key/region. | Native TTL or background cleanup depending on service. | Easy key scaling, convenient managed infra. | Do not assume TTL/replication or eventually consistent reads prevent replay; prove atomic admission. |
| **Self-evicting cache** | May support add-if-absent, yet drops keys under memory pressure. | Cache expiry and eviction. | Fast/simple. | Evicting nonces before TTL allows replay; use only if state retention is guaranteed or backed by durable storage. |
| **Pure Bloom filter** | Probabilistic membership; hard to express atomic insert and sliding TTLs. | Requires epoch/filter rotation. | Memory-efficient at massive scale. | False positives reject valid requests; unsuitable as sole authority if exactness/concurrency guarantees are needed. |

### Quick Selection Guide by Scale

- **Single instance in a lab:** in-memory structures can illustrate `putIfAbsent`, while explicitly documenting multi-replica limitations.
- **Stateless multi-replica API in one region:** standalone/managed Redis with TTL and atomic conditional insert is common; evaluate eviction, failover, and durability against security SLOs.
- **Services needing strict transactional durability or already using consistent SQL:** a nonce table with unique constraints and time-partitioned pruning can fit; benchmark write latency/IOPS and cleanup overhead.
- **Multiple regions serving the same principal:** pick one consistent write authority across the scope, or route each principal to a home region holding its nonce authority; **never** run independent per-region replay stores when global uniqueness is required.

## 6. Redis Pattern: `SET ... NX ... PX` and Fail-Closed Behavior

Redis is commonly chosen because it supports **insert-if-absent with TTL** natively in one command:

```text
SET hmac:replay:schema1:<nonceFingerprint> 1 NX PX <ttlMillis>
```

`NX` writes only if the key does not exist. `PX` sets millisecond expiry **in the exact same command**. Success means the request claimed the nonce; non-write due to an existing key indicates replay. Never issue `EXISTS` followed by `SET`, as two replicas can both read "missing" and both write afterward.

```text
Replica A                         Redis                         Replica B
---------                         -----                         ---------
MAC valid, nonce N                                             MAC valid, nonce N
       |                                                          |
       +--- SET key(N) 1 NX PX ttl ---> [insert OK]                |
       |                                                          |
       |                    <--- SET key(N) 1 NX PX ttl -----------+
       |                         [key exists]                     |
     ACCEPT                                                       REJECT replay
```

**Crucial distinction:** `ACCEPT` in the diagram means **passed the replay guard**, not business authorization. The authorization layer can still deny due to missing permissions; the nonce remains consumed and must not be "refunded" simply because business logic returned 403/500. Business retries must use dedicated idempotency mechanisms.

### 6.1. Java Code with Spring Data Redis (Illustrating the Nonce Store Layer)

The snippet below intentionally decouples the **nonce store** from the HMAC verifier. Callers must already have verified MAC, body digest, key state, principal, and timestamp before calling `reserveAfterSuccessfulMac`. Never invoke it with a principal read straight from an unverified header.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReplayGuard {
    public enum Result { RESERVED, REPLAY, STORE_UNAVAILABLE }

    private static final Duration PAST_TOLERANCE = Duration.ofMinutes(5);
    private static final Duration SAFETY_MARGIN = Duration.ofSeconds(15);
    private final StringRedisTemplate redis;

    public RedisReplayGuard(StringRedisTemplate redis) {
        this.redis = redis;
    }

    /** Invoke ONLY after MAC, body digest, policy, and timestamp succeed. */
    public Result reserveAfterSuccessfulMac(
            String authenticatedPrincipalId,
            String signedNonce,
            Instant signedAt,
            Instant now) {

        // Upstream verification must bound nonce format/entropy
        // and apply futureTolerance/pastTolerance to signedAt.
        Instant expiration = signedAt.plus(PAST_TOLERANCE).plus(SAFETY_MARGIN);
        Duration ttl = Duration.between(now, expiration);
        if (ttl.isZero() || ttl.isNegative()) {
            return Result.STORE_UNAVAILABLE; // Caller must fail closed.
        }

        // Assumes principalId and nonce contain only allowlisted chars
        // without ':'; production should use a length-prefixed serializer.
        String fingerprint = sha256Hex(
                authenticatedPrincipalId + ":" + signedNonce);
        String key = "hmac:replay:schema1:" + fingerprint;

        try {
            // Equivalent to SET key 1 NX PX <ttl>. Never use exists()+set().
            Boolean written = redis.opsForValue().setIfAbsent(key, "1", ttl);
            if (written == null) return Result.STORE_UNAVAILABLE;
            return written ? Result.RESERVED : Result.REPLAY;
        } catch (RuntimeException redisFailure) {
            // Emit sanitized operational telemetry at caller/ops layer.
            return Result.STORE_UNAVAILABLE;
        }
    }

    private static String sha256Hex(String data) {
        try {
            byte[] raw = MessageDigest.getInstance("SHA-256")
                    .digest(data.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(raw);
        } catch (NoSuchAlgorithmException unavailable) {
            throw new IllegalStateException("SHA-256 unavailable", unavailable);
        }
    }
}
```

This code requires **Java 17+** for `HexFormat` and Spring Data Redis supporting `setIfAbsent(key, value, Duration)`. Joining `principal + ":" + nonce` works only if the contract **strictly forbids** colons in both identifiers; production should use length-prefixing or a strictly defined byte serializer to avoid ambiguity. Prefix `hmac:replay:schema1:` versions the **store key schema**, not the signature version; it must stay unchanged when migrating HMAC from v1 to v2 if cross-profile uniqueness is required.

This code **does not** illustrate secret lookup or HMAC computation. Callers must treat both `REPLAY` and `STORE_UNAVAILABLE` as **refusing to proceed with the authenticated request**; classify internal reasons for operations, returning public HTTP statuses per API contract. Never treat Redis timeouts as "nonce absent." If connectivity drops after a write may have committed, reject conservatively; retries with the same nonce may be blocked, so clients need retry logic generating fresh nonces alongside business idempotency keys.

### 6.2. Real-World Redis Operational Considerations

**An atomic `SET NX` on the primary does not by itself guarantee zero lost writes across failovers.** Standard asynchronous Redis replication can drop a primary-ACKed nonce write if failover strikes before the replica receives it, allowing a subsequent replay to pass. Evaluate the threat model and RPO for *replay state*, not only business data RPO.

- Choose a topology with **one appropriate writer authority per nonce key**; in multi-region active-active setups, use strong coordination or routing rather than relying on two independent caches and eventual replication for uniqueness.
- Evaluate persistence (AOF), replica acknowledgments, fencing/failover policies, and replication-lag alerts based on risk. `WAIT` lowers the window of lost replica writes yet **does not turn Redis replication into a consensus protocol** or guarantee absolute durability.
- Configure memory policies to prevent **evicting nonces prior to TTL**; quota/memory monitoring and proper sizing are mandatory. A `maxmemory-policy` allowing eviction can break anti-replay even with ample TTLs.
- Never add a fallback letting requests pass when Redis times out, rejects commands due to OOM, saturates connection pools, or lacks a ready replica.
- Never leak key IDs, raw nonces, MACs, or sensitive principals via Redis keys, audit logs, or high-cardinality metrics. Enforce network ACLs, TLS, store RBAC, and backup policies.

If security demands stronger guarantees than your Redis failover model provides, prefer a data store offering **conditional writes and consistency/durability** proven against the threat model, even at higher per-request latency.

## 7. SQL/NoSQL Options and Multi-Region Choices

### 7.1. SQL with Unique Constraints

A replay-state table can enforce uniqueness via primary key:

```sql
CREATE TABLE hmac_seen_nonce (
    principal_nonce_fingerprint CHAR(64) PRIMARY KEY,
    expires_at TIMESTAMPTZ NOT NULL
);
```

Once the MAC passes, the server performs a transactional `INSERT`:

```sql
INSERT INTO hmac_seen_nonce(principal_nonce_fingerprint, expires_at)
VALUES (:fingerprint, :expires_at)
ON CONFLICT (principal_nonce_fingerprint) DO NOTHING;
```

Row count **1** means first use; **0** means replay. The unique constraint resolves races across concurrent requests hitting the same database authority. Syntax above is PostgreSQL-style; other engines have their own conditional-insert syntax. Never run `SELECT ... WHERE NOT EXISTS` followed by `INSERT` outside constraints, as it suffers the same race as Redis `EXISTS` + `SET`.

Purging expired `expires_at` rows requires **time-partitioned tables / batch cleanup / retention policies** tested against concurrent inserts. Never rely on row deletion as the freshness check; timestamp validation must run independently. At high verification rates, massive tables/indexes can make write latency, vacuuming, and transaction logs bottlenecks—load test before committing.

### 7.2. NoSQL / Managed Key-Value Stores

With DynamoDB or equivalent managed key-value stores, use a strong **conditional put** primitive per replay key. The condition must run against a consistent authority so concurrent requests cannot both succeed. Because some systems execute TTL deletion asynchronously in the background, **TTL metadata does not mean a record vanishes at the exact expiration second**. Define behavior when an expired-but-unpurged record still exists: conservative rejection is simplest; if overwriting expired rows is allowed, prove the timestamp window has fully elapsed before re-admitting a nonce without racing uniqueness.

Never rely on **eventually consistent** `get -> if absent -> put` patterns for anti-replay; every admission decision must rest on database-guaranteed conditional writes.

### 7.3. Same Principal Spanning Multiple Regions

The architecture must pick one consistent write domain:

```mermaid
flowchart TD
    C[Client signs HMAC with nonce N] --> G[Global ingress / gateway]
    G --> A[Region A: verifier]
    G --> B[Region B: verifier]
    A --> S[(Consistent nonce authority)]
    B --> S
    S --> D{Atomic register key principal,N}
    D -- Winner --> P[Proceed to authorization checks]
    D -- Already exists --> R[Reject replay]
```

If two regions run independent Redis clusters with async replication, the same nonce can succeed in both before replicating. Consider **principal home-region routing** or a truly globally consistent conditional write mechanism. Under cross-region network partitions, safety policy must mandate: **fail authentication if the nonce cannot be registered at the authority**. The cost of consistency is cross-region latency, availability exposure, and explicit DR design.

## 8. Capacity, Throughput, and Protecting the Store Against Traffic Spikes

At an average of `R` **authenticated, fresh-nonce** requests per second and average retention `T` seconds, steady-state live entries roughly equal:

\[
N \approx R \times T
\]

For instance, `R = 2,000 req/s` and `T = 600 s` yields roughly **1,200,000 concurrent nonce keys**. At `T = 615 s`, that rises to **1,230,000 keys**. Total RAM/disk bytes depend on key length, value, TTL metadata, allocator overhead, hash tables/indexes, replication/persistence, and vendor internals; **never** treat `64-byte SHA-256 hex` as the total per-record footprint. Benchmark with realistic data/key shapes and reserve headroom for peaks, replication, and incidents.

Metrics to track:

| Category | Metric | Purpose |
| --- | --- | --- |
| Correctness | Reserve successes/replay conflicts, accepted replays | Top invariant: accepted replays must be 0 within the model. |
| Latency | p50/p95/p99 of `SET NX` or conditional insert; timeouts | Store sits on the request critical path. |
| Capacity | Key count/bytes, memory usage, TTL distribution, evictions | Detect impending exhaustion or premature nonce loss. |
| Durability | Replica lag, write failures, failover counts, observed RPO | Assess risk of losing an ACKed nonce during failures. |
| Cost | Write QPS/IOPS, connection pools, shard hot keys, transaction logs | Guide backend selection and quotas. |
| Auth outcome | HMAC valid/invalid, timestamp expired, nonce replay, key revoked | Separate auth failures from authz or store failures. |
| Traffic | Accepted RPS per client class, rejected ingress RPS | Forecast state growth and spot abuse. |

**Processing order cuts cost:** before touching the nonce store, run cheap safe checks—size limits, supported signature profile, key ID format, timestamp, key state, body digest, and MAC. Requests with **bad MACs** must never create replay entries. Still, a caller holding a valid key can flood fresh nonces; enforce post-auth principal quotas, pre-auth source rate limits, and connection/resource caps rather than keying quotas solely off unverified key IDs.

For large bodies, specify whether bytes are hashed pre- or post-gateway/decompression; bound body size and read duration so untrusted requests cannot exhaust memory. In WebFlux, never collect `Flux<DataBuffer>` unboundedly; in Servlet, verify filter body-caching leaves downstream reading intact. The HMAC verifier must construct the principal **after** MAC and replay pass, then authorize by server-bound tenant/resource rather than client headers.

## 9. Why a Nonce Store Does Not Replace an Idempotency Key

Nonces protect the **freshness of an HTTP authentication attempt**, whereas idempotency protects the **semantics of a business action**. Two distinct requests can represent the exact same intent yet carry two fresh nonces, passing the replay guard cleanly.

For example, a client sends `POST /v1/payments` with nonce `N1`; the server claims the nonce and creates the payment, yet the response drops on the network. The client retries using a **fresh** nonce `N2` to pass the replay guard: MAC is valid and nonce is new, so without a business idempotency key or transaction constraint, business logic could create a duplicate payment.

The solution is a dedicated **business idempotency key contract**, bound to principal, operation, and relevant payload; retries for the same action reuse the idempotency key while signing with a fresh nonce. The idempotency store needs business-aligned result caching, retention, and transactional atomicity. Never equate `nonce == idempotencyKey` by default because their lifecycles and purposes differ.

A nonce reserved on a valid MAC should normally stay consumed **even if** business layers return `403`, `409`, or `5xx`; never delete the nonce to "allow retries," which reopens the replay window. Retries must use a new request, fresh nonce, and the same idempotency key when repeating the same intent.

## 10. Mandatory Test Suite for Validating Nonce Store Choices

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| N01 | Valid MAC, in-window timestamp, fresh nonce | Exactly one successful reservation; only then does authentication proceed. |
| N02 | Resend **identical validly signed request** with same nonce | Replay rejected across the entire window. |
| N03 | 32 or 100 concurrent requests with same nonce across replicas | **At most one** atomic insert succeeds; at most one request authenticated. |
| N04 | Same nonce with invalid MAC | No new nonce written; replay store cannot be poisoned/exhausted. |
| N05 | Valid MAC but client/key/profile disabled | Not authenticated; no wasted reservation. |
| N06 | Principals A and B submit the same nonce | Under `(principal, nonce)` scope, both can succeed independently if MAC/policy pass. |
| N07 | One principal reuses same nonce across key rotation or v1/v2 | Second request blocked if contract specifies principal-wide uniqueness across profiles. |
| N08 | Timestamp at earliest edge `t = now + futureTolerance` | TTL lasts until `t + pastTolerance + margin`; zero replay gap. |
| N09 | Timestamp too old or too far in future | Rejected before saving nonce, using fixed clock for edge checks. |
| N10 | Store TTL expires while timestamp still valid due to misconfiguration | Test must catch the **TTL design bug**; replay must fail the test. |
| N11 | Redis/DB timeout, network drop, indeterminate conflict | Fail closed, never treat as absent nonce. |
| N12 | Failover immediately after ACKed write | Measure potential replay-state loss; verify RPO guarantees per chosen topology. |
| N13 | Two regions receive same nonce nearly simultaneously | Single authority/conditional write prevents both succeeding. |
| N14 | Burst of **fresh-nonce requests with valid MACs** | Store handles capacity, quotas, latency without evicting active nonces. |
| N15 | Valid MAC, principal lacks resource permission | Authentication and nonce reservation may succeed; authorization must still deny. |
| N16 | Same business intent signed with two distinct nonces | Replay guard accepts both; business idempotency prevents duplicate side effects. |
| N17 | Proxy modifies query/path/body relative to signed canonical request | HMAC fails per contract; neither nonce written nor principal created. |
| N18 | Store restarts/upgrades/scales while unexpired records exist | No premature state loss enabling replay acceptance. |

**Never use fake signatures to test replay.** With a bad MAC, the verifier rejects at HMAC comparison without ever reaching the nonce store, proving nothing about atomicity. To test N03, blast copies of **one validly signed request** (same principal, timestamp, nonce) through the load balancer across multiple replicas. Count store reserve successes and post-guard authenticated entries. When testing side-effecting endpoints, distinguish authenticated count from business success count.

### 10.1. Concurrency Test Harness (Pseudocode)

```java
// Pseudocode: run against real shared nonce store with a valid-MAC fixture.
String signedRequest = fixtureWithValidHmacAndNonce("fixed-nonce-for-test");
int parallel = 32;
CountDownLatch start = new CountDownLatch(1);
List<Future<Response>> calls = new ArrayList<>();

for (int i = 0; i < parallel; i++) {
    calls.add(executor.submit(() -> {
        start.await();
        return sendViaLoadBalancer(signedRequest);
    }));
}
start.countDown();

List<Response> results = collect(calls);
assertEquals(1, countAuthenticatedByReplayGuard(results));
assertEquals(31, countReplayRejected(results));
```

This is **pseudocode** illustrating the test design, not a copy-pasteable JUnit class; it requires real auth fixtures, stable clocks, and clean test-scope state. If requests fail before hitting the replay guard due to bad permissions or timestamps, the test must fail as **invalid** rather than claiming replay protection passed. Across replicas, capture the handling instance ID to verify distributed concurrency.

## 11. Operational Runbook for Nonce Store Incidents

### On Timeouts or Store Unavailability

1. Check blast radius, `reserve` latency and timeout rates, network/connection pools, CPU/memory/evictions, and replica lag.
2. Enable circuit breaking/backpressure toward **safe rejection** if needed, yet **never** disable nonce checks to boost success rates.
3. Ensure public responses do not leak key IDs/raw nonces/secrets; internal logs classify `replay`, `store_unavailable`, `invalid_mac`, `expired`, `authorization_denied` via bounded labels.
4. After recovery, verify the same nonce still cannot pass twice, even post-failover; if state was lost, assess exposure and consider pausing affected traffic for the relevant window per incident protocol.
5. Investigate and fix root triggers: undersized capacity, eviction, timeouts, replication lag, unknown-key floods, or signers generating non-unique nonces.

### When Legitimate Requests Hit Replay Rejections

Check whether clients are reusing nonces due to process restarts, `timestamp + counter` bugs, caching signed requests, or retrying stale signatures. Verify the server binds principals accurately rather than using a global nonce key across clients or reusing idempotency keys as nonces. With strong random/UUID nonces, accidental collisions are negligible at small scale; sudden `replay` spikes point to nonce generation, key scoping, or retry behavior.

### During TTL Purges or Store Migrations

Never wipe replay state via `FLUSHDB` or cut over to an empty store while older timestamps remain valid: that opens a replay window. When migrating Redis to SQL/NoSQL or across clusters/regions, follow a **cutover plan** that preserves active state or enforces dual-check/blocking until the old window expires. Never allow two independent verifiers to accept the same nonce in separate stores during cutover. Post-cutover, replay a previously accepted signed request to verify rejection holds.

## 12. Design Case Study: Three-Replica Payment API

**Context:** `POST /v1/payments` uses HMAC-SHA256 per a published canonical contract signing method, path, critical headers, body digest, key ID, timestamp, and nonce. The server accepts ±300s timestamps across three replicas behind a gateway, expects **2,000 valid HMAC req/s** steady state, and plans key rotations and a signature profile upgrade next year.

**Initial choice:** Managed single-region Redis using `SET ... NX ... PX`, with replay namespace **`(authenticated principal, nonce)`** shared across keys/profiles. Each nonce TTL equals `signedAt + 300s + safetyMargin - now`, rather than a flat 300s from receipt. At ~615s max retention and 2,000 req/s, steady-state holds ~**1.23 million keys**; real sizing must benchmark Redis/replication overhead and peak load.

**Prerequisites before production sign-off:** prove all replicas hit the same authority, pass multi-replica concurrency single-winner tests, disable unsafe eviction, verify fail-closed behavior, confirm failover/backups satisfy replay RPO, monitor lost writes/lag, verify gateway preserves signed bytes, and enforce tenant-level payment authorization independently. If zero loss of an ACKed reservation across abnormal failovers is mandatory, evaluate a stronger durable conditional store or revised architecture.

**Multi-region expansion:** never deploy independent Redis clusters with async replication and claim global anti-replay. Evaluate principal home-region routing or a global consistent write authority; document latency costs and availability trade-offs explicitly.

**Exercise:** draw a distributed diagram across three replicas showing when MAC verifies, where principal comes from, atomic nonce write, TTL, fail-closed handling, and authorization placement. Then write tests blasting 32 valid-MAC copies across all three replicas, testing near the future boundary, rotating key IDs while reusing a nonce, and retrying a payment with a fresh nonce plus the same idempotency key.

## 13. Nonce Store Decision Checklist

- [ ] Nonce and timestamp are MAC-protected per canonical contract; nonce format/entropy are bounded.
- [ ] Uniqueness scope is specified by principal/credential, including rules across key rotation and signature version upgrades.
- [ ] Store provides **atomic conditional insert** across the entire verifier domain serving the same principal.
- [ ] Nonces are reserved only after body digest, HMAC, key state, and version policy pass.
- [ ] TTL spans both **future tolerance + past tolerance** from earliest receipt, with margin and boundary tests.
- [ ] Store errors, timeouts, or indeterminate writes fail closed; never fall back to inconsistent local caches.
- [ ] Replica topology, failover, durability/replication, and lost-write scenarios are evaluated against the threat model.
- [ ] No eviction or premature cleanup drops nonces still within the timestamp window.
- [ ] Size/rate/quota limits and capacity sized for RPS × TTL are set; key footprint, metrics, replication, and peaks are benchmarked.
- [ ] Replay guards and business idempotency keys maintain separate goals, scopes, and retentions.
- [ ] Tenant/resource authorization runs post-authentication; gateways/proxies are tested with exact canonical bytes.
- [ ] Tests cover duplicates, multi-replica concurrency, multi-region, clock skew, key rotation, failover, timeouts, and store cutover.

**Conclusion:** A suitable nonce store is one that **records a given nonce at most once across the entire authentication domain**, retains the record longer than the timestamp window, and fails closed when uniqueness cannot be guaranteed. Redis `SET NX` is often pragmatic for single-region multi-replica APIs; SQL or stronger conditional-write stores fit stricter durability/consistency demands. Whatever technology you choose, anti-replay must remain tightly integrated with canonical HMAC requests, key lifecycles, proxies/gateways, and independent authorization checks.
