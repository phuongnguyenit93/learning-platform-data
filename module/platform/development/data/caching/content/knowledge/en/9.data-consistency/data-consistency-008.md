# Using Tombstones to Prevent Deleted Data from Reappearing

> **Chapter:** Data Consistency  
> **Module:** `DATA_CACHING`

## 1. Deleting at the Source Then Deleting the Cache: Why Does Data Still Reappear?

A product API uses a database as the **authoritative source**, Redis as a shared cache, and Caffeine as a local cache inside each Spring Boot instance. Product `P42` previously existed at version `v7`. An admin deletes the product, and the database confirms deletion at version `v8`. Milliseconds later, another request still returns `P42` as if the product existed.

A common scenario:

```text
T1  Request A: Redis miss; starts reading DB/replica and gets P42 v7
T2  Request B: DELETE P42; DB commits deleted state at v8
T3  Request B: Redis DEL cache key P42 succeeds
T4  Request A: finishes slowly, writes P42 v7 back into Redis
T5  Request C: Redis hit v7 → deleted product reappears
```

This is **resurrection (reappearance of deleted data)**. It can occur even when `DEL` succeeded: an older in-flight task finishes late and **repopulates the deleted value**. Similar scenarios happen when a v7 update event is processed after a v8 delete event, a read replica lags, or a Caffeine JVM misses invalidation.

A **tombstone** is a state record indicating **the object was deleted at a specific version**, instead of merely letting the key disappear. The tombstone lets the system recognize an older load/update and refuse to restore pre-deletion data.

In the **DATA_CACHING** module, the goal is reducing latency and origin load while controlling correctness, freshness, and capacity via cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache. Tombstones are a tool for **deletion consistency**; they do not replace TTL policies, capacity management, authorization, or source transactions.

### Learning Objectives

After this lesson, you can:

1. Explain why **cache miss**, **negative cache**, and **tombstone** carry different meanings.
2. Describe races among deletes, loaders, out-of-order events, and replica lag that cause resurrection.
3. Build a `LIVE(version)` / `DELETED(version)` state model with **monotonically increasing versions**.
4. Use **atomic compare-and-write** to reject an update older than a tombstone.
5. Choose tombstone retention/TTL based on maximum delay, while recognizing TTL's limits.
6. Apply the model with Redis, Caffeine, and Spring Cache; inspect the full multi-instance read path.
7. Measure and test resilience against deleted data reappearing even under failure cases.

## 2. Definition: A Tombstone Is More Than a Deleted Key

A tombstone typically stores **identifier, deleted status, version or logical operation order**, and synchronization metadata. It can exist in several places with different roles:

| Storage location | Role of tombstone | Considerations |
| --- | --- | --- |
| **Source database / deletion registry** | Durably records deletion state or event, preserving aggregate version order | On hard-delete of rows, must retain a way to verify versions or deletion history |
| **Redis / shared cache** | Prevents old values from being written back while tombstone persists and writers obey version guards | Keys can expire via TTL or be evicted, losing the stale-write barrier |
| **Per-JVM Caffeine L1** | Tells the instance the key is deleted, avoiding serving stale local copies | A tombstone in JVM A does not automatically reach JVM B |
| **Outbox / event stream** | Propagates deletion events, supports retries/replays after failure | Event arrival order does not necessarily match commit order |

A tombstone is **not the deleted product's content**. A lean design stores only state and version, avoiding retaining payloads with personal or secret data after deletion. Data-erasure obligations under security/compliance policies must still be fulfilled across sources, replicas, snapshots, backups, logs, and other systems; a tombstone alone does not prove sensitive data has been physically purged everywhere.

### 2.1. Three States to Distinguish

| Cache read state | Meaning | Normal read behavior |
| --- | --- | --- |
| `LIVE(v7, payload)` | Cache holds an active record at known version | Return payload if version and freshness contract allow |
| `DELETED(v8)` | Cache knows the object was deleted at version v8 | Never return old payload; typically maps to 404/410 per API contract |
| `ABSENT` | Cache stores nothing for the key | **Unknown** whether object never existed, was deleted, or was evicted; must consult source/loader |

Here is the core difference: **`ABSENT` carries no ordering info**. After `DEL product:P42`, the cache does not know whether an incoming `v7` write predates or postdates the deletion. Meanwhile `DELETED(v8)` can reject `LIVE(v7)`.

### 2.2. How Tombstones Differ from Negative Caching

**Negative caching** typically caches "not found" briefly to avoid repeatedly querying missing keys. It might store only `NOT_FOUND` and a TTL, with no version identifying **a committed deletion operation**.

A **versioned tombstone** expresses "object `P42` was deleted at `v8`; do not let a `v7` update restore it." It serves both as a read result (non-existent) and as an **ordering barrier**.

A negative cache carrying versions and conditional write rules can perform the tombstone role. What matters is not the name, but **the version source, ordering comparison, and keeping the deletion marker long enough**.

## 3. Why `DEL` or TTL Alone Is Insufficient

Suppose the app implements cache-aside:

```text
read(id):
    cached = redis.GET(id)
    if cached exists:
        return cached

    value = database.read(id)
    redis.SET(id, value, EX=60)
    return value

delete(id):
    database.delete(id)
    redis.DEL(id)
```

This code lacks two guarantees:

1. **Operation order:** a loader can start before delete, then `SET` after `DEL`.
2. **Read source:** a database read replica can still see the old row even after primary committed the delete.

A 60-second TTL limits how long a bad cached entry lives under some conditions, yet does not **prevent resurrection**. If loaders keep reading stale data and refilling, the discrepancy can repeat. TTL also does not promise convergence time if replicas or event queues lag.

### 3.1. Failure from Out-of-Order Update Events

```mermaid
sequenceDiagram
    participant DB as Source database
    participant Q as Event consumer
    participant R as Redis
    DB-->>Q: UPDATE P42 v7 (delayed event)
    DB-->>Q: DELETE P42 v8 (arrives first)
    Q->>R: DEL P42 due to DELETE v8
    Note over R: No version v8 marker remains
    Q->>R: SET P42 v7 due to late UPDATE
    Note over R: P42 v7 reappears
```

Here the fault isn't in Redis: the consumer relied on **arrival order** instead of **commit order**. The fix is letting the old update hit the `v8` tombstone and get blocked by the version check.

## 4. Versioned State Model: LIVE and DELETED

Design each aggregate with a **monotonically increasing generation/version** managed by the authoritative source:

```text
P42 v6: LIVE     (price 90,000)
P42 v7: LIVE     (price 100,000)
P42 v8: DELETED  (tombstone; no product payload)
P42 v9: LIVE     (only if business explicitly permits recreation)
```

**Cache acceptance rules:**

1. If `incoming.version < stored.version` → **ignore** the late operation.
2. If `incoming.version > stored.version` → accept the new state per contract, including deletion or intentional recreation.
3. If `incoming.version = stored.version` → repeated operations must be idempotent; never let `LIVE` at the same version overwrite `DELETED`.
4. If cache is `ABSENT` → cache has no barrier; guarding against very old values requires a persisted tombstone or authoritative version check before accepting.

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> LIVE: Load existing record v7
    ABSENT --> DELETED: Receive tombstone v8
    LIVE --> LIVE: Update newer version
    LIVE --> DELETED: DELETE newer version
    DELETED --> DELETED: Receive old or duplicate event
    DELETED --> LIVE: Intentional recreate with newer version
    LIVE --> ABSENT: Eviction / expiration / unguarded delete
    DELETED --> ABSENT: Tombstone past retention / evicted
```

This model permits **recreation** when a genuinely new event arrives with `v9`. If business rules forbid reusing identifiers after deletion, enforce that at the authoritative source; do not rely on a cache tombstone that can expire.

### 4.1. Choosing the Right Version

Versions can be per-aggregate incrementing sequence numbers (e.g., `v7, v8`) or source-transaction generations. Requirements:

- Issue the version atomically with the business change or deletion record via transactions/concurrency control.
- **Never reset version to 1 when recreating the same ID** if old events may still circulate. That causes an **ABA bug**: the same ID returns to LIVE without distinguishing old generations.
- If events originate across services, establish a shared ordering rule **within the compared scope**; timestamps from different host clocks can skew.
- Store both state and version inside the cache payload; never inspect TTL alone.
- Define same-version tie-breaking explicitly: tombstone wins rather than letting a same-version LIVE restore data.

A genuinely reliable `sourceVersion` matters more than using a huge integer type. **Per-aggregate** versions usually suffice; not every system needs a global counter, provided all operations on the same key order cleanly.

## 5. Durable Deletion Flow: Database Tombstone and Transactional Outbox

An app merely calling `DB DELETE; Redis DEL` can lose deletion intent if the process crashes right after DB commit. **Transactional outbox** records the change and deletion message inside the **same source transaction**, so workers can keep propagating the tombstone after recovery.

### 5.1. Protecting Version Order in the Database

With **soft delete**, the row remains with a `deleted` flag and new version:

```sql
BEGIN;

-- Illustrates a PostgreSQL transaction in a test system.
UPDATE products
SET deleted = TRUE,
    version = version + 1,
    deleted_at = now()
WHERE product_id = 'P42' AND deleted = FALSE
RETURNING version;

-- Assuming the UPDATE above returns version = 8; insert outbox in same transaction.
INSERT INTO outbox_events (
    event_id, aggregate_id, aggregate_version,
    event_type, status
) VALUES (
    'evt-delete-P42-v8', 'P42', 8,
    'PRODUCT_DELETED', 'PENDING'
);

COMMIT;
```

This snippet is **conceptual**, not a production-ready SQL script to run verbatim in every case. Application logic must:

1. Emit the event only when the source change actually occurred and use the actually committed version.
2. Properly handle repeated deletes/idempotency, concurrency, and event ID uniqueness.
3. Never hardcode an assumed version `8` if SQL returned something else.
4. Filter `deleted = TRUE` rows out of normal read queries and return `not found` per contract.

If **hard delete** physically removes rows, keep version/deletion-event metadata in a **deletion registry** or appropriate history mechanism. Once a row vanishes completely, a lagging-replica loader can still read the old record, leaving no current version info to block resurrection if the cache tombstone is also gone.

### 5.2. Outbox Propagating Deletion Events

```mermaid
sequenceDiagram
    participant S as Write service
    participant DB as DB + Outbox
    participant W as Worker
    participant R as Redis
    participant A as Caffeine instance A
    participant B as Caffeine instance B
    S->>DB: Transaction: delete P42 v8 + outbox E8
    DB-->>S: COMMIT succeeded
    W->>DB: Read pending E8
    W->>R: Conditional write TOMBSTONE P42 v8
    R-->>W: Applied or newer version already exists
    W->>A: Invalidate / write L1 tombstone
    W->>B: Send event with version
    Note over A,B: Handle offline instances and replay
```

Outbox prevents **losing event-emission intent** if the write process crashes after commit. It **does not** combine DB and Redis into one atomic transaction; a delay can still occur before Redis receives the tombstone.

Consumers must tolerate **at-least-once** delivery:

- Events with the same `eventId` may arrive multiple times: repeated operations must be idempotent.
- UPDATE v7 arriving after DELETE v8: must be rejected for lower version.
- Worker may write Redis and crash before marking the event done: retries must remain safe.
- Offline Caffeine instances can miss Pub/Sub: durable replay, bounded TTL, or read-path version checks are needed.

**Do not treat outbox as proof every client already sees the deleted state.** Convergence measurement requires checking every read path capable of returning data.

## 6. Redis: Writing Tombstones and Blocking Stale Updates Atomically

Redis is a key/value store and does not inherently know a deletion committed in the DB. The app must send **versioned deletion messages**, and every cache-writing path must obey **one version-acceptance rule**.

An example structure for `product:P42` is a Redis Hash:

```text
Key: product:P42
HGETALL while live:
  version = 00000000000000000007
  state   = LIVE
  payload = {...}

HGETALL after deletion:
  version = 00000000000000000008
  state   = DELETED
  payload = <absent>
```

Keeping the `DELETED` state **at the exact key the loader wants to fill** simplifies contention control. If tombstones live in a separate key (`product:P42:deleted`), you need atomic two-key check/write logic or an authoritative generation; otherwise two requests can still race between `GET tombstone` and `SET payload`.

### 6.1. Write Rules Must Execute Atomically

Pseudocode:

```text
conditionalPut(key, incomingVersion, incomingState, incomingPayload):
    ATOMIC:
        existing = readStateAndVersion(key)
        if existing.version > incomingVersion:
            return IGNORED_STALE
        if existing.version == incomingVersion
            and existing.state == DELETED
            and incomingState == LIVE:
            return IGNORED_REINTRODUCTION
        write(key, incomingVersion, incomingState, incomingPayload)
        setTtlForState(key, incomingState)
        return APPLIED
```

Never split this into `HGET version` followed by `HSET payload` as **two separate commands**: another task can write a tombstone in between. A Redis Lua script or equivalent atomic primitive is appropriate.

### 6.2. Simple Lua Script Example

This snippet illustrates **one key in a single Redis instance**. Inputs:

- `KEYS[1]`: product Hash key.
- `ARGV[1]`: version as a **20-digit decimal string, zero-padded on the left** (e.g., `00000000000000000008`).
- `ARGV[2]`: `LIVE` or `DELETED`.
- `ARGV[3]`: serialized payload; ignored for `DELETED`.
- `ARGV[4]`: **positive TTL in milliseconds**, chosen by state policy.

```lua
local key = KEYS[1]
local incomingVersion = ARGV[1]
local incomingState = ARGV[2]
local payload = ARGV[3]
local ttlMs = tonumber(ARGV[4])

if not string.match(incomingVersion, '^%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d$')
    or (incomingState ~= 'LIVE' and incomingState ~= 'DELETED')
    or not ttlMs or ttlMs <= 0 then
    return redis.error_reply('invalid incoming envelope')
end

local storedVersion = redis.call('HGET', key, 'version')
local storedState = redis.call('HGET', key, 'state')

if storedVersion then
    if storedVersion > incomingVersion then
        return 'IGNORED_OLDER_VERSION'
    end
    if storedVersion == incomingVersion
        and storedState == 'DELETED'
        and incomingState ~= 'DELETED' then
        return 'IGNORED_TOMBSTONE_WINS'
    end
end

redis.call('HSET', key, 'version', incomingVersion, 'state', incomingState)
if incomingState == 'DELETED' then
    redis.call('HDEL', key, 'payload')
else
    redis.call('HSET', key, 'payload', payload)
end
redis.call('PEXPIRE', key, ttlMs)
return 'APPLIED'
```

**Why 20-digit zero padding?** In standard Redis Lua, large integers can lose precision when converted to numbers. Lexicographical comparison across **equal-length digit strings** preserves non-negative integer order within the protocol's bounds. All writers must share the same format, and versions must never reset to 0 upon ID recreation. In production, enforce strict version/protocol validation, handle migrations, and test against your target Redis/library versions.

Atomicity here covers only the Redis commands inside the script. **It is not atomic with DB commits.** Any writer bypassing the script (such as a raw `SET` from another service) can still overwrite the tombstone. Also, once the tombstone **expires via TTL or gets evicted**, the key returns to `ABSENT` and the script loses the reference version needed to reject a very late `v7`.

### 6.3. How Does the Read Path Handle Tombstones?

```text
readProduct(id):
    cached = redis.readEnvelope(id)

    if cached.state == DELETED:
        return NOT_FOUND    # Do not return payload; do not call normal loader

    if cached.state == LIVE:
        return cached.payload per freshness/consistency contract

    # Cache ABSENT; true state of object is unknown.
    source = authoritativeRepository.readWithDeletionVersion(id)
    if source.state == DELETED:
        redis.conditionalPut(id, source.version, DELETED, empty)
        return NOT_FOUND
    if source.state == LIVE:
        redis.conditionalPut(id, source.version, LIVE, source.payload)
        return source.payload
```

On the `ABSENT` path, the loader should fetch versions from an authoritative source or one meeting session/min-version rules. Reading from a lagging replica can return `LIVE v7` while the primary already committed `DELETED v8`; a retained tombstone blocks writing `v7`, yet the loader **must not return v7 directly to the caller** once `conditionalPut` is rejected. Re-read the valid state and respond per contract. This is easily overlooked even when Redis blocks the cache write.

### 6.4. Never Ignore `IGNORED_OLDER_VERSION`

Suppose the loader obtained `LIVE v7`, yet the script rejected it because Redis holds `DELETED v8`. The application must treat v7 as **unpublishable** under the known version contract; never do:

```text
if cacheWriteWasRejected:
    return loadedV7  # WRONG: response still resurrects deleted data
```

Instead, re-read the tombstone/version or use a fresh-enough source to decide on returning `NOT_FOUND`, with bounded retries and deadlines. Correctness of the **response** is just as important as correctness of cache storage.

## 7. Caffeine: L1 Tombstones and Synchronization Scope

Caffeine is a local cache inside **each JVM**. A `LoadingCache` coalesces loads for the same key in one instance, yet knows nothing about tombstones in Redis or other JVMs unless the app propagates that info.

Example cache value type:

```java
// Sketch: ProductView is an application domain type.
record CachedProduct(long version, boolean deleted, ProductView value) {}
```

Using `Cache<String, CachedProduct>`, per-key updates can be guarded via `asMap().compute`:

```java
void apply(Cache<String, CachedProduct> cache,
           String id, CachedProduct incoming) {
    cache.asMap().compute(id, (key, old) -> {
        if (old != null && old.version() > incoming.version()) {
            return old;  // Newer version exists.
        }
        if (old != null && old.version() == incoming.version()
            && old.deleted() && !incoming.deleted()) {
            return old;  // Tombstone wins on matching version.
        }
        return incoming;
    });
}
```

This is a **single-cache-instance implementation pattern**, not a distributed solution. The code assumes consistent versions and immutable cached objects. Caffeine can still **evict/expire tombstones** under general policies, removing the local barrier. Another instance may still hold `LIVE v7` in Caffeine even when Redis already has `DELETED v8`.

Options across multiple JVMs:

- Broadcast `DELETED v8` events to update/invalidate all L1s, with **replay** for offline instances if convergence is required.
- Set L1 TTL aligned with the freshness budget, without treating TTL as a strong consistency guarantee.
- Serve L1 hits only on endpoints tolerating convergence lag; for immediate-delete read paths, check trusted versions/generations or bypass L1.
- Once Caffeine evicts a tombstone, subsequent loaders must check the Redis tombstone or authoritative source before publishing LIVE entries.

**Conclusion:** a tombstone in Caffeine blocks stale writes only inside **the same JVM** while it remains present. A tombstone in Redis helps only for requests/loaders **that actually pass through Redis and obey the version guard**.

## 8. Spring Cache: `@CacheEvict` Does Not Automatically Create Tombstones

Spring Cache annotations are often written like this:

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView getProduct(String id) {
    return repository.loadView(id);
}

@CacheEvict(cacheNames = "products", key = "#id")
public void evictProduct(String id) {
    // Cache entry deleted via cache manager.
}
```

`@CacheEvict` **deletes the entry** through the cache abstraction—it does not automatically store `DELETED(version)`. If a loader already read `v7` and finishes after `@CacheEvict`, it can still cache `v7` again. Likewise, `@Cacheable` returning `null`/"not found" depends on provider behavior and does not inherently become a versioned tombstone.

To protect deletes with tombstones in a Spring app:

1. Define a `VersionedEnvelope` or equivalent carrying `version` and `state`.
2. Commit writes/deletes at the source under transactional contracts.
3. Emit outbox events with versions and replayable consumers.
4. Use a dedicated cache adapter performing **atomic conditional put**, instead of calling `Cache.put` and expecting automatic version checks.
5. Have read paths recognize tombstones and discard stale LIVE results rejected by the version guard.

Note that `@Transactional` governs DB transactions within configured bounds; it does not make Redis/Caffeine part of an atomic commit. Under standard Spring proxies, self-invocation bypasses `@Cacheable`/`@CacheEvict`, leading to unexpected behavior.

## 9. Tombstone TTL and Retention: How Long Is Safe?

Keeping tombstones **forever** eliminates one bug class yet consumes memory, especially under high deletion volume. Keeping them too briefly lets a delayed event or loader arrive **after the tombstone disappears**, resurrecting stale data.

### 9.1. Delay Budget to Calculate

If all delay sources have **guaranteed bounds**, retention must exceed the longest end-to-end duration an old operation could still write cache after delete commit, summing cumulative delays along the same execution path:

```text
T_retention > max_end_to_end_stale_write_delay + safety_margin

Execution paths to account for: in-flight loaders, replica lag,
event retries/replays, instance offline duration, and queue/network delays.
Sequential delays can add up.
```

This is a mental model, not a guarantee formula if inputs are averages or p99s. For instance, if a worker can sit offline **indefinitely**, no finite TTL can block every old event once the tombstone is cleaned up.

**When an upper bound cannot be proven**, you need a **durable** version/deletion registry checked before accepting stale writes, or longer tombstone retention with provably safe compaction/reconciliation. Never expire tombstones merely because "twice the product TTL has passed" if stale jobs/events can still run later.

### 9.2. Why Can Tombstones Also Be Evicted?

Redis `maxmemory-policy` and Caffeine `maximumSize`/`maximumWeight` can evict keys due to memory pressure, including tombstones with remaining TTL. If a huge recommendation dataset crowds out cache space, product tombstones can be ejected prematurely.

Mitigations:

- Separate durable deletion/version metadata from evictable caches if resurrection prevention is strict.
- Allocate a dedicated budget for tombstones and monitor churn; do not rely solely on TTL.
- In Redis, remember `maxmemory`/eviction policies apply instance-wide, not as automatic per-prefix quotas.
- Monitor expired/evicted tombstone counts and tombstone age at eviction.
- After a cache miss where a tombstone might have been evicted, query a trusted version source before writing LIVE.

**You cannot rely absolutely on a tombstone sitting inside an evictable cache to promise zero resurrection in every condition.** The ultimate safeguard must rely on ordering metadata that cannot silently vanish, with read/write paths enforcing it.

### 9.3. Staleness and Memory Cost of Tombstones

Suppose a system processes 1,000 deletes/second, each tombstone averages roughly 120 resident bytes including approximate overhead, and retention is 24 hours:

```text
Tombstone count ≈ 1,000 × 86,400 = 86,400,000
Resident bytes ≈ 86,400,000 × 120 = 10,368,000,000 bytes
              ≈ 10.37 GB (decimal, estimate only)
```

This example shows **retention and deletion rate drive capacity**, excluding replication, fragmentation, or other overheads. At this scale, using Redis as the sole tombstone store may be uneconomical; durable metadata in DB/LSM storage with caches as acceleration lookups may be necessary.

## 10. Tombstones and Recreating the Same Identifier

A deleted product might legitimately be recreated later. In that case:

```text
v7 = LIVE (old version)
v8 = DELETED
v9 = LIVE (intentional recreation)
```

**Right policy:** only `LIVE v9` may overwrite `DELETED v8`; `LIVE v7` must be rejected. If recreation resets version to 1, an old `DELETE v8` event can wrongly delete the new object, or caches cannot tell generations apart.

Two approaches:

- **Version monotonically increasing across ID lifetimes** at the source, never reset.
- **Separate generation/epoch:** each recreation gets a new generation, with updates ordered within that generation. Comparisons follow authoritative source rules, not naive timestamps.

For tenant-scoped IDs, keys should include full scope such as `tenantId + productId + generation` where appropriate. Never drop tenant from cache keys to cut cardinality; that risks cross-tenant data leaks.

## 11. Failure Handling and Consistency Guarantees

Tombstones do not equal system-wide linearizability. A window can exist between **DB delete commit** and **tombstone application in Redis and all L1s**. An instance still holding LIVE v7 can return old data in that gap.

| Business requirement | Suitable strategy | Notes |
| --- | --- | --- |
| Catalog allows deletion lag within defined SLO | Eventual consistency + versioned tombstones + outbox/replay + bounded TTL | Measure convergence across all tiers |
| User who just deleted must immediately stop seeing record | Read-your-deletes / minVersion after delete | Propagate deletion version; read path must not return older entries |
| No client after delete may ever see record | Read path with strong guarantee from authoritative source/generation | Pure cache hit proves nothing; must verify or bypass |
| Sensitive privacy data must disappear immediately | Never serve unverified copies; fail closed if unprovable | Purge payloads across all tiers and other storage systems |
| Cache/Redis disconnected | Fallback to source with concurrency caps and deadlines | Never default to stale LIVE on sensitive deletions |

### 11.1. What Should the DELETE Response Say?

If the database committed the delete yet the Redis update failed, returning "delete failed" as if the DB stayed unchanged can mislead clients into improper retries. The API contract must state the **business completion milestone** and cache sync semantics:

- In eventual systems, acknowledge the business deletion and sync caches asynchronously via outbox/retries within the committed convergence window.
- When immediate global hiding is required, protect the read path while caches haven't updated; **returning 200/204 alone creates no guarantee**.
- If returning `202 Accepted`, back it with a genuine async contract and status observability, never using 202 to hide unrecoverable errors.

### 11.2. Source Errors and Stale Data

If Redis returns `DELETED v8`, normal requests must not "fall back" to a lagging replica and restore `LIVE v7`. When Redis is unreachable, strict read paths must check a trusted version source; if unverifiable, reject or degrade per contract.

For non-sensitive data, stale-while-revalidate may be acceptable before hard TTL, yet a **tombstone signals forbidden return of older versions** per the committed guarantee level. Never treat cache errors as permission to ignore tombstones.

## 12. Concurrency Testing: Proving Deletions Cannot Be Reversed

### 12.1. Minimum Test Matrix

| Case | How to simulate | What to assert |
| --- | --- | --- |
| Loader v7 finishes after delete v8 | Hold loader with latch, commit delete, release latch | `LIVE v7` neither overwrites `DELETED v8` nor is returned |
| UPDATE v7 event arrives after DELETE v8 | Reorder messages | Tombstone wins, consumer does not restore old payload |
| DELETE v8 processed repeatedly | Deliver same event multiple times | Idempotent; no invalid state changes |
| Recreate with v9 | Permit ID recreation per business rules | `LIVE v9` accepted, `LIVE v7` still rejected |
| Redis tombstone expires early | Use short TTL in test then send late v7 event | Reveals TTL limits; authoritative guard exists if guarantee requires |
| Cache full evicting tombstone | Apply `maxmemory`/`maximumSize` pressure | Does not implicitly assume tombstone remains; read path stays safe |
| Outbox worker crashes after Redis write | Kill before marking event done | Idempotent replay, no lost deletion marker |
| Caffeine L1 misses event | Disconnect one subscriber/JVM | TTL/replay/version guard satisfies SLO |
| Replica lag | Primary deletes v8, replica still holds v7 | Neither populates nor returns v7 once tombstone v8 is known |
| Cache server timeout | Block Redis during delete | Indeterminate status tracked, retry/read path protected |
| Delete right before heavy hot-key reads | Burst concurrent reads during delete | No unbounded stampede to source; contract-compliant results |
| Sensitive data erasure | Inspect all caches/logs/backups per policy | Never confuse tombstone metadata with completed physical purge |

### 12.2. Loader–Delete Race Test Pseudocode

```text
seed database with P42 LIVE v7
start read A:
    loadFromReplica(P42) -> capture LIVE v7
    pause before publishing to cache

delete P42 in primary -> commit DELETED v8
deliver tombstone v8 through version-guarded Redis update
resume read A -> attempts conditionalPut(LIVE v7)

assert cacheState(P42) == DELETED v8
assert readA did not return LIVE v7 after learning about rejection
assert next read returns NOT_FOUND under defined contract
```

Tests must verify **both the cache write result and the client response**. Checking only `HGETALL product:P42` at the end can miss a case where the loader failed to write Redis yet still returned v7 to the caller.

### 12.3. Verifying Guarantee Boundaries

Even when the test above passes, it does not prove cluster-wide linearizability: a read could still hit a stale L1 **between DB commit and event arrival**. If absolute prohibition is required, add tests hitting every instance right after delete ACK and verify min-version/authoritative checks handle it properly.

## 13. Monitoring and Operating Tombstones

### 13.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| `deleteCommitToInvisibleDelay` | Time from DB delete commit until read paths stop serving the old version |
| `resurrectionCount` | Times an older LIVE version is detected/observed after a newer tombstone exists |
| `staleWriteRejected` | Cache writes rejected by version guards for arriving late |
| `tombstoneCount` and memory footprint | Storage dedicated to deletion markers per provider |
| `tombstoneExpired/Evicted` | Markers disappearing due to TTL or memory pressure |
| `outboxPendingAge` and retry count | Deletion events lagging or hitting errors |
| `sourceVersion` vs. `servedVersion` | Are read paths returning versions lower than deletion version? |
| L1/L2 hits, loader p95/p99, origin QPS | Performance and origin-load cost of tombstones/misses |

For `deleteCommitToInvisibleDelay`, define the sampling method: probing one instance does not prove every instance converged. Probe across serving routes or track per-tier/per-instance version metrics compared against source versions.

### 13.2. When Deleted Data Reappears

1. **Scope it:** key, tenant, source version, Redis and JVM versions; redact sensitive payloads from logs.
2. **Reconstruct event timeline:** DB commit, outbox, consumer, Redis conditionalPut, Caffeine invalidation, loader, and replica lag.
3. **Assess severity:** public display data or permissions, checkout prices, personal data?
4. **Protect the read path first:** on sensitive endpoints, bypass cache or block stale responses using known source versions.
5. **Remediate under control:** replay latest tombstones, drain event backlogs, or fix writers bypassing version guards.
6. **Do not reflexively flush the entire cache:** `FLUSHALL`/mass flushes can trigger DB-overloading stampedes and **still do not stop old loaders from writing back**.
7. **Prevent recurrence:** add interleaving tests, alerts on tombstone eviction, and provable retention/compaction rules.

**A small yet common mistake:** after seeing deleted data reappear, operators raise LIVE entry TTLs to reduce misses. That keeps bad copies alive longer; fix version ordering and invalidation paths first.

## 14. Design Checklist

- [ ] Identified authoritative source for deletion status and versions.
- [ ] Separated `ABSENT`, `LIVE`, and `DELETED` in cache logic.
- [ ] Every delete carries a monotonically increasing version; ID recreation does not reset generation.
- [ ] Deletion events emit from transactions/outbox or equivalent durable mechanisms per requirements.
- [ ] Every writer/loader to cache uses conditional atomic updates, with no bypassing `SET` paths.
- [ ] A loader rejected from writing v7 **must not** still return LIVE v7.
- [ ] Caffeine L1, Redis L2, and read replicas are accounted for in the convergence contract.
- [ ] Tombstone retention accounts for max delay/replay/replica lag, not average TTL.
- [ ] Handling exists when tombstones are evicted, expire by TTL, or cache fails.
- [ ] Policy covers recreating the same ID with newer versions and rejecting stale events.
- [ ] Tested delete–load races, out-of-order events, duplicate retries, crashes, and cold starts.
- [ ] Defined SLO for deleted-data invisibility, metrics, and runbooks.
- [ ] Never retain sensitive payloads solely to act as tombstones; run independent data-erasure workflows.

## 15. Self-Check Questions

**Question 1.** The DB deleted `P42 v8` and Redis `DEL` succeeded, yet loader A still held `LIVE v7` and wrote it after `DEL`. Why didn't deleting the key prevent resurrection?

*Hint:* An `ABSENT` key retains no record of deletion version v8; loader v7 has no barrier to get rejected by.

**Question 2.** What is the fundamental difference between an unversioned `NOT_FOUND` negative cache and a `DELETED v8` tombstone?

*Hint:* A tombstone carries ordering metadata for the deletion operation and can reject v7 updates if all writers obey the version guard.

**Question 3.** Redis rejected `conditionalPut(LIVE v7)` because it holds `DELETED v8`. May the app still return the loaded v7 payload to the client?

*Hint:* No, under a contract preventing resurrection once deletion is known; re-read the latest state or return not-found per contract.

**Question 4.** Why is running `HGET version` followed by `HSET payload` as two separate commands insufficient?

*Hint:* A delete can interleave between the two commands. Atomic check-and-set is required.

**Question 5.** Tombstone `v8` has a 10-second TTL while event `LIVE v7` can retry after 1 minute. Can you claim deleted data will never reappear?

*Hint:* No. After 10 seconds the barrier can vanish. You need retention exceeding a proven delay bound or a trusted version registry.

**Question 6.** Redis L2 holds `DELETED v8`, yet Caffeine L1 on JVM B still holds `LIVE v7`. Why can requests still see the product?

*Hint:* L1 cache hits do not pass through L2; you need invalidation/replay or min-version/authoritative checks on the read path.

**Question 7.** An object may be recreated with the same ID after deletion. Should the new version be `v1` or `v9` if v7/v8 events still exist in the system?

*Hint:* Use a new version/generation higher than v8 per source rules; do not reset to avoid ABA errors.

**Question 8.** Outbox reliably delivers deletion events via retries. Is that enough to promise "every request immediately after commit always returns 404"?

*Hint:* Not yet. Outbox provides eventual convergence rather than making DB and every cache tier update atomically; read paths need stronger guarantees if promised by contract.

**Question 9.** A tombstone is evicted before TTL due to `maxmemory`. Which component must still prevent an older LIVE copy from being written back?

*Hint:* A trusted version/deletion registry or fencing mechanism outside the evictable cache; do not rely on a vanished key.

## Key Takeaways

**Tombstones** do more than report "not found"; they store **deleted status together with version** to detect and block late stale updates. Preventing deleted data from reappearing requires monotonically increasing versions/generations from an authoritative source, **atomic conditional check-and-set** across every cache write path, consumers resilient to duplicates/reordering, and read paths that never return stale data whose cache write was rejected.

In **DATA_CACHING**, Redis can store `DELETED(version)` tombstones, Caffeine can keep similar state per JVM, whereas Spring Cache `@CacheEvict` only deletes keys without providing version fences automatically. Because tombstones can expire or be evicted, strict guarantees require a **durable deletion registry/version**, properly scoped retention, and protection across the entire read path including replicas and L1/L2. Finally, measure **resurrections, post-delete convergence time, p95/p99, origin load, and memory** so caching stays fast without republishing deleted data.
