# Read-Through, Write-Through, and Write-Behind with Redis

## 1. The Design Question: How Should Reads and Writes Flow Through Cache?

In systems using Redis, the question is not just **whether to cache data**. You must decide **who loads data on a cache miss, who writes to the origin database, when a write is considered successful, and how temporary divergence between cache and origin is handled**.

Three common patterns are:

- **Read-through:** the application reads through a cache layer; on a miss, that layer fetches from the origin, returns the result, and populates the cache.
- **Write-through:** writes go through the cache/write-coordinator layer, and are acknowledged per policy only once the data reaches the origin store and related cache state is updated or invalidated.
- **Write-behind (write-back):** writes are accepted and reflected immediately in the cache or write buffer; flushing to the origin store happens asynchronously later.

Redis supports fast storage with String, Hash, Set, Sorted Set, and Streams, plus TTL, transactions, and RDB/AOF persistence. However, **plain Redis does not know how to query or update an external business database** on cache misses or writes. Implementing read-through, write-through, or write-behind requires an application layer, library, cache service, or worker executing that protocol.

In this lesson, assume a Java e-commerce application where Redis is the fast access tier and a relational database (referred to as the **origin DB**) stores products and orders. If Redis itself is chosen as the primary data source, durability and write-path requirements change; clarify Redis's role before implementation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish read-through from cache-aside, write-through from direct DB writes, and write-behind from write queues.
2. Design read/write flows, TTLs, key naming, and consistency strategies for each pattern.
3. Identify failure windows: DB commit succeeds while cache fails, out-of-order writes, queue loss before flush, and cache eviction.
4. Apply Redis Strings/Hashes/Streams, Java clients, replication, and persistence according to their actual roles.
5. Set criteria for pattern selection, operational observability, and reproducible failure testing.

## 2. Foundations: Source of Truth and Cache States

Suppose the DB holds a product row:

| Field | Example Value |
|---|---|
| product_id | 42 |
| price | 120000 |
| available | true |
| version | 17 |

The application can store this snapshot in Redis as a String containing JSON or a Hash of fields. Example key: **catalog:product:42:v1**. Here **v1** in the key name is the *cache schema* version, whereas **version=17** is the *business data* version. Do not conflate the two.

Core concepts:

| Term | Meaning |
|---|---|
| **Cache hit** | Valid key present in Redis; app reads without querying the origin DB |
| **Cache miss** | Key absent, expired, or invalid; data must be loaded from the origin |
| **TTL** | Duration an entry is allowed to live in cache; expiry typically causes a miss |
| **Invalidation** | Deleting or marking a stale entry so subsequent reads reload it |
| **Dirty entry** | Data accepted into cache but not yet flushed to the origin DB, common in write-behind |
| **Staleness** | Cache returns a value older than the committed state at the authoritative source |
| **Write acknowledgement** | Moment the system tells the client a write succeeded |
| **RPO** | Maximum acceptable data loss when an incident occurs |
| **Read-after-write** | After a successful write, subsequent client reads observe that update within the committed scope |

These terms define the correctness contract. You cannot evaluate a design solely on cache hit rate or average latency without defining **when data is considered durably saved**.

## 3. Comparison of the Three Patterns

| Criterion | Read-through | Write-through | Write-behind |
|---|---|---|---|
| Primary flow | Reads; on miss, queries DB and populates cache | Synchronously writes origin DB, then updates or invalidates cache | Accepts writes fast; flushes origin DB asynchronously |
| Read response time | Fast on hit; miss pays DB query cost | Depends on paired read strategy | Can be very fast when reading recent cached state |
| Write response time | Not directly specified | Usually includes DB latency plus cache handling | Can be lower than DB write latency |
| DB state upon write ACK | Determined by separate write path | By contract, DB committed; cache handled per policy | DB may not have received or committed the record yet |
| Main risks | Stampede, stale repopulation race, poorly tuned TTL | Partial failure between DB and Redis, out-of-order cache writes | Unflushed write loss, backlog growth, duplicate replay, reordering |
| Best fit | Read-heavy data with an origin DB and recreatable entries | Data requiring origin DB persistence before acknowledgement | High write volume tolerating async DB sync and added complexity |
| Extra mechanisms needed | Loader, single-flight, negative caching | Idempotency, versioning, retry/repair, invalidation | Durable queue, idempotent consumer, backpressure, lag monitoring |

**Read-through primarily describes the read path; write-through and write-behind describe the write path.** A system can pair read-through with write-through, or read-through with write-behind if dirty state is handled properly.

Do not confuse **write-around** with these patterns: write-around writes to the DB bypassing the cache, populating the cache only on subsequent reads; this complements workloads where much written data is rarely read again.

## 4. Read-Through: The Cache Layer Handles Misses

### 4.1. Flow

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant C as Cache / Loader Layer
    participant R as Redis
    participant D as Origin DB
    A->>C: getProduct(42)
    C->>R: GET catalog:product:42:v1
    alt Cache hit
        R-->>C: Valid data
        C-->>A: Product
    else Cache miss
        R-->>C: nil
        C->>D: SELECT product WHERE id = 42
        D-->>C: Product version 17
        C->>R: SET key value EX ttl
        C-->>A: Product
    end
~~~

The application calls a unified read API. The cache loader handles both checking Redis and fetching from the DB on a miss. In **cache-aside**, business/service code directly performs GET, DB query, and SET. Both designs may run similar Redis commands, differing in **where miss logic lives and API transparency**.

Java pseudocode example:

~~~java
// Pseudocode: cacheStore and productRepository are app-implemented adapters.
Product readThrough(long productId) {
    String key = "catalog:product:" + productId + ":v1";

    CacheEntry cached = cacheStore.get(key);
    if (cached.isValue()) {
        return cached.product();
    }
    if (cached.isNotFoundMarker()) {
        return null;
    }

    // Use single-flight / concurrency limit if key is hot.
    Product fromDb = productRepository.findById(productId);
    if (fromDb == null) {
        cacheStore.putNotFound(key, Duration.ofSeconds(15));
        return null;
    }

    Duration ttl = chooseTtlWithJitter(Duration.ofMinutes(5));
    cacheStore.putProduct(key, fromDb, ttl);
    return fromDb;
}
~~~

This is an **implementation sketch**, not race-free consistency code: concurrent updates can happen between the DB query and `SET`. Add race-handling rules matching your application's requirements.

### 4.2. Benefits and Costs

Benefits:

- Data is cached only on read demand; rarely used keys are not preloaded unnecessarily.
- Callers use one consistent read contract, avoiding duplicated GET/miss/SET boilerplate across services.
- For hot keys, hit rate climbs and DB read load drops after cache warm-up.
- TTL, negative caching, and observability policies can be centralized.

Costs:

- Cache misses still pay DB query latency plus cache fill overhead.
- Slow or failing Redis can stall reads unless timeouts and fallbacks are enforced.
- Mass expirations can trigger a **cache stampede**, sending concurrent queries to the DB for one key.
- Longer TTLs save DB load but raise stale-read risk without proactive invalidation.

### 4.3. Preventing Stampedes and Cache Penetration

Suppose 10,000 requests hit product 42 right when its TTL expires. If all hit the DB, the cache no longer protects the origin.

Mitigations:

1. **Single-flight:** coalesce concurrent requests for the same key inside each Java process. Only one loads from DB while others await its result.
2. **Distributed load lock:** use a TTL-bound lock with ownership checks so multiple instances do not rebuild a hot key simultaneously. Requires timeouts, fallback paths, and stale-write prevention after lease expiry; never assume `SET NX PX` alone prevents all races.
3. **TTL jitter:** add bounded randomness to TTLs so keys do not expire at the exact same instant.
4. **Stale-while-revalidate:** serve slightly stale data within an allowed grace window while refreshing asynchronously; use only when business rules allow staleness.
5. **Negative caching:** briefly cache "not found" outcomes to stop repeated lookups of invalid IDs. Distinguish the marker from valid nulls, and keep TTL short if new records may appear.

Example policy: product entries use randomized ~5-minute TTLs; "not found" markers use 10–30s TTLs; sensitive pricing or inventory must trigger invalidation on update rather than relying solely on TTL. These values are illustrative and must be tuned to mutation rates and staleness tolerances.

### 4.4. Stale Data Race Despite Invalidation

Consider this sequence:

1. Request A misses the cache and reads **version 17** from the DB.
2. Request B updates the DB to **version 18** and deletes the Redis key.
3. Request A runs `SET` with **version 17** after the deletion.
4. Cache now holds version 17 until the next update or TTL expiry.

Thus, "DEL on every write" **does not automatically prevent all races**. Depending on required guarantees, you can:

- Accept a bounded stale window with short TTLs for non-critical data.
- Store version in the entry and prevent stale DB fills from overwriting newer versions using atomic Redis compare-and-set.
- Coordinate via locking or ordered versioning; note that TTL-bound locks still need fencing against delayed stale writers.
- Enforce consistent invalidation/versioning across all writers, including ops tools, batch jobs, and external services.

### 4.5. Redis Commands and Data Types

Using a String for JSON/MessagePack or raw bytes keeps full-entry reads simple:

~~~redis
GET catalog:product:42:v1
SET catalog:product:42:v1 "{\"id\":42,\"price\":120000,\"version\":17}" EX 300
PTTL catalog:product:42:v1
~~~

These are logical protocol examples; quote strings appropriately for your shell when using `redis-cli`. If using a Hash, store fields with `HSET` and set `EXPIRE` on the key, as traditional Redis versions do not support per-field TTLs. If relying on newer field-level TTL features, verify support in both the target Redis version and Java client.

Hash example:

~~~redis
HSET catalog:product:42:v1 price 120000 available 1 version 17
EXPIRE catalog:product:42:v1 300
HGETALL catalog:product:42:v1
~~~

Running `HSET` and `EXPIRE` separately leaves a window without a TTL if the process crashes between them. To execute both together, wrap them in `MULTI/EXEC` or Lua/Redis Functions on the same shard; still handle ambiguous outcomes when clients time out.

## 5. Write-Through: Write Acknowledgement Tied to Origin DB

### 5.1. Basic Flow

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant W as Write Coordinator
    participant D as Origin DB
    participant R as Redis
    A->>W: updateProduct(42, price=125000)
    W->>D: BEGIN; UPDATE; COMMIT
    D-->>W: Success, version 18
    W->>R: DEL or SET cache with version 18
    R-->>W: Cache update result
    W-->>A: Result per consistency policy
~~~

Conceptually, write-through keeps the origin DB updated inline during writes, avoiding background flush jobs like write-behind. If the DB commits and the cache updates cleanly, readers see fresh data via cache immediately.

However, **Redis and the origin DB do not share a transaction by default**. Sequential Java calls provide no cross-system atomicity. Define an explicit policy for partial failures.

### 5.2. Update Cache or Invalidate Cache?

Two common options after DB commit:

**A. Update cache (write new value).**

- Fits when the app already has the full cache representation after updating the DB.
- Preserves hit rate by avoiding a follow-up DB read.
- Requires protection against out-of-order writes under concurrent updates to the same key.
- Must account for aggregated caches: updating one product may affect lists, leaderboards, or sets.

**B. Invalidate cache (delete or mark invalid).**

- Safer for complex projections or when the full cached value cannot be cheaply constructed on write.
- Causes the next reader to miss and reload from DB, adding one read.
- Still exposed to the "read stale then fill" race from read-through without versioning/fencing.

Simply doing **DB commit then DEL cache** is often termed **cache-aside with write invalidation** rather than strict value-updating write-through. Because library terminology varies, specify the **execution contract** via operation order and failure handling rather than relying on pattern labels.

### 5.3. Partial Failure: DB Committed, Redis Failed

Suppose the DB `UPDATE` succeeds, but Redis times out:

| Response Strategy | Consequence | Prerequisites |
|---|---|---|
| Return error to client | Client may retry a write that already committed; duplicate-write risk | Idempotency key or status lookup before retry |
| Return success and log cache repair needed | Reflects committed DB truth, though cache may stay stale briefly | Finite TTL, invalidation retry, alerts, and repair path |
| Write invalidation event to transactional outbox in same DB transaction | Event can be replayed if Redis is down | Eventual consistency accepted; worker, idempotency, and outbox lag monitoring |

A **transactional outbox** stores a change record inside the *same DB transaction* as the business write. A worker reads the outbox and updates/deletes cache with safe retries. This closes the lost-notification gap after DB commit, though Redis updates become **asynchronous**; do not promise instant cache freshness immediately after response.

In all cases, explicitly decide whether **DB commit defines business success or both DB and cache must succeed**. Even in the latter case, you must handle the scenario where the DB committed yet the client received an error. Ordinary Java calls cannot make DB + Redis atomic.

### 5.4. Out-of-Order Writes Under Concurrency

Requests A and B both update the same product:

1. A commits DB **version 18**.
2. B commits DB **version 19**.
3. B SETs cache version 19.
4. A SETs cache version 18.

The cache reverts to stale data even though both requests succeeded. This is why **versioning or per-key serialization** is required. Conditional cache write logic:

~~~text
putIfNewer(key, incoming):
    current = Redis.GET(key)
    if current does not exist or incoming.version >= current.version:
        Redis.SET(key, incoming)
    else:
        skip because a newer version already exists
~~~

This illustrates the goal; **separate `GET` then `SET` commands still race**. Execute compare-and-set atomically in Redis via Lua/Redis Functions or `WATCH` transactions with retries. In Redis Cluster, keys in the same transaction/script must share the same hash slot.

Business versions should originate at the authoritative source, e.g., DB incrementing version inside the transaction or optimistic locking:

~~~sql
UPDATE products
SET price = :new_price, version = version + 1
WHERE id = :id AND version = :expected_version;
~~~

Check the affected row count. If 0, a concurrent update conflicted; do not push stale state into the cache.

### 5.5. Java Pseudocode with DB as Source of Truth

~~~java
// Pseudocode: repo.saveAndReturnCommittedVersion runs the DB transaction.
// cache.invalidateOrUpdateWithVersion must handle races and timeouts.
Product writeThrough(UpdateProduct command) {
    Product committed = repo.saveAndReturnCommittedVersion(command);

    try {
        cache.invalidateOrUpdateWithVersion(committed);
    } catch (CacheUnavailableException error) {
        repairQueue.recordInvalidation(committed.id(), committed.version());
        metrics.increment("cache_invalidation_pending");
        // Policy in this example: DB commit defines business success.
        // Cache is repaired asynchronously; strong read-after-write is not guaranteed.
    }

    return committed;
}
~~~

If using a repair queue, calling **recordInvalidation** after DB commit can also fail or lose events; to guarantee no lost signals, store the event in an outbox within the same DB transaction instead of enqueueing post-commit. Expand this pseudocode with full error handling and retry logic in production.

### 5.6. When to Prefer Write-Through

Usually appropriate when:

- Origin DB must persist the write before returning success to the caller.
- Write rate fits DB capacity and callers tolerate DB write latency.
- You want simpler durability semantics without write-behind's data-loss exposure.
- Read and write paths are centrally governed with consistent versioning, invalidation, and fallbacks.

Do not expect write-through alone to provide **absolute strong consistency** across multiple services, multiple writers, or derived aggregate caches. Actual guarantees depend on your update protocol and application policy.

## 6. Write-Behind: Fast Writes, Asynchronous DB Flush

### 6.1. General Flow

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant C as Cache and Write Buffer
    participant Q as Durable Log / Queue
    participant W as Flush Worker
    participant D as Origin DB
    A->>C: updateProduct(42, price=125000)
    C->>Q: Append event with id and version
    Q-->>C: Accepted per durability policy
    C->>C: Update display cache value
    C-->>A: ACK once durability condition is met
    W->>Q: Fetch events to flush
    W->>D: Idempotent DB write
    D-->>W: COMMIT
    W->>Q: ACK flushed
~~~

Write-behind cuts application write latency by not making requests wait for the origin DB commit. Updates can also be batched or serialized toward the DB to boost throughput.

In exchange, when the application ACKs the client, the origin DB may still hold old values. During that lag, the system must track what is **dirty**, where the latest data lives, and how to recover if Redis, workers, or the network fail.

The cardinal rule: **an ACK is trustworthy only when data is stored somewhere durable enough to satisfy your committed RPO**. An `HSET` in volatile Redis RAM is not a zero-data-loss guarantee.

### 6.2. Cache State and Write Queue Must Be Recorded Together

One Redis pattern stores latest state in a Hash and appends a change event to a Redis Stream for workers. Writing:

~~~text
HSET product:42 price 125000
XADD product:changes * productId 42 price 125000
~~~

is unsafe: crashing between the two commands leaves the new price in cache without a DB flush job in the Stream. To apply both atomically in Redis, use `MULTI/EXEC` or a script when both keys reside on the same shard.

Illustrative example for **write partition p03** in Redis Cluster:

~~~redis
MULTI
HSET product:{p03}:42 price 125000 version 18 dirty 1
XADD product:{p03}:changes * eventId evt-9001 productId 42 version 18 price 125000
EXEC
~~~

Both keys share hash tag **{p03}**, mapping to the same hash slot; Redis runs `MULTI/EXEC` commands sequentially without interleaving other clients. However, **Redis does not roll back earlier succeeded commands if a later command inside EXEC fails at runtime** (e.g., wrong key type): validate preconditions and check every item in the `EXEC` reply. Even without Redis Cluster, adopt consistent partitioning for scalability. Treat these key names as illustrative; size partitions and workers to real traffic.

**Limits of Redis transactions:** `MULTI/EXEC` makes a group of Redis commands atomic on the server, not atomic with the DB. Nor does it guarantee disk `fsync` or survival across all failovers. Evaluate AOF/RDB settings, replication, RPO targets, and acknowledgement policies.

### 6.3. Redis Streams as a Write Queue

Create a consumer group (only if not yet created) so workers share processing:

~~~redis
XGROUP CREATE product:{p03}:changes persist-workers 0 MKSTREAM
XREADGROUP GROUP persist-workers worker-1 COUNT 100 BLOCK 5000 STREAMS product:{p03}:changes >
~~~

Standard worker flow:

1. Read entry from Stream, extracting **eventId, aggregateId, version, payload**.
2. Validate format, schema version, and duplicate handling.
3. Run DB transaction: persist business data and record **eventId** as processed; commit.
4. **Only after DB commit**, call `XACK` for the entry.
5. If a worker dies before `XACK`, the entry stays pending; another worker can inspect and claim it (e.g., via `XAUTOCLAIM`) and process it idempotently.

ACK after commit:

~~~redis
XACK product:{p03}:changes persist-workers 1730000000000-0
~~~

The entry ID above is illustrative; pass the exact ID returned by `XREADGROUP`. In practice, add backoff retries, distinguish transient vs. permanent errors, and route unprocessable payloads to a dead-letter or quarantine queue. Never let one poison pill retry endlessly and block an entire partition.

**At-least-once** is the realistic delivery assumption because workers can re-receive unacknowledged events. Therefore DB writes must be idempotent; never promise end-to-end exactly-once merely because Redis Streams has consumer groups.

### 6.4. Idempotency, Versioning, and Ordering

Suppose a user updates a product price twice in quick succession:

- Event E1: product 42, version 18, price 125000.
- Event E2: product 42, version 19, price 130000.

If a worker processes E2 before E1 and runs an unconditional `UPDATE`, the DB ends up at version 18, regressing from the latest state. You need one of:

- Strict per-aggregate ordering (all events for product 42 processed sequentially).
- **Conditional versioned writes:** apply the update only if the incoming version exceeds the stored version.
- Or storing full event logs and applying deterministic state transitions if events are state-dependent deltas (e.g., balance adjustments, counter increments).

Illustrative SQL for **full state snapshot** events on a DB supporting conditional upsert:

~~~sql
INSERT INTO products (id, price, version)
VALUES (:id, :price, :version)
ON CONFLICT (id) DO UPDATE
SET price = EXCLUDED.price, version = EXCLUDED.version
WHERE products.version < EXCLUDED.version;
~~~

This syntax targets PostgreSQL; adapt for other DBs. When events are **deltas** like stock `+1`, you cannot simply drop older versions and keep the final snapshot if order affects business semantics; use proper idempotency and serialization.

Recording processed **eventId** values inside the same DB transaction is a standard deduplication pattern. If side effects also call external services, DB-level idempotency is insufficient; use receiver-supported idempotency keys or handle ambiguous timeouts explicitly.

### 6.5. Redis Durability Is Not an Absolute Guarantee

When using Streams as a durable write queue:

- With periodic RDB snapshots alone, events after the last snapshot are lost if the instance crashes before the next one.
- With AOF, the loss window depends on `fsync` policy; `everysec` can lose up to the most recent operations on crash.
- With async replication, a primary can ACK before replicas receive or flush the event; failover can drop recently ACKed writes.
- `WAIT` increases the odds replicas received the write; **WAIT does not guarantee replicas fsynced to disk or provide cluster-wide strong consistency**. Verify exact bounds and support for any other durability options in your Redis version.
- Redis Cluster spreads shards across fault domains; consumer groups, key placement, slots, and failover behavior must be tested.

For financial records, orders, or non-recreatable tasks, **do not rely solely on in-memory cache plus periodic snapshots to promise RPO = 0**. Use dedicated durable logs, DB transactions, transactional outbox, or proven durable architectures. Streams fits certain write-behind workloads where bounded loss is acceptable and recovery drills are practiced.

### 6.6. Eviction and TTL on Unflushed Data

If a dirty key expires or is evicted before a worker flushes it to the DB, the app may stop seeing the new value even if the event remains in the Stream. If the Stream event also lacks full data or was trimmed, data can be permanently lost.

Design rules:

1. **The queue must hold the full payload or durable reference** needed to rebuild the DB write, not just a pointer to an evictable Redis key.
2. Never allow unflushed payloads to vanish because a cache TTL expired.
3. Configure `maxmemory` and eviction policy deliberately; isolate durable queues from evictable cache data if reliability requirements differ.
4. Trim Stream entries only after confirming all required consumers finished and retention rules permit. **`XACK` does not automatically delete Stream entries.**
5. On a cache miss while the DB is still behind, the read path must account for pending writes; loading old DB state and overwriting newer cached data breaks read-after-write.

A standalone dirty flag helps only if that state itself is reliable and recoverable after failure. Never treat a volatile `dirty=1` flag in RAM as a substitute for a durable log.

### 6.7. Backpressure: Inbound Writes Exceeding Flush Rate

Let:

- **λ**: new updates arriving per second.
- **μ**: updates successfully flushed to DB per second.
- **B**: backlog of updates waiting to flush.

If λ continuously exceeds μ, backlog grows. For instance, if λ = 3,000 events/s and μ = 2,000 events/s, after 10 minutes the backlog grows by ~600,000 events, excluding retries. This assumes steady rates without batch coalescing or valid event drops.

Controls:

- Set thresholds on backlog size, pending count, and oldest unflushed event age.
- Rate-limit inbound writes or reject cleanly when committed RPO can no longer be met.
- Scale workers or partitions only while the DB can absorb writes and per-key ordering stays intact.
- Coalesce updates where semantics allow (e.g., keeping only the latest temporary stat snapshot); never coalesce payment or inventory-delta events with side effects.
- Alert before queues fill up or memory pressure triggers eviction.

**Losing the ability to flush while continuing to ACK indefinitely** is a severe write-behind failure mode.

## 7. Combining Patterns with Specific Redis Data Types

| Data | Redis Storage | Typical Pattern Fit | Notes |
|---|---|---|---|
| Product detail page | JSON String or Hash with TTL | Read-through + invalidate on change | Guard versioning and stampedes on hot products |
| DB-backed shopping cart | Per-user Hash | Write-through if DB commit required before ACK; read-through on reload | Avoid dual-version writes and wrong TTLs |
| Product tag categories | Set | Read-through, rebuild/invalidate on category change | One change can impact multiple key sets |
| Non-critical leaderboard | Sorted Set | Write-behind viable if bounded data loss is acceptable | Continuous score updates must distinguish deltas vs. snapshots |
| Aggregatable event counters | String `INCR` or Hash counters | Write-behind with sufficiently durable log if DB aggregates needed | Retrying `INCR` risks double counting without `eventId` |
| Financially significant events | Stream or durable event log | Use durable writes meeting RPO; consider direct DB write + outbox | Never ACK based solely on volatile cache |
| Sessions or TTL tokens | Expiring String | Usually stored directly in Redis as session store; analyze separately | Avoid accidental TTL extensions or session leaks |

These three patterns do not dictate Redis data structures on their own. Pick types by access operations: String for blobs/counters, Hash for fields, Set for membership, Sorted Set for score-ordered data, and Streams for consumer-driven event logs. The pattern dictates **data flow between cache, application, and origin DB**.

## 8. Consistency: Explicit Time Windows Matter

### 8.1. State Guarantees in Testable Terms

Instead of vague claims like "cache stays synced with the database," write testable statements:

- **Read-through, 300s TTL:** without invalidation, staleness is bounded by TTL and reload rules; direct DB writes may not appear immediately.
- **Write-through, origin DB as source of truth:** a successful response means the DB committed; cache may be briefly stale if the cache branch failed and that policy is documented.
- **Write-behind, ACK after durable log:** a successful response means the event entered the log with defined durability; DB updates follow within the flush SLA.
- **Read-after-write:** if immediate reads must reflect recent writes, specify whether reads pull from dirty cache or query the DB, and how stale DB data is prevented from overwriting cache.

Strong consistency claims are meaningful only within a stated scope: single key vs. multi-key, single client vs. all clients, single region vs. multi-region, and normal operation vs. failover.

### 8.2. Multi-Writer Systems

Having some services write directly to the DB, others use write-through, and others use write-behind breaks the assumption that "all changes flow through the cache coordinator."

Choose one of:

- One authoritative write path enforced system-wide; or
- CDC/outbox so all DB changes emit invalidation signals; or
- Versioned keys and an explicit contract allowing staleness within a bounded window.

With CDC/outbox, events can arrive late or duplicate. Versioned cache updates or idempotent invalidations remain necessary. Multi-table derived caches typically require dependency-map invalidation rather than deleting just the single mutated row's key.

### 8.3. Can the Application Still Serve When Redis Fails?

Depends on Redis's role:

| Failure Case | Viable Option | Trade-off |
|---|---|---|
| Read-through cache down | Bypass Redis and read DB with concurrency limits | Higher origin load; needs circuit breakers and load shedding |
| Write-through cache update fails after DB commit | Keep DB result, enqueue durable cache repair | Cache may stay stale until repaired |
| Write-behind queue fails before ACK | Reject write, or fall back to direct DB write if supported | Higher latency, requires duplicate protection on retry |
| Write-behind worker dies after DB commit, before XACK | Re-deliver and handle idempotently | Duplicate work occurs, final DB state stays valid |
| Redis primary failover without durable replica | ACKed events may be lost depending on config | Must factor into actual RPO and run reconciliation |

In write-behind, "falling back to DB reads" can **return stale data** because the DB has not been flushed yet. Simple read-through fallback rules cannot be blindly applied to dirty keys.

## 9. Key Design, TTL, and Routing for Java Clients

### 9.1. Keys and Schemas

Key naming examples:

~~~text
catalog:product:42:v1       -> String or Hash cache for product 42
catalog:not-found:999:v1    -> short-lived negative cache marker
cart:account:123:v2         -> per-account cart Hash
ranking:daily:2026-11-29    -> Sorted Set
product:{p03}:42            -> write-behind partitioned state
product:{p03}:changes       -> co-located partition event Stream
~~~

In Redis Cluster, hash tags are needed only when multi-key operations must hit the same slot. Never put an entire service's keys under one hash tag, as that funnels all load onto a single slot and primary.

Include metadata inside values/fields when useful for comparison: **schemaVersion, dataVersion, generatedAt**. Do not rely solely on wall-clock timestamps to detect update order; DB transaction versions or per-aggregate sequence numbers are far more reliable than unsynchronized clocks.

### 9.2. Semantically Accurate TTLs

- Product cache TTL depends on mutation rate and staleness tolerance; include jitter.
- Negative cache TTL should stay short so newly created records appear promptly.
- Session TTL must follow security policy rather than resetting unintentionally on arbitrary writes.
- Unflushed write-behind events must be shielded from eviction/expiration that would break recovery.
- Redis `EXPIRE` applies at the key level, and value-update commands vary in whether they preserve or clear TTL; verify behavior when switching between Hash and String or using `SET`.

Writing a String with TTL:

~~~redis
SET catalog:product:42:v1 "{\"id\":42,\"version\":18,\"price\":125000}" EX 300
~~~

To preserve an existing String key's remaining TTL on update, Redis provides **KEEPTTL** on supported versions; this behaves very differently from resetting a fresh TTL. Choose deliberately so reads or updates do not extend TTLs infinitely by accident.

### 9.3. Java Client Considerations

With Lettuce, Jedis, or Spring Data Redis, verify:

- Connection pooling or shared connection model, plus command and connection timeouts.
- Automatic retries on commands with side effects (`INCR`, `LPUSH`, `XADD`, DB writes) that might re-run after client timeouts despite server execution.
- Serialization/deserialization: JSON schema changes can cause cache hits that fail parsing; use invalidation or schema versioning.
- Cluster topology refresh, `MOVED`/`ASK` handling during resharding, and Sentinel failover behavior.
- Fallback concurrency limits during Redis outages so thousands of requests do not stampede the DB.
- Separate telemetry for hit, miss, DB load, cache updates, and queue flush rather than only endpoint totals.

**Never treat client-library retries as a substitute for idempotency.** Write-behind in particular must attach a traceable `eventId` to every business operation.

## 10. Operations and Observability

### 10.1. Per-Path Metrics

| Group | Metrics | Interpretation |
|---|---|---|
| Read-through | Hit/miss rate by prefix, hit and miss p95/p99 | High misses point to TTL, key design, or access shifts |
| Read-through | Miss-driven DB queries, concurrent requests per key | Evaluates stampedes and DB impact |
| Write-through | DB commit duration, cache invalidation/update error count | Locates latency bottlenecks and stale windows |
| Write-through | Pending repair/outbox count, oldest item age | Shows how far behind cache repairs lag |
| Write-behind | Accepted rate, flush rate, queue depth, unflushed event age | Detects growing backlogs and SLA breach risk |
| Write-behind | Pending entries, retries, dead-letter count, commit latency, duplicate events | Consumer health and correctness status |
| Redis | `used_memory`, `evicted_keys`, `expired_keys`, latency, CPU, `blocked_clients` | Alerts on overload, TTL churn, and eviction |
| Durability | RDB/AOF status, replication link and lag, failover events | Measures potential data loss window on failure |
| Business | Wrong-price rate, order mismatches, read-after-write failures | Proves the cache satisfies actual business goals |

**A high hit rate does not prove correctness.** A cache serving stale prices at 99% hit rate still delivers broken user experiences. Measure both speed and consistency checks for critical data.

### 10.2. Illustrative Operational Thresholds

These thresholds are starting examples for alert design, not universal rules:

- Read-through: alert if a single hot key triggers > 100 DB queries/sec from repeated misses.
- Write-through: alert when critical-key invalidations remain pending > 60 seconds.
- Write-behind: pause ACKs or shed load if unflushed event age exceeds a 30s SLA or backlog grows steadily for 5 minutes.
- Redis: alert if `evicted_keys` rises in regions storing dirty state or critical queues.

Tune thresholds to SLOs, measured traffic, and load-shedding plans. When queues grow, adding workers is not always the answer: if the DB is already saturated on connections or locks, throttle inbound load instead.

## 11. Verifying Correctness via Fault Injection

Drill concrete failure scenarios before locking in a pattern:

| Scenario | Read-Through | Write-Through | Write-Behind |
|---|---|---|---|
| Empty or restarted Redis | Repopulates from DB; watch for miss storm | DB still holds state; cache rewarms | Risk losing unflushed state if log lacked durability |
| Slow DB reads | Miss latency spikes; single-flight curbs load | Write requests block on DB | Flush backlog grows; cache may absorb writes up to cap |
| Redis timeout after SET/HSET | Cache may be populated without client ACK | Unclear if cache updated | State and event may be committed in Redis; use `eventId` to retry |
| Redis fails right after DB commit | Subsequent reads may see stale data up to TTL | Needs retry/invalidation/outbox | Different sequencing in primary flow |
| Worker dies after DB commit, before XACK | N/A | Can occur in cache-repair workers | Event re-delivered; must not double-apply |
| Concurrent writers on same key | Stale refill race after invalidation | Out-of-order cache `SET` | Workers may apply events out of order |
| Redis failover | Cache lost, rebuilt from DB | Update topology, repair divergent cache | Verify event loss/replay against RPO and durability config |

A key write-behind test: inject 1,000 uniquely identified events, forcefully kill a worker mid-flush, restart, and reconcile DB rows against `eventId`. Classify every item as **accepted but unflushed, committed and ACKed, or committed but unACKed** rather than merely counting remaining Stream entries.

## 12. Pattern Selection Scenario for an E-Commerce Service

Consider three workload groups:

**Group A — Product Catalog.** 30,000 reads/s, 50 updates/s, origin DB tolerates brief visibility lag. Pick read-through with TTL, jitter, negative caching, and invalidation on updates. Misses recover cleanly from DB. If promo prices must be exact at checkout, verify price/order details against the authoritative transactional store during checkout.

**Group B — Shopping Cart.** Frequent edits requiring persistence across logins. Pick write-through so origin DB commits before confirming updates, paired with cache reads. On cache errors after DB commit, use invalidation/outbox and versioned race control. If the business decides Redis itself is the primary cart store, engineer Redis durability and backups directly instead of pretending it is just a cache.

**Group C — View Counters.** Heavy write volume where small losses during crashes are acceptable or rebuildable from raw logs. Write-behind works well for batching. Redis absorbs updates while Streams/workers flush to stats tables. Cap backlogs, guard against duplicate worker retries, and state actual RPO. If stats drive ad billing and zero confirmed-event loss is allowed, back ACKs with an appropriately durable log first.

Summary choice table:

| Requirement | Recommendation | Rationale |
|---|---|---|
| Very high product reads, rare writes | Read-through | Simplifies read path, offloads DB |
| Cart updates must hit DB before ACK | Write-through with versioning/invalidation | Clear business success boundary |
| Batched engagement counters tolerating lag | Write-behind with queue and backpressure | Cuts DB write overhead |
| Wallet balances, settlement inventory, zero write loss | Transactional origin DB write + cache/invalidation | Unsafe to ACK early on cache alone |

## 13. Common Misconceptions

1. **"Redis gives me read-through for my database out of the box."** Redis cannot query your SQL tables or APIs until you build a cache loader/service.
2. **"Read-through and cache-aside are identical."** Both may issue similar `GET`/`SET` commands, but miss ownership and API contracts differ.
3. **"Write-through means DB and Redis writes are atomic."** Sequential execution does not unite two systems into one transaction; handle partial failures.
4. **"Deleting cache after DB commit prevents all stale reads."** A slow miss started before the update can refill stale data after invalidation.
5. **"Write-behind cannot lose data because Redis has RDB/AOF."** Durability depends on fsync policy, replication, and failover; queues can still lose recent ACKs.
6. **"XACK guarantees an event runs exactly once."** A worker can commit to the DB and crash before `XACK`; enforce idempotency.
7. **"Putting a TTL on every key makes everything safer."** TTL/eviction can wipe dirty state before the DB is flushed.
8. **"Adding consumers always clears backlog."** The DB may be the bottleneck, and parallelism can break per-key ordering.
9. **"Retrying timed-out writes is harmless."** The server may have run the command; require idempotency or state checks.
10. **"High cache hit rate means the design is sound."** Also verify staleness, versioning, queue health, and business correctness.

## 14. Practice Exercises

### Exercise 1 — Read-Through Analysis

Design a Java API reading products via Redis and an origin DB. Describe hit, miss, negative caching, TTL jitter, and stampede handling. Simulate request A reading DB version 8 before request B commits version 9 and invalidates cache. Propose how to keep A from overwriting version 9 or justify the bounded stale window.

### Exercise 2 — Write-Through Partial Failure

Design a product price update sequence:

1. DB commits at version 27.
2. Redis `SET` times out; execution status unknown.
3. Client retries the update request.

Define the business success point, idempotency key attachment, version comparison rules, and repair path for prolonged cache outages. Explain why returning HTTP 500 and retrying a non-idempotent operation fails.

### Exercise 3 — Write-Behind with Streams

A Stream feeds 4 workers at 2,000 incoming events/s while the DB absorbs only 1,500 events/s for 20 minutes. Compute backlog growth assuming steady rates and no batching; propose write-admission limits when backlog climbs. Next, describe recovery if a worker commits event E42 to the DB but crashes before `XACK`. Specify `eventId`, idempotency rules, versioning, and where completion proof lives.

### Exercise 4 — Architecture Selection

Draw three data flows for product catalog cache, shopping cart, and wallet balance. Specify source of truth, ACK timing, allowed staleness, RPO, and failure behavior when Redis or DB breaks. If targeting production, include alert thresholds and circuit-breaking conditions.

## 15. Pre-Rollout Checklist

- [ ] Redis role (cache vs. primary store) defined per key family.
- [ ] Read and write component flows clearly diagrammed.
- [ ] ACK timing, RPO, and read-after-write requirements specified and tested.
- [ ] Consistent policies set for misses, negative caching, stampedes, TTL, and invalidation.
- [ ] Write-through covers DB-commit-succeeded / cache-update-failed handling.
- [ ] Concurrent updates enforce versioning/idempotency and out-of-order protection.
- [ ] If using write-behind, write log durability matches RPO; queue and dirty cache state cannot drop silently.
- [ ] Workers perform idempotent DB writes, `XACK` after commit, and handle pending/retry recovery.
- [ ] Backpressure, eviction, TTL, replication/failover, and Java client timeouts tested in drills.
- [ ] Dashboards track both performance and data correctness with sufficient incident diagnostics.

**Academic conclusion:** Read-through centralizes miss handling; write-through places DB commit on the synchronous write path; write-behind trades lower write latency for log, replay, and eventual-consistency complexity. Choose patterns from **source of truth, acknowledgement boundaries, acceptable data loss, and failure semantics** before tuning hit rates, Redis command counts, and throughput.
