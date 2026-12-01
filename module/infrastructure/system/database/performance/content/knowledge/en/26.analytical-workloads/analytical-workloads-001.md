# Row-Oriented vs. Column-Oriented Access in Analytical Queries

An analytical query typically reads many rows while needing only a small subset of columns for filtering, grouping, and aggregating. Conversely, an OLTP transaction usually looks up a few rows by key and then reads or updates multiple attributes of those rows. These two access patterns have very different characteristics. **Row-oriented storage** places the columns of the same row close together; **column-oriented storage** places the values of the same column or groups of values from the same column close together. How data is organized affects I/O volume, compressibility, CPU decoding cost, memory, parallelism, and write overhead.

This lesson belongs to the **Analytical Workloads** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains a database performance tuning methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; its content guides index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory issues, and verifying results after tuning. When optimizing analytical queries, you need to understand whether data is stored by row or by column, how many columns/rows the engine actually reads, and whether the current layout fits the query mix.

## 1. Two Ways of Organizing Data

Suppose we have a `sales` table with the following columns:

```text
sale_id, sale_time, customer_id, region_id,
product_id, quantity, unit_price, status, note
```

An OLTP system typically looks up a transaction by `sale_id` and needs many attributes of that single row. A revenue report might scan tens of millions of transactions while needing only `region_id`, `sale_time`, and `quantity * unit_price`.

### 1.1. Row-oriented storage

In a row store, the values of a row are stored close together in a row format. A simple way to visualize this:

```text
Row 1: [sale_id | sale_time | customer_id | region_id | product_id | ...]
Row 2: [sale_id | sale_time | customer_id | region_id | product_id | ...]
Row 3: [sale_id | sale_time | customer_id | region_id | product_id | ...]
```

When finding a row by primary key, the engine can locate the page containing the row and read multiple columns of that row in relatively few memory/storage accesses. This is why a row store is generally well suited for point lookups, row-by-row inserts/updates, and transactions that need many attributes of a small number of rows.

### 1.2. Column-oriented storage

In a column store, values of the same column are stored close together, typically in column segments or column chunks:

```text
sale_id:     [101 | 102 | 103 | ...]
sale_time:   [t1  | t2  | t3  | ...]
region_id:   [7   | 3   | 7   | ...]
quantity:    [2   | 1   | 5   | ...]
unit_price:  [10  | 25  | 12  | ...]
status:      [OK  | OK  | VOID| ...]
```

If a query only needs `region_id`, `quantity`, and `unit_price`, a columnar engine can read the corresponding column chunks and skip the remaining columns. Values within the same column typically share a data type and similar distribution, creating opportunities for effective compression and vectorized processing.

This is a conceptual model. Real systems may divide data into row groups, stripes, segments, micro-partitions, or blocks, with their own metadata, dictionaries, encodings, compression, and indexes. A column store does not necessarily store each column in an independent file.

## 2. Why Do Analytical Queries Usually Favor Columnar Access?

Analytical queries typically share three characteristics:

- Reading many rows to compute over a large dataset.
- Using only a subset of the columns in a table.
- Performing scans, filters, aggregates, sorts, and joins over large numbers of rows.

Example revenue report by region:

```sql
SELECT region_id, SUM(quantity * unit_price) AS revenue
FROM sales
WHERE sale_time >= TIMESTAMP '2026-10-01 00:00:00'
  AND sale_time <  TIMESTAMP '2026-11-01 00:00:00'
  AND status = 'OK'
GROUP BY region_id;
```

The query needs `sale_time` and `status` for filtering, `region_id` for grouping, and `quantity` and `unit_price` for summing. Columns such as `customer_id`, `note`, or `product_id` are unnecessary for this result.

In a row store, unused columns may still sit on the pages read during a row scan, depending on the row format and how large/off-row columns are stored. In a column store, the engine can often skip unreferenced column chunks altogether. Therefore, when a table is wide and a query uses only a few columns, a columnar scan can significantly reduce bytes read and data that needs to be decoded.

### 2.1. Benefits of projection pruning

Projection pruning is the elimination of unnecessary columns from the read path and operators. It can reduce:

- Bytes read from storage.
- Bytes decompressed or decoded.
- Data volume fed into filters, joins, and aggregates.
- Memory footprint of intermediate vectors/buffers.
- Data transferred across network exchanges in distributed systems.
- Data serialized and returned to the client.

The benefit is clearest when omitted columns account for a large share of size and the storage engine can genuinely read columns independently. In a row store, omitting columns still reduces output/network traffic and can help covering indexes, but it does not necessarily reduce page scans in proportion to the omitted columns.

### 2.2. Benefits of compression

Columnar layouts often create locality by data type and value. For example, a `status` column has very few distinct values; a `sale_date` column may have many repeated values or increase monotonically over time. The engine can use dictionary encoding, run-length encoding, bit packing, delta encoding, or an appropriate compression codec.

When data compresses well, the system can read fewer bytes from storage. If CPU decompression is fast and data locality is good, decoding cost can be lower than the I/O cost saved. However, compression is not free: data must be encoded/decoded, and compression ratios depend on data distribution, row group size, and codec.

## 3. Why Does OLTP Usually Favor Row-Oriented Access?

A transaction such as updating an order status typically needs to find one row and then read or modify several attributes:

```sql
SELECT order_id, customer_id, status, total_amount
FROM orders
WHERE order_id = :order_id;

UPDATE orders
SET status = 'SHIPPED'
WHERE order_id = :order_id;
```

A row store can access the page containing the row and operate on related columns within the same storage region. It is generally well suited for:

- Point lookups by primary key or unique key.
- Single-row inserts.
- Updates to a small number of rows.
- Key-based deletes.
- Transactions needing multiple columns of the same row.
- Workloads with high concurrency and frequent updates.

A column store can still support certain update patterns, but changing a value may involve encoding, compression units, delta stores, delete bitmaps, or segment merges/rewrites depending on the architecture. Some columnar databases are designed to handle ingestion and mutations efficiently, but you should not assume they share the same characteristics as a row-oriented OLTP engine.

## 4. Comparing Row Store and Column Store

| Criterion | Row-oriented | Column-oriented |
|---|---|---|
| Primary unit of locality | Columns of a single row | Values of the same column/column chunk |
| Point lookup | Usually efficient with an appropriate index | May require dedicated index/metadata structures or reading segments |
| Scan many rows, few columns | May read unneeded row data | Usually reads only selected columns |
| Read many columns of few rows | Usually favorable | May need to stitch multiple column streams |
| Column aggregation | May require scanning pages containing rows | Usually fits vectorized column scans |
| Compression | Can compress by page/row | Usually exploits intra-column locality better |
| Small inserts/updates | Usually favorable | May require delta stores, delete bitmaps, or merges |
| Typical workload | OLTP, transactions | OLAP, warehouse, scans and aggregates |
| Costs to watch | Random I/O, index maintenance, row width | Ingestion/merge, deletes/updates, metadata and segment management |

These are general tendencies, not absolute rules. A row store with good covering indexes can answer certain analytical queries very quickly. A column store can support interactive workloads or near-real-time queries if properly designed.

## 5. How a Row Store Executes an Analytical Query

Suppose the `sales` table is row-oriented and has 500 million rows. A query needs to filter a time range, group by region, and compute revenue.

Without a useful access path, the engine may perform a full table scan:

```text
Table Scan: sales
    |
    v
Filter sale_time/status
    |
    v
Compute quantity * unit_price
    |
    v
Hash Aggregate by region_id
    |
    v
Sort by revenue
```

In a row store, a scan may have to read the pages containing the rows. If rows are wide or have large payloads, the physical data volume read can be large even when the query uses only a few columns. The engine can mitigate this impact with covering indexes, index-only access, partitioning, compression, or row-store-specific optimizations.

### 5.1. Covering index

A covering index contains all columns needed for predicates and output so the engine can return results without going back to read the base table for each row. For example:

```sql
SELECT sale_time, region_id, quantity, unit_price
FROM sales
WHERE region_id = :region_id
  AND sale_time >= :from_time
  AND sale_time < :to_time;
```

An index with keys `(region_id, sale_time)` and included columns `quantity`, `unit_price`, if supported by the DBMS, can reduce lookups back to the main table.

Covering indexes carry trade-offs:

- Increased index size and storage usage.
- Higher INSERT/UPDATE/DELETE cost.
- More vacuum/maintenance work or page splits depending on the engine.
- May improve one query without fitting the overall query mix.

Do not create an index containing every column just to turn a row store into a column store. An index is only beneficial when the query pattern and selectivity fit.

### 5.2. Index-only scans do not always read only the index

Some DBMSs need to verify visibility or check data in the heap/base table before treating a result as index-only. For example, PostgreSQL can use the visibility map to avoid heap fetches for eligible pages; if visibility information is insufficient, heap fetches still occur. Inspect the actual plan and heap fetch count instead of looking only at the operator name.

### 5.3. Partition pruning and range scans

If a row-store table is partitioned by time, predicates on the partition key can eliminate partitions outside the range to read. This reduces page scans at the partition level. Combining partition pruning with indexes or intra-partition scans can be more effective than scanning the entire table.

## 6. How a Column Store Executes an Analytical Query

In a columnar engine, data may be divided into row groups/segments. Each group contains column chunks and metadata. For the example query, the engine can:

1. Read metadata to determine schema and data ranges.
2. Select the columns `sale_time`, `status`, `region_id`, `quantity`, and `unit_price`.
3. Skip partitions, files, or row groups that cannot contain the target dates.
4. Read and decompress the required column chunks.
5. Apply filters over value vectors.
6. Evaluate expressions and aggregate in batches/vectors.
7. Return the grouped results.

```text
Metadata / partition pruning
            |
            v
Select required columns (projection)
            |
            v
Read column chunks / row groups
            |
            v
Decode + vectorized filter
            |
            v
Vectorized expression evaluation
            |
            v
Partial aggregate per worker
            |
            v
Merge/final aggregate
            |
            v
Results
```

Steps can be pipelined and run in parallel. The engine can push filters down to the reader to avoid decoding all values or use metadata to skip row groups before reading. Effectiveness depends on format, layout, statistics, and connector.

### 6.1. Vectorized execution

Instead of processing rows one at a time through an object-oriented loop, a vectorized engine processes a batch of values from the same column or a batch of rows. This approach can:

- Reduce function-call and per-row object management overhead.
- Leverage CPU caches and SIMD/vector instructions.
- Apply predicates to multiple values at once.
- Optimize arithmetic expressions and aggregates by batch.
- Reduce conversion overhead between representations.

Vectorized execution does not automatically make every query fast. If data is skewed, memory is insufficient, or heavy shuffling is required, network and spill can still dominate. Non-vectorized UDFs or data types can also cause the pipeline to fall back to slower processing.

### 6.2. Late materialization

Late materialization is a technique that delays assembling or reconstructing full rows until truly needed. The engine can filter on column vectors first, keep row identifiers/selection vectors for the surviving rows, and only then fetch additional columns or build the output.

For example, a query filters 1 billion rows down to 0.5% using `status` and `sale_time`. The engine can read only the two filter columns first, build the list of matching row positions, and then read `region_id` and `amount` only for those remaining rows. This avoids reading/decoding output columns for rows that are filtered out.

Late materialization is useful when filters have high selectivity and data is organized to allow column access by row position. If the filter retains nearly all rows or subsequent column accesses are non-sequential, the benefit may be small.

## 7. Compression and Encoding in a Column Store

Columnar storage often offers strong compression opportunities because consecutive values share the same type and may repeat or have small deltas.

### 7.1. Dictionary encoding

Instead of storing repeated strings many times, the engine stores a dictionary of unique values and numeric codes representing each value.

Example:

```text
Values:     VN, VN, SG, VN, JP, SG
Dictionary: 0=VN, 1=SG, 2=JP
Codes:      0,  0,  1,  0,  2,  1
```

This can reduce storage size and speed up equality filters when the engine can compare codes directly. If cardinality is very high or the dictionary becomes large, the benefit decreases and metadata can grow.

### 7.2. Run-length encoding

Run-length encoding stores a value together with its consecutive repetition count. For example, `A,A,A,A,B,B,C` can be represented as `(A,4),(B,2),(C,1)`. This technique is effective when data is sorted or has long runs of repeated values.

### 7.3. Delta encoding and bit packing

For numeric data that increases steadily or has small differences, delta encoding stores differences between values rather than full numbers. Bit packing uses just enough bits to represent the values in a block. These techniques can reduce bytes read and improve cache locality.

### 7.4. Compression codecs

Codecs such as Snappy, Zstandard, LZ4, or others trade off compression/decompression speed against compression ratio. Choosing a codec should be based on storage bandwidth, CPU, query patterns, and engine capabilities. Heavy compression codecs can reduce I/O at the expense of decode CPU; fast codecs may use more storage while improving query latency in CPU-bound environments.

## 8. Row Groups, Segments, and Storage Unit Size

Column stores typically group many rows into row groups or segments. The size of this unit affects:

- Compression ratio.
- Effectiveness of min/max pruning and dictionaries.
- Parallelism during scans.
- Amount of metadata and number of files/segments to manage.
- File-opening and task-scheduling overhead.
- Ability to perform random reads or partial updates.

Row groups that are too small can cause metadata overhead, poor compression, and many tiny tasks. Row groups that are too large can increase memory requirements, coarsen pruning granularity, and yield fewer units of parallelism. There is no universal optimal size; start with engine recommendations and measure against your actual data distribution.

### 8.1. Min/max pruning

Each row group can store min/max bounds for a column. If a query filters for October while a row group contains only February dates, the engine can skip that group. Data sorted or clustered by filter columns generally yields tighter, more useful min/max bounds.

### 8.2. Small files and compaction

In a data lake, too many small files increase metadata listing, file-opening, and task-scheduling overhead. Compaction can merge files to reduce overhead. However, compaction also consumes CPU/I/O and can affect ingestion; files that are too large can reduce parallelism or weaken pruning. Measure file count, average size, row group count, and bytes scanned.

## 9. How Can a Row Store Be Optimized for Analytics?

Not every analytical workload needs to move to a column store. A row store can perform well when:

- The table is not overly wide or queries use most columns.
- The dataset fits in cache or queries are highly selective.
- Appropriate indexes/covering indexes exist.
- Partition pruning limits the scan range.
- Queries only need a small subset of rows.
- The system requires continuous updates and low freshness latency.

Supporting techniques:

1. Explicit projection; avoid `SELECT *`.
2. Sargable predicates on partition/index keys.
3. Covering indexes for stable query patterns.
4. Partitioning by time/tenant where appropriate.
5. Statistics/histograms so the optimizer can estimate cardinality accurately.
6. Materialized views or summary tables for repeated aggregates.
7. Read replicas or reporting databases to isolate analytical load.

### 9.1. Materialized views and summary tables

If the same aggregate is computed frequently, results can be precomputed by day/region/product. Reporting queries then read far fewer rows instead of scanning the fact table every time. In return, the system must update or refresh summaries, handle late-arriving data, and define acceptable staleness.

### 9.2. Columnstore indexes on a row-oriented database

Some DBMSs support columnstore indexes or columnar access paths alongside row stores. For example, SQL Server offers columnstore indexes; some other platforms provide dedicated extensions or analytical engines. This allows keeping a row-oriented table for OLTP while using a columnar structure for scans/aggregates.

Columnstore indexes involve build cost, memory, compression, delta rowgroups, or maintenance overhead. Update behavior and concurrency differ by engine/version. Confirm that the query optimizer chooses the columnstore path for target queries and measure its impact on write workloads.

## 10. How Can a Column Store Support Writes and Point Queries?

A column store does not have to write directly into main compressed segments on every INSERT/UPDATE. Some engines use:

- Delta stores or write buffers to accept new writes.
- Delete bitmaps/tombstones to mark deleted rows.
- Background merge/compaction to consolidate data.
- Micro-batch ingestion to group multiple changes.
- Secondary metadata/indexes to locate segments or keys.

This architecture improves ingestion throughput, but can introduce a delay between newly arrived data and optimized segments, as well as background merge activity. Queries may have to read both the delta store and compressed segments.

Point lookups on a column store depend on indexes, clustering, metadata, and key-lookup capabilities. Some analytical databases have secondary indexes or search optimizations; others are not tuned for point lookups like a row-oriented OLTP engine. Benchmark the exact access pattern instead of inferring behavior from the “columnar” label.

## 11. Hybrid Architecture: Combining Row and Column

In real-world systems, an architecture may combine multiple layouts:

```text
Transactional application
       |
       v
Row-oriented OLTP database
       |
       +---- CDC / replication / ETL ---->
                                         |
                                         v
                                Columnar warehouse
                                         |
                                         v
                                  Reporting / OLAP
```

The row store serves transactions and fine-grained updates; data is moved via CDC, replication, or ETL to a columnar warehouse for scans/aggregates. This architecture isolates analytical workloads and allows tuning each system for its workload.

Trade-offs:

- Synchronization lag between OLTP and the warehouse.
- Need to manage CDC lag, schema evolution, replays, and duplicate events.
- Data may be inconsistent for a window of time.
- Additional pipelines, storage, and monitoring to operate.
- Queries requiring the latest data may still need to read from OLTP or use another query path.

Do not route every query to the warehouse if the business requires immediate read-after-write consistency. Define freshness SLOs and how unreplicated data should be handled.

## 12. Choosing a Layout by Query Pattern

Classify queries before choosing row or column storage:

| Query pattern | Usually suitable layout | Reason |
|---|---|---|
| Find one row by primary key, read many attributes | Row store | Columns of a row are close together; index lookup fits well |
| Update status of a few rows | Row store | Row-level mutations and frequent transactions |
| Scan millions of rows while reading only 3 of 40 columns | Column store | Projection pruning reduces bytes read |
| Aggregate numeric columns over many rows | Column store | Column scans, compression, and vectorized aggregation |
| Reporting on rarely changing historical data | Column store/warehouse | Optimized for scans, compression, and parallel analytics |
| Mixed workload, both point lookups and large scans | Hybrid or workload isolation | Each access path uses an appropriate structure |
| Highly selective query on a row store with a covering index | Row store may suffice | Index can read few pages and avoid a full scan |

### 12.1. Ratio of selected columns

If a table has 50 columns and a query uses only 2, a column store has an opportunity to cut data read. If a query uses 45 of 50 columns, projection benefits shrink; a row store may compete well depending on layout, compression, and engine.

Do not decide based on column count alone. A single 2 MB JSON column can occupy more bytes than 20 small numeric columns. Compare compressed bytes, uncompressed bytes, row width, and actual columns read.

### 12.2. Selectivity and locality

A query filtering down to 0.01% of rows may fit index lookups or partition pruning, even on a row store. A query retaining 70% of rows may fit sequential/columnar scans. Selectivity is only one factor; locality, clustering, index depth, and the cost model also matter.

## 13. Reading Execution Plans to Identify Access Patterns

When analyzing a plan, look for:

- Table scan, index scan/seek, or columnar scan.
- Columns actually read (read schema/projection).
- Whether predicates are pushed down to the scan or remain as residual filters.
- Number of partitions, segments, files, or row groups read/skipped.
- Rows read versus rows output.
- Logical/physical reads or bytes scanned.
- Compression/decompression and CPU time if reported by the engine.
- Vectorized/batch mode versus row mode.
- Join strategy, exchange/shuffle, and aggregate stages.
- Memory grant, spill, and temporary I/O.

Operator names vary by DBMS. SQL Server may show Columnstore Index Scan and batch mode; PostgreSQL typically shows Seq Scan, Index Scan, Bitmap Heap Scan, and other nodes; analytical engines may show columnar scan, file scan, row group pruning, or vectorized operators. You cannot infer the entire physical layout from a single operator name.

### 13.1. Estimated rows and actual rows

The optimizer needs to estimate how many rows flow through each operator to choose scan, join, and aggregate strategies. If estimates are off by a wide margin, it may pick a nested loop instead of a hash join, allocate insufficient memory, or pick the wrong access path. Compare estimated rows with actual rows and examine statistics, histograms, and data skew.

### 13.2. Measure bytes read instead of only elapsed time

Elapsed time can vary due to warm caches, CPU contention, or background workloads. Bytes/pages read and rows scanned show the actual work performed. Collect metrics over the same measurement window and distinguish logical reads from physical device I/O.

## 14. Example Comparing Two Query Patterns

### 14.1. Point lookup

```sql
SELECT sale_id, customer_id, sale_time, status, quantity, unit_price
FROM sales
WHERE sale_id = 90000123;
```

The query finds one row and needs multiple columns. A row store with a primary-key index is usually the natural choice. A column store may need to consult metadata/indexes and then read multiple column streams or segments; this capability depends on the engine.

### 14.2. Analytical scan

```sql
SELECT region_id, SUM(quantity * unit_price) AS revenue
FROM sales
WHERE sale_time >= TIMESTAMP '2026-10-01 00:00:00'
  AND sale_time <  TIMESTAMP '2026-11-01 00:00:00'
  AND status = 'OK'
GROUP BY region_id;
```

The query reads many rows but few columns and aggregates by group. A columnar scan can read only the five required columns, leverage min/max or partition pruning, compress data, and vectorize calculations. A row store can still perform well if partitions/indexes/summaries fit or the data to read is small.

## 15. Benchmarking Row Store vs. Column Store Fairly

You cannot compare two layouts by running a single query on different datasets. Benchmark design should control for:

- Identical logical data, row counts, and value distributions.
- Identical query semantics, filters, joins, and aggregates.
- Identical freshness requirements and transaction mix.
- Comparable or clearly documented hardware, CPU, RAM, storage, and network configurations.
- Comparable warm/cold cache states and iteration counts.
- Documented statistics, partitioning, indexes, and compression settings.
- Concurrency and query mix aligned with the same target.
- Verified identical results, including NULLs, duplicates, and boundary cases.

### 15.1. Separate read and write benchmarks

Row stores and column stores have different trade-offs. Measure separately:

- Point lookup p50/p95/p99.
- Range scan and analytical scan latency.
- Bytes read and rows scanned.
- Aggregate throughput.
- Insert throughput and ingestion lag.
- Update/delete latency and background merge/compaction.
- Storage footprint and compression ratio.
- CPU, memory, spill, and I/O.

If you only measure analytical scans, a column store may win decisively without revealing whether it suits small transactional writes. If you only measure point updates, a row store may win without reflecting warehouse workloads.

### 15.2. Warm cache and cold cache

Warm-cache benchmarks show performance once hot data is loaded; cold-cache benchmarks show first-read costs under controlled cache conditions. Columnar compression can reduce storage bytes even when caches are warm; row stores may retain locality advantages for point lookups.

Restarting a database does not guarantee clearing the OS page cache or storage cache. Document how caches are prepared and never flush caches on production systems carelessly.

### 15.3. Do not compare by stored bytes alone

A column store may compress better, but query latency still depends on decode CPU, pruning, parallelism, and network. A row store may be larger yet deliver fast point lookups. Measure storage footprint, bytes scanned, CPU time, and latency across query patterns.

## 16. Analytical Workload Optimization Workflow

1. **Classify queries:** point lookup, range scan, full scan, aggregate, join, or mixed reporting.
2. **Identify required data:** output columns, predicates, join keys, group keys, and payload sizes.
3. **Measure current layout:** row/column, partitioning, indexes, compression, clustering, and working set.
4. **Read execution plans:** scan types, projections, pushed filters, rows/bytes read, and operator modes.
5. **Pinpoint costs:** storage I/O, decode CPU, memory, shuffle, spill, or network.
6. **Try query optimizations:** explicit projection, sargable predicates, partition pruning, and reducing data before joins.
7. **Evaluate structures:** covering indexes, columnstore indexes, materialized views, summary tables, or analytical replicas.
8. **Measure both reads and writes:** determine write amplification, ingestion lag, update/delete costs, and maintenance.
9. **Verify results:** cross-check outputs and transaction semantics.
10. **Compare repeatedly:** keep dataset, query mix, concurrency, cache state, and measurement window consistent.

## 17. Common Pitfalls

- **Assuming a column store is always faster:** point lookups and small updates may fit a row store better.
- **Assuming a row store must always read every column:** covering indexes, partitioning, and engine optimizations can reduce data read.
- **Counting columns to predict byte savings:** individual column sizes and compression ratios vary.
- **Using `SELECT *` in analytical queries:** forfeits projection pruning opportunities.
- **Ignoring filter pushdown:** still reads many row groups/partitions before filtering.
- **Assuming columnar storage cannot be updated:** many engines use delta stores, delete bitmaps, or merges, though costs differ from row stores.
- **Ignoring ingestion and compaction:** background merges can contend with queries for resources.
- **Measuring only read queries:** misses write amplification and layout maintenance overhead.
- **Comparing two systems under different cache states:** produces unfair latency comparisons.
- **Looking only at total elapsed time:** fails to show whether bytes scanned, decode CPU, spill, or network caused the cost.
- **Assuming a columnar index behaves identically to a base-table column store:** indexes, segments, and execution modes have DBMS-specific semantics.
- **Moving all OLTP to a warehouse:** can violate freshness, transaction, or consistency requirements.

## 18. Self-Check Exercises

### Exercise 1: Choosing a layout for point lookups

An API looks up orders by primary key, reads 12 columns, and occasionally updates status. The table has 80 million rows.

**Question:** is a row store or column store usually more suitable? Why?

**Suggested answer:** a row store is usually more suitable because the query looks up few rows while needing many attributes and performs row-level updates. You need appropriate indexes and should measure concurrency/locking; a column store should only be chosen if the engine has suitable point-access mechanisms and workload testing proves the benefit.

### Exercise 2: Choosing a layout for reporting

A report scans 300 million transactions but uses only 4 columns out of a 45-column table, then sums by day.

**Question:** where can a column store help?

**Suggested answer:** projection pruning reduces column chunks that must be read; compression reduces storage bytes; vectorized execution improves filter and aggregate efficiency. You should check partition/row-group pruning, bytes scanned, decode CPU, and query latency.

### Exercise 3: Column store slow after ingestion

After a large data load, analytical queries become slow even though row counts did not increase dramatically.

**Question:** besides CPU and storage, what should be checked?

**Suggested answer:** delta stores, delete bitmaps, segment merge/compaction, small files, statistics, and background maintenance. Newly loaded data may sit in a suboptimal layout or force readers to combine multiple regions.

### Exercise 4: Covering index

A row store runs a query filtering by `region_id` and a `sale_time` range, returning `quantity` and `unit_price`. A composite index with included columns is proposed.

**Question:** what benefits and costs should be measured?

**Suggested answer:** it can reduce lookups to the base table and logical reads. Measure index size, write amplification, insert/update latency, maintenance overhead, and check whether the actual plan uses the covering path.

### Exercise 5: Row group pruning

A columnar file has row group A with dates in Jan–Feb and row group B with dates in Oct. A query reads only October.

**Question:** how does min/max metadata help?

**Suggested answer:** the engine can skip row group A because its min/max range does not intersect October, reading only B. Effectiveness depends on statistics existing and the predicate being supported by the reader.

### Exercise 6: Hybrid architecture

An application requires immediate order updates while historical reports can tolerate a 30-second delay.

**Question:** can a row store and a columnar warehouse be used together? What needs to be controlled?

**Suggested answer:** you can keep OLTP on the row store and replicate/CDC to a columnar warehouse. Monitor lag, replays, duplicates, schema evolution, and define freshness; queries requiring read-after-write consistency must read from the source holding the latest data.

### Checklist for choosing row-oriented vs. column-oriented access

- [ ] Classified the workload as point lookup, transaction, range scan, or analytical scan.
- [ ] Identified the rows and columns actually required.
- [ ] Understood row-oriented and column-oriented physical locality.
- [ ] Checked projection pruning and predicate pushdown.
- [ ] Reviewed partition/segment/row-group pruning and metadata statistics.
- [ ] Evaluated compression, encoding, and decode CPU.
- [ ] Checked vectorized execution, late materialization, and spill.
- [ ] Reviewed indexes, covering indexes, or columnstore indexes if supported by the DBMS.
- [ ] Measured point lookups, scans, aggregates, inserts, updates, and deletes across the workload.
- [ ] Assessed ingestion lag, delta stores, merge/compaction, and write amplification.
- [ ] Evaluated hybrid OLTP/OLAP and freshness/consistency requirements.
- [ ] Compared bytes read, rows scanned, CPU, memory, I/O, and p95/p99.
- [ ] Verified results and maintained consistent benchmark conditions.

A row store places columns of a single row close together, generally favoring transactions and point lookups; a column store places values of the same column close together, generally favoring scans over many rows using few columns, compression, and vectorized analytics. Actual performance also depends on projection, predicates, partitioning, indexes, data ordering, caching, and write overhead. Choose a layout according to the query mix, inspect execution plans, measure actual bytes/rows along with both read and write workloads, and verify freshness and correctness before changing architecture.
