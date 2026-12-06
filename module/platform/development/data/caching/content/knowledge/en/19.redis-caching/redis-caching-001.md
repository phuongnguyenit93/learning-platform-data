# Redis's Role in Remote Cache Architecture

## 1. Why do we need a cache outside the application process?

In the **DATA_CACHING** module, the goal is to reduce latency and data source load while still controlling **correctness, freshness, and capacity**. When a Spring Boot service runs across multiple JVMs, each process can create a local cache using Caffeine. This cache is very fast, but its data and state **belong only to the JVM holding the cache**.

Suppose an e-commerce system has four API instances and a database storing product information:

~~~text
                +------------------------+
User requests --| Load balancer          |
                +------------------------+
                    |     |     |     |
                   JVM A JVM B JVM C JVM D
                    |     |     |     |
                    +-----+-----+-----+
                              |
                         Database
~~~

If each JVM has an empty local cache after deployment, the same product 42 can be read from the DB multiple times. An update on JVM A also does not automatically invalidate the copies on JVMs B, C, and D.

**Redis** adds a cache tier accessed over the network, existing outside the lifecycle of individual application processes. Multiple JVMs can share the key/value set in Redis, reducing repeated DB reads and reducing reliance on per-instance RAM caches.

~~~mermaid
flowchart TD
    U[User] --> LB[Load balancer]
    LB --> A[Spring Boot JVM A]
    LB --> B[Spring Boot JVM B]
    LB --> C[Spring Boot JVM C]
    A --> R[(Shared Redis cache)]
    B --> R
    C --> R
    R -. Miss .-> DB[(Source database)]
    A -. Load data on miss .-> DB
    B -. Load data on miss .-> DB
    C -. Load data on miss .-> DB
~~~

The diagram is conceptual: Redis does not query the DB by itself when `GET` misses. The **application** or a cache service layer is responsible for reading from the source, writing back to the cache, and controlling invalidation.

### Lesson Objectives

After this lesson, you can:

1. Explain what problems Redis solves in a **multi-instance** system and why it differs from local Caffeine.
2. Design **cache-aside** read/write paths with Redis and a database as the authoritative source.
3. Choose cache keys, payloads, TTLs, eviction, and serialization suited to tenant, locale, and data version.
4. Use Redis in **Spring Cache** without confusing `@Cacheable` with transactions or consistency.
5. Understand network RTT costs, Redis Cluster/replication/failover, and connection loss scenarios.
6. Apply post-commit invalidation, prevent cache stampedes, and prevent stale loaders from writing back incorrect data.
7. Measure hit/miss, p95/p99 latency, Redis memory, DB QPS, and cost to decide whether using Redis is truly beneficial.

## 2. Where does Redis sit in the cache hierarchy?

Redis is an **in-memory network service** data store providing data structures and operations over a network protocol. When using Redis as a cache, the system typically expects faster access than a database or an expensive upstream service. However, Redis **does not reside in the JVM heap**, and a Redis command still has to traverse the client, network connection, server processing, and response receipt.

| Criterion | Caffeine L1 in JVM | Remote Redis Cache | Source Database |
| --- | --- | --- | --- |
| Sharing scope | Single JVM/process | Multiple authorized processes and services | Authoritative source of data |
| Typical read cost | Local RAM access | Network RTT + serialize/deserialize + Redis | Network + query/storage/transaction |
| Lifecycle | Stopping the JVM loses local contents | Independent of application JVM; depends on Redis deployment | Follows DB durability policy |
| Capacity limit | Heap and `maximumSize/maximumWeight` | `maxmemory`, eviction policy, application quota | Storage and DB resources |
| Invalidation | Must delete each local cache | A Redis change is visible to clients accessing the same key | Updates data via transactions |
| Notable weaknesses | RAM duplication, multiple stale copies across JVMs | RTT, network errors, failover, cache stampede | Expensive under heavy read load, query latency |
| Common role | Near-cache for hot keys | Shared L2 or primary remote cache | Source of truth |

Redis can be the **sole cache** between the API and the database, or **L2** behind Caffeine L1. Not every system needs both tiers. If Redis hits are fast and traffic is moderate, adding Caffeine can increase synchronization cost, heap usage, and stale risk without sufficient benefit.

### 2.1. Redis is a shared cache, not a source of truth by default

Standard cache-aside diagram:

~~~text
Client -> Spring Boot -> Redis GET(key)
                         |
               +---------+---------+
               |                   |
              HIT                 MISS
               |                   |
          Return value       Read database
                                   |
                             Redis SET key TTL
                                   |
                              Return value
~~~

A `GET` command on Redis returns **the value stored by the application**; it does not know which SQL query produced that value. If Redis loses an entry due to TTL, eviction, or restart, the application must **reload** it from a trustworthy source.

**Do not place the sole copy of critical data into a Redis cache** and expect it to always be recoverable. Redis has configurable persistence and replication capabilities, but the role of a "cache that can be lost" differs from a "primary database"; choose durability targets appropriate to the data type.

### 2.2. When is Redis especially useful?

- Multiple JVMs read a common set of hot keys and you want to share the results.
- DB queries or downstream APIs are significantly more expensive than a Redis read.
- Responses can be cached under a **properly scoped cache key**, with clear TTL/invalidation conditions.
- The cache needs to survive rolling restarts of application instances.
- Application scaling requirements make total local heap too large or cause duplicate DB load.

Redis **does not automatically improve every endpoint**. If the source query is very cheap, the network to Redis is distant, or the payload is large, a Redis round trip plus codec may not be worth the benefit. Benchmarking is required rather than relying solely on the technology's name.

## 3. Cache-aside with Redis: the read path and three outcome types

### 3.1. Detailed read path

~~~mermaid
sequenceDiagram
    participant API as Spring Boot
    participant R as Redis
    participant DB as Database
    API->>R: GET product-card:t17:42
    alt Cache hit
        R-->>API: Serialized ProductCard
        API->>API: Decode, check context if needed
    else Cache miss
        R-->>API: nil
        API->>DB: SELECT product 42, tenant t17
        DB-->>API: ProductCard rev 11
        API->>R: SET key value EX 120
        R-->>API: OK
    end
~~~

At minimum, distinguish:

| Outcome | Meaning | Behavior |
| --- | --- | --- |
| **HIT** | Redis has a value and the contract allows using it | Decode/validate, return value |
| **MISS** | Key does not exist, has expired, or has been evicted | Read source, attempt to populate, return result |
| **ERROR/TIMEOUT** | Redis does not respond reliably | Apply timeout/circuit breaker, bound fallback |
| **STALE/INVALID** | Value is still in Redis but not fresh enough or wrong schema/scope | Discard, invalidate, or refresh per policy |

**A successful Redis GET does not prove the value matches the current database state.** Freshness depends on TTL, invalidation paths, revisions, replication, and source consistency.

### 3.2. A cache miss is not necessarily an error

A key that has never been read or just expired returning MISS is normal. The issue lies in **miss rate, source loading cost, and bursts**. If 200 requests simultaneously miss a hot key after eviction, they can trigger 200 DB queries without loader coalescing.

Therefore, evaluate a Redis cache by **cache hit rate + DB QPS + API p95/p99 + freshness**, rather than maximizing hit rate at all costs.

### 3.3. Handling non-existent data

If `SELECT` returns "no product found", the application can:

- Not cache: every invalid ID request hits the DB again.
- **Negative caching** using a dedicated marker for a short TTL, e.g., "NOT_FOUND".
- Write a null/empty value according to the library's contract.

Negative caching is beneficial when non-existent IDs are requested frequently, but you must avoid turning tenant A's **NOT_FOUND** into a result for tenant B. When a new product is created, the relevant marker must be invalidated. Do not cache 500 errors/timeouts as if they were a valid NOT_FOUND.

## 4. The write path: the database is the primary source, Redis must keep up

Example of a writer updating a product:

~~~text
BEGIN DB transaction
  UPDATE products
  SET name = "Keyboard B", revision = revision + 1
  WHERE tenant_id = "t17" AND id = 42
COMMIT SUCCESS

After commit:
  DEL product-card:v2:t17:42
  invalidate dependent category/search projections
~~~

**Evicting after commit** avoids a request missing while the transaction is uncommitted and then loading the old version back in. However, **commit and DEL are two operations on two different systems**, not automatically inside an atomic transaction.

### 4.1. Why is deleting cache after commit still insufficient in every race?

A reader can:

~~~text
R1: Redis GET -> MISS
R1: DB SELECT -> rev10; pauses
W1: DB COMMIT -> rev11
W1: Redis DEL key -> succeeds
R1: Redis SET key rev10 -> cache revives old version
~~~

This is a **stale-fill race**. For data with strict freshness requirements, use a **cache generation/revision guard**, versioned keys, or conditional compare-and-set in a shared location; do not allow an old loader to `SET` unconditionally after invalidation.

Eviction/TTL reduces how long the old version is kept but does not automatically block stale-fill. **DB replica lag** must also be accounted for: a loader started after a new generation may still read an old revision from a replica.

### 4.2. When the writer crashes between commit and invalidation

~~~text
DB COMMIT rev11 -> succeeds
JVM crash
Redis DEL has not run
~~~

Redis may continue holding rev10. If correctness requires non-lossy invalidation, consider a **transactional outbox**: write the DB change and event in the same transaction, let a relay/CDC publish the event durably, and have a consumer retry and apply idempotent invalidation. Outbox does not make DB and Redis an atomic transaction; **commit-to-invalidation lag** must be monitored.

For information involving revoked access permissions, final transaction prices, or order-deciding inventory, you sometimes must use the authoritative source/state directly instead of trusting an asynchronous cache.

## 5. Cache key design: avoiding key collisions and data leaks

Redis does not understand the semantics of `product 42`, `tenant t17`, `locale vi-VN`, or access permissions. The application must design stable keys that include all dimensions that make the value differ.

A template:

~~~text
<application>:<cache-name>:<schema-version>:<scope>:<identifier>:<variant>

shop:product-card:v2:tenant=t17:id=42:lang=vi-VN
shop:category-list:v2:tenant=t17:category=7:sort=newest:page=0
~~~

**Properties of a good key:**

1. **No collision across tenants:** the same product ID in two tenants does not share a value.
2. **Contains context that actually affects the response:** locale, currency, feature variant, permission context if the projection depends on them.
3. **Contains no useless entropy:** timestamps, traceId, or random nonces per request drive hit rate near 0.
4. **Exposes no sensitive information:** avoid JWTs, emails, or tokens in keys/logs; canonicalize IDs.
5. **Has a schema version when value structure changes:** new deployments do not mistakenly deserialize old payloads.
6. **Considers cardinality:** arbitrary pages/filters can create very many keys and consume capacity.
7. **Has an invalidation path:** know which detail keys and list/search groups are affected when data changes.

Redis keys are binary-safe; human-observable string conventions are an application design choice. `SCAN` can help inspect incrementally in operations, but do not use `KEYS *` on a large Redis instance to scan and invalidate indiscriminately; it can cause blocking and increase load.

### 5.1. Long keys also have a cost

If 1 million entries have 200-byte keys instead of 60-byte keys, the raw key portion alone differs by:

~~~text
1,000,000 × (200 - 60) bytes
    = 140,000,000 bytes
    ≈ 133.5 MiB
~~~

This **does not yet count** Redis metadata/allocator overhead. Do not shorten keys by dropping required tenant or version segments just to save RAM. Normalize redundant parts, keep keys meaningful, and measure in practice.

## 6. TTL, expiration, and eviction: three distinct decisions

### 6.1. TTL limits the lifetime of an entry

Example:

~~~redis
SET shop:product-card:v2:t17:42 "{\"name\":\"Keyboard A\",\"revision\":10}" EX 120
TTL shop:product-card:v2:t17:42
GET shop:product-card:v2:t17:42
~~~

`EX 120` specifies a 120-second TTL from that SET. `TTL` returns the remaining time in seconds (with special values for non-existent keys or keys without expiration). Redis can remove expired keys via active and passive mechanisms; an expired key might not be physically freed immediately, but should not be served as unexpired data.

Do not infer that "120-second TTL" means the value is updated at most 120 seconds after a **DB commit** in all cases: a loader may read a stale replica, an invalidation event may be lost, and a stale value may be written late after eviction and start a new TTL.

### 6.2. Expiration and eviction are not the same

| Mechanism | Cause | Consequence |
| --- | --- | --- |
| **Expiration** | TTL ends | Key is not served; can be reloaded |
| **Eviction** | Redis needs memory per `maxmemory-policy` | Key is removed even while TTL remains |
| **Invalidation** | Application knows source data changed | Delete/version dependent keys |
| **Refresh** | Application proactively loads a new version | Can replace entry/TTL upon successful load |

A hot key can be evicted early when Redis lacks RAM. A key with 1 hour of TTL remaining can still be stale immediately when the DB changes. Do not use eviction to replace invalidation.

### 6.3. `maxmemory` and eviction policies

An illustrative configuration for a **dedicated cache Redis instance**:

~~~conf
maxmemory 512mb
maxmemory-policy allkeys-lru
~~~

Some common policies:

| Policy | General meaning | When to consider |
| --- | --- | --- |
| `allkeys-lru` | Selects keys via approximate LRU across all keys | Pure cache, uneven key access |
| `allkeys-lfu` | Considers approximate access frequency | Repeating hot set over time |
| `volatile-lru` | Considers only keys with a TTL | Redis mixes data with and without TTL; risks must be understood |
| `volatile-ttl` | Prioritizes keys with earlier expiration among those with TTL | When policy favors sacrificing nearly expired keys |
| `noeviction` | Does not automatically evict keys to make room for new writes | When eviction cannot be tolerated; write errors must be handled |

Redis eviction policies are approximate/implementation-dependent by version; do not assume `allkeys-lru` picks the **exact least-recently-used key** absolutely. Redis `maxmemory` is also **not a hard RSS/container limit**: allocator fragmentation, replication/AOF buffers, and other structures need headroom.

If Redis stores both data that **cannot be lost** and evictable cache data, separate responsibilities/instances or set an appropriate policy; do not arbitrarily set `allkeys-lru` on a Redis instance used for persistence.

### 6.4. Jitter when many keys are created simultaneously

If 50,000 keys are all SET with an exact 120-second TTL during a preload wave, they may expire nearly simultaneously. Adding controlled **TTL jitter** helps spread out miss times:

~~~text
Effective TTL = Base TTL ± jitter
Example: Base TTL 120 seconds, max jitter 10 seconds.
~~~

However, do not extend TTL beyond the **freshness bound**. With a hard 120-second constraint, you can randomly subtract TTL only rather than adding. Jitter does not prevent stampedes on **a single hot key**.

## 7. Data types and serialization: optimizing key/value in the right place

Redis supports String, Hash, List, Set, Sorted Set, and other structures. When used as an application cache, not all data must be stored as a JSON String; choose the representation by **access pattern, atomicity, payload size, TTL, and update cost**.

| Redis Type | Example | Benefits | Things to watch |
| --- | --- | --- | --- |
| String | Serialized `ProductCard` | Simple whole-DTO read/write; SET with TTL | Changing one field may require rewriting the payload |
| Hash | Fields `name`, `revision` | Read/edit individual fields via HGET/HSET | TTL is set on the **hash key**, not per field by default |
| Set | Group membership or reverse index | SADD/SMEMBERS/SREM | Membership also consumes RAM; must stay consistent |
| Sorted Set | Ranking, score, or hot-key leaderboard | Range/query by score | Must update scores; memory/command cost |
| List/Stream | Queue or event history in custom designs | Sequence/event manipulation mechanisms | Do not turn a cache value into an unbounded event log |

**A value returned by GET can be a serialized projection** in JSON/binary. Avoid storing raw ORM objects or payloads with unnecessary sensitive information; use immutable DTOs that have been checked for permissions and versions.

### 7.1. Serialization/deserialization also takes time

A single Redis GET may involve:

~~~text
1. Acquire connection/queue at the client
2. Encode key into bytes
3. Send command over network
4. Redis processes GET
5. Receive payload
6. Decode JSON/binary into DTO
7. Validate schema/revision if needed
~~~

The fact that the Redis server processes a command in a fraction of that time does not prove client-observed latency is equally small. Compressing payloads reduces network bytes for large values, but increases CPU/allocations; verify p95/p99, memory, and bandwidth via benchmarks before applying.

### 7.2. Schema versioning and deployment compatibility

If `ProductCard v1` lacks a currency field while `v2` requires it, a new JVM may mis-decode old values or use incorrect defaults. You can:

- Include `v2` in the cache name/key prefix.
- Use versioned DTOs/serializers and verified backward compatibility.
- Accept a bounded wave of misses when switching key versions.
- Set TTL/cleanup for old namespaces; do not run broad `KEYS` scans to wipe all of Redis.

Do not use Java native serialization for arbitrary objects from untrusted sources; serializer choice must balance safety, schema evolution, performance, and operability.

## 8. Spring Boot and Redis CacheManager: from annotations to Redis

The Spring Cache abstraction allows declarative caching on service methods; **RedisCacheManager** implements cache operations using Redis instead of keeping values in the Java heap. An illustrative configuration for **a cache storing only `ProductCard`**:

~~~java
@Configuration
@EnableCaching
public class RedisCacheConfig {

    @Bean
    public CacheManager productCardCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisSerializer<ProductCard> serializer =
            new Jackson2JsonRedisSerializer<>(ProductCard.class);

        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "shop:v2:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(serializer));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", config))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

The example assumes Spring Boot/Spring Data Redis and corresponding imports. APIs may differ between versions; cross-check against the exact version used in your project. Only the `productCard` cache is declared here so the typed serializer does not mis-decode DTOs from other caches. If there are multiple cache names and value types, configure each cache separately or use a safely reviewed serializer/schema strategy.

Key points to understand:

- `entryTtl(Duration.ofMinutes(2))` creates a TTL for entries stored by the manager; TTL does not replace post-database-commit invalidation.
- `disableCachingNullValues()` avoids caching nulls through this manager; negative caching must be designed with a dedicated marker if needed.
- `computePrefixWith(...)` partitions the cache name/schema, reducing key collision risk across applications.
- A typed serializer must match the actual DTO, format, and schema version; do not use polymorphic deserialization from untrusted payloads without type restrictions.
- A `RedisCacheManager` bean is a **remote** cache; the app still needs connection settings, credentials, timeouts, and SSL/TLS if required by the environment.

### 8.1. Reading in a service with `@Cacheable`

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCardCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductCard getCard(String trustedTenant, long productId) {
        return repository.findCard(trustedTenant, productId);
    }
}
~~~

With `trustedTenant = "t17"` and `productId = 42`, the key part generated by SpEL is `t17:42`; the manager will still apply the cache prefix/serializer before sending to Redis. **Do not manually prepend the prefix a second time** when evicting or when using `StringRedisTemplate` manually.

Constraints:

- The tenant must come from trusted authentication/authorization; a parameter is not proof that the caller is authorized to read.
- A cache hit can **bypass the method body**; all permission checks must occur on the hit path as well, for example before calling the cached method or at the read layer.
- Proxy-based Spring caching can be **bypassed by self-invocation** from within the same bean containing the method.
- `sync = true` may coordinate loading the same key depending on the provider, but does not automatically create a distributed lock/transaction protecting all JVMs.
- If a cached object is mutated after being returned, the side effect depends on the serializer and cache tier; it is best to use immutable DTOs and avoid mutating shared state.

### 8.2. When not to use simple annotations

`@Cacheable` works very well for a read method with a clear cache key and TTL. However, when the application needs **batch MGET**, multiple projections in one request, generation/revision-guarded puts, multi-tier L1+L2, or cluster-wide loader limits, a **dedicated cache service/adapter** is usually easier to control.

Do not assume that declaring both `CaffeineCacheManager` and `RedisCacheManager` inside `CompositeCacheManager` gives you a two-tier cache. Composite picks the manager that provides a cache by name; it **does not automatically** perform L1→L2→DB lookup, multi-tier population, or cross-JVM invalidation.

## 9. Network latency: a Redis HIT is not equal to local RAM access

A Redis request can incur:

~~~text
T_get_from_client =
    connection acquisition / queue wait
  + encode command
  + network request RTT component
  + Redis server queue / execution
  + network response transfer
  + decode value
~~~

If an endpoint calls 10 **sequential** Redis GETs, even if all 10 hit, the application must wait for multiple network round trips. With a hypothetical 2 ms test RTT, 10 network round trips alone can be roughly 20 ms, not counting serialization, server queuing, and application code.

### 9.1. MGET when multiple keys are known

~~~redis
MGET shop:product-card:v2:t17:42 shop:product-card:v2:t17:43
~~~

`MGET` returns results in the exact order of input keys, including nil for non-existent keys. One command replacing multiple sequential GETs can reduce network round trips. However:

- Large total values incur bandwidth and codec costs.
- A single MGET is **not** a transactionally consistent snapshot with the database.
- In **Redis Cluster**, keys in a multi-key command typically must share the same hash slot; the client may need to group them or choose separate pipelining/GETs.
- Missed keys in a batch need a bounded DB batch fallback path, without firing thousands of concurrent DB reads.

### 9.2. Pipelining is not a transaction

~~~text
Client sends GET keyA
Client sends GET keyB
Client sends GET keyC
Client receives responses A, B, C according to command results
~~~

Pipelining reduces **how often the client waits for a response before sending the next command**. Redis still executes the commands, and they **do not automatically become an atomic transaction**. When keys reside on different slots/nodes, a Redis Cluster-aware client is needed to route appropriately.

Avoid unbounded pipelines/batches: buffers, bytes on the wire, and command queues can push p99 up, even when RTT count decreases.

### 9.3. Measure from the application, not only from the Redis server

A Redis server executing GET very quickly while the client sees 20 ms can be caused by:

- Waiting on the client connection pool or event loop.
- Cross-region RTT, network congestion, packet retransmission.
- TLS/proxy/sidecar overhead.
- Large payloads and heavy deserialization.
- Redis Cluster MOVED/ASK redirects, failover, or queuing.
- JVM CPU/GC when reloading values.

**Total request percentiles do not equal the sum of individual Redis call percentiles.** Use end-to-end traces and per-cache-branch histograms to find the critical path.

## 10. Redis deployment: single node, replication, Sentinel, and Cluster

Redis operates as a remote service, so the architecture of the **Redis deployment** directly affects availability, latency, and how misses/failovers are handled. Common models must be distinguished:

| Deployment Model | Key Characteristics | Priorities or Limitations |
| --- | --- | --- |
| Single Redis instance | Simple, single keyspace on one node | Easy for test operations, but single point of failure |
| Primary and replica | Replica receives updates from primary, can serve reads if configured | Replication is usually **asynchronous**; replica can lag |
| Redis Sentinel | Monitors and supports failover for primary/replica deployments | High availability; does not automatically shard keys |
| Redis Cluster | Partitions keys by hash slot across multiple primaries, optional replicas/failover | Scales data/load; client must be cluster-aware |

### 10.1. Replication does not turn a cache into a strongly consistent store

When a primary writes a cache entry and a replica has not caught up, a read routed to the replica can see an **old entry** or not see the new entry yet. Failover during an incomplete replication window can also cause recent cache updates to be missing on the promoted primary.

For a **reconstructible cache**, losing an entry can be tolerated as a MISS, provided the source database remains accurate and the application has bounded reloading. However, **reviving a stale value** after failover is more dangerous than a miss. Design keys/revisions, read sources, and invalidation for the specific consistency contract.

Do not treat enabling AOF/RDB persistence or replication acknowledgment commands as a unified transaction between the source DB and Redis. The Redis cache still does not inherently know which business data has committed.

### 10.2. Redis Cluster and hash slots

Redis Cluster distributes keys across slots. Some multi-key operations or scripts require all involved keys to be in the **same hash slot**. Redis hash tags can be used:

~~~text
product:{t17:42}:summary
product:{t17:42}:price
product:{t17:42}:epoch
~~~

The `{t17:42}` substring places these keys in the same slot; useful for multi-key commands or scripts checking generation and putting atomically in the same slot. However, using `{tenant=t17}` for **every key** of a very large tenant can create a **hot slot** and unbalance load distribution. Hash tags are a tool to balance carefully, not a mandatory rule for every key.

During slot migration or failover, clients can encounter `MOVED`/`ASK`; use a cluster-aware client, topology refresh, timeouts, and bounded retries. Do not retry infinitely within an API latency budget.

### 10.3. Caches need a plan for Redis failures

If Redis stops responding, a naive "catch exception, query DB" design can turn 10,000 Redis requests/second into 10,000 DB requests/second and take down the database as well.

You need:

1. Short Redis **timeouts** reasonable relative to the request deadline.
2. A bounded **retry budget**, with backoff/jitter when retrying truly makes sense.
3. A **circuit breaker** when Redis is unavailable to avoid every request waiting on long timeouts.
4. A **bulkhead/concurrency limit** for the DB fallback path.
5. Per-key **single-flight** and cluster-wide load coordination when needed.
6. Separation between data **allowed to be served boundedly stale** and data **required to be read fresh from source**.
7. Tests for failover, network partition, timeout, and miss bursts before production.

Do not "fail open" with revoked access permission data or official prices that are stale outside contract.

## 11. Multi-instance invalidation: Redis L2 and Caffeine L1 copies

When Redis is the **sole shared cache**, a DEL on Redis causes subsequent GETs from JVMs sharing that key to see MISS (assuming no loader writes back stale data and replication consistency is appropriate). However, if each JVM also has Caffeine L1:

~~~text
JVM A: Caffeine L1 has product 42, rev10
JVM B: Caffeine L1 has product 42, rev10
Redis L2: product 42, rev10

Writer A: DB COMMIT rev11 -> Redis DEL product42

JVM B: Caffeine L1 HIT rev10
        (does not ask Redis so it does not know Redis deleted it)
~~~

**Evicting Redis L2 does not automatically invalidate Caffeine L1.** A strategy is required:

- **Publish invalidations to all JVMs** so they evict local keys.
- Use bounded L1 TTLs low enough to satisfy the freshness contract.
- Store/cache **generation/revision**, re-reading a sufficiently fresh watermark when needed.
- When a subscriber disconnects, **temporarily stop trusting L1** and replay/reconcile/clear in a controlled manner.
- Do not use L1 for data whose business freshness cannot be guaranteed.

### 11.1. Redis Pub/Sub: fast but no replay

~~~redis
PUBLISH cache:invalidate "{\"tenant\":\"t17\",\"id\":42,\"rev\":11}"
SUBSCRIBE cache:invalidate
~~~

Redis Pub/Sub broadcasts directly to currently connected subscribers; an offline subscriber **does not receive** missed messages upon reconnecting. Using Pub/Sub as a fast notification channel is fine, but if **missing events is unacceptable**, you need a durable stream/broker, revision checks, or safe clear/reconciliation on reconnect.

**Redis Streams** retain history with IDs and can be replayed within retention limits, but a consumer group distributes messages among consumers in the **same group**, rather than broadcasting to all JVMs automatically. Systems with multiple L1 caches must choose an appropriate fan-out and checkpointing mechanism; do not confuse a work queue with notification broadcast.

### 11.2. Redis L2 also needs a freshness policy

A listener receiving an event and evicting Caffeine L1 does not prove Redis L2 has been deleted, especially if a writer crashed after DB commit or the listener only deleted locally. Define **who is responsible for invalidating L2**, how to recover if side effects fail, and how to ensure every reader sees the current version.

For list/search data, an update event may need to delete **detail keys and lists containing the record in its before/after states**. Deleting only product detail is insufficient if category or filter attributes changed.

## 12. Cache stampede: shared Redis does not guarantee a single loader

A Redis MISS is shared across all JVMs, but without coordination, every JVM can still independently query the DB for the same key. Redis **does not automatically execute a source loader** on a missed `GET`.

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as Database
    A->>R: GET hot-key
    B->>R: GET hot-key
    R-->>A: MISS
    R-->>B: MISS
    A->>D: SELECT hot-key
    B->>D: SELECT hot-key
    D-->>A: value
    D-->>B: value
    A->>R: SET value TTL
    B->>R: SET value TTL
~~~

The problem escalates if each JVM has dozens of concurrent loader threads and all miss together after TTL expiry or invalidation. The result is a **cache stampede**, DB pool saturation, allocation churn, and tail latency p99 spikes.

### 12.1. Load-shedding mechanisms

| Measure | Solves | Limitation |
| --- | --- | --- |
| Local single-flight | Coalesces same-key loaders within one JVM | Does not automatically cover other JVMs |
| Distributed loader coordination | Reduces number of loaders cluster-wide | Locks/leases need timeouts, fencing |
| TTL jitter | Avoids many keys expiring simultaneously | Does not automatically block a single hot-key stampede |
| Early refresh | Refreshes key before hard expiry | Can create a refresh storm without a budget |
| Bounded DB fallback | Protects source when Redis fails | May need to return errors/fail fast |
| Reasonable negative caching | Avoids repeated DB queries for non-existent keys | Needs invalidation and short TTL |

A distributed lock in Redis such as:

~~~redis
SET lock:product:t17:42 owner-token-123 NX PX 3000
~~~

is only a basic example of **acquiring temporary loading ownership**. When releasing the lock, compare the owner token before deleting (via an appropriate atomic script), because the lease may have expired and another client may now own it. A lock also does not prevent **an old leader from waking up and putting a stale snapshot**: a generation/revision guard or fencing at the write target is needed.

### 12.2. Do not serve stale arbitrarily when the source is overloaded

Stale-while-revalidate and stale-if-error can reduce waiting requests, but only when the data type permits a **clearly defined** stale window. For access permission state, checkout pricing, or transactional inventory, the authoritative business source must remain decisive.

## 13. Security and authorization: shared cache does not mean public data

Redis is a network service. When moving values from JVM heap to a shared cache, who can read values depends on **network boundaries, credentials, ACLs, and application security policies**.

### 13.1. Deployment principles

1. **Do not expose Redis directly to the public Internet**; use private networking, firewalls/security groups, and restrict allowed clients.
2. **Authentication and ACLs** as needed; do not use a shared Redis admin account across all services unnecessarily.
3. **TLS** when infrastructure/policy requires it, with proper certificate verification; do not arbitrarily disable secure connection checks.
4. **Restrict command and keyspace permissions** per application where feasible; Redis ACLs do not replace business authorization.
5. **Do not store unnecessary tokens, passwords, or PII** in keys/values/logs. If sensitive content must be cached, set appropriate TTL, access controls, retention, and encryption.
6. **Avoid dangerous operational commands** like `FLUSHALL`, `FLUSHDB`, Redis config commands, or full keyspace scans in application account permissions.
7. **Set quotas/rate limits and memory budgets** so one application cannot evict another application's entries.
8. **Monitor access and errors**: authentication failures, unusual connections, response times, and key cardinality.

A tenant ID in the key is still insufficient if the API allows a user to pass someone else's tenant ID. **Cache key scope must be derived from authenticated context**, and cache hit paths must also enforce authorization checks.

### 13.2. Do not turn source errors into normal cache misses

| Situation | Classification | Handling Approach |
| --- | --- | --- |
| Redis lacks key | MISS | Read source if allowed, attempt to populate |
| Redis timeout/disconnect | ERROR | Apply timeout, retry budget, bounded fallback |
| Payload fails schema | INVALID CACHE VALUE | Discard/refresh entry per policy, record metric |
| DB returns no record | NOT_FOUND | Can negative-cache with proper tenant/TTL |
| DB timeout or 5xx error | SOURCE ERROR | Do not cache as a valid NOT_FOUND |
| No view permission | FORBIDDEN | Do not fetch values from another tenant/user's cache |

**Redis not responding** differs from **Redis returning nil**. Merging both into MISS and opening an unbounded DB load path can quickly let a Redis issue overwhelm the database.

## 14. Operating a Redis cache: which metrics prove it helps?

A cache with a 99% hit rate can still drag API p99 up if Redis is across a distant network, the client pool congests, or the 1% MISS must read a very slow DB. Hit rate can also be high while data is stale due to lost invalidations.

### 14.1. Metric groups to monitor

| Group | Metric or Measurement | Purpose |
| --- | --- | --- |
| Cache path | L1 hit, L2 hit, miss, error by cache name | Distinguish fast/slow paths |
| API | p50/p95/p99, timeouts, 5xx | Actual user experience |
| Redis client | GET/SET/MGET duration, pool wait, retries | RTT from JVM, not just server time |
| Redis server | CPU, `used_memory`, `used_memory_rss`, fragmentation | Health and capacity |
| Keyspace | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Node-level cache expiry/eviction |
| Source | DB read QPS, query p95/p99, pool saturation | Actual queries saved |
| Consistency | Commit→invalidation lag, stale-read SLO, stale-fill rejected | Is cache accurate and fresh enough? |
| Stampede | Loader concurrency, single-flight suppressed, fallback QPS | Do miss bursts overload the source? |
| Cluster/HA | Replica lag, failover, MOVED/ASK, connection resets | Routing and stale risk |
| Cost | Redis RAM, network bytes/s, L1 heap, refresh QPS | Optimize beyond latency alone |

Redis `keyspace_hits` and `keyspace_misses` are **Redis instance-level** counters and do not reflect the hit rate of `productCard` in a multi-application system. Instrument at the cache adapter to separate **cache name/tier/outcome**, including errors; avoid high-cardinality metric labels like `productId` and `eventId`.

### 14.2. Useful inspection commands

~~~redis
INFO stats
INFO memory
INFO clients
INFO commandstats
SLOWLOG GET 10
MEMORY USAGE shop:product-card:v2:t17:42
TTL shop:product-card:v2:t17:42
~~~

`MEMORY USAGE` helps estimate memory for **one Redis key**, not an operation to run on every GET. `SLOWLOG` shows server-side processing time for slow commands per configuration; it **does not measure full RTT, connection waiting, or client codecs**. `MONITOR` has high overhead and can expose data; use only very cautiously in authorized environments.

### 14.3. End-to-end trace analysis

~~~text
GET /products/42/overview            108 ms
  auth/route                           3 ms
  Redis GET productCard                7 ms
    wait for client connection         5 ms
    network/command                    2 ms
  DB fallback                         83 ms
    connection wait                   50 ms
    SQL query                         33 ms
  codec + response                    15 ms
~~~

These numbers are **illustrative**, not benchmark results. In this trace, a fast Redis server alone is not enough to make the API fast; DB pool wait is a major component. Use histograms covering all requests, including timeouts/errors, to calculate overall API percentiles. **Do not average p99 across JVMs to produce a cluster-wide p99**; aggregate raw samples or compatible histograms.

### 14.4. A source load reduction calculation

Suppose there are 2,000 GET API calls/sec, and before Redis each GET queried the DB once. After caching, 95% HIT is measured by the application:

~~~text
Baseline DB reads ≈ 2,000/sec

After caching, if each MISS calls the DB once:
    DB reads ≈ 2,000 × 5% = 100/sec

DB reads avoided ≈ 1,900/sec
~~~

This is an **estimate based on assumptions**, excluding joins, batch queries, retries, or duplicate loaders. Verify with actual DB QPS, Redis memory/CPU/network bytes, and API p95/p99. **Maximizing hit rate with overly long TTLs** is not a valid optimization if stale reads exceed business requirements.

### 14.5. User-impact-based alerts

Prioritize alerts based on:

- API timeouts/5xx, percentage of requests exceeding latency SLO.
- DB QPS/pool wait spikes after cache misses/Redis outage.
- Redis client latency spikes, connection errors, and retry storms.
- Increasing `evicted_keys` while hit rate drops or Redis memory nears threshold.
- Cache invalidation lag or stale reads exceeding freshness SLO.
- One Redis node/slot unusually hot compared to others.

Investigate using **both application metrics and Redis metrics**, not just a single server metric.

## 15. Testing: a Redis HIT does not mean the system is correct

A practical test suite must cover cache hits, misses, exceptions, TTL, memory pressure, multi-instance behavior, and data changes while a loader is running. **Do not merely assert that `@Cacheable` causes the repository to be called fewer times**.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Cold cache | Empty Redis | Reads sufficiently fresh DB and populates correct key/TTL |
| Repeat hit same key | Send two GETs in same scope | Avoids unnecessary DB queries |
| Two tenants with same ID | t17 and t18 both have product 42 | Do not share values or permissions |
| Cache schema update | DTO v2 encounters v1 entry | Does not mis-deserialize or leak data |
| TTL expiry | Wait/control TTL in test | Expired entry is not returned out of contract |
| Memory eviction | Test Redis near `maxmemory` | Safe miss/fallback; do not treat eviction as DB corruption |
| Invalid ID | Many requests to non-existent ID | Proper tenant/TTL negative caching; do not cache timeouts |
| Commit then invalidate | Writer commits rev11 | Required detail/list keys become invalidated |
| Transaction rollback | DB update fails/rolls back | Do not use cache to publish uncommitted state |
| Stale-fill after evict | Loader rev10 paused; commit rev11 + evict then resume | Guard rejects put of rev10 |
| Replica lag | Read replica returns lower rev than requiredRevision | Do not populate old data into new generation |
| Concurrent hot miss | 100 GETs on same key | Duplicate DB loads are bounded |
| Redis timeout | Drop connection | Budgeted retries, fallback does not crush DB |
| Redis failover | Switch primary in staging | Client reconnects, does not retry infinitely |
| L1 misses invalidation | JVM B offline when A publishes event | B does not return stale past SLO upon recovery |
| Cross-slot MGET | Multi-key on Redis Cluster across slots | Client handles per design without assuming one round trip |
| Large payload | Entry of several hundred KiB | Byte/batch limits, codec, and memory are measured |
| Multi-JVM prewarm | Nodes start together | Cluster-wide DB load does not multiply unboundedly |

### 15.1. Using barriers to force stale-fill

A race cannot be proven with just two random threads. Use `CountDownLatch` to force ordering:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Preload/loader path in test:
long observedGeneration =
    cacheCoordinator.currentGeneration("t17", 42L);
ProductCard old = repository.loadFromPrimary("t17", 42L);

loadedOld.countDown(); // Read old snapshot and generation.

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, observedGeneration, old);
~~~

Coordinator thread:

~~~text
1. Wait on loadedOld with timeout.
2. Writer updates DB rev11 and really COMMITs.
3. Confirm Redis invalidation/generation changed.
4. Trigger allowPublish.countDown().
5. Assert accepted == false and subsequent request reads valid version.
~~~

`cacheCoordinator` is an application-defined adapter; `putIfGenerationMatches` must **check and put atomically** in the shared store, e.g., a Redis Lua script with keys in the same hash slot if using Redis Cluster. The code snippet is a test skeleton, not a standalone runnable Java class.

In Spring integration tests, `@Transactional` test methods usually roll back automatically, preventing `@TransactionalEventListener(AFTER_COMMIT)` listeners from running. Use a real committed transaction via `TransactionTemplate` or an equivalent mechanism to verify ordering.

### 15.2. Benchmarking across different states

Use the same workload and data when comparing:

~~~text
A. No cache, DB only
B. Redis cache-aside
C. Redis + Cluster-aware MGET/pipeline
D. Caffeine L1 + Redis L2, with invalidation strategy
~~~

Collect API p50/p95/p99, DB QPS, Redis client RTT/QPS, application-level cache hit/miss, network bytes, Redis memory, GC, and stale reads. Test separately:

- **Warm steady-state** with clear hot/cold keys.
- **Cold start** and multi-JVM rolling deploys.
- **TTL boundaries** when many keys expire.
- **Burst read/write** and concurrent updates.
- **Redis timeout/failover/replica lag**.
- **L1 subscriber event loss** if using near-cache.
- **Memory pressure/eviction** and large payloads.

Do not mix phases and draw conclusions from average latency alone. If timed-out requests are excluded from histograms, the p99 of successful requests can look artificially good.

## 16. Comprehensive Lab: Designing Redis as a Remote Cache

Build a small service with Spring Boot, a database as the authoritative source, and Redis as the shared cache:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

### Implementation Steps

1. **Measure baseline:** run without cache, measure DB query QPS and API p95/p99 across hot/warm/cold keys.
2. **Design keys:** include tenant ID, resource ID, schema version, and locale/filters if they affect values; expose no tokens/PII.
3. **Add Redis cache-aside:** define DTO, serializer, TTL, MISS/ERROR, and clear negative caching.
4. **Write a safe write path:** commit DB then invalidate detail and dependent lists/searches, including **both old and new categories**.
5. **Test event loss:** writer crashes after commit but before Redis DEL; use outbox/retries or verify versions per freshness contract.
6. **Prevent stale-fill:** a loader starting before invalidation must not put an old snapshot into a new generation.
7. **Test concurrent misses:** same hot key across multiple JVMs; use single-flight/budgets to avoid flooding DB.
8. **Compare network costs:** benchmark N sequential GETs against MGET/pipelining on real keys, accounting for Redis Cluster constraints.
9. **Bound memory:** configure Redis cache instance, TTL, eviction policy, and measure `used_memory`, `evicted_keys`, key cardinality.
10. **Test multi-tier:** add capacity-bounded Caffeine L1, L1 invalidation mechanism, and behavior on Pub/Sub disconnect.
11. **Fault injection:** Redis timeout, retry budget, failover, replica lag, and large payloads; verify source fallback is not flooded.
12. **Write report:** compare API p99, DB QPS, Redis client latency, memory/network cost, and freshness; choose architecture by measurement, not technology hype.

### Self-Check Questions

- What does Redis share across multiple JVMs that local Caffeine does not automatically share?
- Does a missed Redis `GET` automatically call SQL?
- Why should a Redis cache not be the source of truth by default?
- Why can a key containing only product ID be wrong in a multi-tenant system?
- Is `maxmemory` a hard limit on RSS/container memory?
- How do TTL, eviction, and invalidation solve three different problems?
- Why can post-commit eviction still allow an old loader to put stale data back?
- If the JVM crashes after DB commit and before eviction, at which step does an outbox help?
- Does `@Cacheable` automatically provide distributed locks and transactions with the DB?
- When should MGET be used versus pipelining? What constraints exist in Redis Cluster?
- Where can Redis replica lag break cache freshness?
- Why does Redis Pub/Sub not replay messages to offline subscribers?
- If Redis L2 has evicted a key, why can another JVM still hit a stale Caffeine L1?
- When Redis is unavailable, why can falling back every request to the DB cause a cascading outage?
- Which metrics show that Redis **truly** reduces p99/DB QPS without increasing stale reads?

**Conclusion:** In a remote cache architecture, **Redis is a network-shared tier** that helps multiple JVMs reuse read results and reduce data source load. This benefit comes with **RTT, serialization, memory/eviction, failover, asynchronous invalidation, and cache stampedes**. Using Redis properly means designing cache keys, TTLs, access controls, consistency, population paths, and error handling — not merely adding `@Cacheable`. Only when tracking API p95/p99, DB QPS, Redis latency, memory, and freshness together can a DATA_CACHING system reduce latency and source load while protecting correctness, freshness, and capacity.
