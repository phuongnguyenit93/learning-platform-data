# Comparing In-Process Cache and Shared Remote Cache

When building a multi-instance service, the question "should we use Caffeine or Redis?" comes up very early. **Caffeine** typically places cached data **right inside the JVM process** handling the request. **Redis** is an **out-of-process** cache service that multiple instances can access over the network. Both can reduce queries to the database, but they have very different costs, scaling behavior, expiration mechanics, and consistency risks.

For example, consider a catalog API running on 12 instances. If each instance uses Caffeine, the same product can exist in **12 separate copies**. If Redis is used, the instances can access **one shared logical copy** in Redis. This does not mean Redis is always better: a read from local memory can be cheaper than a Redis round-trip, whereas Redis helps share data across instances and manage capacity outside the JVM. Combining **L1 Caffeine + L2 Redis** sometimes yields the best results, but it also makes invalidation and freshness harder.

This lesson belongs to the **Distributed Caching** chapter of the **DATA_CACHING** module. The goal is to understand the decision criteria between **in-process cache**, **shared remote cache**, and **multi-tier caching**, thereby reducing latency and origin load while still controlling **correctness, freshness, and capacity**. We will connect cache keys, TTL, eviction, invalidation, cache stampede protection, Caffeine, Redis, Spring Cache, and how to measure operational effectiveness.

## 1. What do "in-process" and "shared remote" mean?

**In-process (local) cache** is a data region held and accessed directly by the application process, typically in the JVM heap for Caffeine. Each instance has its own cache region and independently manages TTL, eviction, statistics, and lifecycle.

**Shared remote cache** is a separate service with a network-accessible API. Multiple instances call the same namespace/key and can share values. Redis is a common example; a deployment may be **single-node**, replicated, or clustered.

```mermaid
flowchart TD
    subgraph APP[Three API instances]
        A[API A + Caffeine A]
        B[API B + Caffeine B]
        C[API C + Caffeine C]
    end
    A -->|Redis GET/SET| R[(Shared Redis)]
    B -->|Redis GET/SET| R
    C -->|Redis GET/SET| R
    R -->|Cache miss handled by app| DB[(Authoritative data source)]
    A -.->|May read source when both tiers miss| DB
    B -.-> DB
    C -.-> DB
```

In practice, **Redis does not automatically query PostgreSQL when a key misses**: the application implements cache-aside or a separate loader decides to read the source and write back to the cache. The diagram illustrates the architectural concept, not that Redis understands database queries.

### Do not confuse three terms

| Term | Definition | Example |
| --- | --- | --- |
| **Local/in-process cache** | Each process keeps its own copy | Caffeine inside JVM A |
| **Shared remote cache** | Multiple processes access the same cache system | A Redis service |
| **Distributed cache** | A cache system that may have multiple nodes, partitioning, or replication for scale/availability | Redis Cluster, depending on configuration |

A **single-node** Redis is still a **remote shared cache**, but not yet an architecture with data partitioned across multiple nodes. Conversely, 20 JVMs each having Caffeine **do not automatically form a consistent distributed cache** just because those JVMs run on multiple machines.

## 2. Quick comparison by operational characteristics

| Criterion | In-process cache — Caffeine | Shared remote cache — Redis |
| --- | --- | --- |
| **Access path** | Operations on objects in the same JVM | Network round-trip, Redis protocol, client pool |
| **Latency per hit** | Usually very low; no network hop | Adds network, serialization/deserialization, and server cost |
| **Sharing scope** | Single instance | Multiple instances in the same namespace |
| **Memory** | Heap/off-heap depending on library/design; Caffeine is typically heap | Redis memory, separate from API heap |
| **When scaling instances** | More cache copies, more cold caches | More shared clients; Redis needs sufficient CPU/network |
| **Capacity limits** | `maximumSize`/`maximumWeight`, TTL, and JVM heap | `maxmemory`, eviction policy, TTL, key cardinality |
| **Invalidation** | Must be handled on each instance if they all hold data | Can delete one shared logical key in Redis |
| **Consistency with DB** | Not guaranteed automatically | Also not guaranteed automatically |
| **Infrastructure failures** | Cache lost on instance restart; may affect heap/GC | Network, server, failover, timeout, replica lag |
| **Cold start** | Every restarted instance starts cold | Cache can survive API restarts |
| **Hot key** | Read load spreads across instances | One key can heat up a single Redis shard |
| **Observability** | Per instance | Per Redis node and client/app |
| **Suitable use cases** | Small, very hot values read repeatedly on the same JVM | Values with reuse opportunity across multiple instances |

These are **architectural tendencies**, not absolute performance claims. A huge Caffeine value causing GC can still be slow; Redis in the same availability zone with small payloads can be very fast. Decisions must be based on **representative benchmarks**, not by taking a latency number from another environment as your own SLO.

## 3. Read path: why is a local hit usually cheaper?

A typical Caffeine cache hit:

```text
HTTP request
  -> Spring Service
  -> Caffeine.get(key)
  -> object already in JVM
  -> return response
```

A typical Redis cache hit:

```text
HTTP request
  -> Spring Service
  -> Redis client serializes key
  -> socket/network -> Redis server
  -> GET -> network response
  -> deserialize payload into object
  -> return response
```

Redis has the advantage of **sharing**, but its inherent cost includes at least one round-trip exchange with the cache server. Caffeine needs no network for a hit and can hold Java objects directly, so it usually saves serialization CPU and network overhead on the hot read path.

### Illustration with hypothetical latencies

For a given request type:

- Caffeine L1 hit: **0.2 ms**.
- L1 miss, Redis L2 hit: **2 ms** including related stages.
- Both tiers miss, DB read: **50 ms** including cache lookup and source query.

Suppose out of 10,000 requests:

- 90% hit L1.
- Out of the 10% L1 misses, 90% hit L2.
- The remaining 10% of L1 misses read the DB.

The breakdown across all requests is **90% L1**, **9% L2**, **1% DB**:

\[
E[L]\approx0.90\times0.2
+0.09\times2
+0.01\times50
=0.86\text{ ms}
\]

This is an **idealized average latency under assumptions**, not a benchmark result or p99. When the source is overloaded, miss latency can spike sharply; when locks, refreshes, or retries occur, the real distribution differs from the model.

### Compared to Redis alone

If L1 is removed while keeping the assumption that the DB query rate remains 1% and Redis serves 99% of requests:

\[
E[L]\approx0.99\times2+0.01\times50
=2.48\text{ ms}
\]

In this example, L1 can reduce **average latency** and **the number of Redis GETs**. However, the assumption "DB miss rate remains 1%" must be verified: adding L1 can change data-loading patterns, invalidation, and L2 hit rate. Do not treat these two numbers as real forecasts without measuring.

## 4. Write path and invalidation: the biggest difference is scope

Suppose product `p-42` is present in Redis and in Caffeine on 12 API instances.

A writer changes the price and commits in PostgreSQL. The command:

```redis
DEL catalog:product:v3:t:A:id:p-42
```

deletes the **corresponding entry in Redis**, but **does not automatically delete the 12 entries in Caffeine**. Requests hitting the local cache may keep returning the old price until TTL expires or an L1 invalidation mechanism runs.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant R as Redis
    participant A as API A / Caffeine A
    participant B as API B / Caffeine B
    W->>DB: UPDATE product + COMMIT revision=18
    W->>R: DEL product key
    Note over A,B: L1 may still hold revision=17
    A->>A: Cache hit rev=17
    B->>B: Cache hit rev=17
```

**A single-tier remote shared cache usually simplifies invalidation:** you delete one logical key in Redis, and subsequent clients reading Redis encounter a miss. Even with Redis alone, however, you still have to handle deletion timing, replica lag, lost events, and stale fills. Shared Redis **does not automatically guarantee strong consistency with PostgreSQL**.

### When combining two tiers

You can consider:

1. **Short L1 TTL with L2 invalidation:** simple, but accepts a staleness window at L1.
2. **Fan-out invalidation events to all instances:** reduces staleness if messages reach every node, but must handle disconnects/reconnects and lost events.
3. **Generation/version check:** an L1 entry is only used while it matches the current generation; adds metadata read/coordination overhead.
4. **Skip L1 for sensitive data:** accept one network hop to simplify consistency boundaries.
5. **Read the authoritative source** for final decisions: price lock at checkout, inventory reservation, or permission revocation requires a stronger mechanism than a cache hit.

If you use Kafka and all instances are consumers in **a single consumer group**, a normal record only goes to **one member** assigned to the partition—it **does not automatically broadcast to every instance**. Redis Pub/Sub can emit real-time signals, but it is **not a durable queue**; offline nodes can miss notifications. TTL, versioning, or reconciliation are still needed depending on business requirements.

## 5. Correctness does not depend on where the cache lives

A common misconception is "Redis holds shared data so it is more consistent than Caffeine." Redis lets multiple instances use the same logical copy, but **the value in Redis can still be stale compared to the DB**.

Consider:

```text
T0  DB product rev=17; Redis rev=17
T1  Writer commits DB rev=18
T2  Invalidation consumer has not processed yet
T3  Request GET Redis -> rev=17 (cache hit)
T4  Consumer DEL Redis key
```

This is the **commit → invalidation** window, which exists even without L1. Adding Caffeine can complicate the window further because each node holds an independent copy.

### Race when cache deletion is not enough

```text
Reader A: reads DB rev=17, processes slowly
Writer:   commits DB rev=18
Consumer: DEL Redis key
Reader A: SET Redis rev=17 after key was deleted
```

Stale data has been **repopulated after invalidation** (*stale fill*). TTL can bound the damage, but does not completely prevent this race.

If non-regression is required:

- Attach **sourceRevision** to the payload.
- Use **atomic put-if-newer/CAS** when writing to Redis.
- When a key is deleted while still needing to remember the committed version, keep a **version floor/tombstone/generation** to reject old readers.
- Do not use two round-trips (`GET revision` then `SET`) as if that were CAS; state can change between the two steps.
- With Caffeine, per-key atomic operations work within a single JVM, but do not protect all other JVMs.
- When the read source is a read replica, check revision/replication lag before populating if the freshness contract requires it.

**CAS only protects known versions**; it does not make consumers instantly aware of every unarrived commit. For strict read-after-write, requests may need a `minRevision` or an appropriate source read.

## 6. Memory management: distribute copies or centralize capacity?

### Caffeine multiplies data by instance count

Suppose 20 JVMs hold the same 5,000 hot keys, with an average payload of **8 KiB** each:

\[
M_{\text{payload,1 JVM}}
=5{,}000\times8\text{ KiB}
\approx39.1\text{ MiB}
\]

\[
M_{\text{payload,20 JVM}}
\approx781.3\text{ MiB}
\]

This is only the **nominal payload**. When holding Java objects, actual total heap can be larger due to references, headers, strings, collections, cache metadata, and temporary copies. Increasing instance count can increase total copies **even when total traffic does not increase**.

Caffeine therefore requires:

- Bounding `maximumSize` or `maximumWeight`.
- Measuring **heap footprint**, GC pauses, and entry counts.
- Per-entry size thresholds; `maximumSize` is insufficient if value sizes vary widely.
- Admission control for keys that are actually re-read within the same JVM.
- TTL/eviction for cold data.
- Budgeting for autoscale/rolling deployments.

### Redis uses a separate budget, but is not free

Sharing one Redis entry instead of replicating 20 copies across every API instance can reduce total copies **at the application tier**. However, Redis still consumes:

- Memory for keys/values, metadata, allocator, and fragmentation.
- CPU for processing requests.
- Network bandwidth for GET/SET.
- Replication memory and bandwidth if replicas are configured.
- Client memory for payloads, buffering, and deserialization.
- Node/shard or managed service costs.

A Redis Cluster with replication can store **multiple physical copies** of the same data. Therefore, saying "Redis only stores one copy" is only true in the sense of **one logical key on a primary/namespace**, not a guarantee that the entire infrastructure holds only one copy in RAM.

### Comparison with real metrics

| Metric | Local Caffeine | Remote Redis |
| --- | --- | --- |
| Memory footprint | Heap/GC per JVM | Redis used memory/fragmentation and replication |
| Budget exceeded | Eviction, GC pressure, or OOM if misconfigured | Eviction or rejection of certain writes per policy |
| Large values | Replicating across all instances can be very costly | Heavy network/serialization/Redis memory |
| Cold keys | Cache pollution across many JVMs | Cache pollution in the shared space |
| Autoscale | Adds cold caches and extra copies | Adds clients/QPS; Redis capacity does not scale automatically |

## 7. Cache keys: a shared namespace carries greater risk

With Caffeine running in a single process, a wrong key can still return wrong data. With Redis shared across multiple services/instances, **the blast radius of a bad key spreads much more easily**.

Examples **to avoid**:

```text
product:42
profile:7
search:shoes
```

Because they do not specify tenant, version/schema, locale, filter, or dimensions affecting the result. A structured form:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42:lang:vi
catalog:prod:productView:v3:t:tenant-B:id:p-42:lang:vi
```

Components:

- **Service/domain:** reduces key collisions across applications.
- **Environment/namespace:** prevents dev/staging/prod from accidentally sharing data.
- **View type/schema version:** supports rolling deployments and serializer changes.
- **Tenant or data-sharing scope:** prevents mixing data across customers.
- **ID, locale, filter, pagination:** include only dimensions that **actually affect the value**.

Do not put **secret tokens or raw email/PII** into keys/metrics if normalized internal IDs can be used. A tenant-scoped key does not replace authorization: permissions must be checked at the execution boundary for every request, because a cache hit can skip the body of a `@Cacheable`-annotated method.

### Local cache can use the same key structure

Even if a single JVM serves multiple tenants, Caffeine keys must still include tenant if the value depends on tenant. **"Local" does not mean "one user per JVM"**. The principles of proper keys are the same at L1 and L2.

## 8. TTL: why don't L1 and L2 expirations simply add or take the minimum?

Suppose:

```text
Redis L2 receives product rev=17 at T=0s, TTL=60s
Caffeine L1 has expireAfterWrite=20s
```

If L1 misses at T=55s and **copies rev=17 from Redis**, Caffeine may set a new 20-second TTL. At T=70s, **L1 still hits** even though Redis expired at T=60s.

```mermaid
sequenceDiagram
    participant U as Client
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as DB
    Note over L2: T=0: load rev17, expires T=60
    U->>L1: T=55: GET
    L1->>L2: L1 miss; GET
    L2-->>L1: rev17
    Note over L1: L1 TTL reset until T=75
    U->>L1: T=70: GET
    L1-->>U: rev17 if source hard deadline is not checked
```

**You cannot claim the maximum staleness is `min(TTL_L1, TTL_L2)`.** Physical TTL is measured from the write time at each tier, not implicitly from when the source was verified.

### Propagating the deadline from the source

An envelope can carry:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "tenantId": "tenant-A",
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

When promoting L2 → L1, preserve `hardExpiresAt`. L1 is only allowed to serve the entry **before the deadline** per policy, and may set a remaining physical TTL shorter than that limit to save memory. Only reset `validatedAt` upon a **sufficiently trusted verification at the source**, not when copying from Redis.

**Note:** age since source verification is different from the fact "the DB has not changed." If a writer commits one minute after verification, the entry can become stale right then. Invalidation or revision checks are still required if business logic demands rapid reflection of changes.

## 9. Availability: what do failures of each cache type lead to?

### Local Caffeine failure

Scenarios:

- Instance restart/deploy: cache is lost, instance starts with a **cold cache**.
- Heap overfilled: GC increases, high p99 latency, or out-of-memory.
- Loader/serialization error: requests miss, potentially retrying and surging to the source.
- Instance terminated during autoscale: its cache copy disappears, though remaining instances keep their own copies.

The advantage is that a local cache failure is usually **scoped to the instance lifecycle**. However, if shared code or a new config is faulty, all instances can suffer heap/GC pressure simultaneously.

### Remote Redis failure

Scenarios:

- Redis service unresponsive, connection/timeout errors, or flaky DNS/network.
- A node/shard has a hot key, even while other nodes sit idle.
- Failover can change the read path, cause connection drops, and depending on configuration potentially lose un-replicated/non-durable writes.
- Memory pressure/eviction increases misses.
- Redis replica lags; some read paths may receive stale state behind the primary if configured to read from replicas.

**A remote shared cache creates a shared infrastructure dependency.** When it fails, many instances can fall back to the DB together, creating a traffic spike. Do not treat Redis as the primary data source just because many APIs use it.

### Policy when cache fails

| Data type | When cache fails | Key condition |
| --- | --- | --- |
| Displayed product summary | Can read source with limits | Protect DB with timeouts, bulkheads, rate limits |
| Reference reports | Can serve stale **within allowed grace** or return degraded response | Do not extend hard deadline unconditionally |
| Reference inventory | Can show "updating" status | Do not use stale cache to decide inventory reservation |
| Checkout price/payment | Must verify with authoritative source/quote | Fail-closed if unable to verify |
| Immediately revoked permissions | Do not rely on an unbounded stale local cache | Need an appropriate permission check path |

**Do not enable unbounded retries** when Redis times out: at 10,000 requests/s, retrying each request 3 times can cause Redis connection explosions or cascade to the DB. You need an overall timeout, exponential backoff with jitter, and only designated layers responsible for retrying.

## 10. Redis replication and Cluster do not equal strong consistency

A Redis system may use:

- **Primary + replica:** serves availability/read needs depending on configuration. Replication is typically **asynchronous**, so replicas can lag behind the primary.
- **Redis Cluster:** distributes keys across hash slots/nodes and provides cluster/failover mechanisms per configuration.
- **A standalone Redis node:** unsharded, still a remote shared cache for multiple clients.

These mechanisms are needed for scale and availability, but they do not automatically solve:

- Atomic transactions between PostgreSQL and Redis.
- Delayed or lost invalidation events.
- Readers from a DB replica writing stale values after invalidation.
- Fan-out to every Caffeine instance.
- CAS with `sourceRevision` when multiple writers complete out of order.
- Guaranteeing the latest cache copy on every node at all times.

### Hot keys in Redis Cluster

A hot key belongs to **one hash slot**; adding shards can reduce load for **other keys**, but does not automatically spread GETs for **the hot key itself** across multiple primaries.

```text
hot:product:p-42 -> slot S -> Redis primary A (12,000 GET/s)
other keys --------------> Redis primary B, C, D
```

Solutions can include **Caffeine L1** to reduce requests to Redis, read replicas when consistency permits, reducing payload size, CDN for public content, or designing managed copies with proper versioning/invalidation. Arbitrarily duplicating keys can cause inconsistent data across copies.

## 11. Hot keys: what does a local cache usually help with?

For a key read **8,000 times/second** across 20 instances:

```text
Without Caffeine L1:
  Redis handles ~8,000 GET/s

With Caffeine L1, aggregate L1 hit=99% on this request group:
  Redis receives ~8,000 × (1 - 0.99) = 80 GET/s
```

This is an illustrative calculation ignoring refreshes, invalidation, and other read paths. It shows that **L1 is a tool for reducing Redis hit load**.

However, new costs appear:

- 20 cache copies may not hold the same revision.
- Each instance must reload after a restart or TTL expiration.
- 20 instances can run refreshes concurrently if uncoordinated.
- For large values, replicating onto the heap can cause GC.
- If local cache hits continuously and `expireAfterAccess` is used, values can live for a very long time without being re-verified at the source.

**A small hot key that changes infrequently and tolerates bounded staleness** is a good L1 candidate. **A hot key holding state that must update immediately** needs stronger consistency policies or should not be kept in L1.

## 12. Stampede: how much protection do local and remote caches provide?

**Cache stampede** occurs when many concurrent requests need to reload the same data after a miss, expiration, or invalidation.

### Local cache only

Each instance can have its own single-flight. With 20 instances, if the same key misses, there can still be **20 origin loads**, even though each JVM coalesces hundreds of internal requests.

### Redis only

Every instance seeing the same key miss can **query the DB concurrently** if there is no coordination. The fact that Redis is shared **does not automatically provide single-flight** for cache-aside.

### Multi-tier

L1 reduces the number of requests reaching L2. L2 helps share values once loaded. But when both tiers miss, multiple loaders can still contend.

```mermaid
flowchart TD
    A[Request arrives at API] --> B{Caffeine L1 hit?}
    B -->|Yes| R[Return result]
    B -->|No| C{Redis L2 hit?}
    C -->|Yes| D[Consider populating L1]
    D --> R
    C -->|No| E[Single-flight / load limit]
    E --> F[Read authoritative source]
    F --> G[Version-aware cache put]
    G --> R
```

Measures that can be combined:

1. **Caffeine `cache.get(key, loader)`** coalesces loads for the same key within one instance.
2. **Spring `@Cacheable(sync=true)`** when supported by the provider, though synchronization scope is **not cluster-wide by default**.
3. **Distributed lock/coordinator** if loading the same key is truly expensive and must be reduced across instances.
4. **Refresh-ahead/soft TTL** for hot keys; with hard expiration and source revision.
5. **TTL jitter** so many keys do not expire at the same instant.
6. **Bulkhead/rate limit** to protect the source when Redis is down or miss rates spike abnormally.

A distributed lock can **expire before the loader finishes**. The old worker can still write stale data after a newer worker. If ordering must be guaranteed, **fencing or CAS with source revision** is required rather than relying solely on having held a lock.

## 13. Caffeine cache example in Spring Boot

A service using Caffeine as a local cache can configure:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class LocalCacheConfig {
    @Bean
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager("productSummaryL1");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());
        return manager;
    }
}
```

And a method:

```java
@Service
class ProductSummaryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "localCacheManager",
        cacheNames = "productSummaryL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductSummary read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductSummary::from)
            .orElse(null);
    }
}
```

**This is an illustrative skeleton**: it requires imports, constructor/repository, and project security. A cached method can **skip the method body on a hit**; caller permissions must be checked at a **layer that always runs before cache access**. The key includes tenant to avoid mixing data, though it may also need locale/role/version if the result depends on them.

An architectural limitation: each JVM has its own `productSummaryL1`. Calling `cacheManager.getCache(...).evict(key)` on **instance A** does not automatically evict on B or C.

### `maximumSize` and `maximumWeight`

`maximumSize(10_000)` bounds **entry count**, not bytes. If entries range from 2 KiB to 4 MiB, consider `maximumWeight` with a `weigher` estimating heap and a **per-entry ceiling check** before populating.

Do not assume JSON byte length equals Java heap size. Measure actual memory/GC and admission rejections.

## 14. Redis configuration example with Spring Cache

Spring Data Redis typically configures TTL via `RedisCacheConfiguration` and `RedisCacheManager`:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class SharedCacheConfig {
    @Bean
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .withInitialCacheConfigurations(
                Map.of("productSummaryL2", productConfig))
            .build();
    }
}
```

Corresponding read path:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductSummary readShared(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductSummary::from)
        .orElse(null);
}
```

The examples show two **separate** options: a Caffeine-cached method and a Redis-cached method. They are **not yet** a true two-tier cache. Note that:

- TTL applies per cache region/provider; `@Cacheable` has no standard per-call TTL attribute.
- Redis serialization must be designed and kept compatible across rolling deployments. Do not assume the default serializer fits all data.
- A Redis `SET` without a TTL option can lose the previous expiration; every cache write path must set a consistent deadline.
- Distinguish Redis errors from an authoritative `NOT_FOUND` result; timeouts must not turn into "does not exist."
- If a value can be loaded concurrently, `@Cacheable` does not automatically enforce CAS with `sourceRevision`.

### Does `CompositeCacheManager` automatically create L1 → L2?

**No.** A `CompositeCacheManager` can look up a cache across managers in order and return the matching cache, but it **does not automatically define** the flow "Caffeine miss → try Redis → if hit, promote to Caffeine → finally read DB" along with TTL, admission, invalidation, and version guards.

To get proper two-tier behavior, use an **explicit orchestrating adapter** or a cache provider that natively supports tiering with verifiable semantics. Do not just configure two managers and assume they stack into tiers.

## 15. Designing a controlled L1 + L2 adapter

A contract can define:

```java
public record ProductKey(UUID tenantId, UUID productId) {}

public record Versioned<T>(
    long sourceRevision,
    java.time.Instant hardExpiresAt,
    T value
) {}

public interface TieredProductCache {
    Optional<Versioned<ProductSummary>> readL1(ProductKey key);
    Optional<Versioned<ProductSummary>> readL2(ProductKey key);

    void putL1IfFresh(ProductKey key, Versioned<ProductSummary> candidate);
    void putL2IfFresh(ProductKey key, Versioned<ProductSummary> candidate);

    void invalidateAfterCommit(ProductKey key, long committedRevision);
}
```

Logical read path:

```text
readProduct(actor, tenant, productId):
    authorize(actor, tenant, productId)
    key = ProductKey(tenant, productId)

    local = cache.readL1(key)
    if local != null and freshnessPolicy.usable(local):
        return local.value

    shared = cache.readL2(key)
    if shared != null and freshnessPolicy.usable(shared):
        if admissionPolicy.allowL1(shared):
            cache.putL1IfFresh(key, shared)
        return shared.value

    # Single-flight / source rate limiting in this branch if needed
    loaded = authoritativeSource.loadVersioned(key)

    if admissionPolicy.allowL2(loaded):
        cache.putL2IfFresh(key, loaded)
    if admissionPolicy.allowL1(loaded):
        cache.putL1IfFresh(key, loaded)

    return loaded.value
```

This is **pseudocode**, not a complete Spring implementation. In real code, explicitly handle:

- L1 and L2 have **different TTLs, byte limits, and admission policies**.
- Promoting from L2 to L1 **does not reset the source `hardExpiresAt`**.
- `putIfFresh` compares revision/generation atomically as appropriate so it never writes backward.
- If a cache hit **does not meet `minRevision`** when the client needs read-after-write, do not return it as valid.
- When a stale load is rejected from caching, the response must also be checked for freshness if required.
- Negative results have their own sentinel and TTL, never mixed with timeouts/errors.
- When Redis fails, enforce timeouts and fallback limits on DB load.
- When multiple instances miss together, use single-flight or coordination if the source is expensive.
- Handle **post-commit invalidation across all tiers and derived keys**.

**Do not promote every L2 value into L1.** L1 should prioritize small values accessed repeatedly on the **same instance**; L2 can serve larger values or ones that are less hot per individual instance.

## 16. Choosing an architecture by load and size

To decide, use **local hotness**, **cluster-wide hotness**, **size**, and **miss cost**.

| Data | Usually reasonable choice | Why |
| --- | --- | --- |
| Small, ultra-hot config data, rarely changes | Caffeine L1; add L2 if sharing/cold-start helps | Avoids repeated network GETs |
| Small catalog summary, 20 read-heavy instances | L1 + L2 | L1 cuts Redis QPS, L2 cuts DB load across instances |
| 100 KiB product details, moderate reads | Redis L2; selective L1 | Avoids replicating large copies onto heap |
| 20 MiB report, rarely read | Object storage/snapshot, cache metadata | Avoids Redis/network/GC for blobs |
| User-personalized data, fast-changing permissions | Caution or no cache; strict key/version/authorization | Prevents data leaks and stale permissions |
| Checkout price/inventory | Authoritative source for final decision | Cache is only a hint if allowed |
| One public key at 20,000 GET/s | L1 or appropriate CDN/edge | Avoids a hot Redis shard |
| Very low reads, cheap DB query | No cache | Reduces operations and cache pollution |

**There is no fixed threshold like "every value under 64 KiB must use Caffeine."** A low-RAM instance may not be suitable; a system using Redis in the same data center with a large budget may choose differently.

### Total QPS does not tell the whole story

Suppose an endpoint handles 5,000 req/s, but each request reads a new key: a local cache may have a very low hit rate. Conversely, 500 req/s concentrated on one key can be served almost entirely by L1. **Measure per-key and per-instance distributions** before adding tiers.

## 17. Calculate load and memory budgets before choosing

A simple model:

\[
Q_{\text{Redis}} = Q_{\text{request}}\times(1-H_{L1})
\]

\[
Q_{\text{source}} \approx Q_{\text{Redis}}\times(1-H_{L2\mid L1miss})
\]

Here, \(H_{L2\mid L1miss}\) is the L2 hit rate **among requests that missed L1**, not the hit rate over all requests. The source formula assumes each L2 miss causes one load and ignores refresh/background/batch/retry activity.

Example: \(Q_{\text{request}}=10{,}000\) req/s, \(H_{L1}=90\%\), \(H_{L2\mid L1miss}=90\%\):

```text
Redis requests ≈ 10,000 × 10% = 1,000/s
DB source loads ≈ 1,000 × 10% = 100/s
Total pre-source hit rate ≈ 99%
```

**Memory**:

\[
M_{\text{L1 cluster}}
\approx N_{\text{instances}}\times
N_{\text{entries/instance}}\times
\overline{S_{\text{heap}}}
\]

This is an approximation if every instance holds a similar entry count and average size; it excludes GC, metadata, or peak memory. For Redis, separately account for **serialized value + key + overhead + replication**.

### Budget math during autoscale

If Caffeine L1 uses 50 MiB/instance:

| Instance count | Hypothetical L1 payload budget |
| ---: | ---: |
| 4 | 200 MiB |
| 12 | 600 MiB |
| 24 | 1,200 MiB |
| 48 | 2,400 MiB |

However, if traffic is fixed, increasing instances can **reduce reads per key per instance**, giving L1 less reuse opportunity. Autoscaling does not just multiply memory; it also changes hit rates and cold load/refresh counts. The metric to compare is **total cost and latency after scaling**, not just single-node capacity.

## 18. Negative data, large data, and cache pollution risks

### Negative caching

Caching `NOT_FOUND` can reduce DB queries for invalid IDs queried repeatedly. However:

- Distinguish genuine `NOT_FOUND` from `FORBIDDEN`, timeouts, and backend errors.
- Use a short TTL/clear contract; after `CREATE`, invalidate if negative entries may still be alive.
- Do not replicate millions of negative entries for random IDs into every JVM.
- Scope keys by tenant and permissions if the result depends on scope.
- An old request can fill a negative entry after a new record has committed; accept brief staleness or use version/generation when required.

### Oversized values

For a 2 MiB value:

- Putting it into Caffeine across 30 JVMs can cost over 60 MiB of payload for **a single key**, excluding heap overhead.
- Reading Redis returning 2 MiB each time can saturate network/CPU even at a 100% hit rate.
- Compression reduces stored/transmitted bytes, but decompression CPU and post-decompression size limits must be accounted for.

Consider **projections, pagination, snapshots/object storage, and caching metadata**, rather than forcing blobs into every tier.

### Admission differs from eviction

- **Admission:** should a value be put into the cache?
- **Eviction:** when nearing budget, which entries are removed?
- **Expiration:** after what deadline is an entry no longer usable?
- **Invalidation:** when the source changes, which values must lose validity?

Do not use **short TTL** as the sole solution for an oversized key: a 20 MiB value can still cause heap/network pressure **during its few seconds of validity**.

## 19. Security and authorization on the cache hit path

With Spring `@Cacheable`, the method body may **not execute on a cache hit**. If authorization only lives inside the cached method, a cache hit can bypass permission checks.

Protect by:

1. Authenticating and checking permissions at the execution boundary **before the cache call**.
2. Including tenant and all dimensions that genuinely affect the output in the cache key.
3. Never using a global key to store personalized data.
4. When permissions change, handling invalidation/versioning per security requirements.
5. For Redis, configuring ACLs, TLS/network channels, namespaces, and environment-appropriate access controls.
6. Never logging tokens, sensitive payloads, or keys containing PII in persistent telemetry.
7. Never assuming in-JVM Caffeine is "safe because it is local": multiple requests/users still share the same process.

When permissions must be revoked immediately, **do not rely solely on a cache entry with an unexpired TTL**. The policy enforcement layer must have consistency matching the risk.

## 20. Observing real-world effectiveness

A reliable benchmark must measure the **entire system**, not just the latency of an isolated `GET` command.

| Metric | Local Caffeine | Remote Redis | Why needed |
| --- | --- | --- | --- |
| **Hit/miss** | Per instance/cache region | Per application region and Redis | Reveals actual reuse |
| **GET latency** | Cache lookup and loader | Client GET, server latency, deserialize | Separates network and CPU |
| **p95/p99 API latency** | Yes | Yes | Users experience the tail distribution |
| **DB QPS and query p99** | Yes | Yes | Is the cache actually reducing origin load? |
| **Memory/GC** | Heap, GC pause, entry weight | Used memory, fragmentation, eviction | Compares capacity cost |
| **Network bytes** | Internal path has no Redis GET on hit | Redis GET/SET bandwidth | Detects large payloads/hot keys |
| **CPU** | API / serialization CPU | Redis and API CPU | Cache hits are not free |
| **Cold cache/hits after deploy** | Per JVM restart | L2 can persist across API deploys | Shows rolling deploy impact |
| **Invalidation lag** | Time each L1 is cleared | Commit → L2 invalidation | Measures scope and delay |
| **Stale-read/version gap** | L1 revision vs source | L2 revision vs source | Proves freshness |
| **Source loads after miss** | Per instance | Cluster-wide total | Detects stampedes |
| **Timeout/degrade rate** | Loader/heap errors | Network/cache/failover errors | Shapes fallback design |

**Do not create metric labels per `tenantId`, `productId`, or raw key**, as cardinality can grow uncontrollably. Use cache region, instance/shard, short-window top-K sampling, and controlled tracing.

### Do not misread a single metric

- **99% Caffeine hit rate** does not guarantee the data is the right version.
- **High Redis hit rate** does not guarantee spare network/CPU headroom.
- **Lower DB QPS** does not guarantee lower API p99 if heap GC increases.
- **Low Redis memory** does not prove cache success: values might all be bypassed while the DB overloads.
- **Adding Redis nodes** does not automatically solve a hot key belonging to one slot.
- **Small TTL** does not guarantee no stale fills or replica lag.

## 21. Selection and rollout workflow

### Step 1 — understand the data

For each cache region:

- Serialized size and estimated heap p50/p95/p99/max.
- Read frequency per key on each instance and cluster-wide.
- Origin reload cost, burst level, and refresh patterns.
- Change frequency, invalidation fan-out, and freshness SLO.
- Tenant/actor scope and authorization conditions.
- Authoritative source and failover scenarios.

### Step 2 — choose the simplest starting design that meets requirements

1. **Local Caffeine** when data is small, very hot per JVM, does not need cross-instance sharing, and invalidation is acceptable.
2. **Shared Redis** when cross-instance reuse matters, a shared namespace is needed, or you do not want to replicate the entire hot set onto heap.
3. **L1 + L2** when you need to reduce both Redis QPS and DB QPS and have the engineering budget to implement/test coherence.
4. **No cache / read source** when correctness or reuse does not justify caching.
5. **Object storage/CDN** for large/static/public content or when appropriate permissions and invalidation are designed.

### Step 3 — establish safety boundaries

- Cache keys scoped by tenant, view, and schema.
- TTL with a hard deadline across tiers.
- Memory budget and size-based admission.
- Post-commit invalidation, TTL fallback, and lost-event handling.
- Single-flight/origin rate limiting when multiple instances miss.
- Timeouts, rate limits, and rollback.
- Version/CAS when non-regression or read-after-write is required.

### Step 4 — canary and measure

Compare under representative traffic:

```text
A. No cache
B. Caffeine only
C. Redis only
D. Caffeine L1 + Redis L2
```

**Keep consistent** workload, key schema, source, freshness contract, and observation window. Account for **warm-up** time, post-deploy intervals, peak hours, and cold-key ratios. If two canary groups write to the same Redis namespace with different TTLs/serializers, results can be **noisy or cause decoding errors**; separate namespaces or coordinate versions during experiments.

### Step 5 — choose by SLO, not by habit

An option with better p50 that increases p99, memory, or stale reads can be **worse**. Pick a design that satisfies **correctness/freshness and resource limits** first; among qualifying designs, optimize latency and cost.

## 22. Common mistakes when moving from local to shared cache

1. **Believing Redis automatically guarantees the latest data.** Shared Redis does not automatically synchronize with DB transactions.
2. **Ignoring the network in design.** A very hot value of a few KiB can generate massive Redis GET load.
3. **Keeping an unsuitable serializer.** New DTOs may be incompatible with leftover Redis payloads from old versions.
4. **Using keys missing tenant/locale/role.** Shared caches can return wrong data and cause leaks.
5. **Calling `SET` without TTL in one write branch.** Redis keys can lose their expiration and live unexpectedly long.
6. **Assuming remote Redis always reduces total RAM.** Replication, key overhead, and client copies still consume memory.
7. **Using a `CompositeCacheManager` and believing you have a multi-level cache.** Proper fallback/promote/invalidation is still missing.
8. **Deleting Redis and forgetting L1.** Instances with Caffeine still hold stale copies.
9. **Using `@Cacheable(sync=true)` like a distributed lock.** Synchronization scope must be verified with the provider.
10. **Using cache as the sole store for business data.** Eviction, TTL, restarts, or failovers can lose cached data.
11. **Leaving DB fallback unrestricted when Redis fails.** A cache outage easily becomes a DB outage.
12. **Not measuring stale data.** High hit rate says nothing about revision or commit-to-visible lag.

## 23. Local, remote, and multi-tier test matrix

| Scenario | Expected outcome |
| --- | --- |
| Two instances read the same key for the first time | Caffeine may miss separately; Redis enables cross-instance reuse |
| 99% L1 hit on small hot key | Redis GETs drop sharply; API latency is measured |
| L1 holds large values across 30 instances | Heap/GC stays within budget or admission rejects |
| API instance restart | Caffeine is cold; Redis can still serve if valid data remains |
| Redis restart/outage | Timeouts, rate limit/bulkhead, and appropriate fallback apply |
| Redis failover/replica lag | Do not assume every write was preserved or every replica has the latest copy |
| Writer commits then deletes L2 | L1 does not serve past freshness SLO |
| Old request writes cache after invalidation | Version floor/CAS blocks when policy requires |
| L1 loads near-expiry L2 value | Source hard deadline is not reset |
| Redis key evicted before TTL | Miss handled properly, not treated as `NOT_FOUND` |
| 20 instances simultaneously miss hot key | Origin load count measured; single-flight/backpressure active |
| One hot key on Redis Cluster | Do not assume adding shards automatically splits that key's load |
| Negative cache after `CREATE` | `NOT_FOUND` marker invalidated per policy |
| User/tenant permissions change while cache is valid | Authorization still runs before cache hit |
| Serializer change across rolling deploy | Key version/schema prevents bad deserialization |
| Spring configures only two CacheManagers | Does not automatically create L1→L2 |
| Cache hit while DB revision is newer | Stale-read detected via reconciliation/version sampling |
| All-cold-key workload | Local cache does not cause cache pollution outweighing benefits |
| Redis receives oversized value | Serialized-byte admission protects memory/network |
| Autoscale from 12 to 24 JVMs | Recalculate L1 memory, cold loads, refreshes, and Redis QPS |

Races should be **forced using latches/barriers**: pause the old reader before writing cache, commit the new version and invalidate, then let the old reader resume. Do not just test a sequential GET/SET flow and conclude the system is safe across multiple instances.

## 24. Practice exercise: choosing Caffeine, Redis, or both

A service has **16 API instances**, with PostgreSQL as the authoritative source. Traffic is 12,000 requests/second, split into:

```text
Group A — ProductCard
  8,000 req/s, concentrated on 500 products
  4 KiB/value
  DB miss cost = 40 ms
  Changes a few times/hour

Group B — ProductDetails
  3,000 req/s, spread across 30,000 products
  100 KiB/value
  DB miss cost = 120 ms
  Event-driven updates

Group C — ExportReport
  1,000 req/s, spread across many reports
  8 MiB/value
  Origin generation takes 2 seconds/report
  A report is rarely viewed again on the same instance

Constraints:
  Heap budget for Caffeine L1: 128 MiB/instance
  Redis L2 budget: 4 GiB for application cache
  Freshness SLO: reflect changes within 10 seconds for Groups A/B
  Checkout price must be verified at the source
```

### Questions

1. **Group A:** Is L1 + L2 suitable? Why?
2. If all 500 Group A keys are kept on each JVM, roughly how much payload is that **per instance** and **cluster-wide**, excluding heap overhead?
3. If achieving 98% L1 hit on Group A, roughly how many GET/s will Redis receive from that group?
4. **Group B:** If each JVM tries to hold all 30,000 values × 100 KiB, by how many times does per-JVM payload exceed 128 MiB? Why is L2/selective admission more suitable?
5. **Group C:** Why can simply skipping caching without snapshots/object storage or coalescing also overload the DB?
6. Choose an invalidation coordination approach for L1/L2 so A/B see changes within 10 seconds. Is deleting Redis alone sufficient?
7. If a reader with rev 17 writes back after a writer commits rev 18 and a consumer deleted the key, how do you handle it?
8. During a Redis outage, design how to protect the DB from all 12,000 requests/s flooding the source.
9. When autoscaling from 16 to 32 instances, how can L1 memory, local hit rate, and distributed refreshes change?
10. Which metrics must be compared in a "Redis only" vs. "L1 + L2" canary to prove effectiveness without sacrificing correctness?

### Calculation hints

**Group A:**

\[
500\times4\text{ KiB}=2{,}000\text{ KiB}
\approx1.95\text{ MiB/JVM}
\]

Across 16 JVMs: roughly **31.25 MiB payload** excluding object/key/metadata overhead. With 98% L1 hit on 8,000 req/s:

\[
Q_{\text{Redis,A}}\approx8{,}000\times0.02=160\text{ GET/s}
\]

This figure assumes requests pass through L1 and excludes refreshes and other paths.

**Group B:**

\[
30{,}000\times100\text{ KiB}
=3{,}000{,}000\text{ KiB}
\approx2{,}929.7\text{ MiB/JVM}
\]

Compared to 128 MiB, the nominal payload alone is over **22 times** the budget, excluding heap overhead. You should not load all of Group B into every Caffeine instance. Use hotness-based admission or Redis with suitable TTL/capacity.

**Group C:** at 1,000 req/s and 2 seconds per report generation, if every request computes independently, concurrent work can become huge. One solution is generating **versioned snapshots**, storing them in object storage, caching only metadata and appropriate access permissions, while using single-flight/idempotency for generation.

**Freshness:** invalidate Redis after commit, but L1 needs TTL/epoch/event fan-out or version checks. To meet 10-second commit-to-visible, measure end-to-end lag, not just a 10-second TTL setting. For final transactions, always verify price at the authoritative source or quote.

### Architecture checklist

- [ ] Identify the goal: reduce DB QPS, reduce Redis QPS, or reduce API latency.
- [ ] Measure value size, per-JVM and cluster-wide hotness, and miss cost.
- [ ] Distinguish local Caffeine, shared Redis, and actual Redis Cluster.
- [ ] Choose L1/L2 based on reuse, memory budget, and freshness, not habit.
- [ ] Set separate TTLs, eviction/admission, and size limits per tier.
- [ ] Scope cache keys properly by tenant, schema, environment, and dimensions affecting the result.
- [ ] Do not confuse a network/shared cache with DB consistency guarantees.
- [ ] Post-commit invalidation covers all L1/L2 copies or has a compensating freshness policy.
- [ ] Do not reset the hard deadline when promoting L2 to L1.
- [ ] Handle stale fills, source revisions, and read-replica lag when needed.
- [ ] Have single-flight/backpressure when multiple instances miss simultaneously.
- [ ] Have a degrade mode when Redis fails to protect the data source.
- [ ] Test multi-instance, autoscale, restart, failover, and rolling deploys.
- [ ] Measure per-tier hit/miss, DB/Redis QPS, p95/p99, heap/GC, and stale-read lag.

## Conclusion

**In-process caches and shared remote caches solve two different sides of read optimization.** Caffeine typically suits **small, hot values reused repeatedly within the same JVM**, avoiding Redis round-trips and cutting latency. Redis suits cases where **multiple instances need to share cached data**, reducing origin reads and moving the memory budget out of the application heap. In return, Redis carries network, serialization, and infrastructure costs; Caffeine carries replication-of-copies, GC, and cross-node invalidation costs.

When combining **Caffeine L1 + Redis L2**, explicitly design the lookup path, admission, TTL, hard deadline, invalidation, version guard, and origin protection when both tiers miss. Do not treat a shared Redis system as synonymous with the freshest data, or two Spring CacheManagers as automatically forming a multi-level cache. Choose an option that meets **freshness, correctness, and capacity SLOs**, then measure **p95/p99 latency, Redis GETs, DB QPS, memory/GC, and commit-to-visible** to prove effectiveness.
