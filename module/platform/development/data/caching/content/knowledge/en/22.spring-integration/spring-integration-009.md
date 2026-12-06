# Controlling Library Sizing, Connections, and Execution Threads

> **Chapter:** Spring Integration  
> **Module:** `DATA_CACHING`

## 1. Caches Make Reads Faster, So Why Can the System Still Bottleneck?

A Spring Boot application runs across 12 instances using **Caffeine L1** in each JVM and **Redis L2** as a shared cache. The team sees hit rates climb from 60% to 90% after raising the TTL. Yet during a rollout, the system experiences:

- Rapidly growing JVM heap, long GC pauses, and worsening API p99.
- Requests piling up waiting for Redis connections or Redis replies during network glitches.
- Cache refresh tasks saturating the executor, slowing unrelated critical work.
- Cold caches across instances triggering a surge of database loaders.
- Responses that succeed in isolated tests yet time out or serve stale data under load.

There is no contradiction here: **a high cache hit rate does not prove the system uses resources efficiently or returns accurate data**. When integrating caching libraries into Spring, constrain at least **three distinct resources**:

1. **Sizing:** entry counts, payload sizes, heap/native/Redis memory, and GC overhead.
2. **Connections:** sockets/client connections, connection acquisition waits, Redis network/CPU, timeouts, and recovery.
3. **Execution threads:** request threads, executor threads, pending futures, queues, concurrent loaders, and origin limits.

In **DATA_CACHING**, caching cuts latency and origin load while safeguarding correctness, freshness, and capacity. Cache keys, TTLs, eviction, invalidation, stampede defenses, distributed caching, **Caffeine**, **Redis**, and **Spring Cache** achieve their goals only alongside measurable, tested **resource budgets**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish cache `maximumSize`, `maximumWeight`, Redis `maxmemory`, and memory retained by in-flight operations.
2. Explain how Spring Data Redis and Lettuce manage connections, and when connection pools are actually used.
3. Identify whether data loading runs on request threads or executors, along with blocking and unbounded-queue risks.
4. Apply timeouts, bulkheads, queue bounds, rejection policies, and concurrency limits to protect databases and Redis.
5. Estimate memory and concurrency using realistic workloads, then validate with load tests.
6. Configure Caffeine, `RedisCacheManager`, and Spring apps with explicit limits.
7. Analyze cache stampedes, Redis outages, restarts, and invalidation races.
8. Measure API p95/p99, cache hits/misses, Redis latency, JVM GC, pool waits, and origin QPS across tiers.

## 2. Resource Map of a Single Read

```mermaid
flowchart TD
    A[HTTP Request] --> B[Spring service / Cache interceptor]
    B --> C{Caffeine L1 hit?}
    C -- Yes --> D[Return value]
    C -- No --> E[Redis client / connection]
    E --> F{Redis L2 hit?}
    F -- Yes --> G[Deserialize / populate L1]
    G --> D
    F -- No --> H[Source loader / concurrency bulkhead]
    H --> I[(Database or Origin API)]
    I --> J[Serialize / put L2 and L1]
    J --> D
    E -.-> K[Network, pool wait, timeout]
    H -.-> L[Thread / executor / pending queue]
    C -.-> M[JVM heap / eviction / GC]
    F -.-> N[Redis memory / CPU / key eviction]
```

This diagram depicts a **two-tier cache-aside model**. Spring Cache does not automatically link Caffeine L1 → Redis L2 merely by naming two `CacheManager` beans identically. Multi-tier read paths need a **cache adapter or service coordinator** governing lookup, fill, invalidation, and error handling.

Each request accumulates several latency components:

```text
T_request ≈ T_queue_wait + T_cache_lookup + T_source_if_miss
            + T_serialization + T_application
```

Each term can involve **distinct queues or executors**, some running concurrently or bounded by deadlines. This decomposition helps analyze bottlenecks rather than serving as an exact formula for every code path.

### 2.1. Three Budgets Must Be Set Independently

| Budget | What Is Bounded? | If Unbounded |
| --- | --- | --- |
| Cache footprint | Entry count, bytes/weight, TTL, admission | Heap/GC/OOM or constant Redis evictions |
| Connections | Sockets, pool size, acquisition wait, pending commands | Socket exhaustion, timeouts, tail latency |
| Execution | Active loaders, threads, queues, outstanding futures | Thread starvation, retry storms, origin overload |

**One budget never substitutes for another.** `maximumSize(20_000)` does not cap concurrent loaders. A Redis pool `max-active=16` does not limit requests queued for the DB. An executor `maxPoolSize=8` does not cap memory consumed by millions of pending futures in an unbounded queue.

## 3. Caffeine: Bounding Entry Counts and Weights

A local Caffeine cache typically configures:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(30_000)
    .expireAfterWrite(Duration.ofSeconds(90))
    .recordStats()
    .build(repository::loadView);
```

`ProductKey`, `ProductView`, and `repository` are application-defined types.

### 3.1. `maximumSize` Is Not a RAM Limit

`maximumSize(30_000)` sets an **entry-count budget** enforced by Caffeine's eviction policy. It does not guarantee:

```text
RAM_used = exactly 30,000 × a fixed entry size
```

An entry may span tens of bytes, a few KiB, or multiple MiB. Heap usage also includes keys, Java object headers, references, internal cache tables, serializer buffers, and live request objects.

Example: 80,000 entries averaging 1 KiB of payload:

```text
80,000 × 1,024 bytes = 81,920,000 bytes ≈ 78.1 MiB payload
```

Across eight JVMs holding roughly the same working set:

```text
8 × 78.1 MiB ≈ 625 MiB payload across all JVMs
```

That excludes overhead and in-flight loading requests. Local Caffeine is not shared memory across replicas.

### 3.2. Use `maximumWeight` When Entry Sizes Vary Widely

When values are variable-length `byte[]`, a weigher approximates payload weight:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, byte[]> payloads = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) ->
        Math.max(1, value.length))
    .recordStats()
    .build();
```

This budgets roughly **64 MiB of byte-array payload weight**, **not 64 MiB of absolute heap**. Weighers do not measure retained heap size; key overhead, cache metadata, temporary buffers, and object graphs sit outside this number.

**Values must stay immutable in size and content** while cached. Mutating a `byte[]` after `put` or growing an internal collection does not automatically update the stored weight. Use immutable values or replace entries with new objects.

### 3.3. Values Exceeding the Budget

Deserializing a single 100 MiB payload still triggers peak allocation and GC pressure **before the policy evicts or rejects storing it** in a 64 MiB weighted cache. Bounded caches do not prevent all loader allocations.

Add complementary guards:

- Maximum result size limits at the loader/serializer layer.
- Admission policies rejecting oversized payloads or one-hit queries.
- Concurrency caps on loaders to limit total in-flight bytes.
- Explicit error/fallback handling when payloads exceed budgets.
- Monitoring GC pauses, allocation rates, live heap, and RSS rather than only entry counts after eviction.

### 3.4. TTL Is Not a Complete Capacity Control

Long TTLs improve hit rates while letting stale values linger; short TTLs induce cold misses and stampedes. `expireAfterWrite`/`expireAfterAccess` bound entry age; `maximumSize`/`maximumWeight` bound capacity.

Pair **freshness-appropriate TTLs** with **working-set-appropriate capacity**. Never stretch TTLs indefinitely just to hit a target hit ratio while serving outdated business data.

### 3.5. Logical Expiry vs. Memory Reclamation

Expired entries stop being served as valid hits immediately, yet may not be reclaimed from memory instantly; Caffeine runs maintenance amortized across cache operations and scheduler cycles. `estimatedSize()` is not an exact count of unexpired entries at every microsecond.

In tests, inject a fake `Ticker` and call `cache.cleanUp()` when verifying maintenance. In production, **never call `cleanUp()` on every request** to force instant memory reclamation.

## 4. Multiple Caffeine Regions: Whose Quota Is It?

Spring example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
class LocalCacheConfig {
    @Bean
    CacheManager localCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews", "categoryTree");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(90))
            .recordStats());
        return manager;
    }
}
```

Here `productViews` and `categoryTree` are independent native caches using **the same builder policy**; `maximumSize(30_000)` is **not** a shared 30,000-entry pool divided across both regions.

With 20 regions at 30,000 entries each, total capacity far exceeds a naive "30,000 entries app-wide" assumption. Document **per-region and per-JVM budgets**, or register distinct native caches per region where supported.

### 4.1. Example Budget Table

| Region | Target Size | Illustrative TTL | Notes |
| --- | ---: | --- | --- |
| `productViews` | 25,000 entries/JVM | 90 seconds | Moderate payload; high repeat reads |
| `categoryTree` | 2,000 entries/JVM | 10 minutes | Values can be large; measure weight |
| `searchPreview` | 5,000 entries/JVM | 20 seconds | High cardinality, many one-hit keys |
| `missingProductIds` | 2,000 entries/JVM | 10 seconds | Negative cache; invalidate on create |

Numbers merely **illustrate budget allocation**, not recommended defaults. For large `categoryTree` entries, an **estimated byte/weight quota** beats an entry-count quota.

### 4.2. Namespaces Are Not Resource Isolation

Separate region names organize policies and metrics. They **do not create isolated heaps**, separate GC pools, or stop multiple regions from competing for JVM resources. Even a tiny-quota Caffeine region can strain the JVM if its loader allocates huge temporary objects.

## 5. Redis: Memory Limits Live Outside the JVM Heap

Redis L2 stores entries on Redis servers/shards rather than inside the application JVM heap. Even so, the JVM retains:

- Encoded command buffers and serialized values.
- Response buffers and deserialized objects.
- Pending commands/futures.
- Connection/client metadata and temporary allocations.

Meanwhile, the Redis server retains:

- Keys, values, and internal data structures.
- Replication/AOF and persistence overhead per configuration.
- Client input and output buffers.
- Server metadata and allocator fragmentation.

### 5.1. `maxmemory` and Eviction Policies Differ from Caffeine Region Weights

`maxmemory` caps memory usage for a Redis instance/node; `maxmemory-policy` decides how Redis frees space or rejects writes. It is **not a per-`cacheNames` Spring quota**.

```text
Redis node A:
    productViews::*        600 MiB
    categoryTree::*        300 MiB
    other-app-cache::*     400 MiB
    client buffers / overhead ...
```

All namespaces share node memory budgets. Redis Cluster shards keys across slots, and individual nodes can saturate/evict unevenly even when sibling nodes have free RAM.

### 5.2. TTL and Eviction Can Still Overload the Origin

As Redis memory pressure climbs:

```text
Redis evicts hot keys
    ↓
L1 misses or newly started JVMs still cold
    ↓
Redis L2 misses
    ↓
DB/API load spikes
    ↓
Response times rise and more loaders stay in-flight
```

Redis eviction is not merely a memory counter: it directly alters **origin QPS and concurrency pressure**. When memory is insufficient, enlarging connection pools treats nothing—it lets even more concurrent traffic hammer the origin.

### 5.3. Redis Metrics Worth Reading

- `used_memory`, `used_memory_rss`, and memory fragmentation ratio per node.
- `maxmemory` and active eviction policy.
- `evicted_keys`, `expired_keys`, and keyspace hits/misses **over consistent windows**.
- Connected clients, blocked clients (if any), and input/output buffer sizes.
- CPU, network bandwidth, command latencies, and error rates.
- Replication lag, Redis Cluster shard/slot skew, and failover events.

**Never attribute all Redis memory growth solely to cached values**; client buffers, replication backlogs, persistence, and allocator overhead all contribute. Never let cluster-wide averages hide one overloaded hot primary shard.

## 6. Redis Connections: Never Assume "One Connection Per Request"

In Spring Data Redis, connection management depends on:

- Active driver (**Lettuce** or **Jedis**) and its version.
- How `RedisConnectionFactory` is configured.
- Standard commands vs. blocking commands, pipelines, or transactions.
- Standalone, Sentinel, or Redis Cluster topology.
- Whether connection pooling or shared native connections are active.

### 6.1. Lettuce and Shared Native Connections

In common Spring Data Redis setups, `LettuceConnectionFactory` **shares one multiplexed native connection for regular Redis operations**. Because Lettuce multiplexes commands asynchronously over that connection, do not assume:

```text
1,000 concurrent HTTP requests = 1,000 Redis sockets
```

This differs fundamentally from thread-per-borrowed-socket models.

Still:

- Blocking/transactional operations may require dedicated connections depending on provider/config.
- Pipelining, pooling, cluster routing, and shared connections carry distinct semantics.
- A Spring Data Redis `RedisConnection` wrapper **must not be shared arbitrarily across threads** simply because the underlying Lettuce native connection is thread-safe.
- A single shared connection does not have infinite throughput: event loops, networks, server CPUs, and pending command buffers still bottleneck.

**Do not configure pools assuming "every request borrows a socket" when the driver multiplexes**, and do not disable pooling blindly if blocking/transactional paths need dedicated connections.

### 6.2. Jedis and Pooling Needs

Common synchronous Jedis patterns use connections differently from Lettuce and typically rely on pooling for safe concurrent reuse. Verify exact pool settings, client versions, and class APIs.

Never copy `max-active`/`max-idle` numbers between drivers without verifying **whether pooling is actually used** on your `@Cacheable`/`RedisTemplate` paths.

### 6.3. Connection Factory as a Boundary

```mermaid
flowchart TD
    API[Spring Cache / RedisTemplate] --> FACTORY[RedisConnectionFactory]
    FACTORY --> A[Lettuce shared native connection]
    FACTORY --> B[Dedicated/pooled connections per operation]
    A --> REDIS[(Redis/Cluster)]
    B --> REDIS
    FACTORY -.-> POLICY[Timeouts / TLS / routing / credentials]
```

`CacheManager` and `RedisTemplate` do not replace underlying network policies. Changes to the Redis client factory impact **every Redis cache region** sharing that factory.

## 7. Configuring the Redis Client in Spring Boot

Example `application.yml` for Spring Boot using Lettuce (common properties in Spring Boot 3.x):

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      client-type: lettuce
      connect-timeout: 1s
      timeout: 2s
      lettuce:
        pool:
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 100ms
```

This **illustrates budget types**, not production defaults to copy verbatim. `redis.internal.example` is a placeholder; real deployments need proper endpoints, TLS, auth/secrets, topology, and access controls. Exact property names and pool activation depend on Spring Boot version, driver, and pool libraries (such as `commons-pool2`); verify against your runtime.

### 7.1. Meaning of Each Parameter

| Parameter | Approximate Meaning | Risk If Misconfigured |
| --- | --- | --- |
| `connect-timeout` | Time limit to establish TCP/connection | Too long stalls requests when Redis is unreachable |
| `timeout` | Redis command timeout per client config | Too long exhausts request budgets; too short triggers false timeouts |
| `pool.max-active` | Max active connections in **an active pool** | Does not equal absolute Redis command concurrency |
| `pool.max-idle` | Max idle connections retained in pool | Too many idle sockets waste resources |
| `pool.min-idle` | Minimum idle connections per policy | Holds unused sockets open needlessly |
| `pool.max-wait` | Wait limit when borrowing from pool | Infinite wait hangs threads; too short fails spikes |

**Important:** with Lettuce shared native connections, regular commands bypass "one borrowed pooled connection per request". Hence `max-active: 16` **does not limit the service to 16 in-flight Redis commands**; measure actual sockets/pending commands and control concurrency across layers explicitly.

### 7.2. Pool Sizing Is a Deployment-Wide Calculation

Suppose 12 JVMs **actually borrow up to 20 pooled connections each**:

```text
12 instances × 20 connections = 240 candidate sockets
```

This is a **theoretical ceiling for one pool per instance**, not exact always-open sockets, and excludes shared/cluster connections, health checks, metrics, background workers, and sibling services.

With multiple Redis Cluster primaries, clients open connections to **multiple nodes**. Any "replicas × max-active" estimate must reflect **actual factory/cluster routing and pool usage**, not simplistic socket math.

### 7.3. Connection Acquisition Wait Is a Hidden Queue

Requests can wait to borrow a connection before any Redis command is even sent. Watching only **Redis server command latency** hides time spent queued in the connection pool.

```text
Request latency =
  wait for connection
  + serialize
  + network / Redis processing
  + deserialize
  + application
```

Measure **acquisition wait** and active/idle/pending pool counts where driver/pool metrics expose them alongside API p99. Never enlarge pools blindly to mask a CPU-saturated Redis server.

## 8. Timeouts Are End-to-End Budgets, Not Isolated Numbers

Suppose an HTTP endpoint has a 250 ms p99 SLO. On a cache miss, it spends:

```text
HTTP / service work       20 ms
Caffeine lookup            1 ms
Redis connect/GET         ???
Database fallback         80 ms
Serialization / response  10 ms
```

Setting a 2-second Redis command timeout lets requests during a Redis outage wait **far longer than the entire API latency SLO** before DB fallback even starts.

**There is no universal timeout.** Allocate budgets across:

1. Overall request deadline.
2. Maximum time allotted to cache lookup/network.
3. Remaining time left for origin load/fallback.
4. Queue wait and concurrency caps so timeouts stay bounded.
5. Retry policies with backoff, jitter, and strict retry caps.

### 8.1. Budget Allocation Example

```text
End-to-end request budget: 300 ms
Redis lookup budget:        30 ms (illustrative)
Origin fallback budget:    180 ms
App / queue / response:     remainder
```

Thresholds are illustrative. If healthy Redis GET p99 is 40 ms, a 30 ms timeout induces false timeouts and spikes origin QPS; measure real distributions, network jitter, TLS, and topology.

### 8.2. A Timeout Does Not Prove the Command Didn't Run

When Redis `SET`/`INCR` times out, the client may have sent it and Redis executed it before the reply was lost. Retries can:

- Be tolerable for `SET` with identical value/version, if resetting TTL obeys policy.
- Cause **double increments** on `INCR` or non-idempotent mutations.

In cache warmups, re-putting identical snapshots reconciles easily. For business mutations, use operation IDs, versioning, or authoritative sources when exact effects matter; **connection pools never provide atomicity or idempotency**.

## 9. Which Thread Runs the `@Cacheable` Loader?

For synchronous methods:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView getProduct(String productId) {
    return repository.loadProduct(productId);
}
```

On cache miss, the Spring Cache interceptor executes the method body. When the repository performs blocking JDBC or blocking HTTP, **the calling thread blocks throughout the load**. `@Cacheable` itself **does not offload methods onto a background executor**.

### 9.1. Synchronous Path

```mermaid
sequenceDiagram
    participant T as HTTP worker thread
    participant C as Cache
    participant DB as Database
    T->>C: get P42
    C-->>T: miss
    T->>DB: blocking load P42
    Note over T,DB: HTTP worker thread blocks on origin
    DB-->>T: v8
    T->>C: put P42 v8
    T-->>T: return response
```

If 500 requests miss on 500 distinct keys simultaneously, per-key single-flight **cannot stop 500 blocking loads**. You need a global cap on concurrent origin operations.

### 9.2. `@Cacheable(sync = true)` Solves Only One Kind of Contention

```java
@Cacheable(cacheNames = "productViews", key = "#p0", sync = true)
public ProductView getProduct(String productId) {
    return repository.loadProduct(productId);
}
```

When supported by the provider, `sync = true` coordinates concurrent misses **for the exact same key** to avoid duplicate loading inside that cache/provider scope. However:

- It **does not** enforce a single loader across Redis Cluster or multiple Caffeine JVMs.
- It **does not** limit total distinct keys missing together.
- It creates no DB–Redis transaction and cannot stop stale loaders from overwriting newer versions.
- Certain combinations with `unless` or multiple cache names are restricted by Spring version/provider.

**Per-key single-flight and global bulkheads are separate mechanisms**—usually you need both.

## 10. Caffeine Refresh and Executors: Never Leave Tasks Unbounded

Caffeine's `refreshAfterWrite` can serve an existing value while triggering a reload once an entry ages past the refresh window upon access. Refresh does not automatically guarantee values stay fresh at every wall-clock instant.

```java
LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .refreshAfterWrite(Duration.ofSeconds(30))
    .expireAfterWrite(Duration.ofMinutes(2))
    .build(repository::loadView);
```

If the library shares a general executor (such as the common default executor) with unrelated tasks, queue waits and CPU contention delay refresh completions, hurt tail latency, and degrade freshness. **Never assume all refreshes run on request threads or all run on a dedicated pool**; verify your loader/executor setup and sync vs. async APIs.

### 10.1. Creating a Dedicated Executor with a Bounded Queue

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheRefreshExecutorConfiguration {
    @Bean(destroyMethod = "shutdown")
    ExecutorService cacheRefreshExecutor() {
        return new ThreadPoolExecutor(
            4,                       // core threads
            8,                       // maximum threads
            30L, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
```

This is an **illustrative executor**, omitting thread naming, context propagation/tracing, Micrometer metrics, and graceful shutdown timeouts needed in production. Size threads and queues based on reload latency, origin limits, and real traffic.

Wiring into Caffeine:

```java
@Bean
LoadingCache<ProductKey, ProductView> productRefreshCache(
        ExecutorService cacheRefreshExecutor,
        ProductRepository repository) {
    return Caffeine.newBuilder()
        .executor(cacheRefreshExecutor)
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(repository::loadView);
}
```

This is a **Spring bean method** inside a `@Configuration` class; `ProductRepository` and `ProductView` are application-defined. The executor runs tasks that Caffeine **explicitly dispatches to its configured executor**; synchronous initial loads on cold cache misses still run on caller threads.

### 10.2. Why Bound the Queue?

`new LinkedBlockingQueue<>()` defaults to virtually unbounded capacity; when downstream slows down, thousands of pending reload tasks and captured closures accumulate on the heap.

A bounded queue sets explicit caps:

```text
Active refresh threads <= configured thread-pool limit
Queued refresh tasks   <= configured queue capacity
Additional submissions -> rejection policy
```

**Still, a bounded queue does not bound total work**: request threads can hold pending futures and retries, and the origin still needs connection/HTTP pool limits and concurrency budgets.

### 10.3. Rejection Policy Is a Business Decision

| Rejection | Behavior | Trade-off |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Makes saturation visible; requires error/shed handling |
| `CallerRunsPolicy` | Runs task on calling thread if executor is running | Pulls blocking reloads onto HTTP threads, hurting p99 |
| `DiscardPolicy` | Silently drops tasks | Refreshes disappear invisibly |
| Custom policy | Coalesces/drops with logging/metrics | More complex; verify freshness invariants hold |

**Never pick `CallerRunsPolicy` just to "avoid dropping tasks"** if loaders can block HTTP worker threads for hundreds of milliseconds. When bounded staleness is tolerable, **skipping excess refreshes under overload** and honoring hard expiry, metrics, and circuit breakers may be preferable; test exact semantics with your provider.

### 10.4. Shut Down Executors Cleanly with Spring

Executors need an explicit lifecycle:

- Reject new submissions on shutdown.
- Drain/cancel tasks within a grace period.
- Leave no lingering threads or futures after `ApplicationContext` closes.
- Never block startup or shutdown indefinitely if Redis/DB hangs.

`destroyMethod="shutdown"` is a minimal start; production setups often add bounded `awaitTermination` followed by `shutdownNow`. Also prevent late-finishing tasks from populating caches after shutdown/invalidation begins.

## 11. Little's Law: Why Miss Waves Saturate Executors

To estimate average in-flight work in steady state, use **Little's Law**:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests/tasks inside a stage.
- \(\lambda\): average arrival rate entering that stage (requests/s).
- \(W\): average time spent in that stage (seconds), **including queue wait if the boundary includes the queue**.

### 11.1. Steady State

A service handles 2,000 requests/s; 90% are valid cache hits, leaving ~200 origin loads/s. If loads average 40 ms:

```text
lambda_origin ≈ 200 load requests/s
W_origin      ≈ 0.040 s
L_origin      ≈ 200 × 0.040 = 8 concurrent load requests
```

This is an **idealized average**; it hides p99 spikes, burst arrivals, slow queries, and multi-query transactions. When single-flight or batching makes origin calls differ from miss counts, plug in **actual origin arrival rates** rather than deriving from hit rate alone.

### 11.2. Cache Outage / Cold Restart

Suppose nearly all 2,000 requests/s fall through to the origin, and overloaded loader latency rises to 100 ms:

```text
lambda_origin ≈ 2,000 loads/s
W_origin      ≈ 0.100 s
L_origin      ≈ 2,000 × 0.100 = 200 concurrent load requests
```

If the database pool holds only 40 connections, queued waits escalate, raising `W` further in a feedback loop.

**Never conclude "we just need 200 threads" from this math.** If the DB safely sustains 40 concurrent loads, the fix is **capping concurrency and shedding/falling back/bounding queue deadlines**, not opening 200 connections to drive the origin into meltdown.

### 11.3. Queues Consume Memory Too

A queue of 10,000 pending tasks each retaining 100 KiB of request context holds:

```text
10,000 × 100 KiB ≈ 976.6 MiB
```

This extreme example illustrates the risk; actual retention depends on captured object graphs. Even with bounded cache entries, queued futures and closures can OOM the JVM.

## 12. Bulkheads: Cap Total Loaders, Not Just Same-Key Contention

`@Cacheable(sync=true)` or Caffeine `Cache.get(key, loader)` avoids duplicate work for **one key** within provider scope, yet does not restrict **distinct keys** loading simultaneously.

One way to cap origin load is a semaphore:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedProductLoader {
    private final Semaphore permits = new Semaphore(40);
    private final ProductRepository repository;

    BoundedProductLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductView load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("loader at capacity");
            }
            return repository.loadView(key);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted waiting for permit", e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`ProductRepository`, `ProductKey`, `ProductView`, and `SourceBusyException` are application types. This is a **synchronous loader sketch**, not a universal policy. The semaphore caps concurrent executions **inside this loader on one instance**, not across the cluster.

### 12.1. Why Set a Timeout on `tryAcquire`?

With unbounded `acquire()`:

```text
40 loaders hold all permits
2,000 remaining requests block on acquire
HTTP worker threads exhaust
Request queues balloon
```

`tryAcquire(timeout)` lets the service fail cleanly or fall back rather than hanging forever. Map rejections according to SLOs and stale/fail-open contracts.

### 12.2. Where Must the Bulkhead Sit?

If Caffeine loaders call `BoundedProductLoader.load`, every cache miss passes through the bulkhead. Remember:

- Cache-bypassing reads must respect appropriate origin limits too.
- Background refreshes need separate budgets or lower priority so they never starve user requests.
- Across 12 JVMs at 40 permits each, cluster-wide peak reaches **480 concurrent loads**; size limits at deployment scale.
- For strict global limits, enforce shared rate limits/queues or origin-side capacity rather than building complex distributed locks unnecessarily.

### 12.3. Retrying `SourceBusy` Defeats the Bulkhead

If callers immediately retry `SourceBusyException` 10 times, total load never drops. Enforce:

- Bounded retry counts.
- Exponential backoff with jitter.
- Circuit breakers stopping calls to failing origins.
- End-to-end request deadlines.
- Rejection metrics and fallback/abort rates.

**Controlled early rejection** nearly always beats holding every thread and buffer until timeouts expire.

## 13. Threading Differs Between Spring MVC and WebFlux

### 13.1. Spring MVC with Blocking Repositories

In standard Spring MVC, an HTTP worker thread handles each request; on cache miss with blocking JDBC or HTTP, that thread blocks on the origin.

Raising thread pool size does not give the database extra capacity. When threads mostly wait on I/O, moderate concurrency helps, yet scaling to thousands of threads causes:

- Heavy per-thread stack memory and context-switching overhead.
- Longer connection-pool waits.
- Heap retention from long-lived request contexts.
- Worse tail latency and cascading timeouts.

### 13.2. Spring WebFlux and Event Loops

In reactive apps, **never invoke blocking JDBC/Redis APIs or `future.get()` directly on Netty event-loop threads**. One blocking call stalls numerous requests sharing that event loop.

Illustrative pattern (only when calling an unavoidable blocking API):

```java
Mono<ProductView> findReactive(ProductKey key) {
    return Mono.fromCallable(() -> blockingRepository.loadView(key))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This **offloads blocking work to a blocking-task scheduler**, yet `boundedElastic` still has thread/queue bounds and does not limit cluster-wide DB queries. In reactive systems, **prefer genuine non-blocking drivers** where available and always verify execution threads, cancellation, backpressure, and cache-miss paths.

### 13.3. `@Async` Is Not a Free Speedup Button

`@Async` dispatches to a Spring-configured executor without making blocking repositories faster. With an unbounded executor queue, you merely move the backlog from HTTP threads to executor queues. Furthermore, proxy/self-invocation rules and ordering among `@Async`, `@Cacheable`, and transaction advice alter behavior; test via Spring-managed beans.

Never slap `@Async` onto every cache method assuming stampedes and timeouts vanish. Decide **who awaits futures, when results complete, and what caps in-flight work**.

## 14. Spring Cache and Provider Errors: Fail-Open Has a Cost

With `RedisCacheManager`, a `GET` failure passes to `CacheErrorHandler`. The default handler rethrows, failing requests even while the DB is healthy.

The alternative—**ignoring cache GET errors** and querying the origin—can convert a Redis outage into a **miss storm** sending thousands of requests straight to the DB.

### 14.1. Distinguish Three Error Classes

| Failure | Failing Party | Appropriate Action |
| --- | --- | --- |
| Redis GET timeout | Cache provider | Fall back to origin only with deadline + bulkhead |
| DB loader timeout | Origin | Circuit breaker, bounded retries, error/stale policy |
| Cache EVICT failure post-DB-commit | Consistency/invalidation | Retry/outbox/versioning/reconciliation; never silently ignore |

`CacheErrorHandler` does not intercept repository exceptions. A method throwing `DataAccessException` after a miss is an origin error, not a "cache provider GET error".

### 14.2. Do Not Apply One Policy to GET, PUT, and EVICT

If Redis PUT fails after the origin returned fresh data, the current request can return that value if policy allows skipping PUT, though subsequent requests miss and reload.

If EVICT fails after an update, stale cached values **keep serving as hits**. Ignoring eviction errors therefore carries far greater correctness risk than ignoring lookup failures in most domains.

Spring Cache does not make DB transactions and Redis operations atomic. Use after-commit invalidation, durable outboxes where needed, `sourceVersion`/generation guards, and explicit staleness policies.

## 15. Connection and Thread Budgets Must Align

Suppose Spring MVC runs 200 HTTP workers, Redis pool max is 20 connections, DB pool max is 30 connections, and loader bulkhead allows 20 permits:

```text
HTTP workers:         200
Redis pool maximum:    20  (if pooling is actually used)
DB connections:        30
Origin loader permits: 20 per JVM
```

Do not assume all requests finish quickly merely because each number looks "large enough". Check:

- Are regular Lettuce commands using a shared native connection or borrowing from the pool?
- Is cache GET serializing on a single Redis shard or network link?
- Could a Redis timeout burn the entire request deadline before DB fallback starts?
- Do 20 loaders hold permits while waiting on DB connections, compounding waits?
- Are cache-bypassing paths skipping the 20-permit bulkhead?
- During canary rolling restarts, how many instances start cold together?

### 15.1. Layered Throttling Principle

```text
Ingress concurrency / rate limit
   ↓
Per-key single-flight at cache
   ↓
Global loader bulkhead + bounded wait
   ↓
Connection pool / async client limits
   ↓
Database or Redis capacity
```

**Shed load as early as possible to avoid deep queues.** When the DB pool holds only 30 connections, rejecting excess loaders before thousands queue inside the pool is far healthier than letting pool timeouts cascade.

### 15.2. Never Multiply Budgets Blindly Across Paths

A single node may run:

```text
Refresh executor:    8 threads
On-demand loaders:  40 permits
Background warm-up: 20 concurrent loads
```

If all three hit one DB without a shared origin budget, one JVM can issue **68 concurrent loads**—or **816 loads across 12 JVMs**. Define a **total origin budget** or split quotas explicitly among live traffic, refreshes, and warmups.

## 16. Prefetch, Refresh, and Pipelining: Misplaced Optimization Overloads Systems

### 16.1. Prewarming Does Not Mean "Load All Keys"

A freshly started JVM lacks Caffeine entries. Prewarming 100,000 keys can overwhelm DBs, Redis, and GC before user traffic arrives.

Instead:

- Target only the **genuinely hot working set**.
- Throttle loaders and bytes per batch.
- Stagger warmups across replicas instead of restarting everything together.
- Respect TTLs/versions and avoid caching already-invalidated entries.
- Pause or throttle warmups whenever API p99 or origin QPS approaches limits.

### 16.2. Redis Pipelining Cuts RTT, Not Server Work

A pipelined batch of `SET ... EX` trims network round trips, yet:

- Redis still executes every individual command.
- Client and server still buffer full request/reply payloads.
- Oversized batches spike memory, p99, and timeouts.
- Commands inside a pipeline **are not atomic**.
- Connection drops mid-batch yield partial writes and ambiguous outcomes.

In Redis Cluster, cluster-aware clients route pipelined commands across shards; multi-key `MGET` still requires same-slot keys per server rules, or client-side splitting and reassembly.

### 16.3. Refresh Needs Priority and Load Shedding

When Redis or the DB degrades, background refreshes keep firing origin loads alongside retrying user requests. Enforce **separate budgets or user-traffic priority**, refresh circuit breakers, hard freshness limits, and `refresh_rejected` metrics.

When bounded stale-while-revalidate is permitted, serve verified entries still within hard stale limits, **never using stale defaults for checkout prices, permissions, or inventory**.

## 17. Cache Stampedes and Why "One Lock Per Key" Is Not Enough

A hot key `P42` expires under 2,000 RPS. Caffeine `LoadingCache.get` coalesces misses **within one JVM**, yet 12 JVMs still run concurrent loaders without shared coordination/caching.

Conversely, when 2,000 RPS target 2,000 distinct keys, per-key single-flight saves **almost zero loaders**.

### 17.1. Three Layers of Defense

1. **Per-key coalescing:** Caffeine atomic loads, `@Cacheable(sync = true)` where supported, or custom adapters.
2. **Global origin concurrency/rate limits:** semaphores, bulkheads, bounded queues/deadlines.
3. **Distributed coordination when truly warranted:** Redis leases/locks with owner tokens, double-checks, bounded waits, and `sourceVersion`/fencing where correctness demands it.

**Distributed locks are never free**: contention, lease expirations, and stale owners can worsen outages. Use locks mainly to curb duplicate loads, never to replace DB transactions or version guards.

### 17.2. Serving Stale Safely

Serving stale values can shield the origin on refresh errors, provided you enforce:

- Hard maximum age limits.
- Explicit boundaries on which data permits staleness.
- Min-version/read-your-writes enforcement after writes.
- Fallbacks when staleness is disallowed.
- Separate metrics for stale hits, never lumped into healthy hits.

## 18. Serialization: The Hidden Cost Between Cache and Application

### 18.1. Local Caffeine Holds Objects; Redis Requires Bytes

Native Caffeine can retain `ProductView` Java objects directly. Redis serializes objects to bytes and deserializes on every GET:

```text
Java ProductView
   ↓ serialize
Redis bytes
   ↓ GET
bytes
   ↓ deserialize
Java ProductView
```

Costs go beyond network time:

- JSON/binary encoding CPU.
- Temporary byte arrays, char buffers, and parser objects.
- Heap allocations and GC overhead.
- Bandwidth consumed by large serialized payloads.
- Schema compatibility across deployments.

### 18.2. Avoid Caching Bloated Object Graphs

A large DTO carrying nested collections unused by the read API inflates:

```text
Redis GET latency + network bytes + decode time + heap pressure
```

even when hit rates look high. Cache minimal, immutable, scope-matched views. Separate regions/keys by view contract instead of deserializing entire aggregates needlessly.

### 18.3. Compression Trade-Offs

Compression shrinks network bytes and Redis RAM at the expense of CPU and allocations, often hurting tiny payloads. Enable it only after benchmarking real payload sizes and entropy, and cap decompressed sizes against oversized payloads.

### 18.4. Version Both Serializers and Namespaces

Changing serializer schemas under the same Redis key causes decode errors or type mismatches. Plan versioned keys/prefixes/serializer migrations, TTL cleanup, and canaries. A `CacheErrorHandler` swallowing GET errors can **mask serializer mismatches** by silently falling back to the DB, driving up origin QPS without fixing stale formats.

## 19. Observe Caches, Connections, and Executors Together

### 19.1. Layered Metrics

| Layer | Essential Metrics | Why |
| --- | --- | --- |
| API | RPS, p50/p95/p99, errors/timeouts, stale responses | Measures end-user experience |
| Cache region | Hit/miss, null/negative hits, load success/failure, evictions | Measures cache effectiveness |
| JVM | Used/live heap, allocation rate, GC pauses, CPU/RSS | Finds memory/GC bottlenecks |
| Caffeine | Estimated size, instrumented weight, eviction causes, load latency | Validates capacity policies |
| Redis client | Command latency, timeouts, pending commands, retries, pool waits | Spots network/client congestion |
| Pool | Active/idle/waiters, acquisition waits, exhaustions | Diagnoses connection bottlenecks |
| Executor | Active threads, queue depth, task waits, rejections | Diagnoses thread/refresh backlogs |
| Redis server | CPU, memory/RSS, connections, output buffers, evictions | Diagnoses shard/provider limits |
| Origin | Actual DB/API QPS, p95/p99, pool wait, retry/circuit states | Confirms whether cache shields origin |
| Consistency | Invalidation lag, stale rejections, source/cache version mismatches | Catches correctness regressions |

### 19.2. Caffeine Stats Do Not Capture All Traffic

```java
var stats = cache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long loadErrors = stats.loadFailureCount();
long evictions = stats.evictionCount();
```

Here `cache` is a Caffeine cache configured with `recordStats()`. Stats track one **cache instance**; they do not automatically count actual SQL queries, cover bypassed reads, or replace latency histograms and origin telemetry.

### 19.3. Suggested Metrics

```text
cache_lookup_total{cache_name,tier,result}
cache_load_total{cache_name,result}
cache_eviction_total{cache_name,cause}
cache_entry_weight_bytes{cache_name}
cache_refresh_submitted_total{cache_name}
cache_refresh_rejected_total{cache_name}
cache_refresh_queue_depth{executor}
cache_loader_inflight{dependency}
cache_loader_rejected_total{dependency}
redis_command_duration_seconds{operation}
redis_command_timeout_total{operation}
redis_pool_acquire_duration_seconds{pool}
redis_pending_commands{client}
origin_read_calls_total{dependency,reason}
api_request_duration_seconds{endpoint}
cache_stale_response_total{data_group}
```

These are **custom instrumentation suggestions**; Spring, Micrometer, Caffeine, and Lettuce do not automatically emit all of these exact names and tags. Instrumentation carries overhead, so keep label cardinality bounded.

**Never attach raw cache keys, product IDs, user IDs, emails, or request IDs to metric labels.** Stick to bounded labels like `cache_name`, `tier`, `provider`, `result`, and operation class.

### 19.4. Compute Hit Rates Using Exact Denominators

```text
L1 Caffeine: 6,000 hits / 10,000 requests = 60%
Redis L2:    2,800 hits / 4,000 L1 misses = 70%
End-to-end cache hit rate:
  (6,000 + 2,800) / 10,000 = 88%
```

Never add 60% and 70% into 130%. Furthermore, **an 88% effective hit rate does not guarantee 88% fewer DB calls** if loaders batch, retry, refresh, fan out, or get bypassed.

## 20. Testing Capacity Limits

### 20.1. Essential Tests

| Test | How to Verify | Expectation |
| --- | --- | --- |
| Caffeine exceeding `maximumSize` | Insert many unique keys, trigger maintenance | Evicts per policy; never grows unbounded |
| Caffeine `maximumWeight` | Insert varied payload sizes | Weight cap operates as designed |
| Mutable cached value | Mutate byte array after put | Exposes broken weight tracking; enforce immutability |
| Single oversized value | Loader returns huge payload | Explicit admission/size caps prevent single-entry OOM |
| Many concurrent refreshes | Trigger multiple keys | Queues and threads remain bounded |
| TTL and eviction | Use fake `Ticker` for local Caffeine | Expiration behaves cleanly without sleeps |
| Redis near `maxmemory` | Isolated test instance with small quota | Observe evictions/rejections; fallback stays bounded |
| Rolling restart | Start multiple cold JVMs | Origin QPS and GC stay within warmup budget |

### 20.2. Avoid Brittle Tests Asserting Specific Eviction Victims

Modern eviction algorithms optimize hit rates, so victim selection depends on access patterns and internal sketches. Test **budgets, correctness, and aggregate hit efficiency** rather than assuming strict FIFO/LRU eviction that providers do not promise.

### 20.3. Do Not Rely Only on Unit Tests for GC and Heap

Unit tests verify bounded entry counts. Measuring allocations, retained heap, GC pauses, and RSS at real throughput requires load/integration tests with representative payloads and production-like JVM flags.

## 21. Testing Connection Pools and Redis Outages

### 21.1. Pool Exhaustion

1. Use a real test Redis and `ConnectionFactory`.
2. Cap pool size tightly on **paths that genuinely borrow pooled connections**.
3. Run concurrent operations against the same factory.
4. Measure acquisition waits, failures/timeouts, active/idle counts, and API p99.
5. Ensure no request hangs indefinitely once the pool saturates.
6. Verify connections return cleanly on exceptions and cancellations.

**Important:** when regular commands run over Lettuce's shared native connection, lowering `max-active` may **not** trigger pool exhaustion as expected. Confirm your driver/client mode in tests before drawing conclusions.

### 21.2. Unreachable Redis

```text
Cache GET -> timeout / connection refused
Spring Cache handler -> propagate or fall back
Fallback -> loader bulkhead
Origin -> return value, valid stale entry, or bounded error
```

Measure:

- Request p99 and timeout rates.
- Redis connect/command latencies and open socket counts.
- Bulkhead permits, queues, and rejections.
- Origin calls and DB connection pool waits.
- Ratio of stale vs. invalidated responses.
- Recovery behavior once Redis returns.

Never shut down production Redis for tests. Use containers, staging, or controlled fault injection.

### 21.3. Testing Retries After Timeouts

Inject network drops while `SET`/`INCR` commands are in flight. Classify outcomes:

- Known success.
- Known failure.
- Unknown outcome.

Verify idempotent retries, operation IDs, and conditional version guards. When `@CacheEvict` fails post-DB-commit, verify stale-recovery mechanisms rather than merely checking whether a PUT retry succeeded.

## 22. Testing Executor Saturation and Blocking

### 22.1. Use Latches Instead of Flaky `Thread.sleep`

Hold workers with a `CountDownLatch`, then submit additional tasks until the queue saturates:

```java
// JUnit sketch: add imports and close resources in finally.
CountDownLatch release = new CountDownLatch(1);
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2, 2, 0, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(1),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    Future<?> a = executor.submit(() -> awaitLatch(release));
    Future<?> b = executor.submit(() -> awaitLatch(release));

    // Ensure both workers actually started before submitting more
    // using a separate "started" latch in complete tests.
    Future<?> queued = executor.submit(() -> {});

    assertThrows(RejectedExecutionException.class,
        () -> executor.submit(() -> {}));
} finally {
    release.countDown();
    executor.shutdownNow();
}
```

`awaitLatch` is a test helper awaiting with a deadline and restoring interrupts. **The sketch above is not fully deterministic without a latch confirming both workers started**: a submission might still sit in the queue, altering enqueue/rejection order. Add `started.countDown()` inside each worker and `started.await(...)` before submitting `queued`.

### 22.2. What Execution Tests Must Prove

- Thread pools never grow past `maximumPoolSize`.
- Queues never exceed capacity.
- Under saturation, configured rejection/fallback paths trigger **observably**.
- Request threads never block beyond allowed budgets.
- Interrupts, cancellations, and restarts leak neither permits nor connections.
- Cache refreshes never starve user traffic or break hard freshness guarantees.

For `WebFlux`, also test that zero blocking I/O runs on event loops and that schedulers use bounded queues; never mistake a returned `Mono` for completed origin work.

## 23. Combined Matrix: Test Failures Across Multiple Bottlenecks

| Scenario | Cache Size | Connections | Execution | Correctness |
| --- | --- | --- | --- | --- |
| 10,000 cold keys together | May exceed working set | Redis/DB load surges | Many loaders/queues | Versioned cache fills |
| Redis GET timeout | L1 may still hold values | Sockets/pending commands rise | Requests/fallbacks wait | Never treat timeout as `NOT_FOUND` |
| Bounded Caffeine, huge values | Small entry count still OOMs | Minimal direct impact | Deserialization allocates heavily | Admission and hard byte limits |
| Mass refreshes | Existing entries remain | Adds Redis/DB I/O | Refresh executor saturates | Never serve stale past hard limits |
| Hot key expires | Entry expired | Origin/Redis spike | Per-key contention | Single-flight + versioning |
| Many distinct keys miss | Entries grow | DB pool bottlenecks | Global loader bulkhead required | TTL/negative policies |
| Redis memory pressure | L2 evictions | Frequent GET misses | Origin fallback rises | Never fabricate valid data |
| EVICT timeout post-DB-commit | Old entry lingers | Redis error | Retry/outbox load | Versioning/invalidation mandatory |
| Scale from 4 to 20 JVMs | Fleet L1 heap rises | Clients/sockets may rise | Total loaders rise | Cold starts and stale L1s |
| Using `CallerRunsPolicy` | Size unchanged | May wait on Redis | Request threads run refreshes | Verify p99 and freshness |

**This matrix proves capacity, connections, execution, and correctness are coupled**; saturation in one layer quickly cascades into others.

## 24. Pre-Production Cache Assessment Process

### Step 1 — Document the Data Contract

Specify tenant/locale/permission/version keys, positive/negative TTLs, source of truth, when stale serving is permitted, and post-commit invalidation timing.

### Step 2 — Measure Uncached Baseline

Measure origin p50/p95/p99 latency, QPS, CPU/IO, DB pool wait, API latency, and payload sizes. Never extrapolate production impact from a tiny `Map.get` microbenchmark.

### Step 3 — Allocate Per-Region Cache Budgets

For each Caffeine region: entry limits, weight/byte estimates, TTLs, admission rules, and GC headroom. For Redis: key counts, payload sizes, TTLs, eviction policies, per-node memory, and hot-slot risks.

### Step 4 — Allocate Connection and Client Budgets

Document drivers, factory modes (shared native connection vs. pooling), timeouts, deployment-wide socket counts, Redis topology, pool waits, and error handling.

### Step 5 — Allocate Execution Budgets

Size origin QPS/capacity, loader concurrency, refresh executors, queues, rejections, retries/circuits, request deadlines, and shutdown behavior.

### Step 6 — Test Five Load Phases

1. **Cold:** fresh deploy/restart, empty L1.
2. **Warm:** steady working set.
3. **Over-capacity:** working set larger than cache budget.
4. **Contention:** hot-key bursts and distinct-key bursts.
5. **Failure:** Redis outages, slow origins, connection/pool exhaustion, refresh rejections, invalidation failures.

### Step 7 — Plan Rollout and Rollback

Canary with representative traffic while watching p99, GC, origin QPS, Redis resources, and correctness; keep feature flags/configs to dial back caching or throttle warmups without breaking data contracts. Never run production-wide `invalidateAll` as a "safety fix" if the resulting miss storm will take down the origin.

## 25. End-to-End Budget Design Example

Hypothetical service profile:

```text
12 JVM instances
Peak total RPS:           6,000
Normal effective hit:     85%
Peak origin request rate: ~900/s cluster-wide (pre-coalescing/retries)
Median origin load:       35 ms
Origin p99 load:          180 ms
Redis L2 RTT p99:         8 ms
HTTP p99 SLO:             250 ms
```

### 25.1. Average Origin Load

```text
Normal source-bound requests/s ≈ 6,000 × 15% = 900/s
Average concurrent origin loads ≈ 900 × 0.035 = 31.5
```

This is a **cluster-wide average** via Little's Law, excluding retries, refreshes, fan-out, and per-JVM skew. Because origin p99 hits 180 ms, tail concurrency must be tested explicitly; never assume peak concurrency is 32.

### 25.2. Illustrative Execution Budget

Suppose the origin safely handles at most 120 concurrent loads cluster-wide within SLO. Rather than giving each JVM 120 permits, start around 8–10 permits/JVM tuned to traffic distribution (~96–120 across 12 JVMs). As pods scale up or down, cluster-wide permits shift; monitor and throttle per origin capacity.

**No fixed number fits every workload.** If the origin is CPU-bound, raising concurrency can cut throughput; trace load curves before locking policies.

### 25.3. Illustrative Memory Budget

With a ~256 MiB heap budget per JVM for cached data **including overhead**, never configure 256 MiB of raw weight assuming safety: weights omit overhead, and loaders/queues need headroom. Allocate **a fraction** of the budget to estimated cached payload, leaving room for metadata, GC, and request allocations, then verify with heap profiling.

### 25.4. Illustrative Connection Budget

Base Redis connection settings on Lettuce shared vs. pooled modes rather than multiplying requests into sockets. Measure command latencies, acquisition waits, pending command buffers, and Redis CPU; adjust pool sizes **only when pooling is proven to be the bottleneck**. If a Redis primary sits near 100% CPU, opening 100 more connections only worsens contention.

## 26. Runbook When Caching Slows or Breaks the Application

| Signal | First Suspect | Investigation Path |
| --- | --- | --- |
| JVM heap/GC climbing | Cache payloads/metadata, in-flight tasks | Heap histograms, weights, allocations, queues |
| High hit rate yet bad p99 | GC, contention, serializer/remote RTT | Trace hit path, GC pauses, Redis p99 |
| Redis connection timeouts | Network, overloaded Redis, pool waits | Driver mode, connect/command latency, pool metrics |
| Raising `pool.max-active` has no effect | Lettuce shared connection or upstream bottleneck | Verify pool is actually used; inspect Redis CPU/queues |
| Slow refreshes | Saturated executor, slow origin | Queue depth, task waits, rejections, origin latency |
| DB QPS spikes on restart | Cold L1/L2 | Stagger rollouts, warmup budgets, per-key coalescing |
| DB QPS spikes on Redis outage | Fail-open without bulkhead | Origin concurrency caps, deadlines, circuit breakers |
| High eviction count | Undersized budget, high key cardinality | Weights/TTLs/admission, working set, hot shards |
| One Redis shard slow | Hot slot, oversized keys | Hash tag design, key distribution, CPU/network |
| Old v7 still returned after update | Invalidation/version race | DB commits, L1/L2 state, slow loaders, outbox |
| Growing/blocked threads | Blocking loaders, unbounded executors | Thread dumps, queues, locks, pool waits |
| Growing pending futures | Async overload / missing backpressure | In-flight limits, request deadlines, cancellations |

During incidents, **pinpoint the bottleneck before raising TTLs, pools, or threads**. Blindly enlarging one resource often shoves pressure onto the next tier.

## 27. Common Mistakes

**Mistake 1: "`maximumSize(30_000)` caps RAM at 30,000 KiB."** It counts entries under Caffeine's policy; payloads and object overhead vary.

**Mistake 2: "`maximumWeight` measures exact live heap size."** Weights are application-supplied and ignore full retained heap/GC overhead.

**Mistake 3: "Bounded caches cannot OOM."** Loaders, deserializers, task queues, and pending futures can still retain huge memory.

**Mistake 4: "One `CaffeineCacheManager` with 10 regions at `maximumSize=20,000` caps total entries at 20,000."** Each native cache region holds its own independent budget.

**Mistake 5: "Redis `maxmemory` isolates quotas per Spring `cacheName`."** Namespaces on a node share node memory.

**Mistake 6: "Every `@Cacheable` call in Lettuce opens a separate socket."** Shared multiplexed native connections are typical, depending on operation and factory config.

**Mistake 7: "`pool.max-active=16` limits all concurrent Redis commands to 16 per JVM."** Regular operations over shared native connections bypass per-request pool borrowing.

**Mistake 8: "Growing the Redis pool fixes CPU-saturated Redis."** It lets more commands queue up and worsens p99.

**Mistake 9: "Low Redis command latency means requests don't wait on connections."** Pool acquisition waits and app queues sit outside Redis server timing.

**Mistake 10: "`@Cacheable` runs loaders in the background automatically."** Synchronous methods block caller/request threads on misses.

**Mistake 11: "`sync=true` caps total loader count."** It coordinates same-key contention per provider, not global bulkheads.

**Mistake 12: "An 8-thread executor with an unbounded queue is bounded."** Threads are capped, yet queued task objects can grow without limit.

**Mistake 13: "`CallerRunsPolicy` always boosts throughput."** It turns HTTP request threads into blocking refresh workers and degrades p99.

**Mistake 14: "`DiscardPolicy` is harmless for refreshes."** Refreshes vanish silently, hiding staleness regressions.

**Mistake 15: "With a 300 ms request timeout, a 2-second Redis timeout is fine."** The cache consumes the whole deadline before fallback runs.

**Mistake 16: "A Redis timeout proves the command never ran."** Replies can drop after server execution; retries require idempotency.

**Mistake 17: "Scaling from 4 to 20 JVMs doesn't affect cache footprint."** Fleet Caffeine copies, connections, and potential loaders multiply.

**Mistake 18: "WebFlux prevents blocking JDBC/Redis from stalling the event loop."** Blocking calls stall event loops unless offloaded to proper drivers/schedulers.

**Mistake 19: "Raising TTL to raise hit rate is always good."** It increases stale responses and retains cold entries longer.

**Mistake 20: "Swallowing cache GET errors is always safe."** Redis outages can trigger origin fallback storms.

**Mistake 21: "Swallowing EVICT errors is just like GET errors."** Missed evictions prolong stale data.

**Mistake 22: "A 1,000-SET Redis pipeline is a transaction."** Pipelining cuts round trips without making the batch atomic.

**Mistake 23: "Hit rate alone tells you caching works."** Check p99, origin QPS, GC, connection waits, failures, and freshness.

**Mistake 24: "Retrying every origin error automatically improves availability."** Unbounded retries trigger retry storms that amplify overload.

## 28. Self-Check Questions

**Q1.** Why does Caffeine `maximumSize` not bound heap memory in bytes directly?

*Hint:* Value sizes vary, plus keys, metadata, allocations, and GC overhead.

**Q2.** Does `maximumWeight` update automatically when a cached `byte[]` is mutated after `put`?

*Hint:* Not by default; prefer immutable values or replacing entries.

**Q3.** Across 8 JVMs each holding 80,000 entries × 1 KiB, roughly how much payload is held?

*Hint:* ~78.1 MiB/JVM × 8 ≈ 625 MiB, excluding overhead.

**Q4.** Why treat TTL and `maximumSize` as two distinct policies?

*Hint:* One governs age/freshness, the other governs capacity/eviction.

**Q5.** Why does `pool.max-active=16` not guarantee at most 16 concurrent Redis commands per JVM?

*Hint:* Lettuce multiplexed shared connections handle regular commands outside per-command pool borrowing.

**Q6.** If Redis GET p99 is 8 ms while the API takes 150 ms, which components fall outside Redis server metrics?

*Hint:* Acquisition wait, client queues, serialization, origin fallback, GC, and request thread waits.

**Q7.** Does `@Cacheable(sync = true)` solve 1,000 distinct keys missing simultaneously?

*Hint:* No; global loader bulkheads and rate limits are needed.

**Q8.** At 200 origin loads/s averaging 40 ms each, what is the ideal average in-flight load count?

*Hint:* Little's Law: 200 × 0.04 = 8.

**Q9.** When a cache outage pushes 2,000 origin loads/s at 100 ms each, what is the estimated average concurrency?

*Hint:* 200; which does not mean you should raise the DB pool to 200.

**Q10.** Why is an 8-thread executor with an unbounded queue still dangerous?

*Hint:* Queued tasks, futures, and closures inflate memory and queue latency.

**Q11.** How can `CallerRunsPolicy` hurt when refresh loaders block?

*Hint:* Calling request threads run reloads synchronously, inflating p99.

**Q12.** Why can a Redis command timeout longer than the request deadline break fallbacks?

*Hint:* The budget expires before trying the origin, missing SLOs.

**Q13.** Swallowing Redis GET exceptions keeps requests succeeding until the DB saturates. What safeguards are missing?

*Hint:* Bulkheads, circuit breakers, deadlines, rate limits, and bounded stale-on-error rules.

**Q14.** Does `RedisCacheManager` enforce independent memory quotas per `cacheName`?

*Hint:* No; `cacheName` is a namespace while memory is governed by Redis server/shards.

**Q15.** In WebFlux, why avoid calling `future.get()` or blocking JDBC on the event loop?

*Hint:* Blocking the event loop stalls unrelated concurrent requests.

**Q16.** A loader succeeds at the DB yet cache PUT times out; did the DB fail?

*Hint:* No; they are separate operations—the value can be served while the next call misses.

**Q17.** Why can a post-DB-commit Redis EVICT timeout be more dangerous than a GET timeout?

*Hint:* Stale entries stay cached and keep serving hits; needs invalidation recovery/versioning.

**Q18.** Why can warming 100,000 keys at startup be worse than letting traffic warm the cache organically?

*Hint:* Origin QPS, Redis network/bytes, heap/GC, and queues spike sharply; target only hot sets with rate limits.

**Q19.** One Redis shard is slow while sibling shards are idle. Why won't enlarging the connection pool help?

*Hint:* Hot-slot CPU/network bottleneck on that shard; adding connections only deepens queues.

**Q20.** Which KPIs should be checked when cache hit rate rises alongside API p99?

*Hint:* GC, allocations, Redis p99, pool waits, executor queues, origin loads, and stale responses.

## Remember

**Integrating caching libraries into Spring is more than picking `@Cacheable` and a TTL; you must govern three budgets together: sizing, connections, and execution threads.** Caffeine `maximumSize`/`maximumWeight` bounds entries/weights inside one JVM without **capping total heap, GC, or in-flight allocations**. Redis `maxmemory` applies per server/shard rather than per Spring cache region. Lettuce multiplexes regular commands over a shared native connection; pool configs matter only where **operations actually borrow pooled connections**.

**Synchronous misses block caller threads; asynchronous refreshes allocate queues, futures, and extra origin load.** Pair per-key single-flight with **global loader bulkheads**, bounded-queue executors, explicit rejection policies, deadlines, timeouts, and capped retries. Measure **API p95/p99**, JVM heap/GC, Caffeine hits/evictions, Redis command/pool waits, executor queues/rejections, origin QPS, and stale/invalidated versions. In **DATA_CACHING**, the ultimate goal is **lowering latency and origin load within resource budgets while returning accurate data**—never blindly maximizing hit rates or cache sizes.
