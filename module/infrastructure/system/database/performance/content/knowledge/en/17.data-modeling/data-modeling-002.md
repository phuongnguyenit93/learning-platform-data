# Primary Keys: Width, Monotonicity, and Index Impact

A primary key (PK) uniquely identifies each row and is a critical part of data model design. When choosing a primary key, you must consider more than just whether a value is unique. Key width, stability, value generation order, and how the DBMS organizes indexes directly affect storage size, pages read, write speed, cache efficiency, and contention when multiple transactions insert data concurrently.

In database performance optimization, a small and stable primary key typically reduces storage and comparison costs. Monotonically increasing keys can create good locality for B-trees, but high concurrent write rates may concentrate on the last leaf page and create a hotspot. Random keys spread insertion positions across the tree, but can increase page splits, fragmentation, and random I/O. There is no single optimal key style for every DBMS; you must understand how InnoDB, SQL Server, PostgreSQL, and other engines store rows and link indexes.

This lesson analyzes primary key width, sequential vs. random keys, impacts on clustered and secondary indexes, choosing single vs. composite keys, and the benchmarking process before changing a data model.

## 1. Role of the Primary Key in a Data Model

A primary key is a constraint that uniquely identifies a row in a table. A primary key must be unique and NOT NULL. Depending on the DBMS, declaring a primary key also creates or uses an index to enforce uniqueness.

Example:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200),
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE (email)
);
~~~

In this example, `customer_id` is the technical identifier of the row; `email` is a candidate key guaranteed unique by a UNIQUE constraint. Separating the internal identifier from business attributes can be useful when email is allowed to change, when identification rules change, or when a customer has multiple contact addresses.

A good primary key typically has the following characteristics:

- **Unique:** no two valid rows share the same key.
- **NOT NULL:** every row has a key value.
- **Stable:** the value does not change throughout the row's lifecycle.
- **Compact:** reduces key storage in indexes and referencing tables.
- **Easy to pass and compare:** a data type compatible with the application and foreign keys.
- **Safely generatable:** does not depend on fragile distributed generation if the system needs to write from multiple nodes.

Monotonicity can provide physical ordering or locality advantages in some DBMSs, but it is not a mandatory requirement of a primary key. A monotonically increasing key can still cause contention on the last page under high concurrent writes. Conversely, a random key may still be appropriate if the system needs to generate IDs independently across multiple nodes or avoid exposing record creation order.

## 2. Primary Key Width

Key width is the number of bytes required to represent the key value and associated metadata in an index. Data type, encoding, collation, index structure, and DBMS overhead all affect the actual storage footprint.

Some common identifier sizes:

| Identifier Type | Typical Value Size | Notes |
|---|---:|---|
| 32-bit INT | 4 bytes | Compact, but finite value range |
| 64-bit BIGINT | 8 bytes | More compact than 128-bit UUID, large numeric range |
| Binary UUID/GUID | 16 bytes | Easy distributed generation; watch ordering and locality |
| Character-string UUID | Often much larger than 16 bytes | Adds character, collation, and variable-length overhead depending on column type |
| Composite key | Sum of component widths plus overhead | Can become very wide if composed of multiple string columns |

These figures describe only the base representation size, not the total size of an index entry. An entry may also contain a row locator, page info, null bitmap, header, alignment, or DBMS-specific metadata.

### 2.1. Why Wide Keys Increase Cost

Wide keys can impact performance in several ways:

1. **Fewer entries per index page.** With the same page size, larger keys take up more space, reducing B-tree fan-out.
2. **Increased tree height or page count.** When each page holds fewer entries, the index may require more pages to store the same number of keys.
3. **Increased I/O and cache footprint.** More pages can increase reads and reduce the ability to keep useful pages in the buffer pool.
4. **Higher comparison cost.** Comparing long strings or composite keys can consume more CPU than comparing short integers.
5. **Larger foreign keys and related indexes.** Child tables must store the referenced key; indexes on foreign keys also carry that width.
6. **Higher update and data transfer costs.** Wide keys appear in joins, sorts, hashes, logs, replication, or application payloads.

For example, consider an `orders` table with 100 million rows using a 16-byte UUID primary key instead of an 8-byte BIGINT. The base key values alone add roughly 800 MB before counting overhead and secondary structures. In a DBMS that copies the primary key into multiple secondary indexes, the total storage difference can be substantially larger.

Do not look solely at the column size in the table definition. Determine how the DBMS stores row locators and whether the primary key is carried into other indexes.

## 3. How Primary Keys Affect Secondary Indexes

This is an important distinction across DBMSs.

### 3.1. MySQL InnoDB: The Primary Key Is the Clustered Index

In InnoDB, row data is organized by the clustered index. If a table has a primary key, the primary key is the clustered index key. The leaf pages of the clustered index contain the row data.

InnoDB secondary indexes store the secondary key together with the primary key value to identify the corresponding row. When a query needs columns not present in the secondary index, InnoDB can use the primary key stored in the secondary index to look up the row in the clustered index.

Consequences:

- A wide primary key makes every secondary index wider because the PK value is stored alongside each entry.
- Tables with many secondary indexes amplify the cost of a wide PK.
- Changing a primary key can be expensive because the clustered key and all related secondary indexes must be updated.
- A stable primary key avoids row movement and updates across multiple index structures.

For example, suppose a table has six secondary indexes and a 16-byte UUID primary key. Compared to an 8-byte BIGINT, each secondary index entry may need roughly 8 extra bytes for the referenced key, excluding overhead. Across hundreds of millions of entries, the difference can be substantial.

### 3.2. SQL Server: Clustered Key as Row Locator for Nonclustered Indexes

SQL Server can organize a table as a heap or a clustered index. If a table has a clustered index, the clustered key is used as the row locator in nonclustered indexes. For a non-unique clustered index, SQL Server may add a uniqueifier to distinguish rows with the same clustered key.

Therefore, a wide clustered key can make nonclustered indexes larger. Choosing a clustered key requires evaluating:

- Width and stability.
- Monotonicity and concurrent write patterns.
- Which ordering queries use most frequently.
- Number and size of nonclustered indexes.
- Potential for page splits or last-page contention.

If the table is a heap, nonclustered indexes use a RID to locate rows instead of a clustered key. Thus, the assumption that the PK is replicated into every index should not be applied blindly to every SQL Server table structure.

### 3.3. PostgreSQL: Secondary Indexes Reference Tuple IDs

PostgreSQL stores tables as heaps. A standard secondary index contains the index key and a tuple identifier (TID) to locate the row in the heap; it does not automatically copy the full primary key into every secondary index like InnoDB does.

Therefore, a wide PK in PostgreSQL does not directly inflate every secondary index via the same mechanism as InnoDB. However, a wide PK still incurs costs:

- The unique index created to enforce the primary key is larger.
- Child tables storing foreign keys must still store the referenced key value.
- Joins, sorts, hashes, and transmitting wide keys still consume resources.
- If the application explicitly includes the PK in multiple indexes or queries, costs still increase.

PostgreSQL has the `CLUSTER` command to physically reorder a heap according to an index at execution time, but that order is not automatically maintained across subsequent writes. Do not treat PostgreSQL as having a clustered index that continuously maintains row order like InnoDB or SQL Server clustered tables.

### 3.4. High-Level Comparison

| DBMS | Primary Organization | Impact of a Wide Primary Key |
|---|---|---|
| MySQL InnoDB | Primary key is the clustered index; secondary indexes carry PK | Can make all secondary indexes significantly wider |
| SQL Server with clustered index | Clustered key locates rows in nonclustered indexes | Wide clustered key can make nonclustered indexes larger |
| SQL Server heap | Nonclustered indexes use RID to locate rows | No clustered-key replication mechanism since table has no clustered index |
| PostgreSQL | Heap + index; standard secondary indexes store TID | PK enlarges the PK index and referencing keys, but is not automatically copied into every secondary index |

When designing keys, apply the storage model of the actual DBMS you operate. Advice specific to InnoDB cannot be applied verbatim to PostgreSQL.

## 4. Monotonically Increasing Keys and Write Locality

Monotonically increasing keys are commonly generated using identity columns, auto-increment, sequences, or time-based ID generators. New values are generally larger than previously generated ones.

With a B-tree, if keys increase monotonically and data is inserted in that order, many new inserts tend to land at the trailing end of the tree. This can produce good locality:

- Newly allocated leaf pages are close to recently used pages.
- Random insertions across many regions of the tree are reduced.
- Page splits can be lower compared to a random distribution in some workloads.
- Range scans by time or ID can benefit if the key order matches query predicates.

However, sequential insertion creates a trade-off: many concurrent transactions may insert into the same last leaf page or a very narrow region. This can become **last-page contention** or a hot page.

### 4.1. Last-Page Contention

When multiple workers insert keys larger than existing keys, they often converge on the last page of the index. The DBMS must synchronize page modifications and manage internal latches/locks. At very high write rates, the last page can become a point of contention even though transactions are not updating the same row.

Signs to investigate:

- Insert throughput fails to scale with the number of writers.
- Waits or latch contention concentrate on the last page of the index.
- CPU is not necessarily saturated, yet synchronization wait times increase.
- Write key distribution concentrates in a narrow region.
- As writer concurrency increases, p95/p99 insert latency degrades.

Not every monotonically increasing key causes problems. Under moderate write loads or when the last page can keep up, sequential inserts are often beneficial. Measure under realistic write rates and concurrency levels.

### 4.2. Distinguishing Monotonic Keys from Commit Order

Sequences or auto-increment mechanisms usually allocate values before the transaction commits. Therefore, a larger ID does not necessarily mean the transaction committed later or that the row became visible later. Two transactions can acquire IDs in one order and commit in the reverse order.

Do not use an increasing key as absolute proof of commit order or business event timing. If exact event ordering is required, design explicit business timestamps/sequences and appropriate synchronization rules.

## 5. Random Keys and UUIDs

UUID v4 is randomly generated and carries no temporal ordering. When used as a B-tree key, new values can be inserted into many different locations throughout the tree rather than concentrating on the last page.

Advantages:

- Can be generated independently across multiple applications or nodes without a central sequence.
- Harder to guess than simple sequential IDs, reducing the ability to infer record counts or creation order.
- Easy to generate IDs before writing data or during offline synchronization.

Disadvantages:

- A 16-byte value is larger than an 8-byte BIGINT.
- Random ordering can increase page splits and fragmentation in some B-tree structures.
- Writes scattered across many pages can degrade cache locality.
- In InnoDB and SQL Server clustered indexes, random keys can scatter row data across many regions.
- UUIDs carried in joins and foreign keys can increase payload sizes.

UUIDs are not inherently slow. Actual performance depends on row count, buffer pool size, concurrency level, UUID representation, index structure, and read/write ratio. A distributed system that requires independent ID generation may gladly accept these costs in exchange for autonomy and practically collision-free ID generation.

### 5.1. Binary vs. String UUIDs

A UUID is 128 bits, commonly displayed as a hyphenated string. Storing it in a 16-byte binary type is usually much more compact than storing a 36-character string in VARCHAR/CHAR, though data type support and comparison rules vary by DBMS.

When storing UUIDs as strings, consider:

- Character set and collation.
- Column length and string-type overhead.
- Case-sensitivity in comparisons and canonical representation.
- How drivers bind parameters.
- Availability of a native UUID type or `BINARY(16)`.

If using binary form, the application and DBMS must agree on byte-order conversion. Do not mix different encoding conventions across services.

## 6. Time-Ordered Keys: UUID v7 and Similar IDs

UUID v7 places a Unix millisecond timestamp in the high bits, with the remaining bits containing random data or specification-defined fields. As a result, UUID v7 has a lexicographical order much closer to creation time than UUID v4, improving B-tree insertion locality in many scenarios.

Potential benefits:

- Values generated close in time tend to sit close together in key order.
- Less full-tree random scatter than UUID v4.
- Can be generated in a distributed manner without a centralized single sequence.
- Retains the 128-bit UUID format and compatibility with UUID-based systems.

However, UUID v7 is not strictly monotonically increasing for every single ID across all processes. Multiple IDs can be generated within the same millisecond; the ordering of the random bits may not match generation order. Some libraries use a counter or monotonic mechanism within a process, but you cannot assume every implementation behaves identically.

Snowflake-like IDs typically combine a timestamp, worker/node ID, and an in-interval sequence. They can offer near-time ordering and a smaller size than UUIDs, but require managing clocks, worker IDs, clock rollbacks, and sequence limits.

| Key Type | Near-Time Ordering | Distributed Generation | Main Risks / Trade-offs |
|---|---|---|---|
| BIGINT sequence | Usually increases per allocation | Requires a sequence or ID allocator service | Can create a write hotspot on the last page; IDs may reveal order |
| UUID v4 | No | Yes | Random writes, wide key |
| UUID v7 | Yes, by timestamp | Yes | Not necessarily strictly monotonic; still 16 bytes wide |
| Snowflake-like ID | Usually yes | Yes if node/clock management is sound | Requires operating worker IDs and handling clock drift |
| Natural key | Depends on business data | Depends on data source | May be wide, mutable, or carry sensitive meaning |

Choosing UUID v7 or Snowflake does not automatically eliminate last-page contention. Time-ordered values can still concentrate in a single write region. Measure concurrency and wait events.

## 7. Natural Keys vs. Surrogate Keys

A **natural key** is an attribute or combination of attributes that inherently carries business meaning, such as country code + tax ID, product code, or contract number.

A **surrogate key** is an identifier generated primarily to locate rows, such as a BIGINT identity or UUID.

### 7.1. When a Natural Key Is Appropriate

A natural key can be appropriate when it is:

- Short and fixed/stable in size.
- Immutable throughout the data lifecycle.
- Governed by well-defined uniqueness rules enforced by constraints.
- Frequently used in business logic and joins.
- Free of sensitive information that should not propagate widely.

For example, a two-character ISO country code can be a compact and stable natural key for a `country` table. Conversely, email addresses, phone numbers, or street addresses are usually poor long-term PKs because they can change, require complex normalization, or be reused.

### 7.2. When a Surrogate Key Is Appropriate

A surrogate key is useful when the business key is long, mutable, spans multiple columns, or needs an identifier decoupled from business rules. The table can still maintain a unique constraint on the natural key to prevent duplicate data.

~~~sql
CREATE TABLE products (
    product_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    PRIMARY KEY (product_id),
    UNIQUE (sku)
);
~~~

In this example, `product_id` is a compact PK; `sku` is still guaranteed unique. If an SKU changes due to business strategy, tables referencing `product_id` do not need to be updated.

Do not choose a surrogate key merely because it sounds faster. If a natural key is already short, immutable, and unambiguous, using it directly can simplify the model. Compare actual costs and business requirements.

## 8. Composite Keys and Foreign Key Width

A composite key consists of multiple columns:

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, line_no)
);
~~~

A composite key can accurately represent the natural identity of a child row: a line item is identified by the order and line sequence number. However, if many other tables reference `order_items`, they must store both components of the key.

Considerations:

- Each component adds to key storage and comparison cost.
- An index on a composite key is ordered by the declared column sequence.
- Queries filtering only on non-leading columns may not utilize the full search capability of the B-tree.
- Composite foreign keys require passing multiple values in joins and indexes.
- Changing one component of a key can trigger updates across many referencing tables.

An alternative is to use a compact surrogate key for the row while keeping a unique constraint on the business pair:

~~~sql
CREATE TABLE order_items (
    order_item_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_item_id),
    UNIQUE (order_id, line_no)
);
~~~

This option adds one unique index and one column, but tables referencing `order_item` may only need a single BIGINT. Weigh the number of referencing tables, data volume, and common query patterns.

## 9. Column Order in Composite Keys and B-Tree Indexes

For a composite B-tree, column order dictates how lookups work. The index:

~~~sql
CREATE INDEX orders_customer_created_id_idx
ON orders (customer_id, created_at, order_id);
~~~

can efficiently support queries filtering by `customer_id`, followed by `created_at` and `order_id`. It is not necessarily effective for queries filtering solely on `order_id` without predicates on the leading columns.

When choosing composite key order:

- Identify frequent equality predicates.
- Consider range conditions and `ORDER BY` clauses.
- Consider join keys and child-table lookups.
- Evaluate NDV, selectivity, and data distribution.
- Check whether index prefixes are shared across multiple queries.
- Avoid creating near-duplicate indexes if one index can serve multiple workloads.

For a composite primary key in InnoDB, column order also determines the clustered data order and how secondary indexes store the primary key. Thus, PK column order can affect locality and the size of every secondary index.

## 10. Sequential vs. Random Keys Across Storage Engines

### 10.1. InnoDB

Because the primary key is the clustered index, inserting rows with monotonically increasing keys generally writes to the trailing end of the clustered B-tree. This can deliver strong locality, but under very high write loads it may concentrate contention on the last page.

UUID v4 keys can insert into many regions of the clustered B-tree, increasing random writes and page splits. Because clustered leaf pages contain the full rows, random inserts can directly affect data layout and cache efficiency.

UUID v7 is roughly time-ordered and usually improves locality compared to UUID v4. However, benchmark with the actual ID generation library, writer count, and timestamp distribution.

### 10.2. SQL Server

If the clustered index uses a monotonically increasing key, inserts usually go to the end of the tree. This can cause last-page latch contention under high-concurrency write workloads. SQL Server offers options such as `OPTIMIZE_FOR_SEQUENTIAL_KEY` in supported versions to mitigate contention in certain cases; this is no substitute for measuring wait statistics and reviewing index design.

Random clustered keys can increase page splits and fragmentation. A lower fill factor can leave free space for inserts in some write patterns, at the cost of a larger index and more pages read. Evaluate against the actual workload.

### 10.3. PostgreSQL

A primary key in PostgreSQL creates a unique B-tree index, but the heap is not organized in PK order. Inserting random UUIDs primarily affects pages of the PK index and other indexes containing that key, rather than automatically reordering the heap by PK.

An increasing sequence can help index locality, though it can still concentrate updates on the last leaf page. PostgreSQL provides mechanisms to manage page splits and index `fillfactor`, but tuning should be guided by observed page splits, cache hits, WAL volume, and waits/I/O.

### 10.4. Do Not Infer Performance from ID Type Name Alone

Sequential BIGINT, UUID v4, and UUID v7 are only value-generation patterns. Actual performance also depends on:

- Index type and how the DBMS organizes rows.
- Number of secondary indexes.
- Insert/update/delete ratios.
- Number of concurrent writers.
- Page size and fill factor.
- Cache/buffer pool size.
- Key distribution across tenants or shards.
- Payload size and read/write ratio.

## 11. Primary Keys and Foreign Keys in Table Relationships

Primary keys are typically copied into child tables as foreign keys. If a PK is wide, every child row must store that wide referenced value. When child tables are very large, the cost can be substantial.

Example:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_events (
    event_id BIGINT NOT NULL PRIMARY KEY,
    order_id BIGINT NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
~~~

If `order_id` is changed from BIGINT to UUID, every child table must store the corresponding UUID. Indexes on `order_id` in child tables also become wider. Join queries, replication, and inter-service payloads can grow.

Some DBMSs do not automatically create an index on a foreign key column when the constraint is declared. Check your DBMS and create appropriate indexes for joins, parent-table deletes/updates, or child lookups. A foreign key index serves not only `SELECT` queries; it can also speed up referential integrity checks and avoid scanning the child table when parent rows change.

Do not shorten foreign keys by storing only part of a UUID or a hash without collision handling. If using a hash for lookup, retain the full identifier and verify uniqueness with an appropriate constraint.

## 12. Monotonic Keys and Security

Predictable sequential IDs can reveal relative record counts or allow users to probe consecutive IDs. This is not a flaw of the key itself if the API enforces proper authorization, though ID unpredictability should never be relied upon as an access-control mechanism.

Principles:

- Enforce subject and resource authorization on every request.
- Do not treat random UUIDs as a substitute for authorization.
- Avoid exposing sequential IDs if they leak sensitive business metrics.
- You can use a separate public identifier alongside an internal primary key when decoupling internal identifiers from display IDs.
- If using a public token, ensure sufficient entropy and independent authorization checks.

For example, a table can have an internal BIGINT PK and a UUID `public_id` for public URLs. This adds one index and one column, while keeping internal relational keys small. Use this approach only when security, integration, or distributed requirements justify the extra cost.

## 13. Migrating from a Random Key to an Ordered Key

Changing the PK of a large table is a high-risk operation. It may require updating child tables, indexes, foreign keys, ORM mappings, APIs, and integrated data. Do not switch directly just because a single-query benchmark shows UUID v4 is slower.

A controlled migration plan may include:

1. Identify a measurable problem: index size, page splits, random I/O, cache misses, or insert contention.
2. Inventory all child tables, foreign keys, indexes, views, triggers, ETL pipelines, and services using the PK.
3. Choose a replacement key suited to the DBMS and distributed ID generation requirements.
4. Add the new key column and value generation mechanism while retaining the old PK during the transition period.
5. Backfill in bounded batches to control WAL/redo volume, locks, and replication lag.
6. Create a unique index and supporting indexes for the new key; verify there are no NULLs or duplicates.
7. Synchronize the new key to child tables using a consistent strategy, such as dual-write or phased migration.
8. Cut over applications and queries to the new key, monitoring for join errors and orphaned rows.
9. Switch PK/FK constraints according to maintenance windows and the DBMS's online DDL capabilities.
10. Keep a rollback path and reconcile row counts and referential integrity before dropping the old key.

Command syntax and online constraint modification capabilities vary by DBMS. For large tables, check lock duration, transaction log/WAL volume, replication lag, and temporary space before executing.

## 14. Measuring Key Strategy Performance

Do not evaluate a key strategy solely by single-row INSERT time. Test the full workload including writes, reads, joins, and index maintenance.

### 14.1. Preparing the Benchmark

Compare at least the meaningful candidates:

- Sequential BIGINT.
- UUID v4.
- UUID v7 or time-ordered IDs.
- Composite key or natural key if practical.

Keep the same row count, data distribution, number of secondary indexes, payload size, cache configuration, and writer count. Measure both when the data fits in cache and when the working set exceeds cache if that operating regime can occur.

### 14.2. Metrics to Collect

| Category | Metrics |
|---|---|
| Writes | Insert throughput, p50/p95/p99 latency, rows written/sec |
| Indexes | PK index size, secondary index sizes, page splits, fragmentation or page fill density |
| I/O | Logical reads, physical reads, page reads/writes, WAL/redo, and temp I/O |
| Cache | Buffer/cache hit ratio, working set, and eviction rate |
| Concurrency | Latch/lock waits, wait events, deadlocks, and active writer count |
| Storage | Table size, index size, backup size, and replication traffic |
| Reads | Join latency, range scans, point lookups, and p95/p99 of common queries |
| Maintenance | Index creation/rebuild time, vacuum/analyze or equivalent tasks |

### 14.3. Testing Multiple Concurrency Levels

Run the same workload with 1, 4, 16, 32, or an appropriate number of writers for the system. If a sequential key is fast with one writer but throughput fails to scale as writers increase, check for last-page contention. If UUID v4 increases page splits and random I/O, check index size, cache hit ratio, and physical reads.

Do not measure only aggregate throughput. One configuration may achieve higher throughput while degrading p99 insert or read latency. Record latency distributions and wait events.

### 14.4. Checking Read Query Impact

Primary keys are used in point lookups, joins, and foreign keys. Run realistic queries:

- Single-row lookup by PK.
- Parent-child table joins.
- Fetching rows by ID or time range.
- Filtering via a secondary index followed by row retrieval.
- Sorting or paginating by key.

Sequential keys can support time-based range scans if the key order reflects query requirements. UUID v4 has no time ordering; querying by UUID ranges does not represent business time ranges.

## 15. Design Example for an Order System

Suppose a system has:

- 50 million `customers`.
- 500 million `orders`.
- 2 billion `order_events`.
- Multiple child tables referencing `order_id`.
- High write load on `orders` and `order_events`.

Two options:

**Option A — UUID v4 as PK**

~~~sql
CREATE TABLE orders (
    order_id BINARY(16) NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY orders_customer_created_idx (customer_id, created_at)
) ENGINE=InnoDB;
~~~

**Option B — Sequential BIGINT as PK**

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY orders_customer_created_idx (customer_id, created_at)
) ENGINE=InnoDB;
~~~

In InnoDB, secondary indexes carry the PK. Therefore, Option A can make secondary indexes larger than Option B. UUID v4 keys also scatter insert positions across the clustered index. Option B has better write locality in many scenarios, though it can create a concentrated write hotspot on the trailing page under high writer counts.

If the system requires distributed ID generation, UUID v7 can be a third option:

~~~sql
-- 16-byte binary storage; IDs are generated by the application as UUID v7
CREATE TABLE orders (
    order_id BINARY(16) NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY orders_customer_created_idx (customer_id, created_at)
) ENGINE=InnoDB;
~~~

DDL does not automatically generate UUID v7; the application or a controlled library must generate the proper format. Agree on byte order and verify that the stored order aligns with how the DBMS compares binary values.

The decision cannot be made from DDL alone. Benchmark with the same row count, secondary indexes, workload, and writer count. Measure total index size, insert p95/p99, page splits, cache misses, join latency, and replication traffic. If UUID v4 is a strict integration requirement, the benefit of distributed ID generation may well justify the additional storage cost.

## 16. Common Mistakes

- **Choosing a PK solely because it is unique.** You must evaluate width, stability, generation method, and index impact.
- **Assuming UUIDs are always slow.** UUIDs have different versions and storage representations; performance depends on the DBMS and workload.
- **Assuming UUID v7 increases strictly for every ID.** The timestamp provides near-time ordering, but the remaining bits and implementations may not be strictly monotonic.
- **Assuming sequential BIGINT is always fastest.** It can suffer from last-page contention under high concurrent write loads.
- **Assuming every DBMS copies the PK into secondary indexes.** InnoDB, SQL Server clustered indexes, and PostgreSQL heaps locate rows differently.
- **Using string UUIDs instead of binary without measuring.** String representation can increase size and comparison overhead.
- **Using a mutable business key as PK.** Key updates can cascade to child tables and indexes.
- **Using a wide composite PK across all child tables.** Every referencing table must store all key components.
- **Using sequential IDs as proof of commit order.** Value allocation and transaction commit are two distinct events.
- **Adjusting fill factor or trying to reduce page splits without measuring.** Half-empty pages make indexes larger and increase read cost.
- **Changing the PK of a large table without a migration plan.** Constraints, applications, and billions of foreign keys may need updating.

## 17. Primary Key Selection Process

1. **Define identification requirements.** Must the key be globally unique, unique per tenant, or unique per table? Must IDs be generated offline or across multiple nodes?
2. **Determine stability.** Can the attribute change, be reused, or contain sensitive information?
3. **Measure width and fan-out.** Estimate storage for the PK, secondary indexes, foreign keys, and join data transfer.
4. **Understand the DBMS internals.** Identify clustered index vs. heap, row locators, and how secondary indexes store referenced keys.
5. **Analyze write patterns.** Writer count, insert rate, key distribution, page splits, and last-page contention.
6. **Analyze read patterns.** Point lookups, range scans, joins, sorts, pagination, and business ordering.
7. **Select the ID generation mechanism.** Sequence, identity, UUID v4/v7, Snowflake-like, or natural key; verify clocks, node IDs, and collision risks.
8. **Design foreign keys.** Review child tables and referencing indexes; consider a surrogate key when the natural key is too wide or mutable.
9. **Benchmark at multiple load levels.** Compare latency, throughput, index size, I/O, cache behavior, and wait events.
10. **Evaluate lifecycle costs.** Backups, replication, migrations, index rebuilds, APIs, and long-term operability.

## 18. Verification Checklist

- [ ] Primary key is unique, NOT NULL, and stable across the row lifecycle.
- [ ] Representation size and overhead of each option have been compared.
- [ ] How the DBMS stores row locators and secondary indexes has been verified.
- [ ] Impact of the PK on secondary indexes and foreign keys has been calculated.
- [ ] Natural key, surrogate key, and composite key options have been evaluated against business needs.
- [ ] Column order and prefixes of composite indexes have been checked.
- [ ] Insert throughput and p95/p99 latency have been measured across multiple concurrency levels.
- [ ] Page splits, fragmentation, last-page contention, and wait events have been monitored.
- [ ] Point lookups, range scans, joins, and pagination have been tested.
- [ ] Index size, buffer/cache hit ratio, WAL/redo, and replication impact have been reviewed.
- [ ] If using UUIDs/distributed IDs, implementation, byte order, clock handling, and worker identity have been verified.
- [ ] If changing an existing PK, updates to foreign keys, indexes, applications, and rollback paths are planned.
- [ ] Uniqueness, referential integrity, and business outcomes are verified after changes.

Primary keys affect performance through their size, value generation order, and how the DBMS organizes rows and indexes. Small keys can reduce index and foreign key footprints; monotonic keys can improve locality while concentrating writes at the trailing end; random keys support distributed generation while potentially reducing access and insertion locality. Exact effects differ across InnoDB, SQL Server, and PostgreSQL. Choose based on identification requirements and actual storage architecture, then benchmark read/write workloads, index sizes, and contention before finalizing.
