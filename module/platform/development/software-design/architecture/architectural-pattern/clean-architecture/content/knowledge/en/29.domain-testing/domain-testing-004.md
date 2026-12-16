# Fixing Time and ID Generation for Deterministic Results

## 1. Why Do Tests Need Control Over Time and IDs?

A course enrollment use case typically needs a creation timestamp and a new identifier. If the code calls `Instant.now()` and `UUID.randomUUID()` directly, the same test can produce different results on every run. Tests that depend on the machine clock, timezone, execution order, or random data are often hard to reproduce when they fail.

**Deterministic results** mean that given the same inputs and dependencies, a test produces the same outcome. To achieve this, inject nondeterministic sources through replaceable dependencies:

- Time: inject `java.time.Clock`; the use case reads `clock.instant()`.
- Identity: inject `EnrollmentIdGenerator`; production uses a UUID generator, while tests use fixed IDs.
- The domain model receives explicit timestamps and IDs; it never reads the system clock or generates random IDs on its own.

This lesson belongs to the **Domain Testing** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policy from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, the composition root, and dependency tests.

After this lesson, you will be able to inject a clock and ID generator, write tests without `sleep`, test time-based rules at exact boundaries, and keep the domain independent of the system clock and UUID generation.

## 2. Placing Nondeterministic Sources in the Right Layer

| Component | Responsibility |
| --- | --- |
| Domain | Accepts `Instant` and ID as data; enforces pure invariants/rules |
| Application use case | Reads timestamp from `Clock`, obtains ID from generator, coordinates persistence |
| Outbound adapter / Composition Root | Provides `Clock.systemUTC()` and a UUID generator in production |
| Unit test | Provides `Clock.fixed()` and fixed IDs |

`Clock` is an abstraction built into the JDK with no framework dependencies. The `EnrollmentIdGenerator` port is owned by the application layer because the use case needs the ability to create IDs. A concrete adapter can use UUIDs or another ID service.

Do not write statements like these inside entities or use cases:

```java
Instant registeredAt = Instant.now();
EnrollmentId id = new EnrollmentId(UUID.randomUUID());
```

They couple logic to global time and randomness sources and make tests hard to control. Instead, pass dependencies through the constructor.

## 3. Domain Receiving Explicit Timestamps and IDs

Minimal domain model example. Each public top-level type is placed in its own Java file.

```java
// domain/EnrollmentId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/CourseId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record CourseId(UUID value) {
    public CourseId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/EnrollmentStatus.java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE, CANCELLED
}
```

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private final Instant registeredAt;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.courseId = Objects.requireNonNull(courseId);
        this.registeredAt = Objects.requireNonNull(registeredAt);
        this.status = Objects.requireNonNull(status);
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant now) {
        return new Enrollment(
            id, learnerId, courseId, now, EnrollmentStatus.ACTIVE
        );
    }

    public EnrollmentId id() { return id; }
    public LearnerId learnerId() { return learnerId; }
    public CourseId courseId() { return courseId; }
    public Instant registeredAt() { return registeredAt; }
    public EnrollmentStatus status() { return status; }
}
```

The domain does not need to know whether the ID came from a UUID, a database sequence, or an ID service. It simply validates the ID and stores the passed-in value. This also makes it easy to test entities with fixed data without mocking static methods.

## 4. Application Injecting Clock and ID Generator

Define the ID generator and repository ports in the application layer:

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
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

The use case receives its dependencies via constructor injection:

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RegisterEnrollment {
    private final Clock clock;
    private final EnrollmentIdGenerator ids;
    private final EnrollmentRepository enrollments;

    public RegisterEnrollment(
            Clock clock,
            EnrollmentIdGenerator ids,
            EnrollmentRepository enrollments) {
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
        this.enrollments = Objects.requireNonNull(enrollments);
    }

    public EnrollmentId execute(LearnerId learnerId, CourseId courseId) {
        Instant registeredAt = clock.instant();
        EnrollmentId id = ids.nextId();

        Enrollment enrollment = Enrollment.register(
            id, learnerId, courseId, registeredAt
        );
        enrollments.save(enrollment);
        return id;
    }
}
```

Read the clock once per operation and reuse that value throughout the use case. Calling the clock multiple times can assign different timestamps to fields of the same business operation simply because execution crossed a clock boundary.

## 5. Production Wiring and Test Wiring

The production composition root provides the real implementations:

```java
// bootstrap/TimeAndIdConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.enrollment.application.port.out.EnrollmentIdGenerator;
import com.acme.learning.enrollment.domain.EnrollmentId;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeAndIdConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    EnrollmentIdGenerator enrollmentIdGenerator() {
        return () -> new EnrollmentId(UUID.randomUUID());
    }
}
```

Spring appears only in the Composition Root. If the application does not use Spring, main/bootstrap code can instantiate the same two dependencies directly.

In tests, replace them with fixed values:

```java
import com.acme.learning.enrollment.application.port.out.EnrollmentIdGenerator;
import com.acme.learning.enrollment.domain.EnrollmentId;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-03-10T09:30:00Z"),
    ZoneOffset.UTC
);

EnrollmentIdGenerator fixedIds = () ->
    new EnrollmentId(UUID.fromString(
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    ));
```

No production code changes are needed to run tests—just swap the objects passed into the constructor.

## 6. Testing Use Cases Without Sleep or Random IDs

JUnit 5 can verify the exact persisted ID and timestamp:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegisterEnrollmentTest {
    @Test
    void savesEnrollmentWithFixedTimeAndId() {
        Instant expectedTime =
            Instant.parse("2026-03-10T09:30:00Z");
        EnrollmentId expectedId = new EnrollmentId(
            UUID.fromString("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        );

        Clock clock = Clock.fixed(expectedTime, ZoneOffset.UTC);
        EnrollmentIdGenerator ids = () -> expectedId;
        AtomicReference<Enrollment> saved = new AtomicReference<>();

        EnrollmentRepository repository = saved::set;
        var useCase = new RegisterEnrollment(clock, ids, repository);

        LearnerId learnerId = new LearnerId(
            UUID.fromString("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        );
        CourseId courseId = new CourseId(
            UUID.fromString("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
        );

        EnrollmentId result = useCase.execute(learnerId, courseId);

        assertEquals(expectedId, result);
        assertNotNull(saved.get());
        assertEquals(expectedId, saved.get().id());
        assertEquals(expectedTime, saved.get().registeredAt());
        assertEquals(EnrollmentStatus.ACTIVE, saved.get().status());
    }
}
```

The test does not depend on execution time, machine timezone, or UUID collision probability. If it fails, the exact same test can be re-run with the same data and produce the exact same result.

## 7. Testing Time-Based Rules at Boundaries

Do not merely assert that a timestamp was recorded. Rules such as "registration is open from instant A until before instant B" must be tested before, right at, and after the boundaries.

A domain policy accepts `now` explicitly, so it does not even need a `Clock` dependency:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record RegistrationWindow(Instant opensAt, Instant closesAt) {
    public RegistrationWindow {
        Objects.requireNonNull(opensAt);
        Objects.requireNonNull(closesAt);
        if (!opensAt.isBefore(closesAt)) {
            throw new IllegalArgumentException("INVALID_WINDOW");
        }
    }

    // The open interval is [opensAt, closesAt).
    public boolean isOpenAt(Instant now) {
        Objects.requireNonNull(now);
        return !now.isBefore(opensAt) && now.isBefore(closesAt);
    }
}
```

Boundary tests:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationWindowTest {
    private final Instant opens =
        Instant.parse("2026-03-10T09:00:00Z");
    private final Instant closes =
        Instant.parse("2026-03-10T10:00:00Z");

    private final RegistrationWindow window =
        new RegistrationWindow(opens, closes);

    @Test
    void isClosedBeforeOpening() {
        assertFalse(window.isOpenAt(opens.minusNanos(1)));
    }

    @Test
    void isOpenAtOpeningInstant() {
        assertTrue(window.isOpenAt(opens));
    }

    @Test
    void remainsOpenJustBeforeClosing() {
        assertTrue(window.isOpenAt(closes.minusNanos(1)));
    }

    @Test
    void isClosedAtClosingInstant() {
        assertFalse(window.isOpenAt(closes));
    }
}
```

The half-open interval convention `[opensAt, closesAt)` eliminates ambiguity at the exact closing instant. If the business chooses another convention, document it clearly and adjust the corresponding tests.

## 8. Instant, Timezone, and Local Schedules

Use the right time type for the right meaning:

- `Instant`: an absolute point on the timeline; suited for created/updated timestamps, audits, and inter-service exchange.
- `LocalDate`: a calendar date without a time of day, e.g., the course start date.
- `LocalTime`: local wall-clock time, e.g., class starts at 09:00.
- `ZonedDateTime` or a `LocalDateTime` + `ZoneId` pair: local schedules that require timezone rules.

Never use the machine's default timezone to interpret business time. If a class schedule uses local time, the zone must be explicit data or policy:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId courseZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime classStartsAt =
    LocalDate.of(2026, 3, 10)
        .atTime(9, 0)
        .atZone(courseZone);
Instant scheduledInstant = classStartsAt.toInstant();
```

Some timezones observe daylight saving time: a local wall-clock time may not exist or may occur twice during clock transitions. For schedules in such regions, define how gaps and overlaps are handled and store the zone ID alongside the original schedule if the business needs to reconstruct local times. Tests should specify an explicit zone rather than relying on `ZoneId.systemDefault()`.

`Clock.fixed(instant, zone)` fixes the instant while providing a zone when code calls `clock.getZone()` or converts to local time. Use `Clock.fixed` for point-in-time tests; use an explicit zone for calendar/schedule rules.

## 9. Mistakes to Avoid

| Mistake | Why It Causes Flaky Tests | How to Fix |
| --- | --- | --- |
| Calling `Instant.now()` in domain/use cases | Results change depending on execution time | Inject `Clock` |
| Calling `UUID.randomUUID()` in use cases | ID changes on every test run | Inject an ID generator |
| Using `Thread.sleep()` to wait for TTL/deadlines | Slow and scheduler-dependent | Use a fixed/offset clock or an appropriate fake ticker |
| Reading `ZoneId.systemDefault()` | CI and developer machines may have different zones | Pass an explicit zone |
| Calling the clock multiple times in one use case | A single operation gets inconsistent timestamps | Capture one `Instant` and pass it along |
| Mocking static `Instant.now()` | Couples tests to mocking mechanics and hurts readability | Use constructor injection |
| Letting the domain generate IDs itself | Hard to reproduce data and mixes policy with ID sourcing | Pass the ID into the factory |
| Testing only a single point in the middle of a window | Misses boundary bugs | Test before, right at, and after boundaries |

There is no need to mock `Clock` when `Clock.fixed` already expresses the desired instant. A small fake and concrete values are usually clearer than mocking multiple behaviors.

## 10. Adoption Workflow

1. Find all calls to `Instant.now()`, `LocalDate.now()`, and `UUID.randomUUID()` in domain and application code.
2. Identify which use cases require timestamps or IDs.
3. Inject `Clock` and an ID generator port through constructors.
4. Read the clock once per operation; pass `Instant` into domain factories and policies.
5. Let adapters/bootstrap provide the system clock and UUID generator.
6. In tests, use `Clock.fixed` and fixed IDs.
7. Test before, right at, and after time boundaries and across relevant timezones.
8. Re-run tests repeatedly; results must remain identical without any sleep.

**Conclusion:** Time and ID generation are replaceable dependencies. Injecting `Clock` and an ID generator lets use cases control generated data; the domain receives explicit `Instant`s and IDs, remaining pure and easy to test. Using `Clock.fixed`, fixed IDs, and boundary tests eliminates dependence on the system clock, default timezone, and randomness. This preserves the **Dependency Rule** while keeping tests reproducible.
