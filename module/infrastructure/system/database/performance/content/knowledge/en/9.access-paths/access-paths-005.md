# Clustered Indexes and Table Organization Across DBMSs

How a database management system organizes rows on storage directly affects the number of pages that must be read, access locality, update costs, and query performance. An index may locate keys quickly, yet if the rows to be read are scattered across many pages, the DBMS still must perform numerous data accesses. Conversely, when data is arranged close to common access orders, a range query can read fewer pages and make better use of sequential I/O.

In the **DATABASE_PERFORMANCE** module, performance tuning must be grounded in workload measurement, execution plans, statistics, and data access mechanisms. The **Access Paths** chapter helps learners understand clustered indexes, heap tables, and how table organization differs across PostgreSQL, SQL Server, InnoDB, and Oracle. From there, learners can choose suitable keys, predict read/write query impacts, interpret execution plan signals, and verify whether changing data organization genuinely improves the workload.

After this lesson, you will be able to:

- Explain data locality and the relationship between storage order and I/O cost.
- Distinguish clustered indexes, heap tables, index-organized tables, and table-reordering commands.
- Describe conceptually how PostgreSQL, SQL Server, InnoDB, and Oracle organize data.
- Recognize the impact of clustered keys, primary keys, and secondary indexes on read/write queries.
- Evaluate clustering factor, page splits, fragmentation, and key size in the appropriate context.
- Choose an access path based on query predicates, data distribution, and execution plans.
- Design before/after measurements to confirm the benefits and costs of a change.

## 1. Why Does Data Organization Affect Performance?

### 1.1. Tables, Rows, and Data Pages

DBMSs typically store data on devices in pages or blocks. A single page holds many rows, depending on row size, page layout, and remaining free space. When a query needs a row, the DBMS must identify the page containing that row and bring the page into the buffer pool if it is not already there.

If frequently accessed rows sit near each other on storage, the DBMS can read fewer pages to retrieve a result set. If rows are scattered, the same query may have to touch many separate pages. This is the difference in data locality.

For example, an application frequently fetches orders for the same customer over time. If related orders are organized near each other, the query can read a relatively contiguous region of data. If rows are spread across many pages, the query may have to perform many scattered accesses.

Data organization does not affect only reads. When inserting or updating rows, the DBMS may have to find an appropriate spot, update indexes, allocate new pages, or move data. Therefore, an organization optimized for reads can make writes more expensive.

### 1.2. Random I/O and Sequential I/O

Two storage access patterns must be distinguished:

- **Random I/O:** reading or writing pages at scattered locations. Each operation can incur its own positioning, scheduling, and latency costs.
- **Sequential I/O:** reading a sequence of nearby pages. Devices and operating systems can generally handle this more efficiently via read-ahead and region-based reads.

SSDs dramatically reduce latency compared to spinning disks across many random access patterns, yet locality still matters. A query forced to read thousands of scattered pages still consumes bandwidth, CPU, cache memory, and processing time. With networked storage or cloud services, request counts and queuing can also have a clear impact.

Do not assume every range query is faster simply because data is sorted. The benefit depends on the number of rows selected, row size, access order, cache hit rate, and the DBMS's ability to leverage storage order.

### 1.3. Key Locality and Temporal Locality

A workload can access data along multiple dimensions:

- By identifier key, such as a specific order.
- By key range, such as all orders from one code to another.
- By time, such as the newest events for a customer.
- By business group, such as line items belonging to an invoice.
- By partition or tenant, such as data for one enterprise customer.

If physical order or index structure aligns with frequent access patterns, the number of pages read can decrease. However, a table typically serves several different access patterns. There is no single physical order optimal for every query.

For example, ordering an orders table by date can help time-based reports without necessarily helping queries by `customer_id`. Ordering by `customer_id` can improve customer queries while forcing time-based queries to visit many data regions. Design must be guided by critical workloads and service targets.

## 2. Table and Index Organization Concepts

### 2.1. Heap Table

A heap table is a table in which rows are stored at locations not maintained in the order of any specific index key. The DBMS can locate rows via row addresses, row identifiers, or internal lookup mechanisms.

Heap does not mean data is stored completely randomly or without structure. The DBMS still manages pages, free space, visibility, and metadata. The heap concept simply means physical row order is not maintained as a key-ordered clustered index.

A heap table can have many secondary indexes. Queries use an index to locate matching keys and then follow a pointer or row identifier to the data page. If needed rows sit on many different pages, the table access step can generate heavy scattered I/O.

### 2.2. Clustered Index

A clustered index is an index structure tied directly to how data rows are stored or that defines row ordering at the leaf page level. Specific terminology and mechanics vary across DBMSs.

In DBMSs where the clustered index is the table's data structure, the B-tree leaf pages contain the data rows themselves. Finding a key through the clustered index brings the query directly to the data without needing an extra separate heap lookup step like some heap + secondary index models.

A table generally has only one primary clustered order because a set of rows cannot simultaneously be physically stored in multiple independent key orders. Other access patterns still require secondary indexes or other structures.

### 2.3. Secondary Index

A secondary index is an auxiliary index used to access data by a key different from the table's primary storage organization. Depending on the DBMS:

- A secondary index may store a row locator or row identifier pointing to a row in a heap.
- A secondary index may store the clustered key as the row identifier in a clustered table.
- A secondary index may include extra columns to satisfy queries without reading the full row.

Secondary indexes expand available access paths, yet every additional index increases storage space and write costs. `INSERT`, `DELETE`, and `UPDATE` on indexed columns may have to modify multiple structures. When a clustered key changes, secondary indexes in some DBMSs must also update their row identifier references.

### 2.4. Index-Organized Table

An index-organized table (IOT) is an organization in which row data is stored inside a B-tree index structure ordered by primary key, instead of keeping a separate heap and using indexes to point into the heap. Oracle supports IOTs as a table organization option.

An IOT can fit when most queries access by primary key or by a range of that key. However, columns outside the main structure or queries on other keys may require secondary indexes and additional access steps. Large rows or tables with many columns beyond what belongs in the index structure may require an overflow mechanism depending on design.

An IOT is not the default choice for every table. Evaluate row size, primary key, read/write ratio, queries on other keys, and structure maintenance costs.

### 2.5. Distinguishing Logical Order from Physical Order

SQL result ordering is guaranteed only when the query specifies `ORDER BY`. A table being organized by a clustered key does not mean a query without `ORDER BY` will always return rows in that order.

The optimizer may pick a different access path, execute a parallel scan, perform a join, or sort. Applications must never rely on incidental physical table order to guarantee result order.

## 3. Data Organization Models by DBMS

The same term can carry different meanings across products. When reading documentation or execution plans, tie concepts to the exact DBMS and version.

### 3.1. PostgreSQL: Heap Tables and the CLUSTER Command

PostgreSQL stores rows in heap tables. B-tree indexes store keys and tuple location information in the heap. When a query uses an index scan, PostgreSQL may have to visit the heap to check visibility or fetch columns not satisfied by the index.

PostgreSQL provides the `CLUSTER` command to reorder a table's rows according to an existing index:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);

CLUSTER orders USING idx_orders_customer_created;
~~~

This command rewrites the table in index order at the time it runs. It can improve locality for queries reading rows by `customer_id` and `created_at` when the access pattern aligns.

However, PostgreSQL `CLUSTER` does not turn the heap into a continuously maintained clustered index. Subsequent `INSERT` and `UPDATE` operations are not automatically kept in the sorted order. Over time, locality can degrade and re-running `CLUSTER` must be evaluated as part of a maintenance plan.

`CLUSTER` requires a strong lock on the table while running and may need additional disk space to write the rewritten copy. Before running it on a live system, check table size, lock duration, free space, replication, maintenance windows, and workload impact. Do not use this command as an ad-hoc action on a large table serving heavy traffic.

PostgreSQL can also use BRIN indexes for data physically correlated with a column value, such as an event table loaded roughly in time order. BRIN stores summary metadata per block range, is compact, and is useful when data has strong locality. It is not a clustered index and does not guarantee row order.

### 3.2. SQL Server: Clustered Indexes and Heaps

In SQL Server, a clustered index determines how data rows are organized at the leaf pages of the B-tree. Leaf pages contain the data rows themselves. If a table has no clustered index, it is a heap.

A SQL Server table can have one clustered index. Nonclustered indexes typically store index keys alongside a row locator. If the table has a clustered index, the row locator in a nonclustered index is typically the clustered key; if the table is a heap, the locator may be a RID.

Example:

~~~sql
CREATE CLUSTERED INDEX CX_Orders_OrderId
ON dbo.Orders (OrderId);
~~~

When a query needs a range of `OrderId`, the clustered index can supply leaf pages in key order. The query can read a contiguous page region and extract data directly from there.

If a query only needs columns contained in a nonclustered index, SQL Server can use a covering index to avoid a `Key Lookup` to the clustered index or a `RID Lookup` to the heap. If many rows are needed and the index does not cover them, many individual lookups can drive up I/O.

The clustered key has wide-ranging impact because it is referenced in nonclustered indexes. A wide clustered key enlarges secondary indexes; an unstable or frequently updated key can trigger maintenance overhead. Therefore, a clustered key should generally be narrow, stable, and aligned with important queries.

### 3.3. MySQL InnoDB: Primary Key as Clustered Index

In InnoDB, table data is organized in a clustered index, typically based on the primary key. The clustered index leaf pages contain row data. If no primary key is declared, InnoDB picks a suitable non-nullable unique index; if none exists, InnoDB generates an internal row identifier.

InnoDB secondary indexes store the secondary key alongside the primary key value to identify the row. When a query uses a secondary index and needs columns not present in that secondary index, InnoDB may have to look up the clustered index using the primary key. This is often referred to as a double lookup (secondary index lookup followed by clustered index lookup).

Example:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at DATETIME NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY idx_customer_created (customer_id, created_at)
) ENGINE = InnoDB;
~~~

A query by `customer_id` and `created_at` can use the secondary index. If it needs `total_amount` and the index lacks that column, the engine may access the clustered index to fetch the rest of the row.

A secondary index containing the queried columns can serve as a covering index and eliminate the clustered index lookup step. However, widening an index increases size, buffer pool footprint, and update overhead. Add columns only after measuring the workload.

InnoDB primary keys should be chosen carefully. Long keys make every secondary index store a longer row identifier. Monotonically increasing keys typically concentrate inserts at the end of the tree, helping locality and reducing page scatter across many workloads, though they can create a write hotspot under very high concurrency. Random keys spread insert positions, which can increase page splits and fragmentation; however, the right choice also depends on uniqueness, write distribution, and business requirements.

### 3.4. Oracle: Heap Tables, Indexes, and Index-Organized Tables

Oracle typically organizes tables as heap tables, where rows have separate storage locations and indexes use `ROWID` to locate rows. An index range scan can find `ROWID`s and then perform `table access by rowid` to retrieve missing columns.

Oracle also supports index-organized tables (IOTs), in which data is organized by primary key within a B-tree structure. An IOT can eliminate the table access step for queries by primary key or primary-key range.

Oracle tracks a `clustering factor` in index statistics. Clustering factor reflects how closely key order in the index correlates with physical row placement in the heap table. A value close to the number of table blocks generally indicates that nearby keys tend to reside in nearby blocks; a value close to the number of rows can indicate that rows in index order are scattered across many blocks. This is a metric used to estimate `table access by rowid` cost, not a fragmentation percentage or free block count.

If the clustering factor is high for queries that frequently scan an index range and then visit the heap, block reads can be substantial. An IOT or changing data organization may be worth considering, provided other queries and write costs are evaluated.

### 3.5. Comparison Table

| DBMS | Default organization / core concept | How secondary indexes locate data | Key points to note |
|---|---|---|---|
| PostgreSQL | Heap table; separate indexes | TID / tuple location in heap | `CLUSTER` reorders once; does not automatically maintain order |
| SQL Server | Clustered index or heap | Clustered key or RID | One clustered index; nonclustered indexes carry row locators |
| MySQL InnoDB | Clustered index by primary key or internal surrogate | Secondary key plus primary key | Primary key affects the size of every secondary index |
| Oracle | Heap table or IOT | `ROWID` for heap; key structure for IOT | Clustering factor helps evaluate locality of index-to-table access |

Do not copy a clustered index design verbatim from SQL Server to PostgreSQL or InnoDB. Despite shared terminology, storage mechanics, costs, and maintenance behavior differ.

## 4. Locality and Signals in Access Paths

### 4.1. Index Seek or Index Scan Does Not Guarantee Low I/O

A query using an index can still read many pages. For instance, an index range scan may match 100,000 keys whose rows reside across many different heap pages. The DBMS must perform numerous table accesses to fetch columns absent from the index.

When reviewing an execution plan, distinguish:

- Rows found in the index.
- Number of table or heap accesses.
- Number of blocks or pages read.
- Number of child node iterations.
- Rows filtered out after fetching from the table.
- Whether the index covers the queried columns.

An index-based access path can outperform a full scan when selectivity is high. However, if a query needs a large fraction of rows, traversing an index and doing scattered heap reads can cost more than a sequential table scan.

### 4.2. Range Scans and Locality

Range queries can leverage B-tree key ordering. Example:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at < TIMESTAMP '2026-02-01 00:00:00'
ORDER BY created_at;
~~~

A composite index on `(customer_id, created_at)` can jump to customer 42's key region and read the relevant time range. If physical row order or index leaf pages have good locality, data accesses can drop.

Remember that a B-tree index maintains key order within the index structure, which does not automatically mean the heap table is ordered the same way. In PostgreSQL and Oracle heaps, the heap access step can still be scattered. In SQL Server clustered indexes and InnoDB clustered indexes, leaf-level data follows the primary key order of the clustered structure.

### 4.3. Covering Indexes and Index-Only Access

An index covers a query when it contains all columns needed to filter, join, sort, and return results. In that case, the DBMS can skip part or all of the table access step.

Example:

~~~sql
CREATE INDEX idx_orders_customer_created_amount
ON orders (customer_id, created_at, total_amount);
~~~

This index can support queries fetching `total_amount` by `customer_id` and `created_at`. However, placing large columns or many columns in an index increases its size and write cost.

In PostgreSQL, index-only scans also depend on the visibility map. If a heap page is not marked all-visible, the engine must still check the heap to confirm row version visibility. Thus, a plan may say `Index Only Scan` while still showing `Heap Fetches`. Read actual metrics rather than relying solely on the node name.

In SQL Server, nonclustered indexes can use `INCLUDE` to store columns at the leaf level without adding them to the sort key. InnoDB lacks an equivalent `INCLUDE` syntax; columns added to a secondary index participate in the index structure according to engine rules.

### 4.4. Random Lookups and Repeated Lookups

A nested loop join may execute its inner lookup many times. Each individual lookup reads only a few pages, yet the cumulative access count can be huge.

For example, an outer relation has 50,000 rows and each row triggers a lookup into the customers table. If pages are not in cache or accesses are scattered, total I/O can be high even though each individual lookup is cheap.

When reading plans, multiply iteration counts by per-iteration cost appropriately, and inspect loops and buffer statistics. Where feasible, filter the outer input before joining, use a more suitable join strategy, or ensure an index exists on the join key.

## 5. Choosing Clustered Keys and Primary Keys

### 5.1. Selection Criteria

A key used to organize data should be evaluated across several properties:

- **Width:** the longer the key, the larger the index structure and referencing indexes can become.
- **Stability:** keys that rarely change reduce structure-update costs.
- **Uniqueness:** keys must uniquely identify rows as required.
- **Insertion order:** ascending, random, or distributed by tenant.
- **Locality:** does the key align with frequent range queries?
- **Write distribution:** do concentrated inserts in one region create a hotspot?
- **Workload alignment:** which fields do critical queries typically filter or sort by?

There is no single key type optimal for every application. Auto-incrementing keys favor sequential inserts and compactness, though they do not suit every query. Random UUIDs suit distributed ID generation yet can enlarge indexes and scatter inserts. Time-ordered UUIDs or composite keys can balance some traits, though key generation and system requirements must be weighed.

### 5.2. Wide Keys Impact Secondary Indexes

In InnoDB, every secondary index stores the primary key to locate rows in the clustered index. In SQL Server, nonclustered indexes use the clustered key as the row locator when the table has a clustered index. Consequently, a wide primary key or clustered key enlarges all secondary indexes.

For example, if a table has eight secondary indexes and the primary key is a long string, the repeated key across secondary indexes can significantly increase storage footprint, page count, and cache pressure. A small, stable surrogate key can reduce this cost; the business key can still be enforced with a separate unique constraint or unique index.

However, adding a surrogate key introduces an extra structure and can affect queries. Measure total cost rather than changing keys based purely on theoretical size.

### 5.3. Sequential Keys and Write Hotspots

Monotonically increasing keys generally cause new records to be inserted near the end of the B-tree. This can reduce scatter and improve locality. However, at very high write concurrency, many transactions may update the trailing page region simultaneously, creating latch contention or page contention depending on the engine.

Random keys distribute insert locations, reducing concentration in one spot at the risk of page splits, fragmentation, and poor cache locality. Roughly time-ordered keys can mitigate part of the scatter issue while retaining growth progression.

Identify real issues using wait statistics, page splits, write throughput, buffer usage, and latency. Do not switch key types based solely on a blanket rule that sequential is always good or random is always bad.

## 6. Page Splits, Fragmentation, and Fill Factor

### 6.1. What Is a Page Split?

A B-tree stores keys on sorted pages. When a leaf page lacks room for a new key at its required insertion position, the engine may have to split the page (page split), redistribute entries to a new page, and update related tree pointers.

Page splits can:

- Generate extra write operations and WAL/transaction log volume.
- Increase the number of pages in the index.
- Alter page locality.
- Add work for backups, replication, and caching.
- Increase insert or update latency in certain workloads.

The severity and handling of page splits vary across engines. Do not conclude an index is badly designed from a raw page split count alone; inspect split rate, workload type, and latency impact.

### 6.2. Fragmentation and Locality

Fragmentation generally describes a state where pages or data regions are no longer organized favorably for the access pattern. Depending on the DBMS, the term may refer to page fill fullness, logical order vs. physical order, or physical page scatter.

In a heap, an `UPDATE` that lengthens a row may require moving the row version or creating a new tuple elsewhere. In a B-tree, random key inserts can split pages so physical page order on storage is no longer contiguous. On SSDs, however, the impact of physical fragmentation differs from HDDs; do not rebuild every index on a fixed schedule without measuring.

### 6.3. Fill Factor

Fill factor specifies the target fullness percentage for pages when creating or rebuilding certain indexes or tables. Leaving free space can reduce page splits when new data is inserted near existing positions, in exchange for a larger index and potentially more pages to read.

For example, in PostgreSQL, you can set `fillfactor` on a B-tree index:

~~~sql
CREATE INDEX idx_events_tenant_time
ON events (tenant_id, created_at)
WITH (fillfactor = 85);
~~~

The value 85 is just an example, not a universal recommendation. If a workload is mostly reads with few updates, a high fill factor saves space. If there are frequent updates or mid-key inserts, leaving headroom can reduce splits. Check your DBMS documentation and measure on real workloads.

### 6.4. Do Rebuilds or Reorganizes Always Improve Things?

Rebuilding or reorganizing an index can alter page ordering and fill levels, yet it also consumes I/O, CPU, and temporary space, and can lock or contend with the workload. In some engines, operations can run online within certain limits; in others, a maintenance window is required.

Perform them only when metrics reveal a concrete problem and expected benefits outweigh costs. Afterward, re-measure plans, page counts, read/write latency, and system impact.

## 7. Reading Execution Plans to Evaluate Access Paths

### 7.1. Nodes to Identify

Node names vary by DBMS, but they can be grouped by meaning:

| Access path type | General meaning | Question during analysis |
|---|---|---|
| Table/Sequential Scan | Reads most or all of the table | Is scanning many rows actually necessary? |
| Index Seek/Range Scan | Locates keys or scans an index range | How many keys are matched and how many rows are read? |
| Index Scan | Traverses part or all of an index | Is the index smaller than the table or covering the query? |
| Bitmap access | Collects row locations and visits the table in groups | Are heap blocks reduced compared to scattered lookups? |
| Key Lookup/RowID Lookup | Uses identifiers from an index to fetch rows | Are there too many individual lookups? |
| Index Only/Covering access | Returns results from the index without reading the table where possible | Are there any heap fetches or missing columns? |

You cannot conclude an access path is good from its name alone. Inspect actual rows, loops, logical/physical reads, buffer counts, lookup counts, and execution time.

### 7.2. SQL Server: Key Lookup and RID Lookup

For a table with a clustered index, a nonclustered index may locate a set of keys yet lack required output columns. SQL Server must perform a `Key Lookup` to fetch rows from the clustered index.

If the table is a heap, the equivalent step is a `RID Lookup`. When the number of rows needing lookups is small, this cost may be acceptable. When tens of thousands or millions of lookups occur, random access cost can be substantial.

One direction to test is creating a covering nonclustered index with appropriate `INCLUDE` columns. However, a new index raises write costs and storage usage. Measure lookup counts, logical reads, and write query impact.

### 7.3. PostgreSQL: Index Scan, Bitmap Heap Scan, and Index Only Scan

PostgreSQL may choose:

- `Index Scan`: traverses the index and visits the heap by TID.
- `Bitmap Index Scan` paired with `Bitmap Heap Scan`: collects tuple locations and accesses the heap by block group, which can cut down random accesses when many rows match.
- `Index Only Scan`: returns results from the index when required data is in the index and the visibility map allows skipping heap fetches.

A `Bitmap Heap Scan` can appear when a condition selects too many rows for individual lookups yet still does not warrant a full table scan. If the bitmap turns lossy, the DBMS must recheck the condition on rows inside those blocks. Execution plans can show exact vs. lossy heap blocks and rows removed by recheck.

Read block counts, heap fetches, and actual rows to understand why the optimizer selected that access path.

### 7.4. Oracle: Index Range Scan and Table Access by ROWID

Oracle often performs an `Index Range Scan` to locate keys in a B-tree and then uses `ROWID` to retrieve rows from a heap table. If the clustering factor is high, `ROWID`s can point to many scattered blocks, making the table access step I/O-intensive.

Index-only access can avoid reading the table if every needed column is present in the index and conditions allow. Adding columns to an index increases size and maintenance cost. Inspect the actual plan along with `buffer gets` and `physical reads` when runtime execution statistics are available.

## 8. Data Organization Selection Examples

### 8.1. Orders Table Queried by Customer and Time

Suppose an `orders` table has hundreds of millions of rows. Critical queries frequently fetch the 50 most recent orders for a customer:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 50;
~~~

A composite index on `(customer_id, created_at)` can support filtering by customer and reading by time. In a PostgreSQL heap, the query can use an index scan and then visit the heap; if the index covers the required columns and the visibility map permits, an index-only scan can be used. In SQL Server, a clustered key or nonclustered covering index may be selected depending on table organization. In InnoDB, the secondary index contains the primary key and may need to look up the clustered index to fetch `total_amount` if that column is not covered.

Design questions:

- What percentage of the workload does this query represent?
- Are there many other queries filtering globally by time?
- Is a single customer's data frequently read sequentially?
- Is the total number of rows returned per customer small compared to the whole table?
- Is the update cost of `total_amount` or `created_at` significant?
- Does adding `total_amount` to the index make the index too large?

If customer-based queries represent a large share and data has suitable locality, a composite index can be a good choice. Physically clustering the table in the same order is only worth considering when many heap-access queries benefit and maintenance costs fit.

### 8.2. Event Table with Continuous Time-Ordered Writes

An `events` table receives continuous writes and is commonly queried over recent time ranges. If data is ingested roughly in `created_at` order, pages can have physical correlation with time.

In PostgreSQL, a BRIN index on `created_at` can skip irrelevant block ranges without needing an index as large as a full B-tree. BRIN works well when physical order correlates strongly with column values. If events arrive late or are inserted with out-of-order timestamps, effectiveness drops.

In SQL Server, a time-ordered clustered index arranges data in key order, though write hotspots at the end of the index and queries by `tenant` or `event_type` must be evaluated. In InnoDB, choosing `created_at` as the primary key causes every secondary index to carry the timestamp key; this can be a poor choice if a different business identifier or queries on other keys dominate.

Do not apply the exact same design across every DBMS. Evaluate how each engine organizes tables and secondary indexes.

### 8.3. Heavily Updated Transaction Table

A transaction table experiences heavy `INSERT` and `UPDATE` traffic while reads query across several different keys. The clustered key should be stable and compact; secondary indexes should be created only for high-value access paths.

Creating too many indexes to serve every query forces every `INSERT`/`UPDATE` to maintain extra structures, increasing WAL or transaction log volume, cache pressure, and storage footprint. If a clustered key changes frequently, the cost can ripple into secondary indexes on engines that use the clustered key as a locator.

Prioritize high-frequency workloads or strict latency targets. Infrequent queries may accept scans or be handled by separate reporting/background jobs.

## 9. Workflow for Verifying Data Organization Changes

A change to a clustered key, index, or table ordering has wide impact. Verify sequentially:

1. **Select the workload:** list critical read/write queries, call ratios, and concurrency levels.
2. **Record the baseline:** capture execution plans, logical reads, buffer hits/reads, physical I/O, p50/p95/p99 latency, throughput, and errors.
3. **Measure locality:** inspect blocks or pages accessed, clustering factor if exposed by the DBMS, heap fetches, lookup counts, and data distribution.
4. **State a hypothesis:** e.g., a range query reads too many heap pages due to scattered rows, or a secondary index causes excessive lookups.
5. **Test one change:** create a composite index, covering index, change a clustered key, or reorder the table in a test environment.
6. **Run the same workload:** keep data, parameters, concurrency, cache policy, and measurement window identical.
7. **Evaluate both reads and writes:** measure latency and throughput of target queries alongside `INSERT`, `UPDATE`, `DELETE`, and other queries.
8. **Check operational costs:** index size, build/rebuild time, locking, logging, replication, and disk space.
9. **Keep or revert:** keep the change only when benefits are reproducible and the system still satisfies all other targets.

### 9.1. Before-and-After Comparison Table

| Metric | Before | After | Meaning |
|---|---:|---:|---|
| Customer query p95 | 180 ms | 65 ms | Target query improved |
| Logical/buffer reads | 8,500 | 2,100 | Fewer pages touched |
| Physical reads | 900 | 180 | Fewer measured storage reads |
| INSERT p95 | 12 ms | 19 ms | Write cost increased |
| Index size | 4 GB | 6 GB | Storage footprint increased |
| Deadlocks | 0 | 0 | No increase during test |

These figures are illustrative examples, not standard thresholds. A change may be acceptable if read gains meet goals while write costs and storage stay within budget. If it improves one query while slowing down many write transactions past targets, revisit the design.

### 9.2. Verify Correctness and Durability

Data organization and indexes must never alter query semantics or transactional guarantees. After changes, verify:

- Query results match the reference dataset.
- Unique constraints and foreign keys remain enforced.
- `INSERT`/`UPDATE`/`DELETE` do not lose or duplicate rows.
- Transactions and isolation continue working properly.
- Replication, backup, and recovery meet requirements.
- Queries outside the main workload do not suffer severe regressions.

Never rely on raw benchmark numbers alone to declare a change production-ready.

## 10. Common Mistakes

**Assuming a clustered index makes every query faster.**  
Clustered order prioritizes only one data order. Queries on other keys may still need secondary indexes or read many pages.

**Assuming PostgreSQL CLUSTER maintains order after subsequent writes.**  
The `CLUSTER` command reorders the table at execution time. Later modifications are not automatically kept in index order.

**Using one clustered key for every workload.**  
A key suited to time-range queries may be poorly suited to queries by tenant or another business key.

**Choosing an overly wide primary key.**  
In InnoDB and SQL Server, the primary key or clustered key may be repeated inside secondary indexes. Wide keys inflate storage and cache pressure.

**Assuming an index seek is always cheaper than a scan.**  
If a query needs many rows and requires scattered lookups, a scan can be cheaper. Compare actual page counts and timings.

**Creating covering indexes for every query.**  
Large indexes raise write, build, backup, and cache costs. Add columns only when workload metrics prove the benefit.

**Confusing fragmentation with a single root cause.**  
Page splits, fill levels, physical ordering, and caching are distinct factors. Choose remedies based on specific metrics.

**Running CLUSTER or rebuilds on large tables without accounting for lock time and disk space.**  
Data-rewriting operations can require substantial space and maintenance windows.

**Relying on physical order to guarantee SQL results.**  
Only `ORDER BY` guarantees result order.

## 11. Access Path Analysis Template

When reviewing a query or proposing a table organization change, you can document it using this template:

| Item | Question to answer |
|---|---|
| Workload | Which queries matter, and what are their frequency and concurrency? |
| Access predicates | Filtering by single key, range, time, or multiple columns? |
| Table organization | Heap, clustered index, InnoDB clustered primary key, or IOT? |
| Indexes | What are the keys, column order, width, and covering columns? |
| Access path | Scan, seek, range scan, lookup, bitmap, or index-only? |
| Locality | Do related rows sit near each other? Is there a clustering factor or supporting block count? |
| Read cost | Logical reads, buffer reads, physical I/O, heap fetches, and latency? |
| Write cost | Page splits, index maintenance, logging, locks, and write throughput? |
| Operational cost | Storage size, build/rebuild time, locking, and replication impact? |
| Verification | Does the same workload show repeatable improvement before/after? |

Example evidence-based statement:

"The query fetching a customer's most recent orders is using a secondary index but performing numerous heap reads. Accessed rows are scattered across many blocks. A covering index may cut table accesses; we should test and measure index size, `INSERT`/`UPDATE` cost, and p95 latency of related queries."

Or:

"In SQL Server, the nonclustered index locates the keys, but `Key Lookup` runs tens of thousands of times. A covering index with `INCLUDE` for the returned columns may reduce lookups. Verify logical reads and write cost after the change."

A sound assessment clearly separates observed data, hypotheses, and interventions to test. It never draws conclusions from an index name or a single fragmentation figure alone.

## 12. Conclusion

Clustered indexes and table organization determine how a DBMS places data on pages, how secondary indexes locate rows, and how many accesses a workload requires. Heap tables, clustered indexes, and index-organized tables operate differently; PostgreSQL, SQL Server, InnoDB, and Oracle also have distinct implementations. Therefore, understand the exact semantics of the DBMS you are using before applying a design.

When selecting an access path, examine selectivity, actual row counts, pages accessed, lookup counts, covering access, clustering factor, or heap fetches as applicable. Clustered keys must be evaluated on width, stability, insertion order, write distribution, and critical queries. An index that speeds up reads can slow down writes and increase storage; a table reordering operation can improve locality yet requires locks and operational space.

Optimization decisions are validated only when repeated measurements under a representative workload demonstrate latency or throughput gains while write and operational costs remain acceptable and data correctness stays intact.

## Self-Check Questions

1. How does data locality affect the number of pages that must be read and I/O cost?
2. How do heap tables and clustered indexes differ in how data rows are organized?
3. Why is PostgreSQL `CLUSTER` not equivalent to a continuously maintained clustered index in SQL Server?
4. For what purpose does InnoDB store the primary key inside secondary indexes?
5. What does Oracle's clustering factor help estimate?
6. Why can an Index Scan generate more I/O than a Sequential Scan?
7. Which access step does a covering index reduce, and what additional costs does it introduce?
8. How can a wide or frequently updated clustered key affect secondary indexes?
9. How do page splits and fill factor relate to write workloads?
10. Design an experiment to compare heap access against a data organization approach with better locality, covering both read and write queries.

A good access path design is one proven by real workload metrics: needed data is located efficiently, write costs remain controllable, and the system preserves all data guarantees.
