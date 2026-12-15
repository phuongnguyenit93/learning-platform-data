# Midnight, noon boundaries, and day periods from locale data

Java 16 added the `B` pattern symbol to `DateTimeFormatter` for formatting flexible locale-based *day periods*. A day period is how a language divides the time of day into intervals such as morning, afternoon, evening, or night; some locales also have dedicated labels for exact midnight or noon.

`B` differs from `a`. `a` only represents the AM/PM half of the day, whereas `B` uses locale data to pick a label suited to the local time. The boundaries between intervals are not a fixed set of hours applied across all languages. Therefore, let the locale decide the display text and test times near boundaries across the locales your application supports.

## 1. What is a day period?

A day can be expressed as multiple time intervals in natural language. For example, a UI can display "morning", "afternoon", "evening", or "night". Some languages have special terms for exactly 12:00 noon or 12:00 midnight.

These intervals are not just a split of the day into two halves:

- AM/PM splits the day into two parts following 12-hour clock conventions.
- Day periods can divide the day into multiple uniquely named intervals.
- Interval names and boundaries depend on locale data.
- Some locales have dedicated labels for specific points such as noon or midnight; others may use a broader interval label.

For instance, the same time may be expressed as morning in one locale and phrased differently in another. Applications should not assume that "morning" always starts at 06:00 or "evening" always starts at 18:00.

## 2. Distinguishing a and B in DateTimeFormatter

The two symbols serve different purposes:

| Symbol | Meaning | Example display forms |
|---|---|---|
| `a` | AM/PM half of the day | AM, PM, or localized equivalent |
| `B` | Flexible day period by locale | Morning, afternoon, evening, night, noon, or midnight if locale data has that label |

Example formatting the same time in two ways:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalTime time = LocalTime.of(13, 30);

DateTimeFormatter amPmFormatter =
    DateTimeFormatter.ofPattern("h:mm a", Locale.US);

DateTimeFormatter dayPeriodFormatter =
    DateTimeFormatter.ofPattern("h:mm B", Locale.US);

System.out.println(amPmFormatter.format(time));
System.out.println(dayPeriodFormatter.format(time));
```

The first formatter displays the 12-hour clock time with AM/PM. The second uses a day period matching locale data. The specific text is supplied by the locale provider and should not be hard-coded in English or Vietnamese into business logic.

`B` can be used standalone if only the day-period label is needed:

```java
DateTimeFormatter periodOnly =
    DateTimeFormatter.ofPattern("B", Locale.forLanguageTag("vi-VN"));

String label = periodOnly.format(LocalTime.of(15, 0));
```

## 3. B is a pattern symbol supported since Java 16

The `B` symbol was introduced in Java 16 for `DateTimeFormatter` date-time patterns. It is a standard date-time formatting API, not a preview feature.

It can be used with `DateTimeFormatter.ofPattern`:

```java
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter =
    DateTimeFormatter.ofPattern("h:mm B", Locale.forLanguageTag("vi-VN"));
```

Or placed inside `DateTimeFormatterBuilder`:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.Locale;

DateTimeFormatter formatter = new DateTimeFormatterBuilder()
    .appendPattern("h:mm B")
    .toFormatter(Locale.forLanguageTag("vi-VN"));
```

`DateTimeFormatter` is immutable and thread-safe, so a formatter can be created and shared across multiple formatting calls. Attaching the locale to the formatter ensures results do not implicitly depend on the host machine's default locale.

If the application targets JDK 16 or later, `B` can be used directly. If it must run on a JDK older than Java 16, patterns containing `B` are not supported; choose a pattern compatible with the target runtime version.

## 4. Locale determines day-period labels

Day periods are linguistic and cultural data. The same hour can have different names across locales. Locale data also determines phrasing and which intervals are distinguished.

Pass the locale explicitly:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

List<Locale> locales = List.of(
    Locale.US,
    Locale.UK,
    Locale.forLanguageTag("vi-VN")
);

List<LocalTime> samples = List.of(
    LocalTime.of(7, 0),
    LocalTime.NOON,
    LocalTime.of(15, 0),
    LocalTime.of(20, 0),
    LocalTime.MIDNIGHT
);

for (Locale locale : locales) {
    DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("h:mm B", locale);

    System.out.println("Locale: " + locale.toLanguageTag());

    for (LocalTime time : samples) {
        System.out.printf("%s -> %s%n", time, formatter.format(time));
    }
}
```

This snippet prints how each locale expresses the same points in time. Run it on the target JDK to inspect that runtime's actual locale data.

Do not assume the `vi-VN` locale always returns the exact same string across all JDK builds. CLDR data and locale providers can be updated across JDK versions. If the output is UI content, recheck it when upgrading the runtime.

## 5. Midnight and noon boundaries

Midnight and noon are points in time that often cause confusion when formatting times:

- `LocalTime.MIDNIGHT` is 00:00, the start of the day on the local clock.
- `LocalTime.NOON` is 12:00, midday on the local clock.
- 23:59 belongs to the previous day; 00:00 is already the next day.
- 11:59 is before noon; 12:00 is exact noon; 12:01 is after noon.

Pattern `B` can display a dedicated label for exact midnight or noon if locale data has corresponding rules. Not every locale must have dedicated labels, so the output may be a broader day-period name.

Example checking times immediately before, at, and immediately after both marks:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

DateTimeFormatter formatter =
    DateTimeFormatter.ofPattern("HH:mm | h:mm B", Locale.US);

List<LocalTime> boundaryTimes = List.of(
    LocalTime.of(23, 59),
    LocalTime.MIDNIGHT,
    LocalTime.of(0, 1),
    LocalTime.of(11, 59),
    LocalTime.NOON,
    LocalTime.of(12, 1)
);

for (LocalTime time : boundaryTimes) {
    System.out.println(formatter.format(time));
}
```

These times are points to test, not a claim that every locale switches labels at those exact hours. In particular, do not take one locale's rules and apply them to all users.

## 6. Boundaries of morning, afternoon, evening, and night intervals

Besides midnight and noon, a locale can divide the day into smaller periods. Common examples are morning, afternoon, evening, and night. Some locales further distinguish periods such as early morning or late afternoon.

There is no universal hour table mapping:

- Morning = 06:00–11:59.
- Afternoon = 12:00–17:59.
- Evening = 18:00–21:59.
- Night = 22:00–05:59.

That could only be an application's own convention if defined by the business domain; it is not a general contract of `DateTimeFormatter`. When using `B`, boundaries come from the formatter's locale data.

If an application needs to determine whether an event falls into a specific work shift, on-call shift, or business window, define those intervals with separate business rules. Do not use day-period text as a substitute for classification logic.

## 7. Observing the labels a locale actually uses

You can format every minute of the day with a pattern containing only `B` to observe when the displayed label changes:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

Locale locale = Locale.forLanguageTag("vi-VN");
DateTimeFormatter periodFormatter =
    DateTimeFormatter.ofPattern("B", locale);

String previousLabel = null;

for (int minute = 0; minute < 24 * 60; minute++) {
    LocalTime time = LocalTime.of(minute / 60, minute % 60);
    String label = periodFormatter.format(time);

    if (!Objects.equals(previousLabel, label)) {
        System.out.printf("%s -> %s%n", time, label);
        previousLabel = label;
    }
}
```

The snippet scans at one-minute resolution and prints whenever the displayed label changes. This is a way to inspect formatter behavior for a locale on the current JDK.

The output only shows the times where the formatted string changes at the chosen resolution. It is not an official API for querying all CLDR rules, nor does it prove internal boundaries if two periods share the same display label. If business logic requires exact boundaries, define them in the business model rather than inferring them from formatted strings.

You can repeat this across other locales to compare:

```java
for (Locale locale : List.of(
        Locale.US,
        Locale.UK,
        Locale.forLanguageTag("vi-VN"))) {
    DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("B", locale);

    System.out.println("Locale: " + locale.toLanguageTag());

    String previous = null;

    for (int minute = 0; minute < 24 * 60; minute++) {
        LocalTime time = LocalTime.of(minute / 60, minute % 60);
        String current = formatter.format(time);

        if (!Objects.equals(previous, current)) {
            System.out.printf("%s -> %s%n", time, current);
            previous = current;
        }
    }
}
```

The second snippet reuses the imports `java.util.List`, `java.util.Locale`, `java.time.LocalTime`, `java.time.format.DateTimeFormatter`, and `java.util.Objects` from the previous example.

## 8. Distinguishing local time from Instant and time zones

The day period is chosen based on the local time seen by the formatter. An `Instant` is merely a point on the UTC timeline; it does not contain a time zone or local hour on its own.

When formatting an event from an `Instant`, convert it to the target time zone first:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Instant event = Instant.parse("2026-11-27T17:30:00Z");

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime localEvent = event.atZone(zone);

DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("EEE, d MMM uuuu, h:mm B", Locale.forLanguageTag("vi-VN"));

System.out.println(formatter.format(localEvent));
```

The same `Instant` can belong to different day periods in two time zones because the wall-clock time differs. For example, a morning time in one region may still be night in another.

Therefore:

- Choose the right `ZoneId` for the viewer or event location.
- Convert `Instant` to `ZonedDateTime` before formatting.
- Use a locale matching the display language.
- Do not use the default system time if the application has an explicit business time zone.

`LocalTime` only contains hour and minute/second, with no date or time zone. It is suitable for formatting an already-determined local time; it lacks sufficient information to identify a global instant.

## 9. Using B in complete date-time patterns

`B` can be combined with other date, time, and time-zone components:

```java
import java.time.ZonedDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

ZonedDateTime appointment = ZonedDateTime.of(
    2026, 11, 27,
    15, 30, 0, 0,
    ZoneId.of("Asia/Ho_Chi_Minh")
);

DateTimeFormatter formatter = DateTimeFormatter.ofPattern(
    "EEEE, d MMMM uuuu 'lúc' h:mm B",
    Locale.forLanguageTag("vi-VN")
);

String displayText = formatter.format(appointment);
```

This pattern combines:

- `EEEE`: full weekday name by locale.
- `d MMMM uuuu`: day, month name, and year.
- `'lúc'`: literal text enclosed in single quotes.
- `h:mm`: 12-hour clock hour and minute.
- `B`: day period by locale.

`HH:mm` can be used if the UI requires a 24-hour clock. In that case `B` can add linguistic context, though showing both 24-hour time and a day period may be redundant depending on the design.

## 10. B does not replace numeric time data

`B` generates presentation text; it does not alter the point in time and is not a data type for storage.

Example:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalTime appointmentTime = LocalTime.of(15, 30);

DateTimeFormatter numericFormatter =
    DateTimeFormatter.ofPattern("HH:mm", Locale.ROOT);

DateTimeFormatter displayFormatter =
    DateTimeFormatter.ofPattern("h:mm B", Locale.forLanguageTag("vi-VN"));

String canonicalTime = numericFormatter.format(appointmentTime);
String displayTime = displayFormatter.format(appointmentTime);
```

`canonicalTime` is a numeric hour representation usable in a protocol or exchange format if the data contract specifies so. `displayTime` is for the user interface.

Do not store strings like "in the afternoon" or "buổi chiều" as representations of an exact time. A day period covers a time span and does not uniquely identify hour and minute.

## 11. Parsing and round-trip

Formatting and parsing back are two different needs. Day-period strings depend on the locale and may represent a range rather than a single instant.

If exact times must be accepted from users, require numeric hour components and use a formatter with an explicit locale. For example, the `h:mm a` pattern contains hour, minute, and AM/PM:

```java
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

Locale locale = Locale.US;

DateTimeFormatter inputFormatter = DateTimeFormatter
    .ofPattern("h:mm a", locale)
    .withResolverStyle(ResolverStyle.STRICT);

LocalTime parsedTime = LocalTime.parse("3:30 PM", inputFormatter);
```

`B` can participate in parsing using the JDK's locale data, but you should not assume every day-period label can uniquely recover a `LocalTime`. If the application accepts strings containing `B`, test actual parsing cases on each supported locale and JDK, including exact midnight, noon, and day intervals.

For stored data or APIs, prefer numeric formats with explicit contracts such as 24-hour time, ISO date-time, or zoned timestamps. Use day periods for localized presentation.

## 12. Testing boundaries by locale

Do not test only a mid-afternoon time. Check times near boundaries and across the locales actually supported by the application.

A basic boundary test set:

```java
import java.time.LocalTime;
import java.util.List;

List<LocalTime> boundaryCases = List.of(
    LocalTime.of(0, 0),
    LocalTime.of(0, 1),
    LocalTime.of(5, 59),
    LocalTime.of(6, 0),
    LocalTime.of(11, 59),
    LocalTime.of(12, 0),
    LocalTime.of(12, 1),
    LocalTime.of(17, 59),
    LocalTime.of(18, 0),
    LocalTime.of(23, 59)
);
```

The times 06:00 and 18:00 here are sample points for inspection, not standard boundaries for all locales.

In tests:

1. Create a formatter with a specific locale.
2. Format all times in the test set.
3. Observe labels on both sides of midnight and noon.
4. Check other periods according to the locales your product supports.
5. Re-run after upgrading the JDK because locale data may be updated.

Avoid testing by asserting a fixed English string across all locales. If UI snapshot testing is used, tie snapshots to a defined locale and JDK environment. If the goal is testing business logic, test numeric temporal data and separate domain rules rather than relying on localized labels.

## 13. Common errors

**Using `a` when a flexible day period is needed.** `a` only represents AM/PM. Use `B` when you want locale-based day-period labels.

**Assuming every locale shares the same morning and afternoon boundaries.** Intervals come from locale data; do not hard-code shared start/end hours for all languages.

**Assuming 12:00 always displays with a noon label.** A locale may have a dedicated label or use a broader period name. Check output on the target locale.

**Assuming 00:00 always displays with a midnight label.** Like noon, a dedicated label depends on locale data.

**Using day-period strings to classify work shifts.** Display labels are presentation data. Use separate business rules for shifts, opening hours, or SLAs.

**Formatting an Instant without choosing a time zone.** Day periods need local time. Convert `Instant` to the appropriate `ZoneId` before formatting.

**Using the implicit default locale.** Output can change depending on the machine environment. Pass `Locale` explicitly to the formatter.

**Storing day-period labels as canonical time data.** Labels do not represent a unique point in time and can change by locale or data version.

**Assuming formatting and parsing back always recovers the exact time.** A day period may represent a span; use numeric hours when exact round-trip is required.

**Testing only the middle of an interval.** Bugs often appear near midnight, noon, or label transitions. Test times immediately before, at, and after points of interest.

## 14. Takeaways

- `B` is the flexible day-period symbol introduced in Java 16.
- `a` represents AM/PM; `B` represents locale-based day-period labels.
- The locale provider determines the text and which day intervals are expressed.
- Morning, afternoon, evening, and night boundaries are not a universal set of hours.
- Midnight is `LocalTime.MIDNIGHT`; noon is `LocalTime.NOON`, though dedicated labels depend on the locale.
- Use `DateTimeFormatter.ofPattern("h:mm B", locale)` to format day periods.
- Convert `Instant` to local time zone before formatting.
- Do not use `B` labels as canonical data or business classification logic.
- When exact parsing is needed, keep numeric hour components and test round-trip by locale.
- Test times near boundaries and re-run after JDK upgrades.

`DateTimeFormatter` with the `B` symbol helps UIs express times more naturally by locale. Once you understand that day-period boundaries and labels come from linguistic data, applications can handle midnight, noon, and day intervals properly without imposing a single hour-splitting schedule on every user.
