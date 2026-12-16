# Snapshots, Transactions, and Cross-Dataset Consistency

A dashboard displays a course's title, enrolled student count, completed student count, and remaining capacity. Data may reside in three separate datasets:

```text
courses                  enrollments                 course_totals
+------------+           +----------------+           +----------------+
| id         |           | course_id      |           | course_id      |
| title      |           | learner_id     |           | enrolled_count |
| capacity   |           | completed_units|           | finished_count |
| unit_count |           +----------------+           +----------------+
+------------+
```

If the dashboard reads `courses` at 10:00:00, reads `enrollments` at 10:00:01, and reads `course_totals` at 10:00:02, an enrollment transaction committing in between can leave the three results **belonging to different logical states**. Each individual query succeeds, yet the combined report contradicts itself.

The problem becomes even harder to spot when datasets live in different systems: PostgreSQL is the source of truth, Redis holds a cache, an analytics store holds an asynchronous projection, and another service maintains aggregates. A database transaction **does not automatically span every system**.

This lesson belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Following **Data Oriented Programming (DOP)** thinking, we will define data contracts, cross-dataset invariants, mutation ownership, and desired consistency levels before optimizing layouts, locality, ECS, batching, or SIMD. The focus is clearly distinguishing **consistent read snapshots**, **atomic update transactions**, and **projections with acceptable lag**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **snapshots**, **transactions**, **commits**, **MVCC**, **isolation**, and **projections** in a multi-dataset model.
2. Recognize **fractured reads**: when each dataset is read from a different version.
3. State cross-table or cross-collection invariants, such as `enrolled_count` equaling actual enrollment count.
4. Design an **immutable aggregate snapshot** published via **a single reference** instead of publishing multiple maps/arrays separately.
5. Write Java 17 using `AtomicReference<Snapshot>` and **compare-and-set (CAS)** to keep read data consistent within a single process.
6. Distinguish read consistency from write atomicity; understand why transactions must cover the entire affected write set.
7. Compare `READ COMMITTED`, snapshot-style `REPEATABLE READ`, and `SERIALIZABLE`, along with **write skew**.
8. Identify limitations of **dual writes** across databases, queues, caches, and external services.
9. Use a **transactional outbox**, event IDs, versions, and idempotency to maintain asynchronous projections without claiming cross-system atomic commits.
10. Design queries, tests, and benchmarks tied to committed consistency, latency, and cost guarantees.

## 2. Running Story: Three Datasets of a Course

The system must manage:

**`courses`:** describes courses, capacity, and unit count.

**`enrollments`:** one row per `(courseId, learnerId)` pair, recording completed units.

**`course_totals`:** projection/summary for fast queries, holding enrolled count and finished count.

Key invariants:

```text
For every courseId:
  course exists

  enrolled_count
      = count of enrollments for that course

  finished_count
      = count of enrollments where
        completed_units == course.unit_count

  0 <= finished_count <= enrolled_count <= capacity

For every enrollment:
  corresponding course exists
  0 <= completed_units <= course.unit_count
```

An enrollment action may need to update **two datasets**:

```text
INSERT enrollments(courseId, learnerId, 0)
UPDATE course_totals.enrolled_count += 1
```

Inserting the enrollment without updating totals breaks the invariant. Updating totals when the insert fails also corrupts numbers.

### 2.1. Not Every Dataset Is a Source of Truth

There are two valid designs, which must never be mixed without explicit definition:

**Option A — Same database transaction:**

```text
courses, enrollments, course_totals
        same transaction boundary
```

`course_totals` is summary data maintained **synchronously** within the transaction.

**Option B — Asynchronous projection:**

```text
courses + enrollments: source of truth
          |
          v
 outbox/CDC events
          |
          v
 course_totals: read projection
```

In Option B, `course_totals` may temporarily lag behind by a few events. You cannot claim `enrolled_count == COUNT(enrollments)` at **every observation instant** if the projection updates asynchronously. Instead, define a **freshness contract**.

## 3. Four Distinct Questions About Consistency

**1. Is an update atomic?** If enrolling a learner requires inserting an enrollment and incrementing totals, do both changes commit or roll back together?

**2. Does a query read from the same logical point in time?** Are all datasets retrieved from a version-compatible snapshot?

**3. Has a projection caught up to the source?** Up to which event or checkpoint has the cache/read model applied?

**4. Is data durable and recoverable?** Does an in-RAM change survive crashes and restarts?

These are distinct properties:

| Property | What does it protect? | What does it NOT protect on its own? |
| --- | --- | --- |
| Atomic write | Prevents half-committing a unit of change | Readers outside the transaction don't automatically share one version |
| Consistent read snapshot | Reads belong to a defined view of data | Doesn't prevent all anomalies under concurrent writers |
| Referential/invariant constraints | State permitted under business contracts | Doesn't grant cross-service transactions |
| Durable commit | Committed data survives failures per storage guarantees | Doesn't mean external projections caught up |
| Eventual consistency | Replicas/projections converge under conditions | Doesn't make every current read the latest |
| Idempotency | Retrying the same logical operation avoids duplicate effects | Doesn't order distinct operations automatically |

**The word "consistent" must come with an observable definition.** Saying "the system is consistent" alone is insufficient to write tests.

## 4. Fractured Reads: A Snapshot Stitched from Multiple Points in Time

Consider valid states:

```text
Snapshot S0:
  courses[10].capacity = 2
  enrollments of course 10 = []
  course_totals[10] = (enrolled=0, finished=0)

Snapshot S1:
  courses[10].capacity = 2
  enrollments of course 10 = [(learner=101, done=0)]
  course_totals[10] = (enrolled=1, finished=0)
```

A reader observes:

```text
T0: enrollments from S0 -> 0 rows
T1: enrollment transaction commits S1
T2: course_totals from S1 -> enrolled=1
```

Combined report:

```text
enrollmentCountFromRows = 0
enrollmentCountFromTotals = 1
```

The two values belong to **different snapshots**. There is not necessarily a write bug; the bug lies in **how the reads were combined**.

### 4.1. Fractured Reads Are Not Dirty Reads

**Dirty read:** reading uncommitted data from another transaction when isolation allows it.

**Fractured read:** parts of a report come from **different committed versions** or from projections at different checkpoints.

In some DBs, individual statements under `READ COMMITTED` read only committed data, yet **two consecutive statements can still observe two different snapshots**. Thus "no dirty reads" is not enough for consistent multi-statement reports.

### 4.2. Why Do Tests Often Miss This?

A unit test populating all three maps and querying once has no interleaved writes. Production has:

- Concurrent writers and readers.
- Queries spanning multiple services.
- Projection lag and cache TTLs.
- Long batches or multi-step queries.
- Pagination over data changing between pages.

To catch these bugs, **inject updates strictly between reads** or run concurrency tests with explicit interleaving boundaries.

## 5. A Snapshot Is a Value, Not Just a Wall-Clock Timestamp

In a single-node system, a snapshot can be modeled as:

```text
Snapshot {
    version
    courses
    enrollments
    totals
}
```

All three datasets must correspond to the **exact same logical version**.

A reader should do:

```java
Snapshot snapshot = store.currentSnapshot();
Course course = snapshot.courses().get(courseId);
Totals totals = snapshot.totals().get(courseId);
```

rather than:

```java
Course course =
        store.currentSnapshot().courses().get(courseId);

// A writer might commit right here.

Totals totals =
        store.currentSnapshot().totals().get(courseId);
```

In the second pattern, each `currentSnapshot()` call can return a different version.

### 5.1. One Snapshot Reference for the Whole Aggregate

Model:

```text
                  AtomicReference
                        |
                        v
             Snapshot(version=42)
                 /     |      \
                /      |       \
           courses enrollments totals
```

The writer constructs a **complete Snapshot 43** and swaps **one reference**:

```text
AtomicReference: S42 -> S43
```

Readers holding S42 keep reading S42; new readers receive S43. There is no instant where a reader sees `courses` from S43 alongside `totals` from S42 **as long as it acquires one snapshot handle** and all nested data is genuinely immutable.

### 5.2. Never Update Three References Separately

A risky pattern:

```java
coursesRef.set(newCourses);
enrollmentsRef.set(newEnrollments);
totalsRef.set(newTotals);
```

Even though each `AtomicReference` updates atomically on its own, a reader can observe:

```text
courses       -> version 43
enrollments   -> version 43
totals        -> version 42
```

**Per-field atomicity does not equal whole-aggregate atomicity.**

## 6. Deep Immutability and Snapshot Ownership

A `Map` whose membership cannot change through its reference can still hold **mutable values**:

```java
Map<Long, int[]> counts;
```

If the snapshot only uses `Map.copyOf(counts)`, a caller can still execute:

```java
snapshot.counts().get(courseId)[0]++;
```

`Map.copyOf` makes a **shallow structural copy**; it does not clone nested `int[]` arrays.

For a semantically sound snapshot, ensure:

- Keys and values are immutable, such as `record`s holding only primitives or validated Strings.
- No references remain to mutable collections still modified by callers.
- If using `byte[]`, `double[]`, or buffers, clone or transfer ownership cleanly.
- Version and datasets publish under one handle.
- Updates never mutate an older snapshot's data.

### 6.1. Shallow vs. Deep Snapshots

```text
Snapshot A:
  map copy yet value = mutable array
      -> not truly immutable

Snapshot B:
  map copy and value = immutable record
      -> stays stable if no mutable aliases exist

Snapshot C:
  SoA arrays with explicit owner, unmodified after publish
      -> stays stable under an ownership protocol
```

**Immutability is a contract over the whole object graph**, not a label on the outer container.

### 6.2. A Version Number Does Not Turn Mutable State into a Snapshot

Writing:

```java
long version = 43;
List<Enrollment> rows = sharedMutableList;
```

does not create a snapshot if writers mutate the list after readers read the version. Version numbers help only when each version identifies **one immutable, safely readable state**.

## 7. A Transaction Is a Boundary of Change

A transaction coordinates multiple storage operations so they commit or roll back under the DBMS contract.

Example in a relational database:

```text
BEGIN
  INSERT enrollments
  UPDATE course_totals
COMMIT
```

If the insert fails due to a duplicate key, the transaction must roll back all changes in the business unit. If updating totals fails, the enrollment must not remain committed as if the transaction succeeded.

### 7.1. What Does ACID Commonly Mean?

- **Atomicity:** transactions commit or roll back as a single unit.
- **Consistency:** invariants/constraints hold when transactions and schemas are designed properly.
- **Isolation:** governs how concurrent transactions affect what another transaction observes.
- **Durability:** committed state persists per storage engine and configuration guarantees.

ACID **does not mean the database magically knows every business invariant**. If application code forgets to update totals and no constraint/trigger/design enforces it, the database happily commits a state the business considers broken.

### 7.2. One Transaction vs. Transactions in Two Places

A standard PostgreSQL transaction can span updates across multiple tables **within the same suitable database**. It does not automatically span:

```text
PostgreSQL + Redis + HTTP call + Kafka
```

Executing sequential API calls successfully does not produce a distributed atomic commit.

## 8. MVCC: Databases Maintain Multiple Views of Records

**Multi-Version Concurrency Control (MVCC)** lets a database retain and serve multiple record versions to satisfy reads and writes per isolation contracts.

Conceptual model:

```text
Row course_totals[10]
  committed version V40 -> enrolled=0
  committed version V41 -> enrolled=1
  committed version V42 -> enrolled=2
```

A reader at snapshot V41 can observe `enrolled=1` even after another writer committed V42.

**V40/V41/V42 here are illustrative labels**, not a public version-number API exposed by every database. Real MVCC uses transaction IDs, timestamps, or internal metadata, and retention/visibility rules depend on the DBMS.

### 8.1. Multi-Statement Snapshots

In DBs/isolation levels supporting transaction-level snapshots, a reader can execute:

```text
BEGIN
  SELECT courses
  SELECT enrollments
  SELECT course_totals
COMMIT
```

against **the same committed snapshot** across queries, instead of picking a fresh snapshot per statement.

Keep in mind isolation semantics **differ across PostgreSQL, MySQL/InnoDB, SQL Server, and other systems**. Never infer exact behavior solely from an isolation level's name without checking your DB and version documentation.

### 8.2. One SQL Statement Is Often Simpler Than Multiple Queries

When a report can be expressed as a single statement:

```sql
SELECT ...
FROM courses c
LEFT JOIN enrollments e ON ...
WHERE c.course_id = ...
GROUP BY ...
```

the database applies **single-statement** snapshot semantics cleanly, unlike three independent SELECTs run at separate times.

This does not guarantee top performance—a huge join consumes resources and needs indexes—but it removes read boundaries that mix versions.

## 9. Isolation Levels: Read the Contract, Do Not Guess by Name

The table below focuses on **PostgreSQL** to avoid over-generalizing across engines:

| Isolation in PostgreSQL | Data view | Notes |
| --- | --- | --- |
| `READ COMMITTED` | Each statement sees a snapshot as of statement start | Two SELECTs in one transaction can see different committed data |
| `REPEATABLE READ` | Transaction uses a stable snapshot of other committed changes | Prevents many read anomalies; still susceptible to write skew |
| `SERIALIZABLE` | Guarantees results equivalent to a serial schedule | May abort transactions with serialization failures requiring full retry |

This table is a sketch; locks, DDL, predicates, and updates have specific detailed rules. **PostgreSQL `REPEATABLE READ` must not be equated identically with every other DBMS's `REPEATABLE READ` implementation.**

### 9.1. `READ COMMITTED` and Fractured Reports

Under PostgreSQL `READ COMMITTED`:

```text
SELECT #1 starts -> sees S10
Writer commits S11
SELECT #2 starts -> sees S11
```

Both results are committed. Only the combined report fractured across two snapshots.

For multi-statement reports at one logical instant, use an appropriate isolation level, or rewrite as one query or an explicitly published aggregate snapshot.

### 9.2. `REPEATABLE READ` Does Not Prevent Every Concurrent Decision Anomaly

A transaction-level snapshot keeps reads internally consistent, yet two concurrent writers can make decisions on the same stale snapshot and write to **disjoint rows**. When business invariants are checked only via reads, **write skew** can occur.

### 9.3. `SERIALIZABLE` Requires Retry Logic

When the database detects it cannot preserve a serializable outcome, a transaction aborts and must **retry the entire unit of work**.

Never retry by merely re-running the final UPDATE. A proper retry must:

- Re-read fresh data in a new transaction.
- Recompute the decision from the new snapshot.
- Avoid repeating external side effects outside the transaction.
- Use command idempotency.
- Enforce bounded retries/backoff and handle persistent conflicts.

## 10. Write Skew: Stable Snapshots Can Still Break Invariants

An on-call schedule has two doctors A and B, with invariant:

```text
At least one doctor must always be on call.
```

Initially both A and B are on call. Two concurrent transactions run:

```text
T1: SELECT COUNT(on_call=true) -> 2
T2: SELECT COUNT(on_call=true) -> 2

T1: UPDATE doctor A SET on_call=false
T2: UPDATE doctor B SET on_call=false

T1: COMMIT
T2: COMMIT
```

Because they write to **two different rows**, snapshot isolation can allow both to commit depending on DB/isolation. Result: nobody is on call.

This is not a fractured read inside a transaction; each transaction had a **completely stable** snapshot. The flaw is **competing decisions over a multi-row invariant**.

### 10.1. Remedies

- Use `SERIALIZABLE` with proper retries on conflict.
- Lock a **shared representative row** for the aggregate/invariant.
- Redesign schemas/constraints so the database enforces the invariant directly.
- Route updates for the related group through a single owner.
- Use one transaction locking all relevant rows in a consistent lock order.

A plain `SELECT COUNT(*)` never automatically locks future changes across matching rows.

### 10.2. Locks Do Not Replace Business Validation

If two transactions lock the same row yet fail to re-check invariants after acquiring the lock, bugs still occur. Both **serialization of competing decisions** and **explicit post-lock checks** are required.

## 11. SQL Illustration: Enrollment and Totals in One Transaction

Simplified PostgreSQL schema:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    capacity INTEGER NOT NULL
        CHECK (capacity >= 0),
    unit_count INTEGER NOT NULL
        CHECK (unit_count > 0)
);

CREATE TABLE enrollments (
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    learner_id BIGINT NOT NULL,
    completed_units INTEGER NOT NULL DEFAULT 0
        CHECK (completed_units >= 0),
    PRIMARY KEY (course_id, learner_id)
);

CREATE TABLE course_totals (
    course_id BIGINT PRIMARY KEY
        REFERENCES courses(course_id),
    enrolled_count INTEGER NOT NULL DEFAULT 0
        CHECK (enrolled_count >= 0),
    finished_count INTEGER NOT NULL DEFAULT 0
        CHECK (finished_count >= 0),
    CHECK (finished_count <= enrolled_count)
);
```

These constraints **do not automatically enforce**:

```text
enrolled_count = COUNT(enrollments)
```

because that is a **cross-table** constraint. It must be maintained via an authoritative write path, triggers/protocols, or a different architecture.

### 11.1. An Enrollment Transaction

SQL/application pseudocode for one course:

```sql
BEGIN;

-- Lock the course row if capacity can change;
-- every code path affecting capacity must obey
-- the same locking protocol.
SELECT capacity
FROM courses
WHERE course_id = :course_id
FOR UPDATE;

-- Lock the summary row to serialize
-- admission decisions.
SELECT enrolled_count
FROM course_totals
WHERE course_id = :course_id
FOR UPDATE;

-- Application:
-- 1. If course/totals missing: error and ROLLBACK.
-- 2. If enrolled_count >= capacity: reject.
-- 3. If enrollment already exists: handle idempotency per contract.
-- 4. Proceed only when allowed.

INSERT INTO enrollments(
    course_id, learner_id, completed_units
)
VALUES (:course_id, :learner_id, 0);

UPDATE course_totals
SET enrolled_count = enrolled_count + 1
WHERE course_id = :course_id;

COMMIT;
```

This is a **transaction flow pattern**, not a standalone copy-paste SQL script skipping application checks. Production code needs full error handling, unique-violation checks, rollbacks, retries, and authorization.

### 11.2. Why Lock and Preserve Lock Order?

If two learners apply for the last seat, neither may independently read `enrolled=capacity-1` and both commit.

`FOR UPDATE` on an authoritative row funnels competing decisions through **one lock boundary**. Every code path touching capacity and counters must follow **the exact same lock ordering** to avoid deadlocks or bypassing invariants.

Databases detect deadlocks and abort a transaction; callers still need proper error handling and retries.

### 11.3. Unique Constraints Are Only Part of Idempotency

`PRIMARY KEY (course_id, learner_id)` blocks duplicate enrollment rows at the table level. Yet if an API accepts retries with a `requestId`, you must also define:

- Same `requestId` and same payload: return the already-applied status?
- Same `requestId` with different payload: conflict?
- Can a learner re-enroll after cancelling?
- Are external side effects (emails/notifications) protected from duplicate sends?

**Never assume a unique key alone provides full exactly-once business behavior.**

## 12. Consistent Report Reads in PostgreSQL

If multiple SELECTs must run:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ
READ ONLY;

SELECT *
FROM courses
WHERE course_id = :course_id;

SELECT COUNT(*)
FROM enrollments
WHERE course_id = :course_id;

SELECT *
FROM course_totals
WHERE course_id = :course_id;

COMMIT;
```

In PostgreSQL, a `REPEATABLE READ` transaction provides a stable transaction snapshot for those reads. All three queries reconcile against one logical view, **provided `course_totals` is maintained synchronously inside the same database transaction**.

If `course_totals` lives in Redis updated asynchronously after commit, a PostgreSQL transaction **cannot pull Redis into the same snapshot**. That requires versions/checkpoints and a separate eventual consistency contract.

### 12.1. One Query Instead of Trusting Stored Totals

When business logic needs live enrollment counts directly within the SQL snapshot:

```sql
SELECT
    c.course_id,
    c.title,
    c.capacity,
    COUNT(e.learner_id) AS enrolled_count,
    COUNT(e.learner_id) FILTER (
        WHERE e.completed_units = c.unit_count
    ) AS finished_count
FROM courses c
LEFT JOIN enrollments e
    ON e.course_id = c.course_id
WHERE c.course_id = :course_id
GROUP BY
    c.course_id,
    c.title,
    c.capacity,
    c.unit_count;
```

This example uses PostgreSQL's `FILTER` syntax. It removes reliance on `course_totals`, though on huge tables you must evaluate indexes and aggregation costs.

### 12.2. "Read-Only" Does Not Mean "Free"

Long-held snapshot transactions can force MVCC to retain many old row versions and impede vacuuming/cleanup. Long analytical queries need timeouts, resource limits, and appropriate placement.

## 13. Java 17: One Snapshot Spanning Three Datasets

We will build a store **inside one JVM process** using:

```text
courses:       Map<CourseId, Course>
enrollments:   Map<EnrollmentKey, Enrollment>
courseTotals:  Map<CourseId, Totals>
```

On each update:

1. Read the current `Snapshot`.
2. Validate preconditions against that snapshot.
3. Build new copies of the modified maps.
4. Construct a new `Snapshot` that **self-validates all invariants**.
5. Publish **one new snapshot reference** via CAS.
6. If CAS fails, read the newer snapshot and recompute.

Readers acquire **one snapshot handle** and query all three datasets from it.

### 13.1. Important Design Limitations

This demonstrates **atomic in-memory publication**, not a database transaction:

- Not durable across process crashes.
- No disk writes, WAL, replication, or cross-service transactions.
- Copying maps costs `O(N)` per update.
- Validating invariants across all maps on every update also costs `O(N)`.
- CAS may retry under contention.
- Not suitable as-is for millions of updates/sec or massive datasets.

**Pedagogical value:** clarifies why one aggregate snapshot must be published, why nested values must stay immutable, and why CAS retry loops must stay free of external side effects.

## 14. Complete Java 17 Program

Save as **`ConsistentSnapshotDemo.java`**, compiled and run with JDK 17+. No external libraries required.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

public final class ConsistentSnapshotDemo {
    private ConsistentSnapshotDemo() {}

    public record Course(
            long id, String title, int capacity, int units
    ) {
        public Course {
            if (id <= 0 || title == null || title.isBlank()
                    || capacity < 0 || units <= 0) {
                throw new IllegalArgumentException(
                        "Invalid Course"
                );
            }
        }
    }

    public record EnrollmentKey(
            long courseId, long learnerId
    ) {
        public EnrollmentKey {
            if (courseId <= 0 || learnerId <= 0) {
                throw new IllegalArgumentException(
                        "Invalid enrollment key"
                );
            }
        }
    }

    public record Enrollment(int completedUnits) {
        public Enrollment {
            if (completedUnits < 0) {
                throw new IllegalArgumentException(
                        "Negative completedUnits"
                );
            }
        }
    }

    public record Totals(int enrolled, int finished) {
        public Totals {
            if (enrolled < 0 || finished < 0
                    || finished > enrolled) {
                throw new IllegalArgumentException(
                        "Invalid Totals"
                );
            }
        }
    }

    public record Snapshot(
            long version,
            Map<Long, Course> courses,
            Map<EnrollmentKey, Enrollment> enrollments,
            Map<Long, Totals> totals
    ) {
        public Snapshot {
            if (version < 0) {
                throw new IllegalArgumentException(
                        "Negative version"
                );
            }

            courses = Map.copyOf(
                    Objects.requireNonNull(courses)
            );
            enrollments = Map.copyOf(
                    Objects.requireNonNull(enrollments)
            );
            totals = Map.copyOf(
                    Objects.requireNonNull(totals)
            );

            validateAll(courses, enrollments, totals);
        }
    }

    public record Report(
            long version,
            long courseId,
            String title,
            int enrolled,
            int finished,
            int availableSlots
    ) {}

    // Verify invariants across all three datasets.
    private static void validateAll(
            Map<Long, Course> courses,
            Map<EnrollmentKey, Enrollment> enrollments,
            Map<Long, Totals> totals
    ) {
        if (!courses.keySet().equals(totals.keySet())) {
            throw new IllegalArgumentException(
                    "Each Course must have exactly one Totals"
            );
        }

        Map<Long, Integer> actualEnrolled = new HashMap<>();
        Map<Long, Integer> actualFinished = new HashMap<>();

        for (Map.Entry<EnrollmentKey, Enrollment> entry
                : enrollments.entrySet()) {
            EnrollmentKey key = entry.getKey();
            Enrollment enrollment = entry.getValue();
            Course course = courses.get(key.courseId());

            if (course == null
                    || enrollment.completedUnits()
                            > course.units()) {
                throw new IllegalArgumentException(
                        "Enrollment incompatible with Course"
                );
            }

            actualEnrolled.put(
                    key.courseId(),
                    Math.addExact(
                            actualEnrolled.getOrDefault(
                                    key.courseId(), 0
                            ),
                            1
                    )
            );

            if (enrollment.completedUnits()
                    == course.units()) {
                actualFinished.put(
                        key.courseId(),
                        Math.addExact(
                                actualFinished.getOrDefault(
                                        key.courseId(), 0
                                ),
                                1
                        )
                );
            }
        }

        for (Course course : courses.values()) {
            Totals counted = totals.get(course.id());

            int enrolled = actualEnrolled.getOrDefault(
                    course.id(), 0
            );
            int finished = actualFinished.getOrDefault(
                    course.id(), 0
            );

            if (counted.enrolled() != enrolled
                    || counted.finished() != finished
                    || enrolled > course.capacity()) {
                throw new IllegalArgumentException(
                        "Invariant violated for course "
                                + course.id()
                );
            }
        }
    }

    public static Report report(
            Snapshot snapshot, long courseId
    ) {
        Course course = snapshot.courses().get(courseId);
        if (course == null) {
            throw new IllegalArgumentException(
                    "Missing course " + courseId
            );
        }

        Totals totals = snapshot.totals().get(courseId);

        return new Report(
                snapshot.version(),
                courseId,
                course.title(),
                totals.enrolled(),
                totals.finished(),
                course.capacity() - totals.enrolled()
        );
    }

    public static final class CourseStore {
        private final AtomicReference<Snapshot> current =
                new AtomicReference<>(
                        new Snapshot(
                                0L,
                                Map.of(),
                                Map.of(),
                                Map.of()
                        )
                );

        public Snapshot snapshot() {
            return current.get();
        }

        public long register(Course course) {
            Objects.requireNonNull(course);

            for (;;) {
                Snapshot old = current.get();

                if (old.courses().containsKey(course.id())) {
                    throw new IllegalStateException(
                            "Course already exists"
                    );
                }

                Map<Long, Course> newCourses =
                        new HashMap<>(old.courses());
                newCourses.put(course.id(), course);

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());
                newTotals.put(
                        course.id(), new Totals(0, 0)
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        newCourses,
                        old.enrollments(),
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
                // State changed: re-read and re-validate.
            }
        }

        public long enroll(
                long courseId, long learnerId
        ) {
            EnrollmentKey key = new EnrollmentKey(
                    courseId, learnerId
            );

            for (;;) {
                Snapshot old = current.get();

                Course course =
                        old.courses().get(courseId);
                if (course == null) {
                    throw new IllegalStateException(
                            "Course does not exist"
                    );
                }

                if (old.enrollments().containsKey(key)) {
                    throw new IllegalStateException(
                            "Enrollment already exists"
                    );
                }

                Totals counted = old.totals().get(courseId);
                if (counted.enrolled() >= course.capacity()) {
                    throw new IllegalStateException(
                            "Course is full"
                    );
                }

                Map<EnrollmentKey, Enrollment> newRows =
                        new HashMap<>(old.enrollments());
                newRows.put(key, new Enrollment(0));

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());

                newTotals.put(
                        courseId,
                        new Totals(
                                Math.addExact(
                                        counted.enrolled(), 1
                                ),
                                counted.finished()
                        )
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        old.courses(),
                        newRows,
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
            }
        }

        public long advance(
                long courseId,
                long learnerId,
                int completedUnits
        ) {
            EnrollmentKey key = new EnrollmentKey(
                    courseId, learnerId
            );

            for (;;) {
                Snapshot old = current.get();

                Course course = old.courses().get(courseId);
                Enrollment before =
                        old.enrollments().get(key);

                if (course == null || before == null) {
                    throw new IllegalStateException(
                            "Enrollment does not exist"
                    );
                }

                if (completedUnits < before.completedUnits()
                        || completedUnits > course.units()) {
                    throw new IllegalArgumentException(
                            "Progress out of range or regressed"
                    );
                }

                if (completedUnits == before.completedUnits()) {
                    return old.version();
                }

                boolean finishedBefore =
                        before.completedUnits() == course.units();
                boolean finishedAfter =
                        completedUnits == course.units();

                Totals counted = old.totals().get(courseId);
                int newFinished = counted.finished();

                if (!finishedBefore && finishedAfter) {
                    newFinished = Math.addExact(
                            newFinished, 1
                    );
                }

                Map<EnrollmentKey, Enrollment> newRows =
                        new HashMap<>(old.enrollments());
                newRows.put(
                        key, new Enrollment(completedUnits)
                );

                Map<Long, Totals> newTotals =
                        new HashMap<>(old.totals());
                newTotals.put(
                        courseId,
                        new Totals(
                                counted.enrolled(),
                                newFinished
                        )
                );

                Snapshot next = new Snapshot(
                        Math.addExact(old.version(), 1L),
                        old.courses(),
                        newRows,
                        newTotals
                );

                if (current.compareAndSet(old, next)) {
                    return next.version();
                }
            }
        }

        public Report currentReport(long courseId) {
            // Crucial: read ONLY ONE snapshot.
            Snapshot one = snapshot();
            return report(one, courseId);
        }
    }

    public static void main(String[] args)
            throws Exception {
        CourseStore store = new CourseStore();

        store.register(
                new Course(10L, "DOP", 2, 3)
        );

        Snapshot before = store.snapshot();
        Report beforeReport = report(before, 10L);

        store.enroll(10L, 101L);
        store.advance(10L, 101L, 3);
        store.enroll(10L, 102L);

        Snapshot after = store.snapshot();
        Report afterReport = report(after, 10L);

        // Old snapshot still represents the old state.
        if (beforeReport.enrolled() != 0
                || report(before, 10L).enrolled() != 0
                || afterReport.enrolled() != 2
                || afterReport.finished() != 1
                || afterReport.availableSlots() != 0
                || before.version() >= after.version()) {
            throw new AssertionError(
                    "Inconsistent snapshot"
            );
        }

        boolean fullWasRejected = false;
        try {
            store.enroll(10L, 103L);
        } catch (IllegalStateException expected) {
            fullWasRejected = true;
        }

        if (!fullWasRejected) {
            throw new AssertionError(
                    "Exceeded capacity without rejection"
            );
        }

        // Another course with multiple concurrent writers.
        store.register(
                new Course(20L, "Concurrency", 24, 5)
        );

        ExecutorService pool =
                Executors.newFixedThreadPool(4);

        try {
            List<Future<?>> writes = new ArrayList<>();

            for (long learner = 1; learner <= 24; learner++) {
                final long learnerId = learner;
                writes.add(pool.submit(
                        () -> store.enroll(20L, learnerId)
                ));
            }

            for (Future<?> future : writes) {
                // get() surfaces task exceptions;
                // never treat submit as a committed write.
                future.get();
            }
        } finally {
            pool.shutdownNow();
        }

        Snapshot finalSnapshot = store.snapshot();
        Report finalReport = report(
                finalSnapshot, 20L
        );

        if (finalReport.enrolled() != 24
                || finalReport.availableSlots() != 0
                || finalReport.finished() != 0) {
            throw new AssertionError(
                    "Concurrent CAS lost updates"
            );
        }

        // Snapshot constructor checked all three
        // datasets on every publication.
        System.out.println(
                "Old report: " + beforeReport
        );
        System.out.println(
                "New report: " + afterReport
        );
        System.out.println(
                "Concurrent report: " + finalReport
        );
        System.out.println(
                "Consistent snapshots: passed"
        );
    }
}
```

### 14.1. Running the Program

```bash
javac ConsistentSnapshotDemo.java
java ConsistentSnapshotDemo
```

The program prints three versioned `Report`s and ends with:

```text
Consistent snapshots: passed
```

The versions in the example increment every time a snapshot is published. Note: this is **`CourseStore`'s internal counter**, not a global version ID for PostgreSQL, Redis, or another service.

### 14.2. What the Code Guarantees Within the Example's Scope

- Every `Snapshot` checks relationships among `courses`, `enrollments`, and `totals` before being accepted.
- `Map.copyOf` and immutable value records keep old snapshots readable.
- `AtomicReference.compareAndSet(old,next)` swaps **a single aggregate**.
- `enroll` and `advance` cannot partially write into a published snapshot.
- Multiple concurrent writers enrolling distinct learners never lose updates if CAS succeeds or retries properly.
- Readers using **one snapshot** never stitch three maps of mismatched versions.

### 14.3. What the Code Does **Not** Guarantee

- No **durable transactions** or commit logs on disk.
- No distributed transactions across separate JVM instances.
- No authentication/authorization.
- No request idempotency handling if callers miss a commit response.
- No cross-service invariants outside this process.
- No garbage-collection pressure benchmarks; each update copies maps and validates the entire dataset.
- No linearizability claim for larger multi-operation system flows outside this in-memory API.

**Never replace database transactions with this in-memory example if data must survive crashes.**

## 15. CAS: "Retry" Does Not Mean "Run Side Effects Multiple Times"

Pattern:

```java
for (;;) {
    Snapshot old = current.get();
    Snapshot next = buildNewSnapshot(old);

    if (current.compareAndSet(old, next)) {
        return next.version();
    }
}
```

If another worker publishes first, `compareAndSet` returns `false`. Recompute from the **new snapshot**; never force the stale `next` into the reference.

### 15.1. Do Not Send Emails Inside a CAS Loop

**Wrong:**

```java
for (;;) {
    Snapshot old = current.get();

    sendWelcomeEmail(); // May fire multiple times!

    Snapshot next = buildNewSnapshot(old);
    if (current.compareAndSet(old, next)) {
        break;
    }
}
```

A failed CAS sends the email even though the snapshot did not commit. Retrying sends another email. Reading an immutable snapshot **does not make external side effects atomic**.

**Right approach:** transactional outbox or queued side effects with event IDs dispatched post-commit.

### 15.2. CAS Under Contention

If many writers update one large aggregate snapshot:

- Many `HashMap`/snapshot allocations get discarded on failed CAS attempts.
- Full-dataset validation burns extra CPU.
- One hot key creates contention.
- Allocation/GC rates rise.
- There is no bound on how many retries a writer might take.

Consider single-writer queues, key-based partitioning, database transactions, persistent data structures, or batching instead of copying the whole aggregate on every command.

## 16. Calling `AtomicReference.get()` Multiple Times Can Still Fail

`AtomicReference.get()` provides necessary memory visibility semantics per read, yet if a reader calls it three times:

```java
var course = ref.get().courses().get(courseId);
var rows = ref.get().enrollments();
var totals = ref.get().totals().get(courseId);
```

a writer can publish between calls. Each reference read is valid individually; **the combined report still mixes snapshots**.

Fix:

```java
Snapshot s = ref.get();

var course = s.courses().get(courseId);
var rows = s.enrollments();
var totals = s.totals().get(courseId);
```

One handle, one version, one read boundary.

### 16.1. Why Not Just Compare Version Before and After?

An optimistic-read sketch:

```text
read versionBefore
read datasets
read versionAfter
if equal -> accept
else retry
```

can work when **versioning and memory visibility are engineered properly**. However, if writers mutate data structures while readers scan, comparing versions alone does not eliminate data races or guarantee readers avoid observing torn state.

With immutable snapshot objects and one `AtomicReference`, **holding a single handle** is simpler and easier to prove sound.

## 17. Optimistic Concurrency Control and Business Versions

In a database, a record may carry a `version`:

```text
courseId=10
version=7
capacity=30
```

The client reads version 7, proposes an update, and executes:

```sql
UPDATE courses
SET capacity = :new_capacity,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
```

If 0 rows update, the record changed or disappeared. The caller must re-fetch state and decide whether to retry or report conflict.

### 17.1. One Row Version Does Not Protect Every Invariant

If an "available seats" decision depends on both `enrollments` and `courses`, checking `courses.version` alone may **not suffice**, unless every operation affecting capacity or enrollments also bumps that version or acquires a shared lock by contract.

**Versions must guard the exact scope of data that the decision depends on.**

### 17.2. ABA and Versions

In concurrent structures, state can flip A → B → A. Comparing **value** A alone may miss that an update happened in between.

In the Java example, CAS compares **reference identity** of the new snapshot; each commit creates a new snapshot instance. Monotonic versions help detect changes, yet still require overflow guards and defined restart/reset semantics in long-lived or distributed systems.

Never use a tiny wrapping version counter and claim it distinguishes all history.

## 18. Snapshots and Read Models: Different Sources of Truth

Suppose:

```text
PostgreSQL: courses + enrollments
       |
       v
Events/outbox
       |
       v
Analytics store: course_totals
```

Querying PostgreSQL and the analytics store at the same time may show:

```text
PostgreSQL: already at event #110
Analytics:  applied only up to event #108
```

This is **projection lag**. If an API promises results accurate up to request time, it must read the source/transaction directly, or **wait for the projection** to reach the needed checkpoint within SLA.

If the API accepts eventual consistency, surface freshness/version metadata and never rely on lagging figures for hard invariants (like admitting beyond capacity).

### 18.1. CQRS and Read Models

**Command Query Responsibility Segregation (CQRS)** separates the authoritative write path from optimized read paths. A read model can be:

- Summary tables.
- Redis caches.
- Search indexes.
- SoA analytical columns.
- Warehouses/materialized views.

Faster reads do not make it the source of truth. Always document rebuilds, checkpoints, and drift detection.

### 18.2. Displayed Data Can Be a Valid Yet Older Snapshot

If a report shows:

```text
asOfEventSequence=108
enrolled=80
```

it can be **an internally consistent snapshot at checkpoint 108**, even though the source has committed up to 110.

Distinguish:

- **Consistent but stale:** one older logical state.
- **Fresh but fractured:** each dataset is slightly newer, yet not from one state.
- **Fresh and consistent:** one latest state per defined contract.

A product may prefer consistent-but-stale over self-contradictory reports.

## 19. Dual Writes: Two Write Targets Without Shared Atomicity

Anti-pattern:

```java
database.insertEnrollment(command);
cache.incrementEnrollmentCount(courseId);
```

Failure scenarios:

| Scenario | Outcome |
| --- | --- |
| DB commits, cache update succeeds | Temporarily consistent |
| DB commits, process crashes before cache | Cache lags |
| Cache updates first, DB fails | Cache holds uncommitted data |
| Cache updates yet response times out | Retry may double-increment |
| DB rolls back after message already sent | Consumer sees an event for a nonexistent change |

You cannot patch this fully with `try/catch` when two systems **do not share a commit protocol**.

### 19.1. Flipping Dual-Write Order Does Not Fix Atomicity

Changing:

```text
DB first -> cache second
```

to:

```text
cache first -> DB second
```

only swaps which failure mode occurs. Crashing between steps still leaves partial state.

### 19.2. Cache Invalidation Has Races Too

A writer can commit new DB state and delete the cache key, right before an in-flight reader holding an old DB snapshot repopulates the cache with stale data.

Use versioned cache keys, versioned check-and-set, short TTLs, or suitable invalidation/rebuild protocols; **deleting keys post-commit** is not a universal fix for every race.

## 20. Transactional Outbox: Commit State and Events in the Same Database

A common pattern:

```text
                 SAME DB TRANSACTION
                +----------------------+
Command ------> | update enrollments   |
                | update course_totals |
                | insert outbox event  |
                +----------------------+
                          |
                          v
                        COMMIT
                          |
                          v
                   Outbox relay
                          |
                          v
                        Queue
                          |
                          v
                    Projection
```

If the transaction rolls back, **no outbox event is committed**. If it commits, the outbox row persists in the database for a relay to publish after restarts.

### 20.1. Illustrative Outbox Schema

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Inside the same transaction writing the enrollment, insert an outbox row with a stable event ID.

### 20.2. Outbox Does Not Automatically Provide Exactly-Once Delivery

The relay can:

```text
1. Publish event to queue.
2. Crash before marking published_at.
3. Restart.
4. Publish the exact same event again.
```

Consumers can receive duplicates. Use **idempotent consumers**, receipt tables/unique event IDs, or engines with appropriate transaction/dedup semantics.

Some brokers offer idempotent/transactional producers, yet **cannot form a single atomic transaction with arbitrary business databases**.

### 20.3. Ordering and Versions

If events for aggregate 10 carry versions:

```text
v5 -> EnrollmentAdded
v6 -> ProgressAdvanced
```

consumers must obey the contract. If v6 arrives before v5, apply buffering/gap policies, rebuilds, or valid commutative updates.

An outbox guarantees **the event was recorded inside the transaction**, not automatically that **consumers see every event in business order**.

## 21. CDC: Capturing Changes from the Storage Log

**Change Data Capture (CDC)** is a family of techniques extracting changes from databases or transaction logs for downstream consumers.

Benefits can include:

- Avoiding a second external call outside the database transaction.
- Tracking committed state at the source.
- Feeding projections, search indexes, and analytics.

Still check:

- What checkpoint is the capture connector currently at?
- How are multi-table changes from one transaction emitted/received?
- Can events duplicate or reorder across broker partitions?
- How are initial snapshots combined with the log tail?
- How do DB schema changes affect consumers?
- How do connector failures retry or reset checkpoints?

**CDC does not automatically provide consistent snapshots across all downstream datasets**; it is a change-transport mechanism requiring checkpoint and replay contracts.

## 22. Checkpoints/Offsets: Freshness Needs Units

A projection may advertise:

```text
projectionVersion = 85
```

Yet what does version 85 mean?

- The 85th transaction of one aggregate?
- Offset 85 in one partition?
- Sequence 85 across the whole event log?
- A snapshot applied up to timestamp 10:02?
- A checkpoint vector across partitions?

If datasets use **different sequence sources**, you cannot simply compare:

```text
coursesVersion == enrollmentsVersion
```

and assume the same snapshot, unless versions are issued by **one coordinator with a shared contract**.

### 22.1. Single Partition

When a projection consumes from **a single ordered log**:

```text
checkpoint = 120
```

means **every event up through 120 has been applied** only if the system genuinely tracks contiguous progress—not merely "saw event 120."

If event 119 is still missing while a worker processed 120, reporting checkpoint 120 misleads clients expecting a completed prefix.

### 22.2. Multiple Partitions

Example:

```text
courseProjection checkpoint:
  partition 0 -> offset 500
  partition 1 -> offset 920
  partition 2 -> offset 311
```

This is a **vector checkpoint**, not a single global scalar.

A query combining multiple projections must know which partition keys carry its data and which causal/version conditions must complete. Never compare offsets across two partitions as if they share one universal clock.

### 22.3. Event Time Is Not Commit Order

`eventTime` is when business activity occurred; `commitTime` is when storage committed it; `processedAt` is when the projection handled it. Clocks suffer skew and do not automatically provide a total order.

For "as of" business-time reports, use windows/watermarks, late-event corrections, and explicit rules for historical revisions.

## 23. Reading Two Projections at the Same Checkpoint

Suppose:

```text
Source event log:
  ... E100, E101, E102, E103

Projection A (courses) has applied through E103
Projection B (totals) has applied through E101
```

A report joining A and B must pick:

**Accept lag:** display A and B with separate freshness markers without claiming one shared snapshot.

**Read at a common mark:** if both projections support **historical queries**, query both A and B at checkpoint E101.

**Wait for projection B:** wait for B to reach E103 within a deadline, then read at that supported mark.

**Read source of truth:** fall back to direct source transactions/queries when immediate consistency is required.

### 23.1. "Caught Up to the Mark" Is Insufficient If Data Keeps Changing

If A retains only its **latest value**, by the time B reaches E103, A may have moved to E105. Reading A then alongside B at E103 still mixes two versions.

To read **the exact same milestone**, you need:

- Versioned as-of snapshots/history, or
- A coordinated pause/barrier/cut, or
- One aggregate read model built and published atomically as a unit.

**Checkpoint lag and time-travel queries are two distinct capabilities.**

## 24. There Is No Free Global Snapshot Clock

A system with:

```text
Service A -> PostgreSQL A
Service B -> PostgreSQL B
Service C -> Analytics store
```

Timestamp `2026-01-01T10:00:00Z` does not prove three snapshots are compatible. Physical clocks drift; commits span network transactions and replication; earlier messages can arrive later.

To build a distributed **consistent cut**, define causal tracking, snapshot coordination, vector clocks/offsets, or proper transaction protocols. Some distributed databases provide global snapshot timestamps under specific contracts, yet **never assume every DB/service has one**.

### 24.1. What Is a Consistent Cut Intuitively?

If a distributed snapshot includes **the effect of a message**, it cannot omit the prerequisite cause that produced that message and still claim a causally consistent state.

Example:

```text
A writes EnrollmentCreated
A emits event E
B receives E and increments total
```

A snapshot showing `B.total` incremented by E while completely lacking the corresponding enrollment in A is inconsistent with causal history.

You cannot simply read "latest row" from two systems and stamp `asOf=now()`.

## 25. Cross-Database Transactions: Options and Limits

When an operation genuinely needs coordination across multiple resource managers, options include:

**Single transactional store:** simplify hard invariants by keeping related data in the same database or transactional partition.

**Distributed transactions/2PC:** participants coordinate prepare/commit where infrastructure supports it. Trade-offs include latency, blocking/failure handling, operations, and compatibility.

**Sagas:** break work into local transactions with compensating actions on failure. Accept intermediate states and build idempotency.

**Eventual projections:** commit source first, update read models later under a freshness contract. Fits when business decisions do not depend on lagging projections.

### 25.1. Never Equate a Saga with an Atomic Transaction

Consider granting access and charging payment:

```text
A. Charge payment
B. Grant entitlement
```

If B fails, a saga can refund the charge. Yet between charging and refunding, users/partners can observe the intermediate state.

Compensation does not always **restore the world** cleanly: emails already sent, external APIs called, exchange rates shifted, or notifications appeared.

If intermediate states are unacceptable, design stronger transactional boundaries or business protocols.

## 26. Caches and Materialized Views: Right Point in Time vs. Speed

A cache might store:

```text
key = course:10:overview
value = {
  version: 42,
  enrolled: 18,
  finished: 9
}
```

This helps dashboards. Yet when a writer updates enrollment at version 43, the cache still holds version 42.

Pick a contract:

- **Stale-while-revalidate:** permit bounded stale reads.
- **Read-through with invalidation:** update/evict cache on events and TTLs.
- **Versioned cache keys:** `course:10:overview:v43`.
- **Read-your-writes:** after a client commits v43, route reads to the source or wait for projections ≥ v43.
- **Strong reads:** bypass caches whenever decisions require current state.

### 26.1. Never Use Stale Caches for Capacity Decisions

If capacity is 20, the cache says `enrolled=19`, yet the DB already has 20, approving enrollment from the cache overbooks the course.

Admission decisions must evaluate authoritative state/transactions. Caches can **display UI** or guide pre-checks, yet the final condition must be verified at commit time.

### 26.2. Versions Must Bind to Cached Payloads

A cache entry stamped `version=43` whose payload was computed from state version 42 has lying metadata. At publication, ensure **payload and version are captured at the same boundary**.

## 27. Pagination and Multi-Page Reports

An API returns 100 enrollments per page:

```text
GET /enrollments?page=1
GET /enrollments?page=2
GET /enrollments?page=3
```

While the client fetches pages, new students enroll or drop:

- Offset pagination can duplicate or skip rows when datasets shift.
- Keyset pagination keeps order more stable yet still does not snapshot the whole dataset.
- Total `count` may come from a different version than the rows.

If clients need a **consistent export**, you can:

1. Open a server transaction/snapshot and stream within bounded time limits.
2. Materialize an export artifact/snapshot with an ID and TTL.
3. Read a source supporting versioned time-travel queries.
4. Lock or freeze the dataset under a protocol if genuinely appropriate.

### 27.1. Keyset and Snapshots Solve Different Problems

A cursor:

```text
WHERE enrollment_id > lastSeenId
ORDER BY enrollment_id
LIMIT 100
```

avoids certain offset skips on mutating tables, yet newly inserted rows with higher keys still show up on later pages. Getting "the list as of T0" requires a **snapshot boundary** or watermark.

### 27.2. Long-Held Snapshots Cost Resources

A report taking tens of minutes can pin old MVCC versions, hold connections, and hinder cleanup. Consider building a versioned export dataset and reading that instead of holding open DB transactions indefinitely.

## 28. Snapshots by Commit Time vs. Business Time

A progress record may carry:

```text
eventTime = 2026-01-01T10:00:00Z
committedAt = 2026-01-03T09:00:00Z
```

If an event arrives two days late:

```text
"What the system knew on Jan 1"
```

differs from:

```text
"What actually happened before Jan 1,
 including corrections entered afterward"
```

These are two different temporal queries. Some systems use **bitemporal** models tracking both valid time and transaction/recorded time.

**Never expose an ambiguous `asOf` field** when users need to know whether a report snapshots commit time or adjusts by business time.

### 28.1. Late Events and Recalculation

If analytics accepts late events, earlier daily totals may recompute, producing a new snapshot of revised history. Store provenance and calculation versions to explain why "yesterday's report" changed.

A snapshot committed today may contain corrections for last week's business data. There is no contradiction when temporal contracts are explicit.

## 29. Transactions and Immutable Projections in DOP

A layered design:

```text
Untrusted request
       |
       v
Validate/normalize -> Immutable Command
       |
       v
Transactional owner / authoritative store
       |
       +--> Commit source-of-truth
       |
       +--> Outbox/Change log
                    |
                    v
          Projection builder
                    |
                    v
          Immutable read snapshot
                    |
                    v
               Query/API
```

At every layer, make explicit:

- Who is allowed to write?
- When is a version considered committed?
- Does a reader see one version or many?
- Which datasets are derived?
- Can projections replay/rebuild?
- What are event ordering and idempotency rules?
- Are values immutable?
- Are stale/fresh contracts and auditing in place?

### 29.1. Value Data and Mutation Boundaries

DOP encourages representing inputs/outputs as **explicitly contracted values** (`record`s, immutable collections, versioned snapshots). That simplifies reasoning about transactions and projections.

Yet immutable value objects **do not create transactions by themselves** when concurrent writers update a database; transactions and isolation are still mandatory.

### 29.2. Do Not Force Unrelated Contexts into One Giant Snapshot

If datasets belong to independent bounded contexts, stuffing everything into one system-wide `Snapshot` can:

- Force every write to copy/scan unrelated data.
- Increase contention.
- Couple independent development teams.
- Create one global bottleneck.
- Make read/commit SLAs harder to hit.

Place snapshot boundaries around **the scope of invariants that truly require joint atomicity**. Independent datasets can carry separate versions/transactions; cross-context reports define combination contracts.

## 30. SoA, ECS, and Snapshot Ownership

A **Structure of Arrays (SoA)** store:

```text
ids[]             long
enrolledCounts[]  int
finishedCounts[]  int
capacities[]      int
```

supports contiguous column scans and can favor batching/SIMD. Consistent snapshots still require:

```text
row i:
  ids[i], enrolledCounts[i],
  finishedCounts[i], capacities[i]
  must belong to the same entity and version.
```

### 30.1. Copying One Column and Publishing Early Breaks Consistency

Suppose a writer updates capacities, then totals:

```text
Publish capacities v5
Publish totals v5
```

If a reader picks up capacities v5 with totals v4, `availableSlots` computes wrong.

Options:

- Wrap all columns in one immutable aggregate.
- Use double-buffering with phase barriers and ownership.
- Use MVCC/versioned rows at the storage layer.
- Publish one handle only after every column is ready.

### 30.2. `double[]` Is Not Automatically Immutable

A snapshot holding `double[]` can still be mutated through an alias. Readers can see half-updated rows even while the snapshot reference never changed.

To avoid copying whole arrays on every write:

- Partition chunks by owner and publish only new chunks.
- Use structural sharing / persistent data structures.
- Copy-on-write per page/chunk.
- Use epoch/RCU-like reclamation while readers pin older versions.
- Use memory-mapped/time-travel backends with explicit contracts.

Never reuse a chunk still pinned by readers without a lifetime protocol.

### 30.3. ECS and Entity IDs

An ECS holds `Position[]`, `Velocity[]`, and `Health[]` in distinct archetypes/chunks. When an entity migrates archetypes or undergoes swap-remove:

- The old slot may now point to another entity.
- `idToSlot` must update synchronously.
- Reading systems need snapshot/phase boundaries.
- Aggregating components across stores requires aligned logical entity IDs and versions.

Reading the wrong slot **is not acceptable eventual consistency**; it is broken identity mapping.

## 31. Batch Updates, SIMD, and Aggregate Invariants

A batch of 1,000 commands can be applied as:

**Per-command transactions:** risks partial success; mid-batch snapshots observe partially applied batches.

**One transaction for the whole batch:** all-or-nothing if supported, yet huge transactions extend lock times, logs, latency, and memory.

**Checkpointed chunks:** trade-off between throughput, retries, and partial success; record per-item outcomes clearly.

### 31.1. When Aggregates Use Floating Point

If `course_totals` holds a `double` score sum, changing batch boundaries or worker merge order can alter bitwise results because floating-point addition is non-associative.

Consistent snapshots guarantee **all fields come from one commit**, yet do not automatically keep `double` sums identical across different reduction trees.

Add explicit contracts:

- Allowed absolute/relative error tolerance?
- Fixed reduction tree?
- Pairwise/compensated summation?
- Bitwise reproducibility required on replay?
- Handling of NaN/Infinity and invalid inputs?

### 31.2. SIMD Does Not Replace Transactions

An SIMD kernel may compute 8 elements at once, yet never guarantees:

```text
UPDATE enrollments
UPDATE course_totals
COMMIT
```

executes atomically. SIMD solves **data-parallel arithmetic**, whereas transactions solve **units of change and visibility**.

## 32. Materialized Views and Rebuilds

A projection can drift from the source due to:

- Missed events.
- Duplicate/reordered events.
- Projector bugs.
- Incomplete schema migrations.
- Late events.
- Broken counter increments.
- Partial batch reprocessing.

Add reconciliation:

```text
authoritative COUNT(enrollments)
          |
          v
compare with course_totals
          |
          +--> match
          |
          +--> mismatch -> alert/rebuild/correction
```

### 32.1. Rebuilds Must Never Expose Half-Built State to Readers

One safe workflow:

1. Pin a traceable source checkpoint.
2. Build the new projection in a staging area.
3. Apply tail changes if needed using explicit versions/sequences.
4. Validate counts and invariants.
5. Publish a **new snapshot/projection version**.
6. Switch readers to the new version.
7. Reclaim the old version once no readers remain.

Rebuilding directly into live tables without cutover lets dashboards read half new, half old data.

### 32.2. When to Reconcile

For eventual projections, comparing live `COUNT(enrollments)` against totals at an older checkpoint flags **valid lag** as a false mismatch.

To detect real drift, compare **both sources at compatible checkpoints**, or wait until the projection reaches a target checkpoint before comparing.

## 33. Observing and Operating Consistency

A multi-dataset system should track:

| Metric | Purpose |
| --- | --- |
| Commit success/rollback rate | Transaction stability |
| Serialization failures | Conflicts at high isolation |
| Lock wait/deadlock rate | Contention and lock ordering |
| Snapshot age | Are readers seeing stale views? |
| Projection lag (events/seconds) | How far behind is the read model? |
| Checkpoint continuity | Any offset/event gaps? |
| Outbox backlog | Unpublished events |
| Duplicate/dedup rate | Retries and idempotency |
| Invariant mismatch count | Projection drift |
| Rebuild duration/failed cutovers | Read-model recoverability |
| P95/P99 query latency | Query SLAs |
| Heap/native memory | Snapshot copy/GC costs |
| Transaction duration | Long-running snapshots/locks |
| Retry attempts | Contention/serialization cost |

### 33.1. `asOf` Must Have Clear Meaning

A response may include:

```json
{
  "courseId": 10,
  "enrolled": 20,
  "finished": 11,
  "snapshotVersion": 43,
  "consistency": "SINGLE_AGGREGATE_SNAPSHOT"
}
```

This is an **illustrative schema**, not a universal standard. `snapshotVersion=43` has meaning only within its version domain. If an API merges two independent sources, include separate freshness metadata or a proven shared checkpoint mechanism.

### 33.2. Never Treat Version Numbers as Security Boundaries

Versions identify which state was read; they never replace authentication, authorization, tenant isolation, or input validation.

A consistent snapshot leaking another tenant's data is still a critical security bug.

## 34. Systematic Testing

### 34.1. Single-Threaded: Invariants and Old Snapshots

- Create course with capacity=2.
- Snapshot S0 has enrolled=0.
- Enroll learner 101; snapshot S1 has enrolled=1.
- Mark finished; snapshot S2 has finished=1.
- Enroll learner 102; snapshot S3 has enrolled=2.
- Enrolling learner 103 must fail.
- S0/S1/S2 must remain unchanged after S3 publishes.

### 34.2. Concurrent Writers

Spawn 100 unique enrollments for a course with capacity=100 concurrently:

```text
Expected:
  COUNT(enrollments) = 100
  totals.enrolled = 100
  capacity remains 100
```

If workers share an unsynchronized mutable map or update totals separately, tests catch lost updates or mismatches. In the CAS demo, every snapshot validates before publication.

### 34.3. Concurrent Readers

Run a continuous reader:

```text
snapshot = store.snapshot()
verify:
  totals == counts computed from snapshot.enrollments
  finished <= enrolled <= capacity
```

concurrently with writers. **Never call `store.snapshot()` again between checks**; otherwise the test itself introduces fractured reads.

### 34.4. Fault Injection at Transaction Boundaries

Simulate crashes/failures at:

1. Before writing enrollment.
2. After inserting enrollment, before updating totals.
3. After updating totals, before commit.
4. After commit, before returning response.
5. After outbox commit, before relay publish.
6. After relay publish, before marking published.
7. After projector update, before saving checkpoint.
8. Mid-rebuild before cutover.

For each point, verify:

- What state is permitted to be observed?
- Is rollback/retry needed?
- Can duplicate side effects happen?
- Are receipt/idempotency keys required?
- Can state recover from the source of truth?

### 34.5. Isolation Anomaly Tests

- T1 reads row A, T2 commits a change, T1 re-reads A: verify isolation behavior.
- T1 reads courses, T2 enrolls, T1 reads totals: test fractured reads.
- Two writers race for the final seat: test capacity invariant.
- Two transactions modify different rows under a shared invariant: test write skew.
- Multi-page pagination during concurrent inserts/deletes: test consistent export.

**Never claim an isolation level blocks an anomaly without testing it on your actual DB and version.**

## 35. Benchmarks: Latency and Consistency Belong in the Same Results

A design can cut query latency via caching yet fail its contract if values contradict each other.

Measure together:

| Approach | Read P95/P99 | Write P95/P99 | Snapshot freshness | Invariant violations | Memory |
| --- | --- | --- | --- | --- | --- |
| Direct single SQL statement | Measure | N/A | Statement snapshot | Test | Measure |
| Multiple SELECTs in read transaction | Measure | N/A | Per isolation level | Test | Measure |
| Synchronous totals in transaction | Measure | Measure | DB commit | Test | Measure |
| Async projection + outbox | Measure | Measure | Checkpoint/lag | Test | Measure |
| Atomic immutable in-memory snapshot | Measure | Measure | Process snapshot | Test | Measure |
| Versioned Redis cache | Measure | Measure | Cache policy | Test | Measure |

### 35.1. Measure the Full Workload

Watch:

- Read/write ratios.
- Hot courses with thousands of enrollments.
- Worker counts and contention.
- Dataset/join counts.
- Snapshot size and copy costs.
- Long-running transactions.
- Rebuild frequency.
- Retry and duplicate message rates.
- Index/serialization costs.
- GC pressure and native memory if off-heap.
- Source and projection latencies.

Benchmarking a single hash-map read never substitutes for measuring read-after-write across database, outbox, queue, and projection.

### 35.2. Define Acceptance Criteria

Example:

```text
Admission operation:
  enrolled <= capacity after every commit
  no duplicate requestId processing
  P99 write latency within SLA

Dashboard:
  no mixed versions within a single response
  projection lag <= 5 seconds most of the time
  explicit asOf/checkpoint label
  P95 read latency within SLA
```

These thresholds are **application design inputs**; no universal number fits every service.

## 36. Common Mistakes

**1. Assuming readable individual maps/tables mean a consistent report.** Reads can stitch different committed versions.

**2. Publishing three separate `AtomicReference`s and calling it a snapshot.** Readers can see mixed versions.

**3. Using `Map.copyOf` when values contain mutable arrays.** Snapshots are not deeply immutable.

**4. Calling `ref.get()` multiple times within one report.** Writers can publish between calls.

**5. Trusting a DB transaction to cover Redis/Kafka automatically.** Cross-system atomic commits require dedicated protocols.

**6. Confusing `READ COMMITTED` with transaction-level snapshots across all DBs.** Check exact engine semantics.

**7. Believing `REPEATABLE READ` eliminates all write skew.** False under snapshot-isolation engines.

**8. Using `SERIALIZABLE` without retry handling.** Serialization failures are expected outcomes to handle.

**9. Checking capacity in a stale cache without re-checking at commit.** Overbooks capacity.

**10. Updating counters without updating enrollments in the same boundary.** Breaks cross-dataset invariants.

**11. Treating a unique constraint as the entire idempotency contract.** External side effects and retry responses still need contracts.

**12. Sending emails inside a CAS loop or pre-commit.** Retries/rollbacks send duplicates or emails for failed actions.

**13. Dual-writing DB and queue via two API calls hoping for atomicity.** Crashing between calls is an inherent gap.

**14. Assuming an outbox gives exactly-once consumption.** Relays/consumers can still deliver duplicates.

**15. Equating projection lag with corrupted data.** Lagging projections can be valid under eventual contracts.

**16. Assuming seeing the highest offset means all lower offsets finished.** Track contiguous checkpoints.

**17. Comparing offsets across partitions as a single timestamp.** No free total order exists.

**18. Stamping `asOf=now` onto multi-source joined data.** Does not prove a consistent cut.

**19. Using physical timestamps instead of snapshot coordinators.** Clock skew and causal dependencies remain.

**20. Believing sagas share transaction atomicity.** Compensations expose intermediate states.

**21. Holding long snapshot transactions without measuring MVCC cost.** Forces DBs to retain old versions.

**22. Treating keyset pagination as a snapshot export.** Cursors do not freeze datasets.

**23. Rebuilding projections directly into live serving tables without cutover.** Readers see half old, half new state.

**24. Flagging stale projections against live sources as immediate drift.** May simply be normal lag.

**25. Replacing AoS with SoA and updating columns independently without sync.** Good layout, fractured versions.

**26. Reusing cached ECS slots across swap-remove without versions/ownership.** Reads the wrong entity.

**27. Assuming atomic snapshots guarantee bitwise-identical `double` sums.** Reduction order can still differ.

**28. Optimizing speed before stating invariants.** You don't know which answers are even valid.

## 37. Practice Exercises

### Exercise 1 — Distinguishing Failure Types

Given:

```text
T0: course capacity=10, enrolled=9
T1: dashboard reads courses
T2: writer commits 10th enrollment
T3: dashboard reads totals
```

1. Which values can the dashboard combine?
2. Is this a dirty read?
3. How does a read-only transaction with suitable isolation help?
4. If `totals` in Redis updates asynchronously, does a PostgreSQL transaction fix it immediately?
5. What freshness metadata should the API return?

### Exercise 2 — One Snapshot Reference

Create an `AtomicReference<Snapshot>` holding three maps.

1. Why swap **a single reference**?
2. If one map holds `int[]`, how can an old snapshot still be mutated?
3. If a writer fails midway while constructing new maps, what do readers see?
4. If CAS fails, which snapshot must the worker retry from?
5. To publish to another process, what mechanisms are missing?

### Exercise 3 — Running Java 17

Compile `ConsistentSnapshotDemo.java`.

1. Verify enrolled and finished counts before/after.
2. Change course 20 capacity from 24 to 23; what happens in the concurrency test?
3. Run 100 writers enrolling distinct learners with capacity=100.
4. Add a reader verifying `validateAll` on every snapshot.
5. Count CAS retries with an **observation-only counter**, triggering no business side effects.
6. Explain why copying maps and validating the full dataset is a potential bottleneck.

### Exercise 4 — Write Skew

Two doctors A/B are on call:

```text
A.onCall=true
B.onCall=true
```

Both transactions read on-call count = 2 and turn off their own status.

1. Which invariant breaks?
2. Why don't dirty reads need to happen for this bug to occur?
3. Is PostgreSQL `REPEATABLE READ` always enough?
4. Propose `SERIALIZABLE` with retries.
5. Propose a shared lock / aggregate owner alternative.

### Exercise 5 — Enrollment Transaction

Design a transaction inserting an enrollment and incrementing totals:

1. Which `PRIMARY KEY` should be used?
2. What must be locked so two requests cannot take the last seat?
3. On a duplicate insert, may totals increment?
4. On rollback, does an outbox event survive?
5. If commit succeeds yet the response drops, how do retries use a request ID?

### Exercise 6 — Dual Write and Outbox

Given:

```text
saveEnrollment(DB)
publishEvent(Queue)
```

List the failure windows:

- Before DB commit.
- After DB commit, before publish.
- After publish, before acknowledgment.
- When projector commits yet checkpoint has not updated.

Propose an outbox and idempotent consumer. Explain why duplicate delivery can still happen.

### Exercise 7 — Multi-Partition Checkpoints

A projection reports:

```text
p0 = 120
p1 = 97
p2 = 150
```

1. Can you call this "global checkpoint=150"?
2. If p1 missed offset 96 yet processed 97, can you publish p1=97?
3. Which vector metadata should describe a snapshot?
4. To read two projections at the exact same milestone, what extra capability is required?
5. Why is a physical timestamp insufficient?

### Exercise 8 — Read-Your-Writes

A client enrolls successfully and receives:

```json
{"courseId":10,"committedVersion":43}
```

Immediately afterward, the dashboard cache still holds version 41.

1. If the API promises read-your-writes, may it return version 41?
2. Can it wait for the projection to reach version 43 within a timeout?
3. On timeout, should it fall back, signal pending update, or return stale data per contract?
4. If version 43 is scoped to course 10 only, can it compare directly against a global analytics warehouse version?
5. Build a response carrying clear freshness metadata.

### Exercise 9 — Paginated Exports

A report exports all enrollments at 1,000 rows/page while writers keep updating.

1. How can offset pagination duplicate or skip rows?
2. Is keyset pagination alone enough to guarantee a snapshot?
3. Propose an export snapshot ID or transaction/time-travel query.
4. Weigh the cost of long-held transactions.
5. With late data corrections, what does "as of" mean?

### Exercise 10 — SoA and ECS

A physics read model has:

```text
ids[]      long
positionsX[] double
velocitiesX[] double
health[]  int
```

1. Preserve the ID-to-index invariant across sorting/swap-remove.
2. Why can publishing each column separately yield mixed snapshots?
3. Design double-buffering or immutable chunks.
4. If a worker still holds a pointer/view to an old chunk, when is reuse safe?
5. When summing `double`s in parallel, what extra contract is needed beyond atomic snapshots?

### Exercise 11 — Rebuilding a Read Projection

The source event log has reached checkpoint 10,000; the projection missed events and needs rebuilding.

1. Which source snapshot checkpoint should you pin?
2. How do you build a staging projection and apply tail events?
3. How do you verify contiguous event completeness?
4. When do you publish/cut over?
5. How do you avoid reading half from the old projection and half from the new?
6. Without historical snapshots, which data must be replayed?

### Exercise 12 — Defining Consistency SLAs

A system sees:

```text
50,000 reads/min
2,000 enrollments/min
Target P95 read < 100 ms
Target projection lag < 3 s
Capacity must never be exceeded
```

1. Which parts require strong transactions?
2. Can dashboards use an eventual projection?
3. Is read-your-writes needed for a newly enrolled client?
4. Which metrics monitor snapshot drift?
5. If the projector halts for 30 seconds, how should the API behave?
6. Propose a measurement table for throughput, latency, consistency, and memory.

## 38. Self-Check Questions

1. How does a multi-dataset snapshot differ from reading each dataset separately?
2. Does a fractured read require a dirty read to occur?
3. Why is one `AtomicReference` for three maps better than three separate references?
4. Does `Map.copyOf` make values containing `int[]` immutable?
5. Does a snapshot version automatically enforce data access permissions?
6. How does write atomicity differ from consistent reads?
7. Does a database transaction automatically cover Redis?
8. What views of data does MVCC provide readers?
9. Does PostgreSQL `READ COMMITTED` keep one fixed snapshot across all SELECTs in a transaction?
10. Does PostgreSQL `REPEATABLE READ` always eliminate write skew?
11. How can `SERIALIZABLE` cause a transaction to fail?
12. Which parts must re-run when retrying a serialization failure?
13. Does a unique constraint replace the entire idempotency contract?
14. Why must capacity checks execute at an authoritative commit boundary?
15. Why is sending emails inside a CAS loop dangerous?
16. Should a failed CAS force-commit its stale snapshot?
17. How does a consistent-yet-stale projection differ from a newer-yet-fractured one?
18. How does an outbox close the failure window of dual writes?
19. Does an outbox guarantee exactly-once delivery?
20. Does CDC automatically give consistent snapshots across all consumers?
21. How does a contiguous prefix checkpoint differ from the highest seen offset?
22. Why do partitions lack a free global total order?
23. Does a physical snapshot timestamp prove causal consistency?
24. Why must `asOf` state commit time vs. valid time?
25. What does read-your-writes require when a dashboard cache lags?
26. Does keyset pagination freeze a list automatically?
27. Does a saga provide the same atomicity as a database transaction?
28. How must a projection rebuild cut over?
29. Does SoA make columns automatically immutable?
30. Is a cached ECS slot still valid after swap-remove?
31. Can floating-point reductions differ bitwise across two valid snapshots?
32. What must a consistency benchmark measure beyond CPU throughput?
33. Does a multi-source report need provenance/checkpoint metadata?
34. When should you skip a read model and query the source of truth?
35. Why must consistency contracts drive layout/batch/SIMD decisions?

## 39. Summary

**Snapshots, transactions, and cross-dataset consistency** are problems of **data boundaries**, not just query speed. Three individually valid datasets can produce a broken report when readers stitch them across different instants. Atomic write transactions protect the write set, while **consistent read snapshots** protect the reader's view; both must be designed together.

Within a JVM, you can publish **one immutable aggregate snapshot** via `AtomicReference` and read it through a single handle. In databases, use proper transactions, isolation levels, and constraints; watch for write skew and handle serialization failures. When datasets span multiple services or projections, use **outbox/CDC, idempotency, ordering, checkpoints, replays, freshness metadata, and cutovers** rather than assuming a free system-wide transaction.

Following **Data Oriented Programming**, specify invariants, sources of truth, versions, mutation ownership, and consistency levels before optimizing. SoA, ECS, batching, and SIMD cut access and compute costs, yet **never replace atomicity, snapshot boundaries, or access control**. A good system does not just answer fast: it clearly states **which state the numbers belong to, where they committed, how fresh they are, and how failures recover**.
