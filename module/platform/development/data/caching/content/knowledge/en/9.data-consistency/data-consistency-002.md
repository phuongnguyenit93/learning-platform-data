# Defining the Staleness Window per Business Operation

> **Module:** DATA_CACHING · **Chapter:** Data Consistency
>
> Caches are used to reduce latency and origin load, but a cached copy may no longer reflect the latest change at the authoritative source. The design question is not merely "How many seconds should the TTL be?" but rather: **After data changes, for how long is each business action allowed to observe an older version, with what consequences and behavior?** This lesson guides you through defining a *staleness budget*, choosing appropriate Caffeine/Redis/Spring Cache read paths, and proving the result through measurement.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish **snapshot age**, **propagation lag**, **staleness window**, **TTL**, and **invalidation**.
2. Classify use cases by staleness tolerance: informational display, personalization, access permissions, transaction confirmation, and reporting.
3. Write a freshness contract specifying target scope, start/end points, bounds, failure exceptions, authoritative source, and verification methods.
4. Calculate the budget across source, replicas, events, Caffeine L1, Redis L2, and external caches without confusing "configured TTL" with an end-to-end guarantee.
5. Choose among bypass, TTL, invalidation, versioned keys, refresh, or stale-while-revalidate based on risk level.
6. Set up metrics, concurrency tests, and failure tests to detect staleness exceeding the budget.

## 2. What Defines "Stale" Data?

Suppose the authoritative source holds product revision 8. Redis still holds revision 7, and Caffeine on one instance holds revision 6. A cache hit in Redis or Caffeine **may be fast**, yet not **fresh enough** for the current request.

There are at least four distinct concepts:

| Concept | Definition | Example |
| --- | --- | --- |
| **Snapshot age** | Time elapsed from when the cached copy was loaded/verified until the read time | Cache was populated 80 seconds ago |
| **Replication lag** | Time or version gap by which a replica trails the source | DB replica has not yet seen a commit from 3 seconds ago |
| **Invalidation lag** | Interval from source change until the old entry is invalidated across relevant read paths | Event takes 2s to reach Redis, 5s to reach an L1 |
| **Staleness window** | Interval after a change takes effect at the source during which a read path may still return the state **prior to that change** | Price changed at 10:00:00, yet until 10:00:40 the API may still return the old price |

**Snapshot age is not the same as staleness relative to the source.** A value loaded 20 minutes ago is still accurate if the source has not changed. Conversely, a value loaded milliseconds ago from a lagging replica can already be stale relative to the primary the moment it is stored.

Therefore, distinguish two contract types:

- **Max snapshot age:** only use the cache if the most recent source read/verification is within a threshold, e.g., 30 seconds. This condition can be checked using cache metadata, but **does not by itself guarantee** freshness relative to the source.
- **Max staleness after change:** after a change takes effect at the source, all read paths within the committed scope must converge to the new version within an interval, e.g., 60 seconds. This is a stronger business contract requiring change-propagation measurement and prevention of old versions reappearing.

If an action requires the latest data at decision time, setting max staleness to 0 is a way to express the requirement, **not a guarantee achievable by setting cache TTL to 0**. You must use appropriate transactions and concurrency controls at the source.

### Window Start and End Points

Conventions for a change to revision `r+1`:

~~~text
t_commit      : change r+1 commits / is acknowledged at the authoritative source
t_first_fresh : a read path first observes r+1
t_all_fresh   : all read paths within the committed scope stop returning r

staleness_window = t_all_fresh - t_commit
~~~

`t_first_fresh` is usually **smaller** than `t_all_fresh`. One instance receiving invalidation early does not mean the remaining instances are synchronized. If the contract applies only to a specific read flow or user, state that scope rather than claiming "every request."

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant E as Event/Outbox
    participant R as Redis L2
    participant L as Caffeine L1
    participant Q as Reader
    W->>D: Update revision 8
    D-->>W: COMMIT at t0
    E->>R: Invalidate revision 7
    R-->>E: ACK
    Q->>L: GET product
    L-->>Q: May still return revision 7
    E->>L: Invalidate L1
    Q->>L: GET product
    L->>R: Miss; GET new revision
    R->>D: Load on miss
    D-->>R: Revision 8
    R-->>L: Revision 8
    L-->>Q: Revision 8
~~~

This diagram illustrates one possible sequence, **not** an inherent event-ordering guarantee. If a listener is slow, drops events, or a reader writes back an old snapshot after invalidation, `t_all_fresh` can take longer than expected. Recovery, fencing, and measurement must be designed.

## 3. There Is No Single Window Right for Every Business Operation

The same product object may appear on a catalog page and in the checkout step. The two read paths have **different consequences of divergence**, so they should not share one TTL and one freshness commitment.

| Business operation / action | Example budget for discussion | Consequence if too stale | Design direction |
| --- | --- | --- | --- |
| Introductory content, public articles | May allow several minutes after publishing | Readers see un-updated content | TTL + invalidation on publish; measure end-to-end lag |
| Product cards, thumbnails | May allow 1–5 minutes depending on policy | Displayed info differs from reality | Small cache projection, contextual version and TTL |
| **Reference** price on catalog | May allow a few seconds to tens of seconds if clearly noted | Users see un-updated price | Short TTL, event invalidation; do not use as transaction-closing price |
| Price **applied at checkout** | Cannot accept using stale display price to finalize | Transaction with wrong amount | Compute/verify per source rules at commit time |
| **Displayed** inventory count | May tolerate short delay per UX | Shows in stock right after running out | Freshness-bounded cache; note "subject to change" if appropriate |
| Inventory hold / order confirmation | Do not rely on stale cache snapshots | Overselling beyond stock | Atomic conditional updates / source transactions |
| Revoked access permission | Depends on security requirements; sometimes requires immediate effect | Unauthorized user continues seeing data | Check authoritative source/permission version; fail closed when needed |
| Non-sensitive UI settings | May allow several minutes | Displays outdated preference | Cache per user/tenant, invalidate after update |
| Product recommendations | May allow minutes or hours, depending on goal | Less fresh suggestions | Versioned/batch snapshot, controlled refresh |
| Non-real-time analytics dashboard | Tied to refresh cycle, e.g., every 15 minutes | Users misread report freshness | Display `asOf`, define watermark / data period |
| Payment status / balance used for decisions | Do not rely on cache snapshot for decision-making | Double-charging, wrong decisions | Authoritative source, idempotency, and transactions |

**All thresholds in the table are hypothetical examples, not default industry SLAs.** Each product must set concrete limits based on business needs, risk, regulatory rules if any, user experience, and infrastructure capacity. The same use case across two organizations may have different budgets.

### Classify by Action, Not Just by Database Table

For example, a `product` table has fields `name`, `price`, and `stock`. Do not conclude "the entire product is cached for 5 minutes" and let both the catalog API and the order-confirmation API share one snapshot. Separate:

1. `ProductCard`: display data with a reasonable staleness bound.
2. `ProductPriceQuote`: price quote with its own lifetime and conditions, potentially requiring signing/versioning per contract.
3. `PlaceOrder`: write/source-condition verification path; cache is not where inventory or final amount is confirmed.

This also shapes **cache keys, value schemas, TTL, eviction, and invalidation**. Splitting use cases by proper semantics is usually more effective than uniformly adding RAM or shrinking TTL.

## 4. How to Write a Staleness Window Contract

A requirement like "the cache must be fresh" is hard to test. Turn it into a measurable contract:

| Contract element | What to specify |
| --- | --- |
| **Object and action** | Which API/use case path, read for display or for decision? |
| **Authoritative source** | DB primary, upstream system, finalized snapshot, or which event stream? |
| **Start point** | Successful commit, acknowledged publish, business event milestone, or reporting period? |
| **Reader scope** | One session, one tenant, all instances, one region, or the entire CDN? |
| **Staleness bound** | Maximum seconds/minutes after the event by which prior versions must no longer be observed? |
| **Critical decision path** | Is caching permitted or must it bypass/verify at the source? |
| **Source failure / slow events** | How long may stale be served, is it flagged, when to fail closed? |
| **Measurement** | Revision gap, commit-to-visible lag, stale requests exceeding bound, p95/p99 |
| **Operational ownership** | Who fixes invalidation lag, what are the rollback and alerting procedures? |

Example of a testable contract:

> After a product description is successfully published at the source, the catalog API for the same tenant must stop returning pre-publish revisions within at most 60 seconds across public serving instances. Within the first 60 seconds, older versions may be returned; reads used to finalize transactions do not use the catalog cache. If the invalidation channel fails, the system must have appropriate TTL/fallback and alert before violating the commitment.

The text above is only an illustration. In real adoption, clarify whether CDNs, read replicas, and other downstream consumers fall within the committed scope. Observing from a single node in staging does not prove cluster-wide convergence.

## 5. From Business Consequence to Technical Budget

Decision process:

1. **Identify the consequence of stale data:** inconvenience, loss of trust, financial loss, security bug, or breach of mandatory requirements?
2. **Identify when a change takes effect:** DB commit, order state transition, content publish, permission update, end of reporting period.
3. **List read paths:** web, mobile, API, batch, worker, CDN, L1 Caffeine, Redis, and replicas.
4. **Agree on budgets and exceptions:** e.g., 30 seconds on screen, 0 seconds *at the decision step with concurrent source checks*, 10 minutes for recommendation content.
5. **Set per-tier policies:** TTL, invalidation, revisions, refresh, source routing, retries, and failover.
6. **Choose proof methods:** concurrency tests, commit-to-visible metrics, revision comparison sampling, event failure observation.

A simplified risk assessment table:

| Risk level | Common consequences | Preferred policy |
| --- | --- | --- |
| Low | Rarely changing page content, non-transactional recommendations | Relatively long TTL, background refresh if beneficial |
| Medium | Reference price, order status for tracking | Shorter TTL, invalidation and revisions; show last-updated timestamp |
| High | Permission-gated data access, time-sensitive workflows | Reliable invalidation, version verification, source path when required |
| Zero staleness tolerated at decision | Finalizing balances, reserving stock, permission changes needing immediate effect | Transactional conditions at source, no decisions from cache |

**Note:** "Zero staleness tolerated" does not mean a single bare `SELECT` before writing is safe. The source can change between read and write; you must use transaction isolation, conditional updates, locking, version/CAS, or concurrency mechanisms suited to the requirement.

## 6. TTL Is a Parameter, Not an End-to-End Freshness Guarantee

### 6.1. Why a 120-Second TTL May Not Meet a 120-Second SLA

Suppose at 10:00:00 the service reads revision 5 from the primary and writes it to Redis with a 120-second TTL. At 10:00:01, the primary commits revision 6. Without invalidation, the cache can keep returning revision 5 for nearly the entire remaining two minutes. Assuming **direct source reads, no lag, no refreshes from stale sources, no stale fallbacks, and TTL not extended on hits**, the worst-case stale window can approach the TTL.

Now change the scenario:

~~~text
t=00:00  Primary is at revision 6
t=00:05  Replica is still at revision 5
t=00:05  Loader reads replica, writes revision 5 to Redis with 120s TTL
t=00:06  API hits Redis and returns revision 5
t=02:05  Redis key expires (based on population time)
~~~

If a replica lags, the stale window after primary commit can exceed the configured TTL. If the next load still hits a slow source or stale-while-revalidate allows serving stale data after TTL, the budget becomes even harder to bound.

A **conservative estimate** when all components have reliable latency bounds and *no races*:

~~~text
bound_stale ≲ bound_source_visibility
            + bound_cache_residence
            + bound_extra_stale_fallback

Illustrative example:
replica visibility <= 4 seconds
cache residence    <= 60 seconds from load time
extra stale        = 0 seconds
=> conservative upper bound around 64 seconds
~~~

This is **not a guaranteed theorem** just from declaring TTLs. You must account for whether multiple L1/L2 tiers extend snapshot age together, whether a reader writes an old value after invalidation, whether the event system's delay is bounded, and whether all read paths follow the same rules.

### 6.2. Expire-After-Write, Expire-After-Access, and Refresh

| Policy | Behavior | Impact on staleness window |
| --- | --- | --- |
| **Expire-after-write** | Expires after a duration from write/update as defined by provider | Can place an upper bound on cache entry age in one tier if loader reads a proper source |
| **Expire-after-access** | Expiration can be extended by accesses | Hot keys can live very long even after source changes; risky for "at most N seconds after commit" SLAs |
| **Refresh-after-write** | Past a threshold, provider can refresh on access / loading thread | May keep using old value while refreshing; check failure policy and hard stale limits |
| **TTL with jitter** | Keys' TTLs are randomized within an appropriate range | Reduces simultaneous expirations; **does not make data fresher by itself** |
| **Post-commit invalidation** | Deletes/invalidates related entries when source updates | Shrinks stale window if events are processed completely without races |
| **Versioned keys** | Separates keys by current revision/epoch | Can avoid serving old values if readers identify the current revision from a trusted place |

Extending TTL to boost hit rate can keep data stale longer. Shrinking TTL to curb staleness can expose the source to more misses, especially when a wave of hot keys expire together. **TTL, eviction, invalidation, and stampede protection** must be designed together, not tuned one number at a time.

### 6.3. Negative Caching Also Has a Staleness Window

Caching "not found" results for 30 seconds can reduce origin load for nonexistent IDs. Yet right after an object is created, a not-found entry still within TTL will **hide the newly created object**. Thus you must define the staleness window of non-existence and invalidate after creation operations.

Do not conflate `not found` with `forbidden` or source timeouts. A 403 depends on permissions and security context; a 500/timeout does not prove an object does not exist. Negative caches with short TTLs and properly scoped keys must also avoid leaking the existence of sensitive resources.

## 7. Calculating the Freshness Budget Across Multiple Tiers

A request may traverse:

~~~text
Browser/CDN  ->  API  ->  Caffeine L1  ->  Redis L2  ->  Read replica
                                                     ->  DB primary
                          ^
                     Invalidation event from outbox/CDC
~~~

When the primary commits a new revision, factors to consider include:

- **Read source:** If the loader fetches from a replica, the newly loaded entry may not reflect the commit yet.
- **Per-instance L1:** L1 can keep hitting without consulting L2, even after Redis invalidation succeeds.
- **L2 Redis:** Redis is a copy; an ACK on `DEL` does not mean all L1s/CDNs have cleared.
- **CDN/browser:** HTTP caches have their own lifecycle, not automatically controlled by Spring Cache.
- **Events:** Outbox/CDC/queues have latency, retries, duplicates, out-of-order delivery, or stalls.
- **Races:** A reader that fetched an old version before commit can write it into the cache after the writer invalidates.

### Example 30-Second Budget

The product requires all public APIs in a region to stop returning stale versions within 30 seconds after commit. The team sets *hypothetical internal targets*:

| Component | Target budget | Verification condition |
| --- | --- | --- |
| Transaction commit → outbox worker sees event | 2 seconds | Measure event age and p99 backlog, with incident handling |
| Worker → Redis invalidation | 3 seconds | Measure from commit until Redis key is gone / revision changes |
| Worker → all Caffeine L1s in region | 5 seconds | Verify per-instance delivery and missed-event handling |
| Source read after miss | Must see current revision per contract | Read primary or replica with commit-milestone check |
| Fallback if events fail | Hard TTL no more than 25 seconds on relevant read paths | Prove TTL is not extended indefinitely and no race prolongs stale entries |

**This is not yet proof of meeting 30 seconds.** If caches refill with stale snapshots after invalidation, L1/Redis keys have independent TTLs, or listeners fail without bound, the actual staleness window can exceed the table numbers. Test commits right before cache writes, event failures, and instances offline during broadcast.

Do not naively sum the TTLs of every tier: if L1/L2 share an absolute expiration and a unified revision, expirations can overlap. But if each tier reloads from a **stale copy** and starts a fresh TTL, windows can **chain sequentially**. You can only bound it when ordering and renewal rules are clear.

### Conditions Required to Compute a Reliable Bound

To promise "at most 30 seconds" end-to-end, you need at least:

1. A trusted source timestamp/version and clear commit point.
2. Defined read-source consistency; bounded replica lag or a bypass path.
3. Absolute limits on per-tier cache policies where needed; no refreshing stale values into "fresh" ones indefinitely.
4. Invalidation plus handling for lost events; preventing readers from writing back old revisions.
5. Key consistency across tenant, locale, permissions, schema version, and all parameters affecting the value.
6. Testing and metrics across the entire set of readers within the SLA scope.

## 8. Choosing a Strategy by Business Strictness

| Contract type | Suggested implementation | Ability to return stale | Cost / trade-offs |
| --- | --- | --- | --- |
| **Transactional decisions needing current state** | Bypass cache at decision step; transactions/conditional updates at source | Unacceptable to base decisions on stale snapshots | Higher source load and latency; requires concurrency control |
| **Read-your-writes for the updater** | Return just-committed snapshot or read primary per session/operation | Must not return revisions prior to user's own commit per contract | Routing/affinity or revision metadata, sometimes bypassing cache |
| **Bounded staleness** | Appropriate TTL + invalidation + revision guard + monitoring | Allows pre-commit versions up to an explicit bound | Event complexity, contention, and failure modes |
| **Eventual consistency without hard bound** | Cache-aside TTL, best-effort invalidation | May be stale during convergence | Simpler, but unsuitable for hard deadlines |
| **Soft/hard freshness with stale-while-revalidate** | Serve past soft threshold while refreshing; forbid past hard threshold | Only within permitted staleness window | Must control failed refreshes, stampedes, and copy age |
| **Periodic snapshot / reconciliation** | Finalize and label version/data period, display `asOf` | Data is not real-time, yet matches published snapshot | Must clarify watermarks, update schedule, completion status |

**Note:** "Allowed to be stale" is a conditional commitment, not permission to ignore security bugs or mix tenant data. If access has been revoked and policy demands immediate effect, do not treat a permission still within TTL as proof the caller may still view content.

### Soft TTL and Hard TTL

A design might specify:

~~~text
softFreshUntil = fetchedAt + 20 seconds
hardUseUntil   = fetchedAt + 60 seconds

0..20s    : May return cached entry per policy
20..60s   : May temporarily return cached entry and trigger refresh if business allows
>60s      : Do not return that snapshot; load source or error/fallback per contract
~~~

These two thresholds are examples of **age since source read/verification**, and do not by themselves guarantee max staleness after commit. If a fetch hit a lagging replica, or cache `fetchedAt` metadata gets renewed without reliable source verification, hard thresholds can mislead operators.

When the source is unavailable at the hard TTL mark, **do not arbitrarily extend stale serving time** just to keep the API returning 200. Predefine the choice: controlled error, alternate read source with suitable guarantees, or extended stale usage under a separately approved risk budget.

## 9. Storing Version and Observation Time in the Cache Value

A well-structured cache value aids freshness investigations:

~~~json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "sourceRevision": 18,
  "sourceUpdatedAt": "2026-12-05T02:00:00Z",
  "sourceObservedAt": "2026-12-05T02:00:02Z",
  "title": "New Edition Handbook"
}
~~~

| Field | Meaning | Warning |
| --- | --- | --- |
| `schemaVersion` | Serializer/value structure | Not the content revision in the DB |
| `sourceRevision` | Monotonically increasing business version per object | Requires reliable revision generation and conflict handling |
| `sourceUpdatedAt` | Confirmed source update timestamp | Do not use alone as staleness age if object hasn't changed for years |
| `sourceObservedAt` | When loader read/verified value from source | Only an observation timestamp; does not prove value is current if read from a lagging replica |
| `tenantId` / ID | Scope of the value | Validate key/value and permissions; prevent cross-tenant reuse |

When a service obtains the current revision from an authoritative place, it can compare `cached.sourceRevision` against it. Without reading a fresh revision from somewhere, **looking solely at the version inside the cache cannot tell you whether it is stale relative to the source**.

### Clocks and Time Calculations

Timestamps generated across machines can drift due to unsynchronized clocks. When measuring end-to-end commit-to-visible lag, use trusted commit markers/sequences at the source; if using wall-clock time across nodes, monitor clock skew. For deadlines within a single process, monotonic clocks are usually appropriate for measuring elapsed time; for data shared in Redis, establish a clear timestamp convention and clock source.

Computing `now - sourceUpdatedAt` does not equal "staleness lag": if a product hasn't been edited in a year, a freshly read cache copy has a very old `sourceUpdatedAt` yet is still valid. True staleness only occurs when a **newer version has taken effect** while the reader still serves a prior version.

## 10. Caffeine Practice: Separating Display Reads and Decision Paths

The example below shows why **two operations on the same product should not share the same guarantee level**. Display product cards can read through a cache within a snapshot age bound; order confirmation must use a consistent operation at the source.

Assume the source provides revisions and the confirm operation includes concurrency control. Records are Java 17+ immutable value types:

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long sourceRevision,
        String title,
        String displayPrice
) {}
~~~

~~~java
// CachedCard.java
import java.time.Instant;

public record CachedCard(
        ProductCard value,
        Instant sourceObservedAt
) {}
~~~

Illustrative read path:

~~~java
// ProductReadService.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProductReadService {
    private static final Duration MAX_SNAPSHOT_AGE =
            Duration.ofSeconds(30);

    private final ProductRepository repository;
    private final Clock clock;
    private final Cache<String, CachedCard> displayCache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(MAX_SNAPSHOT_AGE)
                    .build();

    public ProductReadService(ProductRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public ProductCard displayCard(long tenantId, long productId) {
        // tenantId must be authenticated/authorized at the service call boundary.
        String key = tenantId + ":" + productId;
        CachedCard cached = displayCache.getIfPresent(key);
        Instant now = clock.instant();
        if (cached != null
                && !now.isAfter(cached.sourceObservedAt()
                        .plus(MAX_SNAPSHOT_AGE))) {
            return cached.value();
        }

        // Illustration only: a primary DB or guaranteed source is selected.
        ProductCard fresh = repository.loadDisplayCardFromPrimary(
                tenantId, productId);
        displayCache.put(key, new CachedCard(fresh, clock.instant()));
        return fresh;
    }

    public ConfirmedOrder confirmPurchase(
            long tenantId, long productId, int quantity) {
        // Perform price/inventory checks and atomic update at the source.
        // Do not use displayCache as the basis for finalizing transactions.
        return repository.confirmAtomically(tenantId, productId, quantity);
    }
}
~~~

Assume `ProductRepository` and `ConfirmedOrder` are application-provided domain types; proper imports/dependencies, authorization checks, and concrete transactions are required. This code illustrates **separating read intent**, not a production implementation:

- `MAX_SNAPSHOT_AGE` limits time since **source observation**, not proof that the display copy isn't stale relative to a commit that just happened.
- `Clock` is injected for testability. In production, determine when `sourceObservedAt` reflects a trusted observation; if read from a lagging replica, the snapshot can still be stale.
- `getIfPresent` then `load` then `put` does not coalesce concurrent misses for the same key; a cache stampede can occur. Adding a synchronous loader still requires handling races with writers and multiple instances.
- A reader loading revision 7 before a writer commits revision 8 can `put` revision 7 after invalidation. Tight SLAs require revision fences/epochs, conditional writes, or appropriate synchronization.
- Each JVM has its own Caffeine instance. Do not infer that invalidation on instance A affected B/C.
- `confirmAtomically` is merely a contract-describing name: the implementation must genuinely use transactions, conditional checks, and duplicate-write prevention per business rules. Naming a method "Atomically" creates no guarantee by itself.

### Why Not Just Use One Method with a Refresh Flag?

A method with `force=true` easily misleads callers into thinking bypassing the cache guarantees "reading the latest." For critical business operations, provide dedicated APIs/services expressing the action, consistency level, and commit requirements. For display paths, caching/TTL can be adjusted according to the agreed staleness budget.

## 11. Spring Cache and Redis: Do Not Let Provider Config Dictate Business Rules

In Spring Cache, `@Cacheable` is an abstraction for looking up and populating values. Actual TTL depends on `CacheManager`; Spring does not inherently know how stale a product card may be or that checkout must not use the cache.

### 11.1. Configuring RedisCacheManager for a Stale-Tolerant Read Case

~~~java
// CatalogCacheConfig.java - Spring Data Redis example.
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration catalog =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(30))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .withInitialCacheConfigurations(
                        Map.of("catalogCards", catalog))
                .build();
    }
}
~~~

This example configures TTL on the `catalogCards` cache name under a hypothetical business policy. In a real system, **configure safe serializers, schema versioning, and key prefixes/tenant encoding**, and control other cache names through default config or explicit cache-creation policies. One default config should not be treated as universal policy.

### 11.2. Separating Cached Methods from Source-Reading Methods

~~~java
// CatalogDisplayService.java
@Service
public class CatalogDisplayService {
    private final ProductRepository repository;

    public CatalogDisplayService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalogCards",
               key = "#p0 + ':' + #p1",
               sync = true)
    public ProductCard display(long tenantId, long productId) {
        return repository.loadDisplayCardFromPrimary(tenantId, productId);
    }
}
~~~

~~~java
// OrderService.java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public ConfirmedOrder placeOrder(
            long tenantId, long productId, int quantity) {
        // Check permissions, pricing, inventory, and concurrency conditions here.
        return orders.confirmAndCommit(tenantId, productId, quantity);
    }
}
~~~

Each public class should reside in its own Java file. Annotations require Spring imports and real repository/DTO types. This **illustrates business boundaries**, not complete checkout code. Enabling transaction management, configuring datasources, and enforcing conditional updates at the source are the application's responsibilities.

Points to note:

1. `@Cacheable` does not set a TTL unless the provider is configured; it does not invalidate automatically when the DB updates.
2. `sync=true` depends on the cache implementation's capabilities; it does not guarantee cluster-wide single-flight in Redis or distributed locking.
3. Spring proxy-based caching requires calls through the proxy; self-invocation within the same bean typically bypasses cache advice.
4. Sharing one key for data dependent on differing permissions, locales, or tenants can cause **cross-scope leakage**, not mere "staleness." Encode full context and check authorization before returning results.
5. Readers requiring read-your-writes may need a separate primary path or revision check; `@Cacheable` does not solve this.

### 11.3. Redis TTL Is Not a Proven Staleness Limit

~~~redis
SET catalog:card:v2:tenant:42:id:982 "{...json...}" EX 30
TTL catalog:card:v2:tenant:42:id:982
~~~

`EX 30` sets the Redis key's lifetime from write time; it **does not** prove readers see new revisions within 30 seconds after commit if loaders read stale replicas, longer-lived Caffeine L1s exist, or stale fallbacks are used.

A new `SET` without TTL can clear an existing expiration, so write commands should deliberately specify TTL or TTL-preservation options. Redis `maxmemory-policy` can evict a key **before TTL**; eviction causes misses, not invalidation. Relying solely on Redis `expired_keys`, `evicted_keys`, or hit ratio to claim max staleness is insufficient.

## 12. Source Updates, Invalidation, and Races Recreating Stale Entries

Cache-aside commonly uses the sequence:

~~~text
Writer: DB UPDATE + COMMIT -> Redis DEL key
Reader: cache miss -> DB SELECT -> cache SET key with TTL
~~~

Yet the two flows can interleave:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis
    R->>C: GET K
    C-->>R: Miss
    R->>D: SELECT
    D-->>R: Revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL K
    C-->>W: OK
    R->>C: SET K = revision 7, TTL 60s
    Note over C: Cache holds old version again after invalidation
~~~

Even when an invalidation event is sent **after commit**, deleting a key once does not eliminate the scenario where a slow reader writes back into the cache. Mitigations must fit the contract:

| Technique | What risk does it reduce? | Limitation |
| --- | --- | --- |
| Short hard TTL | Bounds how long a refilled stale entry persists if next source read is fresh | No absolute guarantee when replicas lag or caches keep extending |
| Post-commit invalidation + events/retries | Removes old entries after changes and lets system converge | Events can fail/lag; late readers can recreate old entries |
| Transactional outbox | Records event-publish intent alongside DB transaction | Does not create atomic commit between DB and Redis; still needs idempotency |
| Revision/epoch-based keys | New keys stay isolated from prior revision keys | Readers must determine current revision from a trusted source |
| Conditional cache write / fencing | Prevents writing lower revisions than already published | Needs atomicity and fence persistence after key deletion |
| Read and verify at source at decision time | Avoids basing business conditions on cache snapshots | Costs queries/transactions; must handle concurrent contention |

**Warning about naive compare-and-set:** If the writer `DEL`s the key after commit, a later reader no longer sees revision 8 in cache to compare against. A check like "only SET if version is newer than existing value" may not stop this race; a separate revision fence or protected current-revision marker may be needed.

### Multi-Instance and Permission Changes

When using Caffeine L1 on A/B/C and shared Redis L2, Redis `DEL` only affects L2. Entries in L1 remain without node-targeted invalidation or sufficiently short TTLs per policy. For permission revocations requiring immediate effect, **do not treat best-effort broadcast events as the sole security boundary**; use a trusted permission check, session/token revocation, or permission-version epoch enforced properly on the decision path.

## 13. Measuring the Actual Staleness Window, Not Just Hit Rate

Freshness is an **end-to-end outcome**, so it cannot be inferred from TTL or Redis latency alone. To verify a "within 60 seconds after commit" commitment, combine:

1. **Source events:** each significant change has a revision ID / commit marker and trusted commit timestamp tied to the object/data group under check.
2. **Invalidation tracking:** record when events are stored, emitted, received, and applied at Redis/L1/CDN.
3. **Read-path observation:** on a controlled request sample or synthetic probe, record expected source revision and actual returned revision.
4. **Post-hoc reconciliation:** compute the time from commit until readers within scope stop returning prior versions.
5. **Budget alerting:** alert on event age, replication lag, stale reads exceeding thresholds, and inability to verify freshness.

### Recommended Metrics

| Metric / observation group | Definition | Purpose |
| --- | --- | --- |
| `source_committed_revision` | Source revision for trackable objects/groups | Baseline for comparing cached entries |
| `cache_value_revision` in controlled tracing | Revision returned by a read path | Detects pre-commit reads |
| `commit_to_visible_seconds` | Interval from commit until readers in scope see the new version | Directly measures convergence window |
| `invalidation_lag_seconds` | Delay from commit to cache deletion/update processing | Pinpoints event/worker bottlenecks |
| `outbox_oldest_event_age` | Age of oldest unprocessed event | Detects stalled invalidation |
| `replica_lag` | Replica progress lag relative to source | Detects populating cache from lagging sources |
| `stale_reads_over_budget` | Observed reads returning old revisions past deadline | Alerts on SLO breaches |
| Hit/miss, expired, evicted, cache load errors | Performance and lifecycle metrics | Explains how policy changes affect load |
| p95/p99 API latency and DB QPS | End-to-end / source cost | Tracks trade-offs when shrinking TTL or bypassing |

**Do not put per-key values, user IDs, or tokens into high-cardinality metric labels.** Aggregate by cache name, business operation type, obfuscated tenant scope, or freshness bucket; use controlled traces and sampling to reconcile revisions during investigations.

### Two Important Measurement Pitfalls

**Pitfall 1 — Treating p99 invalidation lag as a hard guarantee.** If p99 is 10 seconds, the remaining 1% can be very long or unbounded when events are lost. If the contract requires **all** requests to converge within 30 seconds, you must prove failover, lost-event handling, and an upper bound—not merely present a good p99. If the business accepts a percentage-based SLO (e.g., 99.9% of events within 30 seconds), state the contract accurately as a ratio.

**Pitfall 2 — Using `now - cached.sourceUpdatedAt` as staleness duration.** The source timestamp can be very old simply because the record hasn't changed; that does not mean the cache is stale. True staleness only exists when the source already has a newer revision while the reader still sees an old one. Where fetching every revision from the source on every request is infeasible, use sampling, probes, and trusted event streams rather than claiming every request was verified.

## 14. Testing Freshness Contracts Under Failure Conditions

Testing "wait for TTL to expire then GET" is not enough. Staleness windows can exceed bounds due to concurrency, event lag, multiple instances, or source failures. Include tests for:

| Scenario | How to execute | Expectation |
| --- | --- | --- |
| Cache holds old revision, source just committed | Write source, immediately read across tiers | Staleness stays within budget; decision steps do not use old version |
| Reader loading while writer commits | Pause reader after SELECT, writer commits + invalidates, then allow reader SET | Does not extend window past contract or uses revision fence |
| Slow replica synchronization | Deliberately have loader read an un-caught-up replica | Detects newly loaded value is stale; routes appropriately if needed |
| Lost invalidation event | Stop consumer or inject publish/ack failure | Retry/outbox/TTL ensures convergence within published bounds |
| L1 A invalidated, L1 B missed event | Read from both instances | Do not claim cluster freshness while B still returns stale past deadline |
| Redis restart / cold cache | Mass cache misses | Bounded source loading, no overload stampede |
| Thousands of keys sharing TTL | Expire together under high load | Jitter/coalescing or origin protection works |
| Source timeout past soft threshold | Exercise stale-while-revalidate policy | Serves stale only within allowed range; past hard threshold acts per contract |
| Negative cache for new ID | Load not-found then create object at source | Does not hide new object past allowed budget |
| Access revocation | Establish session, cache old permission, then revoke | Does not serve data violating new permission policy |
| User reads after self-update | Commit, immediately read from another instance | Read-your-writes per contract |
| Event revision 9 arrives before revision 8 | Simulate out-of-order event delivery | Revision 8 does not overwrite valid revision 9 |
| Cache value with old schema | Deploy two versions concurrently | Readers handle incompatible values safely; no misparsed data |

For concurrency testing, use barriers/latches at SELECT, COMMIT, DEL, and SET points to **actively reproduce the ordering** causing stale-write races. Sequential laptop tests easily miss these bugs. When running failure injection, use controlled environments and do not intentionally inject errors on real customer data.

### How to Verify a "≤ 60 Seconds" Contract

A test can:

1. Seed revision 7 into all tiers and confirm the API returns 7.
2. Commit revision 8 and record the source timestamp/sequence.
3. Over the next 60 seconds, probe instances/regions in scope. Within the permitted stale period, 7 may appear; past the deadline, **no probe** may return 7 if the contract is absolute.
4. Repeat with delayed event consumers, freshly restarted Redis, an instance missing invalidation, and an in-flight loader.
5. Record violations; trace evidence to source lag, lost events, invalidation races, or remaining cached routes.

One passing run does not prove races are absent across all schedules. Combine deterministic fault tests, actual version-state comparisons, long-running measurements, and upper-bound design using proper invariants.

## 15. Practice Scenarios: Defining Your Own Budgets

### Scenario A — Newly Published Course Content

An instructor edits a course description. The product team accepts the public page showing the previous version for up to **2 minutes** after publishing. The architecture includes shared Redis L2, Caffeine L1 on multiple instances, and a CDN.

**Approach:** Define commit/publish as the start point. List API, L1, L2, and CDN in reader scope. Set up tracked invalidation after publish; configure appropriate TTLs/hard expiries across tiers so L1 does not keep serving past the commitment. Test lost events, pages loaded from slow replicas, and old readers writing back snapshots. Measure commit-to-visible across instances, not just Redis TTL.

**Question:** If the Redis key is deleted at t+5 seconds yet the CDN still serves the old version until t+4 minutes, is the 2-minute SLA met? **No**, if the CDN is within the committed scope.

### Scenario B — Catalog Display Price vs. Checkout Step

The catalog page has a **30-second** staleness allowance for reference prices, while at checkout using a stale price to charge money is unacceptable.

**Approach:** Separate cached display path `ProductPriceDisplay` from the `Checkout` action. TTL + invalidation can serve the UI, clearly noting final price is confirmed at order placement. Checkout must evaluate prices/promotions and update the order within appropriate source transactions/conditions with idempotency. Do not treat a Redis hit from 10 seconds ago as proof the price is still valid.

**Question:** Is bypassing Redis at the start of checkout and using the fetched data to write the order 5 seconds later sufficient? **Not necessarily**; price/stock can change in the interim, requiring concurrency conditions at commit time.

### Scenario C — Revoking Data View Access

The enterprise requires that once staff lose permissions, they can no longer read protected data. One team proposes caching roles for 10 minutes to reduce DB QPS.

**Approach:** This is an access-control concern—do not arbitrarily pick "max 10 minutes stale." Define the concrete security requirement; where immediate revocation is required, use an authoritative permission check/version source, session/token revocation, and fail closed when unable to verify. Less sensitive data can be cached, but never use a still-TTL-valid stale permission as grounds to grant new access.

### Scenario D — Metrics Dashboard Finalized Every 15 Minutes

A dashboard displays aggregated metrics produced periodically rather than live values. Users complain the numbers differ from the source system by a few minutes.

**Approach:** Distinguish **aggregation pipeline lag** from **caches holding stale snapshots**. Record `snapshotVersion`/`asOf` for the data period, display when the data was finalized, and measure publish lag plus cache convergence once a new snapshot is ready. Do not promise "real-time data" merely by lowering TTL.

### Scenario E — Not Found Yet the Object Was Just Created

A lookup for a new ID gets not-found and writes a 60-second negative cache. Two seconds later the object is created, yet the API keeps returning 404.

**Approach:** This is also staleness. Define the "non-existence" budget after creation, shorten negative TTL if needed, and invalidate after the creation commit. Do not cache DB errors or permission denials as shared not-found entries.

## 16. Checklist for Defining a Staleness Window

- [ ] Clearly specified the **business action** and authoritative source, rather than applying one TTL across the entire entity.
- [ ] Stated the start point (commit/publish) and reader scope that must converge.
- [ ] Distinguished snapshot age, replication lag, invalidation lag, and staleness window.
- [ ] Specified staleness limit in seconds/minutes or a **no cache at decision step** policy, justified by business consequences.
- [ ] Described behavior on source failure, slow events, and cache unavailability; never silently extend staleness past budget.
- [ ] Scoped keys by tenant, permissions, locale, and schema to avoid mistaking cross-scope data errors for "slightly stale data."
- [ ] Configured TTL and eviction properly, without treating TTL or `expired_keys` as proof of an end-to-end SLA.
- [ ] Checked load sources for replication lag, refreshes from stale snapshots, or upstream caches.
- [ ] For L1/L2/CDN, defined invalidation paths and hard expiries at every tier.
- [ ] Analyzed the race where a reader writes after a writer invalidates, and applied revision/fencing where needed.
- [ ] Prepared stampede protection, rate limits, and origin protection when lowering TTL or starting cold.
- [ ] Tested negative caching, read-your-writes, permission revocation, lost events, and multiple instances.
- [ ] Instrumented commit-to-visible, revision gap, invalidation lag, stale violations, p95/p99, and DB QPS metrics.
- [ ] Distinguished absolute SLAs from percentage/percentile SLOs; explicitly approved any exceptions.

**Key takeaway:** A staleness window is a **business commitment from the moment a change takes effect at the source until designated read paths stop returning the prior version**. TTL is only one tool inside that commitment. Good design identifies the consequences of stale data, separates display reads from transactional decisions, controls source/replica/multi-tier caches, and measures actual freshness instead of merely maximizing hit rate.
