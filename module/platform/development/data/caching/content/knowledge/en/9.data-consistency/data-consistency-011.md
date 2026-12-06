# Handling Related Data Stored Across Multiple Keys

## Learning Objectives

Within the **Data Consistency** chapter of the **DATA_CACHING** module, this lesson explains how to design caches when a business result depends on **multiple keys or multiple copies**. The goal is not merely reducing latency and data source load, but preserving **correctness, freshness, and capacity** under concurrent reads and writes.

After this lesson, you can:

- Distinguish **each key being individually valid** from **a combined set of values being mutually consistent**.
- Identify *read skew*, *fractured reads*, *stale refills*, partial invalidation, and out-of-order arrivals.
- Choose among **combining fields into one entry**, **versioned snapshots**, **generations**, **group invalidation**, and **reading directly from the authoritative source**.
- Analyze the limits of multi-key commands and atomic operations in **Redis/Redis Cluster**, local **Caffeine**, and the **Spring Cache** abstraction.
- Design versions, keys, and conditional updates without confusing **one entity's version** with **the version of the entire dataset**.
- Test race/failover scenarios and measure benefits using latency, origin QPS, version-mismatch composition rates, and memory cost.

## 1. The Problem: Individually Valid Entries Do Not Ensure a Valid Whole

Suppose a product display API has three parts:

- `product:SKU-123:detail`: name, category, and description.
- `product:SKU-123:price`: selling price.
- `product:SKU-123:availability`: in-stock status.

The application reads all three keys and builds a response:

```json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "price": 990000,
  "available": true
}
```

Initially, these values reflect a consistent source-confirmed state. Later, a business operation updates **price** and **availability** together: the new price is 1,090,000 VND and the product goes temporarily off sale.

If the system updates multiple cache keys through separate operations:

```text
T0: detail=old | price=990000  | available=true
T1: write new price to cache
T2: request reads price=1090000 and available=true
T3: write available=false to cache
T4: request reads price=1090000 and available=false
```

The response at T2 can represent a **combination that never existed in any valid business state**. This is the **multi-key consistency** problem.

**Core point:** unexpired TTLs, cache hits, and individually successful writes **do not guarantee multiple values come from the same source snapshot**.

### 1.1. Other Examples

| Domain | Related keys | Possible divergence |
| --- | --- | --- |
| Shopping cart | `cart:items`, `cart:discount`, `cart:total` | Total does not match item list / active promotions |
| Account and permissions | `user:profile`, `user:roles`, `policy:version` | Applies revoked permissions alongside fresh user profile |
| Product | `product:detail`, `price`, `availability` | Allows ordering under stale availability state |
| Lists and counts | `query:page`, `query:total`, `query:facets` | Page returns 20 items yet count/facets reflect a different query snapshot |
| Summary reports | `sales:daily`, `refunds:daily`, `net:daily` | Net total disagrees with gross sales minus refunds |
| Multi-service data | `catalog`, `pricing`, `inventory` | Data has independent versions lacking a shared snapshot |

Not every mixed-version combination is a business bug. Showing an older product description for a few seconds may be fine; using mismatched pricing or authorization status to **make transactional decisions** may not be acceptable. Start from the **consistency contract**, not the technology choice.

## 2. Define Consistency Boundaries Before Designing Keys

Every related dataset needs a clear answer: **which fields must be observed from the same valid state?**

### 2.1. Common Requirement Levels

| Requirement | Practical meaning | Initial approach |
| --- | --- | --- |
| **Per-entry consistency** | Each value self-contains fields consistent within its own load | Store each value as one unit; per-entry version/TTL |
| **Snapshot consistency for a set** | Parts of one response share one confirmed snapshot/version | Cache entire aggregate or versioned snapshot |
| **Bounded freshness** | Allows stale results within a published window | TTL + event invalidation/revalidation; monitor staleness |
| **Read-your-writes** | After an update, client sees its own change | Session routing/overlay or post-commit source reads |
| **Strong consistency at decision** | Must never decide from state conflicting with source | Transactions/conditional checks at authoritative source |

A display view can tolerate eventual consistency, while the order placement endpoint must still **verify price, stock, and acceptance rules at the source** via transactions or the appropriate domain protocol.

**Never use a cache as the final authority for a critical invariant** when only the authoritative source serializes concurrent updates.

### 2.2. Write Testable Invariants

For a shopping cart:

```text
total = sum(item.quantity × item.unitPrice) - discount + shipping
```

For this formula to hold, clarify:

- Were `items` and `discount` computed from the same cart state?
- Is unit price a locked *quote* or a live price that can change?
- At which milestone must "valid total" hold: display time or order confirmation?
- Is the cache allowed to return inconsistent combinations for a few seconds?

If the invariant must always hold on responses, caching `items`, `discount`, and `total` under separate keys with no version binding is error-prone.

## 3. Types of Divergence to Distinguish

### 3.1. Read Skew: Combining Values from Two Points in Time

Suppose the source transitions:

```text
Snapshot S10: (price=990000, available=true)
Snapshot S11: (price=1090000, available=false)
```

A request might read:

```text
price     = 1090000 (S11)
available = true    (S10)
```

This is **read skew / fractured read**: values were assembled from two distinct points in time. If the invariant requires price and status to be published together, this response is invalid.

### 3.2. Partial Invalidation

After a source transaction, the consumer deletes `price` yet forgets `availability`. The next read loads the new price while availability still comes from stale cache. Both keys can have **unexpired TTLs**, yet only one refreshed.

### 3.3. Stale Refill After Invalidation

```text
T1  Request A misses cache, begins reading snapshot S10
T2  Source commits snapshot S11
T3  Consumer invalidates related keys
T4  Request A finishes slowly and writes S10 values to cache
T5  Request B reads key containing S10 data
```

**Correctly deleting multiple keys after commit is still insufficient** if an old load task can write back. Versions/generations, conditional updates, or source checks are needed depending on the contract.

### 3.4. Duplicate and Out-of-Order Events

A consumer may receive `S12` before `S11`; if the handler writes the `S11` payload, cache regresses. If handlers only `DEL`, data may reload unnecessarily while still needing stale-refill protection.

### 3.5. L1 and L2 Out of Sync

One instance holds `price S10` in **Caffeine L1**, Redis L2 updated to `S11`, and another instance holds `availability S11`. If a read path mixes tiers without a consistency contract, results vary by request routing.

**TTL, eviction, and cache hits are not snapshot proofs.** They are lifecycle and performance properties.

## 4. Distinguishing Types of Versions

In multi-key designs, "version" often refers to different concepts:

| Type | Scope | Usage |
| --- | --- | --- |
| `schemaVersion` | How keys/values serialize | Distinguishes cache contracts, e.g. `product-view:v3` |
| `entityVersion` | One entity, e.g. `product SKU-123` | Prevents version regression on that entity |
| `aggregateVersion` | One business aggregate, e.g. cart | Binds fields originating from the same update |
| `snapshotId` | A snapshot issued by the source | References data fragments belonging to one snapshot |
| `groupGeneration` | Group of cache/query keys potentially affected | Moves readers to a new key generation after invalidation |
| `indexVersion` | Search index or materialized view | Ties search results to the built index milestone |

### 4.1. Never Compare Versions Across Independent Sources

For example, `catalogVersion=42` and `inventoryVersion=108` are two sequences **with separate scopes**. You cannot conclude version 108 is "globally newer" than version 42.

When assembling data from multiple services, you can store a **version vector**:

```json
{
  "versions": {
    "catalog": 42,
    "pricing": 15,
    "inventory": 108
  }
}
```

A version vector records observed states; it **does not prove those states were read within one distributed transaction**. Achieving a shared snapshot requires source-supported mechanisms or an explicitly designed coordination protocol.

### 4.2. Metadata Must Also Be Consistent with Payload

An anti-pattern:

1. Read `price` from database at S10.
2. Another transaction commits S11.
3. Separately read `version=11`.
4. Cache S10's price tagged with `version=11`.

Readers will think the value came from S11. Fetch payload and version from **the same consistent source snapshot**, e.g., within one query or appropriately isolated transaction. Simply tagging a timestamp at cache-write time does not fix this skew.

## 5. Approach 1: Combine Co-Consistent Fields into One Cache Entry

When fields truly form one **unit of reading**, the least complex option is usually caching **one aggregate/snapshot** instead of splitting across multiple keys.

Example:

```text
catalog:prod:product-view:v3:tenant-42:sku-SKU-123
```

Value:

```json
{
  "schemaVersion": 3,
  "aggregateVersion": 11,
  "sourceUpdatedAt": "2026-12-05T03:05:00Z",
  "cachedAt": "2026-12-05T03:05:02Z",
  "data": {
    "sku": "SKU-123",
    "name": "Mechanical Keyboard",
    "price": 1090000,
    "available": false
  }
}
```

Writing a new value atomically to the same key ensures readers get **all old or all new** at entry level, instead of mixing fields mid-update.

**Mandatory condition:** the **combined value** itself must be constructed from a valid source snapshot. If the app combines three inconsistent source queries and saves them as one JSON blob, atomic cache writes simply preserve **an already wrong result intact**.

### 5.1. Pros

- Simple read path: one lookup, one value, one version.
- Atomic value replacement at key scope in suitable providers.
- Eliminates field mixing from partial multi-entry updates.
- Easy to set aggregate TTL/invalidation and test invariants.

### 5.2. Trade-offs

- Changing one field can force reloading/reserializing **the entire aggregate**.
- Large values consume memory, bandwidth, network, and serialization CPU.
- If only a small slice is read often, storing everything can be wasteful.
- Shared data appearing across multiple aggregates still needs cross-copy invalidation.
- Shared TTL may be dictated by the fastest-changing field.

**Selection rule:** prefer one key when **a group is read/changed as a unit**, size is reasonable, and the source can supply a consistent snapshot. Do not cram everything into a giant blob just to dodge consistency design.

## 6. Approach 2: Immutable Fragments Sharing a `snapshotId`

When fragments must live under **separate keys** due to size or access patterns, store them under **versioned key names**, then publish a **pointer to the active snapshot**.

Example for aggregate `SKU-123`:

```text
product:{tenant-42:SKU-123}:detail:s11
product:{tenant-42:SKU-123}:price:s11
product:{tenant-42:SKU-123}:availability:s11
product:{tenant-42:SKU-123}:active-snapshot  -> 11
```

**Convention:** `s11` is a source-issued snapshot meaningful across all three fragments. `{tenant-42:SKU-123}` in Redis Cluster keys is a **hash tag**, placing all keys sharing the braced substring in the same hash slot. It does not alter access control or TTL.

### 6.1. Snapshot Publish Flow

1. At the authoritative source, produce snapshot S11 satisfying contract invariants.
2. Write all S11 fragments into cache suffixed with `:s11`; **do not publish** snapshot 11 to readers yet.
3. Verify required fragments were written per reliability requirements.
4. Only then update the **active-snapshot pointer** from S10 to S11 with anti-regression guards.
5. Set retention/TTL on old fragments long enough for active readers, with bounded cleanup/memory limits.

```mermaid
flowchart TD
    A[Source commit and build snapshot S11] --> B[Write immutable fragments :s11]
    B --> C{All required fragments ready?}
    C -->|No| D[Do not publish yet; retry or read source]
    C -->|Yes| E[Conditionally switch active snapshot S10 to S11]
    E --> F[New readers pick snapshot S11]
    F --> G[Read :s11 fragments]
    G --> H{All fragments present and version valid?}
    H -->|Yes| I[Assemble response from S11]
    H -->|No| J[Cache miss, bounded retry or read source]
```

**Critical warning:** never mix fragments from `S10`, `S11`, and `S12` merely because each happened to exist in cache. Readers must **assemble matching `snapshotId`s** and handle missing fragments explicitly.

### 6.2. Why Does the Pointer Need Anti-Regression Protection?

If worker B publishes S11 first, and slower worker A finishes S10 later and resets the pointer to S10, readers roll back to the old snapshot.

Require a condition like:

```text
publish(candidateVersion) only if candidateVersion > activeVersion
```

This is valid only when versions **increase monotonically within the same aggregate**, issued by a trusted source. For opaque snapshot IDs, never compare `>` arbitrarily; use a dedicated sequence or coordinated state.

The `active-snapshot` pointer must not be randomly evicted/reset if doing so would let an old writer republish S10. If the pointer disappears, readers should run a **source recovery procedure**, never arbitrarily pick "the smallest snapshot found in cache."

### 6.3. Does Reading the Pointer Once Guarantee Always Fresh?

No. A reader can read pointer S10 right before the publisher flips to S11, then load all S10 fragments and return **a stale yet internally consistent snapshot**. That fits bounded eventual consistency, **not** a promise that "every request starting after commit sees S11."

You can re-read the pointer after fetching fragments and retry if it changed. That narrows one race window yet **does not create cross-source-and-cache strong consistency**. Immediate-decision needs still require verifying at the source.

### 6.4. Retention and Capacity Limits

If the pointer switches to S11 while S10 fragments expire immediately, a reader already reading S10 gets a **cache miss**. That isn't wrong as long as the reader **never mixes in S11 fragments**, and instead retries/reads source per policy.

However, keeping all old snapshots forever grows memory linearly with updates:

```text
Memory ≈ retained snapshots × size per snapshot
```

Cap retained versions, TTLs, cleanup past max reader duration, and track bytes consumed by old snapshots. Fragment TTLs must not exceed freshness budgets solely to accommodate slow readers; define explicitly **how long old snapshots may be served**.

## 7. Approach 3: Using Generations to Avoid Reading Invalidated Keys

For lists, search results, or multi-variant query caches, pre-packaging one complete snapshot isn't always practical. **Group generations** switch readers onto a new namespace:

```text
catalog:prod:gen:tenant-42:category-keyboards = 17

Before update:
catalog:prod:category:v2:tenant-42:keyboards:g17:page-1

After source change and generation bump to 18:
catalog:prod:category:v2:tenant-42:keyboards:g18:page-1
```

Readers knowing `g18` will never hit `g17` results, even if an old request writes late into `g17`. This mitigates **stale refills** on query results.

### 7.1. When Generations Alone Are Insufficient

- If L1 caches generation 17 too long, readers still pick the old key.
- If the source/search index hasn't caught up to the update, `g18` readers can populate **stale data from the secondary source**.
- If a response combines two groups with differing generations, the result can still lack a common snapshot.
- If generation metadata resets/gets lost, old generation keys can be reused.
- If redelivered events run `INCR` repeatedly, caches cool unnecessarily: **`INCR` is atomic, not idempotent**.

Generations govern **which keysets are valid to read**; they do not automatically provide atomic transactions across sources or across all data groups.

### 7.2. One Event Affecting Multiple Groups

A product moves from category A → B. You may need to bump generations for **both A and B**. If A succeeds and B fails, you must retry B without marking the entire event done. Persist per-`(eventId, group)` progress, make handling idempotent, and ACK only upon full completion. Across multiple Redis Cluster slots, no automatic multi-group atomic transaction exists.

## 8. Approach 4: Dependency-Based Invalidation and Bounded TTL

When fragments do not require strict snapshots yet need reasonable freshness, use **group invalidation**:

```text
On ProductUpdated(SKU-123):
  evict product detail key
  evict product price view
  evict product availability view
  evict affected category/search query groups
```

Practical challenges to solve:

- **Indirect dependencies:** price changes affect price-sorted lists, price-range facets, and promotion summaries.
- **Old and new groups:** category A → B changes must affect both A and B.
- **Multiple keys/instances:** deleting Redis alone does not clear Caffeine L1s across JVMs.
- **Lost or delayed events:** TTLs shorten old copy lifetimes, yet cannot guarantee immediacy after commit.
- **In-flight loads:** can still refill stale data after events cleared the cache.

Per-key TTLs can also **expire asynchronously**; one key refreshes while another still sits within TTL. Hence TTL cannot replace snapshots/versions when multi-key invariants are mandatory.

### 8.1. Never Scan the Entire Keyspace per Change

In Redis, avoid `KEYS pattern` on production request paths to find related keys. `SCAN` iterates incrementally yet **does not make scanning and deleting an atomic transaction**, nor does it tell which queries actually depended on the edited record.

Prefer exact-key invalidation, group generations, bounded reverse-dependency indexes, or restructuring cache layout—chosen by workload and required precision.

## 9. Authoritative Source: Where Final Invariants Must Be Protected

Suppose price and availability update inside a transactional database:

```sql
BEGIN;

UPDATE product_offer
SET price = 1090000,
    available = FALSE,
    version = version + 1
WHERE tenant_id = 42
  AND sku = 'SKU-123';

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type
) VALUES (
    'evt-42',
    'PRODUCT_OFFER',
    'SKU-123',
    'OFFER_UPDATED'
);

COMMIT;
```

This SQL is illustrative; table names, data types, and `event_id`/version generation must fit your real system. When data update and outbox insert share **the same transaction**, commit persists both together; rollback prevents unconfirmed business changes from being published.

After commit, a publisher reads the outbox and emits events. Cache consumers can see duplicates or lag, requiring idempotency, versions, and retries. **Database transactions do not automatically form atomic transactions with Redis/Caffeine.**

### 9.1. Reading Consistent Snapshots from the Database

When the source lives in one database, read all related fields in **one query**:

```sql
SELECT price, available, version
FROM product_offer
WHERE tenant_id = 42 AND sku = 'SKU-123';
```

Across multiple tables, read within a transaction at a matching isolation level. Actual isolation and consistency depend on the DB engine; **never assume multiple SELECTs under default `READ COMMITTED` always observe the same snapshot**.

Across independent services, a catalog service transaction does not cover the inventory service. Critical business decisions require proper domain protocols—such as checking and reserving stock at the authoritative inventory service and confirming at commit time.

### 9.2. Never Base Transactional Decisions Solely on Combined Views

A displayed `price=1090000, available=true` response can serve UX under a published stale policy. Yet **order placement** must reconfirm price/stock/promotions at the authoritative sources per business rules. Caches accelerate reads, never replacing transactions in owning systems.

## 10. Redis: Multi-Key Atomicity Only Within Supported Boundaries

Redis processes commands on a single server atomically at command scope; `MULTI/EXEC` or Lua scripts cover supported operation groups. Distinguish three levels:

1. **Atomicity of one Redis operation.**
2. **Matching business snapshot/version.**
3. **Atomicity between Redis and the source database.**

These three levels **are not equivalent**.

### 10.1. Reading Two Keys and Risk of Intermediate State

```text
GET product:SKU-123:price
GET product:SKU-123:available
```

If a writer modifies one key **between the two GETs**, the reader gets two different generations. Even if the writer wrote both keys atomically, **two separate GETs are not an atomic snapshot read** because a writer can commit between them.

When keys share a hash slot and writers always update the group atomically, a single `MGET` reads them in one atomic Redis command:

```text
MGET product:{tenant-42:SKU-123}:price product:{tenant-42:SKU-123}:available
```

This prevents another Redis writer from interleaving between two GETs **during that MGET**, yet cannot fix a source that produced inconsistent values or writers violating the update contract.

### 10.2. Updating a Group Atomically in Redis

Illustrative example:

```text
MULTI
SET product:{tenant-42:SKU-123}:price 1090000 EX 300
SET product:{tenant-42:SKU-123}:available false EX 300
SET product:{tenant-42:SKU-123}:version 11 EX 300
EXEC
```

In Redis Cluster, keys inside one multi-key command/transaction must share **the same hash slot**. The hash tag routes all three keys to one slot; it does not synchronize keys across slots or clusters.

**Note:** `MULTI/EXEC` protects a command sequence on one server/slot from interleaving clients, yet is not a full database rollback mechanism: an execution error on one command does not necessarily roll back prior executed commands. Validate inputs and handle errors carefully.

A reader running **two separate GETs** can still read across a transaction boundary: reading `price` before `EXEC` and `available` after `EXEC`. Thus consistent reads require **defining the read method too**, such as a matching `MGET` or reading immutable snapshots.

### 10.3. Versioned Snapshot Technique Is Safer Than Scattered Updates

One option:

```text
product:{tenant-42:SKU-123}:snapshot:s10 = <aggregate JSON S10>
product:{tenant-42:SKU-123}:snapshot:s11 = <aggregate JSON S11>
product:{tenant-42:SKU-123}:active = 11
```

Write the entire S11 snapshot first; only after success publish the pointer. Readers pick one snapshot version and read **one intact value** instead of mixing fragments. If a snapshot is missing or expired, report a miss and reload per policy—**never silently patch in leftovers from S10**.

When multiple writers publish, use **atomic compare-and-set / version fencing** on the pointer. Never let a slow writer call `SET active 10` after 11 is published. If pointer metadata is lost, recover from the authoritative source.

### 10.4. Limits of Redis Cluster and Clocks

- Multi-key transactions/Lua require checking **hash slots**; never assume cross-shard atomicity.
- Cramming too many groups under one hash tag creates **hot slots** and poor load balance.
- Independent TTLs can expire fragments of one snapshot at different times; readers must handle misses.
- Redis replication/failover, persistence, and eviction can lose control metadata if unprotected.
- An atomic Redis update script **does not prove the database committed** or search indexes synced.

## 11. Caffeine: Atomic Single-Value Updates, No Cross-Instance Transactions

Caffeine fits JVM-local caching. When needing a consistent product snapshot, a practical choice is storing **one immutable object**:

```java
import java.math.BigDecimal;

public record ProductSnapshot(
        String sku,
        long sourceVersion,
        BigDecimal price,
        boolean available
) {}
```

Cache example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> snapshotCache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .build();

ProductSnapshot current = snapshotCache.get(
        "tenant-42:SKU-123",
        key -> repository.loadConsistentSnapshot(
                "42", "SKU-123"));
```

`repository.loadConsistentSnapshot(...)` is a hypothetical domain API that **must** return the snapshot and matching `sourceVersion` from the source. Caffeine runs only one mapping computation per key on **that cache object** when loaded via `get(key, mappingFunction)`, yet does not stop other JVMs from loading the same key concurrently.

If the app instead uses multiple caches:

```text
detailCache.getIfPresent(key)
priceCache.getIfPresent(key)
stockCache.getIfPresent(key)
```

then three separate reads **are not guaranteed by Caffeine to form one snapshot**. Thread-safety of **each cache object** differs from atomicity across three caches.

Handling updates across instances requires invalidation events, versions/generations, or sharing one snapshot in L2. Caffeine does not emit invalidations to other instances automatically.

### 11.1. From Source Result to Cache: Preventing Regression

Suppose request A loads `S10` slowly, while request B loads `S11` and caches it before A. If A then caches `S10`, the cache regresses.

With `sourceVersion` increasing monotonically per aggregate, use conditional updates:

```java
static void putIfNewer(
        Cache<String, ProductSnapshot> cache,
        String key,
        ProductSnapshot candidate) {

    cache.asMap().compute(key, (ignored, existing) -> {
        if (existing == null
                || candidate.sourceVersion()
                   > existing.sourceVersion()) {
            return candidate;
        }
        return existing;
    });
}
```

This guards writes **inside one Caffeine cache object**, not across JVMs, other caches, or deleted entities whose deletion version disappeared from cache. DELETE/RESTORE and post-eviction races require tombstones, generations, or source verification.

## 12. Spring Cache: Method Cache Config Does Not Create Cross-Key Snapshots

With Spring Cache, you can cache **one composite response** by key:

```java
@Cacheable(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProductSnapshot(
        String tenantId, String sku) {
    return repository.loadConsistentSnapshot(tenantId, sku);
}
```

In production designs, extend keys/prefixes for application, environment, tenant, locale, and permissions when they affect output. `@Cacheable` manages lookup/storage per configuration, yet **cannot make `repository.loadConsistentSnapshot` consistent** if that method reads across sources lacking a shared snapshot.

When source changes must invalidate the entry:

```java
@CacheEvict(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public void evictProductSnapshot(
        String tenantId, String sku) {
    // Eviction via CacheManager/provider.
}
```

Limitations:

- `@CacheEvict` is a cache operation, **not automatically atomic with database transactions**.
- Using separate cache names for `price`, `stock`, and `detail` with multiple evict annotations **does not create a multi-key transaction**.
- Under standard Spring proxies, self-invocation can bypass cache interceptors; test real call paths.
- `CaffeineCacheManager` caches only in-instance; `RedisCacheManager` uses shared Redis yet remains subject to source and Redis consistency limits.
- `@TransactionalEventListener(phase = AFTER_COMMIT)` supports in-process post-commit actions, **not replacing transactional outbox** if crash-durable event delivery is needed.

You need a business service layer defining aggregates/snapshots, versions, invalidation groups, and fallbacks rather than expecting annotations to infer invariants.

## 13. Handling Updates, Events, and Partial Failures

A common flow:

```mermaid
flowchart TD
    A[Receive aggregate update command] --> B[Source transaction updates data and outbox]
    B --> C{Commit succeeded?}
    C -->|No| D[Rollback; do not publish new version]
    C -->|Yes| E[Outbox publisher emits AggregateChanged]
    E --> F[Consumer checks eventId and sourceVersion]
    F --> G[Invalidate group or publish new snapshot]
    G --> H[Notify L1 and manage generations]
    H --> I[ACK per committed completion level]
```

**Transactional outbox** records business changes and event rows in the same source transaction, narrowing the "commit succeeded yet no event emitted" window. Publishers and consumers can still duplicate deliveries; idempotency and retries are required.

### 13.1. What Happens When Only Part of Invalidation Succeeds?

Suppose a category change A → B must evict:

- Product detail.
- Category A lists.
- Category B lists.
- Aggregate count/facet queries.

If deleting detail and A succeeds yet B fails, never ACK claiming **"entire event processed."** Track per-`(eventId, group)` progress, retry the unfinished parts, or bump a broader group's generation where appropriate.

### 13.2. Duplicates, Reordering, and Stale Refills

- **Duplicates:** the same `eventId` can arrive twice; repeated deletes mostly cause misses, whereas repeated generation increments cool the cache unnecessarily.
- **Reordering:** newer versions arrive before older ones. Never overwrite new payloads with old ones.
- **Skipping intermediate events:** if an item moves A → B then B → C, processing only B → C and dropping A → B can leave **group A un-invalidated**.
- **Stale refills:** requests populate old results after invalidation; use versioned keys/fences or conditional reads where needed.
- **Deletes:** old reads must not resurrect deleted records when forbidden; consider tombstones/deletion versions.

Distinguish **safely ignoring older events on detail caches** from **ignoring older events on list/filter caches**. For lists, an older event may carry a group change that the newer event does not cover.

### 13.3. Cache Stampede After Group Invalidation

When one product change invalidates thousands of query keys, concurrent misses can flood the database/search index. Mitigations:

- Per-key single-flight within suitable coordination scope.
- Cap concurrent refreshes/loads with backpressure and timeouts.
- TTL jitter staying within freshness budgets.
- Selective warming of hot queries/aggregates after snapshot publication if measurably beneficial.
- Avoid invalidating wider than needed without sacrificing correctness.

## 14. Strategies When Data Lives Across Multiple Services

One unified `aggregateVersion` is not always possible across catalog, pricing, and inventory. Each service has its own ownership, update cadence, and transactions.

A composite API can track:

```json
{
  "product": {
    "source": "catalog",
    "version": 42
  },
  "price": {
    "source": "pricing",
    "version": 15
  },
  "availability": {
    "source": "inventory",
    "version": 108
  }
}
```

Keep per-part versions for **traceability**, and agree on rules:

- Display responses may show prices/stock lagged within a defined interval.
- At transaction confirmation, APIs must verify and commit at authoritative owning services per business protocols.
- If a system-wide snapshot is required, use global snapshot/version support from the sources; never treat each service's *wall-clock* timestamp as proof of a shared snapshot.
- When no shared snapshot is possible, return explicit statuses like `ESTIMATED`, `PENDING`, or `NEEDS_REVALIDATION` if contract permits, instead of promising strong consistency.

A version vector only tells **which versions were used**. It does not create atomic commits, distributed transactions, or read-your-writes.

## 15. Choosing Solutions by Requirements and Cost

| Context | Option to try | Trade-offs / cautions |
| --- | --- | --- |
| Small related fields always read together | **Single aggregate cache key** | Rewrites/reloads entire value when one field changes |
| Large fragments accessed separately with shared `snapshotId` | **Versioned immutable fragments + pointer** | Publication control, retaining old versions, handling missing fragments |
| Many list/search queries sharing group invalidation | **Per-group generation** + TTL | Generation metadata, old-key bytes, cold misses |
| Few, exact dependent keys | **Evict by group / exact keys** | Partial failures, stale refills, multiple instances |
| Data needing only bounded freshness | **TTL + event invalidation/revalidation** | Accepts published staleness window |
| Data from multiple independent sources | **Per-source versions + composition contract** | No automatic system-wide atomic snapshot |
| Strict transactional decisions | **Read/commit at authoritative source** | May raise latency; never use cache in place of consistency logic |

### 15.1. Pre-Implementation Checklist

1. Define **business invariants** and max allowed staleness per endpoint.
2. List **all cache keys/tiers** forming each response and their data sources.
3. Choose a **shared version** scope if available; never force independent version numbers into one.
4. Pick the **unit of publication**: single entry, snapshot, or generation.
5. Specify how reads stay on **one snapshot**; do not design only atomic writes.
6. Define behavior on **cache miss, missing fragment, expired TTL, or Redis error**.
7. Specify **`eventId`, retries, idempotency, deduplication, and ACK** for invalidation.
8. Test reversed update orders, late slow-loader fills, DELETE/RESTORE, and multiple instances.
9. Set RAM/TTL caps for old fragments, old generation keys, and control metadata.
10. Measure origin QPS/latency reduction **alongside correctness**, not hit ratio alone.

## 16. Testing Multi-Key Consistency Bugs

### 16.1. Scenario Matrix

| Scenario | Condition to verify |
| --- | --- |
| New price arrives before new availability | Never returns combinations breaking invariants when contract requires snapshots |
| Two fragments with same version pulled from different source snapshots | Never mislabeled; data and version come from one snapshot |
| Reader reads pointer S10 right before S11 publishes | Returns consistent S10 or retries per policy; never mixes S10/S11 |
| S10 fragment expires mid-read | Cache miss/retry, never patches from S11 |
| Slow writer S10 finishes after S11 published | Pointer never regresses |
| Redis updates multiple keys yet reader uses separate GETs | Flags cross-transaction read risk; switch to consistent read contract |
| Keys sit in different Redis Cluster hash slots | Never claims unsupported multi-key atomicity |
| Invalidation event arrives late or duplicated | Never writes stale payloads or over-increments generations |
| Consumer clears L2 while L1 retains stale entry | Notifications/versions/TTLs satisfy SLA |
| Category changes A → B → C, events out of order | Group A never misses invalidation |
| Cache full evicts one fragment | Response assembly detects missing fragment |
| Database / search index returns stale data | Cache TTL/versions are never assumed to have fixed the source |
| Source updating concurrently | Source commit/decision path preserves invariants |
| Distributed service disconnected | Safe fallback or error; never fakes strong snapshots |

### 16.2. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| **Composite consistency violation rate** | Share of responses failing invariants/version alignment |
| **Snapshot mismatch/retry rate** | Frequency readers detect fragments from differing snapshots |
| **Stale served / freshness lag** | Staleness measured against trusted source benchmarks |
| **Cache hit ratio by domain/tier** | Cache benefit without blending in broken composite responses |
| **Origin QPS and reload rate** | Source load from misses, refreshes, mismatch retries, or invalidation |
| **p50/p95/p99 response latency** | Cost paid for synchronization and verification |
| **Generation / pointer regression count** | Indicator that control metadata went backward |
| **Outbox/event backlog & invalidation lag** | Speed of propagating updates to readers |
| **Old snapshot count/bytes** | Capacity consumed by old fragments/versions |
| **Partial invalidation failures** | Groups/keys remaining un-invalidated after events |
| **Stampede / duplicate loads** | Concurrent requests reloading when a group rotates |

**Never create metric labels per `userId`, `eventId`, or cache key**: cardinality explodes. Log/trace safely by sampled IDs while aggregating metrics by domain, environment, cache type, and status.

### 16.3. Controlled Comparison Experiments

Under identical workloads, compare:

- **Design A:** separate caches for `price` and `availability`, read via two independent lookups.
- **Design B:** one versioned `ProductSnapshot` loaded from one source snapshot.
- **Design C:** fragments with `snapshotId` and a conditionally published pointer.

Run concurrent writes and inject delays between steps; measure invariant violation rates, origin QPS, memory, p95/p99, and retry counts. Higher hit counts that serve mismatched composites are not a successful optimization.

## 17. Case Exercise

A ticketing service displays trip info:

```text
trip:42:detail       -> {name: "Trip A", version: 7}
trip:42:fare         -> {amount: 350000, version: 7}
trip:42:seat-status  -> {open: true, version: 7}
```

A source transaction simultaneously updates the fare to **420,000 VND** and seat availability to **false**, emitting **aggregateVersion=8**. To speed up reads, the app currently stores three separate keys in Redis, with Caffeine L1 per instance.

**Questions:**

1. If `fare=version 8` while `seat-status=version 7`, which divergence occurs?
2. When all keys still have 2 minutes of TTL left, does that prove a response assembled from them is valid?
3. If **display-only** tolerates 30s staleness, what simple design curbs divergence? If **confirming a ticket purchase**, where must checks live?
4. If the API always needs all three parts together, why can one `TripSnapshot` cache entry be simpler than three separate keys?
5. If three fragments are mandatory, describe the sequence for writing `:s8` and updating `active-snapshot`.
6. A request picked snapshot 7, yet fragment `seat-status:s7` was evicted. Should it combine with `seat-status:s8` to fill in the response?
7. If slow writer S7 arrives after writer S8, how do you stop `active` from reverting from 8 to 7?
8. Does a Redis transaction writing all three keys ensure two separate `GET`s always see matching versions?
9. If the three keys map to two different Redis Cluster hash slots, can you assume a single `MULTI/EXEC` or multi-key script updates them atomically?
10. If Redis L2 published snapshot 8 while one Caffeine instance still returns snapshot 7, what extra mechanism is needed?
11. With independent catalog, pricing, and inventory services, does holding versions `(42, 15, 108)` guarantee a system-wide snapshot?
12. Which metrics prove the new design preserves invariants without blowing up origin QPS and p99?

**Suggested answers:**

- This is **read skew / fractured read**, mixing a new fare with an old availability status.
- No. TTL never verifies relationships among entries or source state.
- For UI, use an aggregate snapshot/version, TTL, and event invalidation; for ticket confirmation, verify/commit conditions at the authoritative source.
- One entry reads/writes the combined value under one key; still ensure the snapshot is **built consistently from the source**.
- Write all `:s8` fragments from the same snapshot, verify readiness, then **conditionally publish pointer 8**; never publish with missing fragments.
- No. Retry / re-read source per contract; mixing S7 and S8 breaks snapshot consistency.
- Use monotonically increasing versions and **atomic** pointer compare-and-write, with source recovery if pointer vanishes.
- No. Two GETs can still execute on opposite sides of the writer's transaction boundary.
- No. Multi-key commands in Redis Cluster obey hash-slot constraints; align slots or change storage/coordination model.
- Broadcast invalidation, L1 generations/versions, suitable TTLs, or coordinated snapshot reads from L2.
- No. Those are three versions from three independent sources, requiring separate consistency/transaction contracts.
- Track composite consistency violations, snapshot mismatches, stale served, origin QPS, p95/p99, cache hits, old snapshot bytes, and invalidation lag.

## Key Takeaways

**Multi-key consistency does not emerge automatically just because each key has TTL, versions, and successful writes.** Define business invariants and snapshot boundaries first; if fields are read as a unit, prefer caching **one aggregate value**. When multiple keys are required, use **immutable fragments tagged with `snapshotId` and a conditionally published pointer**, or **generations** so readers avoid invalidated keysets. Group invalidation and TTL help yet do not replace snapshots; Redis atomic updates do not equal source transactions, especially in Redis Cluster or multi-service architectures. Caffeine and Spring Cache manage copies, without automatically ensuring multi-instance or multi-source consistency. Finally, validate with **race scenarios, partial failures, staleness, memory, latency, and origin load**, while keeping critical business decisions at the authoritative source.
