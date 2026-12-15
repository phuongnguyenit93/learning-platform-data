# Distinguishing Date, Local Time, Instant, and Time Zone in Java

## 1. Lesson Objectives

In Java's **date-time model**, the same string `"2024-06-01 09:00"` can represent a meeting scheduled by a Hanoi clock, a meeting scheduled by a Paris clock, or a value whose absolute point in time is not yet determined. Those are three distinct meanings, and you cannot arbitrarily use a single data type for all of them.

This lesson focuses on classes in `java.time`:

- **LocalDate**: calendar date, without time or time zone.
- **LocalTime**: wall-clock time, without date or time zone.
- **LocalDateTime**: local date and time, without zone/offset.
- **Instant**: an absolute point on the timeline.
- **ZoneId**: region name and set of time zone rules.
- **ZoneOffset**: fixed offset from UTC.
- **ZonedDateTime**: local date-time paired with a `ZoneId` and valid offset.
- **OffsetDateTime**: local date-time paired with an offset, without storing a geographic region name.

You will learn how to convert properly, recognize DST gaps/overlaps, compare calendar time with elapsed time, use `Clock` for testing, and design time handling for appointments, logs, APIs, and databases.

**Version note:** The core concepts were added in Java 8 and **remain applicable** in current JDKs. All standalone examples compile with Java 17+, using maintained APIs rather than legacy approaches.

## 2. Same Digits Do Not Mean the Same Point in Time

"09:00 on June 1, 2024" gives only **wall-clock date and time**, without stating where the clock is located. To turn it into a point on the timeline, you need an appropriate `ZoneId` or offset:

~~~text
LocalDate 2024-06-01            -> calendar date only
LocalTime 09:00                 -> wall-clock time only
LocalDateTime 2024-06-01T09:00  -> date + time, no time zone yet

    + ZoneId Asia/Ho_Chi_Minh   -> Instant 2024-06-01T02:00:00Z
    + ZoneOffset UTC            -> Instant 2024-06-01T09:00:00Z
~~~

If two events genuinely occur at **the same Instant**, people in different regions will read different times on their clocks. If two people schedule "09:00 local time" in two regions, they have **not necessarily** scheduled the same Instant.

| Business requirement | Type of information needed |
|---|---|
| User's birth date | LocalDate |
| Daily store opening time | LocalTime + ZoneId/calendar policy |
| Meeting date-time before zone is finalized | LocalDateTime |
| When a log event was recorded | Instant |
| One-time appointment in Paris | LocalDateTime + ZoneId, then resolve an Instant |
| Displaying an event in Vietnam time | Instant.atZone(ZoneId) |
| Timestamp arriving from an API with +07:00 | OffsetDateTime or Instant |
| Weekly schedule in Paris | Calendar time/day + ZoneId + DST rules |

### Do Not Use the "Current" Offset for Other Dates

A geographic `ZoneId` may use different offsets depending on season, historical era, and legal regulations. Therefore, when processing a specific date, apply the **time zone rules of that exact date**, rather than taking today's offset and attaching it to every record.

## 3. LocalDate — Calendar Date, Not a Timestamp

`LocalDate` holds year, month, and day in the ISO-8601 calendar, such as `2024-02-29`. It holds no time, offset, or `ZoneId`.

~~~java
// Snippet; requires import java.time.LocalDate.
LocalDate birthday = LocalDate.of(2000, 2, 29);
LocalDate invoiceDate = LocalDate.parse("2024-11-06");
~~~

Suitable for birth dates, calendar expiration dates, holidays, program start dates, and "all-day" concepts. Do not convert a birth date to `00:00 UTC` if the business domain **has no concept of birth time**: doing so can display the previous or next day in another region.

When you need "today in Vietnam":

~~~java
// Snippet; reads the real current time so output varies.
LocalDate today = LocalDate.now(
        ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

The no-argument `LocalDate.now()` uses the system's default time zone, which can differ between a laptop and a server. Use a specific `ZoneId` or `Clock` for business rules.

If you need the start of a day in a region:

~~~java
// Snippet: date is LocalDate; zone is ZoneId.
Instant start = date.atStartOfDay(zone).toInstant();
~~~

The `atStartOfDay(zone)` contract selects **the earliest valid instant on that date** according to region rules. Not every region historically has `00:00` as the start of day.

## 4. LocalTime — Wall-Clock Time Without a Date

`LocalTime` represents time of day up to nanosecond precision:

~~~java
// Snippet:
LocalTime opening = LocalTime.of(9, 30);
LocalTime closing = LocalTime.parse("18:00");
~~~

Use for opening hours, shift start times, or local wall-clock alarms. It cannot become an `Instant` on its own because it lacks a **date** and a **zone/offset**. "09:00 today" differs from "09:00 tomorrow"; and 09:00 in Paris differs from 09:00 in Hanoi.

When a system has a recurring daily schedule at 09:00, do not store a single `Instant` and repeatedly add 24 hours if the rule requires **09:00 by the local clock**. When a region observes DST, the actual interval between two 09:00 occurrences may differ from 24 hours.

## 5. LocalDateTime — Local Date and Time Are Still Not Enough

`LocalDateTime` combines `LocalDate` and `LocalTime`:

~~~java
// Snippet:
LocalDateTime local =
        LocalDateTime.of(2024, 6, 1, 9, 0);
~~~

The value `2024-06-01T09:00` does not state whether it is UTC, Vietnam, Paris, or Tokyo time. It does not yet define a unique `Instant`.

You can attach a zone and convert:

~~~java
// Snippet:
Instant vietnam = local
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
Instant utc = local
        .atZone(ZoneOffset.UTC)
        .toInstant();
~~~

`vietnam` is `2024-06-01T02:00:00Z`, while `utc` is `2024-06-01T09:00:00Z`. The two events are seven hours apart despite having the same `LocalDateTime`.

**Do not confuse `LocalDateTime` with a "UTC timestamp missing the Z".** If an API accepts `LocalDateTime` while parties assume different time zones, data can become corrupted immediately during parsing or database storage.

### When Is LocalDateTime Still Useful?

- A user is selecting a local date and time **before** choosing a time zone.
- A schedule is defined by the "wall clock", while `ZoneId` is stored in a separate field.
- Purely local data not intended for global comparison.
- Recurring schedules that must keep a fixed local time even when the UTC offset changes.

Whenever converting to a timestamp, region information and a DST handling policy are needed in case the local point is invalid or ambiguous.

## 6. Instant — A Point on the Timeline

`Instant` represents a point in time independent of geographic region. It is referenced to the epoch `1970-01-01T00:00:00Z` and has nanosecond precision under the Java Time-Scale model.

~~~java
// Snippet:
Instant event = Instant.parse("2024-06-01T02:00:00Z");
Instant epoch = Instant.EPOCH;
~~~

The `Z` denotes zero offset in ISO-8601 strings. `Instant` contains no `ZoneId` or "time in Paris"; it is simply a point in time that can be **displayed** using various local clocks.

`Instant` is suitable for:

- Logs, `createdAt`/`updatedAt` of events.
- Absolute deadlines, such as a token expiring exactly 30 minutes after issuance.
- Comparing which event occurred earlier/later across regions.
- Processing timestamps in distributed systems.
- Points passed across APIs when timeline consistency is required.

### Be Careful with Epoch Seconds and Milliseconds

- `Instant.ofEpochSecond` takes **seconds**.
- `Instant.ofEpochMilli` takes **milliseconds**.
- `Instant.toEpochMilli` can lose sub-millisecond precision.
- Do not guess the unit of an integer from string length; state it explicitly in the contract.

`Instant` only solves "when"; it **does not replace** `LocalDate`/`LocalTime`/`ZoneId` for recurring local wall-clock schedules.

## 7. Runnable Example 1 — Local Values and Two Instants

Create the file **LocalTemporalTypesDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class LocalTemporalTypesDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 29);
        LocalTime time = LocalTime.of(9, 30);
        LocalDateTime local = LocalDateTime.of(2024, 6, 1, 9, 0);

        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant accordingToVietnam = local.atZone(vietnam).toInstant();
        Instant accordingToUtc = local.atZone(ZoneOffset.UTC).toInstant();

        System.out.println("date=" + date);
        System.out.println("time=" + time);
        System.out.println("local=" + local);
        System.out.println("vietnamInstant=" + accordingToVietnam);
        System.out.println("utcInstant=" + accordingToUtc);
        System.out.println("sameInstant="
                + accordingToVietnam.equals(accordingToUtc));
    }
}
~~~

Run:

~~~text
javac --release 17 LocalTemporalTypesDemo.java
java LocalTemporalTypesDemo
~~~

Stdout:

~~~text
date=2024-02-29
time=09:30
local=2024-06-01T09:00
vietnamInstant=2024-06-01T02:00:00Z
utcInstant=2024-06-01T09:00:00Z
sameInstant=false
~~~

2024 is a leap year so `LocalDate` Feb 29 is valid. The same `LocalDateTime` 09:00 interpreted under two different zones produces two different `Instant`s. In real applications, the **source of the zone** must be explicitly specified.

## 8. How Do ZoneId and ZoneOffset Differ?

### ZoneId — Region Name and Set of Time Zone Rules

`ZoneId.of("Europe/Paris")`, `ZoneId.of("Asia/Ho_Chi_Minh")`, or `ZoneId.of("America/New_York")` describes a region with offset-change rules across historical periods and, where applicable, seasons.

`ZoneId` provides `ZoneRules` to look up the offset for a **specific date/Instant**. Rules depend on the tzdb time zone data maintained by the JDK, which may be updated when a country's laws change.

### ZoneOffset — Fixed Offset

`ZoneOffset.of("+07:00")`, `ZoneOffset.of("+01:00")`, and `ZoneOffset.UTC` describe an hour offset from UTC, **without** carrying a region's full schedule of clock changes.

| Region/context | Example offset |
|---|---|
| UTC | Z / +00:00 |
| Vietnam in modern usage | +07:00 |
| Paris winter 2024 | +01:00 |
| Paris summer 2024 | +02:00 |

If you store only offset `+01:00` for a meeting in Paris, by summer you could be off by an hour. To maintain a "09:00 Paris" schedule, store the region `ZoneId`.

**Do not rely on ambiguous abbreviations** such as CST/IST because they can apply to multiple places or conventions. Use Area/Location region names or an offset defined by a clear contract.

### ZoneId.systemDefault

`ZoneId.systemDefault()` queries the JVM's default time zone at invocation time. It may differ across dev machines, containers, CI, and production. If data belongs to a specific user, store, or market, use the **business zone** instead of silently picking up the server's zone.

## 9. ZonedDateTime — Local Date-Time with Region Rules

`ZonedDateTime` combines `LocalDateTime`, `ZoneId`, and an offset determined by the zone rules. As a result, it maps to a specific `Instant`.

~~~java
// Snippet:
Instant event = Instant.parse("2024-06-01T00:00:00Z");
ZonedDateTime inVietnam =
        event.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime inParis =
        event.atZone(ZoneId.of("Europe/Paris"));
~~~

The same `Instant` can be displayed as:

~~~text
2024-06-01T07:00+07:00[Asia/Ho_Chi_Minh]
2024-06-01T02:00+02:00[Europe/Paris]
~~~

There is no contradiction: these are **two clocks showing the same point in time**.

### withZoneSameInstant and withZoneSameLocal

Two methods look similar but have different semantics:

- `withZoneSameInstant(newZone)` **keeps the Instant**, adjusting the local fields for display in the other region.
- `withZoneSameLocal(newZone)` attempts to **keep the local date and time**, then applies the new region's rules. The `Instant` may change; during a DST gap the local time may even be adjusted.

When displaying logs, confirmed appointments, or events to someone in another region, most cases require preserving **same instant**. Keep same local only when you genuinely want "the same digits on the clock in the new region".

## 10. OffsetDateTime — Date-Time and Offset, Without Knowing the Geographic Region

`OffsetDateTime` consists of `LocalDateTime` + `ZoneOffset`. For example:

~~~java
// Snippet:
OffsetDateTime received =
        OffsetDateTime.parse("2024-06-01T09:30+07:00");
Instant actual = received.toInstant();
~~~

`actual` is `2024-06-01T02:30:00Z`. An API timestamp with an offset is sufficient to determine the `Instant`, but `+07:00` **does not prove** the source data originated in `Asia/Ho_Chi_Minh`.

| Type | Local date/time | ZoneOffset | Region ZoneId | Can determine Instant? |
|---|---|---|---|---|
| LocalDate | Date only | No | No | Not yet |
| LocalTime | Time only | No | No | Not yet |
| LocalDateTime | Yes | No | No | Not yet |
| Instant | Does not store local fields | Not needed | Not needed | Itself |
| OffsetDateTime | Yes | Yes | No region name | Yes |
| ZonedDateTime | Yes | Yes | Yes | Yes |

Use `OffsetDateTime` when an API needs to preserve the offset sent with it. Use `ZonedDateTime` when schedule computation depends on **regional rules**. Use `Instant` when what matters is a point on the timeline.

## 11. Runnable Example 2 — Changing Zones and What Is Preserved?

Create the file **SameInstantDifferentZonesDemo.java**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class SameInstantDifferentZonesDemo {
    public static void main(String[] args) {
        Instant event = Instant.parse("2024-06-01T00:00:00Z");

        ZonedDateTime vietnam =
                event.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
        ZonedDateTime paris =
                event.atZone(ZoneId.of("Europe/Paris"));

        ZonedDateTime converted = vietnam.withZoneSameInstant(
                ZoneId.of("Europe/Paris"));
        ZonedDateTime sameClock = vietnam.withZoneSameLocal(
                ZoneId.of("Europe/Paris"));

        System.out.println("event=" + event);
        System.out.println("vietnam=" + vietnam);
        System.out.println("paris=" + paris);
        System.out.println("converted=" + converted);
        System.out.println("sameInstant="
                + vietnam.toInstant().equals(paris.toInstant()));
        System.out.println("sameClock=" + sameClock);
        System.out.println("sameClockInstant=" + sameClock.toInstant());
    }
}
~~~

Run:

~~~text
javac --release 17 SameInstantDifferentZonesDemo.java
java SameInstantDifferentZonesDemo
~~~

Stdout:

~~~text
event=2024-06-01T00:00:00Z
vietnam=2024-06-01T07:00+07:00[Asia/Ho_Chi_Minh]
paris=2024-06-01T02:00+02:00[Europe/Paris]
converted=2024-06-01T02:00+02:00[Europe/Paris]
sameInstant=true
sameClock=2024-06-01T07:00+02:00[Europe/Paris]
sameClockInstant=2024-06-01T05:00:00Z
~~~

`withZoneSameInstant` converts 07:00 Vietnam to 02:00 Paris **still at 00:00Z**. `withZoneSameLocal` preserves 07:00 on the Paris clock, turning it into `05:00Z`. This is a fairly common time zone conversion bug.

## 12. DST: Some Local Times Do Not Exist or Occur Twice

DST (*Daylight Saving Time*) is a policy of changing offsets seasonally in some regions. Not every place uses it, and rules can change from year to year.

### Gap: The Clock Jumps Forward

In `Europe/Paris`, on 31/03/2024:

~~~text
01:59:59 +01:00
  -> 03:00:00 +02:00

LocalDateTime 2024-03-31T02:30 does not exist in Paris.
~~~

`LocalDateTime.of(2024,3,31,2,30)` is **valid on its own** because the date and clock fields are valid. However, when combined with `ZoneId` `Europe/Paris`, there is **no valid offset** for 02:30.

### Overlap: The Clock Falls Back

In `Europe/Paris`, on 27/10/2024:

~~~text
02:59:59 +02:00
  -> 02:00:00 +01:00

LocalDateTime 2024-10-27T02:30 occurs twice:
02:30 +02:00 -> Instant 2024-10-27T00:30:00Z
02:30 +01:00 -> Instant 2024-10-27T01:30:00Z
~~~

During an overlap, local date-time + `ZoneId` alone is still not enough to determine **the first or second occurrence** if the application must pick precisely.

### Default Rules of atZone

Java's `ZonedDateTime` provides convenient default resolution:

- Normal: the local date-time has one valid offset.
- Gap: `atZone` automatically advances the local time by the gap length; e.g., 02:30 becomes 03:30 in Paris.
- Overlap: when creating a `ZonedDateTime` from a `LocalDateTime`, it normally selects the earlier offset (summer `+02:00` in the example), unless a preferred valid offset is specified in appropriate operations.

**Do not treat automatic adjustment behavior as a user-approved business decision.** For scheduling apps, you must decide whether to move an appointment in a gap or reject it, and whether to ask the user which occurrence to pick during an overlap.

## 13. ZoneRules and Validity Checking

`ZoneId.getRules().getValidOffsets(localDateTime)` reports the valid offsets:

| Number of offsets | Meaning | Suggested action |
|---:|---|---|
| 0 | Gap, local time does not exist | Block or resolve per policy |
| 1 | Normal valid time | Can use that offset |
| 2 | Overlap, time is repeated | Explicitly choose earlier/later offset |

You can use `ZoneRules.getTransition(localDateTime)` to inspect gap/overlap cases and `ZoneRules.isValidOffset` to validate an offset received from an API.

**`ZonedDateTime.ofStrict(local,offset,zone)`** accepts only an offset that is valid for the local time in that zone; it throws `DateTimeException` if invalid. For overlaps, use `withEarlierOffsetAtOverlap` or `withLaterOffsetAtOverlap` to choose the desired occurrence.

For confirmed calendar entries, you can store both the selected `Instant` and `ZoneId` to distinguish **the finalized actual moment** from **how the user booked the schedule**.

## 14. Runnable Example 3 — Gap and Overlap in Paris

Create the file **DstGapOverlapDemo.java**:

~~~java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class DstGapOverlapDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        LocalDateTime gap = LocalDateTime.of(2024, 3, 31, 2, 30);
        List<ZoneOffset> gapOffsets =
                paris.getRules().getValidOffsets(gap);
        ZonedDateTime shifted = gap.atZone(paris);

        System.out.println("gap.validOffsets=" + gapOffsets);
        System.out.println("gap.resolved=" + shifted);

        try {
            ZonedDateTime.ofStrict(gap, ZoneOffset.ofHours(1), paris);
        } catch (DateTimeException expected) {
            System.out.println("gap.strict=DateTimeException");
        }

        LocalDateTime overlap =
                LocalDateTime.of(2024, 10, 27, 2, 30);
        List<ZoneOffset> overlapOffsets =
                paris.getRules().getValidOffsets(overlap);

        ZonedDateTime earlier = overlap.atZone(paris);
        ZonedDateTime later = earlier.withLaterOffsetAtOverlap();

        System.out.println("overlap.validOffsets=" + overlapOffsets);
        System.out.println("overlap.earlier=" + earlier);
        System.out.println("overlap.later=" + later);
        System.out.println("earlier.instant=" + earlier.toInstant());
        System.out.println("later.instant=" + later.toInstant());
        System.out.println("between.minutes="
                + Duration.between(earlier.toInstant(),
                        later.toInstant()).toMinutes());
    }
}
~~~

Run:

~~~text
javac --release 17 DstGapOverlapDemo.java
java DstGapOverlapDemo
~~~

Stdout:

~~~text
gap.validOffsets=[]
gap.resolved=2024-03-31T03:30+02:00[Europe/Paris]
gap.strict=DateTimeException
overlap.validOffsets=[+02:00, +01:00]
overlap.earlier=2024-10-27T02:30+02:00[Europe/Paris]
overlap.later=2024-10-27T02:30+01:00[Europe/Paris]
earlier.instant=2024-10-27T00:30:00Z
later.instant=2024-10-27T01:30:00Z
between.minutes=60
~~~

Key points:

1. A gap has no valid offset; `atZone` automatically adjusts to `03:30+02:00`, whereas `ofStrict` rejects it.
2. An overlap has exactly two offsets; the two interpretations of 02:30 are 60 minutes apart on the timeline.
3. `withLaterOffsetAtOverlap` switches from the first occurrence `+02:00` to the second `+01:00`, **without changing the local time `02:30`**.
4. The 2024 dates were chosen because their historical rules are known; do not assume future DST transitions will always follow the same pattern.

## 15. Period and Duration: A Calendar Day Is Not Necessarily 24 Hours Long

In `java.time`, there are two distinct concepts:

- **Period**: distance in **calendar years, months, days**, suitable for "add a calendar day", anniversaries, and calendar-based cycles.
- **Duration**: physical duration measured in **seconds/nanoseconds**, suitable for "in 90 minutes", deadlines, and elapsed time.

Consider Paris on the day before the spring clock change:

~~~text
2024-03-30T12:00+01:00[Europe/Paris] = 11:00Z

plusDays(1):
2024-03-31T12:00+02:00[Europe/Paris] = 10:00Z
=> elapsed time 23 hours.

plusHours(24):
2024-03-31T13:00+02:00[Europe/Paris] = 11:00Z
=> elapsed time exactly 24 hours.
~~~

Because of the offset change, adding one calendar day and adding 24 hours do not always yield the same local time. In autumn, a local wall-clock day can be 25 hours long.

**Business rules:**

- "Meet at 09:00 every day" needs calendar scheduling + `ZoneId` + DST resolution.
- "Token expires after exactly 24 hours" should add a `Duration` to an `Instant`.
- "Until the end of March 31 in Paris" requires interpreting `LocalDate` in the zone and defining day boundaries by policy.
- `Duration.between(LocalDateTimeA, LocalDateTimeB)` is insufficient to measure elapsed time **across DST** because it lacks a `ZoneId`.

## 16. Runnable Example 4 — Adding Days vs Adding Hours Across DST

Create the file **CalendarVsTimelineDemo.java**:

~~~java
import java.time.Duration;
import java.time.LocalDate;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class CalendarVsTimelineDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        ZonedDateTime start =
                ZonedDateTime.of(2024, 3, 30, 12, 0, 0, 0, paris);
        ZonedDateTime calendarNext = start.plusDays(1);
        ZonedDateTime after24Hours = start.plusHours(24);

        System.out.println("start=" + start);
        System.out.println("calendarNext=" + calendarNext);
        System.out.println("after24Hours=" + after24Hours);
        System.out.println("calendar.elapsedHours="
                + Duration.between(start.toInstant(),
                        calendarNext.toInstant()).toHours());
        System.out.println("fixed.elapsedHours="
                + Duration.between(start.toInstant(),
                        after24Hours.toInstant()).toHours());

        LocalDate before = LocalDate.of(2024, 3, 30);
        LocalDate after = before.plusDays(1);
        System.out.println("period=" + Period.between(before, after));

        ZonedDateTime fall =
                ZonedDateTime.of(2024, 10, 26, 12, 0, 0, 0, paris);
        ZonedDateTime fallNext = fall.plusDays(1);
        System.out.println("fall.elapsedHours="
                + Duration.between(fall.toInstant(),
                        fallNext.toInstant()).toHours());
    }
}
~~~

Run:

~~~text
javac --release 17 CalendarVsTimelineDemo.java
java CalendarVsTimelineDemo
~~~

Stdout:

~~~text
start=2024-03-30T12:00+01:00[Europe/Paris]
calendarNext=2024-03-31T12:00+02:00[Europe/Paris]
after24Hours=2024-03-31T13:00+02:00[Europe/Paris]
calendar.elapsedHours=23
fixed.elapsedHours=24
period=P1D
fall.elapsedHours=25
~~~

`Period.between` for two `LocalDate`s is `P1D`, regardless of whether the actual elapsed time between those two days in a region is 23, 24, or 25 hours. Choose `Period` and `Duration` based on **meaning**, not just the input data type.

## 17. Clock — Replacing Real-Time Dependencies in Tests

`Instant.now()` and `ZonedDateTime.now()` read the current time, so rerunning can produce different results. **`Clock`** lets you inject a time source into APIs and write deterministic tests.

~~~java
// Snippet; requires import java.time.*.
Clock clock = Clock.fixed(
        Instant.parse("2024-12-01T00:00:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh")
);
Instant now = Instant.now(clock);
LocalDate today = LocalDate.now(clock);
~~~

- `Clock.fixed` keeps the `Instant` constant across all queries, suitable for unit tests.
- `LocalDate.now(clock)` uses the `Clock`'s `ZoneId` to determine the local date.
- `Instant.now(clock)` uses the `Clock`'s `Instant` and needs no `ZoneId` to represent the timeline.
- `Clock.systemUTC()` is still a real-time clock; **not the same as `Clock.fixed`**.
- In services, accepting `Clock`/`ZoneId` via constructor or dependency injection lets you test logic without changing the machine's clock.

For deadlines, store an `Instant`, compute using `Duration`, and compare against `Instant.now(clock)`. For recurring schedules, use local time + zone and a DST-aware scheduler.

## 18. Runnable Example 5 — Expiration Events and Appointments

Create the file **SchedulingWithClockDemo.java**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class SchedulingWithClockDemo {
    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId paris = ZoneId.of("Europe/Paris");

        Clock fixed = Clock.fixed(
                Instant.parse("2024-12-01T00:00:00Z"), vietnam);

        System.out.println("now=" + Instant.now(fixed));
        System.out.println("today=" + LocalDate.now(fixed));

        Instant expires = Instant.now(fixed)
                .plus(Duration.ofMinutes(90));
        System.out.println("expires=" + expires);

        LocalDateTime bookingLocal =
                LocalDateTime.of(2024, 12, 2, 9, 0);
        ZonedDateTime bookingVietnam = bookingLocal.atZone(vietnam);
        ZonedDateTime bookingParis =
                bookingVietnam.withZoneSameInstant(paris);

        System.out.println("booking.vn=" + bookingVietnam);
        System.out.println("booking.instant="
                + bookingVietnam.toInstant());
        System.out.println("booking.paris=" + bookingParis);
    }
}
~~~

Run:

~~~text
javac --release 17 SchedulingWithClockDemo.java
java SchedulingWithClockDemo
~~~

Stdout:

~~~text
now=2024-12-01T00:00:00Z
today=2024-12-01
expires=2024-12-01T01:30:00Z
booking.vn=2024-12-02T09:00+07:00[Asia/Ho_Chi_Minh]
booking.instant=2024-12-02T02:00:00Z
booking.paris=2024-12-02T03:00+01:00[Europe/Paris]
~~~

The scenario involves **two kinds of time**. Expiration after 90 minutes is a `Duration` added to an `Instant`. The appointment at 09:00 on 02/12 on Vietnam's clock needs a `ZoneId` before becoming an `Instant`. When displaying for someone in Paris, convert preserving **same instant** and obtain 03:00 winter Paris time.

## 19. Parsing ISO-8601: Does the String Contain Enough Information?

| String | Appropriate parse type | Enough to know Instant? |
|---|---|---|
| 2024-06-01 | LocalDate.parse | No |
| 09:30 | LocalTime.parse | No |
| 2024-06-01T09:30 | LocalDateTime.parse | No |
| 2024-06-01T09:30+07:00 | OffsetDateTime.parse | Yes |
| 2024-06-01T02:30:00Z | Instant.parse | Yes |
| 2024-06-01T09:30+07:00[Asia/Ho_Chi_Minh] | ZonedDateTime.parse | Yes |

**Do not assume a string lacking offset/zone is UTC.** It may be user wall-clock data in a region defined by the API, though a bare string does not state that on its own.

### DateTimeFormatter

`DateTimeFormatter` provides standard ISO formatters and custom patterns. Formatters are immutable and thread-safe, and can usually be reused.

If a format prints only `uuuu-MM-dd HH:mm` without offset/zone, the transmitted data **loses Instant information**. Distinguish patterns for offsets and zones across the system. Parsing into a valid `LocalDateTime` does not confirm that point is valid in a `ZoneId` during DST: check the rules once the zone is known.

### OffsetDateTime vs ZonedDateTime in APIs

`OffsetDateTime` stores an offset `+07:00` received from a client; that suffices to resolve to an `Instant`, yet **does not identify a city/region**. `ZonedDateTime` has both `ZoneId` and offset; use it when geographic time zone context must be retained. Do not infer that `+07:00` means `Asia/Ho_Chi_Minh` unless the contract explicitly says so.

## 20. Runnable Example 6 — Parsing the Right Kind of Information

Create the file **TimeParsingDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimeParsingDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.parse("2024-06-01");
        LocalTime time = LocalTime.parse("09:30");
        LocalDateTime local =
                LocalDateTime.parse("2024-06-01T09:30");

        OffsetDateTime offset =
                OffsetDateTime.parse("2024-06-01T09:30+07:00");
        ZonedDateTime zoned = ZonedDateTime.parse(
                "2024-06-01T09:30+07:00[Asia/Ho_Chi_Minh]");
        Instant direct = Instant.parse("2024-06-01T02:30:00Z");

        System.out.println("date=" + date);
        System.out.println("time=" + time);
        System.out.println("local=" + local);
        System.out.println("offset.instant=" + offset.toInstant());
        System.out.println("zoned.instant=" + zoned.toInstant());
        System.out.println("sameInstant="
                + offset.toInstant().equals(direct));
        System.out.println("zone=" + zoned.getZone().getId());

        Instant explicit = local.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh")).toInstant();
        System.out.println("explicit.instant=" + explicit);
    }
}
~~~

Run:

~~~text
javac --release 17 TimeParsingDemo.java
java TimeParsingDemo
~~~

Stdout:

~~~text
date=2024-06-01
time=09:30
local=2024-06-01T09:30
offset.instant=2024-06-01T02:30:00Z
zoned.instant=2024-06-01T02:30:00Z
sameInstant=true
zone=Asia/Ho_Chi_Minh
explicit.instant=2024-06-01T02:30:00Z
~~~

Both `OffsetDateTime` and `ZonedDateTime` resolve to the same `Instant` in this example. However, only `ZonedDateTime` still knows the geographic region name to apply time zone rules for **other local date-times**.

## 21. Designing Time Data in Applications

| Business case | Recommended representation | Reason |
|---|---|---|
| Birth date, anniversary | LocalDate | Do not force a calendar date into a timestamp |
| Daily store opening hours | LocalTime + ZoneId + schedule | Not a fixed UTC point |
| One-time appointment, chosen moment | Instant; may also keep original ZoneId | Recovers the actual instant and context |
| User selecting 02:30 on a DST overlap day | LocalDateTime + ZoneId + offset choice | Must distinguish the two clock occurrences |
| Weekly meeting in Paris | DayOfWeek + LocalTime + ZoneId + DST policy | UTC offset changes over time |
| Event/log timestamp | Instant | Region-independent comparison |
| Expires after 90 minutes | Instant + Duration | Measures actual elapsed duration |
| Until end of market day | LocalDate + ZoneId + cutoff policy | Depends on local date |
| Daily store report | Group Instants to LocalDate in the store's ZoneId | UTC day differs from business day |
| API payload with explicit offset | OffsetDateTime or Instant | Has timeline moment, may lack region name |

**Multiple fields may need to be stored together:** `Instant` confirms the selected event, while `LocalDateTime`/`ZoneId` reconstructs exactly how the user scheduled it. If storing multiple representations, the system needs update rules so they stay consistent.

### JSON, SQL, and Drivers

- When sending an `Instant`, use an ISO string with `Z` or an epoch with an explicit unit.
- When sending a local appointment, pass the local date-time and `ZoneId` separately if you want to preserve region rules.
- SQL `TIMESTAMP` and `TIMESTAMP WITH TIME ZONE` do not necessarily store the same data across all DBs; many normalize the instant and drop the original `ZoneId` name. Check your actual database and driver.
- A JSON serializer might keep the `Instant` while dropping `ZoneId`; write round-trip tests if the region is needed for future scheduling.
- Do not treat an epoch millisecond number as seconds, or store nanoseconds while assuming the DB keeps full precision.

## 22. Common Mistakes

### 22.1. Storing LocalDateTime.now() as a UTC Timestamp

`LocalDateTime.now()` reads date and time in the runtime's default zone, yet the returned value **carries no zone**. If the server runs in Vietnam and another DB/app implicitly assumes UTC, timestamps can shift by seven hours. For event timestamps, use `Instant` or a DB type with an explicit contract.

### 22.2. Converting Vietnam to Paris by Adding/Subtracting a Fixed Number of Hours

Paris can be UTC+1 in winter and UTC+2 in summer. Do not write `vietnam.plusHours(-6)` to convert every date. Convert preserving the same `Instant` to the other `ZoneId`.

### 22.3. Treating ZoneOffset Like a Geographic ZoneId

`+01:00` is an offset; `Europe/Paris` has an offset-change schedule. Do not store `+01:00` instead of `Europe/Paris` if you want a schedule fixed to regional time.

### 22.4. Assuming Local Time Is Always Valid and Unique

During a DST gap, no `Instant` matches a local time; during an overlap, two `Instant`s match. You need a policy, `ZoneRules` checks, and persistence of the chosen option.

### 22.5. Adding 24 Hours for One Calendar Day

Across DST, `plusDays(1)` and `plusHours(24)` can differ. Choose calendar arithmetic if the business domain requires the same local time, or elapsed `Duration` if it requires an exact number of seconds.

### 22.6. Comparing LocalDateTime Values from Two Regions as a Timeline

If `a` and `b` are local date-times in different regions, `a.isBefore(b)` compares only calendar fields and does not determine which real event occurred first. Once `ZoneId`/offset is known, convert to `Instant` before comparing.

### 22.7. Using systemDefault for Users

`ZoneId.systemDefault()` returns the JVM's zone, not necessarily the customer's zone. Services, containers, and CI may be configured differently. Pass `ZoneId`/`Clock` explicitly.

### 22.8. Omitting the Zone of a Recurring Schedule

A single `Instant` for the first meeting cannot express "09:00 every Monday in Paris". Store local time, recurrence rules, `ZoneId`, and DST policy; compute the `Instant` for each occurrence.

### 22.9. Assuming Future tzdb Rules Are Immutable

Governments can change time zone regulations. Newer JDK/tzdb releases can alter predicted offsets for future schedules. For long-term advance bookings, establish a policy to recompute or reconcile confirmed moments.

### 22.10. Using Instant to Explain Every Kind of Date and Time

`Instant` describes the timeline and cannot replace `LocalDate` for a birth date or `LocalTime` for opening hours. `Instant` itself retains no local context. Conversely, `LocalDateTime` is insufficient as a global event timestamp.

### 22.11. Measuring Duration Between Two LocalDateTimes Across DST

`LocalDateTime` carries no time zone rules; local measurement is not timeline elapsed time across an offset change. Use `Instant` or resolved zoned date-times.

### 22.12. Using the Real Clock in Time-Logic Tests

Calling `Instant.now()` repeatedly can make tests depend on execution time, date rollovers, or deadlines. Use `Clock.fixed` and an explicitly chosen zone for unit tests.

### 22.13. Treating Time Zones as Purely a Formatting Issue

Converting from `LocalDateTime` to `Instant` requires deciding **the exact zone/offset and DST handling**; merely tweaking a display pattern cannot supply missing information.

### 22.14. Misunderstanding Leap-Second Details and Precision

`Instant` is based on the Java Time-Scale, which involves UTC-SLS and leap-second modeling details; do not equate every physical calculation with an "ideal UTC clock". For typical applications an ISO `Instant` with `Z` is sufficient, whereas metrology/clock-synchronization systems require additional policies and time-source knowledge.

## 23. Testing Checklist

1. Use `Clock.fixed` for a constant, deterministic current time.
2. Specify `ZoneId.of(...)` explicitly rather than depending on the host machine's time zone.
3. Verify an `Instant` displayed in multiple zones still has equal `toInstant()`.
4. Verify a `LocalDateTime` yields different `Instant`s when attached to two zones.
5. Test gaps where `ZoneRules.getValidOffsets` returns empty and apply the business policy.
6. Test overlaps with two valid offsets and two distinct `Instant`s.
7. Test `plusDays` and `plusHours` across 23-hour and 25-hour DST days.
8. Test parsing payloads with offset/`ZoneId` and payloads missing a zone according to the API contract.
9. Test DB/JSON persistence and retrieval for epoch units, millisecond/nanosecond precision, and `ZoneId`.
10. Test future schedules when tzdb is updated and verify that DST policy expectations still hold.

## 24. Exercises and Answers

**Exercise 1:** A system stores birth date `2001-05-03`. Should it use `Instant` or `LocalDate`?

*Answer:* `LocalDate`. A birth date is a calendar date, without necessarily having an absolute point in time.

**Exercise 2:** For the same `Instant` `2024-06-01T00:00Z`, what times do Vietnam and Paris display?

*Answer:* `07:00+07:00` in Vietnam and `02:00+02:00` in Paris (summer 2024).

**Exercise 3:** Can `ZoneOffset.of("+01:00")` be treated as equivalent to `Europe/Paris`?

*Answer:* Not for all dates. A fixed offset knows nothing about the region's DST rules.

**Exercise 4:** Is `LocalDateTime` `2024-03-31T02:30` valid in Paris?

*Answer:* `LocalDateTime` itself is valid, but it has no valid offset in the `Europe/Paris` zone at that time (a gap). `atZone` defaults to `03:30`; a booking system must decide a policy to accept or reject it.

**Exercise 5:** How many `Instant`s does `LocalDateTime` `2024-10-27T02:30` in Paris correspond to?

*Answer:* Two: `00:30Z` with `+02:00`, and `01:30Z` with `+01:00`.

**Exercise 6:** Why can adding 1 day differ from adding 24 hours?

*Answer:* A calendar day can be 23 or 25 actual hours long in a DST transition region, whereas 24 timeline hours are always 24 hours.

**Exercise 7:** When a client sends `"2024-06-01T09:30"` without an offset, can the server assume UTC?

*Answer:* No, unless explicitly defined by the API contract. It is only a `LocalDateTime`; a zone/offset is required before resolving to an `Instant`.

**Exercise 8:** When validating a token that expires after 90 minutes, should you use `LocalDateTime.now` or `Instant.now(clock)`?

*Answer:* `Instant.now(clock)` plus `Duration.ofMinutes(90)` expresses an absolute deadline much more clearly.

**Exercise 9:** When changing time zones to display an event, should you use `withZoneSameInstant` or `withZoneSameLocal`?

*Answer:* `withZoneSameInstant` to preserve the timeline instant at which the event occurred.

**Exercise 10:** Why must autumn hours be tested twice?

*Answer:* Because a local time in an overlap can occur twice, with two valid offsets and two distinct `Instant`s; failing to choose the offset can make schedules run at the wrong occurrence.

## Official Documentation Still Maintained

- Oracle Java SE 25 — LocalDate: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Oracle Java SE 25 — LocalTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalTime.html
- Oracle Java SE 25 — LocalDateTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDateTime.html
- Oracle Java SE 25 — Instant: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html
- Oracle Java SE 25 — ZoneId, ZoneOffset: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneOffset.html
- Oracle Java SE 25 — ZonedDateTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- Oracle Java SE 25 — OffsetDateTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html
- Oracle Java SE 25 — ZoneRules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html
- Oracle Java SE 25 — Clock: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html
- Oracle Java SE 25 — Duration and Period: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html
- Oracle Java SE 25 — DateTimeFormatter: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html

**Conclusion:** `LocalDate` and `LocalTime` represent calendar/clock values; `LocalDateTime` combines both without yet identifying an absolute point in time. `Instant` is a timeline point; `ZoneId` carries regional rules, `ZoneOffset` is a specific offset; `ZonedDateTime` combines them to resolve to an `Instant`. Choose data types from **business semantics**, check DST when attaching a zone, and test with a fixed `Clock` to reduce time-related bugs across environments.
