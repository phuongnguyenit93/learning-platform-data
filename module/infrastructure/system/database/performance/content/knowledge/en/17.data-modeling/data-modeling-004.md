# Wide Rows, Large Text Columns, and Splitting Rarely Accessed Data

A table can contain many columns serving different purposes. Some columns are read in nearly every request, such as identifiers, status, creation timestamp, and monetary amounts. Others hold long text, large JSON blobs, notes, payloads, or data viewed only when a user opens a detail screen. If everything lives in the same row, frequent queries may end up reading and transferring far more data than they need.

A **wide row** is a row with many columns or a large total column size. **Vertical partitioning** is the technique of splitting groups of columns belonging to the same entity into separate tables or structures, typically linked by the primary key. The goal is to keep frequently accessed data in a lean core table and load large or rarely used data only when genuinely required.

In the **DATABASE_PERFORMANCE** module, you need to understand how row width and large text columns affect I/O, buffer caches, indexes, and execution plans; know when to split a table versus keeping columns together; and execute changes so that data integrity, transactions, and performance are all verified. Splitting data only pays off when it matches actual access patterns and does not introduce join overhead exceeding the savings.

## 1. How Wide Rows Affect Performance

Database management systems read and write data in storage units such as pages or blocks. How many rows fit on one page depends on row size, page overhead, row-management structures, and the storage engine. As rows grow larger, the number of rows per page generally drops.

Suppose the usable data space of a page is 8 KB. If an average row takes 400 bytes, the page can hold significantly more rows than if each row takes 2 KB. Actual numbers also depend on row headers, null bitmaps, alignment, slot arrays, and how variable-length columns are stored.

Wide rows can cause the following effects:

- **Lower row density:** a single page read retrieves fewer useful rows.
- **Increased I/O:** queries scanning the same number of records may have to read more pages.
- **Reduced buffer cache efficiency:** the same cache capacity holds fewer rows, increasing the likelihood of re-reading from storage.
- **Higher data transfer cost:** more bytes travel from the database to the application, even when the application only uses part of the content.
- **Higher processing cost:** copying, decoding, type conversion, serialization, and deserialization of large values consume CPU and memory.
- **Higher write cost:** updating large rows can generate additional page writes, transaction log volume, or row versions depending on the engine.
- **Index impact:** if large data sits in index keys or included columns, index structures can bloat and lose cache efficiency.

Not every large column is stored inline on the same page as the rest of the row. Many DBMSs have mechanisms to store large values *off-row*, compress them, or split them into separate chunks. This relieves pressure on the main page, though it can incur extra accesses when reading the large value.

### Page Density and Number of Pages Read

Suppose a query needs 100,000 rows. If each page holds many matching rows, the number of pages read will be substantially lower than if each page holds only a few rows. In practice, rows are not evenly distributed, a page may hold non-matching rows, and indexes can change the access path. Still, the principle holds: the wider the row, the fewer records a single physical read typically yields.

When investigating, examine logical reads, physical reads, page density or the DBMS equivalent, average row size, and bytes returned. Looking only at the number of rows returned is insufficient to assess storage and transfer costs.

## 2. Large Text Columns and LOBs

Data types storing long content are collectively referred to as LOBs (*Large Objects*). Specific type names vary by DBMS, such as `TEXT`, `CLOB`, `BLOB`, `VARCHAR(MAX)`, `VARBINARY(MAX)`, or large-limit string types.

Examples of large data:

- Article bodies or long product descriptions.
- Support notes, conversation histories, or email bodies.
- JSON/XML payloads or event data.
- Binary files, images, PDF documents, or attachments.
- Extracted document text or analysis outputs.

These values often vary widely in length. A column might hold just a few dozen characters in most rows while certain rows contain hundreds of kilobytes or more. Therefore, average row size can hide extreme outliers; track percentiles and maximum values as well.

### In-Row vs. Out-of-Row Storage

Depending on the engine and value size, data may be stored directly in-row, partially in-row with the remainder in a separate area, or out-of-row with a pointer/reference in the main row.

Out-of-row storage keeps the main row compact, though reading the LOB may require an additional lookup. If a query only selects ID and status, the engine can usually skip reading the full LOB; however, if the application uses `SELECT *`, an ORM eagerly loads fields, or a serializer touches the LOB property, the large data may be fetched unintentionally.

### A Large Column Does Not Always Require Splitting the Table

If the large content is read in almost every request and must always be consistent with the other columns, splitting it out may add joins without reducing actual I/O. If the engine already manages off-row storage effectively and queries omit the LOB, the current table may already be adequate.

Conversely, if the large column is read in only a small fraction of requests, separating it from the core table can reduce the data carried when scanning the majority of records. Base the decision on read frequency, size, engine storage mechanics, and execution plans.

## 3. Measure Access Patterns Before Changing the Model

Before splitting a table, determine which columns are genuinely *hot* and which are rarely accessed (*cold*). Do not rely solely on column names or guesswork.

| Observation Area | Question to Answer | Data to Collect |
|---|---|---|
| Read frequency | Which columns appear in most queries? | Query fingerprints, execution counts, column projection/access if supported by tooling |
| Size | Which columns make rows unusually large? | Average length, p95/p99, max, and byte footprint by data type |
| Content load rate | What share of requests actually need the LOB? | Ratio of endpoints or operations reading detail content |
| I/O cost | Does the table suffer from low page density or high page reads? | Logical/physical reads, page density, buffer hit ratio, and storage latency |
| Application cost | Is large content transferred even when not displayed? | Response size, bytes transferred, serialization/deserialization time |
| Writes and updates | How often does the large content change? | Update frequency, log bytes, lock waits, and transaction duration |

Analyze frequent queries and slow queries separately. A column that is rarely read yet very expensive each time it is fetched may need a different solution than a column read frequently with small values. Also identify whether the ORM or data access layer automatically selects all columns even when the business method only needs a subset.

## 4. Designing Core and Extension Tables

A common pattern is keeping frequently used attributes in a core table and moving large or rarely accessed columns into an extension table with a one-to-one relationship.

Initial example:

```sql
CREATE TABLE customer (
    customer_id   BIGINT PRIMARY KEY,
    email         VARCHAR(320) NOT NULL,
    display_name  VARCHAR(200) NOT NULL,
    status        VARCHAR(20) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    profile_text  TEXT,
    preferences   TEXT,
    support_notes TEXT
);
```

If `profile_text`, `preferences`, and `support_notes` are only loaded on specific screens, you can split them as follows:

```sql
CREATE TABLE customer (
    customer_id  BIGINT PRIMARY KEY,
    email        VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMP NOT NULL
);

CREATE TABLE customer_detail (
    customer_id   BIGINT PRIMARY KEY,
    profile_text  TEXT,
    preferences   TEXT,
    support_notes TEXT,
    CONSTRAINT fk_customer_detail_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer (customer_id)
);
```

`customer_detail.customer_id` acts as both primary key and foreign key, so each customer has at most one detail row. If business rules require every customer to always have a detail row, the application or data creation workflow must ensure the detail row is created in the same transaction; a one-way foreign key does not force every parent row to have a child row.

### Query Needing Only Core Data

```sql
SELECT customer_id, email, display_name, status, created_at
FROM customer
WHERE status = 'ACTIVE'
ORDER BY created_at DESC;
```

This query does not need to join `customer_detail`. The core table is leaner, allowing pages and indexes serving customer lists to pack more useful rows.

### Query Needing Detail Data

```sql
SELECT c.customer_id, c.display_name,
       d.profile_text, d.preferences, d.support_notes
FROM customer AS c
LEFT JOIN customer_detail AS d
  ON d.customer_id = c.customer_id
WHERE c.customer_id = ?;
```

Only the detail screen fetches the large columns. Because `customer_detail.customer_id` is the primary key, the join matches at most one detail row per customer. If no detail row exists yet, `LEFT JOIN` still returns the core row with `NULL` for detail columns.

### Choosing INNER JOIN vs. LEFT JOIN

- Use `INNER JOIN` if you only want entities that have a detail row and the presence of the detail row is a required filter condition.
- Use `LEFT JOIN` if detail data may not exist yet or the user still needs to view the core details.
- If you only need to check whether a detail row exists, consider `EXISTS` instead of retrieving columns from the detail table.

## 5. Splitting by Access Group and Data Lifecycle

Not all rarely accessed columns should be split the same way. Distinguish data that is rarely accessed because it belongs only on a detail screen from data that is rarely accessed because it is old or archival.

### Vertical Partitioning

Vertical partitioning splits columns of the same entity across multiple tables or structures. For example, an `account` table holds email, status, and creation timestamp; an `account_document` table holds verification text or attachments.

Characteristics:

- The extension table's primary key links back to the core entity.
- The core table serves hot queries.
- Large content is loaded only when an operation needs it.
- Separate access permissions can be applied to sensitive data groups.

### Horizontal Partitioning or Cold Storage

Horizontal partitioning splits rows by range, such as month, year, or tenant. Archiving moves older rows to another table or storage tier. This addresses a different problem from vertical column splitting.

For example, older transaction history is moved to a cold archive partition. If rows retain the same schema and differ only by data age, time-based partitioning or archiving may be more appropriate than column splitting.

### Combining Both Approaches

A system can both separate LOB columns from the core table and partition historical tables by time. Keep the number of structures, foreign keys, union queries, and archival workflows under control to avoid excessive model complexity.

## 6. How to Store Very Large Content

For content ranging from hundreds of kilobytes to many megabytes, evaluate whether to store it directly in the database or use object storage while keeping only metadata/references in the database.

### Storing LOBs in the Database

Advantages:

- Data and metadata can participate in the same transaction.
- Backups, access controls, and lifecycle management can be handled via the database platform.
- Existing replication, encryption, and consistency controls can be leveraged.

Costs:

- Database storage, backup size, and replication volume can grow significantly.
- Writing LOBs can inflate transaction logs and prolong write times.
- Reading large content can increase I/O and connection bandwidth usage.
- Backup/restore or synchronization tasks can take longer.

### Storing in Object Storage and Keeping Metadata

For large files or content distributed via CDN, object storage can be a good fit. The database stores the ID, object key, byte size, content type, checksum, status, and ownership.

```sql
CREATE TABLE customer_document (
    document_id  BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    object_key   VARCHAR(500) NOT NULL,
    content_type VARCHAR(150) NOT NULL,
    byte_size    BIGINT NOT NULL,
    checksum     VARCHAR(128),
    created_at   TIMESTAMP NOT NULL,
    CONSTRAINT fk_customer_document_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer (customer_id)
);
```

The application reads metadata from the database and fetches the content from object storage when authorized. Database transactions do not automatically span object storage writes; you must design states, retries, cleanup, and idempotency to handle cases where one side succeeds and the other fails.

### Choosing Based on Data Characteristics

| Characteristic | Store LOB in Database | Object Storage |
|---|---|---|
| Needs transaction with metadata row | More straightforward | Requires dedicated coordination workflow |
| Very large, rarely updated files | Can bloat the database | Usually a better fit |
| Needs SQL querying over content | Possible depending on type/tooling | Typically requires downloading or external indexing |
| File delivery via CDN | May require an extra layer | Generally convenient |
| Backup/restore | Covered by database backup workflow | Needs separate backup and lifecycle rules |
| Operational cost | Driven by database storage and I/O | Driven by requests, storage, egress, and provider pricing |

Do not move every LOB to object storage merely because of its size. Account for cost, consistency requirements, security, availability, and data deletion workflows.

## 7. Avoiding Unintended Reads of Large Data

Even without splitting tables, many issues can be resolved by fixing projections and data access patterns.

### Avoid SELECT * in Hot Queries

```sql
-- May load unnecessary large text columns.
SELECT *
FROM customer
WHERE status = 'ACTIVE';

-- Fetch only the columns needed for the list screen.
SELECT customer_id, email, display_name, status
FROM customer
WHERE status = 'ACTIVE';
```

Narrow projections reduce the bytes read/returned in engines and plans that can skip LOB access, while reducing network transfer and application processing overhead. In some storage engines, the base row still has to be read, though out-of-row LOBs may be skipped if their columns are not referenced.

### Load Details on Demand

API design can separate list endpoints and detail endpoints. The list endpoint returns lean metadata; when a user opens a specific record, the application fetches the long text or file. Avoid eager-loading LOBs for an entire list just to render a small preview.

### Streaming Large Content

For large files or text, consider streaming instead of buffering the entire payload into application memory. Streaming lowers peak memory and allows sending data incrementally. Manage connection hold times, timeouts, backpressure, retries, and stream cleanup when clients disconnect.

### Avoid N+1 Queries When Loading Details

If a page displays 50 entities and the application issues a separate query for each detail record, it creates 51 queries. Table splitting can make N+1 issues more visible. Batch-load details for the required set of IDs, or load per entity only when the user actually opens the content.

## 8. Designing Indexes After Splitting Data

After splitting a table, ensure both the core table and detail table have indexes matching their access paths.

- The core table typically has a primary key and indexes for common filters/sorts.
- The detail table uses the entity's key as its primary key or places a unique key on `customer_id` to guarantee at most one detail row.
- A multi-row document table per entity needs an index on `(customer_id, created_at)` or keys aligned with listing order.
- Foreign keys need an index on the referencing side if joins, deletes, or relational updates must locate child rows quickly; some DBMSs do not auto-create foreign key indexes.
- Do not index entire LOB contents if queries do not search inside the content. Full-text indexes or dedicated search structures carry their own costs.

Example where a customer has multiple documents:

```sql
CREATE TABLE customer_document (
    document_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    title       VARCHAR(300) NOT NULL,
    content     TEXT,
    created_at  TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer (customer_id)
);

CREATE INDEX ix_customer_document_customer_created
ON customer_document (customer_id, created_at DESC, document_id DESC);
```

The composite index supports retrieving a customer's newest documents with a tie-breaker for deterministic ordering when timestamps match. List queries can select only `document_id`, `title`, and `created_at`; `content` is loaded only when opening the document.

## 9. Storage Differences Across DBMSs

DBMSs manage wide rows and LOBs differently. Do not extrapolate directly from one platform to another.

### PostgreSQL: TOAST

PostgreSQL uses the TOAST mechanism for large values. Depending on size and storage strategy, values can be compressed or moved to a separate TOAST table while the main row holds a pointer. Strategies such as `PLAIN`, `EXTENDED`, `EXTERNAL`, and `MAIN` govern compression and out-of-line storage for TOAST-capable types.

This prevents the main row from storing huge values inline. Still, queries selecting large columns must retrieve and potentially decompress the data. During analysis, compare queries excluding LOBs against queries selecting LOBs, examining data size, buffer reads, and transfer cost. Do not assume every text column is moved out-of-row; it depends on actual size and storage strategy.

### SQL Server: Row-Overflow and LOB Allocation

SQL Server has row-overflow storage when the combined size of variable-length columns exceeds the in-row limit, plus LOB storage for large data types. Exact placement depends on data type, options, and version. `VARCHAR(MAX)`, `NVARCHAR(MAX)`, and `VARBINARY(MAX)` can be stored in-row or out-of-row depending on size and table settings.

When a query selects only regular columns, the engine can avoid reading out-of-row LOBs. Fetching LOBs, however, can incur additional I/O. Inspect logical reads, LOB logical reads in I/O statistics where available, row sizes, and execution plans. Avoid `TEXT`/`NTEXT` in new designs when modern types are appropriate.

### MySQL/InnoDB: Off-Page Storage

InnoDB may store part or all of a large variable-length column outside the main page depending on row format, row size, and configuration. Under some row formats, a prefix of the value remains in the main row alongside a pointer to off-page data; details differ across `COMPACT`, `DYNAMIC`, `COMPRESSED`, and versions.

Wide rows can reduce rows per page and increase off-page accesses when fetching large columns. Inspect the row format, actual sizes, buffer pool reads, and bytes returned. Do not assume every `TEXT` column always resides completely off-page.

### Oracle Database: LOB Locators and SecureFiles

Oracle provides LOB types such as `CLOB`, `NCLOB`, and `BLOB`. A row may hold a LOB locator while the content resides in a separate LOB segment. Storage configuration, SecureFiles/BasicFiles, inline thresholds, and compression or deduplication options affect layout and performance. Specific capabilities depend on version and tablespace configuration.

When a query only needs metadata, avoid touching the LOB locator or reading the content unnecessarily. When loading LOBs, evaluate driver fetch behavior, streaming, chunk sizes, buffers, and connection hold times. Review execution plans and I/O statistics for both the table segment and the LOB segment.

## 10. Transactions and Consistency When Splitting Tables

If core data and detail data must be created or updated together, execute both operations within the same transaction when both reside in the same database:

```sql
BEGIN;

INSERT INTO customer (
    customer_id, email, display_name, status, created_at
)
VALUES (?, ?, ?, 'ACTIVE', ?);

INSERT INTO customer_detail (
    customer_id, profile_text, preferences, support_notes
)
VALUES (?, ?, ?, ?);

COMMIT;
```

Exact transaction syntax may vary by driver and DBMS; this example shows two operations belonging to a single atomic unit. If the second operation fails, the transaction must roll back so no core entity is left in an invalid business state.

### Relational Constraints

Primary keys and foreign keys ensure detail rows reference valid core rows. If the relationship is one-to-one, placing the primary key or a unique constraint on the foreign key in the detail table prevents creating multiple detail rows for the same entity. If the relationship is one-to-many, a dedicated primary key on the child table and an index on the parent key are appropriate.

### Deletes and Updates

When deleting a core row, define the policy for detail data: cascade delete, restrict, soft delete, or move to archive. Cascade can be convenient, but bulk-deleting many LOBs can create huge transactions and heavy log generation. For large datasets, batched deletion or controlled archival workflows may be needed.

### Splitting to Object Storage

If content lives outside the database, there is no automatic cross-system ACID transaction between the database and the object store. You can use a `PENDING` status, write the object first then update metadata, or write metadata first and upload via an outbox/background worker. Handle idempotent retries, orphaned objects, metadata pointing to non-existent objects, and failure cleanup.

## 11. Migrating from a Wide Table to a Split Model

Changing schemas on large tables requires planning to avoid downtime, data loss, or breaking incompatible application versions.

1. **Measure baseline:** table size, column length distributions, query workload, page density, I/O, and latency.
2. **Create the detail table:** define primary key, foreign key, indexes, and appropriate permissions.
3. **Deploy compatible code:** update the application to read from both old and new structures during transition if needed.
4. **Backfill in batches:** copy existing data to the detail table by key range, bounding batch sizes and monitoring logs/I/O.
5. **Sync new writes:** use controlled dual-writes, triggers, or change-data capture if needed; include reconciliation checks.
6. **Reconcile data:** compare row counts, keys, checksums, or representative values between source and target.
7. **Cut over reads:** shift query groups to the new table incrementally, monitoring errors, latency, and load.
8. **Stop writing old columns:** only after every application and job has moved to the new model.
9. **Drop old columns in phases:** after verifying backups, rollback readiness, and a stability window.

### Safe Backfilling

Do not migrate all rows in one giant transaction on a large table. Batching by increasing key or key ranges limits transaction log growth, lock duration, and rollback impact. Each batch must be idempotent so it can be retried after failure.

If data continues to be updated during backfill, prevent overwriting newer values with stale copies. Use version/update-timestamp columns, CDC, or appropriate locking/synchronization. Run a final reconciliation step after backfilling before cutting reads over completely.

### Rollback Plan

Maintain the ability to read old data during the observation period, track backfill progress, and prepare to revert the application to a compatible version. Do not drop source columns immediately after migrating one endpoint. Remove old structures only after confirming zero remaining consumers and verifying backups/recovery capability.

## 12. Measuring Results After Splitting

The goal is to lower the cost of hot queries while keeping detail access acceptable. Compare before and after on the same dataset and workload scenario.

| Area | Metrics to Compare |
|---|---|
| Core queries | p50/p95/p99 latency, logical reads, physical reads, rows per page if available |
| Detail queries | Join time, LOB reads, bytes returned, and content load latency |
| Resources | CPU, buffer/cache hit ratio, storage latency, memory, and temp I/O |
| Data writes | Insert/update latency, transaction log bytes, lock waits, and throughput |
| Application | Response size, peak memory, serialization/deserialization time, queries per request |
| Operations | Table/index/LOB storage size, backup size, replication lag, and restore time |

### Evaluation Example

Suppose a customer list endpoint previously returned `profile_text` and `support_notes`, even though the UI only showed name and status. After splitting out the detail table, the list endpoint reads only the core table.

| Illustrative Metric | Before Split | After Split |
|---|---:|---:|
| Average bytes returned per row | 18 KB | 0.7 KB |
| Logical reads per request | 420 | 95 |
| List endpoint p95 | 180 ms | 62 ms |
| Detail endpoint p95 | 180 ms | 195 ms |

These numbers are illustrative only. The detail endpoint may increase slightly due to the join or extra query, while the list endpoint drops significantly. Evaluate based on actual usage ratios: if 95% of requests are lists and 5% are details, the net benefit can be substantial. If nearly all requests always retrieve the full content, splitting may not help.

### Inspecting Execution Plans

- Verify hot queries no longer read the detail table or unnecessary LOBs.
- Verify detail joins use appropriate primary keys/indexes and avoid unintended scans.
- Compare estimated rows against actual rows after cardinality and relationship changes.
- Check for newly introduced N+1 queries or extra round trips in the application layer.
- Verify LOB retrieval queries use streaming or proper projections.
- Test under concurrent load to catch new connection pool, I/O, or lock-wait bottlenecks.

## 13. Common Mistakes

1. **Splitting a table merely because it has a TEXT column:** measure sizes and access frequencies first.
2. **Splitting into too many column groups:** every request ends up joining multiple tables, increasing complexity and round trips.
3. **Keeping large columns in list queries:** `SELECT *` or ORM eager loading can keep fetching unneeded data.
4. **Omitting a unique key on the detail table:** a one-to-one relationship can turn into one-to-many and duplicate rows on joins.
5. **Forgetting foreign key indexes:** joins, deletes, or relational updates may fall back to scanning the child table.
6. **Indexing entire LOB contents:** inflates cost and storage without fitting actual search patterns.
7. **Moving to object storage without consistency workflows:** database and object store states can drift when a step fails.
8. **Backfilling in a single huge transaction:** spikes log volume, extends locks, increases replication lag, and complicates rollbacks.
9. **Dual-writing without reconciliation:** two copies of data can diverge silently.
10. **Measuring only the list endpoint:** detail endpoints or write workloads may regress.
11. **Confusing vertical partitioning with archival:** splitting columns and moving old rows solve two different access patterns.
12. **Assuming all DBMSs store LOBs identically:** TOAST, row-overflow, off-page storage, and LOB segments each have distinct mechanics.

## 14. Pre-Deployment Checklist

- [ ] Row sizes and length distributions of large text columns have been measured.
- [ ] The ratio of queries needing large content vs. core data only has been quantified.
- [ ] LOB/off-row storage behavior of the target DBMS and version has been checked.
- [ ] Hot and cold column groups have been identified from actual workloads.
- [ ] An appropriate model has been chosen: one-to-one split, one-to-many, archival, or object storage.
- [ ] Primary keys, unique constraints, foreign keys, and indexes are designed for all access paths.
- [ ] Projections/APIs/ORMs are updated to avoid loading unnecessary large content.
- [ ] Transactions, deletion policies, and error handling between database and object storage are defined.
- [ ] Batched backfill, write sync, reconciliation, and rollback plans are in place.
- [ ] I/O, buffer cache, latency, throughput, response size, and write cost have been re-measured.
- [ ] Both list queries and detail queries have been tested under a representative load.

Wide rows and large text columns can reduce page density, increase I/O, consume buffer cache, and cause applications to transfer unneeded data. When a group of columns is accessed in only a small share of requests, moving them to a detail table or object store can keep the core table lean. Base the decision on access patterns, the DBMS's LOB storage mechanics, join costs, and consistency requirements. Roll out changes in phases and measure hot reads, detail reads, and write workloads to confirm real-world gains.
