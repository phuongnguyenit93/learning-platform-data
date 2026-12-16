# Integrating CQRS Without Defaulting to Separate Databases or Event Sourcing

## 1. CQRS Separates Writes and Reads

CQRS (Command Query Responsibility Segregation) separates two intents:

- **Command** requests a state change and enforces business rules.
- **Query** only reads data, causing no side effects.

A learning system may need a command to enroll a learner and a screen displaying the count of enrolled learners. The two operations have different needs: the command must protect capacity and prevent duplicate enrollments; the query needs to return compact, display-friendly data. CQRS lets you design each flow to fit its purpose.

**CQRS does not imply two databases, microservices, or event sourcing.** You can separate command/query models in application and share a single relational database. Only add a separate read database or event sourcing when there is a concrete requirement for read load, independent scaling, change history, or asynchronous projections.

This lesson belongs to the **Architecture Comparisons** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

After this lesson, you will be able to separate commands and queries at the use case level, place both ports in application, share persistence when appropriate, choose dedicated read projections, and test consistency without mechanically adding event sourcing.

## 2. Distinguishing Commonly Conflated Choices

| Concept | What Is Separated | What Is Not Required |
| --- | --- | --- |
| CQRS | Models/handlers for commands and queries | Two databases |
| Database-per-side | Storage locations for write model and read model | Event sourcing |
| Event sourcing | Source of truth is an append-only event stream; state is rebuilt from events | CQRS |
| Outbox/projection | Reliable mechanism to publish events and update read models | Event sourcing |

Standard CRUD remains appropriate when reads and writes are simple, share the same model, and have no distinct optimization needs. CQRS helps when commands and queries have noticeably different rules, data shapes, or loads.

Examples:

- `EnrollLearner` is a command: checks enrollment conditions, writes the enrollment, and returns an outcome.
- `GetCourseEnrollmentSummary` is a query: returns the course title, capacity, and active enrollment count.
- The query can use an SQL projection joining multiple tables, while the command uses a transaction to protect invariants.

There is no need to create two services just to have two handlers. The initial boundary can simply be two use cases and two output ports within the same application.

## 3. Separating Commands and Queries in Application

A command describes the intent to change state:

```java
// application/EnrollLearnerCommand.java
package com.acme.learning.enrollment.application;

public record EnrollLearnerCommand(String learnerId, String courseId) {
    public EnrollLearnerCommand {
        if (learnerId == null || learnerId.isBlank()
                || courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ENROLLMENT_COMMAND");
        }
    }
}
```

Domain object holding the data to be written:

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
    String id,
    String learnerId,
    String courseId,
    Instant registeredAt
) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(registeredAt);
    }
}
```

Output port for the command and its outcome:

```java
// application/port/out/EnrollmentWriteResult.java
package com.acme.learning.enrollment.application.port.out;

public enum EnrollmentWriteResult {
    CREATED,
    COURSE_NOT_FOUND,
    REGISTRATION_CLOSED,
    ALREADY_ENROLLED,
    COURSE_FULL
}
```

```java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentWriter {
    EnrollmentWriteResult enroll(Enrollment enrollment);
}
```

The query returns a read model tailored to the screen, without being forced to return the full entity:

```java
// application/port/out/CourseEnrollmentSummary.java
package com.acme.learning.enrollment.application.port.out;

public record CourseEnrollmentSummary(
    String courseId,
    String title,
    int capacity,
    int activeEnrollments
) {
    public int availableSeats() {
        return Math.max(0, capacity - activeEnrollments);
    }
}
```

```java
// application/port/out/CourseEnrollmentReader.java
package com.acme.learning.enrollment.application.port.out;

import java.util.Optional;

public interface CourseEnrollmentReader {
    Optional<CourseEnrollmentSummary> findSummary(String courseId);
}
```

Both ports are owned by application. `EnrollmentWriter` expresses the capability to change state; `CourseEnrollmentReader` expresses the data the query needs. Neither mentions JDBC, ORM, Redis, or database names.

## 4. Command Handler Executing Business Logic

The use case takes the required dependencies and returns the command outcome. IDs and time are supplied via dependencies so tests are deterministic:

```java
// application/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    String nextId();
}
```

```java
// application/EnrollLearner.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class EnrollLearner {
    private final EnrollmentWriter writer;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public EnrollLearner(
            EnrollmentWriter writer,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.writer = Objects.requireNonNull(writer);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public EnrollmentWriteResult execute(EnrollLearnerCommand command) {
        var enrollment = new Enrollment(
            ids.nextId(),
            command.learnerId(),
            command.courseId(),
            clock.instant()
        );
        return writer.enroll(enrollment);
    }
}
```

The adapter performs validation and writes inside a transaction. For capacity-limited enrollment, the transaction must lock or conditionally update so two concurrent requests cannot claim the last seat at the same time:

```sql
BEGIN;

-- Lock the course row to serialize concurrent enrollments for the same course.
SELECT id, registration_open, capacity, enrolled_count
FROM courses
WHERE id = :course_id
FOR UPDATE;

-- Check that the course exists, is open, learner is not already enrolled,
-- and enrolled_count < capacity.
-- If conditions are not met: return corresponding outcome without inserting enrollment.

INSERT INTO enrollments
    (id, learner_id, course_id, registered_at, status)
VALUES
    (:id, :learner_id, :course_id, :registered_at, 'ACTIVE');

UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE id = :course_id;

COMMIT;
```

This is a transaction sketch; the adapter must roll back if insert/update fails and have a unique constraint on the learner/course pair to guard against duplicate requests. Row-locking details and syntax may vary by database. Invariants are protected on the write side, not based on seat counts from a stale query cache.

## 5. Query Handler Using a Dedicated Read Model

The query handler depends only on the reader port:

```java
// application/GetCourseEnrollmentSummary.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import java.util.Optional;
import java.util.Objects;

public final class GetCourseEnrollmentSummary {
    private final CourseEnrollmentReader reader;

    public GetCourseEnrollmentSummary(CourseEnrollmentReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    public Optional<CourseEnrollmentSummary> execute(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("COURSE_ID_REQUIRED");
        }
        return reader.findSummary(courseId);
    }
}
```

A JDBC read adapter can fetch the projection in a single query:

```sql
SELECT
    c.id AS course_id,
    c.title,
    c.capacity,
    COUNT(e.id) AS active_enrollments
FROM courses c
LEFT JOIN enrollments e
    ON e.course_id = c.id
   AND e.status = 'ACTIVE'
WHERE c.id = :course_id
GROUP BY c.id, c.title, c.capacity;
```

The adapter maps columns to `CourseEnrollmentSummary`. This is a read model: it is designed for display needs and does not have to mirror the structure of the `Enrollment` entity.

Command and query can share **the same database, the same transaction manager, and the same schema**. You can place them in two separate adapters to optimize queries independently, or one adapter can implement both ports if scale is small and boundaries remain clear.

## 6. Same Database Is a Sensible Default

A simple CQRS setup can look like this:

```mermaid
flowchart TB
    Client --> CommandAPI["Command endpoint"]
    Client --> QueryAPI["Query endpoint"]
    CommandAPI --> CommandUseCase["EnrollLearner"]
    QueryAPI --> QueryUseCase["GetCourseEnrollmentSummary"]
    CommandUseCase --> WriterPort["EnrollmentWriter port"]
    QueryUseCase --> ReaderPort["CourseEnrollmentReader port"]
    WriterPort --> WriteAdapter["Transactional write adapter"]
    ReaderPort --> ReadAdapter["Projection read adapter"]
    WriteAdapter --> DB[("One relational database")]
    ReadAdapter --> DB
    Root["Composition Root"] -. wires .-> WriteAdapter
    Root -. wires .-> ReadAdapter
```

Benefits:

- No replication lag between two independent databases.
- Once a command commits, queries reading the primary database can observe the new data under appropriate transaction isolation.
- Simpler operations, backups, and deployments.
- Queries can still be optimized with dedicated projections, indexes, and SQL without polluting the domain model.

Do not confuse "same database" with "must share the same model." You can have a normalized write model and dedicated read projections on the same relational database.

## 7. When Is a Separate Read Database or Asynchronous Projection Needed?

Separating the read store can make sense when:

- Heavy read load interferes with command workloads.
- Queries require denormalized views or search indexes hard to serve efficiently from the write schema.
- The read side needs independent scaling, deployment, or storage engines.
- Multiple data sources must be merged into a single projection.

When the read model updates asynchronously, consistency shifts to eventual consistency. For example, the command returns `CREATED` after the write transaction succeeds, yet the dashboard may not reflect the updated count until the projection worker processes the event.

To avoid losing events between commit and publish, you can use **Transactional Outbox**:

1. In the same transaction, write the enrollment and an outbox record.
2. A worker reads the outbox and publishes the event.
3. The projection consumer updates the read store idempotently by event ID/version.
4. Mark the event as processed; retry if the consumer fails.

Outbox is a reliable event delivery mechanism. It does not mean the system is using event sourcing.

If users need read-your-writes, you can return a command receipt/version and have the query wait until the projection reaches that version, or read from the write database for a short window. Never promise immediate query freshness when the architecture uses asynchronous projections.

## 8. Event Sourcing Is an Independent Decision

In CRUD + CQRS:

- The database stores the current state of enrollments/courses.
- Commands update rows inside transactions.
- Queries read projections from those tables.

In event sourcing:

- The source of truth is an immutable sequence of events, such as `LearnerEnrolled`, `EnrollmentCancelled`.
- Current state is reconstructed by replaying events.
- Read models are typically projections built from the event stream.

Event sourcing introduces requirements for event schema evolution, replay, idempotency, ordering, snapshots, and handling historical data. Choose it only when change history is core data, audit/replay is required, or there is a clear business reason. You do not need event sourcing just to separate commands and queries.

## 9. Testing Both Flows Independently

Use case tests can use a fake writer to test commands and a fake reader to test projections. There is no need to mock internal call order.

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CqrsUseCaseTest {
    @Test
    void commandWritesEnrollmentAndReturnsWriteOutcome() {
        var saved = new AtomicReference<Enrollment>();
        EnrollmentWriter writer = enrollment -> {
            saved.set(enrollment);
            return EnrollmentWriteResult.CREATED;
        };

        var useCase = new EnrollLearner(
            writer,
            () -> "enrollment-42",
            Clock.fixed(
                Instant.parse("2026-05-01T10:00:00Z"),
                ZoneOffset.UTC
            )
        );

        var result = useCase.execute(
            new EnrollLearnerCommand("learner-7", "course-9")
        );

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals("enrollment-42", saved.get().id());
        assertEquals("learner-7", saved.get().learnerId());
        assertEquals("course-9", saved.get().courseId());
        assertEquals(
            Instant.parse("2026-05-01T10:00:00Z"),
            saved.get().registeredAt()
        );
    }

    @Test
    void queryReturnsReadProjectionWithoutChangingState() {
        var expected = new CourseEnrollmentSummary(
            "course-9", "Clean Architecture", 30, 18
        );
        CourseEnrollmentReader reader =
            courseId -> Optional.of(expected);

        var query = new GetCourseEnrollmentSummary(reader);

        var result = query.execute("course-9");

        assertEquals(Optional.of(expected), result);
        assertEquals(12, result.orElseThrow().availableSeats());
    }

    @Test
    void queryReturnsEmptyWhenCourseDoesNotExist() {
        CourseEnrollmentReader reader = courseId -> Optional.empty();

        var query = new GetCourseEnrollmentSummary(reader);

        assertTrue(query.execute("missing-course").isEmpty());
    }
}
```

These tests verify outcomes and data at the boundary. They do not prove that SQL, transaction locks, or unique constraints work properly. Add integration tests against a real database to verify:

- Two concurrent commands competing for the last seat cannot both succeed.
- Duplicate enrollments are blocked by the constraint and return the proper result.
- After the command commits, queries on the same database read the updated state.
- If using an outbox/separate read store, events are published safely and projections do not apply duplicates.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming CQRS requires two databases | Premature operational and consistency complexity | Start with two use cases/ports and one database |
| Sharing one DTO for commands and queries | Contracts get coupled to a single data shape | Commands capture intent; queries return projections |
| Queries having side effects | Retrying/caching queries mutates state | Keep queries read-only |
| Commands relying on stale read projections | Wrong decisions about capacity/permissions | Check invariants inside the write transaction |
| Splitting the read database too early | Replication lag, outbox, monitoring, and recovery complexity | Split only when load/scale requirements are clear |
| Confusing outbox with event sourcing | Unnecessary event store design | Outbox only guarantees event delivery; the database can remain the source of truth |
| Promising read-your-writes with async projections | UI shows stale state after commands | Return a version/receipt or temporarily read from the write side |
| Tests asserting only mock interactions | Fails to catch wrong state or broken SQL | Assert outcomes; add integration tests for adapters |

## 11. Selection Workflow

1. Identify commands that change state and invariants that must be protected.
2. Identify what data/shapes queries need; create read projections if helpful.
3. Place separate command/query handlers and output ports in application.
4. Implement both adapters on the same database first if it meets load and consistency needs.
5. Verify transactions, concurrency, unique constraints, and read-your-writes.
6. Add an outbox/separate read store only when asynchronous projections or read scaling are needed.
7. Choose event sourcing only when event history is a business-valued source of truth.

**Conclusion:** CQRS is a way to separate write and read responsibilities, not a technology bundle of two databases and event sourcing. Start with command/query use cases and separate ports in application; share the database and transactions when that meets requirements. When scaling or asynchronous projection needs become clear, add a read store and an outbox with controlled consistency. Event sourcing remains an independent architectural decision.
