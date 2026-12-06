# Handling Source Write Success When Cache Fails

> **Chapter:** Write Strategies  
> **Module:** `DATA_CACHING`

## 1. Core Scenario: Source Data Changed, Cache Did Not

Suppose a retail service uses PostgreSQL as its authoritative data source and Redis to accelerate product reads. The application updates product `P42`'s price from **100,000 VND** to **120,000 VND**; the PostgreSQL transaction **committed successfully**, yet the command to delete `product:P42` from Redis timed out. Subsequent reads still observe 100,000 VND if Redis retains the old copy. This is a failure mode of **source write success but cache update/invalidation failure**.

This scenario matters because the **DATA_CACHING** module aims to reduce latency and source load through cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, and Spring Cache **while controlling correctness, freshness, and capacity**. A successful DB write does not mean every cached copy is synchronized.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as ProductService
    participant DB as Database
    participant R as Redis
    C->>S: PUT /products/P42 (price 120,000)
    S->>DB: UPDATE and COMMIT
    DB-->>S: Commit succeeded
    S->>R: DEL product:P42
    R--xS: Timeout or connection lost
    Note over DB,R: DB has v2; cache may still hold v1
    S-->>C: Response per defined write contract
```

Key point: **a Redis timeout does not prove the DEL command failed**. The command may have executed in Redis with the response lost, or it may never have reached Redis. The cache operation's outcome is **indeterminate**, whereas the DB write definitely succeeded.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why source commit and cache write/delete do not form an atomic transaction by default.
2. Distinguish between “cache is stale”, “cache was deleted”, and “unknown whether cache was deleted”.
3. Design API response policies, retries, TTLs, and recovery when post-write cache handling fails.
4. Use a **transactional outbox** to preserve invalidation intent across process crashes.
5. Recognize races among loaders, invalidations, and out-of-order events; pick suitable versioning mechanisms.
6. Verify freshness, source load, latency, and backlog health under realistic failure scenarios.

## 2. Defining Consistency Boundaries Before Fixing Failures

Before deciding on retries or error responses, document each operation's **consistency contract**.

| Data / Operation | Authoritative Source | Can Stale Copies Be Read? | Decision When Cache Sync Fails |
| --- | --- | --- | --- |
| Product description on listing page | Product database | Possibly, within tens of seconds set by product rules | Accept eventual consistency, monitor staleness age, and recover |
| Displayed price on catalog list | Pricing database | Conditionally, must confirm timing and freshness budget | Display per contract; checkout verifies price again |
| Price at order checkout | Authoritative pricing source | Normally no | Read/verify source before creating transaction |
| Inventory used for stock deduction | Authoritative inventory system | Never use stale snapshots for decisions | Write with source concurrency/transaction control |
| Sensitive roles and access rights | Authoritative auth/permission source | Security-dependent, usually very restricted | Check source or fail closed when unverifiable |

**Question to finalize:** after the write API returns success, which reads must immediately see the new value? That is the **read-your-writes** requirement, which may apply only to the writer or to all clients. When strong guarantees are required, **deleting cache and hoping the next read reloads** is not enough: multiple instances, replica lag, and in-flight loads can reintroduce old data.

Avoid conflating three distinct goals:

- **Business correctness:** never allow payment decisions based on a stale cache copy.
- **Freshness:** changes must become visible within the committed time bound.
- **Availability:** endpoints keep responding **per contract** when Redis or the DB fails, not merely returning HTTP 200.

## 3. Why Are Two Writes Not Atomic?

A database transaction can commit or roll back changes **inside the database itself**. Redis normally sits outside that transaction. Code like:

```java
updateProductInDatabase(product);   // DB commit succeeds
redis.delete("product:" + product.id()); // may fail
```

contains **two independent side effects**. There is no default guarantee that both succeed together or roll back together. Outcomes:

| Source State | Cache State | Consequence |
| --- | --- | --- |
| Commit succeeded | Invalidation succeeded | Next read misses and can load new data |
| Commit succeeded | Invalidation failed | Cache may continue holding old copy |
| Commit succeeded | Invalidation outcome unknown | Cannot conclude whether cache still holds entry or deleted it |
| Commit succeeded | App crashes before invalidation | Without a durable log, deletion intent can be lost |
| Commit failed | Cache updated or deleted pre-commit | Can cache uncommitted info, or cause needless misses |

The fourth failure is especially hazardous: the app does not stay alive long enough to retry, so “adding a `catch` block” cannot self-recover. The final case shows why **touching the cache before DB commit** creates hard-to-explain states.

### 3.1. Warning About `@Transactional`

Spring's `@Transactional` normally manages database/JPA transactions and **does not turn Redis or Caffeine calls into part of an atomic commit**. Calling `@CacheEvict` or a Redis operation inside a `@Transactional` method leaves actual ordering between interception, commit, and cache operations dependent on how proxies/aspects are wired. Never guess which annotation “runs last”; design explicit boundaries and test them.

A safer pattern for ordinary invalidation is **emitting deletion only after DB commit is confirmed**; a more reliable approach when deletion intent must not be lost is writing an **outbox event in the same DB transaction**.

## 4. Handling Strategies After DB Commit

### 4.1. Best-Effort Post-Commit Invalidation

In systems tolerating brief staleness:

1. Commit DB.
2. Attempt to delete the key or related keys.
3. If Redis errors, record metrics, contextual logs, and queue recovery via retry if available.
4. Let TTL act as a final safety net, if the freshness contract permits.

```text
DB commit ──success──> DEL key ──success──> done
                         │
                         └─timeout/error──> record, bounded retry, alert
```

**Advantages:** relatively simple to implement; write path need not wait for cache repair. **Disadvantages:** if the process dies right after commit or logs are lost, invalidation may never execute; unsuitable for strict freshness commitments lacking another recovery path.

TTL can **cap an entry's lifetime** when using fixed `expireAfterWrite`/expiry and when the loading source does not return stale versions. Yet TTL **does not guarantee** updates appear within a fixed window: a loader can write an old version back, a read replica can lag, or the system may serve stale under another policy.

### 4.2. Controlled Retries for Deletion

Deleting the same key via `DEL` repeatedly is **idempotent with respect to the key's final state**: an existing key is deleted, an absent key stays absent. Hence on timeouts with unknown outcome, retrying DEL is usually safe for deletion intent. However, a late retry can delete a newly refilled valid copy, causing extra misses and source load; bound and monitor retries.

Retry rules:

- Retry only recoverable errors: timeouts, dropped connections, temporary Redis unavailability. Configuration/bad-key errors need alerts and root-cause fixes.
- **Exponential backoff with jitter** to avoid thousands of requests retrying simultaneously.
- Cap total retry attempts, wait duration, and concurrency; use a queue/DLQ or alerts when thresholds are exceeded.
- Never retry the **entire business write** just to retry cache deletion: DB already committed, so re-sending `POST`/`PUT` can trigger new side effects if non-idempotent.
- Distinguish “invalidation request recorded” from “Redis confirmed deletion”.

In Redis deletes, timeouts carry indeterminate outcomes. Never treat every timeout as proof the key was not deleted.

### 4.3. Return Error or Success to the Client?

Suppose the DB committed 120,000 VND yet Redis invalidation failed. If the API returns HTTP 500 “update failed”, the client may assume the DB did not change and resend the request. That is dangerous if the action is cumulative, sends notifications, or creates transactions.

Under a write contract where **DB commit marks business completion** and the cache is an acceleration copy, returning `200/204` for the completed change is usually more accurate. Cache sync status is handled as an independent recovery job with metrics and alerts. This is valid only if **the read path enforces the committed staleness bound**.

If the contract mandates immediate visibility across all clients, you cannot simply report success and ignore staleness. Add mechanisms fulfilling the contract, such as requiring relevant reads to verify source/minimum version, or stronger synchronization. Returning HTTP `202 Accepted` does not make two operations atomic either; it is meaningful only if the API truly specifies asynchronous acceptance.

## 5. Durable Recovery Strategy: Transactional Outbox

**Transactional outbox** closes the gap between “DB committed” and “service emitted cache deletion”. Idea: **update business data and insert an outbox event in the same DB transaction**. An independent worker reads committed events and executes invalidation, retrying until completion or operational intervention.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as WriteService
    participant DB as DB + Outbox
    participant W as Outbox Worker
    participant R as Redis
    C->>S: Update product
    S->>DB: BEGIN
    S->>DB: UPDATE product, increment version
    S->>DB: INSERT outbox event
    S->>DB: COMMIT
    DB-->>S: Commit succeeded
    S-->>C: Return business success
    W->>DB: Fetch pending events
    W->>R: DEL related keys
    alt Redis acknowledges
        R-->>W: Success
        W->>DB: Mark event delivered
    else Redis timeout/error
        R--xW: Unknown or failed
        W->>DB: Set retryAt, increment attempt
    end
```

### 5.1. Writing Data and Event in One Transaction

Illustrative **PostgreSQL SQL** example; `version` is the record's monotonically increasing version:

```sql
BEGIN;

UPDATE products
SET price = 120000,
    version = version + 1
WHERE id = 'P42'
RETURNING version;  -- suppose result is 8

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, status, created_at
) VALUES (
    'evt-7f9...', 'PRODUCT', 'P42',
    8, 'PRODUCT_CHANGED', 'PENDING', now()
);

COMMIT;
```

If the transaction rolls back, both `products` and `outbox_events` roll back together. If it commits, the event becomes a durable record for the worker to process. Events carry the **exact key/aggregate**, `version`, a unique ID, timestamp, and change type; avoid putting sensitive data or unnecessary full payloads into events.

> **Note:** An outbox does not make DB and Redis commit together. It ensures synchronization intent is persisted with the DB write, while cache application remains **asynchronous** and repeatable. Ultimate recovery requires active workers, retry policies, monitoring, and handling prolonged failures.

### 5.2. Worker Turning Outbox Events into Invalidation

Pseudocode:

```text
processPendingOutbox():
    events = outbox.claimDueEvents(limit=100, lease=30s)
    for event in events:
        try:
            cache.invalidate(keysFor(event.aggregateId))
            outbox.markDelivered(event.eventId)
        catch TransientCacheFailure as error:
            outbox.scheduleRetry(
                event.eventId,
                nextAttempt=backoffWithJitter(event.attempts)
            )
        catch NonRetryableFailure as error:
            outbox.markNeedsAttention(event.eventId, error)
```

To run multiple workers, **claiming events** must prevent two workers from picking up the same job normally (e.g., leases and `FOR UPDATE SKIP LOCKED` in DB). Still design for **at-least-once**: a worker can delete the cache and crash before marking delivered, causing reprocessing.

Essential elements:

1. **Stable event ID:** used for logs, tracing, deduplication, and debugging.
2. **Idempotency:** duplicate processing must not corrupt state. For pure invalidation, deleting a key again is usually harmless to correctness though it can reduce hit rate.
3. **Leases and retries:** dead workers do not lock events forever; retries use backoff, jitter, and load caps.
4. **Ordering and versions:** if **writing new values to cache** instead of only deleting, never let a late v7 event overwrite v8.
5. **Dead-letter / attention status:** events failing too long must surface on dashboards rather than vanishing silently.
6. **Retention:** purge processed events cleanly; retain enough history for investigation per policy.

### 5.3. Never Equate “Event Sent” with “Cache Is Fresh”

A `PRODUCT_CHANGED v8` event only means the change committed and invalidation intent was recorded. Before the worker runs, Redis may still hold v7. After the worker deletes it, a read may reload v7 from a lagging replica. Therefore **measure end-to-end freshness** via version or update time, not merely event delivery counts.

## 6. Race Conditions: Cache Cleared Yet Old Data Returns

The “DB commit → cache DEL” design is a solid foundation, yet concurrent reads loading during writes must be examined.

### 6.1. Race Between Loader and Invalidation

```text
T1: Request A misses cache, starts reading DB version v7
T2: Request B commits DB version v8
T3: Request B deletes cache key successfully
T4: Request A finishes late, calls cache.put(key, v7)
T5: Request C hits cache and receives v7
```

Redis did not malfunction here; task interleaving caused it. Acknowledged invalidation **does not necessarily** mean every post-commit read receives the new version.

Mitigations depend on requirements:

- **TTL as safety net:** v7 will not persist forever, though it does not eliminate the stale window; replica lag can keep reloading old versions.
- **Version checks or fencing:** store source version in payload; prevent loaders started under an older generation from writing to the current cache generation if atomic comparison is available.
- **Versioned keys:** `product:P42:v8` cannot be overwritten by a request loading `product:P42:v7`. However, wherever the **current version** is held must also update consistently; if the “latest=v7” pointer is stale, versioned keys alone are insufficient.
- **Minimum-version read path:** after a write, the client or service carries version v8 and bypasses/reads from source if the cached entry has version below v8.
- **Authoritative source reads:** endpoints requiring strong consistency can bypass cache for critical steps.

If locks are used, define lock scope (single JVM vs cluster-wide), lease expiration, and handling of stale writers. Locks without fencing/versions may not prevent late writes after lease expiry.

### 6.2. Out-of-Order Events

For **cache update** patterns:

```text
DB commits v8 → event E8 arrives first: cache = v8
DB commits v9 → event E9 arrives later: cache = v9
Network retries E8 late:                cache = v8 (wrong)
```

Never treat event **arrival order** as commit order. Use monotonically increasing versions, applying cache updates only when `incomingVersion >= currentVersion` via a provider-appropriate **atomic** check-and-write (such as a Redis script checking version and updating in one command). Using a separate Redis `SET` after a version-checking `GET` lets two writers race between commands.

For **delete-only invalidation**, an old event arriving late usually causes an extra miss and reload without directly writing stale data; loader races still require handling. Thus unless immediate value pushing is mandatory, **invalidate + read-through/cache-aside** usually has a simpler failure model than “update cache on every event”.

## 7. Distributed and Multi-Tier Caches: Where Must You Delete?

Suppose an app has **Caffeine L1 across four JVMs** and **Redis L2**:

```text
Request → Caffeine L1 (per instance) → Redis L2 → Database
```

Deleting `product:P42` in Redis **does not automatically delete** Caffeine entries sitting in the heaps of the four JVMs. An instance continues hitting L1 with the old price without querying Redis. Options:

| Sync Approach | Characteristics | Risks to Evaluate |
| --- | --- | --- |
| Broadcast invalidation to each instance | Reduces stale window if subscribers are healthy | Offline instances, lost messages, event ordering |
| Redis Pub/Sub signaling | Low delivery latency | Pub/Sub does not store history for reconnecting instances to catch up |
| Replayable stream/message broker | Can re-consume after interruptions | Duplicates, lag, ordering, retention, and consumer offsets |
| Short L1 TTL | Simple, bounds entry age per config | Stale during TTL; increases L2 load |
| Version read/comparison before critical action | Protects sensitive decisions | Adds round trips and depends on trusted version source |

With plain Pub/Sub, a successful publish **does not guarantee every instance received and applied** the message. If reliability across outages is required, use durable events, replay, or matching version/TTL reconciliation. In an L1+L2 architecture, the outbox can feed the distribution system; explicitly define how **L2 deletion** and **all-L1 invalidation** are verified.

**Performance cost:** bulk or burst invalidations can drop hit ratios sharply and trigger stampedes. Bound reload concurrency, apply jitter/selective prewarming, and measure origin QPS during recovery so fixing staleness does not overload the database.

## 8. Illustration with Spring Boot, Caffeine, and Redis

### 8.1. Concise Read-Path Pattern

In Spring Cache, `@Cacheable` typically checks cache before executing the method and caches results on misses:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView read(String productId) {
        return repository.loadView(productId);
    }
}
```

`ProductRepository` and `ProductView` are application types. `CacheManager` may wrap Caffeine or Redis; TTL, sizing, and error behavior depend on the provider. `@Cacheable` itself does not know when the DB changes without a matching invalidation mechanism.

### 8.2. Outbox Write Pattern Without Opportunistic Dual-Write

The code below is **Spring-style pseudocode** expressing transaction boundaries; repository and outbox must share **the same database transaction**:

```java
@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public long changePrice(String productId, long newPrice) {
        // Fetch and lock record per application concurrency rules.
        Product product = products.lockById(productId);
        product.setPrice(newPrice);
        product.setVersion(product.getVersion() + 1);
        products.save(product);

        outbox.insert(OutboxEvent.invalidateProduct(
            UUID.randomUUID(), productId, product.getVersion()
        ));
        return product.getVersion();
    }
}
```

In this example, `lockById` and version incrementing are **application-built repository contracts**; if using JPA `@Version`, do not manually increment the `@Version` field as shown—let JPA versioning manage it and capture the new version at flush time. Ensure the outbox records the actual committed version; using `UPDATE ... RETURNING` like the earlier SQL example is one option. This snippet is not a complete runnable application.

Another worker reads the outbox and clears Redis/Caffeine via the chosen messaging mechanism. With only **one CacheManager on one JVM**, `@CacheEvict` can help clear keys post-write; across multiple JVMs needing durable recovery, that annotation alone does not replace an outbox + invalidation distribution.

### 8.3. Separating Two Outcomes to Prevent Confusion

In observability, distinguish:

```text
business_write_commit = SUCCESS
cache_invalidation  = PENDING | SUCCESS | RETRYING | NEEDS_ATTENTION
```

Invalidation statuses are usually internal and not necessarily returned to clients on every response. If the API promises immediate reads, build protection directly into the read path, since `PENDING` can exist after a successful write response.

## 9. Controlling Staleness and Source Load During Prolonged Outages

### 9.1. Setting a Measurable Freshness Budget

Example: “99.9% of updated records appear in normal read APIs within **30 seconds** of DB commit; never return stale versions in payment-confirmation APIs”. This is an **illustrative SLO**, not a built-in guarantee of Redis/Caffeine.

To verify, each record carries `version` or source update timestamp. Measure:

- `committedVersion` of the DB update.
- `servedVersion` of read responses.
- Duration from DB commit until clients/instances observe the target version.
- Outbox event lag, oldest pending event age, retry count, and cache eviction/expiration.

A 60-second TTL helps replace most entries quickly, yet does not by itself prove a 30-second SLO; loads from lagging replicas or races can stretch divergence.

### 9.2. Avoid Recovering by Overloading the Database

If Redis fails for 2 minutes, all requests may fall back to the source. Suppose an endpoint handles **2,000 requests/second** at a 95% cache hit rate, each miss hitting the DB once:

```text
With healthy cache:
Origin QPS ≈ 2,000 × (1 − 0.95) = 100

When all requests fall back directly to DB:
Origin QPS ≈ 2,000
```

Estimated load jumps **20x**, excluding retries and refreshes. Therefore fallbacks need **rate limits, bulkheads, timeouts, and circuit breakers**; sensitive endpoints may need temporary shedding rather than causing cascading failures. For APIs permitting staleness, serve stale copies only within a **hard TTL** and defined policy, never indefinitely to mask outages.

### 9.3. Alerts and Recovery Runbooks

| Signal | Possible Cause | Priority Action |
| --- | --- | --- |
| Outbox pending age rising | Dead worker, Redis failure, or queue jam | Check workers, Redis, retry/DLQ, restore consumption |
| Cache invalidation timeouts rising | Redis/network/client overloaded | Check latency/connection pools and timeouts; avoid synchronized retry storms |
| Prolonged `servedVersion < committedVersion` | Staleness exceeding budget | Identify keys/instances; replay invalidation or bypass cache per contract |
| Hit rate drops, origin QPS spikes | Broad flush, evictions, or excessive invalidation retries | Limit concurrent loads, inspect hot keys, selectively prewarm |
| Non-retryable event errors | Wrong key mapping, invalid event data | Fix mapping; replay idempotently and observe |
| L1 still stale after L2 invalidation | Instance dropped events or L1 TTL too long | Check subscribers, replay, and reconcile versions |

Never use `FLUSHALL` or wipe the entire cache as a default reaction to one inconsistent key. Broad clearing can overwhelm the database and lengthen recovery. If wide clearing is unavoidable, first calculate miss volume, source headroom, and a throttled warm-up plan.

## 10. Testing with Fault Injection

You can practice this in a test environment using a Spring Boot service, a test DB/PostgreSQL, and Redis or a simulated cache.

### 10.1. Baseline Test

1. Write v1 to DB and populate cache with v1.
2. Update to v2, ensuring DB commits.
3. Right after commit, inject a Redis timeout or disconnect during invalidation.
4. Verify DB is at v2 while cache may still hold v1 or an unknown state.
5. Confirm the write API returns a response **matching the contract**, without causing clients to wrongly repeat business operations.
6. Restore connectivity and run the retry/outbox worker.
7. Verify the cache key is deleted/updated and eligible reads receive v2.
8. Measure convergence time from v2 commit until read responses observe v2.

### 10.2. Mandatory Extended Scenarios

| Test | Simulation | What to Prove |
| --- | --- | --- |
| Process crash after DB commit | Kill service before calling Redis | Outbox event is durable and worker still processes it |
| Redis executes DEL but loses response | Timeout after Redis receives command | Retrying invalidation creates no business side effects |
| Worker crashes after DEL, before mark delivered | Reprocess duplicate event | At-least-once/idempotency works and event state progresses |
| Two updates v8 then v9 | Reorder events, deliver v8 retry late | Cache is not updated with v8 after seeing v9 |
| Slow loader reads v7 | Commit v8, delete cache while loader still running | No out-of-contract stale reads; fencing/version or bypass protects |
| Redis L2 cleared, Caffeine L1 misses event | Disconnect one JVM's subscriber | Replay/TTL/version guard eventually converges L1 |
| Prolonged cache disconnect | Block Redis network at peak load | DB QPS, concurrency, and p99 remain within operational budget |
| Reads from lagging replica | DEL finishes yet loads v7 | Version-aware read or freshness SLO detects violation |
| Outbox event with bad key mapping | Invalidation misses real key | Alerting/dedup/tracing and remediation plan work |

### 10.3. Minimum Metrics for the Dashboard

| Group | Metrics |
| --- | --- |
| Business writes | DB commit success/failure, write latency, idempotency duplicate rate |
| Cache sync | Invalidation success/error/unknown, retry count, outbox pending age, DLQ count |
| Reads | Hit/miss ratio, p95/p99, stale response rate, sourceVersion vs servedVersion |
| Source | DB QPS, connection pool, query latency, CPU, timeouts |
| Cache | Redis command latency, eviction, memory, network; Caffeine estimated size, GC |
| Multi-instance | Per-instance invalidation lag, subscriber liveness, event replay |

**Most important success metric:** served versions comply with business commitments and convergence time remains within SLO even during Redis/worker disruptions. “Invalidate success” log counts alone are only an intermediate signal.

## 11. Selecting an Approach by Requirement Rigor

| Requirement | Starting Approach | Must-Have Additions |
| --- | --- | --- |
| Display data, tolerates brief staleness, small scale | DB commit → best-effort post-commit DEL → TTL | Logs/metrics, timeouts, bounded retries |
| Cannot lose invalidation intent on crash | **Transactional outbox** in DB transaction | Workers, durable retries, monitoring, replay |
| Multiple JVMs with Caffeine L1 and Redis L2 | Outbox → durable event → invalidate L2 and L1 | Subscriber/replay, TTL, version reconciliation |
| Events may arrive late/out of order and update cache values | Versioned payload; atomic conditional write | Dedup/fencing and concurrency tests |
| API must read fresh data immediately after write | Read-your-writes via min-version or authoritative source | Version checks on read path, clear consistency design |
| Source/cache failing while API permits degraded mode | Hard-bounded stale, controlled fallback | Age/version, staleness markers, rate limits, alerts |

Complexity should scale with **contract strictness**, not simply because a broker already exists or to use as many techniques as possible.

## 12. Self-Check Questions

**Question 1.** DB committed v2; Redis `DEL` timed out. Can you conclude Redis still holds v1?

*Hint:* No. A timeout can occur after Redis already processed DEL; cache state is indeterminate.

**Question 2.** Why does calling `@CacheEvict` inside a `@Transactional` method not automatically make DB and Redis commit together?

*Hint:* They belong to two systems with separate transaction mechanisms; aspect ordering and commit timing must be explicitly determined.

**Question 3.** Why is an immediate post-commit `try/catch` retry insufficient when the process is killed?

*Hint:* A dead process cannot execute a catch block. You need a durable record of intent, such as an outbox in the DB transaction.

**Question 4.** Cache update event v9 arrives before v8. If applied in arrival order, what bug occurs?

*Hint:* Late event v8 can overwrite v9. Use versions and atomic conditional updates, or invalidation instead of updates where appropriate.

**Question 5.** Why does deleting Redis not automatically clear stale data on every Caffeine instance?

*Hint:* Each JVM has its own L1. Cross-instance invalidation, TTL, event replay, or version checks are needed.

**Question 6.** A service receives 2,000 RPS at a 95% hit rate, with one DB read per miss. If the cache disappears completely and all requests hit the DB directly, how does source QPS from this flow change?

*Hint:* From roughly 100 QPS to roughly 2,000 QPS—about a 20x increase, before accounting for retries and other consumers.

## Key Takeaways

**DB commit succeeding while cache fails is a consistency failure between two independent systems.** Identify the authoritative source and freshness contract; run invalidation after commit, treat Redis timeouts as indeterminate outcomes, and never falsely claim business data was not written. When durable recovery is required, write a **transactional outbox** inside the DB transaction, run idempotent retry workers, and track backlog and convergence latency. To stay correct under concurrency, watch out for slow loaders, out-of-order events, Caffeine/Redis tiers, and data versions. A solution fulfills **DATA_CACHING** only when latency, source load, freshness, correctness, and capacity all stay within established operational limits.
