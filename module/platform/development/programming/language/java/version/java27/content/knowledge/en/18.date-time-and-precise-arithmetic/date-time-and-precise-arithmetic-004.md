# DateTimeFormatter and Strict Temporal Parsing in Java 27

A string like `2026-02-30` looks like an ISO date, yet February 30 does not exist. The string `27/11/2026` may be understood properly in Vietnam, whereas another system expects month/day/year order. The time `2026-03-29 02:30` may not exist in a region transitioning to daylight saving time, while in another region it is completely valid.

To handle these cases, the **Date, Time, and Precise Arithmetic** chapter in Java 27 uses the types in `java.time` and the formatting/parsing facilities in `java.time.format`. The focus of this lesson is **`DateTimeFormatter`**: how to define patterns, enforce validity with **`ResolverStyle.STRICT`**, handle locales, offsets, and time zones, and design testable APIs that accept external temporal data.

Only **current** Java 27 APIs are used. `DateTimeFormatter` and the `java.time` types have been stable across many Java releases, are immutable by design, and are suited for new applications; there is no need to rely on legacy date/time parsers. Official documentation: [DateTimeFormatter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html), [DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html), [ResolverStyle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/ResolverStyle.html).

## 1. Choose the Right Temporal Type Before Parsing

A date-time string does not fully define its own meaning. Before choosing a formatter, determine whether the caller intends to represent a **calendar date**, **time of day**, **local date-time**, **absolute instant**, or **time bound to time-zone rules**.

| Java type | Represents | Example usage |
| --- | --- | --- |
| `LocalDate` | Date on the ISO calendar, no time/zone | Date of birth, payment date |
| `LocalTime` | Time of day, no date/zone | Daily opening hours |
| `LocalDateTime` | Local date and time, **offset or zone unknown** | Appointment on a local clock |
| `OffsetDateTime` | Date-time with a **UTC offset** such as `+07:00` | Timestamps exchanged between systems |
| `ZonedDateTime` | Date-time with `ZoneId` and region rules | Meeting in `Europe/Paris` |
| `Instant` | A point on the UTC timeline | Event timestamps, normalized logs |
| `YearMonth` | Month and year | Billing/statement period |
| `MonthDay` | Day and month without year | Anniversary date |
| `Duration` | Time interval based on seconds and nanoseconds | Timeout or processing duration |
| `Period` | Calendar interval in days/months/years | Monthly addition cycle |

**Design rule:** `LocalDateTime` is **not sufficient** to determine an `Instant`. You need an offset, a `ZoneId` with an ambiguity-resolution policy, or other information defined by the contract. Never treat local time as UTC by default.

## 2. `DateTimeFormatter`: Formatting and Parsing

`DateTimeFormatter` is an **immutable, thread-safe** class. Typically, a formatter is created once and reused across many format/parse calls, including across threads. Methods such as `withLocale`, `withZone`, and `withResolverStyle` return a **new formatter**, leaving the original unchanged.

### 2.1. Using Built-In ISO Formats

For inter-system data, standard ISO formats are usually easier to integrate than custom string patterns.

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

public class BasicDateExample {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 27);

        String text = date.format(DateTimeFormatter.ISO_LOCAL_DATE);
        System.out.println(text); // 2026-11-27

        LocalDate parsed = LocalDate.parse(
                "2026-11-27", DateTimeFormatter.ISO_LOCAL_DATE);
        System.out.println(parsed.equals(date)); // true
    }
}
~~~~

Commonly used standard formatters:

| Formatter | Target | Example |
| --- | --- | --- |
| `ISO_LOCAL_DATE` | ISO date | `2026-11-27` |
| `BASIC_ISO_DATE` | ISO date without separators | `20261127` |
| `ISO_LOCAL_TIME` | ISO time without offset | `09:30:15` |
| `ISO_LOCAL_DATE_TIME` | ISO local date-time | `2026-11-27T09:30:15` |
| `ISO_OFFSET_DATE_TIME` | Date-time with offset | `2026-11-27T09:30:15+07:00` |
| `ISO_ZONED_DATE_TIME` | Date-time with zone info | `2026-11-27T09:30:15+07:00[Asia/Ho_Chi_Minh]` |
| `ISO_INSTANT` | Absolute instant in UTC form | `2026-11-27T02:30:15Z` |
| `RFC_1123_DATE_TIME` | Date-time in RFC 1123 format | Common in protocol headers |

Predefined ISO formatters have their own rules regarding syntactic flexibility. For example, they may accept valid ISO variants broader than a custom machine-to-machine template. **Do not assume an ISO formatter enforces an exact 10-character check** for all product policies; if your system requires an exact length and character set, enforce that requirement separately.

### 2.2. Using `ofPattern` for Custom Formats

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class CustomFormatExample {
    private static final DateTimeFormatter DISPLAY =
            DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT);

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 27);
        System.out.println(DISPLAY.format(date)); // 27/11/2026

        LocalDate parsed = LocalDate.parse("27/11/2026", DISPLAY);
        System.out.println(parsed); // 2026-11-27
    }
}
~~~~

The snippet above demonstrates symmetric formatting and parsing, but to accept **untrusted input**, you must also set `ResolverStyle.STRICT`. Reason: a formatter created via `ofPattern` defaults to **`ResolverStyle.SMART`**, which can adjust a calendar-invalid date into a valid one.

## 3. Pattern Letters to Remember

Pattern letters are **case-sensitive**, and symbol counts matter along with the temporal field:

| Symbol | Meaning | Example or note |
| --- | --- | --- |
| `u` | Proleptic ISO calendar year | `uuuu`: 2026 |
| `y` | **Year-of-era** | `yyyy` needs attention under strict parsing |
| `G` | Era designator | `AD`, `BC` depending on locale |
| `Y` | **Week-based-year** | Can differ from calendar year near New Year |
| `M` | Month number/name in context | `MM`: 11, `MMM`: Nov |
| `L` | Standalone month | Differs from `M` in some languages |
| `d` | Day of month | `dd`: 27 |
| `D` | Day of year | `DDD`: 331 in a non-leap year |
| `E` | Day-of-week name | `EEE`: Fri (in English) |
| `e` / `c` | Localized / standalone day-of-week | Depends on week rules |
| `H` | Hour 0–23 | `HH`: 09 |
| `h` | Hour 1–12 | Usually paired with `a` (AM/PM) |
| `a` | AM/PM marker | Locale-dependent |
| `m` | Minute of hour | `mm`: 30 |
| `s` | Second of minute | `ss`: 15 |
| `S` | Fraction of second | `SSS`: 3-digit milliseconds |
| `n` | Nanosecond of second | Values from 0 to 999,999,999 |
| `X` / `x` | UTC offset per specified variants | `XXX`: `+07:00`; `X` can output `Z` at UTC |
| `Z` / `O` | RFC or localized offset | Match partner contract |
| `V` | `ZoneId` ID | `VV`: `Asia/Ho_Chi_Minh` |
| `z` | Locale-specific zone name | Can be ambiguous in data exchange |

Similar-looking symbols with different meanings:

~~~~text
uuuu-MM-dd   -> calendar year - month - day
YYYY-MM-dd   -> week-based year - month - day (unsuitable for regular ISO dates)

HH:mm        -> hour (0..23) : minute (0..59)
hh:mm a      -> hour (1..12) : minute AM/PM

MM           -> month
mm           -> minute
dd           -> day of month
DD           -> day of year
~~~~

**Important:** when an ISO calendar date is needed, prefer `uuuu-MM-dd` and avoid `YYYY-MM-dd`. `Y` depends on week rules (*week fields*) and locale; near year boundaries, it can yield a different year than `LocalDate`. Mixing a week-based year with calendar month/day can even produce a meaningless or unresolvable set of fields.

### 3.1. Separators, Literals, and Pattern Length

Characters outside pattern letters are generally treated as literals; alphabetic literal text must be enclosed in single quotes.

~~~~java
DateTimeFormatter dateTime = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd'T'HH:mm:ss", Locale.ROOT);

String text = dateTime.format(
        java.time.LocalDateTime.of(2026, 11, 27, 9, 30, 15));
System.out.println(text); // 2026-11-27T09:30:15
~~~~

To output a literal single quote, use two consecutive single quotes in the pattern. Unrecognized pattern letters or invalid repetition counts can cause `DateTimeFormatter.ofPattern` to throw `IllegalArgumentException` when creating the formatter.

Two-digit year patterns such as `yy` or `uu` typically use a **reduced year** relative to a base value, not simply "the current year abbreviated". For business data requiring full years, avoid accepting two-digit years without an explicit expansion convention.

## 4. The Two Phases of Parsing and `ResolverStyle`

Parsing with `DateTimeFormatter` essentially proceeds in two phases:

1. **Syntactic parsing:** matches text and separators, extracting `TemporalField → value` pairs from the input.
2. **Resolving into a date-time value:** combines year, month, day, hour, minute, offset, chronology, and checks whether they form a valid temporal value.

`ResolverStyle` primarily controls **phase 2**. It is not the same as whether the parser is case-sensitive or allows flexible field widths; those belong to phase 1 and have dedicated APIs on `DateTimeFormatterBuilder`.

| ResolverStyle | Meaning | Case of 2026-02-31 |
| --- | --- | --- |
| `STRICT` | Fields and field combinations must be calendar-valid | Rejected |
| `SMART` | May adjust certain combinations to valid values | Can adjust to 2026-02-28 |
| `LENIENT` | Allows resolving overflowing months/days arithmetically | May roll into another month |

Each chronology and field has its own rules; the table illustrates the ISO calendar. Do not use `SMART` or `LENIENT` for inputs that must represent the **exact date declared by the user**.

### 4.1. `ofPattern` Defaults to `SMART` — A Pitfall to Avoid

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter smart = DateTimeFormatter.ofPattern(
        "dd/MM/uuuu", Locale.ROOT);

DateTimeFormatter strict = smart.withResolverStyle(ResolverStyle.STRICT);

System.out.println(LocalDate.parse("31/02/2026", smart));
// 2026-02-28: SMART clamps the day exceeding the month's length.

// LocalDate.parse("31/02/2026", strict);
// DateTimeParseException: date does not exist.
~~~~

`withResolverStyle(STRICT)` returns a separate formatter; `smart` keeps its `SMART` policy. When exposing APIs that parse CSV, HTTP, or message-queue payloads, construct strict formatters right at declaration time rather than relying on the default.

### 4.2. Why `uuuu` Works Better Than `yyyy` with `STRICT`

`yyyy` is `YEAR_OF_ERA`: year **within an era**. It carries no era information on its own. `uuuu` is `YEAR`: the proleptic year, sufficient together with month and day to resolve an ISO `LocalDate`.

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter yearOfEra = DateTimeFormatter
        .ofPattern("dd/MM/yyyy", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

DateTimeFormatter prolepticYear = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

// LocalDate.parse("27/11/2026", yearOfEra);
// Can fail: no ERA to combine with YEAR_OF_ERA.

System.out.println(LocalDate.parse("27/11/2026", prolepticYear));
// 2026-11-27
~~~~

If the contract genuinely requires year-of-era, supply an era or default era explicitly via `DateTimeFormatterBuilder.parseDefaulting`. For modern ISO date-exchange systems, `uuuu` is usually clearer.

### 4.3. Use Built-In ISO Formatters When Possible

`DateTimeFormatter.ISO_LOCAL_DATE` and many built-in ISO formatters use `ResolverStyle.STRICT`. Thus:

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

System.out.println(LocalDate.parse(
        "2024-02-29", DateTimeFormatter.ISO_LOCAL_DATE));
// 2024-02-29 (valid leap year)

// LocalDate.parse("2025-02-29", DateTimeFormatter.ISO_LOCAL_DATE);
// DateTimeParseException: date does not exist in 2025.
~~~~

**`STRICT` does not guarantee all business constraints are satisfied.** The date `1900-01-01` is a valid ISO calendar date, yet may lie outside the booking range allowed by the application. Validate **business domains** after parsing.

## 5. Writing Reusable, Strict Parsing Methods

Rather than scattering patterns throughout the codebase, define an immutable formatter and a method with a clear contract:

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;
import java.util.Objects;

public final class BusinessDates {
    private BusinessDates() {
    }

    private static final DateTimeFormatter DATE_INPUT =
            DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    /**
     * Accepts a date in exact day/month/year order, e.g., 27/11/2026.
     * Does not adjust nonexistent dates to another date.
     */
    public static LocalDate parseDate(String input) {
        Objects.requireNonNull(input, "input");
        return LocalDate.parse(input, DATE_INPUT);
    }

    public static String formatDate(LocalDate date) {
        return DATE_INPUT.format(Objects.requireNonNull(date, "date"));
    }
}
~~~~

What is controlled here?

- **Day/month/year** semantics and `/` order are explicit.
- An invalid calendar date like `29/02/2025` is not silently fixed by `SMART`.
- Trailing garbage such as `27/11/2026abc` is rejected by full-string `LocalDate.parse`.
- The formatter can be shared and reused; it has no mutable internal state.

**Limitation to state clearly:** pattern syntax and strict resolving still do not enforce every constraint on length, digit script, or year range. If the contract requires **exactly** 10 ASCII characters `dd/MM/uuuu` with years from 0001 to 9999, add explicit shape validation and year-range checks:

~~~~java
private static final java.util.regex.Pattern EXACT_DATE =
        java.util.regex.Pattern.compile(
                "[0-9]{2}/[0-9]{2}/[0-9]{4}");

static LocalDate parseFixedDate(String input) {
    Objects.requireNonNull(input, "input");

    if (!EXACT_DATE.matcher(input).matches()) {
        throw new IllegalArgumentException(
                "Date must use dd/MM/yyyy with ASCII digits");
    }

    LocalDate date = LocalDate.parse(input, DATE_INPUT);
    if (date.getYear() < 1 || date.getYear() > 9999) {
        throw new IllegalArgumentException("Year is outside supported range");
    }
    return date;
}
~~~~

`EXACT_DATE` checks only **shape** and length; `LocalDate.parse(..., DATE_INPUT)` checks calendar validity. Place `EXACT_DATE` and `parseFixedDate` inside the same `BusinessDates` class above to reuse the `DATE_INPUT` constant. Error messages may refer to the familiar display form `dd/MM/yyyy`, while the actual Java pattern still uses `dd/MM/uuuu` for strict parsing.

When invoked from HTTP/CSV handlers, do not silently call `strip()` or drop extra characters if the contract forbids it. Input normalization is a **separate policy**: if used, document it clearly and apply it before parsing.

## 6. Date-Time, Offset, Zone, and Absolute Instants

The values `2026-11-27T09:30:15` and `2026-11-27T09:30:15+07:00` do not carry the same level of information:

~~~~text
2026-11-27T09:30:15                   -> LocalDateTime
2026-11-27T09:30:15+07:00             -> OffsetDateTime
2026-11-27T09:30:15+07:00[Asia/Ho_Chi_Minh] -> ZonedDateTime
2026-11-27T02:30:15Z                  -> Instant (same instant as +07:00 above)
~~~~

### 6.1. Parsing and Normalizing Offset-Bearing Instants

~~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

OffsetDateTime received = OffsetDateTime.parse(
        "2026-11-27T09:30:15+07:00",
        DateTimeFormatter.ISO_OFFSET_DATE_TIME);

Instant instant = received.toInstant();
System.out.println(instant); // 2026-11-27T02:30:15Z
~~~~

`+07:00` is an **offset**: a displacement from UTC at that point in time. It is **not** the name of a `ZoneId` carrying history and offset-change rules. Two places may share the same offset at one point in time while following different rules in the future.

If the system only records past events, `Instant` is usually appropriate. To format back for the user's zone:

~~~~java
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter display = DateTimeFormatter
        .ofPattern("dd/MM/uuuu HH:mm:ss VV", Locale.ROOT)
        .withZone(userZone);

System.out.println(display.format(instant));
// 27/11/2026 09:30:15 Asia/Ho_Chi_Minh
~~~~

`withZone` returns a new formatter with a zone override when needed. To display the same `Instant` in another region, build a formatter with the target `ZoneId`; do not replace `Instant` with `LocalDateTime` and guess offsets.

### 6.2. Parsing `ZonedDateTime` with a Region ID

~~~~java
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

ZonedDateTime zoned = ZonedDateTime.parse(
        "2026-11-27T09:30:15+07:00[Asia/Ho_Chi_Minh]",
        DateTimeFormatter.ISO_ZONED_DATE_TIME);

System.out.println(zoned.getZone()); // Asia/Ho_Chi_Minh
System.out.println(zoned.toInstant()); // 2026-11-27T02:30:15Z
~~~~

`ZoneId` holds regional rule information. Over the long term, governments may change time-zone laws; applications must use time-zone data updated with the runtime environment. Never hardcode `+07:00` in place of every `ZoneId` worldwide.

### 6.3. Why `LocalDateTime` Cannot Produce an `Instant` Alone

~~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime local = LocalDateTime.parse("2026-11-27T09:30:15");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

System.out.println(local.atZone(zone).toInstant());
// 2026-11-27T02:30:15Z
~~~~

This snippet **explicitly supplies the zone**. If the data source omits a zone, the API must have a policy to determine the zone from configuration, user profile, or another field. `ZoneId.systemDefault()` depends on the host machine and can yield different results between development and production environments for the same input.

### 6.4. DST Gaps and Overlaps: Valid Syntax Is Not Enough

In regions with **Daylight Saving Time (DST)**, a local wall-clock time can:

- **Not exist (gap):** clocks jump from 01:59 to 03:00, so 02:30 is skipped.
- **Occur twice (overlap):** clocks fall back, so 02:30 can correspond to two different instants.

For `Europe/Paris` under current DST rules, illustrative dates are 2026-03-29 (gap) and 2026-10-25 (overlap). Regional data follows the JVM's tzdb version, so verify actual rules when working with future dates.

**Pitfall:** `LocalDateTime.atZone(zone)` is designed to **resolve** gaps/overlaps per API rules, meaning it will not reject every ambiguous local time. In a gap it can push the local time forward; in an overlap it chooses a default offset unless instructed otherwise.

If the contract requires **accepting only local times that map uniquely to a single instant**, check `ZoneRules.getValidOffsets`:

~~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class UnambiguousTimeParser {
    private static final ZoneId ZONE = ZoneId.of("Europe/Paris");
    private static final DateTimeFormatter INPUT = DateTimeFormatter
            .ofPattern("uuuu-MM-dd'T'HH:mm", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    static ZonedDateTime parse(String text) {
        LocalDateTime local = LocalDateTime.parse(
                Objects.requireNonNull(text, "text"), INPUT);

        List<ZoneOffset> offsets =
                ZONE.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                    "Local date-time is nonexistent or ambiguous in zone");
        }
        return ZonedDateTime.ofStrict(local, offsets.getFirst(), ZONE);
    }

    public static void main(String[] args) {
        System.out.println(parse("2026-11-27T09:30"));

        // parse("2026-03-29T02:30"); // Gap: rejected
        // parse("2026-10-25T02:30"); // Overlap: rejected
    }
}
~~~~

Meaning of `getValidOffsets(local)` results:

| Offset count | Meaning | Example strict policy |
| --- | --- | --- |
| 0 | Local time **does not exist** in zone (gap) | Reject |
| 1 | Uniquely resolves to one offset | Accept |
| 2 | Local time is **ambiguous** due to overlap | Reject or require caller to specify offset |

Some applications intentionally accept overlaps by taking the earlier or later offset; that is valid too **if the contract states it explicitly**. When an offset is supplied by the caller, `ZonedDateTime.ofStrict(local, offset, zone)` verifies that the offset is valid for that local time and zone.

### 6.5. Do Not Use Short Time-Zone Abbreviations as Technical Identifiers

Abbreviations like `CST` or `IST` can refer to multiple zones worldwide. When exchanging data, prefer:

- `Instant` or ISO strings with offsets to denote **past instants**.
- IANA zone IDs like `Asia/Ho_Chi_Minh` or `Europe/Paris` when storing **zone rules** for future appointments.
- UIs may display localized zone names for readability, but never use display names as storage keys.

## 7. Locale, Local Digits, and Chronology

### 7.1. Locale for Display Data

Locale affects month names, weekday names, and long/short formatting styles:

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

LocalDate date = LocalDate.of(2026, 11, 27);
Locale vietnamese = Locale.forLanguageTag("vi-VN");

DateTimeFormatter localized = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .withLocale(vietnamese);

System.out.println(localized.format(date));
// Output formatted according to the Java runtime's vi-VN locale conventions.
~~~~

Do not hardcode exact localized output strings in tests if your application permits JDK formatting data updates. Patterns from `ofLocalizedDate` can vary by locale, CLDR data, or platform updates.

For **machine-to-machine protocols**, use explicit ISO patterns or `DateTimeFormatter.ISO_*` instead of `ofLocalizedDate`, because exchanged data must not depend on machine language settings.

### 7.2. Parsing Month Names Must Match the Locale

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter english = DateTimeFormatter
        .ofPattern("d MMM uuuu", Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate parsed = LocalDate.parse("27 Nov 2026", english);
System.out.println(parsed); // 2026-11-27
~~~~

If a pattern uses month names (`MMM`/`MMMM`), parsing depends on the locale. Do not expect English month names to be parsed by a Vietnamese-configured formatter or vice versa. Define and pass the locale per the **input contract**, rather than relying on an arbitrary default locale.

### 7.3. `DecimalStyle` and Numbering Systems

`DateTimeFormatter` carries a `DecimalStyle`, governing the zero digit character, plus/minus signs, and decimal separators used during formatting/parsing:

~~~~java
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("ar");
DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", locale)
        .withDecimalStyle(DecimalStyle.of(locale));
~~~~

This illustrates **explicitly configuring** the digit system for a locale. Do not assume every locale uses the same set of digit glyphs. If a system accepts only ASCII digits, use a machine-to-machine formatter and enforce ASCII literals separately at the input boundary.

### 7.4. Chronology Is Not Synonymous with Locale

`Locale` and **chronology** are distinct concepts. An application can display dates in Vietnamese while still using the ISO calendar. If a non-ISO calendar is needed, `java.time.chrono` provides types such as `JapaneseChronology` and `ThaiBuddhistChronology`; do not assume changing the locale changes the calendar system.

`DateTimeFormatter.withChronology(...)` returns a formatter with a chronology override; it can convert dates during formatting and affect date resolution during parsing. Use it only when the contract actually requires that calendar. For typical backend ISO data, `LocalDate` paired with an ISO formatter and ISO chronology is easiest to control.

## 8. `DateTimeFormatterBuilder` for Formats with Optional Parts

When input allows multiple forms, `DateTimeFormatterBuilder` lets you clearly specify required and optional parts. The builder is **mutable and not thread-safe**; once `toFormatter()` is called, the resulting `DateTimeFormatter` is **immutable and thread-safe**.

### 8.1. Date-Time with Optional Seconds

Suppose a system accepts both:

~~~~text
2026-11-27T09:30
2026-11-27T09:30:15
~~~~

We define a single formatter that strictly parses both forms:

~~~~java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

public class OptionalSecondsDemo {
    private static final DateTimeFormatter FORMATTER =
            new DateTimeFormatterBuilder()
                    .appendPattern("uuuu-MM-dd'T'HH:mm")
                    .optionalStart()
                        .appendLiteral(':')
                        .appendValue(ChronoField.SECOND_OF_MINUTE, 2)
                    .optionalEnd()
                    .parseDefaulting(ChronoField.SECOND_OF_MINUTE, 0)
                    .toFormatter(Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    public static void main(String[] args) {
        System.out.println(
                LocalDateTime.parse("2026-11-27T09:30", FORMATTER));
        // 2026-11-27T09:30

        System.out.println(
                LocalDateTime.parse("2026-11-27T09:30:15", FORMATTER));
        // 2026-11-27T09:30:15

        // LocalDateTime.parse("2026-11-27T09:30:99", FORMATTER);
        // DateTimeParseException: second is out of valid range.
    }
}
~~~~

Structure of the formatter:

1. `appendPattern` defines the mandatory fields.
2. `optionalStart()` and `optionalEnd()` wrap a section that may be absent.
3. `appendLiteral(':')` requires a colon if the seconds section appears.
4. `appendValue(SECOND_OF_MINUTE, 2)` requires exact two-digit seconds.
5. `parseDefaulting(SECOND_OF_MINUTE, 0)` defaults seconds to 0 **if the field was not parsed**.
6. `withResolverStyle(STRICT)` validates the resolved temporal values after parsing.

This demonstrates applying "flexible on declared structure, strict on values". The system accepts **two specific shapes**, without silently ignoring arbitrary missing fields or trailing characters.

### 8.2. Builder's `parseStrict()` vs. `ResolverStyle.STRICT`

Two similarly named APIs control **two different phases**:

| API | Affects | Example |
| --- | --- | --- |
| `DateTimeFormatterBuilder.parseStrict()` | **Phase 1:** reading characters, field widths, signs, and builder parsing rules | Require exact digit count for a field |
| `DateTimeFormatter.withResolverStyle(STRICT)` | **Phase 2:** resolving and validating combinations of temporal fields | Reject Feb 31 |
| `DateTimeFormatterBuilder.parseCaseSensitive()` | Phase 1, case-sensitive matching | Month letters and literals |
| `DateTimeFormatterBuilder.parseCaseInsensitive()` | Phase 1, case-insensitive parsing | Month names or a declared `T` marker |

By default, the builder uses **parse strict** and **case-sensitive** in phase 1. However, a formatter built with ordinary `ofPattern` still uses the **SMART resolver** in phase 2; do not conflate the two settings.

To allow case-insensitive month names while still rejecting nonexistent dates:

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter parser = new DateTimeFormatterBuilder()
        .parseCaseInsensitive()
        .appendPattern("d MMM uuuu")
        .toFormatter(Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

System.out.println(LocalDate.parse("27 nOv 2026", parser));
// 2026-11-27

// LocalDate.parse("31 fEb 2026", parser);
// Still fails calendar validation despite case insensitivity.
~~~~

`parseCaseInsensitive()` adjusts only **how syntax is read**; it does not bypass `STRICT` resolver checks.

### 8.3. Using `parseBest` When Input Has Multiple Levels of Detail

For example, accepting either a standalone date or a date with time, and handling them as **different types**:

~~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.ResolverStyle;
import java.time.temporal.TemporalAccessor;
import java.util.Locale;

public class ParseBestDemo {
    private static final DateTimeFormatter FORMAT = new DateTimeFormatterBuilder()
            .append(DateTimeFormatter.ISO_LOCAL_DATE)
            .optionalStart()
                .appendLiteral('T')
                .append(DateTimeFormatter.ISO_LOCAL_TIME)
            .optionalEnd()
            .toFormatter(Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    static TemporalAccessor parse(String text) {
        return FORMAT.parseBest(
                text, LocalDateTime::from, LocalDate::from);
    }

    public static void main(String[] args) {
        TemporalAccessor a = parse("2026-11-27");
        TemporalAccessor b = parse("2026-11-27T09:30:15");

        System.out.println(a instanceof LocalDate);     // true
        System.out.println(b instanceof LocalDateTime); // true
    }
}
~~~~

`parseBest` tries queries in order from **most informative** to least informative. In the case above, `LocalDateTime` is tried before `LocalDate`. Do not claim to "handle both automatically" by just calling `LocalDate.parse` when input can include a time; specify the returned types explicitly.

### 8.4. `withResolverFields`: Use Carefully When Redundant Fields Exist

A formatter may parse day-of-month, day-of-year, and day-of-week together. By default, Java cross-checks declared fields to verify they are consistent.

`withResolverFields(...)` lets you **filter the set of fields passed to the resolve phase**. This is an advanced tool, useful when data includes multiple date representations, yet dropping a conflicting field can **accidentally silence an error**.

Do not use `withResolverFields` to "fix" invalid input. Determine which fields are authoritative and which are purely for display or cross-checking, then design a consistent parsing contract.

## 9. Parsing Incomplete Date-Times: `YearMonth`, `MonthDay`, and Defaults

Not every temporal input includes all of year, month, day, hour, and second. Coercing incomplete data into a fuller type can invent information **never supplied by the user**.

### 9.1. Billing Periods: `YearMonth`

~~~~java
import java.time.YearMonth;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter period = DateTimeFormatter
        .ofPattern("uuuu-MM", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

YearMonth billingPeriod = YearMonth.parse("2026-11", period);
System.out.println(billingPeriod); // 2026-11
System.out.println(billingPeriod.lengthOfMonth()); // 30
~~~~

If a user only selects **month/year**, retain `YearMonth` rather than inventing day 01 at the input boundary. When the application genuinely needs a period start date, call `billingPeriod.atDay(1)` where that policy lives.

### 9.2. Anniversaries Without a Year: `MonthDay`

~~~~java
import java.time.MonthDay;

MonthDay anniversary = MonthDay.parse("--02-29");
System.out.println(anniversary); // --02-29
~~~~

`MonthDay` stores month/day without a year, including Feb 29 which is valid in leap years. When converting to `LocalDate`, the caller must supply a year and decide how to handle invalid combinations in that year. Silently choosing an arbitrary year during parsing is an error-prone hidden policy.

### 9.3. Time Without Seconds and Time with Milliseconds

~~~~java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter minutes = DateTimeFormatter
        .ofPattern("HH:mm", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalTime parsed = LocalTime.parse("09:30", minutes);
System.out.println(parsed); // 09:30
~~~~

When input has fixed 3-digit milliseconds, `HH:mm:ss.SSS` is a clear choice. When accepting ISO time with variable nanosecond precision, consider `DateTimeFormatter.ISO_LOCAL_TIME` or configure a pattern/builder matching the permitted precision. Do not mistake `SSS` for milliseconds as an **independent field**: it represents the **first 3 digits of the fractional second**.

## 10. Error Handling with `DateTimeParseException`

`DateTimeParseException` (a subtype of `DateTimeException`) provides:

- `getParsedString()`: the string passed to parsing.
- `getErrorIndex()`: the error index in the input (may be `-1` if no specific position is identified).
- `getMessage()`: the library's error description.

Do not dump raw sensitive inputs into logs or HTTP responses just because the exception contains them. Date-time strings are usually non-sensitive, yet records may contain customer IDs, user data, or concatenated fields.

### 10.1. Friendly Error Messages Without Swallowing Errors

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class DateInputValidationDemo {
    private static final DateTimeFormatter INPUT = DateTimeFormatter
            .ofPattern("dd/MM/uuuu", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    static LocalDate parseRequiredDate(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("date is required");
        }
        if (raw.length() > 64) {
            throw new IllegalArgumentException("date input is too long");
        }

        try {
            return LocalDate.parse(raw, INPUT);
        } catch (DateTimeParseException exception) {
            throw new IllegalArgumentException(
                    "Invalid date; expected dd/MM/yyyy and a real calendar date",
                    exception);
        }
    }

    public static void main(String[] args) {
        System.out.println(parseRequiredDate("27/11/2026"));

        // parseRequiredDate("31/02/2026");
        // IllegalArgumentException is exposed at the API boundary.
    }
}
~~~~

In this example, the API uses `IllegalArgumentException` to enforce input preconditions and **preserves the original exception as the cause**. For UIs or REST APIs, the controller layer can map this to a structured validation error.

**Never return a "fake valid" fallback value** such as the current date, `1970-01-01`, or `null` when parsing fails unless the contract explicitly specifies it. Doing so can cause events to be recorded at the wrong time.

### 10.2. When to Use `Optional` or Result Types?

If "no date provided" is a **normal, meaningful case**, `Optional<LocalDate>` can be used; if input is **malformed**, distinguish it clearly from absent input.

Example split:

~~~~java
// API accepts only valid date strings; throws an exception on error.
LocalDate parseRequired(String input);

// API allows the date field to be absent, but when present
// the date must still be valid.
Optional<LocalDate> parseOptional(String inputOrNull);
~~~~

These are **illustrative signatures**, not complete declarations you can place directly at top-level in a Java file. In practice, `parseOptional` should specify how `null`, empty strings, and permitted absent representations are treated; do not treat all parse failures as "no data".

## 11. Comprehensive Example: Accepting Appointment Times from an External System

Suppose a scheduling API receives:

~~~~json
{
  "localDateTime": "2026-11-27T09:30",
  "zoneId": "Asia/Ho_Chi_Minh",
  "durationMinutes": 45
}
~~~~

Input contract:

1. `localDateTime` matches exact `uuuu-MM-dd'T'HH:mm` with years 0001–9999, ASCII digits, no extra whitespace.
2. Date and time must exist in the ISO calendar; no `SMART` adjustment.
3. `zoneId` must be in the set of **zones permitted by the system**.
4. The local time in that zone must map to **exactly one offset** (no gap, no overlap).
5. `durationMinutes` is between 1 and 480.
6. The result includes start/end instants on the absolute timeline.

Complete program, saved as `AppointmentParserDemo.java`:

~~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

record AppointmentRequest(
        String localDateTime,
        String zoneId,
        int durationMinutes) {
}

record Appointment(
        Instant startsAt,
        Instant endsAt,
        ZoneId zone) {
}

public class AppointmentParserDemo {
    private static final Pattern EXACT_LOCAL_DATE_TIME =
            Pattern.compile(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}");

    private static final DateTimeFormatter LOCAL_FORMATTER =
            DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd'T'HH:mm", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    private static final Set<String> ALLOWED_ZONES =
            Set.of("Asia/Ho_Chi_Minh", "Europe/Paris");

    static Appointment parse(AppointmentRequest request) {
        Objects.requireNonNull(request, "request");

        String text = Objects.requireNonNull(
                request.localDateTime(), "localDateTime");
        String zoneText = Objects.requireNonNull(
                request.zoneId(), "zoneId");

        if (!EXACT_LOCAL_DATE_TIME.matcher(text).matches()) {
            throw new IllegalArgumentException(
                    "Expected uuuu-MM-dd'T'HH:mm with ASCII digits");
        }
        if (!ALLOWED_ZONES.contains(zoneText)) {
            throw new IllegalArgumentException("Unsupported zoneId");
        }
        if (request.durationMinutes() < 1
                || request.durationMinutes() > 480) {
            throw new IllegalArgumentException(
                    "durationMinutes must be between 1 and 480");
        }

        LocalDateTime local = LocalDateTime.parse(
                text, LOCAL_FORMATTER);
        if (local.getYear() < 1 || local.getYear() > 9999) {
            throw new IllegalArgumentException("Unsupported year");
        }

        ZoneId zone = ZoneId.of(zoneText);
        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);

        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                    "Local time must be valid and unambiguous in zone");
        }

        ZonedDateTime zoned = ZonedDateTime.ofStrict(
                local, offsets.getFirst(), zone);

        Instant startsAt = zoned.toInstant();
        Instant endsAt = startsAt.plus(
                Duration.ofMinutes(request.durationMinutes()));

        return new Appointment(startsAt, endsAt, zone);
    }

    public static void main(String[] args) {
        AppointmentRequest request = new AppointmentRequest(
                "2026-11-27T09:30",
                "Asia/Ho_Chi_Minh",
                45);

        Appointment parsed = parse(request);

        System.out.println(parsed.startsAt());
        // 2026-11-27T02:30:00Z
        System.out.println(parsed.endsAt());
        // 2026-11-27T03:15:00Z
        System.out.println(parsed.zone());
        // Asia/Ho_Chi_Minh
    }
}
~~~~

**Why does the code separate these steps?**

- The regex verifies **syntax and length** of the input.
- `LocalDateTime.parse` with `STRICT` validates **real calendar dates and times**.
- The allowed-zones list prevents accepting arbitrary zone IDs outside application policy.
- `getValidOffsets` checks that the time has a **unique mapping** in the zone.
- `ZonedDateTime.ofStrict` verifies the `(local, offset, zone)` tuple.
- `Instant` stores the result on the **absolute timeline**, suitable for persistence, comparison, and duration math.
- `Duration.ofMinutes` represents exact elapsed minutes on the timeline without assuming every local wall-clock hour lasts the same length across DST transitions.

Depending on the product, booking duration may mean "45 actual minutes" or "ends at 10:15 local time"; these are two different policies near DST boundaries. The example chooses **elapsed duration** by adding on `Instant`.

**About exceptions:** the example allows `DateTimeParseException` to propagate directly on invalid date-times. In an HTTP service, the web layer should catch `DateTimeException` or declared domain exceptions and return a consistent validation response. Never expose stack traces or internal exception details to end users.

## 12. Edge Cases Often Overlooked

### 12.1. Leap Years and Month-End Dates

ISO calendar rules go beyond checking `1 <= day <= 31`. April has 30 days; February has 28 days in common years and 29 in leap years. Years divisible by 100 are not leap years unless also divisible by 400.

Examples with `ResolverStyle.STRICT`:

| Input | Result |
| --- | --- |
| `2024-02-29` | Valid |
| `2025-02-29` | Rejected |
| `2026-04-31` | Rejected |
| `2000-02-29` | Valid (divisible by 400) |
| `1900-02-29` | Rejected |
| `2026-13-01` | Rejected |
| `2026-00-10` | Rejected |
| `2026-11-00` | Rejected |

Do not use `DateTimeFormatter.ofPattern("uuuu-MM-dd")` with the default `SMART` resolver if the business needs to reject invalid combinations. Likewise, do not re-implement leap-year logic manually when `LocalDate` already handles it.

### 12.2. Hour 24:00, Second 60, and Leap Seconds

Hours of the day in `HH` normally run from 00 to 23. Some text standards define special rules for **24:00** or **leap seconds**. Do not assume a custom `HH:mm:ss` formatter accepts all such variants under `STRICT`.

An example illustrating policy differences:

~~~~java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

// LocalDateTime.parse("2026-11-27 24:00", strict);
// STRICT rejects hour 24.

System.out.println(LocalDateTime.parse(
        "2026-11-27 23:59", strict));
// 2026-11-27T23:59
~~~~

`ISO_INSTANT` has dedicated handling for leap-second text and exposes info via `DateTimeFormatter.parsedLeapSecond()`. This is a specialized time-standard scenario, not a reason to make all input formatters lenient.

### 12.3. Digit Count for Nanoseconds

If a system transmits fixed three-digit milliseconds, `.SSS` matches that contract. When accepting ISO times with variable precision (e.g., three, six, or nine fractional digits), use an appropriate ISO formatter or `DateTimeFormatterBuilder.appendFraction` with the declared range.

~~~~java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;

LocalTime time = LocalTime.parse(
        "09:30:15.123456789",
        DateTimeFormatter.ISO_LOCAL_TIME);

System.out.println(time.getNano()); // 123456789
~~~~

Do not use `double` to represent nanoseconds when exact precision is needed: `LocalTime` and `Instant` provide integer fields for this unit.

### 12.4. Time-Zone Data Can Be Updated

`ZoneId` and `ZoneRules` depend on the runtime's time-zone rules database. A region may change its DST policy or offset in the future. If a system schedules appointments for upcoming months, use a named IANA region and define a clear policy for rule changes; do not replace it with a fixed offset simply because both produce the same result today.

### 12.5. Business Day Checks and Domain Bounds

`STRICT` confirms that a **date exists**; it does not verify:

- That the date is not before today (and "today" in which time zone).
- That the appointment does not fall on a holiday.
- That the end date is after the start date.
- That the booking time lies within business hours.
- Whether the duration exceeds organizational limits.

These checks belong in the **business layer** after parsing. For rules depending on "now", pass a `Clock` or read time from an explicit source for testability; do not hardcode `LocalDate.now()` deep inside methods.

## 13. Testing Formatters and Input Contracts

### 13.1. Test Matrix of Valid and Invalid Cases

Example for an API accepting `dd/MM/uuuu` strings with `ResolverStyle.STRICT`:

| Test category | Input | Expected outcome |
| --- | --- | --- |
| Normal valid | `27/11/2026` | Returns `LocalDate.of(2026,11,27)` |
| Valid leap day | `29/02/2024` | Accepted |
| Invalid leap day | `29/02/2025` | Rejected |
| Day 31 in April | `31/04/2026` | Rejected |
| Month 13 | `01/13/2026` | Rejected |
| Missing part | `11/2026` | Rejected |
| Trailing text | `27/11/2026ABC` | Rejected |
| Wrong order | `2026/11/27` | Rejected |
| Extra whitespace | ` 27/11/2026 ` | Rejected if contract forbids trimming |
| Null | `null` | Exception or documented result |
| Year out of business range | `27/11/0000` | Rejected if contract requires year >= 1 |
| Date outside booking range | `01/01/1900` | Parsed, then rejected in business step |

For formatters using `STRICT` without explicit ASCII constraints, test length and character-set cases according to the specific pattern. Do not impose ASCII expectations on a formatter configured with `DecimalStyle` for another numbering system.

### 13.2. Symmetric Parsing and Formatting Tests

A useful test is a **round-trip**:

~~~~java
LocalDate original = LocalDate.of(2026, 11, 27);
String formatted = BusinessDates.formatDate(original);
LocalDate reparsed = BusinessDates.parseDate(formatted);

System.out.println(original.equals(reparsed)); // true
~~~~

Round-trip testing only verifies that a value can be formatted and re-parsed with the same formatter; it **does not** prove the formatter rejects all invalid inputs. Negative tests (invalid inputs) are still mandatory.

For offset date-times, a round-trip might preserve the same `Instant` without necessarily reproducing every original detail if the formatter omits the zone, seconds, or fractional seconds. Compare precisely the fields guaranteed by the contract.

### 13.3. Fixing Clock and Zone in Tests

~~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-27T02:30:00Z"), zone);

System.out.println(LocalDate.now(fixed)); // 2026-11-27
~~~~

`Clock.fixed` guarantees tests do not depend on the system date. Pass `Clock` into services whose logic depends on the current time; never replace `Clock` with a hardcoded fixed date/time in production code.

### 13.4. With DST, Test Both Gaps and Overlaps

A test suite for a zone-aware scheduling API should cover:

- A normal local time with exactly one offset.
- A local time in a **gap**, rejected if policy requires exact existence.
- A local time in an **overlap**, rejected or requiring an explicit offset per policy.
- A caller-supplied UTC offset that **does not match the zone**.
- A date-time around year-end or a leap day.

Do not test only a zone with a constant offset; that misses many bugs involving `LocalDateTime` vs. `Instant`.

## 14. Common Mistakes When Parsing Time in Java

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using `ofPattern` and assuming it is strict | Default `SMART` resolver may alter nonexistent dates | `withResolverStyle(STRICT)` |
| Using `yyyy` with `STRICT` without supplying era | Cannot resolve `YEAR_OF_ERA` to an ISO date | Use `uuuu` or supply `ERA` |
| Using `YYYY` for calendar year | Year can differ near New Year | Use `uuuu` for calendar dates |
| Confusing `MM` with `mm` | Month/minute parsed incorrectly | Check pattern table |
| Confusing `HH` and `hh` | Fails to distinguish 24-hour vs. 12-hour clocks | For 12-hour, include AM/PM per contract |
| Treating `LocalDateTime` as UTC | Absolute instant is shifted | Supply explicit offset/zone before building `Instant` |
| Treating offset and `ZoneId` as the same | Fails on DST or future rule changes | Store IANA zone when region rules are needed |
| Parsing syntax without checking gaps/overlaps | Appointments shift silently or stay ambiguous | Check `getValidOffsets`, define policy |
| Using `ZoneId.systemDefault()` casually | Results vary across environments | Pass `ZoneId` via config or validated input |
| Using default locale when parsing month names | Input breaks across machines/languages | Declare `Locale` explicitly |
| Thinking Builder's `parseStrict()` sets `STRICT` resolver | Still allows `SMART` date clamping | Use `withResolverStyle(STRICT)` for phase 2 |
| Replacing invalid input with a default date | Hides errors and corrupts business state | Throw an exception or return explicit error result |
| Returning raw stack traces and inputs to users | Can leak sensitive data and internals | Normalize errors at the boundary |
| Calling `LocalDate.now()` directly in all tests | Tests fluctuate by date or time zone | Inject a fixed `Clock` |
| Forcing year/month inputs to day 1 at parse time | Fabricates unsupplied data | Use `YearMonth`, convert where policy lives |
| Using localized formatters for machine protocols | Output varies with locale/JDK data | Use explicit ISO formats |

## 15. Checklist for Designing Temporal Input APIs

- [ ] Clearly identified whether input represents `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, or `Instant`.
- [ ] Selected standard ISO formatters when appropriate, or explicit patterns when custom formatting is required.
- [ ] Distinguished `u` / `y` / `Y`, `M` / `m`, and `H` / `h`.
- [ ] Applied `ResolverStyle.STRICT` where calendar data must be exact.
- [ ] Validated fixed length or character sets separately if required outside the resolver.
- [ ] Selected `Locale` and `DecimalStyle` by contract, independent of host environment.
- [ ] Defined offset, `ZoneId`, and DST rules for all timezone-aware inputs.
- [ ] Handled gaps/overlaps when converting local date-times into absolute instants.
- [ ] Described optional fields explicitly via `DateTimeFormatterBuilder` and defaults where needed.
- [ ] Never silently replaced invalid date-times with fake defaults or swallowed exceptions.
- [ ] Validated business domain rules beyond calendar validity.
- [ ] Tested leap years, trailing characters, `null`, locales, time zones, gaps, and overlaps.
- [ ] Bounded input size when receiving data from untrusted sources.
- [ ] Defined error logging without exposing sensitive data.
- [ ] Used `Clock` for rules depending on "now" to enable deterministic tests.

## Official References

- [Java SE 27 – DateTimeFormatter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html): ISO formatters, pattern letters, `ofPattern`, `withLocale`, `withZone`, `withResolverStyle`, `parseBest`.
- [Java SE 27 – ResolverStyle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/ResolverStyle.html): two-phase parsing, `STRICT`/`SMART`/`LENIENT`.
- [Java SE 27 – DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): `optionalStart`/`optionalEnd`, `parseDefaulting`, `parseStrict`, `parseCaseInsensitive`.
- [Java SE 27 – DateTimeParseException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeParseException.html): managing error details and error index.
- [Java SE 27 – ChronoField](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoField.html): `YEAR` and `YEAR_OF_ERA`.
- [Java SE 27 – ZoneRules](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets` and DST cases.
- [Java SE 27 – ZonedDateTime](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html): conversions between local time, offset, and region ID.
- [Java SE 27 – Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): configurable and fixed clocks for testing.

**Conclusion:** `DateTimeFormatter` is more than a tool for turning a date-time into a string. It is part of the **temporal data contract**: governing syntax, calendar, locale, precision, and time-zone metadata. To parse strictly in Java 27, choose the right temporal type, use ISO formatters or explicit patterns with **`ResolverStyle.STRICT`**, enforce business bounds, and explicitly handle nonexistent or ambiguous local times in DST regions. Doing so prevents a date-like string with invalid semantics from silently turning into a different event.
