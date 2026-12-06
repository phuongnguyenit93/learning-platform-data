# Preventing Inputs from Generating Unbounded Key Counts

> **Module:** DATA_CACHING · **Chapter:** Security
>
> Caches exist to reduce latency and origin load, yet caching itself can become a resource-exhaustion target: an actor sends thousands of varying URLs, keywords, filters, IDs, headers, or invalid tenants so the app continuously creates **new, rarely re-read keys**. Redis memory climbs, Caffeine churns/GCs, hit rates collapse, and the database is flooded because every request misses. That is **cache key cardinality explosion / cache pollution**, simultaneously a performance and security issue. Prevention requires governing **the input space permitted to form keys**, **which requests are admitted to cache**, **per-scope capacity**, and **origin hit rates**; TTLs or hashed keys alone are insufficient.

In DATA_CACHING, the goal is not banning every variable query, but serving legitimate users, isolating tenants/principals, reducing costs across Caffeine/Redis/Spring Cache/HTTP caches, and maintaining correctness and freshness. Numbers in this lesson are illustrative design examples to be calibrated against real workloads and budgets.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **long cache keys**, **high distinct key counts**, **new-key creation rates**, and **low reuse ratios**, understanding why each needs a different control.
2. Spot attack paths across search text, filters, sorting, pagination, user-controlled IDs, locales, headers, query strings, and dynamic cache names.
3. Estimate key cardinality from the product of variant dimensions, value sizes, and key creation rate—never mistaking TTLs for attack prevention.
4. Validate and normalize inputs according to **true query semantics** before building keys, capping length, value counts, dimensions, and allowed ranges.
5. Design **canonical cache keys** with fixed structures, tenant/permission isolation, schema version control, and no raw secrets/PII.
6. Apply **cache admission policies**: not every valid request deserves caching—especially random or single-use queries.
7. Combine Caffeine `maximumSize`/`maximumWeight`/eviction, Redis TTL/`maxmemory`/eviction, per-tenant quotas, and cache-write limits while knowing each tool's limits.
8. Use Spring Cache and query paths with **pre-cache-hit validation/auth**, avoiding `@Cacheable` over arbitrary inputs.
9. Separate protecting **cache capacity** from protecting **DB/origin QPS** when actors intentionally send constant-miss keys.
10. Design contention tests, tenant isolation tests, cardinality/eviction alerts, and cache-flood runbooks.

**Central question:** If a client sends one million syntactically valid requests, each generating a distinct key, what stops that client from filling the cache, evicting everyone else's hot keys, and forcing every request back to the origin?

## 2. How Inputs Become a Resource Attack

### 2.1. Even Short Cache Keys Can Cause DoS

Suppose a controller writes:

~~~java
@Cacheable(
    cacheNames = "productSearch",
    key = "#keyword + ':' + #page + ':' + #size"
)
public SearchResult search(String keyword, int page, int size) {
    return repository.search(keyword, page, size);
}
~~~

If a client sends `keyword=abc000001`, `keyword=abc000002`, ..., every call spawns a new key. Strings need not be long: **one million short keys** still consume huge memory, Redis metadata, Caffeine heap, and origin capacity. Worse, this key **omits tenant, locale, sort, and permission scope** if those alter results, causing correctness/security bugs too.

### 2.2. Attacks Can Use Completely Valid Inputs

~~~text
GET /api/search?q=desk-a1b2c3&page=0
GET /api/search?q=desk-a1b2c4&page=0
GET /api/search?q=desk-a1b2c5&page=0
...
~~~

Every request passes standard validation (short strings, no SQL injection), yet results rarely repeat. The cache fills with "valid junk"; hit ratios plummet and workloads hammer the DB. **Injection prevention** and **cache key explosion prevention** are distinct goals.

### 2.3. Amplification Chain Diagram

~~~mermaid
flowchart TD
    U["Client sends high-variance inputs"] --> V["API parses + validates"]
    V --> K["Generates new key per variant"]
    K --> C["Caffeine/Redis MISS"]
    C --> D["DB/search index load"]
    D --> P["PUT value + metadata into cache"]
    P --> M["Memory and key count climb"]
    M --> E["Eviction of valid hot keys"]
    E --> C
    C --> L["Latency/pool saturation/timeouts"]
    L --> R["Retry amplification"]
    R --> U
~~~

Core failure chain: **key-space amplification → cache pollution → eviction churn → origin overload**. A memory cap prevents OOM, yet as random keys continually evict hot entries, hit ratios drop and the database can still collapse.

## 3. Distinguishing Four Key Metrics

| Metric | Meaning | Attack Example | Primary Control |
| --- | --- | --- | --- |
| **Key length** | Bytes per single key | 1 MB input concatenated straight into Redis key | Bound inputs, canonical fingerprints, reject oversized payloads |
| **Distinct key cardinality** | Number of unique keys present/seen | 500,000 unique searches | Cache admission, per-scope quotas, capacity bounds |
| **New-key rate** | Unseen keys per time window | 10,000 new keys/sec | Rate limiting/abuse detection, write admission, origin bulkheads |
| **Reuse frequency** | Reads per individual key | Each key used exactly once | Skip caching one-off queries; prioritize hot keys |

Fixed-length SHA-256 keys **solve only length/formatting**, not turning a million distinct inputs into one key. Redis `EX 60` bounds each key's lifetime; **it does not stop the next 60 seconds from spawning hundreds of thousands more keys**.

### 3.1. Rough Capacity Math

Suppose an endpoint handles 4,000 req/s, where 60% use unseen keys admitted into cache with a 120s TTL:

~~~text
New keys/s                 = 4,000 × 60% = 2,400
Approx. live keys          = 2,400 × 120 = 288,000
Estimated entry footprint  = 1.5 KiB (key + value + overhead, assumed)
Ideal capacity             ≈ 432,000 KiB ≈ 422 MiB
~~~

This is **not** an exact Redis/Caffeine measurement: actual overhead depends on allocators, encodings, object graphs, replication, fragmentation, key/value sizes, serialization, and eviction. At higher traffic, mass expiration + replacement spikes CPU churn even while memory looks flat.

### 3.2. Cartesian Product of Dimensions Creates Huge Combinations

~~~text
100 categories
× 4 sort modes
× 50 page indexes
× 20 page sizes
× 8 locales
= 3,200,000 possible key combinations
~~~

Not all 3.2 million combinations will be queried, yet it exposes the **risk** when concatenating every parameter without admission/budgets. Adding free-text keywords, session tokens, or timestamp query params expands the space virtually without bound.

## 4. Inventory Every Input Affecting Keys

| Input Source | Example | Why It Is Risky |
| --- | --- | --- |
| Free-text search keyword | `q=abc123...` | Nearly every request generates a unique keyword |
| Filter ranges | `minPrice=10001&maxPrice=20993` | Two integers yield endless combinations |
| Sort and order | `sort=price,-rating,...` | Arbitrary sort chains multiply permutations |
| Offset/page/cursor | `page=1000000`, random cursor UUID | Deep queries, single-use results, heavy origin cost |
| Page size | `size=1...10000` | Every size spawns a new variant and payload size |
| Locale/currency | `lang=vi-VN-xxxx` | Unbounded headers cause variant explosions without allowlists |
| Request headers | `User-Agent`, `X-Request-ID`, `Accept-Language` | High-uniqueness headers keyed directly explode cardinality |
| Path parameters | `/products/random-uuid` | Miss/negative-cache penetration for non-existent IDs |
| Tenant/user scope | Arbitrary client `tenantId`/`userId` | Both inflates keys and risks cross-tenant leaks |
| HTTP cache/CDN | Query tracking params, `Vary: *`/Cookie | Fragments edge caches, cuts hits, raises edge bills |
| Dynamic app cache regions | Cache names built from user/filter | Unbounded cache instances/regions defeat aggregate quotas |

**Security requirement:** derive tenant/identity from a verified authenticated context, never trusting user-supplied `tenantId` as authorization. Moreover, even properly scoped keys can be abused for variant flooding; **tenant isolation** and **cardinality control** are two separate defenses.

## 5. Shrink the Input Space Before Considering Caching

### 5.1. Validate Against an Endpoint Contract

Every parameter needs business-meaningful bounds, not merely a generic regex:

| Parameter | Suggested Rule | Illustrative Example |
| --- | --- | --- |
| `category` | Pick from accessible enums/categories | `DESK`, `CHAIR`, `LAMP` |
| `sort` | Allowlist orders backed by indexes/plans | `POPULAR`, `PRICE_ASC`, `PRICE_DESC` |
| `size` | Cap maximum value size and query cost | 10, 20, 50; never 10,000 |
| `page` | Max page or official cursor; cap deep pagination | 0–20 for public browsing |
| `locale` | Parse per standard and map to supported locales | `vi` or `en` |
| `keyword` | Cap UTF-8 bytes and code points; define cache bypass | Max 64 code points, 256 bytes; skip caching arbitrary keywords |
| `filter count` | Cap condition count, choices, and logic depth | Reject arbitrarily nested filter trees |
| `tenant` | Derive from authenticated identity, check permissions | Never trust query param as authority |

Table numbers are **examples**, not universal rules. Legal-search APIs may need longer keywords; log-search APIs may need different cursors. What matters is an explicit **cost contract** and a policy against caching random variants.

### 5.2. Reject Before Cache Lookup and Before Origin Queries

Requests like `page=-1`, `size=500000`, or `sort=random-expression` should fail at the boundary with validation errors **before** building keys, allocating results, or hitting the DB. Similarly, cap overall request-line/query-string lengths and parameter counts at the gateway/framework rather than waiting for SpEL or Redis.

Note: rejecting invalid inputs blocks only **one attack vector**. Valid 8-character random strings can still spawn millions of keys. Pair validation with an **admission policy**.

### 5.3. Canonicalize Based on Query Semantics

If the repository searches case-insensitively and trims whitespace, `Desk`, ` desk `, and `DESK` normalize to one canonical term. If searches are case-sensitive, **never** lowercase blindly or distinct queries collide. Likewise:

- Unicode NFC/NFKC: pick only the normalization matching DB/search engine matching; do not merge semantically distinct characters.
- Default sort: if omitted equals `POPULAR`, normalize to the same canonical value without losing directionality.
- Unordered filter lists: sort and deduplicate after validation; keep order if order genuinely changes output.
- Prices and timestamps: normalize to the origin query's units/currency/timezone without dropping meaningful precision.
- URLs: avoid gateway/app/CDN parser mismatches—especially encoded slashes, duplicate params, and query normalization.

**Preserve correctness:** Two requests share a cache key only when their permitted outputs **are genuinely identical per contract**, including tenant, permissions, projection, locale, and snapshot/version.

## 6. Strategy Design: Valid Requests Are Not Always Worth Caching

A request can be valid and served within origin budgets yet **still denied admission to shared caches**. Separate "serve from origin" from "store in cache."

| Request | Served? | Cached? | Reason |
| --- | --- | --- | --- |
| Popular category browse, page 0, default sort | Yes | Usually yes | High reuse across callers |
| Category browse pages 1–2, standard size | Yes | Maybe | Significant reuse if observed |
| Rare arbitrary keyword search | Yes, after origin admission | Usually no | One-off key; pollutes cache |
| Curated hot-keyword search | Yes | Maybe | Allowlisted or proven high reuse |
| Very deep, expensive pagination | May reject or handle specially | Usually no | Cuts DB/cursor amplification risk |
| Request with random tracking header | Ignore header if output unaffected | Never key on that header | Prevents pointless variants |
| Invalid input | Reject | No | Zero key/DB work |
| Sensitive permission/account query | Only post-auth | Dedicated security policy or bypass | Never shared-cache cross-principal |

### 6.1. Three Distinct Protection Layers

~~~mermaid
flowchart TD
    U["Untrusted HTTP input"] --> V{"Parse/validate/normalize"}
    V -->|"Invalid"| X["400/422 or suitable error, no key created"]
    V -->|"Valid"| A["AuthN/AuthZ + tenant scope"]
    A --> Q{"Cache eligible?"}
    Q -->|"Curated / reused query"| C["Bounded Caffeine/Redis lookup"]
    Q -->|"Ad hoc / one-off query"| S["Origin admission, no cache put"]
    C -->|"Hit valid scope/version"| H["Return value"]
    C -->|"Miss"| S
    S --> B{"Origin budget left?"}
    B -->|"No"| R["429/503/degrade per contract"]
    B -->|"Yes"| DB["DB/search index with deadline"]
    DB --> P{"Eligible + fill budget + bounded value?"}
    P -->|"Yes"| PUT["Admit to cache with TTL/capacity"]
    P -->|"No"| Y["Return result, skip cache fill"]
~~~

**Never omit origin admission** on cache-bypassed queries. Skipping cache for random keywords while running expensive DB queries for all of them merely shifts the DoS to the origin. Bypassed traffic needs dedicated rate limits, bulkheads, and query-cost caps.

### 6.2. Frequency-Based Admission: Bound the Counters Too

One approach admits keys only after seeing a fingerprint at least twice within a window. Yet keeping exact counters for **every** new fingerprint turns the counter map into a second cardinality DoS. Use memory-bounded sketches/windows, doorkeeper sampling, or bounded-size/TTL counters with quotas. Every probabilistic structure has false positives/negatives; measure behavior rather than claiming any algorithm blocks 100% of one-off keys.

### 6.3. Query Allowlists Beat Complex Algorithms

For catalogs, cache only UI-curated queries: valid category + sort, fixed size, early pages. Route free-text search to budgeted search origins, or cache only statistically verified hot queries. A **static allowlist** is far easier to audit initially than a clever adaptive admission engine.

## 7. Java: Parsing, Normalizing, and Determining Cache Eligibility

Java 17 example for a public catalog endpoint. Authenticated context values come from the server; never trust client-provided `tenantId` as proof of permission.

~~~java
// CatalogSort.java
package com.example.caching;

public enum CatalogSort {
    POPULAR,
    PRICE_ASC,
    PRICE_DESC;

    public static CatalogSort parse(String raw) {
        if (raw == null || raw.isBlank()) {
            return POPULAR;
        }
        try {
            return valueOf(raw.strip().toUpperCase(
                    java.util.Locale.ROOT));
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Unsupported sort");
        }
    }
}
~~~

~~~java
// VerifiedCatalogQuery.java
package com.example.caching;

public record VerifiedCatalogQuery(
        long tenantId,
        String category,
        String keyword,
        CatalogSort sort,
        int page,
        int size,
        String locale,
        long datasetEpoch,
        boolean cacheEligible
) {}
~~~

~~~java
// CatalogQueryValidator.java
package com.example.caching;

import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class CatalogQueryValidator {
    private static final Set<String> CATEGORIES =
            Set.of("DESK", "CHAIR", "LAMP");

    public VerifiedCatalogQuery verify(
            long authenticatedTenantId,
            String categoryRaw,
            String keywordRaw,
            String sortRaw,
            int page, int size,
            String localeRaw,
            long datasetEpoch) {

        if (authenticatedTenantId <= 0 || datasetEpoch < 0) {
            throw new IllegalArgumentException("Invalid scope");
        }
        if (page < 0 || page > 20) {
            throw new IllegalArgumentException("Page exceeds policy");
        }
        if (size != 10 && size != 20 && size != 50) {
            throw new IllegalArgumentException("Unsupported page size");
        }

        String category = categoryRaw == null
                ? "DESK"
                : categoryRaw.strip().toUpperCase(Locale.ROOT);
        if (!CATEGORIES.contains(category)) {
            throw new IllegalArgumentException("Unsupported category");
        }

        String locale = localeRaw == null
                ? "vi"
                : localeRaw.strip().toLowerCase(Locale.ROOT);
        if (!locale.equals("vi") && !locale.equals("en")) {
            throw new IllegalArgumentException("Unsupported locale");
        }

        String keyword = keywordRaw == null
                ? ""
                : Normalizer.normalize(
                        keywordRaw.strip(), Normalizer.Form.NFC);
        if (keyword.codePointCount(0, keyword.length()) > 64
                || keyword.getBytes(StandardCharsets.UTF_8).length > 256
                || keyword.codePoints()
                          .anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Invalid keyword");
        }

        CatalogSort sort = CatalogSort.parse(sortRaw);
        // Curated browse queries have high reuse.
        // Valid free-text searches still hit origin without caching.
        boolean cacheEligible = keyword.isEmpty()
                && page <= 3;

        return new VerifiedCatalogQuery(
                authenticatedTenantId,
                category,
                keyword,
                sort,
                page,
                size,
                locale,
                datasetEpoch,
                cacheEligible);
    }
}
~~~

**Pre-production checks:** Origin queries must use the normalized `category`/`sort`/`locale`; internal keyword separators/spaces must match search semantics; gateways/servlets must cap HTTP request sizes and parameter counts; verify tenant permissions **before** using the verified query. This checks byte lengths and control characters without catching all Unicode confusables or random-keyword spam. `page<=3` is an illustrative admission rule, not an origin rate-limit substitute.

## 8. Building Stable, Bounded Keys Without Compromising Security Scope

### 8.1. Never Concatenate Arbitrary Inputs

~~~text
Wrong:
  "search:" + userQuery + ":" + sort + ":" + page

Problems:
  - Key bloats with input size.
  - ':' inside inputs creates ambiguity.
  - Missing tenant/locale/permission scope/dataset revision.
  - Unnormalized params spawn duplicate logical keys.
  - Exposes keywords, emails, tokens in Redis/logs.
~~~

Good keys reflect the domain's **selected result**: schema/serializer version, tenant/visibility, normalized query, sort, pagination, locale, dataset epoch, and any output-affecting dimensions. Decide whether a user-specific query is allowed in shared caches **before** generating keys; hashing a username does not make a private result public.

### 8.2. Length-Prefixed Canonical Encoding + Fingerprinting

~~~java
// CatalogKeyFactory.java (Java 17)
package com.example.caching;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class CatalogKeyFactory {
    private CatalogKeyFactory() {}

    public static String key(VerifiedCatalogQuery q) {
        if (q == null) {
            throw new IllegalArgumentException("Missing verified query");
        }
        try {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            DataOutputStream data = new DataOutputStream(buffer);

            writeField(data, "catalog-search-schema-v4");
            data.writeLong(q.tenantId());
            writeField(data, q.category());
            writeField(data, q.keyword());
            writeField(data, q.sort().name());
            data.writeInt(q.page());
            data.writeInt(q.size());
            writeField(data, q.locale());
            data.writeLong(q.datasetEpoch());
            data.flush();

            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(buffer.toByteArray());
            return "catalog-search:v4:" + HexFormat.of().formatHex(digest);
        } catch (IOException | NoSuchAlgorithmException error) {
            throw new IllegalStateException("Cannot create cache key", error);
        }
    }

    private static void writeField(
            DataOutputStream data, String value) throws IOException {
        if (value == null) {
            throw new IllegalArgumentException("Null key dimension");
        }
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        data.writeInt(bytes.length);
        data.write(bytes);
    }
}
~~~

`length-prefix` prevents ambiguity when values contain delimiters; numeric fields encode with fixed types and order. SHA-256 produces a fixed-length fingerprint with negligible accidental collision risk in typical designs, **yet does not stop millions of distinct inputs from creating millions of fingerprints**. Never claim SHA-256 makes keys fully anonymous: low-entropy inputs can be guessed offline; restrict log/metric exposure and consider HMAC with managed secrets when hiding key values is required.

### 8.3. Synchronize Key Contracts Across Every Cache Layer

If Caffeine keys only include `category+page` while Redis keys include `tenant+category+page`, L1 serves cross-tenant responses even though Redis partitioned properly. If HTTP/CDN caches `/search?q=x` without locale/visibility separation, the outer tier leaks too. Enforce a **shared cache-key contract** tested across L1/L2, plus aligned HTTP cache definitions.

### 8.4. Key Hashing Never Replaces Permission Checks

~~~text
Authorization:
  verify authenticated principal can read tenant 42.

Canonical query:
  tenant=42, category=DESK, page=0, locale=vi.

Cache lookup:
  use fingerprint of approved scope.
~~~

Never grab tenant from a query string and treat an "encrypted-looking" hash key as proof of access. Users can still probe other tenants; execute auth **before cache hits** within appropriate request scopes. If queries contain role-filtered rows, avoid shared caching or include versioned permission/visibility scope in keys while still authorizing at usage points.

### 8.5. Fixed Cache Names—Never Create Regions from Input

Avoid:

~~~java
// DO NOT use with untrusted input.
Cache cache = cacheManager.getCache("search-" + rawKeyword);
~~~

Some cache managers auto-create regions dynamically; diverse inputs spawn unbounded cache regions, each with metadata/structures escaping global quotas. Use **preconfigured fixed cache names** like `catalogSearchV4`, applying namespaced/tenant keys, capacities, and admission within them. If per-tenant regions are ever needed, enforce strict lifecycles, tenant allowlists, and region-count caps.

## 9. Per-Tenant Limits: Cost Isolation Is Also Security

A global `maximumSize=100000` bounds total heap, yet cannot stop tenant A from inserting 95,000 one-off keys and evicting tenant B's hot keys. Quotas must cover **both cache capacity and origin cost**:

| Budget | Per Tenant / Workload Class | Over-Budget Consequence |
| --- | --- | --- |
| Request rate | Searches/lookups per second | Reject/throttle per policy |
| Unique-key admission | New fingerprints admitted per window | Skip caching new queries while still enforcing origin admission |
| Cache entries/weight | Retained entry count or byte weight | Skip puts or evict within permitted partition |
| Origin QPS/concurrency | Actual DB/search calls | Bounded queue / reject / degrade |
| Refresh/warmup | Concurrent background jobs | Defer or drop low-priority refreshes |

### 9.1. Illustrative Quota Table

~~~text
Tenant class: standard
  HTTP search requests: <= 20/s (bounded burst)
  New cacheable fingerprints: <= 5/s
  Approximate cache bytes retained: 8 MiB
  Fallback DB queries: <= 3/s when Redis fails

Tenant class: enterprise
  Budgets vary by contract and shared capacity.
~~~

These are not fixed recommendations. Per-tenant quotas may require **cluster-wide** coordination because 20 pods each allowing 5 keys/s equals 100 keys/s uncoordinated. Size against HPA max replicas, batch retries, and real DB limits.

### 9.2. Never Use an Unbounded Map to Count Unique Keys

~~~java
// Unsafe when fingerprints come from unbounded input.
Map<String, Integer> seenCount = new ConcurrentHashMap<>();
seenCount.merge(userFingerprint, 1, Integer::sum);
~~~

That map becomes a second memory DoS. Use memory-bounded sketches/windows, TTL + max-size evicting counters, or strict memory-budgeted rate/admission limiters. When eviction drops counts, understand false-positive/negative trade-offs and never promise hard caps.

### 9.3. Shared Redis Does Not Enforce Per-Tenant Quotas Automatically

Prefix `tenant42:` organizes keys and debugging; it is **not** Redis quota isolation. Instance `maxmemory` and eviction act globally, offering tenant B no 8 MiB guarantee. True quotas need atomic admission counters or isolated partitions/instances, with failure handling when quota stores fail. Never run `SCAN tenant:*` per request to count keys—full scans overload Redis and never return atomic snapshots.

### 9.4. Per-User Keys Reduce Shared Cache Hit Rates

When a public catalog is identical for everyone, adding `userId` creates one copy per user, exploding cardinality and slashing reuse. Conversely, when output depends on user/permissions, **dropping user scope for hit rate** leaks data. Choose granularity strictly by **what alters the representation**, never by hit-rate targets alone.

## 10. Caffeine: Bounded Heaps Are Necessary, Not Sufficient

### 10.1. Bounding by Size and TTL

~~~java
// LocalCacheConfig.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalCacheConfig {
    public Cache<String, String> newLocalSearchCache() {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

`maximumSize` bounds entry count (per library eviction/maintenance) to prevent unbounded growth, while `expireAfterWrite` limits age from write. Never equate 20,000 entries with a fixed RAM budget: values might be 2 KB or 2 MB JSON strings with varying heap overhead. An actor flooding new keys causes **constant entry churn**, pushing hot keys out even while `maximumSize` holds.

### 10.2. Use `maximumWeight` for Variable-Size Values

~~~java
// WeightedLocalSearchCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class WeightedLocalSearchCache {
    public Cache<String, String> newCache() {
        return Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, String json) -> {
                    long estimate = 128L
                            + 2L * key.length()
                            + 2L * json.length();
                    return (int) Math.min(Integer.MAX_VALUE, estimate);
                })
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

Weight `2 × chars + 128` is **only an estimate**; JVMs have compact strings, object references, index overhead, GC, nested DTOs, serialization, and fragmentation. For real JSON, measure UTF-8 bytes or type-specific memory estimates and benchmark post-GC heaps. Caffeine eviction runs asynchronously during maintenance, not as a nanosecond-exact byte quota.

### 10.3. Admission Policy Still Matters

Caffeine uses smart retention algorithms (like TinyLFU eviction/admission), **yet does not replace** rejecting random queries and capping origin cost. One-off misses may disturb hot keys less than pure LRU, yet the DB still absorbs every miss. Never enable `refreshAfterWrite` across all unique keys without capping refresh concurrency.

### 10.4. Pod Count Multiplies Cache Heap

20 pods × 64 MiB target cache weight ≈ 1.28 GiB distributed across JVMs, before object overhead and additional cache regions per pod. Autoscaling expands total footprint; **local bounded caches are not global per-tenant quotas**.

## 11. Redis: TTL, `maxmemory`, and Eviction Do Not Stop Key Explosions

### 11.1. Bounded Keys and Values

~~~redis
SET catalog-search:v4:12ab... "{\"items\":[...]}" EX 45
TTL catalog-search:v4:12ab...
MEMORY USAGE catalog-search:v4:12ab...
~~~

Illustrative commands; `12ab...` and truncated JSON are display placeholders, not valid app fingerprints. Real Redis clients must use proper codecs, atomic TTLs on write (e.g. `SET ... EX`), payload size caps before writing, and never `KEYS *` loops in production to count keys.

### 11.2. Eviction Options

| Redis Policy | Behavior at Memory Limit | Trade-Offs |
| --- | --- | --- |
| `noeviction` | Rejects memory-increasing writes at limit | Cache PUTs fail; handlers and origin fallbacks must stay safe |
| `allkeys-lru` | Evicts least recently used keys | One-off traffic causes churn; no fairness guarantee |
| `allkeys-lfu` | Prioritizes frequently accessed keys via approximation | Helps hot keys yet cannot stop new-key origin load |
| `volatile-lru`/`volatile-ttl` | Evicts among keys with expiry | If other keys lack TTLs, suitable eviction candidates may run out |

Redis offers additional policies depending on version; verify actual settings and workloads. **Never** mix best-effort caches with durable/atomic coordination state under arbitrary `allkeys-*` eviction—eviction can drop critical business state.

### 11.3. TTL Bounds Entry Age, Not Key Creation Rate

Sending 5,000 new keys/s with `TTL=60s` holds roughly 300,000 keys at steady state. Cutting TTL to 30s halves live keys **while the origin still suffers 5,000 misses/s** if every key is read once. You still need cache admission, rate limits, and bounded origin reads.

### 11.4. `maxmemory` Is Not a Hard Cap for Every Cost

`maxmemory`/eviction manages part of Redis memory, yet CPU, allocator fragmentation, replica buffers, metadata, networking, and persistence remain. Some memory overhead falls outside eviction accounting; keep headroom and track `used_memory`, `used_memory_rss`, fragmentation, `evicted_keys`, `expired_keys`, `keyspace_hits/misses`, latency, and command rates. Never assume "Redis hasn't OOMed" means "no cache pollution."

### 11.5. Never Run `SCAN` Per Request for Quotas

~~~text
Every GET/PUT:
  SCAN MATCH tenant42:* COUNT ...
  if fewer than 5000 keys, allow SET
~~~

Expensive on large keyspaces, non-atomic (so counts drift or duplicate), and racy across concurrent writers. True quotas require synchronized admission state, atomic counters with lifecycle bounds, or isolated partitions. Approximate unique-key budgets must be treated as **estimates**, not guaranteed hard caps.

### 11.6. Redis Cluster and Namespaces

In Redis Cluster, a huge tenant using hash tag `{tenant42}` forces all its keys onto one shard. That aids same-slot multi-key atomicity while creating a **hot shard**. Avoid tenant hash tags purely for key grouping without transactional slot needs; prefer balanced hash distribution, logical per-tenant quotas, and app-level workload caps. Readable prefixes **do not** alter Redis Cluster hash-slot placement unless `{...}` hash tags are used.

## 12. Spring Cache: Cache Only Admitted Queries

### 12.1. Separate the Security Facade from the Cached Loader

With Spring AOP, code inside `@Cacheable` **may not run on cache hits**. Place identity checks, tenant authorization, and input normalization **before** calling the cached bean:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant F as SearchFacade
    participant A as Auth + Validator
    participant C as Spring Cache Proxy
    participant S as SourceLimiter
    participant DB as Database
    U->>F: GET /catalog/search?...
    F->>A: Auth tenant + parse/validate/canonicalize
    A-->>F: VerifiedCatalogQuery
    F->>C: search(verified)
    alt cacheEligible and hit
        C-->>F: Stored result for approved scope
    else cache bypass or miss
        C->>S: Admission request
        S->>DB: Bounded source query
        DB-->>S: Result
        S-->>C: Result
        C-->>F: Result; optional cache fill
    end
    F-->>U: Response
~~~

### 12.2. Spring Service with Pre-Lookup `condition`

~~~java
// CachedCatalogSearch.java
package com.example.caching;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogSearch {
    private final BoundedCatalogSearchSource source;

    public CachedCatalogSearch(BoundedCatalogSearchSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "catalogSearchV4",
        key = "T(com.example.caching.CatalogKeyFactory).key(#p0)",
        condition = "#p0.cacheEligible()",
        unless = "#result == null"
    )
    public SearchPage search(VerifiedCatalogQuery q) {
        // Still passes through origin admission when condition=false or on miss.
        return source.searchWithinBudget(q);
    }
}
~~~

~~~java
// SearchFacade.java
package com.example.caching;

import org.springframework.stereotype.Service;

@Service
public class SearchFacade {
    private final TenantAccessGuard guard;
    private final CatalogQueryValidator validator;
    private final DatasetVersionProvider versions;
    private final CachedCatalogSearch cached;

    public SearchFacade(
            TenantAccessGuard guard,
            CatalogQueryValidator validator,
            DatasetVersionProvider versions,
            CachedCatalogSearch cached) {
        this.guard = guard;
        this.validator = validator;
        this.versions = versions;
        this.cached = cached;
    }

    public SearchPage find(
            UserIdentity user, long tenantId,
            String category, String keyword,
            String sort, int page, int size, String locale) {
        // Never trust tenantId as proof of permission:
        guard.requireRead(user, tenantId);
        long epoch = versions.currentEpoch(tenantId);
        VerifiedCatalogQuery verified = validator.verify(
                tenantId, category, keyword, sort,
                page, size, locale, epoch);
        return cached.search(verified);
    }
}
~~~

`BoundedCatalogSearchSource`, `SearchPage`, `TenantAccessGuard`, `DatasetVersionProvider`, and `UserIdentity` are **app-defined interfaces/DTOs**, not built-in Spring classes. `SearchFacade` invokes `CachedCatalogSearch` as a separate Spring bean so calls cross the proxy; the source adapter must enforce timeouts, rate/concurrency budgets, SQL authorization predicates, and typed errors.

### 12.3. `condition` and `unless` Have Different Semantics

| Spring Cache Option | When Evaluated | Does It Stop Key Explosion? |
| --- | --- | --- |
| `condition` | Before cache lookup for handled invocations | **Skips lookup and put** for ineligible queries |
| `unless` | After method computes result | Can skip storing oversized/bad results, yet origin already ran |
| `key`/`KeyGenerator` | Builds keys for cache ops | Stabilizes keys without bounding distinct keys |
| `CacheManager`/TTL/max size | Cache lifecycle/capacity | Bounds some resource growth without protecting origin |

`condition=false` **does not reject the request**—it executes the method uncached, so the origin still needs admission control. `unless` can decline caching huge responses, yet DB/CPU work already occurred. Never assume `unless` works identically on every variant: `@Cacheable(sync=true)` imposes restrictions on `unless` and provider `Cache.get(key, Callable)` paths that must be tested.

### 12.4. Skip Caching Oversized Values Too

You can add `SearchPage.estimatedBytes()` and set `unless = "#result == null || #result.estimatedBytes() > 262144"` when supported. This blocks storing **one huge value** post-computation, not millions of small unique keys or origin load. Measure actual serialized bytes rather than trusting client-provided size fields.

### 12.5. Avoid Auto-Generating Regions in `CacheManager`/`CacheResolver`

`CacheResolver` must never derive cache names directly from raw search terms, user IDs, or tokens. Allowlist cache regions and cap their memory and lifecycles. If pairing `RedisManager` for shared public data with `CaffeineManager` for sensitive local data, apply separate policies and test cross-user isolation.

## 13. HTTP Cache / CDN: Query Params and `Vary` Also Explode Keys

Key explosion does not stop at Redis. Browsers and CDNs store **HTTP responses** by URI and selection metadata like `Vary`. Generating millions of URLs with tracking parameters or varying unique request headers erodes edge caching similarly.

### 13.1. Non-Output-Affecting Tracking Params Should Not Fragment CDNs

~~~http
GET /api/public/catalog?category=desk&utm_campaign=abc HTTP/1.1
Host: catalog.example.test
Accept-Language: vi
~~~

~~~http
GET /api/public/catalog?utm_campaign=xyz&category=desk HTTP/1.1
Host: catalog.example.test
Accept-Language: vi
~~~

When `utm_campaign` truly leaves responses unchanged, CDNs can use an **allowlist of meaningful query params** so both URLs share one key once origin independence is verified. Conversely, if `currency`, `sort`, `tenant`, or `locale` affects output and edge strips it, distinct requests collide on the same key and serve wrong content. Define and test CDN key normalization **alongside the API**.

### 13.2. `Vary` on Unstable Headers Explodes Variants

~~~http
Vary: User-Agent, X-Request-ID
~~~

Dangerous if every request carries a fresh `X-Request-ID` even though the body ignores it. Caches must match listed request headers, producing endless un-reused variants. Include headers in `Vary` only when origin genuinely uses them to select representations (e.g., `Accept-Encoding`, `Accept-Language`). `Vary: Cookie` spikes cardinality and **never replaces** auth controls.

### 13.3. Shared-Cache Security Outweighs Hit Rate

Never force personalized `/api/account` responses into a shared CDN merely to shrink key counts. For private user data, use `Cache-Control: private` or `no-store` per contract, authorize before returning bodies, and never treat `ETag` as proof of permissions. `Cache-Control: public` is unsafe whenever bodies depend on principals.

### 13.4. `304` Saves Body Bytes, Not Key Cardinality

`ETag`/`If-None-Match` revalidates **an existing stored response**; it does not collapse a million unique URLs into one entry. Fresh cache hits and 304s are distinct. Requests carrying timestamps/random nonces in URLs despite identical outputs still miss at clients/CDNs. Fix the key contract before expecting HTTP revalidation to save origin load.

### 13.5. Align Normalization Across Every Hop

~~~text
Browser:
  URI, request method, Vary metadata.
CDN:
  Custom query allowlist, accept-language normalization.
Spring:
  VerifiedCatalogQuery, ACL, and CacheKeyFactory.
Redis:
  Key hashed from normalized representation scope.
DB:
  Predicate, collation, sort, projection.
~~~

If the CDN drops a parameter that Spring/DB uses, caches serve wrong data; if Redis keys keep a parameter DB ignores, cardinality bloats. Test for both **over-fragmentation** and **under-fragmentation**. Never blindly toggle "sort all query params" if gateways and apps disagree on duplicate-param semantics.

## 14. Negative Caching and Cache Penetration via Random IDs

Attacks need not use search. Clients can flood `GET /products/<random-id>`, triggering DB lookups for non-existent IDs—often called **cache penetration** without negative caching, yet caching every 404 spawns millions of **negative entries**.

### 14.1. Balanced Policy

1. Validate ID format, length, range, and permissions before lookup.
2. Throttle requests by authenticated principal/IP/tenant class; IP alone misrepresents users behind NAT and attackers rotate IPs.
3. For IDs confirmed absent by an authoritative source, negative-cache briefly **if reuse exists**.
4. Cap count/weight of negative entries—ideally in separate capacity so they cannot evict hot positive entries.
5. Invalidate negative keys on `CREATE`, `IMPORT`, or visibility changes; distinguish `NotFound` from `Unauthorized` and `SourceUnavailable`.
6. For non-repeating random IDs, skip negative caching and rely on origin admission to protect the DB instead of filling caches with one-off 404s.

### 14.2. Never Cache Errors as "Not Found"

~~~text
Redis GET timeout
  -> DB request timeout
  -> code catch(Exception) -> Optional.empty()
  -> @Cacheable stores negative result
  -> everyone sees fake 404 for a real product
~~~

Keep cache and DB errors explicitly typed rather than turning them into `Missing` to boost hit rates. Redis errors, DB errors, denied permissions, and genuine non-existence **do not share semantics**. A miss caused by skipped cache admission also never means the resource does not exist.

### 14.3. Bloom Filters Do Not Replace Authoritative Sources

A Bloom filter over valid IDs cuts lookups for absent IDs, yet has false positives; worse, a stale filter missing newly `CREATE`d IDs causes **false negatives in real membership** if apps treat "absent from filter" as non-existent. Plan filter rebuilds/updates, never rely on them for security decisions or proof of non-existence, and bound CPU/dataset memory against random-input probing.

### 14.4. Key Existence Can Leak Information

Never use one global cached 404 to signal existence across other tenants. Permission checks and error mapping must prevent users from inferring IDs/emails/accounts via differing responses or cache timing when security demands it. Scope cache keys, rate-limit enumeration, and keep raw sensitive identifiers out of logs.

## 15. Protecting Origin Load While Restricting Cache Admission

If the system stops caching one-off queries **while letting them hit the DB unbounded**, the attack simply shifts from Redis memory to DB CPU/IOPS. Origin admission is mandatory alongside cache admission.

### 15.1. Two Independent Budgets

~~~text
Cache-admission budget:
  How many new entries/bytes can be stored per second?
  How many keys/weight can coexist per tenant/workload?

Source-execution budget:
  How many queries/sec and concurrent queries?
  Query cost by filter/page/index?
  When budget runs out, how does the API error or degrade?
~~~

Capping cache PUTs limits key counts **without cutting misses**; if every miss hits DB, enforce origin rate limiters/bulkheads, cost-based query limits, and bounded retries.

### 15.2. Java 17 Origin Bulkhead Example

~~~java
// BoundedCatalogSearchSource.java
package com.example.caching;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Service;

@Service
public final class BoundedCatalogSearchSource {
    private final Semaphore permits = new Semaphore(12);
    private final CatalogSearchRepository repository;

    public BoundedCatalogSearchSource(
            CatalogSearchRepository repository) {
        this.repository = repository;
    }

    public SearchPage searchWithinBudget(VerifiedCatalogQuery q) {
        if (!permits.tryAcquire()) {
            throw new SourceBusyException("Source budget exhausted");
        }
        try {
            return repository.search(q);
        } finally {
            permits.release();
        }
    }
}
~~~

`CatalogSearchRepository`, `SearchPage`, and `SourceBusyException` are app-defined types assumed implemented. `tryAcquire` fails fast when permits run out, avoiding unbounded queues. Drivers/queries still need timeouts and cancellation; a 30s slow query pins all 12 permits for 30s.

**Critical limitation:** 12 permits **per pod** is not a global budget—40 pods allow 480 in-flight queries. Size against max replicas, add independent gateway/global limiters, or govern total origin capacity; a single client can flood distinct queries simultaneously even with caching bypassed.

### 15.3. Bounded Retries and Cache Stampedes

When many keys miss, driver or gateway retries multiply origin load. Enforce end-to-end deadlines, bounded attempts with backoff+jitter, and origin admission counting **real reads**. Single-flight coalesces concurrent loaders per JVM for one hot key; across thousands of **distinct** keys, single-flight does nothing. Never rely solely on distributed locks hosted in the same struggling Redis.

### 15.4. Rate Limiters Must Survive Failures Too

If a global limiter stores tokens inside the overloaded Redis, the limiter fails right alongside the cache. Never default to "limiter error → allow all," dumping all traffic onto DB. Keep conservative local fallbacks, an independent control plane, or temporary load-shedding per business criticality. For payment/auth origins, cache failures never justify dropping controls.

## 16. Detecting Cache-Key Explosions with Metrics, Not Memory Alone

### 16.1. Separate "Useful Keys" from "Single-Use Keys"

A full cache is not automatically under attack: large popular catalogs legitimately fill memory. Combine **new key rates, key reuse ratios, eviction churn, per-scope traffic, and origin load**.

| Signal | Question | Anomaly Worth Investigating |
| --- | --- | --- |
| `new_fingerprints/s` | How many new logical keys appear? | Sharp spike without matching RPS jump |
| `unique_keys / total_requests` | How many requests hit unseen keys? | Sustained near 1.0 on normally hot endpoints |
| Cache hit/miss and fills | Are queries reused? | High misses/PUTs without rising read hits |
| `evicted_keys`/Caffeine eviction | How many entries are evicted? | Evictions climb alongside new-key rate |
| Redis memory/RSS | Are key counts and bytes rising? | Rising pressure/fragmentation or constant churn |
| Origin QPS/concurrency | Is cache pollution hitting DB? | DB reads surge while normal traffic stays flat |
| Query cost/latency | Do new keys match expensive queries? | Random deep-pages/filters push query p99 up |
| Per tenant/workload | Is one scope hogging resources? | One scope drives most new keys |
| Rejections/throttling | Is admission blocking traffic? | Rejection spikes—attack traffic or buggy rollout |
| Freshness/evictions | Are hot keys pushed out too fast? | Reloads and stale/timeout spikes post-eviction |

### 16.2. Estimating Distinct Fingerprints with Bounded Structures

HyperLogLog or streaming sketches estimate unique fingerprints over a window without storing every fingerprint. Illustrative Redis idea:

~~~redis
PFADD cache-cardinality:search:minute-001 6f... 7a... 9b...
PFCOUNT cache-cardinality:search:minute-001
EXPIRE cache-cardinality:search:minute-001 600
~~~

Illustrative: short fingerprints are placeholders; bucket names must have bounded lifecycles (e.g. fixed time buckets), never one bucket per raw user input. HyperLogLog is an **estimate without exact membership** and cannot enforce hard per-tenant quotas. If the main Redis is under attack or outage, avoid tying metrics solely to it—measure at gateways/apps with bounded instrumentation.

**Caution:** creating a separate HLL for **every** small tenant, keyword, or request ID spawns secondary metadata cardinality. Measure globally plus high-traffic scopes or bounded hashed buckets, drilling down only in access-controlled investigative tooling.

### 16.3. Useful Ratio Formulas

~~~text
unique_ratio = distinct_query_fingerprints / search_requests
fill_ratio   = successful_cache_puts / cache_lookups
reuse_factor = cache_lookups / distinct_query_fingerprints
source_ratio = actual_DB_reads / HTTP_search_requests
~~~

Align time windows and scopes across terms; distinct estimates have error bounds, lookups span multiple tiers, and DB reads include retries. Never block users off a single ratio alone—legitimate product launches also raise distinct fingerprints.

### 16.4. Compound Alerts Instead of Single Absolute Thresholds

Example alert: `unique_ratio > 0.85` over 5 minutes **and** `eviction_rate` spiking **and** `source_QPS` nearing safe budget. Thresholds are hypothetical—baseline per endpoint. Multi-signal conditions cut false positives, while automatic admission/load shedding protects origins even before on-call opens dashboards.

### 16.5. Prevent Metric-Cardinality Explosion

Never tag Prometheus/Micrometer metrics with raw keywords, full URLs, unbounded `tenantId`s, `productId`s, `userId`s, cache keys, or unique digests. One million cache keys creating one million time series turns **observability into the next casualty**. Use bounded labels like `cache_name`, `route_template`, `policy_class`, `layer`, `admission_outcome`, `error_class`, and `tenant_tier`. Investigate specifics via sampled, redacted, access-controlled logs/traces.

## 17. Testing Safety, Tenant Isolation, and Load Resilience

### 17.1. Unit Testing Validation and Canonicalization

~~~java
// CatalogKeySecurityTest.java (JUnit 5, Java 17)
package com.example.caching;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CatalogKeySecurityTest {
    private final CatalogQueryValidator validator =
            new CatalogQueryValidator();

    @Test
    void equivalentBrowseInputsShareKey() {
        var a = validator.verify(
                42, "DESK", "", "POPULAR",
                0, 20, "vi", 77);
        var b = validator.verify(
                42, " desk ", null, null,
                0, 20, "vi", 77);

        assertTrue(a.cacheEligible());
        assertEquals(CatalogKeyFactory.key(a),
                CatalogKeyFactory.key(b));
    }

    @Test
    void tenantPageAndEpochCannotShareKeys() {
        var original = validator.verify(
                42, "desk", "", "POPULAR",
                0, 20, "vi", 77);
        var otherTenant = validator.verify(
                43, "desk", "", "POPULAR",
                0, 20, "vi", 77);
        var otherPage = validator.verify(
                42, "desk", "", "POPULAR",
                1, 20, "vi", 77);
        var newerEpoch = validator.verify(
                42, "desk", "", "POPULAR",
                0, 20, "vi", 78);

        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(otherTenant));
        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(otherPage));
        assertNotEquals(CatalogKeyFactory.key(original),
                CatalogKeyFactory.key(newerEpoch));
    }

    @Test
    void rejectsUnsafeRangesAndBypassesAdHocKeywords() {
        assertThrows(IllegalArgumentException.class,
                () -> validator.verify(42, "desk", "",
                        "POPULAR", 21, 20, "vi", 77));
        assertThrows(IllegalArgumentException.class,
                () -> validator.verify(42, "desk", "",
                        "POPULAR", 0, 5000, "vi", 77));

        var oneOff = validator.verify(
                42, "desk", "random-search-007",
                "POPULAR", 0, 20, "vi", 77);
        assertFalse(oneOff.cacheEligible());
    }
}
~~~

This tests only **part** of the contract. Add tests for sort direction, locale, filter combinations, Unicode normalization, duplicate query params, invalid UTF-8/request-size limits, cross-tenant authorization, and representation/projection versions. Distinct hashes for two inputs never prove auth is right; **permission enforcement requires separate integration tests**.

### 17.2. Spring Proxy and Cache Admission Integration Tests

~~~text
Given:
  Spring ApplicationContext with @EnableCaching.
  Fixed CacheManager region name catalogSearchV4.
  Fake source adapter with call counter and admission bound.

Case 1:
  Two equivalent normalized curated requests.
  Expect identical keys; second request hits cache.

Case 2:
  Two valid distinct random-keyword requests.
  Expect CachedCatalogSearch still invokes method,
  while cache lookup/PUT is skipped via condition=false.

Case 3:
  Source reaches quota; new random query arrives.
  Expect rejected/degraded without hitting DB.

Case 4:
  Tenant42 user requests tenant84 data.
  Access guard rejects before cache lookup/hit.
~~~

**Must run through Spring-managed proxies**: instantiating `new CachedCatalogSearch(...)` directly bypasses `@Cacheable`, invalidating all conclusions about `condition` or `key`.

### 17.3. Mixed Hot-Key and One-Off-Key Load Testing

~~~text
Scenario A (normal):
  80% requests across 100 curated keys.
  20% free-text searches under admission.

Scenario B (adversarial mix):
  10% hot curated keys, 90% unique query fingerprints.
  Ramp traffic up to safe origin budget.

Observe simultaneously:
  Redis key count/used_memory/RSS/evictions
  Caffeine weight/entry count/hits/GC
  distinct fingerprints/lookups and cache write rate
  DB/search QPS, p99, and connection pools
  rejected/degraded requests, per-tenant fairness
~~~

Success criteria: arbitrary inputs do not push cache entries past capacity/admission budgets; origins stay within QPS/concurrency budgets; valid hot keys sustain reasonable hit rates; zero cross-tenant leaks or freshness/correctness regressions. Measuring memory only after Redis eviction already swept hot keys **can hide origin overload**.

### 17.4. One-Off IDs and Negative Cache Testing

Send a burst of format-valid non-existent IDs alongside known real IDs. Verify: invalid IDs fail validation early; absent IDs return proper NotFound post-authority check; negative caches enforce separate admission/TTL/size caps; 404 entries never evict hot positive entries; origin rate limiters block enumeration floods; after `CREATE` on an ID, stale Missing clears per contract.

### 17.5. Canonical Input and Authorization Races

Two requests share a cache key only when their result scope matches. Test tenants A and B, authorized vs. unauthorized principals, and role changes post-revocation; cache hits must never bypass access checks. If a new visibility filter affects results without appearing in keys, separate-result tests must catch the logical collision—**hashing cannot rescue missing key dimensions**.

### 17.6. HPA and Global Quotas

If per-pod origin limits allow 15 in-flight calls and HPA scales to 50 pods, total concurrency reaches 750. Test global origin budgets, queuing, driver retries, and shared workloads. Likewise, local per-tenant new-key admission is not a cluster-wide quota; run multi-instance integration/load tests rather than single-JVM tests alone.

### 17.7. Fault Injection and Recovery

Test Redis `noeviction` write errors, `allkeys-lfu` churn, full Caffeine heaps, slow DBs, and post-rollout region clears. Cache PUT errors must never silently turn into unexplained business failures or trigger unbounded DB bypasses. After blocking abusive traffic, recover hot keys gradually rather than prewarming the entire dataset across every pod at once.

## 18. Runbook When New Keys Spike Suddenly

### 18.1. Distinguish Legitimate Traffic from Abuse

Product launches, frontend query-param updates, or search rollouts can raise key counts without attackers. Triage:

~~~text
Trigger:
  distinct fingerprints/min rises
  + cache hit ratio drops
  + evictions or DB QPS climb

Check:
  - Which endpoint/query class spawns new keys?
  - Did a recent deploy alter key schemas or URL query normalization?
  - Are inputs valid one-offs or invalid junk entering cache?
  - Did pod counts/HPA or retry amplification surge?
  - Is one tenant workload far above baseline (with authorized visibility)?
  - Cache memory, Redis evictions, Caffeine churn, and origin latency?
~~~

Never label traffic an attack solely from high unique queries; check release calendars, demand, and resource impact while automated guardrails keep origins safe.

### 18.2. Protect the DB First, Then Tune Caching

1. **Tighten origin admission:** rate/concurrency quotas, query-cost limits, bounded retries, and backpressure—preserving capacity for writes and critical routes.
2. **Tighten cache admission on arbitrary inputs:** temporarily cache only curated filters/hot keys, halting storage of random searches and one-off negative lookups.
3. **Block out-of-contract inputs:** cap keywords/page/size/filter counts at gateway/app and return explicit errors without generating keys.
4. **Isolate costly workloads:** per-tenant/per-route limits keep legitimate users safe from one scope monopolizing resources.
5. **Monitor cache health:** Redis memory, evictions/expirations, CPU, latency; Caffeine heap/GC; never assume caches are healthy just because memory stays under `maxmemory`.
6. **Verify correctness:** tenant/visibility separation, invalidation, read-your-writes, and zero scope mixing from bad canonicalization.
7. **Paced recovery:** once abusive traffic subsides, warm a small hot-key set within admission budgets rather than clearing whole caches into a DB miss storm.

If the Redis-backed rate limiter itself is down, enforce local conservative limits or independent isolation—never default to "quota unavailable so allow all DB fallbacks."

### 18.3. Do Not Rush to `FLUSHALL` or Wipe Entire Caches

When Redis holds junk keys alongside hot entries, `FLUSHALL` or clearing regions wipes hot values and throws **all requests** onto origins simultaneously. Redis may also store non-cache state (idempotency, sessions, rate limits, locks) that must never be wiped casually. When cleanup is needed, target exact namespaces/capacities, confirm ownership, and use rate-limited invalidation or epoch switches while guarding origin capacity.

### 18.4. Cut Cardinality via Contracts, Not Shorter Hashes

Swapping SHA-256 for MD5 or truncating keys saves bytes per key **without cutting variant counts**; over-truncation also invites collisions and wrong data. Fix the root cause by bounding meaningful variants, stabilizing normalization, ignoring output-irrelevant inputs, rejecting/bypassing one-off queries, and enforcing tight budgets.

### 18.5. Post-Incident Review

| Follow-Up Question | Evidence |
| --- | --- |
| How many new keys were created? | Distinct estimates, write rate, entry counts |
| Did caching protect hot traffic? | Curated workload hit/reuse ratios before/after |
| Which resources saturated? | Redis CPU/memory/RSS, JVM GC, DB QPS/p99 |
| Did tenants ever mix? | Auth + cache-key contract tests, secured incident traces |
| Which controls shed load? | Validation rejects, admission skips, rate/bulkhead denials |
| Were legitimate users falsely blocked? | Error rates by workflow/tenant tier, feedback |
| Are old keys/schema versions cleaned up? | TTL/epoch/cleanup progress, capacity budgets |
| What changes next? | Cache admission rules, gateway limits, query plans, quotas, owners |

### 18.6. When to Roll Back a New Policy

If a canonicalization change merges distinct queries—mixing locales, currencies, tenants, or permissions—**roll back/disable that cache path immediately** and verify origins; never ship broken correctness for higher hit rates. Conversely, an overly broad bypass policy can dangerously spike origin QPS: roll back or tighten admission limits before reopening fully.

## 19. Practical Scenarios: Diagnosing Key-Explosion Patterns

### A. One Million Short Keywords with Fixed-Length SHA-256 Keys

A client sends 1,000,000 distinct 12-character keywords. The key factory hashes with SHA-256 and caches in Redis for 60s, assuming fixed short keys eliminated risk.

**Diagnosis:** Bounded **key length**, not **distinct key count**. Skip caching one-off keywords, apply rate/origin admission, cap memory, and enforce per-tenant quotas. SHA-256 never collapses different inputs into one key.

### B. Tracking Parameters Trigger Constant CDN Misses

The frontend appends `?utm_id=<random>` to all catalog URLs. Origin ignores it, while the CDN keys on the full query string.

**Diagnosis:** Cache-key fragmentation. Configure the CDN to allowlist only query params affecting representation after confirming app semantics; never strip `locale`/`currency`/`sort` when they alter bodies.

### C. Unbounded Page Size and Page Index

An endpoint accepts `size=100000` and `page=99999`, caching every result. Key counts, value sizes, and DB latency all surge.

**Diagnosis:** Validate `size`/`page`, restrict deep pagination/cursors, cap query costs, and cache only curated high-reuse pages. `maximumSize` alone never prevents expensive queries from overloading origins.

### D. Dynamic Cache Names Built from Keywords

Code calls `cacheManager.getCache("search-" + q)` per query, forcing the cache manager to spawn unbounded regions.

**Diagnosis:** Use fixed cache names and canonical per-request keys; cap region memory and restrict region lifecycles. Per-keyword regions add metadata/management overhead beyond entry values.

### E. High Key Churn While Redis Memory Stays Flat

Redis `allkeys-lfu` holds memory near `maxmemory`; dashboards read "all green." Yet `evicted_keys` skyrockets, hot queries get evicted, and DB QPS climbs.

**Diagnosis:** Eviction churn. Track new-key rates, hit/reuse ratios, origin QPS, and latency; block cache pollution/admission in-app. Flat memory never guarantees performance or resilience.

### F. Shrinking TTL from 60 Seconds to 5 Seconds

Users fire 6,000 unique queries/s. Lowering TTL halves or slashes live Redis keys, yet the DB still absorbs 6,000 misses/s.

**Diagnosis:** TTL governs **retention**, not **origin execution rate**. Add origin admission, cache eligibility, and query-cost caps. Overly short TTLs also erode hits on legitimate queries.

### G. Dropping Tenant from Keys to Raise Hit Rates

A team notices different tenants sending identical keywords and switches to `key=hash(keyword)`. Tenant B begins receiving tenant A's private results.

**Diagnosis:** Data isolation breach. Keys must include accurate tenant/visibility/permission scopes with pre-lookup auth; never trade security for cardinality. Only truly public/shared data may omit tenant once output independence is proven.

### H. Adding `userId` to Keys for Purely Public Data

A public catalog page renders identically for everyone, yet keys include `userId`. One product multiplies into hundreds of thousands of per-user copies.

**Diagnosis:** Over-scoping destroys reuse. Use a public content scope when representations match globally, while still enforcing permissions if required by the endpoint. Never omit `userId` where personalization exists.

### I. Validator Normalizes Category Differently from DB

The app lowercases every `category` to share keys, while DB collation treats `ABC` and `abc` as distinct categories.

**Diagnosis:** Semantic **canonical collision**, not a SHA collision. Caches return wrong data. Align normalization strictly with verified DB/API semantics and test Unicode/case/filter-ordering edge cases.

### J. Redis Keys Hold Raw Email and Token

Service uses `"profile:" + email + ":" + bearerToken`; Redis slowlog/monitoring leaks sensitive data, and token refreshes spawn endless keys.

**Diagnosis:** Privacy/security violation plus cardinality bloat. Keep secrets/PII out of keys; scope with opaque identities/versions and controlled lifecycles, authorizing before hits. Plain hashing neither solves rotation nor stops guessing low-entropy inputs.

### K. In-Memory Map Counts Unique Queries, RAM Still Spikes

To fight Redis key explosion, the service puts a `ConcurrentHashMap<fingerprint,count>` to cache only twice-seen keywords. Attackers send 10 million unique fingerprints into the unbounded map.

**Diagnosis:** Shifted cache pollution into **admission-metadata pollution**. Use bounded sketches/windows, capacity-capped approximate frequency admission, or static query allowlists; quota and monitor admission metadata too.

### L. Negative-Caching Every Non-Existent ID

To spare SQL lookups for bogus IDs, the service caches `Missing` for 10 minutes on all format-valid IDs. Random ID floods fill Redis with millions of negative keys.

**Diagnosis:** Rate-limit ID enumeration, validate inputs, use short negative TTLs and bounded negative-cache admission; skip storing one-off 404s. Invalidate negative keys on `CREATE`, and never turn Redis/DB timeouts into `NotFound`.

### M. Redis `noeviction` Rejects Writes, Origin Fallbacks Spike

Redis hits memory limit under `noeviction`. GETs on existing keys work, while new cache PUTs fail; every unique query misses and hits DB.

**Diagnosis:** Track PUT failure metrics without failing valid origin responses on best-effort caches, yet **origin admission** remains mandatory. Stop one-off PUTs, bound capacity, keep memory headroom, and avoid infinite PUT retries.

### N. Rate Limiter Depends on the Struggling Redis

A Redis-backed distributed token bucket guards DB fallbacks. During a Redis outage, the limiter fails open ("allow all"), sending all random search floods straight to DB.

**Diagnosis:** Origin protection must not share the cache's failure domain. Use conservative local quotas, independent global limiters, or explicit reject/degrade policies—never unbounded fail-open admission.

### O. Spring Cache `condition=false` Still Hammers DB

Team sets `@Cacheable(condition="#q.cacheEligible()")` on free-text searches and watches Redis key count drop. Yet 100% of one-off requests still invoke the repository and saturate the DB pool.

**Diagnosis:** `condition=false` only skips cache lookup/put; **it never stops method execution**. Origin methods still need rate/concurrency admission, query-cost limits, and timeouts, rejecting/degrading cleanly under overload.

### P. `Vary: Cookie` Multiplies HTTP Variants

A CDN caches a public catalog while origin emits `Vary: Cookie`; every user carries distinct session cookies, collapsing edge hits and spiking origin QPS.

**Diagnosis:** Use `Vary` solely for headers that truly change the representation; if catalogs are public, separate cache keys from session headers safely. If bodies contain personalization, **never** strip Cookie/permission scopes for hit rate—use `private`/`no-store` or separate endpoints.

### Q. HPA Scale-Out Multiplies Per-Pod Quotas

A limiter caps new cache keys at 10/s per pod. Under attack, HPA scales from 10 to 60 pods, lifting cluster-wide key admission from 100 to 600 keys/s.

**Diagnosis:** Local quotas are local guardrails only; budget for max replicas or enforce global admission/quotas. API autoscaling does not magically scale Redis/DB headroom proportionally.

### R. Build Timestamps Baked into Cache Schema Names

Every deploy embeds a build timestamp into cache names; rolling deploys across 100 pods spawn dozens of namespaces, leaving old generations orphaned and slashing hit ratios.

**Diagnosis:** Version keys/schemas deliberately on genuine representation changes, never per request or arbitrary build timestamps. Plan TTL/cleanup for old generations, contractual rollouts/rollbacks, and cap region counts.

### S. One Huge Value Evicts Many Small Entries

Unblocked `size=5000` lets endpoints cache multi-MB JSON into Caffeine under `maximumSize=20000`. A handful of heavy entries trigger heap pressure despite low key counts.

**Diagnosis:** Govern both key counts and value weights. Cap page sizes and projected fields, skip caching oversized responses, use `maximumWeight` with realistic weighers, and monitor heap/GC and serialized bytes.

### T. Bounded Key Cardinality Still Suffers Stale Membership

Cardinality is tightly controlled. Yet when a product changes category, filter-keyed list caches keep the product under its old category until TTL expires, or unchanged schema/versions return stale payloads.

**Diagnosis:** Controlling key counts does not solve **freshness**. Maintain dependency invalidation, dataset epochs/TTLs, and source versions; cached lists grow stale on membership changes when items enter or leave filters. Test query correctness alongside cache admission.

## 20. Checklist for Preventing Cache Key Explosions

### 20.1. Input Control and Semantic Key Selection

- [ ] Inventoried **every parameter** affecting cache keys across URIs, query strings, headers, tenant/user, locale, pagination, search, and dynamic cache names.
- [ ] Inputs parsed/validated at boundaries before cache lookups and DB calls; bounded request sizes, param counts, filter depths, and value counts.
- [ ] Allowlists enforced for sort, category, locale, projection, and page size; pages/cursors capped by query cost.
- [ ] Free-text search bounded in bytes/code points with dedicated admission; never blindly cache every valid keyword.
- [ ] Canonicalization (case, Unicode, whitespace, duplicate filters) **matches origin semantics**, never merging distinct queries.
- [ ] Query keys include tenant, visibility/permission scope, locale, sort, page, projection, schema version, and dataset epoch when output depends on them.
- [ ] Authentication/authorization execute before cache hits; never trust client-declared `tenantId` or `principalId`.
- [ ] Secrets, tokens, emails, and raw PII kept out of keys, metrics, and logs; fingerprints never treated as permissions.
- [ ] Keys use stable length-prefixed/hashed formats where needed, recognizing hashing **never bounds distinct key counts**.
- [ ] Only static configured cache names used; never spawn per-user/per-query cache regions from unverified input.

### 20.2. Cache Admission, Quotas, and Capacity

- [ ] **Cache eligibility** separated from **request validity**; one-off/ad-hoc queries may run without being cached.
- [ ] Frequency/window admission uses bounded metadata—never unbounded fingerprint-counting maps.
- [ ] Per-workload/tenant-class budgets set for new-key rate, entries/bytes, and origin reads; global quotas evaluated across pods.
- [ ] Quotas do not rely solely on the same Redis failure domain they protect.
- [ ] Caffeine uses `maximumSize` or `maximumWeight` and proper TTLs, recognizing estimates/eviction differ from hard byte quotas.
- [ ] Redis `maxmemory`/eviction policies fit data types; never mix best-effort caches with durable coordination state unprotected.
- [ ] Every cached value has a byte cap so single huge entries cannot exhaust heaps/Redis.
- [ ] Negative caches have separate TTLs, scopes, and quotas; never cache all random bogus IDs or origin failures as NotFound.
- [ ] Old key/schema/epoch generations have cleanup plans; TTLs never reset endlessly when serving stale snapshots.
- [ ] HPA max replicas, cache regions, and retries accounted for in cluster-wide budgets.

### 20.3. Origin Protection and Fault Tolerance

- [ ] Uncached queries still pass origin admission/rate limits/bulkheads; `condition=false` does not stop DB work.
- [ ] Hot-key single-flight optimizes only per key; high-cardinality random traffic still hits aggregate caps.
- [ ] Origin queries enforce deadlines, retry budgets, query plans/cost caps, and bounded queues; no unbounded fallbacks on Redis errors.
- [ ] Cache errors, cache misses, negative cache hits, and origin timeouts remain distinct; errors never become cached Missing/404.
- [ ] Over-quota requests return proper errors (throttling, degraded, or 503) rather than growing unbounded queues/threads.
- [ ] Post-clear/eviction-storm recovery uses paced warming; never run `FLUSHALL` on Redis without full impact analysis.
- [ ] Permissions and freshness contracts verified on Caffeine/Redis/HTTP cache hits, not solely inside `@Cacheable` bodies.
- [ ] Redis Cluster hash tags verified not to pin all hot-tenant keys onto one slot/shard.

### 20.4. Spring and HTTP/CDN

- [ ] `@Cacheable(condition=...)` consumes `VerifiedQuery` from a trusted boundary; all origin methods remain quota-guarded.
- [ ] `unless` skips caching only after computing results; never treat it as DB-load protection.
- [ ] `@Cacheable(sync=true)` checked against framework/provider limits without assuming `unless` behaves normally.
- [ ] Tested through Spring proxies/`ApplicationContext`; never invoke Java beans directly and assume AOP ran.
- [ ] CDNs include only output-affecting query params in cache keys without dropping security/locale/currency params.
- [ ] `Vary` excludes high-uniqueness non-representation headers like `X-Request-ID`; auth-sensitive responses never public-cached.
- [ ] HTTP `Cache-Control`/ETag/304 align with freshness and privacy while noting they do not block key cardinality explosions.

### 20.5. Testing, Observability, and Operations

- [ ] Tested 10,000+ synthetic distinct queries safely; measured new-key rates, admission skips, and Redis/Caffeine capacity.
- [ ] Tested hot-key vs. wide-key mixes, negative ID enumeration, oversized values, and per-tenant fairness.
- [ ] Tested canonical equality/inequality across locale, tenant, sort, page, epoch, visibility, and Unicode/casing.
- [ ] Tested pre-hit auth and cross-tenant isolation; verified zero logical collisions from omitted dimensions.
- [ ] Tested Redis `noeviction`, `allkeys` churn, cache PUT failures, and bounded cold recovery.
- [ ] Monitored distinct fingerprint estimates, reuse, hit/miss, fills, evictions, value weights, DB QPS/p99, and throttling.
- [ ] Metric label cardinality bounded; raw request strings/fingerprints never blow up time series.
- [ ] Runbook protects origins first, narrows cache admission, checks rollouts, and cleans safely.
- [ ] Clear policy owner, rollback criteria, and tracking for false positives impacting legitimate users.

### 20.6. Five Questions Before Approving Any New Cache Key

1. **Which inputs genuinely alter results and read permissions?** Are all such dimensions encoded without extraneous noise?
2. **How many key combinations can arise?** If one million valid distinct inputs arrive, how do caches and origins react?
3. **Is this entry worth caching?** Does it repeat, stay small, and have clear freshness, or is it one-off?
4. **Who can starve whom in the cache?** Are per-tenant fair budgets, bounded Caffeine/Redis memory, and auth isolation enforced?
5. **When bypassed, is the DB still protected?** Are admission, deadlines, rate limits, and error policies tested across multiple pods?

**Takeaway:** Defending caches from uncontrolled inputs is a **resource security and correctness** problem. Capping key lengths or switching to SHA-256 is not enough: millions of valid distinct inputs still spawn millions of keys, driving eviction churn, dropping hit rates, and flooding DBs. **Validate and canonicalize semantically**, **admit only cache-worthy queries**, enforce **per-scope quotas and capacity bounds**, guard **origins against every miss**, track distinct-key rates, and verify tenant/permission boundaries. Well-designed DATA_CACHING cuts latency and origin load without letting one client's inputs compromise **memory, freshness, private data, or availability for everyone else**.
