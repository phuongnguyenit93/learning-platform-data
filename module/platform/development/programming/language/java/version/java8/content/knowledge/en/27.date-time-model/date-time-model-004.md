# Choosing Date-Time Types by Business Semantics in Java 8

A common design mistake is using **a single date-time type** for all kinds of information: birth dates, opening hours, appointments, payment timestamps, billing periods, and execution durations. Even though these values are all "time-related," they have **different business semantics**. Choosing the wrong type can shift a birth date to the previous day across time zones, skew a meeting during daylight saving time (DST) transitions, turn a billing period into a timestamp, or accidentally treat "one day" as exactly 24 hours.

Since Java 8, the **`java.time`** package provides specialized, immutable types with clear contracts: `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, `OffsetDateTime`, `ZonedDateTime`, `YearMonth`, `MonthDay`, `Duration`, `Period`, `ZoneId`, `ZoneOffset`, and `Clock`. These APIs **remain the standard in modern Java**, not an outdated approach.

**Central principle:** choose the type according to **what the data represents**, before thinking about display formatting, database columns, JSON, or conversion methods. Do not add a time zone to a value that is purely a calendar date; likewise, do not strip the time zone from an event that must occur at a globally fixed point in time.

## 1. Four Questions to Answer Before Choosing a Type

1. **Is the data a date/time on a calendar or a point on the timeline?** "Birth date Nov 6" is a calendar concept; "transaction completed at 02:30 UTC" is an absolute event.
2. **Does a time zone or regional rule belong to the business semantics?** "Meeting at 09:30 in Hanoi" may need a `ZoneId`; "09:30" for a local alarm clock is not necessarily a timestamp.
3. **Does the value need to represent elapsed physical time or a calendar amount?** "90-minute timeout" is a `Duration`; "extend by one calendar month" is a `Period` or `plusMonths`.
4. **What must be preserved when storing and transmitting data?** An `Instant` identifies a moment without remembering where the event was created; an `OffsetDateTime` has an offset without holding the region's full clock-change rules; a `ZonedDateTime` holds a `ZoneId` and the resolved point-in-time information.

Answer these questions **before** choosing the data type of an entity, API field, or database column. Do not pick `String` just because the UI displays a string like `"06/11/2026 09:30"`.

## 2. Quick Type Selection Table by Scenario

| Business semantics | Java 8 type to consider | Why |
| --- | --- | --- |
| Full birth date, holiday, invoice date, estimated delivery date | `LocalDate` | Purely a calendar date, **without** an instant or time zone |
| Opening hours `09:30`, local wall-clock reminder time | `LocalTime` | Purely a time of day, not tied to a date or region |
| Wall-clock date and time, region not yet determined | `LocalDateTime` | Holds date + time, **not yet** a global instant |
| When an event actually occurred, `createdAt`, `processedAt`, `loggedAt` | `Instant` | A point on the timeline; easy to compare/exchange across regions |
| API timestamp with offset `+07:00` or `Z` | `OffsetDateTime` | Date-time with a **fixed offset**; can determine an `Instant` |
| Meeting at 09:30 under `Europe/Berlin` regional rules | `ZonedDateTime` or `LocalDateTime + ZoneId` | Needs regional rules, including DST; choice depends on appointment policy |
| Billing period `2026-11`, payroll month, reporting month | `YearMonth` | Month and year, without implying day 1 or `00:00` |
| Recurring anniversary `29/02` each year | `MonthDay` | Month/day without year; needs a policy for non-leap years |
| Fiscal year representing only the year `2026` | `Year` | No need to invent Jan 1 to represent a year |
| 90-minute timeout, 250 ms processing time, 24-hour TTL | `Duration` | Duration in seconds/nanoseconds on the timeline |
| 1-calendar-month extension, 2-year 3-month difference | `Period` | Calendar amount of days/months/years, not a fixed number of seconds |
| Region identity such as `Asia/Ho_Chi_Minh` | `ZoneId` | Identifies the region and allows applying regional time zone rules |
| Fixed offset `+07:00` | `ZoneOffset` | Does not carry a region's full history or DST rules |
| Deterministically test "today" or "now" | `Clock` | Injectable time source, e.g., `Clock.fixed` |
| Time and offset only, such as `09:30+07:00` | `OffsetTime` | Has time + offset, **no date**, so not an `Instant` |

**Do not treat the table as a rigid rule** for every system. For example, an appointment at a fixed moment may store `Instant` **along with the original `ZoneId`** to preserve both the execution instant and the display context. A future appointment that must preserve *local wall-clock time* often needs local date/time plus `ZoneId` so it can be recomputed by policy if DST rules change.

## 3. LocalDate: When Users Care About the Date, Not the Instant

`LocalDate` stores year, month, and day in the ISO-8601 calendar, such as `2026-11-06`. It **contains no time, offset, or time zone**.

Typical uses:

- Birth dates, graduation dates, invoice dates, local estimated delivery dates.
- Regional public holidays once the system has identified the applicable calendar.
- Deadlines expressed as "through the end of Nov 30"—requires adding an end-of-day time rule if converted to an `Instant` for enforcement.
- Date pickers in a user interface.

Example:

```java
// Java 8 illustrative snippet, inside a method with import java.time.*.
LocalDate dueDate = LocalDate.of(2026, 11, 6);
LocalDate nextMonth = dueDate.plusMonths(1);
boolean overdueByDate = LocalDate.of(2026, 11, 7).isAfter(dueDate);
```

Do not turn a birth date into an `Instant` at **00:00 UTC** and display it across all time zones. The same `Instant` can fall on the previous day for someone in a negative UTC offset region. If the domain is purely a birth date, **keep `LocalDate` as a calendar date**.

If a payment deadline expires at the end of the day in Hanoi, define a **`ZoneId`**, such as `Asia/Ho_Chi_Minh`, then determine **the start threshold of the next day** in that region. That is a conversion at the enforcement boundary; do not turn the due date itself into a fake timestamp.

## 4. LocalTime: When the Domain Speaks Only of Time of Day

`LocalTime` suits "store opens at 09:30", "water reminder at 15:00", or "shift start time by local clock". It has hour/minute/second/nanosecond without a date or region.

```java
LocalTime opens = LocalTime.of(9, 30);
LocalTime closes = LocalTime.of(18, 0);
boolean isAfterOpen = LocalTime.of(10, 0).isAfter(opens);
```

Notes:

- `LocalTime` cannot answer "when is that 09:30 in UTC?" by itself, because it lacks **date and region**.
- **Recurring local** opening hours should generally store `LocalTime` plus the location's `ZoneId`, along with weekday, holiday, and special-schedule rules.
- An **overnight** shift such as `22:00–06:00` cannot use a naive `start < now < end` comparison; you must determine the corresponding date of the end point.
- If a region observes DST, on certain dates some hours do not exist or occur twice. Handling rules must be defined when combining date + `LocalTime` + `ZoneId`.

`OffsetTime` can store `09:30+07:00`, yet it **has no date**, so it cannot serve as an absolute execution instant. For recurring opening hours in a DST region, a fixed offset does not replace `ZoneId`.

## 5. LocalDateTime: Explicit Date and Time, Yet Unknown Instant

`LocalDateTime` combines `LocalDate` and `LocalTime`. For example, `2026-11-06T09:30` states what the clock shows, yet **does not state which time zone it is in**.

```java
LocalDateTime appointmentWall =
    LocalDateTime.of(2026, 11, 6, 9, 30);
```

Appropriate for:

- A date and time selected by a user **before** knowing or applying a region.
- Future civil appointments when the system stores the **intended wall-clock time** and keeps `ZoneId` in a separate field.
- "Local" date-times within a system that has a strict, well-managed time zone context.

**Do not use `LocalDateTime` alone to record events that occurred across multiple regions**. Two `LocalDateTime` values both reading 09:30 in Hanoi and Berlin **do not** represent the same `Instant`. If the default server time zone differs from the client's, arbitrarily calling `atZone(ZoneId.systemDefault())` can alter data meaning.

To convert to an `Instant`, you need an appropriate region or offset and a **DST handling policy**:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime meeting = appointmentWall.atZone(zone);
Instant startInstant = meeting.toInstant();
```

With `Asia/Ho_Chi_Minh` on the date in the example, the result is unambiguous. In a DST region, a local time can be **absent or repeated**, so never assume `atZone` is always a 1-to-1 mapping.

## 6. Instant: A Point on the Timeline for Actual Events

`Instant` represents a **point in time** on the timeline, commonly exchanged in ISO-8601 UTC format with `Z`:

```java
Instant completedAt =
    Instant.parse("2026-11-06T02:30:00Z");
```

Used for:

- Payment completion time; record creation/update timestamps.
- Event logs from multiple services or time zones.
- Measuring elapsed intervals between events using `Duration.between`.
- Expiration timestamps based on actual duration: `Instant expiresAt = now.plus(Duration.ofHours(2))`.

An `Instant` **does not remember** which region the user was in, what local clock time was entered, or the meeting's time zone. To display it:

```java
ZonedDateTime display = completedAt.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh"));
```

Therefore, for an event occurring at a moment in time, `Instant` is a sound core representation. If you need to preserve the **original local context**, store `ZoneId` or offset separately as reporting needs dictate.

**Watch out when integrating numeric data:** epoch seconds, epoch milliseconds, and nanoseconds are **three distinct units**. Do not call `Instant.ofEpochMilli(x)` when `x` is actually in seconds. A unit mismatch typically pushes timestamps into completely wrong years while remaining type-valid in Java.

## 7. OffsetDateTime and ZonedDateTime: An Offset Is Not a Full Time Zone

### OffsetDateTime

`OffsetDateTime` holds date + time + a **fixed `ZoneOffset`** from UTC. For example:

```java
OffsetDateTime apiTime =
    OffsetDateTime.parse("2026-11-06T09:30:00+07:00");
Instant sameMoment = apiTime.toInstant();
```

It fits APIs expecting a timestamp with an offset, such as `2026-11-06T09:30:00+07:00`. From the offset and date-time, an `Instant` can be determined.

However, offset `+01:00` is not equivalent to the `Europe/Berlin` region across all dates: Berlin may use `+01:00` or `+02:00` depending on DST rules. An offset is a **numeric difference**, not a region identity with historical/future rules.

### ZonedDateTime

`ZonedDateTime` holds local date-time, the resolved offset, and a **`ZoneId`** such as `Europe/Berlin` or `Asia/Ho_Chi_Minh`. It fits when an application must display, compute, or resolve appointments **according to regional rules**.

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
ZonedDateTime localEvent =
    LocalDateTime.of(2026, 10, 25, 2, 30)
        .atZone(berlin);
```

This Berlin example falls on a fall-back date, so `02:30` occurs **twice**. `atZone` selects one offset by default rule; a scheduling app may need to ask the user to choose the earlier or later occurrence.

**Deciding how to store future appointments:**

- If committed to an **exact point in time** (e.g., a ticketed event with a fixed `Instant`), store `Instant` and additionally store `ZoneId` for display when needed.
- If committed to "**09:30 local time** at the Berlin branch" in the future, keep **`LocalDateTime + ZoneId`** along with a DST resolution policy. If government rules change, you may need to recompute the `Instant` from the booked civil time.
- If you must preserve the **user-confirmed offset** as well, store the corresponding offset/`Instant` and required booking fields. Do not silently trade one commitment for another.

Region rules come from the JDK's tzdb data and can change when local laws or time zone databases change. Consequently, data may be interpreted differently when policies/timezone data update; clarify which semantics the business must preserve.

## 8. Complete Example 1 — Choosing Multiple Types for Different Needs

The standalone Java 8 file **`BusinessTimeTypesDemo.java`** demonstrates an invoice date, billing period, recurring birthday, opening time, appointment time, `Instant`, offset, duration, calendar period, and fixed `Clock` used in tests.

```java
import java.time.*;
import java.util.*;

public class BusinessTimeTypesDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate invoiceDate = LocalDate.of(2026, 11, 6);
        YearMonth billingPeriod = YearMonth.from(invoiceDate);
        MonthDay birthday = MonthDay.of(2, 29);
        LocalTime storeOpens = LocalTime.of(9, 30);
        LocalDateTime meetingWall =
            LocalDateTime.of(invoiceDate, storeOpens);

        ZoneId businessZone =
            ZoneId.of("Asia/Ho_Chi_Minh");
        ZonedDateTime meeting =
            meetingWall.atZone(businessZone);
        Instant meetingInstant = meeting.toInstant();

        OffsetDateTime apiTimestamp =
            meetingInstant.atOffset(ZoneOffset.UTC);
        OffsetTime localOffsetTime =
            OffsetTime.of(storeOpens, ZoneOffset.ofHours(7));

        Period calendarTerm =
            Period.between(LocalDate.of(2026, 10, 6),
                           invoiceDate);
        Duration timeout = Duration.ofMinutes(90);

        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-06T02:30:00Z"),
            businessZone);
        LocalDate todayForTest = LocalDate.now(fixed);

        check(meetingInstant.equals(
            Instant.parse("2026-11-06T02:30:00Z")),
            "instant");
        check(billingPeriod.equals(
            YearMonth.of(2026, 11)), "month");
        check(calendarTerm.equals(
            Period.ofMonths(1)), "period");
        check(todayForTest.equals(invoiceDate), "clock");

        System.out.println("invoiceDate=" + invoiceDate);
        System.out.println("billingPeriod=" + billingPeriod);
        System.out.println("birthday=" + birthday);
        System.out.println("storeOpens=" + storeOpens);
        System.out.println("meetingWall=" + meetingWall);
        System.out.println("meeting=" + meeting);
        System.out.println("instant=" + meetingInstant);
        System.out.println("apiTimestamp=" + apiTimestamp);
        System.out.println("localOffsetTime=" + localOffsetTime);
        System.out.println("calendarTerm=" + calendarTerm);
        System.out.println("timeout=" + timeout);
        System.out.println("todayForTest=" + todayForTest);
        System.out.println("PASS");
    }
}
```

Run on JDK 8 or higher:

```bash
javac -encoding UTF-8 BusinessTimeTypesDemo.java
java BusinessTimeTypesDemo
```

When using a newer JDK, you can verify the code calls only Java 8 APIs:

```bash
javac --release 8 -encoding UTF-8 BusinessTimeTypesDemo.java
java BusinessTimeTypesDemo
```

**Verified stdout:**

```text
invoiceDate=2026-11-06
billingPeriod=2026-11
birthday=--02-29
storeOpens=09:30
meetingWall=2026-11-06T09:30
meeting=2026-11-06T09:30+07:00[Asia/Ho_Chi_Minh]
instant=2026-11-06T02:30:00Z
apiTimestamp=2026-11-06T02:30Z
localOffsetTime=09:30+07:00
calendarTerm=P1M
timeout=PT1H30M
todayForTest=2026-11-06
PASS
```

**Explanation:**

- `invoiceDate` is a `LocalDate`, so it **has no time**.
- `billingPeriod` is a `YearMonth`, meaning accurately "period 11/2026" without sneaking in the first day of the month.
- `birthday` is a `MonthDay`; `29/02` is valid for a recurring anniversary **under rules defined by the business**. Non-leap years require an explicit handling policy.
- `meetingWall` is merely a civil date-time; once the branch `ZoneId` is applied, `meeting` identifies an `Instant`.
- The `Instant` for 09:30 in the example region equals `02:30Z`; the UTC `OffsetDateTime` representation of the same `Instant` shows offset `Z`.
- `calendarTerm=P1M` is **one calendar month**; `timeout=PT1H30M` is **90 actual minutes**.
- `Clock.fixed` allows testing `LocalDate.now(fixed)` with stable output, independent of the date when tests run.

This illustrates distinct types coexisting cleanly in a domain model, rather than recommending storing all of these fields on every entity.

## 9. YearMonth, MonthDay, and Year: Avoid Inventing a Day Absent from the Domain

### YearMonth

If the data is "payroll period November 2026", choose `YearMonth.of(2026, 11)`. Using `LocalDate` `"01/11/2026"` may mislead other developers into thinking **day 1 has real meaning**, when it is merely a placeholder holding the month.

Typical operations:

```java
YearMonth period = YearMonth.of(2026, 11);
YearMonth next = period.plusMonths(1);
LocalDate first = period.atDay(1);
LocalDate last = period.atEndOfMonth();
```

Convert to `LocalDate` only when you **need** the first/last day of the month to build a query range or resolve a billing rule.

### MonthDay

`MonthDay.of(2, 29)` means "February 29 without a year". It can store annual recurring anniversaries, however:

- Feb 29 does not exist in every year; a business rule is needed: pick Feb 28, Mar 01, skip non-leap years, or apply a custom policy.
- Do not apply a year conversion arbitrarily without checking requirements; different organizations/domains have different rules.
- If a **full actual birth date** is required, store `LocalDate` with the year, not just `MonthDay`.

### Year

`Year.of(2026)` fits when the data is genuinely just a **year**. However, a "fiscal year" may start in a month other than January, so a plain `Year` is insufficient if you need to define a **fiscal period differing from the calendar year**. Add fiscal period rules or a dedicated domain type if needed.

## 10. Duration and Period: The Difference Between Physical Time and Calendar Time

A requirement to "add one day" has **at least two meanings**:

- **Exactly 24 elapsed hours:** `Duration.ofDays(1)` = 86,400 seconds; fits TTLs, timeouts, and elapsed-time measurements.
- **Same clock time on the next calendar day:** `Period.ofDays(1)` or `ZonedDateTime.plusDays(1)`; the `Instant` difference can be 23, 24, or 25 hours due to DST.

Imagine an appointment at 12:00 in New York on the day before the spring clock change. On **the next calendar day**, the clock still reads 12:00, yet only **23 actual hours** have elapsed because clocks skipped an hour. Conversely, adding 24 actual hours can land on 13:00 local time after the shift.

| Requirement | Type/operation choice |
| --- | --- |
| "Token expires 90 minutes after issuance" | `Instant.plus(Duration.ofMinutes(90))` |
| "Exam lasts at most 45 seconds" | `Duration.ofSeconds(45)` |
| "Subscription extends by one calendar month" | `LocalDate.plusMonths(1)` or `Period.ofMonths(1)` |
| "Reschedule meeting to 09:00 tomorrow in the same region" | `ZonedDateTime.plusDays(1)`, with DST policy |
| "Measure request latency" | `Duration.between(startInstant, endInstant)` or a monotonic clock for runtime elapsed time |
| "Age in years/months/days between birth date and evaluation date" | `Period.between(startDate, endDate)` |
| "Grant access for 24 hours from activation" | `Duration.ofHours(24)` |

**Do not convert `Period.ofMonths(1)` to a fixed number of seconds**: months vary in length. Likewise, adding months at month-end may clamp the day to the last valid day of the target month; test your business rules.

**Measuring runtime performance and timeouts:** `Instant.now()` and the system wall clock are not guaranteed to be monotonic when the system clock is adjusted. For elapsed time inside a single JVM, `System.nanoTime()` (taking differences, never inferring an epoch) is usually more suitable. However, to record event timestamps, use `Instant`/`Clock`. Pick the clock by measurement intent rather than using one clock for everything.

## 11. Complete Example 2 — 23 Hours, 24 Hours, and 25 Hours

The file **`CalendarVsElapsedDemo.java`** verifies DST in New York in 2026 and end-of-month handling.

```java
import java.time.*;
import java.util.*;

public class CalendarVsElapsedDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");

        ZonedDateTime beforeSpring =
            ZonedDateTime.of(
                2026, 3, 7, 12, 0, 0, 0, ny);

        ZonedDateTime calendarNext =
            beforeSpring.plusDays(1);

        ZonedDateTime elapsedNext =
            beforeSpring.plus(Duration.ofHours(24));

        Duration wallElapsed =
            Duration.between(
                beforeSpring.toInstant(),
                calendarNext.toInstant());

        ZonedDateTime beforeFall =
            ZonedDateTime.of(
                2026, 10, 31, 12, 0, 0, 0, ny);

        ZonedDateTime fallCalendarNext =
            beforeFall.plusDays(1);

        Duration fallElapsed =
            Duration.between(
                beforeFall.toInstant(),
                fallCalendarNext.toInstant());

        LocalDate lastDayOfJanuary =
            LocalDate.of(2026, 1, 31);

        LocalDate nextMonth =
            lastDayOfJanuary.plus(
                Period.ofMonths(1));

        check(wallElapsed.equals(
            Duration.ofHours(23)), "spring elapsed");

        check(elapsedNext.toLocalTime().equals(
            LocalTime.of(13, 0)), "24 actual hours");

        check(fallElapsed.equals(
            Duration.ofHours(25)), "fall elapsed");

        check(nextMonth.equals(
            LocalDate.of(2026, 2, 28)),
            "end-of-month rule");

        System.out.println(
            "springStart=" + beforeSpring);
        System.out.println(
            "calendarNext=" + calendarNext);
        System.out.println(
            "elapsedNext=" + elapsedNext);
        System.out.println(
            "calendarElapsed=" + wallElapsed);
        System.out.println(
            "fallCalendarElapsed=" + fallElapsed);
        System.out.println(
            "oneMonthFromJan31=" + nextMonth);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CalendarVsElapsedDemo.java
java CalendarVsElapsedDemo
```

Verified stdout against 2026 time zone rules in the JDK used to run it:

```text
springStart=2026-03-07T12:00-05:00[America/New_York]
calendarNext=2026-03-08T12:00-04:00[America/New_York]
elapsedNext=2026-03-08T13:00-04:00[America/New_York]
calendarElapsed=PT23H
fallCalendarElapsed=PT25H
oneMonthFromJan31=2026-02-28
PASS
```

**Analysis:**

- On March 8, 2026, New York switches to spring time: clocks skip one hour. `plusDays(1)` keeps `12:00` local time, yet the `Instant` increases by only 23 hours.
- `plus(Duration.ofHours(24))` adds 24 actual hours, so the local clock displays `13:00` after switching to the summer offset.
- At the autumn clock change, one calendar day `12:00 → 12:00` the next day can be 25 hours long.
- `LocalDate.of(2026,1,31).plus(Period.ofMonths(1))` gives `28/02/2026` under the invalid-day adjustment rule. If a "1-month extension" business rule needs different semantics, such as expiring at the start of the following month or on a fixed day, write explicit rules and test them.

This is not a reason to avoid `Period` or `Duration`, but rather a reason to **choose the right meaning** before using either.

## 12. DST: Local Time May Not Exist or May Occur Twice

When specifying a meeting at `"02:30 in Berlin"`, you cannot yet be certain it corresponds to a single point in time. On certain dates:

- **Gap:** clocks jump forward from an earlier hour to a later hour; for example, `02:30` **does not exist**.
- **Overlap:** clocks fall back; `02:30` occurs **twice**, corresponding to two offsets and two distinct `Instant`s.
- **Normal:** one local time corresponds to one valid offset.

Java 8 provides `ZoneRules.getValidOffsets(localDateTime)` to check:

| Valid offset count | Meaning | Decision needed |
| ---: | --- | --- |
| 0 | Gap — local time does not exist | Reject booking, request another time, or shift intentionally |
| 1 | Normal time | Can resolve to a single `Instant` |
| 2 | Overlap — local time is ambiguous | Choose earlier/later offset or prompt user to confirm |

`LocalDateTime.atZone(zone)` has **default resolution rules**: in a gap, it shifts the local time forward by the gap length; in an overlap, it typically chooses the earlier offset per API rules. For domains with real-world consequences such as ticketing, payments, flight schedules, or exact job runs, **never let this default accidentally become business policy**.

You can use `ZonedDateTime.ofStrict(localDateTime, offset, zone)` when you want to enforce a genuinely valid offset; it throws `DateTimeException` if incompatible. For overlaps, `withLaterOffsetAtOverlap()` selects the later occurrence.

## 13. Complete Example 3 — Testing Gap and Overlap in Berlin

The file **`DSTResolutionDemo.java`** illustrates both cases in 2026, with assertions to detect deviations from expectations.

```java
import java.time.*;
import java.time.zone.*;
import java.util.*;

public class DSTResolutionDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");

        LocalDateTime gap =
            LocalDateTime.of(2026, 3, 29, 2, 30);

        List<ZoneOffset> gapOffsets =
            berlin.getRules().getValidOffsets(gap);

        ZonedDateTime shifted = gap.atZone(berlin);

        LocalDateTime overlap =
            LocalDateTime.of(2026, 10, 25, 2, 30);

        List<ZoneOffset> offsets =
            berlin.getRules().getValidOffsets(overlap);

        ZonedDateTime earlier = overlap.atZone(berlin);
        ZonedDateTime later =
            earlier.withLaterOffsetAtOverlap();

        Duration difference =
            Duration.between(
                earlier.toInstant(), later.toInstant());

        check(gapOffsets.size() == 0, "spring gap");
        check(shifted.toLocalTime().equals(
            LocalTime.of(3, 30)), "shifted time");
        check(offsets.size() == 2, "autumn overlap");
        check(difference.equals(
            Duration.ofHours(1)), "one-hour ambiguity");

        boolean strictRejected = false;
        try {
            ZonedDateTime.ofStrict(
                gap, ZoneOffset.ofHours(1), berlin);
        } catch (DateTimeException expected) {
            strictRejected = true;
        }
        check(strictRejected, "strict gap rejected");

        System.out.println(
            "gapValidOffsets=" + gapOffsets);
        System.out.println("gapAtZone=" + shifted);
        System.out.println(
            "overlapValidOffsets=" + offsets);
        System.out.println("earlier=" + earlier);
        System.out.println("later=" + later);
        System.out.println("difference=" + difference);
        System.out.println(
            "strictGapRejected=" + strictRejected);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 DSTResolutionDemo.java
java DSTResolutionDemo
```

Verified stdout:

```text
gapValidOffsets=[]
gapAtZone=2026-03-29T03:30+02:00[Europe/Berlin]
overlapValidOffsets=[+02:00, +01:00]
earlier=2026-10-25T02:30+02:00[Europe/Berlin]
later=2026-10-25T02:30+01:00[Europe/Berlin]
difference=PT1H
strictGapRejected=true
PASS
```

**Example conclusions:**

1. At `02:30` on `29/03/2026`, there is no valid offset in Berlin; `atZone` shifts to `03:30` by default, whereas a booking domain may want to **reject** rather than shift.
2. At `02:30` on `25/10/2026`, there are two offsets, `+02:00` and `+01:00`. The same local date/time represents two `Instant`s 1 hour apart.
3. `LocalDateTime.of(2026,10,25,2,30)` alone **is not enough** to decide which of the two appointments is meant.
4. `ofStrict` provides a way to verify that a `(local date-time, offset, zone)` triple is valid.

**Note on time zone data:** examples use the current IANA rules supplied by the test JDK. If laws or tzdb change in the future, some offsets for future dates could differ. When deploying long-lived scheduling systems, test against the runtime's time zone database and establish a clear upgrade policy.

## 14. Converting Between Types: Convert Only When Context Is Complete

Contract diagram:

```text
LocalDate + LocalTime
        │
        ▼
  LocalDateTime                 not yet an absolute point in time
        │
        ├── + ZoneId + DST resolution rules
        ▼
  ZonedDateTime
        │              └── toLocalDateTime(): loses zone/offset
        ├── toInstant()
        ▼
      Instant ── atZone(zone) ──► ZonedDateTime
        │
        └── atOffset(offset) ──► OffsetDateTime

OffsetDateTime ── toInstant() ──► Instant

YearMonth / MonthDay / Year: different levels of calendar granularity
Period: year-month-day calendar amount
Duration: second-nanosecond physical amount
```

**There is no safe `LocalDateTime → Instant` conversion without a `ZoneId`/offset.** If an application silently adds the system time zone without declaring it, that is a hidden business assumption that can break on another server.

### Computing the Local Date of an Event

If logs contain an `Instant`, answering "which date did the event occur on in Hanoi?" requires a `ZoneId`:

```java
Instant event = Instant.parse("2026-11-06T02:30:00Z");
LocalDate dateInHanoi =
    event.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
         .toLocalDate();
```

The same event can fall on a **different calendar date** in a different `ZoneId`. That is not inconsistent data; it is a natural consequence of time zones.

### Computing Start of Day

`LocalDate.atStartOfDay(zone)` returns **the earliest valid instant of that date according to region rules**. Do not assume the result is always `00:00` local time, since some regions have transitions right at midnight. When building a day-long time interval to query timestamps, consider:

```java
ZonedDateTime start = day.atStartOfDay(zone);
ZonedDateTime end = day.plusDays(1).atStartOfDay(zone);
// Use the interval [start.toInstant(), end.toInstant()).
```

A **half-open** interval avoids `"23:59:59.999..."` formulas that depend on database precision and automatically handles shorter/longer days caused by DST.

## 15. APIs, JSON, and Databases: Persist Semantics Before Choosing Format

### 15.1. Display Format Is Not a Data Type

`"06/11/2026"` is a user-facing formatted string; it may represent a `LocalDate`. `"2026-11-06T09:30:00+07:00"` represents an `OffsetDateTime`. `"2026-11-06T02:30:00Z"` represents an `Instant`.

Do not use `String` in the domain model simply because JSON or an HTML form uses strings. **Parse at the input boundary**, process business logic with `java.time` types, and format at the output boundary.

### 15.2. Machine Formats and Human Formats Differ

| Purpose | Typically suitable format |
| --- | --- |
| `LocalDate` in APIs | `2026-11-06` (ISO local date) |
| `YearMonth` in APIs | `2026-11` |
| `Instant` in APIs/logs | `2026-11-06T02:30:00Z` |
| `OffsetDateTime` in APIs | `2026-11-06T09:30:00+07:00` |
| `ZonedDateTime` needing zone ID | Can use a format explicitly storing region ID, e.g., `[Europe/Berlin]`, per API contract |
| Display for Vietnamese users | `06/11/2026`, per locale and UI requirements |

**Do not assume every client parses `ZonedDateTime` with the `[Region/City]` suffix identically.** API contracts should specify timestamp and zone fields explicitly instead of relying on an object's `toString()` output.

### 15.3. Database Mapping

Depending on the database, schema, and JDBC driver, common guidelines include:

- **`DATE`** column → `LocalDate` for calendar dates.
- **`TIME WITHOUT TIME ZONE`** column → `LocalTime` for time of day.
- **`TIMESTAMP WITHOUT TIME ZONE`** column → `LocalDateTime` when the schema truly represents local date-times.
- Timestamp storing **an `Instant`** → establish clear conventions for UTC/offset/DB timestamp type, driver mapping, and serialization.
- **`TIMESTAMP WITH TIME ZONE`** has differing semantics across DBMSs; never claim this column always preserves a **regional `ZoneId`** like `Europe/Berlin`. Many systems preserve only an offset or normalize the instant.

With JDBC 4.2 / JDK 8, `java.time` types have specification and driver mapping support, yet actual behavior varies by vendor. **Verify the specific schema and driver**, especially when reading/writing `OffsetDateTime`, `Instant`, or zone IDs.

If a future appointment must preserve `ZoneId`, **store the zone ID separately** if the timestamp column does not retain it. When merely recording an event that occurred, ensure the database stores and retrieves the exact `Instant` without the application or driver applying a default time zone twice.

## 16. Complete Example 4 — Parsing, Formatting, Comparing Instants, and Clock

The file **`TemporalParsingDemo.java`** confirms that two `OffsetDateTime` values with different local times and offsets can still represent **the same `Instant`**, shows strict `LocalDate` parsing, and tests "today" independently of the real clock.

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class TemporalParsingDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        OffsetDateTime vietnam =
            OffsetDateTime.parse(
                "2026-11-06T09:00:00+07:00");

        OffsetDateTime tokyo =
            OffsetDateTime.parse(
                "2026-11-06T11:00:00+09:00");

        Instant expected =
            Instant.parse("2026-11-06T02:00:00Z");

        boolean sameInstant =
            vietnam.toInstant().equals(tokyo.toInstant());

        LocalDate invoiceDate =
            LocalDate.parse("2026-11-06",
                DateTimeFormatter.ISO_LOCAL_DATE);

        DateTimeFormatter vietnamese =
            DateTimeFormatter.ofPattern(
                "dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

        String formatted =
            invoiceDate.format(vietnamese);

        boolean invalidRejected = false;
        try {
            LocalDate.parse("31/02/2026", vietnamese);
        } catch (DateTimeParseException ex) {
            invalidRejected = true;
        }

        Clock fixed = Clock.fixed(
            expected,
            ZoneId.of("Asia/Ho_Chi_Minh"));

        LocalDate businessToday = LocalDate.now(fixed);

        check(sameInstant &&
              expected.equals(vietnam.toInstant()),
              "same moment");
        check("06/11/2026".equals(formatted),
              "format");
        check(invalidRejected, "strict date");
        check(businessToday.equals(
            LocalDate.of(2026, 11, 6)),
            "clock time zone");

        System.out.println("vietnam=" + vietnam);
        System.out.println("tokyo=" + tokyo);
        System.out.println("sameInstant=" + sameInstant);
        System.out.println("instant=" + expected);
        System.out.println("formatted=" + formatted);
        System.out.println(
            "invalidRejected=" + invalidRejected);
        System.out.println(
            "businessToday=" + businessToday);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 TemporalParsingDemo.java
java TemporalParsingDemo
```

Verified stdout:

```text
vietnam=2026-11-06T09:00+07:00
tokyo=2026-11-06T11:00+09:00
sameInstant=true
instant=2026-11-06T02:00:00Z
formatted=06/11/2026
invalidRejected=true
businessToday=2026-11-06
PASS
```

**Key points:**

1. Two `OffsetDateTime` values with different offsets can represent the exact same point in time. Use `toInstant().equals(...)` when checking **same point in time**, rather than comparing strings or `LocalDateTime`.
2. `DateTimeFormatter` decouples the data type from display representation. It is immutable and safely reusable across threads under the Java 8 contract.
3. `ResolverStyle.STRICT` rejects nonexistent dates like `31/02/2026`. Pattern `uuuu` with `STRICT` fits ISO proleptic years; do not treat default lenient/smart parsing as validation.
4. `Clock.fixed` keeps tests running on any day yielding a deterministic "today" in the business zone.

## 17. Clock: Making "Current Time" Logic Testable

To avoid writing logic tied directly to the host machine's clock:

```java
// Hard to test because output depends on execution time:
LocalDate today = LocalDate.now();
Instant now = Instant.now();
```

accept `Clock` from the caller:

```java
// Illustrates a method belonging to a service.
static boolean isPastDue(LocalDate dueDate, Clock clock) {
    return LocalDate.now(clock).isAfter(dueDate);
}
```

In application code:

```java
Clock clock = Clock.system(
    ZoneId.of("Asia/Ho_Chi_Minh"));
```

In unit tests:

```java
Clock clock = Clock.fixed(
    Instant.parse("2026-11-06T02:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh"));
```

Crucial distinction: `LocalDate.now(clock)` uses the **zone attached to the `Clock`** to derive the local date, whereas `Instant.now(clock)` returns the absolute instant. If business logic calls for "today at the branch", pass the branch's `Clock`/`ZoneId` rather than relying on the server's clock.

**Do not infer a customer's `ZoneId` from `ZoneId.systemDefault()`** if that is merely server configuration. The time zone source should come from the data contract, location profile, or an explicit user selection.

## 18. Tough Decisions: Keep Wall Time or Keep Instant?

### A Future Meeting

A user selects `"09:00 on Oct 30 in Berlin"`. There are two interpretations:

**A. Commitment to an exact absolute instant:** you resolved the appointment to an `Instant` and all participants must attend at that exact moment. Later, if time zone laws change, the displayed Berlin clock time might differ, yet the **`Instant` does not change**.

**B. Commitment to 09:00 local time:** the user wants the meeting when Berlin's clock reads `09:00` on that date, regardless of region rule updates. Then you must preserve **`LocalDateTime + ZoneId`** (plus DST policy), and may need to **recompute the `Instant`** when tzdb changes.

Some applications must store **both** along with a clear meaning and update policy. Do not discard the local time/`ZoneId` after calculating the `Instant` and still expect to recover the user's original intent.

### Product Expiration Date

"Membership card expires on Dec 31 in Hanoi" may be a **`LocalDate` with a business `ZoneId`**. When enforcing at runtime, you can take the `Instant` at the **start of the next day `01/01`** to form a half-open validity interval.

"Login session expires after 30 minutes" is not a `LocalDate`. Add `Duration.ofMinutes(30)` to the issuance `Instant`.

### Recurring Reminder Time

"Remind at 08:00 every day in Paris" is typically **`LocalTime + ZoneId + daily recurrence rule`**, not a single `Instant` (because each day produces a new `Instant`) and not a fixed `OffsetTime` year-round (because Paris changes offsets).

On DST gap/overlap days, decide whether to skip, reschedule, fire once, or fire twice. That is a **scheduler rule** requiring explicit design, not behavior automatically provided by `LocalTime`.

## 19. Choosing Types in a Domain Model: Field Design Examples

A system might have:

```java
// Illustrative signature model, not standalone Java classes.
class Order {
    LocalDate promisedDeliveryDate;
    Instant createdAt;
    Instant paidAt;
}

class Meeting {
    LocalDateTime requestedLocalStart;
    ZoneId locationZone;
    Instant resolvedStart;
    Duration reservedLength;
}

class PayrollCycle {
    YearMonth month;
    LocalDate payoutDate;
}

class OpeningHours {
    LocalTime opens;
    LocalTime closes;
    ZoneId branchZone;
}
```

The fields have distinct purposes:

- `Order`: `promisedDeliveryDate` is a calendar display date; `createdAt`/`paidAt` are real points in time.
- `Meeting`: `requestedLocalStart` stores wall-clock intent, `locationZone` stores regional rules, and `resolvedStart` is the instant after applying DST policy; define update rules so these fields do not contradict each other.
- `PayrollCycle`: `YearMonth` represents the payroll month; `payoutDate` is the actual payout date.
- `OpeningHours`: opening and closing times are `LocalTime`, zone is the branch's region; if closing crosses midnight, add a day-linking rule.

This is a **domain thinking pattern**, not a mandate that every entity have these exact fields. The fundamental rule is that **each field should carry information that actually exists in the domain**, without holding a fabricated date or time merely to fit a storage type.

## 20. Common Mistakes When Choosing the Wrong Type

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Using `Instant` for a birth date | Displaying in another time zone can shift the date | `LocalDate` |
| Using `LocalDateTime` for multi-region logs | Cannot tell when events occurred on the timeline | `Instant`, keeping display zone separately if needed |
| Storing an offset instead of a zone ID for future appointments | An offset carries no DST/historical rules | `ZoneId` and local appointment policy |
| Storing `ZonedDateTime` assuming time zone rules never change | Tzdb and local laws can update | Define which semantics to preserve; version/test |
| Using `Duration.ofDays(1)` for "same time tomorrow" | Can shift by 1 hour across DST | Calendar `plusDays(1)` or `Period` |
| Using `Period.ofDays(1)` for an exact 24-hour TTL | A calendar day can be 23 or 25 hours | `Duration.ofHours(24)` |
| Using `LocalDate` "day 01" as a monthly period | Invents a day meaning that does not exist | `YearMonth` |
| Using `LocalTime` to represent an event that happened | Lacks date/zone to determine an `Instant` | `Instant` or a contextualized type |
| Unconditionally calling `LocalDateTime.atZone(systemDefault)` | Server/CI differs from user time zone | Explicit `ZoneId` from the domain |
| Thinking `atZone` rejects every DST gap | The API can shift local time automatically | Check `getValidOffsets`, choose a policy |
| Thinking 02:30 in an overlap has only one `Instant` | There are two valid offsets | Determine earlier/later offset |
| Using `OffsetDateTime.equals` to ask "same Instant?" | Different local/offset values do not equal | Compare `toInstant` or `isEqual` per contract |
| Using milliseconds as seconds in an epoch | Timestamps skew wildly | Define and verify units |
| Building strings and concatenating to calculate dates | Fails on month lengths, leap days, and DST | `java.time` + `DateTimeFormatter` |
| Calling `now()` directly in unit tests | Tests depend on host clock/date | Inject `Clock.fixed` |
| Using non-strict parsing for validated inputs | Invalid dates can be normalized unexpectedly | `DateTimeFormatter` `STRICT` and tests |
| Assuming SQL `TIMESTAMP WITH TIME ZONE` keeps the region ID | Many DBs/drivers do not store region IDs | Verify mapping; store `ZoneId` separately if needed |
| Using `String` throughout the time domain | Loses type-safe operations and validation | Parse at boundaries; use specialized types |

## 21. Testing Matrix for Date-Time Logic

A solid test suite tests more than a single valid timestamp. Depending on business rules, verify:

| Test case | Why it is needed |
| --- | --- |
| Normal date in a simple region | Confirms the happy path |
| Feb 29 in leap and non-leap years | Birth dates, recurring schedules, validation handling |
| Month-end Jan 31 + one month | Day-clamping rules |
| Year rollover Dec 31 → Jan 01 | Year boundary |
| Local time before/after midnight | Overnight shifts and opening hours |
| DST gap in a transitioning region | Nonexistent local time |
| DST overlap in a transitioning region | Ambiguous local time |
| Two different offsets for the same `Instant` | Comparing events across regions |
| One `Instant` displayed in two `ZoneId`s | Local date may differ |
| Calendar day + 1 vs 24-hour duration | Avoids confusing `Period` and `Duration` |
| `Clock.fixed` with multiple time zones | Independent of host/CI clock |
| Valid ISO parsing and malformed strings | Boundary validation |
| Nonexistent date Feb 31 | `STRICT` parser |
| Epoch seconds vs milliseconds | Verifies unit contracts |
| Database read/write round-trip | Preserves offset, precision, and zone ID |
| Tzdb/runtime upgrade | Future appointments do not unexpectedly change semantics |

**Testing principle:** write expected values based on **business semantics** before using `java.time` as an oracle. For instance, "one calendar day" should be tested against **the same local time the next day**, not 86,400 seconds unless that is the actual requirement.

### Tests Independent of Current Time

Avoid:

```java
// Fragile around midnight or on CI with another time zone.
LocalDate expected = LocalDate.of(2026, 11, 6);
if (!LocalDate.now().equals(expected)) {
    throw new AssertionError();
}
```

Replace with a fixed `Clock` and business `ZoneId`. Fixed DST examples are also useful for checking logic, though when the time zone database updates in the future, distinguish **valid rule changes** from **code bugs**.

## 22. Applied Exercises

**Exercise 1 — Birth Date and Registration Time**

A user profile has birth date `06/11/2000` and account creation time `2026-11-06T02:30:00Z`. Which types should the two fields have?

**Answer:** birth date is `LocalDate`; account creation time is `Instant`. Birth dates do not change when users travel across time zones; `Instant` can be displayed in the user's region.

**Exercise 2 — Branch Opening Hours**

A Paris branch opens at 09:00 every day, even after summer clock changes. Is storing `OffsetTime.of(9,0,+01:00)` enough?

**Answer:** no. A fixed offset contains no regional rules; use `LocalTime.of(9,0)` together with `ZoneId.of("Europe/Paris")`, plus operating-day calendars and DST policy.

**Exercise 3 — Paid Transaction**

A backend receives timestamp `2026-11-06T09:00:00+07:00` and needs to order payments across multiple regions. What should it normalize to?

**Answer:** convert to `Instant` to compare actual points in time; store the original offset/`ZoneId` separately if needed for display or source reporting.

**Exercise 4 — Payroll Period**

The requirement specifies only `"payroll month 11/2026"`. Should you store `LocalDate.of(2026,11,1)`?

**Answer:** `YearMonth.of(2026,11)` expresses it more accurately without inventing a fake day 1. If a payout date is needed, store a separate `LocalDate` or apply a conversion rule at execution time.

**Exercise 5 — 24-Hour Token vs Next-Day Meeting**

A token expires exactly 24 hours after creation; a meeting must occur at the same local time on the following day. Should both use the same addition operation?

**Answer:** no. The token uses `Instant.plus(Duration.ofHours(24))`; the region-bound meeting uses calendar addition `ZonedDateTime.plusDays(1)` with appropriate DST rules.

**Exercise 6 — Determining Time During an Overlap**

A user selects `02:30` on `25/10/2026` in Berlin. Is storing `LocalDateTime` alone enough to determine an `Instant`?

**Answer:** no. There are two valid offsets, producing two `Instant`s one hour apart. You need `ZoneId` and an offset selection policy, or prompt the user to choose the earlier/later occurrence explicitly.

**Exercise 7 — End-of-Day Deadline**

How should `"the application expires after 06/11/2026 in Hanoi"` be checked?

**Hint:** represent the due date as `LocalDate`. If the expiration threshold is the start of `07/11/2026` in Hanoi, convert `dueDate.plusDays(1).atStartOfDay(zone).toInstant()`, then compare `Instant` against the current moment. Avoid `"23:59:59.999"` tricks that depend on precision.

**Exercise 8 — Multiple Servers in Different Time Zones**

A booking service receives a `LocalDateTime` and uses `ZoneId.systemDefault()` to compute an `Instant`. Why can the same request yield different results on two servers?

**Answer:** because the servers' default time zones may differ. Obtain `ZoneId` from the business/branch contract or an explicit input field rather than relying on hidden runtime configuration.

## 23. Self-Check Questions

**1. Can `LocalDateTime` compare two events in two different time zones to see which occurred first?**  
Not enough information. Each local time must be resolved with the proper `ZoneId`/offset first, then compare the `Instant`s.

**2. Why is `OffsetDateTime` not synonymous with `ZonedDateTime`?**  
`OffsetDateTime` has a fixed offset; `ZonedDateTime` has a region identity and time zone rules, including DST.

**3. Is a calendar day always 24 hours long?**  
No. In DST regions, a day can be shorter or longer than 24 hours; `Duration.ofDays(1)` is still always 24 hours.

**4. What advantage does `YearMonth` have over a `LocalDate` set to day 1?**  
It preserves the exact level of real information: only month and year, avoiding fabricating non-domain day semantics.

**5. Does `Instant` remember the user's location or time zone?**  
No. If regional context is needed, store `ZoneId`/offset or appropriate domain information separately.

**6. Can `02:30` local time during a DST overlap be resolved with only a `ZoneId` without choosing an offset?**  
Java provides a default, though the domain may require explicitly selecting between the two occurrences; `ZoneId + LocalDateTime` can be ambiguous.

**7. For a birth date on `29/02`, what rule is needed for non-leap years?**  
A business decision is required for anniversaries or age thresholds; the Java type does not impose a single policy for all systems.

**8. Why does `Clock.fixed` make unit tests more reliable?**  
Because "now/today" is pinned to a fixed `Instant` and `ZoneId`, independent of when or where tests execute.

**9. Should you store a `ZoneId` as an offset like `+07:00` for future appointments in a DST region?**  
No, if civil wall-clock rules of the region must be followed; an offset does not carry future transitions.

**10. What types should be used for "exactly 90 minutes" and "add one month"?**  
90 minutes is a `Duration`; one calendar month is a `Period` or a calendar operation like `plusMonths`.

## Official Reference Documentation

- [Java SE 8 — java.time](https://docs.oracle.com/javase/8/docs/api/java/time/package-summary.html): overview of the immutable date-time model and domain types.
- [Java SE 8 — LocalDate](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDate.html), [LocalTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalTime.html), [LocalDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDateTime.html): calendar types carrying no time zone information.
- [Java SE 8 — Instant](https://docs.oracle.com/javase/8/docs/api/java/time/Instant.html): point on the timeline.
- [Java SE 8 — OffsetDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/OffsetDateTime.html), [ZonedDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/ZonedDateTime.html): offset and region rules.
- [Java SE 8 — YearMonth](https://docs.oracle.com/javase/8/docs/api/java/time/YearMonth.html), [MonthDay](https://docs.oracle.com/javase/8/docs/api/java/time/MonthDay.html), [Year](https://docs.oracle.com/javase/8/docs/api/java/time/Year.html): varying levels of calendar granularity.
- [Java SE 8 — Duration](https://docs.oracle.com/javase/8/docs/api/java/time/Duration.html), [Period](https://docs.oracle.com/javase/8/docs/api/java/time/Period.html): actual duration and year-month-day calendar amount.
- [Java SE 8 — ZoneId](https://docs.oracle.com/javase/8/docs/api/java/time/ZoneId.html), [ZoneRules](https://docs.oracle.com/javase/8/docs/api/java/time/zone/ZoneRules.html): zones, gaps/overlaps, and valid offsets.
- [Java SE 8 — Clock](https://docs.oracle.com/javase/8/docs/api/java/time/Clock.html): testable time source.
- [Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): parsing/formatting and resolver rules.

**Key takeaway:** do not ask "does this data display a date and time?"—ask **"what are the user and system committing to?"**. Choose `LocalDate` for calendar dates, `LocalTime` for time of day, `LocalDateTime` for unresolved date-times, `Instant` for absolute points in time, `OffsetDateTime` for timestamps with offsets, `ZonedDateTime`/`ZoneId` when region rules are needed, `YearMonth`/`MonthDay` when calendar granularity fits, and distinguish `Duration` from `Period`. Testing DST, month rules, time zones, and `Clock` ensures these decisions retain accurate business meaning in practice.
