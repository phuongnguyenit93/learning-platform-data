# Comparing Date-Time Values and Ordering Limits (Java 8)

Date and time values are among the easiest data types to compare incorrectly in applications. "Is date A before date B?", "Is 09:00 earlier than 10:00?", "Does a 22:00–06:00 shift include 05:00?", "Did an event in Hanoi occur before an event in Tokyo?" are all ordering questions, yet they **do not use the same notion of time**. A comparison can be right on a local clock while being wrong as an event order on the real timeline.

In Java 8, `java.time.LocalDate`, `LocalTime`, and `LocalDateTime` hold calendar/clock values **without a `ZoneId` or UTC offset**. They provide `isBefore`, `isAfter`, equality checks, and `compareTo` to determine **local order**. When sorting real events that occurred across multiple time zones, you need region or offset information to convert to `Instant`; for daily recurring windows, you must understand midnight wrap-around; when scheduling in DST regions, hours may be skipped or repeated.

This lesson covers the Java 8 APIs **still used on modern JDKs**, interval boundary rules, sorting and tie-breakers, semantic limits, and four standalone Java programs with expected stdout.

## 1. Choosing the Right Comparison Domain

| Value | Data semantics | What can it compare? | What it does not know by itself |
| --- | --- | --- | --- |
| `LocalDate` | Year, month, day in ISO calendar | Nov 06 is before Nov 07 | Time of day, timezone, specific instant |
| `LocalTime` | Hour, minute, second, nano within one day's clock | 09:30 comes before 10:00 in clock order | Date, overnight shifts, timezone |
| `LocalDateTime` | Calendar date + wall-clock time | Nov 06 09:30 comes before Nov 06 10:00 | Offset, ZoneId, a resolved Instant |
| `Instant` | Point on the timeline | Event A actually occurred before/after event B | Local wall clock or original location |
| `ZonedDateTime` | Date-time resolved with a region | Can derive an Instant and display in that region | Business policy for ambiguous DST times before resolution |

**Key observation:** `LocalDate`, `LocalTime`, and `LocalDateTime` all have a natural ordering, yet that ordering is **local value ordering**. It cannot prove "which event happened first" if values come from multiple time zones.

### Examples of Right and Wrong Domains

If a branch stores only delivery dates, `LocalDate.isBefore` is exact. If a global log list records `LocalDateTime` from each service's local machine clock and sorts them, the ordering can be wrong even though `compareTo` works as specified.

If a store is open from 22:00 until 06:00 the next day, `LocalTime.of(22,0).isBefore(LocalTime.of(6,0))` returns false because 22:00 is greater than 06:00 within **one clock cycle**. That does not mean the shift has negative duration: to determine real duration, dates must be included in the model.

## 2. isBefore, isAfter, isEqual, and equals

### Comparing Before/After

```java
// Illustrative snippet inside a method with import java.time.*.
LocalDate from = LocalDate.of(2026, 11, 6);
LocalDate to = LocalDate.of(2026, 11, 7);

boolean before = from.isBefore(to); // true
boolean after = from.isAfter(to);   // false
```

- `isBefore(other)` is true when the value precedes the other in the type's ordering.
- `isAfter(other)` is true when it follows.
- When two values are **equal**, both `isBefore` and `isAfter` return false.
- To include `start`, use `!value.isBefore(start)`; to exclude `end`, use `value.isBefore(end)`.

`LocalDate.isEqual` checks for the same date on the calendar timeline (epoch day), which is also helpful when working with chronology interfaces. For two ordinary ISO `LocalDate`s, both `a.isEqual(b)` and `a.equals(b)` are true when the dates match. `equals` checks object value equality, not whether two variables point to the same object reference.

**Do not use `==` to compare two separately created LocalDateTimes.** That operator checks reference identity; `java.time` objects are value-based, so use `equals` or semantic field comparisons.

### compareTo

`compareTo` returns **negative, zero, or positive**:

```java
// Illustrative snippet:
int ordering = from.compareTo(to);

if (ordering < 0) {
    // from precedes to
} else if (ordering == 0) {
    // equal in ordering
} else {
    // from follows to
}
```

**Do not write `compareTo(to) == -1` to check "less than"**: the `Comparable` interface only guarantees the sign, not an exact magnitude of 1. In some cases it may return -1, but that is no reason to write code depending on that specific constant.

For readable conditions like expiration checks, `isBefore/isAfter` usually read better. For sorting, `Comparator` and `compareTo` are the natural choices.

## 3. LocalDate Ordering Across Months, Years, and Leap Years

`LocalDate` handles ISO-8601 calendar dates, including month and year transitions:

```text
2026-11-05 < 2026-11-06 < 2026-11-07
2026-12-31 < 2027-01-01
2028-02-28 < 2028-02-29 < 2028-03-01
```

There is no need to extract year/month/day and write nested comparison branches. The API handles ISO calendar ordering directly.

A date like Feb 31 is invalid; calling `LocalDate.of(2026,2,31)` throws `DateTimeException` rather than creating a meaningless orderable value.

`LocalDate` fits **date-based** deadlines: "late only if submitted after the due date". Avoid inventing a default time for date-only data and needlessly converting to UTC, as that can shift the displayed date in another region.

## 4. LocalTime Ordering and the 24-Hour Limit

`LocalTime` spans `00:00` through `23:59:59.999999999`. Comparisons work as follows:

```java
// Illustration:
LocalTime opening = LocalTime.of(9, 30);
LocalTime closing = LocalTime.of(18, 0);
boolean early = opening.isBefore(closing); // true
```

`LocalTime` carries no date. Therefore:

- 00:15 precedes 23:45 in clock order **within the same day**, yet may be **after** 23:45 if 00:15 is on the following day.
- 22:00–06:00 is a **recurring cross-midnight window**, not an ascending linear interval within one day.
- Two activities with `LocalTime.of(9,0)` in two different cities are not necessarily at the same Instant.
- A `"24:00"` mark is usually modeled as **00:00 of the next day** when a date is attached; `LocalTime` itself has no `24:00` value.
- When time is just a daily repeating clock, ordering alone does not account for holidays, DST, special opening hours, or multi-day shifts.

Because `LocalTime` supports nanosecond precision, `09:30:00.000000001` comes **after** `09:30:00.000000000`. If downstream storage only preserves milliseconds, the order of two closely spaced values may be lost upon rounding.

## 5. LocalDateTime Compares Date First, Time Second

`LocalDateTime` combines calendar date and wall-clock time:

```text
2026-11-05T23:59 < 2026-11-06T00:00
2026-11-06T09:30 < 2026-11-06T09:35
2026-11-06T09:35 < 2026-11-06T10:00
```

Ordering compares date first, then time of day including nanoseconds. If two records belong to the **same well-defined local region**, sorting by `LocalDateTime` reflects calendar display order. If records come from multiple regions, that order does **not** establish true event order.

`LocalDateTime` does not implicitly attach any default region when `compareTo` or `isBefore` is called. To determine whether two events occurred at the same moment, resolve them using the appropriate `ZoneId`/offset before comparing.

## 6. Complete Java Example 1 — Local Comparison and Sorting

File **`LocalDateTimeCompareDemo.java`**:

```java
import java.time.*;
import java.util.*;

public class LocalDateTimeCompareDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 6);
        LocalDate nextDay = day.plusDays(1);
        LocalTime opening = LocalTime.of(9, 30);
        LocalTime closing = LocalTime.of(10, 0);
        LocalTime precise = opening.plusNanos(1);
        LocalDateTime first = LocalDateTime.of(day, opening);
        LocalDateTime later = LocalDateTime.of(day, closing);

        check(day.isBefore(nextDay), "date before");
        check(day.compareTo(nextDay) < 0, "date compareTo");
        check(day.isEqual(LocalDate.parse("2026-11-06")),
              "same calendar date");
        check(opening.isBefore(closing), "time before");
        check(precise.isAfter(opening), "nano precision");
        check(first.isBefore(later), "local datetime before");

        List<LocalDateTime> appointments = new ArrayList<>(
            Arrays.asList(later, first.plusMinutes(5), first));
        Collections.sort(appointments);

        List<LocalDateTime> expected = Arrays.asList(
            first, first.plusMinutes(5), later);
        check(expected.equals(appointments), "sorted ISO times");

        System.out.println("dateBefore=" + day.isBefore(nextDay));
        System.out.println("sameDate=" + day.isEqual(
            LocalDate.parse("2026-11-06")));
        System.out.println("timeBefore=" + opening.isBefore(closing));
        System.out.println("nanosAfter=" + precise.isAfter(opening));
        System.out.println("localDateTimeBefore=" + first.isBefore(later));
        System.out.println("sorted=" + appointments);
        System.out.println("originalDate=" + day);
        System.out.println("PASS");
    }
}
```

Run command on Java 8 or later:

```bash
javac -encoding UTF-8 LocalDateTimeCompareDemo.java
java LocalDateTimeCompareDemo
```

On a modern JDK when verifying only Java 8 APIs are used:

```bash
javac --release 8 -encoding UTF-8 LocalDateTimeCompareDemo.java
java LocalDateTimeCompareDemo
```

Verified stdout:

```text
dateBefore=true
sameDate=true
timeBefore=true
nanosAfter=true
localDateTimeBefore=true
sorted=[2026-11-06T09:30, 2026-11-06T09:35, 2026-11-06T10:00]
originalDate=2026-11-06
PASS
```

Explanation:

1. `isBefore` and the negative sign of `compareTo` agree on the earlier date.
2. `isEqual` is true for two `LocalDate`s on the same calendar date.
3. Nanoseconds decide ordering when hour/minute/second are equal.
4. `Collections.sort` applies `LocalDateTime`'s natural ordering.
5. `day.plusDays(1)` returns a new object. `day` stays unchanged because `java.time` date-time types are immutable.
6. The program uses assertions so it fails if actual results violate the contract, rather than merely printing to screen.

## 7. Interval Design: Start-Inclusive, End-Exclusive

An application filtering appointments from 09:00 to 10:00 must answer: **is exactly 10:00 included?**

A very useful convention is the **half-open interval `[start, end)`**:

- Includes `start`.
- Includes every value **after start and before end**.
- Excludes `end`.

Formula:

```java
// start, end, value are LocalDateTime in the same semantic domain.
boolean inside = !value.isBefore(start) && value.isBefore(end);
```

Comparison table of conventions:

| Notation | start | end | Check expression |
| --- | --- | --- | --- |
| `[start,end)` | Inclusive | Exclusive | `!v.isBefore(start) && v.isBefore(end)` |
| `(start,end]` | Exclusive | Inclusive | `v.isAfter(start) && !v.isAfter(end)` |
| `[start,end]` | Inclusive | Inclusive | `!v.isBefore(start) && !v.isAfter(end)` |
| `(start,end)` | Exclusive | Exclusive | `v.isAfter(start) && v.isBefore(end)` |

Why are half-open intervals convenient for schedules or logs?

```text
Slot A: [09:00, 10:00)
Slot B: [10:00, 11:00)

09:59:59.999999999 belongs to A.
10:00:00 belongs to B, not A.
```

Adjacent slots never overlap at boundaries. This style also simplifies timestamp query intervals without guessing how many fractional-second digits the database stores.

### start == end and start > end

This is a **business policy** question:

- For a linear interval requiring positive length: reject when `!start.isBefore(end)`.
- For an interval where empty is allowed: `start == end` can represent the empty set.
- For a recurring `LocalTime` window crossing midnight: `start > end` can be **valid**, yet requires a different formula.

Do not silently swap the two endpoints to "fix" `start > end` if requirements forbid it, as that can mask invalid input.

## 8. Date Ranges Inclusive of the End Date

"From Nov 06 through the end of Nov 08" is a **`LocalDate` range inclusive of both dates**:

```java
// Illustrative code; date is a LocalDate.
LocalDate from = LocalDate.of(2026, 11, 6);
LocalDate toInclusive = LocalDate.of(2026, 11, 8);

boolean included =
    !date.isBefore(from) && !date.isAfter(toInclusive);
```

If you need to convert this to an `Instant` range to query real events, use the business `ZoneId` and **start of the next day** as the exclusive end:

```java
// Illustrative code in a context with ZoneId zone.
Instant start = from.atStartOfDay(zone).toInstant();
Instant endExclusive =
    toInclusive.plusDays(1).atStartOfDay(zone).toInstant();

// Query by [start, endExclusive).
```

Creating `23:59:59.999` to mean "end of day" is discouraged. Events with micro- or nanoseconds after that mark could be missed. Half-open intervals do not depend on a specific precision level.

**Domain limit:** `LocalDate.MAX.plusDays(1)` is invalid. When an interval's upper bound can be the maximum value Java allows, use direct inclusive comparisons or model an unbounded upper end as required rather than unconditionally adding 1 day.

**Time-zone limit:** `atStartOfDay(zone)` determines the valid start of day in a `ZoneId`. Never assume every day in every region is 24 hours long; DST can make a day shorter or longer.

## 9. LocalTime Intervals Crossing Midnight

A daily recurring shift from 22:00 to 06:00 cannot be tested with the linear formula `!t.isBefore(22:00) && t.isBefore(06:00)`.

To handle a **daily cycle**:

- If `open < close`: accept `t >= open && t < close`.
- If `open > close`: accept `t >= open || t < close`.
- If `open == close`: define explicitly. In this article's example, choose an **empty window**, not implicitly open 24 hours.

```text
Daily recurring window 22:00–06:00:

22:00 ........... 23:59 | 00:00 .......... 05:59 | 06:00
       in window                 in window        outside
```

Note: this checks **time within a clock cycle**. It does not compute real hours worked across DST, distinguish days of the week, or handle holiday calendars. When a shift has a specific start date, combine `LocalDate`/`LocalTime` and `ZoneId` to resolve the real instants.

## 10. Complete Java Example 2 — Boundary Checks and Overnight Shifts

File **`LocalRangeBoundaryDemo.java`**:

```java
import java.time.*;

public class LocalRangeBoundaryDemo {
    static boolean inHalfOpen(LocalDateTime value,
                              LocalDateTime fromInclusive,
                              LocalDateTime toExclusive) {
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid interval");
        }
        return !value.isBefore(fromInclusive)
            && value.isBefore(toExclusive);
    }

    static boolean inDailyWindow(LocalTime value,
                                 LocalTime opening,
                                 LocalTime closing) {
        if (opening.equals(closing)) return false; // explicit: empty
        if (opening.isBefore(closing)) {
            return !value.isBefore(opening)
                && value.isBefore(closing);
        }
        return !value.isBefore(opening)
            || value.isBefore(closing); // crosses midnight
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDateTime from = LocalDateTime.of(2026, 11, 6, 9, 0);
        LocalDateTime to = LocalDateTime.of(2026, 11, 6, 10, 0);

        boolean atStart = inHalfOpen(from, from, to);
        boolean beforeEnd =
            inHalfOpen(to.minusNanos(1), from, to);
        boolean atEnd = inHalfOpen(to, from, to);
        boolean beforeStart =
            inHalfOpen(from.minusNanos(1), from, to);

        LocalTime open = LocalTime.of(22, 0);
        LocalTime close = LocalTime.of(6, 0);
        boolean at2300 =
            inDailyWindow(LocalTime.of(23, 0), open, close);
        boolean at0500 =
            inDailyWindow(LocalTime.of(5, 0), open, close);
        boolean at1200 =
            inDailyWindow(LocalTime.NOON, open, close);
        boolean at0600 =
            inDailyWindow(close, open, close);
        boolean equalBoundsAreEmpty =
            !inDailyWindow(open, open, open);

        check(atStart && beforeEnd && !atEnd && !beforeStart,
              "half-open boundaries");
        check(at2300 && at0500 && !at1200 && !at0600
              && equalBoundsAreEmpty, "overnight window");

        System.out.println("atStart=" + atStart);
        System.out.println("beforeEnd=" + beforeEnd);
        System.out.println("atEnd=" + atEnd);
        System.out.println("beforeStart=" + beforeStart);
        System.out.println("overnight23=" + at2300);
        System.out.println("overnight05=" + at0500);
        System.out.println("overnight12=" + at1200);
        System.out.println("overnight06=" + at0600);
        System.out.println("equalBoundsAreEmpty=" + equalBoundsAreEmpty);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocalRangeBoundaryDemo.java
java LocalRangeBoundaryDemo
```

Verified stdout:

```text
atStart=true
beforeEnd=true
atEnd=false
beforeStart=false
overnight23=true
overnight05=true
overnight12=false
overnight06=false
equalBoundsAreEmpty=true
PASS
```

Explanation:

- 09:00 is inside the interval; the instant right before 10:00 is inside; exactly 10:00 is outside.
- The 22:00–06:00 window includes 23:00 and 05:00, and excludes 12:00 and exactly 06:00.
- `opening == closing` is defined as an empty window, not 24 hours.
- `minusNanos(1)` is used here solely to test boundary precision, not as a general pattern for creating end timestamps in every system.
- Assertions verify the policy documented in code; if business logic interprets bounds differently, update both logic and expected values.

## 11. LocalDateTime Ordering Can Be OPPOSITE to Real Event Order

This is the **most important limitation** when using local types in multi-region systems.

On the same date 2026-11-06:

```text
Hanoi: LocalDateTime 09:00, ZoneId Asia/Ho_Chi_Minh
       => Instant 02:00Z

Tokyo: LocalDateTime 10:00, ZoneId Asia/Tokyo
       => Instant 01:00Z
```

Local comparison gives:

```text
09:00 < 10:00
=> Hanoi clock time precedes Tokyo clock time if looking only at wall clocks.
```

Instant comparison gives:

```text
02:00Z > 01:00Z
=> The Hanoi event actually occurred AFTER the Tokyo event.
```

Therefore **you cannot sort real events from multiple timezones using a standalone LocalDateTime**. You need verified `ZoneId` or offset information from the source and then compare `Instant`s:

```java
// Illustrative code inside a method with import java.time.*.
Instant hanoi = hanoiWall.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")).toInstant();

Instant tokyo = tokyoWall.atZone(
    ZoneId.of("Asia/Tokyo")).toInstant();

boolean actualOrder = hanoi.isAfter(tokyo);
```

If you only have `LocalDateTime` with no original timezone or offset, **there is not enough data to determine absolute order**. Do not silently apply `ZoneId.systemDefault()`: the server or CI machine's timezone is not necessarily the event's timezone.

## 12. DST: A Local Time Can Fail to Exist or Exist Twice

Daylight Saving Time (DST) creates two tricky cases:

- **Gap:** clocks jump forward, so some local times **do not exist**.
- **Overlap:** clocks fall back, so some local times **occur twice** with different offsets.

In Berlin's schedule per the tzdb used for the 2026 example:

```text
2026-03-29 02:30 in Europe/Berlin:
    No valid offset (gap).

2026-10-25 02:30 in Europe/Berlin:
    Two valid offsets: +02:00 and +01:00 (overlap).
```

`LocalDateTime.of(2026,10,25,2,30)` is still **one local value**, yet it can correspond to **two Instants**. Thus two events with the same `LocalDateTime` may actually happen at two different times. Conversely, a `LocalDateTime` inside a gap may **correspond to no Instant** in that region.

Java 8 provides:

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
List<ZoneOffset> valid =
    zone.getRules().getValidOffsets(localDateTime);
```

| Offset count | Meaning | Policy choice needed |
| --- | --- | --- |
| 0 | Local time does not exist | Reject, ask user to pick again, or shift intentionally |
| 1 | Local time is uniquely valid | Can convert directly to Instant |
| 2 | Local time occurs twice | Choose earlier/later offset or prompt user |

`LocalDateTime.atZone(zone)` has default rules for gaps and overlaps, yet a scheduling or financial system should **define an explicit policy** rather than assuming every local time corresponds to exactly one event.

## 13. Complete Java Example 3 — Local Order vs. Instant

File **`LocalOrderingVsInstantDemo.java`**:

```java
import java.time.*;
import java.util.*;

public class LocalOrderingVsInstantDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDateTime hanoiWall =
            LocalDateTime.of(2026, 11, 6, 9, 0);
        LocalDateTime tokyoWall =
            LocalDateTime.of(2026, 11, 6, 10, 0);
        Instant hanoiInstant = hanoiWall.atZone(
            ZoneId.of("Asia/Ho_Chi_Minh")).toInstant();
        Instant tokyoInstant = tokyoWall.atZone(
            ZoneId.of("Asia/Tokyo")).toInstant();

        boolean wallOrder = hanoiWall.isBefore(tokyoWall);
        boolean instantOrder = hanoiInstant.isAfter(tokyoInstant);
        check(wallOrder && instantOrder,
              "local order can disagree with timeline order");

        ZoneId berlin = ZoneId.of("Europe/Berlin");
        LocalDateTime gap =
            LocalDateTime.of(2026, 3, 29, 2, 30);
        LocalDateTime overlap =
            LocalDateTime.of(2026, 10, 25, 2, 30);
        int gapOffsets = berlin.getRules().getValidOffsets(gap).size();
        int overlapOffsets =
            berlin.getRules().getValidOffsets(overlap).size();
        check(gapOffsets == 0 && overlapOffsets == 2,
              "DST gap and overlap");

        System.out.println("wallOrder=" + wallOrder);
        System.out.println("hanoiInstant=" + hanoiInstant);
        System.out.println("tokyoInstant=" + tokyoInstant);
        System.out.println("instantReverseOrder=" + instantOrder);
        System.out.println("berlinGapOffsets=" + gapOffsets);
        System.out.println("berlinOverlapOffsets=" + overlapOffsets);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocalOrderingVsInstantDemo.java
java LocalOrderingVsInstantDemo
```

Verified stdout (under the region rules of the JDK used to run):

```text
wallOrder=true
hanoiInstant=2026-11-06T02:00:00Z
tokyoInstant=2026-11-06T01:00:00Z
instantReverseOrder=true
berlinGapOffsets=0
berlinOverlapOffsets=2
PASS
```

Conclusions:

1. `LocalDateTime` 09:00 precedes 10:00, yet `Instant` 02:00Z comes **after** 01:00Z.
2. Gaps and overlaps explain why one local value does not always identify a single point in time in DST regions.
3. To compare events that already occurred, store and compare `Instant` or resolve each event's offset/`ZoneId`.
4. To preserve wall-clock time for future appointments, store `LocalDateTime + ZoneId` plus an offset-selection / gap-adjustment policy.
5. Time-zone laws and tzdb can change. Tests depending on future region rules should state their assumptions about runtime timezone data.

## 14. Sorting Lists with Equal Timestamps

Two bookings can share the same `LocalDateTime`, e.g., both starting at 09:00. If display order must be stable, provide a **tie-breaker** on another field:

```java
// Illustrative snippet; Booking has the two corresponding getters.
Comparator<Booking> byStartAndId =
    Comparator.comparing(Booking::getLocalStart)
              .thenComparing(Booking::getId);
```

Order will be by start time and then by ID. With the example data:

```text
B → 09:00
C → 09:30
A → 09:00
```

Ordered by time, then ID, the result is A, B, C.

**Do not rely on insertion/fetch order from sources with no ordering guarantee**, such as a database query without `ORDER BY`. Even when a sorting algorithm is stable, it only preserves input order for equal keys; if input order is non-deterministic, displayed results can still fluctuate.

### Comparators with Nulls?

If a date-time field is genuinely optional, you can define:

```java
// Illustrative code; getter may return null.
Comparator<Booking> nullableLocalTime =
    Comparator.comparing(
        Booking::getLocalStart,
        Comparator.nullsLast(Comparator.naturalOrder()));
```

However, this is only a **display rule**: unknown times go at the end of the list. It does not mean an event with an unknown time happened after all timestamped events. If business rules require a timestamp, validate instead of arbitrarily sorting nulls.

### Comparators Must Be Consistent

A `Comparator` must obey ordering invariants, especially transitivity. Do not use a comparator that calls `now()` on every invocation or depends on mutable state changing during a sort. Do not subtract integer timestamps/IDs and return the difference directly because of overflow risks; use type-specific comparison APIs.

## 15. Complete Java Example 4 — Sorting with a Tie-Breaker

File **`LocalBusinessSortDemo.java`**:

```java
import java.time.*;
import java.util.*;
import java.util.stream.*;

public class LocalBusinessSortDemo {
    static final class Booking {
        private final String id;
        private final LocalDateTime localStart;

        Booking(String id, LocalDateTime localStart) {
            this.id = id;
            this.localStart = localStart;
        }
        String getId() { return id; }
        LocalDateTime getLocalStart() { return localStart; }
        public String toString() {
            return id + "@" + localStart;
        }
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 6);
        LocalDateTime nine =
            LocalDateTime.of(day, LocalTime.of(9, 0));
        LocalDateTime nineThirty =
            LocalDateTime.of(day, LocalTime.of(9, 30));

        List<Booking> bookings = Arrays.asList(
            new Booking("B", nine),
            new Booking("C", nineThirty),
            new Booking("A", nine)
        );

        List<Booking> ordered = bookings.stream()
            .sorted(Comparator.comparing(Booking::getLocalStart)
                    .thenComparing(Booking::getId))
            .collect(Collectors.toList());

        String ids = ordered.stream().map(Booking::getId)
            .collect(Collectors.joining(","));
        check("A,B,C".equals(ids), "stable business tie-break");

        boolean sameValueDifferentInstances =
            LocalDateTime.of(2026, 11, 6, 9, 0)
            .equals(LocalDateTime.of(2026, 11, 6, 9, 0));
        check(sameValueDifferentInstances, "value equality");

        System.out.println("ordered=" + ordered);
        System.out.println("ids=" + ids);
        System.out.println("valueEquals=" + sameValueDifferentInstances);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocalBusinessSortDemo.java
java LocalBusinessSortDemo
```

Verified stdout:

```text
ordered=[A@2026-11-06T09:00, B@2026-11-06T09:00, C@2026-11-06T09:30]
ids=A,B,C
valueEquals=true
PASS
```

**Analysis:**

- A and B share local start 09:00; `thenComparing(Booking::getId)` puts A before B.
- C at 09:30 comes last.
- Two separately constructed `LocalDateTime`s are equal via `equals` because it compares **values**, not references.
- `Stream.sorted` does not turn local timestamps into `Instant`s; if bookings come from multiple regions, sorting by local time still reflects wall-clock order only.
- `collect(toList())` creates a new `List`; the original list in the example is not sorted in place.

## 16. Comparing ZonedDateTime and OffsetDateTime: Ask the Right Question

`OffsetDateTime` holds date-time + offset, so it identifies an `Instant`. `ZonedDateTime` holds a `ZoneId` and an offset resolved under region rules.

When you want to know whether two events occurred at the **same instant**, compare `Instant`:

```java
// Illustration; zonedA/zonedB are ZonedDateTime.
boolean sameInstant =
    zonedA.toInstant().equals(zonedB.toInstant());

boolean realBefore =
    zonedA.toInstant().isBefore(zonedB.toInstant());
```

Two `ZonedDateTime`s in different regions can represent the exact same `Instant` yet have different local times and `ZoneId`s. Therefore do not use `ZonedDateTime.equals` to answer "did they happen at the same time?" when only the real instant matters.

A fixed offset cannot substitute for a `ZoneId` with DST. A future appointment in Berlin meant to keep local wall-clock time should store `LocalDateTime + ZoneId` plus a resolution policy, rather than only storing today's offset.

**Rule of thumb:** compare local types when the meaning is wall-clock/calendar order; compare `Instant` when the meaning is global event order; compare zone attributes when business rules genuinely require matching regions.

## 17. Precision, Databases, and Sort Stability

`LocalDateTime` and `LocalTime` support nanosecond precision. However, a database or API might retain only milliseconds or microseconds.

Example:

```text
Java A: 2026-11-06T09:00:00.000000001
Java B: 2026-11-06T09:00:00.000000002
```

In Java, A precedes B. If stored at millisecond precision, both can become identical timestamps when read back. Consequences:

1. A timestamp comparator may return 0 for two previously distinct records.
2. Using a bare timestamp as a pagination cursor can skip records with equal values.
3. Boundary event filtering in queries can misfire when precision or rounding rules diverge.
4. Formatting/parsing APIs that drop nanos fail to reproduce the original value on round-trip.

**Right approach:** confirm storage/API precision, test round-trips, and include a tie-breaker key when a total record order is needed, such as `(createdAt, id)`.

### Cursor-Based Pagination

For ascending order by timestamp and ID, the next-page condition typically follows this idea:

```text
ORDER BY created_at ASC, id ASC

WHERE created_at > :lastTimestamp
   OR (created_at = :lastTimestamp AND id > :lastId)
```

This is a SQL pattern to adapt to your actual database and indexes. If `created_at` is a `LocalDateTime` from multiple regions, you must still clarify **timestamp semantics** first; a tie-breaker cannot fix a missing `ZoneId`.

## 18. Formatted Strings Are Not Reliable Sort Keys

Two strings formatted as `dd/MM/yyyy`:

```text
06/11/2026
31/10/2026
```

Sorted lexicographically, `"06/11"` comes **before** `"31/10"`, even though Nov 06 is actually **after** Oct 31.

Never sort UI-formatted strings to decide business ordering. Parse them with an appropriate `DateTimeFormatter` into `LocalDate` or `LocalDateTime` first, then compare. For global instants, parse full timezone/offset info to obtain `Instant`.

Even though ISO-8601 strings match chronological order in certain setups, that holds only when structure, precision, zone/offset, and normalization are **strictly uniform**. Using proper date/time types is always safer than relying on string-format coincidence.

## 19. Type Bounds and Out-of-Range Arithmetic

`LocalDate.MIN` and `LocalDate.MAX` represent the type's domain limits. `LocalDate.MAX.plusDays(1)` or `LocalDate.MIN.minusDays(1)` can throw exceptions.

For date-based inclusive-end ranges:

- If `end` has a next day, you can convert to exclusive-end via `end.plusDays(1)`.
- If `end` can be the maximum bound, use inclusive comparisons or model "unbounded upper end" explicitly rather than adding 1 day unconditionally.
- Do not use `LocalTime.MAX` (`23:59:59.999999999`) as an end-of-day bound everywhere, because DB precision and `ZoneId` can differ.
- Never assume a calendar day is always 86,400 seconds; DST can make a local day shorter or longer.

**There is no natural "infinite timestamp" solved simply by picking `LocalDateTime.MAX`.** If a business rule allows an unbounded limit, model the absence of a bound explicitly.

## 20. Business Rules Are Not Built Into isBefore

Calling `a.isBefore(b)` only answers whether value `a` precedes `b` **in that type's order**. It does not automatically know:

- Whether two appointments belong to the same branch or the same `ZoneId`.
- Whether that day is a holiday or has special opening hours.
- Whether a shift crosses midnight or experiences DST.
- Whether two events share the same `LocalDateTime` yet have different offsets.
- Whether a "due by end of day" deadline is inclusive or end-exclusive at start of the next day.
- Whether a task requires 24 real hours or 1 calendar day.
- Whether sorting needs a tie-breaker for pagination.
- Whether a timestamp loses nanoseconds when persisted to the database.
- Whether a null field means "unknown" or "not applicable".
- Whether a parsed `LocalDateTime` is valid in a specific `ZoneId` on a DST day.

Therefore ordering is a **building block of rules**, not a substitute for the business model.

## 21. Testing with a State Matrix

| Test | Expectation |
| --- | --- |
| Two equal `LocalDate`s | `isBefore=false`, `isAfter=false`, `equals=true` |
| Two consecutive days across month/year start | Correct calendar order |
| Leap year with Feb 29 | Valid date and accurate ordering |
| Same hour/minute, different nanos | Nanos determine ordering |
| `LocalTime` 23:00 and 01:00 | Clock order differs from overnight shift meaning |
| Two `LocalDateTime`s on different dates | Date decides before time |
| `[start,end)` at `start` | Included |
| `[start,end)` just before `end` | Included |
| `[start,end)` at `end` | Excluded |
| `start == end` | Per empty-interval or error policy |
| `start > end` with `LocalDateTime` | Rejected if linear interval must increase |
| Daily 22:00–06:00 | 23:00 and 05:00 included; 06:00 excluded |
| Two local date-times in two `ZoneId`s | Can reverse `Instant` order |
| DST gap | Zero valid offsets |
| DST overlap | Two valid offsets |
| Sorting two bookings at the same time | Clear ID tie-breaker |
| Null value | Explicit null policy or validation |
| Save and reload with lower precision | Check rounding/truncation |
| Boundary date `LocalDate.MAX` | Do not add out of range |
| Comparing `dd/MM/yyyy` strings | Parse before sorting |
| Comparing events that already happened | Clear `Instant`/UTC semantics |

Tests should include **happy paths, boundary cases, and counterexamples**. Comparing only two ordinary mid-month dates will not catch timezone, DST, or end-inclusive interval bugs.

## 22. Common Mistakes and Fixes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Using `==` with `java.time` | Compares object references | Use `equals`/`isEqual`/`compareTo` |
| Checking `compareTo == -1` | Contract does not guarantee value -1 | Check `< 0` |
| Using `value.isAfter(start)` for start-inclusive range | Excludes `start` | `!value.isBefore(start)` |
| Using `!value.isAfter(end)` for end-exclusive range | Includes `end` | `value.isBefore(end)` |
| Representing "end of day" as `23:59:59.999` | Misses finer precision | Start of next day, half-open interval |
| Adding 1 day to `LocalDate.MAX` | Out of range | Check bounds or use inclusive checks |
| Comparing `LocalTime` shift 22:00–06:00 as linear | Ignores cycle | Cross-midnight formula or date+time |
| Using `LocalDateTime` to sort events across zones | Can invert timeline order | Resolve `ZoneId` then compare `Instant` |
| Using `systemDefault` for client timezone | Wrongly imposes server context | `ZoneId` from domain |
| Ignoring DST overlap | One local time has two `Instant`s | Pick offset or policy |
| Ignoring DST gap | Local time does not exist | Check `ZoneRules` |
| Sorting `dd/MM/yyyy` strings | Wrong lexicographical order | Parse into `LocalDate` |
| Sorting by potentially duplicate timestamp | Unstable pagination | Tie-breaker like ID |
| Comparator depending on mutable state | Violates consistent ordering | Pure, transitive comparator |
| Using `LocalDateTime.MIN` as a null sentinel | Creates a fake timestamp | `Optional`/validation/null policy |
| Assuming a day is always 24 hours | DST can differ | Proper `Duration`/`Period` semantics |
| Ignoring DB precision | Comparisons differ after round-trip | Define precision + test |
| Thinking `ZonedDateTime.equals` compares only `Instant` | `ZoneId` and value structure matter | Compare `toInstant` when checking same moment |

## 23. Practical Exercises and Answers

**Exercise 1 — date-based deadline.** Deadline is 2026-11-06. If a submission is considered late only **after the due date**, is submitting on 2026-11-06 late?

Answer: no. Use `submittedDate.isAfter(deadline)`; equal dates return false. Do not invent a time of day if business rules specify date-only.

**Exercise 2 — two adjacent slots.** Slot A is `[09:00,10:00)`, slot B is `[10:00,11:00)`. Which slot contains exactly 10:00?

Answer: B only. In half-open intervals, `start` is included and `end` is excluded.

**Exercise 3 — overnight window.** A store is open 22:00–06:00 daily; determine whether 05:30, 12:00, 23:15, and 06:00 are inside the window.

Answer: 05:30 and 23:15 are inside; 12:00 and 06:00 are not, using end-exclusive and overnight shift policy.

**Exercise 4 — ordering across two regions.** Hanoi 09:00 same day, Tokyo 10:00 same day. Which event is earlier on the timeline?

Answer: Tokyo: 10:00 UTC+09 = 01:00Z, Hanoi 09:00 UTC+07 = 02:00Z. Do not compare standalone `LocalDateTime`s to answer.

**Exercise 5 — bookings at the same time.** Two bookings A and B at 09:00, C at 09:30. Sort by local start then ID.

Answer: use `Comparator.comparing(Booking::getLocalStart).thenComparing(Booking::getId)`. If data spans regions and true chronological order is needed, replace the local key with resolved `Instant`.

**Exercise 6 — overlap hour.** A customer books 02:30 in Berlin on the autumn clock-change day. Does `LocalDateTime` uniquely identify an `Instant`?

Answer: no. Two offsets exist; you must apply a selection policy or ask the customer.

**Exercise 7 — query upper bound.** You want all events on Nov 06 at a branch. Should you filter up to `23:59:59.999`?

Answer: do not depend on precision; construct `[startOfDay(11/06), startOfDay(11/07))` in the branch's `ZoneId`, converting to `Instant` if events are stored as `Instant`.

**Exercise 8 — `LocalDate.MAX` value.** An API accepts an inclusive `end` that may equal `LocalDate.MAX`. Can you always call `end.plusDays(1)`?

Answer: no. Check bounds, keep inclusive comparison, or represent an unbounded upper limit explicitly.

## 24. Self-Check Questions

**1. What does `isBefore` return for two equal `LocalDate`s?**  
False. `isAfter` is also false; use `equals`/`isEqual` to test date equality.

**2. Why should `compareTo` only have its sign checked?**  
Because `Comparable` guarantees negative/0/positive, not an exact `-1` return value.

**3. Does `LocalTime` know that 05:00 is the next day?**  
No. You need an overnight shift rule or an attached `LocalDate`.

**4. Why does `[start,end)` work well for two adjacent slots?**  
The `end` boundary of the earlier slot is excluded while the `start` boundary of the next slot is included, avoiding double-counting.

**5. Can `LocalDateTime` of two events in two time zones establish true event order?**  
Insufficient data. You need the right `ZoneId`/offset and then compare `Instant`s.

**6. Can one `LocalDateTime` correspond to two `Instant`s?**  
Yes, during a DST overlap. Conversely, in a gap it can correspond to zero `Instant`s.

**7. Why should sorting include a tie-breaker?**  
When multiple records share the same timestamp, a stable/total order is needed for display and pagination.

**8. Should dates be sorted as `dd/MM/yyyy` strings?**  
No. Parse to `LocalDate` first, because lexicographical order can disagree with calendar order.

**9. Is using `LocalDateTime.MAX` to mean "no date" good practice?**  
Not by default. It risks fake ordering and out-of-range addition bugs; model an absent bound explicitly.

**10. When you need to know which event occurred first, which type fits better than `LocalDateTime`?**  
`Instant` after resolving proper region/offset information.

## Official Documentation

- [Java SE 8 — LocalDate](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDate.html): `isBefore`/`isAfter`/`isEqual`, `compareTo`, domain bounds.
- [Java SE 8 — LocalTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalTime.html): wall-clock ordering, nano precision.
- [Java SE 8 — LocalDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDateTime.html): local date-time ordering, no zone.
- [Java SE 8 — Comparator](https://docs.oracle.com/javase/8/docs/api/java/util/Comparator.html): `comparing`, `thenComparing`, `nullsFirst`, and `nullsLast`.
- [Java SE 8 — Instant](https://docs.oracle.com/javase/8/docs/api/java/time/Instant.html): global timeline ordering.
- [Java SE 8 — ZoneId](https://docs.oracle.com/javase/8/docs/api/java/time/ZoneId.html) and [ZoneRules](https://docs.oracle.com/javase/8/docs/api/java/time/zone/ZoneRules.html): gaps, overlaps, and valid offsets.
- [Java SE 8 — ZonedDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/ZonedDateTime.html): zoned date-times and rules for converting to `Instant`.
- [Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): parsing/formatting, avoiding display strings for type comparisons.

**Remember:** `LocalDate`, `LocalTime`, and `LocalDateTime` have natural ordering **within the local date/time domain**, yet carry no built-in time zone or absolute instant. Choose explicit interval bounds, handle midnight wrap-around, include tie-breakers for equal timestamps, check DST and precision, and convert to `Instant` whenever the real question is "which event occurred earlier on the timeline".
