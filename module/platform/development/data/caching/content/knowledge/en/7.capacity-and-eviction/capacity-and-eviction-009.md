# Estimating Object Size and Metadata Overhead

> **Chapter:** Capacity and Eviction  
> **Module:** DATA_CACHING  
> **Focus:** Calculating a realistic memory budget for caches—including data, keys, storage structures, metadata, replicas, and operational overhead—before finalizing TTL, admission, and eviction.

## Learning Objectives

After this lesson, you can:

1. Distinguish **payload size**, **JVM object size**, **cache-allocated memory**, and **process physical memory**.
2. Break down each capacity consumer: key, value, entry metadata, index structures, expiry, serializers, buffers, and replicas.
3. Estimate capacity from **concurrent keys**, value size distributions, per-entry footprint, and headroom factors rather than multiplying JSON size by total requests.
4. Measure and verify estimates on Caffeine, Redis, and Spring Cache systems.
5. Choose between entry-count bounds, weighted bounds, and memory-budget eviction; recognize the effects of TTL and key cardinality.
6. Design tests measuring hit rate, memory, p95 latency, GC, source load, and near-full cache behavior.

A cache lowers read latency and database load, yet cache memory is finite. To control capacity and avoid evictions that degrade hit rate, you must first answer: **how much memory does a single entry truly consume, and how many entries coexist?**

## 1. Payload Size Does Not Equal Memory Footprint

Suppose an API returns a 1,000-byte JSON payload. You cannot conclude 100,000 entries consume exactly 100 MB of memory:

- **Keys** also take space.
- Backends store **metadata** to look up, expire, or evict entries.
- Values in the JVM can be **graphs of many objects**, not JSON bytes.
- Redis stores keys/values in **internal structures** with overhead; allocators can fragment.
- **Multiple copies** may exist across Redis replicas and per-instance Caffeine caches.
- Memory also serves threads, connections, buffers, persistence, runtime, and GC.

Distinguish these quantities:

| Quantity | Definition | Example |
| --- | --- | --- |
| **Logical data size** | Business information size as modeled | A DTO with name, price, status |
| **Serialized payload size** | Bytes after encoding for cache/network | UTF-8 JSON 1,000 B, Protobuf 640 B |
| **Key size** | Bytes of the cache identifier | 72 B UTF-8 Redis key |
| **Entry footprint** | Key, value, and per-entry cache cost | Content plus node/expiry/index metadata |
| **Cache dataset size** | Total footprint of currently stored entries | 100,000 entries × average footprint |
| **Process memory** | Memory serving the entire process | Redis used memory/RSS or JVM heap + native |
| **Fleet memory** | Total resources across replicas/cache tiers | Redis primary + replicas + all JVMs' Caffeine |

These numbers **are not interchangeable**. JSON size is a helpful metric, yet reflects stored value size accurately only if the cache stores that matching JSON representation.

## 2. Preliminary Per-Entry Estimation Model

Start with the formula:

\[
M_{\text{data}} \approx \sum_{i=1}^{K}
\left(B_{\text{key},i}+B_{\text{value},i}+B_{\text{entry-overhead},i}\right)
\]

Where:

- `K` is the number of **coexisting entries**, not daily read count.
- `B_key` is actual space dedicated to the key.
- `B_value` is value space in the representation stored by the provider.
- `B_entry-overhead` includes metadata, indexing, expiry, or related cache structures.

Next add cache/process-level costs and headroom:

\[
M_{\text{planned}}
\approx
M_{\text{data}} \times F_{\text{allocator/runtime}}
+ M_{\text{global-overhead}}
+ M_{\text{temporary-headroom}}
\]

Factor `F` is only an **initial planning assumption**; calibrate it through measurement. No single factor holds across all Redis versions, JVMs, data types, or fragmentation levels.

When tiers or replicas hold independent copies, sum across each location:

\[
M_{\text{fleet}}
\approx \sum_{\text{instances}} M_{\text{cache instance}}
\]

Never take one `maxmemory` or one heap size and treat it as the entire system's total cost.

### What Every Calculation Must State Explicitly

1. Units: bytes (B), KiB, MiB, GiB or KB, MB, GB?
2. **Concurrent** entry count and distribution by tenant/data type.
3. Value storage format: Java object, serialized bytes, JSON, Redis hash, string, etc.
4. Any expiry metadata, versions, checksums, timestamps, or custom wrappers?
5. How many replicas and cache tiers hold the same data?
6. Are headroom numbers assumed or measured from production?

## 3. Distinguishing Decimal and Binary Units

| Unit | Bytes |
| --- | ---: |
| 1 KB | 1,000 B |
| 1 MB | 1,000,000 B |
| 1 GB | 1,000,000,000 B |
| 1 KiB | 1,024 B |
| 1 MiB | 1,048,576 B |
| 1 GiB | 1,073,741,824 B |

For instance, 100,000 entries × 1,024 B = 102,400,000 B, which is **102.4 MB** or roughly **97.66 MiB**. When discussing heap limits or Redis memory, align on units to avoid under-budgeting right from planning.

**Note on bytes vs. characters:** Java `String.length()` counts UTF-16 code units, not UTF-8 bytes of a Redis key or JSON payload. A Unicode character can take different byte counts depending on encoding. Never multiply character count by a fixed constant to estimate multilingual key sizes.

## 4. Count Concurrent Keys, Not Total Requests

Suppose a system receives 1 million requests/day:

- If 90% repeatedly read 1,000 hot keys, a small working set serves most requests.
- If nearly every request uses a unique filter/user combination, almost 1 million keys can accumulate for the same request volume.

For sizing, measure:

- **Distinct keys within the TTL window** and entries actually coexisting at once.
- New key insertion rate, expiration/eviction rate, and repeat access count.
- Peak entry counts during traffic spikes, warm-ups, batch jobs, or new version rollouts.
- Breakdown by tenant, locale, algorithm version, pagination, and filters.
- Negative entries, placeholders, and tombstones, if stored.

With an approximate new-key rate of `λ` keys/sec and fixed TTL `T` seconds, ideally with **no eviction and minimal key overlap**, estimate:

\[
K_{\text{active}} \approx \lambda \times T
\]

For example, 100 new keys/sec × 600 seconds ≈ 60,000 entries. This formula is solely for forming hypotheses: duplicate keys, refreshes, evictions, expire-after-access, peak hours, and memory bounds make real counts diverge markedly.

A 10-minute TTL does not mean memory holds "10 minutes of requests." Account for the **unique key set over 10 minutes** and how the provider handles expired entries not yet physically reclaimed.

## 5. Size Distributions: Why You Cannot Scale Up One Small Sample

Values rarely share one uniform size. A large tenant's product list can be hundreds of times bigger than a small tenant's; a JSON report can hold many more fields than a typical search result.

Example dataset:

- 90% of entries have 1 KiB payloads.
- 10% of entries have 16 KiB payloads.

Mean payload **per entry** is:

\[
0{.}9 \times 1 + 0{.}1 \times 16 = 2{.}5\ \text{KiB}
\]

Meanwhile, the median/p50 is only 1 KiB. Multiplying `p50 × entry count` underestimates payload by roughly **2.5×** here.

Collect:

| Statistic | Meaning |
| --- | --- |
| Key/entry count | Actual scale of stored dataset |
| Mean/average bytes per entry | Used in total capacity math |
| p50/p95/p99 | Spots abnormally large entries and size variance |
| Max / top-N largest | Finds objects driving memory or GC pressure |
| Breakdown by group/tenant | Avoids blending disparate data into one average |
| Serialized size vs. resident footprint | Separates serializer impact from cache/runtime overhead |

**Never use p95 as an average:** multiplying all keys by p95 severely overestimates. Use the mean from a representative sample or directly measured total size; use p95/p99 to set dedicated guards for large entries.

Remember that sampling by **reads** biases toward hot keys; sampling across **resident keys** better reflects occupied capacity. If sampling by request, recognize and correct for that bias.

## 6. Keys Also Consume Memory and Shape Design

A logical key:

```text
product:v3:tenant-42:product-17:vi-VN
```

May be only a few dozen UTF-8 bytes. Yet embedding entire filter objects, ID lists, uncanonicalized query strings, and timestamps can stretch keys to kilobytes.

Two common key styles:

| Style | Strengths | Costs to Watch |
| --- | --- | --- |
| **Direct key**: prefix + tenant + ID + locale | Easy to debug and invalidate by ID | Length grows with components |
| **Hashed key**: prefix + SHA-256/HMAC digest | Near-constant length for long inputs | Canonicalization/hashing cost; harder to debug; risks if hashing ambiguous inputs |

Hashing keys shrinks **key-name length**, not cached value count when requests still carry distinct inputs. A million unique filter combinations still create a million entries via their digests.

Never place tokens, personal data, or secrets inside key names just because a cache is "internal." Redis keys can appear in logs, debugging tools, or backups. When hiding guessable inputs, consider HMAC with proper secret management; plain hashing does not protect sensitive data.

## 7. JVM: One Object Can Be Many Times Larger Than Logical Data

In Caffeine or any local JVM cache, values are typically object graphs. Actual footprint depends on:

- **Object headers** and JVM alignment.
- **References/pointers** to other objects, arrays, and strings.
- Primitive fields, boxing like `Integer`/`Long`, wrappers, and nested objects.
- Copies of strings/byte arrays, map/list nodes, and spare array capacity.
- JVM implementation, compressed references settings, pointer width, and JDK version.
- Shared references pointing to common data rather than duplicating it.

For example, a three-field class looks tiny:

```java
record ProductDto(
    String id,
    String name,
    java.util.Map<String, String> labels
) {}
```

Yet the cached value can reference:

```text
ProductDto
  +-- String id
  |     +-- byte[] / internal string storage
  +-- String name
  |     +-- byte[] / internal string storage
  +-- Map labels
        +-- internal table / entries
              +-- String key / String value
                    +-- storage arrays
```

You cannot deduce total heap solely from JSON length or declared field count.

### Shallow Size, Graph Size, and Retained Size

- **Shallow size:** direct size of the object itself, excluding referenced objects.
- **Object graph size:** total reachable objects per traversal rules, which may include shared data used elsewhere.
- **Retained size:** heap reclaimable when dropping a root/reference, depending on other reference paths.

These concepts differ. If 20,000 entries point to one shared immutable dictionary table, you cannot sum individual graph sizes and claim the dictionary was duplicated 20,000 times.

### Strings and Encoded Memory

Modern JDKs use **Compact Strings**, where many strings use one byte per Latin-1 character while strings with other characters use two bytes / UTF-16 units internally. Meanwhile, Redis keys and UTF-8 JSON follow different byte rules. Thus:

```java
String text = "Wooden Desk";
int utf16Units = text.length();
int utf8Bytes = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8
).length;
```

The two counts need not match, and **neither equals the full heap footprint of the String**. Measure directly where the value resides.

## 8. What Is Metadata Inside a Cache?

An entry needs data for lookup, expiration, and eviction. Depending on provider and settings, overhead can include:

1. **Indexing:** hash table buckets, nodes, pointers/references, or management structures.
2. **Expiry data:** deadlines or last-access/write timestamps and related metadata.
3. **Eviction/admission:** structures tracking order, access stats, frequency, or entry tiers.
4. **Concurrency:** metadata for thread coordination, loaders, or refresh state.
5. **Versioning/projection:** revisions, schema versions, ETags, tombstones, or app-added checksums.
6. **Allocator:** block-size rounding and fragmentation.
7. **Serializer:** type headers, field names, delimiters, or format wrappers.

Not every backend allocates **one separate metadata object** per entry. Some structures amortize overhead across entries, and some allocate only when specific features are enabled. Measure **marginal cost as entry count grows** alongside per-key sizes.

### Example Scaling with Entry Count

Suppose metadata and indexing average 160 B/entry. For 1,000 entries that is only ~160 KB; for 1 million entries it reaches 160 MB **before counting keys and values**. The 160 B figure is strictly illustrative, not a guaranteed spec for Caffeine or Redis.

For tiny entries, metadata can outweigh payload. With a 40 B value, 50 B key, and 160 B overhead totaling 250 B, payload is only **16%** of the per-entry estimate.

## 9. Serializing an Object: JSON, Binary, Compression, and Hidden Costs

A Java DTO can live in Redis as:

- UTF-8 JSON.
- String or byte array with custom encoding.
- Protobuf/MessagePack or other binary formats.
- A Redis Hash with multiple fields.
- Compressed data.

Sizes differ even for identical business content. JSON repeats field names, whereas binary formats often cut overhead on repeated structures; real outcomes depend on schema and data.

### Measuring Serialized Payload Size in Java

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
ProductDto dto = loadRepresentativeProduct();

byte[] bytes = mapper.writeValueAsBytes(dto);
long serializedBytes = bytes.length;

System.out.println("Payload UTF-8 bytes: " + serializedBytes);
```

`ProductDto` and `loadRepresentativeProduct()` are hypothetical types/helpers. This measures **output from `ObjectMapper` under a specific config**, not full Redis allocation or JVM object footprint.

If the cache provider uses another serializer, measure **that exact serializer** with live type-metadata, null-handling, date/time, and compression settings.

### Does Compression Always Save Resources?

Compression usually shrinks large payloads, yet adds CPU and allocations for compression/decompression, potentially raising p95 latency or temporary buffer usage. For payloads of only a few dozen bytes, compression headers can make values **larger**.

Test with real payload distributions and a sensible compression threshold; compare:

- Compressed byte size.
- Encode/decode CPU and latency.
- Temporary buffer memory under high traffic.
- Hit rate and decompression frequency.
- Schema evolution and serializer compatibility.

Compression does not solve **too many low-reuse keys**.

## 10. Caffeine: maximumSize vs. maximumWeight

Caffeine offers bounds by **entry count** or **defined weight**:

- `maximumSize(n)`: caps entry count; works well when value sizes are fairly uniform.
- `maximumWeight(w)` with `weigher`: caps an app-computed quantity, typically estimated bytes.
- `expireAfterWrite`/`expireAfterAccess`: caps age or idle duration, **without replacing** capacity budgets.

If one entry weighs 100 KiB and another only 100 B, a 10,000-entry cap makes total footprint unpredictable.

### Example Weight by Byte Estimate

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;

long maxWeightBytes = 64L * 1024 * 1024;

Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(maxWeightBytes)
    .weigher((String key, byte[] value) -> {
        long estimated =
            128L + // assumed average overhead for entry/key
            key.getBytes(StandardCharsets.UTF_8).length +
            value.length;

        // Weigher returns int; reject oversized values before caching.
        return Math.toIntExact(estimated);
    })
    .recordStats()
    .build();
```

**Key deployment notes:**

1. `128L` is strictly an illustrative assumption to calibrate via heap measurements.
2. `maximumWeight` bounds **total estimated weight**, not exact total heap consumed. Caffeine still maintains internal structures, root references, and runtime overhead.
3. Weight is computed at entry creation/update per cache rules; if an array or object **is mutated after `put`**, weight does not adjust automatically. Avoid mutable cached values or copy when needed.
4. Values exceeding `weigher`'s `int` range or too large for the budget should be **excluded from caching** via an explicit policy rather than relying on `Math.toIntExact` on the request path.
5. Weights must reflect bytes retained in **cache heap**, not blindly copying a DTO's serialized byte count without adding object graph costs.
6. Caffeine uses frequency/recency-optimized admission/eviction; `maximumSize` and `maximumWeight` should not be interpreted as pure LRU with an exact instantaneous byte cap.

Cache heap budgets must fit within **remaining heap after application needs**, GC headroom, and other buffers—never dedicate 100% of `-Xmx` solely to cache entries.

## 11. Measuring JVM Heap Instead of Blindly Guessing

For caches storing Java objects, object-layout tools such as **Java Object Layout (JOL)** can be used in test environments.

Illustrative example:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

ProductDto dto = loadRepresentativeProduct();

System.out.println(ClassLayout.parseInstance(dto).toPrintable());
System.out.println(GraphLayout.parseInstance(dto).totalSize());
```

This requires the JOL dependency and application types. `ClassLayout` shows direct layout; `GraphLayout` walks reachable objects, so its figure need not match **true retained size** of an entry in a live app, especially with shared objects.

### More Reliable Measurement Procedure

1. Use **distribution-representative data**, not one small DTO.
2. Warm up the JVM, build a baseline cache, and load enough entries for clear signal.
3. Observe steady-state heap used, heap dumps, or object histograms where possible; avoid relying on a single uncontrolled `Runtime.totalMemory()-freeMemory()` call without GC control.
4. Compare memory growth between an empty cache and a populated one, including keys and index structures.
5. Repeat across rising cardinality levels and different value types.
6. Record JDK version, heap flags, compressed references, GC, and serializer for reproducibility.

A microbenchmark test does not automatically mirror production with multiple threads, refresh setups, or shared references. Combine per-entry measurements with process-wide telemetry.

## 12. Redis: Small Payloads Can Still Cost Significant Memory

Redis stores keys/values in internal data structures. Memory footprint varies by:

- Key/value type (string, hash, list, set, sorted set).
- Key length and encoded value length.
- Internal encodings optimized for small/large data and field/member counts.
- Expiry metadata and indexing structures.
- Allocator rounding, fragmentation, and Redis version.
- Client, replication, persistence, and background system buffers.

There is no universal constant "Redis always adds N bytes per key." Measure directly:

```redis
MEMORY USAGE product:v3:t42:p17
PTTL product:v3:t42:p17
INFO memory
MEMORY STATS
```

Meaning:

- `MEMORY USAGE key` returns estimated bytes used by **key and value** per Redis accounting for an existing key, including relevant overhead; it does not cover full RSS or replica costs.
- For complex collections, `MEMORY USAGE` accepts `SAMPLES` to control element sampling; `SAMPLES 0` scans more thoroughly yet is costly on large keys.
- `INFO memory` reports `used_memory`, `used_memory_rss`, memory limits, and related indicators. RSS can exceed used memory due to allocator behavior, fragmentation, and other factors.
- `MEMORY STATS` breaks down memory usage; exact field names vary by version.
- `PTTL` shows remaining TTL in milliseconds, **not** key footprint.

### Why Does MEMORY USAGE Differ from RSS?

Suppose sampled keys estimate 120 MiB while process RSS is 220 MiB. The gap can come from the allocator, memory fragmentation, client buffers, replication buffers, runtime structures, and memory not yet returned to the OS.

Never add full RSS onto per-key cost and then apply a fragmentation multiplier again. Separate:

- **Dataset:** estimated from keys/values and key count.
- **Global overhead:** server state, connections, replication, persistence.
- **Allocator/fragmentation:** observed via process-level metrics.
- **Peak headroom:** RDB forks, AOF rewrites, or traffic bursts can create temporary copy-on-write or buffer costs depending on config.

When setting `maxmemory`, understand the eviction policy, which memory categories count toward the limit in your version, and which buffers grow when replicas lag. `maxmemory` is no promise that process RSS never exceeds that value.

## 13. Redis: Storage Structure Alters Footprint

The same product can be stored as a JSON string:

```redis
SET product:v3:t42:p17 "{\"id\":\"p17\",\"name\":\"Desk\"}" EX 300
```

Or as a hash:

```redis
HSET product:v3:t42:p17 id p17 name Desk
EXPIRE product:v3:t42:p17 300
```

There is no fixed rule that hashes are always smaller than JSON strings. Internally Redis uses multiple encodings and conversion thresholds depending on version/config; small field counts, field lengths, and per-field updates all shift outcomes.

Benchmark with the **same sample dataset**:

1. Write N keys as JSON strings and sum `MEMORY USAGE` across samples.
2. Write equivalent data into a separate namespace as hashes and measure similarly.
3. Compare read/write ergonomics, serialization, latency, TTL, partial updates, and tooling costs.
4. Clean up test data and avoid overloading production Redis.

For tiny products, per-key metadata can dominate; packing many items into one large key saves key overhead yet complicates per-item TTL/eviction, invalidation, concurrent access, and hot-key risks. Never pack data purely on memory footprint.

## 14. Spring Cache: The Abstraction Does Not Determine Memory

In Spring Cache, `@Cacheable` only describes caching method calls; storing on heap or in Redis depends on the configured `CacheManager` and provider.

```java
@Cacheable(cacheNames = "product-details", key = "#tenantId + ':' + #id")
public ProductDto getProduct(String tenantId, String id) {
    return repository.findProduct(tenantId, id);
}
```

With Caffeine, values can live as JVM object graphs. With Redis, values are serialized by the active serializer. Thus the exact same method and request set can produce markedly different footprints.

Checklists must reflect the **real implementation**:

| Question to Verify | Caffeine CacheManager | Redis CacheManager |
| --- | --- | --- |
| How are values stored? | JVM objects/references | Bytes/serialized structures |
| Capacity limit | `maximumSize` or `maximumWeight` per config | `maxmemory` + eviction policy + TTL, topology |
| TTL | `expireAfterWrite`/`Access` or custom policy | Entry TTL per Redis cache configuration |
| Metadata/index | Java objects and Caffeine internals | Redis internal structures, expiry tables |
| Copies | Each JVM holds separate local state | Redis primary/replicas, plus any L1 tiers |
| Non-value costs | GC pressure and managed heap | Network/serialization, buffers, fragmentation |

Never assume "we use Spring Cache so `cache.max-size=10000` is enough" unless the provider actually applies that limit. Verify active cache names, policies, serializers, and live metrics after startup.

## 15. Worked Example from Samples and Transparent Assumptions

Suppose we are sizing a multi-tenant Redis L2 cache. **Illustrative** figures:

| Variable | Value |
| --- | ---: |
| Peak coexisting entries | 100,000 |
| Mean serialized payload per entry | 1,024 B |
| Mean key length | 64 B |
| Estimated overhead/index/expiry | 160 B/entry |
| Assumed runtime/fragmentation factor | 1.30 |
| Redis copies holding this dataset | 2 |
| JVM L1 caches | Sized separately |

**Step 1 — Single entry before headroom:**

\[
B_{\text{entry}} = 1024+64+160=1248\ \text{B}
\]

**Step 2 — Dataset for one Redis instance:**

\[
100000\times1248
=124800000\ \text{B}\approx119{.}0\ \text{MiB}
\]

**Step 3 — Apply illustrative 1.30 factor:**

\[
124800000\times1{.}30
=162240000\ \text{B}\approx154{.}7\ \text{MiB}
\]

**Step 4 — Two Redis copies:**

\[
2\times154{.}7\approx309{.}4\ \text{MiB}
\]

This is only **estimated total dataset footprint across two copies** after an assumed factor, excluding exact connection costs, replication buffers, persistence, peaks, OS memory, or L1 caches.

**Step 5 — Caffeine L1:**

Suppose 4 JVMs each keep up to 20,000 entries, with measured heap footprint around 1,740 B/entry:

\[
4\times20000\times1740
=139200000\ \text{B}\approx132{.}8\ \text{MiB}
\]

Combined estimated dataset memory across Redis and Caffeine totals roughly **442.2 MiB**, distributed across **different processes and machines**. Do not set 442.2 MiB as `maxmemory` on one Redis node; each Redis node must be sized for its own dataset, overhead, and headroom.

**Step 6 — Verify:** load representative data and measure `MEMORY USAGE`, `INFO memory`, heap/JFR, actual key counts, evictions, and peak load. Replace the 160 B and 1.30 assumptions with provider-measured numbers.

## 16. Beyond Average Memory: Budget for Peaks and Version Rollouts

Peak memory can exceed steady state because of:

- **Cold start/warm-up:** many keys load simultaneously; loaders hold temporary payloads/buffers.
- **Schema or key version rollouts:** old and new versioned entries coexist until TTL/eviction clears the old ones.
- **Index rebuilds or precomputation:** many results are generated before user reads occur.
- **Bulk writes:** rising key counts or expanding payloads.
- **Cache stampedes:** concurrent missing requests can hold temporary data/load tasks in memory.
- **Redis persistence/forking:** copy-on-write or temporary buffers may spike depending on config.
- **GC:** heap needs slack for allocations and collection cycles, never packed right up to the ceiling.

A guiding planning formula:

\[
M_{\text{budget}} =
M_{\text{steady}} +
M_{\text{peak-transient}} +
M_{\text{safety-headroom}}
\]

Calculate **per process/node** against physical RAM or container limits. Avoid treating 100% of `-Xmx` or `maxmemory` as safe budget for cached values.

For 30% headroom defined as "use at most 70% of allocated budget":

\[
M_{\text{available for dataset}} = 0{.}7\times M_{\text{allocated}}
\]

and `M_allocated = M_dataset / 0.7`. Dividing by 0.7 differs from adding 30% to the dataset (multiplying by 1.30). State your **headroom definition** explicitly to avoid under-provisioning.

## 17. TTL and Eviction Impact Capacity Differently

TTL governs time-based lifetime; eviction limits data when the cache must reclaim resources.

| Phenomenon | Can Happen Before TTL? | What to Measure |
| --- | --- | --- |
| Entry evicted due to capacity | Yes | Eviction count and size/weight, hit rate |
| Entry expired by TTL yet not physically freed | Can linger briefly in memory | Expiration/cleanup and real footprint |
| Entry refreshed, changing TTL | Depends on provider/policy | Entry age, refresh load, stale age |
| New entry rejected from admission or quickly evicted | Yes | Reuse level, size distribution |
| Cache stampede after bulk expirations | Yes | DB QPS, pending loads, and p95 latency |

**Shortening TTL** generally reduces live entries yet increases misses and source load. **Extending TTL** can boost hit rate yet consumes memory and widens staleness windows without proper invalidation. **Shrinking capacity** drives more evictions, pushing load back to the DB even before keys hit TTL.

In Redis, choose `maxmemory-policy` to fit your needs. Some policies evict keys via approximate LRU/LFU, some consider only keys with expiry, and `noeviction` can reject memory-allocating writes at the limit. Never assume Redis automatically evicts arbitrary keys to guarantee every cache `put` succeeds.

## 18. Sizing by Real Benefit: Hit Rate, Latency, and Source Load

A 500 MiB cache with a high hit rate can be worthwhile if it cuts tens of thousands of DB queries per second; conversely, a 5 GiB cache where entries are read once wastes memory/GC for little gain.

When testing budgets of `64, 128, 256, 512 MiB`, measure under the **same workload**:

- Cache hit rate and miss rate **by data type**.
- Avoided DB/API/computation calls.
- End-to-end p50/p95/p99 latency.
- CPU, heap used, GC pauses/allocation rate, or Redis used memory/RSS.
- Evictions, evicted entry sizes, and hot-key retention.
- TTL/refresh/invalidation behavior and data freshness.
- Key growth rate and peak memory during deploys/spikes.

A real curve often shows saturation: raising budget from 64 to 128 MiB lifts hit rate from 60% to 90%, while 256 to 512 MiB moves it only from 95% to 95.2%. These numbers are **hypothetical examples**; use traces or A/B tests to locate the sweet spot.

Never treat hit rate as the sole metric: 99% hit rate is easy if serving very stale data. Capacity policy must pair with freshness and correctness.

## 19. Common Estimation Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using JSON length as heap size | Omits object headers, references, and collections | Measure object graphs and heap deltas |
| Using total requests as entry count | Overstates or misestimates the working set | Count distinct active keys per TTL window |
| Using only median size | Misses heavy tail of large entries | Use mean and p95/p99 distributions |
| Ignoring key/expiry/index metadata | Under-sizes caches with many small entries | Measure per-key overhead, Redis `MEMORY USAGE` |
| Ignoring serialization | Redis values can be much larger than imagined DTOs | Measure bytes from the actual serializer |
| Summing graph sizes of shared objects | Overestimates heap | Check shared references and retained size |
| Treating `maximumWeight` as exact heap bytes | Budgets too close to `-Xmx`, causing GC pressure | Calibrate weights and keep headroom |
| Forgetting replicas and L1 tiers | Total cluster footprint exceeds plan | Account per instance and per tier |
| Treating `maxmemory` as an RSS cap | Containers OOM before dataset hits expected limit | Monitor `used_memory`, RSS, overhead/buffers |
| Ignoring peak / version rollouts | Memory spikes during rollouts | Model peak scenarios and safety headroom |
| Optimizing compression alone | Raises CPU/latency while key cardinality stays high | Measure end-to-end pipeline impact |
| Cutting capacity without tracking misses | Shifts load to DB, triggering cascading failures | Compare p95, source QPS, and evictions |

## 20. Practical Workflow for Building a Capacity Budget

For a specific cache group, proceed in order:

1. **Identify stored cache values:** objects or byte arrays/JSON/hashes? Which fields are included; is there per-entry version/TTL metadata?
2. **Define key units:** tenant, locale, entity, filter, version; estimate cardinality and spike triggers.
3. **Collect representative samples:** measure byte lengths, mean, p50/p95/p99, largest entries; stratify by tenant/data type.
4. **Measure the provider:** use JOL/heap deltas for Caffeine; use `MEMORY USAGE`, `INFO memory`, and structural metrics for Redis.
5. **Calculate per tier/replica:** check entry overlap, L1/L2 ratios, and copy counts.
6. **Budget for peaks:** overlapping schema rollouts, cache warm-up, TTL changes, replication buffers, persistence, GC.
7. **Set capacity policies:** suitable Caffeine `maximumSize/maximumWeight`; Redis `maxmemory/maxmemory-policy`; oversize caps, admission, TTL, and invalidation.
8. **Run realistic load tests:** measure memory/RSS/heap, GC, evictions, hit rate, p95/p99 latency, and DB QPS.
9. **Tune and alert:** track key growth and oversized entries; alert near capacity per instance and per tenant as needed.
10. **Verify correctness:** capacity eviction must never leak another tenant's data; cache misses must reload properly and invalidation must still work.

### Minimum Sizing Worksheet

| Field | Example Entry to Fill |
| --- | --- |
| Cache name / data source | `product-details` / PostgreSQL |
| Value representation | UTF-8 JSON in Redis; DTO objects in Caffeine |
| Key format | `product:v3:{tenant}:{id}:{locale}` |
| Active keys p95/peak | Coexisting entries during peak hours |
| Mean serialized payload | B/entry from live sample |
| Mean resident footprint | B/entry measured on provider |
| Entry key + metadata overhead | B/entry or calibrated estimation function |
| Redis copy count | Planned primary/replicas |
| JVM L1 count | Instance count and per-instance working set |
| Peak multiplier / headroom | Definition and observed evidence |
| TTL / eviction / admission | Group-specific configuration |
| Acceptance metrics | Hit/miss, DB QPS, p95, stale age, RSS/heap, GC |

## 21. Practice Exercise: High Entry Count with Skewed Payloads

Suppose a cache group has these **hypothetical** specs:

- 50,000 coexisting entries.
- 80% of entries have 512 B payloads; 20% have 8,192 B payloads.
- Average key length is 70 B.
- Metadata/index/expiry is estimated at 180 B per entry.
- Temporary overhead/fragmentation factor is 1.25.
- Redis deploys one primary and one replica holding the same dataset.
- Each JVM also runs Caffeine L1, though L1 footprint measurements are not yet available.

**Questions:**

1. What is the mean payload per entry in bytes? Why should p50 not be multiplied across all 50,000 entries?
2. Estimate the dataset size of **one** Redis instance before the 1.25 factor in bytes and MiB.
3. After applying the factor, how many MiB does one Redis instance need for this estimate? How much across both copies combined?
4. Should that number be treated as the exact final RAM to allocate for Redis? What additional costs must be added?
5. What else should you measure before setting Caffeine `maximumWeight` and Redis `maxmemory`?
6. If the 20% large entries are read only once before expiring, how would you adjust admission/TTL policies?

### Reference Hints

**Question 1 — Mean payload:**

\[
0{.}8\times512+0{.}2\times8192=2048\ \text{B}
\]

Because 20% of entries are large, the 512 B median does not reflect total capacity.

**Question 2 — Single entry and single Redis dataset:**

\[
B_{\text{entry}}=2048+70+180=2298\ \text{B}
\]

\[
M_{\text{raw}}=50000\times2298=114900000\ \text{B}
\approx109{.}6\ \text{MiB}
\]

**Question 3 — Applying the assumed factor:**

\[
M_{\text{estimated}}=114900000\times1{.}25
=143625000\ \text{B}\approx137{.}0\ \text{MiB}
\]

Two copies: roughly **274.0 MiB**, spread across two Redis instances before extra overhead.

**Question 4 — Not the final RAM allocation:** also budget for process memory, client/replication buffers, persistence/forking, load spikes, varying fragmentation, and safety headroom. Set memory budgets **per instance**, never summing two copies into one node's limit.

**Question 5 — Additional measurements:** `MEMORY USAGE` on representative samples, `INFO memory`/RSS, peak key counts, p95/p99 payloads, L1 heap deltas/JOL, eviction policy, DB latency, and hit rate by size bucket.

**Question 6 — Adjustments:** test caching only re-read groups, rejecting oversized entries, or using a justified short TTL; measure memory savings against hit rate and DB QPS. Do not blindly ban every large entry since some large yet super-hot entries can save substantial source load.

## 22. Checklist Before Locking Cache Capacity

- [ ] Tracked **active keys** over time, not just read counts / total requests.
- [ ] Collected mean and p50/p95/p99 payload sizes across distinct groups.
- [ ] Accounted for key, value, metadata, expiry/index, and serialization bytes.
- [ ] Distinguished wire bytes, JVM graph, retained heap, Redis used memory, and RSS.
- [ ] Measured on actual providers, noting JDK/Redis/serializer versions.
- [ ] Sized each Redis replica and each Caffeine L1 instance separately.
- [ ] Added buffers, peaks, deploy rollovers, persistence, and GC headroom.
- [ ] Calibrated `maximumWeight` limits with heap measurements.
- [ ] Configured appropriate Redis `maxmemory-policy` and tested near-full memory behavior.
- [ ] Analyzed large entries, key cardinality, tenant skew, and cache stampedes.
- [ ] Tested multiple capacity tiers comparing hit rate, latency, source QPS, and GC/RSS.
- [ ] Verified eviction/expiry never compromise correctness or freshness.
- [ ] Set metrics and alerts for memory growth, eviction storms, and oversized entries.

## Conclusion

A cache entry's size includes far more than business payload: **key, value, metadata, indexing, expiry, serializer, allocator, and runtime costs**. In distributed caches, also account for replicas and per-instance cache tiers. Multiplying `entries × JSON bytes` works only as a raw payload estimate, never as a sufficient basis for capacity decisions.

Sample value distributions, measure on actual Caffeine/Redis providers, budget per instance, and reserve headroom for peak loads. Combine capacity bounds, TTLs, eviction, and admission while tracking hit rate, source load, latency, and staleness. That is how to design caches that deliver real operational gains while keeping memory and correctness under control.
