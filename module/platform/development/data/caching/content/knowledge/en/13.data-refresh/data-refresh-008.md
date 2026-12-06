# Keeping Stale Data vs. Dropping the Cache Entry When Refresh Fails

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **refresh failure** from **source data having changed, been deleted, or been invalidated**, deciding accordingly whether to keep the stale copy, drop the cache entry, or return an error.
- Write a *stale-if-error* contract specifying **data type, failure cause, hard deadline, access permissions, and consistency level**.
- Design a read path with **soft TTL**, **hard TTL**, last successful load time, and an independent retry schedule.
- Explain why deleting immediately after a timeout can amplify **cache stampedes**, while keeping stale data forever causes business bugs.
- Apply these decisions with **Caffeine**, **Redis**, and **Spring Cache**, including L1/L2 tiers and multi-instance deployments.
- Prevent a slow or failed refresh from causing **version regression**, resurrecting invalidated keys, or wrongly extending an old copy's lifetime.
- Design fault tests, retry/backoff, and observability over stale ratio, source QPS, tail latency, and memory budgets to validate the policy.

## 1. The Real Question When Refresh Fails

In the **DATA_CACHING** module, caches cut latency and data source load, yet cached copies must be served under contracts for **correctness, freshness, and capacity**. When an entry needs refreshing and the source returns a timeout or HTTP 503, two reactions are common:

1. **Keep the existing copy**, optionally continuing to serve readers for an approved window, and retry refreshing later.
2. **Evict the entry**, forcing subsequent requests to be cache misses that query the source or fail.

Both reactions can be right in different situations. The decision must not hinge solely on `TimeoutException` or `500`, but must first answer:

> **Is the old copy still permitted to be served, for how long, to whom, and for what purpose?**

Suppose a product landing page displays a description loaded 30 seconds ago, and the catalog service times out during refresh. Serving the old description for another 90 seconds may remain helpful. Yet if a user's access rights were revoked or a checkout price requires live verification, serving the old copy violates business rules even if TTL remains.

**Core principle:** failing **to fetch a new value** does not prove **the old value is wrong**; equally, it does not prove **the old value is still safe to use**. Distinguish technical uncertainty from authoritative source or business evidence that invalidates the old copy.

## 2. Four Refresh Outcomes That Must Be Handled Differently

| Source Load Outcome | What Can Be Concluded? | Initial Reaction to Consider |
| --- | --- | --- |
| **Load succeeded, value valid and meets required version** | Fresh eligible data is available | Replace cache conditionally; recompute soft/hard bounds |
| **Transient error:** timeout, 5xx, rate limiting | New data unknown; error does not prove old copy is wrong | Keep stale **if** within limits and permitted; retry with backoff |
| **Authoritative signal that old copy is invalid:** deleted, revoked, validity ended | Old copy is no longer servable per contract | Invalidate/drop old copy; use tombstone or valid replacement state |
| **Untrustworthy new value:** bad schema, version below floor, unready result | New value must not be accepted as a valid update | Do not overwrite cache; decide whether to serve old copy by deadline and policy |

Notably, **HTTP 404 does not always mean "authoritatively deleted."** A lagging read replica may not yet see a newly created record; a proxy may misroute; an unauthorized request may mask existence with 404. Understand the source, API semantics, and reliability before wiping cached data on a 404.

## 3. Soft TTL, Hard TTL, and Last Successful Load Time

A clear policy usually has two bounds:

- **Soft TTL:** past this point, attempt refresh; the old copy may still be read if policy permits.
- **Hard TTL:** past this point, **never serve that copy** per contract; reload fresh data, use another approved fallback, or return an error.

Suppose a product loaded successfully at **09:00:00**:

| Milestone | Timestamp | Meaning |
| --- | --- | --- |
| `loadedAt` | 09:00:00 | Copy successfully loaded |
| `softExpiresAt` | 09:01:00 | Background renewal may begin |
| `hardExpiresAt` | 09:05:00 | Stop serving the 09:00 copy |

```text
09:00                  09:01                         09:05
  |----------------------|-----------------------------|
  | FRESH                | STALE-ELIGIBLE              | HARD-EXPIRED
  | Serve cache          | May serve cache + refresh   | Do not serve old copy
```

Scenario where refreshes fail repeatedly:

| Request Time | Latest Refresh | Status of 09:00 Copy | Behavior If Product Description Allows Stale Until Hard |
| --- | --- | --- | --- |
| 09:00:45 | Not needed yet | Fresh | Return immediately |
| 09:01:20 | Timeout at 09:01:10 | Past soft, before hard | Return old copy; do not refresh unboundedly |
| 09:03:00 | HTTP 503 at 09:02:50 | Still before hard | Return old copy if not invalidated and retry due |
| 09:04:59 | Still failing | Still under hard | May serve valid stale |
| **09:05:00** | Still failing | **Hard-expired** | Stop serving 09:00 copy; read source or handle error |

**Never reset `loadedAt` or `hardExpiresAt` on a failed refresh.** Doing so lets a key survive another 5 minutes after *every* timeout and live forever during an extended source outage.

If refresh **succeeds at 09:02:30**, new marks can be soft 09:03:30 and hard 09:07:30 under a "from last successful load" policy. If the product has `businessValidUntil=09:04:00`, effective validity must still end no later than 09:04:00 even after the fresh load.

### Cache Age Differs from Source Data Freshness

A new `loadedAt` does not imply a snapshot newer than the authoritative source. If refresh reads a replica at `sourceVersion=17` while primary committed v18, the newly loaded value is still stale. TTL measures only **entry age in cache**, not **lag between cache and source commits**. Strict requirements need versions, invalidation, appropriate read sources, or reconciliation.

## 4. Keep vs. Drop Decisions by Business Semantics

### 4.1. Data Allowing Graceful Quality Degradation

Examples: product descriptions, articles, view counts, display statistics. If the source errors temporarily, the old copy has not expired, and readers tolerate slight lag, **keeping stale** is usually sensible:

- Current requests avoid blocking on the source.
- Old data stays useful.
- Prevents synchronized cache miss waves.
- Buys time for the source to recover and background refreshes to succeed.

Still, define **maximum allowed duration**, tenant/locale scope, ownership, and which invalidation signals revoke stale eligibility immediately.

### 4.2. Data Involved in Transactional Decisions

For inventory reservations, checkout prices, available balances, or credit limits, an old copy causes wrong outcomes. Never choose "keep stale to keep the API fast" on **the decision step**. A UI may display cached reference values, while Checkout/Inventory/Ledger must verify and mutate at the authoritative source.

### 4.3. Data Whose Validity or Access Rights Changed

An expired certificate, updated security policy, revoked permission, or deleted record may require **dropping/refusing** cached copies as soon as valid evidence arrives. A long hard TTL never overrides evidence that data was declared invalid.

When a request receives **401/403 under current permission checks**, never serve stale cache to "compensate" for lost user access. If a 401 comes from **service-to-source credentials**, that is a separate infrastructure failure, yet cached data remains servable only if security policy and deadlines allow.

### Policy Decision Matrix

| Read Path | Old Copy on Timeout/5xx | When Source Confirms Deletion/Revocation | Past Hard TTL |
| --- | --- | --- | --- |
| Catalog description | Keep within approved stale window | Invalidate or transition to valid deleted state | Do not serve old stale copy |
| Analytics dashboard | May keep with update timestamp shown | Depends on data contract | Return fallback / unavailable |
| Display price | Only if allowed, labeled indicative | Invalidate; apply new pricing rules | Do not treat stale as current price |
| Checkout price | Never use stale to finalize | Re-verify with Pricing | Reject / wait for source |
| Inventory hold | Never use stale to deduct stock | Transact directly on Inventory | Never reserve using stale data |
| Access decisions | Never bypass permissions via cache | Revoke per security policy | Never serve unauthorized data |

## 5. Why Deleting Cache Immediately on Refresh Timeout Can Cause a Stampede

Suppose a hot key gets 2,000 reads/second and background refresh hits HTTP 503. If the app **deletes the key immediately** on failure, all incoming requests see a miss and flood the already struggling source.

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant A as API
    participant C as Cache
    participant D as Source
    A->>D: Refresh hot key
    D-->>A: Timeout/503
    A->>C: DEL key on refresh error
    R1->>A: GET
    R2->>A: GET
    A->>C: Cache miss
    C-->>A: No entry
    A->>D: Load miss
    A->>D: Load miss
    Note over D: Load surges into failing source
```

Keeping the old copy **within permitted bounds** keeps requests hitting cache while refreshes **coalesce per key** and retry with backoff. This blunts *thundering herds* across short error windows.

Conversely, continuing to serve old copies **past hard TTL** merely to preserve hit ratio trades business correctness for vanity metrics. Once hard TTL expires, use single-flight, source rate limits, circuit breakers, approved fallbacks, or errors—**never quietly stretch stale windows**.

## 6. Distinguishing Stale-While-Revalidate and Stale-If-Error

Two related but distinct policies:

| Policy | When Applied? | Primary Role |
| --- | --- | --- |
| **Stale-while-revalidate (SWR)** | Entry passed soft TTL but still before hard; refresh running | Respond fast to readers while refreshing in background |
| **Stale-if-error (SIE)** | Reload failed and old copy remains eligible | Preserve availability during defined outages |
| **Fail closed** | No eligible copy or policy forbids stale | Refuse old values; error or verify authoritative source |
| **Other fallback** | Source failed, cache invalid | Return business-approved substitute *without pretending it is fresh cache* |

SWR can serve stale **as soon as refresh starts**, before any error occurs. SIE permits serving stale **only upon reload failure**, within its explicitly defined window and rules.

Some systems permit stale-if-error **longer than normal hard TTL**. In that case, define an explicit **error-mode stale ceiling**, obtain business sign-off, and enforce an absolute cutoff. Never state "never serve data older than 5 minutes" while serving 30-minute-old data on errors without updating the contract.

## 7. Entry State Machine During Refresh

```mermaid
stateDiagram-v2
    [*] --> Missing
    Missing --> Fresh: Source load succeeded
    Fresh --> SoftExpired: Past soft TTL
    SoftExpired --> Refreshing: Start background refresh
    Refreshing --> Fresh: Valid new value loaded
    Refreshing --> SoftExpired: Transient error; before hard
    Refreshing --> Invalidated: Authoritative invalidation
    Fresh --> Invalidated: Mandatory invalidation
    SoftExpired --> Invalidated: Mandatory invalidation
    SoftExpired --> HardExpired: Past hard TTL
    Refreshing --> HardExpired: Past hard TTL
    Invalidated --> Missing: Old value no longer servable
    HardExpired --> Missing: Old value no longer servable
    Missing --> Missing: Source error; no valid stale copy
```

**Logical state** and physical storage state can differ. A Redis key may linger briefly before cleanup; Caffeine may evict lazily. Serving logic must **check deadlines and invalidation state**, never relying solely on an object still sitting in RAM.

### Required Metadata

An immutable envelope can contain:

```text
CachedEnvelope<T>:
    value
    sourceVersion             # source-assigned sequence if available
    schemaVersion             # value/key format
    loadedAt
    softExpiresAt
    hardExpiresAt
    businessValidUntil        # if a separate business deadline exists
    generation                # if using generation namespaces

RefreshState (per key, separate from value):
    inFlight
    failedAttempts
    lastFailureReason
    nextRetryAt
```

**Keep `RefreshState` separate from entry expiration**: an error updates `nextRetryAt`, never `loadedAt` or `hardExpiresAt`. If retry state must span multiple instances, give it separate Redis/storage bounds and memory limits.

## 8. Decision Algorithm: Keep, Drop, or Error

This pseudocode illustrates read-path policy boundaries. `mayServeStale` must check data type, permissions, business deadlines, and request context:

```text
get(key, callerContext):
    authorizeCurrentRequest(callerContext, key)
    now = clock.now()
    entry = cache.get(key)

    if entry == null:
        return loadRequiredWithSingleFlight(key, callerContext)

    if entry.isInvalidated or now >= effectiveHardDeadline(entry):
        cache.removeIfStillMatches(key, entry)
        return loadRequiredWithSingleFlight(key, callerContext)

    if now < entry.softExpiresAt:
        return entry.value

    if policy.mayServeStale(key, entry, callerContext):
        if retryBudgetAllows(key, now):
            scheduleOneRefresh(key, expectedGeneration=entry.generation)
        return entry.value

    return loadRequiredWithSingleFlight(key, callerContext)

onRefreshSuccess(key, newValue):
    validateSourceResult(newValue)
    newEntry = envelopeFromSuccessfulLoad(newValue)
    cache.putOnlyIfNotOlderAndGenerationCurrent(key, newEntry)
    resetRetryState(key)

onRefreshTransientFailure(key, cause):
    recordFailureAndBackoff(key, cause)
    # Retain old entry if still valid; never reset hard TTL.

onAuthoritativeInvalidation(key, reason, version):
    recordMinimumValidVersionOrGeneration(key, version)
    cache.invalidateMatchingGeneration(key)
    # Stop serving old copy once invalidation takes effect.
```

This is **design pseudocode**. `removeIfStillMatches` and `putOnlyIfNotOlderAndGenerationCurrent` require atomic conditional operations so a worker holding an old entry never deletes a newer entry or regresses values. Never use non-atomic `GET` then `SET` in Redis and assume races are solved.

### When a Mandatory Load Also Fails

When a key is missing, hard-expired, or invalidated, a mandatory reload can fail. Contract options include:

- **Return a transient error** with appropriate timeouts and retry hints.
- **Return an approved fallback**, such as "data temporarily unavailable," without fabricating source records.
- **Read another authoritative source**, if it genuinely satisfies version/freshness constraints.
- **Fail closed** for access permissions, financial transactions, and inventory.

Never use the mandatory load path to silently "dig up" a cache value already declared invalid.

## 9. Transient Errors: Keep Stale While Retrying with Bounds

A source returning 503 can trigger refreshes across thousands of keys at once. If every request past soft TTL retries immediately, refresh itself causes a **retry storm**.

### Backoff Example

Suppose base delay is 250 ms, doubling up to a 30-second cap:

\[
\operatorname{baseDelay}(n) = \min(30\,000,\;250\times 2^{n-1})\ \text{ms}
\]

To avoid synchronized retries across workers, add random **jitter** using an explicit rule (e.g., full jitter from 0 to delay). These parameters are starting points for tuning, not universal defaults.

| Component | Why Needed |
| --- | --- |
| **Per-key single-flight** | Concurrent requests for the same key do not spawn duplicate refreshes |
| **Instance-wide concurrent refresh cap** | Many keys crossing soft TTL together cannot exhaust threads/connections |
| **Bounded queue** | Background tasks do not accumulate endlessly while source fails |
| **Retry budget** | Caps retry count / total time spent |
| **Exponential backoff + jitter** | Spreads retries and cuts storm load |
| **Timeouts / cancellation** | Hung tasks cannot hold refresh ownership forever |
| **Circuit breaker** | Stops pointless refreshes when the source has a widespread outage |
| **Independent hard deadline** | Repeated errors never keep stale entries alive forever |

If an entry remains inside its valid stale window, skipping a refresh because the queue is full **does not require deleting the entry**. Continue serving valid stale data, record `refresh_skipped_due_to_capacity`, and retry per policy.

## 10. Do Not Overwrite Newer Versions with Slow Refresh Results

Distinct from keep-or-drop on error, a refresh can **succeed at the network layer** yet carry outdated data.

### Typical Timeline

| Time | Refresh Worker R | Writer W |
| --- | --- | --- |
| T1 | Reads `product42` from source, gets v17 | — |
| T2 | Pauses right after reading | Commits update to v18 |
| T3 | — | Invalidates `product42` |
| T4 | R resumes and runs `SET cache = v17` | — |

If R writes unconditionally, v17 is **resurrected after invalidation**. Even if R runs `GET` at T4 and sees an empty key, that does not prove v17 is valid.

```mermaid
sequenceDiagram
    participant R as Refresh R
    participant DB as Database
    participant W as Writer W
    participant C as Cache
    R->>DB: SELECT product42
    DB-->>R: version 17
    Note over R: Pause
    W->>DB: UPDATE + COMMIT version 18
    W->>C: DEL key
    R->>C: SET key = version 17
    Note over C: Stale refill without guards
```

Mitigations:

- Attach **`sourceVersion`** to loaded results and cache envelopes.
- Maintain a **minimum valid version / tombstone** or **namespace generation** from invalidation events, not just comparisons against the current entry.
- Perform **atomic CAS/version-checked writes** scoped properly by tenant and key.
- When reading from lagging replicas, enforce minimum version or fall back to an authoritative source.
- For decisions disallowing stale data, read/verify directly at the source rather than relying on cache retries for consistency.

A Redis lease preventing duplicate refreshes can expire while a worker pauses; the old worker can still run `SET`. Lock TTL **never stops a stale writer**. You need version/generation/fencing at the write destination.

## 11. Caffeine: Retaining Value on Refresh Error While Still Expiring

Caffeine is an in-JVM memory cache. Using `LoadingCache` with an appropriate loader:

- `refreshAfterWrite` makes an entry eligible for refresh after a duration from write; renewal typically triggers **when the entry is accessed**, rather than scanning all keys exactly at soft TTL.
- While refresh runs, cache continues returning the current copy.
- When refresh throws/fails, Caffeine typically **retains the old value** instead of replacing it with an error; failures are handled/logged per library mechanics.
- `expireAfterWrite` remains a separate expiration policy: expired entries **do not live forever** merely because refreshes fail.

Example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> productCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build(key -> catalogRepository.load(
            key.tenantId(), key.productId()));

ProductView view =
    productCache.get(new ProductKey("tenant-9", 42L));
```

Here `ProductKey` and `ProductView` are application-defined. The snippet illustrates **separate refresh and expiration configs**, not a complete solution for all business rules:

1. Caffeine does not automatically know when a version was revoked, a source committed changes, or permissions changed; invalidation must still be built.
2. If the loader reads a lagging replica, refresh can "succeed" while storing an old `sourceVersion`; validate versions in the loader or service layer.
3. If an entry is evicted by `maximumSize` before hard TTL, no stale copy remains; fallbacks must handle cache misses.
4. Caffeine on instance A does not automatically sync with Caffeine on B.
5. For **strict business hard deadlines**, add metadata and read-path checks beyond provider defaults.

**Never confuse `expireAfterAccess` with hard age since last successful load**: `expireAfterAccess` extends entry lifetime on every hit, potentially letting hot keys outlive business limits indefinitely.

## 12. Redis: Keeping an Old Key Does Not Mean Extending Its TTL

Redis provides physical TTLs on cache keys, for example:

```redis
SET catalog:v3:t9:product42 "<serialized-envelope>" EX 300
```

An envelope can store:

```json
{
  "sourceVersion": 18,
  "value": {
    "productId": 42,
    "name": "Jacket",
    "description": "Windproof"
  },
  "loadedAtEpochMs": 1790000000000,
  "softExpiresAtEpochMs": 1790000060000,
  "hardExpiresAtEpochMs": 1790000300000
}
```

Note that numeric timestamps in this JSON are structural examples, not tied to the 09:00 table above.

### Responding to a Refresh Timeout

If Redis still holds the key and the envelope has not passed its hard deadline, a timeout fetching from Catalog **does not require running `DEL`**. Leaving the key untouched avoids misses and preserves expiry; update only separate retry metadata.

**Never call `EXPIRE key 300` on refresh errors**, because that extends physical TTL without re-loading from the source. Even if hard metadata stays unchanged while Redis TTL extends, the read path would have to enforce the hard deadline; avoid creating conflicting timelines.

Once Redis removes a key due to TTL or eviction, the app **cannot serve stale from that key**. If a separate stale backup store is wanted, design explicit retention limits, permissions, and inconsistency bounds—never create infinite-TTL keys just to "have a fallback."

### Redis Cluster, Memory, and Multiple Instances

- Each Redis node/shard has memory bounds; full caches can evict old entries before hard TTL.
- With Caffeine L1 + Redis L2, Redis eviction does not automatically clear Caffeine on every instance.
- Redis replication/failover can introduce lag or drop writes depending on config; never treat lagging replicas as proof of the latest `sourceVersion`.
- Distributed locks curb duplicate refreshes, yet once a lease expires, an old worker can still put stale values. Lock ownership and version checks are separate requirements.
- To guard multi-key check-and-set in Redis Cluster, respect hash-slot constraints; never write cross-slot Lua scripts assuming automatic atomicity.

## 13. Spring Cache: Annotations Do Not Decide Stale Retention vs. Eviction

Spring Cache provides `@Cacheable`, `@CacheEvict`, `@CachePut`, and `CacheManager`. Example:

```java
@Cacheable(
    cacheNames = "productDescription",
    key = "#tenantId + ':' + #productId"
)
public ProductView getDescription(
        String tenantId, long productId) {
    return catalogRepository.load(tenantId, productId);
}
```

On cache hits, the method typically does not execute. On misses, Spring runs the method and caches per config. **Annotations cannot natively express** rules like:

> "Keep the old value after a timeout if before hard TTL, stop serving on deletion events, retry in background without storms, and reject `sourceVersion` below the watermark."

A practical design separates:

1. **`CacheManager` / provider:** stores values, TTLs, evictions, and capacity limits.
2. **`RefreshCoordinator`:** single-flight, retry/backoff, timeouts, concurrency, and queues.
3. **`RefreshPolicy`:** error classification, hard deadlines, permissions, and stale-if-error eligibility.
4. **`InvalidationConsumer`:** consumes post-commit events, deletes or bumps generations by scope.
5. **`VersionGuard`:** blocks writing stale values after source updates.

When using Caffeine through Spring Cache, `refreshAfterWrite` only refreshes as expected if wired to an actual **loading cache/loader**; plain `@Cacheable` config does not automatically build a two-threshold refresh worker.

### Java Illustration of a Stale-Aware Read Path

```java
record CachedProduct(
    ProductView value,
    long sourceVersion,
    Instant softExpiresAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {
    boolean hardExpired(Instant now) {
        return !now.isBefore(hardExpiresAt)
            || !now.isBefore(businessValidUntil);
    }

    boolean softExpired(Instant now) {
        return !now.isBefore(softExpiresAt);
    }
}

@Service
class ProductReadFacade {
    private final StaleAwareProductCache cache;
    private final RefreshCoordinator refresh;
    private final ProductReadPolicy policy;
    private final Clock clock;

    ProductReadFacade(
            StaleAwareProductCache cache,
            RefreshCoordinator refresh,
            ProductReadPolicy policy,
            Clock clock) {
        this.cache = cache;
        this.refresh = refresh;
        this.policy = policy;
        this.clock = clock;
    }

    ProductView readDescription(
            String tenantId, long productId, UserContext user) {
        policy.requireCurrentPermission(tenantId, productId, user);
        var key = new ProductKey(tenantId, productId);
        var existing = cache.get(key);
        Instant now = clock.instant();

        if (existing == null
                || existing.hardExpired(now)
                || policy.isInvalidated(key, existing)) {
            return refresh.loadRequired(key);
        }
        if (existing.softExpired(now)) {
            if (!policy.mayServeStaleDescription(user, existing)) {
                return refresh.loadRequired(key);
            }
            refresh.scheduleOnceWithBackoff(key, existing.sourceVersion());
            return existing.value();
        }
        return existing.value();
    }
}
```

This is **policy illustration code**, not a full Java app: `ProductView`, `StaleAwareProductCache`, `RefreshCoordinator`, `ProductReadPolicy`, `UserContext`, and `ProductKey` are hypothetical abstractions. Production requires:

- `loadRequired` having single-flight, timeouts, concurrency caps, and error handling that never falls back past hard expiration.
- `scheduleOnceWithBackoff` avoiding unbounded threads/queues and refreshing conditionally.
- `RefreshCoordinator` validating version/generation on cache write, not just refreshing on Redis timeouts.
- `policy.requireCurrentPermission` enforced per security contract; cache never substitutes for authorization.
- Distinct policies per product type, tenant, or endpoint; this example applies only to **stale-tolerant descriptions**.

## 14. When Should Cache Be Dropped Immediately After Refresh Failure?

Note: **"failure" can mean technical failure or failing business checks.** Decision table:

| Situation | Keep Current Entry? | Why |
| --- | --- | --- |
| Source returns transient 503; old copy valid and stale allowed | **May keep** | No proof old copy is wrong; prevents stampede |
| Loader times out; entry past hard TTL | **Do not serve that copy** | Hard expiration contract ended |
| Authoritative source confirms record deleted | **Do not keep to serve** | Evidence proves old value invalid |
| Current client's read permission revoked | **Do not return** | Security/permissions outweigh cache availability |
| Promotional price's business deadline passed | **Do not return as active price** | Business validity is independent of TTL |
| Cache deserialization fails / incompatible schema | **Do not use corrupt entry** | Cannot verify correctness; evict/repair |
| Refresh returns version below required floor | **Reject new value** | Source read may lag; keep current only if still eligible |
| Redis near full; entry evicted | **No copy left to keep** | Memory eviction overrides business retention |
| Prolonged indeterminate infrastructure outage | **Follow hard cap and policy** | Never "keep forever to hide errors" |

For **404/410** from a verified authoritative source, replace the old value with a **versioned tombstone** or delete the key. If using negative caching, enforce TTLs and invalidate when re-created. Never cache timeouts, 5xx errors, or unversioned responses as **`NOT_FOUND`**.

### Do Not Delete a Newer Key Because an Old Refresh Failed

Worker R refreshing v17 can fail after another worker already wrote v18. If R unconditionally calls `cache.evict(key)` on error, it deletes the fresh v18 entry and causes unnecessary misses. When evicting after failed refreshes, use **compare-and-delete / conditional invalidation** or verify matching generation/version first—never let error handlers cause cache churn.

## 15. Multi-Tier Caches: Where Should Stale Be Kept?

Suppose the topology is:

```text
Client -> Per-instance Caffeine L1 -> Redis L2 -> Catalog database
```

| State | Potential Issue | Design Consideration |
| --- | --- | --- |
| L1 valid stale, L2 fresh | Reading L1 first hides fresh L2 | Define L1 soft/hard bounds and refresh/reconcile rules |
| L1 still has entry, L2 hard-expired | L1 may keep serving old value | L1 must honor global hard bound rather than extending from hit |
| L1 refresh fails, L2 has newer copy | L1 worker may keep old copy | Allow L1 refresh from L2 while checking `sourceVersion` |
| L2 invalidated on source commit | Instance B's L1 still holds old entry | Fan-out events, version/generation, or tight L1 TTL |
| Redis fails while Caffeine has data | Can respond fast if business permits | Never violate hard TTL, permissions, or valid invalidations |
| Process B offline during pub/sub | B misses invalidation signals | Reconcile on reconnect or use durable events; don't trust ephemeral pub/sub |

**Never infer "system TTL is 5 minutes" from Redis L2 alone if Caffeine L1 is unconstrained.** Bound validity **end-to-end**, preventing one tier from copying an old value from another tier and treating it as fresh because the copy timestamp changed.

## 16. Durability and Consistency When Source Updates After Commit

A refresh failure from an unreachable source differs from **the source committing a new version** while invalidation lags. Timeline:

```text
T1: Price v18 loaded into cache.
T2: Pricing commits price v19.
T3: Outbox/invalidation consumer lags.
T4: Refresh tries fetching source but times out.
T5: Application must decide whether to return v18.
```

From T4's timeout alone, you cannot tell v18 became stale. Yet if the read path carries **`requiredVersion=19`**, received an authoritative change event, or business rules disallow stale after commit, **never return v18**. A system permitting bounded staleness may serve v18 within its published window, while measuring **commit-to-invalidation lag** and stale response ratio.

### Invalidation Recovery Patterns

- **Commit database first**, then emit invalidation per contract.
- **Transactional outbox / CDC** to recover events if the process crashes post-commit.
- **Idempotent consumer retries** with backoff; events can arrive duplicated or out of order.
- **Version/generation guards** so stale refresh workers never re-write outdated values.
- **Reconciliation** between cache and authoritative source to catch missed events beyond TTL alone.

No `Redis DEL` or `@CacheEvict` puts cache and database into one shared transaction. When decisions require current state, verify at the authoritative source per business guarantees.

## 17. Capacity: Keeping Stale Copies Also Costs Memory

Keeping stale copies improves availability yet keeps entries occupying RAM—especially risky with millions of rarely read keys.

Suppose cache holds **80,000 entries**, averaging **1.5 KiB** each:

\[
80\,000 \times 1.5\ \text{KiB}
= 120\,000\ \text{KiB}
\approx 117.2\ \text{MiB}
\]

Holding another full generation simultaneously roughly doubles ideal memory before overhead. This is a sizing estimate, not exact Redis/JVM bytes.

To stop "keep stale" from becoming "keep everything":

- **Finite hard TTL**, plus separate business validity bounds if needed.
- **Admission policies:** skip one-hit queries, giant responses, or uncacheable data.
- **Eviction / memory caps:** Caffeine `maximumSize`/`maximumWeight`, Redis `maxmemory` and eviction policy.
- **Never extend old values on retry**; anchor stale clocks to the last successful load.
- **Separate cache names/tenants** when one dataset causes noisy-neighbor pressure.
- **Track the hot set:** protect reused keys rather than hoarding cold ones.

Eviction can remove entries **before hard TTL**, leaving no valid stale copy even when policy allows it. "Stale permitted" never means "stale guaranteed."

## 18. Metrics Must Prove Both Availability and Correctness

| Metric | Interpretation | When Abnormal |
| --- | --- | --- |
| `refresh_success_total` / `failure_total` by error type | How many refreshes succeed vs. fail? | Source failures, mapping bugs, schema mismatch |
| `stale_serve_ratio` | Fraction of requests served valid stale | Slow source, long backoff, or overly short soft TTL |
| `stale_age_at_serve_ms` | Age of served entries since `loadedAt` | Approaching or crossing hard deadline |
| `hard_expired_reject_total` | How often copies past hard deadline were blocked? | Inspect source load and fallbacks |
| `refresh_inflight` / `queue_depth` | Running vs. queued refreshes | Overload or missing concurrency cap |
| `retry_attempt_total` / `backoff_skipped_total` | Retries executed vs. suppressed | Retry storm or overly aggressive retry |
| `cache_evicted_on_refresh_error_total` | Keys deleted on refresh failure | Accidental deletions on timeout causing churn |
| `cache_invalidation_total` by reason | Deletions due to source change/revocation | Must not be mixed with refresh timeouts |
| `cache_source_version_mismatch` | Cache copy below valid source version | Delayed invalidation, replica lag, stale refill |
| `origin_qps` and `origin_p95/p99` | Does cache protect the source during errors? | Refreshes and cold misses overloading source |
| `api_p95/p99_latency` and error rate | What users actually experience | Stale masking errors until hard expiry spikes |
| `cache_hit_ratio` / `eviction_rate` | Does cache retain the hot set? | Under-provisioned memory or bad admission |
| `invalidation_lag_ms` | Source commit until old copy leaves read path | Slow L1/L2 outbox/consumer |

**Distinguish "stale attempted but blocked" from "stale actually served in violation of contract."** A read path blocking an entry past hard TTL is a successful safeguard, not a violation.

Metrics must clarify scope: an acknowledged Redis `DEL` does not prove Caffeine instances stopped serving old copies, nor that a replica refresh observed the latest commit.

Avoid high-cardinality `productId`, `sessionId`, or full cache keys in metric labels; use cache name, failure type, tenant buckets, and sampled traces.

## 19. Testing via Fault Injection

These tests require **controlled time** (fake clock/latches) to reproduce soft/hard bounds and races reliably; happy-path tests alone are insufficient:

| Scenario | Fault Injected | What Must Be Verified |
| --- | --- | --- |
| Timeout before hard | 503 refresh at 09:02 on 09:00/hard-09:05 entry | Stale still served if policy permits |
| Timeout at hard | Source failure at 09:05 | Old copy not served past hard |
| Repeated refresh failures | Repeated 503s across retries | `loadedAt`/`hardExpiresAt` unchanged |
| Successful refresh | New value loaded at 09:02 | TTL milestones advance only on success |
| Authoritative deletion | Source confirms tombstone/new version | Old copy no longer served |
| Permission revocation | User loses access while cache holds old copy | Stale never bypasses permissions |
| Lagging replica | Refresh returns v17 while floor=18 | Old copy not stored as fresh |
| Reader/writer race | Reader loads v17, writer commits v18 + evicts, reader puts v17 | Version/generation guard blocks regression |
| Out-of-order events | Invalidation v19 arrives before update payload v18 | Cache does not regress |
| Stale error handler | R fails after B already put v18 | R does not delete the newer v18 entry |
| Redis failure | Cache store unavailable while source works | Fallback per policy; don't pretend stale exists |
| L1/L2 divergence | L1 v17, L2 v18 | Reader obeys contracted freshness guarantees |
| Full refresh queue | Thousands of keys cross soft together | No unbounded tasks; valid stale remains servable |
| Cache eviction | Entry evicted before hard | Clean transition to cold miss; no missing value returned |
| Negative cache | 404 from lagging replica before record appears | False `NOT_FOUND` invalidated appropriately |

### Sample Test Timeline

```text
Given:
  cache(product42) = v17
  loadedAt=09:00:00, soft=09:01:00, hard=09:05:00
  mayServeStale(productDescription)=true
When:
  At 09:02:00 refresh throws 503
  At 09:03:00 the user reads product42
Then:
  Response may return v17 if no authoritative invalidation exists
  Cache retains original loadedAt and hardExpiresAt
  Refresh scheduling respects backoff and single-flight

When:
  At 09:05:00 the user reads product42 and origin still throws 503
Then:
  Response does NOT return the old v17 envelope
  Application returns documented error or approved fallback
```

For race tests, **pause after the loader reads the source and before cache put**, let the writer commit the new version and invalidate, then resume the old loader and verify it cannot resurrect stale data.

## 20. Practice Exercise: Catalog Failing During Peak Traffic

A Catalog API uses Redis L2 with a 5-minute TTL and Caffeine L1 across four instances. Each entry is a product description containing `sourceVersion`, `loadedAt`, `softExpiresAt`, and `hardExpiresAt`. Soft TTL is 60s, hard TTL is 300s. The Catalog source has a replica that occasionally lags 15 seconds; one hot product receives **3,000 requests/second**.

**Timeline:**

1. 10:00:00 successfully loads description `v27`.
2. 10:01:05 refresh starts and times out.
3. 10:02:00 source returns HTTP 503 when another request tries refreshing.
4. 10:03:00 Catalog primary commits `v28` and emits a change event, yet the invalidation consumer lags.
5. 10:03:10 a refresh reading the replica still returns `v27`.
6. 10:05:00 no valid refresh has succeeded yet.

Answer:

1. At 10:01:20, may `v27` be returned? Which business conditions must hold?
2. Why do the timeout at step 2 and 503 at step 3 **not require deleting** the cache entry?
3. If by step 4 the app already received **`requiredVersion=28`**, may it still serve v27 merely because hard TTL has not expired?
4. Should the replica refresh returning v27 at step 5 count as a successful refresh extending TTL if the contract requires v28? Explain.
5. At exactly 10:05:00, may the envelope loaded at 10:00:00 still be returned if the source keeps failing? Why?
6. Design single-flight, retry/backoff, and concurrent refresh limits so 3,000 requests/second do not generate 3,000 source loads.
7. If the Redis entry was invalidated yet instance B's Caffeine L1 still holds v27, what extra mechanism is needed to meet staleness limits?
8. If Catalog confirms the record was deleted at `sourceVersion` 29, do you choose eviction, tombstone, or keeping stale? Distinguish an authoritative source from replica lag.
9. Propose metrics for stale serves, hard rejections, refresh failures, `sourceVersion` mismatches, source QPS/p99, and capacity.
10. Give one case where you must **fail closed** even though it raises API error rates during an incident.

**Hint:** Errors at 10:01:05 and 10:02:00 may allow retaining v27 **within the approved time window**. Once the read path knows version floor v28, never return v27 if the contract demands v28. Reloading v27 from a replica does not count as a valid refresh in that case. At 10:05:00, the 10:00 entry hits hard TTL; treat it as expired rather than extending it on source errors.

## 21. Pre-Production Checklist

- [ ] Distinguished successful refresh, transient error, invalid new data, and authoritative invalidation.
- [ ] Identified authoritative source, which data allows stale serving, and which decisions disallow stale data.
- [ ] Explicit soft TTL and hard TTL; failed refreshes **never reset** deadlines.
- [ ] Separate business validity deadlines and permission checks not bypassed by stale policies.
- [ ] Handled 404/410, tombstones, negative caching, and replica errors without treating all as identical.
- [ ] Code checks **hard deadline at serve time**, not merely whether an entry remains in RAM.
- [ ] Single-flight, concurrency caps, bounded queues, timeouts, circuit breakers, and jittered retry backoff exist.
- [ ] Do not evict keys merely on refresh timeouts; do not keep stale past limits to hide source errors.
- [ ] Version/generation or fresh-source guarantees block stale refills after invalidation.
- [ ] Old error handlers cannot accidentally delete newer entries written by another refresh.
- [ ] Understood Caffeine `refreshAfterWrite`/`expireAfterWrite` and Redis physical TTLs; never extend Redis TTL on refresh failures.
- [ ] Spring Cache paired with service orchestration when stale policies and retries are complex.
- [ ] Caffeine L1, Redis L2, multi-instance caches, and replica lag controlled under end-to-end contracts.
- [ ] Sized memory for stale retention, admission, eviction, and source load on mass hard-TTL expiry.
- [ ] Metrics cover refresh errors by type, stale serves, stale age, hard rejects, version mismatches, source QPS/p99, memory, and invalidation lag.
- [ ] Ran fault injection for timeouts, commit/rollback, worker pauses, races, permission revocations, hard expiry, and failovers.

## Conclusion

**A failed refresh does not automatically mean the old cache copy must be deleted, nor does it mean the old copy may be served forever.** For stale-tolerant display data, retaining a valid copy inside a bounded window cuts errors, curbs cache stampedes, and shields the source while background refreshes retry with single-flight and backoff. For revoked, hard-expired, version-violating, or safety-critical decision data, remove old copies from the serving path and handle errors per contract. Caffeine, Redis, and Spring Cache supply storage, expiration, and refresh primitives, yet the final behavior must integrate business policies, post-commit invalidation, race/version guards, and observability across freshness, latency, source load, and capacity.
