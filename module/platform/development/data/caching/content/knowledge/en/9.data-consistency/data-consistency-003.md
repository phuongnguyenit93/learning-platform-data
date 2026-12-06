# Requiring Reads to Reflect the User's Own Recent Writes

> **Chapter:** Data Consistency  
> **Module:** DATA_CACHING

A user changes their display name to "An" and receives a **save successful** confirmation. Immediately afterward, the application navigates to the profile page, yet still displays the old name "Anh." The database may have committed properly; the discrepancy stems from a stale cache, a lagging read replica, or an un-updated search index. This issue is commonly called a violation of **read-your-writes consistency**.

In the **DATA_CACHING** module, caching is used to lower latency and data source load while keeping correctness, freshness, and capacity under control. This lesson focuses on a consistency requirement directly tied to user experience: **after the system acknowledges a successful write, subsequent reads within the same session scope must reflect that write or a newer state**. We will design this requirement across cache keys, TTL, eviction, invalidation, read replicas, Redis, Caffeine, Spring Cache, and observability.

## 1. Learning Objectives

After this lesson, you can:

1. Precisely define the **read-your-writes** (RYW) guarantee, its start point, and its scope of applicability.
2. Distinguish RYW from *eventual consistency*, *monotonic reads*, *strong/linearizable reads*, and write atomicity.
3. Point out where stale copies can be served: L1/L2 caches, replicas, materialized views, search indexes, CDNs, or the application layer.
4. Design ways to guarantee RYW: reading from primary, session versions/tokens, cache version checks, waiting for a replica milestone, or session overlays.
5. Understand why `@CacheEvict`, `@CachePut`, and TTL **alone are not** proof of RYW.
6. Test and monitor consistency alongside latency, memory, and origin load costs in deployment.

## 2. What Commitment Is Read-Your-Writes?

Suppose user `U` performs write `W` on object `X`. After the system **acknowledges that `W` has committed successfully**, every subsequent read by `U` within the **guaranteed session/context scope** must reflect `W` or a state **later in a valid write order**.

~~~text
T1  U sends PUT /profile          -> sets displayName = "An"
T2  Database commits version 12
T3  API returns 200 OK, version = 12
T4  U sends GET /profile

RYW requirement: GET at T4 must not return version 11,
which does not contain the change acknowledged at T3.
~~~

**Important note on "seeing what you just wrote":** if another user modifies the object after version 12 and version 13 commits, user `U` may read **version 13**. RYW does not require every subsequent read to keep returning the exact value written at version 12. It requires **not reading backward** to a state prior to the acknowledged write.

### Conditions That Must Be Defined in the Contract

- **Start point:** when is a write considered successful? Usually after durable commit at the authoritative source, not after enqueuing a command.
- **Scope:** one request, tab, login session, cross-device account, or system-wide? Classical RYW is a *session* guarantee; cross-device guarantees require sharing the user's write milestone across devices.
- **Data scope:** a single object, a set of attributes, or an aggregated query? Promising on a detail page is easier than promising that search results have already been indexed.
- **Fulfillment behavior:** return a sufficiently fresh version, **wait** for a replica to catch up, **fail over to primary**, or return a clear error if unachievable; it cannot default to returning arbitrary stale copies.
- **Duration:** if using a temporary post-write guarantee mechanism, describe when and why it can end; never let a temporary flag's TTL allow subsequent reads to regress.

A clear product requirement might be: "After a profile update returns 200 with version `v`, every profile GET from that login session must return version ≥ `v`; if cache/replica has not caught up, read from primary or report a temporary error, never returning a lower version."

## 3. Example of an RYW Violation Even When the Database Is Completely Correct

A simple architecture:

~~~text
Mobile/Web
   |
   v
Application instance
   |----> Caffeine L1 (local)
   |----> Redis L2 (shared)
   |----> Read replica
   |----> Primary database (writes)
~~~

Timeline:

~~~text
10:00:00.000  GET /profile -> Redis holds version 11 -> returns "Anh".
10:00:01.000  PUT /profile -> primary commits version 12, name "An".
10:00:01.030  PUT returns 200 OK.
10:00:01.040  GET /profile -> another instance hits Caffeine version 11.
10:00:01.050  GET returns "Anh" -> READ-YOUR-WRITES VIOLATION.
10:00:02.000  Invalidation event finally reaches that instance.
~~~

You can substitute Caffeine with stale Redis or read replica lag and observe the exact same symptom. A **cache hit** only means a copy still exists and is deemed valid by the provider under cache policy; it **does not prove** the copy contains the committed write.

Even if you update the database and `DEL` Redis, another L1 cache may still retain the entry. Even if both caches miss, a query to a **lagging read replica** can still return version 11 and repopulate the cache. Therefore you must inspect the read path **end-to-end**, not only the cache segment.

## 4. How RYW Differs from Related Consistency Levels

| Concept | Core meaning | Implication for caching |
| --- | --- | --- |
| **Eventual consistency** | When writes stop, copies tend to converge toward the same state. | Stale versions can still be read for some time after commit; **does not guarantee RYW**. |
| **Read-your-writes** | After an acknowledged write, the session does not read states **prior to its own write**. | Needs minimum write milestone and avoidance of insufficiently fresh copies. |
| **Monotonic reads** | Once a newer version is seen, the session does not read backward to an older version. | Useful across multiple replicas; can be combined with RYW. |
| **Monotonic writes** | Writes from the same session execute in a defined order. | Helps prevent later writes from applying earlier; does not guarantee reads by itself. |
| **Linearizable read/write** | All operations can be arranged in a single order respecting real time. | Stronger than RYW; system cost and constraints are typically higher. |
| **Atomic transaction** | Source changes commit together or not at all. | Does not imply L1/L2/replicas immediately read the new version. |

**RYW is weaker than linearizability.** It prioritizes the relationship between a **successful write and subsequent reads by the same user/session**. Other users may temporarily see old versions if the system does not promise a stronger guarantee. A system can support RYW on the profile page while providing only eventual consistency on search pages, as long as the contract makes that clear.

### How Do RYW and Monotonic Reads Work Together?

Suppose a session read version 15, then a read on another replica returns version 14. Even with no new write from the session, **monotonic reads** are violated. If the session just wrote version 16 and then reads version 14, **RYW is also violated**. A `minimumVisibleVersion` mechanism can track **max(read version, written version)** to enforce both; ensure those versions are genuinely comparable within the same data scope.

## 5. Version/Token: Knowing Whether a Copy Is Fresh Enough

A solid way to enforce RYW is tagging data and writes with a **monotonic version** issued by the authoritative source.

~~~json
{
  "id": 42,
  "displayName": "An",
  "version": 12
}
~~~

After updating, the API returns the committed version:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"displayName":"An","version":12}
~~~

The application tracks `minimumRequiredVersion = 12` for corresponding reads. On each cache/replica read:

~~~text
if cachedVersion >= minimumRequiredVersion:
    cache may be used if valid under other conditions
else:
    do not return stale cache; read a fresh-enough source or wait/error
~~~

**Version comparisons are only meaningful within the same version domain.** For example, `product:42.version=12` cannot be directly compared with `orders:900.version=12` to conclude the entire order report is fresh enough. For aggregated queries, you may need a **snapshot watermark**, log sequence position, group version, or version vector of the relevant sources.

### Who Generates and Trusts Versions?

Versions should be generated by a trusted write source (sequence, row version, commit position, or defined ordered identifier). Do not rely solely on `System.currentTimeMillis()` across multiple nodes to infer commit order: clock skew and timestamp resolution can break comparisons. If the client sends a minimum required version, the server must **bind the token to the session/object and validate integrity**; never trust an arbitrary string raised by the client itself.

### When There Are Multiple Writes

~~~text
U writes version 12 successfully.
U then writes version 13 successfully.
Session minimumRequiredVersion = max(12,13) = 13.
~~~

For the same object with monotonically increasing versions, the session must not use token 12 to read 12 again after 13 has been acknowledged. If multiple independent aggregates exist, track milestones per aggregate or use a commit watermark comparable across a broader scope.

## 6. Read Flow with a Version Barrier

~~~mermaid
flowchart TD
    A[GET after acknowledged write] --> B[Get session minimumRequiredVersion]
    B --> C[Check L1 / L2 cache]
    C --> D{Value fresh enough and valid?}
    D -->|Yes| E[Return cached value]
    D -->|No| F{Read replica reached version milestone?}
    F -->|Yes| G[Read replica / fresh-enough source]
    F -->|No or unknown| H[Read primary or wait for replica]
    H --> I{Result reflects required milestone?}
    G --> I
    I -->|Yes| J[Return data, cache if safe]
    I -->|No / timeout| K[Return retryable temporary error, do not return old version]
~~~

**Core point:** a request requiring `minVersion=12` **must not** take `version=11` from Redis and return "success" merely because the key's TTL hasn't expired. Cache entries must carry enough metadata for comparison or be bypassed on RYW read paths.

In a system with only a primary and no read replicas on the read path, reading the primary after a write commits may be the simplest option. Yet if the application layer checks a cache first, you must **bypass/validate the cache** so the request actually reaches the primary when needed.

### Write–Read Diagram with Token

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as API
    participant P as Primary DB
    participant C as Cache
    participant R as Read replica
    U->>API: PUT profile (name An)
    API->>P: UPDATE + COMMIT
    P-->>API: Version 12 committed
    API-->>U: 200 OK + token requiring version 12
    U->>API: GET profile + minVersion 12
    API->>C: GET profile
    C-->>API: Value version 11
    Note over API,C: Version 11 < 12, must not return
    API->>R: Has snapshot containing version 12?
    R-->>API: Uncertain / not caught up
    API->>P: SELECT profile
    P-->>API: Value version 12
    API-->>U: 200 OK, name An, version 12
~~~

This diagram shows an illustrative approach; depending on the database, knowing whether a replica "has reached version 12" may rely on replication position/watermark rather than checking a single row's version. Pick a signal reliable enough to avoid false positives.

## 7. Option A: Read Primary After Writing

Within a narrow scope, the easiest option to reason about is: **after a successful write, reads needing RYW go to the primary**, avoiding stale caches/replicas.

~~~text
PUT /profile
  -> primary commit succeeded
  -> return ACK with session write info

Subsequent GET /profile in session
  -> bypass old entry (if version insufficient)
  -> SELECT on primary
  -> return snapshot reflecting committed write
~~~

**Pros:** easy to guarantee on a single data source with proper read semantics; no waiting for replicas. **Cons:** increases primary traffic, latency, and cost; can create hot spots if all user requests bypass caches after writes.

### Notes on Transactions and Isolation

Writes must **commit before acknowledging success** per contract. A read request using a transaction snapshot that started **before** commit may still see old data depending on isolation. Ensure reads align with completed write order rather than assuming "every SELECT on primary always sees every write" across all snapshots.

### Sticky Reads or Session Routing?

An optimization can route relevant reads to the primary **for a post-write window** or until replicas catch up. However, a time window like "3 seconds after write" is a **heuristic**: replication lag can exceed 3 seconds. A hard RYW guarantee requires version/watermark conditions or reliable primary fallback, not just a clock.

## 8. Option B: Versioned Cache and Fresh-Enough Fallback

Cache values should carry versions so the application can decide usability:

~~~json
{
  "kind": "FOUND",
  "sourceVersion": 12,
  "value": {"id":42,"displayName":"An"}
}
~~~

A Java example using Caffeine, with a hypothetical repository returning snapshots from **primary**:

~~~java
record Versioned<T>(long version, T value) {}

final class ProfileReadService {
    private final Cache<String, Versioned<ProfileDto>> localCache;
    private final ProfileRepository primaryRepository;

    ProfileReadService(
            Cache<String, Versioned<ProfileDto>> localCache,
            ProfileRepository primaryRepository) {
        this.localCache = localCache;
        this.primaryRepository = primaryRepository;
    }

    ProfileDto read(
            String tenantId, long profileId, long minimumVersion) {
        String key = tenantId + ":profile:" + profileId;

        Versioned<ProfileDto> cached = localCache.getIfPresent(key);
        if (cached != null && cached.version() >= minimumVersion) {
            return cached.value();
        }

        // This route must genuinely hit the primary that committed the write.
        Versioned<ProfileDto> latest =
            primaryRepository.readCommittedVersion(tenantId, profileId);

        if (latest.version() < minimumVersion) {
            throw new ConsistencyUnavailableException(
                "Cannot satisfy read-your-writes yet");
        }

        // Simplest choice: return latest; avoid overwriting a newer cached version.
        return latest.value();
    }
}
~~~

**Code limitations:** this is an **illustrative read path**, not a complete production API. Repository/exception types are application-defined, `minimumVersion` must come from a trusted session/token state, and keys must include all context affecting results. The example **does not write the fallback result back to cache** to avoid a slow reader overwriting a newer version with an older one. If you want to cache it as well, you need an **atomic version compare-and-update** in the corresponding store.

### Why Reading Correctly Can Still Corrupt the Cache

~~~text
Reader A reads primary version 12 but has not SET cache yet.
Writer B commits version 13, SETs cache version 13.
Reader A finishes slowly, SETs cache version 12.

Result: cache is rolled back to version 12.
~~~

Checking `version >= minVersion` in request A alone does not protect the shared cache. You need write guards (atomic compare-and-set, fencing/generation, or writing only if no newer version exists), while also handling keys that were deleted or expired by TTL.

## 9. Option C: Write-Through or Updating Cache After Commit

After writing the source, the system can **update the cache with the new version**:

~~~text
1. Primary COMMIT profile version 12.
2. Update Redis key profile:42 = {version:12,...}.
3. Return ACK.
4. Subsequent GET hits Redis version 12.
~~~

This option can deliver good latency for hot keys, yet **updating the cache alone does not guarantee RYW**:

- If the cache update **fails**, the version 11 entry may remain.
- If Caffeine L1 exists on other instances, those instances still hold version 11.
- Two writers updating the cache **out of commit order** can regress the version.
- A loader fetching version 11 can `SET` after the version 12 invalidation/update.
- If the cached DTO spans multiple tables, the write result may exclude other derived changes.

Therefore, updating the cache is a way to **reduce stale-read probability and misses**, not a substitute for **version barrier** checks when RYW is a required commitment.

### What About Post-Commit Invalidation?

~~~text
Primary COMMIT version 12
-> DEL Redis profile:42
-> GET miss
-> Loader reads from read replica still at version 11
-> Caches version 11 again
~~~

Even when `DEL` runs properly, loading from a slow replica can refill the stale entry. Thus the post-invalidation flow still needs control over the **read source**, versions, and loader races.

## 10. Option D: Waiting for the Read Replica to Catch Up to the Write Milestone

Many systems separate read replicas to offload the primary. Replicas may lag by milliseconds or longer; a read right after a write can arrive before the replica applies the commit.

To preserve RYW while still utilizing replicas:

1. After commit, receive a **commit position/watermark** able to verify that a copy has applied the change.
2. When the session reads, check whether the target replica has advanced to **at least the required milestone**.
3. If the replica is fresh enough, read the replica and check the result per contract.
4. If not, **bounded wait** or route to primary; if still unsatisfied, return a retryable error **instead of stale data**.

~~~text
write acknowledged at log position LSN=500

Replica A replay position = 497 -> insufficient, do not use for RYW
Replica B replay position = 503 -> usable if visibility/snapshot
                                   and DB semantics are guaranteed
~~~

The `LSN=500` example is a logical illustration, not a universal API across all databases. PostgreSQL, MySQL, and others represent replication positions and visibility rules differently. A replica having "received bytes over the network" does not mean it has **applied and made readable** the commit; choose a signal matching the desired guarantee.

### Do Not Use Wall Clocks as the Sole Evidence

Rules like "sleep 100 ms then read replica" or "stick to primary for 5 seconds" can serve as best-effort optimizations under normal latency, **but do not prove RYW** when lag spikes abnormally. Use commit milestones and explicitly bounded fallback behavior if the requirement is a consistency SLA.

## 11. Option E: Session Overlay When the Pipeline Cannot Change Immediately

In some UIs, the system can hold the **just-written value in session state** and prefer returning it to the writer:

~~~text
U updates displayName = "An", write succeeds at version 12.
Session overlay for profile 42 = {version:12, displayName:"An"}.

GET profile 42:
  if cache/replica is still version 11:
     for session U only, may show overlay version 12
  if source is already version >= 12:
     drop overlay, use fresh version.
~~~

The benefit is good UI responsiveness right after writes while reducing waiting on replication. However, overlays suit **complete, scoped, easily verifiable values**, and do not automatically solve all derived queries.

**Warnings:**

- Do not treat an uncommitted overlay as if the database already committed it.
- If someone else wrote version 13, a version 12 overlay must not mask version 13 that the system already knows about.
- Do not leak user A's overlay to user B via a shared cache.
- When data spans multiple tables (price, promotions, inventory), assembling a payload solely from the edited field may miss other changes.
- For search/count screens, inserting one row into stale results can break sort order, pagination, and membership; use a separate contract or fall back to a fresh-enough source.
- Overlays must have TTL/cleanup and session isolation so they do not accumulate indefinitely.

Session overlays can help **read-your-own-result in the UI**, yet if the backend API promises RYW on every read, the backend must still verify data freshness or use an appropriate read path. Do not confuse "optimistic UI updates" with proof of server-side consistency.

## 12. Cache Keys, Login Sessions, and Access Permissions

A session needing to know "which version did I write" requires tracking for the **right user, right object, and right tenant**.

Example:

~~~text
cache:tenant:acme:profile:42                  -> shared value (if permissions allow)
session:abc:min-version:profile:42            -> RYW milestone for session abc
session:def:min-version:profile:42            -> different RYW milestone
~~~

**You do not necessarily need a separate copy of cached data per user.** You can keep a shared cached value with its version, while each session stores only the **minimum version milestone**. This avoids duplicating identical payloads.

However, security principles remain mandatory:

- Check permissions on the object **before returning data**, even on cache hits.
- Do not share `profile:42` if two tenants both have ID 42 with differing permissions/sources.
- Do not let clients raise/tamper with `minVersion` arbitrarily to induce unbounded primary load or access others' data.
- If a token carries the version, use an opaque or signed/context-bound token; avoid placing secrets inside readable token payloads.
- Upon logout or permission revocation, old session overlays/tokens must not bypass fresh permission checks.

**The same user across multiple devices** does not automatically have cross-device RYW if each device holds a local token. Account-wide guarantees require storing/syncing session watermarks per account and object or a compatible global milestone.

## 13. Handling Null, Not Found, and Object Deletion

Suppose a user creates product ID 900 and receives 201 Created. The cache previously held a negative cache:

~~~json
{"kind":"ABSENT","key":"product:900","knownVersion":5}
~~~

After creating product version 6, a GET from the same session **cannot keep returning 404 from the version 5 ABSENT entry**. Invalidate/write a sentinel or apply a version barrier to skip the stale negative result.

Conversely, after a user **deletes** a product, RYW requires subsequent reads to observe the **deleted** state. If a cache still holds `FOUND(product)` from an older version, returning that product is wrong. A tombstone mechanism can be used:

~~~json
{"kind":"DELETED","version":14}
~~~

A **tombstone** indicates a deletion occurred at a specific version; it differs from "cache key missing" and from timeouts. In a DB with per-row versions, design how tombstones are represented after DELETE (or use events/commit watermarks), because the deleted row no longer has a `row.version` to compare against.

States to separate clearly:

| State | Can satisfy RYW? |
| --- | --- |
| Cache miss | Unknown; must read source or use fresh-enough fallback. |
| `FOUND` with version ≥ required | Possibly, if permissions and data scope match. |
| `FOUND` with lower version | **No**; must bypass / load fresh enough. |
| Old `ABSENT` after creation | **No**; it is a stale negative cache. |
| `DELETED` with matching version after deletion | Possibly the correct result, depending on contract. |
| Timeout / cache error / DB error | Does not prove data absence; handle error explicitly. |

**Do not cache exceptions or timeouts as `ABSENT`.** A failed load provides no evidence about the latest content.

## 14. RYW with Lists, Search, and Aggregated Data

Reading a single versioned record is relatively straightforward; reading a list with `ORDER BY`, `LIMIT`, and filters is **much harder**.

For example, a user creates a product priced at 199,000 VND in category keyboard, then opens:

~~~sql
SELECT id, price
FROM products
WHERE tenant_id = 'acme'
  AND category = 'keyboard'
  AND active = TRUE
ORDER BY price ASC
LIMIT 20 OFFSET 0;
~~~

A stale cache result may **exclude the new product**. Checking only the versions of rows already inside the list does not prove the query saw that INSERT. Similarly:

- Changing price can alter **ordering** and push another row onto the next page.
- Changing category can move a record **out of the old group and into the new group**.
- Deleting an object can make **counts and pagination** wrong.
- A materialized view or search index can update slower than the primary even after the cache is deleted.

### Watermarks on Derived Results

When a system can track the commit milestone `L` through which an index/snapshot has applied changes, derived queries can carry metadata:

~~~json
{
  "queryKey": "tenant:acme:category:keyboard:page:1",
  "appliedThrough": 510,
  "items": [42, 7, 13]
}
~~~

If the user's write committed at `L=512`, a result with `appliedThrough=510` is **insufficient** to confirm RYW, even if the item list looks plausible. Wait until the view/index reaches at least 512 or query a source with a sufficiently fresh snapshot.

**Note:** the watermark must truly certify that all changes relevant to the query have been applied; a "higher" sequence number with missing prior events or an out-of-order index is **insufficient**. With multiple sources and partitions, per-partition watermarks or position vectors may be required rather than one global number.

## 15. Caffeine: Local Cache Does Not Share Write History Across Instances

Caffeine is fast because it stores data in-JVM. But with multiple instances:

~~~text
Instance A: Caffeine profile:42 version 11
Instance B: Caffeine profile:42 version 11

PUT goes through A -> DB commits version 12 -> A invalidates profile:42
Subsequent GET goes through B -> B still holds version 11
~~~

If the application has an RYW version barrier, B sees `cached.version=11 < minVersion=12` and **ignores the stale entry**. Relying solely on `invalidate` at A can violate RYW.

### Caffeine Pattern Carrying Version Metadata

~~~java
Cache<String, Versioned<ProfileDto>> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

// RYW read path: only return hits meeting the version.
Versioned<ProfileDto> cached = cache.getIfPresent(
    tenantId + ":profile:" + profileId);

if (cached != null && cached.version() >= minimumVersion) {
    return cached.value();
}

// If cache misses or version is too old, pick a source meeting the barrier.
return primaryRepository.readCommittedVersion(
    tenantId, profileId).value();
~~~

This abbreviated snippet **must add a version check on the primary result** before returning, as in Section 8; assuming the primary result is fresh enough is a premise of this example. In production implementations, centralize the logic inside a service rather than scattering read branches across controllers.

`expireAfterWrite` limits entry lifetime from cache write; `expireAfterAccess` can prolong stale retention under continuous reads. **Neither guarantees RYW**, because requests can arrive before expiration. Event-driven invalidation lowers risk, while a **version barrier** verifies at read-serving time.

## 16. Redis: Shared Cache Still Needs Version Checks

Redis lets multiple instances share one key, yet does not automatically keep it atomically synchronized with database transactions:

~~~redis
SET cache:tenant:acme:profile:42 \
  '{"version":11,"value":{"id":42,"displayName":"Anh"}}' EX 300

# After DB commits version 12, a GET may still return version 11.
GET cache:tenant:acme:profile:42
~~~

In the example, the backslash indicates line wrapping; when running real Redis CLI commands, place the `SET` on one line. A cache hit with `version=11` **must not be used** for a request carrying `minVersion=12`.

### Two Main Post-Write Operations

**Invalidate:** delete old entry after commit:

~~~redis
DEL cache:tenant:acme:profile:42
~~~

**Update:** replace with new entry:

~~~redis
SET cache:tenant:acme:profile:42 \
  '{"version":12,"value":{"id":42,"displayName":"An"}}' EX 300
~~~

These two commands express alternative strategies, not mandatory steps to run together. Both can fail after DB commit; callbacks or events can also arrive late. With multiple writers, a late `SET` of version 11 can overwrite version 12. To avoid regressing, use **atomic version-based compare-and-set** (e.g., a Redis Lua script checking version) or proper key generation/fencing.

Redis `MULTI/EXEC` cannot turn a **database commit and Redis SET/DEL** into one shared atomic transaction. When durable synchronization is required, transactional outbox/CDC with retries can help invalidation events eventually execute; **you still need an RYW-safe read path before the event is processed**.

### A Redis Cache Miss After Invalidation Is Not Enough

~~~text
PUT commits version 12
-> DEL Redis
-> GET Redis MISS
-> Loader reads read replica version 11
-> SET Redis version 11
-> Next GET may see stale data again
~~~

The fix lies in **selecting a sufficiently fresh read source and cache publication conditions**, not `DEL` alone.

## 17. Spring Cache: Annotations Are Tools, Not an RYW Contract

Spring Cache simplifies cache-aside with `@Cacheable`, `@CachePut`, and `@CacheEvict`. However, annotations **do not inherently understand "the minimum version the user just wrote."**

~~~java
@Service
public class ProfileService {
    private final ProfileRepository repository;

    public ProfileService(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "profiles", key = "#p0 + ':' + #p1")
    public ProfileDto read(String tenantId, Long profileId) {
        return repository.readReplica(tenantId, profileId);
    }

    @CacheEvict(cacheNames = "profiles", key = "#p0 + ':' + #p1")
    public void updateDisplayName(
            String tenantId, Long profileId, String name) {
        repository.updateDisplayName(tenantId, profileId, name);
    }
}
~~~

This is an **anti-pattern if treated as automatically guaranteeing RYW**. After eviction, the loader still reads a potentially lagging replica. With local Caffeine, other instances still hold the entry. When an outer transaction or proxy interceptor is involved, cache eviction can even run before the transaction commits; inspect the configuration carefully.

### Separating Services with an RYW Barrier

A clearer structure:

~~~text
ProfileCommandService:
    write primary in transaction
    commit succeeds
    return committedVersion / session token
    emit post-commit invalidation (outbox if durability needed)

ProfileReadService:
    receive validated requiredVersion
    read versioned cache entry
    if entry.version >= requiredVersion: may return
    if lower/miss: read primary or watermark-verified replica
    do not serve versions older than requiredVersion
~~~

You can use Spring `CacheManager` directly to inspect version metadata and decide fallbacks instead of relying solely on `@Cacheable`. If using `@Cacheable` on a separate read path, define how keys, conditions, and session versions affect cache lookup and avoid caching unbounded version variants.

**Note:** `@CachePut` always invokes the method and stores the result by key—useful when you have a fresh DTO, yet it does not solve transaction boundaries or races. `@CacheEvict` deletes entries by key, yet does not stop stale replicas from refilling. Under default Spring proxies, self-invocation bypasses annotations. For post-commit invalidation, use transaction-aware orchestration or `@TransactionalEventListener(AFTER_COMMIT)`; in-process listeners are not a crash-durable event delivery mechanism.

## 18. Race Conditions: Why a Fresh-Enough Copy Today Can Regress

A dangerous scenario is **stale repopulation**:

~~~text
T1  Reader A cache MISS, reads replica version 11 but hasn't written cache yet.
T2  Writer B commits version 12 on primary.
T3  B invalidates Redis/Caffeine.
T4  Reader A finishes slowly and SETs cache version 11.
T5  U who just wrote version 12 reads back via cached version 11.
~~~

With a version barrier, the read at T5 must **ignore** the stale entry. To also protect the shared cache from regressing, use versions/generations or publication coordination:

- **Version-aware read:** only return entries with high enough version.
- **Version-aware write:** do not replace a newer entry with a lower-version entry via atomic check-and-write.
- **Generation keys:** loaders write into the generation namespace read before loading; post-invalidation requests use a newer generation.
- **Read sufficiently fresh source:** if fallback hits a lagging replica, populating the cache can still be wrong.
- **Finite TTL:** limits how long stale entries linger, does not replace the barrier on an RYW read.

A reader checking `currentVersion` and then calling `SET` as two separate operations still races in between. When strong correctness is required, version comparison and writes must be coordinated atomically in the appropriate store; across multiple cache tiers, inspect each L1/L2 tier.

## 19. RYW in Multi-Region Systems and Network Failures

In multi-region architectures, write requests may go to the primary in region A, while the same session's next read is load-balanced to region B. Region B has caches/replicas with sync lag:

~~~text
Region A primary:  version 12 committed
Region B replica:  applied only up to version 11
Session U:         requires at least version 12
~~~

To preserve RYW, region B must **route** to where fresh-enough data lives, **wait** with bounded time for sync, or **return a retryable error** if unable to satisfy. Returning version 11 to lower latency is **explicitly trading away consistency**, no longer honoring the RYW commitment.

### Failures When Unsatisfiable

If the primary is temporarily unavailable and replicas haven't caught up, the service needs a policy:

1. Bound wait deadlines so requests do not hang indefinitely.
2. Report temporarily unable to guarantee consistency (e.g., a temporary service error per contract) and allow retries.
3. Do not mask errors as null, 404, or empty results when the source has not confirmed.
4. Measure requests failing RYW, the regions/replicas involved, and lag.
5. When forced to show stale data for UX, **explicitly label it best-effort/stale mode**, not an RYW success.

Timeout/fallback policies directly affect availability and latency. RYW is a **consistency requirement with a cost**, so it must be agreed upon per user journey and data type.

## 20. Testing Correctness with Real Concurrency Scenarios

### Test Matrix

| Scenario | Expected result |
| --- | --- |
| PUT commits version 12, immediate GET on same instance | Does not return version 11. |
| PUT via A, GET via instance B holding Caffeine version 11 | B ignores version 11 or reads fresh-enough source. |
| Redis holds version 11 after commit 12 | Does not serve entry 11 to session with minVersion 12. |
| Redis DEL completes, read replica still at version 11 | Does not populate/return version 11 for RYW-requiring reads. |
| Replica confirmed applied through commit 12 | May read replica if snapshot and query satisfy requirements. |
| Session writes version 12 then 13 | Minimum milestone rises to 13, no reading backward. |
| Another user commits version 14 | May read 14; RYW does not require freezing at 13. |
| Old reader SETs version 11 after version 12 update | Does not return 11 to RYW session; protects cache from stale write-backs if needed. |
| Create object after negative cache `ABSENT` | Does not return stale 404 to the creator. |
| Delete object after cached `FOUND` | Does not return old object to the deleter. |
| List query from lagging materialized view | Does not claim new row is included until watermark is reached. |
| Session switches devices | Per contract: token/version is synced or guarantee is scoped per device. |
| Primary/replica cannot reach required version | Returns explicit error/fallback, does not treat stale as valid. |
| User lacks permission on object | Does not bypass authorization via version token. |

### Creating Controlled Race Scenarios

In integration tests, use latches/barriers or latency-simulating proxies to force ordering:

~~~text
1. Seed cache with version 11.
2. Hold read replica at version 11.
3. PUT from session U, commit version 12; wait for ACK.
4. Immediately GET via another instance still holding Caffeine version 11.
5. Verify response.version >= 12 or intentional consistency error.
6. Let replica catch up to 12; GET again must succeed.
7. Make slow reader write version 11 after commit 12; verify anti-regression protection.
~~~

To test the contract properly, verify **commit and ACK truly occurred** before starting the read. A read running concurrently **before the write finishes** can have different semantics; do not use it to claim an RYW violation if the contract applies only to reads after an acknowledged write.

## 21. Operational Metrics and Strategy Selection

| Metric | Purpose |
| --- | --- |
| `ryw_required_reads_total` | Number of requests carrying a minVersion/watermark requirement. |
| `ryw_cache_rejected_stale_total` | Cache hits skipped because version was too low. |
| `ryw_primary_fallback_total` | Requests forced to fall back to primary for freshness. |
| `ryw_replica_wait_duration` | p50/p95/p99 wait time for replicas to catch up. |
| `ryw_unavailable_total` | Requests unable to satisfy RYW within deadline. |
| `cache_hit/miss` and `source_load_total` | Cache efficiency and source load changes. |
| `replication_lag` or applied watermark | Lag of read replicas/indexes per datastore semantics. |
| `commit_to_invalidation_lag` | Delay from commit to cache mutation. |
| `stale_response_incidents` | Actual occurrences of returning stale data violating contract. |
| API read/write p50/p95/p99 | Assesses latency impact of barriers/fallbacks. |
| Cache memory/eviction, invalidation rate | Measures cost of multi-versions, generation keys, and miss waves. |

Do not use raw user IDs, tokens, or high-cardinality cache keys as metric labels. Aggregate by service, API group, source type, region, and fallback strategy; logs containing identifiers for investigations must be protected under data policies.

### Trade-Offs Among Options

| Option | Complexity | Latency/load trade-off | Suitable conditions |
| --- | --- | --- | --- |
| **Read primary for post-write reads** | Low–medium | Increases read QPS/latency on primary | Few reads require RYW, clear object scope, primary handles load. |
| **Cache version + minVersion** | Medium | Keeps fast hits when fresh enough; falls back on stale | Reliable source versions and per-key contracts. |
| **Replica watermark + wait/fallback** | Medium–high | Offloads primary, yet may have to wait | Database exposes verifiable commit positions/replica state. |
| **Update cache after commit** | Medium | Reduces misses, yet must handle stale overwrites and errors | Hot keys, fresh DTO readily available; combine with barrier for hard guarantees. |
| **Session overlay** | Medium | Fast UI feedback, costs session state | Simple read cases, acknowledged values, limited scope. |
| **Generation/snapshot version for queries** | High | More keys or reloads when generation changes | Lists/search/materialized views with trusted watermarks. |

Do not choose a solution based solely on hit rate. A cache with a 99% hit rate that returns stale versions right after a user saves successfully **fails the RYW requirement**.

## 22. Case Exercises

### A. Profile Renamed Yet Page Still Shows Old Name

PUT profile commits version 20, then immediate GET lands on an instance with Caffeine version 19. TTL still has 10 minutes left. May the cache hit be returned? Propose one guarantee mechanism.

**Hint:** no, if the session requires `minVersion=20`. Check the version, ignore entry 19, and read the primary or a replica at the milestone; also invalidate/update the cache after commit to reduce future fallbacks.

### B. Redis Deleted the Cache, Yet the User Still Sees Old Data

After commit, the service successfully calls Redis `DEL`. The next GET misses and the loader reads a read replica lagging by 2 seconds. Why can RYW still be violated?

**Hint:** a cache miss does not prove the replica is fresh enough. The loader must check watermarks/versions or read the primary; otherwise stale data gets re-cached.

### C. Product Version vs. Report Version

A user just created order version 10, while the revenue summary page has `version=12`. Can you conclude the report already includes the new order?

**Hint:** no, if the two versions belong to different domains. You need a snapshot/report watermark certifying the order commit has been applied to the aggregated result.

### D. Two People Update Concurrently

U writes `active=true` at version 30. User V writes `active=false` at version 31 afterward. U performs GET and sees version 31. Is RYW violated?

**Hint:** no; state 31 is newer and can supersede the choice at 30. RYW does not guarantee "my last value will never be modified by anyone else."

### E. Waiting Fixed Milliseconds Then Reading Replica

The system always does `sleep(100ms)` after PUT then GETs the replica. Why is this best-effort, not an RYW guarantee?

**Hint:** replication lag can exceed 100 ms under heavy load or network issues. You need commit watermark satisfaction or primary fallback.

### F. Object Deleted Yet Cache Still Returns FOUND

After a successful DELETE at version 40, another cache still holds `FOUND(version=39)`. How should RYW represent this case?

**Hint:** must not return the old FOUND; check version and read a fresh-enough source or use a trusted tombstone/deletion watermark. Do not equate cache miss with "deleted."

## 23. Pre-Release Checklist

- [ ] Contract clearly defines **after commit ACK**, session scope, read types, and object types requiring RYW.
- [ ] Write responses provide trusted version/commit position or server stores session milestones.
- [ ] Cache entries carry comparison metadata or have a reliable bypass path.
- [ ] Sessions track `max` of acknowledged versions within the same version domain; milestones never decrease.
- [ ] Cache keys, tokens, and permission checks properly isolate tenants/users.
- [ ] Read replicas/indexes expose a "freshly applied" signal rather than relying solely on fixed wait timers.
- [ ] Primary fallback / bounded wait / retryable error exists, **never silently returning stale data** when the contract requires RYW.
- [ ] Post-commit invalidation/cache updates accept that events can be delayed or lost without outbox/CDC.
- [ ] Protections exist against stale repopulation or version-aware reads when loaders are slow.
- [ ] Negative caches, nulls, DELETEs, and missing-record cases are handled with versions/snapshots.
- [ ] For derived queries, watermarks exist or the exact guarantee scope is stated accurately.
- [ ] Tested across multiple instances, replica lag, crashes, cache timeouts, and concurrent races.
- [ ] Instrumented RYW reads, stale cache rejections, primary fallbacks, replica waits, and actual violations.
- [ ] Hit rate/TTL/capacity are tuned only after freshness and correctness requirements are settled.

## Summary

**Read-your-writes consistency** requires that **after an acknowledged write, a user does not read a state preceding their own write** within the committed session/object scope. L1/L2 caches, Redis, read replicas, and search indexes can all expose stale versions even after the primary has committed. TTL, `@CacheEvict`, `@CachePut`, and `DEL` help reduce staleness but **are not consistency proofs**. Reliable enforcement techniques include **reading primary when needed, maintaining per-session minVersion/commit watermarks, checking cache versions, waiting for fresh-enough replicas, or returning explicit errors when unachievable**. Derived data requires checking snapshots and query membership, not merely versions of existing rows. Good designs measure **RYW fulfillment rates, fallbacks, latency, origin load, and stale incidents**, retaining caching benefits without trading away the user experience of immediately seeing what they just saved.
