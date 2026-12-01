# Column Projection, Early Filtering, and Reducing Scanned Data

Analytical queries typically read millions or billions of records to generate reports, aggregations, and trend analyses. A large part of the cost comes not only from the final computation, but also from the volume of data that must be read, decompressed, transferred over the network, and fed into processing operators. A query that needs only three columns yet reads full wide rows, or needs one month of data yet scans several years, wastes I/O, CPU, and memory. Two foundational techniques to reduce this work are **projecting only the necessary columns (projection pruning)** and **pushing filter conditions as close as possible to where data is read (predicate pushdown)**.

This lesson belongs to the **Analytical Workloads** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains a database performance tuning methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; its content guides index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory issues, and verifying results after tuning. In analytical workloads, column projection and early filtering reduce bytes read and rows flowing through operators; verify them using execution plans, pages/bytes read, partition pruning, scan time, and business results.

## 1. Two Dimensions for Reducing Data Processed

A query can reduce work along two independent dimensions:

- **Reducing width:** reading only the columns needed. This is projection pruning / column pruning.
- **Reducing row count:** eliminating rows that do not satisfy conditions as early as possible. This is predicate pushdown / filter pushdown.

Suppose the `sales_fact` table has 200 million rows and 35 columns. A report needs only `sale_date`, `region_id`, and `net_amount` for Q4 2026 and completed transactions.

An unoptimized query in terms of expression:

```sql
SELECT *
FROM sales_fact;
```

An application fetching all rows and filtering afterward can transfer a massive amount of data over the database connection, consume JVM memory, and increase network I/O.

A query that explicitly states the data needed:

```sql
SELECT sale_date, region_id, net_amount
FROM sales_fact
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2027-01-01'
  AND status = 'COMPLETED';
```

The optimizer can read only the required columns and eliminate data regions outside Q4 if the storage layout, partitioning, indexes, or metadata allow. Results must still remain exact with respect to predicates and column data types.

## 2. Projection Pruning: Reading Only Truly Needed Columns

Projection is the set of columns or expressions a query requests to return or use in operators. Projection pruning eliminates reading unnecessary columns at storage and processing layers that support it.

### 2.1. Why is SELECT * expensive?

`SELECT *` requests every column of the target object. If a table has large JSON columns, long text, blobs, or many rarely used columns, the DBMS may have to read and decode extra data. In columnar storage systems, the engine may read more column chunks than necessary. In row-oriented systems, columns usually reside on the same page so the I/O savings from omitting columns may be smaller, yet it still reduces network transfer, type conversions, and object allocations in the application.

Example:

```sql
-- Unnecessary if the report only uses three columns
SELECT *
FROM customer_events
WHERE event_date >= DATE '2026-11-01';

-- Explicit projection
SELECT customer_id, event_type, event_date
FROM customer_events
WHERE event_date >= DATE '2026-11-01';
```

Explicit projection also keeps the data contract more stable when new columns are added to the schema. It reduces the risk of accidentally loading sensitive fields or large payloads that the application does not need.

### 2.2. Columns needed by a query are not only SELECT columns

A column may not appear in the output yet still be required for:

- `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, or `ORDER BY`.
- Computed expressions and clauses inside window functions.
- Partition keys, security predicates, or row-level filtering.
- Constraint checks or view logic.

Example:

```sql
SELECT region_id, SUM(net_amount) AS revenue
FROM sales_fact
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date < DATE '2027-01-01'
  AND status = 'COMPLETED'
GROUP BY region_id;
```

The query needs `sale_date` and `status` for filtering, `region_id` for grouping, and `net_amount` for summing, even though the final output contains only `region_id` and `revenue`. The optimizer can exclude other columns from the scan if they are not needed by any step.

### 2.3. Projection pruning in columnar storage

In columnar storage, data for each column or group of columns is stored separately or in column chunks. When a query needs only three columns, the engine can read those three columns instead of the entire schema. This is a major advantage of columnar formats in analytical workloads.

For example, a Parquet file has 40 columns but a report needs only 4. The reader can skip the remaining column chunks, reducing bytes read from storage and data decompressed. Actual savings depend on compression, row groups, metadata, and how the query is executed.

In a row store, columns of a single row are stored close together. Projection pruning still reduces output and can help covering indexes, but it does not always reduce table pages read in proportion to the omitted columns.

## 3. Predicate Pushdown: Moving Filters Closer to the Data Source

A predicate is a conditional expression used to determine which rows to keep, typically found in `WHERE` or join conditions. Predicate pushdown moves or evaluates filter conditions at a lower layer in the plan before data is passed up to higher operators.

Example query reading data files:

```sql
SELECT customer_id, amount
FROM external_sales
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2026-11-01'
  AND country_code = 'VN';
```

If the engine supports pushdown to the connector or file reader, the date and country conditions can be applied directly at the read source. Fewer rows then need to be transferred from storage/remote sources up to the engine for further processing.

### 3.1. Benefits of early filtering

- Fewer pages, blocks, row groups, or files to read when metadata allows elimination.
- Fewer rows flowing through joins, sorts, aggregates, and window operators.
- Smaller memory grants and hash table/sort buffer sizes.
- Less data transferred between nodes, workers, or over the network.
- Less CPU spent decoding, converting, and evaluating expressions on discarded rows.
- Less pressure to spill to temporary storage.

Early filtering does not always reduce bytes read from the device. If a condition does not align with indexes, partition bounds, or metadata, the engine may still have to read the data before filtering. Even then, the predicate still reduces rows entering upper operators, though it does not reduce scan I/O at the source.

### 3.2. Logical filter vs. physical pushdown

In SQL, `WHERE` describes a logical condition. The optimizer decides where in the physical plan the condition is evaluated. Writing a condition near the top of a statement does not guarantee the engine will filter at storage. Inspect the execution plan or connector/file scan details to see whether predicates were pushed down or remain as an upper-level filter.

For example, a plan may contain:

```text
Scan sales_fact
  Filter: status = 'COMPLETED'
  -> Hash Aggregate
```

If the filter sits inside the scan operator, the engine can apply the condition while reading. If the plan scans all rows and then applies a separate filter operator above it, data may already have been read and decoded before being discarded. Some engines display a filter inside the scan even when rows are discarded only after reading pages; check scan bytes, rows read, and storage metrics as well.

## 4. Partition Pruning: Eliminating Partitions Before Scanning

Partition pruning is an important case of early filtering at the partition level. If a table is partitioned by `sale_date`, a time predicate can let the engine skip partitions outside the required range.

Example:

```sql
SELECT region_id, SUM(net_amount)
FROM sales_fact
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2027-01-01'
GROUP BY region_id;
```

If the table is partitioned by month, the query may only need the October, November, and December 2026 partitions. Other partitions do not need to be opened or scanned depending on the DBMS mechanism.

### 4.1. Using half-open intervals

For timestamp columns, half-open intervals are clear and avoid boundary errors at the end of a range:

```sql
WHERE event_time >= TIMESTAMP '2026-10-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-11-01 00:00:00'
```

Avoid using `BETWEEN` with an end timestamp like `2026-10-31 23:59:59` if the column has sub-second precision; fractional values at the very end of the day can be missed. If business logic uses a timezone, determine the time range in the business timezone and pass the corresponding endpoints.

### 4.2. Static and runtime pruning

Static pruning can occur when the optimizer knows predicate values at plan time. Runtime pruning occurs when values are known only at execution time, such as parameters or values produced by another operator. Capabilities and plan display depend on the DBMS.

Prepared statements do not necessarily prevent pruning; some engines can prune at initialization or during execution. Check the actual plan with representative parameter values.

### 4.3. Missing predicates on the partition key

If a query only filters `status = 'COMPLETED'` with no condition on `sale_date`, the engine may have to inspect every partition. An index on `status` or other metadata may help, but date-based partition pruning cannot be inferred if the condition does not constrain the date.

## 5. Row Groups, Zone Maps, and Metadata Pruning

In analytical systems storing data in files or blocks, the engine can use metadata to skip data regions guaranteed not to contain matching values.

### 5.1. Min/max statistics and zone maps

A row group or block may store the minimum and maximum values of a column. Given a predicate:

```sql
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2026-11-01'
```

if a row group's metadata indicates all dates in that group fall in August, the engine can skip that row group without reading its full contents. Depending on the system, this is often called min/max pruning or zone-map pruning.

Effectiveness depends on data ordering. If files are sorted or clustered by `sale_date`, per-row-group min/max ranges can be narrow and effective. If dates are mixed randomly across every row group, min/max ranges can span nearly the entire timeline and few row groups are eliminated.

### 5.2. Bloom filters

A Bloom filter is a probabilistic data structure that quickly tests whether a value might exist in a data region or definitely does not exist. A Bloom filter can have false positives (reporting a value might exist when it does not), but when implemented properly it has no false negatives. When the filter indicates a value is definitely absent from a row group/partition, the engine can skip that region.

Bloom filters are typically useful for selective equality predicates or join keys. They do not replace B-tree indexes and do not return specific row locations. Support and creation depend on file format, storage engine, and query engine.

### 5.3. Dictionary filtering

Some columnar formats encode values using a dictionary per row group. If the dictionary does not contain the predicate value, the engine can skip the corresponding data. For example, if a row group only contains `country_code` values `JP` and `SG`, the predicate `country_code = 'VN'` can eliminate the entire group based on dictionary metadata.

Dictionary encoding also helps compress low-cardinality data, though it does not guarantee pruning if each row group's dictionary contains many distinct values.

## 6. Columnar Storage vs. Row-Oriented Storage

Storage layout choices directly impact the effectiveness of column projection and early filtering.

| Characteristic | Row-oriented | Column-oriented |
|---|---|---|
| Storage layout | Columns of a single row are stored close together | Values of the same column are stored in groups/column chunks |
| Best suited for | OLTP, reading/writing a few rows with many columns | Scanning many rows while needing only a subset of columns |
| Projection | Omitting columns reduces output; page scans may still read many physical columns | Can read only required column chunks |
| Filtering | Indexes/partitions can reduce rows read | Predicate pushdown, min/max, dictionaries, and zone maps can skip row groups |
| Compression | Depends on engine and page/row format | Often leverages intra-column locality for high compression |
| Update cost | Usually favorable for row-by-row updates | Can require more complex handling for small updates; architecture-dependent |

A system may use a row store for transactions and a columnar replica/data warehouse for analytics. Not every analytical table needs to move to columnar storage; consider scan ratio, projection, updates, and freshness.

### 6.1. Parquet example

Parquet organizes files into row groups; each row group has column chunks and metadata. A reader can:

1. Read the footer/metadata to obtain schema and statistics.
2. Select the columns requested by the query.
3. Use partition metadata, min/max bounds, or Bloom filters if present to skip files/row groups.
4. Read and decompress the remaining column chunks.
5. Apply predicates in the reader or query engine.

Actual pruning effectiveness depends on whether the writer recorded statistics/Bloom filters, whether data is sorted/clustered, whether the connector supports pushdown, and whether predicates are compatible with metadata.

## 7. Writing Predicates So the Engine Can Use Access Paths

Easily optimized predicates typically compare a column directly against a constant or properly typed parameter. How expressions are written can affect whether indexes, partition bounds, or pushdown can be used.

### 7.1. Avoid wrapping columns in functions unnecessarily

Example:

```sql
-- Can hinder index/partition pruning on created_at
WHERE DATE(created_at) = DATE '2026-10-15'
```

Rewrite as a range:

```sql
WHERE created_at >= TIMESTAMP '2026-10-15 00:00:00'
  AND created_at <  TIMESTAMP '2026-10-16 00:00:00'
```

The second expression typically takes advantage of B-tree range scans and range partition bounds more easily. However, an optimizer may support functional indexes or expression pruning in certain cases; inspect the execution plan instead of applying rules mechanically.

### 7.2. Avoid implicit conversion on columns

If a column is `INTEGER` but the application binds a string, the DBMS may have to convert types. Depending on type precedence rules, the conversion may be applied to the column and impair seek/pushdown capability.

```sql
-- Bind :customer_id with the numeric type matching the column
WHERE customer_id = :customer_id
```

Bind parameters with the exact column data type and inspect execution plans and conversion warnings. Do not cast arbitrarily just to change types, as an incorrect cast can alter semantics or prevent index usage.

### 7.3. LIKE and pattern matching

A condition like `LIKE 'ABC%'` can use an index or prefix pruning in some DBMSs and collations. A condition like `LIKE '%ABC'` typically cannot use a B-tree via standard prefix lookup because the starting point is unknown. Full-text indexes, trigram indexes, or search indexes may be more appropriate depending on requirements.

### 7.4. OR and complex expressions

`OR` conditions can lead the optimizer to choose a scan or multiple access paths. Some engines support index union/bitmap OR; some can perform per-branch partition pruning. Do not rewrite `OR` as `UNION ALL` if branches can overlap, as that can produce duplicate rows. If you split it, you must preserve bag semantics or deduplicate using the appropriate business key.

### 7.5. Sargability

A predicate is sargable (search-argument-able) when its structure allows the engine to efficiently use an access path such as an index seek/range scan or partition bounds. Sargability depends on the DBMS, index, data type, and expression. A non-sargable predicate may still be pushed down to a scan to filter inside a storage reader; the two concepts are related but not identical.

## 8. Selectivity and Filtering Order

Selectivity describes how much of the dataset a predicate retains. If a predicate keeps 1% of rows, it has high selectivity; if it keeps 90%, it has low selectivity.

Example for a 100-million-row table:

| Predicate | Assumed retention rate | Remaining rows |
|---|---:|---:|
| `sale_date` within one day | 0.3% | 300,000 |
| `region_id = 7` | 8% | 8,000,000 |
| `status = 'COMPLETED'` | 75% | 75,000,000 |

If conditions are independent, their combination can retain a much smaller fraction; in practice, columns are often correlated. Optimizers use statistics/histograms to estimate cardinality and choose access paths.

### 8.1. Do not order WHERE clauses manually to force execution order

SQL is declarative. Placing a highly selective predicate first in the `WHERE` text does not guarantee the DBMS evaluates it first. The optimizer can reorder predicates, push predicates down into scans, or choose indexes/partitions based on cost.

For example, the two forms below typically share identical semantics and can be normalized by the optimizer:

```sql
WHERE status = 'COMPLETED'
  AND region_id = 7
```

```sql
WHERE region_id = 7
  AND status = 'COMPLETED'
```

Improve statistics, indexes, and predicate shapes if estimates are wrong; do not rely on textual order to control execution order.

### 8.2. Correlation between predicates

If `status` and `sale_date` are correlated, multiplying independent selectivities can misestimate cardinality. For example, recent orders are often `PENDING`, whereas older data is mostly `COMPLETED`. Multi-column statistics, extended statistics, or appropriate histograms can help the optimizer estimate better depending on the DBMS.

## 9. Filter Pushdown Across JOINs

Pushing filters down before a join can shrink input sizes and join costs. However, the transformation must preserve semantics, especially with outer joins, NULLs, and duplicate records.

### 9.1. Inner join

Example:

```sql
SELECT c.region_id, SUM(o.total_amount)
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region_id = 7
  AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY c.region_id;
```

The optimizer can filter customers by region and orders by time before joining. This reduces input row counts if predicates are selective and access paths support it.

### 9.2. Outer join

With `LEFT JOIN`, moving a condition from `ON` to `WHERE` can eliminate unmatched rows and change the result.

Keep all customers, joining only October orders:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
 AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00';
```

If you move the time filter on `o` into `WHERE`, customers without orders will have `o.created_at IS NULL` and be filtered out. This changes semantics and is not an equivalent optimization.

### 9.3. Dynamic filtering in distributed query engines

Some distributed query engines can build a filter from the key set on one side of a join and push it down to the scan on the other side. This is often called dynamic filtering or runtime filtering. For example, a dimension table filters down to a small set of customer IDs; the engine can use that ID set to reduce fact rows read.

Effectiveness depends on key set size, when the filter becomes ready, the connector, and whether the source can apply the filter. If the key set is too large or arrives late, the filter may save little. Inspect the plan and scan metrics.

## 10. Filter Pushdown Across GROUP BY, HAVING, and Window Functions

Pre-aggregation and post-aggregation filters cannot be swapped arbitrarily.

- `WHERE` filters input rows before aggregation.
- `HAVING` filters groups after aggregation.
- Conditions on window function results typically require an outer query layer or `QUALIFY` if supported by the DBMS.

Example:

```sql
SELECT region_id, SUM(net_amount) AS revenue
FROM sales_fact
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2027-01-01'
GROUP BY region_id
HAVING SUM(net_amount) > 1000000;
```

The time predicate can filter rows before aggregation. The total revenue condition must be evaluated after summing per group. You cannot convert `HAVING SUM(net_amount) > 1000000` into a per-row predicate while preserving the result.

With window functions, for example fetching the latest transaction per customer:

```sql
SELECT customer_id, order_id, created_at
FROM (
    SELECT
        customer_id,
        order_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM orders
    WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
) AS ranked
WHERE rn = 1;
```

The time predicate can be pushed before the window because it defines the required input row set. The condition `rn = 1` must be applied after ranking is computed. Pushing or removing conditions in the wrong place can alter which row is ranked first.

## 11. CTEs, Subqueries, and Optimizer Barriers

Writing a query using a CTE or subquery does not automatically force it to run separately and materialize the full result. Many optimizers can inline/merge CTEs to push predicates from the outer query inside. Some DBMSs or materialization syntax can create optimization boundaries that restrict pushdown.

Example:

```sql
WITH recent_sales AS (
    SELECT sale_date, region_id, net_amount
    FROM sales_fact
)
SELECT region_id, SUM(net_amount)
FROM recent_sales
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2026-11-01'
GROUP BY region_id;
```

The optimizer may inline the CTE and apply the time filter at the scan. However, if the CTE is materialized or acts as an optimization fence in a specific engine, it may process many rows before filtering. Inspect the execution plan rather than assuming behavior from the presence or absence of a CTE.

Materialization can be useful if an intermediate result is referenced multiple times or to avoid repeated computation. However, materializing a large dataset before filtering can increase memory/temp I/O. Choose based on reuse count, intermediate size, and the actual plan.

## 12. Limits of Predicate Pushdown

Not every expression can be pushed down to storage or a remote source.

Common reasons:

- Functions unsupported by the connector or lacking equivalence between two engines.
- Type casts, collations, or timezones with differing semantics.
- Non-deterministic functions or session/environment-dependent functions.
- Conditions depending on upper-level aggregate/window results.
- Outer joins or NULL semantics where moving a predicate changes results.
- UDFs that must execute in the main engine and cannot run at the source.
- Remote sources lacking support for the operator, data type, or predicate.
- Security/row-level security policies requiring enforcement at an authoritative layer.

If a connector can push only part of a predicate, the engine can apply the remainder higher up. Execution plans typically show pushed filters and residual filters; display names vary by product.

### 12.1. Pushed predicates vs. residual predicates

Pushed predicates are sent down to the scan/source layer to eliminate data early. Residual predicates must still be evaluated in the engine layer after reading data. A query might push down a date filter while having to evaluate `LOWER(email)` higher up because the connector does not support that expression.

Inspect both groups of conditions. Seeing a filter near a scan does not mean the entire predicate was evaluated at storage.

### 12.2. NULL and three-valued logic

Predicate pushdown must preserve SQL's `TRUE`, `FALSE`, and `UNKNOWN` semantics. When moving conditions across outer joins, `NOT IN`, `CASE`, or nullable comparisons, results can change if the engine applies different logic or the connector handles it inaccurately. Test with NULL data and compare results before and after.

## 13. Reducing Scanned Data at the Storage Layer

Column projection and early filtering can work together with partitioning, indexing, clustering, and file layout.

### 13.1. Indexes in row stores

In a row-oriented DBMS, an index can direct the engine to rows matching a predicate without a full table scan. A covering index can include both filter and output columns to reduce lookups back to the base table.

Example query:

```sql
SELECT sale_date, net_amount
FROM sales_fact
WHERE region_id = :region_id
  AND sale_date >= :from_date
  AND sale_date < :to_date;
```

A composite index `(region_id, sale_date)` can support equality on `region_id` followed by a range on `sale_date`; include/covering columns can avoid reading additional columns if the DBMS supports them. Index structures must balance write cost, storage footprint, and other queries.

### 13.2. Clustering and data ordering

If data is sorted or clustered by frequently filtered columns, pages or row groups can hold narrower value ranges. This improves min/max pruning and locality. Time-series data written continuously often gains natural date locality, though late-arriving data or merge jobs can degrade it.

### 13.3. Partitioning and file pruning

Partitioning by time or tenant can eliminate entire partitions. In data lakes, partition directory/file layouts also help connectors skip files. However, overly small partitions create many small files, metadata, and scheduling overhead; overly large partitions force scans to read more data. Choose granularity according to the workload and measure files/partitions actually opened.

### 13.4. File compaction and small files

Thousands of small files can increase metadata listing time, file opens, task scheduling, and object storage request management. Compaction merges files to reduce overhead, though overly large files or poorly sized row groups can reduce parallelism or pruning. Measure file count, average file size, row-group size, bytes scanned, and parallelism.

## 14. Comprehensive Example: Quarterly Revenue Report

Suppose a fact table has 1.2 billion rows, 48 columns, and 5 years of retention. A report needs revenue by region for Q4 2026, counting only completed orders.

Query:

```sql
SELECT region_id, SUM(net_amount) AS revenue
FROM sales_fact
WHERE sale_date >= DATE '2026-10-01'
  AND sale_date <  DATE '2027-01-01'
  AND order_status = 'COMPLETED'
GROUP BY region_id
ORDER BY revenue DESC;
```

A storage design might include:

- Monthly partitioning on `sale_date`.
- Columnar file format for analytical scan workloads.
- Row groups with min/max statistics on `sale_date`.
- Data clustering by date or region if workload testing shows benefit.
- Reading only `sale_date`, `order_status`, `region_id`, and `net_amount` during the scan.
- Time and status predicates pushed down to the reader when supported by the connector.

Suppose total stored data is 8 TB and the target quarter corresponds to 400 GB of raw partitioned data. Projection reads only 4 of 48 columns, though byte volume does not necessarily drop to exactly 1/12 because columns vary in size, compression, and encoding. Row-group pruning may skip additional data via min/max bounds; the status predicate may filter inside the reader without necessarily skipping row groups if metadata is not selective enough.

Do not estimate I/O reduction purely from column counts. Measure bytes scanned, compressed bytes, rows read, rows output, partitions/files skipped, decode CPU, and aggregation time.

## 15. Reading Execution Plans to Verify Pruning and Pushdown

When tuning analytical workloads, inspect at least the following details:

| Component | What to check |
|---|---|
| Scan operator | Which table/file/partition scan is used? |
| Projection | Which columns are actually read? Is there `SELECT *` or unused columns? |
| Pushed filters | Which predicates are applied at storage/connector level? |
| Residual filters | Which conditions still have to run in the upper engine? |
| Partition pruning | Total partitions, retained partitions, and pruned partitions |
| Row-group/file pruning | Number of row groups/files skipped and reasons if shown |
| Rows read/output | Rows read from source versus rows surviving filters |
| Bytes read/scanned | Actual data read, not just output result size |
| CPU/decode | Cost of decompression, type conversion, and expression evaluation |
| Intermediate rows | Rows entering joins, sorts, aggregates, and windows |
| Spill/network | Temp bytes and data exchanged across workers/nodes |

Field names and formatting depend on the DBMS/query engine. Some engines show `PushedFilters`, `PartitionFilters`, `ReadSchema`, `Input`, `Output`, `Files read`, or `Bytes scanned`; others use different names.

### 15.1. Estimated rows and actual rows

If the optimizer estimates a filter keeps 1% of rows when it actually keeps 80%, it may choose the wrong join method or memory grant. Compare estimated vs. actual rows at the scan and downstream operators. If discrepancies are large, check statistics, histograms, data skew, and column correlations.

### 15.2. Do not look only at total elapsed time

A query can appear faster due to a warm cache even when bytes scanned did not change. Conversely, bytes scanned may drop while CPU rises due to decoding or complex expressions. Measure the same workload multiple times, separate cold/warm cache runs, and compare resource consumption as well.

## 16. Step-by-Step Optimization Workflow

1. **Define output:** list the exact columns and business rows required.
2. **Measure baseline:** record query latency, bytes/pages read, rows read/output, CPU, memory, network, and spill.
3. **Trim projection:** remove `SELECT *` and any columns unused in filters/joins/groups/order/output.
4. **Write clear predicates:** use matching data types, half-open intervals, and avoid unnecessary column transformations.
5. **Verify pruning:** partitions, indexes, row groups, zone maps, Bloom filters, or file metadata.
6. **Verify pushdown:** check which predicates are pushed, which remain residual, and any connector limitations.
7. **Check cardinality:** compare estimated/actual rows, selectivity, and predicate correlations.
8. **Evaluate joins/aggregates:** confirm input row counts are reduced before expensive operators.
9. **Test one change at a time:** avoid changing partitioning, indexes, file layout, and the query simultaneously if you want to isolate causes.
10. **Re-measure:** keep dataset, parameters, concurrency, cache state, and measurement window constant.
11. **Verify semantics:** compare outputs, NULLs, duplicates, boundary times, and outer joins.
12. **Document trade-offs:** write cost, compaction, metadata, freshness, and impact on other workloads.

## 17. Common Pitfalls

- **Using `SELECT *` in reports:** reads and transfers unnecessary columns.
- **Assuming predicates in WHERE are always pushed to storage:** verify with plans and scan metrics.
- **Assuming a filter shown near a scan reduced physical I/O:** the engine may still read pages before filtering.
- **Wrapping partition/index keys in functions:** can hinder range pruning or index seeks.
- **Binding the wrong data type:** implicit conversions can impair access paths.
- **Filtering only after joins:** can create massive intermediate row sets when conditions could safely apply earlier.
- **Moving outer join conditions from ON to WHERE:** can discard unmatched rows and change results.
- **Pushing HAVING down to WHERE:** can alter aggregation semantics.
- **Assuming CTEs always materialize or always inline:** behavior depends on engine, version, and query structure.
- **Splitting OR into UNION ALL without handling overlap:** produces duplicate rows.
- **Over-partitioning into tiny partitions:** increases metadata, file counts, and scheduling overhead.
- **Judging solely by selected column ratio:** does not accurately reflect bytes read due to varying column sizes and compression.
- **Failing to check residual predicates:** part of the condition may still execute in upper layers.
- **Looking only at cache hits or a single run time:** ignores bytes scanned, rows read, and cache state.

## 18. Self-Check Exercises

### Exercise 1: Projection pruning

An event table has 30 columns, where `payload_json` accounts for most of the storage size. A report needs only `event_date`, `event_type`, and `tenant_id`, but currently uses `SELECT *`.

**Question:** what should be changed and at which layers can benefits appear?

**Suggested answer:** select only the three required columns plus any columns needed for filtering/joining/grouping. A columnar reader can skip unused column chunks; in a row store, benefits may be clearer in network, decoding, and object allocation, while page I/O depends on layout/indexes.

### Exercise 2: Non-sargable predicate

A table is partitioned by `created_at`; a query uses `WHERE DATE(created_at) = :day` and the execution plan reads many partitions.

**Question:** how should the predicate be rewritten?

**Suggested answer:** use `created_at >= :day_start AND created_at < :next_day_start` with both bounds sharing the right data type and timezone. Then verify partition pruning in the actual plan.

### Exercise 3: Outer join and filter pushdown

A report must retain every customer, including those without orders during the month. The team moved the month filter from `ON` to `WHERE` to filter early.

**Question:** what changes?

**Suggested answer:** customers without orders receive NULLs on the orders side and are eliminated by `WHERE`, making the result behave like an inner join. Keep the orders-side filter in `ON` or use an equivalent structure that preserves outer join semantics.

### Exercise 4: Row-group pruning

A Parquet file has row group A with dates from January to February, and row group B from October to October. A query fetches only October.

**Question:** which row group can the engine skip based on min/max?

**Suggested answer:** it can skip A because its min/max range does not intersect October; B must be read. Actual behavior also depends on available statistics, compatible predicates, and reader pruning support.

### Exercise 5: Predicate pushed yet bytes did not drop

The execution plan shows the filter was pushed into the scan, yet bytes read barely changed.

**Question:** why?

**Suggested answer:** the filter may be applied row-by-row during decoding after files/pages are already read; metadata may be insufficient to skip data regions; or the predicate has low selectivity. Inspect files/row groups skipped, bytes scanned, rows read/output, and the type of pushdown supported by the connector.

### Exercise 6: Ordering WHERE conditions

The team placed a predicate retaining 1% of rows first in the SQL statement and expects the DB to always evaluate it before a predicate retaining 80% of rows.

**Question:** is this assumption valid?

**Suggested answer:** no. SQL is declarative; the optimizer can reorder predicates and select access paths based on cost/statistics. Improve predicates, indexes, and statistics, then inspect the plan.

### Checklist for reducing scanned data

- [ ] Identified output columns and columns needed for filter/join/group/order.
- [ ] Removed `SELECT *` when all columns are not required.
- [ ] Checked row store vs. columnar storage and corresponding projection benefits.
- [ ] Written predicates compatible with column data types and partition bounds.
- [ ] Used half-open intervals when filtering timestamps.
- [ ] Verified partition pruning and the number of partitions actually read.
- [ ] Checked row-group/file pruning, min/max bounds, Bloom filters, or dictionary metadata if available.
- [ ] Distinguished pushed predicates from residual predicates.
- [ ] Reviewed impact of JOINs, outer joins, HAVING, and window functions on semantics.
- [ ] Checked CTE/materialization behavior on the target engine.
- [ ] Compared estimated rows against actual rows and checked selectivity/correlation.
- [ ] Measured bytes/pages read, rows read/output, CPU, memory, network, and spill.
- [ ] Cross-checked results to ensure no missing rows, duplicates, or altered NULL handling.
- [ ] Re-measured on a representative workload and documented operational trade-offs.

Column projection and early filtering reduce both the width and volume of data flowing through an analytical pipeline. Projection pruning avoids reading unneeded columns when supported by the storage layout; predicate pushdown, partition pruning, and metadata pruning skip irrelevant rows, partitions, files, or row groups. SQL expresses intent, whereas the execution plan reveals what the engine actually reads and where it filters. Use properly typed predicates, preserve JOIN/NULL/aggregate semantics, measure actual bytes and rows, and verify performance and correctness before deploying.
