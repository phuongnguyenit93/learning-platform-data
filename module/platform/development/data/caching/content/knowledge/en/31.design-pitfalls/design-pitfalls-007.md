# Caching Transient Errors Too Long via Negative Caching

> **Chapter:** Design Pitfalls  
> **Module:** DATA_CACHING  
> **Topic:** Caching Transient Errors Too Long via Negative Caching

Caching helps reduce latency and data-source load, yet every entry must preserve proper semantics, freshness, and capacity bounds. This lesson examines the design pitfall where an application turns a transient failure into a negative result, caches it for too long, and keeps returning errors even after the source has recovered.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a justified `NOT_FOUND` from timeouts, `503`, connection pool exhaustion, and an `OPEN` circuit breaker.
2. Explain why caching transient errors under a long TTL prolongs an outage after source recovery.
3. Classify positive results, confirmed negatives, transient failures, authorization denials, rate limits, and unknowns.
4. Choose negative TTLs aligned with semantics and freshness contracts.
5. Combine retry/backoff, jitter, single-flight, circuit breakers, and source budgets.
6. Handle `null`, `Optional.empty`, `404`, `429`, `5xx`, and exceptions cleanly in Spring Cache.
7. Design key scopes that avoid mixing outcomes across tenants, users, or locales.
8. Prevent stale `NOT_FOUND` entries from being written after an entity has already been created.
9. Measure negative hits, transient failures, stale negatives, and source fallbacks.
10. Test outage recovery, concurrent requests, and invalidation.

## 1. What Is Negative Caching?

Negative caching stores the fact that a lookup returned no object or produced a negative outcome. For example:

- Product ID `p17` does not exist at query time.
- A username does not exist in the directory.
- A DNS resolver returns `NXDOMAIN` for a domain.
- The source confirms a resource was deleted.
- A valid query matches zero records.

It helps when the exact same nonexistent key is queried repeatedly. If every request hit the database, a client could drive heavy load simply by requesting a missing ID over and over.

```text
GET product:p17
  -> DB: NOT_FOUND
  -> cache negative result for 20 seconds

GET product:p17 (within 20s)
  -> negative cache HIT
  -> return 404 without DB query
```

However, **not every failed lookup proves the object does not exist**. A DB timeout, Redis error, dependency returning `503`, or an `OPEN` circuit breaker all mean the application could not determine the answer.

## 2. "No Result" Differs From "Could Not Determine Result"

| Outcome | Meaning | Safe to Negative-Cache? |
| --- | --- | --- |
| `CONFIRMED_NOT_FOUND` | Authoritative source confirms resource does not exist | Yes, with appropriate TTL and scope |
| `CONFIRMED_DELETED` | Source confirms resource was deleted | Possibly; must handle recreate/tombstones |
| `EMPTY_RESULT` | Valid query has zero matches | Possibly, with complete query identity |
| `DB_TIMEOUT` | No response received before deadline | No |
| `DB_CONNECTION_ERROR` | Could not connect to source | No |
| `HTTP_503` | Dependency temporarily unavailable | No |
| `HTTP_429` | Rate-limited | Never cache as `NOT_FOUND` |
| `CIRCUIT_OPEN` | Client blocked call to dependency | No |
| `AUTHZ_DENIED` | Caller lacks permission | Only via dedicated policy, tight key scope, and strict TTL |
| `UNKNOWN` | Insufficient evidence to conclude | No |

**`NOT_FOUND` is a business outcome; timeout is an operational state.** Collapsing both into `null`/`false`/empty strips out the signal needed for retries, alerts, and recovery.

## 3. Failure Mode: Transient Errors Turned Into NOT_FOUND

A common anti-pattern:

```java
public Product findProduct(String id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (DataAccessException ex) {
        log.warn("lookup failed", ex);
        return null; // Wrong: timeout turned into "does not exist"
    }
}
```

Then the method is cached:

```java
@Cacheable(cacheNames = "products", key = "#id")
public Product findProduct(String id) {
    return service.findProduct(id);
}
```

Depending on the provider and null-value settings, `null` gets stored. Then:

1. The DB briefly loses connectivity.
2. The method catches the exception and returns `null`.
3. The cache writes a negative entry.
4. The DB recovers.
5. Subsequent requests keep hitting `null` until TTL expires.
6. Users continue receiving `404` even though the product exists.

If the DB blipped for 20 seconds while the negative TTL is 30 minutes, the application extends the outage to nearly 30 minutes.

**Never use `null` to represent both `NOT_FOUND` and source failures.** Propagate exceptions or return a discriminated result type.

## 4. Why Overly Long Negative TTLs Are Dangerous

Long negative-cache TTLs cause:

- **Recovery lag:** source recovers yet users still receive old negative results.
- **Create-after-miss:** entity is created yet cache keeps returning `NOT_FOUND`.
- **Replica lag:** read replica lacks the row yet; cache holds the stale absence.
- **Permission drift:** stale denials remain active after access is granted.
- **DNS recovery delay:** newly created/edited domain stays masked by cached `NXDOMAIN`.
- **Stale search results:** index updates while cache preserves empty results.
- **Operational masking:** DB is healthy again while negative-hit ratio hides prior failures.
- **Retry burst at expiry:** many negative entries expire together, slamming the source at once.

Negative caching cuts lookups in steady state, yet long TTLs make the system slow to reflect real changes.

## 5. Timeline: Brief DB Failure, Prolonged 404

Suppose the DB times out for 45 seconds, the app turns timeouts into `null` and caches `null` for 15 minutes, even though product `p17` actually exists.

```text
10:00:00  DB begins timing out.
10:00:02  GET p17 -> timeout -> null -> negative cache.
10:00:45  DB recovers.
10:01:00  GET p17 -> negative cache HIT -> 404.
10:05:00  GET p17 -> negative cache HIT -> 404.
10:14:59  GET p17 -> negative cache HIT -> 404.
10:15:02  Negative TTL expires.
10:15:03  GET p17 -> DB -> 200.
```

Users suffer nearly 15 minutes of errors from a 45-second source glitch. If a hot key sees 1,000 requests/s, the bad negative entry serves fast 404s, making latency dashboards look green while correctness is broken.

## 6. Never Cache Transient Errors as Business Outcomes

Design rules:

- Cache **confirmed absence** only when the source is authoritative.
- Cache **successful values** per freshness/TTL policies.
- Never cache **transport/dependency failures** as `NOT_FOUND`.
- Never cache timeouts, `429`, `5xx`, or circuit-open states under a resource's negative TTL.
- Never convert exceptions into `null` merely to avoid displaying errors.
- To shed retries while a dependency is down, use circuit breakers, backoff, coalescing, and conditional bounded stale fallbacks.

You can maintain a dedicated suppression state to pause retries toward a failing dependency, e.g., an `OPEN` breaker for 5 seconds. That is a **failure-suppression/backoff state**, not a cache claiming "the resource does not exist." It requires separate semantics, metrics, and TTLs—and must never return `404` simply because the breaker is `OPEN`.

## 7. Negative Caching and Read Replica Lag

A `NOT_FOUND` from a read replica is not automatically an authoritative absence. Example:

```text
t0: Product p17 committed on primary.
t1: API reads replica before replication catches up.
t2: Replica returns no row.
t3: Application caches NOT_FOUND for 5 minutes.
t4: Replica catches up.
t5: Cache still returns NOT_FOUND.
```

This turns **replication lag** into prolonged false absence.

Options:

- Read from primary for read-after-write or critical lookups.
- Verify the replica's applied LSN/revision before treating absence as authoritative.
- Tag negative results with an appropriate source epoch/revision.
- Use short negative TTLs plus invalidation on durable `CREATE` events.
- When the source cannot guarantee freshness, return a retryable/temporarily unavailable error instead of `NOT_FOUND`.
- Never treat SQL query success alone as proof; account for replica consistency.

**`NOT_FOUND` is valid only when the queried source has authority for that question.**

## 8. HTTP Status Codes and Cache Semantics

Not every HTTP error status belongs in an application negative cache:

- `404` can mean absence, or a wrong route/version/authz mapping.
- `410 Gone` means the resource was removed; if restoration is possible, invalidation is still needed.
- `429 Too Many Requests` is throttling, not absence; honor `Retry-After`.
- `500/502/503/504` are server/gateway/dependency failures; never convert them to `NOT_FOUND`.
- `401/403` tie to identity/authorization and risk cross-principal leaks if cached carelessly.
- `204 No Content` can be a valid empty-body success, distinct from `NOT_FOUND`.

When using HTTP caches/CDNs, set explicit `Cache-Control` headers per response type instead of relying on heuristic caching for errors. Verify how your provider caches statuses, key variants, `Vary`, ETag, and purge behavior. **Application negative caches and shared HTTP caches are separate tiers**: fixing Redis does not automatically purge a CDN-cached `404`.

## 9. Spring Cache: Null and Exception Traps

`@Cacheable` caches return values per the underlying `Cache` implementation; null support varies by provider and configuration. Some backends cannot store raw nulls, so Spring uses a sentinel when null caching is enabled.

Dangerous example:

```java
@Cacheable(cacheNames = "products", key = "#id")
public Product find(String id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (DataAccessException ex) {
        return null; // Exception turned into null and potentially cached
    }
}
```

A slightly clearer distinction:

```java
@Cacheable(
    cacheNames = "products",
    key = "#id",
    unless = "#result == null"
)
public Product find(String id) {
    return repository.findById(id).orElse(null);
}
```

`unless` skips caching `null` here, yet **does not build an intentional negative cache** nor classify failures. If the method still catches timeouts and returns `null`, callers still get false `404`s even without caching `null`.

### Cleaner Design

- Repository returns `Optional<Product>` strictly for confirmed absence; source exceptions propagate.
- Service maps outcomes to HTTP `404` vs. `503` explicitly.
- To negative-cache intentionally, use a dedicated region/entry with its own TTL and `NotFound` marker.
- Configure TTLs per cache name/provider or custom cache resolver.
- Check `CacheErrorHandler`: Redis cache errors must never turn into `NOT_FOUND`.
- Test the real Spring proxy and cache provider, not just unit-testing the plain method.

## 10. Distinguish `Optional.empty` From Source Failures

`Optional.empty()` represents "no value." It has nowhere to store reasons like timeout or `503`. If a repository catches exceptions and returns `Optional.empty()`, callers lose the distinction from real absence.

```java
public Optional<Product> findById(String id) {
    try {
        return dao.findById(id);
    } catch (DataAccessException ex) {
        return Optional.empty(); // Wrong semantics
    }
}
```

Propagate exceptions or return a discriminated result type. **Never swallow operational failures into `Optional.empty` merely to tidy up caller signatures.**

## 11. Dedicated Negative TTLs for Caffeine and Redis

Caffeine L1 and Redis L2 manage expiry independently:

- Caffeine supports `expireAfterWrite`, `expireAfterAccess`, or custom per-entry `Expiry`.
- Redis uses per-key TTL/PTTL or cache-manager/provider configs.
- Spring's Cache abstraction defines no single portable TTL across all providers.
- Null-value markers and explicit negative markers may serialize differently.
- L1 can outlive L2 if TTLs are misaligned.
- An L1 negative HIT can mask delayed invalidations from Redis.

Define a **negative TTL contract** per region, configure each provider explicitly, and test end-to-end. Never assume annotation or YAML TTLs apply uniformly across every tier.

## 12. Discriminate Outcomes Using Explicit Types

Java example:

```java
public sealed interface LookupResult
        permits Found, NotFound, TemporarilyUnavailable {}

public record Found(Product product) implements LookupResult {}

public record NotFound(String reasonCode) implements LookupResult {}

public record TemporarilyUnavailable(
    String dependency,
    String reasonCode,
    Duration retryAfter
) implements LookupResult {}
```

Repositories/services construct `NotFound` strictly when the source confirms absence. Timeouts stay `TemporarilyUnavailable` or typed exceptions.

Callers handle outcomes explicitly:

```java
if (result instanceof Found found) {
    return ResponseEntity.ok(found.product());
}
if (result instanceof NotFound) {
    return ResponseEntity.notFound().build();
}
if (result instanceof TemporarilyUnavailable) {
    return ResponseEntity.status(503).build();
}
throw new IllegalStateException("Unhandled lookup outcome");
```

Uses Java 17 sealed interfaces/records (ensure compiler/runtime match); older codebases can use a class hierarchy or enum + payload. The key rule is **never making outcomes ambiguous**.

## 13. Explicit Representation for Negative Results

When the source confirms nonexistence, store a dedicated envelope:

```java
public record NegativeEntry(
    String outcome,
    String sourceRevision,
    Instant confirmedAt,
    Instant validUntil
) {}
```

Example:

```json
{
  "outcome": "NOT_FOUND",
  "sourceRevision": "catalog-epoch-81",
  "confirmedAt": "2026-12-05T04:00:00Z",
  "validUntil": "2026-12-05T04:00:20Z"
}
```

Readers must verify outcome, region/key/tenant/entity, hard expiry, generation/source revision, and business rules. Cache metadata never replaces source-of-truth authority or authorization checks.

## 14. Operational Taxonomy for Lookups

An application can standardize outcomes:

```text
POSITIVE_HIT
NEGATIVE_HIT_CONFIRMED
CACHE_MISS
CACHE_ENTRY_EXPIRED
SOURCE_NOT_FOUND_CONFIRMED
SOURCE_TIMEOUT
SOURCE_UNAVAILABLE
SOURCE_RATE_LIMITED
CIRCUIT_OPEN
SOURCE_RESPONSE_INVALID
AUTHZ_DENIED
AUTHZ_UNKNOWN
STALE_REJECTED
FALLBACK_DENIED_BY_BUDGET
```

| Outcome | Cache Write | Handling |
| --- | --- | --- |
| `SOURCE_NOT_FOUND_CONFIRMED` | Optional negative TTL | `404`/empty per contract |
| `SOURCE_TIMEOUT` | Never write negative | Budgeted retry or `503` |
| `SOURCE_UNAVAILABLE` | Never write negative | Breaker/backoff |
| `SOURCE_RATE_LIMITED` | Never write `NOT_FOUND` | Honor `Retry-After` |
| `CIRCUIT_OPEN` | Never write `NOT_FOUND` | Fail-fast / safe fallback |
| `SOURCE_RESPONSE_INVALID` | Do not write | Alert / repair / `5xx` |
| `AUTHZ_DENIED` | Dedicated policy cache | Do not leak existence |
| `AUTHZ_UNKNOWN` | Never blindly cache ALLOW/DENY | Fail closed as required |
| `STALE_REJECTED` | Never serve old value | Reload if budget allows |

Exact enum/metric names may vary, yet semantics must stay consistent. Never represent this entire table with a single `null`.

## 15. Negative Cache TTL Must Fit the Data Type

| Lookup Type | Example | Suggested Policy |
| --- | --- | --- |
| Public immutable ID | IDs that cannot be created retroactively | Longer TTL acceptable |
| Product / catalog | Can be created or published anytime | Short TTL, invalidate on CREATE |
| Username / directory | Accounts can be provisioned | Short-to-medium TTL, strict scope |
| Empty search result | Query/index changes over time | Short TTL, bound to index generation |
| DNS NXDOMAIN | Domain may be registered/updated | Follow authoritative negative TTL |
| Permission denial | Access grants can change | Strict freshness/revocation contract |
| Rate limit | `Retry-After` varies | Never cache as resource absence |
| Dependency unavailable | DB/Redis/HTTP outage | Dedicated breaker/backoff |
| Validation error | Malformed request | May cache metadata if fully keyed, never as resource absence |

TTL reflects **how fast truth can change** and staleness tolerance. A "missing" resource can be created seconds later; a 1-hour negative TTL can break contracts even when the source is healthy.

## 16. Derive TTL From the Freshness Contract

Ask:

- When can the source change?
- Is `CREATE`/`RESTORE` invalidation reliable?
- Do post-create requests demand read-your-writes?
- What is the worst-case replica lag?
- How soon must a negative entry expire even if an invalidation event is lost?
- How many extra seconds of false absence can users tolerate?
- Can the source handle the miss rate when negative TTL is short?

If contracts require new resources to appear within 10 seconds, negative TTL cannot be 10 minutes unless backed by verified, durable, synchronous invalidation.

### Hard Maximum Age

Even with sliding expiration or refresh-on-access, negative entries need a **hard maximum age**. Never let repeated reads keep extending a stale absence forever.

```text
soft refresh after: 5 seconds
hard expiry:        20 seconds
maximum negative age: 20 seconds from confirmation
```

Figures are illustrative, not defaults.

## 17. Short TTL Does Not Replace Invalidation

A 10-second negative TTL shrinks recovery lag, yet requests right after `CREATE` can still get `404` for up to 10 seconds without invalidation.

On `CREATE`/`RESTORE`:

1. Source commit succeeds.
2. Publish a durable invalidation event.
3. Delete negative keys/variants accurately.
4. Bump entity revision/generation if applicable.
5. Ensure Caffeine L1 and Redis L2 apply the event, or have read paths reject stale generations.
6. If CDN caches `404`, purge/revalidate HTTP representations per policy.
7. Probe read-after-create using the new source revision.

**TTL is a safety net; event invalidation is the fast update path.** Test both, since events can arrive late or get dropped.

## 18. Negative Cache Keys Must Carry Full Context

A negative result is valid only for the exact query that produced it. Dropping an important key dimension applies that absence to unrelated requests.

Overly broad key example:

```text
not-found:product:p17
```

Suppose the source query depends on tenant, locale, and catalog generation. Tenant A lacking `p17` does not prove Tenant B lacks `p17`.

A proper logical key:

```text
cache:negative:catalog:tenant=t42:locale=vi:product=p17:generation=81
```

Check:

- Tenant/organization scope.
- Resource type and ID.
- Locale, currency, API version, or query filters when they affect output.
- Authorization subject/scope when output genuinely varies by caller.
- Source/index generation.
- Environment and service namespace.
- Canonicalization, escaping, and collision prevention.

Never put raw emails, tokens, or PII into keys unnecessarily; use opaque IDs and consistent codecs. **An under-scoped negative key can leak existence or hide valid resources.**

## 19. Never Conflate Authorization Denial With NOT_FOUND Caching

An API might intentionally return `404` instead of `403` to avoid disclosing resource existence. That does not mean every `404` is a long-cacheable `NOT_FOUND`.

Example:

- User A lacks access to `p17`.
- User B has access to `p17`.
- A shared key containing only product ID caches `404` from A.
- User B gets a negative HIT despite being authorized.

Or caching denials without principal/role revisions leaves a user blocked long after permissions are granted.

Proper design:

1. Separate existence lookups from authorization decisions where business/security models allow.
2. Always evaluate live authorization before returning private cached projections.
3. If caching policy decisions, scope keys by principal/role/policy generation per contract.
4. Match denial TTLs to grant/revocation latency bounds.
5. Invalidate or switch generations whenever policies change.
6. When authorization dependencies return `UNKNOWN`, never convert them into `NOT_FOUND` or stale `ALLOW`.
7. Test cross-user, cross-tenant, and permission grant/revoke flows.

**Caching access denials is a policy-caching problem**, not a reuse case for entity negative caches.

## 20. TTL Jitter and Retry Backoff Are Different Mechanisms

TTL jitter spreads expiration times across entries to avoid avalanches. Retry backoff paces retries after dependency failures. Neither replaces the other.

For a 20-second base negative TTL with ±20% jitter:

```text
effective TTL = base TTL * random(0.8, 1.2)
range = 16..24 seconds
```

Jitter prevents negative entries from expiring in lockstep. Still, **jitter must never push past hard freshness bounds**. If the contract caps age at 20 seconds, effective TTL must stay ≤ 20 seconds.

Retries after `503` can use exponential backoff + jitter:

```text
retry delay = min(cap, base * 2^attempt) + bounded jitter
```

Never write a `503` response into negative product cache just to "wait out a retry delay." Retry schedules govern dependency coordination, not resource absence truth.

## 21. Long Negative TTLs Mask Failures and Trigger Expiry Bursts

Suppose 100,000 invalid IDs are queried during a DB timeout. If all get negative-cached for 30 minutes:

- For 30 minutes, source QPS dashboards look calm and APIs return fast 404s.
- The DB recovers, yet caches never re-check.
- After 30 minutes, huge batches expire simultaneously.
- Clients/bots continue requesting those IDs.
- The DB gets slammed by a burst all at once.

Negative TTL is thus two-edged: it cuts repeated lookups when absence is genuine, yet can **delay recovery detection and synchronize future misses**.

Guards:

- Bounded TTL jitter inside hard limits.
- Bounded source QPS and concurrency.
- Per-key request coalescing.
- Admission control / load shedding.
- Metrics for negative expirations and source retries.
- Never extend negative TTL on read hits.
- Rate-limit abusive random-ID enumeration at the edge/API.

## 22. Single-Flight for Same-Key Lookups

When a negative entry expires, 1,000 concurrent requests for `p17` can stampede the DB. Single-flight/coalescing lets one loader execute while waiters share the result within a bounded wait.

```text
1000 requests for key K
       |
       v
  per-key single-flight
       |
       +--> one authoritative source lookup
       |
       +--> share confirmed result with waiters
```

Check:

- Coalesce on the canonical full key, including tenant/scope.
- Bound waiter timeouts/deadlines without letting them stall the loader forever.
- Propagate loader exceptions as transient failures—never convert them to `NOT_FOUND`.
- Never cache a timeout when a single waiter hits its deadline.
- Cap in-flight key count to prevent memory exhaustion.
- Canceling one waiter must not cancel the loader while other waiters remain.
- Distributed single-flight needs careful coordination; local locks do not protect the whole fleet.

Single-flight curbs duplicate loads per key, yet does not replace a global source budget when many distinct keys miss together.

## 23. Circuit Breakers Must Never Masquerade as Negative Caches

An `OPEN` circuit breaker stops calling a failing dependency after consecutive errors. It provides zero evidence that any resource is absent.

Wrong:

```java
if (redisBreaker.isOpen()) {
    return Optional.empty(); // Misinterpreted as NOT_FOUND
}
```

Better: return an explicit transient outcome or trigger a bounded fallback:

```java
if (redisBreaker.isOpen()) {
    throw new CacheDependencyUnavailableException("redis");
}
```

Then the service can:
- Use Caffeine L1 if valid entries remain.
- Read from the source within budget when Redis is only a cache and DB is healthy.
- Serve bounded stale-if-error if the data class permits.
- Return `503`/controlled failure when no safe path exists.

Breaker `OPEN`/`HALF_OPEN` intervals belong to breaker policy. Never write `NOT_FOUND` entries in place of a breaker. Once the breaker recovers, new requests must be free to retry the dependency under half-open rules.

## 24. Stale-if-Error Fits Only Data Permitted to Be Stale

Some public data can use stale-if-error: when the source temporarily fails, serve an older cached positive value within an approved limit. This is fundamentally different from caching an error as a negative result.

| Data | Stale-if-Error |
| --- | --- |
| Public product description | Acceptable within freshness window |
| Public image metadata | Acceptable if access-neutral |
| Display price | Contract-dependent; never commit checkout with stale prices |
| Inventory / availability | Tightly bounded to prevent overselling |
| Permissions / authorization | Never serve stale `ALLOW` if revocations require immediate effect |
| Private profile | Only while live authorization remains verified |
| Billing / financial state | Follow strict correctness contracts |

Stale fallbacks require source revisions/ages, hard max ages, metrics, and explicit business policies. **Never default to serving stale `NOT_FOUND` or stale `DENY`/`ALLOW` just to hide errors.**

## 25. Negative Caching and HTTP/CDN Error Caching

Both app caches and HTTP caches can retain errors separately:

```text
Client -> CDN -> Spring API -> Redis/Caffeine -> DB
          404 HIT?              NOT_FOUND HIT?
```

If Spring returns `404` with shared-cache headers, the CDN can cache that `404` independently. Once the product is created:

- Invalidate the application negative key.
- Purge/revalidate the CDN URL or surrogate tag.
- Inspect `Cache-Control`, `s-maxage`, `Vary`, ETag, and stale directives.
- Check browser/private `max-age` if clients cache responses.
- Probe edge and origin independently.

Set explicit cache directives on error responses. Neither blindly slap `no-store` on every `404` nor blindly cache all `404`s; endpoint semantics and `CREATE`/`RESTORE` flows decide. Above all, never cache `429`/`503` as absence.

## 26. Redis: Store Negative Markers With Per-Key TTL

A Redis negative entry needs a distinct type/format, explicit TTL, and must never share an ambiguous sentinel with source errors.

Conceptual command:

```text
SET cache:negative:catalog:t42:p17 <encoded-NOT_FOUND> PX 20000
```

Watch out for:

- `PX` takes milliseconds; verify units in client wrappers.
- Never `SET` a negative marker on source timeouts or exceptions.
- Never `PERSIST` negative keys and strip expiration accidentally.
- `PTTL` tracks key expiration metadata, not proof of source freshness.
- Invalidate exact keys/generations on `CREATE`/`RESTORE`.
- Never map deserialization failures to `NOT_FOUND`.
- Use a dedicated key prefix for observability and targeted cleanup.
- Early Redis eviction causes a `MISS`, not fresh absence.
- Cluster/replica lag can delay invalidation visibility.

Redis TTL caps entry residency; it does not guarantee event invalidation or source revision accuracy.

## 27. Caffeine: Local Negative Entries and Cross-Pod Coherence

Caffeine L1 keeps negative markers in local JVM heap. When a product is created:

- Pod A receives the invalidation and clears the marker.
- Pod B misses the event because its consumer was offline.
- Pod B continues returning `NOT_FOUND` until TTL expires.
- Redis L2 is up to date, yet L1 negative entries shadow Redis.

Therefore:

- Use durable events/replay or generation/version guards for L1.
- Keep L1 negative TTL shorter than L2 if required by the freshness contract.
- Never use `expireAfterAccess` to extend absence indefinitely.
- Separate negative HITs from positive HITs in local cache stats.
- Pod restarts wipe L1 and trigger source refills; budget for them.
- Treat invalidation events as applied only once consumers actually process them, not when published.

**L1 is process-local, so deleting on one pod never clears negative caches on every pod.**

## 28. Spring Cache: Dedicated Cache Region for Negative Entries

Some apps mix positive and negative entries inside one cache region, blurring TTLs, serializers, and metrics.

Logical regions can be split:

- `product-positive`: `ProductSummary` payloads with freshness-matched TTL.
- `product-negative`: typed `NOT_FOUND` markers with shorter TTL.
- `product-failure`: not a resource cache; if suppressing retries, keep as an isolated breaker/backoff state and never return `404`.

Verify:

- `CacheResolver` routes to the proper region.
- Negative regions never hold positive DTOs.
- `CacheManager` configures distinct TTLs per region.
- Serializers allowlist only expected schemas/markers.
- `@CacheEvict` after `CREATE` removes negative keys and affected variants.
- `unless`/`condition` never cache `null` produced by exceptions.
- `CacheErrorHandler` separates cache-store errors from source `NOT_FOUND`.

Two physical regions are not always mandatory; one region with typed envelopes and per-entry expiry also works. Pick whichever enforces semantics cleanly.

## 29. Invalidation Race: Stale NOT_FOUND Written After CREATE

A subtle race:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Source DB
    participant W as Create flow
    participant C as Negative cache
    A->>DB: Lookup p17
    Note over DB: Snapshot says NOT_FOUND
    DB-->>A: NOT_FOUND
    W->>DB: INSERT p17, commit rev82
    W->>C: Invalidate negative key
    A->>C: SET NOT_FOUND (late)
    Note over C: Old negative resurrected
```

Even though the `CREATE` flow invalidated the right key, the older loader writes `NOT_FOUND` afterward.

Countermeasures:

- Source revision/generation fencing at publish time.
- Conditional cache `put` allowed only if generation remains current.
- Negative markers carrying source epoch and confirmation timestamp.
- Read paths rejecting negative entries older than the generation floor.
- Transactional outbox so invalidation events are never lost—though outbox alone does not block late writers.
- Single-flight/coordination narrows the race window without replacing fencing.
- Deterministic concurrency tests with latches/barriers instead of `Thread.sleep`.

**`DEL` after create is insufficient if an older lookup can `SET` negative afterward.**

## 30. Handling DELETE and RESTORE vs. CREATE

A negative result can represent a tombstone for a deleted entity. If an entity can be restored under the same ID:

- `DELETE` records an explicit tombstone/revision.
- `RESTORE` advances generation/incarnation.
- Negative entries tied to an old generation never apply to the new incarnation.
- Source revisions must stay monotonic or include an incarnation ID so resets are unmistakable.
- Caffeine, Redis, search indexes, and CDNs invalidate per dependencies.
- If a read replica has not caught up to `RESTORE`, never cache a fresh `NOT_FOUND`.

Never substitute a long negative TTL for a proper tombstone when exact delete/restore semantics are required.

## 31. Metrics: Distinguish Negative HITs From Transient Failures

If dashboards show only cache hits and misses, teams cannot tell whether negative entries are masking source failures.

Logical metrics to capture:

```text
cache_lookup_total{
  service, region, outcome
}

cache_negative_entry_write_total{
  service, region, reason
}

cache_negative_hit_total{
  service, region, reason
}

cache_negative_age_seconds{
  service, region
}

cache_transient_failure_total{
  service, dependency, reason
}

cache_source_fallback_total{
  service, region, reason, outcome
}

cache_negative_stale_rejected_total{
  service, region
}
```

Keep `reason` to a low-cardinality enum like `confirmed_not_found` or `confirmed_deleted`—never exception messages or raw resource IDs.

### Ratios to Watch

- Negative HITs / eligible lookups.
- Confirmed `NOT_FOUND` / source lookups.
- Transient source failures / source attempts.
- Decode failures / cache reads.
- Denied source fallbacks / desired fallbacks.
- Negative entry age distribution.
- Time from source recovery to first successful positive response.
- Time from `CREATE`/`RESTORE` event until negative markers disappear across L1/L2/CDN.

**High negative HITs are not inherently bad** if resources genuinely do not exist. Compare against source confirmations, `CREATE` rates, stale-negative probes, and legitimate traffic.

## 32. SLIs and Alerts: Detect Users Stuck on Stale Negatives

A read-after-create SLI can state:

> After a source commits `CREATE`/`RESTORE`, 99.9% of read requests on representative routes observe the new entity within 5 seconds.

Suggested metrics:

- `entity_create_to_visible_seconds`.
- `negative_hit_after_create_total`.
- `negative_generation_mismatch_total`.
- `source_not_found_confirmed_total`.
- `negative_cache_hit_total`.
- `api_404_after_create_probe_total`.

Do not page purely because negative hit ratio rises; traffic may simply be requesting missing IDs. Meaningful alerts fire when:

- Synthetic probes confirm an entity committed while responses still return `NOT_FOUND`.
- Negative HITs occur past a newer source revision/generation.
- `CREATE`/`RESTORE` event lag breaches freshness SLOs.
- API `404`s climb on valid business routes.
- Source failures are being converted into negative entries.
- Negative TTL/age exceeds hard bounds.

For authorization, use dedicated security/correctness alerts without waiting for availability error budgets to burn.

## 33. Logging and Tracing to Find Root Causes

A helpful trace:

```text
GET /products/p17
  cache.l1.lookup outcome=NEGATIVE_HIT
  cache.l1.entry_age=612s
  cache.l1.source_revision=81
  current_generation=82
  result=STALE_REJECTED
  source.lookup outcome=FOUND revision=82
```

Stick to safe enum/metadata attributes:

- Cache tier, region, outcome, schema version.
- Negative reason code and TTL bucket.
- Source dependency/retry class.
- Source revision/generation mismatch (opaque/low cardinality).
- Request route template and permitted caller cohort.
- Fallback permitted/denied and correlation ID.

Never log raw emails, tokens, full cache values, or PII. Keep product/user IDs and exception messages out of Prometheus labels; restrict them to access-controlled traces/logs with proper retention.

## 34. Unit Tests: Outcome Classification

Unit tests must prove:

1. Source returns `Optional.empty`/confirmed absence → `NotFound`.
2. Source timeout → exception/`TemporarilyUnavailable`.
3. Connection pool exhausted → transient failure, zero negative writes.
4. HTTP `503` → transient failure.
5. HTTP `429` → rate-limited, preserving `Retry-After` if present.
6. Circuit `OPEN` → dependency unavailable.
7. Source returns malformed payload → invalid source response, never `NOT_FOUND`.
8. Authorization denied → dedicated policy outcome.
9. Authorization service unavailable → `AUTHZ_UNKNOWN`/fail-closed per contract.
10. Valid query returning an empty list → empty-result semantics scoped to exact query key.

A test asserting `find()` returns `null` after a timeout **locks the bug in place** rather than verifying correctness.

## 35. Testing Negative TTL With Fake Clocks

Avoid `Thread.sleep(10000)` in unit tests. Use controllable tickers/clocks from the cache provider or an application time abstraction.

Pseudocode example:

```java
FakeClock clock = new FakeClock();
NegativeCache cache = new NegativeCache(clock, Duration.ofSeconds(20));

cache.putConfirmedNotFound(key, sourceRevision);
assertEquals(NOT_FOUND, cache.get(key).outcome());

clock.advance(Duration.ofSeconds(19));
assertTrue(cache.contains(key));

clock.advance(Duration.ofSeconds(2));
assertFalse(cache.contains(key));
```

Also test:

- Read accesses never extend negative age.
- Hard max age holds during refreshes.
- Jitter never pushes past freshness bounds.
- Zero/negative TTLs are rejected or handled explicitly.
- Clock skew never lets entries live indefinitely.
- Exact boundary expiration.
- Early eviction produces `MISS`, never a fresh `NOT_FOUND`.

## 36. Integration Tests for Caffeine, Redis, and Spring Cache

An integration suite should verify:

- Caffeine L1 negative marker TTL and invalidation.
- Redis L2 raw bytes, TTL/PTTL, and serialization.
- Whether the active Spring `CacheManager` caches nulls.
- `@Cacheable` proxy and `unless` behavior.
- `@CacheEvict` after `CREATE`/`RESTORE` clears negative markers.
- Redis timeouts are never converted by `CacheErrorHandler` into `NOT_FOUND`.
- V1 negative markers handled safely by V2 readers.
- Offline Caffeine pods never serve negative entries past hard bounds.
- Evicted Redis keys produce `MISS`, not confirmed absence.
- CDN `404` caching purged/revalidated independently.

Use Testcontainers or isolated Redis test instances in CI; never run integration tests against production or shared Redis.

## 37. Testing Outage Recovery and Concurrent Traffic

Scenario:

```text
1. DB healthy; p17 exists.
2. Inject DB timeout for 30 seconds.
3. Send repeated GET p17 requests.
4. Recover DB.
5. Send GET p17 immediately.
6. Assert success is visible within freshness bound.
7. Assert no negative entry was created from timeout.
8. Assert source QPS stayed within test budget.
```

Variants:

- Redis down while Caffeine L1 still holds a positive hit.
- DB down right when a negative key expires.
- 1,000 concurrent requests for the same absent key.
- `CREATE` occurs while an older `NOT_FOUND` lookup has not yet written to cache.
- `CREATE` event delayed/lost; hard TTL still guarantees recovery bound.
- Read replica lag returns absence while primary holds the row.
- Negative cache key queried from a different tenant.
- Permission granted/revoked while a cached denial exists.

Assert both correctness and operational impact: source QPS, waiters, denied fallbacks, API latency, and error rates.

## 38. Property-Based / Fuzz Tests for Outcomes and Keys

Generate randomized combinations of:

- Tenant, resource ID, locale, query filters.
- Source results: found, absent, timeout, malformed, rate-limited.
- Revision/generation and `CREATE`/`DELETE` timing.
- TTL, jitter, clock skew, and event lag.
- Concurrent writer/reader interleavings.
- Null, missing, and empty responses.
- Redis `nil`, corrupt bytes, unsupported schemas.

Invariants:

1. Transient failures never produce confirmed-negative entries.
2. Negative hits apply strictly to matching canonical keys/scopes.
3. Entries past hard age are always rejected.
4. Newer source generations invalidate older negative generations.
5. Unknown authorization never turns into public/allow or false `NOT_FOUND`.
6. Cache eviction never manufactures a negative result.
7. Failing loaders never overwrite newer positive values.
8. Decode failures never push source fallbacks past the global budget.
9. Read-after-create satisfies the model's freshness bound.
10. Fuzzed inputs never crash/hang decoders or leak sensitive payloads in logs.

## 39. Load Testing: Is Negative Caching Masking an Outage?

Load tests need at least three workloads:

- **True negative-heavy:** most IDs genuinely absent, source healthy.
- **Transient outage:** IDs exist yet source times out / returns `503`.
- **Mixed recovery:** source fails and recovers under continuous traffic.

Measure:

- Source query rate.
- Negative writes/hits and negative age.
- API `404`/`503` ratios.
- Time to recover positive reads.
- DB pool waits and CPU.
- Redis memory and evictions.
- Caffeine hits/misses.
- Single-flight waiters and collapsed loads.
- TTL expiry bursts.
- Denied source fallback counts.

A good design slashes DB traffic on true-negative workloads without turning transient outages into prolonged `404`s.

## 40. Case Study A: DB Timeout Cached as 404

Context:

- Product `p17` exists.
- Primary DB times out for 40 seconds.
- Service catches `DataAccessException` and returns `null`.
- Spring Cache caches `null` for 10 minutes.
- DB recovers quickly, yet Redis retains the negative sentinel.

Impact:

- Users see `404` for nearly 10 minutes.
- API latency stays low, so latency dashboards stay silent.
- DB QPS drops, making source dashboards look calm.
- Incident tickets get misdiagnosed as a product-publishing bug.

Fix:

1. Propagate exceptions instead of converting timeouts to `null`.
2. Classify source outcomes explicitly.
3. Write negative markers only on source-confirmed `NOT_FOUND`.
4. Clean up wrongly written negative entries within the affected scope.
5. Verify `CREATE`/read-after-create and revision guards.
6. Add a regression test ensuring DB timeouts produce zero negative writes.
7. Track source recovery-to-positive latency.

## 41. Case Study B: Still 404 After CREATE Due to a Race

Request A reads a replica and gets `NOT_FOUND`. Request B creates `p17` on primary, commits, and invalidates the negative key. Request A finishes late and writes `NOT_FOUND` into the cache.

A test checking only that the `CREATE` flow invokes `@CacheEvict` passes while the race persists.

Fix:

- Source revision/generation fencing at cache publication.
- Conditional puts validated against the active generation.
- Read paths verifying negative markers against a source revision floor.
- Durable outbox for replaying invalidation events.
- Deterministic concurrency tests using latches/barriers.
- Bounded fallbacks and single-flight when negative markers are rejected.

## 42. Case Study C: Tenant A Causes Tenant B to Receive NOT_FOUND

Current key:

```text
negative:product:p17
```

Tenant A lacks `p17` and writes a negative entry. Tenant B has `p17`, hits the same key, and receives `NOT_FOUND`.

Fix:

- Include tenant scope in canonical keys.
- Derive tenant from authenticated context, never untrusted request bodies alone.
- Test cross-tenant positive/negative coexistence.
- Clean up mis-scoped entries via a bounded plan.
- Avoid leaking resource existence via response timing or debug endpoints.
- Add low-cardinality mismatch/rejected-scope metrics.

**A key omitting tenant is not merely a hit-ratio bug; it is an isolation failure.**

## 43. Case Study D: Permission Denial Kept After Access Was Granted

A cached `403`/`404` tied to a user's old role lingers for 30 minutes. An admin grants new permissions, yet the API keeps denying access.

This is not entity negative caching—it is stale policy decision caching.

Fix:

- Policy generation/version in cache keys/values.
- Invalidation on grant and revoke events.
- TTL matching authorization freshness contracts.
- Live authorization checks on sensitive paths.
- Fail closed when the authz dependency is `UNKNOWN`.
- Synthetic tests for both grants and revokes.
- Never cache user-specific decisions in shared regions lacking principal scope.

## 44. Runbook: Negative Cache Holds Errors After Source Recovery

When users keep getting `NOT_FOUND` despite the entity existing in source:

1. Verify primary source/revision and read replica lag.
2. Identify routes, tenants, key dimensions, and cache tiers involved.
3. Check the actual outcome at write time: confirmed absence vs. timeout/`503`/unknown.
4. Inspect negative TTLs, ages, generations, and writer versions.
5. Check Caffeine L1, Redis L2, and CDN `404`s independently.
6. Stop or disable writers converting transient failures into negatives.
7. Respect source budgets when reloading; never reflexively wipe whole regions.
8. Invalidate exact negative keys/variants or bump generations per plan.
9. Check whether old loaders can re-write negatives post-invalidation.
10. Probe read-after-create and read-after-recovery through the live route.
11. Monitor API `404`/`503`, source QPS, negative hits, and DB headroom.
12. Record audit tickets, add regression tests, and fix outcome semantics.

If permissions or security are implicated, prioritize containment and fail-closed per incident policy; never serve stale `ALLOW` just to cut error rates.

## 45. Runbook: Cleaning Up Wrongly Written Negative Entries

Do not delete all negative entries automatically upon finding a classifier bug. First determine:

- Which writer versions wrote wrong outcomes?
- Start/end timestamps of the bug and max TTL?
- Which regions, tenants, and keys were affected?
- Were positive entries overwritten or lost?
- Are there key scope collisions or authz data in the same region?
- Is the source healthy and authoritative now?
- Are legacy writers still running and writing bad entries?

Procedure:

1. Stop or disable buggy writers via controlled feature/config flags.
2. Scope affected key namespaces and time windows.
3. Estimate counts and hotness using safe metadata.
4. Build a dry-run plan and source QPS impact estimate.
5. Obtain approval per risk/tenant/region.
6. Purge exact negative keys or switch generations per plan.
7. Execute in bounded batches within source budgets.
8. Verify positive reads, API `404`/`503`, DB load, and invalidation propagation.
9. Watch for late writers and lingering L1 entries.
10. Close with audit trails, evidence, and regression tests.

If negative and positive entries cannot be distinguished in a region, **never run wildcard deletes before redesigning scope**. Weigh the impact of losing positive caches and triggering cold-source loads.

## 46. Runbook: While the Source Is Still Failing

If the DB/API dependency has not yet recovered:

1. Never wipe negative caches just to force every request to hammer the failing source.
2. Patch the classifier so transient failures stop creating new negative entries.
3. Keep circuit breakers, backoff, and global source budgets active.
4. Use stale-if-error strictly for positive data allowed to be stale.
5. Fail closed for authorization and security-critical paths.
6. Cap retries and coalesce same-key requests.
7. Return `503`/controlled degraded responses when no authoritative source is reachable.
8. Upon recovery, ramp traffic and pre-warm hot keys within budget.
9. Verify erroneously created negative markers have expired or been cleared.
10. Verify `CREATE`, read-after-recovery, and source revisions.

**Never spin up a new cache layer to serve `404`s just because the DB is down**; that turns a dependency outage into fabricated business state.

## 47. Exercise: Choosing Outcomes and TTLs

A catalog API encounters these ten situations:

1. Product `p17` is absent from primary DB; query used proper tenant and fresh source revision.
2. Product `p18` exists on primary, yet the read replica has not replicated it.
3. Product `p19` lookup times out after 2 seconds.
4. Product `p20` receives HTTP `429` from upstream.
5. User A lacks permission to view `p21`; User B has permission.
6. Product `p22` was just `CREATED`, yet Pod B's Caffeine still holds a negative marker.
7. Redis `GET` returns corrupt bytes when reading a negative marker.
8. Circuit breaker is `OPEN` due to DB timeouts.
9. A valid search query returns empty results at index generation 90.
10. Product `p23` was `DELETED` and then `RESTORED` with the same ID under a new generation.

### Questions

- What is the accurate outcome?
- May it be negative-cached?
- If yes, which dimensions belong in the key?
- What TTL/freshness/invalidation policy is needed?
- Are source fallbacks or security guards required?

## 48. Exercise Answer Key

| # | Outcome | Negative Cache? | Action |
| --- | --- | --- | --- |
| 1 | `CONFIRMED_NOT_FOUND` | Allowed | Short TTL per `CREATE` contract; key tenant/entity/generation |
| 2 | `SOURCE_NOT_FRESH`/`REPLICA_LAG` | No | Read primary or wait for revision floor |
| 3 | `SOURCE_TIMEOUT` | No | Budgeted retry / `503` |
| 4 | `SOURCE_RATE_LIMITED` | No | Honor `Retry-After`, backoff |
| 5 | `AUTHZ_DENIED` per principal | Dedicated policy cache only | Scope principal/policy generation; never shared negative |
| 6 | `NEGATIVE_STALE_REJECTED` | Stop using | L1 invalidation/replay/generation guard |
| 7 | `INVALID_CACHE_PAYLOAD` | No | Reject/quarantine, bounded source fallback |
| 8 | `CIRCUIT_OPEN` | No | Fail-fast or safe fallback |
| 9 | `CONFIRMED_EMPTY_RESULT` | Allowed | Key must include canonical query + index generation |
| 10 | Stale tombstone / `RESTORED` | Reject old generation | New incarnation/generation, invalidate across tiers |

### Rationale

- Case 1 is a confirmed negative; TTL must align with `CREATE` frequency and freshness targets.
- Case 2 is not absence; the replica is simply behind.
- Cases 3–4 are dependency states, not resource absence.
- Case 5 depends on caller; missing principal scope leaks existence or freezes stale denials.
- Case 6 requires real L1 invalidation or read-time generation checks.
- Case 7 proves nothing about absence; decoding failure is a cache payload error.
- Case 8 is breaker state, not a lookup result.
- Case 9 can be cached when query canonicalization and index generation are explicit.
- Case 10 needs incarnation tracking so old tombstones cannot mask restored entities.

## 49. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Catch all exceptions and return `null` | Timeouts become `NOT_FOUND` | Propagate exceptions / discriminated results |
| Cache `null` without distinguishing causes | Source outages linger as `404`s | Typed negative markers |
| One long negative TTL for all regions | Recovery lag | TTL tied to freshness contracts |
| Resource-ID-only key | Cross-tenant/locale collisions | Canonical scoped keys |
| Shared caching of `403`/`404` authz denials | Stale denials or existence leaks | Dedicated policy cache |
| Treating replica `NOT_FOUND` as authoritative | False negatives from lag | Source revision / primary reads |
| Circuit `OPEN` returning `Optional.empty` | Breaker turns into false absence | Dependency failure outcome |
| Caching `429`/`503` as `NOT_FOUND` | Errors held way too long | `Retry-After`/backoff/breakers |
| Sliding TTL extending absence forever | Negative entries never self-heal | Hard maximum age |
| Relying on TTL without invalidating `CREATE` | Read-after-create returns `404` | Durable invalidation |
| `DEL` followed by late loader `SET` negative | Stale negative resurrected | Generation/revision fencing |
| Deleting Redis while skipping Caffeine | Pods keep hitting negative L1 | L1 events/replay/version guards |
| Fixing app negative cache while CDN keeps `404` | Edge still serves errors | HTTP purge/revalidation |
| Deserialization error treated as `NOT_FOUND` | False `404`s, wrong source behavior | Typed decode failures |
| Synchronized negative expirations | Source avalanche | Bounded TTL jitter within hard limit |
| Many concurrent same-key requests on expiry | Duplicate DB loads | Single-flight |
| Many distinct keys missing together | DB overload | Global source budget |
| Treating high negative HIT as always good | Masks recovery failures | Cross-check with source/`CREATE` metrics |
| Using `sleep` in TTL tests | Slow, flaky tests | Fake clocks/tickers |
| Unit tests only, skipping Redis/Spring | Provider semantics differ | Integration / Testcontainers |
| Logging raw keys/values | PII/secrets/cardinality issues | Opaque refs/redaction |

## 50. Negative Cache Design and Operations Checklist

### Semantics

- [ ] `NOT_FOUND` is produced only when confirmed by an authoritative source.
- [ ] Timeouts, `503`, `429`, circuit-open, and decode errors never become `NOT_FOUND`.
- [ ] Positive, negative, empty results, authz denials, and unknowns are cleanly distinguished.
- [ ] `null`/`Optional.empty` never masks exceptions.
- [ ] Negative entries store reason, source revision/generation, and hard expiry.
- [ ] Delete/restore/incarnation semantics are explicitly defined.

### TTL and Invalidation

- [ ] TTL follows data class / freshness contract rather than one global constant.
- [ ] Hard maximum age enforced; reads never extend absence forever.
- [ ] Jitter never exceeds hard freshness bounds.
- [ ] `CREATE`/`RESTORE` invalidates negative keys and variants.
- [ ] Durable event/replay or generation guards cover multi-pod L1s.
- [ ] Replica lag checked before caching absence.
- [ ] Late loaders cannot write stale negatives after `CREATE`.
- [ ] CDN/browser error caching verified independently.
- [ ] Early Redis eviction treated as `MISS`.

### Scope and Security

- [ ] Keys include all necessary tenant, resource, and query dimensions.
- [ ] Authorization denials cached only under dedicated policies.
- [ ] User-specific negative decisions never enter public shared keys.
- [ ] Live authorization still checked on private responses.
- [ ] Unknown authz never becomes allow or false absence.
- [ ] Logs and metrics exclude PII, raw values, and tokens.
- [ ] Key/region cleanups support dry-runs and hard caps.

### Resilience and Observability

- [ ] Source fallbacks enforce QPS and concurrency budgets.
- [ ] Single-flight guards hot keys.
- [ ] Retry/backoff decoupled from negative TTLs.
- [ ] Circuit breaker states never impersonate `NOT_FOUND`.
- [ ] Stale-if-error restricted to permitted positive data.
- [ ] Metrics separate negative HITs/writes from transient failures.
- [ ] Alerts fire on negative hits after `CREATE` and recovery lag.
- [ ] Monitor DB QPS, pool wait, denied fallbacks, and API `404`/`503`.
- [ ] Runbook covers stopping buggy writers and purging exact affected keys.

### Testing

- [ ] Unit tests distinguish absence from exceptions.
- [ ] Fake-clock tests cover TTL, jitter, and hard expiry.
- [ ] Integration tests cover real Redis, Caffeine, and Spring Cache.
- [ ] Tested DB outage followed by recovery.
- [ ] Tested replica lag and read-after-create.
- [ ] Tested tenant isolation and permission grant/revoke.
- [ ] Tested late negative-writer race.
- [ ] Tested CDN `404` propagation.
- [ ] Load tests cover true-negative, transient outage, and recovery phases.
- [ ] Tested source budgets, fallback rejections, and single-flight.
- [ ] Fuzz tests cover malformed cache bytes and key dimensions.
- [ ] Verified telemetry contains zero raw PII or secrets.

## 51. Conclusion

**Negative caching is valid only when the negative outcome reflects a confirmed truth for the exact scope within a bounded lifetime.** When an application turns timeouts, `503`s, `429`s, circuit breakers, or decode errors into `NOT_FOUND` and caches them too long, the cache extends transient glitches into prolonged business failures after the source recovers.

In DATA_CACHING, separate **confirmed absence** from **transient failures**, use typed outcomes, freshness-driven TTLs, hard maximum ages, and invalidation on `CREATE`/`RESTORE`. Keep tenant/authz/query scopes in keys, enforce revision/generation fencing against late negative writers, and shield the source with single-flight, backoff, and global QPS budgets. Monitor negative HITs alongside source recovery and user-visible `404`s, testing both outages and recoveries.

A well-built negative cache cuts wasted queries for genuinely nonexistent resources. It never has license to turn a briefly unresponsive dependency into a declaration that the resource will stay absent for the entire TTL.
