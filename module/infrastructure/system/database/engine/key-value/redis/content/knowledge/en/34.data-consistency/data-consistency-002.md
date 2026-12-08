# Read-Write Races in Cache-Aside

## 1. The Problem to Solve

**Cache-aside** is an integration pattern in which the application decides when to read Redis, when to read the primary database (abbreviated DB), when to populate the cache, and when to invalidate the cache. This approach is popular because it is simple, leverages Redis with Strings, Hashes, and TTL, and reduces the number of DB queries. However, when multiple requests run concurrently, reads and writes can become **reordered**: one request reads stale data from the DB yet writes it to Redis **after** another request has already updated the DB and deleted the cache.

This lesson belongs to the **Data Consistency** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The material connects directly to key design, TTL, caching, Redis commands and transactions, replication/Cluster, Java clients, and performance diagnostics. The primary scope is the interaction between the **source-of-truth DB** and **Redis cache** in an environment with multiple requests or multiple Java instances.

After this lesson, learners can:

1. Describe the exact sequence of operations that leaves stale values in the cache after the DB has committed a new value.
2. Analyze race variants: read-write, write-write, delayed invalidation, DB replica reads, and cache stampede.
3. Identify the consistency level the application actually needs instead of assuming Redis and the DB participate in a single atomic transaction.
4. Implement foundational cache-aside with TTL, updating the DB and then deleting the cache **after commit**, with retries and error observability.
5. Explain the applicability, limitations, and costs of delayed double delete, per-key locking, version checking, and transactional outbox.
6. Build reproducible concurrency tests using barriers, execution-schedule control, and stale-window measurement.
7. Make engineering decisions for regenerable cached data, freshness-sensitive data, and data where stale reads are disallowed.

## 2. How Does Cache-Aside Work Without Contention?

Suppose the source of truth is the SQL table `products`, and Redis holds the product copy:

| Component | Illustrative value |
|---|---|
| DB | `products(id=42, price=100, version=1)` |
| Redis key | `product:42` |
| Redis value | JSON `{"price":100,"version":1}` |
| TTL | 5 minutes |
| Requirement | Product price must be updated in the cache after the DB changes |

Typical read flow:

```text
GET /products/42
      |
      v
Redis GET product:42
      |
      +-- HIT ---> return cached copy (per freshness policy)
      |
      +-- MISS --> SELECT from DB
                       |
                       v
                   SET Redis with TTL
                       |
                       v
                    return data
```

Typical write flow:

```text
PUT /products/42
      |
      v
UPDATE DB in transaction
      |
      v
COMMIT succeeds
      |
      v
DEL product:42 in Redis
      |
      v
Subsequent reads encounter MISS and reload from DB
```

Baseline pseudocode:

```java
ProductDto getProduct(long id) {
    String key = "product:" + id;
    ProductDto cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    ProductDto loaded = productRepository.getById(id);
    cache.set(key, loaded, Duration.ofMinutes(5));
    return loaded;
}

// Logical structure; deletion must occur after DB COMMIT.
void updateProduct(long id, UpdateCommand command) {
    databaseTransaction(() -> productRepository.update(id, command));
    cache.delete("product:" + id);
}
```

This is an introductory cache-aside implementation, **not a complete concurrency solution**. Two separate threads can interleave at any I/O step. Moreover, Redis and the DB are usually two systems with independent transactions; SQL `COMMIT` and Redis `DEL` are not a single cross-system atomic action.

### 2.1. Terms to Distinguish

- **Cache hit**: Redis has data to return.
- **Cache miss**: Redis lacks the key; the application must read the DB and repopulate.
- **Invalidate**: mark data as no longer valid, most commonly via `DEL` on the cache key.
- **Populate/repopulate**: write the value just read from the DB into Redis after a miss.
- **Stale read**: returning data older than the DB state expected by the business logic.
- **Stale overwrite**: a request repopulating stale data leaves the cache holding an old copy, even after the cache was invalidated.

An important distinction: **TTL only bounds the lifetime of a key after it is written**. TTL does not guarantee the key always reflects the latest DB state, nor does it prevent a request from writing old data into the cache after another thread deleted the key.

## 3. The Most Important Race: Reading Stale Data Then Populating Cache After a New Write

Consider two requests running in parallel:

- **R (reader):** fetches product 42.
- **W (writer):** changes price from 100 to 120.

Initially Redis does not have `product:42`; the DB holds `price=100, version=1`.

| Time | Reader R | Writer W | Redis | DB |
|---|---|---|---|---|
| T1 | `GET product:42` → MISS | | Empty | v1 / 100 |
| T2 | `SELECT` DB → receives v1 / 100 | | Empty | v1 / 100 |
| T3 | Processing / network delay, not yet SET | `UPDATE` → COMMIT v2 / 120 | Empty | v2 / 120 |
| T4 | | `DEL product:42` | Empty | v2 / 120 |
| T5 | `SET product:42 = v1 / 100 EX 300` | | **v1 / 100 (stale)** | v2 / 120 |
| T6 | New request `GET` → HIT v1 / 100 | | **v1 / 100** | v2 / 120 |

Even though the writer followed the standard **"write DB first, delete cache second"** order, a reader can still place the old copy into Redis after the delete operation completes.

```mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Redis
    participant D as Database
    participant W as Writer W
    R->>C: GET product:42
    C-->>R: MISS
    R->>D: SELECT product 42
    D-->>R: price=100, version=1
    Note over R: Paused before populating cache
    W->>D: UPDATE price=120, COMMIT version=2
    D-->>W: Commit succeeds
    W->>C: DEL product:42
    C-->>W: Deleted (or key did not exist)
    R->>C: SET product:42 = version 1, TTL=300s
    Note over C: Stale value reappears
```

**Core point:** `DEL` and `SET` are two separate Redis commands executed by two different requests. The atomicity of individual Redis commands does not establish a global ordering across `SELECT DB`, `COMMIT DB`, and `SET Redis`.

### 3.1. Why Can Stale Data Persist for a Long Time?

If the stale copy is written with `SET EX 300` at T5, it can serve subsequent reads for nearly 5 minutes unless another update/invalidation occurs. The divergence window can exceed **the time from commit to invalidation**, because the erroneous fill entered the cache after invalidation.

A short TTL reduces the divergence duration in many cases, but increases cache misses, DB load, and refill cost. A long TTL reduces DB load, but prolongs the consequences of a stale overwrite. No single fixed TTL completely solves read-write ordering.

### 3.2. What If the Reader Returned v1 Before the Writer Committed?

An eventually consistent cache-aside system typically accepts a reader reading v1 **before** the writer commits v2. The notable bug here is that **after commit and invalidation have completed**, new requests can still encounter v1 because the old reader repopulated Redis late.

To evaluate accurately, you must define the comparison points: request start, DB commit time, invalidation completion time, and when the response is returned to the client. You cannot treat every read of v1 while a writer is in flight as a business bug.

## 4. Other Types of Contention and Divergence

### 4.1. Deleting Cache Before DB Commit

An easy-to-write but risky pattern:

```text
W: DEL cache
R: GET cache -> MISS
R: SELECT DB -> old value
R: SET cache -> old value
W: UPDATE DB -> COMMIT new value
```

After W commits, the cache still holds the old value. Therefore, the foundational rule is **commit DB first, then invalidate cache**. This rule eliminates one class of bugs but does not prevent the race in Section 3.

If the DB UPDATE runs inside a transaction yet code deletes the cache **before the transaction actually commits**, the same risk applies. For example, calling `cache.delete()` at the end of a `@Transactional` method usually executes **before the Spring transaction interceptor commits**; looking only at the order of two lines of code is deceptive.

### 4.2. Two Writers Updating the Same DB Row

Suppose W1 writes price 120 and W2 writes price 130. Two transactions compete, and the DB decides commit order. If application logic reads and then modifies an entity without optimistic locking, **lost updates** can occur in the DB itself.

```text
W1: SELECT price=100
W2: SELECT price=100
W1: UPDATE price=120, COMMIT
W2: UPDATE price=130, COMMIT
```

Cache-aside cannot repair DB data that was unintentionally overwritten. DB contention must be handled using transaction isolation, optimistic locking (a `version` column), pessimistic locking, or appropriate business rules.

Additionally, an invalidation event from W1 might reach Redis **after** W2's event. If the cache already holds v3 and an old event deletes the key, the result is usually an unnecessary miss; if the system **writes payload values** from events without checking versions, it can overwrite newer v3 with older v2. When using events/CDC, distinguish **invalidate** from **update cache from event**, and check ordering/versions.

### 4.3. DB Commit Succeeds but Redis Delete Fails

```text
UPDATE DB -> COMMIT v2 succeeds
DEL Redis -> timeout / Redis unavailable / network partition
```

If the old cache entry stays alive, readers can keep seeing v1 until TTL expires or invalidation retry succeeds. Because SQL and Redis do not share a cross-system atomic transaction in typical cache-aside implementations, this is a **non-negligible failure window**.

Retrying `DEL` is idempotent with respect to deleting the key, making it relatively straightforward to retry. However, if the program invokes it once and ignores errors, update propagation is not guaranteed. Monitoring, bounded retries, durable work queues, or a transactional outbox are needed depending on the SLO.

### 4.4. Reading from a DB Replica Lagging Behind the Primary

The DB may use an asynchronous primary/replica model. The writer commits v2 on the primary and deletes the cache, while a reader misses and reads from a replica still at v1:

```text
W: COMMIT v2 on DB primary
W: DEL Redis
R: Redis MISS
R: SELECT DB read-replica (lag) -> v1
R: SET Redis v1
```

This is a source of stale overwrites **even when no reader started before the writer**. For read paths requiring high freshness, you need a policy to route to the DB primary, session consistency / read-your-writes, or version/fencing mechanisms to avoid populating a version lower than what is already known.

### 4.5. Negative Caching, Record Deletion, and Record Recreation

Applications often cache "does not exist" using a `NOT_FOUND` marker briefly to avoid repeated DB queries. When a product is newly created, an old negative marker can mask the new record if not properly invalidated.

A trickier scenario: a reader sees the row does not exist, a writer creates the row and deletes the marker, and the reader later populates the stale `NOT_FOUND` marker. This is the same race pattern. When designing version fencing, you must account for versions of **non-existence** and **deletion** (tombstones). If a record is deleted and recreated with the same ID, resetting version to 1 can cause ABA-style bugs; versions should increase monotonically within the ID's lifetime or use a new generation.

### 4.6. Cache Stampede / Thundering Herd

A key's TTL expires under heavy traffic:

```text
100 concurrent GET requests -> MISS
100 concurrent SELECTs -> DB load spikes
multiple concurrent SETs -> last-to-complete wins the cache
```

Even without a writer, a stampede causes load and increases latency. If a writer interleaves, those late `SET` calls are also prone to causing stale overwrites. Singleflight, per-key locks, or stale-while-revalidate can reduce stampedes, but must be combined with freshness rules; they do not fix DB/Redis races on their own.

## 5. Classify Consistency Requirements Before Choosing a Solution

Not all applications need the same level of consistency. Set clear targets:

| Data type | Expected freshness | Approaches commonly considered |
|---|---|---|
| Catalog descriptions, images, recommendations | Tolerates stale data for a bounded period | Cache-aside + post-commit invalidate + TTL + metrics |
| Display price | Tolerates slight delay, but checkout price must be accurate | Cache display price; confirm price in DB during order placement transaction |
| Cart / stock counts | Business-dependent; must detect concurrent updates | DB transaction / optimistic lock; cache is only a copy |
| Sessions or access permissions | May require rapid revocation | Revoke/fence mechanism, appropriate TTL; verify permissions at authoritative source |
| Balances, transfers, payments | Must not make decisions based on stale cache | Transactional DB/ledger with concurrency control; Redis serves auxiliary data |
| Leaderboards, statistics | Can tolerate eventual consistency | TTL, batch refresh, or versioned stream processing |

Concepts to document in the design:

- **Staleness budget:** how long stale data is tolerated, measured from commit time or event completion time?
- **Read-your-writes:** must a client that just wrote immediately read back its own value?
- **Monotonic reads:** is a client that already observed v2 allowed to see v1 on a later request?
- **Consistency boundary:** verified at Redis, DB primary, API response, or the entire business workflow?
- **Failure policy:** when freshness cannot be verified, return an error, read the DB directly, or return stale data with a warning?

**Do not claim cache-aside is linearizable** just by placing `DEL` after `COMMIT`. Redis provides command atomicity on the server, not cross-DB-and-Redis atomic transactions by default.

## 6. Foundational Approach: Update DB, Commit, Then Invalidate

A minimal yet disciplined implementation:

1. On every write, the DB is the source of truth and is responsible for preventing lost updates.
2. Emit the invalidation command only after the DB commit **succeeds**.
3. Redis keys must have a sensible TTL to limit damage if an invalidation is missed.
4. Invalidation failures must be detected, recorded as metrics, and handled/retried according to data criticality.
5. Read paths must be version-aware or use additional race-reduction techniques if high freshness is required.
6. Use the exact same key convention for reads, writes, and invalidations, including across multiple Java instances and Redis Cluster.

### 6.1. Why Delete After Commit?

Suppose a SQL update rolls back: if the cache was deleted beforehand, readers are forced to re-query the DB and may return valid old data; this is not necessarily wrong in value, but creates unnecessary load. Worse, a reader may repopulate old data while the write transaction is running, and then the new commit succeeds with no trailing delete.

Under normal conditions, invalidating after commit avoids this error ordering. Still, the race in Section 3 persists, so **best-effort cache-aside** must be distinguished from **stale-overwrite prevention mechanisms**.

### 6.2. Placing a Post-Commit Callback in Java/Spring

The following code illustrates where to place invalidation; repository, transaction manager, and event publishing details are intentionally omitted:

```java
@Service
class ProductService {
    private final ProductRepository repository;
    private final RedisCacheGateway cache;
    private final InvalidationFailureHandler failureHandler;

    @Transactional
    public void changePrice(long productId, long expectedVersion, BigDecimal newPrice) {
        int updated = repository.updatePriceIfVersionMatches(
            productId, expectedVersion, newPrice
        );
        if (updated != 1) {
            throw new ConcurrentModificationException("Product was updated");
        }

        String key = "product:" + productId;

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    try {
                        cache.evict(key);
                    } catch (RuntimeException exception) {
                        // Record metric/alert; handler needs durable retry if required.
                        failureHandler.report(productId, exception);
                    }
                }
            }
        );
    }
}
```

Interface description:

- `updatePriceIfVersionMatches` performs optimistic locking in the DB, e.g. `UPDATE products SET price=?, version=version+1 WHERE id=? AND version=?`. If updated row count is 0, the transaction fails per business rules.
- `afterCommit` runs once the DB transaction has committed, so it does not evict cache for a rolled-back update.
- `failureHandler.report` must be a real observability and error-handling mechanism; **logging and ignoring** is insufficient if high freshness is required. Consider callback failures and response outcomes: succeeding on DB commit and then returning 500 can cause the client to retry a write with duplicate effects.
- This is an illustrative structure and does not automatically provide reliable delivery. If the process crashes after commit before the callback runs or the handler fails, invalidation can still be lost.

**Spring note:** actual callback ordering, nested transactions, `@TransactionalEventListener(phase = AFTER_COMMIT)`, and `@Async` depend on how the application is configured. Integration tests with a real database and proper transaction manager are required; never assume a transaction has committed just because execution reached the last line of a `@Transactional` method.

## 7. Risk-Reduction Measures and Their Limitations

### 7.1. TTL and TTL Jitter

**TTL:** bounds how long a cache entry is kept, suitable for data allowing bounded staleness; if a race creates a stale key after invalidation, TTL ensures it still expires eventually.

**TTL jitter:** adds a small random amount to each key's TTL to avoid many keys expiring simultaneously and causing a stampede. For example, a target TTL of 300 seconds plus random 0–30 seconds depending on policy. Jitter does **not** guarantee fresher data and can increase maximum staleness if it increases TTL; set bounds according to SLOs.

Do not set infinite TTLs on freshness-sensitive keys without a reliable invalidation/verification mechanism.

### 7.2. Delayed Double Delete

A commonly cited pattern:

```text
W: COMMIT UPDATE DB
W: DEL key
W: wait a period
W: DEL key a second time
```

The second delete can remove stale values populated into Redis by readers after the first delete. However:

- No fixed wait duration guarantees all readers have finished: DB queries, network delays, and GC pauses can be unusually long.
- If a reader is slower than the second delete, it will still populate the stale copy afterward.
- A long wait increases cache misses and coordination overhead; do not block HTTP requests just to sleep and wait.
- Both `DEL` commands can still fail; retry or a durable event source is required if durability is needed.
- Concurrent writers and delayed events can cause extra unnecessary deletes.

Therefore, delayed double delete is a **probabilistic mitigation** suitable for certain workloads, not a proof that read-write races are completely eliminated.

### 7.3. Singleflight or Locking on Cache Fill

A Java process can use singleflight so that only one thread queries the DB for the same key on cache miss. Across multiple Java instances, local locks cannot coordinate the whole fleet; a Redis-based lease or another coordinator may be needed.

Points that must be addressed:

- Locking only around **reader populate** does not stop a writer from updating the DB and invalidating in between.
- If both reads and writes go through the same lock, all writers and readers must follow a consistent protocol; consider deadlocks, timeouts, lease expiration, crashes, and latency.
- When a lease expires, the old holder may still be running; a **fencing token** at the data write target is what truly blocks an old holder from writing after a new holder.
- Distributed locks do not turn a SQL commit and a Redis write into an atomic transaction.
- Hot-key locks can create queuing and hurt p99; use with clear scope and time bounds.

Some applications combine **singleflight to reduce DB load** with **version checks for correctness**, rather than expecting locks alone to solve every problem.

### 7.4. Stale-While-Revalidate

Applications can temporarily return stale cache entries and refresh asynchronously to lower p99 and protect the DB on heavy misses. This model intentionally permits stale reads and must therefore be paired with a staleness budget, timestamps/versions, and visibility into stale data sources. Do not apply it directly to business decisions requiring the current value.

## 8. Preventing Stale Overwrites with Versions and a "Fence"

When the business requires preventing lower-version DB data from reappearing in Redis after a writer has signaled an update, **version fencing** can be used.

Idea:

1. Each DB row has a monotonically increasing `version`, incremented **inside the DB transaction** on successful update.
2. Readers always read both the value and the version from the DB.
3. After commit, the writer publishes the latest known version to Redis in a **fence key** while invalidating the cache value in one atomic Lua command.
4. A reader may populate the cache only if the version read from the DB is **not less than the fence** and not less than the version already in the cache.
5. If cache population is rejected, the reader must not continue treating the old payload as fresh data; it must re-read an allowed source or return a result per an explicit stale/failure policy.

Place both keys under the same hash tag for Redis Cluster compatibility:

| Key | Content |
|---|---|
| `product:{42}:data` | Hash containing `version` and `payload`; has TTL |
| `product:{42}:fence` | Minimum published version, monotonically increasing |

Both keys share `{42}`, placing them in the same Redis Cluster hash slot and allowing a Lua script to access both concurrently as required by Redis Cluster.

### 8.1. Writer: Commit DB and Publish Fence/Invalidation

After the DB commits `version=2`, the writer executes the script (loaded by the application and invoked with `EVALSHA` or `EVAL` per policy):

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = newCommittedVersion, e.g., "2"
local newVersion = tonumber(ARGV[1])
local fence = tonumber(redis.call('GET', KEYS[2]) or '-1')

if newVersion > fence then
    redis.call('SET', KEYS[2], ARGV[1])
end

local cachedVersion = redis.call('HGET', KEYS[1], 'version')
if (not cachedVersion) or (tonumber(cachedVersion) <= newVersion) then
    redis.call('DEL', KEYS[1])
end

return 1
```

Meaning:

- The fence only increases; it does not decrease when an older invalidation arrives late.
- The cached copy is only deleted if it is not newer than the event's version. A late v2 event will not delete an already-loaded v3 cache entry.
- Both Redis operations run in **the same Lua script**, so a loader cannot interleave between raising the fence and deleting the cache on the server.
- The script does **not** make the DB commit and the Redis update an atomic transaction; there is still a window between the DB commit and fence publication.

**Version assumptions:** the example uses integers small enough to be represented accurately as Lua numbers, with versions always increasing per entity key. Production systems must account for integer precision limits, ID lifecycles, version resets, and comparison methods if using strings or large numbers.

### 8.2. Reader: Only Populate Versions Passing the Fence

The reader misses, queries the DB (preferring primary if freshness is required), and populates the cache via script:

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = loadedDbVersion
-- ARGV[2] = serializedPayload
-- ARGV[3] = ttlMilliseconds
local loadedVersion = tonumber(ARGV[1])
local fence = tonumber(redis.call('GET', KEYS[2]) or '-1')

if loadedVersion < fence then
    return 0  -- The DB read is already older than the published version.
end

local current = redis.call('HGET', KEYS[1], 'version')
if current and loadedVersion < tonumber(current) then
    return 0  -- Do not overwrite a newer cached version.
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
```

The application must check for result `0`, then refresh from the DB or handle per failure policy; do not return v1 as if it were verified as current.

**Re-solving the race in Section 3:**

| Step | Actor | Effect |
|---|---|---|
| T1 | R reads DB v1, has not populated Redis yet | Redis has no data |
| T2 | W commits DB v2 | DB is at v2 |
| T3 | W runs script publishing fence v2 + DEL data | Redis knows not to accept versions below 2 |
| T4 | R calls script to populate v1 | `1 < fence=2`, so rejected |
| T5 | R reads DB v2 and populates via script | Cache holds v2 |

### 8.3. What Version Fencing Does **Not** Guarantee

This is decisive to avoid misdeployment:

- If the DB committed v2 but the **v2 event/invalidation has not reached Redis yet**, the fence is still 1. A reader reading a stale DB replica can still populate v1 during this gap. This can be narrowed via low-latency outbox, DB primary routing, and version verification; it does **not** yield cross-DB/Redis **strong consistency**.
- If the writer crashes after commit before emitting the fence, **durable delivery** (such as transactional outbox/CDC) is required; otherwise stale cache can persist until TTL expiration.
- If the fence key is deleted or expires too early, slow readers can populate stale data afterward. In the example, the fence has **no TTL**. This consumes memory proportional to entity count and requires a garbage-collection/generation strategy proven safe for the data lifecycle.
- If a Redis failover loses some unreplicated writes, the fence can regress; standard Redis replication is asynchronous. You must account for Redis RPO, rehydrate from DB/outbox, and test failover.
- If an ID is deleted and reused with a reset version, an old fence can block valid data from being populated. A monotonic version across the ID lifecycle or a new generation/tombstone is needed.
- The Lua snippets are **conceptual patterns**; ACLs, timeouts, serialization, Lua numeric limits, Cluster key tags, and retry behavior must be reviewed before production.

### 8.4. When Is a Simple Version Check Enough?

Some systems simply store `version` alongside the value and use Lua on `SET` to compare the new version against the existing one. That stops **v1 from overwriting v2 while v2 is present**. But if a writer just `DEL`eted the whole cache, Redis no longer has v2 to compare against; a slow reader can still populate v1. Thus, **a version inside the cache value alone does not solve the delete-first, populate-after race**. An independent fence/tombstone or another synchronization protocol is required.

## 9. Transactional Outbox and CDC: Avoiding Lost Invalidations After DB Commit

If freshness matters or the application runs across multiple instances, a durable invalidation event is generally far more reliable than an in-memory callback.

### 9.1. Transactional Outbox

Inside the **same DB transaction**:

```sql
BEGIN;

UPDATE products
SET price = 120, version = version + 1
WHERE id = 42 AND version = 1;

-- Only create the event with the new version when UPDATE succeeds.
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
) VALUES (
    'product', '42', 2, 'ProductChanged', '{}'
);

COMMIT;
```

The example only illustrates the concept; production code must take the event version from the actual update result (not hardcode it), ensure optimistic lock correctness, event ID uniqueness, and roll back the entire transaction if outbox insertion fails.

After commit:

```text
DB transaction:
    UPDATE product + INSERT outbox event --> COMMIT
                                              |
                                              v
                            Outbox poller / CDC connector
                                              |
                                              v
                                    Durable message stream
                                              |
                                              v
                              Cache invalidation consumer
                              (idempotent, version-aware)
                                              |
                                              v
                                      Redis fence + DEL
```

Benefits:

- Events are not permanently lost merely because an API process crashes between DB commit and calling Redis.
- Retries are possible when Redis is temporarily unavailable; backlogs can be detected and failing events routed to monitored handling.
- Events carry `aggregate_id` and `aggregate_version` to guard against stale overwrites when messages arrive out of order.
- Provides a relatively clear trail of commit time, event emission, and invalidation execution.

Limitations:

- **Eventual consistency still exists** between DB commit and consumer processing.
- Delivery is usually designed as at-least-once, so consumers must be idempotent; do not assume exactly-once across DB, queue, and Redis.
- You must monitor **outbox lag**, oldest pending event, retry age, DLQ, and "poison message" conditions.
- When events arrive out of order, use version fencing and avoid updating payloads with old events.
- If DB replication/CDC lags, the cache lags accordingly; measure and alert on it.

### 9.2. Can CDC Replace an Outbox?

Change Data Capture (CDC) reads committed DB change logs and emits events. Properly configured, CDC can reduce the need for application code to emit events manually, though it requires handling schemas, initial snapshots, replay, record deletion/recreation, offsets, and event ordering. Connector guarantees, consumer crash reprocessing, and lag monitoring must be evaluated similarly to an outbox.

If the application requires "the moment an update API succeeds, every read across every instance immediately sees the new version," an asynchronous outbox/CDC will not meet that alone. You must change the read path to verify against the DB or use a synchronous mechanism matching that contract.

## 10. Concurrent Writes: Establish Version at the DB First

A cache is a copy and should not decide update ordering for business data. A common optimistic concurrency pattern:

```sql
UPDATE products
SET price = :new_price,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

If 1 row is updated, the request succeeds with the new version. If 0 rows are affected, the data changed or does not exist; the application should re-read or return conflict per business rules. Do not assume `version = expected + 1` if triggers or other mechanisms mutate version, unless guaranteed by the schema and DB transaction.

An API can require an `If-Match`/ETag header corresponding to the version to prevent lost updates. Still, an HTTP-layer ETag check is only useful when tied to the same DB-level version check.

For cache writes to Redis, avoid uncontrolled "last SET wins": if two readers read v2 and v3 while the v2 reader finishes late, the old copy must not overwrite v3. Lua CAS/version checks in Redis help, but you must account for invalidation clearing state as in Section 8.

## 11. What Do Redis Transactions, Lua, WATCH, and Distributed Locks Solve?

| Tool | What it can do | What it cannot do alone |
|---|---|---|
| Redis `SET`/`DEL` | Each command is atomic on the Redis server | Establish atomic ordering with a SQL transaction |
| `MULTI/EXEC` | Execute a group of Redis commands sequentially as a Redis transaction | Roll back a DB transaction or synchronize with a SQL commit |
| `WATCH` | Optimistic CAS on Redis keys before `EXEC` | Know accurately which version the DB committed |
| Lua script | Check version/fence and mutate multiple Redis keys atomically on one server/slot | Guarantee an event from the DB was published after commit |
| Per-key lock | Reduce concurrency and cache stampede if all parties obey | Block a stale writer after lease expiration without fencing |
| `WAIT` | Wait for a number of Redis replicas to confirm receiving prior writes within timeout | Turn Redis into synchronous durable commit or synchronize with SQL |
| TTL | Bound key lifetime after population | Prevent a reader from populating an old copy after invalidation |
| Transactional outbox | Record intent/event in the same DB transaction for a durable retry path | Completely eliminate lag between commit and consumer |

In Redis Cluster, Lua may only operate on keys complying with hash-slot rules. When designing `data` and `fence`, using the same hash tag is a prerequisite; do not rely on multi-key Lua commands across multiple shards.

## 12. DB Primary Reads, Replication, and Redis Cluster

### 12.1. Read Source Determines Freshness

On cache miss:

- Reading the DB primary can observe fresher commits than a read replica, though it is still subject to transaction isolation and snapshot timing.
- Reading a lagging DB replica can repopulate an old version even though the cache was just deleted.
- If a client just wrote and needs to read its own value, it can temporarily bypass Redis and DB replicas, read the DB primary, or pass a required version in the request/session.

Do not build logic assuming "a Redis GET miss means SELECT from any DB replica is fresh enough."

### 12.2. Redis Replication/Failover Can Lose Invalidations

In Redis Sentinel/Cluster, a `DEL` or fence update just acknowledged by the primary may not have reached a replica when failover occurs. After promotion, the cache can resurrect an old copy or the fence can regress. Freshness-sensitive systems must evaluate:

- Redis RPO and potential write loss during failover.
- Replaying invalidations from outbox/CDC, or selective generation flushes after incidents.
- Testing Java client updates of primary/slot maps and re-evaluating loaded data.
- TTLs and observability to detect prolonged stale data.

Merely "adding replicas" to Redis does not prove invalidations are durable. When a local cache (like Caffeine) also exists on each Java instance, invalidating Redis does **not automatically** invalidate the JVM-local cache tier; all cache tiers must be accounted for in the consistency model.

## 13. Designing Keys, TTLs, and Null Markers for Correct Invalidation

A correct protocol still fails if readers and writers use different keys. For example:

```text
Reader key: product:42:en-US
Writer deletes: product:42
=> Cache product:42:en-US is not invalidated.
```

Verify:

1. Does the namespace include tenant, locale, currency, schema version, filters, or access permissions?
2. How many keys does changing one entity affect: detail, list, search, aggregate, ranking?
3. Does the write operation know the set of dependent keys, or is a namespace-wide generation needed?
4. What TTLs apply to positive cache, negative cache, and fence metadata?
5. Do any keys hold sensitive user data; could Redis key names or logs leak information?
6. In Redis Cluster, do keys sharing scripts have hash tags placing them in the same slot?

If updating a product price only deletes `product:42` without invalidating `category:8:top-products`, the old price can still appear in listing APIs. That is a **cache dependency graph** issue, not just a read-write race.

## 14. Observing Races: Measuring Versions and Stale Windows

For investigation, structured logs should include:

- `traceId` / `requestId`, `entityId` or a protected/anonymized identifier.
- Operation `CACHE_GET` / `DB_READ` / `DB_COMMIT` / `INVALIDATE` / `CACHE_POPULATE`.
- DB version read, newly committed version, cache version set or rejected.
- System clock timestamp and duration; use a monotonic timer for durations within the same process.
- Redis node/shard, cache hit/miss, timeout, retry, failover event.
- Outbox event ID/version, commit/publish/consume timestamps, backlog age.

Do not log full payloads, tokens, credentials, or sensitive data merely to debug races.

Reference metrics:

| Metric | Meaning |
|---|---|
| `cache_hit_ratio` | Hit ratio; sudden drops may indicate overly short TTLs or invalidation storms |
| `cache_fill_rejected_total` | Loaders rejected because version was lower than fence/cache |
| `cache_invalidation_failed_total` | Failed invalidation commands, which can cause prolonged staleness |
| `cache_invalidation_lag_ms` | Latency from DB commit to invalidation application |
| `outbox_oldest_pending_age_seconds` | Age of the oldest unprocessed event |
| `cache_stale_read_total` | Verified observations where cache version was lower than DB version |
| `db_read_qps_on_cache_miss` | DB load caused by misses and stampedes |
| `redis_failover_recovery_seconds` | Time for cache/invalidation to recover after failover |

These metric names are **suggested application-instrumented names**, not default fields of Redis `INFO`. To measure stale reads, controlled DB comparison sampling is required; you cannot infer stale cache versions from cache hit ratios alone.

## 15. Reproducible Concurrency Testing

Random tests might run 100,000 times without reproducing a race because it depends on thread and network scheduling. You should create **deterministic interleaving** using barriers/latches and fake cache/DB gateways in integration tests, followed by a round of tests against real Redis/DB.

### 15.1. Scenario to Reproduce Stale Overwrite

Test sequence:

1. Set DB `product 42 = v1`, delete the Redis key.
2. Reader R runs `GET Redis` → miss, then `SELECT DB` → v1.
3. Pause R right **before writing to Redis**.
4. Writer W updates DB → commits v2, runs Redis invalidation successfully.
5. Resume R to populate v1 into Redis.
6. A new reader runs GET Redis; under naive cache-aside logic, it receives v1 → test proves the race.
7. Switch to the version-fenced loader and rerun. Now R's attempt to populate v1 must be rejected, and a subsequent read gets v2.

Pseudocode example using barriers:

```java
CountDownLatch dbReadDone = new CountDownLatch(1);
CountDownLatch continueCacheFill = new CountDownLatch(1);

// Reader R:
ProductDto old = repository.readFromPrimary(42L); // v1
dbReadDone.countDown();
continueCacheFill.await();
cache.populate("product:42", old); // Naive version causing bug

// Coordinator:
dbReadDone.await();
writer.updateAndInvalidate(42L, price120); // COMMIT v2 + DEL
continueCacheFill.countDown();
```

In a real test, place the barrier right in the **post-cache-miss, post-DB-read** branch, ensuring the writer completes both commit and invalidation before releasing the reader. Do not rely solely on `Thread.sleep()` since CPU scheduling varies.

### 15.2. Essential Test Matrix

| ID | Condition | Expected outcome with chosen solution |
|---|---|---|
| R1 | Reader misses, writer commits + invalidates, old reader populates late | Stale cache rejected or staleness bounded per contract |
| R2 | Two readers populate v1/v2 out of order | v1 does not overwrite v2 when version checking is used |
| R3 | DB commits while Redis is unavailable | Retry/outbox or TTL bounds error, metrics/alerts emitted |
| R4 | Two writers commit back-to-back; v2 event arrives after v3 | Fence does not regress; old event does not insert stale payload |
| R5 | DB read replica lags after invalidation | Staleness/version tracked and primary-read strategy applied when needed |
| R6 | Key expires under hundreds of concurrent requests | DB does not suffer a stampede exceeding capacity |
| R7 | Entity deleted, reader populates negative cache, entity recreated | Marker does not mask new record beyond staleness budget |
| R8 | Redis failover immediately after `DEL`/fence | Lost invalidation/fence handled appropriately per RPO |
| R9 | Java instance A caches locally, instance B updates | All cache tiers invalidated or governed by freshness rules |
| R10 | Invalidation callback fails after DB commit | API does not trigger dangerous write retries; event still processed |

### 15.3. Measuring the Stale Window

Pick a version or sequence written to the DB and acknowledged by the application. For the test, record:

- `t_commit`: when the DB confirms the commit.
- `t_invalidate`: when Redis successfully applies the invalidation/fence.
- `t_last_stale_response`: the last timestamp at which a verified response returned an old version (if any).

An illustrative metric is `max(0, t_last_stale_response - t_commit)`, though clocks, measurement points, and comparison methods must be clearly defined. In distributed systems, machine clocks can drift; use correlated event traces and measure durations within the same process where possible. **Do not measure RPO from the staleness budget**: they are two distinct quantities.

## 16. Practical Decision Process

| Question | If the answer is… | Suggested action |
|---|---|---|
| Is data regenerable and a few minutes of staleness acceptable? | Yes | Simple cache-aside, post-commit invalidate, TTL, metrics |
| Is a lost invalidation high-impact? | Yes | Outbox/CDC, retries, lag alerts, and verified durable processing |
| Is late repopulation by old readers a problem? | Yes | Version/fence, deterministic interleaving tests |
| Must every read-after-write always be fresh? | Yes | Bypass cache / DB replicas on sensitive reads, verify at DB or stronger consistency design |
| Are there multiple Java instances or local caches? | Yes | Synchronize invalidation protocol across all tiers; do not rely on single-JVM locks |
| Redis Cluster and multiple dependent keys? | Yes | Check hash slots, generations, fan-out invalidation, and key naming |
| Multiple writers contending on the same entity? | Yes | Optimistic locking / DB transactions, DB-assigned versions |
| Need to protect the DB from stampedes? | Yes | Singleflight / short-lived lock, TTL jitter, backpressure, and load tests |

A phased implementation strategy:

1. **Define requirements:** which data is the source of truth, maximum staleness, read-your-writes, impact of staleness.
2. **Standardize operations:** DB transaction update, invalidate **after commit**, TTL, metrics, retries.
3. **Write interleaving tests:** explicitly reproduce the reader v1 / writer v2 / reader SET v1 race.
4. **Upgrade guarantees when needed:** version/fence or primary DB reads; use outbox/CDC for durable invalidation.
5. **Rehearse failures:** DB replica lag, Redis timeouts/failover, outbox backlog, multiple instances, hot keys.
6. **Measure and make a GO/NO-GO decision:** verify the deployment meets the SLO/consistency contract, not merely "functional tests pass."

## 17. End-to-End Example: `catalog-api` with Redis and SQL

Suppose `catalog-api` across three Java instances uses PostgreSQL as its data source and Redis Cluster as its cache. Each product has `price`, `version`, 5-minute TTL, and keys:

```text
DB: products(id=42, price=100, version=1)
Redis value: product:{42}:data (hash version=1, payload=...)
Redis fence: product:{42}:fence (integer max committed version announced)
```

**Initial phase:** the team only used `GET → SELECT → SET EX` and `COMMIT → DEL`. Test 15.1 showed a race could place price 100 into Redis after the DB had already persisted 120.

**Protocol enhancement:** DB updates use optimistic locking, and transactions write an outbox event `ProductChanged(id=42, version=2)`. A consumer runs Lua to publish the fence and delete cached copies with version ≤2. Cache-populating readers must attach the DB version and check against the fence.

**When the consumer runs on time:** a late-finishing v1 reader is rejected by Lua and does not write stale data to Redis. The next reader queries the DB primary and can populate v2.

**When the consumer stalls:** after committing v2 while the fence is still at v1, the cache can return price 100. Therefore, the order-placement API still reads the DB inside the payment transaction to verify the true price. Dashboards alert when `outbox_oldest_pending_age_seconds` breaches threshold; operators restore the consumer and inspect the backlog.

**When Redis Cluster fails over:** an unreplicated fence can be lost. Consumers can replay events from the outbox if the procedure is designed for it, though rehearsal is required; the outcome does not allow claiming strict consistency for every request.

In this system, the cache serves **display speed**, while the DB protects **pricing and transactional decisions**. The two paths carry different consistency contracts even though they use the same entity.

## 18. Common Design Mistakes

| Misconception | Why it is wrong | How to fix |
|---|---|---|
| "Deleting cache after DB update means no more races" | A reader can populate an old copy after deletion | Test interleaving, add version/fence if needed |
| "Deleting cache before update is faster" | A cache-missing reader can populate stale data before commit | Invalidate after DB commit |
| "A 5-minute TTL guarantees all reads are at most 5 minutes old" | TTL only bounds key lifetime after SET | Define a stale budget and monitor it |
| "Double delete is always guaranteed correct" | A reader can be slower than even the second DEL | Treat only as probability reduction, not an absolute guarantee |
| "A Redis lock guarantees stale data never occurs" | Leases expire, clients crash, or callers bypass the lock | Fencing, timeouts, and clear contracts |
| "Cache value has a version so no fence is needed" | Invalidation deletes the version needed for comparison | Use a fence/tombstone or another protocol |
| "Outbox eliminates all stale windows" | Consumers process asynchronously after commit | Monitor lag, read DB for sensitive decision paths |
| "Redis replicas guarantee DEL is never lost" | Replication can be asynchronous | Evaluate failover/RPO, replay/reconcile |
| "Returning HTTP 500 means the DB didn't commit" | Commit may succeed and invalidation fail afterward | Design idempotency and appropriate responses |
| "Reading a DB replica after a miss is always fresh" | Replica lag can populate an old version | Route to primary or verify versions |

## 19. Hands-On Exercises

### Exercise A — Reproduce the Race

Create a `products` table with `price` and `version`. Write two threads using `CountDownLatch` to enforce the order: reader miss → DB read v1 → writer commit v2 → writer DEL → reader SET v1. Capture the Redis and DB states, and explain why a successful `DEL` is still insufficient.

### Exercise B — Add Optimistic Versioning

Change the SQL update to check `WHERE version = expected`. Spawn two writers both reading version 1; prove that only one update is accepted under the chosen protocol. Then verify that this mechanism **does not by itself prevent** a v1 reader from populating Redis after invalidation.

### Exercise C — Lua Version Fence

Create `product:{42}:data` and `product:{42}:fence`. Run the writer script with version 2, then attempt to populate DB version 1. Prove the reader script returns `0` and no v1 cache exists. Rerun with version 2 and check TTL, Hash fields, and shared hash slot if using Cluster.

### Exercise D — Lost Invalidation

Simulate Redis being unavailable after DB commit. Compare three designs: logging-only callback, in-memory retry, and transactional outbox. Explain when notifications can be lost on process crash and how to detect a stuck event.

### Exercise E — Define Consistency SLOs

For a product page and checkout flow, specify the acceptable staleness level, how exact checkout prices are fetched, metrics alerting on invalidation lag, and GO/NO-GO criteria for each API path.

**Self-assessment questions:**

1. In the race reader miss → DB read v1 → writer commit v2 → DEL → reader SET v1, which command actually causes the stale overwrite?
2. Why is `DEL` after commit a good default rule yet does not prove cached data is always fresh?
3. Why might a Spring callback at the end of a `@Transactional` method run before commit if placed improperly?
4. When is a version inside the cache value enough to prevent overwrites, and when is an independent fence required?
5. What failure does an outbox solve, and why can an outbox not eliminate every post-commit delay window?
6. How can a Redis failover affect a version fence?
7. What tests prove the mechanism stays correct under DB replica lag and across multiple Java instances?
8. Why must checkout pricing decisions check the DB even if display prices go through the cache?

## 20. References for Verification During Implementation

Verify against the exact Redis, database, and Java framework versions in use:

- [Redis Caching](https://redis.io/docs/latest/develop/use-cases/caching/) — patterns for using Redis as a cache and operational trade-offs.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH`, and atomicity boundaries in Redis.
- [Redis Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — script execution, atomicity, and conditions to keep in mind.
- [Redis Key Expiration](https://redis.io/docs/latest/commands/expire/) — TTL and key expiration semantics.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — asynchronous replication and its impact on data during failover.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slots, hash tags, and Cluster properties.
- [Spring Framework TransactionSynchronization](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — callbacks tied to transaction commit phases.

**Expected lesson outcome:** learners can demonstrate with a concrete interleaving schedule how cache-aside can repopulate stale data; pinpoint DB commit, cache deletion, and Redis population timing; choose mechanisms matching the staleness budget; write tests to reproduce and observe the bug; and understand that every race-mitigation technique must be evaluated across the DB–Redis–application boundary.
