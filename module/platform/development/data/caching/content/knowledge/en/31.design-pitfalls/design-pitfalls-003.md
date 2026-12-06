# Setting the Same TTL for All Data Types

## Learning Objectives

In the **Design Pitfalls** chapter of the **DATA_CACHING** module, setting the same TTL (*time to live*) for every cache is one of the easiest ways to build a system that **looks simple yet is wrong on freshness or wasteful with resources**. Rarely changing category labels, frequently updated promotional prices, inventory that must reflect changes quickly, permissions that must be revoked on time, and `NOT_FOUND` markers should not share a single "30-minute TTL" merely because they all use Redis or Caffeine.

The goal of DATA_CACHING is to reduce latency and source load while controlling **correctness, freshness, and capacity**, from key design, TTL, eviction, invalidation, and stampede protection to distributed caching with Caffeine, Redis, Spring Cache, and real-world measurement. This lesson explains how to detect and fix the **one-TTL-for-all-data anti-pattern**, while distinguishing cases where TTL alone cannot satisfy security or consistency requirements.

After this lesson, you will be able to:

- Explain why a global TTL causes **stale data** for volatile data and **unnecessary MISSes** for stable data.
- Classify caches by **sensitivity, volatility, freshness SLA, reuse frequency, source load cost, value size, and invalidation mechanism**.
- Distinguish `expireAfterWrite`, `expireAfterAccess`, absolute TTL, **soft TTL**, **hard deadline**, refresh, invalidation, and eviction.
- Propose **per-data-class TTLs** instead of arbitrary per-key values or a single global constant.
- Apply **remaining TTL** when promoting Redis L2 → Caffeine L1 without accidentally extending source data age.
- Design safe TTLs for **product price, inventory, catalog metadata, search results, negative caches, permissions, personalized content, sessions, and versioned immutable assets**.
- Recognize when to **skip caching**, require authoritative reads, or use invalidation/versioning rather than relying on TTL.
- Configure per-cache expiry in Caffeine, Redis, and Spring Cache, understanding the limits of `@Cacheable` and Redis key TTLs.
- Use jitter, single-flight, and origin load budgets to curb cache stampedes when many keys expire together.
- Build a test matrix with fake clocks, Redis TTL/PTTL, invalidation, races, `sourceVersion`, and per-key/per-tier policies.
- Measure effectiveness using **valid HITs, stale served, origin QPS, p95/p99 latency, memory, expirations/evictions, and error rates**, rather than global hit rate alone.

## 1. Context: One Global TTL Governing Many Data Types

Suppose an e-commerce system configures:

```yaml
spring:
  cache:
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=1800s
```

And a default Redis cache:

```text
DEFAULT_TTL = 30 minutes
```

The cache names:

```text
categoryTree
productDetails
productPrice
inventoryAvailable
catalogSearchPage
userEntitlements
productNotFound
promotionBanner
```

At first glance, every entry expires automatically in 30 minutes with minimal config and easy comprehension. In business terms, however, some data changes multiple times within 30 minutes, some stays stable for days, and some **must never serve a revoked permission even once**.

### 1.1. Two Opposing Harms

**TTL too long** relative to the freshness budget:

- Old prices shown after a promotion ends.
- Cache shows in-stock when the source is sold out.
- Search results still contain invalid products.
- `ALLOW` permissions survive after revocation.
- Negative `NOT_FOUND` caches mask newly created resources.
- Large values linger, consuming memory and evicting hotter entries.

**TTL too short** relative to data characteristics:

- Rarely changing category metadata still hits the database every 30 seconds.
- CDNs keep revalidating an immutable versioned icon.
- Caches expire repeatedly during traffic peaks.
- Origin load and Redis writes rise, raising cost and p99.
- Many keys expire close together, triggering MISS cascades / cache stampedes.

**Conclusion:** TTL must come from **the data contract** and staleness tolerance, not from a convenient pre-filled configuration value.

## 2. What TTL Is — and What It Is Not

TTL is typically **how long the cache backend allows a key to remain valid** from a reference point, such as write time.

```mermaid
flowchart LR
    A["T0: write value v41"] --> B["T0 + TTL: policy expires"]
    B --> C["T1: lookup -> MISS/refresh"]
    C --> D["T2: load source v42"]
    D --> E["Publish new value"]
```

Yet TTL does not mean:

- The source data is guaranteed to change right when TTL expires.
- The cache automatically detects source changes before the deadline.
- Revoked permissions are invalidated immediately.
- Expired values vanish physically down to the exact millisecond.
- Redis deletes copies sitting in Caffeine, CDNs, browsers, or backups.
- Eviction cannot happen before TTL.
- Cache MISS count equals expired entry count.
- A longer TTL always raises hit rate and lowers total latency.

### 2.1. Where Does TTL Usually Start?

With Redis `SET key value EX 60`, the Redis key's TTL starts from that `SET` command. With Caffeine `expireAfterWrite(Duration.ofSeconds(60))`, the deadline is tied to entry write/replacement per policy. Never equate **60 seconds since writing to L1** with **60 seconds since the source snapshot was produced**.

### 2.2. TTL as a Hard Age Cap or Just One Tool?

**Backend TTL** governs the local key's lifetime. A **business hard deadline** defines the final moment a value may be served. Once data flows source → Redis → Caffeine, the hard deadline must travel with the value or be enforced by revalidation/version gates.

### 2.3. TTL Is Only One Dimension of a Freshness Strategy

You can combine:

- Short TTL + authoritative read.
- Moderate TTL + event invalidation.
- Long TTL + content-addressed immutable key.
- Soft TTL + background refresh + hard deadline.
- Max TTL + `sourceVersion`/generation watermark.
- No caching for certain security-critical reads.

No single strategy fits every domain.

## 3. Define Freshness Requirements Using Business Examples

Before picking durations, the development team must ask:

> "If the source changes right after a value is cached, how long at most may the application still return the old value, under what conditions, and to whom?"

Answers vary dramatically:

| Data | Primary Freshness Question | Notes |
| --- | --- | --- |
| Category tree | How long can a stale category name appear? | Usually low churn, has invalidation |
| Product description | Does a stale description cause harm? | Can be longer than price/inventory |
| Product price | Does a stale display price cause bad transactions? | Checkout should confirm authoritative price |
| Inventory | Must "in stock" be exact when ordering? | Needs authoritative reservation/check |
| Search page | How stale may membership/order/count be? | Invalidation broader than single entity |
| User permission | After revoke, may reads still succeed? | May need immediate effect; TTL alone fails |
| Negative NOT_FOUND | After CREATE, how long may absence be reported? | Short TTL, invalidate on create |
| User recommendations | How much staleness is acceptable? | May be stale, must match principal/scope |
| Immutable asset | Can bytes change under the same URL? | If URL has content hash, long cache works |
| Session state | Is an expired/revoked session still valid? | Must not exceed auth/session deadline |

**Durations in the following table are pedagogical starting assumptions for reasoning, not direct production recommendations:**

| Data Class (Assumed) | Experimental Starting TTL | Additional Conditions |
| --- | --- | --- |
| Low-churn category labels | 30 minutes–6 hours | Invalidate on admin edit |
| Product descriptions | 5–30 minutes | Content version or event |
| Displayed price | 5–30 seconds | Per SLA; revalidate at checkout |
| Inventory hint | 1–5 seconds or bypass | Reservation uses true source |
| Search result page | 15–60 seconds | Query generation & membership invalidation |
| Negative NOT_FOUND | 3–15 seconds | Invalidate after CREATE/RESTORE |
| Permission/ALLOW | **Do not rely on TTL as a revocation guarantee** | Authoritative check/epoch/read barrier |
| Per-user recommendation | 1–10 minutes | Principal/visibility scope, personalization epoch |
| Content-hashed asset | Days–months per HTTP policy | Immutable URL with versioning |
| Session token validity | Never exceed session/auth expiry | Revoke/rotation must be enforced |

Never pick TTLs from a table before measuring **SLAs, write rates, read reuse, capacity, security, and actual failure modes**.

## 4. Four Root Questions for Grouping TTLs

For each cache name, determine:

1. **S:** How long is an old value acceptable (*staleness budget*)?
2. **V:** Does the source change steadily, in spikes, or on schedules?
3. **R:** How often is a key likely to be re-read (*reuse distribution*)?
4. **C:** How much latency, CPU, I/O, memory, and network does each MISS and cached value cost?

Add two non-negotiable constraints:

5. **A:** Who is allowed to see it? Are there revocations, tenant, or per-user scopes?
6. **I:** Is there reliable invalidation/versioning after source changes?

### 4.1. Measuring Update Frequency Alone Is Not Enough

Data updated once a day on average where that update is a permission revocation **cannot tolerate 24 hours of staleness**. Conversely, a telemetry table updated every second for a dashboard refreshed every 5 minutes can cache aggregated results much longer.

### 4.2. Measuring Read QPS Alone Is Not Enough

A key read 100,000 times/minute and a key read once/month can both hold price data, yet their memory/reuse economics differ completely. Giving a long TTL to a cold low-reuse key yields few HITs and risks evicting hot keys.

### 4.3. Classify by Cache Name, Not by Redis Instance

One Redis cluster serving products, carts, search, and sessions does not imply all keys share one freshness contract. A default TTL can serve as a **safety net**, while explicit policies are defined per cache family.

## 5. The Pitfall of a Single Global TTL Constant

Anti-pattern in code:

```java
public static final Duration CACHE_TTL =
        Duration.ofMinutes(30);
```

Then every cache uses it:

```text
productPrice   -> CACHE_TTL
categoryTree   -> CACHE_TTL
inventoryHint  -> CACHE_TTL
negativeById   -> CACHE_TTL
userPermission -> CACHE_TTL
```

Four consequences follow:

- **Cannot express differing SLAs** without sneaking in hidden exception logic.
- **Difficult tuning:** lowering TTL to fix stale prices increases category DB load.
- **Poor observability:** aggregate hit rate hides stale prices and category misses.
- **Risky migrations:** cache groups with different risk profiles get deployed/changed together.

### 5.1. Is a Default TTL Completely Wrong?

No. **A default TTL can serve as a defensive cap for caches missing an explicit policy**, but it must never serve as the freshness contract for all data types. A sound design can:

- Reject cache names with no registered policy.
- Use a short default TTL in test environments.
- Declare policies per cache family.
- Require policy review when adding any new cache.
- Forbid caching sensitive data without an explicit policy.

### 5.2. Avoid the Opposite Anti-Pattern: Uncontrolled Per-User Arbitrary TTLs

If every request picks an ad-hoc TTL, the system becomes hard to observe, hard to test, and prone to cardinality/capacity issues. Generally **group by data class**, using per-entry TTLs only when backed by an authoritative source deadline or explicit business contract.

## 6. How to Think: TTL From "Permitted Staleness"

Suppose the business defines:

```text
Price on product page:
  allowed stale <= 20 seconds

Stock display hint:
  allowed stale <= 3 seconds

Category tree:
  allowed stale <= 2 hours

Authorization:
  revoked permission must not grant access
  after revoke is effective
```

**First step:** pick hard deadlines or invalidation mechanisms that actually enforce these limits. Setting Redis TTL=20s is insufficient if Caffeine L1 lives 5 minutes, public CDN sets `s-maxage=60`, or a stale loader race resurrects the entry.

### 6.1. Hard TTL vs. Soft TTL

- **Soft TTL:** threshold when a value needs refreshing; stale responses may still be served within an allowed window.
- **Hard TTL:** after this point, the value must never be served.
- **Stale-while-revalidate:** allows serving past soft TTL yet **before hard TTL** when domain rules permit; background refresh is bounded.
- **Idle TTL:** expires after inactivity; mainly optimizes capacity and **does not bound age since source commit**.

### 6.2. Timeline Example

```text
Snapshot v41 created: T0
Soft TTL: 20 seconds
Hard TTL: 60 seconds

T0..T+20:  fresh, HIT
T+21:      may serve stale while refresh starts
T+50:      still permitted stale if policy allows
T+60:      hard deadline, reject even if refresh failed
T+70:      must load fresh/return controlled error
```

**Important:** for pricing, inventory, or permissions, domains may forbid **stale-while-revalidate**. Never apply soft/hard formulas blindly across every data class.

## 7. expireAfterWrite, expireAfterAccess, and refreshAfterWrite

### 7.1. expireAfterWrite

Measures time since write/replacement as defined by the provider. Useful when you need a relative age since cache population, **provided you also bound against hard source deadlines when loading aged values from L2**.

```java
Cache<String, ProductView> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(5))
        .maximumSize(10_000)
        .build();
```

### 7.2. expireAfterAccess

Resets expiration on provider-counted accesses. Good when the main goal is pruning **cold entries**, yet does not enforce hard source freshness on its own.

```java
Cache<String, CategoryView> cache = Caffeine.newBuilder()
        .expireAfterAccess(Duration.ofMinutes(30))
        .maximumSize(10_000)
        .build();
```

A hot category read continuously can live indefinitely. If category updates must appear within 5 minutes, add explicit invalidation/version checks or a source-age cap.

### 7.3. refreshAfterWrite

On a `LoadingCache`, entries become eligible for refresh after the configured interval; refreshes are typically triggered on access rather than a background scheduler refreshing every key at the exact second. Stale values may continue to be served while refreshing.

```java
LoadingCache<String, ProductView> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .refreshAfterWrite(Duration.ofSeconds(20))
                .expireAfterWrite(Duration.ofSeconds(60))
                .build(key -> source.loadProduct(key));
```

`source` is an application dependency. Test loader errors, concurrent refreshes, and **stale served vs. hard source deadline**. Caffeine `expireAfterWrite` here limits time since cache insertion, not authoritative `validUntil` if the source snapshot was already aged.

### 7.4. Expiration Is Not Immediate Cleanup

Caffeine cleans expired entries opportunistically during reads/writes/maintenance; Redis uses lazy and active expiration. `RemovalCause.EXPIRED` and Redis `expired_keys` reflect when the provider noticed/deleted the entry, not proof a deadline is ignored if callbacks do not fire on the exact second.

## 8. Fixed TTL, Per-Entry TTL, and Absolute TTL

A product entry may carry a source deadline, a promotion an `endAt`, and a session an `expiresAt`. They do not need the same fixed seconds:

```text
Source.validUntil = 12:05:00
Now                = 12:04:45
configured max TTL = 60 seconds

remaining TTL = 15 seconds
effective TTL = min(60, 15) = 15 seconds
```

Formula:

\[
T_{\mathrm{effective}}
=\max\bigl(0,\min(T_{\mathrm{policy}},D_{\mathrm{source}}-t_{\mathrm{now}})\bigr)
\]

Once an entry is hard-expired, **do not cache it** or reject it; never write `Math.max(1,...)` to keep a disallowed value alive.

### 8.1. Value Envelope Example

```json
{
  "schemaVersion": 3,
  "tenantId": "t1",
  "sourceVersion": 42,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "payload": {
    "sku": "SKU123",
    "displayPriceMinor": 1250000,
    "currency": "VND"
  }
}
```

Example `generatedAt`/`validUntil` timestamps must come from a trusted source or policy; client-supplied timestamps are not authoritative.

### 8.2. Clock Skew Pitfalls

If pods have clock drift and compute remaining deadlines independently, a pod could over-extend validity. Monitor NTP/clock skew, pick authoritative timestamps, keep safety margins, and account for timestamp precision and Redis server expiration semantics. Never use local clocks as a substitute for `sourceVersion`.

## 9. Separate TTLs for "Source Entities" vs. "Derived Data"

A product detail view and a search listing have different lifecycles:

```text
productById:
  key=(tenant,SKU)
  value=ProductCard snapshot

catalogSearchPage:
  key=(tenant,visibility,filters,sort,page,currency,queryRevision)
  value=(IDs,totalCount,facets,order)
```

If SKU123's price rises from 900,000 to 1,200,000, a listing filtered by `price<=1000000` must **exclude SKU123** within SLA. Updating only `ProductCard` does not alter cached page IDs or counts.

### 9.1. Appropriate TTLs and the Invalidation Graph

- Identity snapshots get TTLs matching the freshness of the fields they hold.
- Search pages get TTLs matching membership/ranking/count SLAs, often different from detail views.
- Update events can invalidate multiple page keys; if enumerating all affected keys is infeasible, use query generations, versioned namespaces, or short SLA-compliant TTLs.
- Split a combined cache holding **price, description, and inventory** into separate read models when ages differ sharply and access patterns allow.

### 9.2. Never Use TTL to Hide Key Bugs

If a key omits tenant, currency, or visibility, even a 1-second TTL can leak data for a full second. **Key correctness and authorization are prerequisites**; TTL cannot fix key collisions.

## 10. Positive Cache, Negative Cache, and Source Errors

When the source returns:

```text
FOUND
NOT_FOUND
FORBIDDEN
TIMEOUT
OVERLOADED
```

do not force every outcome under one TTL.

| Outcome | Cache Behavior |
| --- | --- |
| FOUND | Follow data class / `validUntil` |
| Authoritative NOT_FOUND from source | Optional negative marker with short TTL and proper scope |
| EMPTY_QUERY_RESULT | Cache per query class if authoritative |
| FORBIDDEN | Authorize per request; never turn into shared NOT_FOUND |
| TIMEOUT | Error; never cache as null/empty |
| OVERLOADED | Error/backpressure; never cache as NOT_FOUND |
| Redis ERROR | Cache backend error, not Redis MISS |

### 10.1. Why Negative TTLs Usually Need to Be Short

An ID absent at T0 may be CREATED at T+3s. If a `NOT_FOUND` marker lives 30 minutes, the newly created resource stays hidden. Use a very short TTL + invalidation on CREATE/RESTORE; exact choices depend on SLA and source capacity.

### 10.2. Security Scope

User A lacking permission to view product 123 does not prove the product does not exist. A shared negative cache missing tenant/principal/visibility scope can hide data from User B or leak existence via timing. Never emit raw identifiers or PII in metric labels.

### 10.3. Do Not Cache Errors via @Cacheable

Catching a source timeout and returning `List.of()` lets `@Cacheable` store a bogus "empty" result. Failure-path tests must assert zero cache writes, accurate error metrics, and bounded concurrency on source fallbacks.

## 11. Permissions and Sessions: TTL Must Not Be the Sole Authorization Mechanism

An `ALLOW` permission cached for 30 minutes:

```text
T0 user A has READ permission on document D
T1 cache ALLOW
T2 admin revokes A
T3 A keeps reading; cached ALLOW still valid
```

If security contracts require revocations to take effect immediately, **no positive fixed TTL guarantees that**.

You need:

- Boundary authorization running on every request, even on data cache HITs.
- Authoritative revocation checks or policyEpoch/generation/read-barrier protocols per SLA.
- Critical control state protected from eviction so epochs never "roll backward."
- Never wrapping mandatory authorization inside a `@Cacheable` method body.
- Never serving stale ALLOW indefinitely when the permission authority fails.

### 11.1. Session Validity Is Not Cache TTL

A Redis session key living 1 hour does not mean a revoked access token stays valid for 1 hour. Effective validity is bounded by session/token expiration, logout, revocation, and server-side policy. Test cases where tokens expire before the Redis key TTL.

### 11.2. Even Tiny TTLs Carry Risk

Within even a single millisecond after revocation, stale data can leak without an authority gate. When contracts demand **strict revocation**, the right option is usually skipping simple ALLOW caching or using a consistency-enforcing protocol rather than shrinking TTL from 30 minutes to 1 second.

## 12. Mutable Pricing and Inventory: Separate Display From Transactions

### 12.1. Product Price

A storefront can display cached prices with short TTLs and invalidation events. Yet at checkout, the order must confirm price and promotion eligibility from the authoritative source (or transactional pricing service) before committing the charge.

```text
Catalog page:
  cache displayed price with bounded staleness

Checkout:
  revalidate price and promotion eligibility
  under transactional/business consistency rules
```

A stale display price hurts UX; a stale committed charge causes financial harm. The two endpoints do not have to share the same cache strategy.

### 12.2. Inventory Hints

An "in stock" badge can use a very short cache, while **reservation and stock deduction** must check the source with concurrency controls against overselling. Even TTL=1s goes stale during flash sales.

### 12.3. Promotion End Time

For a promotion ending at `T_end`, the promotional price's hard deadline must never exceed `T_end`. When copying from Redis to Caffeine, compute remaining TTL from `T_end` rather than granting a fresh 30-minute TTL.

### 12.4. Category Metadata

Category names/icons can take longer TTLs due to low churn, backed by admin update events and default invalidation paths. Still, a category removed for legal or compliance reasons may need purging ahead of TTL; **never assume all metadata is non-sensitive**.

## 13. Selecting TTL From SLA, Reuse, Source Cost, and Invalidation

A quick worksheet:

| Question | What to Collect |
| --- | --- |
| What makes an old value wrong? | Source updates, revocations, promotion expiry |
| Maximum permitted staleness? | Hard SLA, or "zero staleness" |
| Read pattern? | QPS per key, hot/cold split, re-read interval |
| Update pattern? | Change frequency, burstiness, event lag |
| Load cost? | DB queries/CPU/I/O/API fees/p95 |
| Cache value cost? | Bytes, heap, Redis memory/network |
| Invalidation reliability? | Durable outbox, pub/sub, partial failures |
| Fan-out? | How many keys/pages one update invalidates |
| Failure policy? | Redis/source outage; is stale fallback permitted? |
| Security? | Tenant/ACL/per-user scope, revoke/retention |
| Operational maturity? | Metrics, canary, rollback, runbooks |

### 13.1. Ordered Decision Process

1. **Put correctness and authorization first:** if unsafe to cache, bypass/read source.
2. Identify **hard freshness** and source deadlines.
3. Group by data class, key identity, and invalidation protocol.
4. Estimate reuse/cost/capacity to pick an initial TTL **within budget**.
5. Test with fake time, real Redis/Caffeine, and concurrency.
6. Measure p95/p99, actual source loads, staleness, memory/GC, and tune from data.
7. Record owner and policy so TTL changes do not accidentally break unrelated caches.

A good TTL is **not the largest number that still yields HITs**, but one long enough to bring value yet short/controlled enough never to breach the data contract.

## 14. TTL Policy Registry: Replace a Global Constant With Explicit Contracts

Instead of `CACHE_TTL=30m` everywhere, configure per group:

```text
CachePolicy:
  cacheName
  sourceOfTruth
  maxAge
  hardDeadlineSource
  allowStaleWhileRefresh
  invalidationEvent
  originLoadBudget
  securityScope
  policyOwner
```

**Illustrative** duration examples:

```yaml
cachePolicies:
  categoryTree:
    maxAge: PT1H
    invalidation: CategoryChanged
  displayedPrices:
    maxAge: PT15S
    invalidation: PriceChanged
  inventoryHints:
    maxAge: PT3S
    invalidation: InventoryChanged
  productNotFound:
    maxAge: PT5S
    invalidation: ProductCreated
  catalogSearchPage:
    maxAge: PT30S
    invalidation: SearchGenerationChanged
```

These numbers are for experimentation only, not production recommendations. Regardless of Redis TTL, hard source deadlines and permission policies remain the final constraints.

### 14.1. Immutable Policy Model

```java
import java.time.Duration;

public enum CacheKind {
    CATEGORY, PRODUCT_PRICE, INVENTORY_HINT,
    SEARCH_PAGE, PRODUCT_NOT_FOUND
}

public record CachePolicy(
        CacheKind kind,
        Duration maxAge,
        boolean allowStale,
        String invalidationEvent) {

    public CachePolicy {
        if (maxAge == null
                || maxAge.isZero()
                || maxAge.isNegative()) {
            throw new IllegalArgumentException("invalid TTL");
        }
    }
}
```

```java
import java.time.Duration;
import java.util.Map;

public final class CachePolicies {
    private final Map<CacheKind, CachePolicy> policies =
            Map.of(
                CacheKind.CATEGORY,
                new CachePolicy(CacheKind.CATEGORY,
                        Duration.ofHours(1),
                        true, "CategoryChanged"),

                CacheKind.PRODUCT_PRICE,
                new CachePolicy(CacheKind.PRODUCT_PRICE,
                        Duration.ofSeconds(15),
                        false, "PriceChanged"),

                CacheKind.INVENTORY_HINT,
                new CachePolicy(CacheKind.INVENTORY_HINT,
                        Duration.ofSeconds(3),
                        false, "InventoryChanged"),

                CacheKind.PRODUCT_NOT_FOUND,
                new CachePolicy(CacheKind.PRODUCT_NOT_FOUND,
                        Duration.ofSeconds(5),
                        false, "ProductCreated"),

                CacheKind.SEARCH_PAGE,
                new CachePolicy(CacheKind.SEARCH_PAGE,
                        Duration.ofSeconds(30),
                        false, "SearchGenerationChanged")
            );

    public CachePolicy require(CacheKind kind) {
        CachePolicy result = policies.get(kind);
        if (result == null) {
            throw new IllegalArgumentException(
                    "Missing cache TTL policy: " + kind);
        }
        return result;
    }
}
```

The key point is that **unregistered caches are rejected** instead of silently inheriting a 30-minute TTL. Never use a policy registry to excuse missing verified tenant, visibility, or query parameters in keys.

### 14.2. Runtime TTL Changes Do Not Fix Existing Entries

Changing `maxAge` from 1 hour to 30 seconds applies only to entries written under the new policy unless the app actively rewrites/evicts entries or enforces hard deadlines/version checks. For security or freshness changes, migrations must address legacy cached entries and un-updated pods.

## 15. Caffeine: Separate TTL per Cache Name

A `CaffeineCacheManager` with one shared builder can silently apply the same expiry to every cache name. Anti-pattern example:

```java
CaffeineCacheManager manager =
        new CaffeineCacheManager(
                "categoryTree", "displayedPrices");
manager.setCaffeine(Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(30)));
```

Here categories and prices receive identical policies despite different requirements.

### 15.1. Registering Separate Caffeine Caches

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCachesConfig {
    @Bean
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager();

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(2_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());

        manager.registerCustomCache("categoryTree",
                Caffeine.newBuilder()
                        .maximumSize(2_000)
                        .expireAfterWrite(Duration.ofHours(1))
                        .recordStats()
                        .build());

        manager.registerCustomCache("displayedPrices",
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .recordStats()
                        .build());

        manager.registerCustomCache("inventoryHints",
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(3))
                        .recordStats()
                        .build());

        return manager;
    }
}
```

This illustrates Spring Cache + Caffeine configuration. Ensure `@EnableCaching` is active, the Caffeine dependency is present, and the intended `CacheManager` is selected when multiple managers exist. `registerCustomCache` establishes distinct policies; the default builder applies only to other caches if the manager creates them dynamically. Size caps apply per cache, while total pod heap/GC must still be measured.

### 15.2. Watch Data Class and DTO Boundaries

If a `ProductEverythingDTO` bundles price, inventory, and description, caching it for 1 hour under the description policy makes price and inventory stale. Split **ProductDescriptionView**, **DisplayedPrice**, and **InventoryHint** into distinct read models with matching keys, TTLs, and invalidation. Do not split blindly if business rules demand a mutually consistent snapshot across fields; in that case, use a versioned source snapshot governed by the strictest deadline.

## 16. Caffeine Expiry: Per-Entry Hard Deadlines

When a promotion ends at an absolute timestamp, a fixed write-relative TTL is wrong. Caffeine supports `Expiry<K,V>`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.util.concurrent.TimeUnit;

public record TimedValue<T>(
        T payload,
        long sourceVersion,
        long validUntilEpochMillis) {}

public final class DeadlineCache {
    public static <K, V> Cache<K, TimedValue<V>> create(
            Clock clock, long maxEntries) {

        Expiry<K, TimedValue<V>> expiry = new Expiry<>() {
            @Override
            public long expireAfterCreate(
                    K key, TimedValue<V> value, long currentTime) {
                return remainingNanos(
                        clock, value.validUntilEpochMillis());
            }

            @Override
            public long expireAfterUpdate(
                    K key, TimedValue<V> value,
                    long currentTime, long currentDuration) {
                return remainingNanos(
                        clock, value.validUntilEpochMillis());
            }

            @Override
            public long expireAfterRead(
                    K key, TimedValue<V> value,
                    long currentTime, long currentDuration) {
                // Do not extend TTL on read.
                return currentDuration;
            }
        };

        return Caffeine.newBuilder()
                .maximumSize(maxEntries)
                .expireAfter(expiry)
                .recordStats()
                .build();
    }

    private static long remainingNanos(
            Clock clock, long deadlineMillis) {
        long diff = deadlineMillis - clock.millis();
        return diff <= 0
                ? 0
                : TimeUnit.MILLISECONDS.toNanos(diff);
    }
}
```

Assumptions for this example: deadlines sit within a sensible non-overflowing range, and `Clock` is reliable. In Caffeine, callback `currentTime` uses the provider's **nanosecond ticker**, not epoch millis. This pattern uses a separate `Clock` to compare epoch deadlines, so tests must advance both clocks/tickers accordingly. Callbacks must never perform network I/O.

### 16.1. Tests Must Verify Reads Do Not Extend Hard Deadlines

```text
T0: value validUntil = T+60s
T+50: GET HIT
T+55: GET HIT
T+61: GET must not return old value
```

Test with a controllable `Clock`/`Ticker` and assert both result and source load count. Never sleep 61 seconds in CI. Remember also that permission revocation can invalidate a value **before** its hard deadline.

## 17. Redis: Per-Key TTL, Not Just One Global Default

```redis
SET category:t1:keyboard "{\"label\":\"Bàn phím\"}" EX 3600
SET price:t1:SKU123 "{\"priceMinor\":1250000}" EX 15
SET negative:t1:SKU404 "NOT_FOUND" EX 5
TTL category:t1:keyboard
PTTL price:t1:SKU123
```

Under standard Redis semantics:

```text
TTL = -2  : key does not exist
TTL = -1  : key exists with NO expiration
TTL >= 0  : remaining seconds
PTTL      : remaining milliseconds, same sentinel values
```

### 17.1. SET Without Expiry Can Erase the Old TTL

```redis
SET price:t1:SKU123 "v41" EX 15
SET price:t1:SKU123 "v42"
TTL price:t1:SKU123
```

The second `SET` without an expiration removes the TTL, leaving the key **without expiration**. Redis offers `KEEPTTL` for specific cases, yet must be tested deliberately; keeping the old TTL is not always right if the new source snapshot brings a new deadline.

### 17.2. Never Clamp Upward to Rescue an Expired Value

When `effectiveTtl <= 0`: **do not SET and do not serve the hard-expired value**. Redis commands/versions vary in how they treat 0 or negative TTLs; validate explicitly in the adapter instead of relying on implicit errors.

### 17.3. Expired Count Does Not Equal MISS Count

Redis uses lazy and active expiration; `expired_keys` increments when Redis actually removes a key, which may lag behind the deadline. One key expires once yet 1,000 subsequent GETs can produce 1,000 MISSes. Count application-level valid HITs and source LOADs separately.

## 18. Spring Data Redis: Configuring per Cache Name

`@Cacheable` is an abstraction without a standard portable attribute like `@Cacheable(ttl="15s")`. TTL belongs to the cache backend/manager or custom adapter.

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCachesConfig {
    @Bean
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory factory) {

        RedisCacheConfiguration fallback =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(5))
                        .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> policies = Map.of(
                "categoryTree",
                fallback.entryTtl(Duration.ofHours(1)),
                "displayedPrices",
                fallback.entryTtl(Duration.ofSeconds(15)),
                "productNotFound",
                fallback.entryTtl(Duration.ofSeconds(5))
        );

        return RedisCacheManager.builder(factory)
                .cacheDefaults(fallback)
                .withInitialCacheConfigurations(policies)
                .build();
    }
}
```

This illustrates common Spring Data Redis config; verify your project's version. `disableCachingNullValues()` only forbids caching null and **does not implement a negative cache marker**.

### 18.1. Practical Verification

- Is the per-cache TTL applied by the active `CacheManager`?
- Are cache names/prefixes and serializers properly separated?
- When multiple `CacheManager` beans exist in the Spring context, which one does `@Cacheable` pick?
- Do new keys carry TTLs while legacy keys still keep old TTLs?
- Are per-entry TTLs/absolute deadlines enforced beyond manager config?
- For disallowed caches (permission decisions), should unknown cache names fail instead of falling back?

In particular, lowering `entryTtl` to 5 seconds **does not shrink TTLs on entries already stored under the old TTL**. Use invalidation, versioned namespaces, or migrations matching the freshness contract.

## 19. Redis Adapter: Capping TTL by Source Deadline

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public record PriceSnapshot(
        String tenantId,
        String sku,
        long priceMinor,
        long sourceVersion,
        long validUntilEpochMillis) {}

public interface PriceCodec {
    String serialize(PriceSnapshot value);
    PriceSnapshot deserialize(String raw);
}

public final class PriceRedisCache {
    private final StringRedisTemplate redis;
    private final PriceCodec codec;
    private final Clock clock;

    public PriceRedisCache(
            StringRedisTemplate redis,
            PriceCodec codec,
            Clock clock) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    public void put(
            String verifiedTenant, String sku,
            PriceSnapshot value, Duration maxAge) {

        if (!verifiedTenant.equals(value.tenantId())
                || !sku.equals(value.sku())) {
            throw new IllegalArgumentException("scope");
        }

        long remainingMillis =
                value.validUntilEpochMillis() - clock.millis();
        long ttlMillis =
                Math.min(maxAge.toMillis(), remainingMillis);

        if (ttlMillis <= 0) {
            return; // Hard-expired snapshot, skip PUT.
        }

        String key =
                "shop:price:v3:" + verifiedTenant + ":" + sku;

        redis.opsForValue().set(
                key, codec.serialize(value),
                Duration.ofMillis(ttlMillis));
    }
}
```

Note: this shows **only the PUT step**. Validate tenant/SKU alphabets to avoid delimiter collisions; `verifiedTenant` must come from an authority. Production code also needs atomic compare-and-publish/`sourceVersion` gates under concurrent loaders plus typed MISS/ERROR handling. Unconditional Redis `SET` **does not stop a stale writer from rolling versions back**. Never pass raw user input as `verifiedTenant`.

### 19.1. GET Must Re-Verify the Envelope

A GET returning bytes is not automatically a valid HIT. Validate `schemaVersion`, tenant/visibility, `sourceVersion` watermark, hard `validUntil`, and authorization outside the cache reader. Decoder errors differ from MISS; Redis timeouts differ from NOT_FOUND.

## 20. Caffeine L1 and Redis L2: Two TTLs Must Not Stack

```text
Source v41 generated: 12:00:00
Business validUntil:  12:01:00
L2 GET:               12:00:55
L1 fixed TTL:         60 seconds
```

If put into L1 at 12:00:55 with a 60s lifetime, the entry could be served until 12:01:55, exceeding **the hard source deadline by 55 seconds**.

Compute:

```text
remainingSource = validUntil - now
l1EffectiveTtl  = min(l1Policy, remainingSource)
if l1EffectiveTtl <= 0:
  reject and reload/return controlled error
```

Sometimes Redis TTL is kept short for capacity control rather than freshness, so there is no rigid rule that L1 must always be shorter than Redis PTTL. Still, L1 must **never exceed the hard business deadline** and must obey invalidation/revocation protocols.

### 20.1. CompositeCacheManager Does Not Build L1→L2 Pipelines

Spring's `CompositeCacheManager` picks the first CacheManager containing the cache name; it does not implement per-key L1 MISS → Redis L2 HIT → DB fill. Multi-tier caching requires an explicit adapter tested for lookup order, cache writes, source LOADs, and remaining TTLs.

### 20.2. Redis DEL Does Not Automatically Invalidate L1

A writer calling DEL in Redis does not make Pod B's Caffeine MISS. You need event propagation, version/generation checks, or TTLs bounded within permitted staleness. Immediate permission revocations require stronger mechanisms than TTL.

## 21. TTL Jitter: Reducing Synchronized Expirations

When 50,000 entries are warmed together with a 60s TTL, they can expire around the same moment, triggering a MISS flood. **Jitter** spreads deadlines to reduce synchronized expirations.

Example selecting a random TTL between 80% and 100% of base:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class TtlJitter {
    public static Duration shorten(Duration base) {
        if (base == null || base.isZero() || base.isNegative()) {
            throw new IllegalArgumentException("TTL");
        }

        long percent =
                ThreadLocalRandom.current().nextLong(80, 101);
        long millis = base.toMillis();
        long adjusted = millis * percent / 100;
        return Duration.ofMillis(Math.max(1, adjusted));
    }
}
```

This snippet is only safe for millisecond TTLs in reasonable numeric ranges; production code should guard against overflow and sub-millisecond TTLs. **Jitter should only shorten effective TTL**, never extend past hard deadlines or replace authorization.

### 21.1. Jitter Alone Does Not Prevent All Stampedes

A single hot key missed by 5,000 callers still creates massive source load. 100,000 distinct cold keys are not solved by per-key coalescing. Combine:

- Single-flight on identical logical keys.
- Origin bulkheads and rate limiters.
- Bounded queues, timeouts, and retry budgets.
- Selective pre-warming of authorized hot keys.
- Admission policies that skip caching one-off searches.
- Metrics for origin LOADs and waiters, not only cache MISSes.

## 22. Short TTLs Are Unsafe When Loaders Fail

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Source
    A->>C: GET key
    C-->>A: MISS
    B->>C: GET key
    C-->>B: MISS
    A->>DB: load
    B->>DB: load
    DB-->>A: source result
    DB-->>B: source result
```

With short TTLs, hot keys can be loaded concurrently by multiple callers right after expiry. Caffeine `Cache.get(key, loader)` or Spring `@Cacheable(sync=true)` (where supported by the provider) coalesces within **a single JVM/cache instance**, not as a distributed lock across pods.

### 22.1. Graceful Degradation Must Match the Domain

- Category labels may permit stale reads within the soft→hard window alongside bounded background refresh.
- Checkout prices and inventory reservations must verify the source before committing.
- `ALLOW` permissions must not be served stale when disallowed by authority.
- Loader TIMEOUTs must never be cached as `NOT_FOUND` or empty.

### 22.2. Why Bumping TTL to 1 Hour Is Often Wrong

It can reduce miss bursts yet break freshness, prolong stale prices, bloat resident memory, and worsen cache churn. Fix concurrency/coalescing and origin budgets first; tune TTL only within freshness SLAs.

## 23. Capacity Eviction Is Not TTL Expiration

An entry with a 1-hour TTL can still be evicted from Caffeine or Redis after 10 seconds under capacity pressure. These are distinct mechanisms:

| Event | Cause | Signal |
| --- | --- | --- |
| Expiration | Deadline/policy elapsed | Caffeine `EXPIRED`, Redis `expired_keys` |
| Size eviction | Cache full / weight pressure | Caffeine `SIZE`, Redis `evicted_keys` |
| Explicit invalidation | Domain update/revoke | App invalidation metrics |
| Replacement | New value written for same key | `REPLACED`/`sourceVersion` events |
| Cache error | Backend/network/decode fault | ERROR, not MISS |

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(1_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

long hits = cache.stats().hitCount();
long misses = cache.stats().missCount();
long evictions = cache.stats().evictionCount();
```

`CacheStats.evictionCount()` can include removals Caffeine classifies as evictions, not only SIZE. Use `RemovalCause`/listeners or categorized metrics when distinguishing causes. Callbacks do not necessarily fire synchronously at exact expiry time.

### 23.1. Redis noeviction Can Also Fail

`INFO stats` and `INFO memory` report `expired_keys`, `evicted_keys`, `used_memory`, and `maxmemory`. Under `maxmemory-policy=noeviction`, cache PUTs can fail on memory pressure without `evicted_keys` increasing. Track **write errors** alongside evictions.

### 23.2. Raising TTL to "Fix" Eviction Usually Backfires

When a cache is near `maxmemory`, stretching all TTLs from 5 minutes to 1 hour keeps more keys resident, evicts other hot keys, and ultimately raises origin LOADs. Audit value bytes, high-cardinality query keys, size caps, admission, and capacity first.

## 24. TTL Is a Safety Net; Invalidation Is the Change Signal

If `ProductPriceChanged` commits before TTL expires, a mechanism must bring caches to the new version within SLA:

```mermaid
flowchart LR
    DB[(Source DB)] --> O[Outbox / Change event]
    O --> L2[Redis L2 eviction/version gate]
    O --> L1[Invalidate Caffeine L1 pods]
    L2 --> R[Next read / reload]
    L1 --> R
    DB --> V[Monotonic sourceVersion]
    V --> R
```

TTL bounds staleness when events are lost **where staleness is permitted**; it does not replace business invalidation or authorization.

### 24.1. Failure Windows

- DB commits, process crashes before cache eviction.
- Pub/Sub consumer disconnects and misses an event.
- Events arrive duplicated or out of order.
- Redis DEL succeeds while Pod B's Caffeine still holds the entry.
- Identity cache invalidates while search page membership/counts are forgotten.
- Source reader loads v41 before commit and publishes v41 after v42 arrived.

You need idempotent event protocols, after-commit delivery, and outbox/reconciliation/version gates per SLA. `@TransactionalEventListener(AFTER_COMMIT)` is not crash-durable by itself. Redis Pub/Sub is not a durable event log.

### 24.2. Do Not Conflate the Two Responsibilities

`expireAfterWrite(60s)` answers "when does the cache consider an entry aged out." `ProductChanged` answers "the source changed." The two signals are related yet distinct; test a source update immediately after cache PUT to observe the real stale window.

## 25. Stale Refill: Even Short TTLs Cannot Stop Overwriting Newer Versions

```mermaid
sequenceDiagram
    participant A as Old loader A
    participant DB as Source
    participant W as Writer
    participant C as Cache
    A->>DB: Read Product v41
    DB-->>A: v41
    Note over A: A pauses / runs slowly
    W->>DB: Commit Product v42
    W->>C: Publish/evict v42
    A->>C: Unconditional SET v41 TTL=15s
    Note over C: Cache regresses to v41
```

**A 15-second TTL does not make SET v41 valid.** When contracts forbid version regression, require:

- Authoritative monotonic `sourceVersion`.
- Compare-and-publish (Redis atomic operation or equivalent).
- Generation keys/fencing tokens for in-flight loaders.
- Durable watermarks/tombstones if entry v42 might be DELed or evicted.
- Source-version checks on READ when needed.
- Race tests using latches rather than trusting thread scheduler luck.

### 25.1. Tombstones Do Not Share the Product Price TTL

A tombstone must block old loaders from rewriting a key after DELETE/REVOKE. If it expires sooner than the maximum lifetime of an old loader, old values can resurrect. Control-state TTL must match **retry/in-flight bounds and consistency policy**, or reside in authoritative storage exempt from arbitrary eviction.

### 25.2. Query Result Generations Differ From Entity sourceVersion

If a search page caches IDs and `totalCount` at generation r18, a newer Product v42 alone does not prove the listing remains valid. Use invalidation/generations for query membership, order, and facets—not just Product detail TTLs.

## 26. HTTP/CDN TTL Differs From Redis/Caffeine TTL

HTTP uses `Cache-Control`, `max-age`, `s-maxage`, `stale-while-revalidate`, `Vary`, and CDN key rules. Copying Redis TTL into HTTP headers is a design mistake whenever audience or representation differs.

### 26.1. Versioned Static Assets

```http
GET /assets/app.9f3b.js HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
```

Valid only when the URL includes a content hash and bytes at that URL are truly immutable. Never apply this policy to HTML entrypoints or account data.

### 26.2. Public Category API

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
Vary: Accept-Language
```

Here shared CDNs can cache longer than browsers; cache keys must still distinguish critical query params like locale, currency, and filters. `Vary` must reflect headers altering representations. All durations are illustrative.

### 26.3. Private Responses

```http
GET /me/billing HTTP/1.1
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: no-store
```

`no-cache` permits storage yet requires revalidation; `private` permits private browser caches; `no-store` forbids HTTP caching. When policy forbids caching, use `no-store`—never mark private data `public` even with a 1-second TTL.

### 26.4. Changing Headers Does Not Purge Old Edge Objects

If a CDN already cached `public,max-age=3600`, deploying an origin change returning `no-store` does not purge existing edge objects right away. Perform targeted purges/invalidations according to risk, and test that User A warming the cache never serves data to User B.

## 27. Formula: Reasoning About TTL Using Reuse and Staleness Risk

A simple probabilistic model helps **build intuition**, though it is not a complete production calculation.

Assume read arrivals for a key follow a Poisson process at rate \(\lambda\) requests/second. The probability of at least one request within interval \(T\) is:

\[
P(N(T)\ge1)=1-e^{-\lambda T}
\]

For \(\lambda=0.1/s\), \(T=10s\):

\[
P(N(10)\ge1)=1-e^{-1}\approx0.632
\]

This is the probability of **at least one reuse within 10 seconds** under Poisson assumptions, **not the exact hit rate of a cache with expiration, reloads, eviction, and multiple tiers**.

### 27.1. Source Changes Also Have a Probability

Assume independent Poisson source changes at rate \(\mu\). Probability of at least one change in \(T\):

\[
P(\text{source change in }T)=1-e^{-\mu T}
\]

If \(\mu=1/60s\) and \(T=60s\), the probability of at least one change is about 63.2%. Yet this is **not the fraction of requests receiving stale data**, which also depends on read timing, invalidation, cache refills, query mix, and domain semantics.

### 27.2. Never Trade Security Risk Using Average Probability

Even when permission changes are rare, a single leak can be severe. Set TTL by **maximum tolerated staleness and impact severity**, not merely by maximizing expected HITs.

### 27.3. Measure Real Workloads

Analyze:

- Distribution of inter-read times per logical key.
- Distinct keys/cardinality, hot vs. long-tail reuse.
- Source change frequency/lag and update bursts.
- Payload bytes, cache writes, network, and heap.
- Source load latency/CPU/IO and marginal cost.
- Stale served/rejected counts and freshness SLO breaches.

Never let a global hit rate stand in for all cache families.

## 28. Observability: Dashboards Need More Than HIT Rate

An operational dashboard per **cache class** needs:

| Group | Metrics and Meaning |
| --- | --- |
| Correctness | Valid HIT, `STALE_REJECTED`, stale served, `sourceVersion` |
| Read efficiency | HIT/MISS/BYPASS/ERROR by cache name/tier |
| Source work | Actual source LOAD QPS, success/failure, p95/p99 |
| Expiration | Caffeine EXPIRED, Redis `expired_keys`, TTL distribution |
| Capacity | Caffeine SIZE, Redis `evicted_keys`/`maxmemory`, value bytes |
| Consistency | Invalidation lag, publishes rejected for older version |
| Security | Permission denied on HIT, tenant/scope rejections |
| Experience | API p50/p95/p99, checkout outcomes |
| Migration | Cache policies by version, pod age, legacy keys |
| Cost | Redis CPU/network/memory, DB CPU/I/O, object count |

### 28.1. Per-Tier Hit Rates Cannot Be Added Blindly

If L1 HIT=80% over 10,000 requests and Redis L2 HIT=75% **over the 2,000 L1 MISSes**:

\[
H_{\mathrm{overall}}=0.8+(1-0.8)\times0.75=0.95
\]

The 95% figure holds for sequential reads without bypass, errors, or stale rejections; **never** add 80+75=155%. L1 and L2 TTLs may differ, yet hard freshness bounds still govern.

### 28.2. MISS Does Not Equal Source LOAD

Single-flight, batch loading, refresh-ahead, and retries make actual loads differ from lookup misses. Emit `origin_load_started_total` at the loader boundary instead of inferring SQL counts from Redis `keyspace_misses`.

### 28.3. Low-Cardinality Metric Examples

```text
app_cache_lookup_total{cache="displayedPrices",tier="l1",result="hit"}
app_cache_lookup_total{cache="displayedPrices",tier="l2",result="miss"}
app_cache_validation_total{cache="displayedPrices",reason="hard_expired"}
app_cache_origin_load_total{source="priceService",result="success"}
app_cache_invalidation_total{cache="searchPages",reason="PriceChanged"}
```

These metric names are illustrative. Keep SKU, user ID, raw query, email, or bearer token out of labels.

## 29. Tuning TTL Through Controlled Experiments

A safe TTL tuning cycle:

1. Pick **one cache family** and confirm its owner, source, and freshness contract.
2. Measure a baseline covering full traffic, reuse, and update cycles.
3. Set SLOs/guardrails: stale served, API p99, source QPS, memory.
4. Choose candidate TTLs strictly within the hard budget.
5. Canary on an authorized traffic/tenant cohort without key collisions.
6. Monitor actual source loads, HITs, staleness, evictions, and p95/p99.
7. Compare before/after under matching workloads where possible, accounting for warm-up and rollout.
8. Roll back if freshness, security, or origin load breaches guardrails.
9. Update policy registry, tests, and runbooks once accepted.

### 29.1. Hypothetical Comparison Example

| Displayed Price TTL | Valid HIT | Origin QPS | Stale > SLA | Assessment |
| --- | ---: | ---: | ---: | --- |
| 5s | 70% | 1,500/s | 0 | Fresh, yet heavy on source |
| 15s | 86% | 700/s | 0 | Potentially balanced |
| 60s | 95% | 200/s | 120 requests | Fails freshness SLO |

Numbers are **fictional to illustrate tradeoffs**, not benchmarks. Never pick TTL=60s just for high HIT when stale breaches occur.

### 29.2. Impact of Query Cardinality

If a search query is read only once, raising TTL from 30 seconds to 30 minutes yields zero extra HITs while extending retention and wasting memory. Admission policies and selective caching matter as much as TTL.

### 29.3. Cold Deploys Can Skew Conclusions

When launching namespace v2 or restarting many pods, L1 and L2 start cold; a dip in hit rate does not prove the TTL is bad. Slice by pod age, namespace version, and origin QPS before impulsively raising TTLs to fix cold starts.

## 30. Testing Caffeine With Fake Time

Do not test expiry with `Thread.sleep(15_000)` across test suites. Caffeine supports `Ticker` for deterministic time control:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineTtlTest {
    @Test
    void categoryAndPriceHaveDistinctExpirations() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> prices =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .recordStats()
                        .build();

        Cache<String, String> categories =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofMinutes(60))
                        .recordStats()
                        .build();

        prices.put("SKU123", "price-v41");
        categories.put("keyboard", "category-v1");

        nanos.set(Duration.ofSeconds(16).toNanos());

        assertNull(prices.getIfPresent("SKU123"));
        assertEquals(
                "category-v1", categories.getIfPresent("keyboard"));
    }

    @Test
    void readDoesNotExtendExpireAfterWrite() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> prices =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .build();

        prices.put("SKU123", "v41");

        nanos.set(Duration.ofSeconds(10).toNanos());
        assertEquals("v41", prices.getIfPresent("SKU123"));

        nanos.set(Duration.ofSeconds(16).toNanos());
        assertNull(prices.getIfPresent("SKU123"));
    }
}
```

### 30.1. Do Not Test Size Eviction Like FIFO

Caffeine's admission/eviction policy is not plain FIFO. Test size bounds, removal causes, and source-loading behavior rather than asserting a specific key must be evicted purely by insertion order. Separate `SIZE` tests from `EXPIRED` tests instead of calling every removal "TTL expired."

### 30.2. Per-Entry Absolute Deadline Tests

In addition to `Ticker`, inject a `Clock` for envelope `validUntil`. Test:

```text
validUntil = T+60s
T+55s: L2 HIT -> L1 only receives remaining <=5s
T+61s: L1 must not return value

T+20s: permission revoke
T+21s: auth must DENY even though L1 entry has not expired
```

Do not only assert the cache key vanished—verify final responses, `sourceVersion`, and authorization behavior.

## 31. Testing Redis TTL and Spring Integration

### 31.1. Real Redis Tests With Isolated Keys

Use an isolated Redis instance (Testcontainers or CI service) instead of a Map mock:

```text
SET category:key value EX 3600
SET price:key value EX 15
SET negative:key NOT_FOUND EX 5

PTTL category:key >> PTTL price:key
PTTL price:key >> PTTL negative:key
TTL key=-1 when SET without expiry, if exercised per test protocol
DEL category:key does not delete price:key
Redis timeout -> ERROR, not MISS
```

Do not assert exact equality with the initial seconds because test execution time elapses; use sensible ranges.

### 31.2. Testcontainers Fixture

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RedisTtlFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void redisFixtureIsReachable() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Connect actual Redis client to getHost()/getMappedPort().
        // SET with TTL and assert PTTL for each data class.
    }
}
```

This is a skeleton; **it does not yet perform GET/SET**. Production suites must connect a real client, manipulate keys, and assert values, TTLs, and errors using non-production data and pinned image versions per policy.

### 31.3. Spring Cache Proxy Tests

Run `@SpringJUnitConfig` / `@SpringBootTest` to verify:

- Beans are Spring-managed and `@EnableCaching` is active.
- Two requests for the same key invoke the source loader once (HIT).
- Categories and prices enforce distinct TTL policies.
- The intended `CacheManager` is chosen when both Caffeine and Redis exist.
- `condition=false` bypasses caching.
- `unless=true` prevents caching qualifying results.
- `@CacheEvict` after source updates touches the right key and cache name.
- Authorization still runs even on `@Cacheable` HITs; never put auth only inside the cached method body.
- Self-invocation in standard proxy mode can bypass interceptors, so test across bean boundaries.

### 31.4. Testing TTL Migrations

When lowering TTL from 30 minutes to 15 seconds, test that existing v1 entries **are not silently treated as fresh** unless evicted or isolated by namespace. Under a new Spring configuration, previously written Redis keys keep their old TTLs.

## 32. Fault Injection Matrix

| Fault | Signal | Expected Behavior |
| --- | --- | --- |
| Price TTL too long | Stale served rises | Guardrail STOP |
| Category TTL too short | Origin LOAD rises | Reuse tuning / invalidation |
| Redis SET forgets expiry | `TTL=-1` | Policy test fails |
| L2→L1 resets TTL | Hard deadline breached | Reject stale entry |
| Caching combined price+stock+desc DTO | Mixed freshness | Split views or use strictest policy |
| 50,000 keys expire together | Origin QPS burst | Jitter/coalescing/bulkhead |
| 1 hot key stampede | Many same-key loads | Bounded single-flight |
| 100,000 unique queries | Low reuse, memory churn | Admission/limits |
| Redis maxmemory pressure | `evicted_keys` rises | Capacity/value sizing |
| Redis noeviction full | Cache SET fails | ERROR and bounded fallback |
| DB commits, event lost | Invalidation lag | Outbox/reconcile/hard bound |
| Old loader publishes v41 after v42 | `sourceVersion` regression | Conditional publish |
| Redis DEL, L1 stays stale | Pod B old HIT | Event/epoch/read gate |
| Permission revoked | Cached ALLOW remains | DENY on HIT |
| Product CREATED after negative | Old NOT_FOUND | Invalidate / short negative TTL |
| Private object cached by CDN | Cross-user response | Purge / `no-store` / security incident |
| Redis GET timeout | ERROR | Never treat as MISS |
| Source timeout | LOAD failure | Never cache EMPTY |
| Config TTL changed | Existing keys untouched | Migration/rewrite/invalidate |

### 32.1. Reproducing Faults With Fake Time and Controlled Races

- Use fake clocks/tickers for local expiry.
- Use a Redis sandbox for TTL/SET/DEL semantics.
- Use `CountDownLatch` to force a stale loader to finish after a writer.
- Run two simulated Spring contexts/pods to prove Redis invalidation does not clear L1 automatically.
- Inject Redis timeouts and assert origin concurrency budgets.
- Test HTTP caching through a gateway/CDN or edge-simulating test environment.

## 33. Runbook When TTL Policies Cause Incidents

### 33.1. Displayed Price Stale Past SLA

1. Identify request class: product page, checkout, mobile/CDN, L1/L2.
2. Inspect `sourceVersion`, `generatedAt`, and hard `validUntil` inside values.
3. Compare actual TTLs across Caffeine, Redis, and HTTP—not just config files.
4. Check source update/invalidation lag and old pods holding stale state.
5. If financial or security risk exists: **bypass/purge affected paths** per incident policy.
6. Fix TTL/hard deadlines; ensure checkout stays authoritative.
7. Keep source load within budget when purging many keys.
8. Re-test updates immediately after cache PUT and L2→L1 promotion.
9. Monitor stale served and API p99 post-fix.

### 33.2. DB Overloaded After Lowering TTL

1. Identify which cache family drives MISSes and traffic concentration.
2. Compare actual origin LOADs against lookup MISSes (single-flight/batching).
3. Inspect hot keys, cold keys, high-cardinality keys, negative caches, and invalidation QPS.
4. Check Redis errors and evictions before blaming TTL.
5. Cap origin concurrency and retries.
6. Consider capacity increases, jitter, or selective hot-key pre-warming.
7. Raise TTLs only within permitted stale SLAs; never legitimize stale permissions or prices.
8. Monitor DB pool wait, CPU/IO, and p95/p99.

### 33.3. Redis Memory Climbing After Raising TTL

1. Run `INFO memory` and `INFO stats` per node/shard.
2. Check key counts, payload bytes, and tenant/query cardinality.
3. Audit `TTL=-1`, unbounded key generation, and value sizes.
4. Inspect `evicted_keys`, `expired_keys`, and write failures.
5. Trim retention for cold/low-reuse entries and enforce admission policies.
6. Right-size `maxmemory`/cluster capacity.
7. Avoid `FLUSHDB`/`FLUSHALL` on shared Redis.
8. Test origin bursts during cleanup/restarts.

## 34. Misconceptions and Anti-Patterns to Remember

| Misconception | Accurate Understanding |
| --- | --- |
| "One TTL makes the system easy to manage" | Easy to configure, hides SLA differences |
| "Longer TTL guarantees higher HIT and faster responses" | Causes staleness, memory churn, evictions |
| "Short TTL means nothing can go wrong" | Still leaves stale windows and key/permission collisions |
| "Data updated once a day should have a 24h TTL" | Must account for severity and freshness budgets |
| "Price and description share an entity so they share a TTL" | Split into separate projections/read models |
| "Inventory hints are accurate enough for reservations" | Reservations require authoritative consistency |
| "Redis TTL guarantees Caffeine isn't stale" | Local L1 does not auto-inherit deadlines |
| "ExpireAfterAccess is a hard max age" | Hot reads continually postpone expiry |
| "RefreshAfterWrite refreshes every key on schedule" | Refresh eligibility/triggers differ from a cron scheduler |
| "TTL replaces permission revocation" | No, needs authority/epoch protocols |
| "Negative NOT_FOUND and TIMEOUT are both empty" | Timeout is ERROR; NOT_FOUND is a source outcome |
| "Cache ERROR is a MISS" | Errors differ from key absence |
| "SET without EX preserves the old TTL" | Plain Redis SET can strip TTL |
| "TTL=-1 means expired" | Means the key exists with no expiry |
| "`expired_keys` equals request MISSes" | Counts deleted expired keys, not GETs |
| "`evicted_keys` equals `expired_keys`" | Memory eviction differs from time expiration |
| "Raise TTL to prevent size eviction" | Usually worsens memory pressure |
| "Jitter solves all stampedes" | Needs coalescing and source limiters |
| "SourceVersion on a deleted key stops stale fills" | Watermarks can disappear with the key |
| "Redis DEL clears every L1" | Each pod's Caffeine is independent |
| "`@Cacheable` has a portable ttl parameter" | TTL belongs to the provider/adapter |
| "Changing TTL config updates existing keys" | Existing expirations often remain unchanged |
| "Cache HIT proves data is still valid" | Storage HIT differs from valid HIT |
| "CDN caches share Redis's TTL" | Layers enforce independent policies |
| "`no-cache` means do not store" | `no-cache` permits storage with revalidation |
| "One global hit rate suffices for tuning" | Need per-cache freshness, origin load, and p99 |

## 35. Pre-Production TTL Policy Review Checklist

1. Does each cache have an authoritative source of truth and an owner?
2. Is maximum permitted staleness or strict consistency explicitly defined?
3. Are data classes clearly grouped: metadata, price, stock, query, negative, permission?
4. Are keys canonical with verified tenant and visibility scopes?
5. Is security-critical data protected beyond TTL?
6. Are hard `validUntil`/`sourceVersion` enforced when values cross tiers?
7. Do L1, L2, and HTTP TTLs coordinate without stacking source age?
8. Have you checked whether `expireAfterAccess` keeps hot entries alive too long?
9. Are soft refresh and hard expiry cleanly separated?
10. Does Redis SET always attach expiry when policy requires it?
11. Are `TTL=-1`/`-2` and second vs. millisecond units tested?
12. Are per-cache Spring Caffeine/Redis configurations verified by tests?
13. Does fallback behavior fail safe on unknown cache names?
14. Does event invalidation cover exact cache names and query memberships?
15. Is there recovery for lost, duplicate, and out-of-order events?
16. Are stale loaders blocked from publishing old versions?
17. Does negative `NOT_FOUND` have dedicated TTL and invalidation?
18. Are `FORBIDDEN` and `TIMEOUT` prevented from caching as `EMPTY`?
19. Does jitter stay within the hard budget?
20. Are single-flight and origin limiters tested under expiry bursts?
21. Are Caffeine/Redis capacity, eviction, and value sizes monitored?
22. Do you track per-family valid HIT, stale, origin LOAD, and p99?
23. Are canary and rollback guardrails ready when changing TTLs?
24. Is there a migration/invalidation plan for old entries when shrinking TTL?
25. Are raw PII, keys, and tokens excluded from metrics and logs?
26. Are CDN/private `no-store` and versioned static assets tested?
27. Is there a safe bypass/purge runbook when staleness is detected?

## 36. Comprehensive Scenario Exercise

A retail system runs **10 Spring Boot pods**, Caffeine L1, Redis L2, PostgreSQL, and a CDN. The entire system uses **one shared 30-minute TTL**.

```text
Requests to Spring:             6,000/s
Caffeine L1 hit:                  92%
Redis L2 hit on L1 MISS:          85%
DB safe origin load budget:      900 loads/s
Redis used_memory/maxmemory:      87%
Redis evicted_keys:               rising
```

Cache names:

| Cache | Business Characteristics |
| --- | --- |
| `categoryTree` | Admins edit a few times per week |
| `productDescription` | Edited a few times per day |
| `displayedPrices` | Prices and promos change multiple times per hour |
| `inventoryHints` | Stock changes multiple times per second |
| `catalogSearchPage` | IDs, ranking, counts depend on price and visibility |
| `productNotFound` | Resources may be CREATED right after a MISS |
| `userEntitlements` | Revocations require immediate effect |
| `recommendations` | Personalized per principal |
| `/me/orders` | User-specific, yet CDN currently caches as `public` |
| `app.<hash>.js` | Content-hashed static asset, immutable bytes |

Incidents:

1. A promotion ended at 12:00, yet the old price displayed until 12:27.
2. Inventory ran out, yet the "in stock" badge lingered and checkout occasionally rejected orders.
3. Product SKU404 was CREATED, yet negative `NOT_FOUND` kept hitting.
4. An admin revoked user A, yet Pod B's Caffeine still returned `ALLOW`.
5. L2 returned a snapshot with `validUntil=12:01:00` at 12:00:55; L1 granted another 30 minutes.
6. A writer ran `SET key value` without an expiry; some Redis keys showed `TTL=-1`.
7. A 50,000-key pre-warm caused massive synchronized expirations.
8. A loader read v41 and arrived late after source committed v42, putting v41.
9. Redis evictions climbed after raising TTL to "rescue hit rate."
10. The team wants to drop **every cache's TTL to 3 seconds** to fix all bugs at once.

### 36.1. Questions

1. Why is a 30-minute TTL across all caches an anti-pattern?
2. Contrast the effects of TTLs that are too long vs. too short.
3. Which signals should drive TTL selection for low-churn category metadata?
4. Why do product prices and product descriptions have different freshness requirements?
5. Why can inventory hints be cached while reservations still require the authority?
6. Does a 3-second TTL guarantee immediate permission revocation?
7. What must negative `NOT_FOUND` do when a new Product is CREATED?
8. Why does updating `productById` not automatically fix `catalogSearchPage`?
9. How do soft TTL and hard TTL differ, and when is stale-while-revalidate acceptable?
10. Does `expireAfterAccess` enforce a hard cap on source snapshot age?
11. Does `refreshAfterWrite` refresh every key on the exact second even with no traffic?
12. How does business `validUntil` differ from Redis key TTL?
13. If an L2 snapshot has 5 seconds left before its hard deadline, how long at most may L1 retain it?
14. Is a Redis storage HIT with an outdated `sourceVersion` a valid HIT?
15. What do `TTL=-1` and `TTL=-2` mean?
16. What can a Redis `SET` without an expiration do to an existing TTL?
17. Why does `expired_keys` differ from MISS request counts?
18. When `evicted_keys` rises, should you increase TTL?
19. Does Caffeine `evictionCount` reflect only `SIZE` removals?
20. Does Spring `@Cacheable` provide a portable TTL attribute?
21. Which API separates category and price TTLs in Caffeine?
22. Which API sets per-`cacheName` TTLs in `RedisCacheManager`?
23. What TTL range does 80–100% jitter on a 60-second base produce?
24. Is jitter alone enough to prevent stampedes from 1,000 callers on the same key?
25. Does single-flight in one JVM protect all 10 pods?
26. May a source `TIMEOUT` be cached as empty/`NOT_FOUND`?
27. Compute overall cache-served ratio given 92% L1 and 85% L2 conditional HIT.
28. At 6,000 req/s, how many logical source misses/s occur in the ideal model?
29. Why can logical misses/s differ from actual DB loads/s?
30. How could a cold namespace during a version switch exceed the 900/s DB budget?
31. Does TTL=3 seconds stop an old loader from setting v41 after v42?
32. If a version watermark lived only on the deleted entry, what else is needed?
33. Why is CDN `public` caching on `/me/orders` dangerous despite a short Redis TTL?
34. When can a content-hashed asset be cached long-term?
35. Name at least eight metrics to track after changing TTLs.
36. Design five tests covering fake-clock, Redis, Spring, and HTTP.
37. State three stop/go gates for a canary TTL migration.
38. Why does changing TTL config not immediately update all legacy Redis keys?
39. Propose five starting TTL policies with correctness constraints.
40. If source LOAD exceeds budget after shrinking TTLs, how should you respond?

### 36.2. Reference Hints and Answers

1. Data types differ in **staleness budgets, volatility, reuse, security, and source cost**; a single TTL causes both staleness and wasted MISSes.
2. Too long: staleness, retention, memory pressure, evictions, and security risks. Too short: low hit rates, high source QPS, stampedes, Redis writes, poor p99.
3. Freshness SLA, update-event reliability, reuse distribution, source load cost, payload size, and cache memory.
4. Prices change quickly or carry `endAt` and affect transactions; descriptions are usually more stable. Checkout confirms authoritative pricing.
5. UI hints carry their own staleness SLA; reservation/stock deduction demands transactions and concurrency controls against overselling.
6. No: any positive TTL still leaves a stale window. Use authoritative checks, epochs, or read barriers, and check permissions on HIT.
7. Short negative TTL per SLA, invalidate on CREATE/RESTORE, tenant/scope-aware keys; `TIMEOUT` is never `NOT_FOUND`.
8. Query caches store **membership, ordering, pagination, counts, facets, and visibility**, independent of single-entity Product caches.
9. Soft is the refresh threshold; hard is the final deadline. Serve stale only inside the permitted window, never past hard TTL, and never for security-critical paths.
10. No; hot reads can extend idle expiry indefinitely.
11. No; refresh eligibility/triggers depend on reads rather than cron-refreshing every key.
12. `validUntil` is the authoritative source/business deadline, whereas Redis TTL is backend key expiry and can be reset during SET or tier promotion.
13. At most 5 seconds, or shorter per L1 policy and safety margins.
14. No; record a physical HIT yet a logical `STALE_REJECTED` and do not serve it.
15. `-1`: key exists with no TTL. `-2`: key does not exist.
16. A plain `SET` can strip expiration metadata, leaving the key persistent indefinitely under expiry policy.
17. `expired_keys` counts keys Redis actually deletes on expiration; one expired key can trigger many subsequent MISSes.
18. Not by default: eviction reflects memory pressure, and raising TTL can worsen pressure. Measure value sizes, cardinality, capacity, and admission.
19. Not necessarily; classify removals explicitly using `RemovalCause`.
20. There is no portable `@Cacheable(ttl=...)`; TTL belongs to the provider, manager, or custom adapter.
21. `CaffeineCacheManager.registerCustomCache` with dedicated builders/expiries, or separate caches/managers; test actual wiring.
22. Per-`cacheName` `RedisCacheConfiguration.entryTtl(...)` passed via `RedisCacheManager.withInitialCacheConfigurations`.
23. **48 to 60 seconds**; jitter reduces bursts without relaxing hard deadlines.
24. No; pair with single-flight, bounded source concurrency, deadlines, retries, and backpressure.
25. Not by default. Per-JVM coalescing does not enforce distributed coalescing; monitor global source budgets.
26. No; `TIMEOUT` is an `ERROR`, not a source-confirmed `NOT_FOUND`.
27. \(0.92 + (1-0.92)\times0.85 = 0.988\), i.e., **98.8%**, assuming clean lookups with no bypass, errors, or stale rejections.
28. \(6000\times(1-0.988)=72\) logical misses/second in the idealized model.
29. Single-flight, batching, refresh-ahead, retries, cancellations, and error fallbacks cause actual loads to diverge.
30. If all cold requests hit the source, 6,000 loads/s is roughly **6.67x** the 900/s budget, requiring gradual canaries, pre-warming, and bulkheads.
31. No; a stale SET of v41 after v42 commits violates the contract even with a small TTL.
32. Durable watermarks, tombstones, generations, or authoritative barriers not subject to arbitrary eviction.
33. CDN HITs happen before Spring auth and can return User A's data to B. Enforce proper `no-store`/private policies and targeted purges.
34. When the URL contains a content hash and bytes at that URL never mutate; never apply to HTML entrypoints or private data.
35. Valid HIT/MISS/STALE/ERROR per tier; actual source LOADs; origin p99; API p99; Redis `expired_keys`/`evicted_keys`; memory; invalidation lag; `sourceVersion` rejections; stale-served; value bytes.
36. Test distinct category/price expiry via `Ticker`; Redis `TTL=-1`; L2→L1 remaining deadline; auth on HIT after revoke; negative invalidation on CREATE; CDN A/B isolation.
37. GO when zero security/freshness breaches occur, API errors/p99 meet SLO, and origin QPS/memory stay under safe budgets; STOP on any breach.
38. Existing Redis keys retain TTL metadata from prior `SET`s; invalidate/rewrite, switch namespaces, or enforce hard deadline checks.
39. **Experimental suggestions only**: category 1h + events; displayed price 15s + checkout authority; inventory hint 3s + reservation authority; search page 30s + query generation; negative 5s + CREATE invalidation. Tune to real SLAs.
40. Origin limiters/single-flight, jitter, gradual canaries, selective pre-warming, admission/size tuning, and controlled degradation; never stretch TTL past freshness SLAs.

## Key Takeaways

**Setting the same TTL for all data types** is a design pitfall because a single number cannot capture diverse **freshness contracts, change rates, reuse patterns, source load costs, and security requirements**. A 30-minute TTL can simultaneously be far too long for prices, inventory, and negative caches, and unnecessarily short for metadata or versioned immutable assets. Build **per-data-class TTL policies**, enforce source hard deadlines, distinguish expire-after-write/access, refresh, and eviction, and preserve remaining TTL when promoting Redis L2 → Caffeine L1. Combine **invalidation, `sourceVersion`, and per-request authorization**; TTL neither fixes key collisions nor enforces revocations nor blocks stale loader overwrites. Jitter, single-flight, and origin limiters curb stampedes without turning expired data back into valid results. Evaluate designs via **valid HITs, stale served/rejected, origin LOADs, p95/p99, memory, evictions/expirations, and fault tests**, tuning TTL from evidence rather than optimizing raw HIT ratios.
