# Choosing Cache Placement by Region and Data Center

> **Chapter:** Distributed Caching  
> **Module:** DATA_CACHING

A service serves users in Vietnam and Europe, yet only runs Redis in a single European data center. Even when a product result is cached properly, TTL is valid, and hit rate is very high, requests from Vietnam remain slow because every Redis read must cross an inter-region network. Placing another Redis closer to users can cut latency, but raises key questions: **do both regions hold the same data, which copy is read if one region becomes isolated, and is data legally permitted to be stored there?**

This is the problem of **cache placement** in distributed systems. You cannot simply pick "whichever Redis has the lowest ping": a cache close to the request that serves stale data, violates tenant isolation, or lacks a failover plan can still cause business errors.

This lesson belongs to **DATA_CACHING**, the module on designing caches to cut latency and origin load while controlling correctness, freshness, and capacity—practicing cache keys, TTL, eviction, invalidation, stampede protection, distributed caching with Caffeine, Redis, Spring Cache, and operational measurement. The focus here is selecting **cache tiers and deployment locations across regions, data centers (DCs), and fault domains**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **region**, **availability zone**, **data center**, **in-instance cache**, **regional cache**, and **cross-region cache**.
2. Analyze RTT, cross-region call counts, data-transfer costs, data residency, and failure domains before deciding placement.
3. Compare local Caffeine, single-region shared Redis, centralized cross-region Redis, and independent per-region Redis deployments.
4. Design cache routing, fallbacks, and rate limits when a region, Redis node, or network link fails.
5. Combine TTL, source versions, invalidation, read-your-writes, and stale-repopulation protection across regions.
6. Avoid confusing Redis Cluster/replicas with automatic multi-country strongly consistent cache synchronization.
7. Estimate memory, origin QPS, cross-region traffic, and build deployment test scenarios.

## 2. Map of a multi-region read path

~~~mermaid
flowchart LR
    UA[Users in Region A] --> AA[App in Region A]
    UB[Users in Region B] --> AB[App in Region B]
    AA --> LA[Caffeine L1 Region A]
    AB --> LB[Caffeine L1 Region B]
    LA --> RA[(Redis L2 Region A)]
    LB --> RB[(Redis L2 Region B)]
    RA --> DA[(Data source A)]
    RB --> DB[(Source/replica B)]
    DA -. Origin sync per design .-> DB
    RA -. Invalidation/version events .-> RB
~~~

The diagram illustrates **one architecture**; it does not imply both databases accept writes or both Redis deployments replicate automatically. Every path must specify who is primary, which copies are fresh enough, and how invalidation operates.

A request may traverse:

~~~text
Client -> CDN/edge (if HTTP response permits)
       -> Selected application region
       -> Caffeine L1 inside JVM
       -> Redis L2 in same region or remote
       -> Primary/replica database or upstream API
~~~

The more tiers involved, the higher hit rates can be on certain workloads, yet metadata, TTL, invalidation, and failure distribution become harder. A **cache hit** only means an entry is present and the backend allowed reading it—not that it reflects the latest origin commit.

## 3. Understand regions, AZs, DCs, and fault domains accurately

| Concept | Practical meaning | Cache implication |
| --- | --- | --- |
| **JVM/pod/instance** | Single process with its own heap | Caffeine does not share entries across JVMs automatically |
| **Availability zone (AZ)** | Deployment domain with relatively independent infrastructure inside a cloud region | Cross-AZ incurs network hops/cost; failover must be tested |
| **Data center (DC)** | Physical facility, topology depends on provider | Latency, bandwidth, power, network paths, and fault domain |
| **Region** | High-level geographic/infrastructure deployment area | Cross-region reads, egress, data residency, disaster recovery |
| **Edge/PoP** | Point of presence near clients, usually caching HTTP | Suits public content; must guard against personalization/PII |

Never assume "same region" means same LAN, "different AZ" means different country, or "two DCs" are independent of all shared risks. Provider and application topologies determine actual **RTT, fault isolation, and cost**.

Three core questions:

- Should the cache sit **near the client, near the application, or near the origin**? Latency goals can differ.
- Where is data **permitted to be stored, replicated, and transmitted**?
- When the origin changes, **who has authority to publish/revoke** entries in each region?

## 4. Read-path latency: local hits vs. remote hits

Request latency can be decomposed as:

~~~text
T_request ≈ T_app + T_cache_lookup + T_fallback
          + T_serialize + T_network + T_queue

L1 hit:          nearly zero RTT to Redis.
Regional L2 hit: intra-region round trip, with serialization/network.
Remote L2 hit:   adds cross-region RTT and network jitter.
Origin miss:     adds database/API time, pool waits, and origin load.
~~~

**Hypothetical measurements**, not fixed benchmarks:

| Read location | Illustrative added latency |
| --- | ---: |
| Caffeine inside JVM | 0.2 ms |
| Redis in same region | 2 ms |
| Redis in another region | 80 ms |
| Origin query on cache miss | 50 ms beyond cache lookup |

If Region A receives 1,000 requests/second with a 70% L1 hit rate and Redis lives in B, roughly **300 requests/second** still cross the inter-region link even if Redis hits 100% of them. Placing Redis in the same region cuts that RTT, yet **if the origin lives only in B, L2 misses still need a trip to B**.

Never infer p95/p99 from average latency. In a system with 95% L1 hits, p99 is largely driven by the remaining requests hitting Redis/origin, especially when cross-region links have heavy latency tails.

## 5. Four typical placement models

| Model | Path | Benefits | Trade-offs |
| --- | --- | --- | --- |
| **A. Caffeine L1 per JVM** | App → local RAM | Virtually no RTT, reduces Redis requests | Working set multiplies per instance, hard invalidation |
| **B. Single centralized Redis** | All app regions → one Redis region | Easy keyspace sharing, fewer regional copies | Cross-region RTT/egress, large failure blast radius |
| **C. Separate Redis per region** | Apps in each region → local Redis | Locality, fault isolation, tuned to local hot sets | Multiplies memory and requires version/invalidation sync |
| **D. CDN/edge** | User → PoP | Effective for images and public HTTP content | HTTP rules, purging, leak risk on wrong cache keys |

Models can be combined: CDN for images, Caffeine L1 for small DTOs, regional Redis L2, and primary/replica origins chosen by freshness. You do not need to cache every data type at every tier.

## 6. Model A: Caffeine on each instance

~~~text
App-A in VN: Caffeine-A -> origin
App-B in VN: Caffeine-B -> origin
App-C in EU: Caffeine-C -> origin
~~~

Suited for small data, easily rebuildable hot sets, cheap origin queries, and cutting in-JVM latency. However:

- Caffeine-A, B, and C are **three separate memories**; PUT/`invalidate` on A does not affect B/C automatically.
- Autoscale or rolling deploys create **cold caches**; many instances may load the same key concurrently.
- TTL/eviction is per JVM; heap/GC and copies scale with instance count.
- A stale entry in B can still hit after Redis or the database has changed.

For example, five JVMs each configured with `maximumWeight(64 MiB)`: total configured weight limit is **5 × 64 = 320 MiB**, not actual heap bytes due to overhead and weigher logic.

When origin loads are expensive and many JVMs share a hot set, adding Redis L2 avoids redundant origin reloads. Still, L2 does not solve data consistency on its own.

## 7. Model B: Centralized Redis across regions

~~~mermaid
flowchart LR
    AA[App Region A] -->|cross-region network| R[(Redis in Region B)]
    BB[App Region B] --> R
    R --> D[(Data source Region B)]
~~~

**Pros:** one Redis keyspace is simple to share, observe TTL/evictions, update, and allocate memory centrally. If most applications and origins are in B, this architecture can make sense.

**Cons:** app-A suffers cross-region RTT on L1 misses; the link between A and B can break; payload egress grows; a Redis outage in B impacts multiple regions; data residency rules may forbid copying data to B.

Do not declare centralized Redis always wrong. Measure user share per region, latency targets, and consistency. If app-A still has to call the DB in B for most requests, moving Redis alone to A cuts one hop without eliminating all latency.

## 8. Model C: Independent Redis per region

~~~text
Region A: App-A -> Caffeine-A -> Redis-A -> sufficiently fresh source
Region B: App-B -> Caffeine-B -> Redis-B -> sufficiently fresh source
~~~

**Pros:** cuts RTT for L2 hits, cuts cross-region read traffic, lets hot sets/capacity tune to local traffic; an A↔B link failure does not necessarily break valid cache hits in B.

**Trade-offs:**

1. The same keys can occupy RAM in all regions.
2. Each origin update must be propagated to every affected regional cache.
3. Delayed/lost events can leave Region A serving v12 while B still serves v11.
4. Each region needs post-deploy/failover warm-up, health checks, and its own fallbacks.
5. Multiple Redis clusters add infrastructure, monitoring, TLS, ACL, and operational overhead.

**Two independent Redis instances/clusters do not replicate automatically.** Standard Redis OSS/Redis Cluster does not provide strongly consistent cross-region active-active replication just because nodes sit in different DCs. Commercial/managed Redis offerings may offer geo-replication features, whose semantics depend on the **exact product, edition, version, and configuration**: async vs. sync, conflict resolution, event ordering, and failover.

## 9. Model D: edge/CDN caching

Edge suits images, versioned JS/CSS, public content, or cacheable HTTP responses. It can absorb requests before they ever reach the origin region or application.

**Critical bug:** letting a response containing a profile, personalized price, or user token be cached `public` with a key missing cookie/authorization/tenant dimensions. Edge could then serve private data to other users. Configure `Cache-Control`, `Vary`, query parameters, key normalization, and purging strictly per the HTTP/CDN contract.

CDNs typically cache **HTTP responses**; Redis/Caffeine cache **DTOs/query results** inside the application. The two layers can coexist, but require per-tier versioning/TTL/invalidation; invalidating Redis does not purge the CDN automatically.

## 10. Choose placement using requirements and measured data

| Question | Data to collect | Impact on decision |
| --- | --- | --- |
| Where are clients/apps located? | Request QPS, RTT, p95/p99 per region | Place L2 near apps where traffic lives |
| Where do writes land? | Primary, replicas, commit lag | Where loaders may read fresh-enough state |
| Where is data allowed to reside? | Residency laws, tenant contracts, PII | Eliminate non-compliant designs before optimizing latency |
| How big is the hot set? | Cardinality, payload p50/p95/p99, memory | Size L1/L2 budgets per region |
| How often does data change? | Write rate, dependency fan-out | Pick TTL, invalidation, generation strategies |
| Need RYW/strong reads? | Session tokens, versions/watermarks | Bypass stale cache; fall back to primary |
| What happens when links break? | RTO/RPO, stale tolerance, failover | Design fail-open/fail-closed by data type |
| What are origin and network costs? | Origin QPS, RTT, inter-region bytes | Optimize net benefit |

**Typical priority order:** security and data residency → consistency contract → resilience → latency and cost. A blazing-fast cache that leaks cross-tenant data or serves excessively stale values fails its purpose.

## 11. Calculating Redis QPS, origin load, and cross-region traffic

Let `Q` be total read QPS in a region, `h1` be L1 hit rate across all requests, `h2` be L2 hit rate **among L1 misses**, and `s` be average Redis-hit payload size:

\[
Q_{\mathrm{Redis}}=Q(1-h_1)
\]

\[
Q_{\mathrm{source}}=Q(1-h_1)(1-h_2)
\]

If Redis lives in another region, payload returned from Redis hits is roughly:

\[
B_{\mathrm{remote\ hit}} \approx Q(1-h_1)h_2s
\]

Hypothetical example:

~~~text
Region A read QPS:            2,000
L1 hit rate:                  80%
L2 conditional hit rate:      90%
Redis hit payload:            8 KiB

Redis reads = 2,000 × 0.20 = 400/s.
Origin loads = 400 × 0.10 = 40/s.
Redis hit payload = 400 × 0.90 × 8 = 2,880 KiB/s ≈ 2.81 MiB/s.
~~~

If Redis lives in another region, roughly **2.81 MiB/s of hit payload** must cross the inter-region link under these assumptions—excluding commands, network overhead, misses, retries, replication, and other data types. Do not equate this formula with your egress bill: measure actual traffic.

**Limitation:** if single-flight coalesces concurrent requests for the same key, real `origin loads` can be lower than total double-miss requests; timeouts/retries can push it higher. Multiplication simply models one miss causing one origin load.

## 12. Memory and cost when replicating across regions

Suppose each regional Redis needs **10 GiB of measured working set**:

~~~text
1 Redis region:       ~10 GiB dataset.
3 Redis regions:      ~30 GiB if all hold the same hot set.
Excludes replicas/failover, allocator/fragmentation,
buffers, persistence, headroom, and Caffeine L1 per JVM.
~~~

Placing Redis in multiple regions can save cross-region network traffic at the expense of memory/infrastructure cost. If each country's hot set differs, you do not have to replicate every key everywhere; favor **local hot keys** and lazy-load the rest.

Beyond memory: serialization CPU, TLS, inter-region traffic, connection pools, event bus/outbox, replication, metrics, warming, disaster recovery, and topology changes. Cache placement must weigh **total cost per request and failure risk**, not just Redis RAM.

## 13. Request routing differs from cache routing

Typical flow:

1. Global load balancer routes client to an **allowed app region** by latency/residency.
2. App checks **Caffeine L1** inside the same JVM.
3. L1 miss → **Redis in the same app region** if appropriate.
4. L2 miss → **sufficiently fresh origin**, either a local read replica or a remote primary.

~~~text
User A -> App A -> Caffeine A -> Redis A -> eligible primary/replica
User B -> App B -> Caffeine B -> Redis B -> eligible primary/replica
~~~

Simply having a local read replica in Region B does not mean it has applied a write just committed in A. **Sticky sessions** reduce region hopping without guaranteeing RYW: different JVMs/Caffeines inside the same region diverge, Redis may receive events late, and load balancers can still fail over.

## 14. Fallback when a regional cache fails

If Redis-A becomes unavailable, options include:

| Option | When helpful | Risks |
| --- | --- | --- |
| Bypass Redis, read eligible origin | Preserves correctness if origin is fresh enough | Concentrates load on DB/API, p99 rises |
| Read Redis-B in another region | Can spare origin and preserve cache hits | Cross-region RTT, staleness, residency, blast radius |
| Return controlled temporary error | Cannot verify freshness/permissions or origin is overloaded | Intentional availability reduction |

Never build "cache miss/error → try every region" in an unbounded loop. One dead Redis can shift all requests onto surviving Redis instances, causing cascading failure and then overloading the DB. Enforce **deadlines, circuit breakers, concurrency limits, retry budgets, and backpressure**.

Example contracts by data type:

~~~text
Public catalog:         May allow remote cache or bounded stale-if-error.
Recently edited profile: Needs minVersion; fall back to fresh-enough primary/replica.
Permissions/quotas/checkout price: Must use authoritative source or fail closed;
                        never casually return a stale remote cache.
~~~

Fallbacks must also respect where data is **allowed to travel**. If a tenant may only be processed in Region A, reading Redis-B or routing requests to B cannot be permitted automatically.

## 15. Cache keys: is region part of the identifier?

Cache keys reflect **value semantics**, not just server location.

~~~text
product:v3:tenant:acme:id:42:currency:VND
product:v3:tenant:acme:id:42:currency:EUR
category:v2:tenant:acme:locale:vi-VN:page:1
pricing:v2:tenant:acme:market:VN:product:42
~~~

In a shared multi-region Redis, if the output depends on **market, currency, locale, tenant, or permission scope**, those parameters must appear in the key or equivalent isolation boundary. If two markets both use `product:42` while prices differ, returning a cache hit is **wrong data** even within TTL.

### Should region be added to every key?

**Not necessarily.** If Redis-A and Redis-B are two separate keyspaces, the logical key `product:v3:tenant:acme:id:42` can appear in both regions. Client/endpoint config already identifies storage location. Add region to the key only when:

- The value genuinely varies by region/market.
- A shared Redis keyspace stores multiple regional variants.
- You need regional namespace/calculation isolation or regional migrations.

Do not needlessly inflate cardinality by embedding physical region into every key. Conversely, if a value depends on region and the key **omits** region/market, failing over caches across regions can serve the wrong value.

### Schema version and source version are two different things

`product:v3:...` is usually the **key/payload/computation schema version**. `sourceVersion=18` is the **committed or verified origin record version**. A `v3` key can still hold a stale `sourceVersion` 17; never confuse the two.

## 16. Read replicas and cross-region read-your-writes

Suppose the primary in Region A commits product version 11, while replica B has only applied version 10:

~~~text
t1  User in A PUTs product 42 -> primary COMMITs version 11.
t2  Invalidation event reaches Redis-B -> deletes old key.
t3  User routes/moves to Region B app.
t4  B Redis MISS -> loader reads replica-B version 10.
t5  B SETs Redis-B version 10.
t6  User GETs and sees version 10: violates read-your-writes.
~~~

**Deleting cache at the right moment is not enough if loaders read a lagging origin.** Post-write reads need a freshness fence (*version barrier*) within the same data scope:

~~~text
PUT returns committedVersion=11.
Session tracks minimumVersion(product:42)=11.
Region B GET reads cache:
  cachedVersion >= 11 -> usable if permissions/age are valid.
  cachedVersion < 11  -> reject.
If replica B has not reached commit watermark:
  bounded wait or read primary A if permitted.
If version 11 still cannot be reached:
  return temporary error; do not pretend version 10 is fresh enough.
~~~

**RYW does not equal linearizability.** The session must see its own write or a newer version; other users may temporarily see older versions if the contract allows eventual consistency. Preventing backward reads across multiple replicas also requires monotonic reads or tracking the highest seen version.

### Derived queries are harder than single rows

A search page might not include product 99 before product 99 is INSERTed. Versions of **rows currently in the list** do not prove the list reflects new INSERTs, sort orders, or pagination. When query consistency is required, use **snapshot/index watermarks or query-group generations** covering relevant mutations.

## 17. Cross-DC invalidation: post-commit emission and lag handling

A write changing origin data can invalidate copies in Redis-A, Redis-B, Caffeine across all JVMs, and even CDNs:

~~~mermaid
sequenceDiagram
    participant W as Writer Region A
    participant DB as Primary DB
    participant E as Outbox / Event stream
    participant RA as Redis A
    participant RB as Redis B
    participant LA as L1 Region A
    participant LB as L1 Region B
    W->>DB: Update product v11
    DB-->>W: COMMIT succeeded
    DB->>E: ProductChanged v11 (outbox/CDC)
    E->>RA: Evict / bump generation
    E->>RB: Evict / bump generation
    E->>LA: Local invalidation
    E->>LB: Local invalidation
~~~

The diagram shows **event-delivery intent**, not that every consumer processes instantaneously. If Region B loses connection to the event bus:

~~~text
Region A invalidated v10 after commit v11.
Region B missed event -> Redis-B and Caffeine-B may still hold v10.
~~~

A reasonably reliable design includes:

1. **Commit first, invalidate after.** Never publish a new DTO to cache before the origin transaction commits.
2. **Transactional outbox or CDC** when events must survive even if the process crashes right after commit.
3. Event ID, tenant, aggregate, source version, plus old/new groups when membership changes.
4. Idempotent consumers; prevent a delayed v11 event from **overwriting v12**.
5. Replay/backlog/dead-letter handling and monitoring **commit-to-invalidation lag per region**.
6. TTL/version barriers protecting the read path while events are in flight.

**Pub/Sub alone is usually insufficient when subscribers go offline** without durable replay. Redis `DEL` at L2 also does not automatically clear per-JVM Caffeine. If using group-generation `INCR`, deduplicate repeated events so a group does not churn generations unnecessarily.

## 18. TTL/hard deadlines when copying across regions

Suppose snapshot version 11 was verified at 10:00 and business rules allow using it at most until 10:05:

~~~text
10:00  Source snapshot version 11 verified.
10:01  Redis-A holds snapshot version 11.
10:04  Redis-B receives copy from A.
10:04  Wrong: Redis-B SET EX 300 on a snapshot already 4 minutes old.
10:09  Redis-B could still serve it past the shared 10:05 limit.
~~~

The solution is carrying a non-resettable deadline inside a **value envelope**:

~~~json
{
  "schemaVersion": 3,
  "sourceVersion": 11,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "kind": "FOUND",
  "payload": {"id":42,"price":149000}
}
~~~

Each region or L1 tier grants TTL only up to the remaining valid window:

\[
\mathrm{TTL}_{\mathrm{effective}} =
\max\left(0,\min\left(\mathrm{TTL}_{\mathrm{localCap}},
\mathrm{hardDeadline}-\mathrm{now}-\delta\right)\right)
\]

`δ` is a safety margin for clock skew, RTT, and timing drift. If 20 seconds remain before deadline and local cap is 5 minutes, the copied TTL is at most ~**20 seconds** (minus margin), not 5 minutes.

### Origin deadline differs from storage TTL

- Redis `EXPIRE`/`EX` bounds how long Redis stores the entry; it does not know the DB just changed.
- Caffeine `expireAfterAccess` or Redis `GETEX ... EX` can extend TTL on reads; **reading a cache must never count as re-verifying the origin**.
- Setting `validatedAt=now` when copying from a lagging replica misleads; the snapshot was already old before reaching cache.
- TTL jitter spreads expiration times across keys, without guaranteeing source accuracy.
- If supporting *stale-if-error*, define an explicit **stale grace deadline** and contract; never label an expired entry as fresh.

Across multiple machines, use synchronized clocks and safety margins when comparing absolute timestamps. For strong freshness, check source versions/replication watermarks instead of relying purely on wall-clock time.

## 19. Redis Cluster, Redis replicas, and regional caches are not the same

| Component | Primarily solves | Does not provide automatically |
| --- | --- | --- |
| **Redis Cluster** | Shards keys by hash slots, supports replication/failover per topology | Strongly consistent geo active-active across DCs |
| **Redis primary/replica** | Redundancy for availability/read scaling per config | Immediate visibility of new commits on all read replicas, automatic RYW |
| **Two independent Redis clusters** | Two cache keyspaces with separate memory/traffic | Cross-region invalidation/replication |
| **Event bus/outbox/CDC** | Emits and transports committed origin changes | Instant cache freshness at commit or race-free readers |
| **Distributed lock** | Limits who runs a task per protocol | Version correctness, TTL freshness, delivery to all followers |

Spanning a single Redis Cluster across distant DCs requires careful evaluation of internal timing, latency, networking, and failover. A much easier-to-reason-about option in many cases is **keeping clusters stable inside each region**, while handling cross-region consistency via events/versions or a verified geo-replication feature of a specific service.

Never project features of managed/proprietary Redis editions onto Redis OSS by assumption. Before deployment, verify the exact edition, version, replication/conflict semantics, and multi-region support.

## 20. Network partitions: choosing between availability and correctness

Suppose Region B loses connectivity to primary A while Redis-B still holds version 10:

~~~text
User in Region B -> App-B -> Redis-B HIT(version 10).
Primary A may have just committed version 11.
Events A -> B are disrupted.
~~~

Setting `TTL=5 minutes` does not tell B about unreceived commits. Define explicit policies by data type:

| Data | Handling when origin is unreachable |
| --- | --- |
| Slowly changing public content | Can serve stale within bounded, disclosed grace |
| Reference catalog | Can temporarily serve old copy, never use for checkout price/inventory |
| Recently updated profile | Needs `minVersion`; route to fresh-enough copy or error if unmet |
| Access permissions/quotas/balances | Use contract-compliant consistent source or **fail closed** when unverifiable |

### Preventing domino effects

Redis-B dies → all traffic shifts to Redis-A → Redis-A overloads → all requests hit DB is a classic failure chain. Combine safeguards:

- Deadlines and timeouts for cross-region calls.
- Circuit breakers and retry budgets with backoff + jitter.
- Dedicated rate/concurrency limits on origin loads.
- Per-key single-flight and backpressure when many keys miss together.
- Selective warm-up upon region recovery, never reloading everything at once.
- Fallbacks scoped by security/freshness; never "fail open" by default.

## 21. Data residency, PII, tenants, and access control

**A cache is still a data store.** Before copying values to a new region, verify:

1. **Data residency:** laws, contracts, and internal policies can restrict where data, backups, and replicas live—not just the primary database.
2. **PII and sensitive data:** Redis payloads, keys, snapshots, logs, and traces can all carry sensitive info.
3. **Tenant isolation:** keys include tenant when required; authorization runs on every request before returning a cache hit.
4. **TLS and ACLs:** cross-region links, connection credentials/secret scopes per service/region; never accidentally expose Redis to public internet.
5. **Encryption at rest and backups:** per enterprise policy, manage encryption keys and replica/snapshot placement.
6. **Permission changes:** revoking access needs timely invalidation or validation, not waiting out long TTLs.
7. **Metrics/logs:** never use raw user IDs, tokens, PII, or full cache keys as high-cardinality labels.

For example, if Tenant A may only be stored in Region A, "falling back to Redis-B is faster than the origin" is **invalid** if Redis-B sits outside allowed boundaries. You might cache public metadata in B while handling tenant data in A, or skip caching that data there.

## 22. Spring Boot: regional Redis + Caffeine via an orchestrating service

Spring Cache `@Cacheable` is convenient when a single `CacheManager` has simple semantics. With **local L1 + regional L2 + origin router + version barrier**, an explicit orchestrating service is usually easier to test than expecting annotations to pick regions dynamically.

~~~text
ProductController
   -> authorization/key policy
   -> ProductReadService
        -> Caffeine L1 per JVM
        -> regionalRedis for deployment region
        -> sourceRouter to primary/replica meeting watermark
        -> version/freshness checker
~~~

### Bind Redis client to deployment region

~~~java
@Configuration
public class RegionalCacheConfig {
    @Bean("regionalRedis")
    StringRedisTemplate regionalRedis(
            @Qualifier("regionalRedisConnectionFactory")
            RedisConnectionFactory factory) {
        return new StringRedisTemplate(factory);
    }
}
~~~

`regionalRedisConnectionFactory` is an infrastructure-configured bean with endpoint, TLS, ACLs, timeouts, pooling, and observability **appropriate to the current region**. The example assumes Spring imports; never hardcode credentials or production addresses in code.

### Read path with version and deadline checks

~~~java
record CacheEnvelope<T>(
    T value, long sourceVersion, Instant hardDeadline
) {}

boolean canServe(CacheEnvelope<ProductDto> entry,
                 long minimumVersion, Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline());
}

ProductDto getProduct(String tenantId, long productId,
                      long minimumVersion) {
    // Authorization already enforced before this point.
    String key = "product:v3:tenant:" + tenantId + ":id:" + productId;

    CacheEnvelope<ProductDto> l1Value = caffeine.getIfPresent(key);
    if (canServe(l1Value, minimumVersion, clock.instant())) {
        metrics.l1Hit();
        return l1Value.value();
    }

    CacheEnvelope<ProductDto> l2Value = regionalRedisCache.get(key);
    if (canServe(l2Value, minimumVersion, clock.instant())) {
        metrics.l2Hit();
        // L1 must enforce Expiry bounded by the same hardDeadline.
        caffeine.put(key, l2Value);
        return l2Value.value();
    }

    CacheEnvelope<ProductDto> fresh =
        sourceRouter.loadSatisfying(tenantId, productId, minimumVersion);
    if (!canServe(fresh, minimumVersion, clock.instant())) {
        throw new ConsistencyUnavailableException("Source is not fresh enough");
    }

    // Publisher uses version/generation fencing to avoid backward writes.
    cachePublisher.putIfVersionAndGenerationAllow(key, fresh);
    return fresh.value();
}
~~~

This snippet is **architectural pseudocode**, not a directly compilable class: DTOs, services, clock, exceptions, regional clients, and publisher are application abstractions. `cachePublisher` must perform atomic conditional writes at the appropriate store if stale loaders must be blocked from overwriting newer values. Caffeine uses `Expiry` or read-path deadline checks; plain `@Cacheable` does not automatically embed `sourceVersion` in values.

**Important:** `minimumVersion` may only be compared within the same version domain. For aggregate queries, use compatible snapshot watermarks/generations. Never trust an arbitrary client-supplied version value without verifying permissions and validity.

### Does CompositeCacheManager implement L1 → L2 automatically?

Do not assume so. Spring's `CompositeCacheManager` primarily picks a manager that owns the named cache; it does not automatically define the full pipeline **L1 miss → L2 lookup → origin, invalidation sync, TTL clamping, and version barrier**. When those requirements exist, build a tested service/coordinator or custom cache abstraction.

## 23. Warm-up, TTL jitter, and per-region capacity

~~~text
Region A: steady traffic, cache populated gradually.
Region B: just deployed 20 JVMs, Caffeine L1s empty.
          Each JVM tries to warm the same 500 keys from origin.
~~~

Uncoordinated, this can cause **20 × 500 = 10,000 origin loads** for just 500 unique keys. Choose cost-aware mitigations:

- Warm Region B's Redis L2 for a **small hot-key set**, letting Caffeine L1s pull from L2 on demand.
- Shard candidate sets across apps or use job dedup/rate limiters when multiple workers warm.
- Use **single-flight** when concurrent requests miss one key in a JVM, recognizing it does not coalesce cluster-wide.
- Apply **TTL jitter** to keys warmed together so they do not all expire at once.
- Bound memory/weight so rare warmed keys never evict the hot set.
- Prioritize live traffic over background jobs when DB/API is under pressure.

Regional caches do not need identical TTLs, sizes, and working sets. A lower-traffic region can run with a smaller budget; however, a failover region must account for **traffic surges during failover** and cold misses hitting the origin.

## 24. Choosing placement for different business workloads

### Read-heavy public catalog

Consider: CDN for images/public HTTP content → Caffeine L1 → same-region Redis L2 → origin. Cache keys carry schema and market/currency; TTLs use jitter; product updates emit post-commit invalidations by group/generation. Monitor stale windows and origin load when many catalog items change together.

### User profiles and shopping carts

Regional caches cut latency, but keys must isolate tenant/user and enforce authorization. When a user writes in A and moves to B, **`minVersion`** must follow the session; lower-version caches in B must be skipped or reloaded fresh enough. Never treat sticky routing as an RYW guarantee.

### Checkout inventory or price

Cache can serve reference display, while business confirmation must use an authoritative source/transaction per consistency rules. Never let a remote Redis that missed an event decide final inventory counts or payment totals.

### Multi-tenant with country constraints

Tenant X must stay in Region X; Tenant Y must stay in Region Y. Scoping keys by tenant **is not enough**: Redis clients, backups, replicas, queues/events, and failover paths must all stay in scope. Tenants may need pinned regions instead of routing to the lowest-RTT cache.

## 25. Metrics by region, DC, and read path

| Metric | Meaning |
| --- | --- |
| `l1_hit_total` / `l1_miss_total` | How effective local cache is per JVM/region |
| `l2_hit_total` / `l2_miss_total` | Redis hits among **requests that missed L1** |
| `redis_rtt_p50_p95_p99` | Detects cross-AZ/cross-region latency |
| `cross_region_cache_reads_total` | Which requests had to hit remote Redis |
| `cross_region_bytes` | Network load and egress cost |
| `origin_load_qps` / errors / latency | Origin pressure when regional caches are cold/down |
| Redis memory/evictions and Caffeine heap/GC | Per-tier, per-region budgets |
| `commit_to_invalidation_lag` per region | Time from commit until each region stops serving old version |
| `version_barrier_rejected_total` | Cache hits rejected for insufficient version |
| Replica applied watermark/lag | Is that region's read origin fresh enough? |
| API p50/p95/p99 and error rate | User SLOs per region |
| Warm-up jobs, single-flight joins, retries/circuit opens | Do failures and cold starts trigger stampedes? |

A cluster-wide 95% Redis hit rate can hide Region A hitting 99% while Region B hits 40% and overloads its database. **Break down metrics by path**, such as:

~~~text
L1_HIT
L2_REGIONAL_HIT
L2_REMOTE_FALLBACK_HIT
ORIGIN_LOAD
FRESHNESS_REJECT
UNAVAILABLE
~~~

Define mutually exclusive outcomes per request so one request is not counted as both an L1 hit and an origin load. Never put raw user IDs, tokens, or high-cardinality cache keys into metric labels.

## 26. Topology testing and failover drills

| Scenario | Expectation |
| --- | --- |
| Normal reads in App A | No unintended remote Redis GETs |
| Redis-A fails, remote Redis allowed | Timeouts, circuit breakers, rate limits, version checks apply |
| Remote Redis forbidden by residency | No policy-violating routing |
| User commits v11 in A then reads B holding v10 | Must not return v10 if RYW required |
| Invalidation event delayed 2 seconds to Region B | Lag measured; version-requiring paths do not return stale |
| Event v12 arrives before v11 | Must not `SET` v11 payload backward over v12 |
| Replayed events | Consumer is idempotent, no infinite generation churn |
| Replica-B has not applied v11 after Redis miss | Must not cache/return v10 violating freshness contract |
| L1 has v10 and L2 has v11 | Skip L1 v10 when `minVersion >= 11` |
| Region B down, traffic shifts to A | Memory/connections/origin load stay within budgeted limits |
| A↔B network partition, Redis-B still has data | Stale/fail-closed policy applied per data type |
| v2/v3 serializers coexist | No mis-decoding incompatible payloads |
| Key missing market/currency/tenant | Tests catch wrong data or permission leaks |
| Copying cache A→B near `hardDeadline` | Does not reset origin age |
| Dozens of instances warming top keys | QPS/concurrency bounded properly |

### Cross-region concurrency test

~~~text
T1: Writer in A commits product version 11.
T2: Hold invalidation event before reaching B.
T3: Same session sends request to B with minVersion=11.
T4: Redis-B returns cached version 10.
Assert: do not return v10; route to fresh-enough source or intentional error.
T5: Release event; verify Redis-B and Caffeine-B drop old copy.
~~~

### Bounded chaos drills

1. Increase app-A → remote Redis RTT to measure p99 and timeouts.
2. Simulate regional Redis unavailability in a canary/test environment.
3. Hold A→B events to measure stale windows and replay backlogs.
4. Shift a small slice of traffic to a backup region; measure warm-up, origin load, and DB pools.
5. Recover and verify versions, TTLs, and metrics return to normal.

Never run `FLUSHALL` or wipe production keyspaces as a test without controlled scope, plans, and operational authorization.

## 27. Practice exercises

### A. Distant Redis

VN app has an 80% L1 hit rate; misses hit EU Redis at a hypothetical 80 ms RTT. A VN Redis has 2 ms RTT, but needs its own invalidation mechanism. What is the benefit and what are two main risks?

**Hint:** cuts RTT for the 20% of requests hitting Redis and saves inter-region bandwidth; trade-offs are replicated memory, event lag/invalidation, and data residency.

### B. 99% overall hit rate

Three regions share one centralized Redis with a 99% hit rate. Can we conclude placement is optimal?

**Hint:** not yet; check per-region RTT/p99, L1 hits, egress, link outages, data origins, and consistency. A remote hit can still be slow.

### C. Two non-replicated Redis clusters

Redis-A and Redis-B both hold `product:42`. A writer in A commits a new version and only `DEL`s Redis-A. What do users in B see?

**Hint:** they can hit the stale copy until TTL/eviction. You must distribute invalidations or enforce version barriers for Region B.

### D. Calculating QPS

Region A sees 5,000 reads/second, 90% L1 hit rate, and 80% L2 hit rate on L1 misses. Ignoring coalescing and retries, compute L2 QPS and origin QPS.

**Hint:** L2 `5000 × 0.10 = 500` reads/s; origin `500 × 0.20 = 100` loads/s.

### E. Copying an old snapshot across regions

Origin verified snapshot at 10:00 with `hardDeadline` 10:05. Region B copies at 10:04 and sets a 300-second TTL. Why is this wrong?

**Hint:** it could be served until 10:09; preserve the 10:05 deadline and clamp TTL to ~60 seconds minus margin.

### F. Cross-region link failure

Region B cannot reach primary A. Should a public catalog API and a permission-check API use the same stale fallback?

**Hint:** no. Catalog may allow bounded stale grace; permissions normally must verify a trusted source or fail closed.

### G. Out-of-order events

Origin commits v11 then v12, but consumer B receives v12 before v11. If the consumer `SET`s values from events, what is the risk?

**Hint:** late v11 can overwrite v12 backward; use version-aware atomic writes/fencing or ordered event processing. Delayed `DEL` does not overwrite payload backward, though it causes extra misses.

### H. Failover and residency

Tenant X may only store data in Country A. Redis-A fails; Redis-B in Country B happens to hold a non-compliant copy. Can B be used to maintain latency SLOs?

**Hint:** no. Pick a compliant fallback or return an appropriate error, then fix the improper replication design.

## 28. Production design checklist

- [ ] Map client → app → L1 → L2 → origin across regions/AZs/DCs and fault domains.
- [ ] Measure p95/p99 RTT, regional QPS, origin loads, and egress before locking placement.
- [ ] Verify data residency, PII, backups/replicas, and access controls per tenant/region.
- [ ] Distinguish Redis Cluster, Redis replicas, and **independent regional clusters**.
- [ ] Keep regional cache routing explicit; never blindly probe all regions on errors.
- [ ] Include tenant, market/currency/locale/permissions/schema in keys whenever they affect results.
- [ ] Give L1/L2 separate TTLs, capacity, evictions, and metrics, accounting for per-instance/region multiplication.
- [ ] Never reset origin freshness deadlines when copying across regions or promoting L2→L1.
- [ ] Emit invalidation/update events post-commit to all dependent regions; use outbox/CDC for durable delivery.
- [ ] Make consumers resilient to delayed, duplicate, or out-of-order events with replay/alerts.
- [ ] Enforce versions/watermarks and sufficiently fresh sources for RYW and critical reads.
- [ ] Never cache stale data from lagging replicas after Redis was just invalidated.
- [ ] Guard against stale loaders/warm jobs overwriting newer versions.
- [ ] Deliver invalidations to per-JVM Caffeine L1s or enforce TTL/version fallbacks.
- [ ] Bound fallbacks with deadlines, circuit breakers, rate limits, retry budgets, and per-data-type rules.
- [ ] Use selective warm-up, TTL jitter, single-flight, and concurrency caps to protect origins during failovers.
- [ ] Test region failover, network partitions, serialization versions, and cross-region races.
- [ ] Track L1/L2 hits, Redis RTT, origin QPS, memory/evictions, and stale incidents per region.
- [ ] For transactional workflows, never let remote caches decide instead of the authoritative source.

## Summary

**Choosing cache placement by region and data center** means balancing **network latency, memory, consistency, fault tolerance, permissions, and cost**—not simply picking the Redis with the lowest ping. Caffeine L1 cuts intra-JVM round trips; single-region shared Redis enables working-set sharing; per-region Redis cuts cross-region reads at the cost of duplicated data and invalidation/version sync; centralized Redis simplifies administration while risking higher RTT, egress, and blast radius; CDNs fit truly HTTP-cacheable content.

Base decisions on **per-region QPS/hot sets, origin location, TTL/freshness contracts, data residency, and failover plans**. When copies span multiple regions, enforce **non-resettable `hardDeadline`s, post-commit events, version barriers, fresh-enough read sources, stale-repopulation guards, and load limits on cache loss**. Measure success via **per-region p95/p99, conditional L1/L2 hits, origin QPS, memory/evictions, network traffic, and stale-read counts**, not aggregate hit rate alone.
