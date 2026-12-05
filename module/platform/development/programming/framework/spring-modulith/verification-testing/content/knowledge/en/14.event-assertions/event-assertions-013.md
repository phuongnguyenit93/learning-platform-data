# Writing Stable Assertions Independent of System Time

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, an event may contain `occurredAt`, `reservedAt`, `expiresAt`, or a scheduled processing timestamp. If tests compare these values directly against `Instant.now()`, results easily fluctuate with CPU speed, CI latency, thread scheduling, and execution time. A good test should verify **time-related business rules** regardless of what time the machine's clock happens to show.

After this lesson, you can:

- Distinguish **business time** in events, **test execution time**, **async wait time**, and **database-generated time**.
- Use `java.time.Clock` as a dependency, configure `Clock.fixed(…)` in `@ApplicationModuleTest`, and compare timestamps against exact expectations.
- Verify the relationship between `reservedAt` and `expiresAt`, testing before/at/after-deadline boundaries with a controllable clock.
- Use `PublishedEvents` to verify event payloads without calling the real system clock as the source of expected values.
- Use `Scenario` to wait for an asynchronous event by correlation key instead of `Thread.sleep(…)`.
- Recognize cases that `Clock.fixed` does not control: JPA auditing, SQL `CURRENT_TIMESTAMP`, `@Scheduled`, and external systems.
- Place stable assertions alongside `ApplicationModules.verify()` in CI quality gates to catch business regressions and improper module dependencies.

## 1. Why Tests Depending on the Real Clock Easily Fail

Consider the `orders` module reserving inventory for 15 minutes and publishing an event:

```java
public record OrderReserved(
        UUID orderId,
        Instant reservedAt,
        Instant expiresAt) {
}
```

The contract is **expiration is exactly 15 minutes after reservation**. The following test has several problems:

```java
Instant expectedTime = Instant.now();

reservationService.reserve(orderId);

var reserved = events.ofType(OrderReserved.class)
        .matching(e -> orderId.equals(e.orderId()));

assertThat(reserved).hasSize(1)
        .allSatisfy(e ->
                assertThat(e.reservedAt()).isEqualTo(expectedTime));
```

`Instant.now()` in the test and `Instant.now()` in the service are normally called at two **different instants**. Even a few nanoseconds of difference makes `isEqualTo` fail. Under CI load, the gap can grow larger, making the test unpredictable.

A workaround like this is still not strong enough:

```java
assertThat(event.reservedAt())
        .isCloseTo(Instant.now(), within(5, ChronoUnit.SECONDS));
```

An approximate assertion can pass even when the code picks a timestamp off by several seconds, or fail when CI is overloaded. Nor does it prove the **expires in exactly 15 minutes** relationship. Time tolerances are only justified when the clock is genuinely an **uncontrollable** data source and the contract explicitly defines an acceptable margin of error.

### 1.1. Sources of Flaky Time Assertions

| Instability source | Example | Approach |
| --- | --- | --- |
| Calling clock at two different moments | Both test and service call `Instant.now()` | Inject a controllable `Clock` |
| Asynchronous threads | Listener creates event after test starts asserting | Wait for business condition via `Scenario` |
| Post-commit transactions | `AFTER_COMMIT` listener has not run right when source event is published | Test real commit and wait for outcome |
| DB timestamp precision | Java stores nanoseconds, DB column keeps only milliseconds | Normalize precision per contract |
| Default time zone | Calling `LocalDateTime.now()` on CI runners in different regions | Use `Instant` or explicitly passed `ZoneId` |
| Scheduler running on real time | `@Scheduled`/timer still uses real executor | Control scheduler/test clock separately |
| System clock shifts/adjustments | NTP, timezone changes, or clock skew | Avoid using wall clock as oracle whenever possible |

**Principle:** Tests should verify *agreed values and rules*, not whether the current machine runs fast or slow.

## 2. Choosing the Right Type of Time to Verify

Not every timestamp field has the same meaning:

| Concept | Example | What the assertion should check |
| --- | --- | --- |
| **Business occurrence time** | `OrderReserved.reservedAt` | Equals `clock.instant()` at processing time per contract |
| **Business deadline** | `OrderReserved.expiresAt` | Equals `reservedAt + 15 minutes` |
| **Processing completion time** | `ReceiptPrepared.preparedAt` | Clock when the listener actually finishes; do not assume equal to source event time |
| **Database audit time** | DB-generated `created_at` | Follows DB semantics; do not assume affected by application `Clock` |
| **Wait timeout** | Test waits 5 seconds for listener | Real test wait window, not a business timestamp |
| **Business local date** | Delivery date in Vietnam | Calculated using explicit business `ZoneId`, not machine timezone |

An `Instant` is a **point on the UTC timeline**, carrying no local time zone. When interpreting a date/time for a region, convert using an explicitly specified `ZoneId`. `Duration` represents an amount of time measured in seconds/nanoseconds, whereas `Period` fits calendar day/month rules. Never casually replace "15 minutes" with "tomorrow at the same time" or vice versa.

### 2.1. Time Diagram in Tests

```mermaid
sequenceDiagram
    participant Test as JUnit Test
    participant Clock as Clock.fixed(t0)
    participant Service as ReservationService
    participant Publisher as ApplicationEventPublisher
    participant Seen as PublishedEvents

    Test->>Service: reserve(orderId)
    Service->>Clock: instant()
    Clock-->>Service: t0
    Service->>Publisher: OrderReserved(orderId, t0, t0 + 15m)
    Publisher-->>Seen: captures event
    Service-->>Test: return
    Test->>Seen: filter by orderId and assert
    Note over Test,Clock: Result does not depend on machine wall clock
```

With a fixed clock, whether the test runs at 8 a.m. or 11 p.m., the service observes the same `t0` and the event carries predictable values.

## 3. Core Rule: Inject java.time.Clock

Avoid scattering `Instant.now()` across services under test. Replace it with a `Clock` dependency:

```java
// Hard to control in tests:
Instant reservedAt = Instant.now();

// Time source can be swapped in tests:
Instant reservedAt = clock.instant();
```

In production, provide a `Clock.systemUTC()` bean. In tests, provide a higher-priority `Clock.fixed(…)` bean. With this setup, **the exact same business code** runs in production and tests; only the time source changes.

Benefits:

1. Assertions can use `isEqualTo(expectedInstant)` without vague tolerances.
2. Boundary tests use `Clock.fixed(expiry.minusNanos(1), …)` or exact `expiry`.
3. No need to wait 15 real minutes to verify expiration.
4. Threads sharing the injected clock observe one fixed instant within the configured bean scope.
5. Easy to pinpoint bugs if a service accidentally calls `Instant.now()` directly elsewhere.

**Note:** A `Clock.fixed` only returns a constant instant; it **does not speed up or trigger timers**. To test due-date jobs or `@Scheduled`, you still need to control the scheduler/trigger or invoke the expiration-evaluation logic directly with the corresponding clock.

## 4. Building the Spring Modulith Sample Application

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. Classes reside in package `com.example.shop.orders`, assumed to be an application module of a Spring Boot application at root package `com.example.shop`.

Maven test dependency:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The `spring-modulith-starter-test` version should be managed via a BOM compatible with your project's Spring Boot version. `@ApplicationModuleTest` focuses on the module containing the test; if real listeners live in another module, configure an appropriate bootstrap scope or use a multi-module integration test.

### 4.1. Event Snapshot Containing Business Time

File `src/main/java/com/example/shop/orders/OrderReserved.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderReserved(
        UUID orderId,
        Instant reservedAt,
        Instant expiresAt) {
}
```

The event carries only business communication data—no `Clock`, `ScheduledExecutorService`, repositories, or JPA entities. Consuming modules learn **which order**, **when it was reserved**, and **when it expires**, without needing to know how the service produced those timestamps.

### 4.2. Clock Configuration for Production

File `src/main/java/com/example/shop/orders/TimeConfiguration.java`:

```java
package com.example.shop.orders;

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

`Clock.systemUTC()` represents the same UTC timeline without relying on the default timezone to convert `LocalDateTime`. This is the **real clock** for runtime; in tests we use `Clock.fixed`. If the project already has a shared `Clock` bean, do not add a second production bean.

### 4.3. Service Using Clock Instead of Instant.now()

File `src/main/java/com/example/shop/orders/ReservationService.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class ReservationService {

    private static final Duration HOLD_DURATION =
            Duration.ofMinutes(15);

    private final Clock clock;
    private final ApplicationEventPublisher publisher;

    public ReservationService(
            Clock clock,
            ApplicationEventPublisher publisher) {
        this.clock = clock;
        this.publisher = publisher;
    }

    public void reserve(UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");

        Instant reservedAt = clock.instant();
        Instant expiresAt = reservedAt.plus(HOLD_DURATION);

        publisher.publishEvent(new OrderReserved(
                orderId,
                reservedAt,
                expiresAt));
    }
}
```

This service illustrates the event contract; it does not yet persist reservation data to a repository. In production, add validation, order status, transactions, and inventory rules. If the event is published inside a transaction, test commit or rollback separately; having the right timestamp does not prove data committed.

Notably, the service calls `clock.instant()` **only once**. The same `reservedAt` instant is used to compute `expiresAt`, avoiding subtle discrepancies from reading the clock twice.

## 5. @ApplicationModuleTest with Clock.fixed

File `src/test/java/com/example/shop/orders/ReservationEventTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(ReservationEventTests.FixedClockConfiguration.class)
class ReservationEventTests {

    private static final Instant FIXED_NOW =
            Instant.parse("2030-05-14T10:15:30Z");

    @Autowired
    ReservationService reservationService;

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedClockConfiguration {

        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        }
    }

    @Test
    void eventTimestampsAreDerivedFromControlledClock(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        Instant expectedReservedAt = FIXED_NOW;
        Instant expectedExpiresAt =
                FIXED_NOW.plus(Duration.ofMinutes(15));

        reservationService.reserve(orderId);

        var forOrder = events.ofType(OrderReserved.class)
                .matching(e -> orderId.equals(e.orderId()));

        assertThat(forOrder)
                .hasSize(1)
                .allSatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.reservedAt())
                            .isEqualTo(expectedReservedAt);
                    assertThat(event.expiresAt())
                            .isEqualTo(expectedExpiresAt);
                    assertThat(Duration.between(
                            event.reservedAt(),
                            event.expiresAt()))
                            .isEqualTo(Duration.ofMinutes(15));
                });
    }

    @Test
    void twoOrdersAreCheckedIndependently(
            PublishedEvents events) {

        UUID orderA = UUID.randomUUID();
        UUID orderB = UUID.randomUUID();

        reservationService.reserve(orderA);
        reservationService.reserve(orderB);

        assertThat(events.ofType(OrderReserved.class)
                .matching(e -> orderA.equals(e.orderId())))
                .hasSize(1);

        assertThat(events.ofType(OrderReserved.class)
                .matching(e -> orderB.equals(e.orderId())))
                .hasSize(1);

        assertThat(events.ofType(OrderReserved.class)).hasSize(2);
    }
}
```

### 5.1. Why Are the Test Results Stable?

**Test-controlled time source:** `Clock.fixed` always returns `2030-05-14T10:15:30Z`. Even under heavy CI load, event timestamps never vary. The test never needs to compare against the machine's `Instant.now()`.

**Independent expectations:** the test writes the `15 minutes` contract rule directly rather than reading an internal constant from the service to construct expected values. If a developer accidentally changes `HOLD_DURATION` from 15 to 10 minutes, the test fails.

**Exact event identification:** `matching(e -> orderId.equals(e.orderId()))` selects only the event for the transaction just triggered. `hasSize(1)` catches missing or duplicate events. `allSatisfy` checks content once exactly one event is present.

**Do not derive expectations from faulty data:** checking only `event.expiresAt() == event.reservedAt().plus(HOLD_DURATION)` using a constant imported from the implementation might miss bugs if both implementation and expectation share the wrong value. Hence the test keeps contract expectations on the test side.

### 5.2. @Primary and Test Clock Scope

`FixedClockConfiguration` is imported specifically into the test context via `@Import`. The `Clock` bean annotated with `@Primary` takes precedence when `ReservationService` injects `Clock`, while the production `Clock` bean still exists.

Some projects define multiple Clock beans with distinct qualifiers; in that case, the test must override the exact bean used by the service rather than assuming `@Primary` overrides every `@Qualifier`. If Spring Boot tests pick up a Clock configuration from another module, verify the scan/bootstrap scope of `@ApplicationModuleTest` so the test receives the right dependency.

**Avoid using `Clock.fixed` in production runtime** unless you truly want a frozen clock; it is a test fixture, not operational configuration.

## 6. Testing Expiration Boundaries Without Sleeping 15 Minutes

A test often needs to prove the state is **not expired right before the deadline** and **expired right at the deadline**. Never use `Thread.sleep(Duration.ofMinutes(15))` or alter the system clock.

Extract the expiration-evaluation policy into a class taking `Clock`:

File `src/main/java/com/example/shop/orders/ReservationExpiryPolicy.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public class ReservationExpiryPolicy {

    private final Clock clock;

    public ReservationExpiryPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        Objects.requireNonNull(expiresAt);

        // Expired at exact expiresAt or any instant thereafter.
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Boundary tests without needing a Spring context:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ReservationExpiryPolicyTests {

    private static final Instant EXPIRES_AT =
            Instant.parse("2030-05-14T10:30:30Z");

    @Test
    void immediatelyBeforeDeadlineIsNotExpired() {
        Clock justBefore = Clock.fixed(
                EXPIRES_AT.minusNanos(1), ZoneOffset.UTC);

        assertThat(new ReservationExpiryPolicy(justBefore)
                .isExpired(EXPIRES_AT)).isFalse();
    }

    @Test
    void exactlyAtDeadlineIsExpired() {
        Clock atDeadline = Clock.fixed(
                EXPIRES_AT, ZoneOffset.UTC);

        assertThat(new ReservationExpiryPolicy(atDeadline)
                .isExpired(EXPIRES_AT)).isTrue();
    }

    @Test
    void afterDeadlineIsExpired() {
        Clock after = Clock.fixed(
                EXPIRES_AT.plusSeconds(1), ZoneOffset.UTC);

        assertThat(new ReservationExpiryPolicy(after)
                .isExpired(EXPIRES_AT)).isTrue();
    }
}
```

Results are completely independent of machine speed. The tests also catch bugs such as using `now.isAfter(expiresAt)` (true only **after** the deadline, not **at** the deadline) instead of `!now.isBefore(expiresAt)`.

### 6.1. When You Need to Verify **Expiration Events Are Published**

The policy above only returns true/false; it does not publish events. If the application has a job scanning overdue reservations, separate:

1. **Due evaluator:** uses `Clock` and source data to select expired reservations.
2. **Event publisher:** publishes `ReservationExpired` for matching IDs and uses `PublishedEvents` to assert 0/1/N.
3. **Scheduler:** triggers the due evaluator at real-world intervals.

Unit/module tests can **directly invoke the expiration-scanning logic** with `Clock.fixed` at the desired instant. Testing `@Scheduled`/cron requires scheduler-control tools or a separate integration test; `Clock.fixed` itself neither triggers cron jobs nor advances real time.

## 7. Time Zones and Daylight Saving Time: Avoid Machine Config Dependencies

`Instant` is a solid choice for absolute points in time and cross-module events. Yet not every contract is "after 15 minutes": a business rule may specify "notify at 9 a.m. in the customer's local time".

Inject or pass the business `ZoneId` explicitly:

```java
Instant occurredAt = clock.instant();
ZoneId customerZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate businessDate = occurredAt
        .atZone(customerZone)
        .toLocalDate();
```

Import `Instant`, `ZoneId`, and `LocalDate` with an injected `clock` variable. This snippet avoids `ZoneId.systemDefault()`, yielding the same result on a machine in Vietnam and a CI runner in UTC.

| Rule | Recommended type | Pitfall |
| --- | --- | --- |
| Reserve 15 minutes from start | `Instant + Duration` | Do not read wall clock twice in tests |
| Next calendar day in local time | `ZonedDateTime + Period` or `LocalDate` | Elapsed time may not be 24 hours across DST transitions |
| Send email at 09:00 in recipient's zone | `LocalTime` + `ZoneId` | Certain local times do not exist or are ambiguous during DST switches |
| Record cross-module timestamps | `Instant` | Do not serialize zone-less `LocalDateTime` and assume UTC |

For schedules in regions with daylight saving time, add tests around DST transition dates, such as `ZoneId.of("Europe/Berlin")`, while still using **specific dates and a fixed zone** rather than `ZoneId.systemDefault()`. When the business operates only in Vietnam's time zone, `Asia/Ho_Chi_Minh` is an explicit choice for local date display calculations.

## 8. When Listeners Run Asynchronously: Wait for Events, Not the Clock

Even when every timestamp is produced using `Clock.fixed`, an `@Async` listener can still finish **after** the service method returns. `Clock` controls **business time values**, not thread execution scheduling.

Suppose a listener receives `OrderReserved` and schedules a reminder 5 minutes before the reservation expires. It publishes `ReminderScheduled`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record ReminderScheduled(
        UUID orderId,
        Instant scheduledFor) {
}
```

Listener in the same module (so `@ApplicationModuleTest` can bootstrap it):

```java
package com.example.shop.orders;

import java.time.Duration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class ReminderPreparationListener {

    private final ApplicationEventPublisher publisher;

    public ReminderPreparationListener(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Async
    @EventListener
    public void on(OrderReserved event) {
        publisher.publishEvent(new ReminderScheduled(
                event.orderId(),
                event.expiresAt().minus(Duration.ofMinutes(5))));
    }
}
```

For `@Async` to take effect, enable `@EnableAsync` in application or test scope:

```java
package com.example.shop.orders;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncEventConfiguration {
}
```

This listener **only computes when the reminder should be sent and publishes a schedule event**. It does not actually wait until `scheduledFor` or send an email. Thus, we are verifying the timestamp calculation inside an async task, not testing a real scheduler.

### 8.1. Using Scenario to Wait for the Right Result Event

Inside an `@ApplicationModuleTest` with the same fixed-clock configuration from section 5, you can add this test:

```java
@Test
void awaitsAsyncReminderWithoutSleeping(Scenario scenario) {
    UUID orderId = UUID.randomUUID();
    Instant expectedReminderTime =
            FIXED_NOW.plus(Duration.ofMinutes(10));

    scenario.stimulate(() -> reservationService.reserve(orderId))
            .andWaitForEventOfType(ReminderScheduled.class)
            .matching(event -> orderId.equals(event.orderId()))
            .toArriveAndVerify(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.scheduledFor())
                        .isEqualTo(expectedReminderTime);
            });
}
```

This is added **into `ReservationEventTests`** alongside `org.springframework.modulith.test.Scenario`, `Instant`, `Duration`, `UUID`, and AssertJ imports. The test waits for the result event by `orderId`; expectations never use the machine clock.

It proves:

1. The listener created and published a matching `ReminderScheduled` within the wait limit.
2. `scheduledFor` equals **10 minutes after reservation**: 15-minute expiration minus a 5-minute lead reminder.
3. The test needs neither `Thread.sleep(…)` nor 10 real-world minutes of waiting.

It does **not yet** prove that the reminder is actually sent after 10 minutes, that events are never published twice, or that a database committed. Those goals require dedicated tests at the scheduler, idempotency, or persistence layers.

### 8.2. Why Not Filter by System Time?

Avoid:

```java
.matching(event ->
        event.scheduledFor().isAfter(Instant.now()))
```

This condition depends on the real clock and does not tie the event to the transaction under test. Filter by `orderId` first, then assert `scheduledFor` **against the fixed expected instant** inside `toArriveAndVerify` to get clear failure messages about the payload.

### 8.3. Timeout Is Wall-Clock Time, Different from Business Time

`Scenario` waits until the event appears or the test's real-time wait limit is reached. Fixing `Clock` **neither pauses nor speeds up timeouts**. These are two separate concepts:

- `Clock` generates the values `reservedAt`, `expiresAt`, and `scheduledFor`.
- The test wait mechanism measures real execution progress to prevent infinite hangs.

If the listener takes longer than the wait limit, the test may time out. Configure a reasonable limit using the API of your Spring Modulith version; never raise timeouts indefinitely to hide bugs. When timing out, verify the listener is in the test context, `@EnableAsync` is enabled, the executor did not error, and the event matches `orderId`.

## 9. Assertions Before/After an Action: Do Not Enforce Unguaranteed Timing

A test might try to prove "the listener has not processed immediately after the publisher returns":

```java
reservationService.reserve(orderId);
assertThat(events.ofType(ReminderScheduled.class)).isEmpty();
```

This assertion is **unstable**: if the listener is very fast, the result event may already be published before the test thread checks. With async execution, never assume "not yet" at an arbitrary instant.

If the contract genuinely requires verifying an **intermediate state**, control ordering with a `CountDownLatch`, barrier, or fake executor/test scheduler:

1. Register a test listener held at a controlled checkpoint.
2. Trigger the source event and verify it was published.
3. While the listener is paused, verify the intermediate state.
4. Release the checkpoint; await the outcome with a bounded condition.

This is **explicit event-driven synchronization**, unlike `Thread.sleep(300)` guessing when a worker finishes. For checks that do not require ordering, it is simpler to assert only the final state.

## 10. Database Timestamps: Application Clock Does Not Control Everything

In a Spring Data JPA application, there are several timestamp sources:

| Source | Example | Directly affected by service's `Clock.fixed`? |
| --- | --- | --- |
| Service directly calls `clock.instant()` | `OrderReserved.reservedAt` | **Yes** |
| Service assigns timestamp to entity | `entity.setCreatedAt(clock.instant())` | **Yes**, if JPA does not overwrite it |
| JPA Auditing with `DateTimeProvider` | `@CreatedDate`/`@LastModifiedDate` | **Only when** auditing provider uses a controlled clock |
| Hibernate timestamp generation | `@CreationTimestamp`/`@UpdateTimestamp` | **Not by default**; depends on generator mechanics |
| Database default / trigger | `DEFAULT CURRENT_TIMESTAMP`, trigger | **No**; database has its own clock |
| Kafka / broker timestamp | Timestamp set by producer/broker | **Not by default** |

For example, a test fixes the application `Clock` at `2030-05-14T10:15:30Z`, yet the database stores `created_at` using the DB server's real `CURRENT_TIMESTAMP`. Comparing the two directly will fail even though code works as designed under two distinct time sources.

**There are three valid approaches depending on the contract:**

1. **Application owns the timestamp:** use application `Clock` to set the entity field, then assert exact equality after reloading from the repository.
2. **Database owns the timestamp:** verify DB semantics and commit timing per contract; do not assume `Clock.fixed` controls the DB.
3. **Framework auditing owns the timestamp:** configure a controllable provider in tests if your project needs exact assertions.

### 10.1. Precision Must Be Consistent

An `Instant` has nanosecond precision, whereas an SQL column may store only microseconds or milliseconds. When a test reads it back, the value may be truncated or rounded.

If the contract specifies millisecond precision, explicitly normalize **at the persistence boundary and in expectations**:

```java
Instant expectedStoredAt =
        FIXED_NOW.truncatedTo(ChronoUnit.MILLIS);

assertThat(persisted.getCreatedAt())
        .isEqualTo(expectedStoredAt);
```

This snippet requires `import java.time.temporal.ChronoUnit;` and assumes `persisted` is an entity read from the repository. Never arbitrarily truncate only in tests to mask production bugs; precision must be documented as part of the storage/serialization contract. Different databases may have different precision policies.

### 10.2. Transaction Commit Remains a Separate Condition

An event having the right timestamp does not prove the transaction committed. If a service publishes an event inside `@Transactional` and then rolls back, `PublishedEvents` can still observe the source event. With `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, callbacks may only trigger when the source transaction commits.

To verify "the timestamp of a post-commit event", simultaneously:

- Establish clear commit/rollback boundaries (`TransactionTemplate` or `Scenario` per your version's API).
- Verify the event is published at the phase specified by the contract.
- Use `Clock` to control application-generated timestamps.
- Check persisted data via the repository if the contract requires durable outcomes.

**A fixed clock does not replace transaction checks**, and `Scenario` waiting for an event does not itself prove a listener's database-writing transaction committed.

## 11. When Clock Cannot Be Controlled: Choose Meaningful Tolerances

Sometimes integrating with an external library or service provides timestamps solely from the real clock. In those cases, you cannot make the check fully deterministic using the application's `Clock.fixed`.

One bounded testing technique records the interval **bracketing** the operation:

```java
Instant before = Instant.now();
externalGateway.call();
Instant after = Instant.now();

assertThat(externalResult.occurredAt())
        .isBetween(before, after);
```

This is an illustrative template; `externalGateway` and `externalResult` represent the external system. This check is valid only if the contract requires the timestamp to be generated **during the call**, clocks are synchronized, and there is no delayed/async processing after the response. It still depends on system time and is unsuitable for verifying an exact business instant.

If the time source resides on **another machine**, clocks can skew. When tolerance is genuinely necessary:

- Define the acceptable deviation based on technical/business requirements rather than picking an arbitrary number just to pass tests.
- Check relationships between timestamps (such as `expiresAt - reservedAt == 15 minutes`) when that relationship carries stronger meaning than absolute timestamps.
- Separate business unit tests using `Clock.fixed` from selected integration tests checking real time skew and latency.
- Avoid overly wide tolerances that mask genuine timing bugs.

**Priority order:** control `Clock` → check business time relationships → if impossible, use contract-approved bounds/tolerances.

## 12. A Decision Table for Time Assertions

| Goal | Stable testing approach | What to avoid |
| --- | --- | --- |
| Event carries exact `occurredAt` | `Clock.fixed` then `isEqualTo(fixedInstant)` | `isEqualTo(Instant.now())` |
| Deadline after 15 minutes | Assert `expiresAt == fixedInstant.plus(15 minutes)` | Waiting 15 real minutes |
| Exact deadline counts as expired | Fixed clock right at deadline, assert `true` | Sleeping 1 ms and retrying |
| Event from async listener appeared | `Scenario` waiting by `orderId` | Immediate assertion or `Thread.sleep` |
| Listener writes DB after commit | Wait for committed repository state | Inferring from one source event |
| Delivery date in a time zone | Pass `ZoneId` explicitly, test fixed dates | `ZoneId.systemDefault()` |
| Timestamp from DB | Check real provider and precision | Assuming app `Clock` controls DB |
| Due scheduler job | Control test scheduler or invoke due-check logic | Expecting `Clock.fixed` to trigger `@Scheduled` |
| External system returns timestamp | Bounds/tolerance based on SLA and time skew | Arbitrary tolerances |
| Two events must follow chronological order | Assert order per contract and correlation key | Sorting by `now()` to infer execution order |

## 13. Common Pitfalls When Writing Time Assertions

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Test fails due to a few nanoseconds' skew | Test and service called `Instant.now()` at different times | Inject `Clock.fixed` |
| Test passes only on fast machines | Relies on `Thread.sleep` or tight real-time deadlines | Conditional wait/`Scenario`, fixed clock |
| Test passes even when TTL changes from 15 to 10 minutes | Expected value reused the same implementation constant | Write independent business expectations in test |
| Event has right type but wrong ID | Did not filter by correlation key | `matching(e -> orderId.equals(e.orderId()))` |
| Boundary expiration test at deadline fails | Logic used `isAfter` instead of `!isBefore` | Test before/at/after with fixed clock |
| Local date differs between CI and laptop | Used default timezone | Pass `ZoneId` explicitly |
| JPA timestamp differs from event timestamp | Provider/DB uses a different clock or precision | Align time sources and precision |
| Fixed `Clock` yet scheduled job never runs | Scheduler still follows real time | Control scheduler or invoke due-check logic |
| Async event arrived yet DB is still empty | Event published before listener transaction committed | Wait for repository after commit |
| Negative "no event yet" test is flaky | Listener can outrun test thread | Use barrier or assert final state |
| Tolerance keeps getting raised on CI | Masking unstable scheduling/time source | Use controlled clock, isolate integration tests |

## 14. CI Quality Gates and Architectural Boundaries

In **Spring Modulith Verification & Testing**, time verification is part of the **runtime event contract**. It complements architectural tests that verify inter-module dependencies with `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the project's root Spring Boot application class, to be replaced with the actual name. This test prevents consuming modules from improperly accessing implementation details of another module, yet **does not** verify event timestamps. Conversely, a time test can pass while module boundaries are still violated.

In CI (`mvn test` or `./gradlew test` depending on project), build a quality gate suite:

1. **Architecture:** run `ApplicationModules.verify()` to prevent dependency cycles, internal package access, and invalid module coupling.
2. **Event payload:** run `@ApplicationModuleTest` with `Clock.fixed`, verifying timestamps, TTL, IDs, and event counts.
3. **Time policies:** run unit tests for before/at/after-deadline boundaries, timezones, and precision.
4. **Async integration:** run `Scenario` waiting for result events by correlation key with bounded timeouts.
5. **Persistence integration:** verify committed state and real timestamp sources if the database generates values itself.

Stable tests should not depend on when the runner starts, the machine's timezone, or random thread ordering. Tests requiring real transaction commits must use isolated fixtures and proper cleanup rather than relying on default rollbacks.

## 15. Hands-on Exercise

Using `OrderReserved`, `ReservationService`, and `ReservationEventTests`:

1. **Fixed clock:** use `Clock.fixed(Instant.parse("2030-05-14T10:15:30Z"), UTC)`. Verify `reservedAt` equals exact t0 and `expiresAt` equals t0 + 15 minutes.
2. **TTL mutation:** intentionally change `HOLD_DURATION` in the service to 10 minutes. Verify the contract test fails without waiting in real time; revert.
3. **Swap time source:** temporarily replace `clock.instant()` with `Instant.now()`. Show why a test using a fixed instant catches dependence on the real clock.
4. **Boundaries:** test `ReservationExpiryPolicy` at `expiresAt.minusNanos(1)`, exact `expiresAt`, and `expiresAt.plusSeconds(1)`. Try changing the condition to `now.isAfter(expiresAt)` to see the exact-deadline test fail.
5. **Two orders:** reserve two different `orderId` values and verify one event per order; do not accept a total of 2 if both events belong to the same ID.
6. **Async listener:** add `ReminderPreparationListener`, enable `@EnableAsync`, use `Scenario` to wait for `ReminderScheduled` by ID, and assert `scheduledFor = t0 + 10 minutes`. Do not use `Thread.sleep`.
7. **Timezone:** pick a specific date and convert `Instant` to `Asia/Ho_Chi_Minh`. Try running under a different system timezone and demonstrate expectations remain unchanged.
8. **Database:** if the project has JPA, persist `reservedAt` from `Clock` and reload the entity. Determine the column's precision, test a real commit, and compare against the normalized timestamp.
9. **Scheduler:** design a directly invocable `expireDueReservations()` method. Create not-yet-due/due/overdue fixtures, control the clock, and assert `ReservationExpired` events are published for the exact IDs.

**Completion criteria:** tests never call `Instant.now()` for expected values in controllable business checks; never sleep to wait out expiration; detect wrong TTLs and boundary conditions; and distinguish waiting on asynchronous listeners from verifying payload timestamps.

## 16. Knowledge Check

**Question 1.** Why is `assertThat(event.occurredAt()).isEqualTo(Instant.now())` unstable?

**Answer:** Two clock reads occur at different moments, and even a nanosecond difference causes failure. Inject `Clock` and use `Clock.fixed` in tests.

**Question 2.** A test uses `Clock.fixed`, yet `@Scheduled` does not run automatically after adding 15 minutes to the expected time. Why?

**Answer:** `Clock.fixed` only determines the value returned when time is read; it does not drive the scheduler or advance real time. Test the scheduler separately or invoke due-evaluation logic with a controllable clock.

**Question 3.** If an event has `expiresAt = reservedAt + 15 minutes`, is asserting only the relationship between those two fields enough?

**Answer:** Not necessarily. Both could stem from a wrong `reservedAt` relative to the business clock. Compare `reservedAt` against the fixed instant and `expiresAt` against the fixed instant plus 15 minutes.

**Question 4.** `Scenario` waited successfully for `ReminderScheduled`. Does this prove the email was sent at the scheduled time?

**Answer:** No. It proves the listener published the matching result event within the wait limit. Actually sending on schedule is a separate contract requiring scheduler/transport tests.

**Question 5.** The application injects a fixed clock while the database uses `DEFAULT CURRENT_TIMESTAMP`. Should a test comparing the event timestamp against the DB timestamp expect exact equality?

**Answer:** No. The database has its own time source and precision. Unify the timestamp source or verify each source according to its specific contract.

**Question 6.** Why should `OrderReserved` events still be filtered by `orderId` before assertions?

**Answer:** To avoid picking up events from another order in the same test or integration flow; `hasSize(1)` after filtering also detects missing/duplicate events for that exact transaction.

## Conclusion

To **write stable assertions independent of system time**, turn business time into a controllable dependency with `java.time.Clock`. In `@ApplicationModuleTest`, use `Clock.fixed` and `PublishedEvents` to verify exact timestamps, TTLs, and correlation keys per contract. Test deadline boundaries with distinct fixed clocks instead of waiting in real time; for asynchronous listeners, use `Scenario` to wait for result events by business criteria instead of `Thread.sleep`. Finally, distinguish application clocks, DBs, schedulers, transactions, and external systems so you never claim more than your test evidence proves. Combining these checks with `ApplicationModules.verify()` helps CI quality gates catch both timing regressions and Spring Modulith boundary violations.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html)
- [Java SE 17 — Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html)
- [Java SE 17 — Duration](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Scheduling and @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
