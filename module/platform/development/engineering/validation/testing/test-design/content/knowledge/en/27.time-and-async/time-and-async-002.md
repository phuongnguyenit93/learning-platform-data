# Choosing Fake Time and Clocks for Time-Based Behavior

Many business rules depend on a point in time: discount codes expiring, login sessions timing out, orders being cancellable only within a time window, task schedules, retry delays, or cached data with expiration. If code reads the system clock directly in multiple places, tests become hard to reproduce and prone to flakiness. A test might pass in the morning yet fail after midnight, when run in a different timezone, or when the CI machine adjusts its clock.

In Java, you can control the current point in time by injecting **java.time.Clock** into the component under test. Tests use a fixed clock to check a deterministic instant, or an adjustable clock to simulate time advancing. For asynchronous behavior, you also need to control the scheduler or timer; replacing `Clock` alone does not cause a waiting task to execute.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson guides choosing a time model, injecting `Clock` into your design, testing time boundary values, handling timezones and DST, distinguishing calendar time from elapsed time, and testing retries/timers without relying on real sleeps. The goal is to turn time-based rules into test cases with explicit input times, actions, expected results, and reproducibility.

## 1. Why Fake Time?

A test that depends directly on system time can suffer from these issues:

- **Non-determinism:** results vary by the date, time, or timezone of the machine running the test.
- **Hard to test boundaries:** difficult to execute right at expiration or immediately before/after a deadline.
- **Slow:** tests must wait seconds, minutes, or hours to observe a task.
- **Flaky:** tests depend on CPU load, thread scheduling, GC, or system latency.
- **Hard to reproduce:** bugs only appear on a particular date, during a DST transition, or when the system clock is adjusted.
- **Hard to isolate:** tests may accidentally send emails, charge payments, purge data, or trigger real jobs when time reaches a milestone.

For example, a promo code has an `expiresAt` field. If logic calls `Instant.now()` directly, tests must rely on the real clock and struggle to verify the exact condition at `expiresAt`. If the logic receives a `Clock` externally, tests can pin the time immediately before, right at, and immediately after the expiration boundary.

Faking time does not mean faking every time mechanism with a single tool. You must identify whether the code uses calendar time, elapsed time, a timer, or a scheduler. Each requires an appropriate control point.

## 2. Distinguishing Time Concepts in Java

The Java Time API provides several types with distinct meanings. Choosing the wrong type can produce wrong tests even when `Clock` is controlled.

| Type | Meaning | When to Use |
|---|---|---|
| Instant | An absolute point on the UTC timeline | Created/updated timestamps, expiration instants |
| LocalDate | Calendar date without time or timezone | Birthdates, business days, effective dates |
| LocalTime | Time of day without date or timezone | Opening hours, shift start times |
| LocalDateTime | Local date and time without a timezone attached | Local schedule data before applying a `ZoneId` |
| ZonedDateTime | Date and time with timezone and regional rules | Regional schedules, DST |
| OffsetDateTime | Date and time with a specific UTC offset | Exchanging timestamps with offsets |
| Duration | Time span in seconds/nanoseconds | Timeouts, TTL, wait intervals |
| Period | Calendar span in years/months/days | Monthly terms, age, billing cycles |
| ZoneId | Regional timezone or offset | Interpreting local dates and times |
| Clock | Provider of the current instant and zone | Injecting time into code and tests |

### Instant and LocalDateTime Are Not Interchangeable

`Instant` represents a unique point in time. `LocalDateTime` is just a date and time on a local wall clock, which does not identify an absolute instant without a timezone or offset.

For example, 09:00 on June 15 in Ho Chi Minh City and 09:00 on the same day in London are two different instants. If an appointment is stored as a `LocalDateTime` without saving the `ZoneId`, the system may not know which timezone the user meant.

### Duration and Period

`Duration` represents an elapsed amount of time. `Period` represents a calendar span such as one month or one calendar day. A calendar day in a region with DST transitions does not necessarily last exactly 24 hours.

Example:

~~~java
Duration elapsed = Duration.ofHours(24);
Period calendarMonth = Period.ofMonths(1);
~~~

Do not use `Duration.ofDays(30)` as a substitute for "one calendar month" if the business rule truly refers to a month. Likewise, do not use `Period.ofDays(1)` to measure an actual 24-hour timeout.

## 3. Clock as an Abstraction for the Current Time

`java.time.Clock` is an abstract class providing:

- `instant()`: the current instant.
- `getZone()`: the clock's timezone.
- `withZone(zone)`: a clock representing the same time source in a different timezone.

The `now()` methods in the Java Time API have overloads accepting `Clock`, such as `Instant.now(clock)`, `LocalDate.now(clock)`, and `ZonedDateTime.now(clock)`. As a result, code can obtain time from an injected source instead of reading the system clock directly.

### Example Design Depending on Clock

~~~java
import java.time.Clock;
import java.time.Instant;

public final class CouponPolicy {
    private final Clock clock;

    public CouponPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

The rule in this example defines a coupon as expired when the current time is equal to or after `expiresAt`. This comparison makes the time boundary explicit. If the contract specifies the coupon remains valid right at `expiresAt`, the condition must be defined differently and tests must reflect the exact policy.

### Injecting Clock via Constructor

Constructor injection is usually easy to understand and test:

~~~java
public final class SessionService {
    private final Clock clock;
    private final SessionRepository repository;

    public SessionService(Clock clock, SessionRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }
}
~~~

The application's composition root creates the real `Clock` and passes it to components that need time. In tests, create a fixed or adjustable `Clock`. This avoids having each class instantiate a different `Clock` and making tests hard to control.

### Do Not Create System Clocks Inside Methods

If code calls `Clock.systemUTC()` or `Instant.now()` inside business logic, tests still depend on real time. Create the `Clock` in the configuration layer and pass it in. For a small application, a single shared `Clock` singleton may suffice.

You do not need to pass `Clock` into every class. Only components whose behavior depends on the current time need to receive it. Passing `Clock` through many classes that do not use time adds unnecessary complexity to the design API.

## 4. System Clocks for Production Environments

`Clock.systemUTC()` creates a clock using the system clock in UTC. `Clock.system(zone)` creates a clock using the system clock with the specified `ZoneId`. Both read real time.

~~~java
Clock utcClock = Clock.systemUTC();
Clock businessClock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Prefer UTC for absolute timestamps. Use a business-region `ZoneId` when converting instants into local dates or times. Avoid implicitly relying on the host machine's default timezone via `Clock.systemDefaultZone()` if business rules require a specific region.

### A Clock's Timezone Does Not Change Its Instant

Two clocks sharing the same `Instant` source but with different zones return the same instant, while conversions to `LocalDate` or `ZonedDateTime` may yield different results.

~~~java
Instant moment = Instant.parse("2026-12-10T16:00:00Z");
Clock utc = Clock.fixed(moment, ZoneOffset.UTC);
Clock hcm = utc.withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

Instant sameMoment = hcm.instant();
LocalDate hcmDate = LocalDate.now(hcm);
~~~

`sameMoment` remains the exact same absolute instant. `hcmDate` is calculated based on the date in the Ho Chi Minh City timezone.

## 5. Clock.fixed: Pinning Time in Tests

`Clock.fixed(instant, zone)` returns a clock that always supplies the same `Instant`. This is the simplest choice for tests that do not need time to advance.

~~~java
Instant now = Instant.parse("2026-06-15T03:00:00Z");
Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);

CouponPolicy policy = new CouponPolicy(fixedClock);
~~~

### When to Use Clock.fixed?

- Checking whether a discount code is valid or expired.
- Checking timestamps written to an entity.
- Checking the current date in a business timezone.
- Checking start-date and end-date conditions.
- Checking billing-period selection logic.
- Checking date-based filenames or partitions.
- Checking API responses for accurate timestamps.

### Advantages

- Reproducible results.
- No need to wait in real time.
- Boundary tests can use an exact instant.
- Easy to read with minimal setup code.

### Limitations

`Clock.fixed` does not advance on its own. If code needs to measure an interval between two clock reads, both reads return the same instant. Therefore, tests for retries, timeouts, or TTL may need an adjustable clock or a separate abstraction for a scheduler/ticker.

## 6. Clock.offset: Simulating Time Skew Relative to a Base Clock

`Clock.offset(baseClock, duration)` creates a clock whose instant equals the base clock plus a `Duration`. It is useful when you want to simulate time in the future or past without altering the original clock source.

~~~java
Clock base = Clock.fixed(
    Instant.parse("2026-06-15T03:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
Clock oneDayEarlier = Clock.offset(base, Duration.ofDays(-1));
~~~

Because the base clock in the example is fixed, the offset clocks are also fixed. If `baseClock` is a system clock, the offset clock still ticks along with the base clock while always adding the specified offset.

### When to Use Offset?

- Testing logic in the future or past with a simple offset.
- Generating test data with timestamps offset from the present.
- Simulating a dependent system's clock with a known drift.

Do not use `offset` to simulate a clock running faster/slower proportionally or jumping across multiple controlled checkpoints. For those cases, use an adjustable clock or a dedicated time model.

## 7. Clock.tick: Rounding Time to Ticks

`Clock.tick(baseClock, tickDuration)` creates a clock that only observes time in discrete ticks. Returned values are rounded down to the tick. For example, with a 1-second tick, instants within the same second are observed as the same second boundary.

A tick clock is useful when an application intentionally buckets time to a certain resolution. It is not the primary tool for controlling time in tests:

- It does not allow tests to set time to an arbitrary instant.
- It can cause confusion at boundaries due to rounding.
- Some implementations may cache tick values.

If you need to test immediately before, at, and after a point in time, use `Clock.fixed` or an adjustable clock. Only use `Clock.tick` when the tick-rounding behavior itself is what you are testing.

## 8. Building an Adjustable Clock in Tests

An adjustable (*mutable/adjustable*) clock allows tests to set the point in time and advance it without waiting for the real clock. Java does not provide a standard `MutableClock` in `java.time`, but you can create a test-only subclass extending `Clock`.

Example:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public AdjustableClock(Instant initialInstant, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initialInstant)),
             Objects.requireNonNull(zone));
    }

    private AdjustableClock(
            AtomicReference<Instant> current,
            ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(current, Objects.requireNonNull(newZone));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void set(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration);
        current.updateAndGet(value -> value.plus(duration));
    }
}
~~~

`AtomicReference` keeps reading and updating the instant thread-safe when tests involve concurrent thread access. `withZone` returns a clock with a different zone that shares the same underlying instant source, matching the semantics of viewing the same clock through another timezone.

### Usage

~~~java
Instant start = Instant.parse("2026-06-15T03:00:00Z");
AdjustableClock clock =
    new AdjustableClock(start, ZoneOffset.UTC);

assertEquals(start, clock.instant());

clock.advance(Duration.ofMinutes(5));
assertEquals(start.plus(Duration.ofMinutes(5)), clock.instant());

clock.set(Instant.parse("2026-06-16T00:00:00Z"));
~~~

An adjustable clock is suitable for tests that step across multiple timestamps. Use it only in test support code; never use it to replace the production clock. If backward time jumps are allowed via `set`, check whether that backward behavior is genuinely needed and capable of exposing code defects.

### Shared Usage Conventions

- Create a separate clock per test to prevent state leakage.
- Set the initial instant explicitly.
- Specify the zone explicitly.
- Only call `advance` when the test intends to simulate time passing.
- Do not share a mutable clock across tests running in parallel.
- Do not advance the clock on one thread while assertions on another thread are unsynchronized.

## 9. Testing Expiration Times and Boundary Values

For an expiration timestamp `expiresAt`, the basic cases are:

1. Immediately before `expiresAt`.
2. Exactly at `expiresAt`.
3. Immediately after `expiresAt`.

Example rule "expired at or after the timestamp":

~~~java
boolean expired(Instant now, Instant expiresAt) {
    return !now.isBefore(expiresAt);
}
~~~

Tests must verify the exact boundary condition. Do not just test a time hours away from the boundary, as such a test cannot distinguish `>` from `>=`.

| Test | now | Expectation for "expired at or after boundary" rule |
|---|---|---|
| EXP-01 | `expiresAt` minus 1 nanosecond | Still valid |
| EXP-02 | Equal to `expiresAt` | Expired |
| EXP-03 | `expiresAt` plus 1 nanosecond | Expired |

### JUnit 5 Example with Clock.fixed

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CouponPolicyTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-06-15T03:00:00Z");

    @Test
    void remainsValidImmediatelyBeforeExpiry() {
        Clock clock = Clock.fixed(
            EXPIRY.minusNanos(1), ZoneOffset.UTC);

        assertFalse(new CouponPolicy(clock).isExpired(EXPIRY));
    }

    @Test
    void expiresAtTheExactBoundary() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);

        assertTrue(new CouponPolicy(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredImmediatelyAfterBoundary() {
        Clock clock = Clock.fixed(
            EXPIRY.plusNanos(1), ZoneOffset.UTC);

        assertTrue(new CouponPolicy(clock).isExpired(EXPIRY));
    }
}
~~~

### Start-of-Validity Boundary

For `validFrom`, determine whether validity starts right at the timestamp or only strictly after it. If the rule is that the current time is equal to or after `validFrom` and before `expiresAt`, the validity window can be expressed as:

~~~java
boolean isActive(Instant now, Instant validFrom, Instant expiresAt) {
    return !now.isBefore(validFrom) && now.isBefore(expiresAt);
}
~~~

In this example, the validity window includes `validFrom` but excludes `expiresAt`. Tests need four points: immediately before `validFrom`, right at `validFrom`, immediately before `expiresAt`, and right at `expiresAt`.

### Do Not Use Sleep to Reach Boundaries

Do not write tests that wait until expiration using `Thread.sleep()`. Instead, construct a clock at the target timestamp or advance an adjustable clock. Tests run faster, are exact, and do not depend on machine scheduling.

## 10. Calendar Time and Business Timezones

Many requirements are phrased in local dates or times rather than UTC timestamps. Examples:

- Orders can be cancelled before 17:00 store local time.
- Daily summary reports follow the branch's timezone.
- Work shifts start at 08:30 local calendar time.
- Invoices are due on the last day of the month.

For these rules, `ZoneId` must be specified. Using UTC for all calculations can shift business dates by one day in certain timezones.

### Creating a Clock in a Business Timezone

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.fixed(
    Instant.parse("2026-06-15T17:30:00Z"),
    businessZone
);

LocalDate businessDate = LocalDate.now(businessClock);
ZonedDateTime businessTime = ZonedDateTime.now(businessClock);
~~~

When testing dates, use a `Clock` with an explicit zone and assert against `LocalDate` or `ZonedDateTime` per the requirement. Do not rely on the default timezone of a developer's machine or CI runner.

### Regional ZoneId vs. Fixed ZoneOffset

`ZoneOffset.UTC` or `+07:00` represents a fixed offset. A `ZoneId` such as `Europe/Paris` or `America/New_York` includes regional rules that can change historically and across DST.

If the business rule says "local time at the Paris branch," use a regional `ZoneId`. If the contract only specifies a timestamp with a fixed offset, `OffsetDateTime` may be appropriate. Do not replace a regional `ZoneId` with a fixed offset when DST compliance is needed.

## 11. Testing Daylight Saving Time (DST) Transitions

In regions observing Daylight Saving Time, local clocks may:

- **Skip an hour interval:** some `LocalDateTime` values do not exist when springing forward to DST.
- **Repeat an hour interval:** some `LocalDateTime` values occur twice when falling back to standard time.

`ZoneRules` can return the number of valid offsets for a `LocalDateTime`:

- 0 offsets: the local time falls in a skipped gap.
- 1 offset: a normal local time.
- 2 offsets: a repeated local time (overlap).

### Why Should Tests Care?

A schedule set for 02:30 may not exist on the DST spring-forward day in some regions. A schedule at 01:30 may occur twice on the fall-back day. Without an explicit system policy, jobs might be skipped or executed twice.

### Determine the Policy Before Writing Tests

For times falling in a gap:

- Shift to the next valid time?
- Skip that run?
- Report a configuration error?

For times falling in an overlap:

- Run on the first occurrence?
- Run on the second occurrence?
- Run both times?

No single choice fits every product. The rule must be determined by scheduling requirements and business consequences.

### Example: Inspecting ZoneRules

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime gapTime = LocalDateTime.of(2026, 3, 29, 2, 30);
LocalDateTime overlapTime = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> gapOffsets =
    zone.getRules().getValidOffsets(gapTime);
List<ZoneOffset> overlapOffsets =
    zone.getRules().getValidOffsets(overlapTime);

assertTrue(gapOffsets.isEmpty());
assertEquals(2, overlapOffsets.size());
~~~

This example uses `Europe/Paris` DST rules for 2026: 02:30 on March 29 falls in a gap; 02:30 on October 25 falls in an overlap. In project tests, verify DST transition dates against the supported `ZoneId` and runtime tzdb data. Timezone data may be updated due to legislative changes in individual countries.

### Month Ends and Leap Years

Other calendar cases to verify:

- Days 28, 29, 30, and 31.
- Months with 28/29 days and months with 30/31 days.
- Adding one month from the last day of a month.
- February 29 in leap years and the corresponding day in common years.
- Year rollover on December 31 and January 1.
- Whether the week starts on Monday or Sunday per business rules.

When calling `LocalDate.plusMonths(1)` from the end of a month, Java adjusts to the last valid day of the target month. Verify whether this behavior matches the product's billing or scheduling rules.

## 12. Wall Clock vs. Monotonic Clock

`Clock` represents calendar time (*wall-clock time*). It fits timestamps, expiration dates, and business schedules. However, the system clock can be adjusted by NTP, administrators, VMs, or runtime environments. Thus, the difference between two `Clock` reads is not always a reliable way to measure execution time.

To measure elapsed duration or timeouts, Java provides `System.nanoTime()`. This is a monotonic time source (*monotonic time*), suited for computing differences and never for obtaining calendar date-time.

| Need | Suitable Source |
|---|---|
| Recording `createdAt` or `updatedAt` | `Clock`/`Instant` |
| Checking if a token is expired at an instant | `Clock`/`Instant` |
| Computing the current date in a timezone | `Clock`/`LocalDate` |
| Measuring request processing time | `System.nanoTime` or monotonic ticker |
| Timing out an operation | Monotonic ticker and timeout mechanism |
| Running a task after 5 seconds | Scheduler/timer |
| Running a report daily at 08:00 | Schedule by `ZoneId` and scheduler |

### Creating a Ticker Abstraction

If you need to test duration-measuring logic, inject a ticker:

~~~java
@FunctionalInterface
public interface Ticker {
    long readNanos();
}
~~~

In production, use `System::nanoTime`. In tests, use an adjustable counter. This enables testing deadlines without using `Clock` to simulate monotonic time.

~~~java
AtomicLong nanos = new AtomicLong();
Ticker testTicker = nanos::get;

long startedAt = testTicker.readNanos();
nanos.addAndGet(Duration.ofMillis(250).toNanos());
long elapsed = testTicker.readNanos() - startedAt;

assertEquals(Duration.ofMillis(250).toNanos(), elapsed);
~~~

When using `nanoTime`, compute differences by subtracting two reads. Never convert an absolute `nanoTime` value into a timestamp or display it as a date-time.

## 13. A Clock Is Not a Scheduler

This is a key distinction when testing asynchronous behavior: a clock answers "what time is it now?", whereas a scheduler answers "when does a task run?"

If a test advances `Clock` by one hour, a `ScheduledExecutorService` waiting for one real hour does not wake up automatically. Likewise, fixing `Clock` does not stop a real timer from counting down using system time.

For asynchronous behavior, you may need separate controls for:

- `Clock` for date-time logic.
- `Ticker` for elapsed time.
- `Scheduler` for queuing and executing tasks.
- Executor/thread pool for how work executes.
- Synchronization mechanisms to observe results.

### Separating Decision Logic from Waiting Mechanisms

A testable design typically has:

1. A function or service deciding when to run next.
2. A scheduler responsible for invoking callbacks after a wait interval.
3. A clock/ticker supplying instants or durations to the logic.

Avoid mixing time reads, backoff calculation, sleeping, and external service calls inside a single hard-to-control method when they can be separated into clear responsibilities.

### Scheduler Abstraction

A small interface can serve as the boundary for timers:

~~~java
import java.time.Duration;

public interface TaskScheduler {
    Cancellable schedule(Duration delay, Runnable task);

    interface Cancellable {
        boolean cancel();
    }
}
~~~

A production adapter can use `ScheduledExecutorService`. Tests use a fake scheduler that stores pending tasks and only runs them when requested by the test. Clarify how the fake scheduler executes tasks synchronously, handles nested tasks, and handles cancellation.

## 14. Testing Async Without Relying on Thread.sleep

`Thread.sleep` forces tests to wait in real time and does not guarantee the task has finished when the sleep ends. If the machine runs slowly, the test may fail; if the machine runs fast, the test still wastes time.

Instead:

- Use a `Future` or completion stage to wait for results with a bounded timeout.
- Use a latch, barrier, or queue for synchronization when appropriate.
- Use a fake scheduler to trigger tasks on test command.
- Use virtual time if supported by a reactive framework.
- Poll or wait for completion conditions rather than guessing with a sleep interval.

### Example with CompletableFuture

~~~java
CompletableFuture<Result> future = service.startAsync();

Result result = future.get(2, TimeUnit.SECONDS);
assertEquals(expected, result);
~~~

The timeout here bounds how long the test waits. It does not virtualize internal timing logic inside the service, nor does it guarantee the task was cancelled when `get` throws `TimeoutException`. If cancellation is required, tests must verify that cancellation propagated to the task and resources were cleaned up.

### Virtual Time in Asynchronous Frameworks

Some frameworks provide virtual schedulers or virtual time to test timers, delays, retries, and timeouts without waiting in real time. For instance, the Reactor ecosystem provides `StepVerifier` with virtual time; other frameworks have similar mechanisms.

Virtual time only controls schedulers integrated with that mechanism. If code calls `Thread.sleep()`, `System.currentTimeMillis()`, or an external real scheduler outside its scope, virtual time cannot control those calls.

## 15. Testing Retries and Exponential Backoff

Retries often involve timing rules:

- Retry after a delay.
- Increase delay with failure count.
- Cap the maximum number of attempts.
- Add jitter to prevent many clients from retrying simultaneously.
- Stop retrying after a deadline or upon non-recoverable errors.

Example backoff without jitter:

~~~text
attempt 1: delay 100 ms
attempt 2: delay 200 ms
attempt 3: delay 400 ms
attempt 4: stop
~~~

These numbers are examples, not defaults for every service.

### Separating Delay Calculation from Waiting

Delay calculation can be a pure function:

~~~java
Duration retryDelay(int failedAttempt) {
    long millis = 100L * (1L << (failedAttempt - 1));
    return Duration.ofMillis(millis);
}
~~~

Production code should guard the shift count and cap maximum delay to prevent overflow. If jitter is present, inject a controllable random source or isolate jitter calculation so tests can run with a seed.

### Testing Retries with a Fake Scheduler

A test can:

1. Configure the dependency to fail twice and then succeed.
2. Invoke the retryable operation.
3. Verify the first attempt runs immediately.
4. Verify the scheduler received the expected delay.
5. Advance the virtual scheduler to the next milestone.
6. Verify the second attempt runs.
7. Advance to the next milestone and verify the third attempt succeeds.
8. Verify no pending retry tasks remain.

No need to wait 100, 200, and 400 real milliseconds. A fake scheduler verifies ordering, delays, and invocation counts instantaneously.

### Cases to Include

- Succeeds on first attempt; no retry scheduled.
- Transient error; retries according to delay.
- Non-retryable error; stops immediately.
- Attempts exhausted; returns final error.
- Deadline expired; next attempt is not scheduled.
- Task cancelled while waiting.
- Retry succeeds without firing callbacks multiple times.
- Multiple independent requests do not share retry state.

### Jitter and Reproducibility

Jitter spreads out retry timestamps in distributed systems. If tests need to verify the jitter formula, control the random source or seed. If you only need to verify delays fall within valid bounds, range assertions may be more appropriate.

Do not remove or hardcode jitter in production just to make tests easier to write. Inject the random source as a testable dependency.

## 16. Testing Timeouts and Deadlines

A timeout is a wait limit for an operation. A deadline is the final point in time by which an operation must finish. A deadline can be represented by an `Instant` if it is a calendar point, or by a monotonic ticker if it limits process execution duration.

### Distinguishing Two Kinds of Requirements

- "The request must finish before 17:00 local time" is a calendar deadline.
- "The request must finish within 2 seconds from start" is a duration timeout.

Do not use the same time source for both without checking semantics.

### Testing Deadline Boundaries

For timeout T, test:

- Completes before T.
- Completes right at T per inclusive/exclusive rules.
- Completes after T.
- Fails to complete and times out.
- Cancelled before T expires.

Pinpointing "right at T" can be hard with real threads. Use a virtual ticker/scheduler to verify the logic; add integration tests with generous timeouts in a controlled environment to verify wiring of real components.

### Timeout Is Not Synonymous with Cancellation

A timed-out future may simply stop the caller from waiting. The background task may continue running. Tests should verify:

- Does the task receive cancellation?
- Does the task stop executing?
- Are resources released?
- Do late results mutate state after timeout?
- Are callbacks invoked both on timeout and on late task completion?

## 17. Testing Cache TTL and Temporary Data

TTL (time to live) defines how long a value remains usable. Caches often store a creation timestamp or an expiration timestamp.

Suppose an entry expires at `expiresAt`:

~~~java
boolean isExpired(Instant now, Instant expiresAt) {
    return !now.isBefore(expiresAt);
}
~~~

Tests should verify:

- A newly created entry can be read.
- Immediately before `expiresAt` it remains valid.
- At `expiresAt` it becomes invalid if using a half-open interval.
- After `expiresAt` it is considered expired.
- Refresh updates TTL per policy.
- Evicting expired entries does not affect other entries.
- Cache does not return expired data even if the cleanup job has not run yet.

That final point is critical: periodic cleanup and TTL checking logic are two distinct behaviors. Expired data may still reside in memory without being returned to clients.

### Clock and Cache Scheduler

If the cache runs a scheduled cleanup job, test separately:

- Expiration detection logic using `Clock`.
- Scheduler triggering cleanup on schedule.
- Cleanup removing only expired entries and leaving valid ones untouched.

Advancing `Clock` alone makes TTL logic consider entries expired, but does not automatically trigger a real cleanup job.

## 18. Testing Tokens, Sessions, and Security Expiration

Tokens or sessions often have an issued time (`issuedAt`), a valid-from time (`notBefore`), and an expiration time (`expiresAt`).

Rules to verify:

- Tokens before `notBefore` are rejected.
- Tokens become valid right at the boundary per policy.
- Tokens remain valid immediately before `expiresAt`.
- Tokens expire right at `expiresAt` if the rule is `now >= expiresAt`.
- Expired tokens are rejected even if their signature is valid.
- Clock skew tolerance is applied properly if supported.
- Refresh tokens follow their own expiration policy.
- Logout or revocation takes effect per published rules.

### Clock Skew

In distributed systems, clocks on clients, gateways, and providers can drift apart. Some protocols permit a small time tolerance. If skew tolerance exists, tests must determine:

- In which direction tolerance applies.
- Maximum allowed value.
- Whether it applies to `notBefore`, `expiresAt`, or both.
- Which node provides the authoritative time.
- Behavior when drift exceeds tolerance.

Do not invent tolerance in tests if the contract omits it. Excessive tolerance can extend the window during which an expired token remains accepted.

## 19. Testing Recurring Schedules

Recurring schedules may be described by days of the week, local times, days of the month, or cron expressions. Tests should separate calculating the next run time from the executing scheduler mechanism.

Questions to answer:

- Which timezone does the schedule use?
- Are start and end dates included in the schedule?
- Is the schedule one-off or recurring?
- If the system is down at the scheduled time, does it catch up on restart?
- If the previous run has not finished, are overlapping runs allowed?
- When a scheduled time lands in a DST gap/overlap, how is it handled?
- If two nodes trigger simultaneously, is single execution guaranteed?

### Testing Schedule Calculation

With a function `nextRunAfter(instant, schedule, zone)`, you can test:

- Before the scheduled time.
- Exactly at the scheduled time.
- Immediately after the scheduled time.
- Weekends and holidays if a business calendar applies.
- End-of-month dates.
- DST gaps/overlaps.
- Expired schedules.

### Testing Schedule Execution

This is a separate scope: verifying the scheduler actually triggers the job, handles errors, persists state, and prevents duplicate runs. Use a fake scheduler in component tests and a few integration tests with a real scheduler in a test environment.

## 20. Backward Clocks, Jumps, and Clock Skew

Wall clocks can jump forward or backward due to NTP sync, system adjustments, VM resumes, or drift across nodes.

Risks:

- Measuring duration with two `Instant` reads can yield a negative number.
- A new timestamp can be earlier than a previously saved timestamp.
- "Overdue" logic can flip if time moves backward.
- Cache TTL can become longer or shorter than intended.
- Two nodes may evaluate the same token differently.

### Designing Tests for Backward Clocks

If the system must tolerate time moving backward:

- Use a monotonic ticker for elapsed durations.
- Determine whether timestamps must be monotonic.
- Define handling when the clock moves earlier than the previous read.
- Verify jobs are not re-run or duplicate transactions created.
- Verify expired states do not resurrect automatically if that is the policy.

Not every application needs to simulate backward clocks. Prioritize areas using time for authorization, billing, deduplication, timeouts, or task orchestration.

## 21. Concurrency Testing and Sharing Clocks

A `Clock` may be shared across components. With `Clock.fixed`, state is immutable so sharing is safe. With an adjustable clock, tests must control synchronization.

Potential bugs:

- One test alters time and affects another test.
- One thread advances the clock between two assertions.
- A callback runs before the test updates state.
- Multiple requests share a mutable clock and create non-deterministic ordering.
- Parallel tests share a scheduler or queue.

Practices:

- Give each test its own clock and scheduler.
- Avoid static mutable clocks.
- Synchronize between the thread controlling time and worker threads.
- Set timeouts on all wait operations.
- Clean up pending tasks after each test.
- Do not assume callback order if the scheduler does not guarantee it.

## 22. Complete Example: Order Cancellation Within Allowed Window

Suppose the business rule states:

- An order may be cancelled within 30 minutes of creation.
- At the exact 30-minute mark, the order can no longer be cancelled.
- Delivered orders cannot be cancelled even before 30 minutes have passed.

### Specifying Behavior

Given an order in status `CONFIRMED` with a known `createdAt`.

When the customer requests cancellation at the current time.

Then the system accepts if the current time is strictly less than `createdAt` plus 30 minutes and the order has not been delivered.

### Example Service

~~~java
public final class CancellationPolicy {
    private final Clock clock;

    public CancellationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean canCancel(Order order) {
        Instant deadline = order.createdAt().plus(Duration.ofMinutes(30));
        return order.status() == OrderStatus.CONFIRMED
            && clock.instant().isBefore(deadline);
    }
}
~~~

### Test Cases

| ID | Order Status | Current Time | Expectation |
|---|---|---|---|
| CANCEL-01 | CONFIRMED | `createdAt` + 29 min 59 sec | Allow |
| CANCEL-02 | CONFIRMED | `createdAt` + 30 min minus 1 ns | Allow |
| CANCEL-03 | CONFIRMED | `createdAt` + 30 min | Reject |
| CANCEL-04 | CONFIRMED | `createdAt` + 30 min + 1 ns | Reject |
| CANCEL-05 | DELIVERED | `createdAt` + 5 min | Reject |
| CANCEL-06 | CONFIRMED | `createdAt` - 1 min | Check anomalous timestamp handling per contract |

Test `CANCEL-06` does not assume acceptance or rejection on its own; the requirement must define how to handle `createdAt` lying in the future relative to the current `Clock`. This could be bad data, clock skew, or a synchronization case.

## 23. JUnit 5 Example with AdjustableClock

An adjustable clock allows testing multiple steps within the same scenario:

~~~java
class CancellationPolicyTest {
    @Test
    void cancellationWindowClosesAtThirtyMinutes() {
        Instant createdAt =
            Instant.parse("2026-06-15T03:00:00Z");
        AdjustableClock clock =
            new AdjustableClock(createdAt, ZoneOffset.UTC);

        Order order = confirmedOrder(createdAt);
        CancellationPolicy policy = new CancellationPolicy(clock);

        assertTrue(policy.canCancel(order));

        clock.advance(Duration.ofMinutes(29));
        assertTrue(policy.canCancel(order));

        clock.advance(Duration.ofMinutes(1));
        assertFalse(policy.canCancel(order));
    }
}
~~~

The test does not wait 30 real minutes. It controls the time source read by the policy. If the service also has a scheduler that automatically cancels orders after 30 minutes, test the scheduler separately; advancing an adjustable clock does not trigger that task automatically.

## 24. Property-Based Testing for Time Rules

Property-based testing can generate many timestamps around a boundary to check consistency. Given an expiration time E, a property might be:

- For all `now` less than E, the coupon is not expired.
- For all `now` equal to or greater than E, the coupon is expired.

Generators should bound the `Instant` domain to avoid overflow errors when adding/subtracting `Duration` near `Instant.MIN` or `Instant.MAX`. Generating values around boundaries focuses coverage on high-risk regions.

Properties to verify:

- Increasing time never makes an expired token valid again, unless allowed by policy.
- TTL after refresh equals refresh time plus new TTL.
- A fixed deadline does not change when `Clock` is read multiple times.
- Retry delays are non-negative and never exceed maximum delay.
- Converting an `Instant` to a `ZoneId` and back to an `Instant` preserves the absolute point in time.

Do not randomly sample across the entire timeline without a strategy. Generators should produce boundary points, in-range times, out-of-range times, and special calendar cases.

## 25. Testing APIs with Timestamps and Time

APIs commonly return `createdAt`, `updatedAt`, `expiresAt`, or accept a timestamp from the client.

Questions to verify:

- Timestamp format and timezone/offset.
- Precision: seconds, milliseconds, or nanoseconds.
- Are `Z` and non-UTC offsets accepted?
- Is `LocalDateTime` without an offset accepted?
- How are missing, null, or malformed timestamps handled?
- Does the server use server time or trust client timestamps?
- Are future values accepted?
- Are response timestamps normalized to UTC?

### Comparing Timestamps

If the server stores timestamps at millisecond precision, tests should not compare exact nanoseconds unless the contract commits to that precision. Normalize to the published resolution or assert within an allowed tolerance.

If timestamps are generated from a fixed `Clock`, tests can assert exact equality with the expected instant. This is a clean way to verify `createdAt`/`updatedAt` without relying on arbitrary wide time windows.

## 26. Testing Database Timezones and Serialization

Time values can be altered as they pass through layers:

- Java `Instant` or `ZonedDateTime`.
- JDBC driver.
- Database timestamp column type.
- JSON serializer.
- API gateway.
- Client conversion to local timezone.

Integration tests should verify:

- Absolute timestamps do not shift when persisted and read back.
- Offsets or `ZoneId` values are stored when the business domain needs regional information.
- `LocalDate` is not shifted to a different day by timezone conversion.
- DST does not drop or duplicate events outside policy.
- Serialization does not truncate precision outside the contract.

Do not store `LocalDateTime` as an absolute timestamp if the system needs to identify a unique point in time. When storing only a calendar date, use an appropriate date column type without attaching UTC.

## 27. Choosing Faking Tools by Behavior Type

| Behavior | Suitable Tool/Abstraction | Notes |
|---|---|---|
| Current date/time | `Clock.fixed` | Simple, time does not advance |
| Simulating time offset | `Clock.offset` | Based on an underlying clock |
| Regional clock | `Clock.withZone` or `Clock.system(zone)` | Instant stays unchanged, local date/time changes |
| Stepping time forward | `AdjustableClock` in tests | Requires state isolation |
| Measuring elapsed time | `nanoTime`-based ticker | Do not use as a timestamp |
| Retry/backoff | Fake scheduler and controlled random source | Check delays, attempt counts, and cancellation |
| Reactive timers | Framework virtual scheduler | Controls only integrated schedulers |
| Recurring schedules | `Clock` + `ZoneId` calendar + test scheduler | Check DST and duplicate runs |
| Real I/O timeouts | Integration test with timeouts in a controlled environment | Virtual time does not simulate real networks |

No single tool replaces all time sources. Identify which type of time the code uses and select the corresponding control point.

## 28. Test Case Template for Time-Based Behavior

A time-based test case should document:

| Field | Content to Record |
|---|---|
| Test ID | Unique test identifier |
| Requirement ID | Source rule or SLA |
| Time model | `Instant`, `LocalDate`, `ZonedDateTime`, `Duration`, or ticker |
| Clock zone | `ZoneId` used |
| Initial time | Initial instant/timestamp |
| Time movement | Fixed, offset, advance, set, or virtual scheduler |
| Preconditions | Initial state and data |
| Action | Action under test |
| Boundary | Before, exactly at, or after milestone |
| Expected result | State, response, or callback |
| Scheduler behavior | How tasks are queued, run, and cancelled |
| Cleanup | Pending tasks, executors, and resources cleaned up |
| Evidence | Timestamps, seed, events, logs, or final state |

### Traceability Example

| Requirement ID | Rule | Test ID | Evidence |
|---|---|---|---|
| COUPON-EXP-01 | Coupon expires at `expiresAt` | COUPON-TIME-01/02/03 | Valid/expired states at three checkpoints |
| ORDER-CANCEL-01 | Order cancellation within 30 minutes | CANCEL-01 to CANCEL-06 | Policy outcome and order status |
| SESSION-TTL-01 | Session expires after TTL | SESSION-TTL-01 | Auth state before/at/after boundary |
| RETRY-01 | Retry according to backoff | RETRY-TIME-01 | Delays, invocation count, and pending tasks |
| JOB-DST-01 | Schedule runs in regional timezone | JOB-DST-01 | Next run time and trigger count |

## 29. Common Pitfalls

- **Calling `Instant.now()` directly in business logic.** Tests cannot control the timestamp.
- **Using `Clock.systemDefaultZone()`.** Results depend on the host machine's configuration.
- **Using `Clock.fixed` for tests requiring time to advance.** Every read returns the same `Instant`.
- **Assuming advancing `Clock` triggers timers.** Real schedulers are not automatically controlled.
- **Using `Clock` to measure timeouts.** Wall clocks can jump; elapsed time should use a monotonic ticker.
- **Using `Duration` instead of calendar months.** A month is not a fixed number of days.
- **Using `LocalDateTime` as an absolute timestamp.** Missing `ZoneId`/offset makes it ambiguous.
- **Ignoring DST.** Local hours can fail to exist or appear twice.
- **Testing only before and after a boundary.** Misses exact-equality behavior at the boundary.
- **Using `Thread.sleep` to wait for expiration.** Tests become slow and flaky.
- **Timing out without cancelling the task.** Background work continues after a test fails.
- **Sharing a mutable clock across parallel tests.** Causes state leakage and race conditions.
- **Failing to control random jitter.** Retry tests become hard to reproduce.
- **Comparing timestamps at higher precision than the contract.** Tests fail due to rounding or serialization.
- **Assuming all nodes share the same clock.** Ignores clock skew in distributed systems.
- **Failing to shut down schedulers/executors.** Tests leave behind threads or callbacks running after completion.

## 30. Test Design Process for Time-Based Behavior

1. **Read the source rules.** Identify start points, end points, timeouts, TTLs, schedules, and SLAs.
2. **Choose the time model.** `Instant`, `LocalDate`, `ZonedDateTime`, `Duration`, `Period`, or monotonic ticker.
3. **Determine the timezone.** Use an explicit `ZoneId` if rules depend on local dates/times.
4. **Define boundaries.** Immediately before, right at, and immediately after the milestone; state inclusive/exclusive clearly.
5. **Identify time sources.** `Clock` for wall-clock time, ticker for elapsed time, scheduler for running tasks.
6. **Inject dependencies into code.** Inject `Clock`, ticker, scheduler, or random source via constructor or clean interfaces.
7. **Select faking tools.** `Clock.fixed`, `Clock.offset`, `AdjustableClock`, or virtual scheduler.
8. **Control asynchronicity.** Use futures, latches, fake schedulers, or virtual time; avoid arbitrary sleeps.
9. **Verify side effects.** Check callbacks, transactions, state, and pending tasks.
10. **Test special calendar/timezone cases.** DST gaps/overlaps, month ends, leap years, and year rollovers where relevant.
11. **Preserve evidence.** `Instant`, `ZoneId`, time advances, seeds, and scheduler configuration.
12. **Clean up resources.** Cancel tasks, shut down executors, and isolate state between tests.
13. **Link to requirements.** Map Test IDs to rule IDs or SLAs.

## 31. Pre-Acceptance Checklist for Time Tests

- Time rules have clear sources and semantics.
- Correct data types are chosen: `Instant`, `LocalDate`, `ZonedDateTime`, `Duration`, or `Period`.
- `Clock` is injected rather than reading the system clock directly in code under test.
- `ZoneId` is declared explicitly without relying on the default timezone.
- Tests cover before, right at, and after key milestones.
- Inclusive/exclusive boundaries are explicitly defined.
- `Clock.fixed` is used for tests not requiring time progression.
- Adjustable clocks are used only in test support and kept isolated.
- Elapsed time uses a monotonic ticker rather than wall clock.
- Schedulers are controlled separately when testing timers or retries.
- `Thread.sleep` is not used to guess when tasks have run.
- Timeouts and cancellations are distinguished.
- Tests verify late tasks, duplicate callbacks, and cleanup where risky.
- DST, month ends, leap years, and clock skew are considered where applicable.
- Timestamps are compared at the contract's precision.
- Tests are reproducible with explicit initial time, zone, seed, and configuration.
- Pending tasks and executors are cleaned up after tests.
- Tests carry IDs and link to requirements or SLAs.

Choosing the right `Clock` lets tests control the current point in time; choosing the right ticker measures duration accurately; choosing the right scheduler controls asynchronous tasks. When these three responsibilities are separated and injected across clear boundaries, teams can precisely test expirations, schedules, retries, and timeouts without waiting in real time. Every test can then reproduce the exact same input time, timezone, and expected outcome.
