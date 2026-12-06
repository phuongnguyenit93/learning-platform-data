# Preventing Older Refresh Results from Overwriting Newer Versions

## Learning Objectives

In the **Data Refresh** chapter of **DATA_CACHING**, this lesson addresses an easily overlooked concurrency bug: **a refresh that started earlier or read an older version finishes later and overwrites a newer value in the cache**. After this lesson, you will be able to:

- Model **out-of-order refresh**, **stale refill**, and races among refreshes, invalidations, source writes, and evictions.
- Distinguish **request start/completion time**, **cache write time**, **TTL**, **`sourceVersion`**, and **generation/fencing tokens**.
- Design **conditional publish**: publishing a refresh result only if it still satisfies version and generation conditions.
- Recognize the limitation of comparing `incomingVersion` only against the version **inside the current entry** once that entry has been deleted.
- Organize refreshes with **Caffeine, Redis, Spring Cache**, and multiple instances without assuming a refresh feature automatically guarantees business ordering.
- Handle source errors, reads from lagging replicas, `DELETE`/`RESTORE`, duplicate refreshes, out-of-order events, timeouts, and overload.
- Write deterministic concurrency tests and measure stale writes, version regression, refresh lag, origin QPS, p95/p99, and memory.

## 1. Scenario: An Old Refresh Finishes After a Newer Refresh

Suppose the cache stores the price of `SKU-123`:

```json
{
  "sku": "SKU-123",
  "price": 990000,
  "sourceVersion": 41
}
```

Two refresh tasks run on the same key:

```text
T0  Cache holds v41.
T1  Refresh A starts; source returns v41, A stalls.
T2  Database commits a new price, version v42.
T3  Refresh B starts; source returns v42.
T4  Refresh B finishes first and PUTs cache = v42.
T5  Refresh A finishes later and PUTs cache = v41.
T6  Users read cache: they see v41 even though the source has v42.
```

This is **version regression** caused by **completion order** mismatching **source-state order**. If code unconditionally executes `cache.put(key, refreshed)` whenever a refresh succeeds, a slow request wipes out a faster request's fresher result.

```mermaid
sequenceDiagram
    participant A as Refresh A
    participant B as Refresh B
    participant DB as Database
    participant C as Cache
    A->>DB: Read SKU-123
    DB-->>A: Product v41
    Note over A: Slow processing
    B->>DB: Read SKU-123
    DB-->>B: Product v42
    B->>C: PUT v42
    Note over C: Cache currently at v42
    A->>C: PUT v41 (unconditional write)
    Note over C: Cache regresses to v41
```

**Lesson goal:** older refresh tasks **must never cause the cache to regress** or let readers receive data already invalidated under the chosen consistency policy.

### 1.1. Cache Hits and TTLs Are Not Enough

- An entry with 2 minutes of TTL remaining can still hold a version **older than the source**.
- A "successful" refresh only means the source call returned a result; not that it reflects the latest state.
- A newer `cachedAt` timestamp does not imply a higher `sourceVersion`.
- A lock only prevents certain threads from overlapping within that lock's scope; it does not stop stale data from arriving after the lock expires or after a source mutation.

## 2. Define What Must Be Protected Before Writing Code

At least three distinct requirements exist:

| Requirement | Interpretation | Typical Technique Needed |
| --- | --- | --- |
| **No version regression** | Once cache publishes v42, a late-arriving v41 refresh must not revert it to v41 | Version comparison and atomic update |
| **No resurrecting invalidated state** | After source commits v42 and cache drops the old copy, an in-flight v41 task must not publish as valid | Generation/fencing or an independent high-watermark |
| **Contractually fresh reads** | Readers past a certain point must see v42 or learn it cannot be satisfied | Source versioning, event/replica lag control, read paths, fallbacks |

These three are **not equivalent**. Comparing against the existing entry's version addresses the first, yet can fail the second if the entry was evicted. Neither guarantees "instant visibility right at DB commit" if consumers or replicas lag.

### 2.1. A Verifiable Invariant

For **the same aggregate** with a monotonically increasing source version:

```text
If the cache ever accepted sourceVersion = V,
never publish a candidate with sourceVersion < V
within a write-authority cycle that has not been safely reset.
```

If `V` is stored only inside the cached value and the value is deleted, the record of "having seen `V`" disappears. Therefore, any system with `DELETE`, TTL, or eviction must specify where the **high-watermark/version fence** lives and how long it survives.

### 2.2. Freshness Contracts Are a Separate Bound

You might allow the cache to temporarily return v41 for a brief window after v42 commits (eventual consistency); that is different from **regressing from an already-published v42 back to v41**. Measure:

- `invalidationLag`: from commit until readers stop using the old generation.
- `refreshLag`: from refresh eligibility until a valid new value arrives.
- `staleAge`: age relative to the last trustworthy source validation.
- `versionRegressionCount`: how often candidates older than published values were detected.

Never use these metrics interchangeably.

## 3. What Is a Source Version and Where Must It Come From?

**Source version** identifies the update order accepted by **the data-owning source**. For example:

```json
{
  "aggregateId": "SKU-123",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:10:00Z",
  "payload": {
    "price": 1090000,
    "currency": "VND"
  }
}
```

Common options:

| Type | Usable for Ordering? | Notes |
| --- | --- | --- |
| Monotonically increasing per-entity version | **Yes**, when guaranteed by the source | Must compare within the same aggregate scope |
| Ordered source sequence/offset | Possibly, within partition/stream scope | Do not infer global order if sequence is local |
| Opaque ETag | Usually equality/inequality only | No inherent `>` or `<` ordering |
| Random UUID | **No** by default | UUIDs do not encode commit order |
| Refresh host timestamp | Unreliable for source ordering | Clock skew and completion time do not reflect source version |
| `cachedAt`, `refreshCompletedAt` | No | Cache lifecycle metadata only |
| Remaining TTL | No | Does not determine value freshness |

### 3.1. Version Must Come from the Same Snapshot as Payload

A subtle bug:

```text
T1  Read price=990000 from a replica still at v41.
T2  Primary database commits v42.
T3  Read sourceVersion=42 in a separate request.
T4  Write cache {price=990000, sourceVersion=42}.
```

The cache just **labeled v41 data as v42**. Every subsequent version comparison is fooled.

The source must return **payload and version from the same snapshot**, such as a single `SELECT` of the row or a transaction at a suitable isolation level. Across multiple tables or services, enforce an explicit snapshot contract—never stitch versions and payloads from arbitrary moments.

### 3.2. Compare Within the Right Scope

Version `42` of `SKU-123` does not mean "newer than" version `100` of `SKU-456`. Never take a tenant-wide version number if the source only guarantees per-product versions.

If a view joins catalog, pricing, and inventory with independent versions, **no single `max(version)` represents a joint snapshot**. You can store a version vector for tracing, while cache write decisions must follow snapshot invariants supported by the sources.

### 3.3. `DELETE` Also Needs a Version

If the source deletes an entity at v43, an earlier refresh reading v42 must not resurrect the product after `DELETE`. **Tombstone v43**, generation, or watermark must persist long enough to record the deleted state; simply deleting the cache value erases all trace of v43.

## 4. Types of Races During Refresh

### 4.1. Two Overlapping Refreshes

```text
R1 reads v41 —— slow processing ————————————— PUT?
R2               reads v42 —— PUT v42
```

If the older refresh writes after the newer refresh, candidate v41 must be rejected.

### 4.2. Refresh Overlapping with Invalidation

```text
R1 reads v41 -> holds result
DB commits v42
Consumer DELs cache key
R1 PUTs v41 -> resurrects old copy
```

This is **stale refill**. Comparing against the version currently in the key fails because the key is gone.

### 4.3. Eviction Occurs Between Two Results

```text
Cache PUTs v42 successfully.
Cache evicts entry due to memory limit.
Old refresh v41 finishes; cache key is missing.
Write path only checks "existing == null" -> accepts v41.
```

If regression must be prevented **even after eviction**, keep version markers outside the evictable entry or use generations / re-read the source. A simple compare-and-set on the cached value **loses memory once the key disappears**.

### 4.4. Secondary Source or Search Index Returns Stale Data

After v42 commits, the consumer bumps generation and a new loader reads a replica still at v41. Checking only "loader belongs to the new generation" still lets it write **v41 into the new generation**.

Also enforce **`minimum accepted sourceVersion`** (watermark) or ensure the read source has caught up per contract. Generation identifies **the valid cache cycle**, not that the loaded content is fresh enough.

### 4.5. Multi-Instance Reordering

JVM A refreshes v41; JVM B refreshes v42 and writes Redis L2. A per-key lock inside A neither blocks B nor stops A from writing v41 later. Enforce version checks at **the shared write point** when multiple writers share Redis, while coordinating Caffeine L1 if JVMs hold local copies.

## 5. Approach 1: Version-Conditional Update on the Same Key

For an existing cache key, the minimal idea is:

```text
publish(candidate):
    existing = cache[key]
    if existing == null:
        cache[key] = candidate
    else if candidate.sourceVersion > existing.sourceVersion:
        cache[key] = candidate
    else:
        discard candidate
```

**This pseudocode is unsafe if check and write are two separate operations.** Two writers can both read existing v40; writer B writes v42, then writer A writes v41. Make **check and update atomic within the same protected boundary at the cache store**.

### 5.1. Atomic Operations Prevent Read-Check-Write Races

A per-key `compute` or a Redis Lua script ensures no other writer interleaves between comparing versions and writing the entry within provider scope.

When the candidate's version **equals** `existing`:

- If the payload is the exact same snapshot, skipping avoids unintended TTL extension.
- If the version matches yet payloads differ, that signals a source versioning/contract bug; log/reconcile rather than blindly overwriting.
- If the source permits edits at the same version with different data, that version is **insufficient** to define order. Fix the source contract.

**Never turn refresh into "reset TTL regardless of version"**: repeated slow refreshes returning v41 can keep stale data alive forever without revalidating business requirements.

### 5.2. Limitations of Comparing Against the Current Entry

Even atomic updates leave a gap if:

1. Entry v42 was invalidated or evicted.
2. An old refresh v41 arrives and sees `existing == null`.
3. No live watermark or generation blocks v41.

Thus comparing against the entry's version is **one layer of defense**, not necessarily a complete solution across the full lifecycle.

## 6. Caffeine: From Local Compare-and-Publish to Safe Refresh

Caffeine is an in-JVM cache. When the application orchestrates refreshes, `cache.asMap().compute(key, ...)` atomically checks and publishes candidates by version **within one cache object**.

### 6.1. Java Example: Replace Only When Version Is Higher

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductPrice(String sku, long sourceVersion, long priceVnd) {}

Cache<String, ProductPrice> prices = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

boolean publishIfNewer(
        Cache<String, ProductPrice> cache,
        String key,
        ProductPrice candidate) {

    final boolean[] accepted = {false};

    cache.asMap().compute(key, (ignored, current) -> {
        if (current == null
                || candidate.sourceVersion() > current.sourceVersion()) {
            accepted[0] = true;
            return candidate;
        }
        return current;
    });
    return accepted[0];
}
```

In this example:

- `compute` serializes updates for **one key on this cache object**; two threads sharing this cache cannot interleave between version check and update for that operation.
- The function requires a strictly higher version; **equal versions** do not overwrite the entry, preventing unintended lifetime extension.
- Using `long` requires the source to guarantee compatible monotonic versions. If versions can wrap or are non-numeric, design a different comparator.
- `accepted` is local to the invocation; the single-element array merely allows the lambda to report status, not shared cross-request state.
- Load the candidate **outside** `compute`; never call databases or wait on Futures inside map update callbacks.

**Core limitation:** if Caffeine evicted entry v42, `current == null` allows v41 back in. Use a **separate watermark**, generation, or source verification if that is disallowed.

### 6.2. Notes on `refreshAfterWrite` and Async Loading

Caffeine's `refreshAfterWrite` on a loading cache marks aged entries **eligible for refresh** and usually lets readers receive the old value during refresh. Refresh is not expiration: the cache keeps and serves the existing value until renewal completes per provider semantics.

Still, verify when designing:

- When refresh triggers (e.g., on key access), rather than assuming exact periodic clock refreshes for every key.
- What happens when the loader returns `null`, throws an exception, or fails refresh.
- Which independent **put/invalidate** paths compete with refresh callbacks.
- How your Caffeine version handles replacing results when an entry is updated/deleted mid-refresh.
- Do multiple cache objects/JVMs share state? **No**; each JVM needs a policy consistent with L2.

**Never claim `refreshAfterWrite` automatically prevents all source-version races.** When "no regression" is a business invariant, enforce version checks at a controlled publish boundary or use versioned keys/fencing, and test your exact Caffeine version's refresh API.

### 6.3. `Cache.get(key, loader)` Solves a Different Problem

`Cache.get(key, mappingFunction)` coalesces concurrent loads for the same key within one cache object on misses. It reduces **duplicate loads**, yet a stale version can still come from a replica or a mutation can commit while the loader runs. **Single-flight is no substitute for `sourceVersion`/fencing.**

## 7. Redis: Atomic Version Check and Value Write

In Redis, when storing values as a **Hash**, you can keep:

```text
HGETALL cache:prod:price:tenant-42:SKU-123

sourceVersion = 42
priceVnd      = 1090000
```

A Lua script checks version and writes in a single atomic operation on **one key**:

```lua
-- KEYS[1]: Redis hash for one cache entry
-- ARGV[1]: incoming monotonically increasing integer sourceVersion
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL in milliseconds, > 0

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("invalid arguments")
end

local oldText = redis.call("HGET", KEYS[1], "sourceVersion")
local old = oldText and tonumber(oldText) or nil

if old and incoming <= old then
    return 0 -- reject stale or same version; do not extend TTL
end

redis.call("HSET", KEYS[1],
    "sourceVersion", ARGV[1],
    "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttlMs)
return 1
```

**What the script guarantees:** for that key on that Redis server, a writer with a lower version than **an existing entry** cannot overwrite a higher-version entry; check and write cannot be interleaved by another Redis command.

**What the script does NOT guarantee:**

- There is no `old` after `DEL`, TTL expiry, or eviction: a v41 refresh can still write into the empty key after v42.
- Does not guarantee the DB committed or replicas caught up to v42.
- Does not protect Caffeine L1 caches on other JVMs.
- Does not provide atomicity across **multiple keys in different hash slots** in Redis Cluster.
- Lua numbers use IEEE 754 doubles, so sources must keep versions within **exact integer** range (mind the `2^53` precision bound); otherwise use string/custom comparison.
- If stored version text in Redis is corrupted, `tonumber(oldText)` returns `nil`; production must reject/handle corrupt metadata rather than silently treating it as unversioned.

### 7.1. Why Not Separate `GET` Then `SET`?

```text
Client A: HGET version = 40
Client B: HGET version = 40
Client B: HSET version=42, payload=v42
Client A: HSET version=41, payload=v41
```

Separate checks do not prevent interleaving. Use **Lua / compare-and-set / optimistic transactions** matching your topology so validation and publication form one logical unit.

### 7.2. Can Redis Transactions Help?

`MULTI/EXEC` batches Redis operations, yet branching a write on the current value requires `WATCH` (optimistic transaction) or Lua; queueing `HGET` and `HSET` inside `MULTI` **cannot conditionally branch on the `HGET` result within the same transaction**.

In Redis Cluster, multi-key atomicity is scoped to a single hash slot; choose aggregate scopes carefully instead of forcing the entire system into one hot slot.

## 8. Approach 2: Generation and Minimum Source Version as Fences

To stop **stale refills even after key deletion**, separate two components:

1. **Cache value:** has TTL/eviction, stores payload and `sourceVersion`.
2. **Control metadata:** stores current `generation` and `minSourceVersion`, backed by retention/recovery matching reliability needs.

Example:

```text
Control metadata:
  cache:prod:offer:{tenant-42:SKU-123}:meta
      generation        = 18
      minSourceVersion  = 42

Cache value:
  cache:prod:offer:{tenant-42:SKU-123}:data
      sourceVersion     = 42
      payload           = <serialized value>
```

`{tenant-42:SKU-123}` is a **hash tag** placing both keys in the same Redis Cluster hash slot when a script inspects both. It does not create a transaction with the database.

### 8.1. Fenced Refresh Flow

```mermaid
sequenceDiagram
    participant R as Refresh A
    participant D as Database
    participant E as Event consumer
    participant M as Metadata / Redis
    R->>M: Read generation=17
    R->>D: Read Product
    D-->>R: Product v41
    Note over D,E: Database commits Product v42
    E->>M: generation=18, minSourceVersion>=42
    R->>M: Try publish(v41, expectedGeneration=17)
    M-->>R: REJECT: generation is now 18
    Note over M: v41 not resurrected after invalidation
```

A new loader reading `generation=18` that hits a **lagging replica at v41** is also rejected because `incomingVersion=41 < minSourceVersion=42`.

**Both checks are necessary in this model:**

- `expectedGeneration == currentGeneration`: the task still belongs to the active cache cycle.
- `incomingSourceVersion >= minSourceVersion`: the result meets the source floor published by consumers.

And still compare against **the version currently stored in the data key** to block two valid same-generation refreshes finishing out of order.

### 8.2. Redis Lua Illustrating Fenced Conditional Publish

This script operates on two keys **in the same hash slot**, where `meta` is a Hash holding `generation` and `minSourceVersion`, and `data` is a Hash holding `sourceVersion`/`payload`.

```lua
-- KEYS[1]: metadata Hash (control)
-- KEYS[2]: data Hash (cache value)
-- ARGV[1]: expected generation
-- ARGV[2]: candidate sourceVersion
-- ARGV[3]: serialized payload
-- ARGV[4]: value TTL in milliseconds > 0

local expected = tonumber(ARGV[1])
local incoming = tonumber(ARGV[2])
local ttlMs = tonumber(ARGV[4])
if not expected or not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("invalid publish arguments")
end

local genText = redis.call("HGET", KEYS[1], "generation")
local floorText = redis.call("HGET", KEYS[1], "minSourceVersion")
if not genText or not floorText then
    return redis.error_reply("missing control metadata")
end

local currentGeneration = tonumber(genText)
local floorVersion = tonumber(floorText)
if not currentGeneration or not floorVersion then
    return redis.error_reply("invalid control metadata")
end

if expected ~= currentGeneration then
    return 0 -- STALE_GENERATION
end
if incoming < floorVersion then
    return 0 -- SOURCE_TOO_OLD
end

local cachedText = redis.call("HGET", KEYS[2], "sourceVersion")
local cachedVersion = cachedText and tonumber(cachedText) or nil
if cachedText and not cachedVersion then
    return redis.error_reply("invalid cached version")
end

if cachedVersion and incoming <= cachedVersion then
    return 0 -- STALE_OR_DUPLICATE_VALUE
end

redis.call("HSET", KEYS[2],
    "sourceVersion", ARGV[2],
    "payload", ARGV[3])
redis.call("PEXPIRE", KEYS[2], ttlMs)
return 1
```

**Assumptions required for correctness:**

- Versions/generations are integers within Lua's exact comparison range; validate ranges, types, and monotonicity at ingestion.
- Metadata is initialized **accurately from source state** before readers/loaders use it. If metadata is missing or untrustworthy, reject rather than defaulting open to stale candidates.
- Metadata **is never arbitrarily TTL-expired, evicted, or reset**; if Redis can lose keys, recover metadata from the source or durable storage. Never silently assume a Redis key is permanent.
- Bumping `generation` and updating `minSourceVersion` post-commit must be **atomic, ordered, and idempotent**—not two sloppy separate commands claimed complete.
- The script touches two same-slot keys. Cross-slot keys fail in Redis Cluster; never try to fake cross-slot atomicity with two separate scripts.
- Apply TTL only to the **data key**, never an automatic short TTL on control metadata.
- When a candidate is rejected, reload from an authoritative source, wait for replica catch-up, or return an error per SLA—**never serve the rejected candidate as fresh**.
- Read paths must honor generation/minVersion and L1 invalidations. Write-time scripts **do not stop readers already holding stale L1 values** from serving them.

### 8.3. Do Not Bump Generation on Duplicate Event Deliveries

If a broker redelivers `e42` after a lost ACK, running `INCR generation` again needlessly invalidates a freshly warmed cache.

Deduplicate by `eventId` and source version within the appropriate scope. For example, a handler can **mark event processed + update generation/floor** atomically on same-slot control keys; if an event spans multiple cross-slot groups, track `(eventId, group)` progress and retry unfinished groups.

**Atomic does not mean idempotent:** `INCR` is atomic yet increments on every redelivery of the same event.

### 8.4. The Window Between Database Commit and Metadata Update

If the DB committed v42 yet the event bumping `minSourceVersion` has not been processed, readers can still observe g17/v41 briefly. The fence protects only once control metadata updates/is observed per contract.

If "must see v42 immediately after commit" is required, async events + caching do not satisfy it automatically; use stronger source read/commit guarantees. **Define and measure invalidation lag** instead of implicitly promising strong consistency.

## 9. Approach 3: Immutable Snapshot Keys and an Active Generation Pointer

Another pattern avoids overwriting old payloads in the same data key by writing per version:

```text
cache:prod:offer:{tenant-42:SKU-123}:v41
cache:prod:offer:{tenant-42:SKU-123}:v42
cache:prod:offer:{tenant-42:SKU-123}:active -> 42
```

Workflow:

1. Refresh fetches a trustworthy value + version snapshot from the source.
2. Write value into a **version-immutable key**, e.g., `:v42`.
3. Advance the `active` pointer only if the candidate is newer than the current pointer.
4. Readers read the pointer, then read strictly the value for that version.
5. If that value disappeared due to TTL/eviction, handle as **miss/retry/source read** rather than substituting an arbitrary version.

### 9.1. Active Pointer Must Update Conditionally

Never do:

```text
SET active 42
SET active 41  # older writer finishes later -> pointer regresses
```

With monotonic versions, publish only when `candidateVersion > currentActiveVersion` using an atomic compare-and-write in provider scope. If the source emits opaque UUIDs, never apply `>` without an ordering sequence.

In Redis Cluster, keep the pointer and related keys in compatible slots if using a single atomic script. **Write the data key first, then publish the pointer** to avoid dangling pointers to unpopulated payloads. Still, pointers can occasionally point to an evicted value later; readers need a fallback.

### 9.2. Capacity and Lifetime of Old Version Keys

Creating a new key per refresh increases cardinality:

```text
1 aggregate × 20 updates/hour × 24 hours = 480 version keys/day
```

Retaining them forever bloats RAM/Redis keyspace. Use TTLs, cap retained snapshots, clean up old keys, and keep enough retention for readers mid-flight on the prior version.

**Never reset the pointer backward due to eviction.** If control state is lost, recover from the authoritative source/coordinator rather than picking whatever version key happens to survive.

## 10. Locks and Single-Flight: Curbing Duplicate Loads Does Not Solve Version Ordering

Per-key mutexes, `Cache.get(key, loader)`, and single-flight ensure concurrent requests hitting **the same cache miss** trigger one load within the coordinator's scope:

```text
Requests A, B, C miss key K together
   -> one leader calls source
   -> waiters share the result
```

However:

- An independent refresh and an event-driven update can still overlap.
- Another JVM may load the same key concurrently.
- A replica can still return stale data to a single loader.
- A distributed lease can expire before the leader publishes.

**Single-flight is not a version comparison.** Even with fewer duplicate loads, the publish path must validate candidates against version/generation rules.

### 10.1. Redis Leases and Fencing

Simple lease example:

```text
SET lock:prod:offer:tenant-42:SKU-123 <unique-owner-token> NX PX 5000
```

A takes the lease and stalls > 5s; B takes a new lease and publishes v42; A wakes up and publishes v41. Without version fencing, the lease fails to stop regression.

On unlock, compare `owner-token` so A never deletes B's lease. Note that an ownership identifier token **differs from** a monotonically increasing fencing token that the storage layer compares to reject expired writers.

Introduce distributed locks only when load savings outweigh coordination latency and failure modes. Many systems tolerate a few duplicate cross-instance loaders as long as **conditional publish** preserves correctness.

## 11. Asynchronous Refreshes, Timeouts, and Out-of-Order Completions

A system may combine:

- Scheduled hot-key refreshes.
- Access-triggered refreshes past soft TTL.
- Event handlers refreshing after DB updates.
- Operator-triggered warmups/rebuilds.
- Timeout retry refreshes.

These triggers can overlap:

```text
R1: scheduled refresh starts first, reads v41
R2: ProductUpdated(v42) triggers refresh, reads v42
R3: R1's retry completes after R2
```

If completion callbacks blindly call `put`, **publication order follows completion timing**, not source version order.

### 11.1. Separate "Loading Data" from "Publishing Data"

A safer flow:

```text
refresh(key):
    expectedGeneration = control.currentGeneration(key)

    candidate = origin.loadSnapshotWithSourceVersion(key)
    validate(candidate)

    result = cache.conditionalPublish(
        key,
        expectedGeneration,
        candidate.sourceVersion,
        candidate.payload,
        ttl
    )

    if result == ACCEPTED:
        record refresh success
    else if result == STALE_GENERATION:
        record stale refresh suppressed
    else if result == SOURCE_TOO_OLD:
        retry from authoritative source with budget
    else:
        record error; follow fallback policy
```

This is **contract pseudocode**, not an off-the-shelf API in every cache provider. Implementations must specify metadata durability, atomicity, and where callbacks run.

### 11.2. When a Request Times Out, Does the Background Task Keep Running?

A caller timing out does not mean the underlying source load aborted. The callback can finish past the deadline and try writing to cache. Therefore, never use **"caller still waiting"** as the sole condition for publishing:

- Always check generation/version at write time.
- Cancel overdue tasks where feasible, yet never rely on cancellation as a substitute for fencing.
- If retries launch additional loaders, stale completions must likewise be rejected once newer data has been accepted.
- Never hold global mutexes or unbounded queues just to serialize overlapping refreshes.

### 11.3. Reducing Source Load Risk

When many keys need refreshing:

- Use per-key single-flight within the application.
- Cap source load rate and concurrency.
- Apply TTL jitter within committed freshness bounds.
- Prioritize live user interactions over bulk prewarming.
- Use circuit breakers, jittered retry backoff, and deadlines.
- If a candidate cannot be verified fresh enough, **never publish it just to boost cache hits**.

## 12. Coordinating Invalidation with Source Commits and Events

A reliable pipeline often uses a **transactional outbox**:

```mermaid
flowchart TD
    A[Receive Product update command] --> B[DB transaction]
    B --> C[Write Product v42]
    C --> D[Write OutboxEvent e42]
    D --> E{Commit succeeded?}
    E -->|No| F[Rollback; do not publish v42]
    E -->|Yes| G[Outbox publisher]
    G --> H[Durable broker]
    H --> I[Consumer receives e42]
    I --> J[Dedup/check order and update generation + minVersion]
    J --> K[Invalidate or refresh with conditional publish]
    K --> L[ACK per committed completion level]
```

Committing domain data and outbox events together closes the gap where "DB changed yet the event was lost." Publishers/consumers can still deliver duplicates; handle them idempotently. **No single transaction spans DB, broker, Redis, and Caffeine.**

### 12.1. Why ID-Only Events Can Be Insufficient

For a product detail key, `entityId + sourceVersion` may suffice to set a watermark. Yet if an update moves category A → B, query caches for **both A and B** can become wrong.

An event carrying only `SKU-123` and v42 does not tell consumers the old category. Include needed before/after fields, use contracted source queries, or apply broader group invalidations.

**Never skip an older event merely because its entity version is lower** if it carries a group impact uncovered by newer events. For lists/searches, event 1 moves A → B and event 2 moves B → C; skipping event 1 leaves group A's cache stale.

### 12.2. Caffeine L1 and Redis L2 Must Agree on Generation

Suppose Redis L2 rejected v41 and accepted v42, while JVM A still holds L1 v41. If JVM A returns an L1 hit without checking the new generation, users still see stale data.

Establish a clear contract:

- Tight L1 TTLs matching allowed staleness.
- Reliable invalidation broadcasts or replay/reconciliation on instances.
- Readers verifying current generation/version from an appropriate control store.
- Bypassing L1 and verifying at the source on critical decision paths.

Redis Pub/Sub is non-durable for offline subscribers; Pub/Sub alone without reconciliation cannot guarantee every JVM receives invalidations.

## 13. Spring Cache: Annotations Do Not Replace Conditional Publish

In Spring Cache, `@Cacheable` and `@CachePut` declare method-level lookup/write hooks. Example:

```java
@Cacheable(
    cacheNames = "product-price",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductPrice load(String tenantId, String sku) {
    return repository.loadPriceSnapshot(tenantId, sku);
}
```

`sync = true` reduces concurrent per-key loads **where supported by the provider**. It **does not guarantee** cross-instance refreshes execute in `sourceVersion` order.

With a method like:

```java
@CachePut(
    cacheNames = "product-price",
    key = "#tenantId + ':' + #sku"
)
public ProductPrice refresh(String tenantId, String sku) {
    return repository.loadPriceSnapshot(tenantId, sku);
}
```

every intercepted invocation writes the returned value; the annotation **does not compare `sourceVersion` against the existing entry**. Two overlapping `refresh` calls can publish out of order depending on timing/provider.

### 13.1. When Strict Anti-Regression Is Required

You can:

1. Use a **dedicated refresh service** that loads candidates and delegates to a cache adapter implementing `conditionalPublish`.
2. For Caffeine, use per-key `asMap().compute(...)`, combined with watermarks/generations when needed.
3. For Redis, use Lua or version-guarded compare-and-set at write time.
4. For query results, use generation/versioned keys rather than overwriting the same key.
5. Explicitly configure `CacheManager`, serializers, key generators, TTLs, and event pipelines in the project.

Watch out for **self-invocation** under Spring proxies: calling `this.refresh(...)` inside the same bean bypasses the cache interceptor. Annotation snippets illustrate concepts only; test against your actual Spring Cache configuration.

## 14. `DELETE`, `RESTORE`, and Special Versions

### 14.1. Delete Followed by Late Old Refresh

```text
T1 Refresh A reads Product v41 and stalls.
T2 DB DELETEs Product, emits tombstone v42.
T3 Consumer DELs cache key.
T4 Refresh A finishes, writes Product v41.
```

Comparing only against cached value allows T4 because the key is empty. To prevent "resurrection":

- Retain **tombstone version v42** or `minSourceVersion >= 42` in reliable control metadata.
- Readers recognize `DELETE` state or the new generation and stop reading old-generation keys.
- On `RESTORE` at v43, the source issues a valid new version and reopens state via verifiable rules.

Never use `NOT_FOUND` from a timeout/error as a tombstone: a timeout **does not prove the entity was deleted**.

### 14.2. Equal Versions Yet Different Payloads

If two reads return version 42 with differing payloads, possible causes include:

- Source version does not cover all cached fields.
- Values came from two sources/replicas with different semantics.
- Transform layers depend on locale/currency/config omitted from cache key/version.
- Source returned version metadata and payload from different snapshots.

Never declare one "newer" by completion timestamp. Fix **the version contract, cache key scope, or snapshot source**.

### 14.3. When Source Versions Reset or Migrate

Sometimes data migration resets sequences back to 1. Keeping a watermark at 500 blocks all post-migration candidates; wiping the watermark recklessly lets old `v499` return.

Introduce an intentional **new `epoch`/`namespace`/`schemaVersion`** with a clean reader transition. Compare `(epoch, sequence)` pairs with explicit ordering semantics—never reset numbers within the same version space.

## 15. Refreshing Related Multi-Key Data

A response may assemble price, inventory, and promotion status from separate keys. Even if **no individual key regresses**, the combined output can mix incompatible snapshots:

```text
price v42        -> new
promotion v41    -> old
availability v42 -> new
```

To uphold cross-field invariants, use **a single aggregate snapshot**, immutable fragments tied to a `snapshotId` and publish pointer, or consistent source transactions/reads.

**Per-entity `sourceVersion` is not automatically a cross-service snapshot version.** Never combine catalog and inventory versions and call them a global snapshot. Critical transactions must verify at the authoritative systems.

## 16. When to Reject a Refresh and How to Handle Rejection

A **publish-rejected refresh** is neither a source read failure nor a standard cache miss. Outcomes can be categorized as:

| Outcome | Meaning | Appropriate Handling |
| --- | --- | --- |
| `PUBLISHED` | Candidate fresh enough, written cleanly | Record version/lag, return result per contract |
| `STALE_VERSION` | Cache already holds `>=` version | Drop candidate; may use current cached value |
| `STALE_GENERATION` | Task belongs to pre-invalidation namespace | Drop candidate; re-read generation if needed |
| `BELOW_MIN_SOURCE_VERSION` | Secondary source lags watermark | Try authoritative source or bounded retry |
| `SOURCE_ERROR` | Timeout, 5xx, parse error | Never cache as `FOUND`; retry/backoff/fallback |
| `CONTROL_STATE_MISSING` | Control metadata untrustworthy | Fail safe; recover metadata before publishing |
| `CACHE_UNAVAILABLE` | Write outcome unconfirmed | Do not assume written; timeout and idempotent retry |
| `TOMBSTONED` | Entity deleted at higher version | Never resurrect old value |
| `SAME_VERSION_DIFFERENT_PAYLOAD` | Key/version contract likely broken | Alert, reconcile with source, never overwrite blindly |

### 16.1. Conditional Stale-While-Revalidate

When freshness rules allow, separate:

- **Soft TTL:** when to trigger refresh.
- **Hard TTL:** deadline past which stale data must no longer be served.
- **Source version floor:** new loads must meet minimum post-event version.

For example, `softTTL=4 minutes`, `hardTTL=5 minutes`: from minutes 4–5 the current copy may be served while per-key refresh runs if business allows; past hard TTL, fail safe or read the source.

A v41 refresh rejected for being lower than v42 **is no reason to extend the hard TTL** of an old entry. Never keep cache alive indefinitely via refreshes that deliver no newer version.

## 17. Controlled Concurrency Testing

To prove anti-regression, test **adversarial interleavings**, not just single-threaded benchmarks.

### 17.1. Testing Two Out-of-Order Refreshes

```text
1. Start cache with v40.
2. Start refresh A, mock source returning v41, block A before publish.
3. Start refresh B, mock source returning v42 and publish cleanly.
4. Release A to attempt publish.
5. Assert: cache remains at v42.
6. Assert: metric stale_refresh_suppressed increments by 1.
```

### 17.2. Testing Invalidation Mid-Load

```text
1. A reads generation 17, gets candidate v41, blocks before publish.
2. Simulate DB commit v42.
3. Consumer publishes minSourceVersion=42, generation=18.
4. A attempts publishing v41 with expectedGeneration=17.
5. Assert: rejected; generation-18 readers never see v41.
6. Loader B fetches v42 from an appropriate source and publishes v42.
```

### 17.3. Testing Eviction Deleting Entry Without Deleting Fence

```text
1. Cache already holds v42.
2. Evict data key via memory pressure or TTL.
3. Deliver delayed refresh candidate v41.
4. Assert: high-watermark/generation still protects publication.
5. Assert: cache does not regress to v41.
```

**If the design relies solely on the version inside the data key, this test fails**, exposing the exact limit of that approach. Decide whether your freshness contract permits that window.

### 17.4. Testing Replica Lag

```text
1. Primary committed v42 and control.minSourceVersion=42.
2. Replica still returns v41.
3. New generation-18 loader reads v41.
4. Assert: conditional publish returns BELOW_MIN_SOURCE_VERSION.
5. System retries against authoritative source or handles fallback within deadline.
```

### 17.5. Additional Scenarios to Cover

| Scenario | What to Verify |
| --- | --- |
| Two refreshes with same version, different payload | Detect contract/transformation bug |
| Event v43 arrives before v42 | Floor does not regress; dependency groups not skipped |
| Duplicate event after lost ACK | Does not bump generation needlessly |
| `DELETE` v44 while refresh v43 runs | Deleted entity not resurrected |
| `RESTORE` v45 after `DELETE` | Source version/tombstone handled cleanly |
| Caffeine L1 still at v41, Redis L2 at v42 | Readers honor contracted freshness |
| Redis timeout with unknown script execution | Idempotent retry without regression |
| Timed-out refresh callback finishes late | Publish still checks fence/version |
| Many hot data keys expire together | Rate/concurrency limits prevent source overload |
| Redis Cluster meta/data in different slots | Never claim multi-key script is atomic |
| Control metadata lost/evicted | Never default to version 0 and allow stale publish |
| `sourceVersion` exceeds Lua safe integer range | Reject or use suitable comparison encoding |
| Cache schema/key changes on deploy | Never mix namespaces or reuse old generation |
| Two related keys refresh together | Do not mix cross-snapshot fragments when invariant requires consistency |

## 18. Measuring Operational Effectiveness

Anti-regression is not just raising cache hit ratio. A system can reject many stale refreshes yet still suffer terrible origin QPS and p99 if every request retries after rejection.

| Metric | Explanation |
| --- | --- |
| **Refresh attempts / key domain** | How many refresh tasks started? |
| **Refresh published / rejected** | How many candidates were accepted vs. dropped? |
| **Stale version suppressed** | How often was `incomingVersion` lower than cache/current watermark? |
| **Stale generation suppressed** | How many publish attempts belonged to an old generation? |
| **Source version lag / replica lag** | How far do secondary sources lag the watermark? |
| **Version regression observed** | Did readers ever see a version lower than a previously committed state? |
| **Invalidation/event lag** | Time from commit until control metadata/L1 reflect the change |
| **Refresh latency p50/p95/p99** | Duration from refresh start to publish/reject |
| **Cache hit ratio L1/L2** | Does cache speed up reads without breaking freshness? |
| **Origin QPS, timeouts, retries, saturation** | Do rejected refreshes trigger wasteful retry loops? |
| **Single-flight waiters / duplicate loads** | Are overlapping refreshes piling onto the same keys? |
| **Metadata missing/recovery events** | Did fences get lost/reset or require recovery? |
| **Old-generation key bytes** | How much RAM is held by keys no longer read? |
| **Hard TTL / freshness violations** | Was data served past permitted staleness? |

Never attach individual `cacheKey` or `eventId` values as metric labels due to high cardinality. Use domain, environment, source, and outcome type; keep key details in access-controlled sampled logs/traces.

### 18.1. Effectiveness Calculation Example

Suppose in 10 minutes:

- 100,000 product read requests arrive.
- Cache hit ratio is 95%.
- There are 5,000 logical cache misses.
- Single-flight reduces these to 1,000 source loads.
- Of 1,000 candidates, 30 are rejected due to lower versions.

Do not report **"97% refresh success"** and declare the system safe. Also inspect:

- Is observed read-path version regression **zero or within tolerance**?
- Did the 30 rejections trigger 30 sensible retries or 3,000?
- Did any lagging-replica copy sneak into the new generation?
- Did L1 serve stale entries past hard TTL?
- Did p95/p99 and origin QPS stay within budget?

**Correctness and performance must be evaluated together.**

## 19. Design Workflow from Requirements to Deployment

1. **Define entity scope and invariants:** single key, aggregate, query group, or multi-service view.
2. **Choose a trustworthy version source:** monotonically increasing within scope and fetched in the same snapshot as payload.
3. **List every cache writer:** scheduled refreshes, async callbacks, event handlers, API writes, warmups, L1/L2, and retries.
4. **Diagram race timelines:** overlapping refreshes, refresh + commit/invalidation, eviction, `DELETE`, replica lag, failover.
5. **Select atomic publish points:** Caffeine `compute` per JVM, Redis Lua/CAS for shared values, or versioned snapshot pointers.
6. **Choose where fences live:** if keys can disappear, keep control generations/watermarks in durable/recoverable storage rather than relying solely on entry versions.
7. **Coordinate commits and events:** transactional outbox where needed, idempotent consumers, monotonic versions, lag monitoring, and recovery.
8. **Define retries/fallbacks:** when candidates are rejected or sources fail, never reuse data past hard freshness.
9. **Bound capacity:** data-key TTLs, old generation/version cleanup, high-watermark metadata monitoring.
10. **Test with barriers and fault injection:** force bad interleavings before deployment.
11. **Measure the live read path:** version regressions, stale serves, p95/p99, origin QPS, suppressed refreshes, and memory.

## 20. Case Study

A pricing service runs **4 pods**, each with Caffeine L1 and shared Redis L2. The primary database increments `sourceVersion` on every price change.

Initially:

```text
Redis L2: Product SKU-123, v41, price 990000
Caffeine L1 (pod A): v41
Caffeine L1 (pod B): v41
```

Then:

```text
T1  Pod A starts refresh R1, reads replica v41, stalls before publish.
T2  Primary commits new price v42, price 1090000.
T3  Outbox event v42 reaches consumer, deletes Redis data key.
T4  Pod B runs refresh R2 from primary, writes Redis v42.
T5  Redis eviction deletes data key due to RAM pressure.
T6  Pod A finishes R1 and tries to write Redis v41.
```

**Questions:**

1. Why is unconditional `cache.put` at T6 dangerous?
2. If you compare `incomingVersion` only against Redis `sourceVersion` **inside the data key**, does that block T6? Why?
3. How does `sourceVersion` differ from `cachedAt`, TTL, and refresh completion time?
4. Why is a per-key lock on pod A insufficient protection when pod B also refreshes?
5. How can `generation` and `minSourceVersion` block R1? Where must this metadata live?
6. If a new loader reads generation after T3 yet fetches v41 from a lagging replica, is checking generation alone enough?
7. Which values must the Redis Lua script check and write **in the same atomic operation**?
8. If event v42 is redelivered by the broker, why is running `INCR generation` on every delivery wasteful?
9. If Caffeine L1 on pod A has not removed v41 while Redis L2 holds v42, can users still see v41? What measures are needed?
10. If the product is `DELETE`d at v43, how must an in-flight v42 refresh be handled?
11. If the source emits opaque UUIDs instead of increasing integers, can you use `>` to decide overwrites?
12. What race test would you write to prove "no regression after invalidation + eviction"?
13. Pick at least six metrics to verify both data correctness and bounded source load.

**Reference Solutions:**

- R1 read v41 before the update; writing after R2 causes version regression.
- After eviction at T5, the data key no longer holds v42 to compare against, so checking only the current entry allows v41 in.
- `sourceVersion` is source-guaranteed per entity; `cachedAt`, TTL, and completion timestamps track cache lifecycle only.
- A local lock on pod A does not lock pod B; enforce checks at the shared L2 write boundary or use versioned keys.
- Event v42 bumps generation and `minSourceVersion` to 42; R1 carries the old generation and version 41, so it is rejected. Control metadata must not vanish like regular data keys.
- No. The loader has the new generation yet v41 falls below floor 42; compare the watermark or read from a caught-up source.
- Check expected generation, minimum accepted `sourceVersion`, and currently cached version before atomically writing payload/TTL within supported slot scope.
- Duplicate events repeatedly bump generation, discarding freshly warmed cache entries. Deduplicate by `eventId`/group with idempotent updates.
- Yes. Old L1 entries must be invalidated, generation/version checked, or bounded by contracted staleness.
- Tombstone/`minVersion` v43 or a newer generation prevents resurrecting v42; readers/loaders must handle deleted state.
- No. Opaque versions usually support equality/inequality only unless an auxiliary ordering contract exists.
- Hold R1 at a barrier before publish, commit/invalidate v42, write then evict v42, release R1, and assert v41 cannot be published.
- Monitor `stale_refresh_suppressed`, `version_regression`, `invalidation_lag`, `source/replica_lag`, `origin_qps`, `p95/p99`, `stale_served`, `metadata_failures`, and `old_generation_memory`.

## Key Takeaways

**A refresh finishing later is not necessarily fresher.** Never use completion time, `cachedAt`, or TTL to decide which data wins; use a source-guaranteed ordered `sourceVersion` and publish atomically within provider scope. Because data keys can be `DELETE`d, TTL-expired, or evicted, comparing only against the version **stored inside the entry** breaks down: keep **generations, high-watermarks/tombstones, or snapshot pointers** with reliable retention/recovery, and reject sources returning versions below the watermark. Caffeine supports per-key atomic updates within one JVM; Redis supports Lua/CAS per key/slot; Spring Cache does not turn `@CachePut` into versioned conditional publish automatically. Single-flight, rate limiting, and TTL cut load yet **never replace fencing and ordered invalidation**. Only trust a design after forcing adversarial race tests and measuring **version regression, freshness, latency, origin QPS, and cache capacity** together.
