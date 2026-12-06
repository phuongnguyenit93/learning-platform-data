# Implementing L1 and L2 Caches with Bounded Staleness

## 1. The Integration Problem: Fast Across Tiers Without Unbounded Staleness

In the **Integrated Practice** chapter of **DATA_CACHING**, this lesson implements a two-tier cache for a Spring Boot service: **per-JVM Caffeine L1** and **cross-JVM shared Redis L2**. The module's goal is reducing latency and data source load while controlling **correctness, freshness, and capacity**. Therefore, the implementation must answer one critical question: *for how long can a cached value be served, even when invalidation is delayed or lost?*

Suppose a service manages `ProductCard` across multiple tenants:

~~~http
GET /tenants/{tenant}/products/{id}/card
PATCH /tenants/{tenant}/products/{id}/price
~~~

Three Spring Boot instances (A, B, C) run concurrently. Each maintains its own Caffeine L1; all three share Redis L2 and PostgreSQL as the monotonically revisioned source of truth. A writer updates products and emits post-commit invalidation events.

~~~mermaid
flowchart TD
    C1["Client request"] --> AUTH["Authenticate / authorize"]
    AUTH --> A["JVM A"]
    AUTH --> B["JVM B"]
    AUTH --> C["JVM C"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    C --> L1C["Caffeine L1 C"]
    L1A --> R[("Redis L2 shared")]
    L1B --> R
    L1C --> R
    A --> DB[("PostgreSQL source")]
    B --> DB
    C --> DB
    DB --> O["Transactional outbox"]
    O --> W["Invalidation / generation worker"]
    W --> R
    W --> E["L1 invalidation event"]
    E --> L1A
    E --> L1B
    E --> L1C
~~~

L1 eliminates Redis round trips for repeated reads on the same JVM. L2 shares results across JVMs so instances avoid re-querying the source after cold starts. Two tiers also introduce two places capable of holding stale data, two expiration policies, and a coherence problem between local memory and Redis.

### 1.1. Desired Outcomes

After this lesson, you will be able to:

1. Write freshness contracts specifying fresh windows, stale grace, and hard stale deadlines.
2. Distinguish storage TTLs from business data age limits.
3. Design cache envelopes preserving source revisions and absolute timestamps across L1 and L2.
4. Read in order L1 → L2 → source without resetting data age on promotion.
5. Configure Caffeine L1, Redis L2, and Spring Cache/cache adapters.
6. Invalidate L1 across multiple JVMs using events, versions/generations, or bounded local TTLs.
7. Prevent stale-fill overwrites using revision/generation guards.
8. Define behaviors when Redis, the source, or event channels fail.
9. Bound stampedes, fallback concurrency, memory, and key cardinality.
10. Measure freshness violations, L1/L2 outcomes, source QPS, and API p95/p99.
11. Execute verifiable rollouts, rollbacks, and runbooks.
12. Complete a multi-JVM lab with explicit acceptance criteria.

### 1.2. Not All Data Shares the Same Freshness Contract

A public catalog page may tolerate several seconds of staleness. Access permissions, payment states, or checkout-final prices may demand authoritative checks on every request or failing closed if freshness cannot be verified. Cache settings must follow the **business semantics of the value**, not merely cache region names.

| Data Type | Stale Acceptable? | Recommended Read Strategy |
| --- | --- | --- |
| Public catalog images/metadata | Possibly, within published bounds | Fresh cache, stale-while-revalidate with hard deadline |
| Search suggestions | Possibly, usually short window | TTL + background refresh |
| Product page display price | Depends on contract | Short cache, revision/freshness gate |
| Final checkout price | Usually never stale | Authoritative validation before finalizing |
| Permissions/entitlements | Usually very strict | Recheck or fail closed per revocation SLO |
| Balances/inventory for commits | Per consistency contract | Stronger reads/conditional writes; never arbitrary stale |

These examples do not replace product rules. Agree on freshness and consistency with business owners before choosing TTLs.

## 2. Writing the Freshness Contract Before Configuring TTLs

### 2.1. Four Timestamps to Distinguish

Each cache entry should carry when the data was validated at the source plus two deadlines:

~~~text
sourceValidatedAt = instant authoritative source confirmed revision
freshUntil        = sourceValidatedAt + freshTTL
staleUntil        = freshUntil + staleGrace
now < freshUntil              -> FRESH
freshUntil <= now < staleUntil -> STALE_BUT_ALLOWED (if policy allows)
now >= staleUntil              -> EXPIRED / MUST NOT SERVE
~~~

`freshUntil` and `staleUntil` are **absolute instants**. When promoting an entry from Redis into Caffeine, never recompute `freshTTL` from promotion time; otherwise every tier hop extends data age. Redis/Caffeine TTLs are solely storage reclamation mechanisms. Whether a value may be served is decided by the envelope and contract.

### 2.2. Bounded Staleness Is More Than TTL

Suppose the cache validates revision 10 at `t0` with `freshTTL` 30s and `staleGrace` 10s. The DB commits revision 11 right after `t0`. Without invalidation, revision 10 may still be served up to nearly `t0 + 40s`. Thus the worst-case bound from an update occurring immediately after validation approximates:

\[
S_{\max} \leq T_{\text{fresh}} + T_{\text{stale-grace}} + L_{\text{source-visibility}}
\]

Here `L_source-visibility` is the maximum delay until updates become visible at whatever source the cache loader reads. This is a conservative bound when invalidation fails; successful event invalidations normally shrink actual staleness.

If loaders read a replica or search index with unbounded lag, TTL alone **cannot provide end-to-end bounded staleness**. You need an authoritative source, revisions/watermarks, or a measured, guaranteed propagation bound. Without a bound on source visibility lag, you cannot claim a firm staleness bound.

### 2.3. Common Consistency Contracts Defined

| Contract | Meaning | Cache Behavior |
| --- | --- | --- |
| Eventual consistency | May read older revisions for an unquantified window | TTL/eventual invalidation; publish freshness guidance |
| Bounded staleness | Never serves data older than a defined bound | Absolute stale deadline + source lag bound + invalidation |
| Read-your-writes | After caller writes, next read sees at least that revision | Pass `requiredRevision`/session watermark and reject lower entries |
| Monotonic reads | Caller never sees revisions go backward (e.g., 12 to 11) | Track revision watermark per session/request scope |
| Strong/linearizable read | Reads reflect committed writes per defined sync point | Authoritative/consistent read or matching protocol; HITs must pass version checks |

Never call a cache "strongly consistent" just because it uses Pub/Sub. Events can be lost, reordered, or missed by offline subscribers.

### 2.4. Writing a Testable Contract

Example for public `ProductCard`:

~~~text
Freshness contract:
  freshTTL             = 30 seconds
  staleGrace           = 10 seconds
  max source visibility lag = 2 seconds
  invalidation         = after-commit event, best effort
  hard rule            = never serve at/after staleUntil
  source revision      = monotonically increasing per product
  read-your-writes     = caller supplies requiredRevision after write
~~~

Under those assumptions, the conservative bound is roughly 42 seconds if an invalidation event is lost. If the business accepts at most 10 seconds of staleness, this configuration **fails**, even if most events arrive in milliseconds. You must reduce TTL/grace, make invalidation/visibility tighter, or read authoritatively.

### 2.5. Freshness Deadlines Must Never Reset on Errors

If Redis times out and the app falls back to L1, never overwrite `sourceValidatedAt` with now. If the source is unreachable, never mark a stale entry as freshly validated. Only a successful source validation with sufficient revision may advance validation timestamps.

### 2.6. Fresh, Stale, and Invalid Are Three Distinct States

- **Fresh:** entry age sits inside the fresh window with valid revision/scope.
- **Stale but allowed:** past `freshUntil`, before `staleUntil`, and policy permits serving during refresh.
- **Invalid/rejected:** past hard deadline, wrong tenant/policy, revision below `requiredRevision`, unreadable schema, or failed integrity check.

Never count `STALE_BUT_ALLOWED` under `FRESH` metrics. Never lump `INVALID` into `MISS` without recording why; scope mismatches and schema errors can signal incidents.

### 2.7. Bind Freshness Contracts to Routes and Data Classes

Multiple endpoints may share a cache region, yet not all tolerate the same staleness. If `ProductCard` serves both catalog browsing and checkout, separate policies/representations or pass an authorized freshness mode from callers. Never let sensitive endpoints inherit loose stale grace just by sharing a DTO.

## 3. Cache Envelope: Carrying Revisions and Deadlines Across Tiers

### 3.1. Values Need Metadata, Not Only Payloads

A two-tier entry can use an envelope:

~~~json
{
  "schemaVersion": 4,
  "tenantScope": "opaque-t17",
  "entityId": "product-42",
  "sourceRevision": 11,
  "generation": 83,
  "sourceValidatedAt": "2026-12-05T04:00:00Z",
  "freshUntil": "2026-12-05T04:00:30Z",
  "staleUntil": "2026-12-05T04:00:40Z",
  "payload": {
    "name": "Mechanical Keyboard",
    "displayPriceMinorUnits": 12900000,
    "currency": "VND"
  }
}
~~~

Illustrative data. `tenantScope` can be an opaque scope fingerprint rather than raw tenant IDs. `sourceRevision` requires reliable per-entity ordering; `generation` marks cache/query namespace epochs when used. Never store secrets/tokens in envelopes.

### 3.2. Immutable and Versioned Envelopes

Inside the JVM, use immutable records/value objects so L1 and L2 follow identical semantics. `schemaVersion` defines the codec contract. When schemas evolve, readers must know whether older versions remain readable; never silently return a default DTO on deserialization errors. Use versioned prefixes or planned dual-reader migrations.

~~~java
public record CacheEnvelope<T>(
    int schemaVersion,
    String tenantScope,
    String entityId,
    long sourceRevision,
    long generation,
    Instant sourceValidatedAt,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {}
~~~

Example omits imports and constructor checks. Disallow `freshUntil` before `sourceValidatedAt`, `staleUntil` before `freshUntil`, negative revisions, or invalid payloads. Use immutable payloads/defensive copies so callers cannot mutate L1 objects post-return.

### 3.3. Validate Envelopes Before Returning

A validator should check in order:

1. Non-null envelope and supported schema version.
2. Tenant/resource scope matches the authorized request.
3. Payload integrity/domain shape is valid.
4. `sourceRevision >= requiredRevision` when the caller supplies a read-your-writes watermark.
5. `generation` is not below the currently required generation/watermark.
6. `now < staleUntil`.
7. Classify `FRESH` vs. `STALE_BUT_ALLOWED` using `freshUntil`.

If scope/version fails, never serve even if Redis GET returned bytes. Caller authorization still runs before cache lookup.

### 3.4. Source Revisions Need Explicit Semantics

Revisions can be row versions, per-product monotonic sequences, event versions, or source commit positions. Wall-clock timestamps alone are often unreliable due to clock skew, coarse resolution, and concurrent writers. For integer revisions, never compare revisions across distinct entities. A global/index generation does not replace per-entity revisions.

### 3.5. Never Recompute Absolute Deadlines on Promotion

Suppose a Redis entry has `freshUntil = 12:00:30` and `staleUntil = 12:00:40`. JVM B reads it at `12:00:25`. L1 has at most 5s of fresh life and 15s until the hard deadline; never add another 30s fresh + 10s stale starting from `12:00:25`.

~~~text
L2 envelope:
  freshUntil = 12:00:30
  staleUntil = 12:00:40

Promoted into L1 at 12:00:25:
  remaining fresh = 5s
  remaining hard lifetime = 15s
  never reset either timestamp
~~~

### 3.6. L1 Local Expiration Is Only a Secondary Guard

Caffeine may evict early on capacity or expire per policy. Yet a 5-second L1 `expireAfterWrite` does not replace the freshness validator: during GC/app pauses or when promoting stale L2 entries, local TTL alone ignores source age. Always verify absolute `freshUntil`/`staleUntil` on every read.

### 3.7. Distinguish Freshness from Retention

A Redis key may remain stored past `freshUntil` to support stale-while-revalidate, yet that does not permit serving it unconditionally. Conversely, storage TTL may be shorter than `staleUntil` to save memory; once evicted/expired, the app reloads from the source. Physical TTL is a capacity decision; freshness deadlines are correctness decisions.

## 4. Designing the L1 → L2 → Source Read Flow

### 4.1. Freshness-Validated Read-Through Flow

~~~mermaid
flowchart TD
    REQ["Request"] --> AUTH["Authorize + build scoped key"]
    AUTH --> L1{"L1 Caffeine"}
    L1 -- "Fresh + valid" --> HIT1["Return L1"]
    L1 -- "Miss / stale / invalid" --> L2{"L2 Redis"}
    L2 -- "Fresh + valid" --> PROMOTE["Promote with original deadlines"]
    PROMOTE --> HIT2["Return L2 value"]
    L2 -- "Stale but allowed" --> STALE["Serve only if policy allows"]
    STALE --> REFRESH["Trigger bounded refresh"]
    L2 -- "Miss / expired / invalid" --> SRC["Load authoritative source"]
    SRC --> CHECK["Check revision and scope"]
    CHECK --> STORE["Guarded write to L2 then L1"]
    STORE --> RESP["Return response"]
    HIT1 --> RESP
    HIT2 --> RESP
    REFRESH --> RESP
~~~

### 4.2. Detailed Pseudocode

~~~text
read(key, requiredRevision):
    authorize request before this method

    l1 = localCache.getIfPresent(key)
    if l1 != null:
        result = validate(l1, requiredRevision)
        if result == FRESH:
            return l1.payload
        if result == STALE_BUT_ALLOWED:
            triggerSingleFlightRefresh(key)
            return l1.payload
        localCache.invalidate(key)

    l2 = redis.get(key)
    if l2 is available:
        result = validate(l2, requiredRevision)
        if result == FRESH:
            localCache.put(key, l2, ttl=min(L1_CAP, l2.freshUntil-now))
            return l2.payload
        if result == STALE_BUT_ALLOWED:
            if policy permits stale:
                promoteWithoutExtendingDeadlines(l2)
                triggerSingleFlightRefresh(key)
                return l2.payload

    value = loadFromSourceWithinDeadline(key, requiredRevision)
    validateSourceRevision(value, requiredRevision)
    envelope = createEnvelopeFromSourceValidation(value)
    guardedPutL2(key, envelope)
    localCache.put(key, envelope, ttl=min(L1_CAP, envelope.freshUntil-now))
    return value
~~~

Pseudocode intentionally omits exception mapping, metrics, and cancellation. `redis.get` separates `ERROR` from `MISS`; fallback policy dictates whether to query source or serve stale L1. If the source load fails to satisfy `requiredRevision`, never return a lower revision just to complete the request.

### 4.3. L2 vs. Source Ordering During Redis Errors

On Redis timeouts, valid L1 entries can still serve per contract. On L1 miss/invalid, fall back to the source only within global source budgets and request deadlines. Never treat every Redis error as a MISS letting hundreds of JVMs hammer the DB concurrently.

### 4.4. Check Deadlines on L2 HITs Before Promoting

Redis may still hold a key whose retention TTL hasn't expired even after `staleUntil` passed due to clock policy or lazy expiration. Validators reject and refuse promotion. Never equate `EXISTS`/`GET` success with freshness.

### 4.5. L1 HITs Must Never Skip `requiredRevision`

After writing revision 12, a caller's next read may carry `requiredRevision=12`. L1 holding revision 11 must be rejected even if general TTL remains. That enables read-your-writes when callers pass watermarks from write responses/sessions. Without watermarks, only the published eventual/bounded consistency holds.

### 4.6. Batch Reads and Multi-Key Requests

APIs fetching multiple products can batch L1 lookups, Redis MGETs/pipelines, and source loads. Validate scope/revision/deadline independently per entry. One stale item must not taint or validate an entire batch. Avoid sequential Redis calls for dozens of keys, yet cap batch sizes to prevent payload/latency spikes.

### 4.7. Avoid Cache Recursion and Fallback Loops

When L1 misses to L2 and L2 falls back to source, the source loader must never recursively call the cache facade. Keep `loadFromSource` cleanly separated. Never cache source errors as empty/null values that later look like fresh hits.

## 5. Configuring L1 Caffeine and L2 Redis

### 5.1. Assigning Roles to Each Tier

| Property | L1 Caffeine | L2 Redis |
| --- | --- | --- |
| Scope | Single JVM | Shared across JVMs |
| Latency | In-process | Network round trip |
| Stored data | Envelope/immutable DTO | Serialized envelope |
| Suggested physical TTL | Short, e.g., max 5 seconds | Up to stale deadline + cleanup margin |
| Capacity | JVM heap/weight | Redis maxmemory/eviction |
| Invalidation | Local events/epochs | Shared keys/generations/events |
| Failure modes | JVM restart/GC/eviction | Network, failover, OOM, outage |

Numbers are starting points for experiments. L1 is usually shorter than L2 to limit how long one JVM holds a private copy, though the freshness validator remains the final gate.

### 5.2. Caffeine L1 with Size/Weight and Local TTL

~~~java
Cache<String, CacheEnvelope<ProductCard>> l1 =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, CacheEnvelope<ProductCard> value) ->
            estimateWeightBytes(value))
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();
~~~

Needs imports and a payload/metadata weight estimator. Caffeine `maximumWeight` takes integer weights from the weigher as an estimated budget, not a hard heap byte cap. Profile retained heap and GC; Java object graphs exceed serialized byte sizes. `expireAfterWrite(5s)` bounds post-put residence, while every read still checks envelope absolute deadlines.

If L2 returns an entry that is stale yet within stale grace, L1 may retain it briefly to avoid repeated Redis calls; the validator still serves it only if route policy permits and `now < staleUntil`. Never reset `freshUntil` on L1 put.

### 5.3. Redis L2 with Retention TTL

A Redis cache can configure default retention TTL per region:

~~~java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(45))
        .disableCachingNullValues()
        .serializeKeysWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer()))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(envelopeSerializer));

RedisCacheManager redisCacheManager =
    RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(base)
        .build();
~~~

Omits imports, serializer bean, and version-specific wiring. The 45s TTL acts as **retention** for an envelope with 30s `freshTTL` and 10s `staleGrace`, plus a 5s cleanup margin. For multiple freshness classes, define separate cache configurations or custom per-entry TTL writers/adapters rather than sharing one broad TTL across everything.

### 5.4. Physical TTLs Must Align with Envelope Deadlines

| Milestone | Example | Role |
| --- | ---: | --- |
| Source validation | t0 | Origin of data age |
| Fresh deadline | t0 + 30 s | After this, stale only if policy allows |
| Hard stale deadline | t0 + 40 s | Never serve at or after this instant |
| Redis retention expiry | t0 + 45 s | Storage cleanup past hard deadline |
| Caffeine local TTL | Max 5 s from local put | Bounds in-JVM copies |

Redis retention must outlast stale grace if policy uses it, yet **must never extend serving eligibility past the hard deadline**. Key presence in storage does not equal validity.

### 5.5. A Single CacheManager Does Not Create Two Tiers

Spring `CacheManager` typically abstracts a single cache tier/region. Picking `CaffeineCacheManager` or `RedisCacheManager` does not automatically establish L1/L2 coherence. Two options exist:

- Build an explicit `CacheFacade`/repository adapter coordinating L1, L2, validators, and source.
- Implement a composite `Cache` or decorator so Spring Cache invokes a two-tier facade.

With per-entry freshness deadlines, stale-while-revalidate, revision guards, and error fallbacks, an explicit facade is usually easier to understand and test than a bare `@Cacheable` annotation.

### 5.6. Keep Serialization Semantics Identical Across Both Tiers

L1 may store Java records while L2 stores serialized envelopes. Both must preserve the exact same schema version, tenant scope, revision, generation, and deadlines. Golden serialization tests must verify JVM A writes cleanly for JVM B. Never drop metadata in L1 while keeping it in L2; promotions/demotions lose age accuracy.

### 5.7. Namespace and Keys

~~~text
product-card:v4:{tenant-scope}:{product-id}
product-card-generation:v4:{tenant-scope}:{product-id}
~~~

Use the tenant scope resolved by authorization. If raw tenant/resource IDs are sensitive, use opaque identifiers/fingerprints per your threat model. Prefix schema versions for rolling upgrades. Never put request IDs or timestamps in keys, which turn every request into a fresh entry.

### 5.8. Illustrative Spring Cache Facade

~~~java
public interface ProductCardCache {
    CacheReadResult<ProductCard> read(
        ProductKey key,
        long requiredRevision,
        FreshnessPolicy policy);

    void putAfterSourceValidation(
        ProductKey key,
        CacheEnvelope<ProductCard> envelope);

    void invalidate(
        ProductKey key,
        long newRevision,
        long newGeneration);
}
~~~

Interface illustrating an explicit cache facade; `CacheReadResult` can distinguish `L1_HIT`, `L2_HIT`, `STALE_ALLOWED`, `MISS`, `INVALID`, and `ERROR`. If wrapped behind Spring `Cache`, never let the adapter return raw bytes before freshness/scope validation finishes.

### 5.9. When Is `@Cacheable` Appropriate?

`@Cacheable` fits simple function caches where keys, TTLs, and the provider fully express semantics. For two tiers carrying absolute deadlines, revision watermarks, per-caller stale rules, invalidation fan-out, and fallback budgets, use an explicit service/facade or custom `Cache` adapter. Crucially, execute authorization before proxy invocation since HITs skip the method body.

## 6. Write Path and Cross-JVM Invalidation

### 6.1. Cache-Aside with Post-Commit Invalidation

Writers should commit DB updates and outbox events in one transaction:

~~~mermaid
sequenceDiagram
    participant API as Writer
    participant DB as PostgreSQL
    participant O as Outbox worker
    participant R as Redis L2
    participant A as JVM A L1
    participant B as JVM B L1
    API->>DB: Update Product42 revision 12
    API->>DB: Insert ProductChanged event
    API->>DB: COMMIT
    O->>DB: Read committed event
    O->>R: Advance generation / invalidate L2
    O->>A: Publish local invalidation
    O->>B: Publish local invalidation
    A->>A: Evict matching L1 key
    B->>B: Evict matching L1 key
~~~

DB commit is the confirmation point. Never evict before commit where a concurrent reader can MISS, read the old revision, and write it back. Outbox persists invalidation intent atomically; workers must be idempotent for redeliveries.

### 6.2. Distinguish Produced, Consumed, and Applied Events

Track distinct stages:

- `outbox_created`: transaction wrote the event.
- `event_published`: worker emitted the event.
- `l2_generation_advanced`: Redis recorded the new revision/generation.
- `l1_invalidation_received`: a JVM received the event.
- `l1_evicted`: local entry actually removed.
- `index_visible`: if a search/index layer participates, the update became visible there.

Enqueuing an event does not mean every JVM invalidated. Monitor per-stage lag and alert when approaching the freshness budget.

### 6.3. Redis Pub/Sub and Event Delivery

Redis Pub/Sub delivers fast notifications, yet offline subscribers miss history. Use it as an invalidation hint backed by TTL/revision safety nets; if replay is needed, consider Redis Streams or a durable event broker. Remember Redis Streams consumer groups split messages within a group; when every JVM needs every invalidation, design per-JVM broadcast topology rather than assuming one group broadcasts to all consumers.

### 6.4. Version/Generation as a Stale-Fill Guard

Classic race:

~~~text
A reads cache MISS.
A loads source revision 11, then pauses.
B commits revision 12.
B advances generation to 84 and invalidates.
A resumes and tries to SET revision 11.
~~~

An unconditional SET lets revision 11 resurrect after invalidation. Use guarded writes: accept envelopes only if revision/generation satisfies the current watermark. Implement atomically via Redis Lua/CAS or suitable compare-and-set; reading generation and writing separately still races in between.

### 6.5. Generation Does Not Replace Entity Revision

`generation=84` can track cache/index epochs while `sourceRevision=12` tracks Product42's version. They serve distinct purposes. Updating one product advances its entity revision without bumping the entire catalog generation; changing analyzers/schemas/rankings bumps generation/schema namespaces even when product rows stay untouched.

### 6.6. L1 Invalidation Needs a Recovery Path

When JVM A goes offline or disconnects, it misses events. On reconnect:

- Never assume existing local entries remain valid.
- Clear L1 for affected cache regions/namespaces.
- Or reconcile local revision watermarks against shared generation.
- Or enforce very short local max TTLs as an additional bound.
- Log event gaps/reconnects and never serve entries past stale deadlines.

Periodic reconciliation or clear-on-reconnect is often simpler than intricate protocols, depending on QPS and L1 size. When relying on local TTL as a safety bound, factor it into the staleness contract.

### 6.7. Avoid Reading Shared Generation from Redis on Every L1 HIT Unless Needed

If every L1 HIT runs a Redis GET for generation, requests still pay a remote round trip, eroding L1 gains. Cache generations locally for short windows, rely on invalidation events, or enforce source/revision checks on strict routes—balancing freshness bounds against latency. For critical permissions/prices, remote/authoritative checks may be mandatory.

### 6.8. Entity vs. Query Cache Invalidation

Evicting Product42's entity key does not clear list/search caches containing Product42. When caching collections/queries, mutations shift membership, order, and counts. Use generation namespaces or dependency-aware invalidation for collection caches; never treat entity invalidation as proof derived views are fresh.

## 7. Preventing Stampedes and Bounding Source Load

### 7.1. Single-Flight Within One JVM

When a hot key expires, many threads MISS simultaneously. Caffeine's loading API or per-key in-flight futures coalesce loaders within one process:

~~~java
ProductCard value = loadingCache.get(key, this::loadFromSource);
~~~

This is single-flight within **one JVM**. A, B, and C can still run one loader each if all three MISS L1/L2 together. Freshness/revision guards live inside loaders, and exceptions must never become empty values.

### 7.2. Per-Key Coalescing vs. Global Bulkheads

~~~text
Per-key single-flight:
  key Product42 -> one loader in JVM A

Global source bulkhead:
  all keys across A/B/C -> max N concurrent source loads
~~~

Single-flight cuts duplicate same-key loads; bulkheads cap total concurrency across distinct cold keys. Use both when source capacity is limited. Pair with per-tenant/source rate limiters, bounded queues, and fast overload rejections.

### 7.3. Distributed Locks Are Optional, Not Default

Redis leases can curb cross-JVM duplicates on hot keys, yet require unique owner tokens, atomic acquisition, lease TTLs, bounded loader deadlines, owner-checked release, and fencing/generation guards in case slow loaders outlive leases. Waiters need timeouts/backoff/jitter. Never claim exactly-once source loads across all crashes/failovers; correctness comes from guarded writes, not trusting lock liveness.

### 7.4. Bounded Stale-While-Revalidate

During stale grace, requests can receive stale values if route policy allows while a background refresh runs. Refresh triggers must coalesce per key and run on bounded-queue/bounded-concurrency executors. Never spawn a new background task per stale request—that turns stale traffic into a refresh stampede.

If refresh fails, keep `staleUntil` fixed; never add extra stale grace on retries. Retries use backoff/jitter, deadlines, and circuit breakers; failures must never stretch data age indefinitely.

### 7.5. Synchronized Expirations and Cache Admission

Per-key coalescing does not stop thousands of keys expiring together. Use TTL jitter inside freshness bounds, concurrency-budgeted prewarm, source rate limiters, and cache admission. Bypass one-off/low-value keys, deep offsets, or oversized payloads lacking reuse. Bypassed traffic must still respect authorization/freshness semantics and source bulkheads.

### 7.6. Fallbacks Must Not Amplify Outages

During a Redis outage, multiple JVMs falling back straight to PostgreSQL can cause cascading failure. Fallbacks require source budgets, circuit breakers, request deadlines, bounded retries, and load shedding. Without a distributed limiter, size per-JVM quotas so total capacity at max replicas stays safe.

## 8. Failure Modes and Stale Serving Policies

### 8.1. Failure Matrix by Tier

| Failure | Preferred Behavior | What Never to Do |
| --- | --- | --- |
| L1 miss/eviction | Query L2 | Never treat as source outage |
| Redis timeout, L1 fresh | Serve L1 if contract allows | Never query DB unboundedly |
| Redis timeout, L1 stale-allowed | Serve stale only if route permits and before hard deadline | Never reset stale deadline |
| Redis timeout, L1 miss, source healthy | Fall back with bulkhead/deadline | Never bypass limiters |
| Both Redis and source failing | Fail closed or stale within contract | Never serve past `staleUntil` |
| Decode/schema mismatch | Reject/quarantine/migrate namespace | Never return default/corrupt DTOs |
| Invalidation subscriber offline | Local TTL/reconciliation/clear on reconnect | Never assume events arrived |
| Outbox worker lagging | Monitor lag, enforce freshness gates | Never mark invalidation done at enqueue |
| Redis failover/generation lost | Reconcile watermark with durable source | Never trust regressed generations |

### 8.2. Redis Timeout Does Not Equal MISS

Separate `HIT`, `MISS`, `INVALID`, and `IO_ERROR`. Timeouts can happen before or after server execution; for writes, outcomes may be ambiguous. Never blindly retry unguarded/non-idempotent SET/DELs. For GETs, fall back per policy while counting `cache_io_error` separately.

### 8.3. When the Source Is Also Unavailable

If an entry remains in stale grace for a stale-tolerant data class, serve it tagged `stale_allowed` with alerts. Once past the hard deadline or for critical data, fail closed/503 per API contract. Never serve stale indefinitely to fake high availability.

### 8.4. Clock Skew and Absolute Deadlines

JVMs use wall clocks to evaluate absolute deadlines. Slow clocks risk serving past hard deadlines; fast clocks expire early. For meaningful bounded staleness, synchronize clocks, monitor offsets, bound max skew, and subtract safety margins from `staleUntil` when hard bounds require it. Standardize on UTC instants/precision; `System.nanoTime()` measures elapsed time within one process only and cannot serve as a shared cross-JVM timestamp.

Without bounded clock skew, you cannot guarantee cluster-wide absolute-time deadlines.

### 8.5. Redis Failover and Generation Rollbacks

Redis replication/failover can drop recent writes depending on topology/durability. If generation watermarks live solely in Redis, failover can roll them backward. For critical invalidation, anchor revisions/outboxes in durable sources and reconcile; whenever generations cannot be verified, clear L1 or fail closed on strict routes.

### 8.6. Corrupt Entries and Serializer Migrations

If JVM v4 cannot parse schema v3 values, record `decode_error` and never return default objects. Support dual-reads during migration windows or bump prefixes to avoid cross-version collisions. Never let nodes purge the entire namespace in a loop on schema mismatches—that causes purge loops and cold-cache storms.

### 8.7. Cache Write Failure After Source Success

If the source returns a fresh revision yet Redis SET times out, requests can return the authoritative result per policy; instrument the cache write failure and guard L1 promotion with generation checks. If cache population is mandatory to the consistency protocol, do not succeed until the protocol finishes. Define explicitly whether cache population is best-effort or mandatory.

### 8.8. Never Serve Stale Over Revoked Permissions

Catalog stale grace must never extend automatically to authorization/entitlements. Authorize authoritatively before cache HITs or enforce policy epochs with proven revocation bounds. When permissions cannot be verified on immediate-revoke routes, fail closed rather than using stale cached permissions.

## 9. Observability: Proving Freshness and Two-Tier Effectiveness

### 9.1. Distinguishing Lookup Outcomes

| Outcome | Meaning | Counts as Usable HIT? |
| --- | --- | --- |
| `L1_HIT_FRESH` | L1 value valid and fresh | Yes |
| `L2_HIT_FRESH` | L2 value valid and fresh | Yes |
| `HIT_STALE_ALLOWED` | Stale within grace, permitted by policy | Track separately |
| `MISS` | Key absent/expired | No |
| `STALE_REJECTED` | Exceeded hard deadline or policy | No |
| `REVISION_REJECTED` | Below `requiredRevision`/watermark | No |
| `SCOPE_MISMATCH` | Tenant/authorization scope mismatch | No; alert |
| `DECODE_ERROR` | Codec/schema/value failure | No |
| `IO_ERROR` | Redis/network/auth error | No |
| `SOURCE_FALLBACK` | Bypassed cache to load source | No |

Never fold `IO_ERROR`/`DECODE_ERROR` into `MISS` or `stale-allowed` into fresh hits. Always state denominators and tiers on hit rates.

### 9.2. Minimum Metric Set

~~~text
cache_lookup_total{cache,tier,outcome}
cache_lookup_duration_seconds{cache,tier,outcome}
cache_entry_age_seconds{cache,tier}
cache_stale_served_total{cache,route}
cache_stale_rejected_total{cache,reason}
cache_revision_rejected_total{cache}
cache_invalidation_lag_seconds{cache,stage}
cache_invalidation_event_total{cache,outcome}
cache_l1_entries{cache,instance}
cache_l1_evictions_total{cache,instance}
cache_l2_memory_bytes{cache}
cache_l2_evictions_total{cache}
cache_refresh_inflight{cache}
cache_refresh_waiters{cache}
source_load_total{source,outcome}
source_load_duration_seconds{source}
source_load_inflight{source}
source_fallback_rejected_total{source,reason}
api_request_duration_seconds{route,status}
~~~

Suggested metric names, not fixed Spring Boot/Micrometer exports. Labels must remain small controlled sets such as cache region, tier, outcome, route template, and reason enum. Never attach raw keys, product IDs, tenant IDs, user IDs, queries, or tokens as labels.
When exporting to Prometheus, enforce label allowlists and latency-SLO-aligned histogram buckets; avoid per-key or per-request cardinality labels.

### 9.3. Measure Real Served Entry Age

~~~text
entry_age = now - sourceValidatedAt
~~~

Break down `FRESH` vs. `STALE_ALLOWED` by route/data class. This is far more direct than inspecting remaining Redis TTL. A key with 20s TTL left may already violate its freshness deadline when storage TTLs and source validation timestamps diverge.

### 9.4. Measure Invalidation Lag by Stage

Track elapsed time from DB commit/outbox creation through worker consumption, L2 generation advance, each JVM receiving invalidation, and L1 eviction/watermark update.

Track p95/p99 and max lag, not just averages. With best-effort Pub/Sub, log subscriber disconnects/reconnects and event gaps; whenever delivery to every node cannot be verified, local TTLs/revision checks must maintain safety.

### 9.5. L1 and L2 Hit Ratios Have Distinct Denominators

~~~text
L1 hit rate:
  L1_HIT_FRESH / L1_LOOKUPS

L2 hit rate:
  L2_HIT_FRESH / L2_LOOKUPS
  (L2_LOOKUPS counts only requests that missed L1 and queried Redis)

End-to-end usable cache avoidance:
  requests served from L1/L2 without calling source
  / eligible requests
~~~

Never add L1 and L2 hit rates. L2's denominator is conditional. When a request reads multiple keys, separate lookup-level ratios from request-level source avoidance.

### 9.6. API Latency and Source Load Are the Ultimate Outcome

Dashboards must show API p50/p95/p99/p99.9 by route/status, L1/L2 lookup latency, Redis connection wait/RTT, source load latency/QPS, queue/pool pending, errors/timeouts, response sizes, and stale served counts. Compare identical traffic mixes before and after enabling L1; higher hit ratios without lower API p99 may simply move bottlenecks to decoding, GC, or another dependency.

### 9.7. Trace Waterfalls Pinpoint Critical Paths

~~~text
HTTP SERVER GET /products/42/card
  ├─ authorization.check
  ├─ cache.l1.lookup [hit/miss]
  ├─ cache.l2.lookup [hit/miss/error]
  │    └─ redis.command
  ├─ source.load [only on miss/fallback]
  │    └─ jdbc.query
  ├─ cache.populate
  └─ response.serialize
~~~

Instrument cache lookups at the facade/interceptor, not only inside `@Cacheable` method bodies that skip on HITs. Metrics count every event; sampled traces diagnose slow paths. Never extrapolate system-wide p99 from a handful of traces.

### 9.8. Freshness Violations Are Correctness Metrics

Track responses rejected for hard deadlines, revisions below `requiredRevision`, L1 generations behind watermarks, event lag exceeding freshness budgets, and scope/schema mismatches separately. Rejecting stale responses preserves safety yet still affects latency/availability; monitor both. Serving stale past bounds is a correctness violation and must never count as a cache success.

### 9.9. Alert on Contracts, Not Hit Ratio Alone

Alert when API good-event SLO/error-budget burn worsens, stale violations occur, invalidation lag breaches bounds, source in-flight nears capacity, Redis IO errors spike, or L1 heap/GC exceeds budget. A dip in hit ratio may merely reflect a cold deploy or traffic shift; evaluate alongside API latency and source load.

## 10. Capacity, Eviction, and TTL Budgets

### 10.1. Estimate Memory per Tier

Initial estimate:

\[
M_{\text{L1 per JVM}} \approx N_{\text{entries}} \times
(\text{payload bytes} + \text{object overhead})
\]

\[
M_{\text{L1 cluster}} \approx M_{\text{L1 per JVM}} \times
N_{\text{JVMs}}
\]

L1 duplicates values per instance; scaling from 3 to 12 JVMs roughly quadruples aggregate L1 cache heap for identical working sets. Redis L2 holds one shared copy (plus replication/fragmentation/metadata per topology).

Illustrative example: 20,000 entries × (2 KiB payload + 0.5 KiB overhead) ≈ 48.8 MiB estimated per L1. Three JVMs hold ~146.5 MiB total L1 before runtime/GC overhead. These are estimates, not measurements; verify with heap histograms/JOL/profiling and Redis memory metrics.

### 10.2. Caffeine `maximumSize`/`maximumWeight`

`maximumSize` caps entry counts per policy; `maximumWeight` caps total estimated weight from the weigher. Weights approximate rather than measure full object graphs. Account for payload, nested collections, and metadata; update estimates when values change (preferably cache immutable envelopes). Monitor eviction rates, post-eviction hit rates, and JVM retained heap.

### 10.3. Redis `maxmemory` and Eviction Policies

Redis offers policies like `allkeys-lru`/`allkeys-lfu` or `volatile-*` depending on workloads. Choose based on whether Redis holds non-cache keys, TTL coverage, and hot-set retention goals. `noeviction` fails writes when `maxmemory` is reached—test that failure path rather than discovering it in production.

Never share a cache Redis instance with critical non-cache data without clear memory/eviction ownership. Measure `used_memory`, fragmentation, `evicted_keys`, `expired_keys`, keyspace hits/misses, and write errors.

### 10.4. Eviction Differs from Expiration

- **Expiration:** key hits its policy TTL.
- **Eviction:** key is removed due to capacity/memory pressure.
- **Invalidation:** key is removed due to source/policy updates.
- **Rejection:** value exists yet fails validator checks.

Metrics must separate these causes. Eviction does not imply stale data; expiration does not imply source changes. Rising evictions drive source load upward even with long TTLs.

### 10.5. Fresh TTL, Stale Grace, and Storage TTL

Example:

| Policy | Duration |
| --- | ---: |
| Fresh window | 30 s |
| Stale grace (public catalog only) | 10 s |
| Hard serve deadline | 40 s from source validation |
| Redis retention TTL | 45 s |
| L1 local residence cap | 5 s from put |

The L1 residence cap never overrides absolute deadlines. A 45s Redis retention keeps envelopes alive through stale grace and cleanup margin; validators still forbid serving after 40s. Separate freshness classes need separate TTLs/cache regions or per-entry expiry.

### 10.6. TTL Jitter Must Stay Inside the Contract

Jitter staggers expirations (e.g., randomizing fresh TTL around a target). Yet when the contract caps fresh age at 30s, jitter may only shorten or fluctuate inside that bound—never extend past it. `staleUntil` must also anchor to `sourceValidatedAt` and never reset across failed refreshes.

### 10.7. Do Not Cache Oversized Payloads by Default

Cache compact immutable projections instead of full entity graphs. Measure serialized bytes p50/p95/p99, compression CPU, Redis network egress, decode allocations, and L1 object overhead. A 5 MiB cached value can make a HIT costlier than a small source query; cap entry sizes/admission and split payloads by access pattern.

### 10.8. Capacity Headroom and Scale-Out

Size capacity for peak entries, replica counts, rolling deployment overlaps, warmups, stale grace retention, and failovers. Scaling out adds cold L1s that spike Redis QPS; scaling in drops L1 working sets. Keep headroom for cache warmups and source budgets rather than sizing solely for steady-state averages.

## 11. Rollout, Schema Migration, and Production Operations

### 11.1. Reader/Writer Compatibility Before Changing Namespaces

When envelope schemas change from v3 to v4, old and new JVMs coexist during rolling deployments. Pick an explicit strategy:

- **Versioned namespace:** v4 reads/writes a new prefix; v3 keeps the old prefix until drained.
- **Dual reader:** v4 reads both v3 and v4 while writing only v4 during migration.
- **Expand/contract:** deploy compatible readers first, enable the new writer format second, then retire old readers.

Never let v3 read v4 values blindly or delete all v4 keys on deserialization errors. Version prefixes prevent collisions at the cost of a cold namespace and temporary memory overlap.

### 11.2. Suggested Rollout Order

~~~text
1. Deploy code that can read old/new envelope safely.
2. Verify Redis serializer and key schema compatibility.
3. Enable generation/invalidation consumer and observe lag.
4. Enable L2 read/write for a small canary.
5. Enable L1 with short local residence cap.
6. Compare source QPS, API p99, freshness and memory.
7. Increase traffic gradually.
8. Retire old namespace after retention/rollback window.
~~~

Exact sequencing depends on your deployment system. Never enable L1 fleet-wide before verifying invalidation/reconnect behavior and hard stale-deadline enforcement.

### 11.3. Cold-Start and Warmup Budgets

New instances start with cold L1. If L2 is already warm, cold starts raise Redis GETs first rather than source QPS directly. If the Redis namespace is also new, source QPS jumps sharply. Prewarm only known hot keys/query classes under strict concurrency/rate limits and deadlines; never scan the full keyspace.

Measure cold-start p95/p99, Redis GET/s, source calls/s, warmup duration, and peak memory. Autoscalers must not spin up enough replicas to push source warmup over capacity.

### 11.4. Rollbacks Must Remain Freshness-Compatible

If rolling back to v3, v3 must never misparse v4 data. Keep the old namespace through the rollback window if needed, or clear/bypass caches and read the source within budget. Never roll back serializers by writing v3 values into the exact prefix v4 still reads.

### 11.5. Feature Flags and Staged Enablement

Separate flags can toggle L2, L1, stale grace, and event invalidation independently. Each flag needs an owner, safe default, rollout scope, metrics, and rollback procedure. Never turn stale grace on globally for all data classes just because one public route allows it.

### 11.6. Pre-Production Operational Checklist

- Freshness contract and source visibility lag signed off by owners.
- Hard stale deadlines enforced across every L1/L2/fallback read path.
- L1 invalidation event gaps/reconnects have recovery paths.
- Stale-fill guards tested for races.
- Redis memory/eviction/timeout/failover alerts configured.
- Source fallbacks enforce bulkheads, deadlines, and tested rejections.
- Serializer/key schemas remain compatible across rolling deploys.
- Logs/metrics free of PII/raw keys/tokens.
- Runbooks, rollback owner, and error-budget alerts ready.

## 12. Multi-Layer Testing Strategy

### 12.1. Unit Tests for Freshness Validators

Use injectable/fake clocks to verify boundaries:

| Timestamp | Expected Outcome |
| --- | --- |
| `now < freshUntil` | `FRESH` if scope/revision match |
| `now = freshUntil` | `STALE_BUT_ALLOWED` if grace > 0 |
| `freshUntil < now < staleUntil` | `STALE_BUT_ALLOWED` per policy |
| `now = staleUntil` | `REJECTED` |
| `sourceRevision < requiredRevision` | `REVISION_REJECTED` |
| `generation` below watermark | `INVALID/REJECTED` |
| Tenant scope mismatch | `SCOPE_MISMATCH` |

Verify inclusive/exclusive boundaries cleanly. Pick one consistent convention—for instance, fresh when `now.isBefore(freshUntil)` and stale only while `now.isBefore(staleUntil)`.

### 12.2. Unit Tests for Canonical Envelopes and Promotion

- L2→L1 promotion preserves original `sourceValidatedAt`/`freshUntil`/`staleUntil`.
- L1 TTL is capped by both local policy and remaining deadline.
- Failed refreshes leave `staleUntil` unchanged.
- Serializer round-trips preserve revisions/generations/timezones/precision.
- Unknown schemas fail explicitly.
- Mutating returned DTOs never alters cached values.

### 12.3. Real Redis Integration Tests

Use Testcontainers Redis or an isolated test instance to verify:

- Redis GET/SET, retention TTL, and serializers.
- L2 values written by JVM A read cleanly by JVM B.
- Storage TTL expiration and hard envelope deadline enforcement.
- Redis timeouts/OOM/write errors classified as `IO_ERROR`.
- Generation-guarded PUTs reject stale writers.
- Failover/restart scenarios when production topologies require them.

Never run fault injection against production or shared dev Redis instances.

### 12.4. Multi-JVM Tests Proving L1/L2 Coherence

Run at least two independent Spring Boot processes/containers:

~~~text
A: cold L1/L2 -> source load rev10 -> populate L2 and L1.
B: cold L1 -> L2 HIT rev10 -> promote to B L1.
B: second request -> local L1 HIT.
Writer: commit rev11, advance L2 generation, publish invalidation.
A/B: L1 entries invalidated or rejected by watermark.
A/B: next read cannot serve rev10 outside contract.
~~~

Use a shared source counter, barriers, and distinct instance IDs. Multi-threaded tests inside a single JVM never prove cross-process invalidation.

### 12.5. Deterministic Stale-Fill Race

~~~text
A begins source read and receives rev10.
Pause A before guarded cache PUT.
B commits rev11 and advances generation.
B invalidates L1/L2.
Release A.
Assert guarded PUT rejects rev10.
Assert A's final HTTP response also obeys freshness contract.
~~~

Asserting only Redis state misses the case where loader A still returns rev10 from memory. Assert both final HTTP responses and source revisions.

### 12.6. Event-Loss and Reconnect Tests

Disconnect JVM A's subscriber, commit rev11, publish the event, then reconnect A. Verify clear-on-reconnect or watermark reconciliation prevents A from serving rev10 past bounds. Test duplicate/out-of-order events; generations/revisions must stay monotonic and consumers idempotent.

### 12.7. Stampede and Source Budget Tests

- N concurrent requests for the same hot key across A/B/C.
- N distinct keys missing simultaneously.
- Loader leader crashing or lease expiring.
- Redis outage triggering simultaneous fallbacks.
- Slow/429/timing-out source.

Assert duplicate source loads/key, global peak in-flight, waiter duration, rejected fallbacks, and API p99. Never assume exactly-one source calls unless your protocol guarantees it; test the real contract.

### 12.8. Clock Skew and Boundary Tests

Unit tests use fake clocks for validators. Integration tests simulate clock skew if supported; otherwise test safety-margin math and offset alerts. Redis TTL uses the Redis server clock while Caffeine uses its ticker/clock; never expect advancing a fake JVM clock to expire Redis keys.

### 12.9. Load Tests Under Identical Workloads

Compare no-cache, Redis-only, and Caffeine+Redis using identical request mixes, source datasets, concurrencies, payload sizes, tenant distributions, and write rates. Report offered/completed QPS, API p50/p95/p99/p99.9, errors/timeouts, source QPS, Redis RTT/bytes, JVM heap/GC, memory/evictions, and stale violations.

### 12.10. Never Base Acceptance on Hit Rate Alone

Changes pass only when API SLOs/costs/source budgets improve or stay on target, zero stale violations occur, zero cross-tenant/permission leaks happen, L1/L2 invalidation recovers cleanly, and memory/GC/Redis capacity fit budgets. Hit rate is only a supporting metric.

## 13. Runbook: Slow API or Stale Data with L1/L2

### 13.1. Triggering Signals

Hypothetical scenario:

~~~text
Alert: GET /products/{id}/card p99 > 300 ms.
Dashboard: L1 hit rate = 98%, L2 hit rate = 95%.
Users: some requests return old prices.
Redis: p50 normal, client p99 climbing.
Outbox: invalidation lag growing.
~~~

Never assume the cache is healthy just because hit rates look high. Identify affected routes, tiers, revisions, and response deadlines.

### 13.2. Investigation Workflow

~~~mermaid
flowchart TD
    ALERT["API latency / freshness alert"] --> SCOPE["Identify route, JVM, tenant class, window"]
    SCOPE --> OUTCOME["Split L1/L2/source/error outcomes"]
    OUTCOME --> FRESH{"Revision and deadline valid?"}
    FRESH -- No --> CORRECT["Contain stale/scope violation"]
    FRESH -- Yes --> LATENCY["Pinpoint critical path via traces"]
    LATENCY --> L1["L1 heap/GC/lookup"]
    LATENCY --> L2["Redis pool/RTT/decode"]
    LATENCY --> SRC["Source QPS/queue/retries"]
    CORRECT --> RECOVER["Reconcile generation / clear affected L1"]
    L1 --> FIX["Canary mitigation"]
    L2 --> FIX
    SRC --> FIX
    RECOVER --> FIX
    FIX --> VERIFY["Verify API SLO, freshness, source budget"]
~~~

### 13.3. Step 1 — Verify Outcomes and Denominators

Check whether HIT metrics come from L1 or L2; which lookups form the denominator; whether stale-allowed, decode errors, and IO errors were misclassified; whether metric windows match the API alert; and whether requests read one or many keys. Compare instance/build versions and L1 warm/cold states.

### 13.4. Step 2 — Check Freshness Before Latency

For suspected stale responses, check the envelope's source revision vs. `requiredRevision`, `sourceValidatedAt`/`freshUntil`/`staleUntil`, the JVM's observed generation/watermark, outbox produced/consumed and L2 generation updates, L1 invalidation receipts/reconnect gaps, and source/index visibility lag.

If staleness breaches hard deadlines or scopes mismatch, treat as a correctness/security incident. Pause stale serving or clear affected namespaces per runbook instead of waiting for latency graphs to turn green.

### 13.5. Step 3 — Break Down Latency by Tier

Compare API p99 against L1 lookups, Redis connection wait/RTT, decode, source loads, and response serialization. Slow L1 HITs point to heap/GC/CPU; slow Redis HITs point to pools/network/payload bytes; slow MISSes point to source queries, queues, retries, and stampedes. Traces pinpoint critical paths; histograms quantify frequency.

### 13.6. Step 4 — Check Invalidation and Stale-Fill

Check generation monotonicity, worker retries/duplicates, disconnected subscribers, and whether reconnects clear/reconcile local caches. Reproduce races with barriers: pause an old loader before PUT, commit a new revision, invalidate, then release the loader. Verify neither guarded PUT nor final HTTP response regresses.

### 13.7. Step 5 — Containment During Redis or Source Failures

- Redis error, L1 fresh: serve L1 per contract.
- Redis error, L1 stale: serve stale only inside stale grace if route allows.
- Redis error, L1 miss: fall back to source through bulkheads/deadlines.
- Source also failing: fail closed or return valid in-grace stale; never cross `staleUntil`.
- Source budget exhausted: fail fast/503 per API contract rather than queueing unboundedly.

Never enable fleet-wide fallback without calculating aggregate quota across all JVMs.

### 13.8. Step 6 — Rollback-Safe Mitigations

Canary one change at a time: source limiters, prewarm rates, L1 clear/reconciliation, TTL jitter, cache bypass for rare query classes, or Redis pool tuning. Keep freshness checks and authorization active. Compare under identical offered load; roll back if correctness, source budget, memory, or SLOs worsen.

### 13.9. Incident Report

~~~text
Impact:
  routes, versions, time window, user/tenant classes
  API p99/5xx and freshness violations

Cache state:
  L1/L2 outcomes, entry age, source revision
  invalidation stage lag and generation watermark

Root cause:
  measured trace/metrics evidence

Mitigation:
  exact change, scope, rollback condition

Validation:
  API good-event SLO
  stale/scope violations
  source QPS/in-flight
  Redis memory/latency
  JVM heap/GC

Follow-up:
  deterministic regression and alert
~~~

Never put raw cache keys, tenant identifiers, tokens, or sensitive payloads into incident logs.

## 14. Integrated Practice: `ProductCard` Across Three JVMs

### 14.1. Sample Architecture and Freshness Contract

Run three Spring Boot JVMs (A/B/C), one shared Redis, and a PostgreSQL test source. Each JVM runs Caffeine L1. Source revisions increment per product. Use this sample contract:

~~~text
freshTTL                    = 30 seconds
staleGrace                  = 10 seconds
sourceVisibilityLagBound    = 2 seconds
Redis retention TTL         = 45 seconds
Caffeine residence cap      = 5 seconds
invalidation                = transactional outbox + L1 event
hard rule                   = never serve at/after staleUntil
read-your-writes            = requiredRevision supplied after write
~~~

With lost invalidation, the conservative bound is ~42 seconds from an update occurring right after source validation, assuming source visibility lag stays bounded within 2 seconds. This is a learning fixture; if the business needs 10 seconds, adjust contracts/configs and prove via tests.

### 14.2. Task A — Warm and Two-Tier Reuse

1. Set Product42 source revision to 10.
2. Call A first time: L1 MISS, L2 MISS, source load rev10, populate L2 and L1.
3. Call A second time: L1 `HIT_FRESH`, zero Redis/source calls.
4. Call B first time: L1 MISS, L2 `HIT_FRESH`, promote keeping original timestamps.
5. Call B second time: L1 `HIT_FRESH`.
6. Assert cluster-wide source counter incremented only per test contract.
7. Assert B did not reset `freshUntil`/`staleUntil` on promotion.

### 14.3. Task B — Verify Staleness Bounds

1. Read an envelope and inspect `sourceValidatedAt`/`freshUntil`/`staleUntil`.
2. Use a fake clock to verify `FRESH`, `STALE_BUT_ALLOWED`, and `REJECTED`.
3. Advance clock to exact `staleUntil`; value must be rejected.
4. Fail refresh multiple times; `staleUntil` stays unchanged.
5. Promote L2 to L1 near `freshUntil`; remaining freshness must be short.
6. Simulate slow node clocks within skew limits; safety margins must block serving past bounds.

### 14.4. Task C — Invalidation and Read-Your-Writes

1. Warm rev10 across A/B/C.
2. Writer commits rev11 with outbox event.
3. Worker advances generation and emits invalidation.
4. Assert L1 entries evict or reject via watermark.
5. Read with `requiredRevision=11`; no node may return rev10.
6. Issue eventual requests without watermarks; outcomes remain within contract.
7. Disconnect A's subscriber before rev12, commit/publish rev12, then reconnect A.
8. Assert A clears/reconciles and never serves rev11 past bounds.

### 14.5. Task D — Stale-Fill Race

1. A MISSes and reads source rev10.
2. Pause A after source read and before cache PUT.
3. B commits rev11 and advances generation.
4. B invalidates L1/L2.
5. Resume A.
6. Assert guarded PUT rejects rev10.
7. Assert A's final response does not return rev10 if contract forbids it.
8. Assert Redis/L1 suffer no regression.

### 14.6. Task E — Redis/Source Failures

Run isolated cases: Redis GET timeout while A holds fresh L1; Redis timeout while B holds only stale-allowed L1; Redis outage while C misses L1 and source is healthy; both Redis and source failing; Redis SET timeout after source success; Redis restart/failover losing recent generations; source replica returning below `requiredRevision`; incompatible v3/v4 codec schemas.

Assert accurate outcomes, bounded fallbacks, zero stale serves past hard deadlines, zero silent empty DTOs, and generation reconciliation.

### 14.7. Task F — Stampedes and Capacity

1. 100 concurrent requests for Product42 across A/B/C.
2. 100 cold requests for 100 distinct products.
3. One loader stalls past lease TTL.
4. Redis outage forces concurrent fallbacks.
5. Scale from 3 to 10 cold-L1 JVMs.
6. Vary payload sizes across p50/p95/p99 pushing Redis/Caffeine near capacity.

Measure duplicate source loads/key, global peak in-flight, queues/rejections, L1 heap/GC, Redis memory/evictions, and p99. Never assume per-key single-flight protects 100 distinct keys.

### 14.8. Task G — Measure No-Cache, Redis-Only, and Two-Tier

Keep request mix, source dataset, and concurrency constant:

| Metric | No Cache | Redis L2 | Caffeine L1 + Redis L2 |
| --- | --- | --- | --- |
| API p50/p95/p99/p99.9 | Measure | Measure | Measure |
| L1/L2 usable HIT | N/A | L2 | L1 + L2 |
| Source calls/s | Measure | Measure | Measure |
| Redis GET p95/p99/bytes | N/A | Measure | Measure |
| Caffeine heap/GC | N/A | N/A | Measure |
| Invalidation lag | Measure | Measure | Measure |
| Stale served/rejected | Measure | Measure | Measure |
| Memory/eviction | Measure | Measure | Measure |
| Errors/timeouts | Measure | Measure | Measure |
| Estimated total cost | Estimate | Estimate | Estimate |

Never invent numbers. Separate cold starts, steady states, expiry bursts, and recovery; never collapse everything into one average.

### 14.9. Acceptance Criteria

The lab passes only when L1/L2 share identical envelope semantics and preserve absolute deadlines; L2 promotion never stretches freshness/stale windows; authorization/scope and `requiredRevision` are checked before serving; L1 event loss has reconnect/reconciliation or local TTL bounds; stale-fill guards reject old loaders and final responses never regress; Redis/source failures obey bounded fallbacks and fail-closed rules; global source concurrency, Redis memory, and L1 heap/GC fit budgets; and API latency/SLO, source calls, and freshness are measured under identical workloads.

## 15. Self-Check Questions

- Why don't Redis and Caffeine TTLs automatically guarantee end-to-end bounded staleness?
- How does `freshUntil` differ from `staleUntil` and Redis retention TTL?
- Why must L2→L1 promotion never reset `sourceValidatedAt`?
- How does source replica lag affect staleness bounds?
- When is `requiredRevision` needed for read-your-writes?
- How can a lost Pub/Sub event leave L1 stale?
- Why does a transactional outbox persist intent without proving every JVM invalidated?
- Do Redis Streams consumer groups broadcast every event to every JVM?
- How does `generation` differ from `sourceRevision`?
- Why must guarded PUTs be atomic with generation checks?
- Does Caffeine single-flight coordinate across different JVMs?
- Is per-key coalescing enough to bound 100 distinct cold misses?
- When Redis times out, why must you never record `MISS`?
- During a source outage, until when may stale grace still be served?
- How can clock skew cause a node to serve past `staleUntil`?
- Why isn't `System.nanoTime()` a shared timestamp across JVMs?
- How can Redis failover roll generations backward?
- Why shouldn't schema mismatches trigger a namespace-wide purge?
- Is Caffeine `maximumWeight` a hard heap cap?
- How does L1 memory scale with replica count?
- How does eviction differ from expiration and invalidation?
- When is stale-while-revalidate disallowed?
- Why must authorization execute before cache HITs?
- Which metrics separate L1 HIT, L2 HIT, stale, and `IO_ERROR`?
- How do you prove API p99 improved rather than just hit rate rising?
- Which failure tests prove fallbacks won't trigger cascading failures?
- What acceptance criteria prove a two-tier cache achieves bounded staleness?

**Conclusion:** Implementing Caffeine L1 and Redis L2 with bounded staleness requires an explicit freshness contract, envelopes carrying source revisions alongside absolute deadlines, and read/write paths enforcing scope, generation, and `requiredRevision` before serving. L1 cuts network round trips; L2 shares data across JVMs; post-commit invalidation shrinks stale windows; TTLs and deadlines remain safety nets when events lag or drop. Never reset data age on promotion, never treat Redis timeouts as MISSes, never trust Pub/Sub for durable delivery, and never let fallbacks overrun source budgets. Only when **freshness violations, API p95/p99, source QPS, invalidation lag, Redis memory/latency, and JVM heap/GC** all stay inside contracts and budgets does a two-tier cache fulfill DATA_CACHING's promise of lower latency and source load with controlled correctness, freshness, and capacity.
