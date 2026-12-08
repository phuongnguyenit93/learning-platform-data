# Cache Penetration, Negative Caching, and Membership Filters

## 1. The Problem: Querying Non-Existent Keys

In a system using Redis as a cache in front of a database, the standard read flow is **cache-aside**: the application checks Redis, queries the database (DB) on a miss, and caches the result for subsequent reads. This works well for keys that exist. However, if a product ID does not exist, neither Redis nor the DB holds a record. Every subsequent request goes straight to the DB again.

**Cache penetration** occurs when requests for non-existent data bypass the cache layer and repeatedly hit the backing storage. It can happen organically from dead links, mistyped IDs, or ID-scanning bots, or maliciously during an attack sending invalid keys. Adding Redis RAM or extending TTLs on *existing* records does nothing for keys that *never existed*.

Example: `GET /products/p-999999` looks up a non-existent product. At 50,000 requests/minute without caching absent outcomes, the DB absorbs nearly 50,000 queries/minute that all return "not found". If requests cycle through 50,000 distinct random IDs, caching a single ID will not shield the DB either.

This lesson in the Redis **Cache Design** chapter covers identifying both absent-query patterns, choosing **negative caching** or **membership filters**, and integrating them with Redis, TTLs, rate limiting, and update pipelines—while properly handling DB errors, mutations, and authorization.

### Distinguishing Other Cache Incidents

| Phenomenon | Characteristics | Core Mitigation |
| --- | --- | --- |
| **Cache penetration** | Repeated queries for non-existent IDs; Redis misses, DB has no row | Negative caching, input validation, membership filter, rate limiting |
| **Cache breakdown / hot-key expiration** | An **existing**, very hot key expires and concurrent requests hit DB | Single-flight, short mutex, proactive or async refresh |
| **Cache stampede** | Many concurrent requests rebuild data simultaneously after a miss | Request coalescing, reload locking, stale-while-revalidate when allowed |
| **Cache avalanche** | Many keys expire together or Redis goes down, flooding DB | TTL jitter, staggered refreshes, DB protection and Redis redundancy |

These issues can overlap: concurrent first-time queries for a missing ID cause both penetration and duplicate load. Thus negative caching protects **subsequent requests**, while single-flight protects the **initial concurrent burst**.

## 2. Negative Caching: Caching "Not Found" Outcomes

**Negative caching** stores the absent lookup outcome with a sentinel marker and a short TTL. Subsequent requests for that same key avoid hitting the DB immediately.

For example, reserving a Redis namespace for tenant `t42` products:

```redis
# Illustrates a key confirmed absent by the DB.
SET cache:product:t42:p999 "__NOT_FOUND__" EX 45 NX
GET cache:product:t42:p999
# "__NOT_FOUND__"
TTL cache:product:t42:p999
```

`EX 45` sets a 45-second TTL; `NX` writes the sentinel only if the key is absent, helping avoid overwriting an already-cached positive entry. Application code must distinguish three Redis states:

| `GET` Result | Meaning | Action |
| --- | --- | --- |
| Key absent (`nil`) | Cache miss; existence unknown | Check membership filter or query DB |
| `__NOT_FOUND__` | DB confirmed absence during a prior lookup | Return not-found without querying DB |
| Serialized product data | Positive cache hit | Deserialize and return per authorization policy |

**Never overload `nil` to represent both "cache miss" and "DB has no record."** Use a distinct sentinel or typed wrapper such as `{ "kind": "NOT_FOUND" }`. Sentinels must never collide with valid payloads. A valid JSON `null` value must also be separated from errors and misses.

### TTL and Data Freshness

Negative caching always risks returning "not found" briefly after a new product is created until the sentinel expires. Therefore:

- Write negative cache entries only when the authoritative source confirms **absence** (DB returned no row). Never cache sentinels on DB timeouts, Redis errors, network failures, or `5xx` responses.
- Keep TTL short per consistency needs, e.g., **30–60 seconds** when records may be created anytime. This range is illustrative, not universal. Positive entries can use longer TTLs, such as 5–15 minutes.
- Add small **jitter** to spread expirations (e.g., randomized 30–60s negative TTL).
- When creating or restoring a product, **delete the sentinel** for that key after the DB write succeeds; for stricter consistency, coordinate cache writes or use versioned keys so stale readers cannot re-write the sentinel post-deletion.
- Never conflate error causes: "does not exist," "forbidden," and "DB failed" are distinct outcomes. Only negative-cache `404` when the app confirms record absence, while still enforcing authorization checks.

Negative caching excels when a small set of missing keys is queried repeatedly. If bots send millions of unique random IDs, each first request still reaches the DB and Redis accumulates millions of sentinel keys. That scenario calls for **input filtering, membership filters, and rate limiting**.

## 3. Membership Filters: Asking "Could This ID Exist?"

A membership filter is a compact data structure answering whether an element **might belong to a set** or **definitely does not belong**. With Redis, the common choices are **Bloom filters** and **Cuckoo filters**.

Place the filter between Redis cache and the DB. For a properly built, updated, and verified Bloom filter:

- `mightContain(id) = false`: the ID is definitely absent from the indexed set; skip the DB.
- `mightContain(id) = true`: the ID **might** exist; still check cache/DB for actual data. This can be a **false positive** (filter says "maybe," DB says absent).

A standard Bloom filter **has zero algorithmic false negatives** for IDs properly inserted and unmodified. However, real systems can still return false "not found" results if the initial build missed rows, DB inserts did not update the filter, namespaces/hashes mismatched, or filters swapped out of sync. Therefore, only use negative filter results to skip the DB once the filter is ready and **complete** for the active dataset. Otherwise, let queries proceed to the DB (*fail open*).

### Combined Read Flow

```mermaid
flowchart TD
    A["ID read request"] --> B{"Valid input?"}
    B -- "No" --> X["Return input error or block per policy"]
    B -- "Yes" --> C{"Redis cache entry?"}
    C -- "Data" --> P["Return data after auth check"]
    C -- "Negative sentinel" --> N["Return not found"]
    C -- "Cache miss / Redis error" --> D{"Filter ready and trusted?"}
    D -- "Yes" --> E{"Filter: might exist?"}
    E -- "No" --> N
    E -- "Yes" --> F["Query DB"]
    D -- "No" --> F
    F --> G{"DB has record?"}
    G -- "Yes" --> H["Write positive cache with TTL"]
    H --> P
    G -- "No" --> I["Write negative cache with short TTL"]
    I --> N
    F -- "Error" --> J["Return error / run designed fallback"]
```

You can check the filter before the cache to shield Redis from nonsensical keys, though this architecture checks **cache first** to serve hot items and existing sentinels rapidly. Exact ordering depends on latency and operational cost; invariant rules are **never treat "might exist" as proof of existence**, and never let an unready filter return `404`.

## 4. How Does a Bloom Filter Work?

A Bloom filter maintains an `m`-bit **bit array** with `k` hash functions. On insertion, the ID hashes to `k` positions and sets those bits to `1`. On lookup, if **any required bit is `0`**, the ID was definitely never added; if **all bits are `1`**, the ID might have been added—or those bits were set by other IDs.

You cannot enumerate original IDs from a standard Bloom filter. It stores no product payloads, cannot replace the DB, and **does not support safe deletion by clearing bits to `0`** because multiple elements share bit positions.

For `n` expected elements and target false-positive probability `p`, approximate optimal sizing is:

\[
m = -\frac{n \ln p}{(\ln 2)^2}, \qquad k = \frac{m}{n}\ln 2
\]

For **1,000,000** IDs at a **1%** target false-positive rate:

- `m` is roughly **9.6 million bits**, or **1.2 MB** for the raw bit array (excluding metadata, Redis overhead, and allocator padding).
- `k` is roughly **7** hash functions per ID.
- Exceeding design capacity drives the false-positive rate up. Monitor fill count or use a scalable filter variant supported by your stack.

False positives carry a **performance cost**, not data loss: requests reach the DB even though the ID is absent. By contrast, false negatives caused by an out-of-sync filter are a **correctness bug**: the app returns `404` for an existing record.

### Trying RedisBloom

If your Redis deployment supports **RedisBloom** commands (via module or compatible distribution):

```redis
# error_rate = 0.01; capacity = 1000000 IDs.
BF.RESERVE filter:product:t42 0.01 1000000

# Add IDs confirmed in the membership set.
BF.ADD filter:product:t42 p100
BF.ADD filter:product:t42 p101

# 1 = might belong to set; 0 = definitely not added.
BF.EXISTS filter:product:t42 p100
BF.EXISTS filter:product:t42 p999
```

`BF.RESERVE` creates a new filter and errors if the key exists; manage versioned names and initialization cleanly. `BF.*` commands are **not available in every Redis installation**; verify availability before depending on them. Never use an incompletely populated filter to reject requests on `0`.

## 5. Cuckoo Filters and When to Consider Them

A **Cuckoo filter** stores element fingerprints inside buckets; it also has false positives and supports element deletion, suiting dynamic membership sets. In return, insertion, expansion, and capacity management differ from Bloom filters; insertions can fail or require configured resizing.

```redis
# Requires RedisBloom Cuckoo command support.
CF.RESERVE filter:active-product:t42 100000
CF.ADD filter:active-product:t42 p100
CF.EXISTS filter:active-product:t42 p100
CF.DEL filter:active-product:t42 p100
```

**Delete only when certain the element was actually inserted.** Never call `CF.DEL` solely because `CF.EXISTS` returned `1`: that could be a false positive, and deleting another item's colliding fingerprint introduces false negatives. You need reliable membership state tracking additions, deletions, and insertion failures.

| Criterion | Bloom Filter | Cuckoo Filter |
| --- | --- | --- |
| Fast "definitely not" / "maybe" check | Yes | Yes |
| False positives | Yes | Yes |
| Per-item deletion | Standard Bloom does not support safely | Supported, provided real membership is tracked and deletions controlled |
| Best fit | Large, mostly append-only ID sets; versioned rebuilds | Frequently changing sets needing both additions and removals |
| Operations | Easy bit-array sizing; monitor item count | Monitor load factor, insert/delete failures, and resizing |

Choose based on churn rate, false-positive tolerance, memory limits, sync pipelines, and features available in your Redis cluster—not algorithm hype.

## 6. Java Implementation Sketch

Below is **Java pseudocode** illustrating branching and call ordering; `cache`, `filter`, `repository`, and `encode/decode` map to your Redis client (e.g., Lettuce or Spring Data Redis), DB layer, and serialization logic.

```java
Optional<Product> getProduct(String tenantIdFromAuth, String productId) {
    // Allow only canonical ID format; derive tenant from auth context.
    if (!productId.matches("[A-Za-z0-9_-]{1,64}")) {
        return Optional.empty(); // API may return HTTP 400 instead of 404.
    }

    String key = "cache:product:" + tenantIdFromAuth + ":" + productId;
    String cached = cache.tryGet(key); // null on cache miss or Redis error.

    if ("__NOT_FOUND__".equals(cached)) {
        return Optional.empty();
    }
    if (cached != null) {
        return Optional.of(decodeProduct(cached));
    }

    // ready is true only when filter is complete and synced with DB.
    if (filter.isTrustedFor(tenantIdFromAuth)) {
        Optional<Boolean> maybeExists = filter.tryMightContain(
            tenantIdFromAuth, productId
        );
        // Optional.empty() indicates filter error: continue to DB.
        if (maybeExists.isPresent() && !maybeExists.get()) {
            return Optional.empty();
        }
    }

    Optional<Product> dbResult = repository.findByTenantAndId(
        tenantIdFromAuth, productId
    );
    if (dbResult.isPresent()) {
        cache.trySet(key, encodeProduct(dbResult.get()), positiveTtlWithJitter());
    } else {
        // Confirm DB query succeeded cleanly with NOT_FOUND before caching.
        cache.trySetIfAbsent(key, "__NOT_FOUND__", negativeTtlWithJitter());
    }
    return dbResult;
}
```

Here `tryGet`, `trySet`, `trySetIfAbsent`, and `tryMightContain` **fail open** when cache or filter components err: fall through to the DB instead of fabricating absence. Propagate genuine DB errors rather than turning them into `Optional.empty()`. Always enforce authorization at the appropriate tier even on positive Redis hits.

Each tenant needs isolated key and filter namespaces, or safe composite tenant+ID encoding. Share cached entries across users only when access policies allow; never treat filter membership as proof the caller is authorized to view a resource.

### Concurrent Reads and Writes

Suppose Request A queries the DB and sees a product absent while Request B just created it. If A reaches sentinel `SET` after B deletes the cache, absence can be written back. `SET ... NX` only prevents overwriting a **key still present at SET time**; it cannot prevent writing into a deleted slot. Systems requiring strong consistency need per-key synchronization, versioned keys, or version checks before cache writes. When eventual consistency suffices, short negative TTLs and invalidation events bound stale exposure.

## 7. Keeping the Filter Synced with Data Changes

This governs whether rejecting DB queries via the filter is safe.

**Initial build from existing data:** scan all valid IDs from a consistent DB snapshot/watermark into a new versioned filter, e.g., `filter:product:t42:v5`. Apply concurrent changes from a replayable stream while building. Flip `activeFilterVersion` to `v5` only after proving completeness and catch-up. Until then, cache misses must pass through to the DB.

**On creation:** ensure the new ID enters the filter before negative filter checks are allowed to block reads for that ID. Either insert into the filter before publishing the record (if the DB insert later rolls back, it causes only a temporary false positive), or use transactional event streaming and **temporarily bypass negative rejections** during the sync lag window. Emitting post-commit events while letting the old filter reject reads causes system-level false negatives.

**On deletion:** Bloom filters retain deleted IDs, raising false positives without causing false negatives for live items; rebuild periodically to reclaim space. Cuckoo filters can delete, provided deletion events are accurate and never remove IDs that still exist. Invalidate both positive and negative caches for deleted IDs.

**When the filter errors, is lost, rebuilding, or lagging:** mark it untrusted; route cache misses to the DB shielded by rate limiting, single-flight, and circuit breakers. Monitor sync lag continuously, and never mark a filter "ready" merely because `BF.EXISTS` succeeds.

## 8. Practical Defenses Beyond Cache and Filters

Negative caching and membership filters alone do not neutralize all abusive or malformed traffic costs:

| Defense Layer | Effect | Key Limitation |
| --- | --- | --- |
| Input schema / ID format checks | Rejects malformed IDs before touching Redis or DB | Syntactically valid IDs can still be absent |
| Rate limits by identity, IP, tenant, or behavior | Curbs ID enumeration and abusive bursts | Must avoid blocking legitimate users behind proxies/NAT |
| Short-TTL negative cache | Blocks repeated lookups for the same absent ID | Continuous random IDs fill memory and still miss once |
| Complete Bloom/Cuckoo filter | Filters out most missing IDs pre-DB | False positives hit DB; sync lag causes false rejections |
| Single-flight on misses | Coalesces concurrent misses for one ID | Does not stop floods of distinct IDs |
| DB connection caps, timeouts, backpressure | Prevents cascading overload | Increases controlled failures under heavy load |

For multi-tenant APIs or sensitive resources, bind cache keys and filters strictly to tenant. Avoid logging raw IDs, emails, or personal data unless authorized and necessary; prefer aggregated metrics and obfuscated identifiers.

## 9. Estimating Effectiveness on a Concrete Scenario

Suppose a product read service receives **100,000 requests/minute** for non-existent IDs, mostly distinct; Redis holds no sentinels for them yet.

| Design | Theoretical DB Queries for This Traffic |
| --- | --- |
| Cache only existing products | Nearly 100,000/min |
| Add negative cache, but each ID appears once | Still nearly 100,000/min on first hit, plus many short-TTL keys |
| Add complete filter, 1% target false positive | ~1,000/min if observed FP tracks ~1%; negatives skip DB |

These estimates intentionally omit errors, ID skew, duplicate arrivals, capacity-induced FP drift, filter overhead, and other safeguards. The 1% rate is a **statistical design target**, not a per-minute guarantee. If invalid IDs repeat heavily, negative caching shines; if most missing keys are random one-offs, membership filters deliver much larger gains.

### Metrics to Monitor

Track `positive_cache_hit`, `negative_cache_hit`, `cache_miss`, `filter_reject`, `filter_maybe`, DB query count, P95/P99 latency, DB not-found rate, active sentinel count, and Redis memory usage separately. For the filter, track inserted item count, capacity, observed false-positive rate verified against DB outcomes, sync lag, and `ready` state.

Alert on **DB not-found spikes**, filter over-capacity, rising false-positive rates, or stalled change sync. High `404` volume alone does not prove an attack; correlate ID patterns, rate, tenant, traffic source, and product context.

## 10. Cases to Test Before Production

| Scenario | Expected Correct Behavior |
| --- | --- |
| Valid ID present in DB | First call may miss and load DB; subsequent calls get positive cache hit |
| Valid ID absent in DB | Complete filter rejects directly; or DB returns not-found and writes sentinel |
| Same absent ID called repeatedly | After first miss, negative cache hit; DB untouched until TTL expires |
| Flood of random IDs | DB shielded by filter, input checks, and rate limits; Redis avoids unbounded sentinel bloat |
| New record created with previously missing ID | Negative cache cleared/versioned; filter includes ID before rejecting reads |
| DB timeout or connection error | Returns error or fallback; never creates `NOT_FOUND` sentinel |
| Redis/filter unavailable or rebuilding | Falls back to rate-limited DB path; never returns `404` just because filter lacks the ID |
| Concurrent read and write on same ID | Sentinel never overwrites new data; eventual consistency stays within bound |
| Same `productId` across two tenants | Cache and filter strictly isolated; filter never substitutes for auth checks |

Specifically test data mutations **during filter rebuilds** and record creation occurring between a DB miss and sentinel write—two edge cases easily missed by single-threaded Redis tests.

## 11. Decision Guidelines

When invalid IDs **repeat frequently**, start with short-TTL negative caching, write-time invalidation, and key-count monitoring. When invalid IDs have **high cardinality/randomness**, add a membership filter backed by complete initialization and reliable sync, plus input validation and rate limiting. For high-churn sets, consider a Cuckoo filter or carefully controlled sync, failing open whenever state is uncertain. Where immediate consistency post-creation is mandatory, resolve DB–filter–cache races before letting filters reject queries.

Core principle: **negative caching remembers confirmed absences; membership filters screen likely candidates before spending DB queries**. Pairing both is safe only when cache misses stay distinct from not-found outcomes, errors fail open properly, and filters never omit live records.
