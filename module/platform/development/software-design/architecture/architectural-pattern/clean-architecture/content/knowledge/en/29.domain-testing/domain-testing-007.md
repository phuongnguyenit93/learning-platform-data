# Testing Observable State and Behavior Instead of Implementation Details

A good test describes what a caller or user can observe: the business outcome, the aggregate's state, published events, or contract-defined side effects. Tests should not depend on private variable names, internal collection structures, helper call counts, or the order of calls that have no meaning to the contract.

In Clean Architecture, the Domain is tested through the public behavior of entities, value objects, and domain services. The Application layer is tested through Use Case outcomes and state changes observable across ports. Adapters are tested against their contracts with external systems. This layering lets tests protect business policy while allowing internal implementation structures to change under the Dependency Rule.

This lesson belongs to the **Domain Testing** chapter of module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. The focus is **"Testing Observable State and Behavior Instead of Implementation Details"**.

## 1. Identifying What Counts as Observable Behavior

Observable behavior is any outcome that is meaningful outside the boundary of the unit under test.

| Safe to Assert | Should Not Lock Down |
| --- | --- |
| Successful enrollment increments the learner count | Whether the aggregate uses `HashSet` or `List` |
| Duplicate enrollment is rejected and state stays unchanged | What the private duplicate-check method is named |
| Use Case returns `CourseFull` | Which order the Use Case calls internal helpers |
| Adapter sends the expected amount and idempotency key per port contract | How many internal SDK methods the adapter calls |
| Business event is emitted per contract | Local variable names or intermediate object shapes |

This does not mean interactions are never tested. Interactions are observable behavior whenever they are part of the contract: for example, a Use Case must ask the payment gateway to authorize the exact amount, or a consumer must ACK a message only after successful processing. Avoid asserting calls that merely reflect how the code happens to be structured internally.

## 2. Choosing the Right Test Layer by Boundary

| Layer | Subject Under Test | What to Observe |
| --- | --- | --- |
| Domain | Entity, value object, domain service | Business outcomes, invariants, state |
| Application | Use Case, Process Manager | Use Case result, state transitions, contract commands/events |
| Adapter | Repository, HTTP/message/payment adapter | Data mapping, protocol handling, error translation |
| Integration | Database, broker, framework wiring | Transactions, serialization, delivery, real configuration |

Domain tests should run fast and need no Spring, ORM, broker, or database. If a Domain test has to boot the entire application context, boundaries may be blurred or the test may be verifying too many layers at once.

## 3. Domain Example: Course Aggregate and Enrollment Rules

Suppose a course has a finite seat capacity. Rules to protect:

- Capacity must be greater than 0.
- A learner can enroll only once.
- Enrollment is not allowed when the course is full.
- When an operation is rejected, enrollment state remains unchanged.

Public model:

~~~java
// domain/course/LearnerId.java
package com.acme.learning.domain.course;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("LEARNER_ID_REQUIRED");
        }
    }
}
~~~

~~~java
// domain/course/EnrollmentResult.java
package com.acme.learning.domain.course;

public enum EnrollmentResult {
    ENROLLED,
    ALREADY_ENROLLED,
    COURSE_FULL
}
~~~

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

import java.util.HashSet;
import java.util.Set;

public final class Course {
    private final String id;
    private final int capacity;
    private final Set<LearnerId> learners = new HashSet<>();

    public Course(String id, int capacity) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("COURSE_ID_REQUIRED");
        }
        if (capacity <= 0) {
            throw new IllegalArgumentException("CAPACITY_MUST_BE_POSITIVE");
        }
        this.id = id;
        this.capacity = capacity;
    }

    public EnrollmentResult enroll(LearnerId learnerId) {
        if (learners.contains(learnerId)) {
            return EnrollmentResult.ALREADY_ENROLLED;
        }
        if (learners.size() >= capacity) {
            return EnrollmentResult.COURSE_FULL;
        }

        learners.add(learnerId);
        return EnrollmentResult.ENROLLED;
    }

    public String id() {
        return id;
    }

    public boolean hasLearner(LearnerId learnerId) {
        return learners.contains(learnerId);
    }

    public int enrolledCount() {
        return learners.size();
    }

    public int remainingSeats() {
        return capacity - learners.size();
    }
}
~~~

Callers see only the `enroll` operation and meaningful state queries. Storing learners in a `Set` is an internal detail; it can be swapped for another structure without rewriting tests as long as the contract holds.

## 4. Testing Outcomes and Post-Action State

A success test must prove both the returned outcome and the resulting observable state:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CourseTest {
    @Test
    void enrollingLearnerConsumesOneSeat() {
        var course = new Course("course-1", 2);
        var learner = new LearnerId("learner-1");

        var result = course.enroll(learner);

        assertEquals(EnrollmentResult.ENROLLED, result);
        assertTrue(course.hasLearner(learner));
        assertEquals(1, course.enrolledCount());
        assertEquals(1, course.remainingSeats());
    }
}
~~~

Duplicate enrollment rejection test:

~~~java
@Test
void duplicateEnrollmentIsRejectedWithoutChangingState() {
    var course = new Course("course-1", 2);
    var learner = new LearnerId("learner-1");

    assertEquals(EnrollmentResult.ENROLLED, course.enroll(learner));
    int countBeforeRetry = course.enrolledCount();

    var retryResult = course.enroll(learner);

    assertEquals(EnrollmentResult.ALREADY_ENROLLED, retryResult);
    assertEquals(countBeforeRetry, course.enrolledCount());
    assertEquals(1, course.remainingSeats());
}
~~~

Full capacity test:

~~~java
@Test
void fullCourseRejectsAnotherLearnerWithoutMutation() {
    var course = new Course("course-1", 1);
    var first = new LearnerId("learner-1");
    var second = new LearnerId("learner-2");

    assertEquals(EnrollmentResult.ENROLLED, course.enroll(first));
    int countBeforeAttempt = course.enrolledCount();

    var result = course.enroll(second);

    assertEquals(EnrollmentResult.COURSE_FULL, result);
    assertEquals(countBeforeAttempt, course.enrolledCount());
    assertTrue(course.hasLearner(first));
    assertFalse(course.hasLearner(second));
    assertEquals(0, course.remainingSeats());
}
~~~

These assertions express the contract: who is enrolled, what the outcome is, and what the resulting state is. Tests do not need to know which private methods the aggregate calls or how its internal collection is updated.

## 5. Verifying Invariants at Boundary Values

Construction preconditions are also public behavior:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class CourseValidationTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void capacityMustBePositive(int invalidCapacity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Course("course-1", invalidCapacity));
    }

    @Test
    void learnerIdMustNotBeBlank() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new LearnerId("  "));
    }
}
~~~

Beyond isolated examples, verify invariants across sequences of operations: enrolled count is never negative, never exceeds capacity, and a learner never appears twice. For Domains with many state combinations, property-based testing can generate command sequences to uncover edge cases missed by example tests.

Avoid asserting long or library-dependent exception messages if the contract only guarantees the exception type. Only assert error codes or messages when they are genuine public data callers rely on.

## 6. Avoiding Tests Coupled to Implementation Details

Fragile test example:

~~~java
// ANTI-PATTERN: locks down internal implementation.
@Test
void enrollmentUsesHashSet() {
    assertTrue(course.internalLearners() instanceof HashSet);
}
~~~

This test breaks if the collection changes, even though enrollment behavior stays right. Another anti-pattern is verifying call counts on internal collaborators just to prove an algorithm uses a particular structure:

~~~java
// ANTI-PATTERN: tests implementation detail.
verify(courseRepository, times(1)).findById("course-1");
verify(mapper, times(1)).toDomain(any());
verify(courseRepository, times(1)).save(any());
~~~

Interaction assertions like those may be appropriate if the Use Case contract mandates a specific side effect, but usually they do not prove the final business state. For behavioral tests, use a fake repository and assert persisted state or returned outcomes.

## 7. Testing Use Cases with Fake Ports and Observable State

Suppose a Use Case loads `Course`, invokes the Domain, and saves the aggregate upon successful enrollment. A fake repository holds data in memory to test the Application layer without a database:

~~~java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseRepository {
    Optional<Course> findById(String courseId);
    void save(Course course);
}
~~~

Use Case results should have explicit types:

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

import com.acme.learning.domain.course.EnrollmentResult;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.Completed {
    record CourseNotFound() implements EnrollLearnerResult {}
    record Completed(EnrollmentResult outcome)
            implements EnrollLearnerResult {}
}
~~~

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.EnrollLearnerResult;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.*;
import java.util.Optional;

public final class EnrollLearnerInteractor {
    private final CourseRepository courses;

    public EnrollLearnerInteractor(CourseRepository courses) {
        this.courses = courses;
    }

    public EnrollLearnerResult execute(String courseId, LearnerId learnerId) {
        Optional<Course> found = courses.findById(courseId);
        if (found.isEmpty()) {
            return new EnrollLearnerResult.CourseNotFound();
        }

        Course course = found.get();
        EnrollmentResult outcome = course.enroll(learnerId);
        if (outcome == EnrollmentResult.ENROLLED) {
            courses.save(course);
        }
        return new EnrollLearnerResult.Completed(outcome);
    }
}
~~~

Fake repository:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCourseRepository implements CourseRepository {
    private final Map<String, Course> data = new HashMap<>();
    private int saveCount;

    void add(Course course) {
        data.put(course.id(), course);
    }

    @Override
    public Optional<Course> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Course course) {
        data.put(course.id(), course);
        saveCount++;
    }

    int saveCount() {
        return saveCount;
    }
}
~~~

Testing the Use Case by result and state:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void useCaseReturnsEnrollmentOutcomeAndExposesUpdatedState() {
    var repository = new InMemoryCourseRepository();
    var course = new Course("course-1", 2);
    repository.add(course);

    var useCase = new EnrollLearnerInteractor(repository);
    var result = useCase.execute(
            "course-1", new LearnerId("learner-1"));

    assertEquals(
            new EnrollLearnerResult.Completed(EnrollmentResult.ENROLLED),
            result);
    assertEquals(1,
            repository.findById("course-1").orElseThrow().enrolledCount());
    assertEquals(1, repository.saveCount());
}
~~~

The fake above retains the same object reference to keep the example short; `saveCount` confirms the Use Case invoked persistence through the port. In tests that need stricter persistence simulation, store a snapshot on `save` and return a copy on `load`. Real mapping and transactions are verified by integration tests.

## 8. When Is Testing Interactions Right?

Not every interaction assertion is bad. Verify interactions when they are part of the observable contract:

- The Use Case issues a payment command with the exact order ID, amount, and idempotency key.
- A consumer ACKs a message only after the transaction commits.
- An adapter sends a request with a required tenant scope or correlation ID.
- When an action is rejected, no business event is emitted and no write port is called.

Conversely, do not assert helper call counts, query ordering that does not affect results, or instantiation of a specific internal class. When refactoring an implementation without changing contract behavior, tests should keep passing.

Practical rule: **assert state/results first; assert interactions only when the interaction carries business or protocol meaning**.

## 9. Testing Time-Dependent Rules Deterministically

If the Domain has an expiration rule, never use `Thread.sleep` to wait for time to pass. Inject a `Clock` or pass an `Instant` into the behavior to test boundary conditions deterministically.

~~~java
public boolean isExpired(Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

~~~java
@Test
void subscriptionExpiresAtExactBoundary() {
    var expiry = Instant.parse("2026-12-01T10:00:00Z");
    var subscription = new Subscription(expiry);

    assertFalse(subscription.isExpired(
            Instant.parse("2026-12-01T09:59:59Z")));
    assertTrue(subscription.isExpired(expiry));
}
~~~

The test verifies outcomes before, at, and after the expiration instant. It does not depend on machine speed or thread scheduling.

## 10. Distinguishing Unit Tests from Integration Tests

Domain unit tests verify rules in isolation. They do not prove that database transactions, unique constraints, broker delivery, or ORM mappings work properly.

| Question | Appropriate Test Type |
| --- | --- |
| Is duplicate enrollment rejected? | Domain unit test |
| Does the Use Case return `CourseFull` without emitting a success event? | Application test with fake ports |
| Does the repository save/load `Course` accurately? | Persistence integration test |
| Does the transaction roll back when `save` fails? | Database integration test |
| Does a duplicate message avoid duplicate side effects? | Consumer integration test |
| Is the Dependency Rule preserved without inversion? | Architecture test / static analysis |

Keep unit tests fast and plentiful; add integration tests wherever framework or infrastructure semantics must be proven. Never rely on a mocked database to conclude that real transactions work.

## 11. Using Mutation Testing and Coverage Properly

Code coverage shows which lines or branches executed, not whether assertions are meaningful. A test might execute a capacity check without noticing if that check were deleted.

Mutation testing intentionally alters code, for example:

- Removing the duplicate check.
- Changing `>= capacity` to `> capacity`.
- Always returning `ENROLLED`.
- Skipping adding the learner to the aggregate.

Good tests must fail against mutations that break behavior. Do not chase 100% coverage by testing trivial getters or private helpers; prioritize invariants and high-risk business branches.

## 12. Review Checklist

- [ ] Tests are named after behavior and outcomes, not private methods.
- [ ] Success, rejection, and unchanged-state-on-failure cases are covered.
- [ ] Returned results are asserted alongside observable state.
- [ ] Invariants are verified at boundary values.
- [ ] Tests do not depend on collection types, private fields, or helper call order.
- [ ] Fake ports mirror contracts closely enough for meaningful Application tests.
- [ ] Interaction assertions are used only when interactions belong to the contract.
- [ ] Time rules use deterministic `Clock`/`Instant` rather than `sleep`.
- [ ] Database, broker, and framework semantics are verified in integration tests.
- [ ] Coverage is evaluated alongside assertion quality; mutation testing is used where appropriate.
- [ ] Internal refactoring without behavior changes does not break tests.

## 13. Summary

Good domain testing protects **externally observable rules and outcomes**, rather than freezing internal implementation choices.

- Assert before/after state, business outcomes, and invariants.
- Test the Domain directly through public behavior without frameworks.
- Test Application through Use Cases and fake ports; assert both results and state transitions.
- Assert interactions when they are part of the contract, not merely because a mock can verify them.
- Use integration tests for transactions, persistence, brokers, and frameworks.
- Refactoring internal structure while preserving behavior should not force test rewrites.

Final review question: **"If I replace `HashSet` with another structure or split `Course` into multiple classes, will these tests still prove that learners cannot enroll twice or exceed capacity?"** If tests continue protecting invariants without knowing the implementation, they are testing the right things.
