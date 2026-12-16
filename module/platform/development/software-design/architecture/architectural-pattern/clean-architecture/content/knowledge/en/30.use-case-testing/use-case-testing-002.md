# Replacing Output Ports with Fakes, Stubs, or Mocks by Verification Goal

## 1. Why Do Use Cases Need Test Doubles?

In Clean Architecture, a use case calls output ports owned by the application to read/write data or ask an external system to perform an action. When unit testing a use case, there is no need to start a database, send real emails, or call real APIs. We can replace a port's implementation with a **test double** to control inputs and observe outputs.

Fakes, stubs, and mocks are all test doubles, but they serve different verification goals:

- **Stub:** Returns predetermined answers to steer the test scenario.
- **Fake:** A simplified working implementation, usually keeping state in memory.
- **Mock:** Records interactions so the test can verify a meaningful call or side effect.

Choose the double according to what you need to prove. If you need to inspect state after the use case runs, a fake is usually clearer. If you need to fix a dependency's response, a stub fits. If you need to verify that a message or command was dispatched, a mock can help.

Do not mock every port in the exact same pattern. The goal is to test use-case behavior across boundaries, not to test every line of implementation.

## 2. Distinguishing Types of Test Doubles

| Type | Behavior | When to use | Example |
| --- | --- | --- | --- |
| Dummy | Passed in but never used | A method requires a parameter, but the test path does not use it | No-op audit context |
| Stub | Returns fixed results on invocation | Need to control data or errors returned by a dependency | Course reader always returns an open course |
| Fake | Working but simplified implementation | Need to verify state changes across multiple operations | Repository storing enrollments in a `Map` |
| Mock | Records calls and allows verifying expectations | The interaction itself is part of the outcome to guarantee | Verifying an event publisher receives an event |

### 2.1. A Stub Is Not a Fake

A stub usually only provides canned answers prepared for a single test. It does not need to simulate storage or rules of the real system. A fake has behavior realistic enough to support a test flow—for example, `save` followed by `find` returning the same record.

### 2.2. A Mock Is More Than a Dummy Object

A mock is typically configured with expectations and used to verify interactions. A mock can return data just like a stub, but its defining characteristic is that the test cares about the invocation itself: whether it was called, with which arguments, how many times, and whether unexpected interactions occurred.

The examples below use Java 17, JUnit 5, and Mockito. Mockito is a mocking library for Java; fakes and stubs can also be written as plain classes or lambdas without a mocking library.

## 3. Use Case Example: Course Enrollment

We will test a use case that enrolls a learner into a course. The flow rules are:

1. The course must exist and be open for enrollment.
2. The learner must not already be enrolled in that course.
3. When valid, save the enrollment.
4. After saving, request publishing an `EnrollmentCreated` event.

The use case does not know whether the repository is implemented with JPA or JDBC, or whether the event goes into an outbox or a message broker. It only knows the output ports.

### 3.1. Pure Domain Types

```java
// domain/enrollment/LearnerId.java
package vn.edu.learning.domain.enrollment;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
    }
}
```

```java
// domain/enrollment/CourseId.java
package vn.edu.learning.domain.enrollment;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
    }
}
```

```java
// domain/enrollment/EnrollmentId.java
package vn.edu.learning.domain.enrollment;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/enrollment/CourseOffering.java
package vn.edu.learning.domain.enrollment;

import java.util.Objects;

public record CourseOffering(CourseId id, boolean enrollmentOpen) {
    public CourseOffering {
        Objects.requireNonNull(id);
    }
}
```

```java
// domain/enrollment/Enrollment.java
package vn.edu.learning.domain.enrollment;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
        EnrollmentId id,
        LearnerId learnerId,
        CourseId courseId,
        Instant enrolledAt) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(enrolledAt);
    }
}
```

```java
// domain/enrollment/EnrollmentCreated.java
package vn.edu.learning.domain.enrollment;

import java.time.Instant;
import java.util.Objects;

public record EnrollmentCreated(
        EnrollmentId enrollmentId,
        LearnerId learnerId,
        CourseId courseId,
        Instant occurredAt) {
    public EnrollmentCreated {
        Objects.requireNonNull(enrollmentId);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(occurredAt);
    }
}
```

Each type is placed in its own file following Java conventions. Domain types do not import JUnit, Mockito, Spring, or persistence libraries.

### 3.2. Application Command, Output Ports, and Use Case Error

```java
// application/enrollment/EnrollLearnerCommand.java
package vn.edu.learning.application.enrollment;

import java.util.Objects;
import vn.edu.learning.domain.enrollment.CourseId;
import vn.edu.learning.domain.enrollment.LearnerId;

public record EnrollLearnerCommand(LearnerId learnerId, CourseId courseId) {
    public EnrollLearnerCommand {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
    }
}
```

```java
// application/enrollment/CourseOfferingReader.java
package vn.edu.learning.application.enrollment;

import java.util.Optional;
import vn.edu.learning.domain.enrollment.CourseId;
import vn.edu.learning.domain.enrollment.CourseOffering;

public interface CourseOfferingReader {
    Optional<CourseOffering> find(CourseId courseId);
}
```

```java
// application/enrollment/EnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.Optional;
import vn.edu.learning.domain.enrollment.*;

public interface EnrollmentRepository {
    Optional<Enrollment> find(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}
```

```java
// application/enrollment/EnrollmentEventPublisher.java
package vn.edu.learning.application.enrollment;

import vn.edu.learning.domain.enrollment.EnrollmentCreated;

public interface EnrollmentEventPublisher {
    void publish(EnrollmentCreated event);
}
```

```java
// application/enrollment/EnrollmentRejected.java
package vn.edu.learning.application.enrollment;

public final class EnrollmentRejected extends RuntimeException {
    public enum Reason {
        COURSE_NOT_FOUND,
        ENROLLMENT_CLOSED,
        ALREADY_ENROLLED
    }

    private final Reason reason;

    public EnrollmentRejected(Reason reason) {
        super(reason.name());
        this.reason = reason;
    }

    public Reason reason() {
        return reason;
    }
}
```

```java
// application/enrollment/EnrollLearner.java
package vn.edu.learning.application.enrollment;

import vn.edu.learning.domain.enrollment.EnrollmentId;

public interface EnrollLearner {
    EnrollmentId execute(EnrollLearnerCommand command);
}
```

The interfaces are input/output boundaries owned by the application. They do not extend Spring Data or message broker interfaces.

### 3.3. Interactor

```java
// application/enrollment/EnrollLearnerService.java
package vn.edu.learning.application.enrollment;

import java.time.Clock;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;
import vn.edu.learning.domain.enrollment.*;

public final class EnrollLearnerService implements EnrollLearner {
    private final CourseOfferingReader courses;
    private final EnrollmentRepository enrollments;
    private final EnrollmentEventPublisher events;
    private final Clock clock;
    private final Supplier<UUID> ids;

    public EnrollLearnerService(
            CourseOfferingReader courses,
            EnrollmentRepository enrollments,
            EnrollmentEventPublisher events,
            Clock clock,
            Supplier<UUID> ids) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
    }

    @Override
    public EnrollmentId execute(EnrollLearnerCommand command) {
        Objects.requireNonNull(command);

        CourseOffering course = courses.find(command.courseId())
                .orElseThrow(() -> new EnrollmentRejected(
                        EnrollmentRejected.Reason.COURSE_NOT_FOUND));

        if (!course.enrollmentOpen()) {
            throw new EnrollmentRejected(
                    EnrollmentRejected.Reason.ENROLLMENT_CLOSED);
        }

        if (enrollments.find(command.learnerId(), command.courseId()).isPresent()) {
            throw new EnrollmentRejected(
                    EnrollmentRejected.Reason.ALREADY_ENROLLED);
        }

        Enrollment enrollment = new Enrollment(
                new EnrollmentId(ids.get()),
                command.learnerId(),
                command.courseId(),
                clock.instant());

        enrollments.save(enrollment);
        events.publish(new EnrollmentCreated(
                enrollment.id(),
                enrollment.learnerId(),
                enrollment.courseId(),
                enrollment.enrolledAt()));
        return enrollment.id();
    }
}
```

`Clock` and the ID supplier are passed in to make time and IDs deterministic in tests. These are small use-case dependencies, not framework services. In the production composition root, `Clock.systemUTC()` and `UUID::randomUUID` can be provided.

## 4. Using a Stub to Control Output Port Answers

`CourseOfferingReader` only needs to answer whether the course exists and is open for enrollment. In a test, a lambda can act as a stub:

```java
CourseId courseId = new CourseId("clean-architecture");
CourseOfferingReader openCourseStub =
        requestedId -> Optional.of(new CourseOffering(requestedId, true));
```

The stub always returns an open course so the test focuses on the rest of the use case. For other branches, create a stub returning `Optional.empty()` or a `CourseOffering` with `enrollmentOpen = false`.

A stub is useful when you need to control dependency responses. It does not prove that real database queries are correct; that belongs to adapter integration tests.

## 5. Using a Fake for a Stateful Repository

Repositories are where fakes often yield the most readable tests: storing enrollments in a `Map`, finding by learner/course, and letting the test inspect state after the use case runs.

```java
// test/application/enrollment/InMemoryEnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import vn.edu.learning.domain.enrollment.*;

final class InMemoryEnrollmentRepository implements EnrollmentRepository {
    private record Key(LearnerId learnerId, CourseId courseId) {}

    private final Map<Key, Enrollment> data = new HashMap<>();

    @Override
    public Optional<Enrollment> find(LearnerId learnerId, CourseId courseId) {
        return Optional.ofNullable(data.get(new Key(learnerId, courseId)));
    }

    @Override
    public void save(Enrollment enrollment) {
        Key key = new Key(enrollment.learnerId(), enrollment.courseId());
        if (data.putIfAbsent(key, enrollment) != null) {
            throw new IllegalStateException("Duplicate enrollment");
        }
    }

    int size() {
        return data.size();
    }
}
```

The fake has real behavior to the extent needed for testing: `save` mutates state, `find` reads state back, and duplicate learner/course keys cannot be overwritten. It does not simulate database transactions, isolation, indexes, SQL constraints, or concurrency. Never use this fake as a production implementation.

## 6. Using a Mock to Verify Meaningful Interactions

`EnrollmentEventPublisher` represents a request to publish an event. A test can use a Mockito mock to verify that the use case publishes the right event after saving the enrollment.

Do not verify every getter call or every internal method. Only verify an interaction if it is part of the behavior that must be guaranteed: emitting an event, calling a payment provider, writing a mandatory audit record, or dispatching a command to an external system.

Example of a success test combining all three test double types:

```java
// test/application/enrollment/EnrollLearnerServiceTest.java
package vn.edu.learning.application.enrollment;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import vn.edu.learning.domain.enrollment.*;

class EnrollLearnerServiceTest {
    private static final Instant NOW =
            Instant.parse("2026-11-20T10:00:00Z");
    private static final UUID ENROLLMENT_UUID =
            UUID.fromString("00000000-0000-0000-0000-000000000123");

    @Test
    void savesEnrollmentAndPublishesEvent() {
        var learnerId = new LearnerId("learner-7");
        var courseId = new CourseId("clean-architecture");

        CourseOfferingReader courseStub =
                id -> Optional.of(new CourseOffering(id, true));
        var repositoryFake = new InMemoryEnrollmentRepository();
        var eventMock = mock(EnrollmentEventPublisher.class);
        var service = new EnrollLearnerService(
                courseStub,
                repositoryFake,
                eventMock,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> ENROLLMENT_UUID);

        EnrollmentId result = service.execute(
                new EnrollLearnerCommand(learnerId, courseId));

        assertEquals(new EnrollmentId(ENROLLMENT_UUID), result);
        Enrollment saved = repositoryFake.find(learnerId, courseId)
                .orElseThrow();
        assertEquals(result, saved.id());
        assertEquals(NOW, saved.enrolledAt());

        ArgumentCaptor<EnrollmentCreated> eventCaptor =
                ArgumentCaptor.forClass(EnrollmentCreated.class);
        verify(eventMock).publish(eventCaptor.capture());
        assertEquals(result, eventCaptor.getValue().enrollmentId());
        assertEquals(learnerId, eventCaptor.getValue().learnerId());
    }
}
```

In this test:

- `CourseOfferingReader` is a **stub**: controls the open-course answer.
- `InMemoryEnrollmentRepository` is a **fake**: holds state so assertions can verify the saved enrollment.
- `EnrollmentEventPublisher` is a **mock**: verifies the event is published with the right enrollment ID.

Combining doubles by role allows the test to verify both result/state and a meaningful interaction.

## 7. Testing Rejection Branches and Verifying No Side Effects

Important tests do not only verify success. When a learner is already enrolled, the use case must reject and must not publish another event.

```java
@Test
void rejectsDuplicateEnrollmentWithoutPublishingAnotherEvent() {
    var learnerId = new LearnerId("learner-7");
    var courseId = new CourseId("clean-architecture");
    var repositoryFake = new InMemoryEnrollmentRepository();
    repositoryFake.save(new Enrollment(
            new EnrollmentId(UUID.fromString(
                    "00000000-0000-0000-0000-000000000111")),
            learnerId,
            courseId,
            NOW));

    CourseOfferingReader courseStub =
            id -> Optional.of(new CourseOffering(id, true));
    var eventMock = mock(EnrollmentEventPublisher.class);
    var service = new EnrollLearnerService(
            courseStub,
            repositoryFake,
            eventMock,
            Clock.fixed(NOW, ZoneOffset.UTC),
            () -> ENROLLMENT_UUID);

    EnrollmentRejected error = assertThrows(
            EnrollmentRejected.class,
            () -> service.execute(new EnrollLearnerCommand(learnerId, courseId)));

    assertEquals(EnrollmentRejected.Reason.ALREADY_ENROLLED, error.reason());
    assertEquals(1, repositoryFake.size());
    verifyNoInteractions(eventMock);
}
```

The fake shows that state still contains only one enrollment; the mock verifies that the event publisher was never called. These are assertions on observable behavior, not checks on the call order of private methods.

The duplicate test snippet above is a second method in the same test class; it uses the imports and fixture constants declared in the previous example. Another branch can use a stub returning a closed course and verify that the use case rejects before querying or saving the enrollment. If the "do not call repository" condition is an important contract, a mock can be used for the repository in that specific test; there is no need to turn every test into an interaction test.

## 8. Choosing a Double by Verification Goal

| Question the test needs to answer | Double to consider | Typical assertion |
| --- | --- | --- |
| If the port returns data X, how does the use case handle it? | Stub | Use case result or error |
| After the operation, how does in-memory state change? | Fake | `find`/`size`/state after `execute` |
| Does the use case emit the required event/command? | Mock | `verify` event and payload |
| Is a dependency unused on this branch? | Dummy or non-interacting mock | No interaction if required |
| Does the repository adapter query the database properly? | Real database / Testcontainers or integration environment | Query results, transactions, constraints |

### 8.1. Avoiding Over-Mocking

If a test creates mocks for every port, stubs every getter, and verifies every call, the test can pass when the implementation follows the expected sequence of calls yet produces the wrong business result. It also becomes brittle during internal refactorings that preserve external behavior.

Prioritize:

1. Assert the output/result of the use case.
2. Use a fake to verify state when state is what needs verification.
3. Use a stub to set up controlled input conditions.
4. Use a mock for side effects or communication where dispatching a command is part of the contract.

There is no need to verify that a getter was called once. Only verify interactions that matter to users, external systems, or the use case boundary.

## 9. Limitations of Fakes and Mocks

A fake repository does not prove that SQL is valid, unique constraints work, transactions roll back, or isolation prevents race conditions. A mock event publisher does not prove that the broker received the message or that the message is delivered exactly once.

Checking `find` then `save` inside the use case also has a race condition: two concurrent requests can both observe no existing enrollment. The database needs a unique constraint on the learner/course pair (or an equivalent concurrency mechanism), and the adapter must translate conflicts into the appropriate outcome. A fake helps test sequential flow; it does not prove uniqueness under concurrent load.

Therefore, additional test layers are needed:

- **Adapter integration tests:** Run the real repository against a compatible database to verify queries, mapping, constraints, and transactions.
- **Contract tests:** Verify that the adapter implements the output port's semantics accurately.
- **Messaging integration tests:** Verify the outbox/producer and consumer under actual delivery mechanisms.
- **Concurrency tests:** Verify that two concurrent enrollment requests do not create duplicate enrollments.

In production, if saving the enrollment and publishing the event must be atomic, do not rely on two separate calls to guarantee it. A transactional outbox can write both the enrollment and event record in the same transaction; a background publisher relays the event to the broker after commit. Use-case unit tests can verify the publish request, but they do not replace integration tests for atomicity.

## 10. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Mocking all output ports | Tests depend on call chains and become hard to read | Use stubs/fakes for data and state |
| Using stubs to simulate a complex repository | Fails to simulate state across operations | Use a small fake or database integration test |
| Fakes simulating an entire database/ORM | Large fake that diverges from real semantics | Implement only the behavior needed by the use case |
| Verifying every method call | Small refactors break tests | Verify important side effects/contracts |
| Mocking entities/value objects | Bypasses domain invariants | Instantiate real objects |
| Using mocks to prove SQL correctness | No database executes the SQL | Integration tests against a real DB |
| Treating a mock publish as a delivered message | Confuses sending intent with delivery | Test outbox/broker separately |
| Fakes lacking relevant constraints | Tests accept states that the real adapter rejects | Model essential invariants in fakes and add contract tests |
| Using random data or current time | Tests are hard to reproduce | Fixed fixtures and `Clock` |

## 11. Workflow for Writing Use Case Tests

1. Identify the user behavior and the outcome to verify.
2. List the output ports the use case invokes.
3. For each port, decide whether you need fixed answers, stateful behavior, or interaction verification.
4. Use a stub for fixed answers; a fake for simple state; a mock for critical side effects/interactions.
5. Fix time, IDs, and inputs so tests are deterministic.
6. Write tests for the happy path, rejection branches, and conditions where no side effects may occur.
7. Avoid verifying implementation details outside the contract.
8. Add adapter, contract, and integration tests for database, transactions, and broker behavior.

## 12. Conclusion

Fakes, stubs, and mocks are distinct tools for testing use cases across output ports. **Stubs** control dependency answers; **fakes** provide simple stateful implementations; **mocks** verify meaningful interactions. A good test can combine all three, as long as each double serves a clear verification goal.

In Clean Architecture, the application owns the ports and tests supply alternate implementations without starting a framework. Verify business results and state first, and mock only the side effects or communications that must be asserted. Fakes and mocks do not replace integration tests for SQL, transactions, message delivery, or concurrency.

**Self-assessment question:** Do I need to control an answer, observe state, or verify an interaction? Choosing the right double for each goal keeps tests focused on use-case behavior and less coupled to internal implementation details.
