# Choosing Data to Cache and Defining Latency Targets with Redis

## 1. The Problem to Solve

Redis is an in-memory key–value data store supporting String, Hash, Set, Sorted Set, Streams, and TTL. In a caching architecture, Redis typically stores a **recreatable copy** from a database, API, or expensive computation to reduce latency, offload the origin, and stabilize user experience under high concurrency.

However, putting all data into Redis does not automatically make a system faster. A dataset that is rarely re-read, changes continuously, contains sensitive data, or is very large can increase memory costs, introduce stale data bugs, and reduce eviction efficiency. An endpoint that is fast on a cache hit can still violate its p99 target if even a few percent of requests suffer a cache miss.

**Design task:** choose the right data to cache, define which state is allowed to be stale and for how long, and measure whether Redis helps meet **user latency targets**.

This lesson belongs to the **Cache Design** chapter, scoped to Redis as a cache and its supporting data structures. The examples use an e-commerce system with PostgreSQL as the primary data source and Java as the service tier. The same principles apply to other backends.

Expected outcomes:

1. Inventory cache candidates by endpoint and actual access pattern.
2. Evaluate reuse level, origin retrieval cost, required freshness, size, and security scope.
3. Choose the appropriate Redis representation and copy lifecycle strategy.
4. Define latency SLIs/SLOs with percentiles, measurement windows, and cache hit/miss path checks.
5. Estimate the required hit ratio, memory cost, and remaining load on the origin.
6. Run controlled experiments, verify benefits, and make a data-driven GO/NO-GO decision.

## 2. Identifying Exactly What Role Redis Plays

A **cache** stores copies or intermediate results that the system can recreate after a key expires via TTL, is evicted, or when Redis is temporarily unavailable. The primary data source remains responsible for storing authoritative state and meeting business consistency requirements.

Not all data in Redis is a cache. For example:

- Sessions stored **only in Redis** can be primary operational state if they cannot be recreated after losing a key.
- Redis Streams can hold jobs/events requiring guaranteed consumption; data loss in that case is a durability issue, not merely a cache miss.
- Distributed locks or rate-limiting counters have their own atomicity, TTL, and failure-handling requirements.
- Leaderboard Sorted Sets can be a read model rebuilt from durable events, or the sole source of truth depending on the design.

Therefore, before calling a key a cache, answer: **If all of Redis is wiped right now, can the data be recreated? How long does it take? Are any business obligations lost?**

Basic cache-aside read path:

```mermaid
flowchart TD
    U["Client request"] --> A["Java API"]
    A --> B{"Does Redis have a valid copy?"}
    B -->|Hit| C["Return cached copy"]
    B -->|Miss / fallback-eligible error| D["Read data source"]
    D --> E{"Data valid to cache?"}
    E -->|Yes| F["Write copy with TTL"]
    E -->|No| G["Do not cache or apply separate policy"]
    F --> H["Return response"]
    G --> H
    C --> H
```

A cache miss is a **normal operating path**, not a system failure by default. Latency, load limits, and Redis-failure behavior must be designed for both hits and misses.

## 3. Investigating Workload Before Selecting Data

### 3.1. Measuring at the Application and Origin Tiers

Collect data over a representative window covering peak hours, off-peak hours, and promotions or batch jobs if any. For each endpoint or query group, gather these metrics:

| Metric | Relevance to Caching Decision |
|---|---|
| Requests/second and distribution over time | Magnitude of benefit, peak load to withstand |
| **Endpoint** p50, p95, p99 latency | How long real users actually wait |
| Origin latency, CPU, I/O, and QPS | Whether caching actually relieves the bottleneck |
| Read/write ratio of the data | Whether data is reused more often than it changes |
| Distinct key count and access concentration | Whether there is a small hot set or most keys appear once |
| Representation size and cardinality | Estimated Redis memory capacity to allocate |
| Freshness requirement and staleness impact | How long data can be safely cached |
| Access permissions, tenant, and sensitivity | Who the cache key and isolation mechanism must scope to |
| Error, timeout, retry, and fallback rates | Whether caching reduces errors or merely shifts them to the origin |

Measure access counts **per entity**, not just total endpoint counts. An endpoint `GET /products/{id}` receiving 10,000 requests/second where 9,900 requests always hit different products offers far less reuse opportunity than an endpoint with 2,000 requests/second concentrated on 100 featured products.

Example 24-hour observation data (illustrative):

| Group | Read/s | Write/s | Distinct keys/day | Origin p95 latency | Characteristics |
|---|---:|---:|---:|---:|---|
| Public product catalog | 2,500 | 8 | 30,000 | 90 ms | Many users view the same hot products |
| Inventory by SKU | 4,000 | 1,800 | 80,000 | 45 ms | Changes very rapidly, requires high accuracy |
| Personalized recommendation page | 900 | 60 | 700,000 | 150 ms | Low per-user repetition, relatively large payload |
| Reference display exchange rates | 1,200 | 1 | 20 | 75 ms | Heavy reuse, tolerates defined update lag |
| Account balance for payment decisions | 3,000 | 1,000 | 200,000 | 30 ms | Must not use stale copies for transaction decisions |

Numbers alone do not dictate the choice. Even though inventory has high read/s, serving a stale quantity at checkout can cause overselling. You can cache **reference display data**, but before placing an order you must still check/reserve inventory on the authoritative source.

### 3.2. Finding the Hot Set

In many systems, a small fraction of keys accounts for most requests. Calculate:

- Share of requests generated by the top 100, top 1,000, or top 1% of keys.
- Repetition rate of the same key within 1 minute, 5 minutes, and 1 hour.
- Mutation frequency of the currently hot keys.
- Shift of the hot set by time of day, tenant, segment, and campaign.

Prefer using application telemetry or **anonymized** traces to aggregate access frequencies. Do not run `KEYS *` or log full sensitive key names in production. When inspecting Redis, `SCAN` iterates the keyspace incrementally without blocking, but does not replace application-level access frequency statistics.

Example: 40,000 product keys, yet 500 hot keys generate 70% of views. A cache prioritizing the hot set with moderate sizing and an appropriate TTL is usually more effective than preloading the entire catalog uniformly.

### 3.3. Pinpointing the Cause of Slowness

Endpoint latency can come from SQL, network, JSON deserialization, external HTTP calls, computation, GC, or connection pool contention. If the database responds in 5 ms while serialization takes 80 ms, caching raw SQL rows alone may miss the root cause; caching an **already-computed and efficiently encoded DTO** may yield a very different result.

Trace or measure each stage:

```text
Request → auth → business logic → SQL / external API
        → transformation → serialize → network response
```

Place Redis where it eliminates substantial cost on the hot path while preserving data correctness.

## 4. Criteria for Selecting Cache Candidates

Use these six criteria as a screening framework. Not every item needs a high score, but **correctness and security requirements are mandatory gates**.

| Criterion | Positive Signal | Caution Signal |
|---|---|---|
| Reuse level | Many requests ask for the same key in a short window | Each key is read only once |
| Origin cost | Expensive queries/joins, slow API calls, heavy computation | Origin is already very fast and lightly loaded |
| Stability | Changes infrequently, tolerates a TTL | Changes continuously, must be exact at transaction time |
| Size | Small/compact representation, bounded key count | Large payloads, unbounded cardinality growth |
| Updates/invalidation | Known writers and clear refresh paths | Multiple untrackable mutation sources |
| Security/scope | Public data or clear permission partitioning | Tenant data, changing permissions, sensitive secrets/tokens |

**Decision gate:** if a stale copy or cross-user/cross-tenant leak leads to unacceptable consequences, do not place that data in a cache used for critical decisions until appropriate guarantees are in place. Never use a high performance score to offset this risk.

### 4.1. Typical Candidate Classification

| Data | Handling Direction | Rationale |
|---|---|---|
| Public product info, descriptions, attributes | **Good candidate** | Repeated access, relatively stable, source can recreate |
| Rarely changing catalogs, public config, reference data | **Good candidate** | High reuse, small key count, can refresh on version change |
| Read-heavy aggregations / leaderboards | **Conditional candidate** | Expensive to compute; must define freshness and refresh path |
| User profiles / settings | **Conditional candidate** | Must bind tenant/user/permission version in key and control sensitive data |
| Promotional prices, displayed stock counts | **Conditional candidate** | Can be shown temporarily, but transaction step must verify origin |
| Search results with millions of filter combinations | **Needs re-measurement** | High cardinality, hit ratio may be low |
| Slow external API responses | **Good candidate if terms allow** | Reduces network calls and rate-limit usage; freshness depends on contract |
| Account balance for transfer decisions, strict credit limits | **Do not use stale cache for decisions** | Discrepancies can cause severe business errors |
| Passwords, secrets, data without valid isolation paths | **Do not cache conventionally** | Risk of unauthorized access and hard revocation |

This classification is **by use case**, not a blanket ban or endorsement by table name. For example, an account balance can have a display copy for reference if users are shown the update timestamp, while transaction commitment must still read properly synchronized data.

### 4.2. Choosing the Cache Unit and Representation

Define what is cached: a column, a record, a result list, an aggregated DTO, or the entire response?

- **String:** suited for serialized JSON/MessagePack, small blobs, or simple query results; read by a single key with `GET`.
- **Hash:** suited for grouping fields of an entity when you genuinely need per-field reads/updates; consider freshness and operation count.
- **Set:** suited for unique ID collections, such as permission groups or tags, provided scoping and invalidation are clear.
- **Sorted Set:** suited for leaderboards or top-N lists with scores and update cycles.
- **Streams:** used to store event/job streams; typically a messaging or event-log mechanism, not automatically an evictable read cache.

Avoid creating a single key holding an unbounded list or massive JSON blob just to reduce read calls. Oversized keys increase serialization latency, network transfer, memory management overhead, and update cost. Cap per-entry size and consider splitting by page or entity.

Example key names with namespace, schema version, and tenant:

```text
cache:product:v3:public:12345
cache:recommendations:v2:tenant-42:user-98:page-1
cache:ranking:v1:region-south:2026-W48
```

These example keys use only validated, normalized IDs; never embed emails, tokens, or sensitive data in key names. **Never share the same key across two responses with different visibility permissions.** If the result depends on user, tenant, role, locale, currency, or feature flag, include the relevant dimensions in the cache key or enforce authorization independently before returning data.

## 5. Defining "Freshness" Before Choosing a TTL

Describe the **freshness contract** in business terms: how stale may data be for users, which changes must be visible immediately, and what happens on a cache miss?

Three common cases:

1. **Short-term staleness allowed:** e.g., product descriptions can lag by a few minutes. Use TTL plus invalidation on important updates.
2. **Staleness allowed with timestamp:** e.g., reference exchange rates for display only, shown with "updated at ...". Must be separated from rates used to calculate payment amounts.
3. **No staleness allowed in decisions:** e.g., confirming final price or approving a transaction. Cache may serve a preview, but the commit step must verify authoritative data.

TTL is an **upper bound on how long a stored entry lives from the time of write/cache refresh**, not an absolute guarantee that the value is business-fresh. If the source changes immediately after cache set, the cached copy can be stale for nearly the full TTL. Under memory pressure, Redis can also evict keys before their TTL expires; the application must handle misses gracefully.

Example candidate policies (practical starting values that require measurement and verification):

| Data | Target Freshness | Initial Approach |
|---|---|---|
| Product description | A few minutes lag allowed | 5-minute TTL + delete key on update |
| Country / province / city lists | Rarely changes | Long TTL or versioned key |
| Personalized recommendations | Tens of seconds lag allowed | 30–60s TTL, keyed by user/tenant |
| Hourly top products table | ~1 minute lag allowed | Scheduled refresh, tagged with "as-of" timestamp |
| Final price before payment | Must strictly match transaction rules | Check primary source during commit step |

When reliable update events exist, invalidate keys on origin changes and use TTL as a safety net. For batch updates, use keys tagged with a **version** or release marker to switch data atomically. A single TTL across an entire table is rarely optimal because mutation rates vary by entity.

Avoid letting all hot keys expire simultaneously. Add **TTL jitter** (e.g., small random variance around the nominal TTL) or proactive refresh. When a herd of requests misses the same key simultaneously, consider **single-flight / request coalescing** so only one task loads the origin while others reuse the result, paired with wait limits and fallback behavior. These measures protect the miss path, especially under heavy database load.

## 6. Defining Verifiable Latency Targets

### 6.1. Distinguishing SLI, SLO, and SLA

- **SLI (Service Level Indicator):** the measurement, e.g., latency of `GET /products/{id}` recorded at the API gateway or backend, including both cache hits and cache misses.
- **SLO (Service Level Objective):** internal target applied to the SLI, e.g., "over the last 7 days, at least 99% of valid requests complete under 120 ms."
- **SLA (Service Level Agreement):** commitment to consumers, potentially tied to commercial obligations or breach remedies.

Saying "Redis `GET` averages 1 ms" measures a single internal operation. It **does not prove** the endpoint meets a 120 ms SLO because auth, serialization, network, business logic, misses, and request timeouts still apply.

A clear target must specify: where measurement starts and ends, which requests are included, which percentile or ratio is evaluated, the time window, the environment, how errors/timeouts are counted, and whether cold starts are separated.

Example SLOs for different needs:

| Flow | SLI | Illustrative SLO |
|---|---|---|
| Read product detail | API response time for valid requests | p95 ≤ 80 ms, p99 ≤ 150 ms over 7 days |
| Load category page | Backend time to serve product list | At least 99% of requests ≤ 200 ms over 7 days |
| Read leaderboard | Top-N response time when cache is healthy | p95 ≤ 50 ms and error rate ≤ 0.1% over 24 hours |

These figures are **hypothetical illustrative targets**, not Redis guarantees. Set them based on UX requirements, system baselines, and actual capacity. Percentiles are computed over the distribution of requests in scope; specify whether errors and timeouts count as SLO failures so slow failures are not hidden by filtering them out.

### 6.2. Why Optimizing Average Latency Alone Is Wrong

Suppose the product detail endpoint has:

- 10,000 requests/second.
- On a **hit**, endpoint completion time is around **25 ms**.
- On a **miss**, endpoint completion time is around **220 ms**.
- Actual hit ratio is **97%**.

Under a simplified two-path timing model:

```text
Average latency ≈ hit_ratio × latency_hit
                + (1 - hit_ratio) × latency_miss

                = 0.97 × 25 ms + 0.03 × 220 ms
                = 30.85 ms
```

A 30.85 ms average looks good, yet **3% of requests take 220 ms**. If the SLO requires **p99 ≤ 120 ms**, the service **fails** because the distribution tail still contains too many requests exceeding 120 ms. To meet this target in the ideal model, the fraction of requests above the threshold must be less than or equal to the SLO allowance; in practice, even hits have tail latency, so always measure via histograms/traces rather than inferring p99 from averages alone.

Remaining load on the origin, excluding refreshes, retries, and other background tasks:

```text
source_reads_per_second ≈ total_reads_per_second × (1 - hit_ratio)

                          = 10,000 × (1 - 0.97)
                          = 300 reads/second
```

If the hit ratio drops to 80% due to overly short TTLs, evictions, or caching rarely reused data, origin load jumps to 2,000 reads/second; capacity planning must account for this variance rather than looking only at average Redis metrics.

**Formula limitations:** assumes independent read requests, a simple hit/miss distribution, and one origin read per miss. Cache stampedes, retries, negative caching, request coalescing, write operations, or multi-layer caches alter the actual relationship.

### 6.3. Setting a Latency Budget Across Hit and Miss Paths

An endpoint consists of multiple latency components:

```text
L_end_to_end = L_network_in + L_auth + L_business
             + L_cache_lookup + L_source_if_miss
             + L_serialization + L_network_out
             + L_queueing / contention
```

Illustrative rough budget for the **hit path** targeting a 120 ms endpoint:

| Stage | Illustrative Design Budget |
|---|---:|
| Gateway/network and auth | 20 ms |
| Business logic and key handling | 10 ms |
| Redis round trip | 5 ms |
| Deserialization, response serialization | 15 ms |
| Contention / variance buffer | 30 ms |
| **Total reference budget** | **80 ms** |

Per-stage budgets are design tools; **never sum individual stage p99s and call that the endpoint p99**. Percentiles do not add linearly. Measure end-to-end distributions with real tracing or histograms, separate hit/miss/cold requests, and validate against the overall target.

The miss path adds database/API calls, cache writes, and potential synchronization locks. If over budget, reduce origin cost, optimize queries, improve Redis placement, proactively warm hot keys, or renegotiate the agreed target. Never lower the SLO after measuring just to declare success.

## 7. Estimating Reuse and Hit Ratio

Per-layer **cache hit ratio** is typically calculated as:

```text
hit_ratio = cache_hit / (cache_hit + cache_miss)
```

Define a **lookup** consistently. A single request might read three keys, getting two hits and one miss. A lookup hit ratio of 2/3 does not mean 2/3 of requests take the pure hit path. Therefore also measure **request-level full-hit ratio** and **endpoint latency split by hit/miss outcome**.

One way to estimate reuse opportunity assuming per-key arrivals follow a Poisson process at rate `λ` (requests/second):

```text
P(at least one key read within interval T)
  = 1 - exp(-λ × T)
```

For example, a key read once per minute on average with `T = 5 minutes` has roughly `1 - e^-5 ≈ 99.3%` probability of at least one read within 5 minutes. This only indicates **re-access likelihood**, not the final hit ratio, because initial fills, expiry cycles, key mutations, evictions, uneven load, and inter-request dependencies still apply. Production traffic has bursts, seasonality, and skewed distributions, so verify via replay or live testing.

A key with low `λ` but high `cost_miss` can still be worth caching if reused within the high-cost window. Conversely, a frequently read key with a very fast origin and huge payload may offer negative net value.

### 7.1. Metrics Distinguishing Miss Causes

Do not lump all misses into one bucket:

| Miss Type | Meaning | Investigation Path |
|---|---|---|
| Cold miss | Key has never been cached | Evaluate whether hot keys need warm-up |
| TTL miss | Cached entry expired | Compare TTL against freshness and access rate |
| Eviction miss | Key removed by Redis under memory pressure | Check `evicted_keys`, memory, and policy |
| Invalidation miss | Key deleted when source changed | Inspect churn and update-event accuracy |
| Key mismatch | Wrong dimensions, version bump, or fragmented keys | Review key design and cardinality |
| Redis error/timeout | Cache unreachable | Inspect retries, circuit breakers, and fallback origin |

Redis `INFO stats` reports `keyspace_hits` and `keyspace_misses` (cumulative server-level counters), which do not directly show a **single endpoint's** hit ratio and are affected by other workloads. Instrument at the Java service layer by route/feature, avoiding labels with raw keys or user IDs that explode cardinality.

## 8. Capacity Planning and Cost Budgeting

Redis stores data in RAM; actual footprint includes payloads, key names, expiration metadata, data-structure overhead, allocator fragmentation, connection/client buffers, and peak headroom. Replication to replicas, persistence, and multi-region deployments add further infrastructure cost.

Rough estimation formula:

```text
M_payload ≈ Σ (entries of type i × bytes per key and value of type i)

M_instance_required ≈ M_payload
                    + structure/metadata overhead
                    + fragmentation and buffers
                    + headroom

M_fleet ≈ total RAM of primary + replicas + shards
```

For example, 500,000 cached entries averaging **2 KiB per value** consume nearly 1 GiB for values alone, before keys, overhead, and headroom. Never size Redis with `maxmemory = estimated JSON bytes` and assume it suffices. Sample representative entries with `MEMORY USAGE <key>`, inspect `INFO memory`, and load-test at target scale.

`maxmemory` and `maxmemory-policy` directly affect cache efficiency. Common policies include:

- `allkeys-lru`: evicts keys using approximated least-recently-used; suits many caches with temporal locality.
- `allkeys-lfu`: evicts using approximated access frequency; helps when the hot set is stable.
- `volatile-ttl` or `volatile-*` variants: consider only keys with expirations; understand the impact if many keys lack a TTL.
- `noeviction`: rejects writes with errors once full; generally unsuitable for a freely evictable cache.

Redis LRU/LFU are **approximated algorithms**; do not assume they retain the exact top N most recent or most frequent keys. Choose an eviction policy using hit ratio, miss cost, and traffic volatility metrics, and separate evictable cache data from critical Redis state that must never be evicted.

Cache-fill traffic during cold starts can pressure the origin, network, and Redis. Enforce limits on entry count, payload size, TTL, warm-up rate, and fallback timeouts. If low-value keys flood the cache, admitting new entries can evict hot keys and degrade baseline performance.

## 9. Designing Instrumentation in Java and Redis

### 9.1. Tying Metrics to Business Flows

At a minimum, track:

- **End-to-end** latency histograms by route, status, and cache outcome (`HIT`/`MISS`/`BYPASS`/`ERROR`); report p50/p95/p99 over the SLO window.
- Cache lookup counts and hit/miss ratios by key family and by request.
- Cache lookup duration, serialization/deserialization duration, and DB/origin duration.
- Origin load: queries/sec, connection pool saturation, CPU, I/O, errors/timeouts.
- Redis: `used_memory`, `maxmemory`, `evicted_keys`, `expired_keys`, `keyspace_hits`, `keyspace_misses`, ops/sec, client latency, and connection errors.
- Freshness violations, invalidation counts, stale-served rate (if stale serving is enabled), and fail-closed request counts.

**Avoid metric labels containing raw keys, user IDs, or product IDs**, as time-series cardinality can grow unboundedly and leak sensitive info. Use normalized routes and key families like `product_detail`, `category_list`, `ranking_hourly`.

### 9.2. Cache-Aside Sketch in Java

The snippet below illustrates cache placement and signals to measure in an application using Spring Data Redis. `repository`, `serialize`, `deserialize`, and `metrics` are application components; this is a **sketch**, so implement error handling, serialization, authorization, and tests according to your project.

```java
public ProductView getPublicProduct(String productId) {
    // Only cache verified public views to avoid mixing user-specific data.
    String cacheKey = "cache:product:v3:public:" + productId;
    long startedAt = System.nanoTime();

    try {
        String cachedJson = redisTemplate.opsForValue().get(cacheKey);
        if (cachedJson != null) {
            metrics.cacheLookup("product_detail", "HIT");
            return deserialize(cachedJson);
        }
        metrics.cacheLookup("product_detail", "MISS");
    } catch (RedisConnectionFailureException ex) {
        metrics.cacheLookup("product_detail", "ERROR");
        // Fallback allowed if origin has capacity and business rules permit.
        // Do not retry infinitely when Redis fails.
    }

    ProductView product = repository.findPublicView(productId);

    // Only populate cache when data is safe to serve publicly.
    if (product != null && product.isCacheable()) {
        try {
            redisTemplate.opsForValue().set(
                cacheKey, serialize(product), Duration.ofMinutes(5));
        } catch (RedisConnectionFailureException ex) {
            metrics.cacheWriteFailure("product_detail");
            // Return origin data; log/record cache write failure here.
        }
    }

    metrics.recordSourcePathDuration(
        "product_detail", System.nanoTime() - startedAt);
    return product;
}
```

Items to add in production code:

- Authenticate and authorize before serving user-dependent responses; never reuse a public key for personal data.
- Protect against cache stampede: when multiple requests miss the same key simultaneously, limit concurrent origin loads using single-flight or a bounded-timeout lock.
- Add deadlines, circuit breakers, and fallback concurrency limits; if the origin cannot absorb the load, do not let a Redis outage cascade into a database meltdown.
- Define handling for missing records (negative caching) with a short TTL where appropriate to avoid repeated 404 queries; distinguish real 404s from origin errors.
- Record end-to-end latency histograms in an independent interceptor/filter so both hit and miss responses are captured.
- If cache writes fail while origin reads succeed, the API may still return valid results; whether fallback is acceptable depends on business logic and origin capacity.
- Never rely on cached copies of unknown freshness for decisions requiring strict consistency.

Java Redis clients like Lettuce or Jedis also require proper timeout, pooling/concurrency, and connection configuration. To reduce round trips, consider `MGET`, pipelining, or batching when operations are genuinely independent and beneficial; measure serialization and application-side queueing too, since fast server command execution alone does not guarantee fast endpoints.

### 9.3. Redis Tools for Explaining Latency

Example inspection commands (run only in authorized Redis environments):

```bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO keyspace

# When Redis latency monitor is enabled with relevant samples:
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR

# Use in a sandbox or authorized test environment:
redis-cli MEMORY USAGE 'cache:product:v3:public:12345'
```

`INFO stats` and `INFO memory` help track trends, but `keyspace_hits`/`misses` aggregate across clients and do not replace application instrumentation. `LATENCY DOCTOR` is meaningful only when Redis latency monitoring has been configured to record threshold-exceeding events. Redis server-side latency excludes connection setup, network transit, Java client queueing, and API processing time.

Do not run `MONITOR` continuously or expensive scanning commands in production just for dashboards. When diagnosing latency, combine application tracing, Redis metrics, and network checks; also inspect slow commands and events like RDB/AOF forks when relevant.

## 10. Decision Workflow from Data to Rollout

A practical cycle should end with a conditional PASS/FAIL gate rather than relying on the intuition that Redis is "fast".

### Step 1. Pick an Endpoint with an Observed Problem

Example: `GET /products/{id}` has p99 = 240 ms at peak, PostgreSQL CPU spikes, and 60% of requests target the top 200 products. Identify the main bottleneck as SQL query + JSON aggregation, and confirm the public product DTO is cacheable.

### Step 2. Define Exact Targets and Constraints

Example (hypothetical): over seven days, at least 99% of valid requests complete under 150 ms; never serve data older than 5 minutes after a committed update; error rate must not rise; never serve cross-tenant cache entries.

### Step 3. Choose Cache Key, TTL, and Miss Path

Use `cache:product:v3:public:<id>`; start with a 5-minute TTL, invalidate on significant updates, and enable single-flight for ultra-hot products. Transactional pricing and inventory remain verified against the origin.

### Step 4. Estimate Gains and Resource Needs

Estimate hot key count, payload size, headroom, and memory ceiling. Estimate hit ratio from baseline traces; combine hit/miss latencies to check whether p99 is achievable. Calculate DB load during cold cache, Redis failure, and sudden campaign-driven hot-set shifts.

### Step 5. Run a Controlled Experiment

Enable for a small cohort or replay production traffic in an appropriate environment. Compare against the pre-cache baseline at the same time of day and load level. Measure warm cache, cold cache, bursts, and Redis timeouts separately. Track both correctness and fallback origin behavior.

### Step 6. Decide and Monitor Post-Rollout

Expand rollout only if SLOs pass, freshness/security violations do not increase, the origin retains headroom, and Redis has spare memory capacity. If targets are missed, adjust the cached unit, TTL, invalidation, or cache key, or pick another candidate based on metrics. After launch, monitor continuously because traffic and hot sets shift over time.

```mermaid
flowchart TD
    A["Select slow endpoint / overloaded origin"] --> B["Measure workload by key, value, and tenant"]
    B --> C{"Data recreatable and staleness allowed?"}
    C -->|No| D["Optimize origin or use another consistency design"]
    C -->|Conditionally| E["Define freshness, permissions, and key"]
    E --> F{"Enough reuse and gain vs RAM/cost?"}
    F -->|No| D
    F -->|Yes| G["Define latency/error SLO"]
    G --> H["Test cache, measure hit/miss/cold/fallback"]
    H --> I{"Meets SLO and data correctness?"}
    I -->|No| J["Adjust / pick another candidate"]
    J --> E
    I -->|Yes| K["Roll out gradually, keep monitoring"]
```

## 11. A Decision Table Template for Design Reviews

Fill out this table per dataset using measured numbers instead of assumptions:

| Field | Example: Product Detail |
|---|---|
| Read path | `GET /products/{id}` |
| Authoritative source | PostgreSQL products + publish event |
| Recreatability | Yes, rebuildable via query |
| Cached data | Aggregated public `ProductView` |
| Key and partitioning | `cache:product:v3:public:<product-id>` |
| Hot set and frequency | Top 200 IDs, 60% of read requests |
| Payload size / key count | Measured via sampling, per-entry cap enforced |
| Maximum staleness | 5 minutes for descriptions; transactional price/stock separated |
| Refresh mechanism | 5-minute TTL, invalidation after update |
| Authorization check | Returns public attributes only |
| Latency SLO | ≥99% of requests under 150 ms / 7 days |
| Baseline | p99 240 ms, observed error rate |
| Expectations and verification | Hit/miss ratio, end-to-end p99, DB QPS, memory |
| Redis failure | Fallback with timeout/rate limit sized to capacity |
| Rollback | Disable cache via feature flag, keep origin path active |
| Approvers | Data owner, service owner, operations |

The **maximum staleness** row must be signed off by the data/business flow owner. Infrastructure engineers should not unilaterally decide that a 5-minute lag is acceptable for all changes.

## 12. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Caching every slow query | Bloated RAM, low hit ratio, complex invalidation | Rank by reuse, miss cost, and freshness |
| Looking only at p50 or average | Miss tail latency breaks p99 | Measure end-to-end percentiles split by hit/miss |
| Using global Redis hit ratio to judge an API | False confidence from another high-hit workload | Track cache outcome metrics per application route |
| Using TTL as a substitute for consistency policy | Stale data served at sensitive business steps | Define freshness contract, verify origin at commit |
| Cache key missing tenant/role/locale | Wrong content returned or data leak | Include full dimensions in key, check permissions before returning |
| Caching oversized payloads | Slow network/serialization, heavy eviction | Cap entry size, split data, check `MEMORY USAGE` |
| Ignoring cold start and cache failure | Miss storm overwhelms and crashes DB | Enforce concurrency limits, timeouts, warm-up, and fallbacks |
| Identical TTL across bulk-loaded keys | Simultaneous expiration, origin load spike | Add TTL jitter, pre-refresh, or single-flight |
| Declaring success while Redis RAM is full | Evictions erode gains post-rollout | Monitor memory, evicted keys, and headroom |
| No defined rollback plan | Cache incidents prolong user impact | Keep feature flag and tested origin path ready |

## 13. Hands-On Exercises

### Exercise A — Picking a Candidate from Workload Data

You have three datasets in the same application:

| Group | Read/s | Write/s | Keys/day | Miss latency | Staleness tolerance |
|---|---:|---:|---:|---:|---|
| A: public catalog | 1,500 | 2 | 800 | 90 ms | 10 minutes |
| B: free-text search results | 1,800 | 200 | 1,600,000 | 170 ms | 2 minutes |
| C: balance for transactions | 2,500 | 1,000 | 300,000 | 40 ms | 0 ms |

Choose **one group** to prototype a Redis cache first. Specify the cached payload, key structure, TTL/invalidation, authorization requirements, target hit ratio, memory to measure, miss path, and two reasons for deprioritizing the other two groups. Do not decide based on read/s alone.

### Exercise B — Calculating Latency and Remaining Load

Suppose an endpoint handles 5,000 read/s, hit path = 20 ms, miss path = 180 ms, and hit ratio = 92%:

1. Compute average latency under the two-path model.
2. Estimate how many read/s still hit the origin, excluding retries/refreshes.
3. With an SLO of p99 ≤ 100 ms, explain why a 92% hit rate is insufficient in this model.
4. If hit ratio rises to 99.5% but 1% of hit requests occasionally take 160 ms due to network spikes, what additional measurements do you need before claiming SLO compliance?

**Verification hint:** average latency = `0.92 × 20 + 0.08 × 180 = 32.8 ms`; origin load ≈ `5,000 × 0.08 = 400 read/s`. Those two numbers alone do not fully characterize p99.

### Exercise C — Writing a Reviewable Cache Decision

Pick an endpoint in your Java project. Collect a baseline and fill out the template in Section 11; propose a 24–72 hour controlled experiment. Define GO/NO-GO gates covering latency SLO, error rate, database QPS, key count, Redis memory, freshness bounds, and behavior when Redis is unavailable.

## 14. Self-Check Questions

1. Why can a high-traffic endpoint still be a poor cache candidate?
2. Why does "Redis `GET` takes 1 ms" not mean the API meets a 100 ms p99?
3. Distinguish lookup-level hit ratio from the ratio of requests that stay purely on the hit path.
4. When should you cache an aggregated DTO instead of individual database rows?
5. What conditions must a Redis key satisfy when data depends on user visibility permissions?
6. Why cannot TTL replace checking authoritative data at commit time?
7. When is Redis data an evictable cache versus critical state requiring durability?
8. How can a cache with a 95% hit ratio improve p50 yet fail p99?
9. Why must cold starts and Redis failures be tested before wide rollout?
10. How do you distinguish keys lost to TTL expiration from keys lost to eviction?

## References

- Redis documentation, *Key eviction*: https://redis.io/docs/latest/develop/reference/eviction/
- Redis documentation, *Diagnosing latency issues*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/
- Redis documentation, *Redis latency monitoring*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/
- Redis documentation, *EXPIRE*: https://redis.io/docs/latest/commands/expire/
- Redis documentation, *INFO*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *MEMORY USAGE*: https://redis.io/docs/latest/commands/memory-usage/

> **Core takeaway:** Cache data that is reused frequently enough, has a recreatable origin, manageable freshness bounds, and delivers origin-cost savings greater than memory cost. Set SLOs on **all requests** and test cache hits, misses, cold starts, and Redis failures; a fast cache hit alone does not guarantee system p99.
