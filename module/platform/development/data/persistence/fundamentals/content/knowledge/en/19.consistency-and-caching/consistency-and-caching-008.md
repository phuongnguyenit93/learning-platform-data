# Distinguishing Application Caches from Internal DBMS Buffers

In the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, two mechanisms often lumped together under the word “cache” actually sit at **two different boundaries**: the **application-managed cache** (*application cache*) and the **data-page buffer managed by the database management system** (*database buffer pool/page cache*). Both reduce data-access costs, yet differ in storage location, data unit, refresh behavior, transaction relationship, and consistency risks.

The key point: **an application cache can return a stale value without ever querying the database**, whereas **a database buffer pool usually only determines whether a data page comes from database RAM or must be read from storage**. Having a page present in the buffer **does not mean** the database skips MVCC, locking, isolation rules, or transaction processing.

This lesson helps Java developers choose the right optimization tier, identify the *source of truth*, design cache invalidation, and avoid confusing low latency with consistency or durability guarantees.

## 1. Two Types of Caches Solve Two Different Problems

An **application cache** stores results meaningful to the application: a `ProductView` object, product list, configuration, computed result, token, or aggregated metrics. It may live in JVM RAM (e.g., Caffeine), in a network-shared store (e.g., Redis), or in intermediate tiers. On a *cache hit*, the application **may send zero SQL** for that read.

A **database buffer pool** stores data or index pages (*page/block*) that the database needs to execute SQL. For example, PostgreSQL has `shared_buffers`; MySQL's InnoDB has `buffer pool`. On a *buffer hit*, the database **still executes the query** and applies transaction mechanics, simply avoiding fetching that page from slower storage.

| Criterion | Application Cache | Internal DBMS Buffer |
| --- | --- | --- |
| **Who manages it?** | Application code, cache library, or external cache service. | Database engine and related storage subsystems. |
| **Unit of data** | Key-value, DTO, query result, object, aggregate. | Data pages, index pages, and internal structures. |
| **Does a hit send SQL?** | Usually **no**, if served straight from cache. | **Yes**: SQL still executes inside the DBMS. |
| **Refresh** | TTL, eviction, invalidation, key update, events, or app logic. | Engine loads, replaces, marks dirty, and flushes pages via its own algorithms. |
| **Consistency** | Determined by application design; can serve stale data. | Governed by DBMS transaction/MVCC/locking mechanisms. |
| **Authoritative source?** | Usually no; requires explicit design if architecture differs. | Page cache is not an independent source; durable data and logs belong to DBMS. |
| **On cache loss** | Cache miss, reload/recompute needed; can spike DB load. | DB re-reads pages from storage, using recovery if needed. |
| **Primary optimization** | Fewer DB requests, network round-trips, query CPU, DTO building. | Less storage I/O while DB processes SQL. |
| **Costs** | Extra RAM, multi-instance sync, stale risk, invalidation logic. | DB host RAM, eviction/dirty pages, checkpoints, memory contention. |

These two layers **do not replace one another**. An app may skip SQL thanks to Redis; when Redis misses, SQL hits the DB, which may read most pages from `shared_buffers`. One request can touch multiple cache tiers along the same path.

## 2. Tracing One Read from Java to Storage

Suppose an API fetches public info for product `BOOK-1`:

```text
HTTP GET /products/BOOK-1
       |
       v
Java ProductService
       |
       +-- Check application cache by key product:BOOK-1
       |       |
       |       +-- HIT ----> Return DTO, send no SQL
       |       |
       |       +-- MISS
       |             |
       |             v
       |        JDBC / JPA / SQL
       |             |
       |             v
       |        Database engine
       |             |
       |             +-- Page in DB buffer: read from DB RAM
       |             |
       |             +-- Page not in buffer:
       |                     read via OS/filesystem/storage
       |             |
       |             v
       |        Execute query, map DTO
       |             |
       |             +-- Optionally store DTO in app cache
       |             |
       v             v
            Return HTTP response
```

Case 1: application cache hits; the database never receives that read. DB query count metrics drop.

Case 2: application cache misses; the database executes SQL. If the DB buffer hits, the query avoids some storage reads yet still checks query predicates, privileges, MVCC snapshots, joins/sorts, and sometimes waits on locks.

Case 3: both layers miss; the DBMS must load data or index pages. **Even then, I/O from the database to the filesystem may be served from the OS page cache**, not necessarily turning into physical SSD/HDD accesses.

Therefore, distinguish **application cache hit ratio**, **database buffer hit ratio**, **OS cache hit**, and **physical disk reads**. No single “99% cache hit” number represents all of them.

## 3. Inside the Database: Clean Pages, Dirty Pages, and Write Lifecycle

Databases cache data/index pages in memory for reuse. Conceptually, a page in the buffer can be:

- **Clean page:** an in-memory copy with no pending modifications needing to be written back to primary storage per engine state.
- **Dirty page:** in-memory contents modified and needing to be flushed back to the appropriate storage area.
- **Pinned/active page:** a query is currently reading or updating it, so the engine coordinates page replacement/latching and access state.

A write transaction generally follows this outline:

```text
UPDATE inventory ...
       |
       v
DB reads/locates pages (usually via buffer pool)
       |
       v
Modifies page state in memory
       |
       +--> Writes WAL/redo log per DBMS protocol
       |         |
       |         +--> Syncs log to commit point per policy
       |                       |
       |                       +--> Returns COMMIT success
       |
       +--> Dirty pages may flush to data files LATER
                 (checkpoint/background writer/flush)
```

Crucially, **durability does not require the database to synchronously flush every dirty data page before confirming each transaction**. In engines using write-ahead logging (WAL/redo), recovery logs are written per required rules; dirty pages can flush later and recover from logs on crash. Exact mechanics depend on the DBMS and configuration.

This differs vastly from an application cache: a `ProductView` in Redis does not become part of PostgreSQL's WAL and recovery mechanism. An application cache can vanish completely on restart without necessarily losing committed business data in the database.

**Durability warning:** do not assume “page in database RAM” means “data is safe.” Nor assume “transaction committed while data page is not yet flushed” means “transaction will definitely be lost.” Inspect WAL, sync, filesystem, storage, and replication guarantees per deployment config.

## 4. DB Buffers Are Not Query-Result Caches

A common misconception is: “If PostgreSQL has `shared_buffers`, running the same `SELECT` again pulls the SQL result straight from RAM without computing.”

Normally **that is not how it works**. PostgreSQL's buffer cache holds **data/index blocks**, not full result tables for a `SELECT` to skip SQL execution next time. SQL still runs through the steps needed to build results matching the current query's snapshot and parameters.

Example:

```sql
SELECT id, price, updated_at
FROM products
WHERE category_id = 15
  AND status = 'ACTIVE'
ORDER BY updated_at DESC
LIMIT 20;
```

When relevant index/table pages sit in the buffer, the query runs faster. Still, the database must identify the 20 matching rows as of read time, follow an execution plan, check MVCC visibility, and sort or leverage indexes accordingly.

Meanwhile, an application cache can store **those 20 result rows** directly under a key like `products:category:15:active:sort:updated_desc:page:1:v2`. A hit skips SQL entirely, at the risk of a stale list when products change status or price.

**ORM library query caches** or dedicated result-cache tiers are another mechanism altogether. Do not extrapolate “app-level query cache” behavior to “database buffer pool” behavior.

## 5. Cache Layers Across the Java and Database Ecosystem

In a Java/JPA application, multiple intermediate memory layers can exist:

| Layer | Example | Typical Scope | Source of Staleness |
| --- | --- | --- | --- |
| In-JVM cache | Caffeine, TTL-backed maps | One process / application instance. | Another instance writes DB; missed invalidation; unexpired TTL. |
| Distributed cache | Redis or shared cache service | Multiple instances sharing cache. | DB updated without deleting/updating key; delayed/lost events. |
| JPA first-level cache | `EntityManager` persistence context | One persistence context/transaction per lifecycle setup. | Managed entity may not reflect external commits. |
| JPA second-level cache | ORM-configured entity/collection cache | Shared across sessions, scope depends on provider. | Direct SQL writes or paths bypassing cache; concurrency strategy config. |
| ORM query cache | Cached query results when enabled/supported. | Specific provider/cache region. | Hard to determine all affected result sets on mutation. |
| DB buffer pool | PostgreSQL `shared_buffers`, InnoDB buffer pool | One database instance/engine. | Not application invalidation staleness; governed by engine concurrency protocols. |
| OS page cache | Kernel file cache | Operating system / storage host. | OS/filesystem coherence and flush mechanics, not DTO TTLs. |
| Disk or controller cache | Device/controller cache | Hardware/storage backend. | Flush/power-loss guarantees, not API rules. |

Some layers are **physical caches**, while others are **identity maps/entity state trackers**. They differ in APIs, lifecycles, and guarantees. Avoid using “cache” as a blanket label for every memory structure.

### What Is Special About JPA First-Level Cache?

Inside one persistence context, JPA typically keeps the same managed entity per identity for object identity and dirty checking. Example:

```java
ProductEntity first = entityManager.find(ProductEntity.class, 42L);
ProductEntity second = entityManager.find(ProductEntity.class, 42L);

// Within the same persistence context, usually first == second.
// Does not mean that entity automatically sees commits
// from another transaction.
```

JPA offers `refresh()`, `clear()`, and lock modes to manage state as needed. Yet refreshing does not alter transaction isolation: a transaction with a fixed snapshot still obeys that snapshot's visibility rules.

If native SQL or a batch job updates the DB while a persistence context still holds the old entity, re-reading inside the same context may not reflect the change as expected. That is an **ORM-layer issue**, not “PostgreSQL buffer pool returning a wrong page.”

## 6. DBMS Consistency and Application Cache Freshness Are Two Separate Axes

Inside the database, read consistency depends on isolation level, snapshots/MVCC, locks, and transaction state. The application cache decides **whether the database is even asked for a new snapshot**.

Suppose a product's initial price is 100,000 VND:

```text
T0: Database price = 100.000
T1: Request A reads DB and caches product:42 = 100.000, TTL 60s
T2: Transaction B UPDATE price = 120.000; COMMIT
T3: Request C reads application cache → 100.000 (stale)
T4: Cache expires; next read hits DB → 120.000
```

Transaction B committed cleanly, and the DB buffer can hold the updated page, yet request C **never queried the DB** and got the old price. Enlarging `shared_buffers` **cannot fix** this.

Conversely, if request C queries the DB inside a previously started `REPEATABLE READ` transaction, the DB may return old snapshot data **strictly honoring its isolation level**. That is not an application cache bug. To understand a read result, ask:

1. Which **cache** served the read?
2. Was any SQL sent?
3. Did SQL run on primary or a replica?
4. What isolation level and snapshot timestamp did the transaction use?
5. How fresh does the business rule require the data to be?

**Application stale cache**, **replica lag**, and **old transaction snapshots** are three distinct causes producing identical-looking “stale” UI data, each requiring a different fix.

## 7. When Should You Add an Application Cache?

Do not add Redis or JVM caches just because the database occasionally spikes in latency. Tuned SQL, proper indexes, and effective DB buffer usage may already suffice.

An application cache helps when:

- Many requests read **the same result set** and it changes infrequently.
- Query, join, aggregation, serialization, or round-trip costs outweigh cache management overhead.
- Requirements tolerate a defined update lag.
- Sufficient RAM and operational budget exist for the cache.
- Keys, TTLs, invalidation, authorization, and cache-miss handling can be cleanly specified.

Data typically suited for caching:

| Data | Cache Suitability | Condition |
| --- | --- | --- |
| Slowly changing public catalogs/metadata | Often good. | TTL or invalidation on config change. |
| Product info for listing pages | Can be good. | Define acceptable staleness; guard prices/promos. |
| CPU-heavy non-real-time summary reports | Often good. | Include data cutoff timestamp and refresh policy. |
| Inventory/limits **deciding order acceptance** | Never use cache as final authority. | Use DB transactions/conditional updates to decide. |
| Monetary balances or security-critical permissions | Extreme caution required. | Ensure authoritative reads for sensitive decisions. |
| User tokens/permissions | May need specialized caching. | Short TTL, revocation, tenant isolation, data security. |

Evaluate caching by **business correctness and total cost**: shaving a few milliseconds is not worth overselling stock or honoring revoked permissions.

## 8. Common Application Cache Strategies

### 8.1. Cache-Aside (Lazy Loading)

The application reads cache first; on miss, reads DB and fills cache. On updates, typically writes DB and **invalidates** cache after commit:

```text
READ:
  cache.get(key)
      | hit  -> return cached DTO
      | miss -> SELECT from DB
                cache.put(key, DTO, TTL)
                return DTO

WRITE:
  BEGIN
  UPDATE DB ...
  COMMIT
  cache.evict(affected keys)    (best effort)
```

Pros: caches only actively read data, straightforward. Cons: must track affected keys and handle stale entries, lost invalidations, or concurrent reads during writes.

### 8.2. Write-Through

The application goes through a component responsible for writing both the data source and cache under a defined protocol. The goal is updating cache along the write path, yet **there is no automatic distributed transaction** between Redis and PostgreSQL. If DB update succeeds and cache update fails, recovery is required.

Never claim “write-through is always strongly consistent” from its name alone. Consistency depends on operation ordering, retries, and atomicity coordination.

### 8.3. Write-Behind / Write-Back

The application writes to a cache or queue first; DB persistence happens asynchronously later. This can lower write latency but alters **the temporary authoritative holder**, durability, and data-loss exposure if the cache/worker fails.

For orders, payments, inventory limits, or operations needing immediate durable writes, **never adopt write-behind just for speed** without a durable log/queue, recovery protocol, and explicit loss model.

### 8.4. Read-Through and Refresh-Ahead

Read-through delegates miss loading to the cache layer/provider; refresh-ahead proactively refreshes before TTL expiry. They reduce boilerplate or misses, yet do not automatically solve read/write races, lost eviction events, or version conflicts.

| Strategy | Advantage | Main Risk |
| --- | --- | --- |
| Cache-aside | Transparent, flexible, widespread. | Stale keys, invalidation, cold misses, fill races. |
| Write-through | Updates cache on write path per protocol. | Partial-step failures, no DB + cache atomicity. |
| Write-behind | Can reduce write latency. | Data loss before DB write; hard ordering and retries. |
| Read-through | Clean application read calls. | Provider hides load logic; still needs consistency rules. |
| Refresh-ahead | Reduces misses before key expiry. | Refreshed values may go stale or create background load. |

## 9. Java Example: Cache-Aside for `ProductView`

To avoid mixing caching logic with business authority, treat the repository as the authoritative read source and cache strictly as a display optimization.

```java
import java.math.BigDecimal;
import java.util.Optional;
import java.time.Duration;

public record ProductView(
        String sku,
        String name,
        BigDecimal displayPrice,
        long version
) {
}

public interface ProductReadRepository {
    Optional<ProductView> findForDisplay(String sku);
}

public interface ProductCache {
    Optional<ProductView> get(String key);
    void put(String key, ProductView view, Duration ttl);
    void evict(String key);
}

public final class ProductReadService {
    private static final Duration TTL = Duration.ofSeconds(30);
    private final ProductReadRepository repository;
    private final ProductCache cache;

    public ProductReadService(
            ProductReadRepository repository, ProductCache cache) {
        this.repository = repository;
        this.cache = cache;
    }

    public Optional<ProductView> findForDisplay(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        String key = "product:view:v1:" + sku;
        Optional<ProductView> cached = cache.get(key);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<ProductView> loaded = repository.findForDisplay(sku);
        loaded.ifPresent(view -> cache.put(key, view, TTL));
        return loaded;
    }
}
```

This code is an **interface illustration**, not tied to Caffeine or Redis specifically. A real implementation must decide:

- **TTL** and key naming including the **cache schema version** (`v1` here), distinct from the product's business `version`.
- Whether to cache “not found” (*negative caching*) and for how long.
- Whether cache errors fail requests or fall back to DB.
- Whether a thousand concurrent misses hit the DB or use single-flight/load coalescing.
- Serializer/schema evolution, tenant-scoped key namespaces, and eviction.
- Cache capacity limits to prevent JVM heap exhaustion or runaway Redis costs.

This example **does not promise linearizable reads**. A 30-second TTL means data can be stale **at least in some situations up to roughly that window**, and longer if refresh logic, clocks, or failure paths prolong old values. TTL is not a strong consistency protocol.

## 10. When Updating Data: Why Tie Invalidation to Commit?

Suppose an admin updates a product price. Operation ordering matters:

```text
Wrong:
  1. cache.evict(productKey)
  2. DB UPDATE price ...
  3. Transaction rolls back
  → cache cleared unnecessarily; another request may reload old price.

More common:
  1. BEGIN
  2. UPDATE price ...
  3. COMMIT
  4. cache.evict(productKey)
  → Do not invalidate before DB confirms commit.
```

In Spring, you can attach an action **after commit** to avoid evicting before the transaction finishes:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class ProductWriteService {
    private final ProductWriteRepository writer;
    private final ProductCache cache;

    public ProductWriteService(ProductWriteRepository writer,
                               ProductCache cache) {
        this.writer = writer;
        this.cache = cache;
    }

    @Transactional
    public void changeDisplayPrice(String sku, java.math.BigDecimal price) {
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        writer.updateDisplayPrice(sku, price); // Runs in this transaction.

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cache.evict("product:view:v1:" + sku);
                }
            }
        );
    }
}
```

`ProductWriteRepository` is an illustrative port. The code assumes **transactions are Spring-managed and synchronization is active**; ensure invocations pass through the proper transaction proxy/manager. Verify that `UPDATE` actually affected the expected row, permissions, and version per use-case requirements.

**Critical limitation:** `afterCommit()` is only an in-process callback. If the database commits yet the JVM crashes before the callback runs, the cache may still keep the old price. If the callback throws, the database **cannot roll back an already completed commit**. Thus this pattern suits bounded staleness with cache TTL/fallback; it **does not guarantee atomic sync** between DB and cache.

If invalidation must survive crashes, write an **outbox event** inside the same DB transaction, then have a worker dispatch invalidation and retry until processed. Consumers must be idempotent and detect duplicate events. Outbox cuts lost-event risk, yet **does not eliminate lag between commit and cache refresh**, and event ordering still needs handling.

## 11. Race Condition: Deleting Cache After Commit Can Still Reload Stale Data

Consider this cache-aside timeline:

```text
T1: Reader A cache MISS
T2: A SELECT DB → ProductView(price=100, version=7)
T3: Writer B UPDATE price=120, version=8; COMMIT
T4: B EVICT cache key product:42
T5: A PUTs old result (price=100, version=7) into cache
T6: Reader C cache HIT → price=100 even though DB is 120
```

“UPDATE then DEL Redis” **is insufficient to stop an in-flight read miss** from writing stale data back after deletion. With a long TTL, users keep receiving old prices for a considerable time.

Options depending on consistency requirements:

1. **Accept bounded staleness:** short TTL and explicit refresh policy; use when data is display-only and drives no critical decisions.
2. **Bypass cache on critical decisions:** read/write directly at the authoritative source in a transaction or use conditional DB ops; never trust cached stock to approve orders.
3. **Version-aware publication:** attach revision/sequence to each cached value and accept writes only if they do not overwrite newer revisions; version checks must be **atomic at the cache** and all writers must comply.
4. **Versioned keys with verified revision:** keys embed version, yet you need **current version from a sufficiently fresh source** or a reliable revision-publication mechanism; versioned keys alone do not remove staleness if clients read stale version pointers.
5. **Event/outbox sync with ordering:** events carry ID/revision, consumers never apply older invalidations or values over newer revisions; include retries and backlog monitoring.
6. **Introduce a shared lock/coordination protocol** if strict consistency is required; weigh overhead and failure modes. In many cases, omitting caching on critical write paths is simpler and safer.

**No `DEL key` after `COMMIT` automatically gives strong consistency across two independent stores.** Designs must state tolerable staleness, failure behaviors, and how stale states are detected.

## 12. TTL, Eviction, and Business Invariants

**TTL (time to live)** is the entry lifetime bound under cache contracts. It helps caches self-heal when invalidation is missed, though its limits must be clear:

- **TTL is not transaction isolation.** Two clients can see two different values at the same instant.
- **Eviction is not invalidation.** Eviction can stem from memory pressure or LRU/LFU algorithms; invalidation is an intentional demand when source data changes.
- **Never rely on TTL to enforce invariants:** if only 1 unit remains while an unexpired cache claims 5, the stock-holding SQL must still enforce `available >= quantity` at write time.
- **Short TTL raises misses and DB load**, long TTL widens stale windows. Measure both cost and product-tolerable staleness.
- **Absence (negative caching)** can also go stale: a newly added product can remain hidden behind a “missing” key until TTL expires.
- **Multi-key dependencies** are harder than single keys: e.g., a price change must refresh detail views and multiple category lists. Missing one key leaves screens inconsistent.

For time-sensitive pricing such as FX rates applied at checkout, typically persist **the applied price/rule snapshot inside the transaction**, rather than reading a cache that can shift between page view and payment.

## 13. JVM Caches, Redis, and Multi-Instance Scale

An in-JVM cache is fast because there is no network round-trip to a cache server. However, each instance keeps an independent copy:

```text
Pod A: product:42 = version 7
Pod B: product:42 = version 8
Pod C: product:42 = uncached
Database: product:42 = version 8
```

Users switching pods can get different answers. Invalidation events must reach **every relevant instance**, or instances must rely on short enough TTLs/suitable consistency policies. Autoscaling and rolling deploys can leave pods with divergent caches.

Redis or a shared cache lets instances read the same key, while adding **networking, connections, latency, server memory, and a new operational failure point**. When Redis is unavailable, decide: return errors, fall back to stale-risk local caches, or fall back to DB with concurrency caps?

| Aspect | JVM Cache | Distributed Cache |
| --- | --- | --- |
| Key lookup latency | Typically very low inside one process. | Involves network or IPC round-trip. |
| Multiple pods | Each pod has its own copy. | Shared cache state across pods. |
| Invalidation | Needs fan-out/events to every pod or TTL. | Central key eviction, still has races/failures. |
| Pod restart | Loses that pod's cache, cold start. | Shared cache can survive. |
| Cache service outage | Unaffected for surviving local caches. | Can trigger widespread misses/timeouts across pods. |
| Auth and sensitive data | Exposure inside process RAM/logs/snapshots. | Adds network auth, ACLs, TLS, key/tenant isolation. |

Some systems run **two cache layers**: local L1 and Redis L2. This boosts hit rates yet complicates invalidation, ordering, and observability. For high-consistency data, more cache layers do not automatically improve guarantees.

## 14. Cache Stampede and Cold Start: When Optimization Overloads the Database

Application caches are added to reduce query counts. Yet when many keys expire simultaneously, queries can spike:

```text
10,000 requests reading one HOT key together
               |
        TTL just expired
               |
      10,000 cache MISSes
               |
        10,000 SQL queries?
               |
          DB overloaded
```

This is **cache stampede/thundering herd**. Countermeasures:

- **Single-flight/load coalescing:** one request loads the key while others await the same result. Across pods, JVM-level coalescing only deduplicates within each pod.
- **TTL jitter:** spread expiration timestamps to avoid synchronized misses.
- **Refresh-ahead:** proactively refresh hot data before expiry, with caps and version-conflict guards.
- **Stale-while-revalidate:** return bounded stale data while refreshing in background; **never use for financial/inventory decisions needing latest values**.
- **Admission control and pool limits:** prevent misses from sending unbounded queries to the DB.
- **Pre-warm truly needed data:** preload select hot keys before opening traffic, avoiding warming everything nobody reads.

Making cache a hard dependency for every request can turn a Redis outage into a full service outage. Conversely, letting every miss hit DB unchecked can trigger **cascading failures**. Timeouts, circuit breakers/backpressure, and fallback query caps are essential.

## 15. Configuring DBMS Buffers: When Should You Tune Them?

DBMS caches are not hash maps where apps set TTLs directly. Engines manage buffers with specialized algorithms for specific workloads. Understand parameters within your engine's scope.

### 15.1. PostgreSQL: `shared_buffers` and OS Page Cache

In PostgreSQL, `shared_buffers` is shared memory primarily used to cache data/index blocks accessed via the buffer manager. PostgreSQL also relies on the OS/filesystem, so data may reside in the **OS page cache** outside `shared_buffers`.

Key points:

- Increasing `shared_buffers` can improve hit rates for suitable workloads, while consuming more RAM and altering checkpoint/page-write pressure; bigger is not always better.
- PostgreSQL and the OS both need RAM. Allocating almost all RAM to `shared_buffers` can starve other components.
- `effective_cache_size` is **an estimate for the query planner of available caching**, not an allocation of a buffer of that size.
- `work_mem` serves operations like sorts/hashes per query/operator; **it is not the same as `shared_buffers`**, and raising it carelessly lets concurrent queries exhaust RAM.
- Enlarging buffers will not fix missing indexes, bad query plans, lock contention, or stale data in Redis.

Inspect settings via:

```sql
SHOW shared_buffers;
SHOW effective_cache_size;
SHOW work_mem;
```

Pick final values based on host resources, query patterns, connection counts, I/O traits, and benchmarks; avoid treating one fixed RAM percentage as universal truth.

### 15.2. MySQL/InnoDB: Buffer Pool

InnoDB uses its **buffer pool** to cache data and index pages. It manages pages in memory and flushes dirty pages via engine redo/checkpoint mechanics. When measuring, distinguish logical buffer reads from physical reads; also evaluate redo log overhead, flushing, RAM pressure, and index usage.

Commonly checked settings/metrics include:

```sql
SHOW VARIABLES LIKE 'innodb_buffer_pool_size';
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_read_requests';
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_reads';
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_pages_dirty';
```

Metric names and reporting vary by engine version and monitoring tools. Never conclude a high cache hit ratio means every query is fast: SQL can still burn CPU, spill temp files, wait on locks, or scan massive page counts even when most pages sit in RAM.

## 16. Measuring Correctly: Which Hit Ratio Rose and What Did the System Gain?

To tell which tier is optimized, inspect app, cache service, database, and storage metrics together.

| Metric | Layer | Question |
| --- | --- | --- |
| Application cache hit/miss ratio | JVM/Redis/ORM cache | How many requests are answered without asking DB? |
| Cache latency p50/p95/p99 | JVM/Redis | Is cache actually faster than reading DB? |
| Eviction/expiry/invalidation count | Cache | Are keys dropped by TTL, memory pressure, or updates? |
| Cache fill latency and concurrent misses | Cache + repository | Are there stampedes, stale fills, or slow refreshes? |
| SQL count/request and SQL time | App + DB | Did cache cut round-trips and query load? |
| DB buffer hit/read | DBMS | How many block accesses are served by the buffer manager? |
| OS/storage read latency, IOPS, throughput | OS/hardware | Did physical accesses and I/O waits actually drop? |
| CPU, lock waits, temp files, WAL/flush | DBMS | Is the bottleneck outside page loading? |
| Connection pool active/pending/wait | Java | Did DB demand fall or just shift queues elsewhere? |
| Staleness age, invalidation lag, consistency errors | End-to-end | Does client data meet freshness SLAs? |

### PostgreSQL: Distinguishing Block Hits from Reads

Example database-level stats query:

```sql
SELECT
    datname,
    blks_hit,
    blks_read,
    ROUND(
        100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0),
        2
    ) AS buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

A per-table view:

```sql
SELECT
    relname,
    heap_blks_hit,
    heap_blks_read,
    idx_blks_hit,
    idx_blks_read
FROM pg_statio_user_tables
ORDER BY heap_blks_read DESC
LIMIT 20;
```

These are **cumulative statistical counters**, not latency of a single query. Measure **deltas over matching intervals**, noting counter resets and restarts. They also **do not measure application cache hits**.

Important: in PostgreSQL, `blks_read` counts blocks read into the buffer manager; part of those may be served by the OS page cache, so **never equate `blks_read` with physical disk I/O**. Combine with OS/storage metrics when diagnosing actual hardware bottlenecks.

To tune a specific SQL query, inspect execution plans and query metrics such as `EXPLAIN (ANALYZE, BUFFERS)` in allowed environments. Note `ANALYZE` actually executes the statement; for DML with side effects, wrap in controlled transactions/environments before running.

### High Hit Ratio Can Still Be Slow

Suppose buffer hit ratio reaches 99%, yet every request scans millions of blocks to filter 10 rows. A pretty hit rate does not shrink **the amount of work**. Fixing indexes or query plans may help far more than adding RAM. Similarly, Redis might have a 95% hit rate while the hottest key returns huge JSON; transfer and deserialization costs stay high.

**The ultimate yardstick** is latency, throughput, error rates, resource cost, and **data correctness/freshness** per business rules—not one isolated hit percentage.

## 17. Real-World Case: Displaying Prices vs. Finalizing Orders

Suppose an e-commerce system wants fast price display yet must never accept orders based on stale inventory.

**Display read path:**

```text
GET /products/BOOK-1
  -> ProductView cache (name, description, displayPrice)
  -> 30s TTL / evict on content-change event
  -> Return value and update timestamp if needed
```

If policy permits display prices to lag up to a defined window, caching is sensible. Document rules for when prices change just after a user saw the old price.

**Order-finalization write path:**

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND status = 'ACTIVE'
  AND available >= :quantity;
-- Must verify exactly 1 row was updated.

-- Lock price per policy on authoritative data,
-- write order and applied price snapshot in the same transaction.
-- If any step fails: ROLLBACK.

COMMIT;
```

The SQL is an **illustrative skeleton**; `:quantity` and `:sku` are parameters code must bind. A complete use case also prevents duplicate `request_id`s, checks permissions, persists order records, handles ambiguous commits, and specifies the authoritative pricing source.

Order finalization never relies on cached `available` to approve sales; the database checks directly on write. If the price changed since display, the app enforces product policy: reject and request re-confirmation, or honor a committed quote policy. Never solve pricing rules by “raising TTL” or “enlarging `shared_buffers`.”

**One data type can have two read contracts**: fast display and accurate transactional decision-making. That is usually far saner than forcing the entire system onto one cache strategy.

## 18. Security and Tenant Boundaries in Application Caches

Databases can enforce user privileges, row-level security, or `tenant_id` predicates in SQL. Yet if an app returns a DTO straight from cache under a key containing only `product_id`, it can **completely bypass SQL permission checks**.

Dangerous example:

```text
Cache key: invoice:123
Tenant A reads invoice 123 → cache stores A's invoice
Tenant B requests invoice 123 → cache HIT
Without permission/tenant checks at the cache boundary:
  Tenant B can receive Tenant A's data
```

Safeguards:

- Keys or namespaces must include **required tenant/permission scopes**; never trust unverified tenant claims from clients.
- Sensitive data needs clear caching policies, suitable lifetimes, access controls, encryption in transit/at rest, and deletion compliance.
- Avoid putting tokens, passwords, credentials, or unnecessary PII into keys/logs/metrics; keys often appear in observability tools.
- Permission changes or deletions must flow into invalidation policies; a long TTL may violate permission-revocation mandates.
- If caching complex permission-scoped data, consider **bypassing cache** or keying by security context with extra verification before returning data.

A blazing-fast cache hit that crosses permission boundaries is a security bug, not a performance win.

## 19. Testing Failure Modes of Each Cache Tier

Benchmarking 1,000 `GET`s on the same key only proves hits are fast; it does not prove invalidation and recovery are safe.

| Scenario | What to Observe |
| --- | --- |
| Cold cache, populated DB | Cache miss reads DB, populates key, returns right data. |
| JVM/Redis cache cleared or restarted | Valid fallback exists, zero business data lost from DB. |
| Price changed then committed | Fresh requests meet freshness policy; invalidation or TTL works. |
| DB write fails/rolls back | Never publishes new value as if committed. |
| Reader loads old data after writer evicted | Identifies stale-fill race and verifies mechanism/acceptable bound. |
| Two update events arrive out of order | Never lets older revision overwrite newer revision if monotonic contract applies. |
| Invalidation event dropped | TTL or reconciliation clears staleness within target bound. |
| Multiple pods cache different copies | Measures cross-pod divergence and verifies invalidation fan-out. |
| Thousands of concurrent cache misses | DB does not collapse from stampede; concurrency caps/backpressure hold. |
| Read replica lags right on cache miss | Never treats stale replica data as latest for sensitive workflows. |
| DB process crash/restart | DB recovers committed data per policy; cache may be cold or stale depending on failure order. |
| Tenant permissions change while key lives | Never leaks wrong-tenant data or keeps honoring revoked permissions. |

For concurrency integration tests, use **two independent DB connections** and explicit synchronization points controlling read, commit, invalidation, and cache-put timing. Pure unit tests with mocks verify `evict()` was called, yet **cannot reproduce** interleavings causing stale fills, replica lag, or lost events.

### Testing Observable Freshness

If the product allows display data to lag up to a window, write a measurable **staleness SLO**: e.g., “95% of reads reflect updates within 2 seconds; all keys refresh within a defined maximum bound when infrastructure is healthy.” Numbers must come from business requirements with documented exceptions, not treating sample values as universal standards.

Capture `updated_at` or revisions from the data source and compare with revisions received by clients; avoid relying on unsynchronized clocks across two machines for absolute timing assertions.

## 20. Checklist for Optimizing the Right Layer

Before adding DB RAM or introducing Redis, answer:

1. **Where is the real bottleneck?** DB round-trips, query CPU, physical I/O, locks, serialization, mapping, or cache service?
2. **What kind of data?** Display, aggregates, permissions, inventory, or balances? Is staleness allowed?
3. **Who is the authoritative source?** App cache or database, and what happens on cache miss/failure?
4. **Do cache keys capture full context?** Tenant, locale, filters, permissions, schema version, pricing rules?
5. **Who has write authority?** Do all APIs/jobs/consumers emit invalidations or bump revisions under the same protocol?
6. **When is a write considered successful?** After DB commit, cache write, replica ACK, or event consumer? What is promised to clients?
7. **Can invalidations be lost?** Are TTL, outbox/retries, revision checks, or reconciliation in place?
8. **Have stale-fill races and event ordering been tested?** Across multiple transactions and multiple pods?
9. **Does the system survive cache outage?** Are DB fallbacks rate-limited to prevent cascading failures?
10. **What metrics are tracked?** Cache hits, SQL/request, DB buffer hits, physical I/O, p95/p99, staleness age, resources, and errors.

If DB buffer hits are high yet SQL is still slow from scanning many rows, examine queries/indexes. If DB load is light while network round-trips and serialization dominate repeated reads, app caching helps. If stale data corrupts transactions, fix **the consistency contract**, not just the caching algorithm.

## 21. Self-Check Questions

**Question 1.** An API gets a Redis cache hit and returns the result without sending SQL. Did PostgreSQL's `shared_buffers` participate in that read?

**Not directly.** Redis served the data at the application layer; no SQL reached PostgreSQL, so the DB buffer did not service that read.

**Question 2.** PostgreSQL reports a 99% buffer hit ratio. Does that mean 99% of HTTP requests never touch the database?

**No.** That ratio measures the DBMS buffer manager layer, not the application cache hit ratio. Many SQL queries may still execute and read millions of blocks from DB RAM.

**Question 3.** Why does `blks_read` in `pg_stat_database` not equal physical SSD reads?

Because blocks PostgreSQL reads into its buffer may be served by the **OS page cache** without touching physical drives. Measuring real disk I/O requires OS/storage metrics.

**Question 4.** Transaction B committed a price change from 100 to 120, yet Java returns 100 for 20 seconds. Did the database transaction definitely fail?

**No.** The application cache may hold the old price despite DB commit. Also check replica lag or old snapshots if SQL ran. Identify which tier served the result before concluding.

**Question 5.** Should `available` in Redis be used to confirm a purchase of 4 items when cache says 5 remain?

**Never as the final decision** if the database is authoritative for inventory. Reservations require `UPDATE ... WHERE available >= 4` or an equivalent concurrency protocol inside a DB transaction.

**Question 6.** After `COMMIT` then `DEL key`, can the cache hold stale data again?

**Yes.** A request that read the old price from DB before commit and populated cache after `DEL` can recreate the stale entry. Either bounded staleness must be acceptable or stronger versioning/invalidation protocols are needed.

**Question 7.** JPA `EntityManager.find()` returns the same previously loaded managed entity even though another transaction updated the DB. Should we immediately enlarge PostgreSQL `shared_buffers`?

**No.** That is likely persistence-context/first-level-cache and transaction-snapshot behavior. Look at `refresh()`, clearing context, locking, or isolation rather than tuning DB RAM to fix stale managed entities.

**Question 8.** Data disappears from Redis after a restart while committed rows remain in PostgreSQL. Is this business data loss?

**No**, if PostgreSQL is authoritative and Redis holds only reconstructible copies. It is a cache miss/cold start; watch for DB load spikes and recovery capacity.

## Conclusion

**Application caches** primarily **avoid repeating read work across application and database layers** by storing DTOs or keyed results. **DBMS buffers** **execute SQL more efficiently** by keeping data/index pages in RAM while still obeying transactions, MVCC, locks, WAL, and database recovery. The two layers solve different problems and carry different metrics.

In Java, start from **the authoritative data source, required freshness, and business invariants**, before deciding on JVM caches, Redis, or database buffer/index/query tuning. For transaction-approving data, protect final checks at the authoritative write boundary. For data permitted to be stale, combine TTL, invalidation, failure handling, race tests, and metrics to prove the trade-off remains acceptable.
