# Strong Consistency and Eventual Consistency in Cache Design

> **Chapter:** Data Consistency  
> **Module:** `DATA_CACHING`

## 1. Fast Cache, but Which Data Is Actually Correct?

Suppose an online store has two APIs:

- `GET /products/P42` returns the product description and price for display on the catalog page.
- `POST /orders` confirms the selling price and deducts inventory when placing an order.

The database stores product version `v8` at a price of **120,000 VND**, while Redis still holds version `v7` at **100,000 VND**. Returning the stale version on the catalog page for a few seconds may be an acceptable trade-off. If the system finalizes an order using stale price or inventory data, that can be a **critical business bug**.

The question is not simply "How many seconds should the TTL be?" You must define the **consistency guarantee** each operation requires: is a read allowed to see a stale version, if so how stale, and after a successful write must the user see the new version immediately?

In the **DATA_CACHING** module, we learn how to reduce latency and origin load through cache key design, TTL, eviction, invalidation, cache stampede prevention, and distributed caching, practicing with **Caffeine, Redis, and Spring Cache**. These tools are only useful when the system still controls **correctness, freshness, and capacity**. This lesson focuses on the two most important consistency models for cache design: **strong consistency** and **eventual consistency**.

### Learning Objectives

After this lesson, you can:

1. Explain the difference between strong consistency, eventual consistency, freshness, and business correctness.
2. Identify read-after-write, read-your-writes, monotonic reads, bounded staleness, and the limits of each guarantee.
3. Describe staleness windows in cache-aside, read-through, invalidation, and multi-tier caching.
4. Analyze race conditions between loaders, DB commits, invalidation, and out-of-order events.
5. Design read/write paths for sensitive data using an authoritative source, versions, min-version, or appropriate transaction mechanisms.
6. Measure convergence time, stale response rate, latency, origin load, and operational cost to make evidence-based trade-offs.

## 2. Authoritative Data Source and Cache Copies

Before discussing consistency, you must clearly identify the **source of truth**. In the example, the database is where current price and inventory are decided; the cache is only a **reconstructed copy** for serving faster reads.

```mermaid
flowchart LR
    W[Write API] -->|Transaction and commit| DB[(Source Database)]
    DB -->|Populate or refresh| R[(Redis L2)]
    R -->|Fill cache on miss| L1[Caffeine L1]
    U[Read API] --> L1
    L1 -->|Miss| R
    R -->|Miss| DB
```

This is a conceptual diagram; in a concrete architecture, populating Redis may be performed by the application rather than the database pushing data into Redis itself. When caches exist across multiple JVMs or multiple regions, the same key can have multiple copies with **different load times and versions**.

Distinguish three questions:

- **Correctness:** does the result satisfy the business rules? For example, preventing overselling beyond available inventory.
- **Consistency:** which ordering and versions are concurrent reads/writes allowed to observe?
- **Freshness:** by how much time or how many versions does the response lag behind updates at the source?

A system can achieve very low p99 latency yet fail correctness if it returns a stale price; conversely, a read path that always verifies against the source can be more correct but costs additional time and DB load.

## 3. What Does Strong Consistency Mean?

In distributed systems discussions, "strong consistency" is used at varying levels of strictness. When writing a technical contract, you must **name the specific guarantee**, rather than just writing "strong."

A very strong guarantee commonly referenced is **linearizability**: for a single object/key, read and write operations can be viewed as occurring atomically at some point in time between their start and completion; if write `v8` has completed **before** a read operation begins, that read must not return `v7` (assuming no newer write or other operation occurred).

```text
Time →
Writer:  [ write P42 = v8 ... commit/ack succeeded ]
Reader:                                             [ read P42 ]

If the contract is linearizable for P42 and there is no write v9:
Reader must not return v7.
```

Points to be careful about:

- This guarantee must be evaluated **across the entire read path actually in use**, including caches, replicas, gateways, and fallbacks; a strong database does not automatically make the cache strong.
- If a read and a write **overlap in time**, a linearizable contract may allow either the pre-write or post-write result under a valid ordering.
- Linearizability for **one key** does not automatically guarantee atomicity/consistency across **multiple related keys**, such as product price and discount code.
- Transaction **serializability** and operation **linearizability** are related concepts, not identical; you must not infer from a low isolation level setting that every cached read is linearizable.
- Some business operations require an **atomic transaction at the source** rather than "an always-fresh cache": checking and deducting inventory must be protected by a transaction or conditional update at the inventory system.

### 3.1. Example with a Price Update

Suppose a database transaction commits a price of 120,000 VND and returns success at 10:00:01. If the contract for `GET /products/P42` requires seeing **every write acknowledged before the read started**, a response of 100,000 VND at 10:00:03 is invalid.

Adding Redis `GET` or Caffeine `getIfPresent` to the read path without proper coordination can break this guarantee. Even "write to DB then delete cache" has a time gap and race conditions that must be controlled.

### 3.2. Strong Consistency Does Not Mean Every Operation Must Go Through the Cache

A practical approach for APIs with strong requirements is to **bypass the cache at the decision step**, read the authoritative source, and perform a conditional update atomically at the source:

```sql
-- Illustration: deduct one unit only if stock remains.
UPDATE inventory
SET available = available - 1
WHERE product_id = 'P42'
  AND available >= 1;
-- Only confirm the order if updated row count = 1.
```

In a real system, this operation must be tied to the order transaction, idempotency, concurrent write control rules, and other invariants. Values in Redis can still be used for **reference display**, but do not replace the source's inventory deduction decision.

## 4. What Does Eventual Consistency Mean?

**Eventual consistency** allows copies to temporarily differ after an update, but if no new updates arrive and the propagation/refresh mechanisms keep operating, the copies **will eventually converge** to a consistent state according to the system model.

```text
T0: DB = v7, Redis = v7, Caffeine A = v7, Caffeine B = v7
T1: DB commits v8; caches may still hold v7
T2: Redis receives invalidation, next read loads v8
T3: Instance A receives event; instance B is disconnected
T4: B recovers, receives catch-up event or expires TTL, loads v8
    → Copies converge to v8 if there are no new writes.
```

Eventual consistency **does not by itself promise a specific convergence time**. If the system drops events without retry, has no reconciliation mechanism, and keys **have no TTL**, a cache can retain `v7` indefinitely; such a system has no real convergence guarantee in that failure scenario.

To commit that "99.9% of updates appear within 30 seconds," the system needs a dedicated **freshness / bounded staleness SLO** along with measurement and recovery mechanisms. This is a stronger requirement than unbounded eventual consistency.

### 4.1. Direct Comparison Table

| Criterion | Strong consistency per defined contract | Eventual consistency |
| --- | --- | --- |
| After a write completes, may a new read return an old version? | No, if the contract requires seeing that write | Possible during the convergence window |
| Read latency | May require coordination, version verification, or source access | Typically optimized for a faster cache-hit path |
| Network/source dependency | May be higher on each read requiring verification | Cache hits may continue during brief source failures if allowed by contract |
| Complexity | Must clearly define transaction scope and end-to-end guarantee | Requires invalidation, TTL/refresh, replay, staleness and convergence tracking |
| When cache or network fails | May need to reject/read source to preserve the guarantee | May serve bounded stale data if permitted |
| Typical use cases | Financial transactions, sensitive inventory/permission decisions | Page content, catalogs, recommendations, reference data |

**Do not equate eventual consistency with uncontrolled wrong data.** If the business allows displaying updates with up to a 10-second delay, a stale version within that window may be **contract-compliant**; yet that same stale version must not be used to finalize payment.

## 5. Guarantee Levels Between the Two Extremes

Many systems do not need every read to be cluster-wide linearizable, but need narrower guarantees at lower cost.

### 5.1. Read-Your-Writes

A client that just updated a profile to `v12` must see at least `v12` when reading it back in the same session. Other users may temporarily see `v11` if the system-wide contract allows it.

A common mechanism: the write response carries `version=12`; the client sends `minVersion=12` on subsequent reads. The service only uses the cache if `cached.version >= minVersion`; otherwise it must read a sufficiently fresh source or reject per the contract.

**Limitation:** session-scoped read-your-writes is **weaker** than global linearizability. If another user just successfully wrote `v13`, a user only requiring `minVersion=12` may still see `v12`, failing a "globally always see the latest write" contract.

### 5.2. Monotonic Reads

If a client has already seen `v12`, the next read must not return `v11`. This is useful when consecutive requests land on different JVMs / L1 caches.

You can store a per-session minimum version or pass a version token between requests. You must distinguish a monotonically increasing `version` per aggregate from unreliable timestamps when node clocks drift.

### 5.3. Bounded Staleness

For example: description data must reflect updates within **30 seconds**. Convergence latency can be measured from source commit until the new version is served across instances. However, a 30-second TTL **does not by itself guarantee** this contract:

- The cache may refill from an un-updated replica.
- An old loader may overwrite the cache after invalidation.
- An invalidation event may be lost.
- Multi-tier caches have independent TTLs and states.
- Stale-while-revalidate may keep returning old versions past the soft TTL.

### 5.4. Eventual + Version Is a Measurement Tool, Not Magic

Storing `version` in a cached value lets you detect skew if you know the true source version. But if **the current version source itself is cached stale** or cannot be checked during a network failure, merely adding a version field does not create strong consistency.

## 6. What Happens in Cache-Aside and Read-Through?

In **cache-aside**, the application checks the cache and calls the source itself on a miss. In **read-through**, the cache or adapter encapsulates the loading step with a loader. Both can:

- Hit an entry whose TTL has not expired even though the source has changed.
- Miss and load an old version from a replica.
- Experience multiple concurrent requests loading the same key.
- Be invalidated after a write yet receive an old version from an in-flight loader.

```mermaid
flowchart TD
    A[Read request] --> B{Valid cache hit per policy?}
    B -- Yes --> C{Minimum version required?}
    C -- No --> D[Return cache per eventual contract]
    C -- Yes --> E{cachedVersion fresh enough?}
    E -- Yes --> F[Return cache]
    E -- No --> G[Read fresh-enough source or report unable to guarantee]
    B -- No --> G
    G --> H{Source returns suitable version?}
    H -- Yes --> I[Populate cache with race control; return data]
    H -- No --> J[Bounded retry or return contract-defined error]
```

**Note:** the `B -- Yes --> D` path is only for endpoints that permit eventual consistency. For system-wide linearizability requirements, even a cache hit requires proof that the cache holds a compliant version under the guarantee, or reads must go through the source / a trusted coordination point.

## 7. The Inconsistency Window Between DB Commit and Invalidation

A common strategy is **write database first, delete or update cache after commit**. This avoids publishing an "uncommitted" cache entry, but the two systems do not share the same transaction by default.

```mermaid
sequenceDiagram
    participant W as Write client
    participant S as Service
    participant DB as Database
    participant R as Redis
    participant Q as Read client
    W->>S: Update P42 to v8
    S->>DB: UPDATE + COMMIT
    DB-->>S: Commit succeeded
    Note over DB,R: DB=v8, Redis may still=v7
    Q->>R: GET P42
    R-->>Q: v7 (if not yet invalidated)
    S->>R: DEL P42
    R-->>S: OK
    Q->>R: GET P42
    R-->>Q: Miss, reload required
```

In the interval between DB commit and when invalidation is applied, the cache may return `v7`. If `DEL` times out, you cannot know for sure whether Redis processed the command; the cache operation outcome must be treated as **indeterminate** and appropriate recovery performed.

**A successful DB commit does not automatically mean the cache has reached the same version.** This remains true when using `@Transactional` in Spring: the DB transaction manager does not make Redis/Caffeine commit atomically with the database.

### 7.1. Is Invalidating Before Commit Better?

Not automatically. If you delete the cache **before** DB commit, a read request can miss, load the old version from the source, and store it in the cache; only afterward does the DB commit the new version. If the transaction rolls back, the cache may have been deleted unnecessarily.

The "after commit" ordering reduces some races, but **is not sufficient for strong guarantees** because in-flight loads remain and invalidation can still fail.

## 8. Race Conditions That Bring Stale Data Back Despite a Successful DEL

### 8.1. Loader Read v7 Before Write v8

```text
T1  Request A cache miss, starts loader reading DB v7
T2  Request B writes DB v8 and commits
T3  Request B DELs cache key successfully
T4  Request A finishes late and calls cache.put(key, v7)
T5  Request C reads cache, sees v7
```

Here **Redis did not fail**, and `DEL` succeeded, yet the old loader subsequently wrote back the old value. If the key was just written with a 10-minute TTL, stale data can persist for a long time without another safeguard.

Handling options depend on contract strength:

| Option | Benefit | Limitation |
| --- | --- | --- |
| Finite TTL | Bounds entry lifetime if stale data is retained | Does not prevent staleness right after commit; loader could fetch old version again |
| Reliable invalidation + retry | Reduces likelihood of lost delete events | A single delete does not by itself stop an old loader from writing back |
| `version` on payload and atomic conditional update | Prevents lower event/version from overwriting a known higher version | Must ensure version comparison is reliable, even when the key has been deleted |
| Generation/epoch fencing for loaders | Can reject loader results started in an old generation | Requires a place holding the current generation with consistent ordering |
| Versioned key + trusted current-version pointer | Separates `v7` and `v8`, avoiding overwriting the same key | If the latest pointer is stale it can still return v7; old versions need cleanup |
| Bypass cache / verify at source | Easier to satisfy for sensitive operations | Increases source load and latency; source/replicas must also satisfy consistency |

**Important:** merely checking `cached.version >= incoming.version` before `SET` with two separate commands can race between two writers. Updating an entry by version requires an **atomic compare-and-write** within the provider's scope; with Redis you can use an appropriate script/transaction, but you must design handling for deleted keys, expired locks, and late old messages.

### 8.2. Out-of-Order Update Events

Suppose two changes are committed in order `v8` then `v9`, but due to networking, the consumer receives event `v9` before `v8`.

```text
DB:         v8 ──────→ v9
Event:      E9 arrives, updates cache to v9
            E8 retries late, updates cache to v8  ← wrong
```

If events **write the new value into the cache**, you must use versions and atomic conditional writes to prevent regressing. If events only **delete the key**, a late old event typically causes an extra miss rather than writing back an old value, though you must still handle races between invalidation and loaders.

## 9. Designing a Read Path Requiring Read-Your-Writes

A practical solution for profile or product editing flows is passing a **minimum version** from the write API to the read API.

### 9.1. Write Path

1. Write to the data source inside a transaction, incrementing the version under concurrency rules.
2. Only after a successful commit acknowledge the write and return `version = 12` to the client.
3. Enqueue invalidation/refresh work (for durable recovery, write an outbox event in the **same DB transaction**).
4. The client retains `minVersion = 12` for subsequent reads in the same flow.

### 9.2. Read Path

```text
readProduct(id, optionalMinVersion):
    cached = cache.get(id)

    if cached exists and (
        optionalMinVersion is absent or cached.version >= optionalMinVersion
    ):
        return cached

    current = authoritativeSource.read(id)
    if optionalMinVersion is present and current.version < optionalMinVersion:
        # The source just read does not meet the requirement, e.g. replica lag.
        # Can retry within deadline or switch to primary.
        return consistencyNotAvailable()

    # Only populate cache when an appropriate anti-overwrite/race strategy is in place.
    cache.putWithVersionGuard(id, current)
    return current
```

This is **illustrative pseudocode**, not an existing API named `putWithVersionGuard`. When implementing, clarify:

- `authoritativeSource` may be the **primary** or a service guaranteeing sufficiently fresh reads; an eventual replica does not satisfy this by default.
- If the client sends no min-version, returning an unverified cache hit is only suitable for an eventual contract.
- If another writer committed a newer version after the client received v12, read-your-writes only requires **at least v12**, not global linearizability.
- If the cache populates data concurrently, prevent an old loader from overwriting a higher-version entry.
- Per-aggregate versions must increase in a reliable order; do not arbitrarily use timestamps from machines with clock skew as proof of order.

### 9.3. Business Invariants Must Still Be Handled at the Source

`minVersion` reduces the chance a client sees stale data after its write, but does not replace transactions when deciding to deduct inventory, transfer funds, or check permissions. For instance, reading stock "1 left" from the cache and submitting a purchase request can encounter another buyer who just took the last unit. Check-and-update conditions must be executed atomically at the authoritative source.

## 10. Designing Eventual Consistency with Real Convergence Mechanisms

For data permitted to update with delay, a common architecture is:

1. **DB is the authoritative source**; all official writes commit at the DB.
2. **Transactional outbox:** record the change event in the same DB transaction so invalidation intent is not lost if the process crashes right after commit.
3. **Worker/event consumer:** reads the outbox, dispatches events, and invalidates related keys in Redis/Caffeine.
4. **Bounded retry and backoff:** on cache/network errors, keep pending state; do not drop events.
5. **TTL and reconciliation:** have finite expirations, periodic checks, or version comparisons to handle lost messages, consumer lag, and out-of-sync replicas.
6. **Monitoring:** measure `commitToVisibleDelay`, outbox pending age, stale response rate, and the number of un-updated instances.

```mermaid
sequenceDiagram
    participant S as Write Service
    participant DB as DB + Outbox
    participant W as Outbox Worker
    participant R as Redis L2
    participant A as JVM A: Caffeine L1
    participant B as JVM B: Caffeine L1
    S->>DB: Transaction: write v8 + outbox E8
    DB-->>S: Commit succeeded
    W->>DB: Fetch committed E8
    W->>R: Invalidate P42
    W->>A: Send invalidation event
    W->>B: Send invalidation event
    Note over A,B: Must have retry/replay when instance is offline
```

**Outbox does not turn the cache and DB into one atomic transaction.** It keeps sync work from being lost during common failures, yet cache copies still have a convergence window. Workers must handle duplicate messages (**at-least-once**), ordering, and prolonged errors; a Pub/Sub mechanism that stores no history also does not guarantee offline JVMs catch up.

### 10.1. Bounding Staleness with TTL and Invalidation

If the catalog group has a 60-second TTL and invalidation events normally arrive within 2 seconds, most updates may appear quickly. However, **do not infer from TTL that every update is guaranteed visible within 60 seconds**: a loader can read a lagging replica, an old cache entry can be refreshed from a stale source, or multiple tiers can have independent expirations.

To achieve a freshness SLO, you must measure end-to-end and have enforcement/reconciliation mechanisms. For payment data or sensitive access permissions, you may need **source reads, version checks, or fail closed** rather than "waiting for eventual."

### 10.2. Cache Stampede When Invalidating Many Keys

If thousands of keys are invalidated or expire together, subsequent reads can miss concurrently and flood the DB. Mitigations:

- Per-key single-flight / request coalescing within the needed scope.
- Bounding loader concurrency, timeouts, and connection pools.
- TTL jitter to spread out some expiration waves.
- Controlled refresh or selective prewarming for hot key groups.
- Rate limits / circuit breakers when the source lacks capacity.

**Do not relax freshness indefinitely just to dodge a stampede.** Any fallback must obey the data contract.

## 11. Multi-Tier Distributed Caching: Consistency Must Cover the Entire Read Path

Suppose four JVMs hold Caffeine L1, sharing Redis L2:

```text
Client → JVM/L1 Caffeine → L2 Redis → Database
             ↑               ↑
          4 distinct copies  1 logical shared store
```

After the DB commits v8, an event deletes Redis, yet instance B still holds v7 in Caffeine; requests reaching B still hit v7 **without checking Redis**. Even if all L1s are invalidated, another L2 or read replica might not yet see v8.

| Tier | Consistency risk | Control mechanism |
| --- | --- | --- |
| Per-JVM Caffeine L1 | Does not automatically receive another JVM's invalidation | Distributed events, shorter TTL if appropriate, version checks |
| Redis L2 | Stale data awaiting deletion; delayed events; late loader writes | Reliable invalidation, version/fencing, TTL, replay |
| DB read replica | Replication lag | Read primary for strong needs; min-version or session consistency |
| Client/gateway cache | May cache responses outside backend caches | Control HTTP cache headers/ETag, versions, and contracts |

**A goal of "Redis is updated" is not enough.** You must ask: "Which read path does the client use, and from which tiers can it obtain a value?" When strong consistency is required, every tier traversed must comply or be deliberately bypassed.

## 12. Caffeine, Redis, and Spring Cache Do Not Create Strong Consistency Automatically

### 12.1. Caffeine

Caffeine `LoadingCache` can coalesce loading **for the same key within one cache instance** and supports TTL, eviction, and invalidation, yet does not automatically sync with Caffeine on other JVMs. `expireAfterWrite` only governs time-based entry expiration and does not track DB commits.

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView result = products.get("P42");
```

Here `ProductView` and `repository` are application types/variables. `get` is a convenient read path, but a hit can become stale immediately after the source commits a new version. Do not infer from `LoadingCache` that reads linearize with the DB.

### 12.2. Redis

Redis provides server-side atomic commands according to its own semantics, yet **DB commit + Redis DEL/SET + client caches** do not by default form an atomic cross-system transaction.

```redis
SET product:P42 "{\"version\":7,\"price\":100000}" EX 60
GET product:P42
DEL product:P42
```

This snippet illustrates Redis storing a versioned snapshot with a TTL. It **does not prove** the application invalidated after every DB commit; corresponding write paths, events, retries, and version checks are needed.

### 12.3. Spring Cache

`@Cacheable` checks the cache before running a method; `@CacheEvict` removes entries. However, Spring Cache configuration does not automatically merge database transactions, local Caffeine, and Redis into a unified consistency mechanism.

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView read(String id) {
    return repository.loadView(id);
}

@CacheEvict(cacheNames = "products", key = "#id")
public void invalidate(String id) {
    // Illustrates calling invalidation through a Spring proxy.
}
```

Note:

- Know whether the actual `CacheManager` uses Caffeine or Redis, and where TTL and eviction are configured.
- `@CacheEvict` does not automatically guarantee deletion happens **after DB commit**; interactions among cache proxies, transaction interceptors, and advice ordering must be designed and tested.
- Calling an annotated method within **the same bean** under common proxy mode can bypass cache interception via self-invocation.
- `@Cacheable(sync = true)` can coalesce loads for the same key if supported by the provider; it is **not** a distributed lock across JVMs.

If invalidation recovery after a crash is required, consider a durable outbox/event rather than relying solely on a post-commit `@CacheEvict`.

## 13. When Cache or Source Fails: Prioritize Correctness or Availability?

A cache may hold `v7` while the source is already at `v8`; simultaneously, the DB is temporarily unreachable. Two different approaches apply depending on the contract:

| Endpoint | May return stale when source fails? | Reasonable handling |
| --- | --- | --- |
| Public catalog or articles | Possibly, if age limit and content permit | Stale-if-error with a **hard TTL**, mark/measure staleness |
| Recommendations or reference statistics | Often yes | Return latest bounded copy or degraded response |
| Inventory confirmation at checkout | Should not use stale version to decide | Try authoritative source within deadline; if unavailable, reject/defer |
| Sensitive access verification | Usually must not "allow through because cache holds stale entry" | Fail closed or business-approved exception mechanism |
| Money transfer operations | Does not accept stale snapshots for decisions | Rely on controlled transactions at the source |

Do not call it "better availability" if the system returns HTTP 200 while violating business rules. During a network partition, you may have to **sacrifice availability of an operation** to preserve the promised consistency guarantee; less sensitive endpoints can choose a different trade-off.

### 13.1. Stale-If-Error and Stale-While-Revalidate

These two techniques can support availability on eventual reads:

- **Stale-while-revalidate:** temporarily return an approved stale snapshot and refresh in the background.
- **Stale-if-error:** if refresh/load fails, return the prior version while **within the hard limit**.

To do this, the application must design **how stale entries are retained** and track their age/version. Once Redis deletes a key due to TTL expiration, `GET` does not automatically retrieve the old version. A normal cache hit also does not reveal how long the snapshot has diverged from the source without additional metadata or comparison.

## 14. Setting SLOs and Measuring Convergence Time

Stating "eventual consistency is good enough" is untestable. Define targets by **read path, object, and measurement window**.

Illustrative SLO example for a catalog page:

> Under verified load conditions, **99.9% of product changes** are reflected by normal reads within **30 seconds of DB commit**, measured across all serving instances.

When measuring, clearly define the sampling unit: **per update event** or **per read response**, as they produce different ratios. You could have one very slow update that is rarely read, or one stale hot key affecting millions of views.

### 14.1. Consistency Metrics

| Metric | Meaning | Suggested measurement |
| --- | --- | --- |
| `commitToVisibleDelay` | Time from source commit until the API serves the new version across measured read paths | Source timestamp/version and per-instance probes |
| `staleResponseRate` | Fraction of responses returning a version lower than the reference source at measurement time | Compare `servedVersion` with `sourceVersion` on controlled samples |
| `stalenessAge` | Time elapsed since an unreflected update | Record commit time from a trusted source |
| `invalidationDelay` | Delay from commit/event to cache deletion at each tier | Outbox timestamps and consumer metrics |
| `outboxPendingAge` | Age of events still waiting to be processed | Worker/queue dashboards |
| `versionRegression` | A client sees a lower version than previously seen | Session-scoped tracing with monotonically increasing versions |

### 14.2. Accompanying Performance Metrics

| Category | Metrics |
| --- | --- |
| Latency | API p50/p95/p99; hit/miss latency; timeouts |
| Origin load | DB/API QPS, query latency, fan-out, refresh QPS and retries |
| Cache | Hit/miss rate, entry count, expired/evicted keys, loader concurrency |
| Resources | Caffeine heap/GC, Redis memory/network, connection pools |
| Errors | Cache outages, fallbacks, source errors, invalidation failures |

You cannot improve consistency by mass-deleting caches without accounting for origin load. If an API receives **2,000 RPS**, has a **95%** hit rate, and each miss calls the source once:

```text
Before widespread cache deletion:
Origin QPS ≈ 2,000 × (1 − 0.95) = 100

Right after cache is empty, if every request must read the source:
Origin QPS can approach 2,000 before warming up again.
```

In a simple model, the source could receive **20×** as many reads. Single-flight and loader quotas can reduce the actual spike, but concurrent misses and cold starts must be tested.

## 15. Consistency Testing Matrix

A system must test **interleaving** between reads and writes, not just "write once then read once."

| Case | How to reproduce | Guarantee to verify |
| --- | --- | --- |
| Read after successful write | Commit v8, immediately read across multiple instances | Read-your-writes or global guarantee per contract |
| Two clients write sequentially | Write v8, then v9; intentionally reorder events | Cache does not regress v9 → v8 |
| Late loader write | Loader reads v7 then pauses; commit v8 + invalidate; resume loader | Does not bring v7 back past committed bounds |
| Invalidation failure | Redis timeout immediately after DB commit | Retry/outbox or read path preserves consistency |
| Worker crashes after DEL | Kill worker before marking event delivered | Idempotent reprocessing; no lost event |
| JVM misses event | Disconnect one Caffeine L1 subscriber | Replay/TTL/version check achieves convergence |
| Read replica lag | Write v8 on primary, delay replica | Does not treat v7 reload from replica as fresh |
| Cold start and burst | Cold L1/L2 caches, spike RPS | Source does not suffer unbounded stampede |
| Cache server unavailable | Redis timeout/network partition | Strong endpoints do not return wrong data; eventual endpoints follow hard stale policy |
| Critical transaction | Two requests deduct the same inventory concurrently | Source enforces invariant atomically, not relying on cache snapshots |
| Client switches instance | Read v12 on A then read B still holding v11 | Monotonic reads if required by contract |

In tests, record at least `requestId`, `key` (masking sensitive info), `committedVersion`, `servedVersion`, commit timestamp, cache tier hit, consumer lag, and outcome. Do not use HTTP 200 as the sole pass criterion.

### 15.1. Example Post-Write Consistency Test

Suppose a service returns a version on update:

```text
1. POST/PUT updates P42 → response: { version: 8 }
2. GET P42 with minVersion=8 → expect version >= 8 or a defined error
3. Repeat GET across each instance and across differing L1/L2 paths
4. Block invalidation to verify reads do not return v7 when minVersion=8
5. Release event, measure commitToVisibleDelay on eventual read path
6. Intentionally hold a v7 loader across the v8 commit to catch races
```

This is a functional test against your own system's contract. A `minVersion` API is only an example; its semantics must be implemented and clearly defined if used.

## 16. Design Choices by Data Type

| Data type / operation | Contract to consider | Suggested read/write path | Risks to manage |
| --- | --- | --- | --- |
| Product descriptions and images | Eventual + bounded freshness | Cache-aside/read-through, TTL, invalidation | Lost events, stale caches across instances |
| Editorially managed catalog | Read-your-writes for editors; eventual for viewers | Min-version after write; cache for viewers | Session/version propagation |
| Personalized recommendations | Eventual, bounded staleness allowed | Short cache, controlled refresh-ahead | Large size, churn, and refresh failures |
| Display price | Eventual with explicit freshness SLO | Cache + version/invalidation | Divergence from checkout-confirmed price |
| Checkout / payment price | Verify at source at decision step | Transaction/authoritative source read | Do not rely on cached price for decisions |
| Inventory at order placement | Atomic invariant at source | Conditional update or appropriate transaction | Overselling if reading only from cache |
| Sensitive access permissions | Strict freshness/consistency | Source verification or fail closed per policy | Revoked permissions not yet updated in cache |

Using strong consistency only where the business requires it does not mean **removing caching across the entire system**. You can cache eventual display data and use strong read/write paths at **decision points**, optimizing load without sacrificing invariants.

## 17. Common Misconceptions

**Misconception 1: "A 30-second TTL means data can never be more than 30 seconds stale."** Not necessarily. Replica lag, refreshing from a stale source, loader races, and stale policies can extend convergence time. TTL also does not prevent stale data while valid.

**Misconception 2: "Writing DB then DEL Redis is strong consistency."** The two systems do not share a transaction by default; there is a post-commit window, invalidation failures, and late loader writes.

**Misconception 3: "Outbox provides an atomic DB + cache transaction."** Outbox protects sync intent to aid eventual recovery; caches still update after commit.

**Misconception 4: "Read-through is always more consistent than cache-aside."** The main difference is where the loader lives, not the consistency guarantee. Both can return stale snapshots on hits.

**Misconception 5: "Having a version means it's linearizable."** Versions help only when backed by a trusted version source, atomic comparison rules, and a read path checking per the guarantee.

**Misconception 6: "Redis is one shared server, so Caffeine L1s stay synced automatically."** L1 caches inside each JVM are independent; they need events/TTLs/version guards or bypassing.

**Misconception 7: "Eventual consistency means any stale data is acceptable."** Only the data types and delay bounds specified in the contract are valid.

**Misconception 8: "Strong consistency means using read-committed transactions is enough."** DB isolation levels and the full cache/client flow must be evaluated separately; multi-key invariants have their own transaction requirements.

**Misconception 9: "Serving stale on source failure is always good for availability."** For financial decisions and access control, that can be an invalid response; sometimes you must reject to preserve correctness.

## 18. Self-Check Questions

**Question 1.** The DB commits `v8` successfully; Redis still has `v7`. A read request starts after commit, hits Redis, and returns `v7`. Which guarantee does this violate?

*Hint:* Violates linearizability / reading completed writes if the endpoint promised that guarantee; may still be valid under eventual consistency within the allowed window.

**Question 2.** Why does `@CacheEvict` after a DB write not automatically turn the read path into strong consistency?

*Hint:* There is no atomic commit between DB and cache; timeouts, event delays, other instances, and late loader writes still exist.

**Question 3.** A client just wrote `v12` and sends `minVersion=12` when reading back. The cache returns `v11`. What should the service do?

*Hint:* Do not return `v11` under a read-your-writes contract; read a sufficiently fresh source or respond via the defined error/deadline branch.

**Question 4.** A client saw `v12`, and the next request via a different JVM receives `v11`. Which guarantee is violated?

*Hint:* Monotonic reads, if the system committed to non-regressing reads.

**Question 5.** Invalidation event `E9` is processed before `E8`. Why is updating the cache with event payloads without comparing versions dangerous?

*Hint:* The late `v8` event can overwrite `v9`; an atomic version guard or switching to invalidation by design is needed.

**Question 6.** Can an application use eventual caching for the product description page while not using it for inventory deduction?

*Hint:* Yes. Each endpoint has its own consistency contract; inventory decisions require atomic invariants at the source.

**Question 7.** The TTL is 60 seconds, yet the loader always reads from a replica lagging by 2 minutes. Will the system definitely meet an SLO of "updates appear within 60 seconds"?

*Hint:* No. TTL only expires the key; the reloaded value can still be stale if the read source has not converged.

**Question 8.** Redis fails and a stale cached checkout price is still returned with HTTP 200. Is that an availability success?

*Hint:* No, if the contract forbids using stale data at checkout; it must use the authoritative source or reject/defer.

## Key Takeaways

**Strong consistency** requires reads and writes to obey an explicit ordering and guarantee scope; under linearizability-style requirements, a read starting after a successful write must not revert to an older version of the same object. **Eventual consistency** allows cache copies to diverge temporarily, yet requires change propagation, retries, and refresh/reconciliation to actually converge; it does not promise a fixed convergence time on its own. Read-your-writes, monotonic reads, and bounded staleness can be useful intermediate contracts.

In **DATA_CACHING**, Caffeine, Redis, Spring Cache, TTL, eviction, and invalidation are primarily tools for organizing copies and optimizing load—they **do not automatically create consistency guarantees across database–cache–client**. Choose guarantees per operation, keep critical invariants at the authoritative source, use versions and properly scoped coordination where needed, and measure **commit-to-visible delay, stale rate, p95/p99, origin QPS, and resources**. A cache is only truly valuable when it speeds things up without breaking the business contract.
