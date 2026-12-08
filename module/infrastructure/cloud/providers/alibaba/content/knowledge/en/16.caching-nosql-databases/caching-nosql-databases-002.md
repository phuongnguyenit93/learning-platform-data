# ApsaraDB for Redis, Tair, and Cache Deployment Models on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Distinguish **Redis OSS**, the legacy product name **ApsaraDB for Redis**, **Tair (Redis OSS-compatible)**, and Alibaba Cloud's two editions: **Redis Open-Source Edition** / **Tair (Enterprise Edition)**.
2. Choose between **standard (master–replica)**, **cluster/sharding**, and **read/write splitting** based on dataset size, read/write ratio, availability, latency, and budget.
3. Understand the impact of **DRAM**, **persistent memory (NVM/PMEM)**, and **ESSD/SSD** on latency, durability, and features.
4. Design caching for **Spring Boot + RDS + OSS** applications using **cache-aside**, write-through, write-behind, and read-through patterns; handle invalidation, TTL, cache stampede, penetration, avalanche, and hot keys.
5. Properly use **Redis data types**, key naming, TTL, eviction policies, memory sizing, pipelining, and atomic operations; identify big keys and multi-key limits in Redis Cluster.
6. Configure connections from **ECS/ACK/Function Compute** via VPC, whitelists, account/password, TLS, and Redis clients; avoid putting secrets in source code.
7. Explain **failover, replication lag, backup/restore, and cross-region DR**, distinguishing rebuildable cache from non-lossy business state.
8. Build a lab verifying cache hit/miss, consistency, RDS protection, throughput benchmarking, and cost estimation.

## 1. Where Caching Fits in Cloud Architecture

In the **CLOUD_PROVIDERS_ALIBABA** module, an e-commerce platform serves its frontend through ALB, runs Spring Boot APIs on ECS/ACK, stores transactional data in **ApsaraDB RDS**, and stores product images on **OSS**. A catalog query may read the same product thousands of times per minute. If every GET executes SQL against RDS, cost and latency will rise, especially during sales campaigns.

**A cache** stores computed or source-fetched data in a fast-access tier. With an effective cache, the API reads from Redis/Tair instead of querying RDS on a **cache hit**, while RDS remains the **source of truth** for orders, inventory, or transaction-critical pricing.

~~~mermaid
flowchart TB
    USER["Browser / App"] --> ALB["ALB"]
    ALB --> API1["Spring Boot API - ACK Pod A"]
    ALB --> API2["Spring Boot API - ACK Pod B"]
    API1 --> CACHE["Tair / Redis-compatible cache"]
    API2 --> CACHE
    API1 --> DB["RDS: transactional source of truth"]
    API2 --> DB
    CACHE -. "Cache miss: load from RDS" .-> DB
    API1 --> OSS["OSS: product images"]
    API2 --> OSS
~~~

**Cache hit:** the key exists and is valid → returned from Redis/Tair. **Cache miss:** the key is absent/expired/evicted → fetched from RDS, then cached when appropriate. Caching is an **acceleration layer**; it does not automatically fix SQL bugs or consistency flaws.

### 1.1. What Caching Solves and What It Does Not

| Need | How Caching Helps | Limitations |
| --- | --- | --- |
| Repeated catalog reads | Reduces SQL reads, lowers p95 latency | Data may be stale before TTL |
| Login session data | Fast session/token state lookup | Needs TTL, security, and session-loss handling |
| Rate limiting | Expiring counters, atomic increment | Distributed limiters must handle failover, clock skew, and races |
| Leaderboards | Sorted Sets support rank/score | Hot keys and large sizes/ranges require optimization |
| Short-lived job state | Stores progress/timestamps, queue metadata | Does not replace durable queues/DBs when data loss is critical |
| Inventory/checkout | Fast counter updates | **Does not replace RDS transactions/constraints** |
| Large image/video storage | Unsuitable | Use OSS + CDN; cache only URLs/metadata |
| Reducing errors when RDS is down | Cache hits can temporarily serve reads | Cache misses/writes must degrade/fail properly |

Without a cache, the system must still be **business-correct**: caching is an optimization. For state where Redis serves as the primary store, you must explicitly choose the edition, persistence, and recovery strategy; do not treat it by default as a disposable cache.

## 2. Naming: ApsaraDB for Redis and Tair

Alibaba Cloud documentation in **2026** uses the name **Tair (Redis OSS-compatible)** for the managed Redis-compatible service formerly commonly known as **ApsaraDB for Redis**. Within this service there are **two editions**—do not confuse them:

| Concept | Explanation | Key Takeaway |
| --- | --- | --- |
| **Redis OSS / Redis Open Source** | Open-source Redis engine/protocol/data | Self-managing on ECS is a different problem from a managed service |
| **ApsaraDB for Redis** | Legacy/familiar name of Alibaba Cloud's managed Redis service | Many tutorials and endpoints still use this name |
| **Tair (Redis OSS-compatible)** | Service name for managed Redis-protocol-compatible offerings | Includes **Redis Open-Source Edition** and **Tair Enterprise Edition** |
| **Redis Open-Source Edition** | Edition compatible with standard Redis, managed on Alibaba Cloud | Easy migration for existing Redis apps; still verify version/commands |
| **Tair (Enterprise Edition)** | Enhanced engine/features developed by Alibaba Cloud | DRAM, persistent memory, or ESSD/SSD; some proprietary Tair features |
| **Tair native data structures** | exString, exHash, exZset, Bloom, Vector, GIS, Doc, TS... | Not every edition/storage type/Redis client supports all of them |

**Redis protocol compatibility does not mean every Redis command/module is available**: certain dangerous admin commands are blocked, Cluster commands have cross-slot restrictions, and Tair-specific data structures require compatible commands/clients. For portable systems, prefer standard Redis data types/commands and check **command compatibility** for the exact edition/version.

### 2.1. Redis Open-Source Edition: When Is It Enough?

Suitable if:

- Caching catalogs/sessions, rate-limiting counters, or sorted-set leaderboards at moderate scale.
- The team already uses Redis protocol/Lettuce/Jedis and wants managed HA/monitoring/backups.
- Data is mostly hot in RAM, moderate in size, or uses cluster shards when scaling.
- Proprietary Tair commands or specialized storage media are unnecessary.

The biggest benefit is not just RAM speed: Alibaba Cloud manages provisioning, failover, patching/backups, and monitoring; **the application must still handle timeouts/reconnects, cache consistency, and costs**.

### 2.2. Tair Enterprise Edition: DRAM, PMEM, and ESSD/SSD

| Storage Series | Characteristics | Suitable Workloads | Trade-offs |
| --- | --- | --- | --- |
| **DRAM / memory-optimized** | Multi-threaded engine, high performance, supports extended Tair structures | High hot-key traffic, rich data operations | RAM cost; durability depends on policy |
| **Persistent memory-optimized (PMEM/NVM)** | Stores data on persistent memory, low latency, operation-level persistence | Needs Redis-compatible store with better durability than DRAM | Does not support all DRAM commands/eviction modes |
| **ESSD/SSD-based** | Data on disk with memory caching, large capacity, lower price/GB | Warm/cold KV, large datasets accessed infrequently | Lower latency/throughput than DRAM, command/feature restrictions |

According to the 2026 product overview, DRAM-based can achieve **roughly 3× throughput** compared to Redis Open-Source Edition at the same spec in vendor benchmarks; the ESSD/SSD series prioritizes capacity/price and may achieve around **60% performance** in product descriptions. These numbers are **not guarantees** for a specific application workload: load-test on your actual Region, instance class, client, and payloads.

**Persistent memory/disk series do not automatically turn every operation into a cross-key/cross-Region transaction**, nor do they replace independent backups. Review supported commands and series limits before migrating from Redis OSS to Tair Enterprise.

## 3. Deployment Architectures: Standard, Cluster, Read/Write Splitting

### 3.1. Standard Architecture: Single Shard, Master–Replica

~~~mermaid
flowchart LR
    APP["Application"] --> EP["Tair internal endpoint"]
    EP --> MASTER["Master - read/write"]
    MASTER -. "Replication" .-> REPLICA["Replica - HA standby"]
    HA["HA controller"] -. "Promote on failure" .-> REPLICA
~~~

**Standard** uses one logical shard. The master handles reads and writes; one or more replicas stand by for failover. Some cloud-native configurations support multiple replicas, but they **do not automatically serve read traffic** unless read/write splitting is enabled.

Pros: simple, most Redis multi-key/transaction operations stay on one shard, easy to debug. Cons: **master capacity/QPS** cannot scale indefinitely, and a single hot key can consume significant resources.

Workload example: a catalog API at 20,000 RPS with mostly small-key reads can start on Standard after benchmarking and scale when CPU/QPS/latency nears thresholds; **do not size instance classes solely from RPS**, as each request may emit multiple Redis commands.

### 3.2. Cluster Architecture: Partitioning Keys into Shards

~~~mermaid
flowchart TB
    APP["Spring Boot / Lettuce"]
    APP --> PROXY["Tair Proxy endpoint"]
    PROXY --> SHARD1["Shard 1: master+replica"]
    PROXY --> SHARD2["Shard 2: master+replica"]
    PROXY --> SHARD3["Shard 3: master+replica"]
    SHARD1 --> DATA1["Keys in slot group 1"]
    SHARD2 --> DATA2["Keys in slot group 2"]
    SHARD3 --> DATA3["Keys in slot group 3"]
~~~

**Cluster** partitions the keyspace across hash slots, increasing memory/QPS scalability and serving datasets larger than a single shard. Each shard has its own HA. Alibaba Cloud supports **proxy mode** or **direct connection mode** depending on instance type; some configurations only allow choosing **one mode at creation time**.

| Aspect | Proxy Mode | Direct Mode |
| --- | --- | --- |
| Client connection | Often resembles Standard: single proxy endpoint | Redis cluster-aware client tracking topology/shards |
| Key routing | Proxy handles routing | Client follows Redis Cluster protocol, MOVED/ASK |
| Code complexity | Lower | Higher; requires topology refresh |
| Network hop | Extra proxy hop | Fewer hops when connecting directly to shard |
| Enhanced features | Proxy hotkey cache, routing, some cross-slot commands | Leverages native Redis Cluster semantics |
| Multi-key/transactions | Still has same-hash-slot constraints | Related keys must share the same slot |

**Do not assume proxy mode freely supports cross-shard MSET/transactions.** For example, DEL/EXISTS may be handled cross-slot by the proxy in some versions, but transactions/Lua spanning multiple slots remain restricted. Check **command restrictions** documentation and test on a cluster lab.

### 3.3. Read/Write Splitting: Multiple Read Replicas

~~~mermaid
flowchart LR
    API["Catalog / Reporting API"] --> PROXY["RW-splitting proxy"]
    PROXY -->|Writes| M["Master"]
    M -. "Async replication" .-> R1["Read replica 1"]
    M -. "Async replication" .-> R2["Read replica 2"]
    PROXY -->|Reads| R1
    PROXY -->|Reads| R2
~~~

Read/write splitting scales read capacity for **read-heavy** traffic. The proxy routes writes to the master and reads to replicas. On cloud-native instances, this can be **enabled dynamically** on supported Standard or Cluster proxy modes, though **enabling/disabling may cause brief connection interruptions**.

**Drawback:** Replicas receive updates asynchronously, so a GET immediately after a SET can read a **stale value** if routed to an unsynced replica. Do not pick read/write splitting for **inventory, locks, idempotency records, OTP state, or flows requiring read-your-writes** merely to lower latency; classify keys/commands and use primary or DB transactions when needed.

### 3.4. Architecture Selection Matrix

| Requirement | Starting Option | Upgrade Path |
| --- | --- | --- |
| Typical cache, fits in RAM | **Standard Redis Open-Source Edition** | Resize spec, monitor QPS |
| Very read-heavy, write-light | **Standard + read/write splitting** if lag is acceptable | Add read replicas, protect hot keys |
| Dataset exceeds single-node capacity | **Cluster** | Add shards/resize based on skew |
| High RPS + many hot keys | **Tair DRAM / Cluster + proxy cache** if suitable | Benchmark latency, stale reads |
| Large KV, price/GB matters | **Tair ESSD/SSD** | Select disk tier, benchmark I/O |
| Needs better persistence than RAM | **Tair PMEM** or durable datastore | Review failure model, data recovery |
| Multi-AZ API, rebuildable cache | **Multi-zone HA** | Cross-Region DR if needed |
| Strict transactional accuracy | **RDS primary, constraints/transactions** | Cache is only an acceleration copy |

### 3.5. Cloud-Native vs. Classic Is an Orthogonal Dimension

The terms **cloud-native** and **classic** describe the instance deployment mode, **distinct from Standard/Cluster**. A Standard instance can still be cloud-native; a Cluster instance may have a different backend/proxy architecture. Some features are only available in **cloud-native**, while older classic offerings have been discontinued for certain specs.

Do not assume you can toggle proxy↔direct connection on an existing instance. Cloud-native cluster documentation notes cases where switching connection modes requires **restoring a backup to a new instance**, updating clients, and performing a controlled cutover. Verify the exact instance type/version/Region before planning.

## 4. Redis Data Types and Lifecycle-Aware Key Design

Redis/Tair supports core data types including **String, Hash, List, Set, Sorted Set (ZSET), Stream**, along with Pub/Sub, atomic commands, and scripting within the supported edition/version scope. Choosing the right data type reduces network transfer and avoids fetching a huge JSON string just to update a small field.

### 4.1. Domain Mapping Table

| Data Type | Example Key / Command | Scenario | Notes |
| --- | --- | --- | --- |
| **String** | `product:123:detail` → GET/SET | Product JSON, tokens, counters | Avoid oversized JSON; set TTL |
| **Hash** | `cart:42` → HSET/HGET | Shopping cart field set | Bound field count; avoid big hashes |
| **List** | `recent:42` → LPUSH/LRANGE | Size-bounded recent history | Trim items with LTRIM |
| **Set** | `active-users` → SADD/SISMEMBER | Deduplicated element sets | Do not let sets grow unbounded |
| **Sorted Set** | `leaderboard:day` → ZADD/ZREVRANGE | Score-based leaderboards | Hot keys, cardinality |
| **Stream** | `events:orders` → XADD/XREADGROUP | Moderately sized event log/consumer groups | Needs retention, ACK, pending recovery |
| **Pub/Sub** | PUBLISH/SUBSCRIBE | Best-effort realtime notifications | Not a durable queue if subscribers disconnect |
| **Tair ex data types** | Tair hash/search/vector per series | Bloom, geo, search, vector | Edition/command limits; not automatically compatible with all Redis OSS |

### 4.2. Key Naming Conventions

Standardize on:

~~~text
<env>:<app>:<entity>:<id>:<version>

prod:shop:product:123:v1
prod:shop:price:123:v2
prod:shop:cart:customer-98
prod:shop:catalog:category-42:v3
staging:shop:product:123:v1
~~~

**Key prefixes** aid auditing, scoped deletion, and logical environment separation, but **they are not a security boundary**. Do not share one instance for prod/dev if cache loss, eviction errors, unauthorized access, or shared quotas pose risks; prefer separate instances when needed.

Keep keys reasonably short and avoid putting **emails, tokens, card numbers, or PII** into key names. Keys appear in monitoring, logs, and key analysis, so names must minimize sensitive exposure. For multi-tenancy, always verify authorization in the application; a tenant prefix does not enforce access control.

### 4.3. TTL: Time-to-Live Mechanism

~~~redis
# Examples in redis-cli on an authorized LAB instance.
SET lab:product:123 "{\"name\":\"Áo\",\"price\":250000}" EX 300
GET lab:product:123
TTL lab:product:123

# NX: create only if key does not exist, 30-second TTL.
SET lab:lock:import-job:42 "owner-token" NX PX 30000

# Atomic counter increment:
INCR lab:requests:minute:20261129T1030
EXPIRE lab:requests:minute:20261129T1030 120
~~~

Typical **`TTL`** return values:

- Non-negative integer: remaining seconds.
- **-1:** key exists but has no expiration.
- **-2:** key does not exist.

Note that **`INCR` followed by `EXPIRE`** consists of **two separate commands**: if the client crashes after `INCR`, the key may never receive a TTL. For serious counters/rate limits, use a **Lua script**, a same-slot transaction, or a command with atomic semantics combining the update and expiry.

### 4.4. TTL Does Not Guarantee a Key Will Survive Until Expiration

A key with a 300-second TTL can:

1. Expire after 300 seconds and be reclaimed via passive/active expiration.
2. Be **evicted early** when memory is full if the policy allows.
3. Be manually deleted or invalidated when source data changes.
4. Be lost in a severe outage depending on persistence/replication policies.
5. Be overwritten by a new SET, which may alter the TTL per command semantics.

**TTL = maximum staleness allowed by application policy, not a retention SLA.** Applications must handle cache misses and fallbacks.

### 4.5. Choose TTL per Data Type, Not One Value for Everything

| Data | Reference TTL for Design | Condition |
| --- | --- | --- |
| Rarely changing catalog | 5–30 minutes | Event invalidation on update |
| Product price | 15–60 seconds or versioned key | Never charge using stale cached price |
| Session/token state | Matches actual session/token expiry | Security/logout/revocation |
| Rate-limit window | Matches window duration | Atomic update + TTL |
| Daily leaderboard | End of day + buffer retention | Do not delete before finalizing stats |
| Inventory snapshot | Very short TTL if display-only | Checkout always verifies RDS/transaction |
| Negative cache (not found) | 5–30 seconds | Avoid caching NOT_FOUND too long for newly created objects |

These TTLs are **illustrative only**; measure freshness needs, update frequency, hit ratio, and staleness impact. Identical absolute deadlines across many keys trigger **cache avalanches** when expiring simultaneously; add **jitter** within a safe range.

### 4.6. Key Hash Tags and Cluster Constraints

Redis Cluster uses **16,384 hash slots**. Keys participating in a multi-key operation within a transaction/Lua script normally must map to the **same slot**. You can use **hash tags** inside curly braces:

~~~redis
# Keys sharing the hash tag {cart:42} hash to the same slot.
HSET shop:{cart:42}:items sku-1 2
HSET shop:{cart:42}:meta updatedAt 2026-11-29

# Transaction only on same-slot keys (if commands are supported):
MULTI
HGETALL shop:{cart:42}:items
HGETALL shop:{cart:42}:meta
EXEC
~~~

Do not group all orders under **`{all-orders}`** because that forces all data onto **one shard** and defeats scale-out. Hash tags should track small business aggregates like `cartId` or well-distributed `tenantId`. Proxy mode has exceptions for certain commands; do not rely on them for cross-slot transactions without documented guarantees.

## 5. Cache Patterns Deployed with RDS

### 5.1. Cache-Aside (Lazy Loading): Common Default Choice

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot
    participant C as Redis/Tair
    participant D as RDS
    U->>A: GET /products/123
    A->>C: GET product:123
    alt Cache hit
      C-->>A: Cached product
    else Cache miss
      C-->>A: nil
      A->>D: SELECT product 123
      D-->>A: Product row
      A->>C: SET product:123 with TTL
    end
    A-->>U: Product response
~~~

**Read path:** Application checks the cache first. On miss, it reads RDS and populates value/TTL. RDS is the source of truth; Redis/Tair only accelerates reads. Pros: easy to implement, well suited for catalogs, product details, configs, and read-mostly APIs.

**Cons:** First request is slower, concurrent misses can race; cache can go stale after RDS updates. Design invalidation explicitly rather than setting a TTL and forgetting it.

### 5.2. On Write: Update DB Then Invalidate Cache

A practical pattern:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot
    participant D as RDS
    participant C as Redis/Tair
    U->>A: PUT /products/123 price=200000
    A->>D: BEGIN; UPDATE; COMMIT
    D-->>A: Committed
    A->>C: DEL product:123
    A-->>U: Success
    Note over A,C: Next GET misses and loads new price from RDS
~~~

**Deleting cache after DB commit** reduces the risk of caching uncommitted values. However, this is **not a distributed atomic transaction**: if the app crashes after commit but before DEL, stale cache persists until TTL. You need:

- Reasonable TTLs to bound the stale window.
- Bounded, idempotent invalidation retries.
- **Outbox/events** when higher delivery reliability is required for post-commit invalidation.
- For critical data, direct RDS reads or version checks.

**Special race condition:** Request A misses and reads the old price from DB, Request B updates DB and DELs cache, then A finally SETs the old price back. Now the TTL is fresh and the cache is stale. Mitigations include versioned keys, version-based compare-and-set, read-repair, post-commit event publishing, and version-checked cache fills; when strict consistency is required, do not rely on cache for final decisions.

### 5.3. Write-Through, Write-Behind, and Read-Through

| Pattern | On Read | On Write | Pros | Hard Parts |
| --- | --- | --- | --- | --- |
| **Cache-aside** | App GETs cache, miss→DB | App updates DB then invalidates | Simple, full logic control | Cache stampede, stale races |
| **Read-through** | Cache/loader fetches DB on miss | Often separate app/DB | Cleaner app code | Requires supporting library/service loader |
| **Write-through** | Reads cache | Writes through cache layer and updates DB synchronously per design | Easier two-tier synchronization | Write latency, failure modes, and transactions |
| **Write-behind/write-back** | Reads cache | Writes cache first, flushes to DB asynchronously | High write throughput | Data loss risk, ordering, retries, consistency |
| **Cache-only** | Reads/writes Redis | No other DB | Simple for ephemeral data | Persistence/HA becomes critical if non-rebuildable |

**Calling Redis `SET` and assuming something automatically writes to RDS** is not write-through: you must build/configure a worker, queue, or data access layer to perform that write. For orders and payments, **write-behind without durable logs/transactions** is highly risky; RDS + outbox/queue is usually safer.

### 5.4. L1 Local Cache and L2 Redis/Tair

~~~mermaid
flowchart LR
    A1["Pod A: Caffeine L1"] --> L2["Tair L2"]
    A2["Pod B: Caffeine L1"] --> L2
    L2 --> RDS["RDS"]
    EVENTS["Change event / invalidation"] -.-> A1
    EVENTS -.-> A2
~~~

Two cache tiers can lower network latency and Tair load, but add **sources of staleness**. Distinguish:

- **L1 local:** fastest, but differs across Pods and is lost on Pod restart.
- **L2 distributed Tair:** shared across Pods, yet still subject to TTL/eviction/failover.
- **RDS:** canonical source with transactions and backups.

On data updates, deleting L2 **does not automatically clear** every L1 without an event/invalidation channel. Pub/Sub is best-effort only; if an offline Pod misses a message, TTL/version checks must ensure eventual refresh.

### 5.5. Classic Cache Failure Scenarios

| Scenario | Description | Mitigation |
| --- | --- | --- |
| **Cache penetration** | Many requests ask for nonexistent IDs, always missing and hitting DB | Short negative caching TTL, input validation, Bloom filter where suitable |
| **Cache breakdown / stampede** | A hot key expires, thousands of requests hit DB concurrently | Singleflight/key lock, stale-while-revalidate, prewarm |
| **Cache avalanche** | Massive simultaneous key expirations or cache outage | TTL jitter, staggered refresh, degrade/rate limit |
| **Hot key** | One key absorbs very high QPS, overloading one shard/proxy | Hotkey analysis, proxy hotkey cache, replica reads, app L1 |
| **Big key** | A String/Hash/Set is excessively large | Split keys, bounded collections, UNLINK, OSS |
| **Cache pollution** | Cache fills with rarely used items, evicting hot items | Appropriate TTL/filters/eviction, admission policies |
| **Cache inconsistency** | DB updated while cache returns stale version | Invalidation, versioning, TTL, and read repair |
| **Cache stampede on startup** | All app Pods warm up simultaneously | Throttle prewarm, concurrency limits, batching, and jitter |

### 5.6. Singleflight and Stale-While-Revalidate

Example when best-selling **`product:123`** drops out of cache:

~~~text
Unprotected:
  2,000 requests/sec → 2,000 SQL queries to RDS

With per-key singleflight/lock:
  First request acquires refresh right → 1 SQL query
  Remaining requests wait briefly or use stale snapshot
  After refresh: all read fresh cache
~~~

A Redis lock to curb redundant refreshes can use:

~~~redis
SET lock:product:123 "unique-owner-token" NX PX 3000
~~~

**When releasing the lock**, never do a blind `DEL` because the lock's TTL might have expired and been acquired by another request. You must **check the owner token and delete atomically** using Lua or a version-supported atomic primitive. **A cache refresh lock is not a distributed transaction protecting money/inventory.**

In scenarios allowing bounded staleness:

- Cached values carry a **soft TTL** (should refresh) and a **hard TTL** (must not serve afterward).
- Once past soft TTL but before hard TTL, the API returns the old marked data while a background worker refreshes it.
- If price/inventory affects transactions, checkout endpoints read/validate RDS rather than relying on stale catalog cache.

### 5.7. Negative Caching and Bloom Filters

When requests repeatedly ask for nonexistent **`/products/999999999`**:

1. Validate input/schema/authorization first.
2. Cache a short **`NOT_FOUND`** marker, distinct from null caused by Redis failure.
3. For very large ID sets, consider a **Bloom filter** to probabilistically reject nonexistent requests; Bloom filters can have **false positives**, but if updated properly should not produce false negatives for added items.
4. When a new product is created, handle invalidation of negative caches/Bloom updates.

Never rely solely on a Bloom filter to decide "this user lacks permission to view the order," because false positives and out-of-sync data can cause business/security failures. Authorization must rely on authoritative sources.

## 6. RAM Sizing, Eviction Policies, and Memory Pressure

### 6.1. Instance Capacity Does Not Equal Total Key Payloads

In Redis/Tair, memory holds more than value strings:

- Key names, value encodings, Redis object headers, internal hash tables, and allocator overhead.
- TTL metadata, data structures, module-specific state.
- Network connections, buffers, replication/AOF/background tasks, and proxy overhead depending on architecture.
- Memory fragmentation, internal caches, and temporary allocations.
- Unreclaimed expired keys and non-cache data if sharing an instance.

For example, **10 million products × 300 bytes JSON** has roughly **3 GB decimal** payload; actual memory can be substantially higher due to key names, object overhead, allocator, TTL, and fragmentation. When average key sizes are very small, overhead **takes a large share**.

**Do not choose a 3 GB instance just because JSON payloads sum to 3 GB.** Benchmark a sample dataset, measure **`used_memory`, `used_memory_rss`, fragmentation, QPS, network bandwidth, hit rate**, and headroom. For Cluster, inspect **each shard**, not only total cluster GB.

### 6.2. Difference Between TTL Expiry and Eviction

- **Expiry:** Keys expire based on the deadline set via SET EX/PX/EXPIRE; enforced via access checks and background cleanup.
- **Eviction:** When memory is full, the engine selects keys for early removal according to **`maxmemory-policy`**, even if their TTL has not expired.

For instance, **`volatile-lru`** can evict a product with 10 minutes of TTL left if memory hits the limit. If a key **has no TTL**, `volatile-lru` will never select it as an eviction candidate; once no eligible keys remain, writes may fail with out-of-memory errors.

### 6.3. Eviction Policies Table

| Policy | Eligible Key Set | Suitable When |
| --- | --- | --- |
| **`volatile-lru`** | Keys with TTL, least recently used | Mixed cache using TTLs broadly |
| **`volatile-lfu`** | Keys with TTL, lowest access frequency | Workloads with repeatedly accessed keys |
| **`volatile-ttl`** | Keys with TTL expiring soonest | App actively differentiates importance via TTL |
| **`volatile-random`** | Random keys with TTL | Relatively uniform access distribution |
| **`allkeys-lru`** | Any key, by recency | Pure cache with many keys lacking TTL |
| **`allkeys-lfu`** | Any key, by frequency | Stable Pareto/hotset |
| **`allkeys-random`** | Any key, randomly | Data items have similar value |
| **`noeviction`** | Evicts nothing to make room | State needing write failures surfaced rather than silent loss |

According to Tair **2026** documentation, the default for **Redis Open-Source Edition and Tair DRAM-based** is **`volatile-lru`**; **Tair persistent memory** defaults to **`noeviction`**; **ESSD/SSD-based series do not support key eviction** per the product matrix. Therefore **do not copy** `allkeys-lru` configs across all storage series.

In practice, Redis LRU/LFU uses **approximated/sampling** algorithms rather than an exact global scan. Choosing a policy is a business decision:

- **Pure rebuildable cache:** `allkeys-lru` or `allkeys-lfu` is usually acceptable.
- **Sessions/state needing TTL:** `volatile-*` if early state loss risk is understood.
- **Unrecoverable state:** do not rely on RAM cache with eviction; use durable datastores and backups.
- **Mixed cache + critical keys:** avoid placing them on the same instance, because an instance-wide eviction policy cannot make nuanced business distinctions.

### 6.4. Memory Inspection Commands in LAB

~~~redis
INFO memory
INFO stats
INFO keyspace
MEMORY STATS
TTL lab:product:123
TYPE lab:product:123
STRLEN lab:product:123
HLEN lab:cart:42
ZCARD lab:leaderboard:daily
~~~

Output depends on edition/proxy-mode supported commands. **Never run `KEYS *` in production**, as scanning the entire keyspace blocks or degrades latency. For bounded scanning use **`SCAN`** with an appropriate `COUNT`, pagination, and backoff; `SCAN` does not provide a consistent snapshot while keys change.

**`MEMORY USAGE`** can be expensive on huge/complex keys; run it only on already-identified specific keys while checking product limits and timing. Use **CloudDBA Top Key Statistics / Offline Key Analysis** for routine investigation instead of running full scans during peak hours.

### 6.5. Big Keys and Hot Keys: Two Different Problems

A **big key** consumes lots of memory or contains huge numbers of fields/elements (e.g., a hash with 5 million fields). A **hot key** receives excessive access frequency. A small key can be hot; a rarely accessed big key may only cause blocking when read or deleted.

| Type | Symptoms | Mitigation |
| --- | --- | --- |
| **Big String/JSON** | Multi-MB responses, high network/latency | Split fields, compress sensibly, store large payloads in OSS |
| **Big Hash/Set/ZSET** | Huge HLEN/SCARD/ZCARD | Shard by user/time/category, bounded collections |
| **Hot product key** | Single key QPS in thousands, 1 shard CPU high | L1 cache, proxy hotkey cache, read-replica scaling |
| **Skewed cluster shard** | One shard full on RAM while others have headroom | Fix hash tags/key distribution, reshard |
| **Deleting big keys** | DEL is slow, latency spikes | `UNLINK` if supported, split data before cleanup |

The **5,000 QPS hotkey threshold** appears in 2026 Top Key Statistics on compatible versions; this is a **tool criterion**, not a guarantee that 4,000 QPS is always safe. Depending on payload, command, CPU, and bandwidth, issues can arise at much lower rates.

### 6.6. One Shard Fills Up Before the Cluster Does

~~~text
Total cluster memory: 64 GB, 4 shards × 16 GB
Shard A: 15.8 GB (nearly full)
Shard B:  4.0 GB
Shard C:  5.0 GB
Shard D:  4.5 GB

Total used = 29.3 GB / 64 GB ~ 46%
Yet Shard A can already begin eviction/write OOM.
~~~

If fixed hash tags or a single tenant holds massive keys, increasing total memory without fixing skew may fail. Monitor **per-shard memory, CPU, QPS, key count, and traffic**, analyze key distribution, and then reshard/resize. In direct mode, clients must handle `MOVED`/`ASK` and refresh topology during resharding.

## 7. High Availability, Replication, and Consistency Limits

### 7.1. Standard HA and Cluster HA

Managed Tair/Redis Open-Source Edition supports **master-replica failover** depending on architecture/instance type. An HA controller monitors master health; upon failure, it can promote a replica to master and update routing/proxy so applications reconnect.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant EP as Tair endpoint / Proxy
    participant P as Old Master
    participant S as Replica
    participant HA as HA system
    A->>EP: GET product:123
    EP->>P: Route request
    P-->>EP: Value
    Note over P: Node failure
    HA->>S: Promote replica to master
    HA-->>EP: Update routing
    Note over A: Existing sockets may disconnect/time out
    A->>EP: Reconnect + retry GET
    EP->>S: Route to new master
    S-->>A: Value or cache miss depending on replication state
~~~

Per architecture docs, certain standard/cluster HA switchovers are described as **completing within roughly 30 seconds**. That is a **documentation benchmark**, not an application SLA or a guarantee every failover takes exactly 30 seconds. Client reconnects, DNS/proxy routing, retries, pending commands, and downstream effects can prolong API-visible disruption.

### 7.2. Primary–Replica Replication Can Lag

Replication is typically **asynchronous** in Redis Open-Source Edition; updates may not reach the replica before the master fails. Some Tair DRAM configurations support **semi-synchronous replication**, but **do not assume every edition/storage/Region achieves RPO=0**. Check durability/recovery docs for the exact series.

Example:

~~~text
12:00:00  App SET session:42 = active, primary ACK
12:00:01  Primary fails before update reaches replica
12:00:15  Replica is promoted
12:00:16  GET session:42 → cache miss
~~~

If sessions reside solely in Redis with no DB recovery, users may be logged out. If the key is a **product cache** backed by RDS, the app reloads and continues. **Classify keys by acceptable data loss** before picking HA/persistence.

### 7.3. Single-Zone vs. Multi-Zone HA

| Topology | Master | Replica | Better Protects Against |
| --- | --- | --- | --- |
| **Single-zone HA** | AZ A | AZ A | Host/node failure |
| **Multi-zone HA** | AZ A | AZ B same Region | Host and single-AZ failure |
| **Multi-region DR** | Region A | Region B | Region outage via separate DR mechanisms |

Placing the cache in **multi-zone** improves availability, yet if only one ACK node runs in AZ A, the API still has a single point of failure. HA must span **ALB, ECS/ACK, RDS, OSS, Redis/Tair, and network**.

Tair DR documentation notes **automatic backups are normally stored in the same Region**, so backups in Region A do not ensure availability if all of Region A becomes unreachable. Cross-region needs require Global Distributed Cache, DTS, or supported DR designs with tested **cutover/failback**.

### 7.4. Cross-Region Global Distributed Cache and DTS

Alibaba Cloud Tair's **Global Distributed Cache (GDC)** for certain multi-region setups uses child instances synced over dedicated channels; depending on product/topology, it can support geo/load-distribution scenarios. **Data Transmission Service (DTS)** is another option to sync/migrate data per current features/limits.

Do not view **cross-region sync** as strongly consistent multi-Region transactions. If both Region A and B accept writes, define **conflict resolution, lag, routing, failover policy, and split-brain fencing** per product. Never point two Redis caches to accept independent writes to the same key assuming automatic merge.

### 7.5. Defining RTO and RPO for Caching

- **RTO:** Maximum acceptable time for the cache or full API to return to service.
- **RPO:** Maximum acceptable recent data loss window during a node/Region failure.

For a **pure cache**, an RPO near "lose all cache" may be acceptable if safe rebuilding from RDS won't overload the DB. For **sessions, queues, token state, counters, and locks**, losing or duplicating data has different impacts. Document targets per keyspace rather than applying one RPO across all keys.

### 7.6. Failover Leaves In-Flight Commands Ambiguous

When an app sends **`INCR`** and the connection resets before receiving a reply, the command **might have executed** on the old master or might not have. Blindly retrying `INCR` can double-count. For cache **`SET`** overwriting the same value, retrying may be fine; for token consumption/quotas/payment state, use idempotency tokens, unique operation IDs, or RDS transactions.

**Retry classification:**

| Command/Task | Retry After Connection Failure? | Reason |
| --- | --- | --- |
| GET | Usually yes, with deadline/backoff | Idempotent read, stale/miss acceptable |
| SET same key, value, TTL | Yes if business allows | Nearly idempotent, TTL refreshed |
| DEL pure cache key | Usually yes, if scoped properly | Idempotent invalidation |
| INCR/LPUSH/XADD | Do not blindly retry | Can cause double increments/duplicate events |
| Distributed lock acquire | Must use owner token and deadline | Retries can alter ownership assumptions |
| Multi-key transactions | Check outcome/constraints | Cross-slot/failover and partial logic risks |

In product design, prefer **idempotency in RDS/queues** whenever side effects truly matter. Use Redis/Tair to accelerate or assist coordination within its boundaries.

## 8. Persistence, Backups, and Data Recovery

### 8.1. Differences Between RDB, AOF, and Tair-Binlog

| Mechanism | Write Method | What You Get | Does Not Replace |
| --- | --- | --- | --- |
| **RDB snapshot** | Periodic point-in-time snapshot | Point-in-time recovery image, downloadable/restorable | Writes after the snapshot |
| **AOF (Append Only File)** | Logs mutating commands, fsynced by policy | Closer recovery to failure time | Zero data loss on severe crashes |
| **Tair-Binlog** | Tair DRAM enhanced incremental archive with timestamps | PITR on certain enterprise instances | Not applicable to all editions |
| **PMEM command-level persistence** | Durable writes via persistent memory | Reduces data loss on RAM/host power loss | Whole-Region DR and business backup/consistency |
| **Replica HA** | Master→replica sync | Fast service recovery on node failure | Recovering accidentally deleted data |

According to Tair Backup Overview 2026, **automatic RDB backup defaults to once daily** and **AOF defaults to `everysec`** on supported instances. Disabling AOF means writes after the last backup may be unrecoverable in extreme failures. **Tair-Binlog/PITR** is documented for **Tair Enterprise DRAM-based** under feature conditions; do not expect it in Redis Open-Source Edition simply because both speak the Redis protocol.

### 8.2. Do Not Treat a Replica as a Historical Backup

If an application runs:

~~~redis
DEL lab:critical:session:42
~~~

that valid delete can replicate to the standby. Recovering prior to accidental deletion requires **backups/snapshots/PITR** within retention, not promoting a replica hoping the key returns.

Safe steps:

1. Detect the mistake and stop the erroneous deletion job.
2. Identify the incident timestamp and affected keyspace/keys.
3. Check backup retention/PITR support.
4. Restore to a **new instance** or supported restore workflow; verify before cutover.
5. Recover only needed keys to avoid overwriting subsequent valid changes.
6. Test connectivity, TTLs, serializers, accounts/ACLs, scripts, and application behavior.

### 8.3. Backup Retention and Cost

Automatic backups have retention/limits by instance type. 2026 documentation notes some automatic RDB backups are retained for **7 days** by default; check retention editability on the actual instance. Manual backup limits and deletion/retention behavior also differ between classic and cloud-native.

**Do not rely on same-Region default backups to promise Region-wide DR.** If the cache holds non-rebuildable business state, design appropriate storage/persistence/DR and test full recovery.

### 8.4. Anti-Avalanche Procedure After Cache Loss

When a cluster/cache reboots or restores, many keys may be gone, putting heavy pressure on RDS. Runbook:

1. Enable API **rate limiting**.
2. Cap concurrent cache misses hitting RDS (singleflight/semaphore).
3. Selectively prewarm **hot keys**, avoiding full RDS scans via thousands of workers.
4. Use TTL jitter to prevent synchronized expirations.
5. Allow serving stale data on non-critical read endpoints (if pre-designed).
6. Monitor RDS CPU/connections, cache hit ratio, and request error rates.
7. Pause prewarming if it pressures the database; ramp traffic only once cache stabilizes.

## 9. Provisioning Instances and Connecting Securely from ECS/ACK

### 9.1. Resource Selection Flow

In **Tair (Redis OSS-compatible) Console → Instances → Create Instance** (menu names may vary):

1. Select a **Region** close to API services and RDS. Same Region typically lowers latency and network fees compared to cross-Region cache reads.
2. Select edition: Redis Open-Source Edition or Tair Enterprise.
3. Select storage series if Enterprise: DRAM, persistent memory, or ESSD/SSD per requirements.
4. Select architecture: **Standard**, **Cluster**, or **Read/write splitting** based on read/write ratio.
5. Choose **cloud-native** deployment when needed features apply; confirm proxy/direct mode choice at creation time.
6. Choose **multi-zone** if AZ fault tolerance is required; verify Region/AZ support.
7. Choose instance memory, shard count, replicas/read replicas, and bandwidth/QPS limits.
8. Choose **VPC + vSwitch**, private endpoint, instance account/password/TLS.
9. Attach resource group/tags, backup policy, monitoring, and budgets.
10. Review pricing and policies; create only in **authorized environments**.

**Never open a public endpoint** just to run `redis-cli` conveniently from a laptop. Use authorized jump hosts/Bastionhost/VPN for developer access instead of exposing Redis to the Internet.

### 9.2. VPC Endpoint, Whitelist, and Account Authentication

Typical connection path:

~~~mermaid
flowchart LR
    APP["ECS / ACK Pod in VPC"] --> SG["Security group / network policy"]
    SG --> VPC["VPC private path"]
    VPC --> EP["Tair internal endpoint :6379"]
    EP --> ACL["Instance IP whitelist + account auth"]
    ACL --> NODE["Redis/Tair master or proxy"]
~~~

Before connecting:

- Verify **ECS/ACK VPC** and Tair instance match or have valid routing (CEN/VPN per product conditions).
- Identify actual **source IPs** of ECS/Pod/NAT to avoid whitelisting the wrong CIDR.
- Configure **Tair IP whitelist** with exact IPs/CIDRs or supported security groups.
- Use scoped usernames/passwords, not an admin account shared across all microservices.
- Check port/TLS and DNS resolution in the runtime environment.

**Important security detail:** Tair 2026 documentation notes that when **password-free access in VPC** is enabled, certain modes let clients inside the same VPC connect even without matching the whitelist unless **`#no_loose_check-whitelist-always`** is configured. Thus, **never treat VPC password-free as risk-free**; verify effective access controls. For multi-app/multi-team production, prefer passwords/ACLs and strict whitelists.

### 9.3. Three Authentication Methods

| Method | Best For | Notes |
| --- | --- | --- |
| **Password-only** | Simple Redis client compatibility | Single shared password makes role separation/auditing hard |
| **Username + password** | **Recommended for production** if version supports it | Role-based accounts and permissions |
| **Password-free VPC** | Strictly controlled environments only | Can bypass whitelist depending on mode; lateral movement risk |

Apply least privilege when provisioning accounts: APIs only get GET/SET on needed caches, reporting gets read-only, and avoid granting EVAL/CONFIG/FLUSHALL unless required. Managed Tair enforces **command restrictions**; check the supported list for your edition/engine version.

### 9.4. TLS Encryption in Transit

Alibaba Cloud supports **TLS encrypted connections** on compatible Tair/Redis configurations. When enabling TLS:

1. Enable **TLS** in the console for the supported instance type/Region.
2. Download the CA certificate from the console and store it securely in certificate management.
3. Configure Lettuce/Jedis for TLS with **certificate/hostname verification**.
4. Track certificate rotation/renewal and maintenance policies.
5. Test connectivity/throughput; TLS introduces CPU/network overhead.

Never configure "trust all certificates" or disable hostname verification upon hitting `SSLHandshakeException`; fix the CA chain/TLS endpoint properly. Private VPC alone **does not guarantee** traffic is encrypted end-to-end.

### 9.5. Connecting with redis-cli in LAB

~~~bash
# Example endpoint; replace with the actual console endpoint.
REDIS_HOST="r-example.redis.rds.aliyuncs.com"

# Test TCP connectivity without password.
nc -vz "$REDIS_HOST" 6379

# After loading REDISCLI_AUTH in a secure terminal session:
redis-cli -h "$REDIS_HOST" -p 6379 --user shop_cache PING

# When TLS is enabled, add --tls and CA path from the console:
redis-cli --tls --cacert ./Tair-CA-Chain.pem \
  -h "$REDIS_HOST" -p 6379 --user shop_cache PING
~~~

**`REDISCLI_AUTH`** must be injected from a secret manager or secure terminal session—never put literal passwords in examples. Commands like `redis-cli -a password` or password-embedded URLs leak via process lists and shell history. CA filenames shown are illustrative; use the exact name from the console.

Connections can still fail after a successful TCP check due to wrong **ACL username/password, TLS mode, instance whitelist, or Redis Cluster client mode**. Distinguish network failure, auth failure, and restricted commands.

### 9.6. How ACK Pods Access Tair

In ACK, Pods may use **Terway** (Pod ENI/private IP) or **Flannel** (different network topology). Depending on CNI/NAT, Tair sees **Pod IPs, node IPs, or SNAT source IPs**. Never blindly whitelist `10.0.0.0/8` just because you are unsure of the source.

Best practices:

- Verify actual egress IPs via network diagnostics and Tair connection monitoring.
- Inject Redis credentials using Kubernetes Secrets or an integrated secret manager; never hardcode in ConfigMaps/Git.
- Restrict Pod egress with NetworkPolicy/SG where CNI supports it.
- Size DNS/network timeouts and connection pools against Pod replicas and instance connection quotas.
- Enforce namespace/service-account RBAC; never give apps Kubernetes admin credentials.

## 10. Spring Boot + Spring Data Redis: Cache-Aside Configuration Example

### 10.1. Dependencies and Application Configuration

With **Spring Boot 3.x**, commonly add **`spring-boot-starter-data-redis`** (Lettuce by default) and **`spring-boot-starter-cache`** if using Spring Cache annotations. Ensure the Redis driver supports TLS, ACLs, and **direct cluster mode** if chosen.

~~~xml
<!-- pom.xml snippet; versions managed by Spring Boot dependency management. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-cache</artifactId>
  </dependency>
</dependencies>
~~~

~~~yaml
# Illustrative application.yml for Standard/Proxy endpoints.
# Supply password via SPRING_DATA_REDIS_PASSWORD or Secret Manager;
# do not commit passwords to the repository.
spring:
  data:
    redis:
      host: r-example.redis.rds.aliyuncs.com
      port: 6379
      username: shop_cache
      timeout: 2s
      connect-timeout: 1s
      lettuce:
        pool:
          enabled: true
          max-active: 32
          max-idle: 8
          min-idle: 2
          max-wait: 200ms
  cache:
    type: redis
~~~

**Pool settings are lab examples only.** Potential total connections = replicas × `max-active` + other clients. With 30 ACK Pods × 32 = **960 connections** from the API alone; compare against the instance/proxy connection quota. Lettuce multiplexes over a shared connection by design; pooling only benefits certain operations/drivers and does not always require large pools.

When enabling TLS, also configure **`spring.data.redis.ssl.enabled`** per your Spring Boot version along with the truststore/CA; do not just switch to `rediss://` and skip certificate verification. For direct cluster mode, configure **`spring.data.redis.cluster.nodes`** with seed nodes and cluster-aware Lettuce; do not treat a direct cluster endpoint as a single-node host ignoring MOVED/ASK.

### 10.2. CacheManager and Per-Cache TTL Configuration

~~~java
// Illustrative Spring Boot 3.x Java snippet; verify serializer against real DTOs.
@Configuration
@EnableCaching
public class RedisCacheConfigurationClass {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration common =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(5));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(common)
            .withInitialCacheConfigurations(Map.of(
                "products", common.entryTtl(Duration.ofMinutes(10)),
                "prices", common.entryTtl(Duration.ofSeconds(30))))
            .build();
    }
}
~~~

Real source code needs the corresponding imports/classes. Spring Cache's **default serializer** may be unsuitable for cross-service reading or arbitrary class loading. Choose a **JSON serializer with an allowlisted set of types** and clear schema/versioning; avoid Java native deserialization of untrusted cache data.

### 10.3. Reading Products with @Cacheable

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId",
               unless = "#result == null")
    public ProductDto findProduct(Long productId) {
        return repository.findById(productId)
            .map(ProductDto::fromEntity)
            .orElse(null);
    }
}
~~~

Here Spring Cache checks Redis key **`products::<productId>`** per the default prefix; on miss it calls the repository and caches the result. **Self-invocation** (calling another method within the same class bypasses the Spring proxy) skips annotations, so test properly via beans/services.

**Reading prices/checkout:** If the business requires exact pricing at payment time, **never rely solely on `ProductDto` from `@Cacheable`**. Checkout flows must verify prices/stock and update RDS within a transaction protected by appropriate constraints/locking.

### 10.4. Post-Commit Cache Invalidation

Common patterns use **`@CacheEvict`** or deleting keys via `RedisTemplate`. With `@Transactional`, inspect **advice ordering** and eviction timing, as deleting before DB COMMIT can trigger a stale-cache race. An explicit approach is an **`afterCommit` callback**:

~~~java
// Java-like pseudocode: method called within a Spring transaction.
@Transactional
public void updateProductPrice(Long productId, BigDecimal price) {
    Product product = repository.findById(productId).orElseThrow();
    product.setPrice(price);
    repository.save(product);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                redisTemplate.delete("products::" + productId);
            }
        }
    );
}
~~~

**Preconditions:** An active synchronous Spring transaction and matching key prefix with the cache manager. This snippet is **illustrative only**, needing imports, dependency injection, and exception handling. It **does not guarantee DB+Redis atomicity**: an app crash between COMMIT and `afterCommit` drops the invalidation. For high correctness requirements, use a **transactional outbox + worker/event consumer** to retry key/version invalidation, keeping TTL as a final safety net.

### 10.5. Cache Stampede in Spring Boot

Spring Cache supports **`sync=true`** on some cache managers for single-process cache loads depending on the provider. However, **never assume** it provides singleflight across all ACK Pods. To prevent 100 Pods from hitting RDS simultaneously when a hot key misses:

- Use distributed singleflight with TTL, owner tokens, and reasonable timeouts.
- Add fallback handling if the lock holder fails; never wait indefinitely.
- Consider **stale-while-revalidate** for less critical catalogs.
- Add TTL jitter and prewarm hot keys before campaigns.
- Configure semaphores/rate limits to protect RDS even when Redis is unavailable.

### 10.6. Fallback When Tair Times Out

Scenario:

~~~text
GET /products/123
  Redis GET timeout 200 ms
  → fallback SELECT from RDS
  → API returns product if DB is still healthy
~~~

**Fallbacks only help when concurrency is bounded.** If millions of requests all fall back during a cache outage, RDS can collapse too. Use circuit breakers, bulkheads/semaphores, degraded responses, and rate limits. For checkout requests, fallbacks must go through RDS transactions/authorization—never return success from a stale snapshot.

An application should define:

- Short cache timeouts aligned with the latency budget (e.g., 100–300 ms in lab, not defaults).
- DB timeouts/connection thresholds.
- Maximum concurrent cache-miss fallbacks.
- Degradation modes: serve stale catalog or temporary notices, **never oversell stock**.
- Metrics distinguishing cache unavailability, legitimate cache misses, serialization errors, and RDS failures.

## 11. Atomic Counters, Locks, Sessions, and Rate Limiting

### 11.1. INCR Is Atomic, Multi-Step Workflows May Not Be

Redis/Tair **`INCR`** on a single key is normally atomic within a node/shard. However, **`INCR` + `EXPIRE` + external RDS write** is not a single unified transaction. For more accurate rate limiting:

~~~lua
-- Lab Lua script: count requests within a fixed TTL window.
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return current
~~~

This script invokes **one key**, compatible with cluster slots. Limit script execution time and verify `EVAL`/`EVALSHA` support per edition, proxy/direct mode, and version. Distributed rate limiting must handle network partitions, retries, and clock semantics; a single script alone does not solve all user quota scenarios.

### 11.2. Distributed Locks: Use Within Scope

To prevent concurrent cache refresh jobs:

~~~redis
SET lab:refresh-lock:product-123 "random-owner-token" NX PX 5000
~~~

Safer flow:

1. **Acquire lock** with a unique owner token and TTL.
2. Only the holder refreshes or updates temporary output.
3. **Release atomically** only if the token still matches; never do a blind `DEL`.
4. Handle lease TTL expiration while the holder is still working; use timeouts/retries/backoff.
5. Callers failing to acquire the lock serve stale values or wait with bounds.

**Never use a Redis lock as the sole guarantee for money transfers or inventory deduction**: failovers, clock drift, paused processes, and lease expirations can let two workers believe they both hold the lock. Real correctness requires **fencing tokens**, DB unique constraints/transactions, or coordination systems with matching semantics.

### 11.3. Session Caching and Security

Tair can act as a Spring Session store, provided you enforce:

- Session TTL matching login policies, refresh, and logout invalidation.
- **`HttpOnly`, `Secure`, `SameSite`** cookies per application policy.
- Avoid plaintext passwords/secret tokens; enforce encryption/tokenization policies.
- Separate prod/dev instances and scoped accounts/ACLs per application.
- Plan HA/session loss during failover; if sessions cannot be lost, consider a more durable datastore.

With stateless JWTs, Tair can hold a **revocation list** or session metadata; ensure TTL covers token expiry and cache outage behavior fails safely without bypassing auth.

### 11.4. Pub/Sub and Streams Do Not Automatically Replace Durable Event Buses

| Mechanism | When Suitable | Limitations |
| --- | --- | --- |
| **Redis Pub/Sub** | Realtime notifications to online subscribers | Does not buffer messages for offline subscribers |
| **Redis Stream** | Medium-scale event streams/consumer groups | Retention, pending entries, replay, and cluster hot keys |
| **SMQ/RocketMQ/EventBridge** | Event workflows, retries, DLQs, and multi-service integration | Separate setup, billing, and delivery semantics |
| **RDS Outbox + Queue** | Transactional side effects needing retries | Requires workers, cleanup, and observability |

Do not use Pub/Sub as the **sole mechanism** for payments or orders because disconnected consumers drop messages. With Streams, implement **`XACK`**, pending entry recovery, and trimming; an unbounded single-key Stream can become a **hot/big key**.

## 12. Monitoring, Performance Tuning, and Capacity Planning

### 12.1. Observe Application, Tair, and RDS Together

~~~mermaid
flowchart LR
    API["Spring Boot metrics"] --> DASH["Dashboard + alerts"]
    TAIR["Tair CloudDBA / CloudMonitor"] --> DASH
    RDS["RDS performance metrics"] --> DASH
    DASH --> RUN["Incident runbook"]
~~~

If **cache hit rate rises** yet p99 latency stays slow, suspect hot keys, expensive commands, serializers, network, pools, or GC. If **cache hit rate drops** alongside rising RDS CPU, cache eviction/expiration or connection loss may be pushing load onto the database.

| Metric | Source/Meaning | When to Alert |
| --- | --- | --- |
| **Cache hit/miss count and ratio** | Spring Cache/app, Redis INFO stats | Sudden drop in hits, per-endpoint divergence |
| **Redis QPS/ops/s** | CloudDBA Performance Trends/CloudMonitor | Abnormally high per shard |
| **Command latency p95/p99** | Tair proxy metrics/client tracing | Exceeds latency budget even if CPU is low |
| **CPU utilization** | Tair instance/node/proxy | Near quota or skewed load |
| **Memory usage/fragmentation** | Per-node memory, INFO memory | Approaching ceiling, OOM/evictions |
| **Evicted keys / expired keys** | INFO stats/console | Premature evictions, bad TTLs |
| **Connected clients / new connections** | Proxy vs. data-node monitoring | Connection leaks/storms |
| **Inbound/outbound bandwidth** | CloudMonitor/Tair | Hot large payloads or saturation |
| **Big/hot key analysis** | CloudDBA Top Key / DAS | Single key consuming heavy RAM/QPS |
| **Cluster slot/skew** | Per-shard metrics, key distribution | Single shard hitting CPU/memory limit |
| **Read replica lag** | Read/write splitting metrics | Stale reads exceeding business requirements |
| **Failover events** | Console, ActionTrail/instance events | Connection errors after role switch |
| **RDS QPS/CPU/connections** | RDS monitoring | Cache stampede saturating DB |
| **HTTP p95/5xx** | ALB/SLS/APM | End-user impact |
| **App fallback count** | Circuit breaker metrics | Redis outage pressuring DB |

**Do not evaluate using absolute QPS alone.** Tair 2026 docs note that cloud-native clusters may not display a "QPS utilization rate" because there is no single fixed QPS cap; CPU, memory, bandwidth, latency, and per-shard skew reflect limits more accurately.

### 12.2. CloudDBA Performance Trends and Top Key

In **Tair/Redis Console → Instances → select instance → Performance Monitoring** or **CloudDBA → Performance Trends / Top Key Statistics**:

1. Select the exact Region, instance, and time range.
2. Compare CPU, memory, connections, QPS, response latency, and bandwidth.
3. For Cluster, inspect **per-shard** rather than just totals.
4. For proxy mode, check **proxy-node connections**; data-node connections may look low due to proxy connection reuse.
5. Check **Top Key Statistics** for big/hot keys, distinguishing high QPS from high byte traffic.
6. Correlate the same time window with Spring Boot metrics and RDS CPU.

Top Key Statistics mainly captures keys **recently accessed by clients**, not a full inventory. After HA switchover/restart, stats may reset. If offline full key analysis is needed, check edition support and cost/impact; never assume online views show every key.

### 12.3. How Is Hit Rate Calculated?

Let:

\[
H = \text{cache hits},\quad M = \text{cache misses}.
\]

When \(H+M>0\):

\[
\text{Hit ratio} = \frac{H}{H+M} \times 100\%.
\]

Example: **9,000 hits, 1,000 misses** → **90% hit rate**. Yet a 90% hit ratio does not guarantee low RDS cost if the 10% misses run heavy or unindexed queries. Also track **DB queries avoided**, bytes/latency per key, and cache misses per endpoint.

Additionally, **Redis INFO `keyspace_hits`/`keyspace_misses`** measures instance-wide efficiency, but does not distinguish workloads or L1 app caches. On shared instances, rely on application-level metrics for accurate evaluation.

### 12.4. Little's Law for Concurrency/Requests

Assuming **50,000 Redis commands/s** and an average end-to-end command time of **2 milliseconds**, approximate in-flight commands:

\[
C \approx 50{,}000 \times 0.002 = 100.
\]

This is **average concurrent commands**, not required TCP connections. Redis clients support pipelining/multiplexing; one connection can handle multiple in-flight operations depending on the driver. Size client pools based on **driver concurrency model, blocking commands, pipelining, connection limits, and workload**—do not blindly allocate one socket per `C`.

### 12.5. Pipelining and Batch Operations

**Pipelining** sends multiple Redis commands consecutively before reading replies, reducing round trips. Suitable for independent batch reads/writes:

~~~text
Without pipelining:
  SET key1 → RTT
  SET key2 → RTT
  SET key3 → RTT

With pipelining:
  SET key1
  SET key2
  SET key3
  → Read 3 replies in order
~~~

Pipelining is **not a transaction**. If one command fails, others may still succeed. Oversized batches buffer many replies in memory, worsen head-of-line latency, and block other traffic. In Cluster, batches/transactions must respect slot routing and restrictions.

### 12.6. Capacity and Headroom Sizing

An estimation formula:

\[
\text{Memory required}
\approx \text{estimated dataset}
\times \text{overhead factor}
\times (1+\text{headroom ratio}).
\]

Example: **10 GB measured dataset**, overhead factor **1.3**, headroom **30%**:

\[
10 \times 1.3 \times 1.3 \approx 16.9\text{ GB}.
\]

These multipliers are **for planning**, not Alibaba Cloud constants. Load sample data in a lab instance, measure key counts, fragmentation, peak GC/backup/replica buffers, and engine version variations. For Cluster, also factor in **uneven distribution** across shards.

### 12.7. Workload-Based Benchmarking

Run tests in an authorized environment:

| Test | Data | Goal |
| --- | --- | --- |
| SET/GET 1 KB payload | 100,000 lab keys | p50/p95/p99, QPS, connection reuse |
| Hot key read | Single product key read repeatedly | Identify CPU/proxy bottlenecks, L1 benefit |
| Cluster cross-slot | Multi-key across different slots | Verify errors/support behavior |
| TTL + eviction | Synthetic data, lab memory limit | Observe when keys drop before TTL |
| Cache-aside | Small RDS dataset, repeated GETs | Measure DB QPS reduction |
| Cache stampede | 100 concurrent miss requests | Verify singleflight and DB protection |
| Read/write splitting | Immediate GET after SET | Measure lag/stale reads |
| Failover/resize | Lab instance only | Reconnects, lost writes, app errors |

Never run **`redis-benchmark` or full key scans** against unauthorized production instances; test traffic can incur costs, evictions, CPU spikes, and disrupt real data.

## 13. Billing and Cost-Control Architecture

### 13.1. Instances Are Billed by Provisioned Spec, Not Key Count

Per **Tair Billing Methods (28/03/2026)**:

- **Pay-as-you-go**: billed hourly by instance spec; partial hours may round up per service rules.
- **Subscription**: prepaid monthly/yearly, suited for steady workloads.
- A **2 GB instance holding 256 MB of data** still bills for the **2 GB instance specification**.
- Upgrading/downgrading instance classes within a billing cycle may bill at the highest spec price during that cycle per policy.

Cost components to budget:

| Item | Impact |
| --- | --- |
| **Edition/series** | Redis OSS-compatible DRAM, Tair DRAM/PMEM/ESSD have different pricing |
| **Capacity GB and shard count** | Increases with dataset, QPS, or load skew |
| **Replicas/read replicas** | HA and read scaling increase charges |
| **Multi-zone/Region** | Check features and prices against actual rate cards |
| **Proxy/dedicated features** | Varies by architecture/connection mode/tier |
| **Subscription vs. hourly** | Long-term commitment vs. lab flexibility |
| **Internet/cross-region transfer** | Network/DR sync, DTS/GDC per configuration |
| **Backup/retention, SLS, CloudDBA** | Storage, log retention, analytics, API usage |
| **ECS/ACK app and RDS** | Indirect impact from cache hit ratio |

**Do not hardcode a fixed USD/GB/month figure** in designs because pricing depends on Region, discounts, engine/version, HA topology, storage series, and purchase timing.

### 13.2. Effective Cost Modeling

\[
\text{Total cost} =
\text{Tair instance}
+ \text{network/DR}
+ \text{backup/monitoring}
+ \text{remaining RDS workload}.
\]

Hypothetical comparison (illustrative numbers, not a price list):

~~~text
Without cache:
  RDS handles 2,000 SQL reads/s at peak.
  High RDS instance class + scale-out costs C_db_high.

With 90% cache hit:
  RDS handles ~200 reads/s if each miss maps to one SQL query.
  Tair instance costs C_cache.
  RDS load drops, though write/transaction capacity is still needed.

Approximate net benefit:
  Saved RDS cost/latency benefit - C_cache - operational complexity
~~~

**A 90% hit rate does not cut total RDS costs by 90%**: the DB still handles writes, complex queries, backups, and durability. Benchmark before downsizing RDS; if the cache fails, RDS must survive controlled fallback load.

### 13.3. Ways to Cut Costs Without Breaking Correctness

1. Start with **Standard** if one shard handles RAM/QPS; avoid buying a 64-shard Cluster prematurely.
2. Keep **hot** data in DRAM and move **warm/cold** data to cheaper stores like OSS/RDS/ESSD when appropriate.
3. Set sensible TTLs; do not keep keys forever just because cache memory has headroom.
4. Monitor **evicted keys, hit ratio, big keys** to curb cache pollution.
5. Optimize **serialization/compression** while measuring CPU cost.
6. Use subscriptions for steady workloads and pay-as-you-go for labs/seasonal spikes.
7. Release **pay-as-you-go lab instances** after exercises if authorized and unowned by others.
8. Enforce **`project`, `env`, `owner`, `costcenter` tags**, budget alerts, and log retention limits.
9. Purchase read replicas only for genuinely read-heavy workloads tolerant of lag.
10. Never store **large binary files** in cache; OSS + CDN is cheaper and better suited.

## 14. Symptom-Based Troubleshooting

### 14.1. Common Error Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| ECS/ACK connect timeout | VPC/vSwitch route, SG, whitelist, DNS, TLS | Endpoint/private IP path, connection diagnostics |
| **NOAUTH** or **WRONGPASS** | Wrong username/password, ACL | Account auth mode, secret rotation |
| Access denied despite CIDR in whitelist | ACL/TLS/unexpected source IP | Effective source IP, password-free mode |
| Client connects despite missing from whitelist | Password-free VPC mode + whitelist behavior | Check parameter `#no_loose_check-whitelist-always` |
| **MOVED/ASK** | Direct cluster client lacks routing support | Use cluster-aware Lettuce/Jedis |
| **CROSSSLOT** | Multi-key operation spans different hash slots | Hash tags/transaction redesign |
| GET unexpectedly returns nil | TTL expired, eviction, replica lag, failover | TTL, INFO stats, storage/replication status |
| Keys disappear early | `volatile-lru`/`allkeys` policy, full memory | `maxmemory-policy`, evictions, per-shard memory |
| **OOM command not allowed** | `noeviction` or no eligible candidates | Memory, policy/series, and sizing |
| Low cluster average RAM yet one shard full | Hash skew, hot/big key | Per-shard metrics, Top Key Statistics |
| High CPU, slow p99 | Hot key, big command, Lua blocking, scan | Top Key, slowlog, per-shard CPU |
| High network bandwidth | Large GET/SET payloads, hot key | Tair network metrics, payload size |
| Hit ratio drops after deploy | Prefix/serializer/TTL changed, cold cache | Key naming, CacheManager, invalidation |
| RDS CPU spikes after Redis outage | Cache stampede/unbounded fallback | Circuit breaker, RDS connections/QPS |
| Stale price read after UPDATE | Cache-aside race, overly long TTL, replica lag | Invalidation logs, version, read route |
| Client connection reset during failover | Master switched, stale sockets | Retry/backoff, endpoint, driver refresh |
| GET right after SET returns old value | Read/write splitting replica lag | Route strong reads to primary |
| Partial pipeline success | Pipelines are not transactional | Per-command replies and idempotency |
| Redis Streams pending count grows | Consumers not XACKing or crashing | `XPENDING`/`XAUTOCLAIM` per version |
| PII leaked in cache keys/logs | Bad key design and logging | Redact, data classification, audit |
| High cost with little data | Billing by provisioned size, not used GB | Billing console, carefully downsize |

### 14.2. 10-Step Isolation Runbook

1. Confirm **client error type** (timeout, auth, OOM, MOVED, CROSSSLOT, app exception).
2. Check **instance Running/HA events, Region, VPC**, connection endpoint, and TLS.
3. Verify **actual source IP** against whitelist/security group and auth mode.
4. Check **client driver connection mode** (standard/proxy/direct cluster).
5. Inspect **CloudDBA/CloudMonitor metrics** for the exact window: CPU, memory, QPS, network, latency.
6. For Cluster, inspect **individual shards**, proxy node metrics, and hotkey/bigkey stats.
7. Compare cache hit/miss rates against **RDS fallback queries**.
8. Check recent query/app deployments for changes to TTL/key serializers/versions.
9. Reproduce in lab with synthetic keys; change **one variable at a time** and compare latency/errors/cost.
10. Execute mitigation, prepare rollback/cutover plans, and record incident timeline, owner, and follow-up.

### 14.3. Never Use Dangerous Commands to Debug Production

**Avoid running in production:** `FLUSHALL`, `FLUSHDB`, `KEYS *`, full `MONITOR`, long-running Lua, `DEBUG OBJECT`, full key scans, large `SORT`, or blind `DEL` on unknown big keys. Managed Tair may block some commands, but do not rely on blocks to assume safety.

Instead use:

- Batched **`SCAN`** with backoff if key inspection is strictly necessary.
- Product-supported **CloudDBA Top Key Statistics** and offline analysis.
- **`UNLINK`** to remove big keys on compatible engines (and strictly scoped).
- **`SLOWLOG`** / performance analytics when supported, without logging PII/passwords.
- Dedicated lab prefixes and bounded workloads.

### 14.4. Handling a Hot Key Incident

Assume product **P-42** receives 8,000 GET/s and Shard 2 CPU spikes:

1. Confirm the key via Top Key Statistics/tracing.
2. Inspect value size, hit/miss rate, CPU, and network traffic.
3. If read-only and brief staleness is acceptable, enable Tair proxy hotkey cache if supported; check invalidation lag.
4. Test short-TTL **L1 local cache** in Spring Boot API Pods with versioning.
5. Add read replicas if read-heavy and consistency permits.
6. For write-heavy hot keys, avoid duplicating keys in ways that introduce inconsistent copies; change the data model or partition load.
7. Monitor API p95/p99 and consistency, not just Redis CPU.

**Proxy query cache** is an additional proxy-level cache; Tair docs note that when a hot key updates, cached proxy responses may stay stale until TTL/validity expires. Never enable it for checkout pricing, inventory, or strict read-after-write keys without a consistency strategy.

## 15. Hands-On Lab: Building a Cache Layer for Spring Boot

### 15.1. Context and Constraints

The shop platform runs **Spring Boot API** on ECS/ACK, **RDS MySQL** as transactional source of truth, **Tair (Redis OSS-compatible)** for catalog cache and temporary sessions, **OSS + CDN** for images, and **ALB** for ingress.

| Goal | Illustrative Target |
| --- | --- |
| Product GET p95 | Under 100 ms when warm |
| Cache hit ratio | At least 85% on repeated test suite |
| RDS read QPS | Reduced compared to uncached baseline |
| Checkout price accuracy | Zero stale errors; checkout verifies RDS |
| Cache outage | Does not overload RDS |
| Product detail TTL | 5 minutes ± jitter |
| Failover | App reconnects and order data remains accurate |
| Security | Private VPC, username/password, TLS if required |
| Cost | Budgeted and lab instance cleaned up afterward |

These numbers are **illustrative SLOs**, not Alibaba Cloud benchmarks. Without an authorized cloud environment, submit architecture diagrams, manifests, and a paper test plan; paid provisioning is not mandatory.

### 15.2. Task A – Choose Edition and Series

Build a comparison matrix:

| Criterion | Redis OSS Standard | Tair DRAM | Tair PMEM | Tair ESSD/SSD |
| --- | --- | --- | --- | --- |
| Small catalog cache | Suitable | May be over-provisioned | Needs consideration | Usually unnecessary |
| Very high hot-key QPS | Single-node limits | Throughput advantage | Per specs | Needs disk benchmarking |
| Massive KV dataset | Expensive RAM | Expensive DRAM | Different capacity/cost | Consider warm/cold |
| Better durability than RAM | AOF/backups still have failure gaps | Tair-Binlog/PITR if supported | Command-level persistence | Disk persistence |
| Redis portability | High with standard commands | High for Redis subset | Some command limits | Some command limits |
| Tair Bloom/Vector/Doc | Not default | Only when feature supported | Check | Check |

Explain why **Standard Redis Open-Source Edition multi-zone** is a sensible starting point for the catalog and when to upgrade to **Cluster**, **read replicas**, or Tair Enterprise. Never pick a product based solely on advertised QPS figures.

### 15.3. Task B – Draw Standard and Cluster Architectures

**Design 1:** Standard master–replica HA, API via private endpoint.

**Design 2:** Four-shard Cluster in proxy mode, each shard with master/replica.

Both diagrams must list Region/VPC/AZ, edition/series, RAM, shard count, whitelist/ACL/TLS, routing, failover, data consistency, and cost. For Cluster, describe hash-slot distribution and triggers for adding shards.

Hypothetical sizing example:

~~~text
1,000,000 products
Average serialized cache value = 1 KiB
Assumed key/encoding overhead = 60%
Desired headroom = 30%
~~~

\[
\begin{aligned}
\text{Payload} &\approx 1{,}000{,}000\times1\,\text{KiB}
   \approx 0.954\,\text{GiB},\\
\text{Memory budget} &\approx 0.954\times1.6\times1.3
   \approx 1.98\,\text{GiB}.
\end{aligned}
\]

**This is an estimate**, not a guaranteed sufficient configuration. Long keys, TTL metadata, fragmentation, client buffers, or shard skew can raise memory needs substantially; measure with real data.

### 15.4. Task C – Create LAB Instance and Verify Networking

Only with authorization and budget:

1. Provision a Redis Open-Source Edition **Standard HA** instance in the same Region/VPC as the lab ECS/ACK.
2. Select an appropriate billing method; record instance ID/class/endpoint and topology.
3. Configure the **IP whitelist** to exact client sources—never open `0.0.0.0/0`.
4. Create an application account with passwords in a secret manager; enable TLS if required.
5. Verify `PING`, `SET`/`GET`/`TTL` on a lab key.
6. Inspect CloudDBA Performance Trends/metrics and backup policies.
7. If no lab environment is available, document the configuration table and expected outputs instead.

### 15.5. Task D – Measure Cache-Aside Effectiveness

1. Temporarily disable Spring Cache in the lab, send **100 GET/s** under control; record RDS QPS and latency.
2. Enable Spring Cache Redis with a **5-minute** TTL; repeat the exact dataset/traffic pattern.
3. Measure cache hit/miss, p50/p95/p99 latency, Redis QPS, and RDS SELECT counts.
4. Delete **one specific lab key** and send 100 concurrent requests to observe a cache stampede.
5. Add singleflight/TTL jitter, re-run, and compare results.
6. Explain staleness risks and why checkout must not trust cache alone.

| Metric | Uncached | Cache-Aside | Cache-Aside + Stampede Protection |
| --- | --- | --- | --- |
| HTTP RPS | Fill in | Fill in | Fill in |
| HTTP p95 latency | Fill in | Fill in | Fill in |
| Redis hit ratio | N/A | Fill in | Fill in |
| RDS SELECT QPS | Fill in | Fill in | Fill in |
| Redis QPS | 0 | Fill in | Fill in |
| SQL queries per key on miss | Fill in | Fill in | Fill in |
| Errors/timeouts | Fill in | Fill in | Fill in |

Do not conclude a 90% hit rate cuts your RDS bill by 90%: writes, backups, DB instance class, and other queries remain.

### 15.6. Task E – TTL, Invalidation, and Price/Stock Protection

1. PUT product JSON with a 60-second TTL into a lab key.
2. GET, confirming cache hit and TTL.
3. Update the price in **RDS lab** and commit.
4. Invalidate the key post-commit or via an outbox worker; the next GET must read the new RDS price.
5. Simulate an app crash between DB commit and invalidation; explain TTL/version checks as safety nets.
6. Test negative caching for a nonexistent product ID with a short TTL.
7. Simulate simultaneous key expirations and add jitter to prevent an avalanche.
8. For checkout, always verify **price/stock via RDS transaction**, never trusting stale cache as checkout price.

**Deliverable:** A timeline and evidence of handling the DB update → cache fill race condition, stating explicitly where stale reads are acceptable.

### 15.7. Task F – Read/Write Splitting

If cloud-native/series supports it and approved:

1. Verify prerequisites: **High-availability**, RAM, edition, and cluster proxy mode.
2. Review warnings about **brief disconnections** when enabling/disabling.
3. Record master/read replica counts and proxy endpoint.
4. Run repeated `SET` then immediate `GET` on a test key under light load; measure stale read frequency from lag.
5. Classify which APIs tolerate staleness (catalog) and which do not (checkout).
6. Compare read speed/cost against non-splitting architecture.

Never test against real OTP/session/payment state. If lacking permission to enable splitting, submit diagrams and expected behavior per docs.

### 15.8. Task G – Cluster Slots and Hash Tags

On an authorized Redis Cluster lab, test:

~~~redis
CLUSTER KEYSLOT shop:{cart:42}:items
CLUSTER KEYSLOT shop:{cart:42}:meta
CLUSTER KEYSLOT shop:product:42
~~~

The two keys sharing **`{cart:42}`** map to the same slot; the third key will likely map elsewhere. Test multi-key commands via a cluster-aware client and explain **`CROSSSLOT`**. Do not group all keys under **`{all-carts}`** because it causes shard skew. If managed proxy blocks `CLUSTER KEYSLOT`, use a cluster-aware client or local Redis Cluster lab—never bypass command restrictions.

### 15.9. Task H – Inspecting Memory, Big/Hot Keys

1. Create keys strictly under the **`lab:shop:`** prefix.
2. Load synthetic data incrementally within budget; monitor **`used_memory`**, `evicted_keys`, and latency.
3. Create a controlled lab hash/list, measure HLEN/LLEN and memory impact.
4. Read one key repeatedly; inspect per-shard CPU and Top Key Statistics if supported.
5. Test **`UNLINK`** on a big key in lab only.
6. Contrast **TTL expiration** with **premature eviction**.
7. Compare `volatile-lru` vs. `allkeys-lru` in an authorized test environment; never modify production policies.

Never run **`KEYS *`** or **`MONITOR`** in production, and avoid load tests that congest shared instances.

### 15.10. Task I – Cache Loss / Failover Drill

**Never kill masters or disrupt managed production infrastructure.** If a lab instance supports approved manual primary/replica switchover:

1. Record Tair endpoint, HA topology, API p95, errors, and cache hit/miss.
2. Trigger console switchover in lab, or simulate Redis timeouts in the test app.
3. Observe client reconnects and failed/timed-out commands.
4. Verify bounded **`GET` retries**; never blindly retry `INCR`/locks.
5. Monitor RDS read QPS while cache is unavailable; protect via circuit breaker/semaphore.
6. Verify RDS transactions are neither lost nor duplicated.
7. Once cache recovers, prewarm a hot key subset with throttling instead of scanning the entire DB.

| Time | Hypothetical Event | Observation |
| --- | --- | --- |
| 10:00:00 | Master ready | Cache hit 92% |
| 10:00:01 | Lab switchover | Brief timeouts |
| 10:00:12 | Routed to new master | Client reconnects |
| 10:00:17 | API p95 returns to baseline | RDS QPS subsides |

These timestamps are **purely illustrative**, not Alibaba Cloud SLA/failover benchmarks.

### 15.11. Task J – Security and Cost Audit

| Layer | Checklist |
| --- | --- |
| **Edition/series** | Evidence justifying Redis OSS, DRAM, PMEM, or ESSD? |
| **Capacity** | Memory headroom, shard skew, connection quotas? |
| **HA/DR** | Is multi-zone enough or is cross-region needed? |
| **Network** | Private endpoint, exact source whitelists, no password-free exposure? |
| **Authentication** | Dedicated accounts/ACLs, secret rotation, no leaked passwords? |
| **TLS** | CA/hostname verification and certificate rotation plan? |
| **Backup** | Retention and restore tests meet RPO? |
| **Application** | Redis timeouts, idempotency, fallback, stale tolerance? |
| **Billing** | Pay-as-you-go/subscription, HA replicas, SLS/DR costs? |
| **Cleanup** | Verified lab instance/owner before releasing? |

**Completion criteria:** Two diagrams (Standard/Cluster), edition matrix, secure connection config, report or measurement plan for hit/miss, TTL/invalidation, hot/big keys, hash slots, failover/fallback, RDS safety, and cost. Clearly separate **actual measurements** from **simulations**.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating Redis/Tair like an RDS transactional DB | Lost orders/state | Keep RDS as source of truth; verify durability separately |
| Assuming ApsaraDB for Redis and Tair use completely different protocols | Picking wrong clients | Tair is Redis OSS-compatible, differing by edition/features |
| Picking Cluster prematurely | Higher cost and complexity | Benchmark Standard first |
| Confusing HA standby with read replica | Expecting standby to serve SELECTs | Enable read/write splitting if needed; account for lag |
| Using read replicas for strong consistency | Stale read-after-write | Route critical reads to primary/RDS |
| Cross-slot multi-key transactions | `CROSSSLOT` | Hash tags or redesign data model |
| Using one hash tag for all keys | One shard overloaded | Partition per small aggregate |
| Setting identical TTLs for all cache entries | Avalanche on simultaneous expiry | TTL jitter/staggered refresh |
| Failing to invalidate after DB commit | Stale cache | AfterCommit/outbox, TTL/versioning |
| Deleting cache pre-commit assuming atomicity | Stale data repopulated | Fix ordering and handle races |
| Pushing all traffic to DB when Redis is down | RDS overload | Circuit breakers, bulkheads, rate limits |
| Wrong eviction policy for storage series | OOM/unable to evict | Check DRAM/PMEM/ESSD constraints |
| Treating TTL as guaranteed key lifetime | Eviction or failover drops keys | Implement cache-miss handling |
| Running `KEYS *` or `MONITOR` in prod | Blocking, CPU/latency spikes | CloudDBA/bounded SCAN |
| Storing images/videos directly in Redis | Big keys and high RAM/network | OSS + CDN |
| Enabling password-free VPC assuming whitelist always blocks | Lateral movement | Inspect effective policy/parameters |
| Hardcoding passwords in YAML/Git | Credential leaks | Secret manager, least privilege |
| Disabling TLS verification to fix errors | Eavesdropping/MITM | Fix CA/hostname |
| Using master IP instead of endpoint | Outage on HA switch | Use official private endpoint |
| Blindly retrying `INCR`/`LPUSH` after timeout | Double counting/duplicate events | Idempotency/reconciliation |
| Treating HA replica as backup against accidental DEL | Deletion replicates to both | Backup/PITR/restore plan |
| Assuming multi-zone protects against Region loss | No DR | Cross-region plan |
| Scaling out API Pods without pool sizing | Exceeds Redis connection quota | Per-pod pool × replicas |
| Buying subscriptions for short workloads | Locked-in long-term costs | Match billing to lifecycle |
| Deleting shared instances during cleanup | Service outage | Verify owner and change approval |

## 17. Self-Check Questions

**1. Are ApsaraDB for Redis and Tair two databases with completely different protocols?**

No. **Tair (Redis OSS-compatible)** is the newer managed service name for the ecosystem previously called ApsaraDB for Redis; it includes **Redis Open-Source Edition** and **Tair Enterprise Edition**, both supporting the Redis protocol within compatibility scope.

**2. When is Redis Open-Source Edition Standard a sensible choice?**

When data and QPS fit a single shard, you need a Redis-compatible cache for catalog/sessions/counters, and want simpler operations; select HA/multi-zone per availability needs.

**3. How do Tair DRAM, PMEM, and ESSD/SSD differ?**

DRAM optimizes performance and extended Redis commands; PMEM emphasizes persistence on non-volatile memory; ESSD/SSD optimizes capacity/cost with different latency and command limits. Choose via benchmarks and durability requirements.

**4. Does Standard architecture automatically offload reads to the HA replica?**

Not in standard master–standby replica setups. To use read-only nodes for read scaling, you must enable **read/write splitting** or select a supporting architecture.

**5. Why shouldn't read/write splitting be used for every key?**

Read replicas normally sync asynchronously and have replication lag; reading immediately after a write may return stale values. For stock, locks, and idempotency needing strict consistency, use primary/RDS.

**6. How does proxy mode differ from direct cluster mode?**

Proxy routes keys to shards to keep clients simple; direct requires Redis Cluster-aware clients handling slots and MOVED/ASK. Direct removes a proxy hop but requires client-side topology handling.

**7. Can you run a multi-key transaction across keys in two different hash slots?**

Normally no under Redis Cluster semantics; use hash tags to co-locate slots or redesign. Proxy mode has exceptions for certain commands, but does not make all cross-slot transactions valid.

**8. What is the downside of hash tags?**

Grouping too many keys under a common tag forces them onto a single shard, creating skew and defeating scale-out.

**9. How does TTL differ from eviction?**

TTL is time-based expiration; eviction removes keys early when memory fills up per policy. A key with 300s TTL remaining can still be evicted before 300s.

**10. How do default eviction policies differ between Redis Open-Source Edition/Tair DRAM and Tair PMEM?**

Per 2026 docs, Redis Open-Source Edition and DRAM-based Tair default to **`volatile-lru`**; Tair PMEM defaults to **`noeviction`**. ESSD/SSD series do not support DRAM-style eviction.

**11. What are the steps in cache-aside on a cache miss?**

Application GETs cache; on miss, reads RDS, SETs value with TTL, and returns response. On DB updates, invalidate or version-check to limit staleness.

**12. Why doesn't deleting cache after DB commit guarantee absolute consistency?**

The app can crash between commit and DEL, or an earlier miss request may SET stale data after invalidation. Use outboxes, version checks, and TTLs as layered defenses.

**13. When does a cache stampede happen?**

When a hot key expires/misses and many requests hit RDS simultaneously. Mitigate with singleflight, stale-while-revalidate, prewarming, and bounded fallback concurrency.

**14. How does a cache avalanche differ from cache penetration?**

An avalanche occurs when many keys expire or the entire cache fails simultaneously; penetration is repeated requests for keys that do not exist in the DB. Corresponding mitigations are TTL jitter/load shedding and negative caching/Bloom filters.

**15. Are a big key and a hot key necessarily the same key?**

No. A big key has large memory size or collections with many elements; a hot key has high QPS/traffic. A small value can also be a hot key.

**16. Why can a 64 GB cluster hit OOM when only 40 GB is used?**

Because data is unevenly distributed across shards; one shard can fill up first even when total cluster memory has remaining capacity.

**17. When should a cache use RDS as the source of truth?**

When data represents orders, payments, or inventory counts requiring strict transactions or recovery. Redis/Tair cache only accelerates reads/display and must tolerate misses/staleness.

**18. Does an HA replica protect against accidental DELETEs?**

No. Valid DELETEs can replicate to standbys; you need backups/PITR/retention and a restore plan.

**19. Does Multi-zone HA protect against a whole-Region failure?**

No. Multi-zone remains within one Region. Cross-region DR requires GDC/DTS/backups/dedicated solutions and cutover testing.

**20. If SET/INCR times out during failover, can you always retry immediately?**

GET and certain idempotent SETs can be retried with bounds; do **not** blindly retry **INCR** as it may have executed before the reply was lost. Use idempotency/reconciliation.

**21. Why shouldn't Redis passwords be stored in an `application.yml` committed to Git?**

It exposes credentials to anyone with access to the repo/logs/build artifacts; use a secret manager, secure environment injection, and rotation.

**22. Does enabling password-free VPC guarantee the whitelist is always enforced?**

Not in certain modes described in Tair docs. Verify effective password-free/whitelist behavior and the **`#no_loose_check-whitelist-always`** parameter per policy.

**23. Should `KEYS *` be used to inventory the production keyspace?**

No. Use CloudDBA Top Key Statistics, metrics, or bounded SCAN when permitted; avoid blocking/latency spikes.

**24. Why doesn't a 90% cache hit ratio cut the RDS bill by 90%?**

RDS still handles writes, transactions, backups, and uncached queries; instance classes and billing do not drop proportionally to fewer SELECTs.

**25. Can a read-only proxy hotkey cache return stale data?**

Yes. When a key changes, proxy-cached responses may not be invalidated immediately and stay stale until their validity window expires; do not use it for keys requiring strong read-after-write without extra guarantees.

## 18. Glossary

| Term | Definition |
| --- | --- |
| **Redis** | Data structure server/protocol used for caches, counters, streams, and KV |
| **ApsaraDB for Redis** | Legacy/familiar name of Alibaba Cloud's managed Redis service |
| **Tair (Redis OSS-compatible)** | Alibaba Cloud's managed Redis-protocol-compatible service |
| **Redis Open-Source Edition** | Edition compatible with open-source Redis |
| **Tair Enterprise Edition** | Edition offering enhanced performance/features/storage media choices |
| **DRAM** | Dynamic RAM, focused on low latency and speed |
| **PMEM/NVM** | Persistent/non-volatile memory, retains data without relying on volatile RAM |
| **ESSD/SSD** | Enterprise Solid State Drive / Solid State Drive |
| **Standard architecture** | One logical data shard, master and HA replica |
| **Cluster architecture** | Sharded keyspace across multiple data shards |
| **Read/write splitting** | Proxy routes reads to read replicas, writes to master |
| **Proxy mode** | Client connects to proxy; proxy routes to shards |
| **Direct mode** | Cluster-aware client connects directly to data shards |
| **Hash slot / hash tag** | Hashing/grouping mechanism used by Redis Cluster |
| **Master/replica** | Primary write node / standby or read-serving copy |
| **Failover** | Promoting a replica to replace a failed master |
| **Replication lag** | Delay for updates propagating from master to replica |
| **TTL / expiry** | Time to live and key expiration |
| **Eviction** | Removing keys before expiration under memory pressure |
| **LRU / LFU** | Least Recently Used / Least Frequently Used |
| **Cache hit / miss** | Reading a present cached value / absent value |
| **Cache-aside** | App orchestrates GET cache, miss→DB then populate cache |
| **Read-through** | Cache layer automatically loads DB on miss via a loader |
| **Write-through** | Writes pass through cache layer and sync to source per design |
| **Write-behind** | Writes to cache first, flushes to source asynchronously via worker |
| **Stampede / breakdown** | Many requests missing a single hot key concurrently |
| **Avalanche** | Massive keys or entire cache lost/expired simultaneously |
| **Penetration** | Repeated requests for keys absent from the DB |
| **Negative cache** | Temporarily caching non-existence results |
| **Bloom filter** | Probabilistic set membership filter; can yield false positives |
| **Big key** | Key consuming excessive memory or holding huge element counts |
| **Hot key** | Key receiving excessive QPS/bandwidth |
| **Pipeline** | Sending multiple commands before reading replies |
| **Atomic operation** | Command/group of operations executed without interleaving within guaranteed scope |
| **Distributed lock** | Coordinating multiple clients via a shared key |
| **Fencing token** | Monotonic token preventing expired holders from acting outside the lock |
| **RDB / AOF** | Data snapshot / append-only log of mutating commands |
| **Tair-Binlog** | Incremental archive on certain Tair DRAM instances supporting PITR |
| **PITR** | Point-in-Time Recovery, restoring to a specific timestamp |
| **HA / DR** | High Availability / Disaster Recovery |
| **GDC / DTS** | Global Distributed Cache / Data Transmission Service |
| **VPC / IP whitelist** | Virtual Private Cloud and allowed source IP list |
| **TLS / ACL** | Transport encryption and access control lists |
| **Lettuce / Jedis** | Java Redis clients |
| **Spring Data Redis / Spring Cache** | Application libraries for Redis access and cache abstractions |
| **CloudDBA / CloudMonitor** | Alibaba Cloud DB diagnostics and metrics tools |
| **QPS / p95 / p99** | Queries per second and latency percentiles |

## Official Reference Documentation

The following **Alibaba Cloud Documentation Center** sources reflect current **2026** content, including the updated **Tair (Redis OSS-compatible)** terminology. Features, quotas, versions, pricing, latency, and menus vary by Region, edition/series, classic/cloud-native, and proxy version; verify against your exact instance before operating in production.

1. [Tair (Redis OSS-compatible) – What is Tair?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis).
2. [Tair Enterprise Edition – DRAM, PMEM, ESSD](https://www.alibabacloud.com/help/en/redis/product-overview/overview-1).
3. [Tair instance specifications overview](https://www.alibabacloud.com/help/en/redis/product-overview/overview-4).
4. [Tair – Service architectures](https://www.alibabacloud.com/help/en/redis/product-overview/product-architecture).
5. [Tair – Standard master-replica instances](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances).
6. [Tair – Cluster master-replica and proxy/direct modes](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances).
7. [Tair – Read/write splitting architecture](https://www.alibabacloud.com/help/en/redis/product-overview/read-or-write-splitting-instances-1).
8. [Tair – Enable read/write splitting and its interruption risks](https://www.alibabacloud.com/help/en/redis/user-guide/enable-read-write-splitting).
9. [Tair – Limits on commands in cluster and splitting](https://www.alibabacloud.com/help/en/redis/developer-reference/limits-on-commands-supported-by-cluster-and-read-write-splitting-instances).
10. [Tair – Tair Proxy features and hotkey query cache](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes).
11. [Tair – Eviction policy defaults and available policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default).
12. [Tair – Supported Redis parameters](https://www.alibabacloud.com/help/en/redis/user-guide/supported-parameters).
13. [Tair – High memory usage troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance).
14. [Tair – Identify and handle large/hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys).
15. [Tair – Top key statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature).
16. [Tair – Performance monitoring](https://www.alibabacloud.com/help/en/redis/user-guide/view-monitoring-data).
17. [Tair – Backup and restoration solutions](https://www.alibabacloud.com/help/en/redis/user-guide/backup-and-restoration-solutions/).
18. [Tair – Automatic and manual backup](https://www.alibabacloud.com/help/en/redis/user-guide/automatic-or-manual-backup).
19. [Tair – Disaster recovery across zones and regions](https://www.alibabacloud.com/help/en/redis/product-overview/disaster-recovery).
20. [Tair – Connection prerequisites](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation).
21. [Tair – Configure IP whitelist](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists).
22. [Tair – Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods).
23. [Tair – Enable TLS encrypted connections with a client](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled).
24. [Tair – Billing methods](https://www.alibabacloud.com/help/en/redis/product-overview/billing-methods).
25. [Tair – Cluster proxy/direct mode migration limitations](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances).
26. [Tair – DRAM-based engine](https://www.alibabacloud.com/help/en/redis/product-overview/dram-based-instances).

**Takeaway:** **Tair (Redis OSS-compatible) is not just "fast Redis"**: you must select the right **edition/series + standard/cluster/splitting**, design **cache-aside/invalidation/TTL/eviction**, understand **consistency/HA/persistence**, and protect the **RDS** data source from stampedes. Effective architectures combine **private VPC/TLS/ACL, per-shard monitoring, retry/idempotency, budgets**, and cache-loss drills—never trading business correctness for a few milliseconds on a cache hit.
