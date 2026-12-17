# Identifying Read Patterns, Write Patterns, Data Scale, and Concurrent Users

Two systems with the same one million accounts can still require very different database architectures. An application storing HR records might have only a few hundred users during business hours, yet frequently JOIN multiple tables and require consistent transactions. A content platform might have hundreds of thousands of concurrent readers, mostly executing read queries where data can be cached. An event-logging system might have few direct users yet ingest tens of thousands of records per second.

Therefore, choosing a database solution must start from the **actual workload**: what the application reads, what it writes, how large and how fast the data grows, how many requests run concurrently, and how quickly the system must respond. Registered account counts or total row counts in individual tables are not enough to decide the DBMS type or server sizing.

This lesson belongs to the **Solution Selection** chapter of the **DATABASE_FUNDAMENTALS** module, connecting knowledge of database management systems, relational and non-relational models, tables, keys, constraints, SQL, transactions, indexes, and data store operations. The numbers in the examples are hypothetical to illustrate the analysis method, not default production configurations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Gather business requirements and describe the read/write workload of an application.
2. Distinguish point lookups, range queries, JOINs, searches, aggregations, and analytical processing.
3. Distinguish transactional writes, updates, deletes, upserts, append-only writes, and bulk loads.
4. Estimate current storage size, growth rate, retention, and auxiliary storage overhead.
5. Distinguish registered users, active users, concurrent requests, and DB connections.
6. Use Little's Law to estimate concurrency from throughput and processing time.
7. Compare relational, document, key-value, columnar, and specialized storage models.
8. Evaluate scale-up, read replicas, partitioning, sharding, and connection pooling based on workload.
9. Design measurements and benchmarks close to realistic data, queries, and load levels.

## 2. Start from the Workload, Not from Product Names

**Workload** is the set of operations an application executes against a DBMS over a period of time. A useful workload description needs to answer:

- Who or which service generates the requests?
- What are the read and write operations?
- How many rows and how many tables does each operation access?
- What are the average rate and peak load?
- How many requests execute concurrently?
- How large is the current data and how fast is it growing?
- How fresh do the results need to be?
- Which transactions must be atomic and consistent?
- What is the acceptable response time?
- When the DBMS goes down, how much data loss and downtime can the system tolerate?

Do not only ask "how many users?" or "how many GB are needed?". Translate the answers into query patterns, read/write rates, concurrency levels, data sizes, and service quality targets.

### 2.1. List Business Operations

Example for an online store:

| Business Operation | Common DB Operations | Characteristics to Determine |
|---|---|---|
| Browse product list | SELECT, filter, sort, paginate | Read frequency, caching, data freshness |
| View product details | SELECT by key, JOIN | Latency, number of relationships to read |
| Create order | Multi-table INSERT, inventory check | Transactions, locks, atomicity |
| Payment | Status UPDATE, transaction log write | Idempotency, consistency, audit |
| Update inventory | UPDATE on the same hot rows | Write contention, lock wait |
| Revenue report | Scan, JOIN, GROUP BY | Read volume, analytical load |
| Partner data import | Bulk insert or upsert | Batch size, write rate, duplicate handling |

Each business operation can generate multiple SQL statements. Identify the most important queries by frequency, total DB time consumed, and importance to users.

### 2.2. Distinguish Average Load and Peak Load

Average load helps estimate long-term operating costs. Peak load determines whether the system survives moments such as flash sales, order cutoffs, promotional campaigns, or the start of business hours.

A system averaging 100 requests/second that spikes to 1,500 requests/second for several minutes requires a different design than a system steady at 100 requests/second. Record all of:

- Average, p95, and peak throughput.
- Spike magnitude and peak duration.
- Read/write ratio by time of day.
- Background jobs, batches, and reports running concurrently with user traffic.

## 3. Identifying Data Read Patterns

Not every `SELECT` has the same cost. A query fetching a single row by primary key is vastly different from a query joining multiple tables or aggregating hundreds of millions of events.

### 3.1. Common Read Patterns

| Read Type | Example | Performance Factors |
|---|---|---|
| Point lookup | Fetch profile by `customer_id` | Index, cache hit, selectivity |
| Range scan | Orders within a date range | Key order, rows in range, partitioning |
| JOIN | Orders with customer and line details | Cardinality, indexes, join strategy, intermediate data |
| Sort and pagination | List of latest orders | Index supporting `ORDER BY`, `OFFSET`, page size |
| Search | Search content or keywords | Full-text index, inverted index, data breadth |
| Aggregate | Total monthly revenue | Rows scanned, grouping, memory and I/O |
| Analytical scan | Multi-year historical analysis | Columnar storage, partitioning, parallel scan |
| Read-after-write | Immediately read newly written data | Consistency and read target after write |

### 3.2. Key-Based Reads or Large Scans?

Transactional applications typically have many queries selecting a small group of rows by key. Proper indexes help the DBMS avoid full table scans.

Example:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = $1
ORDER BY created_at DESC
LIMIT 20;
```

This query can be supported by a composite B-tree index on `(customer_id, created_at DESC)`. However, an index is only helpful when the column order and actual predicates match; this must be confirmed with a query execution plan.

Conversely, reporting queries can read most of the data:

```sql
SELECT date_trunc('month', created_at) AS month,
       sum(total_amount) AS revenue
FROM orders
WHERE created_at >= $1
  AND created_at < $2
GROUP BY 1
ORDER BY 1;
```

For large reports, simply adding indexes may not solve scan and aggregation costs. Time-based partitioning, summary tables, materialized views, or an analytical data warehouse may be needed.

### 3.3. Determine Data Freshness Requirements

Ask the business stakeholders:

- After an update, must the user see the new data immediately?
- Can reports lag by 5 minutes, 1 hour, or one day?
- Is reading from a lagging replica acceptable?
- Must results remain consistent across an entire working session?

If a read query must immediately see a just-committed change, the read path must guarantee appropriate consistency. Asynchronous read replicas can return stale data for a period; caches can also hold stale results if invalidation is incorrect.

### 3.4. Measure Read Share by Cost

A ratio of 90% `SELECT` and 10% writes does not mean 90% of resources go to reads. A 30-second reporting query can consume more resources than thousands of point lookups.

Measure by:

- Call count.
- Total execution time.
- Average and p95/p99 time.
- Rows read/returned.
- Buffer hits/reads and I/O.
- CPU, memory, and lock consumption.

## 4. Identifying Data Write Patterns

Writing data includes multiple operation types with different characteristics. Distinguish:

### 4.1. Transactional INSERT

A business operation may `INSERT` into multiple tables within the same transaction. For example, creating an order may write the order header, order items, payment intent, and status history. Determine:

- Which rows must be written atomically?
- Are inventory or quota checks required?
- Do multiple transactions edit the same row concurrently?
- Which unique constraints and foreign keys must be maintained?
- What is the maximum acceptable commit latency?

### 4.2. UPDATE and DELETE

`UPDATE` can create contention if many requests modify the same hot row, such as inventory counts. `DELETE` can create dead tuples, WAL, and vacuum/compaction work.

Do not measure only the number of `UPDATE`/`DELETE` statements; measure the number of affected rows, key overlap, and transaction hold duration.

### 4.3. Upsert and Event Processing

Upsert combines insert and update on key conflict. It is convenient for data synchronization but can still cause contention on unique indexes if many workers write to the same key concurrently.

Append-only fits event logs or transaction histories when data is primarily newly added. However, historical queries, retention, partitioning, and compaction still need to be designed.

### 4.4. Bulk Load and Batch Writes

Loading millions of records differs from writing single rows from an API. Bulk loading can optimize throughput but requires controlling:

- Batch and transaction size.
- Duplicate checking, constraints, and load ordering.
- WAL, replication lag, and I/O resources.
- Ability to retry a batch without duplicating data.
- Impact on concurrently running user queries.

### 4.5. Write Hotspots and Contention

If every request updates the same summary counter row, a single key, or a single partition, the system can bottleneck even if overall CPU is not high. This is a write hotspot.

Consider:

- Reducing the number of updates to the same row.
- Batching updates together.
- Sharding counters or keys when they can be aggregated later.
- Using queues to throttle write rates.
- Redesigning transaction boundaries and lock granularity.

These options can increase complexity and latency; consistency requirements must be checked before making changes.

## 5. Read/Write Ratio and Workload Shape

Read/write ratio is a useful starting point, not the sole criterion.

| Workload | Characteristics | Design Directions to Consider |
|---|---|---|
| Read-heavy | Many read queries, few writes | Indexes, caches, read replicas, materialized views |
| Write-heavy | Many inserts/updates, frequent commits | Reduce redundant indexes, WAL/storage throughput, batching, and contention control |
| Balanced OLTP | Interleaved transactional reads and writes | Transactions, indexes, locks, pooling, and latency |
| Analytical / OLAP | Scanning and aggregating large data volumes | Columnar storage, warehouse, partitioning, parallel scans |
| Event/time-series | Continuous time-ordered writes, range queries | Append patterns, partitioning, retention, compression |
| Mixed / HTAP | Transactions and analytics running together | Workload isolation, replicas/CDC, or HTAP-capable platforms |

### 5.1. OLTP

OLTP (Online Transaction Processing) serves short business transactions, many users, and usually accesses a relatively small number of rows. Examples include creating orders, transitioning status, booking, and updating inventory.

Key considerations:

- Many concurrent transactions.
- p95/p99 latency.
- Locks, deadlocks, and atomicity.
- Indexes and query selectivity.
- Ability to guarantee consistency.

### 5.2. OLAP

OLAP (Online Analytical Processing) runs analytical queries, large row scans, JOINs, and aggregations. Examples include multi-year revenue reports or behavioral analysis.

Key considerations:

- Scan throughput and storage read speed.
- Data compression and columnar layout.
- Partitioning and parallel processing.
- Ability to run long queries without impacting OLTP.
- Frequency of analytical data updates.

### 5.3. Separating Analytical Read Workloads

If reporting queries slow down transactions, data can be sent to read replicas, analytical replicas, or a warehouse via CDC/ETL. This reduces resource contention on the primary, but adds:

- Data synchronization lag.
- Pipelines requiring monitoring and recovery.
- Storage and operational costs.
- Schema differences or transformation logic.

Only separate when load levels and business requirements prove it necessary. A small system can start with a single relational DB and well-tuned queries.

## 6. Estimating Data Scale

Scale is not just the current row count. You must know row size, indexes, growth rate, retention period, history, and number of copies.

### 6.1. Quantities to Gather

| Quantity | Question |
|---|---|
| Current row count | How many customers, orders, events? |
| Average row size | Are there long texts, JSON, images, or blobs? |
| Indexes | How many indexes and how wide are the keys? |
| Growth rate | How many rows or GB are added per day/month? |
| Retention | Is data kept for 30 days, 1 year, or longer? |
| Update/delete rate | Is data append-only or frequently modified? |
| Backup/WAL | How many backups and WAL archives must be kept? |
| Replicas/snapshots | How many copies exist and where are they located? |
| Query access rate | Does the working set fit in memory or must storage be read frequently? |

### 6.2. Estimating Logical Size

An initial estimate:

```text
Logical data size ≈ row count × average logical row size
Growth per period ≈ new rows per period × average logical row size
```

For example, an event table adds 2 million rows per day, with an average logical size of 500 bytes:

```text
2,000,000 × 500 bytes = 1,000,000,000 bytes/day
≈ 1 GB/day (decimal, before overhead)
```

If retained for 365 days, newly generated logical data is approximately 365 GB. This is not yet the storage capacity to provision: there is still row/page overhead, indexes, TOAST/compression, WAL, temporary files, free space, backups, and replicas.

### 6.3. Estimating Physical Size

Break it down into components rather than applying an arbitrary multiplier:

```text
Primary storage ≈
    heap/table files
  + index files
  + TOAST / large values
  + WAL headroom
  + temporary-workspace headroom
  + free-space and growth margin

Backup storage ≈
    retained base backups
  + retained WAL archives
  + snapshots / exported copies
```

Figures should be taken from sample data whose distribution is close to production. A JSON column averaging 500 bytes in a test environment can be much larger as real data evolves. Indexes can also represent a significant share, especially with long text keys or many indexes.

### 6.4. Retention Changes Total Size

If 1 GB of logical data is added daily and retained for 90 days, historical logical data approaches around 90 GB at steady write rates. If retention increases to 3 years, the scale is completely different.

Determine:

- Which data must stay online for frequent querying?
- Which data can be archived to cheaper storage?
- Which data must be purged after expiration?
- Does full history need to be queried or only aggregated summaries?
- Do backups and snapshots have separate retention policies?

### 6.5. Large Data with a Small Working Set

A database can hold many TB of history while the application typically accesses only the most recent 7 days of data. In that case, the working set and cacheability can matter more than total logical size.

Conversely, if queries hit the entire history randomly, cache hit rates are low and storage IOPS/latency becomes a major factor. Measure access distribution over time and keys.

## 7. Identifying User Counts and Concurrency Levels

Do not conflate these concepts:

- **Registered users:** total number of registered accounts.
- **Active users:** users with activity in a period such as a day or month.
- **Concurrent users:** number of users actively using the system at the same point in time.
- **Concurrent requests:** number of requests currently being processed simultaneously.
- **Concurrent DB operations:** number of DB operations currently running or waiting.
- **Open connections:** number of sessions/connections currently open to the DBMS.

One user can generate multiple requests, one request can call the DB multiple times, and one connection in a pool can be reused by many requests over time. Therefore, the number of accounts is not the number of connections to open.

### 7.1. From Users to Requests

To estimate load, ask:

1. How many users are active during peak hours?
2. What percentage are acting at the exact same moment?
3. How many requests per minute does each user generate?
4. How many DB operations does each request execute?
5. How long does a DB operation hold a connection?
6. Are there background jobs or service-to-service traffic?

For example, 20,000 logged-in users does not mean 20,000 people running queries simultaneously. If only 3% are active at the same moment, estimated concurrent users is 600; you still must measure the requests and DB operations generated by those 600 users.

### 7.2. Little's Law

Little's Law relates the average number of requests in a system, the incoming request rate, and the average time a request spends in the system:

```text
L = λ × W
```

Where:

- L: average number of requests currently in the system.
- λ: average arrival rate, e.g., requests/second.
- W: average time a request spends in the system, in seconds.

For example, an application sends 300 DB operations per second and each operation holds a connection for an average of 0.12 seconds:

```text
L = 300 operations/second × 0.12 second
  = 36 operations in flight on average
```

36 is an average under the given assumptions, not the final pool configuration. You must account for bursts, slow queries, multi-statement transactions, background tasks, and wait times. If latency rises, waiting operations can climb even if the request rate remains unchanged.

### 7.3. Pool Size Does Not Equal Concurrent Users

A pool of 40 connections does not mean only 40 users can be served. Many requests can be processed without needing the DB at the exact same time; a connection is borrowed during the DB-access portion of code and then returned.

Conversely, increasing the pool from 40 to 400 does not automatically make the DBMS faster. Many simultaneously executing sessions can increase context switching, memory usage, and lock contention, worsening latency.

Pool size should be based on:

- CPU, RAM, and I/O capacity of the DBMS.
- Number of queries that can run efficiently in parallel.
- Connection hold duration.
- Number of application instances and total pool size system-wide.
- Connections reserved for DBAs, background jobs, replication, and monitoring.
- `max_connections` limits and the need for a connection pooler.

### 7.4. Bursts and Queues

If 2,000 requests arrive nearly simultaneously while the DB only processes 100 operations concurrently with high efficiency, pools/queues will throttle the remainder. The system needs bounded wait timeouts and backpressure; if every request waits indefinitely, latency cascades and can cause mass timeouts.

## 8. Setting Performance Targets: Latency and Throughput

Two common metrics:

- **Latency:** time to complete a single request or query.
- **Throughput:** number of requests or transactions completed per unit of time.

A system with high throughput but excessively high p99 latency can still deliver a poor experience. A system with low latency at small loads that collapses at peak also fails requirements.

### 8.1. Use Percentiles Instead of Only Looking at Averages

| Metric | Meaning |
|---|---|
| p50 | Half of requests are faster than or equal to this level |
| p95 | 95% of requests are faster than or equal to this level |
| p99 | 99% of requests are faster than or equal to this level |
| Max | Slowest request in the measurement window; sensitive to outliers |

For example, an API has p50 = 40 ms, p95 = 180 ms, but p99 = 2.5 seconds. Averages or p50 fail to reveal the slow tail of requests.

### 8.2. Measure DB Time and Application Time Separately

A request can be slow because of:

- Waiting for a connection from the pool.
- Network or TLS wait.
- Lock wait.
- DBMS planning or executing the query.
- Driver receiving large result sets.
- Application processing data or calling external services.

Record timings per stage to determine whether the bottleneck is in the DBMS or the application layer.

## 9. Choosing a Database Model by Data Characteristics

No single model fits every workload. Compare by data structure, relationships, transactions, queries, consistency, and scalability.

| Model | Fits When | Considerations |
|---|---|---|
| Relational | Structured data, clear relationships, JOINs, constraints, and multi-table transactions | Schema design, indexes, contention, and scaling strategy |
| Document | Document-shaped records, flexible structure, typically read/written by aggregate | Cross-references, multi-document updates, and consistency |
| Key-value | Access mainly by key, caching, sessions, or simple state | Multi-attribute queries and complex relationships |
| Wide-column | Large-scale distributed writes/reads following defined access patterns | Partition key design, query model, and consistency |
| Columnar / analytical | Scanning many rows, aggregations, and analytics | Row-level transactional writes and frequent updates |
| Time-series | Time-stamped data, continuous writes, and time-range queries | Retention, downsampling, cardinality, and non-time queries |

### 9.1. When Is Relational a Reasonable Choice?

A relational DBMS is usually a good starting point when:

- Data has clear relationships such as customers, orders, products, and payments.
- Foreign keys, unique constraints, and integrity checks are needed.
- A business action updates multiple tables within a transaction.
- Queries require JOINs and flexible conditions.
- The team already has SQL and relational DBMS operational skills.

Do not choose NoSQL merely because you heard it "scales better". You must specify concrete access patterns, consistency, partitioning schemes, and operational costs.

### 9.2. When Do Specialized Models Pay Off?

A document store can fit JSON-like content whose structure changes frequently and is typically read as an aggregate. Key-value fits when most operations look up by key. Columnar warehouses fit large scanning and aggregation reports.

A system can use multiple storage types for different workloads, but each type adds synchronization pipelines, backups, access controls, and operational skills. Add technologies only when the benefits outweigh the complexity cost.

## 10. Choosing a Scaling Strategy

### 10.1. Scale-Up (Vertical Scaling)

Increase CPU, RAM, or storage performance on a single server.

Advantages:

- Simpler to deploy than sharding.
- No need to split data across multiple nodes.
- Keeps transaction and query models simpler.

Limits:

- Hardware costs rise non-linearly at higher tiers.
- Hard ceiling per machine/instance.
- Does not automatically solve query, locking, or data design issues.

### 10.2. Read Replicas

Read replicas can offload read queries when the workload tolerates reading lagging data. Check:

- Do queries tolerate stale reads?
- Is read-after-write needed within the same request?
- What is the maximum replication lag?
- Can reports run on a replica or warehouse?

Read replicas do not automatically split write load and do not replace backups.

### 10.3. Partitioning

Partitioning splits a logical table into physical parts by a key, such as by month. It can help manage retention, pruning, and queries over a data range.

Partitioning does not automatically make all queries faster. Queries need matching predicates so the planner can prune irrelevant partitions; partition keys and partition counts must be measured.

### 10.4. Sharding

Sharding distributes data across multiple nodes. It can scale storage/writes horizontally, but introduces complexity:

- Choosing a shard key and balancing data distribution.
- Avoiding hotspots or skewed shards.
- Cross-shard JOINs and transactions.
- Rebalancing as data grows.
- Backing up, restoring, and failing over individual shards.
- Query routing and handling data movement between shards.

Do not shard before measuring the actual limits of a single node, optimizing queries/indexes, and considering scale-up and partitioning.

## 11. Workload Analysis and Initial Estimation Example

Suppose a sales application has the following assumptions:

| Parameter | Assumed Value |
|---|---:|
| Registered accounts | 500,000 |
| Daily active users | 40,000 |
| Peak concurrent users | 1,200 |
| Peak application requests | 500 requests/second |
| Average DB operations per request | 1.6 |
| Read query share by call count | 85% |
| Write operation share by call count | 15% |
| Daily logical data growth | 3 GB |
| Online transactional data retention | 2 years |

These numbers are for illustration only; real values must be measured and call-count ratios distinguished from resource-consumption ratios.

### 11.1. Estimating DB Operation Rate

```text
Peak DB operations ≈
    peak application requests × DB operations per request

= 500 × 1.6
= 800 DB operations/second
```

This is an assumed peak average total. If a single request calls the DB in parallel, concurrent operations may be higher; if some requests are completely cached, lower. Separate query types and measure latency per group.

### 11.2. Estimating Logical Storage Size

```text
3 GB/day × 365 days × 2 years
= 2,190 GB
≈ 2.19 TB logical data
```

Physical capacity to provision is significantly larger or different depending on indexes, row overhead, TOAST, compression, WAL, temp space, free space, backups, and replicas. 2.19 TB cannot be used as the final volume size.

### 11.3. Analyzing Reads/Writes

85% reads by call count is not enough to decide on using read replicas. First determine:

- Are the 85% reads point lookups or large scan reports?
- Do the 15% writes update the same inventory rows?
- Do read queries require read-after-write?
- Do writes generate heavy WAL or large index updates?
- Can reports be offloaded to an analytical store?

If most reads are short point lookups, indexes/caching and one primary may serve well. If there are many large scan reports, isolating analytical workloads can be more effective than merely adding read replicas.

### 11.4. Estimating Concurrency via Little's Law

Assume 800 DB operations/second and an average connection hold time of 80 ms:

```text
Average DB operations in flight
= 800 × 0.080
= 64
```

64 is the assumed average number of operations currently in the system. Do not conclude the pool needs exactly 64 connections. Measure latency distributions, bursts, parallel queries, multi-statement transactions, and DBMS capacity when 64 operations run concurrently.

### 11.5. Initial Architectural Conclusion

With relational data for orders, payments, and inventory, a relational DBMS with transactions and constraints is a reasonable starting point to test. Before adding other technologies:

1. Optimize queries and indexes for the workload.
2. Measure CPU, RAM, storage, locks, and connection pools at peak load.
3. Test scale-up.
4. Move heavy reports to replicas/warehouses if they impact OLTP.
5. Partition or shard only when metrics prove it is necessary.

This is an architectural hypothesis to benchmark, not a final decision without production metrics.

## 12. Measuring Workload in PostgreSQL

### 12.1. Database Size

```sql
SELECT
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

Database size gives an overview. To find large tables and indexes:

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
    pg_size_pretty(pg_relation_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 20;
```

### 12.2. Count Connections by Application and State

```sql
SELECT
    application_name,
    state,
    count(*) AS connections
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY application_name, state
ORDER BY application_name, state;
```

Cross-check against the total pool across all instances. Long-running `idle in transaction` sessions should be investigated because they can hold snapshots or locks.

### 12.3. Observe Table Read/Write Activity

```sql
SELECT
    relname,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_tup_ins,
    n_tup_upd,
    n_tup_del
FROM pg_stat_user_tables
ORDER BY n_tup_ins + n_tup_upd + n_tup_del DESC
LIMIT 20;
```

These are cumulative statistics; you need to know the reset timestamp and observation window. A high `seq_scan` count is not inherently bad: sequential scans can be appropriate for small tables or queries reading most of a table.

### 12.4. Find Time-Consuming Queries

If the `pg_stat_statements` extension is enabled, you can inspect queries consuming high total execution time:

```sql
SELECT
    calls,
    round(total_exec_time::numeric, 2) AS total_ms,
    round(mean_exec_time::numeric, 2) AS mean_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    left(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Queries with high total time may run very frequently or be slow on each execution. Inspect both `calls`, `mean_exec_time`, row counts, and buffers; then use `EXPLAIN` to analyze specific queries.

### 12.5. Read Query Execution Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 123
ORDER BY created_at DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` executes the query. Run it only on appropriate data/environments; for write statements, it actually modifies data unless properly rolled back. Inspect estimated rows, actual rows, loops, buffers, and timings to spot statistical mismatches or inefficient scans.

## 13. Benchmarking Close to Reality

A good benchmark must reproduce the expected workload, data distribution, and concurrency level. A measurement that only runs a single `SELECT` on a small cached table cannot predict production performance.

### 13.1. Prepare the Data

- Data size close to target scale or reasonably extrapolatable.
- Value distributions, skew, hot keys, and NULL ratios close to real data.
- Indexes, constraints, partitions, and schema matching expected production.
- Dataset large enough not to fit entirely in cache if the production working set exceeds RAM.

### 13.2. Prepare the Query Mix

Create a workload with a realistic read/write mix including:

- Frequent point lookups.
- Range queries and pagination.
- Business JOINs.
- `INSERT`/`UPDATE`/`DELETE`.
- Multi-statement transactions.
- Heavy batches or reports.
- Concurrently running background tasks.

Do not measure only the fastest SQL statement; measure complete business flows.

### 13.3. Step Up Load Gradually

1. Run low background load to establish a baseline.
2. Increase client/request counts in steps.
3. Hold each step long enough for the system to stabilize.
4. Record throughput, p50/p95/p99, errors, and timeouts.
5. Monitor CPU, RAM, IOPS, cache, lock waits, connection waits, and WAL.
6. Identify the point where throughput stops rising while latency climbs sharply.
7. Repeat after changing indexes, pools, storage, or queries.

### 13.4. Test Durability and Recovery

Beyond speed, verify:

- DB restart or failover under load.
- Backup/restore at expected data sizes.
- Replication lag during peak hours.
- Behavior when pools exhaust or storage slows down.
- Ability to recover after a failed batch write.
- Data correctness after the benchmark concludes.

Do not benchmark by generating unbounded load on production. Use a staging environment or controlled test windows.

## 14. Solution Selection Decision Process

```mermaid
flowchart TD
    A["Gather business requirements"] --> B["Describe read and write patterns"]
    B --> C["Estimate data size and growth"]
    C --> D["Estimate users and concurrency"]
    D --> E["Define consistency, latency, availability"]
    E --> F["Select candidate DB models and architectures"]
    F --> G["Benchmark representative workload"]
    G --> H{"Meets targets at peak load?"}
    H -->|"Yes"| I["Evaluate cost and operability"]
    H -->|"No"| J["Find bottleneck and tune"]
    J --> G
    I --> K["Finalize design and monitoring plan"]
```

Follow this sequence:

1. Identify critical business flows and queries.
2. Measure read/write mix by call count and resource consumption.
3. Calculate current storage, growth, retention, and copies.
4. Estimate peak throughput and concurrency.
5. Define consistency, transaction, latency, RPO/RTO, and security requirements.
6. Select a few suitable candidate architectures—avoid evaluating too many products at once.
7. Benchmark with the same data, query mix, concurrency, and SLAs.
8. Compare performance, cost, backup/restore capability, team skills, and complexity.
9. Choose an option that can be operated long-term and set monitoring thresholds as load grows.

### 14.1. Option Comparison Table

| Criterion | Option A | Option B | Evaluation Method |
|---|---|---|---|
| Read latency p95/p99 | Measured | Measured | Compare against SLA |
| Write throughput | Measured | Measured | Does it meet peak? |
| Transaction/consistency | Match against requirements | Match against requirements | Does it protect business rules? |
| Storage and growth | Estimated/measured | Estimated/measured | Is there enough headroom? |
| Concurrency | Benchmarked | Benchmarked | Any queue/lock contention? |
| Backup/restore | Restore drill | Restore drill | Does it meet RPO/RTO? |
| Operations | Skills, monitoring, upgrades | Skills, monitoring, upgrades | Can the team maintain it? |
| Total cost | Infra + license + operations | Infra + license + operations | Calculate over lifecycle |

Do not score based on intuition like "NoSQL is faster than SQL". Assign weights according to real requirements and retain measurable evidence.

## 15. Common Mistakes

| Mistake | Why It Is Incorrect | Better Practice |
|---|---|---|
| Choosing a DB by trend | Not tied to query patterns and consistency | Describe the workload first |
| Using total accounts as connection count | Most accounts do not access simultaneously | Measure concurrent requests and DB operations |
| Looking only at SELECT/UPDATE ratio | Does not reflect per-query cost | Measure total time, rows, buffers, and I/O |
| Estimating storage by row count alone | Ignores indexes, WAL, temp, backups, and retention | Calculate by component |
| Benchmarking with small data | Cache and distributions differ from production | Use representative data and peak load |
| Increasing pool size to fix everything | Can overload the DB with too many sessions | Investigate pool waits, query latency, and locks |
| Adding read replicas without checking consistency | Can return stale data | Define read-after-write and replica lag |
| Sharding too early | Increases JOIN, transaction, and operational complexity | Optimize, scale up, and partition before needed |
| Measuring throughput only | Ignores p99 and errors under high load | Measure both latency percentiles and error rates |
| Ignoring background jobs | Batch load can compete for resources with APIs | Benchmark concurrent workloads |

## 16. Practice Exercises

### Exercise 1. Read or Write Heavy?

An application has 95% `SELECT` operations and 5% `UPDATE` operations. However, one reporting `SELECT` query scans 50 million rows every minute.

**Question:** Can you conclude the system is read-light? What else needs to be measured before choosing read replicas or a warehouse?

### Exercise 2. Data Storage Size

A system writes 800,000 events per day, with an average logical size of 700 bytes, and keeps them online for 180 days.

1. Estimate the logical size of the data over 180 days.
2. List at least five components that make actual physical storage differ from the logical figure.

### Exercise 3. User Counts and Connections

An application has 50,000 accounts, 5,000 daily active users, and 600 concurrent users at peak hours. Why should you not immediately configure a DB pool of 600 connections? What metrics need to be gathered?

### Exercise 4. Little's Law

A service generates 250 DB operations/second. Average connection hold time is 0.2 seconds.

1. Estimate the average number of operations in flight.
2. Why is this result not the final pool configuration?

### Exercise 5. Choosing a Storage Model

An order management system needs transactions across `order`, `order_items`, `inventory`, and `payment`; it also requires multi-year revenue reports.

Propose how to organize storage for transactional and analytical workloads. State the benefits and data synchronization costs.

### Exercise 6. Evaluating a Benchmark

A vendor reports a database achieves 100,000 `SELECT`/second in a benchmark, without stating dataset size, write ratio, p99, or client count.

List the information needed for the benchmark result to be usable in a solution selection decision.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** You cannot conclude solely from 95% `SELECT`. A reporting query scanning 50 million rows can consume most of the CPU/I/O and hurt OLTP. Measure calls, total/mean execution time, p95/p99, rows, buffers, I/O, run duration, overlap with peak hours, and acceptable data freshness. If reporting is heavy, a warehouse or analytical replica may fit better than a read replica sharing OLTP resources.

**Exercise 2.**

```text
800,000 × 700 bytes × 180
= 100,800,000,000 bytes
≈ 100.8 GB (decimal, logical)
```

Actual storage also depends on heap/page overhead, indexes, TOAST, WAL, temporary files, free space, compression, backups, snapshots, and replicas.

**Exercise 3.** Concurrent users do not mean all of them access the DB at the exact same moment. A request may not hit the DB or may hold a connection only briefly; an overly large pool can overload the DB. Measure requests/second, DB operations/request, connection hold time, pool wait, query latency, concurrent transactions, CPU/RAM/IOPS, lock wait, and total pool size across all instances.

**Exercise 4.**

```text
L = λ × W = 250 × 0.2 = 50 operations in flight
```

This is an assumed average. Consider bursts, p95/p99, parallel queries, multi-statement transactions, background jobs, and DBMS capacity before choosing pool size.

**Exercise 5.** Use a relational DBMS for `order`, `order_items`, `inventory`, and `payment` to guarantee transactions, foreign keys, and constraints. Stream data via CDC/ETL to a columnar analytical store or warehouse to run historical reports. In return, you must operate pipelines, handle lag, schema evolution, replay, and define how much reporting lag is acceptable.

**Exercise 6.** You need to know the `SELECT` type and query plan, schema/indexes, data size and distribution, cache state, concurrency/client count, read/write mix, transaction patterns, throughput and p50/p95/p99 latency, error/timeout rates, CPU/RAM/IOPS/network, run duration, warm-up, version/hardware, pool configuration, and measurement methodology. Benchmark with a workload representative of the planned system.

</details>

## 17. Summary

- DBMS selection starts from workload and business requirements, not from account counts or product names.
- Describe read patterns: point lookups, ranges, JOINs, searches, pagination, aggregates, and analytical scans.
- Describe write patterns: inserts, updates, deletes, upserts, append-only writes, batches, and contention levels.
- `SELECT`/write call ratios do not fully represent resource cost; measure execution time, rows, buffers, I/O, and locks.
- Capacity planning must account for logical data, indexes, TOAST, WAL, temp, free space, backups, snapshots, replicas, and retention.
- Registered users, active users, concurrent requests, DB operations, and open connections are distinct quantities.
- Little's Law helps estimate average concurrency from throughput and resource hold time, but does not replace peak-load benchmarking.
- Choose relational, document, key-value, wide-column, or columnar according to data structure, transactions, consistency, and access patterns.
- Scale-up, replicas, partitioning, and sharding carry both benefits and costs; apply them only when metrics prove they are necessary.
- Benchmarks must use production-like data, query mixes, concurrency, and conditions; measure throughput, latency percentiles, errors, and operability.

Before finalizing a solution, write a quantified workload specification: **what is read, what is written, how many times per second, how much data grows daily, how many concurrent DB operations run, and how fast queries must respond**. This description is the foundation for comparing architectures and verifying them through benchmarks.
