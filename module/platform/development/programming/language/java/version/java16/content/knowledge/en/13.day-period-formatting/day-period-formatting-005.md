# Widths B, BBBB, and BBBBB in display text

> **Chapter:** Day period formatting  
> **Scope:** Choosing text widths for the day-period pattern in DateTimeFormatter. Java 16 supports B in the short form, BBBB in the full form, and BBBBB in the narrow form. These forms pull data by locale, so they are neither character-count limits nor fixed translations.

## Learning objectives

After this lesson, you can:

1. Distinguish B, BB, BBB, BBBB, and BBBBB.
2. Map the patterns to TextStyle.SHORT, FULL, and NARROW.
3. Choose the width suited for screens, calendars, and notifications.
4. Understand why different widths may produce identical text in a locale.
5. Use DateTimeFormatterBuilder to select TextStyle programmatically.
6. Test multiple locales without assuming strings get shorter as the number of B letters increases.

## 1. Three widths of day periods

The pattern letter B represents a day period from locale data. The number of repeated B letters selects the text style:

| Pattern | Equivalent TextStyle | Designation | Purpose |
| --- | --- | --- | --- |
| B | SHORT | Short form | UI needing concise labels |
| BB | SHORT | Short form | Equivalent to B |
| BBB | SHORT | Short form | Equivalent to B |
| BBBB | FULL | Full form | Clear, readable text |
| BBBBB | NARROW | Narrow form | Very constrained display space |

This is a `DateTimeFormatter` pattern rule. For text fields, one to three letters select the short form, four letters select the full form, and five letters select the narrow form.

For example, the patterns `h:mm B` and `h:mm BBBB` use the same hour, minute, and locale; only the day-period text style changes. The pattern `h:mm BBBBB` requests the narrow form.

## 2. Width is not character count

SHORT, FULL, and NARROW are presentation styles looked up from locale data. They do not dictate:

- A maximum character count of the result.
- A fixed suffix such as AM or PM.
- A universal abbreviation rule across all languages.
- Identical time boundaries across locales.

For example, a locale's SHORT form may still be a multi-word phrase. The NARROW form may be shorter, but is not guaranteed to always have fewer characters than FULL. A locale may also supply the exact same text for two or all three styles.

Therefore, do not write tests like “BBBBB is always shorter than BBBB” or truncate strings to a fixed character count. Treat the styles as presentation hints so the locale library can choose appropriate content.

## 3. Observing the three forms with DateTimeFormatter

Create three formatters for the same locale:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Locale locale = Locale.US;
LocalTime time = LocalTime.of(15, 30);

DateTimeFormatter shortPeriod =
        DateTimeFormatter.ofPattern("h:mm B", locale);
DateTimeFormatter fullPeriod =
        DateTimeFormatter.ofPattern("h:mm BBBB", locale);
DateTimeFormatter narrowPeriod =
        DateTimeFormatter.ofPattern("h:mm BBBBB", locale);

System.out.println(shortPeriod.format(time));
System.out.println(fullPeriod.format(time));
System.out.println(narrowPeriod.format(time));
```

This example lets you observe the text provided by the running JDK and locale. Do not hard-code an illustrative output as a required result on every machine; CLDR data and JDK vendors may differ in version.

### Comparing all three widths and AM/PM

You can add pattern `a` to see how day periods differ from AM/PM labels:

```java
DateTimeFormatter amPm =
        DateTimeFormatter.ofPattern("h:mm a", locale);

System.out.println(amPm.format(time));
System.out.println(shortPeriod.format(time));
System.out.println(fullPeriod.format(time));
System.out.println(narrowPeriod.format(time));
```

Pattern `a` represents the two halves of the day. The `B` patterns represent locale-based day periods and select different text widths.

## 4. Choosing SHORT, FULL, or NARROW?

### SHORT: B, BB, or BBB

SHORT is usually suitable when:

- Time labels appear in multi-row lists.
- A calendar has many events in a small cell.
- A screen needs to display time and day period without much room.
- Users are already familiar with the locale's short phrasing.

Example pattern:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);
```

Do not assume SHORT is a single-letter abbreviation. If the locale uses a phrase, the formatter may still return a phrase.

### FULL: BBBB

FULL fits when readability matters more than compactness:

- Appointment details or event descriptions.
- Notifications needing clear wording.
- UIs with enough width for the full day-period name.
- Instructional content or help text.

Example:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm BBBB", Locale.US);
```

FULL is not a complete sentence. It is only the full day-period form provided by the locale; surrounding structure is still determined by the pattern and UI.

### NARROW: BBBBB

NARROW is meant for very tight spaces where the application still wants to show day-period info:

- Small labels in a calendar grid.
- UI components with strict horizontal limits.
- Secondary screens or compact display modes.

Example:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm BBBBB", Locale.US);
```

NARROW can be harder to understand on its own. If the content affects user decisions, provide full context on a detail screen or via an appropriate accessibility label. Do not rely solely on a narrow symbol to convey critical information.

## 5. Using DateTimeFormatterBuilder and TextStyle

If the formatter is built programmatically rather than from a pattern string, use `appendDayPeriodText(TextStyle)`:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.TextStyle;
import java.util.Locale;

DateTimeFormatter shortFormatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.SHORT)
        .toFormatter(Locale.US);

DateTimeFormatter fullFormatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.FULL)
        .toFormatter(Locale.US);

DateTimeFormatter narrowFormatter = new DateTimeFormatterBuilder()
        .appendPattern("h:mm ")
        .appendDayPeriodText(TextStyle.NARROW)
        .toFormatter(Locale.US);
```

Corresponding mapping:

| Pattern | Builder |
| --- | --- |
| B, BB, BBB | appendDayPeriodText(TextStyle.SHORT) |
| BBBB | appendDayPeriodText(TextStyle.FULL) |
| BBBBB | appendDayPeriodText(TextStyle.NARROW) |

The `appendDayPeriodText` method has been available since Java 16. After calling `toFormatter(locale)`, the completed formatter is immutable and thread-safe and can be reused across threads.

Choose `ofPattern` when the pattern is short, fixed, and readable. Choose the builder when you need to combine multiple parts, have optional structures, or select the style from configuration.

## 6. Locale data determines the text

Day periods and their SHORT/FULL/NARROW forms come from locale data, usually based on CLDR. A locale can define:

- Periods such as morning, afternoon, evening, and night.
- Text names for each period.
- Short, full, and narrow forms.
- Special cases such as noon or midnight if supported by locale data.

Consequently, the same `LocalTime` can produce different text when changing locales. The same locale may also have its data updated between JDK versions.

Example testing multiple locales:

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
    DateTimeFormatter shortFormatter =
            DateTimeFormatter.ofPattern("h:mm B", locale);
    DateTimeFormatter fullFormatter =
            DateTimeFormatter.ofPattern("h:mm BBBB", locale);
    DateTimeFormatter narrowFormatter =
            DateTimeFormatter.ofPattern("h:mm BBBBB", locale);

    System.out.println(locale);
    System.out.println(shortFormatter.format(time));
    System.out.println(fullFormatter.format(time));
    System.out.println(narrowFormatter.format(time));
}
```

The snippet uses the same point in time to isolate differences caused by locale and width. Exact results should be observed on the target JDK; do not deduce Vietnamese translations from English translations.

## 7. Do not hard-code translations or boundaries

Do not manually generate labels like Morning, Afternoon, Evening using fixed hour conditions and treat them as the output of pattern `B`. CLDR provides locale-specific rules; boundaries may not match business conventions or a developer's intuition.

Separate the two responsibilities:

1. `DateTimeFormatter` selects and displays the day period for the user.
2. The domain model determines work shifts, opening hours, on-call schedules, or business rules using separate time intervals.

Similarly, do not store SHORT/FULL/NARROW strings in a database as canonical time data. Store `LocalTime`, `Instant`, or an appropriate temporal type; format into text at display time.

## 8. Designing UI around widths

When selecting a style, evaluate both actual width and comprehensibility:

| UI component | Starting choice | What to check |
| --- | --- | --- |
| Event list | SHORT | Does it overflow lines in verbose locales? |
| Detail page | FULL | Is the text natural and readable? |
| Small calendar grid | NARROW or omit day period | Is the label clear enough without causing confusion? |
| Push notification | FULL or SHORT depending on limits | Is the content clear when truncated? |
| Large clock | SHORT or no day period needed | Do users need a morning/afternoon label? |

Do not guess width based on the number of `B` letters. Render with the locales your product supports, using actual fonts and sizes, then check overflow, wrapping, and readability.

### Accessibility support

If using NARROW in a compact UI:

- Provide the full name in detail context or an accessible name.
- Do not use a single narrow character as the sole indicator for important information.
- Ensure content remains understandable when zoomed or read by a screen reader.
- Check the full string in notifications or descriptions if small labels are unclear.

## 9. Testing the right contract, not length assumptions

Good tests should confirm:

- Each formatter produces non-empty text.
- Patterns share the same locale and time.
- Generated strings can be parsed back if the pattern includes enough hours and minutes.
- The application handles committed locales.
- The UI does not overflow at actual dimensions.

Do not enforce:

- FULL is always longer than SHORT.
- NARROW is always shorter than SHORT.
- All three styles are always different.
- Every locale has distinct morning, afternoon, evening, and night labels.

### JUnit example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodWidthTest {
    @Test
    void allWidthsFormatAndParseTheSameTime() {
        Locale locale = Locale.US;
        LocalTime original = LocalTime.of(15, 30);

        DateTimeFormatter[] formatters = {
                DateTimeFormatter.ofPattern("h:mm B", locale),
                DateTimeFormatter.ofPattern("h:mm BBBB", locale),
                DateTimeFormatter.ofPattern("h:mm BBBBB", locale)
        };

        for (DateTimeFormatter formatter : formatters) {
            String text = formatter.format(original);
            assertFalse(text.isBlank());
            assertEquals(original, LocalTime.parse(text, formatter));
        }
    }
}
```

This test does not assert that the three strings differ or have ordered lengths. It verifies that the display forms can round-trip back to the same hour under the selected locale environment.

### Testing multiple locales

Iterate through product-supported locales and verify that formatters produce content. If UI overflow needs checking, run UI tests or visual tests on representative devices/viewports; Java unit tests cannot measure pixel width of text.

If the product commits to an exact translation, pin the JDK vendor/version and locale provider in the test environment, then manage snapshots as part of the UI contract.

## 10. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| B, BB, and BBB produce the same output | All three select SHORT | This is expected behavior per the pattern rules |
| BBBB is no longer than B | The locale may use the same text for SHORT and FULL | Do not rely on character count; check locale data |
| BBBBB is still a long phrase | The locale lacks a shorter narrow form or falls back to available text | Design flexible UI layouts; do not truncate strings |
| Text changes after upgrading JDK | CLDR/provider data changed | Retest committed locales |
| Day-period label is unexpected | Wrong default locale or locale lacks suitable data | Pass `Locale` explicitly and check target JDK |
| Pattern unsupported on older runtime | B was added in Java 16 | Verify runtime is Java 16 or later |
| NARROW label is confusing | Narrow form lacks context | Provide an accessible name or full text |

## 11. Width selection checklist

| Question | Decision |
| --- | --- |
| Need a compact day-period label? | Try B/BB/BBB |
| Need full, clear text? | Try BBBB |
| Very tight space? | Try BBBBB and check comprehension |
| Which locales are supported? | Test each locale committed by the product |
| Making length assumptions from the count of B? | Remove those assumptions |
| Need identical strings across JDK upgrades? | Pin JDK/provider and manage snapshots |
| Using labels for business logic? | Move logic to separate time rules |
| Storing day-period strings as data? | Store standard temporal types instead |

## 12. Hands-on exercises

### Exercise 1 — Observe the three widths

Format the same `LocalTime` with B, BBBB, and BBBBB using `Locale.US`. Record the actual outputs and explain why the length of each string cannot be assumed in advance.

### Exercise 2 — Compare multiple locales

Iterate through `Locale.US`, `Locale.UK`, `vi-VN`, and `fr-FR`. Compare the three widths and note which locales use the same text for multiple styles.

### Exercise 3 — Use TextStyle

Create three formatters using `DateTimeFormatterBuilder` with SHORT, FULL, and NARROW. Compare them with formatters created from patterns B, BBBB, and BBBBB.

### Exercise 4 — Choose styles for a UI

Design three placements: an event list, a detail page, and a small calendar cell. Choose a style for each placement, test across supported locales, and explain the trade-off between clarity and width.

### Exercise 5 — Write length-independent tests

Write a JUnit test verifying that each style produces text and parses back the same `LocalTime`. Do not assert that strings must differ or increase/decrease in length.

## Official documentation

- [Java SE 16 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — rules for pattern letter B and letter counts.
- [Java SE 16 — DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html) — appendDayPeriodText and TextStyle.
- [Java SE 16 — TextStyle](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/TextStyle.html) — SHORT, FULL, and NARROW.
- [Java SE 25 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html) — confirms pattern B continues to be supported.
- [Unicode CLDR — Dates, Day Periods](https://www.unicode.org/reports/tr35/tr35-dates.html) — day period data and naming styles by locale.

**Guiding principle:** Use B/BB/BBB for SHORT, BBBB for FULL, and BBBBB for NARROW. Choose based on UI goals, verify on real locales, and do not assume string length or content; day-period text is presentation data, not business data.
