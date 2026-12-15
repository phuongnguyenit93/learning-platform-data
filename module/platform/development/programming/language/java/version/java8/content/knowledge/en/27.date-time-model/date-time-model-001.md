# JSR 310 and the `java.time` Type System: The Modern Date-Time Model in Java

## 1. Why Must You Understand the **Type Model** Before Computing Dates and Times?

**JSR 310** (*Date and Time API*) is the specification that introduced the modern date and time API into Java 8 under the `java.time` package and its subpackages. These classes **remain the primary choice in Java today**. They model several distinct concepts: **calendar dates**, **wall-clock times**, **unique instants on the timeline**, **UTC offsets**, **time zones with historical rules**, **physical durations**, and **calendar-based periods**.

A common design mistake is using a single type for everything: for example, storing `LocalDateTime` for a payment timestamp, using `Instant` for a date of birth, or using `Duration.ofDays(1)` to advance "one calendar day" across a daylight saving time transition. Such expressions may compile, yet **fail to represent the business domain accurately**.

Always ask:

1. Does the data represent only a **date** (birth date, due date) or both a **date and time**?
2. Do you need a **unique instant** or only a local time not yet bound to a time zone?
3. Do you need to preserve the **time zone region** (e.g., `Asia/Ho_Chi_Minh`, `America/New_York`) or only an **offset** (e.g., `+07:00`)?
4. Does "add one day" mean **the next calendar day** or **exactly 24 elapsed hours**?
5. When parsing, displaying, persisting to a database, calling an API, or writing tests, which time zone and calendar information must be preserved?

This lesson progresses from the type system to conversions, arithmetic, DST, formatting/parsing, and API design. All runnable examples use **JDK 17+** for convenient testing; the core concepts of JSR 310—`LocalDate`, `Instant`, `ZonedDateTime`, `Duration`, `Period`, `Clock`, and `DateTimeFormatter`—have been available since **Java 8**. The focus is on APIs that **remain applicable**, rather than memorizing legacy practices.

## 2. Three Classification Axes: Calendar, Timeline, and Time Zone Context

Think of these separate questions:

**A. Are you referring to a date/time on a wall clock or a moment on the timeline?**

- `2024-02-29`: a **calendar date**, without a time of day.
- `09:45:30`: a **time of day**, without a date.
- `2024-02-29T09:45:30`: a **wall-clock** date and time, without knowing where.
- `2024-02-29T02:45:30Z`: a **unique instant**, identified on the UTC timeline.
- `2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]`: one representation of **that instant** in a specific time zone.

**B. If you have a local date and time, is it clear how to convert it to UTC?**

`LocalDateTime` **has no** offset or zone; the same `2024-02-29T09:45` in Hanoi and New York normally denotes different instants. `OffsetDateTime` attaches a specific offset, so an instant can be derived from it. `ZonedDateTime` attaches a `ZoneId` to select the offset according to the rules in effect for that corresponding date and time.

**C. Are you measuring physical duration or calendar intervals?**

`Duration.ofHours(24)` is exactly 86,400 seconds; `Period.ofDays(1)` is **one calendar day**. If a time zone adjusts for daylight saving time (DST), applying these two operations to a `ZonedDateTime` can end at **two different local times**.

There is no single "DateTime" class that solves every axis; **having multiple types is intentional in JSR 310**, making semantic differences explicit right in the API.

## 3. Quick Reference Table of Core Types in `java.time`

| Type | What information does it hold? | Has zone/offset? | Suitable use cases |
| --- | --- | --- | --- |
| `LocalDate` | Year-month-day in the ISO calendar | No | Birth dates, holidays, due dates |
| `LocalTime` | Hour-minute-second-nanosecond of day | No | Opening hours, wall-clock time without a date |
| `LocalDateTime` | Local date + time | No | Appointment "09:00 on day X" before a zone is determined |
| `Instant` | Unique point on the timeline, seconds/nanos from UTC epoch | Does not retain time zone region | Event times, logs, record creation timestamps |
| `OffsetDateTime` | Local date-time + a `ZoneOffset` | Has offset, no region rules | APIs passing date-time with `+07:00` |
| `ZonedDateTime` | Date-time + `ZoneId` + resolved offset | Has region/rules and offset | Appointments in a specific time zone, DST |
| `OffsetTime` | Time of day + offset | Has offset, no date | Local time of day with offset in protocols |
| `ZoneId` | Time zone/offset identifier | Is the zone information itself | `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| `ZoneOffset` | Fixed offset from UTC | Offset only | `Z`, `+07:00`, `-05:00` |
| `Duration` | Time-based amount in seconds and nanoseconds | No | Timeouts, execution duration, elapsed time |
| `Period` | Calendar amount in years, months, days | No | Adding months, tenure, billing cycles |
| `Year` | Standalone year | No | Statistical year key |
| `YearMonth` | Year and month | No | Payroll period, accounting period |
| `MonthDay` | Month and day, without year | No | Recurring birthdays (needs a rule for Feb 29) |
| `Month` / `DayOfWeek` | Month or day-of-week enum | No | Calendar rules, displaying month/day names |
| `Clock` | Source for "current time" with a zone | Has the clock's zone | Fixing time in tests, time injection |
| `DateTimeFormatter` | Immutable formatter/parser | Can format zone info if the type supports it | ISO 8601 interchange and locale-aware display |

Most of the classes above use the **ISO-8601** calendar based on the *proleptic Gregorian* calendar system. Note that historical or national calendar data may require different modeling; `java.time.chrono` serves intentional non-ISO calendars, rather than being the default for every business domain.

**`OffsetTime` does not identify an Instant**, because it lacks a **date**. Conversely, `OffsetDateTime` has date + time + offset and therefore determines an instant. `LocalDate` and `YearMonth` likewise do not produce a timestamp on their own without choosing a time of day and zone.

## 4. Packages That Form the JSR 310 Architecture

- **`java.time`:** the primary classes such as `LocalDate`, `Instant`, `ZonedDateTime`, `Duration`, `Period`, `ZoneId`, and `Clock`.
- **`java.time.format`:** `DateTimeFormatter`, `DateTimeFormatterBuilder`, `ResolverStyle`, and `DateTimeParseException` for parsing/formatting and controlling strictness.
- **`java.time.temporal`:** low-level interfaces and tools `Temporal`, `TemporalAccessor`, `TemporalField`, `TemporalUnit`, and `TemporalAmount`; utilities `ChronoUnit`, `ChronoField`, `TemporalAdjusters`, and `WeekFields`.
- **`java.time.zone`:** `ZoneRules`, `ZoneOffsetTransition`, and `ZoneRulesProvider`; where offset/DST rules associated with a time zone region are resolved.
- **`java.time.chrono`:** non-ISO calendar systems via `Chronology` and corresponding classes; used when the domain genuinely requires them.

This is not a type hierarchy meant for arbitrary subclassing of every class. The core types are **immutable, thread-safe, and value-based** by API contract; operations like `plusDays`, `withMonth`, and `atZone` typically **return a new object** rather than mutating the old one. Do not rely on identity comparison `==`, identity hash codes, or `synchronized` on value-based objects.

Each class represents only the properties that are meaningful for it: `LocalDate.getHour()` does not exist; `Instant.getDayOfMonth()` has no meaning independent of a zone. To obtain a local calendar date from an `Instant`, you must first **choose a `ZoneId`**.

## 5. Immutability and Type-Safe Construction

Modern factories such as `of`, `parse`, `now`, and `from` create properly typed objects and validate value ranges. `LocalDate.of(2023, 2, 29)` throws `DateTimeException` because 2023 is not a leap year; it does not construct an "invalid date" and silently adjust it in all cases.

```java
LocalDate date = LocalDate.of(2024, 2, 29);
LocalDate next = date.plusDays(1);

// date is still 2024-02-29
// next is 2024-03-01
```

These types support method chaining:
- `LocalDateTime.of(date, time)` combines a date and time **without a zone**.
- `localDateTime.atZone(zone)` resolves a local date-time to a specific time zone region; DST rules may apply.
- `zonedDateTime.toInstant()` projects onto the timeline; `toLocalDateTime()` extracts only the wall-clock fields and **drops zone information**.
- `Instant.atZone(zone)` represents the same moment in the chosen zone.

**Do not convert between classes by parsing a `toString()` string** unless there is an explicit format contract. Java already provides type-safe conversion methods such as `toInstant`, `atZone`, `toLocalDate`, and factories like `ofInstant`/`from`.

## 6. Complete Example: Value Types on the Same Date

Create the file `CoreTypesDemo.java`:

```java
import java.time.*;
import java.time.temporal.TemporalAdjusters;

public class CoreTypesDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 29);
        LocalTime time = LocalTime.of(9, 45, 30);
        LocalDateTime local = LocalDateTime.of(date, time);

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        ZonedDateTime zoned = local.atZone(zone);

        System.out.println("date = " + date);
        System.out.println("time = " + time);
        System.out.println("local = " + local);
        System.out.println("zoned = " + zoned);
        System.out.println("offset = " + zoned.toOffsetDateTime());
        System.out.println("instant = " + zoned.toInstant());

        System.out.println("yearMonth days = " +
                YearMonth.of(2024, 2).lengthOfMonth());
        System.out.println("monthDay = " + MonthDay.from(date));
        System.out.println("weekday = " + date.getDayOfWeek());
        System.out.println("next Monday = " +
                date.with(TemporalAdjusters.next(DayOfWeek.MONDAY)));
        System.out.println("unchanged original = " + date);
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 CoreTypesDemo.java
java CoreTypesDemo
```

Verified output:

```text
date = 2024-02-29
time = 09:45:30
local = 2024-02-29T09:45:30
zoned = 2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]
offset = 2024-02-29T09:45:30+07:00
instant = 2024-02-29T02:45:30Z
yearMonth days = 29
monthDay = --02-29
weekday = THURSDAY
next Monday = 2024-03-04
unchanged original = 2024-02-29
```

Reading the output:
- `LocalDateTime` records only `2024-02-29T09:45:30`, without asserting whether it is Hanoi time or New York time.
- When `Asia/Ho_Chi_Minh` is attached, the offset in effect on the chosen date is `+07:00`. Converting to UTC gives `02:45:30Z`.
- `OffsetDateTime` prints the date-time and `+07:00` without retaining the region `[Asia/Ho_Chi_Minh]`; `ZonedDateTime` retains the region ID.
- `YearMonth.of(2024,2).lengthOfMonth()` is 29 because it is a leap year. `MonthDay` formats as `--MM-dd`, **without implicitly including a year**.
- `date.with(TemporalAdjusters.next(MONDAY))` returns the following Monday. `date` remains immutable.

These are fixed points in time, so stdout does not depend on the machine's default time zone.

## 7. `Instant`, UTC, Epoch, and the Concept of "The Same Point in Time"

`Instant` expresses **a point on the timeline** based on epoch time (origin `1970-01-01T00:00:00Z`). It stores nanosecond precision via seconds and nanosecond components; **this does not mean the system clock is always accurate to one nanosecond**.

`Instant.parse("2024-01-01T00:00:00Z")` and `Instant.ofEpochMilli(1704067200000L)` describe the same instant. The `Z` notation in ISO-8601 indicates UTC/zero offset.

Distinctions to keep in mind:
- **Epoch seconds vs epoch milliseconds:** `Instant.ofEpochSecond(s)` takes **seconds**, while `Instant.ofEpochMilli(ms)` takes **milliseconds**. Mixing up the units can shift the timestamp by decades or millennia, or exceed the valid range.
- **Timeline vs wall clock:** `Instant` does not store which time zone a user is in. Choose a `ZoneId` when displaying it.
- **UTC offset vs timezone region:** `+07:00` is a fixed offset; `Asia/Ho_Chi_Minh` is an ID with regional rules over time.
- **Same instant, multiple representations:** `2024-01-01T00:00Z[UTC]` and `2024-01-01T07:00+07:00[Asia/Ho_Chi_Minh]` are the same moment.
- **LocalDateTime is not an Instant:** you cannot derive a unique instant from `LocalDateTime` alone without an offset/zone and a policy for resolving overlaps/gaps.

For audit or event timestamps, `Instant` is usually the clear choice. However, for a birthday such as "February 29" or opening hours "09:00", `Instant` unnecessarily forces picking a specific year or zone.

## 8. `ZoneId`, `ZoneOffset`, and Differences Between OffsetDateTime and ZonedDateTime

**`ZoneOffset`** describes a concrete offset from UTC: `Z`, `+07:00`, `-05:00`. It does not contain rules stating "which date switches to daylight saving time."

**`ZoneId`** can be a region such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, `America/New_York`, or an offset ID. A region is backed by **`ZoneRules`**, which describe the effective offset at any given point in time, including historical and regulatory changes.

**`OffsetDateTime`** suffices to derive an instant because it has date/time and offset. However, storing only `2024-01-01T09:00+07:00` **does not tell you which region the appointment belongs to**, nor whether that region's offset might change on future dates.

**`ZonedDateTime`** holds the zoned date-time along with its resolved offset, making it suitable when an appointment is tied to a region such as `America/New_York` and needs that specific date's zone rules applied.

Two zone-conversion methods that are easily confused:
- `withZoneSameInstant(targetZone)`: **preserves the moment**, changing the local time to match the target zone.
- `withZoneSameLocal(targetZone)`: attempts to **preserve the local wall-clock time** in the new zone; the instant usually **changes** (and during a DST gap/overlap the time may be adjusted).

### Data Storage Rules

If a system manages a recurring appointment "09:00 every day in Paris", it must store both **LocalTime**, recurrence rules, and `Europe/Paris`; it should not store only the offset `+01:00` because Paris also uses `+02:00` at certain times of the year. If the system records "when a transaction occurred", an `Instant` is the primary data and the zone may be merely display metadata.

**Do not infer a zone from an offset alone**: multiple regions can share `+07:00` at a given point in time.

## 9. Complete Example: Preserving the Instant vs Preserving the Wall Clock

Create the file `TimeZoneDemo.java`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimeZoneDemo {
    public static void main(String[] args) {
        Instant moment = Instant.parse("2024-01-01T00:00:00Z");
        ZonedDateTime utc = moment.atZone(ZoneId.of("UTC"));
        ZonedDateTime hcm = utc.withZoneSameInstant(
                ZoneId.of("Asia/Ho_Chi_Minh"));

        ZonedDateTime changed = hcm.withZoneSameLocal(
                ZoneId.of("UTC"));

        System.out.println("instant = " + moment);
        System.out.println("UTC = " + utc);
        System.out.println("HCM = " + hcm);
        System.out.println("same instant = " +
                moment.equals(hcm.toInstant()));
        System.out.println("same local changed instant = " +
                !changed.toInstant().equals(hcm.toInstant()));
        System.out.println("same local result = " + changed);
        System.out.println("epoch milliseconds = " +
                moment.toEpochMilli());
    }
}
```

```bash
javac -encoding UTF-8 TimeZoneDemo.java
java TimeZoneDemo
```

```text
instant = 2024-01-01T00:00:00Z
UTC = 2024-01-01T00:00Z[UTC]
HCM = 2024-01-01T07:00+07:00[Asia/Ho_Chi_Minh]
same instant = true
same local changed instant = true
same local result = 2024-01-01T07:00Z[UTC]
epoch milliseconds = 1704067200000
```

In the `UTC` and `HCM` lines, the wall clocks differ, yet `toInstant()` is identical. `withZoneSameLocal(UTC)` keeps the digits `07:00`, turning the new instant into `07:00Z`, which **differs** from the original instant `00:00Z`. Do not use the two methods interchangeably.

## 10. DST: Gap, Overlap, and Why LocalDateTime Is Not Enough

In a region that observes DST, time zone rules can produce three states for a `LocalDateTime`:

| Situation | Valid offsets | Meaning |
| --- | --- | --- |
| Normal | **1** | The local date-time identifies a single offset |
| **Gap** (clocks spring forward) | **0** | Certain local times **never occur** |
| **Overlap** (clocks fall back) | **2** | A local time occurs **twice**, denoting two distinct instants |

Examples fixed to the `America/New_York` region in 2024:
- On **2024-03-10**, `02:30` falls in the DST transition **gap**. `LocalDateTime.of(2024,3,10,2,30).atZone(zone)` will **adjust forward** to `03:30-04:00` under the standard resolution mechanism.
- On **2024-11-03**, `01:30` is in an **overlap**: it can be `01:30-04:00` or `01:30-05:00`, corresponding to two instants one hour apart.
- `withEarlierOffsetAtOverlap()` and `withLaterOffsetAtOverlap()` are used to select a specific offset during an overlap.
- If the business domain does not accept automatic adjustment during a gap, check `zone.getRules().getValidOffsets(localDateTime)` or use a strict resolution API such as `ZonedDateTime.ofStrict(...)` with a valid offset.

**Do not assume every region observes DST** or apply today's offset to a past or future date. Time zone rules are data that can change by legislation and the runtime's TZDB version; future scheduled dates/times require an explicit update policy.

## 11. A Calendar Day Is **Not Always** 24 Hours on the Timeline

With `ZonedDateTime`, adding **days/months/years** operates with **local calendar** semantics, whereas adding **hours/minutes/seconds** corresponds to **actual elapsed time** on the timeline. For example, on a DST transition day:
- `zdt.plusDays(1)` preserves the **local time** where possible, though elapsed time may be 23 or 25 hours.
- `zdt.plusHours(24)` always adds **24 actual hours**, though the resulting local time may change.
- `Duration.ofDays(1)` is 86,400 seconds, **not tomorrow on the calendar**.
- `Period.ofDays(1)` models adding one calendar day on an appropriate date type.

For a requirement like "deadline at the same local time tomorrow", use **calendar-based** operations and a region zone; for "timeout of exactly 24 hours", use `Duration.ofHours(24)`. Avoid hardcoding `24*60*60*1000` and assuming it means "one day" in every system.

## 12. Complete Example: DST and Checking Valid Offsets

Create the file `DstDemo.java`:

```java
import java.time.*;

public class DstDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");

        ZonedDateTime base = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0, zone);
        ZonedDateTime day = base.plusDays(1);
        ZonedDateTime hours = base.plusHours(24);

        System.out.println("base = " + base);
        System.out.println("plus one day = " + day);
        System.out.println("plus 24 hours = " + hours);
        System.out.println("elapsed day hours = " +
                Duration.between(
                        base.toInstant(), day.toInstant()).toHours());

        LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
        System.out.println("gap valid offsets = " +
                zone.getRules().getValidOffsets(gap).size());
        System.out.println("gap resolved = " + gap.atZone(zone));

        LocalDateTime overlap = LocalDateTime.of(
                2024, 11, 3, 1, 30);
        ZonedDateTime earlier = overlap.atZone(zone);
        ZonedDateTime later = earlier.withLaterOffsetAtOverlap();

        System.out.println("overlap valid offsets = " +
                zone.getRules().getValidOffsets(overlap).size());
        System.out.println("overlap earlier = " + earlier);
        System.out.println("overlap later = " + later);
        System.out.println("overlap elapsed minutes = " +
                Duration.between(
                        earlier.toInstant(), later.toInstant()).toMinutes());
    }
}
```

```bash
javac -encoding UTF-8 DstDemo.java
java DstDemo
```

```text
base = 2024-03-09T12:00-05:00[America/New_York]
plus one day = 2024-03-10T12:00-04:00[America/New_York]
plus 24 hours = 2024-03-10T13:00-04:00[America/New_York]
elapsed day hours = 23
gap valid offsets = 0
gap resolved = 2024-03-10T03:30-04:00[America/New_York]
overlap valid offsets = 2
overlap earlier = 2024-11-03T01:30-04:00[America/New_York]
overlap later = 2024-11-03T01:30-05:00[America/New_York]
overlap elapsed minutes = 60
```

The output has been verified on the JDK against New York region rules for the 2024 dates. **The output includes regional offsets**, so production tests must use an up-to-date JDK TZDB and account for the fact that government-regulated zone data may change in the future.

A `LocalDateTime` can still be constructed by itself as `2024-03-10T02:30`; only when attaching a region and querying offsets do you discover that this time never occurs in New York. A well-designed scheduler must decide whether to **shift the time**, **reject it**, or **prompt the user to choose** on a gap/overlap.

## 13. `Duration` and `Period`: Two Measurements with Different Units

`Duration` represents an amount of time in **seconds and nanoseconds**, typically suitable for measuring elapsed time, timeouts, delays, token expiry, or the interval between two instants. `Duration.between(startInstant, endInstant)` returns a `Duration` that can be positive, negative, or zero depending on the order.

`Period` represents a **year-month-day** distance, typically used with `LocalDate`, such as advancing a monthly billing cycle or calculating calendar differences. Since months have 28/29/30/31 days, `Period.ofMonths(1)` **has no fixed length in seconds**.

| Requirement | Type/operation | Unit preserved |
| --- | --- | --- |
| 90-second timeout | `Duration.ofSeconds(90)` | 90 actual seconds |
| How much time has elapsed | `Duration.between(t1, t2)`, where t1/t2 are Instants | Seconds/nanos |
| Next calendar day | `LocalDate.plusDays(1)` | One calendar day |
| Add one calendar month | `LocalDate.plusMonths(1)` or `Period.ofMonths(1)` | One calendar month, with end-of-month rules |
| Years/months/days between two dates | `Period.between(date1, date2)` | Calendar components |
| Count calendar days between two LocalDates | `ChronoUnit.DAYS.between(d1, d2)` | Number of calendar days |
| Hours between two instants | `Duration.between(t1,t2).toHours()` | Elapsed hours |

**Do not use `Period.between` for two Instants**; the signature `Period.between(LocalDate, LocalDate)` is tied to calendar dates. Similarly, `Duration.between` requires temporals with compatible time units; `LocalDate` has no time-of-day field and therefore cannot represent elapsed seconds on its own.

### Adding Months and End-of-Month Handling

`LocalDate.of(2024,1,31).plusMonths(1)` returns `2024-02-29`, rather than throwing an error because "Feb 31" is invalid. Java applies a rule that clamps the day to the **last valid day of the resulting month**. This still needs business confirmation: billing rules for "the 31st of every month" may follow different policies (such as the last business day of the month).

### `Period.between` May Not Simply Be a Day Count

`Period.between(2024-01-31, 2024-03-01)` yields `P1M1D`, not `P30D` or a single number of days. If you want the actual number of calendar days between two LocalDates, use `ChronoUnit.DAYS.between` or `start.until(end, ChronoUnit.DAYS)`.

## 14. Complete Example: Period, Duration, Leap Days, and Week-Based Year

Create the file `ArithmeticDemo.java`:

```java
import java.time.*;
import java.time.temporal.WeekFields;

public class ArithmeticDemo {
    public static void main(String[] args) {
        LocalDate jan = LocalDate.of(2024, 1, 31);
        LocalDate feb = jan.plusMonths(1);

        System.out.println("jan = " + jan);
        System.out.println("plus one month = " + feb);
        System.out.println("period = " +
                Period.between(jan, LocalDate.of(2024, 3, 1)));

        System.out.println("duration = " +
                Duration.between(
                        Instant.parse("2024-01-01T00:00:00Z"),
                        Instant.parse("2024-01-01T01:30:00Z")));

        System.out.println("weekday = " + jan.getDayOfWeek());
        System.out.println("week year = " +
                LocalDate.of(2019, 12, 30)
                        .get(WeekFields.ISO.weekBasedYear()));
        System.out.println("calendar year = " +
                LocalDate.of(2019, 12, 30).getYear());

        try {
            LocalDate.of(2023, 2, 29);
        } catch (DateTimeException ex) {
            System.out.println("invalid date = DateTimeException");
        }
    }
}
```

```bash
javac -encoding UTF-8 ArithmeticDemo.java
java ArithmeticDemo
```

```text
jan = 2024-01-31
plus one month = 2024-02-29
period = P1M1D
duration = PT1H30M
weekday = WEDNESDAY
week year = 2020
calendar year = 2019
invalid date = DateTimeException
```

`Period` prints in ISO format as `P1M1D` (1 month, 1 day), while `Duration` prints `PT1H30M` (1 hour, 30 minutes). These are **two different measurements**.

The case `2019-12-30` is in **calendar year 2019** but **ISO week-based year 2020**: an important lesson when writing weekly reports and formatting dates. Do not use week numbers or week-based-year in place of the calendar year when the domain does not intend it.

## 15. `DateTimeFormatter`: String Representation Is the Outermost Layer

`DateTimeFormatter` is an **immutable and thread-safe** class for formatting and parsing. Prefer standard ISO formatters such as `DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_INSTANT`, `ISO_OFFSET_DATE_TIME`, and `ISO_ZONED_DATE_TIME` for system-to-system communication, or use an explicit pattern and locale when formatting for users.

Remember: **formatting cannot supply data that the type does not hold**. A `LocalDateTime` carries no offset/zone; changing the pattern alone cannot turn it into a well-defined instant. To format an instant in Vietnam time, convert via `instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))` or use a formatter with an intentionally configured zone.

### Easily Confused Patterns

| Pattern | Meaning | Notes |
| --- | --- | --- |
| `uuuu` | Proleptic ISO year | Suitable for strict parsing |
| `yyyy` | Year-of-era | Not completely identical to `uuuu`; with STRICT parsing missing an era can behave differently |
| `YYYY` | **Week-based-year** | Not the calendar year; error-prone around year boundaries |
| `MM` | Month-of-year | Two `M`s format a two-digit month |
| `mm` | **Minute** | Not month |
| `dd` | Day-of-month | Distinct from `DD`, which is day-of-year |
| `HH` | Hour 0–23 | Distinct from `hh`, which is hour 1–12 needing AM/PM context |
| `X` / `XXX` | ISO offset | Format depends on the number of pattern letters |
| `VV` | Zone ID | Useful only when the data has a zone ID |
| `SSS` | Fraction-of-second in milliseconds | Does not prove the clock has millisecond accuracy |

Do not use `YYYY-MM-dd` to represent an ordinary calendar date. `YYYY` is the week-based-year, which can belong to a different year as early as late December; week semantics and locale also affect how the week-based year is defined.

### Strict Parsing and Invalid Data

`DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT).withResolverStyle(ResolverStyle.STRICT)` lets you parse UI-formatted dates and **reject invalid dates** such as 31/02. The `uuuu` pattern is particularly useful for strict ISO date parsing. If a system allows normalizing bad inputs like "32/1 into the start of next month", define an explicit policy rather than silently accepting them as valid input.

`LocalDate.parse(...)`, `Instant.parse(...)`, and `ZonedDateTime.parse(...)` return the appropriate type or throw `DateTimeParseException` when a string cannot be parsed. Do not use `LocalDateTime.parse(...)` on an ISO string containing a zone and assume the zone was preserved.

## 16. `Clock`: Obtaining Current Time Properly and Writing Reproducible Tests

`LocalDate.now()`, `Instant.now()`, and `ZonedDateTime.now()` are convenient in application code, but if business logic queries the system clock directly, tests can become dependent on execution time and default time zone.

`Clock` allows **injecting the time source** into a service:

```java
class DeadlineService {
    private final Clock clock;

    DeadlineService(Clock clock) {
        this.clock = clock;
    }

    LocalDate today() {
        return LocalDate.now(clock);
    }

    Instant currentInstant() {
        return Instant.now(clock);
    }
}
```

The illustration assumes `import java.time.*;`. In production you can pass `Clock.systemUTC()` or `Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"))` as needed. In tests, use `Clock.fixed(Instant.parse("...Z"), zone)` to **freeze** time. `Clock.offset` can create a clock shifted by a duration, and `Clock.tick` creates a clock ticking in intervals when genuinely needed.

**Do not rely on `ZoneId.systemDefault()` in tests requiring deterministic output**. The default zone depends on environment configuration. For multi-region backends, passing an explicit `ZoneId` per user/tenant/domain prevents discrepancies across machines.

Note: `Clock.fixed` is solely for tests or defining a simulated "current time"; it should not be used as an application's real-time clock. When measuring short execution durations, monotonic measurement mechanisms such as `System.nanoTime()` for elapsed time within the same process are generally more appropriate than subtracting two wall-clock times (since the system clock can be adjusted).

## 17. Complete Example: STRICT Formatter, Clock.fixed, and ISO Conversions

Create the file `FormatClockDemo.java`:

```java
import java.time.*;
import java.time.format.*;
import java.util.Date;
import java.util.Locale;

public class FormatClockDemo {
    public static void main(String[] args) {
        DateTimeFormatter format =
                DateTimeFormatter.ofPattern(
                        "dd/MM/uuuu", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);

        LocalDate date = LocalDate.of(2024, 2, 29);
        System.out.println("formatted = " + format.format(date));
        System.out.println("parsed = " +
                LocalDate.parse("29/02/2024", format));

        try {
            LocalDate.parse("31/02/2024", format);
        } catch (DateTimeParseException ex) {
            System.out.println("bad parse = DateTimeParseException");
        }

        Clock fixed = Clock.fixed(
                Instant.parse("2024-08-15T10:30:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println("fixed instant = " + Instant.now(fixed));
        System.out.println("fixed local date = " + LocalDate.now(fixed));
        System.out.println("fixed local time = " + LocalTime.now(fixed));
        System.out.println("fixed zoned = " + ZonedDateTime.now(fixed));

        Instant reference = Instant.parse("2024-08-15T03:30:00Z");
        System.out.println("offset parsed instant = " +
                OffsetDateTime.parse(
                        "2024-08-15T10:30:00+07:00").toInstant());
        System.out.println("epoch = " + reference.toEpochMilli());
        System.out.println("date bridge = " +
                Date.from(reference).toInstant());
    }
}
```

```bash
javac -encoding UTF-8 FormatClockDemo.java
java FormatClockDemo
```

```text
formatted = 29/02/2024
parsed = 2024-02-29
bad parse = DateTimeParseException
fixed instant = 2024-08-15T10:30:00Z
fixed local date = 2024-08-15
fixed local time = 17:30
fixed zoned = 2024-08-15T17:30+07:00[Asia/Ho_Chi_Minh]
offset parsed instant = 2024-08-15T03:30:00Z
epoch = 1723692600000
date bridge = 2024-08-15T03:30:00Z
```

Explanation:
- The pattern uses `uuuu` to parse the year of the date in the proleptic calendar with `ResolverStyle.STRICT`; `31/02/2024` is rejected.
- A `Clock.fixed` has **instant 10:30Z** and **zone +07:00**, so `Instant.now(fixed)` remains `10:30Z`, while `LocalTime.now(fixed)` is `17:30`. These are two views of **the same point in time**.
- `OffsetDateTime.parse(...+07:00).toInstant()` yields `03:30Z` by subtracting the 7-hour offset.
- `Date.from(reference).toInstant()` illustrates the **compatibility bridge** with APIs accepting `java.util.Date`. Using `Date` instead of `java.time` in new code is discouraged; convert only at library boundaries that still require `Date`.
- `toEpochMilli()` uses **milliseconds**. Do not confuse this result with epoch seconds.

## 18. `Temporal`, `ChronoUnit`, and `TemporalAdjusters`: Low-Level Operations

Types in `java.time` support interfaces so code can operate generically when genuinely needed:

| Concept | Role | Example |
| --- | --- | --- |
| `TemporalAccessor` | Read fields from a temporal | `get(ChronoField.DAY_OF_MONTH)` when supported by the type |
| `Temporal` | Adjustable temporal (returns a copy) | `date.with(ChronoField.DAY_OF_MONTH, 15)` |
| `TemporalAmount` | An amount of time or calendar units | `Duration`, `Period` |
| `TemporalUnit` | Unit of calculation | `ChronoUnit.DAYS`, `ChronoUnit.HOURS` |
| `TemporalAdjuster` | Rule for adjusting a temporal | `TemporalAdjusters.lastDayOfMonth()` |
| `WeekFields` | Locale/ISO-dependent week rules | `WeekFields.ISO.weekBasedYear()` |

Useful examples:

```java
LocalDate due = LocalDate.of(2024, 2, 10)
        .with(TemporalAdjusters.lastDayOfMonth());
// 2024-02-29

long days = ChronoUnit.DAYS.between(
        LocalDate.of(2024, 2, 28),
        LocalDate.of(2024, 3, 1));
// 2 (2024 is a leap year)

LocalDate nextMonday = LocalDate.of(2024, 2, 29)
        .with(TemporalAdjusters.next(DayOfWeek.MONDAY));
// 2024-03-04
```

This is an **illustrative snippet inside a method** after importing `java.time.*` and `java.time.temporal.*`; the results are based on fixed calendar dates. Prefer specialized methods such as `plusDays`, `getDayOfWeek`, and `atZone` when they express intent more clearly than generic interfaces. Do not assume every `Temporal` supports every field/unit; querying an unsupported field may throw `UnsupportedTemporalTypeException`.

### `YearMonth` and Period Data

`YearMonth.of(2024, 2)` represents the **February 2024** period, not a specific date. When you need the start date of the period: `yearMonth.atDay(1)`. When you need the end of the period: `yearMonth.atEndOfMonth()`. This avoids substituting `2024-02-01` for "February" when the domain actually only has a month value.

### `WeekFields` and Year Divergence at Week Boundaries

`WeekFields.ISO` uses weeks starting on Monday, with week 1 containing at least four days in the new year. The date `2019-12-30` has **calendar year 2019** but **week-based-year 2020**. Therefore, the `YYYY` pattern and week-year fields are not neutral substitutes for calendar year `uuuu`. For weekly reports where an organization follows different rules, use the corresponding `WeekFields` rather than assuming every country shares the same start-of-week convention.

## 19. Non-ISO Calendar Support: `java.time.chrono`

The ISO-8601 calendar fits most system-to-system data interchange. However, `java.time.chrono` provides APIs for other calendar systems, such as `JapaneseDate`, `HijrahDate`, `MinguoDate`, and `ThaiBuddhistDate`, when business requirements call for them.

Design points:
- Do not use `Chronology` as a substitute for choosing a time zone: **calendar** and **time zone** are two independent axes.
- Do not assume a year number in another calendar corresponds to the ISO year; use proper converters/contracts for the chronology.
- In databases, APIs, and interchange data, prefer ISO types or agreed `Instant`/offset forms. Convert to a local calendar for business or display purposes only when needed.
- If a system requires special calendar rules (religious holidays, imperial eras, etc.), verify the calendar rule set from the domain; `java.time.chrono` is a tool, not an automatic source of business semantics.

`java.time.chrono` is **not a deprecated API**; it is a maintained optional part of the library. Still, there is no need to introduce `chrono` into every program just for "internationalization" when the system uses the ISO calendar.

## 20. Storage Design, API Transport, and Library Interoperability

### Event Timestamps

For event records capturing "when something happened", an `Instant` or an ISO-8601 interchange format with an explicit offset enables systems in two time zones to recognize the exact same moment. For example, `2024-08-15T03:30:00Z` and `2024-08-15T10:30:00+07:00` represent the same instant.

When persisting timestamps to a database, verify the **column type, driver, session time zone, and query contract**, because SQL `TIMESTAMP`/`TIMESTAMP WITH TIME ZONE` naming and mapping behavior can differ across database systems. Do not assume a single universal JDBC/database mapping across all engines without checking.

### Region-Based Appointments

For a requirement like "meeting at 09:00 every Monday in Paris", store **local time + `Europe/Paris` region + recurrence rule**, then compute instants for specific dates. Storing only the instant of the first meeting or `+01:00` is insufficient to represent the full recurring schedule when DST changes.

### Birth Dates and Calendar Expiration Dates

Use `LocalDate`. Do not coerce a birth date into an `Instant` by defaulting to `00:00Z` when the domain has no time zone, because displaying it in another zone can shift it to the previous day and create subtle bugs.

### Opening Hours Without a Date

Use `LocalTime` combined with `ZoneId`/applicable calendar if actual occurrences must be determined. `LocalTime.of(9,0)` is just 09:00 on a clock, not yet an instant.

### Epoch Data Received from External APIs

Always document **whether the unit is seconds or milliseconds**, the range, UTC semantics, and out-of-range handling. `Instant.ofEpochSecond` and `ofEpochMilli` are the corresponding APIs. Do not guess from digit count if the data format is undocumented.

### Bridging to APIs That Only Accept `java.util.Date`

At a library boundary, you can convert:

```java
Instant instant = Instant.parse("2024-08-15T03:30:00Z");
java.util.Date old = java.util.Date.from(instant);
Instant back = old.toInstant();
```

This snippet illustrates an adapter, not a recommendation to use the legacy API as the primary model. When converting to `Date`, note that precision may be limited to milliseconds; do not assume full nanosecond precision of `Instant` is preserved.

## 21. Common Pitfalls

1. **Using `LocalDateTime` as an event timestamp** without preserving offset/zone: the same wall clock can map to multiple instants or no instant under DST.
2. **Using `Instant` for a birth date**: introduces time-of-day and zone concepts absent from the domain, easily shifting the date on display.
3. **Confusing `ZoneId` with `ZoneOffset`**: `+07:00` lacks the historical information and rules of a region zone.
4. **Using `withZoneSameLocal` when the same instant is needed**: alters the point on the timeline; usually `withZoneSameInstant` is desired.
5. **Assuming a day is always 24 hours in a DST region**: `plusDays(1)` and `plusHours(24)` can differ.
6. **Creating a `LocalDateTime` in a gap and assuming it is valid in that region**: check `ZoneRules.getValidOffsets` or define a resolution policy.
7. **Failing to handle overlap**: a repeated local time can represent two different instants; select the offset according to business rules.
8. **Using `Duration` instead of `Period` for month/year cycles**: months and years vary in length.
9. **Treating `Period` as a fixed number of days**: `P1M1D` does not have a fixed duration in seconds.
10. **Using `YYYY` when formatting calendar years**: week-based-year can change year in late December; use `uuuu` or an appropriate pattern.
11. **Confusing `MM` with `mm`**, or `HH` with `hh`: parses/formats the wrong information.
12. **Parsing invalid dates without setting a policy**: use `ResolverStyle.STRICT` when invalid inputs must be rejected.
13. **Letting the server's default time zone dictate business logic**: different machines/regions can produce different dates; pass `Clock` and `ZoneId` explicitly.
14. **Passing numeric timestamps without specifying units**: confusing epoch seconds with milliseconds.
15. **Using `LocalDate.now()` in tests with fixed expectations**: tests depend on system date and break at midnight; use `Clock.fixed`.
16. **Thinking immutability means calling `plusDays` modifies the object**: you must capture the returned value.
17. **Using a formatter pattern without a zone to "rescue" a LocalDateTime**: missing offset/zone cannot be added merely by formatting a string.
18. **Relying on stale time zone data for future schedules**: DST policies can change; update TZDB and design resolution handling accordingly.
19. **Using `Date`/`Calendar` as the main model in new code**: JSR 310 provides more accurate types; convert only at compatibility boundaries when necessary.
20. **Using `equals` on local/offset/zoned types without clarifying whether you want instant or representation equality**: two values can refer to the same moment with different offsets/zones; if only the timeline matters, compare `toInstant()`.

## 22. Quick Decision Table by Requirement

| Business question | Type to consider | Additional details to determine |
| --- | --- | --- |
| What is the user's birth date? | `LocalDate` | ISO or another chronology? |
| What time does the store open daily? | `LocalTime` | Region zone, holiday schedule, and DST if applicable |
| Appointment in Paris at 09:00 on day X? | `LocalDateTime` + `ZoneId`, or `ZonedDateTime` once resolved | Gap/overlap policy |
| At what exact moment was a request received? | `Instant` | Clock precision, source, and serialization |
| API sends `2024-08-15T10:30:00+07:00`? | `OffsetDateTime` | Is offset sufficient or must region be stored? |
| Need to keep the region name for future schedules? | `ZonedDateTime`/`ZoneId` and calendar rules | TZDB, recurrence |
| 90-second wait interval? | `Duration.ofSeconds(90)` | Clock/timer used to measure |
| Add 1 month to an accounting period? | `YearMonth` or `Period.ofMonths(1)` | End-of-month, business days |
| Weekly statistics per ISO? | `WeekFields.ISO` | Week starts Monday, week-based-year |
| Display for a user in Vietnam? | `DateTimeFormatter` + `Locale` + `ZoneId` | UI format; offset/zone required if starting from Instant |
| Test logic for "today"? | `Clock.fixed(...)` | Fixed instant and zone |

No single class is optimal for everything. Choose the type that **accurately reflects the known domain facts without fabricating missing ones**. A good timestamp cannot replace a calendar date, and a good calendar date is not automatically a timestamp.

## 23. Self-Check Exercises

**Question 1.** Can `LocalDateTime.of(2024,2,29,9,45)` be converted directly to a deterministic `Instant` without knowing a zone/offset?  
**Answer:** No. It only holds a wall-clock date and time, without enough information to pick a moment on the timeline.

**Question 2.** Does `Instant` remember that the user is in `Asia/Ho_Chi_Minh`?  
**Answer:** No. It is a moment; the time zone region must be managed separately and selected upon display.

**Question 3.** Do `2024-01-01T00:00Z` and `2024-01-01T07:00+07:00` represent different moments?  
**Answer:** No, both representations refer to the same `Instant`.

**Question 4.** Should a recurring appointment "09:00 every day in New York" store only the offset `-05:00` forever?  
**Answer:** No. The offset in New York changes by season/year; the `America/New_York` region and specific date rules are needed.

**Question 5.** Why can `zdt.plusDays(1)` differ from `zdt.plusHours(24)`?  
**Answer:** A calendar day can be 23 or 25 hours long across a DST transition; adding days on the local timeline differs from adding 24 hours on the instant timeline.

**Question 6.** When `2024-03-10T02:30` in New York is a gap, what does `atZone` do by default?  
**Answer:** It resolves by pushing the time forward to `03:30-04:00` by the length of the gap. If that policy is unacceptable, validate/resolve strictly.

**Question 7.** Why can `2024-11-03T01:30` in New York represent two instants?  
**Answer:** It is an overlap when clocks fall back. Two valid offsets, `-04:00` and `-05:00`, identify two different moments.

**Question 8.** For "wait exactly 24 hours", should you use `Duration` or `Period`?  
**Answer:** `Duration.ofHours(24)`. `Period.ofDays(1)` is one calendar day.

**Question 9.** Does "add one month" always add 30 days?  
**Answer:** No. `LocalDate.plusMonths(1)` is calendar addition and may adjust to the last day of the resulting month.

**Question 10.** Is `YYYY-MM-dd` always equal to `uuuu-MM-dd`?  
**Answer:** No. `YYYY` is week-based-year, which can differ from the calendar year around year boundaries.

**Question 11.** How do you write a test using `LocalDate.now()` that remains stable across days?  
**Answer:** Inject `Clock` and use `LocalDate.now(clock)` with `Clock.fixed(instant, zone)`.

**Question 12.** Is an API returning epoch `1723692600000` without stating units sufficient?  
**Answer:** No. A contract specifying seconds/milliseconds is required; the number in this example is milliseconds for `2024-08-15T03:30Z`.

**Question 13.** Should `java.time.chrono` be used by default for every international project?  
**Answer:** No. Usually keep ISO in interchange/storage; convert to another chronology when the domain genuinely requires it.

**Question 14.** When obtaining the current date for a user in Vietnam from an `Instant`, what must you do?  
**Answer:** Convert the instant to `ZoneId.of("Asia/Ho_Chi_Minh")` and call `toLocalDate()`; do not take the UTC date and assume it is Vietnam's date.

## 24. Key Takeaways

- **JSR 310** is the foundation of `java.time`, introduced in Java 8 and **still applicable** in modern JDKs.
- **`LocalDate` = calendar date; `LocalTime` = local time; `LocalDateTime` = date+time without zone; `Instant` = unique moment.**
- **`ZoneOffset` = fixed UTC offset; `ZoneId` = region identifier with historical/DST rules.** `OffsetDateTime` stores an offset; `ZonedDateTime` retains the region.
- **`Duration` measures seconds/nanos; `Period` measures calendar years/months/days.** Across DST, `plusDays(1)` differs from `plusHours(24)`.
- **Date-time objects are immutable/thread-safe/value-based**: capture returned copies and do not rely on object identity.
- **`Clock`** enables reproducible time tests and reduces system dependency; **`DateTimeFormatter`** formats/parses with clear contracts and locales.
- Watch out for gaps/overlaps, `YYYY` vs `uuuu`, epoch units, default zones, TZDB updates, and SQL timestamp types.
- Choose types based on **business semantics**, rather than swapping `LocalDateTime` and `Instant` interchangeably across all scenarios.

### Official Java API Documentation, Currently Applicable

- [`java.time` — package overview, ISO calendar, immutability, thread safety](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
- [`Instant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html), [`LocalDate`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html), [`LocalDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html)
- [`ZoneId`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html), [`ZoneOffset`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneOffset.html), [`ZonedDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html), [`OffsetDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html)
- [`ZoneRules`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html) — valid offsets, gaps, and overlaps
- [`Duration`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html) and [`Period`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
- [`DateTimeFormatter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html) — patterns, parser, and resolver styles
- [`Clock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html) — injectable/testable time source
- [`ChronoUnit`, `TemporalAdjusters`, `WeekFields`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/package-summary.html)
- [`java.time.chrono`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/package-summary.html) — non-ISO calendars when business rules require them
