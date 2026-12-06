# Storing Timestamps and Source Versions When Freshness Verification Is Needed

## Learning Objectives

In the **Keys and Values** chapter of the **DATA_CACHING** module, you will learn how to attach source timestamps and version metadata to cached values. After this lesson, you will be able to:

- Distinguish **source update time**, **cache write time**, **data validation time**, and **entry expiration time**.
- Explain why **TTL does not prove data is still fresh relative to the source**, and when `sourceVersion`, `sourceUpdatedAt`, or an ETag is required.
- Design value structures holding both data and metadata (*cache envelopes*) for freshness checks.
- Choose verification strategies suited to requirements: time checks, source version checks, event-driven invalidation, or bounded background refresh.
- Handle risks of late updates overwriting newer versions, out-of-order events, and deleted records.
- Apply this mindset across **Caffeine, Redis, and Spring Cache**, while measuring latency, origin load, staleness, and cache capacity.

## 1. Why Are Timestamps or Versions Needed Even with a TTL?

Suppose a system caches product description `SKU-123` with a **5-minute TTL**.

| Time | Event |
| --- | --- |
| 10:00:00 | App reads product from database, version `41`, and caches it with a 5-minute TTL |
| 10:01:00 | Admin edits description in database; version becomes `42` |
| 10:02:00 | User requests read; cache entry has not expired and returns version `41` |
| 10:05:00 | Entry may expire per TTL and the next read reloads from source |

At **10:02**, the entry's TTL has not expired yet, but it **is already stale relative to the source**. TTL bounds a copy's lifetime; it does not automatically detect changes in the database.

When a system requires freshness control, you may also need to store:

- **`sourceVersion`:** data version at the source when building the value, e.g., `41`.
- **`sourceUpdatedAt`:** timestamp when source data was updated, if the source provides it reliably.
- **`cachedAt`:** timestamp when the entry was written to cache.
- **`validatedAt`:** most recent timestamp when the app verified the copy matched the source.
- **`expiresAt` or physical TTL:** usage lifetime per cache policy.

These fields answer **different questions**. An entry cached at 10:02 could hold source data last updated at 09:00, or already be stale before writing if the read path captured an older snapshot. Conversely, a copy stored at 09:00 can still be accurate at 10:02 if the source did not change and was verified.

**Core rule:** *an entry still existing* does not mean *the value equals the current source state*. Claiming "verified fresh" requires a signal from the source or a consistency mechanism with explicit guarantees.

## 2. Timestamp and Version Types to Distinguish

| Field | Creator | Meaning | What Not to Infer |
| --- | --- | --- | --- |
| `sourceUpdatedAt` | Database / owning system | When the source recorded the value's update | Not guaranteed to provide strict update order if clocks or resolution are insufficient |
| `sourceVersion` | Owning data source | Version identifier matching the data contents | Not every version is numeric for greater/less comparison |
| `cachedAt` | Caching process or service on write | Age of the cached copy | Does not tell whether the source has changed |
| `validatedAt` | Component checking with source | Last time the copy was confirmed to match the observed source version | Does not guarantee the source stayed unchanged right after checking |
| `expiresAt` / TTL | Cache management policy | When the copy expires under the chosen policy | Does not prove the value stays valid up to expiration |
| `schemaVersion` | Application / cache contract | How to represent/decode the value | Does not indicate business updates to a record |

### 2.1. Two Meanings of "Version"

Example key:

```text
catalog:prod:product-detail:v3:sku-SKU-123
```

`v3` in the **key** is typically the **cache contract/serializer** version. Meanwhile `sourceVersion=42` inside the **value** is the product record's version in the database. Editing the description increments `sourceVersion` from 41 to 42 **without** needing to change namespace `v3`.

A monotonically increasing numeric `sourceVersion` **per record** lets you compare newer/older versions within that record's scope. However, you cannot compare `version=42` of product A against `version=19` of product B to decide which product is newer; they are two independent version sequences.

If the source uses an **ETag** or content hash string, usually compare only **equality/inequality**; never assume `ETag-A < ETag-B` defines order. If the source uses an `updated_at` timestamp, verify clock behavior and resolution before treating it as an ordering signal.

### 2.2. Read Metadata and Data from One Consistent Source Snapshot

Reading `product` and `sourceVersion` in **two separate queries** can pair mismatched values:

1. Read description for version 41.
2. Another transaction updates to version 42.
3. Separate query reads metadata and gets version 42.
4. Store version 41's value labeled as version 42.

When exact version correspondence is required, fetch **data and version from the same consistent snapshot**, such as a single query or a transaction with appropriate isolation. The source must publish versions after updates commit per system rules.

## 3. Designing a Cache Envelope

Instead of storing raw data alone, store an **envelope** holding payload and freshness metadata.

JSON example:

```json
{
  "schemaVersion": 3,
  "sourceId": "catalog-db",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:01:00Z",
  "cachedAt": "2026-12-05T03:01:02Z",
  "validatedAt": "2026-12-05T03:01:02Z",
  "data": {
    "sku": "SKU-123",
    "title": "Bàn phím cơ",
    "locale": "vi"
  }
}
```

All example timestamps use **ISO 8601 UTC**. Actual business data and source version must share the same key context, such as `catalog:prod:product-detail:v3:sku-SKU-123:vi`.

| Component | When to Store? | Cost / Limitation |
| --- | --- | --- |
| `schemaVersion` | When multiple serializers or versions run concurrently | Requires read compatibility management |
| `sourceId` | When tracing origins or reading multiple data stores | Metadata only; does not self-verify accuracy |
| `sourceVersion` | When source supplies reliable versions to compare against current state | Requires fetching versions and handling concurrent updates |
| `sourceUpdatedAt` | When tracing source update timestamps | Resolution, clocks, and update logic must be reliable |
| `cachedAt` | When measuring copy age | Clock skew across nodes can introduce errors |
| `validatedAt` | When revalidating against source | Must define clearly what "validated" actually checked |
| `data` | Always needed when caching read results | Define permitted fields and enforce authorization |

Not every entry needs every field. For low-criticality data, a short TTL and reliable invalidation may suffice; storing unused metadata only wastes RAM and bandwidth.

Metadata should be attached to **the same value and written atomically together** when consistency matters. Storing payload and version in two separate keys lets a read observe payload and metadata from different moments unless backed by a transaction/snapshot mechanism.

### 3.1. Java Code Representing an Envelope

Java 17+ example:

```java
import java.time.Instant;

public record CacheEnvelope<T>(
        int schemaVersion,
        T data,
        long sourceVersion,
        Instant sourceUpdatedAt,
        Instant cachedAt,
        Instant validatedAt
) {}
```

`CacheEnvelope<Product>` lets the application read both payload and version metadata. A `long sourceVersion` is suitable only when **the source actually provides a monotonically increasing version number**. If the source provides only string ETags or timestamps, match the data type to that signal rather than forcing arbitrary numbers.

## 4. Assessing Freshness: Cache Age and Source State Are Different Checks

Suppose the current time is `now`:

```text
cacheAge     = now - cachedAt
uncheckedAge = now - validatedAt
sourceAge    = now - sourceUpdatedAt
```

- **`cacheAge`:** how long the copy has sat in the cache. Useful for TTL and measuring warmup.
- **`uncheckedAge`:** how long since re-checking with the source. Used to decide when revalidation is due.
- **`sourceAge`:** time since the source recorded an update. Not "lag behind source": a record unchanged for a year can still be completely up to date.

If the app read the database at 09:00 and re-checked at 09:10 that version is still 42, it can update `validatedAt=09:10` without changing `sourceUpdatedAt` or `sourceVersion`.

**No internal timestamp can by itself tell whether the source changed after the last check.** If business logic requires exact accuracy at decision time, use source-consistent strategies or re-verify per an explicit contract.

### 4.1. Physical TTL vs. Freshness Budget

Suppose:

- Redis retains entries up to **5 minutes** (`TTL=300s`).
- Products must not serve an unchecked copy older than **30 seconds** (`maxUncheckedAge=30s`).

At `10:01:00`, the entry may still have TTL remaining. Yet if `validatedAt=10:00:20`, the application sees `uncheckedAge=40s` and revalidates instead of assuming a cache hit is fresh.

A 30-second revalidation budget is a **self-imposed policy**, not proof the copy is always current during those 30 seconds. If data changes right after a check, the copy is stale for the remainder of the unchecked window. State the promise accurately: "version checked at least every 30 seconds" differs from "data is always exact at every instant".

### 4.2. How Much Can You Rely on Clocks?

In distributed caches, `cachedAt` written by instance A and `now` read by instance B can suffer *clock skew*. Guidelines:

- Store UTC timestamps with explicit time zone; never rely on offset-less local time strings.
- Sync clocks and monitor skew; treat `now < cachedAt` as an anomaly signal rather than silently treating the entry as brand new.
- Let the cache server/provider enforce entry TTLs; do not replace all TTL enforcement with application wall-clock comparisons.
- For duration logic **within one process** (e.g., elapsed intervals), monotonic clocks are safer than wall clocks. Never compare monotonic values across different hosts.
- Across multi-source events, timestamps do not guarantee strict ordering if clocks or resolutions differ. Prefer source-issued sequences/versions to prevent version regressions.

`sourceUpdatedAt` is trustworthy only if the source maintains it consistently. Second-resolution fields can share the exact same value across two updates within one second.

## 5. Freshness Verification Strategies

No single strategy fits every domain. Choose based on **staleness tolerance, source check cost, and system load**.

### 5.1. TTL and Invalidation Only

When updates are rare and bounded staleness is acceptable, the application can:

1. Use cache-aside with a TTL.
2. Delete entries on update events when the write path supports it.
3. Let misses reload data.

This is simple yet must account for **lost, delayed, or out-of-order invalidation events**. TTL caps how long a copy lives without updates; it does not prevent staleness before expiration.

### 5.2. On-Demand Source Version Revalidation

When the source offers cheap version lookups and `uncheckedAge` exceeds threshold:

1. Read the current source version for that key.
2. If **versions match**, keep the payload and update `validatedAt` safely.
3. If **versions differ**, reload data and version from a consistent snapshot, then update the cache.
4. If the version check fails, apply policy: fail, fallback, or serve bounded stale data if business rules allow.

```mermaid
flowchart TD
    A[Receive read request] --> B{Entry in cache?}
    B -->|No| C[Read consistent data and version from source]
    B -->|Yes| D{Within unchecked interval?}
    D -->|Yes| E[Return copy per freshness policy]
    D -->|No| F[Read current version from source]
    F --> G{Version matches?}
    G -->|Yes| H[Conditionally update validatedAt]
    H --> E
    G -->|No| C
    C --> I[Write cache only without version regression]
    I --> J[Return freshly read data]
```

**Cost to calculate:** checking version in the database on *every* cache hit still hits the source on every request, potentially defeating load reduction. Consider check intervals, event updates, a lightweight shared version cache, or a dedicated metadata service depending on business needs.

### 5.3. HTTP ETag / Last-Modified

When the source is an HTTP API:

- **ETag** typically represents a representation version.
- The client sends `If-None-Match` with the stored ETag; the origin may return `304 Not Modified` if unchanged.
- For `Last-Modified`, the client can use `If-Modified-Since` when supported.

Example:

```http
GET /api/products/SKU-123 HTTP/1.1
If-None-Match: "product-42"
```

On `304`, keep the old payload and record the validation time per HTTP contracts and returned headers. On `200` with a new representation, update data and ETag accordingly. ETags are typically **opaque tokens**: check equality/inequality only, never numeric ordering; strong and weak ETags follow distinct HTTP comparison rules.

`304` still costs a network round trip; revalidation saves bandwidth and serialization, yet does not eliminate all origin traffic.

### 5.4. Event-Driven Invalidation with Versions

If the source emits post-commit events:

```json
{
  "entityId": "SKU-123",
  "sourceVersion": 43,
  "eventType": "PRODUCT_UPDATED"
}
```

Consumers can invalidate or refresh related keys. Version metadata detects duplicate/out-of-order events. Still:

- Event `v43` can arrive before `v42`. Never let an older event overwrite `v43` in cache with a `v42` payload.
- Consumers need a policy for **missed events**: TTL, periodic reconciliation, or replay/reconciliation jobs.
- Handle deletes carefully: if an entity is deleted at `v44`, a slow `v43` load must not resurrect the deleted value.

Versions help only when **they share scope and have clear comparison rules**. A partition-local sequence cannot be compared directly across partitions without an ordering contract.

### 5.5. Background Refresh and Stale-While-Revalidate

Some applications define two thresholds:

- **Soft TTL:** triggers revalidation/refresh once crossed.
- **Hard TTL / stale budget:** beyond this bound, unchecked entries are not served or are removed.

Between soft TTL and hard TTL, you may serve the stale copy **when business rules permit** while a single background task refreshes it. This avoids blocking requests on the source, though users still observe stale data. Define behavior when the source fails or refresh stalls; never serve stale indefinitely.

Logical timeline:

```text
validatedAt + softInterval   -> start checking/refreshing
validatedAt + maxStaleBudget -> stop serving stale per policy
cacheProviderTTL             -> when provider actually removes entry
```

These three marks do not have to coincide. If the provider already dropped the entry before refresh runs, no payload remains for stale serving.

## 6. Preventing Version Regression Under Concurrent Access

A subtle bug arises even when data carries `sourceVersion`:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Starts reading source, sees `v41` | |
| T2 | | Starts after update, sees `v42` |
| T3 | Delayed on network | Writes `v42` to cache |
| T4 | Late-writes `v41` to cache | |
| T5 | | Users receive `v41` even though `v42` was already stored |

Blind last-writer-wins `SET` lets the cache **regress**. Checking version in app code and then writing in a separate call also suffers *check-then-act* races.

### 6.1. Conditional Update Principle

When the source provides **monotonically increasing numeric versions per key**, enforce:

```text
Replace existing entry only if:
- Key is absent, and candidate data is still policy-valid; or
- incoming.sourceVersion > cached.sourceVersion.

Never write a lower version payload.
For equal versions, define explicitly whether refreshing validatedAt is allowed.
```

Comparison and write must be **atomic per key** at the cache store. Across multiple cache tiers or nodes, protecting one tier does not stop stale payloads from reaching others. For strict correctness, coordinate with source version control and update logic.

**Deletion is also a state change:** if `v44` is "deleted", a tombstone/metadata entry at version `44` or fencing mechanism prevents a slow `v43` load from recreating the item. Plain `DEL` without tracking delete versions may not stop resurrection races.

### 6.2. Caffeine Illustration: Atomic In-Process Update

Java example using `asMap().compute` to select versions atomically at the key:

```java
import com.github.benmanes.caffeine.cache.Cache;

static <T> void putIfNewer(
        Cache<String, CacheEnvelope<T>> cache,
        String key,
        CacheEnvelope<T> candidate) {

    cache.asMap().compute(key, (ignored, existing) -> {
        if (existing == null
                || candidate.sourceVersion() > existing.sourceVersion()) {
            return candidate;
        }
        return existing;
    });
}
```

`compute` guarantees atomic conditional updates per key within **that cache object**; it does not synchronize other JVM instances. Deletions still need delete-version tracking or separate coordination; the snippet above assumes an active record.

### 6.3. Redis Illustration: Compare Version and Write in One Script

Redis can run a server-side atomic Lua script for one key; the example below targets JSON envelopes with monotonically increasing integer `sourceVersion`:

```lua
-- KEYS[1]: cache key
-- ARGV[1]: new envelope JSON
-- ARGV[2]: new sourceVersion (integer)
-- ARGV[3]: TTL in seconds
local existing = redis.call('GET', KEYS[1])
if existing then
    local old = cjson.decode(existing)
    local oldVersion = tonumber(old.sourceVersion)
    local nextVersion = tonumber(ARGV[2])
    if not oldVersion or not nextVersion then
        return redis.error_reply('invalid sourceVersion')
    end
    if nextVersion <= oldVersion then
        return 0 -- skip older or equal version
    end
end

redis.call('SET', KEYS[1], ARGV[1], 'EX', tonumber(ARGV[3]))
return 1
```

This script assumes existing values are valid JSON with the same schema, versions stay within Lua's exact numeric range, TTL is valid, and `ARGV[1]` carries a version equal to `ARGV[2]`. **In production, validate all such assumptions**, including tombstones and permissions. This illustrates the mechanism, not a complete Redis library.

Atomic scripts stop regressions among clients writing **the same Redis key**. They do not fix regressions in per-instance Caffeine L1 caches or buggy source versioning. Redis TTL can also expire version metadata; if stale tasks still run, add anti-resurrection guards per consistency requirements.

## 7. Usage with Caffeine, Redis, and Spring Cache

### 7.1. Caffeine

Caffeine stores values in the Java process, making wrapping values in `CacheEnvelope<T>` straightforward. Set `expireAfterWrite` to cap physical lifetime while application code checks `validatedAt` or `sourceVersion` before accepting entries.

Example:

```java
Cache<String, CacheEnvelope<Product>> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();
```

`expireAfterWrite` bounds age by **write time**; it never compares `sourceVersion` against the database. Across instances, each JVM has its own cache and clock; propagate change notifications or accept a defined staleness window.

When using loaders/refresh, mind **concurrent requests**, late async reload completions, and provider error handling. Always keep payload and metadata mutually consistent.

### 7.2. Redis

Redis lets multiple instances share the same envelope with server-managed TTL:

```text
SET catalog:prod:product-detail:v3:sku-SKU-123:vi "<envelope-json>" EX 300
GET catalog:prod:product-detail:v3:sku-SKU-123:vi
TTL catalog:prod:product-detail:v3:sku-SKU-123:vi
```

`<envelope-json>` is merely a placeholder for serialized JSON. One `SET ... EX` writes payload and metadata together with TTL; however, **plain `SET` does not stop older results from overwriting newer ones**. When sources emit monotonic versions and writers race, use conditional updates such as the script above or equivalent.

Do not place sensitive data in keys or metadata logs. Decide whether to encrypt values or isolate access based on data classification. Metadata also consumes RAM and bandwidth; measure serialized envelope size before finalizing memory budgets.

### 7.3. Spring Cache

Spring Cache provides `@Cacheable` and `@CacheEvict` for method-level caching. Example:

```java
@Cacheable(cacheNames = "product-detail-v3", key = "#sku + ':' + #locale")
public CacheEnvelope<Product> loadProduct(
        String sku, String locale) {
    return repository.loadWithVersion(sku, locale);
}
```

This caches both data and metadata. **However, standard `@Cacheable` decides solely on provider key lookup; it does not automatically query the database to check `sourceVersion` or `validatedAt` on every hit.** When time-based revalidation is required, build a dedicated read/refresh flow, conditional eviction, or custom cache layer.

With Spring Data Redis, configure TTL, serialization, and prefixes via `RedisCacheManager`. With Caffeine, configure policies per cache name. Regardless of provider, ensure keys cover tenant, locale, and result-altering params. **Never treat the method's last execution timestamp as proof that source data is still fresh.**

## 8. Complex Data Cases Requiring Special Care

### 8.1. Aggregations Built from Multiple Sources

For example, a "product detail page" combines:

- Product info from catalog (`catalogVersion=42`).
- Price from pricing (`priceVersion=15`).
- Stock count from inventory (`stockVersion=108`).

A single `sourceVersion=42` cannot represent all three. Store a **version vector** or composite fingerprint:

```json
{
  "versions": {
    "catalog": 42,
    "pricing": 15,
    "inventory": 108
  },
  "validatedAt": "2026-12-05T03:10:00Z"
}
```

Know which parts depend on which source for accurate invalidation. Unless you can read a consistent cross-source snapshot, combining versions does not create a **distributed transaction** or guarantee all parts reflect the exact same point in time.

### 8.2. Missing and Deleted Records

**Negative caching** stores "not found" results to cut load. When a missing key is created, the "absent" copy goes stale. When supported by the source, store tombstones or absence entries with versions and appropriately short TTLs.

When deleting an existing record, evicting the cache key may not suffice if slow pre-delete reads are in flight. Stale reads can repopulate the deleted record. For critical domains, enforce version/fencing rules, event ordering, or source verification at critical moments.

### 8.3. Access Permissions and Context Changes

Data at the same version cannot automatically be shared across different users. When output depends on tenant, role, locale, or pricing rules, scope keys properly and enforce authorization when serving requests. `sourceVersion` tracks only the source state of the **identified object**, not authorization.

### 8.4. Data Requiring Immediate Accuracy

Account balances, permissions, payment confirmations, and order-placement stock checks may require verifying or deciding **at the authoritative source** inside a transaction. Never use cache timestamps to guess "probably still valid" for strict-consistency decisions.

## 9. Testing and Measuring Real Effectiveness

The DATA_CACHING module aims not just to cut latency or origin load; the system must stay **accurate, fresh enough, and memory-efficient**. When adding envelopes/versions, measure both gains and new costs.

| Metric | What It Shows | Interpretation Notes |
| --- | --- | --- |
| **Cache hit ratio** | Share of lookups finding an entry | A hit is not automatically fresh enough |
| **Fresh hit ratio** | Share of lookups returning entries passing freshness policy | Define clearly whether "fresh" means unchecked-within-budget or source-verified |
| **Revalidation rate** | Source metadata checks/sec | Checking version too often can erase cache savings |
| **Version mismatch rate** | Share of checks detecting changed versions | Reflects mutation rate and invalidation effectiveness |
| **Stale served / stale duration** | Rate/duration of serving stale copies | Measurable accurately only with trusted source comparison |
| **Origin QPS** | Total hits to origin DB/API, including version checks | Count both metadata checks and payload reloads |
| **p50/p95/p99** | User-experienced latency | Synchronous revalidation can inflate p99 |
| **Memory, value size, eviction** | Envelope overhead and capacity pressure | Metadata can reduce how many entries fit |

### 9.1. Scenario Matrix to Verify

| Scenario | Desired Behavior |
| --- | --- |
| TTL active yet source version incremented | Caught via revalidation/events per policy; never blindly assumed fresh |
| Version unchanged on revalidation | Keep payload, update `validatedAt` under consistent rules |
| Application clock skewed or steps backward | Negative elapsed times never treated as proof of freshness |
| Stale-version response arrives after newer response | Does not regress stored payload |
| Duplicate or out-of-order update events | Never resurrects older versions |
| Source deletes entity while stale read is loading | Does not restore deleted record against policy |
| Cache provider disconnects | Clear timeout/fallback, no uncontrolled stampede |
| Scaling to multiple instances / L1+L2 | Never assume single-JVM atomic guarantees apply cluster-wide |
| Cache schema changes | Separate `schemaVersion` from `sourceVersion`, decode safely |

Test with representative workloads, comparing before/after under identical traffic patterns. Watch closely for mass hot-key expirations: a thousand requests checking version together can still cause a **metadata origin stampede**. Use single-flight, staggered refresh times, or per-key revalidation concurrency limits where appropriate.

### 9.2. "Freshness" SLAs Must Be Specific

Instead of saying "cache is always fresh", specify:

- **Copies are validated at least every 30 seconds** while the origin is healthy.
- **When the origin is unavailable**, the system may serve stale data up to 2 minutes **only for approved domains**, then error or apply fallback.
- **On update events**, cache invalidation/refresh targets a bounded window, with missed-event reconciliation.
- **For transactional operations**, values are still verified at the authoritative source.

These are **example operational contracts** to tailor to domain SLAs and risk. `validatedAt` tracks "time since last validation"; measuring **true staleness against source** requires sampling or comparing source versions.

## 10. Scenario Exercise

The `catalog` service stores a product in Redis as:

```json
{
  "sourceVersion": 41,
  "sourceUpdatedAt": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:10Z",
  "validatedAt": "2026-12-05T03:00:10Z",
  "data": { "sku": "SKU-123", "title": "Bàn phím" }
}
```

Redis TTL is **300 seconds**. The app requires revalidation if more than **30 seconds** have elapsed since `validatedAt`. At `03:01:00Z`, the database commits an update with `sourceVersion=42`. Another request reads the cache at `03:01:20Z`.

**Questions:**

1. At `03:01:20Z`, has the initial 300-second TTL expired? Is the entry necessarily still fresh relative to the database?
2. What is `uncheckedAge` now? What should the app do under the 30-second revalidation threshold?
3. Suppose the version check at `03:01:20Z` returns `42`. Can we just update `validatedAt` and keep the `v41` payload?
4. Request A started before the DB update and read `v41` very slowly; Request B read `v42` and cached it before A finished. What operation prevents A from overwriting the newer version?
5. If the source uses opaque ETag `"rev-a7"` instead of an incrementing integer, can we use `>` to pick the newer version?
6. With only two data types—**product description** and **account balance**—should both use the same stale-while-revalidate policy? Why or why not?

**Reference notes:**

- Written at `03:00:10Z`, the key lives until around `03:05:10Z` unless evicted or altered; at `03:01:20Z` it is **within TTL** yet already stale relative to version 42.
- `uncheckedAge = 70 seconds`, exceeding 30 seconds; revalidate against source per policy rather than treating it as a fresh hit.
- Since current version is 42 while the copy holds 41, reload **consistent payload and version** or apply failure policy; updating `validatedAt` alone falsely stamps stale data as fresh.
- Use atomic per-key version-compare-and-write, or equivalent fencing/invalidation; for deletes, handle tombstones/resurrection races.
- Opaque ETags support only **equality/inequality** checks per HTTP; there is no numeric order to infer which is newer.
- Product descriptions tolerate bounded update lag; account balances in transactional decisions require authoritative source verification per business rules.

## Takeaways

**TTL bounds entry age, whereas source versions and validation timestamps evaluate whether a copy remains accurate.** Clearly separate `sourceUpdatedAt`, `cachedAt`, `validatedAt`, `sourceVersion`, and `schemaVersion`, storing them alongside payloads when freshness verification is needed. On reads, choose strategies matching staleness budgets and origin cost; on writes, control concurrency so stale data never overwrites newer versions. Caffeine, Redis, and Spring Cache store copies yet **do not automatically guarantee freshness/correctness for every domain**. Consider caching effective only after measuring latency, origin load, freshness, memory, and failure cases together.
