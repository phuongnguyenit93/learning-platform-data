# Criteria for Creating a New Table Instead of Relying on Indexes or ALLOW FILTERING

In **Spring Data Cassandra**, developers can access Apache Cassandra via **entity mapping**, `CassandraRepository`, `CassandraTemplate`, and CQL queries. Regardless of the API used, every query must still fit the **distributed data model**: Cassandra splits data by partition key, orders rows inside each partition by clustering columns, and distributes partitions across nodes.

When a new requirement appears—such as "list all students currently enrolled in a course"—three approaches are typically considered:

1. **Design an additional query-driven read table** (*query table*, *denormalized projection*) with an appropriate partition key.
2. **Use a secondary index**, such as traditional 2i or Storage-Attached Index (SAI) on supporting versions/distributions.
3. **Use `ALLOW FILTERING`** to let Cassandra execute certain queries that it normally rejects because they may have to filter too much data.

No single option is always best in every scenario. However, when an endpoint is a primary read path with high traffic, must deliver predictable latency, and has clear filter predicates, **creating a new query-driven table is usually the first option to evaluate**. Conversely, for secondary, highly selective queries where SAI is supported, an index can be a reasonable choice. `ALLOW FILTERING` should only be used when you have **proven that the filtered dataset scope is bounded and the cost is acceptable**, never as a patch for a table lacking the right key.

This lesson belongs to the **Indexes and Extensions** chapter of the **SPRING_DATA_CASSANDRA** module. Its goal is to help learners make architectural decisions based on **query patterns, partition keys, selectivity, fan-out, read/write SLAs, paging, and operations**, instead of merely tweaking a CQL query until Cassandra stops throwing an error.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **key-based partition routing queries**, **secondary index** lookups, and queries that must **filter** many rows.
- Evaluate when to create **a new table** to serve a query rather than adding 2i/SAI or `ALLOW FILTERING`.
- Understand why `LIMIT 20` can still consume substantial resources if Cassandra must scan through too much data.
- Accurately interpret characteristics of **traditional 2i**, **SAI**, and differences across Cassandra 4.x, 5.0, and other distributions.
- Design read model tables with **partition keys**, **clustering order**, and **buckets** tailored to projected traffic.
- Map a new table in Spring Data Cassandra and write queries aligned with that table's keys.
- Analyze the costs of **denormalization**, including write amplification, backfills, retries, idempotency, eventual consistency, and data reconciliation.
- Measure suitability via **p95/p99 latency, partitions touched, rows read, result size, and storage costs**.
- Design experiments to prove your choice on real Cassandra before going to production.

## 2. Three Strategies: Key Routing, Index Lookup, and Filtering

In Cassandra, the partition key determines which replicas store the data. A query supplying the full partition key can route directly to the responsible replica group instead of searching broadly across many partitions.

```mermaid
flowchart TD
    A["New query requirement"] --> B{"Existing table with fitting partition key and clustering?"}
    B -->|Yes| C["Use existing table: query by key"]
    B -->|No| D{"Hot-path primary read, strict SLA, high frequency?"}
    D -->|Yes| E["Prioritize designing a new read/projection table"]
    D -->|No| F{"Supported index meets benchmarked performance?"}
    F -->|Yes| G["Use 2i/SAI with controls"]
    F -->|No| H{"Dataset to filter is strictly bounded?"}
    H -->|Yes| I["Consider ALLOW FILTERING after benchmarking"]
    H -->|No| E
    E --> J["Add update flows, backfill, and reconciliation"]
```

This is a **guiding decision tree**, not an algorithm Cassandra runs automatically.

| Option | Strengths | Costs / Risks | Best Fit When |
| --- | --- | --- | --- |
| New query-driven table | Fixed read path, clear partitions, optimal clustering, bounded latency | Data duplication, extra writes, migrations/backfills, projection sync | Frequent, critical, high-load queries |
| Traditional 2i | Minimal write-model changes, relatively simple DDL | Index maintenance cost; queries may fan out widely depending on predicate/cardinality | Secondary queries with sufficient measured selectivity |
| SAI | Supports some filtering/indexing more efficiently than 2i in fitting versions | Index cost, memory/storage, builds, CQL limits; no arbitrary clustering sort | Filtering workloads with fitting selectivity on supporting versions |
| `ALLOW FILTERING` | Easy to test; sometimes acceptable inside small/bounded partitions | Can read huge data to return few rows; unpredictable latency | Small, infrequent queries with strictly bounded read scope |

**Key point:** Cassandra does not guarantee that the number of rows returned equals the number of rows processed to find them. When comparing options, measure **actual work performed**, not just `response.size()`.

## 3. Running Example: Course Enrollments

A learning platform has the API:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments
```

The initial table is designed to read enrollments for **one student inside a tenant**. Assume keyspace `learning` already exists:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

Analysis:

| Column | Role |
| --- | --- |
| `tenant_id`, `student_id` | **Composite partition key**, locating one student's data |
| `enrolled_at` | First clustering column, newest first |
| `enrollment_id` | Second clustering column, disambiguating rows with identical timestamps |
| `course_id` | Regular column |
| `enrollment_status` | Regular column, e.g., `ACTIVE`, `COMPLETED`, `CANCELLED` |

Matching query:

```sql
SELECT enrolled_at, enrollment_id, course_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

This access path is valid because the query provides both partition key components.

### 3.1. A New Requirement Exposes the Table's Limits

Product wants to add an endpoint:

```text
GET /tenants/{tenantId}/courses/{courseId}/students?status=ACTIVE
```

Goal: list **ACTIVE students in a course**, newest first, with a "Load more" button.

Someone new to Cassandra might try:

```sql
-- Not an access path the table was designed for.
SELECT student_id, enrolled_at
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND course_id = ?
  AND enrollment_status = 'ACTIVE';
```

This statement omits the full partition key `(tenant_id, student_id)`. Both `course_id` and `enrollment_status` are regular columns. Cassandra will not magically locate all matching students simply because the CQL selects very few columns.

This represents a shift in **query direction**: from "student -> courses" to "course + status -> students." You must redesign the access path, not merely rename a repository method.

### 3.2. Why Can Derived Queries Not Save This?

If the entity is `EnrollmentByStudent`, a method like:

```java
List<EnrollmentByStudent> findByCourseIdAndEnrollmentStatus(
        UUID courseId, String enrollmentStatus);
```

expresses a clear predicate in Java, yet does not turn `course_id` into a partition key. Spring Data Cassandra only generates a query matching metadata; **Cassandra still enforces key and index rules**.

Likewise, `@Query`, `CassandraTemplate`, or `CqlSession` directly cannot make a query lacking an access path optimal.

## 4. ALLOW FILTERING: Why Running Does Not Mean Sound

A query rejected by Cassandra because it risks filtering too much data can sometimes execute when `ALLOW FILTERING` is appended.

```sql
-- Illustrates risk; do not treat as a default production query.
SELECT student_id, enrolled_at
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND course_id = ?
  AND enrollment_status = 'ACTIVE'
ALLOW FILTERING;
```

`ALLOW FILTERING` permits Cassandra to perform **data filtering without a standard access path**—it is neither a new secondary index nor a magical query optimizer.

### 4.1. Why Is It Dangerous?

Suppose the cluster holds tens of millions of enrollments, while the requested course has only 100 ACTIVE students. Cassandra may still have to inspect a vastly larger volume of data to pinpoint those rows because the query lacks an appropriate partition key.

Note:

- **Few results** do not prove **little read work**.
- `LIMIT 20` caps returned rows, yet does not guarantee the system only checks 20 rows.
- Small page size does not bound the total partitions/rows scanned to find the first page.
- Actual load depends on data skew, indexes, topology, consistency, tombstone counts, and partition size.
- A query that seems fast on tiny development data can time out in production.

### 4.2. When Can It Be Considered?

Avoid claiming every `ALLOW FILTERING` is wrong. For example, if another query provides the **full partition key** and guarantees each partition holds at most a few dozen rows, yet rarely needs to filter a regular column, filtering cost within that scope may be acceptable.

Illustrative CQL:

```sql
-- Evaluate only when the partition is proven tiny and strictly bounded.
SELECT course_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrollment_status = 'ACTIVE'
ALLOW FILTERING;
```

Here `(tenant_id, student_id)` restricts the query to a single partition. If the system **genuinely enforces an upper bound on enrollments per student**, this query behaves very differently from one that knows only tenant/course and searches across many partitions.

To accept this, you must have evidence that:

1. The full partition key is supplied or another read scope is strictly bounded.
2. Partition size limits are an **operational invariant**, not "current data looks small."
3. The query is not on a hot path, or p95/p99 has been measured at projected load.
4. Limits, deadlines, monitoring, and a replacement plan exist as data grows.
5. `ALLOW FILTERING` is never used to mask a missing partition key on a critical endpoint.

**Seeing `ALLOW FILTERING` in code is a prompt in code review to ask: "Have we measured how much data this actually reads?"**

## 5. Traditional Secondary Index (2i): When Is It Useful?

A **secondary index** allows querying by certain non-primary-key columns, subject to Cassandra version support and workload traits.

Traditional 2i example:

```sql
-- Illustrative DDL for Cassandra/distributions supporting 2i.
CREATE INDEX IF NOT EXISTS enrollment_status_idx
ON learning.enrollments_by_student (enrollment_status);
```

Once built and ready, queries filtering on `enrollment_status` can be tested within version capabilities.

However, do not conclude that indexing status alone makes the `course_id + status` endpoint optimal. If `course_id` lacks proper routing/indexing, the query still needs another access path. Even when combining indexes is supported, performance must be verified against real cardinality and data skew.

### 5.1. Cardinality and Selectivity

- **Cardinality**: count of distinct values in a column; e.g., `ACTIVE`, `COMPLETED`, `CANCELLED` has low cardinality.
- **Selectivity**: ratio of remaining filtered rows to the searchable set; a predicate matching very few rows has high selectivity, though **distribution across partitions/nodes** still matters.

An index on `enrollment_status` with three values can produce a massive result set for `ACTIVE`. This is especially pronounced for cluster-wide queries or skewed data.

Conversely, a predicate on a rare value with a well-supported index is sometimes more worth considering. There is no universal "high cardinality is always good" rule for Cassandra indexes: predicate combinations and the ability to **locate partitions** still dominate.

### 5.2. Operational Costs of 2i

Indexes are not free:

- Writing and updating indexed columns requires maintaining the index.
- Storage footprint and compaction work can increase.
- Queries may touch many nodes/partitions depending on plans and predicates.
- On large tables, creating a new index takes build time and requires monitoring.
- Having many indexes increases write amplification and operational overhead.

**Do not index every column product might filter on in the future.** That shifts query costs onto every write and reduces performance predictability.

## 6. Storage-Attached Index (SAI) and Version Boundaries

**Storage-Attached Index (SAI)** is an indexing mechanism tied closely to Cassandra storage structures that can improve non-primary-key queries. However, support **depends on the Apache Cassandra version and distribution**.

- **Upstream Apache Cassandra 5.0** supports SAI; check exact release version, syntax, and limits.
- **Upstream Apache Cassandra 4.0/4.1** must not be assumed to have SAI just because a new driver or Spring Data version is used.
- Some commercial distributions included earlier SAI variants with differing syntax and capabilities.
- **SASI** is a legacy/experimental index extension in certain environments and should not be treated as a default substitute for modern SAI or query tables.

A **guiding example** for creating SAI, used only after verifying CQL docs for your running cluster:

```sql
-- Reference syntax example for environments supporting SAI;
-- verify exact version/distribution documentation before running.
CREATE CUSTOM INDEX IF NOT EXISTS enrollments_course_sai_idx
ON learning.enrollments_by_student (course_id)
USING 'StorageAttachedIndex';
```

Some versions/distributions use `USING 'sai'` or a different class name. The DDL above is an **educational example**, not a universal migration script for every Cassandra cluster.

### 6.1. Does SAI Replace a New Table?

**Not automatically.** SAI can fit selective filters and supported predicate combinations, yet you must still verify:

1. Does the index planner support the query?
2. What percentage of data will the result set touch?
3. Does the query have strict p99 latency bounds?
4. Does the system require **newest-first ordering** by clustering/order?
5. Will many concurrent users hit a common predicate like `status = 'ACTIVE'`?
6. Do index build, writes, updates/deletes, and storage fit your budget?
7. Does the query need stable pagination aligned with a pre-ordered table?

SAI does not turn CQL into SQL with `JOIN`s or arbitrary cluster-wide sorting. If the endpoint must return ACTIVE students of a course **ordered by `enrolled_at DESC`** under tight latency limits, a table keyed by course + status with time clustering remains a strong candidate.

### 6.2. Do Not Infer Index Capabilities from Driver Docs

Spring Data Cassandra and the Java Driver primarily handle queries, mapping, and connections. They **do not upgrade Cassandra's index engine**. Just because Java code can express a `WHERE` clause does not mean the cluster supports the needed index or operator.

When using SAI, always verify **server/distribution/version**, deployable DDL, and real query semantics.

## 7. Decision Criteria: Create a New Table or Use an Index?

The most reliable evaluation starts from the **read contract** and **data characteristics**.

### 7.1. Query Frequency and SLAs

A hot-path endpoint receiving thousands of requests per second inside the primary user flow and requiring low p99 favors a **pre-designed access path**. An operations report run once an hour may tolerate a scan or index depending on measurements.

Questions:

- Does this query represent a major share of read load?
- Are there strict p95/p99 targets and timeout budgets?
- Can requests be rate-limited or executed asynchronously?
- What are data volume and growth over the next 6–12 months?
- Could slow queries for a huge tenant impact other tenants?

### 7.2. Selectivity, Cardinality, and Skew

A column like `status` usually has few distinct values. If 70% of enrollments are ACTIVE, a status index does little to shrink the result set.

A field like `course_id` has many distinct values, yet a popular course can hold millions of enrollments while others hold dozens. **Data skew** causes performance to vary dramatically across values.

Never benchmark only an average course. Test the **hottest course**, **largest tenant**, and widest-matching condition.

### 7.3. Sorting and Pagination Requirements

If the API must:

```text
Fetch the 20 newest ACTIVE students for course X.
Then continue via paging state.
```

then an index locating matching rows does not imply those rows are ordered by `enrolled_at DESC`. A new table with the right partition/clustering keys lets you read in the exact order required without sorting a huge set in Java.

**Paging state** is bound to a CQL statement and its bind values. It does not turn a scan/index query into an offset-addressable stable list; whenever filters, partitions, or queries change, reset the cursor.

### 7.4. Write and Storage Cost Bounds

A new table has costs:

- Writing extra copies of data to one or more read models.
- Extra disk, cache, replication, and compaction load.
- Backfilling historical data.
- Handling updates/deletes that change a projection's keys.
- Monitoring sync lag and recovering from partial writes.
- Running controlled schema migrations, rollouts, and rollbacks.

If writes are very heavy while the extra query is rare, an index may be more economical. If reads are heavy, repetitive, and query contracts are stable, extra write cost can be worth paying for fast, predictable reads.

### 7.5. Practical Decision Table

| Signal | Favors New Table | Favors Index | `ALLOW FILTERING` Might Be Considered |
| --- | --- | --- | --- |
| Query on hot path, strict p99 | **Yes** | Only if benchmarks sustain SLA | Rarely |
| New query supplies a natural partition key | **Yes** | Not needed | No |
| Query needs explicit clustering order | **Yes** | Index may not satisfy ordering | No |
| Highly selective predicate, rarely called | Not mandatory | **Possible** | If read scope is tiny |
| Common predicate matching very many rows | **Usually yes** | Must evaluate very carefully | Avoid |
| Proven small, bounded dataset | Not mandatory | May not be needed | **Possible** |
| Rapid data growth or hot partitions | Design table and buckets | Must benchmark worst case | Avoid |
| Projection maintenance cost too high | Weigh carefully | **Possible** | Only for tiny queries |
| Server lacks SAI support | Still viable | Use version's actual index features | Does not replace design |
| Needs many arbitrary search-engine filters | May need many read models or search system | SAI can help depending on workload | Not a default solution |

The takeaway from this table is not "always build a new table"; it is **grounding the choice in query + SLA + operations**.

## 8. Designing a New Table for the Course-and-Status Endpoint

Suppose product wants:

```text
GET /tenants/{tenantId}/courses/{courseId}/students?status=ACTIVE&month=202611
```

Requirement: newest students in **one course**, by status, in a month. We can create a new read table:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_course_status_month (
    tenant_id uuid,
    course_id uuid,
    enrollment_status text,
    month_bucket int,
    enrolled_at timestamp,
    enrollment_id uuid,
    student_id uuid,
    PRIMARY KEY (
        (tenant_id, course_id, enrollment_status, month_bucket),
        enrolled_at,
        enrollment_id
    )
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

Design breakdown:

| Column | Role | Benefit |
| --- | --- | --- |
| `tenant_id` | Partition component | Isolates tenant scope |
| `course_id` | Partition component | Targets the course |
| `enrollment_status` | Partition component | Avoids post-read status filtering |
| `month_bucket` | Partition component | Bounds partition size over time |
| `enrolled_at` | Clustering 1 | Reads newest enrollments first |
| `enrollment_id` | Clustering 2 | Uniquely identifies enrollments on matching timestamps |
| `student_id` | Regular column | Returns student IDs |

Matching query:

```sql
SELECT student_id, enrollment_id, enrolled_at
FROM learning.enrollments_by_course_status_month
WHERE tenant_id = ?
  AND course_id = ?
  AND enrollment_status = ?
  AND month_bucket = ?
LIMIT ?;
```

This query supplies the **full partition key**. Cassandra targets a single partition for one course/status/month, reads in clustering order, and returns the required data.

### 8.1. Why Is month_bucket Inside the Partition Key?

If a course accumulates large enrollments across many years, partitioning solely by `(tenant_id, course_id, status)` can grow huge and hot. Adding the month creates smaller partitions.

Yet monthly bucketing is not a rigid rule: if one course sees millions of enrollments per day, **daily buckets or added sharding** may fit better. If courses have tiny data, monthly bucketing complicates reads unnecessarily.

**Choose buckets from numbers:** row size, creation rate, retention, course distribution, partition limits, and pagination needs.

### 8.2. What If the API Does Not Require a Month?

For "all months" queries, the application must step across multiple buckets in a controlled order. You cannot assume Cassandra returns a globally sorted list across multiple partitions from a single `ORDER BY`.

Possible designs:

- The API requires a bounded month range or caps the number of buckets scanned.
- The service iterates buckets in descending chronological order and maintains a **cursor holding current bucket + in-bucket paging state**, if the contract allows.
- Define global ordering semantics and handle data changing between pages.
- If fan-out across buckets grows too large, consider another top-N table or aggregation mechanism.

Never fall back to `ALLOW FILTERING` on the old table just to avoid multi-bucket cursor design when reads are heavy and frequent.

## 9. How Does Spring Data Cassandra Map the New Read Table?

When creating a new CQL table, applications usually add a **dedicated entity** for the read model. Never reuse one entity across two tables with different primary keys just by dynamically swapping table names.

### 9.1. Mapping the Composite Key

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class CourseStatusMonthKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "course_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID courseId;

    @PrimaryKeyColumn(name = "enrollment_status", ordinal = 2,
                      type = PrimaryKeyType.PARTITIONED)
    private String enrollmentStatus;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 3,
                      type = PrimaryKeyType.PARTITIONED)
    private Integer monthBucket;

    @PrimaryKeyColumn(name = "enrolled_at", ordinal = 4,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant enrolledAt;

    @PrimaryKeyColumn(name = "enrollment_id", ordinal = 5,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID enrollmentId;

    protected CourseStatusMonthKey() {}

    // Constructor, getters/setters, equals, and hashCode across the full key.
}
```

Ordinals in this class declare the role and order of key components. When runtime code uses this class as a repository ID, implement `equals`/`hashCode` over the entire primary key and provide constructors/accessors compatible with your Spring Data version.

### 9.2. Dedicated Entity for the Projection

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("enrollments_by_course_status_month")
public class CourseStatusMonthEnrollment {

    @PrimaryKey
    private CourseStatusMonthKey key;

    @Column("student_id")
    private UUID studentId;

    protected CourseStatusMonthEnrollment() {}

    public CourseStatusMonthKey getKey() { return key; }
    public UUID getStudentId() { return studentId; }

    // Add constructor and setters matching your chosen mapping style.
}
```

With this structure, the repository reading `enrollments_by_course_status_month` has a clear responsibility; it never filters `course_id` or `enrollment_status` in memory after loading `enrollments_by_student`.

### 9.3. Repository with Key Conditions

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseStatusMonthRepository extends
        CassandraRepository<CourseStatusMonthEnrollment, CourseStatusMonthKey> {

    List<CourseStatusMonthEnrollment>
    findByKey_TenantIdAndKey_CourseIdAndKey_EnrollmentStatusAndKey_MonthBucket(
        UUID tenantId, UUID courseId, String enrollmentStatus,
        Integer monthBucket);
}
```

Spring Data resolves the property paths `key.tenantId`, `key.courseId`, `key.enrollmentStatus`, and `key.monthBucket`, then mapping metadata maps them to the matching CQL columns.

This method illustrates query derivation using the full partition key. If an endpoint can return many rows, **never return an unbounded `List` in production**; consider `Slice`/`Pageable` compatible with your Spring Data Cassandra version or use `CqlSession` to control page size and paging state directly.

### 9.4. Explicit CQL with @Query

To enforce a fixed 20-row limit and avoid overly long method names:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;

@Query("""
    SELECT * FROM learning.enrollments_by_course_status_month
    WHERE tenant_id = ?0 AND course_id = ?1
      AND enrollment_status = ?2 AND month_bucket = ?3
    LIMIT 20
    """)
List<CourseStatusMonthEnrollment> findRecentTwenty(
    UUID tenantId, UUID courseId, String status, int monthBucket);
```

This is a **method placed inside a repository interface**, not a top-level Java source file. `@Query` methods must still respect the partition key; they do not automatically create transactions or sync tables.

If multi-page pagination is needed, do not confuse `LIMIT 20` with page size: `LIMIT` caps total rows returned by the query. Use proper paging rather than calling the same `LIMIT` query repeatedly expecting a second page.

## 10. Updating Two Tables: The Real Cost of Denormalization

Creating a new table accelerates reads along the new query direction, at the cost of **writing the same event into multiple data representations**.

Example when a student enrolls in a course:

```mermaid
flowchart TD
    A["Enrollment command: tenant, student, course, time, id"] --> B["Write source data enrollments_by_student"]
    A --> C["Create or publish projection update event"]
    C --> D["Write enrollments_by_course_status_month"]
    B --> E["Query by student"]
    D --> F["Query by course/status/month"]
    C --> G["Retries, reconciliation, monitoring"]
```

This is a **conceptual architecture**. Never assume the two write branches form a cross-table ACID transaction or that all data is immediately synchronized the instant the request returns.

### 10.1. The Same Enrollment Must Keep a Stable Identifier

Each enrollment should receive its `enrollment_id` **once**, with a stable `enrolled_at`. If retries generate new IDs or timestamps, Cassandra treats them as **different rows** in the clustering table, creating duplicates.

For reliable syncing:

- Generate stable event/enrollment IDs before writing.
- Write to the exact same target key when retrying the same event.
- Avoid mutating key fields as if they were regular columns.
- Track version/sequence numbers when concurrent updates race.
- Use write timestamps or conditions deliberately if handling out-of-order events.

### 10.2. Status Transitions Can Change Partitions

In the new table, `enrollment_status` is part of the partition key. When an enrollment changes from `ACTIVE` to `COMPLETED`, you cannot simply run `UPDATE enrollment_status` as if it were a regular column on the same primary key.

You need a **representation migration workflow**:

1. Identify the old key: `(tenantId, courseId, ACTIVE, monthBucket, enrolledAt, enrollmentId)`.
2. Insert the record under the new key with `COMPLETED`.
3. Delete the old `ACTIVE` record by its exact primary key.
4. Update the source table/status record per design.
5. Apply retries/idempotency and reconciliation if a step fails.

Illustrative CQL:

```sql
INSERT INTO learning.enrollments_by_course_status_month (
    tenant_id, course_id, enrollment_status, month_bucket,
    enrolled_at, enrollment_id, student_id
) VALUES (?, ?, 'COMPLETED', ?, ?, ?, ?);

DELETE FROM learning.enrollments_by_course_status_month
WHERE tenant_id = ?
  AND course_id = ?
  AND enrollment_status = 'ACTIVE'
  AND month_bucket = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

**Note:** choose the order of inserting the new row vs. deleting the old row based on the product's eventual consistency contract. Temporarily, both partitions may hold the enrollment or reflect differing states. Retries are safe only if keys, events, and late-update policies are designed properly.

### 10.3. Do Batches Replace Relational Transactions?

Cassandra offers batches and LWT, yet they **are not RDBMS-style ACID transactions with general isolation** across tables and partitions. Logged batches coordinate mutation replay under Cassandra semantics, but should not be used to speed up writes or to assume concurrent readers observe a global snapshot.

For multiple projections, decide:

- Which table or event stream is the **source of truth**?
- Does the endpoint require **stronger read-after-write guarantees**, or is eventual consistency acceptable?
- When a write fails, does the system have durable retries?
- Is there a job reconciling read tables against source state?
- How do you detect "ghost ACTIVE" rows after transitioning to COMPLETED?

These are costs that a `SELECT`-only benchmark will never reveal.

## 11. Example: Writing a Projection with CqlSession

With CQL having a clear keyspace and primary key, the application can write projection rows directly via `CqlSession` or via Spring Data repositories/templates.

The snippet below sits inside a service/DAO with an injected `CqlSession`:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public void writeCourseProjection(
        CqlSession session,
        UUID tenantId, UUID courseId, UUID studentId,
        String status, int monthBucket,
        Instant enrolledAt, UUID enrollmentId) {

    session.execute(SimpleStatement.newInstance(
        """
        INSERT INTO learning.enrollments_by_course_status_month
          (tenant_id, course_id, enrollment_status, month_bucket,
           enrolled_at, enrollment_id, student_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        tenantId, courseId, status, monthBucket,
        enrolledAt, enrollmentId, studentId
    ));
}
```

This illustrates CQL parameter binding, **not a complete two-table write workflow**. Production code must manage `CqlSession` over the application lifecycle, validate status, month bucket, and tenant permissions, and implement retries and reconciliation.

`SimpleStatement.newInstance(...)` with bind values avoids interpolating user input into CQL. Never open a new `CqlSession` per request. On hot write paths, prepare a `PreparedStatement` once and reuse it.

### 11.1. Computing Month Buckets Consistently

If `month_bucket` is derived from the UTC month of `enrolled_at`, every writer and reader must apply **the exact same rule**.

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public static int utcMonthBucket(Instant enrolledAt) {
    ZonedDateTime utc = enrolledAt.atZone(ZoneOffset.UTC);
    return utc.getYear() * 100 + utc.getMonthValue();
}
```

For example, `2026-11-25T10:00:00Z` yields `month_bucket=202611`. When business rules specify "month in local timezone", never substitute UTC arbitrarily; document the timezone in the contract and use it uniformly across writers, backfills, and readers.

If a user modifies `enrolled_at` after creating an enrollment, that can alter the bucket/primary key; treat it as a row move, not a normal update.

## 12. Safe Rollout Process for a New Table

A new read table typically requires backfilling and multi-stage deployment. Never run `CREATE TABLE` and immediately route all traffic before historical data is populated.

### 12.1. Expand -> Backfill -> Verify -> Cutover

```mermaid
flowchart LR
    A["Design query + new table"] --> B["Create schema / migration"]
    B --> C["Enable writer / projection updater"]
    C --> D["Controlled historical backfill"]
    D --> E["Reconcile and benchmark"]
    E --> F["Parallel / shadow reads"]
    F --> G["Gradual traffic cutover"]
    G --> H["Monitor and clean up old paths safely"]
```

Step-by-step breakdown:

1. **Design:** document endpoint, filters, sort order, limits, tenant isolation, and projected partition sizes.
2. **Schema migration:** create keyspace/table and verify schema agreement before code queries the new table; in production, never rely on ad-hoc entity auto-creation.
3. **Dual write or projection updater:** ensure new events are not lost during backfill. If using an event log, ensure event durability; writing a table and "hoping to send an event" does not guarantee atomicity.
4. **Backfill:** read history by token ranges/streams/batches with rate limits; avoid scanning the whole cluster via a single application `SELECT *`.
5. **Reconciliation:** compare counts/keys/values between source and new table across samples, buckets, and time ranges; catch duplicates and missing rows.
6. **Shadow reads:** run the new query in the background under control to compare outputs without impacting user responses.
7. **Cutover:** ramp traffic in steps while watching p95/p99, error rates, and projection lag.
8. **Rollback:** retain the old read path for a grace period or switch back on anomalies; never drop source data prematurely.

### 12.2. What Should Backfills Avoid?

- Do not cram all historical data into one giant `INSERT`/batch.
- Do not assume scanning the entire cluster with `repository.findAll()` is cheap.
- Do not run unbounded parallel backfills that create hot partitions or saturate disk/CPU.
- Do not assign new keys to records on retries.
- Do not expect exact matching row counts across two tables if domain retention, TTLs, or filter rules differ.
- Do not ignore records changing status while the backfill is in flight.

Backfills need checkpoints, throughput/error observability, and resume capability.

## 13. Fair Benchmarking: Measuring Indexes vs. New Tables

Sound decisions require **representative data** rather than running `SELECT` over a few hundred rows on a laptop.

### 13.1. Test Dataset

Simulate:

- Small, medium, and very large tenants.
- Normal courses and hot courses with high enrollment volumes.
- Common `ACTIVE` status alongside varying ratios of `COMPLETED`/`CANCELLED`.
- Data spanning multiple months/buckets.
- Inserts, updates, deletes, and tombstones reflecting realistic lifecycles.
- Concurrent read/write workloads approximating production.
- Production-like result limits and page sizes.

Compare options on the **same topology, workload, and consistency level**; changing dataset, RF, and execution profile simultaneously makes root-cause attribution impossible.

### 13.2. Minimum Measurements

| Metric | Question to Answer |
| --- | --- |
| p50/p95/p99 latency | Do SLAs hold on both common values and worst-case inputs? |
| Request throughput | What is peak throughput before timeouts/tail latency spike? |
| Partitions/nodes touched | Does the query route cleanly or fan out widely? |
| Rows/bytes read vs. returned | Is the system reading far more data only to filter it away? |
| Network and coordinator CPU | Does the index/filter query overload coordinators? |
| Tombstone warnings / compaction | Do TTLs, deletes, and status transitions create read pressure? |
| Storage overhead | How much disk do the new table and index consume? |
| Write latency / throughput | How much does the new table or index add to write-path cost? |
| Backfill / index build time | How long does deployment/recovery take and how does it affect the cluster? |
| Projection lag / mismatch | How long can replicated projections diverge? |

**Returning few rows is insufficient proof that a query is efficient.** Watch metrics and, where appropriate, use controlled tracing/driver logging to inspect read paths without overloading production.

### 13.3. Illustrative Calculation Example

Suppose (strictly **hypothetical numbers**, not a Cassandra benchmark):

- The table holds 10,000,000 enrollments.
- Condition course + `ACTIVE` matches 3,000 enrollments.
- The API only wants the first page of the 20 newest enrollments.
- The endpoint is called 500,000 times per day.

If an index/filter approach must examine a large data set before ordering and returning those 20 rows, repeated load can be very expensive. By contrast, `enrollments_by_course_status_month` locates a single partition/bucket directly and reads in clustering order.

Conversely, if a reporting query runs only once a month, a selective index works well, and benchmarks meet SLAs, maintaining a new table continuously over its lifecycle may not be worth the operational cost.

The purpose of comparing is **long-term cost by frequency and access path**, not claiming Cassandra always scans all 10 million rows under `ALLOW FILTERING`. Actual rows read depend on query, data distribution, and engine version.

## 14. Paging and Consistency Rules

### 14.1. Paging State Remains Bound to the Query

Whether reading from a new table or an index, Cassandra's paging state is tied to **the exact same CQL, bind values, and predicates**. Never take a token from course A and apply it to course B, or switch from `ACTIVE` to `COMPLETED`.

If an API combines multiple month buckets, the application cursor must record **the current bucket and its corresponding continuation state**, never mixing paging states from different partitions.

### 14.2. LIMIT Does Not Replace Access Paths

```sql
SELECT student_id
FROM learning.enrollments_by_course_status_month
WHERE tenant_id = ?
  AND course_id = ?
  AND enrollment_status = ?
  AND month_bucket = ?
LIMIT 20;
```

On the designed table, Cassandra reads one partition in clustering order, and `LIMIT 20` caps total results. If a query relies on `ALLOW FILTERING` and must scan large amounts of data, `LIMIT 20` does not bound the underlying work proportionally.

Page size controls rows fetched per page round trip, **not** the maximum rows returned by the overall query.

### 14.3. Per-Replica Consistency Does Not Sync Projections

Levels like `LOCAL_ONE` or `LOCAL_QUORUM` govern how many replicas must respond per replication factor and datacenter. They **do not turn two denormalized tables into one ACID transaction**.

When an event is written to the source table before the projection updates, querying the new read table can miss the record even at high consistency. Solve this via source-of-truth design, event retries, and reconciliation.

## 15. Integration Testing in Spring Data Cassandra

Unit tests mocking `CassandraRepository` only verify that the service calls a Java method. They **do not verify** the new table's CQL, primary key validity, or index performance.

### 15.1. Functional Scenarios

Use Testcontainers Cassandra or an isolated test cluster:

1. Create the `learning` keyspace and both tables via CQL migrations.
2. Seed multiple students into one course with differing statuses and timestamps.
3. Seed the same students into another course to verify course-level partitioning.
4. Write records into the new table following the exact `month_bucket` rule.
5. Call the new table's repository using the full partition key.
6. Assert results exclude mismatched students, courses, statuses, or months.
7. Verify `enrolled_at DESC` ordering and tie-breaking on identical timestamps.
8. Transition status and verify the old projection row is deleted and the new key is written.
9. Test retrying the same event ID without creating duplicate enrollments.
10. Test migrations/backfills with records actively changing status.

### 15.2. Repository Assertion Pattern

The snippet below assumes `repository` is injected, schemas/fixtures are ready, and the queried key matches exactly one enrollment:

```java
import static org.assertj.core.api.Assertions.assertThat;

List<CourseStatusMonthEnrollment> rows =
    repository.findByKey_TenantIdAndKey_CourseIdAndKey_EnrollmentStatusAndKey_MonthBucket(
        tenantId, courseId, "ACTIVE", 202611);

assertThat(rows).hasSize(1);
assertThat(rows.get(0).getStudentId()).isEqualTo(studentId);
```

This is an abbreviated snippet, not a standalone Java class. In real tests, import `List` and `UUID`, inject the repository, and seed matching primary-key fixtures.

### 15.3. Testing Index-Based Queries

If evaluating 2i/SAI, write dedicated tests confirming:

- The test cluster **actually supports** the chosen index type and CQL DDL.
- The index finished building before benchmarking.
- The real query is supported without unintended `ALLOW FILTERING`.
- Results stay accurate when indexed column values change or are deleted.
- Tail latency stays healthy on large, skewed data, not just a few rows.
- No unacceptable fan-out or resource spikes occur under concurrent load.

Single-node Testcontainers works well for validating syntax and functionality, yet **cannot fully simulate** multi-node fan-out, replica consistency, or production tail latency. Architectural benchmarks require a topology and dataset representative of production.

## 16. Concrete Decision Scenarios

### Scenario A: Core Screen "ACTIVE Students in a Course"

- Query is called continuously, needs newest first, and requires pagination.
- Status has low cardinality; hot courses have huge row counts.
- Strict p99 SLA; cluster-wide scans are unacceptable.

**Prioritize evaluating a table keyed by course + status + bucket**, with projection syncing, matching clustering, and worst-case testing. An index can still be benchmarked, yet should not replace a read model by default.

### Scenario B: Rare Report Looking Up a Rare Event Code

- Query runs infrequently with a highly selective predicate.
- Server has SAI supporting the exact data type and condition.
- No cluster-wide `ORDER BY` on another column is needed.

**Consider an index first**, benchmark, and inspect write/storage overhead. Maintaining a whole new table may carry operational costs disproportionate to the benefit.

### Scenario C: Filtering a Few Dozen Rows Inside a Small Partition

- Query already provides the full partition key.
- Partition row count is capped by an explicit data invariant.
- Regular-column filtering runs rarely with no tight SLA.

**Consider application-side filtering or `ALLOW FILTERING` after measuring**, depending on semantics and result bounds. Avoid filtering only the first page and missing matching rows on later pages.

### Scenario D: Users Want to Filter 12 Arbitrary Fields

- Nearly infinite query combinations.
- Large dataset, multiple text fields, and varied sort orders.
- No small set of stable query patterns.

**Do not build 2^12 tables and do not automatically index every column.** Analyze requirements, permitted filter sets, SAI where appropriate, or a dedicated search/analytics engine. Keep Cassandra serving business queries with clear access paths.

### Scenario E: Adding SAI to Upstream Cassandra 4.1

SAI must not be assumed available in upstream Cassandra 4.1. **Never treat Cassandra 5.0 index syntax as supported on every cluster.** Before writing migrations, confirm exact version/distribution; if unsupported, choose among actual 2i capabilities, separate read tables, or suitable external tools.

## 17. Anti-Patterns and Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `InvalidQueryException` for missing partition key | Query does not match the table's access path | Design a query-driven table or evaluated index |
| Adding `ALLOW FILTERING` makes it run, yet p99 spikes | Filtering lots of data before returning few rows | Remove filtering from hot paths; build a read model |
| `LIMIT 20` still times out | `LIMIT` only caps output, not work to locate matches | Measure scanned/read work and fix the access path |
| Status index is very slow for `ACTIVE` | Common predicate, low selectivity / huge fan-out | Benchmark worst case; redesign partition model |
| SAI DDL is rejected | Unsupported version, distribution, or syntax | Check Cassandra server version and docs |
| New table reads fast, yet data is missing | Writers/backfill/projection out of sync | Add retries, checkpoints, reconciliation, gradual cutover |
| Changing status creates duplicate records | Partition-moving projection forgot old-key delete or retried badly | Track transitions by event ID and old/new keys |
| New table partition grows too large | Poor bucket choice; hot course accumulates huge data | Evaluate sharding/bucketing, retention, and SLAs |
| Page 1 is right, yet later pages break | Cursor reused across changed filters/buckets/CQL | Tie paging state to query identity and bind values |
| Changing consistency does not align two tables | Consistency level does not sync projections | Establish source-of-truth and reconciliation |
| Schema migration causes load spikes | Unthrottled index builds or backfills | Roll out in phases, monitor, and throttle |
| Code calls `findByStatus` on old entity | Spring Data derived queries do not bypass CQL rules | Align tables/indexes with workload |
| Retries duplicate enrollments | Generating fresh UUIDs/timestamps on each retry | Use stable event keys and idempotent writes |
| Local tests pass, production fails | Test data/single node hides skew and topology | Benchmark multi-node clusters with realistic data |

### Debugging Order

1. Write down the endpoint's real **query pattern** and required ordering.
2. Confirm the queried table's **`PRIMARY KEY`** and clustering order.
3. Inspect the **actual CQL**—which predicates use keys and which filter regular columns.
4. Confirm whether the server has a suitable, ready **2i/SAI**.
5. Measure **partition sizes, rows read, p95/p99, and fan-out** under worst-case inputs.
6. Estimate new-table costs: disk, extra writes, backfills, and projection lag.
7. Run a proof-of-concept on real Cassandra, then decide from numbers.
8. If building a new table, plan migrations, retries, and reconciliation from day one.

## 18. Self-Guided Practice Exercises

Given the table:

```sql
CREATE TABLE learning.orders_by_customer (
    tenant_id uuid,
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    order_status text,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Product requirements:

- **Q1:** View the 20 newest orders for a customer within a tenant.
- **Q2:** List all `PENDING` orders for a tenant sorted newest first.
- **Q3:** Once per quarter, look up a rare `order_id` in the historical table.
- **Q4:** Within a customer holding at most 25 orders, filter orders with `total_amount >= 100` for an internal screen.
- **Q5:** View all tenant orders with 15 dynamic filters and arbitrary sorting.

Answer:

1. Why does Q1 map directly to partition key `(tenant_id, customer_id)`?
2. Does Q2 fit the current table? Should you simply add `ALLOW FILTERING`?
3. If creating `orders_by_tenant_status_day` for Q2, which partition key and clustering order should you choose?
4. Why can `order_status` be a problematic indexed predicate if `PENDING` makes up most rows?
5. When might an index on `order_id` make more sense than a new table?
6. What characterizes Q4 such that `ALLOW FILTERING` or app-side filtering **might** be acceptable after benchmarking?
7. Why should Q5 not mechanically lead to creating dozens of tables or indexes?
8. Does `LIMIT 20` prove Cassandra reads only 20 rows for Q2?
9. If an order transitions from `PENDING` to `PAID`, why must a read model using status in its partition key delete the old key and insert the new key?
10. If choosing daily buckets while a large tenant generates 10 million orders/day, what else must you evaluate?
11. Why is an integration test on a single-node Cassandra insufficient to prove index p99 on a multi-node cluster?
12. When adding a new table, what is the safe rollout/backfill/cutover sequence?
13. Why does `LOCAL_QUORUM` not automatically keep two read model tables synchronized instantaneously?
14. Distinguish `Slice` from `Page` in multi-record Cassandra pagination APIs.
15. Which metrics must be monitored after shifting traffic to the new table?

**Hints:** Q1 aligns with the partition key and clustering order. Q2 is a new read direction; evaluate a table keyed by `(tenant_id, order_status, bucket)` or a distribution suited to load/data, clustered by `created_at DESC`. Q3 can consider an index if selectivity/version/benchmarks fit, though an `order_id` lookup table may still be needed if extreme speed is required. Q4 operates on a small bounded set. Q5 likely needs search/analytics. Changing status mutates the partition key; there is no automatic cross-projection ACID transaction.

## 19. Architectural Decision Checklist

- [ ] Documented exact **query inputs**, filters, sort order, output, and SLAs.
- [ ] Confirmed partition key and clustering columns of existing tables.
- [ ] Avoided assuming "few rows returned = few rows read."
- [ ] Distinguished `LIMIT`, page size, paging state, and `ALLOW FILTERING`.
- [ ] Verified index types supported by server/distribution/version.
- [ ] Benchmarked selectivity, skew, and hot partitions.
- [ ] Compared read latency at p95/p99, throughput, and cost per query.
- [ ] Compared write amplification, disk/compaction, backfills, and projection operations.
- [ ] Designed critical queries around **intentional partition keys**.
- [ ] When creating new tables, sized buckets/shards for projected growth.
- [ ] Applied CQL migrations before enabling readers and writers.
- [ ] Established stable event IDs, retry handling, and state transitions.
- [ ] Implemented backfill, shadow reads, reconciliation, rollback, and metrics.
- [ ] Avoided using `ALLOW FILTERING` to patch missing access paths on hot paths.
- [ ] Validated indexes on the exact Cassandra version and representative data.
- [ ] Never mixed paging states across changed tables, filters, partitions, or CQL statements.
- [ ] Tested on real Cassandra with production-representative topology benchmarks.

## 20. Key Takeaways

**Create a new table when you need a high-load query path with stable predicates, clear ordering, and SLAs that indexes or filters struggle to meet.** Cassandra works best when partition keys and clustering columns mirror how data is read, even when that requires intentional duplication.

**Indexes are valuable tools for fitting workloads, not default replacements for data modeling.** 2i and SAI have distinct scopes; SAI must be verified against server, distribution, and version. `ALLOW FILTERING` is acceptable only after bounding the filter scope and measuring cost.

**New tables are not free:** they require extra writes, backfills, state transitions, eventual consistency, idempotency, and reconciliation. Good decisions rest not on "the CQL ran without errors," but on **query correctness, predictable p99, operational cost, and stability as data grows**.

### References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/)
- [Apache Cassandra — Secondary Indexes](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/indexing-concepts.html)
- [Apache Cassandra — Storage-Attached Indexing](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-overview.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html)
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
