# Gradual Rollout When Value Schema Changes

## 1. Why Is Changing a Cache Value Harder Than Changing a DTO?

In the **Operations** chapter of the **DATA_CACHING** module, a cached entry is not merely fast-loaded data: it is **a contract among producers, readers, identifier keys, serializers, freshness rules, and invalidation events**. When a Spring Boot application has multiple pods sharing Redis, rolling out pods one by one causes new and old versions to **coexist for a period of time**. Each JVM's Caffeine L1 updates with its process, while Redis L2 can hold bytes from several prior deployments.

If a team simply modifies the Java class `ProductCard` and deploys a 10% canary, the following incidents can occur:

- New pods write JSON schema v2 into **Redis key v1**; old pods still read that key and fail deserialization or drop an important field.
- New pods read old cache entries, assign a default to a new business field, and return **wrong prices/visibility** instead of treating the value as incompatible.
- Old pods overwrite v2 entries with v1 representations during rolling restarts, causing alternating pod errors.
- Changing the namespace avoids type errors, but **colds the entire hot set**, causing all pods to query PostgreSQL simultaneously.
- A `ProductChanged` event only deletes keys for the old schema, leaving query pages or new keys with stale data.
- Rolling back to old pods fails because the old namespace was deleted, or the source contract can no longer convert back to v1 values.

**Gradual rollout (rolling/canary/blue-green) with cache value schema evolution** means designing a state transition sequence so that **each version only reads bytes it understands**, never exposes data across scopes, never exceeds freshness budgets, has a viable rollback path, and never overloads the data source.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **source data schema**, **serialized cache value schema**, **cache key schema**, and **record revision**.
2. Build a **writer → reader** compatibility matrix while two or three application versions run concurrently.
3. Choose among in-place compatible changes, versioned namespaces, dual-read, dual-write, and cache bypass.
4. Design migrations following **expand → migrate → contract**, with canaries, observability, and rollback.
5. Implement Java/Spring, Caffeine L1, and Redis L2 examples with typed codecs, absolute freshness, and version guards.
6. Test invalidation, negative/query caches, mixed-version races, cold-start, and cache stampedes.
7. Define stage transition criteria, containment measures, and dashboards verifying compliance with SLOs and correctness.

### 1.2. Illustrative System

Suppose:

- 8 Spring Boot pods read a product catalog.
- Caffeine L1 per pod, shared Redis L2, PostgreSQL as source of truth.
- `ProductCard` displays names and prices; some query caches store sorted ID lists.
- Each request carries trusted tenant, locale, currency, and price tier; these affect output and therefore belong to the **identity/scope contract**.
- After DB commit, a transactional outbox emits `ProductChanged` to invalidate caches.
- The system deploys a new release with cache schema v2 while needing to keep schema v1 pods running during the rolling deploy.

This is a hypothetical environment for learning purposes, not mandatory specs for every service. TTLs, RPS, memory, and canary percentages are explicitly stated as examples for learners to adapt.

## 2. Four Easily Confused Version Types

A migration design must name each version accurately.

| Version/metadata | Example | Meaning | Should not substitute for |
| --- | --- | --- | --- |
| **Application release** | `catalog-api 2.7.0` | Running binary/config bundle | Cache payload schema |
| **Cache value schema** | `cardSchema=2` | Shape, types, and meaning of serialized bytes/DTO | DB row revision |
| **Cache key namespace/schema** | `productCard:v2:...` | How an entry is identified, isolating two key families | Business source revision |
| **Source revision/epoch** | `productRevision=43` | Committed mutation order of business data | Serializer version |
| **Policy generation** | `pricePolicyGeneration=18` | Global generation of pricing/permission policy, if any | TTL and per-entity source revision |

A product can be at source revision 43 while represented simultaneously in JSON schema v1 and v2; each copy still carries the **same source revision** if read from the same snapshot. Conversely, rewriting a schema v2 entry does not create a new source revision.

### 2.1. Do Not Treat Redis SET Time as "Fresh Data"

Example:

~~~text
10:00:00 Source SELECT product P123 revision=43, freshUntil=10:00:30.
10:00:20 v2 service converts payload v1 -> v2.
10:00:21 Redis SET v2 with TTL=30 seconds (wrong).
10:00:40 v2 remains in Redis even though source passed freshUntil.
~~~

**Migration must not extend source truth lifetime.** For entries converted from an old cache, the new TTL must be based on **remaining source freshness**, never resetting a fresh 30 seconds from migration time. If stale grace is required, track retention up to `staleGraceUntil` and check serving conditions separately instead of implicitly treating all retained values as fresh.

### 2.2. Schema Compatibility Differs from Business Compatibility

Adding an optional field with a default can allow a v1 JSON parser to read v2, yet if price/currency or visibility changed meaning, results can still be wrong. For instance, `priceMinor` used to mean **display price**, and in v2 means **tax-exclusive price**: the bytes have the same `long` type, yet they are semantically incompatible.

A migration is acceptable only when all five hold simultaneously:

1. **Wire/type compatibility:** bytes parse and validate against the expected schema.
2. **Semantic compatibility:** values mean the right thing for the use case.
3. **Scope compatibility:** never mix tenants, currencies, locales, tiers, or roles.
4. **Freshness compatibility:** source deadlines and event invalidations are preserved.
5. **Operational compatibility:** deployable and rollable back without causing overload.

## 3. Concrete Scenario: `ProductCard` v1 → `ProductCard` v2

Initially, the source read model for products returns:

~~~json
{
  "schemaVersion": 1,
  "productId": "P123",
  "name": "Ổ SSD 1 TB",
  "priceMinor": 1250000,
  "currency": "VND",
  "sourceRevision": 43,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z"
}
~~~

The new version switches to a structured object and adds display metadata:

~~~json
{
  "schemaVersion": 2,
  "productId": "P123",
  "displayName": "Ổ SSD 1 TB",
  "displayPrice": {
    "amountMinor": 1250000,
    "currency": "VND",
    "taxIncluded": true
  },
  "displayBadge": null,
  "sourceRevision": 43,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z"
}
~~~

In this example, **numbers and currencies are dummy data**; `taxIncluded=true` is only valid if confirmed by source/policy. You must not infer tax rules merely because the old field was named `priceMinor`. A `v1 → v2` converter is valid only when a business contract confirms v1 prices **actually included tax** for that currency/tier.

### 3.1. Silent Old-Value Parsing Failures

~~~text
Deserializer v2 reads v1:
  displayPrice missing -> default 0 (dangerous).

Deserializer v1 reads v2:
  priceMinor missing -> default 0 (dangerous).

Permissive deserializer:
  ignores new field; still parses, but with wrong semantics.

Spring Cache:
  a @Cacheable hit -> business-check method body
  does not run; wrong cached object is returned repeatedly.
~~~

For display prices, `0` is **a valid business value in some cases**, so it must never be used as a fallback default when reading an incompatible schema. For checkout, source/transaction verification is required rather than relying on cached display prices to finalize orders.

### 3.2. Minimum Metadata of a Cache Envelope

~~~text
key = productCard:v2:<scope+identity>
value = {
    schemaVersion,
    projectionType,
    sourceRevision,
    sourceReadAt,
    freshUntil,
    scopeFingerprint,
    payload
}
~~~

These fields help detect schema/scope mismatches, source revision regressions, and expired source ages. They do not prevent races unless the application **validates before returning and uses guarded publishing**. If the cache envelope holds personal data, access controls and serialization/logging restrictions still apply.

### 3.3. Two Coexisting Namespaces

~~~text
productCard:v1:<tenant,locale,currency,tier,productId>
productCard:v2:<tenant,locale,currency,tier,productId>
~~~

Putting the version in the **namespace/key** prevents v1 pods from accidentally reading v2 bytes. A version field in the body remains useful for verifying the serializer, yet **body versioning alone is insufficient** if the v1 parser fails before inspecting the field or an old reader is blind to the new schema.

## 4. Reader/Writer Compatibility Matrix When Pods Run Concurrently

Build the matrix **before deploying**. Do not test only `new writer → new reader`, because during canary you still have old writers, old readers, pre-deploy cached data, and fallback logic.

| Producer/bytes | v1 reader | v2 reader | Safe handling path |
| --- | --- | --- | --- |
| v1 payload in v1 namespace | Supported | Read only with a certified v1 converter | v2 may fallback-read v1 if policy allows |
| v2 payload in v2 namespace | Do not read | Supported | v1 must never access v2 namespace |
| v2 payload in v1 namespace | **Incompatible** | Depends | Never dual-write v2 bytes into a v1 key |
| v1 payload in v2 namespace | Should not happen | **Incompatible with v2 contract** | Reject; do not "try to parse" with default 0 |
| v1/v2 payload past `freshUntil` | Reject as fresh | Reject as fresh | Source reload or separate approved stale grace |
| v1/v2 payload wrong tenant/tier/visibility | Reject | Reject | Do not serve even if JSON parses cleanly |

### 4.1. Expand → Migrate → Contract Mindset

~~~mermaid
flowchart LR
    A["Old-only v1"] --> B["Expand: v2 reader understands v1 if safe"]
    B --> C["Canary: v2 writes v2, old pods use v1"]
    C --> D["Migrate: warm v2 hot set, monitor"]
    D --> E["Cutover: all live readers v2"]
    E --> F["Contract: retire v1 after rollback window"]
    C -.-> R["Rollback v2 canary, old readers remain v1"]
    D -.-> R
~~~

The diagram shows **one strategy**, not a rule that v2 must always read v1: if conversion lacks sufficient semantic info, **v2 must bypass legacy cache and load from the source**. Do not allow fallback reading v1 simply because a v1 key exists.

### 4.2. Mandatory Questions When Reviewing the Compatibility Matrix

- Can the new reader parse old bytes **without fabricating missing information**?
- Can the old reader encounter new bytes through any shared key/path?
- Does the old app still write v1 cache during rollout/rollback?
- Do v1/v2 invalidation handlers delete both namespaces accurately?
- Does a new read model schema v2 understand only a new source, making source/app rollback unviable?
- Do keys in HTTP/CDN, Redis L2, Caffeine L1, and query caches have separate lifecycles?
- If one side of a dual-write fails, does the source outcome stay valid and can the cache self-heal?

**Core rule:** a safe rollout does not mean every pod understands every schema; it ensures **no pod is forced to interpret a schema it does not support**.

## 5. Classifying Schema Changes to Choose an Execution Strategy

Not every DTO change requires dual-write or a new namespace. Classify by **actual reader compatibility** and **value semantics**, not just a JSON diff.

| Change | Risk to old readers | Usually sound option | What must be verified |
| --- | --- | --- | --- |
| Add optional field; old readers safely ignore unknowns | Low if serializer permits | Can keep namespace in a compatible rollout | Both v1 and v2 DTO/codecs parse cleanly; defaults do not break business logic |
| Add required field uninferable from v1 | High | New namespace; new reader loads source | Never fallback legacy into a "valid" value |
| Rename field | High without aliases/adapter | Versioned payload/key, or transitional dual fields | Alias/canonical mapping and timeline to drop old field |
| Change primitive to object | High, e.g., `long priceMinor` → `Money` | v2 namespace and dedicated typed decoder | Currency, precision, tax semantics |
| Change units, enum meaning, or validation | Very high even if bytes parse | New namespace/semantic policy generation | Never interpret v1 as v2 |
| Add partitioning by tenant/currency/tier | Security-critical | v2 key contract + scope validation | Cross-tenant/price-tier isolation |
| Switch serializer JSON ↔ binary | Very high | Separate namespace/wire format marker | Mixed pods, rollback, decode error handling |
| Remove a field no longer needed in v2 | Depends on old readers | Transitional release or v2 namespace | Do old consumers still depend on the field? |
| Change TTL/freshness policy while value shape unchanged | Not necessarily schema change | Policy version/metadata migration if needed | Never extend source freshness |
| Add projection with different access rights | Security-critical | Separate cache region/key and authorization path | Private data never lands in public cache |
| Change query page sort/filter semantics | High for semantic cache identity | New query cache key schema | Membership/order/count, cursor compatibility |

### 5.1. "Backward-Compatible JSON" Is Only a Small Piece

Jackson/v1 serializers might ignore unknown properties, yet:

- A nullable JSON field does not guarantee v1 business code handles `null` properly.
- A new field computed from another source may cause old decoders to miss security metadata.
- Enum changes can make old readers throw exceptions.
- Java `record` constructors/required fields may not apply defaults like mutable classes.
- Package/class renames can break Java native serialization or type metadata even with identical JSON fields.
- A "flexible" codec accepting arbitrary polymorphic types from Redis raises security risks; never enable unsafe default typing just to avoid migration errors.

**Run contract tests against the exact serializer/reader versions being deployed**, rather than assuming "JSON is easily compatible."

### 5.2. Changing Key Dimensions Is Also a Schema Change

If `productId` was previously globally unique and the system moves to multi-tenant IDs, v1 key `product:P123` can collide data across tenants. Even if v1/v2 bytes look identical, this is a **breaking key schema change**. Bump the version, enforce trusted tenant/scope in keys, and disallow reusing old unscoped entries.

### 5.3. Do Not Use Expiration Time to Legitimize Wrong Data

Having 3 seconds of TTL left does not authorize showing tenant A's cached invoice to tenant B. If a change affects permissions/visibility, migration must **fail closed** on unverifiable values rather than using `stale-if-error` or legacy conversion to skip authorization.

## 6. Five Rollout Strategies and When to Choose Each

### 6.1. Strategy A — Compatible In-Place Change on the Same Key

Keep the Redis key/payload format when:

- V2 writers only **add optional fields** that v1 parsers safely ignore.
- V1 writers still produce values that v2 readers interpret semantically accurately.
- Identity/scope/freshness are unchanged.
- Contract tests across old/new writers/readers all PASS on the same sample bytes.

Pros: minimal cold misses and migration cost. Cons: hard to police implicit defaults, hard to isolate broken rollouts, and easy to trigger write-backward semantic bugs. This is **not the default choice** if any breaking change is involved.

### 6.2. Strategy B — Dedicated Versioned Namespace (Usually Easiest to Control)

~~~text
v1 pods:
  GET/SET productCard:v1:<key>

v2 pods:
  GET/SET productCard:v2:<key>

source:
  PostgreSQL with shared business revisions/constraints
~~~

Pros: isolates serializers, provides a rollback path to old caches, prevents old readers from hitting v2 bytes; clear per-version purge/debugging. Cons: **double cache footprint** during overlap and cold v2 keyspace causing source load. Requires TTL, rate-limited warming, and eventual v1 retirement.

### 6.3. Strategy C — Dual-Read, Only When Conversion Is Truly Safe

New reader:

~~~text
GET v2:
  HIT fresh, scope/schema OK -> return v2.
  MISS -> optionally GET v1.

GET v1:
  HIT fresh + compatible semantics -> convert to v2 in memory.
  Then maybe publish v2 with remaining freshness and version guard.
  MISS / decode failure / incompatible semantic -> load source.

On Redis UNAVAILABLE:
  do not classify as MISS; apply bounded fallback policy.
~~~

Benefit: leverages the warm v1 hot set and reduces source loads during v2 rollout. Risks: converter missing required fields, wrong-tenant loading, stale TTL resets, hidden schema bugs. **Never dual-read v1 just to inflate hit rate** when v1 lacks data v2 requires.

### 6.4. Strategy D — Bounded Dual-Write, Not Two "Synchronized" Schemas

During an owner-approved migration window, the v2 app can generate **two separate projections** from **one valid source snapshot** and write v1/v2 keys sequentially:

~~~text
source snapshot revision43
  -> projectV1(snapshot) -> SET v1 key
  -> projectV2(snapshot) -> SET v2 key
~~~

Conditions:

- V1 projection remains **semantically accurate and safe** for old readers; never downgrade v2 back to v1 by dropping required fields.
- Each value retains original source revision and deadline; TTL never exceeds remaining freshness.
- One write succeeding and the other failing is a **partial cache state**, not a DB rollback.
- Invalidation/revision guards cover both namespaces.
- Maintaining v1 only makes sense within a **bounded rollback support window**.

Dual-write increases Redis writes/network traffic and adds more complexity than benefit in many cases; if old pods can still populate v1 from the source, v2 usually **does not need** to maintain the entire v1 footprint.

### 6.5. Strategy E — Cache Bypass / Rebuild from Source

If v1 lacks required fields or old values have untrustworthy semantics, v2 **does not read v1**. Switch namespaces and load from the source within concurrency/timeout budgets; optionally prewarm a curated hot-key set. For sensitive checkout/authorization/permission data, bypassing shared cache is sometimes the right engineering choice, not a failure.

### 6.6. Quick Decision Table

| Condition | Recommended option | Avoid |
| --- | --- | --- |
| Adding optional field only; old/new reads compatible | A, if full tests pass | Changing key and causing needless cold misses |
| Breaking wire format; source still has complete data | B + E, or C if conversion valid | Writing v2 into v1 key |
| Breaking key scope/tenant authorization | B, source validation | Unsafe dual-read of v1 key |
| V2 required field absent in legacy value | B + E, targeted warm-up | Arbitrary default fields |
| Must support v1 rollback for several hours | B; optionally D if truly required | Deleting v1 prematurely |
| Redis/source capacity cannot absorb v2 cold misses | C if safe; prewarm hot set; slow rollout | Purge-all followed by simultaneous rollout |
| Uncontrolled multiple consumers reading Redis | Versioned wire contract + owner coordination | Assuming all consumers deploy together |

**No "zero downtime" strategy comes for free.** The goal is picking a well-understood set of risks and gating them in canary, not just choosing what is easiest to code.

## 7. Standard Rollout Sequence: Expand → Migrate → Contract

A deployment can be split into **eight gates**. Traffic percentages are illustrative, not rigid production advice.

| Gate | Change | Old pods | New pods | Gate criteria |
| --- | --- | --- | --- | --- |
| G0 — Inventory | List readers/writers/keys/TTLs and rollback requirements | All v1 | None | Compatibility & blast-radius review |
| G1 — Expand source | Source/read model carries new fields; backward-compatible API | All v1 | None | Old code keeps working |
| G2 — Prepare | v2 reader/writer code + metrics/flags, separate v2 keys | All v1 | None or dark | Contract tests + source capacity plan |
| G3 — Canary | 1%/5% v2 pods using v2 namespace | Majority | Few | Zero decode/scope/freshness errors, source within budget |
| G4 — Ramp | Ramp 10/25/50/100% after observation windows | Decreasing | Increasing | SLO, cache warm/DB QPS, invalidation fanout PASS |
| G5 — Stabilize | 100% live requests on v2, keep v1 for rollback | Standby/rollback only | All | Old rollback image remains deployable |
| G6 — Contract | Rollback window expires: retire v1 writers/fallbacks | None | All | Consumer inventory + metrics prove zero v1 readers |
| G7 — Cleanup | Let v1 keys expire, selective safe delete, close change record | None | All | Source load/memory stable, no unsafe legacy reads |

### 7.1. G0: Inventory Is Mandatory

Record:

~~~text
cacheName / region:
key namespace and key builder version:
value schema / serializer:
reader services + their release versions:
writer services + their release versions:
tenant/locale/currency/visibility dimensions:
TTL / source freshUntil / stale grace:
source of truth and source revision semantics:
invalidation event and dependencies:
memory / Redis QPS / DB source budgets:
rollback duration and owner:
~~~

If a batch job or microservice outside the canary still **writes directly to Redis key v1**, list it in the inventory. Changing a DTO in `catalog-api` cannot guarantee safety for hidden writers outside the repo.

### 7.2. G1: Expand Source First, Never Remove v1 Fields

When cache v2 needs `taxIncluded`, update the DB schema/read model first so old code keeps working; provide business-verified backfills/defaults and fallbacks for legacy records. Never deploy a breaking source change simultaneously with deleting cache v1 if old-code rollback has not been resolved.

If source changes require a large data migration, that is **an independent migration** needing its own plan/backfill/dual compatibility; do not expect Redis to serve as the transformation store.

### 7.3. G2: Separate Feature Flags

~~~text
cache.v2.readEnabled = false
cache.v2.writeEnabled = false
cache.v2.legacyReadFallback = false
cache.v2.dualWriteV1 = false
cache.v2.serveStaleGrace = per-policy
~~~

Illustrative flags must have **clear owners and rollback procedures**, disallowing nonsensical combinations like `writeEnabled=false` while expecting v2 warming. When disabling v2 reads, ensure routing falls back to **the source or a safe legacy path**, never silently reverting to an unsafe v1.

### 7.4. G3–G4: Ramp According to Source Headroom, Not Just HTTP Errors

At each canary level:

1. Keep traffic percentages assigned by a stable **cohort** so you do not compare dissimilar request mixes.
2. Monitor v2 decode failures, source age, scope mismatches, event invalidations, p95/p99, Redis bytes/evictions, DB QPS, and pool pending waits.
3. Give the hot working set time to warm; do not treat the first minute as steady state.
4. Ensure old readers continue using v1 accurately in mixed mode.
5. On any correctness violation, **stop ramping and contain immediately before continuing**.

### 7.5. G5–G7: Contract Based on Actual Rollback Windows

Stop legacy reads/writes only after confirming **zero active v1 readers**, including delayed jobs, consumers, blue-green fallbacks, and DR environments per inventory. Retain the v1 namespace until the rollback window closes (subject to privacy/data-retention policy), then allow natural TTL expiry or safe targeted cleanup.

**Do not run mass `SCAN + DEL` on a shared Redis instance without rate/batch budgets.** Old cache keys still consume memory until TTL/eviction; leave sufficient headroom during coexistence.

## 8. Designing v1/v2 Keys and Namespaces Safe Enough for Canary

A good namespace reflects both **wire schema** and **business identity**, without putting user secrets into key names or logs.

### 8.1. Which Dimensions Belong in the Key Contract?

For a price-displaying `ProductCard`:

~~~text
logical descriptor:
  tenantId (server-verified)
  productId
  locale
  currency
  priceTier
  projection = publicCard
  policy generation if needed

physical:
  catalog:productCard:v2:<canonicalEncodedDescriptor>
~~~

Two requests share a key only if they are **permitted to use the exact same representation**. If v1 keys lacked tenant or price tier while v2 values require those dimensions, **never dual-read** legacy keys as if safe. Load from a trusted source and forbid reusing old unscoped entries.

### 8.2. Java Typed Key Example

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Locale;

record ProductCardKey(
    String trustedTenantId,
    String productId,
    String locale,
    String currency,
    String priceTier
) {}

final class ProductCardKeys {
    static String redisKey(int schema, ProductCardKey k) {
        if (schema != 1 && schema != 2) {
            throw new IllegalArgumentException("Unsupported cache schema");
        }
        return "catalog:productCard:v" + schema + ":"
            + part(k.trustedTenantId())
            + part(k.productId())
            + part(k.locale().toLowerCase(Locale.ROOT))
            + part(k.currency().toUpperCase(Locale.ROOT))
            + part(k.priceTier());
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty cache key segment");
        }
        String encoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
        return encoded.length() + ":" + encoded + ":";
    }
}
~~~

This is an **illustrative key builder**, not an authorization mechanism. Tenant must come from trusted authentication/session state, not an arbitrary `X-Tenant` header. URL-safe Base64/length-prefixing eliminates delimiter ambiguity, though it does not cryptographically hide PII; restrict key logging and use HMAC/tokenization for sensitive identifiers per your threat model.

### 8.3. Do Not "Version by Cache Name" While Leaving Redis Keys Colliding

Spring Cache `cacheNames = "productCardV2"` normally enters the Redis prefix per provider config, yet if a team implements a custom `KeyGenerator` or uses `RedisTemplate` with a different prefix, **two distinct cache names might still produce identical physical keys**. Inspect actual Redis key layouts in staging, including namespacing under Redis Cluster/Sentinel.

### 8.4. Redis Cluster Hash Tags and Atomic Operations

Redis Cluster routes by hash slots. If a script/transaction operates across multiple keys, they typically must share a slot; use `{...}` hash tags only for **specific reasons, verifying slot resource bounds and avoiding hotspots**. Do not cram every key under one shared hash tag just to simplify v1/v2 operations; that creates a hot shard and defeats distribution.

When conditional publishing is needed to stop stale-fill, design the **exact keys of an atomic operation** upfront, covering both data keys and revision/generation metadata. A separate `GET` followed by `SET` across two client calls is not atomic, even against Redis.

### 8.5. Do Not Reuse Keys for Different Projections

A `queryPage:v1` storing ordered product IDs and a `queryPage:v2` storing full `ProductCard` objects differ not only in wire shape, but also in **invalidation dependencies, memory footprint, and security scope**. Version/name projections explicitly so a new query cache never collides with an entity cache or another region.

### 8.6. How Long Will Old Namespace Keys Persist?

For finite-TTL caches, once all v1 readers/writers stop and the rollback window ends, old keys expire naturally. Until then they consume Redis memory, can raise `evicted_keys`, and slow v2 warm-up; dashboards must track **coexistence footprint**. If old keys lack TTLs (`TTL=-1` in Redis), establish a bounded cleanup plan that never runs mass deletes during peak hours.

## 9. Envelopes and Freshness: Protecting Converted Values

Do not rely on serializers to "solve" business correctness. An envelope lets typed decoders verify schema, origin revision, scope, and source deadline **before** returning a value:

~~~java
import java.time.Instant;

record CacheEnvelope<T>(
    int schemaVersion,
    String projection,
    String scopeFingerprint,
    long sourceRevision,
    Instant sourceReadAt,
    Instant freshUntil,
    T payload
) {
    boolean freshAt(Instant now) {
        return now.isBefore(freshUntil);
    }
}
~~~

`CacheEnvelope` is an application-defined type. In distributed systems, source timestamps must have reliable semantics and bounded clock skew; strict read-after-write requires a source revision floor/consistency token rather than comparing local wall-clocks alone.

### 9.1. A Migration Preserves Original Source Timestamps

~~~text
v1 cache envelope:
  sourceRevision = 43
  sourceReadAt   = 10:00:00
  freshUntil     = 10:00:30

v2 projection generated at 10:00:20
  sourceRevision = 43
  sourceReadAt   = 10:00:00   (NOT 10:00:20)
  freshUntil     = 10:00:30   (NOT 10:00:50)
  Redis v2 TTL   <= 10 seconds, with safety margin
~~~

If the v2 projection needs additional source data fetched at 10:00:20, define a **consistent snapshot/revision contract** for combining fields rather than stamping the new timestamp onto old v1 data. Re-reading the source cleanly is often preferable to stitching two different revisions.

### 9.2. Two-Tier TTLs Do Not Equal Source Lifetime

Suppose Caffeine L1 has `expireAfterWrite=20s` and v2 loads from Redis L2 when 2s remain on the source. Using local TTL alone allows serving stale values up to 18s past deadline. Read paths must check `now < freshUntil` or use per-entry expiry bounded by **remaining source freshness**.

~~~java
import java.time.Clock;
import java.time.Duration;

static Duration remainingFreshness(CacheEnvelope<?> item, Clock clock) {
    Duration d = Duration.between(clock.instant(), item.freshUntil());
    return d.isNegative() ? Duration.ZERO : d;
}
~~~

If `Duration.ZERO` remains, **do not publish/serve as fresh**. When setting Redis millisecond TTLs, round appropriately to avoid writing a zero TTL with unintended semantics or accidentally creating a persistent key; keep read-path guards regardless.

### 9.3. Conversion Must Preserve Scope and Revision

~~~text
Convert(v1 envelope -> v2 envelope) must preserve:
  trusted tenant/visibility scope
  sourceRevision and known revision floor
  sourceReadAt/freshUntil
  semantics of price/currency/tier
  immutable/safe projection type

If cannot prove any required invariant:
  refuse legacy conversion -> source reload or safe error.
~~~

### 9.4. Stale Grace Does Not Apply by Default to Migrations

If an application retains expired entries past `freshUntil` in a stale store, v2 may only use them when the **use case permits stale grace**, the source failure qualifies for fallback, and `now < staleGraceUntil`. Never use stale grace to bypass schema, permission, or business-semantic incompatibility. Distinguish byte *retention* from *permission to serve*.

## 10. Typed Decoders: Reject Wrong Schemas Instead of Substituting Defaults

Migrations become hard to control if every decode failure is caught as `null`, causing `@Cacheable` to store negatives or APIs to return 404. Use **classified read outcomes**:

~~~java
sealed interface CacheRead<T> {
    record Hit<T>(CacheEnvelope<T> value) implements CacheRead<T> {}
    record Miss<T>() implements CacheRead<T> {}
    record Unavailable<T>(Throwable cause) implements CacheRead<T> {}
    record Incompatible<T>(String reason) implements CacheRead<T> {}
    record Stale<T>() implements CacheRead<T> {}
}
~~~

`Hit` means the value parsed cleanly, yet **the caller must still verify expected scope/source revision** before serving. `Incompatible` differs from `Miss`: bytes were present but unusable; metrics/alerts must surface this because it typically signals a broken rollout.

### 10.1. Java JSON Codec Example with Explicit Schema Markers

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;

record DisplayMoney(long amountMinor, String currency, boolean taxIncluded) {}
record ProductCardV2(String productId, String displayName,
                     DisplayMoney displayPrice, String displayBadge) {}

final class V2CardCodec {
    private final ObjectMapper mapper;

    V2CardCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    CacheEnvelope<ProductCardV2> decode(String json) throws Exception {
        JsonNode root = mapper.readTree(json);
        if (root == null || root.path("schemaVersion").asInt(-1) != 2) {
            throw new IllegalArgumentException("Not product-card schema v2");
        }
        if (!"publicCard".equals(root.path("projection").asText())) {
            throw new IllegalArgumentException("Wrong cache projection");
        }
        String scope = root.path("scopeFingerprint").asText("");
        long revision = root.path("sourceRevision").asLong(-1);
        if (scope.isBlank() || revision < 0 || !root.hasNonNull("payload")) {
            throw new IllegalArgumentException("Missing required metadata");
        }

        ProductCardV2 payload =
            mapper.treeToValue(root.get("payload"), ProductCardV2.class);
        if (payload == null || payload.displayPrice() == null
                || payload.displayPrice().currency() == null
                || payload.displayPrice().currency().isBlank()) {
            throw new IllegalArgumentException("Invalid v2 product price");
        }

        return new CacheEnvelope<>(
            2, "publicCard", scope, revision,
            Instant.parse(root.path("sourceReadAt").asText()),
            Instant.parse(root.path("freshUntil").asText()),
            payload
        );
    }
}
~~~

This example **validates core fields**, not a full JSON schema validator: you must still check amount ranges, allowed currencies, price-tier semantics, `sourceReadAt <= freshUntil`, business source revisions, and tenant scopes. Configure Jackson/DTO/validation for your exact version; never enable dangerous polymorphic deserialization on untrusted Redis bytes. Never deserialize caches using Java native serialization from shared Redis without controlling classes and byte provenance.

### 10.2. Codec Error Handling Principles

| Case | What to do | What not to do |
| --- | --- | --- |
| No Redis key | `Miss` → bounded source load | Return 404 immediately |
| Redis timeout | `Unavailable` → bounded fallback policy | Turn into a clean miss |
| v1 JSON found in v2 key | `Incompatible`, reject & instrument | Default price to 0 |
| v2 missing required field | Reject, inspect schema/producer | Return invalid partial object |
| Scope mismatch | Security/correctness incident, do not serve | Serve via stale grace |
| v2 bytes present but expired | `Stale`; conditional revalidation/fallback | Extend TTL again |
| Authoritative source NOT_FOUND | Separate outcome, negative TTL if policy allows | Merge with exceptions |

A decode failure during canary is a **signal to investigate**, not a reason to automatically wipe entire Redis keyspaces.

## 11. Spring Boot Example: Separate Cache Regions per Schema, Never Mix Bytes

Spring `@Cacheable` only describes caching a method result via a `CacheManager`. It **does not automatically perform** migration, schema conversion, two-tier coordination, or distributed invalidation. Distinguish **region/TTL config** from **typed codec/reader code**.

### 11.1. `RedisCacheManager` with Two Explicit Cache Names

~~~java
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
class CacheSchemaRolloutConfiguration {
    @Bean("cardRedisCacheManager")
    RedisCacheManager cardRedisCacheManager(
        RedisConnectionFactory connectionFactory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofSeconds(10));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productCardV1",
                defaults.entryTtl(Duration.ofSeconds(30)),
                "productCardV2",
                defaults.entryTtl(Duration.ofSeconds(20))
            ))
            .build();
    }
}
~~~

This is an example of **cache regions/TTLs**. Configure a **type-safe value serializer** and explicit key prefixes/namespaces for your Spring Data Redis version; `defaultCacheConfig()` does not mean a safe v1/v2 JSON codec is configured. `RedisCacheManager`'s fixed `entryTtl` **does not enforce dynamic absolute freshness** for converted values; if v2 needs per-entry remaining TTL and guarded publishing, use a custom cache adapter or a per-entry expiry API supported by your provider/version.

### 11.2. Spring Cache Annotation with Separate v2 Cache Name

~~~java
@Cacheable(
    cacheManager = "cardRedisCacheManager",
    cacheNames = "productCardV2",
    key = "@productCardKeys.keyV2(#scope, #productId)"
)
public PublicProductCardV2 publicCardV2(
    TrustedScope scope, String productId
) {
    return sourceReader.readPublicCardV2(scope, productId);
}
~~~

`TrustedScope`, `PublicProductCardV2`, `productCardKeys`, and `sourceReader` are hypothetical application components. This path avoids sharing **cache names** between v1 and v2, though you must still verify actual Redis physical prefixes and bean/serialization configs. It **does not automatically fall back to v1**, nor implement `CacheEnvelope` or max source age. If called via `this.publicCardV2(...)` within the same bean in proxy mode, the interceptor can be bypassed; verify through actual call paths.

### 11.3. Enforcing Authorization Outside Cached Methods

~~~text
Authenticated entry point:
    derive tenant/role from trusted identity
    perform required authorization
    then call scope-specific cache reader

Cache reader:
    build canonical key from verified scope
    validate value envelope schema/scope/freshUntil
    return immutable public projection only
~~~

If a `@Cacheable` hit skips a method body containing an authorization check, schema migration can turn a latent bug into a hard-to-spot leak. This is a **security gate**, not merely a performance test.

### 11.4. Fresh Caffeine L1 on Pod Restart: Advantage and Trap

With Caffeine L1, a pod restart starts with an empty cache and therefore holds no **old Java objects from the previous process**. However, un-restarted v1 pods continue running during rollout, leaving pods with differing local states. If a Caffeine bean named `productCard` holds v1 objects at runtime and hot-reload swaps serializer/logic inside the same process, you still need:

With Spring-managed caches:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("localV2CacheManager")
CaffeineCacheManager localV2CacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productCardV2");
    manager.setCaffeine(
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats()
    );
    return manager;
}
~~~

This example is a **local TTL upper bound**, not proof of source freshness. If L1 fills v2 from Redis when the source has 1 second left, the serve path must still check `freshUntil` even though Caffeine's `expireAfterWrite=5s` has not elapsed.

### 11.5. Why Two Managers Do Not Create a Multi-Level Cache

~~~text
@Cacheable(cacheManager="localV2CacheManager")
    -> Caffeine L1 only, unless loader explicitly asks Redis.

@Cacheable(cacheManager="cardRedisCacheManager")
    -> Redis L2 only, unless custom Cache adapter coordinates.
~~~

Having two `CacheManager` beans does not mean Spring Cache automatically executes `L1 → L2 → source`. If a project needs two-tier caching, build **explicit orchestration or a composite Cache** with typed failure/freshness/serialization contracts and test under both versions. Do not annotate the same method with multiple managers expecting atomic multi-tier invalidation.

## 12. Read-Through v2 with Error Classification: Never Turn Decode Errors into MISS

A canary v2 read path should separate: **valid v2 HIT**, **v2 MISS**, **incompatible v2 bytes**, **Redis UNAVAILABLE**, **source-expired value**, and (if allowed) **convertible v1 fallback**.

### 12.1. Illustrative Redis Adapter Using `StringRedisTemplate`

~~~java
import java.time.Clock;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisV2CardReader {
    private final StringRedisTemplate redis;
    private final V2CardCodec codec;
    private final Clock clock;

    RedisV2CardReader(
        StringRedisTemplate redis, V2CardCodec codec, Clock clock
    ) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    CacheRead<ProductCardV2> get(
        String key, String expectedScope
    ) {
        final String raw;
        try {
            raw = redis.opsForValue().get(key);
        } catch (DataAccessException ex) {
            return new CacheRead.Unavailable<>(ex);
        }
        if (raw == null) {
            return new CacheRead.Miss<>();
        }

        final CacheEnvelope<ProductCardV2> value;
        try {
            value = codec.decode(raw);
        } catch (Exception ex) {
            return new CacheRead.Incompatible<>("Invalid v2 value");
        }

        if (!expectedScope.equals(value.scopeFingerprint())) {
            return new CacheRead.Incompatible<>("Wrong scope");
        }
        if (!value.freshAt(clock.instant())) {
            return new CacheRead.Stale<>();
        }
        return new CacheRead.Hit<>(value);
    }
}
~~~

`CacheRead`/`V2CardCodec` are the types from earlier examples. Callers must enforce the **revision floor**, tenant authorization, source read consistency, and deadlines. `Incompatible` due to wrong scope must be instrumented as a high-priority **security/correctness signal**, never silently converted to `Miss`. Redis driver error classification must be verified against actual library/exception types; if your Redis client throws other checked/unchecked exceptions, the adapter must classify them completely. Never log raw payloads if they contain sensitive data.

### 12.2. Read-v2 Flow with Optional Legacy Fallback

~~~text
read(request):
    scope = trustedScopeFromAuthenticatedRequest
    assert caller authorization for source use case
    keyV2 = keyBuilder.v2(scope, productId)

    outcome = v2Cache.get(keyV2, scope)
    if outcome == HIT and revision >= requiredFloor:
        return immutable V2 projection

    if outcome == INCOMPATIBLE or scope mismatch:
        signal rollout/security mismatch; do not serve
        choose bounded source reload or safe error by policy

    if outcome == UNAVAILABLE:
        apply cache-provider failure policy, NOT clean miss

    if outcome == MISS or STALE:
        if legacyFallbackAllowed:
            read v1 ONLY if key scope is safe and known convertible
            convert preserving sourceRevision/sourceReadAt/freshUntil
            conditional publish v2 if still fresh
            return only if required revision/scope valid

        use single-flight + bounded source loader
        validate source revision and business rules
        conditional publish v2 with remaining source TTL
        return snapshot or source/domain error
~~~

Legacy conversion can be **invalid** for PriceCard v1→v2 if `taxIncluded` info is absent. In that case `legacyFallbackAllowed=false` and reloading from source is right. Avoid stuffing compatibility policy into a blind `catch(Exception) { readV1(); }`, because Redis authentication, timeout, and serialization errors have distinct natures.

### 12.3. Read Repair Must Guard Against Stale-Fill

"Read repair" means when v2 misses and v1 is valid, the service converts and writes v2 so subsequent reads hit. However, if a `ProductPriceChanged` commits mid-conversion, the newly written v2 value can **regress data**. Use conditional publishing based on known source/event revisions/generations, or re-read/revalidate before publishing; `SET NX` alone is insufficient because the new key may not exist after invalidation.

### 12.4. Do Not Fabricate Success from a Failed Source

When a v2 source query times out, never write:

~~~text
productCard:v2:... -> null / price=0 / NotFound
~~~

`NOT_FOUND` is strictly a result from an authoritative source confirming non-existence/non-visibility in scope; it needs its own negative TTL/invalidation. Apps must never "manufacture" a v2 entry using defaults to mask source failures and inflate hit rates.

## 13. Mixed-Version Concurrency: Read–Invalidate–Put and "Last Writer Wins"

Versioned namespaces prevent **mixing v1/v2 bytes**, yet do not solve **who writes the latest source revision**. Two v2 pods (or a v1 converter and a v2 source loader) can still race on the same key.

### 13.1. Typical Race

~~~text
T0  Pod A reads DB revision=43, starts converting/publishing v2.
T1  Pod B updates DB revision=44, COMMIT + outbox event.
T2  Invalidation processes event rev44, deletes v1 and v2 keys.
T3  Pod A finishes and SETs v2 key with revision43.
T4  New pods GET v2 rev43, even though rev44 already committed.
~~~

Without guards, **last cache writer wins** regardless of source revision. Short TTLs only bound the error window; they do not satisfy read-after-write or sensitive pricing/permission needs.

### 13.2. Guard Model Using Generation and Revision Floor

~~~text
On beginLoad(K):
    capture generation G for canonical business identity K.

On committed domain event(K, sourceRevision=44):
    record monotonic revision floor >=44
    bump generation for both v1/v2 dependent regions
    invalidate current entries

On publish(snapshot rev43):
    atomically compare generation == G
      AND snapshot.sourceRevision >= current revision floor
      AND snapshot scope/schema valid
      AND now < snapshot.freshUntil
    if all true -> SET with bounded TTL
    else -> REJECT stale fill, bounded retry/revalidate
~~~

Atomic compare/publish must happen **at the proper authority** for the cache tier. In-process `synchronized`/Caffeine compute protects **one JVM**, not Redis L2 across 8 pods. Redis Lua/server transactions can guard keys in the same hash slot, yet the event floor must also be updated with matching atomicity. Separate `GET floor` then `SET data` calls are insufficient.

### 13.3. Limitations of a Redis Revision Floor

Redis replication/failover can lose unreplicated writes; if **both data keys and version floors** live in Redis without strong consistency guarantees, both can regress together. Strict read-after-write requires an **authoritative** version from the DB/source, an event stream with an approved barrier, or a dedicated strong-consistency protocol. Never claim a Lua script forms a single transaction across PostgreSQL commits and Redis failover.

### 13.4. Version Floors Are Not Infinite Retention

If floor/generation metadata expires sooner than in-flight loaders or late stale-entry publishers, an **ABA** risk arises: readers observe the old generation value and accept a late put. Set floor lifetime >= max in-flight loader duration + retained cache lifetime/reconciliation window, or use a source-authoritative barrier instead of ephemeral floors. Bound floor key capacity so metadata does not leak infinitely.

### 13.5. When Both v1 and v2 Are Active

A `ProductChanged` event must not only invalidate v2: old pods may still read v1 and return stale prices, while old workers keep filling v1. During overlap, event mapping must target **both active regions**, plus query dependencies and local Caffeine fanout. Only once the v1 contract ends and zero readers remain can new event consumers/schemas drop the v1 branch.

### 13.6. Race Tests Must Be Deterministic

Use `CountDownLatch`/barriers in integration tests to pause a loader after source read, commit an update on another thread, apply invalidation, and then resume the loader. Assert:

- Pod A does not publish stale v2.
- Pod B/old v1 readers do not retain values past policy.
- Retries are bounded and avoid retry storms under continuous writer updates.
- Logs/metrics record `rejected_stale_publish` rather than classifying it as a Redis failure.

## 14. Dual-Write and Rollback Windows: Understanding Both Copies

Dual-write is often touted as a way to "guarantee rollback," yet it only helps rollback if **the v1 projection remains meaningful, writers still read a trusted source, and old code stays compatible with the current source**.

### 14.1. One Source Snapshot, Two Serializers

~~~text
SourceReadResult(P123, revision43)
  |-> serialize publicCard v1 (legacy semantics allowed)
  |     -> SET productCard:v1:... with remaining TTL
  |
  |-> serialize publicCard v2 (new semantics valid)
        -> SET productCard:v2:... with remaining TTL
~~~

Two separate SETs are not atomic with each other. If v1 succeeds and v2 fails, mark the state **partial cache write**; business operations still rely on the source, never rolling back the data transaction just because one cache SET failed.

### 14.2. Dual-Write State Table

| Write v1 | Write v2 | State | Handling |
| --- | --- | --- | --- |
| OK | OK | Both cache copies available | Validate version/age and return per reader contract |
| OK | FAIL | Old readers have a copy; new readers may MISS | Do not serve bad v2; new readers do bounded source reload |
| FAIL | OK | New readers have a copy; old readers may MISS | Old readers do bounded legacy source load |
| FAIL | FAIL | Both may MISS | Do not treat committed transaction as failed due to cache write; handle service degradation |
| REJECT stale | OK | Old side must not publish old revision | Revision/generation guard; inspect source/event state |
| OK | REJECT stale | New side must not publish old revision | Do not force-overwrite v2 after a newer event |

With multi-tier refreshers/invalidators, **dual-write does not replace dual-invalidation**. When a business change affects another projection, update its corresponding dependencies.

### 14.3. Dual-Write Adds Unnecessary Load When Unneeded

Suppose each serialized v1 value is 700 bytes and v2 is 1,200 bytes. With 200,000 keys per schema:

\[
M_{\mathrm{payload}} \approx
200.000(700 + 1.200)
=380.000.000\text{ bytes}\approx362,4\text{ MiB}
\]

This is only **payload size**, excluding Redis key/object metadata, allocator/fragmentation, replication buffers, overhead, and extra query/negative caches. Dual-write also doubles SETs and network bytes, potentially raising replication lag. Monitor Redis memory/evictions and source load together.

### 14.4. Do Not Assume Rollback Is Just Swapping Images

If v2 altered the source schema/business semantics so v1 source readers fail, rolling back the binary is insufficient. Use an **expand/contract source strategy** keeping old columns/APIs during the rollback window, or document that rollback requires a separate recovery procedure. If new v2 user-facing behavior existed only in cache, ensure the source stays consistent when reverting.

### 14.5. Rollback Tiers

1. **Disable v2 reads**, keeping v2 writes if dark-mode makes sense.
2. **Disable v2 writes**, shifting v2 pods to a safe source path.
3. **Roll back canary binary** to v1, continuing on the v1 namespace.
4. **Temporarily bypass cache** for broken routes to prioritize correctness, with source capacity protection.
5. **Repair/recover source** when source changes are incompatible, per dedicated migration plan.

Not all flags are flipped together. Define clear **priority order by error class**, who has authority to act, and how to verify recovery. A rollback may even have to **forbid legacy reads** if old caches lack tenant/scope or hold unsafe values — in that case reverting to v1 is no longer safe.

## 15. Invalidation Across v1/v2: Deleting the Right Keys and Derived Queries

Deploy time does not create a new source of truth: the source DB remains authoritative; invalidation events must reflect **business changes** independently of versioned cache storage.

### 15.1. Transactions and Outbox

~~~text
DB transaction:
    UPDATE product revision=44
    INSERT outbox(ProductChanged, revision=44, changedFields=...)
    COMMIT

Relay after commit:
    publish domain event, handle retries/duplicates

Invalidation handler during overlap:
    invalidate productCard:v1:<affected scopes>
    invalidate productCard:v2:<affected scopes>
    invalidate queryPage:v1/v2 affected predicates/sorts
    fanout/revalidate local Caffeine L1 per pod
    record generation/revision floor
~~~

Never write v2 cache values before DB commit assuming the source changed: if the DB rolls back, the cache holds data **never committed**. An outbox prevents losing events between DB commit and source-layer publishing, yet **does not make Redis/Caffeine updates part of a single transaction**.

### 15.2. Events Must Carry Enough Info to Identify All Affected Variants

A `ProductPriceChanged` can affect:

- Display prices by currency/price tier.
- Search query pages sorted/filtered by price.
- Product cards in category or recommendation views.
- Public CDN/HTTP cached responses if routes use shared caching.
- Negative/empty results if a product newly becomes visible.

Deleting only `productCard:v1/v2:P123` leaves a top-20 query page in the old order when P999 newly enters the top 20. **Query membership** depends even on objects absent from the previously cached page.

### 15.3. Designing an Event Dependency Table

| Domain event | Active v1 targets | Active v2 targets | Scopes to watch |
| --- | --- | --- | --- |
| `ProductNameChanged` | v1 card, name-sorted queries | v2 card, name-sorted queries | Tenant/locale, filters |
| `PriceChanged` | v1 display-price, price queries | v2 Money, price queries | Currency/tier, promotions |
| `ProductHidden` | v1 cards, search/category pages | v2 cards, search/category pages | Authorization/visibility, no stale serve |
| `ProductCreated` | legacy negative lookup, empty queries | v2 negative lookup, empty queries | New item may enter previous results |
| `PricePolicyChanged` | generation/region | generation/region | Broad invalidation, source overload risk |
| `RoleRevoked` | old access/projection scope | new access/projection scope | Strong auth validation, no cached allow |

### 15.4. Event Delivery to Old and New Pods

Standard Redis Pub/Sub does not retain notifications for offline pods. Redis Streams with **one shared consumer group** distributes messages across consumers rather than guaranteeing every pod receives every event. If every Caffeine L1 must invalidate, design a per-pod broadcast/replay topology or trusted version check; upon reconnect, clear/mark untrusted unless full event processing is guaranteed.

Measure **v1/v2 consumer readiness**, event lag, and missed events. During canary, a freshly restarted v2 pod may simply see an empty v2 cache, whereas an older v1 pod may hold stale local entries for much longer.

### 15.5. Semantic Event Versions May Need Separate Expansion

If the v2 invalidator needs `changedFields` or `before/after category` not yet sent by old event producers, maintain a parallel **event-schema compatibility plan** alongside cache value migration. Never let handlers default "missing `changedFields` means nothing changed." When metadata is insufficient for targeted invalidation, use conservative invalidation with bounded fanout or rely on source versioning per risk budget.

### 15.6. HTTP/CDN Caching Outside Redis Must Also Be Versioned

If a public API changes its JSON schema v1→v2 while a CDN caches responses under the **same URL** without content-negotiation/versioning/compatibility contracts, old/new clients can receive incompatible bodies. Decouple API response schema contracts from internal Redis cache schemas. Use versioned APIs/media types or backward-compatible responses per client contract when needed; `Vary`/cache-control only helps select representations if configured accurately. Purging the CDN does not purge fresh browser copies.

## 16. Negative Caches, Query Pages, and Search Indexes During Migration

Non-entity-card regions are often overlooked because they do not directly hold `ProductCardV1`.

### 16.1. Negative Caches Are a Distinct Value Schema

~~~text
v1 result:
    null (could mean no entity, error, or hidden value)

v2 result:
    Found(ProductCardV2)
    NotFound(authoritative, scope, sourceRevision, expiry)
    Unavailable(provider/source error; MUST NOT cache as NotFound)
~~~

Do not migrate an ambiguous legacy `null` into a v2 `NotFound` and lengthen the negative TTL. Unless source-confirmed, v2 must **revalidate at the source**. A `ProductCreated`/visibility event must invalidate cached negative conclusions; keys must also match tenant/permission scopes.

### 16.2. Query Page Key Schemas and Payload Schemas Often Change Together

~~~text
queryPage:v1
    -> filtered product IDs in source ordering

queryPage:v2
    -> ordered IDs + cursor + totalCount + sourceIndexGeneration
~~~

If v2 adds a cursor tied to a new index generation, you cannot turn a v1 list into a v2 page merely by setting `totalCount=IDs.size()`: total matches may exceed page size, and sort criteria/index snapshots may differ. V2 needs a source query or a converter **proven to have complete data**.

### 16.3. Search Index Lag and Source Revisions

A v2 cache entry freshly loaded from a search index may still reflect an older source revision due to index lag; `freshUntil = now + TTL` does not prove the source result is up to date. Track `sourceIndexGeneration`, index lag, or revision floors per contract. On checkout/permission paths, never trust query indexes/caches as transactional source authority.

### 16.4. Empty Pages Still Have Dependencies

A cached `[]` query result becomes invalid once a new product is created or changes price/visibility to match the filter. If v2 changes predicate normalization, v1 empty pages cannot be carried to v2 without verifying query identity. In mixed deployments, event invalidation must cover **even products that never appeared in the previously cached result**.

### 16.5. Adding Fields to DTOs Can Increase Value Size and Evictions

A v2 card adding media, badges, and offers increases serialized bytes, raising Redis memory and hurting Caffeine heap/GC. Do not treat "schema migration" separately from "payload enlargement" in capacity models; measure `cache_value_bytes` histograms/samples and `evicted_keys` alongside API p99.

## 17. Versioned Cache Cold-Start: Calculating Source Load Before Shifting Traffic

A separate v2 namespace prevents mis-deserialization at a price: **the v2 hot set does not exist yet**, while the v1 hot set cannot warm v2 if conversion is forbidden. Canaries bound this impact, provided the team calculates **source load amplification**.

### 17.1. Simple Model

Suppose:

- `R = 1,000` eligible product-card reads/s; one key/request, no background refresh/retries/batching.
- Old v1 pods: `H1_old=80%`, `H2_old=90%` on L1 misses.
- Newly enabled v2 pods: both v2 L1/L2 cold, `H1_new=H2_new=0%`.
- `p` is the traffic fraction routed to the v2 canary.

Simplified:

\[
Q_{\text{source}}
\approx
R(1-p)(1-H1_{\text{old}})(1-H2_{\text{old}})
+ Rp(1-H1_{\text{new}})(1-H2_{\text{new}})
\]

At `p=5%`:

\[
Q_{\text{source}}\approx
1.000\times0,95\times0,2\times0,1
+1.000\times0,05
=19+50=69\text{ loads/s}
\]

Pre-canary baseline was only ~`20 loads/s`. Shifting v2 to **25% traffic while still completely cold**:

\[
Q_{\text{source}}\approx
1.000\times0,75\times0,02
+1.000\times0,25
=15+250=265\text{ loads/s}
\]

If PostgreSQL only has incremental budget for 120 total source loads/s, ramping to 25% at that moment **is unsafe**. These numbers are directional calculations excluding hot-key skew, coalescing, query fanout, or source QPS from other workloads; base decisions on **actual source attempts/DB query counts**.

### 17.2. What If v1 Dual-Read Is Truly Safe?

Suppose new v2 readers safely reuse legacy v1 caches on v2 misses and v1 L2 hits 90% on relevant lookups; source load during v2 cold phase **can be significantly lower**. Still measure empirically:

- How many v1 hits actually convert?
- How many legacy values lack required fields?
- Does conversion CPU/serialization cost push p99 up?
- Does conversion preserve source freshness?
- Are results published to v2 with revision guards?

Never expand unsafe legacy cache usage just to lower `Q_source`: correctness always gates load reduction.

### 17.3. Cache Stampede on Hot Keys

8 pods simultaneously miss `ProductCard` P123 right after a namespace bump:

~~~text
Pod A...H -> v2 MISS
each pod 100 concurrent requests for P123
without coalescing:
  many source attempts (or retries) may pile up
~~~

Protections:

- Per-key single-flight inside each JVM with bounded waits.
- When needed, cross-pod coordination/coalescing designed with proper leases/fencing/deadlines; **never treat local `@Cacheable(sync=true)` as a distributed lock**.
- Source concurrency bulkhead, queue bounds, timeouts, retry budgets, load shedding.
- Jittered expiration within **absolute source freshness**.
- Rate-limited hot-key prewarming with batched source queries.
- Restrict rollout concurrency/traffic share until the hot set warms.

### 17.4. Never Prewarm the Entire Keyspace Unconditionally

Suppose the source has 500,000 products, while 5,000 keys drive 80% of reads. Prewarming everything can fill Redis/Caffeine with long-tail keys, evicting hot keys and raising DB QPS. If business rules allow, prioritize the hot working set using a **valid candidate list** from aggregated traffic, never raw PII or arbitrary production key scans.

### 17.5. Capacity Planning for Both v1 and v2

| Component | Must estimate |
| --- | --- |
| Redis v1 footprint | Old entries living until TTL, rollback retention |
| Redis v2 footprint | Projected payload bytes × hot/eligible entries + metadata |
| Redis replication | Extra writes/bytes during dual-write, buffers/lag |
| Caffeine v1 per pod | Old binaries still holding local values |
| Caffeine v2 per pod | New immutable DTO size, `maximumWeight` if needed |
| DB/source | Cold cache misses, retries, batch sizes, connection pool limits |
| Query caches | Page size/cursor/counts, v1/v2 snapshots, memory bloat |
| Event pipeline | Invalidation fanout across regions/versions, retries/replays |

Select Redis `maxmemory-policy` per workload; memory pressure can evict keys before TTL, while `noeviction` can fail cache writes. **Never assume 200,000 keys × payload bytes equals total memory**: factor in overhead, fragmentation, Redis cluster/replication, heap headroom, and peak coexistence.

## 18. Canary Sequencing: Tracking Mixed-Version State by Timeline

An illustrative rollout across 8 pods:

~~~text
09:00 8/8 pods v1, Redis v1 hot.
09:10 Deploy source expansion, all v1 still work.
09:20 1 pod v2 canary, v2 namespace empty.
09:25 V2 L1/L2 warm; DB QPS within budget.
09:40 2 pods v2; test v1 and v2 readers simultaneously.
10:00 4 pods v2; event fanout applies to both versions.
10:30 8 pods v2; no active v1 requests, but keep v1 keys.
Next day: review rollback window and dependent consumers.
Later: retire v1, allow TTL expiration, cleanup safely.
~~~

This is only a **reference timeline**: 1/8 canary pod rarely receives exactly 12.5% traffic if routing/skew is uneven; measure actual `cohort traffic` via logs/metrics. Never equate "one canary pod" with "exact 5% requests" when ingress/HPA/affinity can skew traffic.

### 18.1. Coexistence Invariants at Each Stage

| Stage | v1 reader | v1 writer | v2 reader | v2 writer | Goal |
| --- | --- | --- | --- | --- | --- |
| Old-only | ON | ON | OFF | OFF | v1 baseline |
| Canary | ON | ON | ON | ON | Key separation, no mixed bytes |
| Ramp | Decreasing ON | ON while old pods exist | Increasing ON | ON | Source budget/freshness/invalidation |
| All v2 + rollback window | Standby possible | OFF or transitional | ON | ON | Rollback remains under contract |
| Post-contract | OFF | OFF | ON | ON | Zero legacy dependencies |

If dual-read/dual-write flags exist, maintain a **per-cohort flag configuration** table and validation rules. Never quietly enable legacy fallback on some v2 pods without distinguishing them on dashboards.

### 18.2. Cohort Comparisons Must Be Fair

Canary traffic can differ from baseline if:

- Specific tenants/regions are routed statically to v2.
- Hot keys cluster within a subset of clients.
- v2 enables a feature flag producing larger responses or extra queries.
- v2 requests skew toward search pages rather than product-by-ID.

Dashboards must group by **route/region/traffic class**, comparing p95/p99 and DB loads **across matched mixes**, or use controlled canary assignment. Comparing aggregate v1 vs. v2 hit ratios alone is insufficient to judge v2 quality.

### 18.3. Double-Read Increases Latency and Redis QPS

V2 MISS → GET v1 fallback reduces DB loads while increasing **Redis operations**. If v1 GET times out, do not run multiple v1 retries on top of v2 retries before falling back to DB: all steps share one **end-to-end deadline**. Instrument GET attempts per logical request and conditional legacy hits.

### 18.4. Do Not Flip Traffic Back Expecting Keys to Match

In blue/green, shifting 100% traffic from green v2 back to blue v1 is only safe when:

- Old application still reads current source and valid v1 keys.
- Data privacy/business contract matches when blue ran.
- Redis memory pressure has not evicted v1 keys en masse; if lost, the source handles cold load.
- Metrics/traces compare v1 and v2 outputs at matching source revisions/tenant scopes.

Never "copy v2 bytes into v1 keys" to warm a rollback: that is the exact incompatibility failure mode we are avoiding.

## 19. Migration Dashboards: Do Not Just Compare Hit Ratios

A rollout can have a low v2 hit ratio simply as **expected cold-warmup behavior**. Conversely, 99% v2 hits on wrong-schema/wrong-tenant entries is a severe defect. Dashboards must separate **schema correctness**, **availability**, and **capacity**.

### 19.1. Migration Metric Contract

The names below are suggested **custom application metrics**, not auto-emitted by enabling Spring Boot Actuator or Redis `INFO`:

~~~text
cache_schema_read_total{region,reader_schema,value_schema,outcome}
cache_schema_write_total{region,writer_schema,outcome}
cache_migration_legacy_fallback_total{region,result}
cache_migration_conversion_total{region,outcome}
cache_migration_source_reload_total{region,cause}
cache_migration_rejected_publish_total{region,cause}
cache_migration_value_bytes_bucket{region,schema,le}
cache_migration_freshness_violation_total{region,schema}
cache_migration_scope_mismatch_total{region,schema}
cache_migration_revision_regression_total{region,schema}
cache_invalidation_lag_seconds_bucket{region,schema,le}
cache_access_total{region,tier,schema,result}
cache_loader_total{region,source,result}
~~~

**Bound label cardinality:** `reader_schema`/`writer_schema` and `schema` take small enums like v1/v2; never use raw keys, `productId`, `userId`, `tenantId`, JSON payloads, or access tokens as metric labels. Build IDs/Pod IDs are only for bounded drill-downs, never splitting every counter per user.

### 19.2. Ten Panels of a Canary Page

| Panel | Signal to read |
| --- | --- |
| 1. API p95/p99/errors by cohort v1/v2 | User impact and traffic mix |
| 2. v1 vs. v2 L1 hit, L2 conditional hit | Warmness by schema/tier |
| 3. Legacy fallback conversion success/reject | Is conversion actually safe? |
| 4. Source reload/DB QPS/in-flight | Cold-start load budget |
| 5. Decode errors/incompatible values by writer/reader | Mixed bytes/broken config rollout |
| 6. Source age/`freshUntil` rejects/scope mismatches | Business correctness |
| 7. Redis used memory/evictions/commands by version (where measured) | Double footprint and dual-write |
| 8. Caffeine size/GC/evictions by cohort | L1 DTO enlargement |
| 9. Invalidation lag/revision rejected publishes | Stale-fill and propagation |
| 10. Flag/namespace/deploy annotations | Which mode is currently active |

If CDN/API response schemas also change, include public response cache keys/`Vary`/ETags and client cohorts.

### 19.3. Hit Ratio by Schema Is a Conditional Statistic

Old pods' v1 cache hits and new pods' v2 hits reflect **cohorts with different traffic volumes**. While v2 is cold, track:

~~~text
v2 lookups/s
v2 L1 valid HIT/MISS
v2 L2 valid HIT/MISS/ERROR
v2 -> v1 fallback attempts/hit/reject
v2 -> source load attempts/s
API successful responses and p99
~~~

Do not add v1 hit ratio to v2 hit ratio as independent fractions, nor use Redis server `keyspace_hits` as v2's hit rate if Redis shares namespaces/services.

### 19.4. Measure Converter Semantics, Not Just Parse Success

`conversion_total{outcome="success"}` only means the decoder/transformer executed without throwing. Run source probes on synthetic data or approved sampled traffic to verify **business equivalence**:

- Product price/currency/tier/tax semantics.
- Visibility/tenant scope/locale.
- Source revision and stale deadline.
- Query membership/sort order.

A converter can log 100% "success" by defaulting `taxIncluded=false` while getting every displayed price legally wrong.

### 19.5. Actionable Alerts by Root Cause

Suggestions:

- **Page/stop rollout** on misplaced schema bytes, scope mismatches, or hard freshness violations on sensitive paths.
- **Hold traffic ramp** when DB source concurrency/QPS exceeds budget, API SLOs burn, or Redis memory/eviction pressure exceeds plan.
- **Investigate** when v2 conversion rejections climb or legacy reads persist past contract gates.
- **Warn** when v1 footprint fails to shrink after the cutoff window, without auto-deleting before inventory verification.

Also monitor missing metrics or dropped scrapes; never mistake absent `decode_failure_total` for "zero errors" if meters are uninstrumented.

## 20. Go/No-Go and Stop-the-Line Criteria per Stage

Each gate requires an **accountable owner** and acceptance evidence. Never raise traffic merely on "the first GET worked fine."

### 20.1. Acceptance Matrix

| Stage | Must PASS | When to HOLD/ABORT |
| --- | --- | --- |
| Before canary | Cross-version contract tests v1/v2, source read compat, cache key split | v1 reader could see v2 bytes |
| First v2 reads | v2 decoder rejects malformed data, zero wrong scopes | Decode applies silent defaults/cross-tenant reuse |
| First v2 writes | v2 namespace, capped TTL, observed source revision | Missing TTL, source age reset, stale-fill guard absent |
| Canary 1–5% | API p99/SLO, Redis QPS, DB in-flight within budget | Forecast source QPS exceeds budget, retries climbing |
| Ramp 25–50% | Stable v2 warmup, event invalidation on both versions | Query membership/freshness violation |
| 100% v2 | Zero active v1 readers on serving path, rollback still viable | Hidden v1 consumer/unknown writer |
| Before retiring v1 | Confirm rollback window expired, old jobs gone | v1 still queried by standby/DR/batch |
| After cleanup | v1 namespace unused, memory recovers | Unexpected v1 writes or global purge incident |

### 20.2. Stop-the-Line by Severity

**Class A — correctness/security:** wrong tenant, final price, authorization, source revision floor, stale past hard contract. Halt ramp immediately, contain per policy, roll back/bypass if safe; never wait for "enough error samples" before acting.

**Class B — availability/source risk:** Redis timeouts, DB pool saturation, rising p99 and error-budget burn, retry amplification. Hold ramp, reduce canary or engage bounded source protection; never purge-all.

**Class C — cost/regression:** v2 footprint larger than expected, rising Redis evictions, hot conversion CPU, lingering v1 keys past cutoff. May hold/tune during working hours if SLO/correctness hold, with an owner-backed plan.

### 20.3. Observation Windows Need Minimum Traffic

Suppose canary gets 3 requests in 5 minutes and 2 miss: a 33% hit ratio lacks statistical weight to page; set traffic floors and source probes. Conversely, **one confirmed cross-tenant response** is a blocker regardless of small sample size. Combine cohort traffic volume, per-route baselines, deploy annotations, and correctness probes.

### 20.4. Rollback Flags Must Have Safe Combinations

Examples:

~~~text
readV2=true, writeV2=true, legacyFallback=false
    -> New reader/repository only; safe when source healthy.

readV2=true, writeV2=true, legacyFallback=true
    -> Only when v1 conversion certified safe and guarded.

readV2=false, writeV2=false, legacyFallback=false
    -> Safe fallback mode to source (or old app path if allowed).
~~~

In real code, flag → handler mappings need invariants and integration tests; do not rely on defaults from an unavailable config server. Log flag state changes into deployment/incident annotations so you know **which mode produced a given value**.

## 21. Rollback and Cleanup: How to Revert Without Re-Contaminating the Cache?

Rolling back a schema migration differs from normal code rollbacks because **storage does not revert with the binary**. Redis retains data, TTLs, versioned namespaces, event messages, and L1 state in un-restarted pods.

### 21.1. Rollback Matrix by Incident Type

| Rollback reason | Preferred option | Risks to verify |
| --- | --- | --- |
| v2 decode errors in canary | Disable v2 reads/ramp, keep or bypass v2 keys | If reading v1 is unsafe, do not switch back |
| v2 JSON semantics wrong while v1 valid | Revert v2 app, use verified v1 namespace | Does v1 source contract still work? |
| Cold v2 overloads DB | Lower canary share, source bulkhead, bounded hot-key warm-up | Do not purge cluster-wide v1/v2 |
| Redis memory tight from v1+v2 coexistence | Reduce/disable unnecessary dual-write, tune capacity | Do not retire v1 while old readers exist |
| Invalidation misses v2 | Targeted bypass/revalidate v2, fix event mapping | Both v1 and derived query caches can be stale |
| v2 changed source schema breaking v1 app | Use dedicated source-compatible rollback plan | Binary revert alone fails |
| Redis failover regresses v2 revision | Guard against trusted revision floor, source revalidation | Redis-only generation can also regress |
| Security/scope leak | Disable affected shared cache route, check authorization | Never use stale legacy fallback |

### 21.2. Rule Against Serving v2 Bytes to Old Readers

When rolling back code:

~~~text
rollback target = old application image v1
Redis namespace v1 = old format only
Redis namespace v2 = remain isolated, expire later
L1 v2 pods = terminate/drain progressively
L1 v1 pods = fresh local cache or validated existing values
~~~

You do not need to delete the v2 namespace solely to roll back to v1 if it is fully isolated, TTL-bounded, and free of credential/retention issues. Deleting v2 prematurely destroys forensic evidence and causes cold misses on re-rollout; however, if v2 values hold unsafe data, containment/purging takes priority.

### 21.3. Rollback Traffic Must Not Break Source Budgets

If v1 keys expired or were evicted by memory pressure during v2 dual-write, shifting 100% traffic back to v1 can trigger a **cold miss storm**. Before broad rollback:

1. Estimate v1 hits/remaining footprint and source budget.
2. Enforce source bulkheads/connection limits and bounded retries.
3. Use canary/rolling revert if the incident does not demand immediate fail-closed behavior.
4. Monitor source QPS, p99/error rates, and old readers' schema decodes.
5. For security/correctness issues, still prioritize containment even if temporarily returning safe errors.

### 21.4. Cleanup Can Be Its Own Rollout

After G6 confirms zero v1 consumers:

- Stop v1 dual-writes first; measure `v1 writes/s=0`.
- Stop v2 fallback reads from v1; measure `legacy_fallback_total` flatlining.
- Wait `max legacy TTL + safety window` provided no source resets keep v1 keys alive longer.
- If v1 keys must be deleted, run targeted/batched rate-limited cleanup while watching Redis Cluster/replication.
- Monitor recovered memory, Redis CPU, evictions, and source load post-cleanup.
- Remove old source fields/codecs only after rollback support formally ends.

Do not apply a single-TTL formula if perpetual hot `expireAfterAccess`, zero/missing TTLs, stale retained copies, or live writers exist. Rely on inventory/metrics to conclude cleanup safety.

### 21.5. Distinguish "Disable Legacy Read" from "Delete Legacy Storage"

Two independent actions:

~~~text
readLegacy=false:
    v2 is no longer permitted to read v1.
    v1 keys may remain for rollback.

deleteLegacyKeys=true:
    deletes storage, making rollback cold or impossible.
~~~

Never combine both into a single feature flag: a bug in `legacyFallback` must never automatically trigger a mass cache purge.

## 22. Cross-Version Test Suite: From Codecs to Fault Injection

Tests must run against **real v1 and v2 builds**, not just the new build reusing one copy of v2 classes across all tests. In integration tests, run both image/service fixtures in an isolated environment with dedicated Redis test namespaces/instances and synthetic PostgreSQL data; never use real user data.

### 22.1. Test A — Old Reader Never Sees v2 Bytes

~~~text
Given old pod image v1, new pod image v2, shared test Redis.
When v2 writes productCard:v2:P123.
Then v1 reader only fetches productCard:v1:P123;
     no v1 value is overwritten by v2 bytes.
~~~

Inspect **physical Redis keys** used by both apps; Spring `cacheNames` alone is insufficient proof if a custom prefix overrides it.

### 22.2. Test B — Old/New Parser Matrix

~~~text
v1 bytes -> v1 decoder: ACCEPT
v1 bytes -> v2 decoder: ACCEPT only via certified migration adapter;
                         otherwise REJECT
v2 bytes -> v2 decoder: ACCEPT
v2 bytes -> v1 decoder: NOT routed/REJECT
v2 bytes lacking required price/currency: REJECT
unknown schema marker: REJECT
~~~

Test with **synthetic captured schema fixtures** containing missing fields, nulls, unexpected enums, invalid currencies, timezone/timestamp variations, and numeric overflows; never weaken parsers to permissive mode just to pass.

### 22.3. Test C — Never Reset `freshUntil` During Conversion

~~~text
T0 Source snapshot v1: revision43, freshUntil=T0+30s.
T+25s New v2 reader reads v1 and converts.
Expected:
  v2.sourceReadAt == v1.sourceReadAt
  v2.sourceRevision == v1.sourceRevision
  v2.freshUntil == T0+30s
  v2 Redis TTL <= 5 seconds

T+31s v2 read:
  must not serve converted v2 as fresh
~~~

Test with a fixed/fake clock instead of sleeping; if writers retain values in a stale store, test separate grace semantics.

### 22.4. Test D — Identity/Scope Never Mixes Tenants and Tiers

~~~text
P123 for tenant42, VND, retail != P123 for tenant99, VND, retail
P123 for tenant42, VND, retail != P123 for tenant42, USD, retail
P123 for tenant42, VND, retail != P123 for tenant42, VND, partner

Warm v1 and v2 caches with two authorized test tenants.
Assert no wrong price/visibility or cross-tenant body is served.
~~~

This is a **release blocker** if it fails. A v1 namespace lacking tenant dimensions must be banned from dual-read; adding `scopeFingerprint` after using an unsafe key cannot fix it.

### 22.5. Test E — Partial Dual-Write Failures

~~~text
Inject:
    v1 SET succeeds, v2 SET fails
    v1 SET fails, v2 SET succeeds
    both SET fail
    one SET rejected because revision is stale

Expect:
    no source DB transaction rollback from mere cache write error,
    readers use valid own namespace or bounded source reload,
    errors/migration metrics show partial write outcome.
~~~

### 22.6. Test F — Source Timeout Does Not Become a Negative Entry

~~~text
Source GET P999 returns UNAVAILABLE.
Reader must not record NotFound/price=0/empty ProductCard.
Source recovers; next request sees FOUND(P999) by policy.
~~~

Check Redis timeout, decode error, and DB timeout paths so no hidden `catch(Exception) -> Optional.empty()` exists.

### 22.7. Test G — Read–Invalidate–Put Race

~~~text
Loader reads rev43, pause before write v2.
Writer commits rev44; v1+v2 invalidation applied.
Loader resumes old rev43 put.
Assert guarded publish rejects old revision/generation.
New reader only serves a snapshot valid for required floor.
~~~

Use barriers/latches instead of lucky timing. Test Redis guards and Caffeine L1 separately.

### 22.8. Test H — One Pod Misses Invalidation

~~~text
Pod A/B run v1; Pod C runs v2.
All hold P123 rev43.
Pod B temporarily disconnects event listener.
Writer commits rev44; event invalidates both namespaces.
Pod B reconnects.
Assert B clears/revalidates old L1 before serving rev43
       beyond its approved freshness/consistency deadline.
~~~

Measure event replay/liveness, not just Redis `DEL`; Redis Pub/Sub does not provide missed-message replay automatically.

### 22.9. Test I — Query Page Membership After Schema Bump

~~~text
Old top-20 query page contains P101..P120.
Writer lowers price of P999 so P999 enters top-20.
Expected:
  v1/v2 active query pages invalidated/recomputed.
  Correct order/count/cursor for v2 source index policy.
~~~

Do not evict only `ProductCard` P999: cached lists might not have contained that ID before.

### 22.10. Test J — Canary Cold-Start Stays Within Budget

~~~text
Baseline:
    1,000 reads/s, old cache warm, 20 source loads/s.

Canary:
    5% new v2 traffic, cache v2 empty.

Assert:
    source loads under approved capacity envelope;
    circuit breaker, single-flight and source bulkhead work;
    no unbounded DB queries/retries;
    API p99 and error budget within agreed rollout allowance.
~~~

When ramping to 25%, re-test under real source pressure rather than extrapolating safety from 5%.

### 22.11. Test K — Hot-Key Stampede Across 8 Pods

~~~text
At same time, 8 pods miss productCard:v2:P123.
Send 100 concurrent requests to each pod in test.

Assert:
    per-pod duplicate loads coalesced when enabled;
    global source concurrency within allowed budget;
    bounded waiting and retry, no infinite spin;
    correctness not compromised by shared fallback.
~~~

If using distributed locks, test lease expiry/fencing tokens and crash recovery. Never claim a Redis mutex grants PostgreSQL results version consistency.

### 22.12. Test L — Redis v1+v2 Memory Pressure

~~~text
Isolated Redis with bounded maxmemory and chosen policy.
Populate 200,000 synthetic v1 entries and v2 hot subset.

Measure:
    used_memory, evicted_keys, SET failures, replication impact,
    v1/v2 hit by region, source load and p99.
~~~

Test `noeviction` separately: Redis rejects new SETs without raising the eviction counter. Never run `FLUSHALL` on shared Redis.

### 22.13. Test M — Redis Failover / Version Floor Regression

~~~text
DB source is revision44.
Redis primary received a v2 rev44 write.
Failover to a replica that may have older rev43 state.

Assert:
    v2 reader does not serve rev43 where strict source floor=44;
    metrics indicate revision regression/revalidation;
    Redis reconnect does not silently classify as Miss/NotFound.
~~~

If strict consistency lacks a source revision floor, document the **design limitation**; short TTLs only give bounded staleness, not monotonic reads.

### 22.14. Test N — Rollback When v1 Hot Set Was Evicted

~~~text
Rollout v2 to 50%, v1 remains rollback-eligible.
Force capacity pressure in isolated Redis; some v1 keys evicted.
Rollback v2 pods to v1.

Assert:
    old readers still parse only v1 format;
    source load under budget / load shedding safe;
    no v2 bytes copied into v1 keys to force warmup.
~~~

### 22.15. Test O — Rollback Source Compatibility

~~~text
Source schema/read model already expanded for v2.
Launch old binary v1 against the expanded source.
Assert old required fields/API still available and correct.
If fields were contracted early, rollback must fail
the preflight and invoke separate recovery plan.
~~~

This is a **source expand–contract** test, not just a cache serializer test.

### 22.16. Test P — Unobserved Legacy Consumers

~~~text
After all serving pods migrated, run legacy consumer fixture.
Detect any GET/SET under productCard:v1 namespace.

Assert:
    cleanup gate is blocked while unknown reader/writer exists.
    Inventory includes batch/DR/sidecar users of cache namespace.
~~~

To instrument Redis accesses in a lab, use controlled application counters/command tracing; avoid enabling heavy, sensitive-data-exposing `MONITOR` in production as a default measure.

### 22.17. Test Q — Feature Flag Combinations

~~~text
For each supported readV2/writeV2/legacyFallback mode:
    verify which cache namespace is read/written;
    verify source fallback and decoder/guard behavior;
    verify unsupported combinations fail validation at startup;
    verify flags changes appear in rollout annotations.
~~~

### 22.18. Test R — TTL Expiry and No-Data Observability

~~~text
Let v1 keys expire after rollback window, or use
a test-only targeted cleanup of bounded key count.

Assert:
    Redis memory/eviction charts reflect cleanup safely;
    no v1 read/write counters increment afterward;
    source QPS stays in budget;
    missing metrics/scrape gaps are not treated as zero errors.
~~~

### 22.19. Sample JUnit 5: Rejecting v1 and Checking Freshness Deadline

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class CacheSchemaContractTest {
    private final V2CardCodec codec = new V2CardCodec(
        new ObjectMapper()
    );

    @Test
    void v2DecoderRejectsLegacyBody() {
        String legacy = """
            {"schemaVersion":1,
             "productId":"P123",
             "priceMinor":1250000}
            """;
        assertThrows(IllegalArgumentException.class,
            () -> codec.decode(legacy));
    }

    @Test
    void migratedEntryMustNotExtendSourceFreshness() {
        Instant readAt = Instant.parse("2026-12-05T02:00:00Z");
        Instant deadline = readAt.plusSeconds(30);
        Clock clock = Clock.fixed(readAt.plusSeconds(25), ZoneOffset.UTC);
        CacheEnvelope<ProductCardV2> converted = new CacheEnvelope<>(
            2, "publicCard", "public:t42:vi:VND:retail", 43,
            readAt, deadline,
            new ProductCardV2("P123", "Ổ SSD 1 TB",
                new DisplayMoney(1250000, "VND", true), null)
        );

        assertEquals(Duration.ofSeconds(5),
            Duration.between(clock.instant(), converted.freshUntil()));
        assertTrue(converted.freshAt(clock.instant()));
        Clock afterDeadline =
            Clock.fixed(deadline.plusSeconds(1), ZoneOffset.UTC);
        assertFalse(converted.freshAt(afterDeadline.instant()));
    }
}
~~~

These tests use illustrative types from earlier sections and **do not test real Redis TTLs**. Verifying physical TTL requires integration tests with a Redis test instance, clock strategy, and bounded timeouts; testing races requires real Redis/scripts and source version barriers, not just DTO unit tests.

### 22.20. Mistakes Test Suites Commonly Miss

- Testing v2 JSON only with the v2 parser, skipping the old binary.
- Testing only fresh v2 keys, skipping legacy keys near TTL expiry.
- Testing old/new with one tenant only, skipping currency/price tiers.
- Testing only successful SETs, skipping partial dual-writes.
- Testing events only after load, skipping read–invalidate–put races.
- Testing one pod only, skipping fanout/reconnects.
- Testing entity keys only, skipping query ordering/counts and negative caches.
- Testing initial API responses only, skipping warm cache HITs and rollback cold-starts.
- Checking only `200`, skipping business value/scope/revision checks.
- Testing only Redis up, skipping failover/replica lag/no-data cases.

## 23. Comprehensive Lab: Rolling Out `ProductCard` v2 Across Eight Pods

### 23.1. Prompt and Constraints

A team operates:

- 8 old Spring Boot pods using Caffeine L1 and Redis L2.
- PostgreSQL source of truth, post-commit outbox `ProductChanged`.
- 200,000 products; a subset of hot keys receives frequent reads.
- `ProductCardV1` stores `priceMinor`/`currency`; `ProductCardV2` stores `displayPrice{amountMinor,currency,taxIncluded}`.
- Redis v1 TTL 30s; v2 planned max TTL 20s, always capped by source `freshUntil`.
- Traffic 1,000 eligible reads/s; assumed source budget **120 logical source loads/s**.
- Team requires rolling back to the old release within 24 hours **if the v1 source reader remains compatible**.
- Tenants/price tiers must remain isolated; checkout/auth must never decide using cached display prices or cached allows.

All numbers and data are **lab assumptions**, not a real production profile. The goal is protecting data correctness during mixed-version deployments, not merely refreshing caches quickly.

### Task A — Inventory and Compatibility Matrix

Build the table:

| Region | Key v1 | Key v2 | Value schema | Owner | Scope | Event dependency |
| --- | --- | --- | --- | --- | --- | --- |
| ProductCard | `productCard:v1:...` | `productCard:v2:...` | v1/v2 DTO | Catalog | Tenant/locale/currency/tier | ProductChanged |
| QueryPage | `queryPage:v1:...` | `queryPage:v2:...` | IDs → IDs/cursor/count | Search | Filters/sort/visibility | ProductCreated/PriceChanged |
| Negative lookup | Legacy nullable | Typed NotFound | Result type | Catalog | Tenant/visibility | ProductCreated/Hidden |
| Checkout/Authorization | BYPASS | BYPASS | Source decision | Security | Current user/transaction | Uncached approval |

Fill in reader/writer services, Redis serializers, local Caffeine regions, TTL/`freshUntil`, and source of truth. Build the `v1 writer/v1 reader`, `v1 writer/v2 reader`, `v2 writer/v1 reader`, `v2 writer/v2 reader` matrix with **PASS/REJECT/CONVERTIBLE** outcomes and **business rationales**.

### Task B — Choose a Migration Strategy

Answer:

1. Can v2 infer `taxIncluded` from legacy `priceMinor`? If not, forbid legacy fallback and reload from source.
2. Should v2 use in-place overwrite or a versioned namespace? Why?
3. Through which code paths might running v1 pods accidentally read v2 bytes?
4. Is dual-write needed, or do old pods keep maintaining v1 cache from source?
5. When dropping v1 fallback, must Redis v1 keys be deleted immediately?
6. If rolling back v1 lacks an old source field, is swapping the image sufficient?

Write a **one-page ADR** with choices, trade-offs, failure budgets, conversion contracts, and rollback decisions.

### Task C — Implement Typed Cache Contracts

Use these types:

~~~text
ProductCardKey:
    trustedTenant, productId, locale, currency, priceTier

CacheEnvelope<T>:
    schemaVersion, projection, scopeFingerprint,
    sourceRevision, sourceReadAt, freshUntil, payload

CacheRead<T>:
    Hit, Miss, Unavailable, Incompatible, Stale
~~~

Requirements:

- Version in both Redis key and v2 envelope.
- Typed v1/v2 DTOs and codecs; reject missing required data.
- Never enable untrusted polymorphic deserialization.
- Never log raw keys/users/tokens into metrics.
- Conversion, if permitted, preserves source revision/deadline and scope.
- Source errors differ from authoritative `NotFound`; never cache timeouts as empty.

### Task D — Build Conditional Spring Boot Configs

Create at least two explicit cache regions:

~~~text
productCardV1 -> legacy serializer, TTL/namespace v1
productCardV2 -> typed serializer, TTL/namespace v2
Caffeine L1 v2 -> immutable DTO, bounded maximumSize/weight
~~~

Runtime checks:

1. `@Cacheable(cacheNames=..., cacheManager=...)` picks the right bean and key.
2. Redis physical key prefixes actually differ.
3. L1→L2 coordination is explicit, not assumed from two `CacheManager`s.
4. Dynamic per-entry expiration respects `freshUntil`.
5. Old pods have no read path into the v2 region.
6. Security checks execute before cache hits on authorized paths.

### Task E — Simulate a Rolling Deployment

Run in a **test environment**:

~~~text
G0: old-only v1 with warm hot set.
G1: deploy source expansion, run old contract tests.
G2: build v2 reader/writer + metrics + flags.
G3: 1/8 pod canary v2; keep v1 pods alive.
G4: 2/8, 4/8, then 8/8 v2 after acceptance gates.
G5: keep v1 keyspace until rollback window expires.
G6: disable legacy readers/writers and observe.
G7: cleanup with TTL/targeted bounded deletion.
~~~

Record **actual** request share hitting the v2 cohort; do not assume every pod receives equal share if sticky sessions/HPA/routing weights differ.

### Task F — Calculate Cold-Source Load and Place Guards

Given assumptions:

~~~text
R = 1,000 eligible reads/s
H1_old = 80%
H2_old = 90% (conditional on L1 miss)
H1_new = 0%, H2_new = 0% at cold start
DB source budget = 120 logical loads/s
~~~

Calculate expected source load at **5% and 25% canary**, explaining why 5% may fit the budget while 25% does not. Once v2 warms, measure actual hits/source loads before ramping traffic. Add a **8 pods missing hot P123 simultaneously** test, measuring single-flight, active source concurrency, retry budget, DB p99, and safe errors on overload.

### Task G — Test Invalidation and Races

Domain writer updates revision 43→44:

~~~text
BEGIN TRANSACTION
  UPDATE product to revision44
  INSERT outbox ProductPriceChanged(revision44)
COMMIT
~~~

Verify:

- Event consumer deletes/version-revalidates **both v1 and v2 entity keys**.
- Search query pages invalidate when price changes alter membership/order.
- Caffeine L1 across old/new pods does not rely solely on one Redis DEL.
- Offline pod reconnect triggers recovery/reconciliation.
- Loader rev43 starting pre-event but putting post-event is rejected by guards.
- Redis failover does not cause readers to bypass required source revision floors.

### Task H — Faults That Must Halt the Canary

Inject sequentially:

~~~text
H1. V2 JSON missing required displayPrice.
H2. V1 JSON written into v2 namespace.
H3. V1 cache key missing tenant scope.
H4. Redis timeout while canary cold.
H5. v1 write succeeds, v2 write fails.
H6. Redis maxmemory evicts hot v1 keys.
H7. v1 rollback image fails against expanded source.
H8. Some v1 consumer still reads legacy keys after cutoff.
H9. Invalidator clears v1 but misses v2 query pages.
H10. Prometheus metric missing; dashboard shows no data.
~~~

Classify **STOP NOW / HOLD RAMP / FOLLOW-UP** by severity, proving mitigations with source/consumer load limits. Never mark v2 deployment PASS if scope/freshness violations occur.

### Task I — Execute Rollback in the Lab

After shifting 50% of the cohort to v2:

1. Simulate a v2 decode bug: disable new reads/ramp; verify the v1 namespace contains no v2 bytes.
2. Execute a staged rollback while the v1 source remains compatible.
3. Bound DB source load if the v1 hot set suffered eviction.
4. Run v1/v2 contract probes comparing correctness post-rollback.
5. Stop v2 writes or leave dark-mode per owner decision; do not auto-purge v2.
6. Document conditions making **v1 rollback forbidden**: incompatible source, v1 key missing scope, security incident.

### Task J — Deliverable Checklist

A complete submission includes:

~~~text
1. Reader/writer compatibility matrix + payload fixtures.
2. Key + value contracts with trusted scope.
3. Migration strategy ADR and limitations.
4. G0–G7 rollout plan + flag/cohort configuration.
5. Source capacity calculation and warm-up controls.
6. Typed codec/cache adapter/Spring configuration.
7. Outbox dependencies and revision guards.
8. Dashboard: p99, DB QPS, schema rejects, stale/scope.
9. Cross-version tests A–R and fault timelines.
10. Rollback, cleanup and incident runbooks with owners.
~~~

**Passing criteria:** for the same source revision, v1/v2 pods serve only schema/scope-compliant representations matching the business use case; canaries never exceed load budgets; rollback and cleanup have evidence ensuring safe execution.

## 24. Operations Runbook: Diagnosing and Mitigating Migration Issues Under Live Traffic

A schema rollout can corrupt data even while service health checks remain green. Runbooks must **compare expected vs. actual by cohort**, specify impact severity, containment, and recovery gates rather than telling operators to "restart Redis."

### 24.1. Quick Decision Table

| Symptom | Priority hypothesis | Evidence | Safe action |
| --- | --- | --- | --- |
| Canary v2 decode error | v1 bytes in v2 key, wrong serializer config | Key/codec schema markers, writer release | Hold canary, reject value, fix prefix/serializer |
| V2 returns 0 price or wrong currency | Missing field/default semantics or wrong scope | V1/v2 payload fixtures, source price policy | Stop rollout, bypass unsafe cache, fix projection |
| Low v2 hit, high L2 MISS & DB QPS | Cold v2 namespace | Per-schema hit/miss, source load, deploy markers | Reduce ramp, bounded hot-key prewarm, source bulkhead |
| Low v2 hit, high L2 ERROR | Redis unavailable/client issue | Client timeouts/errors, Redis health | Do not prewarm blindly; use safe fallback and protect source |
| v1/v2 values show different revisions | Event lag, source replica lag, stale-fill | Source revision, event apply lag, guard rejections | Revalidate floor, fix event race/fanout |
| Redis `evicted_keys` spikes on dual-write | Double footprint/memory pressure | Memory/bytes/SET rate, v1/v2 key counts | Cut unnecessary dual-writes, tune capacity |
| Old pod returns different data from new pods | Mixed cohort, cache key/policy divergence | Pod release, L1 stats, source revision | Check contracts, scope/freshness, targeted invalidate |
| v1 rollback hits sudden DB errors | v1 source contract contracted early | Old image integration tests, schema deploy | Halt binary-only rollback, restore source compat |
| v1 keys still written past cutoff | Hidden batch/worker/DR consumer | Legacy write counters, inventory | Block cleanup, locate owner, migrate consumer |
| Purge spikes 503s | Cold source overload/stampede | Source in-flight, DB pool, retry graph | Load shedding, bounded warm-up, avoid mass purge |

### 24.2. Step-by-Step Inspection in the First Few Minutes

**Step 1 — Look at users/correctness first.** Check API p95/p99, success SLI, stale deadline violations, tenant/scope mismatches, and source revision regressions. On cross-tenant leaks or wrong checkout prices, prioritize disabling the affected cache path/failing closed per policy rather than waiting for more canary samples.

**Step 2 — Identify all live versions.** Record `pod image/build`, cache flags, namespaces, source schemas, rollout traffic shares, and batch/consumer versions. If an old writer still runs, do not assume v1 is retired simply because ingress stopped routing to old web pods.

**Step 3 — Separate clean MISS, UNAVAILABLE, and INCOMPATIBLE.** Redis GET timeout is not an absent v2 key; v1 JSON inside a v2 key is not `NotFound`. Each outcome needs dedicated counters and fallbacks.

**Step 4 — Compare source, v1, and v2 snapshots.** Use a non-sensitive test fixture with the same trusted scope:

~~~text
source: revision=44, price=... currency=VND
v1:     revision=44, wireSchema=1, freshUntil=...
v2:     revision=44, wireSchema=2, freshUntil=...
~~~

If v2 differs in semantic fields, check the converter/source policy before purging. If the source itself is wrong, the cache merely amplifies the wrong value and will re-contaminate on reload.

**Step 5 — Isolate the tier.** Redis v2 key accurate while one v2 pod returns wrong data → check Caffeine L1/local encoders. Redis L2 v2 key wrong → check writers/serializers/invalidation. CDN caching a different API schema → check HTTP cache keys/`Vary`/client contracts.

**Step 6 — Choose containment and measure side effects.** Disable risky reads, apply bounded source loaders, targeted invalidation, or rollback if v1 source is compatible. Watch DB QPS/pool, Redis errors, and p99 side-by-side; containment that crashes the DB is also a failure.

### 24.3. Schema Mismatch Immediately After Deploy

If `cache_schema_read_total{outcome="incompatible"}` climbs:

1. Identify the corresponding **physical key** via a **test/secure diagnostic path**; never log payloads/tenant IDs broadly.
2. Verify producer version from metadata and writer paths.
3. Verify cache names, Redis key prefixes, custom `RedisTemplate`s, and codecs.
4. Distinguish v1 bytes inside the v2 namespace from incomplete v2 payloads.
5. Hold rollout, reject incompatible entries, and reload source within budget.
6. Fix code/flags/serialization, test old/new against a shared test Redis namespace.

Never enable permissive deserialization just to turn a red dashboard green. Especially never enable Java native serialization or broad polymorphic default typing on untrusted data just to "make it parse."

### 24.4. Cold Canary Pushes Source QPS Over Threshold

1. Halt ramping, without auto-purging the old namespace.
2. Compare L1/L2 MISSes against L2 ERRORs.
3. Estimate source loads from current cohort traffic **and measure actual attempts**.
4. Enable/tighten source bulkheads, bounded retries/backoff, and coalescing.
5. Warm a limited hot-key subset if business allows.
6. Advance traffic in stages only once source QPS/p99 and API SLOs stabilize.

Never turn a cache migration into unbudgeted load-testing of the production database.

### 24.5. Slow Invalidation or Stale-Fill After Event Processing

If v2 rev43 reappears after event rev44:

- Check event timestamps: commit, relay publish, L2 invalidated, per-pod L1 applied.
- Check loader start/end and source revision floor.
- Check whether conditional publish is atomic on Redis rather than disconnected `GET floor`/`SET value`.
- Check Redis failover/revision regressions.
- Check read-model/replica lag and derived query caches.
- Apply source revalidation, temporary bypass, and targeted invalidation; add a deterministic test reproducing the race.

Never "fix" staleness by increasing TTL to cut loads. That keeps stale values alive longer.

### 24.6. Redis Memory Grows While Retaining Two Namespaces

- Measure sampled v1/v2 value sizes, key counts, memory fragmentation/overhead, and evictions.
- Check for unnecessary dual-writes or non-expiring legacy entries.
- Check Redis Cluster shard hotspots/replication impact.
- If still inside the rollback window, do not blindly delete v1; consider shrinking the v2 canary, tuning capacity, or provisioning independent storage.
- Clean up once G6/G7 are approved via bounded SCAN/delete if truly needed, watching downstream DB load.

### 24.7. v1 Rollback Fails

If the old binary can no longer parse the source:

1. Stop failing binary-revert attempts that add errors.
2. Check source expansion/contract stage and compatibility plans.
3. Pick a safe path: v2 source reader + bypass broken v2 cache, or restore source contract via migration recovery.
4. Protect data: never stuff v2 JSON into v1 keys just to "make the old app hit."
5. Record root cause: the rollout contracted the source before the rollback window closed.

### 24.8. How to Prove Recovery

A cache schema incident is considered recovered only when:

- API/correctness SLOs hold over a sufficient observation window.
- Zero wrong schemas, wrong scopes, or unapproved stale serves occur on probes and guarded traffic.
- All active old/new readers receive contract-compliant values.
- Redis memory, evictions, source QPS/in-flight, and API p99 remain within budget.
- Domain invalidation/revision guards work for all live versions.
- Rollback or rollout continuation has an explicit owner and gate; zero unassessed hidden consumers remain.
- Postmortem includes regression tests, flag/key schema changes, and an evidence timeline.

A successful Redis `PING` or one GET screenshot after a purge **is not enough** to prove a migration is safe.

## 25. Release Checklist, Common Pitfalls, and Self-Check Questions

### 25.1. Pre-Canary Checklist

| Area | PASS criteria |
| --- | --- |
| **Source** | Expanded source schema/API still serves old binary with correct business semantics |
| **Inventory** | All readers/writers listed, including batch, jobs, DR/standby |
| **Version contract** | Distinguish app release, value schema, key version, source revision, policy generation |
| **Reader matrix** | Old/new readers/writers have explicit PASS/REJECT for every payload/version |
| **Keys** | v1/v2 namespaces separated; tenant/currency/locale/tier are trusted scope |
| **Wire codec** | Typed JSON/binary schemas; reject missing/invalid fields instead of fake defaults |
| **Security** | Authorization at proper boundary; private projections never enter shared caches |
| **Freshness** | Absolute source `freshUntil` exists and never resets on conversion/L2→L1 |
| **Legacy conversion** | Semantically proven or flagged completely off; never guess currency/tax/defaults |
| **Failure result** | HIT/MISS/UNAVAILABLE/INCOMPATIBLE/STALE/NOT_FOUND distinguished |
| **Cache writes** | Bounded TTL; conditional revision/generation publish if races possible |
| **Invalidation** | Outbox/events apply to v1/v2, local pods, and derived query/negative caches |
| **Capacity** | Peak double footprint in Redis/Caffeine/replication and source QPS calculated |
| **Stampede protection** | Local coalescing, optional cross-pod guard, bulkhead, deadline/retry budget |
| **Dashboard** | Decode rejects, scope/source revision, canary p99, per-version L1/L2 hits, DB QPS |
| **Gates** | Clear start/hold/abort rules, traffic floor, and zero-tolerance correctness |
| **Rollback** | Old image runs on expanded source; v1 namespace kept until rollback window closes |
| **Cleanup** | Zero v1 consumers, legacy writes/reads = 0 before retirement; bounded deletion |
| **Tests** | All 18 contract/failure tests A–R in isolated environment |
| **Ownership** | Migration owner, DB owner, Redis/SRE owner, on-call/runbook, and approvals |

### 25.2. Common Misconceptions

1. **"Changing a DTO does not affect Redis cache."** Redis keeps serialized bytes from prior versions.
2. **"Having a `schemaVersion` field in the body is enough."** Old parsers can fail before inspecting version; separate namespaces for breaking changes.
3. **"Adding a JSON field is always backward-compatible."** Not if old readers, semantics, or authorization break.
4. **"Cache value schema equals source revision."** One source revision can be represented by both v1 and v2.
5. **"v2 loading v1 and setting full TTL refreshes the data."** No; migration never extends source freshness.
6. **"If v2 key differs from v1, canary is guaranteed safe."** Not if DB overloads, invalidation lags, or key scope is wrong.
7. **"Every legacy value can be converted."** Not if v2 requires fields unknown to v1.
8. **"One side of dual-write failing means the transaction failed."** Cache copies are not the source transaction; manage partial cache states.
9. **"Dual-write guarantees rollback."** Only if v1 source readers, semantics, and budgets still support rollback.
10. **"Redis DEL v1 clears v2 and every pod's Caffeine."** No; each version and tier has its own lifecycle.
11. **"Outbox makes Redis and DB one transaction."** No; event lag, retries, and stale-fill races remain.
12. **"`@Cacheable` with two managers gives Spring automatic multi-tier caching."** There is no implicit coordinator or version guard.
13. **"`@Cacheable(sync=true)` is distributed single-flight."** No; synchronization depends on provider and is typically single-process only.
14. **"Redis GET timeout is a cache MISS."** False; timeouts are UNAVAILABLE and require fallback budgets.
15. **"A `null` after a source error can be cached as NotFound."** No; negative caching requires an authoritative result.
16. **"99% v2 cache hit means migration succeeded."** Not if returning wrong currencies, permissions, or revisions.
17. **"1 canary pod always gets 12.5% traffic."** Not if load balancing, cohorts, or sticky sessions skew.
18. **"Rollback is just redeploying the old image."** Not if the source contracted or old keyspace was lost.
19. **"We can retire v1 once all web pods are v2."** Batch/DR/other consumers may remain.
20. **"Delete old keys as soon as possible."** Not during the rollback window or while old readers live; require evidence and capacity planning.
21. **"Increasing TTL solves canary source overload."** It can breach freshness; prefer load controls and contracted warm-ups.
22. **"A Redis failover does not alter logical data."** Async replication can regress cached revisions; strict consistency requires source/version checks.

### 25.3. Self-Check Questions

1. Distinguish application release, cache payload schema, key namespace, and source revision using a `ProductCard` example.
2. During a rolling deployment, why must old readers never encounter v2 bytes in a v1 key?
3. When can adding an optional JSON field keep the same key namespace?
4. Why can renaming `priceMinor` to `displayPrice` break both wire format and business semantics?
5. How, if at all, can a v1 key lacking tenant/price tier be safely dual-read in v2?
6. Why must a v2 converter never default `taxIncluded=false` when unknown from the source?
7. Given v1 `freshUntil=10:00:30` converted at 10:00:25, what is the maximum Redis v2 TTL?
8. Does Caffeine's `expireAfterWrite` guarantee absolute source freshness?
9. When do you choose v2 namespace + source reload over v1 dual-read?
10. If v1 SET succeeds while v2 SET fails, how should the application treat the source transaction?
11. How can dual-write impact Redis memory/replication and DB source load?
12. Which regions must a post-commit outbox event invalidate when a price change alters query order?
13. Why is invalidating only the entity IDs present in a cached top-20 page insufficient?
14. What is a read–invalidate–put race, and where must the guard be atomic?
15. Can a Redis floor/generation regress during failover; when is an authoritative source barrier required?
16. Which cache read outcome classes must be separated when alerting on a canary?
17. With 1,000 reads/s, old H1=80%, H2=90%, new schema cold, roughly how many source loads/s does a 5% canary produce?
18. Why can jumping to 25% canary while the v2 hot set is still cold exceed the source budget?
19. Can one v2 pod receive a traffic share different from `1 / pod count`? Why?
20. Which metrics prove a v2 canary parses cleanly yet serves **wrong semantic data**?
21. Can adding a second `CacheManager` bean automatically act as an L1→L2 coordinator?
22. Why doesn't a Redis DEL automatically clear Caffeine L1 on other pods?
23. Which negative caches must not convert from v1 to v2 when v1 used an ambiguous `null`?
24. When must a v1 rollback be blocked even though the old app image still deploys?
25. Before deleting namespace v1, what evidence is needed regarding hidden consumers and the rollback window?
26. Which fault tests catch v1/v2 byte mixing, stale-fill, offline pods, and Redis failover?
27. If v2 cache shows a high hit ratio yet DB QPS still climbs, what causes should be checked?
28. Why can a mass-purge cleanup become an incident separate from the schema migration?
29. What actions should precede resuming a ramp after a hard freshness violation?
30. Summarize a successful rollout across gates G0–G7 using evidence instead of intuition.

### 25.4. Conclusion

**Gradual rollout when cache value schemas change** is a distributed compatibility problem, not merely editing a Java class. While v1 and v2 pods coexist, each reader must receive only **scope-compliant schemas/representations**, every converter must preserve **source revisions and absolute freshness**, every writer must prevent **post-invalidation stale-fills**, and every stage must be budgeted against **cache stampedes** and Redis memory pressure.

Practical strategies start with an **inventory + compatibility matrix**, then **expand the source**, use **versioned namespaces** for breaking changes, canary via SLO/correctness gates, apply **dual-read/dual-write only when contracts permit**, retain v1 through the rollback window, and **contract/clean up** backed by evidence. Spring Cache, Caffeine, and Redis provide storage, TTL, eviction, and instrumentation primitives; they do not automatically guarantee semantic migration or distributed consistency.

For **DATA_CACHING**, a rollout succeeds when the system **reduces latency and data source load while maintaining correctness, freshness, and capacity** across **before, during, and after multi-version coexistence**. Measure user impact, source pressure, schema rejects, scope/freshness, invalidation, and real rollback readiness; retire the old version only once all consumers are confirmed migrated.
