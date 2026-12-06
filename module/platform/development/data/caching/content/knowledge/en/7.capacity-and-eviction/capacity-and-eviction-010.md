# Handling Entries Exceeding Size Limits

A cache can serve millions of small values effectively yet run into serious trouble when **a single value is too large**. For example, an endpoint returning an 8 MiB report might accidentally push the entire JSON into Redis, while Caffeine on each instance holds another copy on heap. A few hundred such entries can consume most of memory, evict frequently read keys, spike serialization/deserialization latency, and trigger load bursts when concurrent requests miss.

This lesson belongs to the **Capacity and Eviction** chapter of the **DATA_CACHING** module. We will define what makes an **oversized cache entry**, how to measure limits in the right units, **admission control** rejection mechanisms, handling strategies such as **cache bypass, data projection, pagination, chunking, or compression**, and how to combine Caffeine, Redis, and Spring Cache. The module's goal remains **reducing latency and data source load** while preserving **correctness, freshness, and capacity**, alongside cache keys, TTL, eviction, invalidation, and stampede prevention.

## 1. What Makes a Cache Entry Too Large?

A **cache entry** is a **key–value** pair plus management metadata such as TTL, write timestamp, internal structures, or access statistics. The value may be a Java object in Caffeine or a serialized byte array in Redis.

"Too large" can mean several things; specify which threshold applies:

| Limit Type | Hypothetical Example | Consequence When Exceeded |
| --- | --- | --- |
| **Per-key payload limit** | Refuse caching JSON values larger than 128 KiB | Skip caching that value or choose a different representation |
| **Overall cache memory limit** | L1 tier permitted at most 256 MiB | Eviction, heap pressure, or OOM if poorly controlled |
| **Redis capacity limit** | Redis granted a fixed memory budget for apps | Evictions or write rejections depending on policy and memory state |
| **API response size limit** | API returns at most 100 items per page | Avoid creating a giant object at the source in the first place |
| **Time / network / CPU limit** | Decoding a cache read must fit within latency budget | A payload fitting RAM can still be too slow to read |
| **Per-tenant / data-type limit** | Each tenant has a quota or rate limit to prevent crowding | Stops one tenant from consuming other tenants' cache space |

**An overall capacity cap does not create a per-item cap.** A 1 GiB cache can still behave poorly upon receiving one 200 MiB entry. Conversely, capping each value at 128 KiB does not prevent key count from exhausting memory.

### Example of the Size-Outlier Effect

Suppose a cache contains:

```text
10,000 normal entries × 8 KiB/entry    ≈    78 MiB payload
500 outlier entries × 2 MiB/entry      ≈ 1,000 MiB payload
```

Although outliers number only 500 keys versus 10,000 normal ones, they occupy roughly **0.98 GiB of payload**—even before counting keys, data structures, serializers, replication, fragmentation, or L1 copies across multiple JVMs.

Therefore, **p50 value size is insufficient for setting caps**. Inspect p95, p99, max values, and the share of traffic/memory driven by large values.

## 2. What Should You Measure Before Setting a Threshold?

One value has several distinct sizes:

- **Serialized bytes:** bytes written to cache in JSON, CBOR, Protobuf, or another format.
- **On-wire bytes:** bytes sent across the network, potentially including framing, TLS, encryption, compression, or protocol metadata.
- **Redis memory footprint:** beyond value, includes key, object headers, hash table structures, allocator overhead, and management metadata.
- **Java heap footprint:** object graphs, references, alignment, collections, strings, plus temporary copies during serialization/deserialization.
- **Uncompressed bytes:** size after decompression; crucial when caching compressed data.

For example, 120 KiB JSON on the wire does not mean the Java object takes 120 KiB of heap. An object packed with strings and collections can use far more RAM. Conversely, compressing 1 MiB JSON down to 80 KiB does not shrink its **post-decompression** footprint.

### Choosing Per-Tier Budgets

A hypothetical configuration for a product info API:

| Layer | Illustrative Cap | Rationale |
| --- | --- | --- |
| **Caffeine L1** | Cache only values estimated ≤ 64 KiB heap/entry | Protects each instance's heap |
| **Redis L2** | Write only serialized payloads ≤ 128 KiB/entry | Limits network bandwidth and memory footprint |
| **Application / API** | Cap returned item count via pagination | Prevents massive payloads even if cache has space |
| **Large data path** | Use paginated queries, streaming, or object storage | Avoids stuffing big reports/files into one key |

These numbers are **design patterns for discussion**, not default recommendations. Appropriate thresholds depend on RAM, size distributions, read frequency, reload cost, and latency SLOs.

**Never take Redis's maximum supported value size as your application cache threshold.** A data type's protocol ceiling and a safe operational cap are two different problems; a protocol-valid value can still overwhelm RAM, networks, clients, or latency targets.

## 3. Default Policy: Reject Admission of Oversized Values

For caches rebuildable from a source, the safe default is usually:

1. **Read the authoritative source** and build a valid result.
2. **Measure size** using your chosen convention.
3. If within threshold, write to cache with the proper key/TTL.
4. If over threshold, **return the result to the caller while skipping the cache write**.
5. Record `cache_admission_rejected_total{reason="oversize"}` and size buckets safely.
6. Apply controls for when repeated reads keep hitting the uncached key.

This flow is **admission control**: deciding whether to accept an entry into cache, distinct from **eviction** which removes already admitted entries.

```mermaid
flowchart TD
    A[Receive valid read request] --> B{Valid cache hit?}
    B -->|Yes| C[Return value]
    B -->|No| D[Read authoritative source]
    D --> E[Inspect/serialize value]
    E --> F{Size within budget?}
    F -->|Yes| G[Write cache with proper TTL and key]
    G --> H[Return value]
    F -->|No| I[Skip cache write; record oversize metric]
    I --> H
```

**Never turn an oversized value into `NOT_FOUND` or a cache-miss business error.** "Uncacheable" does not mean "data does not exist." If the API permits serving large responses, it must still return the valid content or enforce a separate API limit with a clear error message.

When Redis returns a write error, distinguish **cache failure** from **data source failure**. For speed-up caches, return the freshly loaded source result if business rules allow, recording metrics and limiting retries; never let a failed `SET` turn valid source data into "missing."

### When Should You Skip Caching Entirely?

Commonly fitting cases:

- Oversized values **rarely read again**.
- Files, data exports, or long reports with dedicated **download/streaming** endpoints.
- Ad-hoc query results with arbitrary filter combinations spawning vast keys; cardinality far exceeds reuse.
- Responses heavily tied to the current viewer or permissions, hard to share safely.
- Values changing so frequently that invalidation and rebuild costs outweigh hit gains.

**Trade-off:** because the key stays uncached, every request can miss. For oversized keys that are also **extremely hot**, explore pagination/projections, caching smaller subcomponents, load coalescing, or dedicated storage to avoid repeated source hits.

## 4. Avoid Confusing Per-Item Caps with Eviction Mechanisms

A cache with `maximumSize=10_000` bounds **entry count**, not bytes. If values span 1 KiB to 8 MiB, 10,000 entries is not a reliable RAM budget.

Terminology:

| Mechanism | Decision | Limitation |
| --- | --- | --- |
| **Admission control** | Accept writing this entry into cache? | Can enforce an absolute ceiling per payload |
| **Size-based eviction** | When entry count exceeds limit, which leaves? | Ignores whether values are huge or tiny |
| **Weight-based eviction** | When total weight exceeds limit, which leaves? | Needs an accurate weigher and mostly immutable data |
| **TTL expiration** | How long may the entry be used? | Offers zero protection against an oversized entry at write time |
| **LRU/LFU or alternative admission** | Which items stay under memory contention? | Does not replace per-entry size ceilings |

A 16 MiB entry with just a **2-second** TTL can still cause CPU, network, heap, and memory spikes during those 2 seconds. **Shortening TTL is not a cure for oversized payloads.**

### Cache Pollution Effect

Suppose a 256 MiB cache holds frequently used hot keys. A new request loads a 100 MiB report read only once. Without admission control, the cache may evict many hot entries to make room, **cutting hit rate** and **spiking source QPS** for minutes afterward.

Thus, one large value can slow down **unrelated** requests. Optimize **reuse benefit relative to occupied space and load cost**, not simply "if it fits, cache it."

## 5. Caffeine: Pairing Weight Limits with Oversize Guards

Caffeine usually stores objects directly inside the JVM; therefore consider **per-instance heap**, GC, and copy multiplication if many instances cache a large object.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record Snapshot(ProductView value, int estimatedHeapBytes) {}

final int MAX_ENTRY_BYTES = 64 * 1024;

Cache<String, Snapshot> localCache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, Snapshot snapshot) -> snapshot.estimatedHeapBytes())
    .expireAfterWrite(Duration.ofSeconds(45))
    .recordStats()
    .build();

// value is built and its memory footprint estimated.
Snapshot snapshot = estimateSnapshot(productView);
if (snapshot.estimatedHeapBytes() > 0
        && snapshot.estimatedHeapBytes() <= MAX_ENTRY_BYTES) {
    localCache.put(cacheKey, snapshot);
} else {
    recordOversizeRejection("caffeine");
}
// Still return productView to the caller even if not cached.
```

This is **illustrative code** requiring `ProductView`, `estimateSnapshot`, and `recordOversizeRejection`. `estimatedHeapBytes()` is only an estimate; calibrate it via profiler/JFR/JOL or representative tests. Never assume JSON size equals exact heap size.

**Caffeine technical caveats:**

- `maximumWeight` caps **total weight per the weigher**, not a business rule forbidding entries above X bytes. If a per-entry ceiling is needed, check before `put`.
- `weigher` runs at write/update time; if a mutable object grows after caching, the old weight no longer reflects real usage. **Prefer immutable snapshots**.
- Under-estimating weight lets the cache exceed the **real heap budget**; keep safety margins and heap/GC metrics.
- `maximumSize` bounds only entry count; use `maximumWeight` with a proper estimate to control total mass.
- An oversized value may be returned by a loader for the current request **without retaining it**. If using `Cache.get(key, loader)` directly returning large objects, watch admission behavior since the loader stores the result; consider `getIfPresent` → single-flight load → size check → conditional `put`.
- Caffeine on instance A shares neither cache nor eviction with instance B; 8 JVMs can hold **8 separate copies** of a large object if unguarded.

### When to Keep Only a Small Representation in L1

Suppose the full object is 400 KiB while list pages only need ID, name, and status (3 KiB). Cache `ProductSummary` in L1 and fetch full details from Redis/source only when users open the detail page. Do not cache full entities in L1 merely because a convenient method already returns them.

## 6. Redis: Checking Payload Size Before `SET`

In Redis, a serialized byte array is the natural unit for enforcing a **payload size** limit. Suppose the Redis payload cap is **128 KiB**:

```java
// Illustrative skeleton; configure RedisTemplate<String, byte[]> with a serializer
// that preserves raw byte[] content without adding extra JSON wrapping.
static final int MAX_REDIS_VALUE_BYTES = 128 * 1024;

ProductView value = authoritativeSource.read(tenantId, productId);
byte[] payload = objectMapper.writeValueAsBytes(value);

if (payload.length <= MAX_REDIS_VALUE_BYTES) {
    redisTemplate.opsForValue()
        .set(cacheKey, payload, Duration.ofSeconds(60));
} else {
    metrics.increment("cache_admission_rejected_total", "reason", "oversize");
}

return value; // Valid business data is still returned.
```

**Measure after serialization and before sending to Redis.** Never use `value.toString().length()` or `String.length()` as a byte count. UTF-8 strings with non-ASCII characters have different byte and character lengths; serializers also add escaping, metadata, or wrappers. If the Redis client adds another serialization layer, account for its real encoded format.

When using default object serializer configs, inspect the actual written bytes; a serializer adding type metadata can enlarge values beyond plain JSON.

### Total Memory Limits Remain Essential

Redis enforces `maxmemory` and `maxmemory-policy` (as configured). When short on memory, Redis evicts per policy or **rejects certain writes** if unable/disallowed to free enough space. Never assume a successful `SET` keeps data until TTL expires; keys can be evicted early.

Common caveats:

- `MEMORY USAGE key` is great for **spot-checking** a key's RAM footprint; it is not a cheap per-request admission probe, nor does it cover all client/network/replica costs.
- `INFO memory`, `used_memory`, `mem_fragmentation_ratio`, and `evicted_keys` uncover RAM pressure when observed over time alongside config context.
- Value byte length excludes full key and internal structure overhead.
- A single `GET` for a huge value spikes **network bandwidth, client buffers, decoding CPU, and latency** even on a cache hit.
- Redis shared across apps or tenants needs access isolation and resource limits; one giant key can cause wide blast radius.
- In Redis Cluster, slot-based placement can still create hot spots; splitting one huge value across multiple keys does not guarantee even distribution or shrink total memory.

**Do not use Redis as a large-file store just because it accepts byte strings.** For blobs, exports, or media, object storage/streaming fits far better; cache only metadata or authorized paths.

## 7. Spring Cache: Why `@Cacheable` Is Not Enough

Spring Cache integrates caching into methods, yet **has no standard `@Cacheable` option to reject entries whose serialized size exceeds N bytes** across providers.

Simple example:

```java
@Cacheable(
    cacheNames = "reportsV2",
    key = "#p0.toString()",
    unless = "#result == null"
)
public ReportView getReport(UUID reportId) {
    return reportRepository.load(reportId);
}
```

`unless = "#result == null"` only avoids caching `null`; it **does not prevent storing a 20 MiB report**. You can write `unless` against an appropriate result property, yet that is not automatically a byte measurement **after real serialization**; calling serialization repeatedly inside SpEL also wastes CPU and allocates extra copies.

Options:

1. **Dedicated cache-access layer:** read cache, load source, serialize/estimate, then decide `put`—cleanly separating admission from business logic.
2. **Attach reliable size metadata** to DTOs and enforce via `unless` or service policy, if aligned with provider sizing.
3. **Custom `Cache`/`CacheManager` wrapper:** check serialized bytes/weight before `put`, enforcing ceilings uniformly across target cache regions.
4. **Split cache names by data profile:** one region for small summaries with tight limits, another for details with distinct bounds, if performance warrants.

Ensure **authorization checks execute on boundaries covering both hits and misses**. Under `@Cacheable`, the method body skips execution on hits; never place authorization checks solely inside it. Cache keys must also include `tenantId` and all output-varying dimensions, not just report ID when IDs can collide across tenants.

### Shared Decision Flow for Spring/Redis/Caffeine

```text
GET report
  -> check authorization
  -> read L1 (if appropriate)
  -> read L2
  -> on miss: load source
  -> apply projection / pagination if payload tends to be large
  -> check result against per-tier thresholds:
        small:  cache L1 + L2
        medium: skip L1, optionally cache L2
        large:  skip caching both tiers, return valid API response
  -> record hit/miss/admission and latency metrics
```

Never write large data into L1 just because **L2 allows it**. The two tiers carry distinct budgets, and read paths can deliberately cache only in L2.

## 8. Solution 1: Slim Data to Match Actual Usage

Often the highest-leverage fix is **never constructing such a huge cached object in the first place**.

Suppose a product list endpoint uses this DTO:

```json
{
  "id": "p-42",
  "name": "Backpack",
  "price": 250000,
  "description": "Very long text...",
  "allReviews": ["... thousands of reviews ..."],
  "allImages": ["... thousands of images ..."]
}
```

If the listing page only needs name, price, and thumbnail, switch to:

```json
{
  "id": "p-42",
  "name": "Backpack",
  "price": 250000,
  "thumbnailId": "img-1"
}
```

This is **projection**: selecting strictly the fields required for the task. It shrinks cache footprint, network payloads, and query/serialization effort. Avoid leaking security fields or unauthorized user data into "shared" DTOs.

### Separating "Small and Hot" from "Large and Cold"

| Value Type | Recommendation |
| --- | --- |
| Popular prices, names, statuses | Cache by ID with clear TTL/invalidation |
| Rarely read long descriptions | Load on demand or place in a separate cache region |
| Lists of thousands of reviews | Cache metadata/counts; paginate reviews |
| Charts with many data points | Cache only needed time windows and display resolutions |
| Export files of tens of MiB | Generate file in object storage; cache metadata and job status |

**Never blindly truncate serialized bytes** to force a value under the limit; truncated JSON is invalid or drops business fields. For summaries, define an **explicit summary schema** and document which endpoint returns what.

## 9. Solution 2: Pagination, Partitioning, and Chunking

For large lists, instead of one key holding 50,000 results:

```text
Wrong: search:tenant-A:q:backpack -> [50,000 items]
```

Use bounded pagination:

```text
search:v3:t:tenant-A:q:backpack:sort:popular:page:1:size:50
search:v3:t:tenant-A:q:backpack:sort:popular:page:2:size:50
...
```

This shrinks per-value size and caches only pages actually viewed. Because it spawns more keys, still cap **cardinality**, page limits, sort/filter options, and TTL. Canonicalize filters, include tenant/permissions, and reject unbounded arbitrary key generation.

### Data That Cannot Paginate and Must Be Chunked

Some large payloads require multiple parts when clients demand the whole item. Consider **chunking**:

```text
report:v4:t:A:id:r-9:manifest
report:v4:t:A:id:r-9:rev:18:chunk:000
report:v4:t:A:id:r-9:rev:18:chunk:001
report:v4:t:A:id:r-9:rev:18:chunk:002
```

Publish the manifest **only after all corresponding chunks are ready**. Include revision/version, chunk count, and checksum/length. Readers must verify all chunks exist and match the same revision before reassembly. On any missing/mismatched chunk, **treat as a cache miss and reload from source**, never returning a "half-report" or mixing chunks from two revisions.

```mermaid
flowchart TD
    A[Generate new report at source] --> B[Split into revisioned chunks]
    B --> C[Write all chunks completely]
    C --> D[Publish manifest for new revision]
    E[Reader] --> F[Read manifest]
    F --> G{All chunks valid, present, same revision?}
    G -->|Yes| H[Reassemble, verify limits, and return]
    G -->|No| I[Cache miss; load from source or return proper error]
```

**Costs to weigh:** multiple round-trips, more keys, metadata, assembly overhead, concurrency, orphan chunks on write failures, staggered TTLs, invalidations, and revision churn. If **every chunk must be read every time**, total bandwidth and CPU may **not shrink**—you merely split one big item's pressure across many items. Use chunking only when gains outweigh complexity.

With immutable snapshots, revisioned keys prevent mixed chunks; manifests can point to new revisions. Plan cleanup of old chunks via TTL/retention. If large chunks are still always read together, prefer object storage over multi-key caching.

## 10. Solution 3: Controlled Compression

Compression can shrink text-heavy JSON before writing to Redis:

```text
Uncompressed JSON payload:  500 KiB
Compressed payload (hyp.):   90 KiB
Redis threshold:            128 KiB
=> May fit within on-wire / serialized storage cap
```

Yet compression **does not remove decompression cost** or post-decode object size. Consider:

- **CPU:** compressing/decompressing on every hit can increase latency beyond network savings.
- **Peak memory:** during serialize → compress → send → receive → decompress → deserialize, multiple temporary copies coexist.
- **Decompression limits:** bound output size, compression ratio, processing time, and nesting depth to avoid tiny compressed payloads exploding in memory.
- **Versioning and format:** keys/values must denote codec, schema, version, and algorithm; readers must never mistake compressed bytes for plain JSON.
- **Observability:** track pre-/post-compression sizes, compression/decompression time, checksum/codec errors, and rejection thresholds.
- **Security:** never decompress untrusted data with unbounded budgets; avoid logging full payloads on parse failures.

**Compression is not a default choice.** On 2 KiB JSON, compression overhead can exceed savings. Enable it only when sizes, hit rates, CPU cost, and latency budgets prove net benefit.

## 11. Preventing Cache Stampedes When Skipping an Oversized Key

The hardest case is not "an oversized item read once," but **an oversized item read hundreds of times per second**.

```text
GET report:r-9  (8 MiB payload)
Cache admission: reject any value >128 KiB
1,000 requests/sec all call report:r-9
=> If every request hits source, it creates 1,000 source loads/sec.
```

Bypassing cache protects RAM yet **can crash the data source** without additional guards. Complementary options:

1. **Single-flight / coalescing:** merge concurrent identical-key requests within a short window into one load, while bounding waiter count, wait timeout, and shared result size.
2. **Limit report computations:** rate-limit per tenant/actor or use bounded queues.
3. **Generate once and store in object storage:** return an ID/status or authorized download URL instead of recomputing per request.
4. **Cache small metadata:** store only status, revision, size, ETag, or authorized object location; **never cache the entire blob**.
5. **Projection/pagination:** allow clients to request only needed slices rather than the whole report.
6. **Frequency- and size-aware admission:** for moderately sized yet ultra-hot items, consider a separately budgeted cache tier if measured gains justify it.

**Note:** single-flight coordinates concurrent requests within **one instance**, not automatically across instances. Distributed locks cut duplicate work yet require handling timeouts, crashes, fencing, and stale writes; never treat locks alone as a consistency guarantee.

### Should You Cache an "Oversize" Marker Instead of the Value?

Sometimes teams store a **small marker** to avoid repeatedly serializing the same huge payload:

```json
{
  "kind": "BYPASS_CACHE",
  "revision": 18,
  "reason": "oversize"
}
```

This can help if explicitly treated as an **optimization hint**, given a finite TTL, and invalidated when revision/size changes. However:

- **Never interpret the marker as `NOT_FOUND`**; the resource exists.
- Markers do not replace real data or permission checks.
- Never let markers live forever: a report slimmed down later may become cacheable.
- Markers do not reduce source read cost if every request still has to load full data; pair with object storage, single-flight, or request limits.

Use markers only when repeated size checking is a measurable cost and invalidation is reliable.

## 12. Invalidation and TTL When Caching Multiple Representations

When one large value splits into **summary + pages + chunks**, a source change can affect multiple keys:

```text
productSummary:v3:t:tenant-A:id:p-42
productDetails:v3:t:tenant-A:id:p-42
productReviews:v2:t:tenant-A:id:p-42:page:1
productReviews:v2:t:tenant-A:id:p-42:page:2
```

Maintain a dependency map and update policy:

- **Post-commit:** emit invalidations or bump versions across affected representations; never delete pre-commit and let readers reload stale data.
- **Duplicate/out-of-order events:** use revisions or equivalent mechanisms to avoid overwriting new versions with old ones.
- **Stale fills:** requests started before a source change can populate cache after invalidation; short TTLs curb impact, while strict guarantees require versions/fencing or authoritative reads.
- **Multi-tier:** skipping L1 while keeping L2, or storing multiple chunks in L2, must still honor freshness bounds; never reset hard deadlines when copying older data.
- **Source outages:** an oversize cache miss does not authorize serving stale data indefinitely; fallbacks depend on business contracts.

**TTL does not solve write-time size limits.** Conversely, size caps do not replace TTL and invalidation. A 3 KiB summary still goes wrong when prices or entitlements change.

If using negative caching, strictly distinguish `NOT_FOUND` (source confirmed absent), `BYPASS_CACHE` (value exists yet ineligible to store), and `CACHE_MISS` (no valid entry). Mixing up these three states causes serious business bugs.

## 13. Capacity Management and Tenant Fairness

One tenant can trigger many queries whose results sit just under the per-entry cap. For instance, 100,000 keys × 100 KiB still equals roughly **9.54 GiB of payload**, excluding overhead. Hence, capping **single-entry size** alone is insufficient.

Combine control layers:

| Layer | Control | Purpose |
| --- | --- | --- |
| **Key cardinality** | Cap filters, pages, and locales; canonicalize queries | Prevents spawning unbounded low-reuse keys |
| **Per-entry** | Post-serialize admission control, per-type thresholds | Stops one huge value from monopolizing cache |
| **Per-region / per-instance** | Maximum weight, TTL, eviction, and heap budgets | Protects the respective Caffeine/Redis region |
| **Per-tenant** | Quotas, rate limits, region or cluster isolation if needed | Curbs noisy neighbors |
| **Read path** | Single-flight, timeouts, backpressure, result caps | Prevents source overload when keys are rejected from cache |
| **Operational** | Alerts, canaries, config rollbacks | Catches payload growth after schema changes |

**Key scoping must still be accurate:** `tenantId`, resource ID, filters, version, and permissions/actor if output truly depends on them. A key missing tenant leaks data even with tiny payloads. For sensitive data, authorization checks must run on both hits and misses.

When emitting per-tenant metrics, avoid attaching millions of tenant/user IDs as high-cardinality labels. Track top tenants via controlled logging/tracing or group by service tier with bounded labels.

## 14. Measuring the True Impact of Oversized Entries

Saying "128 KiB is right" is meaningful only after measurement. Collect:

| Metric | Purpose |
| --- | --- |
| `cache_value_serialized_bytes` distribution | p50/p95/p99/max of values before writes; detects heavy tails |
| `cache_admission_rejected_total{reason="oversize"}` | Tracks rejection counts and trends by cache region |
| **Bytes rejected** | Shows how many expected bytes were kept out of cache |
| **Hit/miss by size bucket or cache region** | Checks whether large-value groups see real reuse |
| **Redis used memory, fragmentation, evicted keys** | Measures capacity pressure and evictions |
| **Caffeine weighted size, eviction count, heap/GC** | Monitors memory and GC pauses per instance |
| **Cache GET/SET latency, network throughput** | Catches large payloads slowing cache even on hits |
| **Serialization / deserialization / decompression latency** | Separates CPU bottlenecks and temporary allocations |
| **DB QPS, p95/p99 source load time** | Measures bypass cost; spots repeated misses/stampedes |
| **Stale-read rate and invalidation lag** | Ensures changing representations did not hurt freshness |
| **Rejected-by-tenant tier / top offenders** | Spots noisy neighbors without exploding metric cardinality |

### Experiment for Picking a Threshold

Suppose an API tests three candidate Redis L2 limits: **64 KiB**, **128 KiB**, and **256 KiB**. Under identical traffic, measure:

1. Share of requests with values admitted vs. rejected as oversize.
2. Effective hit rate and source reads caused by **cache admission rejection**, not just TTL.
3. Redis used memory, evictions, and network bytes.
4. API, cache GET, and source load p95/p99 latency.
5. p99/max size tails and peak load cycles.
6. Changes in false negatives or stale reads (if representations changed), plus invalidation correctness.

**The goal is not necessarily caching the most keys.** A lower cap may lower hit rate slightly yet improve overall latency by cutting GC, evictions, and giant transfers—or conversely overload the DB if large keys are read continuously. Satisfy **freshness, latency, capacity, and source load** targets before maximizing hit rate.

## 15. Recommended Test Cases

| Scenario | Expected Outcome |
| --- | --- |
| Payload exactly equals threshold | `<=` vs. `<` rule defined and enforced consistently |
| Payload one byte over threshold | Bypass cache, still return valid data if API permits |
| DTO with multi-byte Unicode characters | Measure **post-serialize bytes**, not character count |
| Object with small JSON yet huge heap graph | Cap Caffeine via weight/heap measurement, never assume JSON = RAM |
| Caffeine bounded by `maximumSize` with giant value | Per-entry guard still blocks admission |
| Redis `SET` fails due to resources | Never turn into `NOT_FOUND`; proper fallback and metrics |
| Concurrent reads to one oversize key across instances | No uncontrolled source stampede |
| Small compressed value decompresses huge | Output size, memory, and time caps enforced; no crash/OOM |
| Last chunk fails write or has mismatched TTL | Reader never returns partial or mixed-revision data |
| Value shrinks from oversize to cacheable after UPDATE | Bypass marker or stale state does not block caching new value |
| Update while summary and page caches remain valid | Proper invalidation across all dependent representations |
| One tenant creates millions of keys just under cap | Quotas/cardinality/eviction protect other tenants |
| Caffeine L1 skips while Redis L2 admits | Read path does not accidentally re-cache in L1 via differing config |
| Cache experiences evictions from data wave | Hot-key hit rate tracked; admission guards memory |
| Schema/serializer change during rolling deploy | Versions do not mis-decode or misread payloads |
| Source outage during cache bypass | Return contract error/degraded mode, never fabricate missing data |

Specifically test **after schema changes**: a new field like `allReviews` or `fullAuditTrail` can multiply p99 payloads with zero change in record count or request rate. Run size-limit tests on diverse representative distributions, not one tiny fixture.

## 16. Design Exercise: Sales Report Exceeding Cache Budget

System specs:

```text
Redis L2:                  2 GiB budget for application cache
Caffeine L1:               256 MiB per instance, 6 instances
Report payload:            3 MiB uncompressed JSON
Read frequency:            300 requests/min for the same report
DB generation cost:        1.2 seconds/run
Planned Redis threshold:   128 KiB/entry
Freshness requirement:     report at most 5 minutes stale
```

**Questions:**

1. If you merely bypass cache for the 3 MiB report, how many source reads/min can occur when every request recomputes it?
2. Is Caffeine `maximumSize` enough to protect heap? How should per-entry caps and weights be configured?
3. Does **compressing the report down to 100 KiB** suffice to conclude it belongs in Redis? Which costs must be measured?
4. If the report is viewed monthly and each screen needs only 50 rows, how can API and cache keys change?
5. If moved to object storage, which small metadata belongs in cache, and how are authorization/downloads handled?
6. When the source report updates, what must happen to manifests, cached pages, compressed copies, and bypass markers?
7. How do you guarantee the 5-minute staleness bound and avoid a lagging-replica reload resetting an improper TTL?
8. Which metrics prove the solution avoids DB overload while cutting memory/GC and holding p95/p99 latency?

**Hints:** if all 300 requests/min bypass cache and recompute, the source takes **300 computations/min**, far worse than planned. You can **build one snapshot**, store it in object storage, and cache small metadata plus summary/page slices; pair with single-flight, TTL, and revision-based invalidation. If compressing, account for the 3 MiB decompressed footprint and per-read CPU, not just 100 KiB compressed bytes. Always verify consistency and authorization checks before issuing download URLs.

### Implementation Checklist

- [ ] Defined per-entry byte caps, heap weights, and total RAM budgets **per tier**.
- [ ] Measured **post-serialization** sizes and accounted for overhead headroom.
- [ ] Built a **bypass cache yet return valid data** branch, never conflated with `NOT_FOUND`.
- [ ] Protected frequently requested rejected keys with source controls / single-flight / rate limits.
- [ ] Evaluated projection, pagination, and object storage before complex chunking.
- [ ] If compressing/chunking, enforced decompressed caps, revisions, checksums, completeness, and cleanup.
- [ ] Controlled TTL, invalidation, and stale fills across new representations.
- [ ] Enforced cardinality bounds, tenant quotas, and eviction/weights protecting the hot set.
- [ ] Measured p95/p99 size, hit/miss, admission rejections, DB QPS, memory, GC, and latency.
- [ ] Prepared canary/rollback steps for schema payload growth or threshold changes.

## Conclusion

**An oversized value should never enter a cache merely because memory happens to be free at write time.** Per-item bounds (*admission control*), total space (*capacity/eviction*), and freshness (*TTL/invalidation*) are distinct mechanisms that must work together. For rarely read large items, **skip caching and serve from source**; for frequently read large data, favor **projection, pagination, snapshots, or object storage**, using compression/chunking only when measured gains outweigh complexity and consistency risks. Configure separate policies for Caffeine L1, Redis L2, and Spring Cache, then evaluate via memory, evictions, cache hits/misses, source load, latency, and freshness so caching accelerates the system without letting outlier keys degrade everything.
