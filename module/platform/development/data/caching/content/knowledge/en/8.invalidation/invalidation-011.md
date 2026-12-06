# Combining Active Invalidation With a Fallback TTL

> **Module:** DATA_CACHING · **Chapter:** Invalidation

Cached systems often face two seemingly conflicting demands: **returning results fast** when data hasn't changed, yet **stopping serving old copies quickly** once the source updates. Relying solely on TTL allows old copies to linger for minutes after a database commit. Relying solely on cache-delete events means a dropped message, stopped consumer, or missed instance invalidation can leave stale data around indefinitely. Therefore, many systems combine **active/event-driven invalidation** with a **fallback TTL** (*time-to-live safety net*).

Core idea:

> **Committed mutation → proactively invalidate dependent caches. If notices fail to arrive or deletion hits an outage, a finite TTL ensures old entries eventually expire; however, TTL does not replace source correctness, access control, or race protection.**

This lesson belongs to **DATA_CACHING**, a module on designing caches to cut latency and origin load while controlling correctness, freshness, and capacity. We design this combination for cache-aside, distributed, and multi-tier caches; connect it to Caffeine, Redis, and Spring Cache; prevent cache stampedes on expiry; and validate effectiveness using operational metrics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the distinct roles of **active invalidation**, **TTL**, **eviction**, and **version/generation checks**.
2. Trace the timeline from DB commit until every cache layer stops serving old copies, including when notices are lost.
3. Choose fallback TTLs based on staleness budget, invalidation latency, hit ratio, origin load, and memory.
4. Design post-commit invalidation via Spring events or transactional outboxes with proper boundary awareness.
5. Identify races such as **stale fill after delete** and **old refreshes overwriting new versions**, along with mitigations.
6. Protect objects, queries, pages, collections, negative caches, and distinct Caffeine/Redis tiers.
7. Define tests and metrics proving the system is not only fast, but also complies with freshness requirements.

## 2. Why Combine Both Mechanisms?

Consider an entry:

~~~text
Key:    catalog:prod:product-public:v3:tenant=17:id=735
Value:  {id:735, name:"Mechanical Keyboard", price:1200000}
TTL:    10 minutes from load time
~~~

At 09:00, the entry is created from a source price of 1,200,000. At 09:02, the database commits 1,100,000. Three outcomes are possible:

| Design | What Can Happen | Consequence |
| --- | --- | --- |
| **TTL only** | Old entry remains usable until expiration or eviction | May serve old price for nearly 8 more minutes |
| **Invalidation only** | Timely events delete it; if a notice is lost and expiry is unset, the key lives forever | One delivery glitch can prolong staleness indefinitely |
| **Invalidation + fallback TTL** | Normally evicted promptly on mutation; if an event drops, entry expires automatically | Shrinks normal stale window and prevents unbounded retention |

Timeline example:

~~~text
09:00                  09:02        09:02:00.120          09:10
  |----------------------|----------------|-------------------|
  Cache loads A       DB commits B   Active evict        A's TTL
                          |             |
                          |<-- 120ms -->|  normal event delivery
                          |
                          +----------------------------> if evict missed:
                                                         A expires only via TTL
~~~

Under normal operation, invalidation keeps the stale window short. TTL is a **safety net for missed invalidations**, not a license to serve wrong data throughout that duration.

### 2.1. Limits That Must Be Stated Precisely

- `expire-after-write` TTL limits **entry age from cache load/write time**, not automatically the maximum seconds after DB commit before all requests see the new price.
- Once a key expires, the next source read must **actually see accurate data**. If the source is a lagging replica or faulty loader, stale copies get reloaded with a fresh TTL.
- If a loader read an old snapshot and `SET`s after invalidation, the newly written entry receives a fresh TTL even though its value is outdated. "10 minutes TTL remaining" cannot prove post-commit freshness.
- With `expire-after-access`, continuous reads extend lifetime indefinitely; never rely on it alone as a fixed post-write safety net.
- Eviction from memory pressure also causes misses, yet **occurs unpredictably**, so it is not a committable freshness guarantee.
- With serve-stale/SWR/SIE, the time stale data is **actually served** still depends on logical deadlines; never extend blindly past a hard cutoff.

## 3. Defining "Valid" Before Setting a TTL

To know when invalidation is required, document the cache entry's contract:

| Attribute | Example | Question |
| --- | --- | --- |
| Cache unit | `ProductPublicView` by ID | Caching object, query, page, or collection? |
| Scope | Tenant 17, locale `vi` | Which users may share the same value? |
| Schema | `product-public:v3` | Do readers understand the current value/serializer? |
| Source of truth | PostgreSQL primary or authoritative service | Who decides the latest value? |
| Dependencies | `product`, `promotion`, `config` tables | Which mutations alter the DTO? |
| Freshness | Can lag 5 seconds or must update immediately? | How much staleness does the business allow? |
| Fallback TTL | 2 minutes, `expire-after-write` | If events drop, how soon does the entry self-expire? |
| Invalidation | Evict by product ID after commit | Are there dependent queries/pages/counts? |
| Race protection | Source version or generation | Are late writes from old loaders rejected? |

**Validity is per request**, not just whether the key exists. A cache holding tenant A's data must never be returned to tenant B; an entry whose permissions were revoked cannot remain usable just because its TTL is long. For permissions or transactions needing strong consistency, TTL + async events may be **insufficient**; use source/version verification with fitting guarantees or skip caching that decision path.

### 3.1. Distinguishing Four Mechanisms

| Mechanism | Trigger | What It Solves | What It Does Not Solve |
| --- | --- | --- | --- |
| Active invalidation | Mutation/event/command | Stops using old copies early on change | Event loss/delay; loader races |
| TTL / expiration | Elapsed policy duration | Entries eventually expire without events | Instant change awareness; fresh source reads |
| Eviction | Cache memory limit | Keeps cache within capacity budget | Predictable freshness |
| Source version/generation | Authoritatively issued version | Prevents stale generations/regressions and aids group invalidation | Still requires proper version read/write and cross-instance sync |

## 4. Standard Flow: Source Write, Active Invalidation, TTL Safety Net

~~~mermaid
sequenceDiagram
    participant Client
    participant Command as Command service
    participant DB as Source DB
    participant Event as Outbox / broker
    participant Consumer as Invalidation consumer
    participant Cache as Redis/Caffeine
    Client->>Command: Update product 735
    Command->>DB: Transaction updates source + writes event intent
    DB-->>Command: Commit succeeds
    Command-->>Client: ACK per API contract
    Event-->>Consumer: ProductChanged(735, version=208)
    Consumer->>Cache: Evict key / bump generation
    Note over Cache: Surviving entries still carry fallback TTL
    Consumer-->>Event: ACK after processing per delivery mechanics
~~~

The diagram depicts **an outbox-based design**: event intent is persisted atomically with the source transaction and published to the broker after commit; arrows are simplified to highlight invalidation. There is no automatic atomic transaction spanning PostgreSQL and all Caffeine/Redis caches. Small applications may evict directly post-commit, provided they accept the crash-induced event-loss window.

### 4.1. Why Can Pre-Commit Eviction Be Wrong?

~~~text
t0: Transaction changing A -> B starts, not committed.
t1: Writer evicts A from cache.
t2: Reader misses cache, queries DB and still sees A.
t3: Reader writes A back to cache with a new TTL.
t4: Writer commits B.
=> Cache holds A after source already committed B.
~~~

With DB-backed cache-aside, invalidation should generally follow **successful commit**. If a transaction rolls back, do not treat it as an effective change. Yet post-commit invalidation **still does not eliminate all races**.

### 4.2. Post-Commit Eviction Can Still Refill Stale Data

~~~text
Reader R                           Writer W
---------------------------------- --------------------------------
GET cache: miss
Reads A from DB (old snapshot)
                                   Commits B
                                   DEL key
R resumes and SET key = A (TTL 120s)
Next request hits A
~~~

This is **stale fill after invalidation**. A 120-second TTL eventually expires A, yet callers can observe A far longer than a "post-commit reads must see B" expectation.

Solutions when freshness is tight:

1. **Generation-scoped keys:** loader starts under `g=19`, writer bumps `g=20` after commit; new requests read only `g=20`. An old loader writing `g=19` cannot poison the new key if all readers use the active generation.
2. **Source version + conditional put:** values carry source version; cache writes atomically compare versions/generations and reject stale overwrites.
3. **Per-key loader/writer coordination:** synchronization or fenced locks with timeouts and failure policies; distinguish single-JVM locks from cross-instance locks.
4. **Source verification reads:** when strong guarantees are required, verify cache hits against the source or bypass cache on critical paths.

Placing `@CacheEvict` or `DEL` on the write path alone never proves post-commit requests always see fresh data.

## 5. Choosing Fallback TTL Based on the Freshness Budget

Do not pick TTLs by gut feel ("short means accurate, long means fast"). Start from **business staleness tolerance** and workload traits:

| Data | Change Rate / Sensitivity | Illustrative Fallback TTL | Suggested Invalidation |
| --- | --- | --- | --- |
| Public catalog | Rare changes, moderate staleness tolerance | 5–15 minutes | Category events; TTL guards lost events |
| Product metadata | Moderate updates, fairly fresh display needed | 1–5 minutes | Post-commit object evict + dependent groups |
| Scheduled display prices | Time-bound effective windows | Short per budget; may still fall short | Timely invalidation + version/source check if needed |
| Multi-filter search results | Expensive queries, high key count | 30–120 seconds | Short TTL, group generation where feasible |
| Nonexistent-ID negative cache | Can be created anytime | Seconds to tens of seconds | Evict sentinel on create/restore |
| Access rights, account locks | Revocations require fast effect | Never rely on TTL as sole guarantee | Check permissions/source at matching consistency level |
| Checkout inventory | Demands transactional accuracy | Usually unfit as decision source | Authoritative transaction/source checks |

TTLs in this table are **design examples**, not fixed benchmarks. If a product allows at most 15 seconds staleness after commit yet your system does not control stale fills, replica lag, and L1 propagation, **never claim** "a 15s TTL satisfies the SLO."

### 5.1. Budgeting Freshness

Break down all delays:

~~~text
DB commit
   |-- outbox publisher lag
   |-- broker/consumer lag
   |-- Redis evict / generation bump
   |-- L1 invalidation propagation
   |-- in-flight request that read value before mutation
   |-- loader reading old snapshot then writing late
~~~

If the system accepts **eventual consistency**, you might set:

~~~text
Normal invalidation target:        < 1 second (example)
Fallback TTL (expire-after-write): 60 seconds (example)
Maximum observed stale age:        measured and alerted, not inferred from TTL alone
~~~

A 60-second TTL prevents entries whose events dropped from surviving forever relative to **the current cache write**. Real staleness bounds also depend on source loading, TTL renewals, L1/L2 routing, and request duration. For hard guarantees, add version validation or strongly consistent read paths.

### 5.2. Balancing Hit Ratio, Memory, and DB Load

Shortening TTLs typically raises misses, origin queries, and post-expiry contention. Lengthening TTLs keeps caches warm longer, yet lets dropped notifications linger longer. Therefore:

- Measure hit/miss and DB QPS before/after under the **same key distribution**.
- Compare memory-pressure eviction rates against expiration rates.
- Keep timeouts and loader concurrency limits so DBs are not saturated on mass expiry.
- Tune TTLs per **data unit/cache name**, not one uniform value across all caches.
- Account for tenant/locale/filter cardinality when projecting RAM.

### 5.3. TTL Jitter Does Not Replace Invalidation

If tens of thousands of keys are loaded simultaneously with the same 60-second TTL, they can expire together. Adding **bounded jitter** spreads expiry load across a business-accepted window. Jitter **must never exceed** hard freshness budgets and does not fix hundreds of concurrent misses on **one hot key**. For hot keys, use loader coordination, single-flight, concurrency caps, or controlled refreshes.

## 6. Invalidate Exactly What Changed

Suppose product 735 moves from category 42 to 43 and changes price. Evicting only `product:735` leaves other results stale:

~~~text
ProductChanged(tenant=17, id=735,
               category: 42 -> 43,
               price: 1200000 -> 1100000)
    |
    +-- product-view:735
    +-- category-page:42:*   (remove old member)
    +-- category-page:43:*   (add new member)
    +-- category-counts:42 / :43
    +-- search price filters / sorts
    +-- featured/discount lists if price- or category-dependent
~~~

A change creating **a new member** for a query breaks that cached query even if the query previously **excluded that ID**. You cannot simply find query caches "currently holding product 735" and delete them.

| Cache Unit | Mutations Invalidating It | Typical Mechanism |
| --- | --- | --- |
| Per-ID Object DTO | DTO field changes, deletes, permission shifts | Single-key evict or versioned update |
| Filtered query result | Records start/stop matching filter | Dependent-group evict / generation or short TTL |
| Sorted page | Inserts/deletes/sort-key edits shift pages | Category/query generation, fallback TTL |
| Collection/top list | Membership and rankings change | Invalidate collection; controlled rebuild |
| Count/facet | Additions/removals/group changes | Invalidate affected counts/facets |
| Negative sentinel | Creating/restoring previously absent ID | Evict sentinel; short TTL |

To identify both **old and new groups**, mutation events need metadata like `oldCategoryId` and `newCategoryId`; having only `newCategoryId` misses the old group.

### 6.1. Limits of Overly Broad Invalidation

Wiping every catalog key when one product edits its description drives up misses and can overload the DB. Balance by separating projections and namespaces, evicting exact objects, bumping appropriate group generations, and keeping fallback TTLs on hard-to-enumerate keys. The goal is **deleting enough to be right**, not deleting as much as possible.

## 7. Generations and Versions Complement Invalidation + TTL

A category may have thousands of paged keys across many filters. Deleting all keys immediately upon membership edits takes time. You can use a **generation**:

~~~text
category:g:t17:c42             -> 19
category-page:v3:t17:c42:g19:p0:s20
category-page:v3:t17:c42:g19:p1:s20
~~~

After the database commits a mutation touching category 42, update generation to `20`. New readers reference `...:g20:...`. `g19` keys remain in Redis until TTL/eviction, yet are ignored if all read paths obey the generation rule.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant G as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Commit category change
    W->>G: Bump category generation 19 -> 20
    R->>G: Read active generation
    G-->>R: g20
    R->>C: GET category-page:g20:p0
    C-->>R: Miss
    R->>DB: Load page g20
    R->>C: SET page g20 with TTL
~~~

### 7.1. What Generations Solve and Do Not Solve

**Solves:** requests using the new generation skip `g19` pages; old loaders writing into `g19` keys cannot poison `g20` keys.

**Does not automatically solve:** lag between DB commit and generation bump; in-flight readers holding `g19` before the mutation can still return `g19`. If generation is cached locally too long or consumers miss events, readers keep using `g19`. Meeting freshness bounds requires measuring/controlling generation lag, generation reads, source versions, and consistent read paths.

### 7.2. Distinguishing Three Types of "Version"

| Version | Meaning | When to Increment |
| --- | --- | --- |
| `product-public:v3` | Key/value/serializer contract | Incompatible code/schema changes |
| `sourceVersion=208` | Product state at source | Committed source updates |
| `categoryGeneration=20` | Category cache-result generation | Dependent membership/sort/query changes |

Do not bump the schema version on every product price update. Never treat a cache generation as the official data version if it is merely a cache invalidation token.

## 8. Post-Commit, Event Delivery, Duplicates, and Lost Events

A durable pipeline accounts for the fact that database and cache **do not share a single transaction**.

### 8.1. Spring: Post-Commit Listener for Simple Cases

Spring example (application classes/imports and repositories assumed):

~~~java
public record ProductChanged(long tenantId, long productId) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void rename(long tenantId, long productId, String newName) {
        Product p = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        p.setName(newName);
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productPublicViewV3");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
    }
}
~~~

Idea: on transaction rollback, the `AFTER_COMMIT` listener does not run; on commit, it evicts the corresponding key. Still verify `@Cacheable` keys match `evict` keys identically; if values depend on locale/permission groups, evict those variants too. This snippet handles only the **object cache**, excluding query/page caches.

**Limitation:** Spring in-process events are not durable messages. The process can die **after DB commit before eviction**, Redis may be unavailable, and the listener touches only that instance's local Caffeine. Fallback TTLs expire old entries later without guaranteeing instant correctness. For higher reliability, consider a transactional outbox.

### 8.2. Transactional Outbox and Idempotent Consumption

~~~text
BEGIN DB TRANSACTION
  UPDATE product ... WHERE tenant_id = 17 AND id = 735
  INSERT INTO outbox(eventId, aggregateId, version, payload)
COMMIT

Outbox publisher:
  read committed event -> publish to broker -> retry on error

Consumer:
  receive ProductChanged(...) -> evict / bump generation
  record processing or compare sourceVersion if needed
  ACK per broker semantics
~~~

Advantage: publication intent commits alongside the source change, reducing lost events on restarts. Still:

- Events can lag or redeliver; consumers must be **idempotent**.
- With generations, **never blindly add 1 per event delivery** on redeliveries if double-bumping violates contract. Use processed-event markers or version-based updates.
- Outbox does not make DB and cache updates atomic; add retries, alerts, and recovery paths.
- Post-commit events do not guarantee every post-commit request sees the new version immediately: a stale window remains.

### 8.3. When Consumers Are Offline

Suppose the invalidation consumer is down for 3 minutes while object TTL is 60 seconds. Entries loaded **before** the outage self-expire while events wait. That is the safety net working. Yet if post-expiry readers load from a lagging read replica or unsynced downstream API, they recreate stale entries with fresh TTLs. Hence you must still monitor **load-source freshness** and multi-tier lag.

## 9. Combining Spring Cache With Provider TTLs

`@Cacheable` expresses application-tier cache-aside logic; actual TTLs are typically configured on `CacheManager`.

### 9.1. Per-Cache-Name Redis Configuration

Spring Data Redis example (illustrative; supply imports matching library version):

~~~java
@Bean
RedisCacheManagerBuilderCustomizer cacheTtls() {
    return builder -> builder.withCacheConfiguration(
        "productPublicViewV3",
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(2))
            .disableCachingNullValues()
    );
}
~~~

For methods annotated `@Cacheable(cacheNames = "productPublicViewV3", ...)`, entries carry a 2-minute TTL per active config. **Verify** serializers, cache-name prefixes, actual configuration, and how the provider sets TTLs; never assume a new JSON DTO stays compatible with an old cache schema. On updates, actively evict by key; if eviction drops, the key expires by TTL.

TTL here serves as **entry-age fallback**, not proof of 2-minute freshness after every mutation under races or stale sources.

### 9.2. Local Caffeine and `expire-after-write`

~~~java
Cache<String, ProductPublicView> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30))
    .maximumSize(10_000)
    .build();
~~~

For local L1:

- `expireAfterWrite` limits age since write; hot entries do not auto-extend on `get`.
- `maximumSize` caps memory; keys may be evicted before TTL.
- Each instance owns a separate cache; evicting API 1 does not evict API 2.
- If using TTLs on both L1 and L2, establish a unified age/expiry policy; shorter L1 TTLs shrink local stale windows while still requiring event/race handling and security controls.

### 9.3. Multi-Tenant Key Example

~~~java
@Cacheable(
    cacheNames = "productPublicViewV3",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductPublicView load(long tenantId, long productId) {
    return repository.findPublicView(tenantId, productId).orElse(null);
}
~~~

This assumes identical values for all authorized readers within one tenant. If DTOs vary by locale, price tier, or permission group, include those dimensions in keys or split representations. Proper key construction **never replaces authorization checks** on the request path. `unless = "#result == null"` skips caching nulls here; negative caching requires separate design.

## 10. Shared Redis and Caffeine L1: Both Tiers Need Safety Nets

~~~text
           +-- API 1 -> Caffeine L1 --+
Client ----+                         +--> Redis L2 --> DB
           +-- API 2 -> Caffeine L1 --+
~~~

Consider a timeline:

| Time | Redis L2 | API 1 Caffeine | API 2 Caffeine |
| --- | --- | --- | --- |
| Before mutation | `v7` | `v7` | `v7` |
| DB commits `v8` | `v7` | `v7` | `v7` |
| Redis evict succeeds | Miss | `v7` | `v7` |
| API 1 receives local event | Miss | Miss | `v7` |
| API 2 offline, misses event | Miss | Miss | `v7` until expiry unless resynced |

If L1 lacks a TTL or uses `expire-after-access`, API 2 can hold `v7` indefinitely. Multi-tier designs should include:

1. **Dedicated L1 TTL**, typically shorter than L2 lifetime per freshness budget; do not treat it as the sole guarantee.
2. **Broadcast invalidations** across instances, or shared generation/`sourceVersion` checks.
3. **Reconnect resync:** if events use non-durable pub/sub, offline instances miss notices; reload/bump generation or clear L1 on reconnect.
4. **Never promote stale L2 entries** into L1 looking newly loaded without tracking source version/`loadedAt`.
5. **Bound serve-stale windows:** if L1 uses SWR/SIE, preserve the hard logical cutoff rather than silently resetting TTL.

### 10.1. Redis Outage and Fallback

When Redis disconnects, you can bypass to DB or serve valid L1 per policy. Yet sending all traffic to DB simultaneously risks a *miss storm*. Configure Redis timeouts, circuit breakers, bulkheads/concurrency limits, and fallback SLOs. **Never** turn Redis failures into "not found" results, nor default to serving stale on permission paths.

### 10.2. Avoid Mass Key Deletion in Redis

Never use `FLUSHALL`/`FLUSHDB` to clear one cache group in shared environments. `KEYS pattern` on large keyspaces causes blocking; when cleanup is needed, use bounded `SCAN` + batched deletes, remembering `SCAN` is not a snapshot and may yield duplicates. For multi-variant page/query sets, generations usually avoid full scans during invalidation.

## 11. Negative Caching and Newly Created Records

Suppose `GET /products/9999` confirms the ID does not exist and writes a sentinel:

~~~text
Key:     product-public:v3:t17:id9999
Value:   NOT_FOUND
TTL:     15 seconds
~~~

At 09:00:05, an admin creates product 9999. Without evicting the sentinel after commit, requests keep returning 404 until expiry. **A 15-second TTL limits how long a missed negative entry lingers**, yet is insufficient if reads immediately after creation must see the item.

Distinguish:

- **Confirmed absent** from an authoritative source → eligible for negative caching with a dedicated TTL.
- **Source timeout/error** → never cache `NOT_FOUND`.
- **403 masked as 404** → never share as a global "does not exist" sentinel to authorized callers.
- **Lagging replica post-create** → 0 rows on a replica may not justify negative caching.
- **Old miss loader** → may `SET NOT_FOUND` after create commits/evicts; use versioning/generation or skip negative caching on strong read-after-write paths.

### 11.1. Never Reuse Positive-Cache TTLs for Negative Caches

Acceptable staleness for existing products can differ drastically from "does not exist." Some providers configure TTL per cache name; when a distinct negative TTL is needed, use a separate namespace or per-entry TTL APIs. Mixing sentinels into a positive cache without distinguishing null/miss creates logic bugs and awkward TTL management.

## 12. Invalidation Failures: How Should the System Respond?

Failure matrix:

| Incident | With Invalidation + TTL | What to Monitor / Handle |
| --- | --- | --- |
| Consumer temporarily offline | Old entries expire naturally | Consumer lag, replay, L1 resync |
| Redis evict timeout | Old key lingers up to TTL | Bounded evict retries, error logs, never swallow failures |
| Publisher crash after commit | Outbox retains intent if properly designed | Outbox backlog, publisher liveness |
| Duplicate event delivered | Idempotent consumer preserves state | Processed markers/`sourceVersion`/generations |
| Out-of-order events | No cache/generation regression | Monotonic `sourceVersion`, fencing |
| L1 misses pub/sub | Local TTL or resync caps duration | L1 age, reconnects, invalidation lag |
| Loader writes old value after evict | TTL cleans only after a window | Version checks/generations to block stale fill |
| Simultaneous TTL expiry | Many cold keys together | Jitter, single-flight, backpressure |
| Slow source replica | May re-cache outdated snapshot | Source version, lag, consistency-based routing |
| Premature memory eviction | Misses and extra origin load | Memory/eviction rates, downstream load |

When promising a specific freshness level, specify the **covered failure model**. Fallback TTL does not make every request instantly fresh if databases are down, all caches fail, or read paths load stale data.

### 12.1. Detection and Self-Healing Drift Mechanisms

Beyond events and TTLs, consider:

- **Version sampling:** sample cache hits and compare `sourceVersion` against the source to measure drift.
- **Periodic reconciliation:** scan groups or generations on schedule to catch missed events.
- **Outbox/queue replay:** reprocess un-ACKed events in order and idempotently.
- **Bounded refreshes:** warm hot keys after invalidation to curb miss spikes.

These mechanisms cost origin load. Pick sampling rates high enough to detect drift without erasing caching benefits.

## 13. Preventing Cache Stampedes After Invalidation or TTL Expiry

Suppose 1,000 requests/sec read one hot product. When the writer evicts the key or TTL expires, all requests arriving before the first load completes miss together:

~~~text
1000 requests -> cache miss -> 1000 DB reads
                             (without loader coordination)
~~~

Mitigations by level:

1. **Per-key single-flight within an instance:** one request loads while concurrent requests share the result.
2. **Cross-instance coordination when truly required:** locks/leases with timeouts and fencing; never lock indefinitely.
3. **Post-mutation prewarm:** for ultra-hot keys, reload in a controlled manner post-commit, still guarding against older writers regressing it.
4. **Bounded TTL jitter:** stagger expirations across keys without exceeding staleness budgets.
5. **Rate limit/bulkhead loaders:** protect the DB from unbounded load during cache outages.
6. **Contracted refresh-ahead/SWR:** only for staleness-tolerant data with clear hard cutoffs; never for sensitive permissions/state.

Measure DB reads, p95/p99, and post-invalidation miss rates. Overly broad eviction can make caches look great during quiet periods yet trigger severe bottlenecks whenever data updates.

## 14. Dashboards and Key Metrics

| Logical Metric | What It Measures | Question to Answer |
| --- | --- | --- |
| `invalidation_events_total` | Events emitted by mutations | Does it correlate with commit counts? |
| `invalidation_processing_total` | Success, retry, duplicate, failed | Are consumers dropping events? |
| `commit_to_invalidation_lag_seconds` | Commit until evict/generation bump | Meeting freshness targets? |
| `l1_invalidation_lag_seconds` | Fan-out latency to instances | Is L1 serving old values too long? |
| `cache_expired_total` | Entries expiring via TTL | Is fallback TTL acting as expected? |
| `cache_evicted_total` | Entries dropped for capacity | Is working set exceeding RAM? |
| `cache_hit_total` / `cache_miss_total` | Hits/misses by cache/version/tier | Is TTL too short and overloading origin? |
| `stale_response_age_seconds` | Age of returned data once no longer current | Exceeding committed staleness? |
| `source_version_mismatch_total` | Cached version differs from source in probes | Stale fills or lost events? |
| `outbox_pending_count` | Unpublished events | Risk of late invalidation? |
| `refresh_load_total` and latency | Miss/refresh load counts | Any stampedes? |
| DB QPS, connection wait, p95/p99 | Origin/API load and latency | Is cache still shedding load during mutations? |

Metric names are illustrative; implement via Micrometer, OpenTelemetry, Prometheus, or your stack. Avoid high-cardinality labels like full cache keys, user IDs, tokens, or event IDs. Trace individual events through access-controlled logs/traces.

### 14.1. How Should SLOs Be Expressed?

For a public metadata cache, an **example** configuration:

~~~text
Normal target:  99% of L2 invalidations processed under 1s after commit
Fallback TTL:   120s expire-after-write for objects
L1 TTL:         20s expire-after-write
Monitoring:     keep stale age within business thresholds
~~~

These are **illustrative policy numbers**, not a guarantee that every post-commit request is fresh within 120s. To claim "every request starting 5s after commit sees the new version," you must also prove protections for stale fills, replica lag, generations, and L1/Redis read paths. Typically, define event-time/commit-time and observe served data age rather than counting successful evictions alone.

## 15. Technical Testing and Failure Scenarios

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Normal invalidation | Load A, commit B, event arrives | Affected keys removed early before TTL |
| Lost event | Block consumer, commit B | Entry A expires via fallback TTL rather than living forever |
| DB rollback | Start mutation then roll back | Never treated as committed to emit event |
| Reader loads before commit | Pause loader after reading A; commit B, evict, release loader | Versioning/generation blocks stale fill, or staleness stays within contract |
| Duplicate event | Replay same event | No regression or faulty generation bump |
| Out-of-order events | Deliver v208 before v207 | Never reverts to v207 |
| Category move | 42 → 43 | Object and pages/counts of both categories handled |
| Query gains new member | ID begins matching filter | Queries/pages previously lacking ID refresh |
| Negative cache before create | Cache `NOT_FOUND`, then create ID | Sentinel evicted per policy, not masking ID past SLO |
| Caffeine L1 misses event | API offline during broadcast | L1 self-expires/resyncs instead of holding forever |
| Redis outage on evict | Simulate cache timeout | Retries/alerts trigger; read path enforces policy |
| Replica lag | Loader reads stale copy from replica post-commit | Never assume TTL alone ensures freshness |
| Simultaneous TTL expiry | Thousands of keys expire at once | Backpressure/single-flight protects DB |
| Permission revoked | Cache entry still alive | Stale/TTL never bypasses authorization |
| Cache schema change | v3 reader accesses v2 bytes | Keyspace/contract cleanly separated, no bad deserialization |
| Memory pressure | Entries evicted before TTL | Requests miss normally, origin protected |

### 15.1. Controlled Race Test

~~~text
T0: DB = A, cache MISS.
T1: Reader R reads A from source; pause before cache.put.
T2: Writer W commits B.
T3: Key invalidation executes.
T4: Reader R resumes, attempts to put A with fresh TTL.
T5: Query via API and verify:
    - If strong freshness required: A must not be returned.
    - If eventual consistency accepted: stale age stays within published policy.
~~~

Do not mock `cache.evict` and declare the system correct. Against real Redis/Caffeine, run integration tests covering `GET`/`SET`/`DEL` orderings, source versions, TTLs, multiple instances, and broker faults.

## 16. Case Study

An online learning platform maintains three cache groups:

- `course-public:v3:tenant:id:locale`: name, description, publish status; 10-minute TTL.
- `category-page:v2:tenant:category:page:sort`: category course pages; 2-minute TTL.
- `my-courses:v2:tenant:user`: learner course access permissions; 5-minute TTL.

The system runs 6 Spring Boot instances with Caffeine L1 and Redis L2. When an admin moves course 735 from category 42 to 43 and revokes learner 991's access, PostgreSQL commits successfully. The current code path evicts only one object key in Redis. Occasionally the invalidation consumer dies mid-run, leaving stale data on some instances.

**Design tasks:**

1. Which caches are affected? Can a query that previously did not contain ID 735 become wrong?
2. Are the current 2m/10m/5m TTLs enough to revoke access immediately after commit? Why or why not?
3. Propose a suitable mutation → commit → invalidation flow; when should a transactional outbox be used?
4. Choose fallback TTLs and invalidation mechanisms for objects, pages, and permissions; state limitations of each choice.
5. Propose how to sync L1 when an instance was offline during event delivery.
6. Describe the stale-fill race and one technique to prevent it.
7. Give a scenario where TTL expires yet the DB read still caches stale data.
8. Propose at least six metrics/test cases verifying both performance and freshness.

### 16.1. Solution Hints

**1.** Object `course-public:735` may be wrong if it includes category/status; category 42 and 43 pages have wrong membership/order/counts; other collections also need review. Learner 991's `my-courses` permission cache is affected. Queries excluding 735 prior to mutation become wrong once the product **starts** matching their filter.

**2.** No. A 5-minute TTL allows old permission data to keep serving; even with async events afterward, races and missed L1 instances remain. Permissions require authoritative checks/consistency controls matching revocation requirements, not TTLs alone.

**3.** Write changes and outbox intent in the same transaction when surviving post-crash event loss matters; publisher relays, idempotent consumers evict/bump generation; monitor lag and retries. With in-process `AFTER_COMMIT` alone, accept the risk of process crashes between commit and eviction.

**4.** Objects: post-commit key evict + `expire-after-write` per freshness budget; pages: generations per old/new category + TTL to clean old keyspaces; permissions: never rely on TTL/eventual consistency for immediate revocation. Derive TTLs from SLOs and load tests rather than arbitrary "standard numbers."

**5.** Broadcast invalidations with generations and **resync on reconnect**, or clear local cache / read generation from authority; local TTL acts as safety net while tracking actual age.

**6.** Reader loads A before commit, writer commits B then `DEL`s, reader later `SET`s A. Use key generations or conditional puts with `sourceVersion`/fencing; under strong needs, verify source version before returning.

**7.** Redis expires the key, yet the loader reads a lagging replica, gets A, and writes A with a fresh TTL. TTL does not fix source freshness bugs.

**8.** Measure commit→evict lag, L1 propagation lag, stale age/version mismatches, event processing success/failure/retry, TTL expirations, cache hits/misses, DB QPS, API p95/p99, cache memory/evictions, and outbox backlog. Test lost/duplicate/late events, stale fills, create after `NOT_FOUND`, permission revocation, and stampedes.

## 17. Pre-Deployment Checklist

~~~text
Cached value type (object/query/page/collection/negative) and tenant/permission scope?
Defined which source events make values invalid?
Dependent key groups derived from complete old/new fields?
Which commit point marks a mutation effective?
Does eviction run post-commit or via reliable outbox?
Are duplicate/delayed/lost events handled and alerted?
Is fallback TTL expire-after-write rather than extended on reads?
Do L1 and L2 have separate TTLs, invalidation, and reconnect/resync?
Is data age bounded when loaders read lagging replicas?
Tested loader SET after commit + evict?
Are generations and sourceVersions authoritative and monotonic?
Do negative entries have short TTLs and evict on create/restore?
Are access permissions enforced independently of cache hits/staleness?
Does TTL have sensible jitter without triggering DB miss storms?
Estimated RAM, entry count, eviction rate, and cold-cache cost?
Do metrics measure commit-to-invalidation lag, stale age, event failures?
Tested Redis outage, offline consumer, rollback, replay, and concurrency?
Is the SLO eventual, read-your-writes, or strong consistency?
~~~

**Takeaway:** **Active invalidation** lets caches react quickly to committed changes; **fallback TTL** prevents entries with missed invalidations from surviving forever under storage age policies. Together they lower staleness risk, yet **do not automatically create strong consistency** when read sources lag, distributed events are delayed, loaders write after eviction, or permissions are revoked. Sound designs define dependencies, commit points, freshness levels, race protections, and real measurements across Redis, Caffeine, Spring Cache, and origin systems.
