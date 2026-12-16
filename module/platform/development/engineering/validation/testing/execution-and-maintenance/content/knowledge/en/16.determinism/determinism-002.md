# Injecting Clock to Control Current Time

Time-related tests are hard to reproduce if code directly calls `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()`. A test verifying subscription expiration might pass today and fail tomorrow; a test calculating billing dates might depend on the CI machine's timezone; a test checking token validity might cross the exact expiration moment during execution.

**Clock injection** is the practice of passing the current time source into the component under test as a dependency, rather than having business logic read the system clock directly. In Java, `java.time.Clock` provides a built-in abstraction for obtaining the current instant and timezone. In production, the application uses the system clock; in tests, you can supply `Clock.fixed(...)` to freeze time or an adjustable clock to advance time according to the scenario.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, controlling time keeps test outcomes deterministic—especially for expiries, billing schedules, business dates, retry windows, and before/after boundary rules. You must distinguish wall-clock time from elapsed time, choose explicit timezones, and test boundary values instead of relying on the real clock.

## 1. Why Reading the System Clock Directly Makes Tests Unstable

Suppose a service decides whether a subscription is still active:

```java
boolean isActive(Instant expiresAt) {
    return Instant.now().isBefore(expiresAt);
}
```

The outcome depends on when the test actually runs. If `expiresAt` is constructed with `Instant.now().plusSeconds(1)`, the test may pass or fail depending on machine speed, CI load, and scheduling delays. When execution crosses the expiry instant, the outcome changes even though source code and logical inputs have not changed.

Common problems:

- **Cannot fix the point in time:** the test cannot reliably position "now" before, exactly at, or after a threshold.
- **Execution-date dependency:** month-end, leap-year, or start-of-year logic yields different results depending on the day it runs.
- **Machine-timezone dependency:** developer laptops and CI runners may use different timezones.
- **Boundary races:** creating a timestamp and checking it afterward can cross the expiration threshold.
- **Hard-to-reproduce bugs:** a bug triggered on a specific date or hour is hard to recreate once that moment has passed.
- **Hard-to-test long durations:** testing a 30-day cycle, 1-hour token, or retry window should not require waiting in real time.

Making the time source a dependency lets tests decide what "now" is. The same input and the same clock produce repeatable results.

## 2. What `java.time.Clock` Provides

`Clock` is an abstraction in the Java Time API under the `java.time` package. It provides the current moment as an `Instant`, a timezone, and factory methods to create different time sources.

Common APIs:

| API | Purpose |
|---|---|
| `Clock.systemUTC()` | System clock using UTC. |
| `Clock.system(ZoneId)` | System clock with the specified timezone. |
| `Clock.fixed(Instant, ZoneId)` | Clock that always returns a fixed instant. |
| `Clock.offset(Clock, Duration)` | Clock returning the base clock's time plus/minus an offset. |
| `Clock.tick(Clock, Duration)` | Clock that updates only in tick increments and truncates to the previous tick boundary. |
| `clock.instant()` | Gets the current instant according to the clock as an `Instant`. |
| `clock.millis()` | Gets epoch milliseconds according to the clock. |
| `clock.getZone()` | Gets the clock's timezone. |
| `clock.withZone(ZoneId)` | Returns a clock for a different timezone backed by the same instant source. |

`Clock` is not a general-purpose timer or scheduler. It provides a wall-clock source for code reading "now". It does not control `Thread.sleep`, `ScheduledExecutorService`, framework timers, or the database clock.

## 3. Injecting Clock via Constructor

A straightforward approach is accepting `Clock` in the service constructor. Business logic uses the injected clock to read the current time.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
```

At the application composition root, provide the system clock:

```java
SubscriptionPolicy policy = new SubscriptionPolicy(Clock.systemUTC());
```

In tests, provide a fixed clock. Business code does not need to know whether the clock comes from the system or a test; it depends only on the `Clock` abstraction.

Constructor injection makes the dependency explicit and avoids global state. If the project uses Spring or another DI container, you can register a single `Clock` bean in the application configuration and inject it into services. Tests can replace the bean with a fixed clock per test context, but avoid sharing a mutable clock across tests running in parallel.

## 4. Replacing Direct `now()` Calls

Parameterless `now()` APIs typically read the system clock. When time control is needed, use the overloads that accept `Clock`:

```java
Instant createdAt = Instant.now(clock);
LocalDate businessDate = LocalDate.now(clock);
LocalDateTime localTimestamp = LocalDateTime.now(clock);
ZonedDateTime zonedTimestamp = ZonedDateTime.now(clock);
```

Other types such as `OffsetDateTime` also provide overloads accepting a clock. Choose the temporal type that matches the business meaning:

- Use `Instant` for an absolute point on the timeline.
- Use `LocalDate` for a business calendar date without a specific time of day, such as an invoice date in a local calendar.
- Use `ZonedDateTime` when you need an instant with timezone/zone rules.
- Use `OffsetDateTime` when you need to preserve the UTC offset at recording time.
- Use `LocalDateTime` only when timezone context is determined elsewhere; by itself it does not represent an absolute instant.

Avoid mixing `Instant.now(clock)` with parameterless `LocalDate.now()` in the same logic. Part of the code would use controlled test time while the rest still reads the real clock, making results nondeterministic.

## 5. Using `Clock.fixed()` to Freeze Time

`Clock.fixed()` is the simplest choice for most tests. It always returns the same `Instant`, regardless of how long the test takes to run.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-06-15T10:30:00Z"),
    ZoneOffset.UTC
);
```

Every call to `fixedClock.instant()` returns `2026-06-15T10:30:00Z`. Tests can use the same clock to verify timestamp creation, expiration calculation, or business date selection.

Example checking whether a subscription is active:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void subscriptionIsActiveBeforeExpiry() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-06-15T10:30:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);

    boolean active = policy.isActive(
        Instant.parse("2026-06-15T10:30:01Z")
    );

    assertTrue(active);
}
```

No `Thread.sleep()` is needed to wait for the clock to reach the desired time. The test fixes time from the moment the clock is created.

## 6. Testing Boundaries Before, Exactly At, and After Expiry

Time bugs frequently occur in comparison operators. You must verify precisely whether the expiry instant itself is still valid or expired.

For example, suppose the contract states a subscription is active when `now < expiresAt`, meaning it expires at exactly `expiresAt`:

```java
public boolean isActive(Instant expiresAt) {
    return clock.instant().isBefore(expiresAt);
}
```

Test all three boundary points:

```java
@Test
void checksExpiryBoundary() {
    Instant expiry = Instant.parse("2026-06-15T10:30:00Z");

    assertTrue(new SubscriptionPolicy(
        Clock.fixed(expiry.minusNanos(1), ZoneOffset.UTC)
    ).isActive(expiry));

    assertFalse(new SubscriptionPolicy(
        Clock.fixed(expiry, ZoneOffset.UTC)
    ).isActive(expiry));

    assertFalse(new SubscriptionPolicy(
        Clock.fixed(expiry.plusNanos(1), ZoneOffset.UTC)
    ).isActive(expiry));
}
```

This example clearly defines the condition as exclusive at the expiry instant. If the business rule specifies validity through the end of the day or inclusive of the exact final instant, adjust the expected results and comparison operator to match the contract. Do not assume `isBefore`, `isAfter`, or `equals` is right without verifying boundary semantics.

## 7. Using `Clock.offset()` for Time-Shifted Scenarios

`Clock.offset()` creates a clock whose time equals the base clock plus a `Duration`. It is useful when simulating a clock running ahead or behind by a fixed offset without writing a custom implementation.

```java
Clock baseClock = Clock.fixed(
    Instant.parse("2026-06-15T10:30:00Z"),
    ZoneOffset.UTC
);

Clock oneDayLater = Clock.offset(baseClock, Duration.ofDays(1));
Clock oneHourEarlier = Clock.offset(baseClock, Duration.ofHours(-1));
```

`oneDayLater.instant()` returns the instant 24 hours after the base clock. This is a duration offset, not a "next calendar day" rule in every timezone. When testing business dates, use `LocalDate`/`ZonedDateTime` with the appropriate zone rather than assuming a calendar day is always 24 hours.

`Clock.offset()` fits tests with one or a few fixed points. If you need to advance time multiple times within the same test, a mutable test clock may be easier to read.

## 8. Creating a MutableClock to Advance Time in Tests

`Clock.fixed()` cannot change after creation. For tests that need to check behavior before and after multiple thresholds, you can create a test-only `Clock` implementation. The following example uses `AtomicReference` so updating the instant is safer when multiple threads read the clock within one test.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)), zone);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    void setInstant(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

`MutableClock` is a test utility and should not be used as the default production clock. `withZone()` shares the same instant source while returning a clock with a different zone; this aligns with the `Clock` contract, where the zone governs converting instants to local dates/times rather than altering the absolute instant.

Example advancing time past a 30-day expiration:

```java
@Test
void subscriptionExpiresAfterThirtyDays() {
    Instant start = Instant.parse("2026-01-01T00:00:00Z");
    MutableClock clock = new MutableClock(start, ZoneOffset.UTC);
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);
    Instant expiry = start.plus(Duration.ofDays(30));

    assertTrue(policy.isActive(expiry));

    clock.advance(Duration.ofDays(30));

    assertFalse(policy.isActive(expiry));
}
```

The test runs instantaneously; there is no need to wait 30 real days. When tests run in parallel, create a separate `MutableClock` per test or per fixture. Never share a static mutable clock across tests because one test could advance time for another.

## 9. Placing the Clock at the Composition Root with Clear Production Configuration

The application should instantiate the clock at its dependency configuration point and pass it down to services. Example:

```java
public final class Application {
    public static void main(String[] args) {
        Clock clock = Clock.systemUTC();
        SubscriptionPolicy subscriptionPolicy =
            new SubscriptionPolicy(clock);

        // Initialize the remaining components with the appropriate shared time source.
    }
}
```

Using `Clock.systemUTC()` is generally convenient for absolute timestamps and persistence. If logic requires a local date, convert the instant to the business zone explicitly instead of relying on the machine's default timezone.

In an application with multiple services, a single immutable system clock can be shared. In tests, create an isolated clock per test context or scope. You do not need to inject a clock into every class; only inject it into components that actually read the current time. Pure functions can accept `Instant now` or `LocalDate businessDate` as inputs when that makes the contract simpler.

## 10. Distinguishing UTC, Timezones, and Business Dates

`Instant` represents an absolute point in time. `ZoneId` supplies the rules for converting that instant into local date/time. `Clock` carries both the instant source and the zone used when creating local types.

Example:

```java
Instant instant = Instant.parse("2026-06-15T17:00:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.fixed(instant, businessZone);

LocalDate date = LocalDate.now(clock);
ZonedDateTime dateTime = ZonedDateTime.now(clock);
```

For the instant above, the local date and time are computed using the rules of `Asia/Ho_Chi_Minh`. If the CI machine runs in UTC while the code uses `Clock.systemDefaultZone()`, `LocalDate.now()` could return a different date than a developer's machine near midnight.

Guidelines:

- Store system timestamps as `Instant` or types with offset/zone per contract.
- Choose `ZoneId` based on the business domain, such as the store's or market's timezone.
- Do not use the OS default timezone as an implicit business rule.
- Convert instants to local date/time at boundaries where display or calendar scheduling is required.
- Log the timezone in logs/reports whenever local time matters.

## 11. Testing DST and Calendar Days

A calendar day in a given timezone is not always 24 hours long. During transitions into or out of Daylight Saving Time (DST), a local day may be shorter or longer. Certain local times may not exist or may occur twice on the transition day.

Therefore, distinguish carefully:

- **Duration:** "after 24 hours" is typically represented with `Duration.ofHours(24)` on the timeline.
- **Next calendar day:** "tomorrow at the same local time" must be computed using `LocalDate`/`ZonedDateTime` and `ZoneId`.
- **Start of business day:** use `LocalDate.atStartOfDay(zone)` to apply the zone's rules for that date.

Example:

```java
ZoneId zone = ZoneId.of("America/New_York");
ZonedDateTime start = ZonedDateTime.of(
    2026, 3, 7, 12, 0, 0, 0, zone
);

ZonedDateTime afterTwentyFourHours = start.plus(Duration.ofHours(24));
ZonedDateTime sameLocalTimeNextDay = start.plusDays(1);
```

In regions with DST, the two results can differ in local hour. Using a specific date in the example only illustrates how to tell them apart; real tests should select transitions from `ZoneRules` for the target zone and pinned JDK. Do not hard-code the assumption that every day has 86,400 seconds.

DST tests should define the expected behavior when a local time falls in a gap or overlap. The `ZonedDateTime` API has default handling rules, but business logic may require a different policy, such as picking the earlier/later offset or rejecting nonexistent times. Document that policy as the expected result.

## 12. Controlling Time in Expiry, Tokens, and Sessions

Expiration rules should compare absolute instants against an injected clock. Example:

```java
public boolean isTokenValid(Instant expiresAt) {
    Instant now = clock.instant();
    return now.isBefore(expiresAt);
}
```

Cases to include:

- Token is still valid before expiry.
- Token expires exactly at expiry per the defined exclusive/inclusive rule.
- Token is expired after expiry.
- Token has a missing `expiresAt` or invalid value per contract.
- Clock skew handling according to policy if the system tolerates skew.
- Refresh token and access token having distinct thresholds.

If the system allows a few seconds of clock skew between services, that tolerance threshold must be an intentional, tested rule. Do not add a grace period merely to make tests pass. For externally issued tokens, verification time also depends on the issuer/resource server's clock and library configuration; a unit test using a fake clock in your service does not by itself verify the provider's clock.

## 13. Controlling Billing Dates, Invoicing, and Reporting Periods

Billing logic is often sensitive to month-end, start-of-month, leap years, and the customer/organization timezone.

Cases to check:

- First and last day of the period.
- Months with 28, 29, 30, and 31 days.
- February 29 in a leap year and the rule for adding one year from that date.
- Times near midnight in the business timezone.
- Calendar-based billing periods vs. fixed-duration cycles.
- Whether period start/end bounds are inclusive or exclusive.
- Timezone or daylight-saving rule changes if the market observes DST.

For instance, if a report queries data in the interval `[start, end)`, tests should verify that a record at exactly `start` is included and a record at exactly `end` is excluded. Using half-open intervals prevents consecutive periods from double-counting at boundaries.

Do not use `Duration.ofDays(30)` as a substitute for "one calendar month" when business rules require calendar months. Use `Period.ofMonths(1)` or `LocalDate.plusMonths(1)` according to the agreed month-end rule. `Duration` represents elapsed time; `Period` represents calendar years/months/days.

## 14. Do Not Use Clock to Measure Execution Duration

`Clock` models wall-clock time, which can be adjusted by NTP, administrators, or system clock changes. It is not suitable for measuring elapsed time or timeouts that require monotonicity.

To measure elapsed duration on the JVM, use `System.nanoTime()`:

```java
long started = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - started;
```

`nanoTime()` is only for measuring differences within the same process; never store its absolute value as a timestamp or compare it across machines. If timeout/duration logic needs deterministic testing, inject a separate abstraction such as `Ticker`/monotonic time source and supply a fake ticker in tests.

Clearly separate the two needs:

| Need | Appropriate Source |
|---|---|
| "What date is it today?" | `Clock` and `LocalDate` |
| "When does the token expire?" | `Clock` and `Instant` |
| "Has the deadline passed?" | `Clock` compared with an `Instant` deadline |
| "How long did the request take?" | `System.nanoTime()` or a monotonic ticker |
| "Wait at most 2 seconds while polling?" | Timeout based on monotonic time or framework wait mechanism |
| "Run a task after 5 minutes?" | Scheduler/timer abstraction; `Clock` alone does not drive a scheduler |

Do not replace `System.nanoTime()` with `Clock.instant()` for measuring runtime duration. If the wall clock jumps backward or forward, subtracting timestamps can be wrong or negative.

## 15. Clock Injection Does Not Automatically Drive Schedulers or Sleep

A common misconception is that injecting `Clock.fixed()` makes the entire application "time-travel". `Clock` only affects code that explicitly reads from that clock.

It does not automatically:

- Make `Thread.sleep()` finish immediately.
- Advance `ScheduledExecutorService` to a task's execution time.
- Control internal timers of frameworks or third-party libraries.
- Change the clock of databases, message brokers, or external providers.
- Trigger scheduled jobs simply because the clock's instant was advanced.
- Alter timestamps generated autonomously by other systems.

When testing schedules or retry schedulers, inject a scheduler abstraction or use the appropriate virtual-time scheduler from the framework. When testing a consumer waiting for messages, use a broker/test harness and bounded polling; do not assume changing the clock causes immediate message delivery.

With reactive streams or frameworks offering virtual schedulers, control both the clock and the scheduler if the logic uses both wall-clock time and timers. The two concepts are related but have distinct responsibilities.

## 16. Avoiding Static Mutable Clocks and Global Time Overrides

Some projects introduce a mutable `static Clock` for tests or use static mocking on `Instant.now()`. This easily causes tests to interfere with one another when run in parallel.

Risks:

- Test A sets the clock to next month while Test B is checking today's date.
- A test fails before resetting the clock, leaving subsequent tests with fake time.
- Parallel execution shifts ordering and produces hard-to-reproduce failures.
- Production code may accidentally depend on test-only hooks.
- Other libraries or classes still read the system clock, causing inconsistent time across the application.

Prefer constructor injection or test-scoped dependencies. If legacy tests must mutate global state, serialize those tests, restore state in `finally`/extension teardown, and document the limitation. This should be a transitional measure, not the default design.

## 17. Checking Clock Skew Across Services

In distributed systems, each host has its own system clock. NTP helps synchronize clocks, but it does not guarantee every machine always holds the exact same instant. An event created in Service A may be processed in Service B with slightly skewed timestamps.

Tests should clarify:

- Which service is the authoritative source for business timestamps?
- Does the system compare absolute `Instant` values or local times?
- Is there a clock-skew tolerance, and at which boundary is it enforced?
- Does event ordering rely on timestamps, sequence numbers, or broker offsets?
- Can duplicate or backward timestamps occur?

Do not use timestamps from two separate hosts as proof of absolute ordering unless the system enforces corresponding synchronization guarantees. For business ordering, sequence/version numbers or broker offsets are usually more reliable than comparing raw timestamps.

Clock injection in unit tests verifies a single service's logic, but it does not replace integration tests covering time synchronization, NTP configuration, database timestamps, or provider clocks.

## 18. Wiring Clock into JUnit Fixtures

If multiple tests share the same instant, a factory or fixture can supply a fixed clock. Each test should receive its own instance if the clock is mutable.

```java
class SubscriptionPolicyTest {
    private static final Instant NOW =
        Instant.parse("2026-06-15T10:30:00Z");

    private Clock clock;
    private SubscriptionPolicy policy;

    @BeforeEach
    void setUp() {
        clock = Clock.fixed(NOW, ZoneOffset.UTC);
        policy = new SubscriptionPolicy(clock);
    }

    @Test
    void isActiveBeforeExpiry() {
        assertTrue(policy.isActive(NOW.plusSeconds(1)));
    }

    @Test
    void isInactiveAtExpiry() {
        assertFalse(policy.isActive(NOW));
    }
}
```

A fixed clock is immutable and safe to share, yet creating the dependency in setup still makes each test's time explicit. With `MutableClock`, always reset or instantiate a new one in `@BeforeEach`; never allow an instant from a prior test to leak unexpectedly.

## 19. Using Parameterized Tests for Time Boundaries

Boundary values can be verified using parameterized tests to reduce duplication and clarify rules:

```java
@ParameterizedTest
@CsvSource({
    "2026-06-15T10:29:59.999999999Z, true",
    "2026-06-15T10:30:00Z, false",
    "2026-06-15T10:30:00.000000001Z, false"
})
void validatesSubscriptionAtExpiryBoundary(String nowText, boolean expected) {
    Instant now = Instant.parse(nowText);
    Instant expiry = Instant.parse("2026-06-15T10:30:00Z");
    SubscriptionPolicy policy = new SubscriptionPolicy(
        Clock.fixed(now, ZoneOffset.UTC)
    );

    assertEquals(expected, policy.isActive(expiry));
}
```

The example requires the corresponding JUnit Jupiter parameterized test imports. The sample values test one nanosecond before and after expiry. If business precision is only milliseconds or seconds, test at the precision of the system and storage types; do not assert higher precision than the application can preserve.

## 20. Time Precision and Rounding

Not all system clocks provide nanosecond precision even though `Instant` supports nanosecond fields. Actual resolution depends on the OS, JVM, and time source. Database columns may also store timestamps with lower precision.

When writing tests:

- Identify the timestamp precision in the database, API, and domain model.
- Compare according to the precision specified by the contract.
- Avoid equality assertions between two timestamps generated from two separate clock reads.
- If a shared timestamp is required, read it once and pass that value down to subsequent operations.
- Do not use `Clock.tick()` expecting higher system clock precision; a tick clock only truncates instants to tick boundaries and reduces observable resolution.

For example, if the database stores milliseconds, tests should not require a round-trip to preserve nanoseconds. Normalize expected values to milliseconds or compare within the documented tolerance.

## 21. Clock in APIs, Persistence, and Auditing

Clock injection also helps produce consistent timestamps across multiple records in a single operation. Rather than calling `Instant.now()` multiple times, the service reads once:

```java
Instant occurredAt = clock.instant();

Order order = orderRepository.create(command, occurredAt);
OutboxEvent event = outboxRepository.append(
    "OrderPlaced",
    order.id(),
    occurredAt
);
```

This ensures the order and the outbox event share the same timestamp source and avoids unnecessary drift. If database-generated timestamps are required, tests must treat the database as the authoritative source and verify via integration tests; Java's `Clock` does not control `CURRENT_TIMESTAMP` inside the database.

For audit logs, record instants in UTC and retain metadata about the actor, correlation ID, event ID, and timestamp source. Do not use a zone-less local date/time as the sole timestamp for distributed auditing.

## 22. End-to-End Example: Subscription Expiring by Local Date

Suppose a service plan remains active until the start of the next day in the customer's timezone. This rule differs from "add exactly 24 hours".

**Design**

```java
public final class DailyAccessPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    public DailyAccessPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public boolean isAllowedUntil(LocalDate validThrough) {
        LocalDate today = LocalDate.now(clock.withZone(businessZone));
        return !today.isAfter(validThrough);
    }
}
```

**Test**

```java
@Test
void allowsAccessOnLastValidBusinessDate() {
    Instant now = Instant.parse("2026-06-15T17:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    DailyAccessPolicy policy = new DailyAccessPolicy(clock, zone);

    assertTrue(policy.isAllowedUntil(LocalDate.of(2026, 6, 16)));
}
```

This example demonstrates converting an instant to a local date. In practice, clarify whether "valid through date" includes the entire day or expires at the start of the following day; if an exact expiry instant is needed, compute `validThrough.plusDays(1).atStartOfDay(zone).toInstant()` and compare against `clock.instant()`. Tests should cover immediately before and exactly at the expiry instant.

## 23. Common Mistakes When Injecting Clock

- **Injecting Clock into only one layer:** another layer still calls `Instant.now()` or `LocalDate.now()` directly, leaving tests without full control over the logic.
- **Using `Clock.systemDefaultZone()` in business logic:** outcomes depend on OS/runner configuration.
- **Using `LocalDateTime` as an absolute timestamp:** lacking a zone/offset makes the instant ambiguous.
- **Using `Duration.ofDays(1)` instead of a calendar day:** wrong when the timezone observes DST or business rules use calendar days.
- **Using Clock to measure timeouts:** wall clocks can jump; elapsed time requires a monotonic source.
- **Assuming a fixed clock controls schedulers:** timers and background tasks still run on their own schedulers.
- **Sharing a mutable clock across parallel tests:** other tests can alter "now".
- **Static-mocking `now()` everywhere:** creates global state, is hard to maintain, and may miss third-party libraries.
- **Failing to test the exact expiry boundary:** testing only far from the boundary misses `isBefore`/`isAfter` off-by-one bugs.
- **Ignoring precision:** tests expect nanoseconds when the database or API only stores milliseconds.
- **Assuming service clocks are strictly synchronized:** distributed timestamps can skew or collide.
- **Letting clients control the server clock:** user requests must not be trusted as the authoritative time source for security or business logic.

## 24. Checklist for Controlling Time in Tests

**Code Design**

- [ ] Components needing time receive `Clock` via constructor/DI or accept the instant as input.
- [ ] No parameterless `now()` calls exist in logic requiring deterministic control.
- [ ] Appropriate temporal types are used: `Instant`, `LocalDate`, `ZonedDateTime`, or `OffsetDateTime`.
- [ ] Production clock is explicitly configured; business timezones do not rely on machine defaults.
- [ ] Wall-clock time is separated from monotonic elapsed time and schedulers.

**Test Design**

- [ ] `Clock.fixed()` is used for tests with a single deterministic timestamp.
- [ ] Isolated `MutableClock` instances are used for tests that need to advance time.
- [ ] Boundaries before, at, and after expiry/deadline are tested.
- [ ] Month-end, leap-year, timezone, and DST cases are covered where relevant.
- [ ] Expected precision matches API and database capabilities.
- [ ] No `sleep` or real-time waiting is used to verify date/time logic.

**Operations and Traceability**

- [ ] Mutable clocks are not shared between parallel tests.
- [ ] Timezone, instant, run ID, and build are recorded when time affects results.
- [ ] External timestamp sources such as databases or providers are tested within integration scope.
- [ ] Schedulers/virtual time are controlled separately when testing jobs or timers.
- [ ] Clients or untrusted data cannot dictate the server's current time.

Injecting `Clock` turns current time from an external variable into a controllable dependency. Use the system clock at the composition root, fixed clocks for simple tests, and isolated mutable clocks when stepping across multiple points in time; pick business-appropriate timezones and test boundaries explicitly. At the same time, use monotonic time for elapsed durations and scheduler abstractions for timed tasks. Organized this way, time-based tests remain fast, deterministic, and reproducible in CI/CD.
