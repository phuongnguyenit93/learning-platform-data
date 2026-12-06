# Bounding Key Size, Value Size, and Entry Count

## Learning Objectives

After this lesson, you will be able to:

- Distinguish three separate limits: **cache key length**, **per-value size**, and **total stored entry count**.
- Estimate a memory budget from data size, entry count, metadata, overhead, and operational headroom.
- Design short, stable, context-complete keys while avoiding uncontrolled key growth.
- Choose entry-count or weight limits, time-to-live (TTL), eviction, and cache admission policies.
- Apply practical bounds in **Caffeine**, **Redis**, and **Spring Cache**; verify effectiveness using measured data.

## 1. Why Must Caches Be Bounded from Design Time?

In a DATA_CACHING system, caches lower latency and origin load. In return, caching consumes RAM, serialization CPU, network bandwidth, TTL management work, and effort to keep copies accurate and fresh. Cache memory is finite; fast lookups lose their value once the system constantly evicts, runs out of heap, or floods the database with fallback queries.

A cache entry can be represented simply as:

```text
cache entry
  key: "product:v2:tenant-9:42"
  value: { id: 42, name: "Bình nước", price: 125000, ... }
  metadata: TTL, management info, internal structures...
```

Three questions to separate:

| Limit | Unit | Risk If Ignored | Example App-Defined Policy |
| --- | --- | --- | --- |
| **Key size** | UTF-8 bytes / actual key bytes | Wastes memory, slows comparisons, hurts observability, may leak sensitive info | Reject keys longer than 256 bytes |
| **Value size** | Serialized bytes and in-memory footprint | One giant entry hogs RAM, spikes network latency and GC pauses | Skip caching JSON results larger than 64 KiB |
| **Entry count** (*cardinality*) | Distinct keys by time and scope | Many small values add up to massive RAM | Keep at most ~100,000 entries per local instance |

The numbers 256 bytes, 64 KiB, and 100,000 entries in the table are **merely examples of one application's policy**, not defaults or fixed recommendations for all Redis/Caffeine systems. Choose limits based on actual data, latency, and resources.

**TTL does not replace capacity bounds:** one million keys with a 5-minute TTL can still consume huge memory during those 5 minutes. Conversely, capacity limits can evict a key before its TTL expires.

## 2. Key Design: Short Yet True to Data Identity

A key is the address of a cached copy. Good keys **uniquely identify the readable content** and stay stable across equivalent requests. Shrinking keys by dropping critical fields returns wrong data, especially in multi-tenant systems.

### 2.1. Do Not Dump Full Payloads or Free-Form Queries into Keys

Example of a long, high-variance key:

```text
search:tenant-9:query=ao-khoac-nam-mua-dong-size-L:filter=...
  :sort=price_asc:page=4:trackingId=550e8400-e29b-41d4-a716-446655440000
```

If `trackingId` changes on every request without affecting the output, every request creates a brand-new key. The cache gets nearly zero hits while entry count and memory keep climbing.

Design guidelines:

1. Keep only **parameters that change the result**: tenant, permitted role/segment, filters, sort, page, language, currency...
2. **Canonicalize** equivalent parameters before building keys: sort filter fields stably; apply consistent defaults; canonicalize numbers, whitespace, or casing *only when business logic treats them as equivalent*.
3. For long queries, build a canonical string and compute a **stable hash** (e.g., SHA-256); include namespace and version to identify schema semantics.
4. Cap key length by **encoded byte count**, not Unicode character count alone.

Example identifier:

```text
search:v3:tenant-9:4d51d...<64 SHA-256 hex chars>
```

Here the hash covers the **entire** canonicalized search payload, including all result-affecting fields. SHA-256 keeps collision probability tiny, yet does not make inputs secret and **does not reduce the number of distinct queries**: one million filter combinations still produce one million keys. Never put access tokens, passwords, or unnecessary personal data directly into keys; hashing is also not an access control mechanism.

Remember to separate `tenantId` in the key from authorization checks: a tenant-scoped key does not prove the request is authorized for that tenant.

### 2.2. Measure Key Size in Bytes

For a UTF-8 string, byte length can exceed character count. Vietnamese diacritics, for example, take more bytes than ASCII characters. When enforcing Redis key limits, measure the exact bytes sent to Redis.

```java
import java.nio.charset.StandardCharsets;

String key = "product:v2:tenant-9:42";
int keyBytes = key.getBytes(StandardCharsets.UTF_8).length;

if (keyBytes > 256) {
    throw new IllegalArgumentException("Cache key exceeds app byte budget");
}
```

The 256-byte cap above is an **example application rule**, not a Redis technical limit. For distinct key families, define thresholds tailored to structure, identifiability, and debugging needs. Adding versions to namespaces (such as `product:v2`) prevents reading stale formats when value schemas evolve, yet adds extra keys during transitions; include that cost in your budget.

## 3. Bounding Values: A Single Oversized Entry Can Break the Budget

Cached values may be JSON strings, byte arrays, Java objects, or Redis Hashes. Their footprints **are not identical**:

- **Serialized size:** bytes sent over the network or stored in Redis after encoding.
- **In-memory footprint:** actual RAM of objects, keys, hash-table structures, allocators, and metadata. In Caffeine storing Java objects, footprint can be much larger than equivalent JSON.
- **Network/CPU cost:** bytes transferred, serialized/deserialized, or compressed/decompressed on hits and misses.

If an endpoint needs only a few fields yet caches an entire 10,000-product response, memory explodes and transfer latency rises. If each item is ~2 KiB, packing 10,000 items into one value creates ~**20 MiB of raw payload**, excluding metadata, encoding, and temporary buffers.

### 3.1. Choose Appropriate Data Granularity

| Option | Best When | Trade-Off |
| --- | --- | --- |
| Cache whole object | Data is small and read nearly in full | Editing one field can invalidate the whole object |
| Cache partial / projection | API needs only a few stable fields | More keys or queries if many projections are needed |
| Cache paginated list pages | Requests repeat identical pages and sort/filters | Filter/page combinations can grow unbounded |
| Cache aggregated data | Computation is expensive and inputs are fairly stable | Many upstream sources make invalidation harder |
| Skip caching oversized/rarely reused results | One-off exports, streamed responses | Next read queries the source again |

Measure value size distributions across **p50, p95, p99, and max**, as averages can hide a handful of huge values.

### 3.2. Admission: Not Every Result Deserves Caching

A policy might state: do not cache values over 64 KiB; cache at most 100 items per page; do not cache queries with excessive combinations or near-zero reuse. When skipping the cache, the request still returns valid data from source; you only forgo future hits.

Compressing large JSON before storing in Redis can save RAM/bandwidth, yet costs CPU, adds latency, and hinders inspection. For small values, compression can actually increase size. Measure around a size threshold rather than treating compression as a universal fix for oversized values.

When Caffeine caches Java objects rather than byte arrays, avoid mutating objects after caching while multiple requests read them. In-place mutation corrupts data and invalidates size weights recorded at write time.

## 4. Entry Count Depends on Key Cardinality

A cache with tiny values can still blow past its budget if it holds too many distinct keys.

Suppose display prices are cached by:

```text
displayPrice:{tenantId}:{productId}:{market}:{currency}
```

If theoretically there are **100 tenants × 4,000 products × 4 markets × 2 currencies**, the combination space is:

\[
100 \times 4{,}000 \times 4 \times 2 = 3{,}200{,}000\ \text{keys}
\]

Not all 3.2 million keys necessarily exist simultaneously: the **working set** is the active, live subset within the observation window. Even so, 3.2 million keys averaging 1 KiB payload equals ~3.05 GiB **for payload alone**, excluding keys, metadata, memory overhead, and replication.

Common drivers of cardinality explosion:

- Putting `timestamp`/requestId/random IDs into keys when responses do not depend on them.
- Caching search results across unbounded filter, sort, page, and locale combinations.
- Keying by `userId` for data identical across all users, keeping redundant per-user copies.
- Caching **not found** (*negative caching*) for endless nonexistent IDs generated by bots or bad requests.
- Bumping schemas without cleaning old-version keys, or spawning new keys before old TTLs expire.
- Multi-tenant shared resources with no per-tenant usage bounds.

A rough estimate when requests continually generate new keys:

\[
N_{\text{active}} \approx \lambda_{\text{new keys}} \times TTL
\]

At 500 new keys/second with a 300-second TTL, active entries can approach **150,000** (assuming no evictions and steady rate). At 2 KiB average total cost per entry, that reaches nearly 293 MiB before overhead outside those assumptions. This formula does not apply verbatim when keys are overwritten, expire lazily, refresh proactively, or hit capacity caps; use it to gauge cardinality growth, then verify with real metrics.

## 5. Memory Budgeting: Real Footprint Exceeds Value Sum

For planning, estimate:

\[
M_{\text{est}} = N \times (B_{\text{key}} + B_{\text{value}} + B_{\text{entry-overhead}})
\]

Where:

- `N`: concurrent entries to retain (working set);
- `B_key`: average key size in bytes;
- `B_value`: value size in the cache store;
- `B_entry-overhead`: estimated metadata/data-structure, allocator, and management overhead.

Example for **1,000,000 entries**:

| Component | Assumed Per Entry | Total |
| --- | ---: | ---: |
| Key | 60 bytes | 60 MB |
| Encoded value | 700 bytes | 700 MB |
| Metadata and overhead | 120 bytes | 120 MB |
| **Subtotal** | **880 bytes** | **880 MB (~839 MiB)** |

Adding **30% headroom** for data variance and unmodeled memory costs gives an initial plan of ~**1.144 GB (~1.07 GiB)** for this single copy. This is an **illustrative calculation**, not an exact measurement of Redis or Caffeine: overhead varies by data type, JVM, architecture, allocator, memory fragmentation, and storage layout.

If stored on **one Redis primary and one replica**, the system must budget memory for **two copies**, ~2.288 GB in the illustrative budget, excluding replication buffers and overhead. Never treat total cluster RAM as available budget **per node**. On Redis Cluster, inspect memory, key distribution, and evictions **per shard/node**.

### Budgets Must Cover Peak Conditions

Footprint grows from more than steady-state entry counts. Account for:

- Schema deployments where old and new versions coexist until old TTLs expire.
- Warm-up periods or miss storms spiking database load and reloaded data.
- Heavy-tailed value distributions where p99 is many times the average.
- Redis memory fragmentation and internal buffers; JVM object headers, references, management structures, and GC.
- Replicas, backups, persistence, and networking adding resource pressure beyond payload figures.

Treat memory budgets as **hypotheses to verify under realistic workloads**; adjust headroom from post-test measurements.

## 6. TTL, Eviction, and Size Limits Solve Different Problems

| Mechanism | What It Controls | What It Does Not Guarantee |
| --- | --- | --- |
| **TTL / expireAfterWrite** | Entries are not served past the configured lifetime policy | Does not strictly cap how many keys are created before expiration |
| **Entry count limit** | Keeps cache scale around a target entry count | Does not stop a single huge value |
| **Weight / byte limit** | Keeps estimated total weight within budget | Does not automatically reflect exact physical RAM |
| **Per-value limit** | Stops one entry from consuming excessive RAM/bandwidth | Does not bound total count of small entries |
| **Eviction policy** | Selects entries to drop when full or under defined rules | Does not replace invalidation when source data changes |
| **Admission policy** | Decides whether to store a given result | Does not fix flawed key identity logic |

Two distinct entry-removal paths:

- **Expiration:** key exceeds its TTL lifetime. Depending on the provider, memory reclamation may happen lazily on access or via background sweeps.
- **Eviction:** entries are removed due to capacity limits or retention scoring. Evicted keys may still have remaining TTL.

Evictions raise cache misses and can trigger **cache stampedes** when many requests reload a hot key simultaneously. Pair capacity limits with single-flight/load coalescing, TTL jitter, or controlled refresh rather than merely adding RAM.

## 7. Applying Limits with Caffeine Local Cache

In Java, Caffeine usually runs **in-process** inside each application instance. With four instances each allowed 256 MiB of cache, total copy footprint across instances reaches ~1 GiB, excluding overhead and other memory regions. Cache budgets must fit within **each instance's** heap and GC limits.

Caffeine offers two common limit options:

- `maximumSize(n)`: bounds **entry count**. Fits when values are relatively uniform in size.
- `maximumWeight(w)` with `weigher(...)`: bounds **custom per-entry weight**. Fits when value sizes vary widely; weight can approximate bytes.

These two limits cannot be combined on the same builder; pick according to your goal. Caffeine uses frequency-aware admission and eviction statistics to retain high-value keys. Both size/weight bounds and stats operate per the library's maintenance lifecycle and **should not be treated as a strict per-byte JVM RAM lock at every instant**.

Example byte-array cache bounded at ~64 MiB weight with a 5-minute TTL:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

Cache<String, byte[]> productCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Assumed 96-byte overhead/entry solely for budgeting.
        long estimated = 96L
            + key.getBytes(StandardCharsets.UTF_8).length
            + value.length;
        return (int) Math.min(estimated, Integer.MAX_VALUE);
    })
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void putIfSmall(String key, byte[] payload) {
    int maxValueBytes = 64 * 1024; // Example application policy.
    if (payload.length > maxValueBytes) {
        return; // Return data to caller without caching.
    }
    productCache.put(key, payload);
}
```

Key details in this example:

- 64 MiB is an **estimated weight cap**, not an exact heap measurement.
- `weigher` runs when entries are written or updated; mutating cached byte arrays in place makes stored weights inaccurate.
- The 64 KiB per-value cap is an **application-side filter** preventing giant entries. Larger results still return normally from source.
- `recordStats()` surfaces hits/misses and evictions; still measure JVM heap/GC and real API latency.

When caching Java objects, consider compact DTOs, bounded element counts, or appropriate size estimators. Never assume `JSON byte length == Java heap footprint`.

## 8. Applying Limits with Redis Distributed Cache

In Redis, capacity must be sized **per Redis instance/node**. Configure `maxmemory` and `maxmemory-policy`. Example starting point for a Redis instance **dedicated solely to caching where source data lives elsewhere**:

```ini
# redis.conf - illustrative values, size to actual RAM and workload
maxmemory 512mb
maxmemory-policy allkeys-lfu
```

Options to understand:

| Redis Policy | Meaning | When to Consider |
| --- | --- | --- |
| `allkeys-lru` | Prefers evicting least recently used keys (approximated LRU) | General-purpose caches driven by recency |
| `allkeys-lfu` | Prefers keeping frequently accessed keys (approximated LFU) | Repeatedly read hot-key sets |
| `volatile-lru` / `volatile-ttl` | Evicts only keys **with an expiration** | When there is a strict rule on which keys may be evicted |
| `noeviction` | Never evicts on memory limit | Prevents losing keys, yet writes needing memory get rejected |

Redis does not run exact LRU/LFU across every access; it uses sampled approximation algorithms. With `volatile-*` policies, if few keys carry a TTL, **there may not be enough evictable keys**, causing write errors when full. If Redis mixes expendable cache keys with non-expendable data, `allkeys-*` can cause data loss; separate roles or clarify eviction tolerance before deploying.

Controlled inspection commands:

```redis
MEMORY USAGE product:v2:tenant-9:42
INFO memory
INFO stats
```

`MEMORY USAGE` helps sample specific keys. `INFO memory` tracks memory consumption and `INFO stats` gives hit/miss and eviction metrics. These are illustrative; wide scans—including `SCAN`—still add load. Avoid `KEYS *` to count keys on large production instances.

Practical notes:

- `maxmemory` applies **per Redis instance**. Some overhead/buffers are accounted outside eviction calculations, so host RAM still needs headroom above `maxmemory`.
- Redis stores keys with metadata and internal structures; payload totals do not equal `used_memory`.
- With replication, each replica needs sufficient budget; with Redis Cluster, inspect every shard since keys can skew.
- Short TTLs or heavy concurrent evictions push misses onto the database. Bound concurrent loads and monitor origin load.
- Do not rely solely on `maxmemory` to cap **individual value** sizes: it is a total memory cap, so the application must still guard against abnormally large payloads.

## 9. Spring Cache: Annotations Do Not Create Budgets Automatically

`@Cacheable` declares how results are retrieved/stored, yet **does not set entry count, weight, TTL, or per-value size limits**. Actual behavior comes from the `CacheManager` and provider such as Caffeine or Redis.

Example reading a product summary:

```java
@Cacheable(cacheNames = "productSummary",
           key = "#tenantId + ':' + #productId")
public ProductSummary getSummary(String tenantId, long productId) {
    return productRepository.findSummary(tenantId, productId);
}
```

When Spring Boot uses Caffeine, an illustrative **entry-count** configuration is:

```properties
spring.cache.type=caffeine
spring.cache.caffeine.spec=maximumSize=100000,expireAfterWrite=300s,recordStats
```

Here `maximumSize` is a provider entry cap, **not a byte budget**. Byte-weight bounds require configuring Caffeine with a `weigher`, usually via Java configuration rather than just `@Cacheable`. If caching diverse data types, give each cache name its own budget instead of sharing one `maximumSize` across all of them.

When Spring Cache uses Redis, total memory limits and eviction live in Redis; per-cache TTLs typically live in `RedisCacheManager`. Regardless of provider, the application must decide **which results are cache-worthy** and prevent unbounded key growth.

A simple way to skip oversized lists is a conditional exclusion (illustrative only for methods returning `List`):

```java
@Cacheable(
    cacheNames = "smallSearchPage",
    key = "#tenantId + ':' + #canonicalQueryHash",
    unless = "#result == null || #result.size() > 100"
)
public List<ProductView> getSearchPage(
        String tenantId, String canonicalQueryHash) {
    return searchClient.search(tenantId, canonicalQueryHash);
}
```

Bounding by **element count** does not guarantee a byte bound if items vary in size. For heavy payloads, check post-serialization size or apply a dedicated admission policy. The snippet assumes `canonicalQueryHash` is computed from the full query and all distinguishing params; never trust arbitrary uncanonicalized hashes sent by clients.

## 10. Allocating Budgets Across Namespaces, Tenants, and Data Groups

A shared Redis holds multiple data kinds. Without budget partitioning, a search namespace with endlessly growing cardinality can evict all pricing or product caches from memory.

A practical budget table:

| Cache Group | Goal | Limit Mode | Control Mechanism |
| --- | --- | --- | --- |
| Product detail | High repeat reads, small values | Longer TTL, entry/byte caps | Bound object counts, monitor hot keys |
| Search page | Huge query space, unpredictable hits | Shorter TTL, strict admission | Cap pages/filters, skip low-reuse queries |
| Display price | Freshness-sensitive | Conditional TTL + invalidation | Monitor staleness and source version |
| Negative cache | Avoid repeated lookups of missing IDs | Short TTL, entry quota | Throttle invalid IDs and miss bursts |
| Per-tenant data | Prevent one tenant from monopolizing cache | Logical quotas or separate caches/pools | Track cardinality and bytes per tenant |

Not every provider natively enforces quotas **per key prefix or tenant**. You may need separate cache names, separate Redis instances/clusters, or application-side admission/rate limiting. When multiple cache tiers hold the same data, sum costs across **every tier**, including per-JVM copies.

In Redis Cluster, hotspot keys can overload a single shard even when cluster-wide capacity looks free. Key design and partitioning must examine both **memory distribution** and **traffic distribution**.

## 11. Measuring and Tuning Limits with Real Workloads

Never pick limits purely by guesswork. A structured measurement loop:

1. **Sample payloads:** measure serialized key/value bytes; inspect p50/p95/p99, max histograms, and key creation rates per key group.
2. **Estimate working set:** count unique keys accessed across TTL windows and peak traffic; break down by tenant and namespace.
3. **Compute budget:** sum data + overhead + headroom, multiplied by replicas/instances. Never treat illustrative examples as exact memory readings.
4. **Set guardrails:** enforce key/value size caps, admission, TTL, eviction, and size/weight bounds; define behavior when full or failing.
5. **Load test:** measure hits/misses, database QPS, p95/p99 latency, GC/heap, Redis memory, evictions, timeouts, and miss-storm query spikes.
6. **Tune:** if heavy evictions drop hit ratio and spike origin QPS, revisit cardinality, value granularity, TTL, or capacity; add RAM only after confirming the working set justifies it.

### Metrics and Diagnostic Questions

| Category | Metric | Question |
| --- | --- | --- |
| Scale | Entries/namespace, new keys/sec | Are keys being created without reuse? |
| Size | Key/value bytes p50/p95/p99/max | Are outlier entries hogging RAM? |
| Memory | Redis used/max memory, fragmentation, heap/GC | Is real headroom left? |
| Eviction | Evictions over time, evicted key types | Is the policy dropping needed entries? |
| Speed | Hit ratio, miss ratio, API p95/p99, cache RTT | Does caching actually improve latency? |
| Origin load | DB/cache-miss loads/sec, timeouts | Are evictions/TTLs triggering query storms? |
| Correctness | Staleness window, invalidation lag, version mismatches | Does keeping more data hinder synchronization? |

For instance, if hit ratio drops after adding search combinations, the root cause may be **key cardinality** rather than insufficient RAM. Conversely, if entry count is low while Redis memory climbs sharply, inspect oversized values, data structures, or overhead.

### Scenarios to Test

- Send identical filters with reordered query parameters: **do they share one key?**
- Add a non-result-changing query parameter: **does the cache spawn useless entries?**
- Return a value exceeding the size cap: **does the API return correctly while skipping caching?**
- Spike tenant count and cardinality suddenly: **do critical namespaces suffer excessive evictions?**
- Expire many keys simultaneously: **does the origin face a cache stampede and p99 spike?**
- Change value schema during deploy: **how long do old and new keys coexist, and how much headroom is needed?**
- Make Redis unavailable: **does the app degrade cleanly without retry-flooding the origin?**

## 12. Hands-On Exercise: Sizing Limits for a Product Price Cache

A Product API uses Redis to cache display prices. There are 80 tenants, averaging 5,000 products each, up to 3 markets per product, and some products read in two currencies. Cached price payloads average 900 encoded bytes, keys average 72 bytes, and overhead is assumed at 120 bytes/entry. At peak hours, **25% of valid combinations** sit in the working set.

1. **Compute expected entry count.** Temporarily assuming every product covers all 3 markets and 2 currencies, max combinations = 80 × 5,000 × 3 × 2 = 2,400,000; a 25% working set equals **600,000 entries**.
2. **Compute base size.** Assumed cost per entry is 72 + 900 + 120 = **1,092 bytes**; 600,000 entries ≈ **655.2 MB** (~625 MiB) before headroom and replication.
3. **Add headroom.** Adding 30% for variance and unmodeled overhead yields ~**851.76 MB** for one copy. With one replica, budget the replica separately as well.
4. **Propose bounds.** Pick key/value byte thresholds, TTL, appropriate `maxmemory`, and eviction policy; explain how to verify via histograms and p95/p99.
5. **Protect correctness.** When Pricing updates a price, who invalidates? How do you avoid using stale display prices at checkout? Explain why shortening TTL or raising `maxmemory` does not by itself solve this.

This is conditional sizing. Once real combination distributions, per-key memory, replication, and hit rates are measured, replace assumptions with observed metrics instead of clinging to 851.76 MB.

## 13. Design Checklist

- [ ] Keys capture full result-distinguishing context and are canonicalized.
- [ ] Key length is measured **in bytes**, checked for anomalies, and free of secrets.
- [ ] Per-value byte/list-length caps exist; oversized results skip caching appropriately.
- [ ] Cardinality is understood by key group, tenant, filter, and TTL; no gratuitous per-request keys.
- [ ] Memory budget sums key + value + overhead + headroom **per node/instance**.
- [ ] Configured `maximumSize` or `maximumWeight` for Caffeine with clear understanding of estimation limits.
- [ ] Configured `maxmemory`/eviction policy for Redis cache without mixing non-evictable data.
- [ ] Separated TTL (lifetime), eviction (capacity control), invalidation (freshness), and admission (storage eligibility).
- [ ] Alerting covers memory, hit/miss, evictions, latency, origin load, and staleness.
- [ ] Tested peak load, outlier values, mass TTL expirations, and schema changes during rollout.

## Conclusion

An effective cache is fast not simply because reads are quick, but because **the cacheable dataset fits its budget while staying accurate, fresh, and stable**. Key, value, and entry-count limits form three distinct control layers: keys must identify data accurately, values must not bloat, and total cardinality must align with the real working set. Combining admission, TTL, eviction, resource monitoring, and invalidation design enables Caffeine, Redis, and Spring Cache to genuinely lower latency and origin load in production.
