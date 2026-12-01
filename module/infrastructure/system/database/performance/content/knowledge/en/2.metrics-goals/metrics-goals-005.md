# Logical Reads, Physical Reads, Temporary Space, and Data Returned

When optimizing database performance, the gut feeling that "this query seems slow" is not enough to decide whether to create an index, rewrite SQL, or scale up resources. We need to measure how many data pages the query accessed, how many pages it had to load from storage, how much temporary workspace it used, and finally how much data it transferred to the application.

These four metric groups complement one another. Logical reads reflect data access volume at the buffer layer; physical reads show the extent to which pages had to be loaded into the buffer; temporary space reveals the cost of sorts, hashes, and intermediate processing; and data returned represents the work of transferring results to the application. Placing them alongside execution time, execution plans, and concurrency establishes an evidence-based way to pinpoint bottlenecks.

## 1. Logical Reads: How Many Pages Did the Query Touch?

Database management systems typically store data in pages (or blocks). When executing a query, the engine looks for needed pages in a memory buffer area, commonly called the buffer pool or shared buffers.

**Logical reads** represent the number of data page accesses through the buffer mechanism as defined by the DBMS. A single page may be accessed multiple times within the same query, so this metric does not equate to unique pages, rows returned, or disk reads.

For example, a query might repeatedly read pages of an orders table inside a nested loop join. Even if all pages are already in RAM, every access still consumes CPU and memory bandwidth, and can increase contention when many sessions access them concurrently. Consequently, a query with few physical reads yet very high logical reads can still be slow.

High logical reads commonly suggest one or more possibilities:

- The query scans a large table or index range while needing only a small fraction of the data.
- Filter predicates are not selective enough or cannot leverage a suitable index.
- Column order in a composite index does not align with filter predicates and join conditions.
- A join, subquery, or execution loop repeatedly accesses the same dataset.
- The query reads more columns or rows than necessary.

High logical reads do not automatically prove a query needs another index. A legitimate report may need to read most of a table; adding an index in that case can raise write overhead and storage footprint without meaningful gains. Cross-reference the metric against actual row counts, filter predicates, execution plans, and business goals.

## 2. Physical Reads: How Many Pages Had to Be Loaded Into the Buffer?

**Physical reads** typically refer to pages that had to be fetched from the storage layer into the buffer because they were not already present in the memory pool managed by the DBMS. These reads can incur I/O latency and lengthen query duration.

Physical reads are heavily affected by cache state. The exact same query may incur many physical reads on its first run when data is not yet cached, and then drop sharply on subsequent runs once pages reside in cache. Therefore, record cache conditions during measurement and avoid comparing a cold-cache run against a warm-cache run.

Common interpretations include:

- **High logical reads, low physical reads:** most pages are already in the buffer, yet the query still processes far too many pages. Inspect scans, join loop iterations, filter predicates, and repeated accesses. CPU or buffer contention may be the bottleneck.
- **High physical reads:** the query must load many pages from storage. Inspect the size of the accessed dataset, filter selectivity, indexes, memory allocated to cache, and system I/O load.
- **Both logical and physical reads are low, yet the query is still slow:** the cause may lie in locks and transaction waits, CPU spent on computations, network transit, time waiting for the application to consume results, or another bottleneck outside page reads.

Do not assume every counter named "physical read" equals actual reads hitting physical disk hardware. Definitions vary across DBMSs. For example, in PostgreSQL, the `shared read` counter in EXPLAIN BUFFERS indicates blocks read into shared buffers; the data may still have already resided in the operating system page cache. SQL Server exposes `logical reads`, `physical reads`, and `read-ahead reads` with its own classification rules. When analyzing, read the exact counter definition for the specific DBMS and version in use.

## 3. Temporary Space: The Cost of Intermediate Processing

Queries may need to build intermediate structures to sort, group, join, deduplicate, or compute window functions. DBMSs generally attempt to perform these operations in memory. When intermediate data exceeds the allocated or configured memory limit, part of the work can spill to temporary files on disk (spill).

**Temporary space** may be reported as temporary file pages or bytes read/written, temporary table size, or workspace memory usage. Distinguish temporary structures kept in memory from data spilled to disk: both consume resources, yet spilling typically introduces much higher I/O and latency.

Operations prone to generating temporary space include:

- ORDER BY over a large dataset when no access path provides the required sort order.
- GROUP BY or DISTINCT over many rows or wide columns.
- Hash joins or hash aggregates when intermediate datasets exceed allocated memory.
- Window functions requiring sorting or buffering many rows.
- Materializing a large intermediate result for reuse.

When temporary space rises, inspect Sort, Hash, Aggregate, or Materialize nodes in the execution plan and check actual row counts, row width, optimizer estimates, and spill details. Misestimated row counts can lead the optimizer to choose an unsuitable algorithm or memory allocation.

Remediation options to consider:

1. Reduce row counts before memory-intensive operations using early-applicable filter predicates, provided query semantics remain unchanged.
2. Select only needed columns, especially when intermediate rows contain wide text or large binary columns.
3. Evaluate indexes capable of supporting ordering or filtering, after weighing benefits against write overhead.
4. Review join conditions, statistics, and row estimates so the optimizer selects an appropriate plan.
5. Adjust working memory only after identifying the exact operation type and blast radius. Raising memory per session globally can push total RAM usage past limits when many queries run concurrently.

The presence of temporary tables or files does not automatically mean a query is inefficient. Some operations require temporary workspace by design. The goal is to determine whether the resulting space, duration, and I/O are significant under realistic load.

## 4. Data Returned: The Cost After the Query Finishes Computing

Query results must be transferred from the database server to the application. **Data returned** should be observed through at least two metrics:

- Number of rows returned.
- Total payload size transferred, typically measured in bytes or MB.

These two metrics are not interchangeable. A thousand rows containing a few numeric columns can be far smaller than a hundred rows containing long text, JSON, or binary payloads. Size also depends on wire format, protocol, encoding, and whether the application actually reads the entire result set.

Queries returning large amounts of data can increase network transfer time, memory allocation, deserialization, object mapping, and application-tier processing. Server-side query time may be low while end-user request completion time remains high.

Common warning signs include:

- Using SELECT * and forcing the application to receive unnecessary columns.
- Returning full history when the UI only renders a single page.
- Joins duplicating rows or returning redundant columns.
- The application loading the entire result set into memory before processing.
- APIs sending large raw records when the consumer only needs aggregated figures.

Mitigation approaches include selecting only needed columns, filtering by business criteria, using deterministic pagination, bounding time ranges, aggregating inside the database when appropriate, and streaming large result sets. Pagination needs a deterministic sort order, usually anchored on a unique key or stable composite key; very large OFFSET values may still force the database to skip through many rows before returning later pages. For large datasets, consider keyset pagination.

Do not use LIMIT or TOP to mask a query with a poor plan. Capping returned rows reduces network transfer, yet the engine may still have to scan, join, or sort a massive dataset before determining which rows to return.

## 5. Reading the Four Metric Groups Together

The table below provides an initial diagnostic framework. Conclusions must be confirmed with execution plans, timings, actual row counts, and system load.

| Observation | Possibilities to Check | Investigation Direction |
|---|---|---|
| High logical reads, low physical reads | Accessing many pages already in cache; scans or repeated access | Rows read, join loop counts, filter predicates, indexes |
| High physical reads | Many pages must be loaded into buffer; cache misses or large active dataset | I/O, cache, working set, scan plans, selectivity |
| High temporary space | Large sort, hash, aggregate, or materialize; possible spill | Execution plan nodes, row estimates, row width, working memory |
| High rows or bytes returned | Query transfers more results than the application needs | Selected columns, filters, joins, pagination, application fetch behavior |
| Logical reads, physical reads, and temp space all high | Query processes a large dataset across multiple stages | Review the entire plan and locate the highest-cost node before changing anything |
| Read metrics are low, yet duration is high | Possible lock waits, resource waits, CPU compute, network, or application processing | Wait events, blocking, CPU, transfer time, and result consumption time |

Do not apply a single global threshold for logical reads or temporary space across all systems. Page size, data structure, hardware, DBMS version, and concurrency all affect what numbers mean. Compare the same query, parameters, environment, and measurement method; track both absolute levels and trends.

## 6. Example Analysis of a Reporting Query

Suppose a report calculates revenue by customer over a time range. The syntax below uses parameterized placeholders and LIMIT common in PostgreSQL/MySQL; adapt as needed for a specific DBMS.

~~~sql
SELECT
    c.id,
    c.name,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
JOIN order_items AS oi
    ON oi.order_id = o.id
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
GROUP BY c.id, c.name
ORDER BY total_revenue DESC
LIMIT 50;
~~~

Suppose a measurement run in a test environment yields the following illustrative results:

| Metric | Illustrative Value | Interpretation |
|---|---:|---|
| Logical reads | 82,000 pages | Query touched many pages even though most may reside in cache |
| Physical reads | 1,200 pages | A subset of pages had to be loaded into the buffer |
| Temp read/write | 14,000 pages | An intermediate operation likely generated substantial temporary data |
| Data returned | 50 rows, approx. 18 KB | Data sent to the application is tiny compared to internal work |

The numbers above illustrate the reasoning process, not benchmark targets. Because the output is only 50 rows while logical reads and temporary space are high, the bottleneck likely lies in the volume of orders and order items processed prior to grouping and sorting—not in the size of the returned payload.

A sound investigation workflow is:

1. Open the execution plan and identify which nodes read the most rows and which perform Sort or Hash operations. Compare estimated row counts against actual row counts.
2. Check the access path into `orders` by the `created_at` range and the `customer_id` join condition. Verify existing indexes, column order, and filter selectivity.
3. Check the join path into `order_items` by `order_id`. If this foreign key is frequently used to fetch order details, an appropriate index can reduce pages accessed.
4. Check whether Sort/Hash spills occur, the size of intermediate data, and causes of cardinality misestimates. Assess whether filtering earlier or narrowing intermediate columns preserves identical semantics.
5. Re-measure all four metric groups, execution time, and resource usage when running with the same time range, parameters, and equivalent cache conditions.

For instance, an index on `orders` can be evaluated around the time-range filter and customer join column; an index on `order_items` by `order_id` can also help. Never copy an index definition blindly across DBMSs: data types, data distribution, column order, index-only/covering capabilities, and update overhead must be evaluated from actual execution plans. New indexes also increase storage size and INSERT, UPDATE, DELETE cost.

If logical reads drop after tuning yet duration fails to improve, inspect lock waits, CPU, network, and application processing. If server time drops yet API latency stays unchanged, measure fetch duration and payload handling on the application side.

## 7. Collecting Metrics by DBMS

Command names and counters depend on the DBMS. Common starting points include:

| DBMS | Tool or Command | Information to Inspect |
|---|---|---|
| PostgreSQL | EXPLAIN (ANALYZE, BUFFERS) | Actual time, row counts, shared hit/read, temp read/written, and Sort/Hash nodes |
| SQL Server | SET STATISTICS IO ON; SET STATISTICS TIME ON; combined with Actual Execution Plan | Logical reads, physical reads, read-ahead reads, CPU, elapsed time, spill warnings |
| MySQL 8.0.18 and later | EXPLAIN ANALYZE; Performance Schema and relevant engine metrics | Iterator timing and row counts; I/O, temporary table, and workload statistics from monitoring tools |

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00';
~~~

In the output, `shared hit` denotes blocks found in shared buffers; `shared read` denotes blocks read into shared buffers. If `temp read` or `temp written` appears, inspect the intermediate operation triggering temporary file usage. EXPLAIN ANALYZE actually executes the statement, so exercise caution with write queries and heavy queries in live production environments.

SQL Server example:

~~~sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT id, created_at
FROM dbo.orders
WHERE created_at >= '2026-01-01'
  AND created_at <  '2026-02-01';

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
~~~

Inspect logical reads alongside physical reads, read-ahead reads, and CPU time. Combine with the Actual Execution Plan to spot scans, repeated key lookups, sort/hash spills, and discrepancies between estimated and actual row counts.

In MySQL, EXPLAIN ANALYZE reports timings and row counts across iterators in supported versions. To evaluate page reads and temporary tables, combine Performance Schema, storage engine statistics, and appropriate monitoring tools. Never infer physical disk read counts directly from EXPLAIN ANALYZE timings alone.

## 8. Measurement and Post-Optimization Verification Process

A measurement is only valuable when comparable. Follow a consistent process:

1. **Choose the query and workload scenario.** Record the SQL, parameters, dataset size, concurrent session count, and response time target.
2. **Capture a baseline.** Measure duration, CPU, logical reads, physical reads, temporary space, row counts, and payload size. Save the execution plan and cache state.
3. **Repeat measurements.** Run multiple iterations under equivalent conditions, separating cold-cache and warm-cache runs. Never flush production caches just to take a measurement.
4. **Locate the bottleneck.** Use plans and metrics to isolate the dominant cost: scans, joins, sort/hash, I/O, result transfer, or transaction waits.
5. **Make a controlled change.** Adjust one primary factor at a time—such as an index, SQL rewrite, or memory setting—while keeping data and parameters constant so you know which change caused the effect.
6. **Re-measure under representative load.** Compare not only single isolated runs, but also p50/p95, throughput, CPU, I/O, and effects on other queries.
7. **Verify correctness.** Cross-check row counts, aggregated totals, edge cases, and business outcomes before and after. A faster query that returns wrong data is not a successful optimization.

Under concurrent queries, observe aggregate resource consumption. A change that speeds up one isolated query can still destabilize the system if it increases reads, per-session memory, or write overhead across the whole workload.

## 9. Common Pitfalls When Reading Metrics

- **Equating logical reads with row counts:** logical reads typically count page accesses, not rows returned.
- **Assuming physical reads always mean direct hardware disk I/O:** OS page cache and counter definitions can change how numbers should be interpreted.
- **Comparing metrics across different DBMSs or configurations:** page sizes and counting conventions differ; compare within the same environment.
- **Measuring only once:** cache state, data shifts, background jobs, and concurrent load cause results to fluctuate.
- **Looking only at average time:** p95 or p99 can expose abnormally slow queries masked by the mean.
- **Treating all temporary space as an error:** determine whether it is in-memory workspace or disk spill and whether its impact is material.
- **Counting only rows while ignoring payload size:** a few rows carrying large payloads can still trigger substantial network transfer and memory allocation.
- **Optimizing one query while ignoring the broader workload:** indexes, memory, and query plans affect other read and write operations.
- **Skipping correctness checks:** always verify business results after rewriting SQL or changing indexes.

## 10. Checklist When Evaluating a Query

- [ ] Recorded SQL, parameters, test dataset, and concurrency level.
- [ ] Captured an execution plan with actual runtime metrics.
- [ ] Measured logical reads and understood counter semantics for the specific DBMS.
- [ ] Measured physical reads, cache state, and I/O load.
- [ ] Identified which operation caused temporary space usage and whether disk spills occurred.
- [ ] Measured both rows returned and payload size returned.
- [ ] Reviewed CPU, lock wait times, and application-side processing time.
- [ ] Compared before/after metrics under equivalent conditions.
- [ ] Verified business correctness and impact on the overall workload.

Logical reads, physical reads, temporary space, and data returned form a clear picture of the work a query imposes across system layers. Combined with execution plans, statistics, timings, and concurrency metrics, they enable engineers to target the right bottleneck, verify improvements quantitatively, and avoid guessing with indexes or configuration changes.
