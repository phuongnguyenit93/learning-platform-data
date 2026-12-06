# Repeatedly Querying Non-Existent Keys (Cache Penetration)

## 1. When the Cache Cannot Stop Queries That Always Return "Not Found"

In the **DATA_CACHING** module, caching reduces latency and data source load by holding reusable results. But what happens if an application continuously receives lookup requests for **keys that do not exist in the authoritative source**?

Suppose a product API receives thousands of calls per second for IDs like `product:t7:999001`, `product:t7:999002`, and so on. None of these IDs exist in the database. In a typical cache-aside implementation:

1. The service calls Redis or Caffeine to read the key.
2. The cache returns **MISS** because no matching record has ever been stored.
3. The service queries the database.
4. The database returns **NOT_FOUND** or an empty result.
5. The application only caches found product values, so it stores nothing for empty results.
6. The next call goes through a cache miss and hits the database again.

This is **cache penetration**: requests pass straight through the cache layer because the target object **does not exist in the authoritative source**, and the system lacks an effective mechanism to block or remember "non-existent" results. Such queries may be completely legitimate—caused by mistyped URLs, outdated links, or not-yet-created data—or may come from bots probing large ranges of IDs.

> **Core takeaway:** A high cache hit rate on existing data does not protect the authoritative source from a stream of requests asking for **absent keys**. Preventing cache penetration requires addressing **negative results**, the **keyspace**, **freshness when records are created**, and **caller load limits**.

Avoid conflating application `null` with **"does not exist"**, **"unauthorized"**, **"temporary source error"**, and **"no reliable information yet"**. Only a subset of those situations is appropriate to cache as a negative result.

## 2. Traffic Flows That Create Cache Penetration

### Cache-Aside Without Remembering Absent Results

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant S as Product API
    participant C as Cache
    participant D as Authoritative Source
    U->>S: GET /products/999001
    S->>C: GET product:t7:999001
    C-->>S: MISS
    S->>D: SELECT product 999001
    D-->>S: Not found
    S-->>U: HTTP 404
    U->>S: GET /products/999001 again
    S->>C: GET product:t7:999001
    C-->>S: MISS
    S->>D: SELECT product 999001 again
    D-->>S: Not found
    S-->>U: HTTP 404
~~~

In this loop, every call can generate a database query even though **the result never changes**. Rising load also incurs connection acquisition, permission checks, query parsing, index lookups, and result processing.

There are two very different traffic patterns:

- **A small set of non-existent keys queried repeatedly:** for example, 100 invalid IDs appearing tens of thousands of times. Remembering negative results with a TTL usually yields major benefits.
- **Every request uses a completely new invalid key:** for example, a bot generating thousands of unrepeated random UUIDs. Negative caching may yield negligible hits while consuming memory for thousands of new entries.

Both patterns are cache penetration, yet they **should not rely on the same single defense**.

### Request Pipeline with Defenses Applied

~~~mermaid
flowchart TD
    A["Request arrives at API"] --> B["Authenticate, rate-limit, and validate syntax"]
    B -->|"Invalid / over quota"| X["Reject per API contract"]
    B --> C["Normalize key by tenant and query semantics"]
    C --> D["Cache lookup: FOUND / NOT_FOUND / MISS"]
    D -->|"FOUND"| E["Return permitted value"]
    D -->|"Unexpired NOT_FOUND"| F["Return absent result per API rules"]
    D -->|"MISS"| G{"Reliable membership filter?"}
    G -->|"Definitely absent"| F
    G -->|"Possibly present or no filter"| H["Read authoritative source"]
    H -->|"Data found"| I["Cache FOUND with appropriate TTL"]
    H -->|"Confirmed absent"| J["Cache NOT_FOUND with short TTL"]
    H -->|"Error / unknown"| K["Do not write fake NOT_FOUND"]
    I --> E
    J --> F
    K --> L["Return error or safe fallback"]
~~~

This diagram is a **logical model**. Authentication and authorization steps must always adhere to security contracts; cached results must never accidentally disclose resources belonging to another tenant or user.

## 3. Distinguishing Penetration from Stampede, Avalanche, and Cache Pollution

All cache failure modes increase misses, yet they have **different causes and remedies**:

| Phenomenon | Characteristic | Why Is the Source Loaded? | Priority Mitigation |
| --- | --- | --- | --- |
| **Cache penetration** | Queries for keys absent from the source, continuously missing | Cannot remember or screen out absent results | Negative caching, validation, Bloom filters, rate limiting |
| **Cache breakdown / hot-key stampede** | A **real**, very hot key just expired | Many requests miss **one key** and reload concurrently | Single-flight, proactive refresh, per-key locking |
| **Cache avalanche** | Many keys expire close together or the entire cache tier fails | Many requests flood the source concurrently | TTL jitter, source protection, coordinated cache recovery |
| **Scan-driven cache pollution** | Single-pass reads across many real, rarely reused keys | New keys occupy space and evict hot keys | Admission policies, avoid populating cache for batch scans |
| **Cache invalidation race** | Old results are reloaded after deletion | Stale copies can continue being served | Versioning, properly scoped invalidation, loader coordination |

A **non-existent** key queried 1,000 times concurrently can cause **both cache penetration and a cache stampede before the first negative cache entry is stored**. Negative caching solves **repeats after the negative result is written**, while single-flight coalesces concurrent requests **while the negative result is being fetched**. The two techniques complement each other.

**TTL jitter** helps when many keys expire simultaneously; it does not stop a flood of requests using thousands of never-before-seen invalid keys.

## 4. Quantifying Impact: Distinct Key Count Determines Cache Effectiveness

Consider a simple example strictly for analytical practice. Over 60 seconds, an API receives **6,000 requests/second** for non-existent keys.

**Case A: only 200 invalid keys are queried repeatedly.**

Without caching negative results, the source may have to process up to:

\[
6{,}000 \times 60 = 360{,}000\ \text{queries in one minute}.
\]

If the cache stores `NOT_FOUND` for **30 seconds**, assuming each key is loaded **once per TTL cycle**, with no eviction, no races, and evenly spaced requests, the source may only need around:

\[
200 \times \frac{60}{30} = 400\ \text{queries in one minute}.
\]

This is an idealized estimate; real load also depends on key arrival times, single-flight, TTL jitter, read source, multi-tier caches, and errors.

**Case B: every request queries a brand-new invalid key.**

Up to **360,000 distinct negative keys** can appear in one minute, none reused. Here, negative caching **does not reduce initial source queries**; it merely holds a massive pile of useless entries. If each entry—key, value, and overhead—is roughly 200 bytes, 360,000 entries equal about **72 MB** by raw multiplication, excluding backend overhead, replication, and serializers.

Therefore, measure all of the following together:

- **Request rate** for non-existent IDs.
- **Distinct-key rate:** new negative keys per unit of time.
- **Repeat rate** and negative-cache hit ratio.
- **Cost per source read** and impact on legitimate users.
- **Memory/evictions** caused by negative entries.

You cannot tune TTLs or entry caps effectively from a single “lots of 404s” metric.

## 5. First Defense Layer: Validation, Syntax Checks, and Keyspace Bounds

Before querying the cache or database, reject **malformed inputs** that the application can rule out with certainty:

- An ID required to be a positive integer is sent as a long string or negative value.
- A product code has an invalid format, forbidden characters, or exceeds length limits.
- Page/size parameters exceed bounds, or sort/filter values are outside an allowlist.
- The path lacks required tenant/context needed to identify a valid key.

Example:

~~~java
public long parseProductId(String rawId) {
    if (rawId == null || !rawId.matches("[1-9][0-9]{0,17}")) {
        throw new IllegalArgumentException("Invalid product id");
    }
    return Long.parseLong(rawId);
}
~~~

This is an illustrative **syntax check**, not a rule that all product IDs are at most 18 digits. A syntactically valid value like `123456789` can still **not exist** in the DB; validation does not replace existence checks.

### Use Canonical Keys to Increase Hit Opportunities

If `/products/00042` and `/products/42` refer to the exact same object per the API contract, normalize them to a single key form such as `product:v2:t7:42`, avoiding multiple negative entries for the same logical lookup.

However, **do not over-normalize to the point of losing critical dimensions**:

- `tenantId` when each tenant has its own ID space.
- `locale`, schema version, or query conditions if they alter results.
- Permission/user partitioning when visible content or existence differs.

Cache keys **are not an authorization mechanism**. The application must authenticate and authorize on the API path; never let a `NOT_FOUND` cached because user A lacked permissions become “does not exist” for authorized user B.

## 6. Negative Caching: Remembering "Does Not Exist" Intentionally

**Negative caching** stores a record indicating that the authoritative source has confirmed the **object was not found** within a specific query scope. When the same key arrives again within the TTL, the application returns the negative result without querying the DB.

Do not overload `null` to represent both **cache miss** and **cached not found**. If `cache.get(key)` returns `null` for both cases, the program cannot tell whether it needs to query the source.

An explicit data model:

~~~text
Cache lookup states:
    MISS                   // No result in cache yet
    FOUND(product v7)      // Cached product copy
    NOT_FOUND              // Source confirmed absence
~~~

In storage, you can use a **sentinel** or a structured value:

~~~json
{"kind":"NOT_FOUND"}
~~~

For a found value:

~~~json
{"kind":"FOUND","version":7,"data":{"id":42,"name":"Example"}}
~~~

Do not pick a sentinel string that could collide with a valid business value; a `kind` field or explicit type distinguishes states. A not-found record needs a clear key, tenant scope, TTL, and contract version so it is never misapplied.

### Only Cache Negative Results When the Source Truly Confirms Absence

| Source Outcome | Should `NOT_FOUND` Be Stored? | Reason |
| --- | --- | --- |
| Valid query, DB confirms **no row** | **May be cached** | Result can be reused within a short TTL |
| Owning API returns **404 meaning genuinely non-existent** | **May be cached**, if contract is clear | Must consider permissions, eventual consistency, and scope |
| DB connection timeout | **No** | Unknown whether the data exists |
| Source API returns HTTP 500/503 | **No** | Temporary error, not confirmed absence |
| Caller lacks permission | **Must not be cached by default** | 403 or obfuscated 404 is a security decision, not necessarily absent data |
| Replica has not received new record | **Uncertain** | Replica may return a false negative due to replication lag |
| Query throttled or aborted midway | **No** | No evidence the source completed the check |

**Negative caches must store verified absence, never an “unable to check” state.** If the source is unavailable, return errors, perform bounded retries, or use appropriate fallbacks instead of making the system remember false absences for the duration of a TTL.

## 7. Negative TTL: Short, Bounded, and Invalidated on Creation

Suppose `product:t7:42` does not exist and `NOT_FOUND` is cached for **15 seconds**. Three seconds later, an administrator creates product 42 successfully. Without invalidation, valid requests during the remaining 12 seconds may still receive 404.

This is the core trade-off: **a longer negative TTL reduces repeated read load better, but increases the risk of returning "not found" for newly created objects**.

A reference policy for *experimentation*, not universal optimal constants:

| Entry Type | Illustrative TTL | Principle |
| --- | --- | --- |
| FOUND record, rarely changes | 3–5 minutes | Invalidate on update, bound staleness |
| NOT_FOUND record that may appear later | 5–30 seconds | Shorter TTL, delete immediately upon creation |
| IDs guaranteed structurally invalid | No DB/cache needed | Reject via validation |
| Sensitive access decisions | Do not rely solely on negative cache | Authoritative permission checks |
| Source 5xx errors, timeouts | Do not store as NOT_FOUND | Error handling and load limiting |

### When Creating a New Record

When the authoritative source **commits creating product 42**, the write flow must delete or invalidate `NOT_FOUND` across related keys. In a multi-tier cache with Caffeine L1 and Redis L2, account for where negative sentinels reside. Deleting only Redis does not automatically clear Caffeine on other JVMs.

A common pattern is **DB commit → emit event/invalidate cache**; if events can be dropped, use a transactional outbox or observable retry mechanism. If the creation flow requires immediate read-your-writes, short TTLs and asynchronous invalidation alone are insufficient; you need an authoritative read path or appropriate generation/version checks.

**TTL jitter** can stagger expirations across multiple negative keys loaded together, but it is not the primary defense for streams generating brand-new IDs, nor does it replace invalidation when a record appears.

## 8. Caffeine: Caching Both FOUND and NOT_FOUND in a Single JVM

**Caffeine** is a common local cache choice for Java. For negative caching, store a **non-null value** with explicit state, and use per-key loading APIs to reduce duplicate reads within the same JVM.

Example result type:

~~~java
public record ProductLookup(boolean found, ProductDto value) {
    public static ProductLookup missing() {
        return new ProductLookup(false, null);
    }

    public static ProductLookup present(ProductDto value) {
        return new ProductLookup(true, value);
    }
}
~~~

With Caffeine, you can use **Expiry** to assign different TTLs for positive and negative results:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Expiry<String, ProductLookup> expiry = new Expiry<>() {
    private long ttl(ProductLookup value) {
        return TimeUnit.SECONDS.toNanos(value.found() ? 300 : 15);
    }

    @Override
    public long expireAfterCreate(
            String key, ProductLookup value, long currentTime) {
        return ttl(value);
    }

    @Override
    public long expireAfterUpdate(
            String key, ProductLookup value,
            long currentTime, long currentDuration) {
        return ttl(value);
    }

    @Override
    public long expireAfterRead(
            String key, ProductLookup value,
            long currentTime, long currentDuration) {
        return currentDuration;
    }
};

Cache<String, ProductLookup> cache = Caffeine.newBuilder()
        .maximumSize(40_000)
        .expireAfter(expiry)
        .recordStats()
        .build();
~~~

Lookup method:

~~~java
public ProductLookup lookup(String tenantId, long id) {
    String key = tenantId + ":" + id;

    return cache.get(key, k ->
            repository.findByTenantAndId(tenantId, id)
                    .map(ProductLookup::present)
                    .orElseGet(ProductLookup::missing));
}
~~~

Here `cache.get(key, loader)` coordinates competing loads for the same key **within a single Caffeine cache instance**, preventing multiple threads from missing an ID and hitting the DB simultaneously on the first wave. Once the negative entry is written, subsequent accesses within **15 seconds** can hit `ProductLookup.missing()`.

Explicit limitations:

- `maximumSize(40_000)` bounds estimated entry count; a flood of millions of random IDs can still trigger **eviction** of both negative and positive keys.
- Caffeine instances in different JVMs **do not share** negative sentinels and do not synchronize loaders automatically.
- `expireAfterRead` preserves remaining lifetime rather than extending a negative entry on every GET, preventing a continuously queried non-existent ID from keeping its sentinel alive forever.
- The loader must throw on DB errors rather than converting timeouts into `ProductLookup.missing()`.
- Every create/update or permission change must invalidate affected keys according to business boundaries.

This example focuses on caching: repository types, DTOs, imports, and authorization rules must be completed in a real application.

## 9. Redis: Storing Negative Results as Entries with Dedicated TTLs

When multiple Spring Boot instances need to share `NOT_FOUND` results, **Redis** can hold negative sentinels in a shared cache. Crucially, use write operations that attach a TTL so a negative entry never lives indefinitely due to a forgotten expiration.

Conceptual Redis commands:

~~~redis
SET product:v2:t7:999001 '{"kind":"NOT_FOUND"}' EX 15
GET product:v2:t7:999001
TTL product:v2:t7:999001
~~~

`SET ... EX 15` sets both the value and expiration atomically. `GET` then returns the sentinel, **distinct from `nil` when a key is absent**; application parsers must distinguish the two clearly. The 15-second negative TTL is merely an example.

Conceptual Java implementation using **RedisTemplate**:

~~~java
// RedisTemplate<String, ProductLookup> must be configured with an appropriate serializer.
public ProductLookup lookup(String tenantId, long id) {
    String key = "product:v2:" + tenantId + ":" + id;

    ProductLookup cached = redis.opsForValue().get(key);
    if (cached != null) {
        return cached; // FOUND or NOT_FOUND
    }

    ProductLookup loaded = repository.findByTenantAndId(tenantId, id)
            .map(ProductLookup::present)
            .orElseGet(ProductLookup::missing);

    Duration ttl = loaded.found()
            ? Duration.ofMinutes(5)
            : Duration.ofSeconds(15);

    redis.opsForValue().set(key, loaded, ttl);
    return loaded;
}
~~~

**Notes:** `RedisTemplate` requires key and value serializers, and all components across the application must agree on namespaces. Calling `set(..., ttl)` guarantees value + expiration atomically at the Redis level, but the `GET → DB read → SET` sequence remains **non-atomic system-wide**. If 200 instances/requests miss a brand-new negative key concurrently, they can still hit the DB together before the sentinel appears.

With floods of distinct invalid IDs, Redis can reach its memory limit. You need `maxmemory` policies, eviction, TTLs, and **separate capacity budgets for negative entries**, or admission controls against suspicious traffic. **A shared Redis instance does not isolate capacity across cache names or key prefixes automatically.**

## 10. Spring Cache: Why Default Null Caching Can Prolong Penetration

With `@Cacheable`, a common pattern is:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #id",
    unless = "#result == null"
)
public ProductDto getProduct(String tenantId, long id) {
    return repository.findByTenantAndId(tenantId, id).orElse(null);
}
~~~

Here `unless = "#result == null"` **intentionally skips caching null results**. That makes sense if the business does not want absence cached, but it sends every lookup for a non-existent ID straight to the authoritative source. Removing `unless` is **not a universal fix either**, because null caching depends on the backend, configuration, and read-back semantics.

A clearer approach is **returning a stateful result type**:

~~~java
@Cacheable(
    cacheNames = "productLookup",
    key = "#tenantId + ':' + #id",
    sync = true
)
public ProductLookup findProduct(String tenantId, long id) {
    return repository.findByTenantAndId(tenantId, id)
            .map(ProductLookup::present)
            .orElseGet(ProductLookup::missing);
}
~~~

By always returning a **non-null** `ProductLookup`, providers can cache both FOUND and NOT_FOUND where the backend and serializer support it. `sync = true` asks supporting providers to coordinate loads, though a single annotation **does not guarantee distributed single-flight** across all instances.

**Per-result-type TTLs are not configured automatically by the annotation above.** With a fixed `RedisCacheConfiguration.entryTtl(Duration)`, both entry types receive the same TTL. To give FOUND 5 minutes and NOT_FOUND 15 seconds, you need:

- A backend supporting value/result-based TTL in your running library version; or
- Separate write paths/cache names with distinct policies; or
- `RedisTemplate` or Caffeine `Expiry` in a layer that controls TTL explicitly on put.

Do not mix `@Cacheable` and manual Redis writes while **assuming** both paths share keys, serializers, and TTLs. Inspect the actual cache manager, proxy interception, and `@CacheEvict` paths when records are created.

## 11. Bloom Filters: Filtering Out Keys Definitely Not in the Existing Set

A **Bloom filter** is a probabilistic data structure that tests whether a key might belong to a known set. It is especially useful when **most requests use unrepeated invalid IDs**, where negative caching creates many entries with few hits.

A properly built Bloom filter synchronized with the dataset has two answers:

- **Definitely absent:** the key **is definitely not in the set inserted into the filter**, assuming the filter is built and maintained completely. Source queries can be skipped.
- **Possibly present:** the key **might exist**, or is a **false positive**. Must query the cache/authoritative source to confirm.

**Bloom filters can produce false positives**—reporting “possibly present” for a non-existent ID, causing an extra source lookup. For a dataset completely inserted into a standard Bloom filter without mismanagement, there are **no false negatives** for members of the inserted set.

~~~mermaid
flowchart TD
    A["Request for key K, auth and syntax checked"] --> C["Cache lookup"]
    C -->|"HIT FOUND or NOT_FOUND"| V["Return permission-checked result"]
    C -->|"MISS"| B{"Is Bloom filter synchronized?"}
    B -->|"Definitely absent"| N["Skip source query"]
    B -->|"Possibly present"| D["Read authoritative source"]
    B -->|"Freshness uncertain"| D
    D -->|"Data found"| P["Cache FOUND"]
    D -->|"Absent"| Q["Cache NOT_FOUND"]
~~~

### How Do Bloom Filters Differ from Negative Caching?

| Criterion | Negative Cache | Bloom Filter |
| --- | --- | --- |
| What does it store? | Specific absence results of **already queried keys** | A compact representation of **potentially existing keys** |
| Effectiveness when same invalid ID repeats | Usually high | High if the filter screens out the ID |
| Effectiveness when every invalid ID is new | Low without repetition | Can be high if the filter is reliable |
| Storage cost | Per-negative-key entry plus TTL | Bit array / probabilistic structure, no per-key payloads |
| Primary challenge | Returning stale 404s after creation; memory bloat | Synchronizing membership on inserts; false positives |
| Does it verify permissions and real existence? | Does not replace authorization checks | No; “possibly present” does not confirm existence |

### Estimating Bloom Filter Memory

With **n** inserted elements, **m** bits, and **k** roughly independent hash functions, false-positive probability is approximated by:

\[
p \approx (1-e^{-kn/m})^k.
\]

To maintain roughly **1% false positives** for **1 million IDs**, an ideal configuration needs about **9.6 million bits**, roughly **1.2 MB** for the bit array, with about **7 hashes** per query. This is a theoretical calculation excluding metadata, update mechanisms, storage/replication, and library overhead.

Not every system needs a Bloom filter. If the number of non-existent keys is modest and repetitive, negative caching is far simpler. A Bloom filter is worth considering when the **keyspace is large**, invalid-key rates are high, and membership can be maintained reliably.

## 12. A Dangerous Limitation of Bloom Filters: New Data and Unsynchronized Filters

Suppose a Bloom filter is built at 10:00 with existing IDs. At 10:01, the authoritative source creates product 42, but the filter has not been updated yet. A request at 10:01:01 checking the filter may get **“definitely absent”**, even though product 42 **already exists in the database**.

This is not an algorithmic false negative for elements **already added to the filter**; it is **drift between the set the filter represents and the live dataset**. The observable harm is still falsely rejecting a valid record.

### Changes That Must Be Designed

1. **Create:** when generating a new key, update membership and publication state before new requests are allowed to rely on “absent” conclusions, or bypass the filter until synchronized.
2. **Delete:** standard filters do not support arbitrary bit clearing because keys share bits. A deleted key still returning “possibly present” merely causes an **extra source query**, not a false permission grant.
3. **Rebuild:** when rebuilding from a snapshot, handle keys created during the rebuild; use a snapshot + changelog and swap filter versions safely.
4. **Multi-tenant:** partition membership properly by tenant or namespace. Never infer from tenant A's ID that it exists in tenant B.
5. **Filter update failures:** if unsure whether the filter covers recent data, **fail open on membership lookups** (query the source instead of returning filter-based 404s), with monitoring and alerts.

An unsynchronized Bloom filter **must never be allowed to act as the final decider** for data with immediate visibility requirements or access control implications.

If using a counting Bloom filter that supports deletion, design and test its semantics carefully because wrong decrements or sync bugs can cause false negatives. Calling a structure “Bloom” does not replace verifying the update pipeline.

## 13. Single-Flight for Hot Negative Keys: Avoiding Duplicate Loads on an Empty Cache

Negative caching helps requests **after** `NOT_FOUND` has been stored. Yet when a negative key first appears, 300 concurrent requests asking for the same invalid ID can all see MISS and query the DB together.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant D as DB
    A->>C: GET invalid:42
    C-->>A: MISS
    B->>C: GET invalid:42
    C-->>B: MISS
    A->>D: load(42)
    B->>D: load(42)
    D-->>A: NOT_FOUND
    D-->>B: NOT_FOUND
    A->>C: SET NOT_FOUND
    B->>C: SET NOT_FOUND
~~~

The solution is **per-key request coalescing / single-flight**, or an atomic loader API if supported by the provider.

Within **one JVM**, Caffeine `Cache.get(key, loader)` coordinates concurrent loads for the same key inside a single cache instance. Across multiple JVMs, each Caffeine cache can still run its own load. Distributed coordination via Redis may be considered when duplicate loads cause real issues.

A distributed flow requires explicit steps:

~~~text
1. GET cache[key] -> MISS.
2. Try to acquire a per-key lease with an explicit TTL.
3. If lease acquired: recheck cache[key].
4. If still MISS: query source and store FOUND/NOT_FOUND with appropriate TTL.
5. Release lease using atomic compare-token-and-delete.
6. If lease not acquired: bounded wait/backoff, re-read cache,
   or use a fallback protected by rate limits/timeouts.
~~~

**Never run an unconditional DEL on the lock key** after a lease expires: a late worker may delete another worker's lock. Nor does a lease stop an old worker from **SETting a stale result** after a record was just created; high-freshness paths require versions/generations or consistent read sources.

**Per-key single-flight also helps little if every request uses a completely different invalid key.** In that case, prioritize Bloom filters, validation, query throttling, and data source protection.

## 14. Rate Limiting: Stopping Unbounded Streams of New Keys

When callers can invent arbitrary IDs, they can emit thousands of brand-new invalid keys per second. Even if each negative key is cached for 15 seconds, the first query still hits the DB, and negative entries consume memory.

**Rate limiting** or **admission control** caps load along the access path before the DB is overwhelmed:

- Limit by **API route** and query cost.
- Limit by **authenticated identity / tenant / API key** where available.
- Limit by **IP/network** as an additional layer, keeping in mind NATs and proxies can aggregate many legitimate users.
- Apply **global** or per-backend limits to protect sources when many clients act concurrently.
- Enforce **concurrency, timeout, and queue** caps, not just requests/second.

Do not **rate limit solely per key**: bots changing keys on every request bypass per-key caps. Neither should every invalid key become a long-lived abuse counter, as that recreates the exact same cardinality/memory problem as negative caching.

### Distinguishing Overload Rejections from Non-Existence

When thresholds are exceeded, the API may return **429 Too Many Requests** (per contract), without writing `NOT_FOUND` to the cache or treating it as DB-confirmed absence. To protect the source, returning controlled overload responses is usually better than crashing service for legitimate users.

For legitimate traffic with high invalid-ID rates, check UI flows, broken links, pagination, data migrations, client caches, or sync jobs. Do not assume every 404 is an attack; the goal is reducing load while preserving user experience and correctness.

## 15. Impact on Freshness, Security, and API Semantics

### Negative 404 Is Not a Shared Truth for All Users

Some systems intentionally return 404 instead of 403 to **avoid disclosing whether a resource exists**. In that case, 404 can mean “not allowed to know,” not “absent from the database.” Caching 404 globally by ID alone could cause authorized users to receive the unauthorized user's cached result.

Safety requirements:

1. Authenticate and enforce permissions at the right boundary, even on cache hits.
2. Partition keys by tenant/scope dimensions affecting the result.
3. Do not cache security decisions like “allowed or not” with long TTLs if permissions must revoke immediately.
4. Avoid public responses or metrics that allow inferring the existence of sensitive records.
5. Never put raw tokens, cookies, passwords, or sensitive inputs into cache keys or logs.

### Do Not Turn Source Outages into Minutes-Long 404s

A dangerous anti-pattern:

~~~java
try {
    return repository.findById(id).orElse(null);
} catch (Exception ex) {
    return null; // Wrong: turns a DB error into NOT_FOUND.
}
~~~

If that `null` enters the negative cache, one minute of DB errors can falsely mark many valid keys as absent **even after the DB recovers**. Keep transient errors as errors; only cache `NOT_FOUND` on a sufficiently trustworthy source outcome.

### Do Not Use Cache as the Decider for High-Consequence Actions

Inventory reservations, account balances, revoked permissions, or final checkout prices must be verified against the **authoritative source** with appropriate transactions/conditional updates. Negative caching and Bloom filters optimize reads; they do not replace invariant checks at decision time.

## 16. Multi-Tier Design: Caffeine L1, Redis L2, and Authoritative Source

A multi-instance Spring Boot system might flow through:

~~~mermaid
flowchart LR
    A["Caller"] --> B["API instance"]
    B --> L1["Caffeine L1"]
    L1 -->|"MISS"| L2["Redis L2"]
    L2 -->|"MISS"| G["Membership gate (if any)"]
    G -->|"Possibly present"| D["Database / source service"]
    G -->|"Definitely absent and filter reliable"| N["NOT_FOUND"]
    D -->|"Data found"| P["FOUND + TTL"]
    D -->|"Absent"| M["NOT_FOUND + short TTL"]
    P --> L2
    M --> L2
    L2 --> L1
~~~

Three key risks:

**1. Per-instance local negative cache.** If Redis deleted `NOT_FOUND` after record creation while Caffeine on instance B still holds the negative sentinel, requests hitting B still get 404. You need cross-instance L1 invalidation, appropriately short TTLs, or skipping negative storage in L1 when fresh-read requirements are strict.

**2. An unsynchronized shared Bloom filter.** If a filter returns a false negative because it has not received the new ID, deleting the negative entry in Redis still fails to help the miss path when the filter blocks access before the DB.

**3. Redis misses and concurrent loaders across instances.** Redis shares values but does not automatically coordinate the `GET → DB → SET` cycle across clients. Duplicate-load prevention at scale must be designed explicitly; a lock in JVM A does not coordinate JVM B.

If Redis also stores sessions or authoritative state, do not carelessly pick an eviction policy that evicts those keys to make room for negative cache entries. Isolate cache budgets from durability-sensitive data when needed.

## 17. Observability: Measure Penetration, Not Just Total Hit Rate

Metrics must distinguish **valid negative results**, **true cache misses**, and **new-key rates**:

| Group | Metrics | Question |
| --- | --- | --- |
| API | 404 rate, 429 rate, p95/p99 latency by route | Is there a spike in not-found queries? |
| Cache | Positive hits, negative hits, misses, evictions, TTL expirations | Is caching blocking repeated negative keys? |
| Keyspace | Unique negative keys / minute, single-use negative key share | Does negative caching fit the workload? |
| Authoritative source | Not-found lookups / second, DB QPS, latency, connection pool | Are negative queries hitting the DB decreasing? |
| Bloom filter | Definitely-absent rate, false-positive samples, filter age, update lag | Is the filter shedding load without blocking new keys? |
| Concurrency | Concurrent loads/key, follower waits, duplicate loads | Is there a stampede when creating the first negative entry? |
| Capacity | Negative entry count/bytes, positive key evictions | Are negative entries evicting the hot working set? |
| Correctness | False 404s after create, invalidation lag, stale negatives | Are users hitting errors from stale negative caches? |
| Security | Rate-limit hits, load per tenant/consumer, input validation failures | Is a client generating abnormal load? |

Do not let **high-cardinality metrics** become a new source of overload. Never place individual product IDs/user IDs into metric labels or log sensitive values. Use histograms, buckets, counters by cache name/route/tenant class, and distinct-key estimators without exposing raw inputs.

### A Useful Metric: Negative Reuse Rate

\[
\text{Negative hit rate} =
\frac{\text{lookups served from cached NOT\_FOUND}}
{\text{total lookups for keys determined to be absent}}.
\]

The denominator must be defined via sufficiently reliable telemetry, because requests served from cache do not hit the DB to re-verify ongoing absence immediately. In practice, track **negative-hit count** and **source-negative lookup count** separately, combined with sampling/audits to estimate accuracy; never claim exactness from an incomplete ratio.

## 18. Practical Testing: Three Negative Traffic Patterns

A test suite can use **Caffeine**, **Redis**, and a fake repository counting calls. Keep source data constant for baseline comparison, then test three workloads.

### Scenario A — One Non-Existent ID Queried in a Burst

1. Cache starts empty; DB has no ID `t7:999001`.
2. Send 100 concurrent requests within a short window.
3. With uncoordinated `getIfPresent → DB → put`, observe how many times the DB is called.
4. Enable Caffeine's atomic loader or properly scoped single-flight, and compare DB load counts.
5. Keep querying within the negative TTL: expect **negative hits** to rise while the source is not called per request.
6. Wait for TTL expiry: verify valid reload and protection on the next miss.

### Scenario B — Every Request Queries a Different Random ID

1. Send 10,000 requests for 10,000 distinct invalid IDs.
2. Measure source negative lookups and retained negative entries.
3. Confirm pure negative caching **cannot generate hits** without key repetition.
4. Enable appropriate validation/rate limiting or a synchronized Bloom filter; compare source QPS and valid response rates.
5. Verify hot positive keys are not evicted and newly created IDs suffer no false negatives.

### Scenario C — Transitioning from Non-Existent to Existing

1. Query ID 42 while absent from the source; cache `NOT_FOUND` with a 15-second TTL.
2. Create ID 42 and commit to DB.
3. Actively inspect responses before/after invalidation on every Caffeine instance and Redis.
4. If a Bloom filter exists, test the window before the filter is updated.
5. Verify new reads see `FOUND` within the freshness SLA; if immediacy is required, negative caching must not block authoritative reads.

### Scenario D — Source Errors and Authorization

1. When the source times out/503s, verify no new `NOT_FOUND` sentinel is written.
2. Intentionally trigger a permission-hiding 404, then test with an authorized user: results must never bleed across contexts.
3. Verify keys across different tenants never mix results.
4. Send requests exceeding limits and confirm the API returns a dedicated overload status without writing fake 404 entries.

Tests must inspect **final source state, cache value/TTL, load counts, invalidation, and actual user responses**. A test counting only HTTP 404 statuses does not prove cache penetration is solved.

## 19. Design Scenario: Product Lookup API Under ID Scanning

Suppose a retail service runs **8 Spring Boot instances**, per-JVM Caffeine, shared Redis, and a database containing **1 million products**. `GET /products/{id}` receives 8,000 requests/second; during a bot campaign, **5,000 requests/second** target non-existent IDs, mostly brand new.

**Initial analysis:**

- Caching only `FOUND` data lets most of the 5,000 requests/second pass through the cache.
- Adding only `NOT_FOUND` with a 30-second TTL still sends thousands of brand-new IDs to the DB on first sight, bloating Redis.
- Adding only per-key single-flight brings little benefit because distinct IDs are too numerous.
- Using only a Bloom filter unsynchronized with new product creation can wrongly reject real shoppers.
- Rate limiting all users uniformly can harm legitimate traffic behind NAT or customers browsing the catalog.

**A multi-layer plan to deploy and measure:**

1. **Characterize traffic:** separate authenticated users, legitimate crawlers, broken links, and anomalous sources. Measure unique negative keys, source-negative QPS, and p99.
2. **Validation:** reject malformed IDs, abnormal lengths, and invalid parameters; normalize keys by tenant and schema.
3. **Protect the backend:** enforce rate limits per caller/tenant and a global budget so an unbounded keyspace cannot exhaust the connection pool.
4. **Negative caching:** store `NOT_FOUND` with short TTLs and bounded capacity for repeated keys; never cache DB/timeout errors.
5. **Single-flight:** coalesce concurrent requests for the same invalid ID within a JVM; consider cross-instance coordination if duplicate misses remain significant.
6. **Bloom filter (if justified):** estimate potential benefit, then build from the authoritative ID set; rely on absent verdicts only when update/rebuild pipelines are trustworthy, otherwise query the source.
7. **Product creation path:** post-commit, invalidate negative caches in Redis/Caffeine; update membership and versions per freshness contract.
8. **Observe and tune:** compare negative source QPS, p95/p99, positive hit rate, cache capacity, false 404s post-create, and filter false-positive rates.

The goal is not “zero 404s ever” or “never query the DB for invalid IDs.” The goal is **handling absence accurately**, eliminating unnecessary repeated queries, preventing keyspace abuse, and preserving authoritative capacity for legitimate requests.

## 20. Pre-Production Checklist

Policy can be expressed at the architectural level:

~~~yaml
# Architectural illustration, not a runnable Spring configuration
cache: product-lookup
sourceOfTruth: product-service
cacheKeyDimensions: [schemaVersion, tenantId, productId]
positiveResult:
  ttlSeconds: 300
  invalidateOn: [product-update, product-delete]
negativeResult:
  representation: explicit-not-found-value
  ttlSeconds: 15
  maxEntries: bounded
  invalidateOn: [product-create, relevant-permission-change]
  doNotCache: [timeouts, 5xx, unknown-permission-state]
loadCoordination:
  local: caffeine-atomic-get-or-load
  distributed: only-if-measured-necessary
penetrationDefense:
  inputValidation: enabled
  rateLimit: by-caller-plus-backend-budget
  bloomFilter: optional-and-freshness-aware
observability:
  - negative-cache-hit
  - source-not-found-qps
  - distinct-missing-keys
  - positive-key-evictions
  - stale-negative-after-create
  - request-p99
~~~

Before deploying, confirm:

1. **What truly counts as “non-existent”?** Does the authoritative source answer reliably, or could 404 indicate unauthorized/lagging replica?
2. **Do keys cover every required dimension?** Could tenant, user scope, filters, or version change the result?
3. **How long do negative results live, and how are they cleared on create?** A short TTL is only a safety net.
4. **Are negative IDs repeated or always new?** This decides the value of negative caching versus Bloom filters and rate limits.
5. **Is same-key loading coordinated at the right scope?** Local Caffeine differs from multi-instance Redis.
6. **Is there a memory budget?** Negative entries must not crowd out hot positive keys.
7. **Have source errors, creation, authorization, and multiple instances been tested?** Never turn timeouts into 404s or wrongly block valid resources.

## 21. Conclusion: Protecting the Authoritative Source Without Caching False Absence

**Cache penetration is a stream of requests for non-existent keys that continuously miss the cache and hammer the authoritative source.** Negative caching works well when negative keys **are queried repeatedly**; Bloom filters can stop many **new** negative keys when membership is properly maintained; validation, rate limiting, and concurrency controls protect the source under abnormal traffic. Each defense carries its own trade-offs in freshness, access control, capacity, and operations.

In **DATA_CACHING**, use **Caffeine** to coordinate loading and cache negative results within a JVM, **Redis** to share TTL-bounded sentinels across instances, and **Spring Cache** with explicit result types so negative caching is never skipped simply due to `null`. Always govern TTLs, eviction, invalidation, and memory, and measure real impact. **Never trade an expensive 404 flood for a system that serves false 404s for newly created records or legitimately accessible data.**
