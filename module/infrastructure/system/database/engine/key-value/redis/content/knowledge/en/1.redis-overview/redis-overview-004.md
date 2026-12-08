# Redis in Application Architecture and Data Systems

In a multi-user application, not all data needs to pass through the same storage system. Orders and payments require transactions, data constraints, and strict recoverability; product information read thousands of times can benefit from caching; while counters, leaderboards, or session states need fast shared access across multiple application instances. **Redis** is a key component for addressing these needs.

Redis belongs to the **key–value** data system family, keeping working data primarily in RAM. Alongside String, Redis provides Hash, List, Set, Sorted Set, Streams, TTL, atomic commands, and RDB/AOF persistence options. Thus, Redis can serve as a **cache**, **shared state store**, **engine for key-based data operations**, or **event distribution system** for certain workloads. Its exact role must be defined during architectural design.

This lesson in the **Redis Overview** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module explains where to place Redis in an application system, how to divide responsibilities with databases and other services, how to handle data consistency, and builds the foundation for subsequent sections on key design, transactions, replication, Redis Cluster, Java clients, and performance diagnostics.

## 1. Which Layer Does Redis Occupy in the Architecture?

In a typical service architecture, the application handles business logic, a relational database manages records requiring consistency, and Redis serves key-based access paths demanding low latency.

```mermaid
flowchart LR
    U[Web / Mobile] --> API[API Gateway / Load Balancer]
    API --> APP[Java Service Instances]
    APP -->|Cache, session, counter| REDIS[(Redis)]
    APP -->|Business transactions / SQL| DB[(PostgreSQL / MySQL)]
    APP -->|Events if applicable| MQ[Message Broker / Event Platform]
    DB -.->|Data source on cache miss| APP
```

This diagram shows **one common approach**, not a mandatory structure. A service might use Redis without a relational database, or use Redis Streams in place of part of an event queue. What matters is documenting **which system owns the data**, **which system holds a copy**, and **how the system reacts when Redis fails**.

| Role | Example Data | Redis Responsibility | Key Design Questions |
| --- | --- | --- | --- |
| Read cache | Product JSON, aggregated config | Hold a copy to reduce latency and database load | How long is stale data acceptable? When to invalidate cache? |
| Shared temporary state | Session, OTP, duplicate-submission token | Read/write by key and auto-expire via TTL | What happens if the key is lost early or Redis loses connection? |
| Counters and rate limiting | View counts, per-user request counts | Atomic increment/decrement combined with expiration | What level of accuracy and time-window behavior is needed? |
| Sets and rankings | Participants, top student scores | Server-side Set and Sorted Set operations | Does the result need to be synced back to the primary database? |
| Message distribution | Update events, background jobs | Pub/Sub or Streams depending on requirements | Are replay, acknowledgment, retry, and long-term retention needed? |
| Primary data store for suitable logic | Short-lived state or key-scoped data | Write and recover data per configuration | Do data-loss limits, backups, failover, and query patterns meet requirements? |

Redis does not have tables, foreign keys, or general SQL `JOIN` operations like PostgreSQL/MySQL. Conversely, an RDBMS is not optimized by default for every key-lookup pattern or continuously changing ranking structure. The two systems commonly complement each other.

## 2. Distinguishing the Primary Data Source from an Acceleration Copy

When a Redis key disappears, an architecture can suffer two very different consequences:

1. **Redis is a cache:** the source data still resides in a database or another service. The application can reload it, though that request is slower and adds load to the source.
2. **Redis holds independent state:** such as unsynced counters, job-processing states, or business data existing only in Redis. Losing keys can mean real information loss, demanding suitable persistence, replication, backups, and recovery procedures.

For example, an e-commerce system should not decide authoritative stock quantities solely from a cache key `inventory:sku:42` if inventory must be guaranteed through an order transaction. Stock counts can be cached for display, while decrementing inventory and creating orders should happen in a storage system with appropriate constraint enforcement.

**Question to answer for every group of keys:** if all Redis data in this group were lost right now, where could it be recomputed from? If it cannot be recomputed, define data recovery requirements before taking the system into production.

## 3. Redis as a Cache Alongside a Database

### 3.1. Request Flow Under the Cache-Aside Pattern

**Cache-aside** lets the application decide when to read the cache, when to query the database, and when to update/delete the cache. This is a straightforward pattern suited for read-heavy data that updates less frequently.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant R as Redis
    participant D as Database
    C->>A: GET /products/42
    A->>R: GET cache:product:42
    alt Cache hit
        R-->>A: Stored value
        A-->>C: Return product
    else Cache miss
        R-->>A: nil
        A->>D: SELECT product 42
        D-->>A: Source record
        A->>R: SET cache:product:42 ... EX 300
        A-->>C: Return product
    end
```

Java service pseudocode:

```text
getProduct(id):
    key = "cache:product:" + id
    value = redis.GET(key)
    if value exists:
        return deserialize(value)

    product = database.findProduct(id)
    if product exists:
        redis.SET(key, serialize(product), EX=300)
    return product

updateProduct(id, changes):
    database.updateProduct(id, changes)       # Write to primary data source
    redis.DEL("cache:product:" + id)          # Invalidate stale cache entry
```

In this example, `EX=300` means the key has a **300-second TTL**. TTL is a mechanism for bounding how long data can remain in the cache; it cannot by itself guarantee every read receives the freshest data. If data is modified right after the cache entry is populated, the cache can stay stale until deleted, updated, or expired.

### 3.2. Why Is Cache Consistency Harder Than a Simple Diagram?

Consider two concurrent requests:

1. Request A reads the cache and misses; A reads the old product version from the database.
2. Request B updates the product in the database and deletes the cache key.
3. Request A, resuming now, writes the **old version** into the cache.

Result: the cache contains stale data again after B deleted it. Setting a short TTL only shrinks the impact window without eliminating the race condition. Depending on the required freshness, you can consider data versioning, controlling cache write timing, event-based invalidation, or strategies that read directly from the source. When business logic cannot tolerate stale data, critical decision paths should read from the authoritative system rather than relying on cache.

Other caching patterns also involve trade-offs:

| Pattern | Read/Write Flow | Advantage | Trade-Off |
| --- | --- | --- | --- |
| Cache-aside | App reads cache; on miss, reads DB and populates cache | Caches only data actually read | Slow misses, must handle stale data and stampedes |
| Write-through (app-coordinated) | After writing source, app updates or refreshes cache synchronously | Cache can be updated promptly | Two systems lack a shared transaction; partial failure creates skew |
| Write-behind / write-back | Writes to buffer first; source data updated later | Reduces write load on request path | Risk of losing writes if buffer fails; retries, ordering, and recovery are complex |

**Cache stampede** occurs when a popular key expires and many requests simultaneously query the database to reload it. Mitigations include randomized TTL jitter, allowing only one request per key to repopulate, proactive early refresh, or limiting concurrent queries. You must also decide how to briefly cache "not found" results to limit repeated empty queries.

## 4. Redis as a Shared State Store Across Multiple Java Instances

A service running across multiple instances cannot rely on per-process RAM variables for state that all instances need to see. Redis provides a key-based access point over the network:

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> J1[Java API instance 1]
    LB --> J2[Java API instance 2]
    LB --> J3[Java API instance 3]
    J1 --> R[(Redis: shared state)]
    J2 --> R
    J3 --> R
```

Examples:

- **Sessions:** `session:<id>` holds minimal login state and a TTL. Instances access the same key; when deleted or expired, the session is no longer valid under application rules.
- **Duplicate-processing prevention:** `SET request:<id> marker NX EX 60` creates the key only if it does not yet exist, useful for certain temporary deduplication needs. Such keys do not replace durable idempotency mechanisms for financial operations; if processing fails or tasks exceed the TTL, additional design is required.
- **Counters:** `INCR page:42:views` lets multiple instances increment the same count without synchronizing variables inside each JVM.

**TTL does not equate to secure sessions.** Sessions must have proper authentication and revocation policies; traffic to Redis should be protected, access permissions restricted, and sensitive data minimized. Never expose Redis directly to a public network.

### Example: Simple Single-Window Rate Limiting

Suppose you want to count a user's requests starting from their first request in 60 seconds. Calling `INCR` then `EXPIRE` in two separate requests leaves a gap: the application could fail after incrementing but before setting the TTL. A Redis script combines the logic into a single server-side atomic operation:

```lua
-- KEYS[1]: e.g., rate:user:7
-- ARGV[1]: TTL in milliseconds, e.g., 60000
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('PEXPIRE', KEYS[1], ARGV[1])
end
return count
```

The return value is the request count in a **fixed window starting from key creation**; the application compares it against the limit. This is an introductory example and does not cover every requirement of distributed rate limiting (such as clocks, multi-region deployments, traffic spikes across window boundaries, or fail-open/fail-closed policies). Do not construct `KEYS` directly from untrusted input without a strict key-naming policy.

## 5. Choosing Data Structures by Access Pattern

Redis is more than a place to put a JSON string. Effective design selects data types according to the operations required:

| Learning Platform Requirement | Structure | Key Example | Common Commands |
| --- | --- | --- | --- |
| Cache information for one course | String holding JSON | `cache:course:42` | `SET ... EX`, `GET` |
| Store a few session attributes | Hash | `session:token123` | `HSET`, `HGET`, `EXPIRE` |
| Count lesson views | Integer String | `lesson:42:views` | `INCR`, `GET` |
| Check whether a learner belongs to a course | Set | `course:42:students` | `SADD`, `SISMEMBER` |
| Rank learners by score | Sorted Set | `course:42:leaderboard` | `ZADD`, `ZREVRANGE` |
| Record learning events that need to be re-read | Stream | `events:learning` | `XADD`, `XREADGROUP`, `XACK` |

Redis CLI commands illustrating how the data is used:

```redis
SET cache:course:42 '{"id":42,"title":"Redis"}' EX 300
GET cache:course:42
TTL cache:course:42

INCR lesson:42:views

SADD course:42:students student:7 student:8
SISMEMBER course:42:students student:7

ZADD course:42:leaderboard 90 student:7 78 student:8
ZREVRANGE course:42:leaderboard 0 1 WITHSCORES

XADD events:learning * type lesson_completed studentId 7 lessonId 42
XRANGE events:learning - + COUNT 5
```

These keys are only **naming conventions**. Colons `:` do not create foreign-key relationships or directory trees. If the application needs to query "all learners matching multiple conditions across multiple tables", a relational database is usually more suitable; if accessing by key or operating on Sets/Sorted Sets, Redis has a clear advantage.

Do not confuse Redis Stream with a dedicated message broker regarding long-term retention and load volume: verify throughput, retention, replay, and availability requirements before choosing. Different data types also have different memory overheads and command complexities.

## 6. Redis and Event-Driven Architecture

There are two common mechanisms with different semantics:

- **Pub/Sub:** publishers broadcast notifications to currently connected, subscribed clients. This suits immediate signals that do not need replay; messages are generally not stored for absent subscribers.
- **Streams:** Redis stores records with IDs; consumer groups distribute work across multiple consumers, track pending records waiting for confirmation, and confirm via `XACK`. Consumers may receive unacknowledged records again, so processing must be **idempotent**.

Suppose an order system wants to emit an `OrderCreated` event for both an email service and an analytics service to process. If the database write succeeds but sending the event to Redis fails, an order exists without an event. If the event is sent first and the database transaction rolls back, an event exists for a nonexistent order. Two separate systems do not automatically share an atomic transaction.

One way to reduce the risk of lost events is the **transactional outbox**:

```mermaid
flowchart LR
    APP[Order Service] -->|Single SQL transaction| DB[(Orders + Outbox)]
    DB -->|Relay reads outbox| RELAY[Outbox Relay]
    RELAY -->|XADD| STREAM[(Redis Stream)]
    STREAM -->|XREADGROUP| WORKER[Consumer]
    WORKER -->|XACK after processing| STREAM
```

The order and the outbox record are written in the **same database transaction**. The relay reads the outbox, publishes to the Stream, and marks/records it as published. If the relay crashes after publishing but before marking completion, it may publish a duplicate when restarted. Therefore, both the relay and consumer need retry and deduplication/idempotency strategies. Outbox closes the gap between writing business state and recording intent to emit an event, but does not by itself give end-to-end exactly-once execution.

## 7. Availability, Persistence, and Consistency Boundaries

When Redis is a shared component across multiple services, it can become a bottleneck or single point of failure without proper planning. Distinguish three groups of mechanisms:

| Mechanism | Primarily Solves | Does Not Automatically Guarantee |
| --- | --- | --- |
| **RDB snapshot** | Recovery from a point-in-time data image written to disk | Preserving every write since the latest snapshot |
| **AOF** | Replaying a log of modifying operations during recovery | Zero write loss in every failure; still depends on `appendfsync` and storage |
| **Replication** | Maintaining copies on replicas for some read workloads and failover | Strict synchronous consistency; Redis replication is normally asynchronous |
| **Sentinel** | Monitoring and automatic failover for primary–replica setups | Sharding data across multiple shards |
| **Redis Cluster** | Distributing hash slots across multiple primaries with failover support | Arbitrary multi-key transactions across slots; zero data loss when a primary fails |

Under normal replication, a primary can acknowledge a write command before replicas receive it. If failover happens at that moment, some recent writes may be lost. Replica acknowledgment mechanisms like `WAIT` can reduce risk in certain scenarios, but do not by themselves turn Redis into a storage engine with strong consistency guarantees across all failures.

Redis Cluster distributes keys into **hash slots**; certain multi-key commands or transactions only work when the involved keys share the same slot. **Hash tags** like `order:{42}:items` and `order:{42}:status` can force two keys into the same slot. However, concentrating too many hot keys into a single slot can cause load imbalance; design according to access patterns and test actual distribution.

### Memory as Part of Data Architecture

Because Redis primarily operates in RAM, design must account for both data and key/structure overhead. `maxmemory` and `maxmemory-policy` settings govern behavior when reaching the limit:

- With an eviction policy suited for caching, Redis can evict keys according to the chosen algorithm/policy.
- With `noeviction`, certain write commands requiring additional memory can return errors instead of evicting data.
- TTL and eviction are distinct: non-expired keys can still be evicted, and expired keys can be removed even before reaching the RAM limit.

For critical data, choose eviction policies carefully and isolate workloads appropriately: a cache allowed to evict keys continuously probably should not share settings with a state store needing persistence. Backups, restore testing, and growth monitoring are also mandatory.

## 8. Integrating Redis with Java Without Blind Dependency

Popular libraries include **Lettuce**, **Jedis**, and **Spring Data Redis**. A Java service must decide connection timeouts, pool sizes, serialization, TTLs, retries, and behavior when Redis is unavailable.

Example **pseudocode** for a product read path when Redis is strictly a cache:

```java
Product getProduct(long id) {
    String key = "cache:product:" + id;
    try {
        String cached = redis.get(key); // Illustrative code; API depends on client
        if (cached != null) {
            return deserializeProduct(cached);
        }
    } catch (CacheException ex) {
        log.warn("Redis cache unavailable", ex);
    }

    Product product = productRepository.findById(id);
    if (product != null) {
        try {
            redis.setWithTtl(key, serialize(product), 300);
        } catch (CacheException ex) {
            log.warn("Cannot update product cache", ex);
        }
    }
    return product;
}
```

This illustrates service responsibilities, **not directly compilable code**; `CacheException`, `setWithTtl`, and the deserialization helper must map to the actual client API. Here the database is the primary data source and Redis is an optimization layer. Therefore, cache errors can be logged and requests continue to be served from the database per system policy. However, if Redis holds sessions or mandatory state for authorization, fallback behavior must be stricter; a Redis error must never be treated as proof that a user is authenticated.

Avoid unbounded retries on every command. Retries can amplify load when Redis is already overloaded; for operations with side effects, determine whether retries could cause duplicates. Configure timeouts, connection limits, circuit breakers where appropriate, and monitor for mass cache-miss incidents.

## 9. Observing the Architecture in Production

Low latency when testing a single Redis command does not prove the entire system works well. Observe Redis **alongside** the Java API and backing database.

| Signal | Meaning | Preliminary Check |
| --- | --- | --- |
| Cache hit/miss | Whether database accesses are actually reduced | Application metrics; `INFO stats` only gives Redis-level figures, interpret per workload |
| p95/p99 latency | Slow requests in the distribution tail | Measure at Java client and end-to-end API |
| Memory and evictions | Whether keys are being evicted due to RAM pressure | `INFO memory`, `INFO stats` |
| Slow commands, large ops | Which commands create bottlenecks | `SLOWLOG GET 10`, `LATENCY LATEST` if latency monitor is enabled |
| Connections and timeouts | Whether clients/pools are overloaded | `INFO clients` and JVM metrics |
| Replication lag, failover | Whether replicas are keeping up with primary | `INFO replication`, failover event logs |
| Database load during Redis outage | Whether the system can survive simultaneous cache misses | SQL metrics, pool stats, and application error rate |

Do not use `KEYS *` to scan all keys in large systems because it can block processing for a long time; if iterating key groups is needed, use cursor-based `SCAN`. Avoid very large value collections, hot keys, and linear-complexity commands over large data on latency-sensitive request paths. Do not read `SLOWLOG` alone to judge total request time because it does not measure network round-trip time between the application and Redis.

## 10. Reference Design: Redis for an Online Learning Platform

Suppose an online learning system has a Java API and PostgreSQL/MySQL storing learners, course enrollments, and official test results. We can assign responsibilities as follows:

| Requirement | Primary Data Store | How Redis Helps | Operational Rules |
| --- | --- | --- | --- |
| Learner info and enrollments | RDBMS | Cache frequently read public info | Use TTL and invalidate when source data changes |
| Login sessions | Depends on identity architecture and session policy | Hash/String by session key, TTL | Session revocation, ACL/TLS, and clear behavior on Redis failure |
| Lesson view counts | Redis or durable store depending on accuracy needs | `INCR` by lesson key | If official reporting is needed, design sync to durable store |
| Check learner enrollment in a class | RDBMS | Set for fast lookup | Never let cached sets replace constrained enrollment relations |
| Top scores per course | RDBMS holds official scores | Sorted Set for leaderboard | Define refresh mechanism when scores update |
| Lesson completion events | RDBMS/outbox if business durability is needed | Streams for internal consumers | Retry, idempotency, pending monitoring, and retention |

When designing, answer in order: **which read paths need to be fast; which data may be stale; which data must not be lost; which keys must expire; where data will be recovered from; and whether the business flow continues if Redis fails?**

A system may separate cache Redis from state/event Redis if memory policies, persistence, security, or availability requirements differ. Deciding to combine or separate should be based on workload characteristics, operational cost, and real measurements, not merely the number of services.

### Practice Exercise

Draw an architecture for a course-management Java API covering four use cases: viewing course details, updating course information, incrementing view counts, and enrolling a learner. For each use case, specify:

1. Is the authoritative data source Redis or RDBMS? Why?
2. Which Redis data type is used, what is the key naming pattern, and is there a TTL?
3. What happens on a cache miss, on two concurrent writes, and when Redis temporarily loses connectivity?
4. If a Redis primary fails before replicas receive all writes, which data groups can be rebuilt and which need extra protection?
5. Which metrics must be monitored to verify Redis is reducing load rather than becoming a bottleneck?

**Key takeaway:** Redis is a component of **data and processing-flow architecture**, not just a server for running `GET`/`SET`. Its value comes from assigning the right responsibilities: accelerating regenerable data, sharing key-based state, executing set/counter/ranking operations, and supporting certain event streams. System correctness depends on data boundaries, consistency strategies, persistence, redundancy, how Java clients handle errors, and operational observability.
