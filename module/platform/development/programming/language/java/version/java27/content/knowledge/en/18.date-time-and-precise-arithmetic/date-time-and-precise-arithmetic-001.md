# Instant, LocalDate, LocalTime, and LocalDateTime in Java 27

When writing Java 27 applications, the question "what time is it right now?" is fundamentally different from "what is the customer's date of birth?" or "does the appointment take place at 09:00 Hanoi time?". Choosing the wrong temporal data type can cause an application to display the wrong time zone, miscalculate durations, or store a scheduled appointment that cannot be resolved to an actual point in time.

The `java.time` package provides **immutable** types designed for different needs. In this lesson, the four foundational types are:

- `Instant` — an **instant on the timeline** that can be compared globally.
- `LocalDate` — a **calendar date**, without time-of-day or time zone.
- `LocalTime` — a **time of day**, without date or time zone.
- `LocalDateTime` — a **local date and time**, still **without a time zone or offset**.

This lesson belongs to the chapter **Date, Time, and Precise Arithmetic**, in the module **Java 27 and Related Knowledge**. The content uses stable, current Java SE 27 APIs and does not rely on legacy date/time handling approaches. The goal is to choose the right type, create/format/compute values accurately, and understand when `ZoneId`, `ZoneOffset`, or `Clock` must be supplied.

## 1. Mental Model: "Instant on the Timeline" vs. "Date and Time on a Clock"

Consider an event occurring at the following instant:

```text
2026-11-27T03:15:30Z
```

The `Z` suffix denotes a UTC offset of zero. The exact same instant can be displayed in Vietnam as:

```text
2026-11-27 10:15:30  (Asia/Ho_Chi_Minh, UTC+07:00)
```

Both representations refer to the **same event**, not two events seven hours apart. Conversely, the string `2026-11-27T10:15:30` **has no time zone**, so by itself it is insufficient to determine an absolute point in time.

| Type | What does it contain? | What does it omit? | Example value | Suitable use cases |
| --- | --- | --- | --- | --- |
| `Instant` | A point on the timeline, represented up to nanosecond resolution | Display time zone, specific calendar date/time | `2026-11-27T03:15:30Z` | Event timestamps, audit logs, start/end instants |
| `LocalDate` | Year, month, and day in the ISO calendar | Hour, minute, second, offset, time zone | `2026-11-27` | Date of birth, daily payment due date, holidays |
| `LocalTime` | Hour, minute, second, and fraction of second | Date, offset, time zone | `09:30:00` | Daily opening hours, time displayed in a schedule |
| `LocalDateTime` | Date + time in the ISO calendar | Offset, time zone, a unique instant | `2026-11-27T09:30:00` | Appointments at a location whose time zone is known separately, local wall-clock data |

These are not four levels of "more detail" of the same type. `Instant` and `LocalDateTime` answer **two different questions**: *when did an event happen on the timeline?* and *what date and time might a clock at a place show?*

> **First rule:** If data is used to identify or compare when an event occurred across the system, consider `Instant`. If data belongs to a local calendar or wall clock and intentionally does not carry time-zone information yet, use the corresponding `Local...` type.

## 2. `Instant` — An Absolute Point in Time

`java.time.Instant` represents a point on the timeline, based on the number of seconds since the epoch plus nanoseconds within the second. The epoch is:

```text
1970-01-01T00:00:00Z
```

Common ways to create an `Instant`:

```java
import java.time.Instant;

Instant epoch = Instant.EPOCH;
Instant parsed = Instant.parse("2026-11-27T03:15:30Z");
Instant fromSeconds = Instant.ofEpochSecond(1_000L);
Instant fromMillis = Instant.ofEpochMilli(1_000L);

System.out.println(epoch);       // 1970-01-01T00:00:00Z
System.out.println(fromSeconds); // 1970-01-01T00:16:40Z
System.out.println(fromMillis);  // 1970-01-01T00:00:01Z
```

Pay attention to the unit difference: `ofEpochSecond(1_000)` is **1,000 seconds**, whereas `ofEpochMilli(1_000)` is **1,000 milliseconds = 1 second**. Confusing seconds with milliseconds is a common bug when integrating APIs and databases.

### 2.1. Getting the Current Instant

```java
Instant now = Instant.now();
```

`Instant.now()` reads the system clock; the result does not depend on whether date/time is displayed in Vietnam or another country. An `Instant` can be formatted as an ISO-8601 string, typically with the `Z` suffix.

For logic that requires testing, you should **pass a `Clock` into methods** instead of reading the system time in many places:

```java
import java.time.Clock;
import java.time.Instant;

static Instant createdAt(Clock clock) {
    return Instant.now(clock);
}
```

In tests, you can use `Clock.fixed(...)` so every call returns the same instant. Testing is covered in detail in a later section.

### 2.2. Representation Precision vs. Clock Precision

`Instant` supports fractional seconds down to the **nanosecond**:

```java
Instant precise = Instant.parse("2026-11-27T03:15:30.123456789Z");

System.out.println(precise.getNano()); // 123456789
```

This does **not** mean the operating system clock or every database provides nanosecond precision. Actual resolution and accuracy depend on the time source and storage system.

`toEpochMilli()` converts an instant to milliseconds since the epoch and can **lose sub-millisecond precision**:

```java
long milliseconds = precise.toEpochMilli();
```

In addition, for an `Instant` very far from the epoch, converting to `long` milliseconds can overflow and throw `ArithmeticException`. If a system needs to preserve nanosecond precision, choose an appropriate schema/storage type rather than assuming a single epoch-milliseconds column.

### 2.3. Arithmetic and Comparing `Instant` Values

```java
import java.time.Duration;
import java.time.Instant;

Instant start = Instant.parse("2026-11-27T03:00:00Z");
Instant end = start.plusSeconds(90);

System.out.println(end);                         // 2026-11-27T03:01:30Z
System.out.println(start.isBefore(end));         // true
System.out.println(Duration.between(start, end)); // PT1M30S
```

This is a natural way to measure **elapsed time** between two events. With timestamps taken from the system clock, elapsed-time calculations can be affected by clock adjustments; for performance benchmarking within the **same process**, `System.nanoTime()` may be a more appropriate monotonic timing API. Never use `System.nanoTime()` as a calendar-meaningful timestamp.

## 3. `LocalDate` — Calendar Date Without Time

`LocalDate` represents a date in the **ISO-8601** calendar system with year, month, and day fields. It carries neither time-of-day nor time zone.

```java
import java.time.LocalDate;
import java.time.Month;

LocalDate invoiceDate = LocalDate.of(2026, 11, 27);
LocalDate birthday = LocalDate.of(2000, Month.MARCH, 15);
LocalDate parsed = LocalDate.parse("2026-11-27");

System.out.println(invoiceDate);          // 2026-11-27
System.out.println(birthday.getMonth());  // MARCH
System.out.println(parsed.getDayOfMonth()); // 27
```

A `LocalDate.of(2026, 11, 27)` value does not change whether the application runs on a machine in Tokyo, Hanoi, or New York. If a "date of birth" is a calendar date on official documents, storing it as an `Instant` at UTC midnight is usually the **wrong model**: when displayed in another time zone, the date can shift.

### 3.1. Java Validates Date Validity

```java
LocalDate leapDay = LocalDate.of(2024, 2, 29); // Valid

// Throws DateTimeException: 2026 does not have February 29.
// LocalDate invalid = LocalDate.of(2026, 2, 29);
```

You do not need to write your own lookup table of days per month to construct a valid `LocalDate`. Java handles leap years and ISO calendar rules.

### 3.2. Adding and Subtracting Days, Months, and Years

```java
LocalDate date = LocalDate.of(2026, 1, 31);

System.out.println(date.plusDays(1));  // 2026-02-01
System.out.println(date.plusMonths(1)); // 2026-02-28
System.out.println(date.minusWeeks(1)); // 2026-01-24
```

A month does not always have 30 days. When adding one month to January 31 and the target month has only 28 days, `LocalDate.plusMonths(1)` adjusts to the **last valid day of the target month**.

Specific business rules must be defined for invoicing, interest, and renewal dates: "add one calendar month" is not necessarily the same as "add 30 days".

### 3.3. Adding Years to a Leap Day

```java
LocalDate leapBirthday = LocalDate.of(2024, 2, 29);
System.out.println(leapBirthday.plusYears(1)); // 2025-02-28
```

This is the API's clamping rule for invalid dates. However, if business rules require celebrating a February 29 birthday on **March 1** in non-leap years, you must implement that rule explicitly; do not confuse library defaults with business policy.

### 3.4. Combining a Date with a Time of Day

```java
import java.time.LocalDateTime;
import java.time.LocalTime;

LocalDate workDay = LocalDate.of(2026, 11, 27);
LocalTime opening = LocalTime.of(9, 30);

LocalDateTime openingDateTime = workDay.atTime(opening);
System.out.println(openingDateTime); // 2026-11-27T09:30
```

`atTime(...)` combines two local components. It **does not attach a time zone** and does not produce an `Instant`.

## 4. `LocalTime` — Time of Day Without Date

`LocalTime` represents hour, minute, second, and nanosecond within a **24-hour local clock day**, without a date or time zone.

```java
import java.time.LocalTime;

LocalTime opening = LocalTime.of(8, 30);
LocalTime closing = LocalTime.of(17, 45);
LocalTime parsed = LocalTime.parse("09:15:30");

System.out.println(opening);          // 08:30
System.out.println(closing.isAfter(opening)); // true
System.out.println(parsed.getSecond());      // 30
```

This is suitable for expressing "the store opens at 08:30" on a regular schedule. A `LocalTime` alone does **not** tell you which point on the timeline that time corresponds to.

### 4.1. Adding Hours Can Wrap Past Midnight

```java
LocalTime time = LocalTime.of(23, 50);

System.out.println(time.plusMinutes(20)); // 00:10
```

The result wraps around to the start of the day because `LocalTime` **does not store a date**. If the requirement is "20 minutes after 23:50 on 2026-11-27", use `LocalDateTime` or a zoned type so the **date is not lost**.

### 4.2. Night Shift Hours Need Date Information

```java
LocalTime start = LocalTime.of(22, 0);
LocalTime end = LocalTime.of(6, 0);

System.out.println(end.isBefore(start)); // true
```

This does not mean the shift has a negative duration. It only means 06:00 comes before 22:00 on **the same wall clock within a day**. An overnight shift requires start/end dates or an explicit "next-day shift" rule.

```java
LocalDate day = LocalDate.of(2026, 11, 27);

LocalDateTime startsAt = day.atTime(start);
LocalDateTime endsAt = day.plusDays(1).atTime(end);
```

These two values are sufficient to describe the shift in local time; if you need to compute **actual elapsed time** across daylight saving time transitions in a region, you must also specify the time zone and convert to absolute instants.

## 5. `LocalDateTime` — Date and Time Without a Time Zone

`LocalDateTime` combines the components of `LocalDate` and `LocalTime`:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

LocalDateTime meeting = LocalDateTime.of(2026, 11, 27, 9, 30);
LocalDateTime parsed = LocalDateTime.parse("2026-11-27T09:30:00");
LocalDateTime combined = LocalDate.of(2026, 11, 27)
        .atTime(LocalTime.of(9, 30));

System.out.println(meeting);             // 2026-11-27T09:30
System.out.println(meeting.equals(parsed)); // true
System.out.println(meeting.equals(combined)); // true
```

These values are equal because they hold the same date and time fields, even though they were created differently.

**Key takeaway:** `LocalDateTime` **does not contain** a `ZoneId`, `ZoneOffset`, or an absolute timestamp. From `2026-11-27T09:30` alone, you cannot tell when the event occurred in UTC.

### 5.1. Do Not Use `LocalDateTime` as an Absolute Timestamp

Suppose two systems both record:

```text
2026-11-27T09:30
```

If system A is in `Asia/Ho_Chi_Minh` and system B is in `Europe/Paris`, the two actual instants are **not the same**. Sorting the two strings or two `LocalDateTime` instances cannot substitute for comparing instants from different regions.

If the domain needs to record **when an event actually happened**, store an `Instant` (or an offset-aware type appropriate for the schema), and convert to the viewer's time zone only for display.

### 5.2. Adding and Subtracting Local Date-Times

```java
LocalDateTime end = LocalDateTime
        .of(2026, 12, 31, 23, 30)
        .plusHours(2);

System.out.println(end); // 2027-01-01T01:30
```

Unlike `LocalTime`, `LocalDateTime` preserves the date, so it can roll over into the new year. However, this addition happens on the **local calendar timeline**, without accounting for time-zone offset changes.

## 6. Creating Objects with `now()` and Using `Clock` for Deterministic Results

All four types have factory methods to obtain the corresponding current value:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

Instant instant = Instant.now();
LocalDate today = LocalDate.now();
LocalTime currentTime = LocalTime.now();
LocalDateTime localNow = LocalDateTime.now();
```

The no-argument `Local...now()` methods use the system's default time zone. If the same program runs on a server in UTC and a laptop in Vietnam, the resulting local date/time may differ at the exact same instant.

When the time zone is a business requirement, pass it explicitly:

```java
import java.time.ZoneId;

ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate todayInVietnam = LocalDate.now(vietnam);
LocalTime timeInVietnam = LocalTime.now(vietnam);
LocalDateTime localNowInVietnam = LocalDateTime.now(vietnam);
```

For applications that require **repeatable testing**, pass a `Clock` instead of reading the environment directly everywhere:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-27T03:15:30Z"),
        ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(Instant.now(fixed));       // 2026-11-27T03:15:30Z
System.out.println(LocalDate.now(fixed));     // 2026-11-27
System.out.println(LocalTime.now(fixed));     // 10:15:30
System.out.println(LocalDateTime.now(fixed)); // 2026-11-27T10:15:30
```

All values are derived from the **same fixed instant**, while the three `Local` types are interpreted in the `Clock`'s time zone.

### 6.1. Example of a Testable Method

```java
import java.time.Clock;
import java.time.LocalDate;

static boolean isExpired(LocalDate dueDate, Clock clock) {
    return LocalDate.now(clock).isAfter(dueDate);
}
```

Under the rule "expires after the due date", the code above returns `true` **only when the current date is strictly after `dueDate`**. If the contract is "expires at the start of the due date", a different policy must be used.

The crucial point: the business rule must specify **which time zone defines the current date**, and the clock supplies that time zone. Tests use `Clock.fixed` to verify behavior clearly before and after the date boundary.

## 7. Connecting the Types: `ZoneId`, `ZoneOffset`, and `ZonedDateTime`

The four types in this lesson address different needs; when you want to convert a local date-time value into an absolute instant, you need a **time-zone context**.

- `ZoneId` such as `Asia/Ho_Chi_Minh` or `Europe/Paris` identifies a region with a **set of historical and future offset rules**. Rules can be updated via the JDK's time-zone database.
- `ZoneOffset` such as `+07:00` represents **a fixed offset from UTC**, without carrying all historical rules of a region.
- `ZonedDateTime` combines a local date-time with a zone, allowing an instant to be determined once zone rules and special-case handling are resolved.

### 7.1. From `Instant` to Local Date and Time in a Region

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant event = Instant.parse("2026-11-27T03:15:30Z");
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime displayed = event.atZone(vietnam);

System.out.println(displayed);
// 2026-11-27T10:15:30+07:00[Asia/Ho_Chi_Minh]

System.out.println(displayed.toLocalDate());     // 2026-11-27
System.out.println(displayed.toLocalTime());     // 10:15:30
System.out.println(displayed.toLocalDateTime()); // 2026-11-27T10:15:30
```

In this example, `event` is the canonical point in time to store or compare. The `displayed` value shows how a user in Vietnam views that same instant.

You can also obtain a `LocalDateTime` directly from an `Instant` with a known zone:

```java
LocalDateTime local = LocalDateTime.ofInstant(event, vietnam);
```

### 7.2. From `LocalDateTime` to `Instant` Requires Adding a Time Zone

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime meeting = LocalDateTime.of(2026, 11, 27, 9, 30);
ZoneId meetingZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant scheduledAt = meeting.atZone(meetingZone).toInstant();

System.out.println(scheduledAt); // 2026-11-27T02:30:00Z
```

There is no meaningful no-argument `meeting.toInstant()` conversion: `LocalDateTime` itself lacks an offset. `atZone(meetingZone)` is the step that applies time-zone policy to create a `ZonedDateTime`, from which the `Instant` is then extracted.

If an appointment record needs to remain valid across years, you should retain both the **local time and the business `ZoneId`** along with the DST-handling policy. Storing only a fixed offset sometimes cannot represent future changes to time-zone rules.

### 7.3. Do Not Equate a Region `ZoneId` with a Fixed Offset

`ZoneId.of("Asia/Ho_Chi_Minh")` carries a region identifier; `ZoneOffset.ofHours(7)` carries only the offset `+07:00`. At the time of the example, the two interpretations may coincide, but conceptually they are not equivalent.

Especially in regions with daylight saving time, a single offset cannot describe clock transitions. Prefer a **region-based `ZoneId`** when business logic refers to "local time at a location" (such as a meeting in New York), and `ZoneOffset` when data is genuinely defined by a specific offset.

## 8. Gaps and Overlaps During Daylight Saving Time (DST)

A `LocalDateTime` does not always map **uniquely** to an `Instant` in regions with seasonal offset changes.

Two cases must be considered:

1. **Gap (nonexistent time):** clocks jump forward; some local times are skipped.
2. **Overlap (ambiguous/repeated time):** clocks move back; the same local time occurs twice at two different offsets.

Example using DST rules for `America/New_York` in 2026:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId newYork = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
```

- `2026-03-08 02:30` falls in the **skipped hour** under current New York rules. When calling `gap.atZone(newYork)`, the API by default shifts the local date-time forward by the duration of the gap to produce a valid instant.
- `2026-11-01 01:30` falls in the **hour that occurs twice**. When calling `overlap.atZone(newYork)`, the API by default picks the earlier of the two valid offsets (typically the summer offset on the first occurrence). You can select the second occurrence via `withLaterOffsetAtOverlap()` on `ZonedDateTime`.

You can inspect valid offsets **before** deciding:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

static List<ZoneOffset> validOffsets(
        LocalDateTime local, ZoneId zone) {
    return zone.getRules().getValidOffsets(local);
}
```

Interpreting the result:

- `0` valid offsets: the local time falls in a **gap**.
- `1` valid offset: the local date-time maps unambiguously.
- `2` valid offsets: **overlap**; an occurrence must be chosen.

In critical scheduling systems, you should not assume every `LocalDateTime` is valid and unique. Define how to handle gaps/overlaps: reject them, ask the user to choose, or apply an explicit business rule. Time-zone rules can change with tzdb data updates, so these cases should be tested in real target environments.

## 9. Comparison and Equality

All four types are immutable values; when comparing contents, use `equals`, `compareTo`, `isBefore`, or `isAfter` instead of `==`.

```java
import java.time.Instant;
import java.time.LocalDate;

LocalDate a = LocalDate.of(2026, 11, 27);
LocalDate b = LocalDate.parse("2026-11-27");

System.out.println(a.equals(b)); // true
System.out.println(a.isBefore(b)); // false

Instant first = Instant.parse("2026-11-27T03:00:00Z");
Instant second = Instant.parse("2026-11-27T03:30:00Z");

System.out.println(first.isBefore(second)); // true
```

`==` only checks whether two references point to the **exact same instance**. Java does not guarantee that two calls constructing equal date/time values return the same object identity; the `java.time` classes covered here are *value-based classes* and should not be used with identity comparisons or synchronization locks.

**Compare the right "kind of time":**

- `Instant` is compared on the global timeline.
- `LocalDate` is compared by calendar date.
- `LocalTime` is compared by time within a standard day, without knowing yesterday/tomorrow.
- `LocalDateTime` is compared by **local** date + time pair, not on a global timeline.

If two `LocalDateTime` values come from different regions, convert them to a common absolute reference with the appropriate zone/offset **before** deciding which event occurred earlier.

## 10. `Duration` and `Period` — Elapsed Time vs. Calendar Amounts

To compute accurately, distinguish between:

- `Duration`: an amount of time in **seconds and nanoseconds**; suitable for elapsed time.
- `Period`: an amount in **calendar years, months, and days**; suitable for schedules, due dates, and calendar age.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.Period;

Instant start = Instant.parse("2026-11-27T03:00:00Z");
Instant end = start.plusSeconds(90);
Duration elapsed = Duration.between(start, end);

System.out.println(elapsed.toSeconds()); // 90

LocalDate startDate = LocalDate.of(2026, 11, 27);
LocalDate dueDate = startDate.plusMonths(1);
Period calendarGap = Period.between(startDate, dueDate);

System.out.println(dueDate);          // 2026-12-27
System.out.println(calendarGap);      // P1M
```

### 10.1. A Calendar Day Is Not Always 24 Hours Long

In a region with DST, the following two additions can produce **different local times**:

```java
import java.time.Duration;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime beforeChange = ZonedDateTime.of(
        2026, 3, 7, 12, 0, 0, 0,
        ZoneId.of("America/New_York")
);

ZonedDateTime nextCalendarDay =
        beforeChange.plus(Period.ofDays(1));

ZonedDateTime after24Hours =
        beforeChange.plus(Duration.ofDays(1));
```

Under 2026 New York DST rules, `nextCalendarDay` represents **noon on the next calendar day**, whereas `after24Hours` is **exactly 24 hours elapsed** and lands at 13:00 on the local clock.

Therefore:

- If the business rule is "tomorrow at 12:00 store time", prefer zone-aware calendar operations.
- If the business rule is "expires exactly 24 hours after creation", operating on `Instant` with `Duration.ofHours(24)` is usually clearer.

Do not replace one month with `Duration.ofDays(30)` when the actual requirement is **one calendar month**.

### 10.2. Computing Date and Time Differences with `ChronoUnit`

`ChronoUnit` is useful when the question is "how many complete units?":

```java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

LocalDate first = LocalDate.of(2026, 11, 27);
LocalDate second = LocalDate.of(2026, 12, 1);

long days = ChronoUnit.DAYS.between(first, second);
System.out.println(days); // 4
```

With `LocalTime`, computing a difference does not automatically infer whether midnight was crossed:

```java
import java.time.Duration;
import java.time.LocalTime;

Duration delta = Duration.between(
        LocalTime.of(23, 30),
        LocalTime.of(0, 30)
);

System.out.println(delta); // PT-23H
```

To compute "from 23:30 today to 00:30 tomorrow", include the **date** in both endpoints and calculate with the appropriate temporal type; if DST is involved, also specify the zone.

## 11. Parsing: Turning Strings into the Right Data Types

Each class provides a `parse(...)` method for its corresponding standard ISO representation:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

Instant instant = Instant.parse("2026-11-27T03:15:30Z");
LocalDate date = LocalDate.parse("2026-11-27");
LocalTime time = LocalTime.parse("10:15:30");
LocalDateTime dateTime = LocalDateTime.parse("2026-11-27T10:15:30");
```

Do not assume an ISO string containing an offset can be parsed directly with default `LocalDateTime.parse(...)` like a pure local string. When input contains an offset or zone, choose the corresponding type and formatter (such as `OffsetDateTime` or `ZonedDateTime`), and convert afterward as needed.

### 11.1. Formatting for Display Requirements

`DateTimeFormatter` is an immutable and thread-safe API for parsing and formatting date/time data.

```java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("dd/MM/uuuu HH:mm", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDateTime appointment = LocalDateTime.of(2026, 11, 27, 10, 15);

String text = appointment.format(formatter);
LocalDateTime parsed = LocalDateTime.parse(text, formatter);

System.out.println(text);    // 27/11/2026 10:15
System.out.println(parsed);  // 2026-11-27T10:15
```

The pattern `dd/MM/uuuu HH:mm` describes day/month/ISO-year hour:minute. Distinguish carefully:

- `MM`: **month**, whereas `mm`: **minute**.
- `HH`: hour 00–23; `hh`: hour 01–12, requiring AM/PM context.
- `uuuu`: *proleptic year*, useful in strict parsing; `yyyy` has *year-of-era* semantics and may require era information in some strict parsing setups.
- `YYYY` is **week-based year**, not the regular calendar year; misusing it can display the wrong year on dates near New Year.

Do not treat a display-oriented date/time pattern as a guaranteed stable wire/storage format. For data exchanged between services, prefer explicit ISO formats with offset/zone matching the contract.

### 11.2. Handling Invalid Input

```java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

static LocalDate parseDate(String input) {
    try {
        return LocalDate.parse(input);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
                "Date must follow valid yyyy-MM-dd format", ex
        );
    }
}
```

A string like `2026-02-29` is invalid because 2026 is not a leap year. Distinguish between:

1. **Invalid format** (for example `27-11-2026` when ISO is required).
2. **Invalid calendar value** (for example Feb 29 in a non-leap year).
3. **Missing time-zone context** when the business operation requires an absolute instant.

A formatter checks syntax and date/time field values according to its resolver style; it does not decide scheduling policies, time zones, or DST handling on behalf of the application.

## 12. Immutability, Thread Safety, and Model Limits

`Instant`, `LocalDate`, `LocalTime`, and `LocalDateTime` are all **immutable and thread-safe** by API contract. Operations such as `plus...` or `with...` return a new result value without modifying the original object.

```java
import java.time.LocalDate;

LocalDate original = LocalDate.of(2026, 11, 27);
LocalDate next = original.plusDays(1);

System.out.println(original); // 2026-11-27
System.out.println(next);     // 2026-11-28
```

This is an advantage when passing values across application layers. However, a record/entity containing a `LocalDateTime` can still be **mutable** if the entity itself allows modifying fields or related state; immutability of temporal values does not automatically make system-wide operations atomic.

Additional notes:

- Do not use `==` as a value comparison; use `equals` or comparison methods.
- Do not synchronize on value-based instances with `synchronized(dateTime)`; use application-level synchronization mechanisms.
- Do not infer from the name `LocalDateTime` that the object can determine a time zone or handle DST on its own.
- Time zones belong to business configuration data, not always to the server's default settings.

## 13. Designing Temporal Data in APIs and Databases

Choose types by the **meaning of the data column**, not merely by the shape of an input string.

| Business data | Java type to consider | Information to preserve |
| --- | --- | --- |
| When an event occurred | `Instant` | Absolute point in time; storage precision convention |
| Date of birth or holiday | `LocalDate` | Calendar date, without attaching UTC |
| Daily store opening hours | `LocalTime` | Time of day **and** store zone managed elsewhere |
| Meeting "09:30 in New York" | `LocalDateTime` + `ZoneId`, or `ZonedDateTime` | Local time, region, and DST rules |
| Deadline "after exactly 90 minutes" | `Instant` + `Duration` | Elapsed time |
| Renewal "add one calendar month" | `LocalDate` + `Period`/`plusMonths` | Calendar rules, end-of-month clamping |
| Instant received from an API with `+07:00` offset | `OffsetDateTime` or parsed to `Instant` depending on goal | Source offset if needed, instant if comparing |

### 13.1. Do Not Let a "timestamp" Column Name Hide Semantics

Database management systems differ in how they handle `DATE`, `TIME`, `TIMESTAMP`, and timezone-aware/naive types. Do not assume "a database timestamp column" is always equivalent to `Instant`, or that "a timezone-less column" is always safe when an actual instant is required.

To avoid misunderstandings, explicitly establish:

1. Is the stored value an **absolute instant** or a **local date-time**?
2. If it is local time, where is the zone/offset stored and validated?
3. Does the JDBC/ORM layer silently apply the JVM or database time zone?
4. Is storage precision seconds, milliseconds, microseconds, or nanoseconds?
5. When displaying to users in different time zones, what is the conversion rule?
6. Do future appointment records need to retain a *ZoneId* to adapt when DST rules change?

Merely calling `LocalDateTime.toString()` and storing it as "UTC" is semantically wrong: it carries no UTC information at all.

### 13.2. APIs Accepting User Input

A clear communication pattern for appointments:

```text
localDateTime: "2026-11-27T09:30:00"
zoneId: "Asia/Ho_Chi_Minh"
```

The application validates the zone and gap/overlap rules, then computes `Instant` when scheduling or auditing. If the client sends an absolute point in time, you can accept an ISO string with `Z`/offset and parse with the appropriate type.

If the contract only calls for a "date", such as a date of birth, **do not force the client to send a midnight timestamp**.

## 14. Complete Deterministic Java 27 Example

The following program demonstrates all four types in a single workflow: obtaining an instant from `Clock.fixed`, viewing the date/time in Vietnam, building a local appointment, converting it to an instant for storage, and formatting it for display.

Create the file `DateTimeTypesDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class DateTimeTypesDemo {

    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-27T03:15:30Z"),
                vietnam
        );

        Instant eventTime = Instant.now(clock);
        LocalDate today = LocalDate.now(clock);
        LocalTime localTime = LocalTime.now(clock);
        LocalDateTime localDateTime = LocalDateTime.now(clock);

        System.out.println("Instant: " + eventTime);
        System.out.println("Date: " + today);
        System.out.println("Time: " + localTime);
        System.out.println("DateTime: " + localDateTime);

        LocalDate appointmentDay = LocalDate.of(2026, 12, 31);
        LocalTime appointmentClock = LocalTime.of(9, 30);

        LocalDateTime appointment =
                LocalDateTime.of(appointmentDay, appointmentClock);

        Instant appointmentInstant = appointment
                .atZone(vietnam)
                .toInstant();

        DateTimeFormatter viewFormat = DateTimeFormatter
                .ofPattern("dd/MM/uuuu HH:mm", Locale.ROOT);

        System.out.println("Appointment: "
                + appointment.format(viewFormat));
        System.out.println("Appointment UTC: " + appointmentInstant);

        LocalDate monthEnd = LocalDate.of(2026, 1, 31)
                .plusMonths(1);
        LocalTime afterMidnight = LocalTime.of(23, 50)
                .plusMinutes(20);

        System.out.println("After month: " + monthEnd);
        System.out.println("After midnight: " + afterMidnight);
    }
}
```

Compile and run with JDK 27:

```bash
javac -encoding UTF-8 DateTimeTypesDemo.java
java DateTimeTypesDemo
```

Output:

```text
Instant: 2026-11-27T03:15:30Z
Date: 2026-11-27
Time: 10:15:30
DateTime: 2026-11-27T10:15:30
Appointment: 31/12/2026 09:30
Appointment UTC: 2026-12-31T02:30:00Z
After month: 2026-02-28
After midnight: 00:10
```

Analysis:

1. `Clock.fixed` keeps the UTC instant constant, so output does not depend on when the program is actually executed.
2. The three local types read the time zone from the clock (`Asia/Ho_Chi_Minh`), producing 10:15:30 when the instant is 03:15:30Z.
3. `LocalDate.of(...)` and `LocalTime.of(...)` are combined into a `LocalDateTime` for the appointment, not yet an absolute timestamp.
4. `appointment.atZone(vietnam).toInstant()` applies the zone and yields the instant to store or compare.
5. `DateTimeFormatter` handles display; it does not mutate the date/time object.
6. `plusMonths(1)` adjusts January 31 to the valid date 2026-02-28 instead of rigidly adding 30 days.
7. `LocalTime.plusMinutes(20)` wraps back to 00:10 because it holds no date information.

The demo avoids calling `now()` directly so output can be verified deterministically. In production, you can construct `Clock.system(zone)` and pass it to components that need the current time.

## 15. Common Pitfalls and Fixes

| Pitfall or assumption | Consequence | Resolution |
| --- | --- | --- |
| Using `LocalDateTime` as a UTC timestamp without storing zone/offset | Cannot determine the actual instant | Use `Instant` for events, or store time-zone info alongside local time |
| Using `Instant` to represent a date of birth | Time-zone conversion can shift the date | Use `LocalDate` |
| Calling `LocalDateTime.now()` on a server without specifying a zone | Result depends on server configuration | Pass `ZoneId`/`Clock` explicitly |
| Taking `LocalTime`, adding past midnight, and assuming next day | `LocalTime` does not contain a date | Use `LocalDateTime` or a zoned type |
| Assuming every day always has 24 hours | Incorrect across DST | Distinguish `Period.ofDays(1)` from `Duration.ofDays(1)` |
| Adding 30 days when the rule is "add one month" | Wrong for 28/29/31-day months and leap years | Use `plusMonths(1)`/`Period.ofMonths(1)` |
| Assuming `Instant.now()` has absolute nanosecond accuracy | Real clocks have limited precision/resolution | Verify source and schema precision |
| Confusing epoch seconds with epoch milliseconds | Timestamps off by a factor of 1,000 | Name units/fields explicitly and use the right factory method |
| Parsing an offset-bearing time as zone-less `LocalDateTime` | Loses or misinterprets offset semantics | Use `OffsetDateTime`/`Instant` or the appropriate formatter |
| Calling `LocalDateTime.atZone(zone)` without checking DST | Gaps/overlaps may be resolved by default rather than business policy | Check `ZoneRules.getValidOffsets(...)` and business rules |
| Using `==` with `java.time` types | Compares object identity instead of value | Use `equals`, `isBefore`, `isAfter` |
| Using `YYYY` to format calendar years | Week-based year can differ near year boundaries | Use `uuuu` for proleptic calendar years |
| Believing `DateTimeFormatter` determines business time zones on its own | Formatter mainly handles formatting/parsing | Store/select the right zone before converting to `Instant` |
| Assuming every local string corresponds to a single instant | False in DST regions | Handle gaps/overlaps explicitly |
| Using `LocalDateTime` directly to order events across multiple regions | Compares local fields, not the actual timeline | Convert both to `Instant` |
| Using `System.nanoTime()` as a calendar timestamp | Has no epoch meaning | Use `Instant` for timestamps; `nanoTime` for internal elapsed measurements when appropriate |

## 16. Checklist for Choosing the Right Temporal Type

Before choosing a temporal data type in Java 27, ask yourself:

1. **Representing an event that occurred?** Choose `Instant` if you need an absolute point on the timeline.
2. **Only a calendar date?** Choose `LocalDate`; do not add unrequested hours or UTC.
3. **Only a time of day?** Choose `LocalTime` and remember it does not track dates.
4. **A local date and time?** Choose `LocalDateTime`, while recognizing that an instant cannot yet be inferred.
5. **Does location matter?** Store a regional `ZoneId` (e.g., `Asia/Ho_Chi_Minh`) if the schedule depends on that place's rules.
6. **Could it cross DST?** Handle gaps and overlaps before confirming an appointment.
7. **Does the task add elapsed time or calendar intervals?** Choose `Duration` or `Period`/appropriate `plus...` operations.
8. **Is data read from the system clock?** Pass a `Clock` if testability and reproducibility are needed.
9. **Does data come from an API or database?** Specify offset/zone, format, precision, and epoch unit clearly.
10. **Does the result need to be displayed to a user?** Apply the appropriate time zone, then format with `DateTimeFormatter`.
11. **Need to compare two events across two regions?** Convert both to `Instant` before comparing.
12. **Could input values be invalid?** Use standard factories/parsers, handle `DateTimeException` or `DateTimeParseException`, and validate business rules.

**Summary:** `Instant` answers **when on the timeline**; `LocalDate` answers **which calendar date**; `LocalTime` answers **what time of day**; `LocalDateTime` answers **what local date and time**, without stating **where**. When converting a local date-time into an absolute event, you must supply time-zone information and handle the region's rules.

## 17. Official Java SE 27 Documentation

- [`java.time.Instant` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html): instant model, epoch, nanoseconds, comparison, and conversion.
- [`java.time.LocalDate` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html): ISO calendar date, construction, calendar-based addition.
- [`java.time.LocalTime` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalTime.html): time of day, nanosecond precision, wrapping past midnight.
- [`java.time.LocalDateTime` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDateTime.html): local date/time and combining or attaching a zone.
- [`java.time.ZoneId` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZoneId.html): region identifiers and time-zone rules.
- [`java.time.ZonedDateTime` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html): converting between local date-time and timeline, DST resolution.
- [`java.time.Clock` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): injectable clocks for application and test code, including `Clock.fixed`.
- [`java.time.Duration` and `java.time.Period` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html): [Period](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html) describes calendar-based amounts.
- [`java.time.format.DateTimeFormatter` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html): parsing, formatting, pattern letters, and resolver styles.
- [`java.time.zone.ZoneRules` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRules.html): valid offsets and time-zone transitions.
