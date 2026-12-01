# Cache-Aside, Read-Through, Write-Through, and Write-Behind

## 1. Why Distinguish the Four Caching Strategies?

In NoSQL systems, a cache is often placed between the application and the primary data store to lower latency, reduce database trips, and absorb part of the read load. Systems such as Redis, Memcached, in-process Java caches, CDNs, or built-in database caches may all participate, yet **how the application coordinates the cache with the data source** determines read, write, and failure behavior.

Consider a product service:

```text
                  Java API
                     |
                     v
               Cache Layer
                     |
                     v
            NoSQL Source of Truth
         MongoDB / DynamoDB / Cassandra ...
```

Users continuously view product `P100`, and occasionally sellers update its price. If the system only puts a Redis `GET` in front of MongoDB without defining cache write/delete rules, the product may keep displaying an old price. If it writes to the cache first and lets the database update later, then if Redis or the background writer fails, a change that the API already reported as successful can be lost.

Four core strategies:

1. **Cache-aside (lazy loading):** the application reads the cache first, queries the database on a miss, and populates the cache; the application typically writes to the database first and then deletes/updates the cache.
2. **Read-through:** the application reads through a cache abstraction; the cache layer/loader itself is responsible for loading from the database on a miss.
3. **Write-through:** the write path goes through the cache and completes persistence to the backing store **synchronously** before acknowledging according to the configured contract.
4. **Write-behind (write-back):** updates are accepted at the cache/queue tier first, while the backing store is written **asynchronously**.

They differ primarily in **who coordinates a cache miss, who coordinates a write, and when a write is considered successful**. Do not call every application that "reads Redis then reads DB" read-through, nor call "DB write then delete Redis key" write-through.

## 2. Four Components to Name Explicitly

| Component | Role | Key question |
|---|---|---|
| Client | Sends requests to Java API | When success is returned, where is the data? |
| Application/service | Executes business logic | Does it manage cache misses/invalidation itself? |
| Cache | Holds data for fast reads | Can it be evicted, expire via TTL, lose data, or go stale? |
| Backing store/NoSQL DB | Stores primary state per design | Is it the source of truth? |
| Loader/writer/worker | Bridges cache and DB | Synchronous or async? What about retries, ordering, idempotency? |

**"Cache" does not automatically mean unimportant data.** In standard cache-aside, the NoSQL DB is the source of truth. In write-behind, the cache or a durable queue may temporarily hold **accepted writes that the database does not yet have**. In that case, write-loss risk and recovery responsibilities are completely different.

Nor is data stored in a cache automatically "protected" just because the cache has replication. You must inspect persistence, failover, write acknowledgements, and actual replay procedures.

## 3. Two Flows to Examine Separately: Read and Write

A complete cache design cannot be defined by the read flow alone. Every system must specify:

- **Read path:** hit/miss; where data comes from; whether staleness is tolerated; what to do when the cache fails.
- **Write path:** where the client writes first; commit conditions; how the cache is invalidated/updated; whether a failure triggers rollback, retry, or reconciliation.
- **Failure path:** cache loss, DB loss, network partition between the two, client timeouts, duplicate requests, node failover.
- **Consistency contract:** do read-after-write operations see the new value—across all instances or only within a session?
- **Durability contract:** when the API returns success, is the data in the primary store or only in a cache/queue?

Mental diagram:

```text
                Request
                   |
        +----------+-----------+
        |                      |
       READ                   WRITE
        |                      |
  Cache hit/miss?       Who accepts first?
        |                      |
  When load source?     When persisted?
        |                      |
  Stale acceptable?     When invalidate?
        |                      |
  What if cache down?   What if worker down?
```

## 4. Cache-Aside: The Application Actively Coordinates the Cache

**Cache-aside**, also known as lazy caching, is a very common pattern in Java applications connecting to Redis and MongoDB/DynamoDB/Cassandra.

### 4.1. Read Flow

```text
Client
  |
  v
Application
  |
  | 1. GET key
  v
Cache -------- hit --------> Return cached value
  |
  | miss
  v
Application
  |
  | 2. Read from NoSQL
  v
Database
  |
  | 3. Value
  v
Application
  |
  | 4. SET key with TTL
  v
Cache
  |
  v
Return value to client
```

Pseudocode:

```text
read(productId):
    cached = cache.get(productId)
    if cached exists:
        return cached

    product = database.findById(productId)
    if product exists:
        cache.set(productId, product, ttl)

    return product
```

**Who is responsible for loading data?** The application. The cache normally does not know how to query NoSQL on a miss.

### 4.2. Common Write Flow: DB First, Cache Invalidation Second

```text
Client -> Application
              |
              | UPDATE product P100
              v
          Database
              |
              | COMMIT success
              v
         Application
              |
              | DELETE cache key P100
              v
            Cache
              |
              v
         Return success
```

Pseudocode:

```text
update(productId, patch):
    committed = database.update(productId, patch)
    cache.delete(cacheKey(productId))
    return committed
```

This is **cache-aside with invalidation**, not write-through. The new value will be loaded into the cache on the next read miss.

### 4.3. Why Invalidate Instead of Updating with the New Value?

- Avoids having to rebuild every cache projection on the write path.
- Reduces synchronization logic when one object maps to many keys/query caches.
- On subsequent reads, data is reloaded from the authoritative source.
- Avoids writing an outdated representation that is no longer appropriate.

However, a cache miss immediately after a write increases database reads. The system can update the cache under a different policy if ordering and freshness are strictly controlled.

### 4.4. Pros

- Easy to understand and adopt with Redis/Memcached.
- The application controls TTLs, which data is cached, and formatting.
- The cache only holds accessed keys; efficient for hot datasets.
- The DB remains the source of truth, making fallback paths easier when the cache is unavailable.
- Does not require the cache to support loader/writer abstractions.

### 4.5. Cons

- Cold misses increase latency and DB load.
- Cache logic lives inside service/repository wrappers.
- Missing or buggy invalidation causes stale data.
- Query/list caches and derived keys are hard to invalidate completely.
- Races exist between read misses and concurrent updates.
- Cache stampedes occur when many requests miss simultaneously.

## 5. Cache-Aside: Race When Reading Stale Data and Refilling the Cache

A particularly important failure mode:

```text
T0: Cache key P100 is empty
T1: Reader A misses cache, reads DB: price=100
T2: Reader A pauses before cache.set()
T3: Writer B updates DB price=120 -> COMMIT
T4: Writer B DELETEs cache key P100
T5: Reader A resumes and SETs cache price=100
T6: New requests read cache price=100
```

At T5, **stale data is reloaded after invalidation**. TTL will eventually expire it, but in the meantime users see the wrong value.

This is not a Redis "inconsistent read" bug; it is a **coordination failure across two non-atomic operations** between NoSQL and the cache.

### 5.1. Ways to Reduce or Eliminate the Race Depending on Requirements

- **Short TTL:** bounds the stale window in some scenarios, but does not guarantee zero staleness.
- **Version-aware fill:** only write to the cache if the version loaded from source is no older than the current/known version at the authority.
- **Post-commit invalidation event:** reduces forgotten key deletions, though events can also arrive late; requires version/tombstone guards.
- **Per-key coordination:** serialize fills and writes/invalidations via a safe mechanism; weigh availability and complexity.
- **Read authoritative source:** use for decisions that cannot tolerate staleness.
- **Delayed double delete:** sometimes reduces races under timing assumptions, yet **does not guarantee correctness** if a reader stalls longer than the delay.

### 5.2. Versions Must Have Provenance

Versions should be issued by the authoritative source scoped to the aggregate/key, e.g., `Product.version=42`. Never treat writer-generated wall-clock timestamps across regions as a reliable global order without an explicit protocol.

### 5.3. Eviction Erases Version Guards

If the cache stores `(version=42, value)` and the entire key is evicted, a late `version=41` event can recreate the key unless the writer verifies against the source/current authoritative version. For critical data, use markers/epochs with appropriate retention or push checks to the authority.

## 6. Cache-Aside: Database Commits but Invalidation Fails

Another timeline:

```text
T0: Cache P100=100
T1: DB UPDATE P100=120 -> COMMIT
T2: Redis DELETE P100 -> timeout
T3: API returns error or process crashes
T4: Cache still holds P100=100
```

The DB already holds 120 while the cache still holds 100. If the API returns an error, the client may retry; if it returns success, readers may see stale data.

### 6.1. You Cannot Roll Back the DB Just Because Redis Failed

The DB and Redis do not typically participate in a single ACID transaction. A `try/catch` block does not turn them into an atomic unit.

### 6.2. Design Approaches

- Choose **DB authoritative** and accept bounded staleness on certain paths.
- Record invalidation intent in an **outbox** within the same transaction as the DB mutation, then relay it to the cache.
- Use CDC to emit change events.
- Keep TTL as a safety net when invalidations are dropped.
- Add metrics and reconciliation for invalidation lag/failures.
- For business-critical reads, bypass the cache or verify the source version.

### 6.3. An Outbox Does Not Guarantee Instant Fresh Reads Everywhere

An outbox event is relayed after commit. Between source commit and cache invalidation, the cached value may remain stale. If linearizable reads are required, use the authoritative path or a stronger coherence protocol.

## 7. Read-Through: The Cache Layer Invokes a Loader on Miss

**Read-through** places data-loading responsibility inside the cache/provider abstraction rather than having the application manually write `cache.get` then `database.find`.

```text
Client -> Application
               |
               | cache.read(P100)
               v
           Cache Layer
             /     \
            /       \ hit: return cached value
           v
         miss
           |
           | invoke configured loader
           v
       NoSQL Database
           |
           | load data
           v
       Cache stores value
           |
           v
       Return to application
```

Pseudo-API:

```java
Product product = loadingCache.get("P100");
```

The cache knows how to invoke the application-configured `ProductLoader`.

### 7.1. How Does It Differ from Cache-Aside?

- Cache-aside: the **service** checks for a miss and calls the DB itself.
- Read-through: the **cache/provider/loader** executes the miss-to-source flow itself.

Performance-wise, both patterns can behave similarly if both read the DB on a miss; the main difference lies in where logic is managed, the API contract, and the cache layer's load/coalesce/refresh capabilities.

### 7.2. Read-Through Does Not Dictate the Write Path

An application can:

- Use read-through for reads, then write to the DB and invalidate the cache.
- Combine read-through + write-through if supported by the provider.
- Use read-through on read-only data.
- Combine read-through with refresh-ahead.

**Read-through does not mean write-through.**

### 7.3. Pros

- Concise read path in service code.
- Centralized loader logic.
- Providers may support miss coalescing, expiry/refresh, and metrics.
- Easier to reuse caching policies across consumers when the loader contract fits.

### 7.4. Cons

- Database access logic is hidden inside cache configuration.
- A cache miss can trigger unexpected DB requests.
- Loader errors/timeouts require explicit policies.
- Not every cache has built-in read-through.
- Where does a distributed loader run? Inside the JVM app or on the cache server? It depends on the product.

## 8. Read-Through and Spring `@Cacheable` Are Not Completely Identical

Spring Cache:

```java
@Cacheable(cacheNames = "products", key = "#productId")
public Product getProduct(String productId) {
    return productRepository.findById(productId)
            .orElseThrow();
}
```

On a cache miss, the Spring interceptor invokes the annotated method and stores the result via `CacheManager`. From the caller's perspective, this resembles **read-through at the Spring cache abstraction tier**. However:

- The loading path is defined by an **application method**, not necessarily by the native cache server.
- Redis does not natively know how to call `productRepository.findById`.
- Depending on configuration, `@Cacheable(sync = true)` can ask the cache provider to synchronize some concurrent loads within its supported scope; **it does not create a cluster-wide distributed lock automatically**.
- Self-invocation within the same bean may bypass Spring AOP proxy interception in common proxy modes.
- Cache keys, serializers, TTLs, and null handling must be configured.
- `@Cacheable` does not handle distributed invalidation across multiple service writers on its own.

To distinguish accurately:

| Implementation | Miss responsibility |
|---|---|
| Service calls `redis.get`, on miss calls `repository.findById` | Cache-aside |
| Spring interceptor invokes annotated method on cache miss | Framework-managed lazy caching, read-through-like |
| Native cache `get` invokes a registered database loader itself | Read-through provided by cache provider/loader |

Do not guess the mechanism from annotations alone; inspect the execution path and where the loader actually runs.

## 9. Write-Through: Synchronizing with the Backing Store on the Write Path

**Write-through** is typically defined as the application sending writes through the cache layer, and the cache layer **synchronously writing to the backing store** before reporting completion per contract.

```text
Client
  |
  v
Application
  |
  | write(P100, value)
  v
Cache / Cache Writer
  |
  | synchronous persist
  v
Backing Store (NoSQL)
  |
  | acknowledged
  v
Cache Layer updates/keeps value
  |
  v
Client receives success
```

What distinguishes it from write-behind: the write path **waits for the backing-store write result** rather than merely accepting the mutation into a cache/queue to persist later.

### 9.1. Who Calls the DB?

In combined read-through/write-through, the application typically interacts via a cache abstraction and the cache writer is responsible for calling the database.

If a service calls `db.save` and then `redis.set` itself, it can achieve similar synchronization effects, yet architecturally it should be described clearly as **application-managed dual write**, not assumed to be provider-managed write-through.

### 9.2. Pros

- Newly written data can already be in the cache for the next read.
- The backing store is updated synchronously, shrinking the window of unpersisted writes compared to write-behind.
- A single policy coordination point can reduce logic drift across services.
- Suitable for data read frequently right after being written.

### 9.3. Cons

- Write latency incurs the cost of both the backing store and the cache.
- Two separate systems lack an automatic atomic commit.
- The cache writer/provider becomes a dependency affecting write availability.
- Every write may populate the cache even for keys rarely read, wasting memory.
- Concurrent writes can update the cache out of order without a version guard.
- Write-through does not mean all replicas/readers become consistent instantaneously.

## 10. Write-Through: Choosing Ordering and Handling Partial Failures

"Synchronous" does not mean the cache and DB commit within a single transaction.

### 10.1. Cache First, DB Second

```text
1. Cache SET value=120
2. DB WRITE value=120
```

If the DB write fails, the cache may display 120 even though the source remains 100. If the cache write succeeds but the worker/process crashes before the DB write, an unauthoritative value has been exposed.

### 10.2. DB First, Cache Second

```text
1. DB WRITE value=120 (COMMIT)
2. Cache SET value=120
```

If step 2 fails, the DB is already 120 while the cache may still hold 100. Returning an error to the client at step 2 does not roll back the DB.

### 10.3. A Cache Writer Can Manage Failures Better

Provider-managed write-through can specify exact ordering and when to ACK. Even so, it still has to resolve failures across two systems without a shared atomic transaction.

### 10.4. Conceptual Failure Matrix

| Failure point | Consequence | Applicable policy |
|---|---|---|
| Cache update fails before DB write | No source write | Return error, idempotent retry |
| Cache update succeeds, DB write fails | Cache holds unauthoritative value | Roll back/invalidate cache, avoid early exposure |
| DB commits, cache update fails | Cache stale or miss | Invalidate/retry/outbox/TTL |
| Client timeout after DB commit | Unknown outcome at client | Operation ID, query DB status |
| Two writers commit DB in order, cache updates reverse | Cache keeps old copy | Source version and conditional cache update |
| Cache evicts right after write | Next read misses | Fallback/loader; never treat eviction as source data loss |

### 10.5. A Practical Distinction

If business rules allow the DB write to succeed when the cache fails, the API can choose **DB first + best-effort invalidation**. However, that contract is a **write path with degraded cache**, not a guarantee that "both always update together" as many assume when hearing write-through.

## 11. Write-Behind: Accepting Writes Fast, Persisting to DB Later

**Write-behind**, also called **write-back caching**, places write operations into a cache or update queue and performs the write to the backing store in a background process.

```text
Client
  |
  v
Application
  |
  | write(P100, value=120)
  v
Cache / Write Buffer
  |
  | accepted
  +----------------------> Client success/accepted
  |
  | async queue
  v
Background Flusher
  |
  | batch / retry / coalesce
  v
NoSQL Backing Store
```

The write path can have low latency because it does not wait for the database write. However, **the meaning of ACK changes**: the DB may still hold the old value.

### 11.1. Example

```text
T0: DB P100.price=100
T1: App writes cache price=120
T2: API returns "accepted"
T3: Worker has not flushed DB yet
T4: DB still has price=100
T5: Worker flushes successfully
T6: DB price=120
```

At T3, if the cache is lost and the write buffer is not durable, mutation 120 can vanish.

### 11.2. When Suitable

- High-frequency updates that can be batched/coalesced.
- Certain metrics/counters or state where tiny losses are allowed by contract.
- Workloads requiring write latency lower than backing-store RTT.
- A durable log/queue and recovery exist for writes that must not be lost.
- The system can tolerate the delay between accepted and persisted.

### 11.3. When Unsuitable If Naively Designed

- Authoritative payment capture/ledger.
- Final inventory requiring atomic reservation at source.
- Immediate security permission revocation.
- Data writes requiring full auditing of every intermediate mutation.
- Systems unable to tolerate delayed persistence or post-crash rollbacks.
- APIs promising "durably saved" while writing only to RAM.

**If the business cannot accept losing writes, using a volatile cache as the sole holder of accepted writes is a severe risk.**

## 12. Write-Behind: Queue Durability Is Central

A more reliable write-behind architecture can use a durable operation log:

```text
                 Application
                      |
                      | append operationId, key, version, payload
                      v
               Durable Write Log
                      |
                      | acknowledged according to durability policy
                      +-------> API returns ACCEPTED
                      |
                      v
                Async Flusher
                      |
                      v
                NoSQL Database
                      |
                      v
              Mark checkpoint / status
```

The cache can be updated on the same path or as a projection from the log:

```text
Durable Log ---> Cache View
         |
         +----> Backing Store
```

However, appending to the log and updating the cache **are not automatically atomic**. If the cache update fails after the log ACK, the system still needs replay to rebuild the cache or read pending state from the authority/queue.

### 12.1. Choosing the Source of Truth at Each Stage

- Before flusher commit: the accepted mutation may exist only in the durable log.
- After flusher commit: the NoSQL backing store holds the persisted state.
- The cache is a materialized latest view, yet can be lost/rebuilt.
- The read path needs to know whether pending unflushed mutations exist.

### 12.2. "Redis Has AOF" Does Not Prove Write-Behind Is Safe

Cache persistence and replication have their own configurations and ACK semantics. AOF fsync policies, failover, queue durability, process crashes, and consistency between cache keys and queue entries must be analyzed as a whole system—do not see AOF and equate it with a database transaction.

### 12.3. If the Queue Is Not Durable

State the loss window explicitly: e.g., state may be lost if a cache node crashes before flushing. Never apply this to financial data or writes that cannot be lost.

### 12.4. API Responses Must Be Semantically Honest

Returning `202 Accepted` can be appropriate when an operation has been durably stored per contract and is awaiting application. Returning `200 OK` with a message saying "committed to NoSQL" when the DB has not been written is semantically wrong.

## 13. Write-Behind: Ordering, Retries, and Idempotency

Suppose a key receives:

```text
W1: P100.version=41, price=100
W2: P100.version=42, price=120
W3: P100.version=43, price=130
```

If the flusher processes W3 before W2 due to retries:

```text
DB receives version 43
DB later receives version 42
```

A blind overwrite will revert the DB back to 120.

### 13.1. Version-Aware Conditional Upsert

Keep `version` on each aggregate, issued in order by the authority:

```text
if incoming.version > stored.version:
    apply incoming
else:
    ignore as stale/replayed
```

The condition must execute atomically at the DB. If events are **deltas** (such as `+1`) rather than snapshots, skipping version gaps can lose changes; you need ordering, idempotent operation IDs, or gap replay.

### 13.2. Worker Retries

- A DB write can commit while the response is lost.
- The worker can retry the same operation.
- The consumer can receive duplicate messages.
- A batch can partially succeed.

You need idempotency by `operationId`/`aggregateVersion`, error classification, backoff, and post-commit checkpointing.

### 13.3. Avoid Assuming End-to-End Exactly-Once

A broker's exactly-once mode does not automatically make an external DB write exactly once. You must use atomic guards at the sink or reconciliation.

### 13.4. Poison Messages

If an item is permanently invalid, the worker needs quarantine/dead-letter handling and alerting. Do not let one malformed message block the entire queue for all keys if proper isolation is possible.

## 14. Write-Behind and Write Coalescing

One benefit of write-behind is **coalescing multiple updates into a single final write**.

```text
Cache P100.price:
  100 -> 110 -> 120 -> 125

Flusher writes DB:
  price=125
```

If the business only needs the **final state** of a preference, dropping intermediate values can be valid.

### 14.1. Do Not Coalesce Events That Carry Individual Meaning

Commands:

```text
DEBIT 10
DEBIT 20
CREDIT 5
```

cannot be arbitrarily collapsed into "balance=75" while dropping audit trails if the application is a ledger. Each operation has its own identity and accounting obligation.

### 14.2. Snapshot vs. Delta

- **Snapshot write:** can keep only the latest version if intermediate states hold no business value.
- **Delta operation:** must apply the exact count/order or use CRDTs/atomic counters.
- **Side effects:** never drop a committed email, payment, or shipment instruction.

### 14.3. Backpressure

If producers generate 10,000 writes/s while the flusher only persists 5,000 writes/s, the backlog grows unboundedly:

\[
\text{backlog growth}=10\,000-5\,000=5\,000\ \text{operations/s}
\]

After 10 minutes, under this simple model the backlog grows by roughly 3 million operations. You need queue capacity limits, admission control, batching, rate limiting, and latency alerting.

## 15. Write-Around: A Related Strategy Worth Knowing

Although the main topic covers four strategies, **write-around** is frequently mentioned in the same comparison table.

Write-around:

```text
WRITE -> NoSQL DB
         (does not put new data into cache)

READ  -> Cache
           miss -> DB -> cache
```

It acts like a write-path variant of cache-aside:

- Reduces cache pollution from writes that are never read.
- The first read after a write may miss.
- Must **invalidate the old entry** if the key was already cached; otherwise reads return stale data.

Thus, saying "write-around does not touch the cache" is only safe for keys never cached before or under another invalidation/version protocol. When updating an already cached key, skipping invalidation causes staleness.

## 16. Comparison Table of the Four Strategies

| Criterion | Cache-aside | Read-through | Write-through | Write-behind |
|---|---|---|---|---|
| Primarily defined path | Read (and app-driven invalidation) | Read | Write | Write |
| Who handles read misses? | Application | Cache/loader abstraction | Depends on pairing | Depends on pairing |
| Who calls backing store on write? | Application | Not dictated by read-through | Cache writer synchronously | Worker/flusher asynchronously |
| Data in cache right after write? | Usually no if invalidated | No default rule | Usually yes, if successful | Usually yes at write-accepting tier |
| Data in DB upon ACK? | Yes if DB write committed per contract | Depends on paired write path | Per write-through contract, usually yes | Not guaranteed |
| Write latency | Usually DB + invalidate | Depends on other write path | Waits for DB + cache work | Can be low if waiting only for buffer/queue |
| Stale read risk | Invalidation/race/TTL | Loader/TTL/invalidation | Partial failure/ordering/replica lag | Pending writes/read routing/flush lag |
| Risk of losing accepted writes on cache crash | Usually low if DB committed | Not decided by read-through | Depends on backing-store commit | High if write buffer is not durable |
| Cache pollution from write-only data | Usually low | Usually low | Can be high | Can be high |
| Operational complexity | Moderate | Moderate, provider-dependent | Moderate–high | High |
| Typical use case | Catalog/profile reads | Cache provider with loader | Immediate re-reads after write, sync write | High write rate, async persistence acceptable |

**You cannot compare durability or consistency without knowing the paired read/write paths and actual ACK contract.** A system can pair **read-through + write-through**, or **read-through + write-behind**.

## 17. Consistency: Reading the Latest Value Is Different from Raising Cache Hits

Common requirement levels:

### 17.1. Eventual/Bounded Staleness

The cache can hold old values for a window bounded by TTL/invalidation lag. Suitable for catalogs, non-sensitive feature flags, and certain dashboards.

### 17.2. Read-Your-Writes

After the same client updates a profile, that client's subsequent read must see its own change.

Techniques:

- Return the updated object directly from the write response.
- Temporarily route reads to the authoritative DB.
- Attach a session version so only sufficiently fresh cached versions are accepted.
- Update the cache with a version guard per protocol.
- Wait for a projection/invalidation watermark (if SLO permits).

Do not assume write-through or cache-aside automatically guarantees read-your-writes across all regions.

### 17.3. Monotonic Reads

If a client has already seen version 42, it should not see version 41 next in the same session. Use session tokens/minimum versions and fall back when the cache is stale.

### 17.4. Linearizable Decisions

When checking whether exactly one item remains in inventory or whether permissions were revoked, the decision must be guarded at the authority/conditional write or an equivalent strong protocol. Cache-aside with a 1-second TTL **does not magically provide linearizability**.

### 17.5. Strict Freshness vs. Fast Fallback

Some features can serve stale-if-error, while others must fail closed. This is a decision driven by business invariants, not by toggling `cacheFallbackEnabled=true` on every endpoint.

## 18. TTL: A Time-Bounding Layer, Not a Complete Synchronization Mechanism

**Time to Live (TTL)** defines the retention duration of a cache entry under cache semantics.

```text
SET product:P100 value ttl=300 seconds
```

If writes do not invalidate, in a simple model an entry can be stale up to its TTL. Yet you must also account for:

- Does TTL reset on refresh/overwrite?
- Does the cache use stale-while-revalidate?
- Do other replica/CDN tiers have their own TTLs?
- Clock and expiration semantics;
- Can a cache fill race create a stale entry after invalidation?
- Can fresh data be overwritten from a stale projection?

**TTL=60 seconds is not a firm promise that "data is stale for at most 60 seconds"** across every pipeline. An entry refilled from a stale source or another cache tier can extend staleness further.

### 18.1. TTL Too Long

Reduces misses but increases stale data duration and slows down rollout of fixes.

### 18.2. TTL Too Short

Shrinks the stale window but increases DB load, stampedes, and connection pressure.

### 18.3. TTL Jitter

If one million keys all expire at exactly 5 minutes, a burst of misses can occur simultaneously.

```text
baseTTL = 300s
jitter  = random 0..60s
effectiveTTL = 300..360s
```

Jitter spreads out expirations. Never use a random TTL as a substitute for a consistency policy.

### 18.4. Expiration and Eviction

An entry can disappear before its TTL expires due to memory pressure/eviction. The read path must treat a cache miss as normal and never cause business errors if the DB still holds the data.

## 19. Invalidation by Key, List Queries, and Derived Projections

Caching one item by ID is relatively clear:

```text
product:P100 -> Product P100
```

However, a product may appear in many cached queries:

```text
product:P100
category:books:page:1
search:java:page:2
home:recommendations:VN
seller:S10:products
```

Updating Product P100 requires considering which keys/collections depend on the updated content.

### 19.1. Cache Invalidation Is Hard Because of Dependency Graphs

Not every query cache can enumerate all keys dependent on an item, especially full-text search or recommendations.

### 19.2. Approaches

- Invalidate the object key and give list caches shorter TTLs.
- Tag-based invalidation if supported by the cache.
- Generation/namespace keys, e.g., `category:books:v12:page1`.
- Query caches keyed by snapshot/version watermark.
- CDC/outbox updating projections.
- Avoid caching queries whose membership changes too frequently.

### 19.3. Versioned Namespaces

Instead of deleting thousands of keys:

```text
Old: category:books:g17:page1
New: category:books:g18:page1
```

Readers use generation 18; generation 17 keys expire naturally. However, generations must be issued/updated atomically in the proper scope, with a plan for reclaiming old keys.

### 19.4. Security/Permissions Must Not Rely on Stale List Caches

A list cached for user A cannot be reused for user B if ACL/tenant-specific data is involved and the cache key lacks the proper permission scope.

## 20. Cache Stampede (Thundering Herd)

When a hot key expires, hundreds of requests miss together and hit the DB simultaneously:

```text
            1000 requests
                  |
                  v
          Cache P100 expired
             /  / | \  \
            v  v  v  v  v
         Many database reads
```

A single hot key can overload the DB even when the overall cache hit rate was previously very high.

### 20.1. Single-Flight / Coalescing

One leader within an appropriate scope loads the data while other requests wait for the same result:

```text
Cache MISS
   |
   +--> loader 1 -> DB -> fill cache
   |
   +--> waiters -> reuse loaded result
```

In-process single-flight only coalesces within a single JVM. Multi-instance systems may need distributed coordination if all instances together generate heavy load.

### 20.2. Locks Need Timeouts

A loader dying while holding a lock can stall requests forever without a TTL/deadline. Stale lock owners can also write old values, so important fills need generation/version guards.

### 20.3. Stale-While-Revalidate

Lets a reader return slightly stale data while a worker refreshes in the background. Suitable for read endpoints tolerating staleness, unsuitable for financial/permission decisions needing current state.

### 20.4. Refresh-Ahead

Refreshes keys before TTL expires based on popularity/freshness policy. Consumes background resources even if a key is no longer accessed.

### 20.5. Negative Caching

Caches a "does not exist" result briefly to avoid repeated DB queries for non-existent keys. However, avoid keeping "not found" too long after an entity is newly created.

## 21. Negative Caching: Avoiding Unbounded Cache Misses

For example, a bot repeatedly calls non-existent product IDs:

```text
GET /products/random-id
  -> cache MISS
  -> DB NOT_FOUND
  -> repeated hundreds of thousands of times
```

If only positive results are cached, every request hits the DB.

You can store a sentinel:

```text
cache product:unknown-id = __NOT_FOUND__  TTL=10s
```

### 21.1. Risks

- The product might be created right after the negative result is cached.
- Negative cache keys must never omit tenant/ACL scope.
- Never turn a temporary DB timeout into "not found."
- Do not cache security denials as permanent state when permissions can change.
- Negative TTLs are typically shorter than positive TTLs, depending on workload.

### 21.2. Distinguishing Absence from Errors

```text
DB returns 404/not found -> negative cache candidate
DB returns timeout/5xx -> failure path, do not mark absent
```

Caching a transient failure as not-found can turn a temporary outage into a persistent data-visibility bug.

## 22. Multi-Tier Caches: Local L1 and Redis L2

A Java application may use:

```text
Application Instance A       Application Instance B
      |                            |
   L1 Caffeine                  L1 Caffeine
      |                            |
      +-----------+----------------+
                  |
               L2 Redis
                  |
                NoSQL
```

### 22.1. Benefits

- L1 eliminates network RTT to Redis.
- L2 shares cached data across multiple application instances.
- The DB is only hit when both L1 and L2 miss.

### 22.2. More Complex Invalidation

Deleting from Redis does not automatically clear L1 in every JVM. Instances need:

- Short local TTLs;
- Pub/sub invalidation or event streams with recovery;
- Version checks;
- Generation keys;
- Fallback to the authoritative source when a session carries a `minVersion`.

### 22.3. Pub/Sub Is Not a Durable Event Log

An offline instance can miss a pub/sub invalidation. Never treat publishing a Pub/Sub message as proof that every L1 cache deleted the key.

### 22.4. Cascading Staleness

A stale L1 cache can keep serving old data even after L2 Redis is updated. Measure freshness across the **end-to-end read path**, not just Redis state.

## 23. Redis Cache Keys and Serialization in Java

A readable key design:

```text
prod:product:tenant=T42:id=P100:v1
```

Considerations:

- Environment: dev/staging/prod must not accidentally share namespaces.
- Tenant/user/role scope when data has access restrictions.
- Schema version to evolve JSON formats.
- Key length and memory footprint.
- Whether the data contains PII or secrets.
- Hash slots when running multi-key Redis Cluster scripts.
- Per-data-type TTLs.

### 23.1. Cache Payloads with Metadata

```json
{
  "schemaVersion": 1,
  "sourceVersion": 42,
  "cachedAt": "2026-11-14T10:00:00Z",
  "value": {
    "id": "P100",
    "name": "Java Handbook",
    "priceMinor": 120000
  }
}
```

`cachedAt` helps observability, while the source version is a better basis to prevent overwriting with an older mutation.

### 23.2. Avoid Arbitrary Java Native Serialization

Java binary serialization carries compatibility and security risks if untrusted data is deserialized. For Redis shared across services, JSON/MessagePack/Protobuf with explicit schema versions are usually easier to manage as needed.

### 23.3. Monetary Prices

Never use `double` for exact selling prices. Store `long priceMinor` or an appropriate decimal type for the currency, and ensure mappers do not lose precision.

### 23.4. Cache Key Injection and Cardinality

If user input becomes an unbounded key or prefix, an attacker can generate millions of distinct keys causing memory pressure. Enforce validation, quotas, and TTLs.

## 24. Java Spring Boot: Cache-Aside with StringRedisTemplate

A fairly complete example. `ProductStore` is an adapter to the authoritative NoSQL store; it can be backed by MongoDB, DynamoDB, or another engine. The example uses Redis to cache JSON.

```java
import java.util.Optional;

public interface ProductStore {
    Optional<Product> findById(String id);
}

public record Product(
        String id,
        String name,
        long priceMinor,
        long sourceVersion
) {}
```

Service:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public final class ProductCacheAsideService {

    private static final Duration TTL = Duration.ofMinutes(5);

    private final ProductStore source;
    private final StringRedisTemplate redis;
    private final ObjectMapper json;

    public ProductCacheAsideService(
            ProductStore source,
            StringRedisTemplate redis,
            ObjectMapper json
    ) {
        this.source = source;
        this.redis = redis;
        this.json = json;
    }

    public Optional<Product> findById(String productId) {
        String key = "product:v1:" + productId;

        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            try {
                return Optional.of(
                        json.readValue(cached, Product.class)
                );
            } catch (JsonProcessingException malformed) {
                // A corrupted cache payload is not the source of truth.
                redis.delete(key);
            }
        }

        Optional<Product> fromDb = source.findById(productId);

        fromDb.ifPresent(product -> {
            try {
                redis.opsForValue().set(
                        key,
                        json.writeValueAsString(product),
                        TTL
                );
            } catch (JsonProcessingException serializationError) {
                throw new IllegalStateException(
                        "Cannot encode product", serializationError
                );
            }
        });

        return fromDb;
    }
}
```

### 24.1. Read Flow of the Code

1. Call Redis.
2. If valid JSON is present, return the cached product.
3. On miss/malformed payload, call the database via `ProductStore`.
4. If found, serialize to JSON and set TTL.
5. Return the result.

### 24.2. Limitations to State Explicitly

- The example does **not** yet handle Redis-unavailable fallback; `RedisConnectionFailureException` can fail reads. If the product wants fail-open, a bounded policy is needed.
- No negative caching yet.
- No single-flight or anti-stampede protection yet.
- No race-safe versioned fill yet.
- `productId` needs validation/key encoding to prevent key collisions and cardinality abuse.
- `ProductStore` might read from a stale replica; version guards must rely on authoritative semantics.
- JSON mapping requires a version/Jackson configuration supporting records.
- Whether `fromDb` is returned if Redis SET fails depends on error handling inside the block; that decision must match the SLO.

**This snippet illustrates cache-aside; it does not prove strong consistency has been achieved.**

## 25. Java: DB-First Write Path and Invalidation

A source write interface:

```java
public interface ProductCommandStore {
    Product changePrice(
            String productId,
            long newPriceMinor,
            long expectedVersion
    );
}
```

Illustrative service:

```java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCommandService {
    private final ProductCommandStore source;
    private final StringRedisTemplate redis;

    public ProductCommandService(
            ProductCommandStore source,
            StringRedisTemplate redis
    ) {
        this.source = source;
        this.redis = redis;
    }

    public Product changePrice(
            String productId,
            long newPriceMinor,
            long expectedVersion
    ) {
        // Contract: source.changePrice returns after the
        // NoSQL authoritative write has committed.
        Product updated = source.changePrice(
                productId, newPriceMinor, expectedVersion
        );

        // If cache DELETE fails: the DB has still committed.
        redis.delete("product:v1:" + productId);
        return updated;
    }
}
```

### 25.1. `expectedVersion` Must Be Enforced at the DB

`ProductCommandStore` must use an atomic conditional update/CAS. Simply reading first and calling an unconditional `save` renders the version parameter useless.

### 25.2. Critical Failure Point

The DB commit succeeds, then Redis DELETE fails. The client may receive an exception even though the DB already wrote; retries need operation identity/versioning to avoid duplicate writes.

### 25.3. `@Transactional` Needs Attention to Commit Timing

If a Spring `@Transactional` method wraps both `changePrice` and `redis.delete`, the DB transaction might not yet be committed when Redis is deleted (depending on transaction manager and flow). One option is **post-commit** invalidation, though a post-commit callback can still be lost if the process crashes.

### 25.4. Choose Outbox When Reliable Invalidation Is Needed

Inside the DB transaction:

```text
UPDATE Product price/version
INSERT Outbox(ProductChanged, productId, version)
COMMIT
```

A relay/consumer reads the event and invalidates/version-updates the cache. Since invalidation events can arrive later, the read path still has a staleness window; use the authoritative source for decisions needing immediate visibility.

## 26. Spring Cache Annotations: Using the Right Contract

An example:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;

public class ProductService {

    @Cacheable(cacheNames = "products", key = "#id")
    public Product get(String id) {
        return loadFromNoSql(id);
    }

    @CacheEvict(cacheNames = "products", key = "#id")
    public void invalidate(String id) {
        // Acts solely as a trigger for cache eviction.
    }

    private Product loadFromNoSql(String id) {
        throw new UnsupportedOperationException(
                "Implement authoritative read"
        );
    }
}
```

In real code, `loadFromNoSql` must be replaced by a repository/driver; Spring Cache must be enabled, and `CacheManager`, serializers, and TTLs configured.

### 26.1. `@CachePut`

`@CachePut` normally forces the method to execute and places the result into the cache per annotation semantics. It **does not create a synchronous transaction between Redis and NoSQL**.

### 26.2. `@CacheEvict` and Transaction Boundaries

Inspect whether the annotation runs before or after method invocation and how it interacts with the DB transaction. If post-commit invalidation is desired, use transaction-aware/after-commit integration, or outbox/CDC for crash durability.

### 26.3. AOP Proxies

A method invoked from within the same object can bypass the Spring proxy and fail to trigger `@Cacheable` under standard proxy configurations.

### 26.4. Cache Keys

Do not use `#id` for a multi-tenant cache if `id` is only unique within each tenant. The cache key must capture the proper data scope.

## 27. Java: Read-Through Loader Abstraction

True read-through requires a loader registered with the cache layer.

An illustrative interface:

```java
import java.util.Optional;

public interface LoadingCache<K, V> {

    // Cache layer invokes loader itself on miss.
    Optional<V> get(K key);

    interface Loader<K, V> {
        Optional<V> load(K key);
    }
}
```

Conceptual configuration:

```java
LoadingCache.Loader<String, Product> loader =
        productId -> productStore.findById(productId);

// API to create a loading cache depends on the cache provider.
// There is no universal create() syntax across all caches.
LoadingCache<String, Product> products =
        configureCacheWithLoader(loader);
```

`configureCacheWithLoader` above is **pseudocode**, not a Java method defined in the JDK.

### 27.1. Concrete Library Example: Caffeine LoadingCache

Caffeine provides a local in-memory `LoadingCache` inside the JVM:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, Product> cache =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .build(productId ->
                        productStore.findById(productId)
                                .orElse(null));

Product product = cache.get("P100");
```

Caffeine has specific semantics for null/missing values; this example only illustrates a loader. Using negative caching/Optionals requires choosing an explicit representation; do not assume every implementation stores `null` as a positive entry.

### 27.2. Local Read-Through Has No Distributed Coherence

Each JVM has its own cache. If instance B updates the DB, instance A's cache does not automatically find out. You need TTLs, broadcast invalidation with recovery, or version checking as required.

### 27.3. Read-Through in Distributed Cache Providers

Some providers offer built-in `CacheLoader`/`CacheWriter` extensions. Check whether the loader runs on the client or server, plus security, remote latency, retries, and cluster failover.

## 28. Java: Write-Through via a Cache Writer

A conceptual abstraction:

```java
public interface SynchronousWriteThroughCache<K, V> {

    // Abstraction contract:
    // Only return success after backing store write is confirmed.
    void put(K key, V value);

    V get(K key);
}
```

A cache writer:

```java
public interface BackingStoreWriter<K, V> {
    void persist(K key, V value);
}
```

Flow:

```text
cache.put(P100, value)
  |
  +-- writer.persist(P100, value) [synchronous]
  |
  +-- cache update/invalidate according to policy
  |
  +-- return or propagate failure
```

**This is architectural pseudocode**, not an atomic commit guarantee between Redis and MongoDB. You must define:

- If the DB commits and then cache set fails, what does `put` return?
- If source version 42 committed, what blocks a late cache update from version 41?
- If the user retries, is the operation idempotent?
- If the cache is unavailable, does the system allow writing directly to the DB?
- If the cache evicts the value right after `put`, how are read misses handled?

A specific provider may offer stronger or weaker guarantees than this example; always read the product documentation.

## 29. Java: Write-Behind Workers Need a Durability Contract

Illustrative design:

```java
public record UpdatePriceCommand(
        String operationId,
        String productId,
        long newPriceMinor,
        long aggregateVersion
) {}

public interface DurableCommandLog {
    void appendAndConfirm(UpdatePriceCommand command);
}

public interface ProductWriter {
    // Atomic conditional write + idempotency in NoSQL.
    void applyIfNewer(UpdatePriceCommand command);
}
```

Producer:

```java
public final class PriceWriteBehindApi {
    private final DurableCommandLog log;

    public PriceWriteBehindApi(DurableCommandLog log) {
        this.log = log;
    }

    public String accept(UpdatePriceCommand command) {
        log.appendAndConfirm(command);
        // "ACCEPTED": command is durable in the log,
        // not yet promising NoSQL backing store persistence.
        return "ACCEPTED";
    }
}
```

Consumer:

```java
public final class PriceFlusher {
    private final ProductWriter writer;

    public PriceFlusher(ProductWriter writer) {
        this.writer = writer;
    }

    public void handle(UpdatePriceCommand command) {
        // Must be idempotent / version-aware at sink.
        writer.applyIfNewer(command);

        // Broker checkpoint/ACK only after DB confirms
        // per contract. If ACK is lost, retry remains safe.
    }
}
```

### 29.1. Missing Cache View

The API can update a Redis cache view from the durable log or from the newly accepted command. However, the cache view can lag; if immediate read-your-writes is required, design read-your-pending-writes, session tokens, or overlays from the authoritative pending log.

### 29.2. Do Not Treat This Code as a Production-Complete Write-Behind System

It omits broker implementations, retry/backpressure, dead-letter handling, transaction metadata, payload validation, permissions/authentication, failure recovery, and cache coherence.

### 29.3. Version Guards Alone Are Insufficient for Delta Events

If the command is `INCREMENT 1`, skipping an older version after a newer version arrives can lose an increment. You need applied operation IDs/sequences or an ordered stream per key.

### 29.4. The API Should Expose Operation Status

A read endpoint:

```text
GET /operations/{operationId}
```

can return:

```json
{
  "operationId": "op-100",
  "status": "ACCEPTED",
  "sourcePersisted": false
}
```

After the flusher runs:

```json
{
  "operationId": "op-100",
  "status": "PERSISTED",
  "sourcePersisted": true
}
```

Never announce "updated NoSQL" when data has only been accepted into a queue.

## 30. Redis Transactions, Lua, and Atomicity Boundaries

Redis can support atomic operations on a single server or appropriate script path, yet this **does not constitute a transaction spanning Redis and another NoSQL database**.

### 30.1. MULTI/EXEC

A Redis transaction coordinates commands inside Redis under its own semantics; it does not encompass MongoDB transactions or payment providers.

### 30.2. Lua/Scripts

A script can atomically check a version and update a cache hash by key on a single Redis node where supported.

Pseudocode:

```text
cacheUpdateIfNewer(key, incomingVersion, incomingPayload):
    current = HGET key version
    if incomingVersion > current:
        HSET key version=incomingVersion,
                 payload=incomingPayload
        EXPIRE key ttl
        return UPDATED
    else:
        return IGNORED_STALE
```

In Redis Cluster, a multi-key script must obey hash slot restrictions. If a key is evicted and loses its version, a stale event could recreate the key; apply retention or source checks as required.

### 30.3. Atomic Cache Updates Do Not Create DB Commits

Even if a version-guard script is safe inside Redis, the authoritative DB can still fail. Clarify write-through/write-behind behavior and recovery at the Redis–NoSQL boundary.

### 30.4. Cache Locks Do Not Replace Source Transactions

A distributed lock from Redis does not automatically protect an inventory update if the lease expires and an old worker still writes. Use fencing/version guards at the source.

## 31. Cache-Aside for Profiles: Read-Your-Writes and OCC

User U42 updates an address:

```text
GET /profiles/U42
  -> cache hit version 7

PATCH /profiles/U42
  If-Match version 7
  -> source commits version 8
  -> cache invalidate pending

GET /profiles/U42
  -> cache may still be version 7
```

To preserve UX:

- Return profile version 8 from the PATCH response.
- Have the client require minimum version 8 on the next GET.
- If the cache returns v7, bypass the cache and read the authoritative source.
- Relay invalidation so other users quickly see v8.
- Keep TTL as a secondary bound when invalidation is delayed.

**Version checks must compare within the same entity/aggregate**—never compare an Order version against a Profile version.

### 31.1. Concurrent Updates

Two clients edit the profile starting from version 7; to prevent lost updates, the source uses CAS/optimistic concurrency control. Cache invalidation alone does not stop both from overwriting a stale version.

### 31.2. Does Write-Through Always Guarantee Read-Your-Writes?

No, not if reads hit a stale L1 cache or an unsynchronized regional replica. An end-to-end path enforcing minimum version is still required.

### 31.3. Never Read the Cache to Decide Permissions

A cached profile must not serve as the source confirming admin privileges when revocation requires immediate effect. You can display name/avatar from cache while checking ACLs at the authority.

## 32. Caching Catalogs and Product Prices

Read-heavy, write-light catalogs are a good fit for cache-aside or read-through.

```text
Read QPS  = 1000
Cache hit = 90%
Source reads ~100/s in a simple model
```

Product prices can change, and users must see the accurate price at checkout.

### 32.1. Product Details

Detail caches can store display price, name, and description with TTL/invalidation.

### 32.2. Checkout

Right before computing totals and placing an order, the backend must apply the authoritative pricing policy and version rather than trusting stale client or cache prices.

### 32.3. Price Promotions

A promotion has `effectiveFrom`/`effectiveTo`; random TTLs do not guarantee exact start/end transitions. Use scheduled invalidation and source verification at purchase time.

### 32.4. Query Caches

A "discounted products" listing may span thousands of query keys; invalidating a single object P100 does not clear list caches. A projection freshness strategy is required.

## 33. Inventory and Ticketing: Never Use Cache as the Decision Authority

Suppose exactly one unit remains:

```text
Cache inventory P100.available = 1
Client A reads cache => 1
Client B reads cache => 1
```

If both clients decrement the cache and ACK, overselling can happen; if LWW/repair later keeps one final value, two confirmations have already occurred.

### 33.1. The Right Path

```text
Client -> Inventory Authority
             |
             | atomic condition available >= quantity
             v
         NoSQL source
             |
             | reservation outcome committed
             v
         Outbox/Cache invalidation
```

### 33.2. What Is the Cache Useful For?

- Displaying approximate "in stock" counts on catalog pages.
- Reducing load from non-decisional reads.
- Serving a watermarked read model for browsing.

### 33.3. What Does the Cache Not Do?

It never replaces conditional reservation at the source when business invariants forbid overselling.

### 33.4. "In Stock" and "Reserved Successfully" Are Different

The frontend may display in-stock based on the cache, yet the reserve API must return `RESERVED` only after an authority commit. If stock ran out, return conflict/out-of-stock even if the UI just showed a positive count.

## 34. Financial Data, Permissions, and Session State

### 34.1. Balance/Ledger

Never write-behind a balance already announced as committed solely into a volatile cache. Ledger entries must be persisted under a financial durability/integrity contract.

### 34.2. Security Permissions

A cached `isAdmin=true` may become invalid right after revocation. For sensitive actions, use authoritative checks, revocation epochs, or token-version/fail-closed policies.

### 34.3. Session/Token Cache

Redis is frequently used for sessions or token metadata with TTLs. However, TTL expiration, replication, and failover must match security requirements. If logout/revocation must take effect immediately, design explicit revocation paths and stale-session rejection.

### 34.4. Rate Limiters

A Redis atomic increment can work for counting requests in a window, though failover/eviction can reset counts. For hard financial quotas or billing, use a separate authoritative source and reconciliation.

### 34.5. Counters/Metrics

Write-behind/coalescing can be acceptable for approximate telemetry, provided precision limits, acceptable loss, and duplicate-increment prevention are stated explicitly.

## 35. Multi-Region Caches and Consistency

An application with Redis caches in multiple regions:

```text
             Global Product Source
                /             \
               v               v
          Region East       Region West
           Redis E           Redis W
              |                 |
             API E             API W
```

An update in East commits to the source while West's cache key is not yet invalidated. Users moving across regions may see the old price.

### 35.1. Multi-Region CDC/Outbox

An event can be dispatched to each cache region carrying `aggregateVersion`. Consumers must be idempotent, handle out-of-order delivery, and preserve tombstones/versions where needed.

### 35.2. Clock Skew

If wall-clock timestamps across regions are used to pick the "newer" cache value, clock skew can let an older update win. Scoped source versions/commit tokens are safer.

### 35.3. Eviction Is Not Synchronization

One region evicting a key does not cause other regions to observe the new version.

### 35.4. Cross-Region Network Partitions

If cache E keeps serving stale public product views while the source is unreachable, the API must treat this as degraded mode. Stale permissions or inventory counts must never confirm business operations.

### 35.5. Session `minVersion`

You can attach `minSourceVersion` to a client session and reject cache payloads with lower versions; the fallback must reach the authoritative source or a sufficiently fresh path rather than accidentally routing to another stale replica.

## 36. Cache Warming and Cold Starts

When deploying a fresh Redis cluster or after a cache cluster loses data, the hit ratio can plummet.

### 36.1. Cold Miss Surge

```text
Before restart: hit rate 95%
After restart:  hit rate 0%
Source QPS: sudden spike
```

If the source cannot sustain 100% of read traffic, a cache outage can cascade into a DB outage.

### 36.2. Ways to Warm a Cache

- Preload measured hot keys.
- Lazy warm with single-flight.
- Gradual traffic shift/canary.
- Rate-limit read fills.
- Serve stale fallback only where permitted.
- Temporarily scale up source capacity.
- Bounded pattern-based prefetching.

### 36.3. Do Not Unconditionally Preload the Entire Database

If the dataset is terabytes while the working set is a few gigabytes, warming everything wastes memory and evicts hot keys from the cache.

### 36.4. Cache Warming Needs Permission Scope

Never preload private data into shared keys lacking tenant/user context.

## 37. Cache Unavailable Incidents: Fail-Open or Fail-Closed?

### 37.1. Fail-Open

If Redis is down, read directly from the NoSQL DB. Fits read-only/catalog paths if the source has capacity and deadlines:

```text
Cache timeout -> guarded fallback to DB
```

Risk: all clients falling back together can create a database avalanche. Use circuit breakers, concurrency budgets, and rate limiting.

### 37.2. Fail-Closed

Reject the operation if safety state or permissions cannot be verified. Fits cases where the cache/authority holds mandatory decision state and no adequate alternative exists.

### 37.3. Stale-If-Error

Can serve cached data past its freshness window when the DB is down:

```json
{
  "productId": "P100",
  "priceMinor": 120000,
  "dataFreshness": "STALE"
}
```

This is a product decision that must be explicitly specified—never apply it to payments, ACLs, or inventory reservations.

### 37.4. Write-Behind Cache Down

If write-behind uses the cache as the sole holder of ACKed but unflushed writes, a cache outage is a **data-loss risk**, not merely a performance drop. Recovery must rely on a durable log and contractual replay.

## 38. Failure Matrix by Strategy

| Incident | Cache-aside | Read-through | Write-through | Write-behind |
|---|---|---|---|---|
| Cache miss | App calls DB | Cache loader calls DB | Per paired read path | Per paired read path |
| Cache down on read | App can fall back to DB | Loader/provider may fail/fallback per contract | Depends on read path | May miss pending writes |
| DB down on read miss | Miss cannot load, optional stale fallback | Loader fails or serves stale per policy | Depends on read path | Cache may hold provisional data |
| DB down on write | DB-first write fails | Not dictated by read-through | Sync write fails per contract | Queue may accept, backlog grows |
| Cache update/invalidation fails after DB commit | Stale; needs retry/outbox/TTL | Same if read-through pairs with invalidation | Partial failure requires policy | Cache view can drift from pending log |
| Worker/flusher down | Usually none | Not dictated by read-through | No async flusher by definition | Backlog grows; durability depends on queue |
| Cache eviction | Read miss, reload | Loader reloads | Read miss can reload | Pending write at risk if stored only in cache |
| Out-of-order writes | Stale fill/invalidation race | Depends on loader policy | Cache update race | DB flush/replay race |
| API timeout after DB commit | Unknown write outcome | Depends on other write path | Unknown/partial outcome | Accepted vs. persisted must be separated |
| Miss storm | DB overload | Loader overload | Depends on read path | Depends on read path |

This matrix is a conceptual model and does not replace cache provider documentation or project-specific design.

## 39. Monitoring: Hit Rate Alone Is Insufficient

A cache with a 99% hit rate can still return stale data for the 1% of business-critical reads. A 70% hit rate can be well optimized if misses fall on low-priority keys.

### 39.1. Hit/Miss Metrics

\[
\text{hit ratio}=
\frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}
\]

For example, 9,000 hits out of 10,000 lookups → 90% hit ratio.

### 39.2. Latency

- Cache GET p50/p95/p99.
- Source DB read p50/p95/p99.
- End-to-end API read latency.
- Eviction refill latency.
- Write-through latency.
- Write-behind accepted latency and persistence delay.

### 39.3. Write-Behind Lag

\[
\text{flush lag}=\text{time persisted}-\text{time accepted}
\]

Measure p50/p95/p99, oldest pending operation age, and backlog size.

### 39.4. Consistency/Freshness

- Source version − cached version for the same key.
- Stale read rate via sampling/validation.
- Invalidation delivery delay.
- Out-of-order/replayed events.
- Version-guard rejections.
- Negative-cache false misses.
- Clock skew if timestamps are used.
- Source-read failovers/forced bypasses.

### 39.5. Capacity

- Redis memory used and eviction count.
- Cache key cardinality.
- Hot keys/hot tenants.
- Connection pool utilization.
- Read amplification on misses.
- DB CPU/IO during cold starts.
- Queue storage/headroom and retry DLQ.

### 39.6. Business Metrics

- Overselling after cached inventory reads.
- Wrong prices at checkout.
- Revoked permissions still permitted.
- Payment status mismatches.
- Session invalidation delay.
- Lost accepted writes in write-behind.

**The goal of caching is to lower cost while upholding the data contract**, not to maximize hit ratio at all costs.

## 40. Cost and the Read-Load Math

Suppose:

- Read rate: 2,000 requests/second.
- Expected hit ratio: 85%.
- Each miss triggers one DB read (ignoring duplicate loads, retries, and prefetching).
- Cache lookup on every request.

Then:

\[
\text{DB reads/s}\approx 2000\times(1-0.85)=300
\]

DB load drops from roughly 2,000 reads/s to 300 reads/s in this simple model.

### 40.1. Do Not Infer p99 Latency from a Weighted Average

Suppose a cache hit takes 2 ms and a DB miss takes 50 ms. Simple mean:

\[
E[L]\approx 0.85\times2+0.15\times50=9.2\text{ ms}
\]

However, p99 will be dominated by the miss path when misses account for 15%, even before queueing and hot keys. Never use the mean formula to claim p99=9.2ms.

### 40.2. Cache Costs Must Also Be Counted

- Memory and replication of the Redis/cache cluster.
- Serialization/deserialization CPU.
- Network hops and TLS.
- Cache invalidation/events/CDC.
- Cache stampede mitigation.
- Operational maintenance.
- Durable queue storage for write-behind.

### 40.3. For Write-Heavy Workloads

Write-through may add cache writes that are never read again. Write-behind can reduce DB write volume via coalescing, yet requires queues/persistence/recovery. Measuring throughput alone is not enough; measure durability and business errors.

## 41. Testing: Cache-Aside

### Test 1 — Hit

Cache has `P100` version 5. Call `read(P100)`: no source query should be required per contract.

### Test 2 — Miss

Cache is empty. Source returns version 5. App stores the key with TTL and returns data.

### Test 3 — Source Not Found

Source returns absent. If negative caching is enabled, store a short-TTL sentinel; do not cache transient errors as absent.

### Test 4 — Update + Invalidate

Source commits version 6; cache key is deleted; next read loads version 6.

### Test 5 — Slow Miss Race

Reader A reads version 5 but pauses before filling; Writer B commits version 6 then invalidates; A resumes and fills. Verify the version guard or explicitly designed stale policy.

### Test 6 — Cache Delete Failure

Source commits, yet Redis DELETE times out. Verify outbox/retry/TTL, API outcome, and freshness SLO.

### Test 7 — Concurrent Cold Miss

100 clients miss simultaneously. Observe DB QPS and single-flight/locking behavior.

### Test 8 — Cache Outage

Redis is down. Does the fail-open read path enforce a concurrency limit or overload the DB?

## 42. Testing: Read-Through and Write-Through

### Test 9 — Loader Invoked Once per Miss

Within the coalescing scope promised by the cache provider, multiple concurrent misses trigger only the contractual number of loads.

### Test 10 — Loader Fails

Cache miss, DB timeout. Does the cache store the error as a positive value? Does stale-if-error apply?

### Test 11 — Write-Through Success

The cache writer confirms backing-store commit before the API reports success, per design.

### Test 12 — DB Fails After Provisional Cache Update

An unauthoritative value must never remain as committed.

### Test 13 — DB Commits Then Cache Set Fails

Define client outcome and recovery. Do not retry as a new business operation if the DB already committed.

### Test 14 — Out-of-Order Cache Updates

Source version 42 commits after 41, yet the version 41 cache update arrives later. The cache must retain version 42 if the protocol requires a monotonic view.

### Test 15 — Cache Evicted After Write

A read miss reloads the committed value; eviction must never lose source data.

## 43. Testing: Write-Behind

### Test 16 — Crash Before Durable Queue ACK

If the operation has not been durably accepted, the API must not claim it persisted.

### Test 17 — Crash After Durable ACK, Before DB Flush

Restart the worker and replay the operation.

### Test 18 — DB Commits, Worker Queue ACK Lost

The operation is redelivered; sink idempotency/version guards must prevent double effects.

### Test 19 — Queue Reordering

v43 reaches the DB before v42. The sink must not roll back to v42 for state snapshots per protocol.

### Test 20 — Delta Counters

Two `INCREMENT +1` messages are delivered duplicated and out of order; increments must neither be lost nor doubled when invariants require exact counts.

### Test 21 — Extended DB Downtime

Backlog grows; measure oldest age, queue capacity, backpressure, and API admission decisions.

### Test 22 — Poison Events

A malformed-schema message must not stall the entire system indefinitely; clear DLQ/quarantine and alerting.

### Test 23 — Cache View Lost, Queue Intact

Rebuild the cache from the durable log/source without losing accepted operations.

### Test 24 — Client Read After Accepted Write

Does the contract require read-your-pending-writes or only read-after-persist? Test per session.

### Test 25 — Coalescing

P100: v41→v42→v43; if only v43 is kept, prove that intermediate writes have no mandatory side effects or audit requirements.

## 44. Case Study A: Read-Heavy, Write-Light Product Page

**Context:** 5,000 product reads/s, a few dozen product edits/minute. MongoDB is the authoritative source, and a Redis cache is shared across Java instances.

### 44.1. Recommended Choice

**Cache-aside + DB-first invalidation** or a **read-through loader** is a straightforward starting point:

```text
GET Product -> Redis hit/miss -> MongoDB
EDIT Product -> MongoDB update/CAS -> outbox invalidation
```

### 44.2. Recommended Safeguards

- Reasonable TTL matched to catalog freshness.
- Product payload includes `sourceVersion`.
- Single-flight for hot keys.
- Invalidation via outbox/CDC.
- Rate-limited cache miss fallback.
- Checkout uses authoritative price/version.
- Search/list caches have separate refresh policies.

### 44.3. No Need for Write-Behind on Every Product Edit

Edits are infrequent; switching to write-behind just to shave a few milliseconds off the seller update path adds disproportionate durability risk.

### 44.4. Hybrid Combination

Read-through at Caffeine L1, Redis L2, and cache-aside at the API adapter can work if the team clearly understands loader/invalidation ownership. Avoid letting three tiers refresh independently with mismatched versions and no coordination rules.

## 45. Case Study B: High-Velocity Telemetry

**Context:** the application ingests 20,000 telemetry points/s. Not every point needs individual storage; dashboards require per-minute aggregates, and long-term storage keeps aggregated results.

### 45.1. Considering Write-Behind

```text
Telemetry producers
      |
      v
Durable stream/log
      |
      +--> Real-time cache view
      |
      +--> Window aggregator/flusher
                      |
                      v
               NoSQL time buckets
```

### 45.2. Contract

- Event IDs / partition ordering.
- Durable queue sized to survive outages.
- Watermarks and late-event handling.
- Windowed aggregation with idempotent retries.
- If coalescing drops raw events, publish retention/loss policy explicitly.
- Dashboard displays watermark/freshness lag.
- API distinguishes accepted from persisted.

### 45.3. When Coalescing Is Forbidden

If telemetry is mandatory per-event auditing or financially billed, log every event with idempotent processing rather than persisting only final values.

### 45.4. Write-Through May Fit Device Configuration Better

Configuration updates requiring immediate persistence before ACK can use a synchronous write path. One system can use write-behind for telemetry while using write-through/DB-first for configuration.

## 46. Case Study C: Login Sessions and Permissions Management

**Context:** Redis holds session/token metadata, and the NoSQL DB holds user profiles and revocation state.

### 46.1. Reading Profiles

Cache-aside/read-through can make sense for display names and avatars.

### 46.2. Reading Permissions

Permission reads must check the revocation epoch/authority per policy. Never let a user continue sensitive actions just because a cached profile still shows `role=ADMIN`.

### 46.3. Writing Revocations

Never write-behind a permission revocation and report "immediately locked" before the backing-store authority commits. Use authoritative CAS/transactions, then invalidate caches and block stale tokens via epochs.

### 46.4. Redis Failover

If security decisions rely on Redis, evaluate Redis persistence/failover and potential state rollback under that mode. Have an authoritative policy/fail-closed path when verification is impossible.

## 47. Common Design Mistakes

**"We have Redis, so data is always fast and accurate."** No. Caches can go stale, evict entries, or suffer outages.

**"Cache-aside means reading from the DB on every request."** No; by design, only misses hit the DB.

**"Write-through means DB save then cache delete."** No; that is typically DB-first cache invalidation, which has different semantics.

**"Read-through means the database automatically pushes updates to Redis."** No; read-through refers to the cache miss loader.

**"Write-behind means we don't have to care about durability."** Wrong; durable queues and recovery matter even more when ACKs matter.

**"Writing to Redis and returning 200 OK means MongoDB committed."** Wrong in write-behind if not yet flushed.

**"A short TTL guarantees data is never stale."** Wrong; fill races or stale source reads can still occur.

**"Deleting the cache right after DB UPDATE eliminates all races."** Wrong; a slow cache fill can repopulate an old value after DELETE.

**"Syncing after commit makes two systems atomic."** Wrong; a process crash between commit and invalidation can still happen.

**"Using Pub/Sub is enough to invalidate all L1 caches."** No; offline subscribers can miss messages.

**"Spring `@Cacheable` makes Redis call the MongoDB loader directly."** Not by default; the application method is invoked by an interceptor.

**"`@CachePut` is ACID write-through."** No; it does not atomically commit both the DB and cache.

**"Having the write-behind worker retry everything is safe."** No; idempotency, versioning, and ordering are required.

**"Because we have AOF, accepted writes are definitely safe across every failover."** No; evaluate fsync, replicas, log–cache consistency, and the fault model.

**"Reading cached inventory is enough to sell the last item."** No; atomic reservation at the authority is required.

**"A 99% cache hit rate means good p99 API latency."** No; the 1% misses can dominate the tail.

**"Pre-warming the cache before release means no need for DB capacity."** No; cold starts/failovers can cause miss spikes.

**"Negative cache 404 can be kept forever."** No; the entity might be created later.

**"Reading a Redis key with TTL is enough for authorization."** Not when permissions require immediate revocation.

**"Write-behind coalescing all changes into one final snapshot saves cost."** Not if intermediate operations carry mandatory audit trails or side effects.

## 48. Strategy Selection Checklist of Questions

Before choosing a caching pattern, answer in order:

1. **What is the read/write ratio?** Read-heavy/write-light or write-intensive?
2. **Where is the source of truth?** NoSQL DB, cache, or durable operation log?
3. **When the API returns success, where is it persisted?** RAM, replica, queue, or authoritative DB?
4. **Is staleness acceptable?** For how long, and on which endpoints?
5. **Is read-your-writes required?** Does the session need `minVersion`?
6. **What happens if the cache is lost?** Fallback DB, fail closed, or lost accepted writes?
7. **Are miss bursts dangerous?** Hot keys, single-flight, refresh-ahead?
8. **Does write order matter?** Snapshot or delta, version guards?
9. **Can writes be coalesced?** Is dropping intermediate events acceptable?
10. **Are there security, monetary, or quota constraints?** Need authority/transactions?
11. **How reliable is invalidation?** Outbox, CDC, TTL, and recovery?
12. **Are there multiple cache tiers/regions?** L1 coherence, multi-region lag?
13. **Have failover/replay been tested?** Unknown outcomes, duplicates?
14. **Are freshness and business correctness metrics in place?** Not just hit ratio.

### 48.1. Suggested Decision Tree

```text
Does data need immediate commit to NoSQL before ACK?
|
+-- Yes
|    |
|    +-- Read-heavy, moderate/low writes
|    |     -> Cache-aside or read-through
|    |        + DB-first invalidation / version guard
|    |
|    +-- Need cache updated along the write path
|          -> Write-through with explicit failure policy
|
+-- No, async persistence is allowed
     |
     +-- Are accepted writes allowed to be lost on crash?
     |     |
     |     +-- Yes, per business contract
     |     |     -> Write-behind buffer with clear loss budget
     |     |
     |     +-- No
     |           -> Durable log/queue + idempotent flusher
     |              + read-your-pending-writes policy
     |
     +-- Are deltas/audits critical?
           -> Do not coalesce blindly
```

This tree is a design heuristic, not a decision algorithm replacing benchmarks and product contract checks.

## 49. Practice Exercises

### Exercise 1 — Naming the Pattern

A Java service calls `GET Redis`, on miss calls `GET MongoDB`, then calls `SET Redis`.

**Question:** Which pattern is this?

**Hint:** Cache-aside.

### Exercise 2 — True Read-Through

A cache provider has a registered loader; `cache.get(P100)` automatically loads from MongoDB on a miss.

**Question:** Who is responsible for loading the data?

**Hint:** The cache/loader layer—this is read-through.

### Exercise 3 — Spring Annotation

`@Cacheable` annotates `ProductService.find`.

**Question:** Does the Redis server itself call MongoDB?

**Hint:** Not by default; Spring interception invokes the method on a miss.

### Exercise 4 — Write-Through

Client calls `cache.put`, and the cache writer waits for the DB commit before returning success.

**Question:** How does this differ from write-behind?

**Hint:** Write-through waits synchronously for the backing-store write.

### Exercise 5 — Write-Behind

The API ACKs after the buffer receives the mutation, before the DB has it.

**Question:** What is the biggest risk if the cache only stores in RAM?

**Hint:** A crash before flush loses accepted writes.

### Exercise 6 — DB-First Invalidation

A service writes to the DB and then deletes from Redis.

**Question:** Is that automatically write-through?

**Hint:** No; it is typically cache-aside invalidation.

### Exercise 7 — Slow Read Race

A reader fetches DB version 5 and pauses. A writer commits v6 and deletes the cache. The reader fills v5.

**Question:** Why did stale data appear after invalidation?

**Hint:** Cache fill and source write are not atomic.

### Exercise 8 — Partial Failure

DB commits version 6, Redis DELETE fails.

**Question:** Can you roll back the DB using only a Java `catch` block?

**Hint:** No; you need TTL/outbox/reconciliation or a stronger policy.

### Exercise 9 — TTL

A key expires after 60 seconds.

**Question:** Does this guarantee every read is stale by at most 60 seconds?

**Hint:** No, if the cache refills from a stale source/projection or other tiers exist.

### Exercise 10 — Jitter

One million keys expire at the exact same 5-minute mark.

**Question:** Why add jitter?

**Hint:** To spread out miss bursts and reduce stampedes.

### Exercise 11 — Negative Cache

Key K does not exist; cache stores `NOT_FOUND` for 10 seconds.

**Question:** If K is created 1 second later, what can happen?

**Hint:** False negatives persist until the entry expires or is invalidated.

### Exercise 12 — Timeout

DB times out, yet the cache layer records `NOT_FOUND`.

**Question:** What is wrong here?

**Hint:** Transient failure differs from an absent state.

### Exercise 13 — Stampede

1,000 requests miss the same hot key and hit the DB together.

**Question:** How can this be mitigated?

**Hint:** Single-flight/coalescing, jitter, refresh-ahead, bounded fallback.

### Exercise 14 — Distributed L1

Two Java instances have Caffeine L1 and Redis L2. The Redis key is deleted.

**Question:** Does the instance with stale L1 automatically know?

**Hint:** No; it needs TTL/invalidation/versioning paths.

### Exercise 15 — Write-Through Order

DB writes v42 successfully, cache update for v42 fails.

**Question:** How must the system represent the response?

**Hint:** The DB has already committed and cannot be treated as rolled back; a failure policy is needed.

### Exercise 16 — Write-Behind Queue

The queue persists v42, yet the cache update fails.

**Question:** Is the command lost if the durable queue truly holds it?

**Hint:** Not necessarily; replay/rebuild the cache view and report accurate status.

### Exercise 17 — Out-of-Order Flusher

DB receives v43 then v42.

**Question:** What is required for snapshot writes?

**Hint:** Atomic version-guarded upsert.

### Exercise 18 — Deltas

Two `INCREMENT +1` operations occur, yet coalescing keeps only a snapshot missing one operation.

**Question:** Why is this wrong?

**Hint:** Deltas/audits require identity/ordering; do not drop intermediate operations arbitrarily.

### Exercise 19 — Flusher Crash

DB commits, yet the worker crashes before queue ACK.

**Question:** What makes retries safe?

**Hint:** Idempotency/operation IDs at the sink.

### Exercise 20 — Write-Behind Backlog

Ingress is 10k/s, flusher is 6k/s for 5 minutes.

**Question:** Roughly how much does the backlog grow?

**Hint:** (10k−6k) × 300 = 1.2 million operations, before counting batching/coalescing.

### Exercise 21 — Stale-If-Error

Catalog DB is down, cache holds an old price.

**Question:** Can stale data be served?

**Hint:** Depends on SLO; label it and never use stale prices for checkout decisions.

### Exercise 22 — Inventory

One unit remains. Cache reports 1 to two clients.

**Question:** Who is authorized to confirm the reservation?

**Hint:** The inventory source via an atomic conditional mutation.

### Exercise 23 — Revocation

An admin's privileges were revoked, yet the cache still holds `isAdmin=true`.

**Question:** Is it safe to use the cached role for sensitive operations?

**Hint:** No; an authoritative revocation/epoch policy is required.

### Exercise 24 — Multi-Tenant Cache Keys

Two tenants share `productId` P100, and both use key `product:P100`.

**Question:** What is the risk?

**Hint:** Data mix-up and cross-tenant authorization violations.

### Exercise 25 — Read-After-Write

Client just updated to v8, cache returns v7.

**Question:** How can a `minVersion` token be used?

**Hint:** Bypass cached v7 and read from a sufficiently fresh source or wait for the minimum version.

### Exercise 26 — Cache Warming

Cache restarts, hit ratio drops from 95% to 0%.

**Question:** What is the danger?

**Hint:** Sudden read load hitting the source DB; requires warming/rate-limiting/fallbacks.

### Exercise 27 — Hit Ratio

10,000 requests, 8,500 cache hits.

**Question:** What are the hit ratio and simple DB miss read count?

**Hint:** 85%, roughly 1,500 misses if each miss calls the DB.

### Exercise 28 — p99

Hit latency 2ms, miss 100ms, hit rate 90%.

**Question:** Can we conclude p99≈11.8ms from the weighted mean?

**Hint:** No; the 10% misses dominate the tail.

### Exercise 29 — Derived Query Cache

Product P100 is updated, yet cached list `category:books:page1` is not invalidated.

**Question:** What is the bug?

**Hint:** Incomplete dependency invalidation; needs TTL/generation/projection policy.

### Exercise 30 — Final Design

A platform includes catalog, inventory, user profile, telemetry, payment, and search.

**Requirement:** Choose among cache-aside/read-through/write-through/write-behind for each path and identify where authority is needed.

**Hint:** Catalog/profile reads fit cache-aside/read-through; inventory/payment decide at source; telemetry aggregation can use write-behind with a durable log; search is a projection via CDC/outbox; if using write-through, explicitly specify partial-failure handling.

## 50. Pre-Production Checklist

- [ ] Identified the source of truth and write authority for every data type.
- [ ] Distinguished cache-aside, read-through, write-through, and write-behind on both reads and writes.
- [ ] Clarified whether cache misses are handled by the application or a provider loader.
- [ ] Defined when writes are ACKed and where data is persisted at that moment.
- [ ] Avoided calling DB-first invalidation "provider-managed write-through."
- [ ] Configured per-data-type TTL and eviction policies.
- [ ] Planned for cache stampedes and cold starts.
- [ ] Implemented negative caching where needed, separating NOT_FOUND from errors.
- [ ] Applied single-flight/refresh-ahead/stale-if-error within appropriate boundaries.
- [ ] Analyzed races between read-fill and DB update/invalidation.
- [ ] Implemented version guards/CAS or transparent staleness policies.
- [ ] Avoided trusting wall-clock timestamps as global versions without guarantees.
- [ ] Added invalidation events/outbox/CDC if needed to reduce missed invalidations.
- [ ] Enforced safe cache key namespaces, schema versions, and tenant scopes.
- [ ] Designed L1/L2 coherence and multi-region propagation.
- [ ] Verified serialization schema versioning and numeric precision.
- [ ] Prohibited stale cache reads from confirming inventory/payment/ACLs.
- [ ] Provided read-your-writes/`minVersion` paths where required by the product.
- [ ] For write-through, defined policies for DB commit / cache update failures.
- [ ] For write-behind, defined the loss budget and durability of accepted writes.
- [ ] Provided a durable queue, idempotency, ordering, and flusher replay where needed.
- [ ] Explicitly chose snapshot coalescing vs. delta retention.
- [ ] Added queue backpressure, DLQ/quarantine, and retry budgets.
- [ ] Ensured APIs distinguish ACCEPTED from PERSISTED/COMMITTED.
- [ ] Monitored hit/miss, p99, stale reads, and invalidation lag.
- [ ] Monitored write-behind oldest pending age, backlog, and flush errors.
- [ ] Tested cache outages, DB outages, lost ACKs, duplicates, and out-of-order delivery.
- [ ] Tested eviction, restarts, and hot-key expiration storms.
- [ ] Documented a runbook to rebuild the cache from the source or durable log.
- [ ] Avoided calling cache replication/persistence a DB transaction unless supported by contract.

## 51. Summary

The four caching strategies differ mainly in **where read/write coordination lives and when results are acknowledged**:

- **Cache-aside:** the application reads the cache, reads the NoSQL DB on miss, and populates the cache; writes typically commit to the DB first and then invalidate the cache. Simple and flexible, yet requires handling stale fills, invalidation, and stampedes.
- **Read-through:** the cache/provider/loader is responsible for loading from the source on miss. Centralizes read logic, yet **does not dictate the write path** or guarantee every cached value is up to date.
- **Write-through:** the cache writer synchronizes operations to the backing store on the write path. Keeps the cache closer to the source and clarifies backing-store ACK timing, yet the two systems **do not commit atomically by themselves**; partial failures still need design.
- **Write-behind:** accepted writes enter a buffer/cache/queue while the backing store is updated asynchronously. Can raise write throughput and enable batching, yet requires clarity on accepted vs. persisted, durability, ordering, retries, idempotency, coalescing, and backpressure.

**TTLs, replication, or high cache hit rates do not replace a consistency contract.** For business data requiring uniqueness, balances, inventory, payments, and access permissions, enforce decisions at the **authoritative source** using appropriate conditions or transactions. A cache can accelerate observation, but it must never claim authority to confirm a business operation that the source has not committed.

A memorable design principle: **"A cache can be lost and rebuilt; data that the system has promised to store durably or already confirmed for business must never vanish simply because a cache, worker, or network fails."** Choose your strategy based on read/write ratio, required freshness, loss budget, transaction boundaries, and verified recoverability—not just happy-path latency.
