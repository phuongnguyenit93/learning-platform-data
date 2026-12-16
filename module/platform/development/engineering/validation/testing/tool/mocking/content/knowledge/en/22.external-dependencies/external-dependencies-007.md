# Controlling Time with Clock Instead of Depending on the System Clock

## 1. Why Is Time an External Dependency?

Imagine a service issuing access codes valid for 15 minutes. When a user receives a code, the system records the issuance time and expiration time; when checking the code, the system compares the current time against the expiration deadline.

An easy-to-write yet hard-to-test version:

~~~java
final class AccessGrantService {
    boolean isExpired(Instant expiresAt) {
        return !Instant.now().isBefore(expiresAt);
    }
}
~~~

The test wants to prove what happens **at the exact second or nanosecond of expiration**. Yet `Instant.now()` always reads the JVM's real-time clock, so the test cannot control the value:

- Tests must wait for time to pass, making them slow or erratic.
- Results can shift between fixture creation and SUT invocation.
- Tests pass in the IDE but fail on CI when machines are busy or system clocks change.
- Boundary cases may be skipped because exact timestamps are hard to construct.
- When code calls `LocalDate.now()` with the default time zone, two machines in different time zones can even compute **different business dates**.

**Current time is an input to the algorithm**, even though it is often hidden inside static calls. Java provides `java.time.Clock` to turn that input into an **injectable dependency**.

~~~java
final class AccessGrantService {
    private final Clock clock;

    AccessGrantService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

In production, pass `Clock.systemUTC()`. In tests, pass `Clock.fixed(...)`. The exact same real logic is tested at any instant **without sleeping and without static mocking**.

This lesson belongs to the **External Dependencies** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. The module practices using test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`—distinguishing mocks, stubs, fakes, and spies, testing just enough interaction, and avoiding tests brittle to refactoring. The direct focus of this lesson is **controlling time with `Clock` instead of depending on the system clock**.

After this lesson, you will:

1. Distinguish the system clock from an injected `Clock`.
2. Use `Clock.systemUTC()`, `Clock.fixed()`, `Clock.offset()`, and `Clock.withZone()`, and understand the limits of `Clock.tick()`.
3. Write unit tests for deadlines **before, exactly at, and after** expiration.
4. Distinguish `Instant`, `LocalDate`, and `ZonedDateTime` when time zones are involved.
5. Use Mockito to mock **other I/O ports**, keeping `Clock.fixed` as a real implementation and keeping the SUT real.
6. Recognize bugs from multiple clock reads, clock drift, shared mutable clocks, and asynchronous time.
7. Know when `System.nanoTime()` or scheduler tests are needed instead of merely injecting `Clock`.

## 2. What Role Does Java `Clock` Play?

`java.time.Clock` is an abstraction for the **current time source** and an accompanying time zone. Its core APIs are:

~~~java
Clock clock = Clock.systemUTC();

Instant timestamp = clock.instant();
ZoneId zone = clock.getZone();

LocalDate today = LocalDate.now(clock);
ZonedDateTime nowInZone = ZonedDateTime.now(clock);
~~~

In the application, the SUT **does not decide for itself** which clock is used. The SUT receives the clock via constructor:

~~~java
final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean expiredAtOrAfter(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

In tests:

~~~java
Instant testNow = Instant.parse("2030-05-01T10:00:00Z");

Clock fixedClock =
        Clock.fixed(testNow, ZoneOffset.UTC);

ExpirationPolicy policy = new ExpirationPolicy(fixedClock);
~~~

Now `clock.instant()` always returns `2030-05-01T10:00:00Z`, regardless of which machine runs the test or how long it takes. We eliminate a nondeterministic dependency, yet **without replacing the SUT itself with a mock**.

### 2.1. `Clock` and Test Doubles

`Clock.fixed(...)` is a **real `Clock` implementation with a fixed time**, provided by the JDK. In testing practice, it serves as a **controllable time source**, akin to a stub. It is usually simpler than:

~~~java
Clock clock = mock(Clock.class);
when(clock.instant()).thenReturn(testNow);
~~~

Mocking `Clock` with Mockito can still be used in special cases, yet is usually unnecessary. On a Mockito mock, an unstubbed `getZone()` can return `null`, causing `LocalDate.now(clock)` or `ZonedDateTime.now(clock)` calls to fail; `Clock.fixed` already has both a valid instant and zone.

### 2.2. Current Time Is Not the Same as Elapsed Duration

`Clock` represents **wall-clock time**: an instant on the calendar timeline. The system clock can be synchronized, adjusted, or jumped. It is not a monotonic elapsed-time source.

- Need "when does the code expire?" → use `Instant` and `Clock`.
- Need "how many nanoseconds did an operation take?" → usually take the difference of `System.nanoTime()`, not two `Instant.now()` calls.

Short performance measurements using `System.nanoTime()` **do not** need to be simulated as calendar time. Unit tests needing to control timeouts or schedules may also need a separate scheduler/ticker abstraction.

## 3. Comparing Common `Clock` Sources

| Creation Method | Behavior | Appropriate For |
| --- | --- | --- |
| `Clock.systemUTC()` | Reads system clock, UTC zone | Default production time source for point-in-time timestamps |
| `Clock.system(zone)` | Reads system clock, chosen zone | Business rules tied to a specific time zone |
| `Clock.systemDefaultZone()` | Uses host's default time zone | Only when that is truly the policy; usually avoid hiding this dependency |
| `Clock.fixed(instant, zone)` | Returns the same instant on every read | Stable unit tests, boundary checks |
| `Clock.offset(base, duration)` | Returns base clock time plus an offset | Simulating another point in time without waiting |
| `Clock.tick(base, duration)` | Truncates down to tick boundaries | Problems requiring a defined resolution, though not a scheduler |
| `clock.withZone(zone)` | New clock with a different zone | Using the same instant in a different regional context |

Example:

~~~java
Instant t0 = Instant.parse("2030-05-01T10:00:00Z");

Clock fixed = Clock.fixed(t0, ZoneOffset.UTC);

Clock fifteenMinutesLater =
        Clock.offset(fixed, Duration.ofMinutes(15));

assertEquals(t0, fixed.instant());
assertEquals(
        Instant.parse("2030-05-01T10:15:00Z"),
        fifteenMinutesLater.instant());
~~~

`Clock.offset` **does not mutate** the original `fixed` object. It produces a new clock returning the base clock's instant plus the offset. If the base is `Clock.fixed`, the offset clock also returns a constant instant.

### 3.1. Be Careful with `tick`

~~~java
Clock minutes = Clock.tick(
        Clock.systemUTC(),
        Duration.ofMinutes(1));
~~~

`minutes.instant()` is truncated to minute boundaries. If an expiration policy needs millisecond/nanosecond precision, a minute-ticking clock can hide or shift the boundary point. `Clock.tick` **does not trigger tasks every minute**, nor does it provide control over threads or schedulers.

## 4. From Calling `Instant.now()` Directly to Constructor Injection

### 4.1. Design Tightly Coupled to the Machine Clock

~~~java
final class CouponService {
    boolean isUsable(Instant expiration) {
        return Instant.now().isBefore(expiration);
    }
}
~~~

Drawbacks:

- The "current time" input is hidden.
- A test reading `Instant.now()` before calling the SUT introduces a drift of a few microseconds.
- Testing the exact deadline requires waiting for time to pass or mocking static methods.
- Bugs tied to a specific production timestamp cannot easily be reproduced.

### 4.2. Design Passing `Clock` Through the Constructor

~~~java
final class CouponService {
    private final Clock clock;

    CouponService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isUsable(Instant expiration) {
        return clock.instant().isBefore(expiration);
    }
}
~~~

Production:

~~~java
CouponService service =
        new CouponService(Clock.systemUTC());
~~~

Unit test:

~~~java
Instant now = Instant.parse("2030-05-01T10:00:00Z");
Clock fixed = Clock.fixed(now, ZoneOffset.UTC);

CouponService service = new CouponService(fixed);

assertTrue(
        service.isUsable(
                Instant.parse("2030-05-01T10:00:01Z")));

assertFalse(
        service.isUsable(
                Instant.parse("2030-05-01T10:00:00Z")));
~~~

In this lesson, we define **expiration strictly at the expiration timestamp**:

\[
\text{active}(t) \iff t < \text{expiresAt}
\]

At `t == expiresAt`, the code is **no longer valid**. If business rules pick a different convention (e.g., inclusive of the final instant), define and test it explicitly; do not guess from method names.

## 5. Crucial Rule: An Instant and a Civil Calendar Date Are Not the Same

`Instant` represents **an absolute point** on the UTC timeline; it is suitable for:

- Creation/recording timestamps of events.
- Token or access code expiration.
- Retry deadlines, audit timestamps.
- Before/after comparisons across systems in multiple time zones.

`LocalDate`, `LocalTime`, and `ZonedDateTime` fit when rules depend on a **local calendar**, such as "expires at the end of the business day in the customer's time zone."

Example for a specific instant:

~~~java
Instant instant =
        Instant.parse("2030-05-01T23:30:00Z");

Clock utc = Clock.fixed(instant, ZoneOffset.UTC);

Clock hcm = Clock.fixed(
        instant, ZoneId.of("Asia/Ho_Chi_Minh"));

assertEquals(
        LocalDate.of(2030, 5, 1),
        LocalDate.now(utc));

assertEquals(
        LocalDate.of(2030, 5, 2),
        LocalDate.now(hcm));
~~~

That is **the exact same instant**, yet May 1 in UTC and May 2 in Vietnam.

Never call bare `LocalDate.now()` if business deadlines depend on a specified time zone. For date/time logic, **zone is part of the input**, not an invisible setting of the developer laptop running the test.

### 5.1. Changing Zone Does Not Shift the `Instant`

~~~java
Instant t = Instant.parse("2030-05-01T23:30:00Z");
Clock utc = Clock.fixed(t, ZoneOffset.UTC);
Clock vietnam = utc.withZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

assertEquals(utc.instant(), vietnam.instant());
assertNotEquals(
        LocalDate.now(utc),
        LocalDate.now(vietnam));
~~~

`withZone` changes how the calendar is viewed at the same instant; it does not add 7 hours to the clock's `Instant`. Do not confuse this with `Clock.offset(clock, Duration.ofHours(7))`: offset **changes the timestamp itself** and is a different operation.

### 5.2. DST, Nonexistent or Repeated Local Times

In time zones observing daylight saving time (*DST*), a `LocalDateTime` may:

- Not exist when the clock springs forward.
- Occur twice when the clock falls back.

For a rule like "opens at 09:00 Europe/Berlin time," you need a `ZoneId` and a policy for anomalous hours. Do not blindly add `Duration.ofHours(24)` and assume it equals **one calendar day** across DST transitions.

## 6. Running Problem: Issuing and Checking Temporary Access Grants

A system grants temporary permission to download documents. Each grant is a `Grant` with:

- `grantId` — a fixed ID supplied by the caller, avoiding mocking a UUID generator in this lesson.
- `subject` — the user or resource granted access.
- `issuedAt` — issuance timestamp, read from `Clock`.
- `expiresAt` — expiration timestamp, equal to `issuedAt + validity`.

Business rules:

1. `grantId` and `subject` must be non-blank strings.
2. `validity` must be positive.
3. One issuance reads the clock once to compute `issuedAt` and `expiresAt` **from the same mark**, avoiding drift from multiple reads.
4. `GrantStore.save(grant)` persists the created grant; mock the store in unit tests so we do not touch a database.
5. Looking up a nonexistent grant returns `NOT_FOUND`.
6. An existing grant is `ACTIVE` when `now < expiresAt`.
7. A grant is `EXPIRED` **right at** `now == expiresAt` or later.

~~~mermaid
flowchart TD
    A["GrantService.issue"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["clock.instant() once"]
    D --> E["expiresAt = issuedAt + validity"]
    E --> F["GrantStore.save(grant)"]
    F --> G["Return Grant"]

    H["GrantService.state(id)"] --> I["GrantStore.findById"]
    I --> J{"Exists?"}
    J -- "No" --> K["NOT_FOUND"]
    J -- "Yes" --> L["clock.instant()"]
    L --> M{"now < expiresAt?"}
    M -- "Yes" --> N["ACTIVE"]
    M -- "No" --> O["EXPIRED"]
~~~

We **keep `GrantService` as the real SUT**, inject a `Clock.fixed` or `Clock.offset` from the JDK, and mock **`GrantStore`** with Mockito. That is how the module combines **test doubles** and **dependency injection** without turning the time source into a complicated Mockito mock.

## 7. Complete Java 17 Code for `GrantService`

Place in `src/main/java/com/example/grants/GrantService.java`:

~~~java
package com.example.grants;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class GrantService {
    private final GrantStore store;
    private final Clock clock;

    public GrantService(GrantStore store, Clock clock) {
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
    }

    public Grant issue(
            String grantId, String subject, Duration validity) {

        if (grantId == null || grantId.isBlank()
                || subject == null || subject.isBlank()
                || validity == null
                || validity.isZero() || validity.isNegative()) {
            throw new IllegalArgumentException(
                    "Grant data and validity must be valid");
        }

        // Read time once per issuance decision.
        Instant issuedAt = clock.instant();
        Instant expiresAt = issuedAt.plus(validity);

        Grant grant = new Grant(
                grantId, subject, issuedAt, expiresAt);

        store.save(grant);
        return grant;
    }

    public GrantState state(String grantId) {
        if (grantId == null || grantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Grant ID must not be blank");
        }

        Optional<Grant> found = store.findById(grantId);

        if (found.isEmpty()) {
            return GrantState.NOT_FOUND;
        }

        Instant now = clock.instant();
        Instant expiresAt = found.get().expiresAt();

        // Expires right at expiresAt.
        return now.isBefore(expiresAt)
                ? GrantState.ACTIVE
                : GrantState.EXPIRED;
    }
}

record Grant(
        String grantId,
        String subject,
        Instant issuedAt,
        Instant expiresAt) {}

enum GrantState {
    ACTIVE,
    EXPIRED,
    NOT_FOUND
}

interface GrantStore {
    void save(Grant grant);
    Optional<Grant> findById(String grantId);
}
~~~

The class has explicit constructor injection: a storage port and a time source. Tests can substitute them **independently**:

- `GrantStore` is a Mockito mock for stubbing data and verifying the `save` side effect.
- `Clock` is a fixed JDK clock; no need for `when(clock.instant())`.
- `GrantService` runs for real to verify validation, deadline creation, and expiration logic.

### 7.1. Reading `Clock` Once When Issuing a Grant

If you write:

~~~java
Instant issuedAt = clock.instant();
Instant expiresAt =
        clock.instant().plus(Duration.ofMinutes(15));
~~~

the two marks can differ because real time elapsed between the two calls. When testing with `Clock.fixed`, that bug is temporarily hidden because both reads return the same instant.

Better approach:

~~~java
Instant issuedAt = clock.instant();
Instant expiresAt =
        issuedAt.plus(Duration.ofMinutes(15));
~~~

Then the invariant `expiresAt - issuedAt == validity` always holds as long as the values and addition are valid.

**Do not use `verify(clock, times(1)).instant()` solely to enforce calling `instant()` once** in every test. That is an implementation detail. If the requirement is that the two timestamps are consistent, assert the **data relationship** instead of locking tests to specific calls on an API.

### 7.2. Computing Deadlines with `Duration`

`Instant.plus(Duration)` operates on the timeline with exact time units; it fits "valid for 15 minutes from issuance."

If business logic says "until 23:59:59 local date," specify the time zone and calendar-day rules rather than arbitrarily adding 24 hours.

### 7.3. Checking Store Results

The `state` method returns `NOT_FOUND` when `store.findById` returns `Optional.empty()`. Only when a grant is found does it read the clock to decide active vs. expired.

In unit tests, stub `store.findById("G-1")` with a known grant to avoid relying on mock default answers.

## 8. Gradle, JUnit Jupiter, and Mockito Configuration

This lesson uses Java 17. Illustrative `build.gradle` in Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

This is a **pinned version set for the learning example**, not a claim about the latest releases. If a project already uses the Spring Boot BOM, let the project's dependency management coordinate compatible Mockito/JUnit versions.

File layout:

~~~text
src/
├── main/java/com/example/grants/
│   └── GrantService.java
└── test/java/com/example/grants/
    └── GrantServiceTest.java
~~~

Run just the test class:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.grants.GrantServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.grants.GrantServiceTest'
~~~

No waiting 15 real minutes, changing the machine clock, connecting to a database, or using the network.

## 9. Complete Unit Test Suite with `Clock.fixed`

Create `src/test/java/com/example/grants/GrantServiceTest.java`:

~~~java
package com.example.grants;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class GrantServiceTest {
    @Mock GrantStore store;

    private static final Instant START =
            Instant.parse("2030-05-01T10:00:00Z");

    private Clock at(String timestamp) {
        return Clock.fixed(
                Instant.parse(timestamp),
                ZoneOffset.UTC);
    }

    private Grant existingGrant() {
        return new Grant(
                "G-1",
                "alice",
                START,
                START.plus(Duration.ofMinutes(15)));
    }

    @Test
    void createsGrantWithExactDeadline() {
        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        Grant result = service.issue(
                "G-1", "alice", Duration.ofMinutes(15));

        Grant expected = existingGrant();

        assertEquals(expected, result);
        assertEquals(
                Duration.ofMinutes(15),
                Duration.between(
                        result.issuedAt(), result.expiresAt()));

        verify(store).save(expected);
    }

    @Test
    void remainsActiveOneNanosecondBeforeDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:14:59.999999999Z"));

        assertEquals(
                GrantState.ACTIVE,
                service.state("G-1"));

        verify(store).findById("G-1");
    }

    @Test
    void expiresAtTheExactDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:15:00Z"));

        assertEquals(
                GrantState.EXPIRED,
                service.state("G-1"));
    }

    @Test
    void remainsExpiredAfterTheDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:15:00.000000001Z"));

        assertEquals(
                GrantState.EXPIRED,
                service.state("G-1"));
    }

    @Test
    void returnsNotFoundWhenStoreHasNoGrant() {
        when(store.findById("UNKNOWN"))
                .thenReturn(Optional.empty());

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        assertEquals(
                GrantState.NOT_FOUND,
                service.state("UNKNOWN"));

        verify(store).findById("UNKNOWN");
    }

    @Test
    void rejectsInvalidIssueRequestWithoutWriting() {
        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        " ", "alice", Duration.ofMinutes(15)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "G-1", "alice", Duration.ZERO));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "G-1", "alice", Duration.ofSeconds(-1)));

        verifyNoInteractions(store);
    }

    @Test
    void offsetClockSimulatesLaterTimeWithoutSleeping() {
        Clock firstMoment =
                Clock.fixed(START, ZoneOffset.UTC);

        GrantService atIssueTime =
                new GrantService(store, firstMoment);

        Grant created = atIssueTime.issue(
                "G-1", "alice", Duration.ofMinutes(15));

        when(store.findById("G-1"))
                .thenReturn(Optional.of(created));

        Clock later =
                Clock.offset(firstMoment, Duration.ofMinutes(16));

        GrantService atLaterTime =
                new GrantService(store, later);

        assertEquals(
                GrantState.EXPIRED,
                atLaterTime.state("G-1"));

        verify(store).save(created);
        verify(store).findById("G-1");
    }
}
~~~

### 9.1. Outcomes at the Three Key Timestamps

| Mock Clock Timestamp | `expiresAt` | Outcome |
| --- | --- | --- |
| `2030-05-01T10:14:59.999999999Z` | `10:15:00Z` | `ACTIVE` |
| `2030-05-01T10:15:00Z` | `10:15:00Z` | `EXPIRED` |
| `2030-05-01T10:15:00.000000001Z` | `10:15:00Z` | `EXPIRED` |

When testing with `Clock.fixed`, you **never gamble on timer resolution or test execution speed** to hit the exact expiration boundary.

### 9.2. Mockito Still Serves the Module's Purpose

In the tests above:

~~~java
when(store.findById("G-1"))
        .thenReturn(Optional.of(existingGrant()));
~~~

is **stubbing the database dependency**; while:

~~~java
verify(store).save(expected);
~~~

is **verifying the persistence side effect**.

By contrast, `Clock.fixed` simply supplies time. We need neither `verify(clock).instant()` nor `MockedStatic<Instant>`. This is an example of proportionate interaction testing: protecting outcomes and meaningful external effects without mirroring every internal call.

### 9.3. Do Not Automatically Stub Everything in `@BeforeEach`

A validation test rejects requests before calling the store. If you always declare `store.findById` stubbing in shared setup, `MockitoExtension` with strict stubbing may report `UnnecessaryStubbingException`.

Create `Clock.fixed` and the SUT per scenario, and put `when(...)` only in the tests that need it, without resorting to `lenient()` everywhere.

## 10. Advancing Time Without `Thread.sleep`

An anti-pattern is:

~~~java
GrantService service =
        new GrantService(store, Clock.systemUTC());

Grant grant = service.issue(
        "G-1", "alice", Duration.ofMillis(100));

Thread.sleep(150); // Slow and potentially flaky.

assertEquals(
        GrantState.EXPIRED,
        service.state("G-1"));
~~~

Even when it usually passes, the test depends on CPU scheduling, timers, CI load, and possible interruptions. For an expiration boundary, **the intent is solely simulating two different timestamps**, not testing a real scheduler.

Better approach:

~~~java
Instant start = Instant.parse("2030-05-01T10:00:00Z");
Clock atStart = Clock.fixed(start, ZoneOffset.UTC);
Clock atLater = Clock.offset(
        atStart, Duration.ofMinutes(16));

GrantService issueService =
        new GrantService(store, atStart);

GrantService checkService =
        new GrantService(store, atLater);
~~~

Both services run the **same logic**, differing only in their time source. The test feeds the issued grant into the `store.findById` stub and calls check; no 16-minute wait needed.

### 10.1. When You Need Time to Advance Within the Same SUT Instance

Some scenarios require a single SUT object, such as a cache or session holding internal state. Then you can create an **adjustable Clock inside test code**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> instant;
    private final ZoneId zone;

    AdjustableClock(Instant initial) {
        this(new AtomicReference<>(initial), ZoneOffset.UTC);
    }

    private AdjustableClock(
            AtomicReference<Instant> sharedTime,
            ZoneId zone) {
        this.instant = sharedTime;
        this.zone = Objects.requireNonNull(zone);
    }

    void advance(Duration amount) {
        instant.updateAndGet(old -> old.plus(amount));
    }

    @Override
    public Instant instant() {
        return instant.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(
                instant, Objects.requireNonNull(newZone));
    }
}
~~~

This class is an illustrative fixture; place it in test code with the required imports, and never use it as a production singleton.

Using it in a test:

~~~java
AdjustableClock clock = new AdjustableClock(
        Instant.parse("2030-05-01T10:00:00Z"));

GrantService service = new GrantService(store, clock);

Grant grant = service.issue(
        "G-1", "alice", Duration.ofMinutes(15));

when(store.findById("G-1"))
        .thenReturn(Optional.of(grant));

clock.advance(Duration.ofMinutes(14));
assertEquals(GrantState.ACTIVE, service.state("G-1"));

clock.advance(Duration.ofMinutes(1));
assertEquals(GrantState.EXPIRED, service.state("G-1"));
~~~

**Key point:** `AdjustableClock` is a **fixture with mutable state**, not a production clock. Create a **fresh instance per test**, never a static singleton reset back and forth. `AtomicReference` protects instant updates in the example, yet does not make an entire multi-dependency workflow thread-safe for parallel runs.

### 10.2. You Do Not Need `AdjustableClock` for Every Lesson

If the goal is merely checking a branch at a specific timestamp, `Clock.fixed` is the simplest, clearest choice. Create a mutable clock only when **a single scenario genuinely requires time advancing within the lifetime of the same SUT**.

## 11. Spring Boot: Configuring `Clock` as a Bean

A Spring application can manage `Clock` as a bean:

~~~java
@Configuration(proxyBeanMethods = false)
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

A Spring-managed service receives `Clock` via constructor injection:

~~~java
@Service
class GrantApplicationService {
    private final Clock clock;

    GrantApplicationService(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return clock.instant();
    }
}
~~~

In unit tests, **no Spring Context needs to start**:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

GrantApplicationService service =
        new GrantApplicationService(fixed);

assertEquals(
        Instant.parse("2030-05-01T10:00:00Z"),
        service.now());
~~~

If you genuinely need Spring `TestContext` to test bean wiring, supply a `Clock.fixed` test bean via test configuration suitable for your Spring version. There is no need to static-mock `Instant.now()` or alter the JVM time zone.

### 11.1. Time Zone Configuration Is an Architectural Decision

A backend storing timestamps for multiple customers should generally:

- Store instants in UTC.
- Convert to local time zones only when interpreting calendar dates/times for business rules or UI display.
- Accept a tenant/user `ZoneId` wherever computing "today," "end of day," or scheduled appointments.
- Never depend on the CI machine's default time zone.

`Clock.systemUTC()` is a sound choice for services **working with `Instant`**, though that does not mean every local-date policy should apply UTC. Policies must state the zone explicitly.

## 12. Do Not Confuse `Clock.fixed` with a Mockito Mock of `Clock`

Example of creating a Mockito mock:

~~~java
Clock clock = mock(Clock.class);

when(clock.instant()).thenReturn(
        Instant.parse("2030-05-01T10:00:00Z"));
~~~

This can work if code only calls `clock.instant()`. Yet if the SUT switches to:

~~~java
LocalDate today = LocalDate.now(clock);
~~~

forgetting to stub `clock.getZone()` causes an error. `Clock.fixed` already implements the `Clock` API faithfully with a valid `ZoneId`, making tests **less sensitive to how the SUT reads time**.

If you need multiple clock reads returning different times in sequence:

~~~java
when(clock.instant())
        .thenReturn(firstInstant, secondInstant);
~~~

it can work, yet the test becomes coupled to **the number of `instant()` calls** and breaks if refactored. It is usually better to:

- Keep one fixed instant per action.
- Switch to `AdjustableClock` for scenarios needing advancing time.
- Assert timestamps/outcomes instead of verifying `clock` was called `times(2)`.

### 12.1. Mocking `Clock` Does Not Fix Hidden Time Bugs Everywhere

If a method still calls `Instant.now()` or `System.currentTimeMillis()` directly, injecting a `Clock` into the constructor without **using it everywhere needed** leaves a real time source inside the SUT.

Find all time-access points in the code under test and replace them with a consistent abstraction, rather than adding a `Clock` field while leaving static calls intact.

## 13. Should You `mockStatic` `Instant.now` or `LocalDate.now`?

Mockito offers `MockedStatic`, yet mocking core `java.time` classes often makes tests hard to read and couples them to how the SUT invokes APIs. Specifically, static mocking on core JDK classes can carry instrumentation limits/pitfalls and cause stubbing to affect other methods inside the scope.

Code style to avoid:

~~~java
try (MockedStatic<Instant> instants =
             Mockito.mockStatic(Instant.class)) {
    instants.when(Instant::now).thenReturn(fixedInstant);
    // Call service inside scope.
}
~~~

Beyond properly closing the scope, such a static mock binds the test to **the SUT calling `Instant.now()`**, instead of modeling time as an explicit dependency.

**Prefer:**

~~~java
Clock fixed =
        Clock.fixed(fixedInstant, ZoneOffset.UTC);

GrantService service = new GrantService(store, fixed);
~~~

When legacy code cannot be refactored yet, consider an adapter centralizing time reads and injecting it during transition. Do not spread static mocks across the whole codebase just to test an expiration check.

### 13.1. Major Benefits of Injection

- The reason time affects behavior is visible in the constructor.
- Tests easily set any timestamp, down to nanoseconds before/after a deadline.
- Services can share a deliberately configured time source.
- No thread-scoped static mock lifecycles to worry about on time reads.
- Refactoring implementation from `clock.instant()` to `Instant.now(clock)` keeps existing tests passing.

## 14. Expiration Boundaries: Before, Equal, and After

In the Grant example:

~~~java
return now.isBefore(expiresAt)
        ? GrantState.ACTIVE
        : GrantState.EXPIRED;
~~~

We have a crisp boundary:

~~~text
issuedAt                     expiresAt
   |-----------------------------|
   ACTIVE for all now < expiresAt
                                 ^
                                 EXPIRED from this exact mark
~~~

Three minimum test cases:

| Case | `now` | What to Assert |
| --- | --- | --- |
| Before deadline | `expiresAt.minusNanos(1)` | `ACTIVE` |
| Exact deadline | `expiresAt` | `EXPIRED` |
| After deadline | `expiresAt.plusNanos(1)` | `EXPIRED` |

Do not test only "10 minutes remaining" and "2 hours overdue": those cases fail to catch `<` vs. `<=` operator bugs right at the boundary.

### 14.1. Inclusive vs. Exclusive Must Be Stated Explicitly

Two common policies exist:

- **Exclusive expiration:** valid when `now < expiresAt`. Right on the deadline is expired.
- **Inclusive expiration:** valid even when `now == expiresAt`; expires only when `now > expiresAt`.

No single policy fits every domain. Here we **intentionally** chose exclusive expiration. When designing a real API, field names, documentation, and tests must agree.

### 14.2. Precision and Persisted Data

Databases may truncate timestamps to microseconds or milliseconds depending on column type and driver. A unit test accurate to nanoseconds does not prove a DB round-trip preserves that precision.

If production stores deadlines at lower precision, write integration tests for timestamp conversion and rounding rules. Do not paper over it by adding `sleep` to unit tests.

## 15. Local Calendar-Day Deadlines Differ from `Duration`

Suppose the rule is:

> "A promo code is valid through the end of December 31 in the store's time zone."

We should not write:

~~~java
// Does not accurately reflect a zoned calendar day:
Instant deadline = clock.instant()
        .plus(Duration.ofDays(1));
~~~

Instead, express the calendar-day rule:

~~~java
ZoneId shopZone =
        ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate lastValidDay =
        LocalDate.of(2030, 12, 31);

// Start of the next day: exclusive expiration mark.
Instant expiration =
        lastValidDay.plusDays(1)
                .atStartOfDay(shopZone)
                .toInstant();
~~~

Then the code remains valid while `clock.instant().isBefore(expiration)`. This calculation matches "through the end of the day in the zone," independent of the current time when the test runs.

In a time zone with DST, `atStartOfDay(zone)` also handles days whose start time is not a naive 00:00, following JDK zone rules.

### 15.1. Time Spans Are Not Calendar Days

`Duration.ofHours(24)` is 24 real hours on the timeline. `Period.ofDays(1)` or `LocalDate.plusDays(1)` is one calendar day. Across a DST transition day, the two can yield different timestamps.

Choose according to business language:

- "After 15 minutes", "after 24 hours" → `Duration`.
- "Tomorrow in the store's time zone", "end of December 31" → `LocalDate`/`ZoneId`.
- "At 09:00 Monday in the regional calendar" → `ZonedDateTime` and a DST policy.

## 16. Time in Retries, Backoff, and Asynchronous Processing

Injecting `Clock` helps decide **whether a deadline has been reached** in a testable way, yet does not automatically control **thread scheduling**.

Consider:

~~~java
while (clock.instant().isBefore(deadline)) {
    tryFetch();
    Thread.sleep(100);
}
~~~

Even though `Clock` is a dependency, the test still executes a real `Thread.sleep(100)`. For fast, deterministic tests:

- Separate the **decision** "is there time left to retry?" from the **waiting mechanism**.
- Inject a scheduler/sleeper/executor or use an appropriate virtual/test scheduler.
- Use `Clock.fixed`/`AdjustableClock` to test time conditions.
- Use futures/latches or controlled executors to verify async completion.
- Do not rely on lucky `Thread.sleep` calls and wide timeouts.

Simple abstraction example:

~~~java
interface Sleeper {
    void sleep(Duration delay) throws InterruptedException;
}
~~~

Production can provide a real sleeping implementation; unit tests pass a fake sleeper recording requested delays or driving simulated schedules. When testing backoff, you can assert the requested delays and retry outcomes without actually sleeping.

### 16.1. `Clock` Is Not Necessarily a Monotonic Clock

System wall-clock time can be adjusted by NTP. For an **absolute business deadline** stored as an `Instant`, that is the proper rule. For **timeouts measuring elapsed duration of a running operation**, differences of `System.nanoTime()` are usually more suitable as an elapsed-time source.

Never use `System.nanoTime()` to build timestamps persisted to a DB: `nanoTime` values are not UTC epoch times and have no absolute meaning across processes.

## 17. Testing Time with Spring: Unit Tests First, Context Tests When Needed

If a Spring Boot application has:

~~~java
@Bean
Clock clock() {
    return Clock.systemUTC();
}
~~~

you can still write service unit tests **without loading Spring**:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

GrantService service = new GrantService(mockStore, fixed);
~~~

Use Spring `TestContext` only when the goal is verifying **bean wiring or application configuration**. In context tests, define a fixed clock bean for the test environment and ensure tests do not share a mutable clock that leaks state between classes.

Do not use `@MockBean` or `@MockitoBean` to mock `Clock` out of habit when a real `Clock.fixed` bean is simpler. Bean replacement APIs vary across Spring Boot/Framework versions; pick the right API for your project branch when overriding beans is truly needed.

## 18. Common Pitfalls and How to Fix Them

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Deadline test passes locally yet fails on CI | Reading real `Instant.now()` between Arrange and Act | Inject `Clock.fixed` |
| Test has to `sleep` for seconds/minutes | Waiting on real system clock | Use fixed/offset or adjustable clock |
| Code stays active right at the deadline | Wrong boundary operator | Test equal case; use `isBefore` for exclusive expiration |
| Two timestamps drift by a few microseconds | Reading clock multiple times for one decision | Read `clock.instant()` once then compute deadline |
| Business date differs across machines | `LocalDate.now()` uses default time zone | Use `LocalDate.now(clock)` with explicit zone |
| Changing zone shifts timestamp by hours | Using `Clock.offset` instead of `withZone` | Distinguish shifting instant vs. changing zone view |
| Test loses data around DST | Adding 24 hours instead of a calendar day | Use `LocalDate`, `ZoneId`, and zone rules |
| Mockito mock `Clock` fails on `LocalDate.now(clock)` | Forgot to stub `getZone()` | Use JDK `Clock.fixed` |
| Mockito static mock of time affects other methods | Over-reliance on static scope | Inject `Clock` |
| Test unexpectedly returns `NOT_FOUND` | `GrantStore.findById` not stubbed per contract | Stub `Optional` explicitly |
| Retry/scheduler tests are flaky | Fake clock yet scheduler still runs for real | Inject scheduler/sleeper or synchronize completion |
| Two tests interfere with each other | Shared static `AdjustableClock` | Create a fresh clock per test |
| Timestamp mismatches after DB round-trip | DB reduces precision | Integration tests and precision rules |
| Test verifies every clock call | Over-constrains implementation | Assert timestamps and business state |
| Unexpected Spring `Clock` bean | Multiple beans or wrong override config | Use explicit qualifiers/test configuration |
| Ambiguous production time zone | Relying on `Clock.systemDefaultZone()` on host | Specify UTC or business zone explicitly |

### 18.1. Quick Debugging Checklist

When you see a time-dependent unit test:

1. Search for `Instant.now()`, `LocalDate.now()`, `new Date()`, or `System.currentTimeMillis()` along the SUT's call path.
2. Identify whether you need an **instant**, a **zoned date**, or **elapsed duration**.
3. Extract the corresponding time source into an appropriate dependency; prefer `Clock` for business timestamps.
4. Clarify the boundary policy: inclusive or exclusive.
5. Set up `Clock.fixed` at three points: before, exactly at, and after the deadline.
6. Never use `sleep` to advance time.
7. If tests are asynchronous, control the scheduler and completion points.
8. Assert outputs/state and external effects; do not verify clock read counts unless part of the contract.
9. Verify persisted timestamp precision via integration tests when needed.
10. Ensure each test has isolated fixtures and never mutates global machine time/time zone.

## 19. Anti-Patterns to Avoid

### 19.1. Changing the Test Machine's System Clock

Never ask developers or CI to change the OS date/time to run a unit test. Doing so disrupts other applications, TLS, file timestamps, and background tasks on the machine.

### 19.2. Mutating the JVM-Wide Default Time Zone

~~~java
TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
~~~

This mutates **JVM global state** and can affect tests running in parallel. If a test cannot pass under an arbitrary default time zone, update the SUT to accept `ZoneId` or `Clock` explicitly.

### 19.3. Making an `AdjustableClock` Static

~~~java
static final AdjustableClock CLOCK = new AdjustableClock(
        Instant.parse("2030-05-01T10:00:00Z"));
~~~

If tests call `CLOCK.advance(...)` on a shared instance, subsequent tests start at whatever time the previous test left behind. Even `Mockito.reset(store)` does not reset `CLOCK` to its initial instant. Create a new fixture for each test.

### 19.4. Mocking the Business Class Under Test

~~~java
GrantService service = mock(GrantService.class);

when(service.state("G-1"))
        .thenReturn(GrantState.EXPIRED);
~~~

This test only proves Mockito returns the stubbed enum, without running real expiration checks. Use the **real `GrantService`**, inject a fixed clock, and mock `GrantStore`.

### 19.5. Trying to Test Time via Over-Verification

~~~java
verify(clock, times(1)).instant();
~~~

Even when this test passes, it does not prove grants expire accurately. The SUT could use the wrong timestamp, wrong comparator, or wrong validity. Assert **`issuedAt`, `expiresAt`, `ACTIVE`/`EXPIRED`**, and persisted data.

## 20. Practice Exercises

### Exercise 1 — Refactor `Instant.now`

Take an `isExpired` method calling `Instant.now()` directly. Refactor to constructor-injected `Clock`. Write tests for just before and right at the deadline.

### Exercise 2 — Issue a Grant with a 30-Minute TTL

Using `Clock.fixed(Instant.parse("2030-05-01T10:00:00Z"), ZoneOffset.UTC)`, issue a grant with `Duration.ofMinutes(30)`. Assert `issuedAt`, `expiresAt`, and `verify(store).save(expected)`.

### Exercise 3 — Nanosecond Boundaries

Test `now = expiresAt.minusNanos(1)`, `now = expiresAt`, and `now = expiresAt.plusNanos(1)`. Explain why "a few minutes before" and "a few hours after" miss off-by-one bugs.

### Exercise 4 — Remove `Thread.sleep`

Rewrite a test that used `Thread.sleep(100)` to wait for grant expiration using `Clock.offset`. Compare runtime and repeatability.

### Exercise 5 — `AdjustableClock` and a Single SUT Instance

Using `AdjustableClock` from Section 10, create one `GrantService`, then advance the clock by 14 minutes and by 1 more minute. Assert both `ACTIVE` and `EXPIRED` states on the same grant.

### Exercise 6 — Zones on the Same `Instant`

Use `2030-05-01T23:30:00Z`. Compare `LocalDate.now` under `UTC` and `Asia/Ho_Chi_Minh`. Explain why `withZone` does not change the instant.

### Exercise 7 — End-of-Local-Day Rule

Compute the exclusive expiration instant of a promo code valid through the end of `2030-12-31` in `Asia/Ho_Chi_Minh`. Test before, at, and after that mark.

### Exercise 8 — A Clock Is Not a Scheduler

Given a polling service using `Clock` that still calls real `Thread.sleep`, propose a controllable `Sleeper` interface or executor/scheduler. Test the retry count without waiting in real time.

### Exercise 9 — Mockito Mock `Clock` vs. `Clock.fixed`

Try writing `Clock clock = mock(Clock.class)` stubbing only `instant()`; call `LocalDate.now(clock)` and explain the unstubbed `getZone()` failure. Switch to `Clock.fixed` to fix it.

### Exercise 10 — Distinguish Timestamps and Elapsed Time

Design two functions: one creating a token expiration mark, one measuring processing duration. Choose `Clock/Instant` or `System.nanoTime()` for each and explain why.

### Exercise 11 — Avoid Global Time Zones

A test calls `TimeZone.setDefault` to make `LocalDate.now()` return a desired date. Refactor the SUT to use `LocalDate.now(clock)`; create a clock with the test zone instead of mutating JVM global state.

### Exercise 12 — Verify Persistence Precision

Assume the DB truncates nanoseconds to milliseconds when saving `expiresAt`. Specify which unit tests protect deadline logic and which integration test is needed to verify storage precision/round-trip.

## 21. Lesson Completion Checklist

- [ ] Recognize current time as an external dependency to control in unit tests.
- [ ] Know how to inject `Clock` via constructor while keeping the SUT real.
- [ ] Use `Clock.systemUTC()` for production time sources when appropriate.
- [ ] Use `Clock.fixed(Instant, ZoneId)` to construct test timestamps.
- [ ] Use `Clock.offset` to simulate another point in time without sleeping.
- [ ] Understand `Clock.withZone` does not change the instant, only the zone.
- [ ] Know `Clock.tick` adjusts resolution rather than scheduling tasks.
- [ ] Distinguish `Instant`, `LocalDate`, `ZonedDateTime`, and `ZoneId`.
- [ ] Avoid relying on the default JVM time zone when the contract specifies a zone.
- [ ] Understand inclusive vs. exclusive expiration semantics.
- [ ] Test before, right at, and after the deadline.
- [ ] Read the clock once when deriving timestamps from a single decision.
- [ ] Know when to use `Duration` vs. calendar days.
- [ ] Never use `Thread.sleep` to test expiration.
- [ ] Never treat `Clock` as a scheduler or monotonic timer.
- [ ] Know how to use Mockito for stores/gateways without mocking the SUT.
- [ ] Verify only important external effects instead of clock invocation counts.
- [ ] Never share a mutable `AdjustableClock` across tests.
- [ ] Recognize risks from DST, DB precision, and distributed systems.
- [ ] Can explain why `Clock`-based tests remain resilient under valid refactoring.

**Remember:** `Clock` turns current time from a hidden dependency on the system clock into an **explicit, controllable input**. In production, configure the clock to match the application's time zone policy; in unit tests, use `Clock.fixed` or `Clock.offset` to establish exact timestamps under test. **Keep the SUT real**, mock I/O ports with Mockito, and assert outcomes and meaningful interactions. That way, expiration tests need no sleeping, no system-clock tampering, and do not become fragile to CI execution speed.
