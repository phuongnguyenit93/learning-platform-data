# `of`, `parse`, and `now` Factories in the Java 8+ Date-Time Model

> **Context:** `Date-Time Model` — The `java.time` API was introduced in Java 8 and remains the standard choice on modern JDKs. This lesson distinguishes three important static factory groups: **`of(...)` to construct values from known components**, **`parse(...)` to convert text into date-time values**, and **`now(...)` to read values from a clock**. The focus is on choosing the right data type, specifying time zones, avoiding invalid date bugs, and writing testable code with `Clock`. Complete examples are Java 8 compatible and run on JDK 17+.

## 1. Three Questions Leading to Three Factories

When creating a time value, identify where the data comes from:

| Input / requirement | Appropriate factory | Example |
| --- | --- | --- |
| Known year, month, day | `of(...)` | `LocalDate.of(2024, 2, 29)` |
| Known hour, minute, second | `of(...)` | `LocalTime.of(9, 45, 30)` |
| ISO text or specified format | `parse(...)` | `LocalDate.parse("2024-02-29")` |
| Current date in a time zone | `now(ZoneId)` or `now(Clock)` | `LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"))` |
| Current instant on the timeline | `Instant.now(Clock)` / `Instant.now()` | `Instant.now()` |
| **Fixed** result for testing | `now(Clock.fixed(...))` | `LocalDateTime.now(fixedClock)` |

All three method families **create a new value**; they do not mutate an existing date-time. Most common `java.time` value types are **immutable**, so methods like `plusDays` or `withMonth` likewise return a new value.

A brief example:

```java
LocalDate configured = LocalDate.of(2024, 2, 29);
LocalDate fromText = LocalDate.parse("2024-02-29");
LocalDate observed = LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"));
```

- `configured` depends on integer arguments.
- `fromText` depends on the input string and ISO syntax.
- `observed` depends on **execution time**, the machine clock, and the chosen time zone. Never document a specific date as "guaranteed stdout" for a `now` call using a real clock.

## 2. Choose the Right Type Before Choosing the Factory

Java 8 added multiple time types with distinct meanings. Do not pick whichever type "has enough fields" and then guess an offset.

| Type | Represents | Has time zone/offset? | Typical factories |
| --- | --- | --- | --- |
| `LocalDate` | Calendar date | No | `of`, `parse`, `now` |
| `LocalTime` | Time of day | No | `of`, `parse`, `now` |
| `LocalDateTime` | Local date + time | No | `of`, `parse`, `now` |
| `Instant` | A point on the UTC timeline | Does not store `ZoneId`, but is an absolute instant | `ofEpochSecond`, `ofEpochMilli`, `parse`, `now` |
| `OffsetDateTime` | `LocalDateTime` + fixed UTC offset of the record | Has `ZoneOffset` | `of`, `parse`, `now` |
| `ZonedDateTime` | Date-time with region time zone and zone rules | Has `ZoneId` and active offset | `of`, `parse`, `now` |
| `YearMonth` / `MonthDay` | Partial calendar date | No | `of`, `parse` |
| `Duration` / `Period` | Time interval by duration or calendar amount | Not a point in time | `ofMinutes` / `ofDays`, etc. |

**Two easily confused concepts:**

- A `LocalDateTime` like `2024-02-29T09:45:30` **does not know** whether it is in Hanoi, Tokyo, or London. No unique `Instant` can be derived without an offset or zone.
- An `Instant` like `2024-02-29T02:45:30Z` represents a **unique point in time**. That same `Instant` can be displayed as `09:45:30` in Vietnam, with offset `+07:00`.

Maintaining this separation from the start prevents bugs caused by assuming local time is UTC.

### 2.1. `ZoneId` Differs From `ZoneOffset`

`ZoneOffset.ofHours(7)` means **fixed UTC+07:00**. `ZoneId.of("Asia/Ho_Chi_Minh")` is a **time zone region identifier**, from which the system looks up the region's offset rules for a given date-time. For regions observing daylight saving time, offsets can change seasonally or historically.

Example:

```java
ZoneId region = ZoneId.of("Asia/Ho_Chi_Minh");
ZoneOffset fixedOffset = ZoneOffset.ofHours(7);
```

For a given point in time in Vietnam in this example, both may yield the same offset, yet they are **not equivalent in contract**. If the application needs location-based time zone rules, prefer an IANA `ZoneId`; if the data provides only a concrete offset, represent it with `OffsetDateTime`.

## 3. The `of(...)` Factory: Constructing from Known Components

`of` factories serve data **already split into fields** and must validate the combination. They are not text-parsing methods.

### 3.1. `LocalDate.of`

```java
LocalDate leapDay = LocalDate.of(2024, 2, 29);
LocalDate christmas = LocalDate.of(2024, 12, 25);
LocalDate firstOfMonth = LocalDate.of(2024, Month.FEBRUARY, 1);
```

`leapDay.toString()` produces `2024-02-29`; 2024 is a leap year so Feb 29 is valid. If you try:

```java
// Invalid: 2023 is not a leap year.
// LocalDate invalid = LocalDate.of(2023, 2, 29);
```

The actual call throws `DateTimeException` because the day-month-year combination is invalid. There is no "silently roll Feb 29 into Mar 1" mechanism in `LocalDate.of`.

Months can be passed as `1..12` or via the `Month` enum. Arguments are **year, month, day**, not zero-based months. Do not add or subtract 1 as with certain legacy APIs.

### 3.2. `LocalTime.of`

```java
LocalTime opening = LocalTime.of(9, 0);
LocalTime meeting = LocalTime.of(9, 45, 30);
LocalTime precise = LocalTime.of(9, 45, 30, 123_000_000);
```

The nano-of-second field ranges `0..999_999_999`; seconds and minutes are `0..59`, hours are `0..23`. `LocalTime.of(24, 0)` is invalid under the time-of-day model (even though some ISO text representations have special-case rules). Use `plusDays` on the corresponding date if you need "00:00 the next day".

### 3.3. `LocalDateTime.of`

```java
LocalDate date = LocalDate.of(2024, 2, 29);
LocalTime time = LocalTime.of(9, 45, 30);

LocalDateTime combined = LocalDateTime.of(date, time);
LocalDateTime direct = LocalDateTime.of(2024, 2, 29, 9, 45, 30);
// Both values represent the same LocalDateTime.
```

Do not mentally append a `Z` suffix to `LocalDateTime`: `Z` denotes zero UTC offset in offset-bearing formats. To identify a real point on the timeline, combine it with an appropriate zone/offset.

### 3.4. `ZonedDateTime.of` and `OffsetDateTime.of`

```java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDateTime local = LocalDateTime.of(2024, 2, 29, 9, 45, 30);

ZonedDateTime zoned = ZonedDateTime.of(local, vietnam);
OffsetDateTime offset = OffsetDateTime.of(local, ZoneOffset.ofHours(7));

Instant a = zoned.toInstant();
Instant b = offset.toInstant();
// Both a and b equal 2024-02-29T02:45:30Z in this example.
```

In regions with daylight saving time, `ZonedDateTime.of(local, zone)` may have to **resolve nonexistent times** or **times occurring twice**; it does not always keep the passed local components unchanged. See the DST section below.

### 3.5. `Instant.ofEpochSecond` and `Instant.ofEpochMilli`

```java
Instant epoch = Instant.ofEpochSecond(0);
// 1970-01-01T00:00:00Z.

Instant oneSecond = Instant.ofEpochSecond(1);
Instant oneThousandMillis = Instant.ofEpochMilli(1000);
// oneSecond.equals(oneThousandMillis) == true.
```

Verify the unit of your data carefully: **seconds** and **milliseconds** differ by a factor of 1000. Do not pass epoch milliseconds from an API to `ofEpochSecond`. Some systems even send microseconds or nanoseconds, requiring checked conversion.

### 3.6. Related `of` Factories

`YearMonth.of(2024, 2)` creates a year/month, whose `atEndOfMonth()` returns `2024-02-29`. `MonthDay.of(2, 29)` represents a month/day without a year. `Period.ofDays(7)` describes **7 calendar days**, whereas `Duration.ofHours(24)` describes **24 hours of physical time**; around DST transitions the two concepts can differ when added to a zoned point in time.

**The choice depends on data semantics:** birth dates use `LocalDate`; local appointments with a regional zone use `ZonedDateTime` or a confirmed `(local, zone)` pair; event timestamps use `Instant`.

## 4. The `parse(...)` Factory: Converting Text to Time Types

`parse` never reads the clock. It relies solely on the **input string content** and the format/parser in use.

### 4.1. Default ISO-8601

```java
LocalDate d = LocalDate.parse("2024-02-29");
LocalTime t = LocalTime.parse("09:45:30");
LocalDateTime ldt = LocalDateTime.parse("2024-02-29T09:45:30");
Instant instant = Instant.parse("2024-02-29T02:45:30Z");
OffsetDateTime odt = OffsetDateTime.parse("2024-02-29T09:45:30+07:00");
ZonedDateTime zdt = ZonedDateTime.parse(
        "2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]");
```

This is a **snippet** using types imported from `java.time`; a full example appears in the complete program below.

Key notations:

- `2024-02-29` is a date, specifying no time.
- `09:45:30` is a local time of day, with no date.
- The letter `T` separates date and time in ISO local date-time form.
- The letter `Z` on `Instant` means UTC+00:00 offset.
- `+07:00` is an **offset**, not a region time zone name.
- The brackets `[Asia/Ho_Chi_Minh]` in `ZonedDateTime` format specify the region's `ZoneId`.

Just because a string contains a date and time does not mean it can be parsed into any arbitrary type: `LocalDate.parse("2024-02-29T09:45:30")` will not accept this full string with its default formatter. Match the **result type** and **formatter** to the input structure.

### 4.2. Parsing Does Not Guess Time Zones

```java
LocalDateTime local =
        LocalDateTime.parse("2024-02-29T09:45:30");

// Lacks information to identify a unique Instant.
// Must know which time zone or offset this time belongs to.
Instant result = local.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
```

Attaching a `ZoneId` to a `LocalDateTime` is an **application-level decision**: the data source must define that region. If the text actually describes a timestamp with an offset, it is better to parse directly with `OffsetDateTime.parse` and convert to `Instant` as needed.

### 4.3. Using `DateTimeFormatter` for Custom Formats

```java
DateTimeFormatter f =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

LocalDate d = LocalDate.parse("29/02/2024", f);
// d == 2024-02-29.
```

Components:

- `dd`: two-digit day.
- `MM`: two-digit month.
- `uuuu`: proleptic year (ISO year), suitable for strict parsing.
- `Locale.ROOT`: neutral locale when the pattern contains only digits/symbols (or specify a concrete locale when month names are present).
- `ResolverStyle.STRICT`: requires the field combination to form a valid date, without silently adjusting bad dates under lenient or `SMART` policies.

### 4.4. Why Is `uuuu` Preferred for Strict Parsing?

Pattern `yyyy` is **year-of-era**, whereas `uuuu` is **proleptic year**. When using `ResolverStyle.STRICT`, the pattern `dd/MM/yyyy` may require additional era information to construct a `LocalDate`, whereas `dd/MM/uuuu` directly represents a year in the ISO system.

**Another note:** uppercase `YYYY` is **week-based year**, not the ordinary calendar year. Near year boundaries, it can differ from `uuuu`. Do not use `YYYY-MM-dd` for calendar dates merely because it resembles `yyyy-MM-dd`.

### 4.5. The Default Formatter Is Not Always Strict

`DateTimeFormatter.ofPattern(...)` defaults to **`ResolverStyle.SMART`**, not `STRICT`. Certain invalid date combinations can be normalized under `SMART` rules. If the domain requires inputs to be valid **exactly as specified**, apply `withResolverStyle(ResolverStyle.STRICT)` and test edge cases (Feb 29 in a non-leap year, Apr 31, month 13).

Example:

```java
DateTimeFormatter strict =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

try {
    LocalDate.parse("29/02/2023", strict);
    throw new AssertionError("Must reject invalid date");
} catch (DateTimeParseException expected) {
    // Invalid input, as expected.
}
```

Do not catch all `RuntimeException`s and silently replace invalid dates with today's date; doing so can corrupt data integrity.

### 4.6. Locale-Aware Formatters When Words Are Present

```java
DateTimeFormatter english =
        DateTimeFormatter.ofPattern("d MMM uuuu", Locale.ENGLISH);

LocalDate date = LocalDate.parse("29 Feb 2024", english);
// 2024-02-29.
```

Month names, weekdays, and AM/PM markers depend on locale. For machine-to-machine data, prefer **stable ISO-8601**; use localized formats only when input/output contracts explicitly mandate them.

### 4.7. Parse Exceptions

`LocalDate.parse` and typed parse methods throw `DateTimeParseException` when the string does not match the format or cannot resolve to the requested type. `DateTimeParseException` is a subtype of `DateTimeException`. When handling user or API input:

1. Define the accepted format.
2. Parse with the right formatter (prefer strict when validation is required).
3. Catch `DateTimeParseException` at the input boundary.
4. Return a meaningful error message or record a data error, without silent mutation.
5. Do not use exceptions as control flow to guess among dozens of poorly designed formats; prefer an explicit contract.

Boundary handling example:

```java
static LocalDate parseBusinessDate(String raw, DateTimeFormatter f) {
    try {
        return LocalDate.parse(raw, f);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
                "Date must follow dd/MM/uuuu and be valid", ex);
    }
}
```

*This is a snippet for a method inside a class, not a standalone Java program.*

## 5. The `now(...)` Factory: Reading Time from a Clock

Unlike `of` and `parse`, `now` queries **a clock**, so its value depends on execution time.

### 5.1. `now()` — Using the System Clock and Type Defaults

```java
LocalDate today = LocalDate.now();
LocalTime time = LocalTime.now();
LocalDateTime localNow = LocalDateTime.now();
Instant instantNow = Instant.now();
ZonedDateTime zonedNow = ZonedDateTime.now();
```

- `LocalDate.now()` and `LocalDateTime.now()` use the system clock in the **system default zone**.
- `Instant.now()` is an absolute point in time; an `Instant` object carries no display time zone.
- `ZonedDateTime.now()` contains the region zone corresponding to the system default zone and the offset active at that time.

**Do not hardcode stdout for `now()` in documentation:** actual output varies by run time, OS time zone, and clock configuration. Use `now()` in main application logic when real system time is needed and requirements are clear; in tests, inject a `Clock`.

### 5.2. `now(ZoneId)` — Specifying a Region

```java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate vietnamToday = LocalDate.now(vietnam);
LocalDateTime vietnamLocalNow = LocalDateTime.now(vietnam);
ZonedDateTime vietnamZonedNow = ZonedDateTime.now(vietnam);
```

Choose `now(zone)` when **local date** is part of business logic: branch closing date, office work schedule, regional delivery date. Avoid depending on `ZoneId.systemDefault()`, which can silently differ across dev laptops, containers, CI, and production.

`now(zone)` does not inject a simulated clock; it uses the system clock with the specified region. If code requires deterministic tests, use the `now(Clock)` overload instead of trying to mock static methods.

### 5.3. `now(Clock)` — The Most Important Choice for Testing

`LocalDate`, `LocalTime`, `LocalDateTime`, `ZonedDateTime`, `OffsetDateTime`, and `Instant` all provide appropriate `Clock` overloads.

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant base = Instant.parse("2024-02-29T02:45:30Z");
Clock fixed = Clock.fixed(base, zone);

LocalDate date = LocalDate.now(fixed);
LocalTime time = LocalTime.now(fixed);
LocalDateTime local = LocalDateTime.now(fixed);
Instant instant = Instant.now(fixed);
ZonedDateTime zoned = ZonedDateTime.now(fixed);
```

Here the data is fixed for testing:

```text
LocalDate      2024-02-29
LocalTime      09:45:30
LocalDateTime  2024-02-29T09:45:30
Instant        2024-02-29T02:45:30Z
ZonedDateTime  2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]
```

These values do not depend on real time; they come from the same `Clock.fixed` and the same `ZoneId`.

### 5.4. Injecting `Clock` Into Services Instead of Scattering `now()`

```java
final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Benefits:

- Test before, at, and after expiration conditions using `Clock.fixed` without real-world waiting.
- A single workflow shares one clock policy, making time zone control straightforward.
- Reduces global dependency on the host machine.
- No need to rework the entire program just to mock static `now()`.

At the composition root, supply `Clock.systemUTC()` or `Clock.system(ZoneId.of(...))`. In tests, supply `Clock.fixed(instant, zone)`. `Clock` is a **wall-clock** abstraction for obtaining timestamps; it is not the best tool for measuring benchmark durations. For short internal elapsed time inside a JVM, consider `System.nanoTime()` for monotonic measurement (it does not represent a calendar timestamp).

## 6. Complete Program: `of`, `parse`, `now(Clock)`

The demo constructs date-time values from components, parses ISO strings, parses text with a strict formatter, intentionally tests an invalid date, reads `now` with a fixed clock, and inspects a DST gap. All asserted outcomes are **reproducible**.

Create the file **`TimeFactoriesDemo.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class TimeFactoriesDemo {
    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

        LocalDate leapDay = LocalDate.of(2024, 2, 29);
        LocalTime meeting = LocalTime.of(9, 45, 30);
        LocalDateTime local = LocalDateTime.of(leapDay, meeting);
        Instant instant = Instant.parse("2024-02-29T02:45:30Z");
        OffsetDateTime offset = OffsetDateTime.of(local, ZoneOffset.ofHours(7));
        ZonedDateTime zoned = ZonedDateTime.of(local, vietnam);

        LocalDate isoDate = LocalDate.parse("2024-02-29");
        LocalDateTime isoLocal = LocalDateTime.parse("2024-02-29T09:45:30");
        OffsetDateTime isoOffset =
                OffsetDateTime.parse("2024-02-29T09:45:30+07:00");

        DateTimeFormatter strictVietnamese =
                DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);
        LocalDate custom = LocalDate.parse("29/02/2024", strictVietnamese);
        boolean rejected = false;
        try {
            LocalDate.parse("29/02/2023", strictVietnamese);
        } catch (DateTimeParseException expected) {
            rejected = true;
        }

        Clock fixed = Clock.fixed(instant, vietnam);
        LocalDate clockDate = LocalDate.now(fixed);
        LocalTime clockTime = LocalTime.now(fixed);
        LocalDateTime clockLocal = LocalDateTime.now(fixed);
        ZonedDateTime clockZoned = ZonedDateTime.now(fixed);
        Instant clockInstant = Instant.now(fixed);

        ZonedDateTime parisGap = LocalDateTime.of(2024, 3, 31, 2, 30)
                .atZone(ZoneId.of("Europe/Paris"));

        System.out.println("of date: " + leapDay);
        System.out.println("of time: " + meeting);
        System.out.println("of local: " + local);
        System.out.println("parse instant: " + instant);
        System.out.println("of offset: " + offset);
        System.out.println("of zoned: " + zoned);
        System.out.println("parse ISO: " + isoDate + " | " + isoLocal);
        System.out.println("parse offset: " + isoOffset);
        System.out.println("parse custom: " + custom);
        System.out.println("invalid rejected: " + rejected);
        System.out.println("fixed now date: " + clockDate);
        System.out.println("fixed now time: " + clockTime);
        System.out.println("fixed now local: " + clockLocal);
        System.out.println("fixed now instant: " + clockInstant);
        System.out.println("fixed now zoned: " + clockZoned);
        System.out.println("Paris gap resolved: " + parisGap);

        if (!leapDay.equals(isoDate)
                || !meeting.equals(LocalTime.parse("09:45:30"))
                || !local.equals(isoLocal)
                || !instant.equals(offset.toInstant())
                || !instant.equals(zoned.toInstant())
                || !custom.equals(leapDay) || !rejected
                || !clockDate.equals(leapDay)
                || !clockTime.equals(meeting)
                || !clockLocal.equals(local)
                || !clockInstant.equals(instant)
                || !clockZoned.equals(zoned)
                || !parisGap.toString().equals(
                      "2024-03-31T03:30+02:00[Europe/Paris]")) {
            throw new AssertionError("Time factory mismatch");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ in Java 8 compatibility mode:

```bash
javac --release 8 TimeFactoriesDemo.java
java TimeFactoriesDemo
```

**Stdout verified on OpenJDK 24:**

```text
of date: 2024-02-29
of time: 09:45:30
of local: 2024-02-29T09:45:30
parse instant: 2024-02-29T02:45:30Z
of offset: 2024-02-29T09:45:30+07:00
of zoned: 2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]
parse ISO: 2024-02-29 | 2024-02-29T09:45:30
parse offset: 2024-02-29T09:45:30+07:00
parse custom: 2024-02-29
invalid rejected: true
fixed now date: 2024-02-29
fixed now time: 09:45:30
fixed now local: 2024-02-29T09:45:30
fixed now instant: 2024-02-29T02:45:30Z
fixed now zoned: 2024-02-29T09:45:30+07:00[Asia/Ho_Chi_Minh]
Paris gap resolved: 2024-03-31T03:30+02:00[Europe/Paris]
Checks passed.
```

**Interpretation:**

- `of date` produces a valid leap date.
- `of local` carries no offset; `of offset` and `of zoned` show how local time is paired with `+07:00` / Vietnam's region.
- `parse instant` and `offset.toInstant()`/`zoned.toInstant()` are equal because all refer to **one instant**.
- `parse ISO` and `parse custom` construct properly typed `LocalDate`/`LocalDateTime` values after validating inputs.
- `invalid rejected: true` confirms the strict resolver disallows `29/02/2023`.
- The `fixed now` lines originate from `Clock.fixed`, so they are **constant and testable**. No access to real wall time is required.
- The `Europe/Paris` example lands in a DST gap: `02:30` does not exist on that transition day, so `atZone` adjusts by default to `03:30` with offset `+02:00`.

**Note on the DST example:** Region rules rely on the timezone database bundled in the JDK. In real deployments, time zones and historical rules may update via tzdata patches, so maintain runtime updates properly and define business criteria for ambiguous times.

## 7. Comparing All Three Factory Groups with the Same Data

The same meeting in Vietnam at `09:45:30` on `29/02/2024` can be constructed in three ways:

```java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

// 1) Known components:
LocalDateTime fromFields = LocalDateTime.of(2024, 2, 29, 9, 45, 30);

// 2) String passed from an API:
LocalDateTime fromString =
        LocalDateTime.parse("2024-02-29T09:45:30");

// 3) Clock fixed to the exact instant and zone for demo/testing:
Clock fixed = Clock.fixed(
        Instant.parse("2024-02-29T02:45:30Z"),
        vietnam);
LocalDateTime fromClock = LocalDateTime.now(fixed);
```

All three produce the same **`LocalDateTime`** under controlled conditions. However, in production with default `LocalDateTime.now()`, you cannot expect the result to always be `29/02/2024`.

### 7.1. Choose Factories by Data Source, Never Use `now` as an Arbitrary Fallback

**Anti-pattern:**

```java
// Parse failed, yet silently replaces the date with today:
// try { return LocalDate.parse(raw); }
// catch (DateTimeParseException ex) { return LocalDate.now(); }
```

If a user enters an invalid payment date, replacing it with today's date can corrupt accounting. A sound application returns a structured error, preserves the input needing correction, or requires an explicit fallback policy.

### 7.2. `of` and `parse` Are Good Choices for Reproducible Data

Given a fixed set of arguments or a valid string, results are generally deterministic and independent of current wall time. However, `ZonedDateTime.of` relies on **time zone region rules** that may change when the timezone database updates; therefore, when recording historical transaction timestamps, store `Instant` along with timezone/offset metadata per system requirements.

## 8. DST: Why Can `ZonedDateTime.of` Alter the Time You Entered?

Not every local date-time maps to exactly one `Instant`.

- **Normal:** a local date-time has one valid offset.
- **Gap:** when clocks spring forward, a stretch of local time **does not exist**; e.g., Paris `02:30` on the spring DST transition night.
- **Overlap:** when clocks fall back, a stretch of local time occurs **twice** with two different offsets.

### 8.1. How Is a Gap Resolved?

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime nonexistent = LocalDateTime.of(2024, 3, 31, 2, 30);

ZonedDateTime resolved = nonexistent.atZone(paris);
// 2024-03-31T03:30+02:00[Europe/Paris]
```

`atZone` / `ZonedDateTime.of` with a local date-time attempts to resolve a valid `Instant` using zone rules. In a gap, by default the local time is pushed forward by the gap length. **If the application does not permit automatic time shifting**, validate beforehand.

### 8.2. Which Offset Does an Overlap Choose?

For a local date-time falling in an overlap, `ZonedDateTime.of(local, zone)` typically selects the **earlier offset** (usually corresponding to summer time). To enforce a precise business policy, you can:

- Query `ZoneRules.getValidOffsets(local)` to inspect the valid offset count.
- Confirm the intended offset with the user or data source.
- Use `ZonedDateTime.ofStrict(local, selectedOffset, zone)` when you must **avoid automatic resolution** of invalid times or wrong offsets.
- Use `ZonedDateTime.ofInstant(instant, zone)` when you already have the **exact `Instant`**, avoiding local date-time ambiguity.

Illustrative example:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime ambiguous = LocalDateTime.of(2024, 10, 27, 2, 30);

// Count valid offsets (can be 2 during an overlap).
int options = paris.getRules().getValidOffsets(ambiguous).size();

// Once a specific offset is known, resolve explicitly:
ZonedDateTime selected = ZonedDateTime.ofStrict(
        ambiguous, ZoneOffset.ofHours(1), paris);
```

This snippet is valid for Java 8. A local time with two valid offsets can represent **two distinct `Instant`s**. Never store only `LocalDateTime` and assume everyone interprets it as the same historical moment.

## 9. Preserving the Right Type Across APIs and Storage

### 9.1. When Data Is an Event Timestamp

For example, "when an event was recorded" should use `Instant` to pin the real point in time:

```java
Instant createdAt = Instant.now(clock);
```

In databases/APIs, you can use standard ISO-8601 such as `2024-02-29T02:45:30Z`, or an epoch with a **clearly defined unit**. To display to a user in Vietnam:

```java
ZonedDateTime displayed = createdAt.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

Do not store `"09:45"` as a UTC timestamp without a date, zone, and conversion rules.

### 9.2. When Data Is a Civil Calendar Value

Birth dates, holidays, and "branch closing date" normally use `LocalDate`. These are not `Instant`s; do not persist them as `1970-...Z` by arbitrarily attaching UTC. The calendar date can differ between two zones at the same point in time.

### 9.3. When Data Is a Regional Appointment

An appointment "Monday 09:30 AM in Paris" needs at least the local date-time and region `ZoneId`, plus a DST handling policy if scheduled in the future. For deadlines defined as absolute points in time, `Instant` is usually easier to compare.

### 9.4. Distinguishing Zone Conversion from Zone Relabeling

`withZoneSameInstant(newZone)` on `ZonedDateTime` preserves the **`Instant`**, updating the local time representation. `withZoneSameLocal(newZone)` attempts to preserve the **local date-time** and can change the `Instant`. These two choices are not interchangeable.

```java
ZonedDateTime hcm = Instant.parse("2024-02-29T02:45:30Z")
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime london = hcm.withZoneSameInstant(
        ZoneId.of("Europe/London"));
// Same Instant, different local time.
```

This distinction is critical when converting the display zone of an event timestamp.

## 10. Syntactic and Semantic Traps to Avoid

| Trap | Why it fails easily | Proper approach |
| --- | --- | --- |
| `LocalDate.of(2023, 2, 29)` | Invalid date; throws exception | Validate or handle `DateTimeException` |
| `LocalTime.of(24,0)` | Hour outside 0..23 range | Use `00:00` of the next day |
| `LocalDateTime.parse(text with +07:00)` | `LocalDateTime` carries no offset; default format rejects trailing offset | Use `OffsetDateTime.parse` when source has offset |
| Treating `LocalDateTime` as UTC | Type has no time zone/offset | Attach zone per data contract or use `Instant` |
| Calling `now()` and asserting a fixed date in tests | Depends on run time and host machine | Inject `Clock.fixed` |
| Unintentionally using `ZoneId.systemDefault()` | Each environment can be configured differently | Specify business `ZoneId` |
| Using `yyyy` with `STRICT` without considering era | Year-of-era differs from proleptic year | Use `uuuu` for strict ISO dates |
| Using `YYYY` thinking it is calendar year | `YYYY` is week-based year | Use `uuuu`/`yyyy` deliberately |
| Using default `ofPattern` assuming it is strict | Default is `SMART` | Use `withResolverStyle(STRICT)` when required |
| Parsing textual months without locale | Month names and AM/PM depend on locale | Specify an explicit `Locale` |
| Confusing epoch seconds with milliseconds | Shifts timestamp by factor of 1000 | Use `ofEpochSecond`/`ofEpochMilli` accurately |
| Attaching `+07:00` for every region | Many regions shift offsets for DST | Store `ZoneId` when region rules are needed |
| Assuming every local time has exactly one `Instant` | DST gap/overlap | Use `ZoneRules` and a confirmation policy |
| Using `Instant.now()` for benchmark timing | System wall clock can be adjusted | Use `System.nanoTime()` for elapsed duration |
| Using `Date`/`Calendar` for new date-time APIs | Poor expressiveness, error-prone time zones | Prefer `java.time` in new code |
| Using display formats for system persistence | Locale can alter text | Use ISO-8601 with an explicit contract |

**On legacy APIs:** `java.util.Date` and `java.util.Calendar` still exist for compatibility with legacy systems, yet they are **not recommended for new designs** when `java.time` fits the problem. Never force mutable `SimpleDateFormat` into multi-threaded code when immutable, thread-safe `DateTimeFormatter` is available.

## 11. Proper Testing with `of`, `parse`, and `now`

### 11.1. The `of` Factory

Test:

- Normal date: `LocalDate.of(2024, 1, 15)`.
- Leap day: `LocalDate.of(2024, 2, 29)`.
- Nonexistent date: `LocalDate.of(2023, 2, 29)` must throw `DateTimeException`.
- Boundary times: `LocalTime.of(0,0)` valid, `LocalTime.of(23,59,59)` valid, `LocalTime.of(24,0)` invalid.
- With DST zones: test gaps/overlaps against **regional rules and business policy**, not merely local date-time fields.

### 11.2. The `parse` Factory

Test:

- Valid ISO, e.g., `2024-02-29`.
- Missing leading zeros: how many digits does the format require?
- Swapped day/month order or wrong separators.
- Out-of-range dates/months, `null`, empty strings, leading/trailing whitespace if permitted.
- Does the pattern use `uuuu` or `YYYY`? Any anomalies near New Year?
- Inputs triggering `DateTimeParseException` and verify useful error messages.

### 11.3. The `now` Factory

Create a fixed `Clock`:

```java
Clock clock = Clock.fixed(
        Instant.parse("2024-02-29T02:45:30Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

assert LocalDate.now(clock).equals(LocalDate.of(2024, 2, 29));
assert LocalTime.now(clock).equals(LocalTime.of(9, 45, 30));
```

In Java, `assert` only executes when `-ea` is enabled, so projects typically use JUnit `assertEquals`. Run tests under both Vietnam and UTC zones if a product serves multiple markets. Never make tests rely on the real clock and "sleep" for seconds to guess a date.

### 11.4. Testing Day Rollover Boundaries

A moment near UTC midnight can belong to a **different date** in Vietnam:

```java
Instant moment = Instant.parse("2024-02-29T20:30:00Z");

LocalDate utcDate = moment.atZone(ZoneOffset.UTC).toLocalDate();
LocalDate vnDate = moment.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();

// utcDate = 2024-02-29.
// vnDate = 2024-03-01.
```

When serving multiple branches, calculating daily sales/aggregations by **business zone** is far more accurate than taking the UTC date everywhere.

## 12. Exercises with Answers

**Exercise 1 — `of`:** Construct a valid date 31/12/2024 and time 23:59 using `java.time`.

```java
LocalDate d = LocalDate.of(2024, 12, 31);
LocalTime t = LocalTime.of(23, 59);
LocalDateTime dt = LocalDateTime.of(d, t);
```

**Exercise 2 — `parse`:** Given `"31/12/2024"`, parse the exact date. What should you use?

```java
DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate d = LocalDate.parse("31/12/2024", strict);
```

**Exercise 3 — `now`:** You need to test a service running exactly at midnight in Vietnam without depending on the system clock. What should you use?

```java
Clock testClock = Clock.fixed(
        Instant.parse("2024-12-31T17:00:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

LocalDate testDate = LocalDate.now(testClock);
// 2025-01-01.
```

**Exercise 4 — UTC instant:** `"2024-02-29T09:45:30+07:00"` is a timestamp with an offset. Which type should you parse it into to convert to `Instant`?

```java
Instant when = OffsetDateTime
        .parse("2024-02-29T09:45:30+07:00")
        .toInstant();
// 2024-02-29T02:45:30Z.
```

**Exercise 5 — Ambiguity:** Why is `LocalDateTime.parse("2024-10-27T02:30")` insufficient to know an exact `Instant` in Paris? Because that region can have a **DST overlap** with two different offsets; you need the zone, resolution rules, and potentially the selected offset.

**Exercise 6 — Strict:** Why must `"29/02/2023"` be rejected when valid calendar dates are required? Because 2023 is not a leap year and has no Feb 29. Use `ResolverStyle.STRICT` with an appropriate pattern.

**Exercise 7 — Epoch:** Is `Instant.ofEpochSecond(1)` identical to `Instant.ofEpochMilli(1000)`? **Yes**, both are exactly one second after the Unix epoch.

**Exercise 8 — Locale:** Why does `LocalDate.parse("29 Feb 2024", formatter)` require an appropriate locale? Because `Feb` is a textual month name whose spelling varies across locales.

## 13. Current Java Documentation

- [Oracle Java SE 26 — LocalDate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html): `of`, `parse`, and `now` factories, calendar date values.
- [Oracle Java SE 26 — LocalTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalTime.html) and [LocalDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): local date and time, without offset.
- [Oracle Java SE 26 — Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): UTC timeline, epoch seconds/millis, and `now`.
- [Oracle Java SE 26 — OffsetDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html) and [ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): offset vs region zone, DST gap/overlap.
- [Oracle Java SE 26 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): ISO formatters, pattern letters, resolver styles, and locales.
- [Oracle Java SE 26 — Clock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): `Clock.fixed`, `Clock.systemUTC`, injecting `Clock` for testing.
- [Oracle Java SE 8 — Package java.time](https://docs.oracle.com/javase/8/docs/api/java/time/package-summary.html): reference for foundational APIs introduced in Java 8.

**Conclusion:** Use `of` when you already have **valid numeric fields**, `parse` when the input is **text in a defined format**, and `now` when you need **time from a clock**. Choose the right type—`LocalDate` / `LocalDateTime` / `Instant` / `ZonedDateTime`—before calling a factory; use `Clock.fixed` in tests and never confuse `LocalDateTime` with a UTC timestamp.
