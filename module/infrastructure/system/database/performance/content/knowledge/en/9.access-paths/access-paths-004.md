# Random Reads, Sequential Reads, and Table Lookup Costs

## Why Does the Data Access Pattern Affect Performance?

A query may locate just a few rows using an index yet still run slowly because it must go back to the table to fetch missing columns. Another query may scan millions of rows yet finish quickly because the data is read sequentially, already resides in memory, or is prefetched in batches by the DBMS. Therefore, result row count and the operator names in an execution plan are not enough to evaluate data access cost.

Three related concepts must be understood:

- **Sequential read:** reading data pages in nearby order, typically leveraging locality and read-ahead.
- **Random read:** accessing scattered pages where access order is hard to predict or non-contiguous within storage.
- **Table lookup (or row fetch):** after finding a key in an index, the DBMS must read additional pages of the table or primary storage structure to retrieve the full row.

Random reads typically cost more than sequential reads on devices with high seek latency such as spinning disks. On SSDs and NVMe drives, the gap can be substantially smaller, yet scattered accesses can still generate many I/O requests, increase latency, reduce prefetch effectiveness, and pressure I/O queues. If a page is already in the buffer cache, a random access may simply be a memory operation; therefore, you cannot evaluate an access path solely by assuming every lookup hits disk.

In database performance tuning, the goal is to reduce the total cost of obtaining required data: pages read, lookup count, locality degree, I/O wait time, CPU, memory, and index maintenance overhead. This lesson connects those concepts with index design, execution plans, workload statistics, and post-change verification.

## Data Pages, Buffer Cache, and the Path of a Read

### Databases Read by Page

DBMSs typically organize data into page (or block) units. A single page holds many rows or index entries. When a query needs a row, the DBMS must find the page containing that row, ensure the page is in memory, and then read the needed data.

If the page is already in the buffer cache, the DBMS can serve the request without reading from the storage device at that moment. If the page is absent, the DBMS requests a read from the storage layer; the OS or device controller may also maintain caches of their own. Thus, logical page access count and physical read count are not necessarily equal.

Common terminology:

- **Logical read / buffer hit:** accessing a page already present in the DBMS buffer pool.
- **Physical read / buffer read:** the DBMS must load the page from the storage layer into the buffer pool; this does not always imply a physical device access because lower-level caches may satisfy it.
- **Read-ahead / prefetch:** the DBMS or storage layer pre-reads pages likely to be needed soon.
- **Cache miss:** the required page is not in the relevant cache, forcing retrieval from the storage layer or a lower cache tier.

When reading metrics, use the exact definitions of your DBMS. A "read" counter in one tool may not mean the same thing as a "physical disk read" in another.

### Locality and Prefetching

Locality describes how close data accesses are to one another. Two forms are commonly discussed:

- **Spatial locality:** pages to be read lie close together in storage order or access order.
- **Temporal locality:** the same page or data region is accessed repeatedly within a short window of time.

Sequential reads exploit spatial locality. When the DBMS detects that a query will traverse a range of pages, it can prefetch multiple pages and reduce the number of separate I/O requests initiated. Caches exploit temporal locality when pages are reused.

Index access can exploit spatial locality across adjacent leaf pages, yet going back to the table row by row can break that contiguity. This is why a query with an Index Seek can still be slow when the matching row count is large and each row requires a separate fetch.

### From Query to Storage Device

A simplified read path may involve:

~~~mermaid
flowchart TD
    A[SQL query and execution plan] --> B[Locate needed page or key]
    B --> C{Page already in buffer cache?}
    C -->|Yes| D[Read data from memory]
    C -->|No| E[Request read from storage layer]
    E --> F[Read-ahead, OS cache, or device cache]
    F --> G[Load page into buffer cache]
    G --> D
    D --> H[Filter rows and return results]
~~~

This diagram is a conceptual model. Details depend on the DBMS, storage type, caching, and I/O mechanisms. Some systems use asynchronous I/O, multiple queues, and parallel reads; the actual path can be more complex.

## Sequential Reads and Random Reads

### Sequential Reads

Sequential reads traverse pages in a relatively continuous order. For example, scanning a large table to compute monthly revenue totals may read many consecutive pages. The DBMS can perform read-ahead and process pages in batches.

Sequential reads are typically suitable when:

- The query needs a large fraction of rows in the table.
- The table is small or the number of pages to read is low.
- Indexes do not narrow the row set significantly.
- Data is organized favorably for range-based reading.
- Continuous read cost is lower than numerous scattered fetches.

Example:

~~~sql
SELECT status, COUNT(*)
FROM orders
GROUP BY status;
~~~

If the query must inspect almost every order, a sequential scan can be a sensible choice. Creating an index purely to avoid a scan operator may fail to improve performance and can even raise data update costs.

### Random Reads

Random reads occur when a query needs scattered pages or accesses them in non-contiguous order. An index can pinpoint the exact rows to read, yet if those rows lie across many different pages, the DBMS must fetch many individual pages.

Example:

~~~sql
SELECT order_id, customer_id, shipping_address
FROM orders
WHERE status = 'READY';
~~~

If an index on `status` finds 30,000 entries whose corresponding rows are scattered across the table, fetching `shipping_address` from the table can require many page accesses. Only 30,000 rows are returned, yet the number of pages visited can be far higher than initially expected.

### Comparison by Device Type

| Characteristic | HDD | SATA SSD | NVMe SSD |
|---|---|---|---|
| Random access latency | Usually high due to seek and rotational delay | Significantly lower than HDD | Usually very low |
| Sequential read | Clear advantage when reading contiguous regions | High throughput | High throughput and parallel processing capability |
| Scattered access | Easily causes many seeks | Still generates many requests and management overhead | Still subject to latency, queue, and IOPS limits |
| Read-ahead | Can improve efficiency dramatically | Still useful | Can be useful, though must be measured per workload |
| Metrics to watch | Seek, throughput, queue | IOPS, latency, queue, throughput | Queue depth, IOPS, latency, throughput, and device limits |

This table describes general tendencies, not performance guarantees. Hardware, firmware, controllers, RAID, filesystems, virtualization, cloud volumes, and concurrent load can all alter outcomes. On SSDs, random reads are not automatically zero-cost; many small requests still incur overhead and queue contention.

### Do Not Equate Scan with Sequential Read and Seek with Random Read

A table scan tends toward sequential reading, yet it is not always strictly sequential at the physical layer. Partitioning, fragmentation, distributed storage, and parallel reads can change the actual access order.

An Index Seek quickly locates a key region, yet the subsequent row-fetching phase may involve random access. Conversely, an Index Scan across adjacent leaf pages can read fairly sequentially. Operator names describe the DBMS's logical strategy; to understand I/O, examine pages, access counts, buffer hits/reads, and wait times.

## Table Lookup Costs

### From Index to Data Row

An index typically holds search keys and row-locating information. If a query requires columns not present in the index, the DBMS must retrieve additional data from the table or corresponding clustered structure.

Operation names vary by DBMS:

- SQL Server may show `Key Lookup` or `RID Lookup`.
- PostgreSQL may perform an `Index Scan` followed by heap fetches; an `Index Only Scan` can avoid heap access when the visibility map permits.
- InnoDB uses secondary indexes storing the primary key to look up the clustered index when columns absent from the secondary index are needed.

Despite differing names, the essence is a two-part access path: finding index entries and fetching row data. The cost of the second part can exceed the first when the matching row count is high.

### Example of Repeated Lookups

Suppose the `orders` table has 8 million rows and an index on `status`. A query retrieves `READY` orders along with shipping addresses:

~~~sql
SELECT order_id, status, shipping_address
FROM orders
WHERE status = 'READY';
~~~

A plan might:

1. Find `status = 'READY'` entries in the index.
2. Extract the row locator or primary key from each entry.
3. Access the row in the table to retrieve `shipping_address`.
4. Return results.

If 50,000 `READY` rows are scattered across many pages, step 3 can trigger many accesses. Under a warm cache, many of these may be buffer hits; under a cold cache, they can trigger many reads from the storage layer.

To evaluate, do not count only result rows. Inspect:

- Number of index entries read.
- Number of lookups or heap fetches.
- Number of distinct table pages accessed.
- Logical reads and physical/buffer reads.
- I/O wait time and cache hits.
- Rows discarded by residual predicates.
- Ratio of extra data fetched compared to data already in the index.

### Why Can Many Lookups Be Expensive?

A single lookup may have to locate a page, check row version status, read data, and handle locking or visibility. When repeated tens of thousands of times, the cumulative cost can be large. If rows are scattered, prefetch effectiveness drops and the device must handle many distributed requests.

However, do not assume one lookup always equals one disk read. Multiple rows may share a page; the page may be cached; the engine may batch or sort accesses; the device may service multiple requests in parallel. Base your evaluation on page counts and real metrics rather than multiplying row count by an assumed constant.

### Row Count and Page Count Matter More Than Row Count Alone

A query returning 10,000 rows does not necessarily need 10,000 page reads. If those rows sit on 100 consecutive pages, the read path can be efficient. A query returning only 2,000 rows can still be expensive if every row sits on a different page and the cache does not hold those pages.

Therefore, distinguish among:

- Row count (`rows`): records processed or returned.
- Page count (`pages`/`blocks`): storage units accessed.
- Logical reads: times pages are requested from the buffer manager.
- Physical reads or buffer reads: times pages must be loaded from a lower tier as reported by the DBMS.
- I/O requests and I/O latency: requests sent to the storage layer and response times.

Specific metrics may be reported at different levels. Do not add or compare them without understanding their scope and definitions.

## Selectivity and the Balance Point Between Index and Table Scan

### Predicate Selectivity

Selectivity describes the fraction of rows satisfying a condition. A highly selective predicate returns few rows relative to total rows; a low-selectivity predicate returns a large fraction.

Example on a 10-million-row table:

- Primary-key predicate returning 1 row: typically suits an index lookup.
- Predicate returning 500 rows: an index may be efficient depending on pages and columns required.
- Predicate returning 7 million rows: a sequential scan may be cheaper than numerous scattered lookups.

These numbers are illustrative only. The balance point depends on row width, index width, physical distribution, buffer cache, hardware, concurrency level, columns required, and parallel read capability.

### Tipping Point

The tipping point is the threshold where the cost of an index access path plus lookups exceeds the cost of a table scan or an alternative path. As the proportion of matching rows rises, the optimizer may switch from Index Seek/Lookup to a scan.

There is no fixed percentage applicable to every table. For a table with wide rows and scattered data, lookups can become expensive at a fairly low percentage. For a table with narrow rows, a warm cache, and a covering index, index access can remain advantageous at higher percentages.

A conceptual model:

~~~text
Index path cost
  = index search cost
  + leaf page read cost
  + missing row fetch cost
  + filtering and sorting cost

Scan path cost
  = required table page read cost
  + predicate evaluation cost
  + result processing cost
~~~

The optimizer estimates these components using statistics and a cost model. If row or page estimates are wrong, it can pick an unsuitable access path.

### Why Do Statistics Matter?

Statistics on value distribution, row counts, page counts, and correlation between key order and physical order help the optimizer estimate rows and costs. When statistics are stale or fail to capture skewed data, the optimizer may think a predicate returns few rows when it actually returns very many.

Compare Estimated Rows against Actual Rows in the execution plan. If the discrepancy is large, check when statistics were last updated, histograms, data skew, correlation, and parameter sensitivity. Do not create additional indexes before understanding why the optimizer misestimated or chose the current path.

## Factors That Change Access Cost

### Row Width and Number of Columns Needed

A wide row containing many columns or large columns occupies more bytes and reduces rows per page. `SELECT *` queries often fetch more data than needed, increasing I/O, network transfer, and memory usage. If an index holds all the small columns a query requires, it can cut down the number of pages read.

However, placing large columns such as JSON, text, or long addresses into an index can bloat the index. Choose only necessary columns and weigh benefits against index maintenance costs.

### Fragmentation and Physical Correlation

When index key order correlates well with physical row placement, fetches can concentrate on fewer pages. When rows are scattered, the same key range may require reading many disconnected pages.

Some DBMSs expose statistics on correlation or fragmentation. These indicators must be interpreted according to the specific engine. Reorganizing, rebuilding, or clustering can change how data is arranged, yet they also consume I/O, CPU, log space, and temporary space, and may lock the table. Do not act solely on a high fragmentation number without proving workload impact.

### Buffer Cache and Working Set

The working set is the collection of pages regularly used by a workload over a period of time. If the working set fits in cache, many queries can be served from memory. If the working set exceeds cache, hot pages can be evicted, increasing cache misses and storage reads.

A query can run very fast after the first execution because data is cached. Measuring first and subsequent runs without recording cache state can lead to false conclusions. Never flush production caches just to measure a cold cache; use a test environment or a controlled testing method.

### Concurrency and I/O Queues

Even when a single query reads modest page counts, many concurrent queries can compete for the same storage device. Higher I/O latency can stem from queuing, IOPS or throughput limits, background tasks, backups, checkpoints, or other workloads.

Random reads tend to generate many small requests; sequential reads can generate large requests and exploit throughput. Yet at high concurrency, either pattern can become bottlenecked. Monitor IOPS, throughput, average/p95 latency, queue depth, CPU wait, and concurrent sessions waiting on I/O.

### Parallel Reads and Prefetching

The DBMS may use parallel scans or prefetching to boost efficiency. A sequential scan does not necessarily use only a single thread. Some engines can coalesce fetches or pre-read regions expected to be needed.

Parallelism can lower single-query duration while raising total resource consumption and affecting other queries. Do not look only at single-query latency; evaluate overall workload throughput and latency.

## Ways to Reduce Lookup Overhead

### Create Covering Indexes When Backed by Evidence

A covering index includes the columns required by a query, helping reduce or eliminate extra row fetches. For instance, if a query only needs `customer_id`, `status`, `created_at`, and `order_id`, a suitable composite index may supply all required data.

Consider:

- Filter predicates and sort orders.
- Column order in the composite index.
- Actual rows and pages accessed.
- Width of auxiliary columns.
- Frequency of `INSERT`/`UPDATE`/`DELETE`.
- Storage footprint and cache impact.
- Engine support for index-only or covering access.

A covering index does not always avoid table reads completely. PostgreSQL may still perform heap fetches if the visibility map does not confirm all tuples on a page are visible. Other engines have their own conditions as well.

### Reduce Rows Before Lookups

If a query can filter more accurately at the index step or prior to a join, row fetch counts can drop. Inspect residual predicates, join order, and filter conditions. Never alter query semantics just to shrink row counts.

For instance, retrieving only the 50 newest orders before fetching large columns can cut data fetched, provided business logic genuinely requires only that page. Ensure `LIMIT` and `ORDER BY` have deterministic ordering and that subqueries do not change business results.

### Fetch Only Needed Columns

Replacing `SELECT *` with the required column list reduces bytes read, bytes transferred, and memory used. If large columns are unnecessary on every screen, they can be loaded in a separate step when the user opens details. This design works only when the application flow tolerates an extra call without significantly raising total latency.

### Batch Accesses by Page or Group

When an application needs many rows, fetching data in batches and processing in an appropriate order can reduce overhead compared to thousands of individual calls. However, batching must consider batch size, memory footprint, transaction duration, lock duration, and data consistency.

Some engines automatically optimize read paths or prefetching; avoid writing complex custom batching before measuring. Inspect execution plans and traces to verify whether lookups are happening inside the database or via application N+1 queries.

### Consider Clustering or Partitioning

Organizing data physically close together by a frequently accessed key can improve locality. Clustered indexes, `CLUSTER`, partitioning, or physical ordering mechanisms can help range-read workloads.

These changes carry costs and limitations:

- Reorganizing data may require locks or temporary copies.
- Newly written data can gradually erode physical ordering.
- Only one physical order can be prioritized for a table at a time.
- Partitioning only helps when query predicates enable partition pruning.
- Other queries may see no benefit or may even suffer.

Choose based on the most critical access patterns and measure across the entire workload.

## Before-and-After Analysis Example

An API looking up orders by status returns the shipping address. The `orders` table has 12 million rows. The current index is `(status)`, whereas the query needs `order_id`, `created_at`, and `shipping_address`.

The execution plan shows the index finds 90,000 `READY` rows and then fetches rows repeatedly. During peak hours, p95 latency climbs and buffer reads are high. The team hypothesizes that scattered lookups are generating heavy extra accesses.

Before making changes, the team measures:

| Metric | Before tuning |
|---|---:|
| Matching rows | 90,000 |
| Lookup count | 90,000 |
| Buffer/logical reads | 185,000 |
| Query p95 | 420 ms |
| Query p99 | 910 ms |
| Average CPU during test | 58% |

The team evaluates a candidate index matching the query pattern and assesses whether small columns can be served from the index. Because `shipping_address` is wide, they avoid putting it directly into the index. Instead, they verify whether the API needs the address in every list item or only when opening details. After tuning the query and data-fetching flow, representative measurements show:

| Metric | Before tuning | After tuning |
|---|---:|---:|
| Rows needed in list | 90,000 | 90,000 |
| Lookups in list query | 90,000 | 0 |
| Buffer/logical reads | 185,000 | 42,000 |
| List query p95 | 420 ms | 105 ms |
| List query p99 | 910 ms | 240 ms |
| Write cost from new index | Baseline | Slight increase |

These figures are illustrative. Actual results must be measured on your own system's data and workload. The team must also check detail-address loads, total application request counts, consistency between the two reads, index storage size, write duration, and effects on other queries. If the application had to issue one extra query per row, N+1 queries could erase the entire gain.

## Measurement and Verification Workflow

When suspecting random reads or lookups are slowing down a query, proceed in order:

1. **Select representative queries.** Record fingerprint, parameters, result row count, frequency, and concurrency.
2. **Capture the execution plan.** Identify scans, seeks, lookups, heap fetches, bitmaps, joins, and loop counts.
3. **Compare rows against pages.** Record Estimated Rows, Actual Rows, Rows Read, logical reads, physical/buffer reads, and page counts if available.
4. **Measure I/O timing.** Track I/O latency, queue depth, IOPS, throughput, and cache state.
5. **Assess locality.** Check whether target rows reside on few pages or are scattered, and whether an index covers required columns.
6. **Write a hypothesis.** State clearly which operation creates the cost and which change is expected to reduce pages or lookups.
7. **Test one change.** You may adjust an index, queried columns, pagination, clustering, or data-fetching flow.
8. **Re-run the same workload.** Keep data, parameters, concurrency, and measurement methodology comparable.
9. **Evaluate side effects.** Check write cost, storage size, caching, lock waits, and other queries.
10. **Monitor production under control.** Observe long enough to catch shifts caused by growing data and workloads.

Never conclude from a single run. Repeat measurements to understand fluctuations caused by caching, checkpoints, background tasks, and queuing. Never clear caches or inject heavy load in production just to force random reads to appear.

## Common Mistakes

- **Assuming all random reads are slow:** SSDs/NVMe and caches can dramatically lower cost, yet you still must measure IOPS, latency, and queues.
- **Assuming scans are always optimal sequential reads:** data can be fragmented, partitioned, or facing I/O contention.
- **Counting rows instead of counting pages:** multiple rows on one page cost differently from rows spread across separate pages.
- **Treating every lookup as a disk read:** pages may be cached or multiple rows may share a page.
- **Looking only at rows returned:** ignoring rows read, residual filters, and pages visited.
- **Creating overly wide covering indexes:** increases storage, write costs, and cache pressure.
- **Overlooking large columns:** adding JSON, text, or long strings into indexes can bloat them.
- **Ignoring the write workload:** read improvements can slow down `INSERT`/`UPDATE`/`DELETE`.
- **Measuring with unstable caches:** comparing a warm-cache run with a cold-cache run leads to wrong conclusions.
- **Failing to check for N+1 queries:** moving lookups into application code can create extra round trips.
- **Reorganizing data for a single query:** can destroy locality for other workloads or raise maintenance overhead.

## Checklist for Evaluating Read Cost

- [ ] Identified how many rows and how many columns the query needs.
- [ ] Distinguished logical reads, buffer reads, and physical I/O according to the DBMS.
- [ ] Checked page counts read and degree of locality.
- [ ] Identified whether the access path is sequential, random, or mixed.
- [ ] Checked lookup/heap fetch counts and loop iterations.
- [ ] Compared rows read against rows returned.
- [ ] Evaluated selectivity and the tipping point between lookup and scan.
- [ ] Checked cache state, I/O latency, IOPS, throughput, and queues.
- [ ] Considered covering indexes, large columns, clustering, and batching.
- [ ] Re-measured both read and write workloads after changes.

Random reads, sequential reads, and table lookups are all parts of the same data path. An index only helps locate rows; final performance still depends on how many pages must be fetched, where they live, caching, storage hardware, and extra lookups. By combining execution plans with page statistics, I/O metrics, selectivity, and real workloads, a team can decide when to use an index, when to accept a scan, and how to cut read costs without degrading write operations.
