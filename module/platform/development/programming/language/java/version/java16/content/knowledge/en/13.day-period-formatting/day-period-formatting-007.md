# Parsing times with day periods and the impact of ResolverStyle

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Day period formatting. Java 16 added the ability to format and parse flexible day periods via the `B` pattern symbol in `DateTimeFormatter` and the `appendDayPeriodText` method of `DateTimeFormatterBuilder`. Day periods can represent intervals such as morning, afternoon, evening, night, noon, or midnight depending on the locale. During parsing, this information is combined with hours and minutes to create a `LocalTime` or used to validate an existing hour. This lesson focuses on proper parsing and the role of `ResolverStyle` during the resolution phase.

## Objectives

After this lesson, you can:

- Distinguish flexible day periods from traditional AM/PM.
- Use the `B` symbol to format and parse times by locale.
- Combine a day period with a 12-hour clock or validate a 24-hour clock.
- Explain the two phases of `DateTimeFormatter`: parse and resolve.
- Distinguish the behavior of `STRICT`, `SMART`, and `LENIENT` when a day period conflicts with the hour.
- Understand how parsing works when input contains only a day period without an hour.
- Write tests for valid data, conflicts, missing fields, and different locales.

## 1. What is a day period?

A day period is a way of dividing the day into named time intervals according to language and local conventions. For example, English may display:

- `in the morning` — morning.
- `in the afternoon` — afternoon.
- `in the evening` — evening.
- `at night` — night.
- `noon` — noon.
- `midnight` — midnight.

These intervals do not necessarily divide the day into two fixed halves like AM and PM. Boundaries and display text depend on the locale and the JDK's locale data. One locale may distinguish morning, afternoon, evening, and night; another locale may have different divisions or names.

### 1.1. Distinguishing `a` and `B`

In `DateTimeFormatter` patterns:

| Symbol | Meaning | Example |
|---|---|---|
| `a` | AM/PM of day | `AM`, `PM` |
| `B` | Flexible day period by locale | `in the morning`, `at night` |
| `h` | Clock hour within half-day, from 1 to 12 | `1` to `12` |
| `K` | Hour within half-day, from 0 to 11 | `0` to `11` |
| `H` | Hour of day, from 0 to 23 | `0` to `23` |
| `k` | Clock hour of day, from 1 to 24 | `1` to `24` |
| `m` | Minute of hour | `00` to `59` |

`a` only indicates whether the hour is AM or PM. `B` can provide additional semantics such as morning, afternoon, evening, or night. Therefore, `B` is not merely another way of writing `a`.

For example, with the US English locale, `2:30 in the afternoon` can be interpreted as 14:30. The day period helps resolve a 12-hour clock hour into the hour of day.

### 1.2. Symbol B introduced in Java 16

Java 16 added pattern letter `B` for day periods in `DateTimeFormatter`. The corresponding capability is also available in `DateTimeFormatterBuilder.appendDayPeriodText(TextStyle)`.

This is a `java.time` API and remains usable in modern Java. When compiling or running on Java 15 or earlier, you cannot assume the `B` symbol is supported.

## 2. Formatting times with day periods

Example using `Locale.US` to format a `LocalTime`:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class DayPeriodFormatDemo {
    public static void main(String[] args) {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern("h:mm B", Locale.US);

        LocalTime time = LocalTime.of(14, 30);
        String text = time.format(formatter);

        System.out.println(text);
    }
}
```

With typical US English locale data, the output looks like:

```text
2:30 in the afternoon
```

Actual results depend on the JDK's locale data. Do not treat example phrasing as a fixed string across all locales or environments.

### 2.1. Choosing a locale explicitly

Do not rely on the host machine's default locale when formatting or parsing user data. Pass the locale matching the UI language:

```java
DateTimeFormatter english = DateTimeFormatter.ofPattern("h:mm B", Locale.US);
DateTimeFormatter vietnamese = DateTimeFormatter.ofPattern(
        "h:mm B",
        Locale.forLanguageTag("vi-VN")
);
```

The two formatters may display different day periods. Do not assume Vietnamese always has the same number of periods or phrasing as English.

`DateTimeFormatter` is immutable and thread-safe, so configured formatters can be reused across many calls. If an application supports multiple locales, keep a separate formatter per locale instead of changing the process-wide default locale.

### 2.2. Using DateTimeFormatterBuilder

If you want to build a formatter piece by piece, use `appendDayPeriodText`:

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

`TextStyle.FULL` requests the full text form. `TextStyle.SHORT` or `NARROW` can produce shorter displays if the locale provides them. Using pattern `B` is usually more concise; the builder is helpful when assembling complex formatters or creating optional sections.

## 3. Parsing 12-hour times combined with day periods

When parsing, the `h:mm B` pattern provides:

- `h` — hour within the half-day.
- `m` — minute.
- `B` — day period by locale.

The resolver combines the 12-hour clock hour with the day period to derive `HOUR_OF_DAY`. Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class DayPeriodParseDemo {
    public static void main(String[] args) {
        DateTimeFormatter formatter = DateTimeFormatter
                .ofPattern("h:mm B", Locale.US)
                .withResolverStyle(ResolverStyle.STRICT);

        LocalTime parsed = LocalTime.parse(
                "2:30 in the afternoon",
                formatter
        );

        System.out.println(parsed); // 14:30
    }
}
```

With the matching locale and day period, `h` is combined with `B` to determine the hour of day. For example, `2:30 in the afternoon` yields 14:30.

Another example:

```java
LocalTime morning = LocalTime.parse(
        "10:15 in the morning",
        DateTimeFormatter.ofPattern("h:mm B", Locale.US)
);

LocalTime night = LocalTime.parse(
        "10:15 at night",
        DateTimeFormatter.ofPattern("h:mm B", Locale.US)
);
```

These values typically correspond to 10:15 and 22:15 in the US English locale. Specific day-period boundaries are decided by locale data; do not infer that all evening hours belong to the same period in every language.

### 3.1. Why can h and B produce a unique hour?

The `h` field can only represent an hour in a 12-hour cycle. When `B` is present, the resolver uses the day period to determine the corresponding hour of day. By the API contract, if `HOUR_OF_AMPM` is present, it is combined with the day period to yield `HOUR_OF_DAY`, taking `MINUTE_OF_HOUR` into account if present.

If the input has only `h` without `a` or `B`, the AM/PM information may be insufficient to determine a unique `LocalTime`. When parsing 12-hour times is needed, include an AM/PM or day-period indicator in the pattern.

## 4. Parsing 24-hour times and using day periods for validation

Unlike `h`, `H` already represents the hour of day from 0 to 23. When parsing a pattern containing both `H` and `B`, the resolver does not use the day period to shift the hour to the other half of the day. It checks whether the parsed hour falls within that day period, considering minutes if present.

Formatter example:

```java
DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("HH:mm B", Locale.US)
        .withResolverStyle(ResolverStyle.STRICT);
```

The string `14:30 in the afternoon` is consistent: 14:30 falls within the afternoon day period in the corresponding locale. The string `10:30 in the afternoon` conflicts: 10:30 does not belong to the stated day period.

```java
LocalTime valid = LocalTime.parse(
        "14:30 in the afternoon",
        formatter
);

// Resolution error: 10:30 does not match "in the afternoon".
LocalTime invalid = LocalTime.parse(
        "10:30 in the afternoon",
        formatter
);
```

In `STRICT` mode, the conflicting case is rejected during the resolution phase. `SMART` mode also rejects conflicts between a day period and `HOUR_OF_DAY`. `LENIENT` has its own behavior: it ignores the day period when a conflicting hour of day is already present, as described in the next section.

Do not use `H` and `B` if the goal is for the day period to choose the half of the day for a 12-hour clock. In that case, use `h` combined with `B`.

## 5. DateTimeFormatter parses in two phases

To understand the impact of `ResolverStyle`, you need to distinguish parsing from resolution.

```text
Input text
      |
      v
Phase 1: Parse
- Read digits, separators, and day period text
- Record recognized fields
      |
      v
Map<Field, Value>
      |
      v
Phase 2: Resolve
- Combine 12-hour clock hour with day period
- Check whether 24-hour clock hour matches day period
- Process values according to ResolverStyle
      |
      v
LocalTime or error
```

**Phase 1 — Parse:** the formatter reads the string according to the pattern, locale, and text rules. For instance, it recognizes the hour, minute, and day-period name.

**Phase 2 — Resolve:** the parsed fields are combined and validated to create a temporal type such as `LocalTime`. `ResolverStyle` governs this phase.

Therefore, `ResolverStyle.LENIENT` does not mean arbitrary strings are accepted. The string must still match the pattern and the day-period text must be recognized for the locale. LENIENT adjusts the resolution phase; it does not skip syntax errors in phase 1.

### 5.1. STRICT

`STRICT` requires resolved data to be consistent and within valid ranges.

For day periods:

- `h:mm B` can combine a 12-hour clock hour with the day period to produce the hour of day.
- `H:mm B` checks whether the provided hour belongs to the day period.
- If `HOUR_OF_DAY` conflicts with the day period, parsing is rejected.
- If only the day period is present without hour/minute/second/nano, the resolver does not automatically pick a midpoint to create an hour.

STRICT is appropriate when input data must accurately reflect the time the sender intended to supply.

### 5.2. SMART

`SMART` is the default resolver style of `DateTimeFormatter` when not otherwise configured. It applies smart rules per field.

For day periods, an important point to remember is that `SMART` still rejects conflicts between `HOUR_OF_DAY` and the day period. SMART does not automatically rewrite 10:30 to 14:30 just because the string says `in the afternoon`.

If only a day period is present without hour, minute, second, or nano, SMART can select the midpoint of the day-period interval to produce a time. This is the defined rule for parsing a day period alone.

### 5.3. LENIENT

`LENIENT` allows the resolver to relax certain rules. For day periods:

- If `HOUR_OF_DAY` is already present and that hour conflicts with the day period, the day period is ignored and no conflict error is thrown.
- If only a day period is present, the resolver picks the midpoint of the day-period interval.
- Input text must still be parsed according to the pattern and locale.

LENIENT is useful when the day period is only a secondary hint in the input data and the application decides to prioritize the 24-hour clock hour. For data requiring accuracy, do not choose LENIENT merely to make invalid strings pass.

### 5.4. Behavior comparison table

| Parse scenario | STRICT | SMART | LENIENT |
|---|---|---|---|
| `h:mm B` with valid 12-hour clock hour and day period | Combines into hour of day | Combines into hour of day | Combines into hour of day |
| `H:mm B` with hour matching day period | Accepted | Accepted | Accepted |
| `H:mm B` with hour conflicting with day period | Throws resolution error | Throws resolution error | Ignores day period |
| Only `B`, no hour/minute/second/nano fields | Does not create midpoint | Picks midpoint | Picks midpoint |
| Day-period text unrecognized for locale | Parse error | Parse error | Parse error |

The most important difference when `HOUR_OF_DAY` is present is that STRICT and SMART both reject conflicts, while LENIENT ignores the day period. Do not infer day-period behavior solely from examples of SMART handling calendar dates; each field has its own resolution rules.

## 6. Parsing only a day period without an hour

A special case is when input contains only a day-period name, such as `at night`. The API can pick the midpoint of the day-period interval in `SMART` and `LENIENT`.

According to the API documentation, for example, if a `night1` day period spans 21:00 to 06:00, the midpoint is 01:30. Actual intervals and corresponding text depend on the locale.

Example with the US English locale:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

DateTimeFormatter periodOnly = DateTimeFormatter
        .ofPattern("B", Locale.US)
        .withResolverStyle(ResolverStyle.SMART);

LocalTime representativeTime = LocalTime.parse("at night", periodOnly);
```

With the corresponding `night1` day period, the representative time may be 01:30. This is a midpoint chosen to represent the interval, not an exact point in time provided by the user.

In `STRICT`, having only a day period lacks enough information to create a `LocalTime` because no `HOUR_OF_DAY` is resolved. If the business logic needs an exact time, require users to enter hours and minutes instead of relying on a midpoint.

### 6.1. Why is a midpoint not an actual time?

A day period is an interval, not an instant. For example, “in the afternoon” can span several hours. Picking a midpoint is just a resolution rule so a `LocalTime` can be produced when input contains only a period.

Do not use the midpoint result to:

- Record transaction timestamps.
- Calculate exact durations or deadlines.
- Schedule notifications down to the minute.
- Replace the time a user actually entered.

If only the day period is known, preserve that information as a state or time-range concept in the business model rather than pretending a specific hour is known.

## 7. Noon and midnight cases

Day periods can include special types such as `noon` and `midnight`. The API specifies that the `midnight` type allows both `00:00` at the start of the day and `24:00` at the end of the day if consistent with the resolved hour.

`24:00` means “end of day”, unlike an ordinary hour in `LocalTime` since `LocalTime` only represents 00:00 until before 24:00. When parsing in SMART mode with date-time context, the formatter can treat 24:00 as midnight at the start of the next day and provide excess-day information. For `LocalTime` alone, the final result is 00:00 because this type does not hold a date.

Do not write custom logic checking the string `midnight` by text comparison. Let the formatter and locale resolver enforce the rules per the API.

## 8. Writing tests for ResolverStyle

Each resolution contract should be tested separately. Example using JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodResolverTest {
    private static DateTimeFormatter formatter(
            String pattern,
            ResolverStyle style
    ) {
        return DateTimeFormatter.ofPattern(pattern, Locale.US)
                .withResolverStyle(style);
    }

    @Test
    void combinesTwelveHourClockWithAfternoonPeriod() {
        LocalTime parsed = LocalTime.parse(
                "2:30 in the afternoon",
                formatter("h:mm B", ResolverStyle.STRICT)
        );

        assertEquals(LocalTime.of(14, 30), parsed);
    }

    @Test
    void strictRejectsConflictWithTwentyFourHourClock() {
        DateTimeFormatter strict =
                formatter("HH:mm B", ResolverStyle.STRICT);

        assertThrows(
                DateTimeParseException.class,
                () -> LocalTime.parse("10:30 in the afternoon", strict)
        );
    }

    @Test
    void smartAlsoRejectsConflictWithTwentyFourHourClock() {
        DateTimeFormatter smart =
                formatter("HH:mm B", ResolverStyle.SMART);

        assertThrows(
                DateTimeParseException.class,
                () -> LocalTime.parse("10:30 in the afternoon", smart)
        );
    }

    @Test
    void lenientIgnoresConflictingDayPeriodWhenHourOfDayExists() {
        DateTimeFormatter lenient =
                formatter("HH:mm B", ResolverStyle.LENIENT);

        LocalTime parsed = LocalTime.parse(
                "10:30 in the afternoon",
                lenient
        );

        assertEquals(LocalTime.of(10, 30), parsed);
    }
}
```

The tests use an explicit locale so results do not depend on the machine's default locale. Day-period phrasing still relies on the running JDK's locale data; if the application supports multiple JDKs or multiple locale providers, test against actual deployment environments.

### 8.1. Testing midpoint when only a day period is present

You can add a separate test for parsing only a day period:

Place this method inside the `DayPeriodResolverTest` class above:

```java
@Test
void smartUsesMidpointWhenOnlyDayPeriodIsParsed() {
    DateTimeFormatter formatter =
            DateTimeFormatter.ofPattern("B", Locale.US)
                    .withResolverStyle(ResolverStyle.SMART);

    LocalTime parsed = LocalTime.parse("at night", formatter);

    assertEquals(LocalTime.of(1, 30), parsed);
}
```

The `01:30` assertion matches locale data where `night1` spans 21:00–06:00. If locale data differs, the midpoint may differ as well. For cross-environment tests, you can test resolution policy with pinned locale data in the test environment or verify results against the active locale data.

Do not write tests requiring every locale to return the exact same midpoint for `B`.

### 8.2. Testing that strict does not infer a midpoint

If the formatter contains only `B` and uses STRICT, there is no hour to create a `LocalTime`:

This is an additional test method in the same `DayPeriodResolverTest` class:

```java
@Test
void strictCannotCreateLocalTimeFromDayPeriodAlone() {
    DateTimeFormatter formatter =
            DateTimeFormatter.ofPattern("B", Locale.US)
                    .withResolverStyle(ResolverStyle.STRICT);

    assertThrows(
            DateTimeParseException.class,
            () -> LocalTime.parse("at night", formatter)
    );
}
```

This test checks that the application does not accidentally use a midpoint when policy requires a specific hour. If an API only needs to retain parsed fields without resolving yet, an appropriate low-level parse method can be used, but an unresolved result should not be mistaken for a complete `LocalTime`.

## 9. Common errors

| Mistake | Why it is wrong | Resolution |
|---|---|---|
| Treating `B` the same as `a` | `B` represents flexible day periods; `a` is AM/PM only | Choose the pattern according to data semantics |
| Parsing `h:mm` without AM/PM or day period | May be unable to determine the hour of day | Add `a` or `B` |
| Using `HH:mm B` expecting the day period to adjust the hour | `H` is already the hour of day; `B` is used for validation | Use `h:mm B` if deriving the half of day is needed |
| Thinking SMART always fixes conflicts automatically | For `HOUR_OF_DAY` and day period, SMART also throws on conflict | Choose resolver according to contract |
| Thinking LENIENT ignores any string errors | LENIENT only relaxes the resolution phase; parsing phase must still match | Check pattern and locale separately |
| Using midpoint as an actual time | Midpoint only represents a day-period interval | Require a specific hour if precision is needed |
| Using server default locale | Results can differ depending on the host machine | Pass `Locale` explicitly |
| Hard-coding `in the afternoon` for all locales | Day-period names depend on locale data | Use the appropriate formatter and locale |
| Comparing formatted strings across all JDKs | Locale data can differ across environments | Test parse/format for target locales and JDKs |

## 10. When should you use day periods?

Day periods are suitable when displaying or accepting times in natural user phrasing:

- Scheduling forms allowing inputs like “2:30 in the afternoon”.
- UIs displaying times matching the user's language.
- Applications needing to interpret “at night” as a descriptive time range.
- Inputs with 12-hour clock hours needing a day period for finer AM/PM disambiguation.

Day periods should not be used as a machine-to-machine exchange format when exact, stable time representation is required. For system data, `LocalTime` can be serialized in ISO-8601 format such as `14:30`; if date and time zone are needed, choose an appropriate type such as `LocalDateTime`, `OffsetDateTime`, or `ZonedDateTime` per business semantics.

Day periods do not contain a date or time zone. `14:30` on a specific date and time zone means something different from “in the afternoon” without a date, offset, or zone.

## 11. Day period parsing checklist

Before putting the formatter into an application, verify:

1. Is the target runtime Java 16 or later to support pattern `B`?
2. Is the locale chosen explicitly?
3. Does input use 12-hour (`h`) or 24-hour (`H`) clock?
4. Is the day period responsible for deriving the hour or only validating an existing hour?
5. Does `ResolverStyle` match data strictness?
6. Are conflicts between `HOUR_OF_DAY` and day period tested?
7. Have you decided whether midpoints are acceptable when only a day period is present?
8. Are text parse errors distinguished from field resolution errors?
9. Do tests run on locale/JDK data close to production?
10. Does system exchange data need a stable time format like ISO-8601?

## 12. Hands-on exercises

**Exercise 1 — Format by locale:** Use `DateTimeFormatter.ofPattern("h:mm B", locale)` to format several morning, afternoon, and night times. Compare `Locale.US` with `vi-VN` and note differences.

**Exercise 2 — Parse 12-hour time:** Parse `2:30 in the afternoon` using pattern `h:mm B`. Verify the result `LocalTime.of(14, 30)`.

**Exercise 3 — Validate 24-hour time:** Use `HH:mm B` to parse a matching hour and a conflicting day-period hour. Try `STRICT`, `SMART`, and `LENIENT`.

**Exercise 4 — Midpoint:** Parse a string containing only a day period using SMART and LENIENT. Find the midpoint per locale data. Try STRICT and explain why a complete time cannot be produced.

**Exercise 5 — Scheduling input API:** Design a parser for a scheduling form. Clearly specify cases where the user enters 12-hour time, 24-hour time, day period only, missing, and null. Write tests for each branch.

---

## References

- [DateTimeFormatter — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html): pattern letter B, two-phase parsing, and resolver style.
- [DateTimeFormatterBuilder — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): `appendDayPeriodText(TextStyle)` and day-period resolution.
- [ResolverStyle — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/ResolverStyle.html): definitions of STRICT, SMART, and LENIENT.
- [DateTimeFormatterBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): confirms day-period APIs remain available in modern Java.
- [DateTimeFormatter — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): current parse/resolve behavior and resolver style configuration.

---

**Key takeaway:** `B` represents a day period by locale. With `h`, the day period helps derive the hour of day; with `H`, the day period validates the existing hour. When the two conflict, STRICT and SMART reject it, whereas LENIENT ignores the day period. If only a day period is present, SMART and LENIENT choose the midpoint; that is a representative hour for an interval, not an exact time provided by the user.
