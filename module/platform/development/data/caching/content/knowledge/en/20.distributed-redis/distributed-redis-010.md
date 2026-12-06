# Designing Distributed Locks on Redis and Guarantee Limits

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **in-JVM local locks**, **distributed locks**, **time-bounded leases**, **fencing tokens**, and **transactions**, specifying the exact guarantees each provides.
- Use `SET key value NX PX ttl` to attempt acquiring a Redis lock with a unique token; release and renew locks via Lua **comparing the token before mutating**.
- Analyze hazardous failures from worker GC pauses, slow origin requests, network partitions, client timeouts, lease expirations, and Redis primary failovers.
- Explain why **TTL locks do not automatically stop stale writers**, and why re-checking the lock right before writing still fails to guarantee safety.
- Design **fencing/version guards at the side-effect destination** whenever old writes must not overwrite newer ones.
- Choose among single-flight, Redis leases, Redlock, job queues, optimistic locking, and authoritative origin transactions according to criticality.
- Integrate Redis locks into cache refresh flows with bounded retries/concurrency, timeout handling, and observability via metrics and timeline tests.

## 1. Frame the Problem Properly: What Is the Lock For?

In the **DATA_CACHING** module, caches reduce latency and origin load while preserving correctness, freshness, and capacity. When a very hot key expires, many Spring Boot instances may concurrently query the database and update Redis. A **distributed lock** can curtail duplicate loads. However, the right design depends heavily on intent:

| Goal | What Does a Duplicate Run Cause? | Initial Approach |
| --- | --- | --- |
| **Performance optimization:** refresh product description | Extra origin QPS, wasted CPU/network, slower APIs | Single-flight + load limits; Redis lease if cross-instance dedup truly matters |
| **Idempotent task coordination:** rebuild cache | Repeats expensive work | Lease/claim + operation ID + retries and reconciliation |
| **Correctness protection:** deduct stock or post ledger | Overselling, financial loss, or out-of-order writes | Authoritative origin transactions/CAS; fencing if distributed workers can write after losing authority |
| **Exactly-once execution** | Client timeout leaves completion status unknown | Destination-side idempotency/dedup, not locks alone |

**Principle:** a Redis lock is a bounded coordination hint, never proof that the overall system provides atomic transactions, durability, exactly-once, or linearizability.

For example, an API reading `product:42` handles 5,000 requests/second. When caches miss, if every request queries a database taking 300 ms/query, concurrency spikes enormously. A Redis lease can elect one worker to load while others wait within bounds or serve **valid stale data**. Yet if the elected worker dies, recovery is needed; if the old worker wakes up after its lease expires, it may still attempt to write.

## 2. Four Concepts That Must Not Be Conflated

| Concept | Nature | What It Does Not Guarantee |
| --- | --- | --- |
| **Local mutex** | Blocks threads within one process/JVM entering a critical section | Does not block other processes or other Spring instances |
| **Redis lock/lease** | A key representing **time-bounded** ownership on the contacted Redis | Old workers automatically halting at TTL expiry; ownership surviving every failover |
| **Fencing token** | Increasing sequence issued per grant, verified by the write destination | Token durability/monotonicity if the token issuer isn't reliable |
| **Origin transaction/CAS** | Checks conditions and commits atomically where data lives | Auto-updating all Redis caches or JVM Caffeines simultaneously |

### Safety, Liveness, and Performance

Express goals through explicit properties:

1. **Desired safety:** under the chosen design and failure model, no two actors simultaneously gain authority to produce **conflicting side effects**; or if two workers run concurrently, the sink rejects stale results.
2. **Desired liveness:** if the holder crashes, the system can grant ownership to a new worker within finite time.
3. **Desired performance:** reduce duplicate refreshes, prevent origin overload, lower latency and coordination overhead.

A Redis key with TTL aids **liveness recovery when holders fail to release**, yet achieving end-to-end safety requires accounting for Redis failovers, client pauses, networks, write sinks, and business semantics. The word "lock" alone never defines a failure model.

## 3. Minimal Lease Design with Redis

To attempt acquiring a lock for a resource:

```redis
SET lock:catalog:{tenant9:product42} "4e5f7c0d-unique-owner-token" NX PX 5000
```

Meaning:

- `lock:catalog:{tenant9:product42}` names a specific resource using consistent schema and tenant scope.
- `value` is a **random, collision-resistant owner token**, generated **fresh on every acquisition attempt**.
- `NX`: create only if the key **does not yet exist**.
- `PX 5000`: key expiration in milliseconds, here 5,000 ms.
- Redis returns success when the lock is created, or fails to set if already held.

**You must combine NX and TTL in one command.** A two-step pattern:

```redis
SETNX lock:catalog:42 owner-1
PEXPIRE lock:catalog:42 5000
```

leaves a gap: if the process dies after `SETNX` before `PEXPIRE`, the key persists forever without a TTL. Never use the two-step approach as a base design.

### Lease-Protected Cache Refresh Flow

```mermaid
sequenceDiagram
    participant A as API instance A
    participant B as API instance B
    participant R as Redis lock/cache
    participant D as Catalog source
    A->>R: GET cache:product42
    R-->>A: MISS
    B->>R: GET cache:product42
    R-->>B: MISS
    A->>R: SET lock NX PX 5000, token A
    R-->>A: OK
    B->>R: SET lock NX PX 5000, token B
    R-->>B: Failed to acquire
    A->>D: Load product42
    D-->>A: Product v18
    A->>R: Write cache if version/generation valid
    A->>R: Release only if token still equals A
    B->>R: Retry reading cache after backoff
    R-->>B: Product v18
```

This diagram shows the **happy path under healthy Redis**. It does not prove Redis keeps exclusivity across replica failovers or stops worker A after lease expiry.

## 4. Why Owner Tokens Must Differ

If every worker writes `"locked"` or a fixed token, an old worker cannot distinguish the lock it once acquired from a new lock acquired by another worker.

Timeline:

1. A acquires lock with token `A-123`, 5-second TTL.
2. A pauses longer than 5 seconds; Redis expires and deletes the key.
3. B acquires the same key with token `B-456`.
4. A resumes and executes an unconditional `DEL lock`.
5. A just deleted **B's active lock**.

Thus tokens must be unique per acquisition attempt, and **release must verify the token atomically**.

Use a random UUID from a cryptographic RNG, or 128 secure random bits encoded as a string. **A random owner token is not a fencing token:** it verifies *lease identity* without ordering which lease is newer.

Avoid logging full owner tokens. Log shortened fingerprints for debugging, as exposed tokens allow unauthorized lock releases/renewals.

## 5. Unlock with Compare-and-Delete, Never Raw DEL

Wrong:

```redis
DEL lock:catalog:{tenant9:product42}
```

This ignores who owns the lock. The proper pattern is a Redis Lua script checking the token and deleting in **one server-side execution**:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token of current acquisition
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Example call:

```redis
EVAL "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end" 1 lock:catalog:{tenant9:product42} "A-123"
```

If the key expired or changed owners, the script returns `0` and **leaves the new lock untouched**. In Redis 8.4 and environments/clients supporting conditional value-comparing deletes, corresponding native commands can substitute for scripts; select based on your actual Redis version and client.

**Checking the token client-side is not enough:**

```text
GET lock  -> A-123
            (lease expires, B acquires token B-456)
DEL lock  -> deletes B's lock
```

Separate `GET` and `DEL` calls have a race. Check-and-delete must run atomically **on the Redis node owning the key**.

## 6. Renewing TTL Must Compare Tokens and Still Promises No Exclusivity

If work can outlast the TTL, some systems renew leases via heartbeats. Never call `PEXPIRE` unconditionally:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
-- ARGV[2] = new TTL, milliseconds
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("INVALID_TTL")
end
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ttl)
end
return 0
```

Upon receiving `0`, the worker must consider the lease lost and **start no further side effects requiring lock ownership**. For ongoing background work:

- Enforce deadlines and cancellation/interruption where source libraries support it.
- Monitor heartbeats; stop dispatching new side effects once renewal fails.
- **Never assume** an already-sent HTTP/JDBC request vanishes just because a Java future was canceled.
- Destinations receiving writes need **version/fencing guards** whenever stale outputs cause harm.

### Why Heartbeats Do Not Eliminate All Risk

Suppose A suffers a 15-second stop-the-world GC pause; heartbeats freeze too. A's 5-second lease expires; B acquires the lock. When A unfreezes, an already-dispatched request can still hit the destination. A could also lose connectivity to Redis while staying connected to the database. Heartbeats reduce the odds of lease expiration, **not control effects after ownership is lost**.

## 7. Classic Timeline: TTL Expires Yet Stale Worker Still Writes

```text
T=0s    A: SET lock NX PX 5000 succeeds; loads origin v17
T=1s    A: GC pause/network stall before writing cache
T=5s    Lock A expires in Redis
T=6s    B: SET lock NX PX 5000 succeeds; loads origin v18
T=7s    B: writes cache v18; releases with token B
T=9s    A: resumes, writes cache v17 unconditionally
T=10s   Readers receive v17 instead of v18
```

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant C as Cache value
    A->>R: SET lock NX PX 5000 (token A)
    R-->>A: OK
    A->>A: Pause > TTL
    Note over R: Lease A expires
    B->>R: SET lock NX PX 5000 (token B)
    R-->>B: OK
    B->>C: PUT value v18
    B->>R: Release lock B
    A->>C: PUT value v17 (dangerous)
    Note over C: V17 regresses state without version guard
```

This is why **leases alone never guarantee correctness**. "A once got OK from Redis" is not permanent authority, and **nothing guarantees** A halts the instant Redis deletes the key.

Even checking `GET lock == tokenA` right before `SET cache` fails to close the race: the lease can expire **between those two calls**. Checking the token and writing **together inside Redis** within the same slot is possible via a Lua script; yet writes to **databases, object stores, or other shards** remain outside that atomic section.

## 8. Separate Lock Coordination from Destination Protection

A stronger design separates:

- **Coordinator/lease store:** throttles how many workers run concurrently.
- **Protected resource/sink:** where data changes take final effect.
- **Guard:** sink-side rule rejecting late or lower-version side effects.

For example, when cache merely mirrors Catalog:

```text
Worker A ---\
             \--> Redis lease: picks preferred refresh worker
Worker B ---/
                     |
                     v
              Read Catalog source
                     |
                     v
             Candidate(value, sourceVersion)
                     |
                     v
      Check version/generation at cache sink
                     |
                  Accept / Reject
```

When the sole goal is preventing cache stampedes, **occasional duplicate refresh workers** are fine provided:

1. Origin QPS stays capped.
2. Same-key loads coalesce where possible.
3. Stale values serve only within TTL/freshness policy.
4. Older results never regress caches after newer data was accepted.

For business mutations like deducting stock, **guards must live at the Inventory database/service**, never solely in Redis cache.

## 9. Fencing Tokens: Ordering to Block Stale Workers

A **fencing token** is a sequence number incremented every time resource protection is granted. Write destinations verify the token **atomically when applying side effects**.

Example:

```text
Lease A granted fence=101
Lease B granted fence=102

B writes to resource -> lastFence = 102
A arrives late with fence=101 -> sink rejects
```

```mermaid
sequenceDiagram
    participant A as Worker A, fence=101
    participant B as Worker B, fence=102
    participant D as Resource sink
    A->>A: Pause
    B->>D: WRITE(value v18, fence=102)
    D-->>B: ACCEPT; lastFence=102
    A->>D: WRITE(value v17, fence=101)
    D-->>A: REJECT: 101 <= lastFence
```

Requirements for fencing to hold:

- Tokens are **issued in reliable order**, never repeating/regressing across failovers within the chosen failure model.
- Tokens bind to the **exact protected resource and scope**; never mix tokens across tenants or aggregates.
- The sink **persists the highest seen token** and checks-and-updates **atomically**, never separating client-side `GET lastFence` and `UPDATE`.
- If the sink loses/rolls back its stored token, it must recover or reject unverified operations.
- Tokens may be global or per-resource, provided comparisons match that scope.

### Database CAS Example

A source table carries a `last_fence` column and payload; on each write:

```sql
UPDATE protected_resource
SET payload = :newPayload,
    last_fence = :fence
WHERE id = :resourceId
  AND last_fence < :fence;
```

When zero rows update, clients must distinguish nonexistent resource, stale fence, and other business rules. First-time inserts, transaction isolation, schemas, and idempotency require separate design.

**Never substitute fencing for origin versions when meanings differ.** Fencing orders execution authority; `sourceVersion` orders committed data revisions. For cache refreshes, `sourceVersion` suffices to block stale reads when stored/compared reliably. For jobs mutating shared resources, sink-verified fencing may be essential.

### Where Do Fence Numbers Come From?

**Never assume `INCR lock:fence` on single-primary/Cluster Redis is a durable, linearizable sequencer across all failovers.** Async Redis replication can lose recently ACKed increments, leaving the new primary's counter lower. If correctness demands non-regressing fence ordering, obtain tokens from a store with verified semantics (e.g., an authoritative database transaction/sequence or a consensus coordination service), and verify tokens inside the sink's transaction.

If Redis only trims load and the sink safely checks `sourceVersion`, avoid building a stronger sequencer than business rules require.

## 10. Redis Replication and Failover Can Produce Two Holders

Standard Redis primary–replica setups use asynchronous replication. Scenario:

1. Client A sets lock `L` on primary P and gets `OK`.
2. P crashes **before** lock `L` replicates to replica R.
3. R promotes to new primary; `L` does not exist on R.
4. Client B acquires `L` on R and gets `OK`.
5. A may keep executing based on its earlier `OK`.

Now **two workers simultaneously believe they hold exclusive rights**. `SET NX PX` is atomic on primary P at execution time, yet **does not guarantee mutual exclusion across failovers**.

### Does WAIT Turn Redis into a Strongly Consistent Lock Service?

`WAIT` waits for replicas to acknowledge receiving writes per Redis semantics, yet **never turns Redis replication into consensus or strictly durable/linearizable transactions**; persistence, primary election, ACKs, networks, and client errors still apply. Never point to any `WAIT` setting and claim locks never vanish on failover.

### State the Failure Model Accurately

| Condition | What Can Be Expected | What Must Not Be Promised |
| --- | --- | --- |
| Stable single Redis primary, no failover | `SET NX PX` grants at most one key owner at a time per live Redis state | Old worker halts at TTL |
| Client pauses or network partitions | TTL expires the key so a new worker can acquire | Old worker halts immediately or late side effects never hit sink |
| Primary crashes before replicating lock | New worker can acquire lock on promoted replica | Strictly one holder across the whole timeline |
| Client times out acquiring lock | Unknown whether SET succeeded if reply dropped | Retrying with a new token assuming prior attempt failed |
| Redis Cluster reshard/failover | Clients handle redirects/retries; lock state follows slot and replication | Cross-shard atomic transactions |

When applications need **strict mutual exclusion protecting assets**, a bare Redis lease is rarely strong enough. Let the final resource enforce invariants or pick a coordination system matching your guarantees.

## 11. Redlock: Understanding Both the Algorithm and Its Limits

**Redlock** uses multiple independent Redis instances to attempt lock acquisition via quorum rather than relying on one primary with async replication.

General concept in a typical setup:

1. Deploy **N independent Redis primaries**, not replicas of one primary.
2. Client generates a random token and attempts `SET NX PX` on the same resource across instances sequentially/concurrently with short per-instance timeouts.
3. Acquisition succeeds only upon winning a **majority** (quorum) with **elapsed time** remaining below TTL minus safety margins.
4. Effective lease validity shrinks by acquisition duration and clock-drift allowances.
5. On failure, client attempts to release acquired locks early rather than holding until TTL.

Example N=5, needing 3/5 successes plus timing conditions. **This describes the algorithm, not an unconditional real-world guarantee.**

### Limits That Must Be Stated Clearly

- Relies on clock and timing assumptions; network delays, GC pauses, and OS scheduling can break useful timing bounds.
- A worker can keep executing **after valid lease time expires**.
- Redlock **does not issue sink-checked fencing tokens by itself**.
- Running multiple independent Redis instances raises cost, RTT, and edge-case complexity; never replaces idempotency.
- Redlock safety under harsh failure models is a subject of technical debate; never advertise it as an absolute linearizable distributed transaction.

**Selection rule:** for cache refreshes merely curbing QPS, a best-effort lock plus single-flight/backoff may suffice. For strong correctness operations, use authoritative sources with fencing/CAS or suitable consensus coordination; **never treat Redlock as an "absolutely safe" default**.

## 12. Redis Cluster, Hash Slots, and Atomic Scope

Redis Cluster distributes keys across **16,384 hash slots**. Each lock key belongs to one slot; that slot's primary runs single-key commands on it.

```text
lock:catalog:{tenant9:product42}
cache:catalog:{tenant9:product42}
guard:catalog:{tenant9:product42}
```

All three share hash tag `tenant9:product42` and thus share a hash slot. This helps if a Lua script genuinely must **check a lock token and inspect generation/write cache** in one slot.

```redis
CLUSTER KEYSLOT lock:catalog:{tenant9:product42}
CLUSTER KEYSLOT cache:catalog:{tenant9:product42}
```

**Distinguish:**

- Same prefix never guarantees same slot; **hash tags** explicitly co-locate keys.
- Two slots may currently reside on one node, yet Redis Cluster multi-key operations usually require **same slot**, not just same IP.
- A Lua script on one slot **never atomically updates** keys in other slots, databases, or JVM Caffeine caches.
- Never lump all keys of a huge tenant into `{tenant9}` if that creates an unscalable hot slot.
- Cluster-aware clients must handle MOVED/ASK and command-safe retries; timeouts still create ambiguous outcomes.

A distributed lock on `product42` never protects `product43` or business transactions spanning both. When multi-aggregate invariants are required, fix boundaries and authoritative stores instead of cramming everything into one hash tag.

## 13. Spring Data Redis Code: Minimal Acquire and Release

The Java/Spring example below uses **`StringRedisTemplate`**, fresh tokens per attempt, and Lua compare-and-delete. It illustrates proper **Redis lease lifecycles** without providing fencing or DB transactions.

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class RedisLeaseClient {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> releaseScript;

    public record Lease(String key, String ownerToken) {}

    public RedisLeaseClient(StringRedisTemplate redis) {
        this.redis = redis;
        this.releaseScript = new DefaultRedisScript<>();
        releaseScript.setResultType(Long.class);
        releaseScript.setScriptText("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """);
    }

    // Empty: lock currently held by another owner.
    // Timeout/Redis unavailable: throw, NEVER pretend lock is free.
    public java.util.Optional<Lease> tryAcquire(
            String key, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("Invalid lock TTL");
        }
        String token = UUID.randomUUID().toString();
        Boolean won = redis.opsForValue().setIfAbsent(key, token, ttl);
        if (won == null) {
            // Never guess lock status when client lacked an answer.
            throw new IllegalStateException("Unknown lock acquisition result");
        }
        return won
            ? java.util.Optional.of(new Lease(key, token))
            : java.util.Optional.empty();
    }

    // false if token no longer matches, key expired, or owner changed.
    public boolean release(Lease lease) {
        Long removed = redis.execute(
            releaseScript,
            List.of(lease.key()),
            lease.ownerToken());
        return Long.valueOf(1L).equals(removed);
    }
}
```

Usage in a refresh service:

```java
public void refreshProduct(ProductKey productKey) {
    String lockKey = lockKeyFor(productKey);
    var lease = leaseClient.tryAcquire(lockKey, Duration.ofSeconds(5));
    if (lease.isEmpty()) {
        metrics.refreshContended();
        return; // caller handles stale/wait/retry per its own policy
    }

    try {
        ProductSnapshot candidate = catalogSource.load(productKey);
        // NEVER write unconditionally just because lease succeeded.
        versionedCacheWriter.putIfCurrentGeneration(
            productKey, candidate);
    } finally {
        try {
            leaseClient.release(lease.get());
        } catch (RuntimeException redisFailure) {
            metrics.lockReleaseFailed();
            // Never fallback to raw DEL: let TTL expire the lease.
        }
    }
}
```

Here `ProductKey`, `ProductSnapshot`, `catalogSource`, `versionedCacheWriter`, and `metrics` are application abstractions. `lockKeyFor` must construct canonicalized tenant/resource keys. The example demonstrates only **acquisition, contention, and release**, not a complete production system.

### Essential Missing Pieces for Deployment

- **Redis connect/read** timeouts and **origin I/O** timeouts; when Redis gives no reply, never assume acquisition failed.
- Operation deadlines, retry budgets, jitter, cancellation, and bounded queues/concurrency.
- Never block all requests waiting on locks forever; offer **business-approved fallbacks**.
- Never use random tokens as fencing tokens; if consistency demands, sinks must check ordered `sourceVersion`/fencing.
- Version/generation checks must be **atomic at the sink** or strongly enforced; separate client `GET` and `SET` calls fail.
- Cache entry lifecycles, negative caches, and business invalidations do not magically derive from lock TTLs.
- Test failovers and worker pauses outlasting TTL, as those separate true correctness.

## 14. How Should Lease TTLs Be Chosen?

Lock TTL differs from cached value TTL:

| TTL | Subject | Meaning |
| --- | --- | --- |
| **Lock TTL/lease** | Worker coordination key | After this duration, Redis may grant the lock to another worker |
| **Cache soft TTL** | Cached data | When background refresh should begin |
| **Cache hard TTL** | Cached data | When stale values can no longer be served |
| **Business deadline** | Business rule | When values expire even if cache TTL remains |

Suppose origin load p99 is 600 ms, yet timeouts hit 3 seconds alongside GC pauses. A 500 ms lock TTL expires prematurely mid-load; a 60-minute TTL stalls other workers forever on holder crash unless bypassed.

Sizing approach:

1. Measure the distribution of **actual hold times** from pre-acquire to side-effect completion/release.
2. Define **acceptable wait time** when a holder dies or disconnects.
3. Set TTL and heartbeats (if used) per performance and failure models with sensible margins.
4. If work lacks reliable runtime bounds, **never rely on TTL as a safety mechanism**; use sink guards.
5. Keep acquisition deadlines below request budgets, or offload refreshes asynchronously.
6. Avoid very long TTLs on high-cardinality keys that never clean up.

### Measuring Lease Remaining Time Client-Side

Redis tracks key TTL via server time; clients cannot assume they hold a full 5 seconds **upon receiving the reply**. Commands spend time over networks and queues. To bound remaining useful time conservatively, record start time with a monotonic duration clock like `System.nanoTime()`, subtract round-trip elapsed time, and keep safety margins. Yet even conservative estimates cannot stop stop-the-world pauses or already-sent external calls.

## 15. Handling Unknown Outcomes: Timeouts on Acquire/Release

### Timeout on Acquire

Client sends `SET NX PX` and loses connectivity before receiving a reply. Two possibilities exist:

- Redis never executed the command.
- Redis created the lock, and the `OK` reply dropped.

You cannot infer "nobody holds the lock" from a timeout. Handling options by criticality:

1. Perform no side effects requiring ownership when acquisition outcome is **unknown**.
2. Any follow-up status query to Redis is strictly **best-effort**, as keys can expire or swap owners right after.
3. Let leases expire naturally when ownership is uncertain; avoid tokenless release commands.
4. Bound retries with deadlines, jitter, and budgets so hot keys don't spark thousands of attempts.
5. Protect sinks with idempotency/versions/fencing whenever side effects might already be in flight.

### Timeout on Release

Release may have deleted the lock while the ACK dropped. Retrying the **same compare-and-delete with the same token** is relatively safe on the Redis holding the key: if another owner holds it, the script returns 0 without deleting their lock. Never fall back to unconditional `DEL` to "fix timeouts."

## 16. Preventing Cache Stampedes Without Locking Every Read

In caches, distributed locks **should not sit on every cache hit**. A sound read path:

```mermaid
flowchart TD
    A[GET key] --> B{Cache valid and fresh?}
    B -->|Yes| C[Return immediately, skip lock]
    B -->|No| D{Permitted stale available?}
    D -->|Yes| E[Return stale, try scheduling refresh]
    D -->|No| F[Cold miss / hard expired]
    E --> G[Per-key local single-flight]
    F --> G
    G --> H{Cluster-wide lock needed?}
    H -->|No| I[Load under origin bulkhead]
    H -->|Yes| J[Attempt bounded Redis lease]
    J -->|Acquired| I
    J -->|Contended| K[Brief jittered wait then re-read cache or fall back]
    I --> L[Load origin; check version/generation on put]
    L --> M[Finish/release if still owner]
```

### Layered Defense

1. **Caffeine L1** avoids Redis RTTs on hot entries.
2. **Local single-flight** coalesces same-key misses inside one JVM.
3. **Redis L2** serves as shared cache, optionally serving valid stale entries in the soft–hard TTL window.
4. **Optional distributed lease** curbs cross-instance duplicate loads on misses/refreshes.
5. **Bounded executors and origin semaphores** cap total origin I/O even if locks break.
6. **Version/generation guards** block late loaders from refilling stale values after invalidation.

A common mistake is making all contended requests sleep **an identical 50 ms** and retry; that just shifts the storm 50 ms later. Use jitter, deadlines, and bounded retries. After the holder finishes, waiting requests should re-check caches before attempting origin loads.

## 17. Preventing Stale Refills After Invalidation

Scenario:

```text
R: acquires lock and reads Catalog version 17
W: updates Catalog, COMMITS version 18
W: emits invalidation event; Redis cache key is deleted
R: finishes slow load and SETs cache version 17
```

A refresh lock never learns when the origin commits. Even while R still holds the lock, **writing v17 after invalidation** is stale.

Mitigations:

| Mechanism | Effect | Limitation |
| --- | --- | --- |
| **SourceVersion in value** | Compares candidate v17 vs. v18 | If key was deleted, cache lacks newer version to compare |
| **Version floor / tombstone** | Stores minimum version required post-invalidation | Marker needs sufficient durability/lifetime without regressing on failover |
| **Namespace generation** | Old-generation loaders cannot put into new-generation keys | Readers must trust generation pointers |
| **Cache-side CAS** | Check-and-write atomically | In Redis Cluster, involved keys must share a hash slot |
| **Read sufficiently fresh origin** | Avoids lagging replica reads | Can add latency and origin load |
| **Bypass cache** on critical steps | Never decides business logic on stale values | Forgoes caching on those specific paths |

**Never treat `GET cache == null` as permission to put any candidate.** After invalidation `DEL`, keys are also absent. Track *why the key is absent* or keep independent watermarks/generations.

## 18. When a Redis Lock Is Insufficient: Inventory Example

Suppose two Checkout instances grab Redis lock `lock:inventory:sku42` before updating the Inventory database. If the Redis lease expires mid-transaction, instance B can acquire the lock while A is still writing. Worse, a Redis failover can grant B the lock while A believes it still holds ownership.

**Non-negative stock invariants** can be enforced directly at the origin:

```sql
UPDATE inventory
SET available = available - :qty,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :qty;
```

Applications inspect updated row counts and handle transactions/idempotency appropriately. To enforce ordering across long multi-step workers, the origin can also check fencing/version within the same transaction.

**Redis locks are secondary optimizations/coordination**, never replacements for origin update conditions. Nor can `@Transactional` automatically wrap SQL commits and Redis `DEL` into one atomic transaction.

For invalidation, commit the origin first and then emit events; outbox/CDC reduces event loss on process crashes, though lag windows remain and consumers must be idempotent/version-aware.

## 19. Choosing Tools by Requirement

| Problem | Consider First | Why |
| --- | --- | --- |
| One JVM, many threads reading one key | Local Caffeine loader/single-flight | Zero extra RTT, no distributed coordination needed |
| Multiple instances refreshing hot keys, duplicates only waste cost | Best-effort Redis lease + backoff, single-flight, load caps | Cuts origin QPS; rare duplicates acceptable |
| Cache-aside tolerating stale in soft–hard TTL | SWR + refresh coordinator | Readers don't wait on full refreshes |
| Long task needing retries across restarts | Durable queue/claim + idempotency + lease | Provides recovery state and backlog visibility |
| Transactional invariant inside one database | Origin transaction/conditional update/optimistic locking | Enforces safety where data commits |
| Old worker blocked from writing after new worker | Reliable fencing token + atomic sink guard | TTL never kills old workers |
| Coordination demanding consensus semantics | Consensus coordination service | Async Redis replication does not supply consensus |
| Multiple resources across shards/origins | Aggregate transactions, reservations, or reconciled sagas | Single Redis scripts/locks never span shards |

Since every mechanism adds build and operational overhead, **start from actual safety requirements**. Never deploy Redlock or complex token sequencers just to refresh a product description when the origin easily absorbs occasional duplicate queries.

## 20. Testing Faults and Contention Before Production

Testing two threads in one JVM with zero pauses and zero failovers **never proves** a distributed lock works. Run fault injection on explicit timelines:

| Scenario | How to Inject Fault | What Must Be Proven |
| --- | --- | --- |
| **Contended acquire** | 100 clients try same key | Under healthy primary, at most one token gets OK per active lease |
| **Atomic TTL attachment** | Kill process right after acquire | Key expires automatically; never wedged from missing PEXPIRE |
| **Late release** | A outlasts TTL, B acquires, A releases | A's script **never** deletes B's lock |
| **Late renew** | A outlasts TTL, B acquires, A renews | A's script returns 0; never extends B's lease |
| **GC pause exceeding TTL** | Pause A after reading origin | A fails to regress resource thanks to sink guard |
| **Partition** | A loses Redis while keeping DB access | A never corrupts state unaware its lease dropped |
| **Redis primary failover** | A gets unreplicated lock, promote replica | Never treat lock as absolute mutual exclusion; sink remains safe |
| **Acquire timeout** | Redis may have run yet ACK drops | No side effects run under ambiguous ownership |
| **Release timeout** | Script deleted lock yet ACK drops | Token-safe retry never deletes another owner's lock |
| **Stale refill** | R loads v17; writer commits v18 + evicts; R puts v17 | Version floor/generation blocks regression |
| **Redis Cluster CROSSSLOT** | Script uses lock key and cache key with different tags | Test catches error; never split script into separate commands |
| **Resharding / MOVED / ASK** | Move slot mid-acquisition | Client handles redirects/retries without blind side-effect retries |
| **Full queue** | Thousands of keys refresh together | Bounded executor prevents requests hanging infinitely |
| **Cold miss on holder crash** | A acquires lock and dies without filling cache | After TTL, other requests load within budgets |
| **Cache hard expiry** | Stale past hard TTL, origin down | Never serves expired data against contract |
| **Permission revoke / tenant switch** | Wrong-scope key data | Lock/cache keys never leak cross-tenant data |
| **Fence counter rollback** | Replica lacks latest increment then promotes | Never trust regressed Redis sequencer; sink recovers/fails closed |

### Fencing Timeline Test

```text
Given:
  A granted fence=101
  B later granted fence=102
  sink.lastFence=100
When:
  B writes first, sink accepts 102 and sets lastFence=102
  A resumes after GC pause and attempts write with 101
Then:
  sink rejects A because 101 is not > 102
  B's newer payload is untouched
  lock TTL/ownership is not substituted for sink checks
```

For cache `sourceVersion`, add tests pausing candidate v17 until v18 commits and invalidates before v17 tries to put. Never test only lock acquisition/release: **the ultimate test is verifying final sink data obeys the contract**.

## 21. Metrics and Alerts

| Metric | Meaning |
| --- | --- |
| `lock_acquire_attempt_total` | Requests entering lock paths; are too many reads locking? |
| `lock_acquire_success_total` / `contention_total` | Contention levels across workers/instances |
| `lock_acquire_latency_p95/p99` | Time selecting an owner, including retries/backoff |
| `lock_lease_age_at_release_ms` | How long holders retain leases; approaching TTL? |
| `lock_release_mismatch_total` | Releases failing token match |
| `lock_renew_success/failure_total` | Are heartbeats losing locks or hitting Redis errors? |
| `lock_redis_timeout_total` | Ambiguous acquire/renew/release attempts |
| `refresh_inflight` / `refresh_queue_depth` | Active and queued refresh work |
| `refresh_coalesced_requests` | How many duplicate loads single-flight saved |
| `source_qps` / `source_latency_p99` | Does locking protect the origin or shift load to retries? |
| `stale_write_rejected_total` | How often sink guards blocked late workers |
| `version_floor_missing_total` | Cache missing markers required for consistency |
| `cache_age_at_serve_ms` / `version_mismatch_rate` | Serving over-aged entries or wrong versions? |
| `redis_failover_total` / `redis_replication_lag` | Lock/fencing exposure during topology shifts |
| `cache_eviction_total` / `memory_by_shard` | How TTLs and memory pressure drop caches/markers |
| `api_latency_p95/p99` / `error_rate` | Does coordination slow or fail APIs? |

**Never place raw cache keys, owner tokens, unbounded userIds, or productIds in metric labels**; use bounded-cardinality resource classes, cache names, instances, reasons, outcomes, and shards. Exposed owner tokens in logs let anyone with Redis access hijack lease releases.

### Valuable Alerts

- Spikes in lock timeouts or pre-completion lease expirations.
- Repeated duplicate refreshes on one key within a short span.
- Multiple owners reporting execution on the same resource due to failover.
- Stale-write rejections climbing alongside replica lag/invalidation delays.
- Redis failovers or network partitions coinciding with origin QPS spikes.
- Missing version floors causing mass refresh rejections.
- Overly long lock TTLs stretching holder-crash recovery windows.

## 22. Hands-On Exercise: Refresh Locking on Redis Cluster

A Product API runs **6 Spring instances**. Each has Caffeine L1, shared Redis Cluster L2, and Catalog PostgreSQL as authoritative source. A hot product sees 4,000 requests/second; when both tiers miss, loading Catalog takes ~400 ms p95. Soft TTL is 60s, hard TTL is 300s. The team wants a 5-second Redis lock to limit concurrent refreshing instances.

**Hypothetical timeline:**

1. 10:00:00, A acquires `lock:catalog:{t9:42}` with token `owner-A`; reads source version 17.
2. 10:00:01, A pauses for 8 seconds.
3. 10:00:05, A's lease expires.
4. 10:00:06, B acquires same key with token `owner-B`; loads and puts v18.
5. 10:00:09, A wakes up, attempts release and puts v17.
6. In another run, Redis primary P fails over to replica R before lock A replicated.

**Tasks:**

1. Explain why cache hits must not acquire Redis locks; when should locks be attempted?
2. Write the `SET ... NX PX` command creating a 5-second lease with proper tenant/product scoping.
3. If A calls `DEL lock` after B acquired, what happens? Write the safe compare-and-delete script.
4. Why is random token `owner-A` not a fencing token? Describe how sinks use fences 101/102.
5. When A pauses 8 seconds and B already put v18, what must block A from putting v17?
6. Give an example of optimistic SQL update or CAS checking `sourceVersion`/generation; why aren't Java `GET` then `SET` sufficient?
7. For Redis Cluster, propose hash tags keeping lock and cache guard keys in the same slot if a script touches both.
8. Why can a lock succeeding on P followed by failover to unreplicated R produce two owners? Does `WAIT` solve this absolutely?
9. Compare local single-flight, Redis leases, Redlock, and consensus-backed fence issuers by cost vs. problem solved.
10. If A sends `SET NX PX` and times out, can you safely assume A lacks the lock and skip/run work blindly?
11. Design a 4,000 req/s load test covering cold cache, Redis failover, holder crash, GC pauses, hard TTL, and stale refills.
12. Propose at least 8 metrics and a rollback plan if distributed locking spikes p99 or causes retry storms.

**Hint:** Redis leases cut duplicate refreshes under steady conditions, yet neither halt A post-TTL nor survive all failovers. For pure performance caching, single-flight + bounded loads may suffice. For correctness, sinks must atomically enforce `sourceVersion`/fencing or origin transactions per contract.

## 23. Pre-Deployment Checklist

- [ ] Clarified whether locking serves **performance optimization** or **business invariant protection**.
- [ ] Defined explicit safety/liveness contracts and Redis/client/origin failure models.
- [ ] Acquisition uses single-command `SET NX PX` with TTL and fresh owner token, never split `SETNX` + `PEXPIRE`.
- [ ] Owner tokens resist collisions; never confuse random tokens with ordered fencing tokens.
- [ ] Release uses atomic compare-and-delete, never unconditional `DEL`.
- [ ] Lease renewal (if used) checks owner tokens, caps retries, and handles lost ownership.
- [ ] Workers paused past TTL are blocked from corrupting writes via sink-side version/fencing.
- [ ] If using fencing, tokens never regress/repeat under the failure model, and sinks check atomically.
- [ ] Modeled Redis replication/failover; never treated `WAIT` as absolute consensus/durability.
- [ ] Documented timing assumptions, quorums, failure modes, and limits if using Redlock; never claimed unconditional safety.
- [ ] Redis Cluster keys use proper hash tags for same-slot Lua multi-key ops without collapsing large tenants into one slot.
- [ ] Timeouts on acquire/release define unknown-outcome policies; never blindly retry non-idempotent commands.
- [ ] Locks stay off cache hits; local single-flight handles intra-JVM duplicates first.
- [ ] Bounded executors/queues, origin semaphores, acquisition deadlines, jitter, and retry budgets configured.
- [ ] Cache soft/hard TTLs, business deadlines, and access controls cannot be bypassed via leases.
- [ ] Post-commit invalidation carries version/generation guards; stale refills tested.
- [ ] Sensitive business actions use authoritative sources and transactions/conditional updates.
- [ ] Tested GC pauses, lease expiry, Redis failover, replica lag, cross-slot errors, holder crashes, stale writes, and cold misses.
- [ ] Tracked metrics for contention, release mismatches, renew failures, origin QPS, version rejections, p99, memory, and failovers.
- [ ] Maintained a toggle/plan to disable distributed locks and revert to bounded fallbacks if coordinators fail.

## Conclusion

**A Redis distributed lock is a time-bounded lease helping coordinate workers, never a promise that old workers halt or that two holders can never overlap after failures.** Use `SET NX PX` with random tokens, compare-and-delete, and token-checked renewals to prevent basic lock bugs. Yet GC pauses, network partitions, asynchronous failovers, and ambiguous timeouts can still let an old holder proceed. Whenever protecting data correctness, let the **authoritative origin or sink** enforce atomic version/fencing/CAS checks; for cache refreshes merely curbing load, combining single-flight, backpressure, TTL/invalidation, and bounded retries is often more practical than demanding an absolute distributed lock. Declare a design ready only after fault-testing failure modes and measuring latency, origin load, freshness, and output correctness.
