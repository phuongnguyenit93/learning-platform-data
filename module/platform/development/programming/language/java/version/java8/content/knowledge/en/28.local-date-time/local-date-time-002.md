# LocalTime and Time of Day in Java

## 1. Goal: Representing Wall-Clock Time, Not an Absolute Instant

`java.time.LocalTime` is an **immutable, thread-safe** class representing **time of day** on a 24-hour clock: hour, minute, second, and nanosecond. A value like `09:30` or `23:59:59.999999999` **has no date, no time zone, and no UTC offset**. Java introduced `LocalTime` in Java 8, and it remains the current choice in the `java.time` API.

In software design, this distinction is crucial:

- **"The store opens at 08:30 every day"** → `LocalTime` is the right model for a *recurring scheduled time*.
- **"The meeting on 2026-03-15 starts at 08:30 in Hanoi"** → requires at least **date, time, and time zone**; use `LocalDateTime` paired with `ZoneId` or `ZonedDateTime` according to domain rules.
- **"Exactly when on the timeline did the event happen?"** → use `Instant`, optionally displaying it with `ZonedDateTime` for users.
- **"A task lasts 90 minutes"** → use `Duration` (an amount of time), not `LocalTime` as a timer.
- **"The current time on the user's clock"** → obtain `LocalTime.now(clock)` with an appropriate `Clock`/`ZoneId`, especially for testability.

This article focuses on **LocalTime and time of day**: creating, reading, formatting, parsing strings, comparing, arithmetic wrapping around 24 hours, time windows, combining with dates/time zones, handling invalid data, and testing. The APIs described still apply in modern Java. The complete program runs on **JDK 17+**; legacy date/time classes such as `java.util.Date` or `Calendar` are not needed to solve these problems.

## 2. Value Bounds and Precision

Each `LocalTime` has four components:

| Component | Valid range | Reader API |
| --- | --- | --- |
| Hour on 24h clock | `0..23` | `getHour()` |
| Minute within hour | `0..59` | `getMinute()` |
| Second within minute | `0..59` | `getSecond()` |
| Nanosecond within second | `0..999_999_999` | `getNano()` |

`LocalTime` supports **representational precision down to nanoseconds**, but that does **not** mean the system clock, database, or physical sensor is actually accurate to one nanosecond. Storage/representation precision and measurement accuracy are two different things.

Standard constants:

```java
LocalTime.MIN      // 00:00
LocalTime.MIDNIGHT // 00:00
LocalTime.NOON     // 12:00
LocalTime.MAX      // 23:59:59.999999999
```

`LocalTime.MIN.equals(LocalTime.MIDNIGHT)` is `true`. `MAX` is **not** `24:00`. There is no valid representation for "hour 24" in `LocalTime.of(24, 0)`; if business logic uses `24:00` to mean **midnight at the end of the day**, model it as **the next day at 00:00** or an explicit boundary convention rather than forcing it into a `LocalTime`.

A second value of `60` is also invalid in `LocalTime.of(...)`; `LocalTime` represents civil wall-clock time under the API's rules, not a data structure for directly representing leap seconds.

**LocalTime is a value-based class.** Do not use `==` to check equality, do not synchronize with `synchronized(time)`, and do not rely on JVM object identity or caching. Use `equals`, `compareTo`, `isBefore`, and `isAfter`.

## 3. Creating LocalTime by Data Source

### 3.1. `of(...)` with Numeric Components

Common factories:

```java
LocalTime opening = LocalTime.of(8, 30);                // 08:30
LocalTime appointment = LocalTime.of(14, 5, 10);       // 14:05:10
LocalTime precise = LocalTime.of(9, 8, 7, 125_000_000); // 09:08:07.125
```

This snippet uses `import java.time.LocalTime;`. The overloads follow the order **hour, minute, second, nanoOfSecond**; the last argument is not milliseconds. For example, `125_000_000` nanoseconds = **125 milliseconds**.

When a component is out of range, Java throws a subtype of `DateTimeException`. For example:

```java
LocalTime.of(24, 0); // DateTimeException: hour outside 0..23
LocalTime.of(12, 60); // DateTimeException: minute outside 0..59
```

This is an **intentional error illustration**, not meant to be run together with happy-path examples.

When receiving input from an API or form, validate format and range according to the contract rather than relying on assumptions like "Java probably accepts 24:00".

### 3.2. From Seconds or Nanoseconds Since Start of Day

```java
LocalTime fromSeconds = LocalTime.ofSecondOfDay(34_200); // 09:30
LocalTime fromNanos = LocalTime.ofNanoOfDay(
        9L * 3_600_000_000_000L + 30L * 60_000_000_000L);
// 09:30
```

This is an illustrative snippet inside a Java method, not an operation on Unix epoch time. The input means **how many units have elapsed since 00:00 of the same day**, not seconds since 1970.

| API | Valid range |
| --- | --- |
| `ofSecondOfDay(seconds)` | `0..86_399` |
| `ofNanoOfDay(nanos)` | `0..86_399_999_999_999` |
| `toSecondOfDay()` | Returns `int` in `0..86_399` |
| `toNanoOfDay()` | Returns `long` in `0..86_399_999_999_999` |

`toSecondOfDay()` **drops the nanosecond part**. If comparing times of day accurately to the nanosecond, use `LocalTime.compareTo` or `toNanoOfDay` instead of comparing only `toSecondOfDay`.

**Unit mistake:** Do not pass a Unix timestamp (epoch milliseconds/seconds) directly into `ofSecondOfDay`. Absolute timestamps must be resolved using `Instant` and a time zone:

```java
Instant eventInstant = Instant.parse("2026-03-01T00:30:00Z");
LocalTime wallTime = LocalTime.ofInstant(
        eventInstant, ZoneId.of("Asia/Ho_Chi_Minh"));
// 07:30
```

This illustrative snippet requires `import java.time.*;`. `wallTime` is only the **display time of day** after converting time zones; if you need to trace the event, still store the `Instant` or appropriate date/zone information.

### 3.3. Getting the Current Time

```java
LocalTime machineDefault = LocalTime.now();
LocalTime inVietnam = LocalTime.now(ZoneId.of("Asia/Ho_Chi_Minh"));
```

- `now()` uses the clock and the **JVM's default time zone**, so results can differ across dev machines, servers, and containers.
- `now(ZoneId)` uses the specified time zone, which is clearer when business logic is tied to a region.
- `now(Clock)` takes a replaceable time source, **well suited for unit tests**.

Do not hard-code `ZoneId.systemDefault()` if the application needs the time of a specific location while the server may run in another time zone.

## 4. LocalTime Is Immutable: Operations Always Return a New Value

There is no `setHour(...)` that mutates the old object in place. Methods like `withHour`, `withMinute`, `withSecond`, `withNano`, `plus...`, `minus...`, and `truncatedTo` all return a `LocalTime` object representing the result.

```java
LocalTime base = LocalTime.of(9, 15);

LocalTime changedHour = base.withHour(11); // 11:15
LocalTime shifted = base.plusMinutes(20);  // 09:35

// base is still 09:15.
```

This makes code easier to reason about when shared across threads: `LocalTime` is immutable and thread-safe. However, if multiple threads concurrently update **a reference variable** pointing to a LocalTime, proper synchronization design is still needed; object immutability does not automatically make updating a reference variable transactional.

### 4.1. Adding and Subtracting Hours, Minutes, Seconds, and Nanos

```java
LocalTime t = LocalTime.of(23, 50);
LocalTime later = t.plusMinutes(20);    // 00:10
LocalTime earlier = t.minusHours(2);    // 21:50

LocalTime nanoRollover = LocalTime.MAX.plusNanos(1);
// 00:00
```

**Essential to understand:** Adding/subtracting on `LocalTime` **wraps around within a 24-hour day**. `23:50.plusMinutes(20)` returns `00:10` and **carries no next-day information**. On a UI showing only time of day, this may be fine; for deadlines, meeting schedules, payments, or logs that must preserve the date, operate on `LocalDateTime`/`ZonedDateTime` instead of losing the date.

Other examples:

```java
LocalTime.of(8, 0).plusHours(24);  // 08:00
LocalTime.of(8, 0).plusMinutes(90); // 09:30
LocalTime.of(0, 5).minusMinutes(10); // 23:55
```

Large hour/minute amounts are reduced modulo 24 hours per the API. But do not use the result of `plusHours(48)` to deduce that "two days have passed": date information has been discarded.

### 4.2. Replacing a Component Is Not Adding to That Component

`withHour(10)` means **set the hour to 10** while keeping minutes/seconds/nanos, whereas `plusHours(10)` means **add 10 hours** (potentially wrapping around):

```java
LocalTime input = LocalTime.of(9, 30);
LocalTime settingHour = input.withHour(10); // 10:30
LocalTime addingHours = input.plusHours(10); // 19:30
```

If input comes from a form editing the "hour", you usually want `withHour` or reconstructing a LocalTime; if input comes from "in 90 minutes", you usually want `plusMinutes` or a full date-time model depending on the problem.

### 4.3. Rounding Differs from Truncating Smaller Parts

`truncatedTo(ChronoUnit.MINUTES)` **drops** seconds and nanoseconds rather than rounding to the nearest minute:

```java
LocalTime precise = LocalTime.of(9, 8, 59, 999_000_000);
LocalTime truncated = precise.truncatedTo(ChronoUnit.MINUTES);
// 09:08, not 09:09.
```

If business rules require rounding to the nearest 5 minutes, 15 minutes, or one hour, define a dedicated rounding policy and handle boundary cases near 00:00 / the next day. Do not treat `truncatedTo` as "round".

### 4.4. TemporalUnit: Only Supported Units

`LocalTime.plus(amount, unit)` and `truncatedTo(unit)` work with supported time-of-day units (hours, minutes, seconds, nanos, and units that divide a day evenly as supported). Do not call `LocalTime.plus(1, ChronoUnit.DAYS)` expecting it to carry a date: `LocalTime` does not store a date. If you need to add days/months/years, include a date in your data type.

## 5. Parsing Time Strings: Do Not Rely on Guessing Formats

### 5.1. Default ISO_LOCAL_TIME

`LocalTime.parse(text)` uses the ISO local time formatter. Typical valid strings:

```java
LocalTime.parse("08:30");                // 08:30
LocalTime.parse("08:30:15");             // 08:30:15
LocalTime.parse("08:30:15.123456789");   // nano precision
```

Strings that do not match the default formatter will throw `DateTimeParseException`:

```java
LocalTime.parse("8:30");  // Fails default ISO which requires two-digit hour
LocalTime.parse("24:00"); // Not a valid LocalTime hour
LocalTime.parse("25:10"); // Hour out of range
```

This is an **intentional failing anti-example**, not a sequential runnable snippet without error handling.

**Note on `24:00`:** Some standards or systems denote **end of day** as `24:00`. `LocalTime` does not represent hour 24, and `LocalTime.parse("24:00")` rejects it by default. A custom `DateTimeFormatter` with a different resolver style might have different normalization rules; do not infer from that difference that every `24:00` input is business-valid. When the meaning is "00:00 of the next day", keep the **date information**.

### 5.2. Formatting with Patterns

`DateTimeFormatter` is an immutable, thread-safe formatter. Example:

```java
DateTimeFormatter twentyFour =
        DateTimeFormatter.ofPattern("HH:mm", Locale.ROOT);

String display = LocalTime.of(15, 7).format(twentyFour);
// "15:07"

LocalTime parsed = LocalTime.parse("15:07", twentyFour);
// 15:07
```

Common pattern symbols:

| Pattern | Meaning | Example |
| --- | --- | --- |
| `HH` | Hour of day (0–23), 2 digits | `09`, `23` |
| `H` | Hour of day (0–23), min 1 digit | `9`, `23` |
| `mm` | 2-digit minute | `05` |
| `ss` | 2-digit second | `07` |
| `SSS` | Fraction of second, 3 digits | `125` for 125 ms |
| `hh` | Hour on 12-hour clock, 01–12 | `03` |
| `a` | AM/PM marker by locale | `AM`, `PM` |

12-hour clock:

```java
DateTimeFormatter twelve = DateTimeFormatter.ofPattern(
        "hh:mm a", Locale.ENGLISH);

String text = LocalTime.of(15, 7).format(twelve);
// "03:07 PM"

LocalTime value = LocalTime.parse("03:07 PM", twelve);
// 15:07
```

**Do not confuse `HH` and `hh`**: with `hh`, the data also requires AM/PM rules. `DateTimeFormatter.ofPattern("HH:mm")` contains no time zone, because `LocalTime` itself has no time zone.

### 5.3. Parsing Strings from UI/API Is a Validation Step

Suppose an API receives `"9:30"`, `"09:30"`, or `"09:30:00"`. You must decide the **allowed input formats** upfront. If the contract specifies `HH:mm`, parse with that formatter and handle errors. Do not loosely trim/fix/guess arbitrary strings if doing so could turn invalid data into valid data with the wrong meaning.

Error-handling example:

```java
try {
    LocalTime input = LocalTime.parse("25:10");
    System.out.println(input);
} catch (DateTimeParseException ex) {
    System.out.println("Invalid input time");
}
```

This snippet is inside a method that has imported `java.time.*` and `java.time.format.*`. In real systems, **do not expose raw JVM exception messages as an API contract**, because wording details can vary by JDK. Instead return the application's standard validation error.

### 5.4. Display Precision Does Not Equal Storage Precision

A `LocalTime` with non-zero nanoseconds can be formatted as `"09:08"` using `HH:mm`, yet the object **still retains seconds and nanoseconds**. If the actual goal is to normalize down to minutes, use `truncatedTo(ChronoUnit.MINUTES)`; if only shortening the display, **formatting alone** suffices.

Do not call `format("HH:mm")` and then parse it back just to "strip seconds". Dropping precision should be an **intentional business decision**.

## 6. Comparing and Sorting Times Within the Same Day

`LocalTime` implements `Comparable<LocalTime>`. It orders by **hour of day**, then minute, second, and nanosecond:

```java
LocalTime morning = LocalTime.of(8, 30);
LocalTime afternoon = LocalTime.of(15, 0);

boolean before = morning.isBefore(afternoon); // true
boolean after = afternoon.isAfter(morning);   // true
boolean same = morning.equals(LocalTime.of(8, 30)); // true
int direction = morning.compareTo(afternoon); // negative
```

Both `isBefore` and `isAfter` are **strict**, so when two times are equal, both return false. If you want an inclusive boundary check, explicitly use `!a.isAfter(b)` / `!a.isBefore(b)`.

Sorting a list:

```java
List<LocalTime> times = List.of(
        LocalTime.of(15, 0), LocalTime.of(8, 30));
List<LocalTime> ordered = times.stream().sorted().toList();
// [08:30, 15:00]
```

This snippet uses Java 17+ `Stream.toList()`. `LocalTime` is immutable so it can be stored in a List/Set/Map as appropriate, yet **it carries no date information**: `23:00` comes after `01:00` in time-of-day order, even during an actual shift that spans midnight.

**Business pitfall:** Do not use `LocalTime.isAfter(...)` to infer that one event occurred after another if they might lie on **two different days**. You must account for date and time zone, especially when DST is involved.

### 6.1. Pay Attention to Nanoseconds in Comparisons

`LocalTime.of(9,30,0,1)` comes **after** `LocalTime.of(9,30,0,0)`, even though both have `toSecondOfDay()==34200`. If the system only cares about minutes, normalize to minutes before comparing or apply a controlled rounding policy.

## 7. A Time-of-Day Window: [start, end) Bounds and Midnight

Rules like "open from 09:00 to 17:00" are usually **half-open intervals**:

- **Inclusive** of the start time.
- **Exclusive** of the end time.

Reason: two adjacent shifts `[09:00,12:00)` and `[12:00,17:00)` do not conflict on the boundary point `12:00`.

### 7.1. Window Not Crossing Midnight

```java
LocalTime start = LocalTime.of(9, 0);
LocalTime end = LocalTime.of(17, 0);
LocalTime now = LocalTime.NOON;

boolean open = !now.isBefore(start) && now.isBefore(end);
// true
```

The condition above is valid only when `start < end` and you have already determined that the current date is a valid operating day (ignoring holidays or weekdays).

### 7.2. Window Crossing Midnight

A "night shift from 22:00 to 06:00" cannot be checked with a simple `start <= now < end` condition, because `22:00 > 06:00` in LocalTime order.

For **a daily recurring time rule**, we can define:

```java
static boolean inHalfOpenWindow(LocalTime now,
                                LocalTime start,
                                LocalTime end) {
    Objects.requireNonNull(now);
    Objects.requireNonNull(start);
    Objects.requireNonNull(end);

    // Example policy: start==end is an empty window, NOT 24 hours.
    if (start.equals(end)) {
        return false;
    }
    if (start.isBefore(end)) {
        return !now.isBefore(start) && now.isBefore(end);
    }
    // Cross-midnight window: [start, 24:00) U [00:00, end)
    return !now.isBefore(start) || now.isBefore(end);
}
```

This **method snippet** belongs to the complete program in Section 12 and requires `import java.util.Objects;`.

| Window | Time checked | Result |
| --- | --- | --- |
| `[09:00,17:00)` | `12:00` | `true` |
| `[09:00,17:00)` | `17:00` | `false` |
| `[22:00,06:00)` | `23:00` | `true` |
| `[22:00,06:00)` | `05:59` | `true` |
| `[22:00,06:00)` | `06:00` | `false` |
| `[22:00,06:00)` | `12:00` | `false` |
| `[08:00,08:00)` | any | `false` per example policy |

**Key point:** `start == end` can mean "empty window" or "open 24 hours" depending on the product. Those two meanings **cannot be distinguished solely from two equal LocalTimes**. If a "24/7" rule is valid, use a dedicated flag/status or documented policy. Do not silently make `start==end` return true for all times.

### 7.3. Weekday and Holiday Rules

The function above only evaluates **time of day**. It **does not decide by itself** whether the store is open today. If Monday–Friday hours differ from Saturday, or there are special holidays, model them explicitly:

- The date under consideration via `LocalDate` or `ZonedDateTime`.
- Recurring schedule policy by `DayOfWeek`.
- Exception holidays/closures.
- The store's time zone to derive local date and time from an `Instant`.

For example, a `22:00–06:00` shift starts on Friday and ends on Saturday. You must decide whether the **shift's date** is its start date or end date when applying schedule policies. `LocalTime` alone is not enough.

## 8. Duration.between and Crossing Midnight

### 8.1. Two LocalTimes Cannot Tell That a Day Has Passed

`Duration.between(start, end)` accepts two `LocalTime`s, but since neither holds a date, the result reflects the difference between **two times within the same 24-hour model**, without assuming the next day.

```java
LocalTime start = LocalTime.of(23, 50);
LocalTime end = LocalTime.of(0, 10);

long minutes = Duration.between(start, end).toMinutes();
// -1420, does NOT automatically become 20.
```

Because on the same day's clock, `00:10` comes **before** `23:50`.

### 8.2. If You Know the Event Ends the Next Day, Keep the Date

```java
LocalDate date = LocalDate.of(2026, 1, 1);

LocalDateTime startAt = start.atDate(date);
LocalDateTime endAt = end.atDate(date.plusDays(1));
long minutes = Duration.between(startAt, endAt).toMinutes();
// 20
```

This illustrative snippet continues from `start` and `end` declared above. `atDate(date)` creates a `LocalDateTime` containing date and time, so the difference has a date basis.

**Important note:** This example calculates in **timezone-free local date-time**. In a region with daylight saving time (DST), "20 minutes on the clock" is not always "20 elapsed minutes on the timeline" across an offset transition. If you need real elapsed time, attach a time zone, resolve missing/ambiguous hours, and compare via `Instant` or `ZonedDateTime`.

### 8.3. When You Only Want "Forward Minutes in a 24h Cycle"

For a **pure 24-hour clock model** (e.g., computing minutes from start time to end time in the next cycle, assuming no DST):

```java
static long forwardMinutes(LocalTime start, LocalTime end) {
    long from = start.toSecondOfDay() / 60;
    long to = end.toSecondOfDay() / 60;
    return Math.floorMod(to - from, 24L * 60);
}
```

This illustrative snippet intentionally **reduces precision to minutes** and treats `start==end` as 0 minutes. It is only appropriate when inputs are already **normalized to minutes** and business logic defines a forward span shorter than 24 hours. If seconds/nanos matter, use the appropriate unit; if real dates/time zones are involved, use a full date-time type.

Do not use `Math.abs(Duration.between(start,end).toMinutes())` to "fix" an overnight shift. It discards the sign and does not give 20 minutes for the 23:50–00:10 example.

## 9. LocalTime, LocalDateTime, OffsetTime, ZonedDateTime, Instant: Choosing the Right Type

| Type | Information held | Suitable scenario |
| --- | --- | --- |
| `LocalTime` | Hour:minute:second:nano | Time-of-day mark, opening hours, recurring appointment time |
| `LocalDate` | Date, no time | Birth date, workday, calendar schedule |
| `LocalDateTime` | Local date + time, **no** zone/offset | Local schedule intent before resolving a time zone |
| `OffsetTime` | Time of day + UTC offset, **no date** | Protocols needing offset + time without a date |
| `OffsetDateTime` | Date + time + offset | Data with an explicit offset in protocols/APIs |
| `ZonedDateTime` | Date + time + `ZoneId` with zone rules | Schedules tied to a geographic region and DST rules |
| `Instant` | Absolute point on the timeline | Event logs, timestamps, storing moments in time |

**A LocalTime does not imply an Instant.** To determine an absolute instant from a local time, you need a **date** and **sufficient zone/offset information to resolve it**. If DST causes a local time not to exist or to occur twice, you may also need an **ambiguity resolution policy**.

### 9.1. From LocalTime and LocalDate to LocalDateTime

```java
LocalTime opening = LocalTime.of(8, 30);
LocalDate date = LocalDate.of(2026, 4, 1);

LocalDateTime planned = opening.atDate(date);
// 2026-04-01T08:30
```

Calling `atDate` **does not attach a time zone**. `planned` is still local time. To attach a zone:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime scheduled = planned.atZone(zone);
Instant when = scheduled.toInstant();
```

These snippets live inside a method that imports `java.time.*`. In DST regions, a `LocalDateTime` can fall in a gap or overlap when adding a zone; `atZone` applies default resolution rules. If an operational or financial scheduling system needs high accuracy, define business policies for gaps/overlaps and test against tzdb rather than assuming every local time exists uniquely.

### 9.2. Do Not Use LocalTime to Compare Events Across Time Zones

Two people looking at `09:00` on their clocks in two time zones are not necessarily at the same instant. To compare global event ordering, convert to `Instant`. Storing a standalone `LocalTime` in a database to represent **when a transaction occurred** drops the date and offset, causing confusion in logs and reconciliation.

### 9.3. LocalTime Does Not Store DST, Yet Does Not Make DST Disappear

A recurring "02:30 every day" appointment is valid as a **LocalTime intent**, but on certain DST days in some regions, 02:30 **does not exist or is not unique**. When materializing the schedule, combine `LocalDate`, `LocalTime`, and `ZoneId` and apply the system's policy (shift time, skip occurrence, pick offset, etc.). `LocalTime` itself cannot make that decision.

## 10. Clock and Testability: Avoiding System Time Dependencies

If code calls `LocalTime.now()` directly in many places, tests become dependent on execution time and server zone configuration. `java.time.Clock` lets you inject the time source into logic, enabling **deterministic** testing.

Example using a fixed clock:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant instant = Instant.parse("2026-03-01T00:30:00Z");
Clock fixed = Clock.fixed(instant, zone);

LocalTime actual = LocalTime.now(fixed);
// 07:30
```

In Vietnam time for this example, 00:30 UTC converts to 07:30 local time (UTC+07:00). Because it does not rely on the real machine clock, the output is always predictable. `Clock.fixed` is the standard API widely used for testing.

In production code, you can inject `Clock` through a constructor:

```java
final class DailyCutoff {
    private final Clock clock;
    private final LocalTime deadline;

    DailyCutoff(Clock clock, LocalTime deadline) {
        this.clock = Objects.requireNonNull(clock);
        this.deadline = Objects.requireNonNull(deadline);
    }

    boolean passed() {
        return !LocalTime.now(clock).isBefore(deadline);
    }
}
```

This is an **illustrative class** requiring `import java.time.*;` and `import java.util.Objects;`. It only suits a cutoff **within the same calendar-determined day**. If the requirement is "after yesterday's deadline but before today's deadline", or involves overnight shifts, comparing `LocalTime` alone as above is insufficient; date and zone data are required.

**Note:** `Clock.systemDefaultZone()` depends on environment configuration. For multi-tenant/multi-region systems, determine the ZoneId per user or location before reading the time.

## 11. Using LocalTime with Persistence, JSON, and Forms

### 11.1. Database: SQL TIME Contains No Date

A SQL `TIME` column usually carries time-of-day semantics (depending on the DBMS and dialect). `LocalTime` can be an appropriate Java type when the data truly is time of day, but you must verify your specific system's JDBC driver/ORM mapping, precision, timezone conversion, and serialization.

**Do not assume:** every SQL `TIME` has identical nanosecond precision, or every driver preserves nanoseconds. Some databases only store microseconds, milliseconds, or seconds. Test round-trip persistence with boundary data like `09:08:07.123456789`.

A clear schema design usually distinguishes:

- `opening_time` / `daily_cutoff`: recurring times, suitable for `LocalTime`.
- `created_at` / `executed_at`: actual instants, requiring timestamp/`Instant` with a zone strategy.
- `scheduled_local_date` + `scheduled_local_time` + `zone_id`: a location's scheduled intent.

### 11.2. JSON: Specify the Contract Format Explicitly

For example, an API may exchange `"09:30"` or `"09:30:15"` in ISO format. Specify whether seconds/nanos are allowed, whether leading zeros may be omitted, and which formatter is used to parse. JSON/ORM libraries may have dedicated modules/serializers for `java.time` — check your application configuration rather than assuming one uniform format across all frameworks.

A DTO holding `LocalTime` carries no zone; if the API needs to compare times across regions, include date and zone/offset in the model instead of sending only `"09:30"`.

### 11.3. Structurally Valid Input That Is Invalid Under Business Rules

`LocalTime.of(3, 0)` is valid in Java. Yet if appointments are only allowed from `08:00–17:00` in 15-minute increments, validate those **business rules** separately. For example:

```java
LocalTime t = LocalTime.of(9, 30);
boolean quarterHour = t.getMinute() % 15 == 0
        && t.getSecond() == 0 && t.getNano() == 0;
```

This evaluates to `true` for `09:30`. If the business only allows appointments Monday–Friday, validating dates and schedules requires `LocalDate`; `LocalTime` has no concept of day of the week.

## 12. Complete Java 17+ Program: Creation, Parsing, Midnight Crossing, Clock

Create the file **`LocalTimeGuideDemo.java`** with the following content. The program does not call `LocalTime.now()` on the real clock in its assertions, so stdout is deterministic.

```java
import java.time.*;
import java.time.format.*;
import java.time.temporal.*;
import java.util.*;

public class LocalTimeGuideDemo {
    static void require(boolean condition, String what) {
        if (!condition) {
            throw new AssertionError(what);
        }
    }

    // Rule for DAILY RECURRING TIME WINDOW: [start, end).
    // start == end is defined as an empty window.
    static boolean inHalfOpenWindow(LocalTime now,
                                    LocalTime start, LocalTime end) {
        Objects.requireNonNull(now);
        Objects.requireNonNull(start);
        Objects.requireNonNull(end);

        if (start.equals(end)) {
            return false;
        }
        if (start.isBefore(end)) {
            return !now.isBefore(start) && now.isBefore(end);
        }
        return !now.isBefore(start) || now.isBefore(end);
    }

    public static void main(String[] args) {
        LocalTime start = LocalTime.of(23, 50);
        LocalTime rollover = start.plusMinutes(20);

        require(start.equals(LocalTime.of(23, 50)), "immutable");
        require(rollover.equals(LocalTime.of(0, 10)), "rollover");
        System.out.println("original=" + start);
        System.out.println("plus20=" + rollover);
        System.out.println("maxPlusNano=" +
                LocalTime.MAX.plusNanos(1));

        LocalTime detailed = LocalTime.of(9, 8, 7, 125_000_000);
        DateTimeFormatter precise = DateTimeFormatter.ofPattern(
                "HH:mm:ss.SSS", Locale.ROOT);
        System.out.println("detailed=" + detailed.format(precise));
        require(LocalTime.parse("09:08:07.125", precise).equals(detailed),
                "parse fraction");

        DateTimeFormatter twelve = DateTimeFormatter.ofPattern(
                "hh:mm a", Locale.ENGLISH);
        String formatted = LocalTime.of(15, 7).format(twelve);
        require(LocalTime.parse(formatted, twelve)
                        .equals(LocalTime.of(15, 7)),
                "12 hour roundtrip");
        System.out.println("twelveHour=" + formatted);

        System.out.println("minuteTruncated=" +
                detailed.truncatedTo(ChronoUnit.MINUTES));
        System.out.println("secondOfDay=" +
                LocalTime.of(9, 30).toSecondOfDay());
        System.out.println("fromSecondOfDay=" +
                LocalTime.ofSecondOfDay(34_200));
        System.out.println("minEqualsMidnight=" +
                LocalTime.MIN.equals(LocalTime.MIDNIGHT));

        System.out.println("overnightAt2300=" +
                inHalfOpenWindow(LocalTime.of(23, 0),
                        LocalTime.of(22, 0), LocalTime.of(6, 0)));
        System.out.println("overnightAt0559=" +
                inHalfOpenWindow(LocalTime.of(5, 59),
                        LocalTime.of(22, 0), LocalTime.of(6, 0)));
        System.out.println("overnightAt0600=" +
                inHalfOpenWindow(LocalTime.of(6, 0),
                        LocalTime.of(22, 0), LocalTime.of(6, 0)));
        System.out.println("daytimeAt1200=" +
                inHalfOpenWindow(LocalTime.NOON,
                        LocalTime.of(9, 0), LocalTime.of(17, 0)));
        System.out.println("equalBoundsEmpty=" +
                inHalfOpenWindow(LocalTime.NOON,
                        LocalTime.of(8, 0), LocalTime.of(8, 0)));

        long naive = Duration.between(start, rollover).toMinutes();
        LocalDate date = LocalDate.of(2026, 1, 1);
        LocalDateTime atStart = start.atDate(date);
        LocalDateTime atEnd = rollover.atDate(date.plusDays(1));
        long actual = Duration.between(atStart, atEnd).toMinutes();
        require(naive == -1420 && actual == 20, "cross midnight");
        System.out.println("durationSameDate=" + naive);
        System.out.println("durationWithDates=" + actual);
        System.out.println("endWithDate=" + atEnd);

        Clock clock = Clock.fixed(
                Instant.parse("2026-03-01T00:30:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));
        System.out.println("fixedClockLocalTime=" +
                LocalTime.now(clock));

        List<LocalTime> sorted = List.of(
                LocalTime.of(15, 0), LocalTime.of(8, 30))
                .stream().sorted().toList();
        System.out.println("sorted=" + sorted);

        boolean invalid = false;
        try {
            LocalTime.of(24, 0);
        } catch (DateTimeException ex) {
            invalid = true;
        }
        require(invalid, "invalid hour");
        System.out.println("invalidHourRejected=" + invalid);

        boolean badParse = false;
        try {
            LocalTime.parse("24:00");
        } catch (DateTimeParseException ex) {
            badParse = true;
        }
        require(badParse, "strict ISO parse");
        System.out.println("iso24Rejected=" + badParse);

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run from the directory containing the file using **JDK 17 or later**:

```bash
javac LocalTimeGuideDemo.java
java LocalTimeGuideDemo
```

**Expected Stdout (verified by actual execution):**

```text
original=23:50
plus20=00:10
maxPlusNano=00:00
detailed=09:08:07.125
twelveHour=03:07 PM
minuteTruncated=09:08
secondOfDay=34200
fromSecondOfDay=09:30
minEqualsMidnight=true
overnightAt2300=true
overnightAt0559=true
overnightAt0600=false
daytimeAt1200=true
equalBoundsEmpty=false
durationSameDate=-1420
durationWithDates=20
endWithDate=2026-01-02T00:10
fixedClockLocalTime=07:30
sorted=[08:30, 15:00]
invalidHourRejected=true
iso24Rejected=true
ALL CHECKS PASSED
```

### 12.1. Why Are These Results What They Are?

1. `original=23:50` and `plus20=00:10` show that the original object is unchanged while adding 20 minutes **wraps past 00:00**. `LocalTime.MAX.plusNanos(1)` also wraps to `00:00`.
2. `detailed=09:08:07.125` reflects 125 million nanoseconds; `minuteTruncated=09:08` simply **truncates** seconds and nanos.
3. `twelveHour=03:07 PM` uses a 12-hour formatter with `Locale.ENGLISH` and parses back accurately to 15:07.
4. `toSecondOfDay` and `ofSecondOfDay` map to the same value 34200 ↔ 09:30.
5. `minEqualsMidnight=true` because `LocalTime.MIN` and `LocalTime.MIDNIGHT` both represent 00:00.
6. The overnight window `22:00–06:00` contains 23:00 and 05:59 but excludes 06:00 due to the **exclusive end bound**.
7. The window `09:00–17:00` contains 12:00; a window with equal bounds is **empty under the demo policy**, rather than automatically meaning open 24 hours.
8. `Duration.between` only sees two LocalTimes on the same day, giving `-1420` minutes. When placed into `LocalDateTime` across two consecutive days, the duration is `20` minutes ending at `2026-01-02T00:10`.
9. `Clock.fixed` creates a stable time source enabling verification that local time in the Vietnam zone is 07:30 regardless of the host machine's clock.
10. `List<LocalTime>` sorts by time of day, producing `[08:30, 15:00]`. The two invalid cases `LocalTime.of(24,0)` and `LocalTime.parse("24:00")` are caught via exceptions and verified.

## 13. Error-Handling Checklist and Common Misconceptions

| Mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| Using `LocalTime` as an event timestamp | Loses date and zone | Use `Instant`/date-time with an appropriate zone |
| Comparing times with `==` | Value-based class; identity is not the contract | `equals` / `compareTo` |
| Thinking `23:50.plusMinutes(20)` adds a day | LocalTime wraps 24h and stores no date | Use `LocalDateTime` or `ZonedDateTime` |
| Calling `Duration.between(23:50,00:10)` expecting +20 min | Two LocalTimes do not know the next day | Include dates or an explicit 24h wrap policy |
| Checking an overnight shift with `start<=now && now<end` | Fails when `start>end` | Branch for cross-midnight windows |
| Assuming `start==end` always means open 24 hours | May mean empty window depending on business rules | Use an explicit flag/policy |
| Calling `LocalTime.of(24,0)` | Valid hours are only 0..23 | Move the boundary to the next day |
| Parsing all time strings with the default formatter | Input may not be ISO | Specify pattern and error policy |
| Confusing `HH` and `hh` | 12h differs from 24h and needs AM/PM | Choose a pattern with an explicit locale |
| Using `truncatedTo(MINUTES)` to "round" | It discards seconds | Write a dedicated rounding rule |
| Comparing `toSecondOfDay` when data has nanos | Drops sub-second precision | Use `compareTo` or nano-of-day |
| Calling `now()` in every test | Tests depend on host clock/zone | Inject `Clock`; use `Clock.fixed` |
| Storing `LocalTime` thinking it carries a zone | It stores no offset/zone | Store `ZoneId`/date when the domain requires it |
| Attaching date/zone while ignoring DST | Some local times do not exist or repeat | Check gaps/overlaps and business policy |
| Passing Unix epoch seconds to `ofSecondOfDay` | Different unit and origin | Use `Instant` then convert zone |
| Using server clock time instead of store time | Default zone may differ | Use a location-specific `ZoneId` |

### 13.1. Exceptions to Know

- `DateTimeException`: creating or modifying time with invalid fields, e.g., hour = 24.
- `DateTimeParseException` (subclass of `DateTimeException`): string cannot be parsed by the chosen formatter.
- `UnsupportedTemporalTypeException`: attempting an operation with a temporal field/unit not supported by `LocalTime`.
- `NullPointerException`: passing null to APIs requiring non-null objects such as formatter/clock/zone depending on the method.
- `ArithmeticException`: can occur in arithmetic/intermediate calculations involving extreme values per API contracts; do not assume no `long` operation can ever overflow.

For forms/APIs, catch errors **at the input scope** and convert them into structured validation errors rather than swallowing all `RuntimeException`s. For instance, if a user enters hour 25:00, return "hour must be from 00 to 23" instead of an internal stack trace.

### 13.2. Handling Missing Data

Java's `LocalTime` has no "special" sentinel value meaning "not entered"; `00:00` is a valid time, not an empty sentinel. In Java APIs, missing values can be represented with `Optional<LocalTime>` on return types or a clearly defined data model. Never use `LocalTime.MIDNIGHT` to represent missing data if midnight is a valid appointment time.

**Remember:** an immutable `LocalTime` does not mean every object containing it is immutable. A mutable DTO can still have its `LocalTime` reference field reassigned.

## 14. LocalTime Test Matrix

| Test group | Data | What to verify |
| --- | --- | --- |
| Minimum bound | `00:00` | `MIN` and `MIDNIGHT` are equal |
| Maximum bound | `23:59:59.999999999` | `MAX.plusNanos(1)` wraps to 00:00 |
| Invalid hour | `24:00` / `-1:00` | `of` throws exception |
| Invalid minute | `12:60` | `of` throws exception |
| Standard parse | `"09:30"` | `LocalTime.parse` succeeds |
| Invalid ISO parse | `"24:00"` / `"25:10"` | `DateTimeParseException` |
| Custom formatter | `"03:07 PM"` | Parse–format round trip yields 15:07 |
| Nanoseconds | `09:08:07.125` | No precision loss if formatter allows |
| Adding past midnight | 23:50 + 20 minutes | LocalTime becomes 00:10 without carrying date |
| Daytime window | [09:00,17:00) | 09:00 true, 17:00 false |
| Overnight window | [22:00,06:00) | 23:00 true; 05:59 true; 06:00 false |
| Equal-bounds window | [08:00,08:00) | Empty per illustrative policy |
| Duration without date | 23:50 → 00:10 | Negative under same-day model |
| Duration with date | 2026-01-01T23:50 → 2026-01-02T00:10 | 20 minutes |
| Zoned time | UTC Instant + `Asia/Ho_Chi_Minh` | Converts accurately to 07:30 |
| Fixed clock | `Clock.fixed(...)` | Tests do not depend on real clock |
| DB persistence | Round-trip precision | Nanos are not silently lost by driver/column |
| DST gap/overlap | Date and zone with offset change | Clear policy for resolving ambiguous local times |

Do not write assertions comparing `LocalTime.now()` to a fixed time. If you must test "within the current window", inject Clock and use a fixed Instant to test just before, right at, and just after the boundary.

### 14.1. Test the Contract Rather Than Internal Details

`LocalTime` is value-based; unit tests should compare `equals`/`compareTo` and fields, not assert **identity** `a == b`. Likewise, do not rely on `toString()` always printing the exact number of fractional digits the UI expects: `toString()` formats compactly according to value, whereas interchange/display formats should be defined with `DateTimeFormatter`.

## 15. Self-Practice Exercises with Solutions

**Exercise 1.** Create the time 07:05 and format it as an `HH:mm` string.

```java
LocalTime t = LocalTime.of(7, 5);
String text = t.format(DateTimeFormatter.ofPattern("HH:mm"));
// "07:05"
```

This illustrative snippet is inside a method that has imported `java.time.*` and `java.time.format.*`.

**Exercise 2.** What does `LocalTime.of(23,55).plusMinutes(10)` equal? Does it know the date?

**Answer:** `00:05`; it does not know the date. If you need the next day, operate on `LocalDateTime` or `ZonedDateTime` with a date.

**Exercise 3.** A store has shift `[22:00,06:00)`. Are 05:59 and 06:00 inside the shift?

**Answer:** 05:59 is inside the shift; 06:00 is not (end-exclusive).

**Exercise 4.** In a system, does `[08:00,08:00)` mean open 24 hours or closed all day?

**Answer:** You cannot deduce it from two equal LocalTimes alone. That is a **business decision**. The example in Section 7 defines it as an empty window; if the system supports 24/7 opening, store an explicit status.

**Exercise 5.** Why does `Duration.between(LocalTime.of(23,50),LocalTime.of(0,10))` not return 20 minutes?

**Answer:** Because LocalTime has no date, and in chronological order within the same day, 00:10 is before 23:50. To get 20 minutes, you need two consecutive dates or an explicit 24-hour wrap policy.

**Exercise 6.** What does `09:08:07.125` become when calling `truncatedTo(ChronoUnit.MINUTES)`?

**Answer:** `09:08`. This is truncation, not rounding.

**Exercise 7.** How do you obtain the local time corresponding to an `Instant` in `Asia/Ho_Chi_Minh`?

```java
LocalTime view = LocalTime.ofInstant(
        instant, ZoneId.of("Asia/Ho_Chi_Minh"));
```

This illustrative snippet requires an `Instant instant` variable and appropriate imports. Do not use `LocalTime.ofSecondOfDay(instant.getEpochSecond())`.

**Exercise 8.** Can two LocalTimes that are equal via `equals` be compared with `==`?

**Answer:** No. As a value-based class, the API requires comparing values with `equals`; identity should not be relied upon.

**Exercise 9.** Can `LocalTime` determine whether "08:30 in Paris on a DST transition day" is a unique Instant?

**Answer:** A LocalTime alone is not enough. You need a date and `ZoneId`; for times in a gap or overlap, check zone rules and apply policy when attaching date and time.

**Exercise 10.** An app stores `LocalTime.of(0,0)` to represent "no time selected". Is there a problem?

**Answer:** Yes: midnight is a valid time. Represent missing data with a separate state or `Optional<LocalTime>` in appropriate APIs.

**Exercise 11.** Does `LocalTime.of(8,0).plusHours(24)` differ from `08:00`?

**Answer:** No; the result is still 08:00. It does not record that one day has passed.

**Exercise 12.** Why inject `Clock` when testing code that uses `LocalTime.now()`?

**Answer:** So tests do not depend on the JVM's clock and time zone at runtime; `Clock.fixed` yields repeatable results and boundary test cases.

## 16. Pre-Production Decision Checklist

- [ ] Is the data a **time of day** or an **event/timestamp with a date**? If an event, do not use a standalone LocalTime.
- [ ] Is a time zone/UTC offset needed? If so, choose an appropriate date-time type and retain `ZoneId` when business rules require it.
- [ ] Are `hour/minute/second/nano` inputs validated, avoiding hour 24 or second 60?
- [ ] Do input strings have an explicit formatter and contract, without accidentally relying on default locale/format?
- [ ] Have you distinguished between seconds merely hidden in **display** versus actually **truncated/rounded**?
- [ ] Do `plus`/`minus` operations need to carry a date? If so, convert to a date-time type first.
- [ ] If opening/closing hours exist, have `[start,end)` bounds, overnight shifts, and `start==end` been defined?
- [ ] If weekdays, holidays, or location-based schedules apply, are date and zone included in the model?
- [ ] When computing actual `Duration`, are dates/zones or `Instant` used, especially across DST?
- [ ] When reading the current time, are `ZoneId` specified and `Clock` injected for deterministic tests?
- [ ] For DB/JSON persistence, have precision, format, zone assumptions, and round-trips been verified?
- [ ] Is `LocalTime.MIDNIGHT` clearly separated from missing data (null/`Optional`)?
- [ ] Have empty cases, `00:00` and `23:59:59.999999999` boundaries, invalid parses, and overnight shifts been tested?
- [ ] Do tests compare **values** (`equals`/`compareTo`) rather than object identity?
- [ ] Have you avoided assuming every local wall-clock day is always 24 real hours in zones with DST?

## Official References Still Applicable

- [Oracle JDK 25 — LocalTime: creation, parsing, plus/minus, comparison, precision, atDate, atOffset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalTime.html)
- [Oracle JDK 25 — DateTimeFormatter and time patterns](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle JDK 25 — Clock, fixing an Instant for unit tests, and choosing a ZoneId](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html)
- [Oracle JDK 25 — Duration: time spans on temporal types](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html)
- [Oracle JDK 25 — LocalDateTime and combining date + time](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDateTime.html)
- [Oracle JDK 25 — ZoneId and rules for converting Instant to regional time](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html)
- [Oracle JDK 25 — ZonedDateTime and zone rules / gap / overlap issues](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html)

**Core takeaway:** `LocalTime` represents **a position on a wall clock within a day**, not "seconds since epoch" and not an absolute point in time. Use it for opening hours, cutoffs, and recurring time-of-day schedules; combine it with a date and zone when real scheduling is needed, and use a fixed `Clock` for reliable testing.
