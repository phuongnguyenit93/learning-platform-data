# Purpose of Caching and Selecting Data for the Cache

A NoSQL system can handle thousands of read requests per second yet still be slow or expensive when the same content is repeatedly recomputed and queried. For example, a product page is accessed by 10,000 users in one minute: its name, images, listed price, and description may not change during that time, yet if every request goes straight to the database, the system must repeat nearly identical work over and over.

**Caching** is the technique of keeping a copy or a pre-processed result in a faster access tier in order to reduce wait time, lower the number of queries to the origin, and improve load capacity. However, **a cache is a copy with its own lifecycle**—it can become stale, be evicted, hold incomplete data, or have the wrong user scope. Choosing the wrong data to cache can degrade performance, consume excessive RAM, leak data, or return incorrect business decisions.

This lesson belongs to the **Data Caching** chapter of the **Database No SQL** module and focuses on answering:

- Why is caching needed with NoSQL, even when the database is already fast?
- Which data provides clear benefits when placed in a cache?
- Which data should be excluded or require special safeguards?
- How should latency, cost, consistency, capacity, and operability be balanced?
- When introducing a cache into a system, what must be measured to verify actual benefits?

The latency, traffic, capacity, and hit-rate values in the examples are **hypothetical assumptions for learning**, not fixed characteristics of Redis, MongoDB, Cassandra, DynamoDB, or any specific service. Cache hit rates, TTLs, and throughput in production must be measured based on actual access patterns, data models, and configurations.

## 1. What Is a Cache in a NoSQL Architecture?

A cache typically stores a mapping:

~~~text
Cache key                -> Cached value
"product:t01:SKU-A:v1"   -> {name, description, price...}
"category:t01:hot:v2"    -> [product IDs...]
"config:feature-flag"    -> {enabled: true}
~~~

A read request can follow this path:

~~~mermaid
flowchart LR
    C["Client"] --> A["Application"]
    A --> K{"Cache hit?"}
    K -->|Yes| H["Return cached value"]
    K -->|No| D["NoSQL source"]
    D --> S["Populate result into cache"]
    S --> R["Return data"]
~~~

- **Cache hit:** a matching entry is found and is still valid according to application rules.
- **Cache miss:** no entry exists, or the entry has expired or is invalid.
- **Source of truth:** the authoritative data source that determines business state.
- **Cache population:** placing a value into the cache after reading or computing it.
- **Invalidation:** rendering an old entry unusable after a change.
- **Eviction:** removal of an entry by the cache due to memory or capacity policies.
- **TTL (time to live):** the duration an entry is retained before expiring under policy.

Key takeaway: **the cache is not by default the authority that decides which data is correct**. For most business application systems, the database and commit/transaction logic determine whether an Order has been reserved, paid, or canceled.

## 2. Why Do We Still Need a Cache If "NoSQL Is Already Fast"?

A NoSQL database may optimize point lookups, yet it still has to perform real work every time it is called:

1. Route to the partition/shard.
2. Validate the connection, request headers, and access permissions.
3. Read memory/index/disk depending on data state.
4. Apply the chosen consistency level.
5. Deserialize and transmit the result over the network.
6. Possibly run aggregations or combine multiple partitions.
7. Account for capacity/quota and record metrics.
8. Experience variability during node failover, compaction, GC, or network jitter.

If the same data is read repeatedly and does not change frequently, a cache close to the application can skip most of these steps. **Reducing repeated work** is often a more important reason than simply "RAM is faster than disk."

~~~text
GET /products/SKU-A without cache:
  App -> DB round trip -> decode -> response

GET /products/SKU-A with cache hit:
  App -> memory/remote cache -> response
~~~

A cache hit in **in-process** memory can avoid network calls to the cache altogether. A cache hit in Redis still incurs a network round trip, though it is usually cheaper than a complex source query. However, a remote cache may not help if the value is very large, the network is unstable, or the source is already close to the application and the query is very cheap.

## 3. Key Purposes of Caching

| Purpose | How caching helps | Example |
|---|---|---|
| **Reduce latency** | Return pre-existing data without re-querying or recomputing | Product details |
| **Reduce source load** | Limit read QPS hitting NoSQL | Hot product page |
| **Save cost** | Reduce capacity and data processing at the source | Repeated dashboard |
| **Increase throughput** | Same cluster serves more read intents | Catalog read API |
| **Reduce fan-out** | Store aggregated results across multiple partitions | Top weekly products |
| **Reduce computation** | Reuse transform/enrichment results | Configuration filters |
| **Reduce tail latency** | Avoid distant or slow queries on some requests | Caching regional data near users |
| **Protect against bursts** | Absorb many reads on the same key | Flash sale event |
| **Bounded fault tolerance** | Can return stale data when the source fails if the contract allows | Guide/documentation content |
| **Reduce external system calls** | Avoid repeating costly API lookups | Verified metadata |

Caching does **not** guarantee all goals simultaneously. A high cache hit rate can reduce DB calls while creating a cache hot key, increasing RAM cost, or returning excessively stale data. Each goal requires its own metrics and limits.

## 4. Distinguishing Cache from Database, Replica, and Materialized View

| Component | Primary role | Can data be discarded/rebuilt? | Key considerations |
|---|---|---|---|
| **Transactional NoSQL source** | Record authoritative business state | Usually cannot be arbitrarily lost | Durability, consistency, backup |
| **Read replica** | Replicate source, serve selected reads | Not an arbitrary disposable cache | Replication lag/failover |
| **Cache** | Store data that can be fetched/recomputed | Usually can be lost entirely | Miss, eviction, stale, stampede |
| **Materialized view** | Maintain projection for an access pattern | Can be rebuilt if source/log exists | Freshness, updates, reconciliation |
| **Search index** | Optimize search/filtering | Can be rebuilt if source is sufficient | Index lag, query semantics |
| **Warehouse** | Large-scale analytics/reporting | Depends on data contract and backup | Snapshot/cutoff, lineage |

In practice, a materialized view can serve **as the source for a cache**, and a cache can hold results from a warehouse. However, do not treat every component that "holds a copy" as having the same consistency and durability contract.

For example: a cached product description can be discarded and reloaded from NoSQL. A durable ledger containing information on a captured Payment **cannot** be stored solely in a cache if it is the only proof of the transaction.

## 5. Goals Must Be Tied to Actual Access Patterns

Before selecting data, record the read paths:

~~~text
GET /products/{sku}            7,000 req/s
GET /categories/hot              800 req/s
GET /orders/{orderId}            300 req/s
GET /inventory/{sku}           1,500 req/s
GET /admin/revenue-report         10 req/min
POST /reservations               600 req/s
~~~

These numbers are hypothetical. You cannot decide based solely on QPS:

- Product description is read often and changes rarely: **good cache candidate**.
- Inventory availability is read often but updated continuously and governs stock allocation: **cache only as a display hint**, not as an authoritative allocation result.
- Orders by ID are not necessarily repeated often; with millions of distinct IDs, caching may be ineffective.
- Revenue report is compute-heavy with low request frequency; you can cache the **aggregated result** with a freshness contract or use a materialized view.
- POST reservation is a command that creates side effects; you cannot "cache the response" like a normal GET without an idempotency/outcome protocol.

**Access patterns are the primary input to caching decisions**, not the database type or endpoint name.

## 6. Read Frequency and Key Repetition

A dataset with high total read QPS may still cache poorly if nearly every request uses a new key.

~~~text
Case A:
  10,000 GET/s
  100 product keys frequently repeated
  -> Opportunity for a high hit rate.

Case B:
  10,000 GET/s
  Every request has an orderId never read before
  -> Almost complete cache misses.
~~~

You must measure:

- Number of **unique keys** over a time window.
- Popularity skew (popular/hot keys).
- Number of times a key is re-read **before TTL expiry or eviction**.
- Distance between two accesses to the same key (*reuse distance*).
- Read QPS by tenant and by business group.
- Share of accesses going to the top 1% and top 10% of keys.

A catalog of 100,000 products can be easy to cache if only the top 500 most-viewed SKUs generate the majority of reads. Conversely, if 100,000 customers each view their own Order, a high request volume does not mean a small hot dataset.

## 7. Read-to-Write Ratio and Value Stability

A useful metric is the **read-to-update ratio** per key or group:

\[
R = \frac{\text{reads in period}}{\text{updates in the same period}}
\]

Suppose:

- SKU-A description is read 20,000 times/day and edited 1 time/week.
- Live bidding price is read 3,000 times/second and updated 2,000 times/second.
- User preference is read 100 times/day and changed 1 time/month.

Description has strong caching potential; live bid price requires tight latency/freshness and a different strategy; preference can also be cached effectively if reused.

However, **read/write ratio alone is not enough**: data may change rarely yet carry severe consequences when stale (for example, revoked access permissions). Therefore, rate of change must be combined with **the risk of returning a stale copy**, not just how many more times it is read than written.

## 8. Source Query Cost and Data Generation Cost

An expensive source query is usually a stronger cache candidate than a very cheap point lookup.

| Read type | Source cost | When caching can help |
|---|---|---|
| Get product by ID | Single key lookup | Reduce QPS/latency at hotspots |
| List top-20 category | Index query + sort | Reduce repeated queries |
| User permissions from multiple services | Multiple lookups + merge | Reduce fan-out, though permissions need strong invalidation |
| Monthly chart | Multi-day aggregation | Cache result with a cutoff |
| Country code list | Small, nearly immutable | Local cache fits very well |
| Every-new-order unique key | Single point read, rarely repeated | May not be worth caching |
| Large raw export | Streaming millions of rows | Should not be stuffed entirely into RAM cache |

Data that is **rarely read yet very expensive to compute** can still be worth caching if the result is reused enough times and storage cost is small. Conversely, a very cheap query with a large result and no repetition can make the cache costlier than the source.

## 9. Data Freshness Is a Business Constraint

Before caching, ask: **how stale is the user allowed to see the data?**

| Data | Possible acceptable lag | How to use cache |
|---|---|---|
| Country list | Hours/days by version | Local or shared cache |
| Product description | Seconds/minutes depending on policy | TTL + invalidation |
| Most-viewed leaderboard | A few minutes | Cache aggregated result |
| Forecasts/statistical counters | Seconds/minutes depending on UX | Include updated timestamp label |
| Promotional price | May be very short | Cache for display, revalidate at checkout |
| Inventory for reservation | Stale copy cannot be used for decisions | Authoritative conditional write |
| Revoked access permissions | May require near-immediate effect | Token/version/revocation strategy |
| Payment status | Must not self-confirm from stale cache | Source/outcome lookup |

These ranges are **classification examples**, not defaults. "Allowed stale for 60 seconds" should be explicitly stated in the data/API contract, including scenarios where an invalidation event is delayed, the cache loses connectivity, or the database is failing over.

### 9.1. Freshness Is Not the Same as TTL

A 60-second TTL does not automatically prove the value is at most 60 seconds old:

~~~text
T=0     Source price = 100, cache populate TTL 60s.
T=1     Source price = 120.
T=59    Cache still returns 100.
~~~

The returned value can already be nearly 58 seconds stale. If **stale-while-revalidate** applies after TTL expiry, the data age can be even higher. If clocks, caching, or replication allow refreshing from a lagging replica, a TTL measured from cache population does not even reflect the age of the underlying data.

Distinguish between:

- **Cache entry lifetime:** how long the entry lives in the cache.
- **Source version age:** how far the copy lags behind the source.
- **Staleness budget:** how much lag the business tolerates.
- **Invalidation delay:** how long after commit it takes for the cache to drop the old copy.

## 10. Value Size and Key Count

Caches typically use limited memory or storage that charges a high cost per byte. Caching decisions must consider:

1. How large are the average and p99 values?
2. How many unique keys are active?
3. How much metadata does each entry require (key, TTL, hash, object overhead)?
4. Must multiple tenants/regions keep duplicate copies?
5. Is the data compressed/serialized efficiently?
6. Is there fan-out multiplying many variants of the same item?
7. How much headroom is needed to avoid an eviction storm?
8. Does the cache need replication for availability, and what is the replication cost?

Simple estimate:

\[
M_{\mathrm{raw}}\approx N_{\mathrm{entries}}\times
(S_{\mathrm{key}}+S_{\mathrm{value}}+S_{\mathrm{overhead}})
\]

For a hypothetical example of 2 million entries, averaging 1 KiB each including key and metadata:

\[
M_{\mathrm{raw}}\approx 2,000,000\ \mathrm{KiB}
\approx 1.91\ \mathrm{GiB}.
\]

That is only the **hypothetical raw representation size**, excluding allocator fragmentation, eviction headroom, replication, snapshots, runtime overhead, and the actual entry size distribution. Never size a node simply by dividing average payload by machine RAM.

## 11. Working Set: Cache Only Actively Used Data

The **working set** is the set of keys accessed frequently enough within a meaningful time window. A cache does not need to hold the entire database; it needs to hold keys whose repeated reads pay off.

~~~text
Source database: 500 million product/item records.
Last 10-minute active keys: 80,000.
Top 5,000 keys account for 75% of reads.
~~~

A cache holding the top hot keys can deliver most of the benefit without buying enough RAM for 500 million records.

> **Prioritize caching data likely to be accessed again before expiration or eviction**, rather than caching simply because the data exists.

If data is placed into the cache once and never read again, the populate operation adds network, serialization, and storage overhead with little benefit. This is **cache pollution**.

## 12. Hit Ratio and Miss Ratio: Fundamental Metrics

\[
\text{Hit ratio}=\frac{\text{cache hits}}{\text{lookups}}
\qquad
\text{Miss ratio}=1-\text{Hit ratio}.
\]

Example with 100,000 lookups:

~~~text
Hits:    85,000
Misses:  15,000

Hit ratio = 85%
Miss ratio = 15%
~~~

However, hit ratio alone is insufficient to evaluate benefit:

- The 85% hits might be keys whose source lookup takes only 1 ms, while the 15% misses are 2-second queries.
- The cache might store many empty/error responses to artificially "boost hits."
- Cache hits might return stale values violating the contract.
- Source read amplification might remain high because each miss triggers multiple retries.
- An aggregate hit rate might hide a tenant experiencing a nearly 0% hit rate.
- A high hit rate might come from a few ultra-hot keys while memory is filled with cold keys.

Measure **hit ratio by operation, value class, tenant, and size**, alongside **latency/cost saved**, rather than chasing 99% at all costs.

## 13. Making Caching Decisions Based on Expected Benefit

A simple model for average latency:

\[
E[L]\approx
h\cdot L_{\mathrm{hit}}+
(1-h)\cdot L_{\mathrm{miss}},
\]

where `h` is the cache hit probability, `L_hit` is hit-path latency, and `L_miss` is miss-path latency (which may include population).

Hypothetical example:

~~~text
Uncached source read:           40 ms
Cache hit:                       3 ms
Cache miss:                     45 ms
Hit rate:                       80%
~~~

\[
E[L]\approx 0.8\times3+0.2\times45
=11.4\ \mathrm{ms}.
\]

This lowers the average compared to 40 ms, yet **you cannot infer p99 from it**: the miss path may time out or suffer a stampede. A rough formula for source reads if every miss causes exactly one query and ignoring refresh/prefetch:

\[
Q_{\mathrm{source}}\approx Q_{\mathrm{requests}}\times(1-h).
\]

10,000 GET/s at a 90% hit rate may leave around 1,000 source reads/s; in reality there are also refreshes, invalidations, retries, warm-ups, and concurrent misses.

A sound caching decision measures **latency, bytes/CPU/capacity saved, cache cost, and staleness risk**. A high cache hit rate is not the end goal.

## 14. The "Value" of a Cache Entry

A guiding model:

\[
\mathrm{Benefit}(k)\approx
\mathrm{Expected\ reused\ reads}(k)
\times \mathrm{Source\ work\ saved\ per\ hit}(k)
-\mathrm{Cache\ costs}(k).
\]

Cache costs include population, storage, network, replication, serialization, invalidation, outage handling, monitoring, and the **business cost of stale data**.

| Candidate | Reuse | Source cost | Size | Staleness risk | Notes |
|---|---|---|---|---|---|
| Hot product detail | High | Moderate | Small | Manageable | Very suitable |
| Rarely read individual PDF invoice | Low | Possibly high | Very large | Sensitive | Object store/CDN may be better than RAM |
| Top-20 category | High | Expensive aggregate | Small | A few minutes acceptable | Good for cache/materialization |
| Available stock for confirmation | High | Possibly moderate | Small | Very high | Do not use cache as authority |
| Rare ad hoc filter report | Low | High | Hard to predict | Varies | Use report job/materialization |

Do not equate **cacheable** with **should be cached in Redis**. Large, rarely changing files may fit object storage/CDN; small configurations may fit an in-process cache.

## 15. Ideal Data for Caching

Typical candidates:

1. Static reference catalogs: country codes, product categories, non-sensitive metadata.
2. Hot product details: names, descriptions, images, nearly immutable attributes.
3. Popular lists: featured products, top categories, trending items.
4. Read results requiring multiple lookups or CPU-intensive transforms.
5. Rarely changing user preferences, with per-user/tenant keys and permissions.
6. Expensive deterministic computations with stable inputs/versions.
7. Feature/configuration data **if** an appropriate emergency invalidation mechanism exists.
8. Presentation-oriented statistics where eventual consistency is acceptable.
9. Reference data with clear versions/release cycles.
10. Read projections that can be rebuilt from an authoritative source.

Common criteria: **high reuse, sufficiently high recomputation/fetch cost, controllable size, contract-allowed staleness, and a recovery path when the cache is lost**.

### 15.1. Separating Fields with Different Volatility

A product document:

~~~json
{
  "sku": "SKU-A",
  "title": "Headphones",
  "description": "Long description",
  "listPrice": 500000,
  "promotionPrice": 420000,
  "availableToSell": 3,
  "catalogVersion": 104
}
~~~

You do not have to cache the **entire document** under a single TTL:

- `title/description`: change rarely, can be cached longer.
- `promotionPrice`: display can be cached under control, but must be recalculated/verified at checkout.
- `availableToSell`: volatile snapshot, **never use as the sole basis for reservation**.
- `catalogVersion`: supports versioned keys/invalidation.

Separating appropriate projections avoids letting a rapidly changing field force the entire object to be invalidated or letting a strictly fresh field be dragged into a long TTL.

## 16. Data That Should Not Be Cached Naively

| Type | If cached improperly | Mitigation |
|---|---|---|
| Stock availability for reservation | Overselling / false rejections | Conditional write at source |
| Payment completion/outcome | Reporting success before commit | Authoritative outcome lookup |
| Account balance for transfers | Exceeding balance limits | Appropriate ledger/transaction |
| Recently revoked access permissions | Unauthorized access | Revocation/version validation |
| Checkout final price / coupon quota | Wrong price/quota | Revalidate under transaction rules |
| PII or private fields | Cross-tenant/user leakage | Encryption/permissions/minimization |
| Multi-GiB raw exports | RAM pressure/eviction | File/object storage |
| Random one-off keys | Low hit rate, cache pollution | Read from source |
| Sole original business data | Cache loss means business loss | Durable data store |
| OTP/secrets | Exposure or improper reuse | Specialized design per threat model |

Not all sensitive data is **forbidden** from caching; session/security systems may use dedicated caches with strict security and revocation rules. However, a shared public cache must not hold such data merely for speed.

## 17. Object Cache and Query-Result Cache

**Object cache:**

~~~text
product:t01:SKU-A -> ProductView
product:t01:SKU-B -> ProductView
~~~

**Query-result cache:**

~~~text
search:t01:category=headphones:sort=popular:page=1
  -> [SKU-A, SKU-B, SKU-C]
~~~

| Criterion | Object cache | Query-result cache |
|---|---|---|
| Key | Business ID + scope/version | Filters/sort/page/locale/tenant |
| Reuse | Multiple endpoints use the same object | Many requests run the exact same query |
| Invalidation | By object ID | One update affects many query keys |
| Cardinality | Scales with active objects | Can explode with filter combinations |
| Size | Payload per object | Data may be duplicated across many lists |
| Freshness | Checked per object/version | Entire result set must be accurate |

Query-result caching is only useful when queries can be **normalized into a small, repeating set**. If every request carries dozens of arbitrary filters, cache key cardinality can grow too large and hit rates will stay low.

## 18. Cache Keys Must Include Every Variable Affecting the Result

Example:

~~~text
Bad:
  "search:headphones"

Better:
  "search:v3:tenant=t01:locale=vi:category=headphones:
   sort=popular:page=1:currency=VND:visibility=public"
~~~

If prices vary by currency, discounts vary by user group, or results are scoped by tenant, **omitting variables from the key can return wrong data or leak information**.

A stable key can follow:

~~~text
<app>:<view>:<schemaVersion>:<tenant>:<businessId>:<variant>

shop:product:v4:t01:SKU-A:vi-VN
shop:category-top:v2:t01:headphones:week-2026-W46
shop:profile-view:v3:t01:u42:basic
~~~

Do not store passwords, access tokens, or raw PII in keys; use opaque IDs/hashes with proper semantics. Do not cache an entire private response for multiple users under a single key. **Authorization must still be checked on every request per the threat model**, unless caching authorization policies with an equivalent security contract.

## 19. In-Process, Distributed, or Edge Cache?

| Tier | Pros | Cons | Example |
|---|---|---|---|
| **In-process L1** | Very fast, no network | Separate copy per instance, hard invalidation | Small config/reference data |
| **Distributed L2** | Shared across instances | Network, hot keys, cache outage | Product views |
| **CDN/edge** | Close to client, reduces origin traffic | Cache-control/private/public/region invalidation | Static assets |
| **Browser/client** | Can eliminate HTTP requests | Hard to force refresh, heterogeneous clients | Versioned assets |
| **Materialized view** | Optimizes underlying compute/queries | Pipeline, lag, rebuild | Daily rankings |
| **Object storage** | Good for large files, long retention | Not like a RAM cache | Reports/images |

The more tiers you add, the more places can hold stale copies. An L2 invalidation command **does not automatically clear L1, CDN, or browser caches**. Freshness must be defined **end-to-end**, especially for data involving permission or price changes.

## 20. Cache-Aside: Reading from Source on Miss

~~~mermaid
flowchart TD
    A["GET product"] --> B["Read cache"]
    B --> C{"Valid entry?"}
    C -->|Yes| D["Return cached value"]
    C -->|No| E["Read NoSQL source"]
    E --> F["Populate cache with TTL/version"]
    F --> G["Return source value"]
~~~

**Cache-aside (lazy loading)** places cache checking and population in the application.

Pros: only caches keys that are actually read; clear authoritative source; cache loss is recoverable if the source has sufficient capacity to absorb misses.

Cons: slow misses; concurrent misses on the same key can overload the database; source updates require invalidation; prone to **read-populate race** if an old value is written back after the source has changed.

Cache-aside is typically a sensible starting point for read-heavy, regenerable data, **which does not mean it suits every business state**.

## 21. Cache Write Strategies and Data Suitability

| Strategy | Idea | Suitable for | Risks |
|---|---|---|---|
| **Cache-aside** | Read source on miss, then populate | Repeated reads, easy to rebuild | Stale data and population races |
| **Write-through** | Write layer updates cache and source per protocol | Wanting cache warm right after write | Atomicity across two systems |
| **Write-around** | Write source, skip populating cache | Write-heavy, rarely read | First read misses |
| **Write-behind/back** | Accept write in cache, flush to source later | Specialized workloads | Lost writes if cache fails before durable flush |
| **Read-through** | Cache layer fetches source on miss | Supported by library/service | Dependency/policy harder to observe |
| **Refresh-ahead** | Refresh hot entries before TTL | Hot, stable keys | Background load |

**Write-through does not automatically guarantee an atomic transaction between cache and NoSQL.** A source commit succeeding while the cache update fails can still occur. Write-behind is riskier if the cache is the only place holding unpersisted mutations; it is unsuitable for Payment/Reservation without a durable log and exact protocol.

Select the data first, then select the strategy: catalog descriptions can use cache-aside; stock reservations require source commits; analytics aggregates can be eventual; business event ledgers require durability.

## 22. Per-Data-Class TTL, Not One Number for Every Key

| Cache class | Hypothetical trial TTL | Conditions |
|---|---:|---|
| Country code list | 24 hours | Reference version and update policy |
| Product description | 10 minutes | Invalidate when editor publishes |
| Trending list | 1 minute | Display timestamp |
| Feature config | 30 seconds | Emergency kill switch not relying solely on TTL |
| Read-only summary | 5 minutes | Include cutoff/freshness label |
| User profile projection | 30 seconds | Proper user scope and invalidation |
| Inventory display hint | 1–5 seconds | Revalidate source at checkout |
| Permission data | Do not pick arbitrarily | Security revocation contract |

These numbers are illustrative only. TTL must be based on **frequency of change, freshness budget, miss cost, invalidation, and source capacity**.

### 22.1. Low TTLs Can Cause Miss Storms

A hot key receives 20,000 GET/s with a 1-second TTL. When the key expires, many requests can simultaneously miss and hit the database before one request finishes populating it. Low TTLs reduce stale retention windows but can increase source load when stampede protection is absent.

High TTLs reduce misses, yet if invalidation fails, stale data persists longer. **TTL does not replace explicit invalidation** when the business needs updates to take effect quickly.

## 23. Negative Caching: When to Cache "Data Does Not Exist"?

~~~text
GET product:SKU-NOT-FOUND
  -> DB confirms NOT_FOUND
  -> cache NOT_FOUND marker with short TTL
  -> repeated requests can return 404 from cache
~~~

Benefits: reduces repeated queries for invalid/non-existent IDs.

Risks:

- The key might be created right after cache population.
- DB timeout or permission denied **does not mean NOT_FOUND**.
- A shared cache must not leak the existence of another user's object.
- Bots sending many random IDs can blow up negative cache cardinality.
- Markers must be invalidated upon object creation if immediate visibility is required.

Use short TTLs, cap the number of negative entries, and distinguish **ABSENT, FORBIDDEN, TIMEOUT, UNKNOWN**. Never turn a network error into "does not exist."

## 24. Cache Aggregated Results Instead of All Raw Events

A dashboard displays the top 20 products, while the source holds millions of view events:

~~~text
Input: 5 million events/day.
Output: 20 SKUs and scores for a 5-minute window.
~~~

You can store:

~~~json
{
  "windowStart": "2026-11-14T10:00:00Z",
  "windowEnd": "2026-11-14T10:05:00Z",
  "updatedAt": "2026-11-14T10:05:12Z",
  "items": [
    {"sku": "SKU-A", "views": 1200},
    {"sku": "SKU-B", "views": 1050}
  ]
}
~~~

Small cache footprint, high read reuse, avoids cross-partition fan-out. However, late or replayed events can skew aggregates. You need event deduplication and a **window/watermark/cutoff contract**, not just a TTL.

## 25. Cache a Projection Instead of the Full Document

Source:

~~~json
{
  "productId": "SKU-A",
  "publicInfo": {"name": "Headphones", "description": "..."},
  "supplierContracts": {"internalNote": "private"},
  "inventory": {"available": 3},
  "auditHistory": ["...large list..."]
}
~~~

Caching the entire object wastes RAM, transfers unused fields, puts sensitive info into a broad-access cache, and forces short TTLs due to volatile stock.

Public cache projection:

~~~json
{
  "sku": "SKU-A",
  "name": "Headphones",
  "description": "...",
  "imageUrl": "/images/SKU-A.png",
  "catalogVersion": 104
}
~~~

Admin/checkout projections need separate cache namespaces, authorization, and TTLs. Do not share payloads containing private fields while expecting the UI to hide them.

## 26. Read-Populate Race: Invalidation Can Still Leave Stale Data

~~~text
T1 Reader R misses cache, reads DB version=7.
T2 Writer W updates DB version=8.
T3 Writer W DELs cache key.
T4 Reader R writes back version=7 it just read into cache.
T5 Subsequent requests read stale v7.
~~~

Mitigation approaches:

- Attach a **version**; only replace the cached value if the new version is not lower.
- Use version/generation keys, where a new key changes upon source commit.
- Perform conditional population or compare-and-set on metadata.
- Accept a bounded stale window via TTL/invalidation if the business permits.
- For critical decision steps, read/commit directly at the authoritative source.

**Cache invalidation is harder than calling DEL(key)** because of execution ordering, in-flight readers, network delays, and crashes.

### 26.1. Why DB Write Followed by DEL Is Not Enough

~~~text
DB write commit -> DEL cache
~~~

This is a useful pattern, yet it does not guarantee atomicity:

1. The process may crash after DB commit but before DEL.
2. DEL may time out.
3. A missed reader may populate an old value after DEL.
4. L1 or another region may not have received the invalidation yet.

If eventual consistency is acceptable, add TTL, versioning, repair, and observability. If a decision cannot tolerate staleness, **the cache must not act as the authority**.

## 27. Cache Stampede / Thundering Herd

~~~text
Hot key: product:SKU-A
10,000 users open the page at the same time.

Cache entry expires.
10,000 requests -> MISS
10,000 source GETs -> hot DB partition / overload.
~~~

Countermeasures:

- **Single-flight:** requests for the same key within one process share a single fetch.
- **Distributed lease:** one worker refills while others wait or return permitted stale data.
- **Stale-while-revalidate:** return labeled stale data and refresh in the background.
- **TTL jitter:** prevent many keys from expiring simultaneously.
- **Refresh-ahead/prewarming:** for predictable hot keys or campaigns.
- **Admission/rate limiting:** avoid exceeding source capacity.

Single-flight **within one process does not mean one refill cluster-wide**. Distributed locks need expiration/fencing and failure handling. Never let a lock or cache outage block requests indefinitely.

## 28. Hot Cache Key: Hotspots Can Relocate

When an extremely hot SKU lives in a distributed cache, NoSQL load drops, yet every GET can converge onto **a single cache key/slot/node**.

Symptoms: cache GET p99 rises, node network saturation, high CPU/event loop load, connection pool waits; DB QPS drops yet the API is still slow.

Mitigations:

- Short-lived L1 local cache for hot values.
- CDN for public immutable assets.
- Read replicas/client-side caching if supported by the platform.
- Multiple read-only copies with proper invalidation.
- Reduce value size; cache projections instead of full objects.
- Request coalescing or pre-aggregation.

**Caching shifts load off the database, yet it can create a new hotspot.** Monitor both cache owners and DB owners.

## 29. Eviction Differs from TTL

TTL expires by time policy; **eviction** removes entries early due to memory pressure.

Common policies depending on engine:

- **LRU:** retains recently used keys.
- **LFU:** retains frequently used keys.
- **TTL-aware:** prioritizes entries nearing or past expiration.
- **Size/cost-aware:** considers size and recovery cost where supported.
- **Random:** may evict hot entries and cause unexpected misses.

A large sequential scan can cause cache pollution and evict hot entries. Monitor eviction rate, allocated memory, fragmentation, hit ratio per key group, and miss causes. **An entry with an unexpired TTL is not guaranteed to remain in the cache.**

## 30. Cache Miss Must Be a Valid Execution Path

~~~text
Cache down / key evicted / TTL expired
  -> application checks deadline/permissions
  -> reads source under rate/concurrency limits
  -> returns response or degraded outcome
~~~

A sound architecture prepares for:

- How many cold misses can the source sustain?
- Do bounded concurrency and circuit breakers prevent overload?
- Are TTL jitter, request coalescing, and gradual warmup in place?
- Are retry/deadline and stale-if-error contracts defined?
- Does critical data have a durable source for reconstruction?
- If the cache is empty after a restart, does the application recover?

A cache is usually **optional for correctness** yet may be **critical for serving capacity**. If a system only provisions enough DB capacity for a 5% miss rate, a cache outage can cause severe overload; a degradation/queueing/admission plan is essential.

## 31. The Cache Must Never Be the Sole Copy of Critical Business State

Never store the following solely in a volatile cache:

- A CONFIRMED Order.
- A Payment receipt/outcome or transaction requiring reconciliation.
- A granted reservation hold not yet durably persisted.
- A PENDING business intent after a client timeout.
- The sole audit event of a sensitive operation.

If a cache failure loses this information, it is being used as a **primary database/durable queue** without a durability contract.

~~~text
Transactional source:
  durable records and authoritative outcome

Cache:
  derived representation that can be evicted/rebuilt

Outbox/event log:
  durable integration intent + replay/idempotency
~~~

Some systems use Redis or an in-memory data grid as a primary datastore with purposefully designed persistence and replication. In that case, **evaluate it as a database with a source-of-truth contract**, do not assume characteristics of a disposable cache.

## 32. Caching Data Related to Permissions and Tenants

A user has permission to view a document at T0; at T1, access is revoked. If the cache continues returning a stale response without verifying permissions, that is a **security bug**.

Safeguards:

1. Cache base public/non-sensitive data and check permissions on every request.
2. For personalized caches, include appropriate tenant/user/scope/version in the key.
3. Have revocation tokens/generations or invalidation events meeting latency requirements.
4. Never return user A's cached response to user B because the URL matches.
5. Logout/role changes must enforce session/permission version rules.
6. Separate public CDN caches from private authenticated responses.
7. Short TTLs are supplementary—they do not replace revocation when immediate effect is needed.
8. Do not log raw cached payloads or keys containing secrets/PII.

Caching an authorization decision can be valid in specialized systems, provided you define **validity duration, revocation mechanisms, and behavior when the validation service fails**.

### 32.1. Multi-Tenant Cache Keys

Wrong:

~~~text
cacheKey = "product:SKU-A"
~~~

If SKU-A exists across multiple tenants with different prices/data, tenants may receive the wrong response. Scoped key:

~~~text
product:v4:tenant=t01:SKU-A:currency=VND
~~~

Even when the key distinguishes tenants, the application must **verify the user belongs to that tenant**, never trusting an arbitrary `tenantId` from the client.

## 33. Query Parameters Can Explode Cardinality

An endpoint:

~~~text
GET /analytics?from=2026-11-14T10:00:01.003Z
               &to=2026-11-14T10:00:59.871Z
~~~

If every request has a time window differing down to the millisecond, each combination generates a new key. Options:

- Choose fixed minute-level windows if semantics allow.
- Normalize parameter ordering, timezone, encoding, and defaults.
- Cache only popular report templates/filters.
- Materialize aggregates into fixed buckets and combine them.
- Do not cache overly specific, rarely repeated requests.
- Include algorithm/schema version in the key.

**Do not arbitrarily round timestamps** for financial reports or queries requiring exact boundaries; normalization must preserve exact semantics.

## 34. MongoDB: Caching Projections for Repeated Queries

Example point query for a public product:

~~~javascript
db.products.findOne(
  { tenantId: "t01", sku: "SKU-A" },
  {
    projection: {
      _id: 0,
      sku: 1,
      title: 1,
      description: 1,
      imageUrl: 1,
      catalogVersion: 1
    }
  }
);
~~~

If a few products are very hot, the application can cache the **small projection** instead of the full document.

Notes:

- The query must have an index matching the schema/access pattern.
- Reading from a secondary may be stale depending on read preference/concern.
- Tenant/locale/price variants require distinct keys.
- Product updates require invalidation/TTL/versioning to avoid read-populate races.
- Change stream invalidation can lag or be interrupted; resume/repair logic is needed.

**Caching does not replace indexing and data modeling.** If the miss path is an unbounded collection scan, the cache only temporarily masks the issue; cold starts or expirations can still overload the system.

## 35. DynamoDB: Reducing Read Capacity on Hot Items

A table has a product item fetched repeatedly with GET:

~~~text
Source:
  Get Product by tenantId + sku

Cache:
  catalog:tenant=t01:sku=SKU-A:v4 -> ProductView
~~~

Caching can reduce source reads and capacity usage. However:

- The source must still sustain planned cold misses and retry storms.
- A hot cache key can still become a new hotspot.
- A cache hit is not inherently equivalent to a strongly consistent read.
- Conditional writes/transactions to reserve stock must still happen at the source.
- Secondary indexes/projections may have different freshness semantics than the base table.
- Stream-based invalidation may arrive late.

With integrated caching services, read the **consistency, TTL, invalidation, and failure behavior of the exact version/mode used**. Do not assume a committed write will immediately make all cached reads see the new version.

## 36. Cassandra/ScyllaDB: Cached Read Patterns and Hot Partitions

A wide-column table designed for partition-key queries:

~~~text
events_by_device_day:
  PK = deviceId + day
  repeated reads latest 20 events

App cache:
  "latest-20:device-42:day=2026-11-14" -> EventSummary
~~~

Considerations:

- Latest events change whenever a new record arrives; TTL/invalidation must match.
- Caching a large scan can produce a very large value.
- Tombstones/compaction can make the miss path far costlier than the hit path.
- For write-induced hot partitions, **changing the data model/partitioning** may matter more than adding a cache.
- Consistency levels carry different contracts; a cache hit cannot pretend to achieve `LOCAL_QUORUM`.
- Replica/cache outages can push reads back onto the source.

A cache hit does not prove read-your-writes. If a client just wrote a new event, the application needs session logic, bypasses, or revalidation if immediate visibility is required.

## 37. Redis: A Distributed Cache with Its Own Costs and Limits

Redis is commonly used as a remote cache due to efficient key operations, TTL support, and eviction policies. Yet do not assume:

- Redis GET costs zero CPU or network.
- Every hit is faster than an in-process cache.
- A hot key automatically distributes evenly across nodes.
- TTL alone suffices for correctness.
- Redis Cluster multi-key operations are always atomic across slots.
- A cache is always as durable as a transactional source.

Illustrative commands with placeholders:

~~~text
SET product:v4:t01:SKU-A:vi-VN <serialized-value> EX 300
GET product:v4:t01:SKU-A:vi-VN
DEL product:v4:t01:SKU-A:vi-VN
~~~

`<serialized-value>` represents serialized bytes, not syntax to copy and run verbatim. Invalidation after a source commit needs race/version handling if freshness contracts are strict.

Redis Cluster uses hash slots: keys sharing a hash tag land in the same slot, which helps some multi-key operations yet can also create hotspots. Key naming also impacts privacy, namespaces, and memory overhead.

## 38. Java: Application-Tier Cache-Aside

Suppose a repository:

~~~java
public interface ProductRepository {
    ProductView findPublicView(String tenantId, String sku);
}

public record ProductView(
    String sku,
    String title,
    String description,
    long catalogVersion
) {}
~~~

Java pseudocode to illustrate policy:

~~~java
public ProductView getProduct(String tenant, String sku) {
    String key = "product:v4:" + tenant + ":" + sku;

    ProductView cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    ProductView current = repository.findPublicView(tenant, sku);
    if (current != null) {
        cache.put(key, current);
    }
    return current;
}
~~~

This is **pseudocode**—it omits a concrete cache class and does not solve negative caching, stampedes, timeouts, or stale refills. For production, use a cache library with appropriate **maximum size/weight, TTL, metrics, loading coalescing, and lifecycle management**.

If the app has 20 instances, each instance holds its own L1. A source update may require invalidating 20 copies or using TTL/versioning with an accepted stale window. Do not treat an in-process cache as a cluster-wide synchronized store.

## 39. Versioned Cache Entries and Avoiding Regressive Writes

A cached value can carry the source version:

~~~java
public record CachedProduct(
    ProductView value,
    long sourceVersion,
    long fetchedAtEpochMillis
) {}
~~~

Requirements:

- The source provides a **monotonic version** per entity.
- The cache compares versions **atomically** if stale populations are to be rejected.
- Invalidation/deletion carries a generation/tombstone so old values are not resurrected.
- Enforce a minimum session version when the API requires read-your-writes.
- Do not confuse the cache population timestamp with the source data version.

Pseudocode:

~~~text
putIfNewer(key, candidate, version):
  atomically:
    old = cache[key]
    if allowedByGeneration(version, deletionMarker)
       and (old absent OR version > old.sourceVersion):
        cache[key] = candidate
    else:
        reject stale candidate
~~~

Do not assume any arbitrary cache library supports proper compare-and-set. In particular, an "absent entry" after DEL may require a generation marker to stop an in-flight old fetch from refilling stale data.

## 40. L1 + L2 + NoSQL: Multiple Tiers, Multiple States

~~~mermaid
flowchart LR
    C["Client"] --> A["Application"]
    A --> L1{"L1 local cache"}
    L1 -->|miss| L2{"L2 distributed cache"}
    L2 -->|miss| DB["NoSQL source"]
    DB --> L2
    L2 --> L1
~~~

Pros: L1 avoids remote cache round trips; L2 is shared across instances; the source absorbs final misses.

Cons:

- Invalidations must reach both L1 and L2, or L1 must have bounding TTL/version guarantees.
- L1 can be stale even when L2 is fresh.
- Each tier has its own timeouts, evictions, and failure modes.
- When L2 goes down, many L1 misses converge simultaneously onto the source.
- Measure `L1-hit`, `L2-hit`, `source-miss`, and logical request latency separately.

Add another tier only when it resolves a measured bottleneck; there is no rule saying "more cache tiers are always better."

## 41. Selective Prewarming

A campaign may know the top 200 heavily viewed SKUs in advance:

~~~text
Before campaign:
  populate public ProductViews for 200 hot SKU.
  verify source version and TTL.
  throttle cache warm-up reads.
  monitor cache memory and source load.
~~~

Conversely, loading 10 million products at startup can trigger expensive scans, evictions, simultaneous warmups across instances, and data going stale before being used.

**Select keys by predicted hotness and a strict budget**, then measure actual hit rates. Prewarming does not replace cache-aside, data modeling, or source capacity planning.

## 42. HTTP/CDN Caching: Representation and Permissions

When caching at a CDN/browser:

- Is the response public or private?
- Are there cookies, Authorization headers, or personalized discounts?
- Do `Cache-Control`, `ETag`, `Last-Modified`, and `Vary` accurately reflect response variants?
- Are stale-if-error/while-revalidate allowed?
- How long does invalidation take across edge locations?
- Could 404/500/redirect responses be accidentally cached?
- Does schema/key generation change on deployment?

An image with a content-addressed URL can be cached for a long time because a new image generates a new URL. An `/account/balance` endpoint must not be public-cached merely because it uses HTTP GET.

**Cache placement and access control are a single joint decision**—never pick a TTL independently of where the data lives and who is allowed to read it.

## 43. Seven-Step Process to Select Data for Caching

Seven steps:

1. **Classify:** immutable, slowly changing, volatile, transactional, or regulated?
2. **Measure reuse:** per-key QPS, unique keys, repeated reads, source cost.
3. **Define freshness:** max staleness, read-your-writes, invalidation requirements.
4. **Assess business/security risk:** does it affect payments, stock, permissions, or PII?
5. **Estimate size/cardinality/scope:** does it fit the working set and tenant isolation?
6. **Choose tier/strategy:** local, Redis/shared, CDN, projection, or no cache.
7. **Validate:** hit/miss, source load, p95/p99, evictions, correctness, outages.

An illustrative data contract template:

~~~yaml
cacheCandidate: productPublicView
sourceOfTruth: product-service/NoSQL
key: "catalog:v4:{tenantId}:{sku}:{locale}"
fields: [sku, title, description, imageUrl, catalogVersion]
freshness:
  targetSeconds: 60
  invalidation: "after confirmed publish event"
  maxStaleOnFailureSeconds: 120
security:
  scope: tenant
  pii: false
capacity:
  estimatedWorkingSetEntries: 200000
  averageEntryBytes: 1500
strategy:
  tier: distributed
  mode: cache-aside
  ttlSeconds: 60
fallback: "bounded source read"
validation:
  - "source QPS and cache hit/miss"
  - "version mismatch and stale age"
  - "eviction and stampede metrics"
~~~

This is **YAML describing a design decision**, not direct configuration for Redis or NoSQL. All numbers must be verified against real workloads.

## 44. Cache Candidate Evaluation Matrix

| Criterion | Poor fit | Good fit |
|---|---|---|
| Reuse | Key is read almost once | Same key read repeatedly |
| Source cost | Very cheap lookup | Expensive I/O, fan-out, transform |
| Stability | Value changes continuously | Changes infrequently |
| Staleness | Causes severe business errors | Tolerated within bounds |
| Size/cardinality | Large and unbounded | Small, clear working set |
| Invalidation | Unknown when changes happen | Clear version/valid events |
| Rebuildability | No durable source | Can be rebuilt |
| Security | Prone to cross-tenant leakage | Clear scope and permissions |

**Never award extra points to compensate for a security violation or broken business invariant.** Data with a very high hit rate that cannot tolerate staleness may still be excluded from generic caching paths.

| Data | Assessment |
|---|---|
| Reference dictionary | Very strong candidate |
| Public product view | Good with versioning/invalidation |
| Trending top-20 | Good if freshness/cutoff is clear |
| Inventory available-to-sell | Use only as a hint; do not decide reservations |
| Payment outcome | Fetch/reconcile from authoritative source |
| Sensitive OTP/secret | Dedicated security store |
| Arbitrary ad hoc report | Job/materialization may beat RAM cache |

## 45. Observability: Proving the Cache Actually Helps

| Group | Metric | Question |
|---|---|---|
| Adoption | Hit/miss rate per operation | Which endpoints benefit? |
| Latency | L1/L2 hit p95/p99, source miss p99 | Are hits actually fast? |
| Source | DB read QPS/CPU/IOPS/capacity | How much source load dropped? |
| Working set | Unique keys, top hot keys | Is RAM holding valuable keys? |
| Memory | Used memory, p99 entry size | Is there an OOM risk? |
| Eviction | Eviction count/rate | Are hot keys being evicted? |
| Correctness | Stale-age/version mismatch | Is the freshness budget exceeded? |
| Stampede | Concurrent fills per key | Do misses trigger bursts? |
| Invalidation | Event lag/failure/retry | How fast do updates propagate? |
| Security | Cross-tenant/key-scope failures | Is any data leaking? |
| Availability | Cache timeouts, source fallbacks | Do cache outages hurt SLOs? |
| Cost | Cache spend vs. saved source capacity | Is the investment worthwhile? |

Break metrics down by group:

~~~text
catalog-description:  hit 95%, low stale risk
category-top20:       hit 90%, accepts 60s staleness
order-detail:         hit 20%, high unique-key churn
inventory-hint:       hit 75%, checkout must revalidate
~~~

A flattering overall hit ratio can hide an ineffective or high-risk group. **Never measure only successful cache hits while excluding misses/timeouts from p99.**

## 46. Benchmarking Warm Cache, Cold Cache, and Failure Modes

To verify whether a data group is worth caching, test **both favorable and adverse states**, not just hit latency.

| Scenario | Cache state | Workload | What to observe |
|---|---|---|---|
| A | No cache | Normal traffic | Baseline latency and source capacity |
| B | Warm cache | Normal traffic | Hit ratio, saved reads, p99 |
| C | Cold cache | Normal traffic | Miss burst, warm-up |
| D | Warm cache | Peak traffic | Hot cache key, network |
| E | Simultaneous TTL expiry | Hot-key burst | Stampede |
| F | Cache unavailable | Peak traffic | Fallback/admission |
| G | Source unavailable | Warm cache | Stale-if-error policy |
| H | Frequent updates | Read-heavy | Invalidation/stale-age |
| I | Tenant/role changed | Personalized access | No data leak |
| J | Rolling deployment | Cache schema changes | Compatibility and cleanup |

Pre-selected pass/fail criteria:

- API p95/p99 continues to meet SLOs.
- Source is not overloaded beyond capacity during a cold cache.
- No cross-tenant leaks or contract-violating stale data.
- Cached stock is never used as reservation authority.
- Cache outages do not lose business writes.
- Cache and operational costs are commensurate with saved source capacity.

**Cold starts, TTL expiry, bulk invalidation, and failover can be the most important scenarios to validate a design.**

## 47. Capacity: Working Set and Headroom

Estimate:

\[
M_{\mathrm{needed}}
\approx N_{\mathrm{hot}}\cdot S_{\mathrm{entry,avg}}
+M_{\mathrm{overheads}}+M_{\mathrm{headroom}}.
\]

With 200,000 hot keys averaging 1.5 KiB per entry:

\[
M_{\mathrm{data}}\approx 300,000\ \mathrm{KiB}
\approx 293\ \mathrm{MiB}.
\]

This excludes fragmentation, metadata, replication/persistence, buffers, or unusually large entries. Measure the **size distribution**, not just the average. A cache that is too small causes constant evictions; one that is too large retains cold data and increases cost.

Size based on the **working-set reuse curve**: how much do hit ratio, p99, source reads, and cost improve per additional 1 GiB of RAM? You do not need to size the cache to match the total size of the NoSQL database.

## 48. Runbook When the Cache Slows Down the API

Suppose:

~~~text
Product GET p99:     75 ms -> 650 ms
Cache hit rate:      92% -> 40%
Evictions/minute:    100 -> 80,000
Source read QPS:     200 -> 5,000
Cache memory used:   95% of configured limit
~~~

Procedure:

1. Identify affected endpoints, tenants, and key classes.
2. Separate cache hit latency, miss path latency, and DB query latency.
3. Inspect evictions, memory pressure, and key cardinality.
4. Look for query variants or bots generating many one-off keys.
5. Check for synchronized TTL expiry/invalidation and stampedes.
6. Measure source hot partitions, read capacity, and throttling.
7. Apply bounded concurrency, single-flight, or rate limiting to curb miss bursts.
8. Never relax correctness: Payment and Inventory still confirm at the source.
9. Check stale data, tenant scope, and schema version.
10. Prewarm selectively rather than loading every key at once.
11. Monitor p99, source QPS, evictions, and stale-age after recovery.
12. Add fault tests and refine cache sizing policy post-incident.

Do not blindly raise TTLs across every data class just to rescue the hit rate: doing so can keep access permissions, prices, or sensitive data stale past their limits.

## 49. Common Misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| "Every GET should be cached" | One-off, private, staleness risks | Analyze access patterns |
| "NoSQL is fast so no cache needed" | Repeated reads still cost source work | Measure QPS, latency, cost |
| "Cache is the source of truth" | Can be lost or evicted | Keep a durable source |
| "99% hit rate means good p99" | Miss tail can still be very slow | Measure request p99 |
| "60s TTL = data at most 60s old" | Source reads themselves may be stale | Source version/freshness |
| "Shorter TTL is always better" | Stampedes and miss overhead | Balance against contract |
| "DEL cache is atomic with DB commit" | Crashes/races across two systems | Versioning/invalidation |
| "Eviction only happens on TTL expiry" | Memory policy can drop entries early | Eviction metrics |
| "Caching full document is best" | RAM, private, volatile fields | Select projections |
| "High read QPS guarantees good cache fit" | Unique-key churn | Measure reuse |
| "Rarely changing data is always safe to cache" | Revoked permissions carry high impact | Business risk analysis |
| "404 equals timeout" | Timeouts do not prove absence | Careful negative caching |
| "Shared keys across tenants" | Data leaks or mix-ups | Scope/version/authorization |
| "Good caching removes DB capacity needs" | Cold misses can surge | Fallback plan |
| "L1 auto-syncs across instances" | Each process holds its own copy | Invalidation/TTL |
| "CDN caches private responses like assets" | Cookies/auth/PII | Cache-control and auth |
| "Caching solves all hot writes" | Read cache does not fix write partitioning | Fix data model |
| "A hot Redis key scales linearly" | Node/slot bottleneck exists | L1/CDN/read spreading |
| "More RAM always boosts hits sharply" | Cold entries are not reused | Focus on working set |
| "Cache confirms the last ticket" | Stale stock can oversell | Conditional source commit |
| "Prewarm all keys" | Scans/evictions/overload | Warm the hot set |
| "A miss is an error" | TTL/eviction is normal | Proper, bounded miss path |

## 50. Exercise A — Deciding Which Data to Cache

An application has a hypothetical workload:

| Data | Reads/second | Updates/second | Payload |
|---|---:|---:|---|
| Country codes | 2,000 | Nearly 0 | 50 KiB total |
| Product details | 10,000 | 5 | 1.5 KiB/item |
| Live inventory | 5,000 | 3,000 | 100 B/item |
| Order details | 1,000 | 100 | 3 KiB/item |
| Top-20 products | 500 | Recomputed every minute | 5 KiB |
| Monthly CSV export | 1/day | Not applicable | 2 GiB |

Tasks:

1. Classify each into in-process cache, distributed cache, CDN, object storage, or no cache.
2. Distinguish between caching an **inventory display hint** and the **reserve authority** source.
3. Choose trial TTLs and invalidation conditions for each candidate.
4. Which data should use a materialized view/aggregate instead of caching raw records?
5. Why is a 2 GiB CSV unsuitable for a RAM cache serving point reads?
6. If Product has locale and currency variants, what must the cache key contain?
7. When Product is updated, how do you prevent stale read-populate races?
8. Which metrics prove both benefit and correctness?
9. If the entire cache is lost during a flash sale, what plan must the API have?
10. Which data requires encryption/tenant isolation?

## 51. Exercise B — Calculating Hits, Misses, and Cost

Assumptions:

~~~text
Logical GET rate = 8,000 req/s
Cache hit rate = 75%
Cache hit latency = 2 ms
Cache miss latency = 50 ms
One miss triggers 1 source read if there is no stampede.
~~~

Tasks:

1. Calculate hits/s.
2. Calculate misses/s and source reads/s.
3. Calculate expected latency via E[L].
4. If the hit rate rises to 90%, by how much do source reads drop?
5. Why shouldn't E[L] be used to draw conclusions about p99?
6. If 100 clients miss a hot key simultaneously, how many queries might the source actually receive?
7. How many source requests can single-flight eliminate if those 100 misses happen within one process?
8. If the source is failing, is stale-if-error appropriate for Payment outcome?
9. If evictions rise, how do hit rate and cost change?
10. Design a warm-cache and cold-cache benchmark for this endpoint.

## 52. Exercise C — Race Between Read, Write, and Invalidation

An item:

~~~text
Source version=10, cache empty.

Reader R:
  starts GET, sees version 10,
  pauses before populating cache.

Writer W:
  updates source to version 11,
  invalidates cache.

Reader R:
  resumes, puts version 10 into cache.
~~~

Tasks:

1. Draw a timeline and explain why DEL is insufficient.
2. How can generation keys or versioned cache keys prevent this race?
3. What conditions must an atomic compare-and-set check?
4. If an entry has already been DELed, what metadata prevents R from writing back v10?
5. With a 30-second TTL, how can v10 continue being read?
6. How does a client that just edited its profile get read-your-writes?
7. If R reads from a lagging replica, which version should be compared?
8. When data is deleted, how do tombstones/generations help?
9. If invalidation events are lost, what should TTL/repair and alerting look like?
10. Create a concurrent lab test to detect stale refills.

## 53. Exercise D — Safe Multi-Tenant Cache Keys

Response depends on:

~~~text
tenantId
sku
locale
currency
userMembershipTier
productCatalogVersion
~~~

Tasks:

1. Write a complete canonical key for each variant.
2. If you do not want to cache per user, how can you cache public base data and compute discounts separately?
3. Why shouldn't raw access tokens be placed in the key?
4. When membership tier changes, how does invalidation/versioning handle it?
5. Can two tenants with the same SKU share the same cached value?
6. Where must access permissions be checked even on a cache hit?
7. Can a public CDN cache responses containing personalized prices?
8. What could negative caching on non-existent IDs disclose?
9. When a user logs out, what policy must the private browser cache enforce?
10. Which tests detect cross-tenant leakage?

## 54. Self-Check Questions

1. How does a cache differ from a source of truth?
2. Why might fast NoSQL still need a cache?
3. What are the purposes of caching beyond latency?
4. Is high read QPS enough to prove a cache is worthwhile?
5. What do working set and reuse distance tell us?
6. How is read-to-update ratio useful, and why is it insufficient?
7. Why can rarely changing data still be unsafe to cache?
8. How does TTL differ from freshness/staleness budget?
9. How do hit, miss, eviction, and invalidation differ?
10. What kinds of requests can a high hit ratio conceal?
11. When is negative caching appropriate?
12. Why shouldn't a DB timeout be cached as NOT_FOUND?
13. How does an object cache differ from a query-result cache in invalidation?
14. What variables must a cache key include to prevent tenant mix-ups?
15. Why shouldn't raw PII or tokens be cached in a public namespace?
16. When is a CDN a better fit than a distributed RAM cache?
17. What are the pros and cons of in-process L1 caches?
18. Why does L1 + L2 complicate invalidation?
19. How does cache-aside behave on a miss?
20. Is write-through atomic with the NoSQL source?
21. Can write-behind lose data if the cache crashes?
22. When does a cache stampede occur?
23. How does single-flight differ from a distributed lease in scope?
24. What phenomenon does TTL jitter help prevent?
25. How can a hot Redis key become a new bottleneck?
26. How do LRU and LFU prioritize entries?
27. Is a cache miss an application error?
28. How must the fallback source handle load during a cache outage?
29. Should cached stock be used to confirm reservations?
30. How must cached permissions support revocation?
31. How can a read-populate race occur after DEL?
32. How does source version differ from a `fetchedAt` timestamp?
33. How does caching a product projection differ from caching the full document?
34. Does DynamoDB caching make conditional writes unnecessary?
35. Does a Cassandra read cache automatically satisfy the DB's consistency level?
36. What happens on cold cache when a MongoDB miss query lacks an index?
37. Why must prewarming throttle source load?
38. Why should a 2 GiB export move to artifact/object storage?
39. Which metrics demonstrate saved source capacity?
40. Which tests ensure there is no cross-tenant data leakage?

## 55. Summary: Cache the Right Data, Not Everything

Caching pays off when it stores **copies that are read repeatedly, appropriately sized or expensive to generate, backed by a clear regenerable source, and governed by acceptable freshness**. In NoSQL, caching can cut latency, reduce read QPS, absorb bursts, and save resources. Yet those benefits are not free: caches introduce state that can suffer staleness, evictions, stampedes, hot keys, outages, and authorization risks.

A selection sequence:

~~~text
1. Measure read QPS, unique keys, reuse, and source cost.
2. Define freshness, read-your-writes, and business correctness.
3. Exclude data with uncontrolled security or invariant risks.
4. Choose object, projection, aggregate, or query-result caching.
5. Pick L1, L2, CDN, or materialized view as appropriate.
6. Design keys with tenant, version, locale, and required variants.
7. Select TTL/invalidation/conditional negative caching.
8. Guard against stampedes, hot cache keys, and stale refill races.
9. Bound RAM/evictions, quotas, and fallback when cache fails.
10. Benchmark warm, cold, expiry, outages, and source updates.
11. Monitor p99, source load, stale-age, privacy, and cost.
12. Tune or remove the cache if the benefit does not justify the cost.
~~~

**Most important principle:** *Use a cache to speed up reads of suitable data; never use a potentially stale copy to replace business decisions at the authoritative source.* Choosing the right data, tier, and freshness contract lets a NoSQL system serve heavy loads while preserving correctness, security, and resilience.
