# Clock and Testable Time Handling Design

In Java 27, rules such as **"verification code expires after 5 minutes"**, **"what date is today in Hanoi"**, or **"is the order overdue"** all depend on the current point in time. If business logic calls **Instant.now()**, **LocalDate.now()**, or **System.currentTimeMillis()** directly in multiple places, tests can produce different results depending on wall-clock time, host machine time zone, or the moment a day rolls over.

**java.time.Clock** solves this problem by turning the time source into a **replaceable dependency**. In production, the application uses the system clock. In tests, you can supply a clock returning a fixed instant, a clock shifted into the future, or a clock with a specific time zone. Business logic does not need to change.

This lesson focuses on APIs applicable in Java 27, particularly **Clock**, **Instant**, **LocalDate**, **ZonedDateTime**, **Duration**, **ZoneId**, and **InstantSource**. Legacy date/time APIs and preview features are not used.

## 1. The Problem with Reading Time Directly

Consider a method checking whether a code has expired:

~~~java
import java.time.Instant;

static boolean expired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}
~~~

This code works, yet it has a hidden dependency: **the real clock of the machine running the application**.

When writing tests, you cannot control the exact instant **Instant.now()** returns. A test around an expiration boundary might pass at one moment and fail milliseconds later. If you need to test "before deadline", "at deadline", and "after deadline", inserting **Thread.sleep** is slow and unreliable.

Improved approach:

~~~java
import java.time.Clock;
import java.time.Instant;

static boolean expired(Instant deadline, Clock clock) {
    Instant now = clock.instant();
    return !now.isBefore(deadline);
}
~~~

Now the method does not decide for itself which clock to read. The caller can pass:

~~~java
Clock production = Clock.systemUTC();

Clock testClock = Clock.fixed(
    Instant.parse("2026-11-27T10:00:00Z"),
    java.time.ZoneOffset.UTC
);
~~~

It is the same **expired** function, yet the test controls **now**. This is the foundation of *deterministic testing* — tests that yield stable results for the same inputs.

### 1.1. Dependency Diagram

~~~mermaid
flowchart LR
    A["Business logic"] --> B["java.time.Clock"]
    B --> C["Clock.systemUTC() in production"]
    B --> D["Clock.fixed(...) in tests"]
    B --> E["Clock.offset(...) for future scenarios"]
~~~

The key design shift is: **the current time is passed in through an abstraction** rather than queried directly at the decision point.

## 2. Understanding Three Concepts: Instant, Time Zone, and Local Time

To use **Clock** properly, distinguish three different layers of information.

| Concept | Java type | Meaning |
|---|---|---|
| An absolute point on the timeline | **Instant** | Used for creation timestamps, expiration deadlines, system events |
| Time rules by geographic region | **ZoneId** | For example **Asia/Ho_Chi_Minh**, **Europe/Berlin** |
| Local date/time | **LocalDate**, **LocalTime**, **ZonedDateTime** | Used for business calendars, payment dates, or display |

**Instant** does not store a time zone. A single instant can be displayed as different dates and times across different regions.

~~~java
import java.time.Instant;
import java.time.ZoneId;

Instant moment = Instant.parse("2026-12-31T17:30:00Z");

System.out.println(moment.atZone(ZoneId.of("UTC")));
System.out.println(moment.atZone(ZoneId.of("Asia/Ho_Chi_Minh")));
~~~

Output:

~~~text
2026-12-31T17:30Z[UTC]
2027-01-01T00:30+07:00[Asia/Ho_Chi_Minh]
~~~

Both lines describe **the same Instant**, yet Vietnam has already entered 2027-01-01.

Therefore, for a rule like **"becomes due on the new day"**, you must specify **which time zone defines the new day**. Using the server's default time zone can break the rule when changing deployment environments.

### 2.1. What Does `Clock` Store?

A **Clock** provides two things:

1. **clock.instant()**: the instant returned by the clock.
2. **clock.getZone()**: the time zone used when converting that instant to local date/time.

**Clock** factories can return a system clock, a fixed clock, or a clock transformed from another clock. A `Clock` does not have to reflect real wall-clock time: a **fixed** clock intentionally stands still.

## 3. Essential `Clock` Factory Methods

Java SE 27 provides several ways to construct a `Clock`.

| Factory or method | Behavior | When to use |
|---|---|---|
| **Clock.systemUTC()** | Reads the system clock; uses UTC when converting to local time | Event timestamps, deadlines, and server applications |
| **Clock.system(ZoneId)** | Reads the system clock with the specified time zone | Date/time rules tied to a specific region |
| **Clock.systemDefaultZone()** | Reads the system clock with the environment's default zone | Only when requirements genuinely tie to the host machine's zone |
| **Clock.fixed(Instant, ZoneId)** | Always returns an unchanging **Instant** | Deterministic testing, boundary checks |
| **Clock.offset(Clock, Duration)** | Adds a **Duration** to the instant returned by the base clock | Simulating before/after a reference point |
| **Clock.tick(Clock, Duration)** | Returns instants truncated to the specified tick interval | Displaying/grouping data at a coarser resolution |
| **Clock.tickSeconds(ZoneId)** | System clock rounded down to whole seconds | UIs or data not needing sub-second fractions |
| **Clock.tickMinutes(ZoneId)** | System clock rounded down to whole minutes | Displaying or bucketing by minute |
| **Clock.tickMillis(ZoneId)** | System clock rounded down to whole milliseconds | When millisecond-level display is needed |
| **clock.withZone(ZoneId)** | Returns another `Clock` sharing the time source characteristics with a different zone | Comparing the same instant across regions |
| **clock.millis()** | Instant in milliseconds since the epoch | Compatibility with APIs needing **long**; usually prefer **Instant** |

### 3.1. Production Clocks: `systemUTC` and `system(zone)`

When handling timestamps stored in databases or APIs:

~~~java
Clock clock = Clock.systemUTC();

Instant createdAt = clock.instant();
Instant expiresAt = createdAt.plusSeconds(300);
~~~

**Clock.systemUTC()** is a good default when logic only needs an instant. **UTC** here is the zone used for interpreting local date/time, not a different physical clock source from other regions.

When computing a business date in Vietnam:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.system(businessZone);

LocalDate businessDate = LocalDate.now(clock);
~~~

**Clock.systemDefaultZone()** can make behavior depend on developer machine, CI, or server settings. It is better to declare the business time zone explicitly in application configuration.

### 3.2. Fixed Clock: `fixed`

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-11-27T10:15:30Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(clock.instant());
System.out.println(LocalDate.now(clock));
System.out.println(LocalDate.now(clock));
~~~

Output:

~~~text
2026-11-27T10:15:30Z
2026-11-27
2026-11-27
~~~

A fixed instant does not advance even if you call **clock.instant()** multiple times or the program runs longer. Thus, **Thread.sleep** cannot "advance time" on a **Clock.fixed**.

This exact property keeps tests immune to CPU speed or OS scheduler jitter.

### 3.3. Offset Clock: `offset`

~~~java
Clock base = Clock.fixed(
    Instant.parse("2026-11-27T10:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
Clock oneDayEarlier = Clock.offset(base, Duration.ofDays(-1));

System.out.println(base.instant());
System.out.println(oneHourLater.instant());
System.out.println(oneDayEarlier.instant());
~~~

Output:

~~~text
2026-11-27T10:00:00Z
2026-11-27T11:00:00Z
2026-11-26T10:00:00Z
~~~

If the base clock is **fixed**, the offset clock likewise does not advance with real time. It always returns the base instant plus the **Duration**.

If the base clock is **systemUTC()**, the result of **Clock.offset** continues advancing with the system clock, permanently shifted by a fixed amount.

### 3.4. Ticking Clock: `tick`

~~~java
Clock base = Clock.fixed(
    Instant.parse("2026-11-27T10:00:46Z"),
    ZoneOffset.UTC
);

Clock everyThirtySeconds =
    Clock.tick(base, Duration.ofSeconds(30));

System.out.println(everyThirtySeconds.instant());
~~~

Output:

~~~text
2026-11-27T10:00:30Z
~~~

**tick** does not wake up a program at intervals. It simply caps the resolution of returned instants by truncating to a tick boundary. Implementations may cache results, so tick transitions can be observed slightly behind the underlying clock.

Do not use **Clock.tick** as a timer, job scheduler, or high-precision duration stopwatch. Tick durations must satisfy API constraints; for example, negative tick lengths are invalid, and sub-millisecond intervals must evenly divide one second.

## 4. Using `Clock` with `java.time` Types

The **java.time** API provides overloads accepting **Clock**, enabling testing across temporal types without mocking the OS environment.

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-11-27T10:15:30Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

Instant instant = Instant.now(clock);
LocalDate date = LocalDate.now(clock);
LocalTime time = LocalTime.now(clock);
LocalDateTime dateTime = LocalDateTime.now(clock);
ZonedDateTime zoned = ZonedDateTime.now(clock);
OffsetDateTime offsetDateTime = OffsetDateTime.now(clock);
~~~

| Result type | Meaning | Value with the example `Clock` |
|---|---|---|
| **Instant** | Absolute point in time | **2026-11-27T10:15:30Z** |
| **LocalDate** | Date in the clock's zone | **2026-11-27** |
| **LocalTime** | Time of day in the clock's zone | **17:15:30** |
| **LocalDateTime** | Date and time, no zone stored | **2026-11-27T17:15:30** |
| **ZonedDateTime** | Date and time with zone | **2026-11-27T17:15:30+07:00[Asia/Ho_Chi_Minh]** |
| **OffsetDateTime** | Date and time with concrete offset | **2026-11-27T17:15:30+07:00** |

When only a timestamp is needed for storage and comparison, **Instant** is usually better than **LocalDateTime**, because **LocalDateTime** lacks the information required to define an absolute instant globally.

When "today" on a calendar is needed, use **LocalDate.now(clock)** with a `Clock` carrying the business time zone.

**Note:** Never call no-argument **LocalDate.now()** in the middle of a module that already uses `Clock` injection; that reintroduces a hidden dependency on the system clock and default time zone.

## 5. Dependency Injection: Passing `Clock` via Constructor

A clean testable design is **constructor injection**: a service receives **Clock** at construction and stores it in a **final** field.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class AuditService {
    private final Clock clock;

    public AuditService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public Instant occurredAt() {
        return clock.instant();
    }
}
~~~

In production:

~~~java
AuditService auditService = new AuditService(Clock.systemUTC());
~~~

In tests:

~~~java
Clock fake = Clock.fixed(
    Instant.parse("2026-11-27T12:00:00Z"),
    ZoneOffset.UTC
);

AuditService auditService = new AuditService(fake);

if (!auditService.occurredAt().equals(
        Instant.parse("2026-11-27T12:00:00Z"))) {
    throw new AssertionError("Unexpected timestamp");
}
~~~

**AuditService** needs no changes between environments. Tests do not need `sleep` or OS clock manipulation.

### 5.1. Choosing the Scope of `Clock`

You can pass a **Clock** into each service that needs time. In large applications, create the `Clock` at the **composition root** (where dependencies are wired, such as application configuration) and pass it to relevant services.

~~~java
Clock appClock = Clock.systemUTC();

AuditService audit = new AuditService(appClock);
TokenService tokens = new TokenService(appClock);
~~~

This keeps the policy for "where current time comes from" consistent across the system. When a business operation needs its own region, represent **ZoneId** independently rather than assuming all operations share the global `Clock`'s zone.

Avoid these two patterns:

~~~java
// Hidden dependency: hard to replace in tests.
private static final Instant STARTED_AT = Instant.now();

// Each call reads the system clock directly.
static Instant getDeadline() {
    return Instant.now().plusSeconds(300);
}
~~~

In both cases, swapping the test `Clock` will not affect code that reads time directly.

## 6. Complete Example: Testing an Expiring Access Token

Problem: an access token is valid for **5 minutes** from issuance. We agree on the boundary rule:

> The token **is expired when `now` is greater than or equal to `expiresAt`**. Right at `expiresAt`, the token is no longer valid.

Save the following example in **ClockTokenDemo.java**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public class ClockTokenDemo {

    record AccessToken(
        String id,
        Instant issuedAt,
        Instant expiresAt
    ) {
        AccessToken {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(issuedAt, "issuedAt");
            Objects.requireNonNull(expiresAt, "expiresAt");

            if (id.isBlank() || !expiresAt.isAfter(issuedAt)) {
                throw new IllegalArgumentException("Invalid token");
            }
        }
    }

    static final class TokenService {
        private final Clock clock;

        TokenService(Clock clock) {
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        AccessToken issue(String id, Duration validity) {
            Objects.requireNonNull(validity, "validity");
            if (validity.isZero() || validity.isNegative()) {
                throw new IllegalArgumentException(
                    "Validity must be greater than 0"
                );
            }

            Instant issuedAt = clock.instant();
            Instant expiresAt = issuedAt.plus(validity);
            return new AccessToken(id, issuedAt, expiresAt);
        }

        boolean isExpired(AccessToken token) {
            Objects.requireNonNull(token, "token");
            Instant now = clock.instant();
            return !now.isBefore(token.expiresAt());
        }
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-11-27T10:00:00Z");

        Clock frozen = Clock.fixed(start, ZoneOffset.UTC);
        AccessToken token = new TokenService(frozen).issue(
            "T-01", Duration.ofMinutes(5)
        );

        Clock before = Clock.offset(
            frozen, Duration.ofMinutes(4)
        );
        Clock exactlyAtDeadline = Clock.offset(
            frozen, Duration.ofMinutes(5)
        );
        Clock after = Clock.offset(
            frozen, Duration.ofMinutes(6)
        );

        boolean beforeExpired =
            new TokenService(before).isExpired(token);
        boolean exactExpired =
            new TokenService(exactlyAtDeadline).isExpired(token);
        boolean afterExpired =
            new TokenService(after).isExpired(token);

        System.out.println("Issued: " + token.issuedAt());
        System.out.println("Expires: " + token.expiresAt());
        System.out.println("Before: " + beforeExpired);
        System.out.println("At deadline: " + exactExpired);
        System.out.println("After: " + afterExpired);

        if (beforeExpired || !exactExpired || !afterExpired) {
            throw new AssertionError("Incorrect expiration rule");
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac ClockTokenDemo.java
java ClockTokenDemo
~~~

Output:

~~~text
Issued: 2026-11-27T10:00:00Z
Expires: 2026-11-27T10:05:00Z
Before: false
At deadline: true
After: true
~~~

This is **deterministic testing**, because all instants come from `Clock` instances explicitly created by the test. There is no need to wait five minutes and no dependence on when the runner clicks run.

### 6.1. What the Example Demonstrates

1. **TokenService** never calls **Instant.now()** directly.
2. Issuance time is read via **clock.instant()** exactly once.
3. **expiresAt** is computed from that same instant using **Duration**.
4. **Clock.fixed** establishes a stable test starting point.
5. **Clock.offset** simulates points before, at, and after expiration.
6. Three cases test boundary conditions against the exact same token data.
7. The **>=** rule is expressed cleanly as **!now.isBefore(expiresAt)**.

In a real token-issuing service, issuance must persist the record or equivalent data securely as required by the system. This example illustrates only **time handling and testing**, not a complete security authentication mechanism.

### 6.2. Why Not Read `now` Twice?

Avoid writing:

~~~java
// Avoid: reading the clock twice for two instants of the same transaction.
Instant issuedAt = clock.instant();
Instant expiresAt = clock.instant().plus(Duration.ofMinutes(5));
~~~

With a live clock, time can advance between the two calls, making the actual validity differ from the intended duration relative to **issuedAt**.

Prefer:

~~~java
Instant issuedAt = clock.instant();
Instant expiresAt = issuedAt.plus(Duration.ofMinutes(5));
~~~

An operation should capture **a single reference instant** when multiple decisions must remain consistent.

## 7. Testing Date Boundaries and Time Zones

If the requirement is **"today's report in Hanoi"**, use **LocalDate.now(clock)** with Hanoi's time zone, not the UTC date or the server's default date.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant instant = Instant.parse("2026-12-31T17:30:00Z");

Clock utc = Clock.fixed(instant, ZoneId.of("UTC"));
Clock vietnam = Clock.fixed(
    instant, ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(LocalDate.now(utc));
System.out.println(LocalDate.now(vietnam));
~~~

Output:

~~~text
2026-12-31
2027-01-01
~~~

With a single test, you can prove the system handles the New Year transition in Vietnam accurately.

### 7.1. `withZone` Does Not Change the Instant

~~~java
Clock vietnam = Clock.fixed(
    Instant.parse("2026-12-31T17:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

Clock utc = vietnam.withZone(ZoneId.of("UTC"));

System.out.println(vietnam.instant().equals(utc.instant()));
System.out.println(LocalDate.now(vietnam));
System.out.println(LocalDate.now(utc));
~~~

Output:

~~~text
true
2027-01-01
2026-12-31
~~~

**withZone** returns a new `Clock` with a different date/time interpretation, without "shifting" an **Instant** to another point in time. This is an essential difference from **Clock.offset**.

### 7.2. Do Not Rely on Implicit Time Zones for Business Rules

Error-prone code:

~~~java
static boolean canPublish(LocalDate publishDate) {
    return !publishDate.isAfter(LocalDate.now());
}
~~~

Better code:

~~~java
static boolean canPublish(
    LocalDate publishDate,
    Clock businessClock
) {
    LocalDate today = LocalDate.now(businessClock);
    return !publishDate.isAfter(today);
}
~~~

For publishing scoped to a country or company, the business time zone should be configured explicitly. If one system serves multiple regions, **ZoneId** can be selected from validated user or business-unit settings.

## 8. `Duration`, `Period`, and Daylight Saving Time (DST)

The two rules "after 24 hours" and "same time tomorrow" are **not always equivalent** in regions observing *Daylight Saving Time (DST)*.

- **Duration.ofHours(24)** expresses a 24-hour span on the instant timeline.
- **plusDays(1)** on **ZonedDateTime** expresses adding one day on the local calendar, accounting for time-zone rules.

Test example when Europe switches to summer time, using **Europe/Berlin**:

~~~java
import java.time.Duration;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId berlin = ZoneId.of("Europe/Berlin");

ZonedDateTime start = ZonedDateTime.of(
    2026, 3, 28, 12, 0, 0, 0, berlin
);

ZonedDateTime nextCalendarDay = start.plusDays(1);
ZonedDateTime after24Hours = start.plus(Duration.ofHours(24));

System.out.println(start);
System.out.println(nextCalendarDay);
System.out.println(after24Hours);
~~~

Output:

~~~text
2026-03-28T12:00+01:00[Europe/Berlin]
2026-03-29T12:00+02:00[Europe/Berlin]
2026-03-29T13:00+02:00[Europe/Berlin]
~~~

2026-03-29 in Berlin is the spring-forward DST transition day. Hence, the span from 12:00 on the 28th to 12:00 on the 29th in local time is only **23 hours** on the timeline, not 24 hours.

**Design rules:**

- For tokens expiring after **5 minutes**, timeouts after **30 seconds**, or cache TTLs: prefer **Instant** and **Duration**.
- For meetings at **09:00 every day** or due at the **start of the next business day**: use **LocalDate/ZonedDateTime** and calendar rules in the appropriate **ZoneId**.
- For calendar month/year additions, consider **Period** or **plusMonths/plusYears**, since month lengths vary.

**Clock** lets you lock "now" in tests; **ZoneId**, **Duration**, and **Period** let you express the true meaning of temporal rules.

## 9. A Wall-Clock Is Not a Monotonic Elapsed-Time Timer

A common misconception is that you can accurately measure runtime duration by subtracting two calls to **clock.instant()**.

~~~java
// Do not use as a timeout timer requiring monotonicity.
Instant started = clock.instant();
doWork();
Duration elapsed = Duration.between(started, clock.instant());
~~~

The system clock can be adjusted, resynchronized, or have finite resolution. Neither **Clock** nor **Instant** guarantees that returned instants advance smoothly or monotonically. With **Clock.fixed**, the difference between two reads is always 0.

When measuring **elapsed duration** within the same process, use **System.nanoTime()**:

~~~java
long started = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - started;
System.out.println("Elapsed nanos: " + elapsedNanos);
~~~

**System.nanoTime()** is designed to measure elapsed differences between calls, not to generate UTC timestamps. Its absolute value has no relation to the 1970 epoch and must not be stored as an event timestamp.

| Question | Choice |
|---|---|
| When did the event occur? | **Instant** from `Clock` |
| What date is today in Hanoi? | **LocalDate.now(clockWithBusinessZone)** |
| Has the code expired relative to a timestamp? | Compare **Instant**s |
| How long did a task take to run? | Difference of **System.nanoTime()** |
| Run a job after a delay? | Appropriate scheduling/timer mechanism, not **Clock.tick** |

When designing a system that needs to simulate waiting, timeouts, and schedulers in tests, you may need an abstraction for a **scheduler** or **ticker**. Injecting `Clock` alone does not automatically mock blocking wait calls like **Thread.sleep**.

## 10. Separating Time Acquisition from Business Decision Side Effects

A further refinement is separating **reading time** from **making decisions based on time**.

Direct design, suitable for small services:

~~~java
static boolean overdue(Instant dueAt, Clock clock) {
    return !clock.instant().isBefore(dueAt);
}
~~~

Design with a separated decision function for easy multi-value testing:

~~~java
static boolean overdueAt(Instant dueAt, Instant now) {
    return !now.isBefore(dueAt);
}

static boolean overdue(Instant dueAt, Clock clock) {
    Instant now = clock.instant();
    return overdueAt(dueAt, now);
}
~~~

**overdueAt** itself is a pure function of its inputs: no system access, no time-zone dependence, no side effects. It can be tested with deterministic inputs without even constructing a fake `Clock`.

**Clock injection** fits when logic reads time across a service. **Passing `Instant now`** fits when logic needs a single timestamp captured at the call boundary. The two approaches complement each other.

### 10.1. One Instant for the Entire Transaction Logic

When handling a request that checks multiple rules together:

~~~java
Instant now = clock.instant();

boolean expired = !now.isBefore(token.expiresAt());
boolean published = !now.isBefore(article.publishAt());
boolean eventStarted = !now.isBefore(event.startsAt());
~~~

Using a single **now** keeps decisions consistent within that operation. If each check reads `Clock` separately, a request executing right on a boundary can observe two different "current instants".

### 10.2. Put `Clock` in Business Interfaces, Not in Stored Data

Distinguish between:

- **Clock**: runtime time source for logic.
- **Instant createdAt / expiresAt**: stored and exchanged data.
- **ZoneId businessZone**: business policy for interpreting local dates/times.

Never store a `Clock` object in a database record in place of a concrete timestamp. A `Clock` can be live, fixed, offset, or a custom implementation; it is not a substitute for event data.

## 11. When You Only Need `Instant`: `InstantSource`

Since Java 17, the JDK includes **java.time.InstantSource**. **Clock** implements this interface. If a service only needs instants and does not care about time zones, it can accept **InstantSource** instead of `Clock`:

~~~java
import java.time.Instant;
import java.time.InstantSource;
import java.util.Objects;

final class EventStampService {
    private final InstantSource timeSource;

    EventStampService(InstantSource timeSource) {
        this.timeSource = Objects.requireNonNull(timeSource);
    }

    Instant stamp() {
        return timeSource.instant();
    }
}
~~~

Production:

~~~java
EventStampService service =
    new EventStampService(InstantSource.system());
~~~

Testing:

~~~java
Instant fixedTime = Instant.parse("2026-11-27T10:00:00Z");

EventStampService service =
    new EventStampService(InstantSource.fixed(fixedTime));

if (!service.stamp().equals(fixedTime)) {
    throw new AssertionError("Incorrect timestamp");
}
~~~

**InstantSource** provides **system**, **fixed**, **offset**, and **tick** factories plus a **withZone** method returning a `Clock` when needed. Use it to express clear intent: the service **only needs `Instant`**, with no access to **ZoneId**.

| Need | Suitable dependency type |
|---|---|
| Only UTC/epoch instants, no local calendar rules | **InstantSource** |
| Needs **LocalDate.now(clock)** or converting `Instant` by zone | **Clock** |
| Needs only one timestamp already computed by the caller | **Instant** parameter |

Both **Clock** and **InstantSource** are official Java 27 APIs; no external fake-clock library is needed for straightforward tests.

## 12. Boundary-Table Testing

Do not test only "one hour past the deadline". Temporal bugs usually occur **right on the boundary**.

Consider the expiration instant **2026-11-27T10:05:00Z**:

| Checked instant | Expected result if `now >= expiresAt` |
|---|---|
| 2026-11-27T10:04:59.999999999Z | Not expired |
| 2026-11-27T10:05:00Z | Expired |
| 2026-11-27T10:05:00.000000001Z | Expired |
| 2026-11-27T10:06:00Z | Expired |

With a fixed `Clock`, each row can be verified independently:

~~~java
Instant deadline = Instant.parse("2026-11-27T10:05:00Z");

Clock before = Clock.fixed(
    deadline.minusNanos(1), ZoneOffset.UTC
);
Clock at = Clock.fixed(deadline, ZoneOffset.UTC);
Clock after = Clock.fixed(
    deadline.plusNanos(1), ZoneOffset.UTC
);

if (!before.instant().isBefore(deadline)) {
    throw new AssertionError("Before deadline should be valid");
}

if (at.instant().isBefore(deadline)) {
    throw new AssertionError("At deadline should be expired");
}

if (after.instant().isBefore(deadline)) {
    throw new AssertionError("After deadline should be expired");
}
~~~

The example uses plain assertion checks to avoid tying into a specific test framework. In real projects, these cases can be written as parameterized tests in your chosen test framework.

### 12.1. Other Scenarios to Include

- Before, at, and after expiration at nanosecond or millisecond granularity.
- Transition from end of day to the next day in the business time zone.
- Month-ends: Jan 31 to February; leap years and non-leap years.
- Year-end transitions, such as **Dec 31** to **Jan 01**.
- Skipped and repeated hours in DST-observing regions.
- User time zone differing from server time zone.
- Fixed and offset `Clock`s producing expected differences.
- Multiple conditions sharing a single "now" `Instant` within one operation.

## 13. When Tests Need Time to Advance Incrementally

**Clock.fixed** always stands still. If a test must simulate multiple calls on **the same service instance** while explicitly advancing time, you can:

1. Create a new service instance with **Clock.offset(fixed, duration)** at each stage.
2. Pass **Instant now** directly to the decision function.
3. Implement a mutable fake `Clock`, if the contract genuinely requires advancing time state within the same service instance.

Example of a simple fake `Clock` synchronized for multiple threads:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant start, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(start)), zone);
    }

    private AdjustableClock(
        AtomicReference<Instant> current,
        ZoneId zone
    ) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    void advance(Duration delta) {
        Objects.requireNonNull(delta, "delta");
        current.updateAndGet(instant -> instant.plus(delta));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(current, newZone);
    }
}
~~~

Usage in a test:

~~~java
AdjustableClock fake = new AdjustableClock(
    Instant.parse("2026-11-27T10:00:00Z"),
    ZoneOffset.UTC
);

TokenService service = new TokenService(fake);
AccessToken token = service.issue(
    "T-01", Duration.ofMinutes(5)
);

System.out.println(service.isExpired(token)); // false

fake.advance(Duration.ofMinutes(5));
System.out.println(service.isExpired(token)); // true
~~~

In this example, **TokenService** and **AccessToken** are the types defined in Section 6; if running standalone, place the fake-clock snippet in the same scope or adjust declarations accordingly.

A custom `Clock` must keep **instant()**, **getZone()**, and **withZone()** consistent and be thread-safe when used concurrently. With **AtomicReference** in the example, `Clock` views created by **withZone** share the underlying instant state while having separate zones.

Write a custom fake `Clock` only when needed. For most isolated boundary tests, **Clock.fixed** and **Clock.offset** are simpler and less error-prone.

## 14. Practical Application Design Rules

### 14.1. Create `Clock` at Configuration Boundaries

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.system(businessZone);

BillingService billing = new BillingService(businessClock);
~~~

In this design-oriented example, **BillingService** is an application business service, not a JDK class. When instantiating for tests, replace **businessClock** with a fixed `Clock` carrying the same zone.

If the program supports multiple user time zones, pass each user's **ZoneId** per request context and avoid configuring one global `Clock` whose zone would be wrong for some customers.

### 14.2. Record Events with `Instant`, Interpret Dates with `ZoneId`

~~~java
Instant eventAt = clock.instant();

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate dateForUser = eventAt.atZone(userZone).toLocalDate();
~~~

This allows the same event to be displayed accurately across multiple time zones without losing its absolute timestamp.

### 14.3. Turn Boundary Semantics into Explicit Rules

For a deadline, two interpretations are common:

- **Valid while `now < deadline`**; expired at **`now == deadline`**.
- **Valid while `now <= deadline`**; expired only when **`now > deadline`**.

Either can be a valid business requirement. Pick one rule, encode it in a clearly named method, and test right on the equality point.

### 14.4. Do Not Treat the System Clock as a Trusted Security Time Authority

`Clock` injection makes code testable, but does not solve time-source trustworthiness. In security-critical systems, server clocks can drift and distributed systems can experience clock discrepancies.

Address contracts around **clock skew**, trusted time sources, network latency, and where timestamps are recorded. Never let a client supply "current time" as the basis for server-side access-control decisions.

## 15. Common Pitfalls and Misconceptions

| Pitfall | Consequence | Fix |
|---|---|---|
| Scattering **Instant.now()** calls inside services | Hard to test, inconsistent time observations | Inject `Clock` or pass **Instant now** |
| Using no-arg **LocalDate.now()** in multi-timezone business logic | Date depends on host machine's zone | Use **LocalDate.now(clock)** with explicit zone |
| Creating a fixed `Clock` and calling **Thread.sleep** to advance fake time | Fake time never changes | Use `offset`, an advanceable fake clock, or `Instant`-based tests |
| Confusing **withZone** with adding/subtracting hours to an `Instant` | Wrong temporal semantics | `withZone` changes interpretation; **offset** shifts the `Instant` |
| Using **Clock.tick** for scheduling or guaranteed precision | Tick only truncates returned values and may cache | Use an appropriate scheduler/ticker |
| Using **clock.instant()** for benchmarking | `Clock` is not guaranteed monotonic | Use **System.nanoTime()** differences |
| Subtracting **LocalDateTime** to measure TTL across DST | Can diverge from real elapsed duration | Use **Instant** and **Duration** |
| Using **Duration.ofDays(1)** for "same time tomorrow" in DST zones | Can land at 13:00 instead of 12:00 | Use **ZonedDateTime.plusDays(1)** |
| Reading `Clock` multiple times in a single transaction | Can observe different instants | Capture one reference `Instant` |
| Not testing the exact deadline instant | Off-by-one bug between **>=** and **>** | Test before / at / after deadline |
| Relying on **ZoneId.systemDefault()** on servers | Behavior changes across deployment environments | Specify `ZoneId` from business config |
| Storing `Clock` as timestamp data | Does not represent a past event | Store **Instant** |
| Letting clients send "current time" to check token expiration | Trusts an untrusted time source | Rely on time determined by a trusted party |
| Writing a non-thread-safe custom `Clock` | Flaky tests under parallel execution | Prefer standard factories or synchronize properly |

## 16. Suggested Practice Exercise

Design a **ReservationService** accepting **Clock** via constructor. A reservation is held for at most 15 minutes. The reservation data is a record:

~~~java
record Reservation(
    String reservationId,
    Instant reservedAt,
    Instant expiresAt
) {}
~~~

Requirements:

1. Method **reserve(id)** reads time from `Clock` and sets **expiresAt = now.plus(Duration.ofMinutes(15))**.
2. Method **isExpired(reservation)** returns **true** when **now >= expiresAt**.
3. No direct calls to **Instant.now()** inside the service.
4. Write tests using **Clock.fixed**, checking valid at minute 14, expired right at minute 15, and expired after minute 16.
5. Add method **reservationDate(ZoneId)** returning the local date of **reservedAt** in the given time zone.
6. Verify a reservation made at **2026-12-31T17:30:00Z** has reservation date **2027-01-01** in **Asia/Ho_Chi_Minh**.

Hint for the local date method:

~~~java
LocalDate reservationDate(
    Reservation reservation,
    ZoneId zone
) {
    return reservation.reservedAt()
        .atZone(zone)
        .toLocalDate();
}
~~~

The goal of this exercise is to design a service whose every temporal behavior is reproducible in tests while handling both absolute instants and local dates/times properly.

## 17. Takeaways

- **Clock** is an injectable time source that decouples business code from the system clock.
- **Clock.systemUTC()** suits server timestamps; **Clock.system(zone)** serves date/time rules tied to a specific time zone.
- **Clock.fixed(instant, zone)** always returns the same `Instant`, making it an essential boundary-testing tool.
- **Clock.offset(base, duration)** shifts the base clock's instants; it is not the same as changing time zones.
- **Clock.withZone(zone)** changes date/time interpretation while preserving the underlying time source.
- **Clock.tick** controls observation resolution, not task scheduling.
- **Instant.now(clock)** and **LocalDate.now(clock)** let you leverage `Clock` injection directly in `java.time` APIs.
- For TTLs and expirations after an elapsed duration, prefer **Instant + Duration**.
- For local calendar dates/times, use **ZoneId** and distinguish **Duration** from **Period** or **plusDays**.
- When checking deadlines, explicitly specify whether equality with the deadline counts as expired.
- Measure execution duration with **System.nanoTime()** differences, not by treating `Clock` as a monotonic stopwatch.
- If you only need an instant, you can inject **InstantSource**, an official interface since Java 17 that remains applicable in Java 27.
- Good tests verify before, at, and after boundaries without needing **Thread.sleep** or altering system time.

## References

- [Java SE 27 API — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html)
- [Java SE 27 API — InstantSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/InstantSource.html)
- [Java SE 27 API — Instant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html)
- [Java SE 27 API — LocalDate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html)
- [Java SE 27 API — ZonedDateTime](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html)
- [Java SE 27 API — ZoneId](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZoneId.html)
- [Java SE 27 API — Duration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html)
- [Java SE 27 API — Period](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html)
- [Java SE 27 API — System.nanoTime()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime())
