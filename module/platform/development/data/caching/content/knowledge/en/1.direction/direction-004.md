# Terminology: Key, Value, Cache Entry, Cache Hit, and Cache Miss

## 1. Why Do We Need Standardized Terminology?

A cache is a temporary storage location for data or computation results so subsequent uses do not have to repeat the entire time-consuming work. In an application, that work might be querying a database, calling an API, reading a file, or computing a result. The goal is usually to **reduce latency** and **reduce load on the data source**, but a cache is only useful when the application still controls **correctness, freshness, and capacity**.

Consider a product detail API. The first time a user requests product `SKU-42` in Vietnamese, the application queries the database and stores the result in the cache. The next time, the application tries to retrieve the stored result before querying again. To describe these two executions accurately, five concepts must be distinguished:

| Term | English Term | Question the Term Answers |
| --- | --- | --- |
| **Khóa cache** | Cache key | Which identifier is used to find the exact stored data? |
| **Giá trị cache** | Cached value | Which data or result is stored? |
| **Mục cache** | Cache entry | What does a single storage unit in the cache consist of? |
| **Trúng cache** | Cache hit | Did this read retrieve a usable result from the cache? |
| **Trượt cache** | Cache miss | Did this read fail to retrieve a usable result from the cache, and how should it proceed? |

An initial way to picture this is the mapping `K → V`: the application passes **key** `K` into the cache to look up **value** `V`. The data pair managed by the cache is a **cache entry**. When looking up, the application may encounter a **hit** or a **miss**.

## 2. Cache Key

**A cache key is an identifier used to store and look up a specific result.** Within the same cache, requests that are equivalent in terms of data must produce the same key; requests that may return different results must be distinguished by the key.

For example, an API receives the request:

```http
GET /products/SKU-42?locale=vi&currency=VND
```

The application may choose the key:

```text
catalog:product-detail:SKU-42:locale=vi:currency=VND:v1
```

Each part of the key has a specific meaning: `catalog:product-detail` identifies the data type, `SKU-42` identifies the product, `locale=vi` and `currency=VND` distinguish result variants, and `v1` is the version of the application's key naming convention.

A good key typically satisfies the following requirements:

- **Deterministic/Stable:** identical input data must produce the same key, even after application restarts or across different machines.
- **Sufficient context:** the key includes parameters that actually affect the result, such as product code, language, currency, or user/tenant scope when data differs by that scope.
- **Unambiguous:** do not concatenate fields in a way that causes two different parameter sets to yield the same string. For example, concatenating `("ab", "c")` and `("a", "bc")` without a delimiter both yield `abc`.
- **Manageable:** consistent prefix, delimiter, and version conventions help observe, delete, or migrate storage by group.
- **Information-safe:** do not put raw passwords, tokens, or sensitive information into keys merely to differentiate data.

**Common mistake:** using the key `product:SKU-42` for both Vietnamese and English results. If values differ by `locale`, both requests share a single cache entry; users may receive the wrong language even though the cache reports a *hit*. This is a **logical key collision**, not necessarily a hash algorithm collision.

Keys do not have to be strings in every library: Caffeine allows keys to be Java objects; Redis uses binary-safe string keys. Regardless of representation, the principle of distinguishing distinct results remains the same.

## 3. Cached Value

**A cached value is the data or result stored under a key.** It can be a string, object, list, aggregated result, or serialized representation (such as JSON). A value does not have to correspond to a single database row; one value can be a combined result from multiple sources.

For the example key above, the value might be:

```json
{
  "sku": "SKU-42",
  "name": "Bàn phím cơ",
  "price": 1590000,
  "currency": "VND",
  "locale": "vi"
}
```

When choosing what value to cache, answer three questions:

1. **Is the value sufficient to serve the next request?** If every hit still requires calling the database to fetch a critical missing piece, the cache benefit may be low.
2. **How large and expensive is the value?** Larger values consume more memory, network bandwidth, and (de)serialization overhead. This is especially noticeable with network-shared caches like Redis.
3. **How long is the value allowed to be stale?** Listed prices, stock counts, and access permissions have different freshness requirements. TTL and cache update/delete mechanisms must match business requirements.

In an in-process cache like Caffeine, the application may hold references to objects; if an object is mutated after being placed into the cache, observed data can change unexpectedly. Therefore, prefer immutable values or apply appropriate copying/synchronization. With distributed caches, values are typically serialized and deserialized back into new objects.

### Are an Empty/Absent Value and a Cache Miss the Same Thing?

Not necessarily. For instance, the database confirms `SKU-99` does not exist. The application can intentionally store a **"not found" marker** for a short time, known as *negative caching*. In that case, a subsequent read that finds the stored marker can still count as a **hit**, even though the business outcome is "does not exist."

Conversely, if the cache does not store `null` and a read operation returns `null` to indicate absence, the application treats it as a **miss**. You must understand the library's conventions, serialization behavior, and policy for caching empty/null values; do not automatically equate "record not found" with "cache miss."

## 4. Cache Entry

**A cache entry is a unit of data managed by the cache, binding a key to a value.** Depending on the technology, a cache entry also carries or is governed by metadata such as write timestamp, expiration time, last access time, size, or weight.

**Conceptual** illustration (not a mandatory internal format of Caffeine or Redis):

```yaml
key: "catalog:product-detail:SKU-42:locale=vi:currency=VND:v1"
value:
  sku: "SKU-42"
  name: "Bàn phím cơ"
  price: 1590000
  currency: "VND"
  locale: "vi"
ttl: "60 seconds from write time"
```

In this example, **key** locates the entry, **value** is the returned data, and **TTL** (*time to live*) is a policy stating how long the entry may be used. Not every cache requires a TTL; some entries can remain until explicitly deleted or removed by a capacity-freeing mechanism (*eviction*).

Three states must be distinguished:

| Cache Entry State | What Happens on a Normal Read? |
| --- | --- |
| Entry exists, not expired, usable | **Hit** and returns the value |
| Entry never existed, was deleted, or was evicted | **Miss** |
| Entry has expired under the TTL policy | **Miss** under normal cache read behavior |

The fact that an entry still physically exists in memory or on the cache server does not guarantee the application is still allowed to read it: expired entries may be reclaimed according to each system's own cleanup mechanism. Likewise, an entry whose TTL has not expired can still contain **stale data relative to the origin** if the origin data changed. Therefore, **a hit does not guarantee the result is fresh or correct**.

## 5. Cache Hit and Cache Miss

A **cache hit** is a lookup in which the cache finds a valid value according to its read rules and can return it to the caller. A **cache miss** is a lookup that fails to receive a usable value for the requested key.

The common read flow (*cache-aside*) looks like this:

```mermaid
flowchart TD
    A["Application needs data, builds key K"] --> B["Read cache by K"]
    B --> C{"Usable entry exists?"}
    C -->|Yes: HIT| D["Get V from cache"]
    D --> E["Return result"]
    C -->|No: MISS| F["Read or compute from origin"]
    F --> G{"Should result be cached?"}
    G -->|Yes| H["Write entry K → V with appropriate policy"]
    G -->|No| I["Do not write to cache"]
    H --> E
    I --> E
```

In this flow, the cache **does not automatically** query the database on a miss: the application itself is responsible for executing the *fallback* step. Other patterns and libraries may encapsulate data loading into a *cache loader*, yet the meaning of hit and miss remains unchanged.

### Timeline of a Key

Suppose the system has a 60-second expiration policy from write time:

| Time | Operation | Result | Impact on Data Source |
| --- | --- | --- | --- |
| `t = 0s` | First read of `K` | **Miss** because no entry exists | Queries origin, then stores `K → V` |
| `t = 10s` | Read `K` again | **Hit** | No need to query origin in this flow |
| `t = 61s` | Read `K` again | **Miss** because entry expired | Queries origin and may write again |
| `t = 62s` | Read `K` again after successful cache update | **Hit** | Returns the newly stored value |

The illustrative timeline assumes no explicit deletion, eviction, or other concurrent operations. If a key has not been cached yet, was evicted due to insufficient memory, or two requests generated **different keys**, all of those situations can lead to a miss. From a miss result alone, you cannot conclude the cause is TTL expiration.

Conversely, if the data source changes at `t = 20s` while the cache has not been updated, a read at `t = 30s` can still **hit** and return stale data. Choosing TTL, *invalidation*, or *refresh* strategies are separate decisions to balance freshness with performance.

## 6. Recognizing the Terms in Real Technologies

### 6.1. Caffeine: In-Process Java Cache

The following example illustrates a cache with statistics enabled, running inside a Java process with the Caffeine library:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

String key = "catalog:product:SKU-42:vi";

String first = cache.getIfPresent(key);  // null: cache miss
cache.put(key, "Bàn phím cơ");           // create cache entry: key -> value
String second = cache.getIfPresent(key); // "Bàn phím cơ": cache hit

System.out.println(cache.stats());     // e.g.: hitCount=1, missCount=1
```

In this snippet, `key` is the cache key, the string `"Bàn phím cơ"` is the value, and `put` creates the cache entry. The first `getIfPresent` returns `null` because there is no entry yet; the second is a hit. The `maximumSize` and `expireAfterWrite` limits determine whether an entry remains usable later; `recordStats()` enables collecting hit/miss statistics.

Caffeine holds the cache within the application process. If two instances of the application run in two separate processes, each process has its own cache and statistics; a hit in process A does not guarantee process B has the same entry.

### 6.2. Redis: Network-Accessed Cache

With Redis, an application can choose string keys and serialized JSON values:

```redis
SET catalog:product:SKU-42:vi "{\"sku\":\"SKU-42\",\"name\":\"Bàn phím cơ\"}" EX 60
GET catalog:product:SKU-42:vi
GET catalog:product:SKU-99:vi
```

The command `SET ... EX 60` writes the value along with a 60-second time to live. The first `GET` can return the newly written JSON (**hit**) if the entry has not expired or been deleted. The second `GET` returns an empty *nil* result (**miss**) if key `SKU-99` does not exist. After the first key expires, reading it again will also miss.

Redis can be shared across multiple processes or application servers. In return, even a hit incurs network and (de)serialization overhead; you should measure actual latency rather than looking solely at the hit ratio.

### 6.3. Spring Cache: Declarative Lookup Points

Spring Cache provides an abstraction for applications to declare where caching should occur; actual data is stored by a `CacheManager` and configured cache provider (such as Caffeine or Redis).

```java
@Cacheable(
    cacheNames = "productDetails",
    key = "#p0 + ':' + #p1"
)
public ProductDto getProductDetail(String sku, String locale) {
    return repository.loadProductDetail(sku, locale);
}
```

Here, the key expression concatenates the first parameter `sku` and the second parameter `locale`. When the call is handled by Spring Cache, the first call with no existing entry will be a **miss** and the method may execute to load the data; subsequent calls with the same arguments can be a **hit**, returning the cached value without executing the method body. The example assumes the application has caching configured, the call passes through Spring Cache's mechanism, and the `ProductDto`/`repository` types exist in the project.

The cache name `productDetails` is a **namespace** (cache name), while the key for a specific entry is constructed from the parameters. Rules for caching `null`, TTL, capacity limits, and sharing data across processes depend on the cache provider and configuration, and cannot be inferred from the `@Cacheable` annotation alone.

## 7. Reading Hit/Miss Metrics Properly

If within the same measurement interval there are `H` hits and `M` misses, we typically compute:

```text
hit rate  = H / (H + M) × 100%
miss rate = M / (H + M) × 100%
```

For example, 1,000 lookups consisting of 800 hits and 200 misses gives **hit rate = 80%**, **miss rate = 20%**. The formula is only meaningful for lookups measured within the same scope. Check whether the library has statistics collection enabled and whether the scope is per cache, per process, or server-wide.

A high hit rate generally shows that many requests reuse stored data, yet **it does not by itself prove the system is fast, cost-effective, or correct**. A cache can achieve a high hit rate while holding stale data, oversized values, or high network overhead. When evaluating effectiveness, inspect hit rate alongside metrics like latency (especially p95/p99), queries to the data source, cache capacity, eviction rate, and freshness lag if available.

### Misconceptions to Avoid

| Claim | Correct Understanding |
| --- | --- |
| "A miss means the record does not exist in the database." | A miss only states that the **cache** could not provide a result; the origin data may still exist. |
| "A hit means the latest data." | A hit only confirms a usable result under the cache read rules; the data source may have changed. |
| "If the key is the same, the answer is always right." | If a parameter affecting the result is omitted, two different requests may inadvertently share a key. |
| "A cache entry consists only of the value data." | Conceptually, an entry binds **key to value** and may be subject to expiration, capacity, or eviction policies. |
| "Any null value is a miss." | Depending on the library and negative caching conventions, an application can store an absent result using a dedicated representation. |
| "80% hit means 80% of HTTP requests never touch the database." | Hit rate is calculated over **cache lookups**, which do not necessarily map one-to-one to HTTP requests or database queries. |

## 8. Self-Check

Suppose a system caches product prices by product code and currency:

1. Customer A requests the price of `SKU-42` in VND, and Customer B requests the same product in USD. Should they share the key `price:SKU-42`?
2. The application reads `price:SKU-42:VND` and gets a miss. Can it conclude the product does not exist?
3. After reading the origin and storing `price:SKU-42:VND → 1590000`, the application reads again immediately and gets a hit. Does the hit guarantee the stored price has not changed at the origin?
4. If a cache has 90 hits and 10 misses, what is the hit rate?

**Suggested answers:** (1) No, if the returned value depends on currency, the key must distinguish VND and USD. (2) No, a miss is only a cache lookup status. (3) No, freshness requires appropriate TTL/update or invalidation policies. (4) `90 / (90 + 10) = 90%`.

When reading documentation or logs for Caffeine, Redis, and Spring Cache, always identify all four points: **how keys are formed**, **what values are stored**, **by what rules an entry remains valid**, and **how the system handles hits and misses**. This is the foundation for learning next about TTL, eviction, invalidation, cache stampedes, and operational measurement.
