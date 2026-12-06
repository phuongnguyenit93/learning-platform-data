# Distinguishing Cache from Primary Store, Buffer, and Data Replica

In data systems, the same technology—such as Redis—can be used as a **cache**, a **buffer**, or even a **primary store**. Therefore, you should not classify a component solely by product name or whether data lives in RAM or on disk. What must be determined is **the role of the data copy, who is responsible for correctness, how the data is used, and what happens when that component loses data**.

This lesson belongs to the **Direction** section of the **DATA_CACHING** module. Distinguishing these four roles is foundational before designing cache keys, TTL, eviction, invalidation, cache stampede handling, distributed caching, or implementing Caffeine, Redis, and Spring Cache. The ultimate goal is to reduce latency and load on the data source **while keeping correctness, freshness, and capacity under control**.

## 1. Four Roles Solving Four Different Problems

| Component | Question It Solves | Typical Usage | Key Commitment |
| --- | --- | --- | --- |
| **Primary store (source of truth)** | *What is the official current data?* | Stores business records, accepts authoritative changes | Must protect integrity and recoverability per business requirements |
| **Cache** | *Can a known result be served faster again?* | Keeps copies or computation results for reuse on reads | Can expire or be evicted; must define acceptable staleness and how to re-fetch data |
| **Buffer** | *How to temporarily hold data when two processing stages run at different speeds?* | Holds bytes, requests, events, or batches waiting to be processed | Must define capacity limits, ordering, loss tolerance, retries, and backpressure |
| **Data replica** | *How to maintain additional copies of data to increase read capacity or availability?* | Replicates data from a source to another node for reads, standby, or role failover | Must define replication lag, consistency, and failover procedures |

**Quick way to tell them apart:** a cache optimizes **repeated reads**, a buffer assists **hand-off**, a replica supports **replication and availability**, while the primary store holds **authoritative truth**. These are **logical roles**, not four mutually exclusive types of physical hardware.

### An Important Test: What If the Component Disappears?

- Losing a **cache**: can be reloaded from the origin or recomputed; the system is usually slower and risks overloading the origin while the cache is cold.
- Losing a **buffer**: data waiting to be processed may disappear if the buffer is not durable; events may need to be replayed or work reprocessed.
- Losing a **replica**: can usually be rebuilt from surviving copies; during that time read capacity or redundancy is reduced. If the primary is also lost, recovery depends on replication mode, backups, and synchronization point.
- Losing a **primary store**: risks losing authoritative business data; recovery must rely on durability mechanisms, appropriate replicas, logs, and backups.

Note: "a cache can be lost" is a **design requirement** for a true cache, not a guarantee that any system labeled as a cache can safely lose data.

## 2. How a Cache Differs from a Primary Store in Authoritative Correctness

Suppose an e-commerce system stores products in PostgreSQL and keeps details of popular products in Redis:

```text
PostgreSQL (primary store): product:42 = {name: "Balo", price: 500000}
Redis (cache):              product:42 = {name: "Balo", price: 500000}, TTL 60 seconds
```

When a user views a product, the application can fetch it from Redis to avoid querying PostgreSQL. If the key is absent from Redis, the application queries PostgreSQL and repopulates the cache. This is the **cache-aside** (lazy loading) pattern:

```mermaid
flowchart TD
    A[Application needs to read product] --> B{Cache has valid data?}
    B -->|Yes: cache hit| C[Return result from cache]
    B -->|No: cache miss| D[Read primary store]
    D --> E[Put result into cache with TTL]
    E --> F[Return result]
```

In this design:

1. **PostgreSQL determines the official price.** Redis only holds a copy to speed up reads.
2. **TTL** sets a time-based storage limit for a cache entry, but does not keep data inside the cache continuously accurate. If the price changes at second 5, a cached entry with a 60-second TTL may still contain the old price.
3. **Invalidation** deletes or invalidates the cached copy when the source changes; some systems actively update the cache instead of deleting. You must account for commit ordering, concurrent requests, and failures when sending invalidation notifications.
4. **Eviction** removes cache entries due to capacity limits or replacement policies, even before the TTL expires. The application must handle cache misses normally.

Illustration of a price update flow:

```text
T0  PostgreSQL = 500,000 VND; Redis = 500,000 VND
T1  Transaction updates PostgreSQL to 450,000 VND and commits
T2  Before Redis is deleted/updated, some reads still see 500,000 VND
T3  Once the cache is invalidated, the next read fetches 450,000 VND from origin
```

That is the **data freshness** problem. Caching can reduce latency and query counts, but ensuring correctness requires a consistency strategy tailored to each data type.

> For correctness-sensitive information such as spendable balance, inventory used to confirm orders, or transaction limits, a potentially stale cached value should not be treated as final proof to approve a business operation. Binding decisions should be checked using transactional/synchronized mechanisms at the authoritative source.

### When Data Exists Only in Redis, Is It Still a Cache?

If a login session or shopping cart is stored **only** in Redis and cannot be reconstructed if Redis loses data, Redis is the **authoritative store for that state**, even if it has a TTL and even if the team calls it a "session cache." In that case, durability, backups, recovery, and acceptable data loss must be designed accordingly. A class named `CacheService` or a Redis configuration does not determine data responsibility.

A notable variant is **write-behind/write-back caching**: the application writes to the cache first and defers writing to the primary store. During that waiting window, the cache may hold **the only latest record**. Losing the cache could lose uncommitted transactions. You cannot apply the "losing cache is fine" assumption to that window without a durable log or equivalent recovery mechanism.

## 3. How a Cache Differs from a Buffer in Retention and Reuse Goals

A **buffer** holds data to smooth out pace differences between a producer and a consumer. For example, an API receives thousands of click events per second, while a worker can only write a fraction of them to the database in the same time. Instead of making users wait for each event write, the system places events into a buffer and processes them in batches.

```mermaid
flowchart LR
    P[API receives events] -->|Enqueues| B[[Buffer / queue]]
    B -->|Dequeues when ready| W[Processing worker]
    W --> D[(Data store)]
```

In this flow, each event is delivered for processing. Consumers typically **consume or acknowledge** messages; the system cares about queue capacity, consumption rate, duplicate events, and retries. By contrast, entry `product:42` in a cache can be **read repeatedly** by thousands of requests without disappearing simply because it was read.

| Situation | Cache | Buffer |
| --- | --- | --- |
| 100 requests read `product:42` together | Can reuse a single result for many reads | Not its primary purpose |
| 100 payment events need delivery to a worker | Does not by itself guarantee delivery of each event | Suitable if backed by handoff, acknowledgment, and retry mechanisms |
| Consumer processes slower than producer | Does not solve a work backlog | Requires queue bounds and backpressure |
| Entry dropped when RAM is low | Normally a cache miss, can be re-fetched | May lose unprocessed work if the buffer is not durable |

**Buffer does not mean non-durable RAM.** A socket buffer may reside in memory, whereas a durable queuing system can write messages to disk. Kafka, RabbitMQ, or Redis Streams can participate in buffering/event streaming, each with different retention, acknowledgment, and replay semantics. Kafka can even serve as an **authoritative event store** if an event-sourcing architecture relies on its log; the role depends on the design.

The two concepts sometimes overlap at a low level: an OS **page cache** reuses recently read data pages, whereas a **write buffer** holds pending write operations. Both may sit in RAM, yet they solve two different problems.

### Operational Questions Specific to Buffers

- **Backpressure:** what does the system do when producers consistently outpace consumers—block, slow down, rate-limit, or reject requests?
- **Delivery:** after a consumer fails, how is the message redelivered? Does the handler need to be **idempotent** to tolerate duplicate deliveries?
- **Ordering:** is ordering required for events belonging to the same order or account?
- **Durability:** do messages acknowledged into the buffer survive a node failure?

These are core concerns of buffering/messaging systems. They cannot be replaced with a TTL cache.

## 4. How a Cache Differs from a Data Replica in Scope and Sync Contract

A **replica** is created via a replication mechanism from a source, typically to scale reads, improve availability, or serve as a standby. For example, a PostgreSQL primary streams changes to a read replica:

```mermaid
flowchart LR
    A[Application] -->|Writes and reads needing latest data| P[(PostgreSQL primary)]
    P -->|Replication stream| R[(Read replica)]
    A -->|Lag-tolerant reads| R
```

Key differences to remember:

- A **cache** usually holds only requested keys or results, has TTL and eviction policies, and can be populated per key on a miss.
- A **database replica** usually maintains data via the database engine's replication mechanism rather than waiting for users to access individual keys. A replica can contain all or a designated subset of the dataset; not every replica is a full copy.
- A cache reduces the cost of **recomputing or re-reading** a result. A replica can offload read queries, but queries on a replica still incur execution cost—only shifted away from the primary.
- A replica can be **promoted** to primary if the architecture and failover procedures allow it. An ordinary cache is not treated as a complete, reliable source to recover the primary.

### A Replica Does Not Guarantee Always Reading the Latest Version

With **asynchronous replication**, a replica can lag behind the primary:

```text
T0  Primary: order-7 = PENDING     Replica: order-7 = PENDING
T1  Primary commits: order-7 = PAID
T2  Reading the replica may still see PENDING
T3  Replica receives and applies change, then sees PAID
```

This is **replication lag**. Reading from a replica when you need "read your writes" or to verify a just-committed decision requires an appropriate mechanism, such as routing to the primary or waiting until the replica reaches the required sync position. **Synchronous replication** can strengthen replication acknowledgment, yet consistency properties and data-loss exposure still depend on configuration; do not assume every replica is strongly consistent.

A read replica can also act like a **cache in terms of speeding up reads**, but architecturally it has a different replication, durability, and failover contract than cache-aside. When designing, explicitly name the **role you need to guarantee** rather than treating the terms as interchangeable.

## 5. Seeing the Whole Picture in an E-Commerce System

Consider the components within the same application:

```mermaid
flowchart TB
    U[E-commerce app] -->|Read product details| C[(Caffeine / Redis cache)]
    U -->|Read on miss, write transactions| P[(PostgreSQL primary)]
    P -->|Committed changes| R[(PostgreSQL replica)]
    U -->|Publish order-placed event| Q[[Durable queue / buffer]]
    Q -->|Consume event| W[Notification worker]
    W --> E[Email service]
```

In this example:

1. **PostgreSQL primary** is the authority for product records and order transactions. Purchase conditions and inventory changes must be enforced on the authoritative write path.
2. **Caffeine** (in-process cache) or **Redis** (network-shared cache) reduces queries for product info. Each cache needs stable keys, TTL, and invalidation/eviction policies. Multiple instances using Caffeine must account for separate per-instance caches and per-instance invalidation.
3. A **read replica** absorbs part of the lag-tolerant read queries, but does not automatically replace a cache: queries still run on the database and experience replication lag.
4. The **queue/buffer** hands off notification work to a worker. If an order is confirmed before the event is durably recorded, the system may drop a notification; a common solution is a **transactional outbox**, where the event is saved within the same transaction and then reliably published.

Pseudocode for the cache-aside read branch:

```python
def get_product(product_id):
    cache_key = f"product:{product_id}"
    product = cache.get(cache_key)
    if product is not None:
        return product            # hit: reuse result

    product = primary_db.find_product(product_id)
    if product is not None:
        cache.set(cache_key, product, ttl_seconds=60)
    return product                # miss: primary store decides data
```

This is **illustrative code**, not yet handling concurrency and failures completely. Real implementations must also address cache stampede when many requests miss together, cache updates racing with write transactions, Redis failures, negative caching for non-existent data, and operational metrics. If using **Spring Cache**, `@Cacheable` and `@CacheEvict` are tools that support this pattern; they do not automatically solve every consistency issue, especially around transaction commits and distributed systems.

## 6. Choosing the Right Role Through Design Questions

| When you need to... | Primary Role to Consider | What Must Be Designed Explicitly |
| --- | --- | --- |
| Store orders, balances, or authoritative records | **Primary store** | Transactions, constraints, backups, recoverability |
| Reduce p95/p99 latency and read load for repeated queries | **Cache** | Cache keys, TTL, invalidation, eviction, staleness bounds |
| Absorb traffic spikes or process work asynchronously | **Buffer / queue** | Backpressure, retries, idempotency, durability, and ordering |
| Offload read queries or provide standby for storage node failure | **Replica** | Replication lag, read consistency, failover, RPO/RTO |
| Have multiple apps read precomputed results together | **Shared cache** (e.g. Redis) | Network cost, key namespace, invalidation, and stampede protection |
| Give each instance ultra-fast reads of a small dataset | **Local cache** (e.g. Caffeine) | Memory limits, eviction, and cross-instance invalidation sync |

**Five questions to determine a component's true nature:**

1. **Who is the authoritative source?** If two copies conflict, which one is used to make business decisions?
2. **Can the data be rebuilt?** If this entire component is lost, from which source and at what cost can the system retrieve or regenerate it?
3. **Is the data read repeatedly or handed off?** Does a record serve many reads, or must a job be handed off, processed, and acknowledged?
4. **What are the timing and ordering guarantees?** How much staleness is acceptable, is read-your-writes required, is strict ordering needed, and is any event loss allowed?
5. **Does the component serve failover?** Can it be promoted to an authoritative write source via a tested procedure, or can it only start cold and reload?

### When One Technology Plays Multiple Roles

| Technology or Component | Roles It Can Serve | How to Tell from the Data Contract |
| --- | --- | --- |
| **Redis** | Cache, queue/stream, primary store for some state | If losing keys can be re-fetched from PostgreSQL → cache; if messages must all be delivered → buffer with durability needs; if origin data exists only in Redis → primary store for that data |
| **Caffeine** | Local cache inside the JVM | Data is computed or re-fetched on miss; eviction is normal behavior |
| **PostgreSQL** | Primary store, read replica | Primary handles authoritative writes; replica follows replication mechanism and consistency contract |
| **CDN edge** | Content cache close to readers | Edge content can be purged and re-fetched from origin; must handle lifetimes and content refresh |
| **Kafka log** | Buffer/event stream or authoritative event store | If the log only transports events, it is a handoff stage; if event sourcing treats the log as authoritative data, protect it like a primary store |

The subtle point is that **durable infrastructure does not automatically turn a buffer into a primary store**, and **having multiple copies does not automatically turn a cache into a database replica**. Classify by data responsibility and failure contract, not by technology label.

## 7. Observe the Right Effectiveness and Failure Metrics for Each Type

Choosing the wrong role often leads to measuring the wrong metrics. A high cache hit rate can mask stale data; a healthy replica can still suffer replication lag; a buffer that processes fast on average can still accumulate a backlog during peak traffic.

| Role | Metrics to Observe | Typical Risks |
| --- | --- | --- |
| **Primary store** | Transaction latency, write errors, throughput, backup/restore status | Loss of origin data, constraint violations, inability to recover |
| **Cache** | Hit/miss rate, p95/p99 latency, origin load, eviction, memory, data age | Stale data, cache stampede, cold cache overload, wrong cache key |
| **Buffer** | Queue depth, oldest message age, producer/consumer rates, retries, dead-letter | Unbounded backlog growth, duplicate or lost processing, buffer overflow |
| **Replica** | Replication lag, query latency, sync status, failover readiness | Reading stale data, data divergence, losing unreplicated changes during promotion |

For instance, if the goal is **reducing PostgreSQL load**, a read replica can shift queries to another node, yet the total database query workload does not necessarily decrease. An effective cache can eliminate many repeated queries completely, in exchange for managing freshness and capacity. If the goal is **never losing an order event**, cache hit rate is irrelevant; buffer durability and acknowledgment mechanisms are what matter.

## 8. Misconceptions to Avoid

1. **"Having a TTL means it's a cache."** False: state stored in only one place can still be authoritative data with an expiration lifetime. TTL is merely an expiration policy.
2. **"Redis is a cache, PostgreSQL is a database."** Insufficient: Redis can hold authoritative data, and PostgreSQL can hold copies or temporary data. Look at the deployed role.
3. **"Cache and replica are both copies, so they are interchangeable."** Incorrect in most designs: caches typically involve eviction/miss/fill, while replicas have their own sync mechanisms and availability goals.
4. **"Buffers can always lose data."** False: many jobs must be persisted durably before the producer receives success. You must define ingestion and delivery guarantees.
5. **"A replica is always immediately consistent after a write."** False if replication lag exists; check the consistency model and read path.
6. **"Once you have a cache, the primary store no longer needs optimization."** False: cache misses, cold starts, cache outages, and data writes still hit the origin; the origin must withstand provisioned load and be monitored.

When designing a new system, first write down **which copy is authoritative, what data may be lost, acceptable staleness limits, and recovery paths when each component fails**. Only then decide whether you need a cache to cut latency, a buffer to absorb load, a replica to boost availability, or a combination of all three around the primary store. This provides the basis for later choices regarding Caffeine, Redis, Spring Cache, TTL, eviction, invalidation, and cache stampede prevention to deliver benefits without unintended correctness trade-offs.
