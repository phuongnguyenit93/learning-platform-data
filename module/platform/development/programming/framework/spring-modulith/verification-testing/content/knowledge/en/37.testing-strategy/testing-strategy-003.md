# Choosing @ApplicationModuleTest for a Single Module

When a pull request modifies the reservation rules of the `booking` module, the development team needs to know: **"Given the same request, does this module accept or reject accurately, publish the right event, and update internal state?"** Using `@SpringBootTest` to load the entire application can make the check slow, heavily dependent on external infrastructure, and harder to pinpoint which module broke. Conversely, a pure Java unit test might miss that a module bean is not created by Spring or an internal listener is unregistered.

**`@ApplicationModuleTest` is built for that middle ground:** bootstrapping a **Spring test context scoped to an application module boundary**, then using JUnit to verify the selected module's behavior and wiring. This choice is only appropriate when **the subject under protection is truly one module**, not every event-consuming module or full cross-module transactions.

This lesson belongs to the **Choosing a Testing Strategy** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design a Java/JUnit example capable of verifying outcomes, events, state, negative cases, and scope; explain `STANDALONE`, test doubles, `DIRECT_DEPENDENCIES`, conditions for using a database, and limits compared to `ApplicationModules.verify()`. The goal is selecting the right tool based on **required evidence**, not merely knowing where to place an annotation.

> **Rule:** Choose `@ApplicationModuleTest` when you want to verify **beans and behavior executing inside one application module**, benefiting from Spring DI/event/transaction support without needing the whole application. For the invariant "module A must not import internals of module B," keep a separate `ApplicationModules.verify()` test. For the requirement "external consumer has finished," use an integration scope that includes the consumer.

## 1. Conditions for Choosing `@ApplicationModuleTest` over Unit or Full Integration

State the goal as a testable *claim*:

| Claim | Appropriate scope | Why |
| --- | --- | --- |
| `BookingService` returns right result when seat is free or taken | JUnit unit **or** module test | Pure logic is cheaper as unit; if beans/events are needed, pick module test |
| Internal `booking` beans are properly injected by Spring | **`@ApplicationModuleTest`** | Needs a real context within module scope |
| `booking` publishes a `SeatReserved` with stimulus ID | **`@ApplicationModuleTest` + event recorder** | Checks event publishing via Spring |
| A listener **inside booking** reacts properly to an event | **`@ApplicationModuleTest`** if listener and dependencies load | Same-module listener lies inside test scope |
| Listener in `notifications` module sends email | **Integration test with notifications**, not standalone booking | Consumer is not automatically included in bootstrapped module |
| `booking` does not reference types in `payments.internal` | **`ApplicationModules.verify()`** | Checks dependency graph rather than runtime path |
| Reservation commits to booking's database | Module test **with DB** if booking's repo/config are loaded | Single-module boundary can still include persistence |
| HTTP request creates booking and completes email sending | `@SpringBootTest` + matching infrastructure | Multiple modules/layers and external side effects |
| Production p95 latency meets SLO | Dedicated metrics/performance tests | One JUnit module test does not represent production traffic |

Do not equate "one module" with "one bean": a module may contain APIs, services, listeners, repositories, and internal packages. `@ApplicationModuleTest` tests **the module's set of beans**, whereas application modules outside the bootstrap scope are normally not loaded.

### Quick decision questions

1. **Does the assertion need a real Spring container or event publisher?** If not, pure JUnit may suffice.
2. **Does the claim concern only the module owning the behavior?** If yes, `STANDALONE` is a strong starting point.
3. **Does the service depend on beans supplied by another module?** Consider a test double or widen to `DIRECT_DEPENDENCIES` per goal.
4. **Does the side effect live in another consuming module?** Write an integration test for the full flow; do not conclude from a publisher test.
5. **Is the claim static architecture?** Write `verify()`; do not use a test context as the oracle.

## 2. Understanding "One Module" and `BootstrapMode` Accurately

Suppose the application class is `com.example.ticket.TicketApplication`, and module `booking` is the direct subpackage `com.example.ticket.booking`. A test placed in that package determines **the module under test** from the package structure.

```java
package com.example.ticket.booking;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class BookingSmokeTest {

    @Test
    void contextLoads() {
        // Useful for catching bootstrap errors,
        // but does not prove business rules yet.
    }
}
```

**Value:** if Spring fails to instantiate a required bean within test scope, the test context FAILS before the method runs. **Limitation:** an empty method proves nothing about reservation rules, events, or state.

### Three scope-selection modes

| Mode | Bootstrapped application modules | When to use |
| --- | --- | --- |
| `STANDALONE` (commonly used default) | Target module, without automatically adding implementations from dependent modules | When testing internal behavior/wiring and isolating external dependencies |
| `DIRECT_DEPENDENCIES` | Target module **and the modules it directly depends on** | When testing close integration with real dependencies |
| `ALL_DEPENDENCIES` | Target module and **transitive dependency modules** | When deliberately testing a deep dependency chain |

`ALL_DEPENDENCIES` **does not mean the whole application**. A module consuming booking's events does not necessarily lie inside the dependency graph that booking depends on; loading all *dependencies* does not automatically load all *dependents/consumers*.

`STANDALONE` does not mean "the JVM only holds beans from one package": Spring Boot auto-configuration, test configurations, and permitted infrastructure components can still create beans outside the application module. The right mental model is **narrowing application module scope**, not disabling every Spring mechanism.

### Do not widen the mode just to silence a missing-bean error

If a standalone test lacks an external collaborator, first clarify: do we want to **isolate the module** or **test integration with the dependency**?

- Isolation: supply a test double matching the boundary **interface/contract**, or use your version's mock bean mechanism.
- Integration: choose `DIRECT_DEPENDENCIES` and run the dependency's real bean.
- Unsure what the contract is: review the module design and dependency graph before forcing more beans to load.

Changing modes is a decision about **scope of evidence**, not a trick to turn a test green.

## 3. Java Example: A Self-Contained, Observable `booking` Module

Let's use a seat-reservation module without a database or out-of-module listeners in the baseline, so PASS/FAIL cleanly reflects **booking's behavior**.

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingService.java
│   ├── BookingDecision.java
│   ├── BookingQueries.java
│   ├── SeatReserved.java
│   └── internal/
│       └── SeatInventory.java
└── notifications/
    └── ...                         ← optional consumer module, not bootstrapped
                                     in booking STANDALONE
```

`TicketApplication` is the Spring Boot root class:

```java
// src/main/java/com/example/ticket/TicketApplication.java
package com.example.ticket;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class TicketApplication {

    public static void main(String[] args) {
        SpringApplication.run(TicketApplication.class, args);
    }
}
```

### 3.1. Result contract

```java
// booking/BookingDecision.java
package com.example.ticket.booking;

import java.util.Optional;
import java.util.UUID;

public record BookingDecision(
        String seatCode,
        Optional<UUID> reservationId
) {
    public boolean accepted() {
        return reservationId.isPresent();
    }
}
```

In this example, an already-taken seat returns `Optional.empty()`. This is a simple way to keep the result typed and avoid `null` IDs; a production system may need a rejection-reason enum, expiration policy, and reservation token.

### 3.2. State-reading contract for tests

```java
// booking/BookingQueries.java
package com.example.ticket.booking;

import java.util.Optional;
import java.util.UUID;

public interface BookingQueries {
    Optional<UUID> findReservationId(String seatCode);
}
```

Placing the interface in the root package lets tests and consumers observe state **through the module's API**, instead of forcing tests to know internal map structures.

### 3.3. Internal state implementation

```java
// booking/internal/SeatInventory.java
package com.example.ticket.booking.internal;

import com.example.ticket.booking.BookingQueries;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class SeatInventory implements BookingQueries {

    private final ConcurrentMap<String, UUID> reservations =
            new ConcurrentHashMap<>();

    public Optional<UUID> reserveIfFree(String seatCode) {
        UUID candidate = UUID.randomUUID();
        UUID existing = reservations.putIfAbsent(
                seatCode, candidate
        );
        return existing == null
                ? Optional.of(candidate)
                : Optional.empty();
    }

    @Override
    public Optional<UUID> findReservationId(String seatCode) {
        return Optional.ofNullable(
                reservations.get(seatCode)
        );
    }
}
```

`putIfAbsent` guarantees **at most one reservation ID per seat in one map on a single JVM**, even if two threads attempt to reserve simultaneously. This is **not durable transactions or idempotency** across instances. It simply builds a database-free baseline to focus on module tests.

`SeatInventory` is Java `public` because `BookingService` in a different subpackage within the same module needs access; however, it lives under `booking.internal` and must not be referenced by **other application modules**. Java visibility and Spring Modulith module visibility are two distinct layers.

### 3.4. Same-module event

```java
// booking/SeatReserved.java
package com.example.ticket.booking;

import java.util.Objects;
import java.util.UUID;

public record SeatReserved(
        UUID reservationId,
        UUID correlationId,
        String seatCode
) {
    public SeatReserved {
        Objects.requireNonNull(reservationId);
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(seatCode);
    }
}
```

`correlationId` originates from the test stimulus and travels with the event; do not assume it equals `reservationId`.

### 3.5. Use case with state and event

```java
// booking/BookingService.java
package com.example.ticket.booking;

import com.example.ticket.booking.internal.SeatInventory;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class BookingService {

    private final SeatInventory inventory;
    private final ApplicationEventPublisher events;

    public BookingService(
            SeatInventory inventory,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public BookingDecision reserve(
            UUID correlationId,
            String seatCode) {

        Objects.requireNonNull(correlationId, "correlationId");

        if (seatCode == null || seatCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Seat code is required"
            );
        }

        Optional<UUID> id =
                inventory.reserveIfFree(seatCode);

        id.ifPresent(reservationId ->
                events.publishEvent(new SeatReserved(
                        reservationId,
                        correlationId,
                        seatCode
                ))
        );

        return new BookingDecision(seatCode, id);
    }
}
```

**Contract behavior in the example:** the first reservation succeeds and emits **one** `SeatReserved`; reserving the same seat from another request is rejected and **does not emit a success event**; invalid input is rejected before altering state.

**Intentional limitations:** the code has no persistence, transactions, email sending, or publication registry. Only use this test to prove behavior **inside one module's Spring context**. Moving to durable ticketing requires a database, transactions, concurrency/retry semantics, and additional integration tests.

## 4. Primary Test: `@ApplicationModuleTest(STANDALONE)` + Business Assertions

Place the JUnit test directly in `com.example.ticket.booking`. This matters: the test belongs to the **booking module** so the bootstrap mode selects that exact module.

```java
// src/test/java/com/example/ticket/booking/BookingModuleTest.java
package com.example.ticket.booking;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@RecordApplicationEvents
class BookingModuleTest {

    @Autowired
    BookingService booking;

    @Autowired
    BookingQueries queries;

    @Autowired
    ApplicationEvents events;

    @Test
    void firstReservationUpdatesStateAndPublishesOneEvent() {
        String seat = "A-" + UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        BookingDecision result =
                booking.reserve(correlationId, seat);

        assertThat(result.accepted()).isTrue();
        assertThat(result.reservationId()).isPresent();
        assertThat(queries.findReservationId(seat))
                .isEqualTo(result.reservationId());

        var matches = events.stream(SeatReserved.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matches).hasSize(1);
        assertThat(matches.get(0).seatCode()).isEqualTo(seat);
        assertThat(matches.get(0).reservationId())
                .isEqualTo(result.reservationId().orElseThrow());
    }

    @Test
    void sameSeatCannotBeReservedTwice() {
        String seat = "B-" + UUID.randomUUID();
        UUID firstId = UUID.randomUUID();
        UUID secondId = UUID.randomUUID();

        BookingDecision first =
                booking.reserve(firstId, seat);
        BookingDecision second =
                booking.reserve(secondId, seat);

        assertThat(first.accepted()).isTrue();
        assertThat(second.accepted()).isFalse();
        assertThat(second.reservationId()).isEmpty();

        assertThat(queries.findReservationId(seat))
                .isEqualTo(first.reservationId());

        assertThat(events.stream(SeatReserved.class)
                .filter(event ->
                        firstId.equals(event.correlationId()))
                .count()).isEqualTo(1L);

        assertThat(events.stream(SeatReserved.class)
                .filter(event ->
                        secondId.equals(event.correlationId()))
                .count()).isZero();
    }

    @Test
    void invalidSeatDoesNotPublishAnEvent() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                booking.reserve(correlationId, "   "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.stream(SeatReserved.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count()).isZero();
    }
}
```

This is **behavioral and wiring verification for a single application module**:

- Spring must instantiate `BookingService`, `SeatInventory`, and wire `SeatInventory` as `BookingQueries`.
- The first reservation must produce matching state and event.
- A duplicate attempt **does not** generate a second reservation ID or second success event.
- Invalid input must be rejected without emitting an event for the stimulus.

### Why use fresh correlation IDs and seat codes?

`@ApplicationModuleTest` uses Spring Test context, which may **cache the context across tests**. `SeatInventory` is a mutable singleton; reusing constant `"A-10"` across tests could cause an earlier test to occupy the seat, making later tests FAIL depending on execution order.

Using **unique seat codes and correlation IDs** per test isolates stimuli. With a real database, you also need appropriate test fixtures, cleanup, or transaction strategies; UUIDs alone do not replace database isolation in every scenario.

### Conclusions you must not draw

This test **does not** prove the `notifications` module received the event, that a SQL table committed, or that the event was durably stored. `@RecordApplicationEvents` only captures events published in the **Spring Test ApplicationContext**, not the Event Publication Registry.

Nor does it **replace** `ApplicationModules.verify()` across the codebase. Another class illegally importing an external module might not affect any scenario tested here.

## 5. Negative Tests to Know What `@ApplicationModuleTest` Protects

A test that merely PASSES on baseline is not proven strong. Apply controlled changes on a practice branch, then **revert**:

| Mutation | Expectation | Which test catches it? |
| --- | --- | --- |
| Remove `events.publishEvent(...)` | State may be right, yet event contract is broken | `firstReservationUpdatesStateAndPublishesOneEvent` FAILS |
| Replace `ifPresent` with publishing even when seat is taken | Duplicate attempt emits bogus event | `sameSeatCannotBeReservedTwice` FAILS |
| Remove `seatCode.isBlank()` check | Blank input can write state | `invalidSeatDoesNotPublishAnEvent` FAILS on exception |
| Generate a new reservation ID on every call | Same seat gets reserved multiple times | `sameSeatCannotBeReservedTwice` FAILS |
| Emit event with `UUID.randomUUID()` instead of input correlation ID | Event no longer links to stimulus | Tests filtering by correlation ID FAIL |
| Change only `LOG.info(...)` text | Behavioral contract unchanged | Above tests **should still PASS** |
| A class in booking uses another module's internal API | Architecture boundary broken | `verify()` must FAIL; module behavior may PASS |
| Consumer outside booking fails to send notification | Cross-module behavior broken | Integration test needed; standalone test **is inconclusive** |

**Negative tests must target specific assertions.** If removing an event leaves the test PASSING, the test may only be asserting state. If creating a duplicate still PASSES, there may not yet be a two-attempts-same-seat test. That is how you detect **false greens**.

### When an assertion is too broad

The snippet below is weak:

```java
assertThat(events.stream(SeatReserved.class).count())
        .isGreaterThan(0);
```

It can PASS due to an event from another test or stimulus in the same context. A stronger version filters by **the stimulus's own `correlationId`** and verifies `reservationId`/`seatCode`. For async events, you also wait with a timeout instead of reading the recorder immediately.

## 6. When to Use `Scenario` Instead of Immediate Recorder Reads

For **"trigger stimulus and wait for a matching event"** behavior, Spring Modulith provides `org.springframework.modulith.test.Scenario`. Describing it via DSL is often clearer when events do not appear synchronously in the same flow:

```java
// Inside an @ApplicationModuleTest in the booking package.
// Imports: JUnit @Test, UUID, Scenario, AssertJ;
// field BookingService booking is @Autowired.
@Test
void scenarioObservesEventForThisReservation(Scenario scenario) {
    UUID correlationId = UUID.randomUUID();
    String seat = "C-" + UUID.randomUUID();

    scenario.stimulate(() ->
                booking.reserve(correlationId, seat))
            .andWaitForEventOfType(SeatReserved.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event -> {
                assertThat(event.seatCode()).isEqualTo(seat);
                assertThat(event.reservationId()).isNotNull();
            });
}
```

This excerpt assumes `booking` is injected and runs in the same booking context, not as a separate standalone file. Depending on your Spring Modulith version, DSL timeout/wait options may vary; use the exact API from your dependency version.

**What `Scenario` proves:** a `SeatReserved` event carrying the right correlation ID was observed after the stimulus and its payload satisfied assertions. **What it does not prove:** that the `notifications` module's listener sent an email, that the event publication in the registry reached completed, or that a DB transaction committed.

### Which approach to pick when?

| Goal | Choice |
| --- | --- |
| Service emits synchronous event and you want to assert payload | `@RecordApplicationEvents` + `ApplicationEvents` is usually simpler |
| Want to express stimulus → event and wait on condition | `Scenario` expresses it clearly |
| Want to confirm a **same-module** listener updated state | Poll/query the module's state API with a timeout if async |
| Want to confirm **another** module handled the event | Integration test with consumer bootstrapped |
| Want to confirm post-commit transaction/database state | Dedicated database/transaction test, not just waiting for event type |

Never use a fixed `Thread.sleep(...)` and assume the listener completed. Wait on an **observable state** with a finite timeout.

## 7. If the Module Needs a Collaborator in Another Module: Stub or Widen Bootstrap?

The current booking example is self-contained. In a real system, `BookingService` might need a `SeatAvailability` interface owned by the `inventory` module.

Consider a design variant using this contract:

```java
// inventory/SeatAvailability.java
package com.example.ticket.inventory;

public interface SeatAvailability {
    boolean mayReserve(String seatCode);
}
```

And `booking` is permitted to depend on inventory's **default API**:

```java
// booking/package-info.java — variant, not applied to baseline
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.ticket.booking;
```

**This is a variant of the application in section 3:** internal `SeatInventory` logic must be updated to consult `SeatAvailability` in `BookingService`. Do not paste this snippet verbatim into the baseline without updating constructor and logic. It illustrates having an **external module dependency** and the corresponding scope decision.

### Option A — `STANDALONE` with a contract test double

When the claim is "booking enforces its rules when inventory returns result X," supply a test bean:

```java
// Configuration excerpt inside the variant's BookingModuleTest.
import com.example.ticket.inventory.SeatAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;

@Import(BookingModuleTest.InventoryStub.class)
@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class BookingModuleTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class InventoryStub {

        @Bean
        SeatAvailability seatAvailability() {
            return seat -> !"BLOCKED-1".equals(seat);
        }
    }

    // Tests calling the variant's BookingService.
}
```

`@TestConfiguration` and `@Import` supply a **test-only bean** to the context without bootstrapping inventory's implementation. This isolates booking for testing, yet **does not prove real integration with inventory**.

Avoid having multiple indistinguishable beans of the same type if auto-configuration also creates a `SeatAvailability`; handle that with proper qualifiers/test configuration rather than arbitrarily altering production logic.

### Option B — `DIRECT_DEPENDENCIES` using the real bean

When the goal is "booking truly collaborates with the inventory module and wiring is valid," choose:

```java
package com.example.ticket.booking;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class BookingInventoryIntegrationTest {

    @Test
    void startsBookingAndInventoryModules() {
        // Call real BookingService and assert results
        // with the real SeatAvailability contract.
    }
}
```

This is a **module integration test**, even though it still uses `@ApplicationModuleTest`. Use it only when the inventory implementation, infrastructure, and test data are ready. An empty method proves bootstrap only, not behavior; in a real test you must add assertions.

### Practical decision table

| If you need to know… | Choose |
| --- | --- |
| Booking handles things right when inventory rejects | `STANDALONE` + stub/mock at the contract |
| Real inventory bean is injected and collaborates properly | `DIRECT_DEPENDENCIES` |
| A deep transitive dependency chain works | `ALL_DEPENDENCIES` when scope is justified |
| Multiple consumers (not dependencies of booking) run together | `@SpringBootTest`/integration context including consumers |
| Whether booking illegally depends on `inventory.internal` | Separate `ApplicationModules.verify()` |

## 8. Database and Transactions Can Still Be Tested Within *One* Module

`@ApplicationModuleTest` **does not mean "no database allowed."** If the booking module owns repositories/entities and the claim is "reservation persists to DB," a module test with required persistence infrastructure is valid.

However, the baseline `ConcurrentHashMap` must be replaced by **real repositories and transactional services**. Example sketch of a test for a JPA variant:

```java
// Part of an @ApplicationModuleTest for the booking module
// after implementing booking repository + DB schema.
@Autowired
BookingService booking;

@Autowired
BookingQueries queries;

@Test
void reservationCanBeReadAfterServiceCommits() {
    UUID correlationId = UUID.randomUUID();
    String seat = "DB-" + UUID.randomUUID();

    BookingDecision result =
            booking.reserve(correlationId, seat);

    assertThat(result.accepted()).isTrue();
    assertThat(queries.findReservationId(seat))
            .isEqualTo(result.reservationId());
}
```

In the **persistence variant**, `BookingService.reserve()` must execute through a **Spring transactional proxy**, update the DB, and commit before the test reads back from another transaction/appropriate read boundary. The test requires a datasource, migrations/schema, repository, and test profile. The snippet above **does not prove commit by itself** if `BookingQueries` still reads from an in-memory map; the implementation must genuinely move to JPA/JDBC.

### The `@Transactional` pitfall at test class level

In Spring Test, a test annotated with `@Transactional` typically runs inside a test-managed transaction that rolls back at the end. If a listener must run `AFTER_COMMIT`, keeping the test transaction open can prevent the listener from **ever running before assertions execute**.

Therefore, for tests requiring real commits:

- Do not annotate the test with `@Transactional` out of habit.
- Call services through a Spring proxy with clear transaction boundaries.
- If test transaction control is needed, use `TestTransaction` or `TransactionTemplate` deliberately.
- Inspect post-commit state, not solely whether the recorder captured an event.

### When is a single-module test no longer sufficient?

If the acceptance criterion is "`notifications` receives `SeatReserved` and sends an email after commit," `@ApplicationModuleTest(STANDALONE)` on booking **does not automatically load notifications**. You need an integration test covering producer + consumer + relevant infrastructure. `Scenario` waiting on booking's event also **does not guarantee** an out-of-module listener completed.

## 9. Diagnosing FAILs: Missing Bean, Wrong State, or Wrong Scope?

When an `@ApplicationModuleTest` FAILS, first determine **whether the FAIL happens before or inside the test method**:

| Symptom | Likely cause | Action to take |
| --- | --- | --- |
| Context fails to start, `UnsatisfiedDependencyException` | Collaborator bean excluded from standalone scope | Supply a contract test double or switch mode per goal |
| Multiple beans of same interface | Test config collides with real implementation | Check qualifiers, configs, and bean scopes |
| Service injects fine, wrong result | Business rule or fixture bug | Assert inputs/expected outputs and inspect branches |
| Event count = 0 | Publisher omitted, wrong predicate, or exception before publish | Check stimulus, correlation ID, and event type |
| First test PASSES, next test FAILS | Mutable state + context cache / test order | Use unique data or controlled cleanup |
| `Scenario` waits indefinitely for event | Event never arrives or predicate mismatches | Check publish/transaction; do not raise timeout blindly |
| Out-of-module consumer never runs | Not in bootstrap scope | Use an integration test including the consumer |
| DB test misses `AFTER_COMMIT` listener | Test transaction rolled back or uncommitted | Inspect transaction boundaries |
| `@SpringBootTest` PASSES while standalone FAILS | Full context adds the isolated dependency | Re-verify claim scope; do not assume standalone is broken |
| Module test PASSES despite importing another module's internal | Behavioral test does not enforce architecture rules | Run `ApplicationModules.verify()` |

### Why is "contextLoads" alone insufficient?

When a method has no assertions, PASS mainly confirms **bean wiring and bootstrap** for the chosen configuration. That helps, yet it is weaker than a real test: calling `reserve` must return the right decision, update state, and emit the right event.

Never escalate `BootstrapMode` to `ALL_DEPENDENCIES` just to clear a missing-bean error. Doing so drags extra integration/infrastructure into the test, slowing it down and obscuring which module broke.

### What to record on timeouts

Logging `correlationId`, test class/mode, exceptions, and stimulus/event timestamps helps investigation. However, **never turn a log line into a business assertion**; keep assertions on results, events, or DB state. Thread dumps/executor metrics are **diagnostics**, not contract replacements.

## 10. Integrating Single-Module Strategy into CI Without "False Greens"

A solid Spring Modulith quality gate separates kinds of evidence:

| Gate | Responsibility | Primary check |
| --- | --- | --- |
| **Architecture** | Prevent invalid cross-module dependencies | `ApplicationModules.of(...).verify()` |
| **Module behavior** | Protect booking logic and bean wiring | `@ApplicationModuleTest` + assertions |
| **Event contract** | Protect `SeatReserved` ID/payload | `ApplicationEvents` or `Scenario` |
| **Persistence** | Protect transaction/schema if present | Module test + DB or integration suite |
| **Cross-module integration** | Protect consumers outside booking | `@SpringBootTest`/integration |
| **Operational** | Diagnose latency, retries, backlog | Logs/metrics/traces, not JUnit alone |

With Gradle/JUnit 5:

```bash
./gradlew test
```

With configured Maven/Surefire:

```bash
mvn -B test
```

Never assume one `test` command covers integration tests placed in `integrationTest` or Maven Failsafe. You must invoke **the exact suites defined by the project**.

### GitHub Actions example

```yaml
name: Modulith booking module verification

on:
  pull_request:

jobs:
  module-gate:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Architecture and module contract tests
        run: bash ./gradlew --no-daemon test

      # Enable when project has integrationTest task and DB infrastructure:
      # - name: Cross-module and database integration tests
      #   run: bash ./gradlew --no-daemon integrationTest

      - name: Save test reports on failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-module-test-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative workflow**, not executed in the assigned workspace. It requires compatible JDK/Spring Boot/Spring Modulith versions, a Gradle wrapper, dependencies, and proper test source sets. CI genuinely blocks merges only when the repository requires the `module-gate` job to pass via rulesets/branch protection.

### Which assertion determines PASS/FAIL?

**Right:** `BookingModuleTest` fails when an event is dropped or state is wrong, JUnit/Gradle returns a non-zero exit code, and the CI job FAILS.

**Wrong:** simply grepping `"Seat reserved"` or `"BUILD SUCCESSFUL"` in logs. A log message does not prove the contract held; preserve logs/JUnit reports to diagnose root causes after an assertion fails.

## 11. Hands-On Exercise and Completion Criteria

### Scenario

The team is refactoring the `booking` module and will soon add `notifications`. You need to design tests narrow enough to catch booking regressions without running the entire system on every condition tweak, while knowing when to widen test scope.

### Steps

1. Create the `TicketApplication` and `booking` module structure from section 3; implement `SeatInventory` in the `internal` package.
2. Implement `BookingService.reserve()`: first attempt accepts and publishes `SeatReserved`; subsequent attempts for the same seat are rejected.
3. Create `@ApplicationModuleTest(mode = STANDALONE)` in the `booking` package, injecting the service and `BookingQueries`.
4. Add `@RecordApplicationEvents` and verify event type, correlation ID, reservation ID, and seat code.
5. Test three paths: success, duplicate seat reservation, and blank input. Use unique seat codes to avoid order dependence.
6. Write a `Scenario` version waiting for `SeatReserved` with matching correlation ID; explain why an observed event **differs** from an external consumer finishing.
7. Intentionally remove the publish call; verify the event test **FAILS** while the state test may still PASS.
8. Intentionally let duplicate reservations return a new ID; verify the duplicate-prevention test **FAILS**.
9. Add a `SeatAvailability` contract in an `inventory` module as a variant; pick `STANDALONE` + `@TestConfiguration` stub when testing booking alone.
10. Switch to `DIRECT_DEPENDENCIES` when the goal is verifying the real `inventory` bean; verify context and behavioral assertions, not an empty method.
11. If moving reservations to JPA, add a DB module test with real commits. If testing `notifications` listeners, create an integration test containing the consumer.
12. Run `ApplicationModules.verify()` separately to guard module boundaries; never treat behavior tests as a replacement for static rules.
13. Add test suites to CI, retain JUnit reports, verify required status checks, and revert all mutations before merging.

### Acceptance matrix

| Intentional change | Booking module test | Architecture test | Cross-module test |
| --- | --- | --- | --- |
| Valid baseline | **PASS** | PASS if model valid | Not required for single-module claim |
| Omit emitting `SeatReserved` | **FAIL** on event assertion | May PASS | May FAIL if consumer depends on event |
| Allow double-booking same seat | **FAIL** on behavior/state | May PASS | May FAIL |
| Alter event correlation ID | **FAIL** on predicate | May PASS | May FAIL |
| Missing internal `SeatInventory` bean | **FAIL bootstrap** | May PASS | May FAIL |
| Dependency on `inventory` without bean in `STANDALONE` | FAILS bootstrap until stub provided | May PASS if dependency valid | Other modes may PASS |
| Booking illegally imports `inventory.internal` | Behavior may PASS | **FAIL** if caught by verifier | May PASS |
| Notifications listener disabled | May PASS | May PASS | **FAIL** if notifications verified |
| DB rollback after event publish | Recorder may still see event | May PASS | **FAIL** if asserting committed state |

Outcomes reflect **learning expectations**, not executed test runs.

### Self-assessment questions

**1. Why use `@ApplicationModuleTest` instead of `@SpringBootTest` for booking reservation rules?** Because the claim is scoped to a single module; module tests retain Spring wiring/events without loading every external consumer and infrastructure piece.

**2. Does `STANDALONE` mean "no auto-configuration"?** No. It limits the scope of application modules; Spring Boot/test infrastructure can still provide beans.

**3. Why is a reservation test asserting only `accepted()` insufficient?** The event could be missing or state inconsistent. If the claim includes publication or side effects, assert them explicitly.

**4. Does `@RecordApplicationEvents` prove the email was sent?** No. It proves the event was published in the test context; the notifications module is not bootstrapped by default.

**5. When is `DIRECT_DEPENDENCIES` needed?** When verifying collaboration with a real direct-dependency module instead of stubbing at the boundary.

**6. Can a module test hit a DB?** Yes, if the module owns persistence and test infrastructure is configured; proper transaction boundaries are needed to verify commits.

**7. What if booking imports another module's internals yet all test methods PASS?** Run `ApplicationModules.verify()` to inspect static dependencies rather than relying on behavior tests.

### Key Takeaways

**Choose `@ApplicationModuleTest` when protecting the behavior and bean wiring of a single Spring Modulith application module.** Start with `STANDALONE`, place tests in the module's package, inject module APIs, and assert **results, events, and state** with isolated test data. Use `ApplicationEvents` or `Scenario` for event contracts, pick test doubles when external collaborators are just mocked inputs, and expand to `DIRECT_DEPENDENCIES` when real wiring is the goal. When databases, post-commit transactions, or consumers in other modules are involved, add appropriately scoped integration tests; for dependency rules, keep `ApplicationModules.verify()` separate. A test context booting cleanly is not enough — **assertions must FAIL when behavior breaks**.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
