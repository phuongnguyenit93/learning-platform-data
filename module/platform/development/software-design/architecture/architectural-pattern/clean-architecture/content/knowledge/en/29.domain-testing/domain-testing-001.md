# Testing Entities and Value Objects with Plain Objects Without Bootstrapping Frameworks

## 1. Why Should the Domain Be Tested Independently?

In Clean Architecture, the domain contains the core business rules and state. A `StudyPlan` might specify that the weekly study target must fall within bounds, the end date cannot be before the start date, and only an active plan can be completed. This is behavior of the domain model; it does not need Spring, JPA, HTTP, a database, or a container to determine correctness.

If every test had to start a Spring context, open a database connection, or set up repository mocks just to verify a value object, test feedback would be slow and the root cause of failures would be harder to pinpoint. Testing with **plain objects**—instantiating entities and value objects directly in memory—helps you:

- Verify invariants and state transitions right where they are owned.
- Run fast, deterministic tests without depending on external environments.
- Catch accidental domain dependencies on frameworks or persistence.
- Design entity and value object APIs around business behavior rather than getters/setters for ORM.

A domain unit test should answer the question: *given this state and input data, does the domain model allow the behavior and produce the right outcome?*

## 2. Distinguishing Entities and Value Objects When Testing

| Characteristic | Entity | Value Object |
| --- | --- | --- |
| Identification | Has a stable identity | Has no separate identity |
| Comparison | By entity identity | By value/components |
| Mutability | Can change state through valid behavior | Usually immutable; changed by creating a new value |
| What to test | Invariants, lifecycle, transitions, identity | Constructor/factory, value domain, equality, hash code, operations |
| Examples | StudyPlan, Learner, Enrollment | WeeklyTarget, StudyPeriod, Money, EmailAddress |

You should not test an entity merely by comparing every field. Two instances representing the same entity still share the same identity even when their current state differs. Conversely, two value objects with the same components must be treated as equal.

## 3. A Pure Domain Example for Study Plans

We will use a small running example:

- Each plan belongs to a learner.
- The weekly study target is from 1 to 7 sessions.
- The study period has a start date and an end date; the end date is not before the start date.
- A plan starts in the `DRAFT` state.
- Only a `DRAFT` plan that has not expired can be activated.
- Only an `ACTIVE` plan can be completed.

These rules are domain policy. Do not introduce Spring/JPA annotations or framework types into the classes below.

### 3.1. Domain Rule Violation Error

```java
// domain/shared/DomainRuleViolation.java
package vn.edu.learning.domain.shared;

public final class DomainRuleViolation extends RuntimeException {
    private final String code;

    public DomainRuleViolation(String code, String message) {
        super(message);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

This exception belongs to the domain and carries a stable code so the application or presenter layer can map it to an appropriate result. The domain does not decide HTTP status codes or localized messages.

### 3.2. Value Object: WeeklyTarget

```java
// domain/studyplan/WeeklyTarget.java
package vn.edu.learning.domain.studyplan;

import vn.edu.learning.domain.shared.DomainRuleViolation;

public record WeeklyTarget(int sessionsPerWeek) {
    public WeeklyTarget {
        if (sessionsPerWeek < 1 || sessionsPerWeek > 7) {
            throw new DomainRuleViolation(
                    "WEEKLY_TARGET_OUT_OF_RANGE",
                    "Weekly target must be between 1 and 7");
        }
    }
}
```

`WeeklyTarget` represents an already valid value. Once created, callers cannot mutate the session count inside; to use a different target, a new value object is created. Because it is a record, Java automatically provides equality and hash code based on the `sessionsPerWeek` component.

### 3.3. Value Object: StudyPeriod

```java
// domain/studyplan/StudyPeriod.java
package vn.edu.learning.domain.studyplan;

import java.time.LocalDate;
import java.util.Objects;
import vn.edu.learning.domain.shared.DomainRuleViolation;

public record StudyPeriod(LocalDate startsOn, LocalDate endsOn) {
    public StudyPeriod {
        Objects.requireNonNull(startsOn);
        Objects.requireNonNull(endsOn);
        if (endsOn.isBefore(startsOn)) {
            throw new DomainRuleViolation(
                    "END_BEFORE_START",
                    "Study period end must not be before start");
        }
    }

    public boolean hasEndedBy(LocalDate date) {
        return endsOn.isBefore(date);
    }

    public boolean includes(LocalDate date) {
        return !date.isBefore(startsOn) && !date.isAfter(endsOn);
    }
}
```

`StudyPeriod` is immutable and has value equality over both dates. Two periods with the same start and end dates are the same value, even if created in different places. The `includes` method explicitly defines that both endpoints are included in the study period.

### 3.4. Identity Types and Status

```java
// domain/studyplan/StudyPlanId.java
package vn.edu.learning.domain.studyplan;

import java.util.Objects;
import java.util.UUID;

public record StudyPlanId(UUID value) {
    public StudyPlanId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/learner/LearnerId.java
package vn.edu.learning.domain.learner;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/studyplan/StudyPlanStatus.java
package vn.edu.learning.domain.studyplan;

public enum StudyPlanStatus {
    DRAFT,
    ACTIVE,
    COMPLETED
}
```

Dedicated ID types prevent accidentally passing a learner ID as a plan ID even though both wrap a `UUID` internally.

### 3.5. Entity: StudyPlan

```java
// domain/studyplan/StudyPlan.java
package vn.edu.learning.domain.studyplan;

import java.time.LocalDate;
import java.util.Objects;
import vn.edu.learning.domain.learner.LearnerId;
import vn.edu.learning.domain.shared.DomainRuleViolation;

public final class StudyPlan {
    private final StudyPlanId id;
    private final LearnerId learnerId;
    private final WeeklyTarget weeklyTarget;
    private final StudyPeriod period;
    private StudyPlanStatus status;

    private StudyPlan(
            StudyPlanId id,
            LearnerId learnerId,
            WeeklyTarget weeklyTarget,
            StudyPeriod period,
            StudyPlanStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.weeklyTarget = Objects.requireNonNull(weeklyTarget);
        this.period = Objects.requireNonNull(period);
        this.status = Objects.requireNonNull(status);
    }

    public static StudyPlan draft(
            StudyPlanId id,
            LearnerId learnerId,
            WeeklyTarget target,
            StudyPeriod period) {
        return new StudyPlan(
                id, learnerId, target, period, StudyPlanStatus.DRAFT);
    }

    public void activate(LocalDate today) {
        Objects.requireNonNull(today);
        if (status != StudyPlanStatus.DRAFT) {
            throw new DomainRuleViolation(
                    "PLAN_NOT_DRAFT", "Only a draft plan can be activated");
        }
        if (period.hasEndedBy(today)) {
            throw new DomainRuleViolation(
                    "PLAN_PERIOD_EXPIRED", "An expired plan cannot be activated");
        }
        status = StudyPlanStatus.ACTIVE;
    }

    public void complete() {
        if (status != StudyPlanStatus.ACTIVE) {
            throw new DomainRuleViolation(
                    "PLAN_NOT_ACTIVE", "Only an active plan can be completed");
        }
        status = StudyPlanStatus.COMPLETED;
    }

    public StudyPlanId id() {
        return id;
    }

    public LearnerId learnerId() {
        return learnerId;
    }

    public WeeklyTarget weeklyTarget() {
        return weeklyTarget;
    }

    public StudyPeriod period() {
        return period;
    }

    public StudyPlanStatus status() {
        return status;
    }

    @Override
    public boolean equals(Object other) {
        return this == other
                || other instanceof StudyPlan that && id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

The entity encapsulates its own state and changes it only through rule-enforcing behaviors. `activate` accepts the current date from the caller instead of calling the system clock directly; therefore, tests do not depend on the date they run. Equality is based on `StudyPlanId`, not on mutable target, period, or status fields.

This example assumes a stable ID is assigned upon entity creation (such as an application-generated UUID). If the ID is assigned only by the database after insert, you must define equality semantics for unsaved entities; do not allow all entities with a null ID to be treated as equal or let the hash code change after the object has been placed into a `Set` or `Map`.

## 4. Testing Value Objects with Plain Objects

Test constructors/factories and public methods directly. There is no need to mock a value object that has no dependencies.

### 4.1. Testing Value Ranges and Boundaries

```java
// test/domain/studyplan/WeeklyTargetTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class WeeklyTargetTest {
    @Test
    void acceptsBothBoundaryValues() {
        assertEquals(1, new WeeklyTarget(1).sessionsPerWeek());
        assertEquals(7, new WeeklyTarget(7).sessionsPerWeek());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1, 8, 100})
    void rejectsValuesOutsideAllowedRange(int value) {
        DomainRuleViolation error = assertThrows(
                DomainRuleViolation.class, () -> new WeeklyTarget(value));

        assertEquals("WEEKLY_TARGET_OUT_OF_RANGE", error.code());
    }

    @Test
    void hasValueBasedEqualityAndHashCode() {
        var first = new WeeklyTarget(3);
        var second = new WeeklyTarget(3);

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

Boundary tests confirm both ends of the valid range; out-of-range tests prove the invariant is protected immediately upon object creation. Equality and hash code are part of Value Object semantics, not merely a Java utility detail.

### 4.2. Testing StudyPeriod

```java
// test/domain/studyplan/StudyPeriodTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class StudyPeriodTest {
    @Test
    void includesBothStartAndEndDates() {
        var start = LocalDate.of(2026, 3, 1);
        var end = LocalDate.of(2026, 3, 31);
        var period = new StudyPeriod(start, end);

        assertTrue(period.includes(start));
        assertTrue(period.includes(end));
        assertFalse(period.includes(start.minusDays(1)));
        assertFalse(period.includes(end.plusDays(1)));
    }

    @Test
    void permitsSingleDayPeriod() {
        var day = LocalDate.of(2026, 3, 1);

        assertEquals(new StudyPeriod(day, day), new StudyPeriod(day, day));
    }

    @Test
    void rejectsEndBeforeStart() {
        var start = LocalDate.of(2026, 3, 2);
        var end = LocalDate.of(2026, 3, 1);

        var error = assertThrows(
                DomainRuleViolation.class,
                () -> new StudyPeriod(start, end));

        assertEquals("END_BEFORE_START", error.code());
    }
}
```

These tests focus on date-range semantics: endpoints, single-day periods, and date ordering. They do not verify how an ORM persists `LocalDate`; that is the responsibility of persistence adapter tests.

## 5. Testing Entities and Lifecycles

An entity must be tested through its public behavior. Tests should verify initial state, valid state transitions, invalid state transitions, post-action invariants, and identity-based equality/hash code.

### 5.1. Testing Lifecycle and Rules

```java
// test/domain/studyplan/StudyPlanTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.learner.LearnerId;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class StudyPlanTest {
    private StudyPlan draft(
            UUID planId, LocalDate startsOn, LocalDate endsOn) {
        return StudyPlan.draft(
                new StudyPlanId(planId),
                new LearnerId(UUID.fromString(
                        "00000000-0000-0000-0000-000000000007")),
                new WeeklyTarget(3),
                new StudyPeriod(startsOn, endsOn));
    }

    @Test
    void activatesAValidDraft() {
        var today = LocalDate.of(2026, 3, 10);
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000001"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));

        plan.activate(today);

        assertEquals(StudyPlanStatus.ACTIVE, plan.status());
    }

    @Test
    void rejectsActivationAfterPeriodHasEnded() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000002"),
                LocalDate.of(2026, 2, 1),
                LocalDate.of(2026, 2, 28));

        var error = assertThrows(
                DomainRuleViolation.class,
                () -> plan.activate(LocalDate.of(2026, 3, 1)));

        assertEquals("PLAN_PERIOD_EXPIRED", error.code());
        assertEquals(StudyPlanStatus.DRAFT, plan.status());
    }

    @Test
    void onlyAnActivePlanCanBeCompleted() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000003"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));

        var error = assertThrows(
                DomainRuleViolation.class, plan::complete);

        assertEquals("PLAN_NOT_ACTIVE", error.code());
        assertEquals(StudyPlanStatus.DRAFT, plan.status());
    }

    @Test
    void activePlanCanBeCompleted() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000004"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));
        plan.activate(LocalDate.of(2026, 3, 10));

        plan.complete();

        assertEquals(StudyPlanStatus.COMPLETED, plan.status());
    }

    @Test
    void entityEqualityUsesIdentityNotMutableState() {
        var id = UUID.fromString(
                "00000000-0000-0000-0000-000000000099");
        var first = draft(
                id, LocalDate.of(2026, 3, 1), LocalDate.of(2026, 3, 31));
        var second = draft(
                id, LocalDate.of(2026, 4, 1), LocalDate.of(2026, 4, 30));

        first.activate(LocalDate.of(2026, 3, 10));

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

The `rejectsActivationAfterPeriodHasEnded` test also checks that state remains unchanged when the behavior fails. An entity must not be partially updated before throwing an error.

## 6. How to Write Reliable Domain Tests

### 6.1. Instantiate Real Objects, Do Not Mock Domain Objects

For plain entities and value objects, call the real constructor or factory. Mocking a `WeeklyTarget` or `StudyPlan` bypasses the exact logic under test. Mocks are only appropriate for collaborators outside the domain object, such as an output port in a use case test.

### 6.2. Use Deterministic Time and Data

Do not call `LocalDate.now()` or `Instant.now()` directly in assertions. Pass the date/clock into behaviors that depend on time or use fixed values. Tests must produce the same result whether run today or several months later.

### 6.3. Test Behavior, Not Internal Structure

Do not use reflection to read private fields, and do not assert getter counts or internal data storage layout. Verify outcomes through public state/queries and business behavior. If a test needs to know too many private details, the domain API may not express behavior properly or the class may be taking on too many responsibilities.

### 6.4. Cover Boundaries and State Transitions

For a Value Object, test the minimum and maximum valid values, values just outside the boundary, null/empty values if applicable to the type, and equality/hash code. For an Entity, test initial state, valid transitions, forbidden transitions, post-error state, and identity when business attributes change.

There is no need to write tests for trivial getters if they contain no logic. Focus on invariants and business decisions.

## 7. Why Not Bootstrap a Framework?

A domain unit test needs only a JVM and a test runner like JUnit. It does not need:

- `SpringBootTest`, `DataJpaTest`, or an application context.
- A database, Docker container, or migrations.
- Mock HTTP clients, message brokers, or the filesystem if the domain does not depend on them.
- A JPA entity manager or repository.

If an entity requires Spring to be constructed, or a value object needs a database connection to validate its value range, revisit the design. Framework annotations may have leaked into the domain, or invariants may be misplaced in persistence/application instead of the domain.

Example minimal test dependency configuration with Gradle:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

The version is illustrative; use the JUnit version managed by your current build. Do not add Spring test dependencies solely to run domain unit tests.

## 8. Distinguishing Domain Unit Tests from Other Test Types

| Test Type | Scope | Bootstraps Framework/Database? |
| --- | --- | --- |
| Value Object unit test | Value domain, equality, operations | No |
| Entity unit test | Invariants, behavior, lifecycle | No |
| Application unit test | Use cases with fake/mock ports | Usually no |
| Persistence integration test | Mapping, queries, transactions | May need database/framework |
| Web/API integration test | Serialization, routing, HTTP mapping | Usually yes |
| Architecture test | Package/dependency rules | May use specialized tools |

A passing domain test does not prove that JPA mapping is right or that the API returns valid JSON. Conversely, passing integration tests cannot replace a fast, focused domain test suite.

## 9. Common Anti-Patterns

| Anti-pattern | Why It Is Harmful | How to Fix |
| --- | --- | --- |
| Using `SpringBootTest` for every domain test | Slow and environment-dependent | Instantiate objects directly |
| Mocking entities/value objects | Skips the logic under test | Use real instances |
| Testing private fields via reflection | Couples tests to implementation | Test public behavior |
| Entities with only getters/setters | Invariants scatter across services | Move behavior into entities/value objects |
| Mutable Value Objects | Equality/hash code can change while used as map keys | Design as immutable |
| Entity equality across all fields | State changes alter identity | Compare by ID |
| Using system time in tests | Tests depend on the execution date | Pass date/`Clock` |
| Testing only the happy path | Misses boundaries and forbidden transitions | Test boundaries and invalid states |
| Using integration tests instead of unit tests | Slow feedback, hard to localize failures | Split tests along boundaries |

## 10. Workflow for Building a Domain Test Suite

1. List the invariants of each entity/value object from business rules.
2. Identify entity identity and value object equality components.
3. Create pure models without framework/persistence imports.
4. Write value-domain, null/boundary, and equality tests for value objects.
5. Write initial-state, valid-transition, and forbidden-transition tests for entities.
6. Verify objects do not mutate state when behavior fails.
7. Use fixed data and time; avoid mocking domain objects.
8. Run tests standalone, then run the full suite in the appropriate CI stage.
9. Keep integration tests separate for persistence, HTTP, and framework adapters.

## 11. Conclusion

Testing entities and Value Objects with plain objects verifies domain rules quickly, clearly, and independently of Spring, JPA, or databases. Value Objects should be tested for value range, immutability, and value-based equality; Entities should be tested for identity, invariants, and state transitions through public behavior.

Keep domain tests at the JVM/JUnit level, use deterministic dates and data, instantiate real objects, and focus on business outcomes. Mapping, transactions, HTTP, and wiring belong in separate adapter/integration tests. This layering catches defects where the rules are owned and keeps the domain independent of frameworks.

**Self-assessment question:** If I strip out the Spring context, database, and all adapters from my tests, can I still construct entities/value objects, trigger behavior, and prove that critical invariants hold or reject violations? If yes, the domain is independent enough to be tested as a pure business model.
