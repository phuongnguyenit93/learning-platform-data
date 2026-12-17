# Row-Oriented vs. Column-Oriented Storage: Different Access Patterns

> **Chapter:** Data Storage  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for selecting, connecting, and operating data warehouses.

## 1. One Logical Table, Two Physical Data Organizations

An e-commerce system has a `sales_orders` table with the columns:

- `order_id`: order identifier.
- `customer_id`: customer identifier.
- `created_at`: order creation timestamp.
- `status`: order status.
- `total_amount`: total amount.
- `shipping_region`: shipping region.

One API frequently needs to look up **a single order by ID** and display all details of that order. Another report needs to compute **total revenue by month and region**, reading only three columns—`created_at`, `shipping_region`, and `total_amount`—across hundreds of millions of orders.

The same logical schema serves two very different access patterns:

- The API typically reads a small number of rows and needs many columns from each row.
- The report typically reads a vast number of rows but only needs a few columns.

This is why database management systems and storage formats evolved two common organizations:

1. **Row-oriented storage (row store):** values belonging to the same row are stored close together.
2. **Column-oriented storage (column store):** values belonging to the same column are stored close together across batches of rows.

The difference is not whether the table still has rows and columns in the relational model. Both can still represent the exact same logical table. The core difference is **how data is laid out and read/written at the storage layer or in the physical format**.

### Learning Objectives

After this lesson, you will be able to:

1. Describe how row stores and column stores organize data.
2. Explain why row-oriented storage generally suits many OLTP operations while column-oriented storage generally suits OLAP analytics.
3. Analyze the impact of projection, predicate filtering, compression, and data pruning.
4. Identify the costs of inserts, updates, and deletes in each model.
5. Distinguish row stores, column stores, and columnar file formats such as Parquet.
6. Understand that SQL, the relational model, and physical layout are distinct layers.
7. Evaluate options using workload, query plans, latency, throughput, and storage costs.
8. Know why a system may combine multiple storage styles rather than relying on a single model.

## 2. Logical Model and Physical Layout

In the relational model, we describe data using relations, attributes, and tuples. A table can be viewed as:

| order_id | customer_id | status | total_amount |
|---:|---:|---|---:|
| 1001 | 42 | PAID | 350.000 |
| 1002 | 17 | DRAFT | 120.000 |
| 1003 | 42 | PAID | 80.000 |

This is the **logical representation**. SQL authors generally do not need to know how the DBMS stores row bytes.

### 2.1. Row Store: Columns of One Row Together

Conceptually, a row store can organize data as:

```text
Row 1001: [1001 | 42 | PAID | 350000]
Row 1002: [1002 | 17 | DRAFT | 120000]
Row 1003: [1003 | 42 | PAID |  80000]
```

When reading a row, the system can retrieve multiple attributes of that row from a relatively contiguous region. This helps queries like:

```sql
SELECT *
FROM sales_orders
WHERE order_id = 1001;
```

The query needs nearly all information for a single order. With an appropriate index, the DBMS can locate the row and read its columns.

### 2.2. Column Store: Values of the Same Column Together

Conceptually, a column store can organize data as:

```text
order_id:      [1001 | 1002 | 1003]
customer_id:   [42   | 17   | 42  ]
status:        [PAID | DRAFT| PAID]
total_amount:  [350000|120000|80000]
```

If a report only needs `total_amount` and `status`, the system can read the corresponding regions without decoding or reading unrelated columns.

Example:

```sql
SELECT SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID';
```

This is an aggregation over many rows, requiring only two columns. Column-oriented storage typically benefits this kind of workload.

### 2.3. Conceptual Diagram

```mermaid
flowchart TB
    A["Logical table: order_id, customer_id, status, total_amount"]
    A --> B["Row store"]
    A --> C["Column store"]
    B --> D["Row 1001: values stored together"]
    B --> E["Row 1002: values stored together"]
    C --> F["Column order_id: consecutive values"]
    C --> G["Column status: consecutive values"]
    C --> H["Column total_amount: consecutive values"]
```

This diagram illustrates the idea only. Actual paging, blocks, tuple headers, encoding, dictionaries, segments, and compression depend on the DBMS or file format.

## 3. How Does a Row Store Work?

In a row store, data is typically stored in pages/blocks holding multiple records. A row has a header/metadata and attribute values structured by the DBMS. During a query, the system identifies pages holding target rows and decodes the needed fields.

### 3.1. Reading a Full Record

For example, an API displaying an order details page:

```sql
SELECT
    order_id,
    customer_id,
    created_at,
    status,
    total_amount,
    shipping_region
FROM sales_orders
WHERE order_id = 1001;
```

If `order_id` is the primary key and indexed, the DBMS can:
1. Look up the key in the index.
2. Locate the corresponding row position.
3. Read the page containing the row.
4. Extract the requested fields.

This is a common query pattern in transactional applications: selecting one or a few specific rows, then operating on or returning multiple attributes.

### 3.2. Inserting and Updating a Row

Row stores are typically convenient when an application inserts or updates a multi-column record:

```sql
INSERT INTO sales_orders (
    order_id, customer_id, created_at,
    status, total_amount, shipping_region
)
VALUES (
    1004, 17, CURRENT_TIMESTAMP,
    'DRAFT', 250000, 'HCM'
);
```

When updating an order's status:

```sql
UPDATE sales_orders
SET status = 'PAID'
WHERE order_id = 1004;
```

The DBMS can locate the row and write the corresponding version or mutation. Depending on the physical model, an update may create a new tuple version, write WAL, update indexes, or perform copy-on-write.

### 3.3. Common Advantages

- Reading a complete row is relatively efficient.
- Inserting, modifying, or deleting a record updates a clear unit of data.
- Well suited for many small, highly selective transactional operations.
- Easily pairs with primary/secondary indexes to locate records.
- Commonly suitable as the system of record for business transactions (OLTP).

### 3.4. Limitations for Wide-Scan, Few-Column Queries

Suppose a table has 80 columns, a report reads only 3 columns, and it must scan 200 million rows. In a row store, data for unused columns may sit interleaved with needed columns inside row pages.

Some DBMSs can still skip decoding unused attributes or use covering indexes, but row layout is generally less optimal than column layout for wide column-scanning workloads.

**Key point:** row store does not mean every query must read every byte of every column. Page mechanisms, compression, index-only scans, or column pruning in specific storage engines or formats can reduce I/O. Always evaluate against the actual product.

## 4. How Does a Column Store Work?

In a column store, data is organized by column or column group. Values of the same column across many rows are stored contiguously in one or more segments/blocks.

### 4.1. Reading a Few Columns Across Many Rows

Example report:

```sql
SELECT
    shipping_region,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE status = 'PAID'
GROUP BY shipping_region;
```

The query only needs:
- `status` for filtering.
- `shipping_region` for grouping.
- `total_amount` for summing.

A column store can read only the corresponding column segments. Columns such as `customer_id` or `created_at` may not need to be read if they do not appear in predicates, grouping, or output.

This is called **column pruning** or projection pushdown in the relevant execution/storage layers.

### 4.2. More Effective Compression in Many Workloads

Values within the same column share the same data type and often have similar distributions. This creates opportunities for compression techniques:

- Dictionary encoding.
- Run-length encoding (RLE).
- Bit packing.
- Delta encoding.
- Frame-of-reference.
- General-purpose compression codecs such as Zstandard or Snappy in certain formats.

For example, a status column with many repeated values:

```text
status:
PAID
PAID
PAID
DRAFT
DRAFT
CANCELED
PAID
```

Can be represented using a dictionary:

```text
Dictionary:
0 = PAID
1 = DRAFT
2 = CANCELED

Encoded values:
0, 0, 0, 1, 1, 2, 0
```

If repeated values form long runs, RLE can store something like:

```text
(PAID, 3), (DRAFT, 2), (CANCELED, 1), (PAID, 1)
```

Not every column compresses well. Columns containing random data, unique long text, or high-entropy values may yield lower compression ratios.

### 4.3. Vectorized Execution

Some columnar systems process a batch of column values at once rather than invoking operations row by row. Vector/batch processing can:
- Reduce per-tuple function call overhead.
- Improve CPU cache utilization.
- Leverage SIMD instructions where appropriate.
- Combine filtering, transformation, and aggregation over a batch.

This is an execution technique commonly paired with columnar analytical architectures, not a mandatory definition of every column store.

### 4.4. Common Advantages

- Efficiently reads a small number of columns across many rows.
- Compresses well when values repeat or exhibit structured patterns.
- Supports scanning, filtering, aggregation, and grouping over large datasets.
- Can reduce I/O and memory required for analytical workloads.
- Well suited for many OLAP/data warehouse systems.

### 4.5. Costs for Small Row-Level Updates

If an application continuously modifies a single cell or row, a column store may need to update multiple column regions, write deltas, or use a write buffer/delta store. Some systems handle this by:
- Writing first to a row-oriented delta store.
- Batching and merging into column segments.
- Using immutable data files and compaction.
- Using delete bitmaps or tombstones for deletions.
- Rebuilding segments when needed.

These mechanisms enable ingestion/updates, but make operational architecture more complex than the mental model of “a single value sitting inside a row.”

## 5. Comparing by Access Patterns

Neither model wins in every scenario. The main question is **how the application reads and writes data**.

| Characteristic | Row store | Column store |
|---|---|---|
| Primary organizational unit | Values of a single row | Values of a single column or column segment |
| Typically suited queries | Reading/writing a few rows, many columns | Scanning many rows, few columns |
| Inserting one record | Usually convenient | May require appending to multiple columns/segments or buffers |
| Updating one row | Usually convenient in OLTP | May require delta/merge/delete bitmaps |
| Aggregating millions of rows | May have to read many row pages | Often benefits from column pruning and compression |
| Compression | Can compress pages/rows | Often has strong column-level compression opportunities |
| Small, frequent transactions | Usually suitable | Depends on design; typically not the primary strength |
| Analytical reporting | Feasible, but higher I/O in some workloads | Usually suitable |
| Single-row write latency | Often lower in OLTP systems | Can be higher due to buffering/merging/compaction |
| Full table scan | Reads data by row pages | Can read only selected columns |

Rows marked “usually” reflect architectural tendencies, not laws. A well-indexed, well-cached row store can outperform a column store on a given query; a column store with an effective delta mechanism can ingest updates at high throughput.

## 6. OLTP and OLAP: Two Typical Workload Patterns

### 6.1. OLTP — Online Transaction Processing

OLTP typically involves:
- Many concurrent requests.
- Short transactions.
- Reading/writing a small number of rows.
- Low-latency response requirements.
- Integrity constraints and concurrent access control.
- Frequent `INSERT`/`UPDATE`/`DELETE` operations.

Examples:
- Creating an order.
- Updating a shipping address.
- Recording a payment.
- Reserving or holding inventory.
- Looking up a customer profile.

Row stores are usually well suited because applications often need to fetch or update **a complete row**.

### 6.2. OLAP — Online Analytical Processing

OLAP typically involves:
- Scanning millions or billions of records.
- Reading a subset of columns.
- Aggregating, grouping, and joining large datasets.
- Complex queries and historical reporting.
- Batch/stream data ingestion and repeated analytical reads.

Examples:
- Revenue by month, region, and product.
- Purchasing trend analysis.
- Customer segmentation.
- Measuring campaign effectiveness.
- KPI dashboards.

Column stores are usually well suited because queries only need a few columns over large row sets and can leverage compression and vectorized execution.

### 6.3. Workload Matrix

| Workload | Example Question | Commonly Considered Model |
|---|---|---|
| Look up one order | `WHERE order_id = ?` fetching many columns | Row store |
| Update order status | `UPDATE ... WHERE order_id = ?` | Row store |
| Total revenue by region | Scan `status, region, amount` then `GROUP BY` | Column store |
| Analyze 3 years of transactions | Scan many partitions, few columns | Column store / data warehouse |
| Read a complete profile | Multiple attributes of one customer | Row store |
| Compute percentiles over billions of events | Scan numeric column and aggregate | Column store / analytical engine |

### 6.4. SQL Alone Does Not Mean OLTP or OLAP

SQL is a query language. The same SQL statement can run on a row store, a column store, or a hybrid engine. Classifying OLTP vs. OLAP depends on:
- Access scale and patterns.
- Number of rows/columns read.
- Read/write ratio.
- Target latency and throughput.
- Transaction complexity.
- Frequency of data updates.

Do not classify a workload solely by whether a query contains `GROUP BY`.

## 7. Quantitative Example: Reading One Row vs. Scanning Many Columns

Suppose an event table has:
- 500 million rows.
- 60 columns.
- Each logical row averages 500 bytes of data excluding overhead.
- A report needs 3 columns totaling roughly 24 uncompressed bytes per row.

A full scan of logical data might process:
- Row store: a large volume of row data containing many unnecessary columns.
- Column store: three columns read, potentially compressed and skipping segments that fail predicates.

This is only an estimation model. Actual physical size also depends on:
- Headers, alignment, and null bitmaps.
- Compression.
- Page/segment metadata.
- Indexes and dictionaries.
- Partitioning.
- Predicate selectivity.
- Cache hits.
- Data types and encodings.

Do not take a simple size calculation and conclude a column store is always faster. Measure against real workloads and real data.

## 8. Column Pruning, Predicate Pushdown, and Data Skipping

Column stores shine when the engine avoids reading unnecessary data.

### 8.1. Column Pruning

Example:

```sql
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
GROUP BY shipping_region;
```

Columns like `customer_id`, `status`, or `created_at` are unused, so the engine can skip reading them.

If the query changes:

```sql
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
GROUP BY shipping_region;
```

The engine now needs `status` and `created_at` as well. Column pruning depends on the entire query expression: columns in `SELECT`, `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY`, and computed expressions may all need to be read.

### 8.2. Predicate Pushdown

If filters can be applied early at the storage scan layer, the engine avoids reading or decoding data that fails the condition.

Example:

```sql
SELECT SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID';
```

If storage metadata or encoding shows that a segment contains only `DRAFT`, the engine can skip that segment. This capability depends on storage format, metadata, data ordering, and the DBMS.

### 8.3. Zone Maps and Min/Max Metadata

A columnar file can store min/max values for each row group or segment. If a query asks for:

```sql
WHERE created_at >= DATE '2026-12-01'
  AND created_at <  DATE '2027-01-01'
```

a segment whose max date is before `2026-12-01` can be skipped without reading all the data inside the segment. Depending on the system, this mechanism is called min/max pruning, zone maps, or data skipping.

If data is written in random time order, each segment's min/max range can be wide and provide little pruning benefit. Sorting/clustering data by filter columns often improves pruning effectiveness, at the cost of extra work during ingestion/compaction.

### 8.4. Partition Pruning Is Different from Column Pruning

- **Column pruning:** skipping unneeded columns.
- **Partition pruning:** skipping partitions that do not match predicates.
- **Data skipping:** skipping blocks/segments using metadata such as min/max or bloom filters.
- **Predicate pushdown:** pushing filters down into earlier execution/storage layers.

These mechanisms can work together, but they are not synonymous.

## 9. Columnar Data Compression

Compression is a major reason column stores often save storage and reduce I/O.

### 9.1. Dictionary Encoding

Columns with a small number of distinct values (*low cardinality*) such as status, region, or transaction type can use a dictionary:

```text
Original values: PAID, DRAFT, PAID, CANCELED, PAID
Dictionary:
0 = PAID
1 = DRAFT
2 = CANCELED
Encoded sequence: 0, 1, 0, 2, 0
```

Replacing repeated strings with small codes can reduce storage size. When filtering `status = 'PAID'`, the engine can compare dictionary codes or use relevant metadata.

### 9.2. Run-Length Encoding

If identical values appear in long runs:

```text
PAID, PAID, PAID, PAID, DRAFT, DRAFT, CANCELED
```

RLE can represent this as:

```text
(PAID, 4), (DRAFT, 2), (CANCELED, 1)
```

RLE is more effective when data is sorted/clustered by that column or values repeat consecutively. If values are interleaved randomly, effectiveness drops.

### 9.3. Delta Encoding and Bit Packing

For monotonically increasing numbers or closely spaced timestamps:

```text
Values: 1000, 1001, 1002, 1003, 1004
Deltas:    1,    1,    1,    1
```

Instead of storing every full value, the engine can store a base value and differences. Bit packing can use the minimum number of bits to encode a group of values when the value range is small.

### 9.4. Compression Codecs

After column encoding, the system can apply general codecs such as Snappy, Zstandard, LZ4, or gzip depending on the product/format. Choices usually trade off:
- Compression ratio.
- Compression/decompression CPU cost.
- Random-read speed.
- Streaming capability.
- Tool compatibility.

Stronger compression is not always better if it raises CPU usage or query latency beyond targets.

## 10. Writes and Updates in a Column Store

A common question: if data is stored by column, must adding a new row write to multiple columns?

The answer depends on the architecture. Some columnar systems use:
- Append-only segments.
- Row-oriented delta stores.
- Write-ahead logs.
- Batch buffers.
- Delete bitmaps/tombstones.
- Compaction to merge new data into optimized segments.

### 10.1. Batch Appends

Instead of updating rows one by one continuously, an analytical system can receive thousands or millions of records and write them in batches. The engine can then:
1. Buffer the data.
2. Sort/encode by column.
3. Compress.
4. Write out as row groups/segments.
5. Update metadata.

This approach generally fits streaming or batch analytical ingestion.

### 10.2. Delta Store

Some architectures use a row-oriented staging area or structure optimized for small inserts/updates. Queries must read both the delta store and the main columnar segments, or use a merge mechanism to convert deltas into columnar format later.

This supports fast writes, but forces the query engine to manage multiple data areas and compaction.

### 10.3. Deletes and Updates

In an immutable columnar file, modifying a value in the middle of a file is not as simple as overwriting a slot in a row page. The system may write a new version, tombstone, or delete bitmap, and later compact/rewrite the row group.

Consequently:
- Frequent single-row updates can be expensive.
- Batch updates or append-only patterns may fit better.
- You should check the actual `UPDATE`/`DELETE` capabilities of the product.
- Some data lake table formats support mutations via metadata and file rewrites, though the costs still must be managed.

## 11. Row Groups, Segments, and Columnar Files

File formats like **Apache Parquet** and **ORC** organize data by column, but typically split rows into groups (*row groups/stripes*) to balance scans, parallelism, and metadata.

### 11.1. Parquet at a Conceptual Level

A Parquet file typically has:
- File metadata/footer.
- One or more row groups.
- Each row group contains column chunks.
- Each column chunk is divided into pages.
- Statistical metadata such as min/max can support pruning.

```mermaid
flowchart TB
    F["Parquet file"]
    F --> RG1["Row group 1"]
    F --> RG2["Row group 2"]
    RG1 --> C1["Column chunk: order_id"]
    RG1 --> C2["Column chunk: status"]
    RG1 --> C3["Column chunk: total_amount"]
    RG2 --> C4["Column chunk: order_id"]
    RG2 --> C5["Column chunk: status"]
    RG2 --> C6["Column chunk: total_amount"]
```

A row group is a logical set of rows; internally, data is organized into column chunks. Thus, the file preserves the relationship between values of a single row via positions/definitions and metadata, even though columns are stored separately.

### 11.2. Row Group Size Is an Important Decision

- Row groups too small: high metadata overhead, poorer compression and sequential scan efficiency.
- Row groups too large: reduced fine-grained parallelism/pruning, higher memory and processing costs.
- Suitable size depends on engine, memory, file size, column count, and workload.

There is no single optimal number for every system. Follow the recommendations of your writer/reader tools and measure on real data.

### 11.3. ORC

Apache ORC is also a widely used columnar storage format in the data analytics ecosystem. It has its own stripes, streams, metadata, and encoding/compression techniques.

Parquet and ORC are not DBMSs; they are **storage formats** that many query engines can read and write. Distinguish between:
- File format: Parquet, ORC, Avro, CSV.
- Query engine: Spark SQL, Trino, DuckDB, Hive, ...
- Table format/catalog: Iceberg, Delta Lake, Hudi, or an appropriate catalog.
- Database engine: PostgreSQL, SQL Server, ClickHouse, ...

## 12. Hybrid Systems: Row Store and Column Store Coexisting

Many modern architectures do not force choosing a single layout exclusively.

### 12.1. Hybrid Transactional/Analytical Processing (HTAP)

HTAP aims to combine transactions and analytics on the same data ecosystem or platform. Some DBMSs use a row store for transactional data and a columnar index/replica/engine for analytical queries; exact implementations vary widely.

Goals:
- Low-latency record writes and reads.
- Efficient column-oriented reporting.
- Reduced synchronization latency between OLTP and OLAP.
- Less ETL or unnecessary data duplication.

Trade-offs:
- Extra cost to maintain two structures.
- Updates must reflect in both or go through a sync pipeline.
- More complex transaction management, consistency, and resource contention.
- Heavy analytical queries can compete for CPU/I/O with transactions.

### 12.2. Row Store as System of Record, Column Store for Analytics

A common architecture:

```mermaid
flowchart LR
    A["OLTP Application"] --> R[("Row-oriented database")]
    R --> C["CDC / ETL / streaming"]
    C --> W[("Columnar warehouse / lake")]
    W --> D["BI / analytics"]
```

- The transactional DB is where applications write business data.
- CDC/ETL/streaming propagates changes to the analytical system.
- The columnar warehouse stores copies/transformed datasets for analytical reads.
- Dashboards and analytical queries read from the warehouse/lake.

This is a workload-separation architecture. It introduces synchronization lag and requires handling schema evolution, late-arriving data, deletes/updates, and reconciliation.

### 12.3. A Read Replica Is Not a Column Store

A read replica may simply be a copy of a row-oriented DB to offload reads. It does not automatically convert the layout to columnar. A columnar warehouse is a different storage/compute architecture or a copy loaded into a different engine.

## 13. Indexes and Row/Column Storage

An index is an auxiliary structure that helps locate data; it is not the same as how the main table is stored.

### 13.1. Row Store and B-Tree Indexes

In PostgreSQL, a heap table stores tuples in pages; a B-tree index can map keys to tuple locations. Example:

```sql
CREATE INDEX idx_orders_customer
    ON sales_orders(customer_id);
```

Query:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 42;
```

The DBMS may use an index scan or bitmap scan depending on selectivity and cost. If it needs columns not in the index, it may have to visit the heap to fetch tuples.

### 13.2. Covering Indexes and Index-Only Scans

An index can include extra columns to satisfy queries without reading the heap under certain conditions:

```sql
CREATE INDEX idx_orders_customer_status_amount
    ON sales_orders(customer_id, status)
    INCLUDE (total_amount);
```

The `INCLUDE` syntax is a PostgreSQL example. Index-only scans also depend on the visibility map and DBMS conditions; simply having every column in the index does not guarantee zero heap reads.

This is one way a row store improves queries that need only a few columns. However, indexes increase storage usage and write/update overhead.

### 13.3. Column Stores Do Not Eliminate All Indexes

Columnar engines can use min/max metadata, bloom filters, dictionaries, zone maps, or specialized index structures. These differ from traditional B-trees, but share the goal of reducing the amount of data read.

Saying “column stores don't need indexes” or “row stores always need B-trees” is an oversimplification. Evaluate the engine and access patterns.

## 14. Choosing Based on Workload

### 14.1. Start from Access Patterns

List:
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` ratio.
- Average rows per query.
- Number of columns read.
- Query frequency.
- P95/P99 latency requirements.
- Write throughput.
- Data size and growth rate.
- Frequency of updates to historical data.
- Required data freshness for analytics.

Examples:

| Need | Characteristics | Direction to Consider |
|---|---|---|
| Order detail API | Single row, many columns, ID lookup | Row store |
| Order status update | Single row, short transaction | Row store |
| 12-month dashboard | Many rows scanned, few columns, aggregations | Column store |
| Append-only event storage | Batch writes, columnar analytical reads | Columnar lake/warehouse |
| Frequent user profile edits | Many small update operations | Row store |
| Multi-year joined reports | Large scans/aggregations/joins | Column store, partitioning, pruning |

### 14.2. Consider Data Freshness

A report might tolerate data that is 5 minutes or 1 hour stale. In that case, a CDC/ETL pipeline into a column store can be suitable.

Conversely, a balance or inventory screen must reflect recently committed changes; reading a lagging analytical copy may be inappropriate for critical business decisions.

Do not ask only “is row or column faster?”—also ask **how fresh does the data there need to be**.

### 14.3. Write Characteristics

- Small, single-row writes and continuous updates: row stores are usually advantageous.
- Large batch loads, append-only: columnar can be effective.
- Frequent updates/deletes to older data: inspect delta stores, compaction, rewrites, and costs.
- Immutable or nearly immutable data: columnar usually has a clearer analytical advantage.

### 14.4. Total Cost

Account for:
- Storage.
- Compression/decompression CPU.
- Read/write I/O.
- Memory and cache.
- ETL/CDC pipeline costs.
- Synchronization latency.
- Operational overhead of running two systems.
- Backup/restore capabilities.
- Migration and schema evolution costs.

A columnar warehouse may make analytical queries cheaper, but if it requires operating an extra pipeline, catalog, object storage, and query engine, total system cost could be higher.

## 15. Practical Example in PostgreSQL

PostgreSQL defaults to heap row-oriented storage for regular tables. This section illustrates designing a transactional table and an analytical query, then explains when to offload data to a columnar engine.

### 15.1. Creating a Row Store Table

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(16) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    shipping_region VARCHAR(30) NOT NULL
);

CREATE INDEX idx_sales_orders_customer
    ON sales_orders(customer_id);
```

This design suits a simple transactional source table:
- Primary key supports ID lookups.
- Customer index supports looking up orders by customer.
- Status and amount columns are stored alongside the order's logical tuple.

### 15.2. OLTP Query

```sql
SELECT
    order_id,
    customer_id,
    created_at,
    status,
    total_amount,
    shipping_region
FROM sales_orders
WHERE order_id = 1001;
```

This is a single-order lookup query, typically leveraging the PK index.

### 15.3. OLAP Query

```sql
SELECT
    shipping_region,
    DATE_TRUNC('month', created_at) AS month,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE status = 'PAID'
GROUP BY
    shipping_region,
    DATE_TRUNC('month', created_at)
ORDER BY month, shipping_region;
```

PostgreSQL can execute this query on the row store. However, with hundreds of millions or billions of rows, a query scanning many rows and using only a few columns may consume more I/O/CPU than an analytics-optimized columnar engine.

### 15.4. Using EXPLAIN to Measure

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID'
GROUP BY shipping_region;
```

In a test environment, `EXPLAIN ANALYZE` actually runs the query and reports:
- Execution time.
- Estimated and actual row counts.
- Scan/aggregate nodes.
- Buffer hits and reads.
- Join/filter steps if present.

Do not run heavy benchmarks on production without evaluating impact; full table scans can stress I/O and CPU.

### 15.5. Is PostgreSQL a Column Store?

Regular PostgreSQL heap tables are row-oriented. PostgreSQL has an ecosystem of extensions and external solutions for columnar storage/querying, but you should not assume regular PostgreSQL tables use columnar layout.

A common pattern is exporting data to Parquet and querying it with analytical engines such as DuckDB, Trino, or Spark, or using a dedicated columnar warehouse. When doing so, design ingestion, updates, schema evolution, and data freshness carefully.

## 16. File Formats: Row-Oriented and Columnar

Beyond how DBMSs store tables, data can also be exchanged or stored as files.

| Format | Common Organization | Characteristics |
|---|---|---|
| CSV | Row-based text, delimited fields | Easy to exchange, minimal type/encoding metadata, column scans can be costly |
| JSON Lines | One JSON document per line | Flexible, heterogeneous data possible, parsing overhead |
| Avro | Row-oriented record/container with schema | Suited for serialization and event exchange |
| Parquet | Columnar, row groups and column chunks | Good for column scans, compression, and analytics |
| ORC | Columnar, stripes/streams | Optimized for many analytical workloads in supported ecosystems |

### 16.1. Why Is Parquet Suited for Analytics?

A query reading only three fields in a Parquet file can read the metadata and select the corresponding column chunks, instead of parsing all fields of every JSON/CSV line.

Additionally, statistical metadata can help the engine skip row groups that fail predicates. Actual effectiveness depends on:
- Row group size.
- Selected columns.
- Predicate selectivity.
- Whether data is sorted/clustered.
- Compression codec and encoding.
- File reader engine.

### 16.2. Avro Is Not Columnar

Avro typically organizes records using row-oriented serialization. It suits schema-backed event exchange, schema evolution, and streaming. Do not confuse “a file with a schema” with “a file stored by column.”

### 16.3. CSV Is Not Optimal for Every Report

CSV is simple and ubiquitous, but:
- It lacks rich data type schemas.
- It requires text parsing.
- It lacks standard column chunk metadata for pruning like Parquet.
- Nullable columns, delimiters, quotes, timezones, and decimals can cause parsing errors.

CSV works well for simple exchanges; Parquet/ORC are generally better suited for large analytical datasets.

## 17. Common Columnar DBMSs and Engines

Several products/engines are designed or optimized for columnar analytics:

- **ClickHouse:** column-oriented DBMS for analytics, large scans, and aggregations.
- **DuckDB:** embedded analytical engine with vectorized processing and columnar file reading.
- **Snowflake:** cloud data warehouse with separated storage/compute architecture and columnar storage organization.
- **BigQuery:** serverless data warehouse optimized for large-scale analytical queries.
- **Amazon Redshift:** data warehouse with columnar storage.
- **Apache Spark SQL:** analytical engine capable of reading/writing Parquet and many other formats.
- **Trino:** distributed SQL query engine with connectors to many storage systems and warehouses.

Product names alone are insufficient to infer exact layout, transaction, or performance characteristics across versions. When choosing a tool, check official documentation for write/update limits, consistency models, indexing, partitioning, concurrency, pricing, and operations.

## 18. Common Misconceptions

**“Row stores store tables by row, so every query must read all columns.”** Not strictly. Index-only scans, projections, page layouts, and DBMS optimizations can reduce the amount of data read.

**“Column stores don't have rows.”** The logical table still has rows. Physical data is organized by column/segment; the engine maintains ways to reconstruct tuples via positions and metadata.

**“Column stores are always faster than row stores.”** No. Looking up a single full row or performing single-row updates can suit row stores better.

**“Row stores cannot run OLAP.”** They can. Many row-oriented relational DBMSs run reports; the issue is cost and scalability for the workload.

**“Column stores do not support UPDATE/DELETE.”** Some systems support them via delta stores, versioning, delete bitmaps, or compaction. However, costs and semantics differ.

**“Columnar files are databases.”** Parquet/ORC are file formats; you still need a query engine/catalog or table management system to query and manage data lifecycles.

**“CSV and Parquet only differ by file extension.”** They differ in layout, schema, metadata, encoding, compression, and pruning capabilities.

**“Simply storing by column guarantees good compression.”** Compression ratio depends on cardinality, distribution, sorting, encoding, and codec.

**“Column pruning is the same as partition pruning.”** Column pruning skips columns; partition pruning skips partitions; data skipping skips blocks/segments using metadata.

**“A read replica is a column store.”** A replica can preserve the exact same row-store layout; replication does not automatically change physical organization.

**“OLTP is always row, OLAP is always column.”** That is a tendency, not a hard boundary. Hybrid systems, mixed workloads, and multi-layout engines exist.

**“Choosing an architecture only requires benchmarking one SELECT.”** You must measure multiple query types, concurrency, ingestion, updates/deletes, freshness, costs, and operations.

## 19. Practice Exercises

### Exercise 1. Classifying Workloads

An API reads one order by ID and returns 20 columns. A report sums 5-year revenue across 3 columns. Which workload generally suits a row store and which generally suits a column store?

*Answer:* The single-order detail API generally suits a row store; the many-row, few-column report generally suits a column store.

### Exercise 2. Organizing Data

Rewrite three sample rows to illustrate a row store and a column store.

*Answer:* A row store groups columns within each row; a column store groups values of the same column in row order. Mappings must be preserved to reconstruct tuples accurately.

### Exercise 3. Column Pruning

Which columns must the query `SELECT SUM(total_amount) FROM sales_orders WHERE status='PAID'` read?

*Answer:* At a minimum, it needs `total_amount` and `status` for calculation and filtering. Columns not involved in the query can be skipped if the engine supports pruning.

### Exercise 4. Distinguishing Pruning Types

The predicate `created_at >= DATE '2026-01-01'` lets the engine skip older partitions—what mechanism is this? What if it skips an unused column?

*Answer:* Skipping partitions is partition pruning; skipping unused columns is column pruning.

### Exercise 5. Dictionary Compression

A status column has 1 million rows but only 3 distinct values: `PAID`, `DRAFT`, `CANCELED`. Why can dictionary encoding be beneficial?

*Answer:* It replaces repeated strings with small codes; low cardinality keeps the dictionary compact and reduces the data to read and decompress.

### Exercise 6. RLE

A column is sorted into 10,000 consecutive `A` values followed by 5,000 `B` values. What advantage does RLE offer?

*Answer:* It can store two value/run-length pairs instead of storing every individual value. If data is interleaved randomly, effectiveness drops.

### Exercise 7. Columnar Updates

A system updates a single cell in an immutable columnar file. What techniques might be used?

*Suggested answer:* Delta stores, appending new versions, tombstones/delete bitmaps, and compaction/segment rewrites. Exact mechanisms depend on the engine.

### Exercise 8. Row Groups

Why can both overly small and overly large row groups be disadvantageous?

*Answer:* Too small increases metadata and reduces compression/sequential scan efficiency; too large can increase memory consumption and reduce fine-grained pruning/parallelism. Benchmark to choose.

### Exercise 9. Choosing File Formats

An event pipeline needs schema-backed serialization for streaming transport. An analytical warehouse needs to scan a few columns across billions of records. How do Avro and Parquet fit?

*Answer:* Avro generally fits record/event serialization; Parquet fits columnar storage for analytics. A pipeline can use Avro in transit and Parquet for analytical storage.

### Exercise 10. Read Replicas

A PostgreSQL primary uses a heap row store, and a read replica replays WAL. Does the replica automatically become a column store?

*Answer:* No. It typically maintains the same row-oriented data organization; replication does not automatically convert layouts.

### Exercise 11. Mixed Workload

An application needs real-time order updates and a dashboard aggregating revenue by year. Propose a basic architecture.

*Suggested answer:* Use a row-oriented OLTP database as the system of record; use CDC/ETL/streaming to feed a columnar warehouse/lake for reporting. Accept and monitor synchronization lag.

### Exercise 12. EXPLAIN

Why should you run `EXPLAIN (ANALYZE, BUFFERS)` on representative data rather than concluding a row store is slow purely from a theoretical model?

*Answer:* Performance depends on indexes, caching, selectivity, partitioning, statistics, hardware, and query plans. Actual measurement reveals row counts, timings, and query I/O.

### Exercise 13. Data Skipping

A row group has `min(created_at)=2025-01-01` and `max(created_at)=2025-03-31`. A query requests only December 2026. Can the row group be skipped?

*Answer:* Yes, if the engine uses min/max metadata and sees the range does not overlap the predicate. This is data skipping/zone map pruning.

### Exercise 14. Compression Is Not Always Effective

A column holds nearly unique random UUIDs per row. Why might dictionary encoding perform poorly?

*Answer:* High cardinality with little repetition means the dictionary approaches or exceeds the original data size while adding overhead. Choose encodings/codecs based on actual data distribution.

### Exercise 15. Total Cost Calculation

A column store makes reports 10x faster, but requires a CDC pipeline, a separate warehouse, lag monitoring, and extra storage costs. Should the decision be based solely on query speed?

*Answer:* No. Compare total cost of ownership, freshness, complexity, reliability, operations, and business value.

## 20. Checklist for Choosing Row-Oriented vs. Column-Oriented Storage

- [ ] Profiled actual read/write workloads.
- [ ] Determined whether queries read few rows/many columns or many rows/few columns.
- [ ] Defined P95/P99 latency and throughput requirements.
- [ ] Examined `INSERT`/`UPDATE`/`DELETE` rates and append-only characteristics.
- [ ] Evaluated compression/cardinality and CPU overhead.
- [ ] Checked column pruning, predicate pushdown, partition pruning, and data skipping.
- [ ] Reviewed indexes and covering indexes in row stores.
- [ ] Evaluated delta stores, compaction, delete bitmaps, or rewrites in column stores.
- [ ] Selected row group/segment/partition sizing per engine and workload.
- [ ] Defined freshness requirements and acceptable CDC/ETL lag.
- [ ] Measured on data of representative scale and distribution.
- [ ] Calculated storage, compute, pipeline, backup/restore, and operational costs.
- [ ] Identified the system of record and reconciliation process between OLTP and OLAP.
- [ ] Planned for schema evolution and update/delete handling.
- [ ] Avoided assuming a single model is optimal for every query.

## 21. Key Takeaways

- **Row stores** place values of the same row close together, generally suiting single/few-row reads and writes with many columns and OLTP workloads.
- **Column stores** place values of the same column together in segments, generally suiting scanning many rows while reading only a few columns in OLAP workloads.
- **The relational logical model does not change** merely because the physical layout shifts from row to column.
- **Column pruning** skips unused columns; **predicate pushdown** applies filters earlier; **partition pruning** skips partitions; **data skipping** skips blocks/segments using metadata.
- **Columnar compression** can be highly effective via dictionaries, RLE, delta encoding, bit packing, and codecs, depending on cardinality and data distribution.
- **Writes/updates in column stores** may use delta stores, batch appends, tombstones, delete bitmaps, and compaction; do not assume small updates are always cheap.
- **Parquet/ORC** are columnar file formats, not DBMSs; **Avro** is typically record-oriented serialization.
- **OLTP typically uses row stores and OLAP typically uses column stores**, though this is a trend rather than a strict boundary; hybrid architectures and mixed workloads are common.
- **Read replicas do not automatically turn a row store into a column store**; a separate analytical engine or layout is required to gain columnar benefits.
- **Choose based on workload and measurements**: latency, throughput, I/O, compression, freshness, update costs, and total operational cost.

Understanding row-oriented and column-oriented storage lets you explain why the same SQL table performs very differently depending on access patterns. Good decisions start by identifying how data is read, written, and analyzed, then selecting the layout, indexes, file formats, and pipelines that fit real-world requirements.
