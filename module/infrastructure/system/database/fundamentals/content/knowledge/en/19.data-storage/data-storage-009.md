# Boundaries Between General Storage Models and DBMS-Specific Details

> **Chapter:** Data Storage  
> **Module:** DATABASE_FUNDAMENTALS

When designing an online learning system, a team can describe data at a general level: students have unique IDs, courses have many enrollments, and each enrollment belongs to one student and one course. This model makes sense whether the system runs on PostgreSQL, MySQL, SQL Server, Oracle Database, or SQLite.

During implementation, however, the team must pick concrete details: exact data types, indexes, partitioning strategies, page sizes, transaction logging, backup tools, and recovery procedures. Those choices **are not identical across database management systems**.

That is the boundary to understand: **the general storage model describes the data and guarantees an application requires; DBMS-specific details describe how a particular product organizes, stores, protects, and retrieves data to uphold those guarantees**. The general model aids design and communication; it is not an exact blueprint of how bytes sit on disk.

This lesson belongs to the `DATABASE_FUNDAMENTALS` module, connecting relational and non-relational models, table structures, keys and constraints, SQL, transactions, indexing, integrations, and data warehouse operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the logical data model, conceptual storage model, and physical organization of a DBMS.
2. Explain why the same table model can be implemented using different page, file, index, and log structures.
3. Identify portable concepts such as rows, columns, keys, constraints, transactions, and indexes while pinpointing product-specific details.
4. Describe conceptually the path of read/write operations from an application through the DBMS to memory and storage devices.
5. Compare representative storage differences across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle Database, and SQLite.
6. Distinguish row-oriented vs. column-oriented storage, indexes, partitioning, buffers, transaction logs, replicas, and backups.
7. Design data schemas with reasonable portability while leveraging DBMS-specific capabilities when justified.
8. Evaluate the risks of assuming a physical detail or feature of one DBMS applies universally to all others.

## 1. The Boundary Between General Models and Specific Implementations

### 1.1. The General Model Answers What the Business Needs to Store

A logical data model describes entities and relationships meaningful to the application. For example, an online learning system has:

- **Student:** identified by `student_id`.
- **Course:** identified by `course_id`.
- **Enrollment:** links a student to a course.
- **Constraints:** student emails are unique; a student cannot enroll in the same course twice; foreign keys must reference existing rows.

This model does not yet decide whether data lives in one file or many, how many bytes make up a page, whether indexes use B-trees or another structure, or how the DBMS writes logs.

### 1.2. The DBMS Decides How to Implement the Model

Once a DBMS is chosen, the logical model maps to structures supported by that product. For example:

- Logical “integer identifier” types map to concrete product types.
- A primary key may organize a clustered index or use a separate index depending on the DBMS.
- Indexes can be B-tree, hash, bitmap, inverted, or specialized structures.
- Data can be stored in heaps, clustered tables, segments, or B-trees.
- Transactions can rely on MVCC, undo records, transaction logs, or hybrid mechanisms.
- Crash recovery can use WAL, redo logs, undo logs, rollback journals, or other formats.

These choices shape performance, disk usage, maintenance, backups, and how applications handle errors.

### 1.3. Three Layers to Separate

```mermaid
flowchart TB
    A["Business / logical model\nStudent, Course, Enrollment"]
    B["DBMS data model\nTables, columns, types, keys, constraints"]
    C["Physical storage organization\nPages, files, indexes, logs, buffers"]
    D["Infrastructure\nOS, filesystem, storage devices"]
    A --> B --> C --> D
```

- **Logical layer:** describes what data means and which invariants must hold.
- **DBMS implementation layer:** describes objects and features offered by the product.
- **Physical/infrastructure layer:** describes how bytes are organized, written, read, and protected on the runtime environment.

An application can keep its logical model stable when switching DBMSs, while implementation and operational layers usually require adjustment.

## 2. Three-Schema Architecture and Data Independence

A classic database abstraction is the three-level architecture:

- **External level:** specific data views needed by individual users or applications.
- **Conceptual level:** the unified logical model of entities and relationships.
- **Internal level:** how the DBMS organizes storage and access paths.

```mermaid
flowchart TB
    U1["Student app"]
    U2["Reporting"]
    U3["Enrollment service"]
    E1["Student view / API"]
    E2["Reporting view"]
    E3["Enrollment write interface"]
    C["General logical model\nStudent - Course - Enrollment"]
    I["DBMS physical model\nPages, indexes, files, logs"]
    U1 --> E1
    U2 --> E2
    U3 --> E3
    E1 --> C
    E2 --> C
    E3 --> C
    C --> I
```

**Logical data independence** is the ability to modify parts of the logical model with minimal disruption to external views, given suitable mapping layers. **Physical data independence** is the ability to change physical storage organization without rewriting the logical model or corresponding application logic.

For instance, adding an index on `enrollments(course_id)` can change how the DBMS accesses data without changing the logical schema or application SQL. This is a practical example of physical data independence.

However, independence is not absolute:

- Changing column types or semantics can force application changes.
- Changing partitioning can affect query plans and administration.
- Using proprietary DBMS syntax reduces portability.
- Changing permissions or collations can alter application behavior.
- Migrating data across systems may require type mapping, conversion, and testing.

## 3. Portable Storage Concepts

Several concepts remain valid at the general level even when implementations differ.

| Concept | General Meaning | Details That May Depend on DBMS |
|---|---|---|
| **Table / collection** | Structured group of data in the chosen model | Physical organization, storage engine, size limits |
| **Row / record** | A single entity or data event | Encoding, headers, placement, physical versions |
| **Column / attribute** | Named value with a data type | Concrete types, length limits, encoding, compression |
| **Primary key** | Unique row identifier in the relational model | May be a clustered index, unique index, or other structure |
| **Foreign key** | Referential integrity constraint across tables | Syntax, cascade behavior, engine support/limits |
| **Index** | Auxiliary structure speeding up data lookup | Index types, algorithms, storage order, maintenance |
| **Transaction** | Group of operations managed atomically | Locking, MVCC, logging, isolation, transactional DDL |
| **Partitioning** | Splitting data into parts by rules | Syntax, partition types, pruning, limits |
| **Backup** | Copy used to restore data | Tools, formats, scope, consistency strategies |

General concepts help specify requirements. During implementation, always verify **whether the target DBMS supports the exact behavior required**.

### 3.1. The Relational Model Does Not Imply One Physical Storage Layout

A relational table has rows and columns logically. That does not force the DBMS to store every row contiguously in one file region, nor keep all columns together in a single file.

A DBMS can:

- Store rows in data pages with separate secondary indexes.
- Organize tables around a clustered index.
- Store data across segments/tablespaces.
- Use columnar layouts for specific objects or workloads.
- Span data across multiple files or storage devices.
- Compress values and move oversized attributes out-of-line.

**Rows and columns are logical constructs**; byte layout is a physical decision.

### 3.2. Non-Relational Models Also Have Diverse Implementations

A document database may store JSON/BSON documents; a key-value store may store key-value pairs; a wide-column store may organize by partition key and clustering key; a graph database may store nodes and edges in specialized structures.

Do not assume all NoSQL systems store JSON, lack transactions, or lack schemas. Each product defines its own data model, indexing, transactions, partitioning, and constraints.

## 4. From SQL Statement to Physical Data

When an application sends an SQL statement, the DBMS does not simply scan a file start-to-finish. A general execution path looks like:

1. **Receive statement:** driver sends SQL and parameters over a connection.
2. **Parse and validate:** DBMS checks syntax, objects, types, and privileges.
3. **Plan:** optimizer selects access paths, joins, filters, and sorts.
4. **Execute:** executor requests data from the storage manager.
5. **Buffer:** requested data may already sit in memory caches; if not, the DBMS reads from storage.
6. **Transaction processing:** enforces locking/MVCC and isolation rules.
7. **Write changes:** updates pages/buffers and writes recovery metadata per DBMS design.
8. **Commit:** acknowledges the transaction per configured durability guarantees.
9. **Return results:** streams result rows or success/error status back to the application.

```mermaid
flowchart TD
    A["Application / Driver"]
    B["Parser, permissions, and optimizer"]
    C["Executor"]
    D["Buffer / Cache"]
    E["Storage manager"]
    F["Data files / Pages / Indexes"]
    G["Transaction log / Recovery"]
    H["Results / Commit"]
    A --> B --> C --> D
    D <--> E
    E <--> F
    E <--> G
    G --> H
    D --> H
```

This is a conceptual model. Exact execution order, page writes, logging, and commit handling vary by DBMS and configuration.

## 5. Pages, Blocks, Files, and Storage Areas

### 5.1. Why Do DBMSs Use Pages/Blocks?

Storage devices typically read and write in block units. DBMSs organize data into **pages** or equivalent units to manage I/O, free space, indexes, and updates.

A conceptual page may hold:

- A page header.
- A directory or slot array for records.
- Row data or index entries.
- Free space for inserts/updates.
- Versioning or space-management metadata depending on product.

```mermaid
flowchart TB
    P["A data page (illustrative)"]
    P --> H["Page header"]
    P --> S["Directory / slots"]
    P --> R1["Record A"]
    P --> R2["Record B"]
    P --> F["Free space"]
```

This diagram is not a universal binary format. Header offsets, slots, records, checksums, visibility maps, and free-space maps differ by DBMS.

### 5.2. Page Size Is Not a Universal Constant

Never assume all DBMSs use the same page size. PostgreSQL commonly uses 8 KiB pages in standard builds; SQL Server uses 8 KiB pages; InnoDB defaults to 16 KiB pages while allowing instance-level configuration at initialization; Oracle block size is chosen at database creation and can support multiple block sizes; SQLite page sizes have version/database-dependent defaults and configurable options.

These sizes are **product/configuration characteristics**, not properties of the relational model. When designing applications, focus on row widths, query patterns, indexes, and measured performance rather than assuming a specific page size.

### 5.3. Files, Tablespaces, Segments, and Database Files

Similar-sounding terms are not strict synonyms:

- **File:** an OS file or file object managed by the DBMS.
- **Tablespace:** a logical storage grouping in some DBMSs that can map to one or more files.
- **Segment:** the storage allocation for an object or object partition in some DBMSs.
- **Database file:** a DBMS-managed data file that may hold multiple pages/objects.

PostgreSQL, MySQL, SQL Server, and Oracle map databases, tablespaces/filegroups/datafiles, relations, and files differently. SQLite typically stores an entire database in one main file alongside auxiliary journal/WAL files. **Never treat these terms as interchangeable across DBMSs.**

## 6. Row-Oriented and Column-Oriented Storage

### 6.1. Row-Oriented Storage

In row-oriented storage, attribute values of a single record are stored close together. This suits transactional workloads reading or updating individual rows or a handful of rows across many columns.

Example enrollment record:

```text
enrollment_id | student_id | course_id | status | enrolled_at
1001          | 101        | 501       | ACTIVE | 2026-12-01
```

When fetching full details of one enrollment, row layout is typically advantageous because related attributes are accessed together.

### 6.2. Column-Oriented Storage

In column-oriented storage, values of the same column across rows are grouped together. When analyzing millions of rows needing only `course_id`, `status`, and `fee_vnd`, the engine avoids reading unrelated columns and leverages type-specific compression.

Example analytical query:

```sql
SELECT course_id, COUNT(*), SUM(fee_vnd)
FROM enrollments
WHERE status = 'COMPLETED'
GROUP BY course_id;
```

For analytical workloads, columnar layout can lower I/O and accelerate vectorized execution. Conversely, writing single rows or updating frequently can require different mechanisms and costs.

### 6.3. Comparison

| Characteristic | Row-Oriented | Column-Oriented |
|---|---|---|
| Organization | Values of one row stored together | Values of the same column grouped together |
| Suited for | OLTP, reading/writing specific records | OLAP, scanning/aggregating many rows |
| Fetching full rows | Usually advantageous | May need to read multiple column regions |
| Few columns across many rows | May read unneeded column data | Can reduce I/O |
| Compression | Page/row compression | Often benefits from repeated values and uniform column types |
| Row-by-row updates | Usually more natural | Engine-dependent; can involve extra complexity |

Do not claim “row stores are only for OLTP” or “column stores are only for OLAP.” Many DBMSs offer hybrid features, columnstore indexes, or dual-format engines.

### 6.4. OLTP and OLAP

- **OLTP:** many small transactions, record reads/writes, strict consistency, low latency.
- **OLAP:** analytical queries, scanning huge row counts, aggregations, reading relatively few columns.

A system may use a row-oriented relational DBMS for the application and a columnar data warehouse for analytics. Data moves via ETL/ELT or CDC, with distinct freshness, access control, and operational policies for each system.

## 7. Buffers and I/O: Data Is Not Always Read Directly from Disk

DBMSs typically use a **buffer pool/cache** to keep hot data and index pages in memory. When a query needs a page:

- If cached, the DBMS reads from memory.
- If absent, the DBMS asks the storage layer to read the page.
- On updates, buffered pages become dirty and flush to storage per engine mechanics.
- Recovery logs may need durable persistence under the write-ahead rule before corresponding data pages flush.

A query running faster on its second execution may simply reflect warm caching rather than an index or storage layout improvement.

### 7.1. DBMS Cache and OS Cache

Depending on the product, data can be cached across multiple tiers:

- DBMS-managed buffer pool.
- Operating system page cache.
- Storage controller or drive caches.
- Application/CDN caches for data fetched out of the DBMS.

Each cache tier has its own eviction policies and limits. When benchmarking, distinguish cold caches from warm caches and never drop caches on shared systems just to run tests.

### 7.2. Dirty Pages and Checkpoints

After updates, a DBMS may defer flushing modified pages to data files. Instead, it writes recovery logs and flushes dirty pages on schedules or under memory pressure. **Checkpoints** bound crash recovery work and synchronize storage state per DBMS design.

Never interpret a checkpoint as “committing all uncommitted transactions.” Commits and checkpoints are separate concepts.

## 8. Transaction Logs, Recovery, and Durability

### 8.1. General Guarantees

A transactional DBMS needs recovery mechanisms so crashes never expose half-written states while protecting committed transactions per configured durability.

Conceptually, systems need to:

- Log enough info to reconstruct changes.
- Distinguish committed from uncommitted transactions.
- Restore a consistent state after crashes.
- Handle data pages not yet flushed to storage.
- Integrate with backup/restore and log shipping or replication when used.

### 8.2. WAL, Redo, and Undo Are Not One Name

**Write-ahead logging (WAL)** is the principle of persisting logs before flushing corresponding data pages to durable storage. Many DBMSs use logs for recovery, yet log internals differ.

| Concept | General Meaning |
|---|---|
| **WAL** | Persisting log records before writing related data pages |
| **Redo** | Reapplying required changes during recovery |
| **Undo** | Reverting uncommitted changes or reconstructing older versions per DBMS design |
| **Checkpoint** | Milestone aiding log management and recovery bounds |
| **Commit record** | Log record marking a transaction as confirmed |

A DBMS may combine redo and undo in engine-specific ways; not every product uses the same terms or log formats.

### 8.3. Differences Across DBMSs

- PostgreSQL uses **WAL** to support crash recovery and replication.
- MySQL/InnoDB uses **redo logs** and **undo logs**, plus a doublewrite buffer depending on configuration/version.
- SQL Server uses a **transaction log** for rollbacks and recovery.
- Oracle Database uses **redo logs** and **undo data**.
- SQLite uses a **rollback journal** or **WAL mode** depending on settings.

You cannot copy log file paths, sizing formulas, or recovery procedures directly from one product to another.

### 8.4. Durability Depends on Configuration

Commit returning success usually means the DBMS satisfied its configured durability contract. Actual protection against power loss, drive failure, or node loss depends on:

- Synchronous log flush settings.
- Device write caches and genuine flush compliance.
- Synchronous vs. asynchronous replication.
- Cloud persistent storage guarantees.
- Tested backup and restore procedures.

**Replication does not replace backups.** Accidental deletes or ransomware encryption replicate to replicas; versioned backups with retention allow restoring to an earlier safe point.

## 9. Indexes Are DBMS-Dependent Storage Structures

In general, an **index** is an auxiliary structure letting the DBMS locate rows without scanning everything. Index types, key encoding, pointers, paging, and maintenance vary.

### 9.1. B-Trees and Other Index Types

B-tree/B+ tree indexes suit equality, range, and ordered queries. However, not every index is a B-tree:

- **Hash:** supports certain equality lookups.
- **Bitmap:** suits some low-cardinality analytical workloads.
- **GiST/GIN/BRIN:** PostgreSQL index types tailored to specialized data types and queries.
- **Columnstore indexes:** columnar data organization in SQL Server.
- **Full-text/spatial indexes:** support text search or geometric/spatial queries.

Availability and naming depend on the DBMS.

### 9.2. A Primary Key Is Not Always a Clustered Index

Some DBMSs physically organize table rows around the primary key or a clustered index; others store heaps with separate indexes. Examples:

- InnoDB organizes tables as a clustered index around the primary key (when defined), and secondary indexes carry the primary key as row locator.
- SQL Server allows tables with or without a clustered index; a clustered index determines how rows are organized by key.
- PostgreSQL separates heap tables from indexes; declaring a primary key creates a unique index without turning the heap into a clustered table.

This difference impacts index sizes, access paths, updates, and performance. **Never infer from the `PRIMARY KEY` keyword that every DBMS lays out rows the same way.**

### 9.3. Indexes Speed Up Reads at a Cost

Every index can increase:

- Disk space consumption.
- `INSERT`/`UPDATE`/`DELETE` work.
- Maintenance overhead such as vacuuming, rebuilding, or reorganizing depending on DBMS.
- Fragmentation or bloat under heavy churn.
- Backup and restore duration.

Create indexes only based on measured queries and real workloads. Indexes are neither backups nor substitutes for integrity constraints.

## 10. Partitioning and Data Distribution

**Partitioning** divides a logical table into parts according to a rule, such as date, region, or key hash. At the application level, users query one logical table; the DBMS restricts access to relevant partitions when partition pruning applies.

Example monthly partitioning:

```text
enrollments
├── enrollments_2026_11
├── enrollments_2026_12
└── enrollments_2027_01
```

Potential benefits:

- Scanning less data when queries filter on the partition key.
- Easier archival or expiration of old periods.
- Managing indexes and maintenance per partition.
- Placing partitions across storage tiers in supported systems.

However, partitioning does not speed up every query automatically. Queries without filters on the partition key may still touch many partitions. Too many tiny partitions also increase metadata and management overhead.

### 10.1. Partitioning Differs from Sharding

- **Partitioning:** splits data within one table/database or single DBMS instance per product features.
- **Sharding:** distributes data across multiple independent nodes/databases, usually requiring a routing layer or distribution logic.

Products differ in terminology and native support. Sharding typically increases complexity around distributed transactions, cross-shard joins, rebalancing, and operations.

## 11. Representative Storage Differences Across DBMSs

The table below is a high-level map, not exhaustive documentation for every configuration or version.

| DBMS | Typical Data Organization | Typical Logs / Recovery | Key Notes |
|---|---|---|---|
| **PostgreSQL** | Heap relations, pages, separate indexes; tablespaces and partitioning | WAL, MVCC, and `VACUUM` | Primary keys create unique indexes; heaps are not auto-sorted by PK |
| **MySQL/InnoDB** | Clustered index, typically by primary key; pages and tablespaces | Redo log, undo log, doublewrite per config | Secondary indexes store the primary key; storage engine governs behavior |
| **SQL Server** | Data files, pages, extents; heaps or clustered indexes; rowstore/columnstore | Transaction log, checkpoints, recovery models | Filegroups and recovery models shape storage and recovery administration |
| **Oracle Database** | Data blocks, extents, segments, tablespaces, datafiles | Redo logs, undo data, control files | Schemas tie to users; block sizes and tablespaces have rich settings |
| **SQLite** | Database file, B-tree pages, table/index B-trees | Rollback journal or WAL mode | Embedded in-process; writer concurrency model differs from server DBMSs |

### 11.1. PostgreSQL

PostgreSQL stores regular tables in **heap relations** organized into pages. Indexes are separate relations. Declaring a primary key creates a constraint backed by a unique index without physically sorting the heap by primary key.

PostgreSQL uses **MVCC** for row versioning and **WAL** for recovery. Old row versions require `VACUUM` to reclaim space for reuse. Consequently, “deleting a row” in SQL does not mean its bytes vanish immediately from disk files.

### 11.2. MySQL with InnoDB

InnoDB typically organizes tables around a **clustered index**, usually the primary key. Secondary indexes store the secondary key alongside the primary key to locate rows. Thus, primary key choices directly affect secondary index sizes and lookup efficiency.

InnoDB uses redo/undo logs and tablespace/page management. Never transfer PostgreSQL heap/index assumptions directly onto InnoDB.

### 11.3. SQL Server

SQL Server uses data files organized into pages and extents; tables can be heaps or clustered-index tables. SQL Server also offers rowstore and columnstore indexes for distinct workloads. Its transaction log is central to recovery, and recovery models govern log backup and truncation strategies.

### 11.4. Oracle Database

Oracle organizes storage via data blocks, extents, segments, tablespaces, and datafiles. Redo logs and undo data provide crash recovery and read consistency. Schemas align with users, while physical segment/tablespace layout remains a separate layer from logical namespaces.

### 11.5. SQLite

SQLite typically stores an entire database in a single file using B-tree pages for tables and indexes, with either a rollback journal or WAL mode. SQLite fits embedded and local applications well; its locking and single-writer concurrency model differs markedly from server DBMSs like PostgreSQL or SQL Server.

## 12. Data Types, Encodings, and Collations Also Sit at This Boundary

A logical model may state “student name is a Unicode string,” yet each DBMS defines concrete data types, limits, encodings, and comparison rules.

### 12.1. Same Logical Meaning, Different Concrete Types

| Logical Meaning | Implementation Examples |
|---|---|
| Integer identifier | `INTEGER`, `BIGINT`, `IDENTITY`, `SERIAL`, or engine-specific generators |
| Currency / money | `DECIMAL`/`NUMERIC` with explicit precision and scale |
| Absolute point in time | `TIMESTAMP WITH TIME ZONE`, equivalents, or explicit UTC conventions |
| Unicode string | `VARCHAR`, `NVARCHAR`, `TEXT`, or DBMS text types |
| Binary data | `BLOB`, `BYTEA`, `VARBINARY`, or equivalents |
| JSON data | `JSON`/`JSONB` types or validated text storage |

Never rely solely on type names. Verify numeric precision, rounding rules, length limits, `NULL` behavior, timezone semantics, encodings, and comparison behavior.

### 12.2. Collations Affect Comparisons and Sorting

Collations govern string comparison and sorting, affecting case sensitivity, accents, locale ordering, and uniqueness rules. Two DBMSs or two collations can produce different results on identical strings.

For example, whether email addresses are case-insensitive is a business rule to model explicitly. Never assume every DBMS normalizes or compares strings identically.

### 12.3. Dates, Times, and Timezones

A temporal field may represent:

- A calendar date without time.
- An absolute instant in time.
- A local wall-clock time in a timezone.
- A server-clock creation timestamp.

Applications must enforce consistent storage, conversion, and display conventions. Even the type name `TIMESTAMP` carries different semantics across DBMSs; check product docs and test timezone conversions.

## 13. Backup, Restore, Replication, and Archival

These four storage-related concepts address different goals.

| Concept | Purpose | Does Not Replace |
|---|---|---|
| **Backup** | Maintains copies to restore data at a milestone or per policy | Replication |
| **Restore** | Recovers from backups/logs to a target state | Testing backups |
| **Replication** | Keeps live copies on other nodes/systems for HA or read scaling | Independent backups |
| **Archive** | Retains long-term historical data for access/compliance policies | Immediate operational recovery |

### 13.1. Backups Must Be Restorable

A backup file created without error does not prove recoverability. Periodically test restores, measure durations, and validate data.

Critical questions:

- Is the backup transactionally consistent?
- Are logs required for point-in-time recovery?
- Is the backup stored in a separate failure domain from the source database?
- Who holds privileges to delete or encrypt backups?
- What are the RTO and RPO targets?
- Are restores re-tested after DBMS upgrades or migrations?

### 13.2. Replication Is Not a Historical Backup

If a user accidentally drops a table, replicas apply that drop almost immediately. Replicas assist high availability and read scaling, yet do not automatically retain clean history to undo mistakes.

### 13.3. Mechanisms Differ Across DBMSs

PostgreSQL provides physical/logical replication and WAL archiving; MySQL uses binary logs and replication; SQL Server offers Always On Availability Groups and log shipping; Oracle provides Data Guard; SQLite provides a backup API and journal/WAL-aware file copying. Features, limits, and licensing differ across products.

## 14. Portable Design: What Should Stay Common vs. Specific?

The realistic goal is not forcing every DBMS to behave identically. The goal is **keeping the business data contract stable while isolating DBMS-specific implementation decisions**.

### 14.1. Keep in the Common Layer

- Entities, relationships, and attribute meanings.
- Business keys and identification rules.
- Core invariants: unique emails, non-negative quantities, valid foreign keys.
- Currency, timezone, and unit-of-measure conventions.
- Business transaction boundaries.
- Query contracts and required application outputs.
- Retention and recovery policies.

### 14.2. Isolate in the DBMS-Specific Layer

- Auto-generated key mechanisms.
- Index, partition, and storage parameter syntax.
- Tablespaces/filegroups and filesystem paths.
- Page, compression, fillfactor, and autovacuum settings.
- Log modes (WAL/redo/undo) and checkpoint tuning.
- Online index builds or minimally locking DDL syntax.
- Backup, restore, replication, and monitoring tooling.
- Query hints, optimizer settings, and system catalog queries.

### 14.3. Use a Capability Matrix

Before migrating DBMSs or supporting multiple engines, build a capability matrix:

| Requirement | PostgreSQL | MySQL/InnoDB | SQL Server | SQLite |
|---|---|---|---|---|
| Required FKs and CHECKs | Verify version/config | Verify engine/version | Verify features | Verify version and pragmas |
| Multi-table transactions | Yes for transactional tables | InnoDB | Yes | Yes, with single-writer limit |
| Row-level locking | Row locks + MVCC | InnoDB row/index locks | Adaptive lock granularity | Coarser locking, single writer |
| Partial indexes | Yes | No direct universal equivalent | Filtered indexes | Supported in modern versions |
| JSON indexing | `JSON`/`JSONB` + suitable indexes | `JSON` type + feature-specific indexes | JSON + design-specific indexing | JSON via extensions/built-in features |
| Online index operations | Depends on index type/command | Depends on engine/command | Depends on edition/command | Not the same online server-DB model |

A simple “yes” or “no” is insufficient; record **version, edition, storage engine, configuration, and exact semantics**. A capability matrix surfaces gaps early where general models do not map one-to-one.

## 15. Optimize Storage Based on Workload, Not Feature Names

Before picking indexes, partitions, compression, or row/column stores, profile the workload:

1. Read/write ratio.
2. Table size and growth rate.
3. Single-row lookups vs. multi-million-row scans.
4. Update and delete frequency.
5. Target read/write latency.
6. Retention periods and recovery targets.
7. Concurrency and connection counts.
8. Storage cost, IOPS, and throughput.
9. Operational, monitoring, and team expertise.

### 15.1. Measure Instead of Guessing

A practical plan:

- Capture p50/p95/p99 query latencies.
- Use DBMS `EXPLAIN`/actual execution plans.
- Monitor cache hits, I/O, lock waits, and transaction age.
- Measure table, index, and log growth.
- Load-test with representative datasets.
- Measure backup, restore, and migration durations too.

Buzzwords like “columnstore,” “clustered index,” or “partitioning” prove nothing on their own. Measure against real data and queries.

### 15.2. Never Confuse Physical Tuning with Fixing a Flawed Logical Model

If reporting queries are slow due to repeated aggregations, materialized views or a data warehouse may help. However, if the logical model itself is broken—such as stuffing a many-to-many relationship into a delimited string column—adding indexes cannot fix the modeling flaw.

Physical tuning should begin only after validating **data semantics, relationships, and business invariants**.

## 16. Practical Scenario: One Student Model Across Two DBMSs

Suppose we need to store students and enrollments.

Logical model:

```text
STUDENT(
    student_id,
    student_code,
    full_name
)

ENROLLMENT(
    enrollment_id,
    student_id,
    course_id,
    status,
    enrolled_at
)

Business rules:
- student_code is unique
- student_id references STUDENT
- status is from an allowed set
- one student can enroll in a course once
```

### 16.1. Illustrative DDL in PostgreSQL

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(24) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, course_id)
);
```

This is one mapping of the logical model to PostgreSQL. Another DBMS may use different identity generators, timestamp types, and constraint syntax. What stays constant is the **data contract**: identifiers, references, and valid status values.

### 16.2. Isolating Implementation-Specific Migrations

A project might organize migrations like:

```text
migrations/
  common/
    001_create_students_and_enrollments.sql
  postgresql/
    010_student_lookup_index.sql
    020_enrollment_partitioning.sql
  mysql/
    010_innodb_table_options.sql
  sqlserver/
    010_filtered_reporting_index.sql
```

This is an illustrative layout, not a mandatory convention. Multi-DBMS projects can keep portable SQL in shared migrations and isolate engine-specific options separately. Every branch must be tested against its target DBMS and version.

### 16.3. Verifying Semantic Equivalence

After deploying to each DBMS, do not merely verify `CREATE TABLE` succeeded. Verify:

- Are duplicate student codes/emails rejected properly?
- Are foreign keys actually enforced?
- Are invalid status values rejected?
- Do multi-step transactions roll back cleanly?
- Do concurrent enrollment requests prevent duplicates?
- Are timestamps, monetary amounts, and Unicode stored and retrieved consistently?
- Do backups restore cleanly and reconcile accurately?

This tests **shared semantics**, not merely SQL syntax.

## 17. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| “A relational table is a single file of sequential rows.” | Tables are logical objects; DBMSs can use pages, indexes, segments, multiple files, or other formats. |
| “Every DBMS uses 8 KiB pages.” | Page/block sizes depend on product, version, and configuration. |
| “A primary key always dictates physical row storage order.” | InnoDB typically uses a clustered primary key; PostgreSQL heaps do not auto-sort by PK; SQL Server depends on whether a clustered index or heap is used. |
| “WAL, redo, and undo are the same thing.” | They are related concepts with distinct roles and engine implementations. |
| “Commit succeeding means data is on every replica.” | Depends on replication mode and durability configuration. |
| “Replication replaces backups.” | Replicas can propagate accidental deletes/corruption; backups enable historical recovery. |
| “Column stores are always faster than row stores.” | Depends on workload, columns read, write patterns, compression, and engine. |
| “Partitioning always makes queries faster.” | Helps only when design and predicates align; excessive partitions add overhead. |
| “Logical schema and physical schema are identical.” | Logical models express business relationships; physical schemas express DBMS storage objects. |
| “NoSQL databases have no schemas or transactions.” | NoSQL engines vary widely; many support schema validation and scoped transactions. |
| “Same `NUMERIC`/`DECIMAL` name means identical semantics.” | Precision, scale, rounding, overflow, and casting rules can differ. |
| “Same `TIMESTAMP` name means identical timezone handling.” | Timestamp semantics vary across DBMSs; establish conventions and test. |
| “Switching DBMSs only takes changing the connection string.” | Requires reviewing DDL, types, indexes, transactions, backups, monitoring, and app logic. |
| “Physical tuning can fix a broken data model.” | Indexes and partitions cannot replace proper logical modeling, keys, and constraints. |

## 18. Process for Designing Storage with Clear Boundaries

When starting a project or migrating DBMSs, follow this sequence:

1. **Describe the domain:** identify entities, relationships, identifiers, and lifecycles.
2. **Define invariants:** primary keys, foreign keys, uniqueness, value domains, and transaction rules.
3. **Choose the logical model:** relational, document, key-value, graph, or hybrid per needs.
4. **Profile the workload:** OLTP, OLAP, read-heavy, write-heavy, large-scale, or local embedded.
5. **Select the DBMS:** weigh features, consistency, scalability, operations, cost, and team skills.
6. **Map to product objects:** data types, indexes, partitions, logging, and storage parameters.
7. **Test semantics:** constraints, transactions, concurrency, Unicode, timezones, and queries.
8. **Measure performance:** execution plans, I/O, caches, lock waits, disk footprint, and growth rates.
9. **Design data protection:** backups, restores, replication, archiving, RPO, and RTO.
10. **Document engine-specific choices:** record which configurations apply only to specific DBMSs/versions.
11. **Plan migrations:** schema, data, privileges, indexes, logs, backups, and reconciliation checks.
12. **Monitor post-launch:** measure production load and tune based on evidence.

The goal is keeping the logical layer stable enough to reason about and test, while managing the implementation layer cleanly for the specific DBMS in production.

## 19. Self-Check Exercises

**Question 1.** Distinguish a logical data model from physical storage organization.

**Question 2.** Why isn't a relational table necessarily stored as a single file of sequential rows?

**Question 3.** Does adding an index on `enrollments(course_id)` necessarily change the logical model? Why or why not?

**Question 4.** Explain the external, conceptual, and internal levels in database architecture.

**Question 5.** Do pages and blocks always have the same size across all DBMSs?

**Question 6.** State one difference between how InnoDB and PostgreSQL organize tables around primary keys.

**Question 7.** Distinguish row-oriented storage from column-oriented storage; which workloads generally fit each?

**Question 8.** How does a buffer cache reduce I/O? Why can a query's second execution run faster than its first?

**Question 9.** What purposes do WAL, redo, and undo serve? Why shouldn't they be treated as identical terms?

**Question 10.** Does a checkpoint mean committing all open transactions?

**Question 11.** Why does a successful commit not automatically prove every replica has received the data?

**Question 12.** Distinguish backups from replication. Why must restores still be tested?

**Question 13.** At what scope of data organization do partitioning and sharding differ?

**Question 14.** Why must identically named types like `TIMESTAMP` or `DECIMAL` still have their semantics verified when migrating DBMSs?

**Question 15.** Can an application using only standard SQL move to any DBMS unchanged with certainty? Name at least three differences to verify.

**Question 16.** When tuning queries, why should you measure workloads instead of assuming column stores or partitioning are always better?

### Suggested Answers

1. The logical model describes entities, attributes, relationships, and constraints; physical storage describes pages, files, indexes, logs, and byte organization.
2. DBMSs can store data across many pages, indexes, segments, tablespaces, or files; a table is a logical object rather than a simple byte stream.
3. Not necessarily. An index is an auxiliary/physical structure; the logical table and relationships remain unchanged.
4. External is each application's view; conceptual is the overall logical model; internal is the DBMS's physical storage organization.
5. **No.** Sizes depend on DBMS, version, configuration, and database initialization.
6. InnoDB typically organizes tables as a clustered index on the primary key; PostgreSQL typically uses heaps with separate indexes, where primary keys create a unique index without sorting the heap.
7. Row stores suit transactional record operations/OLTP; column stores typically benefit wide multi-row scans of few columns/OLAP.
8. Pages already in RAM can be read without storage I/O; the first run populates caches, and subsequent runs reuse cached pages.
9. They support change logging and recovery; WAL is the write-ahead principle, redo replays changes, and undo reverts/reconstructs versions per DBMS design.
10. **No.** A checkpoint is a page/log synchronization and recovery milestone; commit confirms a transaction.
11. Because replication can be asynchronous; replicas experience lag and follow distinct acknowledgment rules.
12. Backups create recovery copies; replication maintains live operational copies. Restore tests verify backups are usable and meet RTO/RPO.
13. Partitioning splits a logical table into parts within a DBMS/system scope; sharding distributes data across independent nodes/databases requiring distributed routing.
14. Precision, scale, rounding, timezones, collations, and overflow behavior can vary; verify mappings and test.
15. **No.** Check data types, key generation, index/partition syntax, transactional DDL, privileges, collations, logging, and backups.
16. Effectiveness depends on read/write ratios, columns accessed, data distribution, queries, compression, and maintenance overhead; measure on representative workloads.

## Key Takeaways

- **The logical model** describes what data means; **physical storage** describes how a DBMS organizes bytes, pages, files, indexes, and logs.
- Concepts like rows, columns, keys, constraints, transactions, and indexes are shared conceptually; concrete implementations differ.
- Row stores, column stores, pages, buffers, WAL/redo/undo, partitioning, and clustered indexes must be evaluated per DBMS and workload.
- **A primary key does not guarantee identical physical row ordering** across all DBMSs; identical type names do not guarantee identical semantics either.
- **Backups, restores, and replication** solve distinct problems; test restores rather than relying solely on green backup job logs.
- To build portable designs, keep data contracts and invariants in the common layer, isolate product-specific features, test against target DBMS versions, and measure before optimizing.
