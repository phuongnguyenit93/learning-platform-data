# Evaluating Cost and Complexity Before Adding Another Tier

## 1. Adding a Cache Tier Is Not Just Adding One Fast Lookup

In the **DATA_CACHING** module, caches lower latency and load on authoritative data sources while maintaining correctness, freshness, and capacity control. As systems grow, a common pitch is: "We already have Redis; adding Caffeine in front will make it faster," or "We already have two tiers; let's add an edge/CDN layer to cut traffic further."

That pitch **can be right**, yet every new tier also introduces another data copy, another set of TTL/eviction rules, another place capable of serving stale data, another failure path, and more metrics to operate. Costs extend well beyond RAM and server bills.

Suppose a product API currently reads **Redis → database**. Engineering wants to add **Caffeine L1** in each JVM:

~~~mermaid
flowchart LR
    U["Request"] --> L1["Caffeine L1: local cache"]
    L1 -->|"MISS"| L2["Redis L2: shared cache"]
    L2 -->|"MISS"| D[("Database / authoritative source")]
    D --> L2
    L2 --> L1
~~~

An L1 hit saves a network hop to Redis. Yet deleting a product price in Redis does not clear L1 across all JVMs. With eight instances, one key can live in **eight separate L1 copies**, plus Redis and any client/CDN caches.

> **Decision principle:** Add a tier only when you have evidence of a bottleneck that the new tier solves, quantified benefits along the real read path, and acceptable consistency and operational costs.

This lesson in the **Multilevel Caching** chapter shows how to reason before building—never assuming "more tiers is always better."

## 2. Distinguish Tier Roles Before Evaluating

A typical stack spans several storage positions:

| Tier | Example | Typical Strengths | Significant Trade-Offs |
| --- | --- | --- | --- |
| **In-request cache** | Memoization inside one HTTP request | Eliminates repeated computations mid-request | Does not help other requests; very narrow scope |
| **In-process L1** | Caffeine inside each Spring Boot JVM | Zero-network lookups, very low latency | Each instance holds isolated copies; lost on restart |
| **Shared L2** | Redis accessed by multiple instances | Shares copies, cuts DB QPS cluster-wide | Network/serialization, `maxmemory`, cluster operations |
| **Edge / browser / CDN** | HTTP caching for cacheable resources | Cuts backend round trips and origin traffic | Harder purge control, authorization, `Vary` keys, and edge freshness |
| **Authoritative source** | Primary DB or owning service | Guarantees source consistency contract | Query cost, latency, contention, and QPS ceilings |

**Names like L1 and L2 are relative to the read path.** Caffeine is L1 and Redis is L2 inside a Java service; yet a CDN sitting in front of the service becomes the first tier encountered by browsers.

Distinguish a **cache** from a **read replica**. A read replica offloads the primary yet lags behind replication; it is not simply equivalent to a TTL-based cache. Introducing read replicas still demands evaluating consistency, read routing, and failover behavior.

Adding a tier does not mean caching every data type everywhere. You might cache only public catalog pages at the CDN, hold only a few thousand ultra-hot keys in Caffeine, keep the rest in Redis, and send payment decisions straight to the authoritative source.

## 3. Start from Measurable Goals, Not Products

Before adding caching, write down the **current bottleneck** and target metrics:

1. **Latency:** Is the API breaching p95/p99 SLOs due to Redis calls, DB queries, or payload serialization?
2. **Source load:** Is the database hitting QPS/pool limits from cache misses, or is Redis itself the bottleneck?
3. **Bandwidth:** Is network traffic to the shared cache significant, especially for large payloads?
4. **Availability:** Does a new tier cushion single-tier outages, or add another fragile dependency?
5. **Freshness budget:** How long can the business tolerate stale reads? Is read-your-writes required?
6. **Capacity:** Does the hot working set genuinely fit each instance's RAM after accounting for overhead?
7. **Complexity:** Can the team implement and operate invalidation, monitoring, rollouts, and failure handling?

Example of a good goal: **cut Redis GETs on the product-view endpoint by 65% without exceeding a 10-second stale-read cap and without hurting p99 during JVM restarts**.

Example of a weak goal: **"add Caffeine to raise hit rate."** Hit rate can rise while total cost, staleness, and stability all worsen.

### Clearly Define Which Requests May Use the Cache

| Operation Class | Could Benefit from L1? | Conditions |
| --- | --- | --- |
| Public catalog reads, infrequent edits | Usually yes | Tenant/locale-scoped keys; TTLs and invalidation |
| High-frequency config reads | Possibly | Reliable cross-instance update propagation |
| Permission-gated personal reads | Very restricted | Never mix scopes; enforce authorization properly |
| Approximate inventory display | Possibly | UI clarifies it is not a stock reservation guarantee |
| Checkout pricing, holds, fund transfers | Never trust copies for final decisions | Execute at authoritative source with atomic check/write |
| One-off export/batch results | Usually unfit for L1 | Avoid evicting interactive hot keys |

## 4. Conditional Hit Probability Model per Tier

Never add or multiply hit rates measured over mismatched request populations.

Notation:

- \(\lambda\): total read requests/second entering the measured path.
- \(h_1=P(\text{L1 HIT})\): L1 hit probability across **all requests**.
- \(h_2=P(\text{L2 HIT}\mid\text{L1 MISS})\): L2 hit probability **among requests that missed L1**.
- \(t_1\): L1 lookup duration per request.
- \(t_2\): L2 lookup duration for an L1-missed request.
- \(t_D\): authoritative source read duration when both tiers miss.

In a simple model ignoring errors and concurrency effects, expected Redis and DB QPS are:

\[
\mathrm{RedisQPS}\approx \lambda(1-h_1)
\]

\[
\mathrm{SourceQPS}\approx \lambda(1-h_1)(1-h_2).
\]

Combined **end-to-end hit rate**, counting valid `FOUND`/hits under one contract, is:

\[
H_{\mathrm{combined}}
=h_1+(1-h_1)h_2.
\]

This formula does not assume independent hit events: \(h_2\) is defined **conditionally** on L1 misses. That detail matters because traffic reaching Redis after L1 is a "colder" key distribution than raw incoming traffic.

### Expected Access Latency in the Simple Model

Assuming roughly constant branch times and no errors:

\[
E[T]\approx t_1+(1-h_1)\left[t_2+(1-h_2)t_D\right].
\]

This computes **expected mean latency**, not **p95/p99**. Real latency includes app processing, marshaling/serialization, queuing, cache writes, lock waits, and network/GC variance. For heterogeneous misses, replace \(t\) with conditional expectations.

## 5. Quantitative Example: How Much Gain and Which Assumptions Are Unproven?

Suppose a system receives **10,000 product read requests/second**.

**Option A — Redis then DB:** Observe a 95% Redis hit rate on this traffic. With one DB query per Redis miss, the source receives roughly:

\[
10{,}000\times 0.05=500\ \text{reads/second}.
\]

**Option B — Caffeine L1 then Redis L2 then DB:** Suppose a trial yields 70% L1 hits, and Redis hits 90% **of L1 misses**:

\[
\mathrm{RedisQPS}=10{,}000\times0.30=3{,}000.
\]

\[
\mathrm{SourceQPS}=10{,}000\times0.30\times0.10=300.
\]

Assuming reference latencies of **0.1 ms** for L1, **2 ms** for Redis, and **15 ms** for DB:

\[
E[T_A]\approx2+0.05\times15=2.75\ \mathrm{ms}.
\]

\[
E[T_B]\approx0.1+0.30(2+0.10\times15)=1.15\ \mathrm{ms}.
\]

| Illustrative Metric | Redis → DB | Caffeine → Redis → DB |
| --- | ---: | ---: |
| Incoming requests | 10,000/s | 10,000/s |
| L1 hit rate | None | 70% |
| Redis hit rate on traffic reaching Redis | 95% | 90% |
| Redis lookups | 10,000/s | 3,000/s |
| DB lookups | 500/s | 300/s |
| Modeled mean latency | 2.75 ms | 1.15 ms |

**Do not conclude that adding L1 always drops DB QPS from 500 to 300.** Those hit rates represent **two separate observed/assumed scenarios**. When hot keys already hit Redis reliably, L1 mainly saves Redis QPS and network calls rather than cutting DB misses. Raising TTLs at L1 or Redis can make charts look nicer while breaking freshness budgets.

Run A/B tests or canaries on equivalent workloads, comparing real p99 and stale reads rather than treating illustrative table values as guarantees.

## 6. New Costs That Can Outweigh Lookup Savings

Assess **total cost of ownership (TCO)**:

| Cost Category | What a New Tier Adds | How to Estimate |
| --- | --- | --- |
| **Memory** | Every JVM holds L1 copies plus object/key overhead | MB per instance × instance count + headroom |
| **CPU / GC** | Object allocations, serialization, stats, invalidations | CPU, allocation rate, before/after GC pauses |
| **Network** | L2 calls still run on misses; added invalidation events | Bytes/s and request counts per tier |
| **Cache operations** | Multi-tier writes, multi-tier deletes, refreshes | GET/SET/DEL/s, queues, and CPU |
| **Code complexity** | Multi-cache adapters, failure states, reconciliation | Extra paths, tests, and review effort |
| **Infrastructure** | Redis HA, monitoring, event buses, durable brokers if needed | Infra resources and ops overhead |
| **Staleness** | Local tier may miss invalidations | Stale-read rate, convergence lag, business impact |
| **Deployments** | Cold starts, multi-instance warm-up, version skew | Rollout DB QPS spikes and request p99 |
| **Incidents** | Fallbacks, retry storms, partial tier disconnects | Fault tolerance and runbook complexity |
| **Engineering time** | Design, on-call, capacity planning, training | Ongoing maintenance hours |

If Redis network savings are modest while building reliable pub/sub invalidation across dozens of JVMs is heavy, adding L1 may **not be worth it** for that team and application.

## 7. Capacity: One Key Can Live on Many Machines Simultaneously

Suppose Caffeine L1 holds an average **80 MiB of payload per instance** across **8 instances**. Local payloads alone consume roughly:

\[
8\times80=640\ \mathrm{MiB}.
\]

Autoscaling to **20 instances** pushes local payloads to **1,600 MiB** before Java object overhead, keys, metadata, and heap headroom—while Redis still keeps another copy of those keys.

Look beyond **total bytes** to whether L1 holds **the working set re-accessed on each instance**. When load balancers spread requests broadly, the same hot keys duplicate on every instance. When traffic shards by tenant or session, instances may retain distinct hot sets.

### Entry Count and Bytes Are Distinct Budgets

~~~java
Cache<String, ProductView> local = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
~~~

`maximumSize(10_000)` bounds nominal entry count, **not** exact heap bytes. When value sizes vary widely, use `maximumWeight` with an accurate `weigher` and measure real heap. Application weights rarely capture full internal overhead.

### Eviction Can Make a New Tier Backfire

An export job scanning 100,000 one-off keys can populate L1 and **evict interactive hot keys** from Caffeine. Interactive APIs then miss L1 and drive up Redis QPS despite stability before L1 existed.

Fix this by **skipping admission** for one-off batch reads, isolating dedicated budgeted caches, or leveraging Caffeine's Window TinyLFU admission to resist scan pollution. Note that splitting two cache names inside one Redis instance **does not isolate `maxmemory` capacity**.

## 8. Multi-Tier TTLs: Short L1 TTL Does Not Guarantee Freshness

Suppose Redis L2 holds product price v1 with a **120-second** TTL, while Caffeine L1 uses a **20-second** TTL. Many assume "L1 only keeps 20 seconds, so stale data cannot exceed 20 seconds." That is **false** if L1 reloads from a Redis instance holding v1.

Consider this timeline:

~~~text
T0: Redis SETs v1, L2 TTL = 120 seconds.
T1: Authoritative source commits v2, yet invalidation drops.
T2: Instance A's L1 expires; A queries Redis and still gets v1.
T3: Right before Redis expires, A reads v1 again and populates L1.
T4: Redis expires, yet A's L1 keeps serving v1 for nearly 20 more seconds.
~~~

Thus **`TTL L1 < TTL L2` does not establish a hard staleness bound equal to L1 TTL**. Under certain refill sequences, stale copies stretch past L2's expiration boundary. Store **source version, `loadedAt`, and origin `expiresAt`**, and block L1 from extending the lifetime of unverified copies.

| Question | Decide Before Adding a Tier |
| --- | --- |
| When do L1 and L2 TTLs start counting? | At source load, Redis write, or Redis → Caffeine promotion? |
| Which tier holds freshness metadata? | Source version, logical expiry, trusted timestamps |
| May L1 outlive L2? | Possibly, if proven safe within staleness budgets |
| Is refresh-ahead / stale-while-revalidate used? | If yes, explicitly bound permitted stale windows |
| Does eviction break contracts? | Early misses are normal; fallbacks must fetch valid data |
| Is negative caching enabled? | `NOT_FOUND` needs short TTLs and creation invalidations |

Never add tier TTLs into a "staleness SLA" without specifying load paths, invalidation, and replica behavior. For high-correctness paths, choose **authoritative verification** for decisions rather than inferring freshness from TTLs.

## 9. Invalidation: Adding L1 Adds a Distributed Systems Problem

With Redis alone, one post-commit delete removes the key cluster-wide. Adding Caffeine gives **every JVM its own copy**. Deleting Redis leaves L1 untouched across eight instances.

~~~mermaid
sequenceDiagram
    participant A as App A
    participant CA as Caffeine A
    participant CB as Caffeine B
    participant R as Redis
    participant D as Authoritative source
    A->>D: UPDATE product v2
    D-->>A: COMMIT
    A->>R: DEL key
    R-->>A: Succeeded
    Note over CB: Caffeine B still holds v1
    A->>CA: INVALIDATE local key
    Note over CB: Without a message to B, B still HITs v1
~~~

An invalidation design must specify:

1. **Ordering:** commit the authoritative source before publishing invalidations; never delete pre-commit and let readers refill stale data.
2. **Scope:** all affected keys and every tier capable of serving stale copies, including lists/aggregates and affected tenants/locales.
3. **Delivery:** pub/sub, event bus, outbox, TTLs, or versions/generations per requirement; handle dropped, duplicate, and out-of-order events.
4. **Racing loaders:** requests reading v1 before commit can `SET` v1 after deletion arrives; add stale-publish fencing when tight freshness is needed.
5. **Cost:** large invalidations across hundreds of instances spike CPU/network and cause simultaneous L1 misses.

**Standard Redis Pub/Sub is not a durable replay queue for offline subscribers.** Restarts or brief disconnects drop messages. Pair with TTL age caps, versions/generations, durable event streams, or reconnect reconciliation.

For revoked permissions, order stock holds, money, or checkout pricing, avoid long-lived L1s hoping invalidations "almost always arrive." Execute critical decisions at the authoritative store using proper concurrency invariants.

## 10. Coherence Complexity During Partial Tier Failures

More tiers multiply distinct failure states:

| State | Risk | Behavior to Design |
| --- | --- | --- |
| L1 HIT, L2 failing | Fast response yet potentially stale | Enforce staleness budget/versions per data class |
| L1 MISS, L2 failing | Request wave floods DB | Bulkheads, timeouts, circuit breakers, single-flight |
| L1 HIT v1, L2 HIT v2 | Tier divergence | Invalidate/promote by version; measure stale counts |
| L1 MISS, L2 HIT stale | L1 replicates stale data | Check logical expiry/version prior to promotion |
| L1 HIT v2, L2 recently deleted | Unclear whether v2 is obsolete | Define authoritative source and invalidation rules |
| L2 HIT v2, DB already v3 | Shared cache lags behind DB | TTLs/invalidation; never use for strict decisions |
| Some L1 instances missed event | Inconsistent responses behind load balancer | Reliable fan-out or version/TTL controls |
| Key/schema version changes mid-rollout | Old apps read incompatible entries | Versioned namespaces, compatible serializers, rollout plan |

If Redis errors trigger **DB bypass**, cross-instance **cache stampedes** can erupt as every JVM reloads the same keys. Caffeine atomic loaders coalesce threads within one JVM only. Enforce cluster-wide rate limits or source caps when L2 goes down.

If Redis times out while a `SET` may have succeeded, never assume the timeout means "key definitely absent." Retries must be safe, and cache state must never become business authority.

## 11. Tail Latency: A New Tier Can Worsen p99

L1 hits are fast, so **mean latency** drops when the hot set fits well. Yet every L1 miss pays **an L1 check first**, followed by Redis or DB. If \(h_1\) is low, miss paths become longer than having no L1.

Drivers of worse tail latency:

- **Garbage collection / object allocation** inside JVMs retaining large values or deserializing payloads.
- **Lock contention** when threads wait behind a leader loading a hot key.
- **Redis timeouts** following an L1 miss stalling requests before fallback.
- **Skewed instance traffic:** low-traffic nodes stay colder, giving worse p99 than hot nodes.
- **Synchronized warm-up post-rollout:** fleets restarting and loading identical keys together.
- **Eviction churn:** undersized L1s or one-off key scans preventing stable hits.
- **Broad invalidations:** one update clearing many L1 entries and triggering miss bursts.

Never compute p99 by plugging per-tier p99s into Section 4's expectation formula. **Percentiles of mixed HIT/MISS distributions do not equal weighted sums of component percentiles.** Collect end-to-end histograms on real requests and break down by L1 hit, L2 hit, source hit/miss, errors, and restarts.

Test low-traffic dips, high bursts, GC pauses, and slow Redis—not only steady-state benchmarks.

## 12. Spring Cache Does Not Auto-Chain Two CacheManagers into L1 → L2

Spring Cache abstracts `CacheManager`, `@Cacheable`, `@CachePut`, and `@CacheEvict`. Simply registering **`CaffeineCacheManager` and `RedisCacheManager`** in the same app **does not automatically** create:

~~~text
GET: Caffeine -> Redis -> DB
PUT: write Caffeine and Redis
EVICT: invalidate both tiers
~~~

For instance, `CompositeCacheManager` mainly **resolves a cache by name from declared managers in order**; it is not a multilevel cache that checks every manager on GET, promotes on L2 hit, and fans out PUT/EVICT per application contract.

To build true two-tier caching, use:

- A **custom/composite `Cache` adapter** with explicit read, write, TTL, error, and invalidation semantics; or
- A **cache-aside orchestration service** driving L1 → L2 → authoritative source; or
- A verified multilevel framework whose exact version semantics have been tested.

**`@Cacheable(sync = true)`** asks the provider to synchronize per-key loads within its scope; never assume it provides cluster-wide distributed single-flight across JVMs or wraps both tiers and the DB in one transaction.

Spring AOP proxies also have self-invocation limits and transaction-commit timing quirks. Never assume `@CacheEvict` runs safely post-commit without verifying advice ordering in your real configuration.

## 13. Java Example: Explicit Two-Tier Reads Without Hiding Risks

Sketch of an explicit **Caffeine L1** and **Redis L2** read path:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.data.redis.core.RedisTemplate;

public final class ProductReadCache {
    private final Cache<String, ProductView> l1 = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    private final RedisTemplate<String, ProductView> redis;
    private final ProductRepository repository;

    public ProductReadCache(
            RedisTemplate<String, ProductView> redis,
            ProductRepository repository) {
        this.redis = redis;
        this.repository = repository;
    }

    public ProductView get(String tenantId, long productId) {
        String key = "product:v3:" + tenantId + ":" + productId;

        return l1.get(key, k -> {
            ProductView shared = redis.opsForValue().get(k);
            if (shared != null) {
                return shared; // Promote L2 hit into L1.
            }

            ProductView loaded = repository.findView(tenantId, productId)
                    .orElse(null);
            if (loaded != null) {
                redis.opsForValue().set(k, loaded, Duration.ofMinutes(2));
            }
            return loaded;
        });
    }

    // Local helper: other JVMs require separate invalidation.
    public void invalidateLocal(String tenantId, long productId) {
        l1.invalidate("product:v3:" + tenantId + ":" + productId);
    }
}
~~~

Assuming `RedisTemplate` uses consistent serialization and `ProductView` is safe to cache. This is an **educational example** lacking failure/fallback handling, post-commit invalidation, access checks, stale-load versioning, and negative caching.

Things to scrutinize when reading this code:

1. `l1.get(key, loader)` coalesces loads **within one Caffeine instance**; it does not coordinate across JVMs.
2. Multiple instances can still miss Redis together and hit the DB; `GET Redis → DB → SET` is not cluster-atomic.
3. Returning `null` via `orElse(null)` skips Caffeine caching; repeated missing keys cause **cache penetration**. Use explicit `NOT_FOUND` markers with negative TTLs if caching absences.
4. A 20s L1 TTL and 2m Redis TTL **do not guarantee data stays under 20s old**.
5. Local eviction touches only the current JVM; build cross-tier invalidation for L2 and all relevant L1s post-commit.
6. On Redis failure, the lambda throws; never turn cache errors silently into `NOT_FOUND`. Enforce timeouts, fallbacks, and source load budgets.

Where freshness matters, embed **source versions / logical expiry** in values; promote to L1 based on metadata and data contracts, not merely non-null Redis responses.

## 14. Cheaper Alternatives Before Adding a Tier

Before introducing Caffeine, try optimizing existing layers:

| Observed Issue | Optimization to Try First | When Adding L1 Still Makes Sense |
| --- | --- | --- |
| Repeated identical Redis GETs in one request | Request-scoped memoization | When many distinct requests read hot keys |
| High DB misses from short TTLs | Tune TTL to freshness budget; improve invalidation | When Redis QPS/latency remains the bottleneck |
| Many threads load same hot key | Atomic loaders, single-flight | When Redis network hit cost itself dominates |
| High Redis network latency | Connection pooling, co-location, lean payloads | When local hot hits justify saving network RTTs |
| Heavy payload serialization | Trim payloads, efficient codecs, query projections | When decoding stays slow even after optimization |
| Capacity eviction churn | Sizing, admission, weights/working sets | When the true hot set fits neatly in a small L1 |
| Explosion of filter/page keys | Canonicalize keys, choose better cache entities | When strong locality exists yet Redis saturates |
| Synchronized expiration spikes | TTL jitter, refresh-ahead, source protection | When everyday steady-state hits overload Redis |

A major way to avoid unnecessary complexity is **cutting lookup demand before adding replicas**: consolidate queries, batch loads, eliminate N+1s, cache only reusable data, and keep scan jobs out of interactive caches.

## 15. Decision Matrix: Add L1 or Keep the Current Architecture?

| Criterion | Favors **Adding Caffeine L1** | Favors **Not Adding L1 Yet** |
| --- | --- | --- |
| Access distribution | Small hot set, heavy per-JVM reuse | Mostly one-off reads or flat uniform distribution |
| Redis / network | Proven bottleneck in metrics | Redis fast enough; bottleneck is business logic/DB |
| JVM memory | Measurable heap headroom | Tight GC/heap; autoscaling makes copies costly |
| Freshness | Bounded staleness tolerable; invalidation feasible | Instant visibility required; stale errors severe |
| Write path | Infrequent writes or reliable invalidations | High write rate, complex derived keys, costly fan-out |
| Cluster size | Manageable nodes or controlled L1 footprint | Huge fleets with frequent scaling/restarts |
| Reliability | Runbooks exist for Redis outages & stale L1 | Lacking observability or failure testing |
| Team capacity | Bandwidth for build and ongoing ops | Benefits smaller than maintenance cost |
| Empirical gains | Measurably improves p99, Redis QPS, and/or cost | Only synthetic benchmarks or vanity hit rates |

**Never add a tier merely because a library is on the classpath.** Nor reject L1 dogmatically: when millions of reads target a tiny hot set, a tightly bounded local cache with clean invalidation is well worth it.

## 16. Controlled Comparative Testing Before Accepting the Design

Benchmark three setups:

- **A — Baseline:** existing Redis L2 → authoritative source.
- **B — Small L1:** bounded Caffeine holding hot set, short TTL, same Redis L2.
- **C — Tuned single tier:** Redis-only with improved keys, TTLs, payloads, or connection pooling.

Keep **identical traffic patterns**, test durations, write events, and hot/cold ratios. Never compare B under light load against A under overload.

### Mandatory Metric Groups

| Metric | Why Needed |
| --- | --- |
| L1 hit rate | Measures share of requests skipping Redis |
| **Conditional L2 hit rate** | Measures Redis strictly on traffic reaching L2 |
| Redis GET/SET/DEL QPS, network bytes | Proves L1 reduced load where intended |
| Origin DB/API QPS and p99 | Confirms improvement without pushing load downstream |
| End-to-end p50/p95/p99 per endpoint | Prevents nice averages from hiding bad p99s |
| Per-JVM CPU/heap/GC | Quantifies local replica cost |
| Redis `used_memory`/`evicted_keys` | Exposes TTL/capacity churn |
| Version-based stale reads & invalidation lag | Ensures freshness budgets hold |
| Per-tier error/timeout rates | Tracks partial availability |
| Cold-start / rollout warm-up QPS | Catches instance-multiplied load bursts |
| Operational & infra costs | Weighs savings against added maintenance |

Instance-wide Redis metrics mix multiple apps; pair them with per-route/cache-name service counters. Never label metrics with raw product IDs or user IDs to avoid cardinality explosions.

## 17. Failure and Concurrency Testing: Do Not Measure Only When Healthy

### A. Source Mutates While L1 Misses Invalidation

1. Both L1 A and B hold product v1.
2. Database commits v2; Redis deletes and reloads v2.
3. Intentionally drop the invalidation message to B.
4. Check what B returns and max time until convergence per contract.
5. Add version checks or remove that data from L1 if stricter guarantees are needed.

### B. Redis Unresponsive During L1 Miss Wave

1. Expire multiple L1 keys while Redis times out.
2. Observe how many requests fall back to the DB concurrently.
3. Verify timeouts, circuit breakers, bulkheads, rate limits, and single-flight.
4. Confirm Redis errors never cache as `NOT_FOUND` or serve stale data past policy.

### C. Stale Fill After New Write

1. Loader A reads v1 and pauses before SET/promote.
2. Writer commits v2 and invalidates.
3. Loader B reads v2 and publishes to L2/L1.
4. Release A to attempt a late write of v1; confirm publish guards reject stale values.

### D. Simultaneous Multi-Instance Rollout

1. Boot eight JVMs with empty L1s.
2. Hit hot keys across all instances at once.
3. Measure duplicate cluster-wide source loads, Redis QPS, and p99.
4. Compare against Redis-only baseline and shared Redis prewarm before local hot-set fills.

### E. Memory Pressure and Eviction

1. Load several hot keys.
2. Run an export scanning thousands of one-off keys.
3. Measure evictions and hot-key L1 hit rates post-batch.
4. Test bypassing batch reads or adjusting admission; compare recovery.

### F. Tenant, User, and Locale Mixing

1. Create identical product IDs across two tenants with distinct data.
2. Verify L1/L2 keys, serializers, and invalidations isolate copies.
3. Test unauthorized users; cache hits must never skip authorization checks.
4. Test rolling deploy schema/key version bumps to catch incompatible entries.

Tests must verify **end-user responses and origin state**, not merely cache counter increments.

## 18. Case Study: Adding Caffeine to an Eight-Instance Catalog API

A team operates a product-view API across eight Spring Boot pods, shared Redis, and a product DB. The hot set holds a few thousand products with infrequent price edits that must converge within agreed bounds.

**Current state:** Redis handles ~10,000 GET/s. API p99 climbs at peak; metrics show Redis network/deserialization takes a major share. Database has spare capacity while Redis CPU/network nears saturation.

**Initial proposal:** add Caffeine capped at 5,000 keys per instance with a shorter TTL than Redis, skipping L1 population for exports/batches. Read path: L1 → Redis → source.

Verification plan:

1. **Measure baseline:** record Redis QPS, API p99, DB QPS, GC, and version-tracked stale reads.
2. **Budget memory:** 5,000 keys × real size + overhead × 8 JVMs; model autoscaling to 20 JVMs.
3. **Set policies:** staleness-aligned TTL, `maximumSize`/`maximumWeight`, modest warm-up, scan avoidance.
4. **Design invalidation:** commit source, delete L2, fan out to L1; handle offline subscribers, derived keys, and late loaders.
5. **Protect source:** local single-flight, timeouts, and DB caps during Redis outages; prevent retry storms.
6. **10% traffic canary:** compare p95/p99 and Redis network vs. baseline; inspect warm vs. cold pods.
7. **Fault injection:** slow Redis, dropped invalidations, fleet restarts, key/schema bumps, oversized payloads.
8. **Decision gate:** expand rollout only if Redis QPS/latency wins exceed RAM/GC costs and staleness stays within contract.

**Likely outcome:** L1 cuts most Redis GETs and improves p99. Yet if invalidations prove unreliable and prices change rapidly, the team may choose to **cache only low-churn descriptions in L1**, fetching prices and permissions from fresher tiers—often better than forcing every field through identical three-tier rules.

## 19. Cost Worksheet and Stop Criteria

Before approving the change, populate a worksheet with real measurements:

| Line Item | Value to Measure | Stop / Adjust Trigger |
| --- | --- | --- |
| Baseline & projected Redis QPS | Per route, peak and normal | Stop if Redis is not the bottleneck |
| p95/p99 latency savings | A/B comparison on identical traffic | Reject if mean improves while p99 worsens |
| DB load during L2 failure | Peak QPS & queued requests | Add source protections if exceeding DB budget |
| Cluster-wide L1 heap | Real bytes × instances + autoscale | Shrink hot set or drop L1 if GC/OOM climbs |
| Invalidation cost | Events/s, subscriber lag, delivery errors | Do not ship current design if staleness breaches SLA |
| Build & maintenance cost | Adapters, tests, runbooks, on-call | Keep simpler design if cost outweighs measured gain |
| Recovery / cold start | Warm-up time & QPS spikes | Add coordination if rollouts cause incidents |
| Correctness | Stale reads, versions, auth bugs | Remove cache from decision paths if invariants fail |

An organizational net-benefit formula:

\[
\text{Expected Net Benefit}
=\text{saved source/cache/latency value}
-\text{added RAM, infra, engineering, and risk costs}.
\]

Quantify terms in **consistent currency or engineering hours over the same period**, rather than trading saved Redis GETs directly against memory MBs. When lacking data to estimate, run a small experiment and expand only after measuring.

## 20. Anti-Patterns When Adding a Tier

1. **Adding L1 while only deleting L2 on writes:** other JVMs keep serving stale versions.
2. **Boosting hit rates with excessive TTLs:** pretty metrics violating freshness budgets.
3. **Computing L2 hit rate over total traffic:** wrong denominator once L1 intercepts most requests.
4. **Assuming `CompositeCacheManager` creates a multi-tier pipeline:** actual GET/PUT/EVICT behavior diverges.
5. **Caching every key into L1:** one scan evicts the hot set while inflating GC and memory.
6. **Replicating every entry onto every node:** memory and cold-start costs scale with instance count.
7. **Missing timeouts/fallbacks on Redis failure:** L1 misses hang or flood the DB.
8. **Expecting distributed locks to guarantee freshness:** leases expire and slow loaders still write stale data.
9. **Conflating cache misses with source errors:** caching timeouts as `NOT_FOUND`.
10. **Skipping authorization on cache hits:** scoped keys do not replace access checks.
11. **Measuring only hit rate:** ignoring stale reads, source QPS, API p99, and failure recovery.
12. **Declaring success just because cache entries exist:** failing to verify source versions or completeness.

## 21. Self-Check Questions

1. If Caffeine hits 70% of all requests and Redis hits 90% of Caffeine misses, what is the overall cache hit rate? Out of 10,000 requests, how many reach the DB?
2. Why can't a 95% Redis hit rate measured before adding L1 serve as the default \(h_2\) after adding L1?
3. How much payload RAM does an 80 MiB per-JVM L1 consume across 20 JVMs, excluding overhead?
4. Why don't a 20s L1 TTL and 120s L2 TTL guarantee data stays at most 20s old?
5. Is deleting Redis post-commit sufficient to clear stale data from every Caffeine instance?
6. Why is standard Redis Pub/Sub insufficient when offline subscribers cannot afford dropped invalidations?
7. Does Spring's `CompositeCacheManager` automatically read L1, fall back to L2 on miss, and promote?
8. Why can endpoint p99 worsen even when mean latency drops?
9. How should a one-off export job interact with L1?
10. During a Redis outage with hundreds of concurrent L1 misses, what mechanisms protect the database?
11. Which metrics and tests justify adding a cache tier?
12. When is staying Redis-only better than adding Caffeine, even if L1 would raise hit rates?

## 22. Conclusion: Simplicity Is a Valuable Architectural Choice

**A new cache tier is worthwhile only when measured benefits exceed full-lifecycle costs.** L1 eliminates many Redis network hops and cuts hot-key latency, yet duplicates data across JVMs and adds TTLs, evictions, invalidation, stale copies, and failure paths to govern. More tiers never automatically yield more correctness or freshness.

In **DATA_CACHING**, evaluate real read paths via **conditional** hit rates, request p95/p99, source QPS, and total resource cost. Verify Caffeine, Redis, and Spring Cache against actual runtime semantics rather than assuming cross-tier consistency from annotation or library names. For critical decisions, continue relying on authoritative sources and atomic business operations.

**If one tier satisfies SLOs and freshness budgets with low complexity, keeping one tier is the right call. When another tier brings clear, measurable gains with controlled failure modes, add it deliberately, roll out incrementally, and continuously monitor both rewards and risks.**
