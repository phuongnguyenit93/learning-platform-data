# Controlling Cascades, Dirty Checking, and When Write Operations Occur

## 1. Why Did the Database Change When We Only Mutated an Object?

An instructor opens the course editor, changes a lesson title, and clicks "Save." Looking at the code, a newcomer might see only a single assignment:

~~~java
CourseRow course = entityManager.find(CourseRow.class, courseId);
course.renameLesson(lessonId, "Introduction to Clean Architecture");
// No entityManager.persist(course) or UPDATE is visible here.
~~~

Yet when the transaction flushes, an ORM such as Hibernate can automatically issue `UPDATE lesson_rows ...` because `course` and `lesson` reside inside the **persistence context** and the change mutated state tracked by the ORM. If another method contains `course.getLessons().remove(0)`, Hibernate may emit a `DELETE` when the method author thought they were "just removing it from the display list," especially if the relation enables `orphanRemoval = true`.

Several design questions immediately arise:

- Does calling a getter or mutating an object generate SQL?
- Why might calling `save()` not write immediately?
- When does `flush()` differ from `commit()`?
- How does `CascadeType.REMOVE` differ from `orphanRemoval` and `ON DELETE CASCADE`?
- How do we prevent the ORM from dictating domain entity lifecycles?
- When separating domain from JPA entities, how do we still control `INSERT`/`UPDATE`/`DELETE` statements?
- How can we prove via tests that no unintended writes occur?

This lesson belongs to the **Persistence Mapping** chapter in the **Clean Architecture** module. The goal is to control **cascades, dirty checking, and when write operations occur** so business policy is never silently altered by infrastructure, while protecting the **Dependency Rule**: domain/use cases do not depend on JPA, Hibernate, Prisma, SQL, or UI frameworks.

**Scope note:** the primary technical examples use **JPA/Hibernate and Spring-style transactions** because Hibernate clearly illustrates persistence contexts, dirty checking, and flushing. Not every ORM shares the same mechanism. Observations about Hibernate APIs and behavior must not be applied verbatim to Prisma, Dapper, or JDBC.

After this lesson, learners will be able to:

1. Distinguish **new/transient**, **managed**, **detached**, **removed** objects, and database rows.
2. Distinguish **marking/scheduling changes**, **emitting SQL**, **flushing**, and **committing**.
3. Explain dirty checking and scenarios where SQL executes without calling `save()`.
4. Choose cascades based on **aggregate lifecycle ownership**, not ORM convenience.
5. Distinguish `cascade REMOVE`, `orphanRemoval`, and foreign key `ON DELETE CASCADE`.
6. Design persistence adapters controlling mapping and collection diffs rather than merging whole request graphs.
7. Check versions, transactions, outbox records, and constraint errors at the right times.
8. Write tests for **actual SQL, write counts, rollbacks, and concurrency**.

## 2. Four State Layers Never to Merge Into One

Saying "the entity was saved" can refer to several distinct states. Separate them clearly:

| State | What Does It Mean? | Does It Mean DB Committed? |
| --- | --- | --- |
| **Domain changed** | The aggregate accepted a valid transition | No |
| **ORM persistence context changed** | Managed entity has new state / an action is scheduled | No |
| **SQL sent (flush / immediate DML)** | Driver executed `INSERT`/`UPDATE`/`DELETE` inside the transaction | No |
| **Transaction committed successfully** | Transactional changes are confirmed by the DB | Yes, for that transaction's scope |

For example, `entityManager.persist(newRow)` typically makes the entity managed and **schedules an INSERT**. However, the `INSERT` may run at flush time, or earlier due to ID generation strategies (such as `IDENTITY`) and provider conditions. You cannot claim "persist always writes immediately" nor "persist never runs SQL before flush."

Similarly, `repository.save(...)` in a framework may invoke `persist`, `merge`, or another mechanism. **The method name `save` is not a guarantee that the database has committed.**

### A Simple Timeline

~~~mermaid
sequenceDiagram
    participant App as Application / Use Case
    participant PC as ORM Persistence Context
    participant DB as Database
    App->>PC: load managed CourseRow
    PC->>DB: SELECT
    DB-->>PC: Row data
    App->>PC: rename lesson on managed row
    Note over PC: State marked/recognized as dirty
    App->>PC: flush (explicit or automatic)
    PC->>DB: UPDATE lesson_rows ...
    Note over DB: SQL executed within transaction
    App->>DB: COMMIT transaction
    DB-->>App: Commit success
~~~

Depending on the ORM, transaction, and ID strategy, exact ordering and timing can vary. The diagram illustrates **conceptual milestones**, not a promise that every run executes these exact calls.

## 3. What Is Dirty Checking and Who Owns It?

**Dirty checking** is the ORM's ability to detect changes on **managed** entities and synchronize them to the database upon flush. In Hibernate, mechanisms can include comparing an initial state snapshot against current state or bytecode-enhanced change tracking; collections also have their own tracking wrappers.

Example:

~~~java
@Transactional
public void rename(UUID courseId, UUID lessonId, String title) {
    CourseRow row = entityManager.find(CourseRow.class, courseId);
    row.renameLesson(lessonId, title);

    // No need to call entityManager.persist(row) for a managed row.
    // Hibernate may emit UPDATE at flush/commit.
}
~~~

**Crucial precondition:** `row` must be a **managed JPA entity** inside an active persistence context. If `row` is a plain domain object not managed by the ORM, or a detached entity after the context closed, mutating the object does not generate SQL automatically.

Dirty checking is not a property of "every Java object." Nor is it a guarantee that every touch to an object emits an `UPDATE`; if the final value equals the snapshotted value and the ORM determines it is not dirty, an update is typically skipped.

### Commonly Misunderstood Details

- `@Transactional` does not make **every class** managed; entities must be properly loaded, persisted, or merged.
- Mutating a **detached** entity does not auto-flush; an explicit operation is needed to reapply changes.
- `entityManager.merge(detached)` returns a **managed instance**; the detached instance passed in stays detached.
- An `@Entity` holding mutable objects or custom types may require appropriate equality/dirty-tracking configuration. Do not assume deep mutations inside a value object are detected identically across all mappings.
- ORM collections often have specialized wrappers and lifecycles; replacing the whole collection reference can behave differently from modifying elements within it.
- JPQL bulk `UPDATE`/`DELETE` and native SQL can **bypass normal dirty checking** and leave managed state in the context stale.

## 4. Domain State Differs from Persistence State

In Clean Architecture, do not equate a JPA entity with a domain aggregate merely because both are named `Course`.

~~~mermaid
flowchart LR
    UI["HTTP/CLI Controller"] --> UC["EditCourse Use Case"]
    UC --> DOMAIN["CourseDraft Aggregate<br/>Domain"]
    UC --> PORT["CourseDraftRepository<br/>Application Port"]
    JPA["JpaCourseDraftRepository<br/>Persistence Adapter"] -.->|"implements"| PORT
    JPA --> MAP["Mapper / Diff"]
    MAP --> ORM["CourseRow + LessonRow<br/>JPA Managed Entities"]
    ORM --> DB[("Database")]
~~~

Here there are **two distinct kinds of objects**:

1. **Domain aggregate (`CourseDraft`):** enforces business rules; carries no `@Entity`, `@OneToMany`, or `EntityManager`.
2. **Persistence entity (`CourseRow`):** maps to the database, is managed by Hibernate, and carries cascades, dirty checking, and lazy loading.

The adapter converts between the two models and controls **when** domain state is applied into the persistence context. This keeps business code from accidentally emitting SQL from an innocent-looking domain method.

### Two Organizational Designs and Their Tradeoffs

| Design | Pros | Risks |
| --- | --- | --- |
| **Share domain entity and JPA entity** | Fewer mappers, convenient for simple CRUD | Annotations/proxies/dirty checking/collection semantics can leak into domain |
| **Separate domain model and JPA model** | Clear boundaries; pure domain, easy unit testing; controlled mapping | Extra mapping code and state synchronization |
| **Hybrid using mapping annotations while hiding framework from use cases** | Can fit medium-sized systems | Must carefully manage dependencies and behavioral coupling |

There is no rule forcing small apps to maintain two models. Yet when the goal is **Clean Architecture with an infrastructure-independent domain**, separating the persistence model prevents domain methods from inadvertently mutating the database.

## 5. JPA Entity States and Their Impact on Writes

| Entity State | How It Appears | Typical Behavior |
| --- | --- | --- |
| **New / transient** | `new CourseRow()`, not yet persisted | Not written automatically by ORM |
| **Managed** | `find()`, query, `persist()`, managed result of `merge()` | Changes tracked by ORM; may be written on flush |
| **Detached** | Context closed, `detach()`, `clear()` | Changes not synced automatically |
| **Removed** | `remove(managedEntity)` | `DELETE` scheduled/executed per lifecycle |
| **Deleted row in DB** | Transaction deleted data | Distinct from in-memory object state |

### Illustrative State Transitions

~~~mermaid
stateDiagram-v2
    [*] --> Transient: new entity
    Transient --> Managed: persist
    Managed --> Detached: detach / clear / context closed
    Detached --> Managed: merge returns managed copy
    Managed --> Removed: remove
    Removed --> [*]: delete flush + commit
    Managed --> [*]: transaction/context ends
~~~

This diagram simplifies lifecycle states; `merge` **does not convert the detached object itself into managed**—it locates/creates a managed copy and returns it. `remove` works only on managed entities; `CascadeType.REMOVE` and database constraints can cause deletion to fail at flush/commit.

### An Anti-Pattern

~~~java
CourseRow detached = loadInOneTransaction(id);
detached.setTitle("New Title");
// Transaction already closed; no dirty checking from the old context.
return detached;
~~~

You cannot mutate a detached object in a controller and assume Hibernate automatically updates the database. Conversely, if a controller still holds a managed JPA entity via **Open Session in View**, unintended mutations become a lifecycle-coupling hazard. Domain and controllers should use command/result DTOs instead of JPA entities.

## 6. Persistence Context, Unit of Work, and Transactions

A JPA persistence context tracks an identity map of managed entities and planned changes. When using Spring with transactions, a persistence context is typically bound to the transaction and flushes before commit under standard configuration.

~~~text
Command -> Use case -> Repository adapter -> persistence context
                                          |-- Managed CourseRow
                                          |-- Managed LessonRow
                                          |-- Dirty tracking / action queue
                                          |-- flush -> SQL inside transaction
                                          |-- commit -> transaction confirmed
~~~

**A persistence context is not synonymous with a transaction.** A persistence context can span longer depending on configuration; the transaction defines atomicity boundaries. Nor should `EntityManager` be treated as a "global repository" callable freely from the domain.

### Where Should Transaction Boundaries Live?

Reasonable choices:

- A **transactional application decorator/interceptor** wrapping the use case at the composition root.
- A **Unit of Work port** owned by application and implemented by an adapter using JPA transactions.
- A **purpose-built transactional gateway** executing operations that require atomic commits.

Do not place Spring's `@Transactional` on domain entities if the goal is keeping the domain framework-independent.

**Spring proxy caveat:** `@Transactional` is ordinarily applied via proxies; self-invocation within the same class may bypass the proxy. Test transaction boundaries under real runtime wiring rather than assuming a method is transactional merely by spotting the annotation.

## 7. When Does Dirty Checking Occur?

A simplified timeline with JPA/Hibernate:

~~~text
T0: BEGIN transaction.
T1: SELECT course + lesson (required rows).
T2: Hibernate creates managed entities and snapshots.
T3: Java code calls renameLesson -> new title field.
T4: Another query, explicit flush, or transaction commit
    causes the ORM to inspect/propagate relevant changes.
T5: UPDATE lesson_rows SET title=... WHERE ... .
T6: COMMIT -> changes take durable effect per transaction.
~~~

At T3, code only mutated an object. At T4–T5, SQL may be generated; only at T6 does the database confirm the commit. If the transaction rolls back after T5, updates are not committed (even though SQL ran inside the DB transaction).

### Snapshot Diffing and Enhancement

Hibernate can compare current state against load-time snapshots at flush; bytecode enhancement can optimize dirty tracking. Do not write business logic depending on **how Hibernate internally detects dirty state**. The application contract is that valid updates commit properly, not "always call a specific setter to mark dirty."

### Assigning the Exact Same Old Value

~~~java
CourseRow row = entityManager.find(CourseRow.class, id);
row.setTitle(row.getTitle());
~~~

Do not assume calling a setter guarantees an `UPDATE` statement. ORM/provider behavior, mappings, enhancers, and listeners can all affect update decisions. **If an action needs an audit record even when values did not change**, model an explicit event/audit operation rather than relying on a no-op setter to "force" dirty checking.

## 8. What Is Flush and When Can It Occur?

**Flush** is the process of synchronizing changes managed by the persistence context to the database via corresponding SQL statements. It is **not a commit**.

Flushes can occur:

1. When calling `entityManager.flush()` explicitly.
2. Before transaction commit, depending on flush mode and provider environment.
3. Before certain queries that need visibility into persistence-context changes under `FlushModeType.AUTO`.
4. When provider specifics, ID generation, or particular APIs force SQL earlier.

In JPA, `FlushModeType.AUTO` permits the provider to take whatever action ensures query results reflect pending persistence-context changes; Hibernate has optimizations and variations across JPQL, native SQL, and query spaces. Never claim **every `SELECT` flushes**, nor claim **`SELECT` never flushes**.

### Flush Mode Is Not Write Authorization

| Setting | Approximate Meaning | What to Remember |
| --- | --- | --- |
| `AUTO` | Provider flushes when needed before queries/commit per semantics | `SELECT` can trigger `UPDATE` |
| `COMMIT` | Flushing typically tied to commit; query visibility differs | Not a guarantee of zero SQL before commit |
| Hibernate-specific `MANUAL` / `ALWAYS` | Provider-specific modes, not portable JPA API | Understand provider and integration tests |

Spring's `@Transactional(readOnly = true)` is typically a **hint** or connection/flush optimization depending on configuration, **not an absolute security barrier against writes**. Query immutability must be protected by command/query separation, DB permissions, and tests.

## 9. How Does Flush Differ from Commit?

~~~mermaid
sequenceDiagram
    participant UC as Use Case
    participant EM as EntityManager
    participant DB as Database
    UC->>EM: mutate managed entity
    UC->>EM: flush()
    EM->>DB: UPDATE rows
    DB-->>EM: SQL accepted
    Note over UC,DB: Transaction not yet committed
    UC->>EM: commit transaction
    EM->>DB: COMMIT
    DB-->>UC: Commit success
~~~

- **Flush succeeds:** SQL statements were executed/validated by the database within the current transaction; this does not mean committed.
- **Commit succeeds:** transaction confirms state per DB constraints and durability.
- **Rollback after flush:** transactional changes are undone. However, side effects outside the transaction (sent emails, HTTP calls, file writes) **are not rolled back**.
- **Commit can still fail:** deferred constraints, serialization failures, or connection drops can still happen after a successful flush.
- **SQL may run before explicit flush:** e.g., `persist` with certain ID strategies or direct DML operations.

Never publish a `CoursePublished` event to a broker just because `flush()` returned cleanly. If the transaction rolls back afterward, the event has announced a fact that never happened.

## 10. Trace Actual SQL Instead of Guessing from Java Code

Suppose we have a flow:

~~~java
@Transactional
public void editCourse(UUID courseId, UUID lessonId) {
    CourseRow course = entityManager.find(CourseRow.class, courseId);
    course.renameLesson(lessonId, "Introduction to Clean Design");

    long count = entityManager.createQuery(
        "select count(c) from CourseRow c", Long.class
    ).getSingleResult();

    // SQL UPDATE may have flushed before the query,
    // depending on flush mode and affected query spaces.
}
~~~

With Hibernate `AUTO`, a JPQL query overlapping the modified query space can trigger a flush; a non-overlapping query may not flush early. Instead of asserting exact SQL ordering from reading source code, **capture actual SQL** and verify it in integration tests.

An illustrative log:

~~~text
BEGIN
SELECT course_id, ... FROM course_rows WHERE course_id = ?
SELECT lesson_id, title, ... FROM lesson_rows WHERE course_id = ?
-- Java code changes title; no UPDATE at the setter line yet.
UPDATE lesson_rows SET title = ? WHERE lesson_id = ? AND version = ?
SELECT COUNT(*) FROM course_rows
COMMIT
~~~

This is **one possible sequence**, not a guaranteed order for all configurations. Batching, ID generation, flush modes, lazy loading, triggers, and provider optimizations can alter ordering.

### What to Measure

- Actual counts of `INSERT`, `UPDATE`, and `DELETE` statements.
- When they execute relative to flush and commit.
- Which tables and rows changed, and which fields were sent.
- Version values and affected row counts under optimistic concurrency.
- SQL triggered by cascades or collection diffs.
- Whether side effects such as audit/outbox entries are created exactly **once**.
- N+1 queries and unintended `SELECT`s when mappers traverse associations.

**Testing that "save succeeds" does not prove there were no unintended extra DELETEs.**

## 11. Cascade Is Operation Propagation, Not "Sync Everything"

In JPA, cascade describes **lifecycle operations** propagated from a parent to related entities. It does not simply mean "automatically save all objects in a list" in a generic sense.

| CascadeType | When Parent Receives Operation | Primary Meaning |
| --- | --- | --- |
| `PERSIST` | `persist(parent)` | Propagate persist to related children |
| `MERGE` | `merge(parent)` | Propagate merge to related children |
| `REMOVE` | `remove(parent)` | Propagate remove to related children |
| `REFRESH` | `refresh(parent)` | Refresh children per mapping |
| `DETACH` | `detach(parent)` | Detach children from persistence context |
| `ALL` | All operations above | Includes all of them, **not just persist** |

**Cascade is not identical to dirty checking:** a **managed child** with modified fields can be picked up by dirty checking even if the relation does not declare `cascade = MERGE`. Conversely, `cascade = MERGE` affects `merge(parent)` on detached graphs; it is not a global switch turning dirty checking on or off.

**Cascade is also not identical to `FetchType.EAGER`:** cascade controls lifecycle operation propagation, whereas fetch controls how and when data is retrieved. Enabling cascade does not mean children are always loaded upfront.

### Questions Before Enabling Cascade

1. Does the parent truly **own the lifecycle** of the child?
2. Does deleting the parent mean **deleting the child from a business standpoint**?
3. Can the child be referenced or managed independently by another aggregate?
4. Should persisting the parent persist new children, or only link to an existing entity?
5. If a user submits a list omitting an element, does omission mean **delete**, **keep**, or **not provided**?

If you do not know the answers, **do not enable `CascadeType.ALL` "just to be safe."**

## 12. Choosing Cascades by Aggregate Lifecycle Ownership

Suppose a **CourseDraft** has a list of **LessonDraft** items. Draft lessons exist solely as content parts of a course draft, with no independent lifecycle. If the draft is deleted per policy, the LessonDrafts inside it must also be deleted.

In this case, configuring `PERSIST` for new `LessonRow` items and `orphanRemoval` for lessons removed from the aggregate can make sense. However, `REMOVE` or `ALL` still requires care if the domain forbids deleting published courses, or if external archive records must be retained.

Conversely, for `Enrollment → Student`:

- `Enrollment` references an **existing `Student` with an independent lifecycle**.
- Deleting an `Enrollment` does not mean deleting the `Student`.
- `CascadeType.REMOVE` from `Enrollment` to `Student` could delete learner profiles and impact other Enrollments.
- Creating an `Enrollment` does not automatically create a new `Student`.

### Decision Table

| Relationship | Does Parent Own Child Lifecycle? | Suggested Cascade | Warning |
| --- | --- | --- | --- |
| `CourseDraft → DraftLesson` (content part) | Usually yes | `PERSIST`; `orphanRemoval` if removing from root means deleting child | Apply only if domain permits lesson deletion |
| `Enrollment → Student` | No | Avoid `REMOVE`; usually no cascade | `Student` exists independently |
| `Enrollment → CourseOffering` | No | Avoid `REMOVE` | Do not delete Offering when cancelling Enrollment |
| `Order → OrderLine` (full-ownership model) | Usually yes | `PERSIST` and `orphanRemoval` possible | Check accounting history retention obligations |
| `Course ↔ Tag` (many-to-many shared) | No | Never cascade `REMOVE` | Tags may be shared across many courses |
| `Document → Revision` (needs audit) | Related, with special historical lifecycle | Choose per retention policy | Orphan deletion may violate audit rules |

**Cascades do not replace domain invariants.** Even a model with `orphanRemoval = true` must still check whether the user is permitted to delete a lesson, and whether a published lesson can be deleted or only archived.

## 13. JPA Mapping Example: Parent–Child at the Proper Boundary

This is the **adapter's persistence model**, not a domain entity. This JPA/Hibernate example uses assigned UUIDs, field access, and method-controlled collections. Standard JPA imports are abbreviated in snippets.

~~~java
// adapters/persistence/jpa/CourseRow.java
import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "course_drafts")
public class CourseRow {
    @Id
    @Column(name = "course_id", nullable = false)
    private UUID id;

    @Version
    private long version;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "published", nullable = false)
    private boolean published;

    @OneToMany(
        mappedBy = "course",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<LessonRow> lessons = new ArrayList<>();

    protected CourseRow() {
        // JPA constructor.
    }

    public CourseRow(UUID id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
    }

    public UUID id() { return id; }
    public long version() { return version; }
    public String title() { return title; }
    public boolean published() { return published; }

    public List<LessonRow> lessons() {
        return Collections.unmodifiableList(lessons);
    }

    public void renameCourse(String nextTitle) {
        this.title = Objects.requireNonNull(nextTitle);
    }

    public void renameLesson(UUID lessonId, String nextTitle) {
        for (LessonRow lesson : lessons) {
            if (lesson.id().equals(lessonId)) {
                lesson.rename(nextTitle);
                return;
            }
        }
        throw new NoSuchElementException("LESSON_NOT_FOUND");
    }

    public void addLesson(LessonRow lesson) {
        Objects.requireNonNull(lesson);
        if (lesson.course() != null) {
            throw new IllegalStateException(
                "Lesson already belongs to a course"
            );
        }
        lessons.add(lesson);
        lesson.attachTo(this);
    }

    public void removeLesson(LessonRow lesson) {
        if (lessons.remove(lesson)) {
            lesson.detachFromCourse();
        }
    }
}
~~~

~~~java
// adapters/persistence/jpa/LessonRow.java
import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "lesson_rows")
public class LessonRow {
    @Id
    @Column(name = "lesson_id", nullable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private CourseRow course;

    @Column(name = "title", nullable = false)
    private String title;

    protected LessonRow() {}

    public LessonRow(UUID id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
    }

    public UUID id() { return id; }
    public CourseRow course() { return course; }
    public String title() { return title; }

    void attachTo(CourseRow owner) {
        course = Objects.requireNonNull(owner);
    }

    void detachFromCourse() {
        course = null;
    }

    public void rename(String nextTitle) {
        title = Objects.requireNonNull(nextTitle);
    }
}
~~~

**Points to note:**

- `CourseRow` owns **collection control** in Java code, while `LessonRow.course` is the **owning side of the foreign key** in JPA because `@ManyToOne` holds `@JoinColumn`.
- `mappedBy = "course"` designates the parent's collection as the inverse side; it does not mean Hibernate automatically keeps both ends of the Java association in sync regardless of what code you write.
- `addLesson` and `removeLesson` deliberately update **both the collection and the child's reference**.
- `orphanRemoval = true` indicates that a Lesson removed from the association is an orphan to be deleted under the corresponding lifecycle.
- `cascade = PERSIST` persists newly associated Lessons when persisting a new Course.
- `CascadeType.ALL` is not enabled out of habit. Here edits to managed children are picked up by dirty checking; `MERGE` is unnecessary for the managed-row update strategy in use.

### Do Not Arbitrarily Move a Lesson from One Course to Another

When `orphanRemoval` applies, removing from the old parent can schedule a `DELETE`. Re-attaching to another parent in the same transaction is **not a safe, portable owner transfer**. If the business supports moving lessons, implement a dedicated workflow/domain operation and mapping, tested via integration tests on the target provider, rather than assuming `remove + add` always translates to `UPDATE foreign key`.

## 14. Cascade REMOVE, `orphanRemoval`, and `ON DELETE CASCADE` Are Three Different Mechanisms

### 14.1. `CascadeType.REMOVE`

~~~java
@OneToMany(
    mappedBy = "course",
    cascade = CascadeType.REMOVE
)
private List<LessonRow> lessons;
~~~

When calling `entityManager.remove(course)` on a managed `Course`, JPA propagates removal to children per mapping. It does **not** mean removing a `Lesson` from the list automatically deletes it, because removing from a list differs from `remove(parent)`.

### 14.2. `orphanRemoval = true`

~~~java
@OneToMany(
    mappedBy = "course",
    orphanRemoval = true
)
private List<LessonRow> lessons;
~~~

When the association to a child is severed per JPA semantics, the ORM can schedule **DELETE child orphan** at flush. JPA also specifies that orphan removal is not a mechanism for transferring or reassigning an orphaned entity to another parent.

### 14.3. `FOREIGN KEY ON DELETE CASCADE`

~~~sql
ALTER TABLE lesson_rows
ADD CONSTRAINT fk_lesson_course
FOREIGN KEY (course_id)
REFERENCES course_drafts(course_id)
ON DELETE CASCADE;
~~~

When the database deletes the parent row, the database automatically deletes child rows via the foreign key action. This is a **database mechanism**, not JPA lifecycle cascade:

- It triggers even when deleting the parent via raw SQL outside the ORM.
- Hibernate/JPA may not issue individual child `DELETE` statements or run corresponding lifecycle callbacks.
- A persistence context holding those children can become stale if the DB deletes them directly without the ORM knowing.
- Audit, callback, and event behavior can differ from `CascadeType.REMOVE`.

### Exact Comparison

| Action | Cascade REMOVE | `orphanRemoval` | DB `ON DELETE CASCADE` |
| --- | --- | --- | --- |
| `entityManager.remove(parent)` | Propagates JPA remove | May delete children due to lifecycle dependency | Deletes child rows when FK has action |
| Remove child from collection | Not a delete trigger by `REMOVE` alone | Can trigger orphan `DELETE` | No effect if parent row is not deleted |
| Raw SQL `DELETE` parent | Not invoked by JPA | Not invoked by JPA | Triggers if FK is configured |
| JPA callbacks on child | Can run on matching remove path | Can run on orphan remove path | JPA callbacks not guaranteed |
| Interchangeable | No | No | No |

**Never enable all three just to "make sure it deletes"** without checking SQL, callbacks, retention policies, and constraints. Multiple deletion layers can interact unpredictably.

## 15. Orphan Removal: Deletions Must Have Business Meaning

Suppose a `CourseDraft` has three Lessons: A, B, and C. An HTTP `PATCH` sends only a title update for A:

~~~json
{
  "lessons": [
    { "id": "A", "title": "New Title" }
  ]
}
~~~

If the mapper treats the payload as a **full collection replacement**, it can delete B and C due to `orphanRemoval = true`. Yet if the `PATCH` contract states "update only the provided fields," B and C must remain intact.

This is a **lost input semantics** bug causing dangerous write side effects.

### Distinguishing PUT Replacement from PATCH Modification

| Contract | Body Contains Only A | Correct Action |
| --- | --- | --- |
| `PUT` full replacement of lesson list | May intend to delete B and C | Only after verifying permissions and deletion rules |
| `PATCH` updating lesson A | B and C must remain untouched | Update only A |
| `RemoveLesson` command | Delete exact specified lesson | Domain guard + persistence delete |
| Read/list DTO containing only A due to pagination | No write intent | Never merge as a full aggregate |

A safer approach is **naming actions explicitly**: `RenameLessonCommand`, `RemoveDraftLessonCommand`, `ReorderLessonsCommand` instead of "`updateCourse(dto)` and merge every field."

### A Dangerous Transformation

~~~java
// WRONG: Partial DTO treated as the entire graph.
CourseRow detached = mapper.fromRequest(request);
entityManager.merge(detached);
~~~

If the detached graph omits children, cascade `MERGE` and `orphanRemoval` can cause unintended updates or deletions depending on mapping and provider. **Load the managed aggregate**, apply a **guarded domain operation**, and map **only the permitted changes**, rather than merging a client-constructed graph.

## 16. Collection Ownership and Controlling Dirty Checking

With a bidirectional association:

~~~java
course.getLessons().add(lesson);
~~~

this may be insufficient if the owning side `lesson.course` is not set. Hibernate can ignore the link on write, produce a null foreign key, or behave unexpectedly.

**Association-managing methods** should protect both ends:

~~~java
public void addLesson(LessonRow child) {
    if (child.course() != null) {
        throw new IllegalStateException("Already attached");
    }
    lessons.add(child);
    child.attachTo(this);
}
~~~

Do not return a mutable `List<LessonRow>` to arbitrary callers when you want to control the lifecycle.

### Do Not Replace the Managed Collection Wrapper

~~~java
// Error-prone / unintended writes depending on mapping and Hibernate:
managedCourse.setLessons(new ArrayList<>(incomingLessons));
~~~

With Hibernate and `orphanRemoval = true`, swapping the persistent collection reference can make the ORM assume the old collection is no longer referenced by the owner, or mark children as orphans. A safer practice for this style of mapping is to **keep the managed collection and apply a diff** through meaningful add/remove/rename methods while inspecting generated SQL.

**Do not confuse a "UI display list" with the collection truly belonging to the aggregate.** UI reordering, pagination, filtering, and hidden items must never turn into row deletions.

## 17. Pure Domain Aggregate to Separate Deletion and Rename Policies

We define a JPA-independent domain model for a small `CourseDraft`. Draft lessons are value-like data with stable IDs; in a complex domain they can be child entities of the aggregate.

~~~java
// domain/LessonDraft.java
import java.util.*;

public record LessonDraft(UUID id, String title) {
    public LessonDraft {
        Objects.requireNonNull(id);
        Objects.requireNonNull(title);
        if (title.isBlank() || title.length() > 120) {
            throw new IllegalArgumentException("INVALID_LESSON_TITLE");
        }
    }
}
~~~

~~~java
// domain/CourseDraft.java
import java.util.*;

public final class CourseDraft {
    private final UUID id;
    private final boolean published;
    private final List<LessonDraft> lessons;

    private CourseDraft(
        UUID id,
        boolean published,
        List<LessonDraft> lessons
    ) {
        this.id = Objects.requireNonNull(id);
        this.published = published;
        this.lessons = List.copyOf(lessons);

        if (this.lessons.size() > 50) {
            throw new IllegalArgumentException("TOO_MANY_LESSONS");
        }

        Set<UUID> ids = new HashSet<>();
        for (LessonDraft l : this.lessons) {
            if (!ids.add(l.id())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_LESSON_ID"
                );
            }
        }
    }

    public static CourseDraft restore(
        UUID id,
        boolean published,
        List<LessonDraft> lessons
    ) {
        return new CourseDraft(id, published, lessons);
    }

    public UUID id() { return id; }
    public boolean published() { return published; }
    public List<LessonDraft> lessons() { return lessons; }

    public CourseDraft renameLesson(UUID lessonId, String title) {
        List<LessonDraft> next = new ArrayList<>();
        boolean found = false;

        for (LessonDraft lesson : lessons) {
            if (lesson.id().equals(lessonId)) {
                next.add(new LessonDraft(lesson.id(), title));
                found = true;
            } else {
                next.add(lesson);
            }
        }

        if (!found) throw new IllegalArgumentException("LESSON_NOT_FOUND");
        return new CourseDraft(id, published, next);
    }

    public CourseDraft removeDraftLesson(UUID lessonId) {
        if (published) {
            throw new IllegalStateException(
                "PUBLISHED_LESSON_CANNOT_BE_REMOVED"
            );
        }

        List<LessonDraft> next = lessons.stream()
            .filter(l -> !l.id().equals(lessonId))
            .toList();

        if (next.size() == lessons.size()) {
            throw new IllegalArgumentException("LESSON_NOT_FOUND");
        }

        return new CourseDraft(id, published, next);
    }
}
~~~

Example invariants:

- `CourseDraft` has at most 50 lessons.
- Lesson IDs are unique within an aggregate.
- Lesson title is non-blank, at most 120 characters.
- Lessons in a published Course cannot be **deleted** via this command.
- Rename only updates a lesson whose ID exists.

There are no `@Entity`, `CascadeType`, or `EntityManager` references in the domain. Thus `CourseDraft.removeDraftLesson` is purely an **in-memory business transition**; it emits no `DELETE` by itself.

### Permission to Delete and Permission to Edit Are Not the Same

In a real system, domain/application also needs actor and aggregate-version checks. Domain methods check state invariants, while the use case checks whether the actor has permission to edit the course. The adapter must not decide "this instructor has permission" from an isolated SQL attribute when application owns the policy.

## 18. Intentional Mapper: Managed Row ↔ Domain Aggregate

**Read:** persistence adapter loads `CourseRow` + lessons within needed scope, converting to `CourseDraft` after validation. **Write:** use case creates the updated `CourseDraft` via a domain operation; the adapter loads the managed row and applies a controlled diff.

~~~mermaid
flowchart LR
    DB[("course_drafts + lesson_rows")] --> JPA["Managed CourseRow / LessonRow"]
    JPA -->|"map to domain"| DOMAIN["CourseDraft Aggregate"]
    DOMAIN -->|"rename/remove via domain method"| NEXT["Updated CourseDraft"]
    NEXT -->|"controlled diff in adapter"| JPA
    JPA -->|"dirty checking / orphan removal at flush"| DB
~~~

Read mapper example:

~~~java
// adapters/persistence/jpa/CourseRowMapper.java
import java.util.*;

public final class CourseRowMapper {
    public CourseDraft toDomain(CourseRow row) {
        List<LessonDraft> lessonDrafts = row.lessons().stream()
            .map(r -> new LessonDraft(r.id(), r.title()))
            .toList();

        return CourseDraft.restore(
            row.id(),
            row.published(),
            lessonDrafts
        );
    }
}
~~~

**Note:** `published` comes directly from `CourseRow.published()` loaded by the persistence adapter from its column. Never take the flag from the request or "guess" `published=false` to bypass lesson-deletion policy. This snippet shows mapper shape; a production implementation must verify the full schema and all related states.

### Mapper Applies a Diff Rather Than Merging a Request Graph

~~~java
// adapters/persistence/jpa/CourseRowMapper.java (continued)
public void applyDraft(
    CourseDraft desired,
    CourseRow managed
) {
    if (!managed.id().equals(desired.id())) {
        throw new IllegalArgumentException("WRONG_AGGREGATE");
    }

    Map<UUID, LessonRow> missingFromDesired =
        new HashMap<>();

    for (LessonRow row : managed.lessons()) {
        missingFromDesired.put(row.id(), row);
    }

    for (LessonDraft lesson : desired.lessons()) {
        LessonRow existing =
            missingFromDesired.remove(lesson.id());

        if (existing != null) {
            if (!existing.title().equals(lesson.title())) {
                existing.rename(lesson.title());
            }
        } else {
            managed.addLesson(
                new LessonRow(lesson.id(), lesson.title())
            );
        }
    }

    for (LessonRow orphan : missingFromDesired.values()) {
        managed.removeLesson(orphan);
    }
}
~~~

The code above lives **in the persistence adapter**, not the domain. It ensures:

- Lessons with unchanged ID and title are not modified pointlessly.
- Lessons with changed titles update on the managed entity, so dirty checking applies when appropriate.
- New lessons attach to the parent via the method that updates the owning side; `cascade PERSIST` handles the new row per mapping/lifecycle.
- Only lessons intentionally removed from the aggregate are removed from the managed collection so `orphanRemoval` emits `DELETE`.

**Important:** `applyDraft` treats `desired.lessons()` as the **complete snapshot of an aggregate already cleared for modification by the domain**. Never pass a child-omitting `PATCH` request directly as `desired`. If the domain has multiple child types, ordering rules, or complex duplicate rules, expand the mapper and its tests accordingly.

### Cascade `PERSIST` for New Children in a Managed Parent

When a parent is already managed, adding a transient child to an association with `cascade = PERSIST` can be handled by Hibernate/JPA at flush according to cascade-persist semantics, though exact execution timing depends on provider and mapping. If high portability or special lifecycle control is required, the adapter can call `entityManager.persist(child)` explicitly after wiring the association; **never place that call in the domain**.

## 19. Why Not Merge a Detached Graph by Default?

`EntityManager.merge(detached)` does not mean "update only the fields the user picked." It copies state from a detached entity graph into a managed representation according to mapping and cascades; in some cases it inserts new children, drops old children, synchronizes collections, or updates whole rows beyond expectations.

### Error-Prone Example

~~~java
// Request only wanted to rename the course, omitting lessons.
CourseRow detached = requestMapper.toRow(requestBody);
CourseRow managed = entityManager.merge(detached);
~~~

If `detached.lessons` is an empty list because the request omitted lessons, the code cannot tell apart:

- "User wants to delete all lessons."
- "User did not send lessons; leave them intact."
- "Mapper omitted lessons due to lazy loading or projection."

Depending on `cascade MERGE`, `orphanRemoval`, and collection state, merging can cause unexpected writes or deletions.

### Alternative Strategy

1. Controller parses the request into a **specific command** like `RenameLesson`.
2. Use case loads the domain aggregate via the repository.
3. Domain executes guarded behavior.
4. Persistence adapter loads the managed row and applies **the diff for the valid aggregate/operation**.
5. Version checking detects concurrent modifications.
6. Flush and commit occur within a clear transaction boundary.

**`merge` is not a forbidden API.** It fits when you genuinely hold a complete detached graph with verified cascade, ownership, versioning, and orphan-handling semantics. Just do not use it as an automatic "CRUD machine" over unverified inputs.

## 20. One Save Does Not Necessarily Mean One SQL Statement

Suppose a `CourseDraft` has five lessons. The user renames one lesson, adds one lesson, and deletes one lesson (allowed because the course is unpublished).

The adapter applies the diff to the managed graph; Hibernate may issue:

~~~sql
UPDATE lesson_rows
SET title = ?
WHERE lesson_id = ?;

INSERT INTO lesson_rows (lesson_id, course_id, title)
VALUES (?, ?, ?);

DELETE FROM lesson_rows
WHERE lesson_id = ?;
~~~

This is an **illustrative scenario**, not fixed SQL output for every Hibernate configuration. `LessonRow` above had no `@Version`, so the example only filters by ID. If you add a version to children, `UPDATE` can include a version predicate; if the aggregate root version must change when a child changes, you need a mechanism guaranteeing root version updates.

### The Collection Versioning Trap

**Crucial point:** updating `LessonRow.title` might not automatically increment `CourseRow.version` if Hibernate does not consider `CourseRow` itself dirty for that child change. If the use case relies on the **root version** to block two commands concurrently editing the aggregate, you need:

- A mechanism forcing the **root version to increment** when editing children (`OPTIMISTIC_FORCE_INCREMENT` or intentional root update per provider).
- Or per-child versions paired with a different concurrency contract.
- Or transaction locking/coordination across the related change set.

Never assume `@Version` on the root protects every deep change inside the graph. Write **integration tests with two transactions concurrently editing children**.

### SQL Counting Must Match the Operation

A `RenameLesson` command should not delete and re-insert the whole lessons list. If a mapper rebuilds the collection and Hibernate deletes/inserts every row, data can lose stable IDs, break references, and corrupt auditing. Counting SQL statements is a practical check for **unintended side effects**, not merely performance tuning.

## 21. Dirty Checking, Bulk Updates, and Stale State

JPQL bulk `UPDATE`/`DELETE` operations and native SQL can update the database **without synchronizing existing managed entities**.

~~~java
CourseRow row = entityManager.find(CourseRow.class, id);

// Native SQL or bulk JPQL modifies the corresponding row in the DB.
entityManager.createQuery(
    "update CourseRow c set c.title = :title where c.id = :id"
)
.setParameter("title", "New Title")
.setParameter("id", id)
.executeUpdate();

// The managed row object may still hold the old title.
String possiblyStale = row.title();
~~~

**Bulk JPQL DML** does not use per-managed-entity dirty checking or lifecycle callbacks like ordinary entity operations; pay special attention to optimistic versions as well. Mixing bulk updates with a managed graph in the same transaction can cause lost updates or stale reads.

Handling options depending on the case:

- `flush()` pending changes before a bulk operation if consistent ordering is needed.
- `clear()`/`refresh()` affected entities per provider semantics to avoid stale state.
- Avoid bulk DML inside transactions holding many related managed entities without a clear plan.
- Use explicit version predicates and version increments when bulk updates must honor optimistic concurrency.

**Never use a bulk SQL statement to bypass domain invariants.** If business rules depend on each aggregate's lifecycle, use a workflow/algorithm that protects invariants rather than taking a shorter `UPDATE` SQL shortcut.

## 22. Read-Only Queries and Lazy Loading Are Not Guaranteed Safe Zones

A method named `getCourseDetails` can sometimes trigger write SQL if:

- A managed entity in the same transaction was already dirtied earlier.
- A new query causes the provider to flush pending changes in `AUTO` mode.
- A mapper calls a getter on a lazy association, issuing extra `SELECT`s and triggering side-effecting callbacks/helpers.
- Another service in the same transaction called a setter on a managed graph.
- A bulk/native operation left the context state stale.

### A Read-Only Transaction Is Not an Access-Control Mechanism

`@Transactional(readOnly = true)` can affect flush mode and JDBC connection hints in Spring/Hibernate depending on configuration, yet it **does not replace**:

- A DB account granted only `SELECT` privileges for pure read services when needed.
- Separate command/query boundaries.
- Tests asserting zero `INSERT`/`UPDATE`/`DELETE` statements.
- Eliminating domain mutations from query paths.

### Lazy Loading and N+1

A mapper iterating `course.lessons()` across 100 `CourseRow` instances can issue 100 extra `SELECT`s without proper fetching. Optimize inside the adapter using fetch joins, entity graphs, batch sizes, or projections; **do not turn the domain aggregate into a JPA proxy** just for lazy-loading convenience.

**Do not enable `FetchType.EAGER` system-wide** "just to have data ready"; it can produce huge object graphs and uncontrollable SQL. Fetch tuning belongs to persistence adapter and query design.

## 23. Transaction Boundaries: When Is It Safe to Return Success?

Suppose a use case calls a repository to edit `CourseDraft`. If the persistence adapter only updates managed fields and returns `saved`, the caller might mistakenly think the transaction committed. Yet the framework may **flush/commit only after the transaction-wrapped method returns**, where constraint or concurrency errors can still occur.

### Three Result Levels to Distinguish

| Result at Call Time | What Can Be Stated? | What Cannot Be Stated Yet? |
| --- | --- | --- |
| Domain method succeeds | Aggregate invariants permitted the change | DB has written |
| Mapper applies to managed row | Persistence context received planned state | SQL executed / committed |
| `flush()` throws no error | Flushed SQL was accepted by DB inside transaction | Commit is guaranteed to succeed |
| Transaction manager returns after commit | Transaction state is confirmed | Post-commit messages/emails are guaranteed sent |

### Where Do Transactions Live in Clean Architecture?

A manageable pattern:

~~~mermaid
flowchart TD
    CTRL["Controller / Message Handler"] --> DEC["Transactional Use Case Decorator"]
    DEC --> UC["EditCourseDraft Use Case"]
    UC --> PORT["CourseDraftRepository Port"]
    JPA["JPA Repository Adapter"] -.-> PORT
    JPA --> EM["EntityManager / Persistence Context"]
    EM --> DB[("Database Transaction")]
    DEC --> RES["Return result only after<br/>transaction boundary succeeds"]
~~~

**Application does not need to import `@Transactional`** if transactions are started by a composition-root decorator or a `TransactionRunner` port implemented in infrastructure. In some systems, putting annotations on application services is a pragmatic tradeoff, but to keep the Dependency Rule strict, framework annotations should sit in the adapter/bootstrap zone.

### Conceptual Transaction Decorator Pseudocode

~~~typescript
// application/ports/transaction-runner.ts
export interface TransactionRunner {
  run<T>(work: () => Promise<T>): Promise<T>;
}

// infrastructure/transactions/example.ts (conceptual)
export class TransactionalCourseEditor {
  constructor(
    private readonly transaction: TransactionRunner,
    private readonly useCase: EditCourseDraft
  ) {}

  execute(command: EditCourseDraftCommand) {
    return this.transaction.run(
      () => this.useCase.execute(command)
    );
  }
}
~~~

This snippet illustrates the **boundary**, not a ready-made transaction implementation. The implementation must ensure every repository called inside the callback shares the **same transaction/persistence context**, rolls back on error, and commits before the Promise resolves cleanly.

If a use case calls two repositories over two independently auto-committing connections, a superficial `transaction.run` wrapper **creates no shared atomicity**.

## 24. Updating the Aggregate Root Version When Editing a Child

An often-missed risk: a course has `@Version` on `CourseRow`, yet the user modifies only `LessonRow.title`. Hibernate may update the child row **without incrementing `CourseRow.version`** depending on the association type, dirty change type, and mapping.

If the repository contract states "every edit to the `CourseDraft` aggregate checks root version," protect it explicitly:

1. Load the root via `EntityManager.find` or an appropriate query.
2. Check expected version on the root.
3. Apply the domain operation and controlled diff.
4. Request an optimistic lock/version increment on the root when needed.
5. Flush and ensure optimistic lock exceptions translate to conflicts.
6. Commit the transaction before announcing completion.

### JPA/Hibernate Illustration

~~~java
// adapters/persistence/jpa/CourseDraftEditGateway.java
import jakarta.persistence.*;

public final class CourseDraftEditGateway {
    private final EntityManager em;
    private final CourseRowMapper mapper;

    public CourseDraftEditGateway(
        EntityManager em,
        CourseRowMapper mapper
    ) {
        this.em = em;
        this.mapper = mapper;
    }

    // Caller/decorator must supply an active transaction.
    public void stageRename(
        java.util.UUID courseId,
        java.util.UUID lessonId,
        String nextTitle,
        long expectedVersion
    ) {
        CourseRow row = em.find(CourseRow.class, courseId);
        if (row == null) throw new CourseNotFound();

        if (row.version() != expectedVersion) {
            throw new CourseVersionConflict();
        }

        CourseDraft current = mapper.toDomain(row);
        CourseDraft changed =
            current.renameLesson(lessonId, nextTitle);

        mapper.applyDraft(changed, row);

        // Force root version to advance when the operation counts as
        // editing the aggregate root, even if only child fields are dirty.
        em.lock(row, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

        // May trigger SQL/exceptions immediately inside the transaction.
        em.flush();
    }
}
~~~

`CourseNotFound`/`CourseVersionConflict` are illustrative application exceptions that should be properly defined or replaced with a result union in a real project. The `published` flag is fetched by the mapper from the loaded `CourseRow`, never supplied by the caller. A production gateway must check published-course editing policies per action rather than relying solely on ORM annotations.

**Why isn't checking `version` before mapping enough?** Two transactions can both see version 4; without SQL optimistic locking at flush/commit, both can succeed. `OPTIMISTIC_FORCE_INCREMENT` instructs Hibernate/JPA to execute a version check/update at flush/commit, producing a conflict when the snapshot is stale.

### Avoiding Pointless Version Bumps

If a command is a no-op (renaming a title to its exact existing title), the business must decide whether that counts as an edit and increments `version`. Do not force-increment on every read/query or no-op command by default. You can compare domain state before and after and increment only on meaningful changes.

## 25. Constraint Failures Can Surface at Flush or Commit

Some SQL errors do not appear on the line that mutates an object:

~~~java
@Transactional
public void rename(CourseRow course, String title) {
    course.renameCourse(title);
    // Here title might violate a DB UNIQUE constraint.
    // The setter does not necessarily raise a SQL error.

    entityManager.flush();
    // Unique violation may appear here.
    // Some deferred constraints may fail at commit afterward.
}
~~~

Classification table:

| Error | When Can It Surface? | Boundary Handling |
| --- | --- | --- |
| Empty domain title | During domain factory/method check | Invalid command / domain rejection |
| Unique constraint | Flush/commit per DB/constraint | Map to exact business conflict once constraint meaning is confirmed |
| Foreign key | Flush/commit | Often an integrity failure, do not default to "not found" |
| Stale version | Flush/commit, optimistic lock failure | Conflict per repository contract |
| Deadlock / serialization | SQL execution / commit | Controlled full-transaction retry |
| Connection timeout | During query/flush/commit | Infrastructure error; commit outcome may be unknown |
| Event publication failure | Post-commit if published separately | Workflow/outbox; do not arbitrarily alter business outcome |

**Never catch every `PersistenceException` and return `COURSE_ALREADY_EXISTS`.** Even two `UNIQUE` constraints on the same table can represent different business rules; classify specific constraints while avoiding leaking raw DB details outside the API.

### Catching an Exception Does Not Mean the Transaction Is Still Usable

After certain JPA/Hibernate errors, the persistence context/transaction may be marked rollback-only or become unreliable to continue. Typically you must **roll back and start a new transaction** to proceed rather than swallowing the error in the same transaction and calling more repository methods.

### "Unknown Commit Result"

If the DB commits yet the connection drops before the app receives the ACK, the app cannot always tell whether the commit succeeded. Retries must rely on business keys/operation IDs and proper idempotency; never assume "save failed, so no row exists."

## 26. Lifecycle Callbacks and Domain Events Do Not Share the Same Moment

JPA provides callbacks such as `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, and `@PreRemove`. They belong to the persistence lifecycle and can fire during flush/SQL processing **before the transaction commits successfully**.

### Mistake: Sending Emails Inside a Callback

~~~java
@Entity
public class CourseRow {
    // ...
    @PostUpdate
    void afterUpdate() {
        // DO NOT send emails or HTTP requests here.
        // The current transaction can still roll back.
    }
}
~~~

A business-meaningful `CoursePublished` event must only be published as a fact **after commit**. To avoid losing events if the process crashes between DB commit and broker publish, use a **transactional outbox**.

### Illustrative Outbox

~~~mermaid
sequenceDiagram
    participant UC as PublishCourse Use Case
    participant AD as Persistence Adapter
    participant DB as Database Transaction
    participant R as Outbox Relay
    participant B as Broker
    participant C as Consumer

    UC->>AD: request publish
    AD->>DB: Update course + INSERT outbox event
    DB-->>AD: Commit success
    AD-->>UC: Published
    R->>DB: Poll unpublished outbox
    R->>B: Publish CoursePublished
    B-->>C: Delivery may repeat
    C->>C: Deduplicate eventId
~~~

- Domain emits **event intent** per policy without calling the broker.
- Persistence adapter writes the aggregate and outbox row in the **same transaction**.
- Relay publishes after commit and retries on broker failures.
- Consumers handle duplicate delivery rather than assuming natural "exactly once" across DB, broker, and email.

**`flush()` is not a safe point to emit external domain events** because SQL has run while the transaction has not yet confirmed success.

## 27. Audits, Triggers, and Hidden Database Side Effects

Hibernate is not the only source of side effects:

- Database triggers can update audit columns or related tables when an `UPDATE` runs.
- `ON DELETE CASCADE` can delete extra rows while ORM SQL logs show only the parent `DELETE`.
- Generated columns/defaults can alter the actual stored values.
- Sequences may consume values even if the transaction later rolls back; contiguous IDs are not guaranteed.
- ORM event listeners can create audit records or call external services; avoid non-transactional side effects in callbacks.

### Why SQL Logs Alone May Be Insufficient

A single statement:

~~~sql
DELETE FROM course_drafts WHERE course_id = ?;
~~~

can trigger cascading deletes via foreign keys and triggers **inside the database**. To verify true effects, tests should **count rows before and after transaction commit** across related tables, not merely inspect ORM-logged `DELETE` statements.

### Auditing Must Be an Explicit Business/Infrastructure Requirement

If lesson deletion history must be preserved for legal or reconciliation reasons, `orphanRemoval = true` may be **inappropriate** even though `Lesson` belongs to `CourseDraft`. Model `ARCHIVED`/soft delete and an explicit domain archival behavior instead of a hard delete.

Do not add soft delete merely out of fear of cascades; it introduces new obligations around unique constraints, query filters, retention, and data restoration. Choose based on real policy.

## 28. Testing Three Milestones: Object Mutation, Flush, and Commit

Tests must verify **the right timing and the right amount of written data**.

### 28.1. ORM-Free Domain Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.junit.jupiter.api.Test;

class CourseDraftDomainTest {
    @Test
    void publishedCourseCannotRemoveLesson() {
        UUID courseId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        CourseDraft published = CourseDraft.restore(
            courseId,
            true,
            List.of(new LessonDraft(lessonId, "Domain Layer"))
        );

        assertThrows(
            IllegalStateException.class,
            () -> published.removeDraftLesson(lessonId)
        );
    }

    @Test
    void renameDoesNotDeleteOtherLessons() {
        UUID a = UUID.randomUUID();
        UUID b = UUID.randomUUID();

        CourseDraft draft = CourseDraft.restore(
            UUID.randomUUID(),
            false,
            List.of(
                new LessonDraft(a, "A"),
                new LessonDraft(b, "B")
            )
        );

        CourseDraft renamed = draft.renameLesson(a, "New A");

        assertEquals(2, renamed.lessons().size());
        assertEquals("B", renamed.lessons().get(1).title());
        assertEquals("A", draft.lessons().get(0).title());
    }
}
~~~

Domain tests verify `CourseDraft` policy, **not** that Hibernate generates the right SQL.

### 28.2. Integration Test: Flush Then Rollback

Tests should manage transactions explicitly rather than letting Spring Test auto-rollback and treating that as commit verification.

~~~java
// Pseudocode with EntityManager + TransactionTemplate.
// A real fixture must set up schema, seed data, and cleanup.

transactionTemplate.executeWithoutResult(status -> {
    CourseRow managed = entityManager.find(
        CourseRow.class,
        existingCourseId
    );

    managed.renameCourse("New Title");
    entityManager.flush();

    // Here SQL UPDATE may have been executed by the DB.
    // Inspect the row inside this same transaction if needed.

    status.setRollbackOnly();
});

// Open a new transaction and verify the row still has the old title.
// Do not check only that the managed object still holds the new title.
~~~

`setRollbackOnly` prevents the transaction from committing transactional changes. If code has an email-sending callback during flush, that email **is not rolled back**—making this a useful test/fault-injection check for out-of-DB side effects.

### 28.3. Real Commit and Reading from a Fresh Context

~~~java
transactionTemplate.executeWithoutResult(status -> {
    CourseRow managed =
        entityManager.find(CourseRow.class, existingCourseId);

    managed.renameCourse("Committed Title");
    // No save call on the managed entity.
});

// After transaction commit, read using a fresh EntityManager/context.
String storedTitle = transactionTemplate.execute(status -> {
    entityManager.clear();
    return entityManager.find(
        CourseRow.class, existingCourseId
    ).title();
});

assertEquals("Committed Title", storedTitle);
~~~

This is a test sketch using `TransactionTemplate`; it assumes `entityManager` is transaction-scoped and fixtures are properly prepared. For integration tests with true isolation, prefer reading through a new persistence context or independent DB query so first-level cache never masks results.

### Careful with `@DataJpaTest`

Spring Data JPA tests typically wrap tests in transactions and roll them back by default. A test passing because `flush()` ran does not prove production code **commits** cleanly, especially with deferred constraints or post-commit events. Write dedicated tests for anything requiring verification across **real transaction commits**.

## 29. Testing Cascades and `orphanRemoval` with Concrete Scenarios

Do not check only Java `List` size; inspect actual rows:

| Action | Database Expectation |
| --- | --- |
| Persist new Course with 2 Lessons | 1 Course `INSERT`, 2 Lesson `INSERT`s per mapping |
| Rename 1 managed Lesson | Appropriate Lesson `UPDATE`, no full `DELETE`/`INSERT` |
| Remove 1 Lesson on unpublished Course | Deletes exact 1 Lesson if policy permits |
| `PATCH` renaming only A | B and C still exist |
| Delete Course when deletion is domain-forbidden | Zero `DELETE`s on Course or children |
| Delete Course under permitted retention policy | Correct cascade/delete mechanism, verify related audits |
| Association to shared `Student` or `Tag` | Never delete `Student`/`Tag` when `Course`/`Enrollment` is deleted |
| Rollback after orphan removal flush | Child still exists after rollback |
| Raw SQL delete Course with FK `ON DELETE CASCADE` | Verify children actually deleted; do not rely on ORM callbacks |

### An Independent Test for "`PATCH` Does Not Mean Delete"

~~~java
// Integration test pseudocode.
CourseDraft before = repository.load(courseId).aggregate();

CourseDraft after = before.renameLesson(
    lessonAId, "New Name A"
);
repository.store(after, expectedVersion);
commitTransaction();

List<UUID> allLessonIds = queryLessonIds(courseId);

assertEquals(
    Set.of(lessonAId, lessonBId, lessonCId),
    new HashSet<>(allLessonIds)
);
~~~

This test should run against a **real database** if the system uses FK cascades, triggers, or JPA provider-specific orphan semantics. A mock repository will not catch a mapper bug deleting B and C.

### Do Not Hardcode Rigid SQL Statement Counts Across All Providers

Hibernate uses batching, dynamic updates, and query optimizations. Tests can assert a reasonable upper bound or verify **zero gratuitous `DELETE`/`INSERT`s**, then check committed state. If asserting exact SQL for a regression, pin provider version and configuration explicitly to avoid brittle tests.

## 30. Concurrency Tests: Dirty Checking Does Not Prevent Lost Updates

Two transactions both load a Lesson (or Course aggregate) at version 7 and rename it to two different titles:

~~~text
T1: load Course version 7, Lesson A = "Old Name".
T2: load Course version 7, Lesson A = "Old Name".
T1: rename A = "Name from instructor 1".
T2: rename A = "Name from instructor 2".
T1: flush + commit -> succeeds, root version 8.
T2: flush + commit -> must conflict if contract requires.
~~~

**Dirty checking only detects changes to write; it does not resolve lost updates.** If the child row lacks a version and the root version stays unchanged, a plain `UPDATE` can let T2 overwrite T1.

### Guarantees at the Repository Boundary

- Have `@Version` and a mechanism forcing root version increments on every command modifying the aggregate.
- Or use appropriate database locks / conditional updates.
- When stale, the adapter returns conflict per contract; never auto-retry by overwriting newer data.
- Tests use **two genuinely separate transactions/connections**, not two sequential method calls on the same `EntityManager`.
- If the provider blocks T2 via an optimistic lock exception at flush/commit, translate the error at the adapter/application boundary.

### Versions Do Not Protect Every Cross-Aggregate Rule

A Course version check protects changes within Course's contract. It does **not** automatically protect Enrollment and Booking aggregates in another table or service. Invariants like remaining seats or uniqueness need dedicated transactions, constraints, or gateways.

### Bulk DML Cases

If the system runs `UPDATE lesson_rows SET title = ...` outside the ORM without bumping the root version, a transaction holding Course version 7 can still overwrite that update. Every write path must follow the same version/locking policy or an appropriate coordination mechanism.

## 31. Testing "Queries That Do Not Write": Controlling Side Effects

A `GetCourseDetails` feature should be read-only. Yet the same persistence context might hold a previously dirtied managed entity, and a query might flush those changes.

Testing steps:

1. Open a test transaction containing a managed entity.
2. Intentionally mutate the entity before running a query, observing SQL under the configured flush mode.
3. Confirm the normal query path creates no dirty changes of its own.
4. Exercise the full controller/use-case path to catch listeners or helpers that trigger writes.
5. Separate command and query transactions where appropriate; never rely entirely on `readOnly`.
6. Verify DB roles/permissions when a service must hold strictly `SELECT` privileges.

### Counting `UPDATE`s Alone Is Insufficient

A `SELECT` can trigger side effects in stored functions/procedures or materialized view refreshes depending on the database; a DB trigger can emit extra operations when the ORM runs a single `UPDATE`. Control **permissions, transaction semantics, and final data state**.

### Domain Events Inside Getters Are a Design Smell

A `getLessons()` getter should never silently emit events, mutate status, or send notifications. Domain behaviors should have explicit names like `publishCourse` or `removeDraftLesson`. That lets adapters and tracing predict command effects without depending on getters called by ORM dirty checking.

## 32. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Improvement |
| --- | --- | --- |
| `@OneToMany(cascade = ALL)` on every relation | Can delete or merge shared entities | Choose cascade by ownership and lifecycle |
| Enabling `orphanRemoval` just to "avoid calling delete" | Partial payloads can cause mass deletions | Domain remove command + controlled diff |
| Passing HTTP DTO straight to `entityManager.merge` | Omitted data interpreted as full graph | Parse command, load managed, map intentionally |
| Controller returns JPA entity directly | Leaks proxies, lazy data, cascade state to UI | Response DTO / view model |
| Domain imports `@Entity`/`EntityManager` | Infrastructure coupling and dirty side effects | Pure domain model + persistence adapter |
| Treating `save()` as DB commit | Subsequent flush/commit errors get missed | Clear transaction boundary and return semantics |
| Treating `flush()` as commit | External events may be published falsely | Post-commit outbox with crash handling |
| Catching every DB error as `ALREADY_EXISTS` | Wrong business outcome | Classify specific constraint/driver errors |
| Mutating detached object expecting auto-update | No dirty checking from old context | Load managed/apply diff or explicit operation |
| Using old detached instance after `merge` | State/version lags behind managed copy | Use returned managed instance or avoid `merge` |
| Replacing entire managed collection wrapper | Unexpected orphan/cascade behavior | Keep wrapper and apply diff |
| Updating only inverse side of association | FK fails to update properly | Sync owning side and collection |
| Deleting parent without checking retention | Loses audit/child data | Domain policy + lifecycle-aligned FK/cascade |
| Implicitly expecting DB `ON DELETE CASCADE` to fire JPA callbacks | Callbacks/audits behave unexpectedly | Distinguish DB cascade from ORM lifecycle |
| Editing children while placing `@Version` only on parent | Root version may not increment | Force increment or alternative concurrency design |
| Mixing bulk JPQL `UPDATE` with managed graph | Stale entity state, bypasses callbacks/version | Flush/clear/refresh and test policy |
| Enabling `FetchType.EAGER` to dodge lazy errors | N+1 / huge graphs and excessive queries | Query-specific fetch / projection |
| Sending email inside `@PostUpdate` | Rollback cannot undo email | Post-commit outbox |
| Testing only setters without testing SQL/rollback | Misses unintended `UPDATE`/`DELETE`s | Integration tests against real DB |
| Testing only `@DataJpaTest` rollback | Fails to prove production commits | Commit/transaction-boundary tests |
| Treating `@Transactional(readOnly=true)` as a write lock | Hint is not a permission | Query design, DB privileges, audit |
| Adapter runs direct SQL without obeying root version | Lost updates, breaks concurrency contract | Single write policy across all paths |

**You do not need to eliminate all ORM magic.** Dirty checking and cascades can be very helpful when used **intentionally**, encapsulated inside adapters, backed by contracts, SQL observation, and integration tests. The problem is letting them silently dictate business policy.

## 33. How to Refactor a Persistence Mapping with Unexpected Write Side Effects

A legacy system contains this code:

~~~java
@Transactional
public CourseRow updateCourse(UUID id, CourseRequest request) {
    CourseRow course = em.find(CourseRow.class, id);
    mapper.copyEveryField(request, course);
    course.setLessons(mapper.toLessons(request.getLessons()));
    return course;
}
~~~

Risks:

- Controller/mapper can receive a partial request and **delete** omitted lessons.
- Collection wrapper is replaced; Hibernate may apply unintended orphan semantics.
- No domain guard for `published`.
- Method returns a JPA entity, tying output to the DB model.
- Root version may not increment when only a child changes.
- Tests have no visibility into what SQL actually runs.

### Controlled Refactoring Process

1. **Measure current behavior:** record SQL, modified tables, row counts, and flush/commit timing.
2. **Lock down business semantics:** `PATCH`, `PUT`, remove, rename, and reorder mean different things.
3. **Model domain operations:** create `RenameLesson`, `RemoveDraftLesson`, `PublishCourse`.
4. **Separate command/result DTOs from JPA entities:** validate at runtime in HTTP/CLI adapters.
5. **Define repository ports:** load domain aggregate, save with expected version; never expose `EntityManager`.
6. **Create a separate persistence model if needed:** `CourseRow` and `LessonRow` in adapter; restrict mutations to methods.
7. **Choose cascades by lifecycle:** do not default to `ALL`; enable orphan removal only when deletion is truly intended.
8. **Replace graph merge with controlled diff:** preserve stable IDs; add/rename/remove only as permitted by domain.
9. **Establish transaction boundaries:** know which method commits and how flush/commit errors are classified.
10. **Protect root version:** check/force-increment when child edits fall under the aggregate version contract.
11. **Use outbox for post-commit events:** remove email sending from entity callbacks.
12. **Write domain → mapper → integration tests:** SQL counts, rollbacks, version conflicts, partial `PATCH`.
13. **Audit bulk write paths:** prevent direct-update jobs from skewing versions/invariants.
14. **Maintain API compatibility:** presenter converts domain results into responses without returning ORM rows.
15. **Remove old update paths:** leave only guarded, tested write paths.

A successful refactor is measured not by having fewer mappers, but by the ability to **predict and verify every `INSERT`/`UPDATE`/`DELETE` produced by each command**.

## 34. Practice Exercises

### Exercise 1 — Where Does Dirty Checking Happen?

A method loads a managed `CourseRow`, changes `title`, and never calls `save`; the transaction commits cleanly. Can the database be updated?

**Hint:** Yes. Dirty checking can emit an `UPDATE` at flush/commit. Preconditions are that the entity is managed and the transaction/provider matches; never claim every no-op setter always produces an `UPDATE`.

### Exercise 2 — Detached Entity

A JPA entity is loaded in transaction A, then mutated after A closes; no transaction B reapplies the changes. Does the database update automatically?

**Hint:** No. A detached object is no longer tracked by context A. To persist, load managed and apply a domain command, or use `merge` with proper semantics.

### Exercise 3 — Dangerous `CascadeType.REMOVE`

`Enrollment` has `@ManyToOne(cascade = REMOVE)` pointing to `Student`. What can happen when deleting `Enrollment`?

**Hint:** JPA can propagate removal to `Student`—an aggregate with an independent lifecycle. Remove this cascade; never let deleting an `Enrollment` drag down a `Student`.

### Exercise 4 — Orphans Caused by `PATCH`

`PATCH` sends only lesson A; the mapper replaces the entire collection and `orphanRemoval` is enabled. B and C get `DELETE`d. What went wrong?

**Hint:** Failing to distinguish partial updates from full replacement. Parse specific actions, load the domain aggregate, rename only A, and apply a controlled diff.

### Exercise 5 — Flush Before Query

Inside a transaction, `CourseRow` is mutated and then a related JPQL query runs before commit. Is the query guaranteed not to emit a SQL `UPDATE`?

**Hint:** No. `AUTO` flush mode may issue an `UPDATE` prior to the query so the query observes consistent state.

### Exercise 6 — Flush Then Crash

The application calls `flush`, publishes a `CoursePublished` message, and then the transaction rolls back. What is wrong?

**Hint:** The message announced an uncommitted event. Use a transactional outbox written in the same transaction and relayed post-commit, with idempotent consumers.

### Exercise 7 — Root Version Unchanged

`CourseRow` has `@Version`; `LessonRow` has no version. Two admins concurrently edit the same Lesson's title; both commits succeed. Why?

**Hint:** Dirty checking on a child does not automatically bump the root version. Use optimistic force increment, child versions, or appropriate locking, and test with two concurrent transactions.

### Exercise 8 — Bulk Update Makes Context Stale

JPA manages `CourseRow` with title = `"A"`. A bulk JPQL update changes the title to `"B"`. Calling the getter on `CourseRow` still returns `"A"`.

**Hint:** Bulk DML can bypass the persistence context; refresh or clear strategically, and avoid mixing unversioned write paths.

### Exercise 9 — Deleting Parent with Raw SQL

The database has FK `ON DELETE CASCADE`, and a `Course` is deleted via direct SQL. Is `Lesson`'s `@PreRemove` guaranteed to run?

**Hint:** No. DB cascades and JPA callbacks are separate mechanisms; if auditing is required, design it independently of assuming JPA callbacks run.

### Exercise 10 — Read-Only Still Writes

A query method is marked `readOnly=true`, yet an earlier entity in the same context was dirty. The author believes no write SQL can occur.

**Hint:** A read-only hint is not an absolute permission lock. Understand provider flush modes, separate command/query boundaries, and test/restrict database privileges.

### Exercise 11 — Mapper Auto-Deletes Collection

A mapper compares a paginated UI list against the entire persisted collection and deletes every child not present in that page.

**Hint:** A page is just a read projection, not a full aggregate snapshot. Never use it as a synchronization target.

### Exercise 12 — Constraint Failure at Commit

A method wraps `entityManager.flush()` in `try/catch`. Flush succeeds, yet commit fails on a deferred constraint. The method already sent an email.

**Hint:** Flush is not commit. Define clear transaction boundaries and use an outbox whenever emails depend on committed events.

## 35. Persistence Mapping Control Checklist

Before merging a persistence mapping change, verify:

- **Domain boundaries:** Do entities/domain aggregates avoid ORM annotations and `EntityManager`?
- **Lifecycle:** Which state are objects in—new, managed, detached, or removed?
- **Transactions:** Who opens, commits, and rolls back; could self-invocation bypass proxy annotations?
- **Dirty checking:** Which fields/collections are tracked, and are there unintended mutations in getters/mappers?
- **Flush timing:** Which queries can trigger flush; could ID strategies generate SQL early?
- **Commit semantics:** Is a `saved` result announced only after commit succeeds?
- **Cascades:** Does each `PERSIST`/`MERGE`/`REMOVE` genuinely match ownership?
- **Orphans:** Does removing a child from a collection legitimately authorize deletion in the domain?
- **Associations:** Are both the FK owning side and inverse collection synchronized?
- **Database cascades:** Is `ON DELETE CASCADE` present; do audits/callbacks rely on ORM paths?
- **Collection diffing:** Are IDs kept stable without pointless delete/recreate churn?
- **PATCH:** Do absent fields, nulls, empty lists, and partial pages have explicit semantics?
- **Rehydration validation:** Are bad rows, enums, and timestamps blocked when building domain aggregates?
- **Version:** Do child edits bump the root version when the contract requires it?
- **Bulk SQL:** Does it bypass lifecycle callbacks, dirty checking, or optimistic locking?
- **Unique/FK:** Are constraint errors properly classified instead of masked as fake business results?
- **Unknown commit:** Can retries verify via business/operation keys safely?
- **Outbox:** Are events written in the same transaction and deduplicated by consumers?
- **Observability:** Are SQL logs/counters and actual written/deleted row counts inspected?
- **Integration tests:** Are flush, rollback, real commit, optimistic conflicts, and orphan cases tested?
- **Compatibility:** Are there contract tests covering mapping across Hibernate/provider/schema changes?
- **Queries:** Could read-only paths cause dirty changes or unintended N+1 queries?

Good designs make **side effects visible** rather than forcing the ORM to stop all automation. Automation is safe only when every behavior is explainable through verified contracts.

## 36. Summary

**Dirty checking** lets Hibernate/JPA detect changes to managed entities and emit SQL when appropriate. **Cascade** propagates lifecycle operations across persistence entities. **Orphan removal** governs a child's lifecycle when dropped from an association. **Flush** turns pending changes into SQL within a transaction, yet **is not commit**. **Commit** confirms transactional results; failures or rollbacks can still occur after flush.

In **Clean Architecture**, the domain aggregate decides **what is allowed to change**, while the persistence adapter decides **how to map and write those changes** using ORM/SQL. Repository ports express data contracts, application use cases orchestrate, composition roots wire transactions/implementations, and presenters stay independent of JPA entities.

Three principles worth remembering:

1. **Choose cascades by lifecycle ownership, not ORM convenience.** Shared children like `Student`/`Tag` must not be deleted because another parent is deleted.
2. **Map specific business actions rather than blindly merging request graphs.** Use factories, domain guards, and controlled diffs to avoid unintended `DELETE`/`UPDATE`s.
3. **Verify write timing with integration tests.** Confirm dirty checking, flush, commit, rollback, version checks, database cascades, and outbox behavior against real infrastructure rather than guessing from a method named `save`.

When those boundaries are sharp, frameworks and databases can change without dragging business policy along, and the team can **accurately predict which write operations each command will produce**.
