# Identifying Race Windows Between Validation Checks and Data Writes

A request can be **valid at check time yet no longer valid at write time**. Two requests both read that one study seat remains, both pass validation, and both enroll, causing the class to exceed capacity. This is a **Time-of-Check to Time-of-Use (TOCTOU)** bug: state changed in the interval between checking and using it.

In Clean Architecture, placing validation in the right layer is still not enough. The Domain and Application decide **business conditions**, but the persistence adapter and database must guarantee those conditions still hold when multiple processes operate concurrently. You must combine invariants, transactions, constraints, atomic updates, or locking depending on the rule type.

This lesson belongs to the **Validation** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module focuses on separating business policy from UI, databases, and frameworks under the **Dependency Rule**, while designing Entities, Use Cases, boundaries, adapters, and dependency testing. This lesson focuses on **"Identifying race windows between validation checks and data writes"**.

## 1. What is TOCTOU?

TOCTOU occurs when a decision is based on previously read state, but that state can change before the write operation completes.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: Read seats_available = 1
    B->>DB: Read seats_available = 1
    DB-->>A: Seat available
    DB-->>B: Seat available
    A->>A: Validation: valid
    B->>B: Validation: valid
    A->>DB: Enroll
    B->>DB: Enroll
    Note over DB: Without atomic protection,<br/>both can succeed
~~~

The problem is not that validation was wrong. At the moment each request read, the data may indeed have been valid. The mistake is **treating an earlier check result as a guarantee for a later write**.

Common manifestations:

- Two learners both claim the last seat of a course.
- Two requests both claim an available username/email.
- Two withdrawals both read the old balance and both pass the check.
- Two workers simultaneously process the same order in `PENDING` state.
- An account is locked after a request checks permissions but before the sensitive operation is written.
- Price or quota changes after a quote is confirmed but before the order is persisted.

**Principle:** validation answers "is the data valid given the observed state?"; concurrency control answers "how do we preserve invariants while state changes concurrently?".

## 2. Example: enrolling when one seat remains

Suppose the courses table has `capacity = 30` and `enrolled_count = 29`. Two requests A and B arrive nearly simultaneously.

Naive code:

~~~java
public EnrollmentResult enroll(CourseId courseId, LearnerId learnerId) {
    Course course = courseRepository.findById(courseId)
            .orElseThrow(CourseNotFoundException::new);

    if (course.enrolledCount() >= course.capacity()) {
        return EnrollmentResult.full();
    }

    enrollmentRepository.save(new Enrollment(courseId, learnerId));
    courseRepository.incrementEnrolledCount(courseId);

    return EnrollmentResult.enrolled();
}
~~~

Both A and B can read `enrolledCount = 29`. Both check `29 < 30`, both create an Enrollment, and both increment the counter. The result is 31 learners for 30 seats.

Adding `@Transactional` does not automatically solve this if default isolation still allows both transactions to read the same snapshot and write different rows. Transactions group operations for commit/rollback; **they do not automatically turn every read-check-write into an atomic operation**.

## 3. Distinguishing validation, invariants, and concurrency control

| Concept | Question | Example |
| --- | --- | --- |
| Input validation | Does the input match format and value domain? | Non-empty `courseId`, positive quantity |
| Business validation | Under current rules, is the actor allowed to do this? | Course is open for enrollment |
| Domain invariant | What must valid state always satisfy? | Enrolled count does not exceed capacity |
| Concurrency control | How are concurrent operations coordinated? | Conditional update, lock, unique constraint |
| Database constraint | Which states does the database reject regardless of caller? | UNIQUE, CHECK, FOREIGN KEY |

These layers complement each other:

- The controller checks protocol format and forwards data inward.
- The Application orchestrates workflows and invokes the Domain.
- The Domain expresses invariants without depending on SQL or lock APIs.
- Output ports provide read/save capabilities or atomic operations.
- The persistence adapter implements ports using transactions/SQL/locking.
- Database constraints act as the final barrier protecting shared data.

Do not validate only in the Controller and assume every other caller (CLI, worker, message consumer) will comply. **Every write path must be protected.**

## 4. Keep business logic in the Domain, keep concurrency mechanisms in the adapter

The Domain can express the enrollment condition:

~~~java
// domain/enrollment/Capacity.java
package com.acme.learning.domain.enrollment;

public record Capacity(int value) {
    public Capacity {
        if (value < 0) {
            throw new IllegalArgumentException("INVALID_CAPACITY");
        }
    }

    public boolean canAccept(int enrolledCount) {
        return enrolledCount < value;
    }
}
~~~

The Use Case can require a port with explicit semantics:

~~~java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.CourseId;
import com.acme.learning.domain.learner.LearnerId;

public interface EnrollmentWriter {
    EnrollmentWriteResult enrollIfCapacityAvailable(
            CourseId courseId, LearnerId learnerId);
}
~~~

The result should distinguish each case:

~~~java
public sealed interface EnrollmentWriteResult {
    record Enrolled(String enrollmentId) implements EnrollmentWriteResult {}
    record CourseFull() implements EnrollmentWriteResult {}
    record AlreadyEnrolled() implements EnrollmentWriteResult {}
    record CourseNotFound() implements EnrollmentWriteResult {}
}
~~~

The port expresses **the business outcome to be protected**, without exposing `SELECT FOR UPDATE`, SQL, or isolation levels.

The Use Case does not need to read the count itself and call `save` separately if the adapter can provide an atomic operation. If multiple business steps are required, the Application still orchestrates, but **concurrent write guarantees must be reflected in the contract and implementation**.

## 5. Approach 1: conditional atomic update

For a counter, the condition can be placed directly in the `UPDATE` statement. The database checks and updates the value as one atomic operation.

~~~sql
UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE course_id = :course_id
  AND status = 'OPEN'
  AND enrolled_count < capacity;
~~~

After the statement, the adapter inspects the affected row count:

- `1`: a seat was successfully claimed.
- `0`: the condition was not satisfied, or the course does not exist/is closed/is full; query appropriately if the API must return a specific reason.

The capacity condition is checked **inside the write operation itself**, rather than relying on a stale read.

~~~java
public boolean tryTakeSeat(CourseId courseId) {
    int changed = jdbc.update("""
        UPDATE courses
           SET enrolled_count = enrolled_count + 1
         WHERE course_id = ?
           AND status = 'OPEN'
           AND enrolled_count < capacity
        """, courseId.value());

    return changed == 1;
}
~~~

This snippet illustrates `JdbcTemplate`; it belongs in the adapter. Domain/Application do not need to know SQL or Spring JDBC API types.

**Note:** if creating the Enrollment and incrementing the counter are two statements, they must run in the same transaction. If inserting the Enrollment fails after taking a seat, the transaction must roll back both. Add a unique constraint on `(course_id, learner_id)` to prevent duplicate enrollments when requests are retried or sent in parallel.
## 6. Optimistic locking with version

Optimistic locking fits when contention is infrequent and the system accepts that one request must reload data when another writes first.

~~~java
@Entity
@Table(name = "courses")
public class CourseJpaEntity {
    @Id
    private String id;
    private int enrolledCount;
    private int capacity;

    @Version
    private long version;
}
~~~

The ORM generates an equivalent conditional UPDATE:

~~~sql
UPDATE courses
SET enrolled_count = :new_count,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

If zero rows are updated, the data changed after being read. The adapter catches the optimistic-lock conflict and translates it into a meaningful outcome, such as `ConcurrentModification`, or throws a technical error classified by the error boundary.

**Version columns do not automatically solve every invariant.** If two transactions both read version 7 and each modifies a different row, a version column on one aggregate does not protect invariants spanning multiple aggregates/tables. You must choose the right version scope or use other constraint/transaction strategies.

Do not let `OptimisticLockException` or `ObjectOptimisticLockingFailureException` leak into the Application. The adapter translates framework/database errors into outcomes belonging to the inner contract.

## 7. Pessimistic locking when serialization is required

Pessimistic locking locks rows so other transactions must wait or fail when attempting to modify the same resource.

~~~sql
BEGIN;

SELECT course_id, capacity, enrolled_count, status
FROM courses
WHERE course_id = :course_id
FOR UPDATE;

-- Check status/capacity after acquiring the row lock.
-- If seats remain: INSERT enrollment and increment enrolled_count.

COMMIT;
~~~

The adapter can implement `enrollIfCapacityAvailable` using a transaction and `SELECT ... FOR UPDATE`. Transactions must be short; hold locks only while reading/checking/writing the database.

**Avoid:** calling email/payment/HTTP services while holding row locks; waiting for user confirmation inside a transaction; locking multiple rows in inconsistent orders across Use Cases, causing deadlocks; keeping a transaction open while downloading files or running long tasks.

Pessimistic locks are useful when contention is high and operations on one resource must be serialized. They reduce concurrency, can cause lock waits/deadlocks, and depend on database behavior. Timeouts, lock contention observability, and proper retry policies are required.

## 8. Database constraints are the final barrier

~~~sql
ALTER TABLE enrollments
ADD CONSTRAINT uq_course_learner
UNIQUE (course_id, learner_id);

ALTER TABLE courses
ADD CONSTRAINT chk_enrollment_count
CHECK (
    enrolled_count >= 0
    AND enrolled_count <= capacity
);
~~~

- `UNIQUE(course_id, learner_id)` prevents a learner from enrolling twice in the same course.
- `CHECK` prevents the counter from exceeding capacity or going negative.
- `FOREIGN KEY` protects references to existing Courses/Learners.
- `NOT NULL` protects required fields.

Constraints protect every write path, including admin scripts or workers that bypass the Application. However, constraints cannot replace every rule: "only learners who have paid may enroll" may require data across multiple tables or services.

Two requests that both `SELECT` and see a username is unused can still both `INSERT`. Use a unique index/constraint and handle conflicts intentionally.

When a unique constraint is violated, the adapter can translate that specific known constraint into `AlreadyEnrolled`. Do not catch every `DataIntegrityViolationException` and return `AlreadyEnrolled`, because `NOT NULL`, FK, or other constraint failures mean different things.

## 9. Transactions and isolation levels

A transaction groups multiple operations into a single commit/rollback unit, but concurrency guarantees depend on the isolation level and database engine.

| Isolation level | What to understand | What not to assume |
| --- | --- | --- |
| READ COMMITTED | Each statement reads committed data per DB rules | Two consecutive statements see the same snapshot |
| REPEATABLE READ | Restricts changes to read results within the transaction; semantics differ across DBs | All write skew is blocked on every engine |
| SERIALIZABLE | Database strives to guarantee results equivalent to some serial order | No conflicts occur or no retries are needed |

A `SERIALIZABLE` transaction can be aborted by the database with a serialization failure. The caller must **retry the entire transaction** under a bounded policy, not merely re-run the last statement.

Do not choose an isolation level by guessing. Check engine documentation, schemas, indexes, and actual workloads; write integration tests against the corresponding database. In-memory databases or mock repositories do not prove production lock/isolation behavior.

## 10. Multiple write steps must share a transaction

If enrollment involves claiming a seat, creating an Enrollment, and writing an audit/outbox event, all three mutations in the same database must share one transaction:

~~~mermaid
sequenceDiagram
    participant U as EnrollLearner Use Case
    participant A as Persistence Adapter
    participant DB as Database
    U->>A: enrollIfCapacityAvailable(course, learner)
    A->>DB: BEGIN
    A->>DB: Conditional update / lock course
    A->>DB: INSERT enrollment
    A->>DB: INSERT audit/outbox
    A->>DB: COMMIT
    DB-->>A: committed
    A-->>U: Enrolled
~~~

If `INSERT` Enrollment fails after incrementing the counter, rollback must undo the seat claim as well. If commit succeeds but the response is lost, the client may resend; that requires idempotency, not just a transaction.

**Do not call external services inside a transaction holding locks.** Email, payment providers, or message brokers do not participate in database rollbacks. Use an outbox/workflow pattern to emit events after commit; note that this does not automatically provide exactly-once delivery.

## 11. Idempotency protects retries, not concurrency control

A client or worker may resend the same intent due to timeouts, network drops, or missed responses. Using a stable idempotency key identifies retries of the same command.

~~~sql
CREATE TABLE idempotency_records (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    outcome_json JSONB,
    created_at TIMESTAMP NOT NULL
);
~~~

Processing flow: receive the key from a trusted source and bind it to the actor/operation; insert the key record inside a transaction protected by a unique constraint; if the key already exists, verify the request hash; if already completed, return the stored outcome; if same key with different payload, reject.

Idempotency **does not** prevent two different keys from claiming the same last seat. It handles repetition of the same command; conditional updates/locks/constraints handle competition between different commands.

## 12. Checks that must be guaranteed at write time

- **Static, independent of shared state:** email syntax, non-empty strings, ID formats. Check at boundary/Domain.
- **Dependent on mutable state:** available seats, active account, ownership, remaining quota, current version. Guarantee the condition directly in the write operation or inside an appropriate transaction/lock.
- **Dependent on external sources:** exchange rates, payment status, supplier inventory. Requires a reservation/confirmation contract, versioning, or distributed workflow; a local DB transaction cannot lock state in an external system.

If ownership can change concurrently, the update must include the owner/version condition in the write statement, or the transaction must cover both ownership data and the Course. If permissions come from an external identity provider, define the evaluation point and validity window of the decision.

**Do not treat an old validation result as an indefinite license to write.**

## 13. Testing race conditions intentionally

Unit tests verify Domain rules, but cannot prove the database handles concurrency properly. Integration tests against the actual database engine used by the application are required.

Scenario: create a Course with one seat remaining; launch two transactions on two independent connections; use a barrier/latch so both start nearly simultaneously; call `enrollIfCapacityAvailable`; verify only one result is `Enrolled`, while the other is `CourseFull` or a conflict per contract; finally check there is only one new Enrollment and the counter equals capacity.

~~~java
@Test
void onlyOneLearnerCanTakeTheLastSeat() throws Exception {
    seedCourse(capacity = 30, enrolledCount = 29);

    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(2);

    var first = pool.submit(() -> {
        start.await();
        return enrollmentWriter.enrollIfCapacityAvailable(
                courseId, learnerA);
    });

    var second = pool.submit(() -> {
        start.await();
        return enrollmentWriter.enrollIfCapacityAvailable(
                courseId, learnerB);
    });

    start.countDown();

    var results = List.of(first.get(), second.get());

    assertEquals(1, countEnrolled(results));
    assertEquals(30, readEnrolledCount(courseId));
    assertEquals(30, countEnrollmentRows(courseId));
}
~~~

This is a pseudo-test: `seedCourse`/`readEnrolledCount`/`countEnrollmentRows` are project fixtures. Use two real connections and the same engine/constraints as production. Mock repositories do not create real contention.

## 14. Choosing a strategy by invariant type

| Case | Usually appropriate mechanism |
| --- | --- |
| Username/email must be unique | UNIQUE constraint; map conflict to outcome |
| Capacity/quota counter | Conditional atomic update or row lock |
| Updating a versioned aggregate | Optimistic locking |
| High contention on one resource | Pessimistic locking, short transaction |
| Multiple tables must commit together | Transaction + constraints |
| Retry of same command after timeout | Idempotency key and stored outcome |
| Side effects after DB commit | Outbox and idempotent consumers |
| Inventory/payment in external system | Reservation/workflow/Saga |
| Multiple invariants spanning many rows | Analyze isolation/locking/serializable on real DB |

Multiple mechanisms can be combined: a conditional update to claim a seat, a unique constraint to prevent duplicates, and an idempotency record to handle retries.

## 15. Anti-patterns to recognize

| Symptom | Risk | Remediation |
| --- | --- | --- |
| SELECT to check seats then separate INSERT | TOCTOU | Conditional update/lock/constraint |
| Assuming `@Transactional` prevents all races | Misunderstood isolation | Choose explicit concurrency control |
| Checking uniqueness only in Application | Two requests both pass | Unique constraint in DB |
| Catching every constraint exception as `AlreadyEnrolled` | Hides other data errors | Map by specific constraint |
| Infinite retries on deadlock | Amplifies load, starvation | Bounded/backoff full-transaction retry |
| Calling HTTP while holding row locks | Long locks, timeouts | Move side effects after commit |
| Generating a new idempotency key per retry | Fails to detect duplicates | Stable key for the same command |
| Using idempotency instead of capacity locks | Two different commands still race | Protect invariants in DB |
| Relying on stale permissions read earlier | Permissions may have changed | Check/condition write inside same transaction |
| Treating mocked unit tests as race tests | No real concurrency | Multi-connection integration tests |
| SERIALIZABLE without retrying aborts | Unhandled request failures | Bounded full-transaction retries |
| Holding transaction open while waiting for user | Locks/resources held long | Split into multi-step workflow |

## 16. Review checklist

- [ ] Identified which data can change between check and write.
- [ ] Explicitly stated invariants that must always hold.
- [ ] Separated format validation from shared-state checks.
- [ ] Did not treat an earlier `SELECT` as a guarantee for a subsequent `INSERT`/`UPDATE`.
- [ ] Output ports express atomic operations tailored to business needs.
- [ ] Chose appropriate conditional updates, optimistic/pessimistic locks, or isolation levels.
- [ ] Used `UNIQUE`/`CHECK`/`FK`/`NOT NULL` to enforce invariants expressible in the DB.
- [ ] Related write steps roll back together in one transaction when atomicity is needed.
- [ ] Mapped specific conflicts/constraints to proper outcomes; did not mask technical errors.
- [ ] Bounded full-transaction retries for serialization/deadlock failures.
- [ ] No network calls or user waits while holding DB locks.
- [ ] Idempotency key is stable for the same command and verifies request hash.
- [ ] External side effects have suitable workflows/reservations/outbox.
- [ ] Integration tests exist with multiple connections and the real database engine.
- [ ] Verified invariants after contention, not just counting successful responses.

## 17. Summary

TOCTOU happens when checked state can change before writing. In Clean Architecture, **the Domain expresses invariants, the Application orchestrates Use Cases, and the adapter/database protects concurrent operations**.

- Conditional updates embed the condition directly in the write statement.
- Optimistic locking detects changed data using a version.
- Pessimistic locking serializes operations on the locked resource.
- Database constraints protect data regardless of which caller writes.
- Transactions group changes that must commit/roll back together, but do not automatically protect every read-check-write.
- Idempotency handles retries of the same command; it does not replace concurrency control across different commands.
- Integration tests must reproduce contention against a real database.

Key review question: **"If two requests both read valid state and write nearly simultaneously, what mechanism guarantees the invariant only succeeds within its allowed limit?"** If the answer is merely "we validated before saving" or "the method is transactional", the design still has an unhandled race window.
