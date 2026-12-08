# Clarifying Ownership and Invariants of a Data Model

An online learning platform has classes capped at 30 seats. Two students register for the last seat almost simultaneously. Both requests read one remaining seat, both write the enrollment successfully, and the system ends up with 31 students. Another bug happens when the same student retries a request due to a slow network: the system creates two enrollment records. Individual statements may look valid, yet **the data model lacks a single place consistently enforcing its rules**.

In the **Practice** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson focuses on clarifying **who owns the data, who is allowed to modify it, and which invariants must always hold**. When ownership and invariants are explicit, code is easier to understand, tests become targeted, and changes rarely introduce drift across components.

A good data model does more than describe fields and relationships. It also expresses **meaning, lifecycle, update authority, and validity conditions** of data across the system.

## 1. What Are Data Ownership and Invariants?

These two concepts are related yet answer two different questions.

- **Data ownership:** the component, aggregate, or team responsible for defining the data's meaning, authorizing modifications, and upholding its contracts.
- **Invariant:** a condition that must always remain true at the boundaries the model promises—such as remaining seats never being negative or a student never having two active enrollments in the same class.

For example, a class owns its capacity and enrollment list. The rule "active enrollments never exceed capacity" is an invariant. An enrollment API may orchestrate requests, but if any controller can decrement seat counts on its own, ownership of the rule has fragmented.

### 1.1. Distinguishing Data, Consumers, and Owners

A piece of data may be read by many components while still needing one authoritative decision-maker for updates.

| Concept | Question | Example |
| --- | --- | --- |
| **Consumer (reader)** | Which component needs to read the value? | Course page displaying remaining seats |
| **Writer** | Which component performs modifications? | Enrollment service writing enrollments |
| **Owner** | Who defines semantics and change rules? | Component managing enrollment lifecycle and capacity |
| **Source of truth** | Where is the canonical state when copies diverge? | Course management service database |
| **Projection / read model** | Which copy serves reads or reporting? | Seat-count cache shown on the homepage |

A system can have many consumers and many read models. What matters is **never letting multiple components unilaterally decide state for the same data without coordination rules**.

### 1.2. Invariants Differ From Single-Input Validation

Validation typically inspects one input at a single point in time: non-blank name, positive quantity, valid email format. Invariants describe conditions that model state must preserve across every valid operation.

| Input Validation | State Invariant |
| --- | --- |
| `quantity > 0` | Total tickets sold never exceed capacity |
| `discount >= 0` | Total payable never becomes negative under policy |
| `studentId != null` | A student never holds two active enrollments in the same class |
| `newStatus != null` | Orders transition only through permitted states |
| File has a valid extension | File resources are referenced only once stored and authorized |

Individual inputs can be valid while a sequence of operations still breaks an invariant. For example, two requests each have quantity 1, yet together claim the final seat. Therefore, reviews must inspect **prior state, transition operations, and post-state**.

## 2. Start by Defining Data Meaning and Lifecycle

Before creating Java classes or SQL tables, describe the data in domain terms.

For a course enrollment system, we might have:

- **Course:** a specific course or class offering with capacity and registration window.
- **Student:** a learner with an identity on the platform.
- **Enrollment:** one registration of one student into one class.
- **WaitlistEntry:** a request to wait when a class is full, if waitlisting is supported.
- **EnrollmentEvent:** an event announcing a confirmed state change.

Table and class names do not establish ownership by themselves. You must clarify **who creates, who modifies, who cancels, who reads, and when data expires**.

### 2.1. Building a Lifecycle Table

| Data | When Created? | Who Can Modify? | End-of-Lifecycle Condition |
| --- | --- | --- | --- |
| Course | Manager creates a class | Course management | Archived/closed per policy |
| Student | Learner account created | Identity/account service | Deactivated or deleted per data policy |
| Enrollment | Registration accepted | Enrollment service | Cancelled, completed, or expired per rules |
| WaitlistEntry | Learner joins waitlist | Waitlist owner | Invited, withdrawn, or expired |
| EnrollmentEvent | Enrollment change committed | Outbox/publisher flow | Processed or retention-expired per policy |

This table surfaces crucial questions: when a course is cancelled, are enrollments deleted, transitioned in status, or retained for audit? Blindly cascade-deleting everything can wipe out reports and student history.

### 2.2. Defining Write Authority

A helpful rule of thumb is **each critical rule has a single decision owner**. The entire system need not have only one writer, yet every write path must obey the same contract.

For example:

- Course management owns capacity changes.
- Enrollment service owns accepting, cancelling, and transitioning enrollment state.
- Identity service owns student identity.
- Notification service owns sending emails, yet never decides whether an enrollment is valid.
- A read model may store a copy of seat counts for display, yet must never serve as the final authority for accepting enrollments.

If the notification service receives an enrollment event, it is authorized to send a notification per contract. It should never decrement capacity or mutate enrollment status.

## 3. Choosing the Right Invariant Boundary

Not all invariants share the same scope. Some govern a single value; others span multiple rows or multiple services.

| Scope | Example Invariant | Suitable Enforcement Place |
| --- | --- | --- |
| **Value object** | Non-negative money, non-blank ID | Constructor/factory of the value type |
| **Entity** | Status transitions follow valid rules | Entity behavior methods |
| **Aggregate** | Active enrollments do not exceed class capacity | Aggregate root and transaction saving the aggregate |
| **Database** | No duplicate class-student pair; foreign keys exist | Unique constraints, foreign keys, check constraints |
| **Cross-aggregate** | A student does not exceed platform-wide enrollment limits | Appropriate transaction/constraint or controlled orchestration |
| **Cross-service** | A logical payment is never charged twice | Idempotency, source of truth, and inter-service contracts |

These layers complement each other. Java validation improves error messages and keeps in-memory models valid; database constraints protect against concurrent writers and alternative write paths.

### 3.1. Do Not Cram Everything Into One Giant Aggregate

An aggregate is a consistency boundary within which related rules are enforced as a unit. Bundling all students, all courses, enrollments, and notifications into one aggregate forces every tiny operation to load and lock too much data.

Conversely, splitting every field into an independent aggregate leaves critical invariants unprotected within a single transaction.

Boundary selection questions:

1. Which data must change together to avoid invalid intermediate states?
2. Which rules must hold immediately when an operation finishes?
3. Where is eventual consistency acceptable?
4. Do data size and update frequency allow loading them together?
5. Which component holds enough context to decide the change?

### 3.2. Example Boundary for Class Enrollment

An initial model might establish:

- `CourseRoster` owns capacity and the set of active enrolled students.
- `Student` is referenced by ID; the roster does not own the full personal profile.
- `Enrollment` holds status and timestamp for a single registration.
- `Notification` is a side effect triggered from confirmed events.

You do not have to use these exact classes in every project. What matters is **capacity rules are not decided independently in multiple places**, and **profile-editing authority does not leak into enrollment merely because of a foreign key**.

## 4. Java 17 Example: Roster Model Enforcing Local Invariants

Let us build a pure model expressing enrollment rules within the scope of a loaded roster. This example demonstrates **in-memory invariants**; it does not yet solve multi-process concurrency or durable persistence.

File `CourseRoster.java`:

```java
package com.example.datamodel;

import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class CourseRoster {
    public record CourseId(UUID value) {
        public CourseId {
            Objects.requireNonNull(value, "value");
        }
    }

    public record StudentId(UUID value) {
        public StudentId {
            Objects.requireNonNull(value, "value");
        }
    }

    public enum EnrollmentStatus {
        ENROLLED,
        ALREADY_ENROLLED,
        COURSE_FULL
    }

    public record EnrollmentDecision(
            EnrollmentStatus status,
            CourseRoster roster) {}

    private final CourseId courseId;
    private final int capacity;
    private final Set<StudentId> enrolledStudents;
    private final long version;

    public CourseRoster(
            CourseId courseId,
            int capacity,
            Set<StudentId> enrolledStudents,
            long version) {

        this.courseId = Objects.requireNonNull(courseId, "courseId");
        this.enrolledStudents =
                Set.copyOf(Objects.requireNonNull(
                        enrolledStudents, "enrolledStudents"));

        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "capacity must be non-negative");
        }
        if (this.enrolledStudents.size() > capacity) {
            throw new IllegalArgumentException(
                    "enrolled students exceed capacity");
        }
        if (version < 0) {
            throw new IllegalArgumentException(
                    "version must be non-negative");
        }

        this.capacity = capacity;
        this.version = version;
    }

    public EnrollmentDecision enroll(StudentId studentId) {
        Objects.requireNonNull(studentId, "studentId");

        if (enrolledStudents.contains(studentId)) {
            return new EnrollmentDecision(
                    EnrollmentStatus.ALREADY_ENROLLED, this);
        }

        if (enrolledStudents.size() >= capacity) {
            return new EnrollmentDecision(
                    EnrollmentStatus.COURSE_FULL, this);
        }

        var updated = new java.util.HashSet<>(enrolledStudents);
        updated.add(studentId);

        return new EnrollmentDecision(
                EnrollmentStatus.ENROLLED,
                new CourseRoster(courseId, capacity, updated,
                        Math.addExact(version, 1L)));
    }

    public CourseId courseId() {
        return courseId;
    }

    public int capacity() {
        return capacity;
    }

    public int enrolledCount() {
        return enrolledStudents.size();
    }

    public int availableSeats() {
        return capacity - enrolledStudents.size();
    }

    public long version() {
        return version;
    }

    public Set<StudentId> enrolledStudents() {
        return enrolledStudents;
    }
}
```

### 4.1. Invariants Protected by This Class

- `courseId` is non-null.
- `capacity` is non-negative.
- Student set is non-null and contains no null elements; `Set.copyOf` creates an unmodifiable copy.
- Enrolled student count never exceeds capacity.
- `version` is non-negative.
- A student cannot appear twice in the set.
- `enroll` returns a new roster on success; the old roster stays unmodified.

Using immutable state assures readers that once an instance is created, its internal state cannot change. It also simplifies testing because operation outputs are simply new values.

### 4.2. What This Class Does Not Protect Yet

This is not a complete solution for a multi-node enrollment system:

- Two requests can load the same roster version and both produce a new roster claiming one seat.
- If both outcomes are saved without checking version, one update can overwrite the other.
- `Set` prevents duplicates only within a single instance; the database still needs a uniqueness constraint.
- Writing the roster, creating the enrollment, and recording the event intent require an appropriate transaction.
- If capacity can decrease, rules are needed when current enrollments already exceed the new capacity.

**In-object invariants protect only object scope.** Reviews must trace persistence and concurrency boundaries to see what else is required.

## 5. Testing Invariants Instead of Internal Structure

File `CourseRosterTest.java` using JUnit 5:

```java
package com.example.datamodel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class CourseRosterTest {
    private static CourseRoster.StudentId student(String value) {
        return new CourseRoster.StudentId(UUID.fromString(value));
    }

    private static CourseRoster roster(
            int capacity,
            CourseRoster.StudentId... students) {
        return new CourseRoster(
                new CourseRoster.CourseId(UUID.randomUUID()),
                capacity,
                Set.of(students),
                0L);
    }

    @Test
    void enrollingWithinCapacityReturnsNewRoster() {
        var first = student("00000000-0000-0000-0000-000000000001");
        var second = student("00000000-0000-0000-0000-000000000002");
        var original = roster(2, first);

        var decision = original.enroll(second);

        assertEquals(CourseRoster.EnrollmentStatus.ENROLLED,
                decision.status());
        assertEquals(1, original.enrolledCount());
        assertEquals(2, decision.roster().enrolledCount());
        assertEquals(0, decision.roster().availableSeats());
        assertEquals(1L, decision.roster().version());
    }

    @Test
    void duplicateEnrollmentDoesNotChangeRoster() {
        var first = student("00000000-0000-0000-0000-000000000001");
        var original = roster(2, first);

        var decision = original.enroll(first);

        assertEquals(CourseRoster.EnrollmentStatus.ALREADY_ENROLLED,
                decision.status());
        assertSame(original, decision.roster());
        assertEquals(1, original.enrolledCount());
    }

    @Test
    void fullCourseRejectsAnotherStudentWithoutChangingState() {
        var first = student("00000000-0000-0000-0000-000000000001");
        var second = student("00000000-0000-0000-0000-000000000002");
        var third = student("00000000-0000-0000-0000-000000000003");
        var original = roster(2, first, second);

        var decision = original.enroll(third);

        assertEquals(CourseRoster.EnrollmentStatus.COURSE_FULL,
                decision.status());
        assertSame(original, decision.roster());
        assertEquals(2, original.enrolledCount());
        assertEquals(0, original.availableSeats());
    }

    @Test
    void rejectsInitialStateThatAlreadyBreaksCapacityInvariant() {
        var first = student("00000000-0000-0000-0000-000000000001");
        var second = student("00000000-0000-0000-0000-000000000002");

        org.junit.jupiter.api.Assertions.assertThrows(
                IllegalArgumentException.class,
                () -> roster(1, first, second));
    }
}
```

These tests verify **public behavior and invariants**: successful enrollment, duplicate enrollment, full class, and invalid initial state. They do not need access to private fields or assertions on how many times an internal helper ran.

A test suite can add property-based testing to generate many student sets and verify after any sequence of operations:

```text
0 <= enrolledCount <= capacity
availableSeats = capacity - enrolledCount
each StudentId appears at most once
rejected operations leave roster unchanged
```

Property-based tests are especially useful when dealing with long operation sequences or diverse combinations. Even then, they test the implemented model; **the test oracle must be constructed from confirmed business rules**.

## 6. The Database Is an Essential Guard for Shared Data

When multiple application instances write concurrently, cross-request invariants must be protected at the authoritative store for shared state.

Simple schema example:

```sql
CREATE TABLE course (
    course_id UUID PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    enrolled_count INTEGER NOT NULL DEFAULT 0
        CHECK (enrolled_count >= 0 AND enrolled_count <= capacity),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE enrollment (
    enrollment_id UUID PRIMARY KEY,
    course_id UUID NOT NULL REFERENCES course(course_id),
    student_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

-- PostgreSQL example: forbid duplicate ACTIVE enrollments only.
CREATE UNIQUE INDEX uq_active_course_student
    ON enrollment(course_id, student_id)
    WHERE status = 'ACTIVE';
```

This schema illustrates primary keys, foreign keys, value-range checks, and uniqueness constraints. **It is not enough on its own to protect capacity** because total active enrollments span multiple rows. Atomic update strategies and transactions are also needed.

### 6.1. Conditional Update Inside a Transaction

One approach keeps an `enrolled_count` counter on the `course` row and increments it only when seats remain:

```sql
BEGIN;

UPDATE course
SET enrolled_count = enrolled_count + 1,
    version = version + 1
WHERE course_id = :courseId
  AND enrolled_count < capacity;

-- Application must verify exactly 1 row was updated.
-- If 0 rows updated: class is full or does not exist.
-- Only when 1 row was updated should INSERT enrollment run.

INSERT INTO enrollment (
    enrollment_id, course_id, student_id, status, created_at
) VALUES (
    :enrollmentId, :courseId, :studentId, 'ACTIVE', CURRENT_TIMESTAMP
);

COMMIT;
```

This is a **conceptual SQL pattern**; transaction syntax, conflict handling, and isolation depend on the DBMS. The application must handle unique constraint violations on `INSERT`: roll back the whole transaction so an incremented counter is never kept if the enrollment fails.

Executing `UPDATE` without checking the affected row count allows the application to proceed with `INSERT` even when no seat was reserved. Putting `INSERT` and `UPDATE` in separate transactions risks counter drift if a failure occurs in between.

### 6.2. Stored Counter Versus Computing From the Enrollment Table?

Two common approaches exist:

| Approach | Advantage | Cost / Risk |
| --- | --- | --- |
| Compute active count via `COUNT(*)` | Avoids maintaining a redundant counter | Must protect count-and-insert from races; query may cost more |
| Store `enrolled_count` on `course` | Fast checks and updates | Counter is derived data; must stay atomic and reconcilable |

If storing a counter, explicitly state the invariants:

```text
0 <= enrolled_count <= capacity
enrolled_count = COUNT(enrollment WHERE status = 'ACTIVE')
```

Both invariants must be upheld by every create, cancel, and restore path. One path forgetting to decrement on cancellation corrupts the data. Test both commit and rollback paths, and maintain a reconciliation process when drift is detected.

### 6.3. Database Constraints Do Not Replace Business Rules

A unique constraint prevents two rows with the same class-student pair. It does not decide:

- Whether a `CANCELLED` enrollment allows creating a new record.
- Whether a suspended student account can enroll.
- Whether the class is open, closed, or already started.
- Whether waitlisted learners get priority.
- What happens if capacity shrinks below current enrollments.

The database protects constraints that match schema capabilities. State-transition rules and business decisions still need to be owned and enforced at the appropriate layer.

## 7. Distinguishing Canonical Data, Derived Data, and Copies

A frequent cause of drift is storing the same concept in multiple places without defining synchronization rules.

For example, remaining seats can be derived from:

```text
availableSeats = capacity - activeEnrollmentCount
```

If a system stores `capacity`, `activeEnrollmentCount`, and `availableSeats` separately without defining their relationship, an operation may update two fields and forget the third.

| Data Kind | Example | Ownership Rule |
| --- | --- | --- |
| **Canonical source (source of truth)** | Enrollment records and confirmed capacity | Owner decides changes |
| **Derived data** | Active enrollment count | Computed from canonical data or maintained under explicit invariants |
| **Read model / cache** | Seat count shown on search page | May lag; never used as final decision source unless guaranteed |
| **Snapshot** | Price and policy at order confirmation | Preserves historical semantics per contract |
| **Event** | `EnrollmentCreated` | Records an already-occurred fact, not a place to arbitrarily mutate origin state |

### 7.1. When Is Eventual Consistency Acceptable?

A course catalog page can show cached seat counts lagging by a few seconds. That is acceptable if, upon actual registration, the system verifies availability against the source of truth.

Conversely, if the API accepts registration based on stale cache, a user could receive confirmation only to be rejected later. That alters the **user experience contract** and requires an explicit decision.

A clear agreement documents:

- Which data may lag.
- Maximum acceptable staleness.
- Which actions must check the source of truth.
- What state users see when cached data disagrees with the source of truth.
- How synchronization lag is measured and alerted.

## 8. Ownership When Data Crosses Multiple Services

In a multi-service architecture, each service should own data and rules within its boundary. Other services interact via APIs or event contracts instead of directly updating internal tables.

Example:

```mermaid
flowchart LR
    C["Course Service<br/>Course capacity"] --> E["Enrollment Service<br/>Enrollment lifecycle"]
    I["Identity Service<br/>Student identity"] --> E
    E --> O["Outbox / Event publisher"]
    O --> N["Notification Service"]
    E --> R["Read model / Search"]
```

Diagram responsibilities:

- Course Service owns capacity and class lifecycle.
- Identity Service owns student identity and account status.
- Enrollment Service owns enrollments and enrollment acceptance decisions.
- Notification Service owns sending notifications triggered by events.
- Read model serves queries and can be updated asynchronously.

If Enrollment Service needs to know whether a student is eligible, it calls the Identity contract or reads reference data synced under policy. It should never directly edit Identity Service's account tables.

### 8.1. Do Not Confuse Ownership With Access Rights

A service may have permission to read data without permission to mutate it. A reporting job needs to read enrollment data, yet must never alter enrollment status directly to "clean up" numbers.

Access rights should be scoped by purpose:

- Read-only for reporting and analytics.
- Command APIs for business changes.
- Event subscriptions for reacting to confirmed changes.
- Controlled migrations for schema updates.
- Dedicated admin permissions for exceptional operational actions.

### 8.2. When Multiple Services Participate in One Workflow

An enrollment may require verifying identity, reserving a seat, charging payment, and sending an email. You cannot assume a single database transaction spans all services.

You must determine:

- Which step is the authoritative commit point?
- Which intermediate states are allowed to exist?
- If a step fails, is compensation required?
- Which event is emitted only after a change commits?
- How are retries and duplicates protected?
- Who owns the overall workflow and reconciliation?

Never call a distributed workflow atomic if it can expose intermediate states. Model states and recovery honestly.

## 9. Changing Capacity: An Example of an Invariant Affected by Multiple Operations

Initially a class has 30 seats and 25 enrolled students. A manager wants to reduce capacity to 20.

This operation raises a question: the invariant `enrolledCount <= capacity` cannot remain true immediately after the change if all 25 enrollments stay active.

The team must confirm policy:

1. Reject reducing capacity below current enrollment count?
2. Cancel excess enrollments by some priority order?
3. Move excess learners to a waitlist?
4. Apply the new capacity only to future registrations while honoring committed seats?
5. Who decides and notifies affected learners?

Never pick a handling strategy with an ad-hoc `UPDATE capacity = 20`. This change touches an invariant and the user contract.

### 9.1. Decision Table for Capacity Changes

| Current State | New Request | Decision Needing Confirmation |
| --- | --- | --- |
| 15 enrolled, capacity 30 | Reduce to 20 | Allowed without breaking invariant |
| 25 enrolled, capacity 30 | Reduce to 20 | Reject or apply policy for existing enrollments |
| 30 enrolled, capacity 30 | Increase to 35 | Allowed if admin rights and course state are valid |
| 30 enrolled, capacity 30 | Keep at 30 | No change |
| Course already started | Increase/reduce capacity | May be prohibited by course lifecycle state |

### 9.2. Separate Business Decision From Technical Update

A method can express intent clearly:

```java
public CapacityChangeResult changeCapacity(
        CourseRoster roster, int newCapacity) {

    if (newCapacity < roster.enrolledCount()) {
        return CapacityChangeResult.REQUIRES_ENROLLMENT_POLICY;
    }

    return CapacityChangeResult.ACCEPTED;
}
```

This condensed pseudocode illustrates that **the decision happens before persistence**. Real systems must check admin authorization, course state, transactions, versioning, and approved policy. Returning `REQUIRES_ENROLLMENT_POLICY` prevents silently dropping student enrollments.

## 10. Migrations and Legacy Data Must Also Respect New Invariants

When adding a new invariant to a model, existing data may violate the new rule.

For instance, the team adds a unique constraint on `(course_id, student_id)`, yet the database already contains duplicates. The migration will fail unless existing rows are handled first.

Safe rollout process:

1. **Measure current state:** find duplicate rows, null values, or invalid states.
2. **Confirm remediation rules:** which record to keep, merge, or transition, and who approves?
3. **Create a testable migration:** test against a representative data copy.
4. **Deploy compatibly:** while old and new app versions coexist, neither may write new invalid rows.
5. **Enable the constraint or switch writers:** once data and application code are ready.
6. **Reconcile:** verify counts and invariants after migration.
7. **Monitor:** track constraint errors, rejection rates, and data drift.

### 10.1. Avoid Migrations That Silently Delete Data

A query deleting duplicates without business selection rules can erase payment history or learner entitlements. Duplicate records are not always identical copies; they may differ in status, timestamps, and payments.

Define the **business meaning of each record** rather than deduplicating purely by comparing columns.

## 11. Ownership and Invariants Belong in the Code Contract

A clear model shows readers which changes are permitted. Helpful techniques include:

- Constructors/factories enforcing valid initial state.
- Value objects encoding units and valid domains.
- Aggregate roots governing state transitions.
- Intention-revealing business methods instead of open setters.
- Repositories providing save/load operations along aggregate boundaries.
- Database constraints guarding uniqueness and referential integrity.
- Event contracts describing facts that already happened.
- Read models distinguishing canonical data from derived projections.

### 11.1. Restrict Public Setters on State With Invariants

Example:

```java
// Model that easily breaks invariants:
public class Course {
    public int capacity;
    public int enrolledCount;
}
```

Any component can assign `capacity = -10` or `enrolledCount = 1000`. Readers have no idea which rules must run on change.

A clearer behavior-oriented API:

```java
public interface CourseCapacity {
    int capacity();
    int enrolledCount();
    int availableSeats();

    CapacityChangeResult changeCapacity(int newCapacity);
    EnrollmentResult reserve(StudentId studentId);
    EnrollmentResult cancel(StudentId studentId);
}
```

This interface sketches a contract rather than a complete implementation. It expresses valid operations and hides storage details. You still must decide whether these operations belong in a single aggregate or are coordinated via a repository/application service.

### 11.2. Not Every Field Needs Hiding

An immutable record holding pure data with no state-transition rules can expose accessors freely. The goal is not wrapping every class in boilerplate getters/setters or interfaces. Encapsulate whenever **an invariant or update authority must be protected**.

## 12. Reviewing Ownership and Invariants in a Pull Request

A review can use these questions:

| Question Group | Specific Questions |
| --- | --- |
| Data meaning | Are names and units clear? Is a value a snapshot or live state? |
| Owner | Which component authorizes updates? Are there other writers? |
| Invariant | Which conditions must hold before and after every operation? |
| Boundary | Is the invariant enforced in object, aggregate, DB, or across services? |
| Concurrency | Can two concurrent requests pass checks simultaneously? |
| Failure path | If step two fails, is step one rolled back or reconciled? |
| Derived data | How are counters/caches/projections updated and repaired on drift? |
| Lifecycle | What rules govern creation, cancellation, archiving, and deletion? |
| Migration | Does legacy data satisfy the new invariant? |
| Evidence | Which tests prove each invariant? Are real DB tests included when needed? |

A useful review comment pinpoints a **specific invariant and the exact path that can break it**.

Example:

> Two requests can both read `availableSeats = 1` and both create an enrollment. The capacity invariant must be enforced in the shared database. Can we use a conditional update in the same transaction as inserting the enrollment and add an integration test for two requests racing for the last seat?

This comment provides a concrete scenario, consequence, and verification path. It is far more actionable than "handle race conditions."

## 13. Practice Exercise: Mapping Ownership and Invariants

Use the following scenario to practice on a data model.

**Context:** a course enrollment system has these tables/concepts:

- `Course` with `courseId`, `capacity`, and `status`.
- `Student` with `studentId` and `accountStatus`.
- `Enrollment` with `enrollmentId`, `courseId`, `studentId`, `status`, and `createdAt`.
- `WaitlistEntry` with `entryId`, `courseId`, `studentId`, `position`, and `status`.
- `Notification` with `notificationId`, `eventId`, and `deliveryStatus`.

Confirmed requirements:

1. Every class has non-negative capacity.
2. Active enrollments (`ACTIVE`) never exceed capacity.
3. Each student has at most one `ACTIVE` enrollment per class.
4. Only valid student accounts may enroll.
5. Cancelling an enrollment frees a seat exactly once.
6. If a class is full and waitlisting is enabled, a request may create a `WaitlistEntry`.
7. Email is sent only after enrollment or waitlist state commits successfully.
8. Multiple application instances share one database.

### Exercise A — Identify Owners

For each data item, record:

- Who owns its meaning and lifecycle?
- Who is allowed to write it?
- Which components are read-only?
- Where is the source of truth?
- Are there any copies/caches/read models?

### Exercise B — List Invariants

At a minimum, identify:

- Non-negative capacity.
- `ACTIVE` enrollments never exceed capacity.
- No duplicate `(courseId, studentId)` in `ACTIVE` status.
- An `ACTIVE` enrollment must reference an existing `Course` and `Student`.
- One cancellation frees a seat at most once.
- Notifications are emitted only from committed enrollment events.

Classify each invariant by scope: value object, entity, aggregate, database, or cross-service.

### Exercise C — Design Concurrent Operations

Two requests race for the last seat. Describe:

- What data each request reads.
- Where contention occurs.
- Which transaction/constraint protects the invariant.
- Outcomes of the winning and losing requests.
- Database state after both requests finish.

### Exercise D — Handle Cancellation

Two requests cancel the same enrollment. If both decrement `enrolled_count`, the counter breaks. Describe how to ensure only one `ACTIVE` to `CANCELLED` transition succeeds and only that transition frees the seat.

### Exercise E — Testing and Migration

Propose:

- Unit tests for `CourseRoster` invariants.
- Integration tests for unique constraints and capacity.
- Concurrency tests for two requests competing for the final seat.
- Idempotency tests for duplicate cancellation requests.
- Duplicate-data checks before enabling constraints.
- Reconciliation of `enrolled_count` against `ACTIVE` enrollments.

### Self-Check Hints

- Enrollment service can own enrollment lifecycle; Course management owns capacity and course status; Identity service owns student accounts.
- The database must enforce uniqueness and capacity updates because multiple instances write concurrently.
- Cancellation requires a conditional state transition—for example, updating only when current status is `ACTIVE`, and decrementing the counter only when exactly one row transitioned.
- Emails must not be sent before enrollment changes commit. An outbox can record the intent inside the same transaction for a worker to deliver afterward.
- Caches/read models may lag, yet seat-reservation decisions must consult the source of truth.
- Migrations must clean up duplicate rows before enabling unique constraints using rules approved by the business owner.

## 14. Common Misconceptions

| Misconception | Why It Falls Short | Better Way to Think |
| --- | --- | --- |
| "Having a foreign key gives us ownership." | FKs protect references, not update authority | Define owners and write permissions explicitly |
| "Controller validation is enough." | Other write paths can bypass the controller | Protect invariants at domain model and DB boundaries |
| "A valid Java object keeps the DB safe." | Multiple instances maintain separate memory | Enforce transactions/constraints at shared storage |
| "Using a `Set` prevents system-wide duplicates." | `Set` protects only one in-memory instance | Combine unique constraints with controlled writes |
| "Counters and lists stay consistent automatically." | One update path can forget the other side | Define invariants and reconcile derived data |
| "Adding setters makes service updates convenient." | State-transition rules scatter everywhere | Expose named behavior methods and limit writes |
| "Putting everything in one aggregate is safest." | Oversized aggregates cause locking, load, and coupling | Choose boundaries around invariants needing atomicity |
| "Every table belongs in its own microservice." | Over-splitting complicates distributed transactions | Identify bounded contexts and ownership first |
| "Cascade-deleting child rows on parent deletion is always right." | Can erase audit trails, history, or legal obligations | Define lifecycle and retention policies |
| "The cache has recent seat counts so it can approve registrations." | Cache can lag or update non-atomically | Verify against source of truth when accepting enrollment |
| "Unique constraints solve all invariants." | They do not enforce aggregate totals or workflows | Combine constraints, transactions, and policies |
| "Green unit tests prove concurrency safety." | In-memory unit tests do not simulate multi-node DB contention | Run integration/concurrency tests at real boundaries |

## 15. Key Takeaways

- **Ownership defines who governs data meaning and changes**; multiple components can read, yet none should unilaterally mutate shared state.
- **Invariants describe conditions that state must always satisfy**, beyond single-request validation.
- **Place invariants at the right boundary:** value object, entity, aggregate, database, or inter-service contract.
- **Size aggregates around consistency needs**, avoiding both giant aggregates and tiny fragments that fail to protect rules.
- **Distinguish canonical data from derived data, caches, and read models**, specifying acceptable staleness.
- **Use transactions and database constraints for shared state**, since single-JVM checks cannot coordinate multiple application instances.
- **Manage lifecycles and migrations carefully**, especially when applying new invariants to historical data.
- **Test behavior and invariants**, including error paths, retries, and contention.
- **Review by naming concrete owners and invariants**, not by counting fields or classes.

When ownership and invariants are expressed clearly, the team knows **who decides, which states are valid, where changes must pass through, and what evidence proves consistency**. That makes the data model understandable, safe for parallel development, and reliable in production.
