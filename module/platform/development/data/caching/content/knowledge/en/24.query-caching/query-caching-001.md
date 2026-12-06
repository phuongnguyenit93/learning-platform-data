# Distinguishing Application Cache from Internal Database Buffers

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **application-level query result caches** (Caffeine, Redis, Spring Cache) from a **database buffer pool/buffer cache**, OS page cache, plan cache, and a true result cache system.
- Explain why a **database cache hit** does not mean "no SQL execution," whereas an **application cache hit** can avoid the entire database round trip.
- Read PostgreSQL `shared hit/read`, `pg_stat_database`, and MySQL InnoDB buffer pool metrics without mistaking logical page accesses for requests or physical I/O.
- Design cache keys from parameterized queries, tenant, permissions, locale, filters, sorting, and pagination; account for cardinality costs and data-dependent invalidation.
- Analyze the impact of MVCC, transactions, replication lag, TTL, stale refill, and concurrency on cached data correctness.
- Calculate load across tiers using **different hit-ratio denominators**, and determine when to optimize indexes/SQL/buffer pools versus when to add Redis/Caffeine.
- Practice with Spring Cache, SQL `EXPLAIN (ANALYZE, BUFFERS)`, monitoring, canaries, and correctness/failure test suites.

## 1. Same Word "Cache," Different Things Stored

In the **DATA_CACHING** module, caching aims to reduce latency and origin load while controlling correctness, freshness, and capacity. When a query API runs faster after a few calls, **several completely different caching mechanisms** may be involved.

For example, an endpoint reading a list of active products:

```http
GET /api/v1/products?tenant=t9&category=desk&page=0&size=20
```

The application executes an SQL query filtering by tenant, category, published status, pagination, and sorting. The second response may be faster because:

1. **Caffeine L1** in the JVM already holds the DTO list and skips Redis/SQL.
2. **Redis L2** holds the result shared across multiple instances; the application does not run SQL.
3. **Database buffer pool** already holds the required index/data pages in RAM; the database **still receives and executes the SQL**.
4. **OS page cache** lets the database's file reads avoid waiting on physical storage as on the first run.
5. **Plan cache/prepared statement** reduces part of the parse/plan work, but the executor **still runs the query**.
6. **Database-side result cache**—if the specific DBMS/engine has one and it is enabled—can reuse results, under rules unlike those of a buffer pool.

Therefore, the question must be: **"What is cached, where, who is responsible for keeping the data accurate, and which cost is actually eliminated?"**

## 2. Path and Scope of Each Cache

```mermaid
flowchart TD
    U[API request] --> A[Spring service]
    A --> L1{Caffeine L1 valid hit?}
    L1 -->|Yes| R[Return DTO]
    L1 -->|No| L2{Redis L2 valid hit?}
    L2 -->|Yes| F[Populate L1 then return DTO]
    L2 -->|No| Q[Database SQL execution]
    Q --> P[Parse / optimize / execute]
    P --> B{Needed page in DB buffer pool?}
    B -->|Yes| M[Read data/index page from DB RAM]
    B -->|No| O[Read from OS cache or storage]
    O --> M
    M --> V[MVCC / predicates / joins / aggregate / sort]
    V --> C[DTO with sourceVersion]
    C --> L2
    C --> L1
```

**This diagram is an illustrative model**; not every DB engine executes processing steps in a strict linear pipeline: plans can be reused, queries can run in parallel, and the buffer manager accesses multiple pages, temp files, and other operators. Key takeaways:

- Caffeine/Redis **sit in front of** the SQL dispatch step on the read path.
- The buffer pool lives **inside the database engine**, at the data/index page access level.
- Every SQL query may still have to acquire locks/latches, check MVCC visibility, filter, join, aggregate, serialize results, and transfer data over the network even when all pages are already in RAM.
- An application cache only knows **the values the application chooses to store**; the database manages its buffer pool according to its own demand and algorithms.

An HTTP CDN cache can sit in front of Spring, but that is an **HTTP representation** cache separate from our main topic here; do not mix CDN hit ratios with DB query hit ratios.

## 3. What Does a Database Buffer Pool Actually Store?

Common relational databases use a RAM region to hold accessed **data and index pages (blocks)**. Names and structures vary by DBMS:

- PostgreSQL uses `shared_buffers` and shared buffer management.
- MySQL InnoDB uses the **InnoDB Buffer Pool**.
- Other DBMSs also have their own page/buffer cache mechanisms.

Suppose the B-tree index on the `product` table has index pages and data pages. A single read:

```sql
SELECT product_id, name, source_version
FROM product
WHERE tenant_id = 't9'
  AND product_id = 42;
```

The database may need to:

1. Locate the index page for the key.
2. Traverse several index pages.
3. Read the corresponding heap/data page, depending on index/visibility and query plan.
4. Check tuple visibility against the transaction snapshot, apply predicates, and build the row result.

If the pages are already in the buffer pool, the database can avoid reading them into shared buffers from lower layers. **However, it still performs the required logical steps** to return the correct result for the current transaction.

### A buffer hit is not a result hit

```text
Query A: SELECT price FROM product WHERE id=42;
  - Buffer hit: index page and data page are already in RAM.
  - DB still evaluates valid values/versions and returns the row.

Query B: SELECT price FROM product WHERE id=42;
  - Buffer hit can happen again.
  - DB still executes Query B, unless a separate result cache layer exists.
```

An identical SQL statement executed 1,000 times can cause 1,000 parse/bind/execute cycles (or fewer parse/plan steps if reused), 1,000 network round trips, and numerous visibility checks **even when every page hits RAM**.

### The buffer pool is usually managed automatically

The application does not need to compute a `cacheKey` per page or issue `DEL page:...` on updates. The database engine keeps cached pages consistent with its own write path, WAL/logging, checkpoints, and visibility; it knows when a page has been modified (*dirty*) and when it must be flushed to storage.

A page remaining in the buffer pool **does not mean a transaction is uncommitted or data is not durable**: transaction durability relates to the transaction log/WAL, durability settings, replication, and commit semantics, not "all data pages have been flushed."

## 4. The OS Page Cache Is Not a Query Result Cache

A cache miss in PostgreSQL's shared buffers may cause the engine to request a block from the operating system, yet that block may still reside in the **OS page cache**. In that case, the read does not necessarily generate physical I/O to the SSD.

```text
SQL executor
    |
    v
PostgreSQL shared_buffers
    | miss
    v
OS filesystem cache (depends on I/O path and configuration)
    | miss
    v
Storage device
```

Not every database or setup uses the OS page cache in the same way: some engines may use direct I/O or other filesystem mechanisms. Memory layers, I/O paths, and metrics must be interpreted according to the **actual engine and configuration**.

Key points to remember:

- A **PostgreSQL shared block read** does not by itself prove a physical storage read: the data may already be in the OS cache.
- A **buffer pool hit** eliminates reloading the page into the buffer pool, not query execution CPU, network, or ORM overhead.
- An **application cache hit** can eliminate the entire SQL call for that request, at the added cost of invalidation, memory, serialization, and consistency.

Never treat "1 buffer miss = 1 SQL query miss" or "1 database cache miss = 1 disk I/O" as exact equivalences.

## 5. MVCC, Transactions, and Updating Cached Pages

A common misconception is: "Since the database uses a RAM cache, it can go stale just like Redis, so we have to manually invalidate pages on commit."

In a database with **MVCC**, a record can have multiple versions; a query returns the version valid for its own transaction snapshot and isolation level. The buffer pool stores pages for the storage engine; a page residing in RAM **does not mean the database bypasses transaction visibility mechanisms**.

For example:

```text
T1: Transaction R starts with a snapshot that sees product v7.
T2: Transaction W updates product and COMMITs v8.
T3: R continues to SELECT within the transaction using the old snapshot.
    -> Depending on isolation/snapshot semantics, R may validly see v7.
T4: A new transaction reads again under appropriate semantics.
    -> It can see committed v8 without the application calling DEL on buffer pages.
```

**A hit in the DB buffer pool does not make the database skip MVCC checks.** Conversely, an application cache returning DTO v7 directly may not know the database has committed v8; if returning an older version must be prevented, the application must implement invalidation, a version guard, or read from a sufficiently fresh source.

### Boundaries to distinguish

| Question | Database buffer pool | Application cache |
| --- | --- | --- |
| Who handles page consistency when new data is committed? | Database engine/transaction machinery | Application must define put/evict, events/versions |
| How do snapshot isolation/rollback affect it? | Queries run under database isolation/visibility | A cached DTO does not automatically change with new transaction snapshots |
| Can an older version validly be read? | Yes, depending on the transaction snapshot | Yes, depending on cache freshness policy and version |
| Is business-level invalidation needed? | App does not need to delete individual pages | Usually requires evict/refresh/generation for related changes |
| What about replica lag? | Replica may not have replayed up to the new commit | Cache loaded from a replica can retain old versions longer |

Do not deduce that "the database buffer cache always returns the newest data cluster-wide": database isolation, topology, replication, and transaction snapshots still govern which values are valid to read.

## 6. Plan Cache Differs from Buffer Pool and Result Cache

A **plan cache** or prepared statement/query plan reuse mechanism reduces part of the parse/analysis/planning cost. Depending on the database and driver, plans are stored at the session/backend scope, a shared cache, a statement handle, or another mechanism.

```text
SELECT ... WHERE product_id = ?
          |
          +--> Prepared/plan cache: may reuse the execution plan
          |
          +--> Executor still must run with the new bind value
                    |
                    +--> Buffer pool may hit index/data pages
```

Plan reuse **does not mean** result reuse:

- The same SQL template with `product_id=42` and `product_id=43` may use the same plan yet produce different results.
- Statistics/index/schema changes can invalidate a plan or render it suboptimal.
- Generic plans and custom plans have different trade-offs depending on parameter distribution.
- A query with both a plan cache hit and a buffer pool hit can still consume heavy CPU for joins, sorts, aggregations, and serialization.

In PostgreSQL, prepared statements have per-session plan behavior and generic/custom plan mechanics; you should not claim PostgreSQL has a global SQL result cache by default. In SQL Server or other DBMSs, plan cache organization differs; measure against the specific engine.

## 7. "Database Query Cache" Can Mean Many Things

A request to "turn on the query cache in the database" is **not precise enough**. You need to ask:

1. Do you want to cache **data pages** (buffer pool)?
2. Do you want to cache **execution plans** (prepared statement/plan cache)?
3. Do you want to cache **SQL results** for a query with specific parameters?
4. Do you want a **materialized view** refreshed on a schedule/policy?
5. Do you want to cache results in the **application/Redis**?

### Common distinctions

- PostgreSQL does not provide a general-purpose global SQL query-result cache by default where running the same `SELECT` skips execution. `shared_buffers` is a buffer cache, not a result cache.
- The legacy MySQL Query Cache was removed in MySQL 8.0; the **InnoDB Buffer Pool is not a drop-in replacement with the same semantics**.
- Some data warehouses, managed databases, or other engines have a **dedicated result cache**, subject to specific cacheability, permission, invalidation, and limit rules. Check the documentation/version of that specific engine before promising an SQL result hit.
- A materialized view stores **materialized results** under a separate refresh/maintenance policy; it is not an invisible cache for arbitrary queries and may exhibit refresh lag.
- An ORM persistence context (e.g., JPA first-level cache) or ORM second-level/query cache are **additional layers**, not synonymous with the DB buffer pool.

### When to use a materialized view?

A daily grouped revenue report requiring large scans/joins may fit a materialized view or summary table updated by policy, because what needs optimizing is **recomputation cost**, not just reading pages from disk. However, you must design freshness, refresh strategy, and query planning; do not assume materialized views fit transactional workloads requiring real-time figures.

## 8. What Does an Application Query/Result Cache Store?

At the application layer, we can choose to store a **precomputed result** rather than just pages. For example:

```sql
SELECT product_id, name, price_display, source_version
FROM product_listing
WHERE tenant_id = :tenant
  AND category_id = :category
  AND status = 'PUBLISHED'
ORDER BY rank_score DESC, product_id
LIMIT :size OFFSET :offset;
```

An application cache can store:

```text
key:
  catalog:list:v3:tenant9:desk:sort-rank:page0:size20:locale-vi

value:
  {
    items: [ ... 20 immutable DTOs ... ],
    sourceVersion: 2081,
    computedAt: "...",
    hardExpiresAt: "..."
  }
```

A valid hit can avoid:

- The network round trip to the database.
- Parsing/binding/executing SQL, joins, sorts, and aggregates on the DB.
- Transferring rows through the driver, ORM mapping, and DTO construction.
- Loading additional data/index pages into the DB buffer pool for that query.

In return, the application needs:

- Stable cache keys covering tenant/filter/sort/page/security scope.
- Management of TTL, capacity, eviction, admission, and hot-key skew.
- Accurate invalidation whenever **any row affecting the result** changes.
- A version guard preventing stale refreshes from overwriting newer versions.
- Memory cost (multiplied per JVM), Redis nodes/replicas, network/serialization, and operations.

An application-side SQL result cache **does not automatically have MVCC maintained by the database**. Results can go stale outside the transaction as soon as the database commits.

## 9. The Most Important Comparison Table

| Dimension | Application Cache (Caffeine/Redis) | Database Buffer Pool |
| --- | --- | --- |
| **Cache unit** | App-defined key → DTO/result/aggregate | Data/index pages managed by the storage engine |
| **Skips SQL execution?** | **Yes**, on a valid hit that bypasses the query | **No**, the query still executes |
| **Skips physical storage I/O?** | Potentially indirectly by skipping the query | Potentially, if pages are in buffer; OS cache is another layer |
| **Skips ORM/DB network?** | Can bypass the entire DB read path | No, queries still go through driver/network |
| **Consistency** | App manages TTL, invalidation, `sourceVersion` | DB maintains page/transaction visibility |
| **Transaction contract** | Does not automatically roll back/commit with SQL transactions | Participates in engine/transaction semantics |
| **Scope** | Local JVM or multi-instance via Redis | Per configured DB instance/node/engine |
| **Shared across services?** | Redis can be shared if key/schema are safe | Only queries hitting the corresponding DB/cache instance |
| **DB CPU savings** | Can eliminate parse/execute/serialize CPU | Still consumes query CPU, even when avoiding some I/O |
| **Added costs** | App heap/GC, Redis, network, invalidation | Buffer RAM/DB instance memory; already part of DB capacity |
| **Invalidation** | Post-source-commit, events, TTL, version/generation | Controlled by the database engine over pages |
| **Best suited for** | Read-heavy, high result reuse, expensive queries | Most DB workloads needing efficient data/index access |

Never choose a mechanism by asking "which is faster" without defining the **unit of work**, freshness contract, and bottleneck.

## 10. Quantitative Example: High Hit Ratios Do Not Share the Same Denominator

Suppose a system handles `10,000` cache-eligible API reads/sec:

- Application result cache valid hit ratio `h_app = 80%`.
- Each application miss generates **one SQL query**.
- Each SQL query touches an average of `10` logical buffer block accesses.
- Of the resulting block accesses, **95%** hit the database buffer pool.

According to the model:

\[
\begin{aligned}
R_{\mathrm{SQL}} &=10\,000\times(1-0.80)=2\,000\ \text{queries/s},\\
R_{\mathrm{logical\ blocks}} &=2\,000\times10=20\,000\ \text{block accesses/s},\\
R_{\mathrm{buffer\ hit}} &=20\,000\times0.95=19\,000\ \text{accesses/s},\\
R_{\mathrm{buffer\ read}} &=20\,000\times0.05=1\,000\ \text{accesses/s}.
\end{aligned}
\]

| Metric | Rate / second | Unit to preserve |
| --- | ---: | --- |
| Initial API requests | 10,000 | Request |
| Application cache hits | 8,000 | Request |
| Remaining SQL queries executed | **2,000** | Query |
| DB shared buffer hits | **19,000** | Block access |
| DB buffer reads | **1,000** | Block access |

**Never say "95% of SQL queries are served from the database buffer pool cache so only 100 queries have to run."** All **2,000 SQL queries** still execute. A single query can hit many pages and miss a few; 1,000 buffer reads do not prove 1,000 SSD reads because of the OS cache and I/O path.

The model also omits application cache refreshes, warm-ups, and retries. This calculation is meant to practice **using the right denominators and units**.

## 11. When the Database Is Already Warm, What Benefit Does Application Caching Still Offer?

Imagine PostgreSQL has a 99.5% shared-buffer hit ratio. Queries can still be slow due to:

- Touching thousands of tuples and evaluating `WHERE` conditions even when pages are in RAM.
- Building a large `JOIN` or multi-row aggregation/group-by.
- Sorting/window functions, hashing, predicate evaluation, and visibility checks.
- CPU and latch contention under high concurrent connections.
- Network round trips, query result transfer, JDBC/ORM hydration.
- Limited DB connection pool/worker slots.

Caching a precomputed aggregate/list in the application can **skip the entire query execution phase**, even when the database performs zero physical storage reads.

Conversely, if a primary-key lookup returns one small row with a good query plan/index on a local low-latency network, adding a cache may simply add:

- A Redis GET RTT before the query on misses.
- Serialization/deserialization, heap/GC.
- Invalidation, refresh, key mapping, and data staleness costs.
- Redis capacity/replication/monitoring.

**Rule of thumb:** measure the actual bottleneck before buying a new caching tier.

### Example: Same buffer hit, very different SQL cost

| Query | Can buffer hit be high? | Remaining CPU/cost |
| --- | --- | --- |
| PK lookup for 1 product | Yes | Usually small with a good plan/index |
| Group-by over millions of rows | Yes | Hash/sort/aggregate remains expensive |
| Search with multi-table joins | Yes | CPU, join cardinality, memory workfiles can be high |
| Report using window functions | Yes | Sorting/window computation still occurs |
| Query returning 50 MB JSON | Yes | Serialization and network remain large |

Therefore, buffer pool hit ratio **is not enough** to decide whether the application needs query result caching.

## 12. Naming Cache Keys for Queries Is Not Trivial

A query result depends on more than SQL text. For a product search:

```text
GET /products
    tenant=t9
    category=desk
    search="standing"
    sort=price_asc
    page=2
    size=20
    locale=vi
    currency=VND
    viewerScope=public
```

The key must accurately represent the query semantics:

```text
catalogSearch:v5:
tenant=t9:
category=desk:
q=standing:
sort=price-asc:
page=2:
size=20:
locale=vi:
currency=VND:
scope=public
```

Principles:

1. **Canonicalize** case, Unicode, whitespace, and parameters defined as equivalent by the business domain. Do not "normalize" to the point where two semantically different queries collapse into the same key.
2. Never omit `tenant`, region, permission scope, or schema version when they affect the result.
3. Page/size/sort/filters must be key components; **cursor pagination** must bind to the appropriate cursor/snapshot.
4. Query values can be very long; cap lengths, safely encode/escape, or hash a canonical representation.
5. Do not put raw tokens/passwords/PII into keys or metrics; follow security policies and avoid unbounded cardinality in monitoring.
6. Result caches must key on **authenticated/verified parameters** rather than trusting arbitrary client-supplied tenant headers.
7. Do not build keys by concatenating strings without proper delimiters/escaping, which leads to collisions.

### Why caching every search query usually fails

Users can generate millions of combinations of search text, filters, sorts, and pages; many keys are read **only once** (*one-hit wonders*). A cache storing everything increases memory/eviction without corresponding hits. Examine:

- Reuse frequency per key (hot set).
- Admission policy, `maximumSize`/`maximumWeight`, and TTL.
- Key/namespace counts and the ratio of entries hit at least twice.
- Query computation cost versus value storage, serialization, and invalidation cost.
- Caching stable projections or observed hot queries rather than every free-form query.

## 13. Invalidating a Query Result Is Harder Than Deleting One Record

When caching a product detail by ID, the writer usually knows the key to evict: `product:t9:42`. But when caching:

```sql
SELECT product_id, name
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND status = 'PUBLISHED'
ORDER BY rank_score DESC, product_id
LIMIT :size OFFSET :offset;
```

modifying a single row can affect **many query result keys** at once:

- Changing `category_id`: the product leaves category A's list and enters category B's.
- Changing `status`: the product disappears from all relevant pages.
- Changing `rank_score`: alters ordering, shifts positions, and changes page boundaries.
- Changing `name`: changes the displayed value across many cached lists.
- Adding or deleting a product: `totalCount`, the last page, and pagination can change.

Deleting **only the page containing the edited product** is often insufficient: an entry leaving page 1 can pull an item up from page 2 into page 1, rippling across subsequent pages.

### Invalidation strategies

| Strategy | Benefit | Cost/Risk |
| --- | --- | --- |
| Short TTL for list queries | Simple, no need to index all dependencies | Stale within window; higher miss/DB QPS |
| Evict directly known keys | Exact for ID lookups or simple dependencies | Hard to cover all sort/filter/page combinations |
| **Namespace generation** per dataset | One generation bump invalidates prior-generation keys | Requires epoch/key/pointer management, old-gen garbage, race protection |
| Events/outbox with dependency info | Replayable and targets affected caches | Consumer lag, duplicates, out-of-order events, complexity |
| Materialized view or read-model table | Centralizes computation/refresh cost | Refresh lag, storage, update logic |
| Do not cache dynamic queries | No broken invalidation for arbitrary combinations | DB continues bearing query cost |

**Crucially:** `max(sourceVersion)` across **rows currently inside the result** is not necessarily sufficient as a validator for list queries. If a new row is inserted, an old row is deleted, or `WHERE`/sort changes membership, the result set can change without the max version of cached rows reflecting it. Query results need a **collection generation/index epoch** or a version mechanism representing the query's full dependencies.

## 14. Stale Refill: TTL and DEL Alone Are Not Enough

A classic cache-aside race:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Product database
    participant W as Writer W
    participant C as Redis query cache
    R->>C: GET category desk page 0
    C-->>R: MISS
    R->>DB: SELECT page, gets generation 41
    DB-->>R: Result page gen41
    Note over R: R pauses
    W->>DB: COMMIT update changing category to gen42
    W->>C: Evict query result
    R->>C: SET page gen41 (arrives late)
    Note over C: gen41 is resurrected if a guard is missing
```

If W only deletes the cached result with `DEL`, Redis no longer retains a new version baseline to compare against the gen41 result. R can write back stale data and serve it for a fresh TTL.

Mitigations:

1. Use a **generation pointer** per tenant/category/index; each loader captures the generation at start and may only publish into the still-current generation.
2. Maintain a **version floor/tombstone** independent of the payload, so it is not lost on eviction.
3. Use atomic CAS/scripts at the cache sink when needed; in Redis Cluster, keys in a multi-key script must satisfy hash-slot rules.
4. When a reader requires at least generation 42, reject a cached gen41 result even if its TTL has not expired.
5. If reading from a database replica, verify the replica has replayed to the required version/generation or route to a sufficiently fresh source.
6. Bound the lifetime of old generations and clean them up to avoid memory leaks.

A **Redis write lock** meant solely to reduce duplicate loaders does not by itself guarantee W's invalidation and R's put happen in the right order. A version/generation guard must protect the **write of the result into the cache** or the read path depending on the contract.

### Do not trade correctness for hit ratio

Increasing TTL from 30 seconds to 30 minutes can raise the cache hit ratio while returning excessively stale prices, permissions, or inventory status. Sensitive data must be read from the authoritative source or checked against current version/state at decision time.

## 15. Query Caching and Transaction Isolation

A database query running under `READ COMMITTED`, `REPEATABLE READ`, or snapshot isolation has semantics tied to an actual transaction. An object stored in Redis can be reused **outside that transaction**; those are two different consistency scopes.

For example:

```text
T1 Transaction A runs a query and gets snapshot v10.
T2 Transaction B COMMITs v11.
T3 Application cache stores the v10 result in Redis.
T4 A new transaction reads Redis and hits v10.
```

A DB buffer pool hit at T4—**if the SQL actually executes**—must still obey MVCC and the isolation of T4's query. An application result cache hit, however, can skip SQL completely and therefore skip the database visibility check.

Therefore, you must determine:

- May query results be shared across transactions?
- How much eventual consistency does the business tolerate?
- Are **read-your-writes** / monotonic reads required?
- Does the query involve permissions or row-level security that vary per user?
- Does Spring `@Transactional` even execute on a cache hit, depending on proxy/advice ordering?
- Should a cache namespace be partitioned by transaction scope/tenant/epoch?

### Do not carelessly cache JPA managed entities

Avoid caching an entire entity that relies on lazy-loaded associations, a persistence context, or a transaction-bound session and sharing it via Redis. Prefer **immutable DTOs/snapshots** with an explicit schema and version. The ORM first-level cache (persistence context) is also distinct from the DB buffer pool; Hibernate second-level/query caches have their own configuration and invalidation semantics and **are not synonymous with service-designed Caffeine/Redis caches**.

## 16. Multi-Instance: Caffeine L1 and Redis L2 Can Hold Different Versions

```text
API A: Caffeine L1 A (query generation 17)
API B: Caffeine L1 B (query generation 17)
API C: Caffeine L1 C (query generation 17)
              \      |      /
               Redis L2 (query generation 17)
                      |
              Database source gen18 after COMMIT
```

Writer A deleting the Redis cache after commit does not automatically clear B or C's local caches. If B cached result gen17 and missed the event:

- Redis may already have a MISS or hold gen18.
- B still serves gen17 immediately from RAM.
- A query result removed from a category can continue appearing to B's users.

Countermeasures:

1. Event fan-out L1 invalidation, with handling for instances that were offline or missed pub/sub events.
2. Bounded L1 TTL appropriate to business validity.
3. Generation/version checks per reader requirement or periodic reconciliation.
4. Versioned key namespaces; readers fetch the current generation from a trusted source when correctness demands it.
5. During mass cache misses, use **per-key single-flight**, bounded concurrency, and backoff/jitter.

**Do not let L1 "reset source age" when receiving a result from L2.** If a Redis result was computed 90 seconds ago and its hard deadline is 120 seconds from computation, the copy placed into L1 has at most about 30 seconds of source validity remaining—not a fresh full L1 TTL added on top.

## 17. Spring Cache: Bounded Query Result Cache Example

For a stable public product-listing query, Spring can cache the **computed result** rather than data pages:

```java
public record SearchSpec(
    String tenantId,
    String categoryId,
    String sort,
    int page,
    int size,
    String locale,
    String schemaVersion
) {
    // Application-defined: canonicalize, validate,
    // safely length-prefix/hash, and cover every field affecting the result.
    public String canonicalKey() {
        return SearchKeyCodec.encode(this);
    }
}

public record SearchResult(
    List<ProductView> items,
    long collectionGeneration,
    Instant computedAt,
    Instant hardExpiresAt
) {}

@Service
public class CatalogSearchService {
    private final CatalogReadRepository repository;

    public CatalogSearchService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogQueryResult",
        key = "#p0.canonicalKey()",
        unless = "#result == null"
    )
    public SearchResult search(SearchSpec spec) {
        return repository.searchPublishedProducts(spec);
    }
}
```

Here `SearchKeyCodec`, `CatalogReadRepository`, and `ProductView` are application abstractions; the snippet illustrates the **API boundary**, not a standalone runnable configuration with all beans wired. For Redis, verify stable key serialization and cache manager TTLs; for Caffeine, bound size/weight and measure heap/GC.

### The most important takeaway from the example

**`@Cacheable` only looks up and stores values by key; it does not verify `collectionGeneration`, `hardExpiresAt`, or permissions on every hit.** If business rules require a version floor and a hard deadline, you need:

- A read coordinator checking metadata after lookup, or
- A cache implementation/decorator with explicit validation semantics, or
- Versioned keys binding a trusted generation alongside a protective TTL, or
- Bypassing result caching on read paths requiring the current snapshot.

Do not rely on `unless` for permission/version validation; `unless` evaluates the method result on put, not `sourceVersion` on every cache hit.

### @Transactional does not make the cache part of the SQL transaction

If a write service carries `@Transactional` and `@CacheEvict`, when the cache action runs relative to commit depends on AOP advice ordering and the cache manager. Eviction running before commit can let a reader reload old data; eviction after commit still leaves a **commit→evict window** and stale refill races.

A controlled coordination pattern is publishing an event inside the transaction and handling it with `@TransactionalEventListener(phase = AFTER_COMMIT)`, or using a transaction-aware cache manager where supported. However, in-process callbacks can be lost on a crash; when losing invalidation intent is unacceptable, use **transactional outbox/CDC** with an idempotent consumer. **Nothing automatically creates a distributed transaction between SQL commit and Redis/Caffeine.**

## 18. PostgreSQL: Observing the Buffer Pool with EXPLAIN

In PostgreSQL, you can inspect the execution plan and buffer accesses of a `SELECT`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT product_id, name, source_version
FROM product
WHERE tenant_id = 't9'
  AND product_id = 42;
```

An **illustrative** plan line looks like:

```text
Index Scan using product_pkey on product
  Index Cond: ((tenant_id = 't9') AND (product_id = 42))
  Buffers: shared hit=4 read=2
```

**Reading it accurately:**

- `shared hit=4`: number of buffer block accesses where the block was already in PostgreSQL shared buffers according to the corresponding counter.
- `shared read=2`: number of block accesses that had to read into shared buffers from lower layers (which may still be served by the OS filesystem cache).
- It does not mean "this query had 4 cache hits and 2 request misses," nor does it prove **2 physical SSD reads**.
- `BUFFERS` counters across plan nodes have their own aggregation/display rules; do not infer from one plan line that exactly 6 **unique** pages were touched or that all I/O paths were isolated.

`EXPLAIN ANALYZE` **executes the query** to measure it, rather than merely analyzing on paper. For write queries or expensive SQL, use a safe environment/approach; this lesson illustrates `SELECT` only. In production, weigh sampling, permissions, and experimental load.

### Observing hit ratio at the database level

```sql
SELECT datname,
       blks_hit,
       blks_read,
       ROUND(
           100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0),
           2
       ) AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

`blks_hit` and `blks_read` are **cumulative** counters for database buffer accesses. To measure an interval (before/after canary), take the **delta between two samples** while handling resets/restarts properly; do not compare cumulative totals to draw instant five-minute conclusions.

\[
H_{\mathrm{buffer,interval}}=
\frac{\Delta blks_{\mathrm{hit}}}
{\Delta blks_{\mathrm{hit}}+\Delta blks_{\mathrm{read}}}.
\]

`NULLIF` prevents division by zero when no accesses have occurred. A high ratio **does not mean** DB CPU is low, few queries are running, or business data is real-time accurate.

### Other perspectives

- `pg_stat_statements` (when the extension/configuration is enabled) surfaces SQL groups with high execution time or call frequency. Never include raw sensitive parameters in telemetry.
- `pg_stat_io` on supported PostgreSQL versions provides I/O statistics by context/object/backend; verify column names and semantics against your version.
- Query plans, row estimates, actual rows, loops, sort/hash spills, temporary blocks, and waits help separate **CPU/planning/IO/network bottlenecks**.
- OS/host disk reads, memory pressure, filesystem cache, and per-query latency must still be observed before drawing conclusions about physical I/O.

**Buffer hit metrics explain the database**, and do not replace measuring DB QPS/query CPU when evaluating application cache benefits.

## 19. MySQL InnoDB: Buffer Pool Hit Is Not an SQL Result Hit Either

For MySQL InnoDB, a high-level view is:

```sql
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_read%';
```

In versions/configurations providing these counters:

- `Innodb_buffer_pool_read_requests`: number of logical read requests to the buffer pool.
- `Innodb_buffer_pool_reads`: number of times InnoDB had to read a page because it was not found in the buffer pool; do not automatically assume this equals SQL query count or independently metered block-device I/O.

A reference ratio:

\[
H_{\mathrm{InnoDB}} \approx
1-\frac{\Delta\mathrm{Innodb\_buffer\_pool\_reads}}
{\Delta\mathrm{Innodb\_buffer\_pool\_read\_requests}}.
\]

Counters may have version- and configuration-specific semantics. Use **interval deltas**, check for counter resets/uptime and workload context, and never label this formula "percentage of SELECT results served from cache."

For deeper inspection, consult `SHOW ENGINE INNODB STATUS`, Performance Schema, and appropriate host/managed-service metrics, without reading them as a cached SQL result store. In **MySQL 8.0, the legacy Query Cache was removed**; enabling the InnoDB Buffer Pool does not cause SQL queries to return cached rows while skipping execution.

## 20. Decide to Optimize Queries Before Adding Application Caching

A slow query does not necessarily call for Redis. Diagnose in a pragmatic order:

```mermaid
flowchart TD
    A[Slow API/SQL or high DB load] --> B[Measure p95/p99, CPU, IO, waits]
    B --> C{Plan/index/query issue?}
    C -->|Yes| D[Fix index, SQL, projection, pagination]
    C -->|No| E{Insufficient RAM/buffer pool or expensive IO path?}
    E -->|Yes| F[Measure working set, RAM, storage IO, and cache behavior]
    E -->|No| G{High result reuse, staleness allowed?}
    G -->|No| H[Keep SQL/origin, optimize capacity or read model]
    G -->|Yes| I[Try app result cache with key/TTL/version]
    D --> J[Re-benchmark]
    F --> J
    I --> J
    J --> K[Verify correctness, DB load, latency, cost]
```

### Signs you should fix SQL/DB first

- `EXPLAIN` reveals unnecessary full scans, poor selectivity, missing indexes, or bad join orders.
- Queries return far too many columns/rows when only a few fields are displayed.
- Very deep offset pagination, sort/hash spills, temporary files, and memory pressure.
- Buffer pool is smaller than the hot working set and storage I/O is high; adding RAM/tuning the database may beat adding a new cache tier.
- Queries require **current committed state** or real-time permissions, making application caching highly complex.
- Query keys are rarely reused or results change continuously.

### Signs you should try application caching

- The same parameter sets are read repeatedly at high frequency.
- Queries are CPU-heavy due to joins/aggregates despite a warm buffer pool.
- DB network/ORM overhead and connection pool limits are significant bottlenecks.
- An acceptable staleness contract exists, and version/invalidation sources are well-defined.
- Key cardinality and value size fit within budget.
- Cache stampedes can be bounded, impact measured, and changes rolled back safely.

Putting a cache in front of a terrible SQL query masks symptoms on hits while **leaving the system vulnerable to collapse when the cache is cold or fails over**. Optimize indexes/SQL and design fallbacks before relying completely on a cache.

## 21. Measure TCO and Origin Load Savings in the Right Units

An application cache with a 90% hit ratio does not guarantee a 90% drop in the DB bill:

- Database nodes may be fixed costs that cannot be scaled down immediately.
- Redis/Caffeine add RAM, CPU, network, replicas, observability, and on-call burden.
- Cache misses, warm-ups, refreshes, retries, and invalidations also generate DB requests.
- Heavy and light queries carry different costs.
- High cache hits serving stale data contrary to contract are **invalid**.

A starting model:

\[
\begin{aligned}
Q_{\mathrm{DB,after}} &=
Q_{\mathrm{request\ misses}}+
Q_{\mathrm{background}}+
Q_{\mathrm{retries}}-
Q_{\mathrm{coalesced\ duplicates}},\\
\mathrm{Benefit} &=
\mathrm{ActuallyAvoidableDBCost}
-\mathrm{IncrementalCacheTCO}.
\end{aligned}
\]

Components must be defined to avoid double-counting: ideally measure **actual DB queries**, group miss/refresh causes, and measure corresponding CPU/I/O/network. Do not divide DB node cost by total requests and call that marginal cost if you cannot scale down.

### An illustrative break-even example

Suppose a result cache avoids **2,000,000** equivalent queries/day, the truly avoidable origin cost is **\$0.00002/query**, and the cache adds **\$60/day**:

\[
\begin{aligned}
\mathrm{Savings} &=2{,}000{,}000\times0.00002=\$40/\mathrm{day},\\
\mathrm{NetBenefit} &=\$40-\$60=-\$20/\mathrm{day},\\
c_{\mathrm{break-even}} &=\$60/2{,}000{,}000=\$0.00003/\mathrm{query}.
\end{aligned}
\]

All figures are **hypothetical for learning the math**, not service price quotes. You might still adopt the cache to meet p99 SLOs or burst resilience, but record performance value separately—**never call −\$20 a bill savings**.

## 22. Operating When the Cache Fails or Runs Cold

A caching system can look healthy at a 95% hit rate yet trigger an SQL storm after a Redis failover, Caffeine restart, or namespace generation shift:

```text
Normal:
  10,000 requests/s → 90% valid application hit
  → roughly 1,000 SQL queries/s, excluding background work.

Cold cache:
  10,000 requests/s → near 0% application hit
  → potentially nearly 10,000 SQL queries/s without coalescing.
```

If the DB has already been scaled down thanks to caching, it cannot be assumed to survive 10× load. Safeguards should include:

- Per-key **single-flight** within the JVM; cluster-wide coordination for hot keys if needed.
- **Bounded executors/connection pools/source semaphores** and bounded queues.
- Retries with exponential backoff, jitter, and deadlines.
- Bounded warm-up of the hot set instead of loading every key simultaneously.
- Stale serving **only within soft–hard deadlines and valid permissions**.
- Bounded circuit breakers/fallbacks; avoid sending every request straight from "bypass Redis → DB" simultaneously.
- Testing DB buffer pool cold/warm separately from Redis/Caffeine cold/warm.

**Local single-flight does not coalesce requests across 10 JVMs.** A Redis distributed lease can cut duplicate refreshes yet still has TTLs, failovers, and stale workers; data correctness requires a version guard at the write boundary.

## 23. Controlled Testing: Avoid Misattributing Speedups

| Scenario | Condition | What to observe |
| --- | --- | --- |
| **DB buffer cold, app cache off** | Data not yet warmed per test setup | SQL p95, shared reads, host I/O, CPU |
| **DB buffer warm, app cache off** | Repeated queries with same parameters | DB still runs SQL, buffer hits rise, latency shifts |
| **App L1 warm** | Valid Caffeine hit | SQL count and Redis GETs do not rise on hits |
| **App L2 warm, L1 cold** | Redis hit | DB runs no SQL on hits; valid L1 refill |
| **Plan reuse** | Prepared statement with varied bind values | Separate planning reduction from execution reduction |
| **Distinct query keys** | Many rarely repeated filters/sorts/pages | Admission/cardinality/eviction, whether benefit is real |
| **List membership change** | Insert/delete/re-rank row | Cached pages/counts are not stale after invalidation |
| **Commit vs cache fill** | Reader loads gen41, writer commits gen42, reader puts late | Guard blocks stale refill |
| **Replica lag** | Primary gen42, replica gen41 | Read requiring gen42 rejects gen41 |
| **Tenant isolation** | Two tenants with identical product ID/query | No shared keys or row-level permission leaks |
| **Read-your-writes** | User updates then GETs via another instance | GET sees at least `requiredVersion` per contract |
| **Redis failover** | L2 down or state lost | DB is not hit with uncontrolled load surge |
| **Caffeine scale-out** | Instances added, concurrent cold L1 | Warm-up and origin load remain bounded |
| **High DB buffer hit but high CPU** | Multi-row aggregates/joins | Do not assume no bottleneck just because hit ratio is high |
| **DB memory pressure** | Changing working set / concurrency | Track evictions, host memory, query p99 |
| **Large app cache values** | Big payloads, many L1 copies | Heap/GC/Redis memory/network stay within budget |

### A minimal metric set

| Metric | Meaning |
| --- | --- |
| `eligible_api_reads_total` | Number of requests eligible for application cache hits |
| `app_cache_valid_hit_ratio` | Ratio of hits passing TTL/version/permission validation |
| `l1_hit` / `l2_hit_given_l1_miss` | Pinpoints which tier stopped the load |
| `origin_sql_queries_by_reason` | Miss, refresh, warm-up, retry, or reconciliation |
| `db_query_latency_p50/p95/p99` | How much actual DB execution still costs |
| `db_cpu/active_connections/waits` | Whether real origin bottlenecks dropped |
| `db_buffer_hit/read_delta` | Page accesses from shared cache vs lower layers |
| `host_read_bytes/io_latency` | Whether physical I/O or OS cache pressure exists |
| `query_plan_time/execute_time` | Planning reduction vs executor work |
| `app_cache_key_count/eviction/one_hit_wonder` | Whether cache is polluted by rarely repeated queries |
| `app_cache_value_bytes/jvm_gc_pause` | Cost of in-JVM copies |
| `source_generation_mismatch/stale_write_rejected` | Whether guards reject old candidates |
| `invalidation_commit_to_apply_lag` | How long from source commit until cache stops serving old versions |
| `api_latency_p95/p99/error_rate` | Whether user experience actually improved |

Never place raw SQL containing literal PII, `userId`, tokens, or individual search strings into high-cardinality metric labels. Use canonicalized query fingerprints, cache namespaces, endpoint classes, tenant classes, outcomes, and shard/instance tiers; finer detail belongs in sampled, controlled traces/logs.

### Benchmarking precautions

- Keep traffic mix, hot-key distribution, and read/write ratios consistent.
- Separate warm-up from steady state; test peak and cold/failure modes too.
- Remember to test DB buffer warm with application cache off when comparing SQL execution against page I/O.
- Run multiple trials and inspect p95/p99, CPU, disk I/O, and connection waits—not just average latency.
- If some queries run on read replicas, separate primary/replica metrics and replication lag.
- Never run `EXPLAIN ANALYZE` on production write statements with uncontrolled side effects.

## 24. Practice Exercise: Choosing Between Indexes, Buffer Pool, and Redis

A Product API runs 8 Spring instances, per-instance Caffeine L1, shared Redis L2, and PostgreSQL Catalog as the source of truth. The product-list query supports tenant, category, sorting, filtering, pagination, and locale. Operations observes:

- Incoming service traffic: **10,000 requests/second**, before any CDN.
- Application cache valid hit: **80%** of eligible reads.
- One application miss runs **one SQL query**.
- Each SQL query touches on average **10 logical buffer accesses**.
- PostgreSQL shared buffer hit ratio per block access: **95%**.
- Aggregate queries remain slow even though most data pages are already in RAM.
- After each ranking update, many result pages can change.

**Tasks:**

1. Trace Spring → Caffeine → Redis → PostgreSQL buffer pool → OS cache/storage.
2. Distinguish a **result cache hit** from a **buffer page hit**: does SQL run or not?
3. Compute remaining SQL QPS, shared buffer hits, and shared reads under the model; state **units** clearly.
4. Why can you not say 95% of query requests were "served results from cache" by the DB?
5. If buffer pool hit is 99.5% yet `GROUP BY` queries still burn CPU, what work can an application result cache eliminate?
6. If `EXPLAIN (ANALYZE, BUFFERS)` reports `shared hit=4 read=2`, are 2 physical SSD reads guaranteed? Why or why not?
7. Write SQL querying `pg_stat_database` and explain how to use delta counters to compute the ratio over an interval.
8. State the differences among plan cache, query result cache, and materialized view. Does MySQL 8 still have the legacy Query Cache?
9. Design a canonical key for tenant/category/filter/sort/page/locale. Should a new query with a different filter reuse an old key?
10. A writer updates a product's rank: why is evicting only the page key that previously contained the product often insufficient?
11. Design a generation or version floor to block a reader from populating a gen41 result after a writer committed gen42.
12. When Caffeine on instance B still holds gen41 while Redis has moved to gen42, how should a read requiring at least gen42 behave?
13. Compare two options: increasing DB RAM/buffer pool versus adding a Redis result cache; which metrics/costs inform the choice?
14. Design a load test mixing hot queries, one-hit wonders, warm/cold DB buffers, Redis outages, and replica lag.
15. If a Redis failure spikes SQL QPS from 2,000 to 10,000, propose backpressure/source bulkheads and bounded rollback.

**Hint:** SQL QPS = 2,000; logical accesses = 20,000; shared hits = 19,000; shared reads = 1,000 per second under the assumptions. Those are **block accesses**, not 1,000 SQL misses or 1,000 device I/Os. The buffer pool speeds up page reads without skipping SQL parse/execute, whereas an application cache result hit can skip the entire query at its own consistency/invalidation cost.

## 25. Query Cache Design Checklist

- [ ] Distinguished application result caches, database buffer pool, OS page cache, plan cache, and DB-native result caches.
- [ ] Did not call PostgreSQL `shared_buffers` or MySQL InnoDB Buffer Pool a global SQL query-result cache.
- [ ] Understood that a database buffer hit can still require SQL parse/execute and MVCC checks.
- [ ] Did not equate shared block reads with physical device I/O without measuring OS/storage.
- [ ] Did not mix request hit ratios with block-access hit ratios; denominators and units are explicit.
- [ ] Collected baseline SQL QPS, CPU, p95/p99, waits, physical I/O, and buffer-hit deltas before optimizing.
- [ ] Reviewed query plans, indexes, projections, and pagination before adding a new cache.
- [ ] Applied application result caching only to workloads with sufficient reuse and a valid staleness policy.
- [ ] Query keys include tenant, scope/permission, filters, sort, page/cursor, locale, currency, and schema when they affect results.
- [ ] Query parameters are safely canonicalized; one-hit queries are not cached unboundedly.
- [ ] Values are immutable DTOs/snapshots carrying `sourceVersion`/generation and a hard deadline when required.
- [ ] Invalidation covers **membership, sort order, page boundaries, and totalCount**, not just the current row.
- [ ] Generation/version floors or CAS protect against post-commit stale refills.
- [ ] Multi-JVM Caffeine L1 caches are invalidated or use appropriate version checks/TTLs.
- [ ] Plans exist for replica lag, Redis failover, origin outage, and cold caches.
- [ ] Cache stampedes are bounded via single-flight, bounded executors, and source bulkheads.
- [ ] Did not assume `@Transactional` and `@Cacheable` atomically commit SQL and Redis together.
- [ ] Never use stale caches to decide inventory, payments, checkout prices, or real-time permissions.
- [ ] Tested query results before/after INSERT/UPDATE/DELETE and concurrent read-fill races.
- [ ] Dashboards track app hits, DB execution, DB buffer accesses, origin cost, stale rate, and API p99.
- [ ] TCO accounts for Redis/Caffeine/replicas/network/ops and **truly avoidable DB cost**, not just hit percentage.

## Conclusion

**Application caches store business results so an entire SQL query can be skipped; internal database buffers primarily hold data/index pages so SQL still executes while reading pages faster.** OS page caches, plan caches, database-native result caches, and materialized views are distinct mechanisms with their own semantics. Consequently, a 99% PostgreSQL buffer hit ratio neither proves SQL was bypassed nor guarantees lower database spend from adding Redis. Measure in the right units—requests, queries, logical blocks, and physical I/O—optimize plans/indexes first, and cache only reusable query results with safe keys, explicit freshness policies, and proper invalidation/versioning. Caffeine, Redis, and Spring Cache can dramatically cut origin load, but transactional data and critical invariants must always be verified at the authoritative source.
