# Separating Refresh Start Time from Expiration Time

A cache is typically configured with a single TTL value: "expire after 60 seconds." This is easy to understand, but it has a flaw: **the system only discovers it needs to reload at the moment the entry expires**. For heavily read data, hundreds of requests can miss simultaneously, query the source together, and cause latency to spike. If loading from the source takes 2 seconds, the first user after the TTL expires also bears that wait time.

We can **start refreshing before the entry expires**, so that loading fresh data happens while the existing copy is still allowed to be served. This is the core idea of **"Separating Refresh Start Time from Expiration Time"** in the **Data Refresh** chapter of the **DATA_CACHING** module.

This lesson distinguishes the **refresh trigger threshold (soft threshold)** from the **final deadline for serving the old entry (hard expiration)**, explains how to choose the buffer window, coordinate asynchronous refreshes, control cache stampedes, and handle out-of-order data. Examples use **Caffeine, Redis, and Spring Cache**, connecting back to cache keys, TTL, eviction, invalidation, distributed caching, and effectiveness measurement. The goal is to **reduce latency and source load** while controlling **correctness, freshness, and capacity**.

## 1. What Problem Does a Single TTL Cause?

Suppose a product-page read API uses Redis cache-aside:

```text
10:00:00  GET product-42 -> miss
          Read PostgreSQL, write Redis with TTL=60s

10:00:10  GET -> Redis hit
10:00:30  GET -> Redis hit
10:00:59  GET -> Redis hit

10:01:00  Key expires
10:01:00  GET -> Redis miss, must read PostgreSQL
10:01:00  Many other GETs also miss while the first load is still running
10:01:02  Source read completes, write new copy to Redis
```

Here, **the moment we discover a refresh is needed** and **the moment the entry becomes unusable** both fall at the 60-second mark. The first request after expiration must wait for the source query. For a **hot key**, requests arriving before the query finishes can also trigger a *cache stampede*.

If loading a new copy normally takes 2 seconds, it may be better to **attempt a refresh starting at second 40**, while the current value is still valid under system policy.

```text
T=0s                T=40s                  T=60s
|--------------------|----------------------|
 Entry loaded         Refresh becomes        Hard deadline for old
 from source          eligible               copy if not revalidated
```

Thus, we separate two purposes:

- **Refresh threshold:** a *performance optimization signal*: it is time to **consider** reloading.
- **Expiration deadline:** a *usage boundary*: after this point, the old value **must not be treated as a valid cache hit** under the chosen contract.

These are two different decisions. Collapsing them into one timestamp makes latency optimization prone to overloading the source or inadvertently serving expired data.

## 2. Three Timestamps to Distinguish

Let us clearly define the metadata fields for an entry:

| Timestamp | Meaning | Guarantees Source Has Not Changed? |
| --- | --- | --- |
| `validatedAt` | Time when an appropriate read/check at an authoritative source confirmed the value | **No**; the source can still change immediately afterward |
| `refreshEligibleAt` | From this time onward, the system **is allowed** to try refreshing, usually on request or via a scheduled job | **No**; refresh may not have started or may fail |
| `hardExpiresAt` | Latest time the **old version** may be served under the entry's age policy | **No**; this is an age limit, not proof the current value is up to date |

Example for a copy confirmed at `10:00:00`:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "refreshEligibleAt": "2026-12-05T03:00:40Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Backpack"
  }
}
```

If the refresh at second 44 **actually confirms** source revision 48, the application can create a new entry with a new `validatedAt` and updated subsequent timestamps. Simply **starting a refresh** or **re-reading from a lower cache tier** is not enough to meaningfully reset `validatedAt`.

### Two Minimal Invariants

**Invariant 1 — do not serve a hard-expired copy:**

\[
t \geq hardExpiresAt
\quad\Rightarrow\quad
\text{do not return the old entry as a valid cache hit}
\]

**Invariant 2 — do not extend expiration merely due to access:**

\[
\text{GET or L2 → L1 copy}
\quad\not\Rightarrow\quad
\text{reset hardExpiresAt}
\]

If policy permits *stale-if-error* past hard expiration, define a **separate final limit and explicit serving conditions**; never claim an absolute hard deadline while silently exceeding it whenever the source fails.

## 3. Soft TTL Is Not Hard TTL

Two terms commonly used when designing refresh:

- **Soft TTL / refresh-after threshold:** the age or timestamp after which an entry may trigger a refresh. During this window, the current copy may continue to be served if business policy permits.
- **Hard TTL / expire-after deadline:** past this limit, the old copy **must no longer be served**; readers must receive a newly confirmed copy, wait with a bound, or receive an appropriate error/degraded response.

Example:

```text
Soft TTL = 40 seconds
Hard TTL = 60 seconds
Refresh buffer window = 20 seconds
```

| Entry Age | Appropriate Behavior Without Source Update |
| --- | --- |
| `0–39.999s` | Return valid value; no refresh required |
| `40–59.999s` | May attempt refresh, typically at most **one task** per key; may serve current copy within allowed window |
| `>=60s` | Do not continue serving old copy under hard expiration contract; reload/revalidate or handle error |
| Refresh succeeds at `45s` | New entry confirmed; the **new entry's** age restarts per contract |
| Refresh fails at `45s` | Old entry remains valid only until `60s`; **do not extend** just because refresh was attempted |

Note: **soft TTL does not create a background task by itself.** The system must define **who and when** actually triggers the refresh: a GET request, a scheduler, a worker, a data-change event, or a hybrid mechanism.

## 4. Timeline: When Refresh Is Fast, Slow, or Never Runs

```mermaid
sequenceDiagram
    participant U as User
    participant C as Cache
    participant R as Refresh worker
    participant DB as PostgreSQL
    Note over C: Entry rev=47 confirmed at T=0
    U->>C: GET T=35s
    C-->>U: rev=47, before soft threshold
    U->>C: GET T=42s
    C->>R: Trigger asynchronous refresh
    C-->>U: rev=47 (still within hard deadline)
    R->>DB: SELECT from suitable source
    DB-->>R: rev=48
    R->>C: putIfFresh rev=48, new deadlines
    U->>C: GET T=50s
    C-->>U: rev=48
```

In the ideal scenario, **the user at T=42s does not wait on the DB** because the old copy is still within the allowed window. The user at T=50s gets the new copy.

However, you must examine the edge cases:

**Case A — refresh finishes before hard deadline:** loaded from the proper source, the new value replaces conditionally, and refresh/expiration restart from the new validation time.

**Case B — refresh is still running when hard deadline arrives:** the old copy must stop being served under hard policy. A request at T=61s may **join the in-flight refresh with a timeout**, fall back to an authoritative read path, or return an error, but must not treat `rev=47` as valid merely because refresh "already started."

**Case C — refresh fails:** from T=40s up to T=60s, the old copy can still be served if business rules allow. After T=60s, enforce the defined failure policy; do not extend the TTL of `rev=47`.

**Case D — no requests arrive during T=40–60s:** under a *refresh-on-access* design, **no task is started**. A GET at T=80s must not receive the old copy; it must reload as a cache miss. To refresh without read traffic, use a proactive scheduler/prewarmer.

**Case E — source changes at T=5s:** a refresh at T=40s still means users can see stale data until T=40s (or until the hard deadline if refresh fails). Therefore, **early refresh does not replace invalidation** when the business requires faster change visibility.

## 5. Why Must the Refresh Buffer Window Be Calculated?

Let:

- \(T_s\): soft TTL measured from source validation.
- \(T_h\): hard TTL measured from source validation.
- \(W = T_h-T_s\): **refresh window**.
- \(L_r\): actual end-to-end duration from deciding to refresh until the new copy is servable, including queue wait, source read, serialization, and cache write.

Basic condition:

\[
0 < T_s < T_h
\]

For refreshes to typically complete before the hard deadline, choose \(W\) large enough for the real-world distribution of \(L_r\):

\[
W > L_r
\]

However, \(L_r\) is **variable**, not constant. If average refresh latency is 100 ms but p99 reaches 8 seconds under source load, picking a 1-second window will cause many misses right when the hard TTL expires.

### Budgeting Example

Suppose a service has:

```text
Hard TTL for a reference snapshot:     60 seconds
Queue wait p99:                         3 seconds
DB load p99:                            5 seconds
Serialize + cache put p99:              1 second
Variance buffer:                        3 seconds
```

An **initial experimental budget** could be:

\[
W = 3 + 5 + 1 + 3 = 12\ \text{seconds}
\]

\[
T_s = 60-12 = 48\ \text{seconds}
\]

**Quantitative caution:** summing individual p99 values **does not prove** end-to-end p99 is 9 seconds or guaranteed within 12 seconds, since load conditions and distributions vary. This is only **an engineering starting budget**. Measure p95/p99 of **the full refresh pipeline**, especially at peak load, and enforce the hard deadline on the read path.

### What If Refresh Starts Late?

A 48-second soft TTL only says refresh **may** be attempted starting at second 48. Under refresh-on-access, if the first request after this mark arrives at second 58, only 2 seconds remain in the window. To expect refreshes to finish in time, distinguish:

- **Refresh-on-access:** triggers only when a read occurs after the soft threshold; fits hot keys.
- **Scheduled refresh:** a job/schedule attempts to start near the target mark; fits critical keys even without GET traffic.
- **Hybrid:** hot keys refresh on access; keys requiring guaranteed readiness or operational SLAs are managed by a separate job.

## 6. State Machine for a Cache Entry

A clear design uses **behavioral states**, not just an `expired` boolean:

```mermaid
flowchart TD
    A[No valid entry] -->|Load succeeds| B[Fresh: before soft threshold]
    B -->|Soft threshold reached| C[Refresh eligible]
    C -->|Triggered and permitted to load| D[Refreshing]
    C -->|Hard deadline reached| E[Expired]
    D -->|Load succeeds, valid version| B
    D -->|Load fails, before hard deadline| C
    D -->|Hard deadline reached before completion| E
    E -->|Load succeeds| B
    E -->|Source failure| F[Fallback/error per contract]
```

**Fresh** in this diagram means **before the cache-age refresh threshold**, not a claim that "no newer copy can exist at the source." A source update can make an entry stale **while still in the Fresh state** if invalidation has not occurred.

Define outcomes for each state:

| State | Can Return Current Copy? | Must Call Source Synchronously? |
| --- | --- | --- |
| Fresh, within hard deadline | Usually yes | Not required |
| Refresh eligible, no worker yet | Yes if freshness policy allows | Not required; should trigger refresh |
| Refreshing, before hard deadline | Yes if freshness policy allows | Followers should not duplicate loads |
| Expired, refresh still running | **No** returning old copy under hard policy | May wait on worker with timeout |
| Expired, source error | Per fail/degrade policy; do not return as normal hit | May return error or explicitly bounded fallback |
| Invalidation with newer revision | Old copy may become disallowed **even before hard deadline** | Based on version/generation and contract |

## 7. Two Models: Access-Triggered vs. Proactive Refresh

| Criterion | Refresh-on-access | Scheduled refresh-ahead |
| --- | --- | --- |
| **Trigger** | GET after soft threshold | Timer, scheduler, or queue |
| **Keys with no readers** | No wasted refreshes | Can waste resources on cold keys |
| **Hot keys** | Easily triggered right after soft mark | Must manage many jobs and spread load |
| **Startup/trigger delay** | Depends on next request arrival | Depends on scheduler lag and queue delay |
| **Implementation** | Can be simple when provider supports it | Requires job ownership, retries, and shutdown handling |
| **Failure modes** | Requests may hit hard expiration before refresh starts | Stopped scheduler can still miss deadlines |
| **Key scale** | Refreshes only keys actually in use | Should not schedule millions of unnecessary keys individually |

**Refresh-on-access** is sensible for **high-hotness** data: right after the soft threshold, a GET is almost certain to arrive.

**Scheduled refresh** fits a **small, intentional set**: exchange rates needed across endpoints, critical configs, popular dashboard snapshots, and scheduled-access data. Never spin up millions of independent timers in one JVM for all cache keys without controlling memory and recovery.

### Notes on Distributed Scheduler Implementation

With 20 API instances where every node runs a "refresh hot keys every 40 seconds" job, you could trigger **20 source reads for the same key**. You need:

1. Clear **work ownership** or a queue/coordinator to coalesce.
2. Timeouts and handling for worker crashes.
3. Spread execution times with jitter/backoff.
4. Never write an old copy after a newer refresh has already completed.
5. Measure refresh success rate, missed schedules, concurrent jobs, and source QPS.

**A schedule is only an optimization mechanism**, not proof of correctness. If refresh fails to finish before the hard deadline, the read path must still obey the hard policy.

## 8. Caffeine: `refreshAfterWrite` vs. `expireAfterWrite`

Caffeine offers two related settings with **different functions**:

- `refreshAfterWrite(Duration)`: after an interval from write, **an eligible read** can trigger refreshing the entry via the loader. While refresh runs, readers may continue seeing the old value per cache semantics.
- `expireAfterWrite(Duration)`: the entry is considered expired after an interval from write/update per policy; once expired, it is not served as a normal valid cache hit.

### Java Example

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, VersionedProduct> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(40))
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build(key -> authoritativeReader.loadVersionedProduct(key));
```

With the `LoadingCache` above, a `get(key)` after 40 seconds can start an **asynchronous refresh** via the loader/executor mechanism while returning the existing value if still permitted. `expireAfterWrite(60s)` bounds entry usage time relative to Caffeine write/update.

**Details to understand accurately:**

1. **`refreshAfterWrite` does not fire automatically at second 40.** Refresh is typically **triggered by access after the threshold**; with no accesses, no refresh runs merely due to elapsed time.
2. **`refreshAfterWrite` is not `expireAfterWrite`.** With refresh alone and no expiration, an entry could continue being served when refresh fails per cache semantics; you need a separate freshness policy.
3. **A successful refresh is a cache write/update.** Expiration timing may restart; that matches hard freshness from **a sufficiently fresh source read** only if the loader truly verified the content from the required source.
4. **An in-flight refresh is not guaranteed to beat the hard deadline.** When an entry expires and a new request arrives, check loader/cache outcome; the app must never assume refresh already finished.
5. **Loader errors must be observed.** Add metrics/tracing for refresh failures; never assume Caffeine always refreshes successfully.
6. **Each JVM has its own cache.** `refreshAfterWrite` on instance A does not refresh Caffeine on B; a single hot key can cause multiple source loads cluster-wide.
7. **Cache expiry and business freshness are two levels.** A copy just fetched from a lagging replica has cache age near 0 yet is still older than primary.

`VersionedProduct` and `authoritativeReader` are hypothetical application types. The code illustrates cache construction; executor setup, timeouts, loaders, exceptions, authorization, and serialization must be completed for real deployment.

### When Should Refresh Be Triggered Proactively?

If the app knows a key is hot and wants to start before the next GET, Caffeine provides a refresh API on `LoadingCache`. However, calling refresh from a scheduler must bound **key count, concurrency, timeouts, and versions**—never call unconditionally in bulk.

A sound rule of thumb is **proactively refresh only keys in a known hot list or with clear access demand**. For rarely read keys, reloading every 40 seconds **increases** source load instead of reducing it.

## 9. Redis Does Not Have Built-In Refresh-on-Read Like Caffeine

Redis provides key expirations such as:

```redis
SET catalog:product:t:A:id:p-42 "{\"revision\":47,\"payload\":{\"name\":\"Backpack\"}}" EX 60
TTL catalog:product:t:A:id:p-42
PTTL catalog:product:t:A:id:p-42
```

`EX 60` sets a key expiration. A normal `GET` **does not trigger reading PostgreSQL or refreshing the value** when 20 seconds of TTL remain. To separate **refresh eligibility** from **expiration deadline**, the application must build a policy/worker outside Redis.

Example application-managed envelope:

```json
{
  "kind": "FOUND",
  "schemaVersion": 3,
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "refreshEligibleAt": "2026-12-05T03:00:40Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "id": "p-42",
    "name": "Backpack"
  }
}
```

GET path when an entry exists:

1. **Authenticate and authorize** the caller before using results that may depend on tenant/actor.
2. Read the value from Redis and verify `schemaVersion`, key scope, and deadlines.
3. If `refreshEligibleAt` has not passed, return the entry if the freshness policy allows.
4. If past the soft threshold but before the hard deadline, **attempt to claim refresh ownership** and continue the request per stale-while-revalidate policy.
5. If past the hard deadline, **do not return the old copy**; wait with a timeout for a valid refresh or reload from an authoritative source.
6. When refresh succeeds, write **atomically with a version guard** and an appropriate new TTL; never let a stale worker overwrite a newer version.

This is **application-layer logic**, not a feature of the Redis `GET` command.

### A Note on Physical Key TTL

If the Redis entry uses `EX 60`, the key can disappear right at the hard deadline, **even while a refresh is running**. That is reasonable when hard policy forbids serving the old copy. If you need to keep metadata for a bounded stale branch, **separate logical deadlines from physical retention time**, and never treat key existence as proof it is still servable.

However, storing physical keys longer than the hard deadline carries a risk: **every reader must check the deadline**, including other code paths or older app versions. If some services simply `GET` and return the raw payload, they may serve expired data. Under strict requirements, design boundaries so policy cannot be bypassed accidentally.

## 10. Redis Pseudocode: Electing One Leader to Refresh

A practical coordination pattern for a hot key is **single-flight**, limiting how many workers read the source past the soft threshold:

```python
def get_product(actor, tenant_id, product_id):
    authorize_read(actor, tenant_id, product_id)
    key = make_cache_key(tenant_id, product_id)

    entry = read_and_validate_cache_entry(key)
    now = trusted_now()

    if entry and now < entry.hard_expires_at:
        if now >= entry.refresh_eligible_at:
            try_start_refresh_once(key, entry.source_revision)
        return entry.payload

    # Old copy is no longer servable under hard policy.
    # May join an in-flight refresh, but must enforce timeout and
    # recheck version/deadline after refresh finishes.
    newer = wait_or_load_authoritative(key, timeout_ms=1500)
    if newer is None:
        raise ServiceUnavailable()
    return newer.payload
```

This pseudocode describes only **read-path decision logic**. `try_start_refresh_once` and `wait_or_load_authoritative` must be implemented with timeouts, follower limits, sufficiently fresh source reads, and version checks.

A coordinator can use a short-lived Redis lock:

```redis
SET refresh-lock:{t-A:p-42} "unique-owner-token" NX PX 3000
```

When the leader finishes, delete the lock only if **the owner token matches**, using an appropriate atomic command/script. Never use unconditional `DEL`: the old lock may have expired and been acquired by another worker.

**Locks alone do not solve data ordering.** If leader A slows down past the lock TTL, leader B can load revision 48 and write first; A arriving late with revision 47 can still regress the cache if the cache put lacks CAS/fencing. Use source revisions, generations, or equivalent guarantees matching your consistency commitment.

### Followers Should Not Wait Forever

If thousands of requests hit the soft threshold simultaneously:

- **One leader** attempts the refresh.
- **Followers inside the soft window** can serve the old copy if still within the hard deadline and permitted by business rules.
- **Followers past the hard deadline** wait only up to a timeout, or load from the source under load limits.
- When the leader fails, use retry/backoff and circuit breakers; do not let every follower immediately become a new leader.

A Redis lock with too short a TTL can expire while the load is still running; too long a TTL makes followers wait too long after a leader crash. Size lock TTLs from observed load distributions and always preserve a recovery path.

## 11. Spring Cache: Annotations Do Not Define Two Thresholds Automatically

`@Cacheable` typically describes cache lookup and load-on-miss behavior:

```java
@Service
public class ProductViewService {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productViewV3",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

**This code is an illustrative skeleton**, needing imports, constructor, and concrete DTO/repository types. `@Cacheable` **does not have standard `refreshAfter` and `hardExpireAfter` attributes** applicable uniformly across all providers. You typically need:

- With **Caffeine**: configure a `LoadingCache` with a real loader, or a dedicated Caffeine cache service when refresh-on-access is needed.
- With **Redis/Spring Cache**: configure TTL on the cache region and add a separate refresh layer if soft thresholds, metadata, and coalescing are required.
- Across multiple providers: enforce policy at the application layer so nobody assumes `@Cacheable` has identical refresh semantics across backends.

Do not simply add `refreshAfterWrite` to a cache config and assume `@Cacheable` refreshes automatically if the provider/cache manager does not construct a **loading cache with a loader**. Check how `CacheManager`, `CacheLoader`, and your library version are wired.

### Proxy and Authorization Pitfalls

`@Cacheable` can return a cache hit **without executing the method body**. Therefore:

- Actor/tenant authorization checks must sit in a **layer that always executes before cache access**.
- Keys must include `tenantId`, ID, and every dimension affecting the result; avoid two tenants sharing one value due to under-scoped keys.
- Calling a `@Cacheable` method inside the same bean (self-invocation) typically bypasses the Spring proxy and skips caching.
- `@CachePut` rewriting a result can accidentally **reset the TTL** of a value not revalidated against an appropriate source.
- `@CacheEvict` invalidates on events; it is **not equivalent** to refresh and does not automatically ensure execution occurs after DB commit.

**Name components clearly:** `readForDisplayWithCache()`, `refreshFromPrimary()`, and `invalidateAfterCommit()` make consistency intent clearer to readers than one do-it-all method.

## 12. Business Freshness Differs from Cache Age

Separating refresh from expiration helps preserve hit rate, yet may still miss a **freshness SLO**.

Consider:

```text
T=0s   Cache loads product rev 47
T=5s   DB commits product rev 48
T=40s  Refresh starts (if a request arrives)
T=45s  Refresh completes, loads rev 48
```

From T=5 to T=45, an API can serve rev 47 even though hard expiration has not arrived. If the business requires "all changes visible within at most 10 seconds," a 40s soft / 60s hard policy **is not enough** via TTL alone.

You must combine:

- **Post-commit invalidation:** delete/mark invalid related keys when the source changes.
- **CDC/events** when changes can originate from multiple writers; measure end-to-end lag from commit to consumer.
- **Read-after-write or `minRevision`** for requests needing fresh data immediately after writes.
- **Reading from a sufficiently fresh source:** replica lag can return old versions even when cache refreshes.
- **Hard age guards** to prevent an entry copied across tiers from being extended forever without source confirmation.

**Never call soft TTL "maximum time data can be stale."** Soft TTL only marks when **refresh attempts become permitted**. Actual staleness relative to the source also depends on data changes and invalidation.

## 13. Dangerous Race: Old Refresh Overwriting a Newer Value

Separating refresh and expiration can increase asynchronous loads. Without write-ordering control, a slow task can overwrite a newer version.

```mermaid
sequenceDiagram
    participant A as Refresh A
    participant DB as Database
    participant W as Writer
    participant B as Refresh B
    participant C as Cache
    A->>DB: Read at snapshot rev=47
    DB-->>A: rev=47
    W->>DB: Commit rev=48
    W->>C: Invalidate key
    B->>DB: Read rev=48
    DB-->>B: rev=48
    B->>C: put rev=48
    A->>C: put rev=47 (arrives late)
    Note over C: Cache regresses if put is unconditional
```

**Mitigation:** accept a new candidate only if it satisfies the cache's version policy. A suggested API:

```java
public interface VersionedCache<K, V> {
    Optional<VersionedValue<V>> get(K key);
    PutOutcome putIfFresh(K key, VersionedValue<V> candidate);
    void advanceFloorAndInvalidate(K key, long committedRevision);
}
```

- `putIfFresh` uses an **atomic compare-and-write** at the provider—not two separate `GET` and `SET` commands.
- `advanceFloorAndInvalidate` keeps a **minimum revision floor** after source commits, blocking old refreshes from writing into empty keys.
- In Redis, use Lua/`WATCH` appropriately; multiple keys in Redis Cluster must share a hash slot if accessed by one multi-key script.
- In Caffeine, `asMap().compute` protects **a single instance**, but does not coordinate cluster-wide.
- For DELETEs, you may need a tombstone revision so stale results do not "resurrect" the entity.
- When replicas lag, refreshes from a replica can receive lower revisions; do not bump `validatedAt` and extend deadlines merely because a read happened.

**Limitation:** CAS prevents regression against **known** versions, but does not automatically know about commits not yet delivered by CDC/consumers. Nor does it fix old responses already constructed and about to be returned. To guarantee minimum response versions, readers must check against the consistency contract.

## 14. Multi-Tier Caches: Do Not Double the Lifetime of an Old Copy

A common architecture:

```text
API -> Caffeine L1 (refresh at 10s, expire at 20s)
    -> Redis L2 (soft threshold 40s, hard TTL 60s)
    -> PostgreSQL
```

If an L1 expires at second 20 and re-reads **the same rev 47** from L2, L1 might store it and start a fresh 20-second TTL. When L2 expires at second 60, L1 can still hold rev 47 **if it just copied it before L2 expired**.

Example:

```text
T=0s   L2 receives rev=47 from DB
T=19s  L1 loads rev=47 from L2
T=38s  L1 expires; reloads rev=47 from L2
T=57s  L1 expires; reloads rev=47 from L2
T=60s  L2 expires
T=76s  L1 can still return rev=47 if checking only L1 TTL
```

**L1 TTL=20s and L2 TTL=60s do not mean the old copy vanishes at second 60.**

The fix is carrying **the deadline from source validation**:

```json
{
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": { "id": "p-42" }
}
```

When L1 receives the old copy at second 57, it may still cache it to save Redis GETs, but **must not serve it after second 60**, or must set remaining expiry to at most 3 seconds with a safety margin. Only if L1 receives a newer copy **validated from the source** at second 55 does the new entry carry a deadline from that new validation.

### Clock Skew Across Machines

- Within **one JVM**, a monotonic clock/ticker is suitable for measuring TTL durations.
- Metadata timestamps exchanged across nodes generally use a common wall-clock convention, but must account for **clock skew** and transit delay.
- Never pass `System.nanoTime()` from JVM A to JVM B to compare against B's clock.
- For strict hard freshness, include safety margins or stronger verification than blindly trusting client-supplied timestamps.

Thus, **reloading cache from a lower tier** does not mean **source data has been revalidated**.

## 15. TTL Jitter, Hot Keys, and Cache Stampedes

If a prewarm writes 50,000 keys at 10:00:00 with the same 60-second TTL, many keys can expire together at 10:01:00. Separating the refresh threshold spreads loads within the pre-expiry window, yet if **every key shares the exact same 40-second soft threshold**, refresh jobs can still pile up at second 40.

Spread intentionally:

```text
Max hard TTL: 60s
Randomized soft threshold: 38–48s
Remaining window to finish refresh: 12–22s
```

These are **examples**, not universal defaults. Jittering the soft threshold spreads trigger times; absent other hard freshness controls, you can also shorten effective TTL per policy. **Never add positive jitter past the committed hard deadline.**

### Single-Flight and Hotness-Based Admission

- For **hot keys**, many requests right after the soft threshold may try to start a refresh; at most **one task** should load as needed.
- For **cold keys**, background refresh is wasteful; prefer loading on demand rather than refreshing every key periodically.
- For **oversized values**, refresh consumes bandwidth/memory and can evict other hot data; admission control remains necessary.
- For **negative caches**, refreshing `NOT_FOUND` requires its own TTL and post-CREATE invalidation; never turn source errors into negative markers.

Jitter does not solve a **single hot key** receiving 20,000 GETs/s even while hitting. That is a Redis/network bottleneck; you may need Caffeine L1, read replicas with matching consistency, or different content distribution.

## 16. Controlling Refresh Failures and Backpressure

Asynchronous refresh helps latency, yet creates **off-request-path source load**. Unchecked, that load can overwhelm the source even when hit rates look healthy.

### Cases Requiring Explicit Policy

| Situation | Handling to Consider |
| --- | --- |
| Refresh triggered, DB times out | Keep old copy **only within allowed hard deadline**; retry with bounded backoff |
| Refresh runs past hard deadline | Stop serving old copy after deadline; requests wait with timeout or error |
| Redis fails writing refreshed copy | Do not claim cache is updated; read path may return freshly loaded result directly if freshness holds |
| Worker crashes mid-refresh | Lock/job ownership expires safely; followers have a recovery path |
| Multiple instances refresh same key | Distributed coalescing when worthwhile; never assume `@Cacheable(sync=true)` is cluster-wide |
| Refresh from stale replica | Check `sourceRevision`/generation, route to primary, or wait for replica catch-up |
| Invalidation event arrives during refresh | Version guard/floor stops stale copy from being written after invalidation |
| L1 fan-out event stream disconnects | TTL/hard deadline and reconnect handling; never assume all Caffeine nodes got evicted |
| Source overloaded by refresh jobs | Concurrency limit, bounded queue, timeouts, and hot-key prioritization |

### Never Retry Simultaneously in Bulk

Suppose 1,000 keys fail refresh and each retries 3 times immediately: load jumps from 1,000 to ~4,000 attempts. Use:

- **Exponential backoff with jitter** and a maximum attempt count.
- **Bulkheads/semaphores** capping concurrent DB refreshes.
- **Bounded queues**, dropping unneeded refresh jobs when full.
- **Circuit breakers** when the source is unhealthy, preventing unbounded queue growth.
- **Hot/critical key prioritization** instead of refreshing all keys equally.
- **Total timeouts** so locks, connections, or waiters are never held forever.

During a source outage, reference data may allow bounded stale fallback; for payments, inventory, or access decisions, **never continue using expired values for final decisions just because refresh failed**.

## 17. Designing Freshness Criteria and SLOs

Choosing "soft 40s, hard 60s" must come from **business requirements**, not just Redis latency.

Suppose a product owner requires:

> 99% of product description updates must become visible within at most 20 seconds of commit.

You must account for:

1. **Maximum cache age** since source validation.
2. **Change-reflection latency** from source commit until reads serve the new version.
3. **Refresh start time** vs. completion time.
4. **Replica read paths** and replication lag.
5. **Multiple cache tiers** and potential missed invalidations.
6. **Refresh/event failures** affecting the SLO.

Even with a 60-second hard TTL, a "visible within 20 seconds" SLO can be **violated** if the source changes right after a cache fill and no timely invalidation/refresh triggers.

### Example Latency Budget Allocation

A hypothetical design:

| Stage | Nominal Target |
| --- | ---: |
| Commit → invalidation event reaches consumer | 2 seconds |
| Consumer → Redis L2 + L1 fan-out | 1 second |
| Next request → load and validate new copy | 4 seconds |
| Variance, queuing, bounded retries | 3 seconds |
| **Total evaluation target** | **10 seconds** |

These numbers are **targets**, not guarantees. If reads hit a replica lagging by 25 seconds, these targets cannot be met via soft TTL and refresh alone.

A **hard deadline contract** also differs from a **probabilistic SLO**. To ensure "no response ever exceeds 60 seconds validation age," the GET path must check deadlines and reject expired copies across all fallback branches. To achieve "99% of changes visible within 20 seconds," measure **commit-to-visible** on real updates.

## 18. What to Measure to Prove Refresh Actually Helps

Do not measure only cache hit rate. A system can show a 99.9% hit rate while **refreshes fail continuously and stale copies are served** past desired bounds.

| Metric / Signal | Operational Question |
| --- | --- |
| `cache_refresh_trigger_total` by trigger type | Are refreshes triggered by GETs, schedulers, or invalidations? |
| `cache_refresh_started_total` and `refresh_completed_total` | How many tasks truly start vs. finish? |
| `cache_refresh_duration_seconds` p50/p95/p99 | Is the soft → hard window large enough under real load? |
| `cache_refresh_failure_total` by cause | DB timeout, deserialization, Redis write, or version conflict? |
| `cache_refresh_skipped_total` | Which keys are skipped due to active leader, expiry, or quota? |
| `refresh_inflight`, queue depth, waiter count | Is there risk of queuing/backlog overload? |
| **Age of served entries** | What age entries do users receive, and do any pass hard deadline? |
| `sourceRevision` gap / stale-read sampling | Did newly refreshed entries truly catch up with the source? |
| **Commit-to-visible lag** | How long until updates become visible to users? |
| L1 & L2 hit/miss; cache load QPS | Does refresh cut forced misses and DB load? |
| Redis CPU/network, Caffeine memory/eviction | Does background refresh add excessive cache overhead? |
| **Fallback/error after hard expiration** | How many requests wait or fail because refresh missed the deadline? |
| `cache_put_rejected_older_total` | How many stale refreshes were blocked by the version guard? |

### Measure All Three Intervals Accurately

```text
validatedAt  -> refreshStartedAt   : age until refresh begins
refreshStartedAt -> refreshDoneAt  : refresh execution duration
validatedAt  -> hardExpiresAt      : maximum lifetime of old copy
```

Measuring only `refreshStartedAt - validatedAt` hides when the new copy becomes available. Measuring only `refreshDoneAt - refreshStartedAt` hides how late the soft threshold was triggered. Track both **scheduler/trigger delay** and **load duration**.

**Never attach unbounded `tenantId`/`productId` values as metric labels.** Use cache region, trigger type, outcome, endpoint group, and bounded top-K sampling for hot keys; logging/tracing specific keys must obey authorization and sensitive-data rules.

## 19. Verification Cases to Write Before Implementation

| Scenario | Expected Outcome |
| --- | --- |
| GET at T=39s, soft=40s/hard=60s | Returns cache hit; no refresh required |
| GET at T=41s | One leader attempts refresh; request may get current copy within hard deadline |
| 1,000 concurrent GETs at T=41s | Coalescing prevents 1,000 duplicate loads |
| Refresh completes at T=50s | New copy verified/version-guarded; appropriate new TTL set |
| Refresh incomplete at T=60s | Old entry not served past hard deadline |
| Refresh fails at T=45s | Old copy used only up to hard deadline; bounded retry/backoff |
| No requests from T=40 to T=80 | Refresh-on-access does not run; GET at T=80 treated as miss/expired |
| Scheduled refresh worker crashes | Ownership recovery/retry occurs; hard deadline still enforced |
| Invalidate rev=48 arrives while refresh rev=47 finishes late | Rev=47 not resurrected if version floor advanced |
| Redis L2 holds rev=47, Caffeine L1 reloads | L1 does not extend `hardExpiresAt` of rev=47 |
| Read from lagging replica | Old copy not treated as "latest source" under consistency contract |
| Source failure past soft TTL | Clear degraded/error policy; timeout never cached as `NOT_FOUND` |
| 20 instances refresh same hot key | Source protected with distributed coalescing if needed |
| 50,000 keys hit soft refresh together | Jitter/backpressure keep source QPS and queues bounded |
| Oversized value after refresh | Admission control/bypass prevents exhausting heap/Redis |
| Spring `@Cacheable` with Caffeine without loader | Do not assume `refreshAfterWrite` works without a proper loading cache |
| Negative cache receives CREATE | Negative marker invalidated / does not mask new record past bound |
| Redis physical key survives past logical hard deadline | Every reader strictly rejects expired entry |
| Cache hit after actor loses permissions | Authorization still enforced at required boundary |

In tests, use a **controllable ticker/clock** or fake scheduler to simulate 39s, 40s, 59.9s, and 60s accurately instead of flaky long `Thread.sleep` calls. For races, use latches/barriers to **pause an old refresh** before cache put, execute commit + invalidation of the new version, and then resume the old refresh.

Do not verify only the API response: assert **source read count, actual refresh executions, deadline metadata, and final cached version**.

## 20. Exercise: Designing Refresh for a Hot Product Catalog

A catalog service has:

```text
Caffeine L1 across 12 API instances
Shared Redis L2
PostgreSQL primary + read replica

One product card:
  6,000 GETs/second cluster-wide
  4 KiB payload
  DB load time p50=80ms, p99=2,500ms
  Read replica occasionally lags 3s

Requirements:
  Entries must never be used > 60s from a sufficiently fresh source validation
  When price changes, 99% of changes must be visible within 10s
  Do not let thousands of concurrent misses overload the DB

Current state:
  Redis TTL = 60s
  Caffeine expireAfterAccess(30s)
  No early refresh and no L1 invalidation broadcast
```

Answer:

1. Why does L1's `expireAfterAccess(30s)` fail to enforce a 60-second age bound when a key is read continuously?
2. What **soft threshold** would you test if the hard TTL is 60s and DB load p99 is 2.5s? What additional latencies and safety margins must be subtracted?
3. If refresh-on-access starts at T=55s despite a soft threshold of T=40s, why is the remaining window too short?
4. Do Caffeine `refreshAfterWrite` and `expireAfterWrite` on L1 guarantee only one refresh runs cluster-wide?
5. For Redis L2, design `validatedAt`, `refreshEligibleAt`, `hardExpiresAt` metadata and read-path checks.
6. If a refresh started at T=48s fails past T=61s, may the API keep serving the old copy? How should it behave when this data is a **reference display price** vs. a **checkout price**?
7. After committing price rev=48, a refresh from a lagging replica returns rev=47 and tries to `SET`: what mechanism is needed?
8. Redis L2 was invalidated while 12 Caffeine L1 caches still hold old data: do you need fan-out, version checks, or what policy?
9. Which metrics prove early refresh reduces **miss latency and DB QPS** while meeting the 10s commit-to-visible target?
10. If 50,000 keys are prewarmed at the same time, how do you spread soft thresholds and bound refresh concurrency?

### Suggested Solution Approach

- **Separate concerns:** soft threshold only initiates renewal; hard deadline blocks old copies past 60s age; invalidation/version guards handle source updates separately.
- You can test **soft=45–50s, hard=60s** after measuring end-to-end refresh p99 and queue lag. These numbers **do not guarantee** every refresh finishes on time.
- For hot keys, Caffeine L1 cuts Redis GETs, yet each instance has its own loader/refresh; Redis L2 and **distributed single-flight when needed** reduce duplicate DB loads.
- Preserve source metadata when loading L1 from L2; never reset hard deadlines by copying an old version.
- Past the hard deadline, if authoritative data cannot be fetched, apply the error contract. Checkout prices must be verified at the authoritative source, never relying on stale cache.
- Track **commit-to-visible metrics**, not just cache hit rate or refresh start times.

### Pre-Rollout Design Checklist

- [ ] Defined soft refresh threshold, hard expiration deadline, and what resets each.
- [ ] Identified whether refresh-on-access or a scheduler starts refreshes and how late it can fire.
- [ ] Measured end-to-end refresh p95/p99 and scheduler lag, and sized a reasonable buffer window.
- [ ] Enforced hard deadline on every read path, including source-error fallbacks.
- [ ] Refreshes have single-flight, timeouts, retry/backoff, and source load caps.
- [ ] Do not load from a stale replica and extend source deadlines.
- [ ] Handled post-commit invalidation, CDC lag, and stale fills via version/generation as needed.
- [ ] Caffeine L1 does not reset the hard age of copies pulled from Redis L2.
- [ ] Separate policies exist for hot keys, cold keys, negative entries, and oversized entries.
- [ ] Measured refresh started/completed/failure, hard expiry fallbacks, hit/miss, DB QPS, p99 latency, and commit-to-visible.

## Conclusion

**Starting data refresh and disallowing old data usage are two separate points in time.** A **soft refresh threshold** lets the system re-read the source **before** expiration, cutting latency and curbing cache stampedes. A **hard expiration deadline** sets the boundary past which old copies must no longer be served per contract, even if refresh is slow or failing. For this separation to pay off, define **the actual trigger, buffer window, single-flight, timeouts, backpressure, and failure handling**. With Caffeine, understand `refreshAfterWrite` and `expireAfterWrite` accurately; with Redis and Spring Cache, build proper refresh mechanics rather than assuming TTLs trigger reloads automatically. Finally, **invalidation, source revisions, multi-tier caching, and replica lag** still govern correctness and user-visible freshness. Evaluate via **refresh latency, source QPS, hit/miss, p95/p99, and commit-to-visible**, not just the number of seconds in a TTL config.
