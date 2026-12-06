# Observing Hotspots by Cache Region or Key Group

> **Module:** DATA_CACHING · **Chapter:** Observability

An online learning platform runs 12 Spring Boot instances, each using Caffeine L1, Redis Cluster as L2, and PostgreSQL as the data source. The global dashboard reports a **96% cache hit ratio**, so the team assumes the cache tier is healthy. Yet `GET /api/public/courses?category=42` sees p99 climb from 45 ms to 1,800 ms, a Redis primary on one shard hits high CPU, and the database runs heavy queries on the `courses` table. Other cache regions stay fine. Looking closer, 10 query-result keys under that same category repeatedly expire or get invalidated on every `popularity_score` update; some JSON values are also huge, turning network and serialization into bottlenecks.

You cannot solve this with a single system-wide hit ratio. You need to know **which cache region**, **which key group**, **which operation**, **which instance/tier/shard**, and **which invalidation or refresh path** is creating load and latency. That is the purpose of *hotspot observability*.

In the **DATA_CACHING** module, we learn to design caches that cut latency and source load while controlling correctness, freshness, and capacity: cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching with Caffeine, Redis, and Spring Cache. This lesson focuses on **identifying, classifying, measuring, and remediating hotspots by cache region or key group**, linking cache signals to Redis Cluster, databases, request latency, consistency, and operational cost.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **cache region/cache name**, **namespace**, **key group**, **hot key**, **hot shard/slot**, and **hot query family**.
2. Recognize multiple hotspot types: read QPS, miss storms, large keys/values, eviction churn, TTL synchronization, write/invalidation fan-out, and tenant skew.
3. Compute **L1, L2, and end-to-end hit ratios**, source load amplification, load cost, and rates using proper denominators.
4. Design bounded-cardinality metric labels by cache family, operation, tier, and group class without logging raw keys or sensitive data.
5. Use Caffeine stats, Spring Cache/Micrometer, Redis `INFO`/commandstats/latency/`SLOWLOG`, and cluster signals within each source's true limits.
6. Build group classifiers, bounded top-K estimation/sampling, dashboards, alerts, and privacy-preserving drill-downs.
7. Trace a hotspot from API p99 → JVM L1 → Redis L2/shard → source → invalidation pipeline.
8. Select appropriate load-mitigation techniques: cache key normalization, TTL jitter, single-flight, controlled key splitting/replication, batching, and narrowed invalidation.
9. Test observability and fault/load scenarios, separating correlation from causation.
10. Build a triage runbook and prove effectiveness with before/after numbers rather than Redis hit counts alone.

## 2. Terminology: Cache Region, Namespace, and Key Group

| Concept | Meaning | Example | What to observe |
| --- | --- | --- | --- |
| **Cache region/cache name** | Logical set of entries managed under one application policy | `courseDetailsV4`, `categoryPagesV3` | Hit/miss/evict/latency by family |
| **Namespace/prefix** | Key naming convention in the provider | `course-page:v3:...` | Bytes/QPS per prefix if instrumented |
| **Key group** | Set of keys sharing business dependencies/patterns | `category=42`, `sort=popular`, `tenantTier=premium` | Skew, churn, invalidation fan-out |
| **Hot key** | One key receiving unusually high requests or bytes | First page of a popular category | QPS, p99, payload bytes |
| **Hot query family** | Many key variants serving the same query domain | Course search pages | Miss/source QPS, cost |
| **Hot shard/slot** | Load concentrated on a Redis Cluster partition | One primary showing high command latency | CPU, network, ops/s, slot mapping |
| **Cold key/group** | Rarely accessed, bloated, or churning | Page 100 of a rare filter | Memory efficiency, admission |
| **Invalidation hotspot** | Group continuously deleted or generation-bumped | Category updating popularity every second | Evictions/s, generation churn |

**Cache region** is a logical unit in the application framework; **Redis Cluster shard** is a physical unit. One region can spread across many shards; multiple regions can also land on one shard. Never assume "hot region" = "one hot Redis node" without checking key→slot distribution.

### 2.1. Example Key Hierarchy

~~~text
service: DATA_CACHING
cache region: courseSearchPagesV4
namespace: course-search:v4
tenant class: large
query family: public-course-search
group class: category-page
group id (internal, not metric label): tenant17/category42
specific key: course-search:v4:t17:category42:popular:p0:s20:g31
Redis Cluster slot: derived from key/hash tag
Redis primary: node owning the slot at measurement time
~~~

In metrics, stick to **region + group class + operation + tier + outcome**. To inspect specific categories, use **bounded top-K diagnostics** with access controls and retention instead of pushing millions of category IDs into Prometheus labels.

### 2.2. Not Every Namespace Maps 1:1 to a Region

A `RedisCacheManager` may build keys from cache names/prefixes, while a custom `StringRedisTemplate` uses another scheme. Caffeine L1 has no Redis prefix when its key is a `CatalogKey` object. Define a **shared taxonomy** at the application boundary instead of parsing raw Redis strings to guess cache families.

### 2.3. Same Key Name, Different Workloads

A value can be loaded by user requests, warm-up schedulers, retry workers, or invalidation listeners. Separate `cause=USER_READ / PREWARM / REFRESH / RECONCILE` via a small enum; otherwise dashboards mistake intentional warm-up for user traffic.

## 3. A "Hotspot" Means More Than High GET Counts

A key getting 10,000 GET/s with a 99.99% Caffeine hit on a 200-byte value is cheap. A group getting only 100 GET/s that constantly misses and runs 500 ms DB queries is a hotspot damaging p99 and cost. Track at least five dimensions:

1. **Frequency:** operations/s and request share per region/group.
2. **Latency:** p50, p95, p99 for L1, L2, source load, serialization, and overall endpoint.
3. **Volume:** bytes/value, total retained bytes, key counts, network bandwidth.
4. **Churn:** expirations, evictions, invalidations, generation bumps, refreshes, and writes.
5. **Impact:** DB QPS/CPU, rate limits, timeouts/errors, users/tenants, correctness/freshness.

### 3.1. Hotspot Types and Signals

| Type | Signature | Likely causes | Corroborating signals |
| --- | --- | --- | --- |
| **Read-hot key** | One key gets most GETs | Homepage / top category | GET/s, L1 share, Redis network |
| **Miss-hot group** | High misses/s, low hit ratio | Short TTL, non-canonical keys | Source QPS, miss entropy |
| **Big-value hotspot** | Fewer GETs yet huge bytes/s | Large JSON snapshot/page | Serialization p99, network |
| **Memory-hot cold group** | Lots of bytes, few hits | Too many variants, long TTL | Bytes/key, evictions, admission |
| **Invalidation-hot group** | Continuous evicts/bumps | Hot updates, overly broad group | Event QPS, invalidation lag |
| **Expiry hotspot** | Periodic miss bursts | Synchronized TTLs or batch preload | Time-series expiry/miss spikes |
| **Hot shard/slot** | One node high CPU/network | Hash-slot skew or coarse hash tags | Per-node ops/s, slot distribution |
| **Stampede hotspot** | Sudden miss spike, duplicate loads on one key | Missing single-flight, timeouts, deploy | Concurrent loaders, DB pool wait |
| **Error hotspot** | Timeouts isolated to one group/tier | Big key, network, dependency | Error class, p99, commandstats |
| **Consistency hotspot** | Stale reads after updates | Event lag, old L1 pointers, replica lag | Source revision, lag, stale fills |

**Multiple types can occur simultaneously.** A hot category invalidated every time a course is published can be a read hotspot, miss hotspot, and DB/Redis network storm all at once.

## 4. Ask the Right Questions Before Drawing Dashboards

~~~text
T1. Which endpoint or tenant class is actually slow or expensive?
T2. Which cache region/family sits on that request path?
T3. Is the hotspot high GETs, high misses, big values, or invalidations?
T4. How much traffic is L1 still absorbing before Redis?
T5. Is L2 hot in a specific namespace or on a specific node/slot?
T6. Which queries is the source loading, and with how many concurrent loaders?
T7. Is the system returning stale/wrong-version data or errors?
T8. After a fix, did p99/cost/freshness improve without simply shifting load?
~~~

A chart saying "Redis hits: 1 billion" answers none of these. Dashboards must link **business route → cache region → key group → tier → physical resource → source**.

### 4.1. Prioritize User Impact

If one region accounts for 60% of Redis operations at a 2 ms p99 without hurting critical endpoints, while another accounts for 5% of commands where every miss triggers a 1-second query, do not optimize the largest region by command count when your goal is cutting p99 and cost on critical workloads.

### 4.2. Observe Before Intervening

Changes like raising TTLs, splitting keys, invalidating whole groups, or moving slots can worsen staleness, memory pressure, or push load elsewhere. Gather a baseline first, state a hypothesis, canary it, measure impact, and roll back if correctness or source budgets degrade.

## 5. Hit Ratios Need Explicit Denominators

Let \(R\) be cache-eligible requests; in L1, \(H_1\) hit and \(M_1\) miss. Among L1 misses, Redis L2 gets \(H_2\) hits and \(M_2\) misses. Ignoring errors and bypasses for simplicity:

\[
R = H_1+M_1,\quad M_1=H_2+M_2.
\]

L1 hit ratio:

\[
h_1 = \frac{H_1}{H_1+M_1}.
\]

L2 **conditional hit ratio**:

\[
h_2 = \frac{H_2}{H_2+M_2}.
\]

End-to-end cache hit ratio:

\[
h_{\mathrm{end}}=\frac{H_1+H_2}{R}
 = h_1+(1-h_1)h_2.
\]

If \(h_1=0.80\) and \(h_2=0.90\):

\[
h_{\mathrm{end}}=0.80+0.20\times 0.90=0.98.
\]

The system has **98% end-to-end cache hits**, yet **10% of requests reaching Redis L2 still miss**. During a Redis outage, fallback traffic does not spike to 100% of \(R\) while L1 holds, though it can still jump sharply.

### 5.1. Example Calculation From Counters

| Variable | Per minute | Interpretation |
| --- | ---: | --- |
| Eligible requests | 600.000 | Excludes bypassed / unauthorized |
| L1 hits | 480.000 | 80% of requests |
| L1 misses | 120.000 | Reach L2 |
| L2 hits | 108.000 | 90% of L1 misses |
| L2 misses | 12.000 | May go to source |
| End-to-end hits | 588.000 | 98% of requests |
| Source reads from misses | Up to 12,000 if 1 miss = 1 read | Coalescing can reduce this |

These figures assume a **simple single-lookup model**. A request can read multiple keys, bypass cache, trigger multiple source loads, or fail; separate **request-level outcomes** from **cache-operation-level counters**.

### 5.2. Do Not Count GET Errors as Normal Misses

A Redis timeout **does not prove a key is absent**. Keep `outcome=ERROR` separate, `BYPASS` when circuit breakers open, and `EXPIRED` when values miss deadlines. Folding errors into misses produces a "low hit ratio" chart that hides an outage.

### 5.3. One Request Can Execute Multiple Cache Operations

A detail page may read category, permission, and course objects, generating 3 L1 lookups and 2 L2 lookups. Never divide combined cache hits across all three regions by HTTP requests and call it hit ratio; always state the denominator and counting unit.

### 5.4. Simpson's Paradox: Averages Hide Hot Regions

~~~text
Region A (public catalog): 990.000 hits / 1.000.000 lookups = 99%
Region B (course search):   10.000 hits /   100.000 lookups = 10%

Overall: 1.000.000 / 1.100.000 ~ 90,9% hits.
~~~

A dashboard showing "~91% hit ratio" hides that Region B misses 90% of the time and may be hammering the DB. Break down by cache family and meaningful groups.

## 6. Measure Real Volume: QPS, Bytes/s, Duration, and Cost

A key getting 5,000 GET/s at 2 KiB each drives roughly **~9.8 MiB/s** of payload if all hit Redis. If Caffeine L1 absorbs 95%, Redis sees only ~250 GET/s (~0.49 MiB/s payload under simple assumptions).

A 512 KiB key read 200 times/s from Redis drives roughly **100 MiB/s** of payload before protocol overhead and compression. It has much lower QPS yet is far more **network-hot**.

### 6.1. Quantities to Record Separately

~~~text
lookupCount        = number of attempted cache lookups
hitCount           = valid cache hits
missCount          = successful lookups without usable value
errorCount         = provider failures
sourceLoadCount    = actual source fetch executions
payloadBytes       = serialized bytes actually moved/retained
duration           = operation duration
evictionCount      = entries removed under capacity/expiry policy
invalidationCount  = explicit business-driven removes/version bumps
~~~

Some providers merge eviction/expiration in stats or omit certain details; never force misleading meanings onto built-in metrics. **Java object bytes in Caffeine differ from serialized bytes in Redis**; if using approximate sizing, state how it is computed.

### 6.2. Source Cost Ratio

If a source query for one group averages 120 ms CPU/IO wait while another takes 2 ms, **100 misses/s** do not cost the same. You can approximate weighted work:

\[
\text{estimated source work}=\sum_g \text{sourceLoads}_g \times \text{meanCost}_g.
\]

Keep units consistent; multiplying by mean latency does not directly equal DB CPU when wait or parallelism is involved. For capacity planning, measure actual **DB CPU, IO, pool wait, and query durations**.

### 6.3. Group Traffic Share

\[
\text{share}_g = \frac{\text{GET/s of group }g}{\text{total GET/s of region}}.
\]

A group taking 45% of operations warrants attention, but classify it as hot only alongside p99, bytes, hit/miss, and business risk—do not enforce a fixed 45% threshold everywhere.

## 7. Design an Observability Taxonomy Before Instrumenting

Every event or metric should clearly state its **unit of measurement**. Example:

~~~text
cache.family       = courseSearchPagesV4
cache.tier         = l1 | l2
cache.operation    = get | put | evict | invalidate
cache.outcome      = hit | miss | expired | error | bypass
cache.group_class  = category_page | fulltext | tag_filter | other
cache.cause        = user_read | preload | refresh | invalidation
service.route      = courses_search | course_detail | admin_catalog
error.class        = timeout | connection | decode | rejected | none
~~~

These fields are a **recommended application schema**, not guaranteed built-in OpenTelemetry semantic conventions. Rename per organizational standards while keeping meanings and enum sets stable and versioned.

### 7.1. Dimensions Generally Safe for Metrics

| Dimension | Example | Condition |
| --- | --- | --- |
| `cache_family` | `courseSearchPagesV4` | Finite registry/set |
| `tier` | `l1`, `l2` | Enum |
| `operation` | `get`, `put`, `evict` | Enum |
| `outcome` | `hit`, `miss`, `error` | Enum |
| `group_class` | `public_category`, `search` | Enum, never raw filters |
| `cause` | `user_read`, `refresh` | Enum |
| `source_role` | `primary`, `replica` | Enum |
| `payload_bucket` | `lt1k`, `1k_64k`, `gt64k` | Bucket |
| `tenant_tier` | `small`, `large` | Small fixed set, never tenant ID |
| `region_class` | `apac`, `eu`, `us` | Only if it doesn't leak residency/secrets |

Never put **userId, email, token, raw cache key, per-customer tenantId, full URL, query text, filter JSON, or exact source revision** into metric time-series labels. Even when HMAC-hashed, cardinality still grows with identifiers and creates sensitive correlation data.

### 7.2. Calculate Cardinality Before Deploying

If you choose:

~~~text
20 cache families
2 tiers
4 operations
6 outcomes
5 group classes
4 error classes
~~~

the maximum Cartesian product reaches:

\[
20 \times 2 \times 4 \times 6 \times 5 \times 4 = 19\,200
\]

label combinations **if every combination occurs**. This is only a rough upper bound for one metric, before multiplying by histogram buckets, service instances, deployment regions, job labels, and churn. Not all combinations are valid, yet you must budget explicitly—histograms with many buckets multiply series further.

### 7.3. Do Not Force Every Dimension Onto Every Metric

You can split cleanly:

~~~text
cache_lookup_total{family,tier,outcome}
cache_lookup_duration_seconds{family,tier,operation}
cache_invalidation_total{family,scope_class,reason}
cache_source_load_total{family,query_class}
~~~

No need to attach `tenant_tier`, `route`, `cause`, and `error.class` to every metric. When incidents demand finer detail, rely on access-controlled traces or sampled diagnostics.

### 7.4. An "other" Group Is an Intentional Choice

For dynamic query filters, classify into:

~~~text
group_class=category_page
group_class=public_fulltext
group_class=tag_filter
group_class=personalized
group_class=other
~~~

Finite labels avoid emitting a label per filter combination. An unusually large `other` slice signals the taxonomy needs review—**never a reason to start printing raw filters as labels**.

## 8. Group Classifiers: Classify From Typed Queries, Not by Parsing PII in Redis Keys

When the app holds a `CourseSearchRequest`, determine the key group **before encoding the key**. Example:

~~~java
public enum CacheFamily {
    COURSE_DETAIL_V4, COURSE_SEARCH_PAGES_V4, CATEGORY_TREE_V3
}

public enum KeyGroupClass {
    CATEGORY_PAGE, FULLTEXT_SEARCH, TAG_FILTER,
    COURSE_DETAIL, CATEGORY_TREE, OTHER
}

public record CourseSearchRequest(
    long tenantId,
    Long categoryId,
    String searchText,
    Set<Long> tags,
    int page,
    int size,
    String sort
) {}

public final class CacheGroupClassifier {
    public KeyGroupClass classify(CourseSearchRequest request) {
        if (request.searchText() != null
                && !request.searchText().isBlank()) {
            return KeyGroupClass.FULLTEXT_SEARCH;
        }
        if (request.tags() != null && !request.tags().isEmpty()) {
            return KeyGroupClass.TAG_FILTER;
        }
        if (request.categoryId() != null) {
            return KeyGroupClass.CATEGORY_PAGE;
        }
        return KeyGroupClass.OTHER;
    }
}
~~~

This is an **illustrative priority-ordered classifier**. A query with `category AND text` maps to `FULLTEXT_SEARCH`. If you need to track combinations separately, extend the finite enum with a clear contract rather than concatenating raw category/text values into labels.

### 8.1. Separate Group Class From Group Identity

~~~text
groupClass  = CATEGORY_PAGE                -> valid metric label
groupScope  = (tenantId=17, categoryId=42) -> internal identity
keyIdentity = canonical(query params, gen) -> cache lookup key
~~~

`groupScope` works well for invalidation and protected top-K trackers, not as a permanent Prometheus label. `keyIdentity` must include filters, sort, page, schema, and tenant to stay correct; **`groupClass` is not sufficient as a cache key**.

### 8.2. Never Classify Using Arbitrary Substrings

~~~text
if (redisKey.contains("42")) group = "category42";
~~~

Unreliable: `"42"` could be a page, schema, tenant, course ID, or part of an HMAC. Classifiers should operate on **typed domain requests**, a registry, or structured key metadata—never scanning arbitrary strings.

### 8.3. A Classifier Is a Monitoring Contract

If a team changes how `groupClass` is assigned, before/after charts stop being directly comparable. Version the taxonomy or annotate deployments, maintaining backward compatibility during transitions if needed.

### 8.4. Grouping Must Never Leak Permissions

Groups like `permissionDeniedUsers` or `tenantInternalName` can leak sensitive activity. Export only security-reviewed classes, avoiding tiny cohorts that enable re-identification. Incident drill-downs require separate permissions and retention.

## 9. Observing Hot Keys Without Exploding Cardinality

Challenge: a system holds tens of millions of keys, and operations wants to know "which key is hottest right now?" You cannot create `redis_get_total{key="rawKey"}` for every key.

### 9.1. A Layered Approach

1. **Always on:** counters/timers by cache family + group class + tier.
2. **When anomalies appear:** bounded sampling of key lookups at the application adapter.
3. **Inside the sampler:** generate an appropriate opaque alias and track count/bytes/errors via a top-K sketch.
4. **Authorized viewers only:** display top-K aliases alongside family/scope class, time window, and estimates.
5. **Targeted investigation:** map aliases back to domain scopes in an authorized backend—never export raw Redis keys.

### 9.2. Bounded Top-K, Space-Saving, Count-Min Sketch

| Technique | Idea | Strengths | Caveats |
| --- | --- | --- | --- |
| **Bounded exact map** | Count at most N candidates per policy | Simple to understand | Can miss newly emerging hot keys when full |
| **Space-Saving top-K** | Replace lowest-count candidate | Finds heavy hitters in bounded memory | Approximate, has error bounds |
| **Count-Min Sketch** | Hash across multiple counter rows | Tiny memory, frequency estimates | Hash collisions/overestimation; needs candidate list |
| **Sampled event stream** | Inspect only a fraction of requests | Cuts CPU/memory/telemetry | Must record sampling rate and variance |
| **Per-tenant tier aggregates** | Bucket customers by tier | Good for capacity planning | Does not pinpoint a single hot key |

**A bare Count-Min Sketch cannot list top-K keys** without a candidate set. Likewise, a capacity-capped exact map can miss keys that start cold and surge later. Choose based on key volume, accuracy needs, window size, and operational overhead.

### 9.3. Why Never Use Raw Redis Keys in the Sampler?

Redis keys can hold emails, user IDs, query strings, or internal schemas. Displaying raw keys in a top-K dashboard is a **data exposure**. Use domain-separated HMAC aliases or opaque handles with secret management and RBAC on drill-downs. Do not assume plain SHA256 over predictable emails/phones is safe.

### 9.4. Preserving the Observation Window

~~~text
window = 60 seconds
sample_probability = 0.02
topK_capacity = 100
output = {alias, family, sampledCount, estimatedRate, bytesBucket}
~~~

`estimatedRate = sampledCount / (windowSeconds * sampleProbability)` holds only under independent random sampling and fairly steady distributions, and carries **sampling error**. Never compare a sampled top-K estimate to Redis `INFO` command counts expecting single-request precision.

### 9.5. Hot-Key Aliases Can Still Be Sensitive Data

A stable alias for one student can link behavior across multiple incidents. Restrict purpose, retention, and correlation scope. For especially sensitive groups, report only sufficiently large group aggregates and disable per-individual top-K.

### 9.6. A Simple Option for Medium Systems

Many systems only need:

~~~text
top 5 cache families by misses/s
top 5 group classes by source load ms
top 5 Redis primaries by CPU/latency
top 5 query templates by DB total time
~~~

You do not always need infrastructure tracking millions of per-key identities. Turn on per-key top-K only with a clear investigative need and privacy/cost controls.

## 10. Recommended Metric Names and Denominators

| Suggested metric | Type | Bounded labels | Unit |
| --- | --- | --- | --- |
| `cache_operation_total` | Counter | family, tier, op, outcome | operations |
| `cache_operation_duration_seconds` | Histogram/Timer | family, tier, op | seconds |
| `cache_payload_size_bytes` | Distribution | family, tier, size class | bytes |
| `cache_source_load_total` | Counter | family, query class, result | actual loads |
| `cache_source_load_duration_seconds` | Histogram | family, query class | seconds |
| `cache_fallback_total` | Counter | family, reason, outcome | attempts |
| `cache_invalidation_total` | Counter | family, scope class, reason | events/scopes; define |
| `cache_invalidation_keys_affected` | Histogram | family, scope class | key count estimate |
| `cache_invalidation_lag_seconds` | Histogram | family, event type | seconds |
| `cache_generation_bump_total` | Counter | family, scope class | bumps |
| `cache_stale_read_detected_total` | Counter | family, reason | detected cases |
| `cache_stale_fill_rejected_total` | Counter | family, source role | attempts |
| `cache_refresh_inflight` | Gauge | family | active loaders |
| `cache_loader_coalesced_total` | Counter | family | requests collapsed |
| `cache_warmup_load_total` | Counter | family, result | prewarm loads |
| `cache_admission_rejected_total` | Counter | family, tier, reason | rejected cache admissions |
| `redis_client_errors_total` | Counter | cmd class, error class | errors |
| `redis_client_duration_seconds` | Histogram | command class, node role | seconds |
| `source_pool_wait_seconds` | Histogram | source role | seconds |
| `api_request_duration_seconds` | Histogram | route template, outcome | seconds |

These table names are **business proposals**, not guarantees of what libraries emit automatically. Avoid emitting **two overlapping metric sets** (e.g., Micrometer auto-binder + manual Counter) where dashboards sum both.

### 10.1. Distinguish Counting Methods

~~~text
Cache operations    = actual get/put/evict calls per tier.
HTTP requests       = user endpoint invocations.
Source loads        = actual source queries executed.
Cache fills         = successful cache puts after source loads.
Invalidation events = events received, not necessarily keys deleted.
~~~

If one invalidation event deletes 500 keys, `events=1` and `keysAffected≈500`—never overload one counter and call it `evictions=1` or `evictions=500` arbitrarily.

### 10.2. Histogram Buckets Differ Between Caches and Sources

Caffeine L1 needs micro/millisecond resolution; Redis L2 needs millisecond resolution; source queries span tens to hundreds of milliseconds. Pick histogram buckets aligned with **SLOs and latency distributions** instead of forcing one universal bucket layout that destroys p99 precision or bloats storage.

### 10.3. Gauges Need a Definition of "Current"

`cache_entries` or `cache_weight_bytes` are point-in-time values, not counters. In Caffeine, size may be `estimatedSize` with asynchronous eviction/expiry maintenance; do not assume nanosecond accuracy. Redis `DBSIZE` covers the whole DB, not individual cache families.

### 10.4. Not Every Metric Needs a Tenant Dimension

For enterprise customer SLOs, consider **bounded customer classes/cohorts** and authorized per-tenant dashboards rather than putting `tenantId` on every public time series. Balance privacy, cardinality, and access control together.

## 11. Designing Lightweight, Safe Observation Events

An application event after a cache lookup:

~~~json
{
  "event": "cache_operation",
  "family": "courseSearchPagesV4",
  "tier": "l2",
  "operation": "get",
  "outcome": "miss",
  "groupClass": "category_page",
  "durationMicros": 5200,
  "payloadSizeBucket": "none",
  "cause": "user_read"
}
~~~

No raw queries, tenant IDs, user IDs, keys/values, or request bodies. **Do not log every event**: counters/timers update in-process and export aggregates, while per-event diagnostic logs should be sampled and rate-limited.

### 11.1. Typed Outcomes Prevent Free-Form Strings

~~~java
public enum CacheTier { L1, L2 }
public enum CacheOperation { GET, PUT, EVICT, INVALIDATE }
public enum CacheOutcome { HIT, MISS, EXPIRED, ERROR, BYPASS }
public enum CacheCause { USER_READ, PREWARM, REFRESH, INVALIDATION }
public enum CacheGroupClass {
    CATEGORY_PAGE, FULLTEXT_SEARCH, TAG_FILTER, COURSE_DETAIL, OTHER
}
~~~

Finite enums enforce cardinality control. When finer detail is needed for investigations, use a bounded, authorized event pipeline rather than allowing `group="whatever customer passed"`.

### 11.2. Exception Classification Instead of Raw Messages

~~~text
TIMEOUT
CONNECTION_FAILURE
SERIALIZATION_ERROR
PERMISSION_DENIED
LOAD_REJECTED
SOURCE_UNAVAILABLE
UNKNOWN
~~~

Redis error messages sometimes embed keys, commands, or endpoints; never put raw messages or stack traces into metric tags. Traces can carry sanitized error classes or fingerprints under access control.

### 11.3. Event Tracing Differs From Metrics

Metrics answer "which group had high p99 over 15 minutes?" Traces answer "which spans did this specific request traverse?" Top-K sketches answer "which keys are heavy hitters?" Never force one tool to do all three, or you get cardinality explosions or shallow visibility.

## 12. Caffeine L1: Metrics per JVM and Cache Name

Caffeine provides hit/miss, load success/failure, load time, and eviction stats when `recordStats()` is enabled.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, CoursePage> local = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();

CacheStats snapshot = local.stats();
long hits = snapshot.hitCount();
long misses = snapshot.missCount();
double hitRatio = snapshot.hitRate();
long evictions = snapshot.evictionCount();
~~~

`CoursePage` is an assumed DTO. These statistics reflect **that single `Cache` instance**, not Redis L2 or all JVMs. Across 12 replicas, collect per-instance metrics and aggregate in monitoring with proper labels and time windows.

### 12.1. Questions L1 Stats Answer

- How many read attempts is Caffeine absorbing?
- Are load failures or capacity evictions frequent?
- Did hit ratio drop after a deploy or TTL change?
- Does one new JVM have more cold misses than others?
- Did heap/GC climb after raising `maximumSize` or object footprint?

### 12.2. What L1 Stats Do Not Answer Alone

`Cache.stats()` cannot classify `category=42`, source query templates, or group generations. It also does not guarantee every `asMap()`/custom wrapper access counts identically to standard lookup methods. For group classification, instrument at the **cache access boundary** holding the typed request.

### 12.3. `estimatedSize` Is Not Retained Heap

`cache.estimatedSize()` estimates entry count, not Java heap bytes; `maximumSize(50_000)` is not a 50,000 KiB memory cap. For large DTOs, combine object-size estimates, JVM heap/GC, and `maximumWeight`/`weigher`. Never invoke an expensive serializer on every hit just to count bytes.

### 12.4. Source Load Metrics Differ From Cache Hit Metrics

With `cache.get(key, mappingFunction)`, Caffeine can coalesce concurrent requests on the same key **within one JVM**; `missCount` may exceed loader executions. To confirm PostgreSQL protection, measure **actual source load executions** and concurrency separately.

### 12.5. L1 TTL Expiry vs. Explicit Invalidation

An entry expiring via `expireAfterWrite` differs from business invalidation on `CoursePublished`. Caffeine stats do not give a full business-cause taxonomy. Instrument `invalidate`/`invalidateAll` callers and generation controllers to separate them.

## 13. Spring Cache: A Cache Name Does Not Tell the Whole Story

Spring Cache uses cache names and `CacheManager` to configure policies like:

~~~java
@Cacheable(
    cacheNames = "courseSearchPagesV4",
    key = "@courseQueryKeyFactory.key(#request)"
)
public CoursePage search(CourseSearchRequest request) {
    return source.searchCourses(request);
}
~~~

`courseSearchPagesV4` is a good **logical cache name** for a label, yet it does not reveal whether the backend is Caffeine or Redis—that depends on `CacheManager`/`CacheResolver` and adapters. A standard `CompositeCacheManager` picks a cache by name and **does not automatically provide** Caffeine L1 → Redis L2 read-through.

### 13.1. Where to Instrument Without Miscounting

~~~text
HTTP request
    |
    v
Spring Cache interceptor (may skip method body on hit)
    |
    v
Cache adapter GET <- where true HIT/MISS/ERROR are known
    |
    v
Source loader (only when source actually runs)
~~~

If you place a timer only inside `search(...)` annotated with `@Cacheable`, cache hits **skip the method**, so the timer sees only source-hitting requests and misses lookup latency. Instrument the `Cache` implementation/decorator or outer facade for the read path, and measure the source loader separately.

### 13.2. Micrometer and Spring Boot

Under proper configuration, Spring Boot Actuator/Micrometer exports cache metrics for supported providers; verify cache binding/registration, cache names, versions, and tags. Never assume dynamically created caches, every Redis connection, or custom caches are automatically observed.

Illustrative Spring configuration:

~~~java
@Configuration
@EnableCaching
public class SearchCacheConfig {
    @Bean
    public CaffeineCacheManager courseCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("courseSearchPagesV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
~~~

This creates a **Caffeine `CacheManager`**, not Redis L2. When a service uses multiple `CacheManager`s, bind and inspect each layer explicitly. Measure Redis from the client and Redis nodes separately when L2 is present.

### 13.3. Note on Cache Key SpEL

A key factory may combine tenant, filters, sort, page, schema, and generation for correctness. When recording metrics, **never use `#request.toString()` or the `key(...)` output as a label**. A correctness-safe key can still hold sensitive identifiers or huge cardinality.

### 13.4. Do Not Confuse `@CacheEvict` With Eviction Stats

`@CacheEvict` is explicit business invalidation; provider `evictionCount` typically reflects policy-driven eviction depending on implementation. Measure `Cache.evict` requests/successes/errors, invalidation event fan-out, and Redis generation bumps separately rather than collapsing everything into an ambiguous `evictions` metric.

### 13.5. Spring `CacheErrorHandler` on Failures

If a `CacheErrorHandler` swallows GET exceptions so the method falls back to source, dashboards must record **cache `outcome=ERROR` and source fallback**—not MISS. When `EVICT`/clear fails, track correctness/invalidation lag rather than hiding errors and pretending events succeeded.

## 14. Micrometer Example by Region and Group Class

Instead of creating counters per key, use a registry with bounded labels:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class CacheMetricRecorder {
    private final MeterRegistry registry;

    public CacheMetricRecorder(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordGet(
            CacheFamily family,
            CacheTier tier,
            CacheGroupClass group,
            CacheOutcome outcome,
            long durationNanos) {
        String familyLabel = family.name().toLowerCase();
        String tierLabel = tier.name().toLowerCase();
        String groupLabel = group.name().toLowerCase();
        String outcomeLabel = outcome.name().toLowerCase();

        registry.counter("cache.operation.total",
            "family", familyLabel,
            "tier", tierLabel,
            "group_class", groupLabel,
            "operation", "get",
            "outcome", outcomeLabel
        ).increment();

        Timer.builder("cache.operation.duration")
            .tag("family", familyLabel)
            .tag("tier", tierLabel)
            .tag("group_class", groupLabel)
            .tag("operation", "get")
            .register(registry)
            .record(Math.max(0L, durationNanos), TimeUnit.NANOSECONDS);
    }
}
~~~

`CacheFamily`, `CacheTier`, `CacheOutcome`, and `CacheGroupClass` are enums from our taxonomy. Registering a `Timer` repeatedly with the same label set normally reuses the existing meter in the registry, though you must still control **cardinality and overhead**. For meaningful p99, configure histogram/SLO buckets/percentile strategy suited to your backend rather than assuming a bare timer automatically exports histogram buckets.

### 14.1. Never Name Timers Ambiguously Across Nested Operations

~~~text
app cache facade GET timer  = L1 + L2 + source fallback
Redis client GET timer      = L2 Redis request only
DB loader timer             = source call only
HTTP request timer          = full endpoint
~~~

These timers **legitimately overlap**, so never add them to get total latency: parent durations already enclose children. Naming and span hierarchy must communicate scope clearly.

### 14.2. Designing Boundaries for True Classification

~~~text
getPage(request):
    groupClass = classifier.classify(request)  # enum
    start = monotonicClock()
    outcome = L1.get(...)
    record(family, L1, groupClass, outcome, duration)

    if L1 MISS:
        start = monotonicClock()
        outcome = L2.get(...)
        record(family, L2, groupClass, outcome, duration)

    if L2 MISS:
        start = monotonicClock()
        result = source.load(...)
        recordSource(family, queryClass, duration)

    return result
~~~

This is pseudocode. Production code must handle ERROR/BYPASS, timeouts, single-flight, fresh/expired, permissions, and source revisions. **Never return a cache hit whose result is past its hard freshness deadline.**

### 14.3. Comparing Rates and Histograms Across Time

Counters grow cumulatively so dashboards plot **windowed rate/increase**. Gauges show current state; histograms need sufficient samples for trustworthy p99. Never compare a p99 built from 20 samples against one from 1 million samples without displaying sample counts.

### 14.4. Verifying Bindings

After deployment, verify real metric names and labels in the monitoring backend, confirming label values stick to allowed sets without colliding with auto-binders; test that counters increment **once** per operation. Watch especially for double counting when a decorator emits manual metrics alongside a Micrometer auto-binder.

## 15. Redis: `INFO` and Metrics Are Per-Node, Not Per-Prefix

Redis Server exposes baseline indicators:

| Signal group | Redis examples | Usage |
| --- | --- | --- |
| `INFO stats` | `keyspace_hits`, `keyspace_misses`, commands/ops | Node-wide hits/misses |
| `INFO commandstats` | `cmdstat_get`, `cmdstat_mget`, `cmdstat_set` | Calls and CPU time per command type on node |
| `INFO memory` | Used memory, peak memory, fragmentation indicators | Capacity and pressure |
| `INFO cpu` | User/system CPU time | Processing load |
| `INFO keyspace` | Per-DB key/expiry stats | DB-wide keyspace, not prefixes |
| `INFO clients` | Connected clients, blocked clients | Connection pressure |
| `SLOWLOG` | Slow command events | Investigate slow commands under access control |
| `LATENCY` subsystem | Latency events per config/version | Spot pause/fork/event-loop spikes |
| Cluster/node monitoring | Per-primary ops, bandwidth, shard health | Compare skew across shards |

**Crucial limitation:** `INFO stats keyspace_hits` **does not give hit ratio for `courseSearchPagesV4`**; `INFO keyspace` **does not give key counts for `tenant17/category42`**; `INFO commandstats` **does not give per-key GET counts**. To slice by cache region or key group, **instrument at the application/cache adapter** or an appropriate telemetry pipeline—never invent built-in Redis capabilities.

### 15.1. `commandstats` Does Not Equal Client Request Count

`MGET` fetches many keys in one command; pipelining sends many commands in one network round trip. App APIs may run GET, MGET, Lua/Functions, DEL/UNLINK, TTL, PTTL; command counts do not equal HTTP requests or logical cache lookups. Always know each counter's unit.

### 15.2. Keyspace Hits/Misses Are Server-Level Signals

Node `keyspace_hits` and `keyspace_misses` can include other workloads sharing Redis, omit Caffeine L1 entirely, and never explain why misses happen. When Redis is shared across sessions, rate limiters, and query caching, server-wide hit ratios can hide region-specific failures.

### 15.3. `SLOWLOG` and `LATENCY` Do Not Replace Client p99

`SLOWLOG` measures server-side Redis command execution, excluding client queueing, network, and deserialization. A GET can be fast on the server while HTTP p99 spikes due to huge payloads, JVM GC, pool wait, or network RTT. Compare **client-side durations** against Redis server latency/CPU and request traces.

### 15.4. Redis Diagnostics Can Expose Keys

Slowlog, command tracing, `MONITOR`, and admin scripts can expose raw keys and arguments. Never enable them casually in production; apply access control, retention limits, sampling, and redaction per security policy. Never paste raw keys or bearer tokens into incident tickets or dashboards to illustrate hot keys.

### 15.5. Never Measure by Scanning All of Redis Every Minute

~~~text
BAD:
  every 60 seconds run KEYS *
  then GET every value to compute bytes and group counts
~~~

This blocks Redis, burns CPU/network, and exposes keys. `SCAN` allows bounded iteration without being free; `COUNT` is a hint rather than a hard cap on returned keys, and a scan pass is not a consistent point-in-time snapshot while keys mutate. Use scoped, budgeted, authorized `SCAN`/sampling only for targeted investigations; **never power primary dashboards with full scans**.

## 16. Redis Cluster: Hot Shards, Hot Slots, and Hash Tags

A Redis Cluster spans multiple primaries. With hash-slot partitioning, each primary owns a subset of slots. If traffic concentrates on a few keys or a hash tag maps many keys to one slot, one primary can saturate CPU/network even when **the cluster-wide average looks low**.

~~~mermaid
flowchart LR
    Apps["12 Spring instances"] --> S1["Primary A: low load"]
    Apps --> S2["Primary B: HOT"]
    Apps --> S3["Primary C: low load"]
    Apps --> S4["Primary D: low load"]
    S2 --> Hot["Hot slot/key group"]
    Hot --> API["Redis timeouts -> API p99"]
~~~

### 16.1. Inspect All Primaries, Not Just the Average

| Primary | Illustrative Ops/s | Illustrative CPU | Command p99 / client symptom |
| --- | ---: | ---: | --- |
| A | 7.000 | 25% | 2 ms |
| B | 42.000 | 92% | 40 ms |
| C | 6.500 | 23% | 2 ms |
| D | 8.000 | 27% | 3 ms |

Numbers are **hypothetical examples**. Average Redis CPU hides Primary B bottlenecking. Dashboards need per-node/per-role views distinguishing primary, replica, and failover state.

### 16.2. Hash Tags Can Cause Skew

~~~text
course-page:{tenant17}:category42:p0
course-page:{tenant17}:category42:p1
course-detail:{tenant17}:735
~~~

Keys sharing hash tag `{tenant17}` map to the **same hash slot** in Redis Cluster. That helps atomic multi-key commands, yet if tenant 17 has heavy traffic it creates a hot slot. Avoid coarse cluster-wide hash tags just to "group by tenant" when multi-key atomicity is not needed.

### 16.3. Resharding Alone Does Not Fix a Single Hot Key

If one key receives 40% of all GETs, **one Redis key** still resides in one slot on one primary; migrating that slot to another primary only moves the hotspot rather than spreading one key across primaries. Offload GETs via L1, change the data model, replicate read-only values under strict consistency rules, or apply another architectural fix.

### 16.4. Replica Reads Are Not Free of Consistency Risk

Reading Redis replicas can offload primaries in some patterns, yet replicas can lag and failovers alter routing. For permissions, config, or `sourceVersion` needing strong freshness, never route to a replica simply because it is idle. Know your client routing and consistency contract.

### 16.5. Per-Slot Hotness Is Not Built Into `INFO`

Do not expect a single `INFO` command to return "GET/s for every slot and prefix". Combine **application-side key hashing/group metadata**, client routing metrics, per-node signals, and bounded diagnostics. If using version/provider-specific per-key sampling tools, verify their overhead, privacy, and exact capabilities first.

## 17. Tracking TTL, Expiry, Eviction, and Memory per Group

A group with long TTLs and many query variants can consume most of Redis memory. Conversely, a short-TTL group can cause source miss storms. Separate three questions:

1. **TTL freshness:** is the value still allowed to be served per business deadline?
2. **Physical retention:** how long do Redis/Caffeine retain the bytes?
3. **Working-set utility:** how many times is an entry actually read before expiring or being evicted?

### 17.1. Buckets Instead of Per-Key Metrics

~~~text
ttl_bucket    = expired | 0_10s | 10_60s | 60_300s | gt300s
size_bucket   = lt1KiB | 1_16KiB | 16_256KiB | gt256KiB
age_bucket    = lt10s | 10_60s | 1_5m | gt5m
group_class   = category_page | fulltext_search | other
~~~

These buckets are examples; tailor them to your SLOs and workload. Avoid issuing `PTTL` on **every GET**: that extra Redis command raises QPS and latency. Prefer reading `loadedAt`/`hardExpiresAt` from the envelope, sampling, or recording at load/write time.

### 17.2. Capacity Eviction Differs From Business Invalidation

~~~text
capacity eviction: maxSize/maxWeight/maxmemory
time expiration:   physical TTL or expireAfterWrite
explicit invalidation: CoursePublished / CategoryChanged
generation bump: key version advances, old keys linger until TTL
~~~

If dashboards collapse all of these into `cache_evictions_total`, a team might buy more Redis RAM to fix what is actually **overly broad invalidation**. Instrument reasons in the application and cross-check provider counters.

### 17.3. Generation Churn and Orphaned Keys

When group generations advance rapidly, old-generation keys sit in Redis until TTL expires. Monitor `generation bumps/s`, post-bump miss rates, **estimated** old-generation bytes, expired memory, and Redis headroom. Never clean up old generations with `KEYS *`; rely on namespaces + TTLs or bounded safe-scan runbooks when cleanup is necessary.

### 17.4. Memory Footprint and Network Bytes Differ

`StringRedisTemplate` may serialize 64 KiB JSON, Caffeine holds an even larger deserialized DTO graph, Redis adds key/allocator overhead, and the network carries serialized bytes. Compare payload p99, serialization/deserialization timers, bytes per response, Redis network egress, and JVM allocations/GC before optimizing.

### 17.5. A Big Key Is Not Automatically a Hot Key

A 10 MiB key read once a day is **memory-heavy**, unlikely to drive request p99. A 1 KiB key read 100,000 times/s is **read-hot**, driving CPU and network overhead. Measure **frequency × size × cost** for real behavior.

## 18. Invalidation Hotspots and Cache Stampedes

Suppose a category has 20,000 cached query variants and heavy traffic on page one. Whenever a new course publishes, the system bumps the generation for the entire category; older keys stop matching new GETs. At 30 updates/s:

~~~text
30 generation bumps/s
× many page/sort/filter variants
→ massive cold misses
→ concurrent source queries spike
→ database pool wait and p99 climb
~~~

**Post-invalidation hit ratio** matters as much as steady-state hit ratio. Looking only at a 24-hour average hides a 1–2 minute miss storm that timed out users.

### 18.1. Questions When Invalidation Spikes

- Which event triggers bumps, and at what rate is it published?
- Is the scope too broad (whole tenant instead of one category)?
- Are we invalidating queries that do not depend on the modified field?
- Were both old and new groups invalidated when membership changed?
- How many unique keys were invalidated, and how many source reads followed?
- Are duplicate events, retries, or consumer loops re-emitting bumps?
- Do Caffeine L1 instances update generations in time?
- Are source replicas caught up, or are loaders writing stale fills?

### 18.2. Metrics Along the Causal Chain

~~~text
course_published events/s          = 2
cache_generation_bump/s            = 60    (abnormal?)
cache_l2_miss/s                    = 4.000
source_search_load/s               = 3.200
db_pool_wait p99                   = 400 ms
api_search p99                     = 1.200 ms
~~~

Numbers are illustrative. You might suspect duplicate events or overly wide scopes per event, yet cannot prove it without checking legitimate fan-out, query traffic, and key distribution. **Correlation does not prove causality**; verify event IDs/traces, query groups, and bounded canary interventions.

### 18.3. Measuring Coalescing

Within one JVM, `Caffeine Cache.get(key, mappingFunction)` can coalesce concurrent loads for the same key. Across multiple JVMs, multiple loaders can still run. Instrument:

~~~text
cache_miss_requests_per_hot_group
source_loader_started
source_loader_coalesced_or_shared
source_loader_inflight
source_loader_errors
~~~

Define the unit of `coalesced`: requests that skipped opening a new load, not loader task count. Without instrumentation, you cannot infer coalescing from hit ratio alone.

### 18.4. Be Careful Extending TTLs to Hide Churn

Raising TTL from 30s to 10 minutes boosts hit ratio at the expense of stale results when course membership or permissions change. Optimizations must honor freshness contracts—prefer **targeted invalidation, scoped schemas/generations, refresh-ahead, and source capacity** over blind TTL extensions.

## 19. Observing Hit Rate During an Outage or Deploy

Losing Redis lets L1 keep hitting for a few seconds until entries expire. A dashboard showing only Redis availability misses **progressive source degradation over time**.

### 19.1. Scenario

~~~text
T0: Redis times out; L1 hit 90%, source fallback 1.000/s.
T0+20s: L1 hit 70%, source fallback 3.000/s.
T0+40s: L1 hit 20%, source fallback 8.000/s.
T0+60s: PostgreSQL pool wait spikes, 503s begin appearing.
~~~

This is a hypothetical timeline, not an exact TTL prediction. Real systems have staggered expirations, fills, stale-if-error, and circuit breakers; inspect short-window metrics during incidents.

### 19.2. What to Watch

~~~text
L1 hit ratio by JVM/cache family
L2 operations/error rate
source fallback attempts/actual loads/rejections
source load duration and DB pool wait
API p95/p99 by route
stale-served age and hard deadline violations
~~~

If you watch only `Redis keyspace_hits`, once the circuit breaker OPENS and the app **stops calling Redis**, server hit/miss counts drop toward zero and the dashboard can look "calmer" even while the database collapses.

### 19.3. Losing an Optional Cache Differs From Losing Authority State

If the same Redis holds sessions, rate limiters, or permission epochs, an outage is not merely a performance hit. Regions need distinct SLOs and fail-safes. Hotspot cache charts never replace security/authorization consistency monitoring; never enable unbounded DB fallback without a bounded source budget.

## 20. Tiered Dashboards Instead of a "Show-Every-Metric Screen"

Design dashboards around operational questions rather than dumping hundreds of unprioritized graphs.

### 20.1. Dashboard 1 — Service and User Experience

| Panel | Breakdown | What to look for |
| --- | --- | --- |
| Request rate & status | route, status class | Where load originates |
| HTTP p50/p95/p99 | route | User impact |
| Cache end-to-end hit | route / cache family | How much cache helps |
| Source reads/s, p99 | query class | Source savings vs. cost |
| Freshness violations | cache family | Are we trading off correctness? |
| Errors/bypass/fallback | family, reason | Cache failing vs. normal misses |

### 20.2. Dashboard 2 — Region / Key Group

| Panel | Breakdown | What to look for |
| --- | --- | --- |
| L1/L2 hits, misses, errors | family + group class | Which group is abnormal |
| Cache GET/PUT duration | family + tier | Where latency sits |
| Load time / payload buckets | family + group class | Large values / expensive queries |
| Explicit invalidations | family + scope class | Write-driven churn |
| Generation bumps/s | family + scope class | Query keys invalidating rapidly |
| Evictions / expirations | family + tier | Memory vs. TTL pressure |
| Top-K sampled aliases | protected diagnostic | Time-bounded heavy hitters |

### 20.3. Dashboard 3 — Redis Cluster and Source

| Panel | Breakdown | What to look for |
| --- | --- | --- |
| Per-primary ops/s, CPU, memory | node role | One hot shard |
| Commandstats / latency | node + command class | GET/MGET/SET/DEL/UNLINK impact |
| Network ingress/egress | node | Big-value hotspots |
| Connections / timeouts | node / client pool | Network/pool saturation |
| Redis errors / redirects | client / node | Cluster failover / reshard issues |
| PostgreSQL total query time | query template | Which queries cost the most |
| DB pool active/wait/timeout | service / pool | Are misses overloading DB? |

### 20.4. Dashboard 4 — Freshness and Invalidation

~~~text
DB commit → outbox published lag
outbox → consumer applied lag
consumer → Redis generation visible lag
Redis generation → Caffeine L1 acknowledged lag
source revision expected vs actually served
stale fill rejected, stale read detected
TTL hard-age violations
~~~

Different lag segments can be measured depending on architecture; **never sum overlapping intervals**. Without authoritative per-JVM epoch ACKs, note clearly that the metric tracks event delivery only and **does not guarantee every reader sees the new version**.

## 21. Illustrative PromQL: Finding High-Miss Regions

Assume the Micrometer exporter maps the counter to `cache_operation_total` and histogram to `cache_operation_duration_seconds_bucket` in Prometheus. **Exact names depend on config/exporter; inspect live series** rather than copying queries blindly.

### 21.1. L2 Miss Rate by Region

~~~promql
sum by (family) (
  rate(cache_operation_total{
    tier="l2",operation="get",outcome="miss"
  }[5m])
)
~~~

This yields misses/second, not a percentage. Never filter by per-category or per-user `groupId` if the metric lacks that label.

### 21.2. Conditional L2 Hit Ratio

~~~promql
sum by (family) (
  rate(cache_operation_total{
    tier="l2",operation="get",outcome="hit"
  }[5m])
)
/
clamp_min(
  sum by (family) (
    rate(cache_operation_total{
      tier="l2",operation="get",outcome=~"hit|miss"
    }[5m])
  ),
  1e-9
)
~~~

This ratio **excludes errors and bypasses from the denominator**. Depending on policy, `expired` can count as miss or stay separate; define it clearly. At very low sample counts, show `NO_DATA` instead of celebrating 100% from a single hit.

### 21.3. Cache GET p99 by Family and Tier

~~~promql
histogram_quantile(
  0.99,
  sum by (le, family, tier) (
    rate(cache_operation_duration_seconds_bucket{
      operation="get"
    }[5m])
  )
)
~~~

This assumes **classic histogram buckets** with `le`. If your exporter uses native histograms or client-side percentiles, adapt the query. **Never average per-JVM p99 values**; aggregate compatible histogram buckets before taking quantiles.

### 21.4. Invalidation Rate

~~~promql
sum by (family, scope_class) (
  rate(cache_invalidation_total[5m])
)
~~~

Clarify whether this counts **events, scopes, or affected keys**. If it counts events, never treat it as actual Redis `DEL` commands.

### 21.5. Source Read Amplification

~~~text
sourceReadAmplification =
  actualSourceLoadsPerSecond / eligibleHttpRequestsPerSecond
~~~

This is not a universal PromQL string because metric names differ across apps. The ratio can exceed 1 if one request triggers multiple queries; define the workload/route and baseline. Never divide by cache lookup count and label it HTTP amplification.

### 21.6. Choosing Time Windows

- 1 minute: catches short miss storms, though noisy at low traffic.
- 5 minutes: balanced triage and stability.
- 15–60 minutes: capacity, cost, and hot-group trends.
- Canary deployment/release window: evaluates impact of changes.

Always display request/sample counts and deployment markers, especially across TTL, key-schema, or routing changes.

## 22. Distributed Tracing: Following Slow Requests

Sample trace when `course-search category=42` has high p99:

~~~text
HTTP GET /api/public/courses (1.250 ms)
  auth/public policy check            3 ms
  Caffeine L1 lookup                  0.3 ms  MISS
  Redis L2 GET                       22 ms    MISS
  query generation lookup             6 ms
  PostgreSQL SELECT                1.150 ms
  serializer                          43 ms
  response write                      18 ms
~~~

Timings are illustrative; parent/child spans can overlap, so never sum them mechanically to reconstruct total time. Span attributes should include:

~~~text
cache.family       = courseSearchPagesV4
cache.tier         = l2
cache.operation    = get
cache.outcome      = miss
cache.group_class  = category_page
source.query_class = public_course_search
invalidation.cause = none | group_generation_change
~~~

**Never put raw Redis keys, emails, tenant IDs, query text, tokens, or full SQL binds into spans.** `traceId` links logs and metrics during incidents, and trace-backend access must still enforce authorization.

### 22.1. Trace Sampling Bias

Uniform 1% sampling can miss rare, ultra-slow hotspots. Where supported, use **duration/error tail sampling**, mindful of buffer overhead and retention—and never use sampling as an excuse to log raw keys/PII. To report overall p99, use full-population histograms/counters rather than counting tail-sampled traces.

### 22.2. Record Only Classified Attributes

~~~java
Span span = Span.current();
span.setAttribute("cache.family", "courseSearchPagesV4");
span.setAttribute("cache.group_class", "category_page");
span.setAttribute("cache.outcome", "miss");
span.setAttribute("cache.tier", "l2");
~~~

This assumes an active OpenTelemetry `Span`. These are **custom application conventions** to align with your monitoring schema. Avoid writing per-user key hashes into span fields without privacy review and retention controls.

### 22.3. Tracing and Clocks

Within one process, measure span durations using a monotonic clock; cross-host event propagation lag must account for clock sync, commit timestamps, and message timestamp semantics. A negative lag from skew does not prove an event arrived before DB commit.

### 22.4. Linking Traces to Source/Version Correctness

When a source load returns `sourceRevision`, record `freshness=acceptable|stale_rejected` and an age bucket rather than raw numeric revisions everywhere. For security-sensitive data, avoid leaking user or resource scopes into APM, even partially.

## 23. Observability Systems Have Their Own Overhead and Hotspots

If a microsecond Caffeine GET triggers JSON log serialization, HMAC hashing, a Redis `PTTL` call, and span events on every hit, observability can burn more CPU/network than the cache itself.

### 23.1. Cost-Aware Instrumentation Principles

- **Aggregate counters/timers:** low overhead; use with bounded labels.
- **Per-event logs:** sample/rate-limit; never log every cache hit by default.
- **Top-K sketches:** bounded memory and batched emission.
- **Deep diagnostics:** enable time-boundedly per family/group behind controlled feature flags.
- **Redis scans/slowlog/monitor:** on-demand only, tightly permissioned and budgeted.

### 23.2. Measure Instrumentation Overhead Directly

~~~text
request p99 before vs after instrumentation
CPU allocation rate / GC pause
cache throughput / source throughput
telemetry bytes/s and queue backlog
metrics active time series
collector/exporter timeouts
~~~

Never let a telemetry exporter block the hot path when the monitoring backend fails. Use bounded queues, sampling, and explicit drop policies—**never** let dropped telemetry turn into cache misses or trigger extra source DB calls.

### 23.3. Beware of Nested Metrics

One logical cache GET can emit L1 miss, L2 miss, source load, and L1/L2 PUT. All are valid events, yet they are not "5 user requests". Define operation scopes, span hierarchies, and metric units clearly to prevent double counting.

## 24. Investigation Workflow: From Symptom to Key Group

When API p99 rises, follow a hypothesis-driven workflow:

~~~mermaid
flowchart TD
    A["API route p99 rises"] --> B{"Cache errors up?"}
    B -->|"Yes"| Err["Inspect Redis/client/network + fallback"]
    B -->|"No"| C{"L1/L2 miss rate up?"}
    C -->|"Yes"| D["Break down by family/group class"]
    C -->|"No"| E{"Redis GET latency/bytes up?"}
    D --> F{"Invalidation/TTL/generation churn?"}
    F -->|"Yes"| Inv["Inspect events, TTL, stale fill, scope"]
    F -->|"No"| Src["Inspect source cost, key fragmentation"]
    E -->|"Yes"| Node["Per-node CPU/network/slots, payload size"]
    E -->|"No"| App["App serialization, GC, thread pool, downstream"]
    Err --> Fix["Canary mitigation & verify correctness"]
    Inv --> Fix
    Src --> Fix
    Node --> Fix
    App --> Fix
~~~

### 24.1. Step 1 — Scope the Route and Time Window

~~~text
Route: GET /api/public/courses
Incident window: 10:00–10:15
Affected: p99 40ms → 1.500ms; 503 0.1% → 4%
Deployment: no/new version? scheduled job? Redis failover?
Traffic: request QPS, tenant tiers, pagination distribution
~~~

Figures are hypothetical. Never inspect a 24-hour average p99 to diagnose a 3-minute spike. Frame the window to include **pre-incident baseline, incident, and recovery**.

### 24.2. Step 2 — Separate L1, L2, and Source

| Signal | Question to ask |
| --- | --- |
| Caffeine hit/miss | Cold deploy, TTL expiry, or memory eviction? |
| Redis client GET errors | Timeouts, connection faults, or cluster redirections? |
| Redis GET p99 | Is the bottleneck client, network, or server? |
| Source load/s | Are cache misses actually hitting the DB? |
| Source query duration / pool wait | One expensive query or too many queries? |
| Invalidation / generation rate | Update or event storm? |
| Payload size / serialization | Big values or a bloated new DTO? |

### 24.3. Step 3 — Break Down by Region and Group Class

Example:

~~~text
courseDetailsV4        L2 miss  100/s  GET p99  4 ms
categoryTreeV3         L2 miss   10/s  GET p99  5 ms
courseSearchPagesV4    L2 miss 3.000/s GET p99 30 ms

Within courseSearchPagesV4:
  category_page         miss 2.400/s
  fulltext_search       miss   500/s
  tag_filter            miss   100/s
~~~

Category pages are clearly the target. You do not need `categoryId` right away; narrowing to **family and group class** first eliminates wrong leads.

### 24.4. Step 4 — Verify the Specific Group With Proper Authorization

If category pages span thousands of IDs, enable bounded top-K sampling for a few minutes, storing only opaque aliases and counts to find the heavy hitter(s). An authorized backend diagnostic tool can resolve the alias to an **approved business scope** without exposing raw Redis keys to frontends. For public categories, displaying the public category ID may be permitted by security policy—never assume the same for personal data.

### 24.5. Step 5 — Corroborate Hypotheses on the Same Timeline

~~~text
10:02 admin bulk publishes 500 courses
10:02 category generation bumps/s jump
10:02 L2 MISS courseSearchPagesV4 jumps
10:02 DB source reads/s jump
10:03 Redis primary B CPU climbs
10:03 route p99 climbs
~~~

Coincidence suggests a hypothesis, not proof. Verify **event IDs, query grouping, cache key generations, source queries, and per-shard traffic**. Never crank up global TTLs as a band-aid before verifying correctness.

### 24.6. Step 6 — Canary Mitigation and Prove Improvement

For example, test replacing **tenant-wide generations** with **per-category generations** on one canary tenant. Measure:

- Invalidation scopes/event.
- Miss/s and source reads/s for the canary.
- API p95/p99 and DB pool wait.
- Stale membership, count, and page correctness.
- Redis memory / old-generation bytes.
- Impact on other categories.

If hit ratio rises while stale-result violations rise too, the change **fails validation**.

## 25. From Diagnosis to Remediation: Match the Hotspot Type

| Hotspot | Check first | Potential remedies | Risk if misapplied |
| --- | --- | --- | --- |
| One public hot key, high L2 GET/s | L1 hit, value size, freshness | Caffeine L1, prewarm, coalescing | L1 staleness, version drift |
| Big cached page | Payload p99, serialization/network | Slim projection, pagination, benchmarked compression | Higher compress/decompress CPU |
| Too many query variants | Canonicalization, uniqueness | Key normalization, admission, size cap | Key collision serving wrong filters |
| Synchronized expiry | TTL distribution and spikes | TTL jitter, refresh-ahead, staged warmup | Jitter exceeding hard age |
| Overly broad invalidation | Event→group mapping | Targeted invalidation / group generation | Missed dependency causing staleness |
| High generation churn | Bumps/s, writes/s | Finer granularity, bounded coalescing in stale budget | Over-coalescing makes data stale |
| Hot Redis shard | Per-node ops/CPU/slots | Better hash tags, distribution, topology scaling | `CROSSSLOT`, losing atomic multi-key ops |
| Unsplittable single hot key | Key GET share, small value | L1, consistency-safe read replicas, redesign | Replica staleness, invalidation fan-out |
| Cold data hogging memory | Bytes vs. hits | TTL/size cap, admission, eviction | Evicting important groups |
| DB source stampede | Concurrent loads/s | Single-flight, bulkhead, prewarm | Deadlocks/fencing bugs if lock flawed |
| L1 heap/GC hotspot | Object size, GC pauses | `maximumWeight`, smaller DTO, fewer variants | Aggressive eviction spikes L2 load |
| Redis timeout during outage | Error rate, client pool | Circuit breaker, bounded fallback | DB overload or security fail-open |

No fix should be judged solely on `cache hit ratio`. Every fix must preserve **freshness, permissions, tenant isolation, and query correctness**, with a rollback plan.

### 25.1. Mitigating Hot Keys With L1: Fast Yet Needs Invalidation

An immutable public category tree fits Caffeine L1 nicely. However, 12 JVMs hold 12 copies; category updates must fan out revision/epoch bumps or bound staleness within the TTL contract. If permissions or secrets require instant revocation, long-lived L1 entries add serious risk.

### 25.2. Key Splitting: Do Not Arbitrarily Fragment One Result

Splitting a large snapshot into fragments shrinks individual GET payloads, yet adds round trips, cross-fragment revision skew, and invalidation fan-out. Split only along **real read units** with an explicit snapshot/version contract.

### 25.3. Conditional Key Replication

A hot public immutable value can be replicated across N read-only aliases to spread GETs across shards if routing and invalidation are designed cleanly. Still:

- Each alias needs consistent TTL/versioning.
- PUT/evict fan-out multiplies by N.
- Clients must pick aliases uniformly and stably.
- Cross-slot Redis Cluster atomicity is not solved automatically.

Never replicate permissions or strongly consistent state just to cut one shard's CPU without proving correctness.

### 25.4. Query Caching and Hot Groups

If `category=42` has thousands of sort/page/filter variations, canonicalize cache keys accurately; **never** drop sort/filter fields to reduce variants and cross-contaminate results. You can cache hot pages (e.g., pages 0–2) and bypass caching for deep pages if reuse is poor, within your source capacity budget.

### 25.5. Protecting the Source During Miss Storms

Local single-flight deduplicates within one JVM. Across JVMs, combine bounded concurrent source calls, optional distributed coordination with owners/fencing, jitter/warmup, and load shedding. Opening a Redis circuit breaker stops Redis calls—it does **not** cap DB fallback by itself.

### 25.6. Do Not Scale Redis to Fix Key Collisions

If `@Cacheable(key="#courseId")` omits tenant or locale, key collisions return wrong data. More Redis CPU/RAM cannot fix that. Observability must separate performance from correctness; fixing key identity and security outranks boosting hit ratio.

## 26. Alerting on SLOs and Anomalies

An alert like "L2 hit ratio below 90%" creates noise on cold or deep-page regions. Combine **user impact, source pressure, and sample volume**.

### 26.1. Meaningful Alerts

~~~text
ALERT: Cache-dependent route p99 exceeds SLO
AND source loads/s exceeds expected budget
AND cache L2 miss rate rises abnormally

ALERT: Redis primary CPU/p99 skew
AND one primary sustained saturation
AND client timeout/error rises

ALERT: Query generation churn
AND bumps/s > baseline
AND hit ratio deteriorates / old-key bytes grow

ALERT: Invalidation lag exceeds data freshness budget
OR stale read detected in correctness canary
~~~

These are **illustrative logic patterns**, not copy-paste production rules. Tune thresholds and windows to baselines, time of day, sample volume, route criticality, and source headroom.

### 26.2. Separate Freshness Alerts From Performance Alerts

A service with a 99% hit ratio and 10 ms p99 can still serve revoked permissions. **Freshness and authorization violations** deserve their own severity rather than waiting for high Redis CPU.

### 26.3. Alerting on Skew

Example ratio:

~~~text
max(redis_primary_ops_per_second)
---------------------------------
median(redis_primary_ops_per_second)
~~~

A persistently high skew ratio flags uneven load distribution; however, small node counts, failovers, maintenance, asymmetric slot assignments, and uneven scaling also influence it. Inspect CPU, network, ops/s, and cluster topology together.

### 26.4. Baseline vs. Anomaly

A homepage seeing 5× traffic on enrollment day can be **legitimate traffic**, not a code bug. Account for periodic baselines, campaigns, traffic shape, and release markers—while still protecting source SLOs when traffic exceeds capacity.

### 26.5. A Lower Metric Is Not Always Good

A drop in Redis commands/s can mean Caffeine hits rose **or** the Redis circuit breaker OPENED and the application is slamming PostgreSQL. Link metrics across every tier and outcome.

## 27. Multi-Tenant Fairness and Shared Resources

In multi-tenant systems, one tenant's hot workload can slow Redis Cluster or DB for everyone else (*noisy neighbor*). Observe enough to enforce fairness without leaking tenant IDs.

### 27.1. Group Tenants by Profile

~~~text
tenant_tier = small | medium | large
traffic_class = normal | burst
cache_family = courseSearchPagesV4
source_load_class = cheap | medium | expensive
~~~

Define classes clearly without encoding sensitive info or putting customer names into labels. During an incident requiring tenant attribution, use authorized diagnostic tools with strict retention and approval.

### 27.2. Fairness Is More Than Per-Tenant Rate Limits

One tenant with many large, low-frequency keys can hog Redis memory; another with a single hot key can hog CPU. You may need **memory/query quotas**, max result sizes, admission control, and workload priority policies.

### 27.3. Never Let Telemetry Become an Enumeration Tool

A dashboard showing "tenant X had 3 medical-treatment search hits" exposes sensitive behavior. Enforce minimum aggregation thresholds, masked cohorts, RBAC, and keep raw values out of labels and tooltips. For personal/permission caches, prefer family-level stats over per-user top-K.

### 27.4. Measure Cross-Tenant Impact

After tuning one group, check p99, hits, and source reads for **non-canary tenants**, since changing Redis shard routing or bulkhead policies can shift contention onto neighbors.

## 28. Test Matrix for Hotspot Observability

| Scenario | Setup | Expected telemetry |
| --- | --- | --- |
| L1 hit | Valid entry in Caffeine | L1 HIT +1, zero Redis GET or source load |
| L1 miss, L2 hit | Entry in Redis | L1 MISS, L2 HIT; zero DB load |
| L1 miss, L2 miss | Absent in both | L1 MISS, L2 MISS, actual source load counted |
| Redis GET timeout | Network/proxy fault | L2 ERROR, not MISS; fallback recorded separately |
| Circuit OPEN | Redis client bypassed | Separate BYPASS/REJECT; Redis ops flat |
| Coalesced source load | 100 readers on same hot key | Source executions far fewer than request misses |
| Concurrent multi-JVM | 12 cold JVMs on same key | Cross-instance load amplification visible |
| Caffeine capacity eviction | Very small `maximumSize`/`Weight` | Region eviction and estimated size pressure |
| Caffeine expiry | Entry past TTL | Expiration and miss separated from explicit invalidation |
| Redis big value | 1 MiB cached result | Payload bytes and network latency rise |
| High key cardinality | Millions of filter/page keys | Metric label series do **not** grow per key |
| Group classifier | Combined category/text/tags | Correct, stable enum class; zero raw values |
| Hot-key sampling | 1 key takes 40% of requests | Top-K estimate identifies heavy hitter in window |
| Top-K estimator error | Two nearly equal hot keys | Reports sampling uncertainty, not exact counts |
| Group skew | Category42 dwarfs others | Group-class metrics + protected drill-down |
| Hash-tag hot slot | Many keys pinned to one Redis slot | Per-primary skew visible; never infer INFO per prefix |
| Partial Redis shard failure | One primary times out | Per-node/client errors; cluster average does not hide it |
| Redis failover | Node roles swap | Dashboards preserve accurate role mapping over time |
| Redis reshard | Slots reassigned | Topology markers prevent mistaking moves for vanished keys |
| Redis INFO stats | Mixed cache/session workloads | Not claimed as per-business-region hit rate |
| MGET vs. GET | Batch of 20 keys | Command count and logical lookups separated |
| Key count by namespace | 1M dynamic keys | No full `KEYS` scans on hot path |
| TTL synchronization | 10,000 entries expire together | Miss spike and source QPS spike align in window |
| TTL jitter | Randomized expiry | Miss spike smooths out while hard freshness holds |
| Group generation churn | Invalidate every second | Bumps/s, misses/s, old-key bytes shift |
| Duplicate events | Same outbox event emitted twice | Events vs. duplicates separated, no double-counted churn |
| Stale fill | Slow loader finishes after bump | Rejected stale fill metric and correctness intact |
| Replica lag | New generation reads old snapshot | Source watermark/lag caught; not labeled fresh |
| Authorization on hit | Permission revoked, entry in L1 | Never served unauthorized; security signal fires |
| Query cache collision | Sort/tenant missing from key | Correctness test fails despite high hit ratio |
| Histogram p99 | Bimodal latency mix | p99 reflects tail with sample count |
| Duplicate metrics binder | Manual + auto in same scope | No double counting |
| Trace sanitization | Synthetic email in request | Zero raw PII in spans/logs/labels |
| Metrics exporter outage | Collector times out | Cache hot path never blocks indefinitely |
| Autoscaling | Replicas 12 → 24 | Per-instance and aggregate metrics accurate |
| Scheduled prewarm | Worker loads 1,000 keys | `cause=PREWARM` not mistaken for user traffic |
| Cold deployment | Fresh JVMs start | L1 hit dips temporarily while source budget holds |
| Scaled-down cache tier | Fewer Redis nodes | Per-primary skew / memory pressure detected |

### 28.1. Group Classifier Unit Tests

~~~java
@Test
void queryWithCategoryOnlyIsCategoryPage() {
    CourseSearchRequest q = new CourseSearchRequest(
        17, 42L, null, Set.of(), 0, 20, "popular");

    assertEquals(KeyGroupClass.CATEGORY_PAGE,
        new CacheGroupClassifier().classify(q));
}

@Test
void fullTextTakesPriorityOverCategory() {
    CourseSearchRequest q = new CourseSearchRequest(
        17, 42L, "redis caching", Set.of(), 0, 20, "relevance");

    assertEquals(KeyGroupClass.FULLTEXT_SEARCH,
        new CacheGroupClassifier().classify(q));
}
~~~

Assumes JUnit 5 and the record/classifier defined earlier. Add tests for tag filters, blank text, null tags, and edge queries so taxonomy rules never drift silently.

### 28.2. Denominator Verification Tests

~~~text
Given: 10 HTTP requests
  7 L1 hits
  3 L1 misses
  2 L2 hits among the 3 L1 misses
  1 L2 miss, 1 source load

Expected:
  L1 hit ratio = 7/10 = 70%
  L2 conditional hit ratio = 2/3 ~ 66,7%
  End-to-end hit ratio = 9/10 = 90%
  Source loads = 1
~~~

Feed known test counters and assert dashboard/PromQL outputs rather than merely checking "the metric exists". Test Redis `ERROR` and `BYPASS` separately so denominators stay clean.

### 28.3. Controlled Load Tests and Fault Injection

1. Stand up 12 JVMs with test Caffeine/Redis/DB.
2. Drive Zipf-like or heavy-hitter traffic with one clear hot category.
3. Capture baseline per-family/group/tier and per-Redis-node metrics.
4. Inject synchronized TTLs, generation bump storms, large values, and partial Redis failures.
5. Record source loads/s, pool wait, Redis p99, API p99, heap/GC, and correctness.
6. Enable canary mitigation and compare against a control group under the same traffic shape.
7. Assert metric label series count does not grow with unique keys or tenants.
8. Wrap up: restore cluster, reconcile data, and verify freshness.

Never inject faults using `FLUSHALL` or `KEYS *` in production. Keep test operations scoped, budgeted, and reversible in a controlled environment.

### 28.4. Testing Observation Overhead

Benchmark the cache hot path with instrumentation **on vs. off**:

~~~text
Caffeine p50/p99 lookup duration
CPU allocation & GC pauses
sustained requests/s
Redis operations/s
telemetry queue bytes/s
active metric series
~~~

If logging every hit adds 2 ms to cache GETs, observability is no longer low-cost. Trim event volume, stick to aggregate counters, and use sampling/differential capture.

## 29. Synthesis Scenario: One Category Overheating Redis and PostgreSQL

Suppose a platform runs:

- 12 Spring Boot instances with Caffeine L1, 4-primary Redis Cluster L2, and PostgreSQL.
- 12,000 search GET/s, 25% hitting Category 42 and the rest spread evenly.
- Category 42 has hot pages and frequent `popularity_score` updates.
- Other groups cache well.
- Category 42's source query averages 250 ms under load.
- Overall dashboard shows ~85–86% end-to-end cache hit ratio, yet search route p99 exceeds 1,500 ms.

Hypothetical observations:

| Group | GET/s | L1 hit ratio | L2 conditional hit ratio |
| --- | ---: | ---: | ---: |
| Category 42 | 3.000 | 30% | 20% |
| Other groups | 9.000 | 90% | 95% |

### 29.1. Source Reads/s by Group

Category 42:

\[
3\,000\times(1-0.30)\times(1-0.20)=1\,680\text{ reads/s}.
\]

Other groups:

\[
9\,000\times(1-0.90)\times(1-0.95)=45\text{ reads/s}.
\]

Total:

\[
1\,680+45=1\,725\text{ source reads/s}.
\]

Category 42 drives **~97.4% of total source reads** in this model despite representing only **25% of HTTP search traffic**. It is a true DB-cost hotspot, not just a Redis GET/s issue.

### 29.2. Overall Hit Ratio Masks the Root Cause

Category 42 end-to-end hit ratio:

\[
0.30+0.70\times0.20=0.44=44\%.
\]

Other groups:

\[
0.90+0.10\times0.95=0.995=99.5\%.
\]

Entire route:

\[
\frac{3\,000\times0.44+9\,000\times0.995}{12\,000}
=0.85625=85.625\%.
\]

An aggregate **85.6%** hides that Category 42 hits only **44%** and generates nearly all source QPS. Never pick a fix just to nudge the global hit ratio above an arbitrary threshold.

### 29.3. Hypotheses and Corroborating Signals

~~~text
H1: frequent popularity updates bump generation across the entire category
  -> measure generation bumps/s + old-key memory + misses after bumps

H2: non-canonical cache keys creating duplicate query variants
  -> measure unique key estimates, filter normalization, schema versions

H3: one Redis primary owns a hot slot via {tenant17} hash tag
  -> measure per-primary CPU/ops/network + slot placement

H4: DB source query is expensive even at moderate QPS
  -> measure query template p99, execution plan, pool wait, index usage

H5: L1 evicting due to big values / heap pressure
  -> Caffeine stats, JVM GC, payload distribution
~~~

These hypotheses are not mutually exclusive. Never dump raw keys via `MONITOR`; rely on group-class instrumentation and scoped top-K sampling.

### 29.4. Why Might the DB Bottleneck?

By Little's Law, 1,680 source loads/s × 0.25s average yields **~420 concurrent in-flight requests** in steady state if the source sustains that throughput. If the connection pool or DB handles only a fraction of that, query durations and queue waits climb sharply, worsening p99. This is a quick sanity check, not formal DB sizing.

### 29.5. Canary Improvement Experiment

Canary on Category 42 queries:

- Identify which fields actually affect membership, sort, or projection.
- Cut unnecessary invalidations via exact group dependencies.
- Canonicalize keys by filter/sort/page/tenant/generation.
- Enable local single-flight and source bulkheads.
- Prewarm page one within budget once source revisions update.
- Restrict caching to high-reuse pages.
- Never expand stale budgets without business approval.

Assume the canary lifts Category 42 L1 hit from 30% to 70% and L2 conditional hit from 20% to 80%. Estimated source reads drop to:

\[
3\,000\times(1-0.70)\times(1-0.80)=180\text{ reads/s}.
\]

A drop from **1,680 → 180 reads/s**—saving **1,500 source reads/s**—if workload and hit ratios hold. Measure actual DB QPS, query correctness, stale age, Redis memory, and API p99; never declare an improvement solely from arithmetic.

### 29.6. Do Not Ignore Primary B Running Hot

Even after source QPS drops, if Redis Primary B still receives most GETs due to a hash tag, Redis p99 can stay high. Keep watching per-primary skew, payload sizes, and client requests. When one hot key cannot be sharded, L1 or a different read model often beats resharding.

### 29.7. Safe Observability Output

General dashboards can show:

~~~text
family=courseSearchPagesV4
groupClass=category_page
L2 misses/s=...
sourceLoadTotalTime/s=...
Redis primary p99=...
~~~

Resolving the specific Category 42 runs inside an authorized diagnostic tool, avoiding `tenantId` or `searchText` metric labels. For groups containing personal student data, restrict drill-downs even further.

## 30. Runbook: First 15 Minutes After Detecting a Cache Hotspot

The runbook below gives **priority order**, not fixed time commitments.

### 30.1. Detect and Scope

1. Record impacted route SLO, p95/p99, error rate, and time window.
2. Identify cache families on that route.
3. Separate L1 hits and L2 hits/misses/errors/bypasses; check sample counts.
4. Compare Redis per-primary CPU, commands, RTT, network, memory, and failovers.
5. Compare source query loads/s, total time, DB pool wait, and app GC.

### 30.2. Classify the Hotspot

~~~text
READ-HOT?        GET/s concentrated on a few keys?
MISS-HOT?        Miss rate and source loads climbing?
BIG-VALUE?       Payload bytes / serialization climbing?
INVALIDATION?    Event-driven bumps/s or evictions climbing?
MEMORY?          Many cold variants / evictions?
HOT-SHARD?       Redis primary/slot skew?
ERROR?           Redis/network/serializer timeouts?
CORRECTNESS?     Stale reads / version drift?
~~~

### 30.3. Protect the Source Immediately If Over Budget

1. Verify/enable source fallback bulkheads and circuit breakers.
2. Trim unhelpful retries and check Redis failure modes.
3. Reserve source capacity for business writes and critical routes.
4. If needed, shed expensive deep-page searches per API contract.
5. **Never** relax stale permissions/authorization just to save hit ratio.

### 30.4. Bounded Drill-Down

1. Select the cache family/group class from aggregate metrics.
2. Turn on time-bounded top-K sampling if needed.
3. Inspect only sanitized aliases/metadata under RBAC and stated purpose.
4. Never run `KEYS *`, `FLUSHALL`, or `MONITOR` arbitrarily.
5. Correlate query family, generation, write events, and physical slots.

### 30.5. Canary, Verify, and Recover

1. Write a falsifiable hypothesis backed by metrics.
2. Ship one small, reversible change.
3. Measure API p99, source QPS, Redis CPU, Caffeine heap, and freshness.
4. Verify query key, filter, tenant, and permission correctness.
5. Roll out gradually within real headroom.
6. Document incident timeline, root cause, alert improvements, and before/after costs.

### 30.6. What Not to Do Under Pressure

Never raise TTLs across every cache family, trigger a global cache wipe, force all keys into one hash tag, log raw Redis keys/values, emit per-user metric labels, or reopen full Redis traffic after failover without watching source capacity. Those moves shift outages around or create new privacy/consistency risks.

## 31. Self-Assessment Questions and Exercises

### 31.1. Questions

1. Why is Redis `keyspace_hits` insufficient to find which cache region has a high miss rate?
2. Distinguish cache region, Redis namespace, key group, hot key, hot slot, and hot shard. Give an example of a namespace spanning four primaries.
3. With 75% L1 hit and 80% L2 conditional hit, what is the end-to-end hit ratio? At 20,000 simple GET/s, estimate source reads/s.
4. Why can a 512 KiB key at 200 GET/s be hotter on the network than a 2 KiB key at 2,000 GET/s?
5. Give two ways equivalent query semantics produce duplicate cache keys. Which fix is right, and which risks collisions?
6. Why avoid `metric{key=rawRedisKey}` even if most keys contain no PII?
7. Does a Count-Min Sketch list the top-100 keys by itself, or does it need a candidate set?
8. When one Redis primary sits at 95% CPU while others sit at 20%, what should you check before resharding?
9. Why does moving a slot fail to spread a single hot key across multiple primaries?
10. Why does a `@Cacheable` method timer miss cache hit latency?
11. Does Caffeine `recordStats()` measure the whole Redis Cluster and each category group?
12. Why can source loader executions differ from cache misses?
13. Distinguish Redis `commandstats` counts from HTTP requests.
14. When invalidation generation jumps from 10 to 11, do generation-10 keys vanish immediately? Which metrics track their memory?
15. Is averaging per-JVM p99s accurate for fleet p99? How should it be aggregated?
16. When the Redis circuit breaker OPENS, server GET/s drops sharply. Why is that not necessarily good news?
17. If Caffeine L1 hit ratio rises via a long TTL yet users see stale statuses, is the change a success or failure?
18. How can you investigate a specific key group without putting raw `userId`/email into Prometheus?
19. Propose two alerts for miss storms and two alerts for freshness correctness.
20. Which tests prove instrumentation creates neither high-cardinality metrics nor L1 hot-path slowdowns?

### 31.2. Suggested Answers

**1.** `INFO stats` is a Redis server/node-level counter unaware of cache names, key prefixes, or Caffeine L1. Instrument the application/cache adapter by family/group class and compare against source loads.

**2.** Region is an application logical family; namespace is a key/prefix convention; group is query keys sharing dependencies; hot key is one high-load key; slot is a hash partition; shard/primary owns a set of slots. A namespace without a constraining hash tag naturally distributes across four primaries.

**3.** \(h_{\mathrm{end}}=0.75+0.25\times0.80=0.95=95\%\). Estimated source reads: \(20\,000\times0.25\times0.20=1\,000/s\) assuming one source call per L2 miss and no bypasses, errors, or coalescing.

**4.** 512 KiB × 200/s ≈ 100 MiB/s vs. 2 KiB × 2,000/s ≈ 3.9 MiB/s payload. Network throughput differs from command QPS; factor in L1 absorption, serialization, and real overhead.

**5.** Tag filters as an unordered set sent in different orders, or default sort omitted vs. explicit. Fix via semantics-preserving canonicalization; stripping filters/sort/tenant to "reduce variants" causes collisions returning wrong results.

**6.** Every key creates a time series driving cardinality and cost, and raw keys can leak PII, secrets, or business info. Use allowlisted group classes and protected, bounded diagnostic samplers.

**7.** Count-Min Sketch estimates counts for queried items; it cannot enumerate heavy hitters on its own. Maintain a candidate set or use a top-K algorithm with explicit trade-offs/error bounds.

**8.** Check per-node ops/network, command mix, payload size, client pools, slot/hash-tag distribution, failover/reshard state, latency, and source impact. Never reshard just because average CPU is uneven.

**9.** A single key belongs to one slot at a time; moving the slot only changes which primary owns it. L1, read models, replication with versioning, or data-access changes may be needed depending on consistency.

**10.** Cache hits bypass `@Cacheable` method bodies; an in-method timer sees only misses/loads, missing interceptor/cache GET latency. Instrument at an outer facade or cache adapter, and time source loaders separately.

**11.** No. Stats belong to one JVM's `Cache` instance, knowing nothing about Redis Cluster or domain groups. Aggregate across instances and classify at the adapter/typed request.

**12.** Single-flight/coalescing shares one loader across misses; one load can populate multiple keys; retries can trigger multiple source calls. Measure separately.

**13.** One HTTP request can run many Redis commands; one `MGET` reads multiple keys; pipelines/functions have distinct semantics. Node-level `commandstats` never map 1:1 to user requests.

**14.** Versioned lookups stop selecting g10 keys, yet g10 entries occupy Redis RAM until TTL/eviction/cleanup. Track bumps/s, estimated old-key bytes, TTL buckets, Redis used memory, and evictions.

**15.** No. The mean of per-JVM p99s is not fleet p99 when distributions and sample counts differ. Aggregate compatible histogram buckets or use a distribution/tracing tool designed for it, showing sample counts.

**16.** An OPEN circuit stops Redis calls, lowering Redis counters while fallback potentially hammers PostgreSQL. Read L1 expirations, source loads, bulkhead rejections, API p99/503, and breaker state together.

**17.** Failure if it violates freshness/correctness contracts. Hit ratio is a means to cut load, never worth trading off correctness or security.

**18.** Start with family/group-class metrics; when needed, use bounded top-K sampling of aliases/opaque handles in an RBAC-protected tool with TTLs and clear purpose. Never put per-user aliases into general metric labels.

**19.** Miss storms: L2 misses/s rising alongside source loads/s and route p99; generation bumps/s rising alongside DB pool wait. Freshness: invalidation lag exceeding SLO; sampled stale-read or required-source-version violations detected.

**20.** Feed millions/thousands of unique keys/tenants and assert active series stay bounded with enum labels; benchmark CPU/allocations/L1 p99 with instrumentation on vs. off; test exporter outages do not block the cache path; inject synthetic PII to verify logs/traces/metrics remain clean.

## 32. Production Checklist for Hotspot Observability

~~~text
BUSINESS GOALS
Do you know which routes/operations need lower p95/p99 and source cost?
Is the cache evaluated on freshness/correctness alongside hit ratio?
Does every family have a clear source of truth, owner, TTL, and invalidation policy?
Do cache changes use baselines and canary/control groups?

GROUP TAXONOMY
Are cache region, namespace, group class, and key identity distinguished?
Does the group classifier use typed requests instead of raw Redis substrings?
Are group classes bounded enums with stable semantics?
Are query filters/sort/page/tenant canonicalized properly?
Are hot keys, hot groups, hot Redis slots, and hot source queries separated?
Does multi-tenant scoping prevent omissions and cross-tenant mixing?

HIT, MISS AND SOURCE
Does L1 hit ratio use real L1 lookups as its denominator?
Does L2 conditional hit ratio count only requests reaching L2?
Does end-to-end hit ratio avoid double-counting multi-op requests?
Are cache ERROR, BYPASS, and EXPIRED separated from normal MISS?
Do Caffeine caches enable recordStats and report from the right instances?
Are actual source loads counted separately from cache misses?
Is single-flight/coalescing measured by actual loaders?
Are source query duration, DB pool wait, and CPU/IO monitored?

METRICS AND CARDINALITY
Do metrics have proper cache family/tier/op/outcome/group-class labels?
Are raw cache keys, emails, tokens, userIds, and dynamic tenantIds kept out of labels?
Is the cardinality budget calculated for label combinations and histogram buckets?
Did a test with 1M unique IDs prove series count stays flat?
Do manual and auto metrics avoid double counting in dashboards?
Do histogram p99s include sample counts and aggregate via buckets properly?
Are timer scopes separated across cache, Redis client, source, and HTTP?
Do Redis GET errors emit error metrics instead of being folded into miss?

REDIS AND CLUSTER
Do you have per-node Redis INFO stats/commandstats/memory/cpu dashboards?
Is it clear that INFO does not return metrics by cache prefix/key group?
Do you measure per-primary ops/s/CPU/network/latency and node roles?
Could hash tags concentrate hot keys onto one slot?
Do you verify resharding will not fix a single hot key?
Are GET/MGET/pipelines counted in proper command/lookup units?
Are arbitrary KEYS *, FLUSHALL, and MONITOR avoided in production?
When SCAN is needed, is it scoped/budgeted/authorized and not treated as a snapshot?
Are big values, payload sizes, network egress, and serializers measured?

TTL, INVALIDATION AND FRESHNESS
Do you track TTL/age buckets and hard freshness deadlines?
Are expiry/eviction separated from business invalidation/generation bumps?
Are duplicate events and wide fan-outs monitored?
Do old-generation keys have TTLs, memory budgets, and residual estimates?
Is commit-to-reader invalidation lag measured within its true scope?
Does Caffeine L1 have revision/epoch invalidation matching freshness SLOs?
Are stale fills/replica lag detected via sourceRevision/watermarks?
Do you avoid raising TTLs solely for hit ratio when stale budgets forbid it?
Do security/permission stale violations alert independently of performance?

TOP-K AND DIAGNOSTIC PRIVACY
Does top-K sampling have bounded memory, windows, and sampling rates?
Are raw Redis keys, PII, and credentials excluded from top-K outputs?
If using HMAC aliases, are secret management, domain separation, and rotation in place?
Does resolving aliases to domain scopes enforce RBAC, audit, and retention?
Do you avoid treating sampled estimates as exact counts?
Does telemetry prevent enumerating sensitive individuals or tenants?

INCIDENT AND OPERATIONS
Do alerts rely on route SLOs, source headroom, and sample volume?
Have you observed L1 behavior during prolonged Redis outages?
Are fallback attempts/s, bulkhead rejections, and DB overload measured?
Does Redis recovery ramp gradually rather than flooding traffic at once?
Does the runbook distinguish read-hot, miss-hot, memory-hot, and invalidation-hot?
Does every canary define abort thresholds and rollback steps?
Have you verified fixes do not shift hotspots onto other tenants or shards?
Does telemetry exporter failure never block the cache hot path?
Are logs and traces free of raw keys/values/tokens, including exception paths?
Have you tested load, TTL expiry storms, cluster failovers, and source saturation?
Are root causes, detection gaps, and preventions recorded post-incident?
~~~

## 33. Conclusion

**Observing hotspots by cache region or key group** connects multiple views: **user routes**, **logical cache families and group classes**, **Caffeine L1**, **Redis L2 and individual shards**, **source queries**, **TTL/invalidation**, and **freshness/correctness**. Looking only at global hit ratios or average Redis CPU misses a small query group generating most DB load, or a hash tag overheating a single primary.

Reliable observability requires a **metric schema with clear units and denominators**, typed-query group classifiers, **bounded low-cardinality labels**, controlled top-K sampling, histograms for tail latency, per-node Redis signals, and sanitized tracing. Respect each tool's boundaries: Caffeine stats are local, Redis `INFO` does not split by cache namespace, server-side `SLOWLOG` differs from client p99, and many cache misses do not equal just as many source executions.

Finally, match the remediation to the **hotspot type**: read-hot keys fit Caffeine L1, big values need payload optimization, synchronized expirations need jitter/refresh, invalidation churn needs exact dependencies, hot shards need slot distribution review, and miss storms need single-flight/bulkheads. Measure **p95/p99, source reads/s, Redis CPU/network, memory, invalidation lag, and correctness** before and after every canary. A cache change is truly successful only when it **cuts latency and origin load without sacrificing freshness, correctness, or data isolation**.
