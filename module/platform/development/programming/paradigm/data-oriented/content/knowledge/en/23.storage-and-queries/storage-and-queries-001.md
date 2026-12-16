# Choosing Storage Representations Based on Actual Query Needs

## Learning Objectives

After this lesson, you will be able to:

- Start from **the actual data questions that need to be answered** before choosing a storage model, file format, index, and memory layout.
- Distinguish **logical representation**, **physical representation**, **access structures**, and **query execution paths**; understand that picking SQL or NoSQL alone is not enough to describe layout.
- Compare **row-oriented (AoS)**, **column-oriented (SoA)**, key-value, document, relational tables, and analytical formats.
- Evaluate queries by **access point, selectivity, number of columns read, sorting, grouping/aggregation, write frequency, data freshness, and consistency**.
- Design indexes, sort keys, partitions, caches, or materialized views based on workload and understand their maintenance costs.
- Recognize when **data normalization**, **controlled denormalization**, or maintaining multiple projections fits better than a single representation.
- Apply these ideas in **DATA_ORIENTED_PROGRAMMING** to organize hot/cold data, batch processing, SoA, ECS, SIMD, and reduce unnecessary allocations.
- Build a correctness test suite and grounded query benchmarks, using execution plans and operational metrics to refine choices.

This lesson belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The module encourages putting data and contracts first: clear representations, minimizing shared mutable state, separating processing from the data model, and then considering locality, ECS, batching, and SIMD. In storage, that leads to one principle: **choose data organization from real query patterns and invariants that must hold, not from the name of a popular technology**.

## 1. Scenario: Same One Million Records, Three Very Different Questions

Suppose a learning platform has one million progress records:

~~~json
{
  "tenantId": "T-01",
  "studentId": "S-019",
  "courseId": "C-088",
  "progressPercent": 75,
  "updatedAt": "2026-12-10T08:15:00Z",
  "displayName": "Minh An",
  "description": "Learner study notes"
}
~~~

The system frequently performs:

1. **Single-student lookup:** fetch the progress of S-019 in tenant T-01.
2. **Leaderboard display:** fetch the top 20 highest-progress students in course C-088.
3. **Reporting:** compute the average progress across millions of records by course.

If you store one million scattered objects and scan the entire set for every request, results may be right but wasteful. If you put everything into a column store to optimize reports, continuous single-row updates may incur other costs. If you add too many indexes to speed up every query, the write path and disk footprint become expensive.

**There is no single representation that is always best.** We need to know which queries are frequent, which are critical, how data changes, and how consistent results must be.

### 1.1. Questions Before Choosing Technology

- How many records are there? How fast do they grow?
- Are most requests **single-key lookups**, **range lookups**, or **full scans**?
- Do queries fetch **a few columns** or nearly the entire record?
- Are there requirements for **ORDER BY**, top-k, joins, complex filters, or aggregates?
- Is data primarily **read**, **append-only**, or continuously **updated/deleted**?
- Is target latency milliseconds, seconds, or batch processing?
- How far behind the source data can reports lag?
- Are transactions, uniqueness constraints, event ordering, or auditing required?
- Which fields are hot, and which are rarely touched?
- Are there limits on RAM, process memory, storage, network, or operational cost?

A decision may change once real metrics differ from initial assumptions. Therefore, good design must be **measurable and changeable**, not just a pretty diagram.

## 2. Distinguishing Logical Model, Physical Layout, and Access Paths

Three related but distinct concepts:

| Layer | Description | Example |
|---|---|---|
| **Logical model** | Entities, relationships, keys, and business invariants | One student enrolls in many courses; progress 0–100 |
| **Physical representation/storage** | How bytes/records/columns are organized and compressed | Heap rows, column chunks, Parquet files, SoA arrays |
| **Access path** | How queries locate and process data | B-tree index, hash lookup, partition pruning, full scan |

A relational database **does not necessarily** have a single physical layout. Many OLTP engines typically optimize by row, whereas many analytical engines organize data by column. Similarly, a document store can have field indexes; it does not always scan every document.

### 2.1. Same Logic, Different Physical Layouts

A record:

~~~text
(student_id, course_id, progress, updated_at)
~~~

Can be stored as:

~~~text
Row layout:
  [S-01 | C-01 | 40 | t1]
  [S-02 | C-01 | 60 | t2]
  [S-03 | C-02 | 90 | t3]
~~~

Or:

~~~text
Column layout:
  student_ids[]   [S-01 S-02 S-03]
  course_ids[]    [C-01 C-01 C-02]
  progresses[]    [40   60   90  ]
  timestamps[]    [t1   t2   t3  ]
~~~

Both can represent the same rows if mapping is preserved properly. However, the execution path scanning **progresses[]** differs from the path reading an entire record.

### 2.2. A Logical Query Does Not Sufficiently Describe Cost

Two programs both stating "fetch student S-01's progress" can execute very differently:

~~~text
Option A: scan N elements and compare studentId.
Option B: use index key -> row and read one record.
Option C: fetch document by composite key.
~~~

The logical result is identical, yet the number of records/bytes read can differ vastly.

### 2.3. Units of Measurement Must Be Defined

Do not just ask "did the query take 20 ms?" Measure:

- Records examined and records returned.
- Bytes actually read/decompressed/transferred.
- I/O operations, cache misses, network round-trips.
- CPU time to parse, filter, sort, join, and aggregate.
- p50/p95/p99 latency under concurrent load.
- Cost of writing and maintaining indexes/projections.

## 3. Building a Query Workload Description

A useful approach is building a table of **query → frequency → goal → constraints**:

| Pattern | Filter/key path | Columns needed | Illustrative frequency | Goal |
|---|---|---|---|---|
| Q1. Single-student progress | tenantId + studentId | courseId, progress, updatedAt | 10,000/min | Low latency |
| Q2. Top students by course | tenantId + courseId; sort progress DESC | studentId, progress | 1,000/min | Fast top 20 |
| Q3. Report by course | group by courseId | courseId, progress | 1/hour | Good scan/aggregate |
| Q4. View full profile | tenantId + studentId | all fields including displayName | 100/min | Single-record read |
| W1. Update progress | tenantId + studentId + courseId | progress, updatedAt | 20,000/min | Correct, steady writes |

**These frequencies are synthetic illustrative data for the lesson**, not real metrics from a live system.

### 3.1. Where to Collect Workload Data?

- Slow queries and query plan information in the database.
- Telemetry by endpoint, request type, and returned record counts.
- Query logs with sensitive information redacted.
- Cache read/write counts and cache hit/miss ratios.
- ETL/batch jobs and reporting schedules.
- Expected load from product launches or campaigns.

Do not use a self-made 100-record sample to conclude the optimal layout for 100 million records in production.

### 3.2. Three Crucial Observations

**Access path:** do most queries start from a key or from a condition selecting many records?

**Co-access field set:** is the whole profile frequently needed, or only a few numeric fields?

**Write pattern:** is data continuously appended, updated by key, or written in batches?

The answers lead to different choices for row/column layouts, indexes, projections, and retention.

## 4. Row-Oriented: Good When Reading/Writing Many Fields of One Record

**Row-oriented storage** places fields of the same record close together in storage or memory.

~~~text
Row 0: [id0 | course0 | progress0 | updated0 | name0]
Row 1: [id1 | course1 | progress1 | updated1 | name1]
Row 2: [id2 | course2 | progress2 | updated2 | name2]
~~~

### 4.1. Strengths

- Fits when reading many fields of **a single record**.
- Convenient for keyed inserts/updates and transactions.
- Can leverage indexes to fetch one or a few rows.
- Naturally expresses relationships and constraints in OLTP.

For example, a student profile page needs ID, name, course, status, score, and update timestamp in a single request.

### 4.2. Trade-Offs

If you only need to compute average **progress** across one million rows, a row-oriented engine may have to read or skip many unrelated bytes, depending on page layout, indexes, and the engine.

A record with many large text fields increases the working set if those fields sit on the hot data read path. A database may store large fields out-of-row, but the actual cost must be checked for the specific DBMS.

### 4.3. AoS Is an In-Memory Analogy

In an **Array of Structures (AoS)**:

~~~cpp
struct Enrollment {
    int studentId;
    int courseId;
    float progress;
    long updatedAt;
};

std::vector<Enrollment> rows;
~~~

A vector of C++ structs typically stores records contiguously. Processing needing most fields of an enrollment can exploit locality. However, scanning only **progress** steps by the record stride rather than reading a pure contiguous float array.

**Note:** AoS/SoA in RAM and row/column storage in databases share locality analogies, but are not completely identical pairs of concepts. Databases also involve pages, compression, MVCC, indexes, and buffer caches.

## 5. Column-Oriented: Good When Scanning a Few Columns Across Many Rows

**Column-oriented storage** places values of the same column close together, usually in chunks/row groups:

~~~text
studentId column:  [S01 S02 S03 S04 ...]
courseId column:   [C01 C01 C02 C01 ...]
progress column:   [ 40  65  80  70 ...]
updatedAt column:  [ t1  t2  t3  t4 ...]
~~~

### 5.1. When Is It Beneficial?

- Queries reading **a few columns** in a table with very many fields.
- Reporting, filtering, and aggregating across millions of records.
- Homogeneous values that easily apply column-wise compression.
- Vectorized execution by batch/column chunk.
- Workloads with more reads than single-row updates, depending on the engine.

Example:

~~~sql
SELECT course_id, AVG(progress_percent)
FROM enrollments
GROUP BY course_id;
~~~

If columns are stored contiguously, the engine may only need to read **course_id** and **progress_percent** instead of all personal details.

### 5.2. Columnar Compression

Values in one column often share similar distributions. You can leverage:

- **Dictionary encoding** for `courseId` or statuses with few distinct values.
- **Run-length encoding** when many consecutive values repeat.
- **Delta encoding** for sequences of numbers/timestamps with suitable continuity.
- **Bit packing** for small integer domains.
- General-purpose compression algorithms after encoding.

Effectiveness depends on data distribution, sort order, engine, and chunk size. Never assume "columnar storage always compresses better in every situation."

### 5.3. Cost of Updating Individual Records

If a single student's progress changes continuously, many physical columns or analytical files are not optimized for modifying a small single row in place.

Some columnar systems have delta stores, update logs, or compaction mechanisms; thus **columnar does not mean completely immutable**. However, the handling mechanism and write amplification generally differ from row-oriented OLTP engines.

### 5.4. SoA in RAM

With a **Structure of Arrays (SoA)**:

~~~cpp
struct EnrollmentColumns {
    std::vector<int> studentIds;
    std::vector<int> courseIds;
    std::vector<float> progresses;
    std::vector<long> updatedAt;
};
~~~

A kernel computing average scores only needs the **progresses** array; a filter can additionally read **courseIds**. This closely resembles vectorized execution paths in columnar engines.

**Invariant:** all columns must have the same row count by contract, and index i must describe the same enrollment. If one column is sorted alone, data becomes corrupted even though every array stays valid.

## 6. Row and Column Are Not Mutually Exclusive Choices

An application can store:

~~~text
OLTP source (row-oriented, keyed writes)
         |
         +--> Profile queries and progress updates
         |
         v
CDC / batch / streaming ETL
         |
         v
Analytical projection (column-oriented)
         |
         +--> Group reports and large data scans
~~~

This is a design with **multiple representations for different workloads**. It avoids forcing a single system to optimize both small transactions and huge scans.

Trade-offs:

- Data is partially duplicated.
- Requires synchronization rules, update latency bounds, and error handling.
- Higher infrastructure and operational costs.
- Reporting queries may see an older state than OLTP.

You must define the **source of truth** and **freshness SLA**, never letting two stores be modified independently in conflicting ways.

### 6.1. Preliminary Selection Guide

| Dominant workload | Representation to try first | What to verify |
|---|---|---|
| Read/write one record by key | Row-oriented + index | Transactions, locks, write latency |
| Scan a few columns across large N rows | Column-oriented/SoA | Scan bytes, compression, vectorization |
| Read full profile by ID | Row/document/key-value | Constraints, record size, read amplification |
| Daily reports on append data | Columnar files + partitions | Retention, late data, compaction |
| Very different mixed workloads | OLTP + analytical projection | Sync pipeline and stale-read contract |

## 7. Key-Value: Optimized for Key Retrieval, Not Automatically Good at Every Query

**Key-value storage** fits when the key is already known and a value is needed:

~~~text
Key:
  tenant:T-01:student:S-019:course:C-088

Value:
  {progress:75, updatedAt:"..."}
~~~

### 7.1. Strengths

- Simple lookup by key.
- Easy to manage lifecycles, TTLs, or per-key caching if supported.
- Fits state caches, sessions, and entity ID → state mappings.

### 7.2. Limitations

If you need "all students with progress over 80, sorted by updatedAt," a primary-key-only store does not automatically provide that access path.

You may need:

- Secondary indexes.
- Sorted sets or auxiliary structures.
- Materialized views.
- Scanning all values and filtering.

Those auxiliary structures must be maintained when the source changes. **Fast key lookup does not imply fast filtering/sorting/aggregation**.

### 7.3. Keys Must Match Business Boundaries

For multi-tenancy, using **studentId** alone may be insufficient if the same ID exists across two tenants. A key like **(tenantId, studentId, courseId)** usually defines a clearer uniqueness domain.

However, putting every field into the key complicates renaming and updates. Choose **stable logical identifiers**, avoiding mutable descriptive fields like `displayName` as primary keys.

## 8. Document: Useful for Nested Data and Aggregate Read Patterns

A JSON document can hold student information:

~~~json
{
  "studentId": "S-019",
  "displayName": "Minh An",
  "enrollments": [
    {"courseId": "C-088", "progress": 75},
    {"courseId": "C-102", "progress": 20}
  ]
}
~~~

### 8.1. When Is It Worth Trying?

- Fields are usually **read together** in an aggregate.
- Nested structures are retrieved as a unit.
- Schema has controlled variations.
- Query paths primarily use document IDs or supported field indexes.

### 8.2. Embed or Reference?

**Embedding enrollments inside the student document** fetches the profile and courses in one read. However, if the same course is referenced by millions of students and course metadata changes, duplicating metadata into every document can cause write amplification.

**Referencing courseId** keeps a single source of course data, though display queries may require extra joins/lookups.

Ask:

- Does the child's lifecycle belong completely to the parent?
- Can the child list grow unbounded?
- Must child elements be updated independently of the parent?
- How many queries genuinely require reading the entire aggregate?
- Does the engine have suitable indexes for nested/array fields?

### 8.3. JSON Does Not Mean Schemaless

A structurally flexible document store **still needs a business schema**: required fields, data types, versions, constraints, and migration rules. Having no declarative database schema does not mean data has no contract.

If historical documents span multiple versions, adapters/normalizers still must read them accurately.

## 9. Relational, Normalization, and Denormalization

A learning system has entities:

~~~text
Student   1 --- N Enrollment N --- 1 Course
~~~

A relational model can store:

~~~text
students(student_id, display_name, ...)
courses(course_id, title, ...)
enrollments(student_id, course_id, progress, ...)
~~~

### 9.1. What Does Normalization Help With?

Not repeating **course_title** in every enrollment avoids:

- Updating course title in one place while forgetting another.
- Increasing redundant data per row.
- Conflicting data across copies.

Foreign keys/constraints can help protect integrity at the database level when designed and supported.

### 9.2. Join Cost

If every screen must display `title` alongside `progress`, queries may need to join:

~~~sql
SELECT e.student_id, e.progress_percent, c.title
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.tenant_id = :tenant_id
  AND e.student_id = :student_id;
~~~

Joins are not inherently slow: with proper keys and indexes, a query can resolve efficiently. **Do not denormalize just because you see the word JOIN.**

### 9.3. Denormalize with Evidence

You can maintain a projection serving read-heavy queries:

~~~text
student_course_card:
  tenant_id
  student_id
  course_id
  course_title_snapshot
  progress_percent
  updated_at
~~~

Yet when a course title changes:

- Do you update all projections immediately?
- How much sync lag is acceptable?
- Is "Snapshot" intentionally preserving the old title from write time?
- If updating the projection fails partway through, what do queries read?

Redundancy must come with **update and freshness rules**, not become an unowned copy.

### 9.4. Reading by Aggregate Does Not Always Mean Denormalizing

An API can assemble a student profile from multiple tables once, cache with bounded TTL, or use a materialized view. The goal is optimizing the actual read path without altering the source-of-truth model unless beneficial.

## 10. Indexes: Trading Write and Storage Costs for Suitable Read Paths

An **index** is an auxiliary structure for quickly locating rows or data ranges matching query conditions.

### 10.1. Keyed Queries

~~~sql
SELECT progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;
~~~

If that triple is a unique key, a primary-key index can fit very well.

### 10.2. Range and Sorted Queries

~~~sql
SELECT course_id, progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
ORDER BY updated_at DESC
LIMIT 10;
~~~

An index ordered on **(tenant_id, student_id, updated_at DESC)** is a measurable candidate because:

- The first two fields serve equality filters.
- The last field serves descending order.
- LIMIT 10 can stop early when the index supplies the right order.

However, the engine may still pick another plan depending on data statistics, selectivity, or matching row count. **An existing index does not guarantee the planner will use it.**

### 10.3. Composite Indexes and Column Order

With a B-tree index:

~~~text
(tenant_id, student_id, updated_at DESC)
~~~

queries filtering on **tenant_id** and **student_id** usually benefit more than queries filtering only on **updated_at**, due to the leading-column/prefix rule of common B-tree indexes.

This is not an absolute law across all index types and DBMSs. PostgreSQL and other engines have distinct optimizations, statistics, bitmap scans, and cost evaluators; always inspect the query plan.

### 10.4. Selectivity

**Selectivity** describes how much a condition narrows the dataset.

If **tenant_id = T-01** returns 80% of the table, an index may not be cheaper than scanning most of the data. If the full key tuple matches one row, an index is usually worth testing.

Beyond row counts, cost also depends on bytes, scatter across pages, caching, index height, concurrent updates, and sorting needs.

### 10.5. Covering Indexes

Some engines can include extra columns in an index to serve queries without reading the full row. In PostgreSQL, **INCLUDE** stores non-search-key columns in a B-tree index:

~~~sql
CREATE INDEX enrollments_student_recent_idx
ON enrollments (tenant_id, student_id, updated_at DESC)
INCLUDE (course_id, progress_percent);
~~~

This is **PostgreSQL** syntax, not universal standard SQL. Moreover, whether an **index-only scan** actually avoids heap reads depends on the visibility map, MVCC conditions, and the execution plan.

### 10.6. Partial Indexes

If queries frequently target only active records:

~~~sql
-- PostgreSQL illustration assuming an is_active column exists.
CREATE INDEX enrollments_active_course_idx
ON enrollments (tenant_id, course_id)
WHERE is_active = TRUE;
~~~

A partial index can be smaller than a full-table index, but is only useful when the planner can prove the query condition matches the index predicate.

### 10.7. Indexes Are Not Free

Every index can cost:

- Storage space.
- I/O on INSERT/UPDATE/DELETE.
- WAL/log overhead, replication, compaction/vacuum depending on the engine.
- Cache and RAM for index pages.
- Rebuild/migration and maintenance cost.

**Do not create an index for every field just because it exists.** Start from measured queries and check whether indexes overlap functionally.

## 11. PostgreSQL Example: Designing for Q1, Q2, and W1

This section uses **PostgreSQL syntax** to illustrate the thinking. It does not assume the project uses PostgreSQL or needs to run DDL in a live environment.

### 11.1. Normalized Data Source

~~~sql
CREATE TABLE enrollments (
    tenant_id        TEXT NOT NULL,
    student_id       TEXT NOT NULL,
    course_id        TEXT NOT NULL,
    progress_percent SMALLINT NOT NULL
        CHECK (progress_percent BETWEEN 0 AND 100),
    updated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, student_id, course_id)
);
~~~

**Invariants:**

- A student has at most one enrollment in a course within the same tenant under this example model.
- Progress is always 0 to 100; do not use 0 to mean "missing."
- `updated_at` represents an instant in time, and the application must determine the time source/version on updates.

If business rules allow a student to re-enroll multiple times in the same course, this primary key **no longer fits**. A separate **enrollment_id** and enrollment status/lifecycle may then be needed. Keys must follow business semantics, not be chosen merely for neat indexes.

### 11.2. Q1: Fetch Progress for One Student

~~~sql
SELECT course_id, progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
ORDER BY updated_at DESC
LIMIT 10;
~~~

Index candidate:

~~~sql
CREATE INDEX enrollments_student_recent_idx
ON enrollments (tenant_id, student_id, updated_at DESC)
INCLUDE (course_id, progress_percent);
~~~

If a student usually has very few courses, the primary-key index filtering **(tenant_id, student_id)** plus sorting a few rows may already be fast enough; a new index may not justify the write cost.

### 11.3. Q2: Top Students in a Course

~~~sql
SELECT student_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
ORDER BY progress_percent DESC, student_id ASC
LIMIT 20;
~~~

Index candidate:

~~~sql
CREATE INDEX enrollments_course_top_idx
ON enrollments (
    tenant_id,
    course_id,
    progress_percent DESC,
    student_id ASC
);
~~~

This index can help filter by tenant/course and traverse in top-k order. However:

- If scores change frequently, maintaining the index can cost I/O.
- Depending on course distribution, some courses have too few rows for a new index to show clear benefit.
- If the leaderboard uses a different tie-break rule, ORDER BY and the index must be designed accordingly.
- If a criterion depends on data in another table, this index alone cannot solve the whole query.

### 11.4. W1: Updating Progress According to Business Rules

~~~sql
UPDATE enrollments
SET progress_percent = :new_progress,
    updated_at = :new_time
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;
~~~

The example assumes **:new_progress** is valid 0–100 and the application has verified update order/version. Using `updated_at` merely as "current time" does not prevent lost updates when two writers overwrite each other.

If optimistic concurrency is required, you can add **version** and use the condition:

~~~sql
UPDATE enrollments
SET progress_percent = :new_progress,
    updated_at = :new_time,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id
  AND version = :expected_version;
~~~

This snippet **is only valid after adding a suitable version column to the schema**; the initial illustrative table lacks that column. Check the updated row count to see whether the version matched.

**Lesson:** many indexes serving Q1/Q2 can make W1 more expensive. Choose based on the actual read–write ratio and SLAs of both sides.

### 11.5. Query Plans Instead of Guessing

In PostgreSQL, you can inspect the query plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT student_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
ORDER BY progress_percent DESC, student_id
LIMIT 20;
~~~

**EXPLAIN ANALYZE executes the actual query**, not just static analysis. Run it only in an appropriate environment with proper permissions; on write statements it can cause side effects unless wrapped in a properly rolled-back transaction.

Metrics to inspect:

- Scan type: sequential/index/bitmap and why it fits.
- Estimated rows vs. actual rows.
- I/O/buffer hits/reads.
- Whether Sort appears and how much it costs.
- Row counts flowing through each node.
- Total time and variance under real load.

Do not conclude a new index is good just because the query plan "uses an Index Scan"; compare **end-to-end latency, write throughput, and footprint**.

## 12. Partitioning to Limit Query Scope

An event table can hold hundreds of millions of time-ordered records:

~~~text
events:
  2026-10 -> October partition
  2026-11 -> November partition
  2026-12 -> December partition
~~~

If a query only needs December events, an engine with suitable **partition pruning** can skip the October and November partitions.

### 12.1. Time-Based Partitioning

Worth trying when:

- Queries almost always filter by time range.
- Data is continuously appended.
- There are periodic retention or archival needs.

Example query with a half-open interval condition:

~~~sql
SELECT event_type, COUNT(*)
FROM learning_events
WHERE occurred_at >= :start_utc
  AND occurred_at < :end_utc
GROUP BY event_type;
~~~

The **[start, end)** condition avoids double-counting events falling exactly on the boundary between consecutive intervals.

**Note:** partition pruning depends on partition definitions, predicate expressions, and the engine. Wrapping the timestamp column in an incompatible function can hinder the optimizer from recognizing partition bounds.

### 12.2. Partitioning by Tenant or Hash

If most queries always include `tenant_id`, organizing data by tenant/shard can reduce cross-tenant data access and help enforce quotas.

However:

- Large tenants can create **hot partitions**.
- A system-wide report may have to read many partitions.
- Cross-partition transactions/joins can be complex.
- Changing shard count requires key migration and routing versioning if ordering matters.

### 12.3. Partitions Do Not Replace Indexes

Partitioning limits **which data segments are considered**, whereas indexes locate rows within that scope. A partition holding tens of millions of rows may still need indexes or scan-friendly layouts.

### 12.4. Overly Small Partitions

Creating hundreds of thousands of tiny partitions/files can increase:

- Metadata, catalog size, and planning time.
- File handles and storage requests.
- Compaction/maintenance costs.
- Overhead from opening and reading many small fragments.

Choose granularity based on query windows, data volume, retention, and engine capabilities; smaller is not always better.

## 13. Storage Formats: JSON, CSV, Parquet, and Arrow

Not only the database engine, **data formats** also determine access paths.

| Format | Notable organization | Suitable for | Watch out for |
|---|---|---|---|
| JSON/JSON Lines | Self-describing records by field name | APIs, logs, flexible data exchange | Text parsing, repeated field names, schema/version |
| CSV | Tabular values as rows of delimited fields | Simple exchange, import/export | Data types, escaping, nulls, headers, column order |
| Parquet | Columnar analytical storage file format | Scanning few columns, compression, lake/warehouse | Small-row updates, row groups, schema evolution |
| Apache Arrow | In-memory columnar representation and interchange | Vectorized processing, analytics interoperability | Buffer ownership/lifecycle, null bitmaps, alignment |

### 13.1. JSON Lines and Streaming

In JSON Lines, each line is usually an independent JSON value. Easy to append and stream, yet looking up a record by `studentId` requires an index or scanning many lines if no auxiliary structure exists.

### 13.2. CSV and Type Contracts

~~~text
student_id,progress_percent
S-001,0
S-002,
~~~

An empty CSV value does not self-specify whether it is **null**, **empty string**, or malformed data. You need schema/encoding rules and escaping conventions to reconstruct accurately.

### 13.3. Parquet and Row Groups

A Parquet file organizes data into **row groups** and column chunks/pages. A query reading two columns can avoid loading others; metadata/statistics can help skip parts of the data.

However, Parquet is not a key-value store built for single-record lookups. Finding one `studentId` in a large file store requires clustering, statistics, appropriate indexes/metadata, or a supporting table-management engine.

### 13.4. Arrow and SoA

Arrow typically provides an in-memory columnar layout; data can be exchanged between batch-processing systems with fewer conversion steps when format and ownership match.

However, "Arrow = zero-copy in every case" is a false claim. Endianness conversion, encoding, compression, serialization, or transferring ownership across devices may still require copying.

### 13.5. File Formats Do Not Solve Transactions Automatically

Storing data in Parquet or Arrow does not automatically provide:

- Atomic multi-file updates.
- Concurrent writer control.
- Consistent table-wide snapshots.
- Keyed merge/upsert.

Those capabilities depend on the **table format, metadata transaction layer, and engine**, such as specific snapshot/commit mechanisms where present.

## 14. Practice: Choosing Storage by Hot and Cold Data

An Enrollment may contain:

~~~text
Hot:
  enrollmentId, studentId, courseId,
  progressPercent, status, updatedAt

Cold:
  displayName, notes, avatarUrl, metadataBlob
~~~

If 95% of queries only need progress and status, reading large text fields on the hot path can waste cache/memory bandwidth.

### 14.1. Hot/Cold Separation

You can use:

~~~text
enrollment_hot:
  enrollment_id, student_id, course_id, progress, status, updated_at

enrollment_details:
  enrollment_id, display_name, notes, metadata
~~~

When a full profile is needed, queries join or fetch the additional details.

**Trade-off:** if screens always read both hot and cold fields, splitting tables can cause unnecessary extra reads/joins. Access patterns must decide.

### 14.2. In Memory: Primitive Arrays

~~~java
int[] studentIds;
int[] courseIds;
float[] progress;
long[] updatedAtEpochMillis;
~~~

For an averaging query, you can iterate directly over **progress[]**; if course filtering is needed, read **courseIds[]** as well.

Primitive arrays avoid wrappers per numeric value, reducing allocations/indirection in some Java workloads. However, the arrays themselves still require allocation and management; ID/row mappings must remain consistent.

### 14.3. Layout Conversion Cost

A pipeline:

~~~text
DB rows -> convert to SoA -> run one query -> convert back
~~~

can spend more time converting than computing. If SoA is reused across many batches or a snapshot version, conversion cost can be amortized.

Do not benchmark only the kernel after data is already in RAM; include **parsing, copying, index building, GC, and result publication**.

## 15. Python Example: One Dataset, Two In-Memory Query Paths

To see the difference between **full scan** and **index lookup**, we can simulate a small enrollment dataset in Python 3.

### 15.1. Source Records

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Enrollment:
    tenant_id: str
    student_id: str
    course_id: str
    progress: int

rows = (
    Enrollment("T-01", "S-01", "C-01", 20),
    Enrollment("T-01", "S-02", "C-01", 75),
    Enrollment("T-01", "S-01", "C-02", 60),
    Enrollment("T-02", "S-01", "C-01", 90),
)
~~~

**Contract:** in this example, the combination **(tenant_id, student_id, course_id)** is unique and progress lies within 0–100. Each item uses an immutable record to prevent modification after indexes are built.

### 15.2. Full Scan per Query

~~~python
def find_by_student_scan(rows, tenant_id, student_id):
    return tuple(
        row for row in rows
        if row.tenant_id == tenant_id
        and row.student_id == student_id
    )

assert len(find_by_student_scan(rows, "T-01", "S-01")) == 2
~~~

Scan time grows linearly with record count N in a simple model: **O(N)** per query, even when returning only a few rows.

### 15.3. Derived Index by Student

~~~python
from collections import defaultdict

def build_student_index(rows):
    index = defaultdict(list)
    for row in rows:
        index[(row.tenant_id, row.student_id)].append(row)
    return {
        key: tuple(group)
        for key, group in index.items()
    }

by_student = build_student_index(rows)

def find_by_student_index(index, tenant_id, student_id):
    return index.get((tenant_id, student_id), ())

assert find_by_student_index(
    by_student, "T-01", "S-01"
) == find_by_student_scan(rows, "T-01", "S-01")
~~~

Costs:

- Building the index is **O(N)** average over record count in a hash model.
- Key lookup in a dict is typically **O(1) average**, plus iterating over the k returned records.
- The index consumes extra RAM for hash tables, tuples, and references.
- If source data updates, the index must be updated or rebuilt.

Never claim hash lookup is always O(1) in every case; collisions, hashing costs, and worst cases still exist.

### 15.4. Aggregating by Course: Another Index May Help More

~~~python
def average_for_course(rows, tenant_id, course_id):
    total = 0
    count = 0
    for row in rows:
        if row.tenant_id == tenant_id and row.course_id == course_id:
            total += row.progress
            count += 1
    return None if count == 0 else total / count

assert average_for_course(rows, "T-01", "C-01") == 47.5
~~~

The **by_student** index does not directly assist course queries. A **by_course** index can help if that query runs frequently, though the new index must be maintained in parallel.

### 15.5. One Source of Truth and Derived Indexes

In the example, the index holds references to immutable Enrollments. If in-place mutation of Enrollment or replacing rows in the source list is allowed without updating indexes, read paths can contradict each other.

A production design needs:

- A single authoritative location defining canonical records.
- A consistent way to update and rebuild indexes.
- Versioning or snapshots if concurrent readers exist.
- A clear policy while indexes are rebuilding.

**Lesson:** an index is a **query-serving projection**, not a representation that automatically stays synchronized with every change.

## 16. Searching, Sorting, and Top-K Are Distinct Access Patterns

Not all conditional queries are alike.

### 16.1. Equality Lookup

~~~text
studentId == "S-019"
~~~

Hash/key indexes can work well if ordering is not required, while B-trees can also return results efficiently.

### 16.2. Range Query

~~~text
updatedAt BETWEEN t0 AND t1
progress >= 80
~~~

An ordered structure like a B-tree or zones/statistics capable of pruning can help; exact-value hash indexes usually do not suit range scans.

### 16.3. Top-K

~~~text
WHERE course_id = C-088
ORDER BY progress DESC, studentId
LIMIT 20
~~~

If an index is already sorted by filter key and sort key, the engine can fetch top-k without sorting the whole set. If scores change continuously, index update cost matters again.

### 16.4. Aggregate

~~~text
GROUP BY course_id
AVG(progress)
~~~

Batch column scanning can fit better than per-record lookups. If reports repeat continuously with tight SLAs, a materialized aggregate can cut read cost at the price of maintenance.

### 16.5. Full-Text and Fuzzy Search

Finding a student by partial name or typos differs from exact equality lookup by `studentId`. It may require a **full-text search index, inverted index, or search engine** with proper tokenization, language rules, ranking, and freshness.

A B-tree index on **display_name** does not automatically become a good natural-language search engine.

## 17. Materialized Views and Projections: Precomputing for Fast Reads

Suppose a dashboard frequently queries:

~~~text
Active student count and average progress by course every 5 seconds.
~~~

If every request must scan millions of enrollments, you can use a summary table:

~~~text
course_progress_summary:
  tenant_id
  course_id
  active_students
  sum_progress
  count_progress
  refreshed_at
~~~

**Why store sum and count?** When new records arrive or change, preserving count and sum is easier than maintaining a pre-rounded average alone. The average can be derived as **sum/count** when count > 0.

### 17.1. Compute on Write or on Read?

**Compute-on-read:**

- Simpler writes, no need to update multiple projections.
- Report reads must redo the aggregation.

**Compute-on-write / incremental projection:**

- Faster and steadier reads for repeated queries.
- Writes must update projections or emit events to update them.
- Must handle retries, duplicate events, out-of-order events, and rebuilds.

### 17.2. What Is a Single Source of Truth?

If the source is the **enrollments** table, the summary projection is **derived data**:

~~~text
enrollments (source of truth)
       |
       +--> summary projection
       +--> search index
       +--> analytical dataset
~~~

When a projection fails, you must be able to verify and rebuild it from the source or a sufficiently reliable event log.

### 17.3. Projection Consistency

Options include:

- **Update in the same transaction** when engine and contract allow.
- **Asynchronous updates** with acceptable lag.
- **Periodic snapshots** publishing revisions once complete.

Do not call a dashboard "real-time" if the summary actually refreshes every 10 minutes. Publish an **as-of timestamp/revision** or define a specific freshness SLA.

### 17.4. Idempotency When Building Projections

If a consumer receives the same event twice and adds to **sum_progress** twice, the summary becomes wrong.

You need event IDs, checkpoints, or upsert/version rules sufficient to apply changes semantically once. "Exactly once end-to-end" does not magically arise just from using a partitioned queue.

## 18. Caching: Faster on Repeated Queries, with Consistency Costs

A keyed cache:

~~~text
key = (tenantId, studentId)
value = progress card
TTL = 30 seconds (example only)
~~~

can reduce requests hitting the database. However:

- Data may be stale during the TTL window.
- Invalidation on updates must match keys and tenant scope accurately.
- Mass cache misses can trigger a thundering herd against the database.
- Not all data tolerates staleness equally.

### 18.1. Cache-Aside

~~~text
Read:
  cache hit -> return
  cache miss -> DB -> populate cache -> return

Write:
  update source -> invalidate/update cache
~~~

Between updating the DB and invalidating the cache, a race can occur where a stale read repopulates the cache. Real designs may require versioning, atomic invalidation, or a staleness policy matching requirements.

### 18.2. Do Not Use Caching to Hide a Bad Query Plan

If a query lacks a suitable index, a high cache hit rate can mask the issue until the cache empties or the workload shifts. The miss path must still have acceptable performance and load limits.

### 18.3. Cache Keys and Sensitive Data

Caching by `studentId` without `tenantId` can leak another user's data in multi-tenant systems. Caching does not replace authorization checks; every read path must still enforce access rights.

## 19. Freshness, Snapshots, and Consistency Models

Choosing a storage/query path also depends on **how fresh and consistent state must be**.

### 19.1. Read-Your-Writes

When a user finishes a lesson, must the progress screen immediately reflect the write just made?

If **read-your-writes** is required, a delayed analytical projection may be unsuitable as the sole read source immediately after writing.

### 19.2. Consistent Snapshots

A dashboard computes sums across multiple tables. If part of the query observes pre-update data while another observes post-update data, totals may not belong to the same revision.

You can use transaction snapshots, versions/cutoffs, or atomically published projections. **A read-only view over objects still being mutated by another writer is not automatically an immutable snapshot.**

### 19.3. Eventual Consistency

If reports tolerate 5 minutes of lag, an asynchronous projection can offload OLTP traffic. However, lag must be monitored/surfaced, with a strategy if the projection falls behind SLA.

### 19.4. Correct Data Before Fast Data

An index or cache returning the wrong tenant, missing changes, or reading fields from mismatched versions is **broken**, even if the query takes 1 ms.

Representation choices must preserve logical invariants and access permissions before optimizing latency.

## 20. Analyzing Read, Write, and Storage Costs

Choosing a representation can be viewed through this model:

\[
C_{\mathrm{total}} \approx
f_r C_r + f_w C_w + C_{\mathrm{storage}}
+ C_{\mathrm{maintenance}} + C_{\mathrm{operational}},
\]

where:

- **f_r:** read frequency; **C_r:** average cost of a read pattern.
- **f_w:** write frequency; **C_w:** average cost of a write pattern.
- **C_storage:** storage/index/projection footprint cost.
- **C_maintenance:** backfills, compaction, refreshes, vacuuming, or rebuilds.
- **C_operational:** operations, failures, monitoring, and recovery.

This is a **reasoning framework**, not a formula yielding a specific monetary amount without normalizing quantities. In practice, p95/p99, peak loads, and hard constraints matter as much as averages.

### 20.1. Read Amplification

A query needs 4 KiB of useful data yet reads 200 KiB of pages/indexes/documents due to layout, filters, or missing indexes.

High read amplification can cause:

- More cache misses and I/O.
- Higher network traffic if fetching bulky data to filter in the application.
- Higher CPU parsing/decompression overhead.

### 20.2. Write Amplification

A small progress update writes the row, multiple indexes, WAL, replication, and projection refreshes.

Write amplification rises when adding indexes or data copies, even as read queries speed up.

### 20.3. Working Set

If hot data/indexes fit in RAM/cache, latency differs sharply from when they exceed capacity. Benchmarks must test small, medium, and large sizes—not just one sample set.

### 20.4. The Network Is a Physical Layer

Query:

~~~sql
SELECT * FROM enrollments;
~~~

pushes many columns/rows over the network even if the engine processes quickly. Requesting only needed columns and filtering at storage where appropriate reduces transmitted bytes and deserialization costs.

## 21. Fair Query Testing and Benchmarking

### 21.1. Verify Results First

When comparing two representations, the same logical query must return **contract-equivalent results**:

- Correct tenant, `studentId`, and `courseId`.
- Exact record counts without duplicates or drops.
- Correct handling of null and zero values.
- Correct sorting rules on ties.
- Correct snapshot/version and allowed freshness.
- Correct aggregation and floating-point tolerance bounds if applicable.

Never declare a faster option the winner if it drops a business constraint.

### 21.2. Representative Workloads

Measure with:

- Expected frequencies of Q1/Q2/Q3/W1.
- Tenant and course distributions: small, large, skewed loads.
- Both common and rare queries.
- Datasets exceeding cache with realistic history.
- Cold field sizes like `notes` and `metadata`.
- Concurrent load and updates happening during reads.

### 21.3. Break Down Step-by-Step Timings

~~~text
Receive request
   |
   v
Parse + authorization
   |
   v
Locate rows / read blocks
   |
   v
Filter / decompress / aggregate / sort
   |
   v
Serialize response
   |
   v
Network / client consumption
~~~

An index speeding up row location will barely improve end-to-end latency if serializing 10 MB of JSON remains slow.

### 21.4. Metrics to Retain

| Group | Metrics |
|---|---|
| Results | Row count, equality/checksum, snapshot revision |
| Latency | p50, p95, p99, and conditional max |
| Throughput | Queries/s, rows/s, bytes/s |
| Database | Explain plan, rows examined, pages/buffers, sort/join cost |
| Storage | Table bytes, index bytes, compression ratio, partitions/files |
| Writes | Commit latency, write amplification, replication/refresh lag |
| Application | CPU, GC, allocations, deserialize time |
| System | RSS, disk I/O, network, cache hit/miss |
| Synchronization | Staleness, replay lag, mismatches, retry/duplicate rates |

### 21.5. Before/After Comparisons

A disciplined experiment:

1. State hypothesis: index **(tenant, course, progress DESC)** reduces Q2 cost.
2. Record baseline Q2 **and W1**, index bytes, p95.
3. Add the index in a test environment with equivalent data and statistics.
4. Inspect EXPLAIN and measure Q2/W1 under mixed workload.
5. Verify no business result changes.
6. Keep the index only if benefits outweigh write/storage/operational costs.

Do not use a single fastest run to represent long-term performance.

## 22. Connection to ECS, SIMD, and Data Ownership

A learning simulation or game system may store data in ECS:

~~~text
Entity ID -> position in archetype/chunk

Chunk A:
  Position[] + Velocity[] + Progress[]

Chunk B:
  Position[] + Progress[]
~~~

### 22.1. Querying by Component Set

If MovementSystem needs Position + Velocity, archetypes/chunks containing that exact component set skip entities lacking those components.

This is a form of **filtering by data representation** before the kernel runs, analogous to how a database uses indexes/partitions to skip irrelevant data.

### 22.2. Questions to Ask Before Adding a Component

- Is the component read on the hot path?
- Should it share a chunk with other hot data?
- Does adding/removing the component move the entity?
- Are ID → chunk/offset mappings updated?
- Could another system hold stale handles?

If a large, rarely read component sits inside a hot chunk, it inflates the working set.

### 22.3. SIMD Requires Suitable Layouts and Operations

Scanning contiguous **float[] progress** or **float[] velocity** can favor vectorization. However:

- Putting data in a column store does not guarantee the CPU uses SIMD automatically.
- Operations with heavy branching, random accesses, or tiny batches may gain little.
- Once memory bandwidth saturates, increasing compute throughput does not necessarily speed up the system.

### 22.4. Ownership and Snapshots

In DOP, you can use:

~~~text
Source records (immutable or versioned)
       |
       v
Build/refresh query projection in owned buffers
       |
       v
Verify row count / IDs / invariants
       |
       v
Publish snapshot revision R+1
       |
       v
Readers switch to new revision
~~~

This prevents readers from seeing a half-built SoA projection. Publication, synchronization, and reclaiming old revisions must match the concurrency model; **pointer swapping alone does not solve every lifetime issue**.

## 23. Common Representation Selection Mistakes

### 23.1. "Just Switch to NoSQL and Lookups Will Be Fast"

Insufficient. If queries require sorting, ranges, joins, or aggregates without a suitable access path, a key-value/document store may also have to scan large amounts of data.

### 23.2. "Column Store Is Always Faster Than Row Store"

Not for every read/write path. Single-record lookups or frequent updates can fit an indexed OLTP path better. Mixed workloads must be evaluated.

### 23.3. "The More Indexes, the Better"

Indexes consume space, increase write costs, and add maintenance. Overlapping indexes can yield little benefit relative to cost.

### 23.4. "WHERE Uses That Field, So the Database Will Use the Index"

The planner may choose a sequential scan due to low selectivity, small tables, or cost estimates. Inspect EXPLAIN and real statistics.

### 23.5. "Partitions Replace All Indexes"

Partitions prune subsets when filters align; within large partitions, indexes or columnar layouts may still be needed.

### 23.6. "Denormalization Is Free"

A field copied across tables/documents needs update rules and conflict repair. Stale data can linger after the source changes.

### 23.7. "Materialized Views Always Have the Latest Data"

Not if refresh lags or event processors fall behind. Expose freshness/lag and preserve the source of truth.

### 23.8. "A Cache Is Right Because Most Requests Hit"

Caches can serve wrong tenants or go stale past SLA; mass cache misses can also overload the source.

### 23.9. "Putting Every Field in One Object Gives Good Locality"

Not if a hot kernel needs only a few fields and large cold data crowds out the cache. Consider hot/cold splits or SoA.

### 23.10. "One Fast Query Means the Whole System Is Fast"

Adding indexes can raise write latency; adding projections can introduce lag; adding file partitions can raise overhead. Measure mixed workloads and end-to-end operations.

### 23.11. "Changing Formats Does Not Change Semantics"

CSV, JSON, Parquet, and Arrow have different rules for nulls, types, numeric precision, timestamps, encodings, and schema evolution. Conversions must be tested.

### 23.12. "A Read-Only View Is Automatically a Snapshot"

If backing data is still written concurrently, readers can observe changing state. Use versioning/snapshots or proper synchronization.

## 24. Process for Choosing Representations in Real Projects

1. **List actual queries:** inputs, filters, sorts, groups, joins, row counts, and columns needed.
2. **Document SLAs:** p95/p99, throughput, freshness, consistency, and access rights.
3. **Document logical model:** entities, IDs, relationships, nulls, valid values, and transactions.
4. **Measure baseline:** explain plans, bytes read, latency, write costs, allocations/GC.
5. **Classify access patterns:** key lookup, range, top-k, scan, aggregate, search.
6. **Choose storage/layout:** row, column, key-value, document, or a combination by need.
7. **Choose access paths:** primary keys, secondary/composite/partial indexes, clustering, and partitions.
8. **Reduce excess data:** narrow-column projections, hot/cold separation, compression.
9. **Duplicate only when worthwhile:** caches, materialized views, analytical projections with one source of truth.
10. **Design synchronization:** update policies, idempotency, snapshots/versions, freshness SLAs.
11. **Verify schema evolution:** adding/removing fields, backfills, and reading historical data.
12. **Benchmark mixed loads:** multiple tenants, skewed distributions, concurrent reads/writes, and datasets exceeding cache.
13. **Verify results:** correctness, access rights, versions, missing/0/null values.
14. **Record decisions:** hypotheses, measurement environment, trade-offs, and signals to revisit.

Technology selection should be the outcome of these steps, not step one.

## 25. Practice Exercises

### Exercise 1. Choosing Row vs. Column

System A mostly reads full student profiles by ID. System B computes hourly score sums by subject across 50 million records, reading only two fields.

**Question:** Choose initial layout candidates?

**Hint:** A: row-oriented/indexed by ID. B: column-oriented/SoA or analytical projection; benchmark on real data.

### Exercise 2. Designing from Queries

An endpoint always filters **tenant_id + student_id**, then sorts **updated_at DESC LIMIT 10**.

**Question:** Which composite B-tree index is worth testing and why?

**Hint:** (tenant_id, student_id, updated_at DESC), with additional SELECT columns included if the engine supports covering indexes.

### Exercise 3. Indexes Are Not Free

An application handles 40,000 UPDATE/sec, yet the team adds 20 indexes to serve rarely run dashboards.

**Question:** What are the risks and how to evaluate?

**Hint:** Write amplification, storage, WAL/replication, maintenance; measure mixed workload, consider a separate projection for dashboards.

### Exercise 4. Lookup and Aggregate

A key-value store looks up enrollments by composite key very fast. The product needs an average progress report by course across all students.

**Question:** Why does key-value lookup not solve Q3 on its own?

**Hint:** Needs scans, secondary indexes/aggregate projections, or an analytical store.

### Exercise 5. Changing Document Models

A student document embeds a list of thousands of enrollments growing daily.

**Question:** When should enrollments be split into separate entities?

**Hint:** When elements update independently often, documents grow unbounded, queries target individual courses, or index/transaction/document-size limits apply.

### Exercise 6. Normalization and Denormalization

Course titles change weekly, with one million enrollments referencing each course.

**Question:** Why can copying `title` into every enrollment be costly?

**Hint:** Risks inconsistent data and rewriting many rows; keep reference keys and join, or use a separate read projection with a freshness contract.

### Exercise 7. Time-Based Partitioning

An event table stores three years of data. 90% of queries read only the last 24 hours.

**Question:** How can time-based partitioning help?

**Hint:** Partition pruning, periodic retention/archiving; still watch indexes/layouts and late-arriving events.

### Exercise 8. Overly Small Partitions

A system writes one Parquet file for every 10 events despite millions of events per day.

**Question:** Main problem?

**Hint:** Too many small files, metadata and open/request overhead; consider larger batches, compaction/row groups.

### Exercise 9. Zero vs. Null

A progress column has 0 as a valid value, yet an ETL job converts all nulls to 0.

**Question:** What information is lost?

**Hint:** Cannot distinguish no progress yet from known progress equal to 0; use validity indicators or a nullable contract.

### Exercise 10. Hot/Cold Separation

MovementSystem reads only x, y, vx, vy; each entity also has long text descriptions.

**Question:** Which RAM layout is worth trying?

**Hint:** SoA/chunks for hot numeric columns, separate cold metadata; measure lookup and layout conversion costs.

### Exercise 11. Workload-Driven Indexes

Q2 filters by tenant/course, sorts `progress DESC`, and fetches top 20.

**Question:** Propose an index and one side effect?

**Hint:** (tenant_id, course_id, progress DESC, student_id), though frequent progress updates can raise index maintenance costs.

### Exercise 12. Materialized Summary

A dashboard needs average progress by course every few seconds while source data updates continuously.

**Question:** Which aggregates should be stored and what contracts are needed?

**Hint:** `sum_progress` and `count_progress`; needs incremental updates/idempotency, as-of revisions, lag bounds, and a rebuild strategy.

### Exercise 13. Stale Cache

A user just completed a lesson, yet the progress cache holds the old version for 30 seconds.

**Question:** Is this acceptable?

**Hint:** Depends on SLA. If read-your-writes is required, invalidate/update or read an appropriate source after writes.

### Exercise 14. Multi-Tenant Cache Keys

A cache uses `student_id` as the key; two tenants share the same `student_id`.

**Question:** What bug can happen?

**Hint:** Returning another tenant's data—a security breach. Cache keys must include tenant scope and authorization still applies on reads.

### Exercise 15. Row/Column and Updates

A team proposes moving all transactional UPDATEs into Parquet files to "use one format across the whole system."

**Question:** What questions would you ask?

**Hint:** Upsert frequency, transactions, uniqueness keys, concurrency, write amplification, merge/compaction, and freshness.

### Exercise 16. Overly Wide Report Queries

Query Q3 reads 20 million rows using only **course_id** and **progress_percent**, yet the code runs `SELECT *` and pulls full JSON into the app to sum.

**Question:** At which layers can this be improved?

**Hint:** Project only those two columns, aggregate in a suitable engine, columnar storage, batch processing, reduce network and serialization.

### Exercise 17. Are Two Indexes Redundant?

A table has indexes `(tenant_id, student_id)` and `(tenant_id, student_id, updated_at DESC)`.

**Question:** Can the shorter index be dropped immediately?

**Hint:** Not enough information. Check constraints/uniqueness, plans, index sizes, other queries, and write costs; a longer composite index can serve some prefix queries yet does not replace every constraint/function.

### Exercise 18. Query Plan

A B-tree index exists, yet EXPLAIN shows a sequential scan when the condition filters only 90% of the table.

**Question:** Is this necessarily an optimizer bug?

**Hint:** No. Scanning most of the table can be cheaper than going through the index and fetching rows repeatedly.

### Exercise 19. Projection Backfill

A team is building an analytics projection from an event log, and one batch retries twice.

**Question:** What can go wrong if the consumer only increments counts?

**Hint:** Double counting. Needs idempotency, event ID dedup/checkpoints, versioning, and source-to-projection reconciliation.

### Exercise 20. Sorting SoA Data

Columns `student_ids[]`, `progresses[]`, and `course_ids[]` share the same length. One worker sorts `progresses[]` alone.

**Question:** Why can data become wrong without any out-of-bounds error?

**Hint:** Index i of progress no longer aligns with the right student/course. Sort using a synchronized permutation or store a separate sort index.

### Exercise 21. System-Wide Benchmarks

An experiment reports query Q2 is 3x faster, without measuring UPDATEs, index bytes, or replication lag.

**Question:** What is missing?

**Hint:** Mixed read–write load, index/maintenance costs, p95/p99, storage, GC, and freshness impact.

### Exercise 22. Choosing a Hybrid Solution

A system needs both low-latency keyed updates to a single enrollment and monthly reports across hundreds of millions of events.

**Question:** Propose a preliminary data architecture?

**Hint:** OLTP row/key-index for current state; time-partitioned append events; columnar analytical projection for reports; define one source of truth, CDC/ETL, idempotency, and freshness SLA.

## Summary

**Choosing storage representations based on actual query needs** means starting from concrete operations: single-key lookup, range filtering, top-k, full-record reads, narrow-column scans, joins, or large-scale aggregations. **Row-oriented** generally fits single-record reads/writes and transactions; **column-oriented** favors narrow-column scans and aggregates; **key-value/document** serve other access patterns. Indexes, partitions, caches, and materialized views are auxiliary access paths/projections rather than substitutes for data contracts.

In **DATA_ORIENTED_PROGRAMMING**, separating the logical model from storage/wire schemas and in-memory layouts lets you choose AoS or SoA based on accessed fields, pack hot data together, avoid reading unused bytes, and support batching/ECS/SIMD where appropriate. Derived representations must have a clear **single source of truth, synchronization rules, ownership, versions, and consistency guarantees**.

**Correct data and proper access control are prerequisites.** Pick indexes, layouts, or technologies after understanding the workload, checking query plans, and benchmarking reads, writes, memory, freshness, and operational costs; keep a choice only when end-to-end benefits are proven on representative data.
