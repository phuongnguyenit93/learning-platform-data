# Distinguishing Request Hit Ratio from Byte Hit Ratio

## Learning Objectives

After this lesson, you can:

- Define and calculate **request hit ratio** and **byte hit ratio**, specifying the denominator, unit, cache tier, and measurement window.
- Distinguish HTTP requests, per-key cache lookups, Redis commands, object bytes, network transfer bytes, origin bytes, and cache memory.
- Explain why a high request hit ratio can coincide with a very low byte hit ratio, and vice versa.
- Measure real hit/miss values with counters across Caffeine, Redis, Spring Cache, and CDNs without conflating them.
- Handle **unknown miss sizes**, positive/negative hits, stale/invalid hits, compression, range requests, and HTTP 304 responses.
- Calculate multi-tier ratios with conditional denominators, combining request/byte hits with DB QPS, p95/p99, CPU, cost, and correctness.
- Implement metrics, PromQL, dashboards, tests, and a checklist for evaluating cache effectiveness.

## 1. Why Looking Only at "90% Hit Ratio" Can Be Misleading

In the **DATA_CACHING** module, we use cache keys, TTLs, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, and Spring Cache to reduce latency and origin load while controlling freshness and capacity.

A dashboard showing "90% cache hit" without stating **90% of what** is not enough to draw conclusions:

- Did 90% of **cache lookups** find a value?
- Were 90% of **HTTP requests** served by the CDN without reaching the origin?
- Did 90% of **bytes served to clients** come from cache?
- Were 90% of **bytes leaving the origin** avoided?
- Or were 90% of **DB queries** eliminated?

These ratios are not equivalent. A cache might hit 900 small thumbnails while missing 100 large files: request hit ratio reaches 90%, whereas byte hit ratio can be **under 1%**. Conversely, hitting a few large files while missing many small icons can achieve over 99% byte hit with only a 10% request hit ratio.

**Rule:** every ratio must state its **numerator, denominator, unit, population, measurement window, cache layer, and definition of "hit"**.

## 2. Mathematical Definition Over a Unified Lookup Set

Consider `N` **positive-value** reads with measurable sizes within the same window, same cache layer, and same payload format.

For read `i`:

- `H_i = 1` when the cache serves a valid value without loading the source for that lookup; otherwise `H_i = 0`.
- `S_i` is the number of bytes of the **requested** value/representation, whether that read hit or missed.
- `N` is the count of reads in the defined population. Do not confuse an HTTP request with a lookup when a handler can read multiple keys.

**Request hit ratio:**

\[
H_{\mathrm{request}} =
\frac{\sum_{i=1}^{N} H_i}{N} =
\frac{\mathrm{hitCount}}{\mathrm{hitCount}+\mathrm{missCount}}.
\]

**Byte hit ratio:**

\[
H_{\mathrm{byte}} =
\frac{\sum_{i=1}^{N} H_i S_i}{\sum_{i=1}^{N} S_i}
=\frac{\mathrm{hitPayloadBytes}}
{\mathrm{hitPayloadBytes}+\mathrm{missPayloadBytes}}.
\]

Only when both formulas use the **same population** can they be compared directly. If the request hit ratio includes errors/`NOT_FOUND` while the byte hit ratio includes only positive resolved values, explicitly note the two different populations; do not claim the byte hit ratio is a direct size-weighted version of that request hit count.

When the denominator is 0, the ratio is **undefined**; do not default to drawing 100%. Emit a `no_data`/coverage metric or hide the value depending on the dashboard.

## 3. Understanding the Weight of a Single Request

In request hit ratio, each lookup has a weight of **one**, regardless of whether the payload is 1 KiB or 10 MiB. In byte hit ratio, a 10 MiB payload has 10,240 times the impact of a 1 KiB lookup.

```text
A: key a, value 1 KiB,   HIT
B: key b, value 1 KiB,   HIT
C: key c, value 1 KiB,   HIT
D: key d, value 100 KiB, MISS

Request hit = 3 / 4 = 75%
Byte hit    = 3 / (3 + 100) ≈ 2,91%
```

| Metric | What it tells you | What it does NOT tell you by itself |
| --- | --- | --- |
| Request hit ratio | Share of lookups avoiding the miss path | Total bytes, CPU, or cost saved |
| Byte hit ratio | Share of payload bytes served from cache | How many SQL/HTTP requests still reach origin |
| DB query reduction | Actual SQL operations skipped | Per-query byte size and freshness |
| Origin egress bytes | Data transferred out of origin | Query CPU, request count, and access rights |
| Valid hit ratio | Lookups meeting TTL/version/tenant/permission policy | Payload size and cost savings |

A query returning 300 B can consume 200 ms of CPU; a 2 MiB file might just be a fast storage read. Thus **byte hit does not replace request hit, latency, or CPU**.

## 4. Case A: High Request Hit, Low Byte Hit

Suppose a CDN serves over 10 minutes:

- 900 thumbnail requests, 1 KiB each, all HIT.
- 100 large-file requests, 1 MiB = 1,024 KiB each, all MISS.

| Group | Lookups | Size per lookup | Hits | Hit bytes | Miss bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thumbnail | 900 | 1 KiB | 900 | 900 KiB | 0 |
| Large file | 100 | 1.024 KiB | 0 | 0 | 102.400 KiB |
| **Total** | **1.000** | — | **900** | **900 KiB** | **102.400 KiB** |

\[
H_{\mathrm{request}} = \frac{900}{1000}=90\%.
\]

\[
H_{\mathrm{byte}} =
\frac{900}{900+102\,400}
=\frac{900}{103\,300}\approx0.871\%.
\]

**Interpretation:** the cache eliminates 90% of object fetches in the model, yet serves only **0.87% of requested bytes**. If the goal is reducing origin egress, investigate why large files miss: max cacheable object size, TTL, admission, key variants, cache capacity, range handling, or policy bypass.

Assumption in this example: one MISS fetches the full payload from origin without compression, transformation, ranges, or another cache tier. In real systems, **miss payload bytes do not automatically equal origin network bytes**.

## 5. Case B: Low Request Hit, High Byte Hit

Reverse the pattern:

- 100 1 MiB file requests: HIT.
- 900 1 KiB icon requests: MISS.

| Group | Lookups | Size per lookup | Hits | Hit bytes | Miss bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Large file | 100 | 1.024 KiB | 100 | 102.400 KiB | 0 |
| Small icon | 900 | 1 KiB | 0 | 0 | 900 KiB |
| **Total** | **1.000** | — | **100** | **102.400 KiB** | **900 KiB** |

\[
H_{\mathrm{request}} = 100/1000=10\%.
\]

\[
H_{\mathrm{byte}}=
\frac{102\,400}{102\,400+900}
\approx99.129\%.
\]

**Interpretation:** the cache serves nearly 99.13% of payload bytes, yet **900 misses** can still trigger 900 HTTP origin requests, query parses, connections, authentication checks, or DB operations. High byte hit helps bandwidth/egress; low request hit can still strain CPU and origin p99.

| Case | Request hit | Byte hit | Target to inspect |
| --- | ---: | ---: | --- |
| A: thumbnails HIT, large files MISS | 90% | 0,87% | Egress, CDN object-size/TTL |
| B: large files HIT, small icons MISS | 10% | 99,13% | Request rate, CPU, connection pool |

Neither case can be labeled "better" without knowing SLOs, egress pricing, query costs, and business requirements.

## 6. Overall Ratio Is Not the Average of Sub-Ratios

If cache A has 2 hits / 2 requests and cache B has 0 hits / 998 requests:

\[
\frac{100\%+0\%}{2}=50\%
\]

is the average of two **caches**, not the overall hit ratio. The combined ratio is:

\[
H_{\mathrm{all}} =
\frac{2+0}{2+998}=0.2\%.
\]

The same applies to bytes: sum **hit bytes** and **total bytes** before dividing; do not average percentages across Redis nodes, POPs, or hours.

If the population is split into groups `j` with request count `n_j` and hit rate `h_j`:

\[
H_{\mathrm{request}}=
\frac{\sum_j n_j h_j}{\sum_j n_j}.
\]

However, to compute byte hit, knowing only an overall average size per group is **not enough**; if hits and misses have different size distributions, you need:

\[
B_{j,\mathrm{hit}} =
n_{j,\mathrm{hit}}\,\overline{S}_{j,\mathrm{hit}},\quad
B_{j,\mathrm{miss}} =
n_{j,\mathrm{miss}}\,\overline{S}_{j,\mathrm{miss}}.
\]

Then sum bytes per group. Multiplying `requestHitRatio × averageObjectSize` holds only under special distribution assumptions, not as a general formula.

## 7. API Requests Differ from Cache Lookups and Batch Key Lookups

```mermaid
flowchart TD
    A[HTTP GET /homepage] --> S[Spring controller]
    S --> C[Load featured products]
    S --> P[Load promotions]
    S --> L[Load locale strings]
    C --> CH[Caffeine HIT]
    P --> PM[Redis MISS, DB fallback]
    L --> LH[Caffeine HIT]
    CH --> R[Compose response]
    PM --> R
    LH --> R
```

One HTTP request performs **3 cache lookups** and gets 2 hits, so lookup hit ratio = 2/3. Yet that single request still **hits the database** for promotions, so you cannot say 2/3 of HTTP requests were served entirely from cache.

Similarly, one `MGET` can look up 100 keys in a single Redis command. Dashboards might count **1 command**, **100 key lookups**, or **1 API request**. Define them separately:

- `api_requests_total` — client-facing requests.
- `cache_lookup_total` — key lookups after scope checks.
- `cache_items_requested_total` — items in a batch.
- `redis_commands_total` — commands sent.
- `origin_requests_total` / `db_queries_total` — actual load on the origin.

Do not call all of these metrics "requests".

## 8. Bytes Must Be Defined per Layer

One object can have several sizes:

| Unit | Description | When to use |
| --- | --- | --- |
| Logical payload bytes | Value/representation size per defined codec | Comparing hit/miss of objects |
| Serialized value bytes | JSON/Protobuf/codec bytes stored and transferred over Redis | Redis transfer/capacity |
| Compressed HTTP body | Actual gzip/br/identity body size | CDN egress, client bandwidth |
| HTTP wire bytes | Body + headers/overhead if measurable | Network utilization |
| Origin body bytes | Bytes actually sent by origin after miss/revalidation | Origin egress |
| Database result bytes | Data transferred over JDBC/protocol | DB network cost |
| JVM object weight | Heap/reference overhead or `Weigher` estimate | Caffeine capacity/GC |

A `ProductView` can take 5 KiB on the heap, serialize to 1 KiB of JSON, and gzip down to 380 B. **Never put 5 KiB in the denominator and 380 B in the numerator**.

For Redis, consistently measure bytes as **serialized value bytes before sending the Redis command** (or another clearly stated quantity). For CDNs, use the provider's **client body bytes served from cache / all client body bytes served** semantics and document compression/range handling. When tracking origin billing, measure **actual origin egress** separately.

## 9. Miss Size Is Unknown When GET Returns Nil

```text
GET catalog:42
  HIT: serialized value 6 KiB
       hitBytes += 6 KiB
  MISS: size at GET = UNKNOWN
       source loader returns 24 KiB
       missBytes += 24 KiB after successful load/encode
```

A serious mistake is recording `missBytes += 0` on a cache miss and computing `hitBytes/(hitBytes+0)`. The resulting ratio will be **artificially close to 100%**.

Three sound measurement approaches:

1. **Measure after the loader succeeds:** encode/size the value using one consistent codec and add to `missPayloadBytes` for resolved lookups. Reuse the size from the existing serialization pipeline instead of re-encoding solely for measurement on the hot path.
2. **Measure at the HTTP response:** at the edge/CDN, use the body bytes actually served from cache/origin if the provider exports the metric; separate compressed, partial, and transformed data.
3. **Weighted sampling:** if full measurement is too expensive, estimate via sampling with a documented probability; do not present an estimate as a complete census.

When the loader times out, errors, or produces no value, the size **remains unknown**. Use dedicated metrics `unresolved_miss_total`, `unknown_size_total`, and `byte_coverage_ratio` rather than assigning 0 or an arbitrary average.

## 10. A Found Key Is Not Yet a Valid Hit

```text
Redis GET stock:sku42 => value exists
sourceVersion = 20
hardExpiresAt = 10:00
request now = 10:01, requiredVersion = 21

=> PHYSICAL HIT, but INVALID FOR USE.
```

An entry can be rejected for exceeding TTL/hard business deadline, wrong tenant, permission, locale/currency, version floor, invalidation event, or deserialization failure.

\[
H_{\mathrm{physical}}=
\frac{\mathrm{keysFound}}{\mathrm{eligibleLookups}},
\qquad
H_{\mathrm{valid}}=
\frac{\mathrm{entriesServedWithinPolicy}}{\mathrm{eligibleLookups}}.
\]

If the business permits soft-stale responses, record the serving mode separately:

- `fresh_hit` — value is still within soft freshness.
- `soft_stale_served` — old copy returned during refresh per contract.
- `stale_if_error_served` — old copy returned on source error before hard deadline.
- `invalid_entry_rejected` — key existed but could not be used.
- `miss_loaded` — loaded successfully from source.

Only a **valid hit** avoids the origin while maintaining correctness. A stale inventory snapshot must not count as a "successful checkout hit" just because Caffeine found a key.

## 11. Negative Caching, Empty Values, and Unresolved Errors

`NOT_FOUND` or empty results may be cached to avoid repeated origin calls. A **negative hit** avoids a query without having equivalent positive payload bytes.

If you include negative hits in request hit ratio with size=0, the byte ratio does not move; the two metrics now rest on different populations. State clearly:

| Metric | Population |
| --- | --- |
| `all_lookup_hit_ratio` | All defined lookups, including negative hits per policy |
| `positive_request_hit_ratio` | Only successfully returned positive objects |
| `negative_cache_hit_ratio` | Validly served `NOT_FOUND`/empty results |
| `positive_byte_hit_ratio` | Positive resolved values with measurable hit and miss sizes |
| `error/unresolved_lookup_ratio` | Lookups without a trustworthy result |

Do not turn an authoritative `404` into a cached positive hit; do not treat a source timeout as a confirmed negative value.

## 12. Partial Hits, Range Requests, and 304 Responses

A client requests only 1 MiB from a 100 MiB file:

```http
GET /video.bin HTTP/1.1
Range: bytes=1048576-2097151
```

If a chunk-caching system serves 0.75 MiB from cache and 0.25 MiB from origin, the byte hit ratio over **actual requested bytes served** is:

\[
H_{\mathrm{byte,range}}=
\frac{0.75}{0.75+0.25}=75\%.
\]

However, the request may be classified as `PARTIAL_HIT` rather than full HIT/MISS. Not all CDNs support chunk mixing as in this example; follow your provider's metric semantics. Do not put the entire 100 MiB file into the denominator for a request that only asked for 1 MiB.

For conditional GETs:

```http
GET /catalog/42 HTTP/1.1
If-None-Match: W/"catalog-v18"

HTTP/1.1 304 Not Modified
ETag: W/"catalog-v18"
```

A **304** response carries no new JSON body, yet the origin may still spend CPU/Redis/DB time checking the validator. The browser reuses its stored body if present. Separate `fresh_hit`, `revalidated_304`, `origin_200_body`, and actual on-wire bytes. Do not automatically add the stored body size into 304 on-wire bytes when the metric is defined to measure **bytes transferred**.

A browser fresh hit may generate no HTTP network request at all; origin logs and CDN logs cannot observe browser-only hits.


## 13. Calculating Multi-Tier Request Hit Ratio: Always Keep Conditional Denominators

A typical read path has:

```mermaid
flowchart LR
    A[API request] --> L1{Caffeine L1}
    L1 -->|valid hit| R[Return data]
    L1 -->|miss| L2{Redis L2}
    L2 -->|valid hit| R
    L2 -->|miss| DB[(Database)]
    DB --> R
```

Definitions:

- `R`: number of application read requests; e.g., **one key per request**, excluding background refreshes.
- `h_1`: Caffeine hit ratio **across all application reads**.
- `h_2`: Redis hit ratio **across Caffeine misses**.

Then:

\[
R_{\mathrm{L2}} = R(1-h_1),\qquad
R_{\mathrm{DB}} = R(1-h_1)(1-h_2).
\]

Share of requests served by **at least one cache tier**:

\[
H_{\mathrm{L1+L2,request}}
=h_1+(1-h_1)h_2
=1-(1-h_1)(1-h_2).
\]

With `R=10.000/s`, `h_1=60%`, `h_2=75%`:

| Place | Ops/s | Explanation |
| --- | ---: | --- |
| L1 valid hit | 6.000 | Served in JVM |
| L1 miss, reaching L2 | 4.000 | Redis sees only this population |
| L2 valid hit | 3.000 | 75% of 4,000 |
| L2 miss, reaching DB | 1.000 | 25% of 4,000 |
| Served by any cache | **9.000** | 6,000 + 3,000 = 90% of API requests |

**Do not add 60% + 75% = 135%.** 75% is a **conditional** ratio over L1 misses, not 75% of all 10,000 requests.

### What About Adding Browser/CDN?

If a browser and CDN sit in front of Spring, those two tiers can eliminate HTTP requests before an application lookup ever occurs. You need a denominator chain:

```text
Client requests
  - Browser hit => no network request
  - CDN hit => no Spring HTTP request
  - Caffeine hit => Spring receives HTTP request but skips Redis
  - Redis hit => skips DB
  - DB miss path => queries origin
```

**Do not divide Redis hits by client requests without real browser/CDN data.** A downstream tier's ratio is measured only over traffic **that passed the preceding tier**. Each tier may also have background refreshes, retries, or multiple lookups that break a one-key-per-request model.

## 14. Multi-Tier Byte Hit Can Diverge Sharply from Request Hit

Keep the same 10,000 requests/second as before, but with this size distribution:

- 6,000 L1 hits, **1 KiB** each.
- 3,000 L2 hits, **2 KiB** each.
- 1,000 DB misses, **34 KiB** each.

| Outcome | Request count | Payload bytes (KiB) | Serving tier |
| --- | ---: | ---: | --- |
| L1 hit | 6.000 | 6.000 | Caffeine |
| L2 hit | 3.000 | 6.000 | Redis |
| L1+L2 miss | 1.000 | 34.000 | Database |
| **Total** | **10.000** | **46.000** | — |

Cache-served request ratio = `(6.000+3.000)/10.000 = 90%`.

Cache-served byte ratio over **this application read population**:

\[
H_{\mathrm{byte,all}}
=\frac{6000+6000}{46000}
\approx26.09\%.
\]

For L1 alone:

\[
H_{\mathrm{byte,L1}}
=\frac{6000}{46000}\approx13.04\%.
\]

For L2 alone, the L1-miss population has `6.000+34.000=40.000` KiB:

\[
H_{\mathrm{byte,L2\mid L1miss}}
=\frac{6000}{40000}=15\%.
\]

This is a **payload-weighted cache hit ratio**—it does not equal the percentage of bytes crossing Redis TCP or the percentage of DB bandwidth saved; populating from Redis still generates internal traffic, and serialization/codecs can differ.

### Key Points to Remember

- Compute **total bytes** by summing bytes served from each tier over **the same reads and the same codec**.
- An L1 hit must not be double-counted as an L2 hit.
- Redis L2 byte hit over L1 misses has a different denominator than L1 byte hit.
- If a single request assembles multiple values from multiple tiers, do not label the entire request a "cache hit" without stating the rule.
- Separate background warm-up/refresh traffic from read request metrics.

## 15. High Cache Request Ratio Does Not Automatically Mean Proportional DB QPS Drop

For example, an API serves 90% of requests from cache, yet every miss fires **10 SQL queries** (N+1):

```text
10.000 API reads/s
  9.000 valid cache hits/s
  1.000 cache misses/s
      each miss = 10 SQL queries
=> 10.000 SQL queries/s hitting DB
```

Elsewhere, 4,000 cache misses/s where each miss runs 1 cheap indexed lookup can be considerably cheaper.

To evaluate the benefit:

- Count actual `origin_queries_total` before and after.
- Measure DB CPU, I/O, plan/execute time, p95/p99, locks/waits, and connection pool usage.
- Classify misses by TTL, capacity eviction, key collision, invalidation, replica lag, `sourceVersion` mismatch, warm-up, retry, or bypass.
- Distinguish **load coalescing** from miss counts: 1,000 cache misses may trigger only 100 DB fetches if single-flight is effective.
- An SWR background refresh can generate DB QPS even when 100% of user requests hit.

A physical hit count does not reflect avoided origin operations if requests still query lazy relations or verify versions via SQL.

## 16. Caffeine: Built-In Stats Are Mainly Lookup-Based, Not Byte-Based

Caffeine supports statistics via `recordStats()`:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .recordStats()
    .build();

ProductSnapshot value = cache.getIfPresent("catalog:42");

CacheStats stats = cache.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double rate = stats.hitRate();
```

**Note:** Caffeine `stats.hitRate()` measures hit/miss by cache lookups recorded by the implementation, **not byte hit ratio**. `CacheStats` provides load success/failure, evictions, and load time, but does not track bytes per hit/miss value under the semantics defined in this lesson.

If using `Weigher`:

```java
Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(100L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .recordStats()
    .build();
```

This is **weight for eviction/capacity**, not a `bytesServedFromCache` metric. A 5 KiB value requested 1,000 times contributes **5,000 KiB of bytes served** to the byte hit ratio while occupying only 5 KiB of capacity. Conversely, an unread entry in cache carries weight while contributing **0 bytes served**.

### A Note on Stats Scope

When using `getAll`/bulk operations or async/refresh, the unit of hits/misses/loads and events recorded by stats can differ from HTTP request counts. Choose one metric layer as the canonical definition and test the real APIs; do not arbitrarily combine and divide stats across different tiers or cache instances.

## 17. Redis INFO Hits/Misses Are Not Application Byte Hit Ratio

Redis exposes cumulative counters via:

```redis
INFO stats
```

In the output you will see:

```text
keyspace_hits:<counter>
keyspace_misses:<counter>
```

These are server-side Redis key lookup statistics; they do not directly measure:

- Payload bytes served per GET/MGET.
- Cache reads valid under TTL/version/tenant/permission **in Spring**.
- Browser/CDN or HTTP API request ratios.
- SQL queries avoided, or origin bytes not sent.
- Hit ratio for the Catalog service alone if the Redis cluster serves multiple namespaces.

A key can exist in Redis yet be rejected by Spring for an old `sourceVersion`; Redis counted a key hit, but **application valid hit = 0** for that lookup.

### Measuring Over Time Windows Instead of Cumulative Totals

Since `keyspace_hits` and `keyspace_misses` are monotonically increasing counters:

\[
H_{\mathrm{Redis,interval}} =
\frac{\Delta\mathrm{keyspace\_hits}}
{\Delta\mathrm{keyspace\_hits}+\Delta\mathrm{keyspace\_misses}}.
\]

Use deltas/rates, handle restarts/resets and zero denominators; do not compare two cumulative totals across nodes and conclude "cache is healthy today" when workloads changed. In Redis Cluster, aggregate across nodes responsible for the keyspace and avoid double-counting client retries.

### `MEMORY USAGE` Is Not Byte Hit

`MEMORY USAGE key` reports an estimated memory footprint **of an existing key** under Redis encoding; it does not report total bytes read from cache over a window, nor does it give the size of a missing key. Never run `MEMORY USAGE` on every production request just to compute byte hit; it adds round trips/CPU and load.

## 18. Spring Cache: Avoid Being Misled by Proxies, Validation, and `@Cacheable`

A simple service:

```java
@Cacheable(
    cacheNames = "catalogViews",
    key = "#tenantId + ':' + #productId"
)
public ProductView getView(String tenantId, long productId) {
    return repository.findView(tenantId, productId);
}
```

On a cache hit, Spring's advice returns the value **without invoking the method body**. Therefore:

- If you place a counter only **inside the method body**, you will **miss cache hits**.
- If you place a size meter in the repository loader, you only measure **loaded misses**, missing hit bytes.
- If a code path calls `this.getView()` (self-invocation in standard proxy mode), the advice **does not apply**, skewing metrics.
- `RedisCacheManager` may act as L2; if Caffeine L1 hits, Redis stats never see that lookup.
- Application authorization must not live solely inside a cached method body where hits skip it; valid hit metrics must reflect the real permission policy.

### Measure at the Decision Boundary

Build a cache observation decorator, read coordinator, or instrumentation wrapper around **each lookup** after resolving key/tenant, performing validity checks, and recording the true outcome. To measure hit/miss through the Spring Cache abstraction, wrap caches in an instrumented `Cache` decorator via `CacheManager` and obtain sizes from the actual serialization pipeline—not just around the repository function.

To preserve correctness, separate **business invariants at the source** from the cache read path: a high read hit ratio does not prove payment or inventory invariants were verified.

## 19. Micrometer: Recording Both Counters Independently

Here is a Java example for **positive resolved lookups** with known size. The call site determines the `hit` or `miss` outcome after the value is validated or loaded from the source and scope is verified:

```java
import io.micrometer.core.instrument.MeterRegistry;

public final class CacheReadMetrics {
    private final MeterRegistry registry;

    public CacheReadMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordPositive(
            String namespace,
            String tier,
            boolean cacheHit,
            long serializedBytes) {
        if (serializedBytes < 0) {
            throw new IllegalArgumentException("size unknown");
        }
        String outcome = cacheHit ? "hit" : "miss";

        registry.counter(
            "cache_positive_lookups",
            "namespace", namespace,
            "tier", tier,
            "outcome", outcome
        ).increment();

        registry.counter(
            "cache_positive_payload_bytes",
            "namespace", namespace,
            "tier", tier,
            "outcome", outcome
        ).increment(serializedBytes);
    }
}
```

**What this code enforces:**

1. Outcome `hit` is recorded only when the value satisfies TTL/version/scope/security; `miss` when a positive value is resolved by the source.
2. Size uses the **same codec** for hits and misses. Do not populate miss byte counters before having the actual result.
3. Counters are per cache tier: an L1 miss and an L2 miss are **two distinct events**; do not sum them into one global ratio without aligning populations.
4. This is a metrics layer, **not a complete cache implementation**. Source timeouts, negative hits, stale serves, stale refills, corrupt values, and unknown sizes need separate metrics.
5. Never use unbounded `namespace` or `tier` tags. Use application-controlled finite enums; never pass raw keys or `userId` into tags.

### Beware of Double Serialization

If the value is already serialized into `byte[]` for Redis, take `encoded.length` right at the boundary. If Caffeine only holds Java objects, **do not re-serialize on every hit** just to measure size: encoding every request can destroy the cache's benefit. Store `measuredPayloadBytes` alongside the immutable cached value, or instrument the shared codec. Clearly note if a value is an estimate or cached size.

One metric is "payload size", **not** "heap memory usage", because JVM object overhead and allocator behavior differ from serialized bytes.

## 20. Counters Must Be Consistent and Have Full Coverage

Recommended minimum set:

| Counter or gauge | Purpose | Value type |
| --- | --- | --- |
| `cache_positive_lookups_total{outcome}` | Hits/misses resolved to a positive value | Integer counter |
| `cache_positive_payload_bytes_total{outcome}` | Bytes of those exact lookups | Bytes counter |
| `cache_lookup_unknown_size_total` | Size unknown, excluded from byte population | Counter |
| `cache_lookup_unresolved_total{reason}` | Errors/timeouts without verified payload | Counter |
| `cache_negative_hit_total` | Separate negative caching | Counter |
| `cache_invalid_entry_rejected_total{reason}` | Physical hit but not valid | Counter |
| `cache_stale_served_total{policy}` | Valid SWR/SIE but not fresh | Counter |
| `cache_refresh_source_requests_total` | Background refresh loads | Counter |
| `cache_read_latency_seconds` | Lookup/cache/coordinator duration | Histogram/timer |
| `cache_value_size_bytes` | Distribution of positive value sizes | Sampled histogram / distribution summary |
| `cache_evictions_total{cause}` | Capacity/expiry/explicit invalidation | Counter |
| `source_sql_queries_total` | Actual DB load | Counter |

These metric names are **proposed conventions**; Micrometer's Prometheus exporter may append `_total` and normalize names depending on registry/version. In implementation, verify **actual exported series names** and avoid defining duplicate series under different library conventions.

Keep **sampled value size histograms** distinct from **cumulative payload bytes**. Histograms measure distribution; counters measure total throughput and work cleanly for ratios over time.

## 21. PromQL: Never Average Pre-Divided Ratios

Suppose Prometheus exports the two counters `cache_positive_lookups_total` and `cache_positive_payload_bytes_total` with `outcome="hit|miss"` over the same population.

Request hit ratio over a 5-minute window:

```promql
sum(rate(cache_positive_lookups_total{outcome="hit"}[5m]))
/
sum(rate(cache_positive_lookups_total{outcome=~"hit|miss"}[5m]))
```

Byte hit ratio over the same window:

```promql
sum(rate(cache_positive_payload_bytes_total{outcome="hit"}[5m]))
/
sum(rate(cache_positive_payload_bytes_total{outcome=~"hit|miss"}[5m]))
```

**Usage warning:** apply consistent `namespace`/`tier`/`environment` filters to **both numerator and denominator** when scoping to a specific cache or tier. Never sum L1 and L2 into the same formula when the denominator double-counts requests traversing multiple tiers.

### Ratio per Tier

```promql
sum by (tier) (
  rate(cache_positive_lookups_total{outcome="hit"}[5m])
)
/
sum by (tier) (
  rate(cache_positive_lookups_total{outcome=~"hit|miss"}[5m])
)
```

This is the ratio over **traffic reaching each tier**, not the percentage of all client requests. When a tier has no requests in the window, denominator = 0 makes the ratio **undefined**; dashboards should show "no data" rather than reporting 100% or treating 0% as a failure.

### Formulas to Avoid

```text
WRONG: avg(instant_hit_ratio{instance=...})
       when instances carry vastly different traffic.

WRONG: bytes_cache_hit / requests_cache_total
       because numerator is bytes and denominator is requests.

WRONG: request_hit_ratio * avg_value_bytes
       treated as total hit bytes when hit and miss sizes differ.

WRONG: L1_hit_ratio + L2_hit_ratio
       when L2 ratio's denominator is only L1 misses.
```

### Counter Resets, Histograms, and Windows

`rate()` handles counter resets under Prometheus semantics, but queries and counters still need enough samples and stable labels; rollouts/restarts can make short windows noisy. Watch actual QPS and sample counts alongside ratios. Under low traffic, use longer windows at the cost of slower detection; compare `5m` and `1h` per SLO.

## 22. Dashboards Must Show Both Ratios Side by Side, Not Substitute One for the Other

A good cache dashboard should start with the same top row:

| Panel | Unit | Denominator |
| --- | --- | --- |
| **Valid positive request hit** | % | Positive resolved lookups |
| **Positive byte hit** | % | Positive resolved payload bytes |
| **Eligible lookup QPS** | lookups/s | Within selected namespace/tier |
| **Hit/miss bytes per second** | bytes/s | Same codec and population |
| **Unknown-size coverage** | % | Positive/resolved attempts with/without size |
| **Origin requests/SQL QPS** | requests/s or queries/s | Counted at origin |
| **Origin egress** | bytes/s | Counted on origin network |
| **API p95/p99** | ms | End-to-end user requests |
| **Stale/invalid rejected** | count/s | By business/TTL/version/permission |
| **Capacity, evictions, memory/GC** | items, bytes, pause ms | Physical tier |

### Useful Drill-Downs

- By **cache tier**: browser/CDN/Caffeine/Redis/DB.
- By **endpoint class**: detail/list/search/static/download.
- By **payload size bucket**: small/medium/large with fixed boundaries.
- By **outcome**: fresh hit, valid stale, miss, invalid reject, negative, error.
- By **tenant class/region** if volume is high enough and labels contain no PII.
- By **reason**: capacity eviction, TTL, invalidation, version mismatch, authorization, timeout.

A "request hit drop" can happen because traffic shifted from thumbnails to large files; distinguish a **workload mix shift** from a cache regression. A byte hit drop can stem from policies excluding large files or compression changes, even when request hit ratio stays flat.


## 23. Traffic Mix Shifts Can Move Ratios Without Any Cache Failure

Suppose each endpoint group keeps its own internal efficiency unchanged:

| Group | Internal hit ratio | Before deploy | After deploy |
| --- | ---: | ---: | ---: |
| Product detail (hot) | 95% | 9.000 req | 2.000 req |
| Product search (dynamic) | 20% | 1.000 req | 8.000 req |

Before deploy:

\[
H_{\mathrm{before}}
=\frac{9000\times0.95+1000\times0.20}{10000}
=87.5\%.
\]

After deploy:

\[
H_{\mathrm{after}}
=\frac{2000\times0.95+8000\times0.20}{10000}
=35\%.
\]

Neither endpoint **changed its own hit ratio**, yet the overall ratio plunged because the traffic mix shifted. Do not rush to blame the deploy for breaking the cache when traffic simply shifted to search with unrepeated keys.

For byte hit, the same effect applies plus sensitivity to **payload size distribution**. Adding one 50 MiB video can pull down the byte hit percentage even while every small JSON request keeps hitting as before.

### Order for Reading the Dashboard

1. Compare total request QPS, bytes/s, size distribution, and endpoint classes.
2. Break down hit/miss by namespace, tier, size bucket, and time window.
3. Check whether cache evictions/TTL/invalidations increased.
4. Confirm whether instrumentation changed definitions in the deploy.
5. Only then hunt for admission bugs, key cardinality, replication, Redis availability, or source behavior.

If a deploy changed how requests are counted (from per-command to per-key), **do not compare old and new metrics as a continuous time series**. Annotate semantic changes or create a new metric version.

## 24. Admission/Eviction: Optimizing Request Hit and Byte Hit Can Conflict

A bounded cache must choose which values to keep. Different objectives favor different keys:

- **Request hit** favors frequently accessed keys regardless of payload size.
- **Byte hit** may favor keys with high total reused bytes to cut egress.
- **CPU savings** favors expensive computations or SQL queries, even with tiny outputs.
- **p99 SLO** favors the tail-latency read path, which may match neither the largest nor most frequent key.
- **Business correctness** requires dropping invalid entries even if hit ratio drops.

Example where cache budget holds only one of two keys:

```text
Key A: 1000 requests/day × 1 KiB × SQL cost 10 ms.
Key B:   10 requests/day × 5 MiB × SQL cost 1 ms.

If keeping A:
  many request hits; saves ~10 seconds of SQL work/day
  (assuming every lookup turns into a hit).

If keeping B:
  many payload bytes served from cache;
  few request hits and little SQL time saved.
```

The choice cannot be made from a single ratio. Factor in entry size, refill cost, TTL, churn, skew, cache RAM/network, and traffic volatility.

### Admission Policies

- `maximumSize` by entry count fits when value sizes are fairly uniform.
- `maximumWeight`/weigher fits when value sizes vary widely, though weight should model capacity cost, **not bytes served**.
- Cache **hot keys** with high reuse; avoid one-hit-wonder search queries.
- TTLs/hard deadlines must be governed by freshness/contracts, **never extended just to make hit ratio look nice**.
- For huge objects, consider chunking/streaming strategies instead of stuffing monolithic values onto the heap.

Over-optimizing byte hit can fill the JVM with large objects, triggering GC and hurting request hit for millions of small values. Conversely, over-optimizing request hit can leave large files missing repeatedly and spike origin egress.

## 25. Use a Cost Model Instead of Chasing Percentages

A model evaluating the benefit of a valid hit:

\[
\mathrm{Benefit}_{i}
=\mathrm{AvoidedOriginCost}_{i}
-\mathrm{IncrementalCacheCost}_{i}.
\]

For a given value, `AvoidedOriginCost` may include:

- Avoided DB query CPU/time.
- Avoided DB/origin egress bytes.
- Avoided connection time, serialization, DTO mapping, and network transit.
- Freed connections and threads.
- Reduced overload risk during traffic bursts.

`IncrementalCacheCost` may include:

- Caffeine heap/GC, Redis RAM/replicas, network, and serialization.
- Cache refreshes, consistency events, invalidation, and reconciliation.
- Operations, backup/security, failover, and monitoring.
- Staleness/correctness risk that must be governed under contract.

**Never assume a 90% request hit cuts the DB bill by 90%.** Much of a DB cluster's cost is fixed and cannot scale down immediately; an L1 hit avoids a Redis GET without directly saving a SQL query if the request wouldn't have hit SQL anyway.

### Hypothetical Cost Example

Suppose caching avoids **2 million** equivalent queries/day; measured marginal avoidable origin cost is **$0.00003/query**. Caching adds $45/day:

\[
\mathrm{GrossSaving}
=2{,}000{,}000\times0.00003=\$60/\mathrm{day}.
\]

\[
\mathrm{NetSaving}
=\$60-\$45=\$15/\mathrm{day}.
\]

These figures are **illustrative assumptions**, not service quotes or investment advice. If you must keep the same DB instance running, `0.00003 USD/query` must be proven as a **marginal avoidable cost**; do not mechanically divide the total DB invoice by query count.

## 26. Verifying Metrics with a Reproducible Event Table

An integration test should generate a sequence of events with known sizes and outcomes:

| Order | Key | Size | L1 | L2 | Origin |
| --- | --- | ---: | --- | --- | --- |
| 1 | A | 1 KiB | HIT | Not called | Not called |
| 2 | B | 2 KiB | MISS | HIT | Not called |
| 3 | C | 8 KiB | MISS | MISS | Load succeeded |
| 4 | A | 1 KiB | HIT | Not called | Not called |
| 5 | D | 16 KiB | MISS | MISS | Load succeeded |

Over the population of 5 positive resolved lookups:

\[
H_{\mathrm{L1,request}} = 2/5=40\%.
\]

\[
H_{\mathrm{L1,byte}}
=\frac{1+1}{1+2+8+1+16}
=\frac{2}{28}\approx7.14\%.
\]

Across the 3 L1 misses, L2 hits key B once:

\[
H_{\mathrm{L2,request\mid missL1}} = 1/3.
\]

\[
H_{\mathrm{L2,byte\mid missL1}}
=\frac{2}{2+8+16}=\frac{2}{26}\approx7.69\%.
\]

All cache tiers combined serve 3 requests and `1+2+1=4 KiB`:

\[
H_{\mathrm{all,request}}=3/5=60\%,
\qquad
H_{\mathrm{all,byte}}=\frac{4}{28}\approx14.29\%.
\]

**Assertions:** L2 counters record only 3 requests (not 5); L2 denominator bytes are 26 KiB. DB loads happen exactly **2** times, with total positive origin miss payload equal to **24 KiB** under the assumption.

### Testing Counter Resets After Restart

Restart a cache/Redis node between two measurements. Ensure time-window/rate aggregations handle resets cleanly without producing "-100% byte hit" or invalid spikes. If metric tags change on node failover, dashboards must still group cleanly by cluster/service without double counting.

## 27. Observability Test Matrix

| Scenario | Common pitfall | Required test assertion |
| --- | --- | --- |
| Positive L1 hit | Measuring only Redis GET | Counts L1 lookup/bytes properly; L2 untouched |
| Positive L2 hit | Inconsistent sizing in L1 loader | Sizes value via unified Redis decode/codec |
| Positive miss | Defaulting miss bytes to 0 | Records size after successful source load |
| Source timeout | Setting unknown miss size to 0 | Increments unresolved/unknown counters without skewing byte ratio |
| Negative hit | Mixing NOT_FOUND into positive bytes | Separates negative-hit population |
| Invalid version | Redis physical hit rejected | Counts `invalid_entry_rejected`, not valid hit |
| Permitted soft stale | Mixing SWR with fresh | Tracks stale policy and `sourceLoadedAt` separately |
| Hard stale | Value exists past deadline | Not counted as valid hit, rejected |
| Wrong tenant/role | Cache key missing scope | Authorization not bypassed; never counted as valid hit |
| Caffeine stats | Treating `stats.hitRate` as byte ratio | Dedicated instrumented size counters exist |
| MGET 100 keys | One operation counted as 100 HTTP requests | Clear per-operation/per-key rules |
| HTTP 206 | Counting full object despite Range | Uses actual requested/served bytes |
| HTTP 304 | Counting 304 body bytes as full stored object | Wire body is 0; revalidation counted separately |
| gzip/br | Hit size compressed, miss size uncompressed | Uses consistent representation/encoding |
| L1 restart | Cold L1, warm L2 | Per-tier denominators accurate, origin QPS accurate |
| Redis failure | Mass L2 miss/bypass | Bulkhead/timeout and true source load metrics |
| Cache stampede | 1000 misses trigger only 1 loader | Miss count differs from source call count |
| Background refresh | Mixed into user hit ratio | Separate refresh counters |
| Write invalidation | Physical key hit with old `sourceVersion` | Valid hit requires valid version |
| Multiple instances | Wrong `avg(instance hit ratio)` | Sums counters before dividing |
| Workload mix shift | Misdiagnosed as cache regression | Endpoint/size-bucket drill-down |
| Metrics rollout | Counter definition changes | Versioned/annotated dashboard; comparator test |
| High-cardinality labels | Raw cache key as metric tag | No data leak or TSDB explosion |

### How to Test HTTP/CDN

Using `curl -I` to inspect body size is insufficient: HEAD has no body like GET. Use provider logs/metrics or load-test instrumentation capturing **actual response body bytes** per status/encoding/range. For browser-only hits, measure via RUM/client-side instrumentation if genuinely needed and permitted by users/design; never infer them from origin logs.

## 28. Alerting: Do Not Page on Hit Ratio Alone

If request hit drops from 90% to 60%, the cause could be new traffic, a rolling deploy, cache warm-up, frequent invalidation, or a Redis outage. A ratio-only alert creates noise.

Recommended **composite** alert conditions:

- `valid request hit` drops persistently over a window with sufficient samples.
- `byte hit` drops **and** origin egress exceeds budget.
- `DB QPS/CPU/connection wait` rises alongside L1/L2 misses.
- `cache eviction/memory pressure` rises alongside misses on hot keys.
- `cache invalid/stale rejected` increases with commit/invalidation lag.
- `unknown-size coverage` drops: byte hit ratio may be wrong due to instrumentation gaps.
- `stale-if-error served` increases while HTTP 200 stays high—the origin may be failing.
- `p99 API latency` breaches SLO and business requests are affected.

### Alerting on Cost/SLO Instead of Generic Percentages

Example:

```text
ALERT:
    CDN byte hit ratio < threshold in 15m
AND origin egress bytes/s > budget
AND measurement coverage >= required threshold

SEPARATE ALERT:
    Catalog API valid request hit falls
AND DB query p99 or QPS exceeds SLO
```

Thresholds must come from your system's baseline and error budget; there is no universal **80% hit** rule for every cache. At low traffic, ratios fluctuate wildly; enforce minimum-traffic gates and check size coverage.

## 29. Hands-On Exercise: Choosing Metrics for Caffeine–Redis–CDN

A catalog system has **6 Spring Boot instances**, each with Caffeine L1, shared Redis L2, PostgreSQL as authoritative source, and a CDN for product images. Over 5 minutes:

- App receives **10,000 positive reads**; each request fetches one value.
- 6,000 L1 hits, 1 KiB payload each.
- 3,000 L2 hits, 2 KiB payload each.
- 1,000 DB misses, 34 KiB payload each.
- Redis may also receive requests from other services and background warm-up.
- The image CDN receives 900 thumbnail requests (1 KiB HIT) and 100 video requests (1 MiB MISS).
- Other resources return `404` and `304`, which must not pollute the positive resolved population.
- Some Redis entries exist physically but are rejected because `sourceVersion` is below `minimumVersion`.

**Tasks:**

1. Define **request hit ratio** and **byte hit ratio**, giving formulas and units.
2. Compute overall app request hit and overall app byte hit in the given population.
3. Compute L1 request hit and Redis L2 request hit **conditional on L1 misses**.
4. Compute L1 and L2 byte hit with each tier's proper denominator.
5. Compute expected DB queries if each app miss runs one SQL query, with no refresh or retries.
6. Compute request hit and byte hit for the CDN thumbnails/videos.
7. Explain why a 90% CDN request hit does not mean origin egress dropped to 10%.
8. If all 1,000 DB misses have unknown size at cache lookup time, what must instrumentation do to avoid biased ratios?
9. If DB times out on 100 misses leaving payloads unresolved, how should coverage and errors be displayed?
10. Distinguish cached `NOT_FOUND` from a positive hit and explain why a 404 shouldn't be assigned an arbitrary 1 KiB size.
11. If the CDN serves only 1 MiB of a 100 MiB file via Range, what is the denominator?
12. If HTTP 304 sends no body yet called the origin, which components should be measured?
13. Redis `keyspace_hits` increases while app valid hit drops: what could cause this?
14. Design two counters and PromQL queries for Catalog Redis tier request/byte hit.
15. Why might the average hit ratio across 6 Spring instances differ from the global hit ratio?
16. Design a dashboard linking request/byte hit with DB CPU, egress, origin QPS, p99, and invalid-version rejections.
17. If the cache receives many never-repeated search keys, how should admission/TTL/weight be measured and tuned?
18. When adding a new large file type, how do you distinguish a mix shift from a cache regression?

### Reference Solutions for Key Calculations

| Question | Result |
| --- | --- |
| L1 request hit | `6.000 / 10.000 = 60%` |
| Redis L2 request hit on L1 misses | `3.000 / 4.000 = 75%` |
| App overall request hit | `9.000 / 10.000 = 90%` |
| App overall byte hit | `12.000 / 46.000 ≈ 26,09%` |
| L1 byte hit | `6.000 / 46.000 ≈ 13,04%` |
| L2 byte hit on L1 misses | `6.000 / 40.000 = 15%` |
| DB misses | `1.000 SQL requests` assuming 1 query/miss |
| CDN request hit | `900 / 1.000 = 90%` |
| CDN byte hit | `900 / 103.300 ≈ 0,871%` |

These formulas assume the same codec, measurable sizes for all positive values, and no differing partial/range/compression modes across the compared population. Real systems also have retries, refreshes, multi-key reads, and cache bypasses.

## 30. Metric Design and Operations Checklist

- [ ] Distinct names assigned for HTTP requests, cache lookups, Redis commands, and DB queries.
- [ ] Denominators known for request hit and byte hit; never divide bytes by request count.
- [ ] Byte size uses a consistent definition (serialized value, HTTP body, origin egress).
- [ ] Both hits and misses have measured sizes, or coverage/unknown-size is reported explicitly.
- [ ] Negative hits, unresolved timeouts, and errors are not accidentally mixed into the positive bytes population.
- [ ] Physical key hits are not treated as valid hits if TTL/version/tenant/permission checks fail.
- [ ] Fresh, SWR, SIE, invalid/stale rejection, and miss outcomes are separated.
- [ ] L1/L2/CDN ratios use conditional denominators; tier hit ratios are never added together.
- [ ] Warnings exist when instrumentation semantics change across deploys or SDK versions.
- [ ] Aggregations use `sum(hit counts)/sum(total counts)`, never arbitrary `avg(percentage)`.
- [ ] Time windows have sufficient requests, handling counter resets/restarts and zero denominators.
- [ ] Caffeine `CacheStats.hitRate` is not called byte hit; capacity weight is not bytes served.
- [ ] Redis `keyspace_hits/misses` is not called the request hit of a single HTTP API/tenant.
- [ ] Miss size is recorded after the source returns a value or flagged as unknown.
- [ ] Value-size histograms and traffic byte counters are not confused.
- [ ] HTTP 206 ranges, compression, and 304s are measured with true semantics/bytes.
- [ ] CDN response cache hits are not treated as DB L2 hits; browser hits are not inferred from server logs.
- [ ] Background refreshes, retries, and hot-key single-flight are measured separately.
- [ ] Size buckets/endpoint classes are available to spot workload mix shifts.
- [ ] Cache keys, PII, and tokens never appear in metric labels or uncontrolled raw logs.
- [ ] Origin QPS, source CPU/I/O, network egress, p95/p99, and cost metrics sit alongside hit ratios.
- [ ] Tests cover known-size/outcome fixtures, source failures, wrong versions, and multi-instance aggregation.
- [ ] Admission/eviction/TTL decisions follow reuse, cost, capacity, and correctness—not just hit %.
- [ ] Dashboards state traffic population, time window, byte unit/codec, and unmeasured data.
- [ ] Alerts rely on SLO/cost, measurement coverage, and real baselines rather than generic thresholds.

## Conclusion

**Request hit ratio measures the share of lookups served from cache, whereas byte hit ratio measures the share of payload bytes served from cache.** The two can differ by orders of magnitude because requests can carry tiny or huge payloads. In `DATA_CACHING` using Caffeine, Redis, Spring Cache, or a CDN, always fix the **denominator, cache tier, byte unit, population, and valid-hit definition**—and especially avoid assigning size=0 to unknown misses or adding conditional ratios. To evaluate whether a cache actually works, pair request hit and byte hit with **origin QPS, CPU/I/O, egress, p95/p99, cost, version/TTL correctness, and measurement coverage**. Only then does a dashboard reflect true operational value rather than a flattering, misleading percentage.
