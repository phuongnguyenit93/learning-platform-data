# Clock.system, fixed, and offset — java.time (Java 8+)

> **Topic:** Temporal and Clock. `java.time.Clock` is an abstraction providing the current `Instant` and a `ZoneId` used to determine local date-time. The three factories `Clock.system(...)`, `Clock.fixed(...)`, and `Clock.offset(...)` solve three different goals: reading the real clock, freezing an instant, and shifting an instant by a `Duration`. These APIs have existed since Java 8 and remain in use on modern JDKs.

## 1. Objectives

After this lesson, you will be able to distinguish `systemUTC`, `system(ZoneId)`, and `systemDefaultZone`; write deterministic tests with `fixed`; simulate before/at/after deadlines with `offset`; understand how `Clock.withZone` differs from `Clock.offset`; inject `Clock` into services; and explain why a calendar day can differ from 24 elapsed hours in DST zones.

## 2. The Clock Model: One Instant Source and One ZoneId

| Method | Purpose |
| --- | --- |
| `clock.instant()` | Obtain the `Instant` (absolute point on the timeline) |
| `clock.getZone()` | `ZoneId` used when determining local date-time |
| `clock.withZone(newZone)` | Create a clock with the same time source mechanism but a different zone |
| `clock.millis()` | Milliseconds since the Unix epoch according to the clock |

```java
Clock clock = Clock.systemUTC();
Instant now = clock.instant();
Instant alsoNow = Instant.now(clock);
ZoneId zone = clock.getZone();
long epochMillis = clock.millis();
```

For system clocks, two reads—`clock.instant()` and `Instant.now(clock)`—can differ because time keeps advancing. Only with a **fixed** clock can you assert that two reads are always equal. `Clock` is not a date-time record to store in a database: store `Instant` for events that occurred, use `LocalDate` for civil dates, and `ZonedDateTime` for date-times attached to a `ZoneId`.

## 3. Comparing the Three Factories

| Factory | Instant Source | Zone | Does the clock advance on its own? |
| --- | --- | --- | --- |
| `Clock.systemUTC()` | Real system clock | UTC (ID `Z`) | Yes |
| `Clock.system(zone)` | Real system clock | Specified zone | Yes |
| `Clock.systemDefaultZone()` | Real system clock | Machine's default zone when created | Yes |
| `Clock.fixed(instant,zone)` | A given `Instant` | Specified zone | **No** |
| `Clock.offset(base,duration)` | `Instant` from `base + duration` | **Inherits `base`'s zone** | Depends on `base` |

### 3.1. `Clock.systemUTC()`

```java
Clock utc = Clock.systemUTC();
Instant createdAt = Instant.now(utc);
```

This is the appropriate choice when an absolute timestamp is needed without needing local date-time. Per the Javadoc, it is semantically equivalent to `Clock.system(ZoneOffset.UTC)`. Do not confuse `Instant` with `LocalDateTime`: `LocalDateTime` **has no offset or zone**, so it is not inherently a UTC timestamp.

### 3.2. `Clock.system(ZoneId zone)`

```java
ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
Clock vietnam = Clock.system(hcm);
Instant eventTime = Instant.now(vietnam);
LocalDate localDate = LocalDate.now(vietnam);
ZonedDateTime localDateTime = ZonedDateTime.now(vietnam);
```

The system clock still reports the real instant. The zone `Asia/Ho_Chi_Minh` only affects how that instant is converted into local date and time. Never say that `Clock.system(hcm)` makes `Instant` run "7 hours faster than UTC".

### 3.3. `Clock.systemDefaultZone()`

```java
Clock dependentOnMachine = Clock.systemDefaultZone();
ZoneId zone = dependentOnMachine.getZone();
```

This factory depends on the environment's default time zone (dev machine, CI, container, server). The Javadoc advises avoiding implicit reliance on the default zone whenever possible; use `system(zone)` with an explicitly configured business zone. It is equivalent to `Clock.system(ZoneId.systemDefault())` at clock creation time.

### 3.4. Accuracy and Monotonicity

System clocks use the best clock source available to the runtime: resolution may be milliseconds or better, yet **nanosecond precision is not guaranteed** just because `Instant` has nano precision. Wall clocks can be adjusted by the OS/NTP; they are **not guaranteed to be monotonic**.

To measure elapsed time of code within the same JVM, use differences of `System.nanoTime()` (never convert it into a date-time timestamp). For rigorous microbenchmarks, use JMH. `Clock` remains the proper abstraction for reading **wall-clock timestamps**.

## 4. `Clock.fixed(Instant, ZoneId)`

```java
Instant anchor = Instant.parse("2024-02-29T02:15:30Z");
ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixed = Clock.fixed(anchor, hcm);

Instant a = fixed.instant();
Instant b = fixed.instant();
// a.equals(b) is true, regardless of how long the test runs.
```

Fixed values:

```java
LocalDate d = LocalDate.now(fixed);           // 2024-02-29.
LocalTime t = LocalTime.now(fixed);           // 09:15:30.
LocalDateTime dt = LocalDateTime.now(fixed);  // 2024-02-29T09:15:30.
ZonedDateTime zdt = ZonedDateTime.now(fixed);
// 2024-02-29T09:15:30+07:00[Asia/Ho_Chi_Minh].
```

`fixed` always returns the exact `anchor` and does not advance as real time passes. It is very useful for testing leap days, midnights, payment deadlines, closing dates, or token expiration without needing `Thread.sleep`, changing the OS clock, or mocking static `now()`.

**Note:** `fixed` has no auto-advancing counter. To test another point in time, create another clock, e.g., `Clock.offset(fixed, Duration.ofMinutes(45))`; if a test needs to step forward across multiple events, design a separate controllable test abstraction.

## 5. `Clock.offset(Clock base, Duration offset)`

Factory semantics:

```text
shifted.instant() = base.instant() + offsetDuration
shifted.getZone() = base.getZone()
```

This is an illustrative formula, not Java's internal source code. `Clock.offset` shifts the **`Instant`**, while preserving the `ZoneId`.

```java
Clock base = Clock.fixed(
        Instant.parse("2024-02-29T02:15:30Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

Clock ahead = Clock.offset(base, Duration.ofHours(2));
Clock behind = Clock.offset(base, Duration.ofDays(-1));

// ahead.instant()  = 2024-02-29T04:15:30Z.
// behind.instant() = 2024-02-28T02:15:30Z.
// ZoneId for both remains Asia/Ho_Chi_Minh.
```

A negative `Duration` moves backward into the past. `Duration.ofDays(1)` is **24 elapsed hours**, not always "tomorrow at the same local time". Avoid excessively large durations that could push `Instant` past supported limits.

### 5.1. Offsetting Fixed Stays Fixed; Offsetting System Keeps Running

```java
Clock frozen = Clock.fixed(
        Instant.parse("2024-02-29T02:15:30Z"), ZoneOffset.UTC);

Clock frozenPlus2 = Clock.offset(frozen, Duration.ofHours(2));
Clock realPlus2 = Clock.offset(Clock.systemUTC(),
        Duration.ofHours(2));
```

`frozenPlus2` is always `04:15:30Z`. `realPlus2` still reads real time from the system clock and adds two hours on every read, so it is **non-deterministic**. In unit tests needing exact outputs, use a `fixed` base.

### 5.2. `Clock.offset` Is Not `ZoneOffset`

- `Clock.offset(clock, Duration.ofHours(2))`: shifts the **`Instant`** by +2 hours, without changing `ZoneId`.
- `clock.withZone(ZoneOffset.ofHours(2))`: changes the **display zone** to UTC+02:00, without changing `Instant`.
- `ZoneOffset.ofHours(2)`: a time-zone offset object, **not a `Clock`**.

Given a base of `02:15:30Z` and Vietnam `ZoneId`:

| Approach | Instant | Zone | LocalDateTime |
| --- | --- | --- | --- |
| Base | `02:15:30Z` | `Asia/Ho_Chi_Minh` | `09:15:30` |
| `Clock.offset(base,+2h)` | **`04:15:30Z`** | `Asia/Ho_Chi_Minh` | **`11:15:30`** |
| `base.withZone(+02:00)` | **`02:15:30Z`** | `+02:00` | **`04:15:30`** |

`Clock.system(ZoneOffset.ofHours(2))` also does **not** advance `Instant` by two hours: it merely selects zone `+02:00` for the real system clock.

## 6. `withZone` and Rolling Over into a New Day

```java
Instant moment = Instant.parse("2024-02-29T20:30:00Z");
Clock utc = Clock.fixed(moment, ZoneOffset.UTC);
Clock vietnam = utc.withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

LocalDate a = LocalDate.now(utc);      // 2024-02-29.
LocalDate b = LocalDate.now(vietnam); // 2024-03-01.
```

`utc.instant().equals(vietnam.instant())` is `true`, yet `LocalDate.now` differs. Therefore, "today" must be computed in the **business `ZoneId`**, never assuming the UTC date always equals a branch's local date. `withZone` creates another view over the same clock source; with a system clock, two consecutive reads can still differ as real time advances.


## 7. Injecting Clock into Services Instead of Calling `now()` Directly

Hard-to-test approach:

```java
final class HardToTest {
    boolean expired(Instant cutoff) {
        return !Instant.now().isBefore(cutoff);
    }
}
```

Recommended approach: pass `Clock` via constructor so logic works properly in production while tests can supply `Clock.fixed`.

```java
final class ExpiryService {
    private final Clock clock;

    ExpiryService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant cutoffInclusive) {
        return !Instant.now(clock).isBefore(cutoffInclusive);
    }
}
```

This is a class snippet assuming `java.time` imports; the complete program below includes all imports. Chosen policy: expires **when now equals or is after cutoff**. If the contract requires "expires only strictly after cutoff", change to `isAfter` and test right at the boundary.

Production:

```java
Clock production = Clock.systemUTC();
ExpiryService service = new ExpiryService(production);
```

Test:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2024-02-29T02:15:30Z"), ZoneOffset.UTC);
Instant cutoff = Instant.parse("2024-02-29T03:00:30Z");

Clock exactlyAt = Clock.offset(fixed, Duration.ofMinutes(45));
Clock after = Clock.offset(fixed, Duration.ofHours(2));

// ExpiryService(fixed) -> false.
// ExpiryService(exactlyAt) -> true.
// ExpiryService(after) -> true.
```

**Additional design tip:** Within a calculation needing multiple branches derived from "now", read `Instant now = clock.instant();` **once** and pass that snapshot down. On a system clock, reading multiple times could straddle a day/deadline boundary.

## 8. DST: A Calendar Day Does Not Always Equal 24 Hours

With `ZonedDateTime`, `plusDays(1)` advances one **local calendar day**. In a DST zone, it does not necessarily span 24 elapsed hours. Meanwhile, `Clock.offset(base, Duration.ofHours(24))` always shifts `Instant` by exact **24 hours**:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
Clock clock = Clock.fixed(
        Instant.parse("2024-03-30T11:00:00Z"), paris);

ZonedDateTime start = ZonedDateTime.now(clock);
// 2024-03-30T12:00+01:00[Europe/Paris].

ZonedDateTime calendarNext = start.plusDays(1);
// 2024-03-31T12:00+02:00[Europe/Paris].

ZonedDateTime elapsedNext = ZonedDateTime.now(
        Clock.offset(clock, Duration.ofHours(24)));
// 2024-03-31T13:00+02:00[Europe/Paris].
```

Paris switches DST on 2024-03-31; from 12:00 the prior day to 12:00 the next day, **23 hours elapse**. If the requirement is "tomorrow at 12:00 in Paris", use calendar operations. If the requirement is "after exactly 24 hours", use `Duration` on `Instant` (or `Clock.offset` in tests).

`Clock` is not a scheduler: reading a clock does not trigger callbacks when a deadline arrives. A system needs a separate scheduler/service with retry policies, time zones, and handling for ambiguous DST times when running scheduled local tasks.

## 9. `Clock.tick` and `InstantSource`: Scope Distinction

`Clock.tick(base, duration)` or `Clock.tickMinutes(zone)` lowers the resolution of observed instants; it neither shifts into the future like `offset` nor freezes like `fixed`. The `tick` factories have existed since Java 8; use them when you want a clock stepping at fixed time increments, not for accurate duration benchmarking.

Modern JDKs add the `InstantSource` abstraction when only an `Instant` source is needed without a `ZoneId`. To keep examples Java 8 compatible and support local date-times, this lesson uses `Clock`. There is no reason to use legacy mutable APIs like `java.util.Calendar` for obtaining current date-time in new code.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `Clock.offset` as `ZoneOffset` | Confusing `Instant` shift with time-zone change | `Clock.offset` adds `Duration`; `withZone` changes `ZoneId` |
| Thinking `Clock.system(hcm)` runs 7 hours faster than UTC | Misunderstanding the timeline | `Instant` carries no local offset |
| Using `systemDefaultZone` unchecked | Different results across servers and CI | Inject explicit business `ZoneId` |
| Expecting `fixed` to tick with real time | Test stays at the same instant | Create another clock with `offset` |
| Using `offset(systemClock,...)` for exact tests | Still reads the real wall clock | Start with `Clock.fixed` |
| Confusing 1 calendar day with a 24-hour `Duration` | Wrong near DST | `plusDays` for calendar, `Duration` for elapsed |
| Comparing two system clock reads with `equals` | Time has elapsed in between | Capture a single `Instant` snapshot |
| Using `LocalDateTime.now` as a UTC timestamp | `LocalDateTime` has no offset | `Instant.now(clock)` |
| Assuming `Instant` having nanos guarantees accurate nano system clock | Resolution is not guaranteed | Check runtime contract |
| Using system wall clock for monotonic elapsed measurement | Clock can be adjusted | Difference of `System.nanoTime()` |
| Injecting `Clock` yet calling static `Instant.now()` inside | Tests still depend on host clock | Use `Instant.now(clock)` throughout logic |
| Thinking `Clock` is a scheduler | Does not trigger tasks | Use a dedicated scheduler |


## 11. Runnable Java 8 Program

Save in **`ClockFactoriesDemo.java`**. The program verifies `systemUTC/system(zone)`, `fixed`, positive/negative `offset`, `withZone`, expiration boundaries, and DST. All specific time outputs come from `Clock.fixed`, making them reproducible.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class ClockFactoriesDemo {
    static final class ExpiryService {
        private final Clock clock;
        ExpiryService(Clock clock) { this.clock = clock; }
        boolean isExpired(Instant cutoffInclusive) {
            return !Instant.now(clock).isBefore(cutoffInclusive);
        }
    }
    public static void main(String[] args) {
        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant baseInstant = Instant.parse("2024-02-29T02:15:30Z");
        Clock systemUtc = Clock.systemUTC();
        Clock systemVietnam = Clock.system(hcm);
        Clock fixed = Clock.fixed(baseInstant, hcm);
        Clock twoHoursLater = Clock.offset(fixed, Duration.ofHours(2));
        Clock oneDayEarlier = Clock.offset(fixed, Duration.ofDays(-1));
        Clock sameInstantUtc = fixed.withZone(ZoneOffset.UTC);
        Clock exactCutoff = Clock.offset(fixed, Duration.ofMinutes(45));
        Instant expiresAt = Instant.parse("2024-02-29T03:00:30Z");

        System.out.println("systemUTC zone: " + systemUtc.getZone());
        System.out.println("system(HCM) zone: " + systemVietnam.getZone());
        System.out.println("fixed instant: " + fixed.instant());
        System.out.println("fixed date: " + LocalDate.now(fixed));
        System.out.println("fixed time: " + LocalTime.now(fixed));
        System.out.println("fixed local: " + LocalDateTime.now(fixed));
        System.out.println("fixed zoned: " + ZonedDateTime.now(fixed));
        System.out.println("same instant UTC: " + ZonedDateTime.now(sameInstantUtc));
        System.out.println("offset +2h instant: " + twoHoursLater.instant());
        System.out.println("offset +2h zone: " + twoHoursLater.getZone());
        System.out.println("offset +2h local: " + LocalDateTime.now(twoHoursLater));
        System.out.println("offset -1d instant: " + oneDayEarlier.instant());
        System.out.println("before expiry: " + new ExpiryService(fixed).isExpired(expiresAt));
        System.out.println("at expiry: " + new ExpiryService(exactCutoff).isExpired(expiresAt));
        System.out.println("after expiry: " + new ExpiryService(twoHoursLater).isExpired(expiresAt));

        Clock parisFixed = Clock.fixed(
                Instant.parse("2024-03-30T11:00:00Z"),
                ZoneId.of("Europe/Paris"));
        ZonedDateTime parisStart = ZonedDateTime.now(parisFixed);
        ZonedDateTime calendarNext = parisStart.plusDays(1);
        ZonedDateTime elapsedNext = ZonedDateTime.now(
                Clock.offset(parisFixed, Duration.ofHours(24)));
        System.out.println("Paris calendar +1d: " + calendarNext);
        System.out.println("Paris clock offset +24h: " + elapsedNext);
        System.out.println("Elapsed hours for calendar day: "
                + Duration.between(parisStart, calendarNext).toHours());

        if (!systemUtc.getZone().equals(ZoneOffset.UTC)
                || !systemVietnam.getZone().equals(hcm)
                || !fixed.instant().equals(baseInstant)
                || !LocalDate.now(fixed).equals(LocalDate.of(2024, 2, 29))
                || !LocalTime.now(fixed).equals(LocalTime.of(9, 15, 30))
                || !LocalDateTime.now(fixed).equals(
                        LocalDateTime.of(2024, 2, 29, 9, 15, 30))
                || !ZonedDateTime.now(fixed).toString().equals(
                        "2024-02-29T09:15:30+07:00[Asia/Ho_Chi_Minh]")
                || !sameInstantUtc.instant().equals(fixed.instant())
                || !sameInstantUtc.getZone().equals(ZoneOffset.UTC)
                || !twoHoursLater.instant().equals(
                        Instant.parse("2024-02-29T04:15:30Z"))
                || !twoHoursLater.getZone().equals(hcm)
                || !LocalDateTime.now(twoHoursLater).equals(
                        LocalDateTime.of(2024, 2, 29, 11, 15, 30))
                || !oneDayEarlier.instant().equals(
                        Instant.parse("2024-02-28T02:15:30Z"))
                || new ExpiryService(fixed).isExpired(expiresAt)
                || !new ExpiryService(exactCutoff).isExpired(expiresAt)
                || !new ExpiryService(twoHoursLater).isExpired(expiresAt)
                || !calendarNext.toString().equals(
                        "2024-03-31T12:00+02:00[Europe/Paris]")
                || !elapsedNext.toString().equals(
                        "2024-03-31T13:00+02:00[Europe/Paris]")
                || Duration.between(parisStart, calendarNext).toHours() != 23) {
            throw new AssertionError("Clock factory example failed");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ in Java 8 mode (or use JDK 8 `javac`):

```bash
javac --release 8 ClockFactoriesDemo.java
java ClockFactoriesDemo
```

**Verified stdout on OpenJDK 24:**

```text
systemUTC zone: Z
system(HCM) zone: Asia/Ho_Chi_Minh
fixed instant: 2024-02-29T02:15:30Z
fixed date: 2024-02-29
fixed time: 09:15:30
fixed local: 2024-02-29T09:15:30
fixed zoned: 2024-02-29T09:15:30+07:00[Asia/Ho_Chi_Minh]
same instant UTC: 2024-02-29T02:15:30Z
offset +2h instant: 2024-02-29T04:15:30Z
offset +2h zone: Asia/Ho_Chi_Minh
offset +2h local: 2024-02-29T11:15:30
offset -1d instant: 2024-02-28T02:15:30Z
before expiry: false
at expiry: true
after expiry: true
Paris calendar +1d: 2024-03-31T12:00+02:00[Europe/Paris]
Paris clock offset +24h: 2024-03-31T13:00+02:00[Europe/Paris]
Elapsed hours for calendar day: 23
Checks passed.
```

**Reading the output:** The zones of the two system clocks can be checked without printing real wall time. All other `Instant` and local time values derive from the fixed anchor. `offset +2h` advances the `Instant` while keeping Vietnam's `ZoneId`; `same instant UTC` switches the view to UTC without shifting the `Instant`. The three deadline checks verify the inclusive rule. DST in Paris produces two different display hours when adding 1 calendar day vs. 24 elapsed hours.

## 12. Exercises and Answers

**Exercise 1.** Create a system UTC clock and a system clock for Vietnam.

```java
Clock utc = Clock.systemUTC();
Clock hcm = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
```

**Exercise 2.** Fix `2024-12-31T17:00Z` and obtain the date in Vietnam.

```java
Clock fixed = Clock.fixed(
        Instant.parse("2024-12-31T17:00:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
LocalDate date = LocalDate.now(fixed); // 2025-01-01.
```

**Exercise 3.** Shift a `Clock.fixed` back 90 minutes: `Clock.offset(fixed,Duration.ofMinutes(-90))`. The zone does not change.

**Exercise 4.** Switch a fixed `Clock`'s view to UTC without changing its `Instant`: `fixed.withZone(ZoneOffset.UTC)`.

**Exercise 5.** Is `Clock.offset(Clock.systemUTC(), Duration.ofHours(2))` fixed? **No**. It still reads the real system clock.

**Exercise 6.** Does `Clock.system(ZoneOffset.ofHours(7))` make `Instant` run seven hours ahead of UTC? **No**. The zone affects only local representations.

**Exercise 7.** A service that expires right at the cutoff should use `now.isAfter(cutoff)` or `!now.isBefore(cutoff)`? The second one, if the policy is inclusive.

**Exercise 8.** Paris on a DST transition: are tomorrow at the same 12:00 and after exactly 24 hours always the same? **No**; for example, on 2024-03-31 they differ by one local hour.

**Exercise 9.** Why not use `Clock.fixed` in production for event timestamps? Because every read returns the same instant, violating the requirement to record when events actually occurred.

**Exercise 10.** If you inject `Clock` into a service yet still call zero-arg `Instant.now()` inside, is it deterministic? **No**. You must use `Instant.now(clock)` everywhere time-dependent logic runs.

## 13. Current Official Documentation

- [Oracle Java SE 26 — Clock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): `systemUTC`/`systemDefaultZone`/`system`, `fixed`, `offset`, `withZone`, `tick`, and resolution.
- [Oracle Java SE 26 — Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): absolute points and `now(Clock)`.
- [Oracle Java SE 26 — Duration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): exact hours/seconds amounts.
- [Oracle Java SE 26 — ZoneId](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html): regions and DST rules.
- [Oracle Java SE 26 — ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): local timeline and `plusDays`.
- [Oracle Java SE 8 — Clock](https://docs.oracle.com/javase/8/docs/api/java/time/Clock.html): Java 8 compatible API.

**Conclusion:** `system` reads real time, `fixed` holds a constant `Instant`, and `offset` shifts `Instant` by a `Duration` **without changing `ZoneId`**. `withZone` changes how local time is viewed without shifting the `Instant`. Inject `Clock` to decouple business logic from real time, and use `fixed` + `offset` for tests across time boundaries.
