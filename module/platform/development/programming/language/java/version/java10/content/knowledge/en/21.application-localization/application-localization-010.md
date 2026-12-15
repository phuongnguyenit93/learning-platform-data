# Java 10 — Do not equate `Locale` with the process default time zone

## 1. Lesson objectives

In multilingual applications, two configuration settings often appear side by side: **`Locale`** and **time zone**. Both may be inferred from operating system settings when the JVM starts, yet **they are not the same concept** and **have no automatic synchronization relationship**.

For example, a Vietnamese reader in New York may choose:

- `Locale.forLanguageTag("vi-VN")` to view month names, numbers, and messages using Vietnamese conventions;
- `ZoneId.of("America/New_York")` to view events in New York local time;
- While the application server runs with `ZoneId.systemDefault()` set to `UTC`.

There is no contradiction: presentation language/conventions and the event's time region are **separate configuration axes**. Changing `Locale` does not change the JVM's time zone; changing the JVM's time zone does not change the user's language.

After this lesson, you will be able to:

1. Distinguish `Locale`, `Locale.Category.FORMAT`/`DISPLAY`, `ZoneId`, `TimeZone`, and `Instant`.
2. Understand how `Locale.getDefault(...)` differs from `ZoneId.systemDefault()` and `TimeZone.getDefault()`.
3. Render an `Instant` across multiple time zones **without modifying the underlying point in time**.
4. Use `DateTimeFormatter` with **explicit `Locale` and `ZoneId`**.
5. Avoid mutating JVM-wide settings with `Locale.setDefault`/`TimeZone.setDefault` when handling multi-user requests.
6. Understand the Java 10 scenario: the Unicode locale key `tz` and `DateTimeFormatter.localizedBy(Locale)`, without confusing it with changing the process-wide time zone.
7. Handle Daylight Saving Time (DST), non-existent local times, and ambiguous repeated local times in `LocalDateTime`.
8. Write tests independent of the developer machine's or CI runner's default time zone and locale.

**Knowledge scope:** uses APIs still appropriate in modern Java, prioritizing `java.time` for time handling. `java.util.TimeZone` is mentioned because it remains the official bridge for the **JVM's default time zone** and interacts with `ZoneId.systemDefault()`, not to encourage designing new applications around legacy `Date`/`Calendar`.

## 2. Quick comparison table

| Concept / API | What does it represent? | Example | Does it auto-change the JVM time zone? |
|---|---|---|---|
| `Locale` | Language and internationalization conventions for display/parsing | `vi-VN`, `en-US`, `fr-FR` | **No** |
| `Locale.Category.FORMAT` | Default Locale for formatting dates, numbers, currencies, etc., in category-aware APIs | `Locale.FRANCE` | **No** |
| `Locale.Category.DISPLAY` | Default Locale for display names/labels of locale metadata in relevant APIs | `Locale.JAPAN` | **No** |
| `ZoneId` | Time-zone identity and offset transition rules over time | `Asia/Tokyo`, `Europe/Paris` | **No**, when merely created via `ZoneId.of` |
| `ZoneOffset` | A fixed offset from UTC | `+07:00` | **No** |
| `TimeZone` | Timezone API in `java.util`, able to get/set the JVM default | `TimeZone.getDefault()` | Only `setDefault(...)` alters the default |
| `ZoneId.systemDefault()` | Queries the JVM's default time zone **at call time** | `UTC` on a server configured for UTC | It is a read, **does not** mutate |
| `Instant` | An absolute point on the UTC timeline | `2024-01-15T12:00:00Z` | Contains neither Locale nor time zone |
| `LocalDateTime` | "Wall-clock" date + time, **without zone or offset** | `2024-01-15T21:00` | Insufficient to determine a unique `Instant` |
| `ZonedDateTime` | Date/time with `ZoneId` and offset rules | `2024-01-15T21:00+09:00[Asia/Tokyo]` | Does not alter the default |
| `DateTimeFormatter` | Rules for converting temporal data to text and back | `ofPattern(...).withLocale(...).withZone(...)` | Does not alter the default |

**One-sentence rule:** `Locale` governs **how to present**; `ZoneId` governs **what local clock time corresponds** to a point in time; `Instant` governs **which point in time it is**.

### 2.1. Same country/region does not mean same time zone

`Locale.US` does not by itself specify `America/New_York` or `America/Los_Angeles`. The United States spans multiple time zones; many other regions do as well. Conversely, `Locale.forLanguageTag("vi-VN")` does not force you to render every event in Vietnam time.

**Never map `locale.getCountry()` directly to a single `ZoneId`** unless your business domain maintains explicit region-to-timezone configuration that handles multi-zone countries. When users select a time zone, store the IANA/region ID separately.

## 3. Two completely different "defaults"

### 3.1. `Locale.getDefault()` and categories

`java.util.Locale` provides:

```java
Locale current = Locale.getDefault();
Locale formatLocale =
        Locale.getDefault(Locale.Category.FORMAT);
Locale displayLocale =
        Locale.getDefault(Locale.Category.DISPLAY);
```

This is a **code snippet inside a method**, requiring `import java.util.Locale`.

- `Locale.getDefault()` returns the JVM's general default locale.
- `Locale.Category.FORMAT` is used when APIs select a locale for formatting local values (numbers, dates, money, etc.).
- `Locale.Category.DISPLAY` applies to certain display names and UI labels.
- These categories **can differ from one another**.
- Which default locale applies depends on each API and how it uses categories.

Default locales may be initialized from OS environment/system properties at startup. Never infer a time zone simply from knowing `Locale.getDefault()`.

### 3.2. `TimeZone.getDefault()` and `ZoneId.systemDefault()`

`java.util.TimeZone` provides:

```java
TimeZone legacyDefault = TimeZone.getDefault();
ZoneId modernDefault = ZoneId.systemDefault();
```

This snippet requires importing `java.util.TimeZone` and `java.time.ZoneId`. The variable name `legacyDefault` merely distinguishes the older API type; `TimeZone` remains supported by the JDK.

Per Javadoc, `ZoneId.systemDefault()` looks up the default via `TimeZone.getDefault()` and converts it to a `ZoneId`. Therefore:

- Changing the **default `TimeZone`** via `TimeZone.setDefault(...)` can change the result of **subsequent calls** to `ZoneId.systemDefault()`.
- Changing the **default `Locale`** via `Locale.setDefault(...)` **does not** cause `ZoneId.systemDefault()` to select a new time zone.
- Calling `ZoneId.of("Europe/Paris")` only constructs a zone object; it **does not** alter the default.
- A variable `ZoneId captured = ZoneId.systemDefault()` holds a **captured value**. If the default changes later, `captured` is not a "live link" that auto-updates.
- Because the default time zone is **JVM-wide** state, mutating the default has a very broad blast radius.

### 3.3. Both defaults may originate from the OS, yet are not coupled

A workstation may be configured for Vietnamese and time zone `Asia/Ho_Chi_Minh`. When the JVM launches, both `Locale` and `TimeZone` may be detected from that environment. However, the application, container, process flags, or other code can configure **one side without touching the other**.

For instance, a JVM launched with:

```bash
java -Duser.language=fr -Duser.country=FR -Duser.timezone=UTC Main
```

This is an illustrative startup configuration command, where `Main` is a compiled class. The Locale may be `fr-FR`, while the default time zone is `UTC`. These startup properties are supported by the JDK, though actual defaults depend on the environment and locale categories; for business processing, **passing explicit `Locale` and `ZoneId` objects** is far more reliable.

## 4. Standalone example 1 — changing Locale does not change time zone

File **`LocaleZoneSeparationDemo.java`**:

```java
import java.time.ZoneId;
import java.util.Locale;
import java.util.TimeZone;

public class LocaleZoneSeparationDemo {
    public static void main(String[] args) {
        Locale oldFormat =
                Locale.getDefault(Locale.Category.FORMAT);
        Locale oldDisplay =
                Locale.getDefault(Locale.Category.DISPLAY);
        TimeZone oldZone = TimeZone.getDefault();

        try {
            TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
            Locale.setDefault(Locale.Category.FORMAT, Locale.FRANCE);
            Locale.setDefault(Locale.Category.DISPLAY, Locale.JAPAN);

            System.out.println("formatLocale="
                    + Locale.getDefault(
                        Locale.Category.FORMAT).toLanguageTag());
            System.out.println("displayLocale="
                    + Locale.getDefault(
                        Locale.Category.DISPLAY).toLanguageTag());
            System.out.println("zoneAfterLocale="
                    + ZoneId.systemDefault().getId());

            Locale.setDefault(Locale.Category.FORMAT, Locale.US);
            System.out.println("zoneAfterFormatChange="
                    + ZoneId.systemDefault().getId());

            TimeZone.setDefault(
                    TimeZone.getTimeZone("Asia/Tokyo"));
            System.out.println("zoneAfterTimeZoneChange="
                    + ZoneId.systemDefault().getId());
            System.out.println("formatAfterZoneChange="
                    + Locale.getDefault(
                        Locale.Category.FORMAT).toLanguageTag());
        } finally {
            TimeZone.setDefault(oldZone);
            Locale.setDefault(Locale.Category.FORMAT, oldFormat);
            Locale.setDefault(Locale.Category.DISPLAY, oldDisplay);
        }
    }
}
```

Run in a **separate test process** on a JDK supporting `--release 10`:

```bash
javac --release 10 LocaleZoneSeparationDemo.java
java LocaleZoneSeparationDemo
```

**Verified stdout:**

```text
formatLocale=fr-FR
displayLocale=ja-JP
zoneAfterLocale=UTC
zoneAfterFormatChange=UTC
zoneAfterTimeZoneChange=Asia/Tokyo
formatAfterZoneChange=en-US
```

### 4.1. Interpretation

1. `FORMAT=fr-FR` and `DISPLAY=ja-JP` coexist independently; they need not be equal.
2. After setting FORMAT/DISPLAY Locales, `ZoneId.systemDefault()` remains `UTC`.
3. Changing FORMAT Locale from France to US still leaves the default zone as `UTC`.
4. When **explicitly** calling `TimeZone.setDefault(Asia/Tokyo)`, the next `ZoneId.systemDefault()` query returns `Asia/Tokyo`.
5. FORMAT Locale remains `en-US` after changing the time zone.

**Critical warning:** `Locale.setDefault(...)` and `TimeZone.setDefault(...)` are **global mutations**. The program above is solely for an **isolated test process**, using `try/finally` to restore previous values. Never copy this pattern to switch language/time zone per HTTP request in a multi-user service; restoring in `finally` **does not** eliminate race conditions across concurrent threads.

## 5. Time types you should clearly understand

### 5.1. `Instant` — absolute point in time

`Instant.parse("2024-01-15T12:00:00Z")` represents a single point on the UTC timeline. It holds neither a Locale nor "where the user currently is."

```java
Instant event = Instant.parse("2024-01-15T12:00:00Z");
```

This snippet requires importing `java.time.Instant`. The same `Instant` can render as:
- `12:00` in `UTC`;
- `21:00` in `Asia/Tokyo` on that date;
- `13:00` in `Europe/Paris` on that date, because Paris uses UTC+01:00 in January 2024.

**There are not three different events.** These are **three views of the same point in time**.

### 5.2. `ZoneId` — regional rules and history

`ZoneId.of("America/New_York")` represents a time-zone identity with historical and offset-transition rules, including Daylight Saving Time (DST) transitions if the region observes them. `ZoneId.of("Asia/Tokyo")` has different rules.

Never replace DST-observing regions with a fixed offset like `ZoneOffset.of("-05:00")` for all dates. New York uses UTC−05 part of the year and UTC−04 another part. A fixed offset will be wrong during the rest of the year.

### 5.3. `LocalDateTime` — insufficient to know which instant it is

`LocalDateTime.of(2024, 11, 3, 1, 30)` describes the clock face reading 01:30, **without a time zone**. In New York on that date there is a DST transition, so 01:30 occurs **twice** with two different offsets.

For meeting schedules or work calendars, you need the zone and a policy for handling repeated/missing hours. For timestamps of past events, use `Instant` or a representation with an explicit offset/zone.

### 5.4. `ZonedDateTime` — combining local date-time and zone

`instant.atZone(ZoneId.of("Asia/Tokyo"))` creates a `ZonedDateTime` representing the same `Instant` in Tokyo. Calling `toInstant()` returns the exact original instant.

These conversions **do not** require `Locale.setDefault(...)` or `TimeZone.setDefault(...)`; they use the zone passed explicitly.

## 6. The right way to render an instant per user

Suppose a system receives:

- Event timestamp as an `Instant`;
- Viewer's presentation language/context as a `Locale`;
- Viewer's chosen time zone as a `ZoneId`.

Sound data flow:

```text
Source Instant
    |
    +---- Viewer's ZoneId -------> local date/clock time
    |
    +---- Viewer's Locale -------> month names, date style, digits
    |
    +---- DateTimeFormatter -----> display string
```

Illustrative method snippet:

```java
static String renderForUser(
        Instant occurredAt,
        Locale locale,
        ZoneId viewerZone) {

    DateTimeFormatter formatter =
            DateTimeFormatter.ofLocalizedDateTime(
                    FormatStyle.MEDIUM)
            .withLocale(locale)
            .withZone(viewerZone);

    return formatter.format(occurredAt);
}
```

This snippet requires importing `Instant`, `Locale`, `ZoneId`, `DateTimeFormatter`, and `FormatStyle`. The method does not call `systemDefault()` and does not mutate JVM-wide state; it can render simultaneously for many different viewers.

**Note:** localized formatting patterns from CLDR can vary across JDKs/locale providers, so **do not hardcode stdout month/day text** for localized pattern examples unless the runtime is pinned. `withZone(viewerZone)` specifies the time zone used by the formatter when rendering an `Instant`.

### 6.1. Distinguishing `withLocale` and `withZone`

`DateTimeFormatter.withLocale(locale)` returns a new formatter with the locale for looking up regional text/patterns, yet **does not automatically derive a time zone from the locale's country**.

`DateTimeFormatter.withZone(zone)` returns a new formatter with a zone override; when formatting an `Instant`, it converts the timestamp to local time in that zone.

To make the two axes clear, separate the steps:

```java
DateTimeFormatter base =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm");
DateTimeFormatter userFormatter =
        base.withLocale(Locale.FRANCE)
            .withZone(ZoneId.of("Asia/Tokyo"));
```

This snippet requires importing `java.time.format.DateTimeFormatter`, `java.util.Locale`, and `java.time.ZoneId`.

There is nothing wrong with combining **`Locale.FRANCE`** and **`Asia/Tokyo`**: a French speaker can be in Tokyo or viewing an event taking place in Tokyo.

## 7. Standalone program 2 — one `Instant`, multiple displayed clock times

File **`InstantRenderingDemo.java`**:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class InstantRenderingDemo {
    public static void main(String[] args) {
        Instant fixed = Instant.parse("2024-01-15T12:00:00Z");
        ZoneId utc = ZoneId.of("UTC");
        ZoneId tokyo = ZoneId.of("Asia/Tokyo");

        var pattern =
                DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd HH:mm", Locale.US);

        System.out.println("utcClock="
                + pattern.withZone(utc).format(fixed));
        System.out.println("tokyoClock="
                + pattern.withZone(tokyo).format(fixed));
        System.out.println("sameInstant="
                + fixed.equals(fixed.atZone(tokyo).toInstant()));

        var french = pattern.withLocale(Locale.FRANCE)
                .withZone(tokyo);

        System.out.println("frenchLocale="
                + french.getLocale().toLanguageTag());
        System.out.println("frenchZone="
                + french.getZone().getId());
        System.out.println("numericClockSame="
                + french.format(fixed).equals(
                    pattern.withZone(tokyo).format(fixed)));

        ZoneId ny = ZoneId.of("America/New_York");
        LocalDateTime springGap =
                LocalDateTime.of(2024, 3, 10, 2, 30);
        LocalDateTime autumnOverlap =
                LocalDateTime.of(2024, 11, 3, 1, 30);

        System.out.println("springValidOffsets="
                + ny.getRules().getValidOffsets(springGap).size());
        System.out.println("springResolved="
                + springGap.atZone(ny).toLocalDateTime());
        System.out.println("autumnValidOffsets="
                + ny.getRules().getValidOffsets(
                    autumnOverlap).size());
    }
}
```

Commands:

```bash
javac --release 10 InstantRenderingDemo.java
java InstantRenderingDemo
```

**Stdout verified against IANA time-zone data for these 2024 timestamps:**

```text
utcClock=2024-01-15 12:00
tokyoClock=2024-01-15 21:00
sameInstant=true
frenchLocale=fr-FR
frenchZone=Asia/Tokyo
numericClockSame=true
springValidOffsets=0
springResolved=2024-03-10T03:30
autumnValidOffsets=2
```

### 7.1. Why is `numericClockSame=true`?

`french` is a formatter with `Locale.FRANCE` and **`ZoneId` Asia/Tokyo**. Because the pattern in the demo contains only ISO numeric fields, switching from `Locale.US` to `Locale.FRANCE` does not change the date/clock digits of the same `Instant` in Tokyo. If the pattern included **spelled-out month or weekday names**, `Locale` would produce different text.

Do not conclude that `Locale` "never affects" any formatter. The accurate statement is that **Locale does not replace ZoneId**, and for the chosen numeric pattern under the same zone, the output string matches.

### 7.2. Why do `utcClock` and `tokyoClock` differ for the same instant?

`Instant` is fixed at 12:00Z; `withZone(UTC)` renders 12:00, `withZone(Asia/Tokyo)` renders 21:00 on that date. `sameInstant=true` proves the underlying absolute instant does not change after zone conversion.

This is the right technique whenever a system must display the time of the same event on pages for users in multiple regions.

### 7.3. What do the DST lines mean?

- `springValidOffsets=0`: in New York, `2024-03-10 02:30` **does not exist** on local clocks due to the spring-forward DST transition.
- `springResolved=2024-03-10T03:30`: `LocalDateTime.atZone(...)` by default advances a gap time to the valid time after the gap by the transition offset length.
- `autumnValidOffsets=2`: in New York, `2024-11-03 01:30` occurs **twice**, corresponding to two UTC offsets.

DST is a concern of **`ZoneRules`/`ZoneId`**, **not** of `Locale.US` or `Locale.FRANCE`.

## 8. Distinguishing `ZoneId` and `ZoneOffset`

### 8.1. `ZoneOffset` is a fixed offset

`ZoneOffset.of("+07:00")` describes a fixed offset from UTC. It carries neither a region name nor offset transition history.

### 8.2. `ZoneId` can carry regional rules

`ZoneId.of("Europe/Paris")` carries historical and seasonal offset rules. At one timestamp it may be `+01:00`, and at another `+02:00`.

Illustrative snippet inside a method:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
Instant winter =
        Instant.parse("2024-01-15T12:00:00Z");
Instant summer =
        Instant.parse("2024-07-15T12:00:00Z");

System.out.println(
        paris.getRules().getOffset(winter)); // +01:00
System.out.println(
        paris.getRules().getOffset(summer)); // +02:00
```

This snippet requires importing `ZoneId` and `Instant`. IANA data for Paris in 2024 yields the offsets noted in comments.

**Never take an offset observed at one point in time to predict the offset at another point in time** in a DST-observing region. If a system schedules future events, store the zone ID and rely on tzdb; future statutory rules can change through tzdb updates.

### 8.3. A country code does not identify a single offset

`Locale.getCountry()` gives only the Locale's base region, **not** a `ZoneOffset`. Many countries span multiple time zones, and even a single-zone country can change offsets across DST. A design like:

```java
// Not a valid general-purpose mapping:
String country = locale.getCountry();
// ZoneId zone = guessZoneFromCountry(country);
```

is a sign that requirements need revisiting. When you need the user's time zone, store `ZoneId` independently, let the user select it, or obtain it from a reliable source with adequate geographic precision.

## 9. Java 10 introduced Unicode key `tz`, yet `tz` is not the JVM's default time zone

Java 10 introduced **JEP 314 — Additional Unicode Language-Tag Extensions**, expanding locale-sensitive APIs to recognize additional Unicode extension keys:

- `cu`: currency;
- `fw`: first day of week;
- `rg`: region override;
- `tz`: timezone preference.

**A very common misconception:** a `Locale` carrying `tz` **still does not automatically change `TimeZone.getDefault()` or `ZoneId.systemDefault()`**. The `tz` tag is a **preference inside Locale**; only supporting APIs read it.

Example:

```java
Locale locale =
        Locale.forLanguageTag("en-US-u-tz-jptyo");
```

Here `jptyo` is a Unicode BCP 47 timezone type mapped to `Asia/Tokyo` in corresponding locale data. It is **not** the IANA ID string `"Asia/Tokyo"` placed directly after `-tz-`. Syntax and mappings of Unicode time-zone types are defined by Unicode/CLDR.

### 9.1. `DateTimeFormatter.localizedBy(Locale)` was added in Java 10

Per Javadoc, `DateTimeFormatter.localizedBy(locale)` (`Since: 10`) creates a new formatter with localized settings, potentially taking into account Unicode extensions such as `ca`, `nu`, `rg`, and **`tz`**. Where `tz` is supported, the **formatter** can receive the matching zone.

This highlights an important distinction among:

- `formatter.withLocale(locale)`: sets the Locale used for text/patterns; **does not** automatically turn a Unicode timezone preference into `formatter.getZone()`.
- `formatter.localizedBy(locale)`: can apply the zone from Unicode `tz` in the Locale, **onto the new formatter only**.
- `formatter.withZone(zoneId)`: sets the zone explicitly, usually clearest when the application already knows the exact `ZoneId` of the user or event.

Never conclude from `localizedBy(...)` producing a formatter with a zone that **the JVM's default time zone also changed**. That configuration applies strictly to **that single formatter**.

### 9.2. `rg` is not `tz`

`en-US-u-rg-gbzzzz` requests GB regional data for applicable defaults, such as week rules and currency. It **does not** imply selecting `Europe/London` as the process-wide default time zone.

`en-US-u-tz-jptyo` requests a timezone preference in APIs supporting `tz`. It **does not** switch `Locale.getCountry()` to `JP`, nor does it alter `ZoneId.systemDefault()`.

In critical data pipelines, pass an **explicit `ZoneId`** rather than deriving local time from an extension inside `Locale` that library components may not handle uniformly.

## 10. Standalone program 3 — `localizedBy` differs from `withLocale`

File **`LocaleTzExtensionDemo.java`**:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleTzExtensionDemo {
    public static void main(String[] args) {
        ZoneId defaultBefore = ZoneId.systemDefault();

        Locale locale =
                Locale.forLanguageTag("en-US-u-tz-jptyo");
        var base = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm");
        var withLocale = base.withLocale(locale);
        var localized = base.localizedBy(locale);
        Instant value =
                Instant.parse("2024-01-15T12:00:00Z");

        System.out.println("tzKeyword="
                + locale.getUnicodeLocaleType("tz"));
        System.out.println("baseZoneNull="
                + (base.getZone() == null));
        System.out.println("withLocaleZoneNull="
                + (withLocale.getZone() == null));
        System.out.println("localizedZone="
                + localized.getZone().getId());
        System.out.println("localizedClock="
                + localized.format(value));
        System.out.println("systemDefaultUnchanged="
                + defaultBefore.equals(ZoneId.systemDefault()));
    }
}
```

```bash
javac --release 10 LocaleTzExtensionDemo.java
java LocaleTzExtensionDemo
```

**Stdout verified on OpenJDK mapping Unicode `jptyo` → `Asia/Tokyo`:**

```text
tzKeyword=jptyo
baseZoneNull=true
withLocaleZoneNull=true
localizedZone=Asia/Tokyo
localizedClock=2024-01-15 21:00
systemDefaultUnchanged=true
```

### 10.1. Why is `localizedZone=Asia/Tokyo`?

`DateTimeFormatter.localizedBy(Locale)` reads the Unicode timezone preference from `locale` and creates **a new formatter** with the matching zone. Formatting the `Instant` `12:00Z` yields local time `21:00` in Tokyo.

### 10.2. Why is `withLocaleZoneNull=true`?

`withLocale(locale)` only changes the locale used by the formatter for text/patterns; it **does not automatically apply the zone from Unicode `tz`** the way `localizedBy` does. Since the base formatter had no zone assigned, `getZone()` remains `null`.

This check is structurally stable as an API contract test; the `jptyo` mapping itself requires a runtime with matching locale data.

### 10.3. Why did the JVM default not change?

`localizedBy` does not call `TimeZone.setDefault(...)`. It does not alter shared settings for other requests, nor does it change `ZoneId.systemDefault()`.

**Recommended practice:** when business logic already stores `ZoneId.of("Asia/Tokyo")`, call `formatter.withZone(zone)` directly. `tz` remains useful for interpreting BCP 47 payloads, but should not replace a dedicated time-zone field when the system requires precision or version control over timezone rules.

## 11. Common issues when using default-dependent APIs

### 11.1. `LocalDateTime.now()` is not an absolute point in time

`LocalDateTime.now()` reads date/time from the system clock and **default time zone**, yet returns a `LocalDateTime` **storing no `ZoneId`**. Persisting that result as an event timestamp leaves readers unable to know which time zone it belonged to.

For timestamps of occurred events, it is usually better to use:

```java
Instant occurredAt = Instant.now();
```

Then, when rendering is needed:

```java
String display = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .withZone(viewerZone)
        .format(occurredAt);
```

This snippet assumes `viewerZone` is a `ZoneId` supplied separately. `Instant.now()` reads the instant from the clock without inventing a "New York time" or "Vietnam time."

In code requiring deterministic tests, inject a `Clock` into services instead of calling `Instant.now()` directly—for example, using `Clock.fixed(...)` in unit tests.

### 11.2. `ZonedDateTime.now()` defaults to the JVM zone

Calling `ZonedDateTime.now()` with no zone argument uses the system default. This is a valid, non-deprecated API. However, on a multi-user server, it may not match the viewer's zone.

Prefer:

```java
ZonedDateTime viewerNow =
        ZonedDateTime.now(viewerZone);
```

This snippet requires importing `ZonedDateTime` and having `viewerZone`. In services with an injected `Clock`, use `ZonedDateTime.now(clock)` where the clock already specifies the appropriate zone.

### 11.3. `DateTimeFormatter` may use the default `FORMAT` locale

Some factories such as `DateTimeFormatter.ofLocalizedDate(...)` use `Locale.getDefault(Locale.Category.FORMAT)` when creating a formatter. Therefore, if a project renders per-user output, never rely on the server's locale.

Pass explicitly:

```java
DateTimeFormatter formatter =
        DateTimeFormatter
            .ofLocalizedDateTime(FormatStyle.MEDIUM)
            .withLocale(viewerLocale)
            .withZone(viewerZone);
```

This snippet requires `viewerLocale` of type `Locale`, `viewerZone` of type `ZoneId`, plus imports for `DateTimeFormatter` and `FormatStyle`. Here the formatter expresses the two choices **independently**.

## 12. Global defaults in multithreaded applications

Two calls mutate configuration **at JVM scope**:

```java
Locale.setDefault(Locale.Category.FORMAT, Locale.FRANCE);
TimeZone.setDefault(TimeZone.getTimeZone("Europe/Paris"));
```

They have a place in standalone test utilities, small CLI programs, or intentional one-time setup very early at process startup. When used to handle **individual requests**, however, they introduce serious risk:

1. Request A sets French locale and Paris zone.
2. Request B sets Japanese locale and Tokyo zone.
3. Request A continues formatting after B altered the global defaults.
4. Request A can accidentally format with B's settings.

Even code shaped like:

```java
Locale old = Locale.getDefault();
try {
    Locale.setDefault(Locale.FRANCE);
    // handle request...
} finally {
    Locale.setDefault(old);
}
```

is an **anti-pattern in concurrent servers**. `finally` only restores global state at the end of one request's path; it does not stop other requests from reading or overwriting it midway through. The same applies to `TimeZone.setDefault(...)`.

**Safer pattern:**
- Obtain `Locale` from user preferences, validated HTTP `Accept-Language`, or UI settings;
- Obtain `ZoneId` from a dedicated setting or a trusted source with sufficient detail;
- Store them in the request context or pass as parameters, never writing them to JVM globals;
- Build immutable formatters with `withLocale(...)` and `withZone(...)`;
- Use `Instant` for timestamps requiring consistent representation;
- If timezone info must be persisted with data, store `ZoneId` alongside the timestamp as needed (distinguishing user-entered wall-clock schedules from occurred events).

### 12.1. Do not hardcode one time zone for every user

A container may run in UTC; that is **good** for server timestamps. However, if you always call `ZoneId.systemDefault()` to render user calendars, everyone sees UTC instead of their chosen zone.

Practical conventions are usually:
- **Server clock / event timestamp:** `Instant`;
- **Storing user-timezone schedules:** `LocalDateTime` + `ZoneId` + explicit DST policy;
- **Display:** `Instant` + `ZoneId` + `Locale`;
- **Machine interchange:** ISO 8601 and explicit timezone/offset per contract, not automatic localized formats as schemas.

## 13. DST: discrepancies that cannot be solved with Locale alone

### 13.1. Non-existent local times (gap)

In some regions, when Daylight Saving Time begins, clocks spring forward. For example, New York on 2024-03-10:

```text
01:59:59 -> 03:00:00
            ^
02:30 does not exist
```

`LocalDateTime.of(2024, 3, 10, 2, 30)` is valid by itself in Java because it carries no zone. Once paired with `America/New_York`, `ZoneRules.getValidOffsets` returns **0 valid offsets** for that local time.

`LocalDateTime.atZone(zone)` has a default rule that adjusts non-existent times past the gap (here `03:30`), without throwing by default. For strict appointment booking, silently pushing 02:30 to 03:30 may **violate user intent**. Define an explicit policy: reject, prompt again, or adjust and notify.

### 13.2. Repeated local times (overlap)

When DST ends, an hour of local time repeats. In New York on 2024-11-03 at 01:30, there are **two valid offsets**.

You must know whether an appointment is for the **first 01:30** or the **second 01:30**. Otherwise, `LocalDateTime` + `Locale.US` lacks critical info; even adding `ZoneId` without an overlap policy requires disambiguating between the two possibilities.

You can check:

```java
ZoneId ny = ZoneId.of("America/New_York");
LocalDateTime ambiguous =
        LocalDateTime.of(2024, 11, 3, 1, 30);
int candidates =
        ny.getRules().getValidOffsets(ambiguous).size();
// candidates = 2
```

This snippet inside a method needs `ZoneId` and `LocalDateTime`. You can select a specific offset from the returned list per product rules and use APIs like `ZonedDateTime.ofLocal(...)` when explicit resolution is required.

### 13.3. Why not use `ZoneOffset.of("-05:00")` to avoid DST?

A fixed offset does not know when New York transitions to `-04:00`. Substituting a fixed offset for an IANA zone causes future schedules to drift by an hour whenever the actual offset shifts. Only use a fixed offset when that matches the source data's contract (such as a timestamp already carrying a resolved offset).

**Locale contains no `ZoneRules`.** Therefore no operation like `Locale.setDefault(Locale.US)` can resolve times properly across DST gaps or overlaps.

## 14. `TimeZone` remains supported, yet know how it differs from `ZoneId`

`java.util.TimeZone` remains in the JDK to interoperate with legacy Java APIs and the JVM's default time zone. `ZoneId` is the modern `java.time` API and is generally better suited for new date/time code.

Bridge:

```java
TimeZone oldApi = TimeZone.getTimeZone(
        ZoneId.of("Europe/Paris"));

ZoneId newApiZone = oldApi.toZoneId();
```

This snippet inside a method requires `TimeZone` and `ZoneId`. It converts between the two API models for the same region.

### 14.1. Avoid catching invalid timezones with `TimeZone.getTimeZone(String)`

A pitfall of `TimeZone.getTimeZone(String)` is that for unrecognized ID strings it can **silently fall back to GMT**. In new code validating user-supplied IANA names, use:

```java
ZoneId selectedZone = ZoneId.of(inputZoneId);
```

This snippet assumes `inputZoneId` is a `String` and the caller handles `DateTimeException`/`ZoneRulesException` appropriately. `ZoneId.of` validates that the ID is valid and has usable rules instead of silently picking a fallback zone.

**Avoid ambiguous abbreviations** such as `"CST"` or `"PST"` as timezone identifiers when clear IANA IDs like `America/Chicago` and `America/Los_Angeles` can be used. Abbreviations can refer to different regions with different DST rules.

### 14.2. `ZoneId.systemDefault()` is not a per-request setting

Just because `ZoneId.systemDefault()` reflects the JVM's default time zone does not mean it is the end user's actual zone. On servers and containers, it is often UTC or the host machine's zone, unrelated to users.

Never write:

```java
ZoneId zoneForEveryUser = ZoneId.systemDefault();
```

when the requirement is "display in each user's time zone." Obtain each user's `ZoneId` from application data. `systemDefault()` remains completely appropriate in desktop tools or tasks genuinely meant to use the host machine's time zone.

## 15. Environment-independent testing and production recommendations

### 15.1. Use fixed fixtures instead of the real-time clock

For formatter unit tests, pick:

```java
Instant fixed =
        Instant.parse("2024-01-15T12:00:00Z");
ZoneId viewerZone = ZoneId.of("Asia/Tokyo");
Locale viewerLocale = Locale.US;
```

Snippet inside a method. `fixed` and `viewerZone` never vary by test execution time or CI machine timezone.

### 15.2. Assert time conversion, not the machine's default locale

A stable test:

```java
String actual = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm", Locale.US)
        .withZone(ZoneId.of("Asia/Tokyo"))
        .format(Instant.parse("2024-01-15T12:00:00Z"));

if (!"2024-01-15 21:00".equals(actual)) {
    throw new AssertionError("wrong Tokyo time");
}
```

This snippet inside a method requires `DateTimeFormatter`, `Locale`, `ZoneId`, and `Instant`. It explicitly tests conversion behavior without relying on `ZoneId.systemDefault()`.

### 15.3. When should localized text be tested?

When testing month/day names, currency formats, or `DateTimeFormatter.ofLocalizedDateTime` strings for a locale, remember CLDR data and providers can vary across JDK releases. For character-exact formatting requirements:
- Pin the JDK/CLDR environment or product pattern;
- Do not treat a specific currency symbol as a contract unless guaranteed by the API;
- Separate **time-zone arithmetic** tests from **presentation language** tests.

The three programs above print mostly IDs, booleans, and numeric times to minimize dependency on CLDR data. Note that the Unicode `tz-jptyo` mapping depends on provider support per JEP 314, so ensure the target runtime includes that data.

### 15.4. Test global defaults only in an isolated process

If you truly must test `Locale.setDefault` and `TimeZone.setDefault`, run them in an isolated test JVM, restore state afterward, and **never** share execution with parallel tests.

Never change either default and leave it dirty after a test. That easily breaks unrelated tests, especially date/number formatting tests or code calling `LocalDate.now()`.

### 15.5. Watch for IANA tzdb updates

Zone rules can change due to statutory decisions by governments. Java uses the runtime's timezone database. For systems scheduling years into the future, keep JDK/tzdb updated and define a strategy for when future local-time rules change.

**Never assume every year shares the same DST transitions** or that a region's offset is forever fixed.

## 16. Common mistakes

| Mistake | Correct understanding |
|---|---|
| "`Locale.US` means `America/New_York`." | Locale does not denote a unique time zone; the US spans multiple time zones. |
| "Calling `Locale.setDefault(Locale.FRANCE)` switches `ZoneId.systemDefault()` to Paris." | No. Default Locale and default TimeZone are separate state. |
| "Calling `TimeZone.setDefault(Asia/Tokyo)` switches language to Japanese." | No. FORMAT/DISPLAY Locales do not change from that call. |
| "`ZoneId.of("Asia/Tokyo")` changes the JVM time zone." | No. It only creates a `ZoneId` object. |
| "`Locale.Category.FORMAT` is the default time zone." | No. That category specifies the locale used for formatting. |
| "`Instant` is always UTC, so it cannot display Tokyo time." | `Instant` is an absolute point on the timeline and can render in any valid `ZoneId`. |
| "`LocalDateTime` is enough to distinguish the two 01:30 times during DST." | No. A zone and overlap/offset resolution policy are required. |
| "`ZoneOffset=-05:00` equals New York at all times." | No. That region observes DST. |
| "`withLocale` is equivalent to `withZone`." | No. Pass both explicitly when both are needed. |
| "The tag `u-tz-jptyo` changes the JVM default time zone." | No. Supporting APIs such as `localizedBy` read the extension without mutating defaults. |
| "`localizedBy(locale)` and `withLocale(locale)` handle Unicode `tz` identically." | No. `localizedBy` can apply the zone to the formatter when supported. |
| "`rg-gbzzzz` sets the time zone to `Europe/London`." | No. `rg` selects regional defaults, not a default time zone. |
| "Catching invalid timezones with `TimeZone.getTimeZone(invalid)` always throws." | It can fall back to GMT. Validate input using `ZoneId.of`. |
| "Mutating global defaults inside `try/finally` is thread-safe." | No. Concurrent requests still suffer race conditions. |
| "`ZonedDateTime.now()` reads each user's time zone." | Not without a zone argument; it uses the JVM default. |
| "The server's default timezone always matches its default Locale." | Never guaranteed; they can be configured independently. |
| "CLDR date formats remain identical across all JDKs." | No. Locale data can be updated. |

## 17. Code review checklist

- [ ] Are `Locale` and `ZoneId` separated into distinct parameters/configuration fields?
- [ ] Does any code infer a time zone from `locale.getCountry()`?
- [ ] Does request-handling code call `Locale.setDefault` or `TimeZone.setDefault`?
- [ ] When formatting `Instant`, is an explicit `ZoneId` passed?
- [ ] When language presentation is needed, is `Locale` passed to the formatter or renderer?
- [ ] Is no-arg `ZonedDateTime.now()` used in a multi-user environment?
- [ ] Is `LocalDateTime` stored as an event timestamp without zone or offset?
- [ ] Is there an explicit policy for user-entered times falling in DST gaps or overlaps?
- [ ] Are seasonal UTC offset changes handled for DST-observing regions?
- [ ] If `DateTimeFormatter.localizedBy(locale)` is used, is applying Unicode `tz` intentional?
- [ ] Are `withLocale`, `localizedBy`, and `withZone` clearly distinguished?
- [ ] Are explicit IANA timezone IDs chosen and validated via `ZoneId.of`?
- [ ] Do unit tests use fixed `Instant`s, explicit `Locale`/`ZoneId`, and avoid depending on CI host settings?
- [ ] Is localized text tested appropriately for CLDR/locale provider variations?
- [ ] If the system exchanges timestamps between machines, is ISO 8601/offset used per contract?

A well-grounded review comment:

> "Display code currently reads `ZoneId.systemDefault()`. That is the server's timezone, not the viewer's timezone. Pass `ZoneId` from user preferences and keep `Locale` separate for presentation style."

A comment to avoid:

> "The user chose French, so call `TimeZone.setDefault(Europe/Paris)` before each request."

Language does not determine time zone, and mutating global state causes cross-request interference.

## 18. Self-check questions with answers

**Question 1.** Does `Locale.FRANCE` automatically imply the Paris time zone?

**Answer:** No. Locale covers language and regional conventions. Use `ZoneId.of("Europe/Paris")` when Paris time is needed.

**Question 2.** Does `Locale.setDefault(Locale.JAPAN)` change `ZoneId.systemDefault()` to Tokyo?

**Answer:** No. Those are two independent defaults.

**Question 3.** Does `TimeZone.setDefault(TimeZone.getTimeZone("UTC"))` change `Locale.Category.FORMAT`?

**Answer:** No. Default `TimeZone` does not alter default `Locale`.

**Question 4.** Where does `ZoneId.systemDefault()` get its time zone from?

**Answer:** It queries the JVM default time zone via `TimeZone.getDefault()` and converts it to a `ZoneId`.

**Question 5.** Must `Locale.getDefault(Locale.Category.DISPLAY)` and `Locale.getDefault(Locale.Category.FORMAT)` be equal?

**Answer:** No. The two categories can differ.

**Question 6.** What clock time does `Instant.parse("2024-01-15T12:00:00Z")` display in Tokyo on that date?

**Answer:** `21:00` in `Asia/Tokyo`, i.e., the same `Instant` rendered at UTC+09:00.

**Question 7.** Why can't `ZoneOffset.of("-05:00")` replace `America/New_York` on every date?

**Answer:** New York follows DST rules and uses offset `-04:00` during part of the year.

**Question 8.** Does `LocalDateTime` store an offset or time zone?

**Answer:** No. It holds only local date and time fields.

**Question 9.** Why does `2024-03-10` at `02:30` in New York have zero valid offsets?

**Answer:** It falls inside the spring-forward DST gap; the clock skips `02:00–02:59`.

**Question 10.** Why does `2024-11-03` at `01:30` in New York have two valid offsets?

**Answer:** It falls inside the fall-back DST overlap, where that local hour occurs twice.

**Question 11.** Does `DateTimeFormatter.withLocale(locale)` implicitly set the zone from `locale.getCountry()`?

**Answer:** No. To set a zone explicitly, call `withZone(zone)`.

**Question 12.** Which Java version added `DateTimeFormatter.localizedBy(locale)`, and what is special about it?

**Answer:** Java 10. It can apply Unicode locale extensions, including `tz`, onto the new formatter.

**Question 13.** Does `en-US-u-tz-jptyo` switch the JVM's default time zone to Tokyo?

**Answer:** No. It is a locale preference that supporting APIs such as `localizedBy` can apply.

**Question 14.** Why prefer `ZoneId.of(userInput)` over `TimeZone.getTimeZone(userInput)` when validating bad time-zone IDs?

**Answer:** `ZoneId.of` validates the ID and throws on invalid input; `TimeZone.getTimeZone` can silently fall back to GMT.

**Question 15.** Why should you avoid setting JVM default locale/timezone per HTTP request?

**Answer:** They are global state; concurrent requests can interfere with each other and corrupt results.

**Question 16.** If a server runs in UTC while a user is in New York, how should events be stored?

**Answer:** Typically store `Instant` for past events, rendering with `ZoneId.of("America/New_York")` and the user's `Locale`. For future schedules in local clock time, keep `LocalDateTime` + `ZoneId` and a DST policy.

## 19. Official documentation

- [Oracle Java SE 21 — `Locale`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html): `getDefault()`, `setDefault()`, `FORMAT`/`DISPLAY` categories, and Unicode locale extensions.
- [Oracle Java SE 21 — `TimeZone`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TimeZone.html): `getDefault()`/`setDefault()`, relationship with `ZoneId`, and fallback behavior.
- [Oracle Java SE 21 — `ZoneId`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html): `systemDefault()`, `of(String)`, zone IDs, and time-zone rules.
- [Oracle Java SE 21 — `Instant`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html): representing absolute points in time.
- [Oracle Java SE 21 — `ZonedDateTime`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html): date/time with zone, gap/overlap handling when constructing from local time.
- [Oracle Java SE 21 — `LocalDateTime`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/LocalDateTime.html): date/time value without timezone or offset.
- [Oracle Java SE 21 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html): `withLocale`, `withZone`, `localizedBy`, and ISO formatters.
- [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): Java 10 support for `cu`/`fw`/`rg`/`tz` and `DateTimeFormatter.localizedBy(Locale)`.
- [Unicode CLDR — Language and Locale Identifiers](https://www.unicode.org/reports/tr35/): Unicode locale keys and mapping time-zone types.
- [IANA Time Zone Database](https://www.iana.org/time-zones): regional time-zone rules used for offsets and DST.

**Remember:** **`Locale` is not a time zone**. Calling `Locale.setDefault(...)` does not change `ZoneId.systemDefault()`; calling `TimeZone.setDefault(...)` does not change `Locale`. In modern applications, keep `Instant` as the point in time, use `ZoneId` for local clock time, and use `Locale` for text presentation. Even Java 10's Unicode `tz` and `DateTimeFormatter.localizedBy(...)` **do not** alter the JVM-wide default time zone.
