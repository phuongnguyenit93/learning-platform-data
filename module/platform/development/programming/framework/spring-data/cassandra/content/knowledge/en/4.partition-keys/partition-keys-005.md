# Static columns and shared data within a partition

In **Apache Cassandra**, a table can store multiple rows sharing the same **partition key** but having different **clustering keys**. Sometimes those rows need to read a shared piece of information, such as the **course title** for an entire list of students enrolled in a course. If this column is stored as a regular column in every row, each course title change would require updating many rows in the same partition.

A **static column** (`STATIC` column) is a CQL mechanism that stores one value **shared at the partition level**, while keeping regular columns at the row level. It is a useful table-design option when shared data truly has the same scope as the partition key.

In the **Spring Data Cassandra** module, you need to understand the difference between partition keys, clustering columns, and static columns before writing entities, repositories, or queries with `CassandraTemplate`. Java APIs assist with mapping and executing CQL; the sharing scope of a static column is still governed by the **Cassandra schema**.

After this lesson, you will be able to:

- Explain precisely where a static column is stored and its scope of effect.
- Design a table with a composite partition key, clustering columns, and static columns matching CQL access paths.
- Distinguish updating static columns from updating regular columns and read static values with `SELECT DISTINCT`.
- Map static columns in Spring Data Cassandra and avoid overwriting shared values when saving entities.
- Identify limitations around large partitions, key changes, TTL, deletions, consistency, and query-driven table modeling.

## 1. From partition key to static column

Suppose we need to display students enrolled in a course. An API accepts `tenantId` and `courseId`, then returns enrollments in descending chronological order:

```text
GET /tenants/{tenantId}/courses/{courseId}/enrollments
```

The design can use partition key `(tenant_id, course_id)` to read the exact enrollments of one course in one tenant. Each enrollment is distinguished by `enrolled_at` and `student_id`.

Suppose the course has two students:

| tenant_id | course_id | enrolled_at | student_id | student_name | course_title |
| --- | --- | --- | --- | --- | --- |
| T1 | C1 | 2026-11-20 09:00 | S1 | Alice | Hands-on Cassandra |
| T1 | C1 | 2026-11-19 14:00 | S2 | Bob | Hands-on Cassandra |

Both rows share `course_title` because they belong to the same course C1. If the course title changes, storing `course_title` as a regular column forces the application to update both S1 and S2, as well as every other enrollment row.

When `course_title` is **static**, Cassandra maintains a shared value for **partition T1/C1**, while each enrollment row only holds its own data:

```mermaid
flowchart TD
    P["Partition: (tenant_id=T1, course_id=C1)"]
    P --> S["Static: course_title = Hands-on Cassandra<br/>instructor_name = Minh"]
    P --> R1["Row 1: enrolled_at, student_id=S1,<br/>student_name=Alice, status=ACTIVE"]
    P --> R2["Row 2: enrolled_at, student_id=S2,<br/>student_name=Bob, status=ACTIVE"]
    Q["Partition: (tenant_id=T1, course_id=C2)"]
    Q --> SQ["Static: course_title = Java Programming"]
    Q --> RQ["Enrollment rows for C2"]
```

**A static value is shared within one partition.** The same column name in another partition has an independent value. It is not a global variable for the table, keyspace, tenant, or entire Cassandra cluster.

### Distinguishing the column types

| Column type | Characteristic | In the example |
| --- | --- | --- |
| **Partition key** | Identifies the logical partition and data routing | `tenant_id`, `course_id` |
| **Clustering column** | Identifies rows inside a partition and storage/read order | `enrolled_at`, `student_id` |
| **Regular column** | Per-row value identified by the entire primary key | `student_name`, `enrollment_status` |
| **Static column** | Shared value across all rows in the same partition, independent of clustering key | `course_title`, `instructor_name` |

This is distinct from **replication factor**. Cassandra still replicates the partition's data across replicas according to keyspace configuration. `STATIC` describes **the logical scope of a column in a table**, not the number of copies across nodes.

## 2. Defining a static column in CQL

Assume the `learning` keyspace already exists. A table serving student-by-course queries:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_course (
    tenant_id uuid,
    course_id uuid,
    enrolled_at timestamp,
    student_id uuid,

    course_title text STATIC,
    instructor_name text STATIC,

    student_name text,
    enrollment_status text,

    PRIMARY KEY ((tenant_id, course_id), enrolled_at, student_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, student_id ASC);
```

Reading each part of the schema:

1. **`(tenant_id, course_id)`** is the composite partition key. Each tenant/course pair forms a separate logical partition.
2. **`enrolled_at`** is the first clustering column. Cassandra orders rows in the partition in descending chronological order via `CLUSTERING ORDER BY`.
3. **`student_id`** is the second clustering column to distinguish two rows with the same `enrolled_at`.
4. **`course_title`** and **`instructor_name`** have the `STATIC` keyword: each column holds one logical value for the entire partition.
5. **`student_name`** and **`enrollment_status`** are regular columns; each enrollment can have a different value.

Static columns **are not part of the primary key**. They do not assist query routing or create additional sort orders; they only change how data is organized **within an identified partition**.

### Conditions for declaring `STATIC`

Under the CQL model:

- The table **must have at least one clustering column**. A table with only a partition key already has at most one logical row per partition; declaring `STATIC` there is invalid.
- Only columns **not in the primary key** can be declared `STATIC`.
- Declaring `STATIC` does not remove the need to design a partition key suited to queries.
- Column data types and storage still follow CQL rules; the `STATIC` keyword does not make a column an index or a unique constraint.

An **invalid** example because a clustering column is missing:

```sql
-- Invalid: PRIMARY KEY has only a partition key.
CREATE TABLE learning.course_metadata_invalid (
    course_id uuid PRIMARY KEY,
    title text STATIC
);
```

If you only need **one metadata record per course**, instead of forcing `STATIC`, use a separate table:

```sql
CREATE TABLE IF NOT EXISTS learning.course_metadata_by_id (
    tenant_id uuid,
    course_id uuid,
    title text,
    instructor_name text,
    PRIMARY KEY ((tenant_id, course_id))
);
```

In this metadata table, a partition has only one logical row. `title` and `instructor_name` are regular columns, yet in practice they already reside in the partition's single row.

## 3. Writing and reading static data

### 3.1. Writing rows in the same partition

The following examples use `?` parameters bound from an application via prepared statements; they are not literals typed directly into `cqlsh`:

```sql
INSERT INTO learning.enrollments_by_course (
    tenant_id, course_id, enrolled_at, student_id,
    course_title, instructor_name, student_name, enrollment_status
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);

INSERT INTO learning.enrollments_by_course (
    tenant_id, course_id, enrolled_at, student_id,
    student_name, enrollment_status
) VALUES (?, ?, ?, ?, ?, ?);
```

Suppose both statements write to partition `(T1, C1)` with two different `student_id` values. The first sets `course_title = 'Hands-on Cassandra'` and `instructor_name = 'Minh'`. The second omits those columns, so it **does not create a separate copy for the second student**.

When reading all enrollments:

```sql
SELECT enrolled_at, student_id, student_name,
       enrollment_status, course_title, instructor_name
FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?;
```

The logical result of the two rows might look like this:

```text
enrolled_at       student_id  student_name  status  course_title
2026-11-20 09:00  S1          Alice         ACTIVE  Hands-on Cassandra
2026-11-19 14:00  S2          Bob           ACTIVE  Hands-on Cassandra
```

**Static columns appear in every returned result row**, yet in Cassandra's storage model, they represent a shared value within the partition. Do not confuse "repeated value in a `ResultSet`" with "writing a static copy per row".

### 3.2. Updating a static column only needs the partition key

When course C1 is renamed, the application can update it once using **the full partition key**, without listing `enrolled_at` or `student_id`:

```sql
UPDATE learning.enrollments_by_course
SET course_title = ?
WHERE tenant_id = ? AND course_id = ?;
```

After the update, the rows in that partition reflect the new title. Partitions for C2 or other tenants remain unaffected.

Compare this with updating an enrollment's status:

```sql
UPDATE learning.enrollments_by_course
SET enrollment_status = ?
WHERE tenant_id = ? AND course_id = ?
  AND enrolled_at = ? AND student_id = ?;
```

Because `enrollment_status` is a **regular column**, the statement must specify the **full primary key**, including both the partition key and clustering columns. If the application only knows `tenant_id` and `course_id`, it cannot update an individual student's row this way.

> **Note:** A regular Cassandra `UPDATE` has upsert write semantics. Updating a static column with a valid partition key can create static data for that partition even when no enrollment rows exist yet. Do not treat `UPDATE` success as proof that an enrollment already existed.

### 3.3. Reading only shared info with `SELECT DISTINCT`

If you only need a course's metadata without returning every student, use `SELECT DISTINCT` with the **partition key and static columns**:

```sql
SELECT DISTINCT tenant_id, course_id, course_title, instructor_name
FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?;
```

This query locates the partition and retrieves the shared data without forcing the application to receive one result row per student.

`SELECT DISTINCT` here follows different rules from arbitrary deduplication in relational SQL: the selected column list may only include the **partition key and static columns**. The following example is invalid because it tries to include clustering/regular columns in `DISTINCT`:

```sql
-- Invalid: student_id is a clustering column,
-- student_name is a regular column.
SELECT DISTINCT tenant_id, course_id, student_id, student_name
FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?;
```

Choose `DISTINCT` when you genuinely need a single shared-info row for the partition. If an API needs the student list, querying full rows remains the right choice.

### 3.4. Partitions containing only static data

A common source of business-logic bugs is that **static data has an independent lifecycle from individual clustering rows**:

- Static updates can happen even before any clustering rows exist.
- After deleting every individual enrollment row, static values can still remain.
- A partition query may return a **static-only** representation with empty clustering/regular values when no live clustering rows remain.

Therefore, **never treat a result carrying static columns as proof that enrolled students exist**. APIs checking enrollment presence or counting students must rely on actual clustering rows. When a course is deleted completely, decide whether to also delete the partition's static data.

## 4. How shared data interacts with the partition key

`STATIC` only makes sense when the data is truly **uniform by partition key**. Ask:

> For every row sharing the same partition key, must this field carry the exact same meaning and value?

Examples:

| Partition key | Proposed static field | Suitable? | Reason |
| --- | --- | --- | --- |
| `(tenant_id, course_id)` | Current course title | Usually yes | Title is determined by tenant and course |
| `(tenant_id, course_id)` | Sole instructor name | Conditional | Only true if each course has a single shared instructor |
| `(tenant_id, course_id)` | Student enrollment status | No | Each student can have a different status |
| `(tenant_id, course_id)` | Student quiz score | No | Value belongs to each student/quiz |
| `(tenant_id, student_id)` | Course title | No | One student can enroll in multiple courses |
| `(tenant_id, course_id, month_bucket)` | Current course title | Conditional | Shared **only within one bucket**, not automatically across buckets |

Important lesson: `STATIC` cannot "see across" partitions. If the same `course_id` appears in multiple partitions due to monthly bucketing, sharding, or tenant splitting, each partition has an **independent static copy**.

### When one partition grows too large

The `enrollments_by_course` table can create a huge partition for a course with millions of students. In Cassandra, oversized or hot partitions can increase latency, read cost, compaction work, and replica load.

One option is bucketing:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_course_month (
    tenant_id uuid,
    course_id uuid,
    month_bucket int,
    enrolled_at timestamp,
    student_id uuid,

    course_title text STATIC,
    student_name text,
    enrollment_status text,

    PRIMARY KEY ((tenant_id, course_id, month_bucket),
                 enrolled_at, student_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, student_id ASC);
```

Now `course_title` is static **per monthly partition**. If course C1 has enrollments in months 202611 and 202612, each month has its own static value. Renaming a course while updating only one bucket causes APIs for other months to display the old title.

There are two design directions:

1. Update every relevant bucket, with tracking and reconciliation mechanisms. You must know which buckets already exist.
2. Remove `course_title STATIC` from the enrollment list table, store only `course_id` in rows, and fetch the current title from `course_metadata_by_id` when needed.

The second option is usually easier to control when shared info changes frequently or when a course spans many partitions. The trade-off is an extra read or cache layer, depending on the API model.

## 5. Mapping static columns in Spring Data Cassandra

Spring Data Cassandra uses mapping metadata to convert CQL results into entities. In Spring Data Cassandra versions supporting this attribute, you can use **`@Column(value = "...", isStatic = true)`** to describe a static column on the Java side.

The example below illustrates the entity structure. Real classes should be placed in separate Java files with constructors, getters/setters, `equals`, and `hashCode` for the composite key per project conventions.

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EnrollmentKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "course_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID courseId;

    @PrimaryKeyColumn(name = "enrolled_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant enrolledAt;

    @PrimaryKeyColumn(name = "student_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID studentId;

    // Constructors, getters/setters, equals, and hashCode.
}
```

Entity:

```java
import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("enrollments_by_course")
public class EnrollmentByCourse {

    @PrimaryKey
    private EnrollmentKey key;

    @Column("student_name")
    private String studentName;

    @Column("enrollment_status")
    private String enrollmentStatus;

    @ReadOnlyProperty
    @Column(value = "course_title", isStatic = true)
    private String courseTitle;

    @ReadOnlyProperty
    @Column(value = "instructor_name", isStatic = true)
    private String instructorName;

    // Constructors, getters/setters.
}
```

Here:

- `@PrimaryKeyClass` and `@PrimaryKeyColumn` represent the composite key, distinguishing the partition part from the clustering part.
- `@Column(isStatic = true)` describes the static nature in mapping metadata, especially useful when Spring Data participates in schema generation.
- **The Cassandra schema is the source of truth for storage behavior.** Adding an annotation in Java alone does not convert an existing regular column on the cluster into a static column.
- `@ReadOnlyProperty` is used **intentionally in this example** so saving an enrollment entity does not carry along shared metadata values. Static data is written through a dedicated update flow. Not every entity using static columns must have this annotation; design according to your application's write strategy.

### Why be cautious with `repository.save(...)`?

Suppose a request creating a new enrollment still holds a stale `course_title` in the entity. If the code writes all fields of the entity simultaneously, the stale static value can be written back to the partition and affect **every other row**. When multiple threads write the same static column concurrently, the observed value depends on Cassandra's write/conflict-resolution rules, not on which entity was loaded first in the application.

To prevent this situation, you can:

- Use a read entity with `@ReadOnlyProperty` for static columns, and write metadata separately via CQL.
- Use a DTO for enrollment creation containing only the regular fields to write.
- Designate a single service/flow owning static metadata updates, with rules for handling concurrent updates.

### Writing static columns via the Java Driver

Spring Boot typically creates and manages `CqlSession` when an application configures Spring Data Cassandra. You can inject the session and execute CQL statements updating static columns:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class CourseStaticMetadataWriter {
    private final CqlSession session;
    private final PreparedStatement updateTitle;

    public CourseStaticMetadataWriter(CqlSession session) {
        this.session = session;
        this.updateTitle = session.prepare(
            "UPDATE enrollments_by_course " +
            "SET course_title = ? " +
            "WHERE tenant_id = ? AND course_id = ?");
    }

    public void renameCourse(
            UUID tenantId, UUID courseId, String newTitle) {
        session.execute(updateTitle.bind(newTitle, tenantId, courseId));
    }
}
```

This example assumes the default keyspace of `CqlSession` is `learning`. Otherwise, use the qualified table name `learning.enrollments_by_course`. Prepared statements are appropriate when CQL is executed repeatedly; reuse the application-managed session.

Using `CassandraTemplate` must obey the same rule: entity save methods may include all fields mapped as persistent. When you only want to update a static column, the most controllable approach is **an operation targeting the exact column and full partition key**, rather than saving back a whole entity read from a clustering row.

### Reading via repository or template

Repository reading enrollments by partition:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByCourse, EnrollmentKey> {

    @Query("SELECT * FROM enrollments_by_course " +
           "WHERE tenant_id = ?0 AND course_id = ?1 LIMIT 50")
    List<EnrollmentByCourse> firstEnrollments(
            UUID tenantId, UUID courseId);
}
```

Each returned entity can carry the same `courseTitle` and `instructorName`. That is the expected behavior when mapping each result row.

If an API only needs metadata, querying `SELECT DISTINCT` via `CqlSession` or using a suitable projection/DTO avoids transferring the entire student list. There is no need to read 50 entities just to call `getCourseTitle()` on the first one.

## 6. Lifecycle of static columns: updates, deletes, and TTL

### Updates and write conflicts

Writes to a static column in the same partition can race. Cassandra resolves conflicts by timestamp at the cell level; therefore, a request carrying stale data can still overwrite a newer change if the workflow does not manage versioning/ordering appropriately.

Example:

```text
T1: course_title = "Cassandra Basics"
T2: course_title = "Hands-on Cassandra"

Writer A holds the old title from an earlier read.
Writer B updates the title to the new one.
Writer A writes the old title later.
```

`STATIC` does not provide automatic optimistic locking. If this field requires update ordering guarantees, design an appropriate versioning mechanism, single writer, or conditional update; renaming a field or raising consistency level alone will not resolve all business conflicts.

### Deleting one row vs. deleting the entire partition

Deleting one enrollment by full primary key:

```sql
DELETE FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?
  AND enrolled_at = ? AND student_id = ?;
```

This statement targets a specific clustering row; the partition's static data can still remain.

Deleting the entire partition:

```sql
DELETE FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?;
```

The second statement targets the whole partition, including clustering rows and static data. Use it only when business logic genuinely requires removing all data for that course in this table.

If you only need to remove one static field, you can delete that specific column by partition key:

```sql
DELETE course_title FROM learning.enrollments_by_course
WHERE tenant_id = ? AND course_id = ?;
```

Distinguish clearly: **deleting a shared title** does not mean **deleting enrollments**.

### TTL and tombstones

Static columns can have different expiration policies from regular columns depending on the statement and schema. For metadata that must outlive enrollments, do not accidentally apply a short TTL that makes the course title vanish while enrollment rows are still live.

Conversely, if enrollments expire while static data remains, a metadata-only representation may persist. Deletes and TTLs generate tombstones, requiring attention to read load and compaction when updates/deletes are frequent. Define clearly whether **shared data lifetime** follows the partition's lifecycle or each individual enrollment's lifecycle.

## 7. Consistency and practical performance

### Static does not replace consistency mechanisms

Static columns are still Cassandra data written/read across replicas. Choosing `LOCAL_ONE` or `LOCAL_QUORUM` changes replica requirements and balances latency/consistency for the operation; it does not provide cross-table transactions.

In particular, `course_title STATIC` in `enrollments_by_course` and `title` in `course_metadata_by_id` **are two values in two different tables**. Changing one does not automatically synchronize the other, even at a higher consistency level. If current titles are kept in multiple tables, the application needs a clear source of truth and update/reconciliation workflow.

### One shared value does not mean every query is cheap

`STATIC` can reduce the number of mutations needed when updating a shared value **within one partition**. However:

- A query returning thousands of enrollments still transmits static columns repeatedly in **every selected result row** if the `SELECT` requests them.
- `STATIC` does not create an index to find partitions by course title or instructor.
- `WHERE course_title = ?` is not an efficient random-access query just because `course_title` is marked `STATIC`.
- An oversized or hot partition is not cured by marking a few columns static.
- When splitting partitions by buckets, static data is duplicated per bucket; updating a shared value can become expensive again.

Choose projected columns, page size, query bounds, and access paths suited to the API. If scanning hundreds of thousands of enrollments is needed, use paging state/paging capabilities of the driver or Spring Data instead of loading every row into a `List`. Cassandra does not offer arbitrary offset pagination like some SQL engines.

### What to monitor?

| Situation | Useful observation | Action |
| --- | --- | --- |
| Course rename is slow | `UPDATE` static latency, load on partition/replicas | Check hot partitions, consistency, timeouts, and concurrent writes |
| List API returns overly large payloads | Rows/page, response payload size, p95/p99 latency | Select only needed columns, paginate via CQL/driver |
| Course has too many students | Partition size, read latency, compaction | Evaluate bucketing or another partitioning table |
| Course title differs across screens | Data across tables/buckets, sync lag | Define source of truth, update projections, and reconcile |
| List is empty yet metadata still appears | Presence of static-only data | Separate static data from actual clustering rows |
| Newly updated title read back is stale | Consistency level, replica state, racing writes | Check read/write policies and update ordering |

Do not infer performance solely from the number of static fields. Partition scale, traffic distribution, mutation counts, and API usage determine most operational costs.

## 8. When to use it vs. when to split tables?

| Context | Option to consider | Explanation |
| --- | --- | --- |
| Many rows in the same partition share rarely changing info | `STATIC` in same table | Same scope as partition key, updated per partition |
| Frequent independent metadata reads | Separate metadata table, or `SELECT DISTINCT` if suitable | Avoids loading all clustering rows |
| A course is split into many partitions/buckets | Separate metadata table is usually clearer | Static in each bucket is a separate copy |
| Shared info changes constantly or has many concurrent writers | Consider canonical source table + cache/lookup | Avoids write conflicts and fan-out |
| Each student has their own status, score, or progress | Regular column | Value depends on each row's clustering key |
| Need to find all partitions by a shared attribute | Dedicated table/query/index design | `STATIC` creates no access path by column |
| Table has no clustering column | Regular columns in the partition's single row | `STATIC` is invalid in that schema |

A short design workflow:

1. Write the exact queries the API needs: inputs, ordering, result limits, and paging.
2. Identify the partition key and clustering columns.
3. Ask for each field: **must this value always be identical within a partition?**
4. If yes, compare `STATIC` against a separate metadata table considering independent reads, partition count, and change frequency.
5. Define who owns writing static data, retry handling, renaming, deletion, and expiration.
6. Verify entity mapping against the **existing CQL schema**, run queries with representative data, and measure performance.

## 9. Practice exercise

Suppose an application stores class `sessions` by `(tenant_id, course_id)`, with each row having clustering keys `session_start` and `session_id`. An API needs to display the schedule along with the current course title; a course may have thousands of sessions. The system also stores each student's progress in other tables.

Design and explain:

1. If `course_title` is identical across all sessions of a course, can `STATIC` be used? What components must the primary key minimally include?
2. Should `room_name` be static if each session can take place in a different room?
3. What CQL renames the course without needing `session_start` or `session_id`?
4. What CQL returns only `tenant_id`, `course_id`, and `course_title` once, without returning sessions?
5. If schedules are bucketed by month using `month_bucket` in the partition key, is the course title still shared across the whole course?
6. If all individual sessions are deleted, can static data remain? What must an API answering "does the course have any sessions?" check?
7. With Spring Data Cassandra, why can saving a session entity containing a stale course title be dangerous?

**Suggested solution:**

- The table can use `PRIMARY KEY ((tenant_id, course_id), session_start, session_id)`, with `course_title text STATIC` and regular `room_name text`.
- Rename the course with `UPDATE ... SET course_title = ? WHERE tenant_id = ? AND course_id = ?`.
- Read metadata with `SELECT DISTINCT tenant_id, course_id, course_title FROM ... WHERE tenant_id = ? AND course_id = ?`.
- If the partition key adds `month_bucket`, static data is scoped per month; renaming must update every bucket or read metadata from a separate table.
- Static data can exist without any remaining session rows; do not treat a static-only row as proof of scheduled sessions.
- With Spring Data, avoid accidentally writing static columns from multiple row entities; prefer a dedicated metadata update flow.

## 10. Key takeaways

**A static column is data shared by partition key, not across the whole table.** It fits when multiple clustering rows in the same partition need the exact same shared attribute. CQL allows updating static columns using only the partition key and reading shared columns with `SELECT DISTINCT`.

When using **Spring Data Cassandra**, mappings like `@Column(isStatic = true)` express the schema, while actual behavior remains in Cassandra. Repositories, `CassandraTemplate`, and the Java Driver do not turn static columns into indexes, do not automatically synchronize data across tables or buckets, and do not replace partition design decisions.

Before choosing `STATIC`, always verify three things: **does the value's scope truly match the partition key, who owns updating that value, and how will partitioning behave as data grows**.

### References

- [Apache Cassandra — Static columns](https://cassandra.apache.org/doc/stable/cassandra/reference/static.html).
- [Apache Cassandra — Data Definition / Static columns](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html).
- [Spring Data Cassandra — `@Column` annotation](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/Column.html).
