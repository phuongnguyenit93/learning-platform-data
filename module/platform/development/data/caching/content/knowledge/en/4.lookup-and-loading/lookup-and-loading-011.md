# Designing Paths for Bypassing Cache or Forcing Source Reads

> **Module:** DATA_CACHING · **Chapter:** Lookup and Loading
>
> The purpose of caching is reducing latency and data source load, yet sometimes a request **must go straight to the authoritative source**, even when the cache already holds data. Designing this path preserves correctness and freshness; in return, the system must manage query costs, effects across cache tiers, and sudden load spikes. This lesson places cache bypassing within the broader context of cache keys, TTL, eviction, invalidation, stampede protection, Caffeine, Redis, Spring Cache, and operational measurement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cache-first**, **bypass cache**, **force source read**, **refresh cache**, **invalidation**, and **disable cache**.
2. Design read flows with explicit policies without conflating bypassing cache with overwriting or deleting cache.
3. Define the boundary of an "authoritative source" and the conditions under which a read genuinely meets freshness and consistency requirements.
4. Handle timeouts, source errors, load increases, multi-tier caches, concurrent requests, and races between reads and data updates.
5. Integrate direct-read paths using Java/Spring Cache, evaluate impacts across Caffeine/Redis, and build test suites and monitoring metrics.

## 2. What Does Bypassing the Cache Exactly Mean?

Suppose a product page normally reads via cache. An administrator just updated a product name and wants to verify the latest result. Several distinct actions get loosely called "refresh", yet they **are not equivalent**.

| Action | Read Cache First? | Read Source? | Modify Cache? | Purpose |
| --- | --- | --- | --- | --- |
| **Cache-first** | Yes | Only on miss/unusable entry | Usually writes after miss | Default fast read path |
| **Source-only / bypass read** | No | Yes | **No** under pure source-only policy | Return authoritative source data for one request |
| **Force read + refresh cache** | No | Yes | Yes, under safe fresh-write policy | Return source result and update cache for later reads |
| **Force read + invalidate cache** | No | Yes | Deletes/invalidates related keys | Read current source; force subsequent reads to reload |
| **Invalidate-only** | Not needed | Not needed immediately | Deletes/invalidates | Drop copies known to be stale |
| **Disable cache** | No | Usually yes | Stops using cache for a scope/window | Temporarily shift entire read path to source |

A single **bypass** does not make all other requests see fresh data. For instance, request A reads the DB directly without touching Redis; request B arriving right after still gets the old value from Redis until TTL expires or invalidation occurs.

Conversely, **invalidate** only removes cached copies; it neither proves the current request read fresh data nor guarantees source writes completed.

Therefore name policies explicitly: `CACHE_FIRST`, `SOURCE_ONLY`, `SOURCE_AND_REFRESH` instead of an ambiguous `force=true` flag that hides whether the cache is written or deleted.

### Bypassing Cache Differs from "Turning Off TTL"

TTL is how long a cached copy remains usable; setting TTL to 0 or deleting a key before reading is rarely a good bypass path. Deleting a shared key just to satisfy **one** source-only request can force thousands of concurrent requests to miss, triggering a cache stampede. When a request merely needs to read the source, **skip the lookup step** inside that request's own flow and leave the cache intact unless invalidation is genuinely desired.

## 3. Decision Flow for a Single Request

To keep the read path consistent, policy selection must happen **after permission authorization and input normalization**. The policy must come from trusted configuration, business logic, or proper administrative roles—never blindly trust arbitrary caller query params.

```mermaid
flowchart TD
    A["Receive request"] --> B["Authenticate / authorize / normalize parameters"]
    B --> C{"Read policy?"}
    C -->|CACHE_FIRST| D["GET cache with scoped key"]
    D --> E{"Valid hit and fresh enough?"}
    E -->|Yes| F["Return cached value"]
    E -->|No| G["Read source at required consistency level"]
    C -->|SOURCE_ONLY| H["Skip cache"]
    H --> I["Read source at required consistency level"]
    I --> J["Return source snapshot, do not modify cache"]
    C -->|SOURCE_AND_REFRESH| K["Do not serve cached value"]
    K --> L["Read source at required consistency level"]
    L --> M["Write fresh copy with revision / race checks"]
    M --> N["Return source snapshot"]
    G --> O{"Is result cacheable?"}
    O -->|Yes| P["SET with TTL and capacity bounds"]
    O -->|No| Q["Return or handle error per policy"]
    P --> Q
```

The **"read source"** step in the diagram must still handle four outcomes: success, not found, insufficient permission, and transient error. Never treat timeouts, HTTP 500s, or lagging replicas as proof an object does not exist. Those cases are detailed later.

### Technology-Agnostic Pseudocode

```text
read(request, principal, mode):
    authorize(principal, request)
    normalized = normalize(request)
    key = makeKey(normalized, principal.authorizedScope)

    if mode == CACHE_FIRST:
        cached = cache.get(key)
        if cached.validFor(principal, normalized, freshnessPolicy):
            return cached.value

    fresh = source.read(normalized, requiredConsistency(mode))
    validateSourceResult(fresh, principal)

    if mode == SOURCE_ONLY:
        return fresh

    if mode == SOURCE_AND_REFRESH:
        if isCacheable(fresh):
            publishIfStillCurrent(key, fresh, ttl)
        return fresh

    # CACHE_FIRST and missed
    if isCacheable(fresh):
        publishIfStillCurrent(key, fresh, ttl)
    return fresh
```

This is a design model; `publishIfStillCurrent`, `validFor`, and `requiredConsistency` must be implemented per system. Notably, writing cache after a source read can race with concurrent updates. Never replace `publishIfStillCurrent` with a blind SET if freshness contracts require version protection.

## 4. When Should You Actively Read the Source Directly?

### 4.1. Business Decisions Requiring Current Accuracy

Typical examples:

- **Order checkout, reserving last inventory:** displaying stock counts can use a cache, yet confirmation must verify and write at the authoritative source via atomic/transactional operations.
- **Deducting funds or checking payment eligibility:** a balance once shown on screen cannot prove sufficient funds at commit time.
- **Recently revoked access permissions:** if policy demands immediate revocation effect, do not rely on stale cached permissions without consistent invalidation.
- **Immediate reads after writes requiring read-your-writes:** pick a read path guaranteed to observe the just-committed write rather than merely checking TTL.

The key question is **"at what moment is consistency required?"**. Returning newly read source data is one step, yet a single read never replaces transactions, conditional updates, or write-side concurrency control.

### 4.2. Operations, Verification, and Suspected Cache Bugs

In dev environments or admin tools, a source-only read lets operators compare:

```text
Cached value:  productId=982, revision=17, title="Old"
Source value:  productId=982, revision=18, title="New"
```

If the source holds a newer revision, invalidation, delayed update events, or misconfigured TTLs may need fixing. Still, a diagnostic "read from source" button **should not automatically purge all caches**, which can trigger unexpected miss spikes.

Comparison tools must restrict access, avoid logging sensitive payloads, and emit only necessary metadata such as revision, source route, observation timestamp, and discrepancy cause.

### 4.3. Reads Requiring Freshness Beyond the Current Cache

For example, a dashboard tolerates data up to five minutes stale, while "export 17:00 reconciliation report" must read the finalized period snapshot. The report path should read the authoritative source/snapshot directly, **never pulling from the dashboard cache**, even if its TTL has not expired.

Conversely, opening a public info page does not need a fresh DB query every time. Using source-only for all traffic destroys caching's load-reduction goal.

### 4.4. Schema Migrations or Bug Investigation

If cached payloads are found to violate schema or risk correctness bugs, a feature flag can **disable the cache path** for a query group or traffic slice during remediation. Prepare load caps and recovery mechanisms because global cache bypass can sharply spike origin QPS.

## 5. Reading the Source Does Not Automatically Mean "Reading the Latest Data"

In production systems, the "source" may be a primary DB, read replica, search index, or upstream API. Each carries different consistency guarantees.

| Read Path | Bypasses Redis/Caffeine? | Guaranteed to See Latest Commit? |
| --- | --- | --- |
| Read via repository pointing to **read replica** | Possibly | **Uncertain** if replica lags |
| Read **primary DB** after write commits | Possibly | Usually fits read-after-write on the same data, though still subject to isolation, routing, and query logic |
| Read **search index** after DB write | Possibly | Uncertain if indexing is asynchronous |
| Call upstream API with its own cache | May skip local Redis | Uncertain; upstream can return stale snapshot |
| Read inside a transaction with its own snapshot/isolation | Possibly | Does not necessarily observe commits occurring after snapshot creation |

When **read-your-writes** is required, verify whether the commit completed, whether the read routes to the right source, and whether ORM/driver/upstream layers retain stale state. With replicas, critical reads may need routing to the primary or mechanisms ensuring the replica caught up to a commit/revision watermark.

When **linearizable reads** or strict transactional decisions are required, use the storage system's appropriate consistency primitives. Setting `bypassCache=true` does not create linearizability by itself.

**Timeline example:** A request updates version 21 on primary at 10:00:00 and commits. The replica catches up at 10:00:02. A "force source" request at 10:00:01 routed to the replica can still return version 20. Specify *which source* inside the API contract.

## 6. Designing APIs and Authorizing Bypass Paths

An API can accept a typed policy while authorizing callers:

```http
GET /catalog/products/982
Accept: application/json

GET /internal/catalog/products/982?readMode=SOURCE_ONLY
Authorization: Bearer <authorized-admin-token>
```

This is a design illustration; not every system needs a separate admin endpoint. Key principles:

1. **Default = CACHE_FIRST** where beneficial; allow source-only only for defined scenarios.
2. **Never use query params to skip access control.** Admins allowed to request source-only must still pass content authorization.
3. **Separate rate limits and quotas** for source-only/refresh paths to protect databases or upstream APIs.
4. **Audit the reason** when using special modes: post-write verification, reconciliation, admin action, diagnostics; never log tokens.
5. **Separate two intents:** "return fresh data to this request" versus "refresh cache for other requests".

Across multi-tier caches, an application flag reliably bypasses only layers the application controls. If CDNs, browser caches, reverse proxies, or separate upstream caches sit in front or behind, end-to-end source verification requires reviewing the entire pipeline. Never assume HTTP `Cache-Control` headers automatically control in-service Caffeine/Redis.

### Note on HTTP Cache-Control

In the **HTTP caching** context:

- `Cache-Control: no-cache` allows storing yet mandates **revalidation** with origin before reusing a stored response; the name often misleads people into thinking caching is forbidden.
- `Cache-Control: no-store` instructs caches not to store the response/request per HTTP semantics; it does not retroactively delete previously cached copies.
- **Request** and **response** directives play different roles; actual behavior depends on CDN, proxy, browser, and system configuration.

These headers **do not automatically enforce DB read policies** inside your application. Keep service source-only contracts separate from HTTP cache controls.

## 7. Implementation with Spring Cache: Separating the Two Read Paths

A clean, verifiable approach places the cached read method in its own bean while source-only calls the repository directly. Java 17 and Spring example (`ProductRepository`, `AccessPolicy`, and `Caller` assumed provided):

```java
// ProductView.java
public record ProductView(
        long tenantId,
        long productId,
        long revision,
        String title
) {}
```

```java
// CachedProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productViews",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductView read(long tenantId, long productId) {
        return repository.readFromPrimary(tenantId, productId);
    }
}
```

```java
// ProductReadFacade.java
import org.springframework.stereotype.Service;

enum ReadMode { CACHE_FIRST, SOURCE_ONLY }

@Service
public class ProductReadFacade {
    private final CachedProductReader cached;
    private final ProductRepository repository;
    private final AccessPolicy access;

    public ProductReadFacade(
            CachedProductReader cached,
            ProductRepository repository,
            AccessPolicy access
    ) {
        this.cached = cached;
        this.repository = repository;
        this.access = access;
    }

    public ProductView read(Caller caller, long productId, ReadMode mode) {
        // Tenant and permissions come from an authenticated context.
        long tenantId = access.requireProductRead(caller, productId);

        return switch (mode) {
            case CACHE_FIRST -> cached.read(tenantId, productId);
            case SOURCE_ONLY ->
                    repository.readFromPrimary(tenantId, productId);
        };
    }
}
```

**Why separate beans?** Spring Cache's proxy-based AOP typically intercepts only calls crossing the proxy. Calling a `@Cacheable` method directly from another method inside the **same bean** can bypass the annotation due to self-invocation. Separating `CachedProductReader` and `ProductReadFacade` keeps both paths explicit and guarantees source-only requests **neither read nor write** the Spring cache at this layer.

This example illustrates only the happy path; production also needs:

- `@EnableCaching` enabled and a `CacheManager` configured for Caffeine or Redis with suitable TTL, size limits, and serializers.
- Separate Java files per `public` type, real repository/access policy implementations, and primary-routing plus transaction-semantics verification for consistent reads.
- Canonical, fully scoped keys; here two verified integer IDs make `tenantId:productId` unambiguous, whereas user strings require proper encoding.
- Policies for not-found, null caching, and exceptions, plus knowing how the provider implements `sync = true`. With Caffeine, coalescing is per-instance; do not infer distributed locking across Redis instances.
- Never allow source-only mode to skip `access.requireProductRead`.

### Should `@CacheEvict` Be Used on Force Read?

**Not by default.** Source-only here is an isolated read that does not delete the cache. If an operator confirms the cache is stale, provide an explicit invalidation action after verifying source data and key scope. Calling `cache.evict` on local Caffeine leaves stale copies intact on other instances.

A "refresh" endpoint requires dedicated semantics: read source, identify revision, write or invalidate properly scoped copies. It cannot be ensured simply by slapping `@CacheEvict` unconditionally before every source-only call.

## 8. Redis and Caffeine: Impact by Scope

| Scope | What Happens on Bypass? | When You Want to Refresh for Other Requests |
| --- | --- | --- |
| **Caffeine in instance A** | Request on A reads DB directly, while Caffeine entry stays present | Must update/invalidate entry on A; if B/C exist, propagate events or per-node TTL policies |
| **Shared Redis** | Request skips Redis GET; other requests still hit Redis | Can write/invalidate shared key, while preventing races and managing TTL |
| **L1 Caffeine + L2 Redis** | Bypassing only L1 can still read stale data from L2 | When needing real source, skip **both L1 and L2**; refresh/invalidation must cover both tiers |
| **HTTP/CDN + application** | Bypassing app cache leaves edge or browser copies untouched | Configure HTTP cache controls and purge/revalidate appropriately |

```mermaid
flowchart LR
    R["Source-only request"] --> A["API auth"]
    A -. "Bypass L1" .-> L1["Caffeine L1"]
    A -. "Bypass L2" .-> L2["Redis L2"]
    A --> D["Designated source"]
    D --> O["Return snapshot, do not auto-write L1/L2"]
```

In multi-tier systems, "read source" must be a contract bypassing **every layer that can hold cached copies**, not just a flag on the outermost API tier. Also check whether repositories/ORMs or upstreams maintain internal caches; if that impacts correctness, define matching policies.

## 9. How Force Read and Refresh Encounter Races

Suppose the source has monotonically increasing revisions and the cache currently holds version 7. Two flows run concurrently:

```mermaid
sequenceDiagram
    participant R as Force-refresh reader
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>D: SELECT product
    D-->>R: Version 7
    W->>D: UPDATE product = version 8, COMMIT
    W->>C: DEL key
    R->>C: SET key = version 7
    Note over C: Cache contains stale data again
```

This happens even when writers invalidate post-commit: a reader holding an older snapshot can write it **after** cache deletion. When source-only writes nothing, that request alone introduces no write-back race. Thus **SOURCE_ONLY is safer against polluting the cache than a blindly writing "force-refresh"**, though it still must hit the right source to guarantee its own returned data.

### Design Options

**Option A — Pure source-only, no cache write.** Suits verification or standalone decisions; avoids cache-write races. Downside: subsequent requests may still hit stale data, so separate invalidation is needed to update system-wide.

**Option B — Invalidate after a committed update event.** Fits when bounded staleness is tolerable with TTL support. Account for slow writers/readers and multi-node behavior; a single DEL does not prevent the diagrammed race.

**Option C — Versioned keys or invalidation epochs.** E.g., `product:982:rev:8`, where readers obtain the current revision from a trusted place. A reader loading revision 7 writes only `rev:7`, never overwriting `rev:8`. However, readers must check **which revision is allowed to be served** before returning; continuing to serve `rev:7` merely because the key exists leaves staleness bugs intact.

**Option D — Conditional cache writes by revision/fencing.** Use atomic cache operations blocking older revisions from overwriting newer ones, provided the source issues monotonic revisions. Comparing solely against **the currently stored value** fails if a writer already deleted the key, leaving no new revision to compare against. Strict guarantees require a revision fence/tombstone or trusted version watermark.

**Option E — Direct authoritative reads at transaction time.** For reserving stock, transferring funds, or immediate permission checks, never substitute a cache refresh for transactional checks or atomic source updates.

### Critical Checkpoints

When a user edits content and immediately wants to read the new result:

1. Allow the read only after the write has **committed successfully**.
2. Target a source guaranteeing read-your-writes (typically primary or a commit-watermark-aware source).
3. Return the observed revision or timestamp for easier verification.
4. If refreshing the cache at the same time, use race-protected publish/invalidation propagated across relevant tiers.

Never turn step 4 into a hidden prerequisite for step 2 if the goal is simply returning the fresh value to one request.

## 10. Controlling Load When Many Requests Force Source Reads

On bypass, **the hit rate for those requests is 0 by design**. Requests hitting the source directly can surge suddenly, especially when a UI exposes a "Refresh" button or a feature flag disables caching for all traffic.

Suppose an API handles 2,000 requests/second with a 90% hit rate. If every miss hits the source once, origin load from this path is roughly 200 requests/second. Enabling source-only for all traffic drives load toward **2,000 requests/second**: roughly a 10x jump under the simple model, excluding bursts, retries, or upstream caches.

Therefore enforce:

- **Restrict who can force-read** and limit it to necessary flows.
- **Rate limits/quotas** per user, tenant, and request type, especially for admin tools capable of bulk scans.
- **Timeouts and concurrency limits** shielding DB/upstream connection pools.
- **Restructure queries** using batching or targeting specific needed records; never scan whole tables to "warm" caches unboundedly.
- **Avoid aggressive retries** when the source is overloaded; apply backoff, jitter, and retry budgets where retries are safe.
- **Circuit breakers/bulkheads** as needed; define clear policies when the source is unavailable.

In critical flows, returning controlled transient errors beats trying to serve every request and exhausting the source into cascading failure.

### Should Source-Only Fall Back to Cache on Source Error?

Decide explicitly per contract:

| Requirement | Source Error | Allowed to Use Stale Cache? |
| --- | --- | --- |
| Financial reconciliation needing finalized numbers | Timeout | **No**; return error or bounded retry per business rules |
| Public landing page tolerating 10 minutes staleness | Timeout | **Possibly** if snapshot is within bounds, authorized, and flagged as stale fallback |
| Access revocation requiring immediate effect | Cannot verify permission state | **No**; never rely on cached grants as authoritative |
| Admin UI inspecting suspected stale cache | Timeout | **Never present cache as a source read**; may show cache separately with an explicit warning label |

Enabling stale fallback defines a **different policy from pure SOURCE_ONLY**. Signal to callers that the result came from cache, its age, and the fallback reason. Never silently serve stale data labeled "forced source read".

## 11. Invalidation and Cache Lifecycle After Bypass

Three frequently conflated options:

| After Source Read | Behavior | Consequence |
| --- | --- | --- |
| **Leave cache untouched** | Keeps current entry even if stale | Inspection path triggers no broad misses; normal requests may keep seeing stale data |
| **Invalidate related keys** | Deletes/invalidates cached value | Next reads reload, risking concurrent miss bursts |
| **Refresh value with revision protection** | Updates shared cache snapshot | Cuts future misses; must control slow writers/readers and schema/TTL |

In cache-aside, **successful source updates**—not someone opening a screen—are the right trigger for invalidation. When reliable async propagation is needed, evaluate outbox patterns or idempotent retrying delivery, tracking invalidation lag.

With Caffeine, actions on one node do not delete entries on other nodes. With Redis, instances sharing a key see Redis updates, yet L1/HTTP tiers still need separate handling.

TTL and eviction policies remain in force: stale entries eventually expire or get evicted under space pressure, yet TTL **is not an instant update mechanism**, and eviction never guarantees correctness. State these distinctions clearly in freshness contracts.

## 12. Measuring Effectiveness and Safety Properly

Source-only traffic is usually smaller than cache-first traffic. Always **split metrics by read mode**, or an apparent drop in aggregate hit rate may be misread as poor cache design.

| Metric | How to Track | Meaning |
| --- | --- | --- |
| `read_requests{mode}` | Counts of CACHE_FIRST/SOURCE_ONLY/REFRESH per service | Detects abuse of force-reads |
| `cache_hits / cache_misses` | Counted only on reads that actually consult cache | Never count source-only as cache misses |
| `source_reads{reason}` | Origin reads due to miss, bypass, validation, or refresh | Assesses extra load per policy |
| p50/p95/p99 by mode | End-to-end, DB/API source, and cache lookup latency | Quantifies the "freshness cost" of bypassing |
| DB QPS, CPU, connection pool | Baseline vs. source-only enabled | Measures impact on data source |
| `freshness_lag` and `revision_gap` | Cache vs. source delta on permitted samples | Checks whether TTL/invalidation meets freshness SLA |
| `refresh_conflicts / stale_write_prevented` | Writes rejected for stale revisions | Evaluates race-control effectiveness |
| Errors/timeouts/fallbacks | Split cache errors, source errors, decode errors, source-only timeouts | Prevents masking source failures with cache |

Never put full cache keys, tokens, or user data into metric labels; high cardinality and data leaks result.

### Illustrative Measurement Exercise

A product API has a 35 ms baseline p95 with the source serving 150 req/s under cache-first. Enabling a source-only button for 2% admin requests shows 48 ms p95 on the source-only branch and raises source load to 190 req/s. These are **hypothetical numbers** illustrating interpretation:

- Overall API p95 barely moves because only 2% of requests force source reads.
- An extra 40 source req/s can matter significantly when the DB sits near capacity.
- Verify source-only actually returns newer revisions when the source changes rather than measuring speed alone.
- If that 2% source-only traffic runs costlier inspection queries, source load can grow disproportionately more than 2% of requests; measure empirically.

A solid implementation satisfies **correctness/freshness**, **source load headroom**, and **read-outcome explainability** together.

## 13. Testing Bypass, Refresh, and Failure Paths

| Scenario | Test Expectation |
| --- | --- |
| Cache holds v7, primary holds v8; `CACHE_FIRST` request | Per TTL/invalidation contract, may return v7 if valid; record observation time |
| Same data, `SOURCE_ONLY` request | Makes zero app-cache GET/SET calls, returns v8 from primary |
| Source-only when cache expired | Still skips cache entirely; returns source result |
| Unauthorized caller requests bypass | Rejected by permission policy before returning data |
| Source-only hits lagging replica | Test catches stale version; fix routing/consistency contract |
| Redis fails during source-only | Bypassed path does not depend on Redis; verify any auxiliary components |
| Source times out under strict source-only | Returns proper transient error; never secretly falls back to stale cache |
| Concurrent source-only requests | Load stays within budget without exhausting connection pools |
| Writer commits v8, slow reader holds v7 then refreshes | v7 must not overwrite or publish as newer |
| Multi-tier L1/L2 cache; source-only | Skips all required tiers, never returning stale L2 snapshots |
| Invalidation on one Caffeine instance | Other instances obey defined sync mechanism or TTL |
| Schema/serializer change during rollout | Refresh does not write payloads active readers cannot decode |

When testing conditional cache writes, orchestrate **controlled concurrency** to reproduce: reader reads stale → writer commits fresh → invalidation → reader attempts stale write. Sequential two-request tests miss many stale-write race bugs.

## 14. Practice Scenarios

### Scenario A — Admin Just Edited Content

An admin edits a course description and clicks "View saved version". The app has Caffeine L1 and Redis L2 with different TTLs.

**Recommendation:** Wait for commit success, read from a source guaranteeing read-your-writes, and return the revision on screen. If verification is the sole goal, SOURCE_ONLY skipping both L1 and L2 suffices for this request. If all users must see the update promptly, add post-commit invalidation/refresh across tiers and monitor propagation lag.

### Scenario B — "Refresh" Button Overloading the DB

A report page has a refresh button. Many users click it repeatedly, each triggering a multi-second aggregation query.

**Recommendation:** Check whether users want the latest report snapshot or genuinely need to rerun the raw source query. Consider throttling refreshes, coalescing by parameters/version, running aggregations in batches, and showing an "updated at" timestamp. If one-minute-old data suffices, cache-first or scheduled refresh beats source-only per click.

### Scenario C — Balance Verification Alongside Redis Cache

A UI displays an approximate balance from cache, whereas a money-transfer step checks the current balance.

**Recommendation:** Never authorize money transfers from cached balances. Decision steps must read and write at the authoritative source under proper transactions/concurrency controls; even a standalone source-only read prior to commit is insufficient because balances can change right after the read.

### Scenario D — Refresh Accidentally Extends Stale Data's Life

Reader A reads version 5 from source and stalls before writing cache. Writer B updates to version 6 and invalidates. A proceeds to SET version 5 with a fresh 5-minute TTL.

**Recommendation:** Diagnose the stale-write race; separate source-only from publishing, refreshing only with revision checks or proper fencing. TTL never fixes write-back races; long TTLs make discrepancies last longer.

## 15. Pre-Rollout Checklist for "Force Source Read" Paths

- [ ] Defined **SOURCE_ONLY**, **SOURCE_AND_REFRESH**, and **invalidate**; clear on which modes write or delete cache.
- [ ] Defaulted to cache-first where helpful; bypassed only where freshness or diagnostics require it.
- [ ] Enforced permission checks before every read path, especially for tenants, personal data, and revoked permissions.
- [ ] Specified whether "source" means primary, replica, index, or upstream and whether its consistency suffices.
- [ ] Bypassed all relevant L1/L2/CDN tiers and did not assume HTTP headers bypass app caches automatically.
- [ ] Never purged shared cache merely to serve one source-only request unless invalidation is truly intended.
- [ ] Guarded post-force-read cache writes against revision races and incompatible schemas.
- [ ] Configured rate limits, timeouts, concurrency limits, and retry budgets to shield the source.
- [ ] Defined source-error policies; never serve stale copies labeled "read from source".
- [ ] Tracked requests by mode, source load, p95/p99, revision gaps, errors, and operational costs.
- [ ] Tested post-commit reads, replica lag, Redis failures, stale-write races, and concurrent requests.

**Takeaway:** Bypassing the cache is a **per-request read-path decision**, whereas refreshing and invalidating **alter cache state for subsequent requests**. Nail down the right source and freshness contract first, then choose matching read and cache-write mechanics to preserve correctness without overloading the system.
