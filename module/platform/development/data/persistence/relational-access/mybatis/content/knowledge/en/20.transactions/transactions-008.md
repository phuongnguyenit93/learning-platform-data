# Choosing transaction scope according to the business operation

A transaction scope should enclose the data changes that must succeed together or fail together according to business rules. This boundary typically sits at a service operation, where there is enough context to coordinate multiple mapper calls, rather than being decided separately by each SQL statement.

Too narrow a transaction can persist partial state. Too wide a transaction can hold connections, snapshots, or locks longer than necessary. The goal is to identify the right atomic unit, and then keep database work centered around that unit.

## 1. Start from the invariant that must always hold

Suppose a system registers enrollments for a course session with limited seats. A successful registration requires:

1. Decreasing remaining seats of the course session.
2. Creating an enrollment for the student.

The invariant to maintain is:

```text
Confirmed enrollment exists
    <-> Corresponding seat reservation was successfully recorded.
```

If creating the enrollment fails, the system must not retain the seat decrement. If no seats remain, the system must not create a confirmed enrollment.

These two changes belong to the same atomic unit. The fact that they reside in two tables or two mapper methods is not a reason to split them into two transactions.

Conversely, generating a statistics file afterward or sending a confirmation notification does not inherently share the same rollback capability as the database transaction. Categorize each piece of work according to the business guarantee actually required.

## 2. Questions to determine the boundary

| Question | Design implication |
| --- | --- |
| If a later step fails, is the earlier step allowed to remain? | If not, they need an appropriate shared atomic mechanism |
| Do changes use the same transaction resource? | One local transaction does not automatically cover independent connections or external systems |
| Which conditions must be checked against current state? | Place inside concurrency-controlled data flow or rely on DB constraints |
| Which work is purely computation or format validation? | Can be done beforehand to shorten transaction hold time |
| Is partial completion allowed? | Determines one large transaction vs multiple independent units |
| Which tasks run after commit? | Requires a separate error/retry contract for that part |

Boundaries should not come from habits like "one mapper method, one transaction" or "one HTTP request, one transaction." Either might happen to be right, but neither replaces analyzing the business conditions.

## 3. Mapper for reserving a seat and creating an enrollment

Suppose table `course_session` has `id`, `remaining_seats`; table `enrollment` has `id`, `student_id`, `course_session_id`, `status`. The database has appropriate constraints, including uniqueness of an enrollment per student and course session if required by business rules.

```java
package example.persistence;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface EnrollmentMapper {

    @Update("UPDATE course_session "
            + "SET remaining_seats = remaining_seats - 1 "
            + "WHERE id = #{sessionId} AND remaining_seats > 0")
    int reserveSeat(@Param("sessionId") long sessionId);

    @Insert("INSERT INTO enrollment "
            + "(id, student_id, course_session_id, status) "
            + "VALUES (#{enrollmentId}, #{studentId}, #{sessionId}, 'CONFIRMED')")
    int insertEnrollment(
            @Param("enrollmentId") long enrollmentId,
            @Param("studentId") long studentId,
            @Param("sessionId") long sessionId);
}
```

`remaining_seats > 0` sits directly in the seat-decrement statement. This condition lets checking and decrementing happen atomically at statement level under database semantics.

A unique constraint in the DB protects against two concurrent requests enrolling the same student. Putting two statements in a transaction alone does not automatically make all race conditions safe; appropriate SQL structure and constraints are still needed.

## 4. Boundary at the service when using Spring

```java
package example.service;

import example.persistence.EnrollmentMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {
    private final EnrollmentMapper mapper;

    public EnrollmentService(EnrollmentMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void enroll(long enrollmentId, long studentId, long sessionId) {
        if (mapper.reserveSeat(sessionId) != 1) {
            throw new IllegalStateException(
                    "Session does not exist or has no remaining seat");
        }

        if (mapper.insertEnrollment(enrollmentId, studentId, sessionId) != 1) {
            throw new IllegalStateException("Enrollment was not created");
        }
    }
}
```

The example assumes the mapper is registered, the transaction manager and MyBatis use the appropriate data source, tables support transactions, and calls pass through Spring's transaction proxy. The row-count checks apply to standard execution.

If insert violates a unique constraint and throws a runtime error through MyBatis, the transaction must roll back per active configuration; the prior seat decrement is not persisted on its own.

The service has sufficient context to know the two mapper calls form one operation. The mapper focuses on SQL and data types, rather than opening an independent transaction for each part of this operation.

## 5. Same boundary with direct MyBatis

When not using Spring transaction management, you can hold one raw session for the entire operation:

```java
public void enroll(
        org.apache.ibatis.session.SqlSessionFactory factory,
        long enrollmentId,
        long studentId,
        long sessionId) {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
        try {
            EnrollmentMapper mapper = session.getMapper(EnrollmentMapper.class);

            if (mapper.reserveSeat(sessionId) != 1) {
                throw new IllegalStateException("No seat is available");
            }
            if (mapper.insertEnrollment(enrollmentId, studentId, sessionId) != 1) {
                throw new IllegalStateException("Enrollment was not created");
            }

            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

This method snippet assumes an appropriate JDBC transaction mechanism and an import for `EnrollmentMapper`. Auto-commit false keeps changes pending a single shared commit decision.

Do not let `reserveSeat` open its own session and commit, and `insertEnrollment` open another session. An outer method calling those two helpers sequentially does not reunite separate commits back into one transaction.

## 6. Too narrow a scope creates partial state

Incorrect pattern:

```text
Transaction A:
    Reserve seat
    Commit

Transaction B:
    Insert enrollment
    Error
    Rollback
```

The result is that the session loses one seat without a new enrollment. Rolling back B cannot undo A that has already committed.

Ways a narrow scope is accidentally created include:

| Organization | Risk |
| --- | --- |
| Raw session with auto-commit enabled | Each statement has its own automatic boundary |
| Each repository/helper commits on its own | Service loses control over overall atomicity |
| A step uses `REQUIRES_NEW` inappropriately | That step can commit even if the outer business operation rolls back |
| A step runs on another worker | Does not automatically join the calling thread's transaction |
| A step uses another connection/data source | Does not automatically belong to the same local transaction |

Evaluate the actual boundary, not just whether two statements appear in the same Java method.

## 7. Too wide a scope holds resources too long

A request may consist of:

```text
Parse input
    -> Validate format
    -> Call external service
    -> Reserve seat and insert enrollment
    -> Generate large document
    -> Send notification
```

Not every step needs to reside inside the DB transaction holding the seat. If all are placed in one long transaction method, the application can hold connections and transaction resources while waiting on the network or performing heavy computation.

A cleaner organization:

1. Before the transaction: validate format and prepare purely computational data.
2. Inside the transaction: verify conditions depending on current data and write required changes together.
3. After the transaction: execute work that has its own completion/retry contract.

Do not move data checks whose correctness depends on no interleaved modifications outside the transaction and then treat the pre-check result as still valid. For example, reading "one seat left" before the transaction does not guarantee a seat remains when the insert runs. Final conditions must be protected by appropriate SQL, locks, or constraints.

## 8. Off-DB side effects need a separate contract

If you send confirmation before committing, the user might receive notification for an enrollment that ultimately rolls back. If you commit and then send, yet sending fails, the enrollment exists while notification remains incomplete.

A database transaction does not automatically roll back an already completed network request. This cannot be solved simply by stretching `@Transactional` around the external call.

When emitting notifications must be reliable, you can persist an outbox record in the same transaction as the enrollment:

```text
Enrollment transaction:
    Decrease seat
    Insert enrollment
    Write event emission intent to outbox
    Commit

Worker:
    Read outbox
    Publish event
    Track status / retry
```

Atomicity here means the enrollment and the intent to emit the event are persisted together. The worker still needs a retry policy and duplicate handling; an outbox does not automatically make external systems execute exactly once.

If using only a post-commit callback without persisting intent durably, you still need to understand what happens if the process stops before the callback finishes. Choose the mechanism based on actual business requirements.

## 9. How does propagation affect scope?

In Spring, propagation modes govern how a call joins or creates transactions:

| Mode | Common meaning | Considerations |
| --- | --- | --- |
| `REQUIRED` | Joins existing transaction or creates a new one if none exists | Participants have no commit independent from the shared transaction |
| `REQUIRES_NEW` | Creates an independent transaction, suspending the outer transaction per manager mechanism | Can commit even if outer part rolls back; may require an extra connection |
| `NESTED` | Can use savepoints inside an existing transaction when supported by manager/resource | Not an independent commit; depends on support |

For the two steps of reserving a seat and creating an enrollment that require atomicity, splitting one step into `REQUIRES_NEW` usually breaks that requirement.

An audit log that must persist even when the main business operation fails may have a different transaction contract. However, that decision must come from logging requirements and data relationships; do not use `REQUIRES_NEW` as a default workaround to avoid rollback errors everywhere.

In standard proxy mode, a method internally calling another method on the same instance does not guarantee transaction annotations on the target method take effect as they would through the proxy. Tests must verify the actual behavior of the call flow.

## 10. Exceptions and business outcomes decide rollback

An operation can fail without an SQL exception. `reserveSeat` returning `0` rows is an example. The service must turn that outcome into an appropriate business termination and not proceed to create the enrollment.

If catching an error and returning success or a normal value, the transaction manager may not receive the rollback signal the author intended. With Spring defaults, runtime exceptions and checked exceptions also have different rollback rules; configure properly when checked exceptions represent failures requiring transaction cancellation.

Do not add a catch block just to log and continue committing earlier data. If an API must return a result object instead of throwing an exception, the transaction marking/termination mechanism must be explicitly designed accordingly.

A transaction scope does not end at a point with "no exceptions"; it ends when the application has confirmed all conditions required to persist the entire unit of work.

## 11. Do multiple read operations need a transaction?

For a single SELECT, the required scope may be small. For a report involving multiple SELECTs that must reflect a consistent state, evaluate a transaction and isolation for the entire read set.

However, merely placing multiple SELECTs in a transaction does not automatically give them the same snapshot at every isolation level. MyBatis caching can also prevent some reads from hitting the database.

Determine beforehand whether the report tolerates state changing mid-run, then choose the appropriate scope and consistency level. `readOnly` expresses read intent per transaction manager mechanisms; it does not replace isolation or the report's data contract.

Do not hold a transaction open across multiple user UI interactions just to keep an object "under edit." Instead, you typically need version control or conflict detection at save time.

## 12. Large jobs: one transaction or chunked?

An import job of one million rows raises a business question: is partial completion allowed?

| Requirement | Organization to consider |
| --- | --- |
| Each record independent, partial errors allowed | Transaction per record or reasonable chunk, with outcome status |
| Each group of data must succeed together | Transaction per business group |
| Entire dataset published only when valid | Possibly use staging area and a controlled activation/publish step |
| All direct changes must be atomic | Needs a transaction design meeting the requirement, while evaluating cost and limits |

Do not unilaterally split and commit per chunk if users require "all or nothing" without a mechanism preserving publication semantics. Chunking changes the rollback contract.

Conversely, a very large transaction can hold locks/resources for a long time and incur heavy rollback costs. A staging design can separate physical ingestion from when data becomes published business state, but requires clear state rules and cleanup.

`ExecutorType.BATCH` is a way of organizing statement execution, not automatically determining the business unit. Flushing a batch does not mean committing; committing per batch is no longer one atomic transaction for the entire job.

## 13. Multiple data sources and parallel steps

A standard local transaction manages the resource its transaction manager is configured for. Two data sources or two independent transactions do not automatically roll back together just because they appear under an annotation on an outer method.

If a business operation spans multiple resources, select an appropriate coordination model, such as distributed transactions when supported by the environment or a workflow with compensating steps and explicit state. A compensating step is a new business action, not rollback's time-reversal across all systems.

Similarly, multiple workers each opening their own session create multiple independent units. Waiting for all futures to finish does not merge their commits into one shared commit.

You can parallelize computation before writing, but do not share one raw `SqlSession` among workers to try to stay in "the same transaction." A raw session is not thread-safe for sharing and connection/commit ownership becomes ambiguous.

## 14. Shortening transaction duration while preserving business correctness

Commonly helpful practices:

- Validate format, parse inputs, and perform pure computations before opening the data-access section requiring atomicity.
- Use atomic SQL statements and DB constraints to protect race conditions.
- Fetch and lock only the data needed for the current decision.
- Avoid waiting on external services while holding a transaction unless there is a specific business reason.
- When retries are needed, retry the entire unit of work with appropriate identification.

Do not shorten a transaction by committing early parts that must roll back together. That alters correctness, not merely connection hold time.

Nor should you assume every commit-time connection error means no data was saved. Idempotency design and result reconciliation may be needed to handle repeated requests after outcomes ambiguous to the caller.

## 15. Testing transaction boundaries

For the enrollment example, integration tests should cover:

| Scenario | What to verify |
| --- | --- |
| Seat reservation and insert both succeed | Enrollment exists and seat count decreased by exactly one |
| No seats left | No new enrollment |
| Insert fails after seat decrement | Seat count restored via rollback |
| Duplicate enrollment | Constraint holds and no extra seat is lost |
| Two requests contend for last seat | Does not create more valid enrollments than allowed |
| Notification worker fails | DB state and outbox follow chosen contract |
| Nested propagation present | Independent or shared commit/rollback matches design |

Read persisted results using another session/transaction when appropriate to avoid observing only local cache. With Spring, go through the real service proxy; calling a manually `new`-ed object directly does not verify transaction annotations.

A properly bounded business unit must have clear outcomes both on success and when errors appear mid-way. Keep mandatory atomic changes in the same scope, separate work with independent contracts, and test at those failure points to ensure the transaction accurately reflects business rules.