# Why Multiple Application Replicas Have Different Local Caches

## 1. The Same Application Does Not Mean Sharing One Cache

In the **DATA_CACHING** module, the goal is to use caching to reduce latency and data source load while controlling **freshness, correctness, and capacity**. During local development on a personal machine, a Java application usually runs as a single JVM process, making it easy to form the intuition that “the application cache” is a single unified store.

In production deployments, a Spring Boot service typically runs **multiple replicas**: separate JVMs across processes, containers, or Kubernetes Pods. Each JVM owns its own memory space and objects. A local cache such as **Caffeine** stores entries in that specific JVM's memory and does not automatically share maps, heap, or expiration timestamps with other JVMs.

**Direct answer:** multiple replicas have different local caches because each replica is typically **an independent JVM process** that instantiates **its own cache instance and set of entries** on startup. Running identical bytecode, identical configuration, and querying the same database **does not turn local memory into shared memory**.

Example for key `product:v3:t7:42`:

| Replica | State in Caffeine L1 | Outcome |
| --- | --- | --- |
| JVM A | Loaded product v1, 15s TTL left | **HIT v1** |
| JVM B | Never read key yet | **MISS** then loads |
| JVM C | Loaded newer product v2 from source | **HIT v2** |
| JVM D | Key evicted due to capacity limit | **MISS** even though TTL has not expired |

All four instances can be completely healthy and running identical code while exhibiting **different hit rates, freshness, and cached contents**. That is a natural property of local caches, not necessarily a bug.

What must be designed explicitly is **whether that divergence is allowed**, for how long, and how replicas coordinate when source data changes.

## 2. Seeing the True Boundaries: Thread, Object, JVM, Pod, and Cluster

A deployment topology:

~~~mermaid
flowchart LR
    U["Users"] --> LB["Load balancer"]
    LB --> A["Pod A / JVM A"]
    LB --> B["Pod B / JVM B"]
    LB --> C["Pod C / JVM C"]
    A --> CA["Caffeine A / Heap A"]
    B --> CB["Caffeine B / Heap B"]
    C --> CC["Caffeine C / Heap C"]
    A --> R[("Shared Redis")]
    B --> R
    C --> R
    R --> D[("Authoritative data source")]
~~~

Distinguish each boundary:

| Boundary | What Is Shared? | What Is Typically Not Shared? |
| --- | --- | --- |
| **Multiple threads in one JVM** | Can share references to a single Caffeine `Cache` object | No automatic transaction spanning `get → load → put` if separate calls are used |
| **Multiple beans in one Spring ApplicationContext** | Can access a singleton cache manager/cache object | Not shared with another `ApplicationContext` |
| **Two JVMs on one host** | Can share OS, host address, DB/Redis | Java heap, static fields, and each process's Caffeine object |
| **Two containers/Pods** | Can share image, config, network, and source services | Heap, object graphs, Caffeine memory, and warmup state |
| **Multiple replicas behind a load balancer** | Service name and endpoints | Request history or cache fill history |
| **Shared Redis** | Redis entries accessed by multiple clients over the network | Does not automatically synchronize or immediately invalidate Caffeine L1s |

In Java, a `static Map` or `static Cache` is static **per class loaded by a classloader inside one JVM**, not static across JVMs on multiple hosts. With multiple classloaders/`ApplicationContext`s, actual sharing depends on classloader scope; never treat `static` as a distributed mechanism.

A Pod can run one or more containers; the deciding factor here is not the Pod label, but **which JVM process owns the cache**. Two JVMs on the same host still maintain separate caches.

## 3. Creating Caches in Spring Boot: Singleton Means Local Only

Consider a cache configuration bean:

~~~java
@Configuration
public class LocalCacheConfiguration {
    @Bean
    public Cache<String, ProductView> productLocalCache() {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build();
    }
}
~~~

In a standard Spring `ApplicationContext`, this bean has **singleton** scope, so components in **that same context** share one instance when injected properly. Yet when deploying three Spring Boot replicas, each replica initializes its own `ApplicationContext` and runs this config to build its own Caffeine object.

~~~text
Replica A:
    ApplicationContext A
        productLocalCache A -> {K1:v1, K2:v1}

Replica B:
    ApplicationContext B
        productLocalCache B -> {K2:v2, K3:v1}

Replica C:
    ApplicationContext C
        productLocalCache C -> {}
~~~

This difference has nothing to do with whether the bean names match. The name `productLocalCache` only identifies the bean inside its own context; it creates no socket or network synchronization.

**Common pitfall:** using `ConcurrentHashMap`, `synchronized`, `ReentrantLock`, or thread-safe Caffeine only solves **concurrent access within that single object**. It does not make a data structure in heap A directly readable from heap B.

## 4. Timeline: Same Key, Different Results Without Any Exception

Suppose the database initially stores product 42 at **version 7**, and two replicas both use Caffeine L1.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant LB as Load balancer
    participant A as JVM A / L1 A
    participant B as JVM B / L1 B
    participant DB as Database
    U->>LB: GET /products/42
    LB->>A: Route to A
    A->>DB: Load product 42
    DB-->>A: Version 7
    A-->>U: Return v7; local cache A = v7
    U->>LB: GET /products/42
    LB->>B: Route to B
    B->>DB: Load product 42
    DB-->>B: Version 7
    B-->>U: Return v7; local cache B = v7
    Note over DB: Writer commits version 8
    U->>LB: GET /products/42
    LB->>A: Route to A
    A-->>U: L1 A HIT v7
    U->>LB: GET /products/42
    LB->>B: Route to B
    B-->>U: L1 B HIT v7 or newer if invalidated
~~~

If an invalidation event reaches only A, A can load version 8 on the next read while B keeps serving version 7 until TTL, eviction, restart, or another valid event clears the entry.

**No exceptions does not mean consistent data.** Two endpoints can both succeed with HTTP 200 while returning copies at different versions.

Evaluate against the **data contract**:

- Product recommendation lists may tolerate tens of seconds to converge.
- Critical feature flags may need propagation within seconds or explicit versioning.
- Recently revoked access permissions must never rely on uncontrolled stale L1 copies.
- Finalizing prices, balances, or inventory holds requires atomic checks/commands at the authoritative source.

## 5. Why Request History Produces Different Hot Sets

Local caches warm up primarily from **the keys that specific replica receives**. Whether a load balancer routes via round-robin, least-connections, hashing, zone affinity, or sticky sessions, each instance sees a different request slice.

Example over 60 seconds:

| Key / request | Replica A | Replica B | Replica C |
| --- | ---: | ---: | ---: |
| `product:42` | 400 times | 120 times | 20 times |
| `product:99` | 30 times | 300 times | 50 times |
| `product:123` | 0 | 0 | 140 times |
| `product:777` | 200 times | 0 | 0 |

In this scenario, A retains `product:777` in L1 while B and C miss. If Pod A is replaced or the load balancer shifts routing, traffic for that key lands on a JVM without the entry.

**Sticky sessions** do not turn local caches into shared caches. They may improve locality for a user while routed to one instance, yet failovers, autoscaling, and session migrations still cause cache misses. Sticky routing also trades off load balance and failover behavior; never use it as a data consistency mechanism.

An ultra-hot key can appear on all instances; a moderately warm key may appear on only a few. Consequently, per-instance hit rates naturally differ, especially right after rollouts.

## 6. Replicas Can Share Identical TTLs Yet Expire at Different Times

Suppose every Caffeine instance is configured with `expireAfterWrite(30s)`. TTL counts from **when that entry was written or updated per policy**, not from a cluster-wide synchronized schedule.

~~~text
10:00:00  JVM A loads K=v7, TTL 30s -> logical expiry 10:00:30.
10:00:12  JVM B loads K=v7, TTL 30s -> logical expiry 10:00:42.
10:00:20  Database commits K=v8; no invalidation sent to either JVM.
10:00:31  JVM A misses, reads version 8 and caches it.
10:00:35  JVM B still hits version 7.
10:00:43  JVM B finally misses and can read version 8.
~~~

**Identical TTLs do not produce identical expiration times.** In Caffeine, expiration typically executes alongside cache operations and maintenance; do not imagine every entry is physically purged at the exact millisecond TTL ends. Expired entries simply stop being valid per policy semantics even if physical cleanup happens later.

Factors driving divergence:

- `expireAfterWrite` vs. `expireAfterAccess` or `refreshAfterWrite`: accesses/refreshes alter lifetimes differently.
- **Admission/eviction**: `maximumSize`, `maximumWeight`, and traffic mix cause each instance to keep different entries.
- **GC pauses/CPU pressure**: requests and refresh tasks can lag without synchronizing clocks across pods.
- **Clock/time sources**: libraries use per-process clocks; local TTL never proves when source data changed.
- **Refresh failures**: one JVM's refresh succeeds while another's times out.

In multi-tier caches, L1 can also reload a stale copy from Redis L2. **A short L1 TTL does not guarantee data is newer than the L1 TTL** if L2 or the underlying source read returns stale data.

## 7. Eviction and Capacity Are Also Per-JVM Decisions

Suppose three Pods share Caffeine `maximumSize(10_000)` under different traffic:

- A serves mostly hot product catalog requests.
- B also runs an export job scanning tens of thousands of cold keys.
- C just restarted with an empty cache.

At capacity, each cache makes admission/eviction choices from **its own access frequency and state**. B can evict `product:42` while A keeps it. C has no entries yet even though the authoritative source is ready.

### Memory Multiplies with Replica Count

Suppose the L1 entry set averages **100 MiB of payload** per JVM. With 12 replicas:

\[
12 \times 100 = 1{,}200\ \mathrm{MiB}
\]

just for cached payloads inside the JVMs, before counting keys, object headers, Caffeine metadata, serializer buffers, intermediate copies, and **heap headroom**. Redis L2, if present, retains another copy.

When autoscaling from 12 to 30 JVMs under traffic that warms each cache similarly, total local copies grow roughly proportionally to instance count. Hence **local cache memory is not a one-time cluster cost**.

`maximumSize(10_000)` caps entry count per policy, **not** heap at `10,000 × fixed size`. When value sizes vary widely, use `maximumWeight` and `weigher` alongside actual GC/heap measurement.

## 8. Thread Safety in One JVM Differs from Consistency Across Replicas

A properly used Caffeine cache provides **thread-safe** semantics for supported operations. For example:

~~~java
ProductView readLocal(String key) {
    return cache.get(key, repository::load);
}
~~~

`Cache.get(key, mappingFunction)` coordinates loading a missing key within **that same cache instance**. Concurrent requests on the same JVM share one load result instead of hitting the source individually.

However:

1. JVM A and JVM B own **two distinct cache objects**; both can miss and load the same key concurrently.
2. `synchronized` on a service or lock object in JVM A never locks threads in JVM B.
3. `@Cacheable(sync = true)` depends on **cache provider** semantics; adding the annotation to the same class across nodes does not create a distributed lock.
4. A single load does not prove the result is the latest version: the DB can commit mid-load, or an invalidation can arrive before a stale `SET`.

When many JVMs simultaneously miss an ultra-hot key, that creates an **inter-instance cache stampede**. Distinguish **intra-JVM** coordination (Caffeine atomic loaders) from **cluster-wide** coordination (purpose-built leases/coordination when needed). Do not slap distributed locks onto every path if measurements show local coalescing suffices; conversely, never promise local locks will shield the database across dozens of replicas.

## 9. Spring Cache: Same `cacheName` Does Not Mean Same Memory

Spring Cache lets you write:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId",
        sync = true
    )
    public ProductView find(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }
}
~~~

If the backing **`CacheManager`** is local Caffeine and each replica creates its own manager, `cacheNames = "productById"` still only names a cache `productById` **inside that replica's manager/JVM**. Spring does not automatically broadcast cache evictions to Caffeine managers on other nodes.

If the backing `CacheManager` is **`RedisCacheManager`** pointing to a shared Redis namespace, replicas can query the same Redis entries. Even then, **prefixes, serializers, TTLs, key dimensions, and version schemas** must match across instances; mismatched configs under the same cache name yield incompatible keys or corrupted reads.

| Setup | Where Are Entries Stored? | If Node A Writes, Can B Read It Immediately? |
| --- | --- | --- |
| `CaffeineCacheManager` per JVM | Local heaps A/B | **Not automatically** |
| `RedisCacheManager` sharing Redis namespace | Shared Redis | Possibly, per Redis semantics and connectivity |
| Caffeine L1 + Redis L2 via custom adapter | Local L1 + shared L2 | L2 shared; L1 still independent and needs invalidation |
| `CompositeCacheManager` routing by cache name | Selected manager's backend | **Does not automatically** do sequential L1 → L2 lookup |

In typical Spring proxy mode, **self-invocation** calling a `@Cacheable` method directly within the same bean bypasses caching advice; check for this whenever per-instance cache metrics look anomalous.

## 10. Shared Redis: Solves Value Sharing, Not Every Freshness Issue

A straightforward approach for multi-replica services is using Redis as a shared cache:

~~~mermaid
flowchart LR
    A["App JVM A"] --> R[("Redis shared cache")]
    B["App JVM B"] --> R
    C["App JVM C"] --> R
    R -->|"MISS"| D[("Database / source service")]
~~~

Advantages:

- An entry written to Redis by A can be read by B and C with matching keys and serializers.
- Scaling out app replicas does not multiply Redis entry counts the way Caffeine does.
- `DEL` invalidation in Redis affects the shared entry immediately.
- Redis TTL, memory budgets, eviction, and monitoring are managed centrally.

Trade-offs:

- Every hit pays a **network round trip** plus serialization/deserialization; latency exceeds local cache hits.
- Redis becomes a dependency needing HA, timeouts, failover, and outage protection.
- Not every Redis `GET` reflects strict source freshness; copies can still be stale from TTL, missed invalidation, or replica lag.
- `GET Redis → DB load → SET Redis` **is not a transaction**, even though individual GET/SET commands are atomic in Redis.
- Multiple instances missing concurrently can still trigger **duplicate source loads** before Redis is populated.

A shared Redis cache solves **where copies live**; stronger consistency, concurrent loading coordination, and freshness bounds still require explicit design.

## 11. Two-Tier Architecture: Caffeine L1 + Redis L2

When the hot set is small, frequent Redis GETs can add noticeable round-trip overhead. A multi-tier layout:

~~~mermaid
sequenceDiagram
    participant U as Request
    participant A as JVM A / Caffeine L1
    participant R as Redis L2
    participant D as Authoritative source
    U->>A: GET product 42
    A->>A: L1 lookup
    Note over A: If L1 HIT, return immediately
    A->>R: L1 MISS: GET shared key
    R-->>A: L2 HIT or MISS
    opt L2 MISS
        A->>D: Load from source
        D-->>A: Value + version
        A->>R: SET value with TTL
    end
    A->>A: Promote value to L1
    A-->>U: Return result
~~~

The benefit is that **L1 hits avoid Redis round trips**. However, every JVM still manages its own L1, and a Redis value promoted from L2 already carries **whatever staleness existed in L2**. Adding tiers never makes stale data fresher.

### Rules That Must Be Stated Explicitly

- **Read path:** L1 → L2 → authoritative source, handling `FOUND`, `NOT_FOUND`, and errors distinctly.
- **Write/publish path:** source commits first; invalidate or version-update affected tiers afterward.
- **TTL and logical expiry:** promoting an entry from L2 to L1 must never accidentally extend maximum allowed validity past contract.
- **Cache keys:** include tenant, locale, schema version, and all result-affecting dimensions.
- **In-flight loads:** local single-flight exists; determine whether multiple JVMs also need distributed coordination.
- **Failure modes:** when Redis times out, bypass directly to DB, serve bounded stale data, or fail fast?
- **Sensitive data:** never skip authorization checks just because a cache hit succeeded.

In Spring, merely having both `CaffeineCacheManager` and `RedisCacheManager` **does not automatically create an L1 → L2 cache**. Build an explicit gateway/service with clear semantics or use a proven multi-tier library. Standard `CompositeCacheManager` selects a manager by cache name rather than coordinating `GET`/`PUT`/`EVICT` across tiers.

## 12. Java Example: Each JVM's L1 Still Reads the Same L2

A cache service loading locally by key with Redis/source fallback:

~~~java
public final class ProductReadService {
    private final ProductRepository repository;
    private final RedisTemplate<String, ProductSnapshot> redis;
    private final Cache<String, ProductSnapshot> local =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .recordStats()
                    .build();

    public ProductReadService(
            ProductRepository repository,
            RedisTemplate<String, ProductSnapshot> redis) {
        this.repository = repository;
        this.redis = redis;
    }

    public ProductSnapshot get(String tenantId, long productId) {
        String key = "product:v3:" + tenantId + ":" + productId;
        return local.get(key, k -> loadFromSharedThenSource(k, tenantId, productId));
    }

    private ProductSnapshot loadFromSharedThenSource(
            String key, String tenantId, long productId) {
        ProductSnapshot shared = redis.opsForValue().get(key);
        if (shared != null) {
            return shared;
        }
        ProductSnapshot source = repository.findSnapshot(tenantId, productId)
                .orElse(null);
        if (source != null) {
            redis.opsForValue().set(key, source, Duration.ofMinutes(2));
        }
        return source;
    }

    public void invalidateLocal(String tenantId, long productId) {
        local.invalidate("product:v3:" + tenantId + ":" + productId);
    }
}
~~~

**This is an educational example, not a complete production implementation.** It highlights that `local` belongs to **each service object**, typically one per bean per JVM. If A calls `invalidateLocal`, B **knows nothing about it** without an independent notification mechanism.

Key technical limitations:

1. `Caffeine.get(key, loader)` only coordinates loaders on **that cache instance**; two JVMs can still miss Redis and query the source concurrently.
2. Caffeine does not cache `null` returns as ordinary entries; non-existent keys keep hitting the source. For negative caching, use explicit `FOUND / NOT_FOUND` types with suitable TTLs.
3. L1 has a 20-second TTL and Redis has a 2-minute TTL, yet `shared` may already be nearly stale before promotion to L1.
4. Redis or DB can error/time out. This snippet lacks fail-open/fail-closed policies, fallback QPS caps, circuit breakers, and stale policies.
5. Value objects must be treated as **immutable snapshots**; mutating an object returned from Caffeine corrupts subsequent reads in that JVM.
6. `ProductSnapshot` needs version/expiry metadata to guard against stale resurrection, and serializers must stay compatible across instances.
7. `maximumSize` bounds entry count, not exact heap bytes; add sizing and observability.

Never copy this snippet and conclude “having Redis synchronizes both caches”.

## 13. Updating Data: Why Deleting Redis Does Not Clear Caffeine on Other Replicas

Suppose data starts at version 7 across **L1 on A and B** plus **Redis L2**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Writer / JVM A
    participant D as Authoritative source
    participant R as Redis L2
    participant A as Caffeine L1 A
    participant B as Caffeine L1 B
    W->>D: UPDATE product 42 to v8
    D-->>W: COMMIT v8
    W->>R: DEL product 42
    W->>A: INVALIDATE local 42
    Note over B: JVM B receives no notification
    B->>B: GET 42 -> HIT v7
    Note over B: Deleting Redis does not help because B never asks Redis
~~~

**Core issue:** when B hits L1, the request **never touches Redis**. Therefore, a Redis `DEL` cannot serve as a signal that copies in other JVMs' heaps have vanished.

An invalidation protocol must define:

- **Events emitted post-commit:** rolled-back transactions must never make the system act as if an update succeeded.
- **Exact key identification:** product 42 may also appear in list results, search caches, locale-specific pricing, and other derived copies.
- **Fanout:** notify every L1 that may retain the key, or apply bounded lifetimes and version checks.
- **Ordering, loss, and duplication:** events can arrive late, out of order, or be dropped; handlers must be idempotent and enforce versions/generations if needed.
- **New or offline processes:** subscribers restarting or temporarily disconnected must recover consistency per policy.
- **Observability:** measure commit-to-convergence lag across replicas, not just message publish success counts.

**Note:** Standard Redis Pub/Sub does not persist or replay messages for absent subscribers. If business requirements cannot tolerate lost invalidations, consider durable event logs, outboxes, versioning, or reconciliation; even with durable streams, consumer lag must still be handled.

## 14. Strategies for Synchronizing L1 Across Replicas

| Strategy | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| **Short L1 TTL** | Each cache expires entries independently | Minimal infrastructure, eventual convergence | Not immediate; reloading stale L2 extends age |
| **Invalidation fanout** | After commit, broadcast delete messages to all JVMs | Shrinks stale window when delivery succeeds | Delivery, ordering, subscriber outages, event cost |
| **Versions/generations** | Attach version and accept only entries matching authoritative milestone | Prevents some stale writes, easy to monitor | Needs reliable version source and current checks |
| **L2-only caching** | Skip L1 for freshness-sensitive data | Single centralized cache invalidation point | Network round trip on every hit |
| **Versioned read-through** | L1 checks shared version/epoch per rules | Reduces divergence across replicas | Frequent checks erode L1 benefit; metadata itself can lag |
| **Authoritative reads for decisions** | Business commands verify at owning DB/service | Preserves decision invariants | Higher source latency/cost |

In practice, teams combine **short TTLs as a fallback ceiling**, invalidation events to speed convergence, and **versions** to reject stale events/loaders. Verify whether TTL truly bounds staleness: if L1 reloads from a stale L2, an L1 TTL alone is insufficient.

**No single strategy fits all data.** Recommendations tolerate eventual consistency; permission grants or financial balances demand stronger source checks rather than over-complicated cache sync.

## 15. Subtle Race: An Old Loader Re-Inserts a Recently Deleted Copy

A dangerous race persists even when invalidation events are delivered reliably:

~~~text
T0: JVM A MISSES product 42, starts reading source.
T1: A receives product 42 version v7, has not SET cache yet.
T2: JVM B updates DB to v8 and COMMITS.
T3: B DELs Redis key, sends L1 invalidation.
T4: A proceeds to SET Redis key = v7.
T5: JVM C MISSES L1, GETs Redis, and reads v7.
~~~

This is **stale resurrection**: an old copy returns **after** invalidation. Atomic Redis `SET` commands do not make `read-source → write-cache` atomic. Even token-safe distributed lock releases do not stop a paused worker whose lease expired from calling `SET` with stale data.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant B as Writer B
    participant R as Redis
    A->>DB: Load 42
    DB-->>A: v7
    B->>DB: Commit v8
    B->>R: DEL 42
    A->>R: SET 42 = v7
    Note over R: Cache serves v7 again after invalidation
~~~

Mitigations to weigh by consistency needs:

1. **Source-version conditional publish:** cache writers reject payloads older than the reliably known version/epoch.
2. **Generation namespaces:** advance a monotonically increasing active pointer; old loaders only write to the old generation and cannot roll back the pointer.
3. **Sufficiently fresh source reads:** read replica lag can return v7 even after v8 commits; query an authoritative/fresher source when needed.
4. **Bounded staleness via TTL/invalidation:** suitable for eventually consistent data, not substitutes for strong decision guarantees.
5. **Authoritative transactions for business invariants:** caches must never approve inventory holds, withdrawals, or strict permissions.

Merely adding a `version` field to a DTO protects nothing: cache writes or reads must **actively validate versions** without racing against the write itself.

## 16. Read-Your-Writes and the “Now Fresh, Now Stale” Experience Under Load Balancing

A user updates a product name via replica A, and the immediate GET lands via load balancer on replica B. If B still caches v7, the user sees the old name despite a successful write response.

This is the **read-your-writes** problem: after modifying a value, a user expects subsequent reads to see at least what they wrote.

~~~text
Client -> JVM A: PUT /products/42, commits v8, returns 200.
Client -> JVM B: GET /products/42.
JVM B: L1 HIT v7, returns stale data.
~~~

Options:

- **Bypass L1 on freshness-critical reads**, conditioned on the version returned to the client or operation type.
- **Return version/ETag in responses**, letting the read path enforce a minimum version when required.
- **Acknowledged multi-instance eviction**, if delivery/latency fits SLA; handle disconnected nodes.
- **Authoritative read after writes**, or route to a read model guaranteeing minimum version.
- **Accept eventual consistency** if API/UI contracts permit, displaying update status and explaining lag.

**Sticky routing** back to A hides this symptom in normal cases without solving read-your-writes: A can still hold stale data if invalidation fails, and failover shifts sessions between nodes.

## 17. Cache Penetration, Negative Caching, and Multi-Tenant Security Across Replicas

A **non-existent** key can miss continuously on every JVM. If A caches `NOT_FOUND` while B does not, the same endpoint returns fast 404 from A while hitting the DB from B. If the ID is created meanwhile, A keeps serving a **stale negative cache** until its TTL expires.

Distinguish three outcomes:

~~~text
MISS        -> No information in cache; must check source.
FOUND(v8)   -> Valid copy with freshness metadata.
NOT_FOUND   -> Authoritative source confirmed absence within key scope.
~~~

Never conflate `null` with **MISS**, **`NOT_FOUND`**, **timeout**, or **unauthorized**. Cache negative results only when a trustworthy source confirms absence; set short TTLs and invalidate upon creation.

### Cache Key Partitioning and Multi-Tenant Data

Suppose a SaaS app has tenants t7 and t8 both owning product ID=42. If the cache key is simply `product:42`, both local caches and Redis can return another tenant's copy. That is a key design flaw, not merely “unsynchronized replicas”.

Explicitly include all dimensions affecting the output:

~~~text
product:v3:tenant:t7:locale:vi-VN:id:42
product:v3:tenant:t8:locale:vi-VN:id:42
~~~

When output depends on caller permissions, verify authorization on the execution path; never treat a cache hit as proof of caller permission. Never place tokens, passwords, or sensitive inputs directly in cache keys or logs.

Some systems intentionally return 404 to hide resource existence from unauthorized callers. **Never globally cache that 404 as `NOT_FOUND`**, or authorized callers will get wrong answers or information will leak via response differences.

## 18. Autoscaling, Rollouts, and Cold Starts Diverge Caches Further

A cluster of 8 JVMs runs steadily with warm Caffeine caches. The autoscaler adds 8 more, reaching 16 JVMs:

- The eight new JVMs start with **empty caches**.
- Traffic shifting onto new nodes spikes the **L1 miss rate**.
- If Redis L2 is warm, L1 misses only raise Redis GETs; if Redis is cold or expired too, the authoritative source absorbs a heavy burst.
- Terminated Pods lose their L1 entries permanently; memory does not “transfer” to replacement Pods.
- Multiple JVMs starting simultaneously can run redundant catalog warmups if `@PostConstruct` or `@Scheduled` code is uncoordinated.

~~~mermaid
flowchart LR
    L["Load balancer"] --> O["8 old JVMs: warm L1"]
    L --> N["8 new JVMs: cold L1"]
    O -->|"HIT most hot keys"| U["Fast response"]
    N -->|"MISS"| R[("Redis L2")]
    R -->|"MISS"| D[("Authoritative source")]
    D --> W["Cold-start load burst"]
~~~

Mitigating cold-start surges:

1. **Do not prewarm the entire catalog in every JVM**; warm shared Redis L2 first, then let each L1 warm a small high-value subset.
2. Enforce **concurrency/QPS caps**, small batches, and backoff so nodes do not flood the DB together.
3. Design sensible **readiness/warmup policies**: avoid blasting cold Pods with full traffic immediately, yet never let slow warmups stall deployments forever.
4. Use **Caffeine atomic loaders / local single-flight**; when Redis L2 is cold cluster-wide, add source coordination if metrics reveal heavy duplicate loads.
5. **TTL jitter** staggers simultaneous expiry across keys created in one wave; it does not replace single-key miss coalescing.
6. Monitor hit rate by Pod age, source QPS, Redis QPS, and p95/p99 during scale-out and scale-in.

Ensure the source has sufficient headroom and test rollouts and Redis outages. A good local cache must improve performance **under dynamic operations**, not just on a pre-warmed single-JVM benchmark.

## 19. Measuring Benefits and Costs Correctly Across Multiple Local Caches

Never look at a single aggregate hit rate and assume every replica behaves identically.

| Metric | How to Read It Properly | Why It Matters |
| --- | --- | --- |
| Per-instance L1 hit/miss | Separate new vs. old JVMs and uneven traffic | Locality and cold starts differ |
| L2 conditional hit rate | Computed over **requests that missed L1** | Do not confuse with Redis hit rate across all traffic |
| Local cache size/weight/evictions | Per JVM; total bytes × replica count | Memory footprint and cache pollution |
| GC pauses, heap occupancy | Per Pod/instance | L1 adds heap pressure |
| Source QPS and duplicate loads | Are multiple JVMs missing and loading the same key? | Protects DB from stampedes |
| Redis GET/SET/DEL QPS | Did L1 reduce round trips? | Direct measure of L1 benefit |
| Invalidation latency | Commit to all-replica convergence | Controls stale reads |
| Version mismatch / stale-read count | How long does L1 A diverge from L1 B/L2/source? | Catches freshness violations |
| Per-instance API p50/p95/p99 | Catches tail latency and skew | Prevents averages from hiding slow nodes |
| Error/timeout/fallback QPS | When Redis/DB fails, does load amplify? | Resilience and cost |

### Why You Must Not Take a Simple Average of Per-JVM Hit Rates

Suppose:

| Replica | Requests | Local Hits | Hit Rate |
| --- | ---: | ---: | ---: |
| A | 9,000 | 8,100 | 90% |
| B | 1,000 | 100 | 10% |

The simple average of 90% and 10% is **50%**, yet the true combined hit rate across **10,000 requests** is:

\[
\frac{8{,}100+100}{9{,}000+1{,}000}=82\%.
\]

Always compute aggregate ratios from **summed hits over summed lookups**, not unweighted averages of percentages when traffic is skewed. Simultaneously, expose per-instance hit rates to spot cold starts, skew, or misconfigurations.

### Load Model When Adding L1

Let \(\lambda\) be total request rate, \(h_1\) the overall L1 hit rate, and \(h_2\) the **conditional** L2 hit rate on L1 misses. In a simplified model:

\[
Q_{\mathrm{Redis}}\approx\lambda(1-h_1)
\]

\[
Q_{\mathrm{source}}\approx\lambda(1-h_1)(1-h_2).
\]

For **10,000 requests/s**, \(h_1=0.8\), \(h_2=0.9\): expect roughly **2,000 Redis lookups/s** and **200 source lookups/s** assuming 1 lookup per miss and no coalescing, retries, or failures. Use this idealized model for budgeting, not as a production guarantee.

## 20. Multi-Instance Tests to Reproduce Divergence

### A. Two JVMs Running Identical Code with Independent Caches

1. Run two Spring Boot processes A and B with **`CaffeineCacheManager`**, sharing key K and the same database.
2. Send GET K only to A; verify A loads once and hits on the next call.
3. Send GET K for the first time to B; B still **MISSES** and invokes the loader despite A hitting.
4. Confirm no `static` fields or heap are shared between the two processes.
5. Repeat with `CacheManager` pointing to the **same Redis namespace** to observe shared-value behavior.

### B. Staggered Local TTL Expiration

1. Populate K in A, wait a controlled test interval, then populate K in B.
2. Update the source version.
3. Without sending invalidations, observe A and B expiring TTL at different times.
4. Verify B can still serve the older version after A has already loaded the newer version.

### C. Invalidation Lost on One Replica

1. Both A and B cache v7.
2. Writer commits v8, deletes L2, and emits invalidation.
3. Simulate B dropping the event while A receives it.
4. Verify B keeps hitting v7 until its fallback mechanism (TTL/version/reconciliation) kicks in.
5. Evaluate against the business staleness budget rather than merely checking HTTP 200.

### D. Stale Resurrection Race

1. Loader on A reads v7 and pauses before `SET`ting Redis or promoting.
2. Writer commits v8 and invalidates both L1 and L2.
3. Loader B reads v8 and updates the cache.
4. Release A: verify conditional publish/version guard blocks v7 if required.
5. If missing, log the stale write as a **design defect to fix**.

### E. Rollouts and Autoscaling

1. Warm 4 JVMs under steady traffic.
2. Scale out to 8 JVMs while hot-key requests continue.
3. Observe Redis GETs, source QPS, L1 hit rate by Pod age, and API p99.
4. Repeat while Redis L2 is cold or injecting timeouts; check for DB load surges.
5. Test bounded hot-subset warmup, rate limiters, and single-flight against baseline.

### F. Tenant Isolation and Negative Caching

1. Use identical product IDs across different tenants and users with differing permissions.
2. Verify keys and authorization across A, B, and Redis.
3. Create an entity previously cached as `NOT_FOUND`; confirm post-create invalidation reaches L1s.
4. On source timeouts, ensure no fake 404 is cached and source errors are not treated as existing data.

Tests should use barriers/latches, fake sources with call counters, version-observing interceptors, and hooks at `SET`/invalidation steps. **Never rely on random sleeps** hoping races trigger. Single-JVM integration tests cannot prove cross-replica synchronization.

## 21. Case Study: Catalog API Across Twelve JVMs

An e-commerce service runs **12 Spring Boot replicas**, shared Redis L2, and Caffeine L1 per JVM. `GET /products/{id}` returns a DTO containing display price, name, and approximate stock status. Each instance allows up to 10,000 Caffeine entries with a 30-second TTL; Redis uses a 3-minute TTL. Products update periodically with several hot keys.

**Symptoms:** customers issuing consecutive GETs for the same product occasionally see different versions. During 12-Pod rollouts, Redis GETs surge and database p99 occasionally spikes.

**Analysis:**

- Each JVM keeps its own Caffeine cache, storing differing versions based on load and invalidation history.
- An L1 TTL shorter than Redis does not cap divergence from source to 30 seconds.
- Deleting only Redis while leaving L1 untouched causes JVMs to keep serving local copies.
- Simultaneous restarts produce mass L1 MISSes; if Redis is cold, multiple nodes load the same hot keys from the DB.
- Per-JVM `maximumSize` multiplies cluster-wide memory; batch exports can evict the hot set.
- Display prices may tolerate brief staleness per policy, whereas checkout prices and stock reservations must verify at the source.

**Verified operational plan:**

1. Separate **product display snapshots** from checkout/reservation data and define staleness budgets for each.
2. Build cache keys with tenant, `productId`, locale, and `schemaVersion`; attach `sourceVersion` to DTOs.
3. Standardize `L1 → Redis L2 → source` reads with per-JVM single-flight.
4. On source commit, delete/bump version in L2 and broadcast L1 invalidations to replicas per policy; retain TTL as a fallback and use durable events if required.
5. Block stale publishes on critical write paths instead of merely issuing `DEL` and hoping old loaders vanish.
6. Prewarm shared Redis when helpful; let each JVM cache only a small hot subset instead of scanning the entire catalog.
7. Protect the DB with limiters/bulkheads during Redis cold starts or outages.
8. Compare weighted hit rates, Redis QPS, source QPS, per-instance p99, heap/GC, version mismatches, and invalidation lag before/after.

**Goal:** replicas may legitimately hold different local entries in storage, yet **observable response differences** must stay within the defined freshness contract without breaking business invariants.

## 22. Checklist Before Adopting Local Caching in Multi-Replica Services

Illustrative architectural specification, **not a runnable Spring configuration file**:

~~~yaml
service: DATA_CACHING
topology:
  replicas: multiple-independent-jvms
  l1: caffeine-per-jvm
  l2: redis-shared
  authority: product-service
cacheKey:
  dimensions: [schemaVersion, tenantId, locale, entityId]
  values: immutable-snapshot-with-source-version
l1:
  size: bounded-per-replica
  ttl: within-freshness-budget
  admission: hot-reusable-keys-only
l2:
  namespace: shared-across-replicas
  ttl: explicitly-defined
  serialization: compatible-across-versions
invalidation:
  trigger: after-source-commit
  targets: [redis-l2, all-relevant-jvm-l1]
  delivery: explicitly-reliable-enough-for-sla
  staleLoader: version-aware-conditional-publish
resilience:
  onRedisFailure: timeout-plus-bounded-fallback
  onSourceFailure: no-false-not-found
  onScaleOut: controlled-l1-warmup
criticalDecisions:
  source: authoritative-command-path
observe:
  - per-replica-l1-hit-rate
  - l2-conditional-hit-rate
  - source-qps
  - cache-size-and-eviction
  - jvm-gc-and-heap
  - invalidation-lag
  - stale-read-rate
  - request-p99
~~~

Before going to production, answer:

1. In **which JVMs** and beans/contexts do local caches live? How many replicas and cache instances actually exist?
2. How many JVMs can load the same key concurrently? Is a local atomic loader enough?
3. When user A updates data, which JVMs must evict entries and in what order?
4. If a JVM is offline when an invalidation fires, what guarantees data won't stay stale past the limit?
5. If a loader reads v7 and pauses while a writer commits v8, what blocks v7 from writing back?
6. Does promoting Redis into Caffeine **extend data age** past L1 + L2 contracts?
7. Have `maximumSize` and heap budgets been multiplied by replica/autoscale counts?
8. Does a cold start across half the fleet spike Redis/DB QPS?
9. Do cache keys and serializers cover tenant/locale/version and enforce authorization boundaries?
10. Have you measured p95/p99, per-JVM hit rates, stale reads, invalidation lag, and failure modes?

## 23. Self-Check Questions

1. Why can two Pods running the same Docker image with `@Cacheable(cacheNames="productById")` still cache different versions?
2. Does a `static ConcurrentHashMap` automatically share values between two JVMs on the same host?
3. What does `@Cacheable(sync = true)` with Caffeine solve, and what does it fail to solve across replicas?
4. Does a 30-second TTL on two JVMs guarantee expiration at the same moment?
5. If Redis is invalidated while Caffeine B still hits, does `Redis DEL` make B's requests see fresh data?
6. Why does a shared Redis L2 not make `GET → DB → SET` atomic across the cluster?
7. If each JVM holds 100 MiB of L1 payload across 12 JVMs, how many MiB is the local payload alone?
8. What is wrong with averaging a 90% hit rate on 9,000 requests and a 10% hit rate on 1,000 requests?
9. What misses and load spikes occur when eight new Pods start at once, and what mechanisms dampen the impact?
10. How is a dropped invalidation event on one JVM handled to keep staleness within budget?
11. When is read-your-writes required, and can sticky sessions substitute for it?
12. Why should a permission-masked 404 not be cached globally under a `NOT_FOUND` key?
13. Design a two-process test demonstrating A hitting while B misses on the same key.
14. When should you drop L1 and rely solely on shared Redis or direct authoritative reads?

## 24. Conclusion: Local Caches Are Fast Because They Are Near, and Divergent Because They Do Not Share Memory

**Multiple application replicas have different local caches because every JVM owns a separate heap, object graph, and access history.** Identical code, identical bean names, and identical TTLs do not make Caffeine caches uniform across replicas. One instance hits while another misses; nodes can hold differing versions, expire at different instants, and consume different amounts of RAM.

In **DATA_CACHING**, Caffeine L1 cuts round trips and supports in-JVM atomic loading; Redis L2 provides a shared copy across instances; Spring Cache simplifies access wiring without turning two backends into one consistent system. To use local caching effectively, design **TTLs, eviction, multi-replica invalidation, stampede defenses, capacity limits, and freshness controls** around real process boundaries.

**The goal is not making every JVM hold byte-for-byte identical caches, but ensuring every response honors the data contract, critical decisions verify at the authoritative source, and performance gains are proven by cluster-wide metrics.**
