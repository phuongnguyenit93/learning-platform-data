# Intra-Record Constraints and Inter-Record Constraints

A system can receive records that are **well-typed** yet the overall data is still **business-invalid**. A lesson completion event may have a valid learner ID, lesson ID, score, and timestamp; however, that completion might point to a non-existent lesson, duplicate an already stored completion, or cause summary tables to double-count it.

This is why the **Data Contracts** chapter of *Data Oriented Programming (DOP)* must distinguish two levels of constraints:

- **Intra-record constraints** determine whether a standalone record is valid, including relationships between fields within that same record.
- **Inter-record constraints** determine whether a collection of records or shared data state is consistent, including duplicates, references, ordering, aggregations, and temporal rules.

DOP aims for transparent contract representation, limiting shared mutable state, and separating processing from data models. Therefore, we will examine **where constraints are expressed, when they are checked, which data structures are used to check them, and how to keep constraints valid when multiple tasks run concurrently**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish type checking, single-field constraints, intra-record cross-field constraints, and inter-record constraints.
2. Express constraints as testable conditions rather than vague prose in documentation.
3. Design clearly typed input data and separate local validation from collection-level checking.
4. Use `Map` and `Set` to check references, unique keys, and multi-record relationships efficiently.
5. Explain why application-level "read-first, write-after" checks are insufficient to guarantee consistency under concurrent access.
6. Choose the appropriate place to enforce constraints: constructors, data validators, databases, transactions, or reconciliation jobs.

## 2. Classifying Constraints by Scope

Suppose a learning platform has:

- `Lesson(id, courseId, position)`: a lesson belonging to a course, with a position in the course.
- `Completion(learnerId, lessonId, completedAt, score)`: a record noting a learner's completion of a lesson.

| Level | Example | What data must be observed? |
| --- | --- | --- |
| Type and structure | `score` is an integer, `completedAt` is a timestamp | Type/format of each field |
| Single field | `0 <= score <= 100`, non-empty ID | Value of one field |
| Multiple fields in the **same** record | `endAt >= startAt` in a time interval | Fields of **one** record |
| Two or more records | Two lessons in the same course cannot share the same `position` | Multiple `Lesson` records |
| Relationship between collections | Every `Completion.lessonId` must reference an existing `Lesson.id` | Both `Completion` and `Lesson` |
| Aggregation over a set | A course is marked complete when all mandatory lessons are completed | Multiple `Lesson`, `Completion`, and aggregation rules |
| Temporal / stateful | Cannot book two overlapping sessions in the same room | Existing records and new record along the timeline |

**Key point:** comparing two fields `startAt` and `endAt` is still an **intra-record constraint**, even though it involves multiple fields. Only when you must inspect other records or external stored state do you need inter-record validation.

### 2.1. Logical formulation

Let `r` be a record and `D` be the set of existing records.

- A local constraint has the form `P(r)`, e.g., `0 <= r.score <= 100`.
- A dataset-wide constraint has the form `Q(D)`, e.g., for every pair of distinct lessons `a` and `b`, if `a.courseId == b.courseId` then `a.position != b.position`.
- A referential constraint has the form: for every `completion c` in `D`, there exists a `lesson l` with `l.id == c.lessonId`.
- A new write command `w` is valid if the resulting data after applying it, denoted `apply(D, w)`, continues to satisfy `Q`.

Writing constraints as formal conditions helps developers answer clearly: **what inputs are needed to check**, **at which stage the check runs**, and **who has authority to decide the final data state**.

## 3. Intra-Record Constraints

Local constraints have a major advantage: the check result depends only on that record itself. You can apply them at construction time, when decoding JSON, before writing data, or in a standalone function.

Java 17 example using `record`:

~~~java
// Lesson.java
import java.util.Objects;

public record Lesson(String id, String courseId, int position) {
    public Lesson {
        id = requireText(id, "id");
        courseId = requireText(courseId, "courseId");
        if (position <= 0) {
            throw new IllegalArgumentException("position must be greater than 0");
        }
    }

    private static String requireText(String text, String field) {
        Objects.requireNonNull(text, field);
        String normalized = text.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be empty");
        }
        return normalized;
    }
}
~~~

~~~java
// Completion.java
import java.time.Instant;
import java.util.Objects;

public record Completion(
        String learnerId,
        String lessonId,
        Instant completedAt,
        int score
) {
    public Completion {
        Objects.requireNonNull(learnerId, "learnerId");
        Objects.requireNonNull(lessonId, "lessonId");
        Objects.requireNonNull(completedAt, "completedAt");

        learnerId = learnerId.strip();
        lessonId = lessonId.strip();
        if (learnerId.isEmpty() || lessonId.isEmpty()) {
            throw new IllegalArgumentException("ID must not be empty");
        }
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score must be from 0 to 100");
        }
    }
}
~~~

The two constructors above validate data **at creation time**. A `Lesson` cannot have a negative `position`; a `Completion` cannot have an out-of-range `score`. IDs are normalized before being stored in record fields.

> This condition only guarantees the invariants written in the constructor and only for objects created through valid construction paths. It does **not** prove that `lessonId` actually exists in the system; the constructor has no data about other lessons.

### 3.1. Static types and valid values are two different things

An `int score` field has the right type yet can still hold `-5` or `120`. The `Instant` type represents a point in time, but the rule "cannot be completed before the lesson opens" requires the opening time from another lesson record.

Similarly, `String learnerId` specifies a string representation, without automatically validating identifier rules such as length, country code, prefix, or case sensitivity.

A complete data contract typically has three layers:

1. **Data shape:** field names, types, required fields, optional fields.
2. **Local constraints:** numeric ranges, ID formats, time intervals, relationships between fields in the same record.
3. **Global constraints:** uniqueness, references, aggregations, states, and conditions depending on other records.

Writing layer 1 with a record or JSON Schema does not automatically enforce layer 3.

### 3.2. Constraints between two fields of the same record

Example of a time interval:

~~~java
import java.time.Instant;
import java.util.Objects;

public record StudyWindow(Instant startInclusive, Instant endExclusive) {
    public StudyWindow {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");

        if (endExclusive.isBefore(startInclusive)) {
            throw new IllegalArgumentException(
                    "End time must be >= start time"
            );
        }
    }
}
~~~

The check above needs **two fields**, but only one `StudyWindow` object. An empty interval is allowed because `endExclusive == startInclusive` is not rejected. This is a contract choice and must be stated explicitly because some problems require positive-length intervals.

### 3.3. Shallow immutability and nested data

Declaring a record does not automatically make referenced objects deeply immutable. For example, `record Batch(List<Completion> items) {}` can still observe list mutations if the caller passes an `ArrayList` and continues modifying it.

If you want a safe snapshot of a list containing `Completion` items:

~~~java
import java.util.List;
import java.util.Objects;

public record CompletionBatch(List<Completion> items) {
    public CompletionBatch {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
~~~

`List.copyOf` prevents structural modification of the list through the returned API and isolates the data from structural changes in the source list. It is only a shallow copy; if elements contain mutable references, deeper handling is needed. In this example, `Completion` contains only `String`, `Instant`, and `int`, so the snapshot model is straightforward to control.

## 4. Inter-Record Constraints

Inter-record constraints arise when a system moves from "each object is valid" to "the entire dataset is valid." Four important groups are **uniqueness**, **referential integrity**, **aggregation rules**, and **relational/temporal constraints**.

### 4.1. Uniqueness

If each lesson in the same course has a distinct position, the key pair `(courseId, position)` must be unique in the `Lesson` table.

~~~text
Lesson
+--------+----------+----------+
| id     | courseId | position |
+--------+----------+----------+
| JAVA-1 | JAVA     | 1        |
| JAVA-2 | JAVA     | 2        |
| SQL-1  | SQL      | 1        |  <- Valid: different courseId
| JAVA-3 | JAVA     | 2        |  <- Invalid: duplicate (JAVA, 2)
+--------+----------+----------+
~~~

A record `Lesson("JAVA-3", "JAVA", 2)` is valid when checked alone. It only becomes invalid if another `("JAVA", 2)` record exists.

Similarly, if the business records **only one completion per learner/lesson pair**, the pair `(learnerId, lessonId)` must be unique.

This rule is a modeling choice. If learners can retake a lesson multiple times, you cannot enforce uniqueness on that pair; you need an **attempt** model with a distinct `attemptId`, and then define "the latest score record" according to a specific policy.

### 4.2. Referential integrity

A `Completion` only makes sense if the referenced lesson exists. This is a **foreign key reference** at the database level or a cross-collection check at the application level.

~~~text
Lesson:     JAVA-1, JAVA-2
Completion: (L01, JAVA-2)  -> valid
Completion: (L01, JAVA-9)  -> missing corresponding Lesson
~~~

Clarify the deletion policy: if `JAVA-2` is deleted, will the system block deletion, cascade-delete completions, or store completions with a historical info snapshot? Each choice carries a different business meaning.

### 4.3. Aggregation constraints

"A course is completed when the learner has completed all mandatory lessons" is a condition examining **multiple `Lesson` records and multiple `Completion` records**.

There are two ways to represent this:

- **Derived state:** compute `courseCompleted` from the set of mandatory lessons and the set of completions. This avoids storing two sources of truth that could contradict each other.
- **Stored/cached state:** update a progress table for fast reads. Requires synchronization mechanisms when new lessons are added, completions are edited/deleted, or curriculum rules change.

Aggregations can also be "total duration does not exceed quota," "booked seats do not exceed capacity," or "weights sum to 100%." These rules generally cannot be decided from a single record.

### 4.4. Temporal relationships

For example, two schedules using the same room must not overlap:

~~~text
Room A: 09:00 -------- 10:00
Room A:          09:30 -------- 10:30  <- Overlap
Room A: 10:00 -------- 11:00           <- May be valid
~~~

With half-open intervals `[start, end)`, two intervals `[aStart, aEnd)` and `[bStart, bEnd)` overlap if:

~~~text
aStart < bEnd AND bStart < aEnd
~~~

If the rule only forbids **positive-length** overlapping intervals, empty intervals must be handled appropriately. Each schedule alone may satisfy `start < end`, yet the pair of schedules violates the inter-record constraint.

## 5. Validating an Entire Batch in Java

A clear approach is: **each element passes local validation, then an independent function checks relationships among them**. We use a `Map` to look up lessons by ID, a `Set` to check unique keys, and return structured errors.

The snippet below assumes the `Lesson` and `Completion` records from section 3. The validator is a pure computation over input data: it makes no network queries or database writes.

~~~java
// BatchContractValidator.java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class BatchContractValidator {
    private BatchContractValidator() {}

    public record Violation(
            String code,
            String location,
            String message
    ) {}

    private record PositionKey(String courseId, int position) {}

    private record CompletionKey(String learnerId, String lessonId) {}

    public static List<Violation> validate(
            List<Lesson> lessons,
            List<Completion> completions
    ) {
        Objects.requireNonNull(lessons, "lessons");
        Objects.requireNonNull(completions, "completions");

        List<Violation> issues = new ArrayList<>();
        Map<String, Lesson> lessonById = new HashMap<>();
        Set<PositionKey> occupiedPositions = new HashSet<>();
        Set<CompletionKey> seenCompletions = new HashSet<>();

        for (int i = 0; i < lessons.size(); i++) {
            Lesson lesson = Objects.requireNonNull(
                    lessons.get(i), "lessons[" + i + "]"
            );

            Lesson earlier = lessonById.putIfAbsent(
                    lesson.id(), lesson
            );
            if (earlier != null) {
                issues.add(new Violation(
                        "DUPLICATE_LESSON_ID",
                        "lessons[" + i + "].id",
                        "Lesson ID appears multiple times"
                ));
            }

            var slot = new PositionKey(
                    lesson.courseId(), lesson.position()
            );
            if (!occupiedPositions.add(slot)) {
                issues.add(new Violation(
                        "DUPLICATE_POSITION",
                        "lessons[" + i + "].position",
                        "Position within the same course is duplicated"
                ));
            }
        }

        for (int i = 0; i < completions.size(); i++) {
            Completion completion = Objects.requireNonNull(
                    completions.get(i), "completions[" + i + "]"
            );

            if (!lessonById.containsKey(completion.lessonId())) {
                issues.add(new Violation(
                        "UNKNOWN_LESSON",
                        "completions[" + i + "].lessonId",
                        "Referenced lesson does not exist"
                ));
            }

            var key = new CompletionKey(
                    completion.learnerId(), completion.lessonId()
            );
            if (!seenCompletions.add(key)) {
                issues.add(new Violation(
                        "DUPLICATE_COMPLETION",
                        "completions[" + i + "]",
                        "A learner completed the same lesson multiple times"
                ));
            }
        }

        return List.copyOf(issues);
    }
}
~~~

Usage example:

~~~java
import java.time.Instant;
import java.util.List;

var lessons = List.of(
        new Lesson("JAVA-1", "JAVA", 1),
        new Lesson("JAVA-2", "JAVA", 2)
);

var completions = List.of(
        new Completion(
                "L01", "JAVA-1",
                Instant.parse("2026-06-01T08:00:00Z"), 90
        ),
        new Completion(
                "L01", "JAVA-1",
                Instant.parse("2026-06-01T09:00:00Z"), 95
        ),
        new Completion(
                "L02", "JAVA-9",
                Instant.parse("2026-06-01T10:00:00Z"), 80
        )
);

var errors = BatchContractValidator.validate(lessons, completions);
errors.forEach(System.out::println);
// Contains DUPLICATE_COMPLETION and UNKNOWN_LESSON.
~~~

In this snippet, every record is **locally valid**. Errors only emerge when evaluating relationships across the batch.

### 5.1. Characteristics and limitations of the validator

- The first loop builds the `lessonById` index and checks position uniqueness. The second loop uses that index to check references and uses a `Set` to detect duplicate completions.
- Under typical hashing behavior, expected time complexity is **O(L + C)** for `L` lessons and `C` completions; auxiliary memory also grows with the number of distinct keys.
- Using `Map`/`Set` relies on stable `equals`/`hashCode` semantics of keys. Because the keys here consist of `String` and `int`, they are well suited for this purpose.
- Input lists must contain validly constructed records, no `null` elements, and must not be mutated concurrently during validation; the example rejects `null` with an exception.
- The validator **only knows about the records passed into it**. If `JAVA-9` actually exists in the database but is absent from the `lessons` list, the function will report it missing. Conversely, a completion could duplicate an **already stored** record even if it is unique within the batch.
- When `lessons` contains multiple records with the same `id`, the function reports the duplicate while still keeping the first record to check whether a reference key exists. The entire batch should be **rejected** if `issues` is non-empty, avoiding further processing on an ambiguous state.

A batch validator is only **one step before writing**, not a guarantee of global constraints on a data store with multiple concurrent users.

## 6. Contract Checking Pipeline Across Boundaries

A data flow can be split into the following stages:

~~~mermaid
flowchart TD
    A["External data: JSON / file / message"] --> B["Decode and check structure"]
    B --> C["Normalize and construct locally valid records"]
    C --> D["Check relationships within batch"]
    D --> E["Reconcile against authoritative state"]
    E --> F["Atomic write via transaction / DB constraints"]
    F --> G["Update derived views / reports"]
    B --> X["Data error: clear field and reason info"]
    C --> X
    D --> X
    E --> X
    F --> Y["DB conflict/constraint: return error or handle per policy"]
~~~

At each step, ownership and responsibilities should be clear:

| Stage | Needs to know | Desired output form |
| --- | --- | --- |
| Decoding | Schema and contract version | Untrusted value or parsing error |
| Local validation | A single record | Valid record or list of issues |
| In-batch validation | Records in the same batch, relation keys | Accepted batch or list of violations |
| Shared-state validation | Persisted records, possible concurrent changes | Decision at the authoritative data source |
| Persisting data | Transactions, locks, constraints | Durable state or transaction error |
| Reporting | Accepted data | Readable projections, metrics, or snapshots |

**Design principle:** let each validation function take **the data it needs** and return **structured results**. Local validation should not make network calls to verify foreign keys; an orchestration layer can prepare data and invoke the inter-record validator afterward.

### 6.1. Reporting errors as data

Instead of merely logging "invalid data," return results containing `code`, `location`, and `message`. Stable error codes help callers categorize errors, while `location` pinpoints the exact row or attribute. Example:

~~~json
[
  {
    "code": "DUPLICATE_COMPLETION",
    "location": "completions[1]",
    "message": "A learner completed the same lesson multiple times"
  },
  {
    "code": "UNKNOWN_LESSON",
    "location": "completions[2].lessonId",
    "message": "Referenced lesson does not exist"
  }
]
~~~

For APIs handling sensitive data, do not place entire records or private identifier values into error messages or logs. `code` and location are usually enough for diagnostics without leaking contents.

## 7. The Database Is Where Many Global Constraints Are Enforced

When multiple tasks create and modify data concurrently, the central data store is usually the authoritative place to enforce shared rules. The example below uses PostgreSQL-like SQL syntax to illustrate common constraints; exact syntax and behavior may differ across database engines.

~~~sql
CREATE TABLE course (
    course_id TEXT PRIMARY KEY
);

CREATE TABLE learner (
    learner_id TEXT PRIMARY KEY
);

CREATE TABLE lesson (
    lesson_id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL REFERENCES course(course_id),
    position INTEGER NOT NULL CHECK (position > 0),
    UNIQUE (course_id, position)
);

CREATE TABLE completion (
    learner_id TEXT NOT NULL REFERENCES learner(learner_id),
    lesson_id TEXT NOT NULL REFERENCES lesson(lesson_id),
    completed_at TIMESTAMPTZ NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

These constraints correspond to the following rule categories:

| Constraint | Effect | Scope |
| --- | --- | --- |
| `NOT NULL` | Rejects `NULL` in required fields | Single record |
| `CHECK (score BETWEEN 0 AND 100)` | Score must fall within range | Single record |
| `PRIMARY KEY (lesson_id)` | Unique, non-`NULL` lesson identifier | Across records in table |
| `UNIQUE (course_id, position)` | No two lessons at the same position in one course | Across records in table |
| `FOREIGN KEY` / `REFERENCES` | Completion cannot point to non-existent lesson or learner | Across tables |
| `PRIMARY KEY (learner_id, lesson_id)` | Only one completion per learner/lesson | Across records in table |

If the rule is "each attempt creates a separate record," the primary key on `completion` must be designed differently: for example, adding `attempt_id`, while also specifying how to fetch the latest result and handle retakes.

**Note on `NULL`:** SQL engines often have special rules for `NULL` and `UNIQUE`; do not assume `UNIQUE(a, b)` automatically forbids all variants containing `NULL`. If part of a key serves as a mandatory identifier, declare `NOT NULL` or use `PRIMARY KEY` as needed.

### 7.1. `CHECK` is not suited for scanning an entire table

A constraint checking inside a single row like `CHECK(score >= 0)` is natural. But a rule like "the sum of scores across all records does not exceed a quota" usually **cannot** be expressed by a simple `CHECK` because it requires aggregating or querying other rows.

Depending on needs, use:

- **Normalized tables + derived computation:** reduces the number of states that must stay synchronized.
- **Unique keys, foreign keys, specialized constraints:** if the database provides built-in mechanisms to express the rule.
- **Atomic transactions and appropriate locking or isolation levels:** when multiple records participate in a decision.
- **Post-write reconciliation:** for requirements permitting eventual consistency, or to detect drift from imports/reporting; reconciliation **does not replace** constraints that must hold immediately.

In systems spanning multiple services or data stores, not every constraint can fit inside a single transaction; in those cases, publish consistency policies, data versioning, and recovery strategies if part of an operation fails.

## 8. Application Checks Are Insufficient Under Concurrent Access

Consider two requests concurrently adding a completion for `(L01, JAVA-1)`:

~~~text
Time        Request A                    Request B
---------   --------------------------   --------------------------
t1          SELECT: no record found
t2                                       SELECT: no record found
t3          Decide to INSERT
t4                                       Decide to INSERT
t5          Write data
t6                                       Write data
~~~

Both requests can pass the "no completion yet" check at the application tier. If the database does not enforce uniqueness, the system risks writing two duplicate records.

In the SQL example above, **`PRIMARY KEY(learner_id, lesson_id)`** protects the data: two conflicting inserts cannot both be accepted as two valid rows. The application must handle the conflict per policy: return `409 Conflict`, treat a retried request as already completed, or apply controlled update semantics.

PostgreSQL example for a business rule that **accepts retries without creating another completion**:

~~~sql
INSERT INTO completion (
    learner_id, lesson_id, completed_at, score
) VALUES (
    'L01', 'JAVA-1', '2026-06-01T08:00:00Z', 90
)
ON CONFLICT (learner_id, lesson_id) DO NOTHING;
~~~

**`DO NOTHING` is not always right.** If the retried request carries a different score, silently ignoring it can hide a business conflict. Clarify whether the operation means "create exactly once," "update highest score," or "store every attempt."

### 8.1. Aggregate constraints and atomic operations

Suppose a learner has a 1,000-second quota for an activity type. Two tasks both see 900 seconds used and both try to add 80. If both check against the 900 copy and write separately, the total may exceed the quota or one update may overwrite the other.

One solution is to design a quota record with an update condition **directly inside the write operation**; PostgreSQL example:

~~~sql
-- Assume seconds_to_add has been validated as a non-negative integer.
UPDATE learner_quota
SET used_seconds = used_seconds + :seconds_to_add
WHERE learner_id = :learner_id
  AND used_seconds <= max_seconds - :seconds_to_add
RETURNING used_seconds;
~~~

`:seconds_to_add` and `:learner_id` are **data-access-layer parameters** in the example and must be bound using the parameter binding mechanism of your database library. When running prepared SQL directly in PostgreSQL, parameter placeholders may look like `$1`, `$2`; never concatenate raw input strings into SQL statements.

This illustrates attaching conditions to the update statement: when two tasks contend on one row, the database engine's row update/locking mechanism ensures the condition is evaluated against the appropriate state. If no row is returned, the application must handle whether the learner does not exist or the quota was exceeded.

When the update is also tied to emitting an event or writing another record, **place both operations in the same transaction** and roll back if any step fails. Do not assume that "already checked in Java code" suffices to preserve inter-record contracts.

Depending on the problem, you may need locking strategies, optimistic concurrency versioning, `SERIALIZABLE` isolation, or specialized transaction patterns. Choose based on the constraint to uphold and the behavior of the storage engine in use.

## 9. The "Single Source of Truth" Principle and Derived Data

Suppose a platform stores:

~~~text
completion: L01 completed JAVA-1
completion: L01 completed JAVA-2
learner_course_progress: L01, JAVA, completedLessons = 1
~~~

If `completedLessons` can be computed from the `completion` table, storing a separate counter without controlled updates creates **two sources of data that can contradict each other**. This is a common inter-record bug.

There are two valid approaches:

**Recompute on demand:** build a view or aggregate query from `completion`. Reduces risk of state drift; suitable when read traffic is moderate and aggregation cost is reasonable.

**Persist a summary:** speeds up reads but requires publishing the synchronization mechanism, such as updating `completion` and the counter in the same transaction, updating via events with idempotency keys, or periodic reconciliation. This suits high read volumes when acceptable staleness can be bounded.

In DOP, normalized records and derived results are **different representations for different processing purposes**. Do not force a single data structure to serve simultaneously as an immutable source of truth, a constantly changing cache, and an API report without clarifying ownership.

## 10. When to Scan the Full Collection, When to Use Indexes?

Checking each completion naively by scanning the entire lesson list:

~~~java
for (Completion c : completions) {
    boolean found = lessons.stream()
            .anyMatch(l -> l.id().equals(c.lessonId()));
    // ...
}
~~~

Worst-case complexity can grow close to **O(L × C)** because each completion scans many lessons.

Building an index first with `Map<String, Lesson>` and looking up by key typically gives expected time around **O(L + C)**. This is a small example of how DOP chooses representations according to **actual access patterns**:

- Source data: lists of records cleanly represent lessons and completions.
- Intermediate data: `Map` and `Set` enable efficient key lookups.
- Output: a `List<Violation>` lets other layers present errors and decide acceptance/rejection.

This does not mean every system must build an in-RAM copy of all data. For large sets or continuous streams, checks typically combine database indexes, batching, and global keys.

### 10.1. Batching can miss global constraints

Suppose one million completions are split into 100 small batches. Each batch has no duplicate `(learnerId, lessonId)` pairs, yet the same key may appear across **two different batches**.

Therefore:

> "Every batch is valid" **does not imply** "the union of all batches is valid" when constraints span the entire dataset.

This can be addressed using a shared key index, unique constraints in the data store, sort-and-scan algorithms by key, or stateful global validators. Partitioning by an appropriate key also allows local checking within each partition, provided you prove the same key always routes to the same partition.

### 10.2. Connection to memory, batching, ECS, and SIMD

Not every constraint requires the same strategy:

- Local constraints such as `score` within bounds can be checked sequentially over numeric columns, suited for batching and sometimes SIMD.
- Uniqueness constraints typically need key lookup or sorting; performance depends on `HashSet`/`Map`, indexes, and locality.
- Referential constraints resemble joins or keyed table lookups.
- Aggregate constraints can use grouped accumulation or derived tables.
- In ECS, a system can check a rule over a group of components in batches; however, relationships across multiple entities still require query structures and shared data sources.

Data types and memory layouts **do not guarantee correctness on their own**. SoA, SIMD, or vectorization only help when constraints and data volumes actually fit them. Effectiveness should be measured via processing time, memory, indexing cost, allocations, and synchronization overhead.

## 11. Contract Decisions to Specify Explicitly

Before coding a validator, align on questions that directly affect outcomes:

| Decision | Example |
| --- | --- |
| Are comparison keys normalized? | Are `"java-1"` and `"JAVA-1"` the same lesson? |
| What is the uniqueness scope? | Unique by `lessonId`, by `(courseId, position)`, or by `(learnerId, lessonId)`? |
| How are missing references handled? | Reject, wait for delayed data, or use a fallback code? |
| Are duplicate records treated as retries? | Ignore after checking payload, return error, or create a new `attemptId`? |
| When do checks run? | On batch receipt, pre-write, inside transaction, or post-write? |
| Do deleted records affect history? | Block delete, cascade delete, or keep reference snapshots? |
| Do aggregate rules need immediate consistency? | Transactional sync or tolerate a few seconds of lag? |
| Who may mutate data? | Read-only records, dedicated service, DB transactions, which source of truth? |
| What does error info include? | Code, location, cause, remediation; avoid exposing sensitive data |

A contract document should express these choices as **verifiable rules**. Simply writing "data must be valid and non-duplicate" is not enough for two independent teams to implement identically.

## 12. Common Mistakes

**Confusing multi-field constraints with multi-record constraints.** `startAt < endAt` within one schedule is local; "no two schedules overlap" is inter-record. Distinguishing them correctly places logic in the right spot.

**Relying solely on types or constructors.** Static types and constructors protect an object's local contract. They cannot verify whether the lesson table has a referenced key or whether a completion was already saved by an earlier request.

**Checking duplicates only within the new batch.** A batch may have no internal duplicates yet collide with existing stored data. Enforcement at the authoritative data source is required.

**Checking then writing in two unsynchronized operations.** Two tasks can observe the same stale state. Use appropriate constraints and transactions to resolve contention.

**Storing multiple copies of the same fact without synchronization.** A progress counter can drift from completions. Compute derived state or maintain consistent update mechanisms.

**Keeping a constraint without explaining the duplicate policy.** "One completion per lesson" differs from "each attempt creates an attempt record." Choosing the wrong unique key loses valid data or permits unwanted data.

**Using nested loops for every relationship.** On large datasets, this is slow. Choose `Map`/`Set` indexes, database joins, or structures suited to actual load.

**Forgetting historical state.** A record may have been valid when created yet no longer fit a new rule. Design contract versioning, migration strategies, and historical data retention policies.

## 13. Applied Exercise: Validating Course Import Data

A system receives two collections:

~~~json
{
  "lessons": [
    {"id": "L1", "courseId": "C1", "position": 1},
    {"id": "L2", "courseId": "C1", "position": 2},
    {"id": "L3", "courseId": "C1", "position": 2}
  ],
  "completions": [
    {"learnerId": "U1", "lessonId": "L1", "completedAt": "2026-06-01T08:00:00Z", "score": 90},
    {"learnerId": "U1", "lessonId": "L1", "completedAt": "2026-06-01T08:30:00Z", "score": 95},
    {"learnerId": "U2", "lessonId": "L9", "completedAt": "2026-06-01T09:00:00Z", "score": 70}
  ]
}
~~~

**Tasks:**

1. Classify the rules: `position > 0`, `score` in `[0,100]`, unique `(courseId, position)`, existing `lessonId`, unique `(learnerId, lessonId)`.
2. Identify the violating records and their corresponding constraint levels.
3. Propose data structures for validating a batch of hundreds of thousands of records.
4. If the `completion` table already contains `(U1, L1)`, which condition must be protected when writing new data?
5. If rules change to allow unlimited retakes, how should the primary key and the "latest result" query change?

**Solution hints:**

- `position > 0` and the `score` range: local constraints. The remaining three rules span multiple records or tables.
- `L3` duplicates position 2 with `L2` in `C1`; `U1`'s second completion duplicates the key pair of the first completion; `U2` references `L9`, which is absent from the given lesson set.
- Use `Map<lessonId, Lesson>` and `Set<(courseId,position)>` for lessons; use `Set<(learnerId,lessonId)>` for completions. If data exceeds RAM capacity, rely on DB indexes, batching/sorting, or suitable temporary storage.
- Must check against **persisted** state and enforce a unique constraint in the DB so concurrent writes cannot break the rule.
- You can add `attemptId` to identify each attempt, storing `(learnerId, lessonId, attemptedAt, attemptId)`. To retrieve the latest attempt, define a deterministic ordering: sort by timestamp, paired with `attemptId` or a monotonic sequence number to break timestamp ties. Whether scores follow "latest" or "highest" policy must be stated separately.

### Extension exercise

Design a classroom booking system with record `Booking(roomId, start, end)`. Write the local constraint `start < end`; then build a function checking that bookings do not overlap within each room. Compare two approaches:

- Compare every pair of bookings using the overlap formula.
- Group by `roomId`, sort by `start`, then scan adjacent intervals to detect violations.

Analyze complexity: pairwise comparison can be `O(n²)`; grouping and sorting is typically around `O(n log n)`, while the post-sort scan is linear. Finally, explain why both approaches still require a transaction mechanism when **two booking requests arrive concurrently**.

## 14. Self-Check Questions

1. How does checking two fields in the same record differ from checking across two records?
2. Why cannot `record`, generics, or static types alone guarantee valid foreign keys?
3. When should you return a list of `Violation` items rather than throwing an exception on the first error?
4. Why does a `Set` check unique key pairs without scanning every pair of records?
5. Which duplicates can a batch validator miss compared to already-persisted data?
6. Why do `SELECT` followed by `INSERT` in two separate operations fail to guarantee uniqueness under concurrency?
7. When should you use `UNIQUE`, `FOREIGN KEY`, and `CHECK` in a database?
8. What risks come with storing derived counters, and how do you mitigate them?
9. Why does changing the requirement from "one completion" to "multiple attempts" require changing the data key?
10. How do memory locality, batching, and SIMD relate to validation performance, and why do they not replace a proper contract?

## 15. Summary

**Intra-record constraints** are conditions evaluable from the record itself: types, required presence, value ranges, and relationships between fields. **Inter-record constraints** are conditions requiring additional datasets or external state: uniqueness, references, ordering, aggregations, and consistency over time.

In Data Oriented Programming, represent data explicitly, validate along responsibility boundaries, use independent functions to verify relationships, choose `Map`/`Set`/indexes based on access patterns, and rely on databases and transactions to enforce conditions that must hold under concurrent access. **One valid record is not enough: the overall state must remain valid after every accepted operation.**
