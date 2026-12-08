# Distinguishing Database, Cache, and Message Broker

## 1. One Redis, Three Very Different Roles

Redis is a key–value data system capable of storing and processing data types such as **String, Hash, Set, Sorted Set, List, and Streams**. Thanks to fast operations, TTL, persistence mechanisms, replication, and message-passing commands, Redis commonly appears in architectures in three roles:

1. **Database:** where the system stores and queries state that the application needs long-term or for a defined period.
2. **Cache:** where copies of data originating elsewhere are kept to reduce latency and read load.
3. **Message broker:** where producers send messages for one or more consumers to receive and process, enabling asynchronous communication between components.

The crucial point: **the product name does not decide the role; how the application uses the data and the guarantees required by the business determine the role**. A single Redis instance can serve all three purposes, but each purpose requires its own design, configuration, and error handling.

Example in an e-commerce application:

- Order information is stored in PostgreSQL as the authoritative data (*source of truth*).
- Product descriptions are frequently read from a Redis cache to reduce PostgreSQL queries.
- Redis Streams delivers `OrderCreated` events from the order service to the notification service.
- If Redis is the sole place storing login session state with TTL, then for that session state Redis is acting as the primary data store.

This lesson focuses on **distinguishing these three roles**, identifying data boundaries, and choosing the right Redis mechanism. Advanced topics such as key modeling, security, transactions, clustering, persistence, Java clients, and performance tuning are referenced as needed to explain architectural decisions.

## 2. First Role: Database

A **database** is a system for storing and retrieving application state. Applications create, read, update, and delete data through APIs or queries. When data has a long-lived role, the system must also address failure recovery and consistency guarantees across changes.

An important distinction is **data ownership**:

- Which data is the original record trusted by business operations?
- If the storage system fails, is that data fully recovered or regenerated from another source?
- When two components report different values, which system has authority over the correct value?

A relational database management system such as PostgreSQL is typically chosen for orders, payments, or ledgers when relationships, constraints, multi-table transactions, and complex queries are needed. Redis **can** also serve as the primary database for states suited to the key–value model and acceptable recovery requirements, such as session state, counters, leaderboards, real-time feature state, or Hash/Sorted Set data directly owned by the application.

### How Does Redis Store Data as a Database?

Redis keeps the active dataset primarily in RAM, supporting commands such as:

~~~redis
HSET profile:user:42 name "An" language "vi"
HGETALL profile:user:42

ZADD ranking:weekly 125 user:42
ZINCRBY ranking:weekly 5 user:42
ZREVRANGE ranking:weekly 0 9 WITHSCORES
~~~

The example above treats Redis as the place where the application queries and updates profiles or rankings. If there is no other data source to regenerate profiles, Redis holds the **authoritative data** for that portion.

Redis provides persistence mechanisms like **RDB snapshots** and **AOF (Append Only File)**, along with replication, Sentinel, or Cluster depending on deployment topology. However:

- Whether persistence is enabled, how often data is written to disk, and how recovery is handled are **configuration choices**, not automatically guaranteed simply by using Redis.
- Replication to replicas is normally **asynchronous**. Losing a primary or failing over can result in losing some recent writes even if commands were acknowledged.
- Redis does not natively provide all the relational constraints, SQL queries, and distributed transactions that business applications may require.
- Multi-key operations in Redis require attention to atomicity, `MULTI/EXEC`, Lua, and Redis Cluster constraints; a sequence of commands from a client is not implicitly a transaction.

Thus, the question "Is Redis a database?" has the answer **yes, Redis is a data system and can be used as a database**. A more useful question is: "Is this data appropriate for Redis to be the primary data source, given the consistency and durability limits of the current configuration?"

## 3. Second Role: Cache

A **cache** stores a copy of data or computed results that can be re-fetched or recomputed from an authoritative source. Its main goals are:

- Reducing response time for repeated read requests.
- Reducing load on databases, external services, or expensive computations.
- Protecting upstream origin systems during high read traffic, when the cache is properly designed.

For example, original product details reside in PostgreSQL; Redis holds only a recently loaded JSON copy:

~~~redis
SET cache:product:42 "{\"name\":\"Ballpoint Pen\",\"price\":15000}" EX 300
GET cache:product:42
TTL cache:product:42
~~~

`EX 300` sets a 300-second time to live (TTL) alongside the write operation. Once TTL expires, the cached value is no longer considered available; a subsequent request will need to load from the origin or apply a fallback policy. Redis can remove expired keys passively or actively; TTL should not be interpreted as a guarantee that deletion occurs down to the exact millisecond.

### Cache Hit and Cache Miss

~~~text
Client -> Application -> Redis cache
                            |
                    +-------+-------+
                    |               |
                Data exists     Data missing
                    |               |
                  Return      Read origin database
                                    |
                             Write cache + TTL
                                    |
                                  Return
~~~

**Cache hit**: Redis returns a valid copy. **Cache miss**: Redis does not have the data; the application must fetch it from elsewhere. A Redis cache can experience restarts, evictions due to memory pressure, or deliberate full flushes, and the application must still have a way to access the origin source to continue serving essential business flows.

Do not equate "having a TTL" with "being a cache". A session record lasting 30 minutes and stored nowhere else can still be **primary data**, even though it expires automatically. Conversely, a cache key without a TTL is still a cache if that data is a regenerable copy, though such a design requires clear refresh/deletion mechanisms.

## 4. Third Role: Message Broker

A **message broker** is an intermediary component that accepts and distributes messages between parties. Producers do not necessarily have to call consumers directly and wait for consumers to finish work.

~~~text
Producer --publish--> Message broker --deliver--> Consumer
                                             \
                                              --> Other consumer (depending on model)
~~~

For example: after creating an order, the order service emits an `OrderCreated` event. The email, analytics, and inventory services can process the event as appropriate without running all work inside the initial HTTP request.

For a message broker, the critical questions are completely different from caching:

- Will an **offline consumer** receive messages after returning?
- Is a message sent to **all subscribers** or partitioned among workers in the same group?
- When a consumer finishes processing but crashes before acknowledging, does the system **redeliver**?
- If a message is processed twice, can the business logic tolerate it?
- How long are messages retained, when are they trimmed/deleted, and what happens if capacity is exceeded?

Redis provides multiple mechanisms with different semantics:

| Mechanism | Delivery Model | When Consumer Is Offline | Processing Ack / Recovery |
|---|---|---|---|
| **Pub/Sub** | Subscribe to channels, receive messages currently being broadcast | Messages published while offline are missed | No built-in ack or replay |
| **Streams** | Read entries by ID; consumer groups assign entries to consumers in a group | Entries may remain in the stream if not deleted/trimmed and data is still retained | Has pending list, `XACK`, and mechanisms to reclaim pending entries |
| **Lists** | Push via `LPUSH`/`RPUSH`, pop via corresponding commands | Items remain if not popped/deleted and data is still retained | Depends on custom protocol; popping and deleting immediately risks job loss on worker crash |

Thus, saying "Redis supports acting as a message broker" is accurate in terms of capability; however, **Pub/Sub, Streams, and Lists do not share the same delivery guarantees**.

## 5. Quick Comparison Table

| Perspective | Database | Cache | Message Broker |
|---|---|---|---|
| **Primary goal** | Hold and query business state | Accelerate retrieval of data or computed results | Transfer work/events between components |
| **Data stored** | Records or application state | Regenerable copies/values | Messages or event sequences |
| **Authoritative source** | Usually this store itself for data it owns | Usually resides in another database/service | Producer owns events; broker holds messages for delivery |
| **Data loss impact** | Can cause loss of business state | Usually tolerable if reloadable/recomputable | Can cause skipped tasks, depending on delivery contract |
| **Lifecycle** | Follows record lifecycle and storage policy | Follows TTL, invalidation, eviction, refresh policy | Follows publish time, ack, retention/trim, and consumer progress |
| **Access path** | Read/write/query keys or data | Check key first, fallback on miss | Publish then subscribe/read/ack |
| **Correctness concerns** | Consistency, constraints, recovery | Freshness, synchronization with origin | Delivery, retries, ordering, idempotency |
| **Useful metrics** | Latency, write errors, capacity, recovery | Hit ratio, miss rate, evictions, data freshness | Backlog, pending count, processing lag, retries, consumer errors |
| **Common Redis usage** | String, Hash, Set, Sorted Set, Streams; RDB/AOF | `GET`/`SET`, TTL, eviction, suitable data structures | `PUBLISH`/`SUBSCRIBE`, `XADD`/`XREADGROUP`, Lists |

A value inside Redis **does not declare its own role**. To classify it, look at the system's responsibility when the value disappears, becomes stale, or has not yet been processed by consumers.

## 6. Same Business Data Across Three Paths

Suppose an e-commerce system manages product and order data.

~~~mermaid
flowchart LR
    U[User] --> API[Sales Application]
    API -->|1. Read product info| C[(Redis cache)]
    C -->|Cache miss| DB[(Origin Database)]
    DB -->|Product record| API
    API -->|2. Create order| DB
    DB -->|3. Committed write| RELAY[Outbox / Publisher]
    RELAY -->|4. Publish OrderCreated| S[(Redis Streams)]
    S -->|5. Consume / Ack| W[Notification Worker]
~~~

In this diagram:

1. **The database** determines authoritative product information, inventory, and order status.
2. **Redis cache** holds a copy of product info to speed up the read path.
3. **Redis Streams** transfers messages between publisher and worker. The stream may retain a copy of the event, but that does not turn the stream into the authoritative data source for all orders.

The three roles can run on a single Redis deployment or be split into separate deployments to isolate memory, persistence policies, and failure domains. Sharing is an operational decision; **data boundaries must still be kept clear in application design**.

## 7. Designing Redis Cache: Cache-Aside

A common strategy is **cache-aside**: the application checks the cache first, loads from the origin on a miss, and updates/invalidates the cache after writes.

### Read Flow

~~~text
getProduct(productId):
    key = "cache:product:" + productId
    cached = redis.GET(key)
    if cached exists:
        return deserialize(cached)

    product = database.findProduct(productId)
    if product exists:
        redis.SET(key, serialize(product), EX=300)
    return product
~~~

This is **pseudocode**, not a complete Java or Redis CLI API. If the product does not exist, negative caching with a very short TTL and a distinct sentinel value can be used, while avoiding confusing "product does not exist" with a data-loading error.

### Write Flow

~~~text
updateProduct(product):
    database.updateProduct(product)  # origin data commit succeeds
    redis.DEL("cache:product:" + product.id)
~~~

Normally, you update the database and then **delete the stale cache entry** so the next read fetches fresh data. However, cache-aside does not inherently provide strong consistency:

- A request can read stale cache right before it is deleted.
- Race condition: request A misses and reads an old version from the database; request B updates the database and deletes the cache; afterward A writes the old version back to the cache. The cache then stays stale until TTL expires or another invalidation occurs.
- If `DEL` fails after the database commits, stale cache can persist.

Systems requiring strict freshness can use data versioning, event-driven invalidation, controlled coordination locks, short TTLs, or bypass the cache on critical read paths. Determine the **acceptable staleness window** before selecting a strategy.

### Typical Operational Issues

- **Cache stampede:** many concurrent requests miss a hot key and query the database simultaneously; mitigations include request coalescing, bounded-timeout mutexes/leases, proactive refresh, or jittered TTLs.
- **Hot key:** one key is accessed heavily, overloading a single shard; evaluate load distribution or multi-tier caching.
- **Eviction:** a Redis cache can evict keys under `maxmemory-policy`; applications must have fallbacks and not assume keys are "guaranteed to exist".
- **Serialization:** changing JSON/schema versions can cause misreads; maintain versioning conventions and handle deserialization errors.
- **Cache failure:** if Redis becomes temporarily unavailable, deciding whether to fall back straight to the database, shed load, or return errors must be based on the origin's capacity.

From an architectural perspective, caching works best when **losing cached data only slows the system down within controlled bounds**, rather than permanently losing business information.

## 8. Redis as a Database: Choosing the Right State to Own

Redis can hold primary data when access patterns and durability requirements fit. For example, suppose an application wants to store **login sessions** with an expiration time:

~~~redis
HSET session:token-abc userId "42" device "mobile" createdAt "2026-11-29T01:00:00Z"
EXPIRE session:token-abc 1800
HGETALL session:token-abc
TTL session:token-abc
~~~

Here, if session data is stored nowhere else, Redis is the **database for session state**, even though the data only lives for 30 minutes. If Redis loses sessions, users may have to log in again; that is an explicit **business consequence** that must be accepted.

Note: the example uses two commands `HSET` and `EXPIRE` for clarity. In systems requiring "every new key must always have a TTL", design the value and TTL to be set as one atomic unit (such as a single `SET ... EX` command for serialized values, or an appropriate transaction/script) to avoid the risk of stopping between the two commands.

Another example is a real-time leaderboard:

~~~redis
ZINCRBY leaderboard:game:season-1 10 player:42
ZREVRANGE leaderboard:game:season-1 0 9 WITHSCORES
~~~

If Redis is the only place recording scores, you must define how data is recovered after a restart/crash and how much data loss is tolerable during failover. If raw scores are kept in another database and Redis only stores a recomputable ranking, that Sorted Set is instead acting as a **cache or materialized view**.

### Questions to Answer When Choosing Redis as Primary Data

1. **Recovery:** what are the RDB/AOF settings, have restores been tested, and how many recent writes can be lost?
2. **Consistency:** do business operations require invariants across multiple keys, systems, or shards?
3. **Capacity:** do data and overhead fit within the RAM budget; could the eviction policy delete primary data?
4. **Queries:** do you only need key lookups and data structure operations, or complex joins/filters/aggregations?
5. **Lifecycle:** is it valid by business rules for data to expire, or must it be retained for auditing?
6. **Failover:** how does the application handle latency and potential write loss during failover?

Never assume RDB/AOF makes Redis "equally safe" to every other database. Evaluate and test the specific guarantees the business requires.

## 9. Redis Pub/Sub: Real-Time Events for Active Listeners

Pub/Sub is suitable for **broadcasting live notifications** to connected subscribers: dashboard status updates, refresh triggers, configuration-change signals, or advisory-only events.

Open terminal A:

~~~redis
SUBSCRIBE notifications:online
~~~

Open terminal B:

~~~redis
PUBLISH notifications:online "{\"event\":\"presence-changed\",\"userId\":42}"
~~~

Every subscriber watching the channel can receive the message. However, if terminal A has not subscribed yet or its connection drops during publish, **Pub/Sub does not retain messages for later delivery**. Redis Pub/Sub has **at-most-once** delivery semantics at the mechanism level: messages published while a subscriber is unreachable are not replayed via Pub/Sub.

Therefore, Pub/Sub is **not suitable as the sole delivery channel** for events that must not be missed, such as payment recording requests or shipping requests. If you need message retention and to know which consumers have processed them, look at Redis Streams or an appropriate dedicated broker.

## 10. Redis Streams: Messages with IDs, Retention, and Consumer Groups

Redis Streams is a sequence-of-entries data structure, where each entry has an ID and a list of field/value pairs. A producer appends an event:

~~~redis
XADD events:orders * eventType "OrderCreated" orderId "1001" userId "42"
~~~

The `*` symbol lets Redis auto-generate the entry ID. A consumer can read the stream by ID range:

~~~redis
XRANGE events:orders - +
~~~

Unlike Pub/Sub, entries in a stream **are retained** until deleted/trimmed or storage data is lost per incidents/system policies. However, "retained" does not mean infinite, nor does it replace persistence/backup planning.

### Consumer Groups Partitioning Work

Suppose the email service has two workers in the `email-workers` group:

~~~redis
XGROUP CREATE events:orders email-workers 0 MKSTREAM
~~~

Run group creation **once**; if the group already exists, a `BUSYGROUP` error occurs and the application can handle it as already initialized. ID `0` allows the group to read existing entries from the beginning. Using `$` starts the group at the end of the stream, receiving only entries added after group creation.

Worker A or B calls:

~~~redis
XREADGROUP GROUP email-workers worker-a COUNT 10 BLOCK 2000 STREAMS events:orders >
~~~

This fetches new entries not yet delivered to any consumer in the group. When a worker finishes a job:

~~~redis
XACK events:orders email-workers 1760000000000-0
~~~

The ID in the `XACK` example is illustrative only: **replace it with the actual ID returned by `XREADGROUP`**. `XACK` acknowledges processing within the consumer group; in basic usage, it **does not automatically delete the entry from the stream**. Keeping/deleting entries belongs to the retention/trimming strategy.

If a worker receives an event and crashes before `XACK`, the event remains in the **Pending Entries List (PEL)**. You need to monitor `XPENDING` and implement a process to reclaim stalled work, for example with `XAUTOCLAIM`. Repeatedly calling `XREADGROUP ... >` only fetches new entries and does not automatically clear pending entries from dead workers.

### Do Not Equate Message Retention with Exactly-Once Processing

With Streams, a proper consumer group and retry design typically targets **at-least-once processing**: the same event can arrive at workers multiple times, especially when a worker finishes an action and crashes before `XACK`.

For example, a consumer sends an email and crashes before acking: if the event is redelivered, the email could be sent a second time. You need to:

- Design **idempotent** processing, such as recording processed `eventId`s in an authoritative store or using idempotency keys when calling APIs.
- Only ack after the business condition considered "complete" by the application has been secured.
- Bound retries, classify unrecoverable errors, and route failed messages rather than retrying indefinitely.
- Define retention, stream capacity, and handling if entries are trimmed before a consumer finishes.

Furthermore, ID ordering inside a single stream does not automatically guarantee **processing completion** order when multiple workers run concurrently; multiple streams/shards also do not establish a global order.

## 11. Redis Lists: Simple Queues and the Lost-Work Trap

Lists can build simple work queues:

~~~redis
LPUSH queue:email "send:order-1001"
BRPOP queue:email 5
~~~

`BRPOP` waits up to 5 seconds if the List is empty; when an element is present, the command returns and **removes the element from the List**. If a worker receives it and crashes before sending the email, the job has already been popped and may be lost at the application level.

For stronger guarantees, you need a protocol with an "in-progress" state, ack, and recovery, or use Redis Streams consumer groups. Redis provides commands like `BLMOVE`/`LMOVE` to move elements between two Lists to build safer queue patterns, but **retry/ack logic must still be implemented by the application**.

Do not choose Redis Lists as a broker merely because the commands are short: understand clearly what happens when a worker fails between popping a message and finishing the job.

## 12. Can Redis Be Both a Cache and a Broker Simultaneously?

Yes, though sharing Redis can create **resource contention** and **configuration conflicts**:

- Caches normally allow short TTLs and eviction to free memory.
- Streams hold unprocessed messages needing proper retention; if evicted/deleted unexpectedly, consumers can miss jobs.
- A primary database may require stricter persistence, backups, write limits, and recovery procedures.
- When one shard runs hot or a script runs long, latency rises for every role sharing that shard.
- A single shared-instance outage can simultaneously cause cache misses, loss of session state, and message-processing disruption.

One key-level organization approach is using prefixes:

~~~text
cache:product:42
session:token-abc
leaderboard:game:season-1
events:orders
queue:email
~~~

Prefixes aid observability, management, and avoiding confusion, but **do not isolate RAM, CPU, persistence, or access permissions**. When reliability requirements differ, consider separate deployments/clusters for caching versus critical state or event streams; weigh operational cost against actual load characteristics.

In Redis Cluster, keys are distributed by hash slot; many multi-key commands require keys to share the same slot. Do not build atomic transactions spanning multiple shards simply assuming keys live in the same "Redis Cluster".

## 13. Caution When Connecting Database and Broker: The Dual-Write Problem

A common architectural flaw is updating the database and then publishing an event in two independent calls:

~~~text
1. database.INSERT(order) -> COMMIT succeeds
2. redis.XADD(events:orders, OrderCreated)
~~~

If the application crashes **after step 1 and before step 2**, the order is saved yet consumers never see the event. Reversing the order does not fully fix it either: if publishing succeeds and the database transaction rolls back, consumers may process a nonexistent order.

A common way to close this gap is the **transactional outbox**:

~~~text
Inside a single database transaction:
    INSERT order
    INSERT outbox_event(eventId, OrderCreated, payload)
    COMMIT

Outbox publisher:
    read unpublished outbox_event rows
    XADD events:orders ...
    mark as published in database

Consumer:
    XREADGROUP ...
    process with eventId/idempotency
    XACK ...
~~~

Outbox ensures the business record and intent to publish **commit together in the database**. The publisher can retry if Redis is temporarily unreachable. Still, `XADD` may succeed before the publisher crashes prior to marking the row published, causing the event to be re-published. Thus, event IDs and **consumer-side idempotency** remain essential.

Outbox does not merge Redis Streams and the database into a distributed transaction; it is a consistency pattern across two systems built on durable state and retries.

## 14. When to Choose Redis, When to Choose Another Tool?

No single tool is always best. Consider **data type, lifecycle, load, required guarantees, and operability**.

| Need | Typically Suitable Choice | Why / What to Check |
|---|---|---|
| Orders, payments, relational data with strict rules | Transactional database like PostgreSQL | Needs transactions, constraints, queries, auditing, and proper recovery |
| Frequently read product info originating in a database | Redis cache | Fast reads, regenerable; requires TTL and invalidation |
| Counters, real-time rankings, key/data-structure access | Redis as database or cache | Decide based on whether scores/counters have another origin and recovery needs |
| User sessions with TTL | Redis as session state store | TTL and fast lookup; must accept or mitigate session loss impact |
| "Refresh screen" signal for online users | Redis Pub/Sub | Direct broadcast; no replay needed when offline |
| Events workers must receive with ack/retry | Redis Streams or dedicated broker | Must handle pending entries, retention, idempotency, and recovery |
| Simple work queue with app-managed protocol | Redis Lists | Easy to build, but needs ack/retry design if job loss is unacceptable |
| Very high event volume, long-term replay, many consumers, complex retention | Consider dedicated log/broker systems like Kafka | Evaluate throughput, partitioning, retention, operations, and semantics for specific needs |
| Complex message routing, broker-specific queue/ack protocols | Consider RabbitMQ or suitable tool | Evaluate routing, retries, dead-lettering, and required broker features |

Note: "consider" does not mean Redis cannot solve it. Every option has trade-offs; validate against real workloads and failure modes.

### Decision-Making Checklist

1. **If all Redis data is wiped, what happens?** Only slower → likely a cache; unrecoverable state lost → database; pending messages lost → broker needing retention/delivery guarantees.
2. **Who produces the authoritative value?** If another database holds the original, Redis is usually a cache or projection; if Redis is the sole place recording the value, it may be acting as a database.
3. **Are there asynchronous receivers?** If there are producers/consumers with delivery requirements, you are dealing with a message broker.
4. **Can messages be lost when receivers are offline?** Acceptable to lose → Pub/Sub may fit; cannot miss → need retention, ack, retry, and recovery mechanisms.
5. **What level of guarantee does the app need during crashes/failover?** Choose persistence, replicas, retention, and failure detection/recovery accordingly.

## 15. Practice: Distinguishing the Three Roles Yourself

The examples below use `redis-cli` in a test environment; the `lab:` prefix avoids colliding with application data.

### Exercise A — Regenerable Cache

~~~redis
SET lab:cache:product:42 "{\"name\":\"Ballpoint Pen\"}" EX 60
GET lab:cache:product:42
TTL lab:cache:product:42
DEL lab:cache:product:42
GET lab:cache:product:42
~~~

**Question:** After `DEL`, is the real product lost from the system?

**Hint:** If the original resides in another database, no; the next request can reload the product and repopulate the cache. If there is no original source, the value has been lost and classifying it as a "cache" earlier was incorrect.

### Exercise B — Primary Data in Redis

~~~redis
HSET lab:profile:user:42 name "An" level "3"
HGETALL lab:profile:user:42
HINCRBY lab:profile:user:42 level 1
HGET lab:profile:user:42 level
~~~

**Question:** If Redis is the sole store for `level`, why do eviction policy and backups matter?

**Answer:** Losing the key loses the original state; it cannot be recovered via a cache miss. Durability, recovery methods, and resource limits must be defined.

### Exercise C — Pub/Sub Missing Messages While Offline

Terminal A:

~~~redis
SUBSCRIBE lab:news
~~~

Terminal B:

~~~redis
PUBLISH lab:news "update-1"
~~~

Disconnect the subscriber in terminal A, publish `update-2` from B, then re-subscribe. **Observation:** A does not automatically receive `update-2` from Pub/Sub history. This distinguishes it from event-retaining mechanisms.

### Exercise D — Stream Retaining Entries After Reading

~~~redis
XADD lab:events * type "OrderCreated" orderId "1001"
XRANGE lab:events - +
XRANGE lab:events - +
~~~

Both `XRANGE` calls read the same entry, because reading a stream **does not automatically delete entries**. Try creating a consumer group and observing ack:

~~~redis
XGROUP CREATE lab:events lab-workers 0
XREADGROUP GROUP lab-workers worker-1 STREAMS lab:events >
XPENDING lab:events lab-workers
~~~

Take the actual entry ID from `XREADGROUP`, then run:

~~~redis
XACK lab:events lab-workers <actual-ID>
XPENDING lab:events lab-workers
XRANGE lab:events - +
~~~

Replace `<actual-ID>` with the ID returned by Redis before running. After `XACK`, pending count decreases, yet the entry remains when calling `XRANGE`. Separate retention/trimming is needed to clean up the stream.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Redis runs in RAM so it is only a cache." | Redis is a data system with persistence and rich data structures; it can also serve as a primary database. |
| "Data with a TTL is definitely a cache." | TTL is just an expiration policy. A login session stored only in Redis can be primary data over the session lifecycle. |
| "Using Redis cache removes the need for an origin database." | If no other source can regenerate the data, Redis holds the origin and requires matching guarantees. |
| "Pub/Sub is equivalent to a replayable queue." | Pub/Sub does not save messages for absent subscribers and has no built-in ack/retry. |
| "Redis Streams guarantees exactly-once." | Consumer groups have ack/pending; business logic must design idempotency and recovery on duplicate delivery. |
| "`XACK` deletes the message from the Stream." | `XACK` confirms processing within a consumer group and normally does not delete entries from the stream. |
| "With RDB/AOF, Redis cannot lose writes." | Durability depends on configuration, crash windows, and failover; recovery must be tested. |
| "With Redis Cluster, every multi-key operation is atomic." | Multi-key operations have slot constraints; there are no arbitrary atomic transactions spanning multiple shards. |
| "Writing to the database and publishing to a stream are a single transaction." | Two separate operations leave a failure gap; use outbox/retry/idempotency when needed. |

## 17. Summary of Core Knowledge

Ask the right questions when designing a Redis key or stream:

- **Database:** "Is this authoritative data, and how is it recovered if lost?"
- **Cache:** "Where is the origin data, when does cache expire, and how do we prevent stale data?"
- **Message broker:** "Who receives the message, what if receivers are offline, and how do ack/retry/retention and idempotency work?"

All three roles can coexist in a single Redis architecture, but they do not share the same contract for durability, lifecycle, and delivery. Distinguishing them properly helps design appropriate keys and TTLs, choose String/Hash/Set/Sorted Set/Streams intentionally, determine persistence/replication/clustering needs, and build safe caching and event-processing pipelines when Java applications run multiple concurrent instances.
