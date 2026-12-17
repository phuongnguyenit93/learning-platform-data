# From Logical Tables to Files, Data Pages, and Physical Records

## 1. Where Does an SQL Row Actually Live?

When running the query:

```sql
SELECT order_id, customer_id, total_vnd
FROM shop.orders
WHERE order_id = 1001;
```

the user sees a row in the `shop.orders` table. Underneath, the database management system (DBMS) must look up the table object in metadata, identify the storage area containing the data, find the page holding the record, bring the page into the buffer if needed, check whether the row version is visible to the current transaction, and return the column values according to the logical structure of the query.

Therefore, **a logical table is not synonymous with a text file containing lines**. A table can span multiple pages and multiple file segments, have its own indexes, store large data out-of-line, and maintain auxiliary structures. A logical row can also have multiple physical versions due to transaction and concurrency mechanisms.

In the **Data Storage** chapter of the **DATABASE_FUNDAMENTALS** module, this lesson moves from the relational table model to how a DBMS organizes data in memory and on storage devices.

After this lesson, learners will be able to:

1. Distinguish the logical table model from physical storage organization.
2. Explain the relationship between database, schema, relation, file, page/block, tuple, and column.
3. Describe the general structure of a data page and how a DBMS locates records within a page.
4. Identify heap tables, indexes, TOAST, the free space map, and the visibility map in PostgreSQL.
5. Explain why a single row can have multiple physical versions and the roles of MVCC and VACUUM.
6. Distinguish data files, WAL, buffers, and backups.
7. Use PostgreSQL catalogs and functions to inspect storage paths, table sizes, indexes, and forks.
8. Understand the impact of queries, updates, indexes, and maintenance on physical storage.

The implementation examples use **PostgreSQL**. The concepts of tables, records, pages, indexes, caches, logs, and storage exist across many DBMSs, but exact file layouts and page structures depend on the product, version, and build options.

---

## 2. From the Relational Model to Physical Storage

### 2.1. A Table Is a Logical View

At the SQL level, a table is described by its name, schema, columns, data types, keys, constraints, and access permissions.

Example:

```sql
CREATE TABLE shop.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_vnd NUMERIC(18, 0) NOT NULL
);
```

Users interact with the attributes `order_id`, `customer_id`, `created_at`, `status`, and `total_vnd`. Users do not need to know which page a record resides on or what the physical file is named.

This is **physical data independence**: physical organization can be changed—such as creating an index, moving a tablespace, or performing table maintenance—without necessarily changing the meaning of SQL statements or the logical structure used by the application.

This independence has limits. Renaming a column, changing a data type, dropping a table, or altering data semantics may require application changes. Physical independence does not mean every change is invisible to the application.

### 2.2. Layers of Representation

```mermaid
flowchart TB
    A["Logical model<br/>Database / Schema / Table / Column"]
    B["DBMS storage objects<br/>Heap / Index / TOAST"]
    C["Relation files and forks<br/>Main / FSM / VM"]
    D["Data pages (page/block)<br/>Header / line pointer / tuple"]
    E["Buffers<br/>Shared buffers / OS cache"]
    F["Storage device<br/>SSD / HDD / volume"]
    A --> B --> C --> D
    D <--> E
    E <--> F
```

This diagram is a conceptual model. A DBMS can read/write by page, cache data across multiple layers, and use multiple auxiliary files. An index is also a separate storage object, not just an extra column inside the table.

### 2.3. Terms to Distinguish

| Term | Meaning |
| --- | --- |
| Database | A database that a client connects to in a DBMS |
| Schema | A namespace grouping objects |
| Table / relation | A table object at the logical and catalog level |
| Tuple / row | A set of values, commonly called a row or record |
| Attribute / column | An attribute/column of a relation |
| Page / block | The unit of data a DBMS manages when reading/writing storage |
| Relation file | A physical file or group of files storing a relation |
| Index | A structure that helps locate records by key or expression |
| Tablespace | A logical storage location mapped to an operating system storage area |

In PostgreSQL, the term **relation** is used more broadly than table: tables, indexes, sequences, and several other storage objects all have relation files. You should not infer that “relation always means a user data table.”

---

## 3. Files, Segments, Pages, and Tuples

### 3.1. A Table Is Not a Text File

DBMSs typically store table data in a proprietary binary format with metadata and page structures. You cannot open a data file in a text editor and edit it directly like a CSV.

In PostgreSQL:

- A regular table has a relation storing heap tuples.
- An index has a relation storing its separate index structure.
- A table with large values can use a TOAST relation.
- A relation can have auxiliary forks such as FSM and VM.
- A large relation can span multiple file segments.

**Do not manually edit, rename, move, or delete internal PostgreSQL files while the server is managing them.** Use SQL, supported backup/restore tools, and supported administrative utilities.

### 3.2. Relation Files and Segments

In PostgreSQL, a relation has an internal storage identifier called `relfilenode` in typical cases. You can look up the path:

```sql
SELECT pg_relation_filepath('shop.orders'::regclass);
```

This function returns the relative path inside the data directory for the relation. The exact path depends on the database, tablespace, and how PostgreSQL organizes files.

A large relation can be split into file segments. Segment size is a PostgreSQL implementation detail determined at compile time, not an SQL concept that applications should rely on. The key takeaway is that **one relation can map to multiple physical files**.

For a partitioned table, the parent table typically does not store rows directly; data lives in the partitions. You must inspect the physical partitions rather than expecting a single large data file at the parent table level.

### 3.3. Pages and Blocks

A DBMS divides a relation into **pages/blocks** of a size determined in the build. Standard PostgreSQL has a default `block_size` of **8192 bytes (8 KiB)**, though this is a compile-time parameter and should be checked on the running system:

```sql
SHOW block_size;
```

A page can hold multiple tuples. If a tuple is large or the page is nearly full, the DBMS may need multiple pages or a mechanism for storing large values.

Distinguish between:

- **DB page/block:** the logical storage unit of the DBMS.
- **OS page:** the virtual memory management unit of the operating system.
- **Disk sector/block:** the read/write unit at the device or storage layer.

These units can have different sizes. You should not treat a PostgreSQL page as identical to an SSD sector or as always corresponding 1:1 to an OS page.

### 3.4. A Tuple Is the Physical Record of a Row Version

At the logical level, a row has column values. In PostgreSQL, a physical tuple also has a header for storage management and MVCC, such as transaction information for version creation/deletion and internal attributes.

A heap tuple can contain:

- Tuple header.
- Attribute count and status flags.
- NULL bitmap when needed.
- Column data area.
- Padding/alignment according to data type requirements.
- References to out-of-line TOAST data if present.

This is a high-level description. You should not manually calculate column offsets from SQL type lengths, because alignment, NULL bitmaps, compression, and TOAST can make physical layout more complex.

---

## 4. Structure of a Data Page in PostgreSQL

### 4.1. Slotted Page

Many DBMSs use a **slotted page** model: a page has a header, an area indexing record locations, and an area holding record data. A PostgreSQL heap page has a conceptually similar structure.

A PostgreSQL heap page typically consists of:

1. **Page header:** metadata such as the positions of the line pointer area and free space.
2. **Item identifier array / line pointers:** entries locating tuples inside the page.
3. **Free space:** empty space between line pointers and tuple data.
4. **Tuple data:** row versions stored in the page.
5. **Special space:** space reserved for certain page types; regular heap pages do not use this area the way index pages do.

Conceptual diagram:

```text
+--------------------------------------------------+
| Page Header                                      |
+--------------------------------------------------+
| Line Pointer 1 | Line Pointer 2 | ...            |
| (slot / offset to tuple)                         |
+--------------------------------------------------+
|                                                  |
|                Free Space                        |
|                                                  |
+--------------------------------------------------+
| Tuple data ...                         <- end    |
| Tuple data ...                                   |
| Tuple data ...                                   |
+--------------------------------------------------+
| Special space (depends on page type)             |
+--------------------------------------------------+
```

In PostgreSQL, tuple data is typically allocated from the end of the page growing upward, while line pointers grow from the beginning of the page downward. Free space sits between these two regions. When inserting a tuple, the DBMS needs enough room for both the tuple and its line pointer.

### 4.2. What Role Does a Line Pointer Play?

A line pointer is an entry that locates a tuple inside a page. A tuple location can be referenced by:

- Block/page number.
- Slot/offset number in the line pointer array.

In PostgreSQL, this pair is represented via the system column `ctid`. Line pointers help the DBMS locate a tuple even if the tuple's byte offset changes during certain internal page reorganization operations.

**CTID is not a primary key.** It locates the current physical tuple version, which can change during `UPDATE`, `VACUUM FULL`, `CLUSTER`, or other rewrite operations. Applications need a stable logical identifier using a `PRIMARY KEY` or business key.

### 4.3. How Many Rows Fit on a Page?

There is no fixed number. The number of tuples per page depends on:

- Tuple header size.
- Number and data types of columns.
- Whether a NULL bitmap is present.
- Alignment/padding.
- Whether data is stored inline or TOASTed.
- Page size and free space.
- Fragmentation level and remaining tuple versions.

A table with 20 long text columns typically needs more pages than a table with only a few small numeric columns, even if both tables have the same row count.

### 4.4. Heap Pages and Index Pages Are Not the Same

Heap pages contain table data tuples. B-tree index pages contain index keys, link information, and pointers to related pages/tuples. Other index types have their own structures.

You should not apply the heap page diagram to every DBMS page. The page/block concept is general, while the internal contents depend on the relation type.

---

## 5. PostgreSQL Heap: Logical Rows and Physical Versions

### 5.1. Why Doesn't UPDATE Simply Overwrite the Old Row?

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)** so concurrent read/write transactions can observe the data version appropriate for their snapshots.

At a high level:

- `INSERT` creates a new tuple version.
- `UPDATE` typically creates a new tuple version and marks the old version as superseded according to transaction rules.
- `DELETE` marks the old version as deleted for eligible snapshots.
- Old versions cannot be reclaimed immediately if an active transaction might still need to see them.

Example:

```sql
UPDATE shop.orders
SET status = 'CONFIRMED'
WHERE order_id = 1001;
```

The user sees one row with `status = 'CONFIRMED'`. Physically, however, PostgreSQL may retain the old `OPEN` version and the new `CONFIRMED` version in different tuples until the old version is no longer needed and gets cleaned up.

This is why physical size does not necessarily shrink immediately after `UPDATE` or `DELETE`.

### 5.2. xmin, xmax, and Visibility

A PostgreSQL tuple header contains transaction metadata such as:

- `xmin`: transaction ID that created the tuple version.
- `xmax`: transaction information related to deleting/superseding the tuple; exact semantics depend on transaction state and MVCC rules.

You cannot conclude a tuple is dead just by inspecting a single field in isolation while ignoring snapshots, transaction status, freezing, and visibility rules. The DBMS combines these pieces of information to determine which version is visible to a query.

System columns such as `xmin`, `xmax`, and `ctid` are useful for inspection, debugging, and learning, but should not be used as stable business keys.

### 5.3. Observing CTID and Tuple Versions

In PostgreSQL you can read `ctid`:

```sql
SELECT
    order_id,
    status,
    ctid,
    xmin,
    xmax
FROM shop.orders
ORDER BY order_id;
```

The output shows the physical location and version metadata that PostgreSQL displays for the queried tuples. Transaction values may be displayed as IDs or specific representations depending on version and configuration.

You can try:

```sql
SELECT order_id, ctid, status
FROM shop.orders
WHERE order_id = 1001;

UPDATE shop.orders
SET status = 'CONFIRMED'
WHERE order_id = 1001;

SELECT order_id, ctid, status
FROM shop.orders
WHERE order_id = 1001;
```

`ctid` can change after an `UPDATE`, though you should not assume it always changes in every case: PostgreSQL can perform a HOT update or other optimizations. The key point to remember is that **CTID is not guaranteed to be a durable identifier**.

### 5.4. HOT Updates

PostgreSQL can perform a **Heap-Only Tuple (HOT) update** under certain conditions—for example, when no indexed column is modified and the current page has enough free space. HOT reduces the need to add new entries to related indexes.

HOT is not something an application may assume for every `UPDATE`. Whether it occurs depends on index definitions, page space, update patterns, and DBMS conditions.

---

## 6. TOAST: Storing Large Values

### 6.1. Why Is TOAST Needed?

A page has a finite size. If a row contains very large values such as long text, large JSON, or `BYTEA`, keeping the entire value inline inside one tuple could make the tuple exceed page layout limits.

PostgreSQL uses **TOAST (The Oversized-Attribute Storage Technique)** to handle large values:

- Compress values when appropriate.
- Store values out-of-line in a TOAST relation when needed.
- Place a pointer in the main tuple referencing the out-of-line data.

Not every column or every row is TOASTed. The mechanism applies based on data type and storage strategy when tuple size exceeds processing thresholds.

### 6.2. Example with Large JSON

```sql
CREATE TABLE shop.documents (
    document_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    payload JSONB NOT NULL
);

INSERT INTO shop.documents(document_id, title, payload)
VALUES (
    1,
    'Sample document',
    jsonb_build_object(
        'description',
        repeat('long content ', 5000),
        'category',
        'guide'
    )
);
```

The large `JSONB` value may be compressed or stored outside the main heap tuple via TOAST. SQL statements still return the `payload` value normally; the DBMS manages storage transparently.

### 6.3. The TOAST Relation Is a Separate Storage Object

A table can have an associated TOAST table and corresponding TOAST index. These objects are managed by PostgreSQL; you generally do not manipulate them directly or drop them manually.

When checking sizes, `pg_table_size` and `pg_total_relation_size` include associated TOAST storage as defined by these functions. Using only `pg_relation_size` on the main table may fail to reflect the total space consumed by the table.

### 6.4. When Should You Care About TOAST?

- Tables storing large `JSONB`, `TEXT`, `XML`, or `BYTEA` values.
- Queries needing only a few small columns on a table with many large attributes.
- Rapid table size growth.
- Frequent updates to a large value.
- Backups, data transfers, or queries incurring costs from reading large values.

Design should consider separating infrequently accessed large data from frequently read columns when appropriate for the business domain and workload. Do not split tables just because TOAST exists; measure queries and storage first.

---

## 7. Indexes Are Separate Storage Structures

### 7.1. Tables and Indexes Have Separate Relation Files

When creating:

```sql
CREATE INDEX idx_orders_customer
ON shop.orders(customer_id);
```

PostgreSQL creates a relation to store the index. The index holds keys and locating information for matching heap tuples. For a B-tree, the structure typically has internal pages and leaf pages.

```mermaid
flowchart TB
    Q["WHERE customer_id = 42"]
    I["B-tree index<br/>customer_id"]
    L["Leaf entry<br/>key + heap TID"]
    H["Heap page<br/>tuple version"]
    Q --> I --> L --> H
```

This diagram describes only the common B-tree index; other index types such as Hash, GiST, GIN, and BRIN have different organizations and access paths.

### 7.2. Indexes Do Not Contain the Whole Row by Default

A B-tree index typically stores key values and TIDs pointing to tuples in the heap. When a query needs columns not in the index, the DBMS may have to read the heap to retrieve the tuple.

Some indexes support `INCLUDE` to store extra non-key columns:

```sql
CREATE INDEX idx_orders_customer_cover
ON shop.orders(customer_id)
INCLUDE (created_at, status);
```

A covering index can help some queries avoid heap reads when required conditions are met, though it does not always guarantee an index-only scan. PostgreSQL still needs to verify tuple visibility, typically via the visibility map.

### 7.3. Index-Only Scans and the Visibility Map

The visibility map tracks which heap pages are confirmed to contain tuples visible to all active transactions under the rules of this mechanism. When a page meets the condition, PostgreSQL can avoid accessing the heap during an index-only scan in many cases.

If the visibility map has not marked a page as eligible, an index-only scan may still have to check the heap. Thus, having all required columns in an index does not guarantee zero heap reads.

### 7.4. Indexes Have Costs

Every index adds storage space and can make `INSERT`/`UPDATE`/`DELETE` more expensive because the DBMS must maintain the index structures. A column that does not need searching or sorting does not necessarily need an index.

When inspecting storage, examine both tables and indexes; measuring only the main table size misses a substantial portion.

---

## 8. Auxiliary Relation Forks in PostgreSQL

A PostgreSQL relation can have multiple **forks**. These are separate storage streams attached to the relation, not new logical tables.

| Fork | General Role |
| --- | --- |
| `main` | Primary relation data, such as heap tuples or index structure |
| `fsm` | Free Space Map: information aiding in finding pages with free space |
| `vm` | Visibility Map: visibility information for heap pages |
| `init` | Initialization fork for unlogged relations, used during crash recovery per unlogged table behavior |

### 8.1. Main Fork

This holds the primary data of the relation. For a heap table, the main fork contains heap pages; for an index, the main fork contains index structure pages.

### 8.2. Free Space Map

The FSM helps PostgreSQL estimate which pages have enough free space to insert a new tuple or tuple version. The FSM is auxiliary information that can be updated/maintained; it is not the final source of truth for every remaining free byte.

### 8.3. Visibility Map

The VM tracks certain visibility states of heap pages to assist `VACUUM` and index-only scans. This is auxiliary metadata, not a copy of row contents.

### 8.4. Init Fork

Unlogged tables do not write WAL for their data the way regular logged tables do. PostgreSQL uses the init fork to reset the contents of an unlogged relation to an empty state after a crash or unclean shutdown according to the rules of this table type.

Unlogged tables suit temporary data that can be regenerated, not data requiring durability guarantees like core business tables.

### 8.5. Checking the Size of Each Fork

You can inspect:

```sql
SELECT
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'main'))
        AS main_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'fsm'))
        AS fsm_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'vm'))
        AS vm_size;
```

Results depend on the table and maintenance state. A fork may not exist yet or may have a size of 0; that does not necessarily indicate an error.

---

## 9. Buffer Cache: From Files into Memory

### 9.1. Why Are Buffers Needed?

Reading directly from storage devices for every query is expensive. PostgreSQL uses **shared buffers** to keep recently accessed data and index pages. The operating system also has its own page cache.

A query may:

1. Look for the page in shared buffers.
2. If present, read from the buffer (*buffer hit*).
3. If absent, request a page read; the data may be served from the OS cache or fetched from the storage device.
4. Place the page into shared buffers and continue processing.

Because multiple cache layers exist, you should not equate every read into shared buffers with a physical read from SSD/HDD.

### 9.2. Checking `shared_buffers` Size

```sql
SHOW shared_buffers;
```

This parameter indicates the shared buffers memory region PostgreSQL uses. It is not the total memory PostgreSQL consumes; memory is also used for sorts, hashes, backends, maintenance, and other components.

### 9.3. `EXPLAIN (ANALYZE, BUFFERS)`

You can inspect a query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_vnd
FROM shop.orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Buffer metrics typically include:

- `shared hit`: pages already present in shared buffers.
- `shared read`: pages read into shared buffers during execution.
- `shared dirtied`: pages modified/marked dirty.
- `shared written`: pages written out during measurement according to statistics semantics.

**`shared read` does not prove the physical device read data from disk**; the OS cache may have supplied the page. Treat it as a PostgreSQL buffer-layer statistic.

`EXPLAIN ANALYZE` actually executes the query to measure it. For the `SELECT` in this example it does not alter business data, but it still generates read load and can impact the system; do not run heavy queries indiscriminately on production.

### 9.4. Dirty Pages and Writing Data

When a transaction modifies a tuple, the page in shared buffers becomes dirty. PostgreSQL writes the necessary recovery information to WAL according to write-ahead logging rules, and the data page can be written out later during background writer/checkpoint cycles or operational demand.

Not every `UPDATE` immediately flushes the entire page to the device before returning results. WAL and checkpoints help the DBMS balance write performance with crash recovery.

---

## 10. WAL, Checkpoints, and Data Durability

### 10.1. What Is WAL?

**Write-Ahead Log (WAL)** is PostgreSQL's write-ahead journal. The key rule:

> Necessary recovery information must be written to WAL before the corresponding data page is written out to primary storage.

WAL enables PostgreSQL to recover a consistent state after a crash and supports replication/backups via corresponding mechanisms.

WAL is **not a simple copy of table files**. WAL contains records describing changes at a level suitable for recovery and replay.

### 10.2. Commit and Durability

When a transaction commits, PostgreSQL writes a commit record to WAL. Under typical synchronous configuration, the server waits for WAL to be flushed to durable storage before confirming commit success to the client. Exact behavior depends on parameters such as `synchronous_commit`, `fsync`, replication configuration, and storage reliability.

If configuration reduces write waiting, there may be a window in which recently acknowledged transactions are lost during a severe system failure. Thus, data durability is the combined result of the DBMS, its configuration, and the storage hardware.

### 10.3. Checkpoint

A checkpoint is the process by which PostgreSQL ensures data pages modified before a certain point are written out to data files according to system rules, while establishing a recovery point that bounds how much WAL must be replayed after a crash.

Checkpoint does not mean “data is only written to disk at checkpoints”; the DBMS can write dirty pages at many different times. WAL still preserves ordering and recovery guarantees.

### 10.4. Data Files and WAL Have Different Roles

```mermaid
flowchart LR
    T["Transaction modifies tuple"]
    B["Shared buffer<br/>dirty page"]
    W["WAL record + commit record"]
    D["Data files<br/>heap / index pages"]
    R["Crash recovery<br/>replay required WAL"]
    T --> B
    T --> W
    W --> D
    B --> D
    W --> R
```

This simplified diagram illustrates the principle. Detailed physical write ordering involves multiple steps and depends on checkpoints, commits, fsync, and configuration.

### 10.5. WAL Does Not Replace Backups

WAL supports recovery and point-in-time recovery when combined with a base backup and proper WAL archiving. However, keeping only WAL without the required base backup is insufficient to restore an entire database.

A data protection plan should consider:

- Consistent base backups.
- Continuous WAL archiving if PITR is required.
- Periodic restore testing.
- Retention and separate backup storage locations.
- RPO/RTO targets.
- Encryption, access controls, and monitoring.

Do not arbitrarily copy a few relation files currently in use by the server and call that a valid backup.

---

## 11. Tablespaces and Storage Placement

### 11.1. What Is a Tablespace?

A tablespace is how PostgreSQL maps objects to a storage area on the filesystem. It allows administrators to distribute data across different storage locations according to capacity and policy.

Example creating a tablespace:

```sql
-- Requires appropriate privileges; the directory on the server must exist
-- and be owned by the OS account running PostgreSQL.
CREATE TABLESPACE fast_storage
LOCATION '/srv/postgresql/fast_storage';
```

Example creating a table in a tablespace:

```sql
CREATE TABLE shop.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
TABLESPACE fast_storage;
```

The path above is a Linux example; on Windows or in container/cloud environments, paths and OS permissions differ. Do not run `CREATE TABLESPACE` without ensuring the directory and proper permissions exist on the DBMS host.

### 11.2. A Tablespace Is Not a Separate Database

Multiple schemas and databases can use different tablespaces depending on configuration. A tablespace does not replace a schema, does not create a business namespace, and does not change logical relationships between tables.

### 11.3. Creating Objects and Moving Tablespaces

You can specify a tablespace when creating a table or index. PostgreSQL also supports moving certain relations to another tablespace with the appropriate command, for example:

```sql
ALTER TABLE shop.audit_events
SET TABLESPACE fast_storage;
```

Moving a relation can require locks and significant I/O because the DBMS must physically move the data. For large tables, plan capacity, duration, backups, and workload impact.

### 11.4. Putting Indexes Anywhere Does Not Automatically Make Them Faster

Placing indexes on a faster device can help I/O-bound workloads, but effectiveness depends on caching, queries, index size, selectivity, and interconnect bandwidth. If data already fits in cache, the difference between two devices may be negligible.

Tablespace design is an operational decision based on measurement, not a universal rule of “tables on slow disk, indexes on fast disk.”

---

## 12. Measuring Table and Index Size with SQL

PostgreSQL provides several size functions. Understand what each function measures before comparing results.

### 12.1. Main Relation Size

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('shop.orders'::regclass)
    ) AS main_relation_size;
```

`pg_relation_size` measures the main fork of a relation by default. It is not the total table size plus all indexes and TOAST.

### 12.2. Table Storage Size

```sql
SELECT
    pg_size_pretty(pg_table_size('shop.orders'::regclass))
        AS table_storage_size;
```

`pg_table_size` includes the table and associated auxiliary storage components such as TOAST and auxiliary forks, but excludes the table's regular indexes.

### 12.3. Index Size

```sql
SELECT
    pg_size_pretty(pg_indexes_size('shop.orders'::regclass))
        AS indexes_size;
```

This function measures the total size of indexes attached to the table.

### 12.4. Total Table Size

```sql
SELECT
    pg_size_pretty(pg_total_relation_size('shop.orders'::regclass))
        AS total_relation_size;
```

`pg_total_relation_size` includes table storage and associated indexes, useful for estimating the total space a table consumes.

### 12.5. Comparing Multiple Tables

```sql
SELECT
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_table_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
```

This query ranks tables by total size descending. `pg_stat_user_tables` lists user tables visible to current statistics; privileges, schemas, and statistics state affect the result set.

### 12.6. Estimating Page Count and Row Count

The `pg_class` catalog has fields such as `relpages` and `reltuples`:

```sql
SELECT
    c.oid::regclass AS relation_name,
    c.relpages,
    c.reltuples
FROM pg_class AS c
WHERE c.oid = 'shop.orders'::regclass;
```

These values are **statistical estimates**, not exact counters continuously updated after every operation. They are refreshed by statistical operations like `ANALYZE` and certain maintenance routines. Do not use `reltuples` instead of `COUNT(*)` when you need an exact row count for a query snapshot.

### 12.7. Checking File Path and Tablespace

```sql
SELECT
    c.oid::regclass AS relation_name,
    pg_relation_filepath(c.oid) AS relative_file_path,
    ts.spcname AS tablespace_name
FROM pg_class AS c
CROSS JOIN pg_database AS d
JOIN pg_tablespace AS ts
  ON ts.oid = COALESCE(NULLIF(c.reltablespace, 0), d.dattablespace)
WHERE c.oid = 'shop.orders'::regclass
  AND d.datname = current_database();
```

This query displays the relation file path and effective tablespace name. If a relation uses the database's default tablespace, `reltablespace` is 0 and the query resolves `dattablespace` for the current database. For special objects or partitions, identify the exact physical relation to inspect.

---

## 13. How Does DML Change Physical Storage?

### 13.1. INSERT

When inserting a row, PostgreSQL finds a page with sufficient space via free-space management mechanisms, or extends the relation with new pages when needed. A new tuple is created and associated indexes are updated.

Example:

```sql
INSERT INTO shop.orders(
    order_id, customer_id, created_at, status, total_vnd
)
VALUES (
    1001, 42, NOW(), 'OPEN', 250000
);
```

Logically the statement adds one row; physically it may allocate space on an existing page or a new page. Applications must not assume IDs or insertion order determine page placement.

### 13.2. UPDATE

`UPDATE` can create a new tuple version. If the updated values make the tuple larger, it may no longer fit on the old page; the DBMS can place the new version elsewhere. Indexes may also need updating depending on which columns changed and HOT eligibility.

Therefore, bulk updates can cause heap/index sizes to grow significantly before maintenance reclaims space.

### 13.3. DELETE

`DELETE` marks a tuple as no longer visible to eligible snapshots; it does not necessarily erase the tuple's bytes from the file immediately. Pages may retain dead tuple space until `VACUUM` processes them.

This is why running `DELETE FROM ...` on many rows does not immediately shrink file size proportionally.

### 13.4. TRUNCATE

`TRUNCATE` removes all rows from a table via a mechanism faster than row-by-row `DELETE` in many scenarios:

```sql
TRUNCATE TABLE shop.staging_events;
```

It has distinct locking and transaction semantics, and may be constrained by foreign keys or require `CASCADE` for referencing tables depending on the case. Do not use `TRUNCATE` instead of `DELETE` when row triggers/auditing are needed or when removing rows conditionally.

---

## 14. VACUUM, Bloat, and Data Reorganization

### 14.1. Why Is VACUUM Needed?

Because of MVCC, the heap can accumulate old or dead tuple versions after `UPDATE`/`DELETE`. `VACUUM` helps:

- Reclaim dead tuples once no snapshot needs them.
- Mark space as reusable.
- Update the visibility map.
- Guard against transaction ID wraparound through freeze processes.
- Mitigate certain impacts of stale data on queries and operations.

Autovacuum usually runs automatically based on thresholds and statistics; DBAs must monitor it so high-update tables do not accumulate excessive dead tuples.

### 14.2. VACUUM Does Not Mean Shrinking the File

```sql
VACUUM shop.orders;
```

Regular `VACUUM` primarily makes space inside the relation reusable. It does not necessarily return all free space to the operating system or immediately make the file smaller.

For example, after deleting many rows, pages may remain in the relation so future `INSERT`s can reuse them.

### 14.3. VACUUM FULL

```sql
VACUUM FULL shop.orders;
```

`VACUUM FULL` rewrites the table to reclaim space and usually makes the relation smaller, but requires a strong lock (`ACCESS EXCLUSIVE`), can block access, and needs additional temporary disk space during the rewrite. It is not a command to run routinely or casually on large production tables.

After a rewrite, `ctid` and physical tuple positions change. Indexes and related structures are handled according to PostgreSQL's rewrite mechanism.

### 14.4. CLUSTER

`CLUSTER` can rewrite a table in the order of a chosen index:

```sql
CLUSTER shop.orders USING idx_orders_customer_created;
```

This operation can help some workloads read rows clustered together by index key. However:

- It is a rewrite operation with significant locking requirements.
- Physical order is not strictly maintained across subsequent writes.
- It does not replace `ORDER BY` in SQL.
- Costs, temporary space, and system impact must be evaluated.

### 14.5. Monitoring Dead Tuples and Autovacuum

You can inspect statistics:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
```

`n_live_tup` and `n_dead_tup` are statistical estimates. They are useful for spotting trends, not for exact tuple counts at any given instant.

---

## 15. Heap Organization, Physical Order, and Partitioning

### 15.1. Heap Tables Are Not Automatically Sorted by Primary Key

PostgreSQL normally stores regular tables as heaps. A heap does not guarantee that tuples are placed in `PRIMARY KEY`, `created_at`, or `INSERT` order.

Even if a query happens to return rows ordered by ID in a test environment, without `ORDER BY` SQL still provides no ordering guarantee.

An index can help locate rows by key, but it does not turn a heap into a logically sorted list.

### 15.2. Partitioned Tables Have Multiple Physical Relations

```sql
CREATE TABLE shop.events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB
) PARTITION BY RANGE (occurred_at);

CREATE TABLE shop.events_2026_12
PARTITION OF shop.events
FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
```

The parent table `shop.events` is a partitioned table; actual data is stored in the partitions. Each partition is a relation with its own storage. When measuring size, inspect the physical partitions; measuring only the parent table will not reflect total data size.

Indexes on a partitioned table can have corresponding index structures on each partition, depending on how they are created and the PostgreSQL version.

### 15.3. Benefits and Costs of Partitioning

Partitioning can help:

- Eliminate irrelevant partitions in queries with matching predicates (*partition pruning*).
- Manage data by time or range.
- Drop/detach an old partition faster than row-by-row deletion in some scenarios.
- Distribute storage and maintenance by group.

However, partitioning increases the number of relations, indexes, and metadata to manage. Not every large table needs partitioning; the design must be driven by queries, retention policies, and actual administrative operations.

---

## 16. Backup, Recovery, and Safety at the Physical Layer

### 16.1. Why Must You Never Manually Edit Relation Files?

PostgreSQL files contain binary structures and internal metadata. Modifying bytes directly can corrupt:

- Page headers and checksums.
- Line pointers and tuple headers.
- Index pointers.
- Transaction visibility.
- WAL consistency.
- Catalog metadata and dependencies.

Even trying to “delete one row” by editing a file can corrupt the relation or database. All data modifications must go through SQL or supported administrative tools.

### 16.2. Logical Backup and Physical Backup

**Logical backup** exports objects and data in a logical format, such as with `pg_dump`. It is useful for migrations, selective restoration, and moving across compatible versions/architectures.

**Physical backup** copies the cluster's file structure through a consistent procedure, often combining a base backup with WAL when point-in-time recovery is needed. `pg_basebackup` is one PostgreSQL option.

The two backup types have different goals and limitations; they cannot fully replace each other in every plan.

### 16.3. Only a Restore Proves a Backup Works

The existence of a backup file does not prove recovery will succeed. You must:

1. Restore into an isolated test environment.
2. Verify databases, schemas, and objects.
3. Run sample business queries.
4. Verify constraints, indexes, permissions, and extensions.
5. Measure restore time against RTO.
6. Confirm recovered data meets the desired RPO target.

### 16.4. Storage and Encryption

Data at the physical layer may contain personal data, trade secrets, or credentials. Controls should cover:

- OS permissions on the data directory.
- Access controls on tablespaces and backups.
- Device/volume or backup encryption per policy.
- Connection encryption between clients and the DBMS.
- Encryption key management and rotation procedures.
- Secure deletion or expiration of backups per retention policy.
- Auditing of access and administrative actions.

Disk encryption does not replace SQL access control; SQL access control does not replace OS-level protection of files and backups.

---

## 17. A Workflow for Inspecting Table Storage in PostgreSQL

When a table grows large or queries slow down, you can inspect it systematically.

### Step 1 — Confirm the Logical Object

```sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    'shop.orders'::regclass AS relation_name;
```

Confirm the exact database and relation to avoid measuring a similarly named object in another schema.

### Step 2 — Check Component Sizes

```sql
SELECT
    pg_size_pretty(pg_relation_size('shop.orders'::regclass))
        AS main_fork,
    pg_size_pretty(pg_table_size('shop.orders'::regclass))
        AS table_with_toast_aux,
    pg_size_pretty(pg_indexes_size('shop.orders'::regclass))
        AS indexes,
    pg_size_pretty(pg_total_relation_size('shop.orders'::regclass))
        AS total;
```

Compare heap/table storage against indexes to see which part consumes the most space.

### Step 3 — Check Paths and Forks

```sql
SELECT
    pg_relation_filepath('shop.orders'::regclass) AS relation_path,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'main'))
        AS main_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'fsm'))
        AS fsm_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'vm'))
        AS vm_size;
```

This information is for inspection; do not manipulate the files directly at the returned path.

### Step 4 — Check Statistics and Dead Tuples

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE schemaname = 'shop'
  AND relname = 'orders';
```

If dead tuples are high, review write rate, autovacuum thresholds, long-running transactions, and maintenance status before deciding to run `VACUUM`.

### Step 5 — Inspect the Query Plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_vnd
FROM shop.orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Examine scan types, index conditions, estimated vs. actual row counts, and buffer hits/reads. Only then decide whether to add an index, rewrite the query, partition, or increase cache.

### Step 6 — Verify Changes After Maintenance

After `VACUUM`, `REINDEX`, `CLUSTER`, or a migration:

- Re-measure sizes.
- Re-run representative queries.
- Check for locks and application errors.
- Verify data and constraints.
- Document changes in operational runbooks.

Do not judge success solely by reduced file size; verify performance, correctness, and recoverability.

---

## 18. Common Misconceptions

| Misconception | Reality | Accurate Understanding |
| --- | --- | --- |
| A table always corresponds to one file | A relation can have multiple segments, forks, and TOAST | Distinguish logical tables from physical relations/files |
| An SQL row is always a single physical tuple | MVCC can retain multiple tuple versions | Logical rows and physical versions are different |
| Tables are stored ordered by PRIMARY KEY | Heaps do not guarantee physical key order | Use `ORDER BY` for result ordering |
| A DBMS page is a disk sector | DB pages, OS pages, and disk sectors are different layers | Do not equate the sizes of these units |
| UPDATE immediately overwrites the old tuple | Usually creates a new version under MVCC | Understand old/new tuples and `VACUUM` |
| DELETE shrinks the file immediately | Dead tuples must be cleaned; space can be reused | Distinguish internal reclamation from returning space to the OS |
| Regular VACUUM always shrinks files | Primarily makes space reusable internally | `VACUUM FULL` is a rewrite with locks and overhead |
| CTID is a durable ID | CTID is a physical location that can change | Use a primary key |
| Indexes contain the full row | Indexes usually store keys and heap references, depending on type | Read query plans and understand index-only scans |
| Index-only scan never reads the heap | Visibility map may require heap fetches | Check actual plans and heap fetches |
| `pg_relation_size` is total table size | Primarily measures the specified fork, defaulting to main | Compare `table_size`, `indexes_size`, and `total` |
| `shared read` always means an SSD read | OS cache may supply the page | Distinguish buffer reads from physical I/O |
| WAL is a backup of the table | WAL is a recovery/change log | Combine base backups and WAL per strategy |
| Having a backup file guarantees restore works | Backups can be corrupt or missing WAL | Test restores periodically |
| Tablespaces are schemas/databases | Tablespaces are logical storage locations | Distinguish namespaces from storage placement |
| A partitioned parent table holds all data | Partitions store separate physical relations | Measure all partitions |
| Relation files can be edited with a hex editor | Can corrupt pages, indexes, and WAL consistency | Use only supported SQL/admin tools |

## 19. Practice Exercises

The following exercises use PostgreSQL and the concepts in this lesson.

### Exercise 1 — Distinguishing Logical and Physical

A table `customers(customer_id, full_name, email)` has 1 million rows.

**Question:** Must a logical table be a single file? What storage components might it include?

**Hint:** No. In PostgreSQL there is a heap relation with multiple pages/segments, separate indexes, possibly a TOAST relation, and auxiliary forks.

### Exercise 2 — Estimating Page Count

PostgreSQL returns `8192` for `SHOW block_size`. A relation's main fork is 8 MiB.

**Task:** Estimate the number of main fork pages assuming the size divides evenly by block size.

**Hint:** `8 MiB = 8 × 1024 × 1024 bytes`; dividing by 8192 bytes/page yields **1024 pages**. This is the physical page count for the main fork size, not the row count.

### Exercise 3 — Why Does CTID Change?

A row has `ctid = (12,4)`. After an `UPDATE`, a query shows `ctid = (12,7)`.

**Question:** Can we conclude the logical row changed its ID? Why shouldn't CTID be used as a foreign key?

**Hint:** No. CTID locates a physical tuple version. `UPDATE` can create a new tuple; CTID is unstable and is not a business key.

### Exercise 4 — UPDATE and Storage Size

A table receives frequent status updates. Heap size grows even though the logical row count barely changes.

**Question:** Explain this using MVCC and state the role of `VACUUM`.

**Hint:** `UPDATE` creates new versions; old versions remain while snapshots need them. `VACUUM` reclaims dead tuples when safe and allows space reuse.

### Exercise 5 — Choosing a Size Function

You want to know the total space a table consumes, including indexes and TOAST.

**Task:** Choose the appropriate PostgreSQL function among `pg_relation_size`, `pg_table_size`, `pg_indexes_size`, and `pg_total_relation_size`.

**Hint:** Use `pg_total_relation_size`. The remaining functions can be used to break down individual components.

### Exercise 6 — Pages Are Not Rows

A table has 50,000 rows and an 8 KiB page size.

**Question:** Can you divide 50,000 by a fixed constant to find the exact page count?

**Hint:** No, not without knowing actual tuple sizes, headers, NULL bitmaps, alignment, TOAST usage, free space, and tuple versions.

### Exercise 7 — Main Fork and Indexes

A table has a 500 MiB main fork and 900 MiB of indexes.

**Question:** Why can total index size exceed the heap? What should be checked before dropping an index?

**Hint:** Indexes are separate storage relations and can be larger than the heap. Check the workload, query plans, uniqueness/constraint dependencies, and purpose of each index before removing any.

### Exercise 8 — Shared Buffers

`EXPLAIN (ANALYZE, BUFFERS)` reports `shared read=100`.

**Question:** Can we state for certain that the SSD performed exactly 100 physical page reads?

**Hint:** No. That is the number of blocks PostgreSQL had to read into shared buffers; the OS cache may have served them without touching the storage device.

### Exercise 9 — VACUUM and VACUUM FULL

After deleting 70% of rows, the file size does not shrink. The operations team proposes running `VACUUM FULL` immediately during peak hours.

**Question:** Explain why the file has not shrunk and the risks of `VACUUM FULL`.

**Hint:** `VACUUM` generally enables internal space reuse without necessarily returning file space to the OS. `VACUUM FULL` rewrites the table, takes an `ACCESS EXCLUSIVE` lock, and can block workloads; it requires planning.

### Exercise 10 — TOAST

A table stores large `JSONB` documents, and list queries only need IDs and statuses.

**Question:** How might the `JSONB` values be stored? Should TOAST be measured separately?

**Hint:** PostgreSQL may compress them or store them out-of-line in a TOAST relation. `pg_table_size`/`pg_total_relation_size` account for related storage; measuring only the main fork may miss it.

### Exercise 11 — Tablespaces

A team wants to move an audit table to a different volume.

**Task:** Explain tablespaces and list what should be verified before creating/moving one.

**Hint:** A tablespace maps objects to a storage location; check server paths, OS permissions, disk space, I/O, backups, locks, and recoverability.

### Exercise 12 — Partitioned Tables

A parent table `events` is partitioned monthly into 12 partitions. Size functions on the parent table return a small result.

**Question:** Why? Which objects need to be measured?

**Hint:** The partitioned parent table does not store tuples like a partition; data resides in the child relations. Measure each partition and its corresponding indexes, then sum them.

### Exercise 13 — WAL and Backups

An organization retains only WAL files without any base backups.

**Question:** Is this enough to restore the cluster? What else is needed?

**Hint:** No. You need a valid base backup and a continuous WAL stream covering the desired recovery range, along with a tested restore procedure.

### Exercise 14 — Reading a Plan

A query has an `Index Scan` with `shared hit=500` and `shared read=5`.

**Question:** How do you interpret the two buffer counts? Can you conclude the query did not touch disk?

**Hint:** 500 pages were found in shared buffers; 5 pages were read into shared buffers. You cannot draw an absolute conclusion about physical disk I/O due to OS caching and storage layers.

---

## 20. Checklist for Inspecting Physical Storage

| Question | Evidence to Collect |
| --- | --- |
| Are you measuring the right database/schema/relation? | Full name and OID/`regclass` |
| Is this a heap, index, or partition? | Relation kind and catalog metadata |
| What is the DBMS block size? | `SHOW block_size` |
| How large is the main fork? | `pg_relation_size` |
| How much space do TOAST and auxiliary forks use? | `pg_table_size`, fork measurements, and related catalogs |
| How much space do indexes consume? | `pg_indexes_size` and list of indexes |
| What is the total relation size? | `pg_total_relation_size` |
| Are there many dead tuples? | Dead tuple statistics, autovacuum history, and workload |
| How are queries using the heap/indexes? | `EXPLAIN (ANALYZE, BUFFERS)` |
| Are many pages read, or is cache hit rate good? | Buffer metrics and OS/storage observations |
| Does the table use TOAST or partitioning? | Metadata and child relations |
| Do tablespaces and filesystems have enough space? | Catalogs and OS monitoring |
| Do WAL/backups meet RPO/RTO? | Backup policy, WAL archiving, and restore tests |
| Does a change require a rewrite or locks? | DDL plan and testing at representative scale |
| Can you recover after maintenance operations? | Backups and restore drills |

## 21. Key Takeaways

- **A table is a logical model; files, pages, and tuples are how the DBMS organizes storage physically.** A single table is not necessarily one file, and a single logical row can have multiple physical versions.
- **Pages/blocks are the DBMS storage management unit.** PostgreSQL typically uses 8 KiB blocks by default build configuration, though this should be verified on the target system.
- **Heap pages have headers, line pointers, free space, and tuple data.** Index pages and other relation types have their own structures.
- **MVCC creates and manages multiple tuple versions.** `VACUUM` reclaims dead versions when safe; regular `VACUUM` does not automatically shrink files.
- **TOAST handles oversized values; indexes, FSM, VM, and other forks are auxiliary storage components.**
- **WAL, data files, and buffer caches serve different roles.** WAL supports durability/recovery, data files hold pages, and buffer caches reduce I/O.
- **Do not manually edit internal files.** Use SQL, catalogs, backup/restore, and supported administrative tools.
- **Measure before optimizing.** Combine `pg_relation_size`, `pg_table_size`, `pg_indexes_size`, `pg_total_relation_size`, statistics, and `EXPLAIN (ANALYZE, BUFFERS)` to understand storage usage and query behavior.

Understanding the path from **logical tables to files, data pages, and physical records** helps connect the relational model and SQL with indexing, transactions, concurrency, storage, backups, and DBMS operations. This forms the foundation for informed data design and optimization decisions in **DATABASE_FUNDAMENTALS**.
