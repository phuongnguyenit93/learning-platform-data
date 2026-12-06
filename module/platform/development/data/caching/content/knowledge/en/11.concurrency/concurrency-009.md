# Using Distributed Locks: Ownership, Lease Duration, and Safe Release

## 1. Real-world problem: multiple instances loading one cache key concurrently

In the **Concurrency** chapter of the **DATA_CACHING** module, a common situation occurs when multiple API instances detect a cache miss for a very hot key at the same time. Each instance wants to fetch the data from the database and write it into Redis. A seemingly harmless miss can turn into hundreds of identical queries, increasing latency and source load.

For example, a catalog uses key `catalog:v4:tenant:42:product:P123`. Redis's TTL just expired while 1,000 requests hit 10 Spring Boot pods simultaneously. If every pod observes a miss and calls the database, the data source suffers a burst of redundant queries. One way to curb concurrent loads is to **elect one party to hold a distributed lock for that key**, letting the lock holder load and populate the cache while others wait within bounds, recheck the cache, or pick a policy-defined fallback.

However, a distributed lock is not merely checking "whether the lock key already exists." A sound solution must answer:

1. **Who owns the lock?** How do you accurately identify the party that acquired the lock?
2. **Until when is the lock valid?** If a process dies or loses network connectivity, when can the system move on?
3. **Who may release or renew it?** How do you avoid deleting the new owner's lock after the old owner's lease expired?
4. **Can old work continue after losing the lock?** If so, how does the protected resource reject it?
5. **What level of safety is required?** Do you only want to cut duplicate loads, or must transactional invariants never be violated?

In DATA_CACHING, the goal is **reducing latency and source load while controlling correctness, freshness, and capacity**. Distributed locks can assist cache-stampede prevention, yet must be paired with cache keys, TTL, eviction, invalidation, revisions, Caffeine, Redis, Spring Cache, and operational monitoring.

After this lesson, you will be able to:

- Describe **mutual exclusion**, ownership tokens, leases, renewal, release, and fencing.
- Use Redis `SET ... NX PX` to acquire locks, and **atomic token comparison and deletion** to release them.
- Explain why checking a lease before writing **is not enough** if the lease expires right after the check.
- Design loser paths with timeouts, backoff, and rechecks instead of unbounded waiting loops.
- Choose among local single-flight, Redis leases, database locks, stronger-guarantee coordinators, and **no lock at all**.
- Test crashes, GC pauses, network partitions, retries, failovers, and old owners waking back up.

## 2. Three requirements: safety, liveness, and operational efficiency

A locking protocol should be evaluated from three distinct angles.

### 2.1. Safety: do not let two parties cause conflicting side effects

In a mutual exclusion model, ideally **there are never two valid owners simultaneously** for a key within the defined guarantee scope. In distributed systems, however, this also depends on storage, networking, failovers, and clocks.

Moreover, **not having two valid leases** does not mean **not having two running tasks**: an old owner can continue after its lease expires. If the task mutates a database, sends commands to a device, or publishes snapshots into a cache, you must protect **operations at the destination resource**, not just the lock state.

### 2.2. Liveness: if a process dies, others can still make progress

A lock without expiration can be held forever if a process crashes. A **lease** is time-bounded ownership, allowing another party to proceed once the lease expires even if the previous owner failed to clean up.

Lease expiration does not guarantee the old work actually stopped. This is the crucial distinction between **progress recovery** and **correctness under overlapping execution**.

### 2.3. Efficiency: is the lock worth the cost?

A distributed lock adds network round trips, wait time, disconnection risks, and an extra dependency. If a key is rarely accessed, coordination can cost more than occasional duplicate loads. If Caffeine already coalesces same-key loads within a JVM, adding a Redis lock to every read can hurt throughput.

| Requirement | Verification question |
| --- | --- |
| Mutual exclusion | Who gets granted a lease, in what scope, and what happens on failover? |
| Ownership | Does the lock owner hold a unique token per **acquisition**? |
| Bounded recovery | If the owner dies, can others proceed after a defined interval? |
| Safe release | Could an old owner delete a new owner's lock by mistake? |
| Stale writer protection | Does the destination resource block writes from an owner that lost its lease? |
| Bounded wait | Do requests failing to get the lock wait/retry/fallback within limits? |
| Performance | Do DB QPS and p99 savings outweigh lock, timeout, and retry overhead? |

## 3. Defining lock keys and ownership

Suppose the logical data key is:

~~~text
catalog:v4:tenant:42:product:P123
~~~

You can create a separate **lock key**:

~~~text
lock:cache-load:v1:tenant:42:product:P123
~~~

**Never share the same key for cached data and the lock.** Cached data has a TTL driven by business freshness; the lock has a TTL/lease driven by expected operation completion time. The two lifetimes serve two different goals.

### 3.1. One lock corresponds to one unit of contention

If a cached value depends on tenant, locale, and price tier, the lock key must represent the exact **unit of loading to coordinate**. Two requests asking for the same product ID across different tenants may load different data; using a shared lock across the whole product ID causes needless blocking and risks mixing logical data.

~~~text
lock:cache-load:v1:tenant:42:locale:vi:product:P123
lock:cache-load:v1:tenant:43:locale:vi:product:P123
~~~

Conversely, if variants share a common source query that can be shared safely, you can group locks at a higher level to reduce duplicate loads. That is an intentional design choice, never an accidental omission or addition of key dimensions.

### 3.2. Owner tokens must belong to **a single lock acquisition**

Each successful acquire should use a hard-to-collide identifier, such as a random UUID generated per **acquisition**:

~~~text
lock key:    lock:cache-load:v1:tenant:42:product:P123
lock value:  4bfa0814-aab7-4c56-8b75-7fa25314e9b2
lease:       10,000 milliseconds
~~~

**A token is not permanent proof of write authority.** It identifies who may **release/renew the active lock**. Once the lease expires, the old token no longer authorizes the old owner to release someone else's lock.

Never use a fixed value like `"locked"` or reuse the same token across acquisitions from the same pod. If a process stops, restarts, and reuses an old token, ownership gets confused. Tokens should also avoid containing user secrets or unnecessary data.

## 4. Lease: time-bounded locks and two different timelines

Suppose pod A acquires a lock with a 10-second lease; reading the database takes 3 seconds:

~~~text
10:00:00  A acquires lock K, lease expires around 10:00:10.
10:00:01  A starts database load.
10:00:04  A finishes load, publishes cache with validity checks.
10:00:04  A releases using its own token.
~~~

This path works cleanly without pauses or network glitches. However, if A hits a **GC stop-the-world pause**, scheduling freeze, or disconnect, work can run past the lease:

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant R as Redis lock
    participant B as Pod B
    participant D as Database / cache
    A->>R: SET K tokenA NX PX 10000 -> OK
    A->>D: Starts loading data
    Note over A: Pauses 15 seconds
    Note over R: Lease A expires
    B->>R: SET K tokenB NX PX 10000 -> OK
    B->>D: Loads and publishes new data
    B->>R: Compare tokenB, DEL K
    Note over A: A wakes back up
    A->>D: Attempts to publish old result
~~~

When A wakes up, B may already be done. Even though Redis held **only one valid token at a time** in the ideal case, **both A and B issued writes**. Thus a lease is only the first piece of the solution; if old owners must not write, the **destination resource** must reject them.

### 4.1. Leases differ from cached data TTL

| Setting | Purpose | If too short | If too long |
| --- | --- | --- | --- |
| **Lock lease** | Reclaim lock ownership when holder stops responding | Still-running owner loses lease; easy overlap | Dead owner blocks requests longer |
| **Data cache TTL** | Bound snapshot reuse lifetime | More misses and source load | Risk serving stale data |
| **Wait timeout** | Bound how long requests wait for someone to load | Gives up prematurely even when result is close | Raises p99 and ties up threads/resources |
| **Operation deadline** | Bound load/refresh execution time | Aborts valid loads | Prolongs I/O and DB pressure |

Do not pick a 180-second lease just because Redis data TTL is 180 seconds. A normal product load may take tens of milliseconds, while still needing headroom for tail latency, retries, and abnormal cases.

## 5. Redis: acquiring with a single conditional, time-bounded command

A common primitive for leased locks on a **single Redis instance/primary**:

~~~redis
SET lock:cache-load:v1:tenant:42:product:P123 "4bfa0814-aab7-4c56-8b75-7fa25314e9b2" NX PX 10000
~~~

- `SET` writes key/value.
- `NX` writes only if the key does not exist yet.
- `PX 10000` attaches a **10,000 ms** expiration in the same command.
- On success, Redis returns `OK`; if the key exists, it does not overwrite and returns a failure result accordingly.

**Benefit:** checking "no lock exists" and setting token + TTL run in **one server-side operation**, avoiding the race of two separate commands:

~~~text
GET K
if missing:
    SET K token
    EXPIRE K 10
~~~

With two concurrent requests, both can see `GET` miss; furthermore, if a process crashes between `SET` and `EXPIRE`, the key can end up with no TTL. `SET ... NX PX` solves both issues **within the command's scope on that Redis instance**.

### 5.1. Ambiguous return value on timeout

Suppose a client sends `SET ... NX PX` and loses connection before receiving the response. The lock **may or may not have been granted**. The client must never treat "timeout" as definitely not acquired, nor proceed with protected work without the lock.

A safe policy:

1. Start lock-protected work only after **receiving explicit acquire confirmation per contract**.
2. If the outcome is ambiguous, treat ownership as **unproven** and refrain from running the protected work.
3. You may inspect lock/token after connectivity returns, yet seeing your token once grants no permanent right: the lease may expire right after the check.
4. Set wait/retry bounds with jitter; never retry infinitely on a hot key.

If the client cannot confirm lock acquisition, it can let the lease expire naturally or issue a token-verified release **only using the exact token from that attempt**. Never run a blind `DEL` to "clean up."

## 6. Releasing locks: only the current owner may delete

An extremely common bug:

~~~text
A acquires tokenA, 10s lease.
A runs 15s, lease expires.
B acquires tokenB.
A finally: DEL lockKey  <-- deletes the lock now belonging to B.
C acquires, runs concurrently with B.
~~~

Calling `DEL lockKey` unconditionally in `finally` **is unsafe**, because you do not know whether the lock still belongs to process A.

### 6.1. Compare token and delete **atomically**

A standard approach uses a Redis Lua script:

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: token generated by this acquisition
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

If the token in Redis still matches, the script deletes the key and returns `1`; if the key is gone or belongs to another owner, it deletes nothing and returns `0`. Checking and deleting execute in the same server-side script, eliminating the network gap between `GET` and `DEL`.

~~~text
BAD:
    GET K == tokenA
    [lease expires; B acquires tokenB]
    DEL K              # mistakenly deletes B's lock

GOOD:
    EVAL(compare-token-and-delete, K, tokenA)
    # Prevents B from interleaving between check and delete in one Redis operation.
~~~

**Limitation:** an atomic Redis script does not prove Redis cannot lose state on failover, nor does it stop owner A from **writing to the database** after lease expiry. It only provides **safe owner-token release** within the currently visible lock state.

### 6.2. What does release result = 0 mean?

If release returns `0`, do not blindly assume it is an error requiring another `DEL`. Possibilities include:

- The lease expired and the key is gone.
- A new owner acquired a different token.
- An operational action deleted the key.
- Client logic passed the wrong token or wrong lock key.

Record `lock_release_not_owner_total` and investigate spikes, but **never bypass the owner check just to make release always return 1**.

### 6.3. Network errors during release

When a release command times out, the client cannot tell if the script ran. Retrying the script **with the same token** is generally safe regarding deletion: if already deleted it returns `0`; if a new owner holds the key the token won't match. Still, bound retries and honor operational deadlines; leftover locks expire via their lease.

## 7. Lease renewal: only a valid current owner may renew

If work runs longer than expected, heartbeat/renewal can be used. **Never** renew unconditionally via `PEXPIRE lockKey ttl`: once an old owner loses the lock, that command could extend a new owner's lock.

### 7.1. Renewal with atomic token check

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: current token
-- ARGV[2]: new lifetime in milliseconds (positive integer)
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

Only while the stored value still matches the current owner is the lease extended. Otherwise it returns `0` and the running worker must **stop considering itself the owner**.

### 7.2. Heartbeats can also be delayed

~~~text
10-second lease
t=0:  acquire
t=3:  renew succeeds
t=6:  renew succeeds
t=7:  20-second GC pause
t=27: process wakes up; lock may already belong to someone else
~~~

An automatic renewal scheduler cannot prevent long GC pauses, network drops, container freezes, or failovers. You must:

- Renew before deadline with a safety margin and monitor actual renewal latency.
- Abort/cancel work when ownership cannot be confirmed per policy.
- Never renew a lease endlessly for a hung task; enforce an overall **operation deadline**.
- Protect writes to destination resources via revisions/fencing in case an old owner wakes up and continues.

**Note:** even right after a successful renewal, that result only states the lock was valid when Redis processed the renewal. It does not automatically make subsequent prolonged side effects completely safe.

## 8. Fencing tokens: defending against resurrected old owners

A **random owner token** supports safe release/renewal by the current owner. It **does not order acquisitions**. A **fencing token** lets the destination resource distinguish **older ownership** from **newer ownership**.

Example where each lease is granted an increasing number:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock coordinator
    participant B as Worker B
    participant S as Protected storage
    A->>L: Acquire K
    L-->>A: Fencing token 41
    Note over A: A pauses, lease expires
    B->>L: Acquire K
    L-->>B: Fencing token 42
    B->>S: Write(valueNew, fence=42)
    S-->>B: Accepted
    A->>S: Write(valueOld, fence=41)
    S-->>A: Rejected (41 < 42)
~~~

**Mandatory condition:** storage must perform **atomic fencing-token checking and updating at write time**. If storage accepts every write blindly, stale writer A can still overwrite B even if the coordinator issued tokens 41 and 42 accurately.

### 8.1. Two token types serve different roles

| Token | Used for | Requirement |
| --- | --- | --- |
| **Owner token** | Ensuring only the current lock holder can renew/release | Random, unique per acquisition; Redis stores exact token |
| **Fencing token** | Destination resource rejects commands from older ownerships | Reliable monotonic ordering checked at write time |
| **Data revision** | Comparing newer/older source snapshots of an entity | Issued by source of truth or a verifiably ordered protocol |

An implementation may combine roles, yet must never conflate them by name and assume properties that do not exist.

### 8.2. Why plain `INCR` is not enough to claim strong fencing

Redis `INCR` increments an integer atomically on the active instance. Yet under asynchronous Redis replication, a failover that loses recent writes can break **monotonicity across failures**. Issuing a token in two separate commands also leaves a race window with lock acquisition.

When strong fencing guarantees are required, use a coordinator/sequencer and protocol with matching guarantees (such as a database transaction/sequence bound to row state, or a consensus-backed coordination service with verified semantics) and verify the token at the write site. Never treat `SET NX PX + INCR` as linearizable across failovers merely because each command is individually atomic.

### 8.3. Fencing at the protected resource

Conceptual protocol maintaining `lastFence`:

~~~text
on write(K, incomingFence, snapshot):
    atomic transaction at protected resource:
        if incomingFence < lastFence[K]:
            reject
        else:
            lastFence[K] = max(lastFence[K], incomingFence)
            write snapshot according to business/version policy
~~~

This is a conceptual protocol. You must define handling for **equal tokens**, duplicate retries, `lastFence` durability, failure/restarts, and data revisions. If the protected resource is a DB updating inventory or balances, transactional invariants are also required beyond the fence check.

## 9. Locks for stampede prevention: winner path and loser path

Distributed locks are most useful when **multiple pods miss an expensive key together**, not on every cache hit.

### 9.1. Recommended read path

~~~mermaid
flowchart TD
    A["Request needs key K"] --> B{"Cache has valid snapshot?"}
    B -->|Yes| H["Return cache hit"]
    B -->|No| C{"Try acquiring lease for K"}
    C -->|Succeeded| D["Double-check cache after acquire"]
    D --> E{"Cache already populated?"}
    E -->|Yes| R["Release with owner token, return valid copy"]
    E -->|No| F["Load source with timeout + budget"]
    F --> G["Publish with freshness/version checks as needed"]
    G --> R
    C -->|Failed| I["Bounded wait + jitter/backoff"]
    I --> J{"Cache has valid value now?"}
    J -->|Yes| H
    J -->|No, budget left| I
    J -->|Budget exhausted| K["Fallback/timeout per SLO, never wait forever"]
~~~

**Double-checking** matters: two requests can miss initially, yet when B acquires the lock after A releases it, A may have already filled the cache. Without rechecking, B performs a redundant source load despite no longer missing.

### 9.2. Winner pseudocode

~~~text
read(K):
    result = cache.get(K)
    if valid(result): return result

    token = randomPerAttempt()
    if tryAcquire(lockKey(K), token, boundedLease):
        try:
            result = cache.get(K)           # double-check
            if valid(result): return result

            snapshot = loadSourceWithTimeout(K)
            if not acceptable(snapshot): return handleAccordingToPolicy()

            publishIfAllowedByRevisionAndFreshness(K, snapshot)
            return snapshot
        finally:
            releaseIfOwner(lockKey(K), token)
    else:
        return waitAndRecheckOrFallback(K, boundedDeadline)
~~~

**Important warning:** this illustrates request-handling structure, not a proof of Redis cache correctness. `publishIfAllowedByRevisionAndFreshness` needs its own logic whenever data updates/invalidations can occur mid-load. Where staleness is allowed, the contract must specify when a loaded snapshot may be returned even after losing the lease. Where staleness is disallowed, verify at the source of truth at decision points.

**Read–invalidate–put race:** loader R holds the lock and reads snapshot revision 10; concurrently, writer W commits revision 11 and invalidates the data key; R can still put revision 10 **after the key was deleted**. R holding a lock coordinates only **loaders sharing that lock protocol**—it does not lock update transactions or block invalidation events unless all parties participate in a proven consistency protocol. Hence you still need revision/watermark/fencing at publish time or an acceptable freshness policy; never claim "having a lock means the cache is always right."

### 9.3. Loser path must not trigger a read storm

When a request fails to acquire the lock:

- Never run an unthrottled `while(true) GET lock` loop.
- Never fire 1,000 database queries "to avoid waiting" while the DB is already strained.
- Wait with **bounded exponential backoff + jitter**, or system-supported notifications.
- Recheck the **data cache**, not just whether the lock disappeared: the lock may be released after a loader failure.
- Bound attempt counts, total elapsed time, threads, and waiting async tasks.
- When budget expires, return a contractual error, stale fallback **only if business rules allow**, or a rate-limited / circuit-broken source query.

Fairness is not guaranteed: an earlier arrival is not guaranteed to acquire next after a lease expires. Never build SLOs assuming Redis leases provide a FIFO queue.

### 9.4. When the lock holder's load fails

If the database times out, the winner must never populate the cache with the timeout error as if "no product exists." Release safely and let the next attempt retry within bounds; for hot keys, apply policy-driven cooldowns or circuit breakers to prevent retry storms. **Negative caching** applies only to verified `NotFound` results, with short TTLs and proper scoping, never transient source errors.

## 10. Java/Spring Data Redis: a minimal lease adapter

The example below illustrates **owner tokens, lease durations, and safe release** on a Redis deployment. It is not a production-ready distributed lock library: it omits renewal, global fairness, failover-loss protection, fencing, and full instrumentation.

~~~java
import java.time.Duration;
import java.util.Collections;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class RedisLeaseManager {
    private static final String RELEASE_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> releaseScript;

    RedisLeaseManager(StringRedisTemplate redis) {
        this.redis = redis;
        this.releaseScript =
            new DefaultRedisScript<>(RELEASE_LUA, Long.class);
    }

    Lease tryAcquire(String lockKey, Duration duration) {
        if (duration.isZero() || duration.isNegative()) {
            throw new IllegalArgumentException("Lease must be positive");
        }
        String token = UUID.randomUUID().toString();
        Boolean acquired = redis.opsForValue()
            .setIfAbsent(lockKey, token, duration);
        if (!Boolean.TRUE.equals(acquired)) {
            return null;
        }
        return new Lease(lockKey, token);
    }

    long release(Lease lease) {
        Long result = redis.execute(
            releaseScript,
            Collections.singletonList(lease.lockKey()),
            lease.ownerToken()
        );
        return result == null ? -1L : result;
    }

    record Lease(String lockKey, String ownerToken) {}
}
~~~

Assuming the app configured Spring Data Redis, string key/value serializers, and Redis script support. `Lease` is a record holding **proof of initial acquisition**, not a guarantee that ownership remains valid after returning. The authoritative expiration lives in Redis; the app should also track an observed deadline/timeout to manage the task without using client clocks in place of store checks.

Usage:

~~~java
String lockKey =
    "lock:cache-load:v1:tenant:42:product:P123";
RedisLeaseManager.Lease lease =
    leases.tryAcquire(lockKey, Duration.ofSeconds(10));

if (lease == null) {
    return awaitCacheOrFallbackWithinDeadline(productKey);
}

try {
    ProductSnapshot existing = readValidCache(productKey);
    if (existing != null) return existing;

    ProductSnapshot loaded = loadSourceWithTimeout(productKey);
    // Publish only if allowed by revision/freshness policy.
    publishSafely(productKey, loaded);
    return loaded;
} finally {
    long released = leases.release(lease);
    if (released != 1L) {
        recordReleaseNoLongerOwnedOrUnknown(released);
    }
}
~~~

This is **illustrative usage**; `awaitCacheOrFallbackWithinDeadline`, `readValidCache`, `loadSourceWithTimeout`, `publishSafely`, `recordReleaseNoLongerOwnedOrUnknown`, and `productKey` must be defined by the application. If release throws a network error, record and handle it without masking the primary business exception; the remaining lease will expire naturally.

### 10.1. Three explicit limits of this adapter

1. **No renewal support:** if loading takes longer than 10 seconds, the lease can expire. Do not assume this adapter grants exclusivity for unbounded tasks.
2. **Does not stop stale writers:** `publishSafely` must guard against stale snapshots after lease loss whenever freshness/correctness requires it.
3. **No strong consistency across failovers:** Redis async replication or cluster operations can alter lock behavior during node failures. Use only within an evaluated risk tolerance.

## 11. Caffeine, Redis, and Spring Cache: tiering lock scopes properly

### 11.1. Local load coalescing in Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductSnapshot> local =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .build(key -> repository.loadSnapshot(key));

ProductSnapshot snapshot = local.get(productKey);
~~~

Within **one instance**, Caffeine `LoadingCache.get` coordinates same-key loaders so every thread does not call `loadSnapshot`. Yet each pod maintains its own `LoadingCache`; 10 pods can still load the same key from the database together.

A sensible layout is **Caffeine L1** lazy-loading from **Redis L2**, triggering cluster-coordinated source reads only on a Redis miss. Never place a Redis lock on **every Caffeine hit**, as that forfeits local caching benefits.

### 11.2. Spring Cache `@Cacheable(sync = true)`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync = true` asks the cache provider to coordinate same-key loads when supported. It **does not create distributed leases, owner tokens, renewal, or fencing across all Redis/Caffeine instances**. Actual semantics depend on `CacheManager`/provider, framework version, Spring proxy routing, and error handling. Never assume `sync=true` is a production-grade distributed lock.

In particular, self-invocation within the same bean bypasses the Spring proxy and skips cache interception. When distributed coordination is required, design an explicit adapter/contract at the source-read layer behind L2 misses.

### 11.3. Redis lock key is not Redis data key

~~~text
Data key: catalog:v4:tenant:42:product:P123
Lock key: lock:cache-load:v1:tenant:42:product:P123

Data TTL: 120 seconds, per freshness budget.
Lock lease: 10 seconds, per operation deadline.
~~~

When the data key is invalidated by a price update, **do not blindly delete the lock key** held by a valid loader. If old work must be aborted, design cancellation/version/revision fencing; blind lock deletion lets a second loader run while the first may still write.

## 12. Another example: locks cannot replace database transactions

Suppose two requests deduct inventory concurrently. Relying solely on a Redis lease:

~~~text
A acquires lock inventory:SKU1, tokenA.
A reads available=10, prepares to deduct 2.
A pauses; lease expires.
B acquires tokenB, deducts 3 and commits available=7.
A wakes up, writes available=8 from old snapshot.
~~~

The database is wrong due to a lost update. Even though A did not delete B's lock, A still overwrote after losing the lease.

For invariants (no overselling, no double charging):

- **The database is the source of truth**, using optimistic versions, row locks, atomic conditional updates, unique constraints, and proper idempotency.
- If distributed locks are used to reduce contention, still **verify ownership/fencing at write time** or rely on DB-enforced revisions/transactions.
- Never use a cache entry or Redis lease as the sole durable confirmation that a financial command completed.

Example atomic inventory deduction SQL:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

The application must check updated row count, manage order transactions, and retry with idempotency keys. This statement protects a single-row DB invariant within a compatible transaction; it does not replace multi-warehouse order/allocation logic.

### When can you skip distributed locks?

Once the DB already handles concurrency properly and hot-key loads are coalesced via cache providers / local single-flight, Redis locks sometimes just add complexity. Measure real benefit: **do concurrent loads and DB QPS drop**, or do requests merely wait longer?

## 13. Single-node Redis, replication, and alternative coordinators

A Redis primary serves `SET NX PX` and Lua compare-delete **atomically on that instance**. With replicas and automatic failover using asynchronous replication, however:

~~~text
1. A acquires lock on old primary, receives OK.
2. Primary crashes before the lock replicates to a replica.
3. Replica lacking the key is promoted to primary.
4. B acquires the same lock on the new primary, also receives OK.
5. A may still be running.
~~~

This scenario shows why **replicated Redis does not automatically create an unbreakable lock across failovers**. Acceptable risk depends on impact:

| Purpose | Consequence of two concurrent loaders | Recommended choice |
| --- | --- | --- |
| Reduce duplicate DB loads for display caches | Usually extra load/latency; manageable via load caps | Redis lease may suffice **as performance optimization**, plus data fencing if needed |
| Run a retryable/idempotent task on one worker | Duplicate work possible | Coordinator + idempotency + source check; consider lease/fencing |
| Control hardware or enforce strictly one writer for irreversible effects | Mistakes can be severe | Coordinator/protocol with stronger consistency guarantees and resource fencing |
| Money/inventory transactions that must never lose updates | Can break invariants | DB transactions, atomic updates, versions/constraints; never Redis lease alone |

### 13.1. Is Redlock the default answer?

**Redlock** is a protocol using multiple independent Redis masters and a quorum under specific timing assumptions to avoid single-node reliance. It is not merely turning on replication, nor is it **automatic proof of strong consistency for every workload**. Safety evaluations must consider clock drift, network delays, failover, lease expiry, and above all whether **the destination resource enforces fencing**.

For strict correctness, consider tools with suitable consistency models and transactions/fencing, such as database locks/row versions or consensus-based coordination services (e.g., ZooKeeper/etcd/Consul when properly configured and used). Regardless of tool, **an expired lease cannot stop a paused process**; the protected resource must still validate authority.

## 14. Choosing lease duration, wait timeouts, and retries from data

Do not copy `lease=30s` or `retry=100ms` from a blog post and apply it to every endpoint.

### 14.1. Latency components

On a data-loading path:

~~~text
T_operation =
  source lookup or Redis L2 lookup
  + deserialize/transform
  + publish cache/metadata
  + network/queue/scheduling overhead
~~~

Measure p50/p95/p99 and extreme durations (GC pauses, network outages, DB lock waits) in production-like environments. No finite lease is guaranteed longer than every possible pause, so safety margins **cannot replace fencing/correctness checks**.

### 14.2. An illustrative parameter set

| Parameter | Illustrative test value | Rationale and conditions |
| --- | --- | --- |
| Source load p99 | 180 ms | Measured from real traces, excluding incidents |
| Loader timeout | 1 second | Bounds I/O, must fit SLO |
| Lease | 3 seconds | Headroom for normal work and most tails; not guaranteed across process pauses |
| Loser wait budget | 250 ms | Depends on request latency budget |
| Retry delay | 10–80 ms with jitter | Prevents losers from hitting Redis in lockstep |
| Cache TTL | 120 seconds | Data freshness, independent of lease |
| Max concurrent DB loaders | e.g., 20 cluster-wide | Must be designed/measured, not guessed from pod count |

These numbers **illustrate the reasoning process**, not defaults to copy verbatim into production. When loser wait budgets are shorter than loader p99, some requests will time out waiting; define an explicit response policy rather than assuming all requests hit.

### 14.3. Bounded waiting and backpressure

A retry loop should enforce:

1. **An overall deadline** from the request or job, not just per-Redis-command timeouts.
2. **Bounded backoff + jitter**; never hot-spin.
3. **Recheck the data cache** on each interval, stopping as soon as a sufficiently fresh value appears.
4. **Prompt cancellation/interruption** if the request cancels.
5. **Concurrency budgets** for loaders and waiting requests.
6. Explicit fallback past deadline, avoiding fail-open unbounded database queries.

If a hot key fails repeatedly, consider cooldowns / circuit breakers. If stale data may be served during a stale-while-revalidate window, state maximum age explicitly in the contract; never use stale data for authorization or transactions if business rules forbid it.

## 15. Common mistakes: locks right in form, wrong in ownership

| Wrong pattern | Consequence | Fix |
| --- | --- | --- |
| `GET lock` then `SET lock` | Two pods both think they took the lock | Atomic `SET ... NX PX` |
| `SET NX` then `EXPIRE` in two commands | Crash in between leaves a lock with no TTL | Set expiration in the acquire command |
| Fixed `"locked"` value for every owner | Cannot tell old vs. new owner apart | Unique owner token per acquisition |
| `finally { DEL lockKey; }` | Old owner deletes new owner's lock | Atomic compare-token-and-delete |
| Separate `GET token` then `DEL` | Lease can expire between check and delete | Lua script / suitable atomic primitive |
| `PEXPIRE` without checking token | Extends someone else's lock | Compare-token-and-renew |
| Trusting lease validity because client just checked | Lease can expire immediately after check | Resource-level fencing/revisions when needed |
| No lease expiration | Crashed process holds lock forever | Bounded lease and recovery |
| Overly short lease without protection | Old and new jobs both write | Timeouts, fencing, versioning; not just longer leases |
| Overly long lease | Slow recovery when owner dies | Measure operation duration, cap deadlines, proper renewal |
| Unbounded spin loop waiting for lock | Redis QPS/CPU and p99 climb | Backoff/jitter + wait deadline |
| No double-check of data cache | Redundant DB load after acquiring lock | Recheck cache inside lock workflow |
| One catalog-wide lock | One hot key stalls all other keys | Lock at the right unit of contention |
| Using distributed lock instead of DB transaction | Lost updates or broken invariants | DB versions/transactions/constraints |
| Relying on replicated Redis failover | Both sides may acquire lock across failover | Assess consistency model, resource fencing |
| Treating `@Cacheable(sync=true)` as distributed lock | Pods still load concurrently | Verify provider and design explicit coordination |

## 16. Operational safety: treat locks like a critical dependency

### 16.1. Metrics

| Metric | What you want to know |
| --- | --- |
| `lock_acquire_success_total` and `lock_acquire_failure_total` | How many requests win vs. miss the lock? |
| `lock_acquire_latency_p95/p99` | Does Redis locking inflate tail latency? |
| `lock_wait_duration` and timeout ratio | Are too many losers waiting past SLO? |
| `lease_expired_during_work_total` | Are leases too short, hitting GC pauses, or loaders slow? |
| `lock_release_not_owner_total` | Did owners lose leases, use wrong tokens, or were keys deleted? |
| `lock_renew_failure_total` | Disconnects, pauses, or ownership changes? |
| `fencing_rejection_total` / stale-writes rejected | Are old jobs still trying to write and getting blocked? |
| `cache_load_concurrency` and single-flight dedupe | Are same-key duplicate loads dropping? |
| DB QPS, source CPU, DB p95/p99 | Is the lock actually protecting the source? |
| Cache hit/miss and stampede events | Are eviction, TTL, or invalidation causing miss storms? |
| Redis errors, failovers, restarts, lock key count | Is the lock store stable and do lock keys expire cleanly? |
| Data freshness / revision mismatch | Is performance locking hiding stale-data bugs? |

Never put unbounded `tenantId`, product IDs, or owner tokens into infinite-cardinality metric labels. Put them into access-controlled, sampled traces/logs while grouping metrics by cache name, operation, region, shard, and status.

### 16.2. Logging a single acquisition

A trace might record:

~~~text
operation=cache_load
lock_scope=product_snapshot
lock_key_hash=<stable non-sensitive hash>
owner_attempt_id=<random id for tracing>
acquired=true
lease_ms=3000
load_ms=142
release_status=owner_released
snapshot_revision=142
~~~

Never log raw tokens if they could act as credentials on systems lacking strict Redis permissions. Redis keys and `EVAL` commands need proper authorization/quotas; never let user input pick arbitrary lock namespaces or create unbounded keys causing memory pressure.

### 16.3. Warning signs

- Lease expirations rise alongside GC pauses or DB query p99.
- Acquire failures spike right after thousands of cache keys expire together.
- `not owner` release statuses jump right after a Redis failover.
- DB QPS stays high despite high acquire success: losers may still be loading on their own or loads bypass the lock.
- Redis unavailability sends all requests straight to the DB unboundedly.
- Stale writes are blocked by fencing: that signals the protection layer is doing necessary work, not a reason to "disable version checks."

## 17. Concurrency testing with deliberate schedules

Tests that merely spawn 100 threads with random sleeps miss subtle bugs. Use **latches/barriers, fake adapters at I/O boundaries, fault injection**, and real Redis for lock semantics that must be verified.

### 17.1. Test A: only one acquire while lease is valid

~~~text
Given: lock K does not exist.
When: 100 workers concurrently tryAcquire(K), each with a distinct token.
Then: only one worker receives OK in a healthy Redis state,
      other workers must not run protected work on their own.
After: owner releases with the right token, another worker can acquire.
~~~

Tests must hit the same key, not a separate key per worker. For Redis failover, write dedicated tests; never assume from single-node Redis that safety holds when primary changes.

### 17.2. Test B: old owner does not delete new owner's lock

~~~text
1. A acquires K with tokenA, very short lease.
2. Wait or control time so A's lease expires.
3. B acquires K with tokenB, confirm success.
4. A calls release(K, tokenA).
5. Assert release returns 0; GET K still equals tokenB.
6. B calls release(K, tokenB) and gets 1.
~~~

This is the single most important test separating blind `DEL` from compare-and-delete. Never fake it by letting A "know" B's state via shared memory; Redis must execute the atomic check.

### 17.3. Test C: do not renew new owner's lock

~~~text
1. A acquires tokenA, lease expires.
2. B acquires tokenB.
3. A sends renew(K, tokenA, 10s).
4. Assert result is 0 and B's lock TTL was not extended by A's call.
5. B renews with tokenB successfully.
~~~

Distinguish renew result from TTL; use `PTTL`/controlled clocks when testing timing boundaries, allowing minor real-time jitter.

### 17.4. Test D: stale writer after lease expiry

~~~text
1. A acquires lease, loads snapshot v10, then pauses before publish.
2. A's lease expires. B acquires, reads v11, and publishes v11.
3. B releases. Let A resume publishing v10.
4. If publish is unconditional, the test can observe v10 => bug exposed.
5. If contract forbids regression, protected storage rejects A
   using atomically checked revision/fencing.
~~~

Owner tokens on release **are not enough** to pass Test D; version/fencing at the write site is required.

### 17.5. Test E: winner crashes, losers do not wait forever

~~~text
1. A acquires K and gets killed before populating cache.
2. 500 requests miss K together and fail to acquire.
3. Assert every request waits within deadline and rechecks cache with backoff.
4. Once lease expires, an eligible party is allowed a fresh acquire.
5. Assert DB concurrency stays within budget and system recovers.
~~~

### 17.6. Test F: Redis unavailable or failover

~~~text
1. Redis unreachable: tryAcquire times out/errors.
2. Requests do not assume they hold the lock.
3. Fallback bounds load or fails per policy.
4. On primary failover, evaluate when an ACKed lock
   was not yet replicated to the new primary.
5. If invariants require strong protection, resource fencing/DB guards still protect.
~~~

Never treat tests mocking `StringRedisTemplate` as sufficient for `SET NX PX`, Lua atomicity, TTL, network timeouts, and failover. Mocked unit logic is useful, yet integration tests against real Redis and fault injection are essential.

## 18. Four scenarios for choosing a solution

### A. Catalog cache API with hot keys, display-only data

**Problem:** 20 pods miss a key together after Redis expires. Each DB load takes 100 ms; brief staleness is acceptable per policy.

**Approach:** Caffeine coalesces loads within a pod, Redis serves as shared L2, and only on Redis miss does a per-key lease cut cluster-wide duplicate loads. Losers perform bounded waits and recheck Redis. Data TTL matches freshness, lock lease matches load deadline. Occasional duplicate loads during Redis failover are acceptable, while DB QPS and stale snapshots are monitored.

**Note:** price-update events can arrive while a loader holds a lease; if stale snapshots must not be written, you still need revision checks/invalidation rather than relying on "I hold the lock."

### B. Once-per-shard report sync job

**Problem:** the same shard can be picked up by multiple workers after a pod crashes.

**Approach:** use durable job state/leases and idempotent processing, plus fencing at the result sink if jobs can run long. If a retry runs, it must not emit two conflicting published reports. Define operation deadlines, checkpoints, and recovery.

### C. Inventory updates on orders

**Problem:** must never oversell.

**Approach:** DB transactions with atomic updates/versions/constraints and order idempotency are mandatory. A Redis lease, if used, only curbs contention and is never the authority deciding outcomes. Never let an old post-lease owner overwrite newer state.

### D. Permission or session revocation

**Problem:** a revoked permission must stop being accepted per security contract.

**Approach:** never rely on Redis locks + cache TTL as the final authorization check. Use source/credential revisions or a lookup with an appropriate consistency model at the decision point; event-driven invalidation and leases only assist coordination and do not eliminate forbidden stale windows.

## 19. Hands-on exercise: preventing stampedes and proving safe release

Design a Spring Boot service with:

- 8 pods, each with capacity-bounded **Caffeine L1**; shared **Redis L2**.
- PostgreSQL as source of truth; loading a product snapshot takes ~80 ms p95, ~180 ms p99.
- 300 hot keys account for 70% of traffic; after deploys or TTL expiry, 1,000 requests can miss together.
- Experimental Redis data TTL 120 seconds, Caffeine TTL 15 seconds; displayed prices have a separate freshness budget.
- Lock uses a separate key per tenant + product + value variant, testing a 3-second lease; losers wait up to 250 ms.
- A price-change job can commit a new revision while an old loader is still running.

### Task 1: define the acquire/renew/release protocol

Fill out the table:

| Field | Required contract |
| --- | --- |
| Lock key | Matches unit of contention, separate from data key and scoped by tenant |
| Owner token | Random, unique per acquisition |
| Acquisition | `SET K token NX PX leaseMs` in one operation |
| Lease expiry | Others may try acquiring; old owner must stop assuming authority |
| Renewal | Renew only if key still holds matching token; operation has deadline |
| Release | Atomic token compare and `DEL`; never deletes someone else's lock |
| Failure path | Timeouts, ambiguous acquire, Redis outage, process crash |
| Stale writer guard | Revision/fencing/transaction protection at the protected resource |

### Task 2: draw the cache-miss flow

1. Requests read Caffeine L1; on miss, read Redis L2.
2. Only Redis misses try the distributed lock. The winner double-checks Redis and queries PostgreSQL with a timeout.
3. On load success, verify revision/freshness before publishing; release lock via compare-delete.
4. Losers perform bounded wait and recheck Redis without triggering a source-query wave.
5. When the winner dies or source fails, the lease expires and recovery takes over. Trace the case where two pods run after the old owner's lease expires.

### Task 3: write deterministic timeline race tests

Create four tests:

~~~text
T1: 100 acquires on same K -> 1 winner within the same Redis instance.
T2: A's lease expires, B acquires K, A releases -> does not delete B's lock.
T3: A's lease expires, B acquires K, A renews -> does not extend B's lease.
T4: A pauses, B publishes v12, A resumes with v11
    -> resource blocks old copy from overwriting if policy forbids stale.
~~~

### Task 4: measure before and after

Measure `lock_acquire_success/failure`, wait p95/p99, release-not-owner, lease-expired-during-work, DB QPS, number of duplicate loads, API p95/p99, L1/L2 hit ratio, Redis QPS/memory, GC pauses, and revision mismatches. Compare against **no distributed lock** under identical workloads and fault conditions, rather than looking only at acquire success counts.

### Self-check questions

1. Why is `SET NX PX` safer than `GET; SET; EXPIRE`?
2. Why does a lock need a unique owner token per **acquisition** rather than a fixed value?
3. If A pauses until its lease expires and B acquires the lock, what happens when A calls `DEL K`?
4. Does comparing the token and deleting via two commands (`GET`, `DEL`) still race? How does a Lua script help?
5. Why can an unconditional `PEXPIRE` extend another owner's lease?
6. Once a lease expires, what makes a fencing token different from a random owner token?
7. Why must the protected resource verify fencing/version instead of trusting the lock service alone?
8. How can a single-primary Redis lock fail during failover with asynchronous replication?
9. Does `@Cacheable(sync=true)` mean a distributed lock exists across all Spring Boot pods?
10. When the winner fails to load from the source, what should losers do to avoid a stampede?
11. Why must lock leases and cached data TTLs be sized separately?
12. For inventory or financial transactions, why does a Redis lease not replace DB transactions and idempotency?

**Completion criteria:** you can explain **ownership, lease duration, safe renewal, and safe release** of a distributed lock; implement and verify `SET NX PX`, compare-token-and-delete, and compare-token-and-renew; demonstrate the limits when an old owner wakes up past its lease and propose revision/fencing at the write site. When applying to **DATA_CACHING**, add locks to cut duplicate loads only when genuinely beneficial, while preserving cache keys, TTLs, invalidation, Caffeine, Redis, Spring Cache, and source-load measurements so correctness is never traded away for a fast cache hit.
