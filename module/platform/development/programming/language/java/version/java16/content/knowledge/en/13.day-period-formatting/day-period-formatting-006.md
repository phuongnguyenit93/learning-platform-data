# DateTimeFormatterBuilder.appendDayPeriodText and TextStyle

> **Chapter:** Day period formatting  
> **Scope:** Using `DateTimeFormatterBuilder.appendDayPeriodText(TextStyle)` to add a locale-based day-period label to a formatter. This lesson focuses on the builder's role, choosing `TextStyle`, combining with hour/minute fields, parsing, and resolution. This API was added in Java 16 and continues to be available in modern JDKs.

## Learning objectives

After this lesson, you can:

1. Explain the function and introduction version of `appendDayPeriodText`.
2. Choose `TextStyle.SHORT`, `FULL`, or `NARROW` for a day period.
3. Build formatters by combining the builder with hour, minute, and literal fields.
4. Distinguish `appendDayPeriodText` from `appendText` for AM/PM or other text fields.
5. Understand how day periods are mapped during formatting and combined with hours during parsing.
6. Use the builder safely, reuse completed formatters, and test by locale.

## 1. The role of appendDayPeriodText

`DateTimeFormatterBuilder` is an API for constructing formatters piece by piece. Instead of describing the entire format in a single pattern string, you can sequentially append numeric fields, text, literals, time zones, or optional sections.

Java 16 added the method:

```java
DateTimeFormatterBuilder appendDayPeriodText(TextStyle style)
```

This method appends a directive to format or parse a day-period name. Day periods are defined in LDML (Locale Data Markup Language) and mapped according to the formatter's locale.

Some common day periods are:

- `morning1`: a morning period.
- `afternoon1`: an afternoon period.
- `evening1`: an evening period.
- `night1`: a night period.

These are category names in locale data, not display strings that an application should print directly. The formatter looks up the corresponding text for the locale.

### Why is a separate method needed?

AM/PM is a temporal field that can be represented by `ChronoField.AMPM_OF_DAY`, so a formatter can append that field's text using `appendText`.

Flexible day periods are more complex: the period type is derived from local hour, may also require minutes, and depends on locale rules. `appendDayPeriodText` encapsulates that mapping and parsing logic.

| Need | Suitable API |
| --- | --- |
| Add an AM/PM label | `appendText(ChronoField.AMPM_OF_DAY, TextStyle.SHORT)` |
| Add a flexible day-period name | `appendDayPeriodText(TextStyle)` |
| Add day-of-week/month name from a `TemporalField` | `appendText(field, TextStyle)` |
| Add a fixed application-defined string | `appendLiteral(String)` |

Do not use `appendText(AMPM_OF_DAY, ...)` as a substitute for day periods. The two APIs represent two different concepts.

## 2. TextStyle controls presentation

`appendDayPeriodText` accepts a `TextStyle`. The three common styles for day periods are:

| TextStyle | Meaning | When to use |
| --- | --- | --- |
| `TextStyle.SHORT` | Short text | Compact labels in lists or calendars |
| `TextStyle.FULL` | Full text | Detail screens or readable display sentences |
| `TextStyle.NARROW` | Narrow text | UI components with limited width |

The styles correspond to pattern letters:

| Pattern | Builder equivalent |
| --- | --- |
| `B`, `BB`, `BBB` | `appendDayPeriodText(TextStyle.SHORT)` |
| `BBBB` | `appendDayPeriodText(TextStyle.FULL)` |
| `BBBBB` | `appendDayPeriodText(TextStyle.NARROW)` |

`TextStyle` also has `*_STANDALONE` variants intended for standalone text in certain linguistic contexts. Pattern letter `B` for day periods is defined using `SHORT`, `FULL`, and `NARROW` styles; when building a formatter for day periods, use these three styles according to the presentation goal.

### Do not equate style with string length

`SHORT`, `FULL`, and `NARROW` are text style choices in locale data, not character-count limits. A locale may use the same string for multiple styles; a `NARROW` form is not necessarily shorter than `SHORT` in every language either.

Therefore, do not truncate text by character count and do not write tests requiring `FULL` to always be longer than `SHORT`. Verify output on the locales supported by your product.

## 3. Creating a basic formatter

Example creating a formatter with 12-hour clock hour, minute, and full day period:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.TextStyle;
import java.util.Locale;

DateTimeFormatter formatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);

LocalTime time = LocalTime.of(15, 30);
System.out.println(formatter.format(time));
```

`appendPattern("h:mm ")` appends the hour and minute. `appendDayPeriodText(TextStyle.FULL)` appends the day-period label. `toFormatter(Locale.US)` finishes the builder and creates a formatter bound to the US English locale.

The output may be phrased as `3:30 in the afternoon`, depending on the running JDK's locale data.

### Creating three formatters by style

```java
DateTimeFormatter shortPeriod = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.SHORT)
        .toFormatter(Locale.US);

DateTimeFormatter fullPeriod = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);

DateTimeFormatter narrowPeriod = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.NARROW)
        .toFormatter(Locale.US);
```

All three formatters use the same hour/minute structure and the same locale. Only the day-period style changes.

## 4. Combining components in the builder

The builder lets you place the day period alongside other components:

- `appendValue(...)` or `appendPattern(...)` to add hours/minutes.
- `appendLiteral(...)` to add spaces or fixed separators.
- `appendDayPeriodText(...)` to add the day-period label.
- `optionalStart()` and `optionalEnd()` to add optional sections.
- `toFormatter(locale)` to create the finished formatter.

Example without using a pattern for the time fields:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.TextStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

DateTimeFormatter formatter = new DateTimeFormatterBuilder()
        .appendValue(ChronoField.CLOCK_HOUR_OF_AMPM)
        .appendLiteral(':')
        .appendValue(ChronoField.MINUTE_OF_HOUR, 2)
        .appendLiteral(' ')
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);

System.out.println(formatter.format(LocalTime.of(15, 30)));
```

This example shows that the builder can assemble fields explicitly. For familiar patterns, `appendPattern("h:mm ")` is more concise and usually easier to maintain.

### Adding optional seconds

```java
DateTimeFormatter formatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm")
        .optionalStart()
        .appendPattern(":ss")
        .optionalEnd()
        .appendLiteral(' ')
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);
```

The `:ss` part can appear when seconds are present in the data. When parsing, the optional section can also be absent. Test round-trip behavior according to the precision your application requires.

## 5. Locale determines mapping and translation

`appendDayPeriodText` does not accept a locale directly. The locale is attached when finishing the builder with `toFormatter(Locale)`.

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale englishUS = Locale.US;

DateTimeFormatter viFormatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(vietnamese);

DateTimeFormatter enFormatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(englishUS);
```

The same `LocalTime` can produce different day periods and translations between the two formatters. Do not infer the locale from `ZoneId`; display language and time zone are independent choices.

### Role of CLDR data

CLDR defines day-period types, time boundaries, and text names by locale. During formatting, Java takes the hour of day, may also use minutes, maps the time to a day-period type, and then looks up the translation.

This means:

- Do not hard-code boundaries like 12:00 or 18:00 to mimic CLDR.
- Do not assume every locale has distinct labels for morning, afternoon, evening, and night.
- Output can change when locale data is updated alongside the JDK.
- Tests should verify the required contract rather than locking down translations beyond product commitments.

## 6. Builder is mutable, completed formatter is immutable

`DateTimeFormatterBuilder` is a mutable object designed for single-threaded use while constructing a formatter. Do not share the same builder across multiple threads for concurrent modification.

After calling `toFormatter(locale)`, the created `DateTimeFormatter` instance is immutable and thread-safe. You can store finished formatters in configuration or cache them by locale/style and reuse them across requests.

Example:

```java
private static final DateTimeFormatter US_DAY_PERIOD =
        new DateTimeFormatterBuilder()
                .appendPattern("h:mm ")
                .appendDayPeriodText(TextStyle.FULL)
                .toFormatter(Locale.US);
```

If the application supports multiple locales, create formatters corresponding to the selected locale. Do not call `Locale.setDefault()` to change the formatting language for a single request.

### toFormatter() and toFormatter(Locale)

| Method | Locale used |
| --- | --- |
| `toFormatter()` | Process default FORMAT locale |
| `toFormatter(locale)` | Explicitly passed locale |

For server or multilingual applications, prefer `toFormatter(locale)` so results do not depend on the host machine's configuration.

## 7. Parsing day periods with the builder

`appendDayPeriodText` supports both formatting and parsing. During parsing, the text is converted to a day-period type first; during resolution, this type is combined with hour/minute fields to produce a `LocalTime`.

Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.ResolverStyle;
import java.time.format.TextStyle;
import java.util.Locale;

DateTimeFormatter parser = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US)
        .withResolverStyle(ResolverStyle.STRICT);

LocalTime parsed =
        LocalTime.parse("3:30 in the afternoon", parser);

System.out.println(parsed);
```

If the pattern has a 12-hour clock hour, the parser combines `HOUR_OF_AMPM` with the day period to determine `HOUR_OF_DAY`, taking minutes into account. If the pattern has `HOUR_OF_DAY`, the parser checks whether that hour belongs to the parsed day period.

### Parsing only the day-period name

If the text contains only a day period and no hour, minute, second, or nanosecond fields, `SMART` and `LENIENT` modes resolve to the midpoint of the day-period interval.

For example, if a locale defines the `night1` interval from 21:00 to 06:00, the midpoint is 01:30. This is a representative value to complete parsing, not an exact time provided by the user.

### Conflicts between hour and day period

If the resolved time does not match the day period:

| ResolverStyle | Behavior |
| --- | --- |
| `STRICT` | Throws `DateTimeException` |
| `SMART` | Throws `DateTimeException` |
| `LENIENT` | Ignores the parsed day period and does not throw an error for this conflict |

`midnight` is a special type that allows both 00:00 at the start of the day and 24:00 at the end of the day if consistent with the resolved hour fields.

When validating input data, choose an explicit resolver style. Do not use `LENIENT` just to make the parser accept conflicting strings.

## 8. Testing formatting and parsing

Tests should use the same locale, formatter, and fixed input times:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.TextStyle;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodBuilderTest {
    @Test
    void formatsAndParsesWithTheSameLocale() {
        DateTimeFormatter formatter = new DateTimeFormatterBuilder()
                .appendPattern("h:mm ")
                .appendDayPeriodText(TextStyle.FULL)
                .toFormatter(Locale.US);

        LocalTime original = LocalTime.of(15, 30);
        String text = formatter.format(original);
        LocalTime parsed = LocalTime.parse(text, formatter);

        assertFalse(text.isBlank());
        assertEquals(original, parsed);
    }
}
```

This test confirms that the formatter can round-trip the time when the pattern provides sufficient hours and minutes. It does not require a fixed translation across all JDKs.

### Testing all three TextStyles

You can run the same test with `SHORT`, `FULL`, and `NARROW`. The goal is to confirm that all three formatters produce text and can parse it back under the test locale. Do not assert that:

- All three outputs are always different.
- `FULL` is always longer than `SHORT`.
- `NARROW` is always a single character.

### Testing product-supported locales

Iterate over locales committed to by the product, such as `Locale.US`, `Locale.UK`, `vi-VN`, and `fr-FR`. If specific translations are a product requirement, pin the JDK/vendor and locale provider in the test environment, then manage snapshots according to the locale-data update process.

## 9. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `appendDayPeriodText` not found when compiling | Compiler or API baseline is older than Java 16 | Use JDK 16 or later and verify the toolchain |
| Day-period string differs across machines | Formatter uses default locale or different CLDR data | Call `toFormatter(locale)` and test on the target JDK |
| Calling builder from multiple threads | Builder is mutable, unsafe for concurrent modification | Build the formatter separately, then share the finished formatter |
| Parsing period name only returns a strange hour | Resolver uses the day period's midpoint | Supply both hour and minute if a specific time is needed |
| Parsing throws `DateTimeException` | Hour does not belong to the parsed day period | Check locale, pattern, and resolver style |
| Parsing accepts conflicting data | Using `LENIENT` | Switch to `STRICT` or `SMART` if validation is required |
| Used `appendText(AMPM_OF_DAY)` but wanted afternoon/evening | AM/PM only splits the day into two halves | Use `appendDayPeriodText` |
| Pattern works at compile time but fails on older runtime | Day-period API/pattern is absent in runtimes prior to Java 16 | Check the runtime JDK running the app, not just the compiler JDK |

## 10. Adoption checklist

| Item | Question to confirm |
| --- | --- |
| API | Does the runtime support `appendDayPeriodText` from Java 16? |
| Style | Are `SHORT`, `FULL`, or `NARROW` chosen according to the UI? |
| Locale | Is the locale passed explicitly to `toFormatter(locale)`? |
| Hour components | Does the formatter include the required hours/minutes for formatting and parsing? |
| Builder | Is the builder confined to a single thread during construction? |
| Formatter | Is the formatter shared only after completion via `toFormatter()`? |
| Parsing | Is the resolver style chosen according to validation requirements? |
| Midpoint | Have you avoided using period-only parsing to recover original timestamps? |
| Testing | Are there round-trip tests and tests for product-supported locales? |
| Business logic | Is the day period used strictly for display rather than driving business rules? |

## 11. Hands-on exercises

### Exercise 1 — Build a formatter with the builder

Create a formatter with hours, minutes, and full day period using `appendPattern()` combined with `appendDayPeriodText(TextStyle.FULL)`. Format an afternoon `LocalTime`.

### Exercise 2 — Compare TextStyles

Create three formatters with `SHORT`, `FULL`, and `NARROW`. Use the same time and locale, record the results, and explain why string lengths should not be assumed.

### Exercise 3 — Compare appendText and appendDayPeriodText

Create one formatter using `appendText(ChronoField.AMPM_OF_DAY, TextStyle.SHORT)` and another using `appendDayPeriodText(TextStyle.FULL)`. Format the same afternoon hour and explain the difference in information.

### Exercise 4 — Parse and resolve

Parse a string with hour/minute/day period using `STRICT`. Try a conflicting string and observe the exception. Then try parsing only a day period in `SMART` and record the midpoint.

### Exercise 5 — Multiple locales

Create formatters using `toFormatter(locale)` for `Locale.US`, `Locale.UK`, and `vi-VN`. Format the same `LocalTime` and explain why the text can differ.

### Exercise 6 — Reuse formatters

Create a formatter once and use it across multiple format calls. Explain why `DateTimeFormatter` can be shared, whereas a mutable `DateTimeFormatterBuilder` should not be shared across threads.

## Official documentation

- [Java SE 16 — `DateTimeFormatterBuilder.appendDayPeriodText`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — API contract, locale mapping, parsing/resolution, and `Since: 16`.
- [Java SE 16 — `TextStyle`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/TextStyle.html) — `SHORT`, `FULL`, `NARROW` styles and standalone variants.
- [Java SE 16 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — immutable, thread-safe formatter and resolver styles.
- [Java SE 25 — `DateTimeFormatterBuilder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — confirms `appendDayPeriodText` remains supported in modern JDKs.
- [Unicode CLDR — Dates, Day Periods](https://www.unicode.org/reports/tr35/tr35-dates.html) — LDML definitions for day periods and locale data.

**Guiding principle:** Use `appendDayPeriodText(TextStyle)` when you need to add a flexible day period to a programmatically built formatter. Choose `SHORT`, `FULL`, or `NARROW` according to the UI, pass an explicit locale, understand parse/resolve rules, and share the formatter only after the builder has completed.
