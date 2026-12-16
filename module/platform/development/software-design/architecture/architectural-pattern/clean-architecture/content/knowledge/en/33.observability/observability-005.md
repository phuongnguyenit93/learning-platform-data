# Designing an Audit Port When Audit Logging Is an Application Requirement

## 1. When Is Auditing an Application Responsibility?

Not every log needs an output port. Debug logs, performance metrics, and request traces usually belong to observability infrastructure. They can be added via middleware, interceptors, or agents without the use case needing to know.

An audit trail differs in that it records **who performed which business action, on which object, when, and with what outcome** to support accountability, investigations, or compliance requirements. If an operation is considered complete only when the audit record is durably persisted, auditing is part of the application's contract. In that case, the application must define an output port.

For example: an administrator grants or revokes course access. The system must record the actor, the affected learner, the course, the before/after state, the reason, and the timestamp. If saving the permission succeeds but the audit is lost, the organization cannot explain who changed access. The use case must control both outcomes.

Ask:

- Is the record business or security evidence that must be retained long-term?
- Can the action be considered successful if the audit is not recorded?
- Is there a requirement to query by actor, subject, time, or correlation ID?
- Are there regulations on integrity, read permissions, and retention periods?

If the answers show that auditing is a business commitment, define `AuditPort` in the application layer. If logs are needed only for diagnostics, do not inject a logger into every use case and do not turn technical logs into audit records.

## 2. Distinguishing Audit Trails from Logs, Metrics, Traces, and Event Sourcing

| Mechanism | Primary Question | Typical Content |
| --- | --- | --- |
| Diagnostic log | What happened inside the program? | Exceptions, messages, debug context |
| Metric | How fast/slow is the system, or how many errors occur? | Counters, gauges, histograms |
| Distributed trace | Which services did a request pass through? | Spans, timings, trace IDs |
| Audit trail | Who did what to which object? | Actor, action, subject, outcome, time |
| Domain event/event sourcing | How did business state change? | Domain events or an event stream as the source of truth |

An audit trail is not automatically event sourcing. Auditing may store only actions requiring accountability, whereas event sourcing stores events as the source of truth for reconstructing state. Likewise, a domain event is not inherently an audit record: it may lack the actor, reason, authentication source, or investigative information.

A system may produce all three: a permission-change use case emits the domain event `CourseAccessGranted`, the audit record captures the actor and reason, and diagnostic logs record processing duration. Each has its own purpose, access permissions, and retention policy.

## 3. Placing the Audit Port at the Right Boundary

The application owns the audit interface and data types because the use case must commit to recording it. Adapters implement the port using a database, an append-only store, or an outbox. The domain does not depend on loggers, SQL, message brokers, or SIEM systems.

```mermaid
flowchart LR
    HTTP["HTTP / Admin UI"] --> UC["ChangeCourseAccess use case"]
    UC --> AUTH["Authorization policy port"]
    UC --> REPO["CourseAccessRepository port"]
    UC --> AUDIT["AuditPort"]
    REPO --> DB["Access persistence adapter"]
    AUDIT --> OUTBOX["Audit outbox adapter"]
    OUTBOX --> DB
    DB --> DISPATCH["Outbox dispatcher"]
    DISPATCH --> SIEM["Audit archive / SIEM"]
```

Dependencies point inward: the use case calls ports defined by the application. Adapters know the storage and transport technologies. If the audit must commit together with the business change, the adapter writes to an outbox in the same database transaction; a dispatcher forwards records to the external audit system after commit.

Do not inject `Logger`, `EntityManager`, `JdbcTemplate`, or a SIEM SDK directly into entities or use cases. Doing so couples business policy to an operational mechanism.

## 4. Designing an Audit Record with Stable Semantics

A useful audit record typically needs:

- **Event ID:** unique identifier to prevent duplicate writes and support reconciliation.
- **Actor:** authenticated identity performing the action; may be a user or a service account.
- **Action:** action type with a stable name.
- **Subject:** affected target, such as a learner's access in a course.
- **Outcome:** result or before/after state.
- **Occurred at:** business timestamp, stored in UTC.
- **Correlation ID:** links to the related request/workflow.
- **Reason/context:** reason code and minimal permitted metadata.

Do not write the entire request body into the audit. Tokens, passwords, secrets, sensitive payment information, or unnecessary personal data must be excluded. Prefer schema-defined, allowlisted metadata over free-form maps.

### 4.1. Application-Owned Model and Port

```java
// application/audit/ActorId.java
package vn.edu.learning.application.audit;

public record ActorId(String value) {
    public ActorId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Actor ID is required");
        }
    }
}
```

```java
// application/audit/AuditAction.java
package vn.edu.learning.application.audit;

public enum AuditAction {
    COURSE_ACCESS_GRANTED,
    COURSE_ACCESS_REVOKED
}
```

```java
// application/audit/AuditRecord.java
package vn.edu.learning.application.audit;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record AuditRecord(
        UUID eventId,
        ActorId actorId,
        AuditAction action,
        String subjectType,
        String subjectId,
        String previousState,
        String newState,
        String reasonCode,
        Instant occurredAt,
        String correlationId) {
    public AuditRecord {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(occurredAt);
        requireText(subjectType, "subjectType");
        requireText(subjectId, "subjectId");
        requireText(previousState, "previousState");
        requireText(newState, "newState");
        requireText(reasonCode, "reasonCode");
        requireText(correlationId, "correlationId");
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

```java
// application/audit/AuditPort.java
package vn.edu.learning.application.audit;

public interface AuditPort {
    void append(AuditRecord record);
}
```

The `append` method has a clear contract: the record is added to the same unit of work as the business change; if the adapter cannot write to the current transaction/outbox, it must fail. The record becomes durable only after the outer transaction commits successfully. With an outbox, this means the outbox row has committed alongside the business change, not necessarily that it has already been delivered to the SIEM.

### 4.2. Actor Must Come from a Trusted Source

The HTTP adapter obtains `ActorId` from the authenticated principal/session/token and then constructs the command. Do not accept an arbitrary `actorId` from a JSON body for the use case to record in the audit. If a service account performs the action, the actor must reflect the authenticated and traceable service identity.

## 5. Example Use Case Changing Access Permissions

To focus on auditing, the example uses a simple aggregate with two states. In a real system, grant/revoke behavior and authorization policies must reflect domain rules.

### 5.1. Domain Model and Repository Port

```java
// domain/access/AccessStatus.java
package vn.edu.learning.domain.access;

public enum AccessStatus {
    REVOKED,
    GRANTED
}
```

```java
// domain/access/CourseAccess.java
package vn.edu.learning.domain.access;

import java.util.Objects;

public final class CourseAccess {
    private final String learnerId;
    private final String courseId;
    private AccessStatus status;

    public CourseAccess(String learnerId, String courseId, AccessStatus status) {
        this.learnerId = requireText(learnerId);
        this.courseId = requireText(courseId);
        this.status = Objects.requireNonNull(status);
    }

    public boolean grant() {
        if (status == AccessStatus.GRANTED) {
            return false;
        }
        status = AccessStatus.GRANTED;
        return true;
    }

    public boolean revoke() {
        if (status == AccessStatus.REVOKED) {
            return false;
        }
        status = AccessStatus.REVOKED;
        return true;
    }

    public String learnerId() { return learnerId; }
    public String courseId() { return courseId; }
    public AccessStatus status() { return status; }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ID is required");
        }
        return value;
    }
}
```

```java
// application/access/CourseAccessRepository.java
package vn.edu.learning.application.access;

import vn.edu.learning.domain.access.CourseAccess;

public interface CourseAccessRepository {
    CourseAccess get(String learnerId, String courseId);
    void save(CourseAccess access);
}
```

```java
// application/access/AccessChangeAuthorizer.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.ActorId;

public interface AccessChangeAuthorizer {
    void ensureCanChange(ActorId actorId, String learnerId, String courseId);
}
```

The authorization port enables the use case to check permissions before making changes. The adapter must supply an authenticated actor; the policy can be implemented by a domain/application service or an adapter depending on the data source, while the contract is owned by the application.

### 5.2. Command and Use Case

```java
// application/access/ChangeCourseAccessCommand.java
package vn.edu.learning.application.access;

import java.util.Objects;
import vn.edu.learning.application.audit.ActorId;

public record ChangeCourseAccessCommand(
        ActorId actorId,
        String learnerId,
        String courseId,
        boolean grant,
        String reasonCode,
        String correlationId) {
    public ChangeCourseAccessCommand {
        Objects.requireNonNull(actorId);
        requireText(learnerId, "learnerId");
        requireText(courseId, "courseId");
        requireText(reasonCode, "reasonCode");
        requireText(correlationId, "correlationId");
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

```java
// application/access/ChangeCourseAccess.java
package vn.edu.learning.application.access;

import java.time.Clock;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;
import vn.edu.learning.application.audit.*;
import vn.edu.learning.domain.access.*;

public final class ChangeCourseAccess {
    private final AccessChangeAuthorizer authorizer;
    private final CourseAccessRepository repository;
    private final AuditPort audit;
    private final Clock clock;
    private final Supplier<UUID> eventIds;

    public ChangeCourseAccess(
            AccessChangeAuthorizer authorizer,
            CourseAccessRepository repository,
            AuditPort audit,
            Clock clock,
            Supplier<UUID> eventIds) {
        this.authorizer = Objects.requireNonNull(authorizer);
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
        this.clock = Objects.requireNonNull(clock);
        this.eventIds = Objects.requireNonNull(eventIds);
    }

    public boolean execute(ChangeCourseAccessCommand command) {
        authorizer.ensureCanChange(
                command.actorId(), command.learnerId(), command.courseId());

        CourseAccess access = repository.get(
                command.learnerId(), command.courseId());
        AccessStatus before = access.status();
        boolean changed = command.grant() ? access.grant() : access.revoke();
        if (!changed) {
            return false;
        }

        repository.save(access);
        AuditAction action = command.grant()
                ? AuditAction.COURSE_ACCESS_GRANTED
                : AuditAction.COURSE_ACCESS_REVOKED;
        audit.append(new AuditRecord(
                eventIds.get(),
                command.actorId(),
                action,
                "COURSE_ACCESS",
                command.learnerId() + ":" + command.courseId(),
                before.name(),
                access.status().name(),
                command.reasonCode(),
                clock.instant(),
                command.correlationId()));
        return true;
    }
}
```

The use case creates an audit record only when state actually changes. A repeated grant command does not produce a false audit event claiming a change that never occurred. If the organization also needs to record rejected attempts or no-op commands, define separate actions/outcomes for those cases instead of distorting the meaning of `COURSE_ACCESS_GRANTED`.

## 6. Ensuring Consistency Between Audit and Business Changes

This is the most critical decision for an audit port. If access permissions are saved while the audit is not recorded, the system enters an unaccountable state. If the audit is recorded while the permission change rolls back, the audit describes a change that never committed.

### 6.1. Same Transaction When Sharing a Database

If the repository and audit store share the same database, adapters can write both in one transaction:

1. Load and update `CourseAccess`.
2. Insert the audit record into the audit or outbox table.
3. Commit the transaction.
4. Only when the commit succeeds is the use case considered complete.

The transaction boundary is usually configured at the composition root or in a decorator wrapping the use case. Both the repository adapter and the audit adapter must participate in the same transaction/connection. Merely invoking two adapters sequentially does not automatically create atomicity.

### 6.2. Outbox When the Audit Archive Is External

Do not call a SIEM or audit service synchronously over the network inside the use case transaction and assume both systems commit atomically. Instead:

- `AuditPort.append` writes an audit envelope into the outbox within the business transaction.
- Committing makes the domain change and audit envelope either coexist or roll back together.
- A dispatcher reads the outbox after commit and delivers records to the audit archive.
- On delivery failure, the dispatcher retries per policy; the event ID enables idempotent handling by the consumer.
- Mark delivered only after receiving acknowledgement per contract.

An outbox prevents losing audit records between the business commit and message delivery. It does not by itself guarantee exactly-once delivery; consumers should deduplicate by event ID.

### 6.3. Audit Failure Policy

| Data Type | When Writing Fails | Appropriate Behavior |
| --- | --- | --- |
| Mandatory audit for sensitive actions | Cannot fulfill the commitment | Fail the use case / roll back transaction |
| Diagnostic log | Logging backend temporarily down | Usually does not block business flow; fallback/metric |
| Metric/trace export | Collector unavailable | Buffer/drop per operational policy |
| External audit archive with durable outbox | SIEM temporarily down after commit | Keep pending, retry, and alert on backlog |

Do not silently swallow `AuditPort` exceptions when auditing is mandatory. Conversely, do not use the audit port to send every debug message; doing so creates unnecessary coupling to audit storage.

## 7. Audit Writing Adapter and Composition Root

An implementation can write to an outbox table. The example below focuses on the contract; `AuditOutboxStore` is a persistence adapter sharing the same transaction as `CourseAccessRepository`.

```java
// adapters/audit/AuditOutboxStore.java
package vn.edu.learning.adapters.audit;

import vn.edu.learning.application.audit.AuditRecord;

interface AuditOutboxStore {
    void insert(AuditRecord record);
}
```

```java
// adapters/audit/SqlAuditAdapter.java
package vn.edu.learning.adapters.audit;

import java.util.Objects;
import vn.edu.learning.application.audit.AuditPort;
import vn.edu.learning.application.audit.AuditRecord;

public final class SqlAuditAdapter implements AuditPort {
    private final AuditOutboxStore store;

    public SqlAuditAdapter(AuditOutboxStore store) {
        this.store = Objects.requireNonNull(store);
    }

    @Override
    public void append(AuditRecord record) {
        store.insert(record);
    }
}
```

`AuditOutboxStore.insert` must write durably and participate in the same transaction. The adapter must not catch exceptions and return success. If the store fails to write, the error must propagate to the transaction boundary so it rolls back.

The composition root wires the implementation:

```java
var auditPort = new SqlAuditAdapter(auditOutboxStore);
var accessUseCase = new ChangeCourseAccess(
        accessChangeAuthorizer,
        courseAccessRepository,
        auditPort,
        Clock.systemUTC(),
        UUID::randomUUID);
```

This wiring snippet is conceptual; the application's transaction manager/decorator must ensure the repository and outbox store share the same transaction. The use case does not instantiate SQL adapters or SIEM clients itself.

## 8. Testing Use Cases with a Fake AuditPort

In unit tests, a fake audit port can store records in a list to verify their contents. This fake does not test database durability or transactions; it only proves the use case produces the right audit record across the boundary.

### 8.1. Fake Repository and Fake Audit

```java
// test/support/InMemoryCourseAccessRepository.java
package vn.edu.learning.application.access;

import java.util.HashMap;
import java.util.Map;
import vn.edu.learning.domain.access.CourseAccess;

final class InMemoryCourseAccessRepository implements CourseAccessRepository {
    private record Key(String learnerId, String courseId) {}
    private final Map<Key, CourseAccess> data = new HashMap<>();

    InMemoryCourseAccessRepository(CourseAccess... initial) {
        for (CourseAccess access : initial) {
            data.put(new Key(access.learnerId(), access.courseId()), access);
        }
    }

    @Override
    public CourseAccess get(String learnerId, String courseId) {
        CourseAccess access = data.get(new Key(learnerId, courseId));
        if (access == null) {
            throw new IllegalArgumentException("Access record not found");
        }
        return new CourseAccess(
                access.learnerId(), access.courseId(), access.status());
    }

    @Override
    public void save(CourseAccess access) {
        data.put(
                new Key(access.learnerId(), access.courseId()),
                new CourseAccess(
                        access.learnerId(), access.courseId(), access.status()));
    }
}
```

```java
// test/support/InMemoryAuditPort.java
package vn.edu.learning.application.access;

import java.util.ArrayList;
import java.util.List;
import vn.edu.learning.application.audit.*;

final class InMemoryAuditPort implements AuditPort {
    private final List<AuditRecord> records = new ArrayList<>();

    @Override
    public void append(AuditRecord record) {
        records.add(record);
    }

    List<AuditRecord> records() {
        return List.copyOf(records);
    }
}
```

Fake authorizer for use case tests:

```java
// test/application/access/AllowAccessChange.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.ActorId;

final class AllowAccessChange implements AccessChangeAuthorizer {
    @Override
    public void ensureCanChange(ActorId actorId, String learnerId, String courseId) {
        // Test fixture grants permission.
    }
}
```

### 8.2. Verifying State and Audit Record

```java
// test/application/access/ChangeCourseAccessTest.java
package vn.edu.learning.application.access;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.audit.*;
import vn.edu.learning.domain.access.*;

class ChangeCourseAccessTest {
    private static final Instant NOW =
            Instant.parse("2026-11-20T10:00:00Z");
    private static final UUID EVENT_ID =
            UUID.fromString("00000000-0000-0000-0000-000000000123");

    @Test
    void recordsActorActionSubjectAndStateTransition() {
        var actor = new ActorId("admin-9");
        var repository = new InMemoryCourseAccessRepository(
                new CourseAccess("learner-7", "course-3", AccessStatus.REVOKED));
        var audit = new InMemoryAuditPort();
        var useCase = new ChangeCourseAccess(
                new AllowAccessChange(),
                repository,
                audit,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> EVENT_ID);

        boolean changed = useCase.execute(new ChangeCourseAccessCommand(
                actor, "learner-7", "course-3", true,
                "SUPPORT_REQUEST", "request-abc"));

        assertTrue(changed);
        assertEquals(
                AccessStatus.GRANTED,
                repository.get("learner-7", "course-3").status());
        assertEquals(1, audit.records().size());

        AuditRecord record = audit.records().get(0);
        assertEquals(EVENT_ID, record.eventId());
        assertEquals(actor, record.actorId());
        assertEquals(AuditAction.COURSE_ACCESS_GRANTED, record.action());
        assertEquals("COURSE_ACCESS", record.subjectType());
        assertEquals("learner-7:course-3", record.subjectId());
        assertEquals("REVOKED", record.previousState());
        assertEquals("GRANTED", record.newState());
        assertEquals("SUPPORT_REQUEST", record.reasonCode());
        assertEquals(NOW, record.occurredAt());
        assertEquals("request-abc", record.correlationId());
    }

    @Test
    void doesNotAppendAuditWhenStateDoesNotChange() {
        var repository = new InMemoryCourseAccessRepository(
                new CourseAccess("learner-7", "course-3", AccessStatus.GRANTED));
        var audit = new InMemoryAuditPort();
        var useCase = new ChangeCourseAccess(
                new AllowAccessChange(),
                repository,
                audit,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> EVENT_ID);

        boolean changed = useCase.execute(new ChangeCourseAccessCommand(
                new ActorId("admin-9"), "learner-7", "course-3", true,
                "SUPPORT_REQUEST", "request-def"));

        assertFalse(changed);
        assertTrue(audit.records().isEmpty());
    }
}
```

Tests fix the `Clock` and event ID so they do not depend on wall-clock time or random UUIDs.

### 8.3. Testing Audit Failure

If auditing is mandatory, the use case must not swallow the failure:

```java
// test/application/access/FailingAuditPort.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.AuditPort;
import vn.edu.learning.application.audit.AuditRecord;

final class FailingAuditPort implements AuditPort {
    @Override
    public void append(AuditRecord record) {
        throw new IllegalStateException("Audit store unavailable");
    }
}
```

Add the following method to the `ChangeCourseAccessTest` class:

```java
@Test
void propagatesFailureWhenRequiredAuditCannotBeAppended() {
    var repository = new InMemoryCourseAccessRepository(
            new CourseAccess("learner-7", "course-3", AccessStatus.REVOKED));
    var useCase = new ChangeCourseAccess(
            new AllowAccessChange(),
            repository,
            new FailingAuditPort(),
            Clock.fixed(NOW, ZoneOffset.UTC),
            () -> EVENT_ID);
    var command = new ChangeCourseAccessCommand(
            new ActorId("admin-9"), "learner-7", "course-3", true,
            "SUPPORT_REQUEST", "request-failure");

    assertThrows(
            IllegalStateException.class,
            () -> useCase.execute(command));
}
```

This unit test only verifies that the failure is propagated. An in-memory fake repository has no transaction rollback; proving that the access update also rolls back when the outbox insert fails requires an adapter integration test with a real database and transaction manager.

## 9. Testing Adapters and Audit Integrity

Use case unit tests do not prove that audits are durably persisted. Additional testing is needed at the persistence boundary:

| Test | What to Verify |
| --- | --- |
| Adapter mapping | `AuditRecord` maps accurately to columns/schema |
| Transaction atomicity | When outbox insert fails, the permission change also rolls back |
| Durability | After commit, the audit record still exists when recreating the repository |
| Idempotency | Resending the same event ID does not create unintended duplicate records |
| Append-only | Application role cannot modify or delete committed audits |
| Dispatcher retry | Archive failures do not lose outbox records |
| Authorization | Unauthorized actors cannot perform unauthorized changes |
| Privacy | Secrets/tokens/PII outside the allowlist do not appear in records |

Transaction atomicity tests should use a production-compatible database or Testcontainers. Fake/in-memory tests cannot replace verifying database isolation, rollback, and unique constraints.

## 10. Security, Access Control, and Retention

Audit records are typically more sensitive than diagnostic logs because they reveal who did what. The design should:

- Separate append permissions from read permissions; the business application has no permission to arbitrarily update or delete old records.
- Restrict audit query access by role, purpose, and tenant scope.
- Use stable action codes, UTC timestamps, and unique event IDs.
- Store only necessary data; avoid tokens, passwords, secrets, and raw payloads.
- Establish a retention policy, archiving process, and legal-hold handling where applicable.
- Record correlation IDs to link audits to requests without copying the entire request.
- Detect gaps, duplicates, outbox backlogs, and dispatcher failures using dedicated metrics/alerts.

Append-only does not mean data can never be deleted under any circumstances. Legal or retention regulations may require deletion or anonymization after a period; that process must be controlled, audited itself, and strictly permissioned.

For strong tamper-resistance requirements, consider separate database permissions, immutable storage, digital signatures/hash chains, or controlled archives. A hash chain is useful only when keys and checkpoints are protected; adding a hash column alone does not automatically create tamper-proof evidence.

## 11. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using a logger instead of an audit port for mandatory actions | Logs can be filtered, lost, or lack a stable schema | Define `AuditPort` and `AuditRecord` |
| Writing audits directly from entities | Domain depends on infrastructure and actor/request context | Have the use case call an output port |
| Swallowing audit errors and returning success | Actions lack required evidence | Fail the transaction when auditing is mandatory |
| Calling SIEM synchronously inside a transaction | Increases latency, network dependency, hard to keep atomic | Write to an outbox in the same transaction |
| Logging the entire request body | Leaks secrets/PII and loses schema control | Allowlist meaningful fields |
| Using free-form action strings | Hard to aggregate, prone to typos | Stable, versioned enums/codes |
| Treating auditing as event sourcing | Confuses audit trail goals with source of truth | Clarify the semantics of each record |
| Allowing arbitrary updates/deletes | Breaks integrity | Append-only permissions and controlled retention |
| Testing only with a fake `AuditPort` | Transactions and durability remain untested | Add adapter integration tests |

## 12. Process for Designing an Audit Port

1. Identify which actions strictly require auditing and which need only diagnostic logs.
2. Define actor, action, subject, outcome, timestamp, correlation, and reason.
3. Determine permitted data; strip secrets and unnecessary PII.
4. Place `AuditPort` and `AuditRecord` in the application layer.
5. Call the port from the use case at the point where change semantics are determined.
6. Choose a failure policy: roll back when auditing is mandatory; best-effort only for telemetry.
7. Use a shared transaction or outbox to ensure no records are lost.
8. Write unit tests for record contents and unchanged/failure branches.
9. Write adapter tests for durability, rollback, idempotency, access control, and retention.
10. Monitor backlog, retries, duplicates, and audit access in operations.

## 13. Conclusion

When auditing is a business or security commitment, model it as an output port owned by the application. The use case builds a structured audit record and calls the port; the adapter handles storage, transactions, outbox, and delivery. This keeps the domain independent of loggers, databases, and SIEMs while making clear that an action is complete only when the mandatory audit has been durably recorded.

Testing must span two layers: unit tests verify that actor/action/subject/state/time/correlation are produced accurately; adapter integration tests verify rollback, durability, append-only behavior, and retries. Keep audits distinct from logs/metrics/traces, limit sensitive data, and never swallow mandatory audit errors.

**Self-assessment question:** If the database or SIEM is temporarily unable to write, which use cases must roll back, which can proceed, and what evidence proves no audit is lost between the business commit and delivery to the archive? If you can answer these, the audit port has a clear enough contract and failure semantics.
