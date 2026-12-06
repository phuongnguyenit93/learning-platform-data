# Managing Keys by Data Schema Version

> **Module:** DATA_CACHING · **Chapter:** Keys and Values

Caching reduces latency and source reads, yet values stored in a cache do not necessarily remain compatible after an application changes. A key that once pointed to an old JSON string may be read by a new application into a new DTO; a key omitting `tenantId` may cause cross-scope data sharing; or search filters may change meaning while still matching an old key. **Managing keys by data schema version** proactively separates incompatible cache contracts, supports multiple versions running concurrently, and enables transitions without flushing the entire cache.

In the `DATA_CACHING` module, this design connects directly to **cache keys**, **serialization**, **TTL**, **eviction**, **invalidation**, distributed caching, Caffeine, Redis, and Spring Cache. The ultimate goal remains optimizing performance **without sacrificing correctness, freshness, or capacity**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why a new application version can fail or return wrong results when reading cache entries from an older version.
2. Distinguish **cache contract version** from software version, record version, and invalidation generation.
3. Design cache names/keys containing version, namespace, and result-affecting data dimensions.
4. Determine when to increment a version and when only entry deletion/refresh is needed.
5. Plan transitions between versions while multiple instances run concurrently, covering TTL, rollback, and capacity sizing.
6. Apply version naming in Spring Cache with Caffeine or Redis.

## 2. The Problem: Same Key, Two Data Contracts

Suppose version A stores product metadata as:

~~~json
{
  "id": 735,
  "name": "Bàn phím cơ",
  "price": 1250000
}
~~~

After an upgrade, application B wants to use a new contract:

~~~json
{
  "id": 735,
  "name": "Bàn phím cơ",
  "price": {
    "amountMinor": 1250000,
    "currency": "VND"
  },
  "stockStatus": "IN_STOCK"
}
~~~

In this example, `amountMinor` represents the currency's smallest unit; VND has 0 decimal places, so 1,250,000 VND corresponds to 1,250,000 minor units. **The type of `price` changed from number to object.** If both versions read `product:735`, application B can fail deserialization, drop fields, or misinterpret data. Conversely, application A can also misread entries written by B.

An even more dangerous change: old key `product:735` omitted tenant, while product 735 can exist across multiple tenants. When adding multi-tenancy, keeping the old key can return data belonging to the wrong owner. **This is a correctness and access-boundary failure**, not merely a format issue.

Instead of reading/writing the same key, separate them:

~~~text
catalog:product-view:v1:tenant=17:id=735
catalog:product-view:v2:tenant=17:id=735
~~~

Each keyspace must correspond to a **specific read/write contract**. During transition, release A reads/writes `v1` and release B reads/writes `v2`. On a `v2` miss, application B reads from the authorized data source and builds a value matching the new contract.

> **Note:** A version prefix only separates contracts. It does not make data fresh, replace permission checks, prevent cache stampedes, or guarantee entries in `v2` are accurate if value-building logic is flawed.

## 3. Which "Version" Is Being Managed?

The word *version* has several meanings. Confusing them leads to unnecessary key churn or missing a dangerous change.

| Version Kind | Question Answered | Example | When It Changes |
| --- | --- | --- | --- |
| **Cache contract version** (*cache schema/contract version*) | Which structure and semantics must the reader understand? | `product-view:v3` | When key, value, serializer, or read semantics change incompatibly |
| **Application version** | Which build is running? | `app 2.14.7` | Every release/build; usually **no** need to change keys on every release |
| **Data/record version** | How many times has the source record been updated? | `product.version=83` | When the entity is modified per source rules |
| **Invalidation generation** (*generation/epoch*) | Do entries in this group still belong to the active generation? | `category:42:g=19` | When invalidating a group of results without deleting each key individually |
| **Serialization version** | Which format encodes/decodes the byte payload? | `codec=json-v2` | When changing physical wire format; may live inside the cache contract |

**Do not use the application version number for every key:** a new deploy might only adjust logging, fix another endpoint, or tune SQL without changing cache interpretation. Automatically bumping `cache:vN` on every build causes extra misses and memory usage during rollout even when data remains compatible.

**Do not conflate schema version with record version:** `product-view:v3` describes *how to interpret the value*; `product.version=83` describes *the state of one product*. Changing a product's price is a data event requiring invalidation or entry refresh, typically **not requiring v4** for the entire schema.

## 4. Define the Cache Contract Before Building Keys

A solid cache contract must be specific enough for two engineering teams to interpret an entry identically:

| Element | Question to Settle | Example |
| --- | --- | --- |
| Value purpose | Caching metadata, prices, permissions, ID lists, or responses? | `ProductPublicView` |
| Value format | JSON, binary, DTO; field formats and nulls? | UTF-8 JSON, `price.amountMinor` |
| Sharing scope | Which tenants, users, price tiers, locales share it? | Partitioned by tenant + locale |
| Key canonicalization | How are parameters written/normalized? | `tenant=17:id=735:locale=vi` |
| Freshness | How stale is allowed; when must it invalidate? | 10-min TTL, delete after product edit |
| Miss strategy | Read from which source; may stale copies be used? | Query DB, map to DTO v3 |
| Security | What data must stay out of shared keys/logs/values? | No tokens or personal data in keys |
| Capacity limits | How many entries, max size, eviction? | Memory budget by working set |

When multiple services access Redis, the contract needs an **owner**: which service writes values and who may read them. Arbitrarily changing the JSON of a shared entry can break another service even when the writer deployed cleanly.

### 4.1. Recommended Key Structure

A usable template:

~~~text
<application>:<environment>:<cache-purpose>:v<schema-version>:<dimensions>
~~~

Examples:

~~~text
catalog:prod:product-public:v3:tenant=17:locale=vi:id=735
catalog:prod:product-page:v2:tenant=17:category=42:sort=newest:page=0:size=20
catalog:prod:featured-ids:v1:tenant=17:locale=vi
~~~

Each key segment has a specific role:

- `catalog`: cache namespace/owner.
- `prod`: environment; do not mix test/staging with production on shared Redis.
- `product-public`: data kind or projection; avoid confusing detail DTOs with list DTOs.
- `v3`: cache contract version.
- Trailing dimensions: **every input directly affecting content or authorized readers**, such as tenant, id, locale, sort, and filters.

There is no single mandatory format. What matters is that keys are **deterministic**, consistent across instances, observable, and governed by a project convention. Namespaces and versions do not replace application-layer authorization.

### 4.2. Information That Should Not Be Put in Keys

- Auth tokens, passwords, session cookies, raw personal information.
- Per-request timestamps or random UUIDs: virtually eliminate reuse.
- Arbitrarily serialized whole objects: field order, formatting, and serializers can drift.
- User IDs when values are truly public and identical for everyone: creates needless cardinality. Conversely, **if content differs by user, isolate properly**.

For dynamic filters, build a canonicalized representation and hash it so keys stay compact. Hashing to shorten keys **does not** guarantee secrecy; consider hash collisions, canonical string construction, and logging policies.

## 5. When Must the Contract Version Be Bumped?

Not every code change forces a version bump. Ask whether **old entries can still be read accurately by new code** and **new entries can still be read accurately by old code running concurrently**.

| Change | Bump Schema Version? | Explanation |
| --- | --- | --- |
| `price` changes from number to object | **Yes** | Old/new readers may be incompatible |
| Adding tenant to cache key scope because it was previously missing | **Yes**, plus fix authorization logic | Old keyspace did not guarantee isolation |
| Switching JSON serializer to incompatible binary | **Yes** or use compatible envelope/migration | Readers must understand new byte format |
| Changing "top products" algorithm, altering value semantics | **Should bump** | Same key now has new semantic result |
| Changing sorting or filter canonicalization in key | **Usually yes** | Old and new keys may map differently |
| Adding only an optional JSON field safely ignored by old readers | **Depends on contract** | Keep version only if two-way compatibility is proven during mixed rollout |
| Updating a product's price | **No** | This is data invalidation/update, not a schema change |
| Optimizing SQL with unchanged output | **No** | Cache contract stays intact |
| Increasing memory limit or changing eviction algorithm | **No** | Operational policy change, not entry interpretation |
| Increasing/decreasing TTL | **Not necessarily** | Lifetime policy change; verify old entry TTLs satisfy new requirements |

**Practical rule:** Bump the version if you cannot guarantee that current readers and concurrently deployed readers interpret **the exact same value, permission scope, and semantics**.

### 5.1. "Adding a Field" Is Not Automatically Safe

Suppose old JSON is:

~~~json
{"id": 735, "name": "Bàn phím cơ"}
~~~

New JSON is:

~~~json
{"id": 735, "name": "Bàn phím cơ", "visible": true}
~~~

If the new reader treats missing `visible` as `false`, old cache entries can hide active products. Even though it only **adds a field**, this change is semantically incompatible. Conversely, if the new reader defines a safe default, the old reader ignores unknown fields, and no permissions changed, you may keep the current version. Base the decision on the **actual contract**, not superficially adding/removing fields.

### 5.2. Changing Meaning Without Changing Type Is Even More Dangerous

`price: 1250000` might have meant VND, and later be interpreted as cents/minor units. Decoders still parse the number with **no exception**, yet return wrong prices. Versioning must account for **semantics**, not just data structure.

## 6. Transitioning v2 → v3 Across Multiple Instances

A shared Redis may be accessed concurrently by v2 and v3 applications during a rolling deployment. Separating keyspaces lets each version read the format it understands.

~~~mermaid
flowchart LR
    A["Old app instances"] --> B["Keyspace product-public:v2"]
    C["New app instances"] --> D["Keyspace product-public:v3"]
    B --> E["Authoritative source: DB/service"]
    D --> E
    F["Product update event"] --> G["Invalidate active keyspaces"]
    G --> B
    G --> D
~~~

### 6.1. Safe Rollout Playbook

**Phase 0 — Preparation**

1. Document old keyspace, old schema, TTL, entry counts, invalidation paths, and active consumers.
2. Design `v3`: value, key dimensions, serializer, expiry, permission scope, miss-read policy.
3. Verify resources can hold both keyspaces side by side; set bounds on old keys.
4. Add per-cache/per-version metrics and a rollback plan.

**Phase 1 — Canary / Partial New Code Rollout**

1. Old instances continue reading/writing `v2`.
2. New instances **read only `v3`**. On miss, read authoritative source, build DTO v3, and write `v3`.
3. Any mutation affecting both active versions must refresh or invalidate **both v2 and v3** per the confirmed strategy.
4. Monitor miss bursts, p95/p99, DB CPU, decode errors, Redis memory, and staleness rate.

**Phase 2 — Complete Rollout**

1. Confirm no v2 readers/writers remain (including jobs, workers, standby instances).
2. Stop v2 write paths and v2 invalidation code **after** verifying zero remaining consumers.
3. Let old TTLs expire or clean by verified, bounded namespace with a recovery plan.
4. Monitor capacity reclamation rate and stabilized v3 hit rate.

**Phase 3 — Retire Old Contract**

Remove v2 support code only when rollback no longer needs v2 or rollback is designed to re-warm v2 from the authoritative source.

### 6.2. Why Not Automatically Fall Back from v3 to v2?

An **unsafe** read pattern:

~~~text
GET key_v3
  miss -> GET key_v2
          -> deserialize as v3  (dangerous)
~~~

Reading `v2` as `v3` repeats the exact version bug versioning was introduced to prevent. If you genuinely want to reuse old data, build an explicit, tested **v2 → v3 transformer** and prove:

- Old values contain enough information to produce the new semantics.
- It never crosses tenant/permission boundaries or uses overly stale data.
- v2 decoders and transformers never confuse v2 payloads with new ones.
- Error and missing-value handling exists; if conversion fails, read the authoritative source.

For changes to permissions, currency, pricing calculations, or business logic, it is usually safer and easier to verify if you **skip old cache entries and reload from source**.

### 6.3. Is Dual-Write Necessary?

Requirements may arise to write both `v2` and `v3` temporarily to support legacy systems, yet dual-write adds overhead and risks one write failing and leaving two caches inconsistent. Implement it only when a real consumer requires it, contract conversion is exact, and error handling is clear. In most cases, having **each version write only to its own keyspace and read source on miss** suffices.

### 6.4. Rollback Scenario

If rolling back to v2 code:

- If v2 keys still exist and remain valid: old code can use them.
- If v2 keys expired via TTL: old code reloads from source, provided source and data mapping remain compatible.
- If DB schema or business changes prevent old code from reading the source, cache versioning **cannot solve** rollback; a separate source compatibility plan is needed.
- Never reconstruct v2 keys from DTO v3 by arbitrary casting.

Successful rollback requires testing both **warm cache** and **empty cache** scenarios.

## 7. TTL and Invalidation Across Multiple Versions

Keeping v2/v3 side by side increases invalidation work. Depending on data type, one mutation can affect not only the object ID but also ID lists, query results, and paginated views.

Example event `ProductUpdated(tenant=17, id=735)`:

~~~text
DB commits change to product 735
  |
  +-- evict product-public:v2:tenant=17:id=735
  |
  +-- evict product-public:v3:tenant=17:id=735
  |
  +-- invalidate affected groups/pages/queries whose data or membership changed
~~~

You cannot always delete every affected query simply by listing entries **currently containing** ID 735. If the update makes the product **newly match** a filter, previous queries that did not include the ID also become stale. Use short TTLs per requirements, category epochs/versions, or dependency tracking when truly necessary.

### 7.1. TTL Is Not Schema Migration

Setting a 5-minute TTL on v2 keys means entries can expire after that window if not refreshed per policy; it does not prove a v3 reader can decode v2. Conversely, deploying `v3` without TTL design can leave v2 keys consuming memory for a very long time, especially on caches without expiry.

Pragmatic recommendations:

- Define **TTL per keyspace** and how long old readers remain active.
- Use **write-based expiration** to bound data age; relying solely on `expire-after-access` can keep hot keys alive indefinitely.
- Allow TTL jitter on large key groups to reduce simultaneous expirations without exceeding maximum committed staleness.
- Treat eviction as a capacity bound, **not** a freshness guarantee.
- When deleting keys on source changes, trigger invalidation tied to **successful commit** while managing races between miss reads and mutations.

### 7.2. Both Version Forms Can Coexist

Sometimes both contract version and generation are needed:

~~~text
catalog:prod:category-page:v3:tenant=17:category=42:g=19:page=0:size=20
~~~

Here:

- `v3` changes only when page key/value/serializer/semantics change.
- `g=19` increments when category 42 data changes in a way that invalidates older pages.

Bumping `g` avoids needing to know every old page key, yet leaves old keys **unreferenced** until TTL/eviction. Measure memory and determine a generation store shared consistently across instances. If generations live in Redis and Redis fails, define clear fallback behavior; do not increment generations locally per instance by default.

## 8. Practice with Spring Cache: Versioning in Cache Name

For a public DTO scoped by tenant and product ID, a straightforward approach puts the version in the **cache name**. Spring Cache uses cache name plus key to partition entries per provider.

~~~java
public record ProductPublicViewV3(
    long id,
    String name,
    long amountMinor,
    String currency,
    String stockStatus
) {}
~~~

~~~java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV3",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPublicViewV3 getPublicView(long tenantId, long productId) {
        return repository.findViewV3(tenantId, productId).orElse(null);
    }
}
~~~

In this design:

- `productPublicViewV3` is the logical cache namespace bound to the DTO contract.
- The key holds `tenantId` and `productId` to isolate results within the permitted scope.
- `unless = "#result == null"` only skips caching nulls; if negative caching is needed, design it explicitly.
- Never place user- or price-tier-specific data into this namespace if the key does not capture those variants.

**Providers affect physical key storage:** with `RedisCacheManager`, cache name typically participates in the Redis key prefix per config; with `CaffeineCacheManager`, cache name selects an in-memory region inside each instance. Do not rely on assumptions about delimiters or default serialization; inspect actual configuration and generated keys.

### 8.1. Version the Cache Name or Version the Key?

Both options are valid and serve different needs:

| Approach | Example | Best When |
| --- | --- | --- |
| Put version in cache name | `productPublicViewV3` + `tenant:id` | Entire cache shares one contract; easy to configure TTL/metrics per cache |
| Put version in key | `productPublicView` + `v3:tenant:id` | One cache name holds multiple variants; must align shared eviction/TTL policies |
| Put version in both | `productPublicViewV3` + `v3:tenant:id` | Usually redundant; use only with clear reason (e.g., distinct tiers with independent namespaces) |

Pick **one consistent convention** per provider and operational model. For annotation-driven Spring Cache, versioning the cache name is usually simpler. For direct Redis usage, versioning in the key prefix improves visibility and migration.

### 8.2. Configure TTL at the Provider, Not `@Cacheable`

Illustrative Java configuration for Redis cache with Spring Data Redis (verify against your library version):

~~~java
@Bean
RedisCacheManagerBuilderCustomizer cacheVersionTtls() {
    return builder -> builder.withCacheConfiguration(
        "productPublicViewV3",
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(10))
            .disableCachingNullValues()
    );
}
~~~

This only shows how a cache name binds to a TTL policy. To run, you need proper imports, Spring Data Redis starter, and connection/serializer settings. **Do not assume** JSON DTO v3 is compatible with an old serializer. Align serializer configuration between producer and consumer; for data shared across services, define an explicit schema/codec.

With Caffeine, configure per-cache-name TTL and `maximumSize` depending on the `CacheManager`. Instances maintain independent caches; bumping the version in a cache name does not broadcast invalidation to older instances.

### 8.3. Limits of Annotations During Invalidation

For example, `@CacheEvict(cacheNames = "productPublicViewV3", key = "...")` can delete an entry by ID, yet you must check:

1. Did the DB write **commit** before deleting the cache?
2. During rolling deployment, are any instances still reading/writing `productPublicViewV2`?
3. Does that record also appear in cached queries, categories, or pages?
4. Do other write paths (batches, jobs, admin APIs) bypass the evicting method?

With standard proxy interception, self-invocation inside the same bean bypasses the Spring Cache interceptor. Also verify transaction and cache advice ordering; simply adding `@CacheEvict` does not guarantee **after-commit** eviction in every case. For critical mutations, consider an after-commit or outbox mechanism suited to your architecture.

## 9. Direct Redis: Namespaces and Keyspace Limits

When using Redis directly instead of Spring Cache, you might write:

~~~text
SET catalog:prod:product-public:v3:tenant=17:id=735
    <serialized ProductPublicViewV3>
    EX 600
~~~

This syntax illustrates the idea (payload may be JSON/binary), not a literal copy-paste command with `<...>`. Redis keyspaces have **no true hierarchical structure** on colons: prefixes are naming conventions, not authorization controls.

### 9.1. Avoid Global Flushes or Server-Blocking Key Listings

In shared environments, never use `FLUSHALL`/`FLUSHDB` just to migrate one cache contract. Both affect data far outside your scope. `KEYS` on a large keyspace can stall Redis via synchronous scanning.

Typically prefer:

- New version + TTL so old keys drain naturally.
- If active cleanup is needed, run **bounded `SCAN` with batched deletes**, strictly on a verified prefix under an operational plan; `SCAN` does not yield a point-in-time snapshot and may return duplicates, so cleanup must be idempotent.
- Use capacity/keyspace metrics to confirm proper cleanup.

Remember that Redis entries may lack a TTL if legacy code never set expiry. In that case, waiting for expiration alone will **not** reclaim memory.

### 9.2. With Multiple Cache Tiers

A service may put Caffeine in front of Redis:

~~~text
API -> Caffeine (local v3) -> Redis (shared v3) -> Database
~~~

Both tiers must understand the same `v3` contract; if Caffeine holds v2 objects while Redis moved to v3, changing the Redis version **does not fix** the local cache. Update cache names across both tiers, and design invalidation for local copies when data must be fresher than TTL.

Versioning does not replace *cache stampede* protection: when `v3` starts cold, multiple instances can simultaneously query the origin for the same hot key. Consider controlled warming, per-key concurrency limits, TTL jitter, or cross-instance coordination when risk is significant.

## 10. Estimating Version Transition Cost

Illustrative numbers:

- `v2` has 100,000 entries averaging **2 KiB payload** each.
- `v3` is expected to have a similar entry count and size; rollout temporarily keeps both versions.

~~~text
One keyspace:
100,000 × 2 KiB = 200,000 KiB ≈ 195.3 MiB payload

Two coexisting keyspaces:
2 × 195.3 ≈ 390.6 MiB payload
~~~

This figure **excludes** Redis/Caffeine overhead, key bytes, allocator overhead, fragmentation, serializer overhead, replicas, buffers, and size differences in new values. Actual usage must come from measurement, not direct payload extrapolation. If Redis sits near `maxmemory`, rolling out `v3` can trigger continuous evictions of hot keys across both v2/v3, hurting hit rate and spiking DB load.

Cost also comes from **cold misses**: each new `v3` instance or Redis `v3` keyspace can create a miss wave during deploy. Measure:

- Miss/hit rate by `v2`, `v3`, and low-cardinality tenant/data groups.
- Request p95/p99 latency; duration and count of origin reads on miss.
- Entry growth rate, memory used, evictions, expired keys.
- Deserialization errors, schema mismatch errors, wrong-context responses.
- Number of instances/jobs still using the old contract.

An "exception-free" rollout can still fail if prices, permissions, or memberships are wrong without throwing technical errors.

## 11. Real-World Pitfalls to Avoid

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Changing value type/meaning while keeping old key | Wrong type or semantic misread | Bump schema version or run tested migration |
| Tying version to every build number | Constant cold caches, wasted RAM, higher origin load | Bump only on incompatible contracts |
| Bumping version yet omitting tenant in new key | Keeps returning wrong-scope data | Include all value-determining dimensions and check permissions |
| Reader v3 falling back directly to v2 bytes | Bad decode, misses business-logic changes | Read source on miss or use safe, tested transformer |
| Invalidating only v3 while v2 still serves | Users on old instances keep seeing stale data | Maintain invalidation for every active keyspace |
| Assuming TTL guarantees all old entries are gone | Entries without TTL or `expire-after-access` linger | Audit expiry/consumers, clean scoped keys when needed |
| Incrementing generation on every read | Hit rate near 0 | Increment generation only when dependent data changes |
| Rolling out into Redis near RAM limit | Mass evictions, DB spike | Budget two keyspaces, pace rollout, prewarm |
| Flushing entire Redis to "fix cache" | Wipes unrelated caches/data | Isolate namespaces and run targeted cleanup |
| Updating only Redis while forgetting local Caffeine | Instances keep serving old values | Design versioning and invalidation across all cache tiers |

## 12. Design Exercise

A course-management application exposes `GET /courses/{id}`. It currently stores:

~~~text
Key: course:735
Value: {"id":735,"title":"Redis căn bản","price":990000}
TTL: 30 minutes
~~~

A new requirement changes price to `{"amountMinor":990000,"currency":"VND"}` and mandates tenant isolation. The system runs 12 instances, performs a 20-minute rolling deployment, and uses shared Redis plus local Caffeine.

**Requirements:**

1. Propose key v2 and define value v2.
2. Should v2 misses fall back to reading `course:735`? Why or why not?
3. When course 735 changes price while both versions are running, what must happen?
4. List memory and DB-load risks when introducing v2.
5. Propose at least four metrics to track whether the rollout succeeds.

### Suggested Solution

**1.** A key could be `learning:prod:course-public:v2:tenant=17:id=735`. Value v2 makes the currency schema explicit; if courses have permissions or per-learner pricing, include matching dimensions **or separate caches**.

**2.** Do not decode the old key directly, because JSON and price semantics are incompatible, and the old key lacks tenant. Let v2 misses load tenant-scoped data from source and build v2 values. Convert from v1 only if proven safe regarding permissions and accuracy.

**3.** After a successful source mutation, invalidate object keys across **every active version**. Also check collections/pages containing the course and local Caffeine caches on each instance. If permissions or prices require strong consistency, choose a read strategy beyond cache-aside + TTL.

**4.** Coexisting versions raise memory usage; cold v2 triggers origin query bursts; v1 keys without TTL or uncleaned local caches can linger. Monitor and provision headroom accordingly.

**5.** Monitor API p95/p99, hit/miss by version, DB queries/s, Redis memory/evictions, entries per version, decode errors, and price staleness/accuracy. Consider the rollout successful only when both **correctness** and performance meet requirements.

## 13. Checklist Before Bumping a Cache Schema

~~~text
Cache name / owner:
Current version -> new version:
Why incompatible (key, value, serialization, semantics, permissions)?
Do key dimensions cover tenant, permissions, locale, filters, and version?
Are value v3 and encode/decode rules fully defined?
Can old and new code run side by side?
Do new readers handle misses via authoritative source or transformer?
Which mutations must invalidate both versions during rollout?
Related object / query / page / collection caches?
TTL of each version; could old keys lack expiry?
RAM budget and cost of warming the new cache?
Rollback scenarios with warm/empty/stale caches?
Metrics and rollout abort criteria?
Criteria to retire v2 consumers and clean old keyspace?
~~~

Key management by schema version succeeds when **each reader understands its own entries**, data is shared within valid boundaries, source updates propagate within freshness requirements, and transitions do not cause overload. Versioning separates contracts; real effectiveness still depends on proper TTL/invalidation and measured system metrics.
