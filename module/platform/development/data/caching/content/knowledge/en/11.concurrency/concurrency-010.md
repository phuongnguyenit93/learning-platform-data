# Why Expired Locks Do Not Automatically Stop a Stale Writer

## Learning objectives

After this lesson, you will be able to:

- Explain why **time-bounded locks (leases)** prevent holding locks indefinitely yet do not automatically stop a running worker when its lock expires.
- Construct an execution schedule where worker A holding an expired lock still overwrites worker B's newer result, even though every lock grant followed the rules.
- Distinguish **lock ownership**, **acquisition identifier**, **fencing token**, **source data version**, and **idempotency key**.
- Apply the principle of **checking at the side-effect destination** via optimistic concurrency control, version/CAS, or fencing tokens enforced by the authoritative store.
- Know how to use Redis `SET NX PX` and conditional unlocking, while understanding the limits of lease renewal, watchdogs, Redis locks, and multi-instance caches.
- Analyze cache stampedes, stale refills, post-commit updates/invalidations, failovers, retries, and metric tracking for both efficiency and correctness.

## 1. Scenario: two workers can both write even with only one valid lock

In the **DATA_CACHING** module, caches reduce latency and source load, yet data must remain **correct, sufficiently fresh, and within capacity budgets**. When many requests miss the cache together, a common way to curb cache stampedes is requiring workers to win a **per-cache-key lock** before reloading data.

Suppose the source of truth holds price **100,000 VND**, `version=7` for product 42. Two workers, A and B, want to refresh a projection derived from that price:

| Time | Worker A | Worker B | State |
| --- | --- | --- | --- |
| T0 | Acquires lock `price:42` with 4s TTL | — | A has permission to work while lease is valid |
| T1 | Reads source: 100,000 VND, v7 | — | A prepares computation |
| T2 | Paused for 7 seconds due to GC, scheduler, or network | — | A is **not running**, cannot renew |
| T4 | — | — | A's lock **expires via TTL** and vanishes from lock store |
| T5 | — | Acquires new lock for `price:42` | B is new holder |
| T6 | — | Reads fresh data, writes v8 and commits | Source or projection now holds new state |
| T9 | **Resumes after pause and writes based on v7** | — | Without destination checks, A can overwrite B's result |

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock store
    participant B as Worker B
    participant D as Data resource
    A->>L: Acquire lease A (TTL 4s)
    L-->>A: Succeeded
    A->>D: Read v7
    Note over A: Pauses 7 seconds
    Note over L: Lease A expires
    B->>L: Acquire lease B
    L-->>B: Succeeded
    B->>D: Write v8
    D-->>B: Commit succeeded
    Note over A: A resumes
    A->>D: Write based on v7
    Note over D: No version check? Can write backward!
```

This is a **stale writer** bug: an actor that once held permission yet **is no longer a valid owner** still triggers side effects after a delay.

Key point: **Redis does not need to grant duplicate locks simultaneously** for this bug to happen. A received the lock at T0, and B received it after A's lock expired at T4. Lock granting was completely valid; the bug is that **the write destination still accepted A afterward**.

## 2. A lease is not a job-cancellation mechanism

A leased lock typically provides:

1. **Exclusion:** inside the lock store, no new holder exists while the lock remains present and the protocol functions properly.
2. **Time bound:** the lock releases automatically if the holder dies or fails to renew, reducing deadlock risk from vanished holders.
3. **Ownership info:** a random token identifies which holder may release its own lock.

It **does not** automatically provide:

- A mechanism to halt a paused Java thread that resumes later.
- Cancellation of SQL queries or HTTP requests already dispatched before lease expiry.
- Authority forcing a database to reject a write merely because a Redis key expired.
- Guarantees that messages already in queues or in flight over the network will not arrive after the worker loses its lease.
- Atomic transactions spanning the lock store and databases/caches/external partners.

### Physical lock analogy

A lease resembles a time-limited work permit. Expiration allows issuing a new permit to B, but does not physically stop A from submitting old paperwork to the processing desk. **The processing desk must verify authority or version at the moment it accepts the side effect.**

In practice, that destination can be a database updating inventory, Redis receiving `SET`, object storage receiving an upload, a file-writing service, or a notification system. No standalone lock automatically informs every destination that A has gone stale.

## 3. Why pauses and latency cannot be predicted in advance

Many teams pick a lock TTL by measuring "jobs usually finish in 500 ms" and setting TTL to 3 seconds. In reality, jobs can stall abnormally due to:

- JVM **stop-the-world garbage collection** or CPU starvation.
- OS scheduler suspending a process/container, or hypervisor VM pauses.
- Network partitions: a worker cannot reach the lock store to renew, yet can still reach the database.
- Slow responses from databases, upstream APIs, DNS, disk I/O, or object storage.
- A write request already sent by the worker sitting in a network/queue buffer before reaching the resource.
- Failovers disconnecting the lock service, changing leaders, or slowing responses.
- Client/worker retries re-executing after timeouts with stale information.

In distributed systems, there is no general guarantee that a task finishes before a finite TTL when arbitrary pauses or slowdowns can occur. Long TTLs **lower the probability** of mid-task expiration yet slow lock recovery when a worker crashes. Short TTLs recover locks faster yet raise the risk of old holders still running.

This is an **availability and recovery** trade-off, not a correctness proof for data writes.

## 4. What does Redis `SET NX PX` solve?

A common Redis locking pattern is:

```redis
SET lock:product:42 "owner-A-random-id" NX PX 4000
```

Where:

- `NX`: set only if the key does not exist.
- `PX 4000`: lock expires in 4,000 milliseconds.
- A unique random value per acquisition: identifies the **holder** for safe unlocking.

If successful, the worker can begin working under the 4-second lease. If the key exists, other workers must not overwrite it with a plain `SET`.

### Safe unlocking: check value before deleting

Never execute an unconditional `DEL lock:product:42` when A finishes. If A's lease expired and B just won a new lock, A calling `DEL` **mistakenly deletes B's lock**, potentially letting C acquire too. You need an **atomic** owner-token comparison and delete in Redis:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token of current acquisition
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This ensures **releasing does not delete another holder's lock**. It **does nothing to make the database reject A's UPDATE** if A already lost its lease and keeps writing.

### Two distinct tokens

| Token | Purpose | Enough to stop stale writers? |
| --- | --- | --- |
| **Random owner token** | Know who may release/renew the current lock | **No**; typically unordered |
| **Monotonically increasing fencing token** | Destination recognizes older tasks and rejects side effects | Can block older side effects in grant order if **the write site actually checks it** |

Never treat a UUID or `owner-A-random-id` string as an ordered fencing token. It only proves holder identity in the lock store.

## 5. "Patches" that reduce probability without guaranteeing correctness

### 5.1. Checking if the lock still exists right before writing

```text
if redis.GET(lockKey) == myOwnerToken:
    database.UPDATE(...)
```

This is a **TOCTOU race** (*time of check to time of use*):

1. A checks while the lock is still valid.
2. A pauses right after `GET`.
3. Lease expires; B acquires lock and writes new state.
4. A resumes and sends `UPDATE` to the database.

The gap between **check** and **use** is not atomic with the database. Checking closer to the write shrinks the window, **never eliminates** it.

### 5.2. Renewing leases via a watchdog

Workers can periodically extend TTL while the owner token still matches. Renewal must be **atomic and conditional** so it never extends a new holder's lock:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
-- ARGV[2] = new TTL in ms
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
```

A watchdog **reduces expiration probability** during normal long tasks. Yet if the watchdog itself pauses, hits a network drop, or freezes longer than the TTL, the lock still expires and the old worker can resume afterward.

### 5.3. Very long TTLs or no expiration

Long TTLs do not eliminate abnormal pauses and make recovery painful after crashes. Locks with no expiry risk staying stuck forever on disconnects. Neither replaces enforcement at the write destination.

### 5.4. "Every worker uses a Java mutex"

`synchronized`, `ReentrantLock`, or single-flight inside one JVM coordinates threads **within that process**. With multiple instances, A's local mutex knows nothing about B's local mutex. Redis locks broaden coordination yet still cannot block writers past lease expiry.

## 6. Fencing tokens: telling the write destination holder order

A **fencing token** is a monotonically increasing sequence number issued each time ownership is granted for a resource. Suppose:

```text
A acquires lease -> fence = 101
A pauses, lease expires
B acquires lease -> fence = 102
B writes with fence=102
A recovers, sends write with fence=101
```

The protected resource persists `lastAcceptedFence` and **accepts only tokens greater than the accepted watermark**:

```text
acceptWrite(incomingFence, payload):
    atomically:
        if incomingFence <= lastAcceptedFence:
            REJECT_STALE
        else:
            persist(payload, lastAcceptedFence = incomingFence)
```

```mermaid
sequenceDiagram
    participant A as A, fence 101
    participant L as Lease coordinator
    participant B as B, fence 102
    participant DB as Database with fence guard
    A->>L: Acquire 101
    L-->>A: OK
    Note over A: Pauses past TTL
    B->>L: Acquire 102
    L-->>B: OK
    B->>DB: Write(new value, fence=102)
    DB-->>B: Accept, lastFence=102
    A->>DB: Write(old value, fence=101)
    DB-->>A: Reject, 101 <= 102
```

**Decisive point:** the destination source—not the lock store—must check the token **in the same atomic operation as the data mutation**. Storing `lastAcceptedFence` only in Redis while writing to the database in a separate SQL query leaves a race between check and UPDATE.

### SQL example with a fence guard

Suppose `job_result` has primary key `job_id` and column `last_fence` durably stored in the same row:

```sql
UPDATE job_result
SET payload = :newPayload,
    last_fence = :fence
WHERE job_id = :jobId
  AND last_fence < :fence;
```

When the database executes `UPDATE` on the row with appropriate transaction/locking semantics, checking and writing occur as a **single conditional decision at the source**. With B accepting 102 first, A's later write with 101 affects **0 rows**; the worker must treat this as **stale/rejected**, never retrying the stale command until it succeeds.

**Implementation notes:**

- Define the initial value of `last_fence`, manage non-existent rows, and protect against delete–recreate bugs.
- If the write spans **multiple tables or multiple services**, a guard on one row does not cover everything; design transactions/protocols covering all side effects.
- Never allow `last_fence` to be lost/reset on restore, nor issue tokens lower than what the resource already accepted.
- Inspect affected rows from `UPDATE`: `0 rows` could mean a stale fence or a missing record; error handling must distinguish the business cases.

### Fencing tokens also have limits

`lastAcceptedFence` guarantees that **once the resource accepts fence 102, writes from fence 101 will be rejected**. It **does not prevent A from writing during the window where B received fence 102 yet B has not written anything**: the resource may still see `lastAcceptedFence=100` and accept A with 101 before B. If your contract demands *the instant a new lease is issued, all side effects from old leases are forbidden*, you must integrate **current holder/token state** into the same atomic boundary as source operations or use stronger coordination.

Hence fencing enforces **side-effect ordering at the resource** by token; it is not a global kill switch halting all old tasks system-wide.

## 7. Issuing fencing tokens must preserve real order and durability

Tokens having values 101, 102 is not enough; the system must guarantee **token order matches grant order**, and the source never regresses to old tokens after crashes.

### Bug when issuing tokens with two separate commands

A dangerous design:

```text
1. SET lockKey owner NX PX 4000
2. INCR fenceCounter
```

If A runs command 1 and pauses **before command 2**, A's lease can expire; B acquires and runs `INCR` getting 101. A wakes up and runs `INCR` getting 102. Now **the older holder A holds a larger token than B**, breaking fencing order.

If using Redis as a coordinator, you need an **operation that grants the lease and increments the token atomically in the same order**, such as an appropriate server-side script or a coordinator with explicit sequenced grant APIs. Never slap `INCR` after `SET NX PX` and assume correctness.

### Illustrative Lua pattern for a Redis coordinator

```lua
-- KEYS[1] = lock:{job42}:lease
-- KEYS[2] = lock:{job42}:fence
-- ARGV[1] = TTL ms
-- ARGV[2] = random owner ID
-- Both keys must share a hash slot if using Redis Cluster.
if redis.call("EXISTS", KEYS[1]) ~= 0 then
    return {0, 0}
end
local fence = redis.call("INCR", KEYS[2])
redis.call("PSETEX", KEYS[1], ARGV[1],
           ARGV[2] .. ":" .. tostring(fence))
return {1, fence}
```

Here the script makes **token issuance and lease creation atomic in Redis**. In production you also need:

- Validation of types, positive TTL, token bounds, command errors, and key naming.
- Convention that the **owner token for release/renew** is the exact `ownerId:fence` value stored in the key.
- Persistence/replication/failover policy for the fencing counter. Losing the counter or failing over to older state can **reissue tokens**, breaking monotonicity.
- Ensuring safety-critical lock/counter keys are never accidentally evicted under `maxmemory`; consider persisting coordinator metadata in a store with suitable durability.
- Redis Cluster requires keys accessed in one script to share a **hash slot**; distribute resources carefully to avoid hotspots.

If you cannot prove strict token monotonicity across failovers and recovery, use an **authoritative durable sequence source** such as a database sequence/transaction protocol designed for it, or a coordinator service meeting those requirements. The right choice depends on your failure model; no single Redis command solves every distributed failure.

## 8. Optimistic concurrency control: check source version instead of trusting leases

If your goal is preventing **updates based on stale data**, optimistic locking at the database is usually more direct and verifiable than relying on lock TTLs.

Suppose A reads `version=7` to compute a new price, while B updates first to `version=8`. A is permitted to write only if the source is still v7:

```sql
UPDATE product_price
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND version = :expectedVersion;
```

In this example:

1. A reads v7, recording `expectedVersion=7`.
2. B commits v8.
3. A resumes and runs `UPDATE` requiring `version=7`.
4. The database returns **0 rows**; A knows its computation relied on a stale snapshot.
5. If retrying, A must **re-read v8 and recompute** (or resolve conflict per business logic), never blindly repeating the result computed from v7.

**Version/CAS** answers "am I writing based on still-valid source state?" **Fencing** answers "is an actor with an older token trying to write after a newer token was accepted?" The two relate yet **are not identical**:

| Mechanism | What it checks | Best suited when |
| --- | --- | --- |
| Source version + CAS | Is the read snapshot still the current version? | Updating records based on prior values; preventing lost updates |
| Fencing token | Did a side effect arrive from a holder older than the accepted watermark? | Workers/leases can pause and destination needs grant-order protection |
| Serializable transaction / row lock | Coordinates conflicts at DB transaction boundaries | Work and data live in the same database needing transactional guarantees |
| Idempotency key | Was this command already applied earlier? | Clients/workers may retry after timeouts and duplicate side effects |

When an operation runs entirely inside a database and can use transactions/constraints/CAS directly, usually start with **authoritative source mechanisms** before introducing distributed locks and coordination overhead.

## 9. Combining leases with CAS in Spring/Java

The Java snippet below illustrates a source-based computation workflow where a Redis lease only **reduces contention and duplicate work**. Database versioning still decides commit success.

```java
public record PriceSnapshot(
    String tenantId,
    long productId,
    BigDecimal price,
    long version
) {}

public interface PriceRepository {
    PriceSnapshot read(String tenantId, long productId);
    int updateIfVersion(
        String tenantId,
        long productId,
        long expectedVersion,
        BigDecimal nextPrice
    );
}

@Service
public class PriceUpdateService {
    private final PriceRepository repository;

    public PriceUpdateService(PriceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void updateBasedOnSnapshot(
            PriceSnapshot snapshot,
            BigDecimal nextPrice) {
        int changed = repository.updateIfVersion(
            snapshot.tenantId(),
            snapshot.productId(),
            snapshot.version(),
            nextPrice
        );
        if (changed != 1) {
            throw new OptimisticLockingFailureException(
                "Price changed; discard stale computation"
            );
        }
        // If needed, write outbox in the same DB transaction.
        // Cache invalidation runs post-commit per contract.
    }
}
```

An orchestrator can acquire a lease to keep multiple workers from computing together, read the snapshot, compute, and invoke the transactional method:

```text
withRedisLease(productId):
    snapshot = source.read(productId)
    computed = calculate(snapshot)
    transactionService.updateBasedOnSnapshot(snapshot, computed)
    # If CAS fails: discard old computation, re-read source.
finally:
    releaseLeaseOnlyIfStillOwner()
```

**Understand the boundaries of this example:**

- Repository classes, `calculate`, Redis lock acquire/renew/release, and authorization are assumed to be defined by the app. The Java illustrates **part of the logic**, not a standalone runnable app.
- `@Transactional` must go through a Spring proxy; the transaction manager covers only transactional resources, **never the Redis lease**.
- `updateIfVersion` must execute the conditional `UPDATE` **in the database**, not check the version in Java and run an unconditional `UPDATE`.
- If there are **multiple UPDATEs** or other side effects in one workflow, transactions and conflict handling must span the entire unit of work.
- Post-commit, the cache must be **invalidated or updated under controls**. A cache error does not roll the database back to the old version.

## 10. Stale writers in the cache: deleting a key can still be overwritten

Expired locks harm not only source UPDATEs. Cache-aside also suffers a prominent race:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant L as Lock lease
    participant B as Writer B
    participant D as Database
    participant C as Redis cache
    A->>L: Lease to refill key 42
    A->>D: SELECT product 42
    D-->>A: version=7
    Note over A: Pauses, lease expires
    B->>D: UPDATE + COMMIT version=8
    B->>C: DEL cache key
    Note over C: Key deleted
    A->>C: SET key = version 7
    Note over C: Stale value gets repopulated
```

Here:

- B committed the new data and evicted in the proper order.
- A still holds the old data in memory from reading before commit.
- Even though A **lost its lock**, Redis `SET` knows nothing about it and accepts v7.

A leased refill lock, including single-flight, **only reduces duplicate loads**; it does not ensure the cache always holds the newest committed version. This is why **stampede prevention** must be separated from **cache–source data consistency**.

### Safeguards on the refill path

1. **Attach `sourceVersion` to cached values** and use conditional writes to reject versions older than a trusted watermark.
2. **Maintain a minimum-version marker / tombstone** on invalidation; comparing only against an existing value is not enough when the key may be empty.
3. **Namespace generations**: readers look up the active generation key; workers loading under g41 cannot write into g42.
4. **Read from a sufficiently fresh source** per requirements; a lagging read replica can populate v7 into the new key even without any worker pause.
5. **Sensible TTLs and refill limits**: bound damage if a stale entry slips in, without claiming instant consistency.

For example, a Redis script accepting payloads with `incomingVersion >= cachedVersion` **is still insufficient** if the key was evicted and no `cachedVersion` remains to compare against. When the cache is empty, you need another durable/reliable version watermark or generation protocol.

## 11. Source version and fencing token must not be swapped arbitrarily

A common mistake is taking worker B's `fence=102` and storing it as `product.version=102`, while the database counts commits as 7, 8, 9. The two numbers live in **two different ordering domains**:

- **Source version:** expresses committed aggregate changes in the authoritative source.
- **Fencing token:** expresses ownership-grant sequence (or a well-defined holder order).
- **Event ID:** identifies events across publishing/retries; usually carries no ordering semantics.
- **Namespace generation:** marks the cache generation readers should select, not necessarily a single record's version.

A worker can win a lease and **not write**, advancing the fence while `sourceVersion` stays unchanged. Conversely, a transaction can make multiple updates without needing a lease. Keep both when they serve distinct purposes.

### Careful combined usage

If the source DB receives commands carrying `expectedSourceVersion` and `fence`, you can require:

```text
Accept only if:
    row.version == expectedSourceVersion
    AND fence > row.lastAcceptedFence
And then atomically:
    update data
    increase row.version
    set row.lastAcceptedFence = fence
```

This guards both **snapshot validity** and **accepted write-authority ordering** within the row's scope. Across multiple resources or external side effects, each destination needs equivalent enforcement; you cannot perform a check in Redis and assume every destination automatically obeys.

## 12. Redis failover, clocks, and network partitions

Redis leased locks can only be evaluated within a **specific failure model**. Points to examine:

### 12.1. Lock store failover

If a Redis primary acknowledges lock A before replicating that state to a replica and fails over, the new leader may not see A's lock and grant it to B. This creates **two workers both believing they hold authority**, outside normal expiration. Replication and persistence lower risk, yet never imply linearizability or cross-system transactions.

When correctness is mandatory, pick a coordination mechanism with matching guarantees and **enforce write checks at the resource**. Even a consistent coordinator cannot automatically cancel side effects A already dispatched before losing its lease.

### 12.2. Clock skew and expiration

The Redis server manages expiration using Redis's timekeeping. Workers should not decide "I surely still hold the lease" from local clocks and start timestamps alone, especially under clock drift, pauses, or network delays. If strict business deadlines are required, define an authoritative time source and verify at side-effect time.

### 12.3. Asymmetric network partitions

A may be **unable to reach Redis** to renew, yet still reach the database. The lease expires in the lock store and B wins the lock. A still writes to the DB because the DB remains reachable. This clearly illustrates that **losing connectivity to the coordinator does not remove the ability to cause side effects**.

A safe design defines how workers react when renewal fails: stop starting new work, best-effort cancel, conditional release if still owner, and **the source must still reject stale writes**.

## 13. Should you issue cancellation when a lease is lost?

**Yes, while understanding its limits.**

Upon noticing lease loss or renewal failure, a worker should:

1. Mark `leaseLost` and **stop initiating new side effects**.
2. Cancel cancellable work: futures, cooperative thread cancellation, HTTP requests, batch loaders.
3. Never automatically retry results computed from the old snapshot; retrying requires winning a fresh grant and re-reading the source.
4. Never release unconditionally; release only if the owner token still matches.
5. Emit metrics and traces on why the lease was lost.

However, **cancellation is cooperative**: threads can be paused, network calls may already have left the process, or external services may not support cancellation. A cancel signal can also arrive after an old write already landed. Therefore use cancellation to curb waste and reduce error rates, **never as a replacement for CAS/fencing at the write destination**.

## 14. Which workloads need stronger protection than cache locks?

| Workload | Goal | Suggested design |
| --- | --- | --- |
| Cache miss loading product summary | Reduce N concurrent source loads | Caffeine single-flight/cache loader, Redis lease if needed, TTL; guard `sourceVersion`/generation when freshness matters |
| Batch recommendation recomputation | Avoid running same job twice and block stale overwrites | Lease curbs duplicates; output sink enforces fence/version and job run ID |
| Price updates from source | Never overwrite committed changes | Database transaction + optimistic version/CAS; post-commit cache invalidation |
| Inventory reservation | Never oversell under contention | Authoritative database conditional update/transaction; cache is read-only reference |
| Sending emails/notifications | Avoid duplicates, limit stale worker side effects | Durable job idempotency, state machine/outbox, sink-side dedup if supported |
| Payments/transfers | Zero tolerance for stale or duplicate execution | Ledger/transactions/idempotency at financial source; never rely on Redis lease as sole proof |
| Revoking access permissions | Never let stale cache decide access | Check permissions where guarantees fit, event/invalidation with bounded lag |

If an external sink **does not support** versions/CAS/fencing (e.g., an email API that already accepted a request), shift protection into an **authoritative business state machine** or sink idempotency. Never claim "exactly once" solely because a worker acquired a distributed lock.

## 15. Retrying after timeouts: distinguish redoing work from reapplying side effects

A task can time out right after sending an UPDATE:

```text
Worker A sends UPDATE with sourceVersion=7
Database may have committed v8
Network drops the response
A observes a timeout
```

If A resends the **same non-idempotent command** or recomputes on the old snapshot without knowing whether the first attempt committed, it risks duplicating side effects. You need:

- **Idempotency keys** at the command layer whenever retries could trigger a new business action.
- **Version/CAS or fencing** at the sink to reject stale tasks.
- **Write-outcome lookup** by operation ID/version when commit status is uncertain.
- **Backoff and retry budgets** to avoid piling load on struggling lock stores, Redis, or databases.
- **Never use retries to bypass conflicts**: if CAS returns 0 rows because the version changed, re-read and decide per business logic instead of dropping `WHERE version = ...`.

Retrying **post-commit cache invalidation** is a separate case: repeating `DEL` leaves the key absent, yet an old `DEL` arriving after a fresh key was loaded can cause unnecessary misses. When refreshing with values, version checks matter even more.

## 16. Performance impact: locks, waiting, and cache stampedes

Locks are not free. When a key receives 2,000 simultaneous misses:

- If all hit the source together, the database receives 2,000 queries and overloads.
- If one worker holds a lease and 1,999 requests **wait with bounds**, source load drops dramatically.
- If the lease expires mid-load, a second worker acquires the lock; temporarily **two loaders run concurrently**, especially if A paused long.
- If all requests busy-poll the lock with tight `GET/SET` loops, Redis itself can become a bottleneck.

Coordinated defense:

| Mechanism | What it helps | What it does not help alone |
| --- | --- | --- |
| **Local single-flight** | Threads in one JVM share a load | Does not coordinate multiple instances |
| **Per-key Redis lease** | Cuts duplication across instances | Does not block stale writers after TTL |
| **Fencing/CAS at source** | Rejects stale side effects | Does not reduce source reads if multiple workers still compute |
| **Backoff + jitter** | Reduces contention and retry storms | Does not create source version ordering |
| **TTL + admission/eviction** | Controls entry lifecycle and capacity | Does not replace invalidation / source correctness |
| **Load concurrency limits** | Protects source from miss storms | Can slow down or time out excess requests |

Measure **cache hit ratio**, **source QPS**, **p95/p99 latency**, **lock contention**, **wait time**, and **stale writes rejected** together. A design achieving high hit ratios while letting old prices overwrite after lease expiry fails the requirements.

## 17. Metrics that expose stale writers

| Metric | Question to answer |
| --- | --- |
| `lease_acquired_total` / `lease_contended_total` | Are too many workers fighting over one key? |
| `lease_expired_while_working_total` | How many jobs outlive TTL or lose leases mid-work? |
| `lease_renew_success/failure_total` | Is the watchdog functioning reliably? |
| `work_duration_p95/p99`, `lease_ttl_ms` | Is TTL dangerously close to actual tail latency? |
| `stale_fence_rejections_total` | Is the sink catching writes from old tokens? |
| `optimistic_lock_conflicts_total` | How many updates used stale `sourceVersion`s? |
| `cache_refill_version_regression_total` | Are readers trying to populate versions older than valid ones? |
| `lock_release_mismatch_total` | Are workers trying to release after losing ownership? |
| `lock_store_failover_total`, `token_regression_alarm` | Does the coordinator risk token-ordering loss? |
| `source_load_inflight` / `source_qps` | Is the lock actually cutting source load? |
| `cache_hit_ratio` / `miss_ratio` / `eviction_rate` | What do churn and capacity look like under contention? |
| `api_latency_p95/p99` / `retry_queue_age` | How much latency do lease waits and retries add? |
| `source_cache_version_mismatch_rate` | Do sampled audits find stale cached data vs. the source? |

**Distinguish "rejected" from "violation":** when a sink rejects fence 101 after accepting 102, that is **the safeguard succeeding**, not regressed data. Track *attempted stale writes* separately from *stale writes actually committed* (detected via audits/reconciliation).

Avoid putting individual `productId`, full lock keys, or `requestId`s into metric labels due to unbounded cardinality. Use sampled traces/logs for specific keys while protecting sensitive fields.

## 18. Time-controlled fault testing

Tests below should use **latches / fake clocks / fault injection** or environments able to pause workers at exact points, rather than only running happy-path sequential tests.

| Test | Setup | What to prove |
| --- | --- | --- |
| **Lease expires mid-work** | A acquires, reads v7, pauses past TTL; B acquires/commits v8; A resumes | A cannot overwrite v8 when sink enforces CAS/fence |
| **Release wrong holder** | A's lease expires, B acquires, A calls release | Lua compare-and-delete does not delete B's lock |
| **Renew wrong holder** | A's lease expires, B acquires, A renews | Lua compare-and-PEXPIRE rejects A |
| **Check-then-write race** | A GETs valid lease, pauses, B acquires/commits, A UPDATEs | Checking lease in Java does not replace source CAS |
| **Two separate fence-issue commands** | A acquires then pauses before INCR, B acquires+INCR, A INCRs | Proves tokens invert order if issuance is non-atomic |
| **Lock store failover** | Switch Redis primary before new lock/counter replicates durably | Detects/controls lost ownership or token reuse per failure model |
| **Cache stale refill** | A misses, loads v7, pauses; B commits v8+evicts; A puts v7 | Version/generation guard stops stale fill or stays within stale bound |
| **Read replica lag** | Cache miss after v8 commit yet replica holds v7 | Loader does not treat v7 as fresh when contract requires v8 |
| **Source CAS conflict** | Two workers read v7, B commits v8 first | A's v7 update returns 0 rows, does not retry v7 data |
| **Fencing 102 then 101** | B writes 102 first, A sends 101 later | Sink rejects 101, does not lower `lastFence` |
| **Fencing before 102 commits** | B receives 102 yet hasn't written, A writes 101 | Confirms exact limit: simple `lastAcceptedFence` guard can still accept 101 |
| **Ambiguous retry** | DB commits yet ACK drops | Operation ID/version prevents duplicate side effects |
| **Multiple instances** | A/B/C share Redis leases with local Caffeine | Lock ownership and cache visibility are never confused |
| **Stampede** | 1,000 requests hit a key right as TTL expires | Source QPS and contention stay within budget |
| **Lock store unavailable** | Redis disconnects while DB stays up | No uncontrolled writes occur when leases are lost |

### Minimal test timeline

```text
Given:
  product42 = {price: 100000, version: 7}
  A obtains lock/lease, reads version 7
When:
  freeze A beyond lease TTL
  B obtains new lease, writes version 8, commits
  resume A and let A try to write based on version 7
Then:
  A's source UPDATE with expectedVersion=7 changes 0 rows
  final product version >= 8 and B's committed value is not overwritten
  no stale cache value is served contrary to freshness contract
  source QPS/retries remain within limits
```

To prove fencing, test **A=101 after B=102**, and verify that the resource rejects the old token **via an atomic check at the write site**, not merely via a Redis log saying "A no longer holds the lock."

## 19. Practical exercise

A pricing system runs 4 Java instances, local Caffeine L1 per instance, Redis L2 with a 5-minute TTL, and PostgreSQL as source of truth. A worker recomputes displayed prices upon receiving events. A per-`productId` Redis lease has a 3-second TTL, and source rows carry `version`. Jobs normally finish in ~1 second p99, yet occasionally pause for 10 seconds due to infrastructure glitches.

**Scenario:**

1. A wins the lease with a random owner token and reads price `version=20`.
2. A pauses for 10 seconds.
3. The lock expires; B wins a new lease, reads the source, and commits `version=21`.
4. B evicts Redis and broadcasts notifications to Caffeine instances.
5. A wakes up, tries updating price from snapshot v20, then tries putting v20 into Redis.

**Questions:**

1. Explain why Redis **did not necessarily malfunction** even though both A and B could write to the source after T3.
2. Write Lua pseudocode for safe release using owner-token comparison; show why it does not block the old SQL statement.
3. Fix A's UPDATE with `WHERE version = :expectedVersion` and describe how to handle `0 rows`.
4. If adding fencing, describe tokens 501/502 issued in sequence and where `lastAcceptedFence` must live. What happens when B=502 writes before A=501 arrives?
5. Point out the risk if `SET NX PX` and `INCR` run as **two separate commands** to obtain fencing tokens.
6. With Redis cache empty after invalidation, why is comparing `incomingVersion` only against an existing cached value insufficient to stop A from putting v20?
7. Propose a version floor/generation or alternative to reject stale refills against contract.
8. If Redis failover loses the fencing counter, what risk does the design face? What guarantees does token issuance need?
9. Name five fault-injection tests and six metrics to evaluate both correctness and performance.
10. If the write operation is **sending an email** rather than a CAS-capable UPDATE, what extra mechanism prevents duplicate emails when A recovers?

**Hints:** Redis leases reduce routine overlap yet send no side-effect revocation signal to PostgreSQL. `WHERE version = 20` fails once B commits version 21. With fencing, the sink rejects 501 after accepting 502; in the cache, track authoritative version floors or generations even when the key was just deleted. External email/APIs lacking fencing usually need state machines and idempotency at the component responsible for the side effect.

## 20. Pre-production checklist

- [ ] Clearly identified the exact resource to protect: **database row, cache key, object storage, or API side effect**.
- [ ] Never confuse TTL/lease with immediate revocation of an old worker's write ability.
- [ ] If using Redis `SET NX PX`, each acquisition gets a unique owner token; release and renew compare owner **atomically**.
- [ ] Tested pauses, network partitions, and failovers under the real failure model.
- [ ] Never use `GET lock` before `UPDATE` as proof of transactional safety.
- [ ] Write destinations enforce **source version/CAS** or fencing matching the protected business semantics.
- [ ] Fencing tokens are issued in valid order **atomically** and never reissue/regress across crashes, failovers, or restores.
- [ ] Write destinations store and check `lastAcceptedFence` in the same atomic operation as the protected data.
- [ ] Understand fencing's limit before a new token reaches the sink and limits on external side effects.
- [ ] CAS conflicts lead to re-reading/recomputing per business rules rather than blindly retrying an old snapshot.
- [ ] Post-invalidation cache refills have version/generation guards or an accepted staleness window.
- [ ] Caffeine, Redis, Spring Cache, and source DB maintain distinct boundaries and responsibilities; DB transactions do not automatically cover leases.
- [ ] Single-flight, backoff, timeouts, and concurrency caps mitigate cache stampedes.
- [ ] Operation idempotency covers writes or side effects that might retry after timeouts.
- [ ] Measured mid-work lease expirations, fence rejections, CAS conflicts, source QPS, stale caches, p95/p99, and capacity.
- [ ] Tested wrong-holder releases, pauses past TTL, failovers, token reuse, read-fill races, and multi-instance runs.

## Conclusion

**An expiring lock lets the system recover progress, yet does not automatically disable an old worker.** A worker can pause past TTL, lose its lease, and still send writes to the database or Redis. Owner-token unlocking and watchdog renewals manage leases better without completely eliminating stale writers. To protect correctness, **write destinations must gate side effects** with source versions/CAS, monotonically increasing fencing tokens with appropriate durability, or authoritative source transactions/constraints. Combine those with invalidation, stale-refill controls, stampede limits, and freshness/latency metrics so caching lowers load without letting stale work overwrite valid state.
