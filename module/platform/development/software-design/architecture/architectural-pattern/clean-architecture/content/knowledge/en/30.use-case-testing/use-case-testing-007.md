# Avoiding Over-Mocking and Coupling Tests to Meaningless Call Order

## 1. Testing Behavior, Not Replaying Internal Scripts

A course enrollment use case might look up a course, check existing enrollments, create an enrollment, and save it. Tests should answer business questions: **for a valid course, an enrollment is created; when the course is full, no new enrollment is saved**.

Tests become brittle when every dependency is mocked and every call is verified in its exact current sequence. When refactoring how data is read while keeping outcomes and side effects identical, tests break even though behavior did not change.

In Clean Architecture, test use cases through input boundaries and output ports. Prefer real domain objects, small fake repositories, and fixed data. Use mocks when the interaction with an external system is itself what needs verification—such as dispatching the right payment command or publishing the right event.

This lesson belongs to the **Use Case Testing** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policy from UI, databases, and frameworks via the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, the composition root, and dependency tests.

After this lesson, you can distinguish stubs, fakes, and mocks; write use-case tests using real dependencies or fakes; verify outcomes and post-operation state; and check call order only when ordering is part of the business contract.

## 2. Choosing Test Doubles by What Needs Proving

| Type | How it works | When to use |
| --- | --- | --- |
| Stub | Returns predetermined data | Need to supply a query result to reach a branch |
| Fake | Simple working implementation, e.g., in-memory repository | Need to verify state that was saved or read back |
| Mock | Records/programs interaction behavior | The call to an external boundary is itself what must be verified |
| Real dependency | Uses the real implementation | Pure domain objects or policies that run fast and deterministically |

Do not mock everything just because a dependency has an interface. An `Enrollment`, `Money`, `RegistrationPolicy`, or `Clock.fixed(...)` should usually be a real object. Mocking domain entities causes tests to verify how the test double responds rather than domain rules.

**Priority:** real objects for pure logic; fakes for stateful ports; stubs for input data; mocks for external side effects that are hard or inappropriate to run for real.

## 3. Example: Course Enrollment Use Case

Business outcomes of the use case:

- Course not found.
- Registration closed.
- Learner already registered.
- Course full.
- Enrollment created successfully.

Minimal domain types:

```java
// domain/CourseId.java
package com.acme.learning.enrollment.domain;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_ID");
        }
    }
}
```

```java
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_LEARNER_ID");
        }
    }
}
```

```java
// domain/EnrollmentId.java
package com.acme.learning.enrollment.domain;

public record EnrollmentId(String value) {
    public EnrollmentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_ENROLLMENT_ID");
        }
    }
}
```

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
    EnrollmentId id,
    LearnerId learnerId,
    CourseId courseId,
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

The Application layer defines output ports and contracts:

```java
// application/port/out/CourseSnapshot.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.CourseId;

public record CourseSnapshot(
    CourseId id,
    boolean registrationOpen,
    int activeCount,
    int capacity
) {
    public CourseSnapshot {
        if (activeCount < 0 || capacity < 0 || activeCount > capacity) {
            throw new IllegalArgumentException("INVALID_CAPACITY_FACTS");
        }
    }
}
```

```java
// application/port/out/CourseCatalogReader.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.CourseId;
import java.util.Optional;

public interface CourseCatalogReader {
    Optional<CourseSnapshot> find(CourseId courseId);
}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.*;

public interface EnrollmentRepository {
    boolean existsActive(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}
```

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.EnrollmentId;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    EnrollmentId nextId();
}
```

```java
// application/RegisterCommand.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;

public record RegisterCommand(LearnerId learnerId, CourseId courseId) {}
```

```java
// application/RegisterResult.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.EnrollmentId;

public sealed interface RegisterResult {
    record Created(EnrollmentId enrollmentId) implements RegisterResult {}
    record CourseNotFound() implements RegisterResult {}
    record RegistrationClosed() implements RegisterResult {}
    record AlreadyRegistered() implements RegisterResult {}
    record CourseFull() implements RegisterResult {}
}
```

Each public top-level type is placed in its own file. Snippets are split by filename so they can be assembled into their corresponding packages.

The use case orchestrates ports and returns business results:

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.util.Objects;

public final class RegisterEnrollment {
    private final CourseCatalogReader courses;
    private final EnrollmentRepository enrollments;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public RegisterEnrollment(
            CourseCatalogReader courses,
            EnrollmentRepository enrollments,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public RegisterResult execute(RegisterCommand command) {
        var course = courses.find(command.courseId());
        if (course.isEmpty()) return new RegisterResult.CourseNotFound();

        var snapshot = course.get();
        if (!snapshot.registrationOpen()) {
            return new RegisterResult.RegistrationClosed();
        }
        if (enrollments.existsActive(command.learnerId(), command.courseId())) {
            return new RegisterResult.AlreadyRegistered();
        }
        if (snapshot.activeCount() >= snapshot.capacity()) {
            return new RegisterResult.CourseFull();
        }

        var enrollment = new Enrollment(
            ids.nextId(),
            command.learnerId(),
            command.courseId(),
            clock.instant()
        );
        enrollments.save(enrollment);
        return new RegisterResult.Created(enrollment.id());
    }
}
```

The use case knows nothing about fakes, mocks, JDBC, or Spring. It only uses application-owned contracts. `Clock` and the ID generator are injected so tests yield deterministic results.

## 4. Using Fakes to Verify State

The fake repository holds state in memory and fulfills the contract needed by the use case:

```java
// test/FakeEnrollmentRepository.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.*;
import java.util.*;

final class FakeEnrollmentRepository implements EnrollmentRepository {
    private record Key(LearnerId learnerId, CourseId courseId) {}

    private final Map<Key, Enrollment> active = new HashMap<>();

    @Override
    public boolean existsActive(LearnerId learnerId, CourseId courseId) {
        return active.containsKey(new Key(learnerId, courseId));
    }

    @Override
    public void save(Enrollment enrollment) {
        active.put(
            new Key(enrollment.learnerId(), enrollment.courseId()),
            enrollment
        );
    }

    List<Enrollment> savedEnrollments() {
        return List.copyOf(active.values());
    }
}
```

The fake catalog is a simple map:

```java
// test/FakeCourseCatalog.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.CourseId;
import java.util.*;

final class FakeCourseCatalog implements CourseCatalogReader {
    private final Map<CourseId, CourseSnapshot> courses = new HashMap<>();

    void put(CourseSnapshot course) {
        courses.put(course.id(), course);
    }

    @Override
    public Optional<CourseSnapshot> find(CourseId id) {
        return Optional.ofNullable(courses.get(id));
    }
}
```

These fakes do not simulate SQL, transactions, or an ORM. They are fast, readable, and allow tests to inspect saved data rather than checking how many times `save()` was invoked.

## 5. Testing by Results and Post-Operation State

A fixture fixing shared dependencies:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegisterEnrollmentTest {
    private static final CourseId COURSE = new CourseId("course-1");
    private static final LearnerId LEARNER = new LearnerId("learner-1");
    private static final EnrollmentId ENROLLMENT =
        new EnrollmentId("enrollment-1");
    private static final Instant NOW =
        Instant.parse("2026-04-15T08:00:00Z");

    private final FakeCourseCatalog catalog = new FakeCourseCatalog();
    private final FakeEnrollmentRepository repository =
        new FakeEnrollmentRepository();

    private final RegisterEnrollment useCase = new RegisterEnrollment(
        catalog,
        repository,
        () -> ENROLLMENT,
        Clock.fixed(NOW, ZoneOffset.UTC)
    );

    private RegisterCommand command() {
        return new RegisterCommand(LEARNER, COURSE);
    }

    private void openCourse(int enrolled, int capacity) {
        catalog.put(new CourseSnapshot(COURSE, true, enrolled, capacity));
    }

    @Test
    void createsEnrollmentForOpenCourse() {
        openCourse(3, 10);

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.Created(ENROLLMENT), result);
        assertEquals(
            List.of(new Enrollment(ENROLLMENT, LEARNER, COURSE, NOW)),
            repository.savedEnrollments()
        );
    }

    @Test
    void returnsCourseFullWithoutPersistingEnrollment() {
        openCourse(10, 10);

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.CourseFull(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void returnsNotFoundWithoutPersistingEnrollment() {
        var result = useCase.execute(command());

        assertEquals(new RegisterResult.CourseNotFound(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void returnsRegistrationClosedWithoutPersistingEnrollment() {
        catalog.put(new CourseSnapshot(COURSE, false, 3, 10));

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.RegistrationClosed(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void rejectsDuplicateEnrollmentWithoutCreatingAnother() {
        openCourse(3, 10);
        repository.save(new Enrollment(
            new EnrollmentId("existing-1"),
            LEARNER,
            COURSE,
            NOW.minusSeconds(60)
        ));

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.AlreadyRegistered(), result);
        assertEquals(1, repository.savedEnrollments().size());
    }
}
```

Assertions focus on three things:

- The use case returns the expected business result.
- Post-operation state is accurate.
- Rejecting an operation creates no new data.

There is no need to verify that `catalog` was called before `repository`, or that `save()` had to be the very last call, unless that order has an explicitly defined business meaning.

## 6. Why Verifying Call Order Usually Makes Tests Brittle

An overly implementation-coupled test might look like the following. Suppose `catalog` and `repository` are Mockito mocks:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.*;

InOrder order = inOrder(catalog, repository);
order.verify(catalog).find(COURSE);
order.verify(repository).existsActive(LEARNER, COURSE);
order.verify(repository).save(any(Enrollment.class));
verifyNoMoreInteractions(catalog, repository);
```

This test fails if the code is optimized to fetch duplicate data alongside the catalog query, even though the return value and persisted data remain identical. `verifyNoMoreInteractions` also causes additional telemetry, cache, or read-model queries to break the test.

Ask: **If the order of calls changes while the business result and side effects stay the same, should the test fail?** If the answer is no, do not lock that order into the test.

Ordering is only worth verifying when it is part of the contract—for example:

- Webhook signature verification must happen before trusting the payload.
- Recording an idempotency key must happen before sending a payment command to the provider.
- Transaction commit must happen before acknowledging a message.
- Authorization checks must happen before returning sensitive data.

Even when order matters, prefer testing observable behavior (such as not calling the provider when the signature is invalid, or not ACKing when the transaction rolls back). Use `InOrder` only when that contract cannot be expressed through outcomes or state.

## 7. When Are Mocks Actually Useful?

Mocks fit when a call to a boundary is a side effect requiring verification and no practical fake exists. For example, a use case needs to send the exact idempotency key to a payment gateway. The test checks only the outgoing command, not the call order of internal methods:

```java
verify(paymentGateway).capture(argThat(command ->
    command.idempotencyKey().equals("register-course-1-learner-1")
        && command.amount().equals(expectedAmount)
));
```

This is a Mockito fragment inside a test where `paymentGateway` is mocked and `expectedAmount` has already been set up. If a fake gateway recording commands can be used instead, fakes generally keep tests less coupled to Mockito. Avoid mocking `Money`, `Enrollment`, `CourseSnapshot`, `Clock.fixed()`, or pure value objects.

Do not use mocks to verify details that are the database's responsibility. A fake repository does not prove unique constraints or transaction isolation; those require integration tests against a real database.

## 8. Layering Tests by the Boundary Being Protected

| Test type | Dependencies | What to prove |
| --- | --- | --- |
| Domain unit test | Real objects, no I/O | Invariants, policies, and state transitions |
| Use-case unit test | Fakes/stubs for output ports | Results and state/commands at boundaries |
| Adapter integration test | Test database/provider instance | SQL mapping, constraints, transactions, and protocols |
| Architecture test | Bytecode/package graph | Dependency Rule, no framework imports in core |
| End-to-end test | Integrated system | A few critical flows across boundaries |

Do not use end-to-end tests to replace all unit tests. Nor use fake repositories to claim database constraints are valid.

In the enrollment example, unit tests verify that `CourseFull` creates no enrollment. Integration tests verify that two concurrent requests do not exceed capacity and that unique constraints prevent duplicate enrollments.

## 9. Signs a Test Suite Is Over-Mocking

- Every class under test requires many mocks even when its logic is pure calculation or decision-making.
- Tests assert invocation counts of getters, mappers, or internal helpers.
- Tests use `InOrder` for queries without ordering semantics.
- `verifyNoMoreInteractions` appears in nearly every test.
- Simply renaming a method or extracting a helper breaks numerous tests.
- Test setup is longer than the behavior being tested.
- Tests pass even when final state is wrong because only mock invocations were verified.

The remedy is using real objects, small fixture builders, stateful fakes, and assertions on public outcomes. If a fake becomes too complex to maintain, consider testing the real adapter against a lightweight database or mocking only the essential boundaries.

## 10. Workflow for Writing Use Case Tests

1. Write one sentence describing the outcome to prove.
2. Create real domain objects and fixed input data.
3. Use fakes for stateful repositories/catalogs; use stubs for simple query responses.
4. Inject `Clock.fixed()` and a deterministic ID generator if the use case needs time or IDs.
5. Invoke the input method the same way a production caller does.
6. Assert the result, persisted state, or command sent across the boundary.
7. Assert interactions or order only when required by a business contract or mandatory side effect.
8. Add integration tests for database, broker, and provider semantics that fakes cannot prove.

## 11. Practice Exercises

1. **Reduce mocks:** Rewrite a use-case test that uses three repository mocks using a single in-memory fake. Assert the result and final state.
2. **Remove unnecessary ordering:** Remove `InOrder` between the catalog reader and repository. Keep the assertion proving no enrollment is created when the course is full.
3. **Meaningful side effects:** Use a recording fake for the event publisher; verify the event contains the right enrollment ID after successful creation.
4. **Real boundaries:** Write a database integration test verifying the unique constraint when two enrollment requests run concurrently.
5. **Test review:** For each `verify`, explain whether that interaction belongs to the external contract or merely reflects how the current implementation happens to run.

**Conclusion:** A good use-case test proves **meaningful outcomes and side effects**, rather than replaying internal code step by step. Use real objects and fake repositories to verify state; reserve mocks for boundaries where the call itself needs verification. Lock call order only when that order protects a business contract. This keeps tests valuable during refactoring while continuing to verify the proper Clean Architecture boundaries.
