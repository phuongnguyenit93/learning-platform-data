# Classifying Reads, Writes, Point Lookups, Range Scans, and Aggregations

Database performance is heavily influenced by the type of work the system must process. Two applications using the same DBMS, with tables of several million rows and the same queries per second, may still require completely different designs. An order-status lookup system typically performs many single-row reads; a reporting system reads millions of rows and then groups and sums them. An event-logging system may continuously append data; an inventory management system must update hot rows contended by many concurrent transactions.

In the **DATABASE_PERFORMANCE** module, the goal is to optimize performance based on load measurement, execution plans, statistics, and data access mechanisms. Therefore, before tuning SQL or creating indexes, you must accurately identify the workload: what the system reads and writes, via which access patterns, at what scale and frequency, and under what concurrency conditions.

This lesson classifies read, write, point lookup, range scan, and aggregation operations. These are common access patterns in both transactional and analytical systems. Classifying them helps predict resource consumption, understand why an index helps one query while hurting another, and build benchmarks representative of real load.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish read and write operations, while recognizing that a single SQL statement can combine multiple types of work.
- Identify point lookups, range scans, full scans, and aggregations from query predicates and execution plans.
- Explain how selectivity, cardinality, locality, working set, skew, and concurrency affect access cost.
- Compare read-heavy, write-heavy, and mixed workloads, and relate them to OLTP and OLAP.
- Evaluate the two-sided impact of indexes on read queries, write operations, memory, and storage.
- Collect a workload profile and validate changes using representative test loads.

## 1. What Is a Workload and Why Classify It?

A workload is the set of operations an application sends to the DBMS over a time period, along with their frequency, input data, concurrency level, and response-time requirements. A workload cannot be described solely by queries per second. You need to know query types, rows read or modified, bytes transferred, index accesses, transaction counts, commit rates, wait times, and parameter distributions.

For example, two systems both process 1,000 requests per second:

- System A performs 950 primary-key lookups, each returning one row, and 50 single-row updates.
- System B executes 20 reporting queries, each reading millions of rows and computing totals, along with hundreds of batch writes.

Requests per second alone do not reveal which system consumes more CPU, I/O, or memory. You must classify the work before forming optimization hypotheses.

A useful workload profile typically answers the following questions:

- What is the ratio of reads, writes, and mixed operations?
- Are read operations single-record lookups, range scans, large table scans, or data aggregations?
- Are write operations inserts, single-row updates, range updates, deletes, or upserts?
- How often does each type run, with how many rows and how many bytes?
- Are parameters evenly distributed or concentrated on a few hot keys?
- Does the accessed data fit in cache? How large is the working set?
- How many transactions run concurrently? Do they contend on the same rows, pages, index pages, or resources?
- What are the target p50, p95, p99 latencies and throughput?
- What consistency, ordering, durability, and batch completion-time requirements apply?

Workload classification is a step that describes reality. It does not produce a solution on its own; it helps identify the right evidence to collect and the criteria for evaluating solutions.

## 2. Reads and Writes: Two Fundamental Categories of Work

### 2.1. Read Operations

Read operations retrieve data for applications to display, evaluate conditions, compute values, or generate reports. In SQL, SELECT is the most common form, though not every SELECT has the same cost. A query may fetch one row by primary key, scan a time range, read an entire table, join multiple tables, or aggregate millions of rows.

Read cost depends on:

- Number of rows and pages that must be accessed.
- Number of columns fetched and the width of each row.
- Chosen access path: index seek, index scan, table scan, sequential scan, or bitmap access.
- Extent to which data is already present in the buffer cache.
- Cost of filtering, joining, sorting, and aggregating.
- Number of result rows that must be transmitted to the client.
- Lock, I/O, or other resource wait times under the DBMS's concurrency mechanism.

A query returning only one row can still be expensive if the DBMS must scan a lot of data to find it. Conversely, a query returning many rows can be efficient if it sequentially reads a suitable data region and processes it in a pipeline.

### 2.2. Write Operations

Write operations modify data state. Common categories include:

- INSERT: adding new records.
- UPDATE: modifying values of existing records.
- DELETE: removing records.
- UPSERT or MERGE: inserting if absent, or updating if already present; exact syntax and semantics depend on the DBMS.
- Batch write: performing multiple changes within a single transaction or group of operations.

Write cost is not merely writing data to the table. The DBMS may need to update multiple indexes, check constraints, maintain foreign keys, write to the transaction log or write-ahead log, flush data according to durability policies, and handle conflicts with other transactions.

A table with many indexes can make reads fast but adds extra work to every INSERT or UPDATE. If an updated column participates in multiple indexes, the DBMS may have to update the corresponding entries. With clustered indexes or specialized storage structures, updating a key can even trigger row movement or page splits.

### 2.3. Reads and Writes Are Not Strictly Separate

A business transaction typically combines multiple operations. For example, placing an order may:

1. Read product information.
2. Check inventory levels.
3. Update stock quantity.
4. Insert the order and order line items.
5. Write history or event records.
6. Commit all changes.

Total transaction cost and latency depend on both read and write operations, lock-holding duration, concurrency level, and how transaction boundaries are drawn. When analyzing, examine the entire business path rather than only the single SQL statement with the highest individual duration.

## 3. Point Lookup

### 3.1. Concept

A point lookup is an operation that finds one record or a very small number of records using a condition specifying a key value. For example, retrieving an order by `order_id` or looking up a user profile by `user_id`.

~~~sql
SELECT order_id, customer_id, status, total
FROM orders
WHERE order_id = 830154;
~~~

If `order_id` is the primary key or has a suitable index, the DBMS can usually navigate directly to the location containing the record. With a B-tree index, the search traverses branch pages down to a leaf page, then locates the corresponding row or key. The number of steps typically grows slowly with the number of index entries.

Point lookups usually exhibit these characteristics:

- The filter predicate is an equality comparison on a primary key or unique key.
- Expected result row count is very small.
- Latency per lookup matters, especially when an endpoint invokes it repeatedly.
- Frequency can be very high, so even a small per-call cost generates substantial load.
- If key accesses are concentrated, certain pages or rows can become hot spots.

### 3.2. Indexes and Coverage

An index suited for a point lookup helps the DBMS locate records quickly. If the query only needs columns already present in the index, the DBMS can avoid an extra table lookup under conditions supported by the system. This capability is commonly called a covering index or index-only access, depending on the DBMS.

For example, if an application frequently looks up orders by `order_id` and only retrieves `status`, a covering index might be considered. However, if `order_id` is already the primary key and rows are narrow, adding a separate index just to include `status` may waste space and increase write cost. Always check the execution plan and measure impact before deciding.

### 3.3. Point Lookups Are Not Always Cheap

A key-based lookup can still be slow in the following cases:

- No suitable index exists, forcing the DBMS to scan many rows.
- Data types or expressions prevent the predicate from matching the index organization.
- The query fetches many columns outside the index, leading to extra table accesses.
- Accessed keys are widely scattered, increasing cache misses and I/O.
- Multiple transactions update the same hot row, creating lock contention.
- The application executes N+1 queries: one query fetches a list and then triggers a point lookup for each item.
- Connection pooling, network latency, or client-side result processing accounts for most of the time.

An endpoint issuing 500 sequential point lookups can be slower than a single batched query, even if each individual point lookup is very fast. In such cases, inspect round-trip counts, batching, and query design.

## 4. Range Scan

### 4.1. Concept

A range scan retrieves all records whose keys fall within an interval or satisfy an ordering condition. For example, fetching orders within a time period or transactions with amounts between two thresholds.

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at;
~~~

With a B-tree index on `created_at`, the DBMS can locate the start of the interval and then read matching entries sequentially until the end of the range. This approach is usually efficient when the range selects a small or moderate fraction of the data and the index order supports the query.

### 4.2. Selectivity and Range Size

Selectivity describes the fraction of data matching a condition. A predicate selecting 0.1% of rows has high selectivity in the sense that it filters out most of the data; a predicate selecting 80% of rows has low selectivity. Terminology usage can vary across documentation, so state the selected row percentage explicitly during discussions.

For example, if a table has 10 million orders:

- Querying a single `order_id` may return 1 row.
- Querying orders within one hour may return 2,000 rows.
- Querying orders within one year may return 9 million rows.

All three use predicates on `created_at` (or keys), yet their data volumes differ vastly. When the range is small, an index range scan is usually beneficial. When the range covers most of the table, a sequential scan can be cheaper than traversing the index and performing table lookups for every row.

There is no fixed selectivity threshold applicable to every system. The crossover point between index access and table scan depends on row size, physical ordering, cache, storage, number of columns fetched, statistics, and the optimizer's cost estimates.

### 4.3. Column Order in Composite Indexes

In a composite B-tree index, column order determines which predicates can pinpoint a contiguous key region effectively. An index on `(customer_id, created_at)` typically fits queries filtering `customer_id` by equality and scanning a `created_at` range for that customer.

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-08 00:00:00'
ORDER BY created_at;
~~~

An index with `customer_id` preceding `created_at` can support this query pattern because the equality predicate narrows down a customer group, and the range predicate then scans timestamps within that group. If the workload mainly filters by time range across all customers, a different column order may be more appropriate. Decisions must be based on the actual query workload rather than a single isolated SQL statement.

### 4.4. Range Scans, Pagination, and Large Datasets

Reading a large range can consume significant I/O, memory, and bandwidth. During pagination, a large `OFFSET` can force the DBMS to read and discard many rows before returning the next page. For large datasets with a deterministic order, keyset pagination is often more suitable:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE (created_at, order_id) > (TIMESTAMP '2026-11-01 10:00:00', 830154)
ORDER BY created_at, order_id
LIMIT 100;
~~~

This is a PostgreSQL syntax example using tuple comparison; other DBMSs may require writing an equivalent condition with `AND`/`OR`. The sort key pair must produce a deterministic order, typically combining a timestamp column and a unique key to break ties among rows with the same timestamp.

Range scans also appear in batch processing, old-data purging, log reading, and ETL. If a job scans a large range, evaluate its completion time, data read volume, cache impact on interactive workloads, and the possibility of splitting work by partition or key range.

## 5. Full Table Scans and Large-Data Scans

A full table scan reads most or all of a table. The operator name in execution plans varies by DBMS, such as sequential scan or table scan. A full scan is not inherently bad.

It can be a reasonable choice when:

- The table is small and resides in cache.
- The query needs most of the rows.
- Sequential reading is more efficient than many random accesses.
- An aggregation query must process most of the data.
- No index is selective enough to reduce read volume.

A full scan becomes problematic when a query that should only need a few rows must read millions of rows due to a missing index or a predicate unable to use an appropriate access path. Running it frequently can also create I/O pressure and evict other useful pages from cache.

When you see a scan in an execution plan, inspect `actual rows`, pages read, rows discarded by filters, table size, and the percentage of data required. Do not draw conclusions solely from the operator name.

## 6. Aggregation Operations

### 6.1. Concept

Aggregation reduces many rows into one or more summary values. Common functions include `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`. `GROUP BY` partitions data into groups and computes results for each group.

~~~sql
SELECT customer_id,
       COUNT(*) AS order_count,
       SUM(total) AS revenue
FROM orders
WHERE created_at >= DATE '2026-11-01'
  AND created_at <  DATE '2026-12-01'
GROUP BY customer_id;
~~~

This query must read rows within the time range, group them by `customer_id`, and compute order count and revenue. Even if the result has only a few thousand rows, the input may contain millions of rows. Therefore, a small result size does not imply a low query cost.

### 6.2. Ways to Execute Aggregation

Depending on the DBMS and execution plan, aggregation can be performed in several ways:

- **Hash aggregate:** uses a hash structure to maintain aggregate state for each group. Usually useful when input data is not ordered by the grouping key. If the number of groups is large or memory is insufficient, temporary disk spills may occur.
- **Sort aggregate / stream aggregate:** sorts or leverages input already ordered by the grouping key, then aggregates consecutive groups. This avoids large hash tables, though sort cost can be significant if the input is unsorted.
- **Scalar aggregate:** aggregates the entire input set into a single result, such as `COUNT(*)` without `GROUP BY`.

Which algorithm the optimizer picks depends on estimated row count, group count, data ordering, statistics, memory, and parallelization capabilities.

### 6.3. Factors That Make Aggregation Expensive

- Large input because filtering happens too late.
- Many distinct groups causing large hash structures.
- Skewed grouping keys or inaccurate statistics.
- Sorting having to process large datasets or spill to storage.
- The query reading unnecessary wide columns.
- `GROUP BY` or `DISTINCT` applied on high-cardinality data.
- Multiple concurrent reporting queries competing for CPU, memory, and I/O.

Ways to improve this include filtering data before aggregating, reducing columns read, using indexes that support ordering or filter predicates, partitioning data, or maintaining summary tables/materialized views when the business accepts scheduled or specifically triggered aggregate updates. Each approach carries its own maintenance cost and consistency requirements.

### 6.4. Aggregation and Analytical Workloads

Large aggregation queries frequently appear in OLAP or reporting workloads. They may run longer, read substantial data, and leverage parallel processing. OLTP workloads, by contrast, typically prioritize short transactions, few-row accesses, and low latency.

Both workload types may run on the same system. A reporting query scanning an entire table can compete for I/O with point lookups serving APIs. Consider run scheduling, read replicas, partitioning, dedicated resources, or an analytical architecture if measurements show significant interference.

## 7. Common Write Patterns

### 7.1. Inserts and Sequential Appends

`INSERT` adds new rows. For event or log tables, data may be written primarily in time order and often increases along a sequential key. This pattern can favor sequential writes, though you still need to watch index count, transaction logs, pagination/page organization, and concurrency levels.

~~~sql
INSERT INTO events (event_id, occurred_at, event_type, payload)
VALUES (91001, CURRENT_TIMESTAMP, 'ORDER_CREATED', '{"orderId":830154}');
~~~

If `event_id` increases sequentially, many transactions may write near the end of the B-tree index simultaneously. Some DBMSs or configurations can exhibit last-page contention. Solutions depend on the storage engine and DBMS; you may need to examine locking strategies, partitioning, key-generation schemes, and wait metrics before making changes.

### 7.2. Point Updates and Deletes

Updating or deleting a single row by key can usually use an index to locate the target:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501;
~~~

Even though it modifies only one row, this operation can wait on locks if many transactions update product 501 concurrently. This is an example of a hot row. Increasing connection counts or worker counts will not resolve logical contention on the same row.

If an update modifies a column present in multiple indexes, the DBMS may have to maintain those indexes. Under MVCC, some DBMSs create a new row version instead of overwriting in place, later requiring cleanup of old versions. Thus, update cost depends on table structure, indexes, concurrency mechanisms, and update rate.

### 7.3. Range Updates and Deletes

A single `UPDATE` or `DELETE` statement can affect thousands or millions of rows:

~~~sql
UPDATE orders
SET archive_flag = TRUE
WHERE created_at < DATE '2024-01-01'
  AND status = 'CANCELLED';
~~~

This is a range write workload. The DBMS must identify the matching row set, lock or version those rows, update table data and affected indexes, write logs, and enforce constraints. Overly large transactions can hold locks for a long time, generate massive log volume, increase replication lag, or complicate rollback and recovery.

If business rules permit, split the work into smaller batches by key or partition, commit per batch, and track progress. Consider atomicity: batching means the entire job is no longer guaranteed within a single transaction. You must design resumption, retry, and error handling so data is neither missed nor processed twice.

### 7.4. Upserts and Batch Writes

Upsert combines an existence check with an insert or update. It is useful for data synchronization, event ingestion, or handling records with natural keys. However, upserts still must check uniqueness conflicts, maintain indexes, and can create contention when multiple sessions write the same key.

Batch writes reduce round trips and can boost throughput, but overly large batches increase memory usage, log volume, transaction duration, and rollback scope. Batch size should be tuned via measurement against latency, throughput, record size, protocol limits, and concurrent load.

## 8. Comparing Read-Heavy, Write-Heavy, and Mixed Workloads

| Characteristic | Read-Heavy | Write-Heavy | Mixed |
|---|---|---|---|
| Typical operations | Point lookups, range scans, reporting | Inserts, updates, deletes, upserts | Read-check-then-write, business transactions |
| Sensitive resources | Cache, read I/O, CPU, network | Log I/O, write IOPS, index maintenance, locks | Both read/write, contention, and transactions |
| Role of indexes | Reduces data read, supports ordering | Increases maintenance cost on writes | Balances read gains against write costs |
| Prominent risks | Large scans, cache misses, over-fetching | Log growth, hot rows, lock waits, index bloat | Reads and writes contending on the same data |
| Key metrics | Rows/bytes read, cache hit, latency | Rows written, log bytes, commit latency | Per-transaction latency, waits, throughput |

There is no single optimal configuration across all three categories. A read-heavy system can tolerate extra indexes to speed up queries if storage and write overhead are low. A write-heavy ingestion system must limit redundant indexes and optimize batch writes. A mixed system must evaluate the impact of every change on both read and write queries.

## 9. OLTP and OLAP: Two Common Workload Archetypes

### 9.1. OLTP

Online Transaction Processing (OLTP) handles short business transactions, typically with many concurrent users. Common operations include point lookups, inserts, updates, or small range scans. Requirements usually emphasize low latency, consistency, high transaction concurrency, and durability.

Examples: logging in, viewing order details, booking tickets, updating inventory, and recording payments.

An OLTP workload can achieve high transactions per second even though each transaction reads or modifies only a few rows. Metrics to watch include p95/p99 latency, transaction throughput, lock waits, deadlocks, connection pool usage, log flushes, and average rows read/written.

### 9.2. OLAP

Online Analytical Processing (OLAP) focuses on analytical queries, reading large data volumes, multi-source joins, sorting, and aggregation. A single query may run longer while processing millions or billions of rows. Goals typically center on analytical throughput and report completion time.

Examples: monthly revenue, customer behavior analysis, conversion rates, inventory reports, and service usage trends.

OLAP workloads are typically sensitive to scan throughput, CPU, memory for hashing/sorting, sequential I/O, and parallelism. If co-located with OLTP, analytical queries can impact shared caches and resources.

### 9.3. Real-World Systems Are Often Hybrid

The OLTP/OLAP boundary is not always absolute. An operational system may run near-real-time dashboards on transactional data, or have short reporting queries interleaved with many point lookups. Classify based on the actual behavior of each query group and measure interference across the remaining groups.

## 10. Workload Properties That Alter Cost

### 10.1. Frequency and Throughput

A query taking 20 ms that runs 10 times per minute may matter less than a query taking 2 ms that runs 20,000 times per second. When prioritizing optimization, consider total resource consumption time, frequency, throughput, and impact on p95/p99.

You can estimate total DBMS time spent on a query group by multiplying execution count by average time, though this calculation is only an initial indicator. Query times can overlap under concurrency; examine CPU time, I/O, and system metrics to assess actual load.

### 10.2. Cardinality and Selectivity

Cardinality is the number of elements or rows in a dataset or intermediate result. Selectivity reflects how much a filter predicate narrows down the data. Both properties influence choices of scans, index access, joins, and aggregations.

Inaccurate statistics can cause the optimizer to misestimate cardinality. When `actual rows` diverges significantly from `estimated rows`, inspect statistics, data distribution, inter-column correlations, and parameter values.

### 10.3. Data Skew and Hot Keys

Data can be unevenly distributed. For instance, one large customer might account for 40% of orders while most customers have only a few. A status value like `ACTIVE` might appear in 95% of rows, while a rare status makes up 0.01%.

Skew causes the same query pattern to have different costs depending on parameters. It can also create hot keys: multiple concurrent sessions accessing or updating the same key. Measure parameter distributions and group queries by representative values instead of benchmarking only one average value.

### 10.4. Locality and Working Set

Locality describes the degree of repeated access to the same or nearby data regions. The working set is the subset of data a workload actively needs over a given time window.

If the working set fits comfortably in the buffer cache, many reads can be served from RAM. If the working set exceeds cache size or accesses are scattered, cache misses and I/O can climb. A benchmark repeating the same few keys can produce overly optimistic results because data stays hot in cache, whereas production accesses many diverse keys.

### 10.5. Concurrency and Burstiness

Concurrency is the number of operations or transactions executing simultaneously. Burstiness describes load arriving in spikes rather than smoothly. A system with low average throughput can still overload during peak bursts.

As concurrency rises, CPU, I/O, memory, connections, and locks become shared contended resources. Wait times can rise sharply near saturation. Therefore, benchmark across multiple concurrency levels and track both throughput and latency. Increasing concurrency without increasing throughput while p95/p99 degrades is a sign to investigate the saturation point.

### 10.6. Time-Varying Working Sets

Recent data may be accessed far more frequently than older data; access patterns can also shift by hour, day, or season. For example, a ticketing system concentrates on events about to go on sale, while an accounting system sees load spikes at month-end. Benchmarks must reflect cycles and data distributions meaningful to the deployment environment.

## 11. Impact of Indexes on Each Workload Type

An index is an auxiliary structure helping the DBMS locate data, but every index incurs creation, storage, and maintenance costs.

| Access Pattern | Potential Index Benefit | Cost or Limitation |
|---|---|---|
| Point lookup | Fast lookup by key | Maintaining entries on data changes; extra table access if index is non-covering |
| Range scan | Locating start point and reading contiguous keys | Too wide a range can make table scan cheaper |
| Key-based sort | Can supply data in sorted order | Column order and sort direction must align |
| Aggregation | Can reduce data read or support group ordering | Does not eliminate processing cost when aggregating many rows |
| Insert | Indexes support post-write queries | Every index must be updated; can trigger page splits or contention |
| Update | Can speed up locating rows to modify | Changing key/indexed columns triggers maintenance work |
| Delete | Can quickly locate rows to remove | Must delete or mark entries across affected indexes |

A read-heavy workload with infrequent data changes can tolerate more indexes. A write-heavy workload requires carefully scrutinizing index count and width. A composite index designed for multiple queries can outperform several single-column indexes, provided actual filter and sort patterns align.

Before adding an index, check:

1. Which queries will improve and how frequently they run.
2. Current execution plans and actual data volume read.
3. Selectivity and column order matching the predicates.
4. Whether existing indexes can already serve the query.
5. Additional storage footprint and increased `INSERT`, `UPDATE`, `DELETE` cost.
6. Impact on cache, index build time, and concurrent activity.
7. Before/after measurement results on a representative workload.

## 12. Building a Workload Profile from Measured Data

A solid workload profile helps engineering teams prioritize the right work items. Data can be organized by normalized query pattern (query fingerprint), endpoint, or business transaction.

### 12.1. Grouping Queries

Group SQL statements sharing the same structure despite differing parameter values into one group. For each group, record:

- Execution count during the measurement window.
- Mean duration and p50/p95/p99.
- Total CPU time or equivalent resource metrics if provided by the DBMS.
- Rows and pages read, and rows returned.
- Rows inserted, updated, or deleted.
- Log bytes and commit duration where relevant.
- Wait events, lock waits, or deadlocks.
- Execution plans and representative parameter values.

Do not record sensitive user values in analysis logs unnecessarily; use fingerprints, classifications, or anonymized data.

### 12.2. Behavioral Classification

Example workload profile table:

| Group | Operation Pattern | Frequency | Data per Call | Latency Metrics to Watch |
|---|---|---:|---:|---|
| Order lookup | Point lookup by `order_id` | Very high | 1-2 rows | p95/p99 |
| Customer history | Range scan by `customer_id` and time | High | Several hundred rows | p95 and bytes returned |
| Revenue dashboard | Filter + group + aggregate | Low to moderate | Millions of input rows | Completion time, CPU, I/O |
| Inventory update | Point update on `product_id` | High | 1 row | Lock wait, commit latency |
| Event storage | Batch insert | High in bursts | Hundreds to thousands of rows | Throughput, log I/O |

The frequency levels in the table only illustrate how to classify. When building a real profile, replace them with measurements from production or reliable load tests.

### 12.3. Identifying Critical Queries

Do not pick only the query with the highest single-run duration. Look at total impact:

- A very slow query that runs rarely may impact only a few background tasks.
- A fast query running continuously can consume most of the CPU or I/O.
- A query with very high p99 can degrade experience for a subset of users despite a good average.
- A write query may have short SQL execution time yet hold locks long due to a broad transaction.
- A reporting query may slow down another OLTP group due to resource contention.

Prioritize based on business impact, resource consumption, latency percentiles, and change risk.

## 13. Designing a Representative Benchmark

A benchmark is meaningful only when it simulates the right types of work and data distribution under evaluation.

### Step 1: Select Query Groups

Choose groups representing significant shares of execution count, CPU, I/O, latency, or business impact. Include both read and write operations in the benchmark suite if production has both.

### Step 2: Prepare Data and Distribution

Test data needs scale, key distributions, NULL ratios, skew, and inter-table relationships close to the target environment. Using a few thousand uniform rows to simulate a tens-of-millions-row skewed table is usually insufficient.

### Step 3: Simulate Parameters

Choose parameters following realistic distributions: common keys, rare keys, narrow/wide time ranges, and value groups with varying selectivity. Do not run only one easy parameter.

### Step 4: Simulate Concurrency and Bursts

Gradually increase concurrent clients or transactions. Include load spikes if production experiences traffic bursts. Measure both response time and throughput at each level.

### Step 5: Control Cache and System State

Distinguish warm cache from cold cache; maintain comparable test conditions. Record DBMS version, configuration, statistics, index state, data size, and machine resources.

### Step 6: Measure Reads, Writes, and Transactions

For reads, measure rows/bytes read, logical/physical reads, CPU, and latency. For writes, measure rows written, log bytes, commit latency, lock waits, and index impact. For mixed transactions, measure full transaction completion time and error/retry rates.

### Step 7: Compare Before and After

Execute multiple runs, use percentiles and throughput, and verify result correctness. A change may improve point lookups while slowing down range scans or inserts; evaluate the entire workload.

## 14. Practical Example: E-Commerce System

Suppose an e-commerce system has the following workflows:

- Customers open the order details page.
- Customers view their 90-day order history.
- Staff view daily revenue by store.
- Customers place orders and the system decrements inventory.
- A background service records shipping events.

These can be classified as:

| Workflow | Read/Write Type | Access Pattern | Metrics to Watch |
|---|---|---|---|
| Open order details | Read | Point lookup | Latency, index access, cache hit |
| View 90-day history | Read | Range scan | Rows read, range selectivity, bytes |
| Revenue report | Read | Aggregation | CPU, memory, sort/hash spill, scan volume |
| Place order | Read + write | Point lookup and point update/insert | Transaction latency, lock wait, commit |
| Record shipping events | Write | Batch insert | Throughput, log I/O, index maintenance |

An index change might improve order history queries while increasing the cost of storing events if the table gains an extra index. A large aggregation report might slow down lookup APIs if they share cache, CPU, and I/O. A best-selling product can become a hot row when many concurrent orders decrement stock.

The proper investigation method is to measure each workflow group as well as cross-group interference. For example, while the dashboard runs, compare lookup API p95/p99 against periods when the dashboard is idle; observe I/O, CPU, cache, and wait events. Looking only at the dashboard's own runtime can miss its impact on interactive users.

## 15. Common Mistakes When Classifying Workloads

**Looking only at SELECT/INSERT/UPDATE/DELETE ratios.** Statement ratios do not indicate data volume. A `SELECT` can read one row or an entire table; an `UPDATE` can modify one row or millions of rows.

**Assuming every SELECT is a lightweight read.** Wide range scans, large joins, and aggregations can consume heavy CPU, memory, and I/O.

**Treating all write operations alike.** Append inserts, hot-row updates, and range deletes have vastly different cost and contention mechanics.

**Benchmarking with a single parameter value.** Skewed data and hot keys cause costs to vary widely across parameters.

**Using small and uniform data.** This setup often makes caches and indexes appear more effective than in reality while masking cardinality misestimates.

**Measuring only average throughput.** p95/p99 can degrade as concurrency rises even while average throughput still ticks upward slightly.

**Optimizing one query while ignoring the rest of the workload.** Indexes, memory tuning, and transaction changes ripple across other query groups.

**Assuming full scans must always be eliminated.** Sequential scans can be the most efficient approach when a query needs most of the data.

## 16. Workload Classification and Evaluation Checklist

- [ ] Have SQL statements been grouped by fingerprint or business workflow?
- [ ] Has each group been classified as read, write, or mixed?
- [ ] Have point lookups, range scans, full scans, and aggregations been identified?
- [ ] Have execution counts, rows/bytes read, rows written, and returned results been recorded?
- [ ] Have selectivity, cardinality, skew, and representative parameters been examined?
- [ ] Have working set, locality, and cache state been identified?
- [ ] Have concurrency, burstiness, lock waits, and transaction durations been measured?
- [ ] Has index maintenance cost on `INSERT`/`UPDATE`/`DELETE` been evaluated?
- [ ] Has benchmarking been performed with production-like data and load?
- [ ] Have latency percentiles, throughput, resources, and correctness been compared before and after?

## Conclusion

Workload classification is the foundation for understanding what work the DBMS is performing and why a change can improve one query group while slowing down another. Point lookups focus on finding a small number of rows; range scans read a key interval; full scans read most of the data; aggregations process many rows to produce summary results. Write operations can be inserts, updates, deletes, or upserts, carrying index maintenance, logging, locking, and commit costs.

Performance also depends on frequency, cardinality, selectivity, skew, locality, working set, concurrency, and burstiness. Therefore, build a workload profile from real metrics, design benchmarks with representative data and parameters, and measure both read and write impacts. Once the shape of the work is clear, index selection, SQL tuning, and resource adjustments become grounded and verifiable.
