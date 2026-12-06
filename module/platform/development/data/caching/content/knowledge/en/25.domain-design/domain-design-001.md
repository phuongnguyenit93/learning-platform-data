# Caching Reference Data and Configuration Data

> **Module:** DATA_CACHING · **Chapter:** Business Design

Many applications have data that is read thousands of times yet updated relatively rarely: country lists, currencies, course categories, status sets, error code tables, enrollment seat limits, display rules, and feature flags. They are often attractive cache candidates because of their moderate size and high read/write ratio. However, **changing infrequently does not mean never changing**, and not every type of configuration data is allowed to serve a stale copy.

Imagine an online learning platform with 12 Spring Boot instances, Caffeine inside each JVM, shared Redis, and PostgreSQL as the source. During peak hours, the course enrollment page needs to read `categoryTree` and `enrollment.maxSeatsPerUser`. An admin renames a category from “Data Science” to “Data Engineering” while also reducing the enrollment limit from 10 down to 3. If the category cache has not updated yet, users seeing the old label for a few seconds might still be acceptable. However, if a server continues to enforce an enrollment limit of 10 when the contract requires applying the limit of 3 immediately, that is a **business bug**, not “a slightly stale cache hit”.

In the **DATA_CACHING** module, the goal is to reduce latency and data source load while still controlling correctness, freshness, and capacity. This lesson helps design caches for **reference data and configuration data**: identifying data categories, classifying consistency levels, standardizing keys, using Caffeine/Redis/Spring Cache, publishing configuration versions, invalidating after commit, preventing stale fill, protecting sensitive data, and measuring operational effectiveness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reference data**, **business configuration**, **runtime feature flag**, **security policy**, and **secret**.
2. Choose an appropriate cache scope: system-wide, per tenant, region, locale, environment, and schema version.
3. Design cache keys and immutable DTOs for categories, hierarchical trees, and versioned configurations.
4. Define freshness budgets, hard deadlines, TTLs, eviction, and stale-if-error policies according to risk level.
5. Use Caffeine L1, Redis L2, and Spring Cache without confusing data caching with configuration already bound to beans.
6. Build an update pipeline with **transactional outbox**, generation/snapshot versions, fan-out to JVMs, and recovery capabilities.
7. Avoid mixing versions when multiple configuration attributes must change **atomically as a whole**.
8. Prevent cache stampede and source overload during startup, deployment, wide invalidation, or Redis outage.
9. Test correctness across rollout, rollback, tenant isolation, read replica lag, access permissions, and policy changes.
10. Measure hit ratio, configuration age, propagation lag, stale reads, source QPS, and heap/network costs.

## 2. “Infrequently Changing Data” Is Too Broad a Category

Classify by **purpose and consequences when stale**, rather than looking solely at UPDATE frequency.

| Type | Examples | Changes | Risk if stale | Caching approach |
| --- | --- | --- | --- | --- |
| Nearly immutable reference | Country codes, public enums, unit code tables | By release/standard | Usually low, but version must be considered | Long cache, versioned namespace |
| Managed catalog | Categories, tags, topic trees, locale labels | Admin adds/edits/deletes | Wrong UI, wrong membership queries | L1/L2 + event invalidation + TTL |
| UI configuration | Banners, brand colors, tab ordering | Frequently per tenant | Inconsistent user experience | Short TTL, generation/ETag |
| Business operational configuration | Enrollment limits, quotas, cut-off times | Changes by policy | May allow invalid operations | Version/authoritative validation |
| Feature flags | Enabling a feature per tenant/cohort | Deployment, canary, rollback | Different behavior across instances | Snapshot/version, stable rollout identity |
| Permissions and security policies | Roles, course access rights, denylists | At any time | Data leak, privilege escalation | Do not serve stale arbitrarily; strong checks |
| Secret / credential | API tokens, private keys, DB passwords | Rotation, revocation | Leak or use of revoked key | Secret manager; do not cache like a catalog |

**Key takeaway:** Two values may both be read 20,000 times/minute, yet a stale category label and a stale authorization decision **do not share the same consistency contract**.

### 2.1. Reference data does not mean “hardcoded constant”

A status list packaged in code:

~~~java
enum CourseStatus {
    DRAFT, PUBLISHED, ARCHIVED
}
~~~

is an **application schema contract**, not automatically a Redis lookup. Conversely, an admin-managed category table is live source data that needs updating without redeployment.

### 2.2. Configuration does not come from just one source

There may be:

- **Build/deploy configuration:** Spring `application.yml`, environment variables, container configuration.
- **Control-plane/runtime configuration:** DB/config service allowing admins to make changes while the app is running.
- **Business rules:** functions evaluating entitlement, quota, and fee policy based on configuration snapshots.

Do not let a Redis key named `enrollment.max` silently replace all of the above sources without a clear **owner, version, and publish workflow**.

## 3. Source of Truth, Replicas, and Ownership

Diagram:

~~~mermaid
flowchart LR
    Admin["Admin / Configuration API"] --> Cmd["Validated command handler"]
    Cmd --> DB["PostgreSQL authoritative data"]
    DB --> Outbox["Transactional outbox"]
    Outbox --> Event["Change events / watchers"]
    Event --> Redis["Redis L2 shared cache"]
    Event --> L1["Caffeine L1 instances"]
    API["Spring APIs"] --> L1
    L1 --> Redis
    Redis --> DB
~~~

Only **one designated system** is the source of truth for each key space. Cache must not be the sole place storing critical configuration if losing Redis makes it impossible to recover business state.

### 3.1. Ownership conventions

| Component | Responsibility |
| --- | --- |
| Domain owner | Defines configuration semantics, validation, acceptable staleness, and edit permissions |
| Configuration writer | Verifies admin permissions, generates versions, commits changes |
| Database/config service | Stores authoritative value and history/audit when needed |
| Event/outbox pipeline | Emits change events after commit, handles retry/dedup |
| Cache adapter | Keys, serialization, TTL, L1/L2, metrics |
| Reader application | Selects valid version/snapshot before making business decisions |
| Operations | SLOs, capacity, incidents, rollback, and provider configuration |

If an admin modifies a value directly in Redis via `SET`, it can bypass DB audit/outbox and leave JVMs unaware of the change. **Only modify through an authoritative writer**, unless an approved recovery runbook is being followed.

### 3.2. Sources can be external

A country/currency catalog fetched from a partner service may have the partner as its source of truth. The application must clearly record licensing, freshness, call limits, timestamps, and how “last known good” is accepted. Do not treat the time the cache was updated as the time the partner **confirmed new data**.

## 4. Designing Separate Contracts for Each Group

Before writing a single line of `@Cacheable`, draw up a policy table:

| Cache family | Key scope | Max freshness | Stale allowed on error? | Invalidation |
| --- | --- | --- | --- | --- |
| `countryCodesV2` | System-wide version | Per release policy | Yes if compliance is unaffected | Deploy/namespace version |
| `categoryTreeV4` | Tenant + locale | E.g., 120 seconds | Possibly 30 seconds per UI SLO | CategoryChanged + TTL |
| `publicLabelsV3` | Tenant + locale + theme | E.g., 300 seconds | Possible | PublishedConfigChanged |
| `enrollmentLimitV3` | Tenant + policy revision | Required immediately after writer | **No** for sensitive write commands | Policy version/authoritative check |
| `featureSnapshotV4` | Environment + tenant/cohort + revision | Depends on rollout requirement | Usually only within canary bounds | FlagSnapshotPublished |
| `permissionDecision` | Subject + resource + policy epoch | Per security SLO | Usually no | Policy revoke/epoch, source verification |

All numbers in the table are **illustrative examples**, not default thresholds for every system.

### 4.1. What must a contract define?

~~~text
cache family:
  business meaning
  authoritative source
  allowed readers/writers
  identity dimensions (tenant, locale, region, environment)
  schema/version
  hard freshness deadline / minSourceVersion
  update frequency, cardinality, value size
  invalidation events / dependency scope
  fallback when source/cache is unavailable
  impact if stale, monitoring, rollout owner
~~~

**Do not just write “TTL = 5 minutes”** and treat it as a complete policy. TTL is part of the implementation mechanism and does not fully describe correctness.

### 4.2. Early exclusion questions

Do not cache—or design specially—if:

- A permission/payment/inventory decision requires transaction-level fresh data.
- The value contains a secret that cannot be shared across every process under the key scope.
- Configuration changes yet clients cannot detect which version was applied.
- Invalidation load/cost exceeds read benefits.
- Data already resides in process memory with no reason to add a Redis round trip.

## 5. Treating Reference Catalogs as a Snapshot

A request typically uses the **entire category tree**, not just a single label. A versioned snapshot can be cached instead of 1,000 `GET` calls:

~~~json
{
  "schemaVersion": 4,
  "tenantId": 17,
  "locale": "vi",
  "sourceRevision": 1287,
  "loadedAt": "2026-12-01T08:00:00Z",
  "hardExpiresAt": "2026-12-01T08:02:00Z",
  "categories": [
    {"id": 41, "parentId": null, "label": "Technology", "order": 1},
    {"id": 42, "parentId": 41, "label": "Data", "order": 2}
  ]
}
~~~

A snapshot is **a dataset at the same revision**. If the UI needs a tree, caching each node individually can cause mixed states: a parent has been moved while a child still points to the old branch. For tens or hundreds of items, a full snapshot is usually simple. For catalogs with millions of items, you must partition, paginate, and design group-level dependencies.

### 5.1. What are the benefits of snapshots?

- **Internal consistency:** parent/child/order share the same version.
- **One cache lookup** instead of many round trips.
- **Easy atomic replacement** as a whole after publishing.
- **Easy rollback** by selecting a verified revision.
- **Easy testing:** compare against expected snapshots rather than thousands of loose keys.

### 5.2. Snapshots must not be too large

A 20 MiB JSON snapshot can create a big key, GC spikes, and network bursts. For large catalogs, split by tenant/category subtree/locale and configure `maximumWeight` or an admission policy at L1. **The cache unit must match the usage unit and byte limits**, not just entry count.

### 5.3. Do not mutate objects currently read by other threads

~~~java
// Anti-pattern: one thread mutates the list while other threads are reading it.
List<Category> categories = sharedCache.get("t17:vi");
categories.add(new Category(...));
~~~

Prefer **immutable DTOs/lists** and build a new snapshot, then atomically swap the reference in L1. Since Caffeine stores object references, a mutable DTO modified in one place can cause the **cached value to change without invalidation/versioning**.

### 5.4. Category trees have broad dependencies

When moving node 42 to parent 99:

- The entire tenant+locale tree can change.
- Breadcrumbs, counts, and category-based pages/filters can change.
- Cached search/list membership can change if queries rely on subtrees.
- Labels in other locales only change if translations/visibility also change.

Do not assume deleting `category:42` is enough to fix every cached tree/query; you need a dependency map per use case.

## 6. Cache Keys: Which Scopes Affect the Result?

Name keys explicitly:

~~~text
ref-country:v2:standard=iso
category-tree:v4:tenant=17:locale=vi:rev=1287
business-config:v3:env=prod:tenant=17:region=ap-southeast:rev=43
feature-snapshot:v2:env=prod:tenant=17:cohort=A:rev=102
~~~

Do not write:

~~~text
config
categories
features
~~~

in Redis shared across multiple tenants/environments. A generic key can serve tenant A’s configuration to tenant B.

### 6.1. Common dimensions

| Dimension | When to include in key? | Pitfall |
| --- | --- | --- |
| Environment | When cache infrastructure is shared across environments | Dev sees prod flags |
| Tenant | When configuration/catalog varies by tenant | Cross-tenant leak or wrong policy |
| Region/data residency | When sources/regulations/features differ | Applying wrong region |
| Locale | When labels/translations differ | Returning wrong language |
| Audience/role | When representations have different permissions | Bypassing auth on cache hit |
| Schema version | When DTO/codec changes | Deserialization failure during rolling deploy |
| Source revision/generation | When snapshots change upon publish | Reading stale data after commit |

### 6.2. Key canonicalization

Locales `vi_VN` and `vi-VN` may belong to the same representation domain if policy decides to normalize them. Is a set of feature flags ordered or unordered? A config lookup by role can change when role policy changes. Use a typed key factory and test for collisions instead of ad-hoc String concatenation:

~~~java
public record CatalogKey(
    long tenantId,
    String normalizedLocale,
    long revision
) {}

public interface CatalogKeyEncoder {
    String redisKey(CatalogKey key);
}
~~~

### 6.3. Hash tags in Redis Cluster

Hash tags can force multiple keys into the same slot:

~~~text
config:{tenant17}:catalog:vi
config:{tenant17}:feature-flags
~~~

Useful when multi-key operations in the same slot are needed, but it can also easily create a hot slot when one tenant is very large. Do not add the same `{all-tenants}` tag to every key just to simplify Lua; check load/bytes per shard.

### 6.4. Do not put secrets/PII in keys

Redis keys can appear in diagnostics, traces, logs, and command sampling. Do not use raw access tokens, passwords, emails, or sensitive secret IDs in keys. When caching by identity is truly needed, use an opaque, properly scoped identifier and restrict viewing permissions.

## 7. TTL: Physical, Logical, and Hard Freshness Deadlines

Suppose tenant 17’s catalog has a business max age of 120 seconds measured from when the source was verified:

~~~text
T0       source snapshot rev1287 verified, hardExpiresAt=T0+120s
T0+90s   Caffeine local miss, reads Redis L2 snapshot rev1287
T0+120s  hard freshness deadline
~~~

If Caffeine L1 grants a fresh 60-second TTL starting at T0+90s, it can return rev1287 until T0+150s. **This violates the hard age** even though both L1 and L2 have TTLs.

### 7.1. Formula for the adapter

~~~text
remaining = hardExpiresAt - now
effectiveCacheTtl = min(configuredTtl, remaining)

If remaining <= 0:
    do not return cache hit / do not put back
If cache hit:
    check envelope.hardExpiresAt before serving
~~~

With millisecond precision, avoid rounding up in a way that pushes the actual time past the deadline. Clock skew across hosts can cause instances to evaluate age differently; use a trusted clock/safety margin when the contract is strict.

### 7.2. TTL is not invalidation

If an admin publishes catalog rev1288 at T0+10s, snapshot rev1287 is not yet over 120s in age, yet it is **already wrong compared to the new revision**. If the business requires seeing changes within 2 seconds, relying solely on a 120-second TTL is insufficient. You need event/generation/watch mechanisms and contract-compliant revision checks.

### 7.3. Not every configuration tolerates staleness

| Value | Hypothetical max stale example | Handling |
| --- | --- | --- |
| Category label | 30–120s allowed | TTL + event + optional stale-if-error |
| UI ordering | Possibly tens of seconds | Local snapshot/Redis TTL |
| Non-sensitive canary flag | Per rollout SLO | Poll/watch + stable assignment |
| Write-path quota | May require latest | Authoritative validation at write boundary |
| Permission revoke | Per security SLO | Do not trust stale cache without fencing |
| Revoked secret | Not used like a catalog | Secret manager/rotation/revoke protocol |

The ranges above are **for illustration only**; business owner approval is required.

### 7.4. TTL jitter

If 12 JVMs start together and all load the catalog with a 60s TTL, every instance may expire simultaneously. Small jitter helps spread load, **but must not extend the hard deadline past its limit**. For versioned published snapshots, revision-based canary prewarming also helps curb cold misses.

## 8. Caffeine L1: Fast Local Snapshots, Yet Each JVM Holds Its Own Copy

Caffeine fits small, heavily read catalogs well:

~~~java
Cache<CatalogKey, CatalogSnapshot> local = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

A local `GET` avoids a Redis network round trip and reduces QPS to L2. However:

- Each JVM holds **its own copy**; an admin update does not automatically clear all L1 caches.
- `expireAfterWrite` measures from the write into Caffeine, unaware of the source’s `loadedAt`.
- Mutable objects stored in L1 can be modified by another thread outside policy.
- Cold starts, restarts, deployments, and instance autoscaling cause miss bursts.
- `maximumSize` limits entry count, not heap bytes.

### 8.1. Storing immutable snapshots

~~~java
public record Category(long id, Long parentId, String label, int order) {}

public record CatalogSnapshot(
    long tenantId,
    String locale,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt,
    List<Category> categories
) {
    public CatalogSnapshot {
        categories = List.copyOf(categories);
    }
}
~~~

If `Category` is a record with only immutable fields, `List.copyOf` prevents modifying the list. If DTOs contain nested mutable maps/lists, **deep immutability** per contract is required. Do not return a mutable collection and share that reference across all callers.

### 8.2. Local loaders are only single-flight within their own scope

~~~java
CatalogSnapshot value = local.get(
    catalogKey,
    key -> sharedCatalogLoader.load(key));
~~~

`Cache.get(key, mappingFunction)` can coalesce concurrent computation per key **within a single Caffeine instance**, not guarantee a single loader across 12 JVMs. When Redis L2 also misses, there can still be 12 PostgreSQL reads.

### 8.3. L1 can use versioned keys

If the L1 key contains `sourceRevision`, after publishing rev1288 callers use the new key, so rev1287 is not used once every reader knows the current revision. However, if **current revision itself is cached locally** for too long, an instance can continue using rev1287. You need watch/fan-out or TTL/version validation aligned with the freshness SLO.

## 9. Redis L2: Sharing Snapshots, Not Being the Source of Truth

Redis is useful when multiple JVMs need the same catalog/config snapshot and you do not want every instance querying the DB after each local miss.

~~~text
Reader:
    L1 Caffeine -> Redis L2 -> DB/config service

Writer:
    validated update -> DB commit
    -> outbox event -> revision publish/invalidate
    -> L1 fan-out / L2 generation
~~~

### 9.1. Serializers and schema versions

Keep an envelope containing:

~~~json
{
  "schemaVersion": 4,
  "sourceRevision": 1287,
  "loadedAt": "2026-12-01T08:00:00Z",
  "hardExpiresAt": "2026-12-01T08:02:00Z",
  "payload": {"categories": []}
}
~~~

Do not use Java native serialization for public JSON catalogs merely for convenience. Consider JSON/Jackson with a type allowlist, explicit DTOs, and schema evolution; use Protobuf/CBOR/MessagePack when benchmarks prove the benefit. Do not deserialize untrusted Redis data into arbitrary Java types.

### 9.2. Writing value and TTL in one operation

~~~java
redis.opsForValue().set(
    key,
    serializedEnvelope,
    effectiveTtl);
~~~

This example uses `StringRedisTemplate`/`ValueOperations` suited for a `String` serialized value and a `Duration`. Do not run `SET key value` followed by `EXPIRE key 60` as two separate commands, because crashing in between can leave the key living forever.

### 9.3. Redis maxmemory and eviction

A snapshot with a TTL can still be evicted early under memory pressure. Eviction must be treated as a normal cache miss, not as loss of authoritative config. The system needs a fallback/source load budget and Redis memory headroom; do not assume “config has been cached” means it is guaranteed to stay present.

### 9.4. Redis Cluster and hot configuration keys

A `feature-snapshot:global` key read continuously by every instance can become a hot key on one primary. L1 is well suited to absorb hot reads, but must be paired with **version invalidation/freshness**. Randomly replicating a hot key across Redis slots makes atomic publishing and revocation harder and is not a default optimization.

## 10. Spring Cache: Suitable for Simple Catalogs

For public catalogs with simple TTL and scope, annotations can be placed on a **facade**, keeping Redis code out of the domain:

~~~java
@Service
public class CatalogLookupFacade {
    private final CatalogSource source;

    public CatalogLookupFacade(CatalogSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "categoryCatalogV4",
        key = "#tenantId + ':' + #locale",
        unless = "#result == null"
    )
    public CatalogSnapshot get(long tenantId, String locale) {
        return source.loadCatalog(tenantId, locale);
    }
}
~~~

Note:

- The key must contain every dimension that actually affects the result. If the same tenant/locale gets a **new revision**, an event/eviction must remove the old entry or a versioned key must be used.
- `unless` vetoes putting after the method runs; **it does not re-check a stale cache hit**.
- Auth/permissions must be evaluated **before reading a cached value** if the catalog is not truly public.
- `@Cacheable` requires Spring caching to be enabled and the method to be called through a bean proxy; `this.get(...)` within the same class typically bypasses interception.
- `sync=true` on `@Cacheable` is incompatible with `unless` in Spring Cache; do not combine both to prevent stampede and expect it to work.

### 10.1. CacheManager configuration

~~~java
@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    public CaffeineCacheManager catalogLocalCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("categoryCatalogV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats());
        return manager;
    }
}
~~~

This is **one Caffeine CacheManager**. If the application also has a `RedisCacheManager`, explicitly specify `cacheManager`/`CacheResolver` when wiring. Two beans do not automatically form L1→L2.

### 10.2. RedisCacheManager

~~~java
RedisCacheConfiguration catalogConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(90))
        .disableCachingNullValues();

RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .cacheDefaults(catalogConfig)
    .build();
~~~

The illustrative configuration needs to live inside a valid Spring `@Configuration`/factory with serializer, prefix, and per-cache-name TTL explicitly chosen. `entryTtl` is a physical TTL managed by the provider; it **does not automatically enforce the source’s `hardExpiresAt`** and does not automatically propagate invalidation to all Caffeine L1 caches.

### 10.3. CompositeCacheManager is not automatically a multi-tier cache

A standard `CompositeCacheManager` picks a single `Cache` from the managers that have a matching cache name; it **does not automatically perform** Caffeine miss → Redis hit → fill Caffeine. A multi-tier pipeline requires a dedicated service/decorator/cache implementation with explicit semantics for age, version, failure, and invalidation.

## 11. @ConfigurationProperties Differs from Runtime Configuration Caching

Spring Boot example:

~~~yaml
app:
  cache:
    catalog:
      redis-ttl: 90s
      l1-ttl: 30s
      max-local-entries: 5000
~~~

~~~java
@ConfigurationProperties(prefix = "app.cache.catalog")
public record CatalogCacheSettings(
    Duration redisTtl,
    Duration l1Ttl,
    long maxLocalEntries
) {}
~~~

This is **configuration for cache infrastructure**, not the business snapshot `maxSeatsPerUser` edited by an admin in the database. Properties must be registered via `@EnableConfigurationProperties`/appropriate scanning and validated.

### 11.1. application.yml is usually bound at startup

Replacing a YAML file on disk does not mean every `@ConfigurationProperties` Spring bean automatically changes immediately. Dynamic refresh requires a specifically designed and tested mechanism (configuration service, refresh scope, events, hot swap, etc.). Do not invoke `@CacheEvict` and expect values bound into an immutable Java record to update themselves.

### 11.2. Business config has its own lifecycle

~~~text
Admin POST /admin/tenants/17/enrollment-policy
    -> Validate domain rules
    -> Commit DB policy revision=43
    -> Publish ConfigChanged event
    -> Readers obtain snapshot rev43
~~~

Redis/Caffeine is where **business snapshots** are cached, not an ad-hoc mechanism to mutate properties beans. Domain components must know **which snapshot** is being used and its consistency guarantees.

### 11.3. Do not scatter “config name strings” everywhere

~~~java
// Prone to typos and lacks type checking:
int limit = Integer.parseInt(config.get("max-seats-user"));
~~~

Prefer typed DTOs:

~~~java
public record EnrollmentPolicy(
    int maxActiveEnrollments,
    boolean requireVerifiedEmail,
    long sourceRevision
) {}
~~~

Validate `maxActiveEnrollments >= 0`, cross-field relationships, and schema version before publishing. An invalid config snapshot **must not replace the last known good copy** just because an event arrived.

## 12. Layers to Separate When Configuration Changes

~~~mermaid
flowchart TD
    API["Request / command"] --> Auth["Authorization & domain policy"]
    Auth --> App["Application configuration reader"]
    App --> CachePort["Typed ConfigSnapshotPort"]
    CachePort --> L1["Caffeine snapshot cache"]
    L1 --> L2["Redis snapshot cache"]
    L2 --> Source["Authoritative DB / config service"]
    Writer["Admin writer"] --> Tx["DB transaction + outbox"]
    Tx --> Publisher["SnapshotPublished event"]
    Publisher --> Revision["Revision / generation tracking"]
    Revision -.-> L1
    Revision -.-> L2
~~~

An interface describing the intent:

~~~java
public interface TenantConfigPort {
    Optional<ConfigSnapshot> find(long tenantId, String region);
    void invalidate(long tenantId, String region, long minRevision);
}

public record ConfigSnapshot(
    long tenantId,
    String region,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt,
    EnrollmentPolicy enrollment,
    UiConfig ui
) {}
~~~

This is an **API skeleton**; `UiConfig` is a DTO that must be declared. The actual contract must distinguish missing from source/cache errors and specify minRevision/hard freshness. Do not let domain services import `RedisTemplate` or Caffeine to decide business eligibility.

### 12.1. Business policy at the command boundary

In the course enrollment API, the action needs to obtain an `EnrollmentPolicy` that is **sufficiently fresh per the transaction contract**. If quota is decided within a DB transaction, **reading the authoritative policy inside the same transaction or using a validated/fenced policy revision** may be more appropriate than blindly trusting a 30s L1 cache.

### 12.2. Caching config does not turn it into a feature decision

A snapshot flag `newEnrollmentFlowEnabled=true` is data; deciding which users receive the rollout also requires:

- Environment/tenant scope.
- Stable actor/cohort assignment.
- Dependency flags and schema compatibility.
- Kill-switch override with verified visibility.
- Independent permission/authentication checks.

Do not write “flag true = user is allowed to pay” when permissions are a separate security rule.

## 13. Publish Consistent Snapshots, Not Loose Individual Keys

Suppose enrollment configuration has two dependent attributes:

~~~text
rev42:
  maxActiveEnrollments = 10
  requireVerifiedEmail = false

rev43:
  maxActiveEnrollments = 3
  requireVerifiedEmail = true
~~~

An update workflow using two separate commands:

~~~text
SET config:maxActiveEnrollments 3
SET config:requireVerifiedEmail true
~~~

can cause a reader to observe the combination **max=3, requireEmail=false**, which was never approved. Both individual values look valid, yet **the overall policy is inconsistent**.

### 13.1. A whole configuration unit

~~~json
{
  "tenantId": 17,
  "schemaVersion": 3,
  "sourceRevision": 43,
  "publishedAt": "2026-12-05T08:00:00Z",
  "enrollment": {
    "maxActiveEnrollments": 3,
    "requireVerifiedEmail": true
  },
  "ui": {
    "showNewEnrollmentBanner": true
  }
}
~~~

If the snapshot is small, store an immutable value per revision and publish a pointer to the new revision:

~~~text
config-snapshot:v3:t17:rev42 -> immutable snapshot 42
config-snapshot:v3:t17:rev43 -> immutable snapshot 43
config-current:v3:t17 -> 43
~~~

Readers read the revision **once**, then fetch the entire value belonging to that revision. **Do not mix the enrollment section from rev43 with UI from rev42** if components have internal dependencies. If the rev43 pointer can be read before the rev43 blob is ready, unexpected misses will appear; the publisher must write the blob **before** announcing the pointer and include retry/validation.

### 13.2. Safe publish order

~~~mermaid
sequenceDiagram
    participant Admin as Admin writer
    participant DB as DB + outbox
    participant Pub as Config publisher
    participant Redis as Redis
    participant JVM as JVM readers
    Admin->>DB: Validate, save rev43 + outbox in 1 transaction
    DB-->>Admin: COMMIT succeeded
    DB->>Pub: ConfigSnapshotPublished rev43
    Pub->>Redis: PUT immutable snapshot rev43 with appropriate TTL
    Redis-->>Pub: Ack
    Pub->>Redis: Advance current pointer if rev43 is newer
    Redis-->>Pub: Ack
    Pub-->>JVM: Notify rev43 / invalidate local pointer
    JVM->>Redis: Read current rev43 and snapshot rev43
~~~

The diagram illustrates **logical flow**; it does not imply DB, Redis, and all JVMs update atomically. You must define the propagation SLO, retries, polling reconciliation, and how readers handle a case where the new pointer appears before the blob can be loaded.

### 13.3. Atomic swap in the JVM

Inside one process, hold a single reference to the **entire immutable snapshot**:

~~~java
public final class TenantConfigHolder {
    private final AtomicReference<ConfigSnapshot> current =
        new AtomicReference<>();

    public ConfigSnapshot current() {
        return current.get();
    }

    public void apply(ConfigSnapshot candidate) {
        if (!validate(candidate)) {
            throw new IllegalArgumentException("Invalid config snapshot");
        }

        current.updateAndGet(old ->
            old == null || candidate.sourceRevision() > old.sourceRevision()
                ? candidate
                : old);
    }
}
~~~

`validate(candidate)` is a business function that needs implementation; the example does not yet cover multiple tenants in one holder or how to load when no snapshot exists yet. `AtomicReference` ensures threads within **one JVM** see either the whole old snapshot or the whole new snapshot, never half-old half-new; it **does not synchronize 12 JVMs** with one another.

### 13.4. Do not use arbitrary versions for greater/less comparisons

If a revision is a UUID/random hash, the `>` operator cannot tell which version is newer. For rollbacks, there are two distinct concepts:

- **Release revision/epoch:** a monotonic number stating which publish is newer.
- **Payload version:** the content version to restore, which may be an older snapshot.

For example, rolling back to payload rev42 while publishing **epoch44**:

~~~text
Current epoch: 43 -> 44
epoch44 payload = verified content from rev42
~~~

If you directly lower the current pointer 43 → 42, a late consumer processing event 43 could revert the system back to the faulty configuration. **Rolling back content should not mean rolling back publish ordering**.

## 14. Updating from the DB: After-Commit, Outbox, and Fan-Out

A configuration change requires verifying the administrator and recording an audit trail:

~~~text
BEGIN DB transaction
  Validate actor permissions and configuration schema
  Read old snapshot/revision with concurrency control
  Compute new snapshot, revision = old + 1
  UPDATE config / INSERT new immutable revision
  INSERT outbox ConfigPublished(eventId, tenant, oldRev, newRev)
COMMIT

Outbox publisher:
  publish event (may retry/duplicate)

Cache consumer:
  publish new snapshot / advance version
  notify L1 invalidation / local swap
  record ack + lag
~~~

### 14.1. Why not invalidate before commit?

~~~mermaid
sequenceDiagram
    participant W as Admin writer
    participant DB as DB
    participant Cache as Redis/L1
    participant R as Reader
    W->>Cache: DEL config before commit
    R->>Cache: MISS
    R->>DB: Read old revision 42
    R->>Cache: Put rev42 with new TTL
    W->>DB: COMMIT revision 43
    Note over Cache: Old rev42 may live longer than expected
~~~

Pre-commit eviction can cause a reader to reload the old configuration and cache it. **After-commit invalidation** reduces this race, though it does not by itself eliminate a loader that started before commit and finished after commit.

### 14.2. Outbox provides durability, not magic instant consistency

An outbox enables recovery when the writer crashes after commit but before sending the event. It does not guarantee all JVMs see the new version **at the exact same instant**, because queues/networks/retries introduce delay. For policies with a 2-second limit, you must measure commit-to-observed lag and fail/validate appropriately when the threshold is exceeded.

### 14.3. Event idempotence and ordering

~~~text
Received: rev43, rev43 (duplicate), rev42 (late), rev44
Expected current: 44
~~~

Consumers must not “apply rev42” after rev43 has already been applied. Use an ordered target revision/epoch from an authoritative source, atomic advance if greater than current, or reconciliation. If the publisher uses multiple partitions, ordering **per tenant/config family** must be designed; a standalone UUID `eventId` supports deduplication but does not indicate which version is latest.

### 14.4. Lost events or Redis reset

If Redis loses the `config-current:t17` key and reinitializes the revision back to 1, old cached revision-1 snapshots still within TTL risk being reused. Fetch revisions from the authoritative DB/config service or use non-colliding epochs/tokens, namespace versions, and reliable restore/reseed procedures. **The cache is not the sole keeper of change ordering**.

### 14.5. What should an event contain?

Prefer events with:

~~~json
{
  "eventId": "cfg-evt-774",
  "tenantId": 17,
  "configFamily": "enrollment",
  "newRevision": 43,
  "committedAt": "2026-12-05T08:00:00Z",
  "schemaVersion": 3
}
~~~

Consumers can load the snapshot from the authoritative store by version. Do not push plaintext secrets, private keys, or unnecessary sensitive payloads onto the event bus/logs. If an event carries the full config, evaluate read permissions, retention, encryption, and data minimization.

## 15. Stale Fill: An Old Loader Must Not Overwrite a New Snapshot

~~~mermaid
sequenceDiagram
    participant R as Loader R
    participant DB as DB / read replica
    participant W as Writer W
    participant Redis
    R->>DB: Read rev42 (old snapshot)
    W->>DB: COMMIT rev43
    W->>Redis: Bump current revision 43
    DB-->>R: rev42
    R->>Redis: SET config rev42 after event
    Note over Redis: May revive old version if key is unversioned
~~~

If the cache key is `config:t17`, a late `SET` can overwrite rev43 with rev42. If the key includes the revision and the publisher only advances the pointer, loader rev42 can write **key rev42** while readers using pointer rev43 will not select it. Still, you must handle:

- JVMs holding pointer rev42 locally for too long.
- Loaders reading from a **lagging replica** yet writing under key rev43.
- Invalidation events arriving late after commit.
- Source snapshots lacking a trustworthy revision.

### 15.1. Versioned immutable entries and current pointers

~~~text
Loader reads current=42, queries source snapshot 42.
Writer publishes current=43.
Loader is only allowed to write entry key revision=42.
New readers get current=43 so they do not reuse entry revision=42.
~~~

**Do not rewrite the key to current revision 43 at put time** for a previously computed result. Bind the source value to its own revision.

### 15.2. CAS on an empty key still has a gap

`SET key value NX` only prevents overwriting if the key currently exists. After invalidation deletes the key, an old loader can still `SET` rev42 into the empty key. You need an **authoritative generation/minVersion fence** or immutable versioned keys; a null key does not prove an old source revision is allowed to be published.

### 15.3. Replica lag can pollute a new version

~~~text
T0 Source primary COMMIT rev43.
T1 Redis pointer current=43.
T2 Loader sees current=43, queries read replica still at rev42.
T3 Loader SETs snapshot rev42 under key "rev43".
~~~

This is a serious bug: the key looks like the right revision, while the content is stale. The adapter must verify `snapshot.sourceRevision >= requiredMinRevision` upon publish; the source reader can route to primary/wait for the replica to reach the commit watermark, or reject the fill. Do not substitute query time or Redis SET time for `sourceRevision`.

### 15.4. Atomic conditional publish

If Redis is used to manage pointers and snapshots in the same slot, a Lua script/Redis Function can be designed to atomically check revision and advance the pointer within **Redis**, aligned with the key namespace policy. However, a Redis script does not create a cross-PostgreSQL transaction; if version is authoritative, reconcile against the source after failover/restore. On Redis Cluster, keys used in the same atomic operation must satisfy slot placement rules.

### 15.5. Measuring stale fill

Create a metric `config_stale_publish_rejected_total`, with bounded labels (cache family, tier, reason), without logging full payloads or millions of tenant IDs. A high rejection count is not necessarily an error: it can also show that invalidation races were successfully blocked.

## 16. Runtime Configuration and Feature Flags: Do Not Mix Snapshots with Permissions

A feature flag might look like:

~~~json
{
  "flag": "new-course-checkout",
  "environment": "prod",
  "tenantId": 17,
  "rolloutPercent": 10,
  "killSwitch": false,
  "revision": 102
}
~~~

Readers need to decide who falls into the 10% **consistently** across requests/instances:

~~~text
bucket = stableHash(flagId, tenantId, stableSubjectId) mod 10000
enabled = !killSwitch && bucket < rolloutPercent * 100
~~~

This is pseudocode; the hash should have a stable algorithm/seed version, rather than using randomness on every request. If each JVM computes it differently or with different context, users may see the feature flicker on and off.

### 16.1. Flags do not replace authorization

`checkoutEnabled=true` means the UI/flow may use the feature, **not** that the user is authorized to pay, access a course, or bypass compliance checks. Permissions must be verified by an independent business/security policy, even when a cached flag reports enabled.

### 16.2. Kill switches require a different contract than UI labels

If an admin turns off a broken feature and expects it to take effect within 2 seconds, a 60-second L1 TTL is insufficient unless there is an immediate watch/poll mechanism, forced validation, or bypass when a flag is in emergency state. For safe kill switches, you need a monitored propagation/ack path and **stop condition**. Do not claim “global off immediately” when the system only has eventual events.

### 16.3. Whole-unit flag snapshots

Dependent flags (A requires B, new UI requires new serializer) must be published under the same **revision snapshot** or dependency version. Do not let an instance enable A before loading code/schema B. Consider gradual rollout, canary, schema compatibility, and rollback with a new epoch.

### 16.4. Defaults when flags cannot be read

Choose based on risk:

- A public banner: default off may be fine.
- A new checkout flow: default off may be safe to avoid untested flows.
- A flag meant to **disable a dangerous feature**: an old default of “on” can be unsafe.
- An authorization policy: do not default to allow just because the config service timed out.

Fallback policies must be approved by domain/security owners and tested, not hardcoded to `false` or `true` for all errors.

## 17. Sensitive Data, Secrets, and Security Policies

Public reference catalogs usually fit shared Redis. **Secrets and security policies** should not automatically go through the same pipeline:

- Secrets must be managed via secret manager/KMS, ACLs, rotation, and log redaction.
- Do not write access tokens, private keys, or connection passwords into shared Redis just to “boost hit rate”.
- If an SDK/secret manager has a supported local credential cache, it must obey TTL/rotation/revocation and restrict process access.
- Do not put secrets in cache keys, ETags, event payloads, metric labels, or stack traces.
- Per-user/role/resource authorization decisions have their own freshness SLO; a cache miss or config timeout does not grant access.

### 17.1. Configuration caching can cause cross-tenant leaks

Incorrect example:

~~~java
@Cacheable(cacheNames = "tenantSettings", key = "'settings'")
public TenantSettings settings(long tenantId) {
    return source.loadTenantSettings(tenantId);
}
~~~

The fixed key `settings` causes tenant B to receive A’s settings. Fix the key to include at least tenant and any required region/projection/version; also check authorization **before a cached method hit**, not solely inside the `@Cacheable` method.

### 17.2. Public catalogs can still carry private details

A category catalog can differ across tenant A/B, locale vi/en, or license tier. “Catalog” does not default to “public to everyone”; classify audience and permissions before deciding keys and cache tiers.

### 17.3. Do not cache invalid-schema configuration

If a new deployment cannot read a schema v5 snapshot, do not silently fall back to an incompatible v4. You may keep last known good only when **schema compatibility and business fallback policy** permit; otherwise, fail with a clear error, keep audit logs, and alert.

## 18. When Redis or the Config Source Fails: Disciplined Fallback

Outcomes to distinguish:

~~~text
CACHE_HIT_VALID
CACHE_MISS
CACHE_HIT_EXPIRED_OR_WRONG_REVISION
CACHE_UNAVAILABLE
SOURCE_NOT_FOUND_CONFIRMED
SOURCE_UNAVAILABLE
CONFIG_SCHEMA_INVALID
AUTHORIZATION_DENIED
~~~

A `RedisConnectionFailureException` is not `SOURCE_NOT_FOUND_CONFIRMED`. A DB timeout response is not a default configuration. Do not catch every exception and construct a `new Config(maxSeats=10)` with no provenance.

### 18.1. Last known good (LKG)

A validated LKG can help serve **UI labels/settings** when the config service fails, if the business allows bounded staleness. Every LKG should carry:

~~~text
lastKnownGood:
  sourceRevision
  verifiedAt / loadedAt
  hardExpiresAt
  schemaVersion
  signature/checksum if needed
  owner / tenant / region
~~~

Do not grant a fresh TTL every time LKG is used: doing so can extend staleness indefinitely across restarts. LKG usage must be measured and alerted on.

### 18.2. Stale-if-error does not apply to everything

~~~text
Catalog label 20s stale during DB outage:
    may be acceptable if UI policy allows.

Write quotas, checkout prices, revoked permissions:
    never serve stale simply because the source failed.
~~~

Especially when backend caches are checked after authorization, ensure security controls continue functioning when the configuration source is unavailable.

### 18.3. Do not turn a Redis outage into a DB outage

If 12 JVMs simultaneously detect Redis is unavailable and all switch to querying PostgreSQL on every request, the source can be overwhelmed. You need:

- Measured short timeouts, bounded retries, and circuit breakers.
- Local single-flight and bulkheads for source reloads.
- Local LKG only within the policy-allowed window.
- Load shedding or fail closed for operations that cannot be verified.
- Testing **cluster-wide Redis loss**, not just a single instance.

### 18.4. Negative caching

A confirmed non-existent lookup like `categoryId=999` can be negative-cached briefly to reduce DB QPS. However, creating category 999 requires invalidation; replica lag can return false negatives. Do not cache timeouts/503s as NOT_FOUND, and do not use a long TTL for negative runtime configuration lookups.

## 19. Cache Stampede, Preloading, and Warming

Catalogs read on almost every request can become **hot keys**. At startup or global invalidation, instances miss together:

~~~mermaid
flowchart LR
    A["JVM 1"] --> Redis["Redis L2 miss"]
    B["JVM 2"] --> Redis
    C["JVM 3"] --> Redis
    Redis --> DB["Config DB / service"]
    DB --> Cost["Increased connection pool wait / p99"]
~~~

### 19.1. Selective preloading

Do not preload all tenants, all locales, and all flags if cardinality is very high. Prioritize **top tenants/active regions** and snapshots required before serving traffic, with concurrency limits and version validity checks. If the business requires ready-only-after-config-loaded, startup health/ready gates must reflect that exact contract.

### 19.2. Warming differs from reload

- **Preload:** load before requests arrive to reduce cold misses.
- **Refresh:** update the active snapshot per revision/policy.
- **Reload:** fetch again from source on change/timeout.
- **Post-deploy warm-up:** populate hot keys into L1/L2 in a bounded way.

Do not load Redis from an old replica and mark “rev43 ready” when the actual snapshot is still rev42.

### 19.3. Caffeine coalescing

~~~java
CatalogSnapshot snapshot = localCache.get(
    key,
    k -> redisOrSourceLoader.load(k));
~~~

This can avoid multiple loaders for the same key **within one JVM**, but it is not a distributed lock. Multiple JVMs can still miss Redis simultaneously. When cross-JVM coalescing is needed, consider distributed leases/tokens/fencing; do not use `SET lock NX PX` followed by unconditional `DEL`, because a previous owner can delete a new owner’s lock.

### 19.4. Jitter and refresh-ahead

For catalogs with a 120s TTL, jitter can spread expiration times and refresh-ahead reduces simultaneous misses. However, new refreshes **must be validated for schema, `sourceRevision`, and hard deadline**, never overwriting a new snapshot with a slow read replica or extending stale LKG.

## 20. Capacity, Performance, and Cost

A 24 KiB category snapshot cached across 12 JVMs for 3,000 tenant+locale combinations:

~~~text
Max L1 entries in example = 12 × 3,000 = 36,000
Estimated raw payload    = 36,000 × 24 KiB
                         = 864,000 KiB ≈ 843.75 MiB
~~~

This is only **payload bytes**, excluding object headers, strings, arrays, map overhead, and JVM cache bookkeeping. If Caffeine stores deserialized object graphs, heap usage can be considerably larger. Do not choose `maximumSize=3000` just assuming “36,000 entries is small”.

### 20.1. Distinguishing size metrics

~~~text
logical object size (Java heap)
serialized bytes (JSON/CBOR/Protobuf)
Redis MEMORY USAGE key (server object overhead)
wire bytes (protocol/TLS/compression)
~~~

Caffeine L1 may store DTOs and consume heap/GC, while Redis L2 stores bytes plus key overhead and replication/persistence overhead. Compressing JSON can reduce network/Redis bytes but increases decode CPU, p99 latency, and allocations.

### 20.2. Weigher instead of entry count

If snapshot sizes vary widely by tenant:

~~~java
Cache<CatalogKey, CatalogSnapshot> local = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((CatalogKey k, CatalogSnapshot v) -> {
        long bytes = Math.max(1L, estimateBytes(v));
        return (int) Math.min(bytes, (long) Integer.MAX_VALUE);
    })
    .build();
~~~

`estimateBytes(v)` is an application-implemented size estimator returning `long`. Caffeine requires `weigher` to return `int`, so the example caps large values at `Integer.MAX_VALUE`. Caffeine weight is an **estimated/weight-based admission limit**, not an exact measurement of Java retained heap; weight limits alone do not guarantee the JVM will not OOM. Do not perform expensive serialization inside the hot-path weigher if overhead is high.

### 20.3. Measuring against real workloads

Compare scenarios:

| Scenario | Potential benefit | Cost/risk |
| --- | --- | --- |
| No cache | Always reads source, simple consistency | High DB/config service QPS |
| Caffeine L1 | Very low RTT, reduces Redis load | JVM heap and per-instance staleness |
| Redis L2 | Shared snapshots, easier multi-instance coordination | Network/serialization, Redis hot keys |
| L1 + L2 | Fast local hits, shared fallback | Two TTLs and complex invalidation |
| Static immutable snapshot bundled with release | No runtime DB needed for standard data | Data updates may require deploy |
| Versioned publish + warming | Clear consistency/rollout | Epoch tracking, memory churn, event lag |

Evaluate using p50/p95/p99, L1/L2 hit ratio, source QPS, heap/GC, Redis CPU/memory, event lag, and freshness violations—not just cache entry counts.

## 21. Which Caches Are Affected When a Category Changes?

For example, category 42 of tenant 17 is relabeled, reparented, or hidden:

| Mutation | Object/detail cache | Category tree | Search/filter/page | Business configuration |
| --- | --- | --- | --- | --- |
| Rename Vietnamese label | `category:42:vi` | Tree `t17:vi` | Search by label, sort by label | Not necessarily |
| Move parent 41 → 99 | Category detail | Trees for all affected locales | Queries on subtrees c41 and c99 | May affect category-based rules |
| Set hidden=true | Category detail | Public tree | Public search/list/count | Related feature/policy scope |
| Delete category | Detail deleted/negative | Tree | Membership, count, facets | Default/allowed category relations |
| Add English translation | `category:42:en` | Tree `t17:en` | Search by locale en | Not necessarily |
| Change logo CDN URL | Logo projection | Tree/list if URL included | May affect UI asset keys | No |

**A catalog mutation does not only invalidate detail caches**. If category is a filter predicate, membership changes affect query result caching. If the category tree has nested children, moving a parent changes breadcrumbs/subtrees as well as subtree-based queries.

### 21.1. Map dependencies before writing evict logic

~~~text
CategoryChanged(t17, id42, oldParent41, newParent99, revision1288)
  -> category-detail t17/42
  -> category-tree t17/locale*
  -> category-subtree t17/41 and t17/99
  -> search/list/count if membership/visibility changed
  -> L1 listeners / L2 group generation
~~~

`locale*` in the diagram is logical notation for the set of locales to update, **not a `KEYS category:*` scan command in production**. In implementation, use group generations/registries or a bounded managed set of locales.

### 21.2. Before and after state

If a category moves from parent 41 to 99, **both the old and new groups** must be invalidated. A writer emitting only `CategoryUpdated(id42)` without the old parent can miss subtree 41. Events should include changed fields / old+new group identifiers, or consumers should fetch an exact transactional change record.

### 21.3. Do not build an unbounded dependency index

A reverse index `category42 → every query key` can blow up across filters/sorts/pages/locales. With many query variants, group generation per tenant/category may be more feasible. However, **overly coarse generation** (system-wide) causes a single label edit to trigger miss storms across all tenants. Pick granularity from workloads and the mutation graph.

## 22. Inherited and Overridden Configuration

Many SaaS platforms follow an override hierarchy:

~~~text
global default
  -> region override
    -> tenant override
      -> feature/cohort override
~~~

For example:

~~~text
global.enrollment.maxActive = 10
region=eu.enrollment.maxActive = 8
tenant=17.enrollment.maxActive = 3
~~~

Tenant 17’s effective value is 3, yet if tenant 17 removes its override, the result reverts to 8 or 10 depending on region. A cache key containing only `tenant=17` is insufficient if the result also depends on region/feature context; the cached copy must also carry dependency revisions of the relevant inheritance layers.

### 22.1. Cache raw layers or effective snapshot?

| Approach | Pros | Risks |
| --- | --- | --- |
| Cache each raw layer | Defaults can be reused | Multiple GETs and risk of mixing revisions |
| Cache effective per-tenant snapshot | One GET, application uses directly | Global changes invalidate many tenants |
| Effective snapshot keyed by dependency revisions | Key automatically changes when dependencies change | Requires reading/knowing revisions of multiple layers |

If the business requires **an atomic policy**, effective per-tenant caching should preserve a dependency vector:

~~~json
{
  "tenantId": 17,
  "effectivePolicy": {"maxActive": 3},
  "dependencies": {
    "globalRevision": 20,
    "regionRevision": 12,
    "tenantRevision": 43
  }
}
~~~

When a global default changes yet tenant 17 has a complete override, invalidating `maxActive` for that tenant might be unnecessary. However, optimizing this accurately requires knowing **which field overrides which field**. When unsure, invalidate broadly within budget, then measure.

### 22.2. “Unset” differs from “explicit null”

In a multi-layer system, `missing override` may mean “inherit”, whereas `explicit null` may mean “disable/clear value”. Cache serializers/DTOs must preserve this distinction clearly, without defaulting both to null.

### 22.3. Config releases may need to validate all effective values

For example, a tenant sets `maxActiveEnrollments=3` while a new global config sets `minActiveEnrollments=5`. Each layer alone might look valid, yet **the effective snapshot is invalid**. Publishers must validate cross-field dependencies after merging, not publish a snapshot simply because both raw versions parse cleanly.

## 23. An Explicit Spring Service Design

For simple catalogs, `@Cacheable` may suffice. For policies requiring a consistent revision, a more controlled service/port is needed.

### 23.1. Request and result DTOs

~~~java
public record ConfigQuery(
    long tenantId,
    String region,
    Long requiredMinRevision,
    boolean strongConsistency
) {}

public record VersionedConfig(
    ConfigSnapshot snapshot,
    long publishedEpoch,
    long sourceRevision,
    Instant verifiedAt,
    Instant hardExpiresAt
) {}

public interface ConfigSource {
    VersionedConfig loadAtLeast(ConfigQuery query);
}

public interface ConfigCache {
    Optional<VersionedConfig> find(ConfigQuery query);
    void put(ConfigQuery query, VersionedConfig value);
    void invalidate(long tenantId, String region, long epoch);
}
~~~

A production implementation also needs a typed error model, tracing, an authoritative revision service, and schema compatibility. This is an example **contract** design, not an assumption that every DB provides a `loadAtLeast` snapshot API.

### 23.2. Application read path

~~~java
public final class ConfigReadService {
    private final ConfigCache cache;
    private final ConfigSource source;
    private final Clock clock;

    public ConfigReadService(
            ConfigCache cache, ConfigSource source, Clock clock) {
        this.cache = cache;
        this.source = source;
        this.clock = clock;
    }

    public VersionedConfig read(ConfigQuery query) {
        if (!query.strongConsistency()
                && query.requiredMinRevision() == null) {
            Optional<VersionedConfig> hit = cache.find(query);
            if (hit.isPresent()
                    && clock.instant().isBefore(hit.get().hardExpiresAt())) {
                return hit.get();
            }
        }

        VersionedConfig fresh = source.loadAtLeast(query);
        if (clock.instant().isBefore(fresh.hardExpiresAt())
                && !query.strongConsistency()) {
            cache.put(query, fresh);
        }
        return fresh;
    }
}
~~~

**Important:** this is an illustrative policy-flow skeleton and **is not enough to guarantee** last-published-epoch, distributed invalidation, or stale-fill prevention: the `cache.find/put` adapter must validate the current authoritative epoch; the source must return a sufficiently fresh revision, publishing must be fenced, and concurrent loads must be bounded. A production implementation needs error handling, read-version validation, and stale-gap testing.

### 23.3. Why not take role from a self-declared caller parameter?

For permission-dependent config, query scope must be built solely from **verified identity/security context**. Client-supplied `tenantId=17` does not prove permission to read tenant 17’s configuration. Authorization must run on a path always executed before a cache hit, or the cache must contain only truly public data.

### 23.4. Source revision is not “load timestamp”

If a read replica is at rev42 while the DB primary committed rev43, `verifiedAt=now` does not prove rev42 is fresh enough. `loadAtLeast` must verify the revision/watermark from an authoritative source; if unsatisfied, return a consistency-not-satisfied outcome instead of stamping a fake rev43 onto the envelope.

### 23.5. Testing Spring proxies

When using a `@Cacheable` facade, `this.get(...)` in the same bean typically bypasses the caching interceptor. Tests must call through the Spring-managed bean/proxy and verify source calls; if logic spans multiple steps/generations, an explicit service is usually easier to reason about than annotations.

## 24. Governing Configuration Publishing, Rollout, and Rollback

A configuration change can be as critical as a code deployment. A runbook should cover:

1. **Draft:** prepare new config without affecting runtime.
2. **Validate:** schema, cross-field invariants, tenant/region permissions, dependency compatibility.
3. **Approve:** authorized reviewer, auditing who/what/why.
4. **Persist:** new immutable version and outbox in the same DB transaction.
5. **Canary:** one tenant/cohort or a traffic percentage with stable assignment.
6. **Publish:** advance epoch/pointer, notify/invalidate L1/L2.
7. **Observe:** propagation lag, p99, errors, business KPIs, rollback thresholds.
8. **Rollback:** publish a **new epoch** pointing to the verified old payload; do not arbitrarily decrement revisions.
9. **Reconcile:** periodically compare cache/reader revisions against authoritative current.

### 24.1. Do not treat cache invalidation as successful publish

If an event was sent yet JVM B lost connectivity and remains on rev42, the publish has not met rollout goals if the system requires switching to rev43 within 2 seconds. Track **ack/revision heartbeats** per instance/cohort or accept an explicit eventual window. Do not rely on a “Redis DEL succeeded” log to conclude every reader has updated.

### 24.2. Separate data rollout from code rollout

If config rev43 requires JSON schema v5 fields while old code only understands v4, publishing data before compatible code can break many instances. Strategy:

~~~text
Phase 1: Deploy readers supporting both v4 and v5.
Phase 2: Canary publish config schema v5.
Phase 3: Expand; monitor readers and source QPS.
Phase 4: Stop writing schema v4 once old clients drain.
Phase 5: Cleanup old keys per TTL and runbook.
~~~

Versioned keys/schemas do not handle backward compatibility automatically; you need **contract tests** across both old and new readers during rolling deploys.

### 24.3. Do not let a rollback reopen a security-disabled feature

A rollback “back to config v42” can accidentally bypass a kill switch or deny policy issued in v43. Release managers must classify **which payload rollbacks are permitted**, keep security overrides/epochs independent, and test invariant constraints.

## 25. Metrics and Operational Signals

| Suggested metric | Meaning | Question |
| --- | --- | --- |
| `catalog_cache_hit_total` | L1/L2 hits | Is source QPS avoided? |
| `catalog_cache_miss_total` | Misses by family | Do TTL/publishes cause bursts? |
| `config_snapshot_age_seconds` | Source age on response | Exceeding hard age? |
| `config_current_revision` | Active revision per cohort | Which instances are lagging? |
| `config_published_revision` | New authoritative revision | Is there propagation lag? |
| `config_propagation_lag_seconds` | Commit → revision observed | Meeting rollout SLO? |
| `config_stale_publish_rejected_total` | Old loaders rejected | Are races occurring? |
| `config_snapshot_validation_fail_total` | Invalid payloads | Schema/merge issues? |
| `config_source_load_total` | DB/config service reads | Is cache effective? |
| `config_source_load_duration_seconds` | Source load p95/p99 | How expensive is the cold path? |
| `cache_payload_bytes` | Value size distribution | Big snapshots? |
| `caffeine_evictions_total` | L1 pressure | Are maxSize/weight appropriate? |
| `redis_used_memory_bytes` | Memory budget | Is config cache growing unbounded? |
| `redis_cache_errors_total` | Timeout/connection failures | Fallback storm occurring? |
| `outbox_publish_lag_seconds` | Event backlog | Are invalidations missed? |
| `config_lkg_used_total` | Fallback frequency to old copy | Masking source failures too long? |
| `config_read_bypassed_total` | Strong reads bypassing cache | Interpreting cache hit ratio properly? |
| `api_request_duration_seconds` | Endpoint p95/p99 | Are users benefiting? |
| `db_pool_wait_seconds` | Source pool pressure | Is Redis outage spilling to DB? |
| `security_policy_stale_violation_total` | Security freshness violations | Incident needed? |

Metric names are **illustrative**; Spring, Redis, and Caffeine do not provide all of them out of the box. Metrics for revisions, propagation lag, source watermarks, and security freshness typically must be instrumented in the application/event layer.

### 25.1. Compute hit ratio only over actual lookups

~~~text
Cache hit ratio = cache hits / (cache hits + cache misses)

Source avoidance rate = requests not needing source call / total requests
~~~

Strong reads intentionally bypassing the cache **should not be counted as cache misses** when no lookup occurs; also report eligibility/bypass rate. A 99% hit ratio over 1% of requests may yield little overall benefit.

### 25.2. Do not put full tenant/keys in metric labels

Millions of tenant IDs, configuration keys, or subject IDs cause high cardinality and can leak sensitive data. Aggregate by bounded cache family, tier, status, region class, payload bucket, and revision cohort; investigate hot keys using sampled/masked tracing with RBAC.

### 25.3. Alert on SLOs, not just TTL

For example:

~~~text
Alert if:
  - revision drift between readers and authoritative source exceeds propagation budget
  - config snapshot hard age is violated
  - source QPS/DB pool wait rises during Redis outage
  - cache stale-fill rejects spike alongside p99
  - schema validation fails during rollout
  - security kill switch propagation misses target
~~~

Do not apply fixed thresholds across every application; thresholds must reflect tenant profile, traffic, hardware, and risk category.

## 26. Test Matrix: Reference Data and Runtime Config

| Case | Setup | Required outcome |
| --- | --- | --- |
| Static reference release | Country code v2 → v3 | Correct key/schema version |
| Category rename | Only Vietnamese label changes | Related tree/search caches invalidated |
| Category move | parent 41 → 99 | Both old/new subtrees correct |
| Category hidden | visible → false | Public lists retain no stale entry |
| Locale isolation | t17:vi vs t17:en | No wrong-locale label returned |
| Tenant isolation | Tenants 17/18 same ID | No cross-tenant config sharing |
| Schema evolution | Readers v4/v5 running concurrently | No deserialization failures or misreads |
| Nested immutable DTO | Caller attempts to mutate list/map | Cached snapshot remains unmutated |
| Config partial update | max=3, verifiedEmail=true | Never observe mixed half-rev42/rev43 |
| Config invalid payload | Negative maxActive | Rejected from publish; valid snapshot retained |
| Config inheritance | Global/region/tenant overrides | Effective value follows precedence |
| Override removed | Tenant deletes custom max | Falls back properly to region/global |
| Feature rollout 10% | Multiple JVMs/same subject | Stable assignment |
| Kill switch | Emergency flag off | Applied within security propagation budget |
| Authorization on hit | User loses access while cache holds value | Auth is not bypassed |
| Secret rotation | New credential/revoked old | No public secret cache used |
| Redis SET + TTL | Writer crashes mid-operation | No immortal keys from split SET/EXPIRE |
| Cache eviction | Redis maxmemory triggered | Misses handled safely within source budget |
| Local cache expiry | L1 30s, hard deadline 5s left | Not served past hard deadline |
| Caffeine multi-JVM | JVM B misses invalidation | TTL/watch/fencing protects SLO |
| Source replica lag | pointer rev43, replica rev42 | rev42 is not cached under rev43 |
| Stale fill | Loader rev42 arrives after publish rev43 | Does not overwrite current |
| Event duplicate | rev43 received twice | No rollback, no bump explosion |
| Event reordering | rev44 arrives before rev43 | Keeps 44 |
| Redis generation reset | Old pointer restored | Stale snapshot not reused |
| DB rollback | Writer fails | Uncommitted revision not published |
| Outbox crash | Crash after DB commit | Event replayed after restart |
| Source timeout | Config source unresponsive | Error not turned into default/NOT_FOUND |
| Missing config | Source confirmed absent | Separate fallback/negative contract |
| Last known good | Source down 30s | Stale served only within allowed window |
| Redis outage | 12 JVMs all cache miss | DB bulkhead and API SLO controlled |
| Stampede | 200 concurrent reads same key | Local coalescing/source budget |
| Large snapshot | 20 MiB value | Heap/network bounded, avoid hot big key |
| Spring self-invocation | `this.cachedMethod()` | Detect annotation bypass |
| Multiple CacheManagers | Caffeine + Redis | Explicit manager selection, no false multi-tier |
| Rollback | Payload v42 published at epoch44 | Pointer not lowered to 42 |

### 26.1. Concurrency test with barriers

~~~text
T0: Loader A reads revision 42 from replica, then pauses before cache put.
T1: Writer commits revision 43 and outbox event.
T2: Consumer publishes snapshot 43, advances current pointer.
T3: Reader B uses revision 43.
T4: Allow loader A to resume put.

ASSERT:
  - A does not overwrite rev43 pointer or snapshot with rev42.
  - New readers do not use rev42 entry when rev43 is required.
  - L1 does not keep old pointer beyond freshness window.
  - DB QPS and API p99 remain within SLO.
~~~

Do not rely on arbitrary `Thread.sleep(10)` as proof; use latches/barriers and test real Redis/DB under controlled transactions. A fake cache can unit test policy, yet **cannot prove** Redis script atomicity or replica replication.

### 26.2. Whole-unit config snapshot test

~~~text
Initial snapshot:
    revision 42, maxActive=10, requireVerifiedEmail=false

New snapshot:
    revision 43, maxActive=3, requireVerifiedEmail=true

While publisher/swap runs, concurrent readers invoke 100,000 times.

ASSERT:
    Only (10,false) or (3,true) observed.
    Never observe (3,false) or (10,true).
~~~

An `AtomicReference` to an immutable snapshot protects **a single JVM**; when testing across multiple JVMs, assert each response is internally consistent, then measure propagation lag to verify cross-instance requirements.

### 26.3. Edge condition test: cache hit yet permissions changed

~~~text
1. User A has permission to view tenant 17 configuration.
2. A reads; snapshot is cached in L1/L2.
3. Admin revokes A's permission.
4. A reads the same endpoint again.
5. EXPECT: permission check runs even on cache HIT;
   stale snapshot is not returned in violation of security SLO.
~~~

Do not merely test that the cache key contains the user ID. Even the right key is insufficient if authorization was revoked while a cached allow decision persists.

## 27. Case Study: Categories and Enrollment Configuration in a SaaS Platform

An online learning system has:

- 12 Spring Boot JVMs, Caffeine L1 TTL 60 seconds, and Redis L2 TTL 180 seconds.
- PostgreSQL primary/read replica; replica can lag 2–4 seconds under heavy load.
- 3,000 active tenant+locale combinations, category snapshot averaging 24 KiB.
- Catalog API receives 24,000 GET/s; L1 cache hit 90%, Redis hit 80% of L1 misses.
- Admins can edit the category tree, hide categories, update `enrollment.maxActive`, and toggle feature flags.
- Business accepts stale category labels up to 120 seconds, yet requires **new enrollment limits to take effect once the writer publishes successfully**.
- Current cache keys are just `categories` and `config`, lacking tenant/locale/version.
- Admin updates individual Redis fields via separate `SET` commands, with no DB outbox.
- Service puts `@Cacheable` on a method that contains both permission checks and config handling.
- When Redis fails, every JVM directly hits the DB on every cache miss; one instance even retains last-known-good with no age limit.

Incidents:

1. Tenant B sees Tenant A’s category tree.
2. After publishing policy rev43, some requests use `maxActive=3` with `requireVerifiedEmail=false` from rev42.
3. An admin triggers a kill switch, yet several JVMs only receive it after 60 seconds.
4. A loader from replica rev42 overwrites the Redis key after rev43 was published.
5. During a Redis outage, the DB pool saturates and p99 breaches SLO.

### Questions

1. Identify the **key scoping** and **authorization boundary** bugs.
2. Distinguish freshness rules for catalog labels vs. quotas and kill switches.
3. Design keys including tenant, locale, environment, schema, and revision.
4. How can two attributes `maxActive` and `requireVerifiedEmail` be updated so readers never observe a mixed state?
5. With a category snapshot already 115 seconds old in Redis and a business hard age of 120 seconds, how long at most may L1 retain it?
6. How should DB transaction + outbox be used to publish revision 43?
7. If rev44 is a rollback to payload rev42, why should the current pointer not be lowered to 42?
8. Is Redis `SET NX` enough to block loader rev42 once the key has been deleted?
9. With 90% L1 hit and 80% Redis hit on the 10% L1 misses, roughly how many source loads/s occur under a simple model?
10. Estimate raw payload in L1 if all 12 JVMs hold 3,000 snapshots of 24 KiB; what overheads are missing?
11. During a Redis outage, what fallback limits keep PostgreSQL from overloading?
12. Propose at least eight metrics and six pre-rollout tests.

### 27.1. Suggested Solutions

**1.** Keys `categories`/`config` omit tenant/locale/version, causing cross-tenant collisions. On `@Cacheable` hits, the method containing authorization may not execute; move auth to an always-executed path or cache only properly scoped public projections.

**2.** Catalog labels can be stale up to 120 seconds if policy allows; quotas in the writer path need authoritative policy revision reads or transactional version checks; kill switches require a dedicated propagation SLO rather than a 60s L1 TTL if 2 seconds is required.

**3.** For example `category-tree:v4:env=prod:tenant=17:locale=vi:rev=1288` and `enrollment-policy:v3:env=prod:tenant=17:region=vn:epoch=43`. Keys must be canonicalized and leak no secrets.

**4.** Validate and publish an **immutable ConfigSnapshot rev43** containing both fields; JVMs use `AtomicReference` for whole-unit swaps, and Redis uses versioned blobs plus a published revision pointer. Do not update fields individually and treat them as a single snapshot.

**5.** At most **5 seconds** remaining before the hard deadline, or less to account for clock/provider overhead; never grant a fresh 60s L1 TTL. Once past the deadline, do not serve it.

**6.** The DB transaction saves config rev43 and the outbox event in the same commit; the consumer publishes the new snapshot, safely advances the epoch, notifies JVMs, handles retries/dedup, and tracks lag. Eventual propagation alone does not achieve strong consistency; writers/business logic need enforcement mechanisms.

**7.** A late rev43 event could reapply the faulty payload if rollback merely sets the pointer back to 42. Publish **epoch44** carrying the verified rev42 payload to preserve monotonic ordering and auditability.

**8.** No. After `DEL`, the key is empty, so loader rev42 can succeed with `SET NX`. Use an authoritative revision fence/generation or immutable versioned keys; never write replica v42 content under key rev43.

**9.** 24,000 × (1 − 0.90) × (1 − 0.80) = **480 source loads/s** assuming each L2 miss hits the source. In practice, skewed traffic, coalescing, retries, and negative results apply; measure actual source QPS.

**10.** 12 × 3,000 × 24 KiB = 864,000 KiB ≈ **843.75 MiB payload**. Excluded are Java object graphs/headers, hash maps, cache bookkeeping, serializers, duplicate objects, GC pressure, and Redis/network overhead.

**11.** Local LKG only within the allowed window, source bulkhead/rate limits, timeouts, circuit breakers, bounded retries, degraded mode, and fail closed for quota/security-sensitive operations. Prewarming/refreshing must be budgeted; do not let 12 JVMs slam the DB simultaneously.

**12.** Metrics: current/published revisions, propagation lag, snapshot age, L1/L2 hits, source loads, Redis timeouts, DB pool wait, p95/p99, validation errors, rejected stale fills, LKG usage, outbox lag, security freshness violations. Tests: tenant/locale isolation, auth on hit, atomic snapshot swap, rev42 late loader, replica lag, duplicate/out-of-order events, rollback epoch44, L1 hard deadline, Redis outage stampede, schema migration/kill switch.

## 28. Design and Implementation Checklist

~~~text
Have reference codes, mutable catalogs, runtime configs, feature flags, and secrets been distinguished?
Does each family have a clear source of truth and business owner?
Is the stale budget for UI labels defined separately from quotas/permissions?
Is reference data truly immutable or must it update without deployment?
Do keys include tenant, locale, region, environment, audience, and schema version?
Is the catalog tree cached as a consistent snapshot rather than mixing parents/children?
Do snapshots include sourceRevision, loadedAt, hardExpiresAt, and schemaVersion?
Do immutable DTOs prevent direct collection mutation through shared references?
Are Caffeine maximumSize/maximumWeight based on working set/heap budgets?
Do Redis keys have finite TTLs and write value+expiry in one operation?
Does L1 populated from L2 cap TTL by the business hard deadline?
Is the @Cacheable facade invoked through a real Spring proxy?
Does authorization run even on backend cache HITs?
Is CompositeCacheManager not mistaken for L1→L2 read-through?
Is @ConfigurationProperties not mistaken for auto-hot-reloading runtime config?
Does business configuration have a typed schema and cross-field validation?
Are whole snapshots published rather than separate SETs for individual fields?
Does the writer record DB revision and outbox in the same transaction?
Do consumers handle retry, dedup, revision ordering, and reconciliation?
Do rollbacks publish a new epoch rather than arbitrarily rolling back the pointer?
Are lost/delayed events detected via lag and revision heartbeats?
Does Redis restore/generation reset avoid reusing stale snapshots?
Can a stale loader overwrite the current revision after invalidation?
Can read replica lag write rev42 content under key rev43?
Do strong source reads satisfy requiredMinVersion at write boundaries?
Do feature flag rollouts have stable cohort assignment and schema compatibility?
Do kill switches have dedicated propagation SLOs and failure behaviors?
Is stale-if-error/LKG barred from quotas, secrets, or permissions against policy?
Are missing configs distinguished from Redis/source timeouts?
Does negative caching have short TTLs and invalidate when new config is created?
Is catalog preloading selective, avoiding warming all tenants/locales at once?
Does cross-JVM cache stampede have appropriate source bulkheads or coordination?
Do large snapshots avoid creating Redis hot/big keys, JVM GC spikes, and bandwidth surges?
Does config inheritance/override handle dependency revisions and null semantics properly?
Do category rename/move/delete invalidate related trees, search, and query memberships?
Do metrics cover config age, current revision, propagation lag, L1/L2 hits, and source QPS?
Do logs/metrics avoid raw tokens, secrets, userIds, and unbounded high-cardinality keys?
Have schema rolling deploy, rollback, stale fill, replica lag, and Redis outage been tested?
Have cross-tenant, auth revoke, atomic snapshot swap, and hard freshness been tested?
Does rollout include canary, abort thresholds, audit, feature flags, and ownership?
~~~

**Remember:** **Both reference data and configuration data can be cached, yet a single TTL and single invalidation strategy cannot fit all of them**. Separate low-sensitivity catalogs/labels from quotas, feature kill switches, authorization, and secrets; build **properly scoped keys**, **immutable snapshots with `sourceRevision` and hard deadlines**, **after-commit publishing with outbox/versioning**, **fan-out to Caffeine L1/Redis L2**, guards against old loaders and replica lag, and **business-risk-based last-known-good/fallback rules**. Only when freshness, propagation lag, source QPS, heap, Redis memory, and p95/p99 are measured will caching truly reduce load without breaking system behavior.
