# Races Between Data Loading, Source Updates, and Invalidation

## Learning Objectives

After finishing this lesson, learners can:

1. Draw execution timelines of **cache miss**, **source read**, **update/commit**, and **cache invalidation** to spot *race conditions*.
2. Explain why a **cache-aside + delete-after-commit** policy can still allow an older load to write stale data back.
3. Distinguish **cache consistency**, **DB transaction consistency**, **post-commit durability**, and **API-visible data freshness**.
4. Choose appropriate mechanisms such as TTL, generation tokens, version/compare-and-set, primary reads, transactional outbox, and cache-stampede protections.
5. Recognize the limits of single-JVM `synchronized` locks when an application runs across multiple instances or uses a distributed cache.
6. Design concurrency tests with deterministic execution schedules, measure stale reads, and monitor invalidation paths.

This lesson belongs to the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. It places caching inside Java's persistence boundaries: schemas, queries, transactions, isolation, concurrency control, connection failures, backups, security, and performance. **Caches are read copies**, not automatically the source of truth; therefore every acceleration choice must specify how old data may be and which business actions must never rely on stale data.

## 1. Three Actors Mutating State Simultaneously

Suppose a Java API displays product prices. There are three components:

- **Source of truth:** PostgreSQL stores `price` and `version`, protecting transactions and data constraints.
- **Cache:** holds a product summary to reduce DB queries; may be an in-JVM memory cache or shared Redis.
- **Update path:** modifies the product in DB, then emits an invalidation/update signal to the cache.

Common *cache-aside* read flow:

~~~text
                   GET product(tenant, id)
                            |
                            v
                       Read cache
                       /       \
                    HIT        MISS
                     |           |
                     v           v
                Return data    SELECT from DB
                                  |
                                  v
                           Write data to cache
                                  |
                                  v
                              Return data
~~~

Common write flow:

~~~text
                    UPDATE product
                           |
                           v
                   BEGIN transaction
                           |
                           v
                    UPDATE in DB
                           |
                           v
                        COMMIT
                           |
                           v
                   Invalidate cache
                           |
                           v
                     Report success
~~~

In these diagrams, `SELECT`, `COMMIT`, `DEL cache`, and `SET cache` **do not belong to one shared atomic transaction**. The two flows can interleave in many orders. That is the root cause of the race.

### 1.1. Terms to Separate

| Term | Meaning |
| --- | --- |
| **Cache hit** | Cache holds a value for the key; not necessarily fresh |
| **Cache miss** | Cache returns no value; application must query another source |
| **Cache fill/populate** | Putting data freshly loaded from source into cache |
| **Invalidation/eviction** | Marking stale data unusable or deleting the key |
| **Stale read** | Application receives a copy older than the expected observable state |
| **Read-your-writes** | After one party completes a write, subsequent reads by that same party see the write's effect per contract |
| **Eventual consistency** | Replicas may lag, yet are expected to converge once mutations/errors stop and sync mechanisms run |
| **Version/fencing token** | Ordering metadata used to stop late operations from overwriting newer state |

**TTL (time to live)** only bounds an entry's lifetime under an expiration policy. It does not automatically guarantee that a read right after commit sees the new version.

## 2. Classic Race: Cache Deleted Yet Stale Data Gets Written Back

Suppose product `tenant=42, id=101` has price `100,000` and version `v7`. The cache starts empty.

Two requests execute concurrently:

- **A** is a product read request.
- **B** is an update request changing price to `120,000`, producing version `v8`.

Execution timeline:

| Time | Read Request A | Update Request B | Database | Cache |
| --- | --- | --- | --- | --- |
| T0 | — | — | Price 100,000, v7 | MISS |
| T1 | GET cache → MISS | — | v7 | MISS |
| T2 | SELECT DB → gets v7, pauses before SET cache | — | v7 | MISS |
| T3 | — | UPDATE price and COMMIT | **v8** | MISS |
| T4 | — | DEL cache succeeds | v8 | MISS |
| T5 | **SET cache = v7** from T2 read result | — | v8 | **v7 — stale** |
| T6 | Another request GETs cache | — | v8 | Returns **v7** |

~~~text
Time →
A (reader):  MISS --- SELECT v7 ---------------- SET v7 ---->
B (writer):                UPDATE v8 -- COMMIT -- DEL ---->
DB:           v7 ---------------------- v8 ---------------
Cache:       empty ----------------- empty -- v7 (stale) -
~~~

**Conclusion:** `DEL` after `COMMIT` is a sensible rule, yet **a standalone `DEL` does not guarantee** every late `SET` is blocked. Reader A already held `v7` in Java memory before B deleted the cache, and wrote it afterward. The cache can keep serving `v7` until TTL expires or another invalidation runs.

The bug does not require reading uncommitted data. At T2, A legitimately read `v7` before B committed. The issue lies in **the ordering of copy publication into cache**, not an improperly committed DB transaction.

### 2.1. Why Does This Bug Rarely Appear in Normal Tests?

If A executes `SELECT` and immediately `SET`s while B updates only afterward, B's final delete clears `v7` and everything looks fine. The failure window typically surfaces only under network latency, GC pauses, worker context switches, cache overload, or large payloads.

Never conclude a solution is safe just because a test with 10 random threads did not hit this case. You must **deterministically force the T2–T5 interleaving** in integration tests.

## 3. Reverse Race: Invalidating **Before** COMMIT

Someone might think: “Let's delete the cache first, then update the database.” That creates another window.

~~~text
T1 Writer B: DEL cache
T2 Reader A: cache miss
T3 Reader A: SELECT DB, still sees v7 because B has not committed
T4 Reader A: SET cache = v7
T5 Writer B: COMMIT v8
T6 No subsequent DEL
T7 Other requests read v7 from cache
~~~

Deleting cache **before** DB commit cannot ensure readers will only load the new version. Under PostgreSQL `READ COMMITTED`, while B has not committed, normal `SELECT` in A does not see B's uncommitted change. Reader A populating `v7` into cache at T4 is therefore completely legal behavior.

This explains the general rule: **never publish cache mutations as committed state while the DB transaction has not yet succeeded**. Still, merely switching from “delete before” to “delete after” does not eliminate the race in Section 2.

### 3.1. Writing Cache Before COMMIT Also Carries Rollback Risk

If B writes the new price `v8` into cache while the DB transaction is uncommitted, and the transaction then rolls back due to a constraint violation, the cache can expose **a price that was never committed**. For financial data, order states, or access permissions, this risk is especially severe.

Thus, with cache-aside, typically **the DB decides commit; cache is only mutated or invalidated on committed events**. The “committed” boundary matters more than whether a cache API call succeeded.

## 4. Four Things Often Confused as “Consistency”

| Property | Question | Who Is Primarily Responsible? |
| --- | --- | --- |
| **DB isolation** | Does transaction A see B's uncommitted changes? Do two SELECTs share a snapshot? | Database and isolation level |
| **DB durability** | Can committed transactions recover after crash under the chosen failure model? | WAL/redo, flush, storage hardware, backups |
| **Cache coherence/consistency** | Does the cache copy keep up with committed source versions? | Fill/invalidation policy, versioning, delivery, TTL |
| **API consistency** | Can a user see the old price after a price change? For how long? | Business contract, read-path and cache selection |

A completely valid DB transaction can still coexist with a stale cache. Conversely, a cache `GET` returning the right new price does not prove the DB transaction survived power loss or that replicas caught up.

**Example:** PostgreSQL `READ COMMITTED` allows a `SELECT` starting before B's commit to return `v7`. If A holds `v7` and publishes it to cache **after** B commits, the ordering bug lives in the cache layer. Choosing `SERIALIZABLE` for the writer does not turn Java's `SET cache` into part of the DB transaction.

## 5. Cache Topologies and Their Race Points

| Topology | Read Path | Write Path | Risks to Examine |
| --- | --- | --- | --- |
| **Cache-aside / lazy loading** | App GET; on miss reads DB and SETs | DB write; app/event deletes cache | Stale repopulation, failed delete, cache stampede |
| **Read-through** | Cache service loads automatically on miss | Source updates and notifies invalidation | Internal cache loader still races without version coordination |
| **Write-through** | Read via cache | Writes pass through layer managing cache and source | Commit/rollback order, split failures, sync guarantees |
| **Write-behind / write-back** | May serve latest cached value | Write cache first, push DB later | Risk of losing unpersisted data, ordering, retries |
| **Near cache (L1) + distributed cache (L2)** | JVM checks L1, miss goes to L2/DB | Must invalidate both L1 and L2 per contract | One JVM keeps old copy after L2 was deleted |

The choice depends on the data. Display prices can sometimes tolerate a few seconds of lag; **inventory deductions or payment confirmations** must protect invariants in the DB via constraints, conditional `UPDATE`s, or transactions—never trusting cache alone.

### 5.1. L1 and L2 Caches Across Multiple JVMs

~~~text
             JVM A                JVM B
          L1 cache v7          L1 cache v7
              |                    |
              +---------+----------+
                        |
                    L2 / Redis
                        |
                        v
                    PostgreSQL
                   (source of truth)
~~~

B writes `v8` to DB and deletes the key in Redis, yet JVM A still holds `v7` in L1. A program issuing only `DEL Redis` does not guarantee L1 caches are notified. To control this, you need L1 invalidation policies, bounded TTLs, versioning, or accepted bounded staleness.

`synchronized` on a Java object coordinates only threads sharing that exact monitor **inside one JVM**. It does not lock other JVMs, Redis, the DB, or separate batch jobs. Likewise, a thread-safe `ConcurrentHashMap` does not create consistency across multiple processes.

### 5.2. Reading from Replicas Adds Another Stale Data Path

Even after invalidating cache, a loader may read from a **lagging read replica**:

~~~text
Primary: committed v8
Redis: deleted v7
Replica: still at v7
Reader: cache miss -> reads replica v7 -> SET cache v7
~~~

Generation tokens only detect changes **during the load**; if invalidation already happened before the reader started, a reader grabbing the new generation and loading `v7` from a lagging replica can still write stale data. For cache-fill paths requiring the latest committed data, use an appropriately committed read source (usually primary) or check versions against a watermark/authoritative source.

## 6. What Does TTL Do and Not Do?

Suppose a cache has a 30-second TTL. If an older reader writes `v7` after invalidation ran, `v7` can remain readable for up to 30 seconds **measured from that stale `SET`**, not from when B committed.

TTL provides several benefits:

- Limits entry lifetime when invalidation is missed, **provided clocks and the cache enforce expiration per contract**.
- Helps control memory capacity and periodically refresh data.
- Provides a recovery path when an update event is lost and no other reconciliation exists.

However, TTL **does not solve**:

- Enforcing reads of `v8` right after B commits.
- An older version being written back to the same key after `DEL`.
- DB transaction rollbacks or duplicate writes.
- Read-replica lag, reordered events, or invalidations targeting wrong keys.
- Business transactions needing stock/credit/permission protection at write time.

Short TTLs also increase cache misses and DB load, risking cache stampedes when many keys expire together. **Never rely on TTL as the sole proof of business invariants.**

## 7. The Generation Mechanism: Blocking Stale Reloads After Invalidation

One way to address the Section 2 race attaches a **generation/epoch** to each key, incrementing it on every invalidation. A reader may publish loaded data only if the generation did not change during the load.

Logical flow:

~~~text
READ(key):
  g0 = atomic_read_generation(key)
  cached = read_cache(key)
  if cached exists:
      return cached
  loaded = read_authoritative_source(key)
  atomic_publish_if_generation_equals(key, g0, loaded, ttl)
  return loaded or re-read per API consistency policy

INVALIDATE(key):
  atomic_increment_generation_and_delete_value(key)
~~~

**Two operations must be atomic at the cache state store:**

1. Invalidator increments generation and deletes data as **one coordinated mutation**.
2. Filler checks generation then `SET`s as **one atomic conditional operation**; splitting into `GET generation` then `SET value` without CAS still races.

When reader A starts at `g=5`, and writer B commits and invalidates advancing `g=6`, A is barred from publishing `v7` because generation changed. This eliminates **stale repopulation across an observed invalidation**.

### 7.1. Yet Generation Does Not Create Linearizable Reads After COMMIT

Suppose B committed `v8` and **has not invalidated yet** due to network delay. A reader can still HIT `v7`. Or if a reader started before commit, it may return `v7` directly for its own request even after invalidation occurs, despite not caching `v7`.

Hence a generation guard ensures **publish ordering relative to invalidation** within protected state, **not** that every `GET` after a DB commit returns the new result. Stronger needs typically require cache bypass, direct DB reads, or a unified read/write/version protocol.

### 7.2. Pseudocode for a Distributed Cache

With a cache supporting CAS or atomic scripts, imagine:

~~~text
invalidation(key):
    ATOMIC {
        generation[key] = generation[key] + 1
        delete cached_value[key]
    }

fill(key, observedGeneration, fetchedValue):
    ATOMIC {
        if generation[key] != observedGeneration:
            return REJECTED
        if cached_value[key] is absent:
            cached_value[key] = fetchedValue with TTL
        return ACCEPTED
    }
~~~

For example, Redis can use a Lua script so reading generation and writing cache execute atomically **on a single Redis primary**; in Redis Cluster, related keys must satisfy the same-slot requirement for multi-key operations. Failover, state loss, async replication, and topology shifts must still be considered. A lost or reset generation counter could reuse old numbers; avoid expiring markers while loaders are in flight or use strong enough versioning/fencing.

Never implement “GET generation, if equal then SET” as two separate Redis requests: a writer can invalidate right **between** the check and the `SET`.

## 8. Java 17 Illustration: Local Cache Preventing Stale Repopulation

This example uses `ConcurrentHashMap` and short per-key locks to illustrate the **generation principle**. It holds within **a single JVM**, not as a replacement for Redis CAS, distributed invalidation, or cross-system linearizability.

~~~java
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.concurrent.ConcurrentHashMap;

record ProductKey(long tenantId, long productId) {}

record ProductView(
        long tenantId,
        long productId,
        BigDecimal price,
        long version) {}

interface ProductReader {
    // Read from a source fresh enough for cache-fill protocol;
    // e.g., primary PostgreSQL, not a lagging replica.
    ProductView loadFromPrimary(ProductKey key) throws SQLException;
}

final class LocalVersionedCacheAside {
    private static final class Slot {
        long generation;
        ProductView value;
    }

    private final ConcurrentHashMap<ProductKey, Slot> slots =
            new ConcurrentHashMap<>();
    private final ProductReader reader;

    LocalVersionedCacheAside(ProductReader reader) {
        this.reader = reader;
    }

    ProductView getOrLoad(ProductKey key) throws SQLException {
        Slot slot = slots.computeIfAbsent(key, ignored -> new Slot());
        long observedGeneration;

        synchronized (slot) {
            if (slot.value != null) {
                return slot.value;
            }
            observedGeneration = slot.generation;
        }

        // Do not hold the monitor during I/O.
        ProductView loaded = reader.loadFromPrimary(key);

        synchronized (slot) {
            if (slot.generation == observedGeneration) {
                // Another reader might have filled first.
                if (slot.value == null) {
                    slot.value = loaded;
                }
                return slot.value;
            }
        }

        // Invalidated during load: do not cache the old copy.
        // Re-read; returned result is not a linearizable read
        // if the source continues mutating during execution.
        return reader.loadFromPrimary(key);
    }

    void invalidate(ProductKey key) {
        Slot slot = slots.computeIfAbsent(key, ignored -> new Slot());

        synchronized (slot) {
            slot.generation++;
            slot.value = null;
        }
    }
}
~~~

In this example, the cache does not store `null` (product not found); when the source returns `null`, subsequent requests still miss. Production code can use `Optional` or a dedicated **negative cache** representation with a short TTL, invalidated when the record is recreated.

**Why does the lock wrap only short operations?** Holding `synchronized(slot)` during DB calls makes a slow query block other requests for the same key, lengthening waits and delaying invalidation. The example deliberately queries DB **outside the lock**, then checks generation inside the same critical section as publication.

**Important limitations of the example:**

- This covers **a single process** only. Other JVMs have their own `slots`, so invalidation events must reach every instance or use a CAS-capable distributed cache.
- The example has no TTL, size bound, or `Slot` cleanup. Do not use verbatim as a production cache: the map can grow unboundedly.
- Between DB commit and `invalidate()` running, a **stale data window** still exists.
- A freshly loaded value can become stale immediately after being returned to the caller; the protocol does not promise a request-wide snapshot.
- If multiple requests miss together, the code can still fire parallel `SELECT`s. Add single-flight/bounded concurrency if performance requires it.

### 8.1. A JDBC Source-Reader Implementation

With the `catalog_products` table shown next, the source reader can look like:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

final class JdbcProductReader implements ProductReader {
    private final DataSource primaryDataSource;

    JdbcProductReader(DataSource primaryDataSource) {
        this.primaryDataSource = primaryDataSource;
    }

    @Override
    public ProductView loadFromPrimary(ProductKey key)
            throws SQLException {
        String sql = """
            SELECT price, version
            FROM catalog_products
            WHERE tenant_id = ?
              AND product_id = ?
            """;

        try (Connection connection = primaryDataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, key.tenantId());
            statement.setLong(2, key.productId());

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return null;
                }
                return new ProductView(
                        key.tenantId(),
                        key.productId(),
                        rows.getBigDecimal("price"),
                        rows.getLong("version"));
            }
        }
    }
}
~~~

This JDBC snippet merely demonstrates bounded reading and proper resource closing. It assumes `primaryDataSource` actually points to primary with suitable read consistency. Never place connections or `ResultSet`s in an object cache; cache only immutable DTOs.

## 9. Source Data Versions and Update Ordering

Generation tracks **cache invalidation history**; another approach stores **source version** alongside the payload, e.g., `(v7, price=100000)`, `(v8, price=120000)`.

When a cache receives both `v8` and a delayed message carrying `v7`, it must not replace `v8` with `v7`. A write condition like this is needed:

~~~text
putIfNewer(key, incoming):
    current = atomic_read_cached_or_fence_version(key)
    if incoming.version < current.version:
        REJECT
    else:
        PUBLISH incoming
~~~

**Note:** Comparing only against the currently cached value when the key is absent still lets a late `SET v7` succeed. To eliminate stale repopulation, maintain a sufficiently long-lived version marker/tombstone or generation, updating the marker in commit order.

### 9.1. Schema and Versioned Update Statement

In a test PostgreSQL environment:

~~~sql
CREATE TABLE catalog_products (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    price      NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    version    BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, product_id)
);

INSERT INTO catalog_products (tenant_id, product_id, price, version)
VALUES (42, 101, 100000.00, 7);
~~~

Sample single-product price update:

~~~sql
UPDATE catalog_products
SET price = 120000.00,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 42
  AND product_id = 101
RETURNING product_id, price, version;
~~~

With multiple concurrent writers, the database must coordinate version increments. For **read–compute–write** workflows, add `AND version = :expectedVersion` to detect optimistic-locking conflicts. Never generate versions from each JVM's local clock and treat them as global commit order: clock skew and concurrent transactions make timestamps unreliable fencing tokens.

For a single PostgreSQL row, two competing `UPDATE`s on the same row are serialized by database locking; however, **do not generalize per-row versions into a global order across rows**. When events span multiple aggregates, define ordering scope explicitly.

## 10. Invalidation Must Fire After COMMIT and Never Be Silently Lost

Easy-to-write code with a failure gap:

~~~java
transactionManager.commit();
cache.evict(key); // What if the JVM crashes right here?
~~~

If the DB committed `v8` and the process dies before sending invalidation, the cache can hold `v7` until TTL expires. Even if eviction is called, timeouts or network errors can leave the application unsure whether Redis received it.

For eventually consistent caches, TTL and retries limit staleness duration. If cache freshness is more critical, keep a **durable record** of invalidation work.

### 10.1. Transactional Outbox

Idea: record the product change **and** the invalidation request event in **the same DB transaction**. A separate worker reads the outbox after commit and performs eviction.

~~~sql
CREATE TABLE cache_invalidation_outbox (
    event_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    product_id  BIGINT NOT NULL,
    version     BIGINT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ
);
~~~

Example using a PostgreSQL CTE to update and insert outbox transactionally:

~~~sql
BEGIN;

WITH changed AS (
    UPDATE catalog_products
    SET price = 120000.00,
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE tenant_id = 42
      AND product_id = 101
    RETURNING tenant_id, product_id, version
)
INSERT INTO cache_invalidation_outbox
    (tenant_id, product_id, version)
SELECT tenant_id, product_id, version
FROM changed;

COMMIT;
~~~

If the transaction rolls back, both the product update and outbox row roll back. If it commits, a durable record remains for workers to replay invalidation. **Outbox solves losing notifications between commit and publish**, yet does not merge cache and DB into one transaction: notifications can still arrive late, duplicated, or out of order.

A practical worker needs to:

1. Fetch unfinished events using proper work distribution, e.g., `FOR UPDATE SKIP LOCKED` or a well-designed queue.
2. Execute invalidation against L2/L1 or via an event bus.
3. Mark `processed_at` only after appropriate confirmation; if the worker crashes between invalidate and ack, the event can be reprocessed.
4. Keep handlers **idempotent**: deleting the same key twice causes no business error; if pushing new payloads into cache, enforce a version guard.
5. Monitor pending event count, commit-to-invalidate latency, retry counts, and dead-letter/failures.

Note: marking an event “published” to a bus does not mean every JVM L1 has processed it. To measure time-to-consistency, track **acknowledgment milestones at each layer**.

### 10.2. CDC and Commit-Driven Events

Another option is CDC (*change data capture*), reading committed changes from the database transaction log and emitting events, reducing the need for applications to call `cache.evict()` on every write path. However, CDC still brings latency, retry, ordering, initial snapshot, and failover concerns. Define how `(tenant_id, product_id)` keys are built and how deletes/recreates are handled.

Never assume an event bus provides end-to-end “exactly once” from DB to cache. Even if the bus deduplicates, handlers and cache updates still need idempotency and version ordering.

## 11. Event Ordering: Stale Write Arriving After New Write

Suppose two consecutive updates occur:

~~~text
DB commits v8, emits E8
DB commits v9, emits E9

Worker 2 processes E9 first
Worker 1 processes E8 later
~~~

If the handler **SETs the price from the event** without version checks, `v8` can overwrite `v9`. If the handler only **DELs the cache**, late `E8` usually causes one extra cache miss rather than restoring an old price directly; still, a slow reader can repopulate via the Section 2 race.

To prevent regressing versions, enforce a per-key **monotonic fence**, checked and updated atomically. Events older than the accepted marker must be rejected. Duplicate same-version events can be handled under idempotency rules.

**Never use `created_at` from different app hosts as ordering proof**, especially under clock skew. For per-key order, use a data-source-managed version or a designed and verified sequence/commit ordering mechanism.

## 12. Cache Stampede Is a Separate Issue That Worsens Races

When a hot key expires or is invalidated, hundreds of requests can miss simultaneously and `SELECT` the DB together. This is **cache stampede/thundering herd**.

~~~text
100 concurrent requests
       |
       v
    Cache miss
       |
       +-- SELECT DB
       +-- SELECT DB
       +-- SELECT DB
       +-- ... 97 more SELECTs
       |
       v
    Many loaders attempt to SET same key
~~~

Many concurrent loaders spike DB load and multiply opportunities for a stale result to arrive late. Mitigations:

- **Single-flight/per-key coalescing:** within one JVM, one loader per key while others wait for the shared result; across JVMs, use distributed coordination or accept multiple loaders.
- **TTL jitter:** prevent many keys from expiring at the exact same instant.
- **Stale-while-revalidate:** return stale data within a business-approved window while one worker refreshes. Disclose the staleness policy explicitly.
- **Rate limit/circuit breaker:** when the DB is overloaded, prevent miss storms from taking down the source of truth.
- **Negative caching:** briefly cache “not found” results to curb repeated miss queries; invalidate when a new record is created.
- **Controlled warm-up:** prefetch hot keys based on real traffic, avoiding bulk loads that choke the DB.

**Single-flight does not solve stale repopulation.** It only lowers loader count within a coordination domain; a writer can still commit and invalidate between load and publish. Combine with versioning/generation or another protocol when stale fills are unacceptable.

## 13. When Should You Read the Source Directly Instead of Fixing Every Cache Race?

Not all data shares the same freshness needs:

| Information Type | Is Staleness Acceptable? | Common Strategy |
| --- | --- | --- |
| Product descriptions, images, categories | Acceptable within a clear bound | Cache-aside + TTL + invalidation/outbox |
| Display reference price | Depends on contract and checkout price-lock rules | Cache for screens; DB confirms price at order creation |
| Display stock quantity | Approximate count acceptable | Cache for display; conditional `UPDATE` in DB on order |
| Access permissions, revocations | Typically needs very low revocation lag | Consider mandatory source/epoch, very short TTL, priority invalidation, or authoritative checks |
| Balance before transaction | High risk if cache-based | Authoritative DB/ledger and proper transactions for decisions |
| Preventing double seat booking, double payment | Never use cache as uniqueness guarantee | `UNIQUE`/constraints, transactions, idempotency at source |
| Exact point-in-time snapshot reports | Needs consistent cutoff definition | DB/warehouse snapshot per contract, never stitch caches from random times |

When an API mandates **read-your-writes** immediately after commit, the simplest, easiest-to-verify approach is reading primary or bypassing cache on the response path and subsequent qualifying `GET`s. A strict write-through protocol can offer stronger guarantees, yet requires true atomic boundaries and failure analysis; merely “SET cache right after UPDATE” does not suffice.

For financial, security, or irreversible state transitions, **enforce invariants at the database** using transactions, constraints, locks/optimistic versions. Use caching for read serving or UI hints, never as a concurrency-control substitute.

## 14. Security and Multi-Tenancy: Right Version with Wrong Key Is Still Dangerous

In multi-tenant systems, cache keys must contain full isolation scope. For example:

~~~text
product:{tenantId}:{productId}
~~~

If the key is only `product:{productId}`, two tenants sharing a product ID can view each other's data. Even if versioning/generation works flawlessly, **wrong key scoping is a security and data-integrity bug**.

Additionally:

- A single invalidation event missing `tenant_id` can delete the wrong key or miss the right one.
- Permission changes must invalidate related token/permission caches, not only product DTO caches.
- Avoid placing PII, secrets, or sensitive data directly inside keys if cache logs/metrics expose keys.
- Protect transport, Redis/cache access controls, TTLs, and deletion policies across both L1 and L2.
- Never treat a cache hit as proof the caller is authorized to view the data: **authorization checks** must still run at the proper boundary.

## 15. Testing Races with Controlled Execution Schedules

A test spawning random threads may miss the race. Use latches/barriers or a fake source to force the exact ordering.

### 15.1. Mandatory Scenario for Stale Repopulation

1. Prepare DB at `v7` and a cache miss.
2. Reader A starts, successfully reads `v7`, and **blocks before publishing to cache**.
3. Writer B updates DB and `COMMIT`s `v8`.
4. Worker/handler invalidates the product key and confirms completion.
5. Let A proceed to the publish step.
6. Assert: cache **must not hold `v7`** after step 5 if generation/fencing is enabled.
7. Re-read with a fresh connection from source: must observe `v8` per the chosen read contract.
8. Re-run with naive cache-aside to demonstrate why naive caching fails.

This timeline can be simulated using `CountDownLatch` in one JVM for local caches. For Redis and two service instances, use two processes or two connections/clients so writers/readers truly share distributed state.

### 15.2. Critical Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Reader fills `v7` after `v8` invalidation | Guard rejects publishing `v7` |
| Writer rolls back `v8` | Never publishes `v8` to cache as committed price |
| Writer `COMMIT`s yet process dies before evict | Outbox/CDC or TTL eventually resolves; measure staleness window |
| Event `E9` arrives before `E8` | Never overwrites `v9` with `v8` if handler applies payloads |
| Duplicate invalidation | Handler runs safely on repeat without corrupting data |
| L1 A cached `v7`, L2 gets `DEL` | L1 A adheres to committed invalidation/TTL policy |
| Replica still `v7` after primary commits `v8` | Cache fill never treats lagging replica as latest source |
| Cache/Redis restarts losing markers | Never reuses old generation letting stale loaders publish |
| Hot keys expire simultaneously | Bounded DB load; verify single-flight/stampede control |
| Product deleted or recreated | Negative cache/versioning/invalidations behave properly |
| Two tenants share product ID | Zero cross-tenant cache hits or invalidations |
| Client requires read-your-writes | Post-commit read path honors published contract |

### 15.3. Java Barrier-Test Pattern

Conceptually, a fake `ProductReader` can look like:

~~~java
CountDownLatch sourceReadCompleted = new CountDownLatch(1);
CountDownLatch mayReturnToLoader = new CountDownLatch(1);

// Inside request A's fake reader:
ProductView oldVersion = productV7;
sourceReadCompleted.countDown();
mayReturnToLoader.await(); // Test code must handle InterruptedException.
return oldVersion;

// Inside test coordinator thread:
startReaderA();
sourceReadCompleted.await();
commitProductV8();
cache.invalidate(key);
mayReturnToLoader.countDown();
joinReaderA();
assertCacheDoesNotContainV7();
~~~

This is **Java test-schedule pseudocode**, not a verbatim compilable method: `ProductReader` earlier declared `SQLException`, while the fake must handle `InterruptedException` per test contract. The takeaway is **constructing timeline T1–T5 deterministically**, not guessing timings with `Thread.sleep(10)`.

Beyond correctness, exercise error paths: `cache.evict()` timeout, lost `COMMIT` response, outbox worker crash between publish and ack, cache full, slow DB, GC pauses, and event retries. A sound caching protocol specifies behavior when each step fails.

## 16. Observing and Operating Cache Consistency

A high hit ratio does not prove cache correctness. A cache can hit **very high and very wrong** if a stale value lingers on a hot key.

Track these metric groups:

| Group | Metrics | Meaning |
| --- | --- | --- |
| Read path | Hit/miss, load duration, DB queries per miss | Is cache actually reducing load? |
| Write path | Time from DB commit to invalidation completion | Staleness window due to delivery |
| Ordering | Rate of publishes rejected by CAS/version guard | How many races are happening? |
| Quality | Rate of stale version reads vs. authoritative source (via safe sampling) | Measures real staleness, not just hit ratio |
| Invalidation | Outbox backlog, event lag, retries, dead-letter | Are events lost, stuck, or delayed? |
| Multi-layer | L1/L2 hit rates, version mismatches, sync latency | Are invalidations missing an instance? |
| Load | Cache stampedes, concurrent loaders per key, DB CPU/I/O, pool pending | Do mass misses choke the DB? |
| Security | Cross-tenant key collisions, sensitive data cached/logged | Out-of-scope access risk |

Set quality thresholds from business needs, e.g., “display prices lag at most X seconds at p99” or “permission checks reflect revocations before sensitive actions.” Numbers must come from SLOs, not arbitrary guesses.

When rolling out a new versioning mechanism, temporarily compare versions between cache and source on a small sample of requests to quantify staleness without forcing every request to hit DB. Sampling must respect monitoring overhead and personal data rules.

## 17. Common Misconceptions

**“DB transaction committed so cache is automatically fresh.”** False: DB and cache are separate systems; invalidation can lag, fail, or be overwritten by an older load.

**“Deleting cache after COMMIT eliminates all races.”** False: a reader that read `v7` earlier can still `SET v7` after `DEL`.

**“Deleting before COMMIT is safer.”** False: a cache miss can reload the unchanged DB copy and retain it after the writer commits.

**“TTL guarantees read-your-writes.”** False: TTL only bounds entry lifetime and offers no read-your-writes guarantee.

**“Redis `GET` generation then `SET` cache is CAS.”** False: two separate commands leave a gap for a writer to interleave; atomic compare-and-publish is required.

**“Having a generation token means every `GET` after commit sees the new copy.”** False: the commit → invalidation window remains, and the read source may be a lagging replica.

**“`synchronized` in the service solves Redis races across two instances.”** False: each JVM has its own monitor.

**“Single-flight solves both correctness and performance.”** It reduces loader count, yet a separate guard is needed to stop stale publishes.

**“Outbox guarantees events arrive exactly once in exact order.”** Outbox provides a durable record inside the transaction; delivery can still duplicate, lag, or require ordering controls.

**“Writing the event value directly to cache is always fast and right.”** Old events can arrive after new ones; version fencing and state checks are required.

**“A good cache can decide inventory deductions.”** Cache serves display; inventory invariants must be protected in DB via atomic SQL and transactions.

## 18. Practice Exercises

**Exercise 1 — Build a timeline.** Given DB `v7`, cache miss, reader A reads `v7`, writer B commits `v8` and `DEL`s key, A `SET`s `v7`: draw the timeline and explain why `v7` survives invalidation. Identify which step needs generation/CAS.

**Exercise 2 — Compare pre/post-commit deletion.** Design two timelines, one with `DEL` before `COMMIT` and one with `DEL` after `COMMIT`. In each timeline, pinpoint the staleness window and how to narrow it without assuming a shared DB-cache transaction.

**Exercise 3 — Fix a distributed cache.** A Redis cache stores `value` and `generation`, yet code runs `GET generation` followed by `SET value` in another request. Illustrate the race corrupting the result and describe the atomic compare-and-set or Lua script needed. Consider Redis failover or marker expiration.

**Exercise 4 — Design an outbox.** Given `catalog_products`, build a transaction updating price/version and creating an event. Write idempotent worker logic handling duplicate and out-of-order events. Explain why `processed_at` alone does not prove every JVM L1 has invalidated.

**Exercise 5 — Choose consistency by business need.** Propose cache policies for product descriptions, display stock counts, pre-payment balances, and access permissions. State tolerable staleness lag, authoritative source path, and mandatory checks before critical actions.

**Exercise 6 — Barrier-based test.** Use two threads and latches to force reader to load `v7` first, writer to commit `v8` and invalidate, and reader to resume `SET`. Run against naive cache-aside and against generation guard; record how often cache holds `v7` after invalidation.

**Exercise 7 — Cost evaluation.** A system has per-JVM L1, Redis L2, and PostgreSQL primary/replica. Trace paths for cache miss, DB update, and invalidation event. Propose metrics for staleness window, hit ratio, event lag, version mismatch, and stampede. Explain why raising TTL can boost hit ratio while hurting freshness.

## Key Takeaways

**Races between data loading, commit, and invalidation happen because cache fill and DB transactions share no single atomic order.** A reader can fetch an old copy before commit and write it to cache after the writer deleted the key. Deleting before commit is also unsafe because a reader can reload stale data from source. TTL only limits lifetime and is not proof of correctness.

In Java applications, select consistency contracts per business requirement, distinguish DB from cache, use version/generation and atomic publication when stale repopulation must be blocked, read from sources with appropriate guarantees, record invalidations via outbox/CDC when events must not be lost, control multi-tier caches, and test execution schedules deliberately. **Critical invariants must be protected at the data store**, never solely by cache speed or thread safety.
