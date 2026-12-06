# Evaluating Redis Cluster vs. Local Cache or Memcached

> **Chapter:** Distributed Redis  
> **Module:** DATA_CACHING  
> **Focus:** Making evidence-based decisions among in-JVM Caffeine caches, standalone/HA Redis, Redis Cluster, and Memcached; determining when distributed cache complexity is warranted and evaluating performance, correctness, freshness, capacity, cost, and operational risk.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **local caches**, **shared caches**, **replicated Redis**, **Redis Cluster**, and **client-sharded Memcached**.
2. Identify criteria determining whether an app needs only Caffeine L1, shared Redis/Memcached, or hash-slot-sharded Redis Cluster.
3. Compare network latency, hit rates, memory duplication, throughput, eviction, TTLs, and operational overhead on identical workloads.
4. Design consistency/invalidation guarantees across multiple API replicas without mistaking "shared cache" for instant DB synchronization.
5. Understand trade-offs: Redis offers rich data structures and deployment/replication/cluster modes, while Memcached favors simple, ephemeral key–value caching with client-side distribution.
6. Estimate rough RAM/CPU/network/replication budgets, miss-induced DB loads, failure headroom, and end-to-end costs.
7. Apply Caffeine, Redis, and Spring Cache properly; never mistake a multi-provider `CacheManager` for automatic L1→L2 cascading.
8. Design benchmarks, decision matrices, migration plans, and runbooks to validate choices before production deployment.

## 1. The Question Is Not "Is Redis Stronger Than Caffeine?"

Suppose a Spring Boot service scales from one process to 16 pods, each caching a product catalog locally. As request volume grows, the team proposes "moving every cache to Redis Cluster" for scalability.

That proposal lacks key evidence. At least four independent dimensions exist:

- **Latency:** in-JVM RAM lookups skip network RTT; Redis GETs still traverse sockets, command queues, and deserialization.
- **Capacity:** 16 JVM caches duplicate the working set, inflating total RAM; shared caches reduce logical duplicates while adding server overhead.
- **Freshness:** across 16 separate L1s, a DB update doesn't automatically clear entries in the other 15 JVMs. Yet shared Redis doesn't automatically sync with DB transactions either.
- **Availability and load:** standalone Redis introduces a shared failure point; Redis HA or Cluster adds topology, failover, capacity headroom, and operational duties.

**The right choice depends on workloads and data contracts, not "distributed" or "in-memory" buzzwords.** Small apps thrive on Caffeine; large apps often pair Caffeine L1 with Redis L2; simple ephemeral or session-like caches may fit Memcached.

### Four Foundational Options

```mermaid
flowchart TB
    API["Multiple API instances"] --> L["Each JVM has its own Caffeine L1"]
    API --> RC["Standalone / HA Redis"]
    API --> CL["Redis Cluster: multiple primaries, hash slots"]
    API --> MC["Memcached nodes: client distributes keys"]
    L -. "Optional L2 layer" .-> RC
    L -. "Optional L2 layer" .-> CL
    L -. "Optional L2 layer" .-> MC
    RC --> DB["Origin DB / upstream on miss"]
    CL --> DB
    MC --> DB
```

Arrows to DB represent **application fallback logic**; neither Redis nor Memcached automatically fetches data from databases.

## 2. Classify Requirements Before Choosing Technology

Document requirements explicitly instead of starting with a product name:

| Requirement | Questions to Measure / Answer |
| --- | --- |
| **Access pattern** | Are the same keys read by one pod or many pods? Does the hot set churn often? |
| **Working set** | How many keys are actively reused within effective windows? How large are payloads and overhead? |
| **Latency** | What are p95/p99 SLOs? How many network hops are budgeted? |
| **Throughput** | Peak GET/SET/s, burst factors, client counts, and hot-key skew? |
| **Freshness** | Maximum allowed staleness post-DB commit? Are read-your-writes required? |
| **Failure policy** | During cache outages, may apps serve stale, query bounded DB, or fail closed? |
| **Capacity** | Per-pod RAM/heap, shared memory, replication, headroom, and item-size limits? |
| **Data model** | Plain GET/SET values, or hashes/sets/sorted sets/scripts/streams? |
| **Security** | Tenant isolation, network isolation, ACL/TLS, secret rotation, permitted data classes? |
| **Operations** | Can the team run clustering, failovers, resharding, backups, and monitoring? |
| **Cost** | RAM, CPU, cross-AZ network, node count, engineering ops, and DB fallback capacity? |

Without answers to these rows, "pick Cluster just in case" builds a costlier, harder-to-operate system without improving correctness.

## 3. Distinguish Five Architectures Commonly Lumped Together as "Redis Caching"

| Model | Logical Keyspace | App Connectivity | Core Characteristics |
| --- | --- | --- | --- |
| **Caffeine local-only** | Independent cache per JVM | Local RAM access | Lowest latency; duplication and inconsistency across JVMs |
| **Redis standalone** | One Redis primary | TCP/TLS to server | Simple shared cache; single primary caps throughput/memory |
| **Redis primary–replica + Sentinel/managed HA** | One primary keyspace, replicas hold copies | Client tracks primary/failover | Redundancy, optional replica reads; **does not shard datasets** |
| **Redis Cluster** | 16,384 hash slots split across primaries | Cluster-aware client per slot owner | Sharding, scales memory/throughput by shard, replicas/failover per topology |
| **Memcached nodes** | Items spread via client/proxy routing | Client sends key to selected node | Shared ephemeral key–value cache, partitioning usually client-controlled |

**Decision point:** needing a shared cache does not mandate Redis Cluster. A managed HA Redis primary easily serves small-to-medium caches; Cluster pays off when **one primary hits size/load limits** and shardable data fits.

## 4. Caffeine: Fast and Simple Local Caching

Caffeine is an in-process Java caching library. Multiple threads in the same JVM access a shared `Cache<K,V>` through its concurrent APIs.

Advantages:

- Hit lookups avoid network RTT to Redis.
- Zero Redis server ops required for a small hot set.
- Supports admission/eviction, `maximumSize`/`maximumWeight`, expiry, loaders, statistics, and refresh APIs.
- Per-key single-flight/atomic loading **within one cache instance** curbs duplicate origin loads.
- Shines when hot sets fit comfortably in heap and pods reuse entries frequently.

Limitations:

- Each JVM owns a separate cache; 16 pods hold 16 independent L1s.
- Restarts/scale-outs start cold, potentially raising origin load.
- Caffeine never auto-syncs invalidations across JVMs.
- Cache RAM competes with application heap and GC.
- Process exit discards local caches; zero built-in cross-process replication.
- Thread-safe cache containers do not make mutable cached objects thread-safe.

### Scope Example

```text
Pod A (JVM A): Caffeine A -> product p17 revision 12
Pod B (JVM B): Caffeine B -> product p17 revision 11
Pod C (JVM C): Caffeine C -> MISS

JVMs cannot see each other. A DB commit does not
automatically push revision 12 to Caffeine B.
```

**Conclusion:** Caffeine excels as L1; running local-only requires accepting duplication, cold starts, and invalidation limits, or building separate synchronization.

## 5. Local Cache Does Not Mean One Cache Per Request

To share Caffeine across threads, applications typically register a long-lived singleton instance:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCacheConfig {
    @Bean
    public Cache<ProductKey, ProductSnapshot> localProducts() {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

Here `ProductKey`/`ProductSnapshot` are application types; the singleton bean injects into services rather than recreating per HTTP request.

**Rules:**

- Immutable keys containing tenant, locale, projectionVersion, and policy inputs.
- Immutable values or copy-on-read if callers might mutate them.
- Never cache mutable/lazy JPA entities directly across threads.
- Never use `ThreadLocal` expecting cross-thread cache sharing.
- `maximumSize` bounds entry count, not exact heap bytes.
- `expireAfterWrite` bounds age from cache write time, **not** proving the DB stayed unchanged.

A blazing-fast local cache serving wrong-tenant or stale data is still broken.

## 6. Redis Standalone: Shared Caching Without Sharding

A single Redis primary can serve multiple app instances over the network:

```text
Pod A --\
Pod B ---+--> Redis primary --> cache hit/miss
Pod C --/
```

Advantages over local-only:

- Multiple JVMs share one cache keyspace.
- Entries populated by one pod serve others immediately.
- Avoids multiplying the entire shared dataset across API replicas.
- Server handles TTLs, memory policies, rich data types, scripting, and Redis features.
- New pods warm up against Redis rather than hitting the DB directly.

Risks:

- All L2 reads pay network and Redis latency.
- Single primary has RAM, CPU, event-loop, network, and connection ceilings.
- Outages hit all API pods simultaneously.
- Mistaken Redis invalidations affect the entire fleet at once.
- Redis never auto-reconciles staleness against authoritative DB changes.
- Adding replicas never expands logical dataset capacity on a single primary.

**When to try standalone Redis first?** When multiple JVMs need shared state and working sets/ops fit safely inside one primary with clear headroom. For HA, pair with Sentinel/managed failover instead of jumping straight to 16,384-slot sharding.

## 7. Redis HA Differs from Redis Cluster

Two common goals:

**Improving recovery when a primary fails**

- Use primary–replica with Sentinel or managed HA/failover.
- Replicas keep **copies** of the primary dataset.
- Failover promotes a replica and updates endpoints/roles.
- Async replication can drop recent ACKed cache writes on primary failure.
- Logical dataset capacity does not multiply with replica counts.

**Scaling capacity/throughput via sharding**

- Use Redis Cluster with multiple primaries owning hash slots.
- Adding primaries requires migrating/resharding slots/keys.
- Each Redis key/slot still has a single owner; hot keys aren't auto-split.
- Replicas attach to shards for redundancy or policy-controlled reads.
- Clients must handle topology, MOVED/ASK, bounded retries, and reachable node addresses.

Pick HA when the primary need is **availability**. Consider Cluster when **sharding needs are real** and operational maturity supports managing it.

## 8. What Problem Does Redis Cluster Solve?

Redis Cluster uses 16,384 **hash slots**; each key hashes to one slot owned by one primary at a time.

```mermaid
flowchart LR
    A["Cluster-aware client"] --> S["hash slot(key)"]
    S --> P1["Primary 1: slot group"]
    S --> P2["Primary 2: slot group"]
    S --> P3["Primary 3: slot group"]
    P1 -.-> R1["Replica 1"]
    P2 -.-> R2["Replica 2"]
    P3 -.-> R3["Replica 3"]
```

Benefits:

1. Splits logical datasets across multiple primaries to exceed single-primary RAM limits.
2. Distributes QPS and traffic across slots when keys spread evenly.
3. Supports shifting slot ownership via resharding as primaries scale up/down.
4. Depending on topology, replication/failover recovers failed shards.
5. Cluster-aware clients discover owners and follow redirects.

Limits and costs:

- More nodes, complex topology, deployments, monitoring, backups, and incident procedures.
- Multi-key operations/scripts/transactions require keys in the **same hash slot**.
- Hot keys/tenants concentrated in one slot never split automatically by adding nodes.
- Resharding incurs CPU/network/latency/memory overhead.
- Replica lag, failovers, and async replication risks persist.
- Redis Cluster supports only DB index 0; never use multiple logical DBs for partitioning.

**Crucial:** Redis Cluster never turns a cache into a strongly consistent store or transactional partner with the DB.

## 9. Redis Cluster Is Not "One Giant Redis Server"

A key maps to a single hash slot/primary rather than splitting its value across primaries.

Example:

```redis
CLUSTER KEYSLOT product:t42:p17
CLUSTER SHARDS
CLUSTER INFO
```

Clients must track slot owners; during resharding they may receive:

- `MOVED`: permanent ownership change; client should refresh its map.
- `ASK`: temporary redirect while slot/keys migrate; never treat as permanent ownership.

Multi-key commands fail with `CROSSSLOT` if keys span slots. Hash tags like:

```text
cart:{tenant42:cart17}:items
cart:{tenant42:cart17}:totals
```

place related keys in the same slot. Never tag an entire huge tenant with `{tenant42}`, which creates a hot slot.

**When evaluating Cluster, ask whether workloads need multi-key atomicity, whether keys skew, and whether drivers are truly cluster-aware.**

## 10. Memcached: Minimalist Distributed Key–Value Cache

Memcached is commonly used as an **ephemeral** key–value cache. Core traits:

- GET/SET/DELETE, multi-get, numeric increment/decrement, and CAS per supported protocols/clients.
- Pure value-oriented caching without Redis's rich data structures.
- Multiple Memcached nodes are partitioned across keys by clients or proxies.
- Typically lacks native primary–replica replication/failover like Redis.
- Does not rely on persistence to rebuild full datasets like a database.
- Uses slab allocation/eviction; exact mechanics vary by version/config and workload.
- Losing one node normally causes misses for keys mapped to it; apps reload from origin and/or update mappings.

**Pros:** simple, lean feature set, fits independent cached values where node failures cleanly fall back to origin.

**Cons:** never treat Memcached as a drop-in Redis equivalent when apps genuinely rely on Redis hashes, sorted sets, Lua scripts, streams, pub/sub, persistence, or replication/failover.

## 11. Memcached "Clusters" Usually Depend on Client-Side Mapping

A Memcached node pool often routes as:

```text
key K
  -> Client hashing/routing
      -> Node A or Node B or Node C
  -> GET / SET / MISS
```

Adding node D alters routing; keys previously on B may now route to empty D.

Two illustrative mappings:

```text
Modulo:
  owner(K) = nodes[hash(K) mod N]

Consistent hashing:
  owner(K) = ring.successor(hash(K))
```

With naive modulo shifting from 4 to 5 nodes, key churn can be massive (~80% under uniform hashes and ordered nodes). Under balanced consistent hashing ideally, adding a 5th node moves roughly **1/5 of the keyspace**.

**Never treat these ratios as guarantees across all Memcached clients**: hash functions, node ordering, weights, optional proxy replication, and real key skew all affect outcomes.

### Difference from Redis Cluster

Redis Cluster embeds slot ownership and reshard/redirect protocols inside the cluster. Memcached normally lacks an equivalent server-side slot/resharding protocol; clients/proxies own routing, map consistency, rollouts, and cold-miss handling.

## 12. Core Capability Comparison Table

| Criterion | Local Caffeine | Redis Standalone/HA | Redis Cluster | Memcached |
| --- | --- | --- | --- | --- |
| Storage location | Each JVM's heap | Dedicated Redis server/process | Multiple Redis primaries | One or more Memcached nodes |
| Shared across API pods | No | Yes | Yes | Yes via consistent routing |
| Network hop on hit | None at L1 | Yes | Yes | Yes |
| Memory duplication | Multiplied by JVM count | By replication/topology | Primaries + replicas | By client/proxy choice; normally one copy per owner |
| TTL/eviction | Yes | Yes | Yes per shard | Yes |
| Complex data structures | Arbitrary Java objects | Redis String/Hash/Set/... | Redis types, with slot constraints | Mostly opaque items + basic ops |
| Multi-node partitioning | Not built-in | No | Hash slots / resharding | Client/proxy hashing |
| Native replica/failover | No | Per HA deployment | Per cluster deployment | No equivalent native replication by default |
| Persistence | No durable cache files | Configurable mechanisms | Per-Redis-node mechanisms | Ephemeral cache, no native persistence |
| DB consistency management | Application | Application | Application | Application |
| Best fit | Per-JVM L1 hot set | Moderate shared L2 | L2 needing horizontal sharding | Simple shared ephemeral key–value |

**Note:** "Supported" does not mean enabled by default, durable enough, or uniform across versions/managed clouds. Verify your exact target environment.

## 13. Latency: In-JVM RAM vs. Network Hops

Local Caffeine hits normally avoid:

- TCP/TLS round-trips.
- Socket/connection pool waits.
- Redis/Memcached server queues.
- Network payload transfers.
- Wire deserialization when objects live as immutable DTOs in JVM heap.

Remote cache hits pay all those costs, though remaining fast with nearby servers and small payloads.

Illustrative timing models:

\[
T_{\text{L1-hit}}\approx T_{\text{local-lookup}} + T_{\text{validation}}
\]

\[
T_{\text{L2-hit}}\approx T_{\text{pool/queue}} +
T_{\text{network RTT}}+
T_{\text{server}}+
T_{\text{transfer}}+
T_{\text{decode}}
\]

\[
T_{\text{miss}}\approx T_{\text{L1 miss}} +
T_{\text{L2 miss}}+
T_{\text{source load}}+
T_{\text{populate}}
\]

No universal constant states "Caffeine is X times faster than Redis." Results vary with key sizes, serializers, network zones, GC, concurrency, hot keys, and hit rates.

### Why p99 Matters Far More Than Averages

A system with 1 ms p50 Redis GETs yet 80 ms p99 during reshards/failovers still violates API SLOs. Caffeine cuts Redis traffic, yet synchronized TTL expirations still expose requests to high origin p99.

**Measure end-to-end API p95/p99, not just Redis ping or a 16-byte GET benchmark.**

## 14. Multi-Tier Hit Rates: Never Add Them Directly

With Caffeine L1 and Redis L2:

- `H_1`: L1 hit rate across all reads.
- `H_2`: L2 hit rate **among L1 misses**.

Then:

\[
P(\text{goes to L2})=1-H_1
\]

\[
P(\text{goes to origin})=(1-H_1)(1-H_2)
\]

Example:

- 20,000 API cache lookups/s.
- 80% L1 hit rate.
- 90% L2 hit rate **on the 4,000 L1 misses/s**.

\[
Q_{\text{L2}}=20{,}000\times0.2=4{,}000/s
\]

\[
Q_{\text{source}}=4{,}000\times0.1=400/s
\]

The system cuts ~98% of origin reads assuming one lookup per request and no extra refreshes/prefetches. Never say total hit rate is 80% + 90% = 170%.

### When Running Redis L2 Alone

Removing Caffeine sends almost all 20,000 lookups/s to Redis instead of 4,000. That raises CPU/network costs and risks bottlenecking Redis. Conversely, if L1 bloats heap and complicates invalidation, dropping L1 can simplify architecture. **Benchmark both.**

## 15. Capacity: Local RAM Multiplies by JVM Count

Suppose a shared working set has:

- 300,000 actively accessed keys.
- Assumed average 2 KiB/key logical footprint.
- 12 API replicas.
- Temporarily ignoring metadata, GC, allocators, compression, and non-overlapping entries.

One copy:

\[
M_{\text{logical}}=300{,}000\times2\ \text{KiB}
\approx585.94\ \text{MiB}
\]

If every JVM eventually loads the full working set:

\[
M_{\text{12 JVMs}}\approx12\times585.94
\approx7{,}031.25\ \text{MiB}
\approx6.87\ \text{GiB}
\]

Note 2 KiB is an **assumed** footprint; if that's only serialized bytes, Java heap runs higher due to object headers, references, Strings, maps, indexes, and Caffeine metadata.

Shared Redis holds one logical copy, yet replicas raise **physical copies**, plus Redis object overhead/allocators, buffers, and fragmentation.

**You cannot prove Redis uses less total RAM from one multiplication.** Local caches might store just the 5–10% hot subset per pod with low duplication, while shared Redis requires continuous nodes and headroom.

## 16. Capacity: Shared Caches and Redundant Copies

Suppose a Redis dataset occupies 8 GiB resident on one primary before peak buffers and fragmentation.

- **One primary:** one logical copy, availability risk.
- **One primary + one replica:** at least two copies, roughly doubling physical RAM.
- **Two primaries + one replica per shard:** two shards splitting the dataset plus two replicas, still two physical copies per logical slice if balanced.
- **Adding replicas:** increases redundancy and read capacity if replica-routed, **not** logical shard keyspace.

Rough estimate:

\[
M_{\text{fleet}}\approx
M_{\text{logical}}\times (1+R)
+M_{\text{metadata,buffers,headroom}}
\]

where `R` is average replicas per shard. This assumes even distribution; measure per node in production instead of letting averages mask a nearly full hot shard.

### Headroom Matters More Than "Free RAM"

Budget for:

- Eviction/`noeviction` policies and `maxmemory`.
- Replication buffers/backlogs and client output buffers.
- Persistence/RDB/AOF overhead if enabled.
- Copy-on-write and temporary allocations during snapshots.
- Memory fragmentation/RSS.
- Slot migrations, failovers, and resyncs.
- Dataset growth over your planning horizon.

Scale-ins/shard moves can push target nodes past capacity **before** rebalancing finishes.

## 17. Memcached Memory: Item Sizes and Slab Allocation

Memcached stores key–value items in RAM, yet not every MiB allocated turns into usable item payload.

Check per version/config:

- Maximum item size limits; a common default is roughly **1 MiB/item**, configurable.
- Memory managed via fixed chunk-size **slab classes**.
- Item metadata overhead and internal slab fragmentation reduce effective capacity.
- Evictions happen when one slab class fills even if total memory appears underutilized ("slab calcification").
- LRU/segmented-LRU and slab reassignment behavior varies across versions/configs.
- On node restarts, ephemeral data must never be assumed durable like a database.

### Oversized Item Example

If `catalogSnapshot` measures 1.5 MiB while Memcached caps items at 1 MiB, writes fail. Redis Strings carry different limits and overheads; Caffeine handles big objects at heap/GC cost.

Never conclude "Memcached is too small" generically: check configured item limits, accessed fields, and splitting payloads into summary/detail. Raising item limits increases overhead, hot-item risks, and latency.

## 18. TTL: Same Name, Different Semantics and Clocks

All three support expiration, yet semantics differ.

### Caffeine

- `expireAfterWrite`: age since write/update per policy.
- `expireAfterAccess`: idle duration.
- `refreshAfterWrite` on loading caches: marks eligible for reload on access/trigger, not a background cron across all keys.
- Backed by JVM elapsed-time tickers (testable with fake tickers).

### Redis

- Key-level TTL supporting seconds/milliseconds by command.
- `EXPIRE`, `PEXPIRE`, `TTL`, `PTTL`, `SET ... EX/PX` each carry specific semantics.
- Expiration differs from eviction.
- Reading replicas can lag primaries; TTL never verifies origin DB revisions.

### Memcached

- Expiration typically expressed **in seconds**.
- Under standard protocol rules, values **up to 30 days** mean relative durations; values above 30 days are treated as **absolute Unix timestamps**.
- `0` normally means no time-based expiry, **not** permanent retention: items can still evict or vanish on restart.
- Verify how your client translates `Duration` → Memcached `exptime`, especially for long TTLs.

**Trap:** passing "31 days in seconds" into a Memcached client assuming a relative TTL can expire items unexpectedly. Test boundary TTLs carefully when porting from Redis to Memcached.

## 19. Eviction and Cache Admission: Keeping the Right Working Set

All three evict entries under memory pressure via different mechanisms:

- **Caffeine:** library admission/eviction policies bounded by `maximumSize`/`maximumWeight`, tuned for local hot sets.
- **Redis:** policies like `noeviction` and `allkeys`/`volatile` variants differing by config and version; pick per workload and correctness.
- **Memcached:** slab management and per-class eviction policies focused on ephemeral key–value storage.

### Common Design Error

Configuring Redis `noeviction` while assuming "when full, caches drop least-used keys." At the limit, writes reject instead of evicting. Conversely, enabling eviction without tracking hot-key loss sparks DB miss storms.

### Cache Admission and Hotness

If an API sees 1 million product IDs while only 30,000 repeat often, don't cache everything indiscriminately:

1. Keep the hot subset in Caffeine L1.
2. Keep the broader working set in Redis/Memcached L2.
3. Skip caching oversized transient/one-off payloads.
4. Prefer reusable versioned immutable summaries.
5. Guard against stampedes when hot entries evict.

Compare eviction rates against miss→origin rates; thrashing caches cost more than skipping cold keys.

## 20. Consistency: Shared Caches Do Not Make DB and Cache Atomic

All three remain **caches**; databases or upstreams remain authoritative in this lesson's model.

A DB transaction:

```text
t0: DB COMMIT product rev11
t1: invalidation event emitted
t2: Redis/Memcached invalidated or updated
t3: Caffeine on pod A receives event
t4: Caffeine on pod B receives event
```

Multiple stale windows exist:

- Delayed/lost events.
- Redis primary not yet updated.
- Redis replica lagging primary.
- Caffeine L1 hasn't received invalidation.
- Old loader finishes post-invalidation, overwriting with stale revisions.
- Memcached client holds stale node mapping after scale-out.

**Redis Cluster does not eliminate these windows.** It shards data without joining DB and cache into one atomic commit.

### When Freshness Matters

- Embed monotonic source revisions/generations in cached values.
- Carry `minimumRevision` on read-your-writes requests.
- Invalidate post-commit via controlled events/outboxes.
- Reject stale fill candidates; keep sufficiently durable fences/markers if keys get invalidated or evicted.
- Read authoritative sources or fail closed for sensitive data.
- Define staleness SLOs from **DB commit to response**, not cache TTL alone.

## 21. Is Local-Only Actually Less Consistent Than Shared Caching?

A local cache across 10 JVMs with 10-second TTLs serves differing versions across pods. Shared Redis reduces logical copies, yet:

- If Redis holds stale data from a lost invalidation, **every JVM** sees the stale data.
- If Redis Cluster replicas lag during replica reads, requests see regressed revisions.
- If an old loader writes stale data after DB commit, cluster replication propagates the **wrong version**.
- With Caffeine in front of Redis, fresh Redis won't save requests hitting stale L1.

Thus **shared caches cut keyspace duplication rather than replacing version-aware correctness**.

### Consistency Contracts by Data Class

| Data Class | Staleness Tolerated? | Read Choice |
| --- | --- | --- |
| Slow-changing public catalog | Yes within bounds | Caffeine or L1 + shared L2 |
| Recommendations | Usually yes | Local/Redis/Memcached by scale |
| Reference display prices | Brief only, contract-labeled | Versioned snapshots + invalidation |
| Checkout pricing | Never trust cache as final proof | Read/lock transactional origin |
| Access permissions, revocations | High stale severity | Authoritative checks / fail closed |
| Order state | Per business rules | Source of truth; cache auxiliary only |
| Versioned immutable configs | Long-lived if versioned clearly | Local or shared, versioned keys |

Never let a product selection indirectly degrade correctness guarantees.

## 22. Multi-JVM Invalidation Carries Real Cost

With local-only Caffeine, a DB UPDATE requires clearing that key across every JVM holding it.

Options:

- Message broker with per-app-topology consumer groups/partitioning.
- Pub/Sub channels, accepting missed messages when instances are offline.
- Periodic revision/generation polling.
- Versioned keys with active pointers read from a reliable store.
- Short TTLs as soft stale bounds, insufficient if events must never drop.

Redis Pub/Sub lacks durable storage like dedicated outboxes/queues, so **never rely solely on a Pub/Sub notification** if offline pods must receive every update. Memcached itself is not an invalidation broadcast bus either.

**Cost note:** local-only saves Redis server infrastructure while adding event transport, invalidation code, monitoring, and bug surface.

## 23. Write-Through, Cache-Aside, and Origin Records

Ask upfront: **who updates the cache when the DB changes?**

### Cache-Aside

```text
GET -> L1 -> L2 -> DB -> populate cache
DB UPDATE -> invalidate/update L2 and affected L1s
```

Easy to start, yet must handle miss bursts, late loaders, and event delivery.

### Write-Through / Post-Commit Update

```text
DB transaction COMMITS revision R
-> publish/invalidate cache with R
-> subsequent requests check R
```

Clarify commit order and revision ownership. Writing Redis before DB commit exposes uncommitted data or leaves dirty caches on rollback.

### Read-Through

A provider/layer before the origin automates lookups/loads; simplifies call sites without making cache+DB atomic or solving cluster-wide consistency.

**Never pick Redis because "it's more transactional than Memcached" assuming DB+Redis become atomic.** Atomic Redis commands/scripts scope strictly to Redis, never forming distributed ACID transactions with databases.

## 24. Memcached CAS and Redis Conditional Updates Do Not Fix Stale DB Reads

Memcached supports **CAS (compare-and-swap)** via protocol tokens read earlier. Redis offers atomic compare/update via Lua scripts or transactions.

Both still suffer from:

```text
Loader A reads DB revision 10
Writer B COMMITS revision 11
B invalidates cache
A finishes late and writes revision 10
```

Comparing against an existing entry prevents overwriting when tokens changed, yet **when keys are deleted/evicted** or lack source revision markers, CAS/tokens don't know the minimum valid revision.

Needed:

- Monotonic source revisions.
- Sufficiently durable generation/fencing tokens or versioned keys.
- Conditional publishing enforcing source revisions.
- Read paths rejecting values below `minRevision`.
- Race tests covering empty caches, DELETE/RECREATE, and failovers.

**Applications own correctness** regardless of Caffeine, Redis, or Memcached.

## 25. High Availability and Failure Domains: Avoiding Single Points of Failure

Local-only caching fails very differently from remote caches:

| Incident | Caffeine Local-Only | Redis Standalone | Redis HA/Cluster | Distributed Memcached |
| --- | --- | --- | --- | --- |
| One API pod restarts | That pod cold; peers stay warm | Shared dataset intact if Redis healthy | Shared dataset intact if cluster healthy | Shared dataset intact on healthy nodes |
| One cache node dies | N/A (no shared server) | Can lose entire L2 | Shard fails over/rediscovers; minor write loss risk | Keys on that node miss/become unreachable |
| App→cache network drops | Local hits continue | Remote reads fail | Zone/node failures possible | Per-node failures possible |
| DB slow, cache warm | Local hits continue | Remote hits continue | Remote hits if cluster healthy | Remote hits if nodes healthy |
| Scale out API pods | Adds cold L1s | Shared L2 dampens cold DB misses | Shared L2 dampens cold DB misses | Shared L2 dampens cold DB misses |
| Accidental global flush | Affects pods individually | Impacts entire fleet | Impacts entire fleet | Impacts node/pool key subsets |

**Note:** cache node outages must never send 100% traffic crashing into the DB. Enforce origin load budgets, circuit breakers, load shedding, and allowed stale policies.

### Replication Does Not Guarantee Zero Cache Write Loss

Standard Redis replication is asynchronous; on failover, primary-ACKed writes may miss the promoted replica. Caches must always rebuild/repair from origin. Memcached accepts item loss on node crashes. Caffeine clears on JVM exit.

## 26. Redis Cluster Can Perform Worse Than Standalone Under Key Skew

Suppose three primaries evenly split 16,384 slots, yet `homepage:global` takes 90,000 GET/s out of 120,000 GET/s total. All requests to that key hit **one slot owner**. Moving the slot to another primary merely moves the hotspot.

Options to assess:

1. Measure QPS/hot keys via cache groups, shards/slots, or safe sampling.
2. Check if Caffeine L1 cuts remote GETs for hot keys.
3. Consider CDN/HTTP caching for public policy-compliant data.
4. Consider replica reads if replication lag is tolerable.
5. Adjust data models or controlled logical key sharding where business logic permits.
6. Avoid lumping big tenants under broad hash tags.

**Never equate "3 primaries = 3x throughput"** when workloads carry single hot keys, giant values, cross-slot fan-out, or network saturation.

## 27. Cache Stampedes: All Three Options Can Overload Origins

When a key's TTL expires:

- **Caffeine L1:** threads in one JVM coalesce loads via `Cache.get(key, loader)`, yet separate JVMs don't share flights.
- **Redis L2:** when a shared key misses, multiple JVMs can hit the DB simultaneously without coordination.
- **Memcached:** clients see misses concurrently; `add`/CAS or lock coalescing needs strict timeouts/fencing.
- **Redis Cluster:** key sharding never reduces stampedes on **the same key**.

Circuit breakers/origin bulkheads and per-key single-flight solve different layers:

| Protection | Objective |
| --- | --- |
| Per-key single-flight | Prevent concurrent origin loads for one key |
| Global origin concurrency/QPS | Cap aggregate load across distinct keys |
| TTL jitter | Spread simultaneous expirations |
| Refresh-ahead where valid | Avoid cold misses on hot keys |
| Verified negative caching | Stop repeated loads for confirmed absent entities |
| Load shedding | Protect origin from collapse during cache outages |

A distributed lock alone does not keep values revision-accurate; lease timeouts and stale loaders still risk write races.

## 28. Network Cost: Local Caches Hold a Structural Advantage

Suppose an API sees:

- 25,000 requests/s.
- Each request needs a 2 KiB cached payload.
- Without L1, all requests hit shared L2.
- With L1, 85% stop at Caffeine.

Without L1:

\[
B_{\text{L2,payload}}\approx
25{,}000\times2\text{ KiB}
\approx48.83\ \text{MiB/s}
\]

With 85% L1 hits:

\[
Q_{\text{L2}}=25{,}000\times0.15=3{,}750/s
\]

\[
B_{\text{L2,payload}}\approx
3{,}750\times2\text{ KiB}
\approx7.32\ \text{MiB/s}
\]

Downstream payload drops roughly **6.67x** under these assumptions—before counting protocol headers, requests, TLS, retries, replication, cross-AZ bandwidth, or L2 misses.

### When L1 Does Not Help

If pods see mostly unique keys, L1 hits 2%, and heap/GC pressure spikes, L1 saves negligible network. Try tighter admission/`maximumWeight` or drop L1 for that cache group. **Two cache tiers are never mandatory for every endpoint.**

## 29. Total Cost Is Not Just RAM Pricing

A pragmatic model:

\[
C_{\text{monthly}}\approx
C_{\text{RAM/instances}}+
C_{\text{CPU}}+
C_{\text{network}}+
C_{\text{operations}}+
C_{\text{DB misses}}+
C_{\text{engineering/oncall}}
\]

Where:

- **Caffeine:** raises API heap RAM/GC multiplied by replicas, plus invalidation and cold-restart costs.
- **Redis standalone/HA:** RAM/CPU/nodes, replication, optional persistence, managed pricing, networking, and ops.
- **Redis Cluster:** extra nodes/replicas, networking, resharding/failover/monitoring complexity; removes single-node vertical bottlenecks.
- **Memcached:** server RAM/CPU/network, client hashing, cold misses on topology shifts, node-loss reloads; simpler for pure key–value workloads.

**Never plug in arbitrary $/GB guesses** without checking cloud provider rates, deployment modes, data residency, and network tiers. Use official infrastructure pricing and measure GiB-hours, vCPU-hours, MiB transfer, DB queries, and real incident effort.

### "Fewer Nodes" Does Not Always Cut Total Cost

Saving one Redis node can drop hit rates and spike DB QPS. Even a single database overload can outweigh months of RAM savings in operational impact.

## 30. Node Capacity Math When Scaling Out or In

Suppose a logical Redis dataset needs 12 GiB resident with two physical copies per redundancy policy.

With 3 balanced primaries:

\[
M_{\text{per primary,base}}\approx12/3=4\ \text{GiB}
\]

With 1 replica per primary, total base dataset across fleet:

\[
M_{\text{fleet,base}}\approx12\times2=24\ \text{GiB}
\]

Adding a 4th primary and rebalancing slots drops each primary's average to ~3 GiB; total logical data remains 12 GiB, physical copies remain ~24 GiB, while node count and fixed overhead rise.

Scaling primaries down without checking headroom dumps extra data onto remaining primaries. Check `maxmemory`, evictions, RSS, replication buffers, and spikes rather than dividing GiB by node count.

**Adding a node never balances data automatically:** Redis Cluster needs proper resharding/migration; Memcached needs mapping rollouts/cold-miss plans; Caffeine L1 on new pods starts cold.

## 31. Calculating Origin Load During Shared Cache Outages

A system has:

- 20,000 API requests/s.
- 75% Caffeine L1 hit rate.
- 92% shared L2 hit rate on L1 misses.
- Normally DB handles cache refills at one request = one lookup.
- During an L2 outage, all L1 misses may fall back to origin.
- DB tolerates only **800 additional reads/s** above normal load.

Normal operation:

\[
Q_{\text{L2}}=20{,}000\times0.25=5{,}000/s
\]

\[
Q_{\text{DB,normal}}=5{,}000\times0.08=400/s
\]

If L2 fails and all 5,000/s shift to DB:

\[
Q_{\text{DB,outage}} \approx5{,}000/s
\]

That jumps ~12.5x over normal refill traffic and exceeds the **800/s additional fallback budget**.

**Safe design:**

- Keep serving valid L1 entries.
- Cap DB fallbacks via global/per-JVM/per-tenant budgets.
- Never retry Redis endlessly before falling back.
- Return degraded responses or fail fast where data rules permit.
- Never serve stale values for authorization or decisive pricing if forbidden by contract.
- Account for L1 entries continuing to expire/evict during prolonged outages, raising DB demand further.

Resilience must always be tested against DB capacity, never Redis availability in isolation.

## 32. Decision Table: Starting Choices by Workload

| Context | Option to Trial First | What Must Be Proven |
| --- | --- | --- |
| Single JVM, small hot set, read-heavy, rare updates | Caffeine | Heap/GC, bounded staleness, origin load |
| Multiple JVMs, each reads a distinct hot set | Local Caffeine or selective L1 | Low duplication, sound invalidation |
| Multiple pods sharing keys, moderate dataset | Standalone/managed HA Redis | One primary handles throughput/RAM |
| Primary hits capacity, keys distribute evenly | Redis Cluster | Shardable keys, client/topology/reshard |
| Shared cache needs only GET/SET, tolerates item/node loss | Memcached | Client hashing, cold-miss budget, TTL/item limits |
| Ephemeral dataset, fan-out across many small keys | Memcached or Redis per benchmark | MGET/multi-get, client APIs, networking |
| Needs Redis hashes/sets/zsets/scripts or pub/sub | Feature-matching Redis | Same-slot atomicity, load, durability policy |
| Huge hot keys and strict p99 | Caffeine L1 ahead of shared L2 | Revisions/invalidation, capacity/GC |
| Needs HA while dataset fits one primary | Redis HA/Sentinel/managed | Failover duration, async loss, discovery |
| Needs strict read-your-writes post-DB commit | Authoritative/version-aware reads | Never treat cache products as ACID guarantees |
| Temporary 2-pod app, tight ops budget | Local or simple managed shared cache | Meets real needs; avoids overengineering |

These are **starting points for trials**, not absolutes. On specific workloads, a "simpler" option can run faster and cheaper than a feature-packed cluster.

## 33. Choose Redis Cluster Only After Crossing Clear Limits

Before adopting Redis Cluster, check:

1. **RAM:** do dataset + overhead/headroom genuinely exceed a suitable single primary?
2. **CPU/QPS:** does a single primary bottleneck under measured workloads?
3. **Network:** does bandwidth between APIs, Redis, and replicas saturate?
4. **Hotness:** do keys/slots spread evenly enough that extra shards help?
5. **Operation semantics:** do cross-slot multi-key transactions/scripts resist sharding?
6. **Capacity growth:** does projected growth warrant horizontal scaling long enough?
7. **Availability:** is the real need merely failover rather than sharding?
8. **Client maturity:** do Lettuce/Jedis/frameworks handle Cluster, topology refresh, and MOVED/ASK cleanly?
9. **Operations:** do migration, reshard, failover, backup, metric, and incident runbooks exist?
10. **Cost:** is adding nodes cheaper than optimizing keyspaces, TTLs, admission, L1, and DB queries?

**Never deploy Redis Cluster to cure a single hot key or an N+1 DB query.** Fix the bottleneck at the tier creating the cost.

## 34. Java Spring: An Explicit Read Coordinator Beats Ambiguous Config

A hybrid architecture can hide **Caffeine L1** and **Redis/Memcached L2** behind a clean port:

```java
public interface SharedCachePort<K, V> {
    CacheLookup<V> find(K key, long minimumRevision);
    void putIfCurrent(K key, V value, long sourceRevision);
    void invalidate(K key, long generation);
}
```

This is an **application contract**, not a built-in Redis/Memcached API. `CacheLookup<V>` should separate at least `HIT`, `MISS`, `STALE`, `NEGATIVE_HIT`, and `ERROR`.

Read coordinator:

```java
public final class ProductReadCoordinator {
    private final LocalProductCache l1;
    private final SharedCachePort<ProductKey, ProductSnapshot> l2;
    private final ProductRepository source;
    private final SourceLoadBudget budget;

    public ProductSnapshot read(
            ProductKey key, long minimumRevision) {
        ProductSnapshot local = l1.find(key);
        if (acceptable(local, key, minimumRevision)) {
            return local;
        }

        CacheLookup<ProductSnapshot> shared =
            l2.find(key, minimumRevision);

        if (shared.isValidHit()) {
            ProductSnapshot value = shared.value();
            l1.putWithRemainingDeadline(key, value);
            return value;
        }

        if (shared.isInfrastructureError()) {
            // Fall back only when origin has capacity and policy allows.
            return guardedSourceFallback(key, minimumRevision);
        }

        try (SourcePermit permit = budget.acquireOrThrow()) {
            ProductSnapshot current =
                source.loadAtLeastRevision(key, minimumRevision);
            l2.putIfCurrent(key, current, current.revision());
            l1.putIfCurrent(key, current);
            return current;
        }
    }
}
```

**Pseudocode:** concrete interfaces, error handling, authorization, deadlines, negative caching, generation fencing, and transactional guarantees must be implemented specifically.

Key benefit: apps can swap `SharedCachePort` from Redis to Memcached in pure key–value cases without leaking driver specifics into business logic. However, if relying on Redis structures/scripts, acknowledge those portability limits explicitly.

## 35. Spring Cache Does Not Auto-Wire L1 → L2

A plain `@Cacheable`:

```java
@Cacheable(
    cacheNames = "product-view",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSnapshot findProduct(
        String tenantId, String productId, String locale) {
    return repository.load(tenantId, productId, locale);
}
```

Runtime behavior depends on the configured `CacheManager`. **Never assume** stacking `CaffeineCacheManager` and `RedisCacheManager` inside `CompositeCacheManager` creates:

```text
Caffeine miss -> Redis hit -> populate Caffeine -> return
```

`CompositeCacheManager` primarily delegates by cache name and manager order; it **is not by default a cascading two-level cache adapter**.

To implement L1→L2:

1. Write an explicit read coordinator/custom `Cache` adapter with clear semantics.
2. Align cache names and key serialization across tiers.
3. Define TTLs, remaining deadlines, negative caching, and error classification.
4. Trigger post-commit invalidation across both L1 and L2.
5. Enforce source revisions/generations against staleness.
6. Test L1 hit, L1 miss/L2 hit, dual miss, Redis outage, eviction, and concurrency races.

Likewise, Spring cache managers do not auto-supply Memcached topology/consistent hashing or cross-JVM invalidations.

## 36. Spring Boot Redis Example: Configuring by Topology

For Spring Boot versions using the `spring.data.redis` namespace, a **standalone Redis** config may look like:

```yaml
spring:
  data:
    redis:
      host: redis.example.internal
      port: 6379
      connect-timeout: 1s
      timeout: 250ms
```

A **Redis Cluster** config typically declares seed nodes:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.example.internal:6379
          - redis-b.example.internal:6379
          - redis-c.example.internal:6379
      connect-timeout: 1s
      timeout: 250ms
```

**Never enable both blocks simultaneously** if framework property binding conflicts; these are two separate examples. Verify metadata for your **exact Spring Boot/Lettuce version** because property namespaces/options shift across releases.

Production must add TLS, ACLs/secrets, container/network-reachable advertised node addresses, topology refresh, pooling (only if genuinely needed), retry/redirect budgets, and serializers.

**Adding `cluster.nodes` does not turn a running standalone Redis into a Cluster.** Servers must actually run in Cluster mode with slot ownership and inter-node connectivity.

## 37. Using Memcached from Java: Focus on Client Contracts

A Memcached client needs at least:

- Endpoint/proxy list with service discovery.
- Consistent hashing algorithm and node-mapping version across all API instances.
- Connect/read timeouts.
- Auth/TLS policies per client/provider support.
- Serialization and item-size/TTL conventions.
- Proper `get`/`set`/`delete`/CAS, multi-get, and retry semantics.
- Logging/metrics and origin fallback load budgets.

SDK-agnostic pseudocode:

```java
public Optional<ProductSnapshot> findFromMemcached(ProductKey key) {
    String stableKey = encodeKey(key);
    byte[] payload = memcachedClient.get(stableKey);
    if (payload == null) {
        return Optional.empty();
    }
    return Optional.of(decodeVersionedSnapshot(payload));
}
```

**Watch out:** production clients must never return bare `null` for both timeouts and misses without surfacing the reason. Use explicit result types distinguishing `MISS` vs. `ERROR`, and validate value versions explicitly.

When adding a Memcached node, coordinate mapping rollouts across all clients. Consistent hashing shrinks remapped keys, yet moved keys still start cold unless warmed; budget origin load accordingly.

## 38. Case Study A: Small Reference Configuration Service

Context:

- Spring Boot service with 3 JVMs.
- 5 MiB configuration dataset, read 50,000 times/second fleet-wide.
- Every config publish creates an immutable `rulesVersion`.
- Config changes a few times daily; apps read the entire set.
- Post-publish, readers must switch to the published version; rollbacks must be supported.

Candidate worth trying first:

**Local-only Caffeine with versioned immutable snapshots**, reloading when generation pointers change via reliable version announcements and fallbacks. Total payload across 3 JVMs is ~15 MiB before heap overhead—trivial for most JVM budgets.

Pros:

- Zero network hops on hot reads.
- Zero need for Redis Cluster to shard a 5 MiB dataset.
- Can retain multiple short-lived versions for instant rollback.
- Invalidation becomes swapping a generation pointer instead of mutating shared objects.

Risks to manage:

- The three JVMs may receive generation updates at slightly different times.
- An offline JVM can miss notifications.
- Old loaders must never overwrite newer generations.
- Origin must stay available to serve missing versions.

**Case conclusion:** Redis Cluster is hard to justify merely because 3 JVMs exist. A small Redis might still distribute version pointers or act as L2 if useful, yet that is very different from Cluster sharding.

## 39. Case Study B: Large Product Catalog, Many API Replicas

Context:

- 30 JVMs, each capped at ~100 MiB L1 budget.
- 40 GiB shared dataset across millions of product summaries.
- 2–3 GiB hot set skewed by tenant.
- Multiple JVMs read the same products.
- DB fallbacks exist, yet DB cannot absorb full read traffic on Redis misses.
- Thousands of product updates/s require invalidation.

Options:

1. **Bounded Caffeine L1:** retains per-JVM hot subsets.
2. **Shared Redis L2:** retains broader working sets, cutting origin QPS.
3. **Redis Cluster** if one primary lacks RAM/throughput with headroom and keys distribute cleanly.
4. **Memcached** also viable if strictly opaque GET/SET fits ephemeral/cache-miss tolerance, factoring node remapping/loss and ops support.

When assessing Redis Cluster:

- Do keys spread evenly across hash slots in bytes/QPS?
- Do large tenants cause hot slots via broad hash tags?
- Do cross-slot multi-key commands fail?
- How many primaries/replicas cover memory headroom and failovers?
- How long does resharding take, and what p99/network spikes follow?
- Have Redis outages + origin bulkheads been tested?

**Case conclusion:** shared distributed L2 is likely warranted; Redis Cluster is a sized candidate, never a default merely because 30 JVMs exist.

## 40. Case Study C: Independent Ephemeral Cache Tolerating Loss

Context:

- Recommendation cache of 10 million independent small items.
- Zero need for sorted sets, scripting, persistence, or streams.
- Origin can rebuild single items under QPS limits.
- Losing part of cached nodes is acceptable if fallbacks are throttled.
- Short TTLs, almost purely GET/SET workloads.

**Memcached** is a strong candidate if client multi-get/consistent hashing and node ops are solid. It still requires:

- Origin load budgets when nodes fail.
- Accurate TTL/`exptime` handling without accidental absolute timestamps.
- Serialization versioning and tenant key scoping.
- Per-node observability, client mapping alignment, and item-size checks.
- Node add/remove and cold-cache recovery plans.

**Standalone Redis or Redis Cluster** can still win if teams have mature Redis operations or need extra capabilities. Compare benchmarks and total cost rather than assuming "Memcached is simpler so always cheaper."

## 41. Case Study D: Sessions or Sensitive State

A team proposes storing sessions and access permissions in "the cache because it's fast."

Distinguish clearly:

- Session tokens, revocations, expirations, and auth rules affect security/safety.
- Local-only Caffeine risks inconsistency as requests bounce across pods.
- Memcached lacks native replication/persistence by default; losing a node drops sessions.
- Redis HA handles shared session-like state better, yet async replication/failover still risks losing recent writes.
- Redis Cluster sharding applies only if session capacity/throughput truly requires partitioning and matching ops.

**Never treat any cache as sole proof for access permissions or business transactions when domains demand stronger guarantees.** Use purpose-built stores/session frameworks and explicit revocation/durability mechanisms; keep caches strictly auxiliary for speed.

## 42. Benchmarking: Validate on Identical Workloads

For a fair evaluation, build four setups:

1. Local-only Caffeine.
2. Caffeine L1 + standalone/managed HA Redis L2.
3. Caffeine L1 + Redis Cluster L2.
4. Caffeine L1 + Memcached L2.

If evaluating remote-only, add Redis/Memcached variants without L1. **Never compare 100%-hit local Caffeine against 100%-miss Redis and declare one superior.**

### Workload Characteristics to Reproduce

- Realistic JVM counts, threads, and network zones.
- Key cardinality and hotness skew (Zipfian if representative).
- Payload size p50/p95/p99 and actual serializers.
- Read/write ratios, update and invalidation rates.
- TTLs/refreshes/evictions, versioned keys, and negative hits.
- Conditional L1/L2 hit rates.
- Cold starts, rolling deploys, and scale-outs.
- Realistic DB fallback capacity, query durations, and connection pools.
- Controlled shard/node losses and network partitions.
- Redis resharding/replica lag or Memcached node remapping where applicable.

### Minimum Metrics

| Group | Metrics |
| --- | --- |
| API | RPS, errors, p50/p95/p99, deadline exceeded |
| Caffeine | Hits/misses, load counts, evictions, heap/GC, refreshes |
| Shared cache | Conditional hit rate, GET/SET latency, timeouts, throughput |
| Network | App↔cache and replication bytes/s, cross-zone transfer |
| Capacity | Physical memory/RSS, item sizes, key counts, evictions |
| Consistency | Revision mismatches, stale-served, invalidation lag |
| Recovery | Node failover times, reconnects, cold refills, DB load |
| Cost | GiB-hours, vCPU-hours, network transfer, engineering effort |
| Cluster | Slots/owners, MOVED/ASK, reshard progress, hot slots |
| Memcached | Item evictions, command counters, slab distribution, mapping churn |

**Tooling:** Caffeine `recordStats()`, Micrometer/JFR/JVM metrics, Redis `INFO stats/memory/clients` and latency tools, Memcached stats/slabs per client/provider, tracing, and API load harnesses. Match exact metric names to your stack/version.

## 43. Fault Injection: Break the Cache Before Picking It

A choice is only solid once you know how it behaves when broken.

| Scenario | Acceptance Question |
| --- | --- |
| Restart one JVM | Does cold L1 spike DB load? |
| Scale API 10→20 pods | How do cache duplication and warm-up behave? |
| Standalone Redis down | Do all apps stampede the DB together? |
| Redis failover | Does routing refresh cleanly; are cache revisions lost? |
| Redis Cluster reshard | How do MOVED/ASK, p99, and multi-key paths behave? |
| Redis replica lag | Is read-your-writes violated? |
| Memcached node lost | Are lost keys refilled within origin bounds? |
| Memcached node added | Do clients agree on consistent hash maps? |
| Bulk invalidation | Does a stampede/avalanche occur? |
| Oversized key | Any memory/GC spikes or item-size errors? |
| Delayed outbox event | Do L1/L2 serve stale data against policy? |
| Late-completing old loader | Do version guards block regression? |
| Cache timeout | Are errors kept distinct from misses and NOT_FOUND? |
| Slow DB alongside cache errors | Do circuit breakers/bulkheads keep the system stable? |

**Execute in staging or controlled test environments.** Never purposefully crash production to prove failover.

## 44. Migration Paths Without Causing Cache Avalanches

### A. From Local-Only Caffeine to Shared L2

1. Measure current working sets, memory, and invalidation.
2. Standardize shared key schemas, tenant scopes, and serializers.
3. Add shared L2 **behind L1** in the read coordinator.
4. Canary a traffic slice: L1 miss → L2 → DB.
5. Populate L2/L1 with explicit remaining TTLs and revisions/generations.
6. Cap refill QPS, especially across fleet-wide deploys.
7. Watch API p99, DB QPS, and stale-served; ramp traffic gradually.
8. Decommission legacy paths only once safe rollback is confirmed.

### B. From Standalone Redis to Redis Cluster

1. Confirm bottlenecks are genuinely RAM/QPS, not one hot key.
2. Audit all multi-key commands/scripts requiring same-slot placement.
3. Verify cluster-aware clients, slot mappings, and advertised node reachability.
4. Prepare topology, security, monitoring, and failover runbooks.
5. Plan key migration or dual-generation cutover per provider capabilities.
6. Never dual-write outside cluster mechanics without version fencing.
7. Canary, benchmark resharding, and throttle network/memory/DB fallbacks.
8. Watch MOVED/ASK, hot slots, p99, and replica lag.
9. Verify full slot ownership/data integrity before retiring old endpoints.

### C. From Redis to Memcached

1. Inventory Redis-specific features with no Memcached equivalent: hashes, scripts, sorted sets, pub/sub, persistence...
2. Design value serialization/TTLs, especially long `exptime` boundaries.
3. Check item limits, key naming, and client-side hashing.
4. Measure multi-get, transfers, hot sets, slab usage, and evictions.
5. Coordinate client mapping rollouts across pods and cold-miss budgets.
6. Migrate strictly rebuildable key groups; never replace authoritative data with Memcached.
7. Test node loss, node additions, and circuit breakers/origin load budgets.

### D. When to Simplify Downward

If Redis Cluster runs at 5% capacity while causing frequent topology incidents, re-evaluate smaller architectures with data. **Planned scale-in** requires checking memory headroom and migrating shards/slots properly; never kill nodes still owning keys expecting drivers to cope.

## 45. Weighted Decision Matrix

Never present weighted scores as objective truth when weights reflect reviewer priorities. Publish your assumptions openly:

| Criterion | Example Weight | How to Measure |
| --- | ---: | --- |
| API p99 latency | 25% | End-to-end load tests |
| Freshness / correctness | 25% | Revision tests, stale-served SLOs |
| Fault tolerance | 15% | Outage/failover tests and DB budgets |
| Infrastructure cost | 15% | Monthly RAM/CPU/network per provider |
| Operational complexity | 10% | Runbooks, incidents, deploy/scale effort |
| Growth headroom | 10% | 6–12 month capacity model |

Weights sum to 100%. Score each option 1–5 from measured evidence, multiply by weights, and compare:

\[
\mathrm{Score}(A)=\sum_i w_i \times s_i(A)
\]

**Pre-scoring disqualifier:** any option violating security or mandatory freshness cannot "buy back points" with lower latency.

### Decisions Can Differ Across Cache Groups

- `feature-flags:v4`: local versioned immutable Caffeine snapshots.
- `product-summary`: Caffeine L1 + Redis L2.
- `recommendation-ephemeral`: Memcached or Redis per benchmark.
- `checkout-price`: authoritative origin read; cache display-only.

**You do not need to force every data type onto a single cache product across the platform.**

## 46. Calculation Exercise: Do You Need Redis Cluster?

A system has:

- 12 Spring Boot replicas.
- 300,000 hot keys, assumed 2 KiB/key serialized footprint.
- Each replica's Caffeine holds up to 40,000 hot keys.
- 24,000 API lookups/s; 75% Caffeine hit rate.
- If L2 is added, standalone Redis achieves 90% hit rate on L1 misses.
- Average L2 payload is 2 KiB.
- DB budgets only **1,000 additional loads/s** during outages.
- One Redis primary comfortably holds ~8 GiB *dataset* with verified headroom, though QPS must be benchmarked.
- If using Redis HA, one replica pairs with the primary.
- If using 4-node Memcached, adding a 5th node remaps keys under balanced consistent hashing.

### Questions

1. What is the logical hot set in MiB/GiB at 2 KiB/key?
2. If each JVM holds 40,000 entries × 2 KiB, how many MiB of local payload sit per JVM and across 12 JVMs?
3. How many requests/s hit Redis L2 at a 75% L1 hit rate?
4. How many requests/s reach the DB if L2 hits 90% of L1 misses?
5. What is assumed Redis L2 GET/s payload traffic excluding network overhead?
6. Does 300,000 × 2 KiB exceed a single primary's 8 GiB capacity? Does this data alone justify Redis Cluster?
7. On Redis outage, how many L1 misses/s could hit the DB? Does that exceed 1,000 additional loads/s?
8. With 4 Memcached nodes adding a 5th, roughly how many keys move under ideal balanced consistent hashing?
9. How many **physical copies** of the logical dataset sit in one primary + one replica; why not add them into logical capacity?
10. If one hot key drives 50% of Redis QPS, why won't adding primaries or Memcached nodes split its load?
11. For read-your-writes post-DB commit, what mechanism is required regardless of cache choice?
12. What are the three most critical fault tests before finalizing the architecture?

### Suggested Answers

**1. Dataset:**

\[
M=300{,}000\times2\text{ KiB}
=600{,}000\text{ KiB}
\approx585.94\text{ MiB}
\approx0.572\text{ GiB}
\]

**2. Local Caffeine copies:**

\[
40{,}000\times2\text{ KiB}\approx78.125\text{ MiB/JVM}
\]

\[
12\times78.125\approx937.5\text{ MiB}
\]

This is serialized-equivalent payload only, not actual JVM heap footprint.

**3. L2 QPS:**

\[
24{,}000\times(1-0.75)=6{,}000/s
\]

**4. DB refill QPS:**

\[
6{,}000\times(1-0.90)=600/s
\]

**5. Payload traffic if all 6,000 L2 lookups transferred 2 KiB values:**

\[
6{,}000\times2\text{ KiB}\approx11.72\text{ MiB/s}
\]

Actually only L2 **hits** transfer full values; at 90% hit rate, hit payload is ~`5,400×2 KiB ≈ 10.55 MiB/s`, plus misses/headers/retries. Accurate answers separate demand from byte transfer.

**6. Need Cluster?** Logical dataset is ~0.572 GiB, well below 8 GiB. **Insufficient evidence** from RAM alone; benchmark CPU/QPS/network/HA. Managed standalone/HA Redis may easily suffice.

**7. Redis outage:** ~6,000 L1 misses/s, exceeding the 1,000/s extra DB budget. Needs L1 stale policies, origin bulkheads, load shedding, or alternate fallbacks.

**8. Memcached remap:** under balanced consistent hashing, adding a 5th node moves roughly 1/5 of the keyspace (~60,000 keys ideally). Cold misses must be budgeted.

**9. HA replication:** two physical copies of one logical dataset. Physical RAM scales with overhead/headroom, while logical capacity stays unchanged.

**10. Hot key:** one key normally has one owner. Moving owners never splits one hot key across multiple owners. Use local L1, valid read replicas, CDN, or redesign.

**11. Consistency:** origin-issued revisions/generations, post-commit invalidation/outbox, read-path `minRevision`, or origin-authoritative checks. TTLs and shared caches alone never suffice.

**12. Tests:** cache outage + bounded DB fallback; origin update/invalidation/loader races; scale-out/remapping/resharding measuring latency and consistency. Replica lag/failovers, hot-key bursts, and warm-ups are strong additions.

## 47. Architecture Evaluation and Selection Runbook

### Preflight

1. Document data types, access patterns, hot sets, and origin stores.
2. Specify p95/p99, freshness, availability, and error-handling SLOs.
3. Measure JVM memory duplication and shared L2 viability.
4. Measure existing Redis/Memcached/Caffeine metrics rather than guessing from external benchmarks.
5. List Redis-only features and Memcached item/TTL constraints.
6. Separate HA requirements from capacity-scaling sharding needs.
7. Budget fleet RAM/CPU/network/replication and DB miss rates.

### Canary and Benchmark

1. Match production key distributions, payloads, and concurrency.
2. Compare local-only, Redis standalone/HA, Redis Cluster, and Memcached.
3. Measure conditional L1/L2 hits, origin loads, byte transfer, and p99.
4. Test cache errors, reconnects, node loss, and resharding/remapping.
5. Verify source revisions/stale-served alongside raw throughput.
6. Confirm security/tenant/key scoping and TLS/ACL setups.

### Go / No-Go

Approve an option only if:

- Mandatory correctness/freshness/security constraints hold.
- p95/p99 meets SLO under peak and failure tests.
- Origin DB stays within load budgets during cache outages.
- Memory/CPU/network headroom covers growth and failovers.
- Runbooks/monitoring/ownership exist for the chosen topology.
- Total cost and migration risks are explicitly justified.

### Post-Deployment

Monitor per-tier hit rates, DB QPS, stale age, memory/evictions, Redis hot slots, Memcached remapping, client retries, p99, and incidents. Reassess whenever workloads shift; never treat cache architecture as permanent.

## 48. Anti-Patterns: Signs of Over-Engineering or Under-Provisioning

| Anti-Pattern | Problem | Better Approach |
| --- | --- | --- |
| "We have 5 pods, so we must use Redis Cluster" | Pod count never proves sharding need | Measure shared working set, QPS, and memory |
| "Adding a Redis replica adds logical capacity" | Replicas duplicate datasets | Add primaries/reshard when capacity runs out |
| "Local-only Caffeine is always fastest, need nothing else" | Multi-JVM duplication and invalidation gaps | Evaluate shared L2 / versioning mechanisms |
| "Memcached clusters auto-failover data" | Client-side routing provides no replication | Plan node-loss cache refills |
| "Redis Cluster fixes DB consistency" | Origin updates still race; outboxes lag | Enforce revisions/fencing/invalidation |
| "31-day Memcached TTL acts like relative TTL" | Can parse as absolute Unix timestamp | Test expiration semantics |
| "More pooled connections always raise throughput" | More sockets still hit server bottlenecks | Benchmark client/server with backpressure |
| "Adding shards splits a single hot key" | Keys map to one slot owner | Use L1, valid read replicas, or redesign |
| "99% Caffeine hit means data is accurate" | Can still be stale or cross-tenant | Track revision/stale-served metrics |
| "Measuring only Redis GET latency" | Misses API/DB/network/GC/failovers | Measure end-to-end |
| "CompositeCacheManager auto-cascades L1→L2" | Merely delegates providers by cache name | Build a custom coordinator/adapter |
| "Redis timeout = cache miss" | Turns outages into DB avalanches | Separate MISS/ERROR, bound fallbacks |
| "No runbook needed since caches can just flush" | Global flushes cause stampedes | Use controlled invalidation/warm-up |
| "HA replica ACK means commits never vanish" | Async Redis replication drops tail writes | Keep source of truth and repair paths |
| "Crank up TTLs to fix misses, ignoring staleness" | Breaks freshness contracts | Combine TTLs + invalidation/versions |
| "Swapping Redis for Memcached breaks no code" | Structures, protocols, TTLs, routing differ | Feature inventory + canary testing |

## 49. Final Acceptance Checklist

- [ ] Clearly separated in-JVM caches, shared Redis/Memcached, and Redis Cluster.
- [ ] Never confused primary–replica Redis HA with sharded Redis Cluster.
- [ ] Identified sources of truth and freshness contracts for every key group.
- [ ] Measured hot sets, p50/p95/p99 key sizes, and L1 copies across replicas.
- [ ] Budgeted Caffeine heap/GC alongside remote cache RTT/CPU.
- [ ] Included tenant/locale/schema versions inside keys.
- [ ] Protected against mutable cached objects causing cross-request races.
- [ ] Enforced per-key single-flight and global origin load budgets.
- [ ] Tuned TTL/eviction/admission to actual hotness.
- [ ] Accounted for Redis/Memcached losing entries on outages/restarts.
- [ ] Verified Memcached `exptime`, item sizes, and slab memory per config.
- [ ] Audited required Redis data structures.
- [ ] Evaluated Redis Cluster multi-key/hash-slot/hot-key limits.
- [ ] Cluster-aware clients handle MOVED/ASK/topology refreshes when using Cluster.
- [ ] Memcached clients share identical hash mappings across multi-node pools.
- [ ] Planned node additions/removals, reshards/remaps, and cold-cache warm-ups.
- [ ] Implemented post-commit invalidation or versioned generations for mutable data.
- [ ] Enforced `minRevision`/read-your-writes where business rules demand.
- [ ] Prevented L1 and L2 from resetting stale entry TTLs against contracts.
- [ ] Handled Redis/Memcached timeouts with dedicated fallback policies instead of MISS.
- [ ] Tested Redis failover, replica lag, and Memcached node loss per chosen design.
- [ ] Tested bulk invalidation and stale loaders completing post-DB commit.
- [ ] Monitored conditional L1/L2 hit metrics and origin DB QPS.
- [ ] Tracked end-to-end p95/p99, stale-served, and cost metrics.
- [ ] Budgeted replication physical RAM, buffers, headroom, and network transfer.
- [ ] Never adopted Cluster solely for "distributed" appeal; confirmed real sharding bottlenecks.
- [ ] Documented decisions with numbers, assumptions, and rollback/runbooks.

## Conclusion

**Local Caffeine, Redis, and Memcached solve different caching problems; no single tool fits every system.** Caffeine shines for hot sets and avoiding network hops inside each JVM; standalone/HA Redis fits shared caches needing rich keyspace features; Redis Cluster makes sense when datasets/loads outgrow one primary; Memcached fits simple, ephemeral shared key–value caching tolerant of key loss on node changes.

In DATA_CACHING, base decisions on **real workloads, source-freshness contracts, memory/network/CPU budgets, failure behaviors, operational costs, and end-to-end benchmarks**. Often the sweet spot is **a small Caffeine L1 + right-sized shared L2**, backed by clear keys/revisions, post-commit invalidation, and origin load budgets. Add Redis Cluster only when measured sharding gains outweigh topology, multi-key constraints, resharding, and ops costs—and pick Memcached only when ephemeral limits, TTLs, item sizes, and client-side routing align with business requirements.
