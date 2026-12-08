# Comparing Redis with Memcached and Relational Databases

Redis, Memcached, and relational databases can all appear in a system requiring fast reads and writes. However, they serve different goals: **Memcached focuses on simple distributed caching**, **Redis is an in-memory key–value data store with rich data structures and configurable persistence**, and **relational databases (RDBMS)** such as PostgreSQL or MySQL focus on structured data, transactions, and relational queries. Technology selection must start from business requirements and data access patterns, rather than merely looking at the speed of a single `GET` command.

This lesson belongs to the **Redis Overview** section of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The focus is on understanding why Java applications commonly use Redis for caching, sessions, counters, leaderboards, or event streams; when Memcached is sufficient; and when a relational database must remain the primary data source. Topics such as key design, TTL, persistence, transactions, replication, clustering, and performance are placed within the same architectural picture.

## 1. Three Systems That Differ by Design Purpose

### 1.1. Memcached: Simple Key–Value Cache

Memcached is a distributed caching system that holds data items in RAM. The application provides a key, value, and expiration time; Memcached returns the value if the item still exists. It is commonly used to cache query results, HTML fragments, regenerable session data, or serialized objects.

Memcached provides operations such as `get`, `set`, `delete`, counter increment/decrement, and **CAS** (*compare-and-swap*) for conditional updates based on cache item version. However, Memcached lacks types like Set, Sorted Set, or Stream and their corresponding server-side operations found in Redis. In its standard usage model, it does not include built-in persistence or replication to recover cache data after a node loses state. Applications must accept cache misses and reload from another data source.

### 1.2. Redis: Key–Value Store with Data Structures and Server-Side Operations

Redis keeps working data primarily in RAM. Values under a key can be String, Hash, List, Set, Sorted Set, Stream, and several other specialized types/structures. Instead of fetching all data to the application for processing, clients can instruct Redis to increment a counter (`INCR`), add an element to a set (`SADD`), or retrieve the highest-scoring items (`ZREVRANGE`).

Redis supports TTL, command-level atomic operations, `MULTI`/`EXEC` transactions, scripting/functions, **RDB snapshot** and **AOF** persistence, replication, Sentinel, and Redis Cluster. These features allow Redis to serve far more problems than an ordinary cache. In return, persistence modes, consistency during failover, RAM cost, and key partitioning must be designed explicitly.

### 1.3. Relational Databases: Constrained Business Data

An RDBMS stores data as tables, rows, columns, and relationships between tables; it supports SQL, indexes, `JOIN`s, transactions, and constraints such as `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, and `CHECK`. PostgreSQL and MySQL/InnoDB typically persist long-lived data on disk while using memory caches to accelerate access.

For example, creating an order requires checking stock, writing the order, writing order line items, and updating stock counts inside a transaction capable of rolling back on error. This is a scenario where an RDBMS is typically well suited as the **authoritative data source** (*source of truth*). Redis can still assist with caching or short-lived operations alongside the RDBMS.

## 2. Comparison Table Across Key Criteria

| Criterion | Redis | Memcached | RDBMS (PostgreSQL/MySQL, typical) |
| --- | --- | --- | --- |
| Data model | Key–value with multiple structures: String, Hash, Set, Sorted Set, Stream… | Simple key–value; values serialized by client | Tables, rows, columns, relationships, and schema |
| Access method | Commands by key and data type; optional search features depending on deployment | Primarily read/write/delete by key | SQL, filters, `JOIN`, `GROUP BY`, indexes, flexible queries |
| Working storage | Primarily RAM | RAM | Long-lived data on disk, cache/buffer pool in RAM |
| Persistence across restarts | Configurable RDB/AOF or non-persistent | No built-in persistence mechanism for cache items | Typically has transaction logs, recovery, and backups for long-term data |
| Data expiration | Key-level TTL, configurable expiration and eviction | Per-item expiration, eviction when memory is needed | Usually requires expiration columns and cleanup queries/jobs or DB-specific features |
| Atomicity / transactions | Single commands typically atomic; `MULTI`/`EXEC`, `WATCH`, scripts/functions | Per-item commands and CAS; no multi-item relational transactions | ACID transactions, rollback, multiple isolation levels, and constraints |
| Scaling | Replication, Sentinel for failover; Redis Cluster for key partitioning | Multiple cache nodes; clients typically handle key distribution | Replication, partitioning, sharding, and HA depending on engine/deployment |
| Server-side operations | Counters, sets, rankings, queues, streams… | Basic cache operations | Relational queries, computations, and updates via SQL |
| When a single node loses data | Recoverable partially/per persistence config and replicas; data-loss window still exists | Cache items on that node are lost and must be reloaded | Recovery/failover per logging, replication, and backup setup |
| Typical roles | Cache + short-lived state + shared data structures | Regenerable cache | Core business data, transactions, relational queries |

These descriptions reflect general characteristics, not absolute guarantees across every version or configuration. For example, RDBMS engines also include in-memory optimizations, and Redis also offers extended search capabilities. In practice, **durability and consistency levels depend on specific configuration**, while performance depends on workload.

## 3. Differences in Data Models and Querying

Consider an online learning platform managing learners, courses, views, and leaderboards.

**When using a relational database**, data can live in `students`, `courses`, `enrollments`, and `scores` tables. Tables are linked by foreign keys; the application can ask "which courses is a learner enrolled in and who holds the highest score?" using SQL queries with `JOIN`, `WHERE`, `GROUP BY`, or `ORDER BY`.

```sql
-- Example business data structure in an RDBMS
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id)
    -- FOREIGN KEY references to students and courses tables can be added.
);

SELECT course_id, COUNT(*) AS learner_count
FROM enrollments
GROUP BY course_id;
```

**When using Redis**, data is organized around how the application will access it. Each structure serves a common query:

```redis
# Count views for a course
INCR course:42:view-count

# Learners enrolled in course 42
SADD course:42:students student:7 student:8
SISMEMBER course:42:students student:7

# Score-based leaderboard (member is unique ID)
ZADD leaderboard:course:42 94 student:7 87 student:8
ZREVRANGE leaderboard:course:42 0 9 WITHSCORES

# Cache course data with 5-minute TTL
SET cache:course:42 '{"id":42,"title":"Redis"}' EX 300
```

The CLI examples above are standalone and can be entered into `redis-cli` once the server is running. Redis handles set and leaderboard operations very conveniently when keys are properly designed. However, to find all learners matching arbitrary conditions across multiple entities, the application usually has to maintain extra lookup structures, use a suitable search feature, or run the query in an RDBMS. Redis does not provide `JOIN`s or a general SQL foreign-key model like an RDBMS.

**When using Memcached**, the application can store the entire precomputed `course:42:top10` result from the database, read it back when needed, and delete/update it when scores change. Memcached has no commands equivalent to `ZADD`/`ZREVRANGE` for maintaining a leaderboard on the server. This poses no issue if the application only needs to cache results, but becomes a limitation when needing frequent ranking or set operations on changing data.

## 4. TTL, Eviction, and Persistence: Understanding Data Lifecycle

### TTL and Eviction Are Two Different Concepts

- **TTL/expiration** specifies when a key or cache item expires. In Redis, `SET key value EX 300` sets a 300-second TTL; `TTL key` checks remaining time. In Memcached, each item can receive an expiration time on write.
- **Eviction** removes data when the system faces memory pressure. Memcached is designed to evict cache items when space is needed; Redis offers multiple `maxmemory-policy` options, including key-evicting policies and `noeviction` which can return errors on writes when hitting the limit.
- **Persistence** helps recover data after crashes/restarts. TTL is not persistence, and persistence does not guarantee keys are kept forever: keys can still expire or be evicted per policy.

A true cache must continue working when cached items are lost. If a design assumes every value in Memcached is guaranteed to exist, the model misuses Memcached's purpose. With Redis, enabling persistence does not eliminate the need to handle errors, backups, or cases where writes were not yet saved/replicated before an incident.

### How Does Redis Persist Data?

Redis supports two common mechanisms:

1. **RDB**: takes point-in-time snapshots of the dataset. After a crash, changes since the latest snapshot may not be recovered.
2. **AOF**: logs data-modifying operations to replay during recovery. Potential loss of recent writes depends on disk sync settings, such as `appendfsync` policy; AOF does not automatically mean zero data loss.

Mechanisms can be combined as required. **Asynchronous replication does not substitute for strong durability guarantees**: a write acknowledged by the primary may still not have reached a replica before failover happens. Therefore, when data carries financial value or requires multi-table integrity, evaluate an RDBMS along with its transaction, backup, and recovery capabilities.

## 5. Transactions, Concurrency, and Consistency

A major difference lies in the **scope of business invariants** the system must uphold.

| Requirement | Commonly Suitable Tool | Reason |
| --- | --- | --- |
| Increment a counter shared across instances | Redis `INCR` or Memcached increment | Avoids racy read–modify–write loops across multiple processes |
| Update a cache item only if unchanged by others | Memcached CAS; Redis `WATCH` or script | Controls concurrent updates at the item/key level |
| Execute multiple Redis commands without interleaving from other clients | Redis `MULTI`/`EXEC` or script | Queued commands in `EXEC` run sequentially without other clients interleaving |
| Transfer money between two accounts, preserving balances | RDBMS transactions and proper constraints | Requires rollback, concurrency control, and invariants across multiple records |
| List joined data across multiple tables with ad hoc filters | RDBMS/SQL | Relational querying is a core strength |

**Do not equate `MULTI`/`EXEC` with SQL ACID transactions.** Redis executes queued commands on `EXEC`, but does not automatically roll back already executed commands if one command fails during execution. `WATCH` supports optimistic concurrency if watched keys change before `EXEC`; scripting or Functions fit when bundling server-side atomic logic. In Redis Cluster, multi-key commands are also constrained to having those keys in the same hash slot for operations requiring a single slot.

**Memcached CAS does not turn Memcached into an RDBMS.** CAS prevents a client from overwriting a modified item, but provides neither multi-item transactions nor foreign-key constraints. Meanwhile, an RDBMS still requires choosing appropriate isolation levels and locking/transaction coordination; calling something "ACID" does not mean arbitrary SQL statements automatically avoid every race condition.

## 6. Scalability, Availability, and Performance

### Scaling Is Not Just Adding RAM

- **Memcached:** typically uses multiple independent nodes. Clients or proxies handle key distribution across nodes, such as via consistent hashing. When a node leaves the cluster, part of the cache becomes unreachable; applications reload from the primary data source. Memcached does not natively provide a built-in data replication/failover system like Redis Sentinel or Cluster.
- **Redis:** can use replicas to scale certain read workloads and aid recovery; Sentinel monitors and manages failover for replication setups. Redis Cluster partitions keys into hash slots across multiple primaries, enabling data sharding and capacity scaling, while adding complexity around multi-key operations, hot keys, resharding, and cluster-aware clients.
- **RDBMS:** can leverage indexes, read replicas, partitioning, connection pools, and sharding depending on the engine. Cross-partition writes and complex transactions make scaling harder, yet the database remains the right place to enforce business constraints when properly deployed.

### Do Not Assume Redis Is Always Faster Than Memcached

Both Redis and Memcached can serve cache accesses with low latency. Memcached focuses on simple cache operations with a multithreaded architecture; Redis uses a primarily event-loop command execution model while leveraging additional I/O and background processing mechanisms depending on version/configuration. Which technology achieves higher throughput depends on read/write ratios, value sizes, connection counts, network, node count, key distribution, commands used, and client implementation.

A benchmark measuring only small-value `GET`s does not prove a system suits Stream pipelines or business transactions. In real benchmarks, observe **p95/p99 latency**, throughput, cache-hit ratio, eviction rate, memory footprint, connection count, timeouts, CPU usage, and the impact of mass cache misses. Specifically in Redis, commands operating on large collections or long-running scripts can degrade latency for other clients.

## 7. Architecture Example: Java E-Commerce Service

An e-commerce service needs to display product info, record orders, and count views. A sound division of roles is typically:

```mermaid
flowchart LR
    U[Browser / Mobile] --> A[Java API]
    A -->|GET / SET EX for frequently read data| C[(Redis or Memcached)]
    A -->|SQL: transactions and constraints| D[(PostgreSQL / MySQL)]
    A -->|INCR views, ZADD rankings| R[(Redis)]
    D -->|Source data on cache miss| A
```

In the diagram, the two cache/Redis labels represent **two logical roles**; depending on scale, they may share one cluster or be separated into distinct deployments. Key decisions:

1. **Product prices and inventory:** stored in the RDBMS as authoritative data. Check stock and insert orders inside an appropriate transaction; never rely solely on a cached value that may be expired or stale.
2. **Frequently displayed product info:** cached in Redis or Memcached with a TTL and invalidation on updates.
3. **View counts and leaderboards:** Redis provides `INCR` and Sorted Set for fast updates across Java instances; clearly define which data needs syncing/persisting to durable storage.
4. **Event notifications:** if consumer groups and acknowledgments are needed, evaluate Redis Streams alongside retry, retention, persistence, and idempotency policies; Memcached does not provide Streams.

### Cache-Aside Flow: Works with Both Redis and Memcached

```text
readProduct(productId):
    key = "cache:product:" + productId
    cached = cache.get(key)          # Redis GET or Memcached get
    if cached exists:
        return deserialize(cached)

    product = database.queryById(productId)
    if product exists:
        cache.set(key, serialize(product), ttl=300)
    return product

updateProduct(productId, changes):
    database.transaction:
        database.update(productId, changes)
    cache.delete("cache:product:" + productId)
```

This is **pseudocode** in the style of a Java service, not a universal runnable API for Lettuce, Jedis, or a Memcached client. In a real implementation, concurrent requests can create races between cache population and deletion; you need a suitable consistency strategy (such as versioning), timeouts when the cache fails, and protection against multiple requests reloading the same key simultaneously (*cache stampede*).

If the requirement is strictly "re-read expensive query results for a few minutes", Memcached can be a clean, compact choice. If you also need counters, sets, rankings, TTL, and event processing in the same system, Redis provides convenient structures. Meanwhile, order transactions should still rely on a proper database to protect critical data.

## 8. Choosing Technology via Concrete Questions

Before choosing, answer the following questions:

| Question | When the Answer Is… | Prioritize Considering |
| --- | --- | --- |
| If all data is lost, can it be reloaded from another source? | Yes, pure cache | Memcached or Redis as cache |
| Only need `get`/`set`/`delete` and TTL? | Yes, no other structures needed | Memcached may suffice; Redis also fits |
| Need to increment counters, check set membership, maintain rankings? | Yes, need server-side operations | Redis |
| Need joins, multi-condition queries, foreign keys, multi-record transactions? | Yes | RDBMS |
| Must data survive restarts? | Yes | RDBMS or Redis configured with appropriate persistence, depending on data-loss tolerance |
| Need streams with consumer groups and acknowledgments? | Yes | Evaluate Redis Streams with operational and durability needs; compare dedicated brokers if needed |
| Multiple applications/nodes accessing concurrently? | Yes | All three support this to varying degrees; verify clustering, replication, connections, and failover |

### Three Common Mis-Selection Examples

**Scenario A — storing e-wallet balances only in Memcached.** Cache items can be evicted and there are no multi-item transactions. On data loss or concurrent updates, balances drift. Keep ledgers and transactional updates in a constrained storage system, using cache only if fast reads are needed.

**Scenario B — using Redis like a SQL table and then needing ad hoc queries on every attribute.** The application has to build multiple secondary index keys, keep keys in sync, and write complex lookup logic. When diverse relational queries are central, an RDBMS is usually the more natural design.

**Scenario C — introducing Redis purely out of belief that Redis is always faster than Memcached.** If the workload is strictly caching blobs by key, the choice should rest on real benchmarks, operational requirements, TTL/eviction, cost, and client ecosystems. There is no universal speed verdict valid for every workload.

## 9. Check Your Understanding

1. A cache key containing product JSON is lost after a node restarts. If the database still holds the data, how should this incident be handled? Why can both Redis and Memcached act as caches here?
2. An application wants to maintain a top-10 leaderboard updated every second. What advantage does Redis have over Memcached? When should scores be stored in the primary database?
3. Redis has `MULTI`/`EXEC` and AOF. Why should it still not be treated as equivalent to PostgreSQL/MySQL for money transfers?
4. If Redis Cluster loses a primary right after a write, why does replication not guarantee every acknowledged write is preserved?
5. Which metrics must be measured before concluding that a Redis or Memcached deployment is caching more effectively?

**Remember:** Use **Memcached** when you need a simple, reloadable cache layer; use **Redis** when you need low-latency key–value storage with data structures, atomic operations, and capabilities like TTL, replication, Streams, or persistence; use an **RDBMS** when data requires relationships, SQL querying, and transactional protection of business invariants. The three systems often **complement one another** within an architecture, with clear responsibilities for each category of data.
