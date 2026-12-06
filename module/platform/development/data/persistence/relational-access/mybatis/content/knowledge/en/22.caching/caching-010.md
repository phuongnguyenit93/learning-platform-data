# Eviction Policies, Expiration, and Capacity Limits

MyBatis's second-level cache can reduce database queries, yet it also holds data in memory and can return results that are no longer fresh. Three questions must be addressed separately: which entry is evicted when the cache is full, when data is cleared over time, and how many entries the cache is allowed to keep.

In MyBatis, the three commonly used configuration groups are `eviction`, `flushInterval`, and `size` on the `<cache>` element. Understanding their true meaning helps choose configurations suited to real Java queries, rather than treating the cache as a self-optimizing memory area that guarantees fresh data.

## 1. Distinguishing the Three Mechanisms

| Mechanism | Main Question | Example |
|---|---|---|
| Policy-based eviction | When making room, which entry is dropped? | LRU drops the least recently used entry |
| Time-based flush | Has the interval to refresh the cache region elapsed? | `flushInterval="60000"` |
| Capacity limit by entry | How many entries does the cache hold per the active implementation? | LRU with `size="512"` |

Beyond these three mechanisms, a mapper can also request cache invalidation when executing statements, typically `insert`, `update`, or `delete` with `flushCache=true`.

An entry can disappear before the timed flush interval arrives because it was evicted due to capacity limits or because a write command cleared the cache region. Conversely, without a timed setting and without an invalidation event, an entry can stay alive for a long time when not hit by the eviction policy.

## 2. XML Cache Defaults

Simple declaration:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <cache/>

    <!-- resultMaps and statements -->
</mapper>
```

With MyBatis's default cache implementation, key points include:

| Attribute | Default Value or Behavior |
|---|---|
| `eviction` | `LRU` |
| `size` | 1,024 entries in the default LRU configuration |
| `flushInterval` | No timed flush interval configured |
| `readOnly` | `false`, default read/write mechanism uses serialization to create copies |

`<cache/>` must be declared for a namespace that wants to use the second-level cache, or that namespace must reference a cache via `<cache-ref>`. `cacheEnabled=true` at the configuration level enables the second-level infrastructure but does not automatically create caches for every mapper.

These attributes do not configure the local cache of `SqlSession`. The local cache has a different scope and lifecycle; in particular, `size` on `<cache>` does not cap the number of results retained across all open sessions.

## 3. LRU Policy

LRU stands for Least Recently Used. When evicting an entry due to exceeding the limit, this policy prioritizes dropping the entry accessed least recently.

Example cache holding at most three entries, ordered left-to-right from least recently used to most recent:

```text
Load A, B, C:      [A, B, C]
Read A again:      [B, C, A]
Load D:            [C, A, D]  -> B is evicted
```

LRU fits when the active dataset exhibits locality: certain products, configurations, or categories are read repeatedly more often than others.

```xml
<cache eviction="LRU"
       size="512"
       readOnly="false"/>
```

LRU does not inherently understand “business importance.” A very large report read frequently can consume significant memory while counting as just one entry, the same as a single-row query. LRU also fails to perform well when a program continuously scans a key set much larger than the cache limit.

For example, if each job pass reads 20,000 distinct products in sequence while the region only keeps 512 entries, subsequent passes may evict entries before they are reused. The application then pays storage and eviction overhead while gaining few cache hits.

## 4. FIFO Policy

FIFO is First In First Out. Eviction is based on insertion order into the cache; re-reading an entry does not make it the newest the way LRU updates recency.

With the same sequence of operations:

```text
Load A, B, C:      [A, B, C]
Read A again:      [A, B, C]
Load D:            [B, C, D]  -> A is evicted
```

Configuration:

```xml
<cache eviction="FIFO"
       size="512"
       readOnly="false"/>
```

FIFO is easy to reason about when data is accessed relatively sequentially or insertion time is meaningful to usage. However, a heavily read entry can still be evicted simply because it was added early.

Do not pick FIFO merely because the name sounds simpler. Compare cache hit rates and actual costs under a query sequence representative of the application.

## 5. SOFT and WEAK: Lifetime Depends on Garbage Collection

MyBatis also supports policies using soft or weak references:

```xml
<cache eviction="SOFT"/>
```

```xml
<cache eviction="WEAK"/>
```

### 5.1. SOFT

Soft references allow the JVM to reclaim objects based on memory policy and the garbage collector. A cache entry can disappear when the system experiences memory pressure, even if the application performed no business-driven clear.

Characteristics to weigh:

- When an entry disappears is not easily predictable from mapper call counts alone.
- When memory pressure rises, the cache can lose many results and trigger extra queries.
- Soft references cannot be treated as a tightly controlled byte-based heap cap.

### 5.2. WEAK

Weak references allow objects to be collected once no suitable strong references keep them alive. Thus, data can be evicted more aggressively and hit rates can be less stable across GC cycles.

This is not a mechanism to “keep data until the system nearly runs out of memory.” Do not use it as a TTL or as a retention-duration guarantee.

### 5.3. Meaning of `size` Depends on Implementation

With built-in LRU and FIFO, `size` controls the entry count under the respective policy. For caches using soft/weak references, the size attribute in the implementation relates to the number of strong references retained to curb premature collection; do not deduce a hard key limit or byte cap solely from sharing the same attribute name.

If choosing SOFT, WEAK, or a custom eviction class, inspect the configuration contract of the implementation used and measure behavior in a realistic environment. Do not take a sizing formula meant for LRU and assume it keeps the exact same meaning across every cache type.

| Policy | Eviction Basis | What to Watch Out For |
|---|---|---|
| LRU | Recent usage | Sensible when a key subset is read repeatedly |
| FIFO | Insertion order | Frequently read entries can still be evicted for being added early |
| SOFT | Soft references and JVM policy | Lifetime cannot be predicted from cache config alone |
| WEAK | Weak references and GC eligibility | Can lose entries early; does not replace TTL |

## 6. `flushInterval`: Timed Region Flushing

Example:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` is in milliseconds. In the example, the configured interval is 60,000 ms, equivalent to 60 seconds.

With MyBatis's default scheduled cache mechanism, interval checking is tied to cache access operations. It does not mean MyBatis spawns a background task running on the exact second to proactively wipe the region even when nobody uses it.

### 6.1. Not a Per-Entry TTL

Consider a cache region with a 60-second interval. If the current check baseline begins near `t=0`:

```text
 t=0s        t=50s      t=61s
  |            |          |
  Load A       Load B     Access cache, detect interval elapsed
                          -> cache region is cleared per periodic mechanism
```

B can be cleared even though it was added only about 11 seconds earlier. This is interval-based region flushing, not a guarantee that every individual entry lives a full 60 seconds from insertion.

Exact timestamp behavior also depends on when the cache region was created and prior flushes. The diagram aims to distinguish the two models, not predict exact milliseconds for every run.

### 6.2. Not Immediate Invalidation When Data Changes

If an admin tool updates a table after results were cached, MyBatis does not automatically know about it just because `flushInterval` exists. Before the next flush, the application can still receive stale data.

If business logic requires reading fresh prices, balances, or statuses right after a specific change, design proper invalidation paths and transactions. Setting a smaller interval can reduce stale-data duration in typical cases, yet does not provide strong consistency by itself.

### 6.3. No Access Does Not Mean Data Was Physically Removed

When there are no cache operations for a long period, objects can still remain held until the check mechanism is triggered on the next operation. Therefore, do not treat `flushInterval` as a proactive clock-driven memory-reclamation guarantee.

Also distinguish data remaining in memory from whether it will be served on the next read. Detecting an elapsed interval can cause that read to discard the stale entry and query again.

## 7. `size` Is Entry Count, Not Row Count or Byte Size

This is a common misconception when bounding cache memory.

```xml
<cache eviction="LRU" size="1000"/>
```

With default LRU, this setting caps the number of cache entries. One entry is identified by one query key, not by one database row.

Example:

| Query | Result | Cache Entries Created per Key |
|---|---|---|
| `findById(10)` | One product | One entry |
| `findAll()` | 20,000 products | One entry |
| `findPage(0, 50)` | 50 products | One entry |
| `findPage(50, 50)` | 50 other products | Another entry |
| `findByCategory(5)` | Many products | One entry |

Two queries can contain many overlapping rows yet store two separate results. MyBatis does not turn the cache region into a deduplicated per-entity store keyed by primary key.

When dynamic SQL produces many conditions or parameters have high cardinality, the key count grows as well. For instance, free-text keyword search or arbitrary time ranges can generate many entries that are rarely read again.

## 8. Estimating Real Memory Usage

A starting formula for an LRU region is:

```text
Cache region memory
  ≈ held entry count × average size of one entry
    + query keys
    + management structures and cache wrappers
```

For example, 400 entries with an average payload of 20 KiB already equals about 7.8 MiB of payload. That excludes keys, management objects, size variance, and memory from unusually large results.

If a `findAll()` entry contains tens of thousands of beans, it can be vastly larger than a `findById` entry. Inspect the size distribution, not just the average of a small sample.

### 8.1. Cost of Read/Write Mode

With the default `readOnly=false`, the cache uses serialization to make copies. Memory and CPU overhead are also affected by:

- Serialized data held in the cache.
- Deserialized objects constructed to return to callers.
- Beans or lists still held in sessions' local caches.
- Other references in services, responses, background tasks, or queues.

Returned objects and the serialized graph must satisfy the default mechanism's `Serializable` requirement. Do not check only the root bean if it contains custom types inside.

### 8.2. Multiple Namespaces and Multiple Sessions

Suppose there are 30 namespaces, each with `<cache size="1000"/>`. That can be 30 regions with separate limits, not a total cap of 1,000 entries for the application.

Conversely, namespaces using `<cache-ref>` to the same cache share that region's limit. Do not multiply `size` once for each referencing namespace.

Beyond the second level, dozens of open transactions can still hold large results in local caches. Reducing second-level `size` does not free objects still referenced by active sessions or application code.

### 8.3. How to Reduce Cost Before Increasing Heap

- Fetch only needed columns, avoiding loading large text or binary fields on every query.
- Limit row counts and paginate where appropriate for the business case.
- Do not cache search queries indiscriminately when the same key is unlikely to be reused.
- Separate queries returning very large results so policies can be decided independently.
- Keep session and transaction lifecycles reasonable.
- Measure data sizes and access distributions before increasing entry counts.

Do not enable `readOnly=true` just to avoid serialization cost if callers still mutate result beans. That mode can share objects directly and requires proper immutable usage.

## 9. Combining with Write-Driven Invalidation

Example shared read/write namespace:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <cache eviction="LRU"
           size="512"
           flushInterval="60000"
           readOnly="false"/>

    <select id="findNameById"
            resultType="java.lang.String"
            useCache="true">
        SELECT name
        FROM product
        WHERE id = #{id}
    </select>

    <update id="rename" flushCache="true">
        UPDATE product
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

After a write is processed and committed properly, the invalidation mechanism can clear the region before the 60-second interval arrives. `flushInterval` does not delay a write's flush request until the configured interval expires.

Similarly, LRU can evict an entry due to capacity even if it was loaded only seconds ago. The mechanisms act together on the region; they do not replace one another.

If another mapper updates the same table without sharing the cache, a timed interval does not fix the missing invalidation scope. Inspect namespaces, `cache-ref` if used, `flushCache`, and write paths outside MyBatis.

## 10. Cache Expiration Does Not Create Transactional Guarantees

The second-level cache is tied to MyBatis's transactional cache mechanism. Read results can wait until published per the transaction/session lifecycle; region flush requests must also be viewed relative to commit and rollback.

In concurrent environments, when SQL runs, when a write transaction commits, and when a cache entry is published can all differ. An earlier-read result does not become fresh data merely because it gets placed into the cache later.

Therefore, do not infer that `flushInterval=60000` guarantees every result across all sessions is always fresher than 60 seconds. You must also account for:

- Duration and isolation level of database transactions.
- Local caches of active sessions.
- Overlapping read/write transactions.
- Write sources unknown to the cache mechanism.
- Single-instance vs. multi-instance application deployment.

With the default in-memory cache, two JVMs do not synchronize automatically just because they share the same XML. Identical expiration settings also do not keep two cache regions containing the same contents at every instant.

## 11. Choosing Configurations by Workload Pattern

The values below illustrate the thought process, not universal optimal parameters for every project.

### 11.1. Small Catalog, Heavy Reads, Rare Writes

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="300000"
       readOnly="false"/>
```

You can start with a moderate entry count, monitor hit rates, result sizes, and invalidation paths when updating the catalog. A long interval only makes sense if the business accepts the corresponding staleness and write paths are controlled.

### 11.2. Many Queries with Random Keys

If every user sends a nearly unique filter, increasing `size` is unlikely to bring significant benefit. You can skip the second-level cache for that query:

```xml
<select id="searchProducts"
        resultType="example.catalog.ProductSummary"
        useCache="false">
    SELECT id, name
    FROM product
    WHERE name LIKE #{keyword}
</select>
```

`useCache=false` does not disable the local cache. This is a decision specific to the second level; mapping and result row limits still need proper configuration in the application.

### 11.3. One Namespace with Both Small and Very Large Results

Reducing `size` alone may not suffice because one large entry still consumes substantial memory. Review query scope, pagination, selected columns, and per-statement cache enablement.

If splitting namespaces to give separate regions, redesign invalidation across mappers. Memory organization must not break data consistency relationships.

### 11.4. Continuously Written Data

When every write flushes the region, entries may be cleared before being reused. Before raising `size` or switching LRU to FIFO, determine whether second-level caching fits that data at all. A well-optimized query without second-level cache can be simpler in this case.

## 12. Measuring and Testing

Measure at least these metric groups:

| Group | What to Observe |
|---|---|
| Effectiveness | JDBC query count, cache hits/misses, response time |
| Memory | Heap, result sizes, growth after loading many keys |
| GC | Frequency, pause times, behavior changes under memory pressure |
| Invalidation | Write frequency and how often the region must be cleared |
| Correctness | Data read after commit, rollback, and external updates |

### 12.1. Testing LRU/FIFO Limits

You can use a small cache region with `size="2"` in a dedicated test:

1. Session A reads key A and commits.
2. Session B reads key B and commits.
3. A new session reads A to trigger a re-access.
4. Another session reads C and commits.
5. Use a new session to read the keys and identify which entry was evicted.

With LRU, re-accessing A affects eviction selection; with FIFO, re-reading does not refresh insertion order. Count actual SQL executions to identify misses while keeping each step unmasked by the local cache.

### 12.2. Testing Intervals

Prepare an isolated factory, a test mapper, and a sufficient interval to observe:

1. Load data and complete publishing to the second-level cache.
2. Read again before the interval expires to verify a hit under controlled conditions.
3. After the interval passes with a reasonable time margin, access again using a new session.
4. Verify the cache does not keep serving the old entry and a reload query runs when appropriate.

Avoid tests depending on a tight `sleep` window because CI scheduling and cache creation timing can make results flaky. If building a custom cache with an injectable clock, you can test time using a controllable time source; that is a custom feature to design, not an assumption that the default cache exposes that API.

### 12.3. Testing Memory

Create representative datasets and access sequences, including large results. Observe heap across multiple load and eviction cycles while accounting for live references in sessions and the application.

Do not run only a few rows and assume the configuration is safe for queries returning tens of thousands of rows. For SOFT/WEAK, do not write tests asserting that a `System.gc()` call definitely evicts a specific entry at an exact moment; that API makes no such guarantee.

## 13. When Using a Custom Cache

`<cache>` can specify a custom cache implementation. Attributes, wrappers, and eviction mechanisms may then differ from the default cache; read the implementation's contract rather than assuming all attributes apply identically.

In particular, verify:

- Whether limits count entries, weight, or estimated bytes.
- Whether expiration runs from write time, last access time, or clears the whole region.
- Whether expiration is handled on access or by a background job.
- Whether it synchronizes across multiple instances and how invalidation is handled.
- Serialization requirements, thread safety, and behavior on cache failure.

If requirements demand per-entry TTL, weight-based limits, and detailed observability metrics, pick or build a mechanism that explicitly satisfies them. Do not rename an attribute “TTL” and assume default `flushInterval` carries the same semantics.

## 14. Misconceptions to Avoid

| Claim | Accurate Understanding |
|---|---|
| `size=1000` means keeping at most 1,000 rows | With default LRU, it is 1,000 query entries; each entry can hold many rows |
| `size` sets a heap ceiling in bytes | There is no such guarantee in the default configuration |
| `flushInterval` is a per-entry TTL | The default mechanism flushes the region on an interval when checked |
| When the interval expires, a background thread always clears immediately | The default mechanism is tied to cache access operations |
| A small enough TTL guarantees data is always right after writes | Transactions, invalidation, sessions, and external write sources must all be considered |
| SOFT/WEAK automatically solves all memory pressure | Collection depends on the JVM and can increase cache misses and database load |
| Increasing `size` always boosts performance | It can grow heap and GC while reuse remains low |
| Second-level policies also bound the local cache | The two mechanisms have different scopes and lifecycles |

A useful configuration must be chosen from actual query patterns, result sizes, and real freshness requirements. Control what data enters the cache first, then pick the eviction policy, flush interval, and entry count; finally, use metrics and transaction tests to confirm the setup meets your goals.