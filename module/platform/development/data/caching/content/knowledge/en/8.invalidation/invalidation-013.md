# Understanding the Limits of Delayed Double Delete

## 1. The Problem: Cache Deleted Yet Stale Data Returns

In the **DATA_CACHING** module, caches reduce latency and load on the authoritative data source. In return, applications must control when a copy is no longer valid. With **cache-aside**, readers check Caffeine or Redis; on a miss, they query the authoritative source and load the result into cache. Writers update the authoritative source and then invalidate affected keys.

A subtle bug occurs when reads and writes run concurrently: **a read can fetch an old version from the authoritative source before a write, yet store that version into cache after the writer deleted the key**. The old copy thus revives in the cache, even though the order "write source then delete cache" looks right.

**Delayed double delete** mitigates the probability or duration of a reloaded stale copy surviving. Instead of deleting the key once, the system deletes it a second time after a wait interval **Δ**. However, that second deletion is not an atomic transaction with the authoritative source, and **does not by itself guarantee strong consistency**.

Running example: product **42** in tenant **t7** costs **100,000 VND** at version **v1**. An admin updates it to **120,000 VND**, version **v2**. The cache uses key `product:t7:42` with a 120-second TTL. A read occurs concurrently with the update.

| Component | Role in Example |
| --- | --- |
| Reader R | Returns product price to callers; on cache miss, loads from DB |
| Writer W | Updates price in an authoritative-source transaction |
| Cache C | Holds product copy; may be Redis or Caffeine |
| Authoritative Source D | Database or service owning product pricing |
| Delay Δ | Time from first deletion until attempting second deletion |

The goal of this lesson is to **pinpoint exactly where double delete helps, where it fails, and when to choose a different consistency mechanism**.

## 2. Understanding the Two Variants Commonly Called Double Delete

Literature and real systems use "double delete" for **two distinct orderings**. Never overlook the ordering because each guards different race windows.

### 2.1. Delete Before Write, Then Delete Again

~~~text
DEL cache[key]               // D1: delete before
BEGIN TRANSACTION
UPDATE authoritative source to v2
COMMIT
wait Δ
DEL cache[key]               // D2: compensating delete
~~~

After **D1**, a reader can miss, read **v1** while the write transaction is uncommitted, and write **v1** back to cache. **D2** aims to clean that copy after enough time for old reads to finish.

Drawback: deleting before commit widens a miss window that can reload stale data; if the transaction fails, the initial delete already wiped a valid cache entry with no source change.

### 2.2. Commit Authoritative Source First, Delete Immediately, Then Delete Again

~~~text
BEGIN TRANSACTION
UPDATE authoritative source to v2
COMMIT
DEL cache[key]               // D1: immediate post-commit delete
wait Δ
DEL cache[key]               // D2: compensating delete
~~~

This variant is commonly considered when an app already follows **write source first, then invalidate cache**. **D1** removes the existing stale copy; **D2** tries to clear a copy that an in-flight read wrote back after D1.

**Naming note:** "delete → write → delete" and "write → delete → delete" are not completely equivalent; always specify exact ordering in designs, logs, and reviews. Subsequent sections use **commit → D1 → D2** as the primary example while pointing out limits that apply to the other variant as well.

### 2.3. What Not to Do

Do not implement "delayed" by **blocking the writer's HTTP request thread for Δ seconds** before returning a response. That ties up threads/connections, inflates write latency, and still fails to guarantee the final delete runs if the process is killed. In real designs, D2 should be dispatched via bounded async tasks with proper failure handling; when reliability is required, use **durable** scheduling.

## 3. Baseline Race: One Post-Commit Delete Is Still Not Enough

Suppose the cache initially misses; reader R is fetching v1. Meanwhile, W writes v2 and deletes the cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Reader R
    participant C as Cache C
    participant D as Source D
    participant W as Writer W
    R->>C: GET product:t7:42
    C-->>R: MISS
    R->>D: SELECT product 42
    D-->>R: v1
    Note over R: R is processing v1, has not SET cache yet
    W->>D: UPDATE price to v2
    D-->>W: COMMIT v2
    W->>C: DEL key (D1)
    C-->>W: Deleted / absent
    R->>C: SET key = v1, TTL = 120s
    Note over C: Cache holds v1 even though source is already v2
~~~

What matters is **completion order**, not just start order:

| Step | Action | Source | Cache |
| --- | --- | --- | --- |
| T1 | R misses, reads and receives v1 | v1 | Absent |
| T2 | W writes and COMMITs v2 | **v2** | Absent |
| T3 | W executes DEL D1 | v2 | Absent |
| T4 | R finishes slowly and SETs v1 | v2 | **v1 (wrong timing)** |
| T5 | Another request reads cache | v2 | HIT v1 |

This is **stale cache resurrection**: an old copy revives **after invalidation**. A 120-second TTL cannot make T5 read v2 immediately; it only provides fallback expiration counted from when R wrote v1 back.

Do not confuse this with "DB committed v2 while cache key v1 already existed until D1 ran." That is the transient consistency gap between commit and delete. The race examined here is worse because **even after deletion succeeds, the old key can be repopulated**.

## 4. How Much Can the Second Delete Solve?

Suppose W executes D1 at T3 and schedules D2 at **T3 + Δ**. If R writes v1 into cache **after D1 but before D2**, and D2 runs cleanly on the right cache/key, D2 deletes that resurrected stale copy.

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Reader R
    participant C as Cache C
    participant D as Source D
    participant W as Writer W
    R->>D: Read data before write
    D-->>R: v1
    W->>D: Update and COMMIT v2
    D-->>W: Success
    W->>C: DEL key (D1)
    Note over W: Schedule D2 after Δ
    R->>C: SET key = v1
    Note over C: Stale copy exists briefly
    W->>C: DEL key (D2)
    Note over C: Reloaded v1 key is deleted
    C-->>W: D2 completes
~~~

In this trace, D2 **shortens how long v1 survives**. Requests arriving between R's `SET v1` and D2's completion can still HIT v1. After D2, new requests miss and can read v2 if the read source serves the new version.

In other words, delayed double delete can **narrow the stale-data window** in some scenarios, yet cannot eliminate that window entirely.

### D2 Does Not Inspect Data Versions

A standard key-delete command does not know whether the cache holds **v1** or **v2**. If another request already populated **v2** before D2 runs, D2 still deletes the **valid v2** entry. This is primarily a **hit-rate and origin-load cost** rather than a stale-data bug directly, yet becomes significant for hot keys or frequent concurrent writes.

## 5. Decisive Counterexample: R Writes Stale Data Even After the Second Delete

Nothing guarantees every old read completes within Δ. A request can stall on the database, thread queues, GC pauses, networking, or serialization. Even after both D1 and D2 succeed, R can still `SET v1` **after D2**.

~~~text
Time       Reader R                           Writer W / Cache
---------  ---------------------------------  -------------------------------
T1         Cache MISS; starts loading v1
T2         Source returns v1; R pauses
T3                                            COMMIT v2
T4                                            DEL key #1: succeeds
T5                                            Wait Δ
T6                                            DEL key #2: succeeds
T7         R resumes, SET key = v1
T8         Another request GETs and HITs v1
~~~

At T7, the cache holds v1 again with no further delete scheduled in this algorithm. Absent further updates, that copy can persist until **TTL expiration, eviction, or another invalidation**. Therefore:

**Delayed double delete does not guarantee "after D2, every read receives the new version."** This counterexample holds even for fairly large Δ whenever source loads or reader threads exceed expected latency.

### Timing Condition Analysis

Let:

- \(t_1\): time deletion D1 takes effect.
- \(t_2\): time deletion D2 takes effect.
- \(t_{\mathrm{read}}\): time a read fetched stale data.
- \(t_{\mathrm{put}}\): time that read **actually puts** stale data into cache.
- \(\Delta_{\mathrm{effective}} = t_2 - t_1\): the **effective** interval between deletions, not just the requested sleep time.

D2 catches a reloaded stale copy only within the window:

\[
t_1 < t_{\mathrm{put}} < t_2.
\]

If \(t_{\mathrm{put}} > t_2\), the stale copy revives after the final deletion. If \(t_{\mathrm{put}} < t_1\), D1 already had a chance to delete it. Boundary ties \(t_{\mathrm{put}} = t_1\) or \(= t_2\) depend on atomic ordering of actual `SET`/`DEL` commands.

To prove D2 catches **every** old read, you would need a **truly guaranteed upper bound** on how long reads can hold and `SET` old data, plus a guarantee D2 executes **after that bound**. Ordinary distributed systems lack such hard bounds unless timeouts, queues, retries, read sources, and pausable processes are strictly controlled.

Hence **choosing Δ above p95 or p99 latency only creates a probabilistic strategy**: tail latency beyond that percentile still exists.

## 6. The Delete-Before-Write Variant Has Its Own Race Window

With **D1 → UPDATE/COMMIT → D2**, the span from D1 until commit allows brand-new reads to miss and validly fetch **v1** from the DB. If R fetched v1 and `SET`s after commit, the cache holds v1 again.

~~~mermaid
sequenceDiagram
    participant W as Writer W
    participant C as Cache
    participant R as Reader R
    participant D as Authoritative source
    W->>C: DEL key (D1, before write)
    R->>C: GET key
    C-->>R: MISS
    R->>D: SELECT
    D-->>R: v1 (W has not COMMITted)
    W->>D: UPDATE and COMMIT v2
    R->>C: SET v1
    W->>C: DEL key after Δ (D2)
~~~

If D2 lands after R's `SET`, the stale copy is cleared; if before R's `SET`, it still revives. This variant **intentionally forces a cache miss before the authoritative source even changes**, increasing unnecessary v1 loads during writes.

Another issue is **write transaction rollbacks**. D1 already deleted the cache even though source data never changed. Deleting a valid copy doesn't corrupt answers, yet increases origin queries and can strain the source if writes fail repeatedly.

In typical systems, **commit → invalidation** is a cleaner starting point for cache-aside writes. Add a compensating delete only when measurements and requirements show refill races must be mitigated; never assume pre/post-write double delete equals a transaction.

## 7. Choosing Delay Δ: Trade-Offs, No Magic Number

Suppose authoritative read latency normally sits around **20–50 ms**, occasionally spikes to **500 ms**, and hits seconds under overload. Some articles pick a few hundred milliseconds by rule of thumb. Yet a fitting Δ depends on the **entire real read path**, not just average SQL execution time.

| Chosen Delay | Potential Benefit | Limitation |
| --- | --- | --- |
| **Very short Δ** | Clears early stale copies fast; minimal impact on fresh data | Misses slow loaders putting old values after D2 |
| **Longer Δ** | Catches more in-flight old reads | Stale copies serve longer before D2; higher chance of deleting fresh data |
| **Very long Δ** | May catch extreme long-tail cases | Cannot eliminate unbounded outliers/replica lag; heavy pending deletes and churn |
| **No D2** | Fewer operations and schedules | Does not clear stale copies reloaded after D1 |

To calibrate Δ, observe:

1. **Full cache-miss load duration:** from source read to `SET` completion, including queues, network, decoding, app logic, and cache writes—not DB query time alone.
2. **Actual commit and delete timing:** do D1/D2 run post-commit, and are they delayed by schedulers, queues, or retries?
3. **Read-source consistency:** if reading replicas, reads *starting after commit* can still see stale data due to replication lag.
4. **Business-accepted staleness:** a reference catalog price differs from checkout pricing or revoked access permissions.
5. **Affected key count and concurrent load:** many D2s firing together can trigger `DEL` spikes followed by miss/reload spikes.

Setting \(\Delta\) above p99 latency is strictly a **probabilistic tactic**; requests slower than p99 still happen. Scheduler latency does not equal Δ either: real systems should log both **scheduled delay and effective delay**.

### Is Staleness Upper-Bounded by Δ?

**No.** If stale data is `SET` after D2, TTL counted from that `SET` extends far past Δ after commit. If D2 fails, staleness is not bounded by Δ either. Lagging replicas or another read can continue creating stale copies after deletions.

Once data stabilizes with no old loaders left and finite TTLs on all entries, TTL caps the lifetime of **each individual copy**. That still does not prove an absolute age cap relative to the authoritative update.

## 8. Limits From System Failures and Distributed Execution

Double delete involves two deletes plus a wait/scheduling mechanism; each piece can fail.

| Failure | Consequence | Defenses to Consider |
| --- | --- | --- |
| DB commits v2, D1 fails | Cache keeps serving v1 from the start | Controlled retries, metrics, outbox/durable invalidation events |
| D1 succeeds, process dies before scheduling D2 | Stale copies reloaded after D1 go uncleaned | Persist D2 task durably rather than relying solely on in-RAM timers |
| D2 timer created, worker/scheduler stops | D2 runs late or gets lost | Durable queue, retries, overdue-task alerts |
| D2 runs, Redis times out; `DEL` effect uncertain | Cannot assume key was deleted | Idempotent retries, error observability, proper confirmation |
| D2 deletes key, another node's Caffeine L1 holds v1 | Some callers still read old values | Propagate invalidations across all tiers/nodes or use matching TTLs/versions |
| Detail key deleted, lists/aggregates still hold old price | Users still see v1 on other endpoints | Map and invalidate every affected data representation |
| Cache evicted or expired before D2 | D2 finds no key | Normal case; handle scheduled deletes cleanly |
| Many D2s fire simultaneously | Cache command spike and renewed misses | Load throttling, safe per-key coalescing, peak monitoring |

**`DEL`** on a single key is idempotent in the sense that repeating it does not corrupt data, which helps retries. However, **deleting a key already populated with a newer version still hurts hit rate**. Knowing which data generation an invalidation targets becomes useful under heavy write rates.

Never treat an exception-free delete call as proof that data vanished from **every** cache tier, cluster, or geographic region. Every tier and replication/invalidation channel has its own propagation timeline.

## 9. Replica Lag: Even Reads Starting After Commit Can Be Stale

Suppose writes hit the **primary** database while cache misses read from a **read replica**. Primary committed v2; the replica stays at v1 briefly.

~~~text
Primary: COMMIT v2 ----------- (v2)
Replica:       (v1) ---- lag ----> receives v2
Cache:   D1 -------- D2
Reader:                    SELECT replica -> v1 -> SET cache v1
~~~

In this scenario, R did not even need to start before W committed. R can arrive **after D1**, read v1 from the replica, and load it into cache. If replication lag exceeds D2, loading v1 can occur **after the final deletion**.

Solutions depend on freshness goals:

- Read from primary or an adequately consistent source when refreshing sensitive keys.
- If infrastructure supports it, use **read-your-writes/session consistency** or wait until the replica reaches a suitable version/LSN before caching.
- Store **version/generation** in cache and reject loads known to be stale, provided the active version source is also reliable.
- For data tolerant of delay, accept replica lag with bounded TTLs, monitor replication lag, and state commitment limits clearly.

Simply raising Δ cannot fix replica lag when replication delay lacks a hard cap or readers keep hitting slow replicas.

## 10. Multiple Instances, Multiple Tiers, and Derived Keys

In multi-instance Spring Boot deployments, the read path may be **Caffeine L1 → Redis L2 → authoritative source**:

~~~mermaid
flowchart LR
    A["Caller"] --> B["Service A"]
    A2["Other caller"] --> B2["Service B"]
    B --> C["Caffeine L1 A"]
    B2 --> C2["Caffeine L1 B"]
    C --> R["Redis L2"]
    C2 --> R
    R --> D["Authoritative source"]
~~~

If D1 and D2 run `DEL` only on Redis, Caffeine L1 on instance B can retain v1 and keep HITting. Even when Redis holds v2, reads might never reach Redis. **Deletion scope must match every scope from which callers can fetch old values.**

Options:

- Clear affected L1s via invalidation events to instances; use shorter TTLs as a fallback layer.
- Use Redis alone for data types needing a shared invalidation point, if network cost is acceptable.
- Use key versions or generations so old copies stop being queried; consistency depends on how that version is updated/read.
- Identify derived keys like `productList:t7:category-a`, search results, and recommendations containing edited data. Deleting `product:t7:42` twice **does not** remove copies inside list keys.

In multi-region setups, event propagation delays, cache replication, and read routing complicate things further. One Δ tuned for Redis in region A proves nothing about when other regions converge.

## 11. Rapid Consecutive Writes Make Compensating Deletes Unpredictable

Suppose W1 updates **v1 → v2** and schedules D2(W1) after 500 ms. Just 200 ms later, W2 updates **v2 → v3** and deletes the cache.

A possible timeline:

~~~text
T0  W1 COMMITs v2
T1  W1 DELs D1
T2  R reads source and SETs cache v2
T3  W2 COMMITs v3
T4  W2 DELs D1
T5  R2 reads source and SETs cache v3
T6  W1's D2 runs and DELs key currently holding v3
T7  R3 MISSes, must reload v3 from source
T8  W2's D2 runs DEL again, potentially wiping v3 once more
~~~

Here, D2(W1) does not make data **wrong**, yet deletes a **valid v3** copy and forces extra misses. On frequently updated keys, overlapping delayed deletes depress hit rates, elevate DB QPS, and trigger reload waves.

More importantly, **concurrent writes and long reads can interleave in many orders**, making plain deletes insufficient to determine which version sits in cache. When guaranteed latest versions are needed, use version coordination, sensible per-key serialization, or remove caching from critical decision paths.

### Is "Delete Only If Cached Version Is Old" Simple?

You can store `version` alongside the cached value and use conditional operations. Yet knowing **which version to compare against** is the core hurdle: if an older loader arrives late and issues an unconditional `SET`, it can still replace a newer version. Blocking that requires controlling **both the `SET` path and invalidation path**, usually via atomic check-and-set in the cache and a non-regressing generation/version authority.

For example, read the active version from an authority before committing to cache, or pair fencing tokens with conditional cache writes. If tokens/versions arrive late or the version-checking store itself lags, races still appear. Versioning is a coordinated design, not merely sticking `v2` into a cache key string.

## 12. Which Guarantees Are Actually Achieved?

| Desired Guarantee | Does Delayed Double Delete Guarantee It? | Rationale |
| --- | --- | --- |
| Delete copy existing at D1 | **Conditionally** | D1 must run cleanly on the right key/tier |
| Clean stale copy `SET` between D1 and D2 | **Conditionally** | D2 must run cleanly and no other stale copy may load after D2 |
| After W returns success, all GETs see v2 | **No** | Gaps exist during D1, D2, and read/write races |
| After D2, cache definitely lacks v1 | **No** | Slow loaders or replica lag can `SET` v1 after D2 |
| Never read stale after commit | **No** | Cache-aside plus async invalidation is not an atomic transaction |
| Zero extra origin load vs. single delete | **No** | D2 can delete valid entries and cause extra misses |
| Always runs both deletes after process crash | **No** | Needs durable scheduling, retries, and recovery |
| Synchronizes Caffeine and Redis tiers | **No** | Separate invalidation must be designed per tier |
| Lowers odds of long-lived stale resurrection | **Often yes** | When old loaders finish before D2 and D2 takes effect |

An accurate classification for many apps is **best-effort invalidation improving eventual consistency** alongside finite TTLs and refresh mechanisms. Never call this technique "strong consistency," "linearizability," or proof of read-your-writes from two `DEL` commands alone.

If data is **reference display pricing** tolerant of brief staleness, this may suffice in some designs. For **checkout pricing, balances, quotas, revoked access permissions, or transactional inventory**, cached copies must not be the sole authority.

## 13. Implementations Avoiding Blocking and Improving Reliability

A simple yet fragile implementation:

~~~java
// ANTI-PATTERN: do not do this on production write requests.
repository.updatePrice(productId, newPrice);
cache.evict(key);             // D1
Thread.sleep(500);            // Ties up request/thread and is still non-durable
cache.evict(key);             // D2
~~~

Problems include: `updatePrice` may be uncommitted if transaction boundaries sit on another proxy; `sleep` holds threads; crashes lose D2; failed `cache.evict` calls lack retries; write requests slow down; and multi-tier Caffeine/Redis guarantees remain absent.

### 13.1. Post-Commit, Decouple D2 From the Request

For Spring applications, an **illustrative** model emits a post-commit event:

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository products;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository products, ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, long newPrice) {
        products.updatePrice(tenantId, productId, newPrice);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}

record ProductChanged(String tenantId, long productId) {}
~~~

~~~java
@Component
public class CacheInvalidationListener {
    private final StringRedisTemplate redis;
    private final TaskScheduler scheduler;

    public CacheInvalidationListener(
            StringRedisTemplate redis, TaskScheduler scheduler) {
        this.redis = redis;
        this.scheduler = scheduler;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        String key = "product:" + event.tenantId()
                + ":" + event.productId();
        redis.delete(key); // D1: post-commit inside listener
        scheduler.schedule(
                () -> redis.delete(key),
                Instant.now().plusMillis(500) // Scheduled D2
        );
    }
}
~~~

Code assumes appropriate imports and a `TaskScheduler` bean. Read paths must use the **exact same key** and Redis namespace. `@TransactionalEventListener(AFTER_COMMIT)` delivers events after the matching transaction commits successfully; without a properly managed transaction, event publishing behavior must be designed and tested separately.

**Example limitations:** in-process events and in-memory task schedulers **do not survive restarts**; D1 or D2 failures need separate handling; exceptions in after-commit callbacks do not roll back committed transactions. This snippet shows ordering and avoiding `Thread.sleep`, not a production-grade reliable delivery solution.

### 13.2. When Invalidation Cannot Be Lost: Outbox and Durable Jobs

A more reliable design persists invalidation intent **in the same transaction as the authoritative update**:

~~~text
Write transaction:
    BEGIN
    UPDATE source_of_truth -> v2
    INSERT outbox_event(type=ProductChanged,
                        key=product:t7:42, version=v2)
    COMMIT

Outbox worker (with retries):
    DEL key on caches needing invalidation            // D1
    DURABLY PERSIST retry delete at due_at = now + Δ  // Planned D2
    ACK outbox only after durable scheduling finishes

Due-task worker (with retries):
    DEL key on caches needing invalidation            // D2
    Record outcome, retry if needed
~~~

Handle **crashes between D1 and persisting D2**: un-ACKed outbox rows reprocess, `DEL` can repeat safely, and job scheduling should be idempotent per event ID. If workers pick up the same event after restarts, avoid creating unbounded duplicate jobs or limit operational impact.

Outbox prevents **easily losing post-commit events** and retries failed operations; it **does not make DB and cache updates atomic**, nor prevent a v1 loader from `SET`ting after D2. Systems still need staleness caps and proper versioning/read controls when requirements tighten.

### 13.3. Notes on `@CacheEvict`

With Spring Cache:

~~~java
@CacheEvict(cacheNames = "productById", key = "#tenantId + ':' + #id")
public void updateCachedProduct(String tenantId, long id) {
    // ...
}
~~~

`@CacheEvict` normally deletes after the method returns cleanly (unless `beforeInvocation=true`). **Method completion time does not automatically equal DB transaction commit time**, since AOP advice ordering and transaction boundaries can differ. When post-commit deletion is required, wire explicit after-commit hooks or transaction-aware cache managers, and verify via real tests.

Adding a delayed `@CacheEvict` without fixing commit ordering, derived keys, or distributed L1 merely increases delete calls without guaranteeing accurate data.

## 14. Testing Races Deliberately, Not by Luck

Sequential read-then-write tests will not catch cache resurrection bugs. You must **actively control ordering** of concurrent tasks via latches/barriers or hooked fake caches/sources.

### Scenario A: D2 Cleans Stale Copy `SET` Between Two Deletes

1. Initialize source at **v1** and empty cache.
2. R misses and reads **v1**; pause R **before `SET`**.
3. W commits **v2**, runs D1, and schedules D2.
4. Let R `SET` v1 **before D2**. Verify cache temporarily holds v1.
5. Run D2. Verify the key is deleted.
6. Next read must load v2 from the fresh source assuming a consistent read source.

### Scenario B: Counterexample Where R `SET`s After D2

1. R reads v1 and pauses before `SET`.
2. W commits v2; let D1 and then D2 finish.
3. **After D2**, release R to `SET` v1.
4. Read cache and confirm **it can HIT v1**.

If Scenario B produces v1, that is not a test bug—it confirms the limit of double delete. Do not tweak the test to "just sleep longer" and claim strong consistency.

### Scenario C: Slow Read Replica and Rapid Writes

- Primary is at v2 while replica stays at v1 past D2; read from replica and populate cache to verify stale resurrection risk.
- W1 commits v2, then W2 commits v3 while D2(W1) is still pending; verify D2(W1) can delete valid v3 cache and cause extra misses.
- Kill worker after D1, restart, and verify durable outbox/jobs run D2 or surface failed tasks.
- With Caffeine L1 + Redis L2, keep v1 in node B's L1 and delete only Redis; verify endpoints on B can still see v1.

Race tests should assert **results observed by callers**, per-tier contents, and `DEL`/`SET` events—not just a flag saying "task ran."

## 15. What to Observe in Production

A system using double delete needs evidence that it **cuts stale errors at acceptable cost**. Never count `DEL` commands alone.

| Metric Group | Metrics to Track | Question |
| --- | --- | --- |
| Invalidation | D1/D2 success rate, retries, overdue jobs, outbox lag | Are both deletes actually running across tiers? |
| Timing | Configured delay, effective delay, DB commit to D1 and D2 duration | How wide can the stale window actually get? |
| Read loader | p95, p99, and tail duration from cache miss to `SET` | Are loaders still `SET`ting after D2? |
| Freshness | Version in responses/cache, stale-read count, copy age | Do users still see v1 after DB is v2? |
| Cache load | Hits/misses, `DEL`/`SET` per second, evictions, re-deleted hot keys | Is D2 causing excessive churn? |
| Source load | DB/API origin QPS, latency, connection pool, timeouts | Are D2 misses overloading the origin? |
| Distributed | Per-L1/L2/node/region invalidation lag, replica lag | Which region or tier still returns old copies? |

Attach data **version** to observability records where feasible, while omitting tokens, customer info, and sensitive data from logs and metric labels. Aggregate high-cardinality metrics by cache name, result type, and read-path group.

### Reading Improvement Signals Properly

Suppose previously stale caches lingered until a 120-second TTL expired. After adding D2 at 500 ms, many stale incidents shrink to a few hundred milliseconds. That is an **observable improvement**, provided it is measured on identical workloads without introducing new errors.

Yet "99% of writes show no staleness after 500 ms" **does not mean** every write is accurate within 500 ms. The remaining 1% can involve critical requests or seconds-long stalls; evaluate based on allowed staleness and business impact.

## 16. When to Use It, When to Replace It

| Context | Approach to Consider |
| --- | --- |
| Reference data, rare updates, eventual consistency OK | Cache-aside + post-commit invalidation + TTL; consider D2 when refill races are measured |
| Many hot keys with rapid updates | Consider versioning/generations, avoid overlapping D2s; measure churn and origin QPS |
| Significant read-replica lag | Control refresh read source, version/LSN, monitor replication lag |
| Many nodes using Caffeine L1 and Redis L2 | Design per-tier invalidation or drop tiers when freshness dominates |
| Cannot lose invalidation messages | Transactional outbox/durable queues, retries, and monitoring |
| Need read-your-writes | Route reads to sufficiently fresh source, min version, or post-write read path |
| Strict decisions on money, inventory, or permissions | Check/write at authoritative source transactionally or via synchronous consistency |
| Single ultra-hot key causing mass misses | Single-flight/locks/refresh-ahead against stampedes; D2 does not solve duplicate loads |

Specifically, **versioned keys or generation fencing** outperform compensating deletes when designed properly:

1. Authoritative source records **monotonically increasing versions** per change.
2. Readers attach versions to data or cache keys, stopping old loaders from overwriting newer recognized versions.
3. Invalidation and fill paths verify generations/versions via sufficiently atomic operations backed by a trusted generation source.
4. Still define TTLs, eviction, fault handling, and cleanup for old keys so capacity doesn't bloat.

Not every system needs this complexity. When simply offloading a rarely changing catalog, TTLs and properly ordered invalidation can be simpler to measure and operate.

## 17. Design Scenario: Price Updates in a Multi-Instance Service

Suppose a commerce system runs **4 Spring Boot instances**, per-JVM **Caffeine L1**, and shared **Redis L2**. The Product API has normal p99 miss-load latency around **180 ms**, spiking past **1 second** under heavy load. Price updates to v2 commit on primary; read replicas occasionally lag behind primary.

The engineering team proposes **`DEL` Redis immediately after commit**, plus **`DEL` after 300 ms**. Evaluate before adopting:

1. **Remaining race:** loaders taking over 1 second can `SET` v1 after D2; replicas still at v1 at 300 ms can also start fresh stale reads.
2. **Incomplete scope:** two Redis `DEL`s do not clear Caffeine on the four instances; requests can HIT v1 in L1.
3. **Write scope:** check whether `product:t7:42`, price-display lists, and other aggregates are affected.
4. **Reliability:** an in-JVM scheduler loses D2 on deploy/restart; durable jobs are needed if that loss is unacceptable.
5. **Operational load:** two deletes per update raise misses; consecutive updates can delete freshly loaded v2/v3 copies.
6. **Business correctness:** displayed prices may be indicative; checkout prices must be verified at the authoritative source during order execution.

If piloting D2 anyway, measure **version metrics, stale-read counts, and p99**, and test slow loaders exceeding 300 ms. Also evaluate fixing read sources directly, L1 invalidation, generation controls, and primary reads for high-freshness endpoints. Never treat 300 ms as a consistency guarantee.

### Minimal Design Contract

~~~yaml
# Illustrative architecture spec, not directly runnable Spring config
cache: product-by-id
sourceOfTruth: primary-product-database
keyDimensions: [tenantId, productId, schemaVersion]
consistency: eventual-with-explicit-staleness-budget
writeOrder: source-commit-then-invalidate
invalidation:
  firstDelete: after-commit
  secondDelete: scheduled-retryable
  delayMillis: 300
  scope: [redis-L2, all-relevant-caffeine-L1]
  derivedKeys: explicitly-enumerated
  delivery: durable-outbox-and-retry-if-required
readPolicy:
  loaderSource: freshness-aware
  staleReadAllowed: business-dependent
  ttlSeconds: 120
observe: [stale-read-rate, cache-load-tail, invalidation-lag, source-qps]
~~~

**The configuration above is solely a design-review description.** When business rules demand stronger guarantees, specify a different guaranteeing mechanism; `delayMillis` is not proof the system never returns data older than 300 ms.

## 18. Self-Check Questions and Key Takeaways

1. Why can "COMMIT DB → DEL cache" still end with a cache containing an old copy?
2. In **D1 → COMMIT → D2**, which brand-new read request can cause v1 to be reloaded?
3. If a reader can suffer a 2-second GC pause, will D2 after 500 ms reliably clean the copy that reader is about to `SET`?
4. Why can raising Δ to 5 seconds increase misses while still failing to guarantee every GET is fresh?
5. Why does read-replica lag let a request starting **after** commit still load an old value?
6. With Caffeine L1 + Redis L2, which copies must be observed or deleted?
7. What happens to D2 if a worker dies right after D1 under an in-memory scheduler? Which part does outbox solve?
8. W1's D2 deletes newly loaded v3 after W2: is that a correctness bug or a performance cost? When does it create other risks?
9. When stale reads cannot be tolerated after permission revocation, why are D2 + TTL insufficient and how must the read path change?
10. Design a test where R reads v1 **before** commit yet `SET`s v1 **after** both D1 and D2.

**Delayed double delete is a race-mitigation tactic, not a consistency-guaranteeing protocol.** It can clean stale copies reloaded **between** two deletions, yet cannot prevent stale copies from loading **after** the final deletion, does not solve event-delivery failures, replica lag, or multi-tier caches on its own, and can elevate origin load by deleting fresh data.

In **DATA_CACHING** practice, start by defining the authoritative source, transaction boundaries, and acceptable business staleness; only then decide how to apply double delete, TTLs, outboxes, versioning, single-flight, Redis, Caffeine, and Spring Cache. A sound design must be proved with **concurrency timelines, race-controlled tests, and operational metrics**, rather than a delay that merely "looks long enough."
