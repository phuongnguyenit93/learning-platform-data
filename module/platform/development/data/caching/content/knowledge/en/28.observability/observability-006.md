# Monitoring Memory, Connections, and Task Queues

> **Module:** DATA_CACHING · **Chapter:** Observability
>
> A cache lowers latency and source load when data is stored, read, and refreshed properly. Yet a system with a **high hit ratio** can still suffer incidents: Caffeine drives up heap and GC, Redis runs low on memory or fragments, connection pools exhaust, refresh tasks back up, CDC/invalidation lags, and requests begin piling onto the database. Therefore, you cannot watch only cache hits and misses. You must observe **memory, connections, queues, and execution latency** end-to-end across read and write paths, framed by freshness, correctness, capacity, and fault-tolerance requirements.
>
> This lesson focuses on identifying meaningful metrics, reading abnormal signals, setting SLOs/alerts, instrumenting Java/Spring, Caffeine, Redis, and database pools, and testing to find **where the system starts bottlenecking before the API goes down**. Threshold numbers are illustrative examples, not default configurations for every system.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **configured capacity limits**, **actual memory used**, **object/entry counts**, **key counts**, **eviction**, **GC pressure**, and **RSS/fragmentation**; know which metrics reflect Caffeine vs. Redis.
2. Monitor open, idle, waiting-to-borrow, serviceable, and timed-out connections across **Redis clients, JDBC/HikariCP, and downstream HTTP pools**; avoid confusing connections with in-flight queries/commands.
3. Instrument **queue depth, active workers, rejected tasks, oldest task age, wait duration, and run duration** for loader/refresh executors, background warming, outbox/CDC consumers, and retry queues.
4. Distinguish queue growth caused by **arrival rate exceeding processing rate**, connection pool exhaustion due to slow sources, and cache stampedes from synchronized expirations.
5. Connect Micrometer/Prometheus/Grafana or an equivalent observability stack with Caffeine, Spring Cache, Redis, `ThreadPoolTaskExecutor`, and Hikari using version-accurate metrics.
6. Design alerts combining **user symptoms + resources + source impact**, avoiding fragmented alerts on isolated memory or hit-rate thresholds.
7. Budget memory, connections, and queues with simple formulas and cross-check load tests against pod counts and real source limits.
8. Use bounded metric labels, avoiding turning raw cache keys, tenant IDs, SQL, or input into a cardinality attack on Prometheus.
9. Design deterministic tests/fault injections with clear timings and runbooks from triage to recovery after cache outages or cold caches.
10. Measure **latency, source QPS, freshness, security, and correctness** together rather than declaring success solely from lower memory or higher cache hits.

**Central question:** When a cache becomes overloaded, can your dashboard immediately tell whether the bottleneck is **memory**, **connections**, **queue depth**, **source latency**, or **stale data**, and who needs to act first to stop the cascade?

## 2. The End-to-End Picture: Where Memory, Connections, and Queues Appear

~~~mermaid
flowchart LR
    U["Client / API requests"] --> A["Spring controllers + request threads"]
    A --> L1["Caffeine L1: heap, entries, GC"]
    L1 -->|"miss"| L2["Redis L2: memory, keys, clients"]
    L2 -->|"miss"| S["DB / API source: connection pool"]
    L1 --> R["Async refresh executor: workers + queue"]
    L2 --> R
    S --> DB[("Database primary/replica")]
    W["Writer"] --> DB
    DB --> O["Outbox / CDC queue + lag"]
    O --> I["Invalidation consumers + task queue"]
    I --> L1
    I --> L2
~~~

**Three interrelated resources that do not substitute for one another:**

| Resource | Question | Typical symptoms |
| --- | --- | --- |
| Memory | How much data is cached? Is eviction, GC, or fragmentation occurring? | High Caffeine heap, rising Redis RSS, rising `evicted_keys` |
| Connections | How many sockets/DB connections are in use? Are callers waiting to borrow? | Hikari pending threads, Redis connect timeouts, connection churn |
| Queues | How much accepted work awaits processing? How long has it waited? | Deep refresh queue, executor rejections, rising CDC lag |

Always pair these with two additional measurements: **processing duration** (p95/p99, timeouts) and **request outcomes** (hit/miss, freshness revision, errors/degraded, source QPS).

### 2.1. Why Can Incidents Happen Even With a Pretty Hit Ratio?

~~~text
Caffeine hit ratio:   97%
Redis hit ratio:      90% on requests reaching Redis
API p99:              jumps from 80 ms to 1.2 seconds
Hikari pending:       climbs steadily
Refresh queue:        grows even while cache hits stay high
Stale result lag:     breaches business SLA
~~~

A few hot keys keep hitting well, hiding a heavy uncached query group, queued refresh jobs, or delayed invalidations. Hit ratios must be segmented by **cache tier, workload, and key class** and read alongside source, latency, and freshness metrics.

### 2.2. Map Dependencies Before Measuring

For each cache region (e.g., `productCards`, `catalogQueries`, `pricingHints`), document:

- Cache owner, data scope, tenant/visibility rules, and value type.
- L1/L2 implementation, TTL/expiry/refresh policy, max size/weight, serializer.
- Which source loads values, which connection pool it uses, and relative query cost.
- Which async jobs/queues run refreshes, prewarming, eviction/invalidation, and CDC.
- Freshness contract: staleness limits, minimum revision, authoritative check at business points.
- Failure paths: cache miss, Redis error, source timeout, full queue, and fallback.

Without knowing which DB pool `catalogQueries` uses, dashboards struggle to explain why rising Redis misses cause checkout timeouts too.

## 3. Four Kinds of "Memory" That Must Not Be Merged

| Concept | Where | Meaning |
| --- | --- | --- |
| **Logical cache content** | Caffeine / Redis | Entry/key counts and estimated total value size |
| **Heap / live objects** | JVM | Cached objects + other live allocations; GC reclaims part |
| **Used memory / RSS** | Redis process | Allocator-tracked memory vs. OS resident memory, which diverge due to fragmentation |
| **Container/pod limit** | OS / Kubernetes | RSS/cgroup cap; breaching it triggers OOM-kill even if dashboard cache entry count looks low |

A 2 KiB JSON cache value in Redis can expand into a much larger Java object graph after deserialization across lists, maps, strings, and object references. Meanwhile, Redis `used_memory` and `used_memory_rss` can diverge; never treat one figure as "remaining physical memory".

### 3.1. Always Include Observation Time

Cache stats, process memory, GC counters, and queue gauges are not guaranteed to be scraped at the exact same microsecond. Dashboard snapshots need an explicit **time range and step** (e.g., 5m or 30m); counter deltas/rates need sufficient samples rather than interpreting cumulative totals as instantaneous rates.

### 3.2. Technical Limits Differ From Operational Targets

`maximumSize(50_000)` is Caffeine's entry-count capacity policy, not 50,000 equal-byte entries. Redis `maxmemory=4gb` drives memory/eviction rules, not a guarantee that OS `used_memory_rss` stays under 4 GB. A queue capacity of 10,000 does not mean a request waiting 10 seconds still meets its deadline. **Set limits from resources and SLOs**, not from a generic "safe number".

## 4. Monitoring Caffeine Memory Inside the JVM

### 4.1. Direct Observations

| Metric | API/layer | Interpretation and limits |
| --- | --- | --- |
| Estimated entry count | `cache.estimatedSize()` | Approximate count; pending maintenance/expiry may lag |
| Hit/miss/load | `cache.stats()` with `recordStats()` | Cumulative per-instance counters, not whole-JVM stats |
| Eviction count/weight | Caffeine stats (per builder/provider) | Values evicted; excludes some expirations |
| Bound | `maximumSize` or `maximumWeight` | Configured ceiling, not direct actual heap bytes |
| Heap used | JVM `MemoryMXBean` / Micrometer JVM metrics | Covers whole heap; doesn't isolate Caffeine without profiling |
| GC pauses/allocations | JVM GC metrics/profiler | Shows retention/allocation cost; doesn't automatically prove cache caused it |

**Important:** Caffeine `recordStats()` must be enabled on the relevant cache for useful hit/miss/load stats. `cache.stats().hitCount()` is a cumulative counter; to compute "hits/second", take its **rate/increase over time**, not the raw total.

### 4.2. Caffeine Can Consume Heap Without Accurate Value Weights

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductLocalCache {
    public Cache<String, ProductView> create() {
        return Caffeine.newBuilder()
                .maximumSize(50_000)
                .expireAfterWrite(Duration.ofSeconds(90))
                .recordStats()
                .build();
    }

    public record ProductView(
            long id, String title, String description) {}
}
~~~

A product with a 100 KiB `description` and a product with a 20-character title both count as **one entry** under `maximumSize`. When value sizes vary widely, consider `maximumWeight`/`weigher` with measured byte estimates so a few huge values do not spike heap and GC. Still, `weigher` is an estimate, not exact JVM object size.

### 4.3. Eviction Churn Differs From Cache Growth

~~~text
estimatedSize nearly steady at 50.000
eviction rate jumps from 100/s to 5.000/s
source query rate rises proportionally
GC allocation rate spikes
~~~

This points to **cache pollution** or mismatched TTL/working set: entry count stays flat while hot keys keep getting displaced, driving extra source reads. Never conclude "the cache is fine because `maximumSize` is respected".

### 4.4. Separate Expiry From Eviction

- **Expiry:** entry becomes invalid past `expireAfterWrite`/`expireAfterAccess`/custom policy; typically cleaned during access or maintenance.
- **Eviction:** entry dropped to satisfy capacity, frequency, or size/weight policies.
- **Invalidation:** code explicitly deletes a key or region when source data changes.

`evictionCount` does not necessarily count every expiry or invalidation. To track business invalidations, put a counter directly on the **invalidation call path** instead of inferring from drops in `estimatedSize`.

### 4.5. JVM Memory Metrics Must Separate Heap From Non-Heap

Watch `jvm.memory.used`, `jvm.memory.max`/committed per memory pool, `jvm.gc.pause`, allocation rate, live-data trends, process RSS, and container working set. A JVM with low heap usage can still be container-OOM-killed due to direct buffers, threads, or native memory. Conversely, heap near max with flat post-GC old-gen is less dangerous than live data climbing steadily without dropping. Focus on **trends, GC pauses, and p99**, not a single point-in-time heap percentage.

## 5. Instrumenting Caffeine and JVM with Micrometer/Spring Boot

### 5.1. Configuring a Cache Bean with Statistics

~~~java
// Java 17, illustrative Spring Boot/Spring Cache.
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogCacheConfiguration {
    @Bean
    public CacheManager catalogCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "catalogCards", "catalogQueries");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

In applications with multiple `CacheManager`s (Caffeine L1 and Redis L2), specify the bean/`cacheManager` explicitly on `@Cacheable`. The snippet creates **one** Caffeine manager for fixed regions and does not implement automatic L1→L2 read-through. Both cache names share the same builder policy; production often needs distinct TTLs and `maximumWeight` for cards vs. queries.

### 5.2. Enabling Actuator and Prometheus per Spring Version

In Spring Boot with Micrometer/Actuator, you typically add dependencies such as:

~~~xml
<!-- Illustrative Maven dependencies: versions managed by BOM. -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

~~~yaml
# application.yml: expose endpoints only under security policy.
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus,metrics
  metrics:
    tags:
      application: catalog-api
~~~

Protect `/actuator/prometheus` behind appropriate authentication and network policies; never leave operational telemetry publicly open. Configuration keys and metric names vary across Spring Boot/Micrometer versions; **verify actual metrics at the endpoint** for your version rather than pasting example Prometheus names and assuming they exist.

### 5.3. When Auto-Binding Misses Dynamically Created Caches

Spring Boot can auto-register cache metrics for `CacheManager`/cache beans known at startup depending on version and config. Caches created dynamically **after** the binder ran may lack automatic metrics. Check:

~~~text
GET /actuator/metrics
GET /actuator/metrics/cache.gets
GET /actuator/metrics/cache.evictions
~~~

Endpoint paths and metric names are common examples; if missing, inspect the provider, `recordStats()`, registry, and cache registration first. Never generate dynamic labels from user-driven cache names. If custom metrics are needed, use a `MeterBinder` or native provider hooks with proper lifecycle cleanup and no duplicate name/tag registrations.

### 5.4. Example Gauge for Entries and Cumulative Counter

~~~java
// CaffeineObservability.java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class CaffeineObservability {
    public static void bind(
            MeterRegistry registry,
            Cache<String, ?> cache,
            String cacheName) {

        Gauge.builder("app.cache.entries", cache,
                    c -> c.estimatedSize())
                .tag("cache", cacheName)
                .description("Estimated local entries")
                .register(registry);

        FunctionCounter.builder(
                    "app.cache.hits", cache,
                    c -> c.stats().hitCount())
                .tag("cache", cacheName)
                .description("Cumulative cache hits")
                .register(registry);
    }
}
~~~

This is a **manual example**; do not run it alongside a binder emitting duplicate metrics/tags. `app.cache.hits` is a cumulative function counter; in Prometheus, query via `rate(...)` using the actual exported series name. Check API signatures against your project's Micrometer version. A gauge tracks only the bound cache instance; if an instance is replaced, manage meter lifecycle so old references are not retained.

### 5.5. Monitoring Per-Pod Distribution

Caffeine L1 lives **per JVM**: `catalog-api-1` may use 300 MiB of heap while `catalog-api-2` uses 40 MiB due to load-balancing skew or key popularity. Dashboards need **sum, max, percentiles, and per-pod views** rather than averages alone; a single pod heading toward OOM can disappear in cluster averages.

## 6. Redis: Monitoring Memory, RSS, and Eviction

### 6.1. Common Diagnostic Commands

~~~bash
# Run only in authorized environments, using TLS/auth where required.
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO clients
redis-cli INFO commandstats
~~~

Never put Redis passwords into shell history or public command lines. In Redis Cluster, inspect **every primary, replica, and shard**, not just one endpoint; a single node running out of memory creates a hot shard even when cluster-wide RAM looks ample.

### 6.2. Redis Memory Metrics to Read Together

| Common field in Redis INFO | Meaning | Notes |
| --- | --- | --- |
| `used_memory` | Memory tracked by Redis allocator | Not equal to total RSS |
| `used_memory_rss` | OS resident memory of the process | Can exceed `used_memory` due to fragmentation, buffers, and allocator behavior |
| `used_memory_peak` | Peak `used_memory` observed | Cumulative since start/reset, not a rate |
| `mem_fragmentation_ratio` | Fragmentation ratio per Redis definition | Easily misread at low memory usage; inspect raw bytes/RSS too |
| `maxmemory` | Configured threshold for eviction/`noeviction` | Not a container RSS cap |
| `maxmemory_policy` | Active eviction policy | Directly affects cache churn |
| `mem_not_counted_for_evict` | Certain buffers excluded from eviction accounting | Leave headroom when replication/AOF is active |
| `allocator_*` (version-dependent) | Allocator active/resident/fragmentation stats | Do not apply one fixed formula across all versions |

Interpreting an example:

~~~text
used_memory       = 2.2 GiB
used_memory_rss   = 3.6 GiB
maxmemory         = 3.0 GiB
container limit   = 4.0 GiB

Redis sits below maxmemory, yet RSS is very close to the
container limit. Check fragmentation, buffers,
persistence/replica overhead, and working-set trends.
~~~

Do not assume the entire 1.4 GiB gap is fragmentation. Inspect allocator stats, child processes, workloads, and cgroup limits. Never "fix" this by blindly raising `maxmemory` when the real threat is RSS/OOM.

### 6.3. Key Counts and TTL/Eviction

| Metric | Source | Proper reading |
| --- | --- | --- |
| `dbN:keys`/`expires`/`avg_ttl` | `INFO keyspace` | Per-database keyspace stats, not per-tenant breakdown |
| `evicted_keys` | `INFO stats` | Cumulative counter; use rate/increase to spot rising evictions |
| `expired_keys` | `INFO stats` | Expiry counter, distinct from memory evictions |
| `keyspace_hits/misses` | `INFO stats` | Server lookup hits/misses; not equivalent to business cache hits |
| `used_memory_dataset` (if present) | `INFO memory` | Dataset portion per Redis definition, not JVM heap |
| `MEMORY USAGE <key>` | Targeted diagnostics | Has overhead/encoding variance; never run on every request |

If `evicted_keys` spikes while `used_memory` stays pinned near `maxmemory`, the cache is likely suffering **eviction churn**. Compare against hot-key misses, Redis command latency, and DB read QPS; random/ad-hoc keys may be pushing hot values out.

### 6.4. Fragmentation and Active Defragmentation

Sustained RSS above `used_memory` can come from allocator fragmentation, buffers, or asymmetric allocation/free lifecycles. Enabling active defrag (where supported by version/allocator) trades CPU for memory. Never toggle it or restart Redis based solely on a single `mem_fragmentation_ratio` value under heavy throughput; inspect trends, pod limit proximity, latency, persistence/replication, and tested runbooks.

### 6.5. Redis Often Holds More Than Cache Values

If the same Redis instance stores sessions, idempotency tokens, distributed locks, rate limiters, or task queues, `allkeys-lru`/`allkeys-lfu` can evict critical state. **Isolate failure domains/resources** or protect critical state from eviction while monitoring memory per workload. Redis `maxmemory` is an instance-wide cap; it does not enforce per-tenant memory quotas automatically.

## 7. Redis: Monitoring Connections, Clients, and Command Latency

### 7.1. Client and Connection Diagnostics

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
redis-cli INFO commandstats
redis-cli SLOWLOG LEN
redis-cli LATENCY LATEST
~~~

`CLIENT LIST` can expose addresses, connection states, subscriptions, and client names containing operational details; restrict access and never dump into public logs. `SLOWLOG` captures Redis server command execution time per Redis semantics, excluding full network RTT and client pool wait; `LATENCY LATEST` depends on latency monitoring config, so empty output does not guarantee zero latency issues.

### 7.2. Client Indicators and Common Misinterpretations

| Signal | Question | Possible causes |
| --- | --- | --- |
| `connected_clients` | How many connections are open on the server? | Pod scaling, connection churn, leaks, blocking clients |
| `blocked_clients` | How many clients are blocked on commands? | `BRPOP`/`BLPOP`/blocking calls; not every pending `GET` |
| `maxclients` | Server client limit | Connects get rejected above limit |
| Rejected connections (stats) | Were connection attempts refused? | `maxclients` / fd limit / network config |
| Commands/s | Redis command throughput | GET/SET mix, pipelines, misses/warmup |
| Client command latency p95/p99 | How long did the end-to-end call take? | Network RTT, connection wait, event-loop stall, Redis processing |
| Redis CPU | Is Redis saturated? | Heavy Lua, large values, scans, persistence, high command rate |

2,000 `connected_clients` does not mean overload if `maxclients` and CPU have plenty of headroom; conversely, just 50 connections can bottleneck on a few slow or huge commands. Look at **headroom, trends, errors, command rates, and p99** together.

### 7.3. Lettuce and Jedis Have Different Connection Models

- **Lettuce** supports thread-safe shared connections for most normal operations, async/reactive commands, and event loops; do not assume every HTTP request needs its own Redis socket or a connection pool. Certain blocking/transaction/pubsub uses require dedicated/managed connections.
- **Jedis** is commonly paired with a connection pool for synchronous commands, making `active`, `idle`, `waiters`, and borrow wait/timeouts critical.
- In **Redis Cluster**, connections span shards/replicas/topology and can grow during reconnects or failovers. Client count on one node does not represent the entire cluster.

Exact Redis pool/connection metric names depend on Spring Data Redis, Lettuce/Jedis, Micrometer instrumentation, and config. **Never invent a metric name and skip verifying the registry**; inspect your app endpoint alongside native Redis `INFO` on both client and server.

### 7.4. Connection Leaks vs. Connection Churn

~~~text
Leak:
  active/connected clients climb monotonically with workload
  waiters climb, pool idle drops to zero, borrow timeouts rise.

Churn:
  connect/disconnect rates spike sharply
  connected clients oscillate without growing monotonically
  TLS handshakes, DNS/topology refreshes, and reconnects burn CPU.
~~~

A flat `connected_clients` graph does not rule out latency trouble: client event loops can stall or Redis command processing can slow down. On Redis timeouts, separate **connect timeout**, **pool borrow timeout**, **command timeout**, **server-side slow command**, and **network errors**; each demands a different fix.

## 8. HikariCP/JDBC: Cache Misses Can Exhaust Database Connections

When Redis/Caffeine work well, the DB sees only a small fraction of reads. A Redis outage or mass cache clear spikes misses and turns HikariCP into a bottleneck even while the DB server stays alive.

### 8.1. Four Key Gauges

| Common HikariCP metric | Meaning | When abnormal |
| --- | --- | --- |
| `hikaricp.connections.active` | Connections currently borrowed | Pinned near max; slow queries or high in-flight count |
| `hikaricp.connections.idle` | Connections ready in pool | Near 0 while active is high; little headroom |
| `hikaricp.connections.pending` | Threads waiting for a connection | Climbing steadily: backlog or pool/DB overload |
| `hikaricp.connections.max` | Configured ceiling | Not a target to raise blindly |

Also watch pool `acquire`, `usage`, `creation`, and `timeout` timings per your actual metric version. Boot/Micrometer may export different suffixes/names depending on exporter; inspect `/actuator/metrics` and descriptions rather than treating table names as guaranteed Prometheus names.

### 8.2. Example Pool Limit Configuration

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 24
      minimum-idle: 6
      connection-timeout: 500
      max-lifetime: 1800000
~~~

Numbers are illustrative; `connection-timeout` is in milliseconds in standard Hikari config and does not enforce SQL query timeouts on its own. Size pools from **total pods × pool size + other services**, real DB limits, and query latency/cost—never just JVM CPU. Never jump a pool from 24 to 100 by reflex when the DB is already saturated: more connections worsen contention and p99.

### 8.3. A Borrowed Connection Is Not Always Running a Query

A transaction may hold a connection while waiting on a downstream HTTP call; a connection may sit idle in pool; or the DB may burn CPU on long queries even when the pool isn't full. Pair Hikari `active/pending` with DB `active sessions`, query latency/locks, CPU, IOPS, slow queries, and thread dumps. High Hikari pending + high DB query latency differs sharply from high Hikari pending caused by a connection leak.

### 8.4. Common Failure Chain

~~~text
Cache GET misses jump
  -> Concurrent cache loaders spike
  -> Each loader borrows a JDBC connection
  -> Query latency climbs under DB load
  -> Hikari active ~= max, pending climbs
  -> API timeouts -> gateway retries -> load climbs further
~~~

**Mitigations:** source admission/bulkheads, per-key single-flight, cache-miss throttling, bounded retries, query timeouts, and stale-if-error strictly for approved workflows. Once Hikari is full, adding a huge queue in front usually just stretches p99.

### 8.5. Reserve Capacity for Writes

Catalog or report fallback reads must not starve DB connections needed for checkout or permission updates. Separate query tiers, dedicated pools/read models/replicas, per-operation rate limits, and write headroom. If pools hit the same DB primary, splitting pools alone adds zero DB CPU or IOPS. For replica reads, also monitor **replication lag** so stale snapshots aren't cached under newer revisions.

## 9. Task Queues: Concepts and Measurements

Refresh/invalidation queues exist because arrival rates occasionally exceed executor capacity. They can be Java `BlockingQueue`s, executor work queues, message brokers, Redis lists/streams, or database outboxes—each with different ordering, delivery, retry, and memory semantics.

### 9.1. Do Not Measure Queue Length Alone

| Metric | Meaning | Why needed |
| --- | --- | --- |
| Queue depth | Tasks waiting | Shows backlog volume |
| Queue capacity / utilization | Share of queue slots used | Early warning before rejections |
| Queue oldest age | Age of longest-waiting item | Closely tracks latency and freshness SLOs |
| Queue wait latency p95/p99 | Time from enqueue to start | Detects starvation hidden by average depth |
| Active workers / pool size | Workers currently executing | Distinguishes worker shortage from slow source |
| Task run latency | Time from start to completion | Detects slow DB/Redis or stalled code |
| Enqueue rate | New tasks arriving/s | Measures demand rate |
| Completion rate | Tasks finishing/s | Computes drain rate and backlog trend |
| Rejected/failed/retried | Unaccepted or unsuccessful tasks | Queue full and retry storms |
| Consumer/checkpoint lag | Delay applying events after source commit | Determines whether cached data can be stale |

### 9.2. Little's Law and Backlog Growth

In a nearly steady-state model:

\[
L \approx \lambda W
\]

where `L` is average items in the system, `λ` is arrival/throughput rate, and `W` is average wait + run time. If 800 refresh jobs/s arrive while only 600/s complete:

~~~text
Arrival rate:         800 tasks/s
Completion rate:      600 tasks/s
Backlog growth:       200 tasks/s
Queue capacity:       20.000 tasks
Time to full:         ~100 seconds from empty (linear assumption)
~~~

This is an estimate assuming steady rates without drops, retries, or scheduling artifacts. Never assume `queueDepth=100` is safe if each task takes 10 seconds; watch **oldest age and p99 wait**.

### 9.3. A Full Queue Is a Load-Shedding Decision

When a bounded queue fills, producers must decide what to **reject**, **backpressure**, **coalesce**, or **drop**. For cache refreshes, duplicate tasks can be skipped if a newer one exists; for outbox/invalidation events, durability and replay are mandatory—never drop events just to shrink queue depth and claim data is fresh. Queue policy follows business criticality.

### 9.4. Unbounded Queues Destroy Memory Control

An executor with an unbounded queue can accumulate hundreds of thousands of lambdas holding payload references, user contexts, or request objects. Pool CPU stays flat while JVM heap climbs toward GC pressure and OOM. Bound queue capacity, payload/task size, retention, submission rate, and **maximum task age**. A request with a 500 ms deadline should not queue for 30 seconds and still run a source load.

## 10. Java Spring: Instrumenting `ThreadPoolTaskExecutor`

### 10.1. Creating an Executor with Explicit Capacity and Rejection

~~~java
// CacheRefreshExecutorConfig.java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class CacheRefreshExecutorConfig {
    @Bean(name = "cacheRefreshExecutor")
    public ThreadPoolTaskExecutor cacheRefreshExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("cache-refresh-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
~~~

Configuration values are illustrative; size workers and queues from your source budget and pod count. With this `ThreadPoolExecutor` setup, **once core threads are busy, the bounded queue fills before threads scale up to `maxPoolSize`**; do not assume `maxPoolSize=8` means 8 workers spin up as soon as a few tasks arrive.

### 10.2. Registering Gauges After Executor Initialization

~~~java
// CacheRefreshMetrics.java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Component
public final class CacheRefreshMetrics {
    private final MeterRegistry registry;
    private final ThreadPoolTaskExecutor executor;

    public CacheRefreshMetrics(
            MeterRegistry registry,
            @Qualifier("cacheRefreshExecutor")
                    ThreadPoolTaskExecutor executor) {
        this.registry = registry;
        this.executor = executor;
    }

    @PostConstruct
    void register() {
        var pool = executor.getThreadPoolExecutor();

        Gauge.builder("app.cache.refresh.queue.depth", pool,
                    p -> p.getQueue().size())
                .tag("executor", "catalogRefresh")
                .register(registry);

        Gauge.builder("app.cache.refresh.active", pool,
                    p -> p.getActiveCount())
                .tag("executor", "catalogRefresh")
                .register(registry);

        Gauge.builder("app.cache.refresh.queue.remaining", pool,
                    p -> p.getQueue().remainingCapacity())
                .tag("executor", "catalogRefresh")
                .register(registry);
    }
}
~~~

This uses `jakarta.annotation.PostConstruct` for Spring Boot 3/Jakarta; older projects use a different package. Make sure another binder does not register duplicate gauges. `getQueue().size()` is a non-transactional snapshot sufficient for trends and alerts; never use it as an atomic concurrency guard.

### 10.3. Count Rejections Explicitly

~~~java
// Example submission site inside a service holding MetricRegistry.
try {
    cacheRefreshExecutor.execute(() -> refreshKey(key));
} catch (org.springframework.core.task.TaskRejectedException rejected) {
    refreshRejectedCounter.increment();
    // Policy-dependent: defer with backoff, serve stale within hard budget,
    // or route to a durable queue if tasks must not be dropped.
}
~~~

This snippet assumes `cacheRefreshExecutor`, `refreshRejectedCounter`, and `refreshKey` exist on the class. Never default to `CallerRunsPolicy` for heavy tasks on request threads: when the queue fills, caller threads execute refreshes themselves, inflating HTTP p99 and pulling source overload onto request threads. If you ever use it, accept and measure that trade-off explicitly.

### 10.4. Measure Task Age, Not Only Depth

A queue depth of 10 can contain 10 tasks stuck waiting 10 minutes behind a hung worker. To measure oldest age, wrap tasks with `enqueuedAtNanos`, record a wait timer at execution start, maintain a bounded oldest-age gauge, or instrument the queue implementation. Never scan the entire queue in $O(N)$ on every HTTP request; instrumentation must not create new contention.

### 10.5. Task Exceptions and Completed Count

`ThreadPoolExecutor.getCompletedTaskCount()` counts finished tasks, not **succeeded** ones. A runnable throwing an exception still counts as completed under pool semantics. Separate `refreshSucceeded`, `refreshFailed`, `refreshRejected`, `refreshTimedOut`, and `refreshSkippedDuplicate` using application counters and bounded error-class labels.

## 11. Caffeine Refresh, Loaders, and Invisible Queues

### 11.1. `refreshAfterWrite` Differs From `expireAfterWrite`

Caffeine `refreshAfterWrite` marks entries eligible for refresh after an interval; refreshes are typically **triggered on access**, meaning an unaccessed key is not refreshed periodically in the background. While refreshing, the old version can still be served per policy semantics. `expireAfterWrite` renders entries unusable for normal reads upon expiry.

~~~java
// Illustrative Caffeine refresh, Java 17.
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class ProductRefreshingCache {
    public LoadingCache<String, ProductView> create(
            Executor boundedRefreshExecutor,
            ProductSource source) {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .refreshAfterWrite(Duration.ofSeconds(30))
                .expireAfterWrite(Duration.ofMinutes(3))
                .executor(boundedRefreshExecutor)
                .recordStats()
                .build(key -> source.load(key));
    }

    public interface ProductSource {
        ProductView load(String key);
    }

    public record ProductView(
            String id, String title, long revision) {}
}
~~~

**Warning:** async refresh interfaces and exact behavior depend on the cache loader/provider, executor, and Caffeine version; test against your project's version. If the executor rejects tasks or the source slows down, refreshes fail or lag—never assume `refreshAfterWrite` guarantees hard age bounds. Enforce strict staleness limits with an independent version/age gate.

### 11.2. Refresh Queue Bursts Overload the Source

~~~text
10.000 hot entries hit refresh eligibility together
  -> concurrent requests arrive for each entry
  -> thousands of refresh tasks enter executor
  -> DB/source loads surge
  -> queue deepens, oldest wait climbs
  -> refreshes serve updated snapshots late
~~~

Rate/concurrency-limit refreshes **separately** from foreground misses; prioritize critical reads and source capacity. Use jitter or segmented refreshes where TTLs/contracts allow so pods do not refresh hot key sets in lockstep.

### 11.3. Single-Flight Solves Hot Keys, Not Wide-Key Queues

Caffeine coalesces loads for the **same key** within one instance via the appropriate caching APIs, yet 5,000 distinct keys still spawn 5,000 jobs. Enforce aggregate source admission, bounded executors, queue wait deadlines, and `distinct-key-rate` metrics. A full queue paired with low source CPU can point to thread-pool config, deadlocks, or tasks blocked on network I/O rather than Redis.

### 11.4. Never Use the Unmonitored Common ForkJoinPool

Using a shared/default executor mixes cache work with every other subsystem in the JVM, making backlogs impossible to attribute. To enforce SLOs, assign a **dedicated executor** with bounded workers/queues, named threads, and rejection/wait/run instrumentation. Never assume an async method returning a `Future` is non-blocking.

## 12. Invalidation, Outbox, and CDC Queues: Slow Queues Cause Stale Data

Slow refresh queues make caches slightly older; slow invalidation/CDC queues can cause **staleness breaching freshness contracts** after source commits. Measure **elapsed time from source event creation until cache updates take effect**, not just broker message counts.

### 12.1. Commit-to-Visible Pipeline

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB Primary
    participant B as CDC/Outbox/Broker
    participant C as Cache Invalidation Consumer
    participant API as API Pods L1/L2
    W->>DB: UPDATE + COMMIT rev42
    DB-->>W: T0 committed
    DB->>B: Change log/outbox publication
    B-->>C: T1 delivered revision42
    C->>API: T2 invalidate/advance epoch
    API-->>C: Applied/ack or retry
    Note over API: T3 all scoped readers converge
~~~

Milestones to define explicitly:

- `T0→T1`: source commit until event becomes visible to producer/consumer (CDC/outbox lag).
- `T1→T2`: consumer wait/processing, retries, Redis write latency.
- `T2→T3`: Caffeine L1 convergence across pods and HTTP/CDN/browser if in business scope.
- `T0→T3`: commit-to-visible for a data scope; requires agreed probes/measurements, never inferred solely from zero broker lag.

### 12.2. Queue Depth = 0 Can Still Be Wrong

~~~text
Event processor crashes and wrongly checkpoints as processed.
Broker queue is now empty.
Redis epoch remains rev41 while DB is at rev42.
=> Queue depth=0 yet data is stale.
~~~

Queue length does not prove events were applied accurately. Track **last source revision**, **last applied revision**, consumer checkpoint/ack correctness, and sample query outputs. Without end-to-end exactly-once guarantees, handlers need idempotency/dedup and replay/reconciliation.

### 12.3. Essential Consumer Metrics

| Metric | Meaning | Failure mode |
| --- | --- | --- |
| `invalidation.events.received` | Events delivered to consumer | Traffic and duplicates |
| `invalidation.events.applied` | Successful invalidation/epoch applications | Can fall below received due to errors |
| `invalidation.events.failed/retried` | Errors and retries | Poison messages / backpressure |
| `invalidation.queue.depth` | Local unprocessed work | Worker bottleneck |
| `invalidation.queue.oldest.age` | Oldest unprocessed task | Freshness SLO threatened |
| `invalidation.source.to.applied.lag` | Commit → apply latency | Source-to-cache freshness |
| `invalidation.revision.gap` | Canonical revision minus last applied | Unconverged versions within same scope/sequence |
| `invalidation.replay.age` | How long consumer has failed to catch up | Offline, log retention, and resnapshot risk |

These are **suggested custom names**, not built-in metrics across every broker/Spring library. Scope labels should use finite dataset/cache-region enums; never embed raw tenant IDs, `productId`, or `eventId` in time series.

### 12.4. Redis Streams and Consumer Groups

When using Redis Streams, inspect consumer groups, pending entries, idle times, and last-delivered offsets via commands like `XINFO GROUPS`, `XINFO CONSUMERS`, and `XPENDING`. Note that an outage on a shared Redis instance takes down both **the cache and the change queue**; never base strong invalidation guarantees solely on the same failure domain without replay from a canonical source.

~~~bash
# Illustrative when the application actually uses Redis Streams.
redis-cli XINFO GROUPS catalog-invalidation
redis-cli XPENDING catalog-invalidation cache-consumers
~~~

`XPENDING` shows pending messages within a consumer group, **not** unprocessed backlog upstream in producers or other brokers. Consumers can lag prior to delivery or ack incorrectly; continue measuring source commit watermarks and last applied revisions.

### 12.5. Measure Backlog in Time, Not Only Message Count

A queue with 100,000 events drained at 50,000/s clears in ~2 seconds if producers stop and costs are uniform. A queue with 100 events taking 2 minutes each severely breaches SLOs. Compute:

~~~text
netBacklogGrowth = enqueueRate - successfulApplyRate
estimatedDrainTime ≈ backlog / sustainedApplyRate
~~~

`estimatedDrainTime` is an **approximation** assuming uniform task costs and no new arrivals; it does not replace oldest age, actual commit-to-visible lag, or source read consistency. Multiple updates to the same dataset can coalesce/advance epochs by version, but **never drop critical events** needed for rebuilds.

## 13. Connections and Queues in Async Redis Clients

### 13.1. Async Does Not Mean Unbounded

An async Lettuce client can enqueue huge numbers of futures/pending commands over just a few connections. If the network or Redis server slows down, **in-flight commands awaiting replies** accumulate, dragging along Java objects/futures, buffers, timeout callbacks, and GC pressure.

~~~text
Incoming async commands:   15.000/s
Completed commands:        10.000/s
Pending growth:             5.000/s
After 30 seconds:         ~150.000 pending (if uncapped)
~~~

Do not rely solely on Redis `connected_clients` for safety. Monitor **in-flight command counts**, timeouts, client-side queues/waits (where supported), Netty/event-loop CPU, Redis RTT p95/p99, and buffer memory. Metric names vary by client version; wrap with bounded-tag instrumentation when native metrics are absent.

### 13.2. Different Pending States

| State | Meaning | How to inspect |
| --- | --- | --- |
| Waiting for pool borrow | Could not acquire connection | Pool waiters / acquire latency / timeouts |
| Queued client-side | Command created but not yet written/flushed | In-flight/queued count, client event loop |
| Sent with no response | Network/server processing or delayed reply | RTT/timeout, Redis CPU/SLOWLOG/network |
| Retries/reconnect | Commands held or replayed per policy | Retry count, reconnect rate, duplicate-work risk |
| Application callback backlog | Reply arrived, handler/executor slow | Callback executor queue/run latency |

Inspect command/client semantics before enabling retries: `GET` is generally safe to retry under defined bounds, whereas `INCR`, `SETNX`, Lua, stream `ACK`, or lock operations after a timeout may **already have executed** on Redis—blind retries amplify side effects.

### 13.3. Timeouts Do Not Cancel In-Flight Work

The client request may time out while the command remains in transit or executing on the server. When measuring queues and in-flight counts, distinguish timed-out logical requests from lingering physical work. Combine overall deadlines, command timeouts, max queued commands/concurrency, and load shedding; never add more Redis connections to "drain" a backlog if Redis CPU is already saturated.

### 13.4. Pipelining and Batching Also Need Caps

Redis pipelining reduces RTT overhead, yet oversized batches bloat request/response buffers, memory, and head-of-line latency for other requests. Monitor batch sizes, outstanding bytes, queue wait, and p99, enforcing upper bounds and backpressure. In Redis Cluster, a pipeline spanning slots/shards fans out into multiple subrequests—never mistake a single method call for one network round trip or one atomic transaction.

## 14. Connections, Queues, and Memory Can Trigger Cascading Failures

### 14.1. Failure Chain from Excessive Refreshing

~~~mermaid
flowchart TD
    A["Synchronized TTL / cold Redis"] --> B["Cache misses & refresh submissions rise"]
    B --> C["Refresh queue depth / oldest age climb"]
    C --> D["Hikari active nears max and pending climbs"]
    D --> E["Source read latency rises"]
    E --> F["Queue drain rate drops"]
    F --> G["Tasks/futures stay live in heap longer"]
    G --> H["GC pauses / process RSS rise"]
    H --> I["Application p99 rises + client retries"]
    I --> B
~~~

Many teams spot Hikari pending at the end and bump `maximumPoolSize`, when the **initial trigger** was cache misses/refreshes arriving faster than the source could handle. Plot miss rate, enqueue rate, queue depth, source in-flight, query p99, GC, and HTTP retries along the same timeline.

### 14.2. Isolating Bottlenecks by Signals

| Situation | Observed metrics | Priority diagnosis |
| --- | --- | --- |
| Heap climbs, queue climbs, CPU flat | Tasks waiting long, retained closures/futures | Unbounded queue / blocked downstream |
| Redis RSS climbs while `used_memory` flat | Fragmentation or buffers | Inspect allocator / replication / persistence |
| Redis connections climb with request rate | Connect/reconnect/borrow churn | Missing reuse, pool misuse, failover |
| Hikari active=max, pending climbs, DB CPU high | Source saturated | Admission, query cost, traffic amplification |
| Hikari active=max, DB CPU low | Long transactions/locks/connection leaks | Query waits, blocking dependencies, thread dumps |
| Queue depth low yet oldest age very high | Hung task / priority starvation | Worker health, deadlock, poison message |
| High hit ratio yet rising stale violations | Invalidation queue lag | Source revisions and consumer checkpoints |
| Redis evictions rise, key count flat | Capacity churn, cache pollution | Admission, hot keys, `maxmemory` policy |
| Redis healthy yet API p99 rises | Caffeine GC, JDBC pool, or HTTP layer | Inspect entire pipeline, not only Redis |

### 14.3. Correlation Is Not Causation

When GC pauses and Redis latencies rise together, slow Redis may be piling up Java futures and triggering GC—**or** stop-the-world GC pauses may stall the Redis client event loop and cause apparent timeouts. Cross-check timestamps, thread dumps, command/RTT metrics, and controlled experiments. Never tune Redis memory to cure an in-JVM foreground queue problem.

## 15. Capacity Planning: Coordinating Heap, Connections, and Queues

### 15.1. Per-Pod Budget

~~~text
Pod memory limit:                  2 GiB
Java heap max:                    1.2 GiB
Caffeine target memory estimate:  180 MiB
Refresh queue capacity:           200 tasks
Redis/JDBC buffers, native stack, metaspace: remainder
Headroom for GC, bursts/serialization: must be measured
~~~

These figures are illustrative. `Caffeine maximumWeight=180MiB` (with a weigher) does not mean JVM heap stays at 180 MiB, and total heap/cache/queue usage cannot be summed by double-counting shared object references. Measure process RSS/cgroup working set and container limits, not `jvm.memory.used` alone.

### 15.2. Fleet-Wide Budget

Suppose 30 pods each have a Hikari pool max of 20:

~~~text
30 × 20 = 600 potential JDBC connections.
Total DB limit: 700 connections (assumed).
Other services: 180 connections.
=> Total 780 > 700 before admin/batch jobs.
~~~

A **pool size that looks fine on one pod breaks at fleet scale**, especially during HPA scale-out. Reserve headroom for writers and maintenance, and use connection proxies, limiters, or workload isolation where needed. Adding connections never increases DB CPU or IOPS.

### 15.3. From Latency to Concurrency

If the backend sustains 300 source reads/s averaging 80 ms each:

\[
L \approx 300 \times 0{,}08 = 24
\]

About 24 reads run concurrently by Little's Law near steady state. At the same throughput, if latency jumps to 400 ms, concurrency climbs to ~120 in-flight—a pool of 24 immediately builds a backlog. Calculations never replace DB benchmarks because service times degrade as contention, locks, and query mix worsen.

### 15.4. Queues Must Not Hide Capacity Shortfalls

A 20,000-task queue can take minutes to drain while API freshness allows only 10 seconds. Size queues from **maximum deadline × sustained drain rate**, unless tasks outlive requests validly. Best-effort refreshes can coalesce or drop stale work; source-commit invalidations require durable replay and lag SLOs. Never apply the same queue policy to both.

### 15.5. Bound New Cache Keys

At 2,000 distinct new keys/s with a 120s TTL, nearly 240,000 entries can coexist before eviction kicks in. A 2 KiB average Redis value excludes key and allocator overhead; Caffeine also maintains per-pod object graphs. Unbounded admission hits **memory + source misses + queue backlog** simultaneously. Combine `maxSize`/`maxWeight`, TTL, admission rules, source rate limiters, and metric cardinality bounds.

## 16. Dashboards and Alerts: From Symptoms to Root Causes

### 16.1. Minimum Rows for an Operational Dashboard

| Dashboard row | Charts to place side by side | What on-call looks for |
| --- | --- | --- |
| Users | API RPS, p95/p99, 5xx/429, degraded responses | Are we breaching SLO? |
| Cache L1/L2 | Hit/miss/load rate by region; errors/timeouts | Which tier causes misses/fallbacks? |
| JVM/Caffeine | Entries, eviction rate, heap %, GC pause, process RSS | L1 churn, GC pressure, or memory leak? |
| Redis memory | used, RSS, maxmemory, fragmentation, evictions, expirations | Near OOM or eviction churn? |
| Redis connections | connected/blocked clients, reconnects, command p99 | Pool, network, or server bottleneck? |
| Source JDBC | Hikari active/idle/pending/max; borrow latency; DB QPS/p99 | Are misses saturating the DB? |
| Refresh tasks | queue depth, oldest age, active workers, rejected, run p99 | Are load/refresh tasks progressing? |
| Invalidation/CDC | oldest age, applied lag, revision gap, retries | Is post-commit freshness within SLA? |
| Infrastructure | CPU, network, disk, pod OOM/restarts, HPA replicas | Which physical resource is limiting? |

Never collapse everything into "cache health = 95%". An app with 99% hits, 5-minute outbox lag, stale inventory, and Redis RSS pinned at the container limit is not healthy.

### 16.2. Sample PromQL: Always Match Real Exported Series

Caffeine/Hikari/Micrometer metric names in Prometheus vary by version, exporter, and tags. These queries are **examples** to adapt to the real metrics emitted:

~~~promql
# Hikari pending connections per application/pool (illustrative names)
max by (application, pool) (
  hikaricp_connections_pending{application="catalog-api"}
)

# Rate of cache hits if exported as a counter with _total
sum by (cache) (
  rate(app_cache_hits_total{application="catalog-api"}[5m])
)

# Queue depth of a manually bound refresh executor
max by (executor) (
  app_cache_refresh_queue_depth{application="catalog-api"}
)
~~~

If `app_cache_hits_total` does not exist, inspect `/actuator/prometheus` rather than creating empty charts and concluding hits = 0. `rate` needs enough samples and compatible grouping tags; never merge metrics from different `CacheManager`s without distinguishing `layer`.

### 16.3. Two-Tier Alerting: Early Warning vs. Real Impact

| Level | Example condition | Action |
| --- | --- | --- |
| **Early warning** | Redis RSS approaching container headroom and climbing; Caffeine eviction rate jumping | Inspect capacity, key cardinality, memory pressure |
| **Early warning** | Hikari pending rising, queue oldest age nearing freshness budget | Throttle admission/refresh, inspect source |
| **Critical alert** | API p99 breaches SLO + source pool saturated | Enable bounded fallback / load shedding, protect writes |
| **Critical alert** | Invalidation commit-to-applied lag exceeds stale budget | Bypass/restrict cache per policy, check consumer |
| **Critical alert** | Pod OOM/restart from heap or Redis `maxmemory` errors | Protect source before clearing or restarting cache |

Set thresholds from **baselines, workloads, SLOs, pod counts, and failure domains**—never hardcode "70% memory always pages red". At low traffic and high refresh rates, 30-second windows are noisy; use appropriate windows and hysteresis to prevent flapping.

### 16.4. Never Put Raw Cache Keys Into Metric Labels

Putting 1 million keys into a `cache_key` tag creates millions of series and overloads Prometheus/OTel pipelines. Use only bounded labels like `application`, `layer`, `cache_name`, `operation`, `result`, `executor`, `pool`, `environment`, and `tenant_tier`. To inspect a specific key, use sampled traces or redacted structured logs—never cluster-wide raw sensitive key logging.

### 16.5. Measure From Both Client and Server Perspectives

Redis `SLOWLOG` tracks server-side command execution; client `GET p99` includes network, queue/borrow wait, and serialization. Hikari pending measures waiting inside the app pool; DB query latency measures another stage. Neither alone is "total latency". Use distributed tracing with appropriate spans and sampling, keeping sensitive data out of span attributes.

## 17. Instrumenting Task Wait and Run Times: Java Example

Queue depth shows only waiting task count; adding `enqueue → start` and `start → finish` reveals whether you **lack workers** or **the source is slow**.

### 17.1. Wrapper Measuring Wait, Run, and Rejection

~~~java
// MeasuredRefreshSubmitter.java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class MeasuredRefreshSubmitter {
    private final ThreadPoolTaskExecutor executor;
    private final Timer queueWait;
    private final Timer taskRun;
    private final Counter rejected;
    private final Counter failed;

    public MeasuredRefreshSubmitter(
            ThreadPoolTaskExecutor executor,
            MeterRegistry registry) {
        this.executor = executor;
        this.queueWait = registry.timer(
                "app.cache.refresh.queue.wait",
                "executor", "catalogRefresh");
        this.taskRun = registry.timer(
                "app.cache.refresh.run",
                "executor", "catalogRefresh");
        this.rejected = registry.counter(
                "app.cache.refresh.rejected",
                "executor", "catalogRefresh");
        this.failed = registry.counter(
                "app.cache.refresh.failed",
                "executor", "catalogRefresh");
    }

    public void submit(Runnable action) {
        long enqueuedAt = System.nanoTime();
        try {
            executor.execute(() -> {
                queueWait.record(
                        System.nanoTime() - enqueuedAt,
                        TimeUnit.NANOSECONDS);
                long startedAt = System.nanoTime();
                try {
                    action.run();
                } catch (RuntimeException failure) {
                    failed.increment();
                    throw failure;
                } finally {
                    taskRun.record(
                            System.nanoTime() - startedAt,
                            TimeUnit.NANOSECONDS);
                }
            });
        } catch (TaskRejectedException queueFull) {
            rejected.increment();
            throw queueFull;
        }
    }
}
~~~

`System.nanoTime()` is a monotonic clock suitable for **elapsed durations within one JVM**, never for cross-pod timestamp comparisons. If you need `oldest queued task age` **at scrape time**, maintain unstarted task metadata in a bounded/synchronized structure or dedicated queue instrumentation rather than scanning the queue per request. For tasks canceled before starting, track cancellations and queue eviction too; this wrapper counts tasks that actually start or get rejected.

### 17.2. Enforce Source Deadlines and Drop Obsolete Work

A refresh task sitting 30 seconds in queue may already be obsolete after an event bumped the epoch from 42 to 43. When the worker starts, check current revision/generation and deadline to **skip stale work** instead of hitting the DB for old data. Track `tasksSkippedObsolete` separately from errors. Never apply arbitrary task dropping to outbox/CDC events that carry delivery guarantees; use proven version-based coalescing instead.

### 17.3. Histograms and Percentiles

Timers record count and total time; computing fleet p95/p99 requires `distribution`/`publishPercentileHistogram` configuration. Never substitute mean queue wait for tail latency. At low sample counts, p99 is noisy; apply minimum-traffic guards on SLO alerts and keep foreground vs. background executors separate.

### 17.4. Do Not Double-Count Failures

When a source loader throws, multiple counters may increment together:

~~~text
refresh_failed +1
cache_load_failure +1
db_query_timeout +1
http_request_503 +1
~~~

These are four **observation points along one journey**, not four separate incidents. Traces/correlation IDs connect them, and dashboards should document semantics so nobody sums raw error counts and reports "4 failed requests".

## 18. Testing and Fault Injection for Memory, Connections, and Queues

### 18.1. Deterministic Queue Capacity Test

JUnit 5 test verifying an executor with one worker, one queue slot, and rejection of the next task using latches rather than sleeps:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class CacheRefreshQueueTest {
    @Test
    void rejectsWhenWorkerAndQueueAreOccupied()
            throws Exception {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.initialize();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch secondDone = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test release timeout");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            executor.execute(secondDone::countDown); // 1 queued task

            assertThrows(TaskRejectedException.class,
                    () -> executor.execute(() -> {}));

            assertEquals(1,
                    executor.getThreadPoolExecutor().getQueue().size());
        } finally {
            release.countDown();
            assertTrue(secondDone.await(2, TimeUnit.SECONDS));
            executor.shutdown();
        }
    }
}
~~~

`await` timeouts are **test safety bounds**, not relying on lucky scheduling races. In CI, verify how `TaskRejectedException` wraps exceptions per Spring version/handler and ensure teardown never hangs on assertion failures.

### 18.2. Testing Caffeine Memory

~~~text
Setup:
  Caffeine maximumSize=100, recordStats enabled.
  Insert 1.000 distinct keys, repeatedly accessing a hot subset.

Verify:
  estimatedSize converges toward bound after maintenance.
  No OOM as keys continue arriving.
  Eviction count/rate climbs per policy; not confused with expiry.
  Hot-key hit ratio/reuse and source QPS remain measured.
  For large values, compare maximumWeight vs. maximumSize.
~~~

Never assert `estimatedSize() == 100` **immediately** after every `put`; Caffeine maintenance/eviction does not always reflect synchronously. Call `cache.cleanUp()` in unit tests when forcing maintenance to verify post-cleanup bounds; dedicated benchmarks measure real GC and heap impact.

### 18.3. Testing Redis Client Connections

Simulate Redis latency, connection refusals, and Redis Cluster failovers in a test environment. Measure:

- App `Redis GET p99`, timeout types, in-flight commands, and client pool borrow wait.
- Redis `connected_clients`/`rejected_connections`/`blocked_clients`/`SLOWLOG` across stages.
- Reconnect/churn rates, buffer/heap usage, and event-loop responsiveness.
- Never open a new client/connection per request when the client library supports reuse.
- On Redis timeout, verify source admission protects DB and cache errors do not become `NotFound`.

Never run `CLIENT KILL`/`FLUSHALL` in production to test failures without an approved procedure; admin commands impact shared data and clients broadly.

### 18.4. Testing Hikari and DB Fallback Storms

~~~text
Cache healthy:
  source reads ~200/s; low active pool.

Redis outage + cold L1:
  load 2.000 requests/s.

Expectations:
  Hikari active <= configured pool max.
  Pending does not grow unbounded; source rate/bulkhead admission engages.
  API returns clean degraded/503 instead of 100% timeouts.
  Critical writes retain headroom.
  After Redis reconnect, cold misses do not trigger a second overload wave.
~~~

`active <= max` proves only that the pool capped connection count, **not** that the DB is healthy. Check DB QPS, CPU, locks, p99, and business workflows. Test at realistic pod counts under HPA since each pod owns its own pool.

### 18.5. Testing Queue Freshness

Pause the outbox/CDC consumer while writers continue committing revisions. Observe:

~~~text
Source revision advances 41 -> 42 -> 43.
Consumer applied revision stays at 41.
Queue depth/oldest age or broker lag climbs.
After resume, consumer catches up to 43.
Relevant queries/cached results meet freshness contract.
~~~

Also test duplicate/out-of-order deliveries, crashes between apply and ack, reconnects after log retention expires, and resnapshot recovery. Queue depth = 0 after resuming is not enough; compare source revisions and read real data across multiple pods.

### 18.6. Testing Memory Pressure With Realistic Value Sizes

Run workloads mixing small and large values, serialized JSON, high entry counts, expiry churn, and concurrent refresh tasks. Measure post-GC heap, process RSS/container working set, allocation/GC p99, and Redis used/RSS/evictions. Compare before and after changing weighers, TTLs, or admission rather than inspecting one isolated heap dump. Also measure monitoring overhead so instrumentation never becomes a major load source.

### 18.7. Fault Injection Matrix Checklist

| Fault injection | Metrics that must react logically | Expected guardrail |
| --- | --- | --- |
| Redis memory near `maxmemory` | Eviction/`noeviction` errors, RSS, source misses | Bounded keys/values, rate admission |
| Redis TCP timeout | Client timeouts, breaker, Hikari pending | Source bulkhead / fallback budget |
| Continuous Redis reconnects | `connected_clients`/reconnect rate, command RTT | Connection reuse, bounded retries |
| Caffeine max-size churn | Eviction rate, heap allocations, DB QPS | Admission, workload partitioning |
| Refresh executor queue full | Queue utilization / rejections | Coalesce/drop best-effort, no OOM |
| Outbox consumer lag | Oldest age, source→applied gap | Replay/reconciliation/freshness alert |
| DB query latency jumps 10× | Hikari active/pending, source p99 | Query deadline, bulkhead, load shedding |
| HPA scales 5 → 40 pods | Total connections / source QPS | Global quota / max-replicas budget |
| Network jitter + retries | In-flight, attempts/request, queue backlog | Deadline / retry budget / jitter |
| Pod killed mid-invalidation | L1 version gap and stale results | Durable events / hard age / reconciliation |

## 19. Practical Scenarios: Reading Signals and Fixing the Right Bottleneck

### A. Caffeine Entries Stay Flat While JVM Heap Climbs

`estimatedSize=20000` stays flat for hours, yet live heap grows from 500 MiB to 1.1 GiB and GC pauses climb. The team concludes "Caffeine entry count didn't grow, so it's unrelated."

**Diagnosis:** Entry count does not measure value size or object graphs. Inspect average/p99 value weight, cached mutable large payloads, refresh futures, queue closures, and allocation flamegraphs. `maximumWeight`/value admission may fit better than `maximumSize`, provided you measure actual object sizes rather than guessing from entry counts.

### B. Redis `used_memory` Is Flat While RSS Nears Container Limit

`used_memory=2GiB` barely moves, `used_memory_rss` climbs to 3.6 GiB against a 4 GiB container limit, and a Redis pod gets OOM-killed.

**Diagnosis:** Check fragmentation, allocator resident memory, replication/AOF buffers, persistence fork overhead, RSS trends, and cgroups. `maxmemory` is not an RSS cap; never raise `maxmemory` near the container limit. Maintain headroom and apply allocator/defrag runbooks suited to the workload.

### C. Redis `evicted_keys` Spikes While Key Count Stays Flat

After a frontend rollout, queries carrying tracking IDs generate tons of new keys. Redis `maxmemory` caps memory, `evicted_keys` spikes, and DB QPS climbs.

**Diagnosis:** This is eviction churn / cache pollution. Track distinct new fingerprints, hit rates on hot workloads, and source reads. Fix canonicalization and admission rather than blindly adding RAM or shortening TTLs.

### D. Hikari Pending Climbs While Redis Hit Ratio Stays 97%

Product cards hit at 97%, while uncached reporting queries hog the DB pool and `hikaricp.connections.pending` climbs continuously.

**Diagnosis:** Never cite overall hit ratio as proof of low DB load. Segment by endpoint/query class, check query p99, Hikari usage, and worker queues. Cap reporting concurrency or isolate source pools instead of extending product-card TTLs.

### E. Hikari Active Pins Near Max While DB CPU Is Low

All 24 Hikari connections are active and pending climbs while DB CPU sits at 20%. Transactions are waiting on row locks or holding connections across downstream HTTP calls.

**Diagnosis:** Check transaction durations, DB wait events, locks, pool usage timers, and thread dumps. Adding DB CPU will not fix lock contention; fix transaction scopes, deadlines, and long-running operations.

### F. Redis `connected_clients` Scales With RPS

Every HTTP GET opens and closes a new Redis connection, driving up TLS handshakes and reconnect rates. `connected_clients` fluctuates while command RTT p99 climbs.

**Diagnosis:** Inspect client lifecycle, connection reuse/pooling for Lettuce/Jedis mode, connection churn, and TCP/TLS overhead. Never judge solely from point-in-time socket counts; measure connect/disconnect rates and app Redis operation latency.

### G. Few Redis `connected_clients`, Yet Async Commands Pile Up

Lettuce uses one shared connection with just dozens of `connected_clients`. The app submits 100,000 async Redis operations in seconds; futures and buffers bloat heap and GC.

**Diagnosis:** Measure in-flight commands, pending bytes/callback queues, event-loop responsiveness, and Redis p99. Async is not unbounded throughput; enforce concurrency/admission limits and max pending command budgets.

### H. Queue Depth Is Only 5, Yet Refreshes Are 15 Minutes Late

One worker holds a hung source-timeout task while 5 tasks sit behind it. `queue.depth` looks tiny so nobody reacts.

**Diagnosis:** Measure queue oldest age, task wait p99, active workers, task run duration, and timeouts. Item count alone never measures freshness. Enforce cancellation/deadlines and ensure workers recover.

### I. Refresh Queue Grows and the Team Bumps Thread Count

Executor threads increase from 8 to 64. The queue shrinks, yet Hikari pending climbs and DB p99 jumps from 100 ms to 2 seconds.

**Diagnosis:** You moved the backlog from an in-app queue onto the connection pool and DB. Size concurrency from the safe source budget, favoring single-flight and admission; never optimize queue depth by dumping all tasks downstream.

### J. Invalidation Queue Is Empty, Yet Product Lists Stay Stale

The consumer ACKed `rev42` before Redis succeeded. Broker queue depth = 0, Redis epoch stays `rev41`, and multiple API pods serve stale data.

**Diagnosis:** Queue depth does not prove cache updates succeeded. Track last source vs. applied revision, ack ordering, idempotent retries, and reconciliation; check commit-to-visible across pods rather than adding consumer workers blindly.

### K. Consumer Retries Reprocess the Same Event Forever

Event `rev42` has a schema-incompatible payload. The consumer retries endlessly, oldest age climbs, and completion rate drops despite high receive rate.

**Diagnosis:** Classify poison messages and schema migrations using controlled dead-letter and recovery strategies—never ACK and drop critical events just to look caught up. Monitor retry attempts, last successful apply, revision gaps, and replay/rebuild readiness.

### L. Redis Cluster Has Total RAM Headroom, Yet One Shard Runs Hot

Shards A/B have 50% free memory while shard C hits `maxmemory` with high evictions because tenant hash tags pin keys to one slot.

**Diagnosis:** Monitor memory, commands, clients, and latency **per Redis node**. Inspect hash tags, key distribution, hot tenants, topology, shard capacity, and resharding plans. Never treat cluster-wide average memory as real capacity headroom.

### M. Caffeine Refreshes Finish, Yet Data Remains Stale

The refresh executor queue drains to 0 and `loadSuccessCount` climbs, yet the loader reads a lagging DB replica and returns revision 41 while primary is 42.

**Diagnosis:** Task success does not prove freshness. Track source snapshot revision, replica lag, and minimum revisions; never cache rev41 under key/epoch 42 if contracts demand newer snapshots.

### N. Cold Cache After Redis Failover Overloads the Source

Redis answers `PING` and the breaker closes, yet keys are gone and every pod loads DB at once. Hikari pending, source QPS, and refresh queues surge.

**Diagnosis:** "Redis healthy" differs from "cache warm". Keep source admission/bulkheads active during recovery, pace hot-key warming, and wait for hit rates and source p99 to stabilize before lifting degraded mode.

### O. HPA Scale-Out Pushes DB Past Connection Limits

20 pods × 20 Hikari connections = 400 connections. HPA scales to 50 pods → up to 1,000 connections against a 700-connection DB limit shared with other services.

**Diagnosis:** Track max HPA replicas and aggregate connections. Size local pools/concurrency from the **global DB budget**, reserving headroom for writes. Scaling apps does not scale the database automatically.

### P. Micrometer Itself Becomes the Overload Victim

The team adds a `cache_key` tag to `cache.gets`. One million unique search keys create one million metric series, bloating Prometheus memory and scrape latency.

**Diagnosis:** Metric labels must remain bounded: cache name, operation, layer, workload class, result. Specific keys belong in sampled/redacted traces or access-controlled diagnostic tools. Observability requires its own cardinality budget.

### Q. Cumulative Counter Misread as Live Errors

Redis `evicted_keys=3_000_000` keeps an alert red even with zero new evictions today, because the counter accumulated from an old incident.

**Diagnosis:** Use `rate(evicted_keys[5m])`/increase matching your exporter, accounting for resets on restart and scrape gaps. Monitor memory and source QPS concurrently rather than alerting on raw cumulative totals.

### R. `SLOWLOG` Is Clean, Yet Redis GET p99 Is High

Redis executes GETs quickly and `SLOWLOG` is nearly empty, yet app p99 hits 800 ms due to long connection borrow waits, network issues, event loops, or client callbacks.

**Diagnosis:** `SLOWLOG` excludes network and connection-pool wait. Inspect client-side command latency, pool waiters, Netty event loops, GC, network retransmits, and Redis CPU to pinpoint the exact stage.

### S. Queue Full Yet Rejections Are Unmeasured

`ThreadPoolTaskExecutor` has `queueCapacity=200` and `AbortPolicy`. Submissions get rejected and callers swallow exceptions. Queue depth sits flat at 200 while cache refreshes fail en masse.

**Diagnosis:** Instrument `rejected`, `failed`, and `timedOut` explicitly. Best-effort refreshes can coalesce, retry boundedly, or serve stale within hard budgets; mandatory invalidations must never be dropped silently. Queue depth never reveals rejected work.

### T. Cutting TTL Makes Redis Memory Look Clean While Driving Up Source Load

Dropping TTL from 5 minutes to 20 seconds shrinks Redis memory, yet cache misses and DB QPS climb until p99 degrades.

**Diagnosis:** Capacity, freshness, and source load must balance within business SLOs. Compare hit/miss, source QPS, stale violations, memory/evictions, and queue age; tune admission, weight limits, and targeted invalidation instead of just slashing TTLs.

### U. Task Queue Isn't Full, Yet the API Breaches Deadlines

The executor queue holds 3,000 tasks out of 10,000 capacity. Completion rate is 100/s (~1s per task); tasks wait tens of seconds while the HTTP deadline is 800 ms.

**Diagnosis:** Non-full queue utilization does not mean safety. Watch oldest age and p95/p99 wait against deadlines; bound queues by **latency budget and drain rate**, not memory alone. Foreground requests must not wait on an expired backlog.

### V. Redis Client Retries After Timeout Multiply Side Effects

A rate limiter calls Redis `INCR`; the client times out after execution and retries without idempotency. The counter increments twice while pending commands pile up.

**Diagnosis:** Timeout does not prove non-execution. Separate read-only `GET` from state-mutating Redis operations; use atomic/idempotent protocols or explicit ambiguous-outcome handling instead of blind retries. Track retries by command type, not just client timeouts.

## 20. Implementation Checklist for Memory, Connections, and Queues

### 20.1. Understand Resources and Data Contracts

- [ ] Mapped the read path L1 Caffeine → Redis L2 → DB/API source, listing every memory store, connection pool, executor, and event queue.
- [ ] Assigned owners and SLOs per cache region/workflow covering API p95/p99, source QPS, freshness, and correctness.
- [ ] Separated query-key cardinality, entry counts, bytes/weights, heap/RSS, fragmentation, and container limits.
- [ ] Separated cache hit, miss, expired, evicted, invalidated, Redis unavailable, and source unavailable.
- [ ] Prevented metrics/logs from exposing tenant/user identifiers or exploding time-series cardinality.

### 20.2. Caffeine and JVM

- [ ] Enabled `recordStats()` where hit/miss/load/eviction metrics are needed, and verified binder/metrics actually appear.
- [ ] Tracked `estimatedSize` vs. capacity configs, hit/miss/eviction rates, and load durations/errors.
- [ ] Considered `maximumWeight`/weighers for skewed value sizes and measured real heap/object footprint.
- [ ] Tracked heap used/live data, GC pauses, allocations, process RSS, and container memory working set.
- [ ] Observed per-pod metrics (max/trend) rather than cluster averages alone, with OOM/restart alerts.
- [ ] Measured expiry, eviction, and invalidation separately instead of treating `evictionCount` as all removals.
- [ ] Prevented unbounded input-driven cache keys/TTLs from causing unobservable entry churn and pressure.

### 20.3. Redis Memory and Connections

- [ ] Collected `INFO memory/stats/keyspace/clients/commandstats` securely per Redis node/shard.
- [ ] Correlated `used_memory`, `used_memory_rss`, fragmentation, `maxmemory`, and container headroom.
- [ ] Monitored `evicted_keys`/`expired_keys` rates alongside keyspace hits/misses and DB source QPS.
- [ ] Set alerts for eviction churn, `noeviction` write failures, RSS growth, hot shards, and key-count anomalies.
- [ ] Distinguished Lettuce shared/async connections, Jedis pool/borrow waits, and blocking/pubsub connections.
- [ ] Collected command p95/p99 at the client separately from server-side `SLOWLOG`/`LATENCY`.
- [ ] Bounded async pending commands/buffers, retries, and reconnect churn; low socket count alone is not proof of safety.
- [ ] Avoided running `CLIENT LIST`, `KEYS *`, or full keyspace scans per request for monitoring/quotas.

### 20.4. Hikari/Source and Multi-Pod Systems

- [ ] Collected Hikari active/idle/pending/max and acquire/usage/timeout metrics alongside DB sessions/locks/query latency.
- [ ] Calculated total pool size/concurrency across max HPA replicas plus other workloads, reserving write headroom.
- [ ] Routed cache misses, refreshes, and source fallbacks through rate/concurrency admission so Redis outages never flood DB.
- [ ] Enforced query deadlines, cancellation/retry budgets, bulkheads, and per-workload query-cost caps.
- [ ] Investigated high pool pending alongside DB p99/CPU/locks rather than raising pool sizes indefinitely.
- [ ] Tested Redis outages and cold recoveries measuring real source QPS, Hikari pending, and API p99.

### 20.5. Executors, Task Queues, Outbox, and CDC

- [ ] Refresh/prewarm/invalidation executors have bounded workers/queues, explicit rejection policies, and named threads.
- [ ] Tracked queue depth/capacity, oldest task age, wait p95/p99, run p95/p99, active workers, and completion/failure/rejection counts.
- [ ] Capped task payload sizes, wait deadlines, retries, and in-flight source work to avoid heap exhaustion.
- [ ] Coalesced/skipped obsolete refresh tasks by epoch while preserving durable delivery obligations for invalidations.
- [ ] Tracked outbox/CDC received, applied, failed, retry age, last source/applied revision, and commit-to-visible lag.
- [ ] Avoided treating `queue depth = 0` or consumer ACKs as proof of data convergence; tested multi-pod readbacks/query freshness.
- [ ] Implemented replay, reconciliation, and resnapshot paths for offline consumers, out-of-order events, or expired logs.
- [ ] Enforced pending counts/bytes, command p99, and backpressure on async Redis clients to prevent unbounded future growth.

### 20.6. Dashboards, Alerts, Deployment, and Security

- [ ] Verified real metric names/tags in `/actuator/metrics`, `/actuator/prometheus`, and Redis/JVM/DB exporters for exact versions.
- [ ] Protected Actuator/Prometheus endpoints with auth and network policies rather than leaving them public.
- [ ] Built dashboards per app/pod, Redis shard, pool, executor, region, and critical workflow.
- [ ] Interpreted cumulative counters with windowed `rate`/`increase`, never comparing cumulative `evicted_keys` to "evictions/s".
- [ ] Configured early alerts for memory headroom, queue wait/oldest age, Hikari pending, and Redis command p99.
- [ ] Configured impact alerts for API SLOs, source overload, stale violations, failed invalidations, and OOMs.
- [ ] Enforced finite label cardinality; excluded raw cache keys, product IDs, tokens, arbitrary SQL, and URL queries.
- [ ] Used sampled traces distinguishing Redis client RTT, pool borrow, source query, queue wait, and task execution.
- [ ] Assigned owners and triage/capacity runbooks to every alert; removed unactionable noise.
- [ ] Validated TTL, eviction, pool size, and worker count changes with load tests rather than a single pretty graph.

### 20.7. Quick Diagnostic Runbook When p99 Starts Climbing

**Step 1 — Identify symptoms:** Which workload, pods, or region sees higher API p99 and 5xx/degraded responses? Are current-data transactions impacted? Never disable stale or authorization checks just to preserve HTTP 200s.

**Step 2 — Check which layer shifted first:** Caffeine miss/eviction/GC, Redis RTT/memory/clients, Hikari pending, queue age, or source query latency. Use a shared timeline segmented by cache region; never stop investigating at "Redis PING is OK".

**Step 3 — Protect the source:** When misses/fallbacks climb, enforce source admission/bulkheads, cap retries/refreshes, and protect critical writes. If the source nears saturation, serve bounded-age stale/degraded or reject per business contract—never flush the entire cache blindly.

**Step 4 — Separate pathology:** Is heap/RSS growing from cached values or pending tasks? Is Redis memory pinned with eviction churn? Connection leak vs. reconnect storm? Queue deep due to high arrivals vs. slow workers? CDC lagging from event backlog vs. failed invalidation applies?

**Step 5 — Recover safely:** After Redis failover, keep source quotas enabled while caches are cold, pace hot-key warming, and verify Caffeine L1/Redis L2/source revisions converge. For CDC, compare last source vs. last applied revisions and replay/reconcile gaps.

**Step 6 — Postmortem:** Capture incident milestones, memory/connection/queue graphs, source QPS/p99, event lag, and client behavior; refine budgets, runbooks, and regression tests. Never declare success simply because memory dropped if DB overloaded or staleness breached SLO.

### 20.8. Four Questions Before Closing an Alert

1. **Does memory truly have headroom?** Have you checked Caffeine heap/GC and per-node Redis `used_memory`, RSS, buffers, and evictions?
2. **Are connections unblocked?** Have Redis client waits/in-flight, Hikari active/pending, and DB CPU/locks stabilized?
3. **Are queues actually caught up?** Are queue depth, oldest age, rejections, completed/failed tasks, and last applied revisions accurate?
4. **Are users getting accurate results?** Are API p99, source QPS, commit-to-visible freshness, security checks, and HTTP/CDN caches within contract?

### 20.9. Diagnostic Summary Table

| If you see... | Check first... | Do NOT reflexively... |
| --- | --- | --- |
| High Redis RSS | used vs. RSS, allocator, replica buffers, container headroom | Raise `maxmemory` right away |
| High Caffeine churn | Distinct-key rate, hot-key reuse, evictions, value weight | Only raise `maximumSize` |
| High Redis client timeouts | Client borrow/queue, event loop, network RTT, server CPU | Raise timeouts indefinitely |
| High Hikari pending | DB slow queries/locks, source admission, fleet pool capacity | Raise JDBC pool per pod |
| Deep refresh queue | Arrival/completion, task wait/run, source budget | Add threads until DB overloads |
| Empty CDC queue yet stale data | Last applied revision, checkpoints, L1 reconciliation | Treat the broker as source of truth |
| High hit ratio yet slow API | Query mix, source p99, GC, retries, HTTP/CDN | Optimize hit ratio alone |
| Redis recovered yet DB load stays high | Cold cache, miss rate, paced warmup, and fallback quota | Turn off rate limiters immediately |

**Key takeaway:** Observability in `DATA_CACHING` does not end at hits and misses. **Memory** tells you whether cached copies consume resources or suffer eviction; **connections** tell you whether Redis, JDBC pools, and downstreams handle active concurrency; **queues** tell you whether refresh and invalidation tasks keep up with freshness requirements. Inspect them **on the same timeline**, alongside source QPS, request p95/p99, revision lag, access control, and correctness. When memory, connections, or queues hit limits, the right fix is usually **controlled load shedding, concurrency bounds, better admission, and protecting freshness contracts**—not merely throwing more memory, connections, or threads to push the bottleneck to the next tier.
