# Region-Wide Cache Invalidation and Blast Radius

## 1. When Is Region-Wide Cache Invalidation Needed?

In a cached system, **invalidation** makes stored data no longer usable as a valid cache result. If one product changes price, the application may only need to delete the entry for that product. However, if **pricing rules across an entire category change**, identifying each affected key can be difficult or error-prone. In such cases, one option is **region-wide invalidation** (or *clear cache*).

A **cache region** (or *named cache*) is a collection of data entries managed under a logical scope, such as `productDetails`, `pricingRules`, or `searchResults`. **Region-wide clearing** means every entry in that region must be treated as no longer usable. Implementation may physically delete entries, mark them invalid, or rotate the keyspace version so old entries are no longer looked up.

In the **DATA_CACHING** module, the goal is to reduce latency and data-source load while controlling correctness, freshness, and capacity. Therefore, clearing a whole region is not merely "freeing memory": it helps prevent serving stale data, yet also spikes cache misses, latency, and database load immediately afterward.

After this lesson, you should be able to:

1. Distinguish clearing **one key**, **one cache region**, **a group of regions**, and **the entire cache store**.
2. Identify the actual blast radius of a delete command across Caffeine, Redis, Spring Cache, and multi-tier setups.
3. Recognize risks: deleting unrelated data, overloading the origin, and read/write races that bring stale data back.
4. Know when to clear a whole region versus using selective invalidation, TTL, or key versioning.
5. Design execution, observability, and recovery procedures aligned with operational requirements.

## 2. Distinguishing Invalidation Levels

Suppose an e-commerce application has the following cache regions:

```text
productDetails
  SKU-42 -> product 42 data
  SKU-99 -> product 99 data

productPrices
  SKU-42:VND -> product 42 price in VND
  SKU-99:VND -> product 99 price in VND

searchResults
  keyword=keyboard&page=1 -> result list
```

| Operation | Meaning | Use Case |
| --- | --- | --- |
| **Single-key delete** | Only entry `productPrices["SKU-42:VND"]` is invalidated | One product's price changes |
| **Key-group delete** | Delete keys related to an entity, tenant, or version | Updating both price and currency variants of one product |
| **Region-wide clear** | Every entry in `productPrices` is invalidated | Replacing the entire pricing algorithm or rule table |
| **Multi-region clear** | Simultaneously invalidate `productPrices`, `searchResults`, etc. | Update affects multiple derived data formats |
| **Full cache-store wipe** | Can affect even unrelated data | Use only intentionally with strictly controlled scope |

**A cache region name does not necessarily match a database name, Redis database, JVM, or application.** For instance, Spring Cache uses the name `productPrices` to select a logical region via `CacheManager`; Redis may store entries of that region as multiple prefixed keys. A region-clear command in Spring Cache **does not mean** wiping every Redis key on the instance.

### 2.1. The Word "Clear" Can Mean Two Different Operations

At the API contract level, `clear()` typically asks for the cache region to return to a state with no usable entries. However, provider implementations vary significantly:

- **Physical deletion:** scanning or deleting entries inside the storage structure.
- **Key-generation rotation:** incrementing a version so new reads can no longer access entries from the old version; old keys may continue occupying memory until TTL/cleanup removes them.

In distributed caches, "entries are no longer used" must also account for in-flight requests, replicas across machines, and local cache tiers. A successful API return is only meaningful under the provider's guarantees and completion semantics.

## 3. Blast Radius: More Important Than the Command Name

A common operational mistake is assuming that calling `clear()` in one process automatically clears caches everywhere. To determine the real impact, identify **where data is stored** and **who uses that region**.

| Architecture / Storage Location | What Can the Delete Command Affect? | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Caffeine in JVM A | The cache region inside JVM A | JVMs B and C still hold their own copies |
| Redis shared by multiple apps | Keys matching the region/namespace targeted by the operation | Local L1 caches on each app are not automatically cleaned |
| Spring Cache with one `CacheManager` | The named cache in that manager/provider | Same-named caches in another manager or app are not necessarily deleted |
| Multiple logical regions sharing Redis | Keys belonging to the region by prefix/config convention | Data outside the region stays intact if scope is properly bounded |
| Two-tier cache L1 (local) + L2 (Redis) | Whichever tier receives the invalidation signal | Clearing L2 does not automatically purge old values in L1 |
| Multi-region / cluster | Depends on replication, partitioning, and propagation | No default simultaneous global cutover across the system |

Consider an example with two application instances:

```mermaid
flowchart LR
    Client["Client"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["L1 Cache A (Caffeine)"]
    B --> L1B["L1 Cache B (Caffeine)"]
    A --> R["Shared Redis L2"]
    B --> R
    R -. "Miss" .-> DB["Database"]
```

If App A calls `L1A.invalidateAll()`, L1A is cleared while L1B and Redis may still retain data. If you delete the relevant keys in Redis, both L1 caches can still serve stale data. To achieve a shared consistency target, you need an invalidation flow covering **all tiers capable of serving data**, or a versioning mechanism governing reads from those tiers.

### 3.1. Pre-Clear Scope Checklist

Before rolling out a region-wide clear, answer:

- **What is the logical region?** Cache name, key prefix convention, data type, and origin of values.
- **Who shares it?** One method, the whole application, multiple services, different tenants, or different environments?
- **Where do copies reside?** JVM, Redis, browser cache, CDN, gateway, or another service's cache?
- **Are there tenant boundaries?** Is clearing across all tenants genuinely the business intent?
- **When does the new region take effect?** Immediately upon ACK, after all copies receive the signal, or after reading the new version?
- **Can it reload safely?** Does the data source have capacity when most requests miss together?

If you do not know the answers, do not assume a `clear` command is "global" or "safe."

## 4. Region-Wide Clearing Can Trigger a Large Cache Miss Spike

Suppose an API has a steady load of **1,000 cache lookups/sec**, a 95% hit rate, and each miss requires one database read (simplified for illustration):

```text
Before clear:
  1,000 lookups/sec x (1 - 0.95) = 50 DB reads/sec

Right after clear, assuming hit rate temporarily drops to 20%:
  1,000 lookups/sec x (1 - 0.20) = 800 DB reads/sec

Assumed DB read load increase:
  800 / 50 = 16x
```

The 16x figure **is not a default forecast**. Actual load depends on key distribution, warm-up speed, single-flight, loading mechanics, and queries per miss. Nevertheless, the example shows why region-wide clearing can elevate p95/p99 latency, bottleneck the database, or trigger a **cache stampede**.

### 4.1. Thundering Herd After Clearing

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Cache
    participant A as Many requests
    participant DB as Database
    O->>C: Clear region productDetails
    Note over C: All old entries are no longer valid
    A->>C: GET same hot key K
    C-->>A: MISS
    A->>DB: Many requests run SELECT K concurrently
    DB-->>A: Returns data, potentially overloaded
    A->>C: Reload K
```

If many concurrent requests read the same hot key right after clearing, they can all hit the database together. Mitigations to consider:

1. **Single-flight / loading coalescing:** within the same consistency scope, only one request loads a key and shares the result with waiting requests.
2. **Rate-limited warm-up:** pre-populate hot keys once source data is confirmed to be the right version; do not blindly reload everything regardless of cost.
3. **Staged or key-group deletion:** reduce miss peaks if the business allows partial updates.
4. **Rate limiting and backpressure:** protect the source when the cache suddenly loses hits.
5. **TTL jitter or proper refresh schedules:** avoid simultaneous mass expiration when TTL is used as a supporting mechanism.

Load-shedding measures **must not violate correctness requirements**. For example, after a permission revocation requiring immediate effect, do not keep serving cached old permissions just to keep hit rates high.

## 5. When Should You Clear an Entire Region?

Region-wide clearing is valuable when the affected key set is large, hard to enumerate accurately, or carries a high risk of omission.

| Situation | Approach Worth Considering | Rationale |
| --- | --- | --- |
| One product renamed | Invalidate that product key and related derived results | Keep unrelated entries to avoid mass misses |
| Global pricing rules change | Clear pricing region or rotate region namespace version | Many old results are no longer trustworthy |
| Incompatible cache value schema change | Version keys/namespaces with an old-entry cleanup plan | New deploys should not read old representations |
| One tenant bulk-updates data | Clear **that tenant's** namespace if separable | Avoid wiping cache for other tenants |
| Access permission revoked | Broadly scoped invalidation plus authoritative permission checks | Cannot rely solely on long TTLs for safety |
| Fixing a derived-data bug | Clear affected output region after fixing source or loader | Forces next load to compute with corrected logic |
| Just want to "free RAM" | Use capacity limits and appropriate eviction | Region clearing may only cause pointless reload load |

The question is not just **how many keys are deleted**, but also **which values can be regenerated accurately**, **when the new data is ready**, and **who bears the cost of the cache miss wave**.

## 6. Caffeine: Clearing an Entire Local Cache Region

Caffeine is an in-process Java cache. For a cache holding product data:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

products.put("SKU-42", new ProductDto("SKU-42", "Mechanical Keyboard"));
products.put("SKU-99", new ProductDto("SKU-99", "Wireless Mouse"));

// Delete a single entry:
products.invalidate("SKU-42");

// Invalidate all entries in this cache object:
products.invalidateAll();
```

This snippet assumes `ProductDto` is a project-defined type. `invalidateAll()` affects **the current `products` cache object**. If the application has multiple cache objects, it does not clear them automatically. If the service runs three replicas with three separate Caffeine caches, calling it on one replica does not propagate to the other two.

Caffeine also exposes `asMap()`, but when clearing, prefer the dedicated API and understand how it interacts with in-flight loads. **Invalidation does not automatically cancel external database queries already running**, nor does it guarantee all in-flight requests read the same snapshot.

### 6.1. Per-Instance Cache Regions

Example:

```text
App A / JVM A: productDetails -> [SKU-42, SKU-99]
App B / JVM B: productDetails -> [SKU-42, SKU-77]

App A: invalidateAll()

Expected local result:
App A / JVM A: productDetails -> []
App B / JVM B: productDetails -> [SKU-42, SKU-77]  (invalidation not yet received)
```

For all instances to invalidate together, emit an **invalidation event** carrying region name and version so each instance receives it and clears its local cache. Account for disconnected instances, late/duplicate events, and restarts; without a mechanism to catch up to the new version, an instance may keep serving stale data.

## 7. Spring Cache: `@CacheEvict(allEntries = true)`

Spring Cache provides an abstraction over cache providers. With `@CacheEvict`, you can request deleting one entry or all entries in a named region:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

public class ProductCacheAdministration {

    // Clear the cache region named productDetails:
    @CacheEvict(cacheNames = "productDetails", allEntries = true)
    public void invalidateProductDetails() {
        // Business-triggered invalidation point.
    }

    // Clear multiple specified regions:
    @Caching(evict = {
        @CacheEvict(cacheNames = "productDetails", allEntries = true),
        @CacheEvict(cacheNames = "productPrices", allEntries = true)
    })
    public void invalidateCatalogDerivedData() {
        // Business-triggered invalidation point.
    }
}
```

When caching is enabled and the call passes through the Spring interceptor:

- `allEntries = true` requests clearing **the entire named region** in the relevant `CacheManager`; it does not mean clearing every region in the application.
- Unless `beforeInvocation = true` is specified, eviction usually runs **after the method completes successfully**. If the method fails, post-invocation eviction may not run.
- `beforeInvocation = true` executes the eviction request **before invoking the method**, even if the method subsequently throws. This carries different semantics and needs careful review.
- Identical cache names do not imply shared data across two distinct `CacheManager` beans. When configuring multiple managers, specify the exact target manager and provider.
- Annotations rely on interceptors/proxies; self-invocation within the same object may bypass the interceptor in standard proxy configurations.

**Transaction issue:** if the cache is cleared before the database commits, another reader may miss and reload old data before commit. Conversely, if the transaction commits and cache deletion fails, stale data remains. Do not assume placing `@Transactional` next to `@CacheEvict` automatically creates an atomic transaction across the database and all caches. When needed, design post-commit invalidation, an outbox, or a durable retryable event mechanism paired with data versioning.

The final behavior of `clear()` depends on Spring Cache's backing provider. With Caffeine, it is typically an in-JVM operation. With Redis, it involves deleting keys that Redis Cache identifies as belonging to the region; cost, atomicity, and scope must be checked against your Spring Data Redis version and `CacheWriter` configuration.

## 8. Redis: Delete the Right Namespace Instead of Wiping the Whole Instance

In Redis, logical cache regions are typically represented by **key prefixes**, for example:

```text
productDetails::SKU-42
productDetails::SKU-99
productPrices::SKU-42:VND
session::user-17
```

If you need to invalidate the `productDetails` region, the target is **keys belonging to that region**; `productPrices` and `session` keys are out of scope.

### 8.1. Commands With Different Scopes

| Command / Approach | Effect | Remarks |
| --- | --- | --- |
| `DEL productDetails::SKU-42` | One known key | Can block on large values depending on size and data type |
| `UNLINK productDetails::SKU-42` | Unlinks key to reclaim memory asynchronously as appropriate | Useful for large values; still a per-key operation |
| `SCAN ... MATCH productDetails::*` and delete found keys | Keys found matching pattern | Must iterate cursor to completion; not an atomic snapshot |
| Provider API `Cache.clear()` | Region recognized by provider | Inspect prefix, clear strategy, version, and cost |
| `FLUSHDB` | Keys in current Redis database per command scope | **Far broader** than one logical cache region |
| `FLUSHALL` | Keys across all databases on target Redis instance/scope | **Never use in place of clearing one application region** |

In Redis Cluster, available databases and key routing differ from standalone Redis; scan/delete operations must account for nodes/shards. Never assume running `SCAN` on one node observes the entire cluster.

### 8.2. Example Key Discovery With SCAN

```redis
# Illustrative example: fetch one batch of keys matching the logical region
SCAN 0 MATCH productDetails::* COUNT 100

# For keys verified to belong to the region:
UNLINK productDetails::SKU-42 productDetails::SKU-99
```

**These two commands alone are not a complete deletion procedure.** `SCAN` returns a cursor for the next iteration; you must loop until the cursor returns to 0. `COUNT` is a work hint, not a promise of exactly 100 keys. During scanning, new keys can appear or old keys can change; hence **SCAN followed by UNLINK does not create an atomic cutover** where all entries in the region vanish simultaneously. You must explicitly design handling for concurrent writes, shards, deletion rate, and retries.

Before operating on live data, verify the prefix does not collide with another region/tenant; run an estimation/sampling step first, batch in small chunks, and monitor Redis latency. Avoid using `KEYS` to scan the entire keyspace under heavy production traffic just to clear a region; one synchronous scan can cause an outage.

### 8.3. Which Prefix Does Spring's Redis Cache Use?

Spring Data Redis may prepend the region name to keys or use custom naming configurations. One app may use `productDetails::SKU-42`, while another uses tenant- or version-prefixed keys. **Never guess the prefix string from `cacheNames` without inspecting the actual configuration.**

When invalidating a whole region via Spring Cache, prefer the configured cache interface so key-generation logic is not duplicated across places. When designing for scale, check how your Redis cache writer clears a region: some use pattern scans, some configure batch SCAN strategies depending on version/driver; never assume clear is cheap or atomic.

## 9. Namespace Versioning: Logical Invalidation Instead of Immediate Deletion

When a region holds millions of keys, physically deleting every entry can take time, spike Redis load, and complicate concurrent reads/writes. An alternative is **versioned namespaces** or **generation-based invalidation**.

Example:

```text
Current generation of productDetails: v7

Old keys:
  productDetails:v7:SKU-42
  productDetails:v7:SKU-99

Data rule changes:
  activeGeneration(productDetails) = v8

All new accesses use:
  productDetails:v8:SKU-42
  productDetails:v8:SKU-99
```

Instead of immediately deleting every `v7` key, the application switches to the `v8` keyspace. `v7` entries are no longer read **once all readers use the active generation**. They can be reclaimed later by TTL or a controlled cleanup job.

```mermaid
flowchart LR
    A["Reader"] --> B["Fetch activeGeneration = v8"]
    B --> C["Build key productDetails:v8:SKU"]
    C --> D{"Cache has v8 key?"}
    D -->|Hit| E["Return v8 data"]
    D -->|Miss| F["Load from new source"]
    F --> G["Write to v8 region and return"]
    H["v7 keys"] -. "No longer used by v8 readers" .-> C
```

**Advantage:** switching a logical region with one version change can be faster than scanning the entire keyspace; old writes into `v7` do not directly pollute `v8`.

**Trade-offs and prerequisites:**

- **All readers and writers** must agree on how to obtain the version. If instances cache the old version locally for too long, the system can still return stale data.
- Changing versions requires a **reliable publishing authority** (a consistently managed generation value with propagation/verification) and a policy for in-flight requests.
- Switching versions does not physically delete old data; during the overlap period, **memory usage rises** until old generations are cleaned up.
- Set TTLs/cleanup for old generations and ensure generation names are never reused confusingly.
- If `v8` entries are still populated by an old loader or un-updated source data, **renaming keys does not make the data any more accurate**.

This strategy excels when changing cache schemas, computation formulas, or replacing an entire derived result set. However, it does not replace solving database freshness, access control, or version propagation across cache tiers.

## 10. Region-Wide Clearing Under Concurrent Requests: Race Conditions

Consider a cache-aside scenario where source data transitions from `V1` to `V2`:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant DB as Database
    participant W as Writer
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT
    W->>C: CLEAR whole region
    C-->>W: ACK
    R->>C: PUT K = V1
    Note over C: Old V1 entry is reloaded after clear
```

This is a **stale fill**: the clear succeeded, yet could not prevent a request that already read `V1` from writing `V1` back afterward. If the entry has a long TTL, the error can persist even though invalidation returned success.

Mitigations depending on consistency level:

1. **Version/generation barrier:** each clear advances the generation; old requests can only write to the old generation while new requests read only the new generation. Ensure readers do not use old versions past the allowed window.
2. **Data-level versioning:** attach a version number to data; allow put only if the version is no older than the known state, using atomic check-and-set at the right concurrency boundary.
3. **In-flight load coordination:** per-key single-flight, rejecting loads started before invalidation, or verifying generation before storing.
4. **Retryable post-commit events:** reduces the chance of missed invalidations when the source changes; alone, this does not eliminate stale fills without version protection.
5. **Bounded-staleness TTL:** provides an eventual recovery bound when an invalidation event is dropped; does not guarantee immediate freshness.

Another variant occurs when instances receive the clear event **at different times**: instance A sees the new version while B still serves data from the old version. If the business requires a synchronized cutover, you need an explicit protocol governing when values may be served, participant acknowledgment, and handling disconnected nodes. In typical systems, cache **eventual consistency** is acceptable if the staleness bound is defined.

## 11. Tenant, Environment, and Permission Boundaries

Deletion scope must mirror data access scope:

```text
products:prod:tenant-A:v8:SKU-42
products:prod:tenant-B:v8:SKU-42
products:staging:tenant-A:v8:SKU-42
```

In this example, clearing `products:prod:tenant-A:*` is appropriate only if the requirement is specifically updating tenant A's production data. Clearing all of `products:*` can affect tenant B and even staging if they share the same Redis store, even if triggered from a tenant A admin feature.

Clarify:

- **Key namespace:** does it separate environment, service, logical region, tenant, and version?
- **Execution privileges:** who is allowed to clear an entire region; does the operation require audit logs and rate limits?
- **Infrastructure access scope:** which keys can the Redis account or application delete under granted permissions?
- **Business enforcement:** if a permission change must take effect immediately, check permissions at an authoritative source and design suitable invalidation rather than relying on cache as the sole decision point.

Key prefixes help reduce mistakes, but **a prefix alone does not enforce authorization**. Restrict execution privileges and validate inputs if an admin API accepts region names, tenants, or deletion patterns.

## 12. Operational Procedure for Controlled Region-Wide Clearing

For a wide-impact event that is not an extreme emergency, a reference workflow:

| Step | Action | Expectation to Verify |
| --- | --- | --- |
| 1. Identify root cause | Which source or computation logic changed? | Only truly dependent regions need invalidation |
| 2. Lock down scope | List cache names, providers, tenants, instances, tiers, environments | No bleed into other regions or tenants |
| 3. Confirm source readiness | New data committed or new loader properly deployed | Misses will not regenerate old results |
| 4. Estimate load | Current hit rate, hot key count, DB headroom, cache size | Limits and origin-protection measures in place |
| 5. Execute invalidation | Call region API, emit events, or rotate generation | Monitor errors, timeouts, and per-scope results |
| 6. Verify convergence | Sample-read affected keys across tiers/instances | Pre-change values no longer served within committed window |
| 7. Monitor recovery | Miss rate, DB QPS, latency, refill backlog | No thundering herd exceeding thresholds |
| 8. Clean up and record | Clean old generation, audit event, impact stats | No leftover old data causing memory exhaustion |

### Distinguishing "Cleared" From "Region Serving New Data"

After `clear()`, a test `get(K)` typically gets a miss. Yet if the loader immediately produces `V1` because the database hasn't committed or one instance still runs old logic, the final outcome is still wrong. Success criteria should include **data returned after reload**, not only deletion command status.

Some deployments need `clear` to be **safely repeatable** upon timeout. If you do not know whether the prior request succeeded, retrying invalidation may delete freshly loaded valid entries. Balance retryability against resource cost; with generations, use a deterministic change ID/version instead of blindly incrementing generation on every retry.

## 13. Measuring Impact Instead of Counting Deleted Keys

When executing a clear, record metrics **before**, **during**, and **after** the event:

| Metric | Meaning |
| --- | --- |
| `invalidation_requests` / `failures` | Clear requests, errors, and retries |
| `invalidation_duration_ms` | Clear duration by provider, p95/p99 if repeated |
| `affected_regions` / `estimated_keys` | Intended change scope and estimated key count |
| `cache_hit_rate` / `cache_miss_rate` | Is the miss wave larger than expected? |
| `source_qps`, `source_errors` | Is the data source overloaded? |
| `api_latency_p95_p99` | Are users experiencing sharp latency spikes? |
| `refill_inflight` / `load_failures` | How many requests are reloading concurrently? |
| `served_stale_values` / `version_mismatch` | Was stale data served after invalidation? |
| `cache_memory_bytes` | Do old generations still occupy memory after cutover? |
| `propagation_lag_ms` | With multi-instance events, how long until copies receive the change? |

In observability design, attach an `invalidationId` or `generation` to logs of the operation, region name, scope, and timestamp. Avoid logging full key lists or sensitive data. In multi-tier systems, monitor L1 and L2 separately; a single aggregate hit rate can hide L1 still serving stale data.

### Recommended Tests

1. **Accurate scope:** write data to two regions/tenants, clear one region, verify the other remains usable.
2. **Multi-instance:** clear on A, check whether A/B/C behave consistently within propagation commitments.
3. **Stale fill:** have a reader load old data before the writer commits and clears, then write to cache late; confirm old values do not reappear outside committed limits.
4. **Concurrent load:** clear while many requests hit hot keys; measure origin QPS/latency and load coalescing.
5. **Failures and retries:** connection drops during clear, delayed events, or node restarts; verify the system adopts the right generation and recovers.
6. **Old-generation cleanup:** if using versioned namespaces, measure RAM occupied by unread generations.

## 14. Case Studies

**Scenario A — Pricing algorithm change.** After a new tax rule applies to all products, `productPrices` holds prices computed under the old rule. Since all prices are affected, clear the `productPrices` region or issue a new namespace version. Ensure the database or loader already uses the new rule, and prepare for the miss spike.

**Scenario B — Multiple replicas using Caffeine.** An application runs four JVMs, each maintaining its own `productDetails`. An admin calls `invalidateAll()` on JVM A. You cannot assume the other three JVMs are cleared. An invalidation event, versioning, or coordination mechanism reaching all members is required.

**Scenario C — Redis shared by multiple regions.** Redis stores `productDetails::*`, `productPrices::*`, and `session::*`. Clearing `productDetails` must never use `FLUSHALL`, as that would wipe session and pricing data too. Choose a properly scoped API, verify prefixes, and check access permissions.

**Scenario D — Two-tier cache.** Product entries in Redis L2 are cleared, but L1 Caffeine on one replica has not received the event. That replica can still return old copies. Clarify propagation mechanisms or require readers to validate a shared version before trusting L1.

### Self-Check Questions

1. **Concept:** What is the difference between deleting a single key and clearing an entire cache region? Why is region-wide clearing usually more expensive?
2. **Scope:** Does `@CacheEvict(cacheNames = "products", allEntries = true)` automatically clear every cache name in the application or the entire Redis instance?
3. **Multi-instance:** Why doesn't `Caffeine.invalidateAll()` on App A automatically clear the cache on App B?
4. **Redis:** What is the deletion-boundary difference between `SCAN ... MATCH prefix*` and `FLUSHDB`? Why doesn't SCAN + UNLINK automatically guarantee an atomic cutover?
5. **Correctness:** Why can a reader that fetched `V1` before clearing write `V1` back after the writer committed `V2`?
6. **Performance:** Moving from 1,000 lookups/s at 95% hit to 20% hit (assuming one DB read per miss), how does DB load change?
7. **Versioning:** What are the benefits and risks of switching from `productDetails:v7` to `productDetails:v8`?

**Suggested Answers:**

1. Deleting one key removes one entry; clearing a region affects every entry in that region and can cause many requests to miss simultaneously.
2. **No.** Only the `products` region selected in the relevant `CacheManager`/provider per configuration.
3. Caffeine is an in-process cache; a propagation channel or version contract is needed so other JVMs invalidate themselves.
4. SCAN finds pattern-matching keys for selective deletion but is not an atomic snapshot; FLUSHDB targets the entire current Redis database.
5. Because source reads and cache writes run asynchronously relative to commits and clears; versioning/generation or proper stale-fill control is required.
6. Under the assumptions, from 50 DB reads/s to 800 DB reads/s — a **16x** increase.
7. A new version stops reads of old entries without mass scan-and-delete; in return, there are costs for retaining old generations, propagating versions, and managing in-flight requests.

When designing invalidation for **DATA_CACHING**, pinpoint **which logical region must become invalid**, **which processes/cache tiers can serve results**, and **at what milestone the system commits to having switched to valid data**. A region-wide clear may look simple at the API level, yet post-command correctness and performance depend on reload behavior, concurrent operations, and real deployment scope.
