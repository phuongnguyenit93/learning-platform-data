# Distinguishing Data Sharding from Data Replication

> **Chapter:** Distributed Caching  
> **Module:** `DATA_CACHING`

## 1. Does a multi-node Redis cluster automatically hold more data AND never lose data?

An e-commerce application uses Redis to reduce product read latency. As the product catalog grows, the current Redis runs out of memory. The operations team proposes adding three machines and putting an identical copy of Redis on each. Some expect total cache capacity to triple; others expect every copy to serve reads interchangeably if one machine fails.

**These two expectations correspond to two different mechanisms:**

- **Data sharding (partitioning):** splits the keyspace into multiple parts; each shard is responsible for a portion of the data. The primary goal is **scaling capacity and distributing load**.
- **Data replication:** keeps multiple copies of a dataset/shard. The primary goal is **improving resilience and availability**, and sometimes scaling read capacity if the architecture allows replica reads.

If all three machines hold the **entire** cache, *unique* key capacity does not triple. If the three machines hold three different parts without replicas, total capacity grows, but losing one machine loses access to that machine's portion of data until it recovers or reloads.

A cluster can use **both sharding and replication**: divide keys into shards, then replicate each shard. This is the foundation for understanding Redis Cluster, distributed cache layers, and how they interact with Caffeine, Spring Cache, cache keys, TTL, eviction, invalidation, and cache stampede protection.

In the **DATA_CACHING** module, the problem is not just being faster. The design must also control **correctness, freshness, origin load, and memory budgets** when a shard overloads, a replica lags, or a failover occurs.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish sharding and replication by **key placement, capacity, throughput, fault tolerance, and consistency**.
2. Diagram a cluster using sharding only, replication only, and both combined.
3. Estimate unique data capacity, physical RAM capacity, and cost by shard/replica count.
4. Explain key distribution, hash slots, shard migration, hot keys, hot shards, and load skew.
5. Recognize how Redis Cluster differs from the Redis primary–replica/Sentinel model, and the limits of asynchronous replicas.
6. Design read/write paths with TTL, invalidation, version guards, and miss control when combining L1 Caffeine and L2 Redis.
7. Test shard failures, replica failures, failovers, rebalances, and latency with appropriate metrics.

## 2. Key terms to distinguish

| Term | Meaning in cache systems | Do not confuse with |
| --- | --- | --- |
| **Key** | Identifier of a cache entry, e.g., `catalog:product:P42` | Database ID alone may not be a complete cache key |
| **Shard/partition** | Subset of the keyspace assigned to a group of nodes | A full copy of the entire keyspace |
| **Primary/leader** | Node taking the main write role for a shard under a specific protocol | The authoritative business data source, the database |
| **Replica/follower** | Node holding a copy of the corresponding primary/shard's data | Another shard holding different keys |
| **Replication factor** | Desired number of copies of **each shard**, usually including the primary | Number of shards |
| **Routing/placement** | Rule determining which shard owns a key | Choosing which replica to read from |
| **Rebalance/resharding** | Moving ownership or keys between shards/nodes | Copying data into a replica in the usual sense |
| **Failover** | Switching the serving role when a primary fails | Guaranteeing zero lost writes or zero downtime |

**Sharding and replication are two independent architectural axes.** You can increase one without increasing the other, though the benefits and costs will differ.

## 3. Sharding: each shard holds a subset of keys

Suppose there are nine product keys and three shards:

```text
Entire keyspace:
P01 P02 P03 P04 P05 P06 P07 P08 P09

Shard A: P01 P04 P07
Shard B: P02 P05 P08
Shard C: P03 P06 P09
```

This is an **illustrative distribution**, not the order Redis automatically uses. Under a deterministic routing rule, the same key must map to the exact shard that owns it. When a user requests `P05`, the client/gateway must locate shard B instead of querying one of the three nodes at random.

```mermaid
flowchart TD
    R[Request by cache key] --> M[Routing function / slot table]
    M --> A[Shard A: P01, P04, P07]
    M --> B[Shard B: P02, P05, P08]
    M --> C[Shard C: P03, P06, P09]
    A --> SA[(Memory A)]
    B --> SB[(Memory B)]
    C --> SC[(Memory C)]
```

### 3.1. Benefits of sharding

- **Increases unique keyspace capacity:** three shards can hold different keys instead of each node holding the entire dataset.
- **Distributes requests:** if keys and traffic are reasonably balanced, each shard handles a portion of operations.
- **Horizontal scaling:** adding shards can increase capacity and throughput within the limits of network, routing, and load balance.
- **Partial resource isolation:** if shard A experiences memory pressure, keys on B and C can keep serving; however, an application that still depends on A will be affected.

### 3.2. In return, what does sharding increase?

- Requires key-based **routing** and managing shard-ownership metadata.
- Rebalancing when adding/removing shards can cause misses, key transfers, and higher network load.
- A request needing multiple keys across multiple shards must make multiple operations/round trips or handle multi-key constraints.
- A **hot key** or **hot shard** can overload even while the cluster overall still has spare CPU/RAM.
- If a shard has no replica, losing a node can lose the cache for that entire portion of keys, causing increased database load when reloading.

**Sharding does not mean data is replicated.** Three shards holding three different parts are still three separate points of risk if there is no redundancy or adequate reload capability.

## 4. Replication: one shard has multiple copies

Suppose the dataset has a single partition `P01...P09`; with one primary and two replicas:

```text
Primary:   P01 P02 P03 P04 P05 P06 P07 P08 P09
Replica 1: P01 P02 P03 P04 P05 P06 P07 P08 P09
Replica 2: P01 P02 P03 P04 P05 P06 P07 P08 P09
```

Three nodes hold **three copies of the same keyspace**. Total RAM allocated to copies nearly triples (excluding other overhead), but the number of **unique keys** that can be held does not increase accordingly.

```mermaid
flowchart LR
    W[Application writes] --> P[(Primary: dataset X)]
    P -->|Propagate changes| R1[(Replica 1: copy X)]
    P -->|Propagate changes| R2[(Replica 2: copy X)]
    C[Application reads] --> P
```

The diagram shows the **read path through the primary** for simplicity. Some systems allow replica reads to distribute read load, but must accept/guard against synchronization lag per contract.

### 4.1. What does replication provide?

- **Redundancy:** an eligible replica can be promoted if the primary fails, according to the system's failover policy.
- **Service continuity:** avoids reloading the entire shard from scratch when an eligible copy remains.
- **Read scaling potential:** if the architecture routes reads to replicas and the contract allows it, read load can be shared.
- **Certain backup/recovery support:** replication provides a live running copy; however, it **does not replace independent backups or a durable data source**.

### 4.2. What does replication NOT automatically guarantee?

- Does not increase **unique key** capacity if every node holds the same set.
- Does not automatically make all replicas immediately see writes just acknowledged by the primary.
- Does not guarantee that every write ACKed on the primary reached a replica before the primary failed.
- Does not protect against accidental key deletion: valid or erroneous deletions can be replicated by the protocol.
- Does not guarantee zero disruption during failover; clients must discover the new topology and retry within deadlines.

For a cache, losing some keys may be acceptable if the database still holds the source data. However, **being reloadable does not mean reload cost is small**: cold misses can trigger a cache stampede and overload the source.

## 5. Comparison table: when do you need sharding vs. replication?

| Criterion | Sharding | Replication |
| --- | --- | --- |
| Storage rule | Different keys are divided across shards | Same keys/dataset held in multiple copies |
| Primary goal | Scale unique keyspace, split load | Availability, recovery, optional read scaling |
| Increases unique data capacity? | **Yes**, when adding shards and load balances | **Does not automatically increase**, if only copying the same dataset |
| Physical RAM | Splits data across multiple nodes | Consumes extra RAM for each copy |
| Read routing | Pick shard owning key | Pick primary/replica of shard per freshness policy |
| Write routing | Goes to shard owning key | Written to primary/per protocol, propagated to replicas |
| Hot key | Still concentrated on the key's shard | Can spread read load if replica-reads allowed; still has limits |
| Node failure | Loses access to keys on failed shard if no redundancy | Can failover to eligible replica |
| Consistency risks | Shard moves, stale routes, multi-tier caches | Replication lag, failover, un-replicated writes |
| Complexity | Routing, resharding, key/traffic balance | Copy sync, election/failover, replica-read policy |

Neither option is "better" in every situation. Large systems usually need **sharding for sufficient capacity** and **replication per shard for redundancy**.

## 6. Combining both: every shard has a replica

Suppose a system has three shards A, B, C. Each shard has one primary and one replica:

```mermaid
flowchart TB
    APP[Routing-aware cache client] --> PA[(Primary A: keys group A)]
    APP --> PB[(Primary B: keys group B)]
    APP --> PC[(Primary C: keys group C)]
    PA -->|Replication| RA[(Replica A)]
    PB -->|Replication| RB[(Replica B)]
    PC -->|Replication| RC[(Replica C)]
```

**Total: three distinct data partitions, two copies per partition, six data-storing nodes.**

No single replica needs to hold **all three shards** in this diagram. Replica A replicates shard A, replica B replicates shard B, and likewise for C. When primary B fails, replica B can be elected as the new primary per the failover mechanism; shards A and C remain separate partitions.

### 6.1. Basic capacity formulas

Let:

- `D`: total logical size of the **unique dataset** to cache.
- `S`: number of primary shards holding distinct data.
- `R`: number of copies per shard, **including the primary**; e.g., one primary + one replica gives `R = 2`.
- `H`: overhead multiplier beyond payload (key metadata, allocator, encoding, etc.).
- `u`: target memory budget utilization ratio for data by design, leaving `1-u` as headroom.

Assuming roughly balanced load:

```text
Average unique data per shard ≈ D / S

Data-storing nodes, when each copy sits on one node ≈ S × R

Cluster-wide replicated payload size ≈ D × R

Average RAM budget per node holding one shard copy
    ≈ (D / S) × H / u
```

This is an **initial sizing model**, not the exact distribution formula of Redis Cluster. It excludes key skew, replication buffers, snapshots/AOF, client buffers, failover headroom, OS, and co-locating multiple shards on one node.

### 6.2. Memory calculation example: 240 GiB of unique data

Suppose:

1. There are **240 GiB** of payload and key structures to store by initial estimate.
2. Split evenly into **3 primary shards** ⇒ 80 GiB of unique dataset per shard.
3. Each shard has **1 replica** ⇒ replication factor `R = 2`, 6 nodes total.
4. Estimated overhead multiplier is **1.30** over the chosen baseline payload.
5. Only use **80%** of each node's target RAM budget, reserving 20% headroom in the model.

```text
Logical size per shard = 240 / 3 = 80 GiB

Need including overhead per shard copy
    = 80 × 1.30 = 104 GiB

Average budget per node
    = 104 / 0.80 = 130 GiB

6 nodes × 130 GiB = 780 GiB cluster-wide memory budget

Unique payload:                240 GiB
Payload including 1 replica:   480 GiB
Budget after overhead/headroom: approx. 780 GiB
```

This example **does not mean Redis needs exactly 780 GiB** in every deployment. The factors are hypothetical; memory for OS, persistence, allocator, Redis replication buffers, client connections, workload, and replica failover must be measured/sized specifically. Key takeaway: **increasing replicas from 1 to 2 copies increases replica storage cost, but does not double the number of unique keys that can be cached**.

### 6.3. With two replicas per shard

If we keep `D=240 GiB` and `S=3` but place one primary + two replicas per shard, `R=3`. Theoretically, cluster-wide payload becomes `240 × 3 = 720 GiB`, excluding overhead. More copies increase redundancy across placement/failure domains, **not turning the unique dataset into 720 GiB**.

## 7. Distributing keys across shards: routing matters more than machine count

A common mechanism is hashing the cache key to assign it to a position/shard:

```text
shard = hash(canonicalCacheKey) % shardCount
```

The modulo formula is only a **simple example**, not how Redis Cluster routes. It has a problem when scaling from 3 to 4 shards: many keys change location, which can cause mass misses or require massive data migration.

### 7.1. Consistent hashing and virtual nodes

**Consistent hashing** places both keys and nodes onto a hash ring. When adding/removing nodes, usually only a fraction of keys change owners rather than the majority of keys as with simple modulo. Using **virtual nodes** can help distribute load more evenly when node sizes/loads differ.

Systems may also use **rendezvous hashing**, fixed partition tables, or region/tenant-based strategies. No hash algorithm automatically guarantees balanced **QPS**: an even distribution of keys does not necessarily mean an even distribution of reads.

### 7.2. Redis Cluster and hash slots

Redis Cluster uses **16,384 hash slots**; each key is assigned to a slot, and each slot is owned by a primary shard. Adding/removing primaries typically involves **migrating slots and associated data** between nodes.

```text
cache key → hash slot (0..16383) → primary owning the slot
                                        └→ primary's replica
```

In a Redis Cluster test environment, you can inspect:

```redis
CLUSTER KEYSLOT catalog:product:P42
CLUSTER KEYSLOT catalog:product:P99
CLUSTER SLOTS
```

`CLUSTER KEYSLOT` shows the slot of a key; `CLUSTER SLOTS` reflects the slot mapping as seen by the queried node. To observe true state, clients must also handle topology changes; output from one node at a single point in time is not an immutable table.

### 7.3. Clients must route by slot

When a request is sent to a node that does not own the slot, Redis Cluster can reply **`MOVED`**; during slot migration there is also **`ASK`**. Cluster-aware clients typically update/adjust routing and resend per the protocol.

A client that only knows "Redis host:6379" without **understanding cluster**, or a proxy that does not support these redirects, can error when shards change. Verify cluster-aware client/connection factories, deadline-bounded retries, and topology refresh in your actual architecture.

### 7.4. Hash tags: placing multiple keys in the same slot

Redis Cluster allows using the substring inside curly braces `{...}` as a hash tag. Keys with the **same valid tag substring** map to the same hash slot:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart77}:items
CLUSTER KEYSLOT cart:{tenantA:cart77}:total
```

This is useful for certain multi-key operations requiring the same slot, but **you should not use one shared hash tag for all products or an entire large tenant**, because that can funnel all those keys into one slot and create a hot shard. Do not assume hash tags automatically make multi-key operations across slots atomic; verify whether specific commands/scripts/transactions require the same slot.

## 8. How do Redis primary–replica, Sentinel, and Cluster differ?

| Architecture | How data is stored | Primary purpose | Automatically shards keyspace? |
| --- | --- | --- | --- |
| Single standalone Redis | One node holds entire keyspace | Simplicity, small cache | No |
| Redis primary + replicas | Replicas hold copies of the primary's dataset | Redundancy, optional replica-read | **No** |
| Redis with Sentinel | Sentinel monitors/coordinates failure detection and failover for primary–replica topology | Automates failover and discovery | **No** |
| Redis Cluster | Multiple primaries own hash slots, usually each primary has replicas | Sharding + configurable failover | **Yes** |

Sentinel is not a form of sharding. It assists with monitoring, electing/switching primaries, and guiding clients to the new primary; instances within **a primary–replica group** remain copies of the same dataset.

Redis Cluster both distributes slots across multiple primaries and can use replicas per primary for failure recovery. Still, **without a replica for a shard**, that shard has no standby copy to promote if its primary is lost.

### 8.1. Redis replication is normally asynchronous

In the Redis primary–replica model, changes from the primary are propagated to replicas **without being a synchronous commit transaction across both by default**. For example:

```text
T0  Client SET cache:P42=v8 on primary
T1  Primary ACKs to client
T2  Primary fails before replica receives v8
T3  Replica holding only v7 is promoted to primary
T4  Client reads again and may see v7 or a miss
```

For a cache, the system can **reload from the authoritative database** when a mismatch is detected. However, do not assume "received a Redis write ACK" means the data is durably stored on all replicas or satisfies linearizability.

If configuration allows reading from replicas, consider **replica lag**, source version, and freshness limits. Policies that wait for replica acknowledgments or persistence can improve certain cases, but should not be interpreted as "zero data loss" without proving the entire fault model.

### 8.2. Replication is not a backup

If the application accidentally runs a broad invalidation or deletes a namespace, that operation can be replicated to replicas. If a data bug originates from a writer, multiple copies can contain **the same wrong value**.

The underlying database, proper snapshots/backups, and recovery procedures must still be designed according to data criticality. A cache is usually a rebuildable layer, yet the rebuild source may not withstand all cold misses arriving at once.

## 9. Capacity, eviction, and TTL across shards

### 9.1. Whichever shard fills up is the one affected

In Redis Cluster, `maxmemory` limits and associated eviction policies operate at the **Redis instance/node** scope, not by perfectly pooling a cluster-wide budget. If shard A fills up due to hot keys or big keys, A may evict heavily while B and C still have spare RAM.

```text
Shard A: 95% of budget → evictions rise → A hit rate drops
Shard B: 55% of budget → headroom remaining
Shard C: 40% of budget → headroom remaining
```

Cluster-wide spare RAM **does not mean keys on A can automatically use B's RAM**. You must adjust slot placement, key design, quota/admission, or add capacity in the right place, while checking the impact of rebalancing.

### 9.2. TTL is not a per-shard quota

TTL can bound entry lifetimes and curb stale data accumulation, but it does not guarantee balanced distribution. If one shard creates 100,000 new keys in a minute, it can still fill up before TTL expires.

A key with a one-hour TTL can still be evicted early; a key without TTL can be evicted if the policy allows. If using a `volatile-*` Redis policy, keys without an expiry may not be eviction candidates; check `maxmemory-policy` alongside TTL distributions.

### 9.3. Replicas also consume memory

Replicating a shard holds an additional copy of that dataset. A replica is not a place to store different keys from the primary to "expand" capacity; it needs sufficient resources to hold and sync **its shard's copy**, handle catch-up, or be promoted.

Do not take only the primary's `used_memory` and report it as the whole cluster's cost. Monitor memory/RSS, fragmentation, buffers, persistence, network, and resources on replicas as well, especially during rebuilds or failovers.

## 10. Hot keys and hot shards: adding shards may not reduce load

A **hot key** can receive a disproportionate share of reads:

```text
Total traffic: 900 RPS
P42 alone: 600 RPS
Remaining 300 RPS split evenly across three shards

Shard owning P42 ≈ 600 + 100 = 700 RPS
Other two shards ≈ 100 RPS each
```

Three shards, yet **they do not split load into 300/300/300 RPS**. Key hashing distributes **identifiers**, not individual requests for a single key across shards. Even if you keep adding shards, the hot key remains concentrated on one shard under standard routing.

### 10.1. Mitigations for hot keys

- **Caffeine L1** in each JVM can cut Redis round-trips for hot keys, though it increases local memory copies and requires invalidation control.
- **Read replicas**, if enabled and permitted by the freshness contract, can offload some reads; replication lag must be tolerated or controlled.
- **Controlled prewarming and refresh**, avoiding simultaneous misses when TTL expires.
- **Per-key single-flight** reduces duplicate origin loads when a hot key misses; across multiple JVMs, appropriate coordination may be needed if the origin handles load poorly.
- **Rate limits/bulkheads** prevent one key or client group from exhausting the connection pool.
- Review payload size, cache key cardinality, request patterns, and per-node hotness before deciding to reshard.

### 10.2. Hot shards caused by poor placement

Not all load skew comes from a single key. Many hot keys may happen to land on the same shard, a large tenant might share a hash tag, or one group's values may be unusually large.

How to investigate:

1. Observe QPS, latency, CPU, and memory **per shard**.
2. Separate read/write rates, key cardinality, and key size distributions.
3. Inspect slot ownership, hash tags, and top keys using safe sampling.
4. Classify hot key, hot slot, and memory skew; each has a different remediation.
5. If rebalancing is needed, check effects on network, cache misses, and Redis client routing.

## 11. Invalidation and consistency with sharding + replication

The application write path typically looks like:

```text
Write API → Database COMMIT → cache key invalidation
                                  ↓
                      Primary of the shard owning the key
                                  ↓
                        Replicas of that shard
                                  ↓
                     Per-JVM Caffeine L1s (if present)
```

The diagram does not mean invalidation from the Redis primary **automatically propagates to Caffeine L1**. Delivering invalidations to L1 is the responsibility of the application or separate infrastructure.

### 11.1. Two different kinds of lag

- **Origin invalidation lag:** DB commits first; the event/`DEL` may reach Redis later.
- **Replication lag:** Redis primary received `DEL`/`SET`; replicas may not apply it immediately.

If a client reads from a lagging replica, it can still see the old version even after the primary was invalidated. If a client hits a stale Caffeine L1, it **does not query Redis**, so even if Redis replicas are fully caught up, it can still return stale data.

### 11.2. Race between loader and invalidation

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant W as Write service
    participant P as Primary shard
    participant R as Replica
    A->>DB: Load P42 v7 (slow)
    W->>DB: Update P42 v8, COMMIT
    W->>P: DEL cache:P42
    P-->>W: Deleted on primary
    P-->>R: Replicate change (may lag)
    A->>P: Late SET cache:P42=v7 arrives
    Note over P: v7 may reappear without a version guard
```

Sharding/replication **does not solve** this race. You must design invalidation, version/generation, tombstones on delete, or authoritative source reads for sensitive data.

### 11.3. Stale reads can still happen after failover

If a replica is promoted without having received the latest update, the cache may hold an old value or miss the key. For descriptive data allowing eventual consistency, this may be temporarily acceptable; for checkout prices, inventory, and sensitive permissions, **do not rely on Redis cache** for decisions if the contract demands strong freshness/accuracy.

**Storing a version in the cached value helps comparison**, but if the source version is read from a cache tier that is also stale, adding a version field does not create strong consistency. Authoritative read conditions must be clearly defined.

## 12. Cache-aside, read-through, and multi-tier caching

### 12.1. Shard routing lives at the data layer, not the loader

In cache-aside:

```text
Client request
  → cacheClient.get(key)
      → route to shard owner
      → hit: return cache
      → miss: application loads database
                then cacheClient.put(key, value, TTL)
```

In a read-through/loader abstraction, the source-loading step is encapsulated differently, yet **it must still route the key to the right shard** and handle misses/error states. The name "read-through" does not mean Redis automatically knows how to call a repository if the application only uses Redis GET/SET.

### 12.2. L1 Caffeine does not become a Redis replica

Suppose four JVMs each maintain a local cache:

```text
Request
   ↓
L1: Caffeine on the serving JVM
   ↓ miss
L2: Redis Cluster (routed by hash slot)
   ↓ miss
Authoritative data source
```

The Caffeine L1 caches may **happen to hold the same hot key**, but they are **independent caches populated on demand by requests**, not managed replicas with a replication log, ordered application, failover, and synchronization semantics like Redis replication.

Differences:

| Property | Caffeine L1 per JVM | Redis replica of a shard |
| --- | --- | --- |
| Keyset | Depends on traffic hitting each JVM | Copy of the primary shard's keyset via replication |
| Updates | Application loader/invalidation | Follows replication stream from Redis primary |
| Restart | Local cache lost and must warm up again | Has reconnect/resync/recovery mechanisms per config |
| Helps Redis failover? | Can serve some local hits if contract allows | Can be promoted to replace primary per topology |
| Freshness guarantees | Depends on TTL, version, and L1 events | Depends on replication lag and read policy |

Do not say "four Caffeine JVMs replicate Redis four times" in the formal replica sense. And do not sum L1 RAM to calculate Redis Cluster capacity.

### 12.3. Origin reads in a two-tier model

Suppose there are 1,000 requests:

```text
L1 hits 70% of requests              → 700 requests served in JVM
L1 misses                          → 300 requests go to Redis Cluster
L2 hits 80% of those 300 requests  → 240 requests served from Redis
L2 misses                          → 60 requests read the source

Origin miss rate = 60 / 1,000 = 6%
```

The 80% L2 hit rate has a denominator of **300 L2 accesses**, not 1,000 end-to-end requests. When Redis Cluster fails, the origin can suddenly receive far more than 60 requests if L1 caches lack the corresponding keys. Fallbacks, timeouts, and rate limits must be planned around **actual request paths**, not a single cluster-wide hit ratio.

## 13. Spring Cache in a distributed Redis cluster

Spring's `@Cacheable` describes **cache usage semantics at the application level**. It does not decide how many shards/replicas are needed or turn a local cache into a coordinated Redis replica.

Example:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public ProductView find(String productId) {
        return repository.loadView(productId);
    }
}
```

In this example, `ProductView` and `ProductRepository` are application types. Spring needs `@EnableCaching` and a properly configured `CacheManager`. If using Redis Cluster, the connection factory/client must understand topology and slot routing; if using Caffeine, data lives in the JVM.

### 13.1. Sketch of Redis Cluster configuration with Spring Data Redis

```java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisClusterConfiguration cluster =
            new RedisClusterConfiguration(List.of(
                "redis-node-a:6379",
                "redis-node-b:6379",
                "redis-node-c:6379"
            ));
        return new LettuceConnectionFactory(cluster);
    }

    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));
        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

This is an **illustrative snippet**, requiring proper imports, dependencies, authentication/TLS settings, topology, and Spring Data Redis version. The node list is an **initial seed list** to discover the cluster, not a claim that only those three addresses will always be the three valid shards; topology and replicas can change. A 5-minute TTL is also just a business assumption, not a standard setting for every cache.

Key point: `@Cacheable` and `RedisCacheManager` provide the cache read/write abstraction. **Sharding/replication capabilities live in the Redis topology and cluster-aware client**. Do not infer from the cache name `products` that Spring will create a separate shard or replication factor.

### 13.2. Limits to verify

- `@Cacheable(sync = true)` asks the provider to coalesce computation if supported, **without guaranteeing a single loader across all JVMs**.
- Calling a `@Cacheable` method from within the same bean under Spring proxy mode usually bypasses caching interception.
- `@CacheEvict` deletes the entry in the invoked CacheManager; it does not by default broadcast invalidation to Caffeine L1s in other JVMs.
- Default cache manager TTL/serialization does not ensure values carry a version suitable for read-after-write.
- Multi-key operations, batches, or Lua scripts on Redis Cluster must verify **same-slot** constraints and client/provider semantics.

## 14. Rebalancing: when shards change owners

When adding a Redis primary, the cluster needs to redistribute some hash slots to the new node. That is **changing where keys are placed**, which differs from creating an additional replica for an existing shard.

```mermaid
flowchart LR
    A[Before: Slots split across Primary A, B] --> M[Migrate subset of slots and keys]
    M --> C[After: Slots split across Primary A, B, C]
    C --> D[Clients update routing]
    D --> E[Monitor misses, latency, source load]
```

### 14.1. Risks during resharding

- **Client redirects:** stale topology causes `MOVED`/`ASK`, adding latency if clients handle them poorly.
- **Network and CPU:** moving many keys/slots consumes resources on both source and destination nodes.
- **Hot slots:** do not move all heavy slots onto one node merely to equalize slot counts.
- **Eviction:** a target node lacking headroom can lose cache entries during balancing.
- **Cache misses:** the application may experience transient misses/errors, leading to concurrent DB loads.
- **Write ordering:** clients, workers, and invalidation systems must adapt as owners change; do not bypass routing to write to the old node.

### 14.2. Resharding does not logically duplicate data

During migration, intermediate states/copies may exist to transfer data, but the end goal of sharding is that **each key belongs to the shard owning its slot** along with its configured replicas. Do not count data temporarily in transit as a "new logical dataset" or treat it as a backup strategy.

### 14.3. Safe rollout runbook

1. Inspect memory, slot distribution, hot keys, replica health, and DB origin before changing topology.
2. Ensure cluster clients handle redirects, topology refreshes, and bounded timeouts.
3. Run on a small batch of slots first; measure latency, Redis CPU/network, replication lag, and cache misses.
4. Throttle migration speed to avoid competing for resources with live requests.
5. Monitor origin QPS, p95/p99, and concurrent loader spikes.
6. Have a pause/rollback plan for the stages the tooling supports; do not assume every slot transfer is instantly reversible.
7. Once stable, verify ownership/replica placement and remove obsolete static route configurations.

## 15. Failure testing: primaries, replicas, and cache clients

A design with replicas is only useful if **failover actually works** and requests handle transition states per contract.

### 15.1. A shard primary fails

Scenario: shard B has primary B1 and replica B2. B1 loses connectivity. The cluster can promote B2 if eligible and quorum/failover conditions are met.

The application must:

- Detect failures and refresh topology routing.
- Perform bounded retries, avoiding retry storms on requests for the same key.
- Handle missing or stale keys after failover; do not assume synchronous replicas.
- Protect the database against a miss wave if many keys are lost.
- Return an appropriate error if no read path guarantees correctness for sensitive endpoints.

### 15.2. A replica fails while the primary remains up

When B2 fails, B1 can keep serving if cluster config and state allow. However, **fault tolerance is reduced** because shard B no longer has a standby copy for a subsequent failure. Dashboards must alert on replica lag/replication link down and healthy replica counts, not just check that the API still returns 200.

### 15.3. The cluster loses multiple nodes in the same fault domain

If shard B's primary and replica reside in the same failure domain, a power/rack/zone outage can take out **both**. Replication factor 2 only helps availability if placement genuinely spreads risk and quorum/failover conditions are met.

Do not say "two replicas mean surviving any two node failures" without checking **which shard the nodes belong to, their fault domains, and primary election conditions**.

## 16. Architecture selection table by requirement

| Requirement | Potentially suitable architecture | Why | Risks to measure |
| --- | --- | --- | --- |
| Small cache, reloadable, short downtime acceptable | Single Redis or local Caffeine | Few components, simple | Cold start, single point of failure, capacity limits |
| Moderate single dataset, needs auto-failover | Redis primary–replica with Sentinel or equivalent | Has copies and primary switchover management | Replication lag, failover duration |
| Keyspace exceeds one node's RAM | Multi-primary Redis Cluster | Splits keys/slots to scale capacity | Routing, hot shards, rebalancing |
| Large keyspace needing per-part redundancy | Redis Cluster + replica per primary | Combines capacity and failover | RAM/network cost, replica lag |
| Very hot reads across many JVMs | Caffeine L1 + Redis L2 as appropriate | Cuts network hits to Redis | L1 invalidation, per-JVM footprint |
| Most requests hit one hot key | L1/read replica/refresh/coalescing per policy | Sharding does not split one key | Freshness, origin burst on miss |
| Read-after-write guarantee for critical business decisions | Read/write authoritative source, version-guarded cache or bypass | Eventual replicas are not enough for decisions | Origin load, timeout, latency |

Choose based on **required outcomes** (capacity, availability, latency, freshness) rather than starting with "we need more nodes" and assuming benefits from the topology.

## 17. Testing and measurement checklist

### 17.1. Test matrix

| Test | How to set up | What to verify |
| --- | --- | --- |
| Key distribution | Load many representative keys into cluster | Keys land on expected shards/slots without abnormal skew |
| Per-shard replication | Write data on primary A | Replica A gets corresponding copy; replica B is not treated as shard A's copy |
| Capacity scaling | Add shards and rebalance | Unique key capacity scales per topology, not confused with replicas |
| Replica scaling | Add replica to a shard | Redundancy increases; unique dataset capacity **does not** automatically grow |
| Hot key | 70% of traffic targets one key | Skew detected; do not assume adding shards fully solves it |
| Hot shard / big keys | Load heavy-weight keys into a subset of slots | Memory/eviction measured per shard |
| Primary down | Disconnect one shard's primary in test environment | Failover and client refresh work; request timeouts bounded |
| Replica lag | Slow down sync or read lagging copy | No stale returns on endpoints requiring freshness |
| Replica down | Drop one copy | Shard keeps working if eligible, but lost-redundancy alert fires |
| Rebalance | Move slots/keys under synthetic load | Clients handle `MOVED`/`ASK` and p99 stays within threshold |
| Cross-slot multi-key | Attempt operation on keys in different slots | App handles restriction properly or adjusts hash tags |
| L1 invalidation | DB updates price while multiple Caffeine JVMs hold value | Do not assume deleting Redis updates all JVMs |
| Cache cold start | Start many nodes together | Origin QPS/concurrency stays within budget |
| Eviction and TTL | Set small limit on one shard | Understand expired vs. evicted; do not treat TTL as a quota |
| Failover loses latest update | Kill primary right after ACK before replica catches up | Read path satisfies contract, recovers from source if needed |

**Never run** node shutdowns, `FLUSHALL`, `CONFIG SET`, or forced failovers in production just as an exercise. Use a test environment with representative topology/traffic, isolated namespaces, and a clear recovery plan.

### 17.2. Minimum metrics

| Group | Metric | Question |
| --- | --- | --- |
| Capacity | `used_memory`/RSS, entry count, big-key distribution **per node/shard** | Is one shard full while the cluster has RAM? |
| Key distribution | Slots/key count, key bytes, partition skew | Is key distribution balanced? |
| Traffic | Ops/sec, read/write mix, bytes/sec **per shard** | Is there a hot key/hot shard? |
| Cache efficiency | Hits/misses, evictions, expired keys, warm-up utilization | Is it keeping the right working set? |
| Replication | Replica link, sync lag, offset/delay, backlog | Are copies keeping up with primaries? |
| Availability | Failover count/duration, timeouts/errors, routing redirects | Does the cluster serve stably during faults? |
| Consistency | Source vs. served version, invalidation delay, stale response rate | Have stale responses exceeded the contract? |
| Client | `MOVED`/`ASK` retries, connection errors, topology refreshes | Do clients understand placement changes? |
| Origin | DB/API source QPS, p95/p99, active connections | Are cache misses overloading the origin? |
| Local L1 | Caffeine hit/miss/eviction, JVM heap/GC **per instance** | Is L1 actually reducing Redis load? |

Do not look only at **total** memory and aggregate hit rate. A shard with 90% timeouts can be masked by other shards hitting fast. Break down distributions per shard and data group, and limit label cardinality: never put every key/user ID into Prometheus labels.

### 17.3. Illustrative SLOs

Set measurable, business-aligned targets:

```text
Catalog API:
  read p99 <agreed threshold> during peak hours
  origin QPS <DB sustainable threshold> when one shard is lost
  stale data duration <allowed budget>

Redis Cluster:
  no shard exceeds preset memory/CPU threshold
  no prolonged replica lag beyond alert threshold
  failover handled within client deadline
```

Specific threshold numbers are omitted in the example because they must be chosen from baseline measurements and application SLOs—there is no universal threshold.

## 18. Practice exercise: three topologies, same keyset

### 18.1. Setup

Use a test Redis environment capable of three logical configurations:

**A. One primary, no replica.** Entire keyset in one place; simple but limited in capacity and availability.

**B. One primary with two replicas.** Still one logical keyset; replica storage resources grow, but there is no sharding.

**C. Three primary shards, one replica each.** Keys are distributed across three shards and each shard has a copy.

Use the same **100,000 cache keys** and a seed-deterministic payload, with a set of hot keys to simulate access skew. Pick a TTL sufficient for the test duration without violating freshness contracts; do not load real secrets/PII into learning environments.

### 18.2. Experimental questions

1. In topology A, what are total unique keys and memory on the primary?
2. In topology B, do total **unique keys** increase? How does total memory across all three nodes change?
3. In topology C, how many keys does each shard hold? Does each replica hold the exact keys of its own shard?
4. When 60% of traffic hits one hot key, which shard is hottest? Does adding shards reduce that hot key's QPS?
5. Try disconnecting one shard's replica in topology C: how does the API behave? How much redundancy remains?
6. Try disconnecting a primary; measure failover, errors, retries, and latency. Do any requests return stale versions after failover?
7. Migrate some slots to a new shard and observe client redirects; is there a spike in misses/origin QPS?
8. When flushing Redis and multiple Caffeine L1s simultaneously, does the DB suffer a stampede?
9. Measure p95/p99 and hit ratio **per shard** instead of only totals; identify load skew.
10. When source data changes, test reading replicas and L1 to verify freshness against the contract.

### 18.3. Acceptance criteria

- Can explain **why adding replicas does not increase unique data capacity**.
- Can explain **why adding shards does not automatically create backup copies per shard**.
- Cache clients route keys accurately across topology changes and handle transient redirects within deadlines.
- Do not confuse read replicas with a strong source; enforce version checks/bypasses for critical data.
- Stay within memory, origin QPS, and p99 budgets during cold starts, reshards, and failovers.
- Have per-shard/replica/L1 dashboards, lost-redundancy alerts, and recovery procedures.

## 19. Common misconceptions

**Misconception 1: "Three replicas mean storing three times as many unique keys."** Replicas copy the same dataset; expanding logical capacity normally requires sharding.

**Misconception 2: "Splitting into three shards survives one shard failing without data loss."** If the failed shard has no replica, that data partition becomes inaccessible until recovered or reloaded.

**Misconception 3: "Redis Sentinel is also a sharding mechanism."** Sentinel focuses on monitoring and primary–replica failover, not splitting keys.

**Misconception 4: "Redis Cluster has replicas, so all copies are always immediately in sync."** Replication can be asynchronous; replica reads and failovers carry risks of staleness or losing the latest update.

**Misconception 5: "Adding shards always solves a hot key."** A single key still belongs to one owner shard, which can make that shard much hotter than all the rest.

**Misconception 6: "Plenty of total memory means no shard will evict."** One node can fill up while other nodes still have spare capacity.

**Misconception 7: "`hash(key) % N` is how Redis Cluster works."** Redis Cluster uses hash slots and a slot map; modulo is just a simplified example.

**Misconception 8: "Putting all keys under the same hash tag is always better."** Co-location helps certain same-slot operations, but can cause load skew and hot shards.

**Misconception 9: "Once `DEL` runs on the Redis primary, all Caffeine L1s are invalidated."** Each JVM's L1 is independent and needs appropriate events, TTL, or version guards.

**Misconception 10: "Having backup replicas means the cache never loses keys."** Failover, replication lag, operator error, TTL/eviction, and multi-failure-domain outages can still lose cached entries.

**Misconception 11: "Sharding turns eventual consistency into strong consistency."** Placement and replication do not automatically guarantee reading the latest state across DB–cache–client.

**Misconception 12: "Measuring overall hit rate alone proves the cluster is healthy."** You need per-shard metrics, replica lag, redirect errors, tail latency, and origin load.

## 20. Self-check questions

**Question 1.** Three Redis nodes all store the same set of 10 million keys. Is this primarily sharding or replication? Does unique key capacity triple?

*Hint:* Replication. If all three hold the same set, unique key capacity does not triple.

**Question 2.** 12 million keys are split across 4 shards, with no replicas per shard. What happens if one shard fails and cannot recover quickly?

*Hint:* Roughly one quarter of the keyspace (assuming even split) is no longer served by the cache; the origin may face heavy reload traffic.

**Question 3.** A cluster has 3 primary shards, each with 2 replicas. How many copies of data exist per shard, and how many nodes are needed if each copy sits on its own node?

*Hint:* Each shard has 1 primary + 2 replicas = 3 copies; the whole cluster has 3 × 3 = 9 nodes.

**Question 4.** Given 240 GiB of logical data split evenly across three shards, one replica per shard, counting payload only, how much total physical payload is replicated?

*Hint:* 240 GiB × 2 = 480 GiB, excluding overhead and headroom.

**Question 5.** Redis Cluster migrates a slot and the client receives `MOVED`. Is this a sign of sharding or replication?

*Hint:* Slot-based sharding/routing; the client needs to refresh the shard owner's address.

**Question 6.** Redis Sentinel automates failover for a primary–replica group. Can Sentinel alone split keys into 5 shards?

*Hint:* No. Sentinel does not perform sharding.

**Question 7.** After a Redis primary ACKs a `SET`, the primary crashes before the replica updates. Is the promoted replica guaranteed to have the latest value?

*Hint:* No. You must consider the replication mechanism and authoritative source; never assume instant synchronous replication.

**Question 8.** 70% of cluster-wide traffic targets a single hot key. Will adding three shards definitely resolve the bottleneck?

*Hint:* No. One key normally routes to one shard; consider L1, conditional replica-reads, coalescing, or key optimization.

**Question 9.** Redis L2 invalidated v7, yet a Caffeine L1 still holds v7. Why do requests still return v7?

*Hint:* L1 hits do not query Redis. L1 is not a replica synchronized via Redis replication.

**Question 10.** A Redis Cluster has evenly distributed slots/keys, yet shard A receives much higher QPS. Is that a contradiction?

*Hint:* No. Hashing balances key count, not necessarily read distribution; hot keys drive QPS.

**Question 11.** What problem can occur with a multi-key command on Redis Cluster involving two keys in different slots?

*Hint:* Some commands/scripts require keys to share a slot. Review hash tags and transaction design; do not assume cross-slot multi-key operations are atomically supported.

**Question 12.** The cluster has spare total RAM, yet shard B is continuously evicting. What should you inspect?

*Hint:* Per-node memory, hot/big keys, slot placement, `maxmemory-policy`, TTL, and rebalancing options.

## Takeaways

**Sharding** splits **different keys** across multiple shards to expand unique data capacity and distribute load; **replication** keeps **multiple copies of the same shard** to increase redundancy, support failover, and sometimes offload reads. Adding shards does not automatically add redundancy; adding replicas does not make the logical dataset larger. Redis Cluster can combine both mechanisms via **hash slots + primary/replicas**; Redis primary–replica/Sentinel does not perform sharding on its own.

In **DATA_CACHING**, choosing shard and replica counts must go hand in hand with controlling **per-node memory, hot keys/hot shards, routing, rebalancing, replication lag, failover, TTL, eviction, invalidation, and origin load on cache misses**. Caffeine L1 is an independent per-JVM cache, not a managed Redis replica; Spring Cache is an abstraction requiring an appropriate cluster-aware provider/client. Only by measuring **p95/p99, origin QPS, stale response rate, memory, and per-shard/replica availability** can a distributed cache architecture be both fast and compliant with correctness and operational requirements.
