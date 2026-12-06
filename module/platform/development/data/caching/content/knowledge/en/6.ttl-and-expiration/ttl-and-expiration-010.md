# Governing Serving Stale Data After Expiration

> **Module:** DATA_CACHING · **Chapter:** TTL and Expiration

A cache entry that just passed its TTL does not mean the data inside instantly becomes invalid from a business perspective. A product description may still remain usable for a few dozen extra seconds; conversely, a recently revoked access permission must take effect immediately. **Controlled serving of stale data** (*serve stale*) lets certain read paths continue using values past their *freshness lifetime* while refreshing or when the data source temporarily fails. This is an intentional trade-off among latency, availability, and freshness, not a mode for returning stale data unconditionally.

In the **DATA_CACHING** module, the goal is to reduce latency and data-source load while controlling **correctness, freshness, and capacity**. This lesson explains *stale-while-revalidate* (SWR), *stale-if-error* (SIE), hard expiration cutoffs, invalidation and concurrency handling, and connects them to Redis, Caffeine, Spring Cache, and HTTP caching.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish fresh TTL, soft expiration, hard expiration, and physical cache retention time.
2. Configure SWR/SIE windows and maximum staleness limits for a data class.
3. Decide when serving stale is allowed, when the source must be read, and when errors must be returned.
4. Explain why `expire-after-write`, Redis TTL, or `@Cacheable` alone are insufficient to enforce conditional stale policies.
5. Prevent simultaneous refreshes, overdue refreshes, backward overwrites, and serving stale after invalidation events.
6. Design metrics and test cases proving latency improvements while preserving correctness.

## 2. Freshness Expiration Does Not Mean Serving Stale Forever

Simple cache-aside typically has two paths: cache hit returns data; cache miss or expired key reads the authoritative source. To serve stale, you must **retain the payload longer than the fresh duration** and include logic deciding under what conditions it may still be used.

| Concept | Meaning | Behavior |
| --- | --- | --- |
| **Fresh** | Entry is still within ideal data age | Return immediately if key and permissions are valid |
| **Soft expiration** | Fresh age elapsed yet payload still exists | Begin evaluating stale-serving/refresh policy |
| **SWR** | Window permitting old copy return while refreshing | Return old copy and coordinate background refresh |
| **SIE** | Window permitting old copy **if source has an eligible error** | Attempt source; fall back only on transient failure |
| **Hard cutoff** | Data age exceeded permitted threshold | Do not return old copy even when source fails |
| **Physical expiration** | Redis/Caffeine removes entry per TTL | Payload is gone and unavailable for stale serving |
| **Eviction** | Provider removes entry due to capacity limits | Payload can disappear before hard cutoff |
| **Invalidation** | Evidence exists that data is no longer valid | Entry must be removed/blocked immediately per contract |

TTL expresses a time policy; it **does not self-prove** that data remains valid regarding access permissions, schema, content, or update ordering.

### 2.1. Why Simply Lowering TTL Can Hurt

Suppose a public catalog API serves 500 requests/second with data changing a few times daily. A 10-second TTL expires hot keys frequently and sends many requests querying the database together, driving up p99. A short SWR window helps keep latency steady and lets one loader update. Yet if the API decides whether a user is authorized to transact, even a 10-second serve-stale policy may be unacceptable. **Choose by data class and harm of staleness**, never one TTL across an entire endpoint.

## 3. Three-Timestamp Model

An easily verifiable model wraps the value with logical deadlines and source version:

~~~json
{
  "schemaVersion": 3,
  "sourceVersion": 781,
  "loadedAt": "2026-01-12T09:00:00Z",
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "sieUntil": "2026-01-12T09:03:00Z",
  "value": {
    "courseId": 735,
    "title": "Cache Design",
    "category": "Backend"
  }
}
~~~

With these timestamps, an example policy is:

| Read Time | State | When May Old Data Be Returned? |
| --- | --- | --- |
| Before 09:01 | Fresh | Returned immediately unless invalidated |
| From 09:01 to before 09:01:30 | SWR | Old copy returned while triggering bounded refresh |
| From 09:01:30 to before 09:03 | SIE-only | Old copy returned **only** when source read encounters an eligible transient error |
| From 09:03 onward | Hard expired | Old copy **must not** be returned, even on source error |

~~~text
09:00                  09:01      09:01:30              09:03
  |----------------------|-----------|----------------------|
        FRESH               SWR              SIE-only             HARD
     return directly     stale +         stale only on         reject stale
                         refresh        eligible source error
~~~

**Deadlines must be anchored to the last successful source validation/load**. If a refresh fails, do not reset `loadedAt` or `sieUntil`. Otherwise, a prolonged outage can extend old data indefinitely.

### 3.1. From When Is Age Counted?

In simple apps, `loadedAt` is when data loaded successfully. If the source provides a record timestamp/version, distinguish **cache copy age** from **age of the source data itself**. For example, a response loaded at 09:00 from a replica lagging by 5 minutes is not automatically as fresh as primary data at 09:00. For tight freshness requirements, verify replica lag, `sourceVersion`, and source update timestamp.

Instances should synchronize clocks and define acceptable skew when comparing UTC deadlines. Monotonic clocks help measure intervals within one process; with Redis shared caches, absolute timestamps must be interpreted consistently across hosts. Never extend deadlines on cache hits.

### 3.2. Physical Retention TTL Differs from Soft TTL

If Redis sets `EX 60` with no other copy, the key vanishes after ~60 seconds, so at 09:01 the old payload cannot be read for SWR. To serve until 09:03, the cache must keep the payload long enough—for example, a 180-second physical TTL from load (or longer if justified while still checking hard cutoff). Conversely, the key still existing until 09:03 **does not mean** it can be returned unconditionally until then: from 09:01:30 onward, classify source errors before falling back.

Eviction from `maxmemory` or `maximumSize` can drop entries early; serving stale is therefore best-effort while payloads remain, unless the architecture has a dedicated retention mechanism.

## 4. Stale-While-Revalidate: Returning Old While Loading New

SWR fits when:

- A hot key set is accessed repeatedly, and reloading from the source carries noticeable latency.
- Stale data is business-acceptable within a short defined window.
- Refreshes can be coordinated so every stale hit does not fire a source query.
- All invalidation events and permission checks remain enforced.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant Cache
    participant DB as Authoritative source
    C->>API: GET catalog
    API->>Cache: Lookup by key
    Cache-->>API: Stale entry within SWR window
    API->>API: Check schema, permissions, invalidation
    API->>API: Try acquiring per-key refresh lease
    API-->>C: Return permitted old value
    API->>DB: Async refresh (single loader)
    DB-->>API: Fresh data
    API->>Cache: Write new envelope if version valid
~~~

On the first stale read, one loader can start; other requests inside the SWR window reuse the old value without querying the source together. If a loader hangs, enforce timeouts and refresh lease expiration. Failing to **acquire the refresh lease** does not mean returning an error, as long as the entry still satisfies stale-serving conditions.

### 4.1. Distinguishing Refresh-Ahead from SWR

*Refresh-ahead* attempts to reload a key before or near fresh expiration, triggered by access or schedule. SWR is a **rule permitting old copies to be returned** while revalidation runs. Both can be combined, yet are not identical. A cache with refresh-ahead still needs loader limits and hard cutoffs; a cache with SWR does not necessarily run background refreshes on time without requests or a scheduler.

## 5. Stale-If-Error: Fall Back Only When the Source Truly Errors

Inside the SIE-only window, the API **tries the source**; if the source returns fresh data, it serves fresh data. If the source confirms the record does not exist, handle not-found. Only when the source hits a **policy-permitted transient error** may a stale payload still within deadline be returned.

~~~text
GET entry age = 100s (past SWR, before hard cutoff)
    |
    +-- Source FOUND(v12)             -> return v12, write new envelope
    +-- Source CONFIRMED_NOT_FOUND    -> invalidate old, handle not found
    +-- Source TIMEOUT/503            -> may return stale v11
    +-- Source AUTH_DENIED            -> deny, do not use stale
    +-- Entry past hard cutoff        -> do not return stale
~~~

| Source Outcome | Can Use SIE? | Explanation |
| --- | --- | --- |
| Connection loss, timeout, transient `503` | Conditionally | Source could not reply; must stay within stale budget |
| `500`, `502`, `504` | Conditionally | Requires clear error policy and metrics |
| Successfully returns fresh data | No | Fresh data is available; no fallback needed |
| Confirmed `404` from authoritative source | No | Not a transient error; must trigger invalidation |
| Permission denied, account locked | No | Cache must never bypass security decisions |
| Client sent invalid input | No | Validation error is not an outage |
| `429` rate limit | Per contract | Do not automatically treat every `429` as stale-eligible |
| Corrupt cache payload decoding | Not for that payload | Old value cannot be trusted |

**Do not extend data age during fallback.** This pattern is wrong:

~~~text
if sourceFailed:
    cache.set(staleValue, ttl=300s)   # turns an old entry into a fake fresh one
    return staleValue
~~~

Keep `loadedAt`/`sieUntil` unchanged, writing a new envelope only upon valid source confirmation. Once reaching the hard cutoff, stop serving stale even if prioritizing availability.

## 6. Combined Decision Flow

~~~mermaid
flowchart TD
    A["Read request"] --> B["Authenticate, authorize, build key"]
    B --> C["Lookup cache and check schema/version/invalidation"]
    C --> D{"Entry valid?"}
    D -->|"No"| E["Read authoritative source"]
    D -->|"Yes"| F{"now before freshUntil?"}
    F -->|"Yes"| G["Return fresh"]
    F -->|"No"| H{"now before swrUntil?"}
    H -->|"Yes"| I["Return stale + coordinate refresh"]
    H -->|"No"| E
    E --> J{"Source result?"}
    J -->|"FOUND"| K["Write new value with version check, return fresh"]
    J -->|"CONFIRMED_NOT_FOUND"| L["Invalidate old, handle not found"]
    J -->|"Transient failure"| M{"Old entry within SIE and stale permitted?"}
    M -->|"Yes"| N["Return stale, record source-error metric"]
    M -->|"No"| O["Return appropriate error"]
~~~

### 6.1. Orchestration Pseudocode

~~~text
read(req):
    principal = authenticate(req)
    authorize(principal, req)
    key = canonicalKey(req)
    e = cache.getBestEffort(key)

    if e exists and (!schemaCompatible(e) or invalidated(e, req)):
        e = NONE

    now = currentTime()
    if e exists and now < e.freshUntil:
        metric("fresh_hit")
        return e.value

    if e exists and now < e.swrUntil:
        scheduleAtMostOneRefresh(key, req, e.sourceVersion)
        metric("stale_swr", age(e))
        return e.value

    try:
        result = source.read(req)
        if result is CONFIRMED_NOT_FOUND:
            invalidateRelevantEntries(key)
            return NOT_FOUND

        next = newEnvelope(result, deadlinesFromSuccessfulLoad())
        putOnlyIfNotSuperseded(key, next)
        return result.value

    catch TransientSourceFailure err:
        if e exists
           and now < e.sieUntil
           and policy.allowsStaleIfError(req, err)
           and stillNotInvalidated(e, req):
            metric("stale_sie", age(e))
            return e.value
        throw err
~~~

This is **pseudocode**, not a complete safe implementation. `putOnlyIfNotSuperseded` requires atomic version/generation comparison; `invalidated` checks must be sufficiently reliable for the business consistency level. Cache errors, non-transient source errors, request deadlines, and write paths must follow the real architecture.

### 6.2. A Broken Cache Does Not Create Stale Data

If Redis disconnects and no L1 entry exists, the system has no payload to serve stale. You may bypass cache and read DB if policy allows, though during a Redis outage all traffic hitting DB risks severe overload. Set short cache timeouts, concurrency limits, circuit breakers, backpressure, and monitor origin queries/second.

## 7. Invalidation Always Outranks Stale

SWR/SIE permit using a copy that is **semantically valid yet past freshness**. They never allow returning data known to be wrong or whose access was revoked.

### 7.1. Example: Product Deleted Mid-SWR

~~~text
09:00    Cache ProductView v7, fresh 60s, SWR +30s
09:01    Entry enters SWR
09:01:10 Admin deletes product, transaction commits
09:01:11 Invalidation event for v7 is processed
09:01:12 Read request: DO NOT return v7 even though SWR has not ended
~~~

If business rules mandate deletions or revocations take effect **immediately**, a delayed async invalidation event is an insufficient guarantee. You need a stronger consistency check or to prohibit stale serving in that case.

### 7.2. Race Between Refresh and Writer

~~~text
R1 reads stale v7, begins refreshing v7.
Writer commits v8, invalidates cache v7.
R2 reads source and writes v8 to cache.
R1 finishes late, attempts to write v7 back.
~~~

Using plain `SET key value` lets the old worker overwrite backward. Mitigations:

- Monotonically increasing **source version** or **generation** tied to key/group.
- Atomic version comparison on write, e.g., CAS or an appropriate Redis Lua script.
- Fencing tokens when refresh leases can expire mid-flight.
- Verifying the new value still belongs to an uninvalidated generation.

A TTL-bounded lock alone **does not guarantee** safety: a worker that lost its lease can keep running and write after a new worker. Version fencing at the write point protects the final result.

### 7.3. Caffeine L1 and Redis L2

~~~text
Request -> Caffeine L1 -> Redis L2 -> Database
~~~

If Redis evicted an entry because a product was deleted, yet L1 on another instance still holds envelope v7, that instance can keep returning stale v7. You need invalidation fan-out, shared generation checks, appropriate L1 TTLs, or no L1 stale serving for tightly synced data. Never assume Redis eviction clears local Caffeine data.

## 8. Choosing Which Data May Be Served Stale

| Data Type | SWR | SIE | Decision Guidance |
| --- | --- | --- | --- |
| Course descriptions / public catalogs | Possible | Possible | Short staleness allowed; invalidate on edit |
| Popular article lists | Possible | Possible | Mind ordering and membership |
| Content-hashed / versioned images & assets | Suitable | Suitable | Immutable data is easy to retain |
| Multi-filter search results | Workload-dependent | Business-dependent | High cardinality; long TTLs can consume heavy memory |
| Prices with mandatory effective times | Restricted | Very restricted | Never return wrong prices past effective timestamp |
| Stock deciding checkout | Usually no | No | Needs check/reservation at the right source |
| Balances, quotas, payment permissions | No | No | Requires high consistency/correctness |
| Document view permissions, account locks | No | No | Never let stale delay permission revocation |
| Negative cache "ID does not exist" | Not by default | Not by default | Can mask newly created IDs |

Decisions must stem from product-accepted discrepancy, update rules, value sharing scope, and harm of stale data. One endpoint may need to **split projections**: public metadata gets SWR, while permissions and personalized prices use another mechanism.

### 8.1. Negative Cache Is Not Positive Stale

A `NOT_FOUND` sentinel can be cached with a short TTL when the source confirms an object truly does not exist. Once an object is created, the sentinel becomes false. Never serve an expired sentinel merely because the source errored; a timeout means **unknown**, not "still absent." When creation commits, invalidate related sentinels or use versions/generations per read-your-writes requirements.

## 9. Redis: Retain Payload Long Enough and Check Logical Deadlines Yourself

Example storing a serialized envelope in Redis:

~~~text
SET catalog:course-public:v3:t17:id735 "<serialized-envelope>" EX 180
~~~

This is conceptual; `"<serialized-envelope>"` must be replaced by a real serialized value. The 180-second physical TTL lets the entry survive until the example hard cutoff (unless evicted/deleted earlier). **The application must inspect logical deadlines**:

~~~text
0 - 60s:       Fresh hit -> return immediately
60 - 90s:      SWR hit -> return old, coordinate refresh
90 - 180s:     Try source; return old only on eligible error
>= 180s:       Do not return old
~~~

Setting `EX 60` drops the payload right when SWR is needed. Setting `EX 180` and blindly returning any existing key is also wrong because it skips SIE conditions and invalidation. Physical retention TTL can exceed cutoff for operational reasons; hard cutoffs must still block logically.

### 9.1. Coordinating Refreshes Across Instances

A multi-instance system can use a per-key lease/lock to prevent multiple loaders updating together. Design requirements:

1. Short lease with owner token and timeout.
2. A worker losing its lease must never unconditionally write late results.
3. Version/generation check at the final write operation.
4. System-wide refresh rate limit and backoff retries.
5. Recovery mechanism if a worker holding the refresh lease crashes.

For a single ultra-hot key, TTL jitter across **many keys** does not stop hundreds of requests from missing that exact key simultaneously. Consider single-flight, refresh-ahead, and cross-instance coordination if measurements show DB overload.

### 9.2. Capacity Budget

Retaining entries up to 180 seconds instead of 60 seconds increases the working set. If 100,000 keys averaging 2 KiB values are kept concurrently, raw data is roughly 195 MiB, excluding keys, serializers, metadata, allocators, fragmentation, replicas, and buffers. Eviction can remove entries before `sieUntil`; that normally produces a miss and must never fabricate stale data. Monitor memory, expired/evicted keys, stale serves, and source load.

## 10. Caffeine: Refresh and Expire Are Two Separate Mechanisms

Caffeine `LoadingCache` example:

~~~java
LoadingCache<String, CourseView> cache = Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofSeconds(180))
    .maximumSize(10_000)
    .build(key -> repository.loadCourse(key));
~~~

Interpretation:

- `refreshAfterWrite(60s)` makes entries eligible to refresh when accessed after 60 seconds. It **does not guarantee** a refresh job runs at exact second 60.
- While refresh runs, the old value may continue being returned per `LoadingCache` behavior. Refresh failures must be measured and handled per API/provider.
- `expireAfterWrite(180s)` bounds entry age from successful write/update; `maximumSize` can evict earlier.

**This configuration alone does not replicate Section 3's exact policy**: SWR up to 90s, then SIE-only up to 180s on eligible source errors. Achieving that requires an orchestration/envelope layer checking deadlines and classifying errors. Do not equate `refreshAfterWrite` with hard-cutoff stale-if-error.

## 11. Spring Cache Does Not Provide Full SWR/SIE Out of the Box

A method annotated with `@Cacheable`:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId"
)
public CoursePublicView getCourse(long tenantId, long courseId) {
    return repository.loadCourse(tenantId, courseId);
}
~~~

In standard Spring Cache setups, the annotation handles cache lookup/load via the cache manager, yet **does not decide** when stale copies may return past fresh TTL, which errors permit stale-if-error, or how concurrent refreshes are capped. When these policies are required, use a cache decorator/service implementing envelope logic, loaders, versioning, and invalidation. TTL is configured on the Caffeine/Redis provider; never infer it from `@Cacheable`.

A serving layer can return:

~~~text
ReadResult:
  value
  freshness = FRESH | STALE_SWR | STALE_SIE
  loadedAt
  sourceVersion
~~~

If an API wants to expose freshness info, design response contracts, headers, and client needs explicitly rather than silently passing stale off as fresh.

## 12. HTTP Cache-Control When Using Browser / CDN / Proxy

For **public responses** permitted to cache at the HTTP layer, you can use:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=120
~~~

Semantics:

- `max-age=60`: fresh age permitted up to 60 seconds under HTTP age calculation rules.
- `stale-while-revalidate=30`: caches supporting the directive may return old responses for 30 extra seconds while revalidating.
- `stale-if-error=120`: caches supporting the directive may reuse old responses on eligible errors within at most 120 seconds past fresh lifetime.

Accordingly, those sample thresholds correspond to fresh up to 60s, SWR up to 90s, and SIE potentially up to 180s in **HTTP response age**. HTTP age also involves `Age`, `Date`, and cache rules; do not assume age resets when served again from an intermediate cache.

How CDNs/browsers/proxies support and enforce extension directives depends on the real stack. Test revalidation, network errors, and expirations on the exact cache layers in use.

### 12.1. Security Headers

Never send `public` on responses containing tokens, user data, private permissions, or personalized prices without a safe sharing mechanism. Use `private` or `no-store` when required, alongside `Vary` and key variants for multiple representations. Directives like `must-revalidate` constrain stale serving under HTTP cache rules; avoid combining contradictory directives. HTTP headers do not make Redis or Caffeine follow SWR/SIE automatically.

## 13. Measuring Both Performance and Freshness Accurately

If 30% of cache reads are stale hits, reporting only a "95% hit rate" is misleading. Break metrics down:

| Logical Metric | Labels / Values | Purpose |
| --- | --- | --- |
| `cache_reads_total` | `fresh_hit`, `stale_swr`, `stale_sie`, `miss` | Understand serving breakdown by freshness |
| `stale_age_seconds` histogram | p50/p95/p99/max | Track actual age of served stale data |
| `refresh_total` | started, success, failure, skipped_lock | Detect refresh storms or stalls |
| `refresh_duration_seconds` | p95/p99 | How long source refreshes take |
| `hard_expired_rejected_total` | Count | Verify hard cutoff enforcement |
| `invalidation_stale_blocked_total` | Count | Protect correctness on source changes |
| `cache_evictions_total`, memory | Count/bytes | Check payload retention past soft TTL |
| DB query/s, connection wait | Query counts, latency | Measure source load and coordination effectiveness |
| API p95/p99, error rate | Per endpoint | Real latency and availability gains |

Metric names are **illustrative** and map to Micrometer/OpenTelemetry/Prometheus. Never put user IDs, tokens, or full keys into metric labels due to cardinality and data-exposure risks.

### 13.1. Illustrative SLOs

For public metadata:

- API p95 ≤ 180 ms at 300 requests/second.
- Fresh = 60s; SWR ends at age 90s; SIE cuts off strictly at age 180s.
- Zero responses returned stale past `sieUntil` or after applied invalidations.
- Controlled refresh loader count per key; DB sees no bursts on bulk TTL expirations.
- If the source fails for 5 minutes, past hard cutoff the API returns appropriate errors instead of continuing to return old copies.

These numbers are **practice assumptions**, not universal thresholds.

### 13.2. Better Latency Alone Is Not Enough

~~~text
Before serve-stale: p95 = 310 ms, DB reads = 520/s
After serve-stale:  p95 = 120 ms, DB reads = 140/s, stale = 10%
~~~

If all 10% stale responses stay inside a 30-second budget for public data, the improvement may be worthwhile. If those 10% contain permission or balance decisions, it fails regardless of better p95. Always evaluate **latency, source load, freshness, correctness, and memory** together.

## 14. Essential Test Cases

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| Fresh | Entry age 20s, fresh TTL 60s | Return immediately |
| Just past soft TTL | Age 61s | Return stale under SWR, controlled refresh |
| End of SWR | Age 89s, slow source | May return SWR stale |
| Past SWR, healthy source | Age 95s, source returns fresh | Read source, return fresh |
| Past SWR, failing source | Age 95s, SIE allowed | May return stale and record metric |
| Past hard cutoff | Age ≥ 180s, source timeout | Do not return stale |
| Source confirms 404 | Stale entry still retained | Do not return deleted value |
| Permission revoked | Invalidation/authorization changed | Never use stale to bypass authorization |
| Late old refresh | v7 arrives after v8 | Do not overwrite v8 with v7 |
| Expired refresh lease | Two concurrent loaders | Version/fencing protects outcome |
| Early Redis eviction | Payload dropped before hard cutoff | Miss; never fabricate stale |
| Caffeine stale, Redis invalidated | L1 holds v7, L2 deleted | Do not violate freshness commitment |
| Cold cache, failing source | No entry exists | No stale available to return |
| Instance clock skew | Two nodes with clock skew | Do not exceed allowed age |
| Expired negative sentinel | ID might just have been created | Do not return 404 from old sentinel |
| Continuous refresh errors | Source errors across multiple windows | Never reset `loadedAt`/`sieUntil` |

For concurrent races, run integration tests against real providers when verifying CAS, per-key locks, and expiration behavior; mocks cannot reproduce every GET/SET/invalidation interleaving.

## 15. Case Study Exercise

A tour booking system has four flows:

1. **Destination descriptions**: rarely updated, tolerates up to 3 minutes stale.
2. **Tour prices**: after price edits, everyone must see the new price at its effective timestamp.
3. **Available seats at checkout**: every order must be verified against source and booking limits.
4. **Top 10 destinations**: updated hourly, tolerates up to 5 minutes stale on transient source failure.

The application runs 8 Spring Boot instances with Caffeine L1 and Redis L2. Redis currently sets TTL 180s, and API code currently returns immediately any payload found by Redis `GET`.

**Questions:** (1) Which flows should consider SWR/SIE? (2) Design fresh/SWR/SIE for destination descriptions within the 3-minute limit. (3) Why is a 180s Redis TTL insufficient? (4) If an admin deletes a destination during SWR, what must happen? (5) When Caffeine still holds an old copy after Redis invalidated it, what can happen? (6) When all 8 instances see stale together, how do you curb duplicate refreshes? (7) What are the most critical metrics and tests?

### 15.1. Solution Hints

**1.** Public metadata and top-10 lists can use serve-stale within business limits, provided invalidation is handled. Effective-time prices and checkout seat counts are unsuitable for stale serving on transaction decision paths.

**2.** Example: fresh 60s, SWR to 90s, SIE to 180s from successful load/validation. Do not extend windows when refreshes fail.

**3.** Physical TTL only tells whether the key exists. From 90s to 180s, the value should return only on eligible source errors; if invalidated, it must not return even if the key remains.

**4.** Invalidate old copies across all tiers and stop in-flight refreshes from writing old versions back. If immediate effect is mandatory and events lag, stronger verification is required.

**5.** Local Caffeine can keep returning wrong data, so control invalidation propagation, generations, and L1 age.

**6.** Per-key single-flight in each instance, cross-instance coordination/leases when needed, concurrent load caps, and version fencing.

**7.** Measure fresh/SWR/SIE/miss separately, stale age, refresh failures, DB queries/s, p95/p99, RAM/evictions; test source errors, hard cutoffs, invalidation mid-SWR, dual loaders, L1/L2 drift, and clock skew.

## 16. Design and Review Checklist

~~~text
Is the endpoint/projection permitted to serve stale?
Which fields prohibit stale: permissions, payments, effective-time prices, stock?
From what timestamp are freshUntil, swrUntil, sieUntil calculated?
Are deadlines reset when refresh fails? (No)
Does the provider retain payloads long enough until hard cutoff?
Which source error types permit stale-if-error?
If source confirms NOT_FOUND, is the stale copy deleted?
If current time passed hard cutoff, what does the API return?
Do keys include tenant, locale, permissions, and schema version?
How are post-commit invalidation and fan-out to L1/L2 handled?
Do refreshes have per-key coordination and timeouts?
Does fencing/sourceVersion block backward overwrites?
Does negative caching have its own TTL policy?
Is the RAM increase from retaining entries past soft TTL acceptable?
Have cold start, cache outage, clock skew, and refresh races been tested?
Do metrics distinguish fresh, SWR, SIE, miss, and hard-expired?
Have p95/p99, stale age, source load, memory, errors, and freshness SLOs been measured?
~~~

**Takeaway:** Soft expiration is when refreshing should begin; the right to **return old data** past that point must be governed by a freshness contract, data class, source state, and invalidation. SWR allows serving stale in a brief window during refresh; SIE uses stale only on eligible source errors; hard cutoffs always bound maximum age. Redis, Caffeine, and Spring Cache provide storage primitives, while the correctness of serve-stale decisions must be explicitly designed and verified.
