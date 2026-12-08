# Redis Limitations and When to Choose Other Technologies

Redis is a key–value data system operating primarily in memory, known for low latency and its String, Hash, Set, Sorted Set, List, and Streams structures. Redis also offers TTL, transactions, persistence mechanisms, replication, clustering, and client libraries for Java and many other languages. Thanks to this, Redis excels at caching, sessions, counters, rate limiting, leaderboards, and certain event-processing flows.

However, **high speed does not mean Redis is suitable for holding every kind of data**. Requirements such as low-cost long-term storage, multi-table transactions with complex constraints, analytical queries over large datasets, full-text search, or event logs requiring multi-day replay often lead to choosing different technologies.

This lesson belongs to the **Redis Overview** section of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its goal is to recognize Redis's practical boundaries, know when to introduce complementary technologies, and understand how to use Redis **alongside** other databases or processing systems in an architecture.

## 1. Identify Which Role Redis Holds

Before choosing technologies, distinguish three roles:

| Redis Role | Where Can Data Be Retrieved From? | What to Prioritize |
| --- | --- | --- |
| **Cache** | Origin database, another service, or recomputable logic | Low latency, TTL, eviction policy, cache misses |
| **Operational state** | Partially regenerable yet impacts user experience, e.g., active sessions or counters | Availability, TTL, acceptable data loss, restart behavior |
| **Primary data store** (*system of record*) | No other source holds the complete authoritative copy | Correctness, post-crash durability, backups, recovery, transaction and consistency limits |

Redis **can** serve as the primary data store in some products whose data model, consistency level, and risk profile fit. One should not conclude that all important data is forbidden from being stored in Redis. However, if Redis is used as the sole data source, you must verify that the design satisfies recovery, correctness, and operational requirements; access speed alone cannot substitute for that evaluation.

For example: displayed like counts can be incremented in Redis and reconciled periodically, whereas **completed payment history** normally needs to be recorded in a system with transactional and auditing guarantees meeting business requirements.

## 2. Memory, Data Size, and Cost Limits

### 2.1. Working Dataset Primarily Resides in RAM

In typical Redis deployments, the keyspace and data structures reside in RAM to serve requests. Enabling RDB or AOF enables state **recovery**, but does not turn Redis into a system that automatically pages cold data out to SSD and reads pieces back on demand.

Memory cost goes beyond the sum of value sizes:

- Key names, data types, pointers, and TTL metadata consume extra memory.
- Structures with large element counts incur overhead depending on internal encoding.
- Client connection buffers, replication buffers, and memory allocator overhead share resources.
- Snapshots and AOF rewrites can spike RAM, CPU, and I/O pressure; on systems using `fork`, modifying data while background tasks run also incurs *copy-on-write* memory cost.
- `used_memory` does not always equal actual resident RAM usage (`used_memory_rss`).

For example, if a system has hundreds of millions of records requiring multi-year history retention, total RAM and operational cost can become prohibitive even though individual Redis queries are fast. A disk-based database or object storage is usually better suited for large, infrequently accessed histories.

### 2.2. `maxmemory` Does Not Solve Everything

Redis supports memory limits and policies:

| Illustrative Policy | Behavior When Limit Reached | Points to Consider |
| --- | --- | --- |
| `noeviction` | Rejects certain write operations requiring extra memory | Suitable when silent data deletion is unacceptable, though apps must handle errors |
| `allkeys-lru` / `allkeys-lfu` | May evict keys based on approximated recency or access frequency | Often useful for regenerable caches |
| `volatile-ttl` | Considers only keys with TTL for eviction, prioritizing soonest-to-expire | May fail to free enough memory if few keys have expirations |

Eviction removes keys from the active dataset; it is **not** spilling keys to disk to read back later. If data is evicted without an alternate source, the application can lose that data.

Clustering distributes data across multiple nodes, but introduces data sharding, large-key imbalances, hot keys, network faults, and multi-machine overhead. Redis Cluster does not give any single key or node unlimited RAM.

**Consider another technology when:** datasets are very large, grow long-term, are mostly rarely accessed, and cost/GB matters more than ultra-low latency. Common alternatives include PostgreSQL/MySQL, Cassandra/DynamoDB depending on distribution needs, RocksDB/LevelDB for local embedded key–value storage, or object storage for files and object histories.

## 3. Persistence and Post-Failure Consistency Limits

Redis has two primary persistence mechanisms:

- **RDB:** saves point-in-time snapshots; updates after the latest snapshot can be lost in a crash.
- **AOF:** logs modifying operations and supports disk syncing under `appendfsync` policies like `everysec` or `always`. Protection increases with more frequent syncing at the cost of higher I/O.

It is vital to distinguish:

| Term | Question |
| --- | --- |
| **Acknowledgement** | Did the client receive a success reply from Redis? |
| **Durability** | Can the write still be recovered after power loss or a process crash? |
| **Replication** | Has a replica received the update from the primary node? |
| **Consistency** | Do nodes/clients observe state meeting the guarantee level the application needs? |

Standard Redis replication is **asynchronous**. When a primary fails, the replica elected to take over may not have received all recently acknowledged writes; failover can therefore lose some changes. The `WAIT` command can wait for a number of replicas to acknowledge receipt, yet **does not by itself turn Redis into a transactional consensus system guaranteeing zero data loss**. Durability on replica storage devices is also a separate concern.

Example: an API returns "payment succeeded" after writing status only to Redis. Immediately afterward, the primary loses power or fails over to a replica lacking the latest write. Without an independent durable data store and reconciliation, the payment state may fail to reflect the occurred transaction.

For financial data, inventory requiring strict transactional accuracy, audit logs, or legal records, evaluate a database with transactions and persistence policies meeting target RPO/RTO. Redis can accelerate reads or assist with locks/holds, provided **who is the final source of truth** is clearly defined.

## 4. Query, Relationship, and Data Constraint Limits

Redis core organizes data primarily by application-designed keys and structures. Retrieval works best when keys or target structures are already known. It does not deliver the same capabilities as an RDBMS for:

- Flexible SQL queries with `JOIN` across multiple relational tables.
- Foreign keys, `CHECK` constraints, relational schemas, and centrally enforced integrity.
- Multi-table transactions, secondary indexes, and complex query optimization driven by changing business needs.
- Grouping/filtering reports on ad hoc attributes not pre-structured as keys or lookup indexes.

For example, suppose an application needs to query: "Total revenue by province over three months, counting only partially refunded orders, grouped by product category and customer tier." In an RDBMS with an appropriate schema and indexes, this is expressed in SQL; in Redis core, it usually requires pre-maintaining many keys or computing separately in the application.

Redis provides `MULTI`/`EXEC`, `WATCH`, Lua scripts, and Redis Functions for appropriate atomic operations. However, Redis transactions are **not fully equivalent** to SQL transactions: a command failing during `EXEC` does not cause Redis to automatically roll back preceding commands that already executed. Multi-key operations in Redis Cluster are also subject to hash-slot constraints.

**Note on extensions:** ecosystems and modules such as Redis Query Engine/RediSearch or RedisJSON can add search, indexing, and JSON document operations. Thus, claiming "Redis cannot do text search" is overly absolute. Distinguish **Redis core** from extension capabilities, versions, licensing, memory costs, and practical deployment limits. When diverse relational queries are the focus, an RDBMS remains easier to manage.

## 5. Latency Limits with Large Commands and Skewed Data

Redis is very fast for many small operations, yet *not every* command always runs in constant time. Commands processing large element counts, oversized keys, or long-running scripts can cause blocking.

| Example | Risk | Consideration |
| --- | --- | --- |
| `KEYS *` on large datasets | Scans the entire keyspace and can stall Redis | Use batched `SCAN` when iterating; still account for total scan cost |
| `HGETALL` on oversized Hashes | Returns large payloads, increasing network, CPU, and latency | Read only needed fields or split data |
| `SMEMBERS` on huge Sets | Fetches every member and builds a large response | Use `SSCAN` to iterate incrementally |
| `LRANGE` fetching a very long List | Copies/transfers large data volumes | Limit ranges and paginate appropriately |
| Long-running Lua scripts / functions | Can block processing of other requests | Keep atomic operations short and bounded |
| A "hot" key | Even with sharding, one node bears most of the load | Evaluate load distribution, sharded counters/aggregations, or key redesign |

`SCAN` iterates incrementally without creating a consistent snapshot while the keyspace mutates; items can appear more than once or change mid-scan, so applications must handle that behavior.

When requirements demand reporting or scanning billions of records, use a system optimized for scans and columnar analytics such as ClickHouse, a data warehouse, or disk-based storage instead of forcing Redis into heavy scans outside its design goals.

## 6. Redis Streams, Pub/Sub, and Messaging System Limits

Redis has two distinct mechanisms:

**Pub/Sub** pushes messages to currently connected subscribers. When a subscriber disconnects, messages published in the interim are normally not retained for later retrieval; there is no built-in historical replay like a durable log.

**Streams** store records with IDs and support consumer groups, pending entries, and `XACK`. This is helpful for asynchronous tasks, work queues, and certain event pipelines. However, processing an entry and calling `XACK` does not automatically guarantee *exactly once* external side effects like database writes or sending emails. A worker can finish executing and fail before acking, causing redelivery; idempotency and deduplication mechanisms are needed.

| Need | Redis Can Suffice When | Consider Another Tool When |
| --- | --- | --- |
| Real-time signals | Subscribers only need events while online | Messages must be stored, replayed, and audited |
| Small-to-medium task queues | Volume, retention, and retry model are simple and bounded | Complex routing/ack/dead-letter/retries are core system needs |
| Event streaming | Streams and retention are relatively compact and fit in RAM | Need huge logs, long-term replay, many independent reader groups, and large partitioned throughput |

Tool selection examples:

- **RabbitMQ** is commonly evaluated when the focus is a message broker with queue-oriented routing, acknowledgments, retries, and dead-lettering.
- **Apache Kafka / Apache Pulsar** are commonly evaluated when the focus is a durable partitioned event log with multiple consumer groups and long-retention event replay.
- **Redis Streams** remains very effective when Redis is already in use, scale fits, and retention, deduplication, and recovery requirements are explicitly designed.

No tool automatically guarantees external side effects occur exactly once. For critical workflows, clearly define transaction boundaries, idempotency keys, retries, and failed-event handling.

## 7. Redis Cluster and Distributed Operations Limits

Redis Cluster distributes keys by **hash slot** across nodes. It addresses part of capacity scaling and availability, while introducing additional constraints:

1. **Multi-key commands:** in Cluster, many multi-key operations only work when keys share the same hash slot. *Hash tags* like `order:{501}:status` and `order:{501}:items` can co-locate related keys in one slot, though concentrating too much data in one slot creates hotspots.
2. **Failover:** replicas can lag behind primaries; on disconnects or role switches, some recent writes may be lost.
3. **Resharding:** when slots rebalance, clients must handle redirects (`MOVED`/`ASK`); connections and retries must be properly supported by the client.
4. **Large keys and collections:** a single key's contents are not automatically split across multiple nodes. An oversized collection or Stream still pressures the node owning its slot.
5. **Operational overhead:** multiple nodes raise monitoring demands for memory, networking, persistence, backups, security config, and recovery testing.

Thus, claiming "just add nodes and Redis solves every scale problem" is inaccurate. If the workload demands massive distributed durable data, cross-entity transactions, or flexible cross-shard queries, compare carefully against systems engineered specifically for those needs.

## 8. Cache Is Fast Yet Can Serve Data at the Wrong Time

When Redis serves as a cache, the primary challenges lie not in `GET` speed but in **keeping the cache aligned with the origin data source**:

- **Stale data:** origin data changed while the cache key still holds an old value.
- **Cache stampede:** many requests miss concurrently and hit the database together.
- **Hot key:** one key gets excessive traffic, overloading a single node.
- **Cache penetration:** repeated requests for nonexistent keys send useless queries straight to the database.
- **Unexpected eviction:** keys vanish before TTL when memory fills up and policy permits eviction.

A common pattern is **cache-aside**:

```mermaid
flowchart TD
    U["Client requests product"] --> A["Application"]
    A --> R{"GET cache:product:42"}
    R -->|Cache hit| OK["Return cached data"]
    R -->|Cache miss| DB[("Origin Database")]
    DB --> A2["App reads and transforms data"]
    A2 --> C["SET cache:product:42 EX 60"]
    C --> OK
    W["Update product"] --> Tx["Write DB and COMMIT"]
    Tx --> Del["Invalidate cache after commit"]
```

Example Redis commands at the caching step:

```redis
SET cache:product:42 '{"id":42,"name":"Desk","price":850000}' EX 60
GET cache:product:42
TTL cache:product:42
```

A 60-second TTL only bounds lifetime; it **does not guarantee fresh data** throughout those 60 seconds. When product prices change in the database, the application can delete the cache key after transaction commit or implement a more reliable invalidation mechanism. Cache deletion can fail; systems must either tolerate a staleness window or implement retries/outbox/versioning when high consistency is required.

In practice, if a stale result could corrupt payment decisions or inventory checks, never trust the cache as the final authority. Cache can be used to **display** expected values, while final transaction execution must re-verify against the authoritative data source.

## 9. Scenarios Usually Favoring Other Technologies

| Priority Workload | Alternatives to Evaluate | Why Redis Should Not Be the Sole Default |
| --- | --- | --- |
| Orders, payments, relational inventory with constraints | **PostgreSQL, MySQL**, or suitable RDBMS | Needs transactions, data constraints, SQL queries, and business recovery |
| Full-text search with language analysis, relevance ranking, multi-facets | **OpenSearch, Elasticsearch**, or dedicated search engine | Requires document indexing, search, and ranking pipelines; Redis core does not target this |
| Large analytical reports, historical scans, multi-dimensional aggregation | **ClickHouse**, data warehouse, OLAP system | Columnar analytics engines and disk storage suit large scans/aggregations better |
| Queues with complex routing/delivery and retry lifecycles | **RabbitMQ** or matching message broker | Needs specialized delivery, acknowledgment, and dead-letter handling |
| Event logs retained for days/months with repeated replay | **Kafka, Pulsar** | Designed around durable partitioned logs and retention |
| Very large-scale durable key–value via service APIs | **DynamoDB, Cassandra**, or distributed KV store | Different storage/partitioning model from in-memory keyspace; compare consistency and cost |
| Embedded single-process KV stored on SSD | **RocksDB, LevelDB** | Disk-based embedded storage engine with distinct sharing and operational trade-offs |
| Files, images, long-term archived blobs | **Object storage** like S3 or equivalent | Optimized for large objects, capacity, and long retention |
| Pure simple key–value caching | **Redis or Memcached** | If only non-persistent caching without advanced structures is needed, Memcached is worth comparing for simplicity and distribution model |

These are **guidelines by workload traits**, not speed rankings or claims that one product is universally superior. For instance, Redis can support search via extensions, and PostgreSQL also offers full-text search; a single system can simultaneously use PostgreSQL as its data source, Redis as cache, and OpenSearch as search index.

### Example A — E-Commerce System

**Needs:** fast product display, accurate inventory checkout, product search, and behavior tracking.

| Component | Role |
| --- | --- |
| PostgreSQL/MySQL | Stores products, orders, payments, and constrained inventory |
| Redis | Caches popular products, sessions, rate limits, temporary stats |
| Search engine (when needed) | Searches product titles, keywords, filters, and relevance |
| Kafka/RabbitMQ (when needed) | Distributes order events, sends emails, updates external systems |

For example, inventory decrement should be guarded inside a transactional source:

```sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42' AND available >= 1;

-- The application must verify that exactly 1 row was updated.
-- If not, ROLLBACK and report out of stock.
-- If updated, insert the order and related records within the same transaction.

COMMIT;
```

After commit, the application can update or invalidate the inventory cache key. A Redis command like `DECR stock:SKU-42` can be useful as a counter or temporary guard, but if PostgreSQL is the final source of truth, purchase decisions must obey PostgreSQL transactions.

### Example B — Game Leaderboard

**Needs:** continuous score updates, very fast top-100 reads, acceptable to recompute leaderboard from saved match results.

Redis with **Sorted Set** is a sensible choice:

```redis
ZADD leaderboard:season:7 1520 player:10
ZADD leaderboard:season:7 1830 player:11
ZREVRANGE leaderboard:season:7 0 9 WITHSCORES
```

If all scores live solely in Redis with no recovery source, rigorously evaluate persistence and backups. If match history is saved in a database, the leaderboard can be rebuilt if Redis loses data, accepting recovery time.

### Example C — Two-Year Access Log Analytics

**Needs:** query billions of time-series events, group by region, service, error type, and export reports.

Holding all records in Redis RAM is usually expensive and unsuited for historical scans. Redis can display error counters over recent minutes, while storing long-term events in object storage/search/OLAP per query and retention requirements.

## 10. Deciding with Measurable Criteria

Before picking Redis or an alternative, fill out these criteria for the **specific dataset** instead of labeling an entire system merely "fast" or "critical":

| Criterion | Practical Question | Signal That Another Technology Is Needed |
| --- | --- | --- |
| **Data source** | If Redis is lost, can every value be regenerated? | Unregenerable and data is legal/financial |
| **RPO** | How many seconds/minutes of data loss are tolerable at most? | Cannot tolerate losing any acknowledged update |
| **RTO** | How quickly must service resume after a crash? | Large dataset makes loading RDB/AOF into RAM too slow |
| **Capacity and growth** | How much RAM and overhead will the dataset take in 6–24 months? | Rapid growth where most data is rarely read |
| **Latency and throughput** | What are p95/p99 targets? Are there hot keys, big keys, or O(N) ops? | Large scans/mutations hog serving resources |
| **Query patterns** | Keys mostly known upfront or ad hoc joins/filters/aggregations? | Depends on complex queries and relational constraints |
| **Distribution** | Need multi-key operations across multiple shards? | Needs distributed transactions or complex cross-shard queries |
| **Messaging** | Need multi-day replay, complex routing, multi-stage retries? | Long-lived events or complex broker workflows |
| **Operational cost** | Who monitors RAM, persistence, failover, backups, and restore drills? | Lack of operational capability for risk-matched configs |

Metrics to check on a running Redis instance:

```bash
# Capacity and memory consumption
redis-cli INFO memory
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Assess persistence and replication health
redis-cli INFO persistence
redis-cli INFO replication

# Monitor command handling, latency, and hot keys
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

Never run full-dataset scan commands like `KEYS *` in large environments just to "test". Evaluate based on realistic load, value sizes, key structures, and actual application access patterns—not an isolated `PING` or `GET` benchmark.

### A Guiding Decision Tree

```mermaid
flowchart TD
    Start["Start with a data group / workload"] --> Q1{"Queries mostly by key, needing very fast access?"}
    Q1 -->|No| Alt["Evaluate RDBMS, Search, OLAP, or broker per query pattern"]
    Q1 -->|Yes| Q2{"Do dataset and overhead fit within RAM budget?"}
    Q2 -->|No| Disk["Evaluate disk-based storage or tiered architecture"]
    Q2 -->|Yes| Q3{"Regenerable or tolerant of a data-loss window?"}
    Q3 -->|Yes| Redis["Redis is a strong candidate: TTL, eviction, persistence as needed"]
    Q3 -->|No| Need["Design durable transactional primary source first"]
    Need --> Pair["Consider Redis as an acceleration layer alongside primary source"]
```

A decision tree is only a guide; final steps still require load testing, recovery drills, and verifying business conditions. When pairing Redis with a primary data source, clearly specify write flows, invalidation rules, and behavior when Redis is unavailable.

## 11. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Redis runs in RAM so it cannot persist data." | Redis has RDB/AOF and can recover, though durability depends on configuration and failure modes |
| "Enabling AOF guarantees every `OK` survives any failure." | `fsync` policy, system failures, and recovery processes still affect durability |
| "Having replicas means zero data loss." | Replication is typically asynchronous; failover can drop recent writes |
| "With Redis Cluster, every multi-key transaction works like a single node." | Multi-key ops in Cluster have hash-slot constraints; distribution adds failure modes |
| "TTL keeps cache always consistent with the database." | TTL bounds data age; it does not handle all origin updates automatically |
| "Every Redis command is O(1)." | Complexity varies by command, data structure, and element count |
| "Redis Stream means business processing is exactly once." | Typically requires idempotency and ack/retry management for external side effects |
| "Redis does not support any search." | Redis core focuses on key–value; extensions and versions can add search |
| "Redis should replace the database to make the system faster." | Redis works best complementing the database at identified bottlenecks |

## 12. Applied Exercises

**Exercise 1 — Technology selection.** A ticketing application has these components: frequently viewed events list, sold tickets, seat positions, online users list, and one-year access logs. Identify the primary data source, components suitable for Redis caching, risk levels if keys are lost, and where transactions are required.

**Exercise 2 — Incident evaluation.** A team runs Redis with `appendfsync everysec` and one replica. Immediately after the API returns success, the primary node crashes. Explain why the final update cannot be assumed durable, and state two measures to reduce risk matching business requirements.

**Exercise 3 — Cache review.** A product API reads Redis first, queries PostgreSQL on a cache miss, and caches results for 10 minutes. When a product changes price, what could cause customers to still see the old price? Propose invalidation policies, TTL, retries, and where the final price should be verified before checkout.

**Exercise 4 — Bottleneck diagnosis.** Redis shows steadily climbing `used_memory`, `SLOWLOG` records `HGETALL` commands returning large payloads, and one leaderboard receives heavy reads. Analyze how to identify big keys and hot keys, the impact of large payloads, and options for changing key structure or limiting returned data.

When presenting solutions, explain **which data must be accurate and durable**, **which data may be regenerated**, and **what happens if Redis is temporarily unavailable**. These three questions keep Redis in its proper role: excelling at fast key-based access while delegating deep transactions, archival storage, search, or analytics to specialized systems.
