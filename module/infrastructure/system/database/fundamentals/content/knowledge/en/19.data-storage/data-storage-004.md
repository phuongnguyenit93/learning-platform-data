# Sequential Reads, Random Reads, and I/O Cost

A reporting query needs to read millions of records. There are two very different ways to access data: reading data pages **sequentially one after another**, or jumping to many scattered locations to fetch individual required pages. On hard disk drives, the second approach can spend considerable time positioning the read head; on SSD/NVMe drives, random access latency is dramatically lower, yet still incurs overhead and throughput limits.

The concepts of **sequential I/O** and **random I/O** explain why a full table scan is sometimes faster than an index scan, why the same SQL query can be fast with a warm cache but slow with a cold cache, and why physical data layout affects performance.

This lesson belongs to the **Data Storage** chapter of the **DATABASE_FUNDAMENTALS** module, connecting how a DBMS organizes tables, data pages, indexes, buffer caches, SQL queries, and storage operations. Examples use PostgreSQL; the I/O principles apply to other relational systems as well, even though page sizes, caching mechanisms, and optimizers differ.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain sequential reads and random reads based on the access order of data regions.
2. Distinguish **latency**, **throughput**, **IOPS**, and I/O operation size.
3. Describe the access characteristic differences between HDDs, SATA SSDs, and NVMe SSDs.
4. Understand how a DBMS reads and writes pages through its buffer cache and the operating system.
5. Explain when `Seq Scan`, `Index Scan`, and `Bitmap Heap Scan` may be appropriate.
6. Read the `Buffers` metrics in `EXPLAIN (ANALYZE, BUFFERS)` and avoid mistaking `shared read` for a guaranteed physical disk read.
7. Understand the impact of selectivity, locality, row width, indexes, and table organization on I/O cost.
8. Propose workload-based measurement and data-access optimization approaches instead of relying merely on drive type names.

## 2. What Is I/O in a Database System?

**I/O (Input/Output)** is the transfer of data between processing and storage layers. In a DBMS, I/O operations typically involve reading or writing data blocks from a storage device into memory, or flushing data from memory down to storage.

A query may need to:

- Read pages containing table data rows.
- Read index pages to find row locations.
- Read heap/table pages holding actual rows after obtaining addresses from an index.
- Write WAL (write-ahead log), data pages, index pages, or temporary data when sorts/hashes spill from memory.

### 2.1. Data Layers

```mermaid
flowchart TB
    A["SQL / application"] --> B["DBMS executor"]
    B --> C["DBMS buffer cache"]
    C -->|Cache hit| D["Page already in RAM"]
    C -->|Cache miss| E["OS / page cache"]
    E -->|In OS cache| F["Operating system RAM"]
    E -->|Not cached| G["Storage device"]
    G --> H["HDD / SSD / NVMe"]
```

This diagram is a conceptual model. A DBMS page request may be satisfied by the DBMS buffer cache, the OS page cache, or the storage device. Therefore, saying “the query read 1,000 pages” does not automatically mean the physical device executed 1,000 reads.

### 2.2. Pages, Blocks, and Sectors Are Not the Same Concept

- **Database page:** the logical unit of data managed by the DBMS inside table/index files. PostgreSQL commonly uses 8 KiB pages in default builds.
- **OS page / filesystem block:** the unit used by the operating system and filesystem to manage caches, allocations, or I/O.
- **Device sector / I/O block:** the unit read/written by or reported to the OS by the storage device.

These units can differ in size and do not necessarily map one-to-one. A DBMS may request one page, while the OS or device performs I/O at another granularity, merges requests, or performs read-ahead.

### 2.3. Page Example in PostgreSQL

In PostgreSQL, a table is stored as pages; each page can hold multiple tuples (rows). When needing a row, the DBMS typically reads the entire page containing that row rather than fetching just a few bytes of the tuple.

If multiple target rows live on the same page, a single page load can serve multiple rows. If each row sits on a different page, the query may need to access many more pages. This is a key aspect of **locality**.

## 3. Sequential I/O and Random I/O

### 3.1. Sequential I/O

Sequential I/O accesses data regions in contiguous or nearly contiguous order. Examples:

- Reading all pages of a table from start to finish.
- Reading a large region of a log file.
- Scanning a partition in physical order.
- Reading a range of data placed contiguously.

Common characteristics:

- Can leverage read-ahead and large I/O requests.
- Reduces head repositioning on HDDs.
- Easily achieves high throughput when data is contiguous and devices support large transfers.
- Well suited for large scans, backups, exports, or broad analytical reads.

### 3.2. Random I/O

Random I/O accesses scattered data locations without contiguous physical order. Examples:

- Looking up a key in a B-tree index and reading a heap page at an arbitrary location.
- Fetching many rows from a list of non-adjacent IDs.
- A `JOIN` performing repeated lookups into a large table.
- Updating many rows scattered across different pages.

Common characteristics:

- May require many individual page positioning/read operations.
- On HDDs, seek time and rotational latency make random reads dramatically slower than sequential reads of the same data volume.
- On SSD/NVMe drives there are no mechanical heads, yet random I/O still has latency, controller overhead, flash translation mapping, queue overhead, and IOPS limits.
- Can be efficient when only a tiny fraction of table rows is needed and an index leads directly to the required pages.

### 3.3. Visual Illustration

```mermaid
flowchart LR
    subgraph Sequential["Sequential read"]
        A1["Page 1"] --> A2["Page 2"] --> A3["Page 3"] --> A4["Page 4"]
    end
    subgraph Random["Random read"]
        B1["Page 1"]
        B2["Page 17"]
        B3["Page 4"]
        B4["Page 29"]
        B1 -.-> B2
        B2 -.-> B3
        B3 -.-> B4
    end
```

The arrows illustrate access order only. Random I/O does not mean the data itself is “random” or that SQL result rows are shuffled; it describes the **order in which physical/logical pages are accessed**.

## 4. Four Metrics to Distinguish

I/O performance cannot be described by a single number.

| Metric | Meaning | Common Units |
|---|---|---|
| **Latency** | Time to complete a single I/O request | µs, ms |
| **Throughput** | Amount of data transferred per unit of time | MB/s, GB/s |
| **IOPS** | Number of I/O operations completed per second | operations/second |
| **I/O size** | Amount of data transferred per operation | KiB, MiB |

### 4.1. Latency

Latency measures the time from submitting a read/write request until completion. For workloads with many small, mutually dependent operations, low latency is crucial: a query may have to wait for one read to finish before learning which address to read next.

Do not compare two devices using only a single advertised latency number. Real-world latency depends on I/O size, queue depth, read/write mix, concurrent load, caches, and device state.

### 4.2. Throughput

Throughput measures how much data is transferred per second. Large sequential reads typically utilize throughput well because the device and OS can coalesce data into continuous transfer streams.

For example, if a workload sequentially reads 2 GiB of data at 500 MiB/s, ideal transfer time is roughly:

```text
2,048 MiB / 500 MiB/s ≈ 4.1 seconds
```

This is an illustrative calculation excluding CPU processing, cache misses, decoding, I/O contention, and other overheads.

### 4.3. IOPS (Operations Per Second)

IOPS is especially useful when a workload consists of many small requests. A high-IOPS device can serve more random I/O requests per second, though IOPS alone does not tell you how many bytes each request carries.

Hypothetical example:

```text
5,000 IOPS × 4 KiB ≈ 19.5 MiB/s
```

If each request is only 4 KiB, 5,000 operations/sec yields roughly 19.5 MiB/s of data. With larger I/O sizes, throughput can differ substantially.

### 4.4. Queue Depth and Parallelism

**Queue depth** is the number of I/O requests pending or executing concurrently. Some devices, particularly NVMe, support multiple queues and high request parallelism.

Increasing queue depth can increase throughput/IOPS up to a point, yet can also raise per-request latency as requests wait longer in queues. A DBMS workload may fail to exploit full parallelism if reads depend sequentially on one another.

**No single metric represents every workload.** Measure with the right I/O size, read/write mix, concurrency, and latency percentiles.

## 5. HDD, SATA SSD, and NVMe SSD

### 5.1. HDD — Magnetic Disk Drive

HDDs use spinning platters and mechanical read/write heads.

- Sequential reads are relatively fast because the head tracks contiguous regions.
- Random reads are usually slow due to track seeking and waiting for the target sector to rotate under the head.
- Increasing scattered accesses can sharply raise total execution time.
- Latency depends on RPM, data placement, and I/O scheduling.

Consequently, on HDDs, data locality and minimizing random reads are extremely valuable.

### 5.2. SATA SSD

SSDs store data in NAND flash with no mechanical heads:

- Random reads are dramatically faster than HDDs.
- Sequential reads also achieve high throughput.
- The SATA interface imposes bandwidth ceilings compared to modern NVMe buses.
- The flash controller must map logical addresses to NAND locations and manage wear leveling and garbage collection.

SSDs drastically cut mechanical seek overhead, but do not make random I/O free.

### 5.3. NVMe SSD

NVMe is a storage protocol built for flash devices attached over PCIe:

- Supports many submission/completion queues and parallel processing.
- Can deliver high IOPS and throughput.
- Offers low latency when device and workload are configured properly.
- Still bounded by NAND, controller, thermals, cache capacity, queues, PCIe lanes, and write load.

### 5.4. General Comparison

| Characteristic | HDD | SATA SSD | NVMe SSD |
|---|---|---|---|
| Mechanism | Spinning platters, mechanical head | NAND flash, SATA interface | NAND flash, PCIe/NVMe interface |
| Random read | High positioning cost | Much faster than HDD | Typically better IOPS/latency capability |
| Sequential throughput | Good for contiguous data | High, capped by SATA bandwidth | Potentially very high |
| I/O parallelism | Limited by mechanics and controller | Per controller/interface | Multiple queues, high parallelism |
| Cost per GB | Usually low | Higher than HDD | Often higher or tier-dependent |

These descriptions reflect tendencies, not speed guarantees. A fast HDD on sequential streams can beat a weak SSD in a given workload; an overloaded or thermally throttled NVMe drive can also perform below expectations.

## 6. Locality and Caching: Why Can Subsequent Reads Be Faster?

### 6.1. Temporal Locality

**Temporal locality** is the tendency for recently accessed data to be accessed again soon—for example, an application repeatedly reading popular product details.

If the page remains in the buffer cache or OS page cache, the DBMS can read from RAM instead of hitting storage.

### 6.2. Spatial Locality

**Spatial locality** is the tendency for data near recently accessed locations to be used next. Sequential reads exploit spatial locality: after the current page, the next page is likely needed as well.

Operating systems and devices may use **read-ahead/prefetch** to load subsequent data proactively, reducing wait time during sequential scans.

### 6.3. PostgreSQL Buffer Cache

PostgreSQL uses `shared_buffers` as a server-wide shared memory page buffer. When a page is in the buffer, queries can read from RAM. When absent, PostgreSQL requests the page from the storage manager; the OS may serve it from the page cache before touching the device.

Thus:

- **Cache hit:** the page is already in shared buffers.
- **Cache miss:** the page is not in shared buffers, so PostgreSQL issues a read request.
- A read into shared buffers can still be served from the OS cache, without necessarily causing a physical disk read.

### 6.4. Warm Cache and Cold Cache

Running the same query repeatedly can yield very different timings:

- The first run reads many pages absent from caches.
- Subsequent runs may find many pages already in shared buffers or the OS cache.
- If the working set exceeds RAM or competing workloads evict pages, hit rates drop.

Do not declare a query “optimized” simply because the second run was fast. When benchmarking, clarify whether the target is warm cache, cold cache, or a mixed production-like state. Never drop OS caches on production servers for benchmarking.

## 7. Sequential Scan and Index Scan in PostgreSQL

A SQL statement can be executed through multiple physical plans. Two common options are scanning the table sequentially and accessing via an index.

### 7.1. Sequential Scan (`Seq Scan`)

`Seq Scan` reads table pages in scan order. It is suitable when:

- Most of the table's rows are needed.
- The table is small and full-scan cost is low.
- Filter predicates are non-selective (returning a large percentage of rows).
- No suitable index exists.
- Sequential reading is cheaper than many scattered page accesses.

Example:

```sql
SELECT COUNT(*)
FROM storage_lab.events;
```

The query must inspect the whole table to count rows; sequential scanning is usually reasonable, though the exact plan depends on statistics and configuration.

### 7.2. Index Scan

`Index Scan` uses an index to find matching keys, then may read heap pages holding the corresponding rows.

For example, fetching a small number of events for tenant 17 within a time range:

```sql
SELECT tenant_id, occurred_at, event_type
FROM storage_lab.events
WHERE tenant_id = 17
  AND occurred_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-01-02 00:00:00+00';
```

With an appropriate index and a selective predicate, an index scan can avoid reading most of the table. However, if matching rows are scattered across many heap pages, lookups can produce significant random I/O.

### 7.3. Bitmap Heap Scan

`Bitmap Index Scan` can collect matching tuple locations from the index; `Bitmap Heap Scan` then groups those locations by page to read the heap more efficiently. This is useful at intermediate selectivity: more matching rows than suit a single-tuple index scan, yet not enough to favor a full table scan.

### 7.4. There Is No Rule That “Having an Index Is Always Faster”

| Scenario | Potentially Suitable Plan | Reason |
|---|---|---|
| Small table | `Seq Scan` | Scanning the whole table is cheap; no index lookup needed |
| Returning 0.1% of rows via selective key | `Index Scan` | Reads far fewer pages than full table |
| Returning a moderate fraction, scattered pages | `Bitmap Heap Scan` | Groups locations by page, reducing scattered random reads |
| Returning most of the table | `Seq Scan` | Sequential reading can be cheaper than repeated index + heap lookups |
| Selecting only indexed columns, all-visible pages | `Index Only Scan` may occur | Can avoid heap fetches |

Percentages like 0.1% or “most” are illustrative only. Break-even points depend on row size, page count, clustering/dispersion, cache state, storage hardware, statistics, and CPU cost.

## 8. Why Can an Index Scan Cause Random I/O?

A B-tree index stores keys and tuple locations. When looking up a key:

1. The DBMS reads B-tree pages to find the target key range.
2. Index entries provide tuple locations in the heap.
3. The DBMS reads corresponding heap pages to retrieve non-indexed columns and verify visibility.

If matching tuples span widely separated heap pages, the DBMS may read many scattered pages. On HDDs, seek cost is high; on SSD/NVMe, it is lower yet still consumes IOPS, bandwidth, and CPU.

### 8.1. Index Only Scan

If a query only needs columns present in the index, PostgreSQL can use `Index Only Scan`. However, PostgreSQL still must confirm MVCC visibility. The **visibility map** tracks pages confirmed to be all-visible; when marked eligible, PostgreSQL can skip heap fetches for those tuples.

In the lab section in Section 10, the index `events_tenant_time_idx` is created on `(tenant_id, occurred_at)` with `INCLUDE (event_type)`. Because the sample query selects only those three columns, the index covers the required output. Once data stabilizes, `VACUUM` helps update the visibility map; `Index Only Scan` is still not guaranteed if pages are not all-visible or if another plan is cheaper.

### 8.2. Clustering and Heap Locality

If rows sharing key groups are stored near one another in the heap, index scans may need fewer scattered pages. PostgreSQL provides `CLUSTER` to rewrite a table in the order of an index at execution time.

```sql
CLUSTER storage_lab.events USING events_tenant_time_idx;
```

Run this command after creating the table and index in the lab section in Section 10. `CLUSTER` is a maintenance operation that can consume heavy I/O, acquire strong locks, and require adequate temporary space; it **does not preserve order** as new rows are subsequently `INSERT`ed or `UPDATE`d. Do not run it on production just to experiment.

## 9. Selectivity, Row Width, and Access Cost

### 9.1. Selectivity

**Selectivity** describes how selective a predicate is—often thought of as the fraction of rows matching the condition out of total rows.

Example on a 1,000,000-row table:

- Predicate returns 100 rows: 0.01% selectivity.
- Predicate returns 100,000 rows: 10% selectivity.
- Predicate returns 900,000 rows: 90% selectivity.

When few rows are needed, an index usually helps. When nearly the whole table is needed, a sequential scan can be faster by avoiding numerous scattered heap accesses.

### 9.2. Row Width

A wider row holds more columns/bytes, so fewer rows fit per page. For the same number of rows read, a table with wide rows may span more pages.

If a query needs only 2 columns yet uses `SELECT *`, the DBMS and application may read and transfer far more data than required. Selecting only needed columns does not always reduce heap page reads proportionally, but it can lower I/O, memory, and network usage, and enable index-only scans when a covering index exists.

### 9.3. Estimating Read Cost

An intuitive model:

```text
Sequential read time
≈ startup latency + data size / throughput

Serialized random read time
≈ number of requests × latency per request
```

The second formula is an approximation when requests are dependent and mostly serialized. With higher queue depth and parallelism, multiple requests run concurrently; throughput and latency then depend on how the device handles queues.

### 9.4. Estimation Example

Suppose 10,000 rows must be retrieved:

- Approach A sequentially reads 200 MiB of data at 400 MiB/s: ideal transfer time is roughly 0.5 seconds.
- Approach B reads 10,000 individual pages sequentially-dependent at 0.2 ms each: I/O time is roughly 2 seconds.

These are hypothetical numbers for illustration, not hardware benchmarks. If pages are already cached, Approach B can be much faster; if I/O is parallelized, total duration also changes.

## 10. Creating Lab Data and Observing PostgreSQL Plans

This section creates a test table with 500,000 events ordered over time per tenant. Run only in a learning database; actual sizes depend on version, encoding, page layout, and storage.

### 10.1. Creating the Table and Loading Data

```sql
CREATE SCHEMA storage_lab;

CREATE TABLE storage_lab.events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO storage_lab.events
    (tenant_id, occurred_at, event_type, payload)
SELECT
    ((g % 100) + 1)::INTEGER,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + g::DOUBLE PRECISION * INTERVAL '1 second',
    CASE
        WHEN g % 5 = 0 THEN 'purchase'
        WHEN g % 5 = 1 THEN 'login'
        ELSE 'view'
    END,
    repeat('x', 200)
FROM generate_series(1, 500000) AS gs(g);
```

Create an index for queries by tenant and time range:

```sql
CREATE INDEX events_tenant_time_idx
ON storage_lab.events (tenant_id, occurred_at)
INCLUDE (event_type);

ANALYZE storage_lab.events;
```

`ANALYZE` updates statistics so the planner can estimate row counts. To try `Index Only Scan`, run `VACUUM (ANALYZE)` once data stabilizes; achieving all-visible depends on updates and visibility states.

### 10.2. Query Reading Most of the Data

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM storage_lab.events;
```

The planner typically considers `Seq Scan` or `Parallel Seq Scan` since the whole table must be checked. Do not require a fixed scan type: results depend on statistics, configuration, and cache state.

### 10.3. Selective Query by Tenant and Time

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT tenant_id, occurred_at, event_type
FROM storage_lab.events
WHERE tenant_id = 17
  AND occurred_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-01-02 00:00:00+00';
```

With the `(tenant_id, occurred_at)` index, the planner can pick `Index Scan`, `Bitmap Heap Scan`, or `Index Only Scan` depending on estimated rows, visibility map, caching, and cost. Having the equality column `tenant_id` first followed by the time range matches B-tree column ordering.

### 10.4. Reading `EXPLAIN (ANALYZE, BUFFERS)`

Common fields:

| Field | Meaning |
|---|---|
| `Seq Scan` | Sequential scan of a relation |
| `Index Scan` | Looks up index, typically followed by reading heap pages for rows |
| `Bitmap Index Scan` | Builds a bitmap of tuple locations from an index |
| `Bitmap Heap Scan` | Reads heap pages marked by the bitmap |
| `Index Only Scan` | Can retrieve data from the index and skip heap reads when visibility allows |
| `actual rows` | Actual rows produced by the node |
| `loops` | Number of times the node was executed |
| `Buffers: shared hit` | Pages found in shared buffers |
| `Buffers: shared read` | Pages loaded into shared buffers; may come from OS cache or device |
| `temp read/written` | I/O for temporary data, e.g., sorts/hashes spilling from memory |

**Do not equate `shared read` with physical disk reads.** PostgreSQL records pages that had to be read into shared buffers; the OS may have already cached them. Deeper analysis requires combining OS, device, and other I/O metrics.

`EXPLAIN` only produces an estimated plan; `EXPLAIN ANALYZE` executes the query and measures actual runtime. When comparing plans, inspect estimated vs. actual rows, `Buffers`, timings, loop counts, and intermediate nodes.

## 11. Effects of Caching and Planner Configuration

### 11.1. `random_page_cost` and `seq_page_cost`

PostgreSQL uses planner cost parameters such as:

- `seq_page_cost`: relative cost of a sequentially read page.
- `random_page_cost`: relative cost of a randomly read page.
- `effective_cache_size`: estimate of cache available to a query; this is a planner hint, **not RAM allocated by PostgreSQL**.

These values are **relative cost units**, not milliseconds. They influence plan selection without changing physical device speed.

### 11.2. Why You Shouldn't Lower `random_page_cost` Arbitrarily

SSD/NVMe drives handle random reads better than HDDs, so some systems tune planner costs to match real hardware. However, lowering `random_page_cost` too far can cause:

- The planner to pick `Index Scan` for queries needing too many rows.
- Numerous scattered heap fetches becoming slower than `Seq Scan`.
- Inaccurate cache assumptions leading to suboptimal plans.

Only adjust settings after measuring representative workloads, inspecting plans, and comparing before/after metrics. Never copy online “optimal” parameters blindly across all servers.

### 11.3. `shared_buffers` and OS Page Cache

`shared_buffers` controls PostgreSQL's internal page buffer memory. The OS also maintains a page cache for data files. Increasing `shared_buffers` does not automatically speed up every query; it can shrink the OS cache, increase memory pressure, or bring no benefit if the working set and workload do not match.

Cache tuning requires looking at:

- Active working set size.
- Actual hit/read ratios.
- Memory needed by other processes.
- Cache contention across tables and indexes.
- Total RAM and environment/container limits.

## 12. Organizing Data to Improve Locality

### 12.1. Physical Ordering and `CLUSTER`

If an application frequently queries by `tenant_id` and `occurred_at`, having physical locality along those columns can reduce page reads for range queries. PostgreSQL `CLUSTER` can sort the table by an index, though it does not preserve order on subsequent writes.

Clustering makes sense when:

- A dominant, stable query pattern exists.
- Table rewrite/maintenance cost is acceptable.
- Benefits are verified via buffer reads, latency, and throughput.

### 12.2. Partitioning and Partition Pruning

For very large time-series tables, partitioning by month/day or tenant can match the workload. When query predicates narrow down required partitions, **partition pruning** skips irrelevant partitions.

Partitioning does not automatically speed up every query: if a query spans the entire history, the DBMS still reads many partitions. Choose partition keys based on query patterns and retention policies.

### 12.3. BRIN for Physically Correlated Data

PostgreSQL BRIN (Block Range Index) stores summary values per range of pages. It can be very compact and effective on large tables where values like timestamps increase nearly in storage order. BRIN identifies block ranges that might contain matching values, and the DBMS reads and filters those pages; it does not point to individual tuples like a B-tree.

If data is inserted in timestamp order and queried mostly by time range, BRIN can be a good fit:

```sql
CREATE INDEX events_occurred_at_brin
ON storage_lab.events USING BRIN (occurred_at);
```

If timestamps arrive out of order or updates break physical correlation, BRIN effectiveness drops. Measure false positives and heap blocks read.

### 12.4. Reading Only Needed Columns

`SELECT *` can increase the amount of data read, processed, and transferred over the network, especially with large payload columns. Selecting only needed columns helps:

- Reduce bytes transferred to the application.
- Reduce memory and processing overhead.
- Enable covering/index-only access when an index holds all needed columns.
- Avoid reading oversized out-of-line data unnecessarily in certain plans.

However, column projection does not guarantee heap page reads shrink proportionally to column count; pages holding tuples may still need to be read to extract selected columns.

## 13. Writing Data: Sequential WAL and Scattered Page Updates

Sequential vs. random reads are only half of I/O. For write workloads, a DBMS typically coordinates:

- Writing WAL to protect changes before data pages flush.
- Updating heap pages containing rows.
- Updating corresponding index pages.
- Flushing dirty pages to storage via checkpoints/background writers.
- Writing temporary data when sorts/hashes spill to disk.

WAL is usually written in a more sequential log stream than scattered heap/index updates. That reduces random write cost at commit time, yet **does not eliminate** the eventual need to flush modified data and index pages.

### 13.1. Updating Many Scattered Rows

An `UPDATE` across many random keys can dirty many pages and index entries. When checkpoints or background writers push those pages to storage, random write traffic increases.

### 13.2. Batching and Write Ordering

Grouping changes reasonably into transactions/batches reduces round-trip overhead and takes advantage of group commit. However, overly large batches can:

- Hold locks for long durations.
- Increase WAL generation and checkpoint pressure.
- Lengthen rollback times.
- Create bursts of dirty pages impacting other workloads.

Therefore, batch size should be tuned based on latency, throughput, WAL generation, lock waits, and recoverability.

## 14. Benchmarking and Safe I/O Monitoring

### 14.1. Measuring the Right Workload

A useful benchmark must specify:

- Read/write ratio.
- I/O size (e.g., 4 KiB, 8 KiB, 64 KiB).
- Sequential vs. random access.
- Queue depth and concurrency level.
- Warm vs. cold cache state.
- Whether the working set fits in RAM.
- Latency percentiles (p50, p95, p99), throughput, and IOPS.

Never compare two devices using benchmarks with differing block sizes, queue depths, and cache states.

### 14.2. Observability Tools

| Tool / Metric | Used to Understand |
|---|---|
| `EXPLAIN (ANALYZE, BUFFERS)` | SQL plan, row counts, shared buffer hits/reads, temp I/O |
| `pg_stat_database` | Database-level block read/hit statistics |
| `pg_statio_user_tables` | Per-table block hit/read statistics |
| `track_io_timing` | I/O timing recorded by PostgreSQL, with environment-dependent overhead |
| `pg_stat_io` (PostgreSQL 16+) | I/O statistics by backend/object/context in supported versions |
| `iostat` or equivalent OS tools | Device utilization, throughput, IOPS, latency/queues |
| `pgbench` | Generates transactional workloads to measure DBMS throughput and latency |

Statistics accumulate from reset or startup; inspect sampling intervals and deltas rather than relying on a single cumulative total.

### 14.3. Recommended Measurement Process

1. Select representative queries and document expected correct results.
2. Run `EXPLAIN` to view the estimated plan.
3. Run `EXPLAIN (ANALYZE, BUFFERS)` in a test environment to inspect actual rows and buffers.
4. Repeat runs to separate cold cache and warm cache behavior; document how each state is established.
5. Monitor devices with OS tools, not solely DBMS counters.
6. Change one factor at a time: index, predicate, partition, cache, or planner setting.
7. Compare p95/p99 latency, throughput, IOPS, buffer reads, and CPU resources.
8. Verify data correctness and write overhead after adding indexes or changing layout.

**Never clear OS caches, stop databases, or run destructive benchmarks on production** without an approved maintenance procedure. Benchmark tools can generate heavy I/O load and disrupt live services.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Random I/O only exists on HDDs.” | SSD/NVMe drives also experience random I/O; only characteristics and costs differ. |
| “SSDs make sequential and random reads cost the same.” | SSDs eliminate mechanical seeks, yet still have latency, IOPS, queue, and controller/flash limits. |
| “Having an index is always faster than Seq Scan.” | When needing most of a table, sequential scanning can be cheaper than scattered heap lookups. |
| “`shared read` in EXPLAIN definitely means a physical disk read.” | The page may have been served from the OS page cache. |
| “Index Scan only reads the index.” | It typically reads heap pages to retrieve rows and verify visibility, unless an eligible index-only scan applies. |
| “Index Only Scan never reads the heap.” | The visibility map can still force PostgreSQL to perform heap fetches to verify tuples. |
| “High IOPS means high throughput.” | I/O size matters; many small I/Os can yield lower throughput than one large stream. |
| “Increasing queue depth always lowers latency.” | Deeper queues can raise throughput, yet also make individual requests wait longer. |
| “Increasing `shared_buffers` always improves speed.” | Effectiveness depends on working set, RAM, OS cache, and workload. |
| “`CLUSTER` keeps a table permanently ordered by the index.” | `CLUSTER` sorts at execution time; subsequent writes do not maintain order. |
| “Partitioning makes every query faster.” | Biggest gains come when pruning skips unneeded partitions; full-history queries still read required data. |
| “Optimizing I/O is just buying a faster drive.” | Indexes, locality, selectivity, caching, query plans, and access patterns all matter. |

## 16. Practice Exercises

### Exercise 1. Distinguishing Latency and Throughput

A query sequentially reads 1 GiB of data. The device achieves 256 MiB/s throughput. Estimate the ideal transfer time excluding CPU and other overheads. Why is this not a guaranteed query runtime?

### Exercise 2. Calculating Throughput from IOPS

A workload executes 8,000 IOPS, each 8 KiB. Calculate the approximate theoretical throughput in MiB/s. Name two factors that can cause actual throughput to differ.

### Exercise 3. Choosing a Scan Plan

A table has 10 million rows:

- Query A needs 100 rows by unique key.
- Query B needs 8 million rows.

Explain why `Index Scan` may fit Query A while `Seq Scan` may fit Query B. Why can you not conclude solely from row percentages without considering caching and locality?

### Exercise 4. Reading EXPLAIN

A plan reports `Buffers: shared hit=900 read=100`. Explain both numbers. Why can you not conclude the physical device read exactly 100 pages?

### Exercise 5. Choosing an Index

A very large event table has data inserted roughly in chronological order and queries typically filter by time range. Compare B-tree and BRIN in this scenario. State when BRIN can become ineffective.

### Exercise 6. Evaluating Configuration Changes

A DBA lowers `random_page_cost` aggressively so PostgreSQL picks `Index Scan` more often. Give two scenarios where this change could slow queries down and outline an appropriate before/after measurement procedure.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** 1 GiB = 1,024 MiB; ideal transfer time is `1,024 / 256 = 4 seconds`. Actual runtime depends on startup latency, caching, CPU, tuple processing, contention, OS overhead, and competing I/O.

**Exercise 2.** `8,000 × 8 KiB = 64,000 KiB/s = 62.5 MiB/s`. Actual results depend on latency, queue depth, read/write ratio, device hardware, protocol overhead, caching, and parallelism.

**Exercise 3.** Query A needs very few rows; an index pinpoints them directly. Query B needs most of the table; traversing an index and reading scattered heap pages can cost more than sequential scanning. However, warm caches, clustered data, row width, and storage hardware can shift the break-even point.

**Exercise 4.** `shared hit=900` means 900 pages were found in shared buffers; `shared read=100` means 100 pages were loaded into shared buffers. The OS page cache may have served those reads, so you cannot conclude 100 physical device reads occurred.

**Exercise 5.** B-tree locates exact keys/ranges finely and suits varied selective queries, at higher storage and maintenance cost. BRIN is tiny, summarizing block ranges, and suits large tables physically correlated with time. If timestamps are distributed randomly or updates break correlation, BRIN can flag many unrelated blocks and force reading/filtering many pages.

**Exercise 6.** Queries returning most of the table may get forced into `Index Scan` with excessive heap fetches; scattered data on HDD or cold caches makes random I/O costly. Queries with bad selectivity estimates or non-covering indexes can also get poor plans. Process: pick representative workloads, capture plans and metrics before/after, measure cold/warm caches, p95/p99, buffers, IOPS/throughput, and verify results; apply config changes only with supporting evidence.

</details>

## 17. Summary

- **Sequential I/O** accesses contiguous or nearly contiguous regions, generally leveraging read-ahead and throughput; **random I/O** accesses scattered pages, sensitive to latency and IOPS.
- HDDs suffer heavy mechanical seek penalties; SSD/NVMe drives reduce this overhead, yet random access still consumes resources and is not identical to sequential reads.
- DBMSs operate in pages across multiple cache layers. `shared read` is not necessarily a physical disk read because the OS page cache can serve requests.
- `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, and `Index Only Scan` are distinct execution plans; selection depends on selectivity, row width, locality, caches, statistics, and costs.
- B-tree, BRIN, partitioning, clustering, and projecting only needed columns can improve locality or reduce page reads, though each choice carries write and maintenance costs.
- WAL is generally written sequentially as a log stream; heap/index pages still must be written later. Sequential and random reads/writes coexist within a workload.
- Performance measurement must evaluate latency, throughput, IOPS, I/O size, queue depth, cache state, and execution plans together; never optimize by guesswork.

When analyzing a slow query, ask: **“How many pages does it need, are the pages contiguous or scattered, are the pages already cached, and how many accesses does the plan perform?”** The answers will guide whether to add an index, rewrite the query, improve locality, or tune storage.
