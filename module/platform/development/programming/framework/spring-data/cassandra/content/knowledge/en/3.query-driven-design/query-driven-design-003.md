# Data Denormalization and Intentional Duplication

In a relational database, a design typically tries to store each fact in one place and then uses `JOIN` to combine data across screens. With **Apache Cassandra**, a more effective approach is usually **designing tables from concrete queries** and storing a subset of data repeatedly across multiple tables so each query finds the exact partition it needs to read. That is **intentional data denormalization**.

Spring Data Cassandra helps map entities, organize repositories, and execute CQL via `CassandraTemplate` or the Java Driver. However, no API can automatically turn a table designed for read path A into a table optimized for read path B. Developers still must decide **which data to duplicate, where to duplicate it, how to update it, and what consistency lag is acceptable**.

After this lesson, you should be able to:

- Start from a list of screens/APIs to decide whether multiple tables representing the same business event are needed.
- Distinguish **query-model duplication** from Cassandra's **inter-node replication**.
- Design partition keys and clustering columns for each read direction, and explain which CQL queries are supported.
- Choose how to synchronize replicas, handle retries, handle data changes, and control storage/write costs.
- Apply Spring Data Cassandra without assuming repositories or batches create relational transactions.

## 1. Why does Cassandra encourage query-driven design?

Cassandra distributes data according to the **partition key**. A query that specifies the full partition key usually has a predictable access path: the system routes to the replicas owning that partition, then reads rows along clustering columns. Cassandra does not provide a general cross-table `JOIN` model like an RDBMS.

Suppose an online learning system needs two APIs:

1. `GET /tenants/{tenantId}/students/{studentId}/enrollments`: displays the courses a student has enrolled in, newest first.
2. `GET /tenants/{tenantId}/courses/{courseId}/students`: displays the list of students in a course, newest first.

Both APIs describe the same **student enrollment in a course** event, but the starting point of the query differs:

| Perspective | Always-known query condition | Data to read | Desired order |
| --- | --- | --- | --- |
| Student's courses | `tenant_id`, `student_id` | `course_id`, course title, enrollment status | Enrollment timestamp descending |
| Course's students | `tenant_id`, `course_id` | `student_id`, student name, enrollment status | Enrollment timestamp descending |

If there is only a table partitioned by `(tenant_id, student_id)`, querying by `course_id` alone does not know which partition to read. Conversely, having only a table partitioned by `(tenant_id, course_id)` creates the same problem for the student API.

This is where creating **two tables for two read paths** comes in, accepting storage of the same enrollment event in both places.

> **Distinction:** *Denormalization* is an application data-modeling decision: storing the same information across multiple tables or rows to serve queries. *Replication* is Cassandra's mechanism for copying each partition's data to multiple nodes according to the keyspace's replication factor. Having two denormalized tables does not mean a replication factor of two; nor does inter-node replication automatically synchronize two application tables with each other.

## 2. Designing two tables from two read paths

Assume the `learning` keyspace already exists, a student does not enroll twice in the same course, and each enrollment event has a stable `enrolled_at`. Illustrative model:

```mermaid
flowchart LR
    E["Enrollment event<br/>tenant, student, course, enrolledAt, status"] --> A["enrollments_by_student<br/>partition: tenant + student"]
    E --> B["students_by_course<br/>partition: tenant + course"]
    A --> Q1["API: student's courses"]
    B --> Q2["API: course's students"]
    C["Course catalog<br/>current title"] -. "copied display name" .-> A
    D["Student profile<br/>current display name"] -. "copied display name" .-> B
```

### Table 1: enrollments by student

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    course_id uuid,
    course_title text,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, course_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, course_id ASC);
```

- `(tenant_id, student_id)` is a **composite partition key**: each tenant/student pair defines one logical partition.
- `enrolled_at` and `course_id` are **clustering columns**: sorting enrollments in descending time order while distinguishing rows if timestamps collide.
- `course_title` is data **copied for display** in the list, avoiding per-row course title lookups.
- `enrollment_status` is enrollment metadata; if status also appears in the other table, it must be updated in both.

Query serving the first API:

```sql
SELECT enrolled_at, course_id, course_title, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

The application can configure **page size** in Spring Data / Java Driver to read incrementally when enrollment counts are large. Newest-first ordering is a clustering property of the table, not the result of a cluster-wide sort operation.

### Table 2: students by course

```sql
CREATE TABLE IF NOT EXISTS learning.students_by_course (
    tenant_id uuid,
    course_id uuid,
    enrolled_at timestamp,
    student_id uuid,
    student_display_name text,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, course_id), enrolled_at, student_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, student_id ASC);
```

Query serving the second API:

```sql
SELECT enrolled_at, student_id, student_display_name, enrollment_status
FROM learning.students_by_course
WHERE tenant_id = ? AND course_id = ?;
```

In this table, the partition key switches to `(tenant_id, course_id)`. Cassandra locates rows belonging to that course without scanning every student. `student_display_name` is a copy of profile information serving the list screen.

For the same enrollment, the two tables will hold two rows sharing the same `tenant_id`, `student_id`, `course_id`, `enrolled_at`, and `enrollment_status`. **Each table answers one concrete query**, rather than acting as a single generic table for arbitrary cases.

### Queries still left unsolved

The two tables above do **not** natively support questions such as:

- "What are all enrollments across all tenants with `enrollment_status = 'ACTIVE'`?"
- "List all students whose name contains keyword X" without suitable search infrastructure or indexing.
- "Accurately count active students for every course system-wide" via a cheap scan operation.

Do not blindly add `ALLOW FILTERING` to make partition-key-missing queries appear to work. Re-evaluate the business need and consider a dedicated projection table, appropriate counters/aggregations, or a search engine if truly required.

## 3. Choosing which fields to duplicate

Not every piece of data should be copied. Based on screen requirements, classify them:

| Data field | Recommended decision | Reason |
| --- | --- | --- |
| `tenant_id`, `student_id`, `course_id` | Present in tables needing routing/return | Identifiers, locate partition and row |
| `enrolled_at` | Store the same stable value in both tables | Preserves sort order and row address on updates |
| `enrollment_status` | Duplicate if both screens display it | Reading one table suffices, in exchange for synchronization |
| `course_title` | Duplicate in student's course list if needed | Saves reading course titles, though renaming causes many writes |
| `student_display_name` | Duplicate in course's student list if needed | Reduces application-side joins, though renaming requires updates |
| Long course descriptions, sensitive profile info | Usually kept at source data and fetched on demand | Limits row bloat, copy count, and edit/delete cost |

A critical decision is the **semantics of the copy**:

- **Point-in-time snapshot:** `course_title` represents the course title at the time the student enrolled. Renaming the course **does not** update historical enrollments. This makes sense if screens or reports must preserve data as it existed when the event occurred.
- **Current display value:** `course_title` must reflect the latest name. When the name changes, all rows holding a copy must be updated, or the read strategy must be changed to fetch the current name from the authoritative source.

These two meanings differ at the product level. Do not describe a copy as "always in sync" when the business actually intends a historical snapshot.

**Selection rule:** only copy a field when the read benefit is large enough and there is a clear plan for when it changes, expires, or needs deletion. For a field that changes frequently and is shared across millions of rows, an extra lookup or cache may be cheaper than updating millions of copies.

## 4. Putting the two tables into Spring Data Cassandra

In Spring Data Cassandra, each query-serving table is typically mapped to its own entity. Two entities can represent the same business event while having **different primary keys**.

Condensed example for `enrollments_by_student`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class StudentEnrollmentKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "student_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID studentId;

    @PrimaryKeyColumn(name = "enrolled_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant enrolledAt;

    @PrimaryKeyColumn(name = "course_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID courseId;

    // Add constructor, getters/setters, equals, and hashCode.
}

@Table("enrollments_by_student")
public class EnrollmentByStudent {
    @PrimaryKey
    private StudentEnrollmentKey key;

    @Column("course_title")
    private String courseTitle;

    @Column("enrollment_status")
    private String enrollmentStatus;

    // Add constructor, getters/setters, and factory logic from event.
}
```

In a real project, place the two public classes into separate Java files; the snippet above focuses on mapping. `@PrimaryKeyClass` and `@PrimaryKeyColumn` clearly declare the partitioned and clustered portions of the key. The `DESC` direction is defined in the example CQL schema; if Spring Data is responsible for schema generation, declare the corresponding ordering mapping and verify the resulting schema.

A repository can express the designed read query:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EnrollmentByStudentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey> {

    @Query("SELECT * FROM enrollments_by_student " +
           "WHERE tenant_id = ?0 AND student_id = ?1 LIMIT 50")
    List<EnrollmentByStudent> latestForStudent(UUID tenantId, UUID studentId);
}
```

`LIMIT 50` here limits **the total rows returned by the example query**, not a mechanism for fetching page two. When an API needs true pagination, use Spring Data Cassandra / Java Driver paging capabilities and continuation state, without assuming you can jump to arbitrary pages via `OFFSET` like in some SQL systems.

To write both representations, a service can use `CassandraTemplate` with the two mapped entities:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class EnrollmentProjectionWriter {
    private final CassandraTemplate template;

    public EnrollmentProjectionWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void apply(EnrollmentEvent event) {
        EnrollmentByStudent byStudent = mapToStudentView(event);
        StudentByCourse byCourse = mapToCourseView(event);

        template.insert(byStudent);
        template.insert(byCourse);
    }

    // mapToStudentView/mapToCourseView and DTOs omitted
    // to focus on persisting both representations.
}
```

This write snippet illustrates **the intent to write two tables**, not a failure-safe synchronization mechanism. If the first write succeeds and the second fails, the two screens can temporarily diverge. In Cassandra, `insert` has standard upsert/write semantics rather than rejecting existing rows by default.

Keep in mind: an entity mapping or repository method name **cannot** supply a missing partition key. Always verify the CQL query and design tables from the actual read direction.

## 5. Lifecycle of a denormalized record

### 5.1. Creating an enrollment

When a `StudentEnrolled` event arrives, the application must keep a stable set of values:

```text
eventId          = unique event ID
tenantId         = T
studentId        = S
courseId         = C
enrolledAt       = business-recorded enrollment timestamp
enrollmentStatus = ACTIVE
courseTitle      = display course title
studentName      = display student name
```

The two corresponding writes can be expressed in CQL:

```sql
INSERT INTO learning.enrollments_by_student
    (tenant_id, student_id, enrolled_at, course_id,
     course_title, enrollment_status)
VALUES (?, ?, ?, ?, ?, ?);

INSERT INTO learning.students_by_course
    (tenant_id, course_id, enrolled_at, student_id,
     student_display_name, enrollment_status)
VALUES (?, ?, ?, ?, ?, ?);
```

Always use **the exact same `enrolled_at` and identifier keys from the event**, even during retries. If each retry calls `Instant.now()` to generate a new clustering key, the application will insert extra rows instead of overwriting the original record.

### 5.2. Changing status

If the student cancels the enrollment, both screens must reflect the new status. Both updates must target the **full primary key**:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = 'CANCELLED'
WHERE tenant_id = ? AND student_id = ?
  AND enrolled_at = ? AND course_id = ?;

UPDATE learning.students_by_course
SET enrollment_status = 'CANCELLED'
WHERE tenant_id = ? AND course_id = ?
  AND enrolled_at = ? AND student_id = ?;
```

If the application did not retain the original `enrolled_at`, locating the exact row to update becomes difficult. This is why values inside a primary key must be **stable**. When business logic requires changing a key value, you typically must insert a new row and perform a controlled delete of the old row.

### 5.3. Editing a copied name

Renaming a course may require updating `course_title` for every student enrolled in that course. However, in `enrollments_by_student`, data is partitioned **by student**, not by course. There is no automatic, efficient CQL update across all partitions based on `course_id`.

There are three options depending on requirements:

1. **Keep a snapshot:** do not update history; explicitly document the meaning as "title at the time of enrollment."
2. **Read current name from the authoritative source:** the list returns `course_id`, and the application layer fetches/batch-gets course titles via another read model or cache.
3. **Intentional fan-out update:** given the list of affected enrollments, emit a `CourseRenamed` event, find the write keys to update using a suitable access model, and update each copy; track progress and retries.

Do not pick option 3 merely because the field was already duplicated: for a course with many students, the write volume on a rename can be massive. If fan-out updates are needed, design upfront how to locate all copies and handle partial updates.

### 5.4. Deletion, expiration, and privacy requirements

Deleting an enrollment or a profile must identify **every representation holding the data to be removed**. Deleting a row from the first table does not automatically delete the corresponding row from the second table.

If using `TTL`, evaluate write time, expiration duration, and update rules across each table. Expired or deleted data creates **tombstones** and incurs read/compaction overhead; multiple copies with short TTLs can amplify this issue. For personal data, fewer duplicated fields mean a smaller footprint to trace during deletion/updates.

## 6. Consistency across copies: choosing a clear contract

Duplication speeds up reads, but raises the question: **when is an update considered complete?**

| Approach | How it works | Trade-off |
| --- | --- | --- |
| Synchronous dual writes in request | Service sends two writes sequentially, tracks errors, and runs retries/reconciliation | Partial-write window exists, increases request latency |
| Write source of truth, update projections via events | Record change in managed source, publish durable events, consumers update both read tables | Propagation lag exists; requires operating consumers, replay, and reconciliation |
| Avoid duplicating frequently changing fields | Store IDs only; look up current value from source/cache on read | Increases read hops or result-merging complexity |

In larger systems, you can use a **source of truth** for enrollment state and treat `*_by_*` tables as **read projections**. For example:

```mermaid
flowchart TD
    A["API: write enrollment"] --> B["Reliable source of changes"]
    B --> C["Durable enrollment event"]
    C --> D["Consumer creates/updates projections"]
    D --> E["enrollments_by_student"]
    D --> F["students_by_course"]
    D --> G["Track errors, retries, reconciliation"]
    G -. "reprocess missing copies" .-> D
```

This is an **architectural pattern**, not a built-in feature of Spring Data Cassandra. If using an outbox, CDC, or message broker, you must design change writes and event publishing so events are not lost between steps. Merely calling two `template.insert(...)` calls inside one method is not enough to provide that guarantee.

### Why `BATCH` and consistency levels do not solve this automatically

- **Logged batch** uses a batch log to help ensure batch mutations complete, but does not provide relational-transaction isolation: tables/partitions may still be observed at different points in time. Batches spanning many partitions also add coordination overhead; do not use them as a trick to speed up bulk writes.
- **`LOCAL_QUORUM`, `LOCAL_ONE`**, and other consistency levels govern acknowledgment/read quorum across **replicas of a single data operation**, not instant version parity between two rows in two application tables. Tuning consistency does not replace a projection update pipeline.
- **Lightweight transactions (LWT)** with `IF` conditions are useful for compare-and-set on specific data, but carry their own latency cost and semantics. LWT is not a default solution to turn multi-table updates into general ACID transactions.
- **`@Transactional`** in Java code must not be assumed to perform ACID rollbacks across multiple Cassandra partitions/tables like in an RDBMS. Check what transaction manager and resource layer are actually configured.

To avoid "one API sees `ACTIVE`, another sees `CANCELLED`," define a clear user contract: is **eventual consistency** over a few seconds acceptable, should the UI show "processing," or must critical actions re-read the authoritative source?

## 7. Retries, event ordering, and self-healing

Distributed systems can time out even when a write has actually been applied. Therefore, projection workers must tolerate **reprocessing the same event**.

**Deterministic write keys.** An enrollment event must always produce the exact same partition key and clustering values, never a new timestamp or new random UUID on retry. Re-writing the same data to the same key is generally far safer than creating duplicate rows.

**Idempotency alone is insufficient if events arrive out of order.** For example:

```text
E1: enroll ACTIVE, version 10
E2: cancel CANCELLED, version 11

Consumer processes E2 first, then retries delayed E1
=> an older write can overwrite the newer state if ordering is uncontrolled.
```

Cassandra resolves cell conflicts using write timestamps and its reconciliation rules; a `version` column inside a row **does not automatically block** writes of older versions. Solutions must be chosen deliberately: sequential processing by business key, version checks with compare-and-set/LWT where suitable, or reliable event-timestamp mechanisms alongside rules for deletes and duplicates. Do not assume the order a consumer receives events equals business order.

**Reconciliation.** Provide a way to detect missing projections, inspect progress per event/partition, run replays, and repair drift. For asynchronous write pipelines, monitor at minimum event backlog, projection lag, retry rate, and dead-letter/final processing failures.

**Reading before projections catch up.** If a user just enrolled and immediately opens the list, consider returning the result from the just-completed write, merging pending state, or reading from the authoritative source in contexts requiring "read-your-writes." Expecting a higher consistency level on the projection table will not resolve an event that has not yet been applied to that table.

## 8. Controlling costs: adding tables is not free

Denormalization trades **read cost** for **write, storage, and operational cost**.

| Aspect | When adding a projection table | What to measure |
| --- | --- | --- |
| Reads | Queries hitting the right partition are cheaper and predictable | p95/p99 latency, partitions touched, page size |
| Writes | One event can trigger multiple mutations | Writes per event, timeouts, retries |
| Storage | Duplicated keys and display columns, plus replication per table | Disk usage, write amplification, compaction |
| Updates | Changing shared data can cause fan-out | Rows to update, convergence time |
| Operations | Additional consumers, replay/reconciliation jobs, and schemas | Projection lag, sync failures, tombstone volume |

### Partitions must have realistic bounds

`enrollments_by_student` is partitioned by student, so partitions stay relatively small if each student has dozens or hundreds of enrollments. `students_by_course` can grow into a **very large partition** if a course attracts hundreds of thousands or millions of students.

In that case, consider controlled time **bucketing** or sharding, for example:

```sql
CREATE TABLE IF NOT EXISTS learning.students_by_course_month (
    tenant_id uuid,
    course_id uuid,
    bucket_yyyymm int,
    enrolled_at timestamp,
    student_id uuid,
    student_display_name text,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, course_id, bucket_yyyymm),
                 enrolled_at, student_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, student_id ASC);
```

Here, the query **must know the bucket** to locate the partition. To display data spanning multiple months, the application must read the required buckets and merge results in the right order. Bucketing bounds partition size while increasing query orchestration responsibility; choose bucket width based on actual traffic, retention, and acceptable partition limits.

### Proper pagination with Cassandra

The driver supports paging via **paging state** for a specific query and parameter set. To continue fetching data, keep the same CQL, bound values, sort order, and conditions; do not treat paging state as a generic page number usable across different queries. Pagination is not an immutable snapshot if data is modified while browsing.

For list-reading APIs, define an appropriate page size and return limit. When "next page" is needed, pass a controlled continuation token or use Spring Data / driver paging support. Do not load an entire partition into a huge `List` only to slice pages in memory.

### TTL and tombstones

If enrollment data expires automatically, TTL across both tables must have **compatible lifecycle semantics**. Updating with inconsistent TTLs can cause one copy to outlive the other. Deleting many rows or using short TTLs creates tombstones; measure slow reads, partition sizes, and compaction pressure before assuming adding tables is always fast.

## 9. Decision process for whether to denormalize

A practical workflow before writing `@Table` or repositories:

1. **List actual queries.** For each API, record required inputs, returned dataset, ordering, pagination method, load level, and consistency requirements.
2. **Design partitions for each read path.** State `partition key`, `clustering columns`, and valid CQL. Check for hot partitions, unbounded partition growth, and missing-key queries.
3. **Minimize duplicated data.** Place in a projection only the columns needed by the screen or for key operations; avoid copying the entire source entity.
4. **Decide source of truth and copy semantics.** Snapshot or current value? Who updates on rename, status change, deletion, or expiration?
5. **Define the consistency contract.** How much lag is tolerable, how missing data is detected/healed, how retries work, and which actions verify the authoritative source?
6. **Estimate operational cost.** Count writes and size per event, update fan-out, post-replication storage, read load, paging, tombstones, and compaction.
7. **Validate with CQL and representative load.** Run against near-realistic partition sizes; monitor Java Driver, Spring Data, and Cassandra cluster metrics.

### When should you hold off on adding a copy?

Do not create a new table merely for a rarely used filter. If data is small, infrequently read, and can be served via key lookup plus application-layer filtering at acceptable cost, that simpler path may be better. Some queries fit specialized indexing features of the Cassandra version in use; evaluate against data distribution, load, and operational plans. Do not assume every search requirement must become a `*_by_*` table.

Conversely, if a critical screen has high read frequency, stable queries, a clear access path, and controllable copy updates, denormalization is often worth considering.

## 10. Design exercise

The system receives an additional requirement: "Display the 20 most recent enrollments of a course; allow status transitions `ACTIVE` → `COMPLETED`; student names must reflect profile changes within at most 5 minutes."

Answer:

1. Which of the two initial tables serves this query? What are the partition key and clustering columns?
2. When status changes, which rows must be updated? If the second command times out, how do you detect and fix the divergence?
3. Is student name a snapshot or a current value? If a course has one million students, how does renaming cost differ from changing one student's `enrollment_status`?
4. When displaying a course with a million students, why is `LIMIT 20` alone insufficient for long-term pagination UX? When is bucketing needed?
5. Does adding `@Query` filtering `enrollment_status` while dropping `course_id` make the query any more efficient?

**Solution direction:** the API uses `students_by_course` with `(tenant_id, course_id)`; status must be synchronized in both projections; current names can be updated via events or fetched from an authoritative source depending on whether the 5-minute bound is met. Calculate load and partition size before choosing to keep the key as-is or bucket it. Repositories and `@Query` do not replace a partition key, so a query omitting `course_id` still requires redesigning the access path.

## Key takeaways

In Cassandra, **denormalization is a query-design decision**: the same event may exist in multiple tables, each serving one clear read path. Spring Data Cassandra simplifies entity mapping, repositories, and read/write operations, but does not automatically solve cross-table synchronization, event ordering, paging, or oversized partitions.

A good design always comes with three answers: **which query is optimized, how duplicated data is updated, and whether operational costs remain acceptable as data scales**.
