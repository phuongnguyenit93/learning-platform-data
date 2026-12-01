# Impact of Row Width and Data Locality on Access Paths

## Learning Objectives

After this lesson, you will be able to:

- Explain how row width affects page density, table and index sizes, and cache efficiency.
- Distinguish spatial, temporal, and sequential locality; recognize sequential vs. random access.
- Read execution plans to evaluate whether an access path fits row width and how data is laid out.
- Weigh projection, covering indexes, clustering keys, partitioning, and separating large payloads to improve performance.
- Design before/after measurements grounded in real workloads, while assessing write and storage costs.

## 1. Data Access Paths Depend on How Data Is Stored

An access path is the way a DBMS locates, reads, and returns rows satisfying a query. The optimizer can choose a table scan, an index seek, an index range scan, a multi-index combination, or another strategy depending on the DBMS.

This decision does not depend solely on the `WHERE` clause. It also depends on the number of rows to read, bytes to transfer, data pages residing on disk or in cache, physical row ordering, and whether needed rows lie close together.

In the DATABASE_PERFORMANCE module, evaluating indexes and SQL requires examining the storage layer as well. Two tables with the same row count and the same query can exhibit vastly different performance if one holds narrow rows while the other holds wide columns, large payloads, or data written in an order misaligned with access patterns.

**Row width** is the amount of space a row occupies in the storage structure, including column data and DBMS overhead. **Data locality** describes the degree to which data frequently accessed together resides close together in memory or on storage devices.

## 2. Row Width and Page Density

Databases typically read and write data in page (or block) units rather than reading individual rows in isolation. A page has a fixed size determined by DBMS configuration or architecture. Multiple rows can fit on a single page.

The number of rows fitting on a page depends on:

- Usable page capacity for data after subtracting the page header and page management structures.
- Average row size, including tuple/record header, null bitmap, offsets or slots, alignment, and column values.
- Free space reserved to support updates or reduce page splits.
- How the DBMS stores variable-length data, large values, and row versions.

Therefore, the wider the rows, the fewer rows typically fit per page. The table requires more pages to hold the same number of records, raising storage footprint and the number of pages read when scanning a dataset.

### Estimating Page Density

To illustrate, suppose an 8 KiB page leaves about 7.5 KiB for rows after management overhead. If a row plus overhead averages 200 bytes, the page holds roughly 38 rows. If a row takes 800 bytes, the page holds only about 9 rows.

This is an illustrative calculation. Actual counts depend on page headers, slot/line pointers, alignment, fill factor, variable lengths, compression, and DBMS storage mechanics.

| Illustrative row size | Estimated rows per page | Pages needed for 100,000 rows (approx.) |
| ---: | ---: | ---: |
| 200 bytes | 38 | 2,632 |
| 400 bytes | 19 | 5,264 |
| 800 bytes | 9 | 11,112 |

When row width quadruples, the required page count in this example more than quadruples due to integer rounding and fixed page capacity. In practice, more pages can mean more I/O, greater buffer pool consumption, and fewer useful rows staying in cache.

### Consequences for Table Scans

In a full table scan, the DBMS must read the pages containing full table rows. Wide rows increase total bytes read even when a query uses only a few columns. If a query returns many rows, large payloads also increase network transfer costs and application processing overhead.

For queries needing only a few columns, `SELECT *` forces the system to read and transmit unneeded columns. Explicit projection reduces returned data; if an index contains all required columns, the DBMS can avoid reading part or all of the base data pages, depending on the index type and DBMS.

## 3. How Row Width Affects Indexes

Not every index stores complete rows. An index typically stores keys, row-locating information, or auxiliary columns added to cover queries. Exact structures differ across heap tables, clustered indexes, and clustered tables.

Index key width directly affects how many entries fit on an index page. Wide keys reduce entries per page, causing B-trees to require more pages, lowering fan-out, and enlarging the index. This impacts caching, I/O, and index maintenance costs.

In some DBMSs, secondary indexes also store the clustered index key or row locator. For instance, InnoDB stores the primary key in secondary index leaf nodes; SQL Server uses the clustered key as the row locator in nonclustered indexes. Consequently, an overly wide primary key enlarges every secondary index.

With a covering index, columns needed by the query can be fetched directly from the index. This cuts table row lookups, yet adding columns makes each entry wider, raising storage size, write costs, and cache memory usage.

For example, the query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC;
```

can be supported by an index on `(customer_id, created_at)` with `total_amount` included or stored in leaf pages where supported by the DBMS. Such an index can eliminate lookups for certain plans, though the decision to add columns must weigh query frequency, column size, and update cost.

Do not stuff every column into an index just to eliminate lookups. A JSON or long text column can balloon index size. Consider narrow covering indexes, querying large payloads separately, or splitting out infrequently used data.

## 4. Large Data and Out-of-Row Storage

Many DBMSs provide mechanisms to store large values outside the main row area or on overflow pages. PostgreSQL uses TOAST for certain large values; InnoDB can store parts of large values in overflow/off-page storage; SQL Server has row-overflow and LOB storage mechanisms.

These mechanisms keep the main row from holding the entire large payload, yet accessing large columns may require extra page reads plus decompression or value reassembly. Short metadata rows can be read quickly without loading payloads, whereas `SELECT *` or projections containing LOB columns can trigger substantial extra I/O.

For example, a documents table has `document_id`, `owner_id`, `created_at`, `title`, and `body`. A document listing typically needs only ID, title, and creation date. If the list query always fetches `body` too, it may read out-of-row data for every record even though the UI does not display the content.

You can split large payloads into a detail table or fetch them only when the user opens a document. Splitting tables adds a join or extra query when full data is needed, so weigh the metadata-to-payload read ratio and consistency requirements.

## 5. What Is Data Locality?

Locality describes the tendency for upcoming accesses to reference data near recently accessed data. Three aspects are commonly distinguished:

- **Temporal locality:** recently accessed data is likely to be accessed again soon. For example, a bestselling product page is read continuously by many requests.
- **Spatial locality:** data located near each other is likely to be accessed in the same operation. For example, transaction records for the same account or time window sit on nearby pages.
- **Sequential locality:** a workload accesses data in consecutive order, such as reading a key range or scanning by date.

Good locality helps leverage the buffer pool and OS cache, reduces physical reads, and boosts read-ahead or prefetch efficiency where supported by the DBMS. Poor locality forces the same number of rows to be gathered from many scattered pages, creating random access and hurting cache efficiency.

Locality is not solely physical placement on disk. A page may already sit in the buffer pool; random access then still carries CPU, latch, CPU cache-miss, or buffer-management costs, though without necessarily generating physical I/O. Therefore, distinguish logical reads from physical reads.

## 6. Sequential Access and Random Access

### Sequential Access

Sequential access reads pages or rows in roughly consecutive order. For example, a report fetching all orders for a month when data is organized relatively close together by time.

Common advantages:

- Can exploit read-ahead and batched I/O.
- Fewer jumps across data regions when physical layout aligns.
- Fits queries reading a large fraction of data or performing range scans.

### Random Access

Random access must locate rows across many scattered pages, often via an index or keys uncorrelated with storage order.

For example, a query looking up 5,000 customers in a 20-million-row table using a random set of keys may touch thousands of different pages. Even though the result row count is tiny relative to the table, the number of pages read can still be large.

Random access is not always bad. If pages are already cached, row counts are small, or storage devices have low latency, an index seek plus lookups can still beat a full table scan. The optimizer must balance expected page count, caching, selectivity, CPU cost, and I/O pattern.

| Characteristic | Sequential scan | Random access via index |
| --- | --- | --- |
| Read pattern | Many consecutive pages | Pages may be scattered |
| Suitable when | Reading a large fraction of data or range processing | Reading a small number of rows that can be precisely located |
| Advantages | Read-ahead, batched I/O, and low positioning overhead | Avoids reading irrelevant rows when predicate selectivity is high |
| Risks | Reads excessive unnecessary data if scope is wide | Many random lookups when target rows are scattered |

## 7. Relationship Between Clustering and Locality

Clustering describes how closely physical row order correlates with a key or access dimension. When rows commonly queried together reside close together, range scans can read fewer pages and leverage locality better.

For example, an events table is written and queried primarily by `event_time`. If rows close in time are stored close together, a time-window query can read a relatively contiguous page region.

Conversely, if data is inserted by time yet queried mostly by `customer_id`, events for a single customer may be scattered across many pages. An index on `customer_id` can still locate the right rows, yet fetching data from the table may require many page accesses because rows are not grouped along that dimension.

Physical order can only be optimized along certain dimensions. Sorting by time may help time-based reports without necessarily helping customer lookups. Secondary indexes add alternative access paths, though they also raise write and storage costs.

### How Organization Differs Across DBMSs

- **InnoDB:** tables are organized by a clustered index, usually the primary key. Rows live at the clustered index leaves; secondary indexes carry the primary key to locate rows. Short, stable primary keys help keep secondary index sizes down.
- **SQL Server:** tables can be heaps or clustered tables. A clustered index defines row order at the leaf level; nonclustered indexes use row locators to find rows or can cover queries using included columns.
- **PostgreSQL:** heap tables do not automatically maintain physical order according to an index. `CLUSTER` can reorder a table by an index at execution time, yet subsequent writes are not guaranteed to preserve that order. Indexes and the heap must be assessed separately when evaluating locality.

Do not apply a single clustering rule across all DBMSs. Determine whether the table is a heap or clustered, how row locators are stored, and whether maintenance operations preserve physical order.

## 8. Row Width Combined with Locality in the Buffer Cache

The buffer pool has finite capacity. When wide rows cause tables and indexes to span more pages, the same amount of memory holds fewer useful rows. If the workload regularly touches a large dataset, the cache can suffer constant eviction.

For example, a 10-million-row table averaging 300 bytes per row requires far fewer pages than the same row count at 1,200 bytes per row. If the application needs only four small columns yet queries routinely fetch entire rows, the cache wastes substantial space on rarely used payloads.

Temporal locality helps retain hot pages. Spatial locality ensures a single page load brings multiple likely-needed rows into cache. When rows are wide, neighboring rows per page drop, so each page fetch delivers fewer useful rows.

Evaluating cache hit ratio alone can be misleading. Look at logical reads, physical reads, bytes read, pages visited, and latency together. A high hit ratio can still coincide with huge logical reads if a query must scan many cached pages.

## 9. Impact on Updates, MVCC, and Page Splits

Row width and data layout also affect the write path.

- Wide rows require more bytes in write-ahead logs (WAL/transaction log) when contents change or new versions are written.
- Rows with variable-length columns may need to move or store portions on another page when size grows.
- Pages with little free space easily trigger page splits or row movement during inserts/updates.
- Multiple indexes containing wide keys or wide included columns increase the number of pages modified per write operation.

In MVCC systems such as PostgreSQL, updates typically create a new tuple version. If the old page has free space and HOT update conditions are met, PostgreSQL can avoid updating some indexes. If space is lacking or an updated column belongs to an index, the update creates extra index and vacuum work.

Fill factor is one way to reserve free space in pages or indexes to accommodate updates and reduce some page splits. Lower values can help certain write workloads while increasing storage size and read page counts. It is not a parameter to lower arbitrarily; measure against update patterns and data growth.

## 10. Designing Rows and Projections for the Workload

### Fetch Only Required Columns

Avoid `SELECT *` on frequent access paths when the application needs only part of the data. Explicit projection cuts bytes read and transferred, while making compact covering indexes feasible.

```sql
-- Fetches every column even though the list screen only needs a few fields
SELECT *
FROM documents
WHERE owner_id = ?
ORDER BY created_at DESC;

-- Fetches only the fields needed for display
SELECT document_id, title, created_at
FROM documents
WHERE owner_id = ?
ORDER BY created_at DESC;
```

If `documents` has a very large `body` column, the second query can avoid loading that payload whenever the DBMS can read the needed columns via a suitable access path.

### Separate Infrequently Accessed Data

For tables with compact metadata alongside large, rarely read payload columns, you can split payloads into a detail table. This keeps main rows narrow and lets common queries read fewer bytes.

Example:

```sql
CREATE TABLE document_summary (
    document_id BIGINT PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE document_body (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL
);
```

The list flow reads only `document_summary`; the content view queries `document_body`. This design can reduce list I/O while adding a query or join when the full document is needed. Evaluate the ratio of the two operations, transactional requirements, and storage cost.

### Choosing Clustered Keys and Index Order

Select keys based on common access patterns, uniqueness, key width, stability, and range-scan ordering needs. Monotonically increasing keys support appending at the end of an index tree in some designs, yet can create write hotspots on trailing pages under high concurrency. Random keys spread writes yet increase page splits and hurt range-scan locality.

For composite indexes, column order matters. An index `(customer_id, created_at)` fits queries filtering by customer and sorting or filtering by time within that customer. It does not necessarily replace an index leading with `created_at` for system-wide time reports.

## 11. When to Use Index Scan, Bitmap Scan, or Sequential Scan?

The optimizer estimates access path costs from statistics, selectivity, page counts, correlation, and cost settings.

- **Index seek/scan:** generally advantageous when predicates are highly selective and locate a small number of rows or a narrow index region.
- **Index lookup/heap fetch:** after finding keys in an index, the DBMS must visit the table row. If rows are scattered, page reads can be high.
- **Bitmap heap scan:** some DBMSs such as PostgreSQL can collect row locations into a bitmap and visit heap pages in order to reduce random accesses at moderate result sizes.
- **Sequential/table scan:** can be better when most rows are needed, rows are wide, indexes do not cover the query, or lookup costs are high.

Do not force an index scan simply because an index exists. With wide rows and scattered data, scanning a table once can be cheaper than thousands of random page lookups. Conversely, when only a few rows are needed and a selective index exists, a full table scan reads excessive unnecessary data.

## 12. How to Measure Row Width and Locality

Measure per specific query fingerprint and workload. Collect row counts, page counts, and byte volumes to understand the true access path.

### Metrics to Observe

- Table size, index size, and data page counts.
- Average row size and size distribution, especially for variable-length columns.
- Rows per page or page density if exposed by the DBMS.
- Logical reads, physical reads, and bytes read.
- Index lookup/heap fetch counts and distinct pages visited.
- Correlation between key order and physical order if exposed by the DBMS.
- Cache hits, read-ahead, page splits, fragmentation, or bloat.
- CPU time, I/O wait time, p50/p95/p99 latency, and throughput.

### PostgreSQL Example

`EXPLAIN (ANALYZE, BUFFERS)` reports actual rows, timing, and buffer activity for a plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT document_id, title, created_at
FROM document_summary
WHERE owner_id = 42
ORDER BY created_at DESC
LIMIT 50;
```

Read `shared hit` and `shared read` to distinguish pages served from shared buffers vs. pages read into shared buffers during that run. These fields do not translate one-to-one into physical device reads because the OS also caches pages. Compare actual rows, loops, heap fetches if using an index-only scan, and any sort or bitmap nodes.

PostgreSQL tracks column statistics such as `pg_stats.correlation` reflecting the correlation between column value order and physical row order. Values near `1` or `-1` indicate strong directional ordering correlation; values near `0` indicate little correlation. This is a statistical indicator, not a complete measure of I/O timing or locality across every workload.

### SQL Server Example

In SQL Server, you can use the actual execution plan alongside `SET STATISTICS IO, TIME ON` to inspect logical reads, physical reads (if any), read-ahead reads, and CPU/elapsed time:

```sql
SET STATISTICS IO, TIME ON;

SELECT TOP (50)
    DocumentId, Title, CreatedAt
FROM dbo.DocumentSummary
WHERE OwnerId = 42
ORDER BY CreatedAt DESC;

SET STATISTICS IO, TIME OFF;
```

In the actual plan, inspect scans/seeks, key lookups, actual rows, execution counts, and spilling operators. DMVs and index reports can supply page counts, page density, or fragmentation; interpret metric semantics according to your SQL Server version.

### Measure Under Comparable Conditions

Run multiple trials to separate cold-cache and warm-cache behavior. Never clear caches in production solely to take a cold-cache measurement. Use a test environment or an approved controlled method, recording cache state and identical data conditions.

## 13. Workflow for Investigating and Improving Access Paths

1. **Define the query and goal.** Pick the business group, query fingerprint, call volume, and latency or I/O target.
2. **Capture the baseline.** Record p50/p95/p99, throughput, CPU, logical/physical reads, page counts, bytes, and cache state.
3. **Check projection and row size.** Determine whether the query pulls unneeded columns, large payloads, or more rows than required.
4. **Read the execution plan.** Inspect scans/seeks, lookups, bitmaps, sorts, joins, actual rows, estimated rows, and pages read.
5. **Assess locality.** Check whether co-accessed rows sit near each other; inspect clustering, correlation, hot keys, and parameter distributions.
6. **Choose a small change.** Consider narrowing projection, adding a narrow index, changing key order, splitting payloads, partitioning, or adjusting fill factor.
7. **Re-run the same workload.** Keep data, parameters, arrival rate, concurrency, and cache state comparable.
8. **Evaluate side effects.** Check index size, write duration, WAL/transaction logs, page splits, vacuum/bloat, and other queries.
9. **Monitor long term.** Confirm gains persist as data grows, distributions shift, and background tasks run concurrently.

Example: an order list endpoint displays only 20 records yet runs `SELECT *` on a table with a large JSON column. First measure bytes read and page counts; then narrow the projection and inspect the plan. If the query still looks up many rows, test a narrow index on `(customer_id, created_at)` covering only the small columns actually needed. Re-measure read time and write overhead before keeping the index.

## 14. Common Mistakes

- **Assuming an index seek is always faster than a scan.** Target rows may lie across many scattered pages, causing heavy random lookups.
- **Counting rows while ignoring bytes.** Two queries returning the same row count can differ drastically in cost when row widths differ.
- **Using `SELECT *` on frequent access paths.** Large fields or rarely used columns inflate bytes read and transferred.
- **Adding every column to a covering index.** Wide indexes raise storage, cache footprint, and write costs.
- **Choosing a clustered key for a single query.** A physical order optimal for one dimension can hurt another access dimension.
- **Equating logical reads with physical I/O.** Pages may be served from cache while the query still incurs heavy logical reads.
- **Ignoring out-of-row data.** LOB columns or large payloads can trigger extra I/O even when main rows appear small.
- **Lowering fill factor without measuring.** Keeping extra free space increases page counts and can raise read costs.
- **Assessing locality from a single run.** Warm caches, tiny datasets, or unrepresentative workloads can mask random access.

## 15. Access Path Design Checklist

- [ ] Measured row sizes and page counts for critical tables and indexes.
- [ ] Queries retrieve only the columns needed for business logic.
- [ ] Large or infrequently used columns are evaluated separately for storage and fetch timing.
- [ ] Index keys have reasonable width and match common access orders.
- [ ] Impact of primary key width on secondary index size has been considered.
- [ ] Execution plans are evaluated using actual rows and pages read.
- [ ] Logical reads, physical reads, and cache hits are clearly distinguished.
- [ ] Locality, clustering/correlation, and data distribution have been examined.
- [ ] Both sequential and random accesses have been measured on a representative workload.
- [ ] Covering indexes contain only columns with proven value.
- [ ] Changes have been tested for read performance, write performance, storage, and maintenance.
- [ ] Before/after measurements use comparable conditions and are monitored post-deployment.

## Conclusion

Row width partly determines page density, table and index sizes, cache consumption, and bytes read or written. Locality determines whether co-accessed rows can be served from a few nearby pages or must be fetched across many scattered pages. Thus, a sound access path depends simultaneously on selectivity, row width, index structure, storage order, and workload patterns. Measure page counts, logical/physical reads, bytes, caching, and execution plans; then refine projections, indexes, clustering, or payload separation, and verify both read gains and write costs.
