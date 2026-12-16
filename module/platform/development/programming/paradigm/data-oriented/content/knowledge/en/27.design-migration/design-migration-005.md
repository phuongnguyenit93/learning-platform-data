# Converting Object Graphs into ID-Keyed Record Sets

A course-management application starts with directly linked Java objects:

```text
Course("DOP")
  ├── lessons[0] -> Lesson("Data Representation")
  ├── lessons[1] -> Lesson("Normalization")
  └── lessons[2] -> Lesson("Batch Processing")
                        |
                        └── prerequisites -> Lesson("Normalization")

Lesson("Normalization").course -------> Course("DOP")
Learner("An").enrollments[0].course -> Course("DOP")
Enrollment.learner ------------------> Learner("An")
```

This is an **object graph**: an object holds references to other objects, may contain reference cycles back to itself, and multiple places may point to **the exact same instance**. While convenient in object-oriented programming, problems gradually emerge:

- Unclear data boundaries: does passing a `Course` accidentally pull along every `Learner`?
- Serializing the object graph to JSON risks circular references or duplicated data.
- Mutating one object can affect distant callers through aliases invisible to the reader.
- Hard to separate frequently read fields from rarely used ones.
- Hard to scan millions of entities sequentially to exploit locality, batching, or SIMD.
- Hard to validate an immutable snapshot while objects are being mutated.
- Data is coupled to class layout, JVM identity, and process lifetime.

In **Data Oriented Programming (DOP)**, one option is migrating to **ID-keyed record sets**. Each entity is represented by a data record, relationships are represented by **IDs** or an edge table, and algorithms access data by key rather than traversing mutable pointers.

```text
courses:
  10 -> CourseRow(10, "DOP")

lessons:
  100 -> LessonRow(100, courseId=10, position=0, ...)
  101 -> LessonRow(101, courseId=10, position=1, ...)
  102 -> LessonRow(102, courseId=10, position=2, ...)

prerequisite edges:
  102 -> 101

learners:
  20 -> LearnerRow(20, "An")

enrollments:
  900 -> EnrollmentRow(900, learnerId=20, courseId=10, ...)
```

This lesson belongs to the **Design Migration** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will construct a safe migration workflow, distinguish **identity** from **value**, handle aliasing/cycles, missing data, ordering, constraints, versioning, and rollouts; then write a **standalone runnable Java 17** program demonstrating a conversion that does not mutate the source.

The goal is not to purge every object from Java or blindly replace databases with `Map`s. The goal is **clarifying relationships and ownership** so you can choose representations suited to queries, updates, and performance.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object identity**, **logical entity identity**, and **value equality**.
2. Identify aliases, reference cycles, directed edges, many-to-many relations, and subtrees in an object graph.
3. Choose **stable IDs with explicit identity domains** for entities and relationships.
4. Design immutable records, ID-keyed primary tables, and foreign-key references instead of direct pointers.
5. Convert one-to-many, many-to-many, ordered, and self-referential relationships into explicit data.
6. Preserve information about **ordering**, **missingness**, **variant types**, **versions**, and **shared references**.
7. Perform **two-pass or multi-phase** migrations: collect entities first, resolve/validate links afterward.
8. Reject duplicate IDs, dangling references, ownership mismatches, duplicate edges, and invalid cycles.
9. Write Java 17 using `IdentityHashMap`, `record`, `Map.copyOf`, `List.copyOf`, and cross-table validation.
10. Distinguish **in-memory record sets** from durable database transactions, read models, and event logs.
11. Choose how to update snapshots, derived indexes, and mutation boundaries after migration.
12. Plan strangler migrations, backfills, dual-read/shadow-compare, cutovers, and rollbacks.
13. Measure query/commit costs, locality, memory pressure, and impacts on SoA/ECS/batching/SIMD.
14. Test integrity and semantic equivalence rather than merely counting objects.

## 2. Why Are Object Graphs Hard to Flatten Directly?

In Java, a reference is an access path to **an object inside one JVM**. It is not a durable foreign key, not a global URI, and meaningless after a process restart.

Example:

```java
final class LegacyLesson {
    long id;
    String title;
    LegacyCourse course;
    List<LegacyLesson> prerequisites;
}
```

If two variables reference the same `LegacyLesson`, they can mutate **the same instance**:

```java
LegacyLesson a = someLesson;
LegacyLesson b = someLesson;

System.out.println(a == b); // true
```

Creating two independent records from `a` and `b` without an ID mapping can accidentally duplicate a single logical entity.

### 2.1. Phenomena That Must Be Classified

| Phenomenon | Example | Risk If Converted Wrong |
| --- | --- | --- |
| Shared reference / alias | Two enrollments pointing to the same `Course` | Produces two course records |
| Back-reference | `Lesson.course -> Course` | Infinite serialization loop |
| Graph cycle | A prerequisite B, B prerequisite A | Topological traversal gets stuck |
| Many-to-one | Many lessons belong to one course | Duplicates course per lesson |
| Many-to-many | Learners enrolled in many courses | Loses enrollment attributes |
| Ordered edges | `course.lessons[0..N]` | Lesson ordering is lost |
| Optional reference | `mentor == null` | Turns null into a fake ID |
| Polymorphism | `QuizLesson`/`VideoLesson` | Loses discriminator/fields |
| Identity collision | Two distinct objects sharing a legacy ID | Merges distinct entities |
| Hidden mutation | Updating `Course.title` via alias | Old snapshot record mutates |

**Understand the meaning of every edge.** Not every cycle in an object graph is an error: `Course -> Lesson -> Course` may simply be a back-reference. Yet `Lesson A -> prerequisite B -> prerequisite A` violates sequential learning rules.

## 3. Identity Is Not Equality

Three concepts:

**Object identity:** within one JVM, `a == b` checks whether two references point to the same instance.

**Value equality:** `a.equals(b)` checks equality per the type's implementation. Two records with identical fields are normally equal by value.

**Logical entity identity:** an ID defined by the business domain, e.g., course ID 10. Two distinct snapshot objects can represent **the same course across two versions**.

Example:

```java
record CourseRow(long id, String title) {}

CourseRow a = new CourseRow(10, "DOP");
CourseRow b = new CourseRow(10, "DOP");
CourseRow c = new CourseRow(10, "DOP - new");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
System.out.println(a.id() == c.id()); // true
```

`a` and `c` differ in content yet share logical identity `10`. **Never use whole-row `equals` to define "same entity,"** especially in upserts and versioning.

### 3.1. Why Not Use `System.identityHashCode` as an ID?

`System.identityHashCode(obj)` is a runtime identity hash, **neither guaranteed unique nor durable across restarts**. It is unfit as a primary key for databases or event streams.

Likewise, `obj.hashCode()`, memory addresses, array slots, or DFS traversal indices are not durable identifiers.

If legacy objects lack stable IDs, define an explicit ID-allocation strategy and **persist the `legacy identity → persistent ID` mapping** before cutover.

### 3.2. IDs Across Different Domains

You may have:

```text
CourseId=10
LessonId=10
LearnerId=10
```

These are three valid IDs if you **namespace by type**:

```text
courses[10]
lessons[10]
learners[10]
```

Never mix them in a single `Map<Long,Object>` without a discriminator or typed IDs. If IDs are global, design namespace uniqueness across the shared domain.

### 3.3. ID and Version Are Two Axes

An entity can have:

```text
Course(id=10, version=1, title="DOP")
Course(id=10, version=2, title="Advanced DOP")
```

`id` preserves logical identity; `version` identifies the snapshot/update point. Do not mint a new ID for every title edit if the domain considers it the same course.

## 4. Start from the Data Contract, Not Copy Mechanics

Before writing a converter, list:

- Which entities have independent lifecycles?
- Which data items are merely **values** embedded inside an entity?
- Which relations are owned by whom?
- Which edges are ordered?
- Which edges are optional?
- Can one entity be shared across multiple places?
- Are cycles allowed? If so, which cycles?
- Which IDs are already durable and which must be minted?
- Which cross-entity constraints are mandatory?
- Which fields change frequently vs. rarely?
- Which queries are needed post-migration?
- Must legacy data remain readable during transition?

### 4.1. Distinguish Entities from Value Objects

Example:

```text
Course:     entity with ID
Lesson:     entity with ID
Learner:    entity with ID
Enrollment: entity/edge with identity or composite key

Title:       value
Duration:    value
Money:       value with currency+amount
Coordinates: value
```

Not every value object needs an ID. A `Duration(minutes=30)` needs no separate table unless shared lifecycle or query/normalization requires it.

**Normalizing into record sets does not mean atomizing every primitive into its own row.**

### 4.2. Distinguish Composition from Reference

`Course.lessons` could mean:

- Course **owns** lessons and controls their lifecycle.
- Lessons exist independently and are **referenced** by courses.
- Courses and lessons link via a versioned/ordered membership table.

Each choice implies different cascade deletions, referential integrity, and queries. Never turn pointers into IDs and assume you know the lifecycle.

## 5. Choosing Representations for Three Relationship Types

### 5.1. One-to-Many

Graph:

```text
Course 10
  -> Lesson 100
  -> Lesson 101
```

A normalized option:

```text
courses:
  10 -> {title: "DOP"}

lessons:
  100 -> {courseId:10, position:0, title:"Data"}
  101 -> {courseId:10, position:1, title:"Normalization"}
```

Here, `courseId` on the lesson is the **source of ownership**. A course's lesson list is derived via an index/query. Avoid also storing `course.lessonIds` if it duplicates membership and creates two places to keep in sync.

### 5.2. Many-to-Many with Attributes

Graph:

```text
Learner 20 -> Course 10
Learner 21 -> Course 10
Learner 20 -> Course 30
```

Enrollment carries `completedUnits`, `createdAt`, and `status`:

```text
enrollments:
  900 -> {learnerId:20, courseId:10, completedUnits:1}
  901 -> {learnerId:21, courseId:10, completedUnits:0}
  902 -> {learnerId:20, courseId:30, completedUnits:4}
```

Because the relationship carries **its own data**, it becomes an explicit record rather than a plain `Set<Long>`.

If policy states "each learner enrolls at most once per course," enforce unique `(learnerId, courseId)` or a composite key. A separate `enrollmentId` helps if the record has its own lifecycle, event history, or external references.

### 5.3. Self-References and Multiple Edges

Prerequisites:

```text
Lesson 102 requires Lesson 101
Lesson 102 requires Lesson 100
```

Can be represented as:

```text
LessonRow(102, ..., prerequisiteIds=[101,100])
```

or as an edge table:

```text
prerequisite_edges:
  (lessonId=102, prerequisiteId=101)
  (lessonId=102, prerequisiteId=100)
```

For large edge counts, reverse lookups, or independent edge updates, an **edge table** is usually clearer. For a few fixed IDs inside an immutable row, `List<Long>` can be simple and sufficient.

**Do not choose layout before knowing query and mutation patterns.**

## 6. Ordering Does Not Automatically Live in IDs

A `List<Lesson>` carries display order:

```text
0: Concepts
1: Normalization
2: Batch
```

When converted into:

```text
Map<Long, LessonRow>
```

iteration order of `HashMap` or `Map.copyOf` is **not guaranteed** to match the old lesson order.

Persist explicit ordering data:

```text
LessonRow(id=100, courseId=10, position=0)
LessonRow(id=101, courseId=10, position=1)
LessonRow(id=102, courseId=10, position=2)
```

Then query:

```text
SELECT lessons WHERE courseId=10
ORDER BY position, id
```

### 6.1. Position Invariants

Depending on domain:

- Each course has contiguous positions `0` through `N-1`.
- No two lessons in the same course share a position.
- Reordering updates positions as one logical unit.
- Position is not a stable entity ID; reordering must not mint new entities.

Some systems use fractional `sortKey`s for mid-list inserts; contiguous integers are then unnecessary, though uniqueness/ordering/rebalancing rules must still be explicit.

### 6.2. Do Not Fabricate Order for Unordered Relations

A `Set<Prerequisite>` may promise no ordering. If deterministic output is required, sort prerequisite IDs according to display/canonicalization rules. Never claim that sorted order was an existing business order in the legacy graph.

## 7. Null, Missing, Unknown, and Defaults

In an object graph:

```java
lesson.mentor == null
```

could mean:

1. No mentor assigned.
2. Mentor not yet loaded (lazy).
3. Mentor deleted while the reference was left dangling.
4. Corrupted data.

Four cases require **different contracts**.

A representation might use:

```text
mentorId: Optional<Long>
```

or a sum type:

```text
MentorRef =
    Unassigned
  | Assigned(mentorId)
  | NotLoaded
  | InvalidLegacyReference(reason)
```

Never automatically map every `null` to `0` if ID `0` could carry another meaning or lack a contract.

### 7.1. Never Silently Turn Corrupted Data into Valid Defaults

Suppose a lesson has `course == null` even though a course is mandatory. If the converter silently assigns `courseId=1` to avoid errors, it has fabricated business data.

Pick an explicit policy:

- Reject the entire batch.
- Quarantine the item and log the reason.
- Repair per an audited, approved migration rule.
- Preserve raw legacy state for investigation.

**A good converter never invents relationships silently.**

## 8. Reference Cycles: Separate Graph Shape from Business Rules

Graph:

```text
Course -> Lesson -> Course
```

is a pointer cycle, yet represents a **completely valid** bidirectional ownership relationship.

Graph:

```text
Lesson A -> prerequisite B
Lesson B -> prerequisite A
```

is an **invalid prerequisite cycle** because neither lesson can be started first.

### 8.1. Two Kinds of Validation

**Structural validation:**

- Every foreign key points to an existing record.
- No duplicate IDs across two distinct legacy objects.
- Parent/child ownership matches.
- No duplicate relations when the contract is a set.

**Semantic validation:**

- No prerequisite cycles.
- Prerequisites belong to the same course if required by policy.
- Enrollment progress does not exceed lesson count.
- Course capacity is non-negative.
- Access/authorization rules hold.

Do not conflate the two. A self-reference can be valid in a social graph while forbidden in a prerequisite DAG.

### 8.2. Break Cycles with Identity Mapping, Not Blind Recursion

A converter written as:

```java
CourseRow convert(Course course) {
    return new CourseRow(
        convertAll(course.lessons)
    );
}

LessonRow convert(Lesson lesson) {
    return new LessonRow(
        convert(lesson.course)
    );
}
```

can recurse infinitely. A safer approach is **assigning/collecting node IDs first**, then building records containing those IDs without expanding nested objects.

## 9. Two-Pass and Multi-Phase Migration

A common graph algorithm:

**Pass 1 — Discover/register nodes**

```text
Legacy object --identity registry--> stable ID
```

- Traverse defined entry points.
- Record seen objects using `IdentityHashMap` or an identity-keyed structure.
- Verify no ID collision between two distinct objects in the same namespace.
- Persist mappings if minting new IDs.
- Do not expand endlessly across back-references outside the root boundary.

**Pass 2 — Materialize records/edges**

```text
Course object -> CourseRow
Lesson object -> LessonRow(courseId, position)
Enrollment object -> EnrollmentRow(learnerId, courseId)
```

- Replace object references with IDs.
- Never embed raw legacy objects in rows.
- Copy mutable values that must be preserved.
- Record explicit relationship ordering.

**Pass 3 — Validate graph**

- All referenced IDs exist.
- Ownership, positions, and uniqueness hold.
- Business rules hold.
- Zero cycles where a DAG is required.
- No input data silently dropped from the snapshot.

**Pass 4 — Publish**

Publish only a **complete snapshot** or commit an appropriate transaction. If validation fails, never expose half a record set as authoritative.

### 9.1. Why Resolve References After Collecting?

A lesson may reference a prerequisite that **appears later in the list**. If the converter demands that the prerequisite already exist as a row when processing the first lesson, it produces false errors.

Collecting identities/IDs first and validating edges afterward handles **forward references** without relying on input ordering.

### 9.2. Closed-World vs. Open-World

Converters must define **the valid source scope**.

**Closed-world snapshot:**

```text
Input = lists of courses and learners,
        all lessons inside courses,
        all enrollments inside learners.
```

If a prerequisite points to a lesson outside the input set, report a dangling reference.

**Open-world references:** a prerequisite may point to a lesson in another database. The record can retain an external key, provided there is a clear contract for resolution, availability, tenant boundaries, and consistency. Never treat an external key as a missing node to auto-create.

## 10. Record and Collection Immutability

Java 17 `record`s describe data cleanly, yet **do not automatically enforce deep immutability** on all components.

```java
record WrongRow(long id, List<Long> links) {}
```

Holding a mutable `ArrayList` directly lets callers mutate the list after publication.

Better:

```java
record LessonRow(
        long id,
        long courseId,
        int position,
        String title,
        List<Long> prerequisiteIds
) {
    LessonRow {
        prerequisiteIds = List.copyOf(
                prerequisiteIds
        );
    }
}
```

Here `Long` and `String` are immutable; the list is copied so it does not alias a mutable input collection.

### 10.1. `Map.copyOf` Is Also a Shallow Copy

If you have:

```java
Map<Long, double[]> columns;
```

`Map.copyOf(columns)` does not clone the `double[]` arrays. To preserve snapshots:

- Use immutable value records and immutable subcollections.
- Or defensively copy arrays.
- Or enforce an explicit ownership/borrow protocol with clear lifetimes.

**Data-oriented does not mean sharing mutable arrays without a contract.**

### 10.2. A Record Is Not a Database Row

A Java `record LessonRow` is an **in-memory value data carrier**. It does not automatically provide persistence, transactions, indexes, or database foreign-key constraints.

When deploying to an SQL or document store, define matching schemas, uniqueness, isolation, and migrations.

## 11. Data Normalization: Avoid Two Sources of Truth for One Relation

A design prone to drift:

```text
CourseRow:
  lessonIds=[100,101,102]

LessonRow 100:
  courseId=10

LessonRow 101:
  courseId=10

LessonRow 102:
  courseId=10
```

Both `CourseRow.lessonIds` and `LessonRow.courseId` store membership. If an update forgets one side, the two representations contradict each other.

A normalized model:

```text
CourseRow(id,title)
LessonRow(id,courseId,position,title,...)
```

`lessonsByCourse` is built as a **derived index**, not an independent source of truth:

```text
lessonsByCourse[10] = [100,101,102]
```

### 11.1. When Is Denormalization Justified?

If a dashboard reads `course.lessonIds` millions of times, storing a read projection can reduce joins. You then need:

- A maintenance owner.
- A rebuild mechanism.
- Versions/checkpoints.
- Checked invariants.
- A staleness/freshness policy.

Denormalization is a **managed trade-off**, never an excuse to drop validation.

## 12. Durable Identifiers and Minting New IDs

A legacy object might have only:

```text
Course("DOP")
```

with no `id`.

Options for assigning IDs:

**Derive from a truly immutable business key:** e.g., a canonical unique course code. Note that course titles often change and are rarely guaranteed unique.

**Generate UUID/ULID/surrogate sequence:** persist the mapping to the source object, external legacy key, or a contracted source fingerprint.

**Composite key:** e.g., `(tenantId, courseExternalCode)` when that pair is genuinely unique and durable.

### 12.1. Never Assign IDs from Traversal Order If Replay Is Needed

If on run 1:

```text
DFS visits A first -> id 1
DFS visits B next  -> id 2
```

and on run 2 root order changes:

```text
B -> id 1
A -> id 2
```

the system can corruptly merge data after retries or replays.

When minting new IDs, persist:

```text
legacySourceKey -> stableNewId
```

in a mapping store with uniqueness, idempotency, and transactions. Never keep only an `IdentityHashMap` in JVM memory and assume cross-restart migration is safe.

### 12.2. Tenant Scope and External IDs

`CourseId=10` of tenant A must never collide with `CourseId=10` of tenant B in shared storage.

Use a composite key:

```text
CourseKey(tenantId,courseId)
```

or a globally scoped ID with an explicit uniqueness/authorization contract.

**Never strip `tenantId` when flattening graphs to rows** merely because objects were previously segregated per tenant in memory.

## 13. Choose Indexes for the Queries You Must Serve

Given:

```text
courses:      Map<CourseId, CourseRow>
lessons:      Map<LessonId, LessonRow>
learners:     Map<LearnerId, LearnerRow>
enrollments:  Map<EnrollmentId, EnrollmentRow>
```

Point lookups by ID are straightforward:

```java
LessonRow lesson = snapshot.lessons().get(id);
```

Yet fetching all lessons for a course by scanning the whole map:

```text
scan all lessons -> filter courseId=10 -> sort position
```

costs \(O(N)\) for the scan plus sorting the matches.

A derived index:

```text
lessonsByCourse:
  10 -> [100,101,102]
  30 -> [200,201]
```

speeds up group reads. Still, indexes must be built from **the exact same snapshot** and published with the same version as rows to avoid dangling or stale references.

### 13.1. Suggested Index Table

| Query | Useful Key/Index | Trade-Off |
| --- | --- | --- |
| Lesson by ID | `lessonsById` | Hash map memory |
| Lessons by course/order | `(courseId,position)` | Update/reorder overhead |
| Enrollments by learner | `(learnerId,courseId)` | Duplicate/composite key policy |
| Enrollments by course | `(courseId,learnerId)` | Secondary index cost |
| Prerequisite dependents | `(prerequisiteId,lessonId)` | Inverse edge index |
| Full-text title search | Search index | Eventual consistency/versioning |
| Bulk hot-field scans | SoA columns | ID/slot mapping and copy cost |

Do not build every index upfront just because you can; measure query workloads and update/retention costs.

## 14. Separating Data and Behavior During Migration

In an object graph, objects may embed behavior:

```java
course.enroll(learner);
learner.complete(lesson);
lesson.unlock();
```

A record set holds only data:

```text
CourseRow
LessonRow
LearnerRow
EnrollmentRow
```

Algorithms and command handlers become standalone functions:

```text
validateEnrollment(command, snapshot)
applyEnrollment(command, snapshot) -> newSnapshot
calculateProgress(enrollment, lessons) -> result
selectAvailableLessons(learnerId, snapshot) -> IDs
```

### 14.1. Do Not Lose Invariants When Extracting Methods

If `course.enroll` previously guarded capacity via an internal lock, turning it into:

```java
Map<Id,EnrollmentRow> rows;
rows.put(id, new EnrollmentRow(...));
```

does not automatically protect concurrency. Invariants must live at **the mutation owner** and proper transaction/CAS boundaries.

### 14.2. Pure Transformations Do Not Replace Persistence

A function:

```text
Snapshot S -> Command C -> Snapshot S'
```

is easy to test. Yet surviving restarts still requires:

- Transactions.
- Version/conflict detection.
- Serialization/schema migration.
- Commit acknowledgments/idempotency.
- Outboxes for side effects.

Separating behavior from data clarifies boundaries; it does not replace storage guarantees.

## 15. Java 17 Example Architecture

We pick a minimal legacy graph that exercises key edge cases:

```text
LegacyCourse 10
  lessons: LegacyLesson 100, LegacyLesson 101
      each lesson.course -> Course 10
      lesson 101.prerequisites -> Lesson 100

LegacyLearner 20
  enrollments: LegacyEnrollment 900
      enrollment.learner -> Learner 20
      enrollment.course -> Course 10
```

After conversion:

```text
CourseRow(10,"DOP")
LessonRow(100,10,position=0,"Data Representation",[])
LessonRow(101,10,position=1,"Normalization",[100])
LearnerRow(20,"An")
EnrollmentRow(900,20,10,completedUnits=1)
```

**Example invariants:**

1. Positive IDs, unique **within each record set**.
2. Same ID across two distinct legacy object identities is a conflict.
3. `Lesson.course` must match the owning course's identity in the source list.
4. Lesson positions within each course must be contiguous `0..N-1`.
5. Every prerequisite must exist, differ from itself, and belong to the same course.
6. The prerequisite graph must be a DAG (no cycles).
7. Enrollments must point to existing learners/courses; no duplicate `(learnerId, courseId)`.
8. `completedUnits` lies in `0..numberOfLessons` for the course.
9. The snapshot contains only immutable records/collections and retains zero references to the legacy graph.
10. Lesson lists are queried by `position`, never by `Map` iteration order.

**Scope:** single-JVM in-memory example; no database transactions or cross-restart ID management. Several constraints are **illustrative policies**, not mandatory DOP rules for every application.

## 16. Java 17: Converting an Object Graph into ID-Keyed Record Sets

**`ObjectGraphToRecordsDemo.java`** uses legacy objects containing **back-references that form pointer-level cycles**. It outputs:

```text
Snapshot {
  courses:     Map<Long, CourseRow>
  lessons:     Map<Long, LessonRow>
  learners:    Map<Long, LearnerRow>
  enrollments: Map<Long, EnrollmentRow>
}
```

Input data must be **a stable graph throughout conversion**. If another thread mutates `lessons` or `enrollments`, you need locking, source snapshots, or a version/retry protocol. This program does not itself take a consistent cut of a concurrently mutated object graph.

It uses:

- `IdentityHashMap` to track **the same Java instance** and bind its ID.
- `Map<Long,T>` to detect **two distinct instances sharing an ID**.
- Foreign keys `courseId`, `learnerId`, `prerequisiteIds`.
- `LessonRow.position` to preserve lesson order within a course.
- `record`, `Map.copyOf`, `List.copyOf` so outputs do not alias mutable legacy lists.
- A full-snapshot validation step after materialization.
- Kahn topological traversal to detect **prerequisite cycles** without recursion.
- Negative test cases proving the converter **rejects corrupted input** rather than silently patching it.

### 16.1. Complete Program

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ObjectGraphToRecordsDemo {
    private ObjectGraphToRecordsDemo() {}

    // Legacy object graph: mutable references.
    static final class LegacyCourse {
        final long id;
        String title;
        final List<LegacyLesson> lessons =
                new ArrayList<>();

        LegacyCourse(long id, String title) {
            this.id = id;
            this.title = title;
        }
    }

    static final class LegacyLesson {
        final long id;
        String title;
        LegacyCourse course;
        final List<LegacyLesson> prerequisites =
                new ArrayList<>();

        LegacyLesson(
                long id, String title, LegacyCourse course
        ) {
            this.id = id;
            this.title = title;
            this.course = course;
        }
    }

    static final class LegacyLearner {
        final long id;
        String name;
        final List<LegacyEnrollment> enrollments =
                new ArrayList<>();

        LegacyLearner(long id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    static final class LegacyEnrollment {
        final long id;
        LegacyLearner learner;
        LegacyCourse course;
        int completedUnits;

        LegacyEnrollment(
                long id,
                LegacyLearner learner,
                LegacyCourse course,
                int completedUnits
        ) {
            this.id = id;
            this.learner = learner;
            this.course = course;
            this.completedUnits = completedUnits;
        }
    }

    private static void require(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    private static String validName(
            String value, String field
    ) {
        require(
                value != null && !value.isBlank(),
                field + " must not be blank"
        );
        return value;
    }

    // New representation: immutable values and IDs.
    public record CourseRow(long id, String title) {
        public CourseRow {
            require(id > 0, "Course ID must be positive");
            title = validName(title, "title");
        }
    }

    public record LessonRow(
            long id,
            long courseId,
            int position,
            String title,
            List<Long> prerequisiteIds
    ) {
        public LessonRow {
            require(
                    id > 0 && courseId > 0 && position >= 0,
                    "Invalid lesson ID/position"
            );
            title = validName(title, "lesson title");
            prerequisiteIds = List.copyOf(
                    Objects.requireNonNull(
                            prerequisiteIds
                    )
            );
        }
    }

    public record LearnerRow(long id, String name) {
        public LearnerRow {
            require(id > 0, "Learner ID must be positive");
            name = validName(name, "learner name");
        }
    }

    public record EnrollmentRow(
            long id,
            long learnerId,
            long courseId,
            int completedUnits
    ) {
        public EnrollmentRow {
            require(
                    id > 0 && learnerId > 0
                            && courseId > 0
                            && completedUnits >= 0,
                    "Invalid enrollment"
            );
        }
    }

    private record EnrollmentPair(
            long learnerId, long courseId
    ) {}

    public record Snapshot(
            Map<Long, CourseRow> courses,
            Map<Long, LessonRow> lessons,
            Map<Long, LearnerRow> learners,
            Map<Long, EnrollmentRow> enrollments
    ) {
        public Snapshot {
            courses = Map.copyOf(
                    Objects.requireNonNull(courses)
            );
            lessons = Map.copyOf(
                    Objects.requireNonNull(lessons)
            );
            learners = Map.copyOf(
                    Objects.requireNonNull(learners)
            );
            enrollments = Map.copyOf(
                    Objects.requireNonNull(enrollments)
            );

            // Publish only a validated snapshot.
            validateAll(
                    courses, lessons, learners, enrollments
            );
        }
    }

    // Identity registry for a single entity type.
    // IdentityHashMap uses == rather than equals().
    private static final class IdentityRegistry<T> {
        private final IdentityHashMap<T, Long> byObject =
                new IdentityHashMap<>();

        private final Map<Long, T> byId = new HashMap<>();

        long bind(T object, long id, String kind) {
            require(object != null, kind + " null");
            require(id > 0, kind + " non-positive ID");

            Long previousId = byObject.get(object);
            if (previousId != null) {
                require(
                        previousId.longValue() == id,
                        kind + " object changed ID"
                );
            }

            T previousObject = byId.get(id);
            if (previousObject != null) {
                require(
                        previousObject == object,
                        kind + " duplicate ID across 2 objects: "
                                + id
                );
            }

            byObject.put(object, id);
            byId.put(id, object);
            return id;
        }
    }

    public static Snapshot convert(
            List<LegacyCourse> courseRoots,
            List<LegacyLearner> learnerRoots
    ) {
        Objects.requireNonNull(courseRoots);
        Objects.requireNonNull(learnerRoots);

        IdentityRegistry<LegacyCourse> courseIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyLesson> lessonIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyLearner> learnerIds =
                new IdentityRegistry<>();
        IdentityRegistry<LegacyEnrollment> enrollmentIds =
                new IdentityRegistry<>();

        Map<Long, CourseRow> courses =
                new HashMap<>();
        Map<Long, LessonRow> lessons =
                new HashMap<>();
        Map<Long, LearnerRow> learners =
                new HashMap<>();
        Map<Long, EnrollmentRow> enrollments =
                new HashMap<>();

        // Phase A: register root identities first.
        for (LegacyCourse course : courseRoots) {
            require(course != null, "Course root null");
            courseIds.bind(
                    course, course.id, "Course"
            );
        }

        for (LegacyLearner learner : learnerRoots) {
            require(learner != null, "Learner root null");
            learnerIds.bind(
                    learner, learner.id, "Learner"
            );
        }

        // Phase B: materialize courses and lessons.
        for (LegacyCourse course : courseRoots) {
            CourseRow row = new CourseRow(
                    course.id, course.title
            );

            CourseRow old = courses.putIfAbsent(
                    course.id, row
            );

            if (old != null) {
                // Same instance repeated in roots
                // is processed once.
                continue;
            }

            for (int position = 0;
                    position < course.lessons.size();
                    position++) {
                LegacyLesson lesson =
                        course.lessons.get(position);

                require(
                        lesson != null,
                        "Null lesson inside course"
                );
                require(
                        lesson.course == course,
                        "Lesson owner identity mismatch"
                );

                lessonIds.bind(
                        lesson, lesson.id, "Lesson"
                );

                List<Long> prerequisiteIds =
                        new ArrayList<>();

                for (LegacyLesson prerequisite
                        : lesson.prerequisites) {
                    require(
                            prerequisite != null,
                            "Null prerequisite"
                    );

                    // May point to a lesson encountered
                    // LATER in courseRoots.
                    lessonIds.bind(
                            prerequisite,
                            prerequisite.id,
                            "Prerequisite lesson"
                    );

                    prerequisiteIds.add(
                            prerequisite.id
                    );
                }

                LessonRow lessonRow = new LessonRow(
                        lesson.id,
                        course.id,
                        position,
                        lesson.title,
                        prerequisiteIds
                );

                require(
                        lessons.putIfAbsent(
                                lesson.id, lessonRow
                        ) == null,
                        "Lesson appeared multiple times: "
                                + lesson.id
                );
            }
        }

        // Phase C: materialize learners/enrollments.
        for (LegacyLearner learner : learnerRoots) {
            LearnerRow row = new LearnerRow(
                    learner.id, learner.name
            );

            if (learners.putIfAbsent(
                    learner.id, row
            ) != null) {
                continue;
            }

            for (LegacyEnrollment enrollment
                    : learner.enrollments) {
                require(
                        enrollment != null,
                        "Null enrollment"
                );

                require(
                        enrollment.learner == learner,
                        "Wrong enrollment learner owner"
                );

                enrollmentIds.bind(
                        enrollment, enrollment.id,
                        "Enrollment"
                );

                require(
                        enrollment.course != null,
                        "Null enrollment course"
                );

                courseIds.bind(
                        enrollment.course,
                        enrollment.course.id,
                        "Referenced course"
                );

                EnrollmentRow enrollmentRow =
                        new EnrollmentRow(
                                enrollment.id,
                                learner.id,
                                enrollment.course.id,
                                enrollment.completedUnits
                        );

                require(
                        enrollments.putIfAbsent(
                                enrollment.id,
                                enrollmentRow
                        ) == null,
                        "Duplicate enrollment ID"
                );
            }
        }

        // Phase D: resolve all edges and validate
        // constraints after collecting all records.
        return new Snapshot(
                courses, lessons,
                learners, enrollments
        );
    }

    private static void validateAll(
            Map<Long, CourseRow> courses,
            Map<Long, LessonRow> lessons,
            Map<Long, LearnerRow> learners,
            Map<Long, EnrollmentRow> enrollments
    ) {
        for (Map.Entry<Long, CourseRow> e
                : courses.entrySet()) {
            require(
                    e.getKey() == e.getValue().id(),
                    "Course map key does not match ID"
            );
        }

        for (Map.Entry<Long, LearnerRow> e
                : learners.entrySet()) {
            require(
                    e.getKey() == e.getValue().id(),
                    "Learner map key does not match ID"
            );
        }

        // Each course has contiguous positions 0..N-1.
        Map<Long, Set<Integer>> positions =
                new HashMap<>();

        for (Map.Entry<Long, LessonRow> entry
                : lessons.entrySet()) {
            LessonRow row = entry.getValue();

            require(
                    entry.getKey() == row.id(),
                    "Lesson map key does not match ID"
            );
            require(
                    courses.containsKey(row.courseId()),
                    "Lesson points to nonexistent course"
            );

            boolean uniquePosition =
                    positions.computeIfAbsent(
                            row.courseId(),
                            ignored -> new HashSet<>()
                    ).add(row.position());

            require(
                    uniquePosition,
                    "Duplicate position in course"
            );

            Set<Long> uniquePrerequisites =
                    new HashSet<>();

            for (long prerequisiteId
                    : row.prerequisiteIds()) {
                require(
                        uniquePrerequisites.add(
                                prerequisiteId
                        ),
                        "Duplicate prerequisite"
                );
                require(
                        prerequisiteId != row.id(),
                        "Lesson self-prerequisite"
                );

                LessonRow prerequisite =
                        lessons.get(prerequisiteId);

                require(
                        prerequisite != null,
                        "Dangling prerequisite ID"
                );
                require(
                        prerequisite.courseId()
                                == row.courseId(),
                        "Cross-course prerequisite "
                                + "not allowed"
                );
            }
        }

        for (Map.Entry<Long, Set<Integer>> entry
                : positions.entrySet()) {
            Set<Integer> values = entry.getValue();

            for (int i = 0; i < values.size(); i++) {
                require(
                        values.contains(i),
                        "Non-contiguous position"
                );
            }
        }

        // Detect DAG violation via Kahn's algorithm, O(V+E).
        Map<Long, Integer> remainingPrerequisites =
                new HashMap<>();
        Map<Long, List<Long>> dependents =
                new HashMap<>();

        for (LessonRow row : lessons.values()) {
            remainingPrerequisites.put(
                    row.id(),
                    row.prerequisiteIds().size()
            );

            for (long prerequisiteId
                    : row.prerequisiteIds()) {
                dependents.computeIfAbsent(
                        prerequisiteId,
                        ignored -> new ArrayList<>()
                ).add(row.id());
            }
        }

        Deque<Long> ready = new ArrayDeque<>();

        for (Map.Entry<Long, Integer> entry
                : remainingPrerequisites.entrySet()) {
            if (entry.getValue() == 0) {
                ready.addLast(entry.getKey());
            }
        }

        int visited = 0;

        while (!ready.isEmpty()) {
            long completed = ready.removeFirst();
            visited++;

            for (long dependent
                    : dependents.getOrDefault(
                            completed, List.of()
                    )) {
                int next =
                        remainingPrerequisites.get(dependent)
                                - 1;

                remainingPrerequisites.put(
                        dependent, next
                );

                if (next == 0) {
                    ready.addLast(dependent);
                }
            }
        }

        require(
                visited == lessons.size(),
                "Prerequisite graph contains a cycle"
        );

        Map<Long, Integer> courseLessonCounts =
                new HashMap<>();

        for (LessonRow lesson : lessons.values()) {
            courseLessonCounts.merge(
                    lesson.courseId(),
                    1,
                    Math::addExact
            );
        }

        Set<EnrollmentPair> enrollmentPairs =
                new HashSet<>();

        for (Map.Entry<Long, EnrollmentRow> entry
                : enrollments.entrySet()) {
            EnrollmentRow row = entry.getValue();

            require(
                    entry.getKey() == row.id(),
                    "Enrollment map key does not match ID"
            );
            require(
                    learners.containsKey(
                            row.learnerId()
                    ),
                    "Enrollment learner does not exist"
            );
            require(
                    courses.containsKey(
                            row.courseId()
                    ),
                    "Enrollment course does not exist"
            );
            require(
                    enrollmentPairs.add(
                            new EnrollmentPair(
                                    row.learnerId(),
                                    row.courseId()
                            )
                    ),
                    "Duplicate learner-course enrollment"
            );
            require(
                    row.completedUnits()
                            <= courseLessonCounts
                                    .getOrDefault(
                                            row.courseId(), 0
                                    ),
                    "Progress exceeds lesson count"
            );
        }
    }

    public static List<LessonRow> orderedLessons(
            Snapshot snapshot, long courseId
    ) {
        Objects.requireNonNull(snapshot);
        require(
                snapshot.courses().containsKey(courseId),
                "Course does not exist"
        );

        List<LessonRow> result = new ArrayList<>();

        for (LessonRow row
                : snapshot.lessons().values()) {
            if (row.courseId() == courseId) {
                result.add(row);
            }
        }

        result.sort(
                Comparator.comparingInt(
                        LessonRow::position
                ).thenComparingLong(LessonRow::id)
        );

        return List.copyOf(result);
    }

    public static List<EnrollmentRow> enrollmentsFor(
            Snapshot snapshot, long learnerId
    ) {
        Objects.requireNonNull(snapshot);
        require(
                snapshot.learners().containsKey(
                        learnerId
                ),
                "Learner does not exist"
        );

        List<EnrollmentRow> result =
                new ArrayList<>();

        for (EnrollmentRow row
                : snapshot.enrollments().values()) {
            if (row.learnerId() == learnerId) {
                result.add(row);
            }
        }

        result.sort(
                Comparator.comparingLong(
                        EnrollmentRow::id
                )
        );

        return List.copyOf(result);
    }

    private static void expectInvalid(
            Runnable operation
    ) {
        boolean rejected = false;

        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Invalid data must be rejected"
            );
        }
    }

    public static void main(String[] args) {
        LegacyCourse course =
                new LegacyCourse(10, "DOP");

        LegacyLesson first =
                new LegacyLesson(
                        100, "Data Representation", course
                );
        LegacyLesson second =
                new LegacyLesson(
                        101, "Normalization", course
                );

        second.prerequisites.add(first);
        course.lessons.add(first);
        course.lessons.add(second);

        LegacyLearner learner =
                new LegacyLearner(20, "An");

        LegacyEnrollment enrollment =
                new LegacyEnrollment(
                        900, learner, course, 1
                );
        learner.enrollments.add(enrollment);

        // Object graph has cycles via back-references:
        // course -> lesson -> course.
        require(
                course.lessons.get(0).course
                        == course,
                "Wrong legacy back-reference"
        );
        require(
                learner.enrollments.get(0).learner
                        == learner,
                "Wrong legacy enrollment back-ref"
        );

        Snapshot result = convert(
                List.of(course),
                List.of(learner)
        );

        require(
                result.courses().size() == 1,
                "Course duplicated"
        );
        require(
                result.lessons().size() == 2
                        && result.enrollments().size() == 1,
                "Wrong record counts"
        );

        List<LessonRow> ordered =
                orderedLessons(result, 10L);

        require(
                ordered.size() == 2
                        && ordered.get(0).id() == 100L
                        && ordered.get(1).id() == 101L,
                "Lesson order lost"
        );

        require(
                result.lessons().get(101L)
                        .prerequisiteIds()
                        .equals(List.of(100L)),
                "Prerequisite relation lost"
        );

        require(
                enrollmentsFor(result, 20L)
                        .get(0).courseId() == 10L,
                "Wrong course reference"
        );

        // Same logical ID across two distinct objects:
        // must not silently merge.
        LegacyCourse duplicate =
                new LegacyCourse(10, "Other course");

        expectInvalid(() -> convert(
                List.of(course, duplicate),
                List.of(learner)
        ));

        // Reference to a lesson outside all course roots.
        LegacyLesson ghost =
                new LegacyLesson(
                        999, "Ghost lesson", course
                );
        second.prerequisites.add(ghost);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        second.prerequisites.remove(ghost);

        // Semantic cycle: first -> second -> first.
        first.prerequisites.add(second);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        first.prerequisites.remove(second);

        // Two enrollments with different IDs for the same
        // learner-course violate domain rule.
        LegacyEnrollment duplicatePair =
                new LegacyEnrollment(
                        901, learner, course, 0
                );
        learner.enrollments.add(duplicatePair);

        expectInvalid(() -> convert(
                List.of(course),
                List.of(learner)
        ));

        learner.enrollments.remove(duplicatePair);

        // Mutating legacy graph after conversion must not
        // alter exported immutable records.
        course.title = "Edited after migration";
        first.title = "Edited legacy";

        require(
                result.courses().get(10L).title()
                        .equals("DOP"),
                "Snapshot mutated via legacy alias"
        );

        require(
                result.lessons().get(100L).title()
                        .equals("Data Representation"),
                "Lesson row mutated via alias"
        );

        System.out.println(
                "Courses=" + result.courses().size()
                + ", lessons=" + result.lessons().size()
                + ", enrollments="
                + result.enrollments().size()
        );
        System.out.println(
                "Ordered lessons=" + ordered
        );
        System.out.println(
                "Enrollment query="
                        + enrollmentsFor(result, 20L)
        );
        System.out.println(
                "Dangling, duplicate and cycle: rejected"
        );
        System.out.println(
                "Immutable ID-keyed snapshot: passed"
        );
    }
}
```

### 16.2. How to Run

```bash
javac ObjectGraphToRecordsDemo.java
java ObjectGraphToRecordsDemo
```

Expected output looks like:

```text
Courses=1, lessons=2, enrollments=1
Ordered lessons=[LessonRow[...], LessonRow[...]]
Enrollment query=[EnrollmentRow[...]]
Dangling, duplicate and cycle: rejected
Immutable ID-keyed snapshot: passed
```

The `...` placeholders represent field values printed by Java's `record.toString()`; this is **illustrative output**, not a captured runtime transcript.

### 16.3. Why Use `IdentityHashMap`?

A `HashMap<LegacyCourse,Long>` relies on legacy `equals/hashCode`. In an ORM or domain model, `equals` might be based on ID or fields, allowing two separate instances to compare equal.

Migration must distinguish:

```text
object X == object Y?
```

from:

```text
object X.id == object Y.id?
```

Therefore:

```text
IdentityHashMap<object, ID>
Map<ID, object>
```

enforces both invariants:

- **One object** cannot change ID mid-migration.
- **One ID** cannot map to two distinct objects when snapshot policy expects canonical instances.

Note: if a legacy ORM legitimately produces **two detached instances representing the same entity ID**, the rule "two objects sharing an ID is a conflict" may be too strict. In that case, canonicalize/merge by version and provenance rather than arbitrarily picking whichever comes second.

### 16.4. Why Not Embed `Course` Inside `LessonRow`?

Old graph:

```text
Lesson.course -> Course
```

becomes:

```text
LessonRow.courseId -> CourseRow.id
```

The record no longer holds direct links to mutable `LegacyCourse`. Querying a lesson's course becomes:

```java
LessonRow lesson = snapshot.lessons().get(101L);

CourseRow course = snapshot.courses().get(
        lesson.courseId()
);
```

Each reference resolves against **the chosen snapshot**. Mixing snapshots across versions can produce fractured reports; APIs should pass a single snapshot handle or properly scoped transaction.

### 16.5. Why Validate After Materializing?

`Lesson 101` may reference `Lesson 100` before `Lesson 100` has been visited. If the converter requires dependencies to exist at every intermediate step, it can fail on valid input orders.

After collecting all rows, the validator checks:

```text
prerequisiteId -> lessons.containsKey(id)
```

This resolves forward references cleanly without retaining graph pointers in outputs.

### 16.6. Why Reject Prerequisite Cycles but Not Back-References?

`Course -> Lesson -> Course` is how legacy objects express bidirectional ownership. Once converted to `LessonRow.courseId`, no object cycle remains in the output.

`Lesson A requires B` and `Lesson B requires A` is a **domain semantic violation** in this example. Kahn's traversal checks only the prerequisite graph, never confusing it with valid back-references.

### 16.7. Why Are `List.copyOf` and `Map.copyOf` Sufficient Here?

All keys are `Long`; row values hold primitives, `String`, and copied `List<Long>`. Neither mutable arrays nor mutable legacy objects reside in the snapshot.

If you add `byte[]`, `Map<String,Object>` with mutable values, `ByteBuffer`, or lists of objects with setters, re-evaluate deep immutability and ownership.

### 16.8. Example Performance Is Not a Production Benchmark

This converter uses `HashMap`, `IdentityHashMap`, `ArrayList`, full-snapshot validation, and query-time sorting. Dependency/prerequisite validation runs in roughly \(O(V+E)\) ignoring hash/map resizing details, while querying a course's lessons scans the whole map.

For large datasets, consider indexes and presized allocations, or use a database, query engine, or SoA. **Get the data right first; optimize traversal after measuring.**

## 17. A Corresponding SQL Schema

When persisting the record set into relational tables in PostgreSQL:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
        CHECK (length(trim(title)) > 0)
);

CREATE TABLE lessons (
    lesson_id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    position INTEGER NOT NULL
        CHECK (position >= 0),
    title TEXT NOT NULL
        CHECK (length(trim(title)) > 0),
    UNIQUE (course_id, position)
);

CREATE TABLE lesson_prerequisites (
    lesson_id BIGINT NOT NULL
        REFERENCES lessons(lesson_id),
    prerequisite_id BIGINT NOT NULL
        REFERENCES lessons(lesson_id),
    PRIMARY KEY (lesson_id, prerequisite_id),
    CHECK (lesson_id <> prerequisite_id)
);

CREATE TABLE learners (
    learner_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
        CHECK (length(trim(name)) > 0)
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL
        REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    completed_units INTEGER NOT NULL
        CHECK (completed_units >= 0),
    UNIQUE (learner_id, course_id)
);

CREATE INDEX lessons_by_course_position
    ON lessons(course_id, position);

CREATE INDEX enrollments_by_course
    ON enrollments(course_id, learner_id);

CREATE INDEX prerequisites_by_target
    ON lesson_prerequisites(
        prerequisite_id, lesson_id
    );
```

**This is an illustrative schema.** It enforces most referential integrity and uniqueness rules, yet **does not enforce**:

- Prerequisite edges belonging to **the same course**.
- Acyclicity of the prerequisite graph.
- `completed_units <= COUNT(lessons in course)`.
- Contiguous position invariants after reorders.
- Tenant isolation if sharing a database.
- Cascade/restrict deletion policies.

Those invariants require transactions, triggers, stored procedures, ownership locks, or a different schema design depending on requirements.

### 17.1. `CHECK` Does Not Replace Full Graph Validation

A constraint such as:

```sql
CHECK (lesson_id <> prerequisite_id)
```

prevents only **self-edges**, not longer cycles:

```text
100 -> 101
101 -> 102
102 -> 100
```

To enforce DAG invariants under concurrent writes, path checking and new-edge insertion must be **serialized/transactionally coordinated**; a pre-insert check under weak isolation can race.

### 17.2. Never Insert Strictly in Arbitrary Object Traversal Order

When tables have foreign keys, staging/imports generally must follow dependency order:

```text
courses + learners
        |
        v
lessons + enrollments
        |
        v
lesson_prerequisites
```

or use appropriate database deferrable constraints/transactions. You cannot insert a prerequisite edge pointing to a nonexistent lesson and expect foreign keys to ignore it.

### 17.3. ID Mapping Table When Legacy Lacks Durable Keys

A possible table:

```sql
CREATE TABLE migration_id_map (
    source_system TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    legacy_key TEXT NOT NULL,
    new_id BIGINT NOT NULL,
    PRIMARY KEY (
        source_system, entity_type, legacy_key
    ),
    UNIQUE (entity_type, new_id)
);
```

Use this pattern only if `legacy_key` is genuinely stable and unique within the stated scope. Otherwise, build another source-identification method, perhaps anchored on database primary keys or migration provenance.

**Having a mapping table does not make identity correct** if `legacy_key` is generated from a non-unique hash.

## 18. Reconciling Old and New Data

A migration cannot be declared successful merely because row count equals object count.

Compare:

```text
courses:
  distinct ID count
  title per ID
  lesson count per course

lessons:
  courseId owner
  position/order
  title
  prerequisite ID sets
  DAG/cross-course rules

learners:
  identity and profile fields to preserve

enrollments:
  ID
  learnerId/courseId pair
  progress
  no dropped or duplicated records
```

### 18.1. Canonical Comparison

Legacy object graphs may traverse in a different order than record maps. Before comparing:

1. Convert each entity into a canonical tuple of ID and meaningful fields.
2. Sort by ID.
3. For ordered relations, compare exact order/position.
4. For set relations, sort IDs before comparing or use set semantics.
5. Normalize nulls/optionals per approved schema.
6. For floating-point numbers, define bitwise or tolerance rules.
7. Compare directly or hash canonical bytes **alongside a diffing strategy**.

### 18.2. Never Compare Memory Addresses or `toString()`

Default `Object.toString()` can embed identity hash codes; `HashMap.toString()` makes no ordering guarantees for canonical bytes. Neither is a stable business comparison source.

### 18.3. Distinguish Data Loss from Intentional Changes

Suppose migration drops `legacyDebugFlag`, which was only an internal cache field. If the contract permits dropping it, the diff is not necessarily a bug.

Yet losing a prerequisite relationship because a converter filtered nulls wrong is a **migration defect**. Categorize every field as preserved, transformed, deprecated, or quarantined.

## 19. Mutations After Moving to Record Sets

With immutable rows, updating a title does not mutate in place:

```java
CourseRow old = snapshot.courses().get(courseId);
CourseRow changed = new CourseRow(
        old.id(), "Advanced DOP"
);
```

Then build/publish a new snapshot or commit a transaction containing the new row.

### 19.1. Must We Copy the Entire Map on Every Update?

Not necessarily. Depending on scale:

- **Small / read-heavy:** simple copy-on-write immutable map/snapshot.
- **Many entities / write-heavy:** persistent collections or chunk-level copy-on-write.
- **Database:** update one row inside a transaction, using MVCC/read snapshots.
- **ECS:** update chunks per phase/ownership, then publish.
- **Log/event sourcing:** append events, projectors update representations.

DOP does not force copying every record in the system every time one title changes.

### 19.2. Atomic Updates When Changing Membership and Order

Moving a lesson to another course may require updating:

```text
Lesson.courseId
Lesson.position
positions of other lessons in old/new courses
derived indexes
```

within **one transaction/snapshot boundary**. If `courseId` updates first and `position` updates later, readers can observe duplicate or missing positions.

### 19.3. Optimistic Concurrency and Versions

A database row can carry a `version`:

```sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
```

Add a `version` column and matching schema if using this SQL; this is an **extension pattern**, not executable verbatim on the illustrative schema above. If zero rows update, treat it as a conflict or missing row and retry or error per contract.

If an invariant spans multiple tables, a `CourseRow` version **suffices only** when every related mutation coordinates through that same version/owner.

## 20. Transactional Limits When Data Spreads Across Stores

The old object graph may have lived inside one JVM under one shared lock. After migration, records might live across:

```text
courses -> SQL
lessons -> SQL
enrollments -> SQL
analytics -> Redis/search index
```

No single graph lock protects everything anymore. Clarify:

- What is the source of truth?
- Which changes belong in one transaction?
- What is the projection/cache freshness policy?
- Which event ID/idempotency rules govern replay?
- Do readers need a consistent snapshot across multiple datasets?

### 20.1. Dual Writes Are a Failure Window

Example:

```text
1. Update courses SQL
2. Update search index
```

Crashing between steps leaves the search index stale. Reversing the order does not create atomicity.

For asynchronous projections, write source updates + an outbox event **in the same SQL transaction**, then relay events after commit. Consumers must deduplicate because relays can redeliver.

### 20.2. Do Not Confuse ID Mapping with Exactly-Once Migration

An ID mapping table stops retries from minting new IDs. Yet if a retry also sends emails, increments counters, or updates external indexes outside the transaction, idempotency per logical operation is still required.

**Correct ID migration does not mean every side effect executes only once.**

## 21. Is Rehydrating the Object Graph Necessary?

Legacy components may accept only `LegacyCourse` with lesson pointers. You may need an **adapter**:

```text
Record snapshot
      |
      v
Rehydrate legacy graph for compatibility
      |
      v
Old API
```

Do not rebuild nested objects naively:

```text
every Lesson constructs a fresh Course
```

because shared identity is lost.

### 21.1. Two-Pass Rehydration

**Pass 1:** instantiate **exactly one object** per ID:

```text
courseObjects[id]
lessonObjects[id]
learnerObjects[id]
enrollmentObjects[id]
```

**Pass 2:** wire references:

```text
lesson.course = courseObjects[courseId]
lesson.prerequisites = lessonObjects[ids]
enrollment.learner = learnerObjects[learnerId]
enrollment.course = courseObjects[courseId]
```

Now every reference with the same ID points to **one canonical instance inside the adapter graph**.

### 21.2. Adapters Must Not Become Uncontrolled Mutation Sources

If legacy code modifies `LegacyCourse.title` on a rehydrated object, that change **does not automatically update** the canonical `CourseRow` in the database/snapshot.

Design options:

- Rehydrate read-only DTOs wherever possible.
- Translate legacy mutating APIs into commands targeting the new owner.
- Or explicitly define adapter transactions and conflict handling.
- Log/meter remaining graph API callers so they can be retired.

**Rehydration serves compatibility**, not creating two independently mutable sources of truth.

## 22. Migration Strategy While the System Remains Live

In a real system, never convert the entire object graph into record sets in one huge commit while APIs, jobs, and downstream consumers still expect legacy types.

An **expand-and-contract** (or *strangler migration*) roadmap:

```text
Phase 0: Inventory graph/invariants
                  |
                  v
Phase 1: Add stable IDs + canonical schemas
                  |
                  v
Phase 2: Backfill records from legacy snapshots
                  |
                  v
Phase 3: Shadow reads + comparison
                  |
                  v
Phase 4: Switch a scoped read/write group via feature flag
                  |
                  v
Phase 5: Observe + roll back if wrong
                  |
                  v
Phase 6: Remove legacy mutation paths
```

Crucially, **every phase has verification gates and rollback mechanisms**, not merely "deployed new code."

### 22.1. Phase 0 — Survey

Gather details often hidden inside graph APIs:

- Entity/object types and namespaces.
- Where IDs are minted, and where keys come from `hashCode` or `toString`.
- One-to-many, many-to-many, and self-referential relations.
- Ordered vs. unordered edges.
- Lazy loading and ORM proxies.
- Nullable/optional states.
- Mutations and side effects inside setters/methods.
- Hot queries, batch workloads, and serialization paths.
- Churn rates and data sizes.
- Privacy/tenant boundary rules.

Without this map, a "mapper" copies only what appears in tests and misses critical production fields.

### 22.2. Phase 1 — Define Canonical IDs/Schemas

Design:

```text
CourseKey
LessonKey
LearnerKey
EnrollmentKey
```

and rules:

- Clear uniqueness scopes.
- Never reuse deleted IDs while external references remain valid.
- ID mappings survive retries and restarts.
- Appropriate `schemaVersion` or migration versions.
- Deprecated/migrated fields documented.
- Foreign-key/edge contracts enforced.

At this stage, legacy graphs still serve traffic while **canonical record contracts** exist for migration.

### 22.3. Phase 2 — Checkpointed Backfill

Large backfills should run in small batches:

```text
chunk 1: courses 1..1000
chunk 2: courses 1001..2000
...
```

Within each chunk:

1. Read an appropriate consistent source snapshot/version.
2. Look up or mint IDs via durable mappings.
3. Build required records and edges.
4. Validate internal boundaries and reconcile.
5. Commit to staging storage.
6. Record checkpoint after commit per protocol.
7. Retry safely on crash.

**Watch out:** a prerequisite may point to a lesson in another chunk. Do not declare it dangling before all chunks finish backfilling; stage edges and run a global resolution pass, or define a cross-chunk reference policy.

### 22.4. Phase 3 — Shadow Reads

When `GET /courses/10` is called:

```text
                  +--> old graph query --> old result
Request ----------|
                  +--> new record query -> new result
                                      |
                                      v
                                  canonical diff
```

Initially return **only the old result** to clients while comparing against the new result. Shadow reads must:

- Trigger zero business side effects.
- Never share mutable objects with old reads that could alter state.
- Enforce rate limits/backpressure so load never doubles uncontrollably.
- Log correlation IDs, source versions, and checkpoints.
- Never log raw PII in diffs.
- Separate real bugs from mismatches caused by reading different snapshots.

### 22.5. Phase 4 — Scoped Switchover

You can switch:

- One query type first.
- One tenant or cohort.
- One bounded context.
- A conditional slice of traffic.
- A stable aggregate ID range.

However, if write invariants span datasets, **never split ownership so half a transaction hits the old path and half hits the new path**. Define one **authoritative writer** per commit unit.

### 22.6. Phase 5 — Meaningful Rollback

Rollback is not merely flipping a feature flag off. Ask:

- Can the old schema represent all new values?
- Did the new writer emit types/fields old readers fail to parse?
- Were events emitted that old consumers cannot handle?
- Do ID mappings remain valid upon reverting?
- Did any irreversible data transformations occur?
- Must writes pause briefly during rollback?

A system can **roll back code** yet remain unable to roll back **data semantics** once new-version operations have committed.

### 22.7. Phase 6 — Contract and Remove Legacy

Remove the legacy path only once:

- All relevant consumers are upgraded or behind adapters.
- Mismatches and lag stay within agreed bounds.
- Backfills and replays are complete.
- Zero stealth legacy writers remain.
- The planned rollback window has closed.
- Backups and restore tests are verified.
- Data ownership and schema registry governance are assigned.

**A successful migration reduces sources of truth and mutation paths, never leaving both the graph and record sets alive indefinitely as two independent states.**

## 23. Backfilling While Source Data Continues Mutating

A 10:00 snapshot backfill misses updates arriving at 10:01 if copied once.

A standard protocol:

```text
T0: lock source watermark S0
T1: backfill records as-of S0
T2: apply post-S0 changes in commit order
T3: verify projection caught up to checkpoint C
T4: switch reads/writes per policy
```

Techniques include:

- DB snapshot + Change Data Capture (CDC).
- Transactional outbox / event log.
- Brief write pause during cutover window.
- Versioned reads + compare-and-retry.
- Controlled change capture at the legacy owner.

**Avoid vague physical timestamps** to prove catch-up when the source provides exact commit order or event sequences.

### 23.1. Distinguish Snapshot Version from Business Time

A progress update carries:

```text
eventTime:   when the learner actually completed the unit
commitTime:  when the DB committed
processedAt: when the projector updated
```

Backfills usually need **commit/checkpoint scope** to avoid omissions or double-processing. `eventTime` can arrive late and does not define total commit order.

### 23.2. Initial Snapshot + Log Tail

CDC pipelines must stitch **the initial snapshot** to **the subsequent change stream** with neither gaps nor unhandled duplicates.

Do not blindly add copied snapshot rows and captured insert events for the same change without deduplication/versioning. Processing must be idempotent with contiguous checkpoint progress.

### 23.3. Records Deleted Mid-Backfill

If a source row is deleted after `S0`:

```text
backfill sees old row
CDC receives delete/tombstone
```

The projection must apply deletes in order and remove or tombstone the row per policy. Dropping delete events leaves deleted entities alive in the new store.

For soft deletes, distinguish `deletedAt`, retention rules, and reference behavior.

## 24. Dual-Read vs. Dual-Write

**Dual-read / shadow-read** compares two representations and is low-risk when both paths are genuinely read-only.

**Dual-write** introduces race windows:

```text
write legacy graph
write new rows
```

If step 1 succeeds and step 2 fails, the two stores drift.

### 24.1. Preferred Pattern When Feasible

A single authoritative write path:

```text
Command
   |
   v
Authoritative commit
   |
   +--> outbox/CDC
           |
           v
      Secondary projection
```

The projection may lag slightly, yet has a clear rebuild/replay path. Never claim atomic commits across a DB and queue unless infrastructure genuinely provides them.

### 24.2. When Dual-Write Is Unavoidable

If a phase requires writing both old and new stores, enforce:

- Failure logs and repair queues.
- Idempotent updates.
- Consistent operation IDs.
- Versioning/collision detection.
- Reconciliation jobs.
- Cutover gates and rollback protocols.
- A strict expiration date on dual-writing.

Never hide drift inside `catch (Exception ignored)`.

## 25. Schema Evolution During Migration

New record sets serialize far more cleanly than object graphs, yet still require schema evolution:

```text
CourseRow v1:
  id, title

CourseRow v2:
  id, title, locale

CourseRow v3:
  id, titlesByLocale
```

Decoders/adapters need clear policies:

- Do new fields have defaults?
- Do renamed fields keep aliases/migrations?
- Must removed fields be retained for rollback?
- Can new enum/variant values reach older consumers?
- Can `null` convert to optional without changing meaning?
- Are v1 → v2 → v3 upgrades explicitly contracted?

### 25.1. Never Reuse IDs or Type Codes with Different Meanings

`CourseId=10` must always represent the same logical course. `LessonKind=3` must never switch from `VIDEO` to `ASSESSMENT` within the same compatibility domain without a version/discriminator.

### 25.2. Unknown Fields and Unknown Variants

An older reader might need:

```text
KnownRow | UnknownVariant(typeCode, opaquePayload)
```

at serialization boundaries if forward compatibility is required. However, **never feed unknown variants directly into business mutations**. Raw payloads need quotas, authentication, retention rules, and schema IDs.

### 25.3. Migration Can Be a Lossy Transformation

If legacy data holds metadata absent from the new schema, the converter must:

- Prove the metadata is safe to drop.
- Store extension/opaque fields if required.
- Or record an audited "intentional drop" with rationale.

Never declare data equivalent simply because fields present in the new record match.

## 26. Query APIs After Migration

An API should not hand raw mutable `Map<Long,Row>` instances to every consumer and force ad-hoc joins.

Provide **query functions**:

```text
courseById(snapshot, courseId)
lessonsForCourse(snapshot, courseId)
enrollmentsForLearner(snapshot, learnerId)
prerequisitesForLesson(snapshot, lessonId)
availableLessons(snapshot, learnerId, courseId)
```

Each function accepts **one snapshot handle** or a transactional read context.

### 26.1. One Snapshot per Query

Wrong:

```java
CourseRow course =
        repository.snapshot().courses().get(id);

List<LessonRow> lessons =
        queryLessons(repository.snapshot(), id);
```

If a writer publishes between the two calls, `course` and `lessons` may come from two different versions.

Better:

```java
Snapshot same = repository.snapshot();

CourseRow course = same.courses().get(id);
List<LessonRow> lessons =
        queryLessons(same, id);
```

In databases, use appropriate multi-table isolation/queries. A SQL `SELECT` followed by a separate Redis call does not automatically share a consistent cut.

### 26.2. Do Not Expose the Entire Graph in Every Response

Before migration, a serializer might return `Course -> Lessons -> Instructor -> Courses ...`. Afterward, define explicit API DTOs:

```json
{
  "courseId": 10,
  "title": "DOP",
  "lessonIds": [100, 101],
  "snapshotVersion": 42
}
```

Clients needing lesson details can query by ID or use an expansion contract bounded in depth and bytes. Nor must APIs resort to N+1 fetches; use batch joins or prefetching with clear query plans.

### 26.3. N+1 Queries

If a UI renders 100 enrollments and queries each course individually, it triggers 101 round trips.

Record IDs enable batch fetching:

```text
1. Load 100 enrollments.
2. Collect distinct courseIds.
3. Fetch courses in one query by ID set.
4. Join within a consistent snapshot/transaction.
```

Never let "no more pointers" turn into "every reference costs a network call."

## 27. Optimizing Locality: ID Lookups Are Not Always Faster Than Pointers

Object graph:

```java
lesson.course.title
```

follows object pointers, causing cache misses if objects scatter across the heap.

Record set:

```java
LessonRow lesson = lessonsById.get(id);
CourseRow course = coursesById.get(
        lesson.courseId()
);
```

may also traverse **hash-map nodes, boxing, and heap indirections**. Moving to `Map<Long,Row>` **does not automatically improve cache locality**.

### 27.1. Distinguish Logical Architecture from Physical Layout

**Logical model:**

```text
entityId -> row
foreignId -> relation
```

**Physical representation:**

```text
HashMap<Long,Row>
sorted arrays + binary search
dense ID->slot map
columnar primitive arrays
chunked archetypes
database indexed pages
```

To an appropriate degree, the two layers can be optimized independently.

### 27.2. Pick Access Paths by Workload

| Access Pattern | Suitable Representation/Index | Trade-Off |
| --- | --- | --- |
| Random point lookup | Hash index by ID | Hashing/boxing/object overhead |
| Full scan of one field | SoA primitive array | ID-to-slot sync |
| Lessons by course | `(courseId, position)` index | Membership/order updates |
| Graph reachability | Adjacency lists / CSR | Index build / edge mutations |
| Multi-predicate queries | Database secondary indexes | Index write amplification |
| Batch join of two sets | Sort-merge / hash join | Memory and cardinality |
| Entity/component hot loop | ECS archetype / chunk | Moves/reallocations on archetype changes |

**Benchmark real queries**, never letting one tiny lookup stand in for the whole system.

## 28. From ID-Keyed Records to SoA

Once stable IDs exist, a hot dataset can be laid out as:

```text
lessonIds[]    long
courseIds[]    long
positions[]    int
durations[]    int
kinds[]        byte
```

The same index `i` must represent **the same row**:

```text
lessonIds[i] = 101
courseIds[i] = 10
positions[i] = 1
durations[i] = 45
kinds[i] = VIDEO
```

### 28.1. Stable IDs and Slot Indices Are Different Things

```text
lessonId=101
currentSlot=37
```

Sorting, compaction, or swap-remove can change `currentSlot`, whereas `lessonId=101` must stay constant.

Maintain an `idToSlot` mapping updated alongside layout changes, and forbid readers from reusing cached slots after layout versions change unless governed by an explicit ownership/version contract.

### 28.2. Invariants Under Sorting and Permutation

If you sort `lessonIds` and forget to permute `durations`, row 101 receives another row's duration.

Tests should build an oracle:

```text
lessonId -> tuple(courseId, position, duration, kind)
```

and verify every tuple after sorting or swap-remove, not just total duration.

### 28.3. ID Namespaces and Packed Integer Indices

In an ECS with millions of entities, packed IDs (`index + generation`) work well as **runtime identities**, yet do not automatically share the durability semantics of database IDs.

When generations/indices recycle after deletion, external references and serialized events need a separate stable logical ID or a contracted mapping.

## 29. ECS Migration: Object Graphs into Entities and Components

A legacy object:

```text
LegacyActor {
  id
  position
  velocity
  health
  inventory
  questState
}
```

can split into:

```text
Entities:
  EntityId

Components:
  Position(entityId, x, y)
  Velocity(entityId, vx, vy)
  Health(entityId, hp)
  Inventory(entityId, itemIds)
  QuestState(entityId, questIds)
```

This is a form of migration to **component-organized record sets**.

### 29.1. Do Not Turn Every Field into Its Own Component

Separate hot and cold:

```text
Hot:
  Position, Velocity

Cold:
  Profile, InventoryMetadata, AuditHistory
```

This pays off when hot loops scan hot components frequently without needing the full object. If every operation reads all components together, over-splitting increases joins and cache misses.

### 29.2. Entity Constraint System

Clarify:

- Can an entity exist without `Velocity`?
- Do `Position` and `Velocity` share the same tick/version?
- When an entity is deleted, when are components freed?
- How are IDs recycled?
- Which systems read vs. write each component?
- Does migrating components across archetypes invalidate cached slots?

DOP/ECS clarifies ownership boundaries; it does not replace transactions when two systems write the same state.

### 29.3. Snapshot Phases

A schedule:

```text
read state tick T
      |
      v
parallel calculate next components
      |
      v
barrier and validate
      |
      v
publish tick T+1
```

This enables parallel work over independent chunks followed by publishing a defined version. If a reader observes `Position(T+1)` alongside `Velocity(T)`, the combined state may be invalid.

## 30. Batch Migration and Resource Bounds

A large object graph may contain:

```text
2 million courses
30 million lessons
8 million learners
60 million enrollments
```

Never call `loadAll()` and construct four giant maps if it exceeds RAM. These numbers are purely scale examples.

### 30.1. Choose the Right Batch Boundaries

If courses own their lessons and prerequisites stay within the same course per contract, you can backfill per course aggregate.

However, enrollments reference both courses and learners; ensure ID maps/foreign keys exist or stage unresolved references cleanly.

### 30.2. Do Not Drop Cross-Chunk Edges

A prerequisite ID in a subsequent chunk may **temporarily not exist in staging**.

Solutions:

- Collect the full ID registry upfront.
- Store unresolved edges under explicit quotas.
- Run validation after all related chunks are loaded.
- Or use deferrable constraints/transactions where supported and appropriate.

Never auto-create "placeholder" courses/lessons as real entities unless the protocol explicitly specifies placeholder lifecycles.

### 30.3. Batch Retries and Idempotency

A batch commits, yet the client loses the ACK:

```text
batch 42 committed
response lost
retry batch 42
```

If the converter mints fresh IDs on retry, one graph splits into two record sets.

Use stable IDs/mappings, idempotent upserts, payload conflict detection on matching IDs, and clear batch/item outcomes such as:

```text
APPLIED
ALREADY_APPLIED
RETRYABLE_FAILURE
PERMANENT_REJECTION
UNKNOWN_COMMIT
```

**Never treat `ON CONFLICT DO NOTHING` as sufficient** without verifying that conflicting keys carry equivalent payloads/identities per contract.

### 30.4. Backpressure

Bound:

- Max entities per batch.
- Max bytes read and bytes retained.
- Max unresolved edges.
- Max concurrent transactions.
- Max queue depth / in-flight bytes.
- Max retries and retry age.

A graph converter using deep recursion or unbounded input lists can hit stack overflow or OOM; use iterative/streaming traversal and quotas on untrusted inputs.

## 31. Security and Tenant Boundaries

Pointers in an object graph may have originally entered memory through a tenant-scoped repository. After migration, bare `long` IDs are easily misused:

```text
GET /courses/10
```

If the API omits tenant/authorization checks, ID lookups become **insecure direct object reference** vulnerabilities.

### 31.1. Require Scoped Queries

A model:

```text
CourseKey(tenantId, courseId)
```

and every query runs:

```text
lookup(authContext.tenantId, courseId)
```

after policy authentication/authorization. Never trust an unverified client-supplied `tenantId`.

### 31.2. Foreign Keys Alone Do Not Prove Authorization

An `EnrollmentRow` pointing to an existing `CourseRow` owned by another tenant is still a cross-tenant violation, even if SQL foreign keys pass.

Enforce composite foreign keys, row-level security, or explicit authorization validation per architecture.

### 31.3. Never Log Entire Graphs on Conversion Errors

Object graphs may hold tokens, PII, and private links. Instead of dumping `toString()` of the whole graph, log:

```text
entityType
canonicalId / legacySourceKey
tenant scope
violation kind
source revision/checkpoint
correlationId
```

and store raw diagnostic payloads only in access-controlled storage with retention limits.

### 31.4. Deletion Rights and Retention

When a learner is deleted, their records may linger in:

- Staging migration tables.
- ID mapping tables.
- Old object snapshots/caches.
- Outboxes/queues.
- Search indexes.
- Backups/audit archives.

Every location needs an authoritative retention/deletion policy. Converting graphs to records never erases data governance obligations.

## 32. Correctness and Durability of a Record Snapshot

Once data becomes immutable rows:

```text
Snapshot v42:
  courses / lessons / learners / enrollments
```

a writer updating enrollment progress creates `v43` and publishes it at a clean boundary.

If a process uses:

```java
AtomicReference<Snapshot> current;
```

readers acquire:

```java
Snapshot one = current.get();
```

and query only `one` throughout the request, preventing torn reads across versions of **the same snapshot graph**.

### 32.1. Never Use Independent References for Atomic Aggregates

```java
coursesRef.set(newCourses);
lessonsRef.set(newLessons);
enrollmentsRef.set(newEnrollments);
```

A reader can observe new `courses` paired with old `lessons`. Atomic updates per reference do not make an aggregate transaction.

### 32.2. In-Memory Snapshots Are Not Durable

`AtomicReference` provides no WAL, fsync, database transaction, or cross-JVM synchronization.

When durability is required:

- Commit to authoritative storage.
- Enforce versioning / optimistic concurrency.
- Define snapshot reconstruction from storage.
- Use outbox/CDC for out-of-transaction projections.
- Test backup and recovery.

### 32.3. Structural Sharing and Lifetimes

Instead of copying entire maps per commit, use persistent immutable collections or chunk/page copy-on-write. When sharing arrays or chunks, guarantee no writer mutates memory still referenced by an older reader.

**Memory reuse must never alter an earlier snapshot.**

## 33. Measuring Before and After Migration

A migration may improve clarity while slowing down certain queries. Never evaluate using a single number.

| Metric | Legacy Object Graph | New Record Set | What to Measure |
| --- | --- | --- | --- |
| Point lookup | Reference / repository | `Map.get(ID)` or DB index | Latency / p99 |
| Hot-field scan | Pointer chasing | SoA/columnar scan | Records/s, cache misses |
| Multi-entity join | Pointer traversal | ID lookup / hash / sort join | CPU / allocations |
| Export/serialization | Graph traversal with cycles | Rows + IDs | Bytes / time |
| Single-entity update | In-place mutation | Row copy / transaction | Write latency |
| Reorder lessons | List mutation | Position updates | Transaction cost |
| Snapshot read | Locking / mutable graph | Immutable version | p95/p99, memory |
| Cascade delete | Object cleanup | Foreign keys / edges | Correctness / latency |
| Batch migration | N/A | Snapshot / backfill | Rows/s, retries, lag |

### 33.1. Working Set and Locality

`HashMap<Long,LessonRow>` carries object and lookup overhead; for sequential scans, columnar SoA can win. Conversely, if the workload mainly looks up one ID and reads all its fields, a row-oriented layout may perform better.

**Never benchmark one hash lookup and declare the entire DOP pipeline optimized.**

### 33.2. Make Included/Excluded Costs Explicit

If an operation previously received direct object references and post-migration must decode IDs over the network, fetch rows, and build DTOs, measure the entire path end-to-end.

If targeting an isolated compute kernel, you may exclude data loading/conversion **only if you explicitly state that scope**.

### 33.3. Memory Footprint

Track:

```text
heap allocations/op
live heap size
peak heap
direct/native buffers
index sizes
staging/dual representation cost
GC pauses
RSS
```

During dual-run phases, retaining both the old graph and new record sets can **nearly double peak memory or worse**. Do not measure only steady state after cutover.

### 33.4. Optimization and Semantic Equivalence

Processing 90% of lessons faster than 100% is not an optimization. Preserve exact entity IDs, outputs, and invariants before benchmarking.

For floating-point reductions in SoA/SIMD, summation order can shift results; define tolerance or bitwise rules before accepting outputs.

## 34. Test Plan for Migrating from Object Graphs

A trustworthy suite must cover **structure, semantics, concurrency, and recovery**, not merely that `new Snapshot()` throws no exceptions.

### 34.1. Golden Graph

Construct a small graph with hand-verified expected outputs:

```text
Courses:
  Course 10, lessons 100/101 (ordered)
  Course 30, lessons 200/201/202

Learners:
  Learner 20, enrollments 900/901
  Learner 21, enrollment 902

Edges:
  Lesson 101 prerequisite Lesson 100
  Lesson 202 prerequisite Lesson 201

Expected:
  2 courses
  5 lessons
  2 learners
  3 enrollments
```

Verify **every ID, field, edge, and position**. If a converter accidentally merges two lessons, do not let the test pass simply because total `completedUnits` happens to match.

### 34.2. Shared-Reference / Alias Test

Construct:

```java
LegacyCourse shared = new LegacyCourse(...);
LegacyLesson a = new LegacyLesson(..., shared);
LegacyLesson b = new LegacyLesson(..., shared);
```

After conversion:

```text
a.courseId == shared.id
b.courseId == shared.id
courses contains exactly one row for shared.id
```

If back-references cause infinite recursion, the converter fails basic requirements.

### 34.3. Identity Collision Test

Two distinct instances with the same ID:

```text
Course instance A: id=10, title="DOP"
Course instance B: id=10, title="Other"
```

Under the Java example's policy, this must reject. For ORMs with valid detached copies, write dedicated tests for **canonicalization/versioned merging** rather than letting `put` silently overwrite.

### 34.4. Dangling Reference Test

Given:

```text
Lesson 101 prerequisite lesson 999
Lesson 999 is not in snapshot roots
```

In closed-world conversion, reject or quarantine per contract. Never synthesize `LessonRow(999,"Unknown")` unless placeholders are explicitly allowed.

### 34.5. Cycle Tests

Separate the two cases:

```text
Course -> Lesson -> Course
```

valid owner back-reference.

```text
Lesson 100 -> requires Lesson 101
Lesson 101 -> requires Lesson 100
```

rejected when prerequisites must form a DAG.

Also test a 10,000-node chain/cycle when inputs can be large to ensure the iterative algorithm never stack-overflows.

### 34.6. Ordering and Duplicate Tests

- Lesson positions are exactly `0..N-1`.
- Duplicate lessons in the same course reject or deduplicate per policy.
- Duplicate prerequisite IDs reject when the relation is a set.
- Duplicate learner-course enrollments reject.
- Reordering input roots preserves **canonical semantic output** when roots lack order semantics.
- Reordering a course's lesson list **must update** `position` accordingly.

### 34.7. Snapshot Immutability Test

1. Build a snapshot.
2. Mutate `LegacyCourse.title`.
3. Remove/reorder lessons in the legacy list.
4. Change prerequisite references.
5. Assert the snapshot is unchanged.
6. Attempt to mutate `LessonRow.prerequisiteIds()`: rejected by immutable list.
7. Attempt to mutate `Snapshot.lessons()`: rejected by immutable map.
8. When adding arrays/buffers, attempt alias mutations and verify defensive copies/ownership.

## 35. Property-Based, Metamorphic, and Differential Tests

A converter may pass on small graphs yet fail with heavy aliasing or varied edge orderings.

### 35.1. Property-Based Graph Generation

Generate controlled graphs:

```text
courses: 1..C
lessons/course: 0..L
learners: 1..U
enrollments/learner: 0..E
prerequisite graph: DAG
source root permutation: random
```

Keep stable IDs and permute root order only when roots have no ordering semantics.

Properties:

- Unique entities post-conversion equal logical source entities.
- Every `LessonRow.courseId` exists in `courses`.
- Every prerequisite target exists.
- Positions are contiguous per course.
- Every `EnrollmentRow` has valid `learnerId` and `courseId`.
- Progress stays in bounds.
- Two canonicalized results from the same graph with different root orderings are equal.
- Mutating legacy inputs after conversion leaves snapshots unchanged.

### 35.2. Purposeful Negative Cases

Mutate one edge:

```text
valid prerequisite -> dangling ID
```

Add one back-edge forming a cycle:

```text
Lesson A -> ... -> Lesson Z -> Lesson A
```

Create two legacy instances sharing an ID with different fields. Add a second enrollment for the same learner/course. Drop a course root while leaving an enrollment pointing to it.

Tests must assert **which specific violation occurred**, not merely that some exception was thrown.

### 35.3. Differential Testing on Read APIs

Against the same source:

```text
oldGraphQuery(courseId)
newRecordQuery(courseId)
```

Normalize into logical DTOs and compare:

- Course title.
- Ordered lesson IDs.
- Enrollment counts.
- Progress per learner.
- Unlockable lesson IDs by prerequisites.
- Access-control outcomes.
- Pagination/ordering contracts.

Compare on **the exact same source version/checkpoint**; if the new path lags events, a mismatch reflects projection lag rather than necessarily a converter bug.

### 35.4. Metamorphic Test: Change Layout, Preserve Meaning

If the same data lives in:

```text
Map<ID,Row>
SortedRows[]
SoA columns[]
SQL rows
```

queries defined over the same logical snapshot must return contract-equivalent results.

This is a critical verification when optimizing locality: **layout changes must never alter semantic values**.

### 35.5. Avoid an "Oracle" Using the Same Converter Under Test

A weak test:

```text
expected = convert(legacy)
actual = convert(legacy)
```

passes even if the converter is consistently wrong.

Instead use:

- Hand-written golden expected tuples.
- An independent SQL/reference model.
- Differential checks against the legacy API.
- Logical invariants checked independently of the converter.
- Property-based transformations with pre-specified expected relations.

## 36. Fault-Injection and Rollback Exercises

A live migration while production writes are active must test failures at every stage:

```text
F0: read source snapshot
F1: mint/fetch stable new ID
F2: write staging course rows
F3: write staging lesson rows
F4: write prerequisite edges
F5: commit batch
F6: write checkpoint
F7: receive/apply CDC event
F8: validate shadow reads
F9: cut over readers
F10: cut over writers
F11: rollback flag
```

### 36.1. Crash Between Data Write and Checkpoint

Suppose a batch commits yet the checkpoint fails to save:

```text
staging has rows
checkpoint still old
worker restarts
replays same batch
```

Expected:

- No new IDs minted for the same logical entity.
- No duplicate rows/edges created.
- No silent overwrites of different-version records.
- Checksums/fields detect payload conflicts.
- After successful replay, the checkpoint advances.

### 36.2. Crash Before Commit

If a transaction wraps all rows/edges of a batch, rollback must never expose half a batch. With multi-commit staging, tag temporary rows with `migrationRunId`/phase and forbid production readers from reading staging before cutover.

### 36.3. CDC Reordering and Duplicates

If events arrive as:

```text
CourseUpdated v11
CourseUpdated v10
CourseUpdated v11 duplicate
```

the projector needs version/idempotency rules. If contiguous version processing is required, buffer gaps or rebuild per policy; never assume "seen v11" means "every `v <= 11` has been applied."

### 36.4. Schema Rollback

New schemas introduce `LessonKind=INTERACTIVE` unknown to old schemas. Flipping a flag back to legacy consumers **does not convert that kind into a legacy variant**.

Evaluate schema compatibility and post-cutover committed data when designing rollback policies.

### 36.5. Data Deletion

A learner is deleted at the source during backfill. Test whether deletes/tombstones propagate to staging, secondary indexes, and read models.

Never "resurrect" a deleted learner when replaying an older snapshot batch.

## 37. Decision Matrix: Object Graph, Record Set, or Hybrid?

| Condition | Object Graph May Fit | ID-Keyed Records May Fit | What to Check |
| --- | --- | --- | --- |
| Small dataset, local OO logic | Yes | Yes | Clarity / mutation |
| Heavy shared mutable references | Yes if ownership is clear | Often isolates aliases | ID consistency |
| Cross-process export/serialization | Prone to cycles/duplication | Clear IDs/edges | Schema / versioning |
| Random lookups by ID | Needs repository/index | Natural by key | Lookup p99 |
| Scanning millions of hot fields | Object layout can be costly | Path toward SoA | Cache / memory |
| Constantly changing relations | Local pointer updates are easy | Edge/index maintenance | Write amplification |
| Immutable snapshots needed | Deep-copying graphs is hard | Immutable rows fit well | Copy cost |
| Multi-table transactions needed | Not solved by graphs alone | Clear SQL rows | Isolation |
| ECS hot loop / physics | Rich objects add overhead | ID/slot/component fit | ECS invariants |
| Multiple consumers/versions | Object-type coupling | Clear data contracts | Compatibility |
| Short development timeline | Graph can be simpler | Converter/index overhead | Measure business value |
| Multi-tenant system | Isolated per repository | Composite keys / auth | Scope / security |

### 37.1. Hybrid Is a Valid Choice

You can combine:

```text
Authoritative storage: ID-keyed records
Read model:            SoA hot columns
UI boundary:           DTO objects
Local algorithms:      Immutable value objects
Legacy adapter:        Read-only rehydrated graph
```

This is not "impure DOP." DOP prioritizes **contracts, suited representations, and mutation boundaries**, rather than banning objects from expressing values where appropriate.

### 37.2. Do Not Migrate Just for a Paradigm Label

If an application holds 500 entities and its workload is network-bound CRUD, building SoA/ECS adds complexity with little gain.

A migration is worthwhile when it solves at least one concrete issue:

- Uncontrolled mutation aliases.
- Serialization/cycle bugs.
- Schema coupling blocking upgrades.
- Unclear cross-service identity.
- Missing queries/indexes.
- Snapshot correctness issues.
- Measured locality/throughput bottlenecks.

## 38. Common Pitfalls

**1 — Using `hashCode`/memory address as a durable key.** Lacks uniqueness and stability across processes.

**2 — Using mutable titles as IDs.** Entity identity shifts whenever data changes.

**3 — Using DFS traversal order as IDs.** Retries or reorders scramble identities.

**4 — Merging two detached instances sharing an ID without checking versions.** Loses updates.

**5 — Creating a record every time a reference is visited.** Duplicates shared nodes.

**6 — Recursing across back-references without a visited registry.** Risks stack overflow.

**7 — Treating every graph cycle as invalid.** Owner back-references are often valid.

**8 — Ignoring prerequisite cycles because pointer traversal did not crash.** Breaks the business DAG invariant.

**9 — Converting an ordered list to `HashMap` and trusting iteration order.** Drops lesson order.

**10 — Storing both `Course.lessonIds` and `Lesson.courseId` without synchronization.** Causes drift.

**11 — Mapping `null` relations to a default ID.** Fabricates links.

**12 — Auto-creating placeholder rows for dangling foreign keys.** Hides source corruption.

**13 — Sharing one `long` namespace across entity types without discriminators.** Risks wrong joins.

**14 — Dropping tenant IDs when flattening keys.** Creates cross-tenant leak risks.

**15 — Validating rows individually without validating the graph.** Misses dangling links, cycles, and bad membership.

**16 — Putting a mutable array inside a Java `record` and assuming deep immutability.** Aliases still mutate it.

**17 — Using `Map.copyOf` over mutable values.** Snapshots remain unstable.

**18 — Reading multiple snapshots within one response.** Causes fractured reads.

**19 — Treating `AtomicReference` as a durable transaction.** Lost on process crashes.

**20 — Writing old and new state from multiple places without a single owner.** Dual-write drift.

**21 — Minting new IDs on backfill retries.** Duplicates logical entities.

**22 — Using `ON CONFLICT DO NOTHING` without checking payload conflicts.** Swallows data corruption.

**23 — Reconciling only row counts.** Misses wrong ownership or ordering.

**24 — Comparing `HashMap`/legacy `toString()` as canonical data.** Unstable ordering and identity hashes.

**25 — Shadow-reading snapshots from different timestamps and filing bugs.** Projection lag may be expected.

**26 — Allowing shadow reads to cause side effects.** Double-applies business effects.

**27 — Dropping deletes/tombstones in CDC.** Resurrects deleted data.

**28 — Applying duplicate events to projections.** Corrupts counts and indexes.

**29 — Rehydrating every reference as a new object.** Breaks aliasing and canonical identity.

**30 — Letting legacy adapters mutate objects without issuing commands.** Splits truth into two sources.

**31 — Assuming `HashMap` ID lookups always beat pointers.** Boxing and cache misses can cost more.

**32 — Changing layout and algorithms simultaneously and attributing gains to SoA.** Confounded benchmark.

**33 — Using ECS slots as durable database entity IDs.** Slots get recycled.

**34 — Sorting one SoA array without permuting sibling columns.** Misaligns rows.

**35 — Deleting entities without updating derived indexes.** Leaves dangling joins.

**36 — Backfilling giant graphs into heap without quotas.** Triggers OOM and GC pressure.

**37 — Blindly rolling back code after schemas introduced variants old readers cannot parse.** Causes compatibility failures.

**38 — Dumping raw legacy graphs into error logs.** Leaks PII and secrets.

**39 — Failing to measure peak memory during dual-run.** Transition can require far more RAM.

**40 — Benchmarking only the hot loop while ignoring conversion, joins, and serialization.** Yields false end-to-end conclusions.

**41 — Treating DOP as "replace classes with maps."** Value lies in data contracts, ownership, invariants, and access patterns.

**42 — Leaving legacy write paths alive indefinitely post-cutover.** Migration never actually finishes.

## 39. Practice Exercises

### 39.1. Exercise 1 — Diagram the Source Graph

A system has:

```text
Author -> Books -> Chapters
Book -> Tags
Reader -> Bookmarks -> Chapters
```

Diagram nodes and edges and identify:

1. Which entities need IDs?
2. Which values need no IDs?
3. Which edges are many-to-many?
4. Which edges must preserve order?
5. Which back-references or cycles are valid?

### 39.2. Exercise 2 — Distinguish Identity and Equality

Two Java objects:

```text
Course A: id=10, title="DOP"
Course B: id=10, title="DOP v2"
```

1. What does `A == B` return if they are distinct instances?
2. Do they share logical identity?
3. Should two `CourseRow`s be emitted?
4. If A and B are detached copies, what version/provenance metadata is needed?
5. Why is `System.identityHashCode` not a stable ID?

### 39.3. Exercise 3 — Convert Relations to Records

Graph:

```text
Course 10:
  Lessons [100,101,102]

Learner 20:
  Enrollments -> Course 10
```

Construct `CourseRow`, `LessonRow`, `LearnerRow`, and `EnrollmentRow` without losing membership/order, duplicating Course 10, or retaining pointers to legacy objects.

### 39.4. Exercise 4 — Different Kinds of Cycles

Given:

```text
Course 10 -> Lesson 100 -> Course 10
Lesson 101 -> prerequisite 102
Lesson 102 -> prerequisite 101
```

1. Which cycle should be preserved as a valid relation?
2. Which cycle must be rejected by the domain?
3. Which cycle does Kahn's algorithm detect?
4. Why is a simple `visited` check insufficient to classify business cycles?
5. If a domain allowed prerequisite cycles, what must change in schema and algorithms?

### 39.5. Exercise 5 — Run the Java 17 Example

Using `ObjectGraphToRecordsDemo.java`:

1. Run on JDK 17+.
2. Inspect the outputs.
3. Add `LegacyLesson 102` with prerequisite 101.
4. Reverse `course.lessons` and verify positions update properly.
5. Add a ghost prerequisite and verify rejection.
6. Add two distinct course objects sharing the same ID.
7. Mutate `LegacyCourse.title` post-conversion and verify the snapshot stays untouched.

### 39.6. Exercise 6 — Missing and Cross References

An enrollment points to `CourseId=999` absent from roots.

1. What should a closed-world converter do?
2. Can an open-world reference retain a raw external key?
3. What metadata is needed to resolve safely?
4. If multi-tenant, what extra checks are required?
5. Why should you never auto-create fake courses?

### 39.7. Exercise 7 — Design an SQL Schema

Create tables:

```text
courses
lessons
lesson_prerequisites
learners
enrollments
```

Add primary keys, foreign keys, unique `(courseId, position)`, and unique `(learnerId, courseId)`. List DAG/cross-course/progress invariants that simple SQL `CHECK` constraints cannot enforce alone.

### 39.8. Exercise 8 — Stable ID Allocation

Source objects lack IDs yet have a stable `legacyExternalCode`.

1. Design a `source → ID` mapping table.
2. Handle retries when the mapping committed but the ACK was lost.
3. Detect same code with conflicting payloads.
4. Explain why traversal order cannot serve as IDs.
5. How does the schema handle two tenants using the same external code?

### 39.9. Exercise 9 — Query-Driven Indexing

A system holds 10 million lessons and frequently fetches all lessons of a course ordered by position.

1. What is the cost of scanning the entire map?
2. Choose a `(courseId, position)` index.
3. How must the index update on reorders?
4. If the index is an eventually consistent read projection, does the API need freshness metadata?
5. How do benchmarks differ between point lookups and ordered group queries?

### 39.10. Exercise 10 — Batch Migration

A large graph contains 1 million courses and 20 million lessons.

1. Pick an aggregate/chunk boundary.
2. How will you collect stable IDs?
3. How will you handle cross-chunk prerequisites?
4. How will you bound in-flight memory and edges?
5. How do checkpoints/retries prevent duplicates?
6. When can staging be promoted to authoritative?

### 39.11. Exercise 11 — Shadow Reads and Canonical Diffs

Two APIs:

```text
LegacyCourseView(courseId=10)
RecordCourseView(courseId=10)
```

1. Canonicalize fields/relations by ID.
2. Preserve ordered lesson lists.
3. Distinguish set relations from ordered relations.
4. Compare against the exact same snapshot/checkpoint.
5. Explain why raw `toString()` is unsuitable.

### 39.12. Exercise 12 — Cutover and Rollback

Mid-migration, the new version writes `LessonKind=INTERACTIVE`.

1. Do old readers understand the new field/variant?
2. Is a feature flag alone enough for rollback?
3. Where should the single mutation owner reside?
4. Should writes pause briefly during rollback?
5. What checks confirm no legacy writers remain?

### 39.13. Exercise 13 — Converting to SoA

From `LessonRow` containing:

```text
id, courseId, position, duration
```

create four arrays, `idToSlot`, and `lookup(id)`.

1. Maintain index alignment.
2. Sort by `(courseId, position)`.
3. Verify query oracle before/after sorting.
4. Test swap-remove.
5. Explain the difference between stable IDs and slot indices.
6. Benchmark duration scan throughput vs. row-map lookups.

### 39.14. Exercise 14 — Converting Graphs to ECS

An `Actor` has `Position`, `Velocity`, `Inventory`, and `Health`.

1. Design entity/component tables.
2. Separate hot and cold fields.
3. Assign read/write permissions per system.
4. Define phases and barriers.
5. Test entity ID preservation across archetype moves.
6. Measure memory, locality, and iteration throughput.

### 39.15. Exercise 15 — Fault Injection

Inject faults at:

```text
write staging -> commit -> checkpoint -> CDC -> cutover
```

At each point:

1. Which data is already durable?
2. Is retry safe?
3. Are deduplication receipts needed?
4. Is there a risk of resurrecting deleted rows?
5. Can you revert to the old representation?

### 39.16. Exercise 16 — Evaluating Whether Migration Is Worth It

A service sees:

```text
90% of requests look up a course by ID
9% export lessons
1% run batch computations
```

Migration speeds up batch computation 2x, yet slows ID lookups by 20% and raises memory by 40%.

1. Calculate weighted impact on the real workload.
2. Propose a hybrid read model if appropriate.
3. Measure end-to-end latency and resource budgets.
4. Which correctness invariants must hold?
5. Make a data-backed decision rather than "SoA is fast."

## 40. Self-Check Questions

1. At what boundaries do object graphs and ID-keyed record sets differ?
2. How do `==`, `equals()`, and logical entity ID differ?
3. Why is `System.identityHashCode()` not a durable key?
4. When can two object instances represent the same entity?
5. What does `IdentityHashMap` help the converter verify?
6. Why add `Map<ID,Object>` alongside `IdentityHashMap`?
7. How can shared references mistakenly flatten into duplicate rows?
8. Is a `Course→Lesson→Course` cycle necessarily an error?
9. Which invariant can a prerequisite cycle violate?
10. Why must converters collect IDs before resolving all edges?
11. How does a closed-world snapshot differ from open-world external references?
12. What different meanings can a `null` relation carry?
13. Why should missing references not receive fabricated default IDs?
14. Why must lesson lists persist explicit `position`?
15. Does `Map.copyOf` guarantee iteration order?
16. Why avoid storing redundant membership in two tables without a consistency protocol?
17. When should an enrollment be its own entity?
18. What benefits does a many-to-many edge table offer?
19. Does a self-edge `CHECK` prevent longer cycles?
20. Is a record holding `List<Long>` automatically deeply immutable?
21. Does `Map.copyOf` clone array values?
22. Why is `AtomicReference<Snapshot>` not a durable transaction?
23. Why does reading multiple snapshots in one response cause fractured reads?
24. Which invariants must hold when updating `courseId` and `position`?
25. How do stable IDs differ from SoA/ECS slot indices?
26. How can swap-remove invalidate cached slots?
27. Why is `HashMap<Long,Row>` not automatically cache-friendly?
28. When is a secondary `(courseId, position)` index needed?
29. How do N+1 queries arise after migration?
30. How many passes does a rehydration adapter need to preserve aliasing?
31. Why are mutable legacy adapters dangerous after cutover?
32. How do checkpoints and log tails work when backfilling a live source?
33. How are duplicate CDC events handled?
34. Why must deletes/tombstones be replayed?
35. How do dual-read and dual-write differ in risk?
36. What part of dual-write does a transactional outbox solve?
37. Why might rolling back code fail to roll back data semantics?
38. Must canonical diffs compare both order and IDs?
39. Why do shadow reads need identical snapshot versions?
40. How should tenant scope appear in keys and queries?
41. What resource bounds are needed for huge input graphs?
42. Does `ON CONFLICT DO NOTHING` detect payload conflicts?
43. Can migration correctness be verified by row counts alone?
44. What kinds of graphs should a property-based generator produce?
45. When must benchmarks include conversion cost?
46. Is an optimization that alters business outputs valid?
47. When should you keep an object graph or hybrid instead of pure record sets?
48. How does DOP encourage contract-driven data design?

## 41. Summary

**Converting object graphs into ID-keyed record sets** is not merely swapping `Course.lessons` for a `Map` or pointers for integers. It is a **data-model transformation**: separating **object identity** from **logical IDs**, preserving ordered relations and shared references, defining mutation ownership, and moving graph invariants into explicit schemas and validation steps.

A safe workflow typically follows: **survey graph → define stable IDs and record contracts → collect identities → materialize rows/edges → validate dangling/duplicate/cycle/order rules → publish one snapshot or transaction → compare with the legacy path → cut over with rollback**. Java 17 with `IdentityHashMap`, `record`, immutable maps/lists, and post-conversion validation illustrates these boundaries cleanly; production systems still require **persistence, tenant authorization, versioning, idempotency, CDC/outbox, and fault-recovery testing** whenever distributed or continuously updated.

Once **ID-keyed record sets** are in place, systems can choose fitting layouts and query paths: hash indexes for point lookups, sorted indexes for ordered queries, edge tables for graph traversals, SoA for hot-field scans, and ECS chunks for phased processing. Every choice carries costs and limits. **Data Oriented Programming aims for clear data semantics, verifiable relationships, and measurable access patterns**, rather than forcing one layout on every problem. A successful migration leaves the system **easier to understand, test, evolve, and scale in performance**, while preserving everything users and the business rely on.
