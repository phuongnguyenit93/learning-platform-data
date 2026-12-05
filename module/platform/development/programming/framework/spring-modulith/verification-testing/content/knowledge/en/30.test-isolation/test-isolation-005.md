# Isolating Clocks, Randomness, and Identifiers in Spring Modulith Testing

## 1. Why Do These Three Sources of Nondeterminism Make Tests Unreliable?

A module test may use `@ApplicationModuleTest` properly, prepare a clean database, and avoid sharing executors, yet still fail randomly due to three factors:

- **Clock:** the time at which a test runs affects deadlines, expiration windows, retry schedules, TTLs, date codes, and time invariants.
- **Random:** test data, branch selection, backoff durations, or reference codes vary across runs.
- **Identifier:** aggregate, event, transaction, or correlation IDs are reused or generated inconsistently, causing tests to read the wrong state or message.

For example, an order has a 15-minute payment window. If a test calls `Instant.now()` when creating the order, calls it again when sending the event, and then lets an async listener process it, the outcome can vary depending on when CI runs and scheduling latency. If tests share one `orderId` across all scenarios, a `PAID` state from a prior test can make the current test pass **before the listener is even invoked**.

**Isolating clocks, randomness, and identifiers** is not about trying to mirror production line-for-line everywhere. The goal is to make **business preconditions deterministic, failures reproducible, and independent scenarios free from data collisions**.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit focuses on verifying boundaries with `ApplicationModules` and module dependency rules, practicing `@ApplicationModuleTest`, events, databases, integration testing, and CI quality gates to prevent invalid dependencies as well as regressions.

After this lesson, you can:

1. Inject `java.time.Clock` into business logic via dependency injection and write fixed-time tests.
2. Separate **business time** from **real wall-clock time used for polling/timeouts** in `Scenario`.
3. Use random seeds to reproduce inputs without letting a mutable generator leak state between tests.
4. Design ID generators and correlation IDs that protect data independence.
5. Distinguish aggregate IDs, logical event IDs, idempotency keys, and infrastructure publication IDs.
6. Check interactions with transactions, JPA auditing, database timestamps, async executors, and message brokers.
7. Combine these tests with `ApplicationModules.verify()` and CI quality gates.

## 2. What Exactly Needs Isolation?

| Source | Example | How Does It Break Tests? | Test Design |
| --- | --- | --- | --- |
| JVM clock | `Instant.now()`, `LocalDate.now()` | Crosses midnight; misses deadlines when CI is slow | Inject `Clock`, fix time and zone |
| DB clock | `CURRENT_TIMESTAMP`, default timestamps | Differs from JVM clock or DB timezone | Partition test scope, control/verify timestamp source |
| Random in services | `RandomGenerator.nextInt()` | Cannot reproduce bug-triggering inputs | Local seed, log seed on failure |
| Shared random bean | Singleton `Random`/`SplittableRandom` | Tests consume from the same pseudo-random stream | One generator or factory per scenario |
| Aggregate ID | `orderId`, `reservationId` | Reads/writes leftover data from prior tests | Independent ID per scenario |
| Event ID | `eventId` | Miscounts events, confuses replays | One logical event ID, preserved across retries |
| Idempotency key | `transactionId` | Duplicate side effects or collisions | Unique key per business contract |
| Consumer correlation | headers, trace/correlation ID | Test picks up another scenario's messages | Carry ID across events, brokers, and queries |
| Timeout deadline | `Duration.ofSeconds(...)` | Test hangs or turns flaky | Finite timeout based on real advancing clock |

**Do not equate "deterministic" with "always the exact same ID."** Inside a single test, a given ID may be fixed for readable assertions; however, across tests sharing a database, **duplicate IDs** cause cross-contamination. You can generate a fresh ID per scenario while having every comparison use the exact ID returned by the fixture.

## 3. Injecting `Clock` into Business Logic

A direct call:

```java
if (Instant.now().isAfter(order.paymentDeadline())) {
    throw new PaymentWindowExpiredException();
}
```

couples business logic to the real system clock. When testing near the expiration boundary, just a few milliseconds of slowness on CI can flip the condition.

Replace it with a `Clock` dependency:

```java
package com.example.shop.orders.internal;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Service;

@Service
class PaymentWindowPolicy {

    private final Clock clock;

    PaymentWindowPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean canCapture(Instant deadline) {
        Instant now = clock.instant();
        return !now.isAfter(deadline); // allowed right at the deadline
    }
}
```

The meaning of the condition is explicit: `now <= deadline` is permitted. Another application might choose `now < deadline`; tests must reflect the **actual contract**, never guess the comparison operator.

### 3.1. Clock Bean in Production

```java
package com.example.shop;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

The production clock uses the UTC zone, yet remains a live clock. Injecting a shared clock lets multiple services follow the same **time-sourcing rule**; if a consistent snapshot is needed across a whole workflow, capture `Instant` once and pass it into the relevant functions instead of calling `clock.instant()` separately everywhere.

### 3.2. Fixing Time with `Clock.fixed(...)`

In a module test, use a test configuration:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedTimeTestConfiguration {

    static final Instant FIXED_INSTANT =
            Instant.parse("2026-03-01T10:00:00Z");

    @Bean
    @Primary
    Clock fixedApplicationClock() {
        return Clock.fixed(FIXED_INSTANT, ZoneOffset.UTC);
    }
}
```

`@Primary` selects the test clock when the context also contains the production clock; tests should check whether the application uses `@Qualifier` or custom bean overrides where `@Primary` might not suffice. This configuration is an example for Spring Boot/Spring Framework with compatible dependencies, not a mandatory Spring Modulith API.

A `Clock.fixed(...)` bean is **immutable** and safe to reuse through the Spring TestContext cache, provided tests do not expect each method to have a different time.

### 3.3. Pure Java Unit Tests for Deadline Boundaries

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class PaymentWindowPolicyTests {

    private static final Instant DEADLINE =
            Instant.parse("2026-03-01T10:00:00Z");

    private PaymentWindowPolicy policyAt(Instant at) {
        Clock clock = Clock.fixed(at, ZoneOffset.UTC);
        return new PaymentWindowPolicy(clock);
    }

    @Test
    void allowsPaymentBeforeDeadline() {
        assertThat(policyAt(DEADLINE.minusNanos(1))
                .canCapture(DEADLINE)).isTrue();
    }

    @Test
    void allowsPaymentExactlyAtDeadline() {
        assertThat(policyAt(DEADLINE)
                .canCapture(DEADLINE)).isTrue();
    }

    @Test
    void rejectsPaymentAfterDeadline() {
        assertThat(policyAt(DEADLINE.plusNanos(1))
                .canCapture(DEADLINE)).isFalse();
    }
}
```

This is a **unit test with no Spring context**, very fast and highly reproducible. Test negative/positive/equality boundaries at the **precision the system actually persists and compares**: if the database or API only stores milliseconds, nanosecond-level database tests may not reflect production data.

## 4. Distinguishing `Instant`, Timezones, and Date/Time Representation

Fixing `Clock` is not enough if code persists `LocalDateTime` without defining a zone. Different types serve different roles:

| Type | Best Suited For | Notes in Tests |
| --- | --- | --- |
| `Instant` | Absolute point in time for comparing deadlines, event timestamps | Carries no display timezone; convenient for cross-module contracts |
| `ZonedDateTime` | Calendars/date-times tied to a region with DST rules | Must specify `ZoneId` and DST cases |
| `OffsetDateTime` | Point in time with a fixed offset | An offset does not replace full regional timezone rules |
| `LocalDateTime` | Local date-time without a zone | Does not uniquely represent an instant by itself |
| `LocalDate` | Date-based business rules | Must clarify which zone defines the calendar date |

For example, two calls:

```java
LocalDate todayUTC = LocalDate.now(Clock.systemUTC());
LocalDate todayHcm = LocalDate.now(
        Clock.system(ZoneId.of("Asia/Ho_Chi_Minh")));
```

can produce **two different dates** near the day boundary. In tests, fix an `Instant` and apply the business `ZoneId`; do not mutate the global JVM default timezone without an isolation mechanism.

### 4.1. Intentionally Testing Day Rollovers and DST

For local calendars, include test cases for:

- Just before and just after 00:00 in the business timezone.
- End of month and start of month.
- Leap years if data includes Feb 29.
- Overlapping/non-existent hours in DST regions, if applicable.
- Timestamps right near deadlines and precision truncation when persisting to the DB.

Never treat the CI machine's timezone as an implicit precondition. If an application calls `LocalDate.now()` without passing a clock, a test changing JVM-wide `user.timezone` can affect other tests running in parallel; prefer injecting clocks and zones in business APIs.

## 5. When Time Must Advance: `Clock.offset` and Adjustable Clocks

`Clock.fixed(...)` works for tests needing only a single point in time. To test behavior as time advances within the same scenario, there are two options.

### 5.1. Use a Fresh Clock per Check

```java
Clock before = Clock.fixed(
        Instant.parse("2026-03-01T09:59:59Z"),
        ZoneOffset.UTC);

Clock after = Clock.fixed(
        Instant.parse("2026-03-01T10:00:01Z"),
        ZoneOffset.UTC);
```

Instead of mutating a Spring bean, unit tests can instantiate two copies of a service with two different clocks. This keeps tests independent and fits many domain tests.

`Clock.offset(baseClock, duration)` can also build a clock with a fixed offset. However, **an offset over a live system clock still ticks in real time**, rather than being frozen. For deterministic tests, use a `Clock.fixed(...)` base.

### 5.2. Test-Only Adjustable Clock

When an integration scenario needs to "advance past a deadline" without restarting the context, you can build a controllable test clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {

    private final ZoneId zone;
    private final AtomicReference<Instant> instant;

    AdjustableClock(Instant initial, ZoneId zone) {
        this.zone = Objects.requireNonNull(zone);
        this.instant = new AtomicReference<>(
                Objects.requireNonNull(initial));
    }

    void advanceTo(Instant next) {
        instant.set(Objects.requireNonNull(next));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        AdjustableClock copy = new AdjustableClock(
                instant(), Objects.requireNonNull(newZone));
        return copy;
    }

    @Override
    public Instant instant() {
        return instant.get();
    }
}
```

This is an **illustrative test-support class**, not built into Spring or Spring Modulith. `AtomicReference` prevents torn reads/writes across threads, but **does not automatically provide isolation between test methods**.

**Warning about singleton beans:** if `AdjustableClock` is registered as a Spring singleton and two tests reuse the same context, test A calling `advanceTo(...)` changes time for test B. Avoid sharing a mutable clock across parallel tests; if needed, separate scope/context or reset at a synchronization checkpoint after no workers are still using it.

### 5.3. Advancing Business Time Does Not Automatically Trigger Scheduled Tasks

When `advanceTo(...)` is called, objects reading that clock observe the new time. However, this **does not force** Spring's scheduler, Quartz, Kafka retries, or OS timers to immediately fire tasks scheduled on their own clocks/triggers.

For testing expiration with a scheduler:

1. Unit-test the expiration policy with a fake clock.
2. In a module test, call the **overdue-check use case** under a controlled clock if that behavior is validly exposed.
3. Write a separate scheduler integration test to verify real cron/triggers and dispatching.
4. If comprehensive virtual time is needed, use specialized tooling supported by the scheduler/reactive framework; do not assume `Clock.fixed` controls all timers.

## 6. Separating the **Business Clock** from the **Timeout Clock**

A subtle mistake is letting the test's polling loop measure elapsed wait time using the same frozen `Clock.fixed(...)`. If the timeout algorithm depended on that clock and time never advanced, the termination condition might never trigger.

Spring Modulith's `Scenario` provides state-waiting mechanisms with finite timeouts. In tests:

- Inject the fake clock into **business services** to control deadlines, expirations, and event timestamps.
- Let the test's polling/timeout mechanism use a **real advancing time source** per the library's implementation.
- Pick a small but justified timeout based on commit, async executor, and read-model latency.
- Do not use `Thread.sleep(...)` to simulate "business time has elapsed."
- Do not write a state-polling supplier that advances the clock or republishes events on every poll attempt.

Conceptual example:

```text
Business Clock: 2026-03-01T10:00:00Z (fixed)
    -> listener decides whether the order is still within or past deadline.

Wait timeout: 8 real seconds
    -> test is allowed to wait for listener and DB commit.
    -> if target state does not appear, test fails in bounded time.
```

These are two distinct concepts of time. *Freezing the business clock* never means letting a test wait indefinitely.

## 7. Randomness: Distinguishing Test Data from Security and Identity

Pseudo-random sources are often used to generate quantities, mock SKUs, probabilities, backoffs, coupon codes, or IDs. These purposes are not equivalent:

| Purpose | What to Use in Tests? | Caution |
| --- | --- | --- |
| Generate varied yet reproducible data | `RandomGenerator`/`SplittableRandom` with logged seed | Isolate generator per scenario |
| Randomly pick failure branches in tests | Use case tables/parameterized tests first; random only if truly helpful | Do not let randomness make pass/fail ambiguous |
| Generate independent aggregate IDs | Fresh UUID or test-scoped ID generator | Uniqueness across scenarios matters more than fixed pseudo-random sequences |
| Test backoff jitter | Pass a controllable random source or jitter function | Do not sleep for real jitter durations in unit tests |
| Generate secret keys/security tokens | CSPRNG like `SecureRandom` in production | **Never** use predictable seeds in production |

Java 17+ provides `java.util.random.RandomGenerator`. Example of a test case using a local generator:

```java
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;

@Test
void handlesGeneratedQuantities() {
    long seed = 20260301L;
    RandomGenerator random = new SplittableRandom(seed);

    int quantity = 1 + random.nextInt(10); // 1..10
    assertThat(quantity).isBetween(1, 10);
}
```

The example above only verifies numeric bounds; a better test uses the generated quantity to exercise a real business invariant. Do not use randomness if a fixed scenario table already covers all important branches.

### 7.1. A Seed Aids Reproducibility, Not Isolation

```java
static final Random shared = new Random(42L);
```

A shared mutable RNG mutates state after every call. Test A drawing one extra random number shifts the sequence seen by test B. Under parallel runs, draw ordering becomes even less predictable.

**Better:** instantiate a fresh generator inside each test or fixture invocation; log the seed and input on test failure. If a test generator is injected via a Spring singleton, design a **factory** returning a dedicated generator per scenario rather than sharing one mutable object across all methods.

### 7.2. Property-Based and Fuzz Testing

In property-based tests, random inputs explore many scenarios; test frameworks typically supply seeds, shrinking, and rerun support. When a failure is found:

1. Preserve the failing seed/input in the test report.
2. Use the framework to shrink the test case if supported.
3. Add a fixed regression test for the violated invariant.
4. Never mask a bug by changing seeds until the build turns "green."

Do not confuse a high volume of random inputs with good integration testing: database transactions, listeners, consumer groups, or timeouts can still introduce nondeterminism even with a fixed seed.

### 7.3. Backoff Jitter in Event-Driven Modules

If a retry policy uses jitter, separate **delay calculation** from **waiting**.

```java
import java.time.Duration;
import java.util.random.RandomGenerator;

final class RetryDelayPolicy {
    private final RandomGenerator random;

    RetryDelayPolicy(RandomGenerator random) {
        this.random = random;
    }

    Duration nextDelay() {
        int millis = 100 + random.nextInt(101); // 100..200
        return Duration.ofMillis(millis);
    }
}
```

Unit tests use an independently seeded RNG to verify delay bounds or a fake generator returning fixed values. However, retry integration tests must still verify scheduler/ack/offset and idempotency separately; never assume a correctly calculated delay proves retries actually executed.

## 8. Identifiers: Should They Be Controlled or Generated Fresh?

An identifier carries multiple responsibilities. This table helps avoid confusion:

| ID | What Does It Identify? | Rule Across Scenarios | Rule on Retry |
| --- | --- | --- | --- |
| `orderId` | A specific order aggregate | One fresh order per scenario | Keep unchanged when the event targets the same order |
| `eventId` | A logical event | Fresh ID for a new event | **Keep unchanged** when replaying the same logical event |
| `transactionId` | A business/capture transaction | Avoid collisions across independent transactions | Keep unchanged to detect duplicate processing of the same capture |
| `correlationId` | A workflow or trace | Distinct correlation per test workflow | Can remain constant across steps of the same workflow |
| Registry publication ID | A publication record targeting a listener | Provider-generated/managed | Do not assume equal to `eventId` |
| Kafka key / Rabbit routing key | Message routing | Per transport contract | Not synonymous with unique event ID |

**Never use a timestamp as a unique ID.** Two events can be created within the same millisecond, especially when the clock is fixed. If code computes `"ORDER-" + clock.instant().toEpochMilli()`, every scenario sharing that frozen clock generates the exact same ID and hits unique constraints or reads the wrong aggregate.

### 8.1. Production ID Generator

A small contract decouples business logic from ID generation mechanics:

```java
// File: com/example/shop/orders/OrderIdGenerator.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderIdGenerator {
    UUID newId();
}
```

```java
// File: com/example/shop/orders/internal/RandomOrderIdGenerator.java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.stereotype.Component;
import com.example.shop.orders.OrderIdGenerator;

@Component
class RandomOrderIdGenerator implements OrderIdGenerator {
    @Override
    public UUID newId() {
        return UUID.randomUUID();
    }
}
```

Whether an ID generator should be a public interface depends on ownership: if only the `orders` module uses it, the interface can stay internal to the module rather than on the public API surface. Here it is placed in the module root package solely to clarify the contract in the example.

### 8.2. Deterministic Generator in Unit Tests

A test can dispense known IDs in sequence:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.UUID;

final class SequenceOrderIdGenerator implements OrderIdGenerator {

    private final Queue<UUID> ids;

    SequenceOrderIdGenerator(UUID... values) {
        this.ids = new ArrayDeque<>();
        for (UUID value : values) {
            ids.add(value);
        }
    }

    @Override
    public UUID newId() {
        UUID next = ids.poll();
        if (next == null) {
            throw new IllegalStateException(
                    "No more test identifiers available");
        }
        return next;
    }
}
```

Create **a fresh generator instance per unit test**. `ArrayDeque` is not thread-safe; this example is for sequential tests. If a service generates IDs across multiple threads, use a thread-safe generator or scope-isolated injection.

### 8.3. When to Use Fresh UUIDs in Integration Tests?

A test using a **shared database/broker** generally benefits from generating fresh IDs per scenario:

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
String transactionId = "CAPTURE-" + eventId;
```

Fresh IDs reduce data contention, while reproducibility is achieved by:

- Fixtures creating baselines from deterministic parameters.
- The test capturing generated IDs and using them **consistently** across stimulus, queries, and assertions.
- Logging correlation IDs on failure.
- Not relying on IDs having identical values across runs.
- Replaying the exact failing inputs/test IDs in an appropriately isolated environment when reproducing a specific bug.

Random UUIDs are not absolute proof against collisions; database unique constraints remain the final guardrail. Furthermore, a fresh ID cannot isolate tests if they still contend over the same SKU, account, or topic/consumer group.

## 9. Event Replay: Fixing IDs at the Right Scope

An **idempotency** test intentionally republishes the exact same logical event:

```java
PaymentCaptured event = new PaymentCaptured(
        eventId, orderId, transactionId, capturedAt);

// First attempt: normal processing.
publisher.publishEvent(event);

// Second attempt: replay the same logical event, do not create a new eventId.
publisher.publishEvent(event);
```

`PaymentCaptured`, `publisher`, and variables are illustrative. To verify at-least-once delivery, you need a **synchronization point for both processing passes**: if the order is already `PAID` after the first pass, asserting immediately after the second publish can pass before the second listener run finishes.

If the test is simulating **two independent business captures**, generate fresh event/transaction IDs per contract; reusing IDs turns the test into an unintended duplicate test.

### 9.1. Identifiers for the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications for configured listener targets. One event can have multiple publications corresponding to different listeners. Consequently, registry tests must not assume:

```text
eventId == publicationRowId
or
one event always spawns exactly one publication
```

When testing the registry, filter by logical event/correlation **and** target identifier, while accounting for completed-publication retention under your provider. Fixed clocks/IDs on business events do not mean the registry uses those exact IDs as primary keys.

## 10. An `@ApplicationModuleTest` Scenario with Isolated Clock and IDs

Suppose the `payments` module publishes `PaymentCaptured`; the `orders` module owns order payment status and handles the event. Business requirement:

> A valid capture before the payment deadline must transition the order from `AWAITING_PAYMENT` to `PAID`. Processing time is compared against the deadline using the `orders` module's clock. The outcome must reference the exact event and transaction.

The following types are **defined by the example application** (each `public` declaration in its own Java file).

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String transactionId) {}
```

```java
// File: com/example/shop/orders/OrderPaymentStatus.java
package com.example.shop.orders;

public enum OrderPaymentStatus {
    AWAITING_PAYMENT, PAID, EXPIRED
}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderPaymentStatus status,
        Instant deadline,
        Instant paidAt,
        UUID capturedEventId,
        String transactionId) {

    public boolean completedFor(
            UUID expectedEventId, String expectedTransactionId) {
        return status == OrderPaymentStatus.PAID
                && paidAt != null
                && capturedEventId != null
                && capturedEventId.equals(expectedEventId)
                && expectedTransactionId.equals(transactionId);
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

The fixture is a **project-implemented** test-support helper with its own transaction committing baseline data before the stimulus:

```java
// File: test-support OrderFixture.java (illustrative)
import java.time.Instant;
import java.util.UUID;

interface OrderFixture {
    UUID awaitingPaymentAndCommit(Instant deadline);
}
```

Test in the `orders` module:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
@Import(FixedTimeTestConfiguration.class)
class OrderPaymentTimingTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void capturedBeforeDeadlineIsPaid(Scenario scenario) {
        Instant now = FixedTimeTestConfiguration.FIXED_INSTANT;
        Instant deadline = now.plus(Duration.ofMinutes(15));

        UUID orderId = fixture.awaitingPaymentAndCommit(deadline);
        UUID eventId = UUID.randomUUID();
        String transactionId = "CAPTURE-" + eventId;

        // Baseline: newly created order, not yet paid.
        OrderPaymentView before =
                queries.paymentOf(orderId).orElseThrow();
        assertThat(before.status())
                .isEqualTo(OrderPaymentStatus.AWAITING_PAYMENT);
        assertThat(before.paidAt()).isNull();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        view -> view.filter(v ->
                                v.completedFor(eventId, transactionId))
                                .isPresent())
                .andVerify(view -> {
                    OrderPaymentView paid = view.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status())
                            .isEqualTo(OrderPaymentStatus.PAID);
                    assertThat(paid.capturedEventId())
                            .isEqualTo(eventId);
                    assertThat(paid.transactionId())
                            .isEqualTo(transactionId);
                    assertThat(paid.paidAt()).isNotNull();
                    assertThat(paid.deadline()).isEqualTo(deadline);
                });
    }
}
```

**Assumptions that must be implemented in the project:**

1. `FixedTimeTestConfiguration` makes Spring inject the intended `Clock` into the business service.
2. `OrderFixture` is registered in the test context, generates a fresh `orderId`, and **commits** the baseline before returning.
3. The `orders` listener actually processes `PaymentCaptured`, uses the injected `Clock` to check the deadline, and updates state in an appropriate transaction.
4. `OrderQueries` returns a DTO from committed data that the supplier can freshly read on each poll attempt.
5. `Scenario.publish(...)` must match the application's listener semantics; if the listener requires `AFTER_COMMIT`, ensure the event is published in a transaction that **actually commits**.
6. `Duration.ofSeconds(8)` is an illustrative value, not an SLA or fixed recommendation.

**Key isolation point:** business time is fixed, while `orderId`/`eventId` are fresh per scenario. The test does not rely on the clock for unique IDs and does not depend on any old order. The predicate waits for the state **of the exact logical event**, not just any order that happens to be `PAID`.

### 10.1. What Should Expiration Tests Change?

Do not "wait 15 real minutes" to test the overdue path. Write policy unit tests with `Clock.fixed(deadline.plusNanos(1))`, or a dedicated module test with matching clock/fixture configuration.

When using a mutable test clock to change time between baseline and stimulus:

- Only change time **before** publishing the stimulus under test.
- Prevent handlers from other scenarios from still running and reading the new time.
- Reset/scope the clock properly.
- Never use the business clock to measure test wait timeouts.

If a listener can yield multiple outcomes such as `PAID` or `EXPIRED`, assertions must wait for the matching terminal state and then verify business invariants. Do not wait merely for `Optional.isPresent()`, since the order already existed at baseline.

## 11. Randomness/IDs in Module Tests and Modulith Architecture

A module should expose the **necessary contracts**, without forcing tests in other modules to import implementation details.

For example, the `orders` module can define `OrderQueries` on its public API; repositories, entities, clock-aware policies, and ID generator implementations stay inside `orders.internal`. The `payments` module exposes its event contract via a named interface:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

The `orders` module restricts its dependencies:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Module and named interface names in examples must match the real project structure. Injecting `Clock`, `RandomGenerator`, or an ID factory **must never be used as an excuse to import another module's `internal` repository**. In module tests:

- Unit/domain tests can pass clocks/generators directly into constructors.
- Module tests can use `@TestConfiguration` or valid bean overrides.
- Cross-module integration tests should set up via public command APIs or appropriately scoped test infrastructure.
- Consumer-visible assertions should read state through the owning module's public query API.

Structure must still be verified independently:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void boundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. `verify()` catches invalid cross-module dependencies; it does not catch clock bugs, randomness issues, or ID collisions. Therefore, you need **architecture tests + behavioral tests**, rather than replacing one with the other.

## 12. Transactions and Clocks: Do Not Confuse Timestamps

In event-driven modules, multiple timestamps can be recorded:

| Timestamp | Meaning | How to Verify |
| --- | --- | --- |
| `event.occurredAt` | Business time when the producer created the event | Assert producer payload using the producer's clock/contract |
| `order.paidAt` | Time when the order was confirmed paid | Assert consumer state after transaction commit |
| `publicationDate` | Time when the registry recorded the event publication | Check against actual provider/clock; do not assume equal to event time |
| `transaction commit time` | Time when the DB persisted the change | Can differ from `paidAt` and event timestamp |
| `consumer receivedAt` | Time when the message/listener received it | Depends on scheduling, broker, and retries |
| `read observedAt` | Time when the test read the updated state | Can lag commit due to caches/replicas |

**Do not assert that all timestamps must be equal.** If business logic captures `paidAt` from `Clock` when the handler runs, it differs from event time under delayed processing; if business logic intentionally copies `event.occurredAt`, the result differs. Tests must decide **which timestamp carries business meaning** and assert that one.

### 12.1. `@CreatedDate`, JPA Auditing, and DB Timestamps

A common trap is assuming replacing the `Clock` bean in tests automatically controls every recorded timestamp:

- Spring Data JPA auditing via `@CreatedDate` may use the auditing infrastructure's `DateTimeProvider`, **not necessarily** the `Clock` bean injected into your service.
- Entity annotations/providers may use the persistence provider's JVM clock.
- SQL column defaults such as `CURRENT_TIMESTAMP` use database clock/semantics.
- Triggers, DB-side logic, or message brokers generate timestamps from their own sources.

Therefore, if a test asserts exact `createdAt == FIXED_INSTANT`, verify the real value source and configure it via the appropriate mechanism. For auditing, you can supply a `DateTimeProvider` backed by the desired clock per your project's Spring Data configuration; for DB-generated SQL timestamps, assert a reasonable range or use DB/test infrastructure that supports controlling time.

Do not alter production code just to make timestamps "look identical" if they represent distinct points in time.

### 12.2. Precision and Timestamp Comparison

Databases can truncate or round nanoseconds to microseconds or milliseconds. When an API reads back an `Instant`, asserting exact nanosecond equality can fail even though the system satisfies its contracted precision.

Clarify:

1. Storage precision (DB driver, column type, serializer).
2. API contract (preserves full instant or truncates/rounds).
3. Comparison rules (exact, truncated, or defined tolerance).
4. Required business ordering (e.g., `paidAt <= deadline`), not merely "close to now."

Do not use an overly wide tolerance to hide timezone bugs or off-by-one deadline bugs.

## 13. Async Executors and Brokers: Correlation IDs Must Travel with Messages

When an event is handled on a worker thread or externalized via Kafka/RabbitMQ, any assumptions tied to the publishing thread may no longer hold.

Example:

```text
Test thread:
  orderId = O1
  eventId = E1
  clock = fixed T1
  publish PaymentCaptured(E1, O1)

Executor / broker:
  listener executes after the test thread has returned
  separate DB transaction commit
  retry may redeliver E1 again

Test assertion:
  read order O1
  verify capturedEventId == E1
  verify state and invariants
```

Do not rely on a `ThreadLocal` variable in tests for a listener to know an event ID. If correlation is needed, pass it through **event payloads or message headers**; when using tracing, ensure context propagation per configuration. A listener's business time should come from an explicit dependency or event timestamp/contract, not an uncontrolled timezone/clock.

### 13.1. Waiting for State Differs from Waiting for All Side Effects

A `Scenario.andWaitForStateChange(...)` may stop as soon as the order becomes `PAID`, while the listener still needs to write an audit record, publish a downstream event, or mark publication completion. Cleaning up right at that moment can let leftover messages affect another test.

When a test must **confirm no duplicate side effects**, wait for an appropriate processing/replay completion signal before making negative assertions. Do not treat an already-present `PAID` status as proof that the retry pass finished.

### 13.2. A Fixed Clock Does Not Freeze Kafka Offsets or RabbitMQ Acks

Brokers maintain their own state: Kafka topics, consumer groups/offsets; RabbitMQ queues, bindings, acks/nacks, and DLQs. Injecting `Clock.fixed` into the domain does not reset those resources. Likewise, a fixed random seed does not stop another test's messages from entering a shared queue.

Use event IDs and appropriate namespaces/topics/groups/queues, Testcontainers when real brokers are needed, and cleanup after workers become quiescent. These are isolation dimensions **independent** of clocks and generators.

## 14. Common Anti-Patterns

### 14.1. Generating an ID from a Frozen Timestamp

```java
String id = "ORDER-" + clock.instant().toEpochMilli();
```

If the clock is frozen, every call produces the exact same ID. Even with a live clock, two calls in the same millisecond can still collide. Solution: use an ID generator with an appropriate uniqueness contract; keep timestamps as metadata instead of identity.

### 14.2. One Static RNG for the Entire Suite

```java
static final Random RANDOM = new Random(42L);
```

The random sequence depends on which test runs first; parallel runs make it even less predictable. Create a fresh generator per test/scenario or use independent seeds per case.

### 14.3. Asserting Against Current Wall Time Instead of Business Contract

```java
assertThat(saved.getCreatedAt())
        .isEqualTo(Instant.now());
```

The second call almost always differs from the one the writer saw; precision, thread scheduling, and DB timestamps make such tests flaky. To check exact business timestamps, inject a clock and read from the right source; for infrastructure timestamps, define a justified window/tolerance or check the DB source per contract.

### 14.4. Sharing a Hardcoded Fixed ID for Readability

```java
static final UUID ORDER_ID =
        UUID.fromString("00000000-0000-0000-0000-000000000001");
```

Fixed values are only safe when a test has an **isolated data environment** or guaranteed cleanup, and are never safe when reused concurrently by multiple scenarios on the same DB. In integration tests sharing a schema, generate a fresh UUID per scenario and keep it in a local variable through the end of the test.

### 14.5. A Generator Returning the Same ID Infinitely

```java
OrderIdGenerator ids = () -> knownId;
```

If a use case creates two orders and the test double always returns the same ID, the test can fail on a unique constraint rather than business logic. Use a sequence generator with the expected count of IDs and fail explicitly when exhausted; for concurrency tests, use a thread-safe factory.

### 14.6. Polling That Mutates State

```java
// Anti-pattern: every poll advances the clock or republishes the event.
() -> {
    adjustableClock.advanceTo(nextInstant);
    publisher.publishEvent(event);
    return queries.paymentOf(orderId);
}
```

The `Scenario` supplier can be invoked repeatedly. Side effects inside the supplier cause a test to emit multiple events, repeat business logic, and obscure root causes. Trigger the stimulus **once**, then perform read-only queries inside the supplier.

### 14.7. Using Fixed Seeds for Security Secrets

Never use `new SecureRandom(fixedSeed)` or a predictable PRNG to generate production tokens/keys for testing convenience. When testing encryption/authentication, use test vectors/fixtures separate from production secret generation; generate real keys and tokens with a proper CSPRNG.

## 15. Test Isolation Under Parallel Execution

A suite may pass sequentially yet fail randomly in parallel CI because:

- Two tests mutate the same `AdjustableClock` singleton.
- Multiple tests share one mutable `RandomGenerator`, altering the sequence of drawn values.
- Tests running under frozen time generate identical timestamp-based IDs.
- Test A seeded a record with an ID/transaction key that B reuses.
- A broker consumer sees messages from another scenario due to a shared topic/group/queue.
- A one-shot event listener/test gate from an earlier test has not finished.

A reliable strategy:

| Source | Method-Level Isolation | Class/Suite-Level Isolation | When Sequential Execution Is Required |
| --- | --- | --- | --- |
| Business clock | Immutable fixed clock or separate instances | Share if unmutated | Unpartitionable mutable singleton |
| Random | Fresh generator with loggable seed | Shared immutable factory | Shared mutable RNG singleton |
| Aggregate/event ID | Fresh local ID per scenario | Dedicated namespace per environment | Unpartitionable shared resource |
| DB | Dedicated fixtures and controlled cleanup | Schema/container per suite | Global truncate/shared quota |
| Executor | Correlation IDs, completion signals | Appropriate pool and clear lifecycle | Blocking fault injection |
| Broker/registry | Event IDs and listener targets | Dedicated topics/queues/schemas | Resubmission scanning a shared registry |

`@DirtiesContext` can refresh a mutated context, but **does not automatically reset external databases or brokers**, nor guarantee async workers have finished. Choose isolation levels per resource rather than using full context resets as a cure-all.

## 16. Testing Reproducibility in CI

A sensible CI workflow for `SPRING_MODULITH_VERIFICATION_TESTING`:

1. **Time unit tests:** before/equal/after deadline boundaries, timezones, precision.
2. **RNG/ID unit tests:** same seed → same input sequence; ID generator never duplicates within scope; explicit failure when test IDs run out.
3. **`@ApplicationModuleTest`:** fixed clock, distinct IDs, committed fixtures, `Scenario` waiting for state and invariants via public APIs.
4. **Failure tests:** retries/duplicates preserve the same logical event ID; the second attempt has a completion signal before asserting side effects.
5. **DB/broker integration:** auditing/DB timestamps, serialization, transaction visibility, and consumer correlation under an appropriate environment.
6. **Architecture gate:** `ApplicationModules.of(...).verify()` verifying dependencies/named interfaces.
7. **Isolation gate:** run tests standalone, in the full suite, and in parallel for eligible groups; capture seeds, event IDs, order IDs, and fixed instants on failure.
8. **Reporting:** timeouts, wrong states, invalid dependencies, or ID collisions must fail CI; never hide flakiness with blind retries.

With a Gradle project configuring JUnit tests in the `test` task:

```bash
./gradlew test
```

If integration tests or clock-sensitive scheduler tests live in separate tasks, the pipeline must run those tasks too. Do not assume `test` already includes all integration tests.

### 16.1. Review Checklist

- [ ] Does business code use an injected clock instead of scattered `Instant.now()` calls?
- [ ] Are timezones and precision clearly defined per business rules?
- [ ] Does fixed test clock usage avoid mutable singletons under parallel runs?
- [ ] Do timeouts/polling use a real advancing time source?
- [ ] Are random generators created per scenario with seeds logged on failure?
- [ ] Are deterministic seeds avoided for production secrets?
- [ ] Are aggregate IDs and event IDs distinguished and never derived directly from timestamps?
- [ ] Do retries of the same logical event preserve the event ID / idempotency key?
- [ ] Do tests avoid sharing fixed IDs on un-isolated DBs/brokers?
- [ ] Do fixtures commit before async listeners run, and do assertions verify a baseline?
- [ ] Do query APIs read fresh snapshots/IDs without depending on internal repositories?
- [ ] Are JPA auditing and DB timestamps evaluated with their own time sources?
- [ ] Does CI run module architecture checks alongside behavioral tests?

## 17. Hands-on Exercises

**Exercise A — Deadlines:** Write `PaymentWindowPolicy` accepting a `Clock` and three unit tests at `deadline - 1ns`, `deadline`, and `deadline + 1ns`. Explain the `<=` or `<` rule according to the real contract.

**Exercise B — Timezones:** Fix an `Instant` near UTC midnight, convert it to two different `ZoneId`s, and verify that `LocalDate` can differ. Discuss the risks of relying on the CI machine's default timezone.

**Exercise C — Mutable clock:** Register `AdjustableClock` in a test context and write two tests mutating time. Demonstrate cross-contamination when reusing the context; fix it with separate instances/configs or synchronized resets.

**Exercise D — Schedulers:** Build an expiry use case with a fake clock; demonstrate that advancing `AdjustableClock` does not automatically fire `@Scheduled` triggers. Separate expiration policy unit tests from schedule integration tests.

**Exercise E — Random seeds:** Create a local generator with a fixed seed, generate multiple quantities, and verify reservation invariants. Log the seed on failure and add a regression case from a failing input.

**Exercise F — Shared RNG:** Have two tests share a `static Random(42)` and run them in reverse order; compare the sequences observed. Switch to per-test generators to remove the dependency.

**Exercise G — Timestamp-based IDs:** Generate two IDs using epoch millis under `Clock.fixed` and observe the collision. Fix it with UUIDs or an ID generator with a uniqueness policy; keep timestamps as metadata.

**Exercise H — Duplicate events:** Publish the same `eventId` and `transactionId` twice in one scenario; wait for reprocessing to complete, then verify no second receipt/ledger entry is created.

**Exercise I — Database auditing:** Use an entity with `@CreatedDate` or SQL `CURRENT_TIMESTAMP`, and compare the persisted timestamp with the service's `Clock.fixed`. Identify the true timestamp source and write precision-appropriate assertions.

**Exercise J — Module boundaries:** Write an `@ApplicationModuleTest` using a fixed clock, distinct IDs, and `Scenario`; verify `ApplicationModules.verify()`. Try an invalid import of `orders.internal` from another module on a learning branch, run the architecture gate, and revert.

**Completion criteria:** Every test has deterministic business time, reproducible random inputs, non-colliding identifiers/correlations across scenarios, predicates waiting for the exact state of the exact event, and CI protecting both module boundaries and behavior.

## 18. Key Takeaways and References

**Clocks govern "when"; randomness supplies varied inputs; identifiers govern "which object and which execution."** Reliable Spring Modulith testing requires controlling all three at the *right scope*: freeze the business clock, seed generators locally when needed, generate fresh business/event IDs per scenario, and preserve IDs when replaying a logical event.

Never use a frozen clock to measure timeouts, never use timestamps as unique IDs, never use test seeds for production secrets, never let tests mutate a shared clock/RNG singleton, and never assume JPA/DB timestamps follow your `Clock` bean automatically. Combining `@ApplicationModuleTest`, `Scenario`, public query APIs, and `ApplicationModules.verify()` verifies both behavior and architectural boundaries; CI quality gates protect reproducibility across the whole suite.

References:

- [Java SE 21 — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): `systemUTC`, `fixed`, `offset`, `withZone`.
- [Java SE 21 — RandomGenerator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGenerator.html): PRNG interface and algorithms.
- [Java SE 21 — SplittableRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SplittableRandom.html): seedable PRNG suited for local tests.
- [Java SE 21 — UUID](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/UUID.html): identifier type and UUID generation.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publications, listeners, and the Event Publication Registry.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and commits.
- [Spring Data JPA — Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html): auditing timestamps and date-time providers.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): lifecycle and reusability of test contexts.
