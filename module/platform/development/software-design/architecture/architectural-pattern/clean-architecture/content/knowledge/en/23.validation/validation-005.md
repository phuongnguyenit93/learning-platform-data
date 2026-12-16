# Handling Rules Requiring Data Queries Such as Uniqueness and Aggregate Limits

## 1. Why can some validations not be checked on a single object?

A learning platform lets learners register for courses. The business rules include:

- Each learner may have only one active enrollment per course offering.
- A learner may have at most **3 active enrollments in a term**.
- A course offering has at most **30 seats**.
- Only open offerings accept registrations.

Checking IDs, empty strings, or email formats can be performed directly on the request. However, to know whether a learner is already registered, how many enrollments they currently have in the term, or whether seats remain, the application must **query current state**.

This is data-dependent validation. The architectural challenge is keeping the meaning of the rules inside the domain/application without making them depend on SQL, an ORM, or an HTTP framework. At the same time, query results that were true at read time can become false before write time.

This lesson belongs to the **Validation** chapter of the Clean Architecture module. The goal is to design validations requiring data lookups such as uniqueness and aggregate limits, protect them with transactions/constraints, and test behavior when multiple requests execute concurrently.

After this lesson, learners can distinguish input validation, domain invariants, and data-dependent rules; place queries behind ports; keep policies pure; identify TOCTOU; protect uniqueness/quotas with transactions and constraints; classify errors; and write unit and integration tests.

## 2. Different validation layers have different responsibilities

| Layer | Example | Where handled |
| --- | --- | --- |
| **Input/schema validation** | Malformed ID, missing required field | HTTP/CLI/message adapter |
| **Domain invariant** | Negative capacity, invalid transition | Entity/value object/domain policy |
| **Data-dependent rule** | Already registered? Term limit reached? | Application policy via query port |
| **Concurrent invariant** | Two requests competing for the last seat | Transaction/constraint/locking in persistence adapter |

Wrong JSON types are protocol input errors; there is no need to put a JSON parser in the domain. However, "a learner must not exceed three active enrollments in a term" is a business policy and must be enforced on the server.

**Queries supply facts; policies decide whether the facts satisfy the rules.** The adapter executes queries, while the domain/application owns the meaning of the result.

## 3. Distinguishing uniqueness and aggregate limits

| Rule | Data scope | Appropriate protection |
| --- | --- | --- |
| Uniqueness | One student + one offering | Unique constraint/index |
| Learner quota | Multiple Enrollments of one student in a term | Locked quota row or serialization |
| Offering capacity | Multiple Enrollments of one offering | Locked/conditional update |

Uniqueness is typically protected by a **unique constraint/index**. Aggregate limits require summing or maintaining a counter; a `CHECK` constraint on a single `Enrollment` row cannot guarantee the total row count. Capacity is a contended invariant requiring atomic operations.

Example convention: cancelling a registration transitions `Enrollment` to `CANCELLED`, freeing quota and seats. A learner can re-register after cancelling; uniqueness applies only to `PENDING` and `APPROVED`.

## 4. Querying first and inserting later has a race condition

A naive check:

~~~text
SELECT whether learner is already registered
SELECT count of active Enrollments in the term
SELECT count of reserved seats
IF valid:
    INSERT Enrollment
~~~

Two requests can read concurrently:

~~~text
Request A: activeCount = 2, max = 3
Request B: activeCount = 2, max = 3

A: sees one slot remaining in quota
B: sees one slot remaining in quota
A: INSERT -> activeCount becomes 3
B: INSERT -> activeCount becomes 4
~~~

This is **time-of-check to time-of-use (TOCTOU)**: data changes between check and write. `SELECT COUNT(*)` followed by `INSERT` does not protect quotas by itself, even if each statement runs in a `READ COMMITTED` transaction.

Distinguish two purposes:

- **Preview/pre-check:** reading to display early feedback. The result is only a snapshot and may be stale.
- **Command/commit:** re-checking and writing inside a transaction with concurrency control. This is the final decision point.

If preview reports "seats available", the command can still return "offering full" because another request committed first. The UI must handle the final server outcome.

## 5. Put policy in the domain, queries behind a port

The domain does not accept `Connection`, `EntityManager`, or ORM entities. It receives facts already read and mapped by the adapter:

~~~java
// domain/RegistrationFacts.java
package com.acme.enrollment.domain;

public record RegistrationFacts(
    boolean alreadyActive,
    boolean offeringOpen,
    int activeInTerm,
    int maxActiveInTerm,
    int reservedSeats,
    int capacity
) {
    public RegistrationFacts {
        if (activeInTerm < 0 || maxActiveInTerm < 0 ||
            reservedSeats < 0 || capacity < 0) {
            throw new IllegalArgumentException("NEGATIVE_COUNT");
        }
        if (activeInTerm > maxActiveInTerm ||
            reservedSeats > capacity) {
            throw new IllegalArgumentException("INCONSISTENT_FACTS");
        }
    }
}
~~~

Pure policy:

~~~java
// domain/RegistrationPolicy.java
package com.acme.enrollment.domain;

public final class RegistrationPolicy {
    public enum Decision {
        ALLOWED,
        ALREADY_REGISTERED,
        OFFERING_CLOSED,
        TERM_LIMIT_REACHED,
        OFFERING_FULL
    }

    public Decision evaluate(RegistrationFacts facts) {
        if (facts.alreadyActive()) {
            return Decision.ALREADY_REGISTERED;
        }
        if (!facts.offeringOpen()) {
            return Decision.OFFERING_CLOSED;
        }
        if (facts.activeInTerm() >= facts.maxActiveInTerm()) {
            return Decision.TERM_LIMIT_REACHED;
        }
        if (facts.reservedSeats() >= facts.capacity()) {
            return Decision.OFFERING_FULL;
        }
        return Decision.ALLOWED;
    }
}
~~~

Evaluation order is part of the business contract. For example, someone already registered receives `ALREADY_REGISTERED` even if the offering just closed. If `OFFERING_CLOSED` should take precedence, change the order deliberately and update tests.

A custom Bean Validation constraint that queries the database is also just a **pre-check**: it improves messages but still races between validation and commit. Never use validator annotations instead of unique indexes or transaction guards.

## 6. Query port and preview use case

~~~java
// application/RegistrationFactsReader.java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.RegistrationFacts;
import java.util.Optional;
import java.util.UUID;

public interface RegistrationFactsReader {
    Optional<RegistrationFacts> load(UUID studentId, UUID offeringId);
}
~~~

Preview result:

~~~java
package com.acme.enrollment.application;

public sealed interface PreviewResult {
    record Eligible() implements PreviewResult {}
    record OfferingNotFound() implements PreviewResult {}
    record AlreadyRegistered() implements PreviewResult {}
    record OfferingClosed() implements PreviewResult {}
    record TermLimitReached() implements PreviewResult {}
    record OfferingFull() implements PreviewResult {}
}
~~~

Use case:

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.RegistrationPolicy;
import java.util.UUID;

public final class PreviewRegistration {
    private final RegistrationFactsReader reader;
    private final RegistrationPolicy policy;

    public PreviewRegistration(
        RegistrationFactsReader reader,
        RegistrationPolicy policy
    ) {
        this.reader = reader;
        this.policy = policy;
    }

    public PreviewResult execute(UUID studentId, UUID offeringId) {
        var facts = reader.load(studentId, offeringId);
        if (facts.isEmpty()) {
            return new PreviewResult.OfferingNotFound();
        }

        return switch (policy.evaluate(facts.get())) {
            case ALLOWED -> new PreviewResult.Eligible();
            case ALREADY_REGISTERED -> new PreviewResult.AlreadyRegistered();
            case OFFERING_CLOSED -> new PreviewResult.OfferingClosed();
            case TERM_LIMIT_REACHED -> new PreviewResult.TermLimitReached();
            case OFFERING_FULL -> new PreviewResult.OfferingFull();
        };
    }
}
~~~

Preview serves the UI; it **does not reserve a seat** and does not guarantee a subsequent submit will succeed. `eligible: true` only means the facts at query time satisfied the policy.

## 7. Command port expresses an atomic operation

When the learner actually registers, the application calls an output port with a clear contract:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public interface EnrollmentRegistration {
    RegistrationOutcome registerAtomically(UUID studentId, UUID offeringId);
}
~~~

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public sealed interface RegistrationOutcome {
    record Created(UUID enrollmentId) implements RegistrationOutcome {}
    record AlreadyRegistered(UUID enrollmentId) implements RegistrationOutcome {}
    record OfferingNotFound() implements RegistrationOutcome {}
    record OfferingClosed() implements RegistrationOutcome {}
    record TermLimitReached() implements RegistrationOutcome {}
    record OfferingFull() implements RegistrationOutcome {}
}
~~~

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public final class RegisterEnrollment {
    private final EnrollmentRegistration registration;

    public RegisterEnrollment(EnrollmentRegistration registration) {
        this.registration = registration;
    }

    public RegistrationOutcome execute(UUID studentId, UUID offeringId) {
        if (studentId == null || offeringId == null) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }
        return registration.registerAtomically(studentId, offeringId);
    }
}
~~~

`registerAtomically` is a business boundary: `Created` is returned only after the Enrollment and related counters have committed. The adapter is allowed to query the database and use transactions/locking; the application receives no SQL or driver types.

## 8. Database constraints protect uniqueness and counters

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE student_term_quota (
    student_id UUID NOT NULL,
    term_id UUID NOT NULL,
    active_count INTEGER NOT NULL CHECK (active_count >= 0),
    max_active INTEGER NOT NULL CHECK (max_active >= 0),
    PRIMARY KEY (student_id, term_id),
    CHECK (active_count <= max_active)
);

CREATE TABLE offerings (
    offering_id UUID PRIMARY KEY,
    term_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'CLOSED')),
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved_seats INTEGER NOT NULL CHECK (reserved_seats >= 0),
    CHECK (reserved_seats <= capacity)
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    student_id UUID NOT NULL,
    offering_id UUID NOT NULL REFERENCES offerings(offering_id),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'APPROVED', 'CANCELLED'))
);

CREATE UNIQUE INDEX uq_active_student_offering
    ON enrollments(student_id, offering_id)
    WHERE status IN ('PENDING', 'APPROVED');
~~~

The partial unique index allows re-registration after an old record transitions to `CANCELLED`, while forbidding two active registrations for the same student/offering pair. `CHECK` constraints protect per-row counters; the unique index protects the business key. Quota rows must be provisioned beforehand. If a row is missing, that is a provisioning/data invariant error, not to be disguised as `TERM_LIMIT_REACHED`.

`offerings.term_id` is treated as immutable in this flow. If changing terms is permitted, the term-change operation must reconcile quotas/counters within a transaction.

## 9. Protecting aggregate limits with transactions and row locks

Maintain two counters:

- `student_term_quota.active_count`: number of active enrollments for a student in a term.
- `offerings.reserved_seats`: number of seats currently reserved in an offering.

Procedure inside **one transaction**:

1. Read `term_id` of the offering; this field is immutable during the registration flow.
2. Lock the quota row with `SELECT ... FOR UPDATE`.
3. Lock the offering row with `SELECT ... FOR UPDATE`.
4. Read active Enrollments and construct facts from the locked rows.
5. Run `RegistrationPolicy`.
6. If rejected, perform no writes.
7. If allowed, increment quota, increment reserved seats, insert the Enrollment, and insert an outbox event if needed.
8. Commit before returning `Created`.

Core SQL (using bind parameters, never concatenating raw input):

Parameter names `:student_id` and `:offering_id` below are illustrative bind notation; the actual JDBC driver/template maps them to library-supported placeholders such as `$1` or `?`.

~~~sql
BEGIN;

-- term_id is immutable in this flow.
SELECT term_id
FROM offerings
WHERE offering_id = :offering_id;

-- Lock quota first.
SELECT active_count, max_active
FROM student_term_quota
WHERE student_id = :student_id
  AND term_id = :term_id
FOR UPDATE;

-- Lock offering second, maintaining consistent lock order.
SELECT status, capacity, reserved_seats, term_id
FROM offerings
WHERE offering_id = :offering_id
FOR UPDATE;

-- After acquiring locks, check for duplicates.
SELECT enrollment_id
FROM enrollments
WHERE student_id = :student_id
  AND offering_id = :offering_id
  AND status IN ('PENDING', 'APPROVED');

-- Only when policy returns ALLOWED:
UPDATE student_term_quota
SET active_count = active_count + 1
WHERE student_id = :student_id
  AND term_id = :term_id
  AND active_count < max_active;

UPDATE offerings
SET reserved_seats = reserved_seats + 1
WHERE offering_id = :offering_id
  AND status = 'OPEN'
  AND reserved_seats < capacity;

INSERT INTO enrollments (
    enrollment_id, student_id, offering_id, status
) VALUES (
    :enrollment_id, :student_id, :offering_id, 'PENDING'
);

-- If outbox is needed, insert event here in the same transaction.
COMMIT;
~~~

The adapter must verify that each `UPDATE` affects exactly one row; otherwise, roll back the entire transaction. The two counters and the Enrollment **must never be committed separately**. If the policy rejects, no writes occur.

### Why lock quota first, then offering?

All related write paths must follow a consistent lock order to reduce deadlocks. Cancellation commands also need a compatible lock order. If an operation holds multiple quota/offering rows, lock in a stable ID order.

Reading `term_id` before locking the quota is safe only if `term_id` is immutable; when locking the offering, re-verify the term. If the offering disappeared or the term changed, abort the transaction and handle per contract.

Under `READ COMMITTED` isolation, two transactions can both read count 2 and both insert, bringing the count to 4. The row lock on quota serializes commands for the same student/term; conditional updates and constraints provide an extra layer of protection. Another option is `SERIALIZABLE` with full-transaction retries on serialization failures.

## 10. Adapter executes queries and invokes domain policy

Java pseudocode illustrating the adapter structure:

~~~java
public final class JdbcEnrollmentRegistration
    implements EnrollmentRegistration {

    private final JdbcTransactionRunner transactions;
    private final RegistrationPolicy policy;
    private final EnrollmentIdGenerator ids;

    public JdbcEnrollmentRegistration(
        JdbcTransactionRunner transactions,
        RegistrationPolicy policy,
        EnrollmentIdGenerator ids
    ) {
        this.transactions = transactions;
        this.policy = policy;
        this.ids = ids;
    }

    @Override
    public RegistrationOutcome registerAtomically(
        UUID studentId,
        UUID offeringId
    ) {
        return transactions.inTransaction(connection -> {
            // Read term, lock quota then offering.
            // Read duplicate and construct facts within the same transaction.
            LockedRegistrationState state =
                loadAndLockState(connection, studentId, offeringId);

            if (state == null) {
                return new RegistrationOutcome.OfferingNotFound();
            }

            var decision = policy.evaluate(state.facts());
            if (decision != RegistrationPolicy.Decision.ALLOWED) {
                return mapDenial(decision, state);
            }

            incrementQuota(connection, state);
            reserveOfferingSeat(connection, state);

            UUID enrollmentId = ids.next();
            insertEnrollment(
                connection, enrollmentId, studentId, offeringId
            );
            insertOutboxIfRequired(
                connection, enrollmentId, studentId, offeringId
            );

            // Runner returns outcome to caller only after COMMIT.
            return new RegistrationOutcome.Created(enrollmentId);
        });
    }

    // JDBC helpers executing the SQL in section 9, checking row counts
    // and throwing if invariants are violated.
}
~~~

This is **intentionally pseudocode**: `JdbcTransactionRunner`, `LockedRegistrationState`, `EnrollmentIdGenerator`, and the helpers must be implemented. The runner's contract must roll back when the callback throws, commit when the callback succeeds, and never return `Created` before the commit is confirmed.

The adapter does not own the business rule just because it invokes the policy. It supplies consistent facts from the database and calls the pure domain policy; the dependency direction remains adapter → domain. Naming the port `registerAtomically` groups operations that belong in one transaction into a meaningful contract instead of letting the use case micromanage individual SQL statements.

If the unique index catches a duplicate from another concurrent write path, the transaction must roll back all counter changes. The adapter maps violations of that specific uniqueness constraint to `AlreadyRegistered` only after verifying the corresponding record; other constraint errors are data/infrastructure errors. In PostgreSQL, after a constraint violation the transaction enters an aborted state; you must roll back before running a verification query in a new transaction, never continue querying inside the failed transaction.

### Cancellation must also update counters

When an Enrollment transitions from `PENDING`/`APPROVED` to `CANCELLED`, the same transaction must update the status, decrement `active_count`, decrement `reserved_seats`, and record an event if applicable. Changing only the status while forgetting the counters causes data drift. Systems with multiple write paths should have reconciliation/monitoring to detect drift.

## 11. Classifying business outcomes and technical errors

| Situation | Appropriate outcome |
| --- | --- |
| Active Enrollment already exists | `AlreadyRegistered` |
| Offering is closed | `OfferingClosed` |
| Term quota reached | `TermLimitReached` |
| Offering is out of seats | `OfferingFull` |
| Offering does not exist | `OfferingNotFound` |
| Counter/version changed unexpectedly | Retryable conflict or technical concurrency error |
| Database timeout | Technical failure |
| Unclear whether commit succeeded | Unknown outcome; requires idempotency/reconciliation |

Do not catch every `SQLException` and return `OfferingFull`. Doing so turns a database outage into a business rejection and suppresses monitoring signals.

If the connection drops right at commit, the caller may not know whether the transaction committed. Use an operation ID/idempotency key or look up by business key to retry safely; never assume it rolled back.

The HTTP adapter can map `OfferingNotFound` to 404; `TermLimitReached`/`OfferingFull` to 409 or 422 per the API contract; and technical errors to 5xx with a correlation ID, without leaking SQL details.

## 12. Unit tests for domain policy

Pure policy can be tested without a DB:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationPolicyTest {
    private final RegistrationPolicy policy =
        new RegistrationPolicy();

    private RegistrationFacts facts(
        boolean duplicate, boolean open,
        int active, int max, int reserved, int capacity
    ) {
        return new RegistrationFacts(
            duplicate, open, active, max, reserved, capacity
        );
    }

    @Test
    void allowsWhenAllRulesAreSatisfied() {
        assertEquals(
            RegistrationPolicy.Decision.ALLOWED,
            policy.evaluate(facts(false, true, 2, 3, 29, 30))
        );
    }

    @Test
    void duplicateHasDefinedPriority() {
        assertEquals(
            RegistrationPolicy.Decision.ALREADY_REGISTERED,
            policy.evaluate(facts(true, false, 3, 3, 30, 30))
        );
    }

    @Test
    void rejectsTermLimitAtTheBoundary() {
        assertEquals(
            RegistrationPolicy.Decision.TERM_LIMIT_REACHED,
            policy.evaluate(facts(false, true, 3, 3, 10, 30))
        );
    }

    @Test
    void rejectsFullOfferingAtTheBoundary() {
        assertEquals(
            RegistrationPolicy.Decision.OFFERING_FULL,
            policy.evaluate(facts(false, true, 1, 3, 30, 30))
        );
    }

    @Test
    void rejectsClosedOffering() {
        assertEquals(
            RegistrationPolicy.Decision.OFFERING_CLOSED,
            policy.evaluate(facts(false, false, 1, 3, 10, 30))
        );
    }
}
~~~

Tests protect priority and thresholds (`>=`, not `>`). Add boundary cases: capacity 0, maxActive 0, negative counts, and reserved greater than capacity. The `RegistrationFacts` constructor already rejects negative numbers and inconsistent counter states.

## 13. Use case and integration/concurrency tests

### Use case test

~~~java
@Test
void delegatesRegistrationAndReturnsAtomicOutcome() {
    UUID studentId = UUID.randomUUID();
    UUID offeringId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();

    EnrollmentRegistration port = (student, offering) -> {
        assertEquals(studentId, student);
        assertEquals(offeringId, offering);
        return new RegistrationOutcome.Created(enrollmentId);
    };

    RegisterEnrollment useCase = new RegisterEnrollment(port);

    assertEquals(
        new RegistrationOutcome.Created(enrollmentId),
        useCase.execute(studentId, offeringId)
    );
}
~~~

This test verifies the command passes through the right port; it **does not** prove the adapter implements transactions/locking correctly.

### Integration test for quotas against a real database

Use the same primary database engine as production (e.g., PostgreSQL via Testcontainers), two connections, and fixtures with pre-provisioned quota rows:

~~~java
// Pseudocode: two offerings in the same term,
// student quota has max_active=1, active_count=0.
var first = executor.submit(() ->
    registrationA.registerAtomically(studentId, offeringA)
);
var second = executor.submit(() ->
    registrationB.registerAtomically(studentId, offeringB)
);

var outcomes = List.of(first.get(), second.get());

assertEquals(
    1,
    outcomes.stream()
        .filter(RegistrationOutcome.Created.class::isInstance)
        .count()
);
assertEquals(1, readCommittedActiveCount(studentId, termId));
assertTrue(readCommittedActiveCount(studentId, termId) <= 1);
~~~

Write a similar test for **the last seat**: two different students concurrently register for an offering with capacity 1; only one gets `Created`, and `reserved_seats` equals 1.

Test uniqueness: two concurrent requests for the same student/offering; only one active Enrollment exists and counters do not increment twice.

### Fault injection

Force `INSERT enrollments` or `INSERT outbox` to fail after the adapter has incremented the counters. Read with a new connection and confirm:
- `active_count` did not increase,
- `reserved_seats` did not increase,
- Enrollment does not exist,
- outbox event does not exist.

This tests **real rollback**; a fake repository cannot substitute for it.

## 14. Anti-patterns and design checklist

| Anti-pattern | Problem | Adjustment |
| --- | --- | --- |
| Query exists then insert, no unique constraint | Race creates duplicates | Unique index + map specific conflict |
| COUNT then insert under READ COMMITTED | Two requests both exceed quota | Locked quota row/conditional update or serializable + retry |
| Validate only on the frontend | Easily bypassed | Server-side policy and persistence guards |
| Domain calls repository/SQL directly | Violates Dependency Rule | Facts via port; pure policy |
| ORM entity as validation model | Couples schema/lifecycle | Facts DTO/record and mapper |
| Catch all DB errors as "offering full" | Hides outages/bugs | Error taxonomy |
| Return success before commit | Reports false success | Outcome after commit |
| Increment counter and insert in two transactions | Counter drift | One atomic transaction |
| Cancellation forgets to decrement counters | Quota/capacity leaks | Same transaction as status change |
| Treat preview as a reservation | Stale snapshot | Revalidate inside command transaction |

Before finalizing data-dependent validation, check:

- Is the rule **unique, per-row, or an aggregate limit**?
- Which facts must be read and which port owns the query?
- Can the policy be unit-tested purely with facts?
- Is preview documented as a snapshot?
- How will two requests reading the same snapshot be handled?
- Does the database have the right unique/check constraints?
- How are aggregate counters locked/conditionally updated/serialized?
- Do create, cancel, and admin adjustments maintain the same invariants?
- Do related mutations commit/roll back together?
- Are retries idempotent and bounded?
- Are technical failures separated from business rejections?
- Do tests use a real DB for concurrency and rollback?

## 15. Summary

Rules requiring data queries should not turn the domain into a place that calls the database. **Read facts through a port, evaluate with a business-meaningful policy, and protect the write outcome with transactions and constraints.**

For uniqueness, a database unique index is the final line of defense. For aggregate limits, a synchronization mechanism such as a locked quota row, conditional update, or serializable transaction with retries is required. A single query before insert is insufficient under concurrent requests.

In Clean Architecture, the adapter queries and maps data; the domain/application owns policies and outcomes; the use case calls the output port; the persistence adapter ensures uniqueness, counters, transactions, and commit semantics; and tests separate pure policy unit tests from integration/concurrency/rollback tests.

**Proper validation does not just answer "is the current data valid?", it also guarantees "after commit, invariants still hold even when multiple requests run concurrently."**
