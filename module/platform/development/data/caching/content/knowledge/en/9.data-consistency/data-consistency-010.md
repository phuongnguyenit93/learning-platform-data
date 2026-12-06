# Evaluating the Limits of TTL for Consistency Guarantees

> **Chapter:** Data Consistency  
> **Module:** DATA_CACHING  
> **Focus:** Understand precisely what TTL can and cannot guarantee when source data changes; choose supporting mechanisms to reduce latency and origin load while honoring consistency contracts.

## Learning Objectives

After this lesson, you can:

1. Distinguish **cache entry expiration** from **data staleness bounds relative to the authoritative source**.
2. Explain why setting a short TTL does not automatically create **read-your-writes**, **monotonic reads**, **linearizability**, or strong consistency guarantees.
3. Analyze gaps caused by source updates, read replica lag, in-flight loads, multi-tier caching, refreshes, and stale fallbacks.
4. State the **minimum assumptions** required before inferring any staleness bound from TTL.
5. Design mechanisms combining TTL with invalidation, revisions/generations, read/write path controls, and source verification where needed.
6. Propose measurements and failure scenarios proving the system meets freshness contracts rather than merely watching hit rates.

## 1. TTL Is an Entry Lifecycle Policy, Not a Consistency Protocol

**TTL (time to live)** defines how long a cache entry is considered valid under **that cache's own expiration policy**. For example, an entry with `expire-after-write = 60s` may be served for up to 60 seconds from when it was written or updated, unless deleted or evicted earlier.

**Data consistency** governs the relationship between the value users observe, committed operations at the source, and the ordering of reads/writes. A system can obey TTL perfectly while still returning outdated data after the database changed.

Example:

```text
t = 0.0s     Cache loads product P, revision 10, TTL = 60s
t = 0.1s     DB commits product P, revision 11
t = 1.0s     User reads cache and receives revision 10
t = 59.9s    User may still receive revision 10
t = 60.0s    Entry expires under expire-after-write policy
```

From `t=0.1` to just before `t=60`, the stale copy can persist for nearly **59.9 seconds after commit** without any TTL violation.

**First takeaway:** TTL bounds the lifetime of *one copy*, without knowing the source has a new revision. You cannot deduce from "60-second TTL" that "every read after DB commit gets the new version" or "replicas will observe the same revision together."

## 2. Concepts Very Often Conflated

| Concept | Question answered | Does TTL guarantee it by itself? |
| --- | --- | --- |
| **Cache hit/miss** | Does a valid entry per cache policy exist for this key? | Determines time expiry, yet eviction/invalidation also apply |
| **Entry age** | How long has the entry been held since write/refresh? | Controllable depending on cache policy |
| **Source staleness** | How long has the returned value lagged behind a newer source version? | **Not guaranteed automatically** |
| **Read-after-write / read-your-writes** | Does a client that just wrote successfully see its own value on the next read? | **No** |
| **Monotonic reads** | Does a client avoid reading a revision lower than one already seen? | **No** |
| **Bounded staleness** | Are all returned values at most a specified duration stale? | Inferable only with additional assumptions or mechanisms |
| **Linearizability** | Do operations appear atomically ordered consistent with real time? | **No** |
| **Eventual consistency** | If updates stop, do copies eventually converge? | Can assist, yet depends on source, loaders, and recovery flow |

Important distinction between:

- **Entry within TTL:** the cache confirms its local copy has not reached expiration time.
- **Entry still accurate vs. source:** the value belongs to a version permitted by the business contract.
- **Entry usable for decisions:** additionally requires authorization, transaction context, source identity, and tight freshness.

A cache hit proves only that lookup found an entry under provider semantics; it proves none of the three conditions above.

## 3. Consistency Models: Choose Requirements Before Picking TTLs

### 3.1. Eventual Consistency

The system permits stale reads temporarily after updates, yet when writes stop and sync channels keep working, copies are expected to converge toward the new state.

TTL **can help** expire old copies, provided loaders eventually load current data. However, a loader repeatedly reading stale data from a lagging read replica or another cache tier can prolong staleness.

### 3.2. Bounded Staleness

Business specifies: after a new version commits, old values may be served for at most `S` seconds. This constrains **the served result**, not merely when entries expire.

If the bound is 5 seconds, a bare 30-second TTL cannot prove compliance. You need reliable invalidation, source version checks, or dedicated fallback reads when freshness cannot be proved.

### 3.3. Read-Your-Writes

A user updates a product name and immediately reads it back. They must see the saved name or a newer version. If the read path hits an un-invalidated cache, they can see the prior version for the entire TTL duration.

Requires mechanisms like session minimum revisions, post-write source reads, controlled cache updates, or routing reads to sources meeting the minimum version.

### 3.4. Monotonic Reads

A client that saw revision 12 must not see revision 11 on a subsequent read. If two cache replicas hold different versions, switching instances can regress revisions even while **both caches remain within TTL**.

Monotonic reads require clients/gateways to preserve or transmit minimum revisions, or readers to share a unified versioning scheme. Per-instance TTLs do not achieve this.

### 3.5. Linearizable / Strong Consistency

For finalizing orders or adjusting quotas, all operations must obey authoritative source constraints and proper read/write ordering. This cannot be achieved merely by shrinking TTL from 60 seconds to 1 second or a few milliseconds.

**Practice:** state minimum conditions per data type. "Needs consistency" is too vague to serve as a design criterion.

## 4. Two Timelines: Entry Age vs. Post-Commit Staleness

Suppose:

- `t_fill`: when the cache receives version v1.
- `t_commit`: when the source commits v2.
- `T`: TTL of v1 measured from `t_fill`.
- `t_expire = t_fill + T`: when v1 expires in an ideal single-tier model.

If `t_fill ≤ t_commit < t_expire`, the duration v1 **can continue being served after commit** is:

\[
S_{\text{after-commit}}
\lesssim \max(0,\ t_{\text{expire}}-t_{\text{commit}})
\]

For instance, `t_fill=0`, `t_commit=0.1s`, `T=60s` yields:

\[
S_{\text{after-commit}}\lesssim 59.9s
\]

This formula is only an **upper bound in an ideal model**: a single cache tier, cache never re-extends TTL for v1, refills read the current version at the source, no stale fallbacks, no read replica lag, and no races writing old values back.

### Why State Assumptions Explicitly?

If a loader fetches v1 from a read replica even after primary committed v2, then refills the cache at `t=60s` with a 60s TTL, v1 persists further. The 59.9s bound above **no longer holds**.

If L1 fetches v1 from L2 right before L2 expires and grants a fresh TTL, v1's lifetime stretches further. If refreshes return stale data on source errors without bounds, v1 can be served far beyond the stated TTL.

A calculation is meaningful for consistency only when its assumptions are verified across **the entire read path**.

## 5. Minimum Assumptions for TTL to Bound Staleness

In a simplified single-tier model, a TTL `T` helps bound how long old versions are used after an update only when **all** of these assumptions hold simultaneously:

1. On initial population, the loader reads a valid version from an authoritative source.
2. TTL is measured from load/write, never extended by normal reads (`expire-after-write`).
3. After TTL expires, the cache **never serves v1 as fresh**, even in fallbacks.
4. Every post-commit load receives at least the committed version; no read replica lag or stale snapshots.
5. No late write/refresh/in-flight loader puts v1 back after expiration.
6. No other cache tier grants a fresh TTL to the same v1 in a way that extends staleness.
7. Commit milestones and staleness measurements are defined properly, without host clock skew breaking assumptions.
8. Keys include every actual dependency; no variants are missed due to tenant, locale, permissions, or aggregation.

If any assumption fails, TTL stops providing an upper bound on **source staleness**. Systems may still keep small TTLs as a last-resort safety net, without claiming a consistency guarantee unless the remaining assumptions are verified.

### Counterexample: Cache Re-Granting TTL

```text
t = 0       Redis L2 stores v1, TTL 60s
t = 0.1     DB commits v2
t = 59      Caffeine L1 misses, reads v1 from Redis
            and grants a fresh 60s TTL in L1
t = 60      Redis L2 expires v1
t = 118     Caffeine L1 still returns v1
t = 119     Caffeine L1 finally expires
```

Even though each tier's TTL is just 60 seconds, v1 can be returned nearly **119 seconds from initial load**, i.e., nearly **118.9 seconds after v2 committed**.

## 6. TTL Boundaries Are Not Commit Boundaries

TTL typically anchors to cache events:

- First `put`.
- Entry `update`.
- Last access under `expire-after-access`.
- Refresh completion.
- Client sending `EXPIRE/PEXPIRE` or equivalent API calls.

Meanwhile, data contracts typically anchor to:

- Successful DB transaction commit.
- Snapshot publication.
- Pricing rule activation.
- User completing a write operation.
- An algorithm/dataset version taking effect.

These two sets of anchors can diverge significantly. Identify which anchor governs **correctness of the result**, and build mechanisms around that anchor.

### Do Not Confuse Physical Deletion with Stopping Service

Redis uses lazy expiration / periodic background sweeps, and Caffeine cleans memory structures asynchronously after an entry expires. An entry not yet physically freed cannot necessarily be looked up as fresh. Serving-age checks must rely on **lookup semantics**, not raw key counts or memory usage.

## 7. TTL Does Not React When the DB Changes: The Write Path Matters

One of the most common inconsistency sources is **dual-write**:

```mermaid
sequenceDiagram
    participant Client as Client
    participant Service as Write Service
    participant DB as Database
    participant Cache as Redis/Caffeine
    Client->>Service: Update product
    Service->>DB: COMMIT revision 12
    DB-->>Service: Success
    Service->>Cache: Invalidate/put new entry
    Note over Service,Cache: Cache call may fail or time out
    Service-->>Client: Response must reflect true status
```

If DB commit succeeds while the cache update fails, TTL lets the stale entry vanish *after a while*—only if loader and cache-tier assumptions hold. It does not immediately fix the skew, nor turn DB and cache operations into one atomic transaction.

### Ways to Reduce Risk

- **Post-commit invalidation:** delete affected keys once source data has committed. Never invalidate too early and let loaders refill uncommitted data.
- **Reliable outbox/events:** store event-emission intent in the same source transaction; consumers retry to repair caches if out-of-transaction sync fails.
- **Version-aware caches:** permit entries only from valid revisions; reject regressive updates.
- **Read fallback:** if cache cannot be proved synced, read source or return a contract-compliant error.
- **Lag measurement:** track time from commit until critical read paths stop returning old versions.

**No single step guarantees every replica sees the new value on time.** End-to-end design and fault-injection testing are required.

## 8. Races Among Cache Misses, TTL, and Invalidation

Scenario:

1. Request A misses cache, starts reading v1.
2. Writer B commits v2, then invalidates the key.
3. Loader A receives v1, writes v1 into cache with a **brand-new TTL**.
4. Request C reads cache and sees v1 even though update v2 committed.

```mermaid
sequenceDiagram
    participant A as Reader A
    participant Cache as Cache
    participant DB as DB
    participant B as Writer B
    A->>Cache: Cache miss
    A->>DB: Read v1
    B->>DB: Commit v2
    B->>Cache: Invalidate
    DB-->>A: Returns v1 after delay
    A->>Cache: Put v1, fresh TTL
    Note over Cache: Stale copy returns with reset TTL
```

This shows why a finite TTL **does not eliminate races** and can even open a fresh staleness window when an old loader puts back.

### Fences to Consider

- Keys include `entityRevision` or `datasetGeneration`, with readers picking the active version from a trusted source.
- Check version/generation before publishing; discard stale loads if no longer current.
- Redis/Caffeine use conditional updates or managed tokens; separate `GET version → SET` steps are not atomic enough.
- Guard **every population path**: write-through, cache-aside loaders, async refreshes, scheduled jobs, event consumers.
- Test completion orderings: old loaders finishing after new writers, out-of-order events, late retries.

A subtle point: checking `revision >= cache revision` is insufficient if the cache **is empty** due to eviction. Then an old loader can write into the empty slot. Preventing that strictly requires knowing a trusted *minimum generation/revision* from the source or another reliable marker, not merely the entry's current value.

## 9. Multi-Tier Caching Widens the Scope Requiring Guarantees

A common architecture:

```text
API instance A -> Caffeine L1 (A) -\
API instance B -> Caffeine L1 (B) --+--> Redis L2 --> PostgreSQL
API instance C -> Caffeine L1 (C) -/
```

Each L1 has its own TTL; Redis has its own expiry; PostgreSQL holds the committed version. Setting `L1 TTL = 10s` and `L2 TTL = 10s` does not mean data is stale for at most 10 seconds, because tiers can **refill from one another at different times**.

### Proper Coordination Mechanisms

1. L1 must not **re-grant a full validity period** to a near-expiring L2 value if staleness bounds are measured from original load age.
2. Propagate `loadedAt/deadline` or remaining TTL using a verifiable standard, setting L1 TTL to the lesser of local budget and remaining budget.
3. All tiers must receive invalidations or use sufficiently reliable versions/generations.
4. Instances disconnected from events need resync mechanisms or must stop serving unverifiable entries.
5. For data needing accuracy at decision time, bypass L1/L2 whenever constraints are unmet.

**Note:** remaining TTL reported by Redis reflects only entry age in Redis. It does not prove the DB hasn't changed; hence TTL propagation **is insufficient** for read-after-write or linearizability.

## 10. Refresh and Stale Fallbacks Can Exceed Stated TTL

Distinguish three milestones:

- **Freshness threshold:** when an entry becomes eligible for refresh.
- **Expiration deadline:** when an entry can no longer be used as fresh.
- **Maximum stale deadline:** under stale-while-revalidate / stale-if-error, how long old copies may still be served.

For example, a cache declares `refreshAfterWrite = 30s`, yet the loader fails for 10 minutes. If the provider/app keeps serving the old value on refresh failures, "30 seconds" **is no longer a staleness bound**.

A valid contract must align:

```text
fresh_ttl = 30s
stale_grace = 15s
absolute_max_stale_from_source_commit = 5s  # if business requires
```

These three values **are not mutually compatible on their own**: if the source changes right after cache fill, permitting a 15-second stale grace breaks a 5-second limit. The read path must inspect source versions or forbid staleness past business thresholds. This illustrative config highlights that independent limits must be cross-checked.

### When There Is No Stale Copy

A **cold miss** cannot serve stale from an entry that doesn't exist. You must wait for the source, return an explicit business fallback, or error. Never equate "asynchronous refresh" with "the API always responds fast."

## 11. Read Replica Lag and Non-Authoritative Read Sources

Many systems route writes to a primary DB and reads to read replicas to shed load. When replicas lag, caches can refill **old versions after TTL expires**:

```text
t=0        Primary DB commits revision 12
t=5        Cache key revision 11 expires TTL
t=5.1      Loader reads replica, replica only has revision 11
t=5.2      Cache sets a fresh 60s TTL for revision 11
t=50       Readers keep seeing revision 11
```

No TTL adjustment fixes loading from a source that hasn't reached the needed version.

For read-your-writes or bounded staleness, you can:

- Route post-write reads to the primary or replicas confirmed caught up to the needed revision/LSN.
- Pass minimum acceptable revisions from writes to read requests.
- Refuse to populate cache if the read data falls below a known minimum version.
- Use properly versioned immutable snapshots when computing derived results.

**Never** infer "we got the latest data" from "cache miss then database read" when the database has multiple copies or the read path can read an old snapshot.

## 12. TTL Cannot Fix Keys Missing Dependencies

Suppose a catalog API varies by tenant and locale, yet the key is only:

```text
catalog:categories:vi-VN
```

Two different tenants share the same key despite differing payloads. Even a 1-second TTL can let tenant A read tenant B's catalog during that second; that is an **identity/authorization bug**, not mere staleness.

The proper key must include every dimension altering the output:

```text
catalog:categories:{tenantId}:{locale}:{projectionVersion}
```

For computed results also depending on `rulesVersion`, `algorithmVersion`, dataset snapshot, timezone, or permissions, include those factors as well.

Even with right keys, if an update to `category_translation` does not invalidate cached lists, TTL acts only as a *fallback expiry*. You need dependency maps or proper versioning to know **which keys are affected**.

## 13. Negative Caching and DELETEs Expose TTL Limits

Negative caches store "not found" results to avoid repeatedly hitting the source:

```text
t=0     GET product P -> DB 404 -> cache NOT_FOUND TTL 30s
t=1     INSERT product P -> DB commits
t=2     GET product P -> cache returns NOT_FOUND
```

TTL works exactly as configured, yet the result disagrees with new data. When an entity is created, invalidate the corresponding negative entry or use proper versions/generations.

Similarly, after DELETE:

1. Cache holds product revision 10.
2. DB commits DELETE revision 11.
3. Cache hasn't received invalidation so still returns old product.
4. A loader fetching revision 10 can complete after DELETE and recreate the stale entry with a fresh TTL.

### Tombstones and Versions

Tombstones carrying deletion revisions detect older updates and refuse to restore deleted items. Yet tombstones also have TTLs/lifecycles. If a tombstone expires while a very late old event arrives, comparing only against current cache entries can still be bypassed. Strict prevention requires a trusted source revision/generation or verified upper bounds on all jobs/replays.

Never treat negative caching as a substitute for authorization checks. `403 Forbidden` responses depend on user/permissions and must not be cached in shared keys lacking authorization scope.

## 14. Strong Consistency Cannot Be "Bought" with Near-Zero TTLs

Shrinking TTL from 30 seconds to 1 second can shrink stale windows **under suitable conditions**. Simultaneously:

- Cache hit rate usually drops.
- Origin DB/API absorbs more miss traffic.
- Hot keys can trigger cache stampedes.
- Read paths can still fetch stale copies from lagging replicas.
- Clock skew, stale fallbacks, and loader races remain.
- Almost no caching benefit remains if every request reloads.

**TTL = 0** is sometimes used by apps to express "bypass cache," yet SDK/provider semantics vary; never blindly pass `0` to every Redis/SDK command expecting uniform behavior. When direct source reads are needed, build an **explicit bypass path**.

For payment quota checks, correctness may demand atomic DB operations/transactions or authoritative source services. Even a 100 ms TTL cache can hold a stale snapshot at the exact decision moment.

## 15. Decision Tree: Is TTL Alone Enough?

```mermaid
flowchart TD
    A["Identify data type and read operation"] --> B{"Must reads immediately reflect own/recent writes?"}
    B -- "Yes" --> C["Ensure read-your-writes / authoritative reads"]
    B -- "No" --> D{"Is there a post-commit staleness bound?"}
    D -- "Yes" --> E["Use version checks / event invalidation / bypass when unsure"]
    D -- "No, eventual allowed" --> F["TTL can be part of strategy"]
    C --> G["Choose transactions, revisions, authoritative sources"]
    E --> H["Inspect all cache tiers, loaders, and replicas"]
    F --> I["Measure hit rate, staleness, and origin load"]
    G --> J["Test failures, measure SLOs, state constraints"]
    H --> J
    I --> J
```

Suggested decision table:

| Need | Bare TTL | Mechanisms to consider |
| --- | --- | --- |
| Rarely changing catalog, minutes of staleness OK | May suffice if all assumptions hold and desync isn't hazardous | TTL + monitor source/loads; add invalidation if needed |
| Config update must appear within 5 seconds | **Insufficient to guarantee** | Outbox/events + versions + fallback/lag checks |
| User who edited profile must see changes on reload | **No** | Read-your-writes via min revision / bypass / read routing |
| Reads must never regress revision | **No** | Monotonic revision tokens / session guarantees |
| Finalizing orders based on stock/limits | **No** | Transactions / checks at authoritative source |
| Computations over immutable snapshots | TTL mainly manages capacity | Keys carry dataset/algorithm version; proper eviction/admission |
| Cache solely accelerating public pages, brief skew tolerated | May fit | Bounded TTL, no improper re-granting across tiers |

## 16. Designing TTL Together with Revisions/Versions

One approach lets the source increment a monotonic `revision` on every change. Cached entries store:

```json
{
  "tenantId": "t42",
  "productId": "p17",
  "revision": 29,
  "projectionVersion": "product-v3",
  "payload": {
    "name": "Work Desk"
  }
}
```

The read path can accept a **minimumRevision** from session/request or an authoritative version index:

```text
GET product(t42,p17), minimumRevision=29

cache hit revision 28 -> reject, read valid source
cache hit revision 29 -> usable if other conditions met
cache miss             -> load from source and verify
```

For read-your-writes, the client's `minimumRevision` proves the lowest version allowed to return. It does not prove cached revision 29 is **globally latest** if the source already moved to 30 unbeknownst to the client.

### Beware Reading `currentRevision` from a Cache

If `currentRevision` also lives in a TTL cache, it can go stale just like primary data. Tight commitments require trusted minimum version sources or dedicated age/snapshot rules. "Putting versions in keys" reduces collisions yet fails if readers pick an old version from a stale pointer.

### Protecting Puts and Refreshes

Redis may require an **atomic revision-check-and-update** via CAS/scripts matching your storage schema. Caffeine can use conditional updates on the cache/underlying map. Never build:

```text
GET revision
if newRevision >= oldRevision:
    SET value
```

as two non-atomic operations assuming old writers won't overwrite new writers. Another writer can interleave between GET and SET.

**Note:** if the cache is empty, comparing only against the current entry won't block a loader holding an old snapshot. You need trusted fencing tokens/generations, or source verification before and during publication per real consistency needs.

## 17. Designing Post-Commit Writes: TTL as a Fallback Layer

A common architecture:

```mermaid
sequenceDiagram
    participant Client as Client
    participant App as Service
    participant DB as DB
    participant Outbox as Outbox/Consumer
    participant Cache as Cache
    Client->>App: Update entity
    App->>DB: Transaction: update entity + event
    DB-->>App: Commit revision 30
    App-->>Client: Write result per contract
    Outbox->>Cache: Invalidate/publish revision 30
    Cache-->>Outbox: ACK/Retry
    Note over Cache: TTL still bounds remaining entry lifetime
```

**Points to verify:**

1. Events are written in the same DB transaction if preventing event loss on post-commit crashes.
2. Consumers handle duplicates, retries, and out-of-order revisions; outbox does not imply instant processing.
3. If a replica misses invalidation, its read path needs bounded staleness or resync mechanisms.
4. Plan for Redis errors: DB commit may still be valid even if cache update failed. APIs must never falsely claim the DB transaction rolled back.
5. TTL provides only *eventual self-expiration*, not post-commit skew resolution.

When testing the write path, simulate DB commit succeeding while Redis times out, consumers stop, events reorder, and loaders finish late.

## 18. Caffeine, Redis, and Spring Cache View TTL Differently

### 18.1. Caffeine Inside the JVM

Caffeine lets you set expire-after-write or expire-after-access:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();
```

`ProductKey` and `ProductDto` are hypothetical domain types. This config bounds entry age **in the current JVM**, without syncing revisions across other replicas after updates. `expireAfterAccess` can keep hot keys alive longer because every valid access resets the idle timer; avoid treating it as a "hard 30-second limit after source update."

For correctness-sensitive data, integrate invalidation/versioning rather than merely raising or lowering local TTLs.

### 18.2. Network-Shared Redis

Example Redis commands:

```redis
SET product:t42:p17 "serialized-value-v29" PX 30000
PTTL product:t42:p17
```

`PX 30000` sets a relative 30,000 ms lifetime as managed by Redis. It **does not** tie TTL to DB commits or verify payload freshness. `PTTL` only reports remaining key lifetime on Redis at inspection time, not whether it matches the newest revision.

Redis expiration has its own physical mechanics; `TTL/PTTL = -1` means the key exists with no expiry, `-2` means key does not exist. Keys lacking TTLs can accumulate very stale data without invalidation. Even though Redis is shared across app replicas, separate Caffeine L1s can still go stale.

### 18.3. Spring Cache

Spring Cache abstractions `@Cacheable`, `@CachePut`, and `@CacheEvict` wire lookup/update/invalidation, yet **do not create atomic transactions** between DB and Redis or sync instances immediately on DB commit.

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductDto findProduct(
    String tenantId, String productId, String locale
) {
    return repository.loadProduct(tenantId, productId, locale);
}
```

This is an illustrative method. Keys must include all parameters determining output; `repository` and DTOs are app-defined. Physical TTL is governed by `CacheManager`/provider, not `@Cacheable`.

Notably, placing `@Transactional` alongside `@CacheEvict` on one method **is not enough** to assume cache eviction always runs after DB commit: verify advisor order, proxies, and config. For reliable post-commit control, use intentional transaction synchronization or outbox mechanisms.

## 19. Timing Model Combining Events and TTL

A system has:

- Redis TTL 60 seconds.
- Invalidation events expected to finish in 2 seconds.
- L1 Caffeine TTL 10 seconds, subscribed to events.
- Primary DB as authoritative source.

Assuming event delivery works and all L1s receive notifications, real staleness may stay near event lag, **not 60 seconds**.

Yet when events fail:

- Redis may hold old entries up to its expiry.
- L1s may hold old entries up to their own expiry.
- L1s may refill from stale Redis and re-grant time unless deadline propagation exists.
- Source replica lag or old loaders can still introduce staleness past that point.

Therefore never state:

> "We have a 60s TTL and events usually arrive in 2s, so freshness within 2s is guaranteed."

Instead write:

> "While event delivery meets its SLO, we target updating caches within 2s; if events fail, read paths enforce mechanisms preventing serving past the committed freshness bound, verified via fault injection."

That is the difference between an **operational target** and a **consistency guarantee**.

## 20. Choosing Strategies by Data Type and Risk Level

| Data type | Risk on stale read | Approach |
| --- | --- | --- |
| UI category labels | Usually low | Suitable TTL, invalidation on change, monitor staleness |
| Product descriptions | Low to medium depending on content | TTL + events/versions if rapid updates needed |
| Pricing calculation rules | High when affecting amounts | Versioned rulesets, read proper snapshot, verify at decision point |
| Displayed price | Depends on policy and constraints | TTL OK for display; transaction step verifies source |
| Displayed inventory | May tolerate minor delay | Short TTL/events and mark as indicative |
| Inventory hold / checkout | High | Transactions/checks at authoritative source |
| Financial limits | Very high | Never use TTL as primary guarantee; proper transactional sync |
| Permission configuration | High due to unauthorized access risk | Versioned invalidations, check current permissions; fail closed if unverifiable |
| Computations on immutable snapshots | Often low if versions fixed | Keys carry snapshot/algorithm version; TTL mainly manages capacity |

These heuristics do not replace concrete requirements analysis. Product info becomes sensitive if it lists regulatory recalls—no longer low-risk "display-only" data.

## 21. Defining Freshness SLOs Instead of Just Configuring TTLs

Contracts must be measurable, for example:

> For 99.9% of committed config updates, no request across serving instances returns an older revision after 5 seconds; for the remaining 0.1%, read paths detect uncertainty and fall back to the authoritative source or return a defined error.

This is a **hypothetical SLO example** requiring business-owner approval. If the requirement is an absolute "never," 99.9% is insufficient and a different design is required.

Observation milestones:

1. `t_commit`: source transaction acknowledged committed, with new revision.
2. `t_event`: update/invalidation event emitted and received by consumer.
3. `t_cache_updated`: each cache tier reflects new state or old entry invalidated.
4. `t_last_stale_read`: last actual read returning an older revision.
5. `t_first_verified_fresh_read`: first verified read returning a valid revision.

A useful metric:

\[
\text{observed stale window} =
\max(0,\ t_{\text{last stale read}} - t_{\text{commit}})
\]

Measuring this accurately demands trusted clocks/timestamps, per-request tracing, and knowledge of source revisions; if wall clocks drift across nodes, use observation times from one authoritative system or strong revision comparison. Never subtract timestamps from NTP-drifted hosts and treat it as absolute proof.

### Recommended Metrics

| Suggested metric | What it shows |
| --- | --- |
| `cache_hit_total / cache_miss_total` | Lookup efficiency—**does not** prove values are right |
| `cache_stale_served_total` | Requests serving stale revisions per valid comparison |
| `cache_stale_age_seconds` | Age since source commit when reliable measurement exists |
| `cache_invalidation_lag_seconds` | Event lag reaching cache tiers |
| `cache_revision_mismatch_total` | Detected cache revision mismatches |
| `cache_load_after_commit_old_total` | Loaders loading old copies after a newer commit was known |
| `cache_refresh_error_total` | Failed refresh attempts |
| `cache_l1_l2_generation_gap` | Generation skew across tiers |
| `db_source_qps / read_replica_lag` | Origin load and replication lag affecting refills |
| `cache_expiration / eviction_total` | Entry lifecycle and capacity pressure |

Instrument these in your services or monitoring stack; do not assume Caffeine/Redis/Spring Cache emit them automatically. Avoid putting raw keys, emails, user IDs, or payloads into high-cardinality metric labels.

## 22. Testing Boundaries and Failures to Prove the Design

Do not write only "wait for TTL then cache miss" tests. Verify update ordering and distributed failure modes.

| Scenario | Simulation steps | Expectation under consistency requirement |
| --- | --- | --- |
| Source update right after cache fill | Put v1, commit v2 almost immediately | Never serve v1 past permitted staleness window |
| Update near expiry | Commit right as v1 is about to expire | Loader fetches valid version, never brings v1 back |
| DB commit succeeds, invalidation fails | Redis timeout / dropped event | Repair/bypass preserves contract, alerts fire |
| Old loader finishes late | Loader v1 starts, writer commits v2, loader finishes later | Version guard prevents writing v1 back |
| Two writers out of order | Commit v2 then v3, yet publish v3 before v2 | Cache never regresses from v3 to v2 |
| L1 refills from nearly expired L2 | L2 has only 1s left on v1, L1 sets fresh TTL | Never re-grants past stale budget |
| One replica misses event | Stop consumer on one JVM | Resync/version/bypass or violation detection works |
| Read replica lag | Primary v3, replica only v2 | Never caches v2 as fresh if min revision applies |
| Prolonged refresh failures | Simulate 10-minute source outage | Never serves stale past threshold if business forbids |
| Negative cache after INSERT | Cache 404, then insert record | Never keeps serving stale 404 outside contract |
| DELETE and old event replay | Delete revision 5, replay update revision 4 | Never recreates deleted record |
| Access permission change | Revoke permission in DB | Never uses stale cache to bypass authorization |
| Clock skew | App and Redis clocks differ | Never infers source age from unguarded timestamps |
| Redis eviction before TTL | Evict entry under capacity pressure | Miss reloads properly without producing bad data |

Use fake clocks/tickers for local TTL unit tests, yet **distributed consistency paths** require integration tests against real DB/Redis, multiple instances, timeouts, and fault injection. Unit tests with in-memory fake caches cannot prove Redis Cluster or Spring proxy behavior.

## 23. Practice Exercise: Shipping Fee Configuration

A system has this architecture:

- PostgreSQL primary for fee-rule updates.
- Read replica lagging up to 4 seconds normally, longer during incidents.
- Shared Redis L2, 60-second TTL.
- Three Java instances using Caffeine L1, 30-second TTL.
- A consumer emitting invalidation events after DB commit, though events can lag or drop.
- Business requires **all new fee calculations 5 seconds after commit to use the new `rulesVersion`**, otherwise reject/bypass per policy.
- The system needs to cut DB queries and maintain reasonable p95 latency.

### Questions

1. Why don't a 60s Redis TTL and 30s Caffeine TTL automatically guarantee the 5-second bound?
2. If an L1 misses and loads an old rule from Redis at second 59, how long might it retain the old version if it grants a fresh 30-second TTL?
3. Can read replica lag make the cache load old data **even after** TTL expires?
4. If invalidation events get lost, how can you detect or avoid serving overly stale `rulesVersion`s?
5. Are versioned keys enough if the `currentRulesVersion` pointer itself goes stale?
6. When a fee calculation finalizes an order, what extra verification step is needed?
7. Which metrics and fault injections prove the design meets freshness?

### Suggested Answers

- **Question 1:** TTL starts from entry load time and knows nothing of DB commits; multiple tiers can re-grant TTLs, events can drop, and read sources can lag.
- **Question 2:** If L1 loads old data at `t=59s` with a 30s TTL, it can retain it until nearly `t=89s` from the start (assuming no invalidation/refresh). Post-commit staleness depends on exact commit time.
- **Question 3:** Yes. A cache miss reading an unsynced replica can create a new entry holding an old revision with a brand-new TTL.
- **Question 4:** Use trusted revisions/generations, check min versions on read paths, monitor event lag, outbox repair, sampling/auditing, and bypass when exceeding limits.
- **Question 5:** No. Readers can choose the stale version itself. You need a way to obtain the current version reliably within the committed freshness bound.
- **Question 6:** Verify the authoritative rule or business-confirmed snapshot version before finalizing, per transaction contract; never rely solely on cache hits.
- **Question 7:** Measure from DB commit until the last read returning old rules across each instance; track stale-served, invalidation lag, revision mismatches, replica lag, source QPS, p95/p99 latency, and CPU/cache hits. Inject lost events, replica lag, late old loaders, Redis failures, and rolling restarts.

### Extension Exercise

Design two separate API paths:

- `GET /shipping/preview`: displays reference fee, tolerates 30 seconds stale.
- `POST /orders/confirm`: must never finalize using an outdated rule version.

Specify keys, TTLs, behavior on Redis failure, versioning mechanisms, and read sources for each endpoint. Both paths can share display cache data, yet **do not need the same consistency guarantees**.

## 24. Checklist Before Concluding TTL Is "Safe Enough"

- [ ] Defined authoritative source and when commits/snapshots take effect.
- [ ] Identified requirement as eventual, bounded staleness, read-your-writes, monotonic reads, or strong consistency.
- [ ] Distinguished entry age from how long caches serve old revisions after source updates.
- [ ] Listed all cache tiers and places where stale values can refill.
- [ ] Checked loader sources: primary, replicas, snapshots, or upstream caches.
- [ ] Designed invalidation events and recovery when events lag or drop.
- [ ] Guarded in-flight loaders/refreshes and out-of-order writers.
- [ ] If using versioned keys, ensured readers reliably learn current/min revisions.
- [ ] Handled negative caching, DELETE/tombstones, and aggregate dependencies.
- [ ] Separated fresh TTL policies from max-stale limits and refresh-failure behavior.
- [ ] Defined when to bypass cache or return errors to protect critical operations.
- [ ] Tested real Redis/Caffeine/Spring Cache behavior, not just mocked caches.
- [ ] Instrumented stale-served, stale age, invalidation lag, replica lag, hits/misses, and source QPS.
- [ ] Assessed costs of short TTLs: stampedes, CPU, bandwidth, DB connections, and evictions.
- [ ] Established quantitative acceptance criteria and rehearsed failure scenarios.

## Summary

**TTL specifies only how long an entry may remain valid under cache policy; it does not automatically keep data synchronized with the source.** An unexpired entry can go stale immediately after a DB commit. With multi-tier caching, read replica lag, failed refreshes, or late-finishing loaders, old versions can even be saved back with a brand-new TTL.

To offer meaningful consistency guarantees, start from **business freshness and consistency contracts**, then combine cache keys/versions, post-commit invalidation, reliable events/outbox, load/refresh fencing, read-your-writes, or authoritative source reads at critical decisions. TTL remains helpful for capacity and bounding entry age, yet actual stale age alongside latency and origin load must be measured to prove **DATA_CACHING** achieves efficiency without sacrificing correctness.
