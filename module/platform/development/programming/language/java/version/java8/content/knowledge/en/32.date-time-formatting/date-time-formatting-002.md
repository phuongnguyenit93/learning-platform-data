# `ofPattern` and Pattern Components — `DateTimeFormatter` (Java 8+)

> **Topic:** Date-time formatting. `DateTimeFormatter.ofPattern` belongs to `java.time.format`, was introduced in Java 8, and remains the current API for formatting and parsing date-times according to a defined structure. This article focuses on **pattern letters**, distinguishing year/month/day from hour/minute/second, locales, offset/zone, optional sections, strict parsing, and real-world pitfalls.

## 1. What will you learn?

You will learn how to read and write patterns such as `dd/MM/uuuu`, `EEE, d MMM uuuu`, `hh:mm a`, `uuuu-MM-dd'T'HH:mm:ssXXX`; distinguish `u/y/Y`, `M/m`, `d/D`, `H/h`, `s/S`; use `Locale` in the right place; choose `ResolverStyle.STRICT` to validate input; and select the appropriate type among `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`.

## 2. A formatter is bidirectional, immutable, and thread-safe

```java
LocalDate date = LocalDate.of(2024, 2, 29);
DateTimeFormatter f = DateTimeFormatter.ofPattern("dd/MM/uuuu");

String text = date.format(f);            // "29/02/2024".
LocalDate parsed = LocalDate.parse(text, f); // 2024-02-29.
```

Both `date.format(f)` and `f.format(date)` format the same temporal object. `LocalDate.parse(text, f)` uses the formatter to parse text into an ISO date. An immutable `DateTimeFormatter` can be safely reused across threads; `withLocale`, `withZone`, and `withResolverStyle` return a new formatter instance without modifying the original.

**Not every temporal has every field.** `LocalDate` has no time; `LocalDateTime` has no offset or `ZoneId`. If a pattern requires `XXX`/`VV`, you need a temporal or a zone/offset configuration that provides them. A pattern does not automatically infer the time zone of a local time.

## 3. Creating a formatter and configuring locale

```java
DateTimeFormatter numberDate =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT);

DateTimeFormatter englishText =
        DateTimeFormatter.ofPattern(
                "EEE, d MMM uuuu", Locale.ENGLISH);

DateTimeFormatter strict = numberDate
        .withResolverStyle(ResolverStyle.STRICT);
```

`ofPattern(String)` uses the default FORMAT locale when day names, month names, or AM/PM are needed; the `ofPattern(String, Locale)` overload lets you fix the language explicitly. `Locale.ROOT` is suitable when the pattern only contains digits and separators, while `Locale.ENGLISH` makes sense if a protocol specifies text like `Feb`. Locale **is not a time zone**; `Locale.ENGLISH` does not convert a timestamp to London time.

Invalid patterns (wrong symbol, disallowed symbol width, missing quotes) can throw `IllegalArgumentException` when creating the formatter. Unparseable data or fields that cannot be resolved into a valid date-time can throw `DateTimeParseException`. Check both error types in the appropriate places.

## 4. Date, month, year, and week components

| Symbol | Meaning | Example |
| --- | --- | --- |
| `u` / `uuuu` | Proleptic ISO year | 2024 |
| `y` / `yyyy` | Year-of-era | 2024 (CE) |
| `G` | Era | AD depending on Locale |
| `Y` / `YYYY` | **Week-based-year**, not calendar year | Can roll over to the next year in late December |
| `M` | Numeric month | 2 |
| `MM` | Zero-padded numeric month | 02 |
| `MMM` | Abbreviated month name | Feb (English) |
| `MMMM` | Full month name | February (English) |
| `L` / `LLLL` | Stand-alone month | Depends on Locale |
| `d` / `dd` | Day of **month** | 9 / 09 |
| `D` / `DDD` | Day of **year** | 060 on 2024-02-29 |
| `E` / `EEE` / `EEEE` | Textual day of week | Thu / Thursday |
| `e` / `c` | Numeric/text day of week depending on Locale | Depends on first day of week |
| `w` / `W` | Week of week-year / week of month | Depends on Locale |
| `Q` / `q` | Numeric or textual quarter | Q1 depending on width |

**Width does more than just pad zeros.** `M` can display `2`, `MM` displays `02`, `MMM` produces the short name, `MMMM` produces the full name, and `MMMMM` is usually the narrow name. Many numeric patterns use width to specify the number of digits when parsing; test single- and two-digit inputs according to the protocol.

### 4.1. `uuuu` differs from `yyyy` and `YYYY`

- `uuuu` represents the **proleptic year** of the ISO calendar; well suited to `LocalDate` and `ResolverStyle.STRICT`.
- `yyyy` represents the **year-of-era**. In CE years it usually formats identically to `uuuu`, but strict parsing of a `yyyy` year without an era field may lack enough information to construct a `LocalDate`.
- `YYYY` is the **week-based-year**, tied to week/Locale rules. Do not use it to format the year of an ordinary calendar date.

```java
DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("29/02/2024", strict);
// 2024-02-29.
```

Example with `Locale.US` for a date near year-end:

```java
LocalDate boundary = LocalDate.of(2021, 12, 26);

String normal = boundary.format(
        DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.US));
// 2021-12-26.

String week = boundary.format(
        DateTimeFormatter.ofPattern("YYYY-'W'ww-e", Locale.US));
// 2022-W01-1.
```

Here, 2021-12-26 falls in week 1 of week-based-year **2022** under `Locale.US` rules. If `YYYY-MM-dd` were used for a transaction date, the year would be wrong. If you want ISO week rules (Monday as start of week, minimum 4 days in the first week), use `WeekFields.ISO` or a formatter/locale designed and tested for that requirement.

### 4.2. `dd` differs from `DD`; `MM` differs from `mm`

`dd` is day-of-month; `DDD` is day-of-year. `MM` is month, while `mm` is minute. You cannot change the casing of `dd/MM/uuuu` to `DD/mm/uuuu` and keep the same meaning.

### 4.3. Two-digit years

`yy` and `uu` typically use a *reduced-year* mechanism with a default range tied to 2000–2099. Data like `24` is not reliable enough for historical milestones or schedules spanning centuries. For data exchange, prefer four-digit years `uuuu` and test across year boundaries.

## 5. Hour, minute, second, and precision components

| Symbol | Meaning | Example |
| --- | --- | --- |
| `H` / `HH` | 24-hour clock, 0–23 | 9 / 09 |
| `h` / `hh` | 12-hour clock, 1–12 | 3 / 03 |
| `K` | Hour-of-AMPM, 0–11 | 0 |
| `k` | Clock-hour-of-day, 1–24 | 24 can represent midnight |
| `a` | AM/PM (localized text) | PM |
| `m` / `mm` | Minute of hour, 0–59 | 5 / 05 |
| `s` / `ss` | Second of minute, 0–59 | 7 / 07 |
| `S` / `SSS` | Fraction of second | 1–9 digits |
| `n` | Nano-of-second | 123456789 |
| `N` | Nano-of-day | Nanoseconds since start of day |
| `A` | Milli-of-day | Milliseconds since start of day |

```java
LocalTime time = LocalTime.of(15, 7);

String h24 = time.format(
        DateTimeFormatter.ofPattern("HH:mm", Locale.ENGLISH));
// "15:07".

String h12 = time.format(
        DateTimeFormatter.ofPattern("hh:mm a", Locale.ENGLISH));
// "03:07 PM".
```

Do not use `hh:mm` without `a` if you need an unambiguous time of day: 03:07 AM and PM become indistinguishable. `H` and `h`, `k` and `K` have different ranges and cannot be substituted arbitrarily.

### 5.1. `SSS` is three fractional-second digits, not "arbitrary millis"

```java
LocalTime t = LocalTime.of(9, 5, 7, 123_456_789);
String result = t.format(
        DateTimeFormatter.ofPattern("HH:mm:ss.SSS", Locale.ROOT));
// "09:05:07.123".
```

`SSS` only prints the first three digits of the fractional second, **without rounding to 124**. When parsing `.123` back, the nanosecond part becomes `123000000`; lower digits are lost. Choose pattern precision according to log/storage requirements.

## 6. Offset, `ZoneId`, and time-zone patterns

| Symbol | Meaning | Notes |
| --- | --- | --- |
| `X` / `XX` / `XXX` | ISO UTC offset | `XXX` typically produces `+07:00`, zero offset is `Z` |
| `x` / `xx` / `xxx` | ISO offset variant | Zero offset does not print `Z`, uses `+00...` form |
| `Z` | UTC offset in RFC/ISO variants | Output style depends on number of `Z` letters |
| `O` | Localized offset with GMT prefix | E.g., GMT+... |
| `VV` | **Zone ID** | `Asia/Ho_Chi_Minh` |
| `z` / `zzzz` | Localized time-zone name | Can change with DST/Locale |
| `v` | Generic zone name | Depends on Locale/zone rules |

```java
OffsetDateTime odt = OffsetDateTime.parse(
        "2024-02-29T09:05:07+07:00");

ZonedDateTime zdt = ZonedDateTime.parse(
        "2024-02-29T09:05:07+07:00[Asia/Ho_Chi_Minh]");
```

`XXX` only prints the **numeric UTC offset**; `VV` prints the **zone identifier**. Having the same `+07:00` offset does not prove the region is Vietnam, since multiple regions can share an offset at a given time.

### 6.1. Formatting `XXX VV` from `LocalDateTime` lacks sufficient data

```java
LocalDateTime local = LocalDateTime.of(2024, 2, 29, 9, 5);
DateTimeFormatter withZone = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm XXX VV");

// local.format(withZone) will fail due to missing offset/ZoneId.
```

`LocalDateTime` has no zone, so it cannot supply `XXX` and `VV`. If the source has an offset, use `OffsetDateTime`; if it has a region `ZoneId`, use `ZonedDateTime`. When you already have an `Instant`, you can use `formatter.withZone(ZoneId.of(...))` to display it in the desired region.

### 6.2. Standard ISO is usually better than hand-rolled patterns

`DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_LOCAL_TIME`, `ISO_LOCAL_DATE_TIME`, `ISO_OFFSET_DATE_TIME`, `ISO_ZONED_DATE_TIME`, `ISO_INSTANT`, and `RFC_1123_DATE_TIME` are built in. For APIs or storage, prefer a clearly specified standard format. `ofLocalizedDate(...)` suits localized UIs, not byte-stable text protocols between systems.

## 7. Literals, escaping, and optional sections

Latin letters in a pattern are either field symbols or invalid pattern letters. To print fixed text, enclose it in single quotes:

```java
DateTimeFormatter isoLike =
        DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ss");

DateTimeFormatter labelled =
        DateTimeFormatter.ofPattern("'Date:' dd/MM/uuuu", Locale.ROOT);
```

`'T'` is a literal `T` character; `'Date:'` prints `Date:` verbatim. To print an apostrophe inside a literal, use two consecutive single quotes `''`. Separators like `-`, `/`, and `:` are normally literals, though you should not assume every punctuation mark can always be used freely; `[ ]` have special meaning.

**`[ ... ]` defines an optional section:**

```java
DateTimeFormatter optional =
        DateTimeFormatter.ofPattern("uuuu-MM-dd['T'HH:mm]");

LocalDate day = LocalDate.parse("2024-02-29", optional);
LocalDateTime dateTime =
        LocalDateTime.parse("2024-02-29T09:05", optional);
```

The `'T'HH:mm` section can be parsed or skipped. However, `LocalDateTime.parse("2024-02-29", optional)` still lacks hour/minute fields to construct a `LocalDateTime`; optional **does not supply default values**. If you need to accept both types, use `parseBest(text, LocalDateTime::from, LocalDate::from)` and handle the actual resulting type.

## 8. `SMART` and `STRICT` are different

Parsing happens in two stages: (1) parsing text into field values, then (2) **resolving** those fields into a valid date/time. `DateTimeFormatter.ofPattern` defaults to the **SMART** resolver style.

```java
DateTimeFormatter smart = DateTimeFormatter.ofPattern(
        "dd/MM/uuuu", Locale.ROOT);

LocalDate adjusted = LocalDate.parse("31/04/2024", smart);
// SMART returns 2024-04-30.
```

If business logic needs to **reject invalid dates** instead of clamping them to month-end:

```java
DateTimeFormatter strict = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate valid = LocalDate.parse("29/02/2024", strict);

try {
    LocalDate.parse("31/04/2024", strict);
    throw new AssertionError("Invalid date must be rejected");
} catch (DateTimeParseException expected) {
    // Correct: April 31 does not exist.
}
```

`ResolverStyle.LENIENT` has looser field-resolution rules; avoid using it for formal data validation unless the protocol explicitly permits normalizing overflowing dates. `ResolverStyle` is not a case-sensitivity policy: if you need case-insensitive text parsing, use `DateTimeFormatterBuilder.parseCaseInsensitive` as designed.

**`yyyy` trap:** `DateTimeFormatter.ofPattern("dd/MM/yyyy", Locale.ROOT).withResolverStyle(STRICT)` can fail when parsing `LocalDate` because `yyyy` produces `YEAR_OF_ERA` without an `ERA`. `uuuu` is the convenient choice for strict ISO dates.

## 9. Practice: runnable Java 8 code

Create **`PatternFormatterDemo.java`**. The program verifies format/parse round-trips, literals, locales, 12-hour time, nanos, zones, optionals, `SMART`/`STRICT`, year-of-era, and week-based-year using fixed data for reproducible stdout.

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class PatternFormatterDemo {
    public static void main(String[] args) {
        LocalDate leap = LocalDate.of(2024, 2, 29);
        DateTimeFormatter strictDate =
                DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                        .withResolverStyle(ResolverStyle.STRICT);
        String dateText = leap.format(strictDate);
        LocalDate roundTrip = LocalDate.parse(dateText, strictDate);

        String english = leap.format(
                DateTimeFormatter.ofPattern("EEE, d MMM uuuu", Locale.ENGLISH));
        String twelveHour = LocalTime.of(15, 7).format(
                DateTimeFormatter.ofPattern("hh:mm a", Locale.ENGLISH));
        String literal = leap.format(
                DateTimeFormatter.ofPattern("'Date:' dd/MM/uuuu", Locale.ROOT));

        ZonedDateTime zoned = ZonedDateTime.of(
                2024, 2, 29, 9, 5, 7, 123_456_789,
                ZoneId.of("Asia/Ho_Chi_Minh"));
        DateTimeFormatter zonedPattern = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm:ss.SSS XXX 'at' VV", Locale.ENGLISH);
        String zonedText = zoned.format(zonedPattern);
        ZonedDateTime zonedParsed =
                ZonedDateTime.parse(zonedText, zonedPattern);

        DateTimeFormatter offsetPattern =
                DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ssXXX",
                        Locale.ROOT);
        OffsetDateTime parsedOffset = OffsetDateTime.parse(
                "2024-02-29T09:05:07+07:00", offsetPattern);

        DateTimeFormatter optional = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd['T'HH:mm]", Locale.ROOT);
        LocalDate dateOnly = LocalDate.parse("2024-02-29", optional);
        LocalDateTime withTime =
                LocalDateTime.parse("2024-02-29T09:05", optional);

        DateTimeFormatter smartDate =
                DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT);
        LocalDate smartAdjusted =
                LocalDate.parse("31/04/2024", smartDate);

        boolean strictRejected = false;
        try {
            LocalDate.parse("31/04/2024", strictDate);
        } catch (DateTimeParseException expected) {
            strictRejected = true;
        }

        boolean yearOfEraRejected = false;
        try {
            LocalDate.parse("29/02/2024",
                    DateTimeFormatter.ofPattern("dd/MM/yyyy", Locale.ROOT)
                            .withResolverStyle(ResolverStyle.STRICT));
        } catch (DateTimeParseException expected) {
            yearOfEraRejected = true;
        }

        boolean noOffsetRejected = false;
        try {
            LocalDateTime.of(2024, 2, 29, 9, 5)
                    .format(zonedPattern);
        } catch (DateTimeException expected) {
            noOffsetRejected = true;
        }

        LocalDate yearBoundary = LocalDate.of(2021, 12, 26);
        String usWeek = yearBoundary.format(
                DateTimeFormatter.ofPattern("YYYY-'W'ww-e", Locale.US));

        String fraction = LocalTime.of(9, 5, 7, 123_456_789).format(
                DateTimeFormatter.ofPattern("HH:mm:ss.SSS", Locale.ROOT));

        System.out.println("Strict round-trip: " + dateText
                + " -> " + roundTrip);
        System.out.println("English weekday/month: " + english);
        System.out.println("12-hour time: " + twelveHour);
        System.out.println("Quoted literal: " + literal);
        System.out.println("Region/offset pattern: " + zonedText);
        System.out.println("Parsed ZonedDateTime: " + zonedParsed);
        System.out.println("Parsed OffsetDateTime: " + parsedOffset);
        System.out.println("Optional date: " + dateOnly);
        System.out.println("Optional date-time: " + withTime);
        System.out.println("SMART 31/04: " + smartAdjusted);
        System.out.println("STRICT invalid rejected: " + strictRejected);
        System.out.println("STRICT yyyy without era rejected: "
                + yearOfEraRejected);
        System.out.println("Missing zone/offset rejected: " + noOffsetRejected);
        System.out.println("US week-year boundary: " + usWeek);
        System.out.println("Fraction SSS: " + fraction);

        if (!roundTrip.equals(leap)
                || !english.equals("Thu, 29 Feb 2024")
                || !twelveHour.equals("03:07 PM")
                || !literal.equals("Date: 29/02/2024")
                || !zonedText.equals(
                    "2024-02-29 09:05:07.123 +07:00 at Asia/Ho_Chi_Minh")
                || !zonedParsed.equals(zoned.withNano(123_000_000))
                || !parsedOffset.toString().equals(
                    "2024-02-29T09:05:07+07:00")
                || !dateOnly.equals(leap)
                || !withTime.equals(LocalDateTime.of(2024,2,29,9,5))
                || !smartAdjusted.equals(LocalDate.of(2024,4,30))
                || !strictRejected || !yearOfEraRejected
                || !noOffsetRejected
                || !usWeek.equals("2022-W01-1")
                || !fraction.equals("09:05:07.123")) {
            throw new AssertionError("Pattern example failed");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile/run on JDK 17+ and verify Java 8 language/API compatibility:

```bash
javac --release 8 PatternFormatterDemo.java
java PatternFormatterDemo
```

**Verified stdout on OpenJDK 24:**

```text
Strict round-trip: 29/02/2024 -> 2024-02-29
English weekday/month: Thu, 29 Feb 2024
12-hour time: 03:07 PM
Quoted literal: Date: 29/02/2024
Region/offset pattern: 2024-02-29 09:05:07.123 +07:00 at Asia/Ho_Chi_Minh
Parsed ZonedDateTime: 2024-02-29T09:05:07.123+07:00[Asia/Ho_Chi_Minh]
Parsed OffsetDateTime: 2024-02-29T09:05:07+07:00
Optional date: 2024-02-29
Optional date-time: 2024-02-29T09:05
SMART 31/04: 2024-04-30
STRICT invalid rejected: true
STRICT yyyy without era rejected: true
Missing zone/offset rejected: true
US week-year boundary: 2022-W01-1
Fraction SSS: 09:05:07.123
Checks passed.
```

**Interpretation:** `Strict round-trip` proves valid date data formats and parses back accurately. `Region/offset pattern` has `XXX` printing `+07:00` and `VV` printing the zone ID. `SSS` keeps only the first three nanosecond digits, so parsing it back gives `123000000` nanos, lower precision than the original value. `SMART` accepts Apr 31 and adjusts it to Apr 30, whereas `STRICT` rejects it. `YYYY` produces week-year `2022` while the calendar date is still in `2021`. `LocalDateTime` has no offset/zone, so it cannot format a pattern requiring both.

## 10. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `YYYY-MM-dd` for calendar dates | Year can be wrong in the final week of the year | `uuuu-MM-dd` |
| `yyyy` + STRICT without era | Cannot resolve `YEAR_OF_ERA` | `uuuu` or handle `G` |
| `mm` instead of `MM` | Turns month into minute | `MM` month, `mm` minute |
| `DD` instead of `dd` | Day-of-year instead of day-of-month | `dd` for day-of-month |
| `hh:mm` without `a` | Loses AM/PM distinction | `HH:mm` or `hh:mm a` |
| `SSS` while expecting 9-digit nanos | Loses sub-millisecond precision | Appropriate width or ISO format |
| Text with English month under another Locale | Fails to parse | `Locale.ENGLISH` |
| Treating `XXX` as region ID | Prints offset only | `VV` prints `ZoneId` |
| `XXX VV` from `LocalDateTime` | Missing offset/zone | Appropriate `ZonedDateTime` |
| Assuming SMART is strict input validation | Apr 31 may become Apr 30 | `ResolverStyle.STRICT` |
| Assuming optional `[HH:mm]` invents a default time | Missing fields remain missing | Use appropriate parsed type |
| Sharing mutable `SimpleDateFormat` across threads | Not thread-safe | `DateTimeFormatter` |
| Using localized UI format as a stable protocol | Text changes by Locale/runtime | ISO formatter and explicit contract |

## 11. Exercises with answers

**1.** Parse `"31/12/2024"` and reject April 31? — `DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT).withResolverStyle(STRICT)`.

**2.** Print Feb 29, 2024 as `"Thu, 29 Feb 2024"`? — `ofPattern("EEE, d MMM uuuu", Locale.ENGLISH)`.

**3.** Print 15:07 as `03:07 PM`? — `ofPattern("hh:mm a", Locale.ENGLISH)`.

**4.** Why does `YYYY` differ from `uuuu`? — `YYYY` is week-based-year according to week numbering/Locale rules.

**5.** What prints the `+07:00` offset? — `XXX`, provided the temporal has an offset.

**6.** What prints `Asia/Ho_Chi_Minh`? — `VV` on a temporal with a `ZoneId`.

**7.** Can you parse a date-only string into `LocalDateTime` with an optional time without defaulting the time? — No, the hour/minute fields remain missing.

**8.** What does `SSS` display for nanos `123456789`? — `123`, without rounding.

**9.** What might a STRICT formatter built with `dd/MM/yyyy` be missing? — `ERA`, because `y` is year-of-era; use `uuuu` when parsing ISO years.

## 12. Official documentation still applicable

- [Oracle Java SE 25 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): pattern letters, ISO formatters, locale, and resolver style.
- [Oracle Java SE 25 — DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): literals, optional sections, `parseCaseInsensitive`, and strict parsing.
- [Oracle Java SE 25 — ResolverStyle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html): STRICT, SMART, and LENIENT.
- [Oracle Java SE 25 — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html), [ZonedDateTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html): corresponding source data types.
- [Oracle Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): baseline API reference from Java 8.

**Remember:** A pattern is **a language for defining date-time fields**, not merely a text template. `uuuu` represents the ISO year, `MM` is month, `mm` is minute, `HH` is 24-hour clock, `XXX` is offset, and `VV` is `ZoneId`. Always check the temporal type, Locale, parsing rules, and precision before putting a pattern into a production API.
