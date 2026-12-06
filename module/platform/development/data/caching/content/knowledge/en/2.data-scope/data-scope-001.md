# Identifying Bottlenecks Before Deciding to Add a Cache

> **Chapter:** Data Scope · **Module:** DATA_CACHING

A cache can reduce latency and cut down calls to the data source, but it is only effective when it eliminates work that is **genuinely expensive, repetitive, and reusable**. If an API is slow due to missing indexes, transaction locks, connection contention, or an external service, immediately adding Redis or Caffeine may merely mask the symptom while introducing stale data, capacity, invalidation, and operational challenges.

This lesson shows how to use metrics to identify bottlenecks, scope the data worth caching, and make verifiable decisions **before** implementing Spring Cache, Caffeine, or Redis.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Set measurable latency and system load targets for an API or data read path.
2. Distinguish **where time is spent** from **the root cause of a bottleneck** using metrics, distributed tracing, and data from the origin store.
3. Evaluate direct optimization options before introducing a caching layer.
4. Estimate access repetition, achievable hit ratio, capacity, and data freshness requirements.
5. Design a before/after comparison experiment with clear acceptance or stop criteria.

## 2. Why Not Start with "Should We Use Redis or Caffeine?"

Consider an API `GET /api/products?category=42` with a p95 of 480 ms during peak hours. There are at least five possibilities:

| Actual Cause | First Measure to Consider | Is Caching Immediately Appropriate? |
| --- | --- | --- |
| Database query scans many rows due to a missing index | Inspect execution plan, check indexes and SQL query | Not yet; fixing the query can solve the root cause |
| A single request issues dozens of SQL queries due to an N+1 problem | Batch fetch, join, or redesign the query | Not yet; a cache may hide the N+1 problem |
| CPU spends significant time building the same unchanged result | Optimize algorithm, profile CPU, consider reusing results | Possibly, if inputs repeat |
| DB connections or queues are saturated | Measure wait time, inspect pools, limit concurrency and load | Only if the cache eliminates enough origin accesses |
| External service has variable latency | Timeouts, retry limits, coordinate with the provider | Possibly, if the data contract allows returning stale results |

Adding a cache also introduces lookup time, network transfer, serialization/deserialization, memory usage, miss-handling logic, invalidation, *cache stampede* risk, and the risk of incorrect or insufficiently fresh data. Therefore, **"a slow API" is a symptom, not proof that a cache is needed**.

## 3. Defining the Right Targets and Measurement Scope

### 3.1. Start from User Behavior

For example, a team operating a product catalog system sets an illustrative target:

- For `GET /api/products`, **p95 ≤ 300 ms** at a peak of 120 requests/second, with a server error rate below 1%.
- The catalog can be updated; displayed content must reflect changes within at most 60 seconds.
- Requests are segmented by query type (listing, detail, search), tenant, and input group. Do not draw conclusions based on a single system-wide average.

Three groups of metrics should be tracked together:

| Group | Example Measurements | Meaning |
| --- | --- | --- |
| Experience | End-to-end p50, p95, p99; errors; timeouts | How much latency and failure users experience |
| Traffic | Requests/second, endpoint distribution, read/write ratio, concurrent requests | Whether current and peak inputs are representative |
| Resources | CPU, RAM, GC, thread pool, connection pool, DB CPU/I/O, query count, lock wait time | Which resource is saturating or forming queues |

**p95 = 480 ms** means roughly 95% of requests in the measured set complete in at most 480 ms; the remaining 5% take longer. p95 does not mean every request takes 480 ms, and it **does not equal the sum of the p95s of individual dependencies**.

### 3.2. Trace the Request Path

~~~text
Client
   |
Gateway / Load balancer
   |
Spring Boot API
   |-- Parse, validate, authorize
   |-- Business logic
   |-- Database queries --------> PostgreSQL
   |-- Search / remote calls ---> External services
   |-- Serialize response
   |
Response
~~~

On the trace of an individual slow request, locate the step on the **critical path**: if you reduce the duration of that step, does the response time decrease accordingly? Two parallel calls taking 150 ms each do not necessarily add up to 300 ms of total latency. Parent and child spans also overlap in duration; do not simply add their lengths together.

A single trace might show:

| Step in Slow Request | Observed Duration |
| --- | ---: |
| Entire request | 450 ms |
| Waiting for DB connection | 8 ms |
| A product query | 330 ms |
| Building DTO and serializing | 35 ms |

This trace shows that the DB query is worth investigating first; it **does not prove** that caching is the solution. You need to inspect multiple traces across different times and request groups, as well as aggregated DB metrics.

## 4. Gathering Evidence Systematically

### Step 1 — Establish a Reproducible Baseline

Record the application version, resource configuration, test dataset, load pattern, read/write ratio, common request parameters, and measurement window. Sample both normal daily traffic and peak hours; compare runs that share the same load characteristics. For controlled tests, you might run each load level for 15–30 minutes after the system stabilizes, though the actual duration must cover enough samples and the system's load cycles.

Distinguish between **cold** state (before warming up the JVM, DB buffers, or cache) and **warm** state. Never compare warm results of one approach against cold results of another.

### Step 2 — Observe Requests and Dependencies

In a Spring Boot application, you can use Micrometer/Actuator and tracing (e.g., OpenTelemetry) to collect:

- HTTP latency histograms by route template, status, and method.
- Spans for requests, SQL statements, and outbound calls, with start/end timestamps and errors.
- In-flight request counts, DB connection wait time, active connections, and thread pool queues.

An **illustrative** configuration to expose HTTP histograms via Prometheus (requires Actuator and the Prometheus registry dependency matching your Spring Boot version):

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Reference PromQL queries, assuming the emitted metric is `http_server_requests_seconds` and the route label is `uri="/api/products"`:

~~~promql
# p95 request latency over a 5-minute window
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{uri="/api/products"}[5m])
  )
)
~~~

~~~promql
# Requests per second
sum(rate(http_server_requests_seconds_count{uri="/api/products"}[5m]))
~~~

~~~promql
# 5xx response rate (only evaluate when traffic volume is sufficient)
sum(rate(http_server_requests_seconds_count{uri="/api/products",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count{uri="/api/products"}[5m]))
~~~

Metric names, route labels, and histogram enablement depend on your observability library versions. Check the actual output at `/actuator/prometheus` before applying these queries. Low request counts cause p95/p99 to fluctuate sharply; do not treat a single 5-minute window as sufficient proof for every system. Limit high-cardinality labels; never put user IDs, tokens, or full query strings into metric labels.

### Step 3 — Investigate the Data Source

When traces indicate the DB is where time is spent, check all of the following simultaneously:

1. **Call count:** How many SQL queries does one request execute? Is there an N+1 problem?
2. **Per-query cost:** Execution plan, rows scanned/returned, sorts, temp data, buffer hits/reads.
3. **Waits:** Locks, I/O, connection pool, long-running transactions.
4. **Concurrency scaling:** Does latency spike sharply as concurrent requests increase?

For PostgreSQL, for example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name, price
FROM product
WHERE tenant_id = 17
  AND category_id = 42
  AND active = TRUE
ORDER BY updated_at DESC
LIMIT 20;
~~~

If the plan shows scanning/sorting many rows just to return 20 products, consider an index aligned with the filter and sort predicates, proper pagination, or rewriting the query. Re-verify the plan and execution time after making changes. `EXPLAIN ANALYZE` **actually executes the query**, so control the cost of the statement when running it in production.

If application CPU is high, use a profiler to distinguish business computation, JSON encoding, GC, and contention; if slowness comes from downstream, analyze wait times, retries, and timeouts. Do not conclude "the DB is the bottleneck" just because the DB is the biggest box on the architecture diagram.

### Step 4 — Distinguish Root Cause from Where Symptoms Appear

| Measured Signal | Verification Question | Action Before Caching |
| --- | --- | --- |
| SQL is slow even under low load | Scan? Sort? Missing index? Returning excess columns? | Optimize SQL, indexes, and schema |
| Individual SQL is fast, but one request runs many queries | N+1 or duplicate calls? | Batch/join, consolidate reads |
| High connection wait despite fast queries | Pool saturated? Transactions holding connections too long? | Shorten transactions, check pool/load limits |
| High application CPU | Which function consumes CPU? Recomputing identical data? | Optimize algorithm, then consider memoization/cache |
| App slows down when downstream fails | Cascading retries? Missing timeouts? | Fix timeouts, retries, circuit breakers |
| DB I/O grows proportionally with reads of the same records | Are many requests repeatedly reading unchanged data? | Good candidate to **evaluate** caching |
| Slowness is mainly on write operations | Locks, transactions, log/disk? | Optimize writes; a read cache usually does not fix this bottleneck |

High CPU on a resource is not enough to conclude it is the bottleneck: observe **the relationship between load, wait time, and throughput**. If increasing load barely increases throughput while queues grow and latency spikes, saturation is occurring. By Little's Law, in a steady state, the number of requests in the system is approximately **throughput × residence time in the system**; longer wait times drive up concurrency.

## 5. Scoping the Cacheable **Data Scope** Properly

Once you locate the expensive step, the next question is not "should we cache the whole endpoint?", but rather: **which inputs and results may be shared, repeat frequently enough, and have a clear lifecycle?**

### 5.1. Find the Repeatedly Accessed Key Set

A cache hit only occurs when a new request accesses the same **logical key** as cached data that is still valid. Therefore, over the same time window, measure:

- Read count versus distinct keys; what percentage of traffic the top keys account for.
- Distribution by endpoint, tenant, filter, pagination, locale, and data version.
- Write/update frequency of heavily read records.
- How many keys are accessed again **before TTL expires**, not just total duplicates across an entire day.

For example, 10,000 requests hitting 9,500 distinct keys within a window—where most keys appear only once—will struggle to achieve a high hit rate. Conversely, 10,000 requests concentrated on 200 popular product IDs have far greater reuse potential, provided the data changes infrequently and capacity is sufficient.

To inspect key distribution, prefer aggregated key statistics or protected fingerprints rather than logging raw personal data or tokens.

### 5.2. Define Correctness Boundaries for Each Result

A result that appears to share the same URL may differ by access permissions, tenant, customer-specific pricing, inventory, or timestamp. Omitting a critical dimension from the cache key can leak another user's data.

| Data Type | Questions Before Caching | Initial Assessment |
| --- | --- | --- |
| Public catalog metadata, rarely updated | How stale can it be? Are there update events? | Usually easy to experiment with |
| Frequently read product details | Do price and inventory need to be fresher than descriptions? | Can split fields/read paths by freshness |
| Search results with many filters and pagination | How many combinations repeat? What is the key set size? | Risk of low hit rate and high memory usage |
| User/tenant-scoped profile | Does the key include authorization context? What happens on permission revocation? | Only consider with strict isolation and invalidation |
| Balances, quotas, authorization decisions | What is the consequence of wrong/stale data? Is immediate consistency required? | Prioritize correctness; do not cache by default |

For each candidate, document at least: **stored data, key components, estimated size, repetition level, authorized consumers, acceptable staleness threshold, update events, and invalidation rules**. TTL only bounds age since write; TTL does not guarantee that origin changes are reflected immediately.

### 5.3. Distinguish Cache Deployment Locations

- **Caffeine (in-process):** Eliminates a network hop, suits small working sets and very hot per-instance reads; each instance keeps its own copy, making synchronized invalidation harder.
- **Redis (shared/distributed):** Shares data across instances, supports TTL and rich data structures; still incurs network latency, capacity limits, and operational overhead.
- **Spring Cache:** An abstraction to apply caching around application calls; the underlying provider can be Caffeine or Redis. Annotations do not replace decisions about keys, freshness, and access control.

Choose the technology **after** data scope and consistency requirements are clear; this lesson uses these options only to clarify costs and boundaries, without implementing them yet.

## 6. Estimating Benefits Quantitatively

### 6.1. Average Latency Model

Suppose a read request has:

- `T_other = 70 ms`: authentication, processing, and serialization.
- `T_origin = 210 ms`: reading data from the origin.
- `T_cache = 4 ms`: cache lookup on both hits and misses.
- `h = 0.80`: expected hit rate across eligible requests.

If a miss reads from the origin as before and cache write cost is temporarily ignored, a simple model is:

~~~text
T_before ≈ T_other + T_origin
         ≈ 70 + 210 = 280 ms

E[T_after] ≈ T_other + T_cache + (1 - h) × T_origin
           ≈ 70 + 4 + 0.20 × 210 = 116 ms
~~~

This is an **average** estimate, not a guarantee that p95 drops to 116 ms. When misses account for 20% of requests, miss requests can still dominate the p95/p99 tail; cold starts, simultaneous expirations, cache write time, and lock contention can also push tail latency up. Measure the actual latency distribution.

If only 30% of request time comes from the eliminable segment, overall improvement will remain bounded even if that segment becomes dramatically faster (the idea behind Amdahl's Law). Prioritize segments on the critical path with substantial weight.

### 6.2. Estimating Origin Load Reduction

If the system handles 120 requests/second, 70% of requests pass through the target read path, and that path achieves an 80% hit rate, the number of origin reads avoided is approximately:

~~~text
120 × 0.70 × 0.80 = 67.2 reads/second
~~~

This calculation assumes each eligible request previously caused one origin read and each hit replaces that read. It does not apply directly if a single request runs multiple queries, bypasses the cache, or traffic increases because the system becomes faster.

Also check capacity costs. For instance, 100,000 entries × 2 KB payload = roughly **200 MB of raw data**; you must also add keys, metadata, storage structures, fragmentation, headroom, and replicas. High-cardinality data can fill the cache while yielding few hits.

### 6.3. Break-Even Point

A cache is worthwhile if **measured net benefits** (latency, DB load, throughput headroom) outweigh total costs (lookups, writes, memory, operations, synchronization, and data staleness). For very cheap read paths or low hit rates, adding a cache layer can actually make the system slower.

To estimate hit rate before rollout, analyze key frequency distributions from redacted logs, or run a **shadow key counter** that only records hit/miss statistics within the TTL window without serving cached values. Results still need validation under real traffic.

## 7. Deciding Between "Optimize the Origin" and "Add a Cache"

| Criterion | Favors Optimizing Origin First | Favors Controlled Cache Experiment |
| --- | --- | --- |
| Queries | Large scans, N+1, redundant sorts, wrong indexes | Queries are already sound, but repeated reads consume heavy resources |
| Key frequency | Most keys are accessed only once | Hot key subset is accessed repeatedly within TTL |
| Freshness | Every update must be visible immediately | Clear staleness bound or reliable invalidation exists |
| Access control | Keys struggle to capture security context | Data sharing scope and keys are well-defined |
| Capacity | Large working set, low storage value | Working set fits capacity and hit rate is high enough |
| Measured outcome | p95 meets SLO after fixing queries | SLO/origin load still misses target after reasonable optimization |

There is no universal "good" hit rate threshold for every product: a 30% hit rate can be worthwhile for a very expensive computation, while a 90% hit rate is unacceptable if stale results are disallowed.

**Decision example:** `GET /api/products` has a p95 of 480 ms because the query scans many rows and sorts them. After fixing the query and evaluating indexes, p95 drops to 250 ms at the same 120 requests/second, with errors and resources within bounds. Against a 300 ms SLO, **no cache is needed yet**. Only if p95 remains high after optimization due to thousands of repeated reads on 200 nearly static records should you proceed to test caching that record group.

## 8. Small Experiment Before Scaling Out

A meaningful experiment must answer: "Does this cache fix the right bottleneck at an acceptable cost and risk?"

1. **Lock the baseline:** Keep workload, dataset, configuration, instance count, load level, and observation window comparable; record p50/p95/p99, throughput, errors, DB queries/s, CPU, and connection wait.
2. **Pick one candidate:** For example, cache only public product metadata rather than the entire response containing personalized pricing or real-time stock.
3. **Define behavior:** Keys include tenant/locale/version where needed; validity duration; invalidation rules; handling of misses, cache failures, and concurrent misses. When many requests miss the same key simultaneously, a **cache stampede** can overload the origin.
4. **Run controlled comparison:** Use the same traffic distribution, test at small scale with a clear feature flag/toggle; measure both cold and warm periods.
5. **Evaluate results:** Beyond hit rate, inspect p95/p99, queries actually eliminated, memory, errors, stale reads, and error rate when the cache is unavailable.

Sample evaluation table (the thresholds below are **examples** only and must be adjusted to real SLOs):

| Metric | Before Test | Acceptance Criteria |
| --- | --- | --- |
| API p95 at 120 req/s | 380 ms | ≤ 300 ms |
| API p99 | 850 ms | Does not degrade due to stampede/timeouts |
| DB reads/s for cached segment | 90 | Significant reduction, verified at DB |
| 5xx errors | 0.2% | < 1%, no abnormal spikes |
| Data staleness | Direct origin reads | Within committed product bounds |
| Memory/cache eviction | None yet | Within budget and no thrashing |

If hit rate is lower than expected, responses have wrong context, data exceeds staleness limits, p99 degrades, or system errors increase, stop the experiment and revisit the measured root cause. A dashboard showing a high hit rate is **not enough** to declare success if DB load, latency, or correctness did not improve.

## 9. Case Study Exercise

Consider four flows with the following illustrative numbers (latencies are endpoint p95s; dependency times are signals requiring further inspection):

| Flow | Observed Data | First Investigation Step |
| --- | --- | --- |
| A. `GET /products/{id}` | 150 req/s; 70% of reads target 5% of products; metadata changes daily; high DB resource usage | Check query plan, measure repetition within TTL, evaluate metadata caching |
| B. `GET /search?q=...` | 50 req/s; 95% of query combinations occur only once; high p95 when search index is busy | Optimize search/index and load handling first |
| C. `POST /checkout` | p95 650 ms; in traces, external payment call takes 520 ms | Timeout/retry tuning and downstream coordination; do not cache payment results |
| D. `GET /orders` | p95 500 ms; one request executes 45 small queries | Find and fix N+1, then re-measure |

**Question:** Which flow should be prioritized for **cache evaluation** after basic checks? What additional data do you need before deciding?

**Suggested Answer:** Flow A has the strongest signal due to heavy read repetition and infrequently changing metadata; before implementing, inspect the query plan, determine which tenant/context dimensions belong in the key, measure hit rate within TTL, estimate size, identify update events, and confirm acceptable staleness. Flow B has high cardinality so hit rate would likely be low; Flow C sits in a result-sensitive dependency; Flow D has an N+1 issue that must be fixed at the source first. No flow should be given a cache based solely on a single p95 number.

## 10. Decision Sheet for Project Use

Complete the following items before proposing a cache in a design review:

~~~text
Endpoint / read flow:
SLO (p95/p99, error rate, peak load):
Baseline and measurement conditions:
Time-consuming segment on critical path:
Evidence from trace / metrics / query plan:
Origin optimizations attempted and results:
Candidate data or computation:
Logical key (tenant, permissions, parameters, version...):
Key repetition within TTL; expected hit rate:
Origin reads/computations avoidable:
Working set size and memory budget:
Staleness limit, invalidation events, impact of wrong data:
Miss, stampede, and cache-layer failure handling:
Experiment criteria and stop conditions:
Decision: optimize origin / trial cache / do not cache
~~~

Once this sheet contains concrete numbers, subsequent choices around Caffeine, Redis, Spring Cache, TTL, eviction, and invalidation strategies will be grounded in **verified data scope and operational goals**. Core principle: **measure → identify root cause → optimize origin → check data repetition → trial cache → re-measure**.
