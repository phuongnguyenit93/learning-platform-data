# Comparing One Large Read vs. Many Small Reads

> **Chapter:** Performance and Cost  
> **Module:** DATA_CACHING  
> **Focus:** Choosing cache data granularity and access patterns to reduce latency, source load, CPU, bandwidth, and memory without trading off correctness, freshness, or scalability.

## Learning Objectives

After this lesson, you can:

1. Distinguish **one large payload read**, **many small entry reads**, **batched reads**, and **pipelining**; identify the boundaries between API calls, Redis commands, and network round trips.
2. Model costs including network latency, transferred byte size, serialization/deserialization, command processing count, memory footprint, cache misses, and origin load.
3. Identify conditions where one large blob wins and conditions where splitting into smaller entries is better.
4. Choose among `GET`, `MGET`, `HGET`, `HMGET`, `HGETALL`, or pipelining in Redis while respecting Redis Cluster constraints.
5. Design Caffeine L1, Redis L2, and Spring Cache around real access patterns, avoiding loading excess unused data.
6. Control TTL, invalidation, data versioning, snapshot consistency, stampedes, and partial-update costs.
7. Design benchmarks and end-to-end measurements to decide from data rather than the intuition "fewer requests is always faster."

## 1. A Typical Problem

An API builds a store overview page. Redis currently holds a large value containing:

```text
dashboard:{tenantId}:{storeId}:v4
  - store info
  - 200 featured products
  - inventory metrics
  - reviews
  - display configuration
  - promotion indicators
  - 30-day statistics
```

The serialized payload is 1.5 MiB. However, a mobile request needs only store info and 12 products, totaling roughly 96 KiB.

Two extreme designs:

**Approach A — One Large Read**

```text
GET dashboard:t42:s17:v4  -> 1.5 MiB
Application parses the entire payload -> extracts needed subset
```

**Approach B — Many Small Reads**

```text
GET store:t42:s17
GET product:t42:p1
GET product:t42:p2
...
GET product:t42:p12
```

Approach A uses fewer commands and round trips but transfers and decodes excess data. Approach B transfers fewer bytes, yet if executed sequentially, network latency accumulates.

**Approach C — Selective Batched Reads**

```text
MGET appropriate keys within supported scope
or pipeline multiple GETs to send together
```

Approach C can retain the advantage of **fetching only what is needed** while cutting round trips relative to B. Still, batching/pipelining must obey Redis Cluster rules, version boundaries, and size/concurrency limits.

**The right question is not "one GET or many GETs?" but rather:**
*How much of the data does the caller actually need, how frequently does each piece change, and does the real cost lie in the network, Redis, the JVM, or the database?*

## 2. Four Dimensions of the Decision

Any comparison must separate at least four axes:

| Axis | One Large Blob | Many Small Entries | Significance |
| --- | --- | --- | --- |
| **Storage granularity** | Multiple fields/entities in one value | One entity/field/field-group per key | Affects TTL, invalidation, memory, updates |
| **Retrieval granularity** | Read entire value | Select needed keys/fields | Affects wire bytes and command count |
| **Round trips** | Usually one | Can be many or few via batching | Affects network latency |
| **Consistency unit** | Can hold a single shared snapshot | Entries may come from different revisions | Affects correctness |

The options differ by **more than read count**. You can store one large Redis hash yet read only a few fields; store many Redis keys yet fetch via one `MGET`; or expose one batch API whose server calls Redis with many commands.

Therefore, measure at the exact **command execution layer**: HTTP requests, app-to-Redis RPCs, Redis commands, DB queries, and deserialized objects are all distinct counts.

## 3. Distinguishing Requests, Commands, and Round Trips

"Twelve small reads" represents 12 logical operations, yet can execute in at least three ways:

1. **Sequential:** send GET K1, wait for reply, then GET K2.
2. **Parallel:** dispatch multiple requests across connections or async APIs with bounded concurrency.
3. **Batched/pipelined:** group keys/commands into one transfer batch to cut network waits.

```text
Sequential:
Client -> GET K1 -> reply -> GET K2 -> reply -> ...

Pipeline:
Client -> GET K1, GET K2, ... GET K12
       <- reply1, reply2, ... reply12

MGET:
Client -> MGET K1 K2 ... K12
       <- array(value1, value2, ... value12)
```

**MGET is not synonymous with pipelining:**

- `MGET` is **one command** reading multiple string keys under Redis semantics.
- Pipelining sends **multiple commands** without waiting for each individual reply in between.
- Both can cut network wait cycles, yet Redis still processes the corresponding data.
- Pipelining **does not create an atomic transaction** over the batch.
- Under Redis Cluster, key scope, hash slots, and driver splitting affect how MGET/pipelining behave.

**Never infer "one command = one serialize/parse".** An MGET reply still contains multiple elements, and the application must still decode the payloads.

## 4. Latency Formulas: Start Where the Cost Lives

A simple model for a cache read:

\[
T_{\text{read}} \approx
T_{\text{queue}}+
T_{\text{network round trips}}+
T_{\text{server}}+
T_{\text{transfer}}+
T_{\text{decode}}+
T_{\text{application}}
\]

Where:

- `T_queue`: waiting on connections, executors, rate limits, or the Redis server.
- `T_network round trips`: waiting for each request/response exchange.
- `T_server`: key lookup, reading data structure, building reply; never assume zero.
- `T_transfer`: actual transferred bytes divided by effective throughput under those conditions.
- `T_decode`: parsing JSON/binary, allocating objects, decompressing if used.
- `T_application`: extracting fields, DTO mapping, schema validation, revision checks.

### Many Sequential GETs

For `N` keys, each GET having mean round trip `R` and total payload `B_s`:

\[
T_{\text{small,seq}}\approx
N\times R+\frac{B_s}{W}
+\sum_i T_{\text{server},i}
+\sum_i T_{\text{decode},i}
\]

This is an illustrative model; Redis commands and processing can overlap depending on client/protocol. Yet when code **waits for each reply before issuing the next**, round trips are a real cost.

### Many Keys Batched Together

When all keys fit a single valid batch and one network exchange:

\[
T_{\text{small,batch}}\approx
R+\frac{B_s}{W}
+T_{\text{server,batch}}
+T_{\text{decode,batch}}
\]

Do not claim a batch takes "just one round trip" if the client fans out across multiple Redis Cluster nodes or splits batches due to payload limits. Measure physical driver requests as proof.

### One Large Blob

\[
T_{\text{large}}\approx
R+\frac{B_L}{W}
+T_{\text{server,large}}
+T_{\text{decode,large}}
\]

Here `B_L` is the entire large payload. One blob wins when round-trip overhead of many small GETs dominates; conversely, it loses when transferring and parsing unused bytes is large.

**Never use these mean formulas to conclude p99.** Queueing, connection contention, GC, hot keys, network jitter, and skewed value sizes can make tail latency diverge sharply from the mean.

## 5. Numerical Example: One 1.5 MiB Blob vs. 12 Small Keys

The following figures **are assumptions purely to illustrate the break-even point**, not a Redis benchmark:

- Effective round trip between service and Redis: `R = 2 ms`.
- Effective data throughput: `W = 50 MiB/s`.
- One full blob: `B_L = 1.5 MiB`.
- 12 small keys at 8 KiB each: `B_s = 96 KiB`.
- Temporarily omit Redis CPU, serialization, queues, headers, and GC to isolate network effects.

### A. One Large GET

\[
T_A\approx 2+
\frac{1.5\ \text{MiB}}{50\ \text{MiB/s}}\times1000
= 2+30=32\text{ ms}
\]

### B. Twelve Sequential Small GETs

\[
T_B\approx 12\times2+
\frac{96\ \text{KiB}}{50\ \text{MiB/s}}\times1000
=24+1.875=25.875\text{ ms}
\]

### C. Reading 12 Keys in One Ideal Batch

\[
T_C\approx 2+
\frac{96\ \text{KiB}}{50\ \text{MiB/s}}\times1000
=3.875\text{ ms}
\]

| Option | RTT Component | Transfer Component | Illustrative Total (excl. CPU/queue) |
| --- | ---: | ---: | ---: |
| 1 large GET, 1.5 MiB | 2 ms | 30 ms | **32 ms** |
| 12 small GETs, sequential | 24 ms | 1.875 ms | **25.875 ms** |
| 12 keys batched | 2 ms | 1.875 ms | **3.875 ms** |

**Reading the results properly:**

- In this example, unused data is so large that even sequential small GETs beat the large blob on network time.
- Batching has the lowest network latency **under the stated assumptions**; actual server/serialization costs must still be measured.
- If each value were only 64 B, per-key/command overhead could dominate.
- If every request genuinely needed the entire 1.5 MiB, one large blob can win by avoiding managing/looking up hundreds of keys.
- If the 12 keys sit on different Redis Cluster slots, never assume a single server-side Redis MGET reads all 12 in one command.

## 6. When Does One Large Read Win?

A large payload can fit well when:

1. **Read patterns nearly always need all data:** e.g., a screen config used as a whole.
2. **Data changes together:** the group shares one revision/TTL/generation and invalidates simultaneously.
3. **The snapshot must be consistent as a unit:** returning a version-published rule table intact.
4. **Round-trip cost is high:** high-RTT links with moderate payload sizes.
5. **The serializer reads blobs efficiently:** compact binary or structures decodable on demand.
6. **Key count is small:** cutting per-key metadata, indexing, lookups, and management logic.
7. **Group read frequency is high:** one cache hit serves the entire operation.

For instance, an immutable reference table `ruleset:v18` of 40 KiB used intact on every calculation. One GET on a versioned key can beat 100 per-field GETs.

**Yet a large blob does not inherently provide strong consistency.** It only lets a single read observe one stored unit; if that value is stale relative to a DB commit, the entire blob is wrong. In Redis Cluster, multi-key snapshot operations require extra design.

## 7. When Do Many Small Reads Win?

Fine granularity usually works better if:

- Requests need only a small fraction of the total data.
- Entities/fields change at different rates.
- Groups need distinct TTLs or access permissions.
- You want to invalidate one product precisely without rebuilding the whole catalog.
- Popularity is skewed: one subset is very hot while the rest is rarely read.
- L1 cache only fits a subset and should not retain giant blobs on the heap.
- Reads can be batched or pipelined to avoid multiplying round trips.
- Data sizes are heavily skewed, and oversized entries cause GC or network spikes on single GETs.

**Trade-off:** many entries increase key/metadata count, serialization overhead, and management cost; multiple keys also introduce cross-revision consistency issues.

For example, product prices change every minute while descriptions rarely change. Putting them in one blob forces every price update to invalidate or rewrite the whole description. Splitting into `price:{id}` and `description:{id}` cuts write amplification, provided the read path checks current prices at decision points.

## 8. "Over-Reading" Cost and Read Amplification

**Read amplification** here is the ratio of data/cost the system reads to what the request actually requires.

A straightforward metric:

\[
A_{\text{bytes}}=
\frac{\text{bytes transferred from cache}}
{\text{bytes of fields actually required}}
\]

If a blob is 1.5 MiB while the UI needs 96 KiB:

\[
A_{\text{bytes}}=
\frac{1536}{96}=16
\]

The application transfers **16 times** the payload bytes actually needed in this example—before Redis protocol overhead, compression, and mandatory parsing work.

### When Read Amplification Is Less Severe Than It Looks

If the blob resides in **Caffeine L1** as a deserialized object, extracting a few fields avoids transferring 1.5 MiB over the network per request. However, the heap still retains the whole object graph, and hits can affect GC/locality. Distinguish:

- Redis L2 hit: network bytes, deserialization, and buffers.
- Caffeine L1 hit: in-JVM lookup/reference, zero Redis network traffic.
- HTTP response: data sent to the client may be 96 KiB even though Redis transferred 1.5 MiB.

Never measure **HTTP response size** and mistake it for Redis traffic volume; they occur at different hops.

## 9. The Cost of "Many Keys" and Write Amplification

Many small entries increase:

- Managed key count and key-name bytes.
- Expiry/indexing metadata in Redis and object graphs in Caffeine.
- Write/invalidation operations when one event touches many entries.
- Dependency tracking, retries, auditing, versioning, and cleanup logic.
- Exposure to synchronized expirations or evictions across keys.
- Read commands needed when a request genuinely wants many fields.

With large blobs, the costs flip:

- A tiny update may re-serialize and rewrite the whole blob.
- Invalidating one field turns the entire dashboard into a miss.
- Refreshing a blob may query multiple tables/sources and synchronize a snapshot.
- Large hot blobs cause network/CPU pressure and head-of-line delays.

### Storage Size Model

Suppose `N` small items average `v` payload bytes, `k` key bytes, and `o` measured/estimated overhead bytes:

\[
M_{\text{small}}\approx N(v+k+o)
\]

If combined into one blob of serialized size `B_L` and one entry's overhead:

\[
M_{\text{large}}\approx B_L+k_L+o_L
\]

Both equations are directional only: compression, serializers, Redis object encodings, allocators, expiry, and JVM object sharing alter totals. **Never lock in capacity using unmeasured overhead constants.**

### Example of Small Keys with High Overhead

With one million entries at 40 B value, 60 B key, and an assumed 150 B overhead, the average is 250 B/entry ≈ 238.4 MiB. Logical values represent only 40/250 = **16%** of estimated footprint.

The 150 B figure is illustrative, not a universal Redis constant. Measure `MEMORY USAGE`, `INFO memory`, and heap deltas on your real provider.

## 10. Redis GET and MGET: Conditional Batching

For Redis String keys within supported command scope:

```redis
GET product:t42:p17
MGET product:t42:p17 product:t42:p18 product:t42:p19
```

`MGET` returns an array of values in input key order; nonexistent keys or non-String values return nil positions per Redis semantics. Callers must preserve **key–value alignment** rather than filtering out nils and assuming remaining items keep their indices.

### Potential Benefits

- Fewer client commands than N GETs.
- Fewer round trips when all keys fit one request.
- Clean handling for an API-selected list of IDs.

### Limitations

1. Responses can grow huge when `MGET`ting thousands of keys; enforce bounded batch sizes.
2. One giant value bloats the whole response's network/buffer footprint, hurting tail latency.
3. MGET **is not** a DB-linked snapshot transaction; keys may have been populated from different revisions earlier.
4. Redis Cluster enforces hash-slot constraints on server-side multi-key commands. Keys across slots trigger `CROSSSLOT` errors; some cluster-aware clients auto-split/fan out, which must be verified for your driver/version.
5. MGET does not replace tenant/schema/permission/revision validation.
6. Clients also face memory limits holding the entire result list.

**Never infer from an HTTP endpoint calling `multiGet` that "only one network hop hits Redis"** when keys span multiple shards.

## 11. Redis Hash: One Structure with Selective Field Reads

A middle ground stores related fields under one **Redis hash** and reads only needed fields.

```redis
HSET store:t42:s17 name "Demo Store" city "HCMC" currency "VND"
HGET store:t42:s17 name
HMGET store:t42:s17 name city
HGETALL store:t42:s17
```

Comparison:

- `HGET` fetches one field.
- `HMGET` fetches multiple specified fields.
- `HGETALL` fetches all fields/values in the hash.

Hashes can cut per-key metadata when many small fields belong together, yet they are **not automatically cheaper** than separate String keys. Redis uses internal encodings and thresholds varying by version/config. An enormous hash can also become a hot key, overloading one slot/node.

### Watch Out for TTL

Standard key-level TTL applies to the **entire hash**, not automatically an independent TTL per field. Newer Redis versions offer field-level expiry, yet never assume your provider, client, or project environment supports it without verification. If fields have different lifecycles, splitting keys or tracking separate deadlines may be simpler.

**Do not default to HGETALL** when the UI needs two fields from a thousand-field hash. It creates read amplification just like a large blob.

## 12. Redis Pipelining: Cuts Wait Latency, Not Total Work

Pipelining dispatches multiple commands to Redis without awaiting each reply. It helps when issuing many independent GETs or small operations that can be batched.

```text
Without pipelining:
GET K1 -> wait -> GET K2 -> wait -> GET K3 -> wait

With pipelining:
GET K1
GET K2
GET K3
-> receive corresponding replies
```

Key facts:

- Pipelining is **not atomic**. Other writers can interleave, and a command failure does not roll back earlier commands.
- The Redis server still executes every command; batching mainly trims round-trip/socket/driver overhead.
- Overly large batches inflate response buffers, connection contention, and head-of-line blocking.
- On Redis Cluster, drivers must route commands to the right shards and handle `MOVED/ASK`; a single-connection pipeline cannot blindly span keys in different slots.
- If a whole pipeline times out, it is hard to tell which commands ran; retries must be idempotent or verified.
- Never send unbounded pipelines that force Redis/clients to buffer hundreds of MiB of replies.

### Choosing MGET vs. Pipelining

| Criterion | MGET | GET Pipeline |
| --- | --- | --- |
| Logical Redis commands | One | Many |
| Data scope | Multiple String keys | Any multiple GETs and supported commands |
| Cross-slot in Redis Cluster | Multi-key constraints apply; driver may fan out | Driver must split commands per shard |
| DB snapshot atomicity | No | No |
| Response size | Entire group | Sum of command replies |
| Bounded batching | Still needed | Still needed |
| Mapping simplicity | Array in input key order | Replies in command/driver order |

Choose based on topology, serializer, driver, and real benchmarks—never assume MGET or pipelining **always** wins.

## 13. Redis Cluster: Locality Shapes Read Strategy

Redis Cluster partitions keys across 16,384 hash slots. For multi-key commands requiring the same slot, design keys intentionally:

```text
cart:{t42:cart17}:summary
cart:{t42:cart17}:items
cart:{t42:cart17}:totals
```

Keys sharing a valid hash tag `{t42:cart17}` map to the same slot.

### Benefits

- Multi-key operations are accepted by Redis on that slot.
- Easy to co-locate an aggregate whose parts truly belong together.
- Simplifies batches or Lua scripts over co-located keys.

### Risks

- Tagging all keys of a large tenant with `{tenantId}` can overload one **hot slot**.
- Scaling the cluster cannot split a single **hot key** across multiple primaries.
- Grouping data with disparate lifecycles under an overly broad hash tag causes CPU/memory skew.
- Changing key designs when versions or tenant scopes evolve complicates migrations/invalidations.

**Recommendation:** co-locate only keys that genuinely need same-slot operations; if results span shards, let the client perform bounded fan-out per driver capabilities and measure actual latency.

## 14. Caffeine L1: How One Large Object Differs from Many Small Objects

Inside the JVM, a large blob can be stored as:

- One large serialized `byte[]`.
- A deserialized object graph of DTOs/lists/maps.
- An immutable structure sharing references.
- A small projection/view extracted from the blob.

Each has different footprint and CPU trade-offs.

### One Large Object Graph

Caching a `DashboardDto` with 200 products when requests only use 12 keeps the entire graph in L1. Heap residency rises, and constructing new graphs on refreshes drives allocations and GC.

### Many Small Objects

Caching individual `ProductDto`s:

- Requests touch only needed keys and avoid holding unused dashboard data.
- However, each entry carries Caffeine key/reference/node/metadata overhead.
- Reading 12 objects requires 12 local lookups; in-JVM overhead is usually lower than a network RTT, yet still non-zero.
- When many small entries expire/evict together, miss cascades can hit Redis or the DB.

### Admission, `maximumSize`, and `maximumWeight`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;

Cache<String, byte[]> smallCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Illustrative estimate: does not reflect exact JVM heap.
        long estimated = 128L + key.length() * 2L + value.length;
        return Math.toIntExact(estimated);
    })
    .recordStats()
    .build();
```

**Important:**

- `maximumWeight` bounds application-assigned weights, **not exact actual heap**.
- `key.length()*2` is only a rough representation/cost guess, not actual String size across all JDKs.
- `Math.toIntExact` throws if weight overflows `int`. Production code should reject oversized entries before caching.
- Weight does not auto-update if a mutable array is mutated after `put`; use immutable objects or copies.
- Caffeine adds internal overhead; measure JOL/heap deltas, GC pauses, and allocations under representative workloads.

Never choose "one large blob" just for fewer entries, nor "millions of small entries" if metadata blows the budget.

## 15. Spring Cache: Annotations Do Not Auto-Batch Multiple Keys

In Spring Cache:

```java
@Cacheable(cacheNames = "product-details",
           key = "#tenantId + ':' + #productId")
public ProductDto getProduct(String tenantId, String productId) {
    return repository.find(tenantId, productId);
}
```

If a service calls `getProduct` 12 times in a loop through the cache proxy, it performs 12 independent cache lookups. The Spring Cache abstraction **does not automatically combine** them into a Redis MGET. Real behavior depends on the `CacheManager`/provider and code structure.

For batch needs, expose an explicit batch method:

```java
public Map<ProductKey, ProductDto> getProducts(
        String tenantId, List<String> productIds) {
    // 1. Query valid keys from local cache.
    // 2. Collect local misses.
    // 3. Run bounded Redis MGET/pipeline per driver/topology.
    // 4. Collect remaining misses for a batched DB API call.
    // 5. Populate cache with key/revision/TTL; return in expected order.
    throw new UnsupportedOperationException("Pseudocode");
}
```

This states a **batch contract**, not a production implementation. Handle duplicate IDs, input ordering, not-found items, per-item errors, tenant scope, and security.

### A `@Cacheable` Trap

Self-invocation like `this.getProduct(...)` within the same bean can bypass the Spring proxy, altering source call counts. When benchmarking batch logic, verify actual call paths and instrumentation rather than just reading annotations.

### `CompositeCacheManager`

Putting Caffeine and Redis managers inside `CompositeCacheManager` does not automatically create an L1 miss → Redis L2 hit → populate L1 flow. Multi-level caching requires a tested read coordinator or custom cache adapter covering every branch.

## 16. Network Latency Is Not the Whole Story

A benchmark measuring only Redis `PING` or 16 B `GET`s cannot guide decisions on reading 2 MiB blobs.

Other costs include:

- TLS, connection setup, and connection pool contention.
- Redis server CPU building replies; large values tax network and buffers.
- Serialization and deserialization (JSON/Binary).
- Compression/decompression and temporary buffer allocations.
- GC pauses when decoding large or numerous objects.
- Cross-zone traffic between API and Redis.
- Fan-out across multiple Redis Cluster shards.
- Request queueing when hot keys/slots contend.
- Downstream transformation/validation of used fields.
- DB batch queries or N+1 queries when all caches miss.

**p99 model:** a request awaiting all 12 results experiences total latency governed by the **max latency** of parallel tasks. If one task is slow with probability `p`, the probability of at least one slow task among 12 independent tasks is:

\[
1-(1-p)^{12}
\]

At `p=1%`, this is nearly **11.36%**. This illustrates independent statistics only; real queries exhibit **correlated latency**, and network/pool contention shifts the tail. Fan-out amplifies the chance of hitting a slow shard even when single-GET mean latency is tiny.

## 17. Parallel Reads: More Concurrency Is Not Always Faster

Firing 100 GETs concurrently instead of sequentially cuts wall-clock latency when capacity exists, yet excessive concurrency triggers:

- Queues in Redis clients and network sockets.
- Many live objects/results piling up on the heap.
- Hot shards or single Redis event loops saturating.
- Read amplification at the DB on cache misses.
- Difficulty canceling in-flight tasks when requests time out.

**A throttled model:**

```text
API request needs 120 products
       |
       +-- validate, normalize, deduplicate IDs
       +-- bulk local Caffeine lookup
       +-- split misses into bounded-size batches
       +-- Redis multi-get / pipeline per topology
       +-- DB batch query only for remaining misses
       +-- publish results with version guards
       +-- assemble response in original order
```

Cap both **batch size** and **concurrent in-flight batches**. Splitting 120 keys into batches of 20 does not automatically mean 6 round trips, given driver, Redis Cluster, and tier overhead. Measure physical Redis commands and contacted shards.

## 18. One Large Blob Can Beat Batching: Snapshot Consistency

Suppose an API fetches pricing rules composed of:

```text
rule:shipping:base
rule:shipping:zone
rule:shipping:discount
rule:shipping:tax
```

If each key refreshes independently, a request could receive:

- Base fee revision 12.
- Zone fee revision 13.
- Discount revision 12.
- Tax revision 13.

The resulting calculation might **correspond to no ruleset version ever published**.

An immutable blob:

```text
shipping-rules:tenant42:rulesVersion-13
```

holding the entire versioned ruleset allows one read to fetch a consistent snapshot. Still, readers must resolve a trustworthy `currentRulesVersion`; version-12 blobs may still exist and get hit.

### Keeping Keys Small Yet Same-Generation

If selective reads require separate keys, you can:

1. Embed `rulesVersion` or `generation` inside each cache key.
2. Populate all entries of the new version first.
3. Publish the `current generation` pointer via a properly managed atomic update.
4. Have readers pin one generation per request and read only entries of that generation.
5. If an entry is missing or revisions mismatch, fall back to the authoritative source/snapshot or return an error.

**Do not assume MGET is an atomic snapshot of the entire DB.** MGET reads current Redis values at command execution time, which could have been populated from disparate source revisions earlier. It does not bind fields into one source snapshot.

## 19. TTL, Invalidation, and Update Granularity

Storage granularity dictates invalidation blast radius:

| Architecture | One Product Renames | Consequence |
| --- | --- | --- |
| One catalog blob | Invalidate or rebuild whole blob | Huge miss, heavy serialization, possible stampede |
| One key per product | Invalidate that product key | Fewer bytes/work, though list/search caches still need handling |
| One Redis hash per catalog | HSET one field or rebuild structure | Requires key-level expiry/consistency design |
| Versioned snapshot | Publish new generation then flip pointer | Avoids mixed reads if generation chosen right; memory for two versions |
| Hybrid summary + detail | Invalidate affected summaries/details | Requires clear dependency mapping |

**One source update can affect multiple derived keys.** Splitting product keys does not automatically keep search lists, aggregations, or recommendations accurate when those keys depend on the product.

### TTL Alone Does Not Guarantee Freshness

With a 60-second TTL, if the DB commits a new revision right after cache load, requests can read stale data for nearly 60 seconds—or longer if multi-tier caches re-issue TTLs. Data needing bounded staleness or read-your-writes requires event invalidation, revision/generation checks, or bypass/read validation.

### Many Keys Can Expire Together

Populating 10,000 small entries with identical TTL in a batch can trigger a **cache avalanche** when they expire together. TTL jitter, refresh-ahead, per-key single-flight, and global source load budgets flatten peaks; for updates requiring strict correctness, never stretch TTLs against policy solely to preserve hit rate.

## 20. One Large Read Can Mean One Very Expensive Miss

When a large blob is evicted or invalidated, a request may have to:

1. Run multiple DB queries.
2. Assemble hundreds of entities/aggregates.
3. Serialize megabytes of data.
4. Write the whole blob to Redis.
5. Transfer the entire value back to the caller.
6. Populate Caffeine L1 across other instances.

If multiple requests miss the blob concurrently, rebuild cost triggers a **hot-key stampede**. If many large blobs expire together, it becomes an avalanche.

With split keys, only missing entries reload; yet thousands of distinct missing keys still require a **global DB QPS budget**. Splitting alone does not eliminate stampedes.

### Safeguard Rules

- Per-key single-flight inside the JVM, plus distributed coordination where genuinely needed.
- Cap concurrent source loads, batch counts, and overall QPS.
- Timeouts/retries with backoff and jitter; avoid synchronized retries.
- Bounded queues and load shedding when the source saturates.
- Serve stale data only within business-approved bounds.
- Version-aware population so slow loaders never overwrite newer data.

For transaction-deciding caches, never serve stale prices/inventory/quotas just to shield the source; read authoritatively or fail clearly.

## 21. Many Small Keys Can Cause N+1 at the Origin

Do not optimize Redis access alone. When L1 and L2 miss, an API fetching 50 products might accidentally run:

```text
SELECT * FROM product WHERE id = p1
SELECT * FROM product WHERE id = p2
...
SELECT * FROM product WHERE id = p50
```

Fifty sequential queries can be far costlier than one batched query:

```sql
SELECT product_id, name, price, revision
FROM products
WHERE tenant_id = :tenant_id
  AND product_id = ANY(:product_ids);
```

This SQL illustrates PostgreSQL array binding; types and drivers require matching configuration. Batched queries reduce DB round trips, yet require:

- Watching overly large batches, cardinality, and execution plans.
- Restoring output order to match input IDs rather than assuming DB ordering.
- Handling missing IDs and duplicate inputs.
- Preventing cross-tenant leaks.
- Reading from a source meeting minimum revision if read-your-writes applies.
- Bounding load when many requests miss simultaneously.

**Optimize end-to-end:** if Redis MGET saves 10 ms while DB fallback runs 50 queries and spikes p99 to 800 ms, fix the miss path before declaring the strategy sound.

## 22. Compression and Partial Decoding

Compressing a blob reduces wire bytes, yet adds:

- Compression CPU on cache updates.
- Decompression CPU on every read.
- Temporary buffer memory.
- Latency overhead just to access one field inside the blob.

If a 1.5 MiB blob compresses to 200 KiB, it may compete well with a 96 KiB batch. Outcomes depend on **real data**, codec speed, hit rate, and how many fields are used.

### Binary Serialization

Protobuf/MessagePack or custom formats reduce JSON field-name overhead, yet:

- Schema evolution must be controlled.
- Many decoders still deserialize the entire object.
- Partial access/zero-copy is unavailable unless the library supports it.
- Sensitive payloads still require protection; binary format is not encryption.

**Optimize properly:** benchmark total `network transfer + decode + GC + object mapping`, not just compressed byte size on disk.

## 23. Resource Costs: Money Is Not Only in Redis RAM

Choosing large vs. small reads affects multiple cost buckets:

| Category | One Large Blob | Many Small Entries |
| --- | --- | --- |
| **Redis memory** | Less per-key metadata; payload may carry unused data | More keys/metadata, yet retains only needed subsets |
| **Network traffic** | Transfers full blob on every L2 hit | Transfers subsets, plus extra headers/commands |
| **Redis CPU/ops** | Fewer lookups, huge replies | More lookups, reducible via batch/pipeline |
| **App CPU/GC** | Decodes/copies large objects | Decodes many small objects, per-entry allocations |
| **DB read QPS** | Blob misses can trigger heavy builds | Selective misses; risk of N+1 |
| **DB write/cache refresh** | Small updates can force full blob rebuilds | Per-key update/invalidation, or dependency fan-out |
| **Replication/backup** | Rewriting big blobs drives heavy traffic | Many small ops, potentially fewer changed bytes |
| **Observability** | Few keys, hard to tell which fields are hot | Many keys/tags, metric cardinality risk |
| **Complexity** | Simple lookups, complex partial updates | Complex batching/consistency, simple unit invalidation |
| **Availability** | One hot blob miss creates a bottleneck | Many keys missing together create an avalanche |

Depending on cloud/infrastructure, egress, Redis nodes, storage, CPU, or command counts affect bills differently. **Never apply assumed fixed pricing** across providers; use unit rates and terms from your deployment environment.

### Monthly Cost Model

\[
C_{\text{total}} \approx
C_{\text{cache RAM}}+
C_{\text{cache CPU}}+
C_{\text{network}}+
C_{\text{DB}}+
C_{\text{app CPU/GC}}+
C_{\text{operations}}
\]

Do not assign dollar figures before having real pricing data. Meanwhile, track **technical units**: GiB-hours, CPU-seconds, MiB transferred, Redis commands/s, DB queries/s, and instance counts.

## 24. Traffic-Based Bandwidth Calculation Example

Suppose **1,000 Redis L2 hits/s**, comparing:

- One large blob read: **1 MiB/hit**.
- Split reads fetching only needed data: **80 KiB/hit**.
- Assume all requests return full payloads, uncompressed, zero L1 hits, excluding protocol overhead.

Data rate from Redis:

\[
B_{\text{large}}=1000\times1\ \text{MiB/s}
=1000\ \text{MiB/s}
\]

\[
B_{\text{small}}=1000\times80\ \text{KiB/s}
=78.125\ \text{MiB/s}
\]

Byte ratio:

\[
\frac{1024\text{ KiB}}{80\text{ KiB}}=12.8
\]

Over one continuous hour:

- Blob: 1000 MiB/s × 3600 ≈ **3.43 TiB**.
- Split: 78.125 MiB/s × 3600 ≈ **0.268 TiB**.

This represents **Redis → service payload**, not user-facing HTTP traffic or total network billing. Adding headers, replicas, TLS, retries, and cross-zone transfer changes totals.

### What If 90% of Requests Hit Caffeine L1?

Actual Redis reads drop substantially. At 1,000 API requests/s with 90% served by L1, only ~100 requests/s reach L2 (excluding extra Redis calls). Traffic savings look very different.

**Therefore, measure per-layer hit rates when costing.** Never multiply total API request counts by Redis payload sizes when most requests never touch Redis.

## 25. Hybrid Pattern: Summary + Detail + Optional Fields

Often a pragmatic middle ground beats either extreme:

```text
product-summary:{tenantId}:{productId}:v3
product-detail:{tenantId}:{productId}:v3
product-inventory:{tenantId}:{productId}:v5
product-price:{tenantId}:{productId}:rules-v8
```

List APIs read only summaries. Detail APIs read summary + detail; checkout verifies prices/inventory against the authoritative source or matching snapshot.

### Advantages

- Avoids sending long descriptions/images when only ID, name, and thumbnail are needed.
- Allows distinct TTLs/invalidations for summary, detail, and inventory.
- Batches summary keys to cut round trips.
- Differentiates hotness so L1 retains the right subset.

### Risks

- Updating a product name may touch both summary and detail, requiring invalidation of both.
- Summary revision 10 paired with detail revision 11 can produce inconsistent views without a version contract.
- Higher key cardinality requires proper memory budgeting and eviction.
- Combining 50 summaries in one API still needs bounded batches and DB fallbacks.

A clearly versioned **materialized view/projection** can sometimes outperform arbitrary small keys.

## 26. Granularity Choice Does Not Replace Cache Key Design

Whether using a blob or individual items, keys must include all factors affecting output:

```text
catalog:v4:{tenantId}:{locale}:{sort}:{filterDigest}
product:v3:{tenantId}:{productId}:{locale}
```

Flawed keys cause cross-tenant data leaks, wrong locales, or permission breaches. These are correctness/security failures that short TTLs or batching cannot fix.

When hashing digests to shorten keys, canonicalize inputs, preserve sufficient entropy, and verify tenant/version scope. Keep sensitive details out of keys/logs unless necessary.

**A large read matching the right key name can still contain stale components inside.** If fields change independently, `revision` metadata must reflect the contract of the entire payload. Never attach an arbitrary revision and assume all fields share one snapshot.

## 27. TTL, Invalidation, Outbox, and Versioning in Read Strategies

Match granularity to how data mutates:

1. **One large blob:** one invalidation event drops the whole blob, triggering a large rebuild. Makes sense if published as a single snapshot.
2. **Many small keys:** events must compute the exact affected keys. Enables targeted eviction, though event fan-out and out-of-order handling grow.
3. **Versioned snapshots:** readers follow a reliable version pointer; immutable versioned entries can be heavily read without refreshing within that generation.
4. **Negative caching:** distinguish NOT_FOUND from cache misses and origin errors; on CREATE, invalidate negative entries across all tiers.
5. **Read-after-write:** writers must carry a minimum revision or read the source appropriately rather than waiting out a TTL.

A transactional outbox persists **event-publishing intent atomically with the DB commit** to prevent lost invalidations, yet delivery/consumers can still lag, duplicate, or reorder. Use idempotent retries and version-aware population.

**Critical race:** loader A reads revision 10, writer B commits revision 11 and invalidates, then A finishes late and puts revision 10 with a fresh TTL. This happens to both blobs and small keys. Neither batching nor compression fixes it; use reliable fencing/generation/source revisions on the populate path.

## 28. Proper Benchmarking: Comparing Four Options on Identical Data

Compare at least:

1. **GET one large blob**.
2. **N sequential small GETs**.
3. **Batched/pipelined small GETs** with bounded batch sizes.
4. **Hybrid/projection** storing only commonly read field groups.

If field groups change independently, add update/invalidation/refresh scenarios instead of benchmarking warm reads alone.

### Test Data

Your corpus should mirror:

- p50/p95/p99 payload size distributions, not just one small object.
- Hot/cold keys, tenant skew, and duplicate IDs.
- Share of requests reading 1, 5, 12, 100, or all fields.
- Realistic L1/L2/source hit/miss ratios.
- Write/update/delete rates and invalidation events.
- TTLs, evictions, version rollouts, and source load costs.
- Instance counts, Redis Cluster nodes, network RTT, and zone topology.

### Suggested Measurement Tools

- Redis: `INFO stats`, `INFO memory`, `MEMORY USAGE key`, command latency, network bytes, ops/s.
- Java: JMH for controlled serialize/decode microbenchmarks; JFR/JVM metrics for allocations/GC; Micrometer/tracing for end-to-end.
- Database: query counts, execution time, connection pool, and p95/p99.
- API: latencies, error rates, throughput, and correctness/revision checks.

**JMH never replaces load tests**: encode/decode microbenchmarks miss network contention, Redis Cluster redirects, cache misses, and DB saturation. Combine all three tiers: microbenchmarks, integration benchmarks, and end-to-end workloads.

## 29. Measurement Matrix and Acceptance Criteria

| Metric | Why Needed |
| --- | --- |
| API p50/p95/p99 | End-to-end user-experienced latency |
| Redis GET/MGET/pipeline latency | Batching benefit at the right layer |
| Physical round-trip count | Validates batching network assumptions |
| Bytes/s Redis→app | Over-reading and network cost |
| Redis commands/s, CPU | Cost of many lookups vs. one large lookup |
| JVM allocation rate, GC pause | Cost of decoding and object graphs |
| Conditional L1/L2 hit rates | Shows how many requests actually reach Redis |
| Cache evictions, memory per entry | Footprint and capacity |
| Source DB QPS and query duration | Load on misses or rebuilds |
| Cache fill/refresh bytes per second | Write and reload costs |
| Stale-served and revision mismatches | Freshness and correctness |
| Batch size p95/p99 | Catches requests bundling too many keys |
| Timeouts/retries/loads rejected | Overload protection behavior |
| Network/CPU price units | Cost translation using real provider rates |

### Avoiding Misleading Benchmark Conclusions

- Running a 100%-hit test and generalizing to miss-heavy workloads.
- Using p50 payload size to represent data with giant object tails.
- Comparing N sequential GETs against one blob while ignoring batching/pipelining.
- Benchmarking localhost Redis when production spans zones or multiple shards.
- Collapsing mean latency and p99 into a vague "fast" label.
- Failing to control JIT warm-up, GC, connection reuse, and cache warmness.
- Measuring read latency while ignoring write/invalidation/refresh costs.
- Running short tests without peak load and omitting test environment specs.

## 30. Workload Decision Table

| Data/Workload | First Option to Try | Rationale |
| --- | --- | --- |
| Immutable rules used intact | Blob/versioned snapshot | Fewer requests, shared revision |
| API uses 5–10% of a huge payload | Small keys + batch/projection | Cuts wire bytes and decoding |
| 100 small fields, shared TTL, change together | Redis hash or small blob | Cuts per-key overhead |
| Many fields mutating independently | Small keys or field groups | Precise invalidation/refresh |
| List UI needs summaries, detail is separate | Hybrid summary + detail | Fits distinct access patterns |
| Few-KiB hot keys, very high read volume | Caffeine L1 + Redis L2 | Eliminates repeated Redis network hops |
| Many keys across Redis shards | Bounded fan-out via cluster client | Avoids CROSSSLOT/latency spikes |
| Needs consistent snapshot across fields | Versioned blob or generation keys | Prevents cross-revision mixing |
| Huge dataset, long tail, short TTL | Grouping and admission control | Avoids retaining rarely re-read blobs/entries |
| Transaction-deciding data | Authoritative read/validation | Cache must never be final proof |

This table offers **starting points for experiments**, not rigid rules. Payload sizes, network RTT, serializers, topology, and consistency requirements can flip the winner.

## 31. Implementation Scenario: Multi-Tenant Catalog Page

A system has:

- 12 Spring Boot replicas, each with Caffeine L1.
- Shared Redis Cluster L2.
- Database holding products and inventory.
- One page shows 20 products, whereas a catalog blob holds 500 products.
- Each product summary averages 4 KiB serialized.
- The full catalog blob is ~2,000 KiB before compression, excluding metadata.
- Redis hit rate among L1 misses is 90%.
- Catalog membership changes rarely, yet prices and inventory update frequently.
- API requires p95 under 100 ms; checkout must verify version-accurate prices/inventory.

### Design A: One Catalog Blob

```text
GET catalog:v3:t42:category17
-> ~2,000 KiB
-> decode all
-> take 20 products = ~80 KiB
```

Payload read amplification ≈ 2,000/80 = **25x**. Changing one product can invalidate and rebuild the entire blob.

### Design B: 20 Product Summary Keys

```text
20 summary keys x 4 KiB
-> 80 KiB
-> batch/pipeline per Redis Cluster
```

If keys span slots, a read coordinator or cluster-aware driver must group by shard. Redis manages more entries with per-entry metadata. When one product updates its description, its summary key can be invalidated precisely; ID lists/ordering may still require a separate index key to update.

### Design C: Hybrid

```text
category-index:v3:t42:category17
  -> ordered list of product IDs + indexVersion

product-summary:v3:t42:p17
product-summary:v3:t42:p18
...
product-price:{rulesVersion}:t42:p17
```

Read path:

1. L1 serves category index and hot summaries.
2. Missing summaries are batched from Redis.
3. Remaining misses are DB batch-loaded within the source budget.
4. Returned data aligns to index/product generation when business logic requires it.
5. Caffeine retains only hot subsets and bounded payloads.
6. Checkout price/inventory never relies solely on display copies.

**Experiment plan:** compare A/B/C on real traffic measuring p95/p99, Redis bytes, CPU/GC, post-write rebuilds, DB QPS, and source staleness. Do not pick C purely because it sounds flexible: if 99% of requests read the full catalog and decoding is cheap, A can win on simplicity and speed.

## 32. Break-Even Calculation Practice

Suppose you are designing a cache for an API serving a data group:

- 30 fields, averaging 6 KiB serialized each.
- Each request needs only 5 fields.
- Blob caching produces ~180 KiB payload.
- Per-field caching requires 5 GETs × 6 KiB = 30 KiB.
- Assumed Redis RTT is 1.5 ms.
- Assumed effective throughput is 30 MiB/s.
- Omit CPU/queue/protocol in the basic calculation.
- Either a valid MGET or pipelining can achieve roughly one round trip in the test setup.
- Source updates one field hourly; most other fields are near-immutable.

### Questions

1. Compute theoretical network latency for one 180 KiB blob GET.
2. Compute network latency for 5 sequential small GETs.
3. Compute network latency for 5 fields in an ideal single-round-trip batch.
4. What is the blob's byte read amplification relative to required payload?
5. If all fields share TTL and snapshot semantics, what advantage does the blob offer?
6. If one field changes hourly, how does fine granularity cut update/refresh cost?
7. Can MGET fetch five Redis keys in different hash slots on Redis Cluster?
8. Why does matching 30 KiB payload not automatically prove batched latency is lowest?
9. Which metrics must you measure if 90% of API requests hit Caffeine L1?
10. What must be added if requests require all five fields from one source revision?

### Answer Hints

**1. One blob:**

\[
T_L\approx1.5+
\frac{180/1024}{30}\times1000
=1.5+5.859375
\approx7.36\ \text{ms}
\]

**2. Five sequential GETs:**

\[
T_S\approx5\times1.5+
\frac{30/1024}{30}\times1000
=7.5+0.97656
\approx8.48\ \text{ms}
\]

**3. Ideal batch:**

\[
T_B\approx1.5+0.97656
\approx2.48\ \text{ms}
\]

**4. Read amplification:** `180/30 = 6`x in payload bytes.

**5. Blob snapshot:** if built from one consistent snapshot and published atomically, callers easily read same-version fields.

**6. Invalidation:** can update/evict one small key instead of serializing 180 KiB, though extra keys and transaction/dependency logic apply.

**7. Redis Cluster:** never assume one server-side MGET reads cross-slot keys; drivers may group/fan out, or use bounded per-shard pipelining. Verify driver/version behavior.

**8. Other costs:** per-command server CPU, serialization, response buffers, queues/connections, and fan-out tail latency.

**9. L1 hits:** check L1/L2 conditional hit rates, real Redis traffic, heap/GC, evictions, and API p95/p99. If only 10% of requests reach Redis, network effects may matter less than JVM costs or DB misses.

**10. Consistency:** use versioned blobs/generation keys or source snapshots with a same-revision read rule; MGET or pipelining alone does not guarantee fields came from one source version.

## 33. Open-Ended Design Exercise

For a multi-tenant product system, design three options and build a comparison table:

- **One large catalog key** containing 500 products.
- **Many product keys** fetched in batches of 20-product pages.
- **Hybrid** separating category index, product summary, product detail, and price.

For each option, specify at least:

1. Full cache key format including tenant/locale/version.
2. Mean/p95 transferred bytes when the API needs 20/500 products.
3. Redis commands and physical round trips by topology.
4. Estimated Redis memory and Caffeine heap footprint.
5. Behavior when a product is updated, deleted, or created.
6. Protections when 100 requests miss simultaneously and when 10,000 keys expire together.
7. How to prevent a request from mixing mismatched versions.
8. Acceptance metrics: p95, p99, DB QPS, stale-served, memory, and traffic cost.

There is no single "correct answer." The goal is **stating assumptions**, uncovering real constraints, and choosing via repeatable measurements.

## 34. Checklist Before Choosing One Large Read vs. Many Small Reads

- [ ] Identified what fraction of fields/entities each request actually uses.
- [ ] Collected payload byte distributions, not just means: p50/p95/p99.
- [ ] Distinguished logical reads, Redis commands, and network round trips.
- [ ] Benchmarked large GET, sequential small GETs, batch/pipeline, and hybrid.
- [ ] Accounted for CPU/serialization/GC, not just RTT and bytes.
- [ ] Understood Redis `MGET`/`HMGET`/`HGETALL` and hash-slot limits.
- [ ] Bounded batch sizes and fan-out concurrency; avoided unbounded queues.
- [ ] Evaluated Caffeine L1 and Redis L2 using conditional hit rates.
- [ ] Measured actual Redis memory/metadata and JVM object graphs.
- [ ] Planned DB batch-loading on cold misses to avoid N+1 queries.
- [ ] Aligned TTL/invalidation with data granularity and dependencies.
- [ ] Added versions/generations to block mixed snapshots and stale fills.
- [ ] Never cached permission/tenant-scoped results across wrong boundaries.
- [ ] Added per-key single-flight and global source QPS budgets across keys.
- [ ] Defined strict stale/fail-closed policies for sensitive data.
- [ ] Priced traffic/CPU/memory in units convertible to real infrastructure costs.
- [ ] Tracked p95/p99, DB QPS, Redis bytes, cache hits, memory, and stale age.
- [ ] Tested Redis timeouts, lost invalidation events, replica lag, and schema rollouts.
- [ ] Documented the decision alongside assumptions and re-evaluation triggers.

## Conclusion

**One large read cuts commands and round trips, yet risks read amplification, heavy decoding, memory pressure, and broad invalidation. Many small reads enable selective retrieval and unit-level updates, yet increase key metadata, command counts, and version-mixing risks.** Batching, pipelining, Redis hashes, or projections combine strengths of both—provided they respect Redis Cluster scope and data semantics.

In DATA_CACHING, sound choices rest on **real access patterns, byte distributions, RTT, serialization, Caffeine/Redis hit rates, miss-path origin behavior, TTL/invalidation, consistency, and operational cost**. Measure both hot paths and failure paths, test multiple batch sizes and granularities, and pick the option keeping p95/p99 and source load within budget while returning version-accurate, tenant-correct, and sufficiently fresh data.
