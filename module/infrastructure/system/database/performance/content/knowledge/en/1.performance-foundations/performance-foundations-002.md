# The Journey of a Request: Connection, SQL Parsing, Planning, Execution, and Returning Results

A SQL statement is only the visible part of a database request. Before the application receives results, the database management system (DBMS) must accept the connection, understand the statement, determine which data to read or modify, choose an execution strategy, handle contention with other transactions, and return the results to the application. Every stage can introduce latency.

In the **DATABASE_PERFORMANCE** module, we practice performance optimization methods grounded in workload measurement, execution plans, statistics, and data access mechanisms. Therefore, understanding the journey of a request is foundational to asking the right questions: where is time being spent, what evidence confirms the bottleneck, and what change can improve outcomes without compromising correctness?

This lesson follows a typical read request from the moment the application acquires a connection until it finishes receiving the result rows. Certain implementation details differ across PostgreSQL, MySQL, SQL Server, and other DBMSs; the steps below describe general concepts while explicitly noting when an example depends on a specific DBMS.

## Learning Objectives

After this lesson, you will be able to:

- Describe the main stages of a SQL request and distinguish connection pool wait time from DBMS processing time.
- Explain the role of parsing, name and data type resolution, optimization, statistics, and execution plans.
- Read basic signals in an execution plan to identify misestimations, expensive data access, sorts, memory spills, and lock waits.
- Distinguish CPU, I/O, memory, network, and transaction contention costs when analyzing latency.
- Establish before-and-after measurements to verify improvements under representative load.

## 1. Viewing the Entire Request Lifecycle

A SQL request typically passes through the following sequence of steps:

1. The application acquires a connection from the connection pool or establishes a new connection.
2. The application sends the statement and parameters over the DBMS protocol.
3. The DBMS parses the syntax, validates objects, access permissions, and data types.
4. The DBMS rewrites the statement when needed, then optimizes it and selects an execution plan.
5. The execution engine runs the plan, reads or writes data, and coordinates with the buffer cache and storage system.
6. The transaction completes according to commit or rollback semantics.
7. The DBMS encodes and transmits result rows back to the application; the driver decodes them for application code to consume.

The overall flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Application creates request"] --> B["Acquire connection from pool"]
    B --> C["Send SQL and parameters"]
    C --> D["Parse and semantic checks"]
    D --> E["Rewrite and optimize"]
    E --> F["Select execution plan"]
    F --> G["Execute operators"]
    G --> H["Read / write buffer and storage"]
    H --> I["Complete transaction"]
    I --> J["Encode and transmit results"]
    J --> K["Driver and application receive data"]
~~~

This diagram is a conceptual model. In practice, a DBMS may combine certain steps, reuse a cached plan, or stream partial results while operators are still running. Consequently, the stages do not always separate into strictly independent, additive intervals.

One way to decompose latency on the application side is:

~~~text
Response time
  ≈ connection pool wait time
  + request transmission and protocol handling time
  + parse / bind / plan time
  + execution and resource wait time
  + commit time (if applicable)
  + result transmission and consumption time
~~~

This is an analytical framework, not an exact measurement formula for every DBMS. Some systems measure execution time until the first row is returned; others measure until the client finishes reading all results. Streaming queries can also execute and transmit data concurrently. When comparing metrics, you need to know the exact start and end points of each measurement tool.

## 2. The Application Acquires a Connection and Sends the Statement

### 2.1. Connection Pool

An application typically does not open a new TCP connection for each SQL statement. Instead, it borrows an already established and authenticated connection from a connection pool. The pool bounds concurrent connections, reuses sessions, and reduces connection setup overhead.

When the pool has no idle connections left, requests must queue. Users may observe slow API responses even when the SQL query runs fast inside the DBMS. Therefore, distinguish:

- **Pool wait:** time the application waits for an available connection.
- **Connect time:** time to open a new connection, negotiate the protocol, authenticate, and initialize the session.
- **Database execution time:** time the DBMS spends processing the statement, including resource wait times recorded by DBMS instrumentation.

Metrics to monitor include active connections, idle connections, pool limit, requests waiting for a connection, wait time at p50/p95/p99 percentiles, and new connection creation rate. If the pool is too small, queuing grows; if it is too large, the DBMS may have to manage too many sessions and suffer resource contention.

Increasing pool size does not always make the system faster. When the DBMS is already saturated on CPU, I/O, or locks, more connections can raise concurrency without increasing throughput, and may even worsen p95/p99 latency. Measure load and find the saturation point before tuning.

### 2.2. Protocol and Session State

Once a connection is acquired, the driver sends the statement using the DBMS protocol. A session can carry state such as current schema, timezone, isolation level, session variables, an open transaction, and optimizer settings. Two runs of the same SQL on two differently configured sessions can behave differently.

Applications also commonly send SQL in two ways:

- Sending a statement containing literal values.
- Sending a prepared statement and passing parameter values separately.

Prepared statements help reuse statement structure, reduce repeated parsing, and avoid unsafe string concatenation. However, how the DBMS caches and reuses plans depends on the product and configuration. A generic plan may suit many parameter values but be suboptimal for certain values with vastly different selectivity. This phenomenon is commonly referred to as parameter-sensitive plan issues.

For example, a query finding orders for a high-volume customer may return hundreds of thousands of rows, whereas another customer has only a few rows. A plan using index lookup may work well for the second case but perform poorly for the first. When investigating, inspect representative parameter values, plan cache behavior, and how the DBMS selects plans for prepared statements.

## 3. Parse, Bind, and Semantic Checks

### 3.1. Syntax Parsing

The DBMS parses the SQL string according to its grammar and builds an internal representation, usually a syntax tree. This step detects syntax errors such as missing parentheses, invalid keywords, or malformed clauses.

For example, the following statement has a basic structure consisting of SELECT, FROM, WHERE, ORDER BY, and LIMIT:

~~~sql
SELECT id, created_at, total
FROM orders
WHERE customer_id = $1
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

The parameter marker $1 is common notation in PostgreSQL; other DBMSs use different parameter syntax. Using parameters lets the driver pass strongly typed data and separate values from SQL structure.

### 3.2. Name Resolution and Type Checking

After understanding the structure, the DBMS must determine which table or view orders refers to, which object customer_id belongs to, whether the columns exist, whether data types are compatible, and whether the user has permission to run the operation. This step can also apply implicit type conversion rules and validate functions, operators, schemas, and privileges.

An improper type conversion can affect index usability. For instance, if a column is stored as a numeric type but the application passes a string and the DBMS must cast the column in the filter expression, the plan may fail to leverage an index as expected. Exact handling depends on the data types and optimizer of each DBMS; inspect the execution plan rather than concluding from SQL syntax alone.

### 3.3. Query Rewriting

Some DBMSs include a rewrite step to expand views, apply rules, expand expressions, or inject security predicates into the query. The optimizer can also transform the logical representation while preserving semantics, such as pushing filter predicates closer to data access or pruning unused columns.

The goal is to reduce the volume of data processed as early as possible, while every transformation must preserve SQL semantics, including NULL handling, joins, ordering, and row limits.

## 4. Optimization and Execution Plan Selection

### 4.1. Logical Plan and Physical Plan

A SQL statement describes **the desired result**; it does not specify the exact table access order, which index to use, or which join algorithm to run. The optimizer translates the logical request into a physical plan composed of executable operators.

For a read query, the plan may include:

- Scan: reading data from a table or index.
- Filter: discarding rows that do not satisfy a condition.
- Projection: retaining only the required columns.
- Join: combining rows from multiple sources.
- Sort: ordering rows as requested.
- Aggregate: computing COUNT, SUM, GROUP BY, or other aggregations.
- Limit: stopping once the required number of rows is obtained.

Operators can run in a pipelined manner, passing rows from one to the next without materializing all intermediate results. Some operations, such as sort or hash join, may require memory to build intermediate structures.

### 4.2. Statistics and Cardinality Estimation

The optimizer typically relies on statistics to estimate the output row count of each operator (cardinality), predicate selectivity, data size, and expected cost. Common statistics include:

- Total row count and data page count of a table.
- Number of distinct values in a column.
- Histograms or value distributions.
- NULL fraction.
- Index statistics and object sizes.
- Correlation statistics between logical value order and physical location, or multi-column statistics if supported by the DBMS.

If statistics are stale or do not reflect actual data distribution, the optimizer can misestimate. Such skew affects access path choice, join order, join algorithm, and required memory allocation.

For example, the DBMS estimates a predicate returns only 10 rows, while in reality it returns 500,000 rows. It may choose a nested loop with repeated index lookups; that plan can become very expensive when actual row count is large. Conversely, if the estimate is too high, the DBMS might choose a scan or hash join when an index lookup would be cheaper.

When reading an execution plan, compare estimated rows against actual rows at key operators. A large discrepancy is a clue to check statistics, column correlation, parameters, and filter expressions.

### 4.3. Data Access Paths

The optimizer can choose from several methods:

- **Table scan / sequential scan:** reading most or all of a table sequentially. This can be a good choice when many rows are needed, the table is small, or data is stored contiguously on disk.
- **Index seek / index scan:** traversing an index structure to locate a range of keys or matching rows. Advantageous when selectivity is high and an appropriate index exists.
- **Index-only access:** retrieving required columns directly from the index when the DBMS can verify the index data is sufficient to answer the query. Feasibility depends on the DBMS and data state.
- **Bitmap access:** combining row locations from one or more indexes before accessing the table; useful when each condition selects a moderate set of rows.

Do not assume using an index is always faster than a scan. If a query needs most of the rows in a table, repeated random index lookups can cost more than sequential reading. Effectiveness also depends on table size, selectivity, caching, storage type, data ordering, and the cost of fetching additional columns.

### 4.4. Join Algorithms

Three common families of join algorithms are:

- **Nested loop join:** for each row from the outer input, find matching rows in the inner input. Typically effective when the outer input is small and the inner input has a suitable index.
- **Hash join:** build a hash table from one input and probe it with the other input. Often well suited for equi-joins on large datasets; may require significant memory and spill temporary data if memory is insufficient.
- **Merge join:** read two inputs already sorted on the join key and merge them in order. Effective when inputs are already appropriately ordered or sorting cost is reasonable.

No single join algorithm is best for every case. Selection depends on actual row counts, statistics, indexes, input ordering, and available resources. If a plan shows a nested loop with a very high loop count, inspect input row counts and inner access frequency. If a hash join or sort spills temporary data, check data size, memory configuration, and concurrency level.

### 4.5. Cached and Reused Plans

The DBMS can cache plans to avoid re-optimizing on every execution. Reuse lowers parse/plan overhead, but a cached plan can become unsuitable when data changes, statistics are updated, or parameter values have different distributions.

When a SQL statement exhibits unstable latency across parameters, capture plans for representative parameter sets. Record parse/plan time if provided by the DBMS, execution time, estimated rows, and actual rows. Do not clear the plan cache as a knee-jerk reaction; first verify whether a stale plan is truly the cause and whether flushing the cache could trigger a spike in simultaneous re-optimization overhead.

## 5. Plan Execution: CPU, Memory, and I/O

Once a plan is chosen, the execution engine runs the operators. A scan operator may read pages from the buffer cache or request reads from storage. Subsequent operators filter, join, sort, and aggregate data. Performance at this stage depends heavily on data volume, access patterns, available resources, and contention levels.

### 5.1. Buffer Cache and Storage

The DBMS typically maintains a memory buffer cache for data and index pages. If a needed page is already in cache, the DBMS can read it from RAM; if not, the system must issue I/O to storage. Therefore, the same query can be faster after the first run once data has been loaded into cache.

Distinguish between:

- **Logical read / buffer hit:** the DBMS finds the page in the buffer cache and does not need to read that page from storage for this access.
- **Physical read / buffer miss:** the DBMS must fetch the page from storage or a lower cache tier.
- **Sequential I/O:** accessing contiguous data regions, typically beneficial for reading large volumes of data.
- **Random I/O:** accessing scattered locations, which can become expensive at high access counts.

Metric names and counting semantics vary by DBMS. A cache hit still consumes CPU and memory bandwidth; it does not mean zero cost. Similarly, a physical read does not automatically prove storage is the bottleneck. Examine volume, I/O latency, device queue depth, and cache hit ratio in the context of actual workload.

### 5.2. Memory for Sorts, Hashes, and Intermediate Data

Sorts, hash joins, hash aggregates, and certain other operators require memory for intermediate data. If data exceeds the allowed memory threshold, the DBMS may partition the data and write temporary files to storage (spill). Spilling increases I/O and typically slows queries down substantially.

When sort or hash operations consume significant time, inspect input row count and data size, row count after filtering, allocated memory budget, and temporary read/write metrics. Reducing rows before sorting or joining, selecting only needed columns, and improving filter predicates can be more effective than merely increasing memory.

A large memory setting may help an individual query but create RAM pressure when many queries run concurrently. Evaluate total memory consumption under concurrent load, because a configuration that helps in single-user testing can cause swapping or out-of-memory conditions in production.

### 5.3. CPU and Parallel Processing

CPU is used to evaluate predicates, compare keys, compute expressions, hash, sort, decode, and run other operators. A query reading entirely from cache can still be slow if it processes too many rows or complex expressions.

Some DBMSs can split work across multiple workers or threads. Parallelism can reduce the runtime of large queries, but also consumes extra CPU, memory, and bandwidth. For small queries, worker startup and coordination overhead may outweigh the benefit. When analyzing, check how many workers actually participate, work skew across workers, and total resource consumption, not just single-query elapsed time.

## 6. Concurrent Transactions, Locking, and Writes

A request does not execute in an isolated vacuum. Multiple sessions can read or write rows and data pages concurrently. Concurrency control ensures transactions adhere to the DBMS's isolation level and consistency rules, but it can introduce wait times.

### 6.1. Locks, Latches, and Waits

- **Lock** protects logical access to objects or data according to the DBMS concurrency model. A transaction may have to wait for another transaction to release a lock.
- **Latch** typically protects internal data structures for brief durations. Latch contention can arise when many sessions operate on a hot internal structure simultaneously.
- **Wait event** is how the DBMS classifies waiting states, such as waiting on I/O, locks, log flush, buffers, or communication.

If response time rises without corresponding CPU busyness, inspect waiting sessions and wait event types. A query with high elapsed time may spend most of its time waiting on locks rather than performing computation.

Deadlocks occur when transactions form a circular wait chain. The DBMS typically detects and aborts one transaction to break the cycle. Review deadlock logs or reports to identify resource access order, then consider standardizing update order, shortening transactions, and implementing controlled retries.

### 6.2. MVCC and Data Versioning

Many DBMSs use Multi-Version Concurrency Control (MVCC) or a similar mechanism to allow transactions to read a data version matching their snapshot. As a result, some reads do not have to block on writes. However, retaining multiple versions incurs storage and cleanup overhead.

Long-running transactions can pin old snapshots, delaying reclamation of obsolete versions or causing versioned data size to bloat. A long-running read query can also hold resources and hinder cleanup. Therefore, when investigating performance, monitor transaction age, long-open transactions, and the corresponding vacuum or cleanup mechanism of your DBMS.

### 6.3. Commit, Transaction Log, and Durability

For write operations, the DBMS typically writes necessary records to a transaction log or write-ahead log (WAL) before acknowledging commit per durability policies. Flushing the log to storage can introduce latency. Some DBMSs support group commit, batching multiple commits into a single flush to reduce I/O cost.

If an UPDATE statement is fast but transaction commit is slow, check log flush wait time, log storage latency, commit frequency, and concurrency level. Do not shorten transactions by sacrificing consistency or durability requirements; adjust transaction boundaries and write patterns according to business requirements.

## 7. Returning Results to the Application

Once result rows are produced, the DBMS encodes them per the protocol, transmits them over the connection, and the driver decodes data types for the application. This phase also consumes CPU, memory, and network bandwidth.

Three timestamps should be distinguished:

- **Time to first row:** time from sending the request until the application receives the first row.
- **Time to last row:** time until the application receives the entire result set.
- **Application processing time:** time the application spends transforming, serializing, computing, or writing results elsewhere.

A query may produce the first row quickly yet take a long time to transfer millions of rows. If a timing tool stops at the first row, it does not reflect total user wait time. Conversely, if the application needs only 20 rows but the SQL returns hundreds of thousands, the cost of transferring and handling excess data can exceed DBMS execution cost.

To reduce overhead at this stage:

- Select only the columns the application actually uses; avoid SELECT * in high-volume flows.
- Apply filter conditions and row limits aligned with business needs.
- Paginate using a stable key when traversing large datasets; avoid large offsets if the DBMS must skip many rows.
- Use streaming or batched fetching when the application must process large datasets, while managing resources and cursor lifetimes.
- Measure both DBMS time and the time until the client finishes reading all data.

## 8. End-to-End Example: Order List Query

Suppose an API needs to fetch a customer's 20 most recent paid orders:

~~~sql
SELECT id, created_at, total
FROM orders
WHERE customer_id = $1
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

We can trace the request as follows:

1. The API acquires a connection from the pool. If the pool is exhausted, latency can accrue before SQL even reaches the DBMS.
2. The driver sends the statement along with the customer parameter value.
3. The DBMS parses the statement, resolves the orders table, and checks columns, types, and permissions.
4. The optimizer estimates the number of orders matching customer_id and status, then picks a plan.
5. The execution engine locates matching rows, retrieves the needed columns, and stops once 20 rows are obtained if the plan allows.
6. The DBMS sends the rows to the driver; the API transforms them into a response.

A composite index that may fit this query pattern:

~~~sql
-- PostgreSQL syntax example; adapt to the DBMS in use.
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (id, total);
~~~

The first two columns are filtered by equality predicates; the next column supports descending sort order by timestamp. The INCLUDE columns can allow retrieving returned fields directly from the index without accessing the table under conditions supported by the DBMS. INCLUDE syntax and index-only access capabilities differ across DBMSs.

This index is a hypothesis to verify, not a default conclusion. Before creating it, check:

- Whether the query actually represents a significant share of the workload.
- How many rows match per customer and the selectivity of status.
- Whether the current execution plan scans the table, uses an existing index, or performs a sort.
- Whether a similar index already exists.
- Additional storage footprint and write overhead on INSERT, UPDATE, or DELETE.
- Whether results vary significantly across customer parameter values.

If the query already uses an appropriate index and reads very few pages, slowness may lie in pool wait, lock wait, heavy application-tier data handling, or overall system load. Adding another index in that case will likely fail to resolve the bottleneck.

## 9. Reading Execution Plans for Evidence

An execution plan shows which operators the DBMS intends to use or actually used to run a query. Depending on the DBMS, you can inspect an estimated plan or an actual plan.

Example in PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, created_at, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Plain EXPLAIN displays only the estimated plan. EXPLAIN ANALYZE actually executes the query and adds runtime metrics. For write statements, running an analysis command can make real changes; only run it in a safe, prepared environment and transaction. Rollback does not necessarily undo all external effects or every type of side effect.

When reading a plan, focus on:

- **Estimated rows vs. actual rows:** large discrepancies indicate the optimizer may have misestimated cardinality.
- **Actual time and loops:** duration and iteration count of an operator. An operator that is fast per iteration can still become a bottleneck if looped hundreds of thousands of times.
- **Buffers or logical/physical reads:** number of pages served from cache versus read from storage.
- **Sort / hash / temporary I/O:** signs of large intermediate datasets or memory spills.
- **Join type and join order:** check whether inputs match the sizes predicted by the optimizer.
- **Filter and Rows Removed:** many rows discarded after being read may suggest filter predicates were not effectively pushed into the access path.
- **Planning time and execution time:** helps separate plan generation cost from plan execution cost, if provided by the DBMS.

Never read a single number out of context. A sequential scan on a small table can be a good choice. An index scan can be slow if it must probe the table too many times. Plan cost is an internal estimate for comparing alternatives, not a guaranteed millisecond runtime. Always cross-check against actual rows, pages read, concurrent load, and application-measured timing.

## 10. Distinguishing Bottleneck Categories

The table below helps guide the next investigative questions. These are diagnostic signals, not automatic rules for conclusions.

| Observed Signal | Possibilities to Check | Further Evidence |
|---|---|---|
| API is slow, DBMS logs fast query | Connection pool wait, network, or application processing | Pool wait, per-request trace, time to read full result set |
| High CPU, large number of rows processed | Excessive scanning, expensive joins or expressions | Actual rows, loop counts, per-query CPU |
| High I/O or high page reads | Suboptimal access path, cache misses, large data volume | Buffer reads, physical reads, storage latency and queue depth |
| Sort/hash writing temporary data | Insufficient operator memory or oversized input | Pre-sort/join row counts, temp read/write, memory settings |
| High elapsed time but low CPU | Waiting on locks, I/O, logs, or other resources | Wait events, blocking sessions, lock graph, log flush |
| Latency varies by parameter | Skewed data distribution or parameter-sensitive plan | Plans and actual rows across multiple representative values |
| Fast first row, slow completion | Large result set or slow client consumption | Time to first/last row, byte count, fetch rate |
| Pool wait grows under high load | Pool too small or DBMS saturated | Active/idle/waiting connections, throughput and latency by concurrency |

A system can experience multiple bottlenecks simultaneously. For example, a query reading too many rows drives up CPU and I/O, extending resource hold times and forcing other sessions to wait. Establish causal relationships using traces and time-series metrics.

## 11. Verifiable Measurement and Improvement Process

A change counts as an improvement only when it performs better under representative load while preserving correct behavior. Follow this sequence:

### Step 1: Define Symptoms and Scope

Document the affected endpoints or business flows, relevant SQL statements, occurrence window, error rate, and load level. Identify the user-facing latency metric of interest: p50, p95, p99, or end-to-end job completion time.

### Step 2: Collect a Baseline

Before modifying anything, record at minimum:

- p50/p95/p99 latency and throughput.
- Execution count, rows returned, and data volume.
- Pool wait and active/waiting connection counts.
- Execution plan along with actual metrics if safely obtainable.
- CPU, memory, buffer/cache, I/O, wait events, and lock contention.
- Representative parameter values, cache state, and concurrency level of the test workload.

Keep comparison conditions consistent. Distinguish warm-cache runs from cold-cache runs; do not compare a cold run against a warm run and conclude a change improved performance. Use multiple runs and examine percentiles rather than relying on a single sample.

### Step 3: Form an Evidence-Based Hypothesis

For example: "The query is slow because it sorts the entire result set" is a testable hypothesis. Evidence to look for includes input row count, the sort operator, temporary spill data, and operator timing. "Missing index" is merely a guess if you have not inspected the plan, selectivity, and read cost.

### Step 4: Make One Controlled Change

You might test updating statistics, revising SQL predicates, adding an index, reducing returned columns, adjusting transaction boundaries, or tuning resource settings. Every change should have a rationale tied to the identified bottleneck. Avoid changing multiple factors simultaneously, as it becomes hard to tell which factor made the difference.

### Step 5: Re-measure Under the Same Conditions

Re-run the equivalent dataset and load, comparing plans, actual rows, CPU, I/O, waits, latency, and throughput. A query that is faster in isolation but reduces overall system throughput or increases write latency may not be a net improvement.

### Step 6: Monitor After Rollout

Observe under production load over a sufficiently representative period. Check latency percentiles, errors, resources, related queries, and write costs. A new index may speed up SELECTs while making INSERT/UPDATE/DELETE more expensive; a memory configuration change may help one query while hurting many others.

## 12. Common Misconceptions

**"Short SQL must be fast."** SQL text length does not indicate how many rows must be read, how many joins occur, the volume of intermediate data, or resource wait times.

**"Having an index means the query will be fast."** An index helps only when its structure and column order match the query predicates, selectivity, and returned columns. Indexes also add write and maintenance overhead.

**"Sequential scan is always a bad plan."** A sequential scan can be cheaper than many random lookups when reading a large fraction of a table or when the table is very small.

**"Low CPU means the DBMS has no problem."** The DBMS may be waiting on locks, storage, log flushes, or other resources. Always inspect wait events and wait times.

**"EXPLAIN cost is execution time."** Cost is an internal estimate used to compare plans. Actual execution metrics and application-side measurements are needed to know true latency.

**"Running one test is enough."** Caching, concurrent load, data, and parameters can shift results. Repeat runs under controlled conditions and inspect percentiles.

**"A query is done when the DBMS returns the first row."** The application may still have to receive and process a massive result set. Measure until the client finishes reading if that reflects the real user experience being optimized.

## 13. Checklist for Investigating a Slow SQL Request

- [ ] Have you defined where application-tier timing starts and ends?
- [ ] Have you separated pool wait, connect time, DB execution, and client result-reading time?
- [ ] Have you collected the SQL statement along with representative parameter types and values?
- [ ] Have you inspected the execution plan and compared estimated rows against actual rows?
- [ ] Have you checked access paths, joins, sorts, aggregates, and temporary data?
- [ ] Have you checked buffer/cache, CPU, I/O, and wait events?
- [ ] Have you checked locks, long-running transactions, and concurrency levels?
- [ ] Have you measured both time to first row and time to last row for large result sets?
- [ ] Have you established a baseline and compared post-change results under equivalent conditions?
- [ ] Have you checked side effects on write operations and other queries?

## Conclusion

The journey of a SQL request begins before the DBMS executes the statement and ends only when the application receives and consumes the results as needed. Latency can originate from the connection pool, parsing and planning, data access, CPU, memory, I/O, transaction contention, commit, or result transmission. Execution plans reveal how the DBMS intends to process—and actually processes—data; statistics and load metrics explain why that plan was chosen and which resources are constrained.

When optimizing database performance, trace the entire lifecycle, measure each stage with appropriate tools, form evidence-based hypotheses, and verify each change under representative load. This discipline improves response time while preserving system correctness and stability.
