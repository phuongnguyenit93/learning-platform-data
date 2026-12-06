# Why Source Transactions Do Not Automatically Cover External Caches

> **Module:** DATA_CACHING · **Chapter:** Transactions
>
> A Java call annotated with `@Transactional` may update a database and invoke Redis or Caffeine within the same method. That **does not mean Redis/Caffeine participate in the same DB transaction**. When the DB rolls back, a `SET`, `DEL`, or `cache.put(...)` already completed on another system is not automatically undone. When the DB commits, the cache does not automatically receive the change either. This lesson explains that boundary so you can design caches that reduce latency and origin load while controlling correctness, freshness, TTL, eviction, invalidation, and distributed failures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish transactions at the **authoritative source** from operations on a cache outside the transaction scope.
2. Identify failure windows when writing to the DB and Redis/Caffeine in either order.
3. Explain why `@Transactional`, `@CachePut`, `@CacheEvict`, Redis `MULTI/EXEC`, and Redis ACKs do not automatically create a cross-system atomic transaction.
4. Design source update flows, **post-commit** cache invalidation, and recovery mechanisms when events fail to send or process.
5. Analyze races between cache-filling readers and committing writers, out-of-order events, lagging read replicas, and multi-tier caches.
6. Apply Spring Cache, Redis, and Caffeine, then test with fault injection and measure staleness and origin load.

## 2. Where Does the Transaction Boundary Lie?

A **DB transaction** is a group of operations executed by the DBMS under its transaction, isolation, and durability model. For example, a PostgreSQL transaction may update the `product` table and insert an `audit_log` row. If both operations are in the same DB transaction and the DB rolls back, both are undone according to that transaction contract.

Meanwhile, Redis runs over a network connection with its own lifecycle; Caffeine manages memory inside the JVM. Calling them **inside the body of a `@Transactional` method** only describes application call order—it does not mean they share a transaction manager or commit/rollback together.

~~~mermaid
flowchart TB
    A["Spring service @Transactional"] --> B["DB Transaction Manager"]
    B --> C["DB: UPDATE product"]
    B --> D["DB: INSERT audit"]
    A --> E["Redis: SET / DEL"]
    A --> F["Caffeine: put / invalidate"]
    C <-->|"Same DB transaction"| D
    E -. "Does not automatically join DB commit/rollback" .-> B
    F -. "Does not automatically join DB commit/rollback" .-> B
~~~

| Component | What State Does It Manage? | What a DB Transaction **Does Not Automatically Do** |
| --- | --- | --- |
| Primary DB | Source records, constraints, locks, isolation, commit/rollback | Synchronize Redis keys or JVM caches |
| Out-of-process Redis | Keys/values, TTL, eviction, Redis commands, replication/persistence per config | Join DB transaction rollback when the DB fails |
| In-JVM Caffeine | Objects/entries, maximum size/weight, expiration, eviction | Undo a `put` after DB rollback or update caches on other JVMs |
| Spring Cache | Abstraction invoking `CacheManager`/provider | Turn two storage systems into a distributed transaction |
| HTTP/CDN cache | Copies per HTTP contract | Automatically understand DB commits or Spring internal events |

**Key point:** "Being in the same method," "same thread," "same request," "same JVM," or "same transaction name" **is not** proof that two systems share an atomic commit.

### ACID Does Not Cross Network Boundaries via an Annotation

A DB transaction generally provides atomicity for the operations that the DB transaction manager actually coordinates. Redis `MULTI/EXEC` has its own semantics inside Redis; queued commands may execute sequentially without interleaving commands from other clients, yet **it is not tied to DB commit/rollback**. Redis Lua scripts likewise control atomicity only across eligible operations within Redis; they exclude Caffeine and SQL transactions.

A true *distributed transaction* solution requires a coordinator and participants supporting the necessary protocol/capabilities. **Spring's Redis CacheManager, Caffeine, or `@Transactional` do not create 2PC/XA by default.** For a cache that is a rebuildable copy, the complexity of distributed transactions is rarely worth it compared to having the source own the data and repairing the cache asynchronously.

## 3. Three Commitments That Must Be Distinguished

There are three distinct events in an "update product" operation:

1. **Source commit:** The DB accepts the new version of the product under the transaction contract.
2. **Cache repaired:** Redis/Caffeine has deleted or loaded the new version for certain keys.
3. **All read paths converged:** APIs/instances within the committed scope no longer return old versions, including L1, L2, and CDN if present.

An operation may complete step 1 without reaching step 2 or 3. Conversely, step 2 may happen **before step 1 succeeds**, causing the cache to display data that was never committed.

| Success Signal | What May Be Concluded? | What Remains to Be Handled |
| --- | --- | --- |
| Redis `SET` returns `OK` | The Redis instance processed the write per command semantics | The DB transaction may not have committed; replicas/persistence have separate policies |
| Caffeine `put` completes | Local cache received the entry | The DB may roll back; other instances do not automatically update |
| DB `COMMIT` succeeds | Source data committed per DB policy | Needs invalidation/refresh and handling of stale keys |
| Redis `DEL` returns ACK | A key on Redis was deleted per command | L1/CDN may still hold stale copies; another reader may reload an old snapshot |
| Invalidation event published | The event emission call succeeded per the mechanism used | Consumers may not have processed it yet; in-RAM events can be lost on crash |

### Example of Two Promises from the Same API

- `POST /products/982` returning "updated successfully": normally must wait until DB commit or confirmation by the authoritative source.
- `GET /products/982` immediately afterward "must see the just-updated version": this is **read-your-writes** and requires its own mechanism (returning the committed DTO, reading primary, version tokens, or cache coordination). It cannot be inferred solely from DB commit.

## 4. Two Dual-Write Orders and Failure Windows

### 4.1. Write Cache First, Then Write DB

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant C as Redis
    participant D as DB
    U->>S: Update price
    S->>C: SET price = 120
    C-->>S: OK
    S->>D: UPDATE price=120; COMMIT
    D--xS: Rollback / transaction failed
    Note over C,D: Cache has price 120, DB still has price 100
~~~

If another request reads the cache after Redis `SET` but before commit, it can observe **uncommitted state**. If the DB rolls back, the cached price stays wrong until deleted, TTL-expired, or overwritten. This is a failure of both **freshness and correctness**, not merely hit rate.

Do not "fix" this by setting a very short TTL and accepting that customers see states that never existed at the source. For critical transactional data, **never publish uncommitted records into a shared cache**.

### 4.2. Write DB First, Then Write/Delete Cache

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as DB
    participant C as Redis
    U->>S: Update price
    S->>D: UPDATE; COMMIT
    D-->>S: Commit OK
    S->>C: DEL product:982
    C--xS: Timeout / process crash
    Note over D,C: DB has new version; cache may still hold old version
~~~

This order avoids intentionally publishing to the cache **before** source commit, but creates another failure window: the DB commits and then the process crashes before invalidation, Redis times out, or a Caffeine instance misses the event. Readers via cache may see the old revision until TTL or another repair mechanism runs.

**Conclusion:** Two independent calls do not become atomic merely by choosing an order. Choosing **DB commit first then invalidate/refresh cache** usually fits when the DB is the single source of truth and the cache is rebuildable, yet post-commit failures must still be managed.

### 4.3. Failure Window Table for Design Reviews

| Failure Point | DB | Cache | Possible Outcome |
| --- | --- | --- | --- |
| Before any operation | Unchanged | Unchanged | Request fails cleanly |
| After Redis SET, before DB commit | Uncommitted | Has new value | Uncommitted state exposed; rollback does not undo automatically |
| After DB commit, before DEL | Has new revision | May still have old revision | Stale read for other requests |
| After Redis DEL, before HTTP response | DB committed | Redis deleted | Client timeout unsure of commit; retries risk duplicate writes |
| After DEL, old reader SETs again | DB has new revision | Cache overwritten with old revision | Stale-write race, even though invalidation succeeded |
| After Redis invalidation, another node's L1 retains key | DB correct | Redis new/deleted; L1 stale | Users still see old version from some instances |

These cases **need deliberate testing**. A happy path where "UPDATE succeeds and DEL returns OK" does not prove the architecture is safe against crashes and concurrency.

## 5. Transaction Isolation Cannot Protect an External Cache

Suppose the DB uses `READ COMMITTED` isolation. Inside a write transaction:

~~~sql
BEGIN;
UPDATE product
SET price_minor = 12000, revision = revision + 1
WHERE tenant_id = 42 AND id = 982;
-- Change not yet COMMITted in DB.
COMMIT;
~~~

The DB has rules governing how other transactions see uncommitted rows; meanwhile, a `redis.opsForValue().set(...)` executed before `COMMIT` can immediately serve that result to every Redis reader. **Redis does not enforce this DB isolation level.**

The problem persists even when the DB uses stronger isolation. Stronger isolation coordinates concurrency **within the scope of source transactions**; it does not make a Redis GET wait for a SQL commit.

Conversely, a read replica can lag behind the primary even after the DB has committed. A loader reading a lagging replica and writing to cache can attach a fresh TTL to an old snapshot. Therefore, never use "the cache read from the source" to claim the loaded data is guaranteed to be the latest revision.

### Never Use Cache to Decide a Strong Transactional Operation

Checkout example:

~~~text
GET stock from Redis = 1
Customer A and Customer B both see stock = 1
Both decide to buy
~~~

The condition "only one item left" must be resolved **at the authoritative source** with appropriate atomic updates/transactions/locking. Reading `stock=1` from Redis and issuing an unconditional DB write risks overselling.

A conceptual SQL pattern:

~~~sql
UPDATE stock
SET available = available - 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND available >= 1;
-- Proceed with order write only if UPDATE row count and transaction are valid.
~~~

This is pseudocode; apply proper isolation, transactions, idempotency controls, and detailed predicates per the actual DB and application. The cache's role is to support UI display; **the final reservation decision must not rely on a cached copy**.

## 6. Redis MULTI, Lua, and WAIT Do Not Extend SQL Transactions

Several Redis capabilities are useful for safe cache manipulation, but you must know their **scope of atomicity**:

| Mechanism | Useful For | Does Not Create |
| --- | --- | --- |
| Redis `MULTI/EXEC` | Grouping a sequence of Redis commands executed in order without other clients interleaving inside Redis | A SQL + Redis transaction; SQL rollback semantics; full rollback if one Redis command errors |
| Redis Lua / Redis Functions | Checking conditions and modifying keys in a Redis-side atomic operation aligned with Redis architecture | Commit coordination with an external database or Caffeine |
| Redis `SET ... NX` / `XX` | Conditional writes based on key existence, optionally with TTL | Automatic DB revision control or cross-system transactions |
| Redis `WAIT` | Waiting for replicas to acknowledge replication progress as requested | Absolute zero data loss across all failures or proof that the DB committed |
| Successful Redis `DEL` | Key deleted on the handling Redis instance | Preventing a slow reader from `SET`ting the key later; clearing other JVMs' L1 |

**Note on `MULTI/EXEC`:** Atomicity in the sense of "no interleaving from other clients" does not mean Redis rolls back all writes if one queued command returns a runtime error; study Redis semantics and design error handling accordingly. Even if every Redis command succeeds, the DB can still roll back independently.

### Example of Conditional Updates in Redis

Suppose a cached value contains a monotonically increasing `revision`. A Redis script can accept a write only if the new revision is not lower than the stored revision. However, if a writer previously ran `DEL` on the key upon DB commit, the cache **no longer holds a revision to compare against**. Thus, merely comparing against the current value **cannot stop** a slow reader from reloading a lower revision after the key was deleted.

In systems with strict freshness contracts, you also need a **revision fence or epoch stored reliably and preserved across value deletion**, or an authoritative current-version token lookup. Do not promote a simple Lua CAS snippet as a complete solution to all DB–Redis races.

## 7. Pitfalls of Combining `@Transactional` with Cache Annotations

In Spring, annotations are easily misunderstood:

- `@Transactional` creates/coordinates a transaction via the configured `PlatformTransactionManager` (typically a DB transaction).
- `@Cacheable` queries/populates the cache via `CacheManager`.
- `@CachePut` executes the method and stores its result in the cache via cache advice.
- `@CacheEvict` deletes cache entries per advice conditions; the default `beforeInvocation=false` means deletion is scheduled after the method completes successfully, **not guaranteed to be after DB commit**.

Suspicious example:

~~~java
@Transactional
@CachePut(cacheNames = "productCards", key = "#p0")
public ProductCard update(long productId, String title) {
    ProductCard result = repository.update(productId, title);
    // Method returns; cache advice / transaction advice order
    // depends on configuration—never assume COMMIT has occurred.
    return result;
}
~~~

If cache advice writes the value before the transaction manager commits and the DB commit subsequently fails, the cache holds an **uncommitted** version. Even when another advice order writes the cache after commit, there remains the risk of one side succeeding while the other fails. Interceptor ordering can vary with AOP/proxy configuration and does not provide distributed transactions.

With `@CacheEvict(beforeInvocation=true)`, deleting the cache before the method runs increases the risk of reloading an old version while the transaction is still uncommitted. With `beforeInvocation=false`, the method succeeding and advice running **still does not prove** DB commit preceded eviction if outer interceptors wrap it.

### Self-Invocation Is Another Proxy Pitfall

When using Spring proxy-based AOP, one method in a bean calling another method on the same bean annotated with `@Transactional` or `@Cacheable` typically **bypasses the proxy**, so expected advice may not run. Separate beans by responsibility or route calls through the proxy where appropriate; crucially, **test actual transaction boundaries** rather than judging by annotations in code.

**Do not rely on "having an annotation" to promise freshness.** Verify DB commit timing, invalidation keys, retry mechanisms, read sources, and the state of all cache instances.

## 8. Simple Pattern: Emitting an Event After Source Commit

With the DB as the authoritative source, an improvement over placing `@CacheEvict` directly on the write method is to **request invalidation only after commit**. Java/Spring example (repository types and security logic belong to the application):

~~~java
// ProductChanged.java
public record ProductChanged(
        long tenantId,
        long productId,
        long sourceRevision
) {}
~~~

~~~java
// ProductWriteService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductWriteService(ProductRepository repository,
                               ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public long rename(long tenantId, long productId, String title) {
        // Application verifies authorization and validity before updating.
        long revision = repository.renameAndIncrementRevision(
                tenantId, productId, title);
        publisher.publishEvent(new ProductChanged(
                tenantId, productId, revision));
        return revision;
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productCards");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
~~~

This is an **illustrative example**, not a complete production program. To apply it:

1. Configure the transaction manager, `@EnableCaching`, `CacheManager`, repository, and corresponding imports; place each `public` type in its proper Java file.
2. Ensure the event is published while **a real transaction is active**. By default, `@TransactionalEventListener` will not run as a post-commit listener if no properly managed transaction exists; do not enable `fallbackExecution` without understanding the semantics.
3. Use the **exact same cache key builder** as `@Cacheable` code; here both assume `tenantId:productId` with strictly formatted values. If results vary by locale, permissions, or query, the event must cover all relevant variants.
4. Do not update critical business records from an after-commit callback assuming that work belongs to the just-committed transaction; that transaction is already finished.
5. When Caffeine runs across multiple instances, `cache.evict` affects only the cache managed inside the listener's instance. Cluster-wide synchronization requires a dedicated event/invalidation mechanism.

### What Does `AFTER_COMMIT` Solve and What Remains Unsolved?

**Solved:** avoids invalidation based on a change that rolls back, provided the event is properly bound to the transaction and the listener runs in the after-commit phase.

**Unsolved:** process crash **after DB commit but before the listener is invoked**, Redis failures during `evict`, events not reaching other JVMs, updating multi-variant keys, event ordering issues, or slow readers overwriting the cache with stale copies.

An in-process application event **is not a durable queue**. `AFTER_COMMIT` specifies *execution timing*, not that *the intent is persisted and will be retried after a crash*. Strict freshness SLAs require a more resilient recovery mechanism.

## 9. Transactional Outbox: Persisting Invalidation Intent in the Source Transaction

**Transactional outbox** writes the business change and an event record in the **same DB transaction**, after which a worker reads committed events to invalidate or refresh the cache.

~~~mermaid
flowchart LR
    A["BEGIN DB transaction"] --> B["UPDATE product"]
    B --> C["INSERT outbox event"]
    C --> D["COMMIT both"]
    D --> E["Worker reads committed outbox"]
    E --> F["Redis DEL / publish L1 invalidation"]
    F --> G["Mark event processed"]
    F -. "Failure: controlled retry" .-> E
~~~

SQL pseudocode:

~~~sql
BEGIN;

UPDATE product
SET title = :title, revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id;

-- Only INSERT into outbox when UPDATE actually succeeded and is valid.
INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id, event_type, payload
) VALUES (
    :event_id, 'Product', :product_id, 'ProductChanged', :payload
);

COMMIT;
~~~

The SQL example assumes column/table names and revision retrieval; real code must check **UPDATE row count, optimistic locks, permissions, uniqueness, payload formatting, and transaction isolation**. The core value is that **source changes and cache-sync intent commit or roll back together**.

### Why Does Outbox Close the Crash Gap?

With direct event publishing:

~~~text
DB COMMIT ------ [process crash] ------ publish event
                   ↑
         No record left to retry the event
~~~

With outbox:

~~~text
DB transaction: UPDATE + INSERT outbox → COMMIT
            [process crash]
another worker / later session resumes reading unprocessed events
~~~

If the worker dies after running `DEL` on Redis but before marking the event complete, the event may be reprocessed. **Invalidating the same key can usually be designed to be idempotent**, so controlled retries are generally safe. However, if the event performs a **refresh** using a specific snapshot, a late old event can overwrite a newer entry: `sourceRevision`/ordering must be enforced.

### What Outbox Also Does Not Automatically Guarantee

- Outbox **does not create an atomic commit between the DB and Redis**; cache updates still lag behind commit.
- Consumers must handle **at-least-once** or actual delivery semantics: events can duplicate, arrive out of order, or stall.
- Requires unique event IDs/idempotency, retry/backoff, dead-letter or failed-event handling, and `oldest_event_age` alerting.
- If a change affects caches by ID, locale, query, and tenant, the outbox event must carry sufficient information to determine invalidation scope.
- If **immediate read-your-writes after commit** is required, DB commit + outbox alone is insufficient. You must return the committed DTO, route reads to an appropriate source, or use a version/epoch mechanism with proper guarantees.

Outbox makes **the intent to update copies recoverable**, not the copies instantaneously consistent.

## 10. Concurrent Readers and Writers: Successful DEL Can Still Yield Stale Data

A critical bug occurs even when the writer invalidates **only after commit**.

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT product
    D-->>R: revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL key
    C-->>W: OK
    R->>C: SET key = revision 7, TTL
    Note over C: Cache contains stale copy again despite DEL ACK
~~~

A DEL command only removes state at the moment it executes; it does not prevent another request from running SET afterward. This is a **stale-write race**. The writer's SQL transaction does not encompass the reader's load and SET, so it does not serialize the overall flow.

| Option | Approach | Limitations or Conditions |
| --- | --- | --- |
| **Short TTL and measured stale budget** | Accept that stale copies may return, bounded within an allowed window | Must verify the fill source does not continually return stale data; insufficient for permissions/checkout needing strict consistency |
| **Revision in key** | Keys like `product:982:rev:8` isolate the new revision's value | Readers must learn the *current revision* from a trusted source; must not keep requesting rev 7 |
| **Revision fence/epoch** | Record the minimum revision allowed to be published, blocking lower-revision loaders | The fence must be updated and checked atomically in the required scope; must not be deleted with the value |
| **Conditional cache write** | Update only if candidate revision is valid against fence or latest known version | Comparing only against the currently stored value **is insufficient** if the key was just DEL'd and has no revision left |
| **Reader/writer coordination** | Choose locks/serialization or an appropriate protocol per aggregate | Risks deadlock, timeouts, crashes, and distributed overhead; failure handling must be specified |
| **Bypass cache at decision step** | Read/write with transactions or atomic conditions at the source | Higher query cost, but the right choice when business logic forbids stale data |

**Never promise "stale reads never happen after commit" using only DB commit + Redis DEL.** That is a *best-effort invalidation* policy unless paired with proven mechanisms eliminating races, replication lag, and other cached copies.

### Versioned Keys Need a Current-Revision Reference

Example:

~~~text
product:tenant:42:id:982:rev:7   -> old snapshot
product:tenant:42:id:982:rev:8   -> new snapshot
~~~

Including the version in the key stops rev 7 from overwriting **the same key** as rev 8. Still, a reader unaware of revision 8 may keep requesting the rev 7 key and return old data. You need trusted current-revision metadata, time-bounding policies, or source reads as required. Versioned keys also increase cardinality; TTL/cleanup is needed to prevent unbounded growth.

## 11. Multi-Tier Caches Distribute the Transaction Boundary Further

Many systems have a read path like:

~~~text
Client / CDN
     ↓
Service A: Caffeine L1
     ↓ on L1 miss
Redis L2 (shared across instances)
     ↓ on L2 miss
DB primary or read replica
~~~

Even when both the DB transaction and Redis invalidation succeed, **a Caffeine L1 instance can still retain an old value** and keep returning hits without consulting Redis.

| Tier | How Copies Are Held | Risk After DB Commit |
| --- | --- | --- |
| Caffeine L1 | Objects in each JVM's heap | Evict/invalidate on A does not affect B; TTLs expire independently |
| Redis L2 | Keys/values on a distributed service | DEL affects only targeted Redis keys; read replicas may lag per config |
| DB read replica | Replicated data from primary | Refilling the cache right after commit may still read an old revision |
| CDN/browser | Snapshots per HTTP cache rules | Application purges do not automatically expire externally stored copies |

If the business tolerates up to 60 seconds of staleness, you must **define which read paths fall under that commitment**, then design and measure end-to-end convergence latency. You cannot extrapolate "Redis DEL at t+2s" into "all requests are fresh from t+2s onward."

In particular, if L1 TTL is 15 minutes while Redis TTL is 1 minute, L1 can keep serving stale entries even after L2 updates. Each tier's TTL policy needs rationale, and DTOs should record `sourceRevision`/load timestamps for investigation.

### Invalidation Across Key Scope

A product price update can affect:

- The product cache by ID.
- Product card caches by locale, currency, and tenant.
- Search result caches containing that product.
- Aggregation/top-N caches or related views.

Deleting only `product:982` is insufficient when read paths hold derived copies. Yet scanning and deleting millions of keys indiscriminately can trigger a cache stampede. Consider key namespaces/versions, dependency lists, query-grouped caching, and refresh/TTL policies to balance freshness against origin load.

## 12. Post-Commit Failures, Uncertain ACKs, and Idempotency

An operation whose DB transaction committed can still show an error to the client:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as DB
    U->>S: POST /orders (idempotency key X)
    S->>D: Write order
    D-->>S: COMMIT OK
    S--xU: Connection drops before HTTP response
    U->>S: Retry with same key X
    S->>D: Look up committed result by key X
    D-->>S: Order already exists
    S-->>U: Return same result, do not create second order
~~~

**A timeout does not mean the transaction rolled back.** Under uncontrolled retries, a client may create two orders, charge twice, or double-increment a counter. Idempotency should be enforced at the **durable source alongside the business operation**—for example via unique constraints and persisted operation state—rather than relying solely on a TTL-bound cache marker.

### Classifying Failures by Milestone

| Observation | What Can Be Asserted | Recommended Handling |
| --- | --- | --- |
| DB returns rollback before commit | Source rejected the change in that transaction | Return an appropriate error; avoid publishing uncommitted values |
| DB commit ACK succeeds | Source holds the new version | Proceed with or recover invalidation; return result per contract |
| Connection to DB lost during commit | Outcome may be **uncertain** | Use operation ID/idempotency lookup before retrying |
| Redis DEL times out after DB commit | Cache state uncertain; DB still committed | Route to retry/outbox or bounded TTL; do not report DB rollback |
| Redis SET times out | Command may have executed with ACK lost | Conditional retry, revision/idempotency; do not assume command never ran |
| Consumer receives same event multiple times | Delivery may duplicate | Make handler idempotent; track processing state |

Do not "solve" every case with infinite retries. Retries amplify load on the DB/Redis and can overload a struggling system. Use timeouts, exponential backoff, retry budgets, DLQ/alerts, and feature-scoped concurrency limits.

### Can a Transaction-Aware Cache Wrapper Replace an Outbox?

Some integrations/cache decorators can **defer certain cache operations until after a successful commit** within a framework-managed transaction. This helps reduce pre-commit cache publication, yet it does not equal durable event delivery. If the process dies after commit before the cache operations apply, a failure window still exists. Assuming Redis participates in the DB transaction purely from the name "transaction-aware" is wrong.

When freshness is a strict commitment, evaluate after-commit callbacks, transactional outbox, and revision-based reads against concrete failure windows; no single wrapper fixes everything automatically.

## 13. Choosing a Write Strategy by Source Model and Stale Budget

| Model | Main Flow | Appropriate When | Must Verify |
| --- | --- | --- | --- |
| **Cache-aside + post-commit invalidate** | DB COMMIT → evict copy | DB is source, cache is rebuildable, bounded staleness acceptable | Event failures, races, TTL, multi-instance |
| **Cache-aside + outbox** | DB UPDATE + outbox in same COMMIT → worker invalidates | Must recover cache-sync intent after crash | Duplicate/out-of-order events, lag, separate read-your-writes |
| **Write-through** | Write layer coordinates source/cache updates per order/contract | Want both updated along write path | Do not confuse synchronous calls with a two-system atomic commit |
| **Write-around** | Write source, skip writing new value immediately to cache | Newly written data is rarely re-read soon | Evict stale copy; subsequent read may miss |
| **Write-behind/write-back** | Accept in cache/queue → update source later | Asynchronous model acceptable with durable queue and clear status | Accepted ACK differs from committed; crash, idempotency, ordering |
| **Source-only at decision point** | Transaction/conditional update at source | Permissions or transactions requiring current state | Concurrent write guarantees, source routing, isolation |

Adding complexity does not automatically increase quality. For public content caching allowed to be 2 minutes stale, DB commit + best-effort invalidation + bounded TTL and monitoring may suffice. For immediate access revocation or payment decisions, **never rely on a cache lacking adequate guarantees**.

### Decision Questions Before Choosing

1. Is the authoritative data source the primary DB or another system?
2. Does a "write succeeded" response mean committed, accepted, or already visible in the cache?
3. Which read paths require read-your-writes, and what is the maximum staleness after commit?
4. Where do Caffeine L1 / Redis L2 / CDN hold copies? How does invalidation propagate?
5. If the process crashes right after DB commit, is the cache event recovered?
6. If a reader loads stale data before commit and SETs after invalidation, is there a stale-write prevention mechanism?
7. When the cache is cold or many TTLs expire together, can the DB handle the miss burst?

## 14. Recommended Transaction and Cache Test Suite

For distributed bugs, testing methods sequentially often misses interleaving bugs. Place barriers/latches to force orderings and simulate failures.

| Scenario | Key Steps | What Must Be Proved |
| --- | --- | --- |
| DB rollback after a SET command | Execute cache SET then force transaction rollback | Uncommitted values are never treated as successful business data |
| DB commit, Redis unreachable | Commit source then fail DEL | Source data is correct; convergence or TTL stays within budget |
| Crash after commit before callback | Terminate process between the two points | If durable event delivery is required, outbox is re-read after restart |
| `AFTER_COMMIT` listener runs but Redis times out | Trigger evict error | DB commit is not mistaken for failure; appropriate retry/alert runs |
| Reader loads v7, writer commits v8 then DELs, reader SETs v7 | Use barriers at SELECT/COMMIT/SET | Stale-write race is detected and bounded |
| Revision 8 event arrives after revision 9 | Reorder event consumption | Refresh handler does not roll back revision |
| Event redelivered multiple times | Retry same event ID | Invalidation/idempotency holds and does not corrupt newer version |
| One JVM's L1 misses event | Interleave reads across instances | Freshness commitment holds across all instances in scope |
| Read-after-write via replica | Write primary then read lagging replica | Routing or token ensures writer sees a valid version |
| Client timeout after DB commit | Retry with same idempotency key | No duplicate order/transaction created |
| Total cache loss under busy source | Restart Redis/Caffeine in controlled environment | Loader concurrency limit, timeout, backoff, and stampede protection hold |
| Cache key missing tenant | Access same ID across two tenants | Cross-scope data leak is impossible |

Testing must never intentionally cause incidents in production or on real customer data. For strict consistency requirements, combine **controlled interleaving tests**, failure-injection testing in appropriate environments, and continuous observability.

## 15. Measuring Commits, Cache Sync, and Miss Impact

A dashboard showing only cache hit rate cannot prove the transactional path is correct. You must observe **source commit milestones**, **invalidation status**, **what cache version is actually served**, and **origin load when the cache vanishes**.

| Group | Suggested Metrics | Meaning |
| --- | --- | --- |
| DB transaction | Commit success/failure, rollback, transaction p95/p99, version conflict | Knows whether the source persisted data; never substitute Redis ACK |
| Cache write/invalidate | Redis SET/DEL errors, Caffeine removal cause, cache operation p95/p99 | Identifies copy-layer errors without conflating with DB errors |
| Outbox/event | Pending count, oldest-event age, retry/dead-letter, processed count | Reveals when committed changes have not yet propagated to cache |
| Freshness | Commit-to-visible latency, revision gap, stale reads over budget | Proves the actual freshness contract |
| Read-after-write | Read-your-writes violations, source-only requests, read routing | Detects writers still seeing old versions |
| Cache health | Hit/miss, TTL expiry, capacity eviction, key cardinality, value size | Explains cache misses and memory pressure |
| Source protection | DB/API QPS, CPU, connection pool, timeouts, concurrent loaders/key | Detects stampedes after invalidation, TTL expiry, or cold starts |
| Recoverability | Cache outages, warmup duration, source errors on failover | Ensures cache loss does not cascade into source outage |

### Do Not Mix Milestones into a Single `write_success` Chart

One-minute example:

~~~text
Successful DB commits:          10,000
Successful Redis DELs:           9,970
Failed/uncertain Redis DELs:        30
Outbox still pending:               20
Observed stale violations:           4
~~~

These are **illustrative numbers**. From 30 Redis failures you cannot conclude 30 DB transactions failed; from 9,970 DEL ACKs you cannot prove every reader saw the new version. Measure commit times, event processing, convergence latency, and observed revisions to validate business commitments.

**Never place full cache keys, tenant IDs, account numbers, tokens, or personal data in metric labels.** Doing so causes unbounded cardinality explosion and risks data exposure. Group by cache name, cause, endpoint, app version, and bounded sets.

### Illustrative Freshness Budget

Suppose the catalog API contract allows returning stale copies for at most **60 seconds after DB commit**. You can configure:

- TTL/hard expiry to bound how long a value may be used.
- Outbox backlog alarm when unprocessed events exceed a threshold well below the budget.
- Revision checks on sampled requests/synthetic probes across multiple instances.
- Guardrails on p95/p99 and DB QPS when policy changes raise miss rates.

A dashboard stating "99% of events processed within 5 seconds" **does not prove a 60-second hard bound** if the remaining 1% can stall indefinitely. Depending on requirements, the contract must specify whether the bound is hard or percentage-based SLO; retry mechanisms and TTL/fencing must match the chosen contract accurately.

## 16. Applied Scenarios

### Scenario A — `@Transactional` and `@CachePut` on the Same Method

A team wrote a method with `@Transactional` and `@CachePut`, believing Redis would automatically roll back if the DB rolled back. Under load testing, a cache hit occasionally returned a revision absent from the DB.

**Analysis:** Cache advice and the DB transaction manager have different scopes. Inspect actual interceptor ordering, avoid publishing values prior to commit, and prefer source ownership with post-commit invalidation per freshness constraints. If intent must survive crashes, use an outbox rather than trusting an in-process callback for durability.

### Scenario B — DB Commits, Redis DEL Times Out

An admin updates a product title; the DB commits revision 23, but Redis `DEL` times out. Users may continue receiving revision 22 for tens of seconds.

**Analysis:** The source transaction committed; the cache has not converged. Never call DB rollback because DEL failed. Distinguish client response per business contract, measure the stale budget, retry invalidation/outbox, and provide a read-your-writes path for the editor. Also check Caffeine caches on other JVMs.

### Scenario C — `AFTER_COMMIT` Listener Without Invalidation

After deployment, some update requests invoke a `@Transactional` method via self-invocation inside the same bean. `ProductChanged` is still published, yet the `AFTER_COMMIT` listener does not run as expected because no proper transaction proxy wraps that call path.

**Analysis:** Review proxy boundaries, real transactions, and listener registration. Do not "fix" this by enabling `fallbackExecution` without understanding the bug, as a listener running outside a transaction lacks after-commit semantics. Add tests confirming rollbacks emit no invalidations and commits trigger the proper sync path.

### Scenario D — Outbox Replays an Old Event

A worker processes `ProductChanged(rev=30)` and crashes before marking it done. After restart, it replays the event; meanwhile, a `rev=31` event has already been processed.

**Analysis:** If the event only requests key invalidation, duplicate processing may be data-safe while causing extra misses. If the event carries a snapshot and the handler runs `SET` rev=30, it can overwrite rev=31. Enforce idempotency, revision/ordering guards, and a source-of-truth policy; never equate "durable outbox" with "in-order consumers."

### Scenario E — Redis `MULTI/EXEC` for Order Updates

A team wrapped Redis `SET` commands in `MULTI/EXEC` after calling `UPDATE order` in SQL earlier. They described the whole flow as "one transaction."

**Analysis:** A Redis transaction coordinates only Redis commands; SQL has its own transaction manager. A crash between SQL and Redis can still leave the two states divergent. Define the authoritative source, ACK point, and cache repair mechanism instead of relying on the word "transaction" across two systems.

### Scenario F — DB Is Correct, Checkout Uses Stock Cache

Two customers both read `available=1` from Redis, and each request creates an order without an atomic inventory check/update.

**Analysis:** This is a business-invariant control failure. Cache may serve display counts, while inventory reservation must use conditional operations and transactions at the source. Lowering TTL from 30 seconds to 1 second does not eliminate the race between two concurrent purchases.

## 17. Checklist Before Coupling Source Transactions with Caches

- [ ] Clearly specify the **authoritative data source**, transaction manager, and commit point.
- [ ] Never treat the same method, `@Transactional`, Spring Cache advice, or Redis `MULTI` as a distributed DB–cache transaction.
- [ ] Never publish uncommitted cache values to shared read paths unless business rules permit.
- [ ] Choose DB commit/invalidation ordering and handle independent failure on each side.
- [ ] Distinguish cache ACK, DB commit, outbox accepted, and HTTP client response.
- [ ] Provide post-crash invalidation-intent recovery if freshness SLO requires it; in-RAM events are not durable.
- [ ] Verify proxy/self-invocation, `@TransactionalEventListener(AFTER_COMMIT)`, and advice ordering when using Spring.
- [ ] Guard against duplicate events, out-of-order events, and readers writing old snapshots back after DEL.
- [ ] Include tenant/context in keys, revisions in cached values, and invalidation scope covering all variants.
- [ ] For Caffeine/Redis L1/L2/CDN, define convergence at each tier and primary/replica read routing.
- [ ] Checkout, balances, stock reservations, and critical permissions validate conditions at the proper source, not from cache.
- [ ] Provide idempotency when the DB commits but the client loses the ACK or retries.
- [ ] Use TTL/eviction to bound age and capacity, not to mask consistency bugs; include stampede protection on mass deletes.
- [ ] Measure DB commits, cache errors, outbox lag, stale reads, p95/p99, and origin load on cache loss.
- [ ] Test rollbacks, crashes right after commit, lost events, Redis timeouts, stale-write races, multi-instance behavior, and cold starts.

**Remember:** **A source transaction protects operations managed by the source's transaction manager; external caches have independent state and lifecycles.** A DB commit does not automatically invalidate caches, a cache ACK does not prove DB commit, and an after-commit callback is not inherently crash-recoverable. Good design starts from the authoritative source, defines freshness contracts and ACK points, and then adds invalidation/outbox, versioning/fencing, TTLs, and observability so copies converge safely.
