# Keeping the Domain Test Suite Fast, Isolated, and Free of Environmental Data

Domain testing verifies the rules the business relies on: entity invariants, valid state transitions, value bounds, and domain policy decisions. These tests should run fast, produce the same results repeatedly, and require no database, network, configuration files, or data on a developer's machine.

In Clean Architecture, the domain sits in the inner circle and depends on no frameworks or infrastructure. Therefore, most domain tests can run as **pure Java unit tests**: instantiate objects with deterministic data, invoke behavior, and assert outcomes/state. If a test has to boot Spring, connect to a database, or call external services, it is most likely testing an adapter or integration rather than domain rules.

This lesson belongs to the **Domain Testing** chapter of the Clean Architecture module. Its goals are to keep the domain test suite fast, isolated, and independent of environmental data; build deterministic fixtures; test invariants and state transitions; control time, randomness, locale, and timezone; and distinguish domain unit tests from integration tests.

## 1. Three Traits of a Good Domain Test

**Fast:** Tests run inside the JVM process without starting an application container, opening network sockets, or waiting on external services. A domain test typically constructs a few objects, invokes a behavior, and asserts the result.

**Isolated:** Each test prepares its own data and state. Tests never depend on execution order, share mutable singletons, or rely on an earlier test to seed data.

**Environment-independent:** The same commit must yield the same outcome on a laptop, in CI, and on any other developer's machine. Tests never rely on environment variables, local config files, local database contents, system clock, default timezone, default locale, or uncontrolled randomness.

| Trait | Sign of Compliance | Sign of Violation |
| --- | --- | --- |
| Fast | Runs in JUnit with zero I/O | `SpringBootTest`, Docker, HTTP, or database for an entity rule |
| Isolated | Every test has its own fixture | Tests depend on order or mutate a shared static object |
| Environment-independent | Data and time are declared explicitly | Reads env vars, current date, or local machine files |

## 2. Domain Tests Verify Behavior and Invariants

Do not write tests solely to check that a getter returns the field just assigned. Verify what the domain must guarantee regardless of which caller uses the object.

For example, a reservation:

- Must have an identifier, a positive quantity, and an expiration timestamp.
- Can only be confirmed while still valid.
- Cannot be confirmed after its deadline.
- Cannot transition from a terminal state to another state via the same action.

Small domain model:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Reservation {
    public enum Status {
        PENDING, CONFIRMED, EXPIRED
    }

    public enum ConfirmationOutcome {
        CONFIRMED, EXPIRED, ALREADY_FINALIZED
    }

    private final UUID id;
    private final int quantity;
    private final Instant expiresAt;
    private Status status;

    public Reservation(UUID id, int quantity, Instant expiresAt) {
        this.id = Objects.requireNonNull(id, "id");
        this.expiresAt = Objects.requireNonNull(expiresAt, "expiresAt");

        if (quantity <= 0) {
            throw new IllegalArgumentException("QUANTITY_MUST_BE_POSITIVE");
        }

        this.quantity = quantity;
        this.status = Status.PENDING;
    }

    public ConfirmationOutcome confirm(Instant now) {
        Objects.requireNonNull(now, "now");

        if (status != Status.PENDING) {
            return ConfirmationOutcome.ALREADY_FINALIZED;
        }

        if (!now.isBefore(expiresAt)) {
            status = Status.EXPIRED;
            return ConfirmationOutcome.EXPIRED;
        }

        status = Status.CONFIRMED;
        return ConfirmationOutcome.CONFIRMED;
    }

    public UUID id() { return id; }
    public int quantity() { return quantity; }
    public Instant expiresAt() { return expiresAt; }
    public Status status() { return status; }
}
```

The domain receives the current instant from the caller instead of calling the system clock itself. As a result, expiration rules can be tested with fixed timestamps. The domain does not need to know whether that timestamp came from a `Clock`, a scheduler, or an HTTP request.

### 2.1. Testing Boundary Timestamps

For an `expiresAt` deadline, three cases carry distinct meaning:

- `now` before deadline: confirmation succeeds.
- `now` equal to deadline: already expired if the contract defines validity as the interval strictly before `expiresAt`.
- `now` after deadline: expired.

Tests must explicitly document the semantics at exact equality. Time off-by-one bugs frequently appear when tests only check a timestamp in the middle of an interval.

## 3. Using Deterministic Data Instead of Environmental Data

A fixture should declare values that are meaningful to the test. Use immutable constants and small factories to build initial state:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.UUID;

final class ReservationFixtures {
    static final UUID RESERVATION_ID =
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

    static final Instant EXPIRES_AT =
            Instant.parse("2030-05-10T10:00:00Z");

    private ReservationFixtures() {}

    static Reservation pending() {
        return new Reservation(RESERVATION_ID, 2, EXPIRES_AT);
    }

}
```

A factory should provide only readable, valid defaults. When a test cares about quantity or expiry, pass that value directly so readers see the condition under test. Do not build a large builder for an object with only two or three fields.

### 3.1. Avoiding Nondeterministic Sources

Do not use these sources inside domain tests:

- `Instant.now()` or `LocalDate.now()`: outcomes depend on execution time.
- `UUID.randomUUID()`: hard to reproduce inputs for comparison.
- `ZoneId.systemDefault()` and `Locale.getDefault()`: depend on the host machine.
- `System.getenv()` or system properties: developer machines and CI can differ in configuration.
- Files outside the repository: paths and contents vary across machines.

Replace them with explicit values:

```java
var now = Instant.parse("2030-05-10T09:59:59Z");
var id = UUID.fromString(
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
var zone = ZoneOffset.UTC;
var locale = Locale.ROOT;
```

If the domain needs auto-generated identifiers, delegate ID generation to the application via a port/factory or pass the ID into the constructor. Domain tests can then use fixed IDs without mocking a UUID generator.

### 3.2. Test Data Should Not Come from a Local Database

A domain test should never require developers to import a SQL dump or seed data before running. Whenever data is needed to check a rule, construct objects using domain constructors/factories or test fixtures inside test sources.

Environmental data often changes by tenant, account, date, or system state. Pulling it into domain tests makes test outcomes hard to reproduce and obscures whether a failure comes from a code bug or machine data.

## 4. Controlling Time Without Depending on the System Clock

Rules such as expiration, grace periods, start dates, and validity windows easily produce flaky tests if `now()` is called inside the domain.

The preferred approach is passing the instant directly into domain behavior:

```java
var result = reservation.confirm(
        Instant.parse("2030-05-10T09:59:59Z"));
```

If an application use case needs the current instant, inject `Clock` at the application boundary:

```java
package com.example.booking.application;

import com.example.booking.domain.Reservation;
import java.time.Clock;

public final class ConfirmReservation {
    private final Clock clock;

    public ConfirmReservation(Clock clock) {
        this.clock = clock;
    }

    public Reservation.ConfirmationOutcome execute(
            Reservation reservation) {
        return reservation.confirm(clock.instant());
    }
}
```

Production can supply `Clock.systemUTC()`. Tests supply `Clock.fixed()`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2030-05-10T09:59:59Z"),
        ZoneOffset.UTC);
```

Never use `Thread.sleep()` to wait for time to elapse. Test expiration by passing a different `Instant`, keeping tests fast and scheduler-independent.

### 4.1. Timezone and Local Dates

`Instant` represents a global point on the timeline. If a policy genuinely depends on a local date, pass an explicit `ZoneId` per the chosen business rule rather than `ZoneId.systemDefault()`.

For example, a payment deadline might end at midnight in a branch's local timezone. That timezone is intentional business/configuration data; tests must specify `Asia/Ho_Chi_Minh` or the appropriate zone explicitly. Never let a developer's machine timezone decide which date is expired.

## 5. Writing Tests for State Transitions and Invariants

Each test should express one rule and assert both the outcome and post-action state.

```java
package com.example.booking.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class ReservationTest {
    private static final Instant EXPIRES_AT =
            Instant.parse("2030-05-10T10:00:00Z");

    private Reservation pendingReservation() {
        return new Reservation(
                ReservationFixtures.RESERVATION_ID,
                2,
                EXPIRES_AT);
    }

    @Test
    void confirmsBeforeExpiry() {
        var reservation = pendingReservation();

        var outcome = reservation.confirm(
                Instant.parse("2030-05-10T09:59:59Z"));

        assertEquals(
                Reservation.ConfirmationOutcome.CONFIRMED, outcome);
        assertEquals(Reservation.Status.CONFIRMED, reservation.status());
    }

    @Test
    void expiresAtExactDeadline() {
        var reservation = pendingReservation();

        var outcome = reservation.confirm(EXPIRES_AT);

        assertEquals(Reservation.ConfirmationOutcome.EXPIRED, outcome);
        assertEquals(Reservation.Status.EXPIRED, reservation.status());
    }

    @Test
    void finalizedReservationCannotBeConfirmedAgain() {
        var reservation = pendingReservation();
        reservation.confirm(EXPIRES_AT.minusSeconds(1));

        var outcome = reservation.confirm(EXPIRES_AT.minusSeconds(2));

        assertEquals(
                Reservation.ConfirmationOutcome.ALREADY_FINALIZED,
                outcome);
        assertEquals(Reservation.Status.CONFIRMED, reservation.status());
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Reservation(
                        ReservationFixtures.RESERVATION_ID,
                        0,
                        EXPIRES_AT));
    }
}
```

The third test verifies that repeating the action does not change the finalized state. The test needs no database, Spring context, or mock repository because the rule belongs to the entity.

### 5.1. Testing Boundary Values Deliberately

For quantities, monetary amounts, rates, or limits, test:

- Minimum valid value;
- Maximum valid value;
- Immediately below and immediately above the boundary;
- Empty/negative/zero values if disallowed by the contract;
- Extremely large values at risk of overflow.

You do not need to test every integer. Choose values that represent boundaries and invariants. For complex calculation logic, you can add property-based tests with a fixed seed to reproduce failures.

### 5.2. Testing Value Objects

Value objects can typically be tested standalone:

- Constructor/factory rejects invalid values.
- Two objects with equal values are treated as equal.
- Operations preserve invariants.
- Internal mutable collections are not leaked.

For example, with `Money`, test that addition rejects differing currencies unless the domain defines conversion rules. Never use `double` for monetary calculations; use integer minor units or `BigDecimal` with an explicit scale/rounding policy.

## 6. Good Fixtures Keep Tests Isolated Yet Readable

Fixtures are data prepared for tests. Organize them according to complexity:

| Fixture Approach | When Appropriate | Notes |
| --- | --- | --- |
| Direct constructor/factory | Entity has few fields, test needs only a couple of values | Inputs are immediately visible |
| Small fixture factory | Many tests share the same valid default state | Provide only meaningful defaults |
| Test data builder | Aggregate has many required fields and variations | Builder must produce a valid object by default |
| Object Mother | A few reusable business scenarios with state-expressive names | Avoid one giant factory for all tests |

Small builder example:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.UUID;

final class ReservationBuilder {
    private UUID id = ReservationFixtures.RESERVATION_ID;
    private int quantity = 2;
    private Instant expiresAt = ReservationFixtures.EXPIRES_AT;

    ReservationBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    ReservationBuilder expiringAt(Instant value) {
        expiresAt = value;
        return this;
    }

    Reservation build() {
        return new Reservation(id, quantity, expiresAt);
    }
}
```

Use a builder when it makes tests clearer. If only one test needs a quantity of 0, calling the constructor directly is clearer than creating a builder and chaining multiple methods.

### 6.1. Never Share Mutable Fixtures Across Tests

Avoid keeping a mutable `Reservation` in a `static` field. If one test calls `confirm()`, another test may start with altered state. Keep constants immutable and construct fresh objects for each test. JUnit creates a new test class instance per test by default, but `static` mutable state is still shared.

## 7. Do Not Mock Domain Objects to Test the Domain

Domain tests should invoke real entities and value objects. Mocking an entity usually only verifies mock interactions rather than real invariants or state transitions.

Mocks or fakes belong at boundaries the domain does not own, such as output ports when testing application use cases. Pure domain services can be tested with real inputs and outputs.

| Component | Preferred Testing Approach |
| --- | --- |
| Entity/aggregate | Construct real object, invoke behavior, assert state/outcome |
| Value object | Test validation, equality, and operations |
| Domain service | Test rules with deterministic inputs |
| Pure domain policy | Test branches and boundaries |
| Repository adapter | Integration test against appropriate persistence |
| Use case | Unit test with fake output ports |
| Wiring/framework | Context/integration test in outer layers |

If an entity needs a repository or HTTP client to operate, revisit the design: that behavior likely belongs in a use case or domain service coordinating via ports rather than an entity calling infrastructure.

## 8. Separating Domain Unit Tests from Integration Tests

A database-backed test can be critical, but it tests adapter mapping, transactions, or queries. Do not mix it into the domain unit test group and expect the entire suite to stay fast and run in any environment.

```text
Domain unit tests
  - Entity invariants
  - Value object rules
  - Domain service/policy
  - State transitions
        |
        v
Application unit tests
  - Use case orchestration
  - Port outcomes
        |
        v
Adapter integration tests
  - ORM mapping
  - SQL constraints
  - Provider/API behavior
        |
        v
End-to-end tests
  - Full application wiring
  - User workflows
```

You can organize separate source sets or packages:

```text
src/
  main/java/com/example/booking/domain/
  test/java/com/example/booking/domain/
  test/java/com/example/booking/application/
  integrationTest/java/com/example/booking/adapters/
```

Exact folder names and configurations depend on your build tool. The goal is to run domain tests independently without starting infrastructure.

## 9. Sources of Flaky Tests to Eliminate

| Instability Source | Why It Causes Random Failures | How to Control |
| --- | --- | --- |
| System clock | Results vary with execution time | Pass `Instant` or inject `Clock.fixed()` |
| Default timezone | Machines/CI have different timezones | Choose an explicit zone |
| Default locale | Formatting/parsing depends on machine locale | Use `Locale.ROOT` or required locale |
| Random UUIDs | Hard to reproduce inputs for comparison | Use fixed IDs or seeds |
| Environment/system properties | Developer machines and CI differ in configuration | Pass explicit config in tests; domain never reads env |
| Files outside repository | Paths and contents vary across machines | Fixtures in test sources; dedicated files for integration |
| Live database/API | State changes, network instability | Fakes for unit tests; dedicated environments for integration |
| Sleep/waiting on schedulers | Slow and scheduler-sensitive | Control time via clock/inputs |
| Shared mutable static state | Tests interfere with each other | Create fresh fixtures per test |
| Test execution order | One test silently prepares state for another | Each test arranges its own state completely |

A test may occasionally need to check a locale- or timezone-sensitive parser/serializer. In that case, pass the specific locale or zone as a test input rather than relying on the machine default.

## 10. Property-Based Tests and Table-Driven Tests

For certain invariants, checking many generated inputs can uncover edge cases missed by manual examples. Property-based tests generate inputs via generators; always fix the seed or log the failing seed to reproduce failures.

Example property for reservation: if a quantity is accepted, it is always positive. You can use jqwik or QuickTheories, though these are optional test dependencies; there is no need to add a library if table tests already suffice.

JUnit parameterized tests fit finite boundary cases well:

```java
package com.example.booking.domain;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class ReservationQuantityTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -100})
    void rejectsNonPositiveQuantities(int quantity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Reservation(
                        ReservationFixtures.RESERVATION_ID,
                        quantity,
                        ReservationFixtures.EXPIRES_AT));
    }
}
```

With property-based tests, never use unseeded randomness and never discard failing seeds. If the generation library executes in parallel, ensure generators hold no shared mutable state.

## 11. Keeping the Suite Fast in CI

A straightforward workflow:

1. Run domain unit tests on every build.
2. Run application unit tests independently of databases and networks.
3. Run adapter integration tests in a stage with the required infrastructure.
4. Run end-to-end tests less frequently if they are slow.
5. Monitor suite duration and slow tests, but avoid hard millisecond assertions inside individual domain tests.

Gradle example:

```kotlin
tasks.test {
    useJUnitPlatform()
}

// integrationTest can be a separate source set/task,
// configured only when the project actually has adapter integration tests.
```

Maven example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
```

Surefire runs unit tests according to project naming and configuration. Integration tests are typically configured separately via Failsafe or a dedicated profile. Do not turn a domain test into a Spring context test just to "look like production"; its purpose is to verify domain rules quickly and independently.

## 12. Domain Test Review Checklist

- Does the test unnecessarily boot Spring, a database, network, or filesystem?
- Does each test build its own fixtures and state?
- Does the test read environment variables, system clock, default locale/timezone, or local machine data?
- Does it use `sleep` or wait on a scheduler?
- Are critical boundaries and transitions covered?
- Does the test invoke real entities/value objects rather than mocking domain behavior?
- Does the test assert both the outcome and post-action state?
- Are fixture values valid under default invariants?
- If randomness is used, is a seed available to reproduce failures?
- Are integration tests grouped separately so the domain suite can run standalone?
- Does the test check public behavior rather than private fields or implementation details?

## 13. Practice Exercises

**Exercise A — Making Tests Deterministic:** A test uses the current date to check whether a subscription is still active. Refactor the logic to accept an explicit timestamp and write tests before the deadline, right at the deadline, and after the deadline.

**Exercise B — Isolating Fixtures:** Three tests share a static aggregate and sequentially confirm and cancel it. Explain why the tests depend on each other and replace the shared fixture with a factory creating fresh objects.

**Exercise C — Separating Layers:** A domain test boots Spring and queries a repository to verify a rule forbidding negative quantities. Move validation into the domain and keep the test pure; identify which parts belong in an integration test.

**Exercise D — Environment:** A test formats dates using the default timezone and fails in CI. Rewrite it with an explicitly chosen timezone and explain when a timezone is business data.

**Exercise E — Boundary Testing:** Given a rule that a reservation expires at `expiresAt`, write tests one nanosecond before the deadline, at the exact instant, and one nanosecond after.

**Exercise F — Properties:** Identify three invariants for `Money` or `Quantity` suitable for property-based testing. Choose a fixed seed and describe how failing inputs are recorded.

### Self-Check Questions

1. Why do domain unit tests usually not need a Spring context?
2. How do "fast", "isolated", and "environment-independent" differ?
3. Why should domain tests not call the system clock directly?
4. When should you pass an `Instant` versus inject a `Clock`?
5. Why should tests instantiate real entities instead of mocking them?
6. What responsibilities should a fixture factory have?
7. What risks do shared mutable static fixtures introduce?
8. Why must "not found" be distinguished from database errors?
9. Which tests belong in adapter integration rather than domain unit suites?
10. How can you test timezone/locale behavior without relying on the test runner machine?
11. When using property-based tests, why is a reproducible seed required?
12. How should exact deadline equality be tested?
13. Why should `sleep` never be used to test expiration?
14. Should you put hard assertions requiring every test to finish under a fixed number of milliseconds?
15. What signs indicate a domain model is leaking dependencies on infrastructure?

## 14. Conclusion

**Keeping the domain test suite fast, isolated, and free of environmental data** starts with keeping the domain pure: test entities, value objects, and policies with real objects and deterministic inputs. Pass timestamps into behaviors or inject `Clock` at the application boundary; use explicit IDs, locales, timezones, and fixtures; and construct fresh state for every test.

Domain unit tests require no database, Spring context, or external services. Checks for ORM, transactions, APIs, and wiring belong in separate adapter integration and end-to-end tests. When layers are separated properly and host dependencies are eliminated, the test suite becomes reproducible, fast in CI, and reliable at catching invariant violations without environmental noise.
