# Cache Region Lifecycle Management and Naming Conventions

## 1. Why Does a Cache Region Need Its Own Lifecycle?

In **DATA_CACHING**, caches are used to **reduce latency and data source load**, while controlling **correctness, freshness, and capacity**. An application might start with a small `@Cacheable`, but as it grows, dozens of cache families emerge: products, configs, lists, permissions, recommendations, search, aggregated results, across Caffeine and Redis tiers.

Without a naming policy and lifecycle management, subtle incidents appear:

- Two teams accidentally share the name `products` but with **different key structures or serializers**.
- A new release changes the value type, reads old bytes from Redis, and fails deserialization.
- A cache region holding revoked permissions continues to be served by an older application version.
- Every tenant, user, or request creates **a new cache name**, causing regions and metric labels to grow unboundedly.
- A `clear()` command wipes an overly broad region, triggering a **cache stampede** and spiking database load.
- The codebase removes `@Cacheable`, yet Redis keys, backups, and dashboards for the old region linger.
- Blue/green deployments share a Redis namespace while having different TTL, filter, or ranking policies.
- It is unclear who owns a cache region, who may change its TTL, who has permission to delete it, and who is responsible for recovery when Redis is down.

Lifecycle management is not just adding a key prefix. It means defining **ownership, identity, data source, refresh policy, security boundaries, capacity, migration paths, observability, and when to retire a cache region**.

> **Key takeaway:** A cache region is a versioned operational contract. A stable region name helps the application locate the right data; **lifecycle** ensures that region remains valid across updates, rollbacks, incidents, and end-of-life.

## 2. Definitions: Cache Region, Cache Name, Namespace, and Physical Key

These terms are often used interchangeably:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Logical cache family/region** | Group of entries sharing meaning and operational policy | Public product details |
| **Spring Cache name** | Logical name passed in `@Cacheable(cacheNames=...)` or `CacheManager.getCache(name)` | `productDetailV3` |
| **Backend/cache manager** | Cache implementation provider | `CaffeineCacheManager`, `RedisCacheManager` |
| **Redis prefix/namespace** | Physical key prefix to isolate scope or version | `dc:prod:catalog:productDetailV3::` |
| **Entry key** | Data identifier inside the region | `h2:<opaque-digest>` |
| **Physical Redis key** | Prefix + serialized key per `RedisCacheConfiguration` | `dc:prod:catalog:productDetailV3::h2:...` |
| **Value schema version** | Payload/serializer structure a reader understands | `ProductSnapshotV3` |
| **Source version/generation** | Authoritative data version used against staleness | `productVersion=8`, `indexGeneration=g28` |
| **TTL** | Policy duration for which an entry may be used | `45s`, `10m` |
| **Eviction/capacity policy** | Region bounds in heap or Redis | `maximumWeight`, Redis `maxmemory-policy` |

**Do not equate a region with a separate database/schema.** Redis stores keys in a keyspace; a Spring Cache "region" is typically a logical grouping via cache name and prefix, not security isolation or an independent physical quota.

**Do not equate cache name with entry key.** One `productDetailV3` region may hold millions of entries, one per product/scope. And `productDetailV3` in Caffeine on JVM A is not the same cache object as `productDetailV3` on JVM B despite having the same name.

## 3. Three Levels of Identity to Standardize

A multi-application system should answer clearly:

1. **Application and environment identity:** development, staging, production, deployment scope, service owner.
2. **Region identity:** cache family, contract version, backend/manager, and TTL/capacity.
3. **Entry identity:** trusted tenant/visibility scope, business key, filter/sort/page, projection, or permission version when it affects the result.

An example structure:

~~~text
Logical region:
  productDetailV3

Spring Cache Manager:
  redisCacheManager

Physical Redis namespace:
  dc:prod:catalog:productDetailV3::

Entry key:
  h2:4be8... (HMAC of canonical trusted scope + productId)

Physical key:
  dc:prod:catalog:productDetailV3::h2:4be8...
~~~

Not every field must be written in plaintext. Each component should only be present if it affects **data differentiation, app/environment isolation, or version control**; secrets, access tokens, and unnecessary personal data must be excluded from raw keys.

**Note:** an application does not gain isolation merely by using the prefix `prod`. Redis ACLs, network isolation, secrets, RBAC, and value validation must still be configured.

## 4. Region Registry: Every Region Must Have an Accountable Owner

Before enabling a region, maintain a **cache catalog/registry** owned by the responsible team. It does not need to be a brand-new system: a code-reviewed config table, architecture doc, or management dashboard suffices, provided the information is verified and kept current.

Example **cache region record**, not directly runnable Spring config:

~~~yaml
regionId: productDetailV3
ownerTeam: catalog-platform
service: DATA_CACHING
environment: prod
purpose: accelerate-public-product-detail-reads
sourceOfTruth: catalog-database
backend: redis-shared
valueSchema: ProductSnapshotV3
keySchema: product-key-v3
scope:
  - trusted-tenant
  - visibility-policy
  - product-id
freshness:
  ttl: 5m
  invalidation: after-commit-event-and-version-check
  staleBudget: defined-by-business
capacity:
  maxEstimatedKeys: measured
  averageValueBytes: measured
security:
  personalData: minimized
  secretsInKeys: forbidden
  rawKeyLogging: forbidden
observability:
  - hit-miss-error
  - read-write-latency
  - memory-and-evictions
  - stale-read-and-invalidation-lag
lifecycle: active
decommissionPlan: versioned-namespace-then-ttl-and-verified-cleanup
~~~

All values here are **illustrative**, not production defaults. TTL and `maxEstimatedKeys` must be measured, not guessed.

At minimum, a region should define: **owner, data source, consumers, key/value schemas, freshness policy, security scope, TTL/capacity, failure behavior, dashboards, and retirement criteria**.

The **source of truth** field in the registry explicitly states which database or service is authoritative for the final value. A cache region is a derived copy to speed up reads, never a replacement for the source when deciding balances, inventory reservations, access permissions, or transaction state.

## 5. Do Not Create Regions per Tenant, User, or Request

Two easily confused designs:

~~~text
Design A (unbounded dynamic generation):
  orders-tenant-t001
  orders-tenant-t002
  orders-tenant-t003
  ...
  orders-tenant-t100000

Design B (fixed logical region):
  region = ordersPageV4
  entry key = HMAC(trustedTenantRef + subjectScope + filter + page)
~~~

In option A, each tenant becomes a **Spring Cache name**, multiplying cache objects, config entries, metric series, and operational complexity. Creating a region per request/keyword lets region count scale with traffic.

Option B is generally easier to operate: regions form a **finite set of families**, while tenant/scope lives inside **controlled entry identity**. Certain specialized systems may require dedicated regions per tenant (compliance policies, physical isolation, separate quotas or TTLs), but that must be a **deliberate decision with an owner, threshold, and budget**, never generated ad hoc from request parameters.

**Do not drop tenant from the entry key** to merge regions: a cross-tenant cache HIT is a security/correctness defect, not an optimization.

## 6. Logical Region Naming Conventions

A standard in **Spring Cache** should be readable, unambiguous, and representable as constants. For example:

~~~text
<businessNoun><RepresentationOrPurpose>V<schemaNumber>
~~~

Illustrative cache names:

~~~text
productDetailV3
catalogSearchPageV5
categoryCountV2
publicFeatureConfigV1
tenantPriceViewV4
~~~

Organization-wide consistency matters more than camelCase vs. kebab-case debates. Names should:

- Describe **data/representation** rather than Redis commands, e.g., `productDetailV3` instead of `redisGetCache`.
- Include a **version when schema or semantics change incompatibly**; do not bump on every deploy if representation is unchanged.
- Avoid meaningless terms like `temp`, `test`, `new`, `vFinal`, `cache1`.
- Never contain **emails, phone numbers, tokens, raw tenant names, or user IDs**.
- Keep the name set **bounded**, enforced via code review/registry.
- Use each name in **one unambiguously designated CacheManager**; if two managers share a name, specify the manager explicitly on annotations.
- Choose a convention compatible with metrics, ACLs, debugging, and dashboards.

A name like `productDetailV3` does not guarantee the value payload is V3. Serializer/schema compatibility tests and versioned namespaces remain necessary.

## 7. Physical Key and Redis Prefix Naming Conventions

For Redis, a manageable format:

~~~text
dc:<env>:<service>:<region>::<opaque-entry-key>
~~~

Examples:

~~~text
dc:prod:catalog:productDetailV3::h2:8f9a...64hex
dc:prod:catalog:catalogSearchPageV5::h2:0d3b...64hex
dc:stage:catalog:productDetailV3::h2:a7b2...64hex
~~~

Where:

- `dc`: identifies the caching system/app family.
- `prod`/`stage`: environment, if sharing Redis infrastructure is genuinely permitted by policy; **separating Redis deployments** is better than prefix separation alone when security isolation is required.
- `catalog`: owning service, not a username.
- `productDetailV3`: logical region and contract version.
- `h2:...`: fingerprint from canonical dimensions with secret version when keys contain guessable data.

**Do not put a raw `Bearer ...` token or raw email into a key and append a hash at the end.** Prefixes, key segments, Redis hash tags, and all key logs must follow data minimization rules.

Redis keys can hit memory/CPU/network limits if overly long. Measure average key length, key count, and cardinality; if truncating an HMAC digest, evaluate collision/security probability rather than cutting arbitrarily.

## 8. Include Scope in the Key; Do Not Treat Prefixes as Authorization

A business record may vary by tenant, market, locale, permissions, or experiment bucket. For example:

~~~text
Canonical entry identity =
  trustedTenantRef
  + authorizedVisibilityPolicyVersion
  + productId
  + locale
  + representationVersion
~~~

If caching lists/searches:

~~~text
Canonical entry identity =
  trustedTenantRef
  + market
  + allowedVisibility
  + normalizedFilter
  + orderedSort
  + page/size or cursor
  + rankingPolicyVersion
  + datasetGeneration (when required)
~~~

All dimensions **that can change the result** must be accurately reflected before HMAC/serialization. Do not turn unvalidated query params into permissions; `tenantRef` and visibility must come from a trusted security boundary.

An unguessable HMAC key **is not** an authorization system. A `@Cacheable` HIT can skip the repository method body; request authorization must happen before cache interception or at a clearly guaranteed boundary.

## 9. Naming Caffeine L1 and Redis L2 Tiers

When two tiers exist, avoid confusion during observation:

| Logical family | L1 local | L2 shared | Authoritative source |
| --- | --- | --- | --- |
| Public product detail | Caffeine `productHotLocalV3` | Redis `productDetailV3` | Catalog DB |
| Read-heavy config | Caffeine `publicFeatureLocalV1` | Optional Redis | Config service |
| Search pages | Consider skipping L1 if high cardinality | Redis `catalogSearchPageV5` | Search index |
| Checkout price needing immediate accuracy | Typically **bypass** cached decisions | Do not use to finalize transactions | Pricing/checkout source |
| Sensitive authorization | Do not cache long by default | Only if policy allows | Authorization source |

Naming L1 and L2 distinctly clarifies dashboards/ownership, but **does not imply automatic cascading**. An adapter or service logic must implement read-through, fill, and invalidation rules across tiers.

If using the same logical name across two managers, every annotation and `CacheResolver` must pick the exact backend. Spring's `CompositeCacheManager` does not automatically turn multiple managers into a coherent L1→L2 read-through cache; test actual behavior.

## 10. Lifecycle from Proposal to Retirement

~~~mermaid
flowchart LR
    A["Propose region"] --> B["Review schema, scope, owner"]
    B --> C["Provision/configure"]
    C --> D["Canary + measure"]
    D --> E["Active production"]
    E --> F{"Policy/schema change?"}
    F -->|"Compatible"| E
    F -->|"Incompatible"| G["Versioned migration"]
    G --> D
    E --> H{"Region still useful?"}
    H -->|"Yes"| E
    H -->|"No"| I["Stop writes and reads"]
    I --> J["Wait TTL / safe cleanup"]
    J --> K["Verify retired"]
~~~

Operational states that should be recorded:

| State | Condition | Who is responsible |
| --- | --- | --- |
| `proposed` | Not yet authorized for production creation | Feature owner |
| `approved` | Schema/TTL/security/capacity/SLO reviewed | Platform + data/security owner |
| `canary` | Small traffic, monitoring source QPS and correctness | Release owner |
| `active` | Real consumers, metrics, and runbook in place | Service owner |
| `migrating` | Old/new versions coexist per plan | Release owner |
| `deprecated` | No new consumers, preparing retirement | Service owner |
| `retiring` | Reads/writes stopped, awaiting TTL and safe cleanup | Operator + owner |
| `retired` | No code paths remain, key/backup retention handled | Registry owner |

Lifecycle state is a **governance contract**, not a default field on Spring's `Cache` API. Establish checklists/automation so old cache regions left behind by former teams are not forgotten.

## 11. Put Cache Names in Constants, Not Scattered Strings in Code

A small `CacheCatalog` helps unify names across annotations, tests, and config:

~~~java
public final class CacheCatalog {
    private CacheCatalog() {}

    public static final String PRODUCT_DETAIL = "productDetailV3";
    public static final String CATALOG_SEARCH = "catalogSearchPageV5";
    public static final String CATEGORY_COUNT = "categoryCountV2";

    public static final String PRODUCT_HOT_LOCAL = "productHotLocalV3";
    public static final String FEATURE_LOCAL = "publicFeatureLocalV1";
}
~~~

Rules:

- Only **add a name after reviewing cache policy** and assigning an owner.
- `CacheCatalog` is the set of **approved** names; never accept a region name string from an HTTP request.
- When renaming a region, update `@Cacheable`, `@CachePut`, `@CacheEvict`, `@Caching`, `CacheManager.getCache`, warming jobs, metrics, ACLs, and runbooks.
- Do not mint a new name every time TTL changes. If key/value semantics **are unchanged**, TTL can be adjusted via controlled config; account for impact on existing entries.
- Tests verify no accidental name collisions, proper managers, and no personal data in names.

**Constants do not replace a registry:** a name in code does not fully describe source, TTL, data classification, invalidation contract, and budget.

## 12. Spring `RedisCacheManager`: Fixed Regions and Distinct TTLs

An example using Spring Data Redis with **registered cache names**:

~~~java
import java.time.Duration;
import java.util.Map;

import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCacheRegionsConfig {

    @Bean("redisCacheManager")
    public CacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration base =
                RedisCacheConfiguration.defaultCacheConfig()
                        .disableCachingNullValues()
                        .computePrefixWith(
                                name -> "dc:prod:catalog:" + name + "::");

        RedisCacheConfiguration product =
                base.entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration search =
                base.entryTtl(Duration.ofSeconds(45));

        RedisCacheConfiguration count =
                base.entryTtl(Duration.ofSeconds(30));

        return RedisCacheManager.builder(connectionFactory)
                .withInitialCacheConfigurations(Map.of(
                        CacheCatalog.PRODUCT_DETAIL, product,
                        CacheCatalog.CATALOG_SEARCH, search,
                        CacheCatalog.CATEGORY_COUNT, count))
                .disableCreateOnMissingCache()
                .build();
    }
}
~~~

This is **illustrative code** for Spring Data Redis lines supporting the corresponding builder API; check exact classes/methods and Boot auto-configuration in your actual version. `"prod"` and `"catalog"` are fixed here to clarify semantics; production should pull from **validated and controlled configuration**, never letting requests dictate prefixes.

Meaning:

- `withInitialCacheConfigurations`: declares allowed regions with distinct TTL policies.
- `disableCreateOnMissingCache()`: prevents silently creating a new region when an annotation or runtime requests an unregistered cache name (per version behavior).
- `computePrefixWith`: defines the physical prefix from the cache name.
- `disableCachingNullValues()`: rejects cached nulls, since negative caching requires an explicit marker/policy.

**Serializer note:** this example focuses on region policy and **has not configured a production-safe value serializer**. Choose a compatible serializer/schema, control deserialization types, migrations, and payload security; do not rely blindly on default Java native serialization.

**TTL note:** new configuration does not automatically shorten the TTL of existing Redis entries. Changing existing entries' lifetimes requires an invalidation/namespace plan or waiting for expiry under the right schema.

## 13. Spring `CaffeineCacheManager`: Local Caches Also Need a Finite Name Set

An example dedicated to L1 regions:

~~~java
import java.time.Duration;
import java.util.List;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("caffeineLocalManager")
public CacheManager caffeineLocalManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setCacheNames(List.of(
            CacheCatalog.PRODUCT_HOT_LOCAL,
            CacheCatalog.FEATURE_LOCAL));

    manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats());

    manager.setAllowNullValues(false);
    return manager;
}
~~~

This example configures **the same builder policy** for two cache names. If feature config needs 5 minutes while hot product only needs 30 seconds, **do not** apply a shared builder and assume each region gets its own TTL. Provide separate native Caffeine caches or configure corresponding managers/regions and test startup wiring.

- `setCacheNames(...)` registers cache names and under static mode prevents arbitrary dynamic region creation.
- `maximumSize(5_000)` bounds approximate entry count per cache eviction policy, **not a heap-bytes ceiling**.
- `expireAfterWrite(30s)` is a freshness/expiry policy on **one cache instance inside one JVM**, not distributed invalidation.
- `recordStats()` aids hit/miss/load/eviction metrics; it does not automatically provide end-to-end HTTP p99.
- `setAllowNullValues(false)` enforces explicit handling of cached nulls.

**Do not add Caffeine L1 to every search query just because Redis L2 exists.** With high query cardinality, L1 causes churn/GC and per-JVM staleness.

## 14. Explicitly Selecting `CacheManager` in `@Cacheable`

When an application has multiple managers, do not guess whether Spring picks Redis or Caffeine:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = CacheCatalog.PRODUCT_DETAIL,
        cacheManager = "redisCacheManager",
        key = "@productCacheKeys.forProduct(#p0, #p1)",
        unless = "#result == null")
    public ProductSnapshot get(
            String trustedTenantRef, String productId) {
        return repository.loadAuthorized(
                trustedTenantRef, productId);
    }
}
~~~

`ProductSnapshot`, `ProductRepository`, and bean `productCacheKeys` are illustrative; implement and configure them in your app. `trustedTenantRef` must be derived after trusted authentication/authorization, **never taken raw from a query param**.

**Security warning:** a cache HIT can skip the method body (and `repository.loadAuthorized` inside it). Therefore a security façade **must verify permissions before the cached method** or guarantee permission checks on every request; never rely solely on the repository method.

For `@CacheEvict` or `@CachePut`, use the same `CacheCatalog`, `cacheManager`, and **key factory**. If GET uses `productDetailV3` while EVICT uses `products`, eviction may succeed at the API level yet **never touch the entry users are hitting**.

### Testing Non-Existent Regions

A startup test should attempt to request region `productDetailTypo` and verify the application **does not silently create an extra cache family**. The application may intentionally fail startup or fail the request per policy, but errors must surface clearly to fix code/config rather than hiding behind a new region with a long default TTL.

## 15. Choosing TTL by Region, Not by Intuition

No single TTL fits all data. Consider:

| Region | Freshness requirement | Policy direction |
| --- | --- | --- |
| Public product detail | Short staleness allowed | TTL + after-commit invalidation/version |
| Search/list query | Index publish has separate lag | TTL/admission + dataset generation |
| Category count/facets | Changes on add/delete/reclassify | Short TTL or generation |
| Feature config | May require emergency kill switch | Version/invalidation + appropriate TTL |
| Tenant price view | Tenant-scoped prices | Trusted key scope, invalidation after price update |
| Permission/entitlement | May require immediate revocation | Authoritative check or policy version, not just TTL |
| Checkout inventory decision | Must be exact at reservation | Bypass cache on final decision |
| Rare long-tail query | Near-zero HIT, private data | Consider not caching |

TTL must be chosen based on the **freshness SLO from source commit/publish until users stop seeing the old copy**, not Redis `EXPIRE` alone. Caffeine L1, Redis L2, CDN, search index, outbox lag, and source reads all contribute to staleness.

When changing TTL from 5 minutes to 30 seconds, measure **HIT rate, source QPS, p95/p99, eviction, stale window, and cost**. If thousands of keys expire together, controlled **TTL jitter** can reduce cache stampedes; test that it does not breach the freshness budget.

## 16. Region Capacity: Logical Policy vs. Physical Quota

With Caffeine:

~~~text
maximumSize 10,000 = approximate entry limit under eviction policy.
maximumWeight 50 MiB = limit on total weight computed by weigher.
~~~

`maximumWeight` only corresponds to bytes when the **weigher measures accurate units and updates on cache writes**. Caffeine generally does not automatically calculate retained heap bytes; `estimatedSize()` is not heap memory usage. A Caffeine cache across 12 replicas also consumes **12×** memory for overlapping values.

With Redis:

- `maxmemory` and `maxmemory-policy` generally belong to the **Redis instance/node**, not automatically per Spring Cache name.
- Prefix `dc:prod:catalog:catalogSearchPageV5` does not grant an isolated 2 GiB quota to that region.
- A long-tail region can trigger eviction of critical regions on the same Redis instance.
- `KEYS`, `MEMORY USAGE`, and `INFO MEMORY` have different scopes/costs; measure and sample safely per environment.
- TTL/eviction are retention/capacity tools; **they do not guarantee data correctness when the source changes**.

To manage capacity, estimate:

\[
K_{\mathrm{region}}
\approx N_{\mathrm{tenants}}\cdot N_{\mathrm{filters}}
\cdot N_{\mathrm{sorts}}\cdot N_{\mathrm{pages}}
\cdot N_{\mathrm{otherDimensions}}
\]

This is a **theoretical key-combinatorial upper bound**, not actual existing keys: admission, reuse, TTL, and workload alter it. Measure unique key count, hit rate, payload size, Redis used memory, and Caffeine heap/GC when choosing policies.

## 17. Avoiding Auto-Generated Cache Regions Outside the Registry

If a system allows:

~~~java
cacheManager.getCache(request.getParameter("cacheName"));
~~~

it can create unbounded logical regions when the manager runs in dynamic mode. Depending on the backend, each new region allocates cache objects, configs, metrics, and risks uncontrolled keyspace growth.

Safety policy:

1. Cache names come only from an **allowlist** in code/registry.
2. Never use `tenantId`, `keyword`, or `requestId` as `cacheNames`.
3. Configure managers in **static/explicit-region mode** where appropriate.
4. Enabled regions have an owner, SLA, TTL, capacity, and security classification.
5. Verify metrics do not emit a `cache` label per tenant/request.
6. Test that a misspelled cache name does not silently create a new region.
7. If dynamic cache regions are genuinely needed, enforce explicit **quotas, registry lifecycle, and cleanup**.

**A new region is not a new entry.** Dynamic regions should generally be much more tightly bounded than entries inside a controlled region.

## 18. Multi-Tier Reads: Define the Path Instead of Relying on Names

An L1/L2 path might look like:

~~~mermaid
flowchart TD
    A["GET product"] --> L{"Caffeine L1"}
    L -->|"HIT"| R["Return local snapshot"]
    L -->|"MISS"| S{"Redis L2"}
    S -->|"HIT"| F["Fill L1 with valid version/TTL"]
    F --> R
    S -->|"MISS"| D["Authoritative DB/source"]
    S -->|"ERROR"| E{"Fallback policy/budget"}
    E --> D
    D --> P["Fill Redis/L1 per contract"]
    P --> R
~~~

If L1 is 30 seconds and L2 is 5 minutes, **max freshness is not 30 seconds**: L1 can load from an L2 entry nearly 5 minutes old and keep it another 30 seconds. When invalidation runs, account for existing copies and **update ordering**.

Tests must cover:
- L1 HIT does not hit Redis, so L1 staleness is invisible in Redis stats alone.
- Redis L2 SET/DEL does not automatically alter Caffeine in other JVMs.
- When L1 receives values from L2, source version/permission policies must still hold.
- Cache stampedes can occur when multiple JVMs MISS simultaneously.
- L1 TTL, L2 TTL, and source/index lag must all fit within the **end-to-end freshness SLO**.

If there is no clear need for L1 caching, **a single shared Redis cache** can be less risky to operate.

## 19. Invalidation Policy Must Belong to the Region, Not Each Method

A cache region shared by multiple readers needs a single **invalidation contract**, for example:

~~~text
productDetailV3:
  reader: CachedProductQuery
  source: Catalog DB
  update: after-commit invalidate entity scope
  delete: after-commit invalidate entity scope
  insert: invalidate positive/negative keys
  ttl: 5m
  multiJvm: Caffeine fanout if L1 used
  version: source ProductSnapshot.version
~~~

Also identify **change origination paths**:

| Mutation | Potential impact |
| --- | --- |
| Product name/price change | Product detail and all related lists/searches/projections |
| Product category/status change | Old/new list membership, counts/facets |
| INSERT | Negative cache, empty pages, top lists |
| DELETE | Positive cache, lists, total count |
| Permission revoke | Cached authorized views per policy |
| Ranking algorithm change | Search results even when DB rows do not change |
| Index publish | Dataset generation, query result pages |
| External event | Regions with differing replication and source versions |

`@CacheEvict` defaults to `beforeInvocation=false`, which **does not automatically guarantee after DB commit**. Spring transaction-aware caches or `@TransactionalEventListener(AFTER_COMMIT)` address timing to an extent; preventing lost events on process crash requires outbox/reconciliation. The region must document behavior on update rollback and Redis DEL timeout.

## 20. Source Commit, Rollback, and Cache Lifecycle Are Not One Transaction

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant O as Outbox/afterCommit
    participant R as Redis
    participant L as Local Caffeine
    W->>DB: BEGIN, UPDATE product v8
    alt Transaction commits
        DB-->>W: COMMIT success
        DB->>O: Commit outbox event if configured
        O->>R: Invalidate/publish generation
        O->>L: Fanout to relevant JVMs
        Note over R,L: Eventual convergence unless stronger protocol
    else Transaction rolls back
        DB-->>W: ROLLBACK
        Note over O,R: Do not publish uncommitted v8 value
    end
~~~

A **cache region rename** or TTL change cannot fix races:

~~~text
T0 Reader A MISS, reads DB v7, pauses before SET.
T1 Writer B COMMIT DB v8.
T2 Writer B DEL cache key.
T3 Reader A resumes and SETs v7 into cache after DEL.
~~~

Countermeasures include **versioned keys/generations**, conditional publish/fencing, or authoritative version checks matching the consistency contract. These protocols must be tested using latches/barriers rather than random sleeps.

**Rollback:** evicting cache before commit can cause unnecessary MISSes, but a more severe bug is `@CachePut` writing uncommitted v8 into Redis before the transaction rolls back — Redis does not roll back with the DB. Region lifecycles need tests for commit, delete, rollback, and stale-loader races.

## 21. Process for Opening a New Cache Region

Before adding `@Cacheable(cacheNames="...")`, follow a simple gate:

1. **Characterize workload:** endpoints, source latency/QPS, repeat query ratio, filters, payload size.
2. **Define value semantics:** immutable snapshot vs. dynamic data, tenant/user permissions?
3. **Name region and key schema:** registry-listed name, owned namespace, full versioning, canonical key.
4. **Choose backend:** local Caffeine, shared Redis, or multi-tier; do not add L1 just because it is supported.
5. **Set freshness contract:** TTL/refresh/invalidation after update/delete, negative caching, source/index publish.
6. **Set capacity/admission:** key cardinality cap, max pages, value size, heap/Redis memory.
7. **Set failure policy:** Redis timeout → cache ERROR differs from MISS, budgeted source fallback, never cache errors as NOT_FOUND.
8. **Instrumentation:** hit/miss/error, p95/p99, source QPS, stale age, eviction, unique key count.
9. **Tests:** key equivalence/isolation, TTL, multi-instance concurrency, serializer migration, invalidation/rollback.
10. **Canary:** enable for partial traffic and compare against a control group with matching workload; observe correctness and cost.
11. **Record in registry:** owner, review date/criteria, runbook, and retirement triggers.
12. **Release:** once gates pass, promote region state to `active`.

Do not "create first and monitor later" for regions holding prices, permissions, or private data. Cache benefits must outweigh staleness risk and added operational complexity.

### When to Decide Not to Cache?

A query whose cardinality nearly equals request count, sensitive data requiring instant revocation, or an already fast/cheap source may be **unsuitable** for caching. A valid review outcome is `decision=bypass-cache` with rationale and metrics, rather than forcing a new region.

## 22. Compatible vs. Incompatible TTL/Policy Changes

Not every change requires renaming the region:

| Change | Can keep name? | Considerations |
| --- | --- | --- |
| Adjust TTL for new entries | Usually yes, if semantics/value unchanged | Old entries keep old TTL; freshness tradeoff |
| Increase Caffeine `maximumSize` | Usually yes | Per-JVM heap/GC and hit-rate |
| Tighten admission for deep pages | Yes | Old entries may remain until TTL/eviction |
| Enable `recordStats`/histograms | Usually yes | Instrumentation overhead/cardinality |
| Change required field of value DTO | **Likely no**, migration needed | Serializer backward compatibility |
| Change key normalization/sort semantics | **Usually needs version** | Old inputs may map to wrong keys |
| Change tenant/permission scope | **Must strictly evaluate isolation** | Must never HIT wrong-permission data |
| Change search ranking algorithm | Usually needs policy/generation version | Same query changed meaning |
| Change Redis serializer | Needs reader/writer schema plan | Old bytes may fail deserialization |
| Switch L1-only to shared Redis | Validate backend/coherence | Same name does not imply data compatibility |
| Turn public region into personalized | Usually needs **new namespace/contract** | Severe cross-user/tenant leak risk |

**Bump region/schema version on incompatible changes**, not on every build. Conversely, do not cling to `V1` forever once key/value semantics change and old readers no longer understand them.

If the same region gets a **shorter new TTL** and freshness is sensitive, changing config without handling existing entries can leave data alive longer than the new policy allows. Plan for eviction/versioned cutover or an observation window.

## 23. Distinguishing Version Types Before Migrating

A namespace may involve multiple versions, each solving a different problem:

| Version | Meaning | Changes when |
| --- | --- | --- |
| **Cache region version** `productDetailV3` | Region/value contract and logical semantics | Incompatible changes |
| **Key schema version** `key-v4` | How inputs/entry identity are canonicalized | Filter/scope/key encoding changes |
| **Value schema version** `ProductSnapshotV3` | Representation/serializer | Non-backward-readable DTO changes |
| **HMAC secret version** `h2` | Secret key used for fingerprinting | Rotation/security incident |
| **Source entity version** `v8` | Ordering of authoritative data mutations | Every business write |
| **Search index generation** `g28` | Queryable dataset/index build | Index publish |
| **Feature/rollout version** `release-2026w49` | Deployment/canary cohort | Release policy |

**Do not overload one `version=8` field for everything.** Entity v8 does not prove search queries are accurate while the index is still g27; HMAC rotation is not a DB update; a new binary deploy does not necessarily break old keys/values.

A physical key name might include only **the few versions actually needed**:

~~~text
dc:prod:catalog:productDetailV3::h2:<digest>
dc:prod:catalog:catalogSearchPageV5::g28:h2:<digest>
~~~

If generation is hashed inside the digest rather than plaintext, ensure readers/writers share generation semantics and expose version safely via metadata.

## 24. Schema Migration via New Namespace Instead of Blindly Reading Old Bytes

A simple workflow from `productDetailV2` to `productDetailV3`:

~~~mermaid
flowchart TD
    A["Region V2 serving"] --> B["Define V3 schema, tests"]
    B --> C["Configure V3 in manager/registry"]
    C --> D["Deploy V3-capable readers/writers"]
    D --> E["Shift partial traffic to V3"]
    E --> F{"Metrics and correctness PASS?"}
    F -->|"No"| G["Rollback route, keep V2 if valid"]
    F -->|"Yes"| H["Shift all reads/writes to V3"]
    H --> I["Stop V2 consumers, await TTL"]
    I --> J["Controlled V2 cleanup"]
~~~

With an **incompatible value schema**, do not read V2 keys and deserialize into V3 classes unless **explicit migration logic and compatibility tests** exist. A new namespace starts V3 GETs with MISSes, reloading valid snapshots from the source.

Trade-off: new version cold-start increases source QPS. Before cutover, measure hot keys and source capacity, optionally prewarming **by priority** under a concurrency budget.

### When Is Dual-Read V2 → V3 Dangerous?

- V2 lacks tenant/permission dimensions added in V3.
- V2 stores data under old ranking/filter semantics.
- V2 contains revoked or disallowed fields.
- V2 was created with a compromised HMAC secret.
- V2 holds stale snapshots violating freshness SLAs.

In such cases **do not use V2 fallback**, even to reduce MISSes. If V2 is compatible, dual-read may be allowed temporarily with conversion/validation guards; set a sunset date and dedicated metrics to track remaining V2 reads.

## 25. Rolling Deployment, Blue/Green, and Application Rollback

In practice, two app versions may share Redis for minutes or longer:

~~~text
Blue (app v12) -> region productDetailV2
Green (app v13) -> region productDetailV3

Deployment controller gradually switches requests:
  5% Green -> 25% -> 50% -> 100%
~~~

**What must be guaranteed:**

1. Blue does not read V3 if serializer/contract is incompatible.
2. Green does not auto-fallback to V2 when V2 fails security/freshness.
3. Both versions read from the authoritative source; no v2 writes into v3 via key collision.
4. If both versions write the same namespace, **schema must be backward/forward compatible** or governed by a strict writer contract.
5. Invalidation events must apply to **all still-serving namespaces** if the source mutates during migration.
6. Canary monitors HIT rate, source QPS, p95/p99, memory, and stale reads by **region version**, not just HTTP 200.
7. Application rollback does not "roll back Redis state"; V2 namespace may only be reused if source/data policies remain valid.
8. For access permissions or sensitive final prices, enforce authoritative gating when rolling back to old paths.

**Rollback is not copying all of Redis V3 back into V2.** Usually it shifts traffic back to old code/namespaces within safe bounds, or bypasses cache/reads source when old compatibility cannot be guaranteed.

## 26. Warm-Up / Prewarm Without Causing a Stampede

When a new region starts from an empty keyspace, 1,000 concurrent HTTP requests for the same hot key can trigger duplicate DB/search loads, especially across multiple JVMs.

A prewarm strategy:

- Select only **measured hot keys/candidate sets**; never scan the entire DB by intuition.
- Separate **trusted scopes**, tenants, locales, and visibility; never load privileged data into a shared public cache.
- Use valid source snapshots/versions, TTLs, and proper new schemas.
- Cap **QPS/concurrency** of the warming job to avoid starving user traffic.
- Stagger start times and add TTL jitter if needed so entries do not all expire in the same minute.
- Track `warmup_total`, `warmup_success/failure`, `source_load_qps`, per-region cache hits, and heap/Redis memory.
- If the warmup job restarts, it must be idempotent or version-aware; never publish an old snapshot after a source update.
- Pause/throttle warming if p99, DB pool wait, or Redis pending queue exceeds budget.

**Prewarm does not replace correctness.** If index g28 is not yet queryable, the job must not load g27 results into the g28 namespace. If a product is deleted during warming, a late loader must not re-write the deleted record.

## 27. Deprecate: Stop Consuming Before Cleaning Up Keys

A region should not be deleted merely because one code branch renamed it. The region may still be read by:

- Undrained replicas of an older release.
- Background workers, scheduled jobs, or test/canary deployments.
- Other services sharing the Redis namespace by contract.
- HTTP caches/CDNs or local L1s holding corresponding representations.
- A process awaiting callbacks or a late loader about to PUT the old key.

**Retirement** process:

1. Mark status `deprecated` and notify owners/consumers.
2. Inventory (from registry and telemetry, not arbitrary scans) code paths still calling V2.
3. Stop **new writes/prewarm** to V2 once no valid readers need it.
4. Migrate all readers to V3 or authoritative source; verify via metrics.
5. Wait for old app versions to drain, jobs to finish, async callbacks to complete, and invalidation replay policy to clear.
6. Observe `V2 reads=0`, `V2 writes=0` over a sufficient window.
7. Wait for V2 entries' TTL or execute authorized selective cleanup.
8. Verify remaining physical keys using bounded methods; do not rely solely on estimates to declare clean.
9. Handle backups, AOF, snapshots, and trace retention per security/data policy.
10. Remove V2 constants/config/alerts **only after confirming zero consumers** and mark registry `retired`.

A region can be `retired` at the application level while old keys remain in **backups** per retention rules. Document both milestones separately: end of serving vs. completion of data lifecycle.

## 28. Safe Redis Cleanup: Do Not Confuse Clearing a Region with FLUSHALL

In Redis, commands have different scopes:

| Action | Meaning | Warning |
| --- | --- | --- |
| `DEL exactKey` | Deletes one entry by exact key | Late retry may delete a freshly filled entry |
| `UNLINK exactKey` | Unlinks key from keyspace, reclaims memory asynchronously | Key vanishes logically, but memory reclaim may lag |
| `SCAN MATCH prefix*` | Iterates keyspace **incrementally** | Not an atomic snapshot; must cover all nodes per topology |
| `RedisCache.clear()` | Deletes region entries managed by Spring adapter | Scan/delete method depends on writer/batch strategy; may incur load |
| `FLUSHDB` | Deletes entire logical Redis DB | Can impact multiple regions/services |
| `FLUSHALL` | Deletes all DBs on the Redis instance | Can cause severe outage |

**Never use `FLUSHALL` or `KEYS *` casually on production Redis** to clean up a region. When multiple namespaces share Redis, a wrong prefix operation can wipe someone else's region.

An **approved cleanup procedure** should look like:

~~~text
Input:
  approved full prefix of retired region
  cluster topology / service owner
  maximum delete rate and batch size
  dry-run report and expected key-count range

Preconditions:
  old consumers have stopped reads and writes
  no rollback still depends on old namespace
  backup/retention/security policy acknowledged

Execution:
  scan bounded batches on required nodes
  confirm every candidate starts with exact approved prefix
  optionally UNLINK exact matches at bounded rate
  throttle when Redis CPU, latency or error increases
  record count and stop on unexpected namespace drift

Postconditions:
  no new writes observed
  sample residual keys / repeat bounded scan as appropriate
  verify source QPS, cache p99 and Redis memory/evictions
  mark retired after all checks pass
~~~

This is a **runbook/pseudocode**, not a script permitted to run automatically. `SCAN` does not guarantee an immutable snapshot while keys are concurrently added/removed; stopping old writers is a crucial precondition. In Redis Cluster, each node holds part of the keyspace and SCAN/batching depends on topology/client. **Running SCAN on one node does not prove the entire cluster is clean.**

In Spring Data Redis, batch strategies can be configured to use `SCAN` instead of `KEYS`-based scanning for certain cache writers; support depends on driver and topology (Lettuce/Jedis, standalone/Cluster). Check documentation for the **exact version** and test on staging before calling `Cache.clear()` on a large region.

## 29. TTL, Backups, and Retention Are Three Different Lifetimes

A `sessionViewV3` region with a 60-second TTL ensures entries stop being returned after 60 seconds under cache semantics, yet:

- Earlier RDB snapshots may still hold the key/value.
- AOF and backup copies follow separate rewrite/retention schedules.
- Redis replicas synchronize differently from cache TTL.
- Application logs, traces, and operational support may have recorded the cache key.
- Heap dumps or test exports may retain old Caffeine objects.

Therefore **TTL is not a permanent data-deletion guarantee across all systems**. If a region stores personal or sensitive data, the lifecycle registry must cover **data retention, backups, access controls, and privacy deletion**.

HMAC/opaque keys reduce raw data in the keyspace, **not eliminating responsibility for protecting values**. Rotating HMAC secrets needs a namespace/version and cold-start plan; if an old secret leaks, you may have to **forbid dual-reading** old keys and remediate logs/backups per incident plan.

### Does Halting a Region Save Memory Immediately?

Not necessarily. Once reads/writes stop, Redis keys with TTL expire gradually; memory reclamation and backup retention follow their own mechanisms. In Caffeine, a JVM local cache keeps occupying heap until entries expire/evict, the cache is removed from config, or the JVM restarts; deleting a constant in code does not free memory in running processes.

## 30. Operational Metrics by Region and Version

A region must not be judged solely by a "high HIT rate." Build a dashboard by **cache family, backend, and region version**:

| Group | Metric/meaning | Risk detected |
| --- | --- | --- |
| Traffic | Cache reads/writes/evicts per second | Old consumers/writers still running during retirement |
| Results | HIT/MISS/ERROR per tier | Cold start, Redis outage, key churn |
| Latency | Cache GET/PUT/load/refresh p95/p99 | Network, cache, or source bottlenecks |
| Source QPS | Requests to DB/search by workload | Is cache reducing load and preventing stampedes? |
| Memory | Redis used memory/evictions, Caffeine heap/GC | Region consuming excessive resources |
| Cardinality | Estimated unique keys/entry family | Long-tail queries and tenant explosion |
| Freshness | Stale age, version mismatch | Invalidation/TTL exceeding SLA |
| Delivery | Outbox pending, lag, invalidation failures | Stale data served after writes |
| Migration | V2 reads/writes, V3 HIT/MISS | Is it safe to retire V2 yet? |
| Reliability | Redis timeouts, reconnects, breakers, fallbacks | Redis outage cascading to DB outage |
| Security | Cross-tenant tests, key leak detection | Wrong scope/authorization |

Illustrative dashboard:

~~~text
Region: productDetailV3
Backend: Redis L2
Traffic                GET/PUT/EVICT per second
Result                 HIT/MISS/ERROR
Latency                read/write/load p95/p99
Source                 DB QPS and saturation
Capacity               keys/memory/evictions
Freshness              version mismatch and stale age
Delivery               after-commit invalidation lag
Lifecycle              active / migrating / retiring
~~~

**Never use raw keys, user/tenant IDs, emails, keywords, or per-entry HMAC digests as metric labels.** Use finite-cardinality labels: region family, version, backend, operation, outcome, and deployment group. Per-key labels explode cardinality and expose personal data.

### Do Not Miscalculate Multi-Tier HIT Rates

Suppose L1 HIT is 85% of all logical lookups; L2 HIT is 70% of the 15% reaching L2. Assuming no errors/bypasses:

\[
h_{\mathrm{effective}}=0.85+(1-0.85)\times0.70=95.5\%.
\]

Do not add 85% and 70%. When measuring migration, compare on the same denominator, workload, and window; V3 cold-start may show low HITs simply because it is not warm yet, not because the design is flawed.

## 31. Alerts and Runbooks When a Region Encounters Incidents

| Symptom | Possibility | Must verify | Bounded action |
| --- | --- | --- | --- |
| HIT drops after deploy | Schema/key version changed, cold start | V2/V3 traffic, source QPS | Slow rollout, bounded prewarm |
| High Redis p99 | Pool wait, queues, large payloads | Client/server metrics | Throttle, shrink batches, tune per measurements |
| Source QPS spikes | Cache clear, TTL expiry, outage | Event timeline | Bulkhead/single-flight, circuit breaker |
| Evictions/memory rise | Long-tail queries, TTL, payload size | Unique keys/bytes | Admission/TTL/capacity |
| Stale after commit | Delayed invalidation or L1 missed event | Source version, outbox/JVM | Version gate, repair event |
| Deserialization error | Value schema mismatch | Region/serializer version | Pause dual-read, isolate |
| Cross-tenant HIT | Key missing scope/authorization | Security incident scope | **Bypass region immediately** |
| V2 still written | Old replica/job undrained | Writer metrics, deployment list | Stop old writers before cleanup |
| Cleanup hurts p99 | `SCAN`/`UNLINK` too fast | Redis CPU/network, backlog | Pause/throttle cleanup |
| Wrong environment prefix | Config/secret/deploy mismatch | Physical keys via audit | Stop rollout, fix config |

Investigation runbook:

1. Identify **region, owner, backend, version, environment**, and data sensitivity.
2. Separate correctness/security incidents from performance incidents; prioritize not returning unauthorized data.
3. Check authoritative source, generation, and transaction commits rather than looking only at Redis.
4. Use redacted traces/metrics; never paste raw keys or tokens into tickets.
5. If cached data risks being wrong, consider **bypassing only the affected region** before mass clearing.
6. Assess source fallback capacity and engage bulkheads/rate limits if needed.
7. Pick namespace/feature flag rollback **only if the old version remains safe**; never assume V2 is still valid.
8. Recover and re-measure p95/p99, cache HIT/MISS/ERROR, source QPS, and stale age.
9. Record lessons in catalog/runbook and add regression tests.

**An automatic rollback to an old region can worsen an incident** if V2 lacked tenant scope or held revoked payloads. Sometimes reading the authoritative source under load limits is safer.

## 32. Security and Cache Region Lifecycle

A region storing tenant pricing, permissions, or search history is a **secondary data store requiring governance**, not merely an accelerator.

- **Data classification:** public, internal, confidential, or regulated; assigned owner and retention.
- **Authorization:** verify scope before cache HIT; never trust client-asserted `tenantId`.
- **Key hygiene:** exclude access tokens, refresh tokens, OTPs, emails, phones, and raw search keywords from keys/prefixes.
- **Redis ACLs:** least privilege, TLS, network isolation, credential rotation.
- **Serialization:** read only valid payloads, control types and backward compatibility.
- **Telemetry:** logs/traces/metrics must not expose raw keys or user identifiers.
- **Backups:** RDB/AOF/heap dumps have access and retention policies; TTL does not instantaneously delete every copy.
- **Incident handling:** when a secret or old key leaks, rotate namespace/HMAC version and assess impact on hit rate/source QPS.
- **Deletion requests:** remove live entries and handle stored/backup copies per policy; do not equate `DEL` with permanent erasure everywhere.

A Redis prefix like `dc:prod:catalog:...` **is not a security wall**. It aids identification and cleanup, but does not replace authorization and system permissions.

## 33. Testing Naming, Lifecycle, and Multi-Version Rollouts

| Test | Setup | Expected |
| --- | --- | --- |
| Static names | Boot Spring managers | Only catalog-registered regions exist |
| Unknown region | Call typo cache name | No out-of-allowlist region created |
| Key equivalence | Differently ordered query params with same meaning | Same key/accurate result |
| Tenant isolation | Two tenants with same `productId` | No cross-tenant HIT |
| Redis prefix | Redis test container | Exact env/service/region/version |
| TTL | Product 5m, search 45s | New entries follow per-region policy |
| Caffeine capacity | Populate past `maximumSize` | Evictions and memory stay in budget |
| Serializer | V3 reader encounters V2 payload | No mis-deserialization/data leak |
| Blue/green | V2/V3 run concurrently | No V2 bytes written into V3 namespace |
| Rollback | Revert to old release | No stale or unauthorized data served |
| Prewarm | Many hot key requests | Source QPS and concurrency bounded |
| Update/delete/rollback | Real source transaction | Uncommitted values never served |
| Multi-JVM | Caffeine A/B + shared Redis | Invalidation/TTL/generation within SLA |
| Event replay | Outbox retry/duplicate | No active generation rollback |
| Deprecation | Turn off V2 consumers | V2 reads/writes equal 0 before cleanup |
| Cleanup dry-run | Match V2 prefix | Does not match V3 or other services |
| Redis timeout | Inject network fault | ERROR not treated as MISS |
| Metric hygiene | Thousands of keys | Labels do not grow with key count |

**Test Spring AOP through real beans** so `@Cacheable` hits occur; never use self-invocation and assume annotations ran. Transaction tests must **actually commit**: `@Transactional` on a test class can mask `AFTER_COMMIT` before assertions.

Use Redis Testcontainers for physical keys/TTL/serialization; use Caffeine fake `Ticker` for TTL where appropriate; use barriers/latches to reproduce races rather than random sleeps.

## 34. Cost Evaluation Before Retaining a Region

Simple model assuming each MISS produces one source read without retries/coalescing:

\[
Q_{\mathrm{source}}\approx Q_{\mathrm{requests}}\times(1-h).
\]

Hypothetical example:

~~~text
HTTP request rate:           8,000 / s
Effective cache HIT:            90%
Estimated source reads:        800 / s

If Redis fails, all GETs fall back to source:
Possible source reads:       8,000 / s
Source amplification:           10x
~~~

Also measure:

1. Redis GET/SET latency, network traffic, serializer CPU, and key overhead.
2. Caffeine heap per JVM multiplied by replicas, allocation/GC p99.
3. Redis `used_memory`, replication, backups, eviction churn.
4. DB/search load during TTL expiry/cold start or Redis outage.
5. Invalidation event bus/outbox, retry, and reconciliation costs.
6. Development/re-testing costs when value schemas/key versions change.
7. Correctness/security cost of stale reads and cross-tenant data.
8. Net benefit versus cache bypass/DB query optimization.

**A region with low HITs, high key cardinality, and PII payloads** may deserve retirement over expanding the Redis cluster. Conversely, 99% HITs with staleness violating SLOs cannot be called effective.

## 35. Case Study: Splitting a Shared `products` Region into Versioned Catalog Regions

A catalog system has 8 Spring Boot replicas, shared Redis, and local Caffeine. Old design:

~~~text
Cache name: products
Redis key:  products::42
Serializer: legacy Product DTO
TTL: default 24h
Owner: unclear
~~~

After adding tenant pricing, `published` visibility, and new search ranking, the `products` region failed repeatedly: key `42` lacked tenant/scope, TTL was too long, value schema was unversioned, new deploys misread old bytes, and old replicas kept writing to the namespace.

**Target design:**

| Region | Backend | Identity and policy |
| --- | --- | --- |
| `productDetailV3` | Redis L2 | Trusted tenant+visibility+productId, TTL 5m, after-commit invalidate |
| `productHotLocalV3` | Caffeine L1 | Same business scope, TTL 30s, version guard/capacity |
| `catalogSearchPageV5` | Redis L2 | Filter/sort/page/ranking/indexGeneration, TTL 45s, hot-page admission |
| `categoryCountV2` | Redis L2 | Scope+category+generation, TTL 30s |
| Final checkout price | Source | Never use cached price for decisions |

TTLs are **illustrative** and must be tuned to freshness SLOs and operational metrics.

**Execution:**

1. Add cache catalog, owners, key schema/serializers, TTLs, memory limits, security classification.
2. Configure Redis/Caffeine managers for static region names and versioned prefixes.
3. Isolate security façade, enforcing tenant/permission scope before cache HITs.
4. Canary 5%→25%→100%, measuring p95/p99, Redis HIT/MISS/ERROR, source QPS, memory, stale reads.
5. Prewarm hot keys within source budget; avoid prewarming full long-tail searches.
6. Test update/delete/rollback, negative caching, category changes, index publish lag, and L1 missed events.
7. During dual-run, invalidation must cover all namespaces still actively used by consumers.
8. Never fall back to old `products::42` lacking tenant scope even if HIT rate drops.
9. Cut over only once correctness/security/latency pass criteria.
10. Stop old readers/writers, drain replicas, jobs, and late loaders; verify V2 traffic hits 0.
11. Wait for TTL or run dry-run/rate-limited selective cleanup on exact prefix, never `FLUSHALL`.
12. Handle old backups/logs per retention; mark region `retired`.

**Success criteria:** zero cross-tenant HITs, zero serializer errors, zero SLA-breaching staleness, no source stampede during migration, zero V2 writes post-retirement, and no accidental cleanup of other regions.

**Lesson:** changing a region is a change to **data contracts, access boundaries, and operations**, not just editing a string in `@Cacheable`.

## 36. Common Operational Anti-Patterns

| Anti-pattern | Consequence | Correct approach |
| --- | --- | --- |
| `cacheNames` taken directly from request | Unbounded regions, metrics, and memory | Static allowlist; request dimensions in entry key |
| Region names `cache1`, `data`, `new` | Unclear source/schema/owner | Business family + version |
| One region mixing incompatible V2/V3 payloads | Deserialization/type confusion | Versioned namespaces, migration tests |
| Redis prefix containing email/access token | Key leaked via SCAN/logs/backups | Opaque/HMAC + trusted scope |
| Dropping tenant from key to boost HITs | Cross-tenant data leakage | Authorization and scoped keys |
| One default TTL for all regions | Some data stale or excessive MISSes | TTL per contract/SLO |
| Treating prefix as physical quota | Large region evicts other regions | Admission/capacity and Redis node planning |
| Treating `CompositeCacheManager` as L1/L2 | Lacks read-through and coherence | Explicit multi-tier adapter |
| Changing TTL and assuming old entries change immediately | Staleness outlives new policy | Version/cutover/expiry plan |
| Changing `@Cacheable` but forgetting `@CacheEvict` | Deletes wrong key or none | Shared key factory/catalog |
| Equating `beforeInvocation=false` with after commit | Redis evicts before DB commit | Test transaction synchronization |
| Changing DTO/serializer while keeping old key | Value read failures or wrong representation | Versioned schemas |
| Dual-reading V2 lacking permission scope | Serves unauthorized data | Skip old fallback, read source |
| Bumping search generation before index is ready | Caches old index under new namespace | Publish generation after queryable |
| `FLUSHALL` to retire one region | Wipes other caches, DB outage | Bounded exact-prefix cleanup |
| `KEYS *` in production to count entries | Blocking and overload | Metrics/bounded SCAN per runbook |
| Cleaning up while old writers still run | Keys resurrect | Stop readers/writers, drain jobs |
| Prewarming every keyword and page | Churn and source overload | Hot-set + QPS/admission budget |
| Removing code without retiring region | Dangling keys/alerts/backups | Deprecation/cleanup process |
| Blindly retrying Redis SET/DEL after timeout | Can overwrite/delete newer values | Version/idempotency/reconciliation |
| Monitoring only HIT rate | Misses staleness, security, p99, cost | Latency+freshness+source QPS |

A small typo in a name can create **a new empty region**, suddenly causing 100% MISSes, or cause readers/evictors to pick mismatched namespaces. Testing **names and configurations** prevents costly outages just as much as testing caching logic.

## 37. Checklist for Lifecycle and Naming

~~~yaml
# Operational checklist; not directly runnable Spring Boot config.
service: DATA_CACHING
chapter: Operations
topic: Cache region lifecycle management and naming conventions
region:
  name: stable-business-name-with-schema-version
  owner: assigned-and-reviewed
  sourceOfTruth: documented
  consumers: enumerated
  lifecycle: proposed-approved-canary-active-deprecated-retired
  cacheManager: explicitly-selected
  dynamicCreation: disabled-unless-approved
key:
  prefix: validated-environment-service-region
  scope: trusted-tenant-and-permission-if-required
  canonicalization: same-semantics-as-source
  hmacVersion: explicit-when-needed
  sourceGeneration: separate-from-schema-version
  rawCredentials: forbidden
  rawPersonalData: minimized
policy:
  ttl: per-region-from-freshness-budget
  admission: bounded-by-workload
  capacity: measured-and-bounded
  invalidation: after-commit-with-version-protection
  backendFailure: error-not-not-found
release:
  incompatibleChange: versioned-namespace
  mixedVersions: tested
  rollback: compatible-and-security-reviewed
  prewarm: bounded-source-qps-and-concurrency
retirement:
  oldReaders: stopped-and-verified
  oldWriters: stopped-and-verified
  asyncJobsAndLateLoaders: drained
  backupsAndRetention: reviewed
  cleanup: dry-run-exact-prefix-throttled
  flushAll: forbidden-for-region-scope
monitoring:
  - hit-miss-error-by-region-and-layer
  - read-write-load-p95-p99
  - source-qps-and-fallback
  - key-cardinality-and-memory
  - stale-reads-and-invalidation-lag
  - active-version-read-write-rate
security:
  accessControls: least-privilege
  keyLogging: redacted
  piiMetricLabels: forbidden
testing:
  - key-schema-and-tenant-isolation
  - serializer-compatibility
  - multi-jvm-invalidation
  - update-delete-rollback
  - outbox-event-replay-and-late-loader
  - canary-rollback
  - safe-decommission
~~~

Before every release or retirement, owners must answer:

1. Does the region name clearly convey business family/schema and is it finitely registered?
2. Which team owns it, which source is authoritative, and which services read/write it?
3. Do cache managers and Redis prefixes distinguish environment/service/region?
4. Do entry keys enforce proper tenant/permissions without storing raw secrets/PII?
5. Are TTL/eviction/admission grounded in workload and freshness SLOs?
6. Do key/value serializer changes require a new versioned namespace?
7. Does concurrent blue/green operation guarantee compatibility or isolation?
8. Do `@Cacheable` and invalidation adapters share the exact same key factory?
9. Does Caffeine L1 on JVM B go stale when JVM A deletes Redis L2?
10. When DB rolls back or Redis DEL times out, can stale values appear?
11. Does prewarming/cold-start cap source QPS?
12. How many reads/writes and scheduled jobs remain on a deprecated region?
13. Does cleanup have dry-run, exact approved prefix, stop rules, and rate limits?
14. Must backups/logs/heap dumps be handled after live keys disappear?
15. Post-change, are p95/p99, memory, HIT/MISS/ERROR, staleness, and source QPS dashboards in place?
16. Does the rollback plan **avoid reverting to old regions lacking permissions or compatible serializers**?

## 38. Self-Check Questions

1. How does a Spring cache name differ from a Redis physical key and an entry key?
2. Why doesn't a logical cache region automatically create an independent Redis storage quota?
3. How does one region with 10,000 entries differ in cost from 10,000 cache names?
4. Why should `cacheNames` not be generated per tenant or keyword from HTTP requests?
5. What minimum fields does a cache catalog require?
6. What benefits does a name like `productDetailV3` provide, and when is bumping V3 to V4 unnecessary?
7. When changing TTL from 5 minutes to 30 seconds, do existing entries automatically change expiration immediately?
8. How do environment identity, logical region identity, and entry identity differ?
9. Do HMAC keys replace permission checks and invalidation on revocation?
10. What dimensions must a list/search key include to avoid colliding results?
11. When should a user ID not be included in the cache entry key of a public page?
12. Does Caffeine on JVM B automatically know when JVM A calls Redis DEL?
13. Does `CompositeCacheManager` implement L1→L2 read-through caching?
14. How does `maximumSize` differ from `maximumWeight` in Caffeine?
15. Does Redis `maxmemory` enforce a separate quota for prefix `productDetailV3`?
16. Why do search pages and product details need different TTL/admission policies?
17. How do you reject requests attempting to create a cache name outside the allowlist?
18. When changing serializers, under what conditions can V2 bytes be reused in V3?
19. Distinguish key-schema version, HMAC version, source version, and search generation.
20. Why shouldn't V2 be dual-read if V2 lacks tenant scope?
21. During a rolling deploy, which namespaces must invalidation affect?
2. Does rolling back a code binary automatically roll back data written to Redis?
23. Does prewarming every search query always lower source QPS?
24. What must be measured to pick hot prewarm keys and throttle the job?
25. Why do active old writers prevent region cleanup from finishing cleanly?
26. Is `SCAN` an atomic snapshot of the entire Redis Cluster?
27. How does `UNLINK` differ from `DEL` in freeing memory?
28. Why shouldn't `FLUSHALL` be used to delete a single region?
29. Does a 60-second TTL guarantee no logs/backups/heap dumps still hold the key?
30. Which metrics prove a region is truly retired?
31. During a Redis outage, by how much can source QPS spike compared to a high-HIT state?
32. Why doesn't 99% HIT prove a cache is accurate, secure, and fresh enough?
33. Under what circumstances can an old event regress the active generation?
34. Why doesn't entity version represent the entire search index generation?
35. Design a test with two Caffeine instances and shared Redis as a product updates from v7 to v8.
36. When a product changes category, which regions/pages/counts must be invalidated?
37. How should a cross-tenant HIT incident be handled before optimizing cache hit rate?
38. Plan a safe migration from `productDetailV2` to `productDetailV3` with safe rollback.
39. List the metrics to compare before/after migrating or changing a region's TTL.
40. Draft a runbook for when an application accidentally uses the `prod` prefix in staging without wiping the entire keyspace.

## 39. Conclusion: Cache Regions Must Have Names, Owners, and End-of-Life Paths

**Cache region lifecycle management and naming conventions** are core parts of the **Operations** chapter in **DATA_CACHING**. Each region needs explicit **identity, owner, authoritative source, key/value schemas, versioning, TTL/capacity/admission, and invalidation/failure policies**. Good logical names help humans understand purpose, while keyspaces/serializers/versions ensure data remains readable across deployments.

With **Spring Cache**, keep `cacheNames` finite and specify `CacheManager` explicitly; with **Redis**, use service/environment/region prefixes, measure memory, and run bounded namespace cleanup instead of `FLUSHALL`; with **Caffeine**, remember each JVM has its own copies, capacity/GC, and staleness behavior. Separate **key schema, HMAC secret version, source entity version, and index generation** to avoid confusion during rolling deployments or rollbacks.

When creating a new region, prove its benefit and SLOs. When making incompatible changes, use versioned namespaces with canaries, budgeted prewarm, and compatibility tests. When retiring an old region, stop all reads/writes, drain jobs/late loaders, await TTL or run exact-prefix cleanup, and address backups/retention. At every stage monitor **HIT/MISS/ERROR, p95/p99, source QPS, memory, stale reads, and invalidation lag**.

**A well-operated cache region does not merely have a clear name: it has a sound contract, compatible versioning, an accountable owner, and a safe retirement process that neither disrupts data sources nor leaks information.**
