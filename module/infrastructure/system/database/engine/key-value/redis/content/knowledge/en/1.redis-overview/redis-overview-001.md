# What Is Redis and What Problems Does It Solve?

Redis is a data storage system based on the **key–value** model, notable for its ability to process data with low latency. Instead of restricting values to a simple character string, Redis provides multiple **data structures** such as String, Hash, List, Set, Sorted Set, and Streams. Applications interact with Redis through commands like `GET`, `SET`, `INCR`, `HSET`, `ZADD`, or `XADD`.

Redis is commonly used as a cache, login session store, counter, leaderboard, rate-limiting mechanism, and event-processing platform. Redis can also hold primary business data when the problem, data model, and persistence requirements are appropriate. To use Redis effectively, it is necessary to understand both **the problems it solves** and **the limitations when data is stored primarily in memory**.

## 1. Where Does Redis Sit in a System?

A traditional application might query a relational database for every read request. When certain data is read repeatedly at high frequency, the system has to execute many similar queries even though the data rarely changes. Redis allows the application to keep a precomputed or previously queried copy of data close to the processing layer, thereby reducing the number of accesses to the backend system.

```mermaid
flowchart LR
    C[Client] --> A[Java Application / API]
    A -->|Read or write key| R[(Redis)]
    A -->|Query when needed| D[(Primary Database)]
    D -->|Result| A
```

This is a **common usage pattern**, not a mandatory architecture: Redis can act as a cache alongside PostgreSQL/MySQL, a shared state store across multiple application instances, or a standalone data store for certain types of business logic.

Redis operates on a client–server model. Applications send commands over a network connection, and Redis processes them on the corresponding keys. Working data is kept primarily in RAM, so many operations have low latency. However, actual latency also depends on the network, server load, data size, and command complexity. Not every Redis command has constant cost; some commands that scan the entire dataset can take significant time.

**Distinguishing three concepts:**

- **Key–value** describes how data is located using a unique key, for example `product:42`.
- **In-memory** describes where Redis primarily processes data; this makes access fast but makes RAM cost and memory management policies critical.
- **Persistence** is the mechanism of writing state to disk so it can be recovered after a restart. Redis supports persistence, but the level of guarantee depends on configuration; using Redis does not automatically mean zero data loss.

## 2. What Types of Data Does Redis Store?

A Redis key has a **data type** and a corresponding set of commands. Choosing the right type often enables direct manipulation inside Redis without reading, modifying, and writing back the entire object in the application.

| Structure | Meaning | Application Examples | Typical Commands |
| --- | --- | --- | --- |
| **String** | String/byte value; can be used as an integer for incrementing/decrementing | Caching a JSON payload, view counter, status code | `SET`, `GET`, `INCR` |
| **Hash** | Collection of field–value pairs under a single key | Session information, small product attributes | `HSET`, `HGET`, `HGETALL` |
| **List** | Ordered list, adding/removing at both ends | Simple queue, list of recent activities | `LPUSH`, `RPOP`, `LRANGE` |
| **Set** | Collection of unique elements, order not maintained | Set of users who liked a post, membership check | `SADD`, `SISMEMBER`, `SMEMBERS` |
| **Sorted Set** | Collection of unique elements, each with a score for sorting | Leaderboard, task prioritization by score | `ZADD`, `ZRANGE`, `ZREVRANGE` |
| **Stream** | Log of records with ordered IDs, supporting consumer groups | Order events, group message processing | `XADD`, `XREADGROUP`, `XACK` |

Redis also has other capabilities such as Bitmap, HyperLogLog, and geospatial indexes. **Pub/Sub** is a mechanism for broadcasting and receiving notifications between clients, not a message storage type that can be re-read like Stream: disconnected subscribers generally do not receive notifications published while they were absent.

For example, to store article view counts, using `INCR article:42:views` lets Redis perform the increment on the server. If the counter were only stored in a Java variable inside a single process, different application instances would not be able to share the same state.

## 3. Problems Redis Solves Well

### 3.1. Reducing Read Latency and Database Load with Caching

Suppose an e-commerce site has product information `42` requested thousands of times, while the information only changes a few times a day. The application can check Redis first and only query the database when there is no cached copy. This pattern is called **cache-aside**:

```text
readProduct(42):
    key = "cache:product:42"
    value = redis.GET(key)
    if value exists:
        return deserialize(value)        # cache hit

    product = database.findProduct(42)    # cache miss
    if product exists:
        redis.SET(key, serialize(product), EX=60)
    return product

updateProduct(42, changedData):
    database.updateProduct(42, changedData)
    redis.DEL("cache:product:42")        # delete old cache entry
```

This is pseudocode describing the processing flow, not a runnable Java API. `EX=60` sets a **TTL (time to live)** of 60 seconds. After that period, Redis considers the key expired, and the next read will need to reload the data. When the source data changes, deleting the cache reduces the window of returning stale values; however, concurrent read/write requests can still create situations where the cache is updated out of order.

Caching helps reduce load on the database, but you must design for **cache miss**, stale data, multiple requests simultaneously reloading a newly expired key (*cache stampede*), and cases where Redis is temporarily unavailable. Critical business paths should not depend on the cache always having data if the primary data source is still operational.

### 3.2. Managing Sessions and Expiring Data

In a system with multiple Java instances, storing sessions in each instance's local RAM can cause users to lose their sessions when requests are routed to another instance. Redis allows instances to access shared session state. TTL fits short-lived data such as sessions, one-time verification codes, or duplicate-request prevention flags.

For example, the key `session:8f3a...` can point to minimal session information and expire automatically after a defined duration. Expiration periods should be designed according to authentication policies; Redis TTL should not be treated as the sole security mechanism. Sensitive data must be minimized, access-controlled, and protected in transit.

### 3.3. Counters, Rate Limiting, and Abuse Prevention

`INCR` increments the integer value of a key atomically for that operation. By combining a counter with an expiration time, an application can implement a simple form of rate limiting, such as capping the number of requests per 60-second window.

A key detail to note: `INCR` and `EXPIRE` are **two separate commands**. If you want to ensure creating the counter and attaching the TTL are not interrupted or executed incorrectly under contention, you must design the combined operation using a Lua script, Redis Function, or an appropriate atomic mechanism. Redis helps share counters across multiple instances, but the rate-limiting algorithm and time handling remain the system's design responsibility.

### 3.4. Leaderboards and Sets

Suppose a learning platform needs a score-based leaderboard. A Sorted Set stores learner IDs as members and scores as scores; Redis can sort and retrieve the top group without the application having to load the entire score table to sort it itself.

Set is suitable when asking "which courses has this learner joined?" or "who belongs to both groups?". Hash is suitable when needing to update individual fields of a small entity. These structures reduce application-side processing when the data model is designed properly.

### 3.5. Message and Event Processing

Streams store records with IDs, allowing consumer groups to distribute work among multiple consumers, track pending messages waiting for acknowledgment, and confirm completion with `XACK`. This is a useful option for certain event pipelines or internal job queues.

However, **a consumer receiving a message does not mean the job is executed exactly once**. If processing succeeds but acknowledgment has not yet been sent, the message may be redelivered; consumers must process idempotently (repeating without causing unintended side effects). In addition, there must be policies for limiting stream length, handling pending messages, Redis redundancy, and persistence matching data requirements.

## 4. Short Practice with Redis CLI

Once you have a Redis server and `redis-cli`, you can use the following commands to observe the differences between data types. Lines starting with `#` are comments for learners, not commands to enter.

```redis
PING
# PONG

# String: store a cached result for 60 seconds
SET cache:product:42 '{"id":42,"name":"Keyboard"}' EX 60
GET cache:product:42
TTL cache:product:42

# Shared counter
INCR metric:product:42:views
INCR metric:product:42:views
GET metric:product:42:views

# Hash: update individual attributes
HSET user:7 name "Lan" level "beginner"
HGETALL user:7

# Set: does not contain duplicate elements
SADD course:redis:participants user:7 user:8 user:7
SMEMBERS course:redis:participants

# Sorted Set: rank by score
ZADD leaderboard:redis 120 user:7 95 user:8
ZREVRANGE leaderboard:redis 0 -1 WITHSCORES

# Stream: append and read back events
XADD events:orders * type created orderId 42
XRANGE events:orders - + COUNT 5
```

`TTL` returns the remaining seconds (a decreasing value). `TTL = -1` means the key exists without an expiration time; `TTL = -2` means the key does not exist or has expired. The `KEYS *` command can be convenient when testing small datasets, but should not be used to scan all keys in large systems; Redis provides `SCAN` to iterate in batches.

To inspect data types, you can run `TYPE cache:product:42`, `TYPE user:7`, and `TYPE events:orders`. Each key holds only one type at a time; using a command meant for another type can cause a `WRONGTYPE` error. Structured naming conventions such as `cache:product:42`, `session:<id>`, and `leaderboard:redis` help distinguish purpose, but the `:` character is only a **naming convention**, not a directory hierarchy inside Redis.

## 5. What Problems Does Redis Solve and What Are the Trade-Offs?

| Need | How Redis Helps | Considerations |
| --- | --- | --- |
| Reading the same data repeatedly | String/Hash cache, TTL | Cache refresh, expiration, stale data |
| Sharing state across multiple instances | Shared key–value store | Connection loss, access protection, availability |
| Incrementing counters under concurrent requests | `INCR`, `INCRBY` | Hot-key partitioning, time windows, preserving compound operations |
| Ranking by score | Sorted Set | Memory, score updates, and query range |
| Checking group membership | Set | Large set sizes and cost of intersection/set operations |
| Delivering events to multiple consumers | Streams and consumer groups | Retry, acknowledgment, idempotency, retention |
| Reducing reliance on a single Redis node | Replication, Sentinel, or Redis Cluster | Failover configuration, partitioning, consistency, and recovery |

**Important limitations:**

1. **Redis is not a direct replacement for a relational database.** Redis does not have a table model or general SQL joins like PostgreSQL/MySQL. Redis `MULTI`/`EXEC` transactions and atomic operations do not carry the exact same semantics as relational transactions with constraints and complex queries.
2. **RAM is a finite resource.** You must account for data size, key/structure overhead, `maxmemory` settings, and eviction policies. When the threshold is reached, Redis may evict keys or return errors on write operations depending on the policy; you cannot assume every key will be kept forever.
3. **Persistence guarantees vary by configuration.** RDB writes point-in-time snapshots, while AOF logs data-modifying operations; they can be used separately, combined, or disabled depending on deployment. The risk of data loss during an incident depends on disk write frequency, configuration, and recovery procedures.
4. **Replication is typically asynchronous.** A replica may not have received recent writes when the primary fails. Sentinel assists with monitoring/role switching in replication setups, while Cluster partitions data across multiple shards; both must be operated and tested according to system requirements.
5. **Fast commands do not mean every operation is lightweight.** Commands processing large datasets, very large values, full keyspace scans, or long-running scripts can slow down other requests. You must measure actual latency and monitor memory usage, connection counts, and *hot keys*.

## 6. Choosing Redis or Another Solution?

Redis is suitable when data is accessed by clear keys, requires fast responses, can be represented by the structures Redis offers, and the system has clear strategies for TTL, memory, recovery, and consistency.

If the problem primarily involves multi-table relational reporting, diverse SQL queries, or business transactions requiring strong constraints across multiple entities, a relational database is usually a better fit as the primary data source; Redis can complement it as a cache or counter store. If the problem requires a large-scale event log with long-term storage, you should evaluate retention, replay, throughput, operations, and durability requirements before choosing Redis Streams over a dedicated log/message broker system.

For Java applications, libraries such as **Lettuce**, **Jedis**, or **Spring Data Redis** help send commands to Redis. Regardless of which client you choose, the application must still define data serialization, key names, TTLs, timeouts, connection handling, and behavior when Redis is unavailable. Simply "adding Redis" only brings benefits when the read/write paths and failure modes are properly designed.

**Key takeaway:** Redis is a key–value system with rich data structures and efficient in-memory operations. It is very useful for caching, short-lived state, counters, rankings, and event streams; however, performance, persistence, consistency, and memory are architectural decisions that must be measured and verified in real environments.
