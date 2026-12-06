# Analyzing Tail Latency Instead of Looking Only at Averages

## 1. Why Can Average Latency Mask a Slow Cache System?

In the **Performance and Cost** chapter of the **DATA_CACHING** module, the goal is not merely to increase cache hit rate or lower average response time. A well-designed cache must **reduce latency and data source load while controlling correctness, freshness, and capacity**. This is especially critical for **tail latency**: the requests that are much slower than the majority of traffic.

Suppose `GET /products/{id}/overview` is served by **Caffeine L1**, **Redis L2**, and a database. Some requests hit L1 almost instantaneously, some hit L2 and wait on the network, and a small group miss to the DB or encounter timeouts. Looking only at the average easily hides these differences.

Consider **1,000 requests** under Configuration A:

| Request Group | Count | Latency per Request | Total Time |
| --- | ---: | ---: | ---: |
| Very fast cache hit | 949 | 2 ms | 1,898 ms |
| Slower hit / extra processing | 40 | 15 ms | 600 ms |
| Miss or very long source wait | 11 | 200 ms | 2,200 ms |
| **Total** | **1,000** | | **4,698 ms** |

Mean of A:

~~~text
mean(A) = 4,698 ms / 1,000 requests = 4.698 ms/request
~~~

Using **nearest-rank** percentile selection (sort ascending, take the element at index `ceil(p × N)`):

~~~text
p50(A)   = 2 ms
p95(A)   = 15 ms
p99(A)   = 200 ms
p99.9(A) = 200 ms
~~~

Suppose Configuration B serves **all 1,000 requests at 8 ms**:

~~~text
mean(B) = 8 ms
p50(B)  = 8 ms
p95(B)  = 8 ms
p99(B)  = 8 ms
~~~

**A has a better mean than B** (4.698 ms vs. 8 ms), yet **A's p99 is 25 times worse than B's**. If the endpoint is an interaction users wait on repeatedly, 11 requests at 200 ms out of every 1,000 can create a noticeably sluggish experience even though the average looks great.

These figures are **deliberate illustrative examples for learning how to read distributions**, not real Caffeine/Redis benchmark results. In real environments, latency varies continuously rather than falling into three discrete levels.

**First takeaway:** using only `average latency` as your success criterion optimizes for the majority while abandoning the slowest requests—the exact group most exposed to network jitter, cache misses, contention, retries, and distributed failures.

## 2. Understanding p50, p95, p99, and p99.9 Correctly

### 2.1. Percentiles Are Positions in a Distribution

If the latencies of N requests are sorted from smallest to largest:

- **p50 (median)** is the threshold at or below which roughly 50% of observations lie.
- **p95** corresponds to roughly 95%.
- **p99** corresponds to roughly 99%.
- **p99.9** corresponds to roughly 99.9%.

These definitions describe **quantiles**, not "the average time of the slowest 1% of requests." Nor are they the maximum: a system with p99 = 100 ms can still suffer 5-second requests or timeouts.

### 2.2. Different Numbers Answer Different Questions

| Metric | Question Answered | Limitations |
| --- | --- | --- |
| Mean | What is the average total processing time per request? | Easily skewed by outliers; hides the distribution shape |
| p50 | How fast is a typical request? | Does not reveal the slow group |
| p95 | How does the slower 5% boundary trend? | Can miss the slowest 1–5% |
| p99 | What is the boundary of roughly the slowest 1% of requests? | Needs sufficient samples; sensitive to measurement scope |
| p99.9 | How bad are very rare latencies that still impact large systems? | Requires very large sample sizes |
| Max | What was the slowest single observation seen? | Sensitive to one anomalous event; unstable |
| Timeout/error rate | How many requests **failed to finish in time**? | Cannot be inferred solely from successful-request percentiles |

When stating "p99 ≤ 150 ms", specify **over what time window**, for **which requests**, **measured from where to where**, and how timeouts are counted. You cannot compare an HTTP client p99 against a Redis server command-processing p99 and treat them as the same scope.

### 2.3. Percentiles Are Windowed Statistics

Suppose there are two consecutive minutes:

~~~text
Minute 1: low load, nearly all L1 hits
Minute 2: Redis failover, most requests fall back to DB
~~~

The combined two-minute p99 can differ markedly from Minute 2's p99 alone. For incident detection, measure over **short enough windows** to surface spikes, yet with enough samples to keep percentiles stable. Use 1–5 minute windows for immediate triage and longer windows for declared SLOs; do not force one window size onto every goal.

With N = 1,000 samples, nearest-rank p99 relies on the 990th sample. For p99.9, it relies on the 999th sample: very little data represents the tail. To evaluate p99.9 variance reliably, run repeated measurements with enough requests and confidence intervals or full distribution comparisons rather than reading p99.9 off a few hundred requests.

## 3. Cache Tiering Creates a Multimodal Latency Distribution

### 3.1. L1 Hits, L2 Hits, and DB Misses Form Three Distinct Groups

A single API can pass through three branches:

~~~mermaid
flowchart TD
    REQ[API Request] --> L1{Caffeine L1}
    L1 -- Hit --> FAST[Read locally and return]
    L1 -- Miss --> L2{Redis L2}
    L2 -- Hit --> MID[Read over network, populate L1, return]
    L2 -- Miss --> DB[Database or origin service]
    DB --> POP[Controlled cache population]
    POP --> SLOW[Return result after source load]
~~~

Another hypothetical experiment of **1,000 requests**:

| Read Path | Request Count | Illustrative Fixed Latency |
| --- | ---: | ---: |
| Caffeine L1 hit | 930 | 0.2 ms |
| Redis L2 hit | 50 | 3 ms |
| Miss both tiers, read DB | 20 | 180 ms |

~~~text
Overall cache hit rate = (930 + 50) / 1,000 = 98%

Mean = (930 × 0.2 + 50 × 3 + 20 × 180) / 1,000
     = 3.936 ms

p50 = 0.2 ms
p95 = 3 ms
p99 = 180 ms
~~~

**A 98% hit rate can still produce p99 = 180 ms.** Because 2% of requests hit the DB miss path, that group is large enough to dominate p99. To optimize the tail, you need to know **which requests take which branch** and why.

Do not treat the three "fixed" latencies in the table as predictions for a real system: Redis RTT, DB time, and application time all have distributions. The table isolates only the effect of **branch shares**.

### 3.2. Hit Rates Are Also Conditional

With L1 and L2:

~~~text
P(DB miss) = P(L1 miss) × P(L2 miss | L1 miss)

P(L2 hit over all requests)
    = P(L1 miss) × P(L2 hit | L1 miss)
~~~

For example, if 95% hit L1 and 90% of the remainder hit L2:

~~~text
P(L1 hit) = 95%
P(L2 hit over total API) = 5% × 90% = 4.5%
P(DB miss) = 5% × 10% = 0.5%
~~~

A metric reading "L2 hit rate = 90%" **does not** mean 90% of total requests hit Redis. Separate per-tier conditional hit ratios from branch shares over **all requests**.

### 3.3. Why Raising Hit Rate Sometimes Fails to Lower p99

A change might raise hit rate from 98% to 98.5%, leaving 1.5% of requests still taking the DB miss path, so p99 barely moves. Conversely, mitigating a cache stampede so remaining misses do not wait in deep queues can cut p99 dramatically even while hit rate stays flat.

**Choose optimizations based on tail causes**, not hit-rate targets alone.

## 4. Analyze the Critical Path Instead of Adding Sub-p99s

A request usually contains several sequential steps:

~~~text
T_api =
    T_route_and_auth
  + T_queue_or_thread_wait
  + T_cache_read_path
  + T_source_fallback_if_miss
  + T_encode_response
  + T_other_sequential_work
~~~

When steps run sequentially on the **critical path**, a single request's actual duration is the sum of those steps. However, **the p99 of the sum does not equal the sum of each step's p99**. Tails may happen on different requests and are often correlated through shared resource contention.

### 4.1. Example Multi-Layer Trace

~~~text
GET /products/42/overview                         212 ms
  auth & route                                       3 ms
  Caffeine L1 lookup                               0.1 ms
  Redis GET product-summary                        29 ms
    pool wait                                      24 ms
    network + Redis command                         5 ms
  DB fallback on miss                             165 ms
    connection wait                                82 ms
    SQL execution                                  83 ms
  value mapping and response                        ...
~~~

A dashboard measuring only server-side `Redis command execution` might show 0.5 ms and lead operators to believe Redis is fast. Yet **the API waits on connection pools**, plus network and DB fallback, leaving the total request slow.

Tag traces/spans with:

- Path **L1 hit / L1 miss / L2 hit / L2 miss / DB fallback**.
- **Connection acquisition**, queueing, wire/network, and serialize/deserialize time.
- Retries, timeouts, Redis call count, and round trips.
- Timing of invalidation/TTL expiration/refresh if relevant to the request.
- Business logic and other downstream durations.

Traces explain **why tail requests were slow**, while histograms quantify how common that slowdown is.

### 4.2. Do Not Confuse Server Latency with Client-Observed Latency

| Measurement Scope | What Is Included? | What Is Commonly Missing? |
| --- | --- | --- |
| Redis server command time | Time Redis spends executing the command | RTT, pool wait, client codec |
| Redis client GET duration | From app client call to result/exception | API steps outside GET |
| DB SQL execution time | Query time inside DB | Connection wait, network, object mapping |
| API server request duration | Full server-side request handling | May omit client-to-gateway network time |
| End-user observed time | Client→gateway→API→client, render as measured | Requires client-side instrumentation |

When prioritizing bottleneck fixes, measure at the level closest to user experience first, then drill down using traces.

## 5. Redis Round Trips and Network Latency Amplify the Tail

### 5.1. N Sequential GETs Accumulate Multiple RTTs

Suppose an endpoint needs three values and calls:

~~~redis
GET product:t17:42:summary
GET product:t17:42:price
GET product:t17:42:promotion
~~~

If commands are sent **sequentially**, each waits for a response before sending the next. At an assumed 2 ms RTT, network waiting alone on this path approaches 6 ms; under network congestion, every wait is another chance to hit a tail spike.

When keys are known upfront and data can be read independently, reduce waits using:

- `MGET` if keys fall within supported Redis/Redis Cluster constraints.
- **Pipelining** to dispatch multiple commands without waiting for individual replies.
- **One projection/aggregate key** for fields always read together, provided it does not break TTL and invalidation semantics.
- **Caffeine L1** for small hot keys to bypass Redis GET on local hits.

Optimizing round trips differs from reducing Redis command count: pipelining cuts sequential waits while the server still executes every command; `MGET` is one multi-key command. Redis Cluster may return `CROSSSLOT` for multi-key commands across slots; libraries may auto-split requests, which is no longer a single simple RTT.

### 5.2. Bandwidth, Payloads, and Connections Also Drive Tails

Large values increase serialization, network transfer, and application GC. Overly large batches can hold a connection or buffer for a long time, causing head-of-line waiting for other requests.

Metrics to inspect:

- Payload bytes for hits/misses; P95/P99 of value sizes.
- Redis connection wait time, connection count, and in-flight commands.
- Network RTT, packet loss, retransmissions, and TLS/proxy overhead.
- Redis node CPU, memory, command queues, and evictions.
- Redis Cluster `MOVED` / `ASK` redirects, topology refreshes, and node load skew.

**Do not deduce RTT count purely from hop count**: one round trip can traverse multiple proxies. Measure from the application itself where deployed; never apply a single fixed RTT across all AZs/regions or peak hours.

## 6. Fan-Out: One Request Gets Multiple Chances to Hit a Slow Call

### 6.1. Probability of Hitting at Least One Slow Call

Suppose one Redis call has probability `q = 1%` of exceeding a 50 ms slow threshold, and one request requires **10 independent calls**. The probability of at least one slow call is:

~~~text
P(at least one slow call)
    = 1 - (1 - q)^n
    = 1 - 0.99^10
    ≈ 9.56%
~~~

Under that assumption, only 1% of individual calls are slow, yet nearly **9.6% of requests** contain at least one slow call. If calls are sequential, slow calls directly extend the request; if run in parallel and the request must wait for **all**, the slowest call dictates completion time.

**The independence assumption matters greatly.** Real Redis calls can be strongly correlated via shared nodes, connection pools, packet loss, or failover; the formula above is not a precise p99 predictor. It is a tool for recognizing fan-out risk.

### 6.2. Fan-Out Hurts Both Latency and Cost

~~~text
One API request
  -> 12 cache lookups
  -> 3 service calls
  -> several cache misses hitting DB
~~~

When application load grows from 1,000 to 3,000 requests/sec, Redis operations can grow even faster if endpoints introduce N+1 lookups or query cache item-by-item for a list.

Measure:

~~~text
cache_operations_per_request
cache_network_round_trips_per_request
redis_commands_per_second
database_queries_per_request
payload_bytes_per_request
~~~

Reducing fan-out **cuts RTTs, failure points, and Redis/network costs**, provided batching/aggregation does not make cache keys overly broad or serve out-of-scope stale data.

## 7. Congestion and Queueing Make the Tail Grow Rapidly

### 7.1. Higher Latency Holds More In-Flight Requests

By **Little's Law** under steady-state conditions:

~~~text
L = λ × W

L: average number of jobs inside the system
λ: average throughput (requests/second)
W: average time a job spends in the system (seconds)
~~~

Suppose the application needs 2,000 cache operations/sec:

~~~text
If average is 5 ms:
    L ≈ 2,000 × 0.005 = 10 operations in the system

If average is 50 ms:
    L ≈ 2,000 × 0.050 = 100 operations in the system
~~~

This is the **average** concurrent count, which does not automatically equal required connections because clients can multiplex, queue, or run asynchronously. Nonetheless, rising latency causes pools/queues to swell, driving latency up further.

### 7.2. High Utilization and Queueing

When Redis, the DB, or thread pools approach saturation:

- A slow request holds a connection longer.
- Requests behind it queue up.
- Retries raise the arrival rate to an already overloaded resource.
- CPU/GC/serialization add further variance.
- p99 climbs sharply before the mean shows clear trouble.

**60% CPU does not prove there is no contention.** A pool can saturate while node CPU still has idle capacity; one Redis shard can run hot while others sit idle. Monitor queue depth, pool acquisition latency, in-flight counts, timeouts, and per-node metrics.

### 7.3. How Does a Cache Stampede Spike p99?

A hot key has a 120-second TTL. When it expires, 100 requests miss together, firing 100 identical DB queries:

~~~mermaid
sequenceDiagram
    participant C as 100 API requests
    participant R as Redis
    participant D as Database
    C->>R: GET hot-key
    R-->>C: MISS
    Note over C,D: Without coordination, many loaders run concurrently
    C->>D: Many identical SELECTs
    Note over D: Pool/query queue spikes abruptly
    D-->>C: Slow replies, p99 spikes
~~~

Even when **hourly average hit rate is very high**, a few seconds of stampede around TTL boundaries can severely degrade p99 or timeouts. Mitigation mechanisms include:

- Single-flight for same-key loaders within a JVM; `@Cacheable(sync = true)` supports this depending on the cache provider.
- Distributed coordination/source load limiting when multiple JVMs miss the same Redis key simultaneously.
- TTL jitter to avoid expiring many keys in the same second; **does not** by itself prevent a stampede on one ultra-hot key.
- Probabilistic early refresh or popularity-based refresh **with concurrency limits and backpressure**.
- Stale-while-revalidate only when stale data is permitted within an explicit window.
- Proper invalidation after DB commit, with revision/generation guards so old loaders do not overwrite fresh values after eviction.

Never adopt a "just raise TTL" strategy to make p99 look good if it violates the freshness SLO.

## 8. Measuring p95/p99 Properly: Histograms, Traces, and Branch Shares

### 8.1. Why Histograms Help

A histogram counts observations inside latency buckets, for example:

~~~text
<= 1 ms      : 90,000 requests
<= 5 ms      : 98,000 requests
<= 20 ms     : 99,000 requests
<= 100 ms    : 99,700 requests
<= 500 ms    : 99,990 requests
<= +Inf      : 100,000 requests
~~~

The buckets above are illustrative **cumulative counts**. Histograms allow combining sample counts across multiple JVMs and estimating percentiles using identical bucket boundaries. This is typically a sensible choice for fleet-wide dashboards.

**Accuracy is bounded by bucket width.** If p99 falls between 20 and 100 ms, the histogram does not know the exact distribution inside that bucket; estimators rely on interpolation. Pick buckets matching your SLO and operation type. Never claim 1 ms precision across coarse buckets.

### 8.2. PromQL Example for API p99

Suppose Spring Boot + Micrometer/Prometheus emits the histogram metric `http_server_requests_seconds_bucket` with route-template label `uri`. An illustrative query:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Explanation:

- `rate(...[5m])` computes the per-bucket request rate over a 5-minute window.
- `sum by (le, uri)` merges histograms across instances while preserving bucket bounds `le` and routes.
- `histogram_quantile(0.99, ...)` estimates p99 from the merged histogram.

**These are hypothetical metric and label names.** Real metric names, route/status labels, units, and histogram structure depend on Micrometer, Prometheus configuration, and tool versions. Verify what your metrics endpoint actually emits, enable histograms with proper buckets, and confirm `uri` is a **route template** like `/products/{id}`, not a path containing raw IDs.

With native histograms, query syntax may differ; do not mechanically apply classic bucket expressions.

### 8.3. Never Average Per-JVM p99s

Example:

~~~text
JVM A:  100,000 requests, p99 = 10 ms
JVM B:    1,000 requests, p99 = 500 ms
~~~

Taking `(10 + 500) / 2 = 255 ms` **is not the fleet p99**, because each instance has a different sample count and distribution. Even a weighted average of p99s does not accurately reconstruct the combined distribution's quantile.

To compute fleet-wide p99, merge **raw samples or histogram counts** (with compatible buckets), then estimate the quantile from the merged distribution. Also retain p99 **per instance/AZ/route** to spot skewed nodes hidden by a large fleet.

### 8.4. Segment by Request Path While Avoiding High Cardinality

Useful labels when instrumenting caches:

| Label | Example Values | Purpose |
| --- | --- | --- |
| `tier` | `l1`, `l2`, `db` | Know what fraction of requests hit slow branches |
| `operation` | `get`, `put`, `evict`, `load` | Separate operation costs |
| `outcome` | `hit`, `miss`, `error`, `timeout` | Avoid omitting failed requests |
| `cache_name` | `productSummary`, `categoryList` | Identify cache group |
| `route` | `/products/{id}` | Measure across APIs with distinct behavior |
| `region_or_az` | Small fixed set of deployment zones | Detect network/topology skew |

**Never use `productId`, `userId`, `eventId`, or full cache keys as metric labels**, as cardinality can explode series counts. Keep fine-grained investigation details in rate-limited traces/logs while avoiding tokens/PII.

## 9. Spring Boot, Caffeine, and Redis: Observing at the Right Points

### 9.1. Caffeine Stats Alone Cannot Show Hit Latency

With Caffeine, you can enable statistics:

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats();
~~~

Stats report hits/misses, load successes/failures, total load time, and evictions. However, `recordStats()` **does not record the p99 of individual local cache hits** or API p99. Instrument the actual read path or request timer if that is your goal.

With Redis, `INFO stats` exposes `keyspace_hits` and `keyspace_misses` at the **Redis instance level**, not per endpoint or cache name. Redis server command time can be much smaller than client-observed latency due to **network + connection wait + codec**.

### 9.2. Micrometer Timer Example for Redis GET

A wrapper at the Redis access layer measures latency **from the application's viewpoint**; Spring Boot example using `StringRedisTemplate` and `MeterRegistry`:

~~~java
@Component
public class ObservedRedisLookup {
    private final StringRedisTemplate redis;
    private final MeterRegistry registry;

    public ObservedRedisLookup(
            StringRedisTemplate redis, MeterRegistry registry) {
        this.redis = redis;
        this.registry = registry;
    }

    public String get(String key) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            String value = redis.opsForValue().get(key);
            outcome = (value == null) ? "miss" : "hit";
            return value;
        } finally {
            Timer timer = Timer.builder("data.cache.redis.get")
                .description("Redis GET duration observed by application")
                .tag("tier", "l2")
                .tag("operation", "get")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }
}
~~~

**Implementation notes:**

- Imports and exporter configuration are omitted. `StringRedisTemplate` assumes matching key/value serializer formatting.
- If Redis GET throws an exception, `outcome = "error"` is recorded in `finally`; you can further classify timeouts while keeping the label set bounded.
- The snippet registers the timer on each call; Micrometer reuses meters with matching names/tags, though high-throughput paths can **pre-register and hold timer references** for fixed outcome tags to cut overhead.
- Histogram/bucket configuration must be verified in the target environment. This instrumentation measures client-observed Redis GET; it **does not** cover DB fallbacks, Caffeine L1, request routing, or other business steps.
- Never add `key` or product IDs to timer tags.
- To measure p99 of **L1 lookups** and **DB loads**, apply similar timers at each layer alongside an end-to-end request span.

### 9.3. Read Paths Using Spring Cache

A `@Cacheable` method:

~~~java
@Cacheable(cacheNames = "productSummary",
           key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long id) {
    return repository.loadSummary(tenantId, id);
}
~~~

Under Spring Cache's proxy model, a cache hit can **skip the method body**, so a timer placed **only inside the method** will miss cache hit durations. Instrument at an interceptor/adapter or outside the proxy boundary. Internal calls from within the same bean can also bypass the proxy; test instrumentation along the actual request path.

With L1 Caffeine + L2 Redis, merely declaring two `CacheManager` beans does not create an L1→L2→DB pipeline. To measure branch shares accurately, use an explicit observable cache gateway/adapter defining population and invalidation paths.

## 10. Measurement Mistakes That Make p99 Look Artificially Good

### 10.1. Dropping Timeouts and Exceptions from Statistics

If you record latency only for **successful requests**, a wave of Redis timeouts can make p99 look better because failed requests vanish from the sample.

Example:

~~~text
9,900 successful requests: 20 ms
100 requests timed out after 2 seconds
~~~

Reporting "p99 of successful requests = 20 ms" hides the experience of 100 timed-out users. Track **error/timeout rates separately**, record failed-request latencies per policy, and evaluate SLOs over all eligible requests.

### 10.2. Coordinated Omission in Load Tests

A **closed-loop** load generator sends the next request only after the previous one finishes. When the server slows down, the generator unintentionally **sends fewer requests**, relieving pressure just as the system bottlenecks; latency stats fail to reflect requests that **should have arrived** under an independent arrival rate.

This is a form of **coordinated omission**. To measure tails under target load:

- Use independent arrival-rate workloads (*open-loop*) where appropriate and supported by tools.
- Track both **offered load** and **completed throughput**, plus backlogs, timeouts, and dropped requests.
- Record end-to-end wait from scheduled send/arrival time, not merely server-side execution after acceptance.
- If the client self-throttled, never conclude the server handled target load well just because p99 looked low.

Not every test requires open-loop generation; what matters is explicitly documenting the load model and understanding how it can skew results.

### 10.3. Aggregating Heterogeneous Data

Misleading numbers include:

- **System-wide** p99 when one critical route suffers severe tail latency.
- Daily average p99 masking a 3-minute peak-hour outage.
- p99 computed from too few requests on a rare route.
- p99 measured only on warm caches, skipping cold starts, deploys, failovers, and bulk TTL expirations.
- Mean of **per-instance p99s** (not the true p99 of the combined distribution).

Always present **sample count, window, unit, error rate, and workload** alongside percentiles. If a route lacks samples for a stable p99, widen the window or report insufficient data instead of asserting certainty.

## 11. Latency SLOs: Turning Tail Behavior into a Verifiable Target

### 11.1. Example Latency SLO

An illustrative contract:

~~~text
Over 30 consecutive days:
  at least 99% of GET /products/{id}/overview
  must complete successfully in <= 150 ms
  measured at the HTTP server layer;
  timeouts/5xx must not be excluded from the good-request denominator.
~~~

If there are **1,000,000 valid requests** in the period, at most:

~~~text
1% × 1,000,000 = 10,000 requests
~~~

may fail the good condition (slower than 150 ms or errored) while still meeting 99%. This is the **error budget** under the illustrative SLO, not permission to intentionally break 10,000 requests.

Note that "p99 under 150 ms" is a latency statement, whereas "99% succeed under 150 ms" **combines both errors and latency** into a good-request ratio. Do not treat the two phrasings as interchangeable without clarification.

### 11.2. Freshness SLO Is a Separate Objective

Cutting latency by serving excessively stale data is not a win in DATA_CACHING. You can also specify:

~~~text
Freshness: 99.9% of product metadata GETs
  must not return data older than 30 seconds
  after the DB commits a relevant change,
  under clearly defined measurement conditions.
~~~

The 30-second limit is an **example**, not a module default. For checkout pricing, order-committing inventory, or revoked permissions, correctness requirements can be stricter and should not rely solely on asynchronous caches.

A system must inspect **latency SLOs, error rates, freshness/consistency, and cost** simultaneously. Never optimize p99 by removing version checks or skipping invalidation if doing so serves wrong data.

### 11.3. When to Alert?

Beyond dashboard p99, monitor:

- Percentage of requests **exceeding the SLO threshold** over 5-minute/1-hour windows and error-budget burn rate.
- p95/p99 on critical routes, sample counts, and error/timeout rates.
- Cache misses, Redis client latency, DB fallback QPS, pool wait, and retry storms.
- Invalidation event lag and stale reads violating contract.

A slight p99 uptick with low threshold-violation rate carries different severity than p99 breaching threshold with rapid error-budget burn. Use both signals to prioritize response.

## 12. Optimize by Tail Cause, Not Intuition

### 12.1. Cause → Action Matrix

| Observed Symptom | Likely Cause | Candidate Optimization | Trade-Off |
| --- | --- | --- | --- |
| p99 spikes on TTL expiry | Cache stampede, many DB loads on same key | Single-flight, TTL jitter, budgeted early refresh | Coordination, refresh overhead |
| Low L1 hit rate, high Redis GET p99 | Hot keys missing locally, network RTT | Size-bounded Caffeine L1 | Heap, coherence/invalidation |
| Many sequential Redis GETs per API | N+1 / fan-out | `MGET`, pipelining, batch projections | Payload size, Redis Cluster slots |
| Redis server fast, client p99 high | Network, pool wait, codec | Measure connection acquisition, tune topology/pool | Connection overhead, complexity |
| Redis p99 high on failover | Stale topology/redirects, timeouts/retries | Cluster-aware client, bounded retries | Occasional fail-fast |
| Sudden DB fallback QPS spike | Mass misses, evictions, broad invalidation | Admission, limiters, controlled hot-key prewarm | Preload cost |
| Specific keys have huge payloads | Serialization, bandwidth, GC | Small projections, value caps, benchmark compression | CPU, schema |
| Only one node has bad p99 | Hot shard, pod GC, AZ skew | Break down by instance/slot/node | Rebalancing keys/placement |
| Low p99, high staleness | Lost/delayed invalidation, unsynced L1 | Outbox/replay, TTL, revision guard/coherence gate | Higher RTT/metadata |
| Bad p99 on Redis timeouts | Unbounded retries, fallback flooding DB | Circuit breaker, retry budget, bulkhead | Reduced availability in some fault modes |

For updates requiring lossless invalidation, a **transactional outbox** can persist events within the DB transaction and publish over a durable channel. This adds write, publishing, and operational cost, but supports crash recovery; you must still measure **commit → invalidation lag**, retries, and duplicate events. Never drop freshness safeguards just to lower write-path p99.

### 12.2. Optimize One Hypothesis at a Time

A verifiable workflow:

1. **Confirm the issue:** which endpoint p99, over what window, slow-request share, sample count.
2. **Segment:** cache tier/path/outcome, instance/AZ, warm/cold, invalidation timing.
3. **Inspect tail request traces:** identify the critical path—Redis RTT, pool wait, DB query, codec, queue, retries.
4. **Pick one change:** e.g., batch Redis GETs or bound concurrent loaders.
5. **Hold workload equivalent:** traffic, hot-key distribution, payloads, TTL, update rate.
6. **Measure before/after:** p50/p95/p99, errors, staleness, DB QPS, Redis CPU/memory, cost.
7. **Regression test:** add failover, miss bursts, concurrent updates, and cold starts.

Any change that lowers normal-case p99 yet causes Redis timeouts to knock over the DB must be considered **incomplete**.

## 13. Analyzing Cost Alongside Tail Latency

### 13.1. Cost Is Not Just the Redis Bill

A general cost model:

~~~text
TotalCacheRelatedCost =
    Redis memory/compute/availability cost
  + network traffic / cross-zone transfer cost
  + application CPU and heap/GC cost
  + DB/source reads not avoided
  + invalidation/refresh/prewarm overhead
  + operational complexity and incident cost
~~~

This is a **budgeting framework**, not a vendor price sheet. Real costs depend on cloud/on-prem setup, region, replication topology, data volume, runtime hours, and billing models.

With Caffeine L1, Redis GETs drop while **per-JVM memory rises**. Across 20 JVMs each holding 100 MiB of entries, theoretical L1 footprint approaches 2 GiB before overhead/GC; never mistake local caches for a single shared pool of RAM.

### 13.2. Illustrative DB Load Calculation

Suppose an endpoint handles **2,000 requests/sec**:

~~~text
Baseline 95% hit rate:
    DB fallbacks ≈ 2,000 × 5% = 100/sec

After raising hit rate to 99%:
    DB fallbacks ≈ 2,000 × 1% = 20/sec

Source reads saved ≈ 80/sec
~~~

This assumes **each miss triggers one DB load**, with no stampedes/joins/batching and steady state. In reality, one miss can fire multiple queries, and retries can multiply load. Verify using **actual DB QPS and origin cost**, not hit rates alone.

### 13.3. Trade-Offs Where Reducing p99 Can Increase Cost

| Change | Can Lower p99 Because | Cost / Side Effects |
| --- | --- | --- |
| Increase Redis capacity | Cuts evictions and DB misses | Higher RAM/node costs |
| Add Caffeine L1 | Cuts RTT and Redis QPS | Heap, GC, multiple copies needing invalidation |
| Prewarm hot keys | Cuts post-deploy cold misses | Pre-reads DB, adds refresh/load budget |
| Early refresh | Cuts near-TTL miss bursts | Extra DB refreshes, coordination |
| Coalesce/aggregate values | Cuts RTT count | Payload amplification, broader invalidation |
| Replicas/caches closer to app | Lower RTT, fewer cross-zone hops | Replication/cost, consistency, and failover |
| More retries | Masks transient errors | Stretches p99, adds load on slow sources |

Decide along the **performance–cost–freshness frontier**: no single setting fits every workload. If adding Redis memory only helps p50 while p99 remains bound by DB queries/timeouts, RAM spend misses the real bottleneck.

### 13.4. Include Staleness and Errors in Cost Reporting

Never declare a setup "cheapest" simply because it skips all invalidation, uses huge TTLs, and achieves near-100% hit rate. Account for the **business value of correctness**, stale-data incidents, and operational remediation time. These costs are not always easy to price directly, but remain firm design constraints.

## 14. Practical Triage Scenario: p99 Spikes During Cache Refresh

Suppose after a deploy, dashboards show:

~~~text
API mean:             12 ms -> 14 ms
API p99:              80 ms -> 900 ms
Caffeine L1 hit rate: 92% -> 65%
Redis L2 hit rate:    90% -> 72% (on lookups reaching Redis)
DB load QPS:          60 -> 450
Redis timeout rate:   rises when batch refills run
~~~

All numbers are **completely hypothetical**, intended for reasoning practice.

### 14.1. Do Not Jump to Conclusions from the Mean

The mean rose only 2 ms while p99 surged dramatically. This suggests **a small subset of requests** hit a much slower path rather than every request slowing down. Falling L1 hit rate and rising DB load QPS are strong clues to investigate.

### 14.2. Plausible Hypotheses

- Post-deploy, each JVM has an empty Caffeine L1, sending heavy read volume to Redis.
- A wave of Redis keys expired together because they were populated at the same time.
- Overly broad preloading caused Redis to evict hot keys.
- Each JVM has local single-flight, but lacks **cluster-wide** loader coordination.
- Redis/DB retries further overload an already slow source.

Do not assume every hypothesis is true. Gather evidence from traces and path-segmented histograms.

### 14.3. Verification Sequence

1. Compare p99 by **route, instance, AZ, and hit/miss path**.
2. Inspect DB pool wait, query p99, Redis client latency, and server command time.
3. Look for spikes in `expired_keys`, `evicted_keys`, cache misses, and `load_inflight`.
4. Check whether one hot key triggers concurrent loaders across multiple JVMs.
5. Try throttling prewarms, enforcing a global load budget, or applying appropriately scoped single-flight.
6. Re-observe p99, DB QPS, error rate, stale reads, Redis memory, and API throughput.

### 14.4. Post-Fix Verification

If p99 drops from 900 ms back to 90 ms and DB QPS declines, that is encouraging—**yet still verify**: was Redis fallback dangerously bypassed, were timeouts dropped from the histogram, did stale cache hits climb, and was user traffic truly equivalent?

## 15. Designing Meaningful Tail-Latency Experiments

### 15.1. Environment and Workload Setup

Build a Spring Boot API backed by **Caffeine L1, Redis L2, and a DB** with:

~~~http
GET   /products/{id}
GET   /products?ids=42,43,44
PATCH /products/{id}/price
~~~

Shape key popularity with **hot keys**, warm keys, and cold keys. Keep data versions and serializers identical when comparing configurations.

Start with four modes:

| Configuration | Observation Goal |
| --- | --- |
| A: No cache | Measure baseline DB latency/QPS and source limits |
| B: Redis L2 cache-aside | Measure hit gains, RTT, and miss fallback |
| C: Caffeine L1 + Redis L2 | Measure RTT reduction and heap/invalidation costs |
| D: C + batching + stampede protection | Measure fan-out gains and miss-burst p99 improvements |

### 15.2. Load Phases to Measure Separately

1. **Warm-up:** let JVM, JIT, connection pools, and Redis/DB stabilize; isolate warm-up metrics from steady-state when measuring steady-state.
2. **Steady-state:** hold QPS and key distribution steady; capture histograms and traces.
3. **Burst:** briefly spike arrival rate to check queues, headroom, and timeouts.
4. **TTL boundary:** expire many keys close together; measure miss bursts and stampedes.
5. **Deploy/cold start:** start multiple JVMs; measure early p99 while L1 is cold.
6. **Network impairment:** add RTT and jitter/loss in test environments.
7. **Redis failover/timeout:** inspect retry budgets, circuit breakers, and DB overload.
8. **Concurrent updates:** writer commits/invalidates while a loader is in flight; verify stale-fill protection.
9. **Soak test:** run extended tests to catch memory growth, GC, eviction, and p99 drift.

### 15.3. Measure Both Quantities and Sample Confidence

A results table should track:

| Metric | A | B | C | D |
| --- | --- | --- | --- | --- |
| Offered requests/s | Measure | Measure | Measure | Measure |
| Completed requests/s | Measure | Measure | Measure | Measure |
| Samples, error/timeout rate | Measure | Measure | Measure | Measure |
| API p50/p95/p99/p99.9 | Measure | Measure | Measure | Measure |
| Share of requests slower than 150 ms | Measure | Measure | Measure | Measure |
| L1/L2 hit/miss by path | Measure | Measure | Measure | Measure |
| Redis client GET RTT, pool wait | Measure | Measure | Measure | Measure |
| DB QPS, query p99, pool saturation | Measure | Measure | Measure | Measure |
| Cache memory, eviction, CPU/GC | Measure | Measure | Measure | Measure |
| Stale reads exceeding SLO | Measure | Measure | Measure | Measure |
| Redis round trips/API | Measure | Measure | Measure | Measure |

The "Measure" cells are intentionally blank; never treat illustrative figures from earlier sections as real benchmarks. If p99.9 on a route lacks enough samples, record **insufficient data** instead of extrapolating from a handful of requests.

### 15.4. Failure Scenarios to Verify

| Injected Fault | What to Verify |
| --- | --- |
| Occasional 100 ms slow Redis GETs | Endpoint p99, timeouts, and pool wait reflect accurately |
| Redis down | Fallback does not trigger cache stampedes/DB overload |
| Replace 10 sequential GETs with MGET | Round trips drop within Cluster constraints |
| Hot key TTL expiry under 200 concurrent requests | Single-flight/limits reduce duplicate DB loads |
| L1 misses invalidation | Does not serve stale data beyond freshness contract |
| Reader loads rev10, writer commits rev11 and evicts | Guard rejects putting rev10 after invalidation |
| DB replica lag | Does not populate snapshot below required revision |
| Network loss and retries | Retries stay within request deadline |
| One Redis shard hot, others normal | Per-node/slot metrics detect load skew |
| Multiple JVMs prewarming simultaneously | Global load budget keeps DB QPS bounded |

Race tests should coordinate ordering via latches/barriers rather than arbitrary `Thread.sleep` delays. For Spring integration tests, remember `@Transactional` test methods typically roll back at test end; `AFTER_COMMIT` listeners will not fire without a **real commit**.

## 16. Hands-On Exercise and Self-Assessment Questions

### Hands-On Exercise: Explain a Bad p99 with Evidence

Suppose an API shows:

~~~text
Mean = 5 ms
p50  = 1 ms
p95  = 7 ms
p99  = 250 ms
Timeout rate = 0.3%
Caffeine L1 hit rate = 95%
Redis L2 hit rate on L1 misses = 70%
~~~

Build a branch-share table for 100,000 requests, estimate Redis touches and DB fallbacks **prior to retries/stampedes**, and propose a trace/histogram setup to pinpoint what causes the tail.

Branch estimation hint:

~~~text
P(L1 hit) = 95%
P(L1 miss) = 5%

P(L2 hit over total) = 5% × 70% = 3.5%
P(DB fallback before retries) = 5% × 30% = 1.5%

Over 100,000 requests:
  95,000 L1 hits
   3,500 L2 hits
   1,500 DB fallbacks
~~~

These figures are **estimates based on the given rates**, insufficient to conclude all timeouts or all p99 requests are DB misses. Measure in practice because network faults, queueing, retries, multiple DB queries per miss, and other dependencies also contribute.

**A practical report must include:** end-to-end measurement scope; sample/timeout counts; API and Redis/DB histograms; hit/miss branch shares; p99 request traces; proposed change; before/after benchmarks; Redis/DB/L1 costs; and proof that stale reads did not rise.

### Self-Check Questions

- Why can Configuration A with a 4.698 ms mean be worse for p99 users than Configuration B with an 8 ms mean?
- Is p99 the average of the slowest 1% of requests?
- Why can a 98% hit rate still yield p99 = 180 ms?
- Does `p99(Redis GET) + p99(DB query)` equal API p99?
- Why can an API calling 10 dependencies carry much higher tail risk than one calling a single dependency?
- When Redis server processes GET in 0.5 ms while the client measures 15 ms, what components must be checked?
- Why does `MGET` differ from pipelining, and how does Redis Cluster complicate key grouping?
- Which RTTs does expanding Caffeine L1 eliminate, and what consistency risks does it introduce?
- Why can you not average per-JVM p99s to compute fleet-wide p99?
- If you measure latency only for successful requests, what happens to metrics as timeouts spike?
- What is coordinated omission, and why can closed-loop benchmarks look good while the server is congested?
- Can a cache stampede spike p99 even when hourly means and hit rates look healthy?
- Why can raising TTL to reduce misses violate a freshness SLO?
- Which metrics show whether a p99 improvement is **truly** worth the added RAM/Redis/network cost?

**Conclusion:** In **DATA_CACHING**, optimizing for **averages** is not enough to protect the slowest requests' experience. Tail latency stems from DB miss paths, network round trips, fan-out, queueing, retries, cache stampedes, and multi-tier distribution. Measure p95/p99/p99.9 with properly scoped histograms, use traces to find the critical path, keep timeouts/errors and freshness inside your evaluation, and compare changes across **latency SLOs, DB QPS, Redis/network cost, RAM, and correctness**. A successful cache keeps tail latency, source load, and costs within budget **without returning wrong or stale data**.
