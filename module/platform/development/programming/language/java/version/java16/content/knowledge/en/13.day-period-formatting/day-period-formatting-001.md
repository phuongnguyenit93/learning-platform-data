# Day periods and the need to express parts of the day by locale

> **Chapter:** Day period formatting  
> **Scope:** Learn how Java 16 added the `B` pattern symbol in `DateTimeFormatter` to express times of day using day periods such as morning, afternoon, evening, or night. The content focuses on locale data, formatting and parsing strings, and the limitations to understand when using it in modern applications.

## Learning objectives

After this lesson, you can:

1. Explain what a day period is and why AM/PM is not enough for every language.
2. Distinguish the `a` symbol (AM/PM) from `B` (flexible day period).
3. Use `DateTimeFormatter` to format times by locale.
4. Understand why morning, afternoon, evening, and night boundaries depend on the locale.
5. Parse strings containing a day period and recognize the limitations when only the period name is present.
6. Design stable tests without hard-coding a single translation or a single locale dataset.

## 1. What is a day period?

A day period is a natural-language way of naming a part of the day. Instead of only saying whether a time falls in AM or PM, a UI can express:

- Morning.
- Afternoon.
- Evening.
- Night.
- Special designations such as noon or midnight if supported by the locale.

The two times 09:00 and 15:00 can both be classified into different parts of the day. The specific wording depends on the language and the locale's conventions.

AM/PM only divides the day into two halves around the 12-hour mark:

- AM: from 00:00 until before 12:00.
- PM: from 12:00 until before 24:00.

These two labels are useful for a 12-hour clock, but they do not reflect the distinction between morning, afternoon, evening, and night. Many languages use more granular expressions when referring to a specific time of day.

For example, a calendar application may want to display a meeting time in a way that feels natural to the user. The string “3:30 PM” may fit some English UIs, while the expression “3:30 in the afternoon” provides clearer context. In other languages, the divisions and wording may differ.

## 2. Java 16 added day periods to `DateTimeFormatter`

Since Java 16, `java.time.format.DateTimeFormatter` supports the **`B`** pattern symbol for formatting day periods. This is a standard feature, not a preview or incubator feature.

Related symbols:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `a` | AM/PM of day | `AM`, `PM` |
| `B` | Day period by locale | `in the morning`, `in the afternoon` |
| `h` | Clock hour of 12-hour clock, from 1 to 12 | `3` |
| `H` | Hour of day, from 0 to 23 | `15` |
| `m` | Minute of hour | `30` |

Key differences:

- `a` always expresses the AM or PM half of the day.
- `B` looks up locale data to choose a day-period expression appropriate for the local time.
- `h` or `H` represents the numeric hour; `B` provides the natural-language label.

`B` is supported in `DateTimeFormatter` and `DateTimeFormatterBuilder`. The Java SE 16 documentation lists `B` as a pattern letter meaning `period-of-day`; modern JDK documentation maintains this support.

## 3. The need to express parts of the day by locale

Day periods are not a fixed hour table shared across all languages. A locale dataset can define periods such as morning, afternoon, evening, and night, along with their corresponding translated names.

Illustrative examples of meaning:

| Time | Possible expression |
| --- | --- |
| 08:00 | Buổi sáng / in the morning |
| 15:00 | Buổi chiều / in the afternoon |
| 19:00 | Buổi tối / in the evening |
| 23:00 | Ban đêm / at night |

The rows above illustrate meaning only. Do not infer that 08:00 is always the start of morning, 15:00 is always in the afternoon, or every locale has all four labels.

### Why not split hours manually with fixed conditions?

A simple approach that lacks proper internationalization is:

```java
if (hour < 12) {
    return "Morning";
} else if (hour < 18) {
    return "Afternoon";
} else {
    return "Evening";
}
```

This logic imposes hard-coded time boundaries and language. When changing locales, the labels may no longer fit; when business requirements or language data change, the code must be modified and retested.

If the goal is to display times in the user's language, let `DateTimeFormatter` use locale data. If the goal is to classify work shifts, opening hours, on-call schedules, or business rules, define separate business intervals; do not use day-period strings to drive logic.

### The role of CLDR

Java uses locale data to look up spellings and formatting rules. Unicode's CLDR (Common Locale Data Repository) describes:

- Day period names by language and presentation style.
- Rules determining which day period an hour belongs to.
- Flexible periods such as morning, afternoon, evening, and night.
- Cases where a locale lacks flexible day-period data and may fall back to AM/PM divisions.

Because data is organized by locale, the same `LocalTime` can be expressed differently when switching locales. Translations and boundaries can also change when the JDK updates its locale data.

## 4. Formatting day periods with `DateTimeFormatter`

Create a formatter with the `B` pattern and the desired locale:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class DayPeriodExample {
    public static void main(String[] args) {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", Locale.US);

        System.out.println(formatter.format(LocalTime.of(9, 0)));
        System.out.println(formatter.format(LocalTime.of(15, 30)));
        System.out.println(formatter.format(LocalTime.of(20, 15)));
    }
}
```

With the US English locale, the output may take the form:

```text
9:00 in the morning
3:30 in the afternoon
8:15 in the evening
```

The exact text depends on the locale data of the running JDK. When you need a fixed string in documentation or snapshot tests, specify the JDK/vendor and locale data used.

### Choosing a locale explicitly

You can specify locales by language and region:

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale englishUS = Locale.US;

DateTimeFormatter viFormatter =
        DateTimeFormatter.ofPattern("h:mm B", vietnamese);
DateTimeFormatter enFormatter =
        DateTimeFormatter.ofPattern("h:mm B", englishUS);

LocalTime time = LocalTime.of(15, 30);

System.out.println(viFormatter.format(time));
System.out.println(enFormatter.format(time));
```

For UIs with a language selector, pass the user's chosen locale to the formatter. Do not rely implicitly on the server's default locale because the server's locale may differ from the user's.

The example above illustrates how to call the API; do not assume a specific Vietnamese string is identical across all JDK builds. Run on the target JDK to confirm the actual translation.

## 5. Combining `B` with other pattern letters

Day periods are commonly placed alongside hours and minutes:

| Pattern | Content |
| --- | --- |
| `B` | Day period label only |
| `h B` | 12-hour clock hour and day period |
| `h:mm B` | Hour, minute, and day period |
| `HH:mm B` | 24-hour clock hour, minute, and day period |
| `EEEE h:mm B` | Day of week, hour, minute, and day period |

Example:

```java
DateTimeFormatter timeFormatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

DateTimeFormatter detailedFormatter =
        DateTimeFormatter.ofPattern("EEEE, h:mm B", Locale.US);

LocalTime meetingTime = LocalTime.of(15, 30);
System.out.println(timeFormatter.format(meetingTime));
```

The `h:mm B` pattern is usually natural when you want a 12-hour clock with a day-period label. The `HH:mm B` pattern can be useful if a product wants to keep a 24-hour clock while still adding a day-period expression. Choose the display style according to the UI design and locale conventions.

### Text width

For text fields, the number of pattern letters determines the presentation style:

| Pattern | Presentation style |
| --- | --- |
| `B`, `BB`, `BBB` | Short form |
| `BBBB` | Full form |
| `BBBBB` | Narrow form |

Example:

```java
DateTimeFormatter shortPeriod =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);
DateTimeFormatter fullPeriod =
        DateTimeFormatter.ofPattern("h:mm BBBB", Locale.US);
DateTimeFormatter narrowPeriod =
        DateTimeFormatter.ofPattern("h:mm BBBBB", Locale.US);
```

Not every locale has three distinctly different forms. The short and full forms may be identical; the narrow form may use a short symbol. Check the actual output with the target locale before deciding UI widths.

## 6. Formatting from `LocalTime`, `LocalDateTime`, and `ZonedDateTime`

A day period is determined from local time. The temporal types in `java.time` provide different context:

| Type | Has local time? | Use with `B` |
| --- | --- | --- |
| `LocalTime` | Has hour and minute, no date/time zone | Suitable when you already have a local time |
| `LocalDateTime` | Has local date and time, no time zone | Suitable when the time is already in the business time zone |
| `ZonedDateTime` | Has date, time, and `ZoneId` | Suitable when the instant is tied to a specific time zone |
| `Instant` | Only represents an instant on the UTC timeline | Must be converted to a time zone before obtaining the day period |

Example with an appointment in Ho Chi Minh City:

```java
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime appointment =
        ZonedDateTime.of(2026, 11, 27, 15, 30, 0, 0, zone);

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("EEEE, h:mm B", Locale.forLanguageTag("vi-VN"));

System.out.println(formatter.format(appointment));
```

If the input is an `Instant`, set the time zone explicitly on the formatter:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Instant eventTime = Instant.parse("2026-11-27T08:30:00Z");

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US)
                .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(formatter.format(eventTime));
```

Do not format an `Instant` as if it already had a local time. The day period must be computed after the instant is converted to the display time zone. The same `Instant` can belong to different day periods in two different regions.

## 7. Parsing strings with a day period

`DateTimeFormatter` does not only format; it can also parse day-period text into a time if the string provides enough information.

Example with the `h:mm B` pattern:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter parser =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US)
                .withResolverStyle(ResolverStyle.STRICT);

LocalTime time = LocalTime.parse("3:30 in the afternoon", parser);
System.out.println(time);
```

The day period is parsed into a locale-specific period type. When a 12-hour clock hour is present, the parser combines that hour with the day period to determine the hour of day. When a 24-hour clock hour is present, the parser checks whether the hour falls within the parsed day period.

### Rules when only the day period is present

If the string contains only the period name, such as only `in the afternoon` without hours/minutes, the parser cannot recover an exact time. According to `DateTimeFormatterBuilder` rules, in `SMART` or `LENIENT` mode, the midpoint of the period may be used as the `LocalTime` value.

For example, if locale data defines a night period from 21:00 to 06:00, the midpoint of the period spanning midnight can be 01:30. This is a representative value chosen to resolve parsing, not the original time of an event.

Therefore:

- Use `B` together with hours/minutes when you need to parse a specific time.
- Do not use strings containing only “in the afternoon” or “at night” to reconstruct an exact timestamp.
- If the business logic needs a time range, model it as a separate start/end range rather than treating a day period as a point in time.

### Consistency checks

When a string contains both an hour and a day period, the two parts must match according to locale rules. For example, an hour of 03:30 combined with an afternoon label may be invalid; in `STRICT` or `SMART` mode, a conflict can throw a `DateTimeException`. `LENIENT` mode may ignore the day period on conflict, so do not use this mode if consistency is a business requirement.

## 8. Using `DateTimeFormatterBuilder`

When you need to build a formatter piece by piece or want to specify the text style explicitly, you can use `DateTimeFormatterBuilder.appendDayPeriodText(TextStyle)`.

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

`appendDayPeriodText` adds day-period text formatting and parsing. When formatting, the builder retrieves `HOUR_OF_DAY` and may also use `MINUTE_OF_HOUR`, then maps them to a day-period type using locale data and looks up the corresponding translation.

When parsing, the text is converted to a day-period type and then combined with hour/minute fields to produce a `LocalTime`. Therefore, the conflict and midpoint rules from the previous section also apply to formatters built with the builder.

Choose `DateTimeFormatter.ofPattern()` for short, readable patterns. Use the builder when the format structure has optional parts or needs to combine dynamic components.

## 9. Testing day periods reliably

Tests should verify the application's contract rather than locking down every locale translation if a specific translation is not a fixed product requirement.

### Testing round-trip formatting and parsing

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodFormatterTest {
    @Test
    void formatsAndParsesTimeWithDayPeriod() {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", Locale.US);
        LocalTime original = LocalTime.of(15, 30);

        String text = formatter.format(original);
        LocalTime parsed = LocalTime.parse(text, formatter);

        assertFalse(text.isBlank());
        assertEquals(original, parsed);
    }

    @Test
    void formatterCanUseVietnameseLocale() {
        Locale locale = Locale.forLanguageTag("vi-VN");
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", locale);

        String text = formatter.format(LocalTime.of(15, 30));

        assertFalse(text.isBlank());
    }
}
```

Round-trip testing verifies that text produced by the formatter can be parsed back into the corresponding time under the same locale and dataset. The test with `vi-VN` only checks that the formatter produces non-empty content; it does not assume every JDK/vendor must return the exact same Vietnamese string.

### When can exact strings be tested?

If the product has a specific UI requirement, you can test expected strings, but you must control the environment:

- Pin the JDK vendor and update version.
- Pin the locale and locale provider used.
- Document the expected string as part of the product contract.
- Proactively review snapshots when upgrading the JDK or updating locale data.

If you are only testing general functionality, prefer verifying that the formatter returns non-empty output, can parse it back, and yields the expected time rather than asserting a translation that never changes over time.

## 10. Things to watch out for in applications

### Day periods depend on locale, not business rules

`B` serves user-facing expression. Do not use formatted strings to decide:

- Whether an employee is on the morning shift or afternoon shift.
- Whether a store is currently open.
- Which accounting day a transaction belongs to.
- Which time window a task is allowed to run in.

These rules should be modeled using explicit start/end times, time zones, and business calendars. Day periods can change by locale or language data; business logic should not change with translations.

### Do not assume boundaries manually

Do not write logic like `hour < 12` is morning, `hour < 18` is afternoon, or the rest is evening and treat the result as a translation. This classification may differ from locale data.

If the product needs a custom concept such as “morning shift from 06:00 to 14:00”, define it in the domain model and give it its own name. Do not call it a CLDR day period if it does not follow locale rules.

### Locale data can change

The JDK can update CLDR data across releases or update patches. Therefore:

- Displayed strings can change even when the source code does not change.
- A locale's day-period boundaries can be adjusted.
- A locale may use a different label or fall back to AM/PM if no suitable flexible data exists.

This is normal internationalization behavior. If the product requires immutable legal or brand strings, manage that content as dedicated product translations rather than expecting locale data to always return a fixed phrase.

### Default locale and user locale

Servers often run with a system locale that differs from the user's locale. Therefore:

- Obtain the locale from profile preferences, the request, or UI configuration.
- Pass the locale explicitly to `DateTimeFormatter`.
- Avoid changing the JVM-wide default locale just to format for one user.
- If the application supports multiple languages, test at least the official locales committed to by the product.

`DateTimeFormatter` is immutable and thread-safe, so a formatter configured for a fixed locale can be reused. If the locale varies per user, select the formatter corresponding to that locale rather than sharing a formatter tied to an unclear default locale.

### Time zones and instants

Day periods are determined from local time after applying a time zone. A single `Instant` can be morning in one region and night in another. For meeting schedules, notifications, or event calendars:

1. Determine the `Instant` or `ZonedDateTime` that matches the business domain.
2. Select the user's display `ZoneId`.
3. Convert the instant to that time zone.
4. Use a formatter with the user's locale and a pattern containing `B`.

Do not use the server's default time zone as a proxy for the user's time zone.

## 11. Comparing `a` and `B` in real-world scenarios

| Need | Suitable pattern | Reason |
| --- | --- | --- |
| Familiar AM/PM display | `h:mm a` | Only needs to distinguish halves of the day |
| Natural wording by locale | `h:mm B` | Uses flexible day periods |
| UI uses 24-hour clock but wants a period label | `HH:mm B` | Keeps 24-hour numbers and adds expression |
| Machine data or API exchange | ISO-8601, e.g. `HH:mm:ss` or standard offset format | Do not use natural-language labels as an exchange format |
| Classifying work shifts or opening hours | Separate business time rules | Does not depend on locale translations |

Do not replace machine exchange formats with strings containing `B`. Day-period names are human-facing display text that can vary by locale and locale data; system data should retain temporal types or a standard format with an appropriate time zone.

## 12. Pre-release checklist

| Item | Question to confirm |
| --- | --- |
| Java version | Does build/runtime support pattern `B` (Java 16 or later)? |
| Locale | Is the locale taken from the user or from server configuration? |
| Time zone | Has `Instant` been converted to the display `ZoneId`? |
| Display style | Does the product need `a`, `B`, `h:mm B`, or `HH:mm B`? |
| Locale data | Has the output been checked on the target JDK/vendor? |
| Parsing | Does the string contain enough hours/minutes to recover an exact time? |
| Resolver style | Is `STRICT` needed to reject conflicting hours and day periods? |
| Testing | Are there tests for round-trip, primary locales, and boundary cases? |
| Business logic | Is shift/opening-hour logic decoupled from day-period strings? |
| Exchange data | Does the API store timestamps or ISO-8601 instead of locale-translated strings? |

## 13. Hands-on exercises

### Exercise 1 — Compare AM/PM and day periods

Create two formatters `h:mm a` and `h:mm B` with the same locale. Format the times 08:00, 15:30, and 21:00. Note the difference in the information the user receives.

### Exercise 2 — Switch locales

Format the same `LocalTime` with `Locale.US` and `Locale.forLanguageTag("vi-VN")`. Observe the expressions and explain why morning/afternoon boundaries should not be hard-coded.

### Exercise 3 — Format an Instant

Create an `Instant` and format it with `ZoneId.of("Asia/Ho_Chi_Minh")` and another time zone. Explain why the same instant can produce different day periods.

### Exercise 4 — Parse and check conflicts

Use the `h:mm B` pattern to parse a string with an hour and a day period. Try a string where the hour and day period conflict, then compare the behavior of `STRICT`, `SMART`, and `LENIENT`.

### Exercise 5 — Parse with day period only

Try parsing a string that contains only a day-period label. Observe the resolved time and explain why that result is only a representative point, not the exact time of an event.

### Exercise 6 — Write multi-locale tests

Write tests verifying that the formatter does not return an empty string and can parse back the formatted time. Do not lock down translations for all locales if the product does not commit to specific text.

## Official documentation

- [Java SE 16 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — pattern letter table, where `B` is period-of-day.
- [Java SE 16 — `DateTimeFormatterBuilder.appendDayPeriodText`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — how hours map to day periods and text parsing rules.
- [Java SE 25 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html) — confirms pattern `B` continues to be supported in modern JDKs.
- [Unicode CLDR — Dates, Day Periods](https://www.unicode.org/reports/tr35/tr35-dates.html) — day period names, text widths, and locale rules.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252) — the CLDR locale database used by default since JDK 9.

**Guiding principle:** Use `B` when you need to express times according to a locale's natural day periods. Choose the locale and time zone explicitly, understand parsing rules, and do not use day-period names for business logic or machine exchange formats.
