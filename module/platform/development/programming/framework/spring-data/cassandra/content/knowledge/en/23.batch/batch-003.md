# Single-Partition Changes and Multi-Partition Changes

In **Spring Data Cassandra**, a business operation may need to modify multiple rows or multiple tables. For example, when a student completes a lesson, the application must update course progress; when a student enrolls in a course, the system needs to write data to both the "enrollments by student" table and the "students by course" table.

In relational databases, developers usually think of a transaction that can commit or roll back all at once. However, in **Apache Cassandra**, the keyword **`BATCH`** has a different meaning and different limits. It is a mechanism for **grouping multiple CQL mutations**, which can support atomicity under specific conditions, **not automatically an ACID transaction with RDBMS-style isolation and rollback**.

The most important distinction is:

- **Changes within the same partition:** mutations targeting rows/columns within one logical partition can benefit from partition-scoped atomicity and isolation characteristics.
- **Changes across multiple partitions:** Cassandra must route mutations to multiple replica groups, and can use a **logged batch** to help ensure recorded mutations continue to be applied on failure, yet **readers can still observe partially updated state** while the batch is being processed.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, CQL, and the Java Driver. Beyond syntax, it explains query-driven table design, partition keys, consistency, retries, paging, and operational costs in a distributed data store.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **partition boundary** of a CQL operation from its `PRIMARY KEY`.
2. Distinguish a **single-partition batch** from a **multi-partition batch**, even when statements share the same `tenant_id`.
3. Explain the differences between **atomicity**, **isolation**, **durability**, and **consistency level** in Cassandra.
4. Distinguish `BEGIN BATCH`/`LOGGED`, `BEGIN UNLOGGED BATCH`, and `BEGIN COUNTER BATCH`.
5. Choose logged/unlogged based on correctness requirements, rather than using batch as a bulk import or default speedup tool.
6. Build batches with Java Driver 4.x using `PreparedStatement`, `BoundStatement`, and `BatchStatement`.
7. Understand why repository `saveAll(...)` is not automatically a Cassandra transaction/batch with specific guarantees.
8. Design retries, idempotency, and timeout handling for updating multiple denormalized tables.
9. Analyze the relationship between batches, LWT, write timestamps, and consistency.
10. Measure batch cost via tracing, warnings, latency, throughput, and integration tests on real Cassandra.

## 2. Foundation: The Partition Defines the Scope of Change

Cassandra distributes data based on the **partition key**. In a table with `PRIMARY KEY ((tenant_id, student_id), course_id)`, `tenant_id` and `student_id` together identify the logical partition; `course_id` is the **clustering column** identifying a row within that partition.

Suppose we have a learning progress table:

```sql
CREATE TABLE IF NOT EXISTS learning.progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    progress_status text,
    last_activity_at timestamp,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

The following rows belong to the **same partition**:

```text
Partition key: (tenant=T1, student=S1)

course_id = COURSE_A | completed_lessons = 8
course_id = COURSE_B | completed_lessons = 3
course_id = COURSE_C | completed_lessons = 0
```

Whereas the following row belongs to a **different partition**:

```text
Partition key: (tenant=T1, student=S2)

course_id = COURSE_A | completed_lessons = 12
```

Cassandra can normally route operations within the same partition to the same replica set. When a batch touches multiple distinct partitions, the coordinator must coordinate wider write paths, with different costs and data visibility characteristics.

### 2.1. A Partition Is Not a Table, Tenant, or Row

Three common misconceptions:

- **One table contains many partitions.** Two students in the same table are not in the same partition by default.
- **One partition can hold many rows.** Different courses for the same student in the example live in one partition.
- **Having the same `tenant_id` value does not mean the same partition.** If a composite partition key also includes `student_id` or `course_id`, changing those fields changes the partition.

Even **two different tables with identical partition key values** are still separate storage structures. Do not treat updating two tables just because both have `tenant_id=T1` as a single-partition transaction.

### 2.2. Check Partitions Before Choosing a Batch

When reviewing a set of mutations, build a table:

| Statement | Table | Bound Partition Key | Same Partition? |
| --- | --- | --- | --- |
| Update `COURSE_A` of S1 | `progress_by_student` | `(T1, S1)` | Yes, with the next row |
| Update `COURSE_B` of S1 | `progress_by_student` | `(T1, S1)` | Yes |
| Update `COURSE_A` of S2 | `progress_by_student` | `(T1, S2)` | **No** |
| Write `enrollments_by_student` of S1 | Different table | `(T1, S1)` | Do not assume same partition as progress table |

**If you cannot state the partition key of each statement, do not decide between logged or unlogged batch yet.**

## 3. Three Concepts Often Confused

| Concept | Question | How Far Does Cassandra Batch Go? |
| --- | --- | --- |
| **Atomicity** | Are mutations in the batch applied as a logical unit under failure? | Guarantees vary by **batch type and partition scope**; logged batches support atomic delivery |
| **Isolation** | Can concurrent readers observe a partially changed state? | **Not guaranteed across multiple partitions** for regular batches |
| **Durability** | How is an accepted mutation stored/recovered? | Depends on write path, commit log, batchlog, and replica policy |
| **Consistency level** | How many replicas must acknowledge per topology? | Depends on `ONE`/`LOCAL_QUORUM`/...; **not transaction isolation** |

A helpful phrasing:

> **A multi-partition logged batch supports atomicity in completing mutations, which does not mean every concurrent reader sees the entire batch as a single state transition.**

When an error occurs after the batchlog is durably recorded, Cassandra has a mechanism to **replay** unfinished mutations. This differs from immediate statement rollback under RDBMS transaction-level isolation.

### 3.1. What Does "ACK Received" Not Imply?

A successful batch command still does not mean:

- Every read endpoint on every replica will see the new data immediately.
- Queries across two tables will see a single shared atomic snapshot.
- No other concurrent writer can overwrite with a higher write timestamp.
- Everything can be automatically rolled back if an application business rule detects an error later.
- All denormalized application data outside this batch is already synchronized.

Those properties must be engineered via data modeling, consistency, business versions, LWT, or appropriate workflow mechanisms.

## 4. Batches Within a Single Partition

Suppose student S1 just finished a set of lessons and the application wants to update progress for **two courses** stored in the same partition `(T1,S1)`.

The CQL could be:

```sql
BEGIN UNLOGGED BATCH
    UPDATE learning.progress_by_student
    SET completed_lessons = ?
    WHERE tenant_id = ? AND student_id = ? AND course_id = ?;

    UPDATE learning.progress_by_student
    SET completed_lessons = ?
    WHERE tenant_id = ? AND student_id = ? AND course_id = ?;
APPLY BATCH;
```

Both statements must bind the **same** `tenant_id` and `student_id`, even though `course_id` differs.

Within a single partition, Cassandra provides atomicity/isolation guarantees for updating that partition. A single-partition batch does not need a distributed batchlog like a multi-partition logged batch; therefore **`UNLOGGED BATCH` can be suitable** when all mutations truly belong to the same logical partition.

### 4.1. Why Can UNLOGGED Make Sense Here?

- No need to add batchlog overhead to ensure atomic delivery across multiple partitions.
- Mutations all target a single logical partition.
- The application still sends only one batch request.
- The primary goal is **related changes within the same partition**, not packing thousands of independent writes to "speed things up".

**Do not conclude that every unlogged batch is atomic across multiple partitions.** Once the scope crosses multiple partitions, the guarantees change substantially.

### 4.2. Do Not Use a Batch for a Single UPDATE

A single statement:

```sql
UPDATE learning.progress_by_student
SET completed_lessons = ?
WHERE tenant_id = ? AND student_id = ? AND course_id = ?;
```

is already a keyed mutation. There is no need to wrap it in `BEGIN BATCH` just to look like a transaction. Batching adds complexity, request size, and potentially overhead.

### 4.3. Cassandra UPDATEs Are Usually Upserts

A Cassandra `UPDATE` by primary key can create a row that did not previously exist. For instance, updating `completed_lessons` for a `course_id` that was not present does not return a "row not found" error by default.

Batching **does not turn UPDATE into an existence check**. If the business rule requires "update only if the course is already enrolled", express that rule via data modeling and an appropriate conditional mechanism, possibly LWT within its constraints.

### 4.4. Two Different Rows in One Partition Are Not Two Partitions

Having different clustering keys for `COURSE_A` and `COURSE_B` does not turn them into separate partitions. That is why understanding `PRIMARY KEY ((...partition...), clustering...)` matters more than just counting modified rows.

## 5. Batches Across Multiple Partitions

Now consider two different students:

```sql
BEGIN BATCH
    UPDATE learning.progress_by_student
    SET progress_status = 'ACTIVE'
    WHERE tenant_id = ?
      AND student_id = ?
      AND course_id = ?;

    UPDATE learning.progress_by_student
    SET progress_status = 'ACTIVE'
    WHERE tenant_id = ?
      AND student_id = ?
      AND course_id = ?;
APPLY BATCH;
```

If the first set of parameters belongs to `(T1,S1)` and the second to `(T1,S2)`, the batch crosses **two partitions**.

`BEGIN BATCH` defaults to a **logged batch**, unless the syntax specifies `UNLOGGED` or `COUNTER`. For a multi-partition logged batch, Cassandra uses the **batchlog** to help guarantee that mutations are applied if a failure occurs during execution.

### 5.1. Logged Batch Is Not a Shared-Snapshot Transaction

Suppose a batch updates A and B:

```mermaid
sequenceDiagram
    participant Client as Spring application
    participant Coord as Cassandra coordinator
    participant Log as Batchlog
    participant PA as Partition A replicas
    participant PB as Partition B replicas
    participant Reader as Concurrent reader

    Client->>Coord: BEGIN BATCH (A, B)
    Coord->>Log: Store batch info (logged)
    Coord->>PA: Apply mutation A
    PA-->>Coord: Acknowledgement
    Reader->>PA: Read A
    PA-->>Reader: Sees new A
    Reader->>PB: Read B
    PB-->>Reader: May still see old B
    Coord->>PB: Apply mutation B
    PB-->>Coord: Acknowledgement
    Coord-->>Client: Response when conditions met
```

This diagram only illustrates **partial observability** while writes are in progress; exact coordination order, replica ACKs, and batchlog details may vary by version/execution path.

**Do not understand a logged batch as "both tables change at the exact same nanosecond for every reader".** The batchlog supports durability/atomic delivery; it does not create isolation across partitions.

### 5.2. What Happens If the Coordinator Fails?

One scenario:

1. Coordinator records the batch in the batchlog per Cassandra rules.
2. Mutation A is sent successfully.
3. Coordinator dies or loses network before completing mutation B.
4. The batchlog/replay mechanism can continue sending the remaining mutations.
5. During the delay, readers may observe new A while B is still old.

Once a logged batch request reaches durable logging, Cassandra has a mechanism to **eventually deliver the batch's mutations to their destinations**, assuming the cluster operates/recovers properly and there are no independent data errors. This differs from guaranteeing **every query sees all changes instantaneously**.

If the client gets a timeout, it **cannot tell for sure** which mutations were applied or whether the batchlog succeeded from the exception alone. Retry behavior must be designed around idempotency and actual state, not merely the caller's desire for all-or-none.

### 5.3. How Is Multi-Partition UNLOGGED Different?

Example:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO learning.progress_by_student
        (tenant_id, student_id, course_id, completed_lessons)
    VALUES (?, ?, ?, ?);

    INSERT INTO learning.progress_by_student
        (tenant_id, student_id, course_id, completed_lessons)
    VALUES (?, ?, ?, ?);
APPLY BATCH;
```

If the two `(tenant_id, student_id)` pairs differ, this is a **multi-partition unlogged batch**. It lacks the batchlog layer protecting atomic delivery like a logged batch; an error between mutations can leave a partially updated state **without the same batchlog replay mechanism**.

Cassandra may emit a warning when detecting an unlogged batch spanning multiple partitions (depending on version/configuration). **Do not trade away correctness for speed with UNLOGGED if the business requires every projection to be applied with logged batch guarantees.**

## 6. Logged, UNLOGGED, and COUNTER BATCH

| Type | Syntax | Key Characteristics | Common Pitfalls |
| --- | --- | --- | --- |
| **Logged** | `BEGIN BATCH ... APPLY BATCH` or `BEGIN LOGGED BATCH` | Uses batchlog when needed to support multi-partition atomic delivery | No cross-partition isolation; higher overhead |
| **Unlogged** | `BEGIN UNLOGGED BATCH ... APPLY BATCH` | Does not use batchlog to protect multiple partitions | Use only when semantics allow, especially same-partition |
| **Counter** | `BEGIN COUNTER BATCH ... APPLY BATCH` | Dedicated to mutations on counter columns | Do not mix counter and non-counter; retries are not idempotent |

### 6.1. Choosing Batch Type by Business Question

**If all mutations belong to one partition:** consider a small same-partition batch; a multi-partition logged batch is usually unnecessary.

**If mutations span multiple partitions and the application needs assurance they will all complete after failure:** a logged batch is the tool to consider, with the proper understanding that readers may still see partial state.

**If mutations span multiple partitions but are completely independent:** **separate prepared statements** executed with bounded concurrency are usually better than a large logged batch.

**If using counters:** follow COUNTER BATCH rules and be cautious with retries because incrementing a counter is not like setting a regular value.

### 6.2. Counter Batch Is Not an Exactly-Once Solution

Example table counting course views:

```sql
CREATE TABLE IF NOT EXISTS learning.course_view_counter (
    tenant_id uuid,
    course_id uuid,
    view_count counter,
    PRIMARY KEY (tenant_id, course_id)
);
```

Illustrative syntax:

```sql
BEGIN COUNTER BATCH
    UPDATE learning.course_view_counter
    SET view_count = view_count + 1
    WHERE tenant_id = ? AND course_id = ?;
APPLY BATCH;
```

A counter mutation is an increment, **not idempotent** in the sense of writing the same value. If a request times out and gets retried, the count can increment multiple times. A counter batch does not turn a "view" event into an exactly-once transaction.

Do not put a regular `INSERT` into a `COUNTER BATCH`. If the problem requires strict statistical accuracy or mandatory idempotency, consider event IDs, an event recording table/aggregation pipeline, and a reconciliation policy.

## 7. Real-World Scenario: Writing Two Denormalized Tables

In Cassandra, tables are commonly designed **around queries**. An enrollment may need to be queried by:

- Student → list of enrolled courses.
- Course → list of enrolled students.

We store two distinct **read models**.

### 7.1. Table by Student

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrollment_id uuid,
    course_id uuid,
    enrolled_at timestamp,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrollment_id)
);
```

Valid query:

```sql
SELECT enrollment_id, course_id, enrolled_at, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Partition key: `(tenant_id, student_id)`.

### 7.2. Table by Course

```sql
CREATE TABLE IF NOT EXISTS learning.students_by_course (
    tenant_id uuid,
    course_id uuid,
    enrollment_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, course_id), enrollment_id)
);
```

Valid query:

```sql
SELECT enrollment_id, student_id, enrolled_at, enrollment_status
FROM learning.students_by_course
WHERE tenant_id = ? AND course_id = ?;
```

Partition key: `(tenant_id, course_id)`.

Both tables share `tenant_id` and the same business `enrollment_id`, **yet they are two separate physical tables/partition paths**.

### 7.3. Writing Both in a Logged Batch

```sql
BEGIN BATCH
    INSERT INTO learning.enrollments_by_student
        (tenant_id, student_id, enrollment_id,
         course_id, enrolled_at, enrollment_status)
    VALUES (?, ?, ?, ?, ?, ?);

    INSERT INTO learning.students_by_course
        (tenant_id, course_id, enrollment_id,
         student_id, enrolled_at, enrollment_status)
    VALUES (?, ?, ?, ?, ?, ?);
APPLY BATCH;
```

These are **two mutations across two tables**. A logged batch can help complete both if an error occurs midway, but it does not turn Table A and Table B into a transaction with cross-partition isolation.

**Do not use batch to replace all projection synchronization mechanisms.** You still need to handle status transitions, deletes, retries, concurrent writes, backfills, and reconciliation.

### 7.4. Ensure Stable Business Keys

When an enrollment is created, generate `enrollment_id` **once** and use that same ID when writing to both tables. The same `enrolled_at` must also stay stable if it is part of the data contract.

If a retry generates a new `UUID.randomUUID()`, Cassandra treats it as a **different enrollment**, and a logged batch will not merge two events with different keys.

### 7.5. New Tables Help Reads, but Increase Write Cost

If another table `enrollments_by_status_month` is added for a status-based view, one event may need three or more mutations. Packing everything into a large logged batch does not automatically solve architectural scaling.

Evaluate:

- How many read models must be updated synchronously?
- What is the write amplification and disk/compaction cost?
- Which endpoints tolerate eventual consistency?
- Can durable events and independent updaters be used?
- Is there a reconciliation system checking the read tables?
- Is a batch growing into an oversized "distributed transaction"?

**As the number of tables/projections grows, an idempotent and reconcilable workflow often matters more than trying to cram every mutation into one batch.**

## 8. Reading Atomicity and Isolation Properly

### 8.1. Single-Partition Changes

Within one partition, Cassandra provides atomicity/isolation characteristics for mutations in that partition; a single-partition batch leverages this boundary.

Example updating two courses for the same student:

```text
Table: progress_by_student
Partition: (T1,S1)

UPDATE course=A, completed_lessons=5
UPDATE course=B, completed_lessons=7
```

Everything is in one partition; that is a suitable scope for considering a small batch.

However, do not infer that this creates a **serializable transaction** for all business rules under concurrent writers. Another request can concurrently write the same cell with a higher timestamp and win under LWW conflict resolution; if compare-and-set is needed, you may need LWT and business versioning.

### 8.2. Multi-Partition Changes

With a batch spanning `(T1,S1)` and `(T1,S2)`, two replica groups can complete mutations at different times. A reader querying A then B can observe a mixed state.

This difference persists even when using:

- Default logged `BEGIN BATCH`;
- `LOCAL_QUORUM` consistency level;
- A single HTTP request;
- A Java method with a transaction annotation;
- A service layer calling two repositories itself.

**Atomic delivery is not cluster-wide atomic visibility.**

### 8.3. Multiple Statements in a Batch Do Not Mean One Read Snapshot

A batch containing `INSERT` and `UPDATE` does not create a "commit point" that all other queries must observe as a single snapshot. If the product requires reading across two tables **always synchronously at the exact same instant**, re-examine the source of truth, partition scope, and Cassandra's ability to satisfy that requirement.

For example, right after a user enrolls in a course, a UI reading both `enrollments_by_student` and `students_by_course` simultaneously may need a **read-your-writes strategy**, waiting for projection updates or reading from the source of truth, rather than relying solely on a logged batch.

## 9. Writing a Single-Partition Batch with Java Driver 4.x

In Spring Boot, `CqlSession` is typically configured as a long-lived bean. A DAO can inject that session and prepare statements once.

### 9.1. Example: Two UPDATEs in the Same Partition

```java
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class StudentProgressBatchDao {

    private final CqlSession session;
    private final PreparedStatement updateProgress;

    public StudentProgressBatchDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);

        this.updateProgress = session.prepare("""
            UPDATE learning.progress_by_student
            SET completed_lessons = ?
            WHERE tenant_id = ? AND student_id = ? AND course_id = ?
            """);
    }

    public void updateTwoCourses(
            UUID tenantId,
            UUID studentId,
            UUID courseA, int lessonsA,
            UUID courseB, int lessonsB) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");
        Objects.requireNonNull(courseA, "courseA");
        Objects.requireNonNull(courseB, "courseB");

        if (lessonsA < 0 || lessonsB < 0) {
            throw new IllegalArgumentException(
                "completed lessons must not be negative");
        }

        BoundStatement first = updateProgress.bind(
            lessonsA, tenantId, studentId, courseA);

        BoundStatement second = updateProgress.bind(
            lessonsB, tenantId, studentId, courseB);

        BatchStatement batch = BatchStatement
            .builder(DefaultBatchType.UNLOGGED)
            .addStatement(first)
            .addStatement(second)
            .build();

        session.execute(batch);
    }
}
```

Key points:

1. Both `BoundStatement`s use the **same `tenantId` and `studentId`**.
2. `courseA` and `courseB` only vary the clustering key.
3. The batch belongs to one partition of the **same table**.
4. `DefaultBatchType.UNLOGGED` is chosen intentionally.
5. `PreparedStatement` is reused, avoiding concatenating input into CQL strings.
6. Never create a `CqlSession` per call.
7. Validation must occur **before** sending the batch, not after some mutations have already run.

**Business note:** in this example, "completed lessons cannot decrease" is not guaranteed by `lessonsA >= 0` validation. A concurrent writer could still write a lower value afterward. A batch only scopes the mutations; guaranteeing monotonic progress requires explicit concurrency/version rules.

### 9.2. What If the Caller Accidentally Passes Two Student IDs?

To build a single-partition batch, the API takes **one shared `studentId`**. That is a method signature design that reduces the risk of a batch unintentionally turning multi-partition.

If taking a list of objects where each object carries its own `studentId`, you must validate all partition keys or change the API; do not name a method `singlePartitionBatch(...)` and hope callers always pass valid data.

## 10. Writing a Logged Batch for Two Read Tables

The following write path uses two prepared statements and a **logged batch**.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class EnrollmentProjectionBatchDao {

    private final CqlSession session;
    private final PreparedStatement insertByStudent;
    private final PreparedStatement insertByCourse;

    public EnrollmentProjectionBatchDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);

        insertByStudent = session.prepare("""
            INSERT INTO learning.enrollments_by_student
                (tenant_id, student_id, enrollment_id,
                 course_id, enrolled_at, enrollment_status)
            VALUES (?, ?, ?, ?, ?, ?)
            """);

        insertByCourse = session.prepare("""
            INSERT INTO learning.students_by_course
                (tenant_id, course_id, enrollment_id,
                 student_id, enrolled_at, enrollment_status)
            VALUES (?, ?, ?, ?, ?, ?)
            """);
    }

    public void enroll(
            UUID tenantId,
            UUID studentId,
            UUID courseId,
            UUID enrollmentId,
            Instant enrolledAt) {

        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(studentId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(enrollmentId);
        Objects.requireNonNull(enrolledAt);

        BoundStatement first = insertByStudent.bind(
            tenantId, studentId, enrollmentId,
            courseId, enrolledAt, "ACTIVE");

        BoundStatement second = insertByCourse.bind(
            tenantId, courseId, enrollmentId,
            studentId, enrolledAt, "ACTIVE");

        BatchStatement batch = BatchStatement
            .builder(DefaultBatchType.LOGGED)
            .addStatement(first)
            .addStatement(second)
            .build();

        session.execute(batch);
    }
}
```

The two tables have different partition keys, so this is a **cross-partition/cross-table batch**. `LOGGED` is chosen because the example wants to help ensure both mutations are applied under failure conditions.

### 10.1. Things This Code Does Not Automatically Guarantee

- Does not verify that the student/course exists or that the caller has permission.
- Does not guarantee the two tables are read as a shared snapshot.
- Does not prevent all concurrent enrollment races; same key/column still follows write timestamps.
- Does not synchronize other projections outside the batch.
- Does not perform business rollback if a downstream step outside Cassandra fails.
- Does not automatically provide exactly-once if the caller generates a new `enrollmentId` after a timeout.

Service validation, authorization, stable ID generation, controlled retries, and anomaly monitoring are needed.

### 10.2. Do Not Let Callers Set an Arbitrarily High Timestamp

Java Driver has `setQueryTimestamp(...)` and Cassandra CQL has `USING TIMESTAMP`. When mutations in a batch have different write timestamps, conflicts with concurrent writers are still reconciled by timestamp.

Setting a timestamp far in the future to "force both tables in sync" can cause valid subsequent updates to lose to LWW. Timestamp policies must be designed system-wide, not used as a transaction lock.

## 11. Do Repository, CassandraTemplate, and CqlTemplate Auto-Batch?

Spring Data Cassandra has multiple abstractions:

| API | Purpose | What to Remember About Batches |
| --- | --- | --- |
| `CassandraRepository` | CRUD/entity query methods | **`saveAll` is not proof of a logged batch/transaction**; check implementation/version |
| `CassandraTemplate` / `CassandraOperations` | Entity mapping and query/update operations | Has batch/options APIs depending on version; check contract and mutation scope |
| `CqlTemplate` / `CqlOperations` | Direct CQL execution, callbacks | Can execute explicit CQL BATCH; Cassandra semantics still apply |
| `CqlSession` / Java Driver | Prepared/BoundStatement and BatchStatement | Explicit control over `LOGGED`, `UNLOGGED`, `COUNTER`, and options |

### 11.1. saveAll Does Not Mean Cross-Partition Transaction

Example:

```java
repository.saveAll(List.of(entityA, entityB));
```

Do not claim this call:

- Is always emitted as `BEGIN BATCH`;
- Is always a logged batch;
- Shares the same partition key;
- Can roll back if one part fails;
- Provides isolation across different tables.

`saveAll` is an API to save a collection of entities. Actual CQL behavior depends on Spring Data Cassandra version, repository implementation, and configuration. When you must choose **logged vs unlogged batch**, use the version-documented batch abstraction or Java Driver as shown above.

### 11.2. @Transactional Does Not Turn Cassandra Into an RDBMS

Do not write:

```java
// Anti-pattern in expectations; do not use as a multi-partition ACID guarantee.
@Transactional
public void writeTwoProjections() {
    studentRepository.save(studentProjection);
    courseRepository.save(courseProjection);
}
```

and assume the system gets transaction isolation/rollback across multiple partitions. Transaction support and semantics of Spring Data abstractions must be verified per store/driver; Cassandra does not provide general relational-database-style transactions.

If a business requirement demands multi-step commit with rollback across multiple entities/tables, redesign data boundaries or use workflows/outbox/sagas and reconciliation, rather than just adding an annotation.

### 11.3. Batch APIs Need Control Over Actual CQL

A DAO class using `CqlSession` directly makes clear:

- Number of mutations in the batch.
- Partition keys of each mutation.
- Logged/unlogged/counter batch type.
- Consistency and execution profile.
- Error/timeout behavior.

However, the tradeoff is managing statements and mappers yourself; Spring Data repositories remain useful for ordinary CRUD/entity reads. **You do not need to eliminate repositories to use batches properly.**

## 12. Consistency Level and the Batchlog

**Consistency level** (e.g., `LOCAL_ONE`, `LOCAL_QUORUM`) governs replica acknowledgment requirements per replication factor and datacenter. It is part of the read/write path, not **batch isolation**.

For example, with a logged batch spanning two partitions:

- `LOCAL_QUORUM` can require the local replica group to acknowledge according to each mutation/operation's rules.
- Partitions can still finish at different times.
- A reader issuing two consecutive queries is not guaranteed to see a shared atomic snapshot.
- If a request times out, the caller cannot know for sure which mutations applied from the response alone.
- The batchlog enables replay once the batch is recorded, but it is not a coordinator transaction log with RDBMS rollback/isolation.

### 12.1. What Does the Batchlog Exist For?

For multi-partition logged batches, the coordinator uses the **batchlog** to store information needed to replay unfinished writes. It helps guarantee atomicity under Cassandra semantics when node/process failures occur.

```mermaid
flowchart TD
    A["Client sends logged batch"] --> B["Coordinator records batchlog"]
    B --> C["Send mutation to partition A"]
    B --> D["Send mutation to partition B"]
    C --> E{"All mutations complete?"}
    D --> E
    E -->|Yes| F["Clean up batchlog entry per rules"]
    E -->|Not yet / error| G["Batchlog replays when eligible"]
    G --> H["Resend missing mutations"]
```

This diagram is **conceptual**, not describing the exact quorum/replication algorithm of the batchlog in every version. Key point: the batchlog helps recover mutations needing completion; it **does not lock all partitions from readers while the batch runs**.

### 12.2. Why Are Large Logged Batches Easily Slow?

A logged batch across many partitions can cause:

1. Writing additional batchlog records.
2. Coordinator distributing mutations to many partitions/replicas.
3. Bundling many requests into one large unit of work that is hard to load-balance.
4. Higher memory, CPU, network, and tracing costs.
5. Increased timeout risk and tail latency when any replica group is slow.
6. Replay/recovery pressure when batches fail to complete.

**Never infer that a logged batch of 2,000 mutations is always faster than 2,000 small statements with appropriate concurrency.** Cassandra does not use batches as a default high-speed bulk-loading tool.

## 13. Batch Size: Both Statement Count and Bytes Matter

A batch of 10 tiny statements differs dramatically from a batch of 10 statements where each contains a multi-megabyte payload. When evaluating cost, examine **partition count**, **statement count**, and **total data size**.

| Factor | Why Does It Matter? |
| --- | --- |
| Total mutations | Affects parsing, coordinator CPU, and retries |
| Target partition count | Determines fan-out across replica groups |
| Total bytes | Affects batchlog, network, memory, and I/O |
| CQL payload values | Large rows/cells make writes/reads/compaction expensive |
| Logged vs unlogged batch | Determines batchlog usage and associated guarantees |
| Consistency level | Affects how many replicas must respond |
| Concurrent batch count | Queuing and pressure on coordinators/replicas |
| Hot partitions | Can overload one replica set even with small batches |
| Write timestamp, TTL, tombstones | Affects conflict resolution and storage cleanup |

### 13.1. Cassandra Warns on Inappropriate Batches

Some Cassandra versions have configurations/warnings such as:

- `batch_size_warn_threshold`: warns on large batches.
- `batch_size_fail_threshold`: protective limit that can reject oversized batches.
- `unlogged_batch_across_partitions_warn_threshold`: warns on unlogged batches spanning multiple partitions.

Exact names, defaults, byte measurement, and partition classification can differ by Cassandra version/distribution. **Always inspect the actual cluster configuration** before setting dashboards and rules.

Raising `batch_size_fail_threshold` does not turn a huge batch into a good strategy; it may convert an easily spotted failure into harder-to-predict latency and memory pressure.

### 13.2. When Writes Are Independent, What Should You Use?

If you need to ingest 100,000 enrollments across many students/courses:

- Split into independent prepared statements by partition.
- Bound concurrent requests; monitor errors/latency/backpressure.
- Use an ingestion/bulk-loading mechanism suited to the system when needed.
- Keep event IDs/primary keys stable for idempotent retries.
- Do not build a giant `BEGIN BATCH` just to reduce Java method calls.
- Do not try to pack many partitions into an UNLOGGED BATCH thinking it is an optimization.

A batch should represent **one related unit of mutations** properly evaluated for data guarantees.

## 14. Retries, Timeouts, and Idempotency

### 14.1. Timeouts Produce Uncertain Outcomes

Suppose a two-table logged batch is called and the client receives `WriteTimeoutException`.

**Do not conclude:**

- "Both mutations definitely failed."
- "Both mutations definitely succeeded."
- "The batchlog was not written."
- "We can generate a new enrollment ID and retry without changing the outcome."

Some mutations may already be applied or the batchlog recorded for replay; retries must rely on contracts and idempotency.

### 14.2. Different Operation Types on Retry

| Operation | Basic Idempotency | What to Check |
| --- | --- | --- |
| `INSERT`/`UPDATE` setting the same values for the same key | Usually easier to make idempotent | Write timestamp, TTL, concurrent versions, side effects |
| `DELETE` same key | Usually repeatable for stable keys | Tombstone timestamp, TTL, concurrent writers |
| `counter = counter + 1` | **Not idempotent** | Retries can double-increment |
| Batch generating a new UUID on each retry | **Not business-idempotent** | Creates extra rows with different primary keys |
| Batch touching multiple denormalized tables | Must design per mutation | Projection sync, backfill, reconciliation |
| Conditional batch/LWT | Has distinct semantics | Conditions, Paxos, timeout outcomes |

**Idempotency** means repeating the same operation with the same event/key causes no unintended business changes. With Cassandra, distinguish value idempotency from differences caused by **timestamps/TTL** when resending mutations.

### 14.3. TTL on Retry

If `INSERT ... USING TTL 3600` is re-executed an hour later, the expiration time can shift according to the new write time and timestamp policy. Thus **writing the same values with the same primary key** is not always idempotent with respect to **expiration time**.

If TTL is part of the business contract, you may need to compute remaining TTL from a fixed expiration deadline or use an explicit event policy. Do not blindly auto-retry batches containing TTLs assuming data will still expire at the original time.

### 14.4. Concurrent Writers and Last-Write-Wins

Two writers can update the same cell while a batch is running. Cassandra uses write timestamps to reconcile; **a batch does not grant a global sequence** to business operations.

Example:

```text
Batch A: status = ACTIVE
Batch B: status = CANCELLED

If two writers do not coordinate version/condition:
  Winner depends on timestamp and conflict resolution rules,
  not necessarily whichever request arrived last.
```

When business logic needs compare-and-set or valid state transitions, consider **LWT/conditional statements** or intentional event ordering.

## 15. LWT and Conditional Batches: Different Scope from Logged Batches

**Lightweight Transaction (LWT)** is a conditional mechanism using Paxos for statements like `IF NOT EXISTS` or `IF status = 'ACTIVE'`. It can protect a state transition within the scope Cassandra supports, but it is not a switch to enable "cluster-wide ACID".

Example conditional update of an enrollment by full primary key:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = 'CANCELLED'
WHERE tenant_id = ?
  AND student_id = ?
  AND enrollment_id = ?
IF enrollment_status = 'ACTIVE';
```

When multiple conditional statements are needed in a batch, Cassandra enforces **partition-scope and syntax limits**; do not treat a conditional batch as an arbitrary two-partition compare-and-set tool. Check your version's CQL documentation and test on a real cluster before using.

### 15.1. Conditional Batch and Logged Batch Solve Two Different Questions

| Question | Tool to Consider |
| --- | --- |
| On failure, how can already-received mutations continue to be applied? | Logged batch, within Cassandra's guarantee scope |
| Can status transition ACTIVE → CANCELLED only if currently ACTIVE? | LWT/conditional update |
| Can two tables in two partitions appear simultaneously to every reader? | **Not by default** via logged batch |
| Can out-of-order concurrent business updates be prevented? | Business versioning, LWT, or event processing |
| Can a counter be incremented exactly once after a timeout? | Not with counter batch alone |

Do not mix `USING TIMESTAMP` arbitrarily with conditional writes: Cassandra has specific rules for LWT timestamps, and explicit timestamps are not used like regular writes in conditional statements.

### 15.2. Do Not Use LWT for Every Batch Out of Race Fear

LWT incurs replica coordination, throughput, and latency costs. Use it only when **concurrent conditions** are a genuine business requirement; do not compensate for a missing partition key design with LWT, and do not use it as a bulk write optimization.

## 16. Batches Do Not Replace Query-Driven Table Design

A logged batch writing to two tables does not fix a read path missing a partition key.

For example, `enrollments_by_student` is designed for:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

If the product needs a list by course, `students_by_course` provides that read path. **Batches only govern how read models are written**; they do not create indexes or let you arbitrarily query regular columns on the old table.

Likewise:

- `ALLOW FILTERING` can make read paths resource-intensive.
- Secondary indexes/SAI have version, selectivity, and workload limits.
- Paging state is tied to a CQL query and its parameters.
- Oversized partitions can still slow queries even when batch updates are valid.
- TTL/DELETE creates tombstones; batches do not make tombstones free.

Correctness in Spring Data Cassandra depends on **both the write path and the read model**.

## 17. Alternative Models When Changes Span Many Partitions

When a business operation crosses many partitions/tables or external systems outside Cassandra, a logged batch should not be the sole architectural option.

### 17.1. Source of Truth and Projection Updaters

One design approach:

```mermaid
flowchart LR
    A["Enrollment command"] --> B["Validate + generate stable enrollmentId"]
    B --> C["Source of truth / durable event"]
    C --> D["Updater enrollments_by_student"]
    C --> E["Updater students_by_course"]
    D --> F["Query by student"]
    E --> G["Query by course"]
    C --> H["Retry, lag monitoring, reconciliation"]
```

This model accepts **eventual consistency** across read tables while providing recovery and reconciliation mechanisms. It works well as the number of projections grows or when one mutation triggers emails, analytics, and systems outside Cassandra.

**Note:** writing a table and then sending an event **is not automatically atomic** between the database and message broker. When event durability is required, use an explicitly designed event/outbox/workflow mechanism; do not just "try sending message and log on error".

### 17.2. When Does a Logged Batch Still Make Sense?

A small logged batch consisting of a few related mutations needing atomic delivery per Cassandra's guarantee can fit when:

- The same request must write two read models.
- The mutation set is small and well-bounded.
- Cross-partition isolation is not required.
- Retry/idempotency and reconciliation are already designed.
- Benchmarks show acceptable latency and load.

### 17.3. When Should Logged Batches Be Avoided?

- Batches spanning hundreds/thousands of partitions.
- Each mutation is an independent task that does not need group atomic delivery.
- The goal is purely speeding up bulk ingestion.
- UI/business requires serializable reads across multiple tables.
- The workload already suffers from hotspots, timeouts, and batchlog pressure.
- The number of projection tables keeps changing and workflows need step-by-step tracking/compensation.

Alternatives include independent prepared statements, bounded async processing, event-driven projection updates, and reconciliation.

## 18. Observing and Controlling Batch Performance

A production system should measure:

| Metric | Meaning |
| --- | --- |
| p50/p95/p99 **batch write latency** | Tail latency impact of grouping multiple mutations |
| Number of statements per batch | Detects batches growing in scale |
| **Distinct partition count** | Detects fan-out even when statement count is low |
| Serialized batch bytes | Tracks payload/batchlog/memory cost |
| Server batch warnings/failures | Detects threshold breaches |
| WriteTimeout/Unavailable exceptions | Identifies cluster/consistency pressure |
| Coordinator CPU/network | Are distributed batches creating hotspots? |
| Pending batchlog replay / replay errors | Alerts on incomplete recovery per version metrics |
| Compaction/tombstone indicators | Impact of heavy mutations/updates/deletes |
| Projection lag/mismatch | Verifies correctness after cross-table writes |

Metric/JMX/Prometheus names and thresholds **depend on version** of Cassandra, driver, and exporter. Do not build dashboards referencing nonexistent metric names; verify the product and configuration first.

### 18.1. Query Tracing

In a test environment, you can enable tracing for a small batch, then turn it off immediately:

```sql
TRACING ON;

BEGIN BATCH
    INSERT INTO learning.progress_by_student
        (tenant_id, student_id, course_id, completed_lessons)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        33333333-3333-3333-3333-333333333333,
        4
    );

    INSERT INTO learning.progress_by_student
        (tenant_id, student_id, course_id, completed_lessons)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        44444444-4444-4444-4444-444444444444,
        2
    );
APPLY BATCH;

TRACING OFF;
```

These two rows belong to the **same partition**. In production, do not enable tracing across all requests when nodes are overloaded; tracing adds overhead.

### 18.2. Do Not Optimize by Raising Batch Thresholds

If `batch_size_warn_threshold` fires, the right questions are:

- Why does the batch touch so many partitions?
- Why does it have so many statements/bytes?
- Is atomic delivery of every mutation truly required?
- Can it be grouped by partition or split into independent requests?
- Is the data skewed / hitting hot partitions?
- Are processing time and retry states controlled?

Adjusting warning/failure thresholds should only happen after understanding actual load and cluster impact, not as a root-cause fix.

## 19. Testing Single- and Multi-Partition Batches

A unit test checking only mocked repositories cannot prove limits around batchlogs, replicas, or query consistency. You need **integration tests against real Cassandra** using Testcontainers or a test cluster.

### 19.1. Single-Partition Test Cases

1. Create keyspace `learning` and table `progress_by_student`.
2. Seed two rows with the same `(tenantId, studentId)` and two different `courseId` values.
3. Instantiate `StudentProgressBatchDao` with the test `CqlSession`.
4. Call `updateTwoCourses(...)` and verify both rows have expected values.
5. Call with `lessonsA < 0` and verify validation prevents sending the request.
6. Call with a different partition and verify the previous student is unaffected.
7. Check that queries do not accidentally overwrite the whole partition when only two rows are targeted.

### 19.2. Assertion Skeleton After Executing a Batch

Example integration test body assuming `session`, `dao`, and UUID fixtures already exist:

```java
dao.updateTwoCourses(
    tenantId, studentId,
    courseA, 8,
    courseB, 3
);

Row rowA = session.execute(
    SimpleStatement.newInstance(
        """
        SELECT completed_lessons
        FROM learning.progress_by_student
        WHERE tenant_id = ? AND student_id = ? AND course_id = ?
        """,
        tenantId, studentId, courseA
    )
).one();

Row rowB = session.execute(
    SimpleStatement.newInstance(
        """
        SELECT completed_lessons
        FROM learning.progress_by_student
        WHERE tenant_id = ? AND student_id = ? AND course_id = ?
        """,
        tenantId, studentId, courseB
    )
).one();

assertThat(rowA).isNotNull();
assertThat(rowB).isNotNull();
assertThat(rowA.getInt("completed_lessons")).isEqualTo(8);
assertThat(rowB.getInt("completed_lessons")).isEqualTo(3);
```

This test snippet requires imports for `Row`, `SimpleStatement`, `assertThat`, and fixture setup; it is not a complete source file.

### 19.3. Multi-Partition Logged Test Cases

1. Set up both `enrollments_by_student` and `students_by_course`.
2. Generate a stable `enrollmentId`.
3. Call `EnrollmentProjectionBatchDao.enroll(...)`.
4. Read by `(tenantId, studentId)` and `(tenantId, courseId)`, confirming matching enrollment ID/status.
5. Retry with the **same enrollment ID**; no duplicate row should appear from key regeneration.
6. Verify data for other tenants/courses is unaffected.
7. If a multi-node test cluster supports fault injection, run controlled coordinator failure/timeout tests and observe batchlog replay.
8. Verify error handling and reconciliation when the client has an uncertain outcome.
9. Do not conclude cross-partition isolation just because both tables eventually hold matching data.

### 19.4. Limitations of Single-Node Testcontainers

Single-node Cassandra Testcontainers helps verify CQL syntax, primary keys, bound statement mapping, and post-batch success results. However, a single node **cannot fully reproduce**:

- Replication factor > 1, replica outages, or network partitions.
- Coordinator failure and batchlog replay across multiple nodes.
- Concurrent readers observing partial visibility across multiple partitions.
- Tail latency in clusters with millions of partitions.
- Datacenter-level consistency policies.

Guarantees around recovery, SLA, and topology must be tested in an appropriate environment. Never attempt network faults/fault injection on production just to watch the batchlog work.

## 20. Real-World Batch Selection Scenarios

### Scenario A: Updating Two Courses for the Same Student

Two rows in the same `progress_by_student` partition `(T1,S1)`.

**Suitable approach:** small same-partition batch, possibly `UNLOGGED` if semantics match; or evaluate if a simpler single mutation models it better.

### Scenario B: Updating Two Different Students

Two rows in `(T1,S1)` and `(T1,S2)`, with no business need for shared atomic delivery.

**Suitable approach:** separate prepared statements with bounded concurrency. Do not use a logged batch just because there are two lines of code.

### Scenario C: Enrollment Writing Two Read Models

Writing `enrollments_by_student` and `students_by_course` in the same business event.

**Approach to consider:** a **small** logged batch if Cassandra atomic delivery is required, while designing for eventual visibility, idempotency, and reconciliation. For complex/multi-system pipelines, consider durable events and projection updaters.

### Scenario D: Importing 100,000 Enrollments Across Many Partitions

The goal is throughput and the data does not require whole-file atomicity.

**Suitable approach:** bulk/async ingestion with backpressure and small partition-aware batching only if genuinely needed. Avoid one giant logged batch.

### Scenario E: Preventing Duplicate Enrollments

Requirement: "create only if it does not exist" for a key.

**Approach to consider:** `INSERT ... IF NOT EXISTS` / appropriate LWT, paired with a stable business key. A plain `INSERT` in a logged batch does not automatically perform a uniqueness check.

### Scenario F: Incrementing a view_count Counter

A view event increments a counter once; timeouts may trigger retries.

**Approach to consider:** counter semantics and event-layer idempotency policy. `COUNTER BATCH` does not guarantee exactly-once on retry.

## 21. Common Pitfalls

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Batch called once yet two tables read differently briefly | No cross-partition isolation | Design read path/eventual visibility and reconciliation |
| Multi-partition `UNLOGGED BATCH` logs warnings | Batch crosses single-partition boundary | Revisit batch type or split statements |
| Large logged batch spikes p99 | Batchlog, coordinator fan-out, and I/O | Reduce batch size, group by partition, benchmark |
| Batch fails yet some rows were written | Error/timeout mid-mutations; client unsure of outcome | Do not assume rollback; check idempotency/retry |
| `repository.saveAll(...)` expected to be atomic | Misunderstood abstraction | Use verified batch API or driver directly |
| `@Transactional` fails to roll back two tables | Cassandra lacks general RDBMS transactions | Workflow/outbox/reconciliation |
| Retried data gets duplicated | Generating new enrollmentId/clustering key each retry | Generate stable ID before initial send |
| Counter increments twice | Retrying a non-idempotent increment | Design event ID/dedicated aggregation |
| Changing consistency still shows partial visibility | Consistency does not create cross-partition isolation | Re-examine read contract |
| UPDATE succeeds yet value didn't change | Higher LWW timestamp from another writer | Check `WRITETIME`, conflicts/versioning |
| Multi-partition conditional batch rejected | LWT has partition limits | Redesign conditional scope |
| Batch warning disappears after raising threshold | Only masking the symptom | Measure coordinator, batchlog, latency and fix root cause |
| Multi-table writes with same tenant called one partition | Confusing logical tenant with physical partition | Check each statement's table and partition keys |
| Batch with TTL gets extended lifetime on retry | Improper TTL/write timestamp policy | Use expiration deadline and controlled retries |
| Single-node test passes, production times out | Did not simulate real replication/fan-out | Run multi-node benchmarks and dedicated fault-injection tests |

### Quick Debugging Workflow

1. List **every statement** in the batch.
2. Identify **table + partition key** of each statement using actual bound values (redact PII in logs).
3. Check the **batch type** and the rationale for choosing it.
4. Read CQL/driver errors and server warnings for the active version.
5. Measure **batch byte size, distinct partitions, p95/p99, timeouts, and coordinator CPU**.
6. If partial results appear, distinguish **temporary partial visibility** from **unreplayed/unreconciled failure**.
7. Inspect timestamps/LWT/retries along with event IDs.
8. Try fewer partitions or independent statements.
9. Add regression tests to the integration suite before release.

## 22. Practice Exercise

Given two tables:

```sql
CREATE TABLE learning.orders_by_customer (
    tenant_id uuid,
    customer_id uuid,
    order_id uuid,
    total_amount decimal,
    order_status text,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);

CREATE TABLE learning.orders_by_status (
    tenant_id uuid,
    order_status text,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_status), order_id)
);
```

A service handles orders for tenant T1.

**Business requirements:**

- **R1:** Update two orders of customer C1 in `orders_by_customer`.
- **R2:** Update one order of C1 and one order of C2 in `orders_by_customer`.
- **R3:** Create a new order in both `orders_by_customer` and `orders_by_status`.
- **R4:** Change `order_status` from PENDING to PAID in the table where status is part of the partition key.
- **R5:** Import tens of thousands of historical orders.
- **R6:** Count how many times an order was viewed using a counter.
- **R7:** Allow transitioning PENDING → PAID only if the status is currently PENDING.

Answer the following:

1. What is the partition key of each table?
2. Do the two rows in R1 belong to the same partition? Which values must match when bound?
3. Why is R2 not a single-partition batch despite sharing the same tenant?
4. In R3, can we claim both tables share a physical partition because `tenant_id=T1`?
5. When might a small logged batch make sense for R3?
6. Does a logged batch in R3 guarantee a reader querying both tables always sees the same status at every moment?
7. In R4, why might updating `order_status` require deleting the old key and writing the new key?
8. If R4 fails between the two mutations, what recovery mechanism does the system need?
9. Why does `BEGIN UNLOGGED BATCH` for R2 lack the same recovery guarantee as a logged batch?
10. Why should R5 not be a single logged batch containing 50,000 statements?
11. What bug can retry after timeout cause if a new `order_id` is generated each time?
12. Is the counter in R6 idempotent on retry?
13. Which mechanism should R7 consider instead of a plain write?
14. Does `@Transactional` automatically create a multi-partition ACID transaction on Cassandra?
15. Does `LOCAL_QUORUM` guarantee a consistent snapshot read across two tables?
16. What context does `batch_size_warn_threshold` measure? Why shouldn't you simply raise the threshold?
17. If a logged batch hits a coordinator failure midway, what role does the batchlog play?
18. Can a unit test with Mockito verify multi-node batchlog behavior?
19. When should you choose a workflow/event-driven projection instead of a logged batch?
20. Which metrics should be benchmarked when deciding between logged and unlogged batches?

**Hints:** R1 lives in `(T1,C1)` of one table; R2 touches `(T1,C1)` and `(T1,C2)`. R3 touches two different tables. A logged batch supports atomic delivery but has no multi-partition isolation. R4 changes the partition key in `orders_by_status`, requiring moving from the PENDING partition to the PAID partition. R5 needs load-bounded ingestion; R6 needs counter/idempotency policies; R7 can use LWT within Cassandra's supported scope.

## 23. Batch Design Checklist in Spring Data Cassandra

- [ ] Accurately identified **table + partition key** of every mutation.
- [ ] Distinguished **same partition**, **different partitions**, and **different tables**.
- [ ] Used batches only when mutations have a clear business relationship.
- [ ] Did not assume a batch is an ACID transaction with rollback/isolation.
- [ ] For single-partition batches, evaluated whether `UNLOGGED` is appropriate.
- [ ] For multi-partition logged batches, understood **batchlog/replay** and partial visibility.
- [ ] Did not use multi-partition unlogged batches when atomic delivery between mutations is needed.
- [ ] Did not use large batches to replace bulk ingestion.
- [ ] Enforced limits on statement count, partition count, and payload bytes per batch.
- [ ] Checked server warning/failure thresholds for the active version.
- [ ] Used bound prepared statements; never concatenated user input into CQL.
- [ ] Kept `enrollmentId`/business IDs stable across retries.
- [ ] Treated timeouts as **uncertain outcomes**, never inferring rollback.
- [ ] Did not treat counter mutations as idempotent.
- [ ] Accounted for TTL/write timestamps/DELETEs in retries and conflicts.
- [ ] Used conditional statements/LWT only within supported scope.
- [ ] Did not rely on `repository.saveAll(...)`/`@Transactional` as proof of multi-partition transactions.
- [ ] Separated source of truth, projection updates, and reconciliation responsibilities.
- [ ] Wrote integration tests on real Cassandra for syntax and data.
- [ ] Ran multi-node tests when verifying failure/replay/consistency behavior.
- [ ] Measured p95/p99, coordinator load, batchlog, timeouts, and projection mismatches.

## 24. Key Takeaways

**Partition boundaries define what a batch means.** For mutations within the same partition, Cassandra provides partition-scoped atomicity/isolation and can use small batches without distributed logging. Across multiple partitions or tables, the coordinator must distribute writes to different destinations.

**A multi-partition logged batch helps complete mutations via batchlog/replay, but does not create cross-partition isolation or ACID rollback.** A reader can still observe partial updates while the batch is in flight. Multi-partition `UNLOGGED` lacks the same atomic delivery guarantee; `COUNTER BATCH` is dedicated to counters and does not make increments exactly-once.

**Do not use BATCH as a default speedup tool.** Design tables around queries, keep batches small, use prepared statements, measure coordinator/replica load, protect retries with stable keys, and build reconciliation for denormalized data. Choosing Spring Data Cassandra APIs or the Java Driver is a Java-layer decision; the underlying distributed rules remain unchanged.

### References

- [Apache Cassandra — BATCH statement](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html#batch)
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/)
- [Apache Cassandra — Lightweight Transactions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html#lightweight-transactions)
- [Apache Cassandra Java Driver 4 — Batch Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/batch/)
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)