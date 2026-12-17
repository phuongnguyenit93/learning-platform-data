# Heap-Organized Tables vs. Key-Organized Data

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how a table is stored as **heap-organized** and how **key-organized / index-organized** storage orders data by key.
2. Distinguish logical query result ordering from the physical placement of rows on data pages.
3. Describe the roles of pages, rows, row locators, indexes, and keys in locating data.
4. Compare advantages, limitations, and update costs of both organizations for key lookups, full table scans, and range queries.
5. Recognize how DBMSs such as PostgreSQL, SQL Server, InnoDB/MySQL, and Oracle implement heaps, clustered indexes, or index-organized tables.
6. Choose an appropriate organization based on query patterns, key size, write frequency, storage requirements, and operational needs.

This lesson belongs to the **Data Storage** chapter of the `DATABASE_FUNDAMENTALS` module, helping learners understand table structures, keys, indexes, and how DBMSs organize data to serve queries. SQL examples focus on PostgreSQL; the DBMS comparison highlights differences, because terminology and implementations are not identical across products.

## 1. A Relational Table Is Not an Ordered Text File

Looking at query output:

```text
ma_don | ma_khach | ngay_dat   | tong_tien
-------+----------+------------+----------
1001   | KH01     | 2026-01-05 | 150000
1002   | KH02     | 2026-01-06 | 320000
1003   | KH01     | 2026-01-07 | 210000
```

we typically see rows displayed top to bottom. In the relational model, however, a table is a relation consisting of tuples; **row order is not an attribute of a relation**. Without specifying `ORDER BY`, an application must never assume the DBMS will return rows in insertion order, primary key order, or physical storage order.

At the storage layer, the DBMS still must place rows into concrete storage units, typically **pages**. How the DBMS arranges and locates rows affects:

- The cost of reading one row by primary key.
- The cost of a full table scan.
- The efficiency of key range queries, such as orders within a date range.
- The number of page reads when fetching multiple nearby rows.
- The cost of `INSERT`, `UPDATE`, `DELETE`, and index maintenance.

Two organizational categories are commonly used to describe this difference:

- **Heap-organized table:** rows are stored in a heap storage area; physical order is not maintained according to a specific business key.
- **Key-organized table:** row data is organized by a key, typically via an ordered index tree structure such as a B-tree/B+ tree. Some DBMSs call this a clustered index or index-organized table.

This is a conceptual classification. Each DBMS has its own physical design; do not assume the words “heap” or “clustered” always denote the exact same byte layout across all systems.

## 2. Pages, Rows, and Row Locators

### 2.1. Data Pages

DBMSs typically read and write data by **page** rather than fetching individual bytes. A page has a DBMS-defined or configurable size; it contains headers, free-space management info, and rows/tuples or portions of their data.

Simple model:

```text
Data file
  ├── Page 0
  │    ├── Header / management info
  │    ├── Row A
  │    ├── Row B
  │    └── Row C
  ├── Page 1
  │    ├── Header / management info
  │    ├── Row D
  │    └── Row E
  └── Page 2
       ├── Header / management info
       └── Row F
```

This diagram is illustrative only. A large row may span multiple pages or use out-of-row storage; DBMSs have different mechanisms for oversized values.

### 2.2. Row Locators

A **row locator** is information helping the DBMS locate a row once a lookup key is matched. For example:

- PostgreSQL uses the heap tuple address, commonly represented via **TID** (tuple identifier), consisting of block/page number and tuple offset within the page.
- SQL Server heaps use **RID** (row identifier) as the locator in nonclustered indexes; conceptually, RID points to file/page/slot.
- For tables with a clustered index in SQL Server, the locator in nonclustered indexes is typically based on the clustering key (plus a uniqueifier if the clustering key is non-unique).
- InnoDB uses the **primary key** as the row locator in secondary indexes.

A row locator is an internal storage detail. Never store TIDs/RIDs as business keys in applications; they can change when rows move or tables are reorganized.

## 3. Heap-Organized Tables: Storing Rows in a Heap Area

### 3.1. What Is a Heap?

In a heap organization, rows are placed wherever suitable free space is available in the table's storage area. The DBMS does not have to maintain the entire table sorted in ascending primary key order.

Illustrative example:

```text
HEAP: ORDERS

Page 0                 Page 1                 Page 2
+------------------+   +------------------+   +------------------+
| ma_don = 1042    |   | ma_don = 1008    |   | ma_don = 1015    |
| ma_don = 1003    |   | ma_don = 1051    |   | ma_don = 1001    |
| ma_don = 1030    |   | ma_don = 1012    |   | ma_don = 1048    |
+------------------+   +------------------+   +------------------+

No guarantee that rows are ordered by ma_don.
```

Rows can be added to any page with sufficient room; when an update enlarges a row, the DBMS may need to move it or create a new version depending on architecture. Physical positions can change over time.

**Heap does not mean data is arranged purely at random.** The DBMS follows page and free-space management rules. The key point is that it does not maintain global physical ordering by a sorting key like clustered/index-organized storage does.

### 3.2. Finding Rows in a Heap Using an Index

A heap can have one or more secondary indexes. For example, a B-tree index on `ma_don` stores keys and row locators:

```mermaid
flowchart LR
    Q["Find ma_don = 1003"] --> I["B-tree index<br/>ma_don"]
    I --> L["Row locator<br/>page + slot / TID"]
    L --> P["Heap page"]
    P --> R["Read complete row"]
```

General process:

1. The DBMS looks up key `ma_don = 1003` in the B-tree.
2. The index returns the row locator.
3. The DBMS reads the corresponding heap page and retrieves the row.

This is an **index lookup**. If the query needs columns not in the index, the DBMS usually accesses the heap to fetch the remaining data. If the query needs a huge number of rows, jumping across many heap pages can incur substantial I/O cost.

### 3.3. Heap Scan

When a query needs most of the rows in a table, the DBMS can scan heap pages sequentially rather than going through an index and jumping to individual rows:

```mermaid
flowchart TD
    A["SELECT many rows"] --> B{"Estimate rows to read"}
    B -->|"Few rows, selective predicate"| C["Index Scan / Index Lookup"]
    B -->|"Most of table"| D["Sequential / Heap Scan"]
    C --> E["Read relevant pages"]
    D --> F["Scan heap pages sequentially"]
```

There is no rule that using an index is always faster. If a query needs 70–90% of the table, a sequential scan can be cheaper than traversing an index and reading scattered pages. The actual threshold depends on statistics, caches, row width, indexes, and the query plan.

### 3.4. Advantages and Limitations of Heaps

**Advantages**

- Inserting rows is relatively flexible since there is no need to find an exact sorted position across the whole table.
- Well suited for tables frequently scanned in bulk or with diverse access patterns.
- Can support multiple independent indexes for different lookup paths.
- Does not force carrying a potentially wide clustering key as the locator inside every secondary index.

**Limitations**

- Looking up a row by key typically requires consulting an index and then accessing a heap page.
- Queries fetching many rows in key order may have to read scattered heap pages.
- Indexes and the heap are separate structures that must be kept synchronized.
- Row updates can change row locators or tuple versions; the DBMS must preserve consistency between indexes and the heap.

A heap is not inherently slow. A heap table with well-chosen indexes and selective queries can perform very effectively.

## 4. Key-Organized Storage: Data Ordered by Key

### 4.1. Core Idea

In a key-organized table, row data is stored in an ordered search structure by key, typically a B-tree or B+ tree variant. Tree nodes guide lookups down to leaf regions; at the leaf level, the DBMS may store the actual row data or locating information to the row.

Two common implementations:

- **Clustered index:** data rows are organized according to the clustered index key; in some DBMSs, the leaf level of the clustered index *is* the row data itself.
- **Index-organized table (IOT):** rows are stored within a primary-key index structure instead of maintaining a separate heap holding full rows.

These terms are related yet not strictly synonymous. Read how each specific DBMS defines its structures.

### 4.2. B+ Tree Illustration

```mermaid
flowchart TD
    R["Root: 30 | 60"]
    R --> N1["Internal: 10 | 20"]
    R --> N2["Internal: 40 | 50"]
    R --> N3["Internal: 70 | 80"]
    N1 --> L1["Leaf: 05, 10, 15"]
    N1 --> L2["Leaf: 20, 25"]
    N2 --> L3["Leaf: 30, 35, 40"]
    N2 --> L4["Leaf: 45, 50, 55"]
    N3 --> L5["Leaf: 60, 65, 70"]
    N3 --> L6["Leaf: 75, 80, 90"]
```

This illustrates a simplified ordered tree structure; exact key counts per node and leaf linking depend on implementation. To find a key, the DBMS traverses from the root through internal nodes to the target leaf. For range queries, consecutive leaves can be scanned in key order.

### 4.3. Range Queries Benefit

Suppose an orders table is organized by `ngay_dat` or a key starting with `ngay_dat`. The query:

```sql
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang
WHERE ngay_dat >= DATE '2026-01-01'
  AND ngay_dat <  DATE '2026-02-01'
ORDER BY ngay_dat, ma_don;
```

can locate the start of the range in the tree and then read consecutive leaf regions. Because row data is stored according to that key, rows close in key order tend to sit physically closer together, reducing page reads when retrieving many rows in a range.

However, an ordered index **does not guarantee** every query will be fast. If predicates do not match an appropriate key prefix, if the query fetches most of the table, or if rows are very wide, the DBMS may choose a different plan.

### 4.4. Advantages and Limitations

**Advantages**

- Lookups by the organizing key are typically efficient.
- Range queries by key can read nearby rows with better locality.
- Can eliminate a hop from index to heap when row data resides directly in the index leaf level.
- Can satisfy queries needing key order with less sorting work, depending on the DBMS and plan.

**Limitations**

- Inserting keys into the middle of populated regions can trigger page splits or tree rebalancing.
- Updating the organizing key may force rows to relocate.
- Wide keys enlarge tree structures and can bloat secondary indexes.
- Random writes across key ranges can increase I/O and fragmentation.
- Reorganizing or maintaining the structure can require significant resources and locks.

## 5. Distinguishing Key Order from `ORDER BY`

A key-organized table **does not replace `ORDER BY`**.

Example:

```sql
SELECT *
FROM don_hang;
```

There is no guarantee results are returned ordered by `ma_don`, `ngay_dat`, or physical page order, even if the table has a clustered index or index-organized structure.

To guarantee deterministic result order:

```sql
SELECT ma_don, ngay_dat
FROM don_hang
ORDER BY ma_don;
```

The DBMS may leverage an ordered index to avoid an explicit sort step, yet **ordering semantics come solely from `ORDER BY`**. Without it, execution plans or physical changes can alter output order.

## 6. How Do Heap and Key-Organized Differ?

| Criterion | Heap-organized | Key-organized / clustered / IOT |
| --- | --- | --- |
| Row placement | Placed in pages with free space; no global table order by a key is maintained. | Organized in an ordered structure by the chosen key. |
| Key lookup | Usually goes through an index, then uses a row locator to fetch the row. | Can locate directly inside the data-holding or clustered structure. |
| Range query | May read scattered heap pages after consulting an index. | Can read rows in key order with better locality. |
| Full table scan | Can be efficient by scanning heap pages. | Can scan the clustered structure; cost depends on key and row widths. |
| `INSERT` | No need to maintain global key order. | Must insert into the key-ordered position; can cause page splits. |
| Key `UPDATE` | Usually updates indexes and may create/move tuples. | Can change position in the organizing structure, incurring higher cost. |
| Secondary indexes | Usually point to heap row locators. | Locators usually rely on the organizing key or logical row identifier. |
| Best suited when | Diverse queries, frequent scans, flexible writes, no single dominant lookup key. | Queries centered on primary key or high-locality key ranges. |

Neither option is best for every table. Choose based on **actual access patterns** and how the specific DBMS implements each structure.

## 7. Indexes on a Heap: Path from Key to Row

### 7.1. PostgreSQL Example

PostgreSQL stores regular tables as heaps. Creating a primary key creates a unique B-tree index to enforce uniqueness; **the table itself remains a heap** and does not automatically become physically sorted by the primary key.

Example:

```sql
CREATE TABLE don_hang_heap (
    ma_don BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien NUMERIC(14, 2) NOT NULL
);

CREATE INDEX idx_don_hang_heap_ngay
ON don_hang_heap (ngay_dat);
```

In PostgreSQL:

- The heap holds tuples of `don_hang_heap`.
- The primary key index finds `ma_don` and locates tuples in the heap.
- The date index accelerates filtering by `ngay_dat`.
- Each index is a separate structure updated when relevant data changes.

Diagram:

```mermaid
flowchart TD
    Q["WHERE ma_don = 1003"] --> PK["Primary key B-tree"]
    PK --> TID["TID: block + offset"]
    TID --> H["Heap page"]
    H --> ROW["Order tuple"]
    N["Index ngay_dat"] --> TID2["Matching TIDs"]
    TID2 --> H2["Corresponding heap pages"]
```

### 7.2. Index-Only Scans Do Not Always Skip the Heap Completely

PostgreSQL can use **Index Only Scan** when an index contains all queried columns. However, to verify MVCC tuple visibility, the DBMS still checks the visibility map; if a page is not yet marked all-visible, it may still check the heap.

Thus, “the index holds all columns” is a critical prerequisite, not a guarantee that every execution skips the heap entirely.

### 7.3. Inspecting the Query Plan

You can run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ma_don, ngay_dat, tong_tien
FROM don_hang_heap
WHERE ma_don = 1003;
```

The plan may show `Index Scan`, `Index Only Scan`, or `Seq Scan`, depending on data volume, statistics, caching, selectivity, and estimated costs. `EXPLAIN ANALYZE` executes the query; for read-only queries like this example, it is suitable for testing in non-production environments.

## 8. Clustered Indexes in SQL Server

In SQL Server, a **clustered index** defines how data rows are organized by the clustering key. The leaf level of a clustered index contains the actual data rows; therefore, a regular table can have at most one clustered index.

Illustrative example:

```sql
-- SQL Server
CREATE TABLE dbo.DonHang (
    MaDon BIGINT NOT NULL,
    MaKhach BIGINT NOT NULL,
    NgayDat DATE NOT NULL,
    TongTien DECIMAL(14, 2) NOT NULL,
    CONSTRAINT PK_DonHang
        PRIMARY KEY CLUSTERED (MaDon)
);

CREATE NONCLUSTERED INDEX IX_DonHang_MaKhach_NgayDat
ON dbo.DonHang (MaKhach, NgayDat);
```

Meaning:

- The clustered index on `MaDon` organizes the data rows by that key.
- The nonclustered index on `(MaKhach, NgayDat)` is a separate structure.
- The row locator in a nonclustered index on a clustered table typically carries the clustering key to locate rows in the clustered index.

If a table in SQL Server is a **heap** (no clustered index), nonclustered indexes use an RID to locate rows in the heap.

### 8.1. Why Should the Clustering Key Be Chosen Carefully?

The clustering key can be carried inside nonclustered indexes as the row locator. If the key is overly wide, total secondary index size can grow substantially.

A good clustering key typically has these characteristics:

- Stable, rarely changing.
- Narrow, avoiding carrying unnecessary bytes into secondary indexes.
- Aligned with important query patterns.
- Unique, or explicitly handled by the DBMS if non-unique.

A sequentially increasing key can reduce mid-tree inserts in some workloads, though concentrating inserts at the end of the tree can also create latch/page contention under heavy write concurrency. There is no one-size-fits-all rule.

## 9. Clustered Primary Keys in InnoDB

InnoDB (MySQL's default storage engine) organizes table data using a **clustered index**:

- If a table defines a primary key, the primary key is the clustered index.
- Data rows reside at the leaf level of the clustered index structure.
- Every secondary index stores the secondary key alongside the primary key value to locate rows in the clustered index.

Example:

```sql
-- MySQL / InnoDB
CREATE TABLE don_hang (
    ma_don BIGINT NOT NULL,
    ma_khach BIGINT NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien DECIMAL(14, 2) NOT NULL,
    PRIMARY KEY (ma_don),
    KEY idx_don_hang_khach_ngay (ma_khach, ngay_dat)
) ENGINE = InnoDB;
```

General path:

```mermaid
flowchart TD
    Q["Lookup by ma_khach + ngay_dat"] --> S["Secondary index"]
    S --> K["Row's primary key"]
    K --> C["Clustered primary-key index"]
    C --> R["Data row at leaf"]
```

Unlike heaps with TID/RID locators, InnoDB secondary indexes carry the primary key. Therefore, a long primary key makes **every secondary index larger**.

If no primary key is declared, InnoDB picks a suitable `NOT NULL` unique index as the clustered key; if none exists, the engine generates an internal row ID. Consequently, primary key design directly impacts InnoDB's physical organization and index footprint.

## 10. Index-Organized Tables in Oracle

Oracle supports **Index-Organized Tables (IOT)**. With an IOT, rows are stored inside a B-tree structure by primary key instead of storing full rows in a separate heap and pointing to the heap from an index.

Illustrative syntax example:

```sql
-- Oracle
CREATE TABLE don_hang_iot (
    ma_don NUMBER(12) PRIMARY KEY,
    ma_khach NUMBER(12) NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien NUMBER(14, 2) NOT NULL
)
ORGANIZATION INDEX;
```

IOTs can suit workloads accessing primarily by primary key or key prefix when row data is fairly compact. If rows have many wide columns or applications frequently read non-key columns, the structure may require overflow segments or incur extra access costs.

IOTs are not the only way Oracle organizes tables. Heap-organized tables remain common; evaluate query patterns and row widths.

## 11. PostgreSQL: `CLUSTER` Is Not a Continuously Maintained Clustered Table

This is a frequent point of confusion when comparing DBMSs.

PostgreSQL stores regular tables as heaps. The `CLUSTER` command can **rewrite a table in the order of an index** at the time it runs:

```sql
-- PostgreSQL: assumes the table and index already exist.
CREATE INDEX idx_don_hang_heap_ngay_ma
ON don_hang_heap (ngay_dat, ma_don);

CLUSTER don_hang_heap USING idx_don_hang_heap_ngay_ma;
```

After the operation:

- PostgreSQL reorders rows in the heap according to the specified index.
- This physical ordering is **a one-time operation when `CLUSTER` runs**.
- Subsequent `INSERT` and `UPDATE` operations do not automatically preserve that physical order.
- Reordering again requires re-running `CLUSTER` or using an appropriate rewrite workflow.
- The operation can acquire strong table locks and generate substantial I/O; plan it operationally.

Therefore, PostgreSQL's `CLUSTER` is **not the same** as a continuously maintained clustered index in SQL Server or InnoDB.

## 12. Page Splits, Locality, and Update Costs

### 12.1. Page Splits

In a B-tree/B+ tree, when a leaf page is full and a key must be inserted into that range, the DBMS may have to split the page and distribute keys into a new page. This is a **page split**.

```text
Before insert:

Leaf A: [10 | 20 | 30 | 40]  (full)

Insert key 25:

Leaf A: [10 | 20]
Leaf B: [25 | 30 | 40]
```

This diagram is illustrative only; DBMSs have exact splitting and balancing rules. Page splits can generate extra writes, alter tree links, and affect data locality.

### 12.2. Locality

**Locality** is the likelihood that rows frequently accessed together reside physically close in storage, reducing page reads.

Example:

- A report needs all orders for customer `KH01` in a date range.
- If the storage structure aligns with `(ma_khach, ngay_dat)`, the DBMS can read a contiguous key range.
- If a heap table scatters `KH01`'s rows across many pages, the query may perform many page accesses after index lookup.

However, locality is a potential advantage, not a guarantee. Write patterns, row sizes, updates, and dispersion can change effectiveness.

### 12.3. Fill Factor and Reserved Space

Some DBMSs allow reserving free space on pages to accommodate future updates/inserts. In PostgreSQL, the `fillfactor` storage parameter on tables or indexes controls target page fill on creation/rewrite.

- A lower fill factor can leave room for in-place updates or inserts in certain workloads.
- In exchange, the table/index may span more pages, increasing total size and pages read.
- Optimal values depend on read/write ratio, update patterns, and index design.

Do not lower fill factor simply because you heard “more free space means faster.” Measure before and after on representative workloads.

## 13. How to Choose a Data-Organizing Key

If the DBMS allows selecting a clustering key or index-organized key, consider:

### 13.1. Dominant Query Pattern

Ask:

- Does the system mostly look up by primary key or by another attribute?
- Do queries frequently read a contiguous key range?
- Must many adjacent rows be fetched by customer, time, or business group?
- What is the ratio of single-row lookups to range/batch reads?

The organizing key should serve high-importance, high-frequency queries rather than being picked merely because a column name sounds sensible.

### 13.2. Key Width and Stability

A narrow key helps:

- Reduce index node and page footprint.
- Reduce row locator overhead in secondary indexes on DBMSs using the clustering key as locator.
- Pack more keys per page, potentially reducing tree depth.

A stable key avoids moving rows or updating numerous secondary indexes when the organizing key changes.

### 13.3. Sequentiality and Write Load

Monotonically increasing keys concentrate inserts at the end of the tree, avoiding mid-tree page splits in many workloads. However, under extreme write concurrency, the trailing edge can become a hotspot. Distributed/random keys reduce trailing hotspots but increase random writes and page splits.

Evaluate on real data or simulated data with matching distributions.

### 13.4. Secondary Index Overhead

In InnoDB, secondary indexes carry the primary key. In SQL Server, nonclustered indexes carry the clustering key as locator. Thus, an overly wide clustering key can significantly inflate the footprint of all secondary indexes.

In PostgreSQL heaps, indexes generally point to TIDs rather than carrying the primary key as locator; that trade-off differs. Never apply an InnoDB-specific rule mechanically to PostgreSQL or SQL Server.

## 14. Examples of Choosing Organization by Workload

Consider three table profiles:

| Table | Access Pattern | Direction to Consider |
| --- | --- | --- |
| Very large event log, frequently scanned by time range and continuously written | Heavy writes, time-based reads, few updates to old rows. | Heap with time index or time-ordered organization per DBMS capabilities; consider partitioning for lifecycle management. |
| Account ledger frequently looked up by account ID and reading many nearby transactions by time | Key lookup plus range scan by account/time. | Ordered structure by `(ma_tk, thoi_diem, ma_giao_dich)` can help if supported by DBMS and validated on workload. |
| Small lookup/reference table, often full-scanned and rarely updated | Table scans and joins by ID. | Heap with primary-key index is usually enough; key-organized storage may offer negligible benefit. |

These are analytical directions, not mandatory prescriptions. Partitioning, clustering, indexing, and storage organization solve different problems and can be combined.

## 15. Heap, Clustered Index, and Partitioning Are Not the Same Concept

| Concept | What Problem Does It Solve? | Examples |
| --- | --- | --- |
| **Heap organization** | Places rows in storage areas without maintaining global key ordering. | Heap tables in PostgreSQL or SQL Server. |
| **Clustered/key-organized storage** | Orders rows by key for ordered lookups and range scans. | SQL Server clustered index, InnoDB clustered index, Oracle IOT. |
| **Secondary index** | Provides auxiliary access paths by other attributes. | B-tree on `ma_khach` or `ngay_dat`. |
| **Partitioning** | Divides a logical table into physical parts by partitioning rules. | Monthly or regional partitions. |

A partitioned table can still use a heap or an index-organized structure inside each partition, depending on the DBMS. Partitioning does not automatically sort rows by key, and a clustered index does not replace data lifecycle management.

## 16. Evaluation Process Using Query Plans

Do not decide purely on theory. Follow a process:

1. **Identify workload:** gather critical read/write queries, frequencies, row counts returned, and latency targets.
2. **Clarify granularity and keys:** define what each row represents, which unique keys exist, and which keys are stable.
3. **Measure baseline:** capture query plans, execution times, logical/physical reads, table sizes, and index sizes.
4. **Test candidate structures:** create heap/index or clustered/key-organized options in a test environment using matching datasets and workloads.
5. **Measure both reads and writes:** measure not only `SELECT`, but also `INSERT`, `UPDATE`, `DELETE`, page splits, storage size, and maintenance costs.
6. **Verify correctness:** confirm keys, constraints, result ordering, and data integrity remain intact across reorganization.
7. **Plan deployment:** assess locks, rebuild duration, temporary disk space, backups, and rollback options.

### 16.1. PostgreSQL EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang_heap
WHERE ngay_dat >= DATE '2026-01-01'
  AND ngay_dat < DATE '2026-02-01'
ORDER BY ngay_dat, ma_don;
```

Observe:

- Is `Seq Scan` or `Index Scan` chosen?
- Is there a `Sort` step?
- How many pages are read from cache vs. read into buffers?
- Are estimated row counts close to actual rows?
- Is a composite index aligned with predicates and ordering needed?

A plan using an index is not automatically better; compare timings and buffer counts on representative data sizes.

### 16.2. Measurement Considerations

- Run multiple times to distinguish cold and warm cache reads.
- Keep data, parameters, and environment conditions identical.
- Measure both median latency and high percentiles if the application is tail-latency sensitive.
- Do not benchmark only a single isolated query; concurrent workloads can behave differently.
- Record DBMS version and configuration, as query optimizers evolve across versions.

## 17. Common Pitfalls

**Pitfall 1 — “Heap means the data has no indexes.”**  
No. A heap can have many B-tree or other indexes. Heap describes how rows are stored; indexes describe access paths.

**Pitfall 2 — “Having a PRIMARY KEY means the table is physically sorted by that key.”**  
False for PostgreSQL heaps. In SQL Server, a clustered primary key organizes rows by key; in InnoDB, the primary key is the clustered index. Know your DBMS.

**Pitfall 3 — “A clustered index is just a secondary index like any other B-tree.”**  
False in SQL Server and InnoDB: the leaf level of the clustered structure holds the data rows themselves. Terminology and implementation vary across DBMSs.

**Pitfall 4 — “No need for ORDER BY if the table is clustered.”**  
False. Only `ORDER BY` guarantees SQL result ordering.

**Pitfall 5 — “Key-organized is always faster than heap.”**  
False. Range scans can be better, yet random writes, page splits, wide keys, and full scans can raise costs.

**Pitfall 6 — “The more columns in a clustering key, the better.”**  
False. Wide keys inflate trees and secondary indexes; add columns only when clearly justified by uniqueness or workload needs.

**Pitfall 7 — “PostgreSQL CLUSTER automatically preserves order after every INSERT.”**  
False. `CLUSTER` rewrites the table in index order at runtime; subsequent changes do not preserve that physical order.

**Pitfall 8 — “VACUUM and index rebuild are the same operation.”**  
False. `VACUUM` handles dead tuples and heap space reuse; index rebuilds recreate index structures. They have distinct goals and operational impacts.

**Pitfall 9 — “Partitioning replaces clustering.”**  
False. Partitioning divides a table into parts; how rows are organized inside each part remains a separate decision.

**Pitfall 10 — “An EXPLAIN plan using an index is guaranteed fast.”**  
False. Evaluate pages read, actual row counts, buffers, timings, and overall workload.

## 18. Self-Check Exercises

**Question 1.** What is a heap-organized table? Can it have a primary key and secondary indexes?

*Suggested answer:* A heap stores rows in storage areas without maintaining global table order by a specific key. It can still have a primary key and multiple secondary indexes; for instance, PostgreSQL creates a B-tree for the primary key while the table remains a heap.

**Question 2.** Why can `SELECT * FROM don_hang` not be assumed to return rows in primary key order?

*Suggested answer:* SQL provides no row ordering guarantee without `ORDER BY`. Physical layout or execution plans can change.

**Question 3.** On a PostgreSQL heap, how does a B-tree index usually locate a row?

*Suggested answer:* The index locates the key and returns a TID (tuple address); the DBMS uses the TID to access the heap page and retrieve the row if needed.

**Question 4.** In SQL Server, what does the leaf level of a clustered index contain?

*Suggested answer:* The table's actual data rows; a regular table has at most one clustered index.

**Question 5.** Why can a wide primary key incur high overhead in InnoDB?

*Suggested answer:* Secondary indexes store the primary key as the row locator; a wide key enlarges every secondary index.

**Question 6.** How does an Oracle IOT differ from a heap-organized table?

*Suggested answer:* An IOT stores rows inside a B-tree ordered by primary key instead of storing full rows in a separate heap with indexes pointing to the heap.

**Question 7.** Does PostgreSQL `CLUSTER` automatically maintain physical order across subsequent `INSERT`s?

*Suggested answer:* No. It rewrites the table in index order when executed; subsequent updates do not automatically preserve that ordering.

**Question 8.** Why can key-organized storage suit range queries well?

*Suggested answer:* The ordered structure lets the DBMS find the start of the range and traverse consecutive keys; when rows are stored close together by key, locality improves.

**Question 9.** Name two costs that can arise when inserting into the middle of a B-tree.

*Suggested answer:* Page splits/rebalancing and extra write I/O; this can degrade locality or increase fragmentation.

**Question 10.** Do partitioning and clustered indexes replace each other?

*Suggested answer:* No. Partitioning divides a table into parts; clustered/key-organized storage determines how data is organized by key within the structure.

**Question 11.** If a query needs 90% of a heap table's rows, will it always use an index scan?

*Suggested answer:* No. A sequential/heap scan can be cheaper than traversing an index and reading scattered heap pages; inspect the plan and measure.

**Question 12.** List three factors to consider when choosing a clustering key.

*Suggested answer:* Query/range-scan patterns, key width and stability, secondary index overhead, write distribution, and risk of hotspots/page splits.

## Summary

**Heap-organized storage** places rows across data pages without maintaining global order by a specific key; indexes typically provide search keys and row locators to reach rows. **Key-organized storage** arranges data inside a key-ordered structure, which can improve key lookups and range scans through locality, at the potential cost of insert/update overhead, page splits, and larger secondary indexes.

DBMS implementations differ: PostgreSQL uses heaps with indexes pointing to TIDs, and `CLUSTER` performs a one-time physical reorder; SQL Server has clustered indexes holding rows at the leaf level; InnoDB organizes data around a clustered primary key with secondary indexes carrying the primary key; Oracle offers index-organized tables. Therefore, choose structures based on **the specific DBMS, query patterns, key width, read/write ratios, and benchmark measurements**, and always specify `ORDER BY` whenever your application requires deterministic result ordering.
