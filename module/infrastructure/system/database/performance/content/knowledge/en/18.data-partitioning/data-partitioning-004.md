# Local Indexes, Global Indexes, and DBMS-Specific Constraints

When a large table is split into multiple partitions, indexes also need to be organized in alignment with how data is split and how queries access it. An index can be split into parts corresponding to each table partition, or organized independently across multiple partitions. These two approaches create differences in lookup speed, maintainability, uniqueness enforcement, and partition management operations.

In the **Data Partitioning** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains local indexes, global indexes, and the constraints enforced by DBMSs when a table is partitioned. The **DATABASE_PERFORMANCE** module develops a methodology for database performance optimization grounded in load measurements, execution plans, statistics, and data access mechanisms; topics include index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and post-tuning verification. Therefore, choosing an index structure must balance queries, integrity rules, write costs, and partition lifecycle operations.

## 1. Why Must Indexes Be Designed Together with Partitioning?

Partitioning divides a logical table into multiple partitions managed separately by a key, such as time, tenant, or region. A query with matching predicates on the partition key can eliminate irrelevant partitions (partition pruning), thereby reducing the amount of data that must be read.

Indexes provide access paths to rows in a table. When a table is partitioned, the DBMS must determine how indexes correspond to those partitions. This organization affects:

- The number of index structures that must be opened or scanned during queries.
- Lookup capability when predicates omit the partition key.
- Ability to keep indexes consistent during add, drop, truncate, detach, or switch partition operations.
- Enforcing `UNIQUE` and `PRIMARY KEY` across the entire table.
- Costs of creating, rebuilding, updating, and recovering indexes.
- Ability to load data or drop partitions quickly.
- Degree of parallelism and per-partition maintenance.

There is no single best index type for every workload. Queries filtering primarily by month fit well with local indexes attached to each time partition. Queries looking up a unique order ID without knowing the timestamp may need an index structure capable of searching across the entire logical table. Decisions must rest on actual query patterns and operational procedures.

## 2. Local Indexes

A local index is an index divided into segments corresponding to the table's partitions. Each table partition has its own index segment containing keys for the rows in that partition. When a partition is added or removed, the DBMS can manage the corresponding index segment independently according to the platform's rules.

Conceptual model:

~~~text
ORDERS table partitioned by month
|
+-- PARTITION_2026_01
|   +-- LOCAL INDEX PART_2026_01
|
+-- PARTITION_2026_02
|   +-- LOCAL INDEX PART_2026_02
|
+-- PARTITION_2026_03
    +-- LOCAL INDEX PART_2026_03
~~~

Common characteristics:

- Each partition has its own index structure.
- Queries that narrow down to specific partitions only need to access the index segments of those partitions.
- Maintenance of one partition can be scoped to its corresponding index segment.
- Size and utilization can vary across individual index segments.
- Queries without a predicate on the partition key may have to search across multiple index segments.

Local indexes generally suit historical or event tables partitioned by time, where queries mostly read a few time intervals and older data is routinely archived or dropped by partition.

### 2.1. Benefits for Partition Maintenance

Suppose the `orders` table is partitioned by month. When retention expires, the system needs to remove an old month's partition. With local index structures fully supported by the DBMS, the index segment tied to that partition can be handled together with the partition, avoiding the need to maintain a massive global index holding references to the just-removed data.

Depending on the DBMS, the operation may be `DROP PARTITION`, `DETACH PARTITION`, `TRUNCATE PARTITION`, `SWITCH PARTITION`, or an equivalent procedure. Command names and index-state requirements differ; consult documentation before applying.

### 2.2. Limitations When Queries Lack the Partition Key

If the table is partitioned by `created_at` while a query searches only by `order_id`, the DBMS may not know which partition holds the row. With a local index on `order_id`, it may need to probe multiple index segments unless additional information enables pruning.

This can cause cost to scale with the number of partitions. A lookup by `order_id` might be very fast on an unpartitioned table yet become expensive if it must probe hundreds of local indexes.

Inspect the execution plan to see whether partition pruning occurs or multiple partitions are accessed. If the workload frequently searches by keys lacking the partition key, evaluate global indexes where supported, changing the partition key, or designing a dedicated lookup structure.

## 3. Global Indexes

A global index is an index structure spanning multiple or all partitions of a table, rather than having an independent index segment per partition. In DBMSs supporting this concept, the index can locate keys across the logical table without knowing the partition key upfront.

Conceptual model:

~~~text
ORDERS TABLE
+-------------------+-------------------+-------------------+
| PARTITION JAN     | PARTITION FEB     | PARTITION MAR     |
+-------------------+-------------------+-------------------+
          \                 |                 /
           \                |                /
            +--------------------------------+
            | GLOBAL INDEX ON ORDER_ID       |
            +--------------------------------+
~~~

For example, an application looks up an order by unique `order_id` without supplying `created_at`. A global index on `order_id` can provide a direct search path across multiple partitions.

Potential benefits:

- Lookups by keys that exclude the partition key.
- Enforcing uniqueness across multiple partitions.
- Avoiding probing each local index segment in certain queries.
- Supporting workloads accessing rows by global identifiers.

In exchange, global indexes can be harder to maintain when a partition undergoes structural changes or removal. Because the index contains entries pointing to rows across many partitions, an operation on one partition may require updating or rebuilding the global index.

### 3.1. Global Index Does Not Automatically Mean Faster

A global index can reduce the number of index segments probed, yet still must access data pages to retrieve rows. If a query needs most of the table or the key has low selectivity, scanning the table or scanning several partitions may be cheaper.

Evaluate:

- Is the filter predicate selective?
- Is the partition key known for pruning?
- Will the global index need random lookups into many partitions?
- Are matching rows concentrated in a few partitions?
- What is the index maintenance cost during loads and partition drops?
- Does the query require sorting or fetching top-N rows?

A global index is a workload-driven design choice, not a default replacement for local indexes.

## 4. Local Prefixed and Local Nonprefixed Indexes

In some DBMSs, particularly Oracle, local indexes are also categorized by the relationship between index key columns and the partition key:

- **Local prefixed index:** the partition key forms a leading prefix of the index key.
- **Local nonprefixed index:** the index key does not begin with the partition key or does not contain the full partitioning prefix as defined by the DBMS.

Example `orders` table partitioned by `RANGE(created_at)`:

~~~sql
CREATE INDEX orders_local_prefixed_ix
ON orders (created_at, tenant_id)
LOCAL;
~~~

The index above has `created_at` as its leading column, matching the partition key. A local nonprefixed example:

~~~sql
CREATE INDEX orders_local_nonprefixed_ix
ON orders (tenant_id, status)
LOCAL;
~~~

A nonprefixed index can still be useful for queries searching tenant/status inside each partition. However, if the query does not constrain `created_at`, the DBMS may have to access multiple partitions.

Naming and rules defining prefixed/nonprefixed can vary by DBMS. Do not treat this Oracle terminology as a universal property of every database.

## 5. Impact on UNIQUE and PRIMARY KEY

A key question when partitioning is: can the DBMS guarantee a key value does not repeat across two different partitions?

If each partition has its own unique index, each index segment can prevent duplicate values within that single partition. However, if the same value appears in two distinct partitions, isolated per-partition indexes cannot necessarily detect global duplicates.

There are two common approaches:

1. Include the full partition key in the `UNIQUE`/`PRIMARY KEY`, allowing each partition to check the relevant key slice so uniqueness aligns with the partitioning structure.
2. Use a global index or lookup mechanism capable of checking values table-wide, if supported by the DBMS.

Exact rules vary by DBMS. This is why you cannot copy DDL from an unpartitioned table to a partitioned table without reviewing primary keys and unique constraints.

### 5.1. Business Keys and the Partition Key

Suppose `order_id` must be unique system-wide, while `orders` is partitioned by `created_at`. If the database only permits `UNIQUE` on column sets containing `created_at`, a `(order_id, created_at)` constraint does not guarantee `order_id` alone is unique across months.

Two rows with the same `order_id` and different `created_at` values form two distinct key combinations. If business rules require `order_id` to be globally unique, an additional DBMS-appropriate mechanism is required, such as a global unique index on platforms supporting it, a registry table holding unique `order_id`s, or a different ID and key design ensuring uniqueness.

Never blindly add the partition key to the `PRIMARY KEY` and assume the original business key remains unique. Explicitly define the uniqueness scope required by the application.

## 6. Oracle: Local Indexes and Global Indexes

Oracle explicitly supports local and global indexes on partitioned tables. It is the platform where these two terms are most commonly used directly.

### 6.1. Creating a Local Index

Example `orders` table partitioned by `created_at`:

~~~sql
CREATE INDEX orders_tenant_created_lix
ON orders (tenant_id, created_at)
LOCAL;
~~~

Oracle creates index partitions corresponding to the table partitions. Local indexes can be paired with partition pruning to access one or a few partitions.

Local indexes can be prefixed or nonprefixed depending on column order. Choose key column order based on workload, not merely index category names.

### 6.2. Creating a Global Index

Example nonpartitioned global index:

~~~sql
CREATE INDEX orders_order_id_gix
ON orders (order_id)
GLOBAL;
~~~

In Oracle, a global index can also be independently partitioned on a different key from the table. A global partitioned index and a global nonpartitioned index differ in layout, management, and cost.

A global index can support looking up `order_id` without supplying `created_at`. If `order_id` must be `UNIQUE` table-wide, a global unique index can be part of constraint enforcement, provided DDL and Oracle rules allow it.

### 6.3. Uniqueness Constraints with Local Indexes

A local unique index on a partitioned table must include the partition key columns so the DBMS can enforce uniqueness per partition without scanning every partition. If the business key excludes the partition key, a global unique index may be an option in Oracle.

For example, with partition key `created_at`:

~~~sql
CREATE UNIQUE INDEX orders_id_created_lux
ON orders (order_id, created_at)
LOCAL;
~~~

This index enforces uniqueness of the `(order_id, created_at)` pair. It is not equivalent to a global `UNIQUE(order_id)` if `order_id` could repeat at two different timestamps or partitions.

### 6.4. Maintaining Global Indexes During Partition Changes

`DROP`, `TRUNCATE`, `EXCHANGE`, or `MOVE` partition operations can affect global index state. Oracle provides different maintenance options and behaviors depending on command and version. Without maintaining global indexes appropriately, indexes can become `UNUSABLE` or require rebuilding.

Before partition maintenance operations, check:

- Which global indexes depend on the table.
- Whether the command updates indexes automatically.
- Whether `UPDATE GLOBAL INDEXES` or an equivalent mechanism is needed.
- Maintenance duration, I/O, and locking.
- Index state after the operation.
- Recovery plan if an index becomes unusable.

Do not apply Oracle syntax or assumptions to PostgreSQL, MySQL, or SQL Server.

## 7. PostgreSQL: Partitioned Indexes and Global Index Limitations

PostgreSQL supports partitioned tables and partitioned indexes. When creating an index on a partitioned parent table, PostgreSQL creates or links corresponding indexes on child partitions according to version rules. The index on the parent table is a coordinating partitioned index object; physical index data resides on the child partitions.

Example:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    tenant_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (order_id, created_at)
) PARTITION BY RANGE (created_at);
~~~

Creating an index on the partitioned table:

~~~sql
CREATE INDEX orders_tenant_created_ix
ON orders (tenant_id, created_at);
~~~

PostgreSQL creates the partitioned index structure and corresponding indexes on the partitions. When a query has a `created_at` predicate, partition pruning can eliminate irrelevant partitions; per-partition indexes assist searching inside the remaining partitions.

### 7.1. PostgreSQL Lacks Built-In Global Indexes for Partitioned Tables

In core PostgreSQL, indexes on partitioned tables are implemented per partition; there is no built-in global B-tree index spanning all partitions like an Oracle global index. Consequently, queries filtering by a key without the partition key may have to access multiple partitions and use local indexes in each partition where present.

If you want a `UNIQUE` or `PRIMARY KEY` constraint on a partitioned table, the partition key columns must be included in the constraint key per PostgreSQL rules. With multi-level partitioning or multi-column partition keys, all required partition key columns must appear in the unique key.

For instance, `PRIMARY KEY (order_id, created_at)` above includes `created_at`, which is the partition key. It does not guarantee `order_id` alone is unique across all partitions.

### 7.2. Alternative Designs When Globally Unique IDs Are Required

If the application needs globally unique `order_id` while `orders` is partitioned by `created_at`, an unpartitioned registry table can be used:

~~~sql
CREATE TABLE order_id_registry (
    order_id BIGINT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

When creating an order, the transaction must register `order_id` in the registry and insert the row into the corresponding partition with atomicity and error handling. A registry incurs its own storage, write, and synchronization costs; deletions, archiving, and consistency between the two tables must be controlled.

This is only one design pattern. UUIDs or IDs generated by a system guaranteeing uniqueness can also be used, though without a global database constraint, uniqueness must be guaranteed at ID generation and verified system-wide.

### 7.3. Foreign Keys on Partitioned Tables

PostgreSQL supports several forms of foreign keys involving partitioned tables, but the referenced key must satisfy PostgreSQL's `PRIMARY KEY`/`UNIQUE` requirements. If the parent table only has a unique key containing the partition key, the foreign key must reference that exact unique column set. Verify exact version capabilities and limits, especially with multi-level partitioning.

## 8. MySQL: Per-Partition Indexes and Unique Key Requirements

MySQL supports partitioning with indexes maintained per partition. Indexes on a partitioned table are not standalone global indexes spanning all partitions in the Oracle sense.

An important MySQL rule is that every column used in the partitioning expression must be included in every unique key of the table, including `PRIMARY KEY`. This rule enables the system to check uniqueness within the corresponding partition.

Example table partitioned by `RANGE COLUMNS(created_at)`:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (order_id, created_at),
    KEY orders_tenant_created_ix (tenant_id, created_at)
)
PARTITION BY RANGE COLUMNS (created_at) (
    PARTITION p2026_01 VALUES LESS THAN ('2026-02-01'),
    PARTITION p2026_02 VALUES LESS THAN ('2026-03-01'),
    PARTITION pmax VALUES LESS THAN (MAXVALUE)
);
~~~

`PRIMARY KEY` contains `created_at`, which is the partitioning column. If you declare `PRIMARY KEY(order_id)` alone, MySQL rejects it for this partition design because the unique key omits the partition key.

### 8.1. No Oracle-Style Global Indexes

Secondary indexes on a MySQL partitioned table are organized within each partition. If a query filters solely on `order_id` without `created_at`, the DBMS may need to search across many partitions. Adding an index on `order_id` does not create a single global index spanning all partitions.

If globally unique `order_id` is required, you may need a primary key containing the partition key paired with an external unique ID mechanism or an unpartitioned registry table. Ensure transactions and deletion/archiving workflows preserve uniqueness.

### 8.2. Foreign Keys on Partitioned Tables

MySQL has an important limitation: InnoDB tables using user-defined partitioning do not support standard foreign key constraints; nor can they be referenced by foreign keys. This affects data integrity design.

If the system relies on foreign keys to protect relationships, re-evaluate the partitioning model, or use application-layer checks and controlled reconciliation processes if proceeding with partitioning. Do not treat application-level checks as fully equivalent to database constraints under concurrent writers.

Consult documentation for your specific MySQL version before deploying, as partitioning and engine support can evolve across versions.

## 9. SQL Server: Aligned and Nonaligned Indexes

SQL Server typically describes indexes on partitioned tables using the concepts **aligned** and **nonaligned**, rather than Oracle's local/global terminology.

- **Aligned index:** partitioned using the same partition function and partition scheme as the table. Each index partition corresponds to a table partition.
- **Nonaligned index:** uses a different partition scheme or is not partitioned the same way. A nonaligned index can support table-wide lookups, but can restrict partition management operations.

Conceptual example creating a partition function and scheme:

~~~sql
CREATE PARTITION FUNCTION pfOrdersByDate (date)
AS RANGE RIGHT FOR VALUES
(
    '2026-02-01',
    '2026-03-01',
    '2026-04-01'
);
GO

CREATE PARTITION SCHEME psOrdersByDate
AS PARTITION pfOrdersByDate
ALL TO ([PRIMARY]);
GO
~~~

Creating a table on the partition scheme:

~~~sql
CREATE TABLE dbo.Orders (
    OrderId BIGINT NOT NULL,
    CreatedDate date NOT NULL,
    TenantId BIGINT NOT NULL,
    Status varchar(20) NOT NULL,
    CONSTRAINT PK_Orders
        PRIMARY KEY CLUSTERED (OrderId, CreatedDate)
) ON psOrdersByDate(CreatedDate);
~~~

Aligned index example:

~~~sql
CREATE NONCLUSTERED INDEX IX_Orders_Tenant_Date
ON dbo.Orders (TenantId, CreatedDate)
ON psOrdersByDate(CreatedDate);
~~~

Aligned indexes fit partition-level maintenance and can support partition elimination when queries have predicates on `CreatedDate`.

### 9.1. Unique Indexes and the Partition Key

For a unique index partitioned by a partition scheme, the partitioning column must be included in the unique key to enforce uniqueness across partitions under SQL Server rules. If uniqueness is needed without the partitioning column, a nonaligned unique index or an alternative design may be required. Implementation details and partition switching eligibility are affected by this choice.

SQL Server does not typically use the term global index like Oracle. When describing a nonaligned or unpartitioned index on a partitioned table, state its exact structure and scope rather than assuming Oracle global index semantics.

### 9.2. Partition Switching and Nonaligned Indexes

A major benefit of aligned indexes is supporting data movement operations between staging tables and partitions under matching conditions. Nonaligned indexes can restrict or disable `SWITCH` operations because rows of a single partition are not mapped separately inside the index.

Before creating a nonaligned index, verify `SWITCH` requirements, constraints, filegroups, and indexes on both source and target tables. If data loading relies on partition switching, index compatibility is a critical design criterion.

## 10. Comparing Behavior Across DBMSs

The terms local and global do not carry the exact same implementation model across every platform.

| DBMS | Index Structure on Partitioned Tables | Notable Uniqueness Rules | Foreign Keys and Notes |
|---|---|---|---|
| Oracle | Supports local and global indexes; global can be partitioned or nonpartitioned | Local unique indexes must include the partition key; global unique indexes can enforce uniqueness across partitions | Global indexes must be accounted for during partition maintenance |
| PostgreSQL | Partitioned index with physical indexes per partition; no built-in global index in core | `UNIQUE`/`PRIMARY KEY` on partitioned table must contain partition key | Supports FKs on valid unique keys; verify version limits |
| MySQL | Indexes maintained per partition; no Oracle-style global indexes | Every column in the partitioning expression must appear in every unique key | InnoDB user-partitioned tables have restrictions and do not support foreign keys |
| SQL Server | Aligned or nonaligned indexes; does not use Oracle's local/global model | Unique partitioned indexes require the partitioning column in the key; nonaligned designs follow separate rules | Nonaligned indexes can affect partition switching |

Never apply DDL or assumptions from Oracle directly to PostgreSQL, MySQL, or SQL Server. Before designing, identify the exact DBMS, version, storage engine, partitioning type, and required maintenance operations.

## 11. Choosing Local vs. Global by Workload

Use the following questions as guidance:

**Do queries usually include the partition key?** If most queries filter by `created_at` and read only a few months, local/aligned indexes typically fit well because partition pruning limits access scope.

**Do queries often look up an ID without the partition key?** If an arbitrary `order_id` must be looked up across all months, an Oracle global index can help. In PostgreSQL or MySQL, evaluate probing multiple partitions, changing the partition key, using a registry table, or redesigning IDs.

**Is global uniqueness required?** If so, verify DBMS constraints before selecting the partition key. Do not assume `UNIQUE` on a single ID column remains supported.

**Will partitions be dropped/truncated/switched frequently?** If yes, favor index structures that keep lifecycle operations simple with predictable maintenance durations.

**What is the read/write ratio?** Global indexes can increase maintenance cost when rows across many partitions change. Local indexes can increase the number of structures opened or scanned when queries lack the partition key.

**Is old data archived or dropped periodically?** Evaluate whether indexes can be dropped alongside partitions or must be maintained globally.

## 12. Combining Partition Pruning with Indexes

Partition pruning and index access are two complementary steps:

1. Partition pruning identifies which partitions might hold matching rows.
2. Index access locates keys within each remaining partition.
3. Table/heap lookup fetches non-indexed columns if needed.

Example:

~~~sql
SELECT order_id, total
FROM orders
WHERE created_at >= :start_time
  AND created_at < :end_time
  AND tenant_id = :tenant_id;
~~~

If partitioned by `created_at`, the time condition can eliminate many partitions. A local index on `tenant_id` or `(tenant_id, created_at)` can aid lookups inside each retained partition, depending on DBMS and plan.

If `created_at` is omitted and only `tenant_id` is filtered, partition pruning cannot occur. Local indexes may have to be probed across multiple partitions. A global index on platforms supporting it can alter the access path, though maintenance costs must be weighed.

Do not judge an index solely by whether it is used. Inspect accessed partition counts, pages read per partition, estimated vs. actual rows, and table lookup volume.

## 13. Impact of Partition Maintenance on Indexes

Partition management operations can affect index state and cost:

- Adding a new partition.
- Splitting or merging partitions.
- Dropping or truncating a partition.
- Detaching or attaching a partition.
- Exchanging or switching a partition.
- Moving a partition to another tablespace/filegroup.
- Rebuilding or coalescing an index partition.

With local/aligned indexes, the DBMS can usually confine maintenance to the corresponding partition, though index state and command preconditions still require checks. With global/nonaligned indexes, altering a partition may require updating many entries or rebuilding the index structure.

Before running maintenance, list affected indexes, determine maintenance options, expected duration, temporary space, and post-operation index state. If an index becomes unusable or disabled, queries may fall back to table scans or different plans, spiking latency.

## 14. Design and Verification Process

A practical process:

1. **Identify DBMS and version:** record engine, edition, partitioning method, and support limits.
2. **Profile workload:** query fingerprints, frequencies, p95/p99, filter predicates, and lookup keys.
3. **Select partition key:** weigh queries, retention, data distribution, and periodic load/drop patterns.
4. **List integrity requirements:** `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and global uniqueness scope.
5. **Catalog existing indexes:** key order, filters, included columns, uniqueness, local/global or aligned/nonaligned.
6. **Choose index type:** base on queries with the partition key, global ID lookups, and maintenance operations.
7. **Test DDL in staging:** confirm the DBMS accepts constraints and indexes as expected.
8. **Inspect plans:** verify partition pruning, index access, partition counts, and actual rows.
9. **Measure write cost:** inserts, updates, deletes, bulk loads, and maintenance durations.
10. **Exercise partition operations:** add, drop, switch, exchange, or detach under realistic procedures.
11. **Verify integrity:** test duplicate keys within the same partition and across partitions to confirm constraints behave properly.
12. **Monitor production:** p50/p95/p99, CPU, I/O, locks, index status, and post-deployment errors.

Do not benchmark `SELECT` queries alone. An index design may speed up lookups while slowing bulk loads or pushing partition drops past maintenance windows.

## 15. Design Example: Monthly Partitioned Orders

Suppose `orders` is partitioned by `created_at`. The workload includes:

- Listing orders by tenant and time range.
- Looking up an order by `order_id` without knowing creation date.
- Batch loading each new month's data.
- Dropping old data after retention expires.
- Guaranteeing `order_id` is unique system-wide.

### 15.1. Time-Range Queries

For the query:

~~~sql
SELECT order_id, total
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :start_time
  AND created_at < :end_time;
~~~

Partition pruning can restrict which months are read. A local/aligned index on `(tenant_id, created_at)` supports lookups inside each remaining partition.

### 15.2. Lookup by `order_id` Without Time

If the query:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE order_id = :order_id;
~~~

omits `created_at`, the DBMS may need to search across many partitions without a global index. Oracle can use a global index on `order_id`. PostgreSQL and MySQL require other approaches such as globally unique IDs paired with a dedicated lookup structure, or accepting multi-partition probing when partition count and cost are acceptable.

### 15.3. Enforcing Uniqueness

If the database requires `PRIMARY KEY` to contain `created_at` due to partitioning rules, `(order_id, created_at)` does not prevent duplicate `order_id`s across dates. Add a global uniqueness mechanism appropriate to the DBMS and transaction model.

### 15.4. Retention Operations

When removing old months, local/aligned indexes are usually easy to maintain alongside the partition. If global indexes exist, check whether drop/truncate updates them or marks them unusable. Plan index updates or rebuilds if required.

### 15.5. Verification

Measure three workload groups separately: time-range queries, `order_id` lookups, and partition batch loads/drops. Compare accessed partitions, rows read, I/O, p95/p99, and maintenance time. Keep the design only when both queries and operations meet targets.

## 16. Common Mistakes

- **Assuming local and global mean the same thing across all databases.** PostgreSQL, MySQL, and SQL Server differ from Oracle.
- **Checking partition counts while ignoring indexes.** A query may prune accurately yet still scan many rows inside each partition.
- **Assuming local indexes look up global IDs as fast as global indexes.** Multiple index segments may need probing.
- **Creating global indexes without reviewing partition maintenance.** Drop/truncate/exchange can incur maintenance cost or special index states.
- **Adding the partition key to PRIMARY KEY and thinking the single ID remains unique.** A composite key only enforces uniqueness of the entire combination.
- **Assuming every unique constraint is supported on partitioned tables.** Each DBMS imposes specific limits.
- **Overlooking foreign keys.** Some platforms or engines have pronounced restrictions on partitioned tables.
- **Using Oracle terminology for SQL Server or PostgreSQL.** Use accurate platform terms such as aligned/nonaligned or partitioned indexes.
- **Measuring SELECTs only.** Indexes affect bulk loads, write throughput, and maintenance durations.
- **Failing to check index status after partition maintenance.** Unusable/disabled indexes can force plan regressions.

## 17. Pre-Selection Index Checklist

- [ ] Identified the DBMS, version, and storage engine.
- [ ] Identified the partition key and partitioning method.
- [ ] Documented queries both with and without partition key predicates.
- [ ] Distinguished local/global or aligned/nonaligned accurately for the platform.
- [ ] Verified column ordering, uniqueness, filters, and `INCLUDE` columns.
- [ ] Defined the business-required uniqueness scope.
- [ ] Verified whether `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` are supported.
- [ ] Tested duplicate keys inside the same partition and across partitions.
- [ ] Evaluated lookups on keys lacking the partition key.
- [ ] Evaluated `DROP`/`TRUNCATE`/`SWITCH`/`EXCHANGE`/`DETACH` partition operations.
- [ ] Defined how global/nonaligned indexes are maintained or rebuilt.
- [ ] Read `EXPLAIN` and confirmed both partition pruning and index access.
- [ ] Measured p50/p95/p99, CPU, I/O, write throughput, and maintenance duration.
- [ ] Prepared a recovery plan if an index becomes unusable or constraints cannot be met.

## 18. Key Principles to Remember

Local indexes attach to individual partitions and generally favor partition pruning and per-partition maintenance. Global indexes can look up keys across multiple partitions and enforce uniqueness without the partition key on DBMSs supporting that mechanism, but typically increase maintenance requirements when partitions change.

DBMSs do not share a single implementation model: Oracle supports local/global indexes; PostgreSQL and MySQL organize indexes per partition with specific restrictions on global uniqueness; SQL Server uses aligned/nonaligned concepts. Design for your exact platform and version, verify key constraints, exercise partition management operations, and measure both queries and write/maintenance costs. A sound design must preserve data integrity and serve the workload throughout the partition lifecycle.
