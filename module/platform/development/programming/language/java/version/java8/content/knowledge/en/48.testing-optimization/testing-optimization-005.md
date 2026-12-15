# Fixed Clocks and Date-Time Boundaries in Java

## 1. Objectives and scope

Applications frequently have to enforce time-dependent rules: orders expiring at midnight, local daily reports, work schedules, payment deadlines, recurring events across time zones, or intervals spanning daylight-saving changes. If code calls system time directly everywhere, tests become dependent on the actual date/time, runtime environment, and host time zone.

Within **Testing and Optimization**, this lesson focuses on making time-based logic repeatably testable. Java provides **`java.time.Clock`** to represent a swappable time source. By passing `Clock` into business logic, tests can use **`Clock.fixed`** to always observe a deterministic point in time. The types **`Instant`, `LocalDate`, `LocalTime`, `LocalDateTime`, `ZonedDateTime`, `ZoneId`, `ZoneRules`, `Duration`, and `Period`** model time boundaries explicitly.

The APIs in this article belong to `java.time`, available since Java 8 and maintained in modern JDKs. Examples target Java 17+, compiled with **`javac --release 17`**; stdout was verified on **OpenJDK 24.0.2**.

After this lesson, you will be able to:

1. Distinguish an absolute instant (`Instant`), local date (`LocalDate`), local time (`LocalTime`), and zoned date-time.
2. Use `Clock.fixed` to create tests independent of the system clock.
3. Pass `Clock` via constructors or methods instead of calling `now()` directly inside business logic.
4. Use `Clock.offset` and `Clock.tick` to simulate past/future time and unit-level precision.
5. Determine start of day and start of next day by `ZoneId`.
6. Construct intervals **`[start, end)`** inclusive of `start` and exclusive of `end`.
7. Test 23-hour or 25-hour DST days.
8. Understand DST gaps (non-existent local times) and overlaps (local times occurring twice).
9. Choose an explicit policy when converting `LocalDateTime` to `ZonedDateTime`.
10. Distinguish `Period` (calendar) from `Duration` (elapsed time).
11. Decouple business time zones from the host machine's default time zone.
12. Write stable tests for expirations, leap days, month-ends, midnight boundaries, and DST transitions.
13. Know when `Clock` is needed versus the monotonic `System.nanoTime()` clock.

## 2. Time concepts to keep separate

A common mistake is using one date-time type for every scenario. Java provides distinct types to represent distinct concepts:

| Type | Meaning | Has time zone/offset? |
|---|---|---|
| `Instant` | A single point on the UTC timeline | Stores no `ZoneId`; represents an absolute instant |
| `LocalDate` | A calendar date, e.g. `2025-01-31` | No |
| `LocalTime` | Time of day, e.g. `09:30` | No |
| `LocalDateTime` | Date + time on a local wall clock | No |
| `ZoneId` | Time-zone rules, e.g. `America/New_York` | Rule identifier |
| `ZoneOffset` | Fixed offset from UTC, e.g. `-05:00` | Fixed offset |
| `ZonedDateTime` | Local date-time + `ZoneId` + resolved offset | Yes |
| `Duration` | Time span in seconds/nanoseconds | Not zone-bound |
| `Period` | Time span in calendar years/months/days | Not zone-bound |

### Instant is a point in time; LocalDateTime is wall-clock time

For example, `2024-03-10T06:30:00Z` is a single `Instant`. At that exact moment, New York might read `01:30` with offset `-05:00`; after a DST transition, another `Instant` might display as `03:30` with offset `-04:00`.

`LocalDateTime` `2024-03-10T02:30` by itself does not identify any `Instant`. Converting it to an instant requires a `ZoneId` and handling zone rules at that date and time.

### ZoneId and ZoneOffset differ

- `ZoneOffset.of("-05:00")` represents a fixed offset; it does not automatically shift to `-04:00` when New York switches DST.
- `ZoneId.of("America/New_York")` carries region rules from the runtime's time-zone database; its offset changes over time.
- For civil calendars, meetings, workdays, and regional deadlines, a **region `ZoneId`** is usually needed.
- For protocol timestamps or absolute points in time, use `Instant`; convert to a zone only for display or applying local rules.

**Do not use ambiguous abbreviations** like `EST` or `CST` in place of region IDs when business logic requires DST rules. Prefer explicit IDs such as `America/New_York`, `Europe/Paris`, or `Asia/Ho_Chi_Minh`.

## 3. Clock is a swappable time source

`Clock` is an abstraction providing the current instant and a zone used to convert instants to local date-times. Common factories:

~~~java
Clock systemUtc = Clock.systemUTC();
Clock systemNewYork = Clock.system(ZoneId.of("America/New_York"));
Clock fixed = Clock.fixed(
        Instant.parse("2025-01-31T23:30:00Z"), ZoneOffset.UTC);
~~~

- `Clock.systemUTC()` provides system time in UTC.
- `Clock.system(zone)` provides system time in an explicit zone.
- `Clock.systemDefaultZone()` uses the machine's default zone; appropriate when genuinely following host settings, though it introduces environment dependency.
- `Clock.fixed(instant, zone)` always returns the same instant.
- `Clock.offset(baseClock, duration)` creates a clock offset by a duration relative to the base clock.
- `Clock.tick(baseClock, duration)` creates a clock that truncates to the specified tick unit.

Standard `Clock` implementations are immutable and thread-safe per the API. `Clock.fixed` is especially useful in tests because it does not depend on real elapsed time.

### Why is Clock.fixed not a ticking clock?

It always returns the same `Instant`; waiting 10 seconds does not advance time. This is intentional so tests are reproducible. If you need to simulate advancing into the future, use `Clock.offset` or a test-controlled clock abstraction.

### Do not call zero-argument now() deep in business logic

~~~java
// Hard to test because it depends on the system clock:
LocalDate today = LocalDate.now();

// Controllable in tests:
LocalDate today = LocalDate.now(clock);
~~~

The `now(clock)` methods allow swapping the time source. If a class has multiple time-dependent operations, pass `Clock` via its constructor so all operations share an explicit time source and zone.

## 4. Complete Java example 1 — controlling time with Clock.fixed

Create **`FixedClockDemo.java`**:

~~~java
import java.time.*;

public class FixedClockDemo {
    public static void main(String[] args) {
        Instant instant = Instant.parse("2024-03-10T06:30:00Z");
        ZoneId newYork = ZoneId.of("America/New_York");
        Clock clock = Clock.fixed(instant, newYork);
        System.out.println("instant=" + Instant.now(clock));
        System.out.println("date=" + LocalDate.now(clock));
        System.out.println("time=" + LocalTime.now(clock));
        System.out.println("zoned=" + ZonedDateTime.now(clock));
        System.out.println("utc=" + clock.withZone(ZoneOffset.UTC).instant());
    }
}
~~~

Run:

~~~text
javac --release 17 FixedClockDemo.java
java FixedClockDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
instant=2024-03-10T06:30:00Z
date=2024-03-10
time=01:30
zoned=2024-03-10T01:30-05:00[America/New_York]
utc=2024-03-10T06:30:00Z
~~~

**Explanation:**

1. `Instant.parse` creates a deterministic point on the UTC timeline.
2. `Clock.fixed` pins the clock to that exact instant and carries zone `America/New_York`.
3. `Instant.now(clock)` still returns the same instant; the zone does not change the absolute point in time.
4. `LocalDate.now(clock)` and `LocalTime.now(clock)` convert the instant to date/time in the clock's zone.
5. `clock.withZone(UTC)` creates a clock with a different zone while preserving the instant. Changing zones does not add or subtract time.
6. The program does not depend on wall-clock time, so output stays stable across runs with the same JDK/time-zone rules.

### Where is a fixed clock useful?

- Testing payment due dates on or right after expiration.
- Testing end-of-day, start-of-month, and leap-day reports.
- Testing notification send times and retry delays.
- Testing account lockout or session expiration logic.
- Testing events in a branch's local time.

### Do not confuse a fixed clock with simulating a time zone

`Clock.fixed` freezes an instant; the supplied zone only determines how that instant converts to local time. If a test needs to simulate the same moment across multiple locations, reuse the same `Instant` with `clock.withZone` or create two fixed clocks sharing the same `Instant` but with different `ZoneId`s.

## 5. Injecting Clock into business logic

A class that needs the current date should not call `LocalDate.now()` deep inside. Instead, accept a `Clock` externally:

~~~java
public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(LocalDate expiryDate) {
        LocalDate today = LocalDate.now(clock);
        return expiryDate.isBefore(today);
    }
}
~~~

Production creates `Clock.system(zone)` for the business zone. Tests create `Clock.fixed` with a concrete instant. Same class, same logic, swappable time source.

### Where should the zone be chosen?

If business policy states "expiration date in New York time", create the clock with the New York `ZoneId` or call `clock.withZone(newYork)` where needed. If policy only compares global timestamps, use `Instant` and UTC. Never let the server's host zone decide a business date.

### Should Clock be shared or created per call?

Java's standard `Clock` is immutable and thread-safe; the same instance can be passed to many services. Creating `Clock.system(zone)` once at the composition root / DI container ensures all components receive the same policy. Do not instantiate `Clock.fixed` in production for regular request handling.

### Boundary tests must match business conditions

In the `ExpiryPolicy` example, `expiryDate.isBefore(today)` means the item remains valid on the expiration date itself and only expires starting the next day. If product rules dictate expiration at the start of `expiryDate`, the expression must differ. `Clock` only makes time controllable; it does not decide inclusive/exclusive business semantics.

## 6. Complete Java example 2 — testing expiration logic with an injected Clock

Create **`ClockInjectionDemo.java`**:

~~~java
import java.time.*;

public class ClockInjectionDemo {
    static final class ExpiryPolicy {
        private final Clock clock;
        ExpiryPolicy(Clock clock) { this.clock = clock; }
        boolean isExpired(LocalDate expiryDate) {
            return expiryDate.isBefore(LocalDate.now(clock));
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2025-01-31T23:30:00Z"), ZoneOffset.UTC);
        ExpiryPolicy policy = new ExpiryPolicy(clock);
        System.out.println("today=" + LocalDate.now(clock));
        System.out.println("yesterdayExpired="
                + policy.isExpired(LocalDate.of(2025, 1, 30)));
        System.out.println("todayExpired="
                + policy.isExpired(LocalDate.of(2025, 1, 31)));
        System.out.println("tomorrowExpired="
                + policy.isExpired(LocalDate.of(2025, 2, 1)));
    }
}
~~~

Run:

~~~text
javac --release 17 ClockInjectionDemo.java
java ClockInjectionDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
today=2025-01-31
yesterdayExpired=true
todayExpired=false
tomorrowExpired=false
~~~

**Explanation:**

- Test time is pinned at 23:30 UTC on January 31, 2025.
- January 30 is before `today`, so it has expired.
- January 31 equals `today`, so under the sample policy it is not yet expired.
- February 1 is in the future, so it is not expired.
- No sleeping, altering the machine clock, or changing system dates is needed to test all branches.

If policy requires hour/minute/second precision, compare `Instant` instead of `LocalDate`. For example, a token expiring at 10:00:00 UTC needs an explicit rule on whether an instant equal to the exact expiry instant is accepted.

## 7. Clock.offset and Clock.tick for controlled testing

### Clock.offset

`Clock.offset(clock, duration)` creates a clock displaying time shifted by `duration` from the base clock. Negative durations simulate the past; positive durations simulate the future.

~~~java
Clock tomorrow = Clock.offset(baseClock, Duration.ofDays(1));
Clock yesterday = Clock.offset(baseClock, Duration.ofDays(-1));
~~~

It does not modify the base clock. If the base clock is fixed, the offset clock stays fixed. If the base clock is a system clock, the offset clock still advances in real time, shifted by the duration.

### Clock.tick

`Clock.tick(baseClock, duration)` creates a clock returning instants truncated to the tick unit. For example, a 30-second tick drops sub-30-second fractions per `Clock` rules. Use it when the application intentionally observes coarser time resolution; do not use it to simulate a scheduler or precision timer.

The supplied duration must be positive. If the duration has a sub-millisecond component, the entire duration must divide evenly into one second; otherwise the factory throws `IllegalArgumentException`. A 1-nanosecond duration performs no truncation. Implementations may cache, so observed tick starts may lag the base clock. Thus `Clock.tick` is not an exact timing source or scheduler; do not rely on implementation caching/performance as a business contract.

### Differences among Clock.fixed, offset, and tick

| Factory | Behavior | Purpose |
|---|---|---|
| `fixed` | Always the same instant | Test a specific point in time |
| `offset` | Adds duration to base clock | Simulate past/future |
| `tick` | Truncates instant to time step | Observe at chosen resolution |
| `system`/`systemUTC` | Follows system clock | Production time source |

## 8. Complete Java example 3 — simulating future time and 30-second ticks

Create **`ClockOffsetTickDemo.java`**:

~~~java
import java.time.*;

public class ClockOffsetTickDemo {
    public static void main(String[] args) {
        Clock base = Clock.fixed(
                Instant.parse("2025-01-31T23:30:42Z"), ZoneOffset.UTC);
        Clock future = Clock.offset(base, Duration.ofMinutes(90));
        Clock ticked = Clock.tick(base, Duration.ofSeconds(30));
        System.out.println("base=" + base.instant());
        System.out.println("future=" + future.instant());
        System.out.println("tick30s=" + ticked.instant());
    }
}
~~~

Run:

~~~text
javac --release 17 ClockOffsetTickDemo.java
java ClockOffsetTickDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
base=2025-01-31T23:30:42Z
future=2025-02-01T01:00:42Z
tick30s=2025-01-31T23:30:30Z
~~~

**Explanation:**

- `Clock.offset` adds 90 minutes, crossing midnight into February 1.
- `Clock.tick` with a 30-second step truncates the seconds from 42 down to 30.
- `base` stays at `23:30:42`; derived clocks do not mutate the original clock.
- This example helps test new-day logic or data captured at 30-second resolution without waiting for a real clock.

## 9. Day boundaries must be computed with ZoneId

A local calendar day does not always equal 24 hours on the timeline. When a region observes DST changes, a day can be shorter or longer than 24 hours. The safe way to compute day boundaries is:

~~~java
LocalDate date = LocalDate.of(2024, 3, 10);
ZoneId zone = ZoneId.of("America/New_York");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Start of day is determined via **`atStartOfDay(zone)`**. Start of the next day is determined via **`date.plusDays(1).atStartOfDay(zone)`**. That day's range is represented by two `Instant`s on the timeline.

### Why not add 24 hours to start?

On a DST spring-forward day, the local clock jumps forward one hour; the day may have only 23 actual hours. On a fall-back day, the clock moves back one hour; the day may have 25 actual hours.

Adding `Duration.ofHours(24)` always adds 24 elapsed hours on the timeline. It is not synonymous with "start of the next calendar day in the same zone". Compute the next day with `LocalDate.plusDays(1)`, then convert that boundary separately to `Instant`.

### atStartOfDay does not always produce LocalTime 00:00

Under regional rules, some places transition offsets right at midnight or have even skipped an entire calendar date historically. `atStartOfDay(zone)` returns the earliest valid instant of that day under `ZoneId` rules; the local time may be adjusted if `00:00` does not exist.

Therefore, if business logic needs regional day boundaries, use this API instead of combining `LocalDate` with `LocalTime.MIDNIGHT` and guessing the offset.

## 10. Complete Java example 4 — 23-hour and 25-hour DST days

Create **`DailyBoundaryDemo.java`**:

~~~java
import java.time.*;

public class DailyBoundaryDemo {
    private static void printDay(LocalDate date, ZoneId zone) {
        ZonedDateTime start = date.atStartOfDay(zone);
        ZonedDateTime end = date.plusDays(1).atStartOfDay(zone);
        long hours = Duration.between(start.toInstant(), end.toInstant())
                .toHours();
        System.out.println(date + " start=" + start);
        System.out.println(date + " end=" + end);
        System.out.println(date + " elapsedHours=" + hours);
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        printDay(LocalDate.of(2024, 3, 10), zone);
        printDay(LocalDate.of(2024, 11, 3), zone);
    }
}
~~~

Run:

~~~text
javac --release 17 DailyBoundaryDemo.java
java DailyBoundaryDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
2024-03-10 start=2024-03-10T00:00-05:00[America/New_York]
2024-03-10 end=2024-03-11T00:00-04:00[America/New_York]
2024-03-10 elapsedHours=23
2024-11-03 start=2024-11-03T00:00-04:00[America/New_York]
2024-11-03 end=2024-11-04T00:00-05:00[America/New_York]
2024-11-03 elapsedHours=25
~~~

**Analysis:**

- On March 10, 2024 in New York, clocks shifted from `-05:00` to `-04:00`; the span between day starts is 23 hours.
- On November 3, 2024, clocks shifted from `-04:00` to `-05:00`; one local hour repeated, making the day 25 hours long.
- Both days begin at `00:00` local time, yet the start and end offsets differ.
- Hour count is computed via `Duration` between two `Instant`s, not calendar days multiplied by 24.
- Results depend on `ZoneRules` for `America/New_York` in the test runtime; when `tzdb` updates, future zone rules may change.

**Note:** Not every DST change is exactly one hour, nor is every transition day 23/25 hours. Some regions shift by 30 minutes, change offsets by political decree, or have historically skipped a date. This example illustrates common New York rules, not a universal law for every `ZoneId`.

## 11. Half-open intervals [start, end)

When querying data by day, use an interval **inclusive of start, exclusive of end**:

~~~text
start <= timestamp < end
~~~

In Java:

~~~java
boolean contains =
        !instant.isBefore(start) && instant.isBefore(end);
~~~

Benefits:

- Two consecutive days do not overlap at the boundary.
- No need to invent end-of-day timestamps like `23:59:59.999999999`.
- Independent of database or device timestamp precision.
- Easy to express in SQL: `timestamp >= :start AND timestamp < :end`.
- Applies consistently to minutes, hours, days, months, and reporting periods.

### Do not use 23:59:59 as end of day

Timestamps may have millisecond, microsecond, or nanosecond precision. A record at `23:59:59.500` can be missed if `end` uses the wrong precision. Using `[start, end)` eliminates guessing the last instant of the day.

### Use Instant for storage boundaries

If the database stores UTC/`Instant` timestamps, convert local start of day and start of next day to `Instant` and query `[start, end)`. Do not compare UTC timestamps with zoneless `LocalDateTime`.

### Test exact boundaries

A minimal test suite should cover:

- Instant equal to `start`: included.
- Instant immediately before `end`: included.
- Instant equal to `end`: excluded.
- Instant before `start`: excluded.
- DST transition days: duration between `start`/`end` is not assumed to be 24 hours.

## 12. Complete Java example 5 — testing the [start, end) interval

Create **`HalfOpenWindowDemo.java`**:

~~~java
import java.time.*;

public class HalfOpenWindowDemo {
    static boolean contains(Instant now, Instant start, Instant end) {
        return !now.isBefore(start) && now.isBefore(end);
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        LocalDate day = LocalDate.of(2024, 3, 10);
        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
        Instant justBeforeEnd = end.minusNanos(1);
        System.out.println("startIncluded=" + contains(start, start, end));
        System.out.println("lastInstantIncluded="
                + contains(justBeforeEnd, start, end));
        System.out.println("endExcluded=" + contains(end, start, end));
        System.out.println("durationHours="
                + Duration.between(start, end).toHours());
    }
}
~~~

Run:

~~~text
javac --release 17 HalfOpenWindowDemo.java
java HalfOpenWindowDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
startIncluded=true
lastInstantIncluded=true
endExcluded=false
durationHours=23
~~~

**Explanation:**

- `startIncluded=true` proves the instant equal to the start of the day belongs to the interval.
- `justBeforeEnd` is one nanosecond before `end` and still lies within the interval.
- `endExcluded=false` confirms the upper boundary is excluded.
- March 10, 2024 in New York has only 23 actual hours, yet `[start, end)` logic requires no special DST patch.
- In databases with coarser than nanosecond precision, do not subtract one nanosecond to construct an end; use exclusive `end` directly in the query condition.

## 13. What are DST gaps and overlaps?

Zone rules can cause a `LocalDateTime` to have **0, 1, or 2 valid offsets**:

1. **Normal:** one valid offset; the standard case.
2. **Gap:** zero valid offsets. Clocks spring forward, so certain local times do not exist.
3. **Overlap:** two valid offsets. Clocks fall back, so a span of local time occurs twice.

~~~text
Spring forward (gap):
01:59:59 -05:00
       |
       +---- skips 02:00 through 02:59
       |
03:00:00 -04:00

Fall back (overlap):
01:00 -04:00 ... 01:59 -04:00
       |
       +---- clock moves back
       |
01:00 -05:00 ... 01:59 -05:00
~~~

### Gap: non-existent local time

For example, in New York on March 10, 2024, clocks jumped from `01:59:59` to `03:00`. `LocalDateTime` `02:30` has no valid offset.

When calling `ZonedDateTime.of(localDateTime, zone)`, Java defaults to **pushing the local time forward by the gap length**. For a one-hour gap, `02:30` becomes `03:30`.

This is the API's default policy, not necessarily the right policy for every business domain. If a user schedules something for `02:30` on a day when it does not exist, the product might need to report an error and ask for another time rather than silently shifting the schedule.

### Overlap: local time occurring twice

On November 3, 2024 in New York, `01:30` occurred twice:

- First with offset `-04:00`.
- Second with offset `-05:00`.

Both display as `01:30` yet are **two distinct `Instant`s**, one hour apart. `ZonedDateTime.of` defaults to selecting the earlier offset during an overlap; you can call `withLaterOffsetAtOverlap()` to select the second occurrence or `withEarlierOffsetAtOverlap()` to select the first.

If business logic involves transit schedules, billing, audits, or legal timestamps, store the chosen offset or instant explicitly. Storing only `LocalDateTime` `01:30` loses the information distinguishing the two occurrences.

## 14. ZoneRules checks gaps/overlaps before creating ZonedDateTime

`ZoneId` provides `ZoneRules` to inspect valid offsets:

~~~java
ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();

List<ZoneOffset> offsets = rules.getValidOffsets(localDateTime);
ZoneOffsetTransition transition = rules.getTransition(localDateTime);
~~~

- List size 1: normal local time.
- List size 0: gap; `getTransition` returns the relevant transition.
- List size 2: overlap; the first element is the earlier offset and the second is the later offset per the API contract.
- Do not rely on `rules.getOffset(localDateTime)` alone to validate local input: during gaps/overlaps it returns the "best" offset per rule, not necessarily a unique valid offset.

If you want to **reject** non-existent times or ask the user to choose an occurrence during an overlap, check `getValidOffsets` first. If strict construction with a user-supplied offset is needed, `ZonedDateTime.ofStrict` verifies that the local date-time/offset/zone combination is valid and throws `DateTimeException` if invalid.

### Policy when accepting schedules from users

- Gap: reject and ask for a valid time; or adjust to the start of the gap / corresponding time per a documented policy.
- Overlap: ask the user to pick the first or second occurrence; or apply a consistent documented policy.
- Normal: only one offset exists; construct `ZonedDateTime` with that offset.
- When persisting: keep `Instant` to pinpoint the chosen point in time; keep `ZoneId` if civil schedules or regional display must be reconstructed.

Never silently alter a user's input time without notice, especially for meetings, bookings, or deadline-sensitive transactions.

## 15. Complete Java example 6 — detecting gaps and overlaps

Create **`DstGapOverlapDemo.java`**:

~~~java
import java.time.*;
import java.time.zone.*;
import java.util.List;

public class DstGapOverlapDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZoneRules rules = zone.getRules();

        LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
        List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
        ZoneOffsetTransition gapTransition = rules.getTransition(gap);
        System.out.println("gapValidOffsets=" + gapOffsets.size());
        System.out.println("gapDuration=" + gapTransition.getDuration());
        System.out.println("gapResolved=" + ZonedDateTime.of(gap, zone));

        LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
        List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlap);
        ZonedDateTime earlier = ZonedDateTime.of(overlap, zone);
        ZonedDateTime later = earlier.withLaterOffsetAtOverlap();
        System.out.println("overlapOffsets=" + overlapOffsets);
        System.out.println("overlapEarlier=" + earlier);
        System.out.println("overlapLater=" + later);
    }
}
~~~

Run:

~~~text
javac --release 17 DstGapOverlapDemo.java
java DstGapOverlapDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
gapValidOffsets=0
gapDuration=PT1H
gapResolved=2024-03-10T03:30-04:00[America/New_York]
overlapOffsets=[-04:00, -05:00]
overlapEarlier=2024-11-03T01:30-04:00[America/New_York]
overlapLater=2024-11-03T01:30-05:00[America/New_York]
~~~

**Reading the output:**

- A gap has 0 valid offsets and a 1-hour transition.
- `ZonedDateTime.of` automatically shifts `02:30` to `03:30` per the default policy.
- An overlap has two offsets: `-04:00` and `-05:00`.
- `earlier` and `later` share the same local date-time yet represent two distinct instants.
- The example relies on 2024 `America/New_York` rules in the tested runtime; do not hardcode an assumption that every zone shifts by one hour.

## 16. Period and Duration: a calendar day is not 24 hours

These two types represent different kinds of time amounts:

- **`Period`** is a calendar-based span: years, months, days. For instance, `Period.ofDays(1)` means the next calendar day.
- **`Duration`** is a timeline-based span: seconds and nanoseconds. `Duration.ofHours(24)` is always 86,400 seconds.

When operating on `ZonedDateTime`:

- `plusDays(1)` operates on the **local time-line**, preserving the corresponding local time on the next day when zone rules allow.
- `plus(Duration.ofHours(24))` adds exactly 24 elapsed hours on the **instant time-line**; across a DST change, the local hour can shift by an hour.

~~~java
ZonedDateTime nextCalendarDay = start.plusDays(1);
ZonedDateTime after24Hours = start.plus(Duration.ofHours(24));
~~~

Do not pick an API just because its name sounds similar; ask whether the business requires "same time tomorrow" or "exactly 24 hours later".

### Common examples

- Recurring reminder at `09:00` local time next day: use `LocalDate`/`LocalTime`/`ZoneId` or `ZonedDateTime.plusDays(1)`.
- Token expiring 24 hours after issuance: store the issuance `Instant` and add `Duration.ofHours(24)`.
- Monthly payroll, month-end deadlines: use `YearMonth`/`LocalDate` and calendar rules.
- 30-second HTTP timeout: use elapsed duration / monotonic clock, not calendar days.

## 17. Complete Java example 7 — how plusDays and adding 24 hours differ

Create **`CalendarVsElapsedDemo.java`**:

~~~java
import java.time.*;

public class CalendarVsElapsedDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZonedDateTime noon = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0, zone);
        ZonedDateTime nextCalendarDay = noon.plusDays(1);
        ZonedDateTime after24Hours = noon.plus(Duration.ofHours(24));
        System.out.println("start=" + noon);
        System.out.println("plusOneDay=" + nextCalendarDay);
        System.out.println("plus24Hours=" + after24Hours);
        System.out.println("dayElapsedHours="
                + Duration.between(noon.toInstant(),
                                   nextCalendarDay.toInstant()).toHours());
    }
}
~~~

Run:

~~~text
javac --release 17 CalendarVsElapsedDemo.java
java CalendarVsElapsedDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
start=2024-03-09T12:00-05:00[America/New_York]
plusOneDay=2024-03-10T12:00-04:00[America/New_York]
plus24Hours=2024-03-10T13:00-04:00[America/New_York]
dayElapsedHours=23
~~~

**Explanation:**

- `plusDays(1)` keeps the civil time `12:00` on the next day; the offset shifted from `-05:00` to `-04:00`.
- The actual elapsed span between the two instants is 23 hours.
- `Duration.ofHours(24)` always adds 24 elapsed hours, so the result displays as `13:00` the next day.
- For meetings or reminders in local time, `plusDays` is usually right; for exact 24-hour deadlines, `Duration` is more appropriate.

## 18. Month, year, and leap-day boundaries

Like days, month boundaries should be computed using **`YearMonth`** or `LocalDate`, not by adding a fixed number of hours:

~~~java
YearMonth month = YearMonth.of(2024, 2);
LocalDate start = month.atDay(1);
LocalDate end = month.plusMonths(1).atDay(1);

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant startInstant = start.atStartOfDay(zone).toInstant();
Instant endInstant = end.atStartOfDay(zone).toInstant();
~~~

The monthly report interval is `[startInstant, endInstant)`. You do not need to know whether a month has 28, 29, 30, or 31 days to write the query logic.

### Leap days and month-ends

- `LocalDate.of(2024, 2, 29)` is a valid date in a leap year.
- `LocalDate.of(2025, 2, 29)` is invalid and throws `DateTimeException`.
- `LocalDate.plusYears(1)` on `2024-02-29` adjusts to the valid last day of February 2025.
- Adding one month to the 31st requires understanding end-of-month adjustment rules; if the business needs "the last day of the month", use `YearMonth.atEndOfMonth()` instead of manually adding 30 days.
- When representing a monthly period, store `YearMonth` or the period start date rather than deriving it from `Duration.ofDays(30)`.

### Month-boundary pattern

~~~java
YearMonth current = YearMonth.from(LocalDate.now(clock));
Instant from = current.atDay(1).atStartOfDay(zone).toInstant();
Instant until = current.plusMonths(1)
        .atDay(1).atStartOfDay(zone).toInstant();
~~~

With an injected clock and an explicit business zone, tests can pin January 31 or February 29 to verify month/year rollovers without waiting for real dates.

## 19. Testing date-times around midnight

Midnight boundaries easily produce off-by-one-day bugs when clocks and zones are inconsistent. For example, the same `Instant` can fall on January 31 in one zone and February 1 in another.

A good test should check:

1. An `Instant` just before local midnight.
2. An `Instant` at the exact start of the new day.
3. An `Instant` just after the boundary.
4. Dates computed in the business `ZoneId`, not the test machine's zone.
5. Inclusive/exclusive expiration date rules.
6. Month/year rollovers if the boundary falls on month-end or leap day.

For example, create `Clock.fixed` with an `Instant` just before midnight in a specific zone; then check `LocalDate.now(clock)` on both sides. Never use `sleep` to wait for a real clock to cross midnight.

### Do not use the host's default time as the business zone

`Clock.systemDefaultZone()` and `ZoneId.systemDefault()` depend on JVM/OS settings. If a service runs in a UTC container while users belong to `Asia/Ho_Chi_Minh`, relying on the default zone can shift report dates or expiration dates. Pass the zone explicitly from configuration, tenant settings, or business rules.

## 20. Clock vs. System.nanoTime: wall time vs. elapsed measurement

`Clock` returns points on the civil timeline. The system clock can be adjusted by NTP, administrators, or the OS; it is not a guaranteed monotonic clock for measuring intervals.

When measuring elapsed time, timeouts, or benchmarks, use **`System.nanoTime()`**:

~~~java
long start = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - start;
~~~

- `nanoTime` does not represent calendar date/time; its origin is arbitrary and only meaningful when subtracting two readings within the same JVM.
- Do not persist `nanoTime` as a business timestamp or send it to another machine.
- Use `Clock`/`Instant` for recording event timestamps, storage, or display.
- Use `nanoTime` for measuring durations, timeouts, and latencies within a single process.

**Do not use `Instant.now().plusSeconds(30)` as a precision timeout timer** when the goal is measuring elapsed duration in an environment where wall clocks can be adjusted. Use dedicated timeout APIs or deadlines based on `nanoTime`.

## 21. Time-zone data can change

A region `ZoneId` like `America/New_York` is not a fixed offset. It looks up rules from the time-zone database (`tzdb`) bundled with the runtime. Future rules may change due to legislative decisions in various countries; the JDK updates `tzdb` across releases.

Consequences:

- The same `ZoneId` and future date can yield a different offset after upgrading the JDK/`tzdb`.
- Historical tests tend to be more stable than tests projecting many years ahead, though pinning the runtime is still advisable when asserting exact output snapshots.
- For recurring civil schedules, typically store `LocalDate`/`LocalTime`/`ZoneId` so new regional rules apply when the scheduled date arrives.
- For events that already occurred, store `Instant` as the authoritative point in time.
- If the business needs to preserve the offset decision accepted when a schedule was created, you can also store `ZoneOffset` or `ZonedDateTime`/`Instant` alongside audit data.

### Region ID vs. fixed offset

If the business requires always staying on fixed `UTC+07:00`, `ZoneOffset.ofHours(7)` can be right. If the business requires civil time at a location whose laws may change, use a region `ZoneId`. Do not swap a region ID for a fixed offset just to make tests easier if doing so changes business meaning.

## 22. Formatting and parsing times in tests

`DateTimeFormatter` can be explicitly configured for deterministic output:

~~~java
DateTimeFormatter formatter =
        DateTimeFormatter.ISO_ZONED_DATE_TIME;
String text = zonedDateTime.format(formatter);
ZonedDateTime parsed = ZonedDateTime.parse(text, formatter);
~~~

Standard ISO formatters are usually appropriate for machine data and tests. If using custom patterns, choose explicit patterns and specify a locale when localized month/day names appear.

- Use `ISO_INSTANT` for `Instant`.
- Use `ISO_LOCAL_DATE` for `LocalDate`.
- Use `ISO_OFFSET_DATE_TIME` or `ISO_ZONED_DATE_TIME` when offsets/zones are needed.
- Do not parse a local date-time string and guess the time zone from the running host.
- If an input string lacks an offset/zone, the contract must specify the business zone before converting to `Instant`.
- When formatting for end users, pass `Locale` and `ZoneId` explicitly.

A string like `2025-01-31T09:00` carries no time-zone information; never treat it as equivalent to `2025-01-31T09:00Z`.

## 23. Common date-time testing mistakes

### 23.1. Calling LocalDate.now() or Instant.now() deep in a service

Tests cannot control the point in time. Pass `Clock` into the service and use `now(clock)` to fix time.

### 23.2. Fixing the clock while forgetting the zone

The same `Instant` can belong to different dates in different zones. Tests must choose the business `ZoneId`; do not rely inadvertently on the host's default zone.

### 23.3. Adding 24 hours to get the start of the next day

A local day can be 23 or 25 hours long. Use `date.plusDays(1).atStartOfDay(zone)` and convert to `Instant`.

### 23.4. Treating LocalDateTime as an absolute timestamp

`LocalDateTime` has no offset/zone and thus does not identify a unique `Instant`. You must supply a `ZoneId` and handle gaps/overlaps.

### 23.5. Assuming every day has exactly 24 hours

DST and regional rule changes can make days shorter or longer; some transitions are not even a whole hour. Measure `Duration` between two `Instant`s when elapsed time is needed.

### 23.6. Using ZoneOffset when zone rules are needed

A fixed offset does not change with DST. Use a region `ZoneId` when civil time is needed.

### 23.7. Using abbreviations like EST/CST

Abbreviations are ambiguous across regions. Use explicit IDs like `America/New_York` or `Asia/Ho_Chi_Minh`.

### 23.8. Ignoring gaps when scheduling

A `LocalDateTime` in a gap has no valid offset. `ZonedDateTime.of` shifts it forward by the gap duration; the business may need to reject it and prompt the user.

### 23.9. Ignoring overlaps

A local time can occur twice. Storing only `LocalDateTime` loses the ability to distinguish them; choose an offset or store `Instant`.

### 23.10. Calling rules.getOffset(localDateTime) to validate

In gaps/overlaps, that method returns the best-guess offset per rules rather than the list of valid offsets. Use `getValidOffsets` and `getTransition` to classify properly.

### 23.11. Using Duration when the business needs calendar days

`Duration.ofDays(1)` is 24 hours; `Period.ofDays(1)` or `plusDays(1)` represents one calendar day. Choose based on business meaning.

### 23.12. Using Period when timeouts are needed

`Period` is a calendar unit. Timeouts/elapsed durations should use `Duration` or `System.nanoTime`.

### 23.13. Constructing end of day as 23:59:59.999

Database/runtime precision may differ. Use `[start, end)` with the start of the next day as exclusive end.

### 23.14. Using Clock.tick as a scheduler

`Clock.tick` only limits observed time resolution; it does not schedule tasks, guarantee timely callbacks, and may cache values.

### 23.15. Assuming Clock.fixed advances after waiting

A fixed clock always returns the same instant. Use an offset clock or controllable test clock when simulating time progression.

### 23.16. Changing the system clock by altering host time in tests

This affects the environment and can break other tests. Use `Clock.fixed`/`offset` instead of modifying system time.

### 23.17. Using Instant.now() to measure exact durations

Wall clocks can be adjusted. Use `System.nanoTime()` for elapsed durations/timeouts within the same JVM.

### 23.18. Asserting current time down to the nanosecond

System clocks have platform-dependent precision/accuracy. Do not assert hardcoded instants against `Clock.system`; inject a fixed clock for deterministic tests.

### 23.19. Forgetting to restore default zone/clock state

Never mutate the JVM-wide default timezone per test or per request. Pass `ZoneId` explicitly; if a test truly must change global settings, save and restore in `finally` and do not run in parallel.

### 23.20. Assuming tzdb never changes

Local laws can change and JDKs update zone data. Pin the JDK for snapshot tests; review changes when upgrading runtimes.

### 23.21. Storing local time without storing the zone

A recurring `09:00` schedule every Monday needs `LocalTime` + `ZoneId` + recurrence rules; a single `Instant` cannot describe future schedules. Conversely, an already-completed transaction needs `Instant` as its exact point in time.

### 23.22. Using inconsistent clock zones within the same policy

If `LocalDate.now(clock)` resolves the date in UTC while report boundaries use New York, results can be off by a day. Every policy must clearly define its zone and use it consistently.

## 24. Design and testing checklist

- Does business logic accept `Clock` via constructor or method?
- Do tests use `Clock.fixed` with concrete instants?
- Is the business `ZoneId` passed explicitly?
- Are `Instant`, `LocalDateTime`, and `ZonedDateTime` kept distinct?
- Is `atStartOfDay(zone)` used for local day boundaries?
- Is query `end` exclusive?
- Are `start`, `end`-minus-unit, and `end` explicitly tested?
- Are DST spring-forward and fall-back transition days tested?
- If accepting user-entered times, is there a clear gap/overlap policy?
- Are `getValidOffsets`/`getTransition` used when validating local times?
- Are `plusDays` and `Duration.ofHours(24)` distinguished?
- Are month-ends, leap years, and next-day rollovers tested?
- Is the host's default timezone avoided in business logic?
- Is `System.nanoTime` used for elapsed time/timeouts instead of `Clock`?
- Is `Thread.sleep` avoided when waiting for time boundaries?
- Is awareness accounted for that `tzdb` can change across JDKs?
- Is `Instant` stored for past events and `ZoneId` for civil schedules where appropriate?
- If the database has coarser-than-nanosecond precision, do queries use exclusive `end` rather than subtracting one nanosecond?

## 25. Self-check exercises

**Question 1.** Does `Clock.fixed(instant, zone)` advance time if the test runs longer?

*Answer:* No. It always returns the same `Instant`; `zone` only dictates how that instant converts to local date-time.

**Question 2.** Do two `Clock.withZone` instances sharing the same `Instant` return different `Instant`s?

*Answer:* No. They preserve the same point in time and differ only in display zone.

**Question 3.** Why is `LocalDate.now(clock)` better than `LocalDate.now()` in testable logic?

*Answer:* Callers can inject a fixed clock and deterministic zone without depending on real time or the default zone.

**Question 4.** How many actual hours long was March 10, 2024 in New York?

*Answer:* 23 hours, because clocks jumped from `-05:00` to `-04:00`.

**Question 5.** How many actual hours long was November 3, 2024 in New York?

*Answer:* 25 hours, because clocks fell back from `-04:00` to `-05:00`.

**Question 6.** What is the safe way to get the end of a day in a given zone?

*Answer:* `date.plusDays(1).atStartOfDay(zone).toInstant()`, used as an exclusive end.

**Question 7.** Why use `[start, end)` instead of ending at `23:59:59.999`?

*Answer:* Independent of timestamp precision and avoids overlapping two adjacent days.

**Question 8.** How many valid offsets does a DST gap have?

*Answer:* Zero valid offsets; the local time does not exist.

**Question 9.** How many valid offsets does a typical DST overlap have?

*Answer:* Two offsets; the same local time maps to two `Instant`s.

**Question 10.** How does `ZonedDateTime.of` handle a gap by default?

*Answer:* Moves the local date-time forward by the gap duration.

**Question 11.** How does `ZonedDateTime.of` handle an overlap by default?

*Answer:* Chooses the earlier offset when no preferred offset is given; the later one can be chosen via `withLaterOffsetAtOverlap()`.

**Question 12.** Are `Duration.ofDays(1)` and `Period.ofDays(1)` identical?

*Answer:* No. `Duration` is exactly 24 hours; `Period` is one calendar day.

**Question 13.** When should `System.nanoTime()` be used?

*Answer:* Measuring elapsed time, timeouts, and latency within the same JVM; never as a calendar timestamp.

**Question 14.** Is `Clock.tick` a scheduler?

*Answer:* No. It truncates instants to a tick duration; it does not schedule tasks.

**Question 15.** Why use a region `ZoneId` instead of a fixed offset for local schedules?

*Answer:* `ZoneId` holds zone rules that change over time; `ZoneOffset` is only a fixed offset.

**Question 16.** When should `Instant` be stored versus `ZoneId`?

*Answer:* `Instant` pins when an event happened; `ZoneId` preserves regional rules for civil schedules or local display.

**Question 17.** Why might a DST snapshot test change after a JDK upgrade?

*Answer:* The runtime updates the time-zone database with new regional rules; future offsets and conversion outputs may change.

## 26. Actively maintained official documentation

- Oracle Java SE 25 — **Clock**: fixed, offset, tick, system clock, and dependency injection: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html
- Oracle Java SE 25 — **Instant**: point in time on the timeline: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html
- Oracle Java SE 25 — **LocalDate**: calendar date and `atStartOfDay(ZoneId)`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Oracle Java SE 25 — **ZonedDateTime**: gap/overlap rules, adding days, and offsets: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- Oracle Java SE 25 — **ZoneRules**: `getValidOffsets`, transitions, and offset validation: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html
- Oracle Java SE 25 — **ZoneId**: region IDs and time-zone rules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html
- Oracle Java SE 25 — **Duration**: timeline-based duration: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html
- Oracle Java SE 25 — **Period**: calendar-based duration: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html
- Oracle Java SE 25 — **DateTimeFormatter**: formatting and parsing date-times: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html
- Oracle Java SE 25 — **Time Zone Database**: time-zone data in the JDK: https://www.oracle.com/latam/java/technologies/tzdata-versions.html

**Conclusion:** Pass `Clock` into business logic to make time testable; use `Clock.fixed` for deterministic tests, `Clock.offset` to simulate time, and `Clock.tick` when coarser resolution is needed. Compute day boundaries with `LocalDate` + `ZoneId` + `atStartOfDay`, and use `[start, end)` intervals on `Instant`. Civil days are not always 24 hours; gaps and overlaps need explicit policies. Distinguish `Period` from `Duration` and use `System.nanoTime` for elapsed time. This provides a solid foundation for testing schedules, deadlines, and reports consistently across environments.
