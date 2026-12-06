# Choosing Local Cache, Redis, HTTP, or Combinations by Scenario

## Learning Objectives

Within the **Domain Design** chapter of **DATA_CACHING**, this lesson places caching technologies into their proper business roles: **when should you use a JVM-local cache like Caffeine, when a shared Redis cache, when browser/CDN HTTP caching, and when a coordinated multi-tier setup?**

DATA_CACHING aims to cut latency and origin load while maintaining control over **correctness, freshness, capacity, and operability**. Choosing a cache therefore cannot rely on slogans such as "Caffeine is fastest," "Redis is shared," or "CDNs sit closest to users." Each tier differs in visibility scope, keying, TTL semantics, invalidation paths, and security exposure; a setting that maximizes throughput can leak private user data or serve stale snapshots beyond allowable limits.

After this lesson, you will be able to:

- Distinguish **browser/private HTTP caches**, **CDN/shared HTTP caches**, **Caffeine/JVM local caches**, **Redis shared caches**, and authoritative data sources.
- Evaluate scenarios across **data sensitivity, sharing scope, staleness budgets, reuse rates, payload sizes, instance counts, latency targets, and availability SLOs**.
- Select **no cache**, local cache, Redis, HTTP, or hybrid tiers using a **prioritized decision framework**.
- Design keys incorporating tenant, user visibility, locale, currency, query predicates, data versions, and schemas to prevent cross-tenant leakage.
- Understand why **HTTP `Cache-Control`** directives (`private`, `public`, `no-cache`, `no-store`, `max-age`, `s-maxage`, `ETag`, `Vary`) are distinct from Caffeine/Redis TTLs and invalidations.
- Design **L1 Caffeine -> L2 Redis -> database/API** read flows while recognizing why `CompositeCacheManager` does not implement multi-tier protocols on its own.
- Cap **cumulative staleness**, handle post-commit invalidation, outboxes, `sourceVersion`, stale refills, and out-of-order overwrites.
- Prevent per-key cache stampedes and enforce global source concurrency/QPS limits during cache failures.
- Build **scenario-based selection tables**, cost models, benchmark plans, fault tests, and observability setups.
- Write Spring Boot/Java examples for Caffeine, Redis, HTTP headers, and cache adapters, clearly distinguishing runnable code from architectural pseudocode.

## 1. Start with the Business Contract, Not the Cache Product

Consider three endpoints running in one Spring Boot application:

```http
GET /assets/app.7a31.js

GET /tenants/t1/catalog/products/SKU-123

POST /tenants/t1/orders/ORD-456/confirm
```

These three APIs have very different goals:

- **Hashed JS asset:** content at that URL is immutable and identical across users; browser and CDN caching fit well.
- **Product catalog:** many callers read the same snapshot while sources mutate prices, stock, and tenant state; CDN, Redis, and Caffeine can all help **provided public, tenant, and visibility scopes stay isolated**.
- **Order confirmation:** must run domain validation, verify live price/stock per requirements, and commit a transaction; **never treat a cache HIT as authority for a transactional decision**.

First question before writing any config:

> **What work can safely be skipped when a key already has a reusable snapshot?**

Next question:

> **Who is permitted to share that snapshot, how stale may it get, and who is responsible for invalidating it when the source changes?**

Without clear answers, optimize SQL/indexes, shrink payloads, or fix N+1 queries before adding another cache tier.

### 1.1. Five Properties of Every Cached Entry

Every entry needs a clear conceptual contract:

```text
Identity:         logical key plus tenant/visibility scope
Value:            immutable representation or read model
Authority:        database, service, or index guaranteeing truth
Freshness:        sourceVersion, generatedAt, validUntil, TTL
Invalidation:     triggering events, owner, fan-out scope
```

If the key holds only the SKU while the value carries personalized pricing, identity is incomplete. If the TTL is 5 minutes while business rules demand revoking permissions within 1 second, the freshness contract fails regardless of provider.

## 2. Map of Cache Tiers and Sharing Scopes

```mermaid
flowchart LR
    A[Client private browser] --> B[CDN / HTTP shared cache]
    B --> C[Spring API / authorization]
    C --> D[Caffeine L1 Pod A]
    C --> E[Caffeine L1 Pod B]
    D --> F[(Shared Redis L2)]
    E --> F
    F --> G[(Database / search / origin API)]
```

This illustrates **candidate layers**; an individual request hits one pod, not both Pod A and Pod B simultaneously. Many APIs omit CDNs, skip Redis, or bypass Caffeine entirely.

| Tier | Sharing Scope | Typical Purpose | When Data Is Lost | Primary Risks |
| --- | --- | --- | --- | --- |
| Browser/private HTTP cache | Specific browser/profile | Cut network hops, speed up page loads | Eviction, cache clear, expiry | Private data persisted on device across logout/revocation |
| CDN/shared HTTP cache | Clients sharing edge PoPs | Cut origin RTT and internet egress | TTL, purge, edge eviction | Leaking user data, wrong `Vary`/key, purge lag |
| Caffeine L1 | **Single JVM / pod** | Ultra-fast local lookup avoiding Redis/network | Process restart, eviction, expiry | Heap/GC pressure, cross-pod staleness |
| Redis L2 | Pods and services fleet-wide | Share hot data, offload DB/APIs | TTL, eviction, failover | Network latency, memory pressure, stale refills, outages |
| Database / search index | Authoritative source or source read model | Correctness and rich queries | Retention/transaction lifecycle | Query latency, lock contention, index lag |

**Crucial distinction:** Caffeine stores Java objects inside each JVM's RAM, Redis is a networked cache backend, and HTTP caching governs client/proxy representations. **An HTTP header never alters Redis or Caffeine entries**, and Redis `DEL` never purges CDNs or browsers.

### 2.1. Which Tier Answers First?

When all three tiers sit in front of a resource:

```text
Browser HIT (fresh):
    no HTTP request leaves the client

Browser MISS:
    CDN HIT (fresh):
        Spring API is never called

CDN MISS:
    Spring auth / policy
       -> Caffeine HIT:
            skips Redis and DB
       -> Caffeine MISS, Redis HIT:
            skips DB
       -> Redis MISS:
            queries authoritative source
```

For any cache HIT to remain valid, **every participating layer** must enforce matching keys, identities, authorization, and freshness rules.

## 3. Decision-Oriented Comparison Matrix

| Criterion | Local Caffeine | Shared Redis | HTTP Browser / CDN |
| --- | --- | --- | --- |
| Where it lives | JVM heap | Redis node / cluster | Browser / edge proxy |
| Main advantage | Sub-microsecond lookups, zero network | Cross-pod sharing, cuts origin calls | Skips network/app tiers entirely, cuts bandwidth |
| Data identity | Java key object | Serialized key + value | URL + selected headers/variants per HTTP rules |
| Invalidation scope | Single JVM cache object | Redis keys / namespaces | Browsers lack active purge; CDNs purge by URL/tag per provider |
| TTL mechanism | Caffeine `Expiry` / write / access | `EXPIRE` / `SET ... EX/PX` | `Cache-Control`, `Expires`, `Age`, revalidation |
| Capacity controls | `maximumSize` / `maximumWeight`, heap | `maxmemory`, eviction policies | Client / CDN storage quotas |
| User-specific data | Safe only with scoped keys and external authZ | Possible with strict backend isolation | Browser `private`; CDN `public` only for shareable responses |
| Serialization | Local objects, can skip codecs | Mandatory serialization/schema | HTTP byte representations |
| Survives pod restart? | No | Possible depending on topology/failover | Independent of pods; depends on client/edge |
| Failure modes | Eviction, OOM/GC, pod restarts | Timeouts, partitions, eviction, failover | CDN bypass/outage, stale serving, key confusion |
| Transactional with DB? | Non-atomic | Non-atomic | Non-atomic |
| Operational complexity | Low for single instances | Moderate (Redis ops + invalidation) | Headers, security, `Vary`, CDN purges |
| Best suited for | High-frequency reads within a pod | Hot data shared across pods | Public or well-scoped HTTP representations |

### 3.1. Measuring "Fastest" Across the Whole Path

- L1 HIT beats Redis `GET` by eliminating network round trips.
- A CDN HIT can beat hitting your origin even if Redis L1 is blazing fast.
- Oversized or mutable Caffeine values can hurt tail p99 via GC pauses.
- Redis `GET` incurs network and decode overhead; a tuned in-region SQL query taking a couple milliseconds can rival it.
- A CDN HIT with a broken key or security header becomes a **security incident** despite great latency.

Measure **end-to-end p95/p99 latency and correctness**, rather than extrapolating from `Map.get()` vs. Redis `GET` microbenchmarks.

## 4. Prioritized Decision Framework

Evaluate options in order:

1. **Correctness & security:** Is caching safe here? Who may read it? Must checks run on every request?
2. **Freshness:** How stale can values get? Are there hard deadlines or read-your-writes contracts?
3. **Scope:** Single JVM, multi-pod fleet, multi-service, single browser, or public internet?
4. **Access pattern:** Skewed hot keys or unique one-off queries? What is the read/write ratio?
5. **Origin bottleneck:** Slow queries, network RTT, heavy aggregation, N+1 queries, CPU, or connection limits?
6. **Footprint & cost:** Key counts, payload sizes, codecs, JVM heap, Redis memory, CDN bandwidth?
7. **Invalidation:** Single keys, dependent lists/searches, query generations, event durability?
8. **Failure mode:** When Redis, CDN, or L1 drops out, can the origin handle miss volume?
9. **Observability:** Can metrics/traces prove net benefit?
10. **Rollout & rollback:** Can you disable caching, tune TTLs, or bump keys without breaking correctness?

If Steps 1 and 2 fail, **stop before picking a cache technology**.

### 4.1. Decision Tree

```mermaid
flowchart TD
    A[Data or computation to accelerate] --> B{Has side effects or requires live source verification?}
    B -->|Yes| C[Do not cache the decision; separate a read model if needed]
    B -->|No| D{Is the HTTP representation public and shareable?}
    D -->|Yes| E[Evaluate browser/CDN with proper Cache-Control and Vary]
    D -->|No| F{Repeated reads on the same key inside one JVM?}
    F -->|Yes| G[Evaluate local Caffeine]
    F -->|No| H{Multiple JVMs sharing hot keys?}
    H -->|Yes| I[Evaluate shared Redis]
    H -->|No| J[Optimize query/source; consider no cache]
    E --> K{Origin still heavily loaded and backend data reusable?}
    G --> K
    I --> K
    K -->|Yes| L[Consider coordinated multi-tier protocol]
    K -->|No| M[Keep simplest design meeting SLA]
```

This is a **discussion guide**, not a rigid script. Public endpoints with tight origin rate limits may need Redis behind a CDN; multi-pod tenant-private APIs may use Redis while barring CDNs.

## 5. When to Choose Local Caffeine

Caffeine fits when:

- Each pod sees frequent repeated hits on hot keys.
- Payloads are small-to-medium immutable snapshots/DTOs avoiding network serialization.
- Brief per-pod divergence within TTL/invalidation lag is acceptable.
- **JVM heap budgets** comfortably absorb entry counts or weights.
- Redis round trips add meaningful latency on hot paths.
- Data mutates infrequently or pods receive L1 invalidation signals.
- Simple `@Cacheable` via `CaffeineCacheManager` suffices for read models.

### 5.1. Example: Slowly Changing Locale/Config Dictionaries

A 6-pod service repeatedly reads the same 2,000 config/locale entries averaging a few KiB and changing a few times a day. Caffeine sharply reduces Redis/API calls. If published updates must take effect immediately, pair it with pod-wide invalidation/version events; TTL alone leaves staggered staleness.

### 5.2. Native Caffeine Example

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ConfigKey, ConfigSnapshot> localConfig =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();

ConfigSnapshot snapshot = localConfig.get(
        key,
        k -> configSource.loadAuthoritative(k));
```

`ConfigKey`, `ConfigSnapshot`, and `configSource` represent illustrative application types.

- `Cache.get(key, loader)` coalesces concurrent misses for the same key **within that single cache instance**.
- `expireAfterWrite` measures age from write time; it cannot detect upstream publishes.
- `maximumSize` caps entry counts, **not absolute heap bytes**.
- Keep cached objects immutable; shared mutable references risk data races inside the JVM.
- Bound loaders with deadlines and error handling; never hang indefinitely on origin calls.

### 5.3. When Local Caffeine Alone Falls Short

- Pods require a shared snapshot without tens of seconds of per-pod skew.
- Cache loading is expensive and frequent deploys/autoscaling would swamp the origin.
- Working sets exceed per-JVM heap limits.
- Correctness needs cross-pod coordination, leases, or fencing.
- Warm state must survive restarts (though caches should not be assumed persistent by default).
- Cross-service sharing saves substantial origin work and Redis/serialization overhead is modest.

**Caffeine does not replicate across JVMs by default.** Identically named caches on Pod A and Pod B remain completely separate instances.

## 6. Benefits and Heap Costs of Caffeine Across Multiple Pods

Assume:

```text
12 pods
30,000 entries per pod
2 KiB average payload per entry
```

Approximate payload per pod:

```text
30,000 × 2 KiB = 60,000 KiB ≈ 58.6 MiB
```

Fleet-wide payload across 12 pods:

```text
12 × 58.6 MiB ≈ 703.2 MiB
```

This **illustrative estimate** omits Java object headers, map structures, key objects, metadata, string overhead, fragmentation, and GC headroom. Retained object graphs several times larger than payload estimates alter RAM needs drastically.

### 6.1. Autoscaling Implications

Scaling from 12 to 36 pods:

- Triples total fleet L1 memory footprint.
- Spawns cold-L1 pods driving extra misses toward Redis/DB.
- Duplicates the same hot set across three times as many JVMs.
- Depresses per-pod hit ratios during warmup.
- Relies on Redis L2 (if present) having headroom to absorb cold L1 traffic.

Calculate **fleet hit rate from aggregate hit and lookup totals**, never by averaging per-pod hit percentages under uneven traffic.

### 6.2. Weight-Based Bounding

When entry sizes vary widely, use `maximumWeight` with a `weigher` instead of `maximumSize` alone. Remember weighers return **your approximate integer weight**, not true retained heap measurements, and mutating objects post-write corrupts weight accounting.

Caffeine eviction is also not strict FIFO; never write tests asserting the oldest inserted key is always evicted first.

## 7. When to Choose Shared Redis

Redis fits when:

- Multiple JVMs or services query hot data and benefit from **one shared cache**.
- Working sets are too large or expensive to duplicate across every pod's heap.
- Identity/read models share canonical namespaces across services.
- Shared TTLs, evictions, or atomic backend operations are needed.
- You want to shield slow or rate-limited databases/external APIs.
- You need shared invalidation state or a shared L2 tier beneath Caffeine.

### 7.1. Example: Product Details Across 20 Pods

```text
20 pods read product t1/SKU-123.
Without L2:
  every pod can miss independently against the database.

With Redis L2:
  local L1 MISS -> Redis HIT -> skips the database.
```

Redis effectively shields cold pods, though keep in mind:

- Redis `GET` adds network and codec costs.
- Redis still incurs misses and outages.
- Pod A updating Redis **never evicts** Pod B's Caffeine cache.
- Redis enforces `maxmemory` evictions and can lose data on failover; cache puts are not durable database transactions.

### 7.2. Keys and Serialization

```text
catalog:prod:product:detail:k3:tenant-t1:SKU-123
```

Components:

- `catalog:prod`: application and environment.
- `product:detail`: domain and projection.
- `k3`: key schema version.
- `tenant-t1:SKU-123`: logical identity.

Store immutable DTOs alongside explicit metadata:

```json
{
  "schemaVersion": 3,
  "tenantId": "t1",
  "sku": "SKU-123",
  "sourceVersion": 42,
  "validUntil": "2026-12-05T03:05:00Z",
  "payload": {
    "title": "Mechanical Keyboard",
    "priceMinor": 1090000,
    "currency": "VND"
  }
}
```

Interpret `validUntil` against synchronized server clocks and business SLAs—never trust arbitrary client timestamps.

### 7.3. Redis Is a Cache, Not an Implicit Source of Truth

Whenever Redis eviction or outage wipes cached entries, the system must **reconstruct them from the authoritative source**. Financial balances, transactional quotas, and strong-consistency permissions must not implicitly treat a Redis cache as the system of record without dedicated transactional design.

If Redis genuinely serves as your **primary state store**, that is a persistence and consistency engineering problem rather than "adding a cache for speed."

## 8. Redis Failure Modes Differ from Caffeine

A Redis disruption can trigger:

- TCP timeouts and connection-pool exhaustion.
- Every prior cache HIT turning into origin DB traffic.
- Concurrent pod retries hammering the database.
- Premature key eviction under `maxmemory-policy`.
- Failover replication lag losing keys or rewinding versions.
- Deserialization mismatches during rolling deployments.
- High-cardinality query keys evicting hot entity keys.

### 8.1. Separate MISS from ERROR

```text
HIT:
    valid value exists for key

MISS:
    key absent or expired

STALE:
    entry present but fails sourceVersion or deadline

ERROR:
    Redis timeout, network drop, corrupt bytes, decode exception
```

Never convert Redis timeouts into `NOT_FOUND` or cache empty lists as authoritative answers. When failing open toward the source, enforce **origin concurrency limiters**, timeouts, circuit breakers, and metrics so Redis incidents do not cascade into DB failures.

### 8.2. Do Not Apply One Failure Policy Everywhere

- Public catalog reads may fall back to the source within capacity limits.
- Sensitive endpoints may fail closed if permissions or sources cannot be confirmed.
- Heavy queries may return safe errors instead of launching 10,000 concurrent origin queries.
- Stale fallbacks apply only within **approved freshness SLAs** and never bypass authorization.

### 8.3. Separate Cached Payloads from Control Metadata

Query generations, source watermarks, and fencing counters dictate **which keys remain valid**. If Redis eviction drops control state and resets a counter to 0, stale keys can reactivate.

Control state needs **durable/monotonic recovery** or explicit "unknown => bypass/rebuild" behavior—never treat critical coordination counters like disposable payload entries.

## 9. When to Choose Browser / CDN HTTP Caching

HTTP caching applies when HTTP responses are requested repeatedly under explicit sharing semantics. Two main categories qualify:

**Public, Immutable Assets:**

- Content-hashed JS, CSS, and image URLs.
- Public documentation and static files.
- Versioned product media URLs.

**Public Representations Tolerating Brief Staleness:**

- Public catalogs and editorial articles.
- Public API responses keyed cleanly by query/locale.
- Large payloads paired with cheap `ETag` validators.

### 9.1. `Cache-Control` Drives Storage and Reuse

| Header | Core Semantics |
| --- | --- |
| `Cache-Control: public, max-age=300` | Permits shared caching if eligible; fresh for 300s |
| `Cache-Control: private, max-age=30` | Browser/private caches may store; shared CDNs must not |
| `Cache-Control: no-cache` | May store, yet **must revalidate before reuse** |
| `Cache-Control: no-store` | HTTP caches must not retain request/response representations |
| `Cache-Control: public, max-age=60, s-maxage=600` | Assigns distinct lifetimes to browsers vs. shared caches |
| `ETag`/`Last-Modified` | Validators for conditional GET/304; does not make origin validation cheap automatically |
| `Vary: Accept-Language` | Caches must separate stored entries by header value |

**Watch closely:** `no-cache` does not mean "do not store"—use `no-store` to prohibit storage. `private` neither encrypts payloads nor bars local device retention; `public` does not enforce business access policies.

### 9.2. HTTP Caching of Private Responses

`GET /me/profile` might allow short browser-only caching via `private` if policy permits brief staleness. Endpoints returning tokens, billing records, or sensitive personal state require `no-store` per policy.

**Never enable shared CDN caching on user-specific endpoints just for high hit rates.** Authentication/authorization must still run where required, and CDN keys/`Vary` headers must capture every varying dimension. Without proven isolation, forbid `public`.

### 9.3. HTTP Caching Is Independent of Server Method Caches

Adding `@Cacheable` with Caffeine/Redis does not emit HTTP `Cache-Control` headers, and emitting `Cache-Control: no-store` never clears server-side caches.

Combining HTTP and backend caching requires two explicit contracts:

- HTTP headers, ETags, and CDN key/purge rules.
- Server-side keys, TTLs, invalidation, and revisions.

Never treat them as a single synchronized mechanism.

## 10. HTTP Revalidation: Saving Bytes Does Not Always Save Database Calls

Example:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v42"

{"category":"keyboards","revision":42}
```

Subsequent browser/CDN request:

```http
GET /catalog/keyboards HTTP/1.1
If-None-Match: "catalog-v42"
```

If unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
```

`304` omits the response body, letting the client reuse its stored copy once validated.

**Yet the request still hits the origin.** If Spring spends 200 ms querying PostgreSQL and serializing JSON just to derive an ETag, 304 saves bandwidth without cutting origin CPU or DB QPS.

### 10.1. Where HTTP Caching Beats Server Caches

On hashed `app.7a31.js`, browser HITs emit zero requests to CDNs or Spring—something Redis cannot match. CDN HITs absorb edge traffic before it hits Spring, shifting workload metrics so app-level hit counts drop even though total client hit rate stays high.

### 10.2. CDN-Specific Pitfalls

- Cache keys spanning path, query string, headers, and cookies.
- `Vary` interaction with locales and compression (`Accept-Encoding`).
- `Authorization`/`Set-Cookie` bypassing or overriding cache rules.
- Purge API semantics and tag-based invalidation.
- `stale-while-revalidate` and `stale-if-error` within policy.
- Multi-PoP propagation delays across edge nodes.
- Caching rules for 401/403/404 and redirects.
- Security filters or reverse proxies overwriting headers on the wire.

**Never verify CDN safety solely from a Spring controller unit test.** Validate end-to-end through staging edge routes using multiple distinct test accounts.

## 11. Matching Scenarios Before Combining Cache Tiers

Illustrative options:

| Scenario | Candidate Approach | Deciding Conditions |
| --- | --- | --- |
| Content-hashed JS/CSS | Browser + CDN, long TTL | Immutable representation at URL |
| Versioned public product images | CDN / browser | New URL or purge on image change |
| High-QPS public catalog API | CDN + Redis, optionally Caffeine | Uniform representation, clear key/TTL/ETag |
| Multi-pod tenant product detail | Redis L2, optional Caffeine L1 | Strict tenant key scope, cross-pod invalidation |
| Rare-write app config/dictionaries | Local Caffeine | Version/invalidation signal on publish |
| Arbitrary low-repeat search filters | Optimize query/index first | Query key cardinality too high for caching |
| Popular Top-N, heavy aggregates | Shared Redis or pre-aggregation | High reuse, bounded freshness allowed |
| Single-user private profile | HTTP `private` or `no-store`; scoped server cache if needed | No public CDN, auth checks every call |
| OTPs, tokens, refresh secrets | HTTP `no-store`; avoid caching sensitive models unnecessarily | Zero HTTP retention of secrets |
| Catalog page prices/stock hints | Short TTL + invalidation, optional tiers | Bounded staleness matches browse SLA |
| Checkout price and stock | Live authoritative/transactional read; ignore browse cache | Write commands demand live truth |
| Instant-revocation permissions | Authoritative check or strong revocation barrier | Never skip authZ on cache HIT |
| Fleet-wide rate limit counters | Dedicated atomic Redis state/algorithms | Distinct from stale-tolerant data caching |
| Periodic heavy-read reports | Materialized view + optional cache | Clear generation, epoch, and serving contract |

Treat these as **benchmark candidates**, not rigid prescriptions detached from your workload.

## 12. When One Layer Is Enough

### 12.1. Caffeine Only

Best for small data sets with heavy intra-pod key repetition where restarts may drop cache state and immediate cross-pod sync isn't required.

Pros: minimal setup, zero network dependency. Cons: cross-pod skew and per-pod RAM multiplication.

### 12.2. Redis Only

Best when many pods share a hot set and local L1 adds minor gain or excessive heap cost—for instance, caching 10,000 product DTOs across 20 pods where Redis RTT is well below SQL query latency.

Pros: single shared backend state, uniform backend invalidation. Cons: network RTT and Redis becoming a critical hot dependency requiring resilience engineering.

### 12.3. HTTP Only

Best for static files and public endpoints where browser/CDN HITs eliminate almost all origin requests, making redundant Redis/Caffeine copies pointless.

Risks: URL versioning, HTML entry-point caching, purge lag, and `Vary`/security mistakes.

### 12.4. No Cache

Best when:

- Queries are already fast and indexed cheaply.
- One-off keys produce near-zero reuse.
- Payloads are sensitive or hard to isolate safely.
- Freshness demands exceed what invalidation infrastructure can guarantee.
- Operational complexity outweighs marginal latency gains.

**Skipping caches is a legitimate engineering choice.**

## 13. When to Combine Multiple Tiers

Multi-tier setups pay off when **each tier eliminates a distinct bottleneck**:

```text
Browser / edge:
  avoids round trips to the origin region

Caffeine L1:
  avoids Redis network hops for pod-local hot keys

Redis L2:
  avoids database calls for shared hot sets and cold pods

Optimized database query:
  keeps cache MISS paths fast and accurate
```

Multi-tier read path:

```mermaid
flowchart TD
    A[HTTP request] --> B{Browser/CDN fresh HIT?}
    B -->|Yes| Z[Serve representation per cache policy]
    B -->|No| C[Spring authorization / request rules]
    C --> D{Caffeine L1 valid?}
    D -->|Yes| R[Immutable snapshot]
    D -->|No| E{Redis L2 valid?}
    E -->|Yes| F[Populate L1 with remaining TTL]
    F --> R
    E -->|No| G[Single-flight + global origin limiter]
    G --> H[(Authoritative source)]
    H --> I[Validate version/deadline/identity]
    I --> J[Conditionally publish L2, then L1]
    J --> R
    R --> K[Per-request mapping + HTTP headers]
    K --> Z
```

This represents a **target protocol**. Caching never substitutes for mandatory security enforcement.

### 13.1. Do Not Stack Tiers Just to Use More Tools

Three-tier setups complicate operations when unwarranted:

- Hard freshness becomes harder to enforce across boundaries.
- Invalidation must fan out reliably to multiple targets.
- Stale L1 entries can mask fresh L2 updates.
- Downstream layers risk extending upstream snapshot TTLs.
- Redis outages send synchronized traffic spikes into the DB.
- Fragmented hit metrics obscure which layer actually helps.

If a CDN already serves 98% of hits and origin QPS is tiny, adding Redis L2 and Caffeine L1 wastes effort and budget.

## 14. Caution: `CompositeCacheManager` Is Not a Multi-Level Cache

Spring's `CompositeCacheManager` only **locates the first `Cache` matching a cache name across configured managers**—it does not execute:

```text
cache.get(key):
  try L1
  if MISS try L2
  if MISS load origin
  put L2 + L1
  return value
```

If the first registered manager dynamically creates missing cache names, the composite always stops at the first manager and never reaches Redis.

True L1->L2 behavior requires:

- A custom `Cache` adapter implementing `get`/`put`/`evict`/`clear` consistently; or
- A domain read service owning the explicit cache-aside protocol; or
- A vetted multi-tier library meeting your semantics.

Explicitly specify **lookup order**, TTL propagation, key encoding, negative caching, consistency checks, fallbacks, metrics, invalidation fan-out, and Redis outage behavior. Stacking two annotations on one method never builds this protocol.

## 15. Define Keys by Identity and Scope, Not Provider

A cached payload must represent the exact same logical identity whether held in Caffeine, Redis, or HTTP (when shareable).

### 15.1. Entity Identity Keys

```text
productDetail:
  tenantId + sku + projectionVersion

  if view depends on locale/currency:
  tenantId + sku + locale + currency + visibilityScope
```

### 15.2. Query Result Keys

```text
productSearch:
  tenantId
  + canonical filters
  + sort fields/directions
  + page/size/cursor
  + locale/currency/visibility scope
  + querySchemaVersion
  + indexRevision/generation
```

### 15.3. HTTP Cache Keys

```text
HTTP representation:
  method + URL + selected request headers
  + Vary matching + CDN-specific cache key policy
```

If one URL serves Vietnamese or English HTML depending on `Accept-Language`, omitting `Vary: Accept-Language` or explicit URL locales serves users the wrong language.

### 15.4. Canonical Key Principles

- Never embed raw access tokens or email addresses in keys.
- Avoid unnecessary per-user keys when payloads are truly tenant-public, while keeping authZ enforced externally.
- Normalize unordered filter sets while keeping sort ordering intact.
- Distinguish absent, default, and explicit `null` when semantics differ.
- Escape or length-prefix segments to prevent delimiter collisions.
- Version schemas cleanly for safe rolling upgrades and rollbacks.
- Separate environments and tenant namespaces.
- Reuse one canonical key builder across reads, writes, and invalidations.

**Accurate cache keys are a security requirement**, not just a hit-ratio detail.

## 16. TTLs and Hard Freshness Across Multiple Tiers

A subtle bug:

```text
T0:    Database returns Product v41, validUntil=T0+120s.
T+70:  Redis L2 still holds v41.
T+80:  Caffeine Pod B reads v41 from Redis and stores in L1 with TTL=120s.
T+120: Source validity expires.
T+200: L1 may still return v41 if deadlines go unchecked.
```

**Downstream tiers must never reset a snapshot's original lifetime.**

### 16.1. Remaining-TTL Rule

```text
remaining = max(0, sourceValidUntil - now)

redisTtl = min(redisConfiguredMaxTtl, remaining)

l1Ttl = min(l1ConfiguredMaxTtl, remaining)
```

Implementation precautions:

- Keep clocks and time units consistent; never subtract `System.nanoTime()` from Unix epochs.
- Account for clock skew across app nodes, Redis, and edges.
- Validate expiration metadata on reads, not only on writes.
- Anchor `sourceVersion` and `validUntil` to real source truth.
- Refuse to cache already-expired snapshots.
- Pair TTL caps with active invalidations whenever updates occur faster than TTLs.

### 16.2. End-to-End Staleness Budget Exceeds Minimum Single-Tier TTL

When Redis passes an aging item to L1 with a fresh TTL, total staleness accumulates. Likewise, a CDN adding a long `s-maxage` atop an aging backend cache extends total user-visible age.

Manage the full path using a **source freshness budget**, remaining lifetime propagation, ETags, and purges—never guess `L1=60s, L2=120s, CDN=300s` intuitively.

### 16.3. Hazard of `expireAfterAccess` on Hot Keys

`expireAfterAccess` extends hot keys indefinitely under steady traffic. For prices, entitlements, and any time-sensitive records, never rely on access-based TTL alone; combine write TTLs, hard deadlines, and invalidations.

## 17. Driving Invalidation from the Mutating Authority

A single write can affect:

```text
ProductDetail[tenant+SKU]
CategoryList[tenant+category+page]
SearchResult[tenant+filters+sort+page]
Ranking[tenant+category]
CDN [/catalog/products/SKU]
Caffeine L1 on every pod
Redis L2
```

Calling `@CacheEvict` on Pod A affects only its targeted `CacheManager`, **leaving all other tiers and pods stale**.

### 17.1. Emit Post-Commit

For a source DB write:

```text
1. Authorize write and validate business rules.
2. Within DB transaction:
       update Product v42
       insert outbox ProductChanged(v42)
       COMMIT
3. Dispatcher/consumer:
       invalidate Redis detail/query caches
       propagate invalidation to Caffeine pods
       purge CDN keys/tags if public responses depend on it
4. Readers:
       verify sourceVersion/generation/deadline
```

Transactional outboxes paired with idempotent, retrying consumers survive process crashes across commit boundaries far more reliably than in-memory `@TransactionalEventListener(AFTER_COMMIT)` listeners.

### 17.2. DB + Cache Never Form One Atomic Transaction

Combining `@Transactional` with `@CachePut` **does not create an atomic distributed transaction across your database and Caffeine/Redis**.

Failure windows include:

- Cache `PUT` executes before a DB rollback.
- DB commits, then the process crashes before cache eviction.
- DB commits, then Redis `SET` times out.
- Pod A evicts L1 while Pod B keeps old state.
- CDN purges roll out unevenly across edge PoPs.
- Slow loaders complete late and overwrite newer cache state.

`TransactionAwareCacheManagerProxy` defers certain operations until after transaction commit, yet crash windows remain and updates still do not broadcast across pods and edges.

## 18. `sourceVersion`, Generations, and Stale Refills

A common race:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant B as Writer B
    participant C as Shared cache
    A->>DB: Read v41
    DB-->>A: Snapshot v41
    Note over A: A stalls
    B->>DB: Commit Product v42
    B->>C: Invalidate/put v42
    A->>C: Arrives late, puts v41
    Note over C: Unconditional put restores v41
```

Standard `@CachePut`, Redis `SET`, and Caffeine `put` offer no built-in protection against **version regression**.

### 18.1. Enforcing Monotonic Versions Where Needed

- In Caffeine, use atomic `compute` operations comparing `sourceVersion`.
- In Redis, run atomic scripts or conditional writes validating version, metadata, and TTL within colocated key slots.
- With generation-versioned keys, publish only into the generation observed before loading; newer readers query newer generations.
- Once an entry is evicted or deleted, version checks stored **solely inside the deleted entry** vanish; keep external watermarks, tombstones, or generation pointers to block stale resurrections.
- Where strict consistency is mandatory, route critical reads straight to the source/transaction instead of relying on cache coordination.

### 18.2. Query Caches Are Harder Than Entity Caches

A query page holds more than individual entity payloads—it encodes **membership, sort order, `totalCount`, and facets**. Updating `Product v42` in entity cache never repairs stale page IDs from `r18` when a price or category change moves an item into or out of a filter.

Use query group generations, index revisions, or short eventual-consistency TTLs rather than assuming entity eviction updates search listings.

### 18.3. Idempotent Invalidation

Events arrive more than once or out of order. Consumers must:

- Inspect event IDs, `sourceVersion`, and monotonic revisions.
- Never wind watermarks backward on old events.
- Avoid bumping query generations needlessly on duplicate events.
- Monitor retries, lag, dead-letter queues, and reconciliation jobs.
- Never trust non-durable Pub/Sub broadcasts alone if pods can disconnect.

## 19. Cache Stampedes and Protecting the Source Under Mass Misses

When a hot key expires:

```text
Pod A: 100 missing requests
Pod B: 100 missing requests
Pod C: 100 missing requests
Redis: key also just expired
=> origin receives surges of duplicate loads.
```

### 19.1. Single JVM

Caffeine `Cache.get(key, mappingFunction)` and Spring `@Cacheable(sync=true)` (on supporting providers) coalesce concurrent loads per key **within one cache instance/JVM**.

### 19.2. Multiple JVMs

To curb cross-pod duplicate loads:

- Per-key distributed leases with timeouts and fencing where required.
- Double-checking Redis after acquiring a load lease.
- Leader loading with bounded follower waits or safe freshness fallbacks.
- Jittered TTLs and refresh-ahead within source deadlines.
- Shared Redis L2 absorbing misses when new pods boot cold.

**Caution:** Leases alone cannot stop a stalled loader whose lease expired from writing late; pair with versioning/fencing for strict safety.

### 19.3. Distinct-Key Floods

Per-key single-flight cannot stop 10,000 misses across 10,000 different keys. Protect the source with:

- Global origin concurrency limiters.
- Per-tenant fairness and rate limits.
- Deadlines, bounded queues, and backpressure/load shedding.
- Circuit breakers on source distress.
- Admission controls rejecting uncached one-off filter permutations.
- Indexed, optimized SQL so MISS paths stay fast.

**Resilience goal:** cache failures must degrade gracefully without taking down databases or origin APIs.

## 20. Negative Caching and Source Errors by Business Policy

Lookups produce distinct outcomes:

```text
FOUND      -> value present
NOT_FOUND  -> source confirms non-existence
FORBIDDEN  -> caller lacks permission
TIMEOUT    -> source failed to answer in time
STALE      -> snapshot exceeded freshness deadline
```

Never collapse all non-values into `null`.

### 20.1. When to Negative-Cache `NOT_FOUND`

Repeated requests for missing SKUs can overload databases. Negative caching helps when:

- Tenant/SKU scope is explicit.
- Absence is source-confirmed.
- Negative TTL is shorter than `FOUND` TTLs when creations happen frequently.
- `CREATE`/`RESTORE` events invalidate negative keys.
- Authorization denials are not cached as shared `NOT_FOUND` responses across callers unintentionally.

### 20.2. Choosing Tiers for Negative Entries

- Local Caffeine: cheap when single pods repeat missing IDs.
- Redis: effective when invalid IDs hit fleet-wide.
- HTTP 404: cacheable under HTTP rules when properly scoped, bounded, and invalidated.
- Timeouts / 503s: never store as negative entries; surface errors or approved fallbacks per SLA.

### 20.3. Security During Cache or AuthZ Errors

Never treat a cached data HIT as justification to bypass unreachable authorization checks. Sensitive flows must fail safely or use an explicitly approved authorization cache protocol with revocation bounds.

## 21. Configuring Spring Boot with Local Caffeine

Gradle dependencies (with Spring Boot dependency management configured):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

Enable caching:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {
}
```

Properties-based configuration:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - publicProductDetail
      - localeDictionary
    caffeine:
      spec: maximumSize=20000,expireAfterWrite=2m,recordStats
```

**Note:** Properties rely on Spring Boot auto-configuration; declaring custom `CacheManager` beans overrides automatic creation.

### 21.1. Java `CaffeineCacheManager` Config

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager localCacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager(
                    "publicProductDetail", "localeDictionary");

    manager.setAllowNullValues(false);
    manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());

    return manager;
}
```

This applies **one shared configuration** across both named caches. To assign distinct TTLs or capacities per cache, use `registerCustomCache` (where supported by your Spring version) or separate managers/adapters.

### 21.2. Never Cache `void` or Mismatched Return Types

`@CachePut` writes the **method's return value**. If an update returns `boolean` or `void` while readers expect `ProductView`, putting corrupts cache types. Prefer `@CacheEvict` plus lazy reload unless the update returns an authoritative snapshot under post-commit/version rules.

## 22. Spring `RedisCacheManager`: Shared Caching with Explicit TTLs

Conceptual Spring Data Redis configuration:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
CacheManager sharedRedisCacheManager(
        RedisConnectionFactory factory) {

    RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                    .disableCachingNullValues()
                    .entryTtl(Duration.ofMinutes(3));

    RedisCacheConfiguration catalog =
            base.entryTtl(Duration.ofSeconds(30));

    return RedisCacheManager.builder(factory)
            .cacheDefaults(base)
            .withInitialCacheConfigurations(
                    Map.of("publicCatalogList", catalog))
            .build();
}
```

This assumes Spring Data Redis dependencies, connection factories, codecs/serializers, and key prefixes are configured properly. Default serializers and prefixes in `defaultCacheConfig()` vary across versions—always **explicitly configure and test serialization, TTLs, and namespaces** before production.

### 22.1. Separating Multiple `CacheManager` Beans in Spring

When an app defines both `localCacheManager` and `sharedRedisCacheManager`, specify targets cleanly:

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "localeDictionary",
    key = "#p0"
)
public DictionaryView getDictionary(String locale) {
    return source.loadDictionary(locale);
}

@Cacheable(
    cacheManager = "sharedRedisCacheManager",
    cacheNames = "publicCatalogList",
    key = "#p0"
)
public CatalogListView getCatalog(String category) {
    return source.loadPublicCatalog(category);
}
```

These methods use **two independent managers for distinct data classes**—neither method performs automatic L1-to-L2 fallback.

With multiple managers present, always declare default resolution clearly (`@Primary`, `CachingConfigurer`, or custom cache resolvers) so annotations without `cacheManager` never silently hit the wrong store.

### 22.2. Redis TTL Cannot Fix Stale Replica Reads

If `getCatalog` queries a lagging replica, Redis stamps a fresh TTL onto outdated data. Enforce `sourceVersion` and hard deadlines rather than trusting `entryTtl` alone.

## 23. Spring MVC HTTP `Cache-Control` for Public and Private Paths

Public endpoint example:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicCatalogController {
    private final PublicCatalogService service;

    public PublicCatalogController(PublicCatalogService service) {
        this.service = service;
    }

    @GetMapping("/public/catalog")
    public ResponseEntity<CatalogView> getCatalog() {
        CatalogView view = service.publicCatalog();

        return ResponseEntity.ok()
                .cacheControl(
                        CacheControl.maxAge(
                                Duration.ofSeconds(60))
                                .cachePublic())
                .body(view);
    }
}
```

`PublicCatalogService` and `CatalogView` are application classes. The emitted header corresponds to:

```http
Cache-Control: max-age=60, public
```

Use `public` only when payloads are **identical for every caller permitted to hit the cached response**. Incorporate `Vary` or explicit URL/query keys for locale/currency variants, and enforce security upfront whenever user permissions matter.

### 23.1. Sensitive Endpoints

```java
@GetMapping("/me/billing")
public ResponseEntity<BillingView> getBilling(
        java.security.Principal principal) {

    BillingView view = billingService.loadFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
}
```

`no-store` instructs HTTP caches not to persist responses; **it leaves Caffeine and Redis untouched** if backend layers cached anything. Controllers must still enforce real authorization.

### 23.2. `ETag` for Public Representations

```http
Cache-Control: public, no-cache
ETag: "catalog-index-r42"
```

Clients/CDNs store payloads yet validate before reuse, letting origins emit `304 Not Modified` when unchanged. Ensure ETags cover **every varying dimension** (locale, price tier, index revision).

Do not deploy shallow ETags expecting automatic DB relief if the server still loads and renders the entire body just to compute the hash.

## 24. Multi-Tier Cache Adapter: Explicit Implementation Pattern

Query boundary interface:

```java
public interface ProductSnapshotQuery {
    ProductSnapshot get(String tenantId, String sku);
}
```

Snapshot model:

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long priceMinor,
        long sourceVersion,
        long validUntilEpochMillis
) {}
```

Explicit adapter flow:

```text
get(tenantId, sku):
    key = canonicalProductKey(tenantId, sku)

    l1 = caffeine.getIfPresent(key)
    if freshAndAuthorizedForScope(l1, key):
        metric("L1_HIT")
        return l1.snapshot

    l2 = redis.get(key)
    if freshAndValid(l2, key):
        metric("L2_HIT")
        cacheL1(key, l2, remainingSourceTTL(l2))
        return l2.snapshot

    metric("ORIGIN_LOAD")
    return singleFlightWithOriginBudget(key, () -> {
        result = source.readAuthoritative(key)
        validateIdentityVersionAndDeadline(result)
        publishL2Conditionally(key, result)
        publishL1Conditionally(key, result)
        return result.snapshot
    })
```

**This is pseudocode**, not built-in Spring/Caffeine/Redis APIs (`freshAndAuthorizedForScope` is an application obligation you must build and test).

### 24.1. Why Verify Payload Identity on Cache Hits?

Key bugs or serialization errors can return another tenant's payload from Redis. Verify invariants on read:

```text
requested.tenantId == value.tenantId
requested.sku      == value.sku
value.schemaVersion supported
value.validUntil   >= now
value.sourceVersion acceptable
```

Never mistake a cache HIT for payload validity. On private routes, execute authorization in the use case prior to cache lookups while still keeping keys/values scoped.

### 24.2. Tier-Specific Failure Handling

- Caffeine MISS -> proceed to Redis.
- Redis MISS -> proceed to source.
- Redis ERROR -> record metrics/breaker state, run **budgeted** source fallback or fail per SLA.
- L1 STALE -> discard rather than serving outdated bytes.
- Decoder mismatch -> reject, track metrics, optionally evict malformed keys.
- Source TIMEOUT -> never write negative `NOT_FOUND` markers.
- Late v41 source load finishing after v42 -> use conditional writes or generation keys to block stale overwrites.

### 24.3. Orchestrate in Services, Not Controllers

Controllers should invoke query/application use cases rather than scattering `redis.get`, `caffeine.get`, TTLs, and purges across HTTP handlers. Keep read tiering inside **cache adapters/query boundaries** and mutations/invalidations inside **domain event/command owners**.

## 25. Authorization and Side Effects: Cache Hits Skip Method Bodies

A dangerous Spring Cache anti-pattern:

```java
@Cacheable(cacheNames = "profile", key = "#p0")
public ProfileView getProfile(String userId, Principal caller) {
    authorization.assertCanRead(caller, userId);
    auditRequiredRead(caller, userId);
    return repository.findProfile(userId);
}
```

A hit on `userId` **skips the entire method body**, bypassing both authorization and audit logging—a severe vulnerability if keys omit caller scope.

### 25.1. Safer Boundary Design

```text
ProfileQueryUseCase.getProfile(caller, userId):
    authorization.assertCanRead(...)        // always executes
    auditRequiredRead(...)                  // always executes
    return cachedSnapshotReader.read(userId) // may hit or load
```

Extract `cachedSnapshotReader` into a distinct Spring bean so calls pass through the Spring proxy rather than failing via `this.cachedMethod()` self-invocation.

Whenever payloads or visibility depend on permissions, scope keys and invalidations accordingly—separating auth checks alone does not isolate personalized data.

### 25.2. Public Caches Never Exempt Authenticated APIs from Auth Checks

Even when an API returns identical payloads to authorized users, per-request quotas and entitlements must execute **before CDN HITs short-circuit the flow**—either via edge auth or by disabling shared pre-auth caching.

**HTTP public caching is a distribution policy, not read authorization.**

## 26. Cost Modeling: Judge Hit Rates Alongside Origin Costs

A 70% hit rate can underperform an indexed query, while a 20% hit rate pays off handsomely if each miss avoids a multi-second report calculation.

Basic model:

```text
Tmean = h × Thit + (1 - h) × Tmiss

OriginCallsPerSecond ≈ QPS × (1 - h)
```

This assumes one origin load per MISS; adjust models for multi-tier L1/L2, retries, coalescing, and prefetching.

### 26.1. When Low Hit Rates Increase Latency

```text
QPS: 1000
Original optimized query: 8 ms
Redis HIT path: 2 ms
Redis MISS+source+put path: 13 ms
Measured hit rate: 15%
```

```text
Tmean_cache = 0.15 × 2 + 0.85 × 13
            = 0.3 + 11.05
            = 11.35 ms
```

Uncached latency is roughly 8 ms. Caching here degrades mean latency, burns Redis memory/network, and adds invalidation complexity—signaling **to tune queries or drop caching** rather than expanding cache RAM.

### 26.2. When Hot-Key Repetition Clearly Wins

```text
QPS: 20,000
Origin query: 40 ms
Caffeine HIT: 0.2 ms
Redis HIT: 2 ms
Overall source miss: 2%
```

With a 2% source miss rate:

```text
Origin QPS ≈ 20,000 × 0.02 = 400
```

In theory, this eliminates roughly 19,600 origin calls/s (prior to prefetch/retries)—making caching worthwhile **if payloads are shareable, freshness holds, and memory fits budget**.

### 26.3. Include Write Amplification and Memory Overhead

| Resource | Caffeine | Redis | CDN / HTTP |
| --- | --- | --- | --- |
| Memory | Per pod | Shared Redis memory | Edge / browser per provider |
| CPU | Hashing, eviction, object graphs, GC | Redis commands, codecs | Compression, edge rules |
| Network | Zero on local HIT | App <-> Redis | Client <-> edge / origin |
| Writes | Evict/put per JVM | Shared put/evict | Purges / generation / versioned URLs |
| Cold-start | New pods start L1 cold | Warm Redis L2 helps absorb load | Edge / browser misses |
| Telemetry | Per-pod stats | Redis / cache outcomes | HIT / MISS / BYPASS / Age / 304 |
| Consistency cost | Multi-pod events | Races / TTL / versioning | Cache key / security / edge purge |

**Benchmark real workloads**, never extrapolate system-wide savings from single-key microtests.

## 27. Capacity Estimation and Eviction Planning

Measure before enabling caches:

```text
EntryCount
AverageBytes / P95Bytes
KeyOverhead
ObjectGraphOverhead
HotSetSize
Retention/TTL
NumberOfPods
PeakWriteRate
```

### 27.1. Caffeine Heap

`maximumSize` bounds **entry counts**, not bytes. Under variable value sizes, evaluate `maximumWeight`/`weigher` alongside heap profiling.

On a `-Xmx=1GiB` JVM, leave generous headroom beyond cache budgets for request allocations, HTTP buffers, ORM/JSON parsing, native/JIT overhead, and GC stability.

### 27.2. Redis Memory

Budget for keys, payloads, Redis data structures, allocator overhead, replication buffers, and persistence; align `maxmemory` and eviction policies with workload classes.

Applications must recover gracefully when cache entries evict. If Redis stores critical generation/fencing state, evictions **must never rewind versions backward**.

### 27.3. CDN / Browser Quotas

HTTP caches evict freely under provider limits; `max-age=86400` specifies **maximum permitted reuse time**, never a storage retention guarantee.

## 28. Per-Tier Observability: Metrics and SLOs

Measure every layer separately to confirm net value:

| Group | Suggested Metrics | What It Must Prove |
| --- | --- | --- |
| HTTP CDN | HIT/MISS/BYPASS, `Age`, 304, bytes served | Cuts origin traffic and egress? |
| Caffeine L1 | Hits/misses, evictions, `estimatedSize`, load time | Cuts Redis GETs within heap limits? |
| Redis L2 | GET/SET latency, hit/miss/error, used memory, evictions | Cuts DB load without timeouts or thrashing? |
| Origin | QPS, query p95/p99, CPU/IO, connection waits | Source load dropped measurably? |
| Application | API p50/p95/p99, errors, fallbacks | Better user latency and stability? |
| Correctness | Stale serves, version regressions, invalidation lag | Freshness SLO holds? |
| Security | Cross-tenant/auth leak checks, DENY checks | Hits respect scopes? |
| Capacity | Heap/RSS/GC pauses, Redis RAM, CDN origin egress | Costs remain sustainable? |

### 28.1. Never Add Hit Rates That Have Different Denominators

Example:

```text
L1 requests:       10,000
L1 hits:            8,000
L1 misses:          2,000

L2 requests:        2,000
L2 hits:            1,500
L2 misses:            500
```

Rates:

```text
L1 hit rate = 8,000 / 10,000 = 80%

L2 conditional hit rate = 1,500 / 2,000 = 75%

Overall source-avoided ratio
  = (8,000 + 1,500) / 10,000
  = 95% (assuming one origin call per L2 miss)
```

**Never sum `80% + 75% = 155%`.** L2 receives only L1 misses, and CDNs/browsers absorb earlier traffic—always state each denominator's tier.

### 28.2. Compute Fleet Hit Rates from Totals

If Pod A hits 100% across 9,000 requests and Pod B hits 10% across 1,000 requests:

```text
Fleet hits = 9,000 + 100 = 9,100
Fleet requests = 10,000
Fleet hit rate = 91%
```

Never average `(100% + 10%) / 2 = 55%`.

### 28.3. Guard Against High-Cardinality Metric Explosions

Restrict labels to `cache_name`, `tier`, `outcome`, `service`, and `environment`; keep product IDs, query digests, emails, tokens, and unbounded tenant IDs out of metrics.

## 29. Testing and Fault Injection Before Multi-Tier Production Rollout

| Scenario | PASS Criteria |
| --- | --- |
| Repeated Caffeine read for same key | Subsequent HIT skips Redis and origin |
| Redis shared across two pods | Pod B hits L2 after L1 miss |
| L1 eviction on one pod | Other pods not assumed evicted automatically |
| Tenants t1/t2 sharing SKU | Zero cross-tenant bleed |
| Differing locale/currency | Distinct keys and payloads served |
| Hashed public HTTP asset | Valid browser/CDN HIT |
| Private HTTP profile | CDN never stores user-specific response |
| `no-store` billing endpoint | Wire headers prohibit HTTP retention |
| `ETag`/304 revalidation | Empty 304 body; validator tracks variant changes |
| Hot-key authZ DENY | Never leaks cached private data |
| DB rollback | Uncommitted snapshots never served as valid |
| DB commit, Redis PUT fails | Fallback/retry/reconciliation behaves cleanly |
| Duplicate invalidation event | Idempotent; versions never regress |
| Delayed or dropped event | TTL/hard deadlines/reconciliation uphold SLA |
| Loader v41 completes after v42 | Late write blocked where monotonicity required |
| Delayed CDN purge | Stale window bounded and mitigated |
| Expiring L2 item promoted to L1 | Remaining TTL preserves origin deadline |
| Redis connection timeout | ERROR separated from MISS; origin limiter engages |
| 10,000 distinct misses | Origin QPS/concurrency caps hold |
| Single hot-key stampede | Single-flight coalesces within configured scope |
| Redis restart/eviction | Query generations never reset dangerously |
| Caffeine cold start | Heap, Redis, and DB stay within budget |
| Query list cache after UPDATE | Membership, ordering, and counts update properly |
| Rolling-deploy serializer check | Mixed pod versions decode cleanly or fail safely |
| Post-CDN hit telemetry | App denominators distinguished from total client traffic |

### 29.1. Verifying Active Spring Proxies

`@Cacheable` silently no-ops when:

- `@EnableCaching` is missing.
- Beans are instantiated manually via `new` outside Spring.
- Internal calls invoke `this.method()` directly in proxy mode.
- Proxy rules cannot intercept the method signature.
- Multiple `CacheManager` beans resolve ambiguously.

Pull beans from Spring's `ApplicationContext` and assert repository call counts alongside cache keys/names—plain unit calls on the method body prove nothing about proxy interception.

### 29.2. Realistic Distributed Integration Tests

Single-JVM MockMvc/Mockito suites cannot verify:

- Pod A Redis updates triggering Pod B L1 invalidations.
- CDN key and `Vary` behavior at the edge.
- Redis failover semantics.
- Out-of-order stale loader races.
- Autoscaling cold starts.

Run staging integration tests across at least two app instances, a real Redis topology, and staging edge routes using non-sensitive synthetic accounts.

## 30. Phased Rollout and Risk Reduction

Typical rollout plan:

1. **Baseline:** capture origin QPS, app p95/p99, memory, DB load, and correctness errors.
2. **Small keyspace first:** start with public product details or static config dictionaries.
3. **Define TTLs and deadlines:** assign explicit invalidation owners.
4. **Enable telemetry:** track per-tier HIT/MISS/STALE/ERROR separately.
5. **Canary 1–5% pods/traffic:** compare against baseline under matched workloads.
6. **Inject faults:** Redis timeouts, pod restarts, event lag, source mutations.
7. **Security audit:** cross-tenant isolation, private headers, authZ enforcement on hits.
8. **Ramp gradually:** watch heap/GC, Redis traffic, edge HITs, and origin QPS.
9. **Kill switches/bypass flags:** allow safe fallback straight to sources during outages or staleness bugs.
10. **Correctness-safe rollback:** disabling caches alters latency only, never business truth.

Never swap key schemas, serializers, `public` CDN policies, and Redis TTLs globally without a canary; isolate toggles per layer for surgical rollbacks.

### 30.1. Essential Guardrails

- Bounded max entry counts/weights and payload byte limits.
- Origin QPS/concurrency limiters.
- Source-anchored TTLs rather than cache-write-anchored timers.
- Version/generation metadata and conditional puts where needed.
- Never silently swallow cache exceptions.
- Alerts on stale serves and scope/security violations.
- Dedicated cache names per data classification.
- Written purge runbooks for CDN, Redis, and L1.
- Business transactions never treating caches as authoritative truth.

## 31. Common Selection Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| "Caffeine is fast, so it works alone across 20 pods" | Pod B keeps stale data | Add shared Redis or cross-pod invalidation/versioning |
| "Shared Redis always beats the DB" | Optimized SQL beats Redis GET+decode; extra hop | Benchmark end-to-end requests |
| "Enable public CDN on every GET" | Leaks profiles or tokens | Use `public` only for verified shareable payloads |
| "`private` equals `no-store`" | Browsers retain private responses on disk | Specify `no-store` to prohibit HTTP retention |
| "`no-cache` prohibits storage" | Copies still persist on disk awaiting revalidation | Separate revalidation from non-storage |
| "HTTP `no-store` clears Redis" | Redis retains server entries | Manage server cache lifecycles separately |
| "`CompositeCacheManager` handles L1/L2" | No per-key hydration fallback | Implement explicit multi-tier adapter |
| "Cache HITs are always accurate" | Source changed while TTL lingered | Enforce `sourceVersion`/deadlines/invalidations |
| "L1 TTL < L2 TTL guarantees freshness" | L1 clones aging L2 entries, extending total age | Propagate remaining hard TTL |
| "`@Transactional` + `@CachePut` is atomic" | Cache/DB diverge on rollback or crash | Move to post-commit/outbox/reconciliation |
| "Pod A evict syncs every pod" | Other pods stay stale | Add event fan-out, versions, or generations |
| "`@Cacheable` wraps authorization" | HITs skip permission checks | Enforce authZ outside cached reads |
| "Key by SKU alone" | Cross-tenant/tier data leaks | Build canonical scoped keys |
| "Cache every search query" | Massive cardinality, poor hit ratio, memory churn | Optimize queries/indexes + selective admission |
| "Longer TTL is always better" | Stale data and privacy breaches | Match TTL budgets to SLAs and sources |
| "Caffeine `maximumSize` caps heap bytes" | OOM/GC pressure | Use weighers and heap profiling |
| "Redis timeout equals MISS" | Retry storms masking outages | Classify ERROR separately with limiters |
| "Single-flight fixes all overload" | Diverse missing keys still flood origin | Add global origin concurrency limiters |
| "CDN purge clears browser caches" | Clients retain fresh local copies | Use versioned URLs or short revalidation |
| "Overall hit ratio tells the whole story" | Obscures useless or failing layers | Measure per-tier stats and correctness |
| "Caches excuse missing DB indexes" | Cold misses overwhelm the DB | Keep uncached MISS queries fast |
| "Zero 500s means caching works" | Silent stale leaks still return HTTP 200 | Automate semantic correctness and security tests |

## 32. Scenario Decision Checklist

Answer every question before enabling caching:

1. **What is cached?** Read DTO, HTTP representation, query page, or side-effecting command?
2. **Where is truth?** Primary DB, event-sourced view, external API, or search index?
3. **Who may read it?** Anonymous, tenant, role, individual user; can authZ ever be skipped?
4. **Does the key cover full identity?** Tenant, locale, currency, visibility, filter/sort/page, schema?
5. **What is real reuse?** Skewed hot keys or high-cardinality one-offs?
6. **What is the freshness SLA?** 0s, 5s, 30s, 5m? Hard deadline?
7. **Is invalidation required?** Durable, idempotent, carrying before/after states?
8. **Are `sourceVersion`/generations needed?** Are write-read races intolerable?
9. **Fleet topology?** How do local vs. shared caches affect RAM and consistency?
10. **Does HTTP caching fit?** Public/shareable? `Cache-Control`/`Vary`/`ETag`/security verified?
11. **Does server caching fit?** Caffeine/Redis/per-entry TTL/serialization validated?
12. **Does every tier pay for itself?** Drop layers delivering negligible gain.
13. **Capacity budget?** Heap, Redis RAM, payload sizes, CDN egress?
14. **Failure plan?** Redis down, stale CDN, slow DB, pod restarts?
15. **Origin guards?** Concurrency limits, per-key single-flight, rate caps?
16. **Observability?** Per-tier L1/L2/CDN HIT/MISS/ERROR/STALE, origin QPS, p95/p99?
17. **Security verification?** Cross-account, cross-tenant, revocation, logout tests?
18. **Rollout/rollback?** Can caching turn off cleanly without breaking business correctness?

Only add caching when **both performance and correctness** answers hold up under scrutiny.

## 33. Comprehensive Case-Study Exercise

A company runs **16 Spring Boot pods** backed by PostgreSQL, a Redis cluster for lookups, and local Caffeine in one service. Public APIs sit behind a CDN; authenticated APIs pass through a gateway.

Workloads:

```text
A. Content-hashed JS/CSS assets rebuilt each release.
B. Public catalog serving 20,000 QPS, prices updating every few minutes.
C. Multi-pod tenant-scoped product details read heavily for hot SKUs.
D. /me/billing serving private payment records.
E. /me/profile containing low-sensitivity fields, stale <=30s permitted per policy.
F. /checkout/confirm verifying prices/stock and recording orders.
G. Multi-filter cursor search where 90% of keys are queried only once.
H. 2,000-key config dictionary updated daily.
I. Heavy top-sellers report taking 800 ms, read identically by many users.
J. Fleet-wide quota counter requiring concurrent atomic updates across 16 pods.
```

Observed defects:

- Pod A updates prices and Redis v42, while Pod B keeps serving Caffeine v41.
- CDN caches profiles because the origin sent `public, max-age=600`.
- Search IDs from r18 hydrate with entity v43, yielding mismatched filters/sorts.
- A Redis timeout triggers all 16 pods to hit PostgreSQL simultaneously.
- A slow loader writes v41 after v42 was already published.
- Increasing `maximumSize` degrades JVM heap/GC p99.
- A single dashboard metric "cache hit rate 91%" hides whether CDN, L1, or L2 hits.

### 33.1. Questions

1. For A, which HTTP cache policy fits best, and why do hashed URLs enable long TTLs?
2. For B, choose CDN, Redis, Caffeine, or a combination—which correctness controls are mandatory?
3. For C, why can local Caffeine alone prove insufficient?
4. For D, what `Cache-Control` directive applies, and why is `private` risky?
5. For E, when is `private, max-age=30` acceptable, and what logout/permission checks apply?
6. For F, can a cache HIT replace live authoritative checks and database transactions?
7. For G, why is full search-result caching uneconomical, and what should come first?
8. For H, what edge does Caffeine offer over Redis for pod-local hot configs?
9. For I, weigh pre-aggregation/materialized views vs. Redis caching—what should you measure?
10. For J, why is ordinary `@Cacheable` unsuitable for atomic shared quota counters?
11. Why did updating Redis to v42 leave Pod B's Caffeine v41 intact?
12. If an L2 snapshot has 20s remaining hard TTL, may L1 cache it for 2 minutes?
13. When an item exits a filter predicate, why does refreshing the entity cache fail to fix the query page?
14. In the v41/v42 race, how should versioning, fencing, and conditional writes operate?
15. Does `CompositeCacheManager` orchestrate L1->L2->DB automatically?
16. On Redis timeouts, how do you separate MISS from ERROR and protect the origin?
17. How far does `@Cacheable(sync=true)` reach across 16 pods?
18. Why does `Cache-Control: no-store` not purge Redis or Caffeine?
19. Why can placing `@Cacheable` over profile authorization checks cause leaks?
20. Across 16 pods holding 50 MiB of payload each in L1, what is the fleet payload total before JVM overhead?
21. With L1 hit=80% and L2 conditional hit=75% **on L1 misses**, what percentage of requests avoid the origin?
22. List at least 10 metrics verifying both performance and correctness across tiers.
23. Propose six essential integration and fault-injection tests.
24. Outline a safe rollout plan adding CDN + Redis L2 for workload B.
25. If tuned SQL takes 3 ms while Redis `GET` + decode takes 5 ms, how do you decide?
26. When a transaction demands a linearizable read, which normal cache layer qualifies as authority without special protocols?

### 33.2. Reference Hints

1. Public browser/CDN caching with long TTLs and `immutable` since content-hashed URLs never mutate; manage HTML entry points separately.
2. Combine CDN + Redis L2 (plus Caffeine L1 only if it demonstrably trims load); require canonical keys/`ETag`/`Vary`, tenant scope, remaining hard deadlines, post-commit invalidation, and stale testing.
3. Pods hold separate local maps with zero cross-pod propagation; use shared Redis, events, or versioning when SLAs demand consistency.
4. `Cache-Control: no-store` prevents HTTP storage; maintain auth checks and server-side storage hygiene.
5. Valid only when browser storage and ≤30s staleness are explicitly approved (`private` bars CDNs), verified with logout/revocation/cross-account tests; keep sensitive fields under `no-store`.
6. No. Commands must execute, verify authoritative sources, and commit transactions; browse caches hold no authority.
7. 90% one-off queries produce low hits alongside high write churn; tune SQL/indexes, pagination/canonicalization, and selective hot-query admission.
8. Fast zero-network lookups, simple setup—provided heap budgets and pod invalidations exist on config publishes.
9. Evaluate versioned pre-aggregation backed by Redis caching; measure QPS, CPU, freshness, update cost, and p99.
10. Counters require atomic shared state updates and consistency protocols; `@Cacheable` skips mutations and violates invariants.
11. Pod B reads local Caffeine independently of Redis mutations; propagate L1 invalidations, versions, or tight TTLs.
12. No. Cap L1 TTL ≤20s and validate deadlines at read time.
13. Query membership, ordering, counts, and facets carry independent revisions unaffected by entity refreshes alone.
14. Enforce conditional puts checking `sourceVersion`/generations, backed by external watermarks when entries may be evicted.
15. No. `CompositeCacheManager` routes by cache name and never implements multi-tier fallback.
16. Treat ERROR distinctly from MISS; apply circuit breakers, capped retries, origin rate/concurrency limiters, and SLA-compliant degradation.
17. Coalesces duplicate same-key loads within one JVM/provider, never across 16 pods or distinct keys.
18. HTTP directives govern clients/proxies rather than server cache stores.
19. Cache HITs skip method execution including auth checks; enforce authorization outside scoped cache readers.
20. `16 × 50 MiB = 800 MiB` of fleet payload before JVM headers and GC overhead.
21. `0.8 + (1 - 0.8) × 0.75 = 0.95` (95% origin avoidance under the simplified model).
22. CDN hit/miss/bypass/304/bytes; L1 hit/miss/evictions; L2 hit/miss/errors/p99; origin QPS/latency; API p95/p99; heap/GC; stale/version regressions; invalidation lag; auth leak checks; key cardinality.
23. Cross-tenant isolation; hot-cache authZ DENY; L2->L1 remaining TTL; multi-pod invalidation; Redis timeout/origin cap; stale loader races; CDN public/private headers.
24. Pick verifiable public shareable paths, audit keys/`Vary`/security, capture baseline, canary rollouts, prepare purge runbooks, enforce versions/TTLs, verify telemetry and faults, ramp steadily.
25. Redis can trail a fast DB query; benchmark end-to-end and evaluate dropping Redis there or keeping only hot Caffeine lookups.
26. No conventional cache layer supplies linearizable authority by default; read the authoritative source/transaction directly unless a dedicated consensus-backed protocol is built.

## Key Takeaways

**Choosing the right cache means choosing the right sharing boundary and data contract—not guessing based on technology hype.** **Caffeine** excels for JVM-local hot reads under strict heap/GC limits; **Redis** fits hot data shared across pods while adding network hops, memory, outage modes, and invalidation complexity; **HTTP browser/CDN** accelerates public or policy-approved browser representations via well-designed `Cache-Control`/`ETag`/`Vary`. **Combining tiers** pays off only when every added tier tackles a distinct bottleneck alongside disciplined key, TTL, version, invalidation, and fallback protocols. Never mistake `CompositeCacheManager` for a built-in L1->L2 engine, never reset source deadlines when promoting entries across tiers, never equate Redis `PUT` or `@CachePut` with database commits, and never allow cache HITs to bypass mandatory authorization or side effects. Evaluate designs on **correctness and privacy first**, then verify **origin QPS, p95/p99 latency, heap/GC, per-tier hits, invalidation lag, and operational cost**. A simpler, measurable setup meeting SLAs reliably outperforms an elaborate multi-tier cache whose correctness cannot be proven.
