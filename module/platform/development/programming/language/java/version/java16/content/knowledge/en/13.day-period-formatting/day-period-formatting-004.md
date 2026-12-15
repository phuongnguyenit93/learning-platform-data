# Formatting LocalTime with an explicit locale

> **Chapter:** Day period formatting  
> **Scope:** Using `DateTimeFormatter` to present `LocalTime` according to the user's selected locale. This lesson distinguishes localized-style formatters from custom patterns, how to choose `FormatStyle`, and the limitations when data has only a time without a date or time zone.

## Learning objectives

After this lesson, you can:

1. Explain why an explicit `Locale` must be passed when formatting times.
2. Create formatters using `ofLocalizedTime()` and `withLocale()`.
3. Choose a `FormatStyle` suited to the UI's space and level of detail.
4. Use `ofPattern()` when the product requires a specific display layout.
5. Distinguish `Locale` from `ZoneId` and understand the limits of `LocalTime`.
6. Write stable format/parse tests for multiple locales.

## 1. Why must a locale be chosen explicitly?

`LocalTime` stores hours, minutes, seconds, and nanoseconds. By itself, it contains no language, region, or presentation style. The same value `15:30` can be displayed under various conventions:

- A UI using a 24-hour clock may display `15:30`.
- A UI using a 12-hour clock may display `3:30 PM`.
- A locale may add a day period such as afternoon.
- Separators, component order, and text may vary by locale.

If an application lets the formatter pick up the machine's default locale automatically, results can depend on the server, container, or user machine configuration. This makes testing difficult and can create an inconsistent UI.

For multilingual applications, obtain the locale from user preferences or UI configuration, then pass that locale to the formatter. Do not change the JVM-wide default locale just to format for a single request.

## 2. What is Locale and how do you choose it?

`Locale` describes a language and can include a region, script, or variant. Java supports creating locales from BCP 47 language tags.

Example:

```java
import java.util.Locale;

Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale englishUS = Locale.US;
Locale englishUK = Locale.UK;
Locale french = Locale.forLanguageTag("fr-FR");
```

These locales represent language/region choices. They do not automatically determine a time zone. For instance, `vi-VN` does not require the time to be in `Asia/Ho_Chi_Minh`; a Vietnamese-speaking user may be in a different time zone.

You should:

- Use language tags supported by the product.
- Keep the user's locale selection in profile configuration or the request.
- Have a well-defined fallback locale when input is missing or invalid.
- Test each locale that the product commits to supporting.

Avoid constructing locales via non-standard string concatenation or inferring language from a time zone.

## 3. Using ofLocalizedTime with an explicit locale

`DateTimeFormatter.ofLocalizedTime(FormatStyle)` creates a formatter based on the locale's time conventions. A formatter created directly uses the default FORMAT locale; you can select a locale explicitly with `withLocale(Locale)`.

Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

LocalTime meetingTime = LocalTime.of(15, 30);

DateTimeFormatter vietnameseTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(Locale.forLanguageTag("vi-VN"));

DateTimeFormatter usTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(Locale.US);

System.out.println(vietnameseTime.format(meetingTime));
System.out.println(usTime.format(meetingTime));
```

Both formatters receive the same `LocalTime`, yet the display can differ because each locale applies its own conventions. This illustrative example does not assert a fixed output string across all JDK builds.

### Why use withLocale?

- Makes explicit which locale the UI intends to use.
- Avoids depending on the process's default locale.
- Uses the same formatter for all requests sharing a locale.
- Makes it easy to write per-locale tests without changing JVM-wide configuration.

`DateTimeFormatter` is immutable and thread-safe. After creating a formatter with the required locale and style, it can be reused across threads.

## 4. Choosing an appropriate FormatStyle

`FormatStyle` has four levels:

| Style | Level of detail | Common use |
| --- | --- | --- |
| `SHORT` | Concise, usually only hour and minute | Lists, calendars, small labels |
| `MEDIUM` | Usually includes seconds | Screens needing higher precision |
| `LONG` | May include time zone information | Display contexts with a time zone |
| `FULL` | Most detailed, usually includes time zone name | Full prose when time zone context exists |

Example creating the formatters:

```java
Locale locale = Locale.US;

DateTimeFormatter shortTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(locale);
DateTimeFormatter mediumTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.MEDIUM)
                .withLocale(locale);
DateTimeFormatter longTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.LONG)
                .withLocale(locale);
DateTimeFormatter fullTime =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.FULL)
                .withLocale(locale);
```

Not every style suits every temporal type. `LONG` and `FULL` typically require time zone information. If a formatter is applied to a `LocalTime` without a zone, formatting may throw `UnsupportedTemporalTypeException` depending on the locale pattern looked up.

With `LocalTime`, you should usually start with `SHORT` or `MEDIUM`. If `LONG`/`FULL` with a time zone name is required, format a value with time zone context such as `ZonedDateTime`, or attach a zone to the formatter when input data and business semantics allow.

### Style is not a fixed pattern

`SHORT` does not mean every locale uses `h:mm a`; some locales use a 24-hour clock, others use a 12-hour clock. `MEDIUM`, `LONG`, and `FULL` also have varying structures.

Formatters look up localized patterns lazily by locale. Therefore, you should not treat `toString()` or a specific pattern string of a formatter as an output contract across all locales.

## 5. Using custom patterns when layout control is needed

If the product requires a specific structure, use `DateTimeFormatter.ofPattern(pattern, locale)`.

Example using a 24-hour clock:

```java
DateTimeFormatter twentyFourHour =
        DateTimeFormatter.ofPattern("HH:mm", Locale.forLanguageTag("vi-VN"));

System.out.println(twentyFourHour.format(LocalTime.of(15, 30)));
```

Example using a 12-hour clock with AM/PM:

```java
DateTimeFormatter twelveHour =
        DateTimeFormatter.ofPattern("h:mm a", Locale.US);

System.out.println(twelveHour.format(LocalTime.of(15, 30)));
```

Example using day periods from Java 16:

```java
DateTimeFormatter dayPeriod =
        DateTimeFormatter.ofPattern(
                "h:mm B",
                Locale.forLanguageTag("vi-VN")
        );

System.out.println(dayPeriod.format(LocalTime.of(15, 30)));
```

Pattern `B` uses locale-based day-period data. Translations and day-period boundaries are not constants defined by the application.

### Comparing the two ways to create a formatter

| Need | Suitable approach |
| --- | --- |
| Want to follow all time conventions of a locale | `ofLocalizedTime(style).withLocale(locale)` |
| Need to always display 24-hour time `HH:mm` | `ofPattern("HH:mm", locale)` |
| Need AM/PM | `ofPattern("h:mm a", locale)` |
| Need flexible day periods | `ofPattern("h:mm B", locale)` |
| Need a structure with multiple optional parts | `DateTimeFormatterBuilder` |

Choose localized style when the UI should follow locale conventions. Choose an explicit pattern when the product has a specific layout requirement and clearly defined display semantics.

## 6. LocalTime does not contain a date or time zone

`LocalTime` only describes a wall-clock time. It does not indicate:

- The specific date on which that time occurs.
- A time zone or UTC offset.
- An absolute point on the timeline.
- Daylight Saving Time (DST) rules for a region.

Therefore, `LocalTime` alone cannot determine when an event occurs globally. This type fits recurring daily opening hours, shift start times, or a time of day not yet bound to a date/time zone.

### Getting the current time in a specific time zone

If you need the wall-clock time in a region, pass an explicit `ZoneId`:

```java
import java.time.LocalTime;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalTime localTime = LocalTime.now(zone);
```

`LocalTime.now()` with no arguments uses the system's default time zone. When the result needs to represent a specific user or location, pass the zone explicitly.

### Formatting an event with an Instant

If the source data is an `Instant`, convert it to the user's time zone before formatting:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Instant eventTime = Instant.parse("2026-11-27T08:30:00Z");
ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
Locale userLocale = Locale.forLanguageTag("vi-VN");

ZonedDateTime localEvent = eventTime.atZone(userZone);

DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.FULL)
                .withLocale(userLocale);

System.out.println(formatter.format(localEvent));
```

Here `ZonedDateTime` supplies the time zone information that the `FULL` style usually requires. The same `Instant` can be displayed as different times and day periods in different zones.

If you only have a `LocalTime`, do not arbitrarily attach a zone to turn it into an absolute event without a date and DST handling rules. Clarify whether the business domain needs a recurring local time or a specific instant.

## 7. Distinguishing locale and zone

`Locale` determines language, text conventions, and day-period wording. `ZoneId` determines the local time corresponding to an instant.

| Component | Example | Effect |
| --- | --- | --- |
| Locale | `vi-VN`, `en-US`, `fr-FR` | Spelling, time labels, day periods |
| ZoneId | `Asia/Ho_Chi_Minh`, `Europe/Paris` | Converts an instant into local time |
| LocalTime | `15:30` | Wall-clock time only, contains no locale/zone |
| Instant | `2026-11-27T08:30:00Z` | An absolute point in time |

For example, a user may choose the `vi-VN` locale while located in Paris. In that case, the application uses the Vietnamese locale for presentation and `Europe/Paris` to determine local time. Do not infer the zone from the locale.

## 8. Parsing LocalTime with the matching locale

A formatter used for display can also be used to parse strings. Use the same locale and the same pattern style that generated the string.

Localized style example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale locale = Locale.US;
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(locale);

String text = formatter.format(LocalTime.of(15, 30));
LocalTime parsed = LocalTime.parse(text, formatter);

System.out.println(parsed);
```

With localized styles, text structure depends on the locale. Do not parse a formatted string using a formatter with a different locale and expect the result to always be right.

### Precision during round-trip

Round-trip parsing only recovers fields represented by the pattern. If `SHORT` contains only hours and minutes, the original seconds and nanoseconds are not preserved.

Example:

- Original value: `15:30:45`.
- Pattern displaying only hours/minutes: text does not contain `45` seconds.
- Parsing back: the result cannot recover the lost seconds.

If seconds must be preserved, choose a style or pattern that includes the seconds field, then verify on the target locale. If full precision must be preserved for storage or exchange, use a machine format such as `ISO_LOCAL_TIME`.

### Parsing with an explicit pattern

When the pattern is controlled by the application, pass the locale when creating the formatter as well:

```java
DateTimeFormatter parser =
        DateTimeFormatter.ofPattern("h:mm B", Locale.US);

LocalTime parsed =
        LocalTime.parse("3:30 in the afternoon", parser);
```

The day-period text must match the parser's locale data. For user-entered input, define the resolver style and handle `DateTimeParseException` to provide clear error feedback.

## 9. Using ISO_LOCAL_TIME for machine data

Localized styles serve display purposes. When stable data exchange between systems is needed, prefer ISO formats over locale-translated strings.

Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;

LocalTime time = LocalTime.of(15, 30, 45, 123_000_000);

String wireValue = DateTimeFormatter.ISO_LOCAL_TIME.format(time);
LocalTime restored = LocalTime.parse(
        wireValue,
        DateTimeFormatter.ISO_LOCAL_TIME
);
```

ISO local time can include seconds and fractional seconds when needed. It does not carry a time zone or offset; if the data represents an absolute instant, use `Instant`/ISO instant or an appropriate offset format.

Do not store strings like `3:30 in the afternoon` as timestamps in a database or message queue. Such strings depend on the locale and do not identify a unique point in time without a date/zone.

## 10. Stable testing with Locale and Clock

Tests should choose an explicit locale and control the input time. Avoid using `LocalTime.now()` directly in assertions because the result changes depending on when the test runs.

### Format/parse testing with localized styles

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class LocalTimeLocaleTest {
    @Test
    void formatsAndParsesUsingTheSelectedLocale() {
        Locale locale = Locale.US;
        LocalTime original = LocalTime.of(15, 30);
        DateTimeFormatter formatter =
                DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                        .withLocale(locale);

        String text = formatter.format(original);
        LocalTime parsed = LocalTime.parse(text, formatter);

        assertFalse(text.isBlank());
        assertEquals(original, parsed);
    }
}
```

The test uses a value without seconds because `SHORT` typically displays only hours and minutes. Do not assert a fixed output string if the product does not commit to exact separators, AM/PM, or translations.

### Testing the current time with a fixed Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-27T08:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh")
);

LocalTime stableTime = LocalTime.now(fixedClock);
```

`Clock.fixed()` ensures tests yield the same result on every run. When testing schedules or zoned times, inject `Clock` into business classes instead of reading the system clock directly.

### Locale matrix to test

| Test group | What to verify |
| --- | --- |
| Primary product locale | Formatter produces text and parses according to contract |
| 12-hour clock locale | AM/PM or day period is displayed appropriately |
| 24-hour clock locale | No unintended AM/PM marker appears |
| Other language locales | Non-empty text, no parse errors |
| Locales after JDK upgrade | Snapshots or UI results are reviewed |

Not all locales are required to produce the same clock format. That very difference is why per-locale testing is necessary.

## 11. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Output differs between dev machine and production | Formatter uses different default FORMAT locales | Call `withLocale(locale)` or `ofPattern(pattern, locale)` |
| Calling `withLocale()` does not change output | Return value of the new formatter was not reassigned | Use the new formatter returned by `withLocale()` |
| `UnsupportedTemporalTypeException` when formatting | Localized pattern requires a field missing from `LocalTime`, usually zone | Use an appropriate style or format `ZonedDateTime` |
| Parsing fails on a string received elsewhere | String was created with a different locale/style | Exchange standardized data or pass the right locale/pattern |
| Round-trip loses seconds | `SHORT` pattern does not include seconds | Choose a pattern with seconds or keep ISO data |
| Time displays in the wrong region | Used machine default zone instead of user's zone | Convert `Instant` with `atZone(userZone)` |
| Tests fail intermittently | Used `LocalTime.now()` and asserted exact results | Use `Clock.fixed()` or fixed input times |
| Displayed string changes after upgrading JDK | Locale/CLDR data or JDK vendor was updated | Retest locales and update snapshots intentionally |

### Do not change the JVM-wide default locale

Do not use `Locale.setDefault()` to format for a single user. It is a process-wide setting; in a server handling multiple requests, one request can affect others.

Instead, pass the locale per formatter:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(userLocale);
```

Also cache formatters by locale if reuse is needed. There is no need to create a new formatter for every format call if the locale and style are fixed.

## 12. Formatter selection workflow

```mermaid
flowchart TD
    A["Have a LocalTime to display"] --> B["Determine user's locale"]
    B --> C{"Follow locale conventions?"}
    C -->|Yes| D["ofLocalizedTime(style).withLocale(locale)"]
    C -->|No, need fixed layout| E["ofPattern(pattern, locale)"]
    D --> F{"Could style need a zone?"}
    F -->|SHORT / MEDIUM| G["Format LocalTime and test"]
    F -->|LONG / FULL| H["Provide ZoneId via ZonedDateTime or formatter"]
    E --> I["Check pattern and temporal fields"]
    G --> J["Test format/parse with target locale"]
    H --> J
    I --> J
    J --> K["Use ISO for data exchange"]
```

Follow in order:

1. Determine whether the data is a recurring local time (`LocalTime`) or an absolute instant (`Instant`).
2. Select the locale from the profile or request.
3. Choose a localized style if you want to follow the locale's conventions.
4. Choose an explicit pattern if the product needs a specific layout.
5. Determine whether the style/pattern requires a zone or date field.
6. Test format/parse and field precision.
7. Use an ISO format or appropriate temporal type when exchanging/storing data.

## 13. Pre-release checklist

| Item | Question to confirm |
| --- | --- |
| Locale | Is the locale taken from the user or the server default? |
| Formatter | Are `withLocale()` or locale-taking overloads used? |
| Style | Are `SHORT`, `MEDIUM`, `LONG`, `FULL` appropriate for the temporal data? |
| Zone | If the style needs a zone, is an appropriate zone provided? |
| LocalTime | Is the data truly local time only, or does it need a date and zone? |
| Pattern | Do hour/minute/AM-PM/day-period symbols match the goal? |
| Parse | Does the parser use the right locale and resolver style? |
| Precision | Does the pattern retain enough seconds/nanoseconds needed by business logic? |
| Test | Do tests use fixed data and cover product-supported locales? |
| Wire format | Does exchanged data use ISO/temporal types rather than localized strings? |

## 14. Hands-on exercises

### Exercise 1 — Compare localized time

Create a `SHORT` formatter for `Locale.US` and `vi-VN`. Format the same `LocalTime` and note differences in 12/24-hour clocks.

### Exercise 2 — Compare styles

Try `SHORT`, `MEDIUM`, `LONG`, and `FULL` on a `ZonedDateTime` value. Observe the level of detail and zone information. Then try `LocalTime` to identify which styles require additional information.

### Exercise 3 — Fixed patterns

Create `HH:mm` and `h:mm a` formatters with an explicit locale. Choose the suitable style for a specific UI and explain why.

### Exercise 4 — Day periods

Create an `h:mm B` formatter with two different locales. Format an afternoon hour and explain why translations or boundaries should not be hard-coded.

### Exercise 5 — Clock tests

Use `Clock.fixed()` to create a repeatable `LocalTime` in tests. Write format/parse tests and verify independence from the system clock.

### Exercise 6 — Data exchange

Format a `LocalTime` using a localized style and `ISO_LOCAL_TIME`. Explain why the localized string suits the UI while ISO is better suited for machine data.

## Official documentation

- [Java SE 16 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/DateTimeFormatter.html) — `ofLocalizedTime`, `ofPattern`, `withLocale`, and locale-based formatters.
- [Java SE 16 — `FormatStyle`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/format/FormatStyle.html) — the four levels `FULL`, `LONG`, `MEDIUM`, `SHORT`.
- [Java SE 16 — `LocalTime`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/LocalTime.html) — local time data range and supported fields.
- [Java SE 16 — `Clock`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/time/Clock.html) — replaceable clock for testing time.
- [Java SE 25 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html) — confirms locale formatting APIs remain supported in modern JDKs.
- [Unicode CLDR — Dates and Times](https://www.unicode.org/reports/tr35/tr35-dates.html) — date/time formatting conventions and locale data.

**Guiding principle:** Choose an explicit locale for each formatter, use localized styles when you want to follow local conventions, and fixed patterns when the product requires a deterministic layout. Keep `Locale` and `ZoneId` separate, understand `LocalTime` limitations, test with fixed times, and use ISO for data exchange.
