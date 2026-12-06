# Using Data Versions to Block Overwrites by Stale Results

Caches generally cut response times and reads against the primary store. Yet under concurrent requests, **the completion order of cache operations does not necessarily match the order data changed at the source**. A request that started early can read old data, run slowly, and write to the cache **after** another request already obtained a newer version. If the cache simply lets "last `SET` wins," it can **roll back from fresh data to stale data**.

This lesson belongs to the **Data Consistency** chapter of the **DATA_CACHING** module. Its focus is using **monotonically increasing data versions** (*monotonic version/revision*), conditional write checks (*compare-and-set*, CAS), and **minimum version milestones** (*version floor/fencing*) to stop an older result from overwriting a newer one. It ties into cache keys, TTL, eviction, invalidation, stampede protection, distributed Redis, Caffeine, and Spring Cache. The goal remains lowering latency and origin load while keeping **correctness, freshness, and capacity** within business limits.

## 1. The "Late Stale Result" Bug: Problem to Solve

Consider a product whose version increments whenever its data changes:

```text
PostgreSQL:
  tenant-A / product-42 / price=250000 / revision=11

Redis:
  product:v3:t:tenant-A:id:product-42 -> absent
```

Two reads `R1` and `R2` happen closely together. An update transaction `W` interleaves between them:

```mermaid
sequenceDiagram
    participant R1 as Reader R1 (slow)
    participant W as Writer W
    participant DB as PostgreSQL
    participant R2 as Reader R2 (fast)
    participant C as Redis
    R1->>DB: SELECT product-42
    DB-->>R1: price=250000, rev=11
    W->>DB: UPDATE price=240000, rev=12; COMMIT
    W->>C: Invalidate key
    R2->>DB: SELECT product-42
    DB-->>R2: price=240000, rev=12
    R2->>C: SET rev=12
    R1->>C: SET rev=11 (arrives late)
    Note over C: Cache rolled back from rev=12 to rev=11
```

If both requests issue unconditional `SET`s, later users may see 250,000 VND even though the source already committed 240,000 VND. This is **stale fill / stale overwrite**. A post-commit `DEL` is not enough because `R1` can write the stale copy **after the delete**.

Similar issues appear in:

- Multiple CDC/event consumers processing update events out of order.
- Background cache refreshes finishing later than another refresh.
- Redis or Caffeine receiving writes from multiple instances with varying network latency.
- An API reading from a lagging read replica and caching the stale data.
- Retries of an old request arriving after a newer request.
- Delete/restore transactions causing `NOT_FOUND` markers or old records to be written back.

**Desired invariant for an object:** once the cache knows of a newer version, an operation carrying an older version **must not replace the newer value**.

## 2. Distinguishing Three Consistency Goals

Not every system needs the same guarantee level:

| Goal | Meaning | How cache versioning helps |
| --- | --- | --- |
| **No regression inside cache** | Cache holding revision 12 must not accept revision 11 again | Compare versions before writing, executed **atomically** |
| **No resurrection after invalidation** | Once revision 12 is known committed, a rev 11 reader must not refill even if key is empty | Requires active **version floor / tombstone / generation** |
| **Always read the source's latest version** | Every GET after commit sees at least the new version | Cache CAS **is insufficient**: event lag, replica lag, old cache hits, in-flight requests, and permissions still matter |

For instance, a CDC consumer may not yet know the DB moved to rev 12; if the cache still holds rev 11, comparing versions **only against the cached value** cannot detect that the source changed. Version guards protect **update order already known to the cache**, without instantly syncing every commit.

For finalizing prices, inventory, money transfers, or permission revocations, final decisions need an appropriate authoritative mechanism, not solely a versioned cache key.

## 3. Where Do Comparable Versions Come From?

Versions must reflect the **meaningful change order of the data itself**. Common sources:

| Versioning approach | Pros | Limitations |
| --- | --- | --- |
| `revision BIGINT` column incremented in update transaction | Compares updates **to the same entity**, supports optimistic locking | Must enforce increments and manage deletes/restores |
| Aggregate-wide version (order, tenant config) | One marker covering multiple tables/fields forming the cached value | Must increment whenever **any dependency** changes |
| Result-set generation/epoch | Invalidates list/search caches that are hard to enumerate per key | Often coarse-grained; can cool many keys and raise memory use |
| Source log position / LSN | Can aid sync/catch-up when CDC defines it clearly | Not automatically a monotonic DTO version across tables; awkward across sources |
| Kafka offset | Ordered within **one partition** | No global ordering across partitions/topics |
| `updated_at` timestamp | Easy to inspect | Collision-prone, finite precision, clock skew, does not guarantee commit order |
| Content hash | Detects differing payloads | Does not tell which version is **newer** |

**Prefer a monotonically increasing integer revision at the authoritative source**, scoped to the cached entity/aggregate. With multiple writers, do not increment an in-memory counter in the app; the source must enforce version changes transactionally.

### PostgreSQL Optimistic Locking Example

Suppose `(tenant_id, id)` identifies a product and `revision` is a positive integer. A conditional update:

```sql
UPDATE products
SET price_minor = :new_price,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id
  AND revision = :expected_revision
RETURNING revision;
```

If this returns **0 rows**, the expected version no longer matches or the record does not exist: the app must handle the conflict or re-read, **never falsely reporting success**. If it returns the new revision (e.g., 12), the post-commit invalidation event can carry that revision.

Revision increments must apply on **every relevant write path**. If a batch job modifies prices while skipping the revision bump, the cache loses any reliable signal to tell old from new.

### Sequence Numbers Do Not Equal Commit Order

A global sequence issuing numbers at transaction **start** does not necessarily match **commit** order when transactions run concurrently. Two transactions can receive numbers A, B yet commit in order B, A. Never treat "larger sequence value" as proof of newer data without verifying the domain's transaction/ordering contract.

Incrementing a version on **the updated row itself under locking / optimistic locking** makes the DB serialize updates to that row per the designed condition.

## 4. Wrapping Cached Values with Clear Metadata

Instead of storing raw DTOs, use an envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 12,
  "validatedAt": "2026-12-05T02:00:00Z",
  "payload": {
    "tenantId": "tenant-A",
    "productId": "product-42",
    "priceMinor": 240000,
    "currency": "VND"
  }
}
```

Distinguish:

- **`schemaVersion`:** deserialization format and value contract, **not** whether the record is fresh or stale.
- **`sourceRevision`:** source version recorded when building the payload, used to compare newer/older copies of **the same object and source contract**.
- **`validatedAt`:** when the payload was read/verified from a trusted source; helpful for bounding age, yet does not prove no changes occurred since.
- **`payload`:** returned data; still validate schema, tenant scope, and access permissions.

In multi-tenant caches, keys must be scoped:

```text
catalog:prod:productView:v3:t:tenant-A:id:product-42
catalog:prod:productView:v3:t:tenant-B:id:product-42
```

Two tenants sharing a `productId` must not share keys or revision floors. If results also depend on locale, actor, filters, or policy versions, include those dimensions in the cache contract.

**Do not compare revisions across different domains.** Revision 12 of `tenant-A/product-42` does not mean "newer than" revision 11 of another product. Likewise, bumping `schemaVersion` does not automatically advance `sourceRevision`.

## 5. Why "GET Version Then SET" Is Unsafe

An error-prone implementation:

```text
1. current = Redis.GET(key)
2. If incoming.revision >= current.revision then Redis.SET(key, incoming)
```

These are **two round trips**, so operations can interleave:

```mermaid
sequenceDiagram
    participant A as Worker A (rev 11)
    participant B as Worker B (rev 12)
    participant C as Redis
    A->>C: GET -> rev 10
    B->>C: GET -> rev 10
    B->>C: SET rev 12
    A->>C: SET rev 11
    Note over C: Both saw rev 10; old version writes last
```

This is a **time-of-check to time-of-use (TOCTOU)** bug. Checking the version and deciding whether to write must be **one atomic operation per relevant key/data scope**, for example:

- A Redis Lua script or `WATCH`/`MULTI`/`EXEC` transaction with proper retries.
- `ConcurrentHashMap.compute` / `Caffeine.asMap().compute` for a key **within one JVM**.
- Atomic compare-and-set primitives if offered by the storage/cache provider with clear contracts.
- Database row versions to produce authoritative source revisions.

**A mutex inside instance A does not protect instance B.** When Redis is shared across instances, enforce atomicity at Redis or a shared coordination point, not solely inside individual JVM memory.

## 6. Comparing Against Cached Payload Revision: Necessary but Insufficient

Suppose a key currently holds rev 12. A late task arrives with rev 11, and the conditional writer rejects rev 11:

```text
cache rev=12
candidate rev=11
=> reject; keep rev=12
```

This solves **direct overwrites**.

Now consider invalidation:

```text
T0  Reader R starts reading rev=11 from DB
T1  Writer commits rev=12
T2  Consumer deletes cache key (DEL)
T3  Reader R finishes and sees key missing
T4  Reader R SETs rev=11  => stale cache resurrected
```

If you only compare against **the currently stored value**, at T3 there is no stored value to compare with, so rev 11 gets accepted. Blocking this race requires retaining the fact: **"we already know this object is at least at revision 12"** even when the payload is deleted.

That is the role of a **version floor** or **tombstone/generation marker**.

### What Is a Version Floor?

```text
floorKey: t:tenant-A:p:product-42:floor -> 12
valueKey: t:tenant-A:p:product-42:data  -> present or absent
```

Rules:

1. Upon learning revision 12 committed, raise `floor` to **max(currentFloor, 12)**.
2. Delete payload if the payload carries a revision **lower than** floor.
3. When a reader tries to write payload revision 11, **reject** because `11 < floor=12`.
4. When a reader loads revision 12 from a trusted source, allow writing.
5. All `floor` updates and value checks/writes must be **atomic at the store**.

**Never reset floor back to 11** just because a revision 11 event arrives late. Floors must increase monotonically per object.

## 7. Redis: Atomic Checks with Two Lua Scripts

This pattern uses two keys belonging to one object:

```text
product:{t-tenantA-p-product42}:floor
product:{t-tenantA-p-product42}:value
```

The `{...}` portion is a **Redis Cluster hash tag**, ensuring both keys map to the same hash slot so multi-key scripts obey Redis Cluster constraints. In practice, use **normalized IDs free of characters altering hash tags**, and put **both tenant and product** inside the tag. Never group *all* products of an entire tenant into one slot or you risk hot spots.

### Script A — Receiving New Version Events and Invalidating

Inputs: `KEYS[1]=floorKey`, `KEYS[2]=valueKey`, `ARGV[1]=committedRevision`.

```lua
-- advance_floor_and_invalidate.lua
local floorKey = KEYS[1]
local valueKey = KEYS[2]
local incoming = tonumber(ARGV[1])

local existingFloor = tonumber(redis.call('GET', floorKey) or '-1')
local floor = existingFloor

if incoming > existingFloor then
    redis.call('SET', floorKey, ARGV[1])
    floor = incoming
end

local currentValueRevision = redis.call('HGET', valueKey, 'revision')
if currentValueRevision and tonumber(currentValueRevision) < floor then
    redis.call('DEL', valueKey)
end

return floor
```

Upon receiving event `rev=12`:

- Floor advances from 11 to 12.
- If the cache holds rev 11, value is deleted.
- If the cache already holds rev 12 or newer, it stays intact.
- A subsequent rev 11 event cannot lower the floor or delete the rev 12 payload.

### Script B — Writing Payload Only If Revision Is Not Stale

Inputs: `KEYS[1]=floorKey`, `KEYS[2]=valueKey`, `ARGV[1]=candidateRevision`, `ARGV[2]=serializedPayload`, `ARGV[3]=ttlMilliseconds`.

```lua
-- put_if_fresh.lua
local floorKey = KEYS[1]
local valueKey = KEYS[2]
local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])

if ttlMs == nil or ttlMs <= 0 then
    return redis.error_reply('Invalid TTL')
end

local floor = tonumber(redis.call('GET', floorKey) or '-1')
if incoming < floor then
    return 0 -- rejected because a newer version is already known
end

local existing = redis.call('HGET', valueKey, 'revision')
if existing and incoming < tonumber(existing) then
    return 0 -- do not let old rev overwrite newer rev payload
end

redis.call('HSET', valueKey,
           'revision', ARGV[1],
           'payload', ARGV[2])
redis.call('PEXPIRE', valueKey, ttlMs)
return 1 -- accepted
```

Together, the two scripts resolve the **invalidation vs. cache-put race** in the sense that those operations execute atomically on the same Redis shard. Once the rev 12 event raises the floor, a late rev 11 put is rejected. If the rev 11 put arrives before the rev 12 event, the event deletes rev 11 when processed.

**Crucial limitations of this illustrative pattern:**

- Lua in Redis represents numbers with finite precision. **Do not use `tonumber` to compare raw `BIGINT` values that can exceed exact integer precision**; keep revisions within safe bounds (e.g., non-negative integers `< 2^53`) or use padded-string comparison/encoding with strict rules.
- `floorKey` in this sample **has no TTL**. That preserves minimum version evidence yet grows **long-lived key counts**; plan retention, cleanup, and eviction/loss protection matching the required guarantee.
- If the floor is deleted or evicted before an old loader finishes, stale fills can recur. A short-TTL marker **does not create an absolute guarantee**, unless request lifetimes, retention, and other checks are tightly bounded.
- If Redis loses data on restart/failover, or CDC hasn't delivered the latest event yet, the script cannot know the latest source revision on its own.
- If the same revision can yield **two meaningfully different payloads**, comparing revisions is insufficient. Revisions must cover all data generating the payload, or incorporate dependency versions.
- Enforce payload size caps, schema/serializer validation, error handling, and access controls. Never use scripts to bypass TTL, memory limits, or permission checks.

For strict requirements, store floors in a **version registry with higher durability and consistency guarantees than cache**, or verify generations/tokens at the source instead of relying entirely on evictable cache keys.

### Do Not Overuse Per-Key Floors Everywhere

Creating a separate floor key per product, language, and variant can explode cardinality. You can **share one floor per entity** across variants depending on the same product revision, yet if values also depend on price tables, stock, or permissions, a product revision alone **does not fully protect them**. Map out the dependency graph before consolidating.

## 8. Java / Spring Cache: Why Default Annotations Do Not Automatically Perform CAS

With Spring:

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0 + ':' + #p1")
public ProductView read(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductView::from)
        .orElse(null);
}
```

`@Cacheable` handles most of the **read-and-load-on-miss** flow, yet provides no universal guarantee that concurrent requests compare `sourceRevision` and refuse to overwrite newer versions with older ones. `sync=true`, if supported by the provider, reduces duplicate loads for the same key within certain bounds—it is **not revision fencing** across instances and writers.

Similarly:

- `@CachePut` updates the cache from the method's return value, yet **does not automatically reject stale results**.
- `@CacheEvict` removes the entry, yet **retains no floor** unless designed separately.
- `RedisCacheManager` uses its own serializers/TTLs; using Lua CAS with `revision`/`payload` hashes requires designing compatible read/write paths instead of mixing unconditionally with a region using `@Cacheable` and a different value serializer.

### Separating Business Services and Cache Adapters

A cleaner design:

```java
public record VersionedValue<T>(long revision, T value) {}

public interface VersionedCache<K, V> {
    java.util.Optional<VersionedValue<V>> get(K key);
    boolean putIfFresh(K key, VersionedValue<V> candidate);
    void advanceFloorAndInvalidate(K key, long revision);
}
```

The service can run cache-aside while delegating **write decisions** to the adapter:

```java
// Algorithmic skeleton; omits constructors, timeouts, and domain types.
public ProductView getProduct(Actor actor, UUID tenantId, UUID productId) {
    authorization.requireCanRead(actor, tenantId, productId);
    ProductKey key = new ProductKey(tenantId, productId);

    var cached = cache.get(key);
    if (cached.isPresent() && freshnessPolicy.accept(cached.get())) {
        return cached.get().value();
    }

    VersionedValue<ProductView> loaded =
        source.readProductWithRevision(tenantId, productId);

    cache.putIfFresh(key, loaded); // may return false if already stale

    // If put is rejected, do not assume loaded is the newest version:
    // if contract forbids stale responses, re-read or handle error
    // per freshness/consistency contract.
    return loaded.value();
}
```

**Note:** the snippet above illustrates **protecting cache state**, not guaranteeing **request responses** are always fresh. Even when `putIfFresh` returns false, the request that loaded rev 11 can still return rev 11 while floor=12. When returning stale revisions is forbidden, handle the false branch by re-reading a fresh-enough source or returning a bounded retry/error—never blindly returning stale data.

A distinct alternative is **versioned keys** such as `product:id:p-42:rev:12`, producing immutable entries. Yet readers must obtain the **current revision** via a CAS-checked pointer/version registry or from the source, and pointers must never regress. Versioned keys shift complexity to pointer management, old-version cleanup, and invalidation of derived views rather than eliminating consistency challenges.

## 9. Caffeine: How Single-JVM CAS Differs from System-Wide Consistency

Caffeine runs in each process and supports atomic per-key updates via `asMap().compute`:

```java
record VersionedProduct(long revision, ProductView payload) {}

void putIfNewer(Cache<String, VersionedProduct> cache,
                String key, VersionedProduct candidate) {
    cache.asMap().compute(key, (k, current) -> {
        if (current != null
                && current.revision() > candidate.revision()) {
            return current;
        }
        return candidate;
    });
}
```

This prevents **overwriting a newer value currently present in that same instance**. However:

1. If the key evicted or expired, `current == null`, and an older rev can be re-accepted.
2. `compute` on instance A does not sync with Caffeine on B, C, or D.
3. An invalidation event on one node does not automatically reach remaining nodes.
4. Returning `candidate` on the read path can still return stale data even when the cache refused the write.
5. If values derive from data with multiple dependent revisions, comparing one revision field can be incomplete.

Blocking stale fills **after eviction** requires an extra floor/generation marker that isn't lost in the race window; cluster-wide guarantees require shared coordination or source revision checks when needed. In many systems, **short-TTL Caffeine L1 + distributed invalidation + version-guarded Redis L2** is a reasonable trade-off, provided you account for L1 lag and do not label it strong consistency.

**Never store revisions in a shared `static long`** across tenants/products. Revisions belong to specific entity scopes, and comparisons must match domains; never let product A's counter block product B.

## 10. CDC, Outbox, and Out-of-Order Events

Suppose the source commits in order:

```text
Product rev 11 -> rev 12 -> rev 13
```

Yet consumers, due to retries, partitions, or processing times, receive events in order:

```text
Event rev 13
Event rev 12
```

If the consumer **writes payloads directly** in arrival order:

```text
SET rev=13
SET rev=12  -> data regresses by one version
```

How to handle:

- With **invalidate-only**, maintain `floor=max(floor,eventRevision)`; older events never lower the floor. If cache already holds revision >= floor, do not delete merely because of an old event.
- With **event-driven cache updates**, use atomic `putIfFresh`, rejecting payloads whose revision is lower than the floor or cached version.
- With **CDC row events**, ensure events carry meaningful source revisions; never compare Kafka offsets from two partitions as newer/older.
- With **deletes**, retain a tombstone or deletion event revision so late UPDATE events cannot recreate deleted objects.
- On **lost events**, floors can trail the source. TTL/reconciliation/snapshots and recovery plans are mandatory to bound staleness.

### Delete and Recreate: Never Reuse Old Versions

```text
T0  product-42 rev=12 exists
T1  DELETE product-42, deleteRevision=13
T2  UPDATE rev=12 event arrives late
T3  Without retaining tombstone rev=13, rev=12 can re-enter cache
```

You need a version **representing absence** (soft delete with revision, source tombstone, or version registry), then set `floor=13`. With hard deletes removing the row completely, an ordinary `NOT_FOUND` response **has no row revision**, so you cannot just treat `null` as version 0 and expect proper ordering.

If IDs are **reused** after DELETE, attach an **entity incarnation/generation** incremented per new creation or use truly unique IDs, so new records are never mistaken for lower revisions of deleted objects.

## 11. Derived Data: A Single Version Does Not Always Cover Everything

A `ProductView` may assemble data from multiple sources:

```text
ProductView = products + prices + inventories + tenant_policies
```

If `products.revision=12` yet `prices` changed from version 8 to 9, a cache holding only `productRevision=12` **cannot tell** which price copy is newer.

Options:

1. **Aggregate revision:** one domain revision incremented transactionally whenever any relevant dependency changes.
2. **Bounded version vector:** e.g. `{product:12,price:9,policy:4}`; comparable only when dimensions are explicit and per-dimension ordered. Never force an artificial total order.
3. **Query-group generation:** for lists/searches hard to enumerate, increment `catalogGeneration` when data affecting results changes.
4. **Versioned keys and pointers:** result keys carry generation; readers fetch current generation before looking up keys. Pointers need appropriate consistency.
5. **Bypass / short TTL** when dependency-tracking cost outweighs benefits and business allows staleness.

Example:

```text
categoryPage:v4:t:tenant-A:category:bags:gen:57:page:1
categoryPage:v4:t:tenant-A:category:bags:gen:58:page:1
```

When a product switches categories, bump generation for **both old and new categories** if results depend on those changes. Readers use the current generation to avoid reading stale pages. Prior-generation keys expire via TTL; budget capacity when multiple generations coexist.

**A versioned cache key cannot verify results if readers pull an old generation from a stale L1.** Where generations are stored and how they are read belong to the consistency contract, not mere key naming.

## 12. TTL, Eviction, and Lost Floors: Guarantee Boundaries

TTL and version guards solve two distinct problems:

| Tool | Useful for | Does not solve by itself |
| --- | --- | --- |
| **TTL** | Bounding payload reuse age, limiting impact of lost invalidations | Stopping a late stale writer right after TTL/invalidation |
| **CAS against existing value's revision** | Blocking lower-rev puts while newer value remains cached | Blocking stale fills after key deletion/eviction |
| **Floor/tombstone** | Blocking puts below a known version even when payload is absent | Detecting unreported commits, or surviving marker loss |
| **Source revision / strong read** | Verifying authoritative version per target | Offloading origin traffic like a cache |
| **Generation namespace** | Quickly rotating shared keysets without scanning keys | Ensuring readers always obtain the latest generation |
| **Post-commit invalidation** | Cooling caches once source changes are known | Stale fills from pre-commit requests, or replica lag |

**Do not arbitrarily set floor TTL equal to payload TTL.** If payload TTL is 30 seconds yet a loading request can stall past 30 seconds and write late, an early-expiring floor reopens the door to stale data.

In Redis, if floors are also evictable/losable keys, the guarantee "once rev 12 is known, rev 11 is never accepted" holds only **as long as markers persist and are read accurately**. For strict commitments, place the version registry in a more durable/consistent tier or verify revisions at the source on critical paths. Never retain floors forever for unbounded keys without a capacity and cleanup plan.

## 13. Multi-Tier Caches and Read Replicas

A system commonly looks like:

```text
Client -> API -> Caffeine L1 -> Redis L2 -> PostgreSQL replica/primary
```

Having CAS on Redis L2 while L1 stores plain values creates pitfalls:

- Redis raised floor to rev 12, yet **Caffeine L1 still holds rev 11** and keeps serving it until TTL.
- L1 expires, misses Redis, then loads rev 11 from a **lagging replica**; Redis CAS rejects it, yet the API may still return rev 11 if it ignores the rejection.
- An instance reconnecting to fan-out missed events, unaware it must invalidate L1 rev 11.
- If floors live in Redis and a Redis failover loses un-replicated writes, the rev 12 barrier vanishes.

To honor freshness contracts:

1. Specify the **minimum required freshness** per request. For immediate post-write reads, pass `minRevision=12` or a commit consistency token.
2. L1/L2 may return entries only if their revision **meets the minimum condition** and stays within freshness deadlines.
3. If cache falls short, read an appropriate source: primary or a replica caught up to the needed revision.
4. If unverifiable within deadline, handle timeout / fail-closed or fallback per business rules; **never assume a lower revision is good enough**.
5. Without tokens, CDC/invalidation/TTL and observability are still needed to meet freshness SLOs, without claiming stronger consistency than the design provides.

### Do Not Equate "No Regression" with "No Stale Responses"

A cache can advance monotonically from 10 to 11 without ever regressing, yet the source is already at revision 12 whose event hasn't arrived. The cache holds 11 legitimately by **what it knows**, yet is **stale relative to the source**.

Even with `floor=12`, a request that already loaded rev 11 into memory before the floor rose can finish sending its response afterward. CAS blocks **cache writes**, not responses already in flight. Enforcing minimum versions on responses requires checking revisions at the serving boundary or authoritative path per contract.

## 14. Measure Properly Instead of Watching Only Hit Rate

A version-guarded system should observe both cache effectiveness and conflict behavior:

| Metric / measurement | Meaning |
| --- | --- |
| `cache_put_rejected_total{reason="older_than_floor"}` | Loads rejected because source/loader trailed known version |
| `cache_put_rejected_total{reason="older_than_cached"}` | Loads rejected because cache already held a newer version |
| `cache_floor_advance_total` | Frequency of floor advancements from events/source writes |
| `cache_revision_gap` (sampling) | Gap between cached version and source version on audited samples |
| `cache_stale_response_total` (audited) | Responses below required `minRevision` or source at measurement time |
| `cache_invalidation_lag` | Time from commit until floors advance / tiers invalidate |
| `source_replica_lag` | Explains stale loads even after cache deletion |
| Cache hit/miss, load time, p95/p99 latency | Performance cost of rejecting old results and reloading |
| Redis/Caffeine memory, eviction, key count | Cost of retaining payloads, tombstones/floors, and generations |
| CDC consumer lag/retry/DLQ | Detects delayed or dropped events |
| `min_revision_read_failure_total` | Failures to satisfy required consistency tokens |

Do not create metric labels per `tenantId`, `productId`, or individual revision because cardinality explodes. Group by cache region, conflict reason, and endpoint; when debugging one object, use access-restricted logs/traces and avoid logging sensitive payloads.

**High hit rate does not prove valid versions.** If cache holds rev 11 and always hits while source is rev 12, hit rate can be 99.9% while freshness fails.

## 15. Race and Failure Test Matrix

Before enabling version guards, **force concurrent interleavings**, not only sequential operations.

| Scenario | Expected outcome |
| --- | --- |
| R1 loads rev 11 slowly, R2 loads rev 12 fast and writes first | R1 does not overwrite cached rev 12 |
| Writer commits rev 12, invalidation deletes key, R1 rev 11 writes late | Floor/tombstone causes R1 rejection |
| Event rev 13 arrives before rev 12 | Floor stays 13; old event does not lower floor |
| Cache holds rev 13, receives event rev 12 | Does not pointlessly delete rev 13 if retention logic allows keeping |
| Cache key expired/evicted after rev 12 known | Still blocks rev 11 within defined guarantee window |
| Redis floor marker deleted/lost after failover | Detects reduced guarantee, recovers/blocks stale serving per policy |
| Transition from UPDATE to DELETE rev 13 | Reader rev 12 cannot resurrect deleted object |
| Recreate ID after DELETE | New incarnation/generation is not confused with old version |
| Load from replica at rev 11 when `minRevision=12` requested | Does not return/cache rev 11 as satisfying the request |
| Caffeine instance B misses invalidation | TTL/version validation/fan-out respects accepted freshness |
| Data depends on two tables | Version/generation covers both, not just primary table |
| Two Redis requests both GET v10 then PUT v11/v12 | Atomic script ensures final state does not fall to v11 |
| Lua script receives revision exceeding exact numeric range | Rejected / encoded differently, no miscomparison |
| Cache error during PUT | Never assumes PUT succeeded; falls back or retries per consistency contract |
| Bulk generation switch across many keys | Memory/eviction/stampede stay within operational bounds |
| Spring `@Cacheable` cache hit when actor lost permissions | Authorization still checked at boundary on both hits and misses |

Simulate with test latches/barriers:

```text
R1: read source rev=11 -> pause before cache put
W:  commit rev=12, consumer advances floor -> complete
R2: read rev=12, putIfFresh -> PASS
R1: resume, putIfFresh rev=11 -> REJECT
Assert: reading cache yields only rev >= 12
```

**Re-test with reverse ordering:** R1 putting before the consumer raises the floor must cause the consumer to delete rev 11; do not test only one interleaving. For multi-instance setups, test against real Redis or a close equivalent to verify single-shard atomicity and Redis Cluster key boundaries.

## 16. Rollout Process for Versioning an Existing Cache

1. **Identify values to protect:** single entity, aggregate, search result, or business-decision cache? Map dependent fields/tables.
2. **Choose a reliable version source:** transactionally incremented monotonic revision or generation covering all dependencies.
3. **Design envelope and key:** include `schemaVersion`, `sourceRevision`/generation, and `tenantId`/variants as needed; define comparisons strictly.
4. **Define commitment level:** merely no regression while cached, blocking stale fills after invalidation, or read-after-write on responses?
5. **Select atomic mechanism:** Redis CAS/scripts; Caffeine per-key `compute`; or versioned keys with safe pointers.
6. **With invalidation:** ensure post-commit events carry revisions, advancing floors **before or atomically with eviction**.
7. **Handle empty keys and DELETEs:** persist floors/tombstones durably enough; define retention, incarnation, and cleanup rules.
8. **Cover all tiers:** Redis, Caffeine, and read replicas must never silently serve or reset stale revisions.
9. **Test races via intentional interleavings**, failovers, event replays, out-of-order delivery, key evictions, timeouts, and rolling deploys.
10. **Measure effectiveness and freshness:** rejection rates, reloads, revision gaps, p95/p99 latency, origin QPS, floor key memory, and freshness SLOs.

### Exercise: Blocking Stale Results in Displayed Inventory

A reference inventory-view API uses Redis + Caffeine across 4 instances:

```text
T0: DB stock=10, rev=20. Cache is empty.
T1: Reader A reads from replica getting stock=10, rev=20; processes slowly.
T2: Writer commits DB stock=7, rev=21.
T3: CDC emits rev=21, consumer deletes Redis key.
T4: Reader B reads primary getting stock=7, rev=21, writes cache.
T5: Reader A sends stock=10, rev=20 to write cache.
```

Answer:

1. If `A` and `B` use unconditional `SET`, how can the final state go wrong?
2. Could a CAS comparing only against the existing value block `A` if the key was deleted at T3? What happens if B hasn't written yet?
3. Design `floorKey` and `valueKey`, explaining what the rev 21 event must do and why.
4. If event rev 20 arrives after rev 21, how do floor and cache change?
5. If the replica is still at rev 20 when the API requests `minRevision=21`, which read path may respond?
6. If Redis loses `floorKey` to eviction, which guarantee disappears?
7. Does having rev 21 in cache authorize **selling** 7 units without checking the main warehouse? Why?
8. Define metrics/tests confirming zero write regressions during rollout.

**Hints:** (1) A can write stock=10 after B, rolling cache back to rev 20. (2) If B hasn't written yet, empty cache has no version to compare; keep floor 21 or equivalent. (3) Event raises floor to 21 and deletes payloads < 21; A gets rejected. (4) Floor never decreases. (5) With `minRevision=21`, must not return rev 20 as valid; read primary or wait for replica catch-up, else handle per error contract. (7) Reserving/selling inventory must enforce invariants at the authoritative warehouse, not from display cache.

## Conclusion

**Data versions help caches detect late results and prevent older versions from overwriting newer ones**—yet only when revisions truly reflect update order for the right data scope, and checks/writes execute **atomically**. Once a key is deleted or evicted, comparing against the existing payload is insufficient: **version floors, tombstones, or generations** are needed to block stale fills after invalidation. Redis can execute CAS/floors atomically via appropriate scripts; Caffeine controls only within each instance; Spring Cache does not provide fencing by default. Ultimately, CDC lag, read replicas, multiple cache tiers, TTLs, and in-flight responses still determine the freshness users observe. Sound designs combine **versions, invalidation, source checks when required, and real freshness measurement**, rather than relying solely on hit rate.
