# Comparing Source and Cache Write Ordering

## 1. Why Does Write Ordering Determine Correctness?

In the **Write Strategies** chapter of the **DATA_CACHING** module, the critical question is not only *whether to read cache or database first*, but also: **when data changes, in what order does the system update the source of truth and the cache, and what happens if one step fails?**

Suppose product `P123`'s price is **100,000 VND** in both the database and Redis. An administrator updates it to **120,000 VND**. There are two intuitive directions:

1. **Write database first:** confirm the new price in the source of truth, then delete or replace the cache entry.
2. **Write cache first:** place the new price in the cache, then update the database.

Without a single atomic transaction spanning both systems, the two operations cannot be assumed to “succeed together or fail together” merely because they sit in the same Java method. Each ordering exposes a distinct **divergence window**.

Lesson objectives:

- Distinguish **source-first**, **cache-first**, **cache-aside invalidation**, **write-through**, **write-around**, and **write-behind**.
- Build timelines clearly marking **commit**, when the cache exposes data, failures between steps, and reader/writer races.
- Choose between **evict** and **put/update** after source changes, while understanding the limits of TTL, versions, and events.
- Apply to **Caffeine**, **Redis**, and **Spring Cache** in single- or multi-instance deployments.
- Propose failure tests and metrics (**latency, source QPS, stale reads, retries, backlog, and capacity**) to validate the strategy.

The overarching goal of DATA_CACHING is reducing latency and data source load while controlling **correctness, freshness, and capacity**. A sound write strategy must state **when data is considered safely persisted**, not merely say “the cache will sync later”.

## 2. Aligning Terminology and Write Contracts

### 2.1. Source of Truth, Cache, and Caller Responses

In this lesson's primary examples:

- **Database** is the *source of truth*: committed database transactions represent effective data.
- **Cache** is a disposable copy that can be deleted, expired, or reloaded from the source; it can be local Caffeine or shared Redis.
- **Writer** handles update commands; **reader** serves reads, usually checking the cache first.
- **ACK/success** is when the API notifies the caller the operation completed. Specify whether ACK refers to **DB commit**, **cache updated**, or merely **write accepted into a queue**.
- **Stale read** is a read returning an older snapshot than permitted by the business contract.
- **Evict/invalidate** deletes or marks a copy invalid; **put/update** writes a new value into the cache.

Do not assume every application uses the database as its source of truth. In write-behind architectures, a durable log/queue may serve as the write-acceptance point while the database is an asynchronously updated materialized view. In that case, **redefine the contract and recovery model**; conclusions based on “DB commit equals success” no longer apply directly.

### 2.2. Properties Often Conflated

| Property | Question to Answer | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Durability** | After ACK, does data survive crashes? | Does not guarantee the cache is fresh |
| **Atomicity** | Which operations commit or roll back together? | DB transactions do not automatically include Redis/Caffeine |
| **Consistency/freshness** | Which version may readers observe after an update? | A short TTL does not create strong consistency |
| **Ordering** | Can two writers updating the same key overwrite out of order? | Network completions arrive in arbitrary order |
| **Availability** | Can cache/DB outages still be served? | Fallbacks can spike source load or serve stale data |
| **Performance** | How do write latency, read latency, and DB QPS change? | High hit ratio does not prove correctness |

A system can **durably write to the DB** while the cache stays temporarily stale; or the cache can return a new price before DB commit and then be forced to roll back. Hence determine the **minimum consistency level** per business operation before picking an order.

## 3. Map of Write Strategies

~~~mermaid
flowchart TD
    W["Update request"] --> C{"Where is the confirmed<br/>durable persistence point?"}
    C -->|"Database is source of truth"| D{"How is cache<br/>updated?"}
    D -->|"Delete entry"| A["DB commit → cache evict<br/>Cache-aside / write-around"]
    D -->|"Replace snapshot"| B["DB commit → cache put<br/>Write-through-like update"]
    C -->|"Durable cache/log accepts writes"| E["Accept write → async DB flush<br/>Write-behind"]
    C -->|"Want cache before DB"| F["Cache put → DB commit<br/>Risks exposing uncommitted data"]
~~~

**Naming note:** *write-through* is typically defined as writing **through a cache layer** that synchronously updates the backing store before reporting success. Internal operation order may be decided by the provider; do not conclude that any “DB then cache” code is automatically write-through. *Write-around* writes to the source without putting the new value into cache immediately, often combined with evicting old entries. *Write-behind/write-back* defers source updates to optimize the write path, safe only under a dedicated durability contract.

| Strategy | Typical Write Path | Expected ACK | Advantages | Primary Risks |
| --- | --- | --- | --- | --- |
| **DB-first + evict** | DB commit → cache invalidate | After commit; contract decides whether to await evict | Simple, avoids building new snapshot immediately; easy lazy load | Cache stale before evict; old miss can refill after evict; evict failure |
| **DB-first + put** | DB commit → build new snapshot → cache put | After commit; may await put | Reduces post-update misses, suits hot data | Cache put can fail or regress versions |
| **Cache-first + DB** | Cache put → DB commit | Even if ACK waits for DB commit, dirty cache window exists pre-commit | Readers can see new price early | DB rollback leaves unaccepted price in cache |
| **Write-through** | Write call through cache/store adapter, synchronously updating backing store | After synchronous write contract succeeds | Centralizes read/write logic, can boost cache hits | Partial failures and cross-system transaction limits remain |
| **Write-around** | DB commit → invalidate/bypass cache | Per DB commit and invalidation requirement | Avoids caching rarely re-read write data | First read after write misses; invalidation must be accurate |
| **Write-behind** | Cache/queue accepts write → flush to source later | May ACK before DB commit | Low write latency, coalescing/batch writes | Lost writes if buffer non-durable; out-of-order, backlog, crash, replay |

## 4. Write Source First, Delete Cache Afterward: Common Choice for Cache-Aside

### 4.1. Basic Sequence

~~~mermaid
sequenceDiagram
    participant W as Write API
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: UPDATE product price
    D-->>W: COMMIT succeeded
    Note over D,C: Window where cache still holds old price
    R->>C: GET product
    C-->>R: Old price if not yet evicted
    W->>C: EVICT product key
    C-->>W: Acknowledge evict
    R->>C: GET product
    C-->>R: Miss
    R->>D: Load committed snapshot
    D-->>R: New price
    R->>C: Put new snapshot
~~~

DB commit is the critical boundary: **only after a successful commit** is the business update considered saved. Cache eviction signals that the old copy is no longer trustworthy. Requests arriving between commit and evict can still read the old price; this window depends on invalidation speed and read policy.

### 4.2. Failure Points

| Failure Point | DB State | Cache State | Handling |
| --- | --- | --- | --- |
| DB fails to commit | Old price | Usually old price | Do not evict as a *successful update*; return error, retry transaction per business rules |
| DB commits, process crashes before evict | New price | May still hold old price | Durable event/outbox or bounded stale TTL; recognize the gap |
| DB commits, evict command times out | New price | Unknown whether key deleted | Idempotent evict, bounded retries, observe errors; never assume timeout = unexecuted |
| DB commits, evict succeeds | New price | Miss until next load | Readers load fresh copy absent other races |
| After evict, many readers miss together | New price | Concurrent loaders | Single-flight, concurrency limits, stampede protection |

If the API returns HTTP 200 right after DB commit, the cache can be stale briefly. If the API waits for evict acknowledgement before returning, write latency rises and it still **does not eliminate all races**, since a missing reader may have started before commit. Never advertise “strictly consistent read-after-write” merely because evict precedes ACK.

### 4.3. Why Is Evict Often Easier to Control Than Updating Values?

When a row changes, different caches may store:

- Product detail copy.
- Product lists under multiple filters.
- Promotional prices by tenant, customer tier, and locale.
- Aggregate statistics, search results, or group info.

To **put/update every cache**, you must recompute every snapshot shape, which can be expensive and makes identifying all affected keys hard. Evicting the right key set and lazy-loading on request is usually easier. Still, if list/aggregation keys go uninvalidated, evicting only product details leaves stale data elsewhere.

## 5. Write Source First, Put Cache Afterward: Benefits and Version Regression Risk

Sequence:

~~~text
1. Validate and write database inside transaction.
2. Wait for successful DB commit.
3. Build committed snapshot.
4. PUT/SET cache under canonical key with TTL.
5. Return result per API contract.
~~~

Benefit: reads arriving after a successful put can hit immediately, reducing DB re-reads. Fits **a few hot keys with unambiguous results**, such as small config objects or product snapshots where the writer already possesses full fresh data.

The major risk is **two writers completing cache puts in a different order than DB commits**:

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant C as Cache
    A->>D: Commit revision 11
    B->>D: Commit revision 12
    B->>C: SET value(rev=12)
    C-->>B: OK
    A->>C: SET value(rev=11) arrives late
    C-->>A: OK
    Note over C: Cache regresses to rev=11
~~~

DB is at revision 12, yet cache reverts to revision 11. **Writing the database first does not guarantee cache puts apply in commit order.**

Mitigations:

1. **Carry source-of-truth revision/version** in the snapshot.
2. When writing cache, replace only if incoming revision is newer (or equal per contract) via an **atomic comparison at the cache layer**, or use versioned cache keys with a safely managed version pointer.
3. If ordering cannot be guaranteed, prefer **evict** over put on write and reload on demand.
4. Avoid putting from an edited DTO **not yet confirmed by the DB**; the DB may generate values, triggers, revisions, or rounding that differ from committed state.

In Redis, running `GET` and `SET` separately to check revision **is not atomic** under concurrent writers; you need a conditional script in Redis or suitable optimistic transaction. Never assume an atomic Lua script on Redis commits jointly with the database.

## 6. Write Cache First, Source Afterward: Uncommitted Data Window

Simple sequence:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant C as Cache
    participant R as Reader
    participant D as Database
    W->>C: SET price=120000
    C-->>W: OK
    R->>C: GET price
    C-->>R: 120000 (uncommitted)
    W->>D: UPDATE price=120000
    D-->>W: ROLLBACK / error
    Note over C,D: DB remains 100000; cache exposed 120000
~~~

Risks:

- Readers observe a price **not confirmed by transaction**.
- DB write fails after cache changed, diverging from the source of truth.
- “Deleting cache to roll back” after DB failure cannot recall prices already served to earlier readers.
- If another request reads the old DB price and puts it back before writer commits, two values can alternate.
- A cache outage before write can cause an otherwise completable DB operation to be rejected without a clear fallback.

**For data anchored on committed DB state**, never pick direct cache-first merely to shave write latency. Some architectures adopt write-behind, requiring a **durable intake system handling replay and ordering**; that is a different contract, not a plain Redis SET followed by hoping the DB update succeeds.

### When Might “Cache First” Be Considered?

In event, telemetry, or clickstream ingestion, data may enter a **durable append-only log/queue**, ACK once the log confirms durability, and flush asynchronously to analytical storage. The trustworthy recovery source is the log, not an evictable cache. You must have:

- Appropriate durability and replica/ack policies.
- Idempotency on retries and replays; per-entity/key ordering defined.
- Backlog limits, dead-letter/recovery, lag monitoring.
- Handling for whether readers must see data immediately or tolerate eventual consistency.
- Recovery procedures for prolonged consumer/DB outages.

Do not mistake `SET EX 120` on an ordinary Redis cache for a durable write log guaranteeing zero data loss.

## 7. Placing Write-Through, Write-Around, and Write-Behind in Context

### 7.1. Write-Through

Write-through is a model where the app writes **through a cache/adapter component**, and the adapter synchronously writes the backing store per contract before completing the request. The goal is centralizing persistence rules in one place, such as a loader/writer or persistence adapter.

~~~text
Application --> Write-through adapter --> Backing store
                    |
                    +---- Cache update/invalidate per policy
~~~

Verify from the **specific implementation**:

1. Does the adapter write database first or cache first?
2. At what point is ACK returned?
3. If one store succeeds and the other fails, how do retry/rollback work?
4. Is a multi-resource atomic transaction supported, or just sequential calls?
5. Are reader–writer races and version ordering resolved?

Write-through encapsulates logic yet **does not create an atomic transaction across database and Redis**. For example, Spring Cache `@CachePut` only ensures the framework requests a cache update from the method return value; it does not provide a globally atomic, durable write-through store.

### 7.2. Write-Around

Write-around goes straight to the backing store and **does not immediately cache newly written values**. If old entries exist, invalidation runs per contract. On subsequent read requests, misses load the cache.

Makes sense for **write-heavy, rarely re-read** data, avoiding filling the cache with keys unlikely to be used. Trade-off is the first read after update misses, and incomplete invalidation causes staleness.

### 7.3. Write-Behind / Write-Back

Write-behind writes to a buffer/cache or log first, then flushes to the source later, optionally batching/coalescing updates. Advantage is lower write latency and fewer source writes. In return, the system must manage:

- **Durable queue/log** before ACK, if zero data loss is required.
- **Flush lag** and backlog bounds under SLOs.
- **Order per key**, preventing old updates from writing after newer ones.
- **Idempotency** so retries do not duplicate transactions.
- **Backpressure** when source is slow; never allow unbounded queue memory.
- **Crash recovery** and tracking divergence between buffer and source.

Business updates with strict invariants—transfers, stock deductions, or permission grants—should not be converted to write-behind merely for latency; data-architecture correctness must be proven.

## 8. Four Important Races Between Reader and Writer

### 8.1. Race A: Post-Evict, a Stale Reader Refills the Cache

This is the classic pitfall of “DB commit then evict” with cache-aside readers:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET key, miss
    R->>D: SELECT before commit → rev 10
    W->>D: UPDATE + commit rev 11
    W->>C: DEL key
    C-->>W: OK
    D-->>R: Snapshot rev 10
    R->>C: SET key=rev10 (arrives after DEL)
    Note over C: Old copy returns to cache
~~~

This happens **even when evicting after commit**. Mitigations per consistency tier:

- Store source revision/version in cache values and **check atomically** on publish so old copies cannot replace newer ones; if a key was fully deleted, comparing against a missing entry is **still insufficient** to know the latest DB revision—an epoch/token/extra guard is needed.
- Use keys embedding the source version obtained from a reliable version pointer; avoid accessing old namespaces past allowed bounds.
- Maintain a separate generation/invalidation token checked before/after reading and before putting, with appropriate change detection.
- When requiring **strong read-after-write**, read the source of truth at critical points or use tighter coordination than cache-aside.
- Use short TTLs to **bound** stale duration when business rules allow; TTL does not eliminate the race.

### 8.2. Race B: Older Writer Puts After Newer Writer

Writer A commits revision 11 and stalls before cache put; B commits revision 12 and finishes put; A completes put 11 afterward. This is **version regression**; use conditional writes or controlled eviction. Plain `SET` ignores revision numbers; last arrival wins regardless of DB commit order.

### 8.3. Race C: Mistakenly Evicting Data of an Uncommitted Transaction

Suppose an application method triggers `@CacheEvict` before the transaction commits. A reader misses and loads the old price while DB is uncommitted, then the writer commits with no second evict. Cache retains the old price until TTL.

Key lesson: **do not delete too early while assuming it ran post-commit**. Verify real transaction boundaries, advisor/proxy ordering, and post-commit events rather than judging solely by line order inside a method.

### 8.4. Race D: Invalidation Fails to Reach All Tiers

System topology:

~~~text
L1: Caffeine in each API instance
L2: Shared Redis
DB: source of truth
~~~

Writer evicts Redis, yet one Caffeine instance still holds the old copy. Requests hitting that instance **hit L1 and never query Redis**. Redis `DEL` does not automatically signal every JVM. For fast multi-node propagation, design L1 invalidation (events, versioned keys, short TTLs, or other mechanisms) and account for delayed/dropped events.

## 9. Spring Boot: Placing Invalidation After Commit

The example below shows how to avoid evicting an entry **before DB commit**. Repository/entity types and key builders are assumed present in the application.

~~~java
record ProductChanged(String tenantId, String productId) {}

@Service
class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    ProductWriteService(
        ProductRepository repository,
        ApplicationEventPublisher publisher
    ) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity p = repository
            .findByTenantAndId(tenantId, productId)
            .orElseThrow();
        p.changePrice(newPrice);

        // Emit event inside transaction;
        // listener below processes only if transaction commits.
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged change) {
        Cache cache = cacheManager.getCache("productSnapshots");
        if (cache != null) {
            cache.evict(
                "v3:tenant:" + change.tenantId()
                + ":product:" + change.productId()
            );
        }
    }
}
~~~

This illustrative snippet assumes Spring Framework transaction management, caching, and JPA/repositories are configured; imports are omitted. It assumes entity writes are managed and committed at the `@Transactional` boundary via Spring proxy. Ensure the same key-building logic is used in `@Cacheable` and the invalidator, with fully normalized keys.

**Exact semantics:**

- `@TransactionalEventListener(AFTER_COMMIT)` processes only for committed transactions (under default settings, without an active transaction the listener does not run).
- The `evict` call runs **after DB commit** in the normal event path.
- If the JVM crashes post-commit before eviction, or the listener fails, the invalidation can **be lost**. In-process events **are not a durable queue**.
- This listener evicts only caches visible via the **current instance's** `CacheManager`. With local Caffeine, it does not clear other instances; with Redis, it deletes the Redis entry for that key without clearing remaining Caffeine L1 caches.
- Concurrent reads can still cause **stale refills** as noted earlier. This pattern improves ordering without making the system strongly consistent.

### Why Be Cautious with `@CacheEvict` and `@Transactional` on the Same Method?

~~~java
@Transactional
@CacheEvict(cacheNames = "productSnapshots", key = "#productId")
public void changePrice(String productId, BigDecimal price) {
    repository.updatePrice(productId, price);
}
~~~

This looks like “write DB then delete cache”, yet actual transaction/cache interceptor ordering and commit timing may not match code appearance. Never assume placing annotations on a method automatically guarantees post-commit eviction. **Verify advisor ordering in the real application**, or use an explicit after-commit mechanism. Also, a key containing only `productId` can be wrong if data varies by tenant/locale.

### When You Must Guarantee Invalidations Are Not Lost

A common approach is **transactional outbox**:

1. Within the **same DB transaction**, update the product and insert an outbox event with event ID, entity ID, revision, and change type.
2. After commit, a worker or CDC reads the outbox and dispatches invalidation events to the distribution system.
3. Consumers process idempotently with retry/backoff and dead-letter/backlog monitoring; each consumer evicts the cache tiers it owns.
4. Mark/purge outbox rows once processed per delivery policy, preventing lost events on crashes.

An outbox closes the **event-loss gap between DB commit and publish**, yet events can still duplicate or arrive late; handle idempotency and ordering. It still does not prove strictly consistent reads immediately post-commit, especially across distributed networks and stale L1 caches.

## 10. Comparing Caffeine, Redis, and Spring Cache on the Write Path

| Topic | Caffeine (local JVM) | Redis (shared/network) | Spring Cache |
| --- | --- | --- | --- |
| Update scope | Current instance cache only | Multiple apps accessing same deployment/key | Provider determines scope |
| `put` | Replaces reference/value in JVM; very fast | Writes bytes/value over network; requires defined serialization | `Cache.put` delegates to provider |
| `evict` | Removes local entry | `DEL`/Redis entry deletion mechanism | `@CacheEvict`/`Cache.evict` delegates to provider |
| Atomicity | Per-entry operations per API guaranteed within one JVM | Single commands atomic on Redis; scripts can coordinate multi-keys where Redis allows | Adds no multi-resource DB transaction |
| Failure | JVM crash loses local copy | Timeouts, network partitions, failovers, partial visibility | Depends on provider and error handler |
| Multi-node sync | Not built in | Shared state, though client L1s remain local | Adds no built-in L1 fanout |
| Retaining stale data | Per-instance TTL/eviction | Redis TTL and maxmemory eviction | Must configure caches/TTLs properly |
| Measurement | Per-instance hit/miss/eviction | Redis metrics, network, memory/eviction | Instrument methods and providers |

### A Two-Tier Cache Requires Two Distinct Flows

**Read path:** `Caffeine L1 → Redis L2 → Database` on misses, refilling backward per TTL policy.

**Write path:** `DB commit → invalidate Redis and affected Caffeine L1s` (or publish new version). Deleting Redis without handling L1 leaves requests reading stale data from L1.

Additionally, if L1 TTL is 15 seconds and L2 TTL is 120 seconds, L1 loading a Redis value near L2 expiration can prolong serving an older snapshot. To enforce hard freshness bounds, consider propagating absolute expiration or revisions across tiers rather than mechanically resetting full TTLs.

### Do Not Mistake Redis Transactions for DB Transactions

`MULTI/EXEC`, Lua scripts, or Redis optimistic transaction APIs are useful for updating **state inside Redis** under a rule. They do not bind to PostgreSQL/MySQL commits. A rolled-back DB transaction does not automatically roll back an already-succeeded `SET` in Redis. High-consistency dual updates require explicit coordination architecture or avoiding dependence on two copies committing together.

## 11. Choosing a Strategy by Data Type and Consistency Level

| Data Group | Suggested Strategy | Mandatory Controls |
| --- | --- | --- |
| Product catalog, read-heavy categories | DB-first + evict; hot keys can refresh/put post-commit | Tenant/locale cache keys, stale refills, events to L1s |
| Versioned app configuration | DB/store-first + publish new versioned snapshot | Version ordering, multi-node rollout, fallback on delayed events |
| Personalized pricing | DB-first + invalidate variants, or read source at decision points | Authorization, customer-specific pricing, avoid leaking shared cache |
| Shopping cart (not final transaction source) | Can cache within freshness allowance, appropriate write-through mechanism | Sessions, durability, and loss on cache failures |
| Clickstream, telemetry | Durable log + controlled asynchronous persistence | ACK semantics, backlog, replay, idempotency |
| Actual inventory, balances, transfers | Source-of-truth transactions; cache display-only if allowed | Never authorize stock deduction or transfers using stale snapshots |
| Expensive analytical stats | DB/event-first then versioned evict/refresh | Multi-key dependencies, recomputation latency, stale budget |

**Decision point:** how long may readers see stale data? If **zero staleness is allowed** at transaction execution, asynchronous cache-aside may not fit. Cache can still power display screens, while commit-time validation must rely on the source of truth's transactional guarantees.

## 12. Failure Matrix: Same Key, Two Write Orders

Suppose initial state is DB = 10, cache = 10. Writer wants to update to 11.

| Event | DB-first → evict | Cache-first → DB |
| --- | --- | --- |
| First step succeeds | DB = 11; cache may = 10 | Cache = 11; DB = 10 |
| Reader arrives between steps | May get **10** (stale) | May get **uncommitted 11** |
| Second step fails | DB = 11; cache stale until recovery/TTL | Cache = 11 while DB = 10, requires compensation yet already exposed data |
| Crash after first step | Lost invalidation without durable event | Cache may hold unpersisted write; recoverability depends on architecture |
| Concurrent writer on same key | Risk of stale refill, out-of-order events | Risk of dirty writes, lost updates, out-of-order writes |
| Recovery path | Retry evict; event/outbox; versioning; bounded TTL | Rollback/compensation cannot recall read data; needs durable write protocol if valid |

This table does not replace business transaction requirements. It illustrates that the two orders produce **two very different failure modes**. When the DB is the source of truth, letting users briefly read an old price within a stale budget is usually easier to control than letting the cache publish an uncommitted new price; yet even DB-first requires handling races and failures.

## 13. How Data Design, Keys, TTL, Eviction, and Stampedes Connect

### 13.1. Cache Keys Must Carry Proper Scope

Example:

~~~text
product-snapshot:v3:tenant:42:locale:vi-VN:id:P123
~~~

If price also depends on currency, customer tier, or role, the key must include that effective factor or an equivalent partitioning/invalidation mechanism must exist. Writers must know **which keys** are affected by a change to evict accurately; evicting `product:P123` is futile if reads use a different key format.

In Spring Cache, `@Cacheable` and `@CacheEvict` must share **the exact same key rule**. Build a shared `KeyGenerator` or normalizing key function to prevent mismatches in parameter ordering, types, and defaults.

### 13.2. Immutable Snapshots Reduce Write-Path Bugs

Caffeine typically retains references to Java objects. If a writer mutates a mutable DTO already stored in L1, readers can observe half-edited state even without a `put`. Prefer:

- Caching **immutable snapshots**; construct a new instance from committed data.
- Replacing the whole snapshot or evicting the entry rather than mutating multiple fields in place.
- Never directly caching managed JPA entities or objects with shared mutable lists/maps.
- With Redis, serialization usually separates heap objects from stored bytes, yet does not replace schema, TTL, or invalidation contracts.

### 13.3. TTL Is a Last-Resort Bound, Not an Update Mechanism

If invalidation is lost after DB commit, TTL can eventually expire the entry. However, **exact expiration is not guaranteed** across multiple tiers and repopulations unless absolute expiration is defined and loading paths are controlled. Too short a TTL increases misses and source QPS; too long a TTL prolongs staleness.

Capacity **eviction** differs from TTL **expiration**; even hot keys can be evicted early. When many keys are invalidated together, prepare for **cache stampedes**: single-flight per key, bounded concurrency, TTL jitter aligned with stale tolerance, timeouts, and backpressure.

### 13.4. Idempotency for Retries

If an evict command times out, retrying `DEL` on the same key is safe for an entry's final presence since repeated deletions yield absence. Yet if a **fresh copy** loaded during the retry, a late evict deletes the fresh copy and raises misses; that does not corrupt the DB, though it adds source load. If the operation is a **put**, retrying an old-revision snapshot can overwrite a newer revision; version checks or ordering constraints are needed.

For DB writes, retries must also respect business semantics: `setPrice(120000)` differs from `incrementBalance(20000)`; repeating additions doubles effects without idempotency keys and transaction constraints.

## 14. Designing Fault Injection Tests and Ordering Verification

Unit testing merely that `cache.evict` was invoked is insufficient. Verify **what readers actually observe** under network delays, transaction rollbacks, and concurrent writers.

### 14.1. Minimum Test Suite

| Test | Setup | Expectation to Verify |
| --- | --- | --- |
| DB rollback | Force transaction failure after editing entity | Cache never publishes uncommitted price; no success ACK |
| Crash after commit | Commit without executing evict | Outbox/retry or staleness bound per contract |
| Evict timeout | Drop Redis connection after DB commit | Clear ACK state; never silently assume cache is fresh |
| Stale refill | Reader loads rev10 pre-commit, puts after rev11 evict | Detects rev10 return; applies version/conditional guard |
| Two out-of-order writers | Commit A rev11, B rev12, delay A's cache put | Cache never regresses to rev11 if contract requires monotonic version |
| Multi-node Caffeine | Evict Redis and one L1, keep another node's L1 | Detects stale L1; fanout or TTL meets requirements |
| Redis down | GET/SET/DEL timeouts | Fallback/timeouts avoid DB overload; write path behaves properly |
| Mass invalidation | Evict many hot keys concurrently | Single-flight, QPS budget, p99, and stampede controlled |
| Rolling deployment | Two key/value schema versions serving concurrently | Avoid misusing old values; version/cleanup strategy works |
| Write-behind backlog | Pause consumer and replay | Zero loss of ACKed writes, no duplicates, per-key ordering preserved |

### 14.2. Stale-Refill Race Test Pseudocode

~~~java
// Sketch of orchestration using latches/fake dependencies.
// Not a standalone runnable JUnit test.
CountDownLatch readerLoadedOld = new CountDownLatch(1);
CountDownLatch allowReaderPut = new CountDownLatch(1);

// Reader: cache miss, reads snapshot rev 10.
ProductSnapshot old = db.readBeforeCommit();
readerLoadedOld.countDown();
allowReaderPut.await();
cache.put(key, old);

// Second test thread: wait until reader loaded old price.
readerLoadedOld.await();
db.commitRevision11();
cache.evict(key);
allowReaderPut.countDown(); // Let reader write rev 10 after evict.

// Assert per contract: rev 10 is no longer served
// if business requires monotonic/read-after-write.
~~~

Under plain cache-aside, the final assertion **may fail**, which is an important finding: it proves the current mechanism does not uphold a strong consistency contract. Never “fix the test” by adding random sleeps; add revisions/tokens or adjust the read contract.

### 14.3. Mandatory Metrics to Track

| Metric | Question It Helps Answer |
| --- | --- |
| Write latency p50/p95/p99, split by DB commit and cache step | Which write order slows down the API? |
| Cache invalidation success/failure/lag | How long after commit are old copies invalidated? |
| Stale read rate and age/revision lag | At what rate/lag do readers observe stale copies? |
| Cache hit/miss by L1/L2 | Does write-path change add misses or Redis load? |
| Database QPS, CPU, lock wait, error rate | Do mass evicts or fallbacks overload the source? |
| Cache write error, timeout, retry, out-of-order/version reject | Are late or failed cache updates occurring? |
| Outbox backlog, retry count, event age, dead-letter | Could invalidations be delayed or lost? |
| Caffeine heap/GC, Redis memory/eviction, key count | Do writes fill the cache or cause churn evictions? |
| Write-behind flush lag, duplicate/replay, durability alert | Are ACKed writes truly durable and ordered? |

If a DB-first + evict strategy raises DB QPS from 2,000 to 8,000 after bulk updates, even with better correctness the system may overload. Consider batched invalidation, reload throttling, controlled prewarming, and better dependent-key grouping while meeting business freshness.

## 15. Three Strategy Selection Scenarios

### Scenario A: Infrequently Updated Product Prices, Continuous Reads

**Context:** product price in database is source of truth; API reads heavily via Redis and Caffeine; brief display lag is acceptable, yet orders must check effective price.

**Starting approach:** DB commit → write invalidation outbox → consumer evicts related Redis/L1; readers lazy-load immutable snapshots. For select extremely hot keys, proactively refresh post-commit using revisions to prevent out-of-order puts.

**Verification:** p95 stale duration, invalidation lag, Redis/Caffeine hit rates, DB QPS during bulk price changes, and checkout correctness.

### Scenario B: Configuration Table Changing Once Daily

**Context:** small key set; all instances need the identical config version to serve requests. Putting mutable individual fields into local caches easily creates mixed old/new states.

**Approach:** save new config version in source, validate fully, then publish a versioned **immutable snapshot**. Each instance swaps snapshots monotonically by version; if a new revision is missed, use appropriate check/health mechanisms. For strict consistency points, consider readiness gates or reading the versioned source.

**Verification:** share of instances holding the new revision, rollout lag, event failures, out-of-order revision handling, and request latency.

### Scenario C: Very High-Throughput Event Ingestion

**Context:** hundreds of thousands of clicks/events per minute; exporting to analytical storage can lag a few seconds, yet ACKed events must never be lost.

**Approach:** ingest events into a key-partitioned durable log, ACK once durability policy is satisfied, and have consumers batch-write to analytical storage idempotently. Cache serves only read-side aggregations, invalidated/refreshed by aggregate version.

**Verification:** log append latency, backlog/consumer lag, duplicate/replay counts, flush time, post-crash data loss, and aggregate query latency. This is a durable write pipeline architecture; never substitute an uncontrolled volatile cache.

## 16. Practice Exercise: Choosing Write Ordering for a Product Service

A Spring Boot system has 8 API instances, each with a Caffeine L1 TTL of 20 seconds; all share a Redis L2 TTL of 180 seconds. PostgreSQL is the source of truth. Endpoints:

~~~http
GET /products/{id}
PATCH /products/{id}/price
POST /orders
~~~

Suppose an admin updates product `P123`'s price from 100,000 to 120,000, hot products receive 5,000 RPS of reads, and two admins can edit prices concurrently.

### Requirements

1. **Draw three sequence diagrams:** DB → evict; DB → put; cache → DB. Mark DB commit, ACK, when readers see old/new prices, and failure windows.
2. **Choose a strategy** for the price-change endpoint. Explain how it meets allowed staleness; note when invalidation runs and which cache keys depend on price.
3. **Design multi-tier invalidation:** Redis and all 8 Caffeine instances, event delivery, retries, delayed/lost event handling, and fallback TTLs.
4. **Handle races:** reader loads rev10 pre-commit then puts after rev11 evict; writer A puts rev11 after writer B puts rev12.
5. **Separate display from transactions:** detail page may lag within contract; `POST /orders` must verify price, inventory, and payment conditions against the source of truth under transaction rules.
6. **Design fault tests:** Redis down, DB rollback, crash after commit, reordered events, and 100 concurrent requests after mass invalidation.
7. **Define operational criteria:** write p95, stale-read budget, invalidation lag, L1/L2 hit ratio, DB QPS, version mismatches, Redis evictions, and memory.

### Solution Hints

When prioritizing database correctness, a sound starting choice is **DB commit first, post-commit invalidation**. Across multiple instances, reliable events and local cache handling are required; for stricter data, add revision checks or direct source reads at transactional points. `@TransactionalEventListener` helps ordering within one instance, whereas an **outbox** is needed when post-commit invalidations must survive crashes. Never serve a new price from cache before the DB accepts it.

### Self-Check Questions

1. Does writing DB first and evicting afterward guarantee no reader still sees the old price after commit? Why?
2. Writing Redis before DB exposes what data to users if the DB rolls back?
3. Why can two `SET` commands on the same key from two writers cause cache revision regression even though both committed to DB successfully?
4. Does Spring Cache's `@CachePut` mean an atomic write-through between PostgreSQL and Redis?
5. When Redis was cleared yet one Caffeine L1 still hits, does the reader query the DB?
6. Why does a transactional outbox reduce lost-event risk yet still require handling duplicate, delayed, and out-of-order events?
7. If the business allows 30 seconds of staleness, which metrics reveal whether TTL/invalidation policies actually comply?

**Completion criteria:** you can pinpoint the **exact commit point and cache publication point** on each timeline, predict state on mid-step failures, spot reader–writer races, design invalidation/versioning for the target consistency level, and prove effectiveness using latency, source load, and stale rate. That forms the foundation for building reliable write strategies with **Caffeine, Redis, and Spring Cache** in the **DATA_CACHING** module.
