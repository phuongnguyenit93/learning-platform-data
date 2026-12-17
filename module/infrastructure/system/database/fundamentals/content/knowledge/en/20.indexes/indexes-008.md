# Data-Organizing Indexes and Secondary Indexes: Differences Across DBMSs

When creating a primary key on a table, many people assume rows are automatically stored in primary key order. That is true in some storage models, yet false across database management systems in general. PostgreSQL stores rows in a heap by default and uses indexes to locate rows; MySQL's InnoDB organizes table data via a clustered index; SQL Server can store rows at the leaf level of a clustered index or keep the table as a heap; Oracle supports both heap-organized tables and index-organized tables (IOTs).

This difference affects how a DBMS locates rows, how secondary indexes point back to data, write overhead, index size, and primary key selection. An index is not merely a structure to speed up searches; in some DBMSs, the primary index is itself where data rows live.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module. Covering foundations in database management systems, relational and non-relational models, table structures, keys, constraints, normalization, SQL, transactions, concurrency, indexing, and data repositories, this lesson focuses on the relationship between table data organization and secondary indexes in each DBMS. Examples use PostgreSQL, MySQL InnoDB, Microsoft SQL Server, and Oracle Database; exact syntax and capabilities depend on version.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish heap-organized tables, clustered indexes, and index-organized tables.
2. Explain how secondary indexes store search keys and row locators.
3. Compare how PostgreSQL, MySQL InnoDB, SQL Server, and Oracle organize table data.
4. Distinguish primary keys from clustered indexes; understand why the two concepts are not synonymous in every DBMS.
5. Explain how a query traverses from a secondary index to the data row.
6. Understand covering indexes, `INCLUDE` columns, and index-only access.
7. Evaluate the impact of primary keys on size, fan-out, and maintenance cost of secondary indexes.
8. Choose keys and indexes based on query patterns, sort order, and read/write workloads.
9. Identify false assumptions when migrating schemas across DBMSs.
10. Read execution plans and design experiments to verify index effectiveness.

## 2. Foundational Terminology

### 2.1. Table organization

**Table organization** describes how a DBMS lays out a table's rows inside pages/blocks and how row locations are identified. Common organizations include:

- **Heap-organized:** rows are stored in a separate data area with no guaranteed physical order by any key. Indexes typically store search keys alongside addresses/row locators to find rows.
- **Clustered-index organized:** data rows are stored at the leaf level of a B-tree structure ordered by a clustered key. This key governs the logical ordering of the storage structure.
- **Index-organized table (IOT):** entire rows are stored inside a B-tree structure ordered by the primary key; this is specific Oracle terminology.

"Clustered" describes data organization; it does not mean every query runs faster or that all rows are read sequentially from disk in every scenario.

### 2.2. Data-organizing indexes and secondary indexes

In this lesson:

- **Data-organizing index:** an index structure that simultaneously holds the data rows or serves as the primary storage structure for accessing them.
- **Secondary index:** an additional index structure on one or more other columns, used to locate row subsets via an access path different from the primary storage structure.

The term "primary index" can carry different meanings across textbooks and DBMS products. Never automatically equate it with a `PRIMARY KEY` constraint. This lesson uses functional descriptive terms to avoid ambiguity.

### 2.3. A primary key is not always a clustered key

`PRIMARY KEY` is an integrity constraint: values must be unique and non-`NULL`. A clustered index is a storage-organization option in DBMSs that support it. A table may:

- Have a `PRIMARY KEY` organized as clustered.
- Have a `PRIMARY KEY` that is nonclustered, while a different index is clustered.
- Have a `PRIMARY KEY` yet still be a heap-organized table.
- Be an IOT, where the primary key drives the storage structure.

Therefore, when designing schemas across multiple DBMSs, verify each engine's semantics rather than inferring from constraint names.

### 2.4. Row locator

A row locator is the reference allowing an index to pinpoint a data row:

- PostgreSQL normally uses a tuple identifier (TID/`ctid`) to locate a tuple in the heap.
- SQL Server heaps use an RID; clustered tables use the clustered key as the row locator in nonclustered indexes.
- InnoDB stores the primary key value inside secondary index leaf entries to look up rows in the clustered index.
- Oracle heap tables use `ROWID`; IOTs use a logical rowid for secondary indexes.

Different row locators are one reason secondary indexes differ in size and cost across DBMSs.

### 2.5. Secondary indexes are not necessarily always B-trees

In this lesson, examples primarily use B-trees because they are common for equality lookups, range scans, and `ORDER BY`. A DBMS may also provide hash, bitmap, inverted, or spatial indexes with different storage and locating mechanisms. The term secondary index describes the role of an auxiliary access path, not an assertion that its physical structure is always a B-tree.

## 3. Two Fundamental Models

### 3.1. Heap table with secondary indexes

In the heap model, the table and indexes are separate structures:

1. Rows are stored in heap pages.
2. B-tree indexes store keys and row locators.
3. A query looks up keys in the index.
4. The DBMS uses the row locator to fetch rows from the heap.

Access flow illustration:

~~~mermaid
flowchart LR
    Q["SELECT ... WHERE email = ?"] --> I["Secondary B-tree"]
    I --> K["Key + row locator"]
    K --> H["Heap page"]
    H --> R["Data row"]
~~~

The advantage is that the table does not need to maintain physical order by a single key; many independent indexes can be created. The drawback is that index queries usually require an extra heap-reading step, which can incur random I/O when matching rows are scattered.

### 3.2. Table organized by a B-tree

In a clustered-index table or IOT:

1. The primary B-tree structure holds data rows at the leaf level.
2. The organizing key guides search paths to rows.
3. Secondary indexes store secondary keys and a locator to find rows in the primary structure.

~~~mermaid
flowchart LR
    Q["SELECT ... WHERE email = ?"] --> S["Secondary B-tree"]
    S --> L["Secondary key + primary/clustered locator"]
    L --> P["Primary / clustered B-tree"]
    P --> R["Data row at leaf"]
~~~

This model can reduce lookup steps when querying by primary key and make range scans along the clustered key efficient. However, every secondary index must carry enough information to locate rows; a wide organizing key inflates every secondary index.

### 3.3. High-level comparison

| Property | Heap + secondary indexes | Clustered / IOT |
|---|---|---|
| Data rows | Live in separate heap/table segment | Live at leaf level of primary index structure |
| Organizing key | No mandatory physical key order | Has one primary organizing key |
| Secondary index lookup | Find row locator then read heap | Find locator then look up primary structure |
| Range scan by organizing key | Depends on physical clustering and index | Often advantageous due to key-ordered leaves |
| Secondary index overhead | Depends on heap/table locator | Depends on locator to clustered/IOT key |
| Updating organizing key | Does not necessarily move row by key | May require moving row in primary structure |
| Key limitation | May require extra heap lookups | Organizing key impacts all secondary indexes |

Neither model wins in every workload. Consider table size, data distribution, selectivity, query patterns, update rate, and cache capacity.

## 4. How DBMSs Organize Tables

### 4.1. PostgreSQL: heap tables and index TIDs

PostgreSQL uses heap tables by default. When creating a `PRIMARY KEY`, PostgreSQL creates a unique B-tree index to enforce uniqueness and aid lookups, yet rows remain in the heap; `PRIMARY KEY` does not turn the table into a clustered table.

Example:

~~~sql
CREATE TABLE public.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX ix_orders_customer_date
ON public.orders (customer_id, ordered_at DESC);
~~~

The index on `(customer_id, ordered_at)` stores keys and TIDs pointing to tuples in the heap. When a query needs columns absent from the index, PostgreSQL may have to read the heap to fetch data.

**Index-only scan** is a separate optimization: if the index holds all queried columns, PostgreSQL can return data from the index without heap fetches for pages confirmed all-visible by the visibility map. This is not an index-organized table; rows still belong to the heap. TID/`ctid` is an internal locator, not a stable application key.

Additional columns can be stored in index leaves via `INCLUDE`:

~~~sql
CREATE INDEX ix_orders_customer_date_cover
ON public.orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

`customer_id` and `ordered_at` are key columns used for sorting/range lookups; `status` and `total_amount` are payload columns helping the index cover queries. `INCLUDE` does not make them part of the sort key.

### 4.2. PostgreSQL CLUSTER is not a continuously maintained clustered index

PostgreSQL has a `CLUSTER` command that rewrites the heap in the order of an index:

~~~sql
CLUSTER public.orders USING ix_orders_customer_date;
~~~

This command physically reorders rows according to the index at execution time. Subsequent `INSERT`/`UPDATE` operations do not automatically preserve that order; `CLUSTER` must be re-run to reorganize again. `CLUSTER` can consume heavy I/O, time, and table locks during execution.

Therefore, never interpret PostgreSQL as having SQL Server-style clustered indexes just because `CLUSTER` exists. It is a one-time heap reorganization along an index, not an index continuously maintaining data rows inside leaf pages like SQL Server's clustered index.

### 4.3. MySQL InnoDB: clustered index stores the rows

In InnoDB, table data is organized by a clustered index:

1. If a `PRIMARY KEY` is declared, the primary key is the clustered index.
2. If there is no `PRIMARY KEY`, InnoDB selects an eligible `UNIQUE` index whose columns are all `NOT NULL` as the clustered index.
3. If neither exists, InnoDB creates a hidden clustered index with an internal row ID.

Example:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME(6) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_orders_customer_date (customer_id, ordered_at)
) ENGINE = InnoDB;
~~~

`orders` rows live in the leaf pages of the clustered index ordered by `order_id`. Secondary index `ix_orders_customer_date` stores the secondary key columns and the primary key value to look up the row in the clustered index.

This has a major consequence: **the primary key is carried inside every secondary index**. A long primary key makes every secondary index larger, reduces entries per page, and increases I/O and cache footprint. Thus InnoDB commonly benefits from short, stable, rarely modified primary keys.

When there is no explicit primary key and no qualifying `UNIQUE NOT NULL` index, InnoDB creates a hidden clustered index (commonly referred to as `GEN_CLUST_INDEX`) based on a 6-byte internal row ID. Applications cannot use this hidden row ID as a stable business key. Always declare an intentional primary key.

### 4.4. SQL Server: clustered and nonclustered indexes

SQL Server allows selecting one clustered index per table. The leaf level of the clustered index contains data rows; upper levels direct searches by the clustered key.

Example creating a clustered primary key:

~~~sql
CREATE TABLE dbo.Orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME2 NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT PK_Orders
        PRIMARY KEY CLUSTERED (order_id)
);

CREATE NONCLUSTERED INDEX IX_Orders_CustomerDate
ON dbo.Orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

Nonclustered indexes store key columns and a row locator. For tables with a clustered index, the locator is typically the clustered key; for heaps, the locator is an RID. If the clustered key is wide, locator storage overhead across nonclustered indexes increases.

SQL Server also lets `PRIMARY KEY` be `NONCLUSTERED` while another index is clustered:

~~~sql
CREATE TABLE dbo.EventLog (
    event_id BIGINT NOT NULL,
    occurred_at DATETIME2 NOT NULL,
    tenant_id BIGINT NOT NULL,
    payload VARCHAR(200) NOT NULL,
    CONSTRAINT PK_EventLog
        PRIMARY KEY NONCLUSTERED (event_id)
);

CREATE UNIQUE CLUSTERED INDEX CX_EventLog_TenantTime
ON dbo.EventLog (tenant_id, occurred_at, event_id);
~~~

In this example, `event_id` remains the primary key enforcing uniqueness; the clustered key `(tenant_id, occurred_at, event_id)` governs row organization at the leaf level. Evaluate column order and uniqueness of the clustered key against workload.

If a table has no clustered index, SQL Server stores it as a heap. The table can have multiple nonclustered indexes pointing to rows via RIDs.

### 4.5. Oracle: heap-organized tables and index-organized tables

Oracle Database creates heap-organized tables by default: rows live in a table segment, while B-tree indexes store keys and `ROWID`s to access rows.

Oracle also supports **Index-Organized Tables (IOTs)**. In an IOT, data rows are stored inside a B-tree ordered by primary key rather than in a separate heap segment:

~~~sql
CREATE TABLE orders_iot (
    order_id NUMBER NOT NULL,
    customer_id NUMBER NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR2(20) NOT NULL,
    total_amount NUMBER(12, 2) NOT NULL,
    CONSTRAINT pk_orders_iot PRIMARY KEY (order_id)
)
ORGANIZATION INDEX;
~~~

Queries by `order_id` search directly inside the B-tree holding the rows. Non-primary-key columns are still stored within the IOT structure, either in leaf blocks or an overflow segment depending on layout and configuration.

IOTs suit workloads accessing rows primarily by primary key or primary key ranges. For a secondary index on `customer_id`, Oracle uses a logical rowid to locate rows in the IOT; this locator is based on the primary key rather than a standard physical `ROWID`. When primary keys are long or change, secondary indexes can incur extra overhead.

Creating a secondary index:

~~~sql
CREATE INDEX ix_orders_iot_customer
ON orders_iot (customer_id, ordered_at);
~~~

An IOT does not mean every query is satisfied solely from the primary key index. Queries via secondary keys may still need to probe the IOT structure for missing columns.

### 4.6. Summary comparison across DBMSs

| DBMS | Default / typical organization | Where do data rows live? | Locator in secondary index |
|---|---|---|---|
| PostgreSQL | Heap table | Heap pages | TID pointing to heap tuple |
| MySQL InnoDB | Clustered index | Leaf pages of primary/clustered B-tree | Primary key |
| SQL Server | Heap or clustered table by design | Heap pages or leaf of clustered index | RID if heap; clustered key if clustered |
| Oracle | Heap table; IOT optional | Table segment or leaf of IOT | `ROWID` for heap; logical rowid for IOT |

These descriptions apply to the named storage engines/table types. DBMSs may offer extra engines, table access methods, or specialized features; check your exact version and configuration.

## 5. How Do Secondary Indexes Work?

### 5.1. Finding rows by a secondary column

Suppose an application needs to look up orders by `customer_id`. With only a structure organized by `order_id`, the DBMS might have to scan the table. A secondary index creates an access path by `customer_id`:

~~~sql
CREATE INDEX ix_orders_customer
ON orders (customer_id);

SELECT order_id, status, total_amount
FROM orders
WHERE customer_id = 42;
~~~

The DBMS locates `customer_id = 42` in the secondary index, obtains corresponding locators, and fetches rows from the heap or primary structure. An index lookup can return multiple locators if multiple rows share the same `customer_id`.

### 5.2. Why do secondary indexes need row locators?

A secondary index is sorted only by its own key columns. It needs to know where the full source row resides to fetch other columns:

- Heap model: locator is physical/logical tuple location in the heap.
- Clustered model: locator is clustered key or logical row identifier.
- IOT: locator enables finding the row via the primary organizing key.

The locator is stored repeatedly inside every secondary index entry. If the locator is wide, indexes grow larger and cache holds fewer entries.

### 5.3. Secondary index lookups can take two steps

For heap or clustered tables with secondary indexes, the access path is typically:

1. Locate key in secondary B-tree.
2. Retrieve locator.
3. Fetch row from heap or primary/clustered B-tree.

If a query needs many scattered rows, step 3 can trigger many random page reads. If a query needs few rows or the index covers all required columns, cost can be much lower.

### 5.4. Covering index

A covering index is an index containing enough information to satisfy a query without reading the underlying table/heap for matching rows. This concept exists across DBMSs, though mechanisms and syntax differ.

SQL Server example:

~~~sql
CREATE NONCLUSTERED INDEX IX_Orders_Customer
ON dbo.Orders (customer_id)
INCLUDE (status, total_amount);
~~~

PostgreSQL example:

~~~sql
CREATE INDEX ix_orders_customer_cover
ON public.orders (customer_id)
INCLUDE (status, total_amount);
~~~

In PostgreSQL, index-only scans still check the visibility map; if a page is not all-visible, the DBMS may need heap fetches to verify tuple visibility. Thus "covering index" does not guarantee every execution avoids reading the heap.

In InnoDB, secondary index leaves hold the primary key; if a query only needs columns available inside the secondary index entry, the engine can avoid extra clustered index lookups. However, there is no `INCLUDE` syntax identical to PostgreSQL/SQL Server with the same semantics.

### 5.5. Covering index is not an IOT

The two concepts solve different problems:

- A covering index stores extra columns needed so a set of queries can be served from that index.
- IOT/clustered organization uses the primary index structure itself to store the table's data rows.

A heap table can have many covering indexes while remaining a heap. An IOT can still need secondary indexes and access the primary structure to fetch columns absent from the secondary index.

### 5.6. Composite indexes and column order

Multi-column indexes are sorted in the order of their key columns:

~~~sql
CREATE INDEX ix_orders_customer_date
ON orders (customer_id, ordered_at DESC);
~~~

This index fits:

~~~sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
~~~

Column order matters. An index starting with `customer_id` can serve queries filtering `customer_id`; it is generally not comparably effective for queries filtering only `ordered_at` without constraining the leading column, depending on the optimizer and any skip-scan capabilities of the DBMS.

Avoid creating every column permutation. Every index adds write overhead, storage size, and maintenance work.

## 6. Designing Organizing Keys and Primary Keys

### 6.1. Organizing keys should be stable

In DBMSs using clustered keys or IOTs, the organizing key affects row lookups and locators in secondary indexes. A good key is typically:

- Stable throughout the row's lifetime.
- Compact to minimize secondary index size.
- Governed by clear uniqueness rules.
- Aligned with critical query patterns.
- Unchanged when business attributes change.

Avoid picking a long, frequently modified, or sensitive attribute as a clustered key merely because it looks human-readable.

### 6.2. Sequential keys vs. random keys

Sequential keys such as identities usually concentrate inserts near the right edge of a B-tree, providing good locality in many workloads. However, under very high concurrent write loads, the trailing edge can become a hotspot depending on DBMS and configuration.

Random UUIDs scatter inserts across many index regions, which can increase page splits, fragmentation, and cache misses. Time-ordered UUIDs or alternative distribution strategies can mitigate some issues, though semantics and support depend on the DBMS.

This is not an absolute rule: sequential keys can create hotspots, while UUIDs may be required for distributed ID generation. Benchmark against real workloads.

### 6.3. Width of primary/clustered keys

Suppose a table has 6 secondary indexes:

- If the primary key is 8 bytes wide, locators in every secondary entry are relatively compact.
- If the primary key spans multiple columns totaling 40 bytes, every secondary index must store far more locating data.

Exact differences depend on alignment, page format, compression, and engine metadata, yet the trend is that wider locators increase storage and I/O. In a B-tree, fan-out is the number of entries or pointers an internal page can hold; wider keys/locators reduce fan-out, potentially increasing page count and tree height once data grows large enough.

Therefore:

- Use a short, stable surrogate key when appropriate.
- Add separate `UNIQUE` constraints for business natural keys needing enforcement.
- Avoid putting long descriptive columns into composite primary keys unnecessarily.
- Weigh the number of secondary indexes before choosing an organizing key.

### 6.4. Changing a clustered key can be expensive

If a clustered key changes, the row may need to be relocated within the primary structure; secondary indexes referencing the row via clustered key may also need locator updates. In InnoDB, changing a primary key can trigger reorganizing the clustered record and secondary indexes. In SQL Server, changing a clustered key can also impact nonclustered indexes.

Hence, organizing keys should remain stable. If a business attribute changes often, keep it as a secondary index or `UNIQUE` key if needed, rather than making it the organizing key just to optimize one query.

### 6.5. Key order affects range scans

If queries regularly retrieve a customer's orders over time, a clustered key or index `(customer_id, ordered_at)` can allow reading a more contiguous range. Yet if queries mainly look up a single order by `order_id`, organizing by `order_id` may fit better.

Choose for the overall workload rather than optimizing one isolated query at the expense of other queries and write cost.

## 7. Impact on Queries and Performance

### 7.1. Point lookup

Point lookup finds one row by key value:

~~~sql
SELECT *
FROM orders
WHERE order_id = 10001;
~~~

If `order_id` is the clustered key or IOT primary key, the DBMS looks it up directly in the row-storing structure. With a heap, the primary key index locates the TID and reads the heap tuple. Both can be very fast when index and data reside in cache.

### 7.2. Range scan

~~~sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 42
  AND ordered_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND ordered_at < TIMESTAMP '2026-02-01 00:00:00'
ORDER BY ordered_at;
~~~

Composite index `(customer_id, ordered_at)` supports range searches by customer and time. If data is clustered along the same key, reading rows in the range can have better locality. In a heap, physical tuple order may not match index order.

### 7.3. ORDER BY still must be explicitly requested

Physical order or index leaf order does not replace SQL's result-ordering contract. If an application needs results sorted by time, write `ORDER BY`. Never rely on a test run coincidentally returning rows in key order.

~~~sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC;
~~~

Adding a tie-breaker like `order_id` ensures deterministic ordering when multiple rows share the same `ordered_at`.

### 7.4. Index selectivity and the optimizer

An index is not always the best choice. The optimizer weighs:

- Matching row count (selectivity).
- Pages to read from index and table.
- Whether data is in buffer/cache.
- Random I/O cost vs. sequential scan.
- Statistics and cardinality estimates.
- Columns the query needs to return.

If a query returns most of the table, a sequential/table scan may be cheaper than traversing an index and fetching scattered rows. Index scan is not an end in itself; the goal is a plan with low total cost and suitable latency.

### 7.5. Index-only and covering access

If a query needs only columns present in an index, the DBMS can avoid extra table reads:

~~~sql
SELECT customer_id, ordered_at, status
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
~~~

An index `(customer_id, ordered_at DESC) INCLUDE (status)` can cover that query in PostgreSQL or SQL Server with appropriate syntax. In PostgreSQL, the visibility map determines whether heap fetches are needed; in SQL Server, nonclustered indexes can return included columns directly; InnoDB can read values present in secondary index entries, though without an `INCLUDE` mechanism.

### 7.6. Write amplification

Every `INSERT`/`DELETE` and many `UPDATE`s must maintain affected indexes:

- Insert row into primary organizing structure.
- Insert entries into secondary indexes.
- Update locators if organizing key changes.
- Trigger page splits or additional page writes when structures fill.
- Increase WAL/redo/transaction log and backup volumes.

Adding more indexes can speed up certain `SELECT`s while slowing down `INSERT`/`UPDATE`/`DELETE`, increasing storage and maintenance time. Create only indexes with clear access patterns and measurable value.

### 7.7. Reading execution plans across DBMSs

Operator names differ, yet can point to the same type of access path:

| DBMS | Operator / indicator | What to inspect |
|---|---|---|
| PostgreSQL | `Index Scan` | Reads index then fetches heap tuple via TID |
| PostgreSQL | `Index Only Scan` | Reads index; check `Heap Fetches` to see if heap verification occurred |
| PostgreSQL | `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects TIDs first, then reads heap pages via bitmap |
| MySQL InnoDB | `range`/`ref`/`eq_ref` in `EXPLAIN` | Check `key`, `rows`, `filtered`, and `Extra`; `Using index` may indicate covering access |
| SQL Server | `Index Seek` + `Key Lookup` | Seeks nonclustered index then probes clustered index for missing columns |
| SQL Server | `RID Lookup` | Nonclustered index on heap uses RID to fetch row |
| Oracle | `INDEX RANGE SCAN` + `TABLE ACCESS BY INDEX ROWID` | Finds rowid in index then reads table block |

A lookup operator is not automatically bad. If returning only a few rows, lookups are cheap. If returning millions of rows requiring scattered lookups, a table scan or different index may be better. Always compare actual rows, logical/physical reads, and elapsed time under identical data, cache, and parameters.

## 8. When to Choose Each Model

### 8.1. Heap + secondary indexes

Fits when:

- The table has diverse access patterns.
- You do not want an organizing key impacting every secondary index.
- Workloads have high write/update rates and varied queries.
- The DBMS uses heaps by default and the system is tuned for that model.

Pay attention to heap locality, dead tuples, vacuum/maintenance, and heap fetch costs.

### 8.2. Clustered index

Fits when:

- There is one dominant access pattern by key/range.
- You want leaf-level data ordered by that key.
- The key is stable and compact.
- Secondary indexes are not excessive and locators are not too wide.

SQL Server allows at most one clustered index per table because a single clustered structure determines row storage placement. Other access paths use nonclustered indexes.

### 8.3. Index-organized table

Oracle IOTs can fit when:

- Access is predominantly by primary key.
- The table has a natural, stable primary key.
- Range scans along the primary key are needed.
- Row data is not too wide, or appropriate overflow segments can be used.

If many queries filter by diverse secondary keys, evaluate logical rowid and secondary index costs. IOTs are not automatically superior to heap tables.

### 8.4. Selection matrix

| Question | Heap | Clustered index | IOT |
|---|---|---|---|
| Must rows be stored inside a primary key B-tree? | No | Yes | Yes |
| Multiple independent access paths? | Flexible | Uses extra nonclustered indexes | Uses secondary indexes |
| Short and stable primary key? | Helpful, though not tied to heap locator | Very beneficial when used as clustered key | Important |
| Range queries on organizing key? | Depends on index and locality | Advantageous | Advantageous |
| Many queries on secondary keys? | Can build independent indexes | Weigh locator/lookup cost | Weigh logical rowid cost |
| Applicability | PostgreSQL heap, Oracle heap, SQL Server heap | SQL Server; InnoDB uses clustered index | Oracle IOT |

Column headers represent conceptual models; not every DBMS allows users to manually choose every organization style.

## 9. Common Misconceptions

| Misconception | Reality |
|---|---|
| `PRIMARY KEY` is always a clustered index | PostgreSQL heaps keep rows in the heap; SQL Server allows nonclustered PKs; Oracle supports heap or IOT. |
| Secondary indexes in all DBMSs point via `ROWID` | Locators can be TID, RID, clustered key, or logical rowid. |
| PostgreSQL `CLUSTER` preserves order after every `INSERT` | `CLUSTER` rewrites the heap once at run time and does not continuously maintain order. |
| Having a covering index means the table is an IOT | A covering index merely includes needed query columns; rows may still live in a heap. |
| Clustered indexes make every query faster | They optimize specific access paths while creating trade-offs for writes, other ranges, and secondary indexes. |
| UUIDs are always bad for primary keys | Weigh UUID variant, locality, distributed workloads, and DBMS; no absolute rule exists. |
| More indexes are always better | Every index increases write overhead, storage, and maintenance. |
| `ORDER BY` is unnecessary because the table is clustered | SQL guarantees result order only when `ORDER BY` is specified. |
| Secondary indexes store only declared columns | Some engines append locators, e.g., InnoDB stores PK and SQL Server stores clustered key/RID. |
| Changing a primary/clustered key is cheap | It can move rows and require updating multiple secondary indexes. |

## 10. Design and Verification Workflow

1. List important queries: point lookups, range scans, joins, sorts, and aggregates.
2. Determine read/write frequencies, returned row counts, and concurrency levels.
3. Identify exact DBMS, storage engine, version, and actual table organization.
4. Choose a stable primary key; if the DBMS uses clustered keys, assess width and locality.
5. Design secondary indexes for predicates, join keys, and `ORDER BY`.
6. Consider covering columns for frequent queries; avoid overly wide payloads.
7. Generate test data with production-like scale and distribution.
8. Run `EXPLAIN`/actual execution plans to inspect access paths.
9. Measure latency, logical/physical reads, write throughput, storage, and index maintenance.
10. Test `INSERT`/`UPDATE`/`DELETE` and key updates to observe index maintenance costs.
11. Re-check plans after statistics are updated.
12. Document reasons for keeping or removing each index.

## 11. Comparative Lab

### 11.1. PostgreSQL heap and secondary index

~~~sql
CREATE TABLE public.lab_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX lab_orders_customer_date
ON public.lab_orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);

EXPLAIN
SELECT customer_id, ordered_at, status, total_amount
FROM public.lab_orders
WHERE customer_id = 10
ORDER BY ordered_at DESC;
~~~

Observe whether the optimizer picks `Index Scan`, `Index Only Scan`, or `Seq Scan`. Small or empty tables usually make `Seq Scan` cheaper. When checking heap fetch counts, use `EXPLAIN (ANALYZE, BUFFERS)` after loading enough test data.

### 11.2. MySQL InnoDB

~~~sql
CREATE TABLE lab_orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME(6) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_lab_orders_customer_date (customer_id, ordered_at)
) ENGINE = InnoDB;

EXPLAIN
SELECT order_id, ordered_at, status
FROM lab_orders
WHERE customer_id = 10
ORDER BY ordered_at;
~~~

Inspect secondary indexes and recognize that the primary key is stored in secondary leaf entries. Compare index sizes when changing the primary key from `BIGINT` to a wider composite key in a test environment.

### 11.3. SQL Server

~~~sql
CREATE TABLE dbo.LabOrders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME2 NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT PK_LabOrders
        PRIMARY KEY CLUSTERED (order_id)
);

CREATE NONCLUSTERED INDEX IX_LabOrders_CustomerDate
ON dbo.LabOrders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

Enable Actual Execution Plan in your management tool and observe clustered index seek/scan, nonclustered index seek, and key lookups (if any). Try replacing the clustered key with a wider key in a test copy to observe the impact on nonclustered indexes.

### 11.4. Oracle IOT

~~~sql
CREATE TABLE lab_orders_iot (
    order_id NUMBER NOT NULL,
    customer_id NUMBER NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR2(20) NOT NULL,
    total_amount NUMBER(12, 2) NOT NULL,
    CONSTRAINT pk_lab_orders_iot PRIMARY KEY (order_id)
)
ORGANIZATION INDEX;

CREATE INDEX ix_lab_orders_iot_customer
ON lab_orders_iot (customer_id, ordered_at);
~~~

Inspect execution plans for queries by primary key and by `customer_id`. Queries by secondary key may require scanning the secondary index and probing the IOT via logical rowid.

## 12. Implementation Details to Watch

### 12.1. Do not use internal row locators as business keys

Locators such as PostgreSQL `ctid`, SQL Server `RID`, or Oracle `ROWID` serve internal DBMS row lookup. They are not stable business identifiers for applications to persist long-term.

For example, in PostgreSQL, `ctid` can change when `UPDATE` creates a new tuple version or maintenance operations rewrite the table. Never send `ctid` to clients as an order ID, and never use it instead of a primary key.

### 12.2. Non-unique clustered keys in SQL Server

SQL Server permits non-unique clustered indexes. When non-unique, the engine needs to distinguish rows sharing the same clustered key and may append an internal value called a `uniqueifier`. Thus, non-unique clustered keys can add overhead inside both the clustered index and nonclustered indexes.

If appropriate for the domain, unique and stable clustered keys are usually more predictable. Still, do not add extra columns solely to force uniqueness without considering key size and query patterns.

### 12.3. InnoDB and hidden primary keys

When an InnoDB table lacks a `PRIMARY KEY` and lacks an eligible `UNIQUE` index on all-`NOT NULL` columns, InnoDB creates a hidden clustered index based on an internal row ID. Applications cannot query or reference the hidden row ID as a normal key.

Always declare an explicit primary key. Without one, diagnostics, table relationships, and secondary index sizing are harder to control.

### 12.4. Oracle IOT and overflow

An IOT stores rows in a B-tree ordered by primary key. If rows are wide, keeping all columns in leaf blocks reduces entries per block and increases tree height/read costs. Oracle provides an `OVERFLOW` mechanism to split part of the columns away from the main index block.

Overflow is a trade-off: primary-key lookups might require extra reads to fetch overflow columns. Configure only after measuring row width, column access frequency, and execution plans.

### 12.5. Indexes do not guarantee perfect locality

Even when a table uses clustered organization, page splits, out-of-order inserts, updates, and deletes can complicate physical placement over time. Heap tables can also exhibit strong locality when data is appended sequentially in a stable workload.

Clustering is a structural and statistical property, not a promise that related rows always sit physically adjacent on storage. Measure page reads, fragmentation/clustering statistics, and latency across workloads.

### 12.6. Watch version and engine differences

Before applying examples, verify:

- Whether MySQL uses InnoDB or another storage engine.
- Whether PostgreSQL version supports `INCLUDE` (PostgreSQL 11 and above).
- SQL Server edition/version and applicable index limits.
- Oracle Database version and supported IOT/overflow features.
- Collations, data types, compression, and page sizes in the target environment.

Never copy DDL verbatim across DBMSs and assume identical physical storage layout.

## 13. Practice Exercises and Discussion

### Exercise 1. Classify table organization

Identify the model for each description:

1. Rows reside in heap pages; index entries contain TIDs.
2. Rows reside at B-tree leaf level; nonclustered indexes use the clustered key as locator.
3. Rows are stored in a B-tree by primary key; secondary indexes use logical rowids.

**Hint:** PostgreSQL heap; SQL Server clustered table; Oracle IOT.

### Exercise 2. Compare primary keys

Consider two designs for an `orders` table:

- Option A: `BIGINT` identity as primary key.
- Option B: composite key comprising `tenant_id`, `order_no`, `created_at`.

List impacts on:

- Primary/clustered index size.
- Secondary index sizes.
- Stability when business attributes change.
- How child tables reference orders.

There is no single right answer for all systems; state assumptions and workload.

### Exercise 3. Choose an index for a query

The application frequently runs:

~~~sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 25
  AND ordered_at >= TIMESTAMP '2026-01-01 00:00:00'
ORDER BY ordered_at DESC;
~~~

Propose a composite index. Explain key column order and whether `status` should go into `INCLUDE`/payload.

**Hint:** Start with `customer_id`, followed by `ordered_at DESC`; `status` can be payload if the query runs frequently enough and covering gains outweigh storage/write overhead.

### Exercise 4. Why is PostgreSQL still a heap?

Create a PostgreSQL table with a `PRIMARY KEY` and a secondary index. Use system catalogs/`EXPLAIN` to explain why the primary key index does not hold full rows.

**Hint:** Heap relations store tuples; B-tree indexes store keys and TIDs. Index-only scan is a separate optimization depending on the visibility map.

### Exercise 5. Compare locators

Fill in the locator used in secondary indexes:

| DBMS / table type | Locator |
|---|---|
| PostgreSQL heap | ? |
| SQL Server heap | ? |
| SQL Server clustered | ? |
| InnoDB | ? |
| Oracle heap | ? |
| Oracle IOT | ? |

**Answer:** TID; RID; clustered key; primary key; `ROWID`; logical rowid.

### Exercise 6. Test the impact of wide keys

In a test environment, create two equivalent tables: one with a `BIGINT` primary key, and one with a wide composite key. Add identical secondary indexes, load identical data volumes, and compare:

- Index size.
- Page/leaf page count.
- Buffer/cache footprint.
- Lookup duration.
- Insert/update duration.

Record DBMS, version, page size, data, and configuration so results are reproducible.

### Exercise 7. Covering index or IOT?

A dashboard query reads only `customer_id`, `ordered_at`, and `status`. The PostgreSQL table is currently a heap. Do you need to switch to an IOT?

**Hint:** PostgreSQL does not have Oracle-style IOTs by default. First evaluate a composite covering index with `INCLUDE` and index-only scan; measure heap fetches, visibility map state, and write overhead.

### Exercise 8. Changing a clustered key

A SQL Server table uses `email` as its clustered key. Users can change their emails. Analyze the impact of updating `email` on the row and nonclustered indexes.

**Hint:** Changing a clustered key can relocate the row and require updating locators across nonclustered indexes to reflect the new clustered key. Consider a stable surrogate key as the clustered key while keeping `email` `UNIQUE` if needed.

### Exercise 9. Range scan and ORDER BY

An InnoDB table has `PRIMARY KEY(order_id)` and secondary index `(customer_id, ordered_at)`. Why can a query filtering by `customer_id` and `ordered_at` use the secondary index yet still have to read the clustered index to fetch payload?

**Hint:** Secondary leaves contain `customer_id`, `ordered_at`, and the primary key; columns like `status`/`total_amount` are absent from the entry and require probing the clustered index, unless the query is covered by available columns.

### Exercise 10. Design without a primary key

What happens if an InnoDB table is created without a `PRIMARY KEY` and without a qualifying `UNIQUE NOT NULL` index?

**Answer:** InnoDB creates a hidden clustered index using an internal row ID. Declare an explicit primary key so applications and related tables have a stable identifier.

### Exercise 11. PostgreSQL CLUSTER

After running `CLUSTER` on a table, are new `INSERT`s always placed in index order?

**Answer:** No. `CLUSTER` rewrites the heap in index order at the time it runs; subsequent writes do not automatically preserve that order.

### Exercise 12. Reading an execution plan

The optimizer picks a sequential scan even though the table has an index on the filter column. Is this necessarily a bug?

**Answer:** No. If the query returns most of the table or the table is small, a sequential scan can be cheaper than many index lookups and heap fetches. Check cardinality estimates, statistics, and actual I/O.

## 14. Key Takeaways

1. `PRIMARY KEY` is an integrity constraint; clustered index/IOT is a storage organization. They coincide only in certain DBMSs.
2. PostgreSQL stores rows in a heap by default; a primary key creates a unique index without converting the table into a clustered table.
3. InnoDB stores rows inside the clustered index; secondary index entries carry the primary key to locate rows.
4. SQL Server can store tables as heaps or clustered tables; nonclustered indexes use RID or clustered key as locator.
5. Oracle supports heap-organized tables and IOTs; secondary indexes on IOTs use logical rowids.
6. Covering indexes do not mean IOTs. `INCLUDE`/payload can reduce table lookups while increasing size and write overhead.
7. Organizing keys should be compact, stable, and workload-aligned; wide keys bloat secondary indexes in engines that use organizing keys as locators.
8. Range scans, point lookups, and `ORDER BY` must be evaluated separately. Only `ORDER BY` guarantees SQL result ordering.
9. Many indexes speed up `SELECT`s in certain cases while increasing `INSERT`/`UPDATE`/`DELETE` costs, storage, and maintenance.
10. Read execution plans and measure real workloads before selecting table organization or adding indexes.

## 15. Official References

1. [PostgreSQL – Indexes](https://www.postgresql.org/docs/current/indexes.html): index types and data access methods.
2. [PostgreSQL – Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html): `INCLUDE`, visibility map, and index-only scans.
3. [PostgreSQL – CLUSTER](https://www.postgresql.org/docs/current/sql-cluster.html): reorganizing a heap along an index.
4. [MySQL – InnoDB Index Types](https://dev.mysql.com/doc/refman/8.4/en/innodb-index-types.html): clustered and secondary indexes in InnoDB.
5. [Microsoft – Clustered and Nonclustered Indexes](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/clustered-and-nonclustered-indexes-described): clustered/nonclustered index structures and row locators.
6. [Oracle – Overview of Index-Organized Tables](https://docs.oracle.com/en/database/oracle/oracle-database/23/cncpt/index-organized-tables.html): IOT structure and behavior.
