# Distinguishing day period B from the AM/PM marker a

> **Chapter:** Day period formatting  
> **Scope:** Compares the two pattern letters `a` and `B` in `DateTimeFormatter`: `a` represents the AM/PM half of the day, whereas `B` represents the day period by locale. Focuses on choosing the right option for the UI, how parsing works, and limitations to know when upgrading the JDK.

## Learning objectives

After this lesson, you can:

1. Explain the semantic difference between `a` and `B`.
2. Choose the pattern suited for a 12-hour clock versus natural locale-based wording.
3. Compare the output of both patterns on the same time and locale.
4. Understand how the parser combines `a` or `B` with the hour field.
5. Recognize when a day period is appropriate for display and when it is inappropriate for business logic.
6. Write tests without hard-coding uncommitted locale translations.

## 1. Why have both AM/PM and day periods?

A day can be expressed in multiple ways. A 12-hour clock typically divides the day into two halves:

- **AM:** the first half of the day, from midnight until before noon.
- **PM:** the second half of the day, from noon until before midnight.

This is a simple division, convenient for a 12-hour clock. However, in natural communication, users may want to distinguish morning, afternoon, evening, or night. A single PM label cannot represent those intervals separately.

Java provides two pattern letters serving two needs:

- `a`: AM/PM marker — indicates which half of the day the hour belongs to.
- `B`: day period — expresses the part of the day according to locale data, such as morning, afternoon, evening, or night.

`a` has been available since earlier Java versions. `B` was added to `DateTimeFormatter` in Java 16 and remains supported in modern JDKs.

## 2. Core differences between a and B

| Criterion | `a` | `B` |
| --- | --- | --- |
| Meaning | AM or PM | Flexible day period by locale |
| Number of time groups | Two halves of the day | Can have multiple periods within the day |
| Text source | Locale's AM/PM text | Locale's CLDR day period names and rules |
| Distinguishes morning/afternoon/evening/night | No | Yes, if provided by the locale |
| Typical pattern | `h:mm a` | `h:mm B` |
| Java version | Present since early `java.time` releases | Available since Java 16 |
| Purpose | 12-hour clock display | More natural language-specific time display |

Important point: `a` is also localized text and does not necessarily display the exact two letters `AM` and `PM` in every locale. The difference lies in the time model: `a` represents two halves of the day, while `B` uses flexible day-period intervals.

### Illustrating the same point in time

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalTime time = LocalTime.of(15, 30);

DateTimeFormatter amPm =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);
DateTimeFormatter dayPeriod =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

System.out.println(amPm.format(time));
System.out.println(dayPeriod.format(time));
```

With typical US English locale data, the output looks like:

```text
3:30 PM
3:30 in the afternoon
```

Both strings refer to the same time. The first only indicates the PM half of the day; the second provides a more detailed day-period expression.

## 3. Observing differences across multiple times

For a given locale, you can format multiple hours using both patterns:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

List<LocalTime> times = List.of(
        LocalTime.of(8, 0),
        LocalTime.of(15, 30),
        LocalTime.of(20, 15),
        LocalTime.of(23, 0)
);

DateTimeFormatter amPm =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);
DateTimeFormatter dayPeriod =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

for (LocalTime time : times) {
    System.out.printf(
            "%s | %s%n",
            amPm.format(time),
            dayPeriod.format(time)
    );
}
```

The following table illustrates meaning, not a fixed boundary table for all locales:

| Time | Common `a` form | Meaning `B` can express |
| --- | --- | --- |
| 08:00 | `8:00 AM` | Morning |
| 15:30 | `3:30 PM` | Afternoon |
| 20:15 | `8:15 PM` | Evening |
| 23:00 | `11:00 PM` | Night |

`a` remains a valid label for all of the examples above, but it does not distinguish 15:30 from 20:15 because both fall in PM. `B` can select different labels according to locale data.

Do not infer from the table that 15:00 is always afternoon or 20:00 is always evening. Boundaries and names are determined by the locale.

## 4. Pattern a: when AM/PM is needed

Pattern `a` is suitable when:

- The product uses a 12-hour clock.
- Users are familiar with AM/PM.
- The UI needs a concise label to avoid confusing 03:00 with 15:00.
- The system needs to display an AM/PM convention already agreed upon by the product.

Example:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);

System.out.println(formatter.format(LocalTime.of(9, 15)));
System.out.println(formatter.format(LocalTime.of(21, 15)));
```

With the US locale, the two times may display as `9:15 AM` and `9:15 PM`, respectively.

### Limitations of a

- Does not separately distinguish morning and noon.
- Does not distinguish afternoon, evening, and night.
- Does not describe a flexible language-specific period.
- Should not be interpreted as shift rules or business schedules.

If the requirement is simply to tell the user which half of the day a time belongs to, `a` is sufficient. There is no need to use `B` merely because it is newer.

## 5. Pattern B: when natural locale-based wording is needed

Pattern `B` is suitable when the UI needs richer day-period context than AM/PM:

- Calendar apps displaying appointment times.
- Reminder apps expressing times naturally.
- Multilingual user interfaces.
- Text helping users distinguish afternoon, evening, and night.

Example:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

System.out.println(formatter.format(LocalTime.of(8, 0)));
System.out.println(formatter.format(LocalTime.of(15, 30)));
System.out.println(formatter.format(LocalTime.of(20, 15)));
```

`B` uses locale data to map the time to a day period. One locale may have labels for morning, afternoon, evening, and night; another locale may divide or phrase them differently.

### Widths of B

| Pattern | TextStyle | Purpose |
| --- | --- | --- |
| `B` | `SHORT` | Short form |
| `BBBB` | `FULL` | Full form |
| `BBBBB` | `NARROW` | Narrow form |

Choose the form that fits the UI space. Do not assume all three forms produce distinct strings in every locale.

## 6. Locale affects both a and B, but in different ways

Both patterns depend on the locale to display text. However, the data they represent differs:

- `a` retrieves localized AM/PM labels.
- `B` retrieves day-period names and classification rules by locale.

Example choosing the locale explicitly:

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

LocalTime time = LocalTime.of(20, 15);

for (Locale locale : locales) {
    DateTimeFormatter amPm =
            DateTimeFormatter.ofPattern("h:mm a", locale);
    DateTimeFormatter dayPeriod =
            DateTimeFormatter.ofPattern("h:mm B", locale);

    System.out.println(locale + " | "
            + amPm.format(time) + " | "
            + dayPeriod.format(time));
}
```

This example lets you observe actual locale data on the running JDK. Do not assert a specific Vietnamese translation if the product has not finalized the JDK/vendor and display text.

### Role of CLDR

CLDR provides data on:

- AM/PM names by locale.
- Day period names in short, full, or narrow styles.
- Day period intervals and time boundaries.
- Special forms such as noon or midnight if supported by the locale.

Java uses locale data for formatting. When upgrading the JDK or changing the locale provider, text or boundaries may be updated. This is why tests should not hard-code all translated strings if the product does not commit to them.

## 7. Choosing a or B based on UI needs

| Scenario | Recommended choice | Why |
| --- | --- | --- |
| Traditional 12-hour clock | `h:mm a` | Needs to distinguish AM and PM |
| Small UI, short labels | `h:mm a` or short-form `h:mm B` | Choose based on user comprehension and locale |
| Appointment calendar aiming for natural phrasing | `h:mm B` | Can distinguish afternoon, evening, night |
| Natural-language notifications | `h:mm B` | Day periods provide more context |
| 24-hour UI | `HH:mm` | Does not need AM/PM; `B` can be added if helpful |
| Data exchange between systems | ISO-8601 or temporal types | Do not use locale text as canonical data |

Sometimes using `HH:mm` alone is clearest. Not every UI needs `a` or `B` added.

## 8. Parsing: a and B provide different information

Both patterns can participate in parsing a string into a time, but they supply different information to the resolver.

### Parsing with a

With the `h:mm a` pattern, the parser combines:

- `h` — hour within the half-day, from 1 to 12.
- `m` — minute.
- `a` — AM or PM.

Example:

```java
DateTimeFormatter amPmParser =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);

LocalTime morning = LocalTime.parse("9:15 AM", amPmParser);
LocalTime evening = LocalTime.parse("9:15 PM", amPmParser);

System.out.println(morning);
System.out.println(evening);
```

The results are 09:15 and 21:15, respectively. `a` distinguishes the two halves of the day; it does not need to know whether it is afternoon or night.

### Parsing with B

With the `h:mm B` pattern, the parser combines the hour within the half-day with the parsed day period:

```java
DateTimeFormatter dayPeriodParser =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

LocalTime afternoon = LocalTime.parse(
        "3:30 in the afternoon",
        dayPeriodParser
);

System.out.println(afternoon);
```

Day periods help distinguish finer intervals if defined in locale data. The parser uses the hour and may use the minute to determine the time matching that period.

### When is a string inconsistent?

With the `HH:mm B` pattern, if the 24-hour clock hour does not belong to the stated day period, the parser in `STRICT` or `SMART` mode throws a `DateTimeException`. In `LENIENT` mode, a conflicting day period may be ignored.

This matters for user-entered input. If validation is needed, choose an explicit resolver style and do not use `LENIENT` merely to make the parser accept any input.

### Day period label only

If the string contains only `B` and has no hour, minute, second, or nanosecond fields, `SMART`/`LENIENT` mode may resolve to the midpoint of the day period. For example, a night period spanning midnight can have a midpoint after 00:00.

That is a representative value produced by the resolution rules. It does not recover the actual time of an event and cannot replace a timestamp.

## 9. Choosing locale and time zone explicitly

The locale determines the text and day-period rules. The time zone determines the local hour that the formatter uses to select the part of the day. These two factors are independent:

- Locale `vi-VN` does not automatically mean the time must be in `Asia/Ho_Chi_Minh`.
- A Vietnamese-speaking user may be viewing a calendar in a different time zone.
- The same `Instant` can be morning in one region and night in another.

Example formatting an absolute instant:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Instant eventTime = Instant.parse("2026-11-27T08:30:00Z");
ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
Locale userLocale = Locale.forLanguageTag("vi-VN");

DateTimeFormatter amPm =
        DateTimeFormatter.ofPattern("h:mm a", userLocale)
                .withZone(userZone);
DateTimeFormatter dayPeriod =
        DateTimeFormatter.ofPattern("h:mm B", userLocale)
                .withZone(userZone);

System.out.println(amPm.format(eventTime));
System.out.println(dayPeriod.format(eventTime));
```

If you only need to compare the two text styles, keep the same `Instant`, `ZoneId`, and `Locale`; change only the pattern. That way, the observed difference comes from `a` and `B`, not from the two formatters using different time zones or locales.

## 10. Do not use a or B for business logic

Both `a` and `B` serve text formatting. Do not use display strings to determine:

- Employee work shifts.
- Opening or closing hours.
- When a task is allowed to execute.
- Accounting days or billing cycles.
- Time-zone-dependent transaction policies.

For example, the rule “morning shift from 06:00 to 14:00” is a domain rule. It requires explicit start/end times, a time zone, and an applicable calendar. CLDR day periods may use different boundaries and change by locale.

If an application needs both concepts:

1. Use the domain model to define work shifts or business time windows.
2. Use `DateTimeFormatter` with `a` or `B` to present the time to users.
3. Keep business timestamps/times in temporal types rather than storing translated strings as canonical data.

## 11. Testing comparisons between a and B

Tests should verify that both patterns format the same time, can be parsed back by their respective formatters, and do not bind translations beyond the product contract.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class AmPmAndDayPeriodTest {
    @Test
    void bothPatternsRepresentTheSameTime() {
        LocalTime original = LocalTime.of(15, 30);

        DateTimeFormatter amPm =
                DateTimeFormatter.ofPattern("h:mm a", Locale.US);
        DateTimeFormatter dayPeriod =
                DateTimeFormatter.ofPattern("h:mm B", Locale.US);

        String amPmText = amPm.format(original);
        String dayPeriodText = dayPeriod.format(original);

        assertFalse(amPmText.isBlank());
        assertFalse(dayPeriodText.isBlank());
        assertEquals(original, LocalTime.parse(amPmText, amPm));
        assertEquals(original, LocalTime.parse(dayPeriodText, dayPeriod));
    }
}
```

### Testing multiple times and locales

You should cover:

- A morning time.
- An afternoon time.
- An evening or night time.
- The same time across multiple product-supported locales.
- Parsing strings generated by the formatter itself.
- Conflicting input when the application has parsing functionality.

Do not assert that every locale produces distinct morning/afternoon/evening/night labels. A locale may fall back to AM/PM or use different wording.

## 12. Common mistakes when choosing a pattern

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `a` when the UI needs to distinguish afternoon and evening | Both only show PM | Choose `B` if the locale supports appropriate day periods |
| Using `B` while expecting every locale to share the same boundaries | Text may differ or not distinguish as expected | Check target locales and CLDR data |
| Hard-coding morning/afternoon start hours | UI becomes wrong for other locales | Let the formatter handle day periods |
| Using `B` strings as shift conditions | Business logic depends on translations and JDK | Model business time windows separately |
| Comparing `AM`/`PM` strings to determine time | Fails when labels are localized | Parse into temporal types or use temporal fields |
| Using `Instant` without setting a display time zone | Day period is determined by an unintended default zone | Use `withZone()` or `ZonedDateTime` |
| Assuming `--release 16` checks `B` inside pattern strings | Code compiles, but older runtimes still fail to understand the pattern | Test on an actual Java 16+ runtime |

## 13. Selection checklist

| Question | If the answer is yes |
| --- | --- |
| Only need to distinguish the two halves of the day? | Use `a` |
| Want to express morning, afternoon, evening, or night naturally? | Consider `B` |
| UI uses 24-hour time and is already clear? | Using `HH:mm` alone may suffice |
| Need to display across multiple locales? | Pass locale explicitly and test on committed locales |
| Data is an `Instant`? | Select the user's `ZoneId` before formatting |
| Need to classify shifts or opening hours? | Use separate business rules, not `a`/`B` |
| Need to parse user-entered strings? | Choose a resolver style and check conflicting data |
| Runtime might be older than Java 16? | Ensure the actual runtime supports pattern `B` before using it |

## 14. Hands-on exercises

### Exercise 1 — Compare at the same time

Create formatters `h:mm a` and `h:mm B` with `Locale.US`. Format 08:00, 15:30, and 20:15. Explain why two times in PM can still have different day periods.

### Exercise 2 — Try multiple locales

Iterate through `Locale.US`, `Locale.UK`, `vi-VN`, and `fr-FR`. Record the text produced by `a` and `B` on the current JDK. Explain why a single translation table or fixed hour boundaries cannot be used for all locales.

### Exercise 3 — Parse both label types

Parse `9:15 PM` with `h:mm a` and the corresponding day-period string with `h:mm B`. Verify both produce the same `LocalTime`.

### Exercise 4 — Distinguish display and business logic

A system specifies a morning shift from 06:00 to 14:00. Write the business rule using start/end hours and use `B` only for display. Explain why day-period text should not be used to determine the shift.

### Exercise 5 — Time zone testing

Create an `Instant` and format it with the same locale but two different `ZoneId`s. Observe when local time shifts from daytime to nighttime and explain the role of the zone.

## Official documentation

- [Java SE 16 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — definitions of pattern letters `a` and `B`.
- [Java SE 16 — `DateTimeFormatterBuilder`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — day period text and parsing rules.
- [Java SE 25 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html) — confirms pattern `B` remains supported in modern JDKs.
- [Unicode CLDR — Dates, Day Periods](https://www.unicode.org/reports/tr35/tr35-dates.html) — AM/PM data, day-period names, and locale rules.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252) — the CLDR locale database used by default since JDK 9.

**Guiding principle:** Choose `a` when you need an AM/PM label for a 12-hour clock; choose `B` when you want to express parts of the day by locale. Use the same locale and time zone when comparing, keep business logic separate from display text, and verify on the actual runtime.
