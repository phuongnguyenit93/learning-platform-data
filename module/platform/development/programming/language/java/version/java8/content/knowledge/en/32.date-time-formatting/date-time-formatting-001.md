# DateTimeFormatter and ISO Format Constants in Java

In `java.time`, **`DateTimeFormatter`** is used to convert a date-time value into a string (**format**) or read a string back into a date-time value (**parse**). Since **Java 8**, the library provides ready-to-use ISO format constants such as `ISO_LOCAL_DATE`, `ISO_LOCAL_DATE_TIME`, `ISO_OFFSET_DATE_TIME`, `ISO_ZONED_DATE_TIME`, and `ISO_INSTANT`. They help applications clearly describe the date-time data type being exchanged, instead of concatenating strings or slicing characters manually.

Example:

~~~java
LocalDate day = LocalDate.of(2024, 2, 29);
String text = DateTimeFormatter.ISO_LOCAL_DATE.format(day);
// text = "2024-02-29"

LocalDate parsed =
    LocalDate.parse(text, DateTimeFormatter.ISO_LOCAL_DATE);
// parsed.equals(day) == true
~~~

The snippet above is **illustrative code**, requiring imports for `LocalDate` and `DateTimeFormatter` in a complete Java class.

**Key takeaway:** a formatter only determines **how temporal fields are represented or parsed**. It does not automatically add a time zone to a `LocalDateTime`, does not turn a calendar date into an `Instant` if an offset/zone is missing, and does not resolve all DST rules according to business intent. Choosing the right formatter must go hand in hand with **choosing the right temporal type**.

The APIs presented in this article **remain supported in modern JDKs**. The main examples use APIs available since Java 8 and run on JDK 17+, while also highlighting common points of confusion between ISO-8601, Java's ISO-like formats, built-in formatters, and custom formatters.

## 1. Distinguishing format, parse, and value types

`DateTimeFormatter` has two groups of operations:

1. **Format:** takes a `TemporalAccessor` or corresponding date-time type and returns a `String`. For example, `formatter.format(instant)`.
2. **Parse:** takes a string and produces temporal data; afterwards, `LocalDate.parse`, `OffsetDateTime.parse`, `Instant.from`, or a `TemporalQuery` can be used to convert it into the type the application needs.

~~~java
LocalDateTime local =
    LocalDateTime.of(2024, 2, 29, 9, 30, 45);

String encoded =
    DateTimeFormatter.ISO_LOCAL_DATE_TIME.format(local);
// "2024-02-29T09:30:45"

LocalDateTime decoded =
    LocalDateTime.parse(
        encoded, DateTimeFormatter.ISO_LOCAL_DATE_TIME);
~~~

The snippet above is illustrative code. `LocalDateTime` has **a date and a local wall-clock time**, but **no offset or `ZoneId`**. The string `2024-02-29T09:30:45` does not state whether it is 09:30 in Vietnam, Japan, or UTC.

Conversely:

~~~text
2024-02-29T09:30:45+07:00
2024-02-29T02:30:45Z
~~~

These two strings can represent **the exact same instant**: 09:30:45 at offset `+07:00` corresponds to 02:30:45 UTC. Use `OffsetDateTime` or `Instant` to express the full information needed to compare actual moments in time, rather than just picking any formatter with "ISO" in its name.

## 2. Table of commonly used ISO `DateTimeFormatter` constants

The following constants belong to `java.time.format.DateTimeFormatter` and have been available since Java 8:

| Constant | Text example | Meaning and typical type |
| --- | --- | --- |
| `ISO_LOCAL_DATE` | `2024-02-29` | ISO date without offset, used with `LocalDate` |
| `ISO_LOCAL_TIME` | `09:30:45` | Local wall-clock time without offset, used with `LocalTime` |
| `ISO_LOCAL_DATE_TIME` | `2024-02-29T09:30:45` | Local date and time, used with `LocalDateTime` |
| `ISO_OFFSET_DATE` | `2024-02-29+07:00` | Date with offset; note **no specific time-of-day** |
| `ISO_OFFSET_TIME` | `09:30:45+07:00` | Time of day + offset, used with `OffsetTime` |
| `ISO_OFFSET_DATE_TIME` | `2024-02-29T09:30:45+07:00` | Date-time + offset, used with `OffsetDateTime` |
| `ISO_ZONED_DATE_TIME` | `2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]` | ISO-like format with region zone, used with `ZonedDateTime` |
| `ISO_INSTANT` | `2024-02-29T02:30:45Z` | An instant in UTC, used with `Instant` |
| `ISO_DATE` | `2024-02-29` or with offset | ISO date with an **optional** offset part |
| `ISO_TIME` | `09:30:45` or with offset | ISO time with an **optional** offset part |
| `ISO_DATE_TIME` | `2024-02-29T09:30:45` or with offset/zone | General form with optional fields; may need `parseBest` |
| `ISO_ORDINAL_DATE` | `2024-060` | Year and **60th day of the year** (Feb 29 in a leap year) |
| `ISO_WEEK_DATE` | `2024-W09-4` | ISO week-based year, week 9, Thursday |
| `BASIC_ISO_DATE` | `20240229` | Compact form without hyphens; may include an optional offset |

**`RFC_1123_DATE_TIME` is also a current constant**, but it is **not an ISO constant**: it formats according to RFC 1123, commonly seen in certain internet headers/protocols. Do not misclassify it as ISO-8601.

### What this table does not mean

- Not all ISO constants accept the same `TemporalAccessor` type.
- `ISO_DATE` does not always have an offset; the offset part is **optional**.
- `ISO_DATE_TIME` does not always have enough information to infer an instant; the local date-time form has no offset.
- `ISO_ZONED_DATE_TIME` appends `[Region/City]`, **which is Java's ISO-like extension and not part of standard ISO-8601 syntax**. If a partner protocol only accepts standard ISO-8601, align on the schema before sending.
- `ISO_WEEK_DATE` uses **week-based-year**; around the December/January boundary, the ISO week year can differ from the calendar `YEAR`.

Built-in ISO formatters primarily use **`ResolverStyle.STRICT`**: when parsing, they require date/time fields to be valid according to the corresponding standard. This differs from `ofPattern(...)`, which defaults to `ResolverStyle.SMART`, as analyzed in a later section.

## 3. `ISO_LOCAL_DATE`, `ISO_LOCAL_TIME`, and `ISO_LOCAL_DATE_TIME`

### 3.1. Local date

~~~java
LocalDate leapDay = LocalDate.of(2024, 2, 29);

String value =
    leapDay.format(DateTimeFormatter.ISO_LOCAL_DATE);
// "2024-02-29"

LocalDate roundTrip =
    LocalDate.parse(value, DateTimeFormatter.ISO_LOCAL_DATE);
~~~

The `yyyy-MM-dd` format looks like a regular ISO date, but when writing custom patterns for strict parsing, you must understand the difference between the `yyyy` symbol (year-of-era) and `uuuu` (proleptic year). The JDK's ISO constants are already designed accurately; do not replace them with custom patterns just because the displayed characters look similar.

`ISO_LOCAL_DATE` has no time zone; storing **birth dates**, **due dates**, or calendar **holidays** is usually appropriate, whereas logging a transaction at a specific instant is insufficient.

### 3.2. Local time

~~~java
LocalTime time = LocalTime.of(9, 30, 45);
String value = DateTimeFormatter.ISO_LOCAL_TIME.format(time);
// "09:30:45"
~~~

`LocalTime` has no year-month-day or offset. If a device logs `"09:30:45"` without recording a date/offset, a unique `Instant` cannot be inferred.

When seconds are 0, the ISO format may omit seconds:

~~~java
LocalTime t = LocalTime.of(9, 30);
String value = DateTimeFormatter.ISO_LOCAL_TIME.format(t);
// "09:30"
~~~

Do not assume `ISO_LOCAL_TIME` is always exactly eight characters `HH:mm:ss`; the representation can include seconds and nanoseconds when needed. If a protocol mandates exactly six digits `HHmmss` or always requires seconds, design a fixed pattern instead of assuming it from a flexible ISO constant.

### 3.3. Local date-time

~~~java
LocalDateTime meeting =
    LocalDateTime.of(2024, 2, 29, 9, 30, 45);

String value =
    DateTimeFormatter.ISO_LOCAL_DATE_TIME.format(meeting);
// "2024-02-29T09:30:45"
~~~

The letter `T` separates the date and time parts. The pair `LocalDateTime` + `ISO_LOCAL_DATE_TIME` fits well when an application genuinely wants **local calendar wall-clock time** (for example, opening hours or a 09:30 selection from a UI). However, if the data must represent an event that occurred on the global timeline, you also need a zone/offset.

## 4. `ISO_OFFSET_DATE_TIME` and the difference between offset and zone

An `OffsetDateTime` consists of a local date-time and a specific offset from UTC:

~~~java
OffsetDateTime event =
    OffsetDateTime.parse(
        "2024-02-29T09:30:45+07:00",
        DateTimeFormatter.ISO_OFFSET_DATE_TIME
    );

Instant moment = event.toInstant();
// 2024-02-29T02:30:45Z
~~~

Because the `+07:00` offset is present, mapping to an instant is unambiguous. This is an appropriate choice for exchanging timestamps between services if the protocol needs to preserve **local fields + offset**.

### 4.1. One instant, multiple offset representations

~~~java
Instant moment =
    Instant.parse("2024-02-29T02:30:45Z");

OffsetDateTime plusSeven =
    moment.atOffset(ZoneOffset.ofHours(7));

OffsetDateTime utc =
    moment.atOffset(ZoneOffset.UTC);
~~~

Two values can display differently, yet `plusSeven.isEqual(utc)` is `true` because they represent the same instant; `plusSeven.equals(utc)` may be `false` due to different local fields/offsets. A formatter only writes out the representation the object holds—it does not decide **whether two events happened at the same time**.

### 4.2. Offset alone is not enough for future regional schedules

`+07:00` and `Europe/Paris` are two different kinds of information. A `ZoneOffset` is a **fixed** offset. A regional `ZoneId` has a set of rules where the offset can change seasonally or by national law. If a future meeting must take place at "09:30 Paris time" across DST transitions, you must store the region zone rather than substituting an offset taken from an arbitrary date.

**Choose the data type based on business semantics:** an event that already happened -> `Instant` or `OffsetDateTime`; an appointment in regional wall time -> `LocalDateTime + ZoneId` and DST rules/`ZonedDateTime` once resolved.

## 5. `ISO_ZONED_DATE_TIME`: strings with Java's `[ZoneId]`

`ZonedDateTime` pairs a local date-time with a resolved offset and a region zone:

~~~java
ZonedDateTime inHcm =
    ZonedDateTime.of(
        2024, 2, 29, 9, 30, 45, 0,
        ZoneId.of("Asia/Ho_Chi_Minh")
    );

String text =
    DateTimeFormatter.ISO_ZONED_DATE_TIME.format(inHcm);
// 2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]
~~~

Note:

- The `+07:00` part is the **offset at that instant**.
- The `[Asia/Ho_Chi_Minh]` part is the **region `ZoneId`**, carrying regional rule semantics.
- `[Region/City]` is Java's **ISO-like** format extension, **not a standard ISO-8601 component**.
- A receiving partner might only understand `2024-02-29T09:30:45+07:00`; when exchanging over JSON/protocols, agree on the format and carry the zone separately in another field if needed.

Typed parsing:

~~~java
ZonedDateTime restored = ZonedDateTime.parse(
    text, DateTimeFormatter.ISO_ZONED_DATE_TIME
);
~~~

This snippet uses the `text` variable from the example above and is not standalone. If the `ZoneId` belongs to a region with DST, resolving a local date-time can encounter a **gap** or **overlap**; the ambiguity resolution policy belongs to `ZonedDateTime`/`ZoneRules` and business rules, not solely to the formatter.

## 6. `ISO_INSTANT`: representing a UTC instant with `Z`

`ISO_INSTANT` works with an `Instant` and outputs a UTC representation with the `Z` character:

~~~java
Instant instant =
    Instant.parse("2024-02-29T02:30:45Z");

String encoded =
    DateTimeFormatter.ISO_INSTANT.format(instant);
// "2024-02-29T02:30:45Z"
~~~

`Z` denotes offset 0 from UTC. When parsing, `ISO_INSTANT` can convert strings with a valid offset into the corresponding UTC instant according to the formatter's contract.

**Precision:** the formatter outputs seconds and nanoseconds as needed, with **0, 3, 6, or 9 fractional digits** when formatting:

~~~java
Instant precise =
    Instant.parse("2024-02-29T02:30:45.123456789Z");

String encoded =
    DateTimeFormatter.ISO_INSTANT.format(precise);
// "2024-02-29T02:30:45.123456789Z"
~~~

Because the nanosecond fraction can be rendered with varying length, do not assume every `ISO_INSTANT` string is always 20 characters or always includes `.000`.

### 6.1. `ISO_INSTANT` constant and `Instant` API

~~~java
Instant moment =
    Instant.parse("2024-02-29T02:30:45Z");

String viaToString = moment.toString();
String viaFormatter =
    DateTimeFormatter.ISO_INSTANT.format(moment);
~~~

Both provide the appropriate UTC ISO form for this case. Using `Instant`/`ISO_INSTANT` is better than a type that only has `LocalDateTime` when the goal is to store **a global event timestamp**, because a local date-time contains no offset.

### 6.2. When formatting an `Instant` to local time

`DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm")` **does not have a zone of its own** when formatting an `Instant` because `Instant` does not carry local calendar fields such as month/day/hour. The right way is to attach a `ZoneId` via `withZone` or convert to a `ZonedDateTime`:

~~~java
Instant moment =
    Instant.parse("2024-02-29T02:30:45Z");

DateTimeFormatter inHcm =
    DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm XXX", Locale.ROOT)
        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String text = inHcm.format(moment);
// "2024-02-29 09:30 +07:00"
~~~

The snippet above is illustrative and requires importing `Locale` along with the `java.time` types. Choosing the `ZoneId` must be explicit and intentional; do not let the output depend on the server's default time zone if this is an API contract that must be reproducible.

## 7. General ISO constants and when `parseBest` is needed

### 7.1. `ISO_DATE`, `ISO_TIME`

`ISO_DATE` contains an ISO date and **optionally an offset**; `ISO_TIME` contains an ISO time and **optionally an offset**. Do not use the word "DATE" or "TIME" to assume all information is sufficient for an instant.

~~~java
LocalDate day = LocalDate.parse(
    "2024-02-29", DateTimeFormatter.ISO_DATE
);

OffsetTime withOffset = OffsetTime.parse(
    "09:30:45+07:00", DateTimeFormatter.ISO_TIME
);
~~~

Choose `OffsetTime` when you want to keep the offset alongside the time, and `LocalTime` when intentionally discarding the offset. `OffsetTime` still **has no date**, so it does not fully represent a single event on a calendar.

### 7.2. `ISO_DATE_TIME` has optional components

`ISO_DATE_TIME` accepts local, offset, or zoned forms:

~~~text
2024-02-29T09:30:45
2024-02-29T09:30:45+07:00
2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]
~~~

If you do not know in advance which variant the input contains, you can use `parseBest` to try types from **most specific to least specific**:

~~~java
TemporalAccessor parsed =
    DateTimeFormatter.ISO_DATE_TIME.parseBest(
        input,
        ZonedDateTime::from,
        OffsetDateTime::from,
        LocalDateTime::from
    );
~~~

This is **illustrative code**; `input` comes from the caller and requires importing `TemporalAccessor`/`java.time` types. The parsed data will be queried sequentially in the order the methods are provided. The query order matters because a parsed object containing an offset can have enough information for multiple types.

**Recommendation for designing new APIs:** it is usually better to **pick a single explicit schema** instead of allowing arbitrary variants. If an instant is mandatory, require an offset/UTC in the input and parse into `OffsetDateTime`/`Instant`; do not accept text missing an offset and silently infer it from the OS default zone.

### 7.3. ISO week date and ordinal date

`ISO_ORDINAL_DATE` writes **the year and the Nth day of the year**:

~~~java
LocalDate leapDay = LocalDate.of(2024, 2, 29);

String ordinal =
    DateTimeFormatter.ISO_ORDINAL_DATE.format(leapDay);
// "2024-060"
~~~

`ISO_WEEK_DATE` writes **the ISO week-based year, week number, and day of week**:

~~~java
String week =
    DateTimeFormatter.ISO_WEEK_DATE.format(leapDay);
// "2024-W09-4"
~~~

The ISO week-based year sometimes differs from the **calendar year** near the start/end of the year. Do not mechanically use `yyyy`/`uuuu` when a system intends to report by ISO week-based year. For weekly reporting data, explicitly specify the week rules and locale, avoiding confusing ISO "week 1" with weeks defined by other languages/regions.

### 7.4. `BASIC_ISO_DATE`

`BASIC_ISO_DATE` is the compact representation:

~~~java
LocalDate day = LocalDate.of(2024, 2, 29);

String basic =
    DateTimeFormatter.BASIC_ISO_DATE.format(day);
// "20240229"
~~~

This form fits when a protocol specifies eight consecutive digits, but **do not assume** that the string `20240229` can be parsed by `ISO_LOCAL_DATE`. Choose the formatter that matches the data schema.

## 8. `ofPattern` vs. ISO constants: where do they differ?

When a built-in constant matches the contract, **prefer the ISO constant** because it is consistent, recognizable, and its field handling and resolver style are documented. When user-facing display text or a partner-specific format is needed, use `DateTimeFormatter.ofPattern(...)`:

~~~java
DateTimeFormatter custom =
    DateTimeFormatter.ofPattern(
        "dd/MM/uuuu HH:mm", Locale.ROOT);

String shown = custom.format(
    LocalDateTime.of(2024, 2, 29, 9, 30));
// "29/02/2024 09:30"
~~~

**Two different goals:** data exchanged between services typically uses ISO-8601 with an explicit schema; user-facing display data can use custom locales and formats. Do not arbitrarily use a display string as a system-wide standard timestamp.

### 8.1. Table of common pattern symbols

| Symbol | Meaning | Notes |
| --- | --- | --- |
| `u` / `uuuu` | Proleptic year | Usually appropriate when manually parsing ISO dates with STRICT |
| `y` / `yyyy` | Year-of-era | Under STRICT, may require additional era information |
| `Y` | Week-based-year | **Do not** substitute for calendar year `u` in ordinary dates |
| `M` / `MM` / `MMM` | Month as number or text | `MMM` depends on locale |
| `d` / `dd` | Day of month | Not day-of-year |
| `D` | Day of year (Nth day) | Do not confuse with `d` |
| `H` / `HH` | Hour 0–23 | Suitable for 24-hour clock |
| `h` / `hh` | Hour 1–12 | Usually needs `a` (AM/PM) to be unambiguous |
| `m` | Minute of hour | **Lowercase `m`**; uppercase `M` is month |
| `s` | Second of minute | Not instant epoch-second |
| `S` | Fraction-of-second | Number of `S` letters determines fractional digits |
| `X` / `XX` / `XXX` | ISO-style offset with `Z` for zero | Number of `X` letters controls colon/width |
| `x` | Offset using numeric form for zero | Differs from `X` in how zero offset is displayed |
| `V` (usually `VV`) | Zone ID | Only use when temporal/formatter has a `ZoneId` |
| `z` | Textual time-zone name | Depends on locale/region data |

A common mistake is writing `YYYY-MM-dd` instead of `uuuu-MM-dd`. `YYYY` is **week-based-year**, which can differ from the calendar year at the December/January boundary. Formatting a date into a different year than its calendar year can cause incorrect data partitioning.

### 8.2. `uuuu` and `yyyy` in strict parsing

`ofPattern("yyyy-MM-dd")` uses `year-of-era`; when configured with `ResolverStyle.STRICT`, missing era information can cause parsing to fail. `ofPattern("uuuu-MM-dd")` uses the proleptic year and is usually clearer when the data is an ISO date without an era:

~~~java
DateTimeFormatter strict =
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate valid = LocalDate.parse("2024-02-29", strict);
// 2024-02-29
~~~

This **does not mean `yyyy` is always wrong**: in formats that include an era or UI displays using an appropriate calendar system, `y` is the right symbol. The important point is knowing the semantics of each letter and the resolver style.

## 9. `ResolverStyle`: built-in ISO uses STRICT, custom usually uses SMART

Parsing analysis consists of two steps:

1. Recognize the text structure and extract fields such as `YEAR`/`MONTH`/`DAY`/... according to the formatter.
2. **Resolve** those fields into whether they form a valid actual date/time, according to `ResolverStyle`.

Styles:

- **`STRICT`:** requires valid date/time, does not automatically accept `"30/02"`.
- **`SMART`:** may adjust some date fields to a sensible value depending on the case, for example when the day of month exceeds the number of days in that month.
- **`LENIENT`:** allows certain out-of-range field values to be normalized using calendar arithmetic; unsuitable when input must be strictly validated.

Built-in ISO constants primarily use `STRICT`. `DateTimeFormatter.ofPattern(...)` defaults to `SMART`. Example:

~~~java
DateTimeFormatter smart =
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.ROOT);

DateTimeFormatter strict =
    smart.withResolverStyle(ResolverStyle.STRICT);

LocalDate adjusted =
    LocalDate.parse("2024-02-30", smart);
// 2024-02-29

// LocalDate.parse("2024-02-30", strict);
// throws DateTimeParseException
~~~

This illustrates `SMART` behavior in the case of February 30, not a rule that "all invalid data gets fixed." `withResolverStyle` returns **a new formatter**, without modifying `smart`, because `DateTimeFormatter` is immutable.

**When parsing data from APIs, transactions, or schedule registrations:** usually choose `STRICT` to catch errors at the boundary, record invalid input, and request correction, rather than silently adjusting the date without the user knowing. If business rules intentionally accept out-of-range days and adjust them automatically, design and test that policy explicitly.

### 9.1. Parse failure throws `DateTimeParseException`

~~~java
try {
    LocalDate.parse(
        "2023-02-29",
        DateTimeFormatter.ISO_LOCAL_DATE
    );
} catch (DateTimeParseException ex) {
    System.out.println("Invalid date");
}
~~~

`2023` is not a leap year. When receiving user input, indicate the invalid field, log at an appropriate sensitivity level, and return an actionable error; do not catch all exceptions and substitute an arbitrary date.

Another formatting error: using a formatter that requires an **offset** with a `LocalDateTime` that only has date/time. It may throw `DateTimeException` or a related subtype due to missing required fields. The solution is to pick a formatter matching the type, or supply a semantically meaningful offset/zone.

## 10. Locale, month names, and ISO format

ISO constants should not change their semantics just because the machine runs with a different locale. ISO formats for machine-to-machine exchange need schema stability. Conversely, user-friendly formats should explicitly select a locale:

~~~java
LocalDate date = LocalDate.of(2024, 2, 29);

DateTimeFormatter english =
    DateTimeFormatter.ofPattern(
        "dd MMM uuuu", Locale.ENGLISH);

String shown = english.format(date);
// "29 Feb 2024"
~~~

With `ofLocalizedDate` or `ofLocalizedDateTime`, the display pattern can **depend on the locale, CLDR/runtime data, and chosen format style**. Do not hardcode the output of `FormatStyle.LONG` across all machines without fixing the locale and test environment.

~~~java
DateTimeFormatter localized =
    DateTimeFormatter
        .ofLocalizedDate(FormatStyle.MEDIUM)
        .withLocale(Locale.forLanguageTag("vi-VN"));
~~~

This is an illustrative snippet; the exact output depends on the environment's locale data. Do not use `ofLocalizedDate` as a machine-to-machine storage format just because it looks readable in one region.

### `RFC_1123_DATE_TIME` is another option, not ISO

Some protocols like HTTP use RFC 1123 date-times:

~~~java
DateTimeFormatter httpStyle =
    DateTimeFormatter.RFC_1123_DATE_TIME;
~~~

This constant remains valuable when a protocol **specifies** RFC 1123, but should not be used in place of `ISO_INSTANT` when designing a new ISO JSON schema. Conversely, if a partner requires RFC 1123, do not send ISO because "ISO is more modern"; adhere to the agreed protocol.

## 11. `DateTimeFormatter` is immutable and safe across multiple threads

`DateTimeFormatter` is defined by Java documentation as **immutable and thread-safe**. You can reuse one formatter across multiple requests/threads once configured, for example:

~~~java
private static final DateTimeFormatter API_FORMAT =
    DateTimeFormatter.ISO_OFFSET_DATE_TIME;
~~~

The `format` and `parse` methods do not mutate the shared formatter's configuration. `withZone`, `withLocale`, `withResolverStyle`, and `withChronology` return **a semantically new formatter**:

~~~java
DateTimeFormatter utc =
    DateTimeFormatter.ISO_INSTANT.withZone(
        ZoneOffset.UTC
    );
~~~

This snippet illustrates creating a configuration variant; it does not require always calling `withZone` on `ISO_INSTANT` (which already represents UTC). With a custom formatter, you can use `withZone` to supply a zone when formatting an `Instant` into local calendar fields.

**Distinguishing `DateTimeFormatterBuilder`:** the builder is a **mutable** configuration object used to construct a formatter:

~~~java
DateTimeFormatter format =
    new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .toFormatter();
~~~

Do not share the same builder across multiple threads mutating its configuration and assume it is safe just because it belongs to the `java.time.format` package. After `toFormatter` returns a `DateTimeFormatter`, the newly created formatter value can be shared.

### What thread-safety does not mean

- If multiple threads concurrently modify an `ArrayList` storing parsed results, the formatter does not make `ArrayList` thread-safe.
- If an application reads `ZoneId.systemDefault()` from an environment whose configuration changes, output differences can come from the **source configuration**, not from the formatter being mutated.
- If code parses from a mutable `StringBuilder` that another thread is unsynchronizedly modifying, the formatter does not protect the input data.
- If a service needs a consistent snapshot across multiple time fields and a database, the formatter does not create a transaction for those operations.

## 12. Complete Java program: ISO constants, parser, resolver, and shared formatter

Save the program below as **`IsoDateTimeFormatterDemo.java`**. The code uses only APIs available since Java 8 and compiles/runs on JDK 17+ with no external libraries.

~~~java
import java.time.*;
import java.time.format.*;
import java.time.temporal.TemporalAccessor;
import java.util.*;
import java.util.concurrent.*;

public class IsoDateTimeFormatterDemo {

    private static final DateTimeFormatter SHARED =
            DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    private static final DateTimeFormatter STRICT_DATE =
            DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    public static void main(String[] args) throws Exception {
        LocalDate day = LocalDate.of(2024, 2, 29);
        LocalTime clock = LocalTime.of(9, 30, 45);
        LocalDateTime local = LocalDateTime.of(day, clock);
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        OffsetDateTime offset = OffsetDateTime.of(
                local, ZoneOffset.ofHours(7));
        ZonedDateTime zoned = local.atZone(zone);
        Instant moment = offset.toInstant();

        System.out.println("date="
                + DateTimeFormatter.ISO_LOCAL_DATE.format(day));
        System.out.println("time="
                + DateTimeFormatter.ISO_LOCAL_TIME.format(clock));
        System.out.println("localDateTime="
                + DateTimeFormatter.ISO_LOCAL_DATE_TIME.format(local));
        System.out.println("offsetDateTime="
                + SHARED.format(offset));
        System.out.println("zonedDateTime="
                + DateTimeFormatter.ISO_ZONED_DATE_TIME.format(zoned));
        System.out.println("instant="
                + DateTimeFormatter.ISO_INSTANT.format(moment));

        System.out.println("basic="
                + DateTimeFormatter.BASIC_ISO_DATE.format(day));
        System.out.println("ordinal="
                + DateTimeFormatter.ISO_ORDINAL_DATE.format(day));
        System.out.println("week="
                + DateTimeFormatter.ISO_WEEK_DATE.format(day));

        LocalDate parsedBasic = LocalDate.parse(
                "20240229", DateTimeFormatter.BASIC_ISO_DATE);
        LocalDate parsedOrdinal = LocalDate.parse(
                "2024-060", DateTimeFormatter.ISO_ORDINAL_DATE);
        LocalDate parsedWeek = LocalDate.parse(
                "2024-W09-4", DateTimeFormatter.ISO_WEEK_DATE);

        System.out.println("parsedBasic=" + parsedBasic);
        System.out.println("parsedOrdinal=" + parsedOrdinal);
        System.out.println("parsedWeek=" + parsedWeek);

        OffsetDateTime parsedOffset = OffsetDateTime.parse(
                "2024-02-29T09:30:45+07:00",
                DateTimeFormatter.ISO_OFFSET_DATE_TIME);
        ZonedDateTime parsedZoned = ZonedDateTime.parse(
                "2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]",
                DateTimeFormatter.ISO_ZONED_DATE_TIME);
        Instant parsedInstant = Instant.from(
                DateTimeFormatter.ISO_INSTANT.parse(
                    "2024-02-29T02:30:45Z"));

        System.out.println("offsetToInstant="
                + parsedOffset.toInstant());
        System.out.println("parsedZoned=" + parsedZoned);
        System.out.println("parsedInstant=" + parsedInstant);
        System.out.println("sameInstant="
                + parsedZoned.toInstant().equals(parsedInstant));

        TemporalAccessor bestLocal =
                DateTimeFormatter.ISO_DATE_TIME.parseBest(
                    "2024-02-29T09:30:45",
                    ZonedDateTime::from,
                    OffsetDateTime::from,
                    LocalDateTime::from);
        System.out.println("parseBestType="
                + bestLocal.getClass().getSimpleName());

        DateTimeFormatter inHcm =
                DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd HH:mm XXX", Locale.ROOT)
                    .withZone(zone);
        System.out.println("formattedZone="
                + inHcm.format(moment));

        DateTimeFormatter english =
                DateTimeFormatter.ofPattern(
                    "dd MMM uuuu", Locale.ENGLISH);
        System.out.println("english="
                + english.format(day));

        DateTimeFormatter smart =
                DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd", Locale.ROOT);
        System.out.println("smartAdjusted="
                + LocalDate.parse("2024-02-30", smart));
        System.out.println("strictValid="
                + LocalDate.parse("2024-02-29", STRICT_DATE));

        try {
            LocalDate.parse("2024-02-30", STRICT_DATE);
        } catch (DateTimeParseException ex) {
            System.out.println("strictRejected=true");
        }

        try {
            SHARED.format(local);
        } catch (DateTimeException ex) {
            System.out.println("missingOffset=true");
        }

        Instant nanos = Instant.parse(
                "2024-02-29T02:30:45.123456789Z");
        System.out.println("nanoseconds="
                + DateTimeFormatter.ISO_INSTANT.format(nanos));

        ExecutorService pool = Executors.newFixedThreadPool(4);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < 4; worker++) {
                futures.add(pool.submit(() -> {
                    int verified = 0;
                    for (int i = 0; i < 250; i++) {
                        String encoded = SHARED.format(offset);
                        OffsetDateTime restored =
                                OffsetDateTime.parse(encoded, SHARED);
                        if (!offset.equals(restored)) {
                            throw new AssertionError("round-trip failed");
                        }
                        verified++;
                    }
                    return verified;
                }));
            }

            int totalVerified = 0;
            for (Future<Integer> f : futures) {
                totalVerified += f.get();
            }
            System.out.println("sharedFormatterRoundTrips="
                    + totalVerified);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Compile and run commands:

~~~bash
javac -encoding UTF-8 IsoDateTimeFormatterDemo.java
java IsoDateTimeFormatterDemo
~~~

**Expected output with `Asia/Ho_Chi_Minh` zone rules applied to the 2024 date:**

~~~text
date=2024-02-29
time=09:30:45
localDateTime=2024-02-29T09:30:45
offsetDateTime=2024-02-29T09:30:45+07:00
zonedDateTime=2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]
instant=2024-02-29T02:30:45Z
basic=20240229
ordinal=2024-060
week=2024-W09-4
parsedBasic=2024-02-29
parsedOrdinal=2024-02-29
parsedWeek=2024-02-29
offsetToInstant=2024-02-29T02:30:45Z
parsedZoned=2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]
parsedInstant=2024-02-29T02:30:45Z
sameInstant=true
parseBestType=LocalDateTime
formattedZone=2024-02-29 09:30 +07:00
english=29 Feb 2024
smartAdjusted=2024-02-29
strictValid=2024-02-29
strictRejected=true
missingOffset=true
nanoseconds=2024-02-29T02:30:45.123456789Z
sharedFormatterRoundTrips=1000
~~~

### Key output explanations

1. **`date/time/localDateTime`:** local constants contain the corresponding date/time fields without adding an offset.
2. **`offsetDateTime` and `zonedDateTime`:** both have `+07:00`, while the zoned version also preserves `[Asia/Ho_Chi_Minh]`.
3. **`instant` and `offsetToInstant`:** both yield `02:30:45Z` after subtracting the seven-hour offset.
4. **`basic/ordinal/week`:** the same leap day Feb 29 is represented in three different schemas; parsing brings all three back to the same `LocalDate`.
5. **`parseBestType=LocalDateTime`:** the input has neither offset nor zone, so the queries requiring them lack sufficient fields; the `LocalDateTime::from` query succeeds.
6. **`formattedZone`:** `withZone` allows formatting an `Instant` using local calendar fields in Ho Chi Minh City, rather than assuming the JVM's default time zone.
7. **`smartAdjusted`:** a custom `ofPattern` defaults to SMART and can adjust Feb 30 to the end of the month; `strictRejected` proves the STRICT configuration rejects it.
8. **`missingOffset`:** `LocalDateTime` lacks an offset field to format with `ISO_OFFSET_DATE_TIME`. Catch the exception at the boundary rather than assuming the formatter will pick `+00:00`.
9. **`nanoseconds`:** the `ISO_INSTANT` formatter preserves fractional seconds up to 9 digits in the example.
10. **`sharedFormatterRoundTrips=1000`:** four workers, 250 format/parse iterations each using the same immutable `SHARED`. There is no shared mutable state requiring the formatter to lock. Results are printed only after `Future.get()`, so they do not depend on task completion order.

The program does not use `LocalDateTime.now()`, the default locale, or the default time zone. Aside from region zone data requiring corresponding rules, its output is deterministic for fixed inputs.

## 13. Common mistakes and fixes

### Mistake 1 — Using one type's formatter with a temporal missing fields

~~~java
LocalDateTime local =
    LocalDateTime.of(2024, 2, 29, 9, 30);

// Counter-example: requires offset, but local does not have one.
DateTimeFormatter.ISO_OFFSET_DATE_TIME.format(local);
~~~

When you need a timestamp with an offset, obtain the **real** offset/zone information, construct an `OffsetDateTime`/`ZonedDateTime`, and then format it. Do not arbitrarily attach UTC to a local datetime with an unknown region.

### Mistake 2 — Confusing `ISO_ZONED_DATE_TIME` with pure ISO-8601

Strings with `[Asia/Ho_Chi_Minh]` are a Java ISO-like convenience; not every external ISO parser can read them. In REST/JSON, it is often cleaner to exchange `ISO_OFFSET_DATE_TIME` for the timestamp and a separate `zoneId` field when the region is genuinely needed.

### Mistake 3 — Treating `LocalDateTime` as a unique timestamp

`2024-02-29T09:30:45` lacks an offset and does not identify a single instant. If data comes from multiple regions, ordering events must rely on `Instant` or enough information to convert to one.

### Mistake 4 — Using the `YYYY-MM-dd` pattern when wanting calendar year

`Y` is **week-based-year**, which can cause late December dates to be written as belonging to the "new year" by week. Use `uuuu-MM-dd` for the ISO calendar year; test dates near Dec 31 and Jan 01.

### Mistake 5 — Using `yyyy` with STRICT while omitting era

`yyyy` is `YEAR_OF_ERA`. In strict parsing, a missing era can prevent resolving into `LocalDate`. Choose `uuuu`, or design a pattern that includes the era when needed.

### Mistake 6 — Believing every custom pattern is strict by default

`ofPattern` defaults to SMART. If the system must reject Feb 30, configure `withResolverStyle(ResolverStyle.STRICT)` and unit-test invalid dates.

### Mistake 7 — Assuming `ISO_LOCAL_TIME` and `ISO_INSTANT` are always fixed-length

Seconds/fractional parts are printed depending on the value; `ISO_INSTANT` can have no fraction or 3/6/9 digits. If storing in a fixed `CHAR` column, account for variable length or an explicit precision schema.

### Mistake 8 — Confusing `MM` and `mm`, `HH` and `hh`

`MM` = month; `mm` = minute. `HH` = 24-hour clock; `hh` = 12-hour clock needing AM/PM to be unambiguous. One wrong uppercase/lowercase letter can break the schema or fail parsing.

### Mistake 9 — Using ISO constants to format for user culture

ISO constants are meant for technical exchange schemas; user interfaces may need an explicit `Locale` and `FormatStyle`. Do not use `ISO_LOCAL_DATE` expecting it to become `dd/MM/yyyy` just because of a `vi-VN` locale.

### Mistake 10 — Using a formatter without `ZoneId` to format an `Instant` as local time

An `Instant` represents a point in time, not date-time fields in a local zone. Use `instant.atZone(zone)` or a custom formatter with `withZone(zone)`.

### Mistake 11 — Treating successful parsing as business-valid data

A syntactically parsed timestamp can still be out of allowed range, from the wrong region, or fall in an ambiguous DST overlap when a user enters local time. Validate **business rules** separately after parsing; a formatter does not know delivery cutoff rules, opening hours, or DST policies.

### Mistake 12 — Sharing a mutable `DateTimeFormatterBuilder` across workers

`DateTimeFormatter` is immutable/thread-safe; the builder used to assemble configuration is mutable. Only share the formatter **after calling** `toFormatter()`, never share a builder while it is being modified.

### Mistake 13 — Expecting every ISO constant to contain a time zone/offset

`ISO_LOCAL_DATE_TIME` is local only. `ISO_DATE_TIME` has **optional** offset/zone. If the receiver needs an instant, do not allow a missing offset and guess the zone; the schema should state "offset required" or "UTC Instant."

### Mistake 14 — Using `parseBest` without checking the returned type

`parseBest` returns a `TemporalAccessor` chosen by query order. If a system accepts multiple variants, branch or convert with checks to avoid treating local time as an instant. In APIs where input can be controlled, a single formatter and specific parsed type are usually easier to maintain.

### Mistake 15 — Assuming a formatter picks up time-zone rule changes by itself

Region `ZoneId` values have tzdb rules that can update across JDK/runtime versions. An immutable formatter does not guarantee every JDK release will display the same local time for regions/dates affected by rule changes. For critical timestamp tests, use fixed `Instant` and `ZoneId` values and verify the actual tzdb version/rules.

## 14. Quick comparison: which formatter for which requirement?

| Requirement | Data type | Typically suitable formatter |
| --- | --- | --- |
| Store birth date without time | `LocalDate` | `ISO_LOCAL_DATE` |
| Store daily opening hours | `LocalTime` | `ISO_LOCAL_TIME` |
| Read an appointment 09:30 in local wall time | `LocalDateTime` + separate `ZoneId` when needed | `ISO_LOCAL_DATE_TIME` |
| Exchange timestamps with offset | `OffsetDateTime` | `ISO_OFFSET_DATE_TIME` |
| Keep region zone in a Java-oriented format | `ZonedDateTime` | `ISO_ZONED_DATE_TIME`; verify receiver compatibility |
| Store/log a unique UTC timestamp | `Instant` | `ISO_INSTANT` |
| Read compact dates from a system specifying `yyyyMMdd` | `LocalDate` | `BASIC_ISO_DATE` |
| Report the Nth day of the year | `LocalDate` | `ISO_ORDINAL_DATE` |
| Reporting schedule based on ISO weeks | `LocalDate` | `ISO_WEEK_DATE` |
| Custom formatting for UI | `LocalDate`/`LocalDateTime` as required | `ofPattern(..., Locale)` or `ofLocalizedDate` |
| Protocol requiring RFC 1123 | Type with date/time and offset or zone | `RFC_1123_DATE_TIME` |
| Input with/without offset depending on source | `TemporalAccessor` then specific query | `ISO_DATE_TIME.parseBest`; prefer explicit schema if possible |

## 15. Checklist when working with `DateTimeFormatter`

1. **Is the goal formatting or parsing?** Identify the output string and target temporal type.
2. **Is it the right ISO constant?** Distinguish `ISO_LOCAL_DATE_TIME`, `ISO_OFFSET_DATE_TIME`, `ISO_ZONED_DATE_TIME`, `ISO_INSTANT`.
3. **Is a true instant needed?** If so, input must carry an offset/zone or have explicitly provided conversion rules.
4. **Does the receiver understand `[ZoneId]`?** This is Java's ISO-like extension.
5. **Have you accounted for optional parts?** `ISO_DATE`/`ISO_TIME`/`ISO_DATE_TIME` can omit offset; `parseBest` must handle the resulting type.
6. **Is strict date validity required?** Use strict ISO constants or custom `withResolverStyle(STRICT)`.
7. **Does the pattern confuse `u/y/Y` or `M/m`?** Test both year boundaries and leap years.
8. **What is the Locale?** ISO machine schemas differ from human-friendly text.
9. **Is the time zone explicit?** When formatting an `Instant` to local time, use `withZone` or `atZone`.
10. **Is precision handled?** Fractional seconds can vary in length; databases/APIs must preserve the required precision.
11. **Using a formatter across multiple threads?** `DateTimeFormatter` can be shared; do not share a mutable builder being assembled.
12. **Have invalid inputs been tested?** Feb 30, missing time zone, wrong offset, hour 25:00, DST gap/overlap if using regions.
13. **Is there a dependency on runtime tzdb or locale data?** For sensitive results, verify the runtime environment.
14. **Are there round-trip tests?** Check that `parse(format(x))` yields the expected value/preserved fields; do not assume a local formatter preserves an instant that was never there.
15. **Same instant but different local representation?** If comparing points in time, compare `Instant`/`isEqual`, not formatted display strings.

**Conclusion:** `DateTimeFormatter` and the ISO constants are current, immutable, thread-safe APIs useful for defining clear date-time schemas. Choose `ISO_LOCAL_*` for values **without an offset**, `ISO_OFFSET_*` for values **with an offset**, `ISO_ZONED_DATE_TIME` when you need to carry **`ZoneId` in an ISO-like format**, and `ISO_INSTANT` for **a UTC instant**. When custom formatting is needed, understand pattern letters, locale, and `ResolverStyle` properly; a formatter is no substitute for business decisions regarding time zones or DST.

## Official documentation

- [Oracle Java SE 26 — DateTimeFormatter: all ISO constants, patterns, parsing, and thread-safety](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 26 — DateTimeFormatterBuilder: configuring formatters and optional sections](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html)
- [Oracle Java SE 26 — ResolverStyle: STRICT, SMART, and LENIENT](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html)
- [Oracle Java SE 26 — LocalDate and LocalDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
- [Oracle Java SE 26 — OffsetDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html)
- [Oracle Java SE 26 — ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [Oracle Java SE 26 — Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
