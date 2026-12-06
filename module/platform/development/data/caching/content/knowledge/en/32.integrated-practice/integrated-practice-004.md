# Testing TTL, Refresh, and Allowed Stale Data

> **Module:** DATA_CACHING · **Chapter:** Integrated Practice
>
> In caching systems, a short TTL expires data quickly but increases cache misses and database load; a long TTL improves hit ratio but may serve stale data for too long. Background refresh (*refresh-ahead*) reduces latency as entries near expiration, yet a slow refresh can overwrite a newer version. In some flows, serving stale data within business-approved bounds (*stale-while-revalidate*, *stale-if-error*) keeps the system responsive when the source is slow; in other flows—such as access permissions, final checkout prices, or inventory holds—stale data can cause severe consequences.
>
> This lab builds a repeatable experiment comparing **TTL**, **refresh**, **stale policies**, and **source load**. Using a product catalog as an example, we simulate revision-based updates, measure real data age instead of only cache entry age, and apply the results to Caffeine, Redis, and Spring Cache. Numbers in this lesson are illustrative; replace them with SLOs, workloads, and freshness policies approved by your system owners.

## 1. Desired Outcomes

After this lesson, you will be able to:

1. Distinguish cache entry age, source data age, remaining TTL, source revision, and commit-to-visible lag.
2. Design a freshness contract with explicit soft TTL, hard TTL/hard age, and per-data-class stale policies.
3. Compare expire-after-write, expire-after-access, refresh-ahead, and cache-aside lazy loading; recognize what each mechanism actually bounds.
4. Run experiments with hot keys, cold keys, burst traffic, source latency, and concurrent data updates.
5. Measure hit/miss, source QPS, refresh latency, stale response ratio, stale age, p95/p99, errors, and memory/evictions.
6. Implement bounded stale-while-revalidate and stale-if-error without turning stale data into an unbounded fallback.
7. Prevent old refreshes from overwriting newer revisions using version/epoch gates or conditional cache fills.
8. Apply appropriate policies to Caffeine L1, Redis L2, and Spring Cache; know when custom loaders/cache writers are required.
9. Design time-based tests using fake clocks/tickers and race tests using latches instead of random sleeps.
10. Document operational decisions grounded in freshness SLOs, source load, memory cost, and business risk.

**Practice Problem:** A catalog page may display stale descriptions for at most 90 seconds, wants background refresh to start after 45 seconds, and must not call the database more than 120 times/second for this workload. When the DB is slow, the system may serve stale copies within approved limits. We will verify whether the configuration meets these goals without hiding freshness violations.

## 2. Data Model and Terminology

### 2.1. Sample Data

~~~json
{
  "tenantId": 42,
  "productId": 982,
  "locale": "vi",
  "title": "Bàn làm việc gỗ",
  "status": "ACTIVE",
  "revision": 41,
  "sourceAsOf": "2026-12-05T03:00:00Z"
}
~~~

A writer may update the title or status and commit revision 42. The cache holds a *projection* for fast API reads. For the catalog example, brief staleness may be allowed; a checkout or authorization decision must verify an authoritative source under its own contract.

### 2.2. Do Not Equate Cache Age with Data Age

Suppose a loader reads a lagging replica, receives a 70-second-old snapshot, and immediately writes it to cache with a 60-second TTL:

~~~text
sourceAsOf = 10:00:00
cachePutAt = 10:01:10
TTL        = 60s
~~~

At cache put time, entry age is 0 while source data age is already 70 seconds. If the API measures only `now - cachedAt`, it reports the data as fresh even though the snapshot already exceeds hard age. Therefore, store provenance such as `sourceAsOf` or source-issued revisions/watermarks; use `cachedAt` solely for entry age and cache operations.

| Concept | Meaning | Example |
| --- | --- | --- |
| Entry age | Time since the cache wrote the value | 12 seconds |
| Source data age | Time from source snapshot to now | 52 seconds |
| TTL remaining | Time the entry stays retained by the cache provider | 33 seconds |
| Soft TTL | Threshold to start refresh or mark for update | 45 seconds |
| Hard age | Maximum source age permitted for serving | 90 seconds |
| Revision | Change order per source/scope | 41, 42, 43 |
| Commit-to-visible lag | Time from source commit until readers see the new revision | 8 seconds |
| Refresh duration | Time for one refresh to finish | 120 ms |

### 2.3. TTL Is Not a Complete Freshness Guarantee

TTL usually limits how long an entry remains in storage from put time. It does not guarantee that:

- The loader read the latest version from the primary.
- An old refresh did not finish late and overwrite a newer version.
- Invalidation reached every pod and CDN.
- An entry returned to a sensitive request meets minimum revision.
- Source age is always less than TTL.

A hard freshness policy must check source age or revision at **read and response time**, not trust storage TTL alone.

### 2.4. Soft TTL vs. Hard TTL

- **Soft TTL:** threshold where an entry becomes eligible for refresh. The entry may still be served while refreshing if policy allows.
- **Hard TTL/hard age:** threshold beyond which the entry must not be served. Requests must fetch fresh data, use an authoritative source, or return an error/degraded response per contract.

Soft TTL is a refresh signal; hard TTL is a staleness boundary. With only one TTL, it is hard to separate "should refresh" from "must stop serving."

## 3. Freshness Contract Before Running Experiments

No single TTL fits every cache. Write a contract per data class before tuning settings.

### 3.1. Sample Catalog Contract

~~~yaml
dataClass: public-product-card
softAge: 45s
hardAge: 90s
staleWhileRevalidate: true
staleIfError: true
minimumRevision:
  requiredForReadYourWrites: true
  source: authoritative-product-revision
refresh:
  maxConcurrentPerKey: 1
  sourceQpsBudget: 120
  timeout: 2s
failure:
  afterHardAge: fail-or-degraded
  neverServeStaleFor:
    - authorization-decision
    - inventory-reservation
~~~

This is an illustrative contract for structuring experiments, not a framework config file. `softAge=45s` does not mean every entry must refresh at exactly second 45; refreshes must obey source budgets and jitter. `hardAge=90s` is measured from the source snapshot, not cache put time.

### 3.2. Comparing Contracts Across Data Classes

| Data Class | Soft Refresh | Hard Freshness | Stale-If-Error? |
| --- | --- | --- | --- |
| Public catalog description | Refresh near soft age | Per product stale budget | Allowed if within hard age |
| Search/list projection | Refresh by dataset generation | Per query freshness and pagination contract | Allowed for UI if approved |
| User preference | After update or near soft age | Read-your-writes/min revision | Usually disallow reading backward right after write |
| Price quote | Per quote lifecycle | Quote expiry/revision | Never finalize a transaction using a stale quote |
| Inventory hint | Frequent refresh | Short business hard age | Hint only; reservations must be authoritative |
| Permission/authorization | By policy event/version | Never serve stale allow after revoke if immediate | Fail closed when unverifiable |

### 3.3. Defining PASS/FAIL Oracles

Catalog contract example:

- Source age ≤ 45 seconds: response is current enough; background refresh may trigger.
- 45 seconds < source age ≤ 90 seconds: stale response allowed during refresh or source error; tag metadata/telemetry appropriately.
- Source age > 90 seconds: never return as a normal success; read authoritative source, await refresh, or return degraded/error.
- Caller specifies `minimumRevision=42`: never return revision 41 even if source age is within hard age.
- Refresh of revision 41 finishes after revision 42 is applied: revision 41 must not be written into the current namespace.

A response can satisfy age yet violate minimum revision. Both checks must run independently.

## 4. Strategies to Compare

### 4.1. Cache-Aside with Expire-After-Write

Cache hits return immediately. Once expired, the first request loads the source and puts the new entry. Pros: simple, caches only accessed keys. Cons: the first post-expiry request pays source latency, and synchronized expirations can trigger miss storms.

### 4.2. Expire-After-Access

TTL resets on every read. Hot keys accessed frequently can live indefinitely, keeping stale data past hard freshness age without an independent source-age check. Expire-after-access is useful for idle eviction, not proof of data freshness.

### 4.3. Refresh-Ahead / Refresh-After-Write

When an entry reaches soft age, the cache starts a reload. Depending on the provider, callers may receive the old value while refresh runs. This cuts latency but requires controlling:

- Active refreshes per key and system-wide.
- Source QPS/concurrency budget.
- Exception/timeout behavior.
- Refresh completion order and revision gates.
- Hard age when refreshes fail.

### 4.4. Stale-While-Revalidate

If source age exceeds soft age without exceeding hard age, serve the stale value and trigger a background refresh. Requests avoid waiting on the DB. On success, the current revision replaces the old one. Beyond hard age, stop serving stale-while-revalidate.

### 4.5. Stale-If-Error

When the source errors, serve last-known-good if still within hard stale budget and allowed by the data class. Distinguish:

- Source timeout/5xx: may apply stale-if-error.
- Authoritative NotFound: never silently convert into stale success.
- Authorization denied/revoked: never serve stale allow.
- Serialization/schema mismatch: never serve unreadable/unverified values.
- Replica lag: wait/route to primary or return retryable error; never treat an old snapshot as fresh.

### 4.6. Strategy Comparison

| Strategy | Request Latency | Source Load | Freshness Risk |
| --- | --- | --- | --- |
| Lazy expire | Miss waits on source | Bursts at expiry | Loader reads stale or miss storm |
| Expire-after-access | Fast hits | Keeps hot keys alive long | Stale beyond hard age |
| Refresh-ahead | Hits rarely wait on refresh | Periodic background load | Stale/failed refreshes |
| Stale-while-revalidate | Fast within soft-hard window | Smooths refresh traffic | Safe only with explicit stale budget |
| Stale-if-error | Raises availability on source errors | Cuts retry/read storms | Misuse on sensitive data |

## 5. Designing a Repeatable Experiment

### 5.1. Fix Workload and Environment

Measurements are meaningful only when documenting:

- App version, Caffeine/Redis/Spring versions, and cache configuration.
- Pod count, CPU/memory, Redis topology, and DB connection pool.
- Key count, hot/cold distribution, payload size, and source update rate.
- Request rate, concurrency, burst profile, run duration, and warmup period.
- Source latency/error profile, replica lag, and event invalidation lag.
- Initial cache state: cold, warm, or partially warm.

Never compare a 30s TTL on a cold cache against a 90s TTL on a warm cache and blame the difference solely on TTL.

### 5.2. Illustrative Workload

~~~text
Entities:                         100,000
Hot key cohort:                     1,000
Requests:                         2,000/s
Hot cohort share:                    80%
Cold/long-tail share:                20%
Source baseline p95:                80ms
Source baseline p99:               180ms
Payload average:                    2KiB
Source read safe budget:           120/s
Experiment duration:               15min
Warmup period:                       2min
~~~

This is a synthetic workload. Before running real load tests, isolate test sources and secure quotas; never burst a production database just to verify TTLs.

### 5.3. Keep the Workload Identical Across Variants

| Variant | Soft Age | Hard Age | Refresh | Stale Policy |
| --- | ---: | ---: | --- | --- |
| A — lazy baseline | — | 60s TTL | No | No |
| B — longer TTL | — | 90s TTL | No | No |
| C — refresh-ahead | 45s | 90s | Background, 1/key | No stale after hard age |
| D — SWR | 45s | 90s | Background | Stale in soft-hard window |
| E — SWR + SIE | 45s | 90s | Background | Stale on refresh or source error within budget |

Variants must share the same seed/key distribution, source update schedule, and arrival pattern. Run enough trials to observe variance; report medians and percentiles, not cherry-picked runs.

### 5.4. State Hypotheses Before Running

- B may lower source reads vs. A while raising source age.
- C may lower miss latency while adding background source load.
- D may keep request p99 low during refreshes while raising stale response ratio.
- E may cut errors during brief source outages while proving hard age is still enforced.
- Without per-key coalescing or global quotas, C/D/E can trigger background stampedes.

Never alter hypotheses after seeing data to rationalize results.

## 6. Designing Measurement Metrics

### 6.1. Cache Metrics

| Metric | Formula/Definition | Question Answered |
| --- | --- | --- |
| Hit ratio | Hits / (hits + misses) | How many reads does the cache absorb? |
| Miss rate | Misses / requests | How many requests require loading? |
| Eviction rate | Entries evicted / time | Does working set exceed capacity? |
| Refresh attempts | Refreshes started | Are refreshes firing too frequently? |
| Refresh success ratio | Refresh successes / attempts | Are source and loader healthy? |
| Refresh in-flight | Concurrent refreshes | Is source concurrency budget exceeded? |
| Refresh coalesced | Requests sharing one refresh | Does single-flight cut duplicate work? |
| Stale served ratio | Stale responses / eligible responses | How often is stale data served? |
| Hard-age violation | Responses with source age > hard age | Is the freshness contract violated? |

### 6.2. Source and Request Metrics

- Source reads/s, weighted query units/s, and requests rejected by source admission.
- DB p50/p95/p99, connection pool active/pending, CPU, IOPS, lock wait, and replica lag.
- Request p50/p95/p99 by endpoint and cache outcome (fresh hit, stale hit, miss, refresh wait, source fallback).
- Timeouts, 5xx, 429, retry attempts, and retry amplification.
- Redis bytes read/written, Redis command p99, memory/RSS, evictions, and rejected writes.
- Caffeine estimated size, hit/miss/eviction stats, JVM heap, allocation rate, and GC pauses.

### 6.3. Measuring Data Age from Source Snapshots

\[
\text{sourceAge} = \text{now} - \text{sourceAsOf}
\]

If the source provides revisions without reliable timestamps, use revision/minimum-revision gates to check ordering; never fabricate source age from `cachedAt`. If using timestamps, define timezone/clock skew rules, precision, and timestamp semantics (commit time, snapshot time, or ETL watermark).

Useful percentiles:

- p50/p95/p99 of source age across successful responses.
- Max source age in an observation window.
- p95 commit-to-visible lag for traced/versioned updates.
- Fraction of requests exceeding soft age and hard age.
- Count of requests needing minimum revision that cache/source failed to satisfy.

### 6.4. Never Merge Allowed Stale with Violating Stale

~~~text
responses_total{freshness="fresh"}
responses_total{freshness="stale_allowed"}
responses_total{freshness="stale_rejected"}
responses_total{freshness="hard_age_violation"}
~~~

Metric/label names are instrumentation suggestions. `stale_allowed` is not an error when the contract permits it; `hard_age_violation` must be zero or fall under an explicitly approved business exception policy. Never attach product ID, arbitrary tenant ID, or raw cache keys as labels due to cardinality explosion.

### 6.5. Hit Ratio Is Not the Final Score

Two configurations:

| Config | Hit Ratio | Source Age p99 | Request p99 | Hard-Age Violations |
| --- | ---: | ---: | ---: | ---: |
| Long TTL | 99% | 115s | 12ms | 4.2% |
| TTL + gated refresh | 95% | 48s | 22ms | 0 |

This shows a lower hit ratio can still win by honoring freshness contracts and latency SLOs. Never optimize hit ratio in isolation.

## 7. Building a Freshness Policy in Java

### 7.1. Store Metadata Alongside the Value

~~~java
import java.time.Instant;

public record CacheEntry<T>(
        T value,
        long revision,
        Instant sourceAsOf,
        Instant cachedAt
) {}
~~~

`sourceAsOf` must be supplied by a trusted source/loader. `cachedAt` is recorded by the application upon receiving the value for entry-age tracking and debugging. The two fields are not interchangeable.

### 7.2. Classifying State by Source Age

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum FreshnessState {
    FRESH,
    SOFT_STALE,
    HARD_EXPIRED,
    INVALID
}

final class FreshnessPolicy {
    private final Duration softAge;
    private final Duration hardAge;
    private final Clock clock;

    FreshnessPolicy(
            Duration softAge,
            Duration hardAge,
            Clock clock) {
        if (softAge.isNegative() || softAge.isZero()
                || hardAge.compareTo(softAge) <= 0) {
            throw new IllegalArgumentException("Invalid freshness bounds");
        }
        this.softAge = softAge;
        this.hardAge = hardAge;
        this.clock = Objects.requireNonNull(clock);
    }

    FreshnessState classify(Instant sourceAsOf) {
        if (sourceAsOf == null) return FreshnessState.INVALID;
        Duration age = Duration.between(sourceAsOf, clock.instant());
        if (age.isNegative()) return FreshnessState.INVALID;
        if (age.compareTo(hardAge) > 0) {
            return FreshnessState.HARD_EXPIRED;
        }
        if (age.compareTo(softAge) > 0) {
            return FreshnessState.SOFT_STALE;
        }
        return FreshnessState.FRESH;
    }
}
~~~

This is a simple policy for one data class. Production must also validate minimumRevision, tenant/permission scope, schema version, source incarnation, and metadata errors. Future timestamps must not be treated as fresh; emit metrics/diagnostics instead of accepting silently.

### 7.3. Deciding How to Serve Requests

~~~java
enum ReadAction {
    SERVE_FRESH,
    SERVE_STALE_AND_REFRESH,
    SERVE_STALE_ON_ERROR,
    WAIT_FOR_REFRESH_OR_SOURCE,
    REJECT_STALE
}

final class ReadDecision {
    static ReadAction decide(
            FreshnessState state,
            boolean sourceAvailable,
            boolean staleWhileRevalidateAllowed,
            boolean staleIfErrorAllowed) {
        return switch (state) {
            case FRESH -> ReadAction.SERVE_FRESH;
            case SOFT_STALE -> {
                if (sourceAvailable && staleWhileRevalidateAllowed) {
                    yield ReadAction.SERVE_STALE_AND_REFRESH;
                }
                if (!sourceAvailable && staleIfErrorAllowed) {
                    yield ReadAction.SERVE_STALE_ON_ERROR;
                }
                if (!sourceAvailable) {
                    yield ReadAction.REJECT_STALE;
                }
                yield ReadAction.WAIT_FOR_REFRESH_OR_SOURCE;
            }
            case HARD_EXPIRED -> sourceAvailable
                    ? ReadAction.WAIT_FOR_REFRESH_OR_SOURCE
                    : ReadAction.REJECT_STALE;
            case INVALID -> ReadAction.REJECT_STALE;
        };
    }
}
~~~

`ReadAction` is an illustrative decision model. Stale-if-error permits serving `SOFT_STALE` entries within hard age only on transient source errors when enabled for the data class. Once `HARD_EXPIRED`, entries past the hard bound **must not be returned**; if the business wants a separate grace window, declare it as an explicit bound rather than silently stretching hard age.

### 7.4. Minimum Revision Is an Independent Gate

~~~java
boolean satisfiesMinimumRevision(
        CacheEntry<?> entry,
        long minimumRevision) {
    return entry != null && entry.revision() >= minimumRevision;
}
~~~

An entry that is FRESH by timestamp may still lag behind a revision the caller just committed. Readers must check both freshness state **and** the revision gate before returning. On failure, skip the cache hit, query an appropriate source, or return a retryable error per contract.

### 7.5. Stale-While-Revalidate Is Not "Just Return the Old Value"

A sound flow must:

1. Read the cache entry and evaluate source age/revision.
2. If fresh, return immediately.
3. If soft-stale within hard age, return stale if permitted and trigger a coalesced refresh.
4. If a refresh is already running, do not spawn a new loader per request.
5. When refresh completes, validate source revision/epoch and write only if the candidate is not older than the current floor.
6. If refresh fails, retain last-known-good only until hard age; emit metrics and retry with backoff/jitter.
7. Once hard age is exceeded, stop serving stale as a normal success.

### 7.6. Stale-If-Error Must Be Scoped to Error Types

Enable stale-if-error only for appropriate transient failures, such as source timeouts or 5xx responses. Never apply it blindly to authorization errors, schema incompatibilities, corrupted payloads, authoritative deletions, or policy revocations. If the source confirms NotFound, that is a business result governed by the negative-cache contract, not a reason to return an old positive value.

## 8. Testing TTLs with Caffeine

### 8.1. Baseline Configuration

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats()
                .build();
~~~

With 60-second expire-after-write, a successful write/replace resets the expiration timer. The cache does not know whether the source snapshot was already old before put. If a loader reads a 50-second-lagging replica and puts it, the entry can linger another 60 seconds—reaching nearly 110 seconds of source age by expiry.

### 8.2. Testing Expire-After-Access

~~~java
Cache<String, ProductSnapshot> accessCache =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .expireAfterAccess(Duration.ofSeconds(60))
                .recordStats()
                .build();
~~~

A key read every 30 seconds may never sit idle for 60 seconds to expire. This fits policies retaining an active working set, **not** guarantees like "data is never older than 60 seconds." Measure source age and apply a separate hard gate.

### 8.3. Testing Refresh-After-Write

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> refreshing =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .refreshAfterWrite(Duration.ofSeconds(45))
                .expireAfterWrite(Duration.ofSeconds(90))
                .recordStats()
                .build(productKey -> repository.loadSnapshot(productKey));
~~~

In Caffeine, `refreshAfterWrite` marks an entry eligible for refresh after the configured duration; the **next access** typically triggers the refresh. It is not a background scheduler scanning all keys at second 45. During refresh, callers may receive the old value; if refresh fails, Caffeine can retain the old value until configured expiration. Verify exact semantics for your provider/version.

Combining `refreshAfterWrite(45s)` and `expireAfterWrite(90s)` does not automatically cap source age at 90 seconds. If a snapshot was already 40 seconds old before put, both triggers still measure from cache write time. Enforce `sourceAsOf`/revision gates inside loaders and readers.

### 8.4. Refreshes Only Trigger on Access

If a key is never read after the soft threshold, refresh-after-write will not run. When traffic returns after hard expiry, requests hit the load path. For keys that must stay fresh even with low traffic, use a manifest-driven scheduler/refresh job within a source quota; do not expect `refreshAfterWrite` to refresh the entire cache automatically.

### 8.5. Refresh Loaders Must Check Revision

A loader should not return a replica snapshot merely because the query succeeded. At minimum:

~~~java
ProductSnapshot loadSnapshot(
        ProductKey key,
        long minimumRevision) {
    ProductSnapshot candidate = repository.load(key);

    if (candidate.revision() < minimumRevision) {
        throw new StaleSourceSnapshotException(
                "Source has not reached requested revision");
    }
    if (candidate.sourceAsOf() == null
            || candidate.sourceAsOf().isAfter(clock.instant())) {
        throw new InvalidSourceMetadataException();
    }
    return candidate;
}
~~~

In practice, minimum revision must come from a trusted source/caller in the same ordering domain. If an old refresh finishes after a newer writer, enforce a compare-and-set/epoch gate in the cache writer; checking the source only when starting the refresh is insufficient.

### 8.6. Caffeine Does Not Provide Business Stale-If-Error Policies

Caffeine retains/refreshes entries per provider semantics. The application must decide whether an entry remains servable based on source age, revision, error category, and data class. Never simply catch exceptions and return `cache.getIfPresent(key)` indefinitely; stale data may already exceed hard age.

## 9. Redis: Separating Soft Age, Hard Age, and Storage TTL

### 9.1. Storing Envelopes with Metadata

JSON payload example:

~~~json
{
  "schemaVersion": 4,
  "tenantId": 42,
  "productId": 982,
  "revision": 41,
  "sourceAsOf": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:10Z",
  "title": "Bàn làm việc gỗ"
}
~~~

Redis TTL can be set as a hard retention or storage bound. The application must still validate `sourceAsOf`/revision on read; never set Redis TTL longer than business policy without a hard gate. If a Redis key expires before hard age, it causes an early miss (a performance issue); if a key survives past hard age and readers still serve it, that is a correctness violation.

### 9.2. Redis EXPIRE/PEXPIRE

~~~redis
SET catalog:card:v4:t42:vi:p982 "{...serialized envelope...}" PX 90000
PTTL catalog:card:v4:t42:vi:p982
~~~

In production, use a single atomic write-with-TTL command (like SET with PX) or an appropriate transaction/script so keys never persist without expiry if a client crashes between SET and PEXPIRE. Commands above illustrate semantics; serialize payloads safely and keep PII out of keys.

### 9.3. Redis Has No Built-In Refresh-After-Write

Redis retains keys until TTL/eviction; refreshing is handled by the app, scheduler, stream consumer, or request path. Options include:

- Refresh-on-read when source age passes soft threshold.
- Manifest-driven scheduler for hot keys.
- Background workers reading the source under a quota.
- Event-driven refresh/invalidation after updates.

Do not rely on keyspace notifications for durable delivery if replay is required; notifications cannot replace a durable event log.

### 9.4. Jitter TTL Without Exceeding Hard Age

If many keys warm simultaneously with a 90-second TTL, they expire together. You can randomize TTL downward within a range, e.g., 72–90 seconds, while accounting for source snapshot age:

~~~text
remainingHardAge = hardAge - sourceAgeAtPut
effectiveTTL = min(randomizedTTL, remainingHardAge)

if effectiveTTL <= 0:
    do not cache this candidate
~~~

Jitter only staggers expirations; it never makes a stale snapshot fresh. If a key needs a longer storage TTL to improve hits, the hard gate must still reject stale responses.

### 9.5. Hard Age in the Reader

~~~java
Optional<ProductSnapshot> readUsable(
        ProductSnapshot cached,
        long minimumRevision,
        FreshnessPolicy policy) {
    if (cached == null) return Optional.empty();
    if (cached.revision() < minimumRevision) {
        return Optional.empty();
    }
    FreshnessState state = policy.classify(cached.sourceAsOf());
    if (state == FreshnessState.FRESH
            || state == FreshnessState.SOFT_STALE) {
        return Optional.of(cached);
    }
    return Optional.empty();
}
~~~

This is a minimal gate; add data-class policies and ensure `SOFT_STALE` returns only when SWR is enabled. On cache hits, evaluate the gate before sending the response. Skipping the gate on reads and checking only on cache fill allows stale entries already sitting in Redis to be served.

### 9.6. Redis Eviction Is Not TTL

TTL is time-based expiration. Eviction occurs when Redis reclaims memory under maxmemory policy. A key with a 90s TTL can be evicted early under memory pressure; a key without TTL can linger until evicted or explicitly deleted. Measure TTL expiry and eviction separately; never treat them as the same freshness mechanism.

### 9.7. Revision Fence for Competing Refreshes

If refresh rev41 starts before commit rev42 yet completes after the event, the cache writer must reject rev41. Redis Lua/CAS can compare candidate revision against floor and current revision atomically during the write. Payload TTL and floor retention can differ; never delete the fence alongside the payload while old refreshes may still complete.

## 10. Spring Cache: Abstraction Does Not Standardize All TTL and Refresh Behavior

### 10.1. TTL Depends on Provider/Configuration

Spring Cache offers common annotations/APIs like `@Cacheable`, `@CachePut`, and `@CacheEvict`, yet TTL, refresh-ahead, stale-if-error, per-entry expiry, and async loader semantics depend on the cache provider. Caffeine and Redis do not automatically share behavior just because both sit behind `CacheManager`.

### 10.2. RedisCacheManager with Per-Region TTL

~~~java
import java.time.Duration;
import org.springframework.boot.autoconfigure.cache.RedisCacheManagerBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

@Configuration
class RedisCacheTtlConfig {
    @Bean
    RedisCacheManagerBuilderCustomizer cacheTtlCustomizer() {
        return builder -> builder
                .withCacheConfiguration(
                        "publicProductCards",
                        RedisCacheConfiguration.defaultCacheConfig()
                                .entryTtl(Duration.ofSeconds(90)));
    }
}
~~~

This snippet configures a fixed TTL for the `publicProductCards` region. It does not implement a 45-second soft TTL, background refresh, or stale-if-error. For per-entry TTLs, use a custom writer/configuration or store metadata envelopes and enforce policies in the application read path. Verify packages/APIs against your Spring Boot and Spring Data Redis versions.

### 10.3. @Cacheable Does Not Know sourceAsOf

~~~java
@Cacheable(cacheNames = "publicProductCards", key = "#tenantId + ':' + #id")
public ProductSnapshot getCard(long tenantId, long id) {
    return repository.loadCard(tenantId, id);
}
~~~

The annotation handles basic lookup/put, yet does not automatically:

- Check source age before returning a cache hit.
- Check caller minimum revision.
- Distinguish stale-while-revalidate from stale-if-error.
- Bound global refresh QPS.
- Block old refresh fills with a revision fence.

When those requirements matter, build an explicit cache facade/service instead of overloading a single annotation.

### 10.4. @CachePut and @CacheEvict Are Not Refresh Policies

`@CachePut` updates the cache on method invocation; `@CacheEvict` removes entries by key/region. Neither provides a built-in protocol comparing candidate revisions against a floor. If two concurrent requests invoke `@CachePut`, completion order can overwrite newer data with older data unless the provider supports conditional versioned writes.

### 10.5. Cache Hits Skip the Method Body

With `@Cacheable`, the method body does not run on a hit. Putting a source-age gate solely inside the method body leaves stale cached values unchecked. Use a cache facade, an appropriate interceptor, or store envelopes and validate right after cache lookup. Integration tests must invoke through the real Spring proxy.

## 11. Testing Time Without Thread.sleep

### 11.1. Fake Ticker for Caffeine Expiry

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    @Test
    void expiresAfterWriteAtConfiguredBoundary() {
        AtomicLong tickerNanos = new AtomicLong();
        var cache = Caffeine.newBuilder()
                .ticker(tickerNanos::get)
                .expireAfterWrite(Duration.ofSeconds(60))
                .<String, String>build();

        cache.put("product:982", "revision-41");
        assertEquals("revision-41",
                cache.getIfPresent("product:982"));

        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(59));
        assertEquals("revision-41",
                cache.getIfPresent("product:982"));

        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertNull(cache.getIfPresent("product:982"));
    }
}
~~~

A fake ticker makes expiration deterministic, fast, and more reliable than sleep. Caffeine maintenance/expiration can be lazy or tied to cache operations; tests should access/clean up per your API/version. Never use a fake ticker to draw conclusions about Redis server TTLs or multi-pod clocks.

### 11.2. Fixed Clock for Source Age

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.*;
import org.junit.jupiter.api.Test;

class FreshnessPolicyTest {
    @Test
    void separatesSoftAndHardAge() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        var policy = new FreshnessPolicy(
                Duration.ofSeconds(45),
                Duration.ofSeconds(90),
                Clock.fixed(now, ZoneOffset.UTC));

        assertEquals(FreshnessState.FRESH,
                policy.classify(now.minusSeconds(30)));
        assertEquals(FreshnessState.SOFT_STALE,
                policy.classify(now.minusSeconds(60)));
        assertEquals(FreshnessState.HARD_EXPIRED,
                policy.classify(now.minusSeconds(91)));
        assertEquals(FreshnessState.INVALID,
                policy.classify(now.plusSeconds(1)));
    }
}
~~~

This verifies age classification per policy. It does not prove source timestamps are truthful; test DB/replica adapters to ensure provenance is reliable.

### 11.3. Testing Out-of-Order Refresh Completion

Force two refreshes:

~~~text
Refresh A starts, source snapshot revision41, paused.
Writer commits revision42 and advances floor42.
Refresh B gets revision42, completes and fills.
Refresh A resumes, attempts to fill revision41.
Expected: A is rejected, current value remains revision42.
~~~

Place latches after the source read and before the cache write. Assertions must check the **current value/revision**, not just loader invocation counts. If the cache writer uses Redis Lua, integration tests execute the real script; if using a local Caffeine wrapper, test synchronization/version gates in that instance.

### 11.4. Never Use Sleep as Proof of Ordering

`Thread.sleep(100)` does not guarantee a writer committed, an event was consumed, or a refresh started. Use `CountDownLatch`, `CyclicBarrier`, `CompletableFuture`, or test hooks for synchronization points. Every wait must have a timeout; `finally` blocks must release latches and shut down executors so tests never hang.

## 12. Step-by-Step Experiment Procedure

### 12.1. Prepare Data and Environment

1. Create a dataset with explicit revisions and a source updater independent of the cache.
2. Canonicalize cache keys by tenant, locale, projection, and schema version.
3. Define hot/cold cohorts from a representative workload; keep the same seed across runs.
4. Enable metrics for cache, source, requests, refreshes, source age, and error outcomes.
5. Establish source QPS/concurrency budgets, DB pool headroom, and Redis/JVM memory budgets.
6. Standardize how cache and source state reset between variants.
7. Set warmup, measurement window, and cooldown durations; exclude warmup from primary stats.

### 12.2. Run the Lazy TTL Baseline

- Clear or create a fresh test namespace to start cold.
- Run the fixed workload and measure the initial miss burst.
- Run through at least one full TTL cycle to observe the expiry wave.
- Record request latency, source reads, hit ratio, source age, and hard-age violations.
- Leave refresh and stale policies off in this run.

### 12.3. Run Short, Medium, and Long TTLs

Test 30s, 60s, and 90s TTLs under the same workload. Change only TTL per run; keep source update rate, payload, request pattern, and cache capacity constant. If 30s TTL drives DB QPS over budget, document it; never enlarge the DB pool just to make a variant appear compliant.

### 12.4. Run Refresh-Ahead

1. Set soft refresh at 45s and hard age at 90s.
2. Enable per-key coalescing and global source rate limiting.
3. Run the workload with hot keys plus keys left unread after warmup.
4. Observe whether refreshes actually trigger per provider semantics.
5. Inject source latency/timeouts and measure in-flight refreshes, retries, and stale response age.
6. Inject a revision update while refresh is running; confirm old refreshes never regress state.

### 12.5. Run Stale-While-Revalidate

When source age exceeds 45s but stays under 90s, requests receive stale responses and trigger background refresh. Measure:

- Request p99 while refreshes are active.
- Allowed stale response ratio.
- Source reads/s and duplicate vs. coalesced refreshes.
- Time from soft threshold until the new revision becomes visible.
- Entries crossing hard age due to slow or failing refreshes.

### 12.6. Run Stale-If-Error

Inject source timeouts/5xx for a defined window, e.g., 20 seconds. Verify:

- Entries still within hard age are served if contract permits.
- Metadata/telemetry record stale-if-error, never fresh.
- Upon source recovery, refreshes pace via backoff without a retry storm.
- Entries past hard age are rejected.
- Auth revocations/NotFound/schema errors are never misclassified as transient source outages.

### 12.7. Run Cold Cache and HPA-Like Bursts

Start multiple fresh cache instances/pods or switch to an empty namespace; ramp traffic in steps. Compare total source reads against pod count. Check whether local limiters multiply across replicas and whether Redis L2 warms once in a coordinated fashion. Never run bursts against production sources.

### 12.8. Repeat and Save Result Artifacts

~~~text
runId
applicationVersion
cacheProviderAndVersion
ttlPolicy
refreshPolicy
stalePolicy
datasetSeed
sourceUpdateSchedule
requestRateAndConcurrency
cacheStateAtStart
podCount
sourceBudget
measurementWindow
metricsSnapshot
knownFaults
operatorNotes
~~~

Never store raw user data or secrets in experiment artifacts. Use synthetic IDs/controlled fingerprints.

## 13. Results Table and How to Interpret It

### 13.1. Sample Results Table

| Variant | Hit Ratio | Source Reads/s | Request p99 | Source Age p99 | Stale Served | Hard Violations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A — lazy 60s | 94% | 115 | 180ms | 58s | 0% | 0 |
| B — lazy 90s | 97% | 82 | 95ms | 86s | 0% | 0 |
| C — refresh 45/90 | 95% | 105 | 32ms | 49s | 4% | 0 |
| D — SWR 45/90 | 95% | 103 | 24ms | 51s | 7% | 0 |
| E — SWR+SIE | 95% | 101 | 25ms | 54s | 8% | 0 |

These are **synthetic figures showing how to read the table**, not Caffeine/Redis benchmarks or real system measurements. Real reports must add cross-run confidence/variance, error rates, DB p99, refresh failures, memory/evictions, and source update-to-visible lag.

### 13.2. Never Compare p99 Across Different Request Mixes

If one run has 80% hot keys and another has 40%, request p99 shifts because of workload, not TTL. Hold request distribution fixed and report latency broken down by hit/miss/stale/refresh paths.

### 13.3. Estimating Source QPS from Workload

With request rate `R` and hit ratio `H`, simple estimated source reads/s:

\[
\text{sourceReads/s} \approx R(1-H)
\]

This assumes one key per request and zero refreshes/retries/read amplification. In real systems:

\[
\text{sourceReads/s} =
\text{missLoads} + \text{refreshLoads} + \text{retries} + \text{otherSourceReads}
\]

Measure at the source adapter/DB metrics directly rather than inferring solely from cache hit ratio.

### 13.4. Evaluating the Stale Budget

With a 90s hard age and 54s source age p99, p99 sits 36s inside the hard boundary. Still examine **max age**, tail distributions, and outage durations; a passing p99 does not guarantee the remaining 1% stays compliant. Count hard-age violations directly and break them down by data class.

### 13.5. When Refresh Cuts Latency at Higher Source Load

This can be a sensible trade-off when the source has headroom and freshness SLOs matter. If source QPS already hugs the budget, lowering the soft threshold from 45s to 20s may refresh too often. Sweep soft thresholds across steps, track refreshes per value update, and pick a balanced setting.

### 13.6. When Stale Served Ratio Rises

A high stale ratio may signal:

- Soft TTL too short relative to refresh capacity.
- Prolonged source latency/outage.
- Refresh worker backlog or overly tight global quota.
- Replica lag rejecting candidates below minimum revision.
- A hot key cohort far larger than projected.

Never weaken hard age or turn off gates just to shrink the stale metric. Diagnose the root cause and fix the source/workers/admission or revise the contract with the business owner.

## 14. Refresh Orchestration: Avoiding Stampedes When Many Keys Reach Soft TTL

### 14.1. Per-Key Single-Flight

If 300 requests concurrently read a soft-stale product, they must not launch 300 source refreshes. A shared future keyed canonically coalesces the work:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

final class RefreshCoalescer<K, V> {
    private final ConcurrentMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    synchronized CompletableFuture<V> refresh(
            K key,
            Supplier<CompletableFuture<V>> loader) {
        CompletableFuture<V> existing = inFlight.get(key);
        if (existing != null) return existing;

        CompletableFuture<V> future;
        try {
            future = loader.get();
        } catch (RuntimeException error) {
            future = CompletableFuture.failedFuture(error);
        }
        inFlight.put(key, future);
        future.whenComplete(
                (value, error) -> inFlight.remove(key, future));
        return future;
    }
}
~~~

This is a simple single-JVM example. `loader.get()` must return a future quickly without blocking synchronously on source calls inside the `synchronized` block. Use `remove(key, future)` so an old future's completion callback never removes a newer entry. More importantly, a local coalescer does not merge refreshes across pods; Redis locks/leases or coordinators reduce duplicate work but still require fencing/version gates.

### 14.2. Coalescing Does Not Bound Total Key Count

Per-key single-flight stops duplicate refreshes for one key, yet 50,000 distinct keys can turn soft-stale simultaneously. Add:

- Global source QPS/token budgets.
- Refresh concurrency caps.
- Bounded queues with deadlines/priorities.
- Jitter so keys do not cross soft thresholds together.
- Per-tenant fairness or query-class quotas.
- Pause/backoff when source p99, Hikari pending, or error rates climb.

### 14.3. Hot-Cohort Refresh Scheduler

For keys needing refreshes even without traffic, a scheduler can work from a measured manifest:

~~~text
for each candidate in priority order:
    if deadline passed:
        mark SKIPPED
    if source budget unavailable:
        defer with jitter
    if source age is still below soft threshold:
        skip
    if another refresh is in flight:
        coalesce
    else:
        load with timeout
        validate scope + source revision + hard age
        conditional fill
        record outcome
~~~

Never scan the entire Redis keyspace to hunt for keys needing refresh. Build bounded manifests from controlled workload/cache metadata and cap candidate counts.

### 14.4. Retries Must Not Become an Unbounded Load Source

A source timeout does not warrant immediate retries. Retries require:

- Transient vs. permanent error classification.
- Max attempts and cumulative deadlines.
- Exponential backoff with jitter.
- A global retry budget.
- Circuit breakers or pauses when the source is unhealthy.
- Retaining last-known-good within hard age if contract allows.

Schema mismatches, auth failures, invalid revisions, and corrupted payloads must never retry like ordinary timeouts.

### 14.5. Refresh Completion Must Cross the Same Version Gate as Foreground Fills

~~~text
Refresh A reads revision41 and pauses.
Writer commits revision42 and advances floor42.
Refresh B reads revision42 and fills current value.
Refresh A completes late.
Conditional fill(revision41) -> REJECTED_STALE.
~~~

Never build a separate refresh code path calling plain `put` while foreground loaders use CAS. Every source fill, refresh callback, warmup task, and retry must obey the exact same cache write invariant.

## 15. Experiment Matrix and Fault Injection

### 15.1. TTL/Refresh/Stale Matrix

| ID | TTL/Soft/Hard | Refresh | Fault | Oracle |
| --- | --- | --- | --- | --- |
| T01 | 30s | No | None | Source QPS and expiry waves measured |
| T02 | 60s | No | None | Source age p99/hard violations |
| T03 | 90s | No | None | Hit ratio vs. stale budget |
| T04 | Soft 45s, hard 90s | Refresh-on-access | None | Hot keys refresh; cold keys not scanned |
| T05 | Soft 45s, hard 90s | Scheduler | None | Cluster-wide source budget honored |
| T06 | Soft 45s, hard 90s | Async refresh | Source slow 500ms | Request latency and in-flight bounded |
| T07 | Soft 45s, hard 90s | Async refresh | Timeout/5xx | Stale-if-error strictly within hard age |
| T08 | Soft 45s, hard 90s | Async refresh | Replica lag 60s | Candidates below minimum revision rejected |
| T09 | Soft 45s, hard 90s | Async refresh | Writer commits mid-refresh | Old completion never overwrites backward |
| T10 | Jittered TTL | Refresh | Simultaneous warm-up | Expiry burst shrinks; hard age does not grow |
| T11 | Expire-after-access | No | Hot key read continuously | Source age gate still bounds staleness |
| T12 | Redis TTL 90s | App refresh | Redis failover/cold | Miss storm stays within source budget |
| T13 | Caffeine L1 + Redis L2 | L1 warm | Pod restart burst | DB loads do not multiply by pod count |
| T14 | Separate negative TTL | Refresh/invalidate | Entity CREATE | Old Missing never served |
| T15 | Query generation | Refresh | INSERT alters membership | Count/page/list share generation |

### 15.2. Testing Hard-Age Boundaries

For a 90s hard age, test exact points:

| Source Age | Expected Result |
| ---: | --- |
| 0s | Fresh |
| 44s | Fresh |
| 45s | Per policy boundary definition; use `>` or `>=` consistently |
| 46s | Soft-stale; served only if SWR enabled |
| 89s | Stale allowed if policy permits |
| 90s | Per defined boundary; zero ambiguity |
| 91s | Hard-expired; never return stale success |

Define exact semantics at 45s and 90s. Mixing `>` in one spot and `>=` in another causes off-by-one-tick drift; tests must mirror the published contract.

### 15.3. Testing Source Outages

Inject outages shorter and longer than hard age:

- 10s outage inside the soft-hard window: SWR/SIE may serve stale and record the outcome.
- 30s outage while source age climbs from 70s to 100s: entry crosses hard age and must be rejected.
- Source recovery: refreshes pace smoothly without retrying all expired keys simultaneously.
- Source returns permission denied or schema error: never classify as a transient outage.

### 15.4. Testing Refresh Races

Pause refresh A after its source read, have the writer commit a new revision, run refresh B, then finish A last. Verify:

- Current cache revision never regresses.
- Readers with minimum revision receive the new version or an appropriate error.
- `refresh_stale_rejected` increments by one.
- No stale value is returned once rejected by the cache writer.
- Retries of refresh A also cannot overwrite backward.

### 15.5. Multi-Layer Checks

| Situation | What to Observe |
| --- | --- |
| Redis L2 fresh, Caffeine L1 stale | L1 event/epoch gate blocks stale |
| Pod offline during invalidation | Reconnect replay/reconciliation or hard-age expiry |
| Browser/CDN holds old response | Edge cache age/ETag/purge contract |
| Redis cold while L1 stays hot | L1 serves only within hard age and revision gate |
| Both L1/L2 cold | Source admission protects the database |

### 15.6. Never Rely on a Single Measurement Run

Run multiple iterations with the same seed, reporting p50/p95/p99, max, and inter-run variance. Change one parameter at a time (TTL, soft age, concurrency, stale policy) so causality stays clear. Changing TTL, payloads, pod counts, and source latency at once makes attribution impossible.

## 16. Integrated Practice: Catalog Card with Caffeine L1 and Redis L2

### 16.1. Context

An API reads product cards by tenant and locale. Each pod has Caffeine L1, Redis acts as shared L2, and PostgreSQL primary is authoritative; a read replica may serve catalog queries when its watermark is fresh enough.

~~~text
HTTP request
   |
   v
Freshness-aware cache facade
   |
   +--> Caffeine L1
   |       |
   |       +--> Fresh / soft-stale decision
   |
   +--> Redis L2
   |       |
   |       +--> Envelope + source revision + sourceAsOf
   |
   +--> Source loader (bounded admission)
           |
           +--> Read replica if watermark >= minRevision
           +--> Primary for stronger read requirement

Writer transaction
   |
   +--> Product row + revision + outbox row (same DB commit)
                    |
                    v
             Invalidation consumer
                    |
                    +--> Advance Redis floor/epoch (monotonic)
                    +--> Notify/reconcile Caffeine L1 pods
~~~

This architecture is illustrative. Not every application needs every piece; pick components based on read-your-writes needs, stale budgets, pod count, event durability, and operational cost.

### 16.2. Initial Policy

| Component | Trial Value |
| --- | --- |
| Soft age | 45 seconds |
| Hard age | 90 seconds from sourceAsOf |
| Caffeine expire-after-write | 90 seconds or shorter per capacity policy |
| Caffeine refresh-after-write | 45 seconds for accessed hot entries |
| Redis TTL | At most remaining hard age, optionally jittered shorter |
| Refresh concurrency | Max 1/key/pod; global source admission |
| Source budget | 120 reads/s across illustrative workload |
| Read-your-writes | Minimum revision returned by writer |
| Stale-if-error | Catalog only, within hard age |
| Authorization/inventory action | Never rely on stale catalog cache as authority |

Note: Caffeine `refresh-after-write` 45s is access-triggered. Redis TTL is storage expiry. Soft age is computed from `sourceAsOf` inside the facade; never assume the two provider timers align automatically.

### 16.3. Execution Steps

1. **Create dataset:** at least 1,000 product cards, revisions starting at 1, controllable `sourceAsOf`; define a 100-key hot cohort.
2. **Build source adapter:** supports primary/replica modes, injected latency, timeouts, replica watermarks, and source-read counters.
3. **Build envelope:** value, schemaVersion, tenant, locale, revision, sourceAsOf, cachedAt.
4. **Build cache facade:** lookup L1 → L2 → source; enforce freshness and minimum revision before returning.
5. **Build refresh coordinator:** per-key coalescing, bounded queue, global QPS/concurrency, timeouts, and retry budget.
6. **Build conditional writer:** reject revisions below current floor; use Redis Lua or versioned namespaces for L2.
7. **Build invalidation path:** DB commit/outbox → consumer advances epoch/floor → L1 event/reconciliation.
8. **Add instrumentation:** cache outcomes, source age, refresh results, source QPS, p99, hard-age violations, and stale responses.
9. **Run A–E:** lazy 60s, lazy 90s, refresh 45/90, SWR 45/90, and SWR+SIE.
10. **Inject faults:** slow DB, replica lag, Redis timeouts, mid-refresh writer commits, offline L1 pods, and TTL waves.
11. **Compare outcomes:** keep only variants meeting freshness contract, source budget, request SLO, and memory budget.
12. **Document decision:** record configuration, assumptions, limits, runbook, and why alternatives were rejected.

### 16.4. Cache Facade Contract

~~~java
public interface ProductCardCache {
    ProductSnapshot get(
            ProductKey key,
            long minimumRevision,
            ReadPolicy policy);

    void invalidate(
            ProductKey key,
            long committedRevision);
}
~~~

The facade centralizes age/revision checks and stale-policy routing. Implementations must:

- Never return a cache hit before checking minimum revision.
- Check L2 before source on L1 miss, distinguishing Redis misses from Redis failures.
- Never fall back unboundedly to the DB on L2 errors.
- Never return stale values past hard age.
- Coalesce refreshes by canonical key.
- Conditionally fill every layer vulnerable to late old loaders.
- Emit metrics on outcomes and source revisions without logging sensitive raw payloads.

### 16.5. Minimum Deliverables in the Experiment Report

- Table of A–E configurations and source budget.
- Charts of request p50/p95/p99 by cache outcome.
- Charts of source QPS and DB p99 across warmup/measurement/TTL waves.
- Source age distribution (p50/p95/p99/max) and hard-age violation count.
- Refresh attempts/success/failure/in-flight/coalesced/stale-rejected.
- Redis memory/eviction/command latency and Caffeine heap/GC.
- Deterministic test results when a writer commits mid-refresh.
- Chosen configuration alongside its freshness contract and known limitations.

## 17. Data-Driven TTL and Refresh Policy Selection

### 17.1. Start from Hard Freshness, Not Hit Ratio

If the business states catalog descriptions must never be older than 90s, lock 90s hard age as the constraint. Then choose soft age so refreshes finish before the hard boundary given real source p99 and queue delays. If refresh p99 is 8s, queue wait p99 is 12s, and source snapshot lag p99 is 10s, a 45s soft age leaves only ~25s buffer; if tails grow, adjust accordingly.

### 17.2. Soft Age Should Reflect Refresh Lead Time

An estimate:

\[
\text{refreshLeadTime} =
\text{queueWait}_{p99} +
\text{sourceLoad}_{p99} +
\text{cacheWrite}_{p99} +
\text{eventualRetryMargin}
\]

Pick soft age early enough to leave headroom before hard age. This is a budgeting guide, not a guarantee; correlated tail latencies and extended outages can exceed estimates. Measure real commit-to-visible and source age.

### 17.3. Long Storage TTLs Can Work When Hard Gates Exist

A cache entry may stay in storage for 10 minutes to soften DB spikes while readers only serve it when source age ≤ 90s and revision meets minimum. Past 90s, the entry helps diagnostics/refresh triggers without being served as fresh. This works only if the cache facade enforces the hard gate on every read path; any path bypassing the gate breaks safety.

### 17.4. Shorter TTLs Do Not Always Make Data Fresher

If source replica lag is 2 minutes, a 10s TTL just forces the app to query the lagging replica more often, getting stale snapshots every time. Fresher sources, watermarks, primary routing, or event propagation fix freshness. Blindly shortening TTLs can raise source load without improving source age.

### 17.5. Refresh-Ahead Must Account for Read Frequency

With Caffeine refresh-after-write, unaccessed keys past the soft threshold do not refresh. With a scheduler, rarely read keys still burn source quota. Use refresh-on-access for hot entries; reserve schedulers for measured critical cohorts under quotas and deadlines.

### 17.6. Tier by Business Value and Access Frequency

| Tier | Example | Trial Policy |
| --- | --- | --- |
| Tier 0 — critical display | Homepage/top category keys | Early refresh, dedicated source quota |
| Tier 1 — normal hot | Popular product cards | Refresh-on-access, SWR within hard age |
| Tier 2 — long tail | Rarely read products | Lazy load, modest TTL |
| Tier 3 — one-off/large | Rare queries, huge payloads | Skip caching or strict admission |
| Sensitive authority | Permissions, reservations, final prices | Never rely on stale display cache for decisions |

Base tiers on workload, source cost, and business value; never mix user-specific data into a shared hot cohort just because it gets high hits.

## 18. Operations and Alerting

### 18.1. Custom Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| `cache_source_age_seconds` | Source age of served values (histogram) |
| `cache_freshness_state_total` | Responses by fresh/soft-stale/hard-rejected |
| `cache_refresh_attempts_total` | Refreshes initiated |
| `cache_refresh_failures_total` | Refresh failures by error category |
| `cache_refresh_inflight` | Currently active refreshes |
| `cache_refresh_rejected_stale_total` | Stale candidates rejected |
| `cache_min_revision_rejected_total` | Cached values failing caller revision |
| `cache_source_load_duration_seconds` | Source load latency |
| `cache_source_loads_total` | Actual source loads |
| `cache_commit_to_visible_seconds` | Lag from commit until readers see the new revision |

These are suggested application-instrumented metrics, not built-in Caffeine/Spring Cache exports. Use finite-cardinality labels such as cache region, layer, data class, outcome, and error category.

### 18.2. Freshness Alerts

- Source age p99 approaching hard age across consecutive windows.
- Any response violating hard age or bypassing the minimum revision gate.
- Commit-to-visible lag exceeding the freshness SLO.
- Refresh failures/in-flight/backlog rising alongside stale served ratio.
- Replica watermark falling behind minimum revision.
- Unusual spikes in stale fill rejections, often correlated with source latency or replica lag.

### 18.3. Source and Cache Alerts

- Source QPS or weighted query units exceeding budget.
- DB p99, Hikari pending, CPU/IOPS/lock waits rising.
- Redis GET/PUT timeouts, memory/RSS, or eviction churn climbing.
- Caffeine heap/GC pauses climbing after refresh bursts.
- Retry amplification or oldest queued refresh exceeding deadline.

### 18.4. Separate Refresh Failures from Hard-Age Violations

A refresh may fail while the entry remains inside the soft-hard window where stale-if-error allows serving. That is a refresh failure, not yet a hard-age violation. Once past hard age, never log the outcome as stale-allowed. Separating metrics helps on-call gauge true severity.

### 18.5. Runbook When the Source Slows Down

1. Inspect source p99, DB pool, replica lag, and query class.
2. Throttle/pause background refresh jobs and retries; preserve foreground source admission.
3. Serve stale only within hard age and permitted data classes.
4. Check refresh backlog, per-key coalescing, and global budget.
5. As the source recovers, ramp refresh rates gradually so expired keys do not retry simultaneously.
6. Confirm source age/revisions converge before closing the incident.

### 18.6. Runbook When an Old Refresh Overwrites New Data

1. Collect the old refresh's source revision, current revision, and applied events/floors.
2. Check whether cache writers use atomic conditional fills or plain PUTs.
3. Pause refresh paths capable of backward overwrites; keep reader minimum-revision gates active.
4. Advance canonical epoch/floor from the authoritative source if supported by your protocol.
5. Reconcile L1/L2 and verify response revisions across pods.
6. Reproduce with latches; add a regression test for inverted completion order.

### 18.7. Runbook During Extended Stale-If-Error

Never stretch hard age just to preserve availability. Evaluate data class, source outage duration, snapshot age, and approved policies. Catalog views can display degraded states within hard bounds; permissions, stock reservations, and final prices must route to authority or fail closed per contract.

## 19. Practical Scenarios and Interpretation

### A. 30s TTL Lowers Hit Ratio Yet Delivers Healthy Source Age

One run hits 88% with 20s source age p99 and DB p99 within budget. A 90s TTL run hits 98% yet reaches 100s source age p99 with hard-age violations.

**Interpretation:** Higher hit rate fails the contract. Try refresh-ahead to keep latency low while respecting hard age, while measuring added background source load.

### B. Expire-After-Access Keeps Hot Keys Forever

A product is read every 20 seconds. With a 60s expire-after-access TTL, it never expires; the source updates every minute while the cache keeps serving the old revision.

**Interpretation:** Idle eviction does not enforce source freshness. Add source-age/revision gates or refresh policies; shortening access TTL does not guarantee freshness.

### C. Caffeine Refresh-After-Write Skips Rarely Read Keys

A key warms at startup and sits untouched for 3 minutes. The team expects refresh-after-write at 45s, yet the next reader discovers the key expired.

**Interpretation:** Caffeine refresh-after-write is access-triggered; unread keys do not refresh. Use a manifest scheduler if low-traffic keys must stay fresh.

### D. Slow Refresh Still Returns the Old Copy

An entry is 50s soft-stale while a 4s refresh runs; the API quickly returns revision 41, and refresh soon updates to revision 42.

**Interpretation:** Valid under SWR if within hard age and permitted for the data class. Record `stale-allowed`, not `fresh`, and respect caller minimum revision if present.

### E. Refresh Fails Yet Stale Is Served

DB times out at 10s; current source age is 62s against a 90s hard age. The catalog keeps serving revision 41.

**Interpretation:** Valid under stale-if-error; track refresh failures and stale responses separately. If the outage pushes source age past 90s, switch to degraded/error per contract.

### F. Source Age Looks Fresh Yet Revision Is Behind Caller's Requirement

Caller just committed revision 42, while cached revision 41 carries a recent `sourceAsOf` due to skewed replica metadata.

**Interpretation:** Timestamp age cannot override minimum revision. Bypass the cache hit, route to primary/wait on watermark, or return a retryable error; never serve revision 41 to read-your-writes.

### G. Revision 41 Refresh Completes After Revision 42

Refresh A reads rev41 and pauses; writer commits 42; refresh B puts 42; A finishes last.

**Interpretation:** If current value reverts to rev41, the cache writer lacks a version gate. Apply CAS/epoch fencing and test with latches. Caffeine single-flight does not replace source ordering.

### H. 90s TTL Under 2-Minute Source Replica Lag

Every cache miss reads a lagging replica. Cache entries look newly written yet hold stale source snapshots.

**Interpretation:** Neither short nor long TTLs cure replica lag. Use watermarks/minimum revisions, budgeted primary fallback, or defer responses per freshness contract.

### I. Redis TTL Has 50s Left While Source Age Is 100s

A payload was warmed from an old snapshot and Redis expiry has not fired. Readers check only PTTL and serve it.

**Interpretation:** PTTL reflects storage lifetime, not source age. Validate envelopes and hard gates on the read path; never treat remaining TTL as freshness.

### J. Caffeine L1 Appears Fresh Locally After Redis L2 Advances Epoch

Pod B missed an invalidation event; its local L1 keeps an old revision while expire-after-access keeps extending it.

**Interpretation:** Enforce epoch/minRevision checks or hard source age; Pub/Sub cannot replay to offline subscribers. Monitor per-pod L1 revision gaps.

### K. Stale-If-Error Accidentally Applied to Authorization

A shared cache facade catches all exceptions and returns last-known-good, including permission provider errors.

**Interpretation:** Misclassified errors. Stale policies belong per data class and error type; revoked permissions or policy lookups must not use stale allow when immediate enforcement is contracted.

### L. TTL Jitter Smooths Expiry Bursts Yet Exceeds Hard Age

The team randomizes TTL between 80–110s for a 90s hard age; entries survive 110s.

**Interpretation:** Jitter must never stretch past hard age. Jitter downward inside bounds or cap TTL against remaining freshness from `sourceAsOf`.

### M. Refresh Worker Fires 500 Source Requests for One Hot Key

A 500-request burst hits soft-stale together, and every request spawns a source loader.

**Interpretation:** Missing per-key coalescing. Merge into one in-flight refresh per instance; across multiple pods, add global coordination/admission and revision gates.

### N. 50,000 Keys Turn Soft-Stale Together

Per-key coalescing works, yet each key runs its own refresh, spiking total source concurrency.

**Interpretation:** Single-flight does not bound total key count. Enforce bounded queues, global source QPS/concurrency, priorities, jitter, and pauses when source p99 hits budget.

### O. Low Cache Miss Rate Alongside Rising Redis Evictions

Warmups/refreshes load oversized payloads; Redis memory fills and evicts other hot keys, driving subsequent misses and DB QPS higher.

**Interpretation:** Refresh/prewarm caused working-set pollution. Measure bytes/value, Redis RSS, evictions, reuse, and headroom; tighten admission or drop low-reuse values.

### P. Hard-Age Violations Read Zero Because Metrics Track Only cachedAt

Dashboards compute age from Redis put time, ignoring `sourceAsOf`. A 70-second replica lag goes unseen.

**Interpretation:** Wrong metric oracle. Instrument source snapshot age and revision; test source adapters for accurate provenance.

### Q. Sleep-Based Test Passes Locally, Flakes on CI

Test sleeps 100ms assuming refresh finished; slower CI runs the assertion before completion.

**Interpretation:** Use fake tickers/clocks for expiry and latches/future timeouts for concurrency. Sleep never establishes happens-before ordering.

### R. Raising TTL from 60s to 120s Halves Source QPS

Hit ratio rises, yet max source age climbs and updates miss the SLA.

**Interpretation:** Balance against hard freshness; try soft refresh before hard age instead of stretching TTL past contract just for lower DB QPS.

## 20. Checklist Before Approving a TTL/Refresh/Stale Policy

### 20.1. Freshness Contract

- [ ] Data class and business owner identified.
- [ ] Soft age, hard age, and exact boundary semantics (`>` vs. `>=`) documented.
- [ ] Hard age measured from `sourceAsOf` or authoritative revision/watermark, not `cachedAt` alone.
- [ ] Minimum revision/read-your-writes checked independently of source age.
- [ ] Stale-while-revalidate and stale-if-error enabled per data class.
- [ ] Authorization, reservations, final prices, and sensitive decisions have separate authoritative policies.
- [ ] Source errors, NotFound, permission denials, schema errors, and replica lag classified distinctly.

### 20.2. TTL, Refresh, and Cache Provider

- [ ] Expire-after-write distinguished from expire-after-access.
- [ ] Caffeine refresh-after-write verified as access-triggered for your exact version.
- [ ] Unaccessed keys have scheduler/expiry behavior aligned with the contract.
- [ ] Redis TTL treated as a storage bound; application readers verify source age/revision.
- [ ] Spring Cache TTL/refresh behavior verified per provider, not inferred from abstraction.
- [ ] TTL jitter never extends past remaining hard age.
- [ ] Refresh failures do not keep stale entries alive indefinitely.
- [ ] Cache evictions and TTL expirations measured separately.

### 20.3. Concurrency and Source Load

- [ ] Per-key single-flight/coalescing in place.
- [ ] Global source QPS/concurrency budget and bounded queues in place.
- [ ] Retries have backoff/jitter, max attempts, deadlines, and a retry budget.
- [ ] Refresh completions cross the same conditional fill/version gate as foreground loaders.
- [ ] Out-of-order completions never regress revisions.
- [ ] Source p99/Hikari pending/replica lag trigger stop or throttle conditions.
- [ ] Cold caches, TTL waves, and pod scale-outs do not breach source budgets.

### 20.4. Measurement and Testing

- [ ] Identical workload, seed, request distribution, and source update schedule across variants.
- [ ] Warmup, measurement window, and cooldown explicitly logged.
- [ ] Hit/miss, source QPS, request p95/p99, source age percentiles/max, and hard-age violations measured.
- [ ] Refresh attempts/success/failure/in-flight/coalesced/stale-rejected measured.
- [ ] Redis memory/eviction/latency and Caffeine heap/GC measured.
- [ ] Fake tickers/clocks used for time-based unit tests.
- [ ] Latches/barriers used to force refresh races; all waits have timeouts and cleanup.
- [ ] Real provider and source integration tests verify critical semantics.
- [ ] Illustrative benchmark numbers clearly labeled; never mistaken for production metrics.

### 20.5. Operations and Safety

- [ ] Metrics maintain finite cardinality without arbitrary raw keys/PII.
- [ ] Dashboards separate `stale-allowed`, `stale-rejected`, and `hard-age violation`.
- [ ] Runbooks cover pausing refreshes, preserving source admission, and verifying revisions.
- [ ] Stale-if-error never catches all exceptions indiscriminately.
- [ ] Reader gates run on cache hits as well as loader paths.
- [ ] L1 reconciliation handles offline pods or lost invalidation events.
- [ ] Cache warmup/refresh never bypasses tenant/permission scopes.
- [ ] Rollback policy ready if new settings push DB/Redis/JVM over capacity.

### 20.6. Four Questions Before Going to Production

1. **How stale is allowed?** Are hard age and minimum revision explicit per data class?
2. **Who refreshes and under what budget?** Caffeine access refresh, Redis scheduler, or event-driven worker; are QPS/concurrency bounded?
3. **What happens if refresh fails?** Stale-if-error within hard age, degraded/error past hard age, and separate authority for sensitive actions?
4. **How do we know it is correct?** Have source age/revision, request SLOs, source QPS, refresh races, and multi-layer behavior all been tested and measured?

**Remember:** TTL governs entry lifecycle; refresh governs when reloading begins; stale policy governs whether old responses may be served. These three form a safe design only when anchored by **authoritative source age/revisions, hard freshness contracts, conditional fills, source budgets, and real measurements**. Never choose settings solely for high hit ratios or fast hits: a sound cache honors committed freshness, keeps source load bounded, and handles slow sources, failed refreshes, and concurrent updates cleanly.
