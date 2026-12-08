# Database Update and Cache Invalidation Ordering in Redis

## 1. Why Does Operation Ordering Determine Consistency?

Suppose an e-commerce application stores product prices in PostgreSQL and uses Redis to accelerate reads. Row `products.id = 42` has price `100_000` VND, while Redis holds:

```text
Database: products(id=42, price_cents=100000, version=7)
Redis:    product:42 -> {"price_cents":100000,"version":7}
```

A staff member updates the price to `120_000` VND. If the database already recorded the new price while Redis still serves the old price, users can see two conflicting answers. Conversely, if Redis already updated to the new price while the SQL transaction failed, users can see a price that was never persisted. Under concurrent read and write requests, anomalies can appear even when every individual `UPDATE`, `SET`, or `DEL` succeeds.

In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, Redis can store Strings, Hashes, Sets, Sorted Sets, or Streams, yet **a Redis cache and the source database are two systems with different update times**. This lesson focuses on the **cache-aside** pattern: the application reads Redis first, falls back to the database on cache miss, and writes the result to Redis; when source data changes, the application must invalidate the relevant keys.

After studying this lesson, you can:

1. Distinguish **delete cache before DB write**, **write DB then delete cache**, **overwrite cache on DB write**, and the risks of each order.
2. Analyze interleavings among read paths, SQL transactions, cache fills, TTLs, and concurrent write requests.
3. Choose the **post-commit** invalidation point and design error handling when Redis operations fail.
4. Evaluate reliability-enhancing mechanisms: TTL, retries, delayed double delete, event-driven invalidation, transactional outbox, CDC, and version control.
5. Write and test an update workflow in Java/Spring, clearly stating what consistency level the solution actually guarantees.

**Core assumption:** the database is the *source of truth*. Redis holds only a regenerable read-serving copy. If Redis is the sole place recording business data, transaction and durability choices must be designed differently; the cache-aside workflows below do not apply verbatim.

## 2. Define the Consistency Contract Before Choosing an Algorithm

The word "consistency" is often used for very different commitments:

| Expectation level | Meaning for the product record | One way to satisfy it |
|---|---|---|
| **Correct at source** | After commit, the database stores the valid new version and SQL constraints remain satisfied | DB transactions, constraints, optimistic locking |
| **Bounded eventual consistency** | Redis may be stale for an acceptable period before being deleted/refreshed | Post-commit invalidation, TTL, and failure recovery mechanisms |
| **Read-your-writes** | The user who just changed the price must read back their own new price | Return the committed record, query the DB directly, or require a minimum version |
| **Monotonic reads** | Within a session, a user who saw version 9 must not later see version 8 | Session tokens / version checks; avoid reading lagging replicas/caches |
| **Linearizable reads** | Every read starting after a write completes must see the latest result in global order | Coordinate reads/writes through a single authoritative mechanism; basic cache-aside does not achieve this on its own |

This document uses the convention that **values in Redis may be temporarily stale and must not be treated as committed DB records**. Sensitive reads such as balances, credit limits, and checkout settlement states typically require reading a stronger-consistency source or using an explicit version protocol. Never treat cache contents as proof that a transaction completed.

Two independent scopes must be distinguished:

- SQL transactions can atomically commit multiple changes **within a single database transaction**.
- Redis commands like `DEL` are atomic on a single Redis key; `MULTI`/`EXEC` only groups Redis operations. **There is no implicit atomic commit between PostgreSQL and Redis**, even if both calls are placed inside the same Java `@Transactional` method.

Therefore, the real design question is: **When the DB commits successfully but invalidation has not finished, or an old read writes the cache late, how does the system respond?**

## 3. Cache-Aside: Standard Read Path and Write Path

### Read Path: Cache Hit or Fill After Cache Miss

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Service
    participant R as Redis
    participant D as Database
    C->>S: GET /products/42
    S->>R: GET product:42
    alt Cache hit
        R-->>S: value + version
    else Cache miss
        R-->>S: nil
        S->>D: SELECT ... WHERE id=42
        D-->>S: product version 7
        S->>R: SET product:42 value EX 120
    end
    S-->>C: product
```

Pseudocode:

```text
function findProduct(id):
    key = "product:" + id
    cached = redis.GET(key)
    if cached exists:
        return decode(cached)

    product = database.SELECT_BY_ID(id)
    if product exists:
        redis.SET(key, encode(product), EX = 120 seconds)
    return product
```

Production implementations must include rules for cache misses when Redis fails, TTL durations, null/negative caching, data versioning, "loading" states, and limits on concurrent DB queries. The snippet above describes the **minimal model** and does not yet solve read-write contention.

### Recommended Baseline Write Path: Commit Database Then Delete Cache

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Service
    participant D as Database
    participant R as Redis
    C->>S: PATCH /products/42
    S->>D: BEGIN; UPDATE products
    D-->>S: Update succeeds
    S->>D: COMMIT
    D-->>S: Commit succeeds
    S->>R: DEL product:42
    R-->>S: 0 or 1 key deleted
    S-->>C: Update result
```

Here:

- **DB commits first:** avoids populating the cache from changes not yet accepted by the database.
- **Invalidate rather than overwrite value:** the next read fetches the record from the source, avoiding two writers overwriting Redis in a different order than SQL commits.
- **After commit:** avoids deleting due to a transaction that later rolls back.
- `DEL` returns `0` if the key does not exist; this is still a valid deletion result, not an operational error.

This is a **useful default for cache-aside**, though not a protocol guaranteeing absolute consistency. Remaining edge cases must be analyzed.

## 4. Wrong Order: Delete Cache First, Then Write Database

Initially both DB and Redis have version 7. Suppose request A updates the price and request B reads the same product:

| Time | Request A: update | Request B: read | Outcome |
|---|---|---|---|
| T1 | `DEL product:42` | | Redis becomes a cache miss |
| T2 | DB transaction not committed yet, DB still version 7 | `GET product:42` → miss | B must read DB |
| T3 | | `SELECT` → version 7; `SET product:42 = v7 EX 120` | Redis holds v7 again |
| T4 | `COMMIT` DB to version 8 | | DB = v8 while Redis = v7 |
| T5 | | New request `GET` → v7 | Stale data can persist until TTL or another invalidation |

```mermaid
sequenceDiagram
    autonumber
    participant W as Writer A
    participant R as Redis
    participant D as DB
    participant Q as Reader B
    W->>R: DEL product:42
    Q->>R: GET product:42
    R-->>Q: nil
    Q->>D: SELECT product
    D-->>Q: version 7
    Q->>R: SET version 7 EX 120
    W->>D: COMMIT version 8
    Note over R,D: Stale version 7 cache persists after commit
```

Even if the `DEL` succeeds, **deleting too early** creates an opportunity for stale data to be repopulated. If the DB update fails, deleting early only causes unnecessary cache misses; the more dangerous problem is when the transaction **succeeds** while the cache gets stuck on stale data.

Another variant is **writing Redis first and then writing the DB**. If Redis contains v8 while the DB rolls back and keeps v7, other clients see "phantom data" that was never committed. Never use this write order as a substitute for SQL transactions.

## 5. Writing Database Then Deleting Cache Still Has a Race Condition

The post-commit order greatly shrinks the common divergence window, yet a specific scenario remains: **a reader reads stale DB data before commit, and then sets the cache after the writer's delete**.

| Time | Reader A | Writer B | State |
|---|---|---|---|
| T1 | `GET product:42` → miss | | Redis empty, DB = v7 |
| T2 | `SELECT` DB → v7 (not `SET` yet) | | A holds v7 in application memory |
| T3 | | `UPDATE`, `COMMIT` DB = v8 | DB = v8 |
| T4 | | `DEL product:42` succeeds | Redis still empty |
| T5 | `SET product:42 = v7 EX 120` | | Redis holds v7 **after** B invalidated |
| T6 | Request C reads cache → v7 | | Stale data persists until expiry or another delete |

```mermaid
sequenceDiagram
    autonumber
    participant A as Reader A
    participant D as Database
    participant B as Writer B
    participant R as Redis
    A->>R: GET product:42
    R-->>A: nil
    A->>D: SELECT
    D-->>A: version 7
    Note over A: A holds v7, not SET yet
    B->>D: UPDATE + COMMIT version 8
    B->>R: DEL product:42
    R-->>B: 0
    A->>R: SET product:42 = v7 EX 120
    Note over A,R: Stale data is repopulated after invalidation
```

Key implications:

1. **`DEL` after commit is a reasonable default choice**, not proof that the system achieved linearizability.
2. TTL bounds the lifetime of **each cache write** when properly configured, but does not by itself stop an old request from repopulating data after commit.
3. Reads from a **lagging database replica** can reproduce this scenario even if started after the primary commit.
4. If reading stale versions is disallowed, version constraints are needed or caching must be bypassed for those operations.

This is why systems with frequent writes, hot keys, or multi-tier caches must choose an explicit consistency contract upfront.

## 6. Why Not Directly Update the Cache After Every DB Write?

Suppose two concurrent requests edit the same record. The DB sequentially commits version 8 and then version 9; however, the `SET` requests to Redis can arrive in reverse order:

```text
Writer A: DB commit v8 ----- network wait ---------- Redis SET v8
Writer B:           DB commit v9 -- Redis SET v9

End state: DB = v9; Redis = v8
```

`SET` on the same key is atomic, yet Redis does not know that version 8 is already behind version 9 in the DB. If updating directly, there must be a rule **to write only when the new version is not lower than the stored version**, and missing/expired key states must be handled. An empty Redis key does not prove the DB is at version 0.

| Strategy | Pros | Cons |
|---|---|---|
| DB commit → `DEL` cache | Simple; cache reloads from source | Stale window before delete and repopulation race |
| DB commit → `SET` new value | Next read hits if updated accurately | Two writers can `SET` out of order; does not cleanly handle deletes or multi-key updates |
| `DEL` cache → DB commit | Easy to write, causes misses while DB is unchanged | Readers can repopulate stale data before commit |
| Cache write → DB commit | Appears to lower read latency | Can expose uncommitted data; rollbacks leave cache wrong |
| Write-through / write-behind | Useful when **one write coordinator** owns proper semantics | Increases durability, ordering, and error-handling complexity; not automatically a DB + Redis transaction |

Only choose direct cache updates when the data and required consistency allow it, or when strict version/CAS mechanisms exist. For caches of typical SQL records, **post-commit invalidation** is usually easier to reason about.

## 7. The Most Important Rule: Invalidation Must Be Tied to Commit

In Java code, `@Transactional` does not make Redis operations part of the SQL transaction. If Redis is called before the SQL transaction commits, another request can read the old DB version and repopulate the cache.

Example **to avoid**:

```java
@Transactional
public void changePrice(long id, long newPriceCents) {
    productRepository.updatePrice(id, newPriceCents);
    redisTemplate.delete("product:" + id); // SQL transaction may NOT have COMMITTED yet
} // COMMIT only happens when the transactional invocation finishes cleanly
```

Depending on invocation through a Spring proxy, the transaction interceptor commits **after the method body completes**. Therefore `delete()` inside the method runs before commit. Commit failures or rolled-back transactions can also cause unintended cache misses.

### 7.1. Spring Example Emitting an Event After Commit

This is a basic example for systems **accepting eventual consistency and TTL fallback**:

```java
// Illustrative Java (imports, constructors, and repository omitted).
record ProductChanged(long productId) {}

@Service
class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void changePrice(long id, long newPriceCents) {
        repository.updatePrice(id, newPriceCents);
        publisher.publishEvent(new ProductChanged(id));
    }
}

@Component
class ProductCacheInvalidator {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        redis.delete("product:" + event.productId());
    }
}
```

`@TransactionalEventListener(AFTER_COMMIT)` only triggers when the corresponding transaction commits successfully; if no transaction is active, the listener does not run by default unless `fallbackExecution` is configured. Actual behavior must be verified against the application's Spring proxy, event publisher, and listener setup.

**Critical limitation:** the event here lives only in process memory. If the process crashes immediately after DB commit or Redis is unreachable, the deletion can be **permanently lost**. Catching the exception and logging does not guarantee the delete will re-run. If failure recovery is required, use a **transactional outbox or CDC**, covered next.

### 7.2. When the API Needs Read-Your-Writes

After an update, the API can return the exact version/position committed by the database. Subsequent reads from the same user can:

- Read directly from the database primary for a short interval or until the minimum version is observed.
- Pass `minVersion` (e.g. `8`) with the read request; return cache only if `cached.version >= minVersion`, otherwise read from source.
- Avoid reading from a lagging database replica when read-after-write is required.

However, achieving read-your-writes for one client does not mean all other clients immediately see the new value, and if strong reads are required, falling back on cache misses to a stale replica is still insufficient.

## 8. Failure Analysis Table: Which Operations Completed?

| Scenario | Database | Redis | Consequence | Handling |
|---|---|---|---|---|
| SQL rollback | Keeps v7 | Not deleted if using `AFTER_COMMIT` | Source data remains accurate | Do not emit invalidation for failed transaction |
| Commit v8, `DEL` succeeds | v8 | Key deleted | Next read misses and can fetch v8 | Still watch for stale read-fill and replica lag |
| Commit v8, Redis times out before delete | v8 | May still hold v7 | Stale until TTL or reprocessing | Durable outbox/retry, emit alert metrics |
| Redis times out **after** deleting | v8 | Key may already be deleted | `DEL` result uncertain to client | Safe to retry `DEL` by key since operation is idempotent |
| Process crashes after commit, before sending `DEL` | v8 | May still hold v7 | No in-request worker left to repair | Record event in outbox inside the same transaction |
| Client retries write after timeout | v8 may already be committed | Depends on invalidation milestone | Risk of applying business mutation twice | Idempotency key, optimistic lock, outcome-aware retries |
| Redis failover after delete | v8 | Delete may not have reached replica due to async replication | Old key can reappear | TTL, event replay, version fence; never treat `DEL` ACK as absolute durability |
| DB replica lag during refill | Primary v8, replica v7 | Cache can be set to v7 | Prolonged staleness despite proper delete order | Refill from sufficiently fresh source or check version/LSN |

**Separate business outcome from cache outcome:** a succeeded DB commit with a Redis failure is a **succeeded DB update with an incomplete invalidation state**. Never declare "transaction failed" and retry the entire DB write if there is any risk of incrementing a balance/counter or creating a duplicate order.

If cached data is too sensitive to serve stale when Redis is unstable, provide a **cache bypass** path or temporarily reject reads requiring the latest data rather than silently serving stale cache.

## 9. Measures to Reduce the Stale Window and Their True Limits

### 9.1. Mandatory TTL and Reasonable Lifetimes

At fill time:

```bash
# Illustrative only on test Redis; production must use verified data.
redis-cli -p 6380 SET 'product:42' \
  '{"price_cents":100000,"version":7}' EX 120
redis-cli -p 6380 TTL 'product:42'
redis-cli -p 6380 DEL 'product:42'
redis-cli -p 6380 GET 'product:42'
```

Always attach a TTL on cache fill, such as `SET key value EX seconds` or `PX milliseconds`. Calling `SET` normally clears the previous TTL unless a new expiration is specified, so a refresh omitting `EX` can accidentally create an immortal key.

TTL is a **safety net when invalidation fails** and limits the lifetime of a written cache value. TTL does **not** guarantee data is never older than a threshold measured from commit across all race sequences: requests holding older snapshots or reading lagging replicas can re-set stale copies after the prior TTL expires. If strict bounds are required, you must measure/control source data lag and block stale fills via versions.

An overly short TTL increases cache misses and DB load; an overly long TTL widens the stale data window when invalidation stops working. Frequently updated data usually needs event-driven invalidation + TTL rather than relying on TTL alone.

### 9.2. Delayed Double Delete: Reduces Probability Without Guaranteeing Correctness

This pattern is commonly described as:

```text
DEL cache
UPDATE database + COMMIT
wait a short workload-specific interval
DEL cache again
```

The second delete targets stale keys that readers may have repopulated while the update transaction was running. However:

- No fixed `sleep` duration works for every transaction, GC pause, network delay, and DB replica lag.
- A long-paused reader can still `SET` the stale copy **after** the second delete.
- If the second delete relies on an in-process timer, a crash can prevent it from running.
- Increases deletes, cache misses, and complicates failure observation; without measurable bounds, it cannot be called a consistency guarantee.

Prefer **DB commit → invalidation with durable retry**, combined with TTL and versioning when needed, instead of relying on delays as the primary solution.

### 9.3. Per-Key Locking or Singleflight on Cache Miss

Singleflight prevents multiple concurrent misses for the same key from issuing more than one DB read. A Redis lock can help coordinate refills across application instances; however, a cache-side lock **does not automatically lock DB write transactions**. If write paths do not participate in the same protocol and hold locks across the right boundaries, readers can still populate old versions.

When using Redis locks, you must have a lease duration, an ownership token, and token-checked unlocking (to avoid deleting a new owner's lock). For strict DB write guarantees, **fencing tokens / source-level version control** are needed rather than relying purely on Redis lock durations.

### 9.4. Separate Data That Must Always Be Fresh from Cache

Display prices can tolerate a few seconds of eventual consistency depending on the business. However, **prices used to charge orders, balances during debits, quotas, or transaction settlement states** must be re-validated from the primary source with proper transactional controls. Do not pass cached state into billing steps as if it were locked DB data.

## 10. Transactional Outbox: Never Losing Invalidation Requests

A standard solution when DB commits and Redis commands occur across two distinct systems:

1. In the **same SQL transaction**, update the business table and insert an event row into an **outbox** table.
2. After commit, a publisher/CDC connector reads the outbox and sends `ProductChanged` to a durable processing channel.
3. A consumer receives the event, deletes the corresponding Redis key or processes by version, and only then acknowledges completion.
4. If the consumer crashes, the system replays; therefore, handlers must be idempotent and tolerate duplicate/out-of-order events.

```mermaid
sequenceDiagram
    autonumber
    participant W as Update API
    participant D as SQL Database
    participant O as Outbox publisher
    participant Q as Durable queue / CDC
    participant I as Invalidation worker
    participant R as Redis
    W->>D: BEGIN
    W->>D: UPDATE products v8
    W->>D: INSERT outbox(ProductChanged, v8)
    W->>D: COMMIT
    D-->>W: Success
    O->>D: Read committed outbox changes
    O->>Q: Send ProductChanged(id=42, v8)
    Q->>I: Deliver event
    I->>R: DEL product:42
    R-->>I: OK
    I->>Q: ACK event
```

Tying the outbox event to the DB transaction eliminates the case where **the DB commits and the process crashes before creating any record that invalidation is needed**. Still, the outbox only records that invalidation **must be performed**; it does not turn DB + Redis into a single atomic transaction. While the publisher/consumer lags, Redis can still serve stale data.

### 10.1. SQL Example in PostgreSQL

```sql
-- Illustrative schema; choose data types per actual project.
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    price_cents BIGINT NOT NULL CHECK (price_cents >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE cache_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

BEGIN;

-- Example request only accepts update when current version is 7.
UPDATE products
SET price_cents = 120000, version = version + 1
WHERE id = 42 AND version = 7
RETURNING version;

-- ONLY continue if UPDATE returned exactly one row, new version = 8.
INSERT INTO cache_outbox (
    event_id, aggregate_type, aggregate_id, aggregate_version, event_type
) VALUES (
    '80ae6ec6-0b45-4ce2-a7cc-5a90b1037251',
    'product', 42, 8, 'ProductChanged'
);

COMMIT;
```

If `UPDATE` returns **0 rows**, the application must roll back and return a conflict (or decide to retry on the new version per business rules). Combining `version = version + 1` with `WHERE version = ?` prevents **database lost updates** between two writers. This is a separate layer of guarantee from Redis invalidation.

`published_at` is only an example for an outbox poller. If using Debezium to read the commit log, publication marking and retention must fit the pipeline; avoid updating/deleting rows in ways that break replay or offset recovery.

### 10.2. Java Code Illustrating Transaction + Outbox

```java
// Spring-like pseudo-Java: repository and exception defined by project.
@Transactional
public Product changePrice(long id, long expectedVersion, long newPriceCents) {
    int count = productRepository.updatePriceIfVersionMatches(
        id, expectedVersion, newPriceCents
    );
    if (count != 1) {
        throw new OptimisticLockConflictException(id);
    }

    outboxRepository.insert(new CacheInvalidationEvent(
        UUID.randomUUID(),
        "product",
        id,
        expectedVersion + 1,
        "ProductChanged"
    ));

    return productRepository.findById(id);
}
```

**Mandatory requirement:** `productRepository` and `outboxRepository` must write to the **same Spring-managed transaction resource**. If each repository uses an independent database/connection manager, `@Transactional` alone is **not enough** to guarantee the two rows commit together.

### 10.3. Relaying Events via Polling or CDC

Two common options:

- **Outbox polling:** fetch batches of unprocessed events by timestamp/ID using appropriate leases or `FOR UPDATE SKIP LOCKED` to keep multiple workers from stepping on each other; publish to the queue and mark completion. Analyze the failure window between "sent" and "marked": events can be sent **more than once**, so consumers must be idempotent.
- **CDC from transaction log:** Debezium or a similar tool reads committed changes; an **Outbox Event Router** can turn outbox rows into events. Configure retention, offsets, backfill, schemas, and partition routing keys.

When publishing to Kafka or partitioned queues, use `aggregate_id` as the partition key to preserve per-entity ordering. However, **delivery** order and **completion** order can differ under worker retries or parallelism; a stronger solution includes a **monotonic version** in the event.

### 10.4. Consumers Must Process At-Least-Once

```text
onEvent(ProductChanged event):
    try:
        redis.DEL("product:" + event.productId)   // repeating is still safe
        ack(event)
    catch transientError:
        retryWithBackoff(event)
        // Not ACKed yet; event remains available for redelivery.
```

If a consumer runs `DEL` successfully and loses connection before ACK, the event may run again and `DEL` returns `0`: still successful. A late-running event can also delete a newer cache entry and cause an extra miss; this is usually acceptable in cache-aside, though it **does not fully resolve the race of a reader writing v7 after deletion**. Consumers receiving multiple versioned events should track lag/backlog and block stale copies from being repopulated.

For dead-letter queues (DLQs), do not treat "sent to DLQ" as invalidated. You need a DLQ replay runbook, outbox lag monitoring, and operational permissions to fix failures.

## 11. Version Control to Block Stale Cache Fills

To strongly curb the scenario where A reads v7 and writes it to Redis after B has already announced DB v8, a **version fence** can be used in Redis. Idea:

1. Every DB record has a monotonically increasing `version` on each mutation.
2. Invalidation events carry the committed version, e.g. `ProductChanged(id=42, version=8)`.
3. Redis stores `fence` as the **minimum known valid version** for that entity.
4. When populating the cache, an **atomic** Redis operation compares the DB-read version against the fence and any cached data version; it writes only if the version does not regress.

Note: versions must be issued **by the data source** at commit time; do not use application clock timestamps to guess ordering.

### 11.1. Two Keys in the Same Slot

```text
product:{42}:data   -> Hash(version, payload), TTL 120 seconds
product:{42}:fence  -> String(version), independently managed TTL
```

The hash tag `{42}` places both keys in the **same hash slot** in Redis Cluster, a requirement if a Lua script accesses both keys. The fence is not business data; it is metadata blocking stale cache-fill flows.

### 11.2. Script When a New-Version Event Reaches Redis

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = new version committed in DB
-- ARGV[2] = fence TTL in milliseconds
local eventVersion = tonumber(ARGV[1])
local fenceVersion = tonumber(redis.call("GET", KEYS[2]) or "-1")

if eventVersion > fenceVersion then
    redis.call("SET", KEYS[2], ARGV[1], "PX", ARGV[2])
end

local cachedVersion = tonumber(
    redis.call("HGET", KEYS[1], "version") or "-1"
)
if cachedVersion < eventVersion then
    redis.call("DEL", KEYS[1])
end
return 1
```

If event v9 arrives before event v8, fence v9 will not roll back to v8. The script only deletes the cache if the cached version is **lower than** the event version; a late-arriving old event does not delete newer data.

### 11.3. Script When a Reader Wants to Fill Data

The reader must fetch the DB row **along with its version** before invoking the script:

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = version fetched from DB
-- ARGV[2] = serialized payload
-- ARGV[3] = cache TTL, milliseconds
local loadedVersion = tonumber(ARGV[1])
local fenceVersion = tonumber(redis.call("GET", KEYS[2]) or "-1")
local cachedVersion = tonumber(
    redis.call("HGET", KEYS[1], "version") or "-1"
)

if loadedVersion < fenceVersion or loadedVersion < cachedVersion then
    return 0 -- Drop stale cache fill.
end

redis.call(
    "HSET", KEYS[1],
    "version", ARGV[1],
    "payload", ARGV[2]
)
redis.call("PEXPIRE", KEYS[1], ARGV[3])
return 1
```

Once event v8 has been processed, an older reader still holding v7 is rejected: `7 < fence(8)`. If reader C already loaded v9, a trailing reader B with v8 also cannot overwrite v9 because `8 < cachedVersion(9)`.

**Limitations that must be explicitly stated when using this technique:**

- It only blocks stale fills **after Redis has received the corresponding fence**; between DB commit and event delivery, stale data can still be served.
- If the fence TTL expires too early, Redis is flushed/loses data, or failover loses the fence bump, guarantees weaken. Fence TTL must exceed all valid in-flight readers plus expected processing/replay latency; if a finite bound cannot be set, you need a **more durable fence or DB version checks before serving**.
- Lua scripts are atomic within a Redis node/slot, **not** synchronized with DB transactions. Source data read from lagging replicas still needs a read-consistency policy.
- Do not infer linearizability just because a version fence exists; that requires a stronger protocol, typically direct source reads or unified locking/serialization for both reads and writes.
- Scripts must be tested for version overflow/types, TTLs, key counts, and ACLs; avoid long `EVAL` calls or multi-key cross-slot operations.

Complexity increases significantly, so deploy this only when stale-fill bugs have real impact and simpler approaches fail to meet the SLO.

## 12. Common Extensions Where Invalidation Falls Short

### 12.1. One DB Change Affects Multiple Cache Keys

Changing the price of `product:42` may affect:

```text
product:42
category:7:products
search:keyword:phone:page:1
promotion:summer:product:42
homepage:featured
```

`DEL product:42` does not automatically refresh cached category pages or search results. You need a **dependency map**: which mutations invalidate which aggregate entities; if key permutations are vast or hard to enumerate, consider version/generation-keyed result caches, short TTLs, avoiding aggregate caching, or emitting events so each view invalidates itself.

Never use `KEYS *pattern*` in production for bulk deletion: scanning the entire keyspace synchronously can block Redis. If auditing is needed, use `SCAN` in controlled batches; note that **`SCAN` does not provide an atomic snapshot**, so it is insufficient for a hard-guarantee invalidation protocol. Designing keys/versions properly upfront is better than "wildcard deletes" at write time.

### 12.2. Multi-Layer Caching

Java applications may use Caffeine/L1 cache, Redis/L2, CDNs, and browser caches. Deleting Redis **does not automatically evict** copies in Caffeine or CDNs. `ProductChanged(version=8)` events may need to reach every tier; each tier has its own TTL and retry characteristics. If a tier relies solely on Pub/Sub, which can drop events, verify cache recovery plans when listeners disconnect.

### 12.3. Negative Caching, INSERT, and DELETE

Sometimes Redis caches "not found" to cut DB queries. After `INSERT product:42` succeeds, the corresponding **negative cache** must be invalidated, or requests keep returning 404 until TTL expiry. After `DELETE`ing a DB row, a lingering positive cache entry creates a "ghost record."

Do not use the same `null` value to represent both "cache miss" and "record absent from DB" without distinguishing states; if using a negative-cache sentinel, set a short TTL and handle invalidation on creation.

### 12.4. Replication and Redis Cluster

Redis replicas typically sync asynchronously; if the application reads from Redis replicas or failover happens during invalidation, stale keys can be observed. `WAIT` reduces the likelihood of replicas missing a change, but **does not** make Redis strongly consistent, let alone make DB and Redis one transaction.

In Redis Cluster, ensure keys compared by Lua share the same hash slot. If using Streams to transport invalidations, design appropriate durability/retention/ACKs: Redis Streams can provide a retained queue, yet **do not automatically bind transactionally** to a SQL commit when a writer simply runs `XADD` after commit.

## 13. Observability, SLAs, and Runbooks When Invalidation Fails

To know whether the mechanism actually works, measure:

| Metric | Meaning | Alert/investigation pattern |
|---|---|---|
| `db_commit_to_invalidate_ms` p50/p95/p99 | Latency from DB commit milestone to Redis delete/fence update | Lag rising abnormally against target stale window |
| Failed invalidations | Network errors, Redis timeouts, ACLs, failovers, dead workers | Commits occurring without retries or missing events |
| Outbox backlog and oldest event age | Health of unprocessed pipeline | Stalled worker, CDC lag, poison message |
| Dropped cache fills due to low version | Detects read-fill races | Spikes during heavy write traffic / DB replica lag |
| Cache hit/miss, DB QPS, API p95/p99 | Performance trade-off of invalidation | Stampedes or DB overload when many keys are deleted |
| Sampled comparison of `cached.version` vs `db.version` | Detects real staleness | Divergence on specific/hot keys, duration of drift |
| Missing/incorrect TTLs and key count | Detects entries not auto-expiring | Cache write path missing `EX` |

Example target: *"95% of invalidations complete within 500 ms of commit, 99.9% within 5 seconds; all backlogged events must be replayed; caches have a max TTL of 120 seconds."* This is a **design target to measure**, not an automatic guarantee from Redis or an outbox. If the requirement is "never return stale reads after commit," you must change the read architecture; an eventual-consistency SLO cannot meet that requirement.

### Incident Response Procedure

1. Identify which version the source holds, which version the cache holds, and the latest commit timestamp. Prioritize DB correctness.
2. Inspect cache delete errors, listener logs, outbox backlog, CDC offsets, TTLs, and Redis networking. Separate stale cache hits from the DB replica itself lagging.
3. If the invalidation processor stalled, trigger worker retries/replays by event ID and version; bypass caches for business paths needing fresh data.
4. Never run `FLUSHALL` in production to fix one stale key. Perform scoped invalidation or bump the affected namespace generation per the runbook.
5. After recovery, measure actual divergence duration and add tests reproducing the specific race/failure.

## 14. Practice: Reproducing Race Conditions in a Test Environment

You can build two read/write threads using a Java test harness or integration tests. Use dedicated test database and Redis instances to control ordering. Do not rely on `Thread.sleep()` to **guarantee** ordering: use `CountDownLatch` or barriers in tests.

### Scenario A — `DEL` Before Commit Causes Stale Cache

Initialize `products(42, price=100000, version=7)`; Redis holds `product:42=v7`.

1. Writer A executes `DEL product:42` and then **pauses** before commit.
2. Reader B gets a cache miss, reads DB v7, and executes `SET product:42=v7 EX 120`.
3. Resume Writer A to commit DB v8.
4. Reader C reads Redis and observes v7. The test must fail if the implementation claims to always return fresh data after commit.

### Scenario B — DB Commit Then `DEL`, Late Reader Fill

1. Redis is empty; Reader A queries the DB and receives v7, blocked by a barrier **before** `SET`.
2. Writer B commits v8 and runs `DEL product:42`.
3. Release the barrier for Reader A to `SET v7`.
4. Reader C inspects Redis. With naive cache-aside, observing v7 proves **the race still exists**.
5. Enable **version fencing** and repeat: ensure the v8 event is processed before releasing the barrier; the v7 cache fill must be rejected.

### Scenario C — SQL Commit Succeeds, Redis Fails

1. Writer B commits DB v8 and records the outbox event in the same transaction.
2. Temporarily sever Redis networking; the consumer cannot delete and **does not ACK**.
3. Restore connectivity; the consumer retries and Redis deletes the key or sets fence v8.
4. Cross-check outbox/event IDs, final version, and retry count. If the producer uses in-memory events without an outbox, simulate a process crash right after commit to demonstrate event loss.

### Scenario D — Out-of-Order Event Delivery

1. DB has v9; Redis already processed invalidation v9.
2. Replay event v8 after v9.
3. Verify the fence does not regress to v8 and v9 cache is not overwritten by v8.
4. Intentionally let a v7 reader arrive late; verify the compare-version guard rejects the write.

### Scenario E — Refreshing from a Lagging DB Replica

1. Primary commits v8; Redis deleted v7.
2. Configure the refill path to read a SQL replica still returning v7.
3. Check the risk of repopulating v7; if the read path needs at least v8, it must route to primary, wait for replica catch-up, or reject the cache fill.

A valid test must record **event ordering**, DB version, cache version, `DEL`/Lua results, TTL duration, retry count, and final reader output. Under load testing, do not rely solely on successful HTTP counts: stale reads can still return HTTP 200.

## 15. Decision Matrix by Data Category

| Data | Recommended strategy | Rationale |
|---|---|---|
| Product pages, rarely changing profiles | DB commit → invalidate, moderate TTL, lag monitoring | Simple; eventual consistency is acceptable with clear policies |
| High-traffic display price cache | Post-commit invalidate + outbox/CDC + TTL; consider version fence for hot keys | Reduces lost events and stale fills under concurrent writes |
| Price confirmed at checkout | Read/lock or verify version from DB inside payment transaction | Never use cache as the source deciding payable amounts |
| Balances and transaction limits | Atomic operations / transactions at system of record, DB verification | Requires stronger guarantees than cache-aside eventual consistency |
| Search results / multi-entity aggregations | Dependency-based invalidation or namespace generations, measured TTL | One mutation can affect numerous derived results |
| Access-control sessions/permissions | Dedicated revocation policy, TTL, versioning, or source reads as needed | Stale permissions can create access security risks |
| Negative cache for non-existent IDs | Short TTL, invalidate after INSERT | Avoids false 404s after a record is created |

Answer three questions before implementing: **Who is the source of truth? What is the maximum acceptable staleness? If Redis or the event pipeline stalls right at commit, how must the system react?** Those answers determine whether TTL + `DEL` suffices or if outbox/versioning/bypass is required.

## 16. Implementation Checklist

- [ ] Database is the source of truth; required consistency levels are documented per API.
- [ ] Every write path identifies affected keys/cache dependencies, including INSERT, UPDATE, DELETE, and negative caches.
- [ ] No invalidations are emitted before commit; `@Transactional` is not treated as covering Redis.
- [ ] Handling is designed for DB commit succeeding while Redis is unavailable; commit outcomes are separated from cache outcomes.
- [ ] All cache fills set TTLs; if stale fills must be blocked, versioning, fencing, or stronger source reads are implemented.
- [ ] Outbox events (if any) are written in the **same SQL transaction**; consumers retry idempotently with DLQ/replay.
- [ ] Duplicate and out-of-order events are handled; networks/queues are not assumed to guarantee end-to-end "exactly once."
- [ ] In Redis Cluster, keys sharing Lua scripts live in the same hash slot and are tested with a Cluster-aware client.
- [ ] Tested read-fill races, SQL rollbacks, post-commit Redis timeouts, producer/consumer crashes, failovers, and DB replica lag.
- [ ] Metrics exist for `commit → invalidate`, outbox age, Redis errors, stale version sampling, and emergency cache bypass.

## 17. Self-Check Questions

1. A service calls `DEL` before SQL `UPDATE`. Write an interleaving sequence that leaves Redis holding stale data **after** SQL commits successfully.
2. Why is DB commit then `DEL` a better default, and which reader can still repopulate stale data?
3. What problem does `@TransactionalEventListener(AFTER_COMMIT)` solve? Why can invalidation still be lost on process crash?
4. Why does calling `XADD` on a Redis Stream inside a SQL transaction not turn the two systems into a single atomic commit?
5. With an outbox, if failure happens **after** the consumer runs `DEL` but **before** ACK, what can happen? Why is `DEL` safe to retry?
6. Two writers sequentially commit version 8 and then version 9, yet Redis `SET`s arrive in order v9 then v8. Which version must be used to prevent cache regression?
7. Why is delayed double delete insufficient to prove the cache can never be stale?
8. If a payment API needs the latest price, should it read `price_cents` from a product cache with a 120-second TTL? Design source verification.

## References

- [Redis — Cache-aside pattern](https://redis.io/docs/latest/develop/use-cases/cache-aside/)
- [Redis — SET, EX/PX options, and TTL](https://redis.io/docs/latest/commands/set/)
- [Redis — DEL and key deletion semantics](https://redis.io/docs/latest/commands/del/)
- [Redis — Transactions, MULTI/EXEC, and rollback limitations](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Replication, WAIT, and asynchrony](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — Keyspace notifications and Pub/Sub limitations](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Spring Framework — Transaction-bound events, AFTER_COMMIT](https://docs.spring.io/spring-framework/reference/7.0/data-access/transaction/event.html)
- [Debezium — Transactional outbox and Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
