# The B pattern in DateTimeFormatter introduced in Java 16

> **Chapter:** Day period formatting  
> **Scope:** Focuses on the `B` pattern syntax of `DateTimeFormatter`, short/full/narrow text forms, building formatters, parsing, and resolution rules. This is a standard API since Java 16 and remains supported in modern JDKs.

## Learning objectives

After this lesson, you can:

1. Recognize `B` as the pattern letter representing the day period in `DateTimeFormatter`.
2. Choose the right width among `B`, `BBBB`, or `BBBBB`.
3. Create formatters using `DateTimeFormatter.ofPattern()` or `DateTimeFormatterBuilder`.
4. Combine day periods with 12-hour or 24-hour clocks.
5. Understand how the parser combines hours and day periods, handles conflicts, and resolves midpoints.
6. Avoid confusing `DateTimeFormatter` patterns with `SimpleDateFormat` or data-exchange formats.

## 1. What is pattern B?

Java 16 added the **`B`** pattern letter to `DateTimeFormatter`. This symbol represents *period-of-day*: the name of a period within the day defined by locale data, such as “in the morning”, “in the afternoon”, or an equivalent expression in another language.

`B` is a text formatting symbol. It is not a numeric hour field, not AM/PM, and not a fixed hour rule in application code.

Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

System.out.println(formatter.format(LocalTime.of(9, 0)));
System.out.println(formatter.format(LocalTime.of(15, 30)));
```

With US English locale data, the output may look like:

```text
9:00 in the morning
3:30 in the afternoon
```

The specific text depends on the locale and the CLDR data bundled with the JDK. Do not treat example outputs as fixed strings across all vendors or JDK updates.

## 2. Distinguishing B from a, h, and H

These symbols often appear together but carry different meanings:

| Pattern | Meaning | Role |
| --- | --- | --- |
| `a` | AM/PM | Divides the day into two halves |
| `B` | Day period | Displays the part of the day by locale |
| `h` | Clock hour of 12-hour clock, 1–12 | Hour number within a half-day |
| `K` | Hour of AM/PM, 0–11 | Hour number starting from 0 |
| `H` | Hour of day, 0–23 | Hour number on a 24-hour clock |
| `k` | Clock hour of day, 1–24 | Represents 24:00 at the end of the day |
| `m` | Minute of hour | Minute component |

Comparison:

```java
LocalTime time = LocalTime.of(15, 30);

DateTimeFormatter amPm =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);
DateTimeFormatter dayPeriod =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

System.out.println(amPm.format(time));
System.out.println(dayPeriod.format(time));
```

`a` only indicates that the time is in PM. `B` can express a more specific period according to locale rules. `B` cannot be replaced with `a` if UI requirements need to distinguish afternoon, evening, or night.

## 3. Text width of B

The `DateTimeFormatterBuilder` documentation defines the standard forms:

| Pattern | Equivalent `TextStyle` | Meaning |
| --- | --- | --- |
| `B` | `TextStyle.SHORT` | Short form |
| `BBBB` | `TextStyle.FULL` | Full form |
| `BBBBB` | `TextStyle.NARROW` | Narrow form |

Example:

```java
LocalTime time = LocalTime.of(15, 30);

DateTimeFormatter shortFormatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);
DateTimeFormatter fullFormatter =
        DateTimeFormatter.ofPattern("h:mm BBBB", Locale.US);
DateTimeFormatter narrowFormatter =
        DateTimeFormatter.ofPattern("h:mm BBBBB", Locale.US);

System.out.println(shortFormatter.format(time));
System.out.println(fullFormatter.format(time));
System.out.println(narrowFormatter.format(time));
```

These forms serve UI layout needs:

- Short form suits tight display areas.
- Full form is usually easier to read in prose or calendars.
- Narrow form can fit small labels, though not every locale provides a clearly distinct abbreviated form.

Do not assume `B`, `BBBB`, and `BBBBB` always produce three different strings. A locale may use the same text for multiple presentation styles.

## 4. Creating a formatter with ofPattern

`DateTimeFormatter.ofPattern(pattern, locale)` is concise when the pattern is already known:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class DayPeriodPatternDemo {
    public static void main(String[] args) {
        Locale locale = Locale.US;
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", locale);

        LocalTime[] times = {
                LocalTime.of(7, 45),
                LocalTime.of(12, 15),
                LocalTime.of(16, 30),
                LocalTime.of(22, 10)
        };

        for (LocalTime time : times) {
            System.out.println(formatter.format(time));
        }
    }
}
```

You should pass `Locale` explicitly rather than relying on the process's default locale. If you use `ofPattern(String)` without a locale parameter, the formatter uses the default FORMAT locale at the time the formatter is created.

For multilingual UIs, you can create a formatter for the user's locale:

```java
Locale locale = Locale.forLanguageTag("vi-VN");
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", locale);
```

This snippet demonstrates how to select a locale, without committing to a specific Vietnamese string. Output must be verified on the JDK/vendor where the product is deployed.

### Combining literals in a pattern

Letters in a pattern have formatting meaning. If you want to output a fixed word, enclose it in single quotes:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("'At' h:mm B", Locale.US);
```

To output the literal character `B` itself, use `'B'`. If `B` is left unquoted, the formatter interprets it as the day-period pattern.

`DateTimeFormatter` patterns are partially similar to `SimpleDateFormat`, but not identical. Do not copy legacy patterns between the two APIs without checking the meaning of each symbol.

## 5. Building a formatter with DateTimeFormatterBuilder

When a pattern has multiple parts or you need to select `TextStyle` programmatically, use `DateTimeFormatterBuilder.appendDayPeriodText(TextStyle)`.

Example:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.TextStyle;
import java.util.Locale;

DateTimeFormatter formatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);
```

The `appendDayPeriodText` method has been available since Java 16. Commonly used styles are `TextStyle.SHORT`, `TextStyle.FULL`, and `TextStyle.NARROW`, corresponding to `B`, `BBBB`, and `BBBBB`.

The builder is a mutable object designed to be used on a single thread while constructing the formatter. After calling `toFormatter(locale)`, the resulting `DateTimeFormatter` is immutable and thread-safe, so the created formatter can be shared across threads.

### Which approach should you use?

| Need | Suitable approach |
| --- | --- |
| Simple, fixed pattern | `DateTimeFormatter.ofPattern()` |
| Selecting style via enum | `DateTimeFormatterBuilder.appendDayPeriodText()` |
| Combining required and optional parts | `DateTimeFormatterBuilder` |
| Reusing a formatter across threads | Build a complete `DateTimeFormatter` and share it |

## 6. How is B mapped from the time?

During formatting, the day period is derived from `HOUR_OF_DAY` and may also use `MINUTE_OF_HOUR` if that field is available. The time is then mapped to an LDML day-period type, such as `morning1`, and converted into text using the formatter's locale.

This has two consequences:

1. The same hour can produce different text in different locales.
2. Minutes can affect classification if locale data places a boundary mid-hour.

With `LocalTime`, both hour and minute are available. With `Instant`, a time zone is needed to convert the instant to local time before formatting. A formatter can be bound to a zone using `withZone(ZoneId)`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US)
                .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String text = formatter.format(Instant.parse("2026-11-27T08:30:00Z"));
```

Day periods are a local-time presentation. Do not take an `Instant` directly and infer morning/afternoon from UTC time.

## 7. Parsing text containing B

`B` supports both formatting and parsing. When parsing, the text is converted to a day-period type first; during resolution, the day period is combined with other time fields to create a `LocalTime`.

Example with a 12-hour clock:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

LocalTime parsed = LocalTime.parse("3:30 in the afternoon", formatter);
System.out.println(parsed);
```

With `HOUR_OF_AMPM` present from pattern `h`, the parser combines that hour with the day period to determine `HOUR_OF_DAY`, taking minutes into account if present.

Example with a 24-hour clock:

```java
DateTimeFormatter formatter24 =
        DateTimeFormatter.ofPattern("HH:mm B", Locale.US);

LocalTime parsed = LocalTime.parse("15:30 in the afternoon", formatter24);
```

When `HOUR_OF_DAY` is available, the parser checks whether that hour matches the parsed day period.

### Without hours and minutes

If the string contains only the day period—without `HOUR_OF_DAY`, `MINUTE_OF_HOUR`, `SECOND_OF_MINUTE`, and `NANO_OF_SECOND`—the resolution rules in `SMART` and `LENIENT` modes set the time to **the midpoint of the day period**.

For example, according to the API documentation: if a locale defines `night1` from 21:00 to 06:00, the midpoint is 01:30. That result is only a representative value chosen for resolution, not the exact time the user meant.

Therefore, do not use a string containing only “in the afternoon” or “at night” to recover the original time of an event.

## 8. ResolverStyle and conflict handling

`DateTimeFormatter` uses `ResolverStyle.SMART` by default. When parsing a day period, the resolver checks consistency between the hour and the parsed period.

| ResolverStyle | When the hour does not match the day period |
| --- | --- |
| `STRICT` | Throws `DateTimeException` |
| `SMART` | Throws `DateTimeException` |
| `LENIENT` | Does not throw an error; the parsed day period is ignored |

Example using a 24-hour clock to demonstrate a clear conflict:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter strictFormatter =
        DateTimeFormatter.ofPattern("HH:mm B", Locale.US)
                .withResolverStyle(ResolverStyle.STRICT);

// 03:30 does not belong to "in the afternoon" in this locale.
LocalTime.parse("03:30 in the afternoon", strictFormatter);
```

The final call fails when the hour and day period conflict according to locale data. In applications that need input validation, `STRICT` is usually the clearest choice because it requires the data to be consistent.

Do not choose `LENIENT` just to avoid exceptions. In this mode, when a conflict occurs, the day period may be ignored and the result resolved solely from the hour field. That can hide invalid input data.

### The midnight case

The `midnight` day-period type allows both `00:00` at the start of the day and `24:00` at the end of the day if consistent with the resolved time fields. This is an intentional exception in the resolution rules; do not apply this handling to all day-period labels.

## 9. Case-insensitive parsing when needed

By default, the `DateTimeFormatterBuilder` parser is case-sensitive. If the input is entered by users and the product allows multiple casing styles, you can configure `parseCaseInsensitive()`:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.Locale;

DateTimeFormatter parser = new DateTimeFormatterBuilder()
        .parseCaseInsensitive()
        .appendPattern("h:mm B")
        .toFormatter(Locale.US);
```

This option affects how the parser matches text after the point where it is called in the builder. Enable it only when product requirements permit; do not automatically normalize all text if input needs to preserve locale spelling rules.

## 10. Common errors with pattern B

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `IllegalArgumentException: Unknown pattern letter: B` | Running on a JDK prior to Java 16 or using a pattern API that does not support `B` | Run on JDK 16 or later; verify the actual runtime |
| Expected day-period label is missing | Locale or locale data does not provide the expected text form | Check the target locale/JDK and CLDR data |
| Parsing fails even though the string looks valid | Hour and day period are inconsistent, text does not match locale, or parser is case-sensitive | Check resolver style, locale, and input content |
| Parsing only `B` yields an unexpected hour | Resolver picks the period midpoint in `SMART`/`LENIENT` | Provide both hour/minute if an exact time is needed |
| `UnsupportedTemporalTypeException` when formatting | Object does not provide the required hour field, e.g. only `LocalDate` | Use a type with time such as `LocalTime`/`LocalDateTime` or supply hour data |
| Displayed string changes after upgrading JDK | Locale/CLDR data or JDK vendor changed | Retest locales and manage snapshots per environment |
| Wrong time zone in output | Formatting an `Instant` without applying an appropriate display `ZoneId` | Use `ZonedDateTime` or `formatter.withZone(zone)` |

### Note on using `--release`

`--release 16` checks for the existence of Java APIs when source code references those APIs directly. However, pattern `B` typically resides inside a string:

```java
DateTimeFormatter.ofPattern("h:mm B", locale);
```

The compiler does not inspect pattern string contents to verify whether `B` is supported by the runtime. Therefore, code may compile yet still fail at runtime on a JDK earlier than Java 16. Verify both the compile JDK and the actual runtime.

## 11. Pattern B is not a data-exchange format

Day periods are human-facing display text. They depend on locale, can change with CLDR data, and do not represent a unique point in time if only the period name is present.

Do not use strings containing `B` as:

- Timestamp values stored in a database.
- A canonical format for REST APIs or message queues.
- Keys for comparing times across systems.
- The basis for deciding work shifts, opening hours, or business rules.

Store appropriate temporal types instead:

- `Instant` for an absolute point in time.
- `ZonedDateTime` when both the instant and the time zone must be preserved.
- `LocalDateTime` when the data is a local date-time without a time zone.
- `LocalTime` when only the time of day is needed.

When displaying, convert the data to the user's time zone and format it with the appropriate locale. `B` is only one presentation of an already determined point in time.

## 12. Testing formatters with B

Tests should focus on the contract to maintain: formatting produces output, parsing with the same formatter returns the time when the pattern has sufficient information, and conflicts are detected according to the resolver style.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.DateTimeException;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodPatternTest {
    @Test
    void formatsAndParsesUsingTheSameLocale() {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", Locale.US);
        LocalTime original = LocalTime.of(15, 30);

        String text = formatter.format(original);
        LocalTime parsed = LocalTime.parse(text, formatter);

        assertFalse(text.isBlank());
        assertEquals(original, parsed);
    }

    @Test
    void rejectsAnHourThatConflictsWithTheDayPeriod() {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("HH:mm B", Locale.US)
                        .withResolverStyle(ResolverStyle.STRICT);

        assertThrows(
                DateTimeException.class,
                () -> LocalTime.parse("03:30 in the afternoon", formatter));
    }
}
```

Do not lock down translations if the product does not commit to specific strings. If UI snapshot testing is needed, pin the JDK vendor/version, locale provider, and locale; when upgrading the JDK, review snapshots alongside locale data.

### Testing multiple locales

You can iterate over the locales your product supports:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

List<Locale> locales = List.of(
        Locale.US,
        Locale.UK,
        Locale.forLanguageTag("vi-VN"),
        Locale.forLanguageTag("fr-FR")
);

for (Locale locale : locales) {
    DateTimeFormatter formatter =
            DateTimeFormatter.ofPattern("h:mm B", locale);
    String text = formatter.format(LocalTime.of(15, 30));
    if (text.isBlank()) {
        throw new AssertionError("Empty day-period text for " + locale);
    }
}
```

The goal of this test is to verify that all product-supported locales produce output. If exact translations are a strict requirement, add per-locale string checks tied to a managed data version.

## 13. Checklist for applying pattern B

| Item | Question to confirm |
| --- | --- |
| Version | Is the actual runtime Java 16 or later? |
| Pattern | Are `B`, `BBBB`, or `BBBBB` used according to the presentation goal? |
| Locale | Does the formatter receive an explicit locale? |
| Time data | Does the object provide the required hour field? |
| Time zone | If the data is an `Instant`, has a display `ZoneId` been applied? |
| Parsing | Does the string include hours/minutes if a specific time must be recovered? |
| Resolution | Is `STRICT` needed to detect conflicts? |
| Testing | Are there round-trip and conflict tests? |
| Compatibility | Has the runtime been checked, not just compiled with `--release 16`? |
| Storage | Does system data keep temporal types rather than day-period strings? |

## 14. Hands-on exercises

### Exercise 1 — Choose text width

Create formatters with `B`, `BBBB`, and `BBBBB` for the same hour and locale. Compare the outputs, note cases where forms overlap, and choose the style suited for the UI.

### Exercise 2 — Combine 12-hour and 24-hour clocks

Create two formatters `h:mm B` and `HH:mm B`. Format the same `LocalTime`, then parse each string back. Explain the roles of `HOUR_OF_AMPM` and `HOUR_OF_DAY`.

### Exercise 3 — Test conflicts

Use `HH:mm B` to parse a string where the hour does not belong to the day period. Try `STRICT`, `SMART`, and `LENIENT`, record the behavior, and explain why `LENIENT` can ignore the day period.

### Exercise 4 — Parse with day period only

Use a formatter containing only `B` to parse text generated by a formatter from a specific hour. Observe the resulting time and explain the midpoint rule.

### Exercise 5 — Verify the runtime

Compile code with a modern JDK and `--release 16`. Run it on a Java 16+ runtime, then explain why the compiler does not detect `B` inside a pattern string when the runtime is too old.

## Official documentation

- [Java SE 16 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — pattern letter table, where `B` is period-of-day.
- [Java SE 16 — `DateTimeFormatterBuilder.appendDayPeriodText`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — mapping hours to day periods, parsing, and resolution rules; method introduced in Java 16.
- [Java SE 25 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html) — confirms pattern `B` continues to be supported.
- [Java SE 25 — `DateTimeFormatterBuilder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — builder and `appendDayPeriodText`.
- [Unicode CLDR — Dates, Day Periods](https://www.unicode.org/reports/tr35/tr35-dates.html) — day period definitions and locale data.

**Guiding principle:** Use pattern `B` to present day periods by locale; choose `B`/`BBBB`/`BBBBB` based on UI space, pass locale and time zone explicitly, understand resolution rules when parsing, and keep time data in standard temporal types rather than day-period strings.
