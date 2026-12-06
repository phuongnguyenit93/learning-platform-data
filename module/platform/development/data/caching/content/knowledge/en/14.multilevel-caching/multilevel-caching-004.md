# Coordinating TTLs Across Tiers and Bounding Stale Data

> **Chapter:** Multilevel Caching  
> **Module:** DATA_CACHING

A Spring Boot service places **Caffeine L1** in each JVM and a shared **Redis L2**. L1 has a 2-minute TTL and Redis has a 5-minute TTL. A developer reasons that "L1 is shorter than L2, so data can never be staler than 5 minutes." Yet at 10:04:59, L1 expires and reloads an entry from Redis with only 1 second of TTL left; if L1 assigns a fresh 2-minute TTL to that copy, it can keep serving until nearly 10:07. A copy past **L2's expiration deadline** remains alive in L1.

This is a very common bug in **multilevel caching**: per-entry expiration timers are mistaken for a **global age limit on the data**. To coordinate safely, the system must distinguish when data was read/verified at the source, when L2 stored it, when L1 copied it, and which deadline **must never be extended** merely because of a cache hit.

This lesson belongs to the **DATA_CACHING** module: designing caches to cut latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede defense, and distributed caching with Caffeine, Redis, and Spring Cache, then measuring operational impact.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the read and write paths of the **L1 local cache → L2 distributed cache → authoritative source** model.
2. Distinguish **per-tier TTL**, **copy age**, **source verification timestamp**, and **staleness limit**.
3. Compute the effective L1 lifetime when loading from L2 without **resetting the hard deadline** of the data.
4. Design metadata such as `sourceVersion`, `validatedAt`, and `hardDeadline` to coordinate TTLs.
5. Identify pitfalls with `expireAfterAccess`, Redis `GETEX`, post-write TTLs, and cache promotion.
6. Coordinate invalidation, post-commit updates, read-your-writes, and stale-repopulation defense across multiple instances.
7. Implement/test a read path with Caffeine, Redis, and Spring Cache, measuring results via L1/L2 hits, origin QPS, p95/p99, memory, and stale hits.

## 2. Reference Architecture: Two Cache Tiers, Two Ownership Scopes

~~~mermaid
flowchart LR
    U[Client] --> A[Application instance A]
    U --> B[Application instance B]
    A --> LA[Caffeine L1 of A]
    B --> LB[Caffeine L1 of B]
    LA -->|L1 miss| R[Shared Redis L2]
    LB -->|L1 miss| R
    R -->|L2 miss| DB[(Database / Source API)]
~~~

**L1 Caffeine:** resides in the application process, very fast, no network round trips. However, each JVM has its own key set, TTLs, evictions, and memory.

**L2 Redis:** accessed by multiple instances, incurs network latency yet is typically cheaper than database queries; has Redis-level TTLs, capacity, and eviction. Redis **does not automatically synchronize** with values already stored in Caffeine.

**Data source:** the database or API designated as the authoritative source. Caches are regenerable copies and do not replace commit rules, access control, or source consistency.

Ideal read path:

~~~text
GET product 42
  -> check Caffeine L1 and freshness metadata
      -> valid: return immediately
      -> miss/stale: check Redis L2 and inspect metadata
          -> valid: populate L1 with lifetime CAPPED by shared deadline
          -> miss/stale: load sufficiently fresh source
              -> write L2 and L1 per policy, version, and deadline
              -> return data
~~~

**The word "valid" at both tiers matters more than "key exists."** An entry sitting in RAM or Redis does not prove it meets data age, session minimum version, tenant/permission checks, or transaction boundaries.

## 3. How Does TTL Differ from Data Staleness?

A key can carry multiple timestamps:

| Symbol | Meaning |
| --- | --- |
| `t_source` | Point in time / version the source data truly reflects; may be a commit timestamp, snapshot watermark, or source verification time. |
| `t_load` | Time the loader received a sufficiently reliable source result. |
| `t_L2_write` | Time the entry was written to Redis L2. |
| `t_L1_fill` | Time the value was written/promoted into Caffeine L1. |
| `D_L2` | Configured TTL for an entry in Redis. |
| `D_L1` | Configured TTL for an entry in Caffeine. |
| `D_fresh` | Maximum allowed age from a defined baseline for copies served by the application. |
| `T_hard` | **Hard deadline**, never extended when merely copying between caches. |

Notice these intervals are **not necessarily equal**:

~~~text
age_since_source_validation = now - t_source_or_validation
age_of_L2_entry            = now - t_L2_write
age_of_L1_entry            = now - t_L1_fill
~~~

For example, an L1 entry written 10 seconds ago may wrap data retrieved from Redis that was last verified at the source 4 minutes ago. **L1 entry age = 10 seconds** does not mean **the source data is only 10 seconds old**.

### How Far Can You Guarantee "No Older Than N Seconds"?

These two statements carry different guarantees:

1. **"Never serve a snapshot older than 5 minutes since source verification"**: enforceable via a deadline propagated across tiers, assuming the verification timestamp is meaningful.
2. **"Never return data more than 5 minutes behind source updates"**: stronger; if a loader reads a lagging replica, the snapshot may already be old before loading. Requires source version/replication lag checks, invalidation, or authoritative reads to prove.

A 5-minute TTL starting at Redis `SET` **does not prove** the source snapshot was fresh. For financial data, permissions, or transactional inventory, TTL alone is not consistency proof.

## 4. Classic Bug: L1 Outlives L2's Deadline

Suppose Redis holds a product copy from 10:00 with a 5-minute TTL:

~~~text
10:00:00  L2 SET product:42, L2 deadline = 10:05:00.
10:04:59  L1 misses, reads L2 HIT with 1 second remaining.
10:04:59  L1 PUT product:42 with a fresh 120-second TTL.
10:05:00  L2 expires.
10:06:30  L1 still HITs, serving the copy fetched from L2 at 10:04:59.
10:06:59  L1 finally expires if nothing else changes.
~~~

Because L1 uses its own deadline of `t_L1_fill + 120 seconds`, it outlives L2's `T_hard = 10:05:00`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    C->>L1: GET at 10:04:59
    L1-->>C: MISS
    L1->>L2: GET product:42
    L2-->>L1: HIT, L2 TTL has 1s left
    Note over L1: Bug: assigns fresh 120s TTL to old data
    L1-->>C: Return value
    Note over L2: L2 expires at 10:05:00
    C->>L1: GET at 10:06:30
    L1-->>C: HIT stale entry past L2 deadline
~~~

**Simply configuring `TTL_L1 <= TTL_L2` is not enough.** Entries in the two tiers are created at **different times**, allowing actual expiration deadlines to invert. You must cap by **remaining lifetime** or the **hard deadline of the source value**, rather than comparing two static config numbers.

## 5. Coordination Rule: Never Extend Data Age Across Tiers

If L2 has a shared copy deadline `T_hard`, promoting to L1 at time `now` must cap L1's lifetime:

\[
D_{\mathrm{L1,eff}}
= \max\!\left(0,\min(D_{\mathrm{L1,config}}, T_{\mathrm{hard}}-now)\right)
\]

If both L2 deadline `T_L2` and source freshness limit `T_fresh` exist, take the earliest bound:

\[
T_{\mathrm{allowed}}
= \min(T_{\mathrm{L2}}, T_{\mathrm{fresh}})
\]

\[
D_{\mathrm{L1,eff}}
= \max\!\left(0,\min(D_{\mathrm{L1,config}},
T_{\mathrm{allowed}}-now-\delta)\right)
\]

where `δ` is an environment-specific **safety margin** covering clock skew, network/serialization delay, and deadline observation error. If remaining time `<= 0`, **do not write the value into L1 as a valid entry**.

### Worked Calculation

~~~text
L2 hardDeadline = 10:05:00.
L1 config TTL   = 120 seconds.
L1 fill at      = 10:04:30.
Safety margin   = 2 seconds.

remaining hard TTL at fill = 30 seconds.
L1 effective TTL = min(120, 30 - 2) = 28 seconds.

L1 must expire no later than ~10:04:58.
~~~

This is a **conservative** approach. A larger safety margin lowers hit rate slightly while cutting the risk of serving expired copies. Tune actual numbers via measurement rather than applying one constant across all topologies.

### Where Should the Deadline Come From?

- If Redis L2 owns the copy deadline, fetch **remaining TTL** on promotion and cap L1. However, reading the value and querying `PTTL` via **two separate commands** introduces a race if the key changes in between.
- If the payload carries a **`hardDeadline` set by the loader/source**, both L1 and L2 enforce the exact same cutoff. Promotion must never **invent a new deadline**.
- If Redis uses a **sliding TTL** (`GETEX`), remaining TTL cannot represent the data's absolute age cap; a separate **source freshness deadline** is mandatory.

Entries can still expire or get evicted **before** the shared deadline. A maximum age limit does not promise the item remains cached until that timestamp.

## 6. Store Metadata with Values to Prevent Age Resets

Example envelope shared between L1 and L2:

~~~json
{
  "schemaVersion": 2,
  "sourceVersion": 18,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "kind": "FOUND",
  "payload": {
    "id": 42,
    "price": 149000,
    "currency": "VND"
  }
}
~~~

**`validatedAt`:** timestamp when data was fetched or verified against a defined source/snapshot. It is **not necessarily when the record last changed**.

**`sourceVersion`:** comparable version within a domain, rejecting lower versions for read-your-writes or preventing regressive cache writes. Never compare versions across unrelated aggregates just because both use integers.

**`hardDeadline`:** final timestamp permitted for this snapshot under the age policy. When copying L2 → L1, **preserve** this field unchanged.

**`schemaVersion`:** ensures serializer and value semantics match the running app version. When changing schemas, use a new key namespace and/or validate the envelope.

**`kind`:** distinguishes `FOUND` from `ABSENT` or valid empty results. Never let a timeout produce a fake `ABSENT`.

### Mandatory Rules

1. Storage TTLs in Redis and Caffeine may be shorter than `hardDeadline`.
2. If an entry passes `hardDeadline`, **never serve it as fresh** even if the backend still holds it.
3. An L2 hit must never refresh `validatedAt` or `hardDeadline` without actually re-verifying the source.
4. Only when a loader **genuinely re-reads/re-verifies** the source may it issue a new envelope and deadline per freshness contract.
5. Never compute deadlines solely from "when API serialization finished" if the source value may have come from a lagging replica or stale snapshot.
6. For hard cross-host limits, account for clock skew; system clocks are not automatically synchronized by assumption.

## 7. Per-Tier TTLs: A Baseline Policy

A common baseline:

| Tier | Goal | Example Policy | Additional Conditions |
| --- | --- | --- | --- |
| Per-JVM **Caffeine L1** | Cut network hops to Redis | Max 20–30s write TTL; bounded count/weight | Never exceed envelope `hardDeadline`; invalidate on events |
| Shared **Redis L2** | Cut DB/API queries, share cache | Max 5m TTL, with jitter if many keys warm together | Never extend source freshness deadline on Redis hit |
| Database / source | Ensure correctness | Commit/version/replica watermarks | Pick source matching read-your-writes and transactions |

The 30-second / 5-minute numbers are **examples only**, not production defaults. Consistency needs may force shorter L1 TTLs, or allow longer TTLs when reliable versioning/invalidation is in place.

**Do not automatically match L1 TTL to L2 TTL on every L2 hit.** L1 might only need 20 seconds to save network calls while honoring a shared 5-minute `hardDeadline`. Each L1 fill grants a **capped local lease**; it does not grant **new source age**.

### When Can L1 TTL Exceed L2 TTL?

If a system **intentionally** keeps L1 longer as a stale-if-error backup or if L2 is prone to early capacity eviction, configuration may differ. You must publish the **staleness contract**, enforce `hardDeadline`/`staleGrace`, and avoid mislabeling stale data as fresh. Never equate "L2 key disappeared" with "every L1 must miss" unless that is an explicit design rule.

## 8. Harder Problem: L2 Keep-Alive via Sliding TTLs

If Redis uses:

~~~redis
GETEX tenant:acme:product:42 EX 300
~~~

every read of an existing key resets **Redis TTL back to 300 seconds**, creating **time-to-idle / sliding expiration**. Under continuous traffic, a hot key may **never idle-expire**.

When L1 promotes from L2:

~~~text
10:00  Loader verifies source version 18 and writes L2.
10:04  L2 GETEX returns version 18, extends TTL by 5 minutes.
10:08  L2 GETEX again, extends TTL by 5 minutes.
11:00  L2 may still hold version 18 due to constant reads.
~~~

If the database updated to version 19 at 10:10 without invalidation, the cache can keep serving version 18 indefinitely. **Redis `PTTL` at 11:00 might be near 300 seconds**, yet that **does not prove** the value is fresh.

To combine TTI with freshness:

~~~text
Redis idle TTL:                300 seconds (resets on access)
Envelope source hardDeadline:  10:05:00 (never resets on access)

L1/L2 treat entry as FRESH only while now < hardDeadline.
Once hardDeadline passes, reload/re-verify source or apply explicit fallback.
~~~

Caffeine's `expireAfterAccess` behaves identically: hits keep extending idle lifetime. If data must be revalidated within N seconds, combine **`expireAfterWrite`** or a `hardDeadline` and version checks; idle TTL alone is insufficient.

## 9. Redis L2: Writing Values and TTLs Properly

Example entry carrying an envelope derived from source results:

~~~redis
# JSON value includes sourceVersion, validatedAt, hardDeadline.
# 300-second TTL is an example max storage TTL.
SET product:v2:tenant:acme:id:42 \
  '{"schemaVersion":2,"sourceVersion":18,"hardDeadline":"2026-12-05T10:05:00Z","kind":"FOUND","payload":{"id":42,"price":149000}}' EX 300

GET product:v2:tenant:acme:id:42
PTTL product:v2:tenant:acme:id:42
~~~

Line continuations `\\` are for readability; real Redis CLI commands can sit on one line. Passing `EX` to `SET` stores value and expiry in **one atomic step**. Calling `SET key value` without an expiry or `KEEPTTL` removes the prior TTL, turning the entry persistent.

### Reading GET Then PTTL Is Not an Atomic Snapshot

~~~text
Reader GET key -> receives version 18.
Writer SET key version 19 EX 300.
Reader PTTL key -> gets TTL of version 19.
Reader pairs "version 18 value" with version 19's TTL.
~~~

A `GET` followed by `PTTL` **does not guarantee** both refer to the same entry under concurrency. If both value and TTL must come from the same snapshot, use a Redis Lua script/protocol to fetch them atomically on the server—and still verify **whether that TTL represents freshness or storage lifetime**.

Semantically cleaner is embedding `hardDeadline` **inside the envelope itself**, so value and age metadata come back in one `GET`. Clock skew and stale writes/invalidations still require handling.

### On L2 Miss

A Redis miss can result from TTL expiration, `maxmemory` eviction, invalidation, cache errors, new key schemas, or cold keys. **A miss does not mean the source changed**; the loader must still select the right source, check permissions, classify results, honor timeouts, and store valid snapshots. If Redis is unavailable, fall back with throttling rather than treating every exception as an unbounded cache miss.

## 10. Caffeine L1: Expiry Driven by Envelope Deadline

One way to prevent L1 from outliving a hard deadline is per-entry lifetimes via `Expiry<K,V>`. Java example (assuming DTO/record types are defined):

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.time.Instant;

record CacheEnvelope<T>(
    T payload,
    long sourceVersion,
    Instant hardDeadline
) {}

final class LocalProductCache {
    private static final long LOCAL_CAP_NANOS =
        Duration.ofSeconds(30).toNanos();

    private static long lifetime(CacheEnvelope<?> value) {
        long remaining = Math.max(0L,
            Duration.between(Instant.now(), value.hardDeadline()).toNanos());
        return Math.min(LOCAL_CAP_NANOS, remaining);
    }

    final Cache<String, CacheEnvelope<ProductDto>> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfter(
                new Expiry<String, CacheEnvelope<ProductDto>>() {
                    @Override
                    public long expireAfterCreate(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime) {
                        return lifetime(value);
                    }

                    @Override
                    public long expireAfterUpdate(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime,
                            long currentDuration) {
                        return lifetime(value);
                    }

                    @Override
                    public long expireAfterRead(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime,
                            long currentDuration) {
                        // Reads never refresh hard deadline or local TTL.
                        return currentDuration;
                    }
                })
            .recordStats()
            .build();
}
~~~

### Explanation

- On every **create or update**, L1 TTL becomes **min(30 seconds, time remaining until `hardDeadline`)**.
- `expireAfterRead` returns `currentDuration` unchanged so hits **never extend** expiration.
- Entries past `hardDeadline` receive duration 0 and must not be served as fresh.
- `maximumSize` bounds mapping count only; if payload sizes vary widely, consider `maximumWeight`/`weigher` and measure real heap.

**Code sample limits:** `Instant.now()` in the JVM and timestamps in the envelope must follow consistent clock conventions; host clock drift skews remaining-time calculations. For strong cross-host guarantees, apply safety margins, synchronized clocks, and/or read-path version checks. This snippet only handles TTL—it does not guard against old writers overwriting newer ones or serialization errors.

For wall-clock-based durations, `Duration.toNanos()` can overflow if deadlines are absurdly far in the future; production code should cap max lifetimes, validate metadata, and never accept arbitrary `hardDeadline` values from clients.

## 11. Multilevel Reads Checking Both Age and Version

A read service can share **one predicate** to validate entries across both L1 and L2:

~~~java
boolean acceptable(
        CacheEnvelope<ProductDto> entry,
        long minimumVersion,
        Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline());
}
~~~

`minimumVersion` can be 0 when no read-your-writes token is present, or a committed version of that aggregate; **never compare versions across different data domains**.

Pseudocode flow:

~~~java
ProductDto read(String key, long minimumVersion) {
    CacheEnvelope<ProductDto> local = l1.getIfPresent(key);
    if (acceptable(local, minimumVersion, clock.instant())) {
        metrics.l1Hit();
        return local.payload();
    }

    if (local != null) l1.invalidate(key);

    CacheEnvelope<ProductDto> shared = l2.getEnvelope(key);
    if (acceptable(shared, minimumVersion, clock.instant())) {
        metrics.l2Hit();
        // L1 is capped by the same hardDeadline carried by shared.
        l1.put(key, shared);
        return shared.payload();
    }

    metrics.originLoad();
    CacheEnvelope<ProductDto> fresh =
        source.loadWithVersionAndDeadline(key, minimumVersion);

    if (!acceptable(fresh, minimumVersion, clock.instant())) {
        throw new ConsistencyUnavailableException("Insufficient freshness");
    }

    // Must guard version/generation when concurrent writers/loaders exist.
    l2.putIfVersionAllows(key, fresh);
    l1.put(key, fresh);
    return fresh.payload();
}
~~~

This is **architectural pseudocode**, not a standalone compilable class: `l2`, `source`, `clock`, `metrics`, exceptions, and `putIfVersionAllows` are application-supplied. For access-controlled data, check caller authorization **before returning any cache hit**, and isolate keys by tenant/currency/filter/permission context.

### Two Independent Conditions

1. **Age/metadata:** entry has not passed `hardDeadline` and meets `minimumVersion`.
2. **Safe cache write:** an old loader must not overwrite Redis/L1 if a commit or invalidation occurred concurrently.

Meeting condition 1 at source-read time **does not guarantee** a delayed cache write afterward is safe. Generation/fencing or atomic compare-and-set publication is needed under concurrency.

## 12. Spring Cache: Annotations Do Not Coordinate TTLs Across L1/L2

Spring Cache provides `@Cacheable`, `@CachePut`, `@CacheEvict`, and `CacheManager` APIs. Yet **two separate `CacheManager` instances** do not automatically enforce a shared TTL contract:

~~~text
@Cacheable("products")
    |
    +--> CaffeineCacheManager?
    +--> RedisCacheManager?
~~~

The active manager/provider determines storage location, TTL, and semantics. Configuring:

~~~java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30));

RedisCacheConfiguration.defaultCacheConfig()
    .entryTtl(Duration.ofMinutes(5));
~~~

**merely sets two independent configuration durations**. It **does not automatically** ensure an entry copied from Redis into Caffeine stays within the Redis entry's `hardDeadline`. In particular, `@Cacheable` does not track `validatedAt` or `sourceVersion` on its own.

### A Dedicated Component Should Own Lookup Ordering

Structure it as:

~~~text
Controller
    -> ProductReadService
         -> CachePolicy / FreshnessValidator
         -> Caffeine L1
         -> Redis L2
         -> ProductRepository / source
~~~

Or implement a custom **Composite Cache** conforming to the Spring Cache API, explicitly handling:

- `get`, `put`, `evict`, and `clear` ordering across both tiers.
- Distinct TTLs and envelopes carrying deadlines/versions.
- `sync=true` semantics for key coalescing—per-JVM vs. cluster-wide.
- Behavior when L1 is stale, L2 is newer, or L2 fails.
- Cache-aside misses, null/negative caching, and post-commit updates.

Do not attach multiple tiers to **the same cache name** without defining explicit lookup orchestration; `CompositeCacheManager` selects a provider for a cache name rather than executing "L1 miss → L2 → source" under a unified TTL contract.

### Spring Data Redis and TTI

`entryTtl(Duration)` typically sets lifetime from write time, whereas time-to-idle semantics require version-specific configuration/APIs. If a read path refreshes Redis TTLs, **`hardDeadline` inside the envelope must still be verified**. Never treat a Spring Cache hit as proof the source has not changed.

## 13. TTL and Invalidation: Two Distinct Layers of Protection

Suppose product 42 is cached at 10:00 with a `hardDeadline` of 10:05, and the database commits a price change at 10:02:

~~~text
10:00  L1 and L2 hold product version 18.
10:02  Database commits product version 19.
10:02+ Post-commit invalidation event is emitted.
10:02+ Redis deletes key or advances generation.
10:02+ Caffeine JVMs need to evict or observe the new version.
~~~

**TTL only bounds how long a copy may be used from a baseline timestamp**; it does not notify caches that the source changed at 10:02. Relying on TTL alone lets requests keep reading version 18 until `hardDeadline`.

A complete policy combines:

1. **Post-commit invalidation/updates** when mutations occur.
2. **TTL/`hardDeadline`** to cap retention if events are delayed or lost (per freshness contract).
3. **Version barriers** for read-your-writes or monotonic reads.
4. **Sufficiently fresh read sources** on misses, avoiding lagging replicas.
5. **Loader race guards** under concurrent requests.

If business rules require every user to see commits **immediately**, async events and TTLs cannot guarantee it alone. Use an appropriate consistent read protocol or relax the contract to allow bounded lag.

## 14. Invalidation Across L1 Caches on Multiple Instances

A mutation processed on Redis L2 **does not automatically evict** values inside other JVMs:

~~~text
Instance A Caffeine: product:42 version 18
Instance B Caffeine: product:42 version 18
Redis L2:          product:42 version 18

Writer commits version 19.
DEL Redis L2 succeeds.

Instance A/B Caffeine still retain version 18 without another mechanism.
~~~

Coordination options:

| Mechanism | Scope | Main Limitation |
| --- | --- | --- |
| Short L1 TTL | All instances independently on their own clocks | Only provides a **time cap from fill**, not immediate post-commit eviction |
| Pub/Sub invalidation | Pushes local delete events to live instances | Disconnected subscribers **miss messages**, needing missed-event recovery |
| Durable event / outbox / CDC | Persistent log, replay/retry from source | Processing lag; needs ordering and idempotency |
| Group generation in keys | Switches namespace on update | Every instance must learn new generation; old keys stay until TTL/eviction |
| Version check on read | Rejects entries below required floor | Requires a reliable version authority; may add lookup cost |

**You cannot guarantee RYW simply by setting "L1 TTL = 10 seconds."** Users can still read stale data for 10 seconds after a successful write. When immediate visibility is required, carry a session minimum version and bypass stale caches.

## 15. Race: An Old Loader Returns After L2 Refreshes

Another failure occurs even when every tier configures TTLs properly:

~~~text
T1  Reader A has L1+L2 MISS; starts DB read of version 18.
T2  Writer B commits DB version 19.
T3  B invalidates Redis and emits L1 delete event.
T4  Reader C loads fresh source and writes L2 version 19.
T5  Slow Reader A finishes and writes L2 version 18.
T6  Another L1 promotes version 18 with a fresh valid TTL.
~~~

TTL limits **do not prevent stale overwrites**. An old version written late receives a **brand-new TTL window**, masking the out-of-order publication.

### Defensive Measures

- **Generation/fencing:** loader captures generation `g` before loading; if an event advances `g→g+1`, results from `g` cannot be published under the new generation.
- **Version-aware writes:** never overwrite a higher version with a lower one; check-and-set must be **atomic inside the store** when guaranteed behavior is needed.
- **Idempotent invalidation:** duplicate or late events must never regress newer values.
- **Per-key single-flight:** reduces duplicate miss loads, yet **does not guarantee freshness**.
- **Primary/replica watermarks:** loaded source snapshots must meet minimum freshness; otherwise misses reload stale data.

To guard Redis, client-side `GET` followed by `SET` is **not atomic** against concurrent writers. Use Redis scripts with structured values/versions or generation keys to eliminate races.

## 16. When L2 Lacks an Entry That L1 Still Holds

L2 can lose entries due to:

- TTL expiration.
- `maxmemory` eviction.
- Invalidation after a source update.
- Namespace/schema version change.
- Redis restart/failover or data loss.

Not every cause has the same meaning for L1:

| Reason L2 Lost the Key | Should L1 Keep Serving Its Value? |
| --- | --- |
| **L2 TTL expired due to hard freshness deadline** | **No**, once the snapshot's hard deadline passes. |
| **L2 evicted strictly due to memory pressure** | Possibly, if L1 remains valid by `hardDeadline`/version/permissions. |
| **L2 invalidated due to DB update** | No, when contract requires seeing updates. |
| **L2 switched schema namespace** | Never serve incompatible schema values to newer read paths. |
| **L2 unavailable while L1 is fresh** | Can keep hitting L1 if freshness/consistency still hold. |

**Key insight:** L2 is not always the "source of truth" for whether L1 is valid. You need to know the **reason** alongside age/version rules. An L2 memory eviction does not mean L1 is stale, whereas an L2 `DEL` from a DB update is a critical signal that must reach L1.

## 17. Stale-While-Revalidate and Stale-If-Error Need Strict Bounds

Some systems intentionally serve slightly stale data to cut latency or survive source outages:

**Stale-while-revalidate:** past a *soft deadline*, serve the cached value temporarily while a background task revalidates/refreshes. **Stale-if-error:** when the source fails, serve the prior value within a **defined grace window**.

~~~text
validatedAt          = 10:00
softRefreshAt        = 10:03
hardFreshDeadline    = 10:05
staleGraceDeadline   = 10:06 (only when policy permits)

10:00..10:03: FRESH
10:03..10:05: may trigger refresh; still served per policy
10:05..10:06: STALE, served only under explicit fallback mode
after 10:06:  never serve this copy even if source fails
~~~

This is an **example**. If a contract promises data is never more than 5 minutes old, you **cannot** add a stale grace until 10:06 and still claim "within 5 minutes." Access control, checkout inventory, and transactional pricing/balances may **disallow stale responses altogether**.

### Where to Keep the Old Copy?

A cache that deletes entries upon TTL expiry may **have nothing left for fallback**. To support stale-while-revalidate, systems use:

- Storage TTL longer than soft TTL while the **read path checks freshness state explicitly**.
- Separate entries: fresh cache vs. stale fallback with distinct deadlines and budgets.
- Controlled provider refresh mechanisms retaining old values if semantics fit.

Never use Redis `GETEX` or Caffeine `expireAfterAccess` to extend stale entries indefinitely without enforcing hard deadlines and stale grace caps.

## 18. TTLs for Negative Caching and Empty Results

Multilevel caches hold more than `FOUND`:

~~~text
FOUND(product)       -> source confirms product exists.
ABSENT(product)      -> source confirms product not found.
EMPTY(searchResult)  -> query succeeded with zero items.
ERROR(timeout)       -> source state could not be confirmed.
~~~

**ABSENT** typically needs a shorter TTL to avoid persistent 404s after creation; **EMPTY** needs policies matched to membership volatility; **ERROR** must never silently become `ABSENT`.

Example:

~~~text
L2 negative TTL = 30 seconds from source confirming ABSENT.
L1 negative TTL cap = 5 seconds.
L1 reads ABSENT from L2 with 2 seconds left.

To enforce hard deadline <= 30 seconds:
  effective L1 TTL <= 2 seconds (minus safety margin).
~~~

If creation succeeds at second 10, negative entries must be invalidated across relevant tiers per contract—do not force a creator expecting read-your-writes to wait 30 seconds.

A `404` response is not automatically cacheable if it masks permission denial or depends on user identity. Keys and policies must isolate tenant, permission, and scope properly.

## 19. How Capacity and Eviction Affect TTL Choices

L1 has a strict JVM heap budget; L2 shares Redis RAM per instance/cluster. A long TTL **does not guarantee** survival until deadline if the cache fills up:

| Tier | Common Constraint | Effect |
| --- | --- | --- |
| Caffeine L1 | `maximumSize` or `maximumWeight` | Entries evicted early; lowers L1 hits without necessarily raising DB QPS if L2 hits |
| Redis L2 | `maxmemory` + `maxmemory-policy` | L2 misses climb, potentially pushing source QPS up |
| Multi-JVM Caffeine | Separate budget per instance | Cluster footprint scales with instance count; repeated warm-ups |

Setting L1 TTL too short inflates Redis QPS; too long complicates invalidation fan-out and raises staleness. Long Redis TTLs boost L2 hits yet increase RAM pressure and staleness risks without invalidation/versioning. Short TTLs at both tiers can induce churn without guaranteeing correctness.

Never tune around hit rate alone. Track **origin loads**, memory/eviction, stale incidents, Redis request costs, and end-to-end p95/p99.

## 20. Calculating Tier Benefits and Load

Suppose:

~~~text
Total read QPS:                    Q = 1,000 / second
L1 hit rate across all requests:   h1 = 90%
L2 hit rate on L1 misses:          h2 = 80%
~~~

Then:

\[
\mathrm{L2\ read\ QPS} = Q(1-h_1)
= 1{,}000\times 0.10 = 100
\]

\[
\mathrm{Origin\ load\ QPS}
= Q(1-h_1)(1-h_2)
= 1{,}000\times 0.10\times 0.20 = 20
\]

Under simple latency assumptions:

~~~text
L1 lookup: 0.5 ms on every request.
Redis lookup: +3 ms on L1 miss.
Origin load: +50 ms when both L1 and L2 miss.
~~~

Approximate mean latency:

\[
E[L]\approx 0.5 + (1-0.9)\times 3
+ (1-0.9)(1-0.8)\times 50
= 1.8\ \mathrm{ms}
\]

This is an **illustrative model**, omitting serialization, queuing, fan-out, timeouts, cache writes, and concurrency. You cannot derive p95/p99 using the same mean formula.

### How Changing TTL Shifts These Ratios

- Shorter L1 TTL can **lower `h1`**, increasing Redis QPS.
- Shorter L2 TTL or heavy eviction **lowers `h2`**, increasing origin load.
- Longer L1 TTL may raise **`h1`**, yet increases staleness risk without versioning/invalidation.
- Longer L2 TTL may raise **`h2`**, yet origin freshness still depends on hard deadlines and invalidation.

**Critical condition:** `h2` is a **conditional** hit rate over requests that missed L1. Never plug in an L2 hit rate measured on a different request population without normalizing denominators.

## 21. Testing Multilevel TTLs Along a Timeline

Do not limit tests to "set key → sleep a few seconds → get." Test **promotion when L2 is near expiration**, source updates, multi-instance setups, and cache failures. Use fake tickers/clocks in unit tests for TTL logic, and real Redis in integration tests for actual expirations.

### Essential Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| L2 has 1s TTL left, L1 cap is 30s | L1 does not serve the copy for 30s past hard deadline |
| L1 entry just filled, yet envelope passed `hardDeadline` | Never served as fresh regardless of L1 config TTL |
| L2 `GETEX` extends idle TTL while `hardDeadline` expired | Old copy rejected even with high `PTTL` |
| L1 `expireAfterAccess` receives constant hits | Does not outlive `hardDeadline` when revalidation required |
| L2 evicted for RAM while L1 remains fresh | L1 may continue serving per policy; L2 eviction not treated as source mutation |
| DB commits v19, Redis `DEL`s, instance B L1 holds v18 | Never return v18 when `minVersion=19` required |
| Old loader writes v18 after writer 19 | Version-aware write/fencing blocks regression |
| L2 miss, loader reads replica v18 after commit 19 | Never serve v18 for requests requiring v19 |
| Redis read fails while L1 remains fresh | May return L1 per contract; avoid treating Redis exception as infinite misses |
| Redis write fails after successful source load | Separate cache population failure from source failure; clear response policy |
| Source returns `ABSENT`, then record INSERTed | Negative entries properly invalidated or version-checked |
| Combined write TTL and access TTL | Verify idle extension never stretches absolute age cap |
| Many keys warmed together | Jitter/refresh/single-flight dampens post-expiry load spikes |
| L1/L2 share key across incompatible schemas | No deserialization failures or wrong payload versions |
| Tenant A/B share product ID | Keys and permissions isolated; no cross-tenant sharing |

### Edge-Case Test: Promote One Second Before Deadline

~~~text
Given:
  L2 envelope hardDeadline = t=300s.
  L1 TTL cap = 30s.
  L1 currently lacks the key.
When:
  at t=299s, L1 promotes envelope from Redis.
Then:
  at t=299.5s entry may still be FRESH.
  at t=300s entry is no longer valid per hardDeadline.
  at t=310s old envelope is NEVER served as FRESH.
~~~

This catches the **TTL reset on promotion** bug that standard cache tests easily miss.

### Post-Invalidation Concurrency Test

~~~text
T1  Reader A starts source load v18, held at a latch.
T2  Writer B commits v19.
T3  B invalidates / bumps generation.
T4  Reader C loads v19 into L2 and L1.
T5  Release A to attempt writing v18.
Assert:
  v19 is not overwritten by v18,
  requests with minVersion=19 never get v18,
  v18's TTL is never freshly granted to mask stale data.
~~~

Single-JVM tests are insufficient when production runs multiple instances; integration tests must exercise invalidation delivery and remote local caches.

## 22. Operational Observability and Alerting

| Metric | Meaning |
| --- | --- |
| `l1_hit_total` / `l1_miss_total` | Is L1 reducing network hops as expected? |
| `l2_hit_total` / `l2_miss_total` on L1 misses | Is Redis absorbing origin load? |
| `origin_load_total` / latency / error | How much load reaches the source past both tiers? |
| `cache_entry_age_seconds` | Entry age per tier, distinct from snapshot age |
| `source_snapshot_age_seconds` | Age since source verification/snapshot, when metadata is trustworthy |
| `hard_deadline_reject_total` | How many present entries were rejected for exceeding age limits |
| `version_barrier_reject_total` | Entries failing read `minVersion` requirements |
| `ttl_clamp_total` / duration | How often L1 TTL was capped by the shared deadline |
| `commit_to_invalidation_lag` | Delay from DB commit to L2/L1 event processing |
| `l1_invalidation_received_total` | Identifies nodes potentially dropping events |
| Redis `used_memory`, `evicted_keys` | L2 capacity pressure and evictions |
| Caffeine estimated size/weight and heap/GC | Per-instance L1 memory pressure |
| API read p50/p95/p99, stale incidents | Balance of latency and correctness |
| `singleflight_join_total`, retry/circuit status | Load coalescing behavior when both L1/L2 miss |

In particular, monitor **the lag from source commit until all cache tiers stop serving the old version**, not just Redis `DEL` latency. A successful `DEL` says nothing about Caffeine instances on other hosts.

Never use high-cardinality cache keys, user IDs, or tenant IDs as metric labels. Aggregate by cache group, service, region, outcome, and staleness reason; diagnostic logs must obey security rules.

## 23. Practice Scenarios

### Scenario A — Two Different TTLs

Redis L2 writes a value at 09:00 with a 5-minute TTL. Caffeine L1 has a 2-minute TTL. L1 misses at 09:04:50 and fetches from Redis. If L1 sets a fresh 2-minute TTL, until when can stale data be served? How should this be fixed?

**Hint:** L1 can keep hitting until roughly **09:06:50**, past L2's 09:05 deadline. Cap by **remaining lifetime / `hardDeadline`**; with a safety margin, expire L1 before 09:05.

### Scenario B — Redis Extends TTL on Read

Redis runs `GETEX key EX 300` on every L1 miss. A hot key is never idle for 300 seconds. Why doesn't `PTTL key=290` prove the data is fresh?

**Hint:** `PTTL` reflects the **recently refreshed idle/storage TTL**, not age since source validation. A separate `hardDeadline`, version, or invalidation is required.

### Scenario C — Does a Short L1 TTL Guarantee RYW?

L1 TTL is 10s; L2 TTL is 300s. A user updates a price, the DB commits version 19, and another instance still holds L1 version 18. Can a 10-second TTL alone guarantee the user sees their write immediately?

**Hint:** No. They can receive stale data for up to 10 seconds. Use `minVersion`, synchronous invalidation, or read a sufficiently fresh source per contract.

### Scenario D — L2 Eviction

Redis evicts a key upon hitting `maxmemory`; L1 still holds a copy within `hardDeadline` with no source change signal. Must L1 immediately delete its entry just because L2 lacks it?

**Hint:** Not necessarily. Redis eviction reflects memory pressure, not a source mutation. Policy can allow L1 to continue serving valid entries.

### Scenario E — Stale Repopulation

Loader A reads version 18, writer B commits version 19 and invalidates, then A writes version 18 into Redis. Do a 20s L1 TTL and 300s L2 TTL fix this?

**Hint:** No. TTL only sets how long the written value survives. You need version-aware CAS, generation/fencing, and sufficiently fresh read sources.

### Scenario F — Calculating QPS

A system serves 2,000 reads/s, with an 85% L1 hit rate and a 90% conditional L2 hit rate on L1 misses. Ignoring retries, each double miss produces one source load. Roughly what are Redis read QPS and source QPS?

**Hint:** Redis ≈ `2,000 × 0.15 = 300` reads/s; source ≈ `300 × 0.10 = 30` loads/s. Changing TTLs can shift both hit rates simultaneously.

### Scenario G — Aggregate Queries

A search page reports `sourceVersion=19` because every returned row has version 19, yet a newly INSERTed product is missing from the list. Is that sufficient proof the query reached watermark 19?

**Hint:** No. Versions on returned rows **do not prove query membership, sorting, or pagination** reflect all changes. Use a snapshot/query watermark or group generation.

### Scenario H — Stale-If-Error

An application promises never to serve snapshots older than 5 minutes, yet enables a 2-minute stale-if-error grace when Redis/DB fail. Can it still claim to meet the "max 5 minutes old" SLO?

**Hint:** No. A 2-minute grace turns the real limit into 7 minutes from the chosen baseline; either revise the contract or stop serving stale past 5 minutes.

## 24. Production Design Checklist

- [ ] Each tier clearly defined: L1 Caffeine/JVM, L2 Redis/cluster, authoritative source, and sharing scopes.
- [ ] Entry TTL, idle TTL, source validation time, source version, and hard freshness deadline distinguished.
- [ ] Promoting L2 → L1 never **resets source age**; L1 TTL is capped by remaining valid lifetime.
- [ ] Where Redis `GETEX` or Caffeine `expireAfterAccess` is used, a separate hard deadline enforces revalidation.
- [ ] Age/version metadata stored **with the value** or read atomically; no `GET` + `PTTL` race.
- [ ] Safety margin / clock skew policy and expired-deadline handling defined.
- [ ] L2 TTL never equated with business freshness when sources have replica lag or stale snapshots.
- [ ] Proper **post-commit** invalidation/updates covering derived keys, query memberships, and all cache tiers.
- [ ] All JVMs receive events or rely on TTL/versioning/reconciliation for missed notifications.
- [ ] Read-your-writes uses `minVersion`/fresh source reads rather than relying solely on short TTLs.
- [ ] Stale loader repopulation blocked after invalidation via generations, version-aware writes, or fencing.
- [ ] `FOUND`/`ABSENT`/`EMPTY`/`ERROR` distinguished; proper negative TTLs and creation invalidations applied.
- [ ] Per-tier capacity/eviction configured; TTL never treated as a retention guarantee.
- [ ] Warm-up, TTL jitter, single-flight, and backpressure curb miss storms.
- [ ] Stale-while-revalidate / stale-if-error have explicit soft/hard/grace deadlines and documented contracts.
- [ ] Spring Cache managers / composite layers have clear semantics, tested across success/failure, multi-instance, and transactions.
- [ ] Tests cover promotion right before `hardDeadline`, sliding Redis TTLs, replica lag, and concurrent updates.
- [ ] Metrics track separate L1/L2 hits, origin QPS, p95/p99, expiry clamping, stale rejections, invalidation lag, and memory/eviction.

## Summary

**Coordinating TTLs across tiers** cannot be reduced to "Caffeine L1 30 seconds, Redis L2 5 minutes." As the same snapshot moves from source → Redis → Caffeine at **different timestamps**, each `put` can inadvertently **grant extra lifetime** to old data. A robust design carries **`sourceVersion`/`validatedAt`/`hardDeadline`** alongside the value and enforces **one shared hard cutoff across all tiers**; L1 TTL on promotion must be capped by **remaining valid lifetime**, never reset to full duration. With sliding Redis TTLs or Caffeine `expireAfterAccess`, hard deadlines matter even more because hot keys can remain idle-alive forever.

Bounding age since source verification still **differs** from guaranteeing instant synchronization with the database. To handle source mutations, systems also need **post-commit invalidation, version barriers, stale-repopulation guards, sufficiently fresh read sources, and event fan-out to all instances**. Tune TTLs, capacity/eviction, warm-up, single-flight, and stale fallbacks according to acceptable consistency; measure via **actual freshness, stale reads, Redis/origin QPS, p95/p99, and per-tier memory**—not hit rate alone.
