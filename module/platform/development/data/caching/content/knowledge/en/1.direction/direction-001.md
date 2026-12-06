# What Is Caching and What Problems Does It Solve

## Learning Objectives

After this lesson, you can:

- Explain what a cache is, distinguish a **cache** from the **source of truth**, and describe the path of a request on a cache hit or a cache miss.
- Identify the problems that caching solves well: reducing latency, reducing repeated access to databases/external services, saving resources, and supporting system scaling.
- Analyze the trade-offs in **correctness, freshness, capacity, and operational complexity** before putting data into a cache.
- State the basic roles of cache keys, TTL, eviction, invalidation, and cache stampede prevention; determine when to consider Caffeine, Redis, or Spring Cache.

## 1. Why Does a System Need a Cache?

Suppose an e-commerce website serves a product detail page. Within one minute, thousands of users may request information for the same product. If every request reads from the database, the system repeatedly performs the same work even though the product's name, description, and images rarely change.

Some operations are typically more expensive than reading data already available in memory:

| Repeated Operation | Potential Costs |
| --- | --- |
| Database query | Connections, query processing, disk reads, resource contention |
| Calling another service's API | Network latency, rate limits, per-call fees |
| Complex result computation | CPU, memory, execution time |
| Rendering rarely changing content | Computing and accessing multiple data sources to produce the same result |

**The idea of a cache:** temporarily keep a copy of data or computation results in a location that can be accessed faster, so subsequent requests can reuse the result. A cache can reside inside the application process, on a dedicated server, in the browser, or at a CDN. This lesson focuses on application/backend data caching.

A cache is an **optimization mechanism**, not the default authoritative storage for data. If there is a conflict, business rules generally need to rely on the source of truth, such as the database or the service that owns the data.

## 2. How Does a Cache Work?

A cache typically has four observable components:

- **Key:** identifies the result to look up, such as `product:v1:SKU-123:vi`.
- **Value:** the temporarily stored data, such as product information converted into an object or JSON.
- **Cache hit:** a valid value is found in the cache and can be returned without reading from the origin.
- **Cache miss:** no usable value is found; the application needs to read from the origin, optionally put the result into the cache, and then return it.

With the **cache-aside** strategy (where the application actively reads/writes the cache), the basic flow is as follows:

```mermaid
flowchart TD
    A[Application receives read request] --> B[Look up key in cache]
    B -->|Cache hit| C[Return cached data]
    B -->|Cache miss| D[Read origin database or API]
    D --> E[Store appropriate result in cache with TTL]
    E --> F[Return newly read data]
```

Example in Java pseudocode (the `cache` API is illustrative only and not tied to a specific library):

```java
Product getProduct(String id) {
    String key = "product:v1:" + id;

    Product cached = cache.get(key);
    if (cached != null) {
        return cached;               // Cache hit
    }

    Product product = repository.findProductById(id); // Cache miss
    if (product != null) {
        cache.put(key, product, Duration.ofMinutes(5));
    }
    return product;
}
```

On the first read, the cache may be empty (**cold cache**), so the request still hits the origin. Once the value is stored, subsequent reads have the opportunity to be faster. If the key expires, is deleted, or is evicted from the cache, a later request can become a miss again. You should not assume every request will hit after the first one.

One point to note: in the example above, `null` results are not cached. If users frequently look up non-existent IDs, those lookups still hit the database. **Negative caching** is the technique of temporarily caching "not found" results when appropriate, while accounting for the fact that new data may appear shortly afterward.

## 3. What Problems Does Caching Solve?

### 3.1. Reducing Response Latency

Fetching data from application RAM or a cache service is usually faster than querying the origin data or calling a remote API. This can reduce user wait time and the execution time of requests with repeated data.

Hypothetical example:

- The application receives **1,000 requests/second** to read a group of products.
- Reading the database takes **100 ms** on average; a cache lookup takes **5 ms**.
- **80%** of requests find the data in the cache; the remaining 20% must read the database.
- On a miss, the application checks the cache first and then queries the database; other overhead is temporarily ignored.

Without a cache, the average read latency is roughly `100 ms`. With a cache:

```text
Hit:  5 ms
Miss: 5 ms + 100 ms = 105 ms

Average latency ≈ 0.8 × 5 + 0.2 × 105 = 25 ms
```

Under these assumed conditions, average read latency drops from **100 ms to about 25 ms**. This is an illustrative calculation, not a performance guarantee: actual results depend on the network, data size, request distribution, concurrency handling, and latency percentiles such as p95/p99.

### 3.2. Reducing Load on the Data Origin

Using the same example, the number of database reads caused by this group of requests drops roughly from `1,000` to `200 reads/second` if the hit ratio is 80% and each miss corresponds to one read. That frees up database resources for other queries and reduces the risk of overload during peak hours.

Caching can also reduce calls to paid or rate-limited APIs, decrease computation time, and lower network traffic to the data source. Cost-effectiveness only exists when these savings outweigh the cost of memory, cache infrastructure, operations, and handling stale data.

### 3.3. Supporting Scalability and Absorbing Read Spikes

When many users view the same popular dataset simultaneously, a cache can absorb a large volume of reads without pushing the entire load down to the database. However, **a cache does not automatically guarantee that the system will always withstand spikes**: when a hot key expires, many concurrent requests may query the origin at the same time. This phenomenon is called a **cache stampede**, requiring an appropriate refresh coordination mechanism.

### 3.4. Supporting Fault Tolerance Within Limits

Some architectures can continue serving cached data when the origin is temporarily slow or unavailable, provided the business logic **allows serving stale data**. This is a conditional choice, because stale data can cause discrepancies. A cache does not replace backups, data durability, or a recovery plan when the data origin fails.

## 4. Key Trade-offs: Faster, but What Must Be Controlled?

A result in the cache may no longer match the data at the origin immediately after the origin is updated. Therefore, cache design must answer two different questions: **"How fast do reads need to be?"** and **"How much staleness is acceptable?"**.

| Concept | Function | Problem If Handled Incorrectly |
| --- | --- | --- |
| **Cache key** | Identifies which data belongs to which request | Returning the wrong language, account, tenant, or data version |
| **TTL (time to live)** | Defines the lifetime of a cache entry | Too long a TTL causes stale data; too short increases misses |
| **Invalidation** | Proactively invalidates data when the origin changes | Users still see old data after an update |
| **Eviction** | Removes entries from the cache due to capacity limits or policy | Losing useful values, increasing origin load |
| **Capacity limits** | Controls the number of entries or memory the cache may use | Memory exhaustion, rising costs, unstable application |
| **Stampede prevention** | Prevents many requests from reloading a newly expired value together | Query spikes hitting the database/API |

**TTL differs from invalidation and eviction:** TTL expires a cache entry based on time; invalidation is the action of deleting or marking an entry invalid because data changed; eviction is removing entries to free capacity, which can happen before the TTL expires. These techniques are often combined.

For example: a product description is cached with a 5-minute TTL at 10:00. If the description changes at 10:01 without invalidation, users may continue seeing the old description for the remaining duration. For selling prices, account balances, or inventory counts, this delay may be unacceptable. TTL only limits storage duration per configuration; **it does not automatically provide immediate consistency**.

For data segmented by user or organization, the key must include all components that affect the result. For instance, `price:v2:tenant-7:SKU-123:VND` is safer for context isolation than a generic key `price:SKU-123` if pricing depends on tenant and currency. At the same time, access authorization and protection of sensitive data are still required even when the data is already in the cache.

## 5. When Should You Cache and When Should You Be Cautious?

| Situation | Assessment | Reason |
| --- | --- | --- |
| Product catalogs, rarely changing configuration | **Usually suitable** | Many repeated reads; can use TTL and delete on update |
| Expensive query or computation results with deterministic inputs | **Usually suitable** | Reuse results using a key that fully describes the inputs |
| Frequently read public profiles | **May be suitable** | Need to consider freshness, authorization, and update policy |
| Account balances, access permission checks, transaction decisions | **Requires special caution** | Stale data can cause business or security errors |
| Results that always differ, read only once | **Usually little benefit** | The cost of creating, storing, and managing the cache may exceed the benefit |
| Very large data, near-infinite number of keys | **Must be strictly bounded** | Risk of high memory consumption and high eviction rates |

There is no rule saying "every slow query should be cached." First, check why it is slow: a query missing an index, a poor algorithm, an API returning oversized payloads, or resource locking may need to be fixed directly. Caching is valuable when **results are reused frequently enough** and **the risk of stale data is clearly managed**.

Several questions should be answered before implementation:

1. How many requests repeat the same data? Can the key accurately represent every input that affects the result?
2. How long can the data be stale? What happens right after the origin data updates?
3. How large can a cache entry be at maximum, how many keys will there be, and is there a capacity limit policy?
4. If the cache is empty, expires all at once, or the cache service is unreachable, how will the origin handle the load?
5. What metrics measure effectiveness, and is there a way to detect if users are receiving wrong or stale data?

## 6. Cache Options Covered in This Module

In practice, there are multiple cache layers; each layer trades off latency, sharing scope, and complexity differently.

| Option | Where Does the Data Live? | Key Characteristics to Remember |
| --- | --- | --- |
| **Caffeine** | Memory of each Java process | Fast access, supports size/TTL limits and eviction; each instance has its own cache |
| **Redis** | Shared cache service over the network | Multiple instances can share data; requires managing connections, memory, availability, and expiration policies |
| **Spring Cache** | Abstraction layer integrated into Spring applications | Uses annotations such as `@Cacheable` and `@CacheEvict` to describe behavior; requires configuring an underlying cache provider such as Caffeine or Redis |

For example, a multi-instance system using standalone Caffeine instances may run into a situation where instance A has updated its cache while instance B still holds the old value. Redis lets instances read from the same cache store, but adds a network hop and an infrastructure component to operate. Some systems combine **L1 (in-application Caffeine)** and **L2 (shared Redis)**; this approach requires a consistent invalidation strategy across layers.

In Spring, the `@Cacheable` annotation marks a cache read point on a method, but **does not itself determine TTL, memory limits, eviction policies, or consistency guarantees**. Those depend on the configuration and characteristics of the cache provider. Subsequent lessons in this module will dive into key design, TTL, eviction, invalidation, stampede prevention, distributed caching, and hands-on practice with Caffeine, Redis, and Spring Cache.

## 7. What Should You Measure to Know If Caching Truly Works?

Adding a cache to a system does not automatically mean successful optimization. You should measure **before and after** under comparable load and datasets.

| Metric | Meaning | What to Watch |
| --- | --- | --- |
| **Hit ratio** | `hits / (hits + misses)` over a measurement window | Is the cache serving repeated reads? |
| **Latency p50, p95, p99** | Response time percentiles | The average may drop while miss requests remain slow |
| **Origin QPS / origin API call count** | Load on the data origin | Is the cache genuinely reducing load or just adding another processing layer? |
| **Capacity, key count, evictions** | Memory pressure and data lifecycle | Is the cache growing unbounded or constantly evicting useful data? |
| **Refresh time, stale data, cache errors** | Operational quality and correctness | Are users receiving overly stale data or errors when the cache fails? |

A high hit ratio does not automatically mean the system is fast and correct. For instance, most requests may hit the cache, while the misses are the most critical or expensive requests; or the cache hits well but holds wrong data. When measuring, evaluate **latency, origin load, cost, and correctness/freshness** together.

## 8. Thought Exercise

An API returns a list of 20 popular articles. The result is accessed 2,000 times/minute and changes only a few times per hour. The team wants to use a cache to reduce database load.

Try answering on your own:

1. What is the source of truth? What is the minimum key if the list varies by language and region?
2. If a 1-minute delay in updating the list is acceptable, what TTL is a reasonable starting point to test? When an editor changes the list, is invalidation needed?
3. With a 90% cache hit ratio, at most how many origin reads can be eliminated for this group of requests if each miss reads the origin only once?
4. If all keys expire right at the top of every minute, what risk arises during a traffic spike?

**Reference hints:** the key needs to distinguish at least language and region; a 1-minute TTL is an initial hypothesis to measure and weigh against invalidation operations; at 90% hit ratio, 2,000 reads/minute drops to about **200 origin reads/minute** under the stated assumptions; simultaneous expiration can cause a **cache stampede**, so consider staggering TTLs or coordinating a single reload thread per key.

## Key Takeaways

A cache temporarily keeps **a copy or computed result** to serve repeated reads faster and reduce load on the data origin. Every cache hit offers a chance to save time, but every copy also raises questions about **freshness, correctness, and memory cost**. A sound cache design starts by defining what data is allowed to be cached, how much staleness is acceptable, and how keys and invalidation work, then verifies the result with operational metrics rather than relying solely on the hit ratio.
