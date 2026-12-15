# `Locale`, `FormatStyle`, and Day/Month Names in Java 8

Applications displaying the same date across multiple languages often have to meet very different expectations. The date **2026-11-06** might be presented as **"Friday, November 6, 2026"** for US users, **"vendredi 6 novembre 2026"** in France, or **"Thứ Sáu, 6 tháng 11, 2026"** in a Vietnamese context. It is not just translating words: the order of day/month/year, separators, abbreviations, 12/24-hour clock style, and week numbering can all depend on **`Locale`**.

In Java 8, **`java.time.format.DateTimeFormatter`**, **`FormatStyle`**, **`TextStyle`**, together with **`java.util.Locale`**, provide tools for formatting dates and times according to user context. These APIs remain in use in modern Java. This lesson focuses on choosing a `Locale`, using `FormatStyle` levels, obtaining and displaying **weekday and month names** properly, handling context-dependent grammatical month forms, parsing text containing month names, testing, and avoiding using display strings as machine data formats.

**Main point:** the value of `LocalDate`/`LocalTime`/`LocalDateTime` and how it is **presented** are two separate concepts. Changing `Locale` does not change the actual date, nor does it **automatically change the time zone**. Explicitly choose `Locale` at the presentation boundary and a stable machine format at the data boundary.

## 1. What is `Locale` and what does it affect?

`Locale` describes the linguistic and regional conventions an application intends to use, typically with a **language tag** such as:

| `Locale` | Language tag | Typical context |
| --- | --- | --- |
| `Locale.US` | `en-US` | English with US conventions |
| `Locale.UK` | `en-GB` | English with UK conventions |
| `Locale.FRANCE` | `fr-FR` | French in France |
| `Locale.GERMANY` | `de-DE` | German in Germany |
| `Locale.forLanguageTag("vi-VN")` | `vi-VN` | Vietnamese in Vietnam |
| `Locale.forLanguageTag("ru-RU")` | `ru-RU` | Russian in Russia |
| `Locale.JAPAN` | `ja-JP` | Japanese in Japan |

In Java 8:

```java
// Illustrative snippet.
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale french = Locale.FRANCE;
Locale us = Locale.US;
```

Language and region affect presentation choices such as:

- Full or abbreviated names of **days of the week** and **months**.
- Order of **day/month/year**, commas, dots, or slashes.
- 12-hour representation with AM/PM or 24-hour clock in localized styles.
- Grammatical spelling of dates/months—for example, Russian has a **month form in date context** distinct from the **stand-alone month name**.
- Certain conventions for **first day of the week and minimal days in the first week of the year**, related to `WeekFields`.

`Locale` **is not** a time zone: `Locale.FRANCE` does not mean the user is definitely in `Europe/Paris`, and `Locale.US` cannot tell whether an event belongs to New York or Los Angeles time.

## 2. Separating domain date/time from display strings

Suppose a system stores an invoice date:

```java
LocalDate invoiceDate = LocalDate.of(2026, 11, 6);
```

It is an ISO calendar date containing neither English nor Vietnamese strings. The same object can be formatted for multiple locales:

```java
// Illustrative snippet.
DateTimeFormatter us = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.FULL)
    .withLocale(Locale.US);

DateTimeFormatter vi = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.FULL)
    .withLocale(Locale.forLanguageTag("vi-VN"));

String usText = invoiceDate.format(us);
String viText = invoiceDate.format(vi);
```

**Do not alter the underlying data date** just to fit a locale's format. If US users want to read "November 6" while Vietnamese users read "6 tháng 11," that is **presentation**, not two different dates.

Distinguish three layers:

1. **Domain:** `LocalDate`, `LocalTime`, `LocalDateTime`, or `ZonedDateTime` per business semantics.
2. **Presentation:** `DateTimeFormatter` with `Locale`/`FormatStyle` suited to the viewer.
3. **Wire/storage:** a machine format with a clear contract, usually ISO-8601 or the database's native temporal type.

Do not use `"Thứ Sáu, 6 tháng 11, 2026"` as a sort key or the canonical type of an invoice date. Display strings can vary with locale data and are hard to parse reliably if language is unspecified.

## 3. `FormatStyle.FULL`, `LONG`, `MEDIUM`, and `SHORT`

`FormatStyle` is an enum in `java.time.format` since Java 8, with four representation levels:

| Style | Goal | Descriptive example (not a fixed format across all locales) |
| --- | --- | --- |
| `FULL` | Date/time with full textual detail | Friday, November 6, 2026 / Thứ Sáu, ngày 6 tháng 11... |
| `LONG` | Long form, possibly less detailed than FULL | November 6, 2026 / 6 tháng 11 năm 2026 |
| `MEDIUM` | Moderately compact, often with abbreviated month | Nov 6, 2026 or 6 nov. 2026 |
| `SHORT` | Compact, typically numeric with short year | 11/6/26 or 06/11/2026 |

**Do not treat this table as a character-exact specification.** `FormatStyle` describes a **level of detail**. The exact pattern is decided by the JDK's locale data provider. For instance, `SHORT` does not necessarily have the same day-month order in the US and France, and `FULL` does not necessarily use the same punctuation across languages.

Formatter factories to know:

```java
DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL);
DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT);
DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM);
DateTimeFormatter.ofLocalizedDateTime(
    FormatStyle.LONG, FormatStyle.SHORT);
```

They create formatters using locale formatting rules. You should call `withLocale(locale)` explicitly to apply the user's or branch's `Locale`.

### Pay attention to the data required by a style

A `FULL` or `LONG` **time** formatter in many locales requires time-zone information to display the zone name. Therefore, formatting a zoneless `LocalTime` with `FULL` time can throw `DateTimeException` due to missing temporal fields required by the formatter.

Do not assume every combination of `FormatStyle` and temporal type can be formatted. For `LocalTime`, shorter styles like `SHORT` are usually appropriate; for an instant with a zone, use `ZonedDateTime` with an appropriate formatter.

## 4. `ofLocalizedDate` with `Locale`: same date, different formats

A standalone program showing the differences among `FULL`, `MEDIUM`, and `SHORT`.

### `LocalizedDateStylesDemo.java`

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class LocalizedDateStylesDemo {
    static void show(LocalDate date, Locale locale) {
        DateTimeFormatter full =
            DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                .withLocale(locale);
        DateTimeFormatter medium =
            DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                .withLocale(locale);
        DateTimeFormatter shortDate =
            DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                .withLocale(locale);

        System.out.println(locale.toLanguageTag() + " FULL=" +
            date.format(full));
        System.out.println(locale.toLanguageTag() + " MEDIUM=" +
            date.format(medium));
        System.out.println(locale.toLanguageTag() + " SHORT=" +
            date.format(shortDate));
    }

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 6);

        show(date, Locale.US);
        show(date, Locale.FRANCE);
        show(date, Locale.forLanguageTag("vi-VN"));

        String iso = date.format(DateTimeFormatter.ISO_LOCAL_DATE);
        if (!"2026-11-06".equals(iso)) {
            throw new AssertionError("ISO format");
        }

        System.out.println("ISO=" + iso);
        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 LocalizedDateStylesDemo.java
java LocalizedDateStylesDemo
```

When using a newer JDK and verifying only Java 8 APIs are used:

```bash
javac --release 8 -encoding UTF-8 LocalizedDateStylesDemo.java
java LocalizedDateStylesDemo
```

**Observed and verified stdout on the test JDK:**

```text
en-US FULL=Friday, November 6, 2026
en-US MEDIUM=Nov 6, 2026
en-US SHORT=11/6/26
fr-FR FULL=vendredi 6 novembre 2026
fr-FR MEDIUM=6 nov. 2026
fr-FR SHORT=06/11/2026
vi-VN FULL=Thứ Sáu, 6 tháng 11, 2026
vi-VN MEDIUM=6 thg 11, 2026
vi-VN SHORT=6/11/26
ISO=2026-11-06
PASS
```

**Note on locale stdout:** day/month names, punctuation, capitalization, and local patterns can vary by JDK version, locale data provider, or locale provider configuration. The output above is **the actual result of the test environment**, not a guarantee that every JDK returns the exact same comma. In cross-JDK unit tests, check **semantic correctness and round-trips** for the configured formatter, or pin the environment when snapshot outputs are needed.

Reading the example:

- The fixed date `2026-11-06` is always the same date, even though displayed in three languages.
- `FULL` can include the weekday name; `SHORT` can use numeric dates.
- The Vietnamese locale includes `"Thứ Sáu"`, month name, and the word `"tháng"`.
- `DateTimeFormatter.ISO_LOCAL_DATE` yields `2026-11-06`, suitable as the API date exchange format when the contract uses ISO.
- Even in `SHORT`, `en-US` puts month before day whereas `fr-FR` puts day before month.

## 5. Differences between `FormatStyle` and `ofPattern`

There are two formatting approaches—do not confuse them:

**A. Formatting by locale convention with `FormatStyle`**

```java
// Let the JDK pick the pattern for the specified Locale.
DateTimeFormatter localized = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.LONG)
    .withLocale(Locale.FRANCE);
```

Advantage: presentation matches the conventions of supported locales. Limitation: exact patterns can change when locale data updates, so it is unsuitable if an API requires punctuation-exact fixed output.

**B. Formatting with a pattern you write yourself**

```java
// Fixed field order, though month names are still affected by Locale.
DateTimeFormatter custom = DateTimeFormatter
    .ofPattern("EEEE, d MMMM uuuu",
               Locale.forLanguageTag("vi-VN"));
```

Advantage: direct control over field order, fields, and separators. Limitation: a hand-written pattern does not automatically become **natural phrasing in every language**. Order and grammar natural for Vietnamese may not fit Russian, Japanese, or French.

**Selection principle:** use `FormatStyle` when prioritizing the reader's regional conventions; use `ofPattern` when you have a very specific representation requirement and **already know the `Locale`**. For machine communication, standard ISO formatters are generally better than localized UI patterns.

## 6. Pattern symbols for day/month names

Symbols to remember in `DateTimeFormatter.ofPattern`:

| Symbol | Meaning | Usage guidance |
| --- | --- | --- |
| `E`, `EEE` | Abbreviated weekday name | Fri, ven., Th 6... depending on locale |
| `EEEE` | Full weekday name | Friday, vendredi, Thứ Sáu... |
| `EEEEE` | Narrow weekday name | May be a single letter or narrow form |
| `M` or `MM` | Numeric month | 11, 11 |
| `MMM` | Short month name in date context | Nov, nov., thg 11... |
| `MMMM` | Full month name in date context | November, novembre, ноября... |
| `L`, `LLL`, `LLLL` | Stand-alone month | Month name standing alone; may differ from `M` |
| `d`, `dd` | Day of month | 6 or 06 |
| `u`, `uuuu` | Proleptic year | 2026 |
| `H`, `HH` | 24-hour clock | 9 or 09 |
| `h`, `hh` | 12-hour clock | Pair with AM/PM `a` when needed |
| `a` | Localized AM/PM | Language-dependent |
| `e` / `c` | Localized / stand-alone day-of-week | Specialized use; check pattern letter count |

**Do not confuse letter case.** In `DateTimeFormatter`, `M` is **month**, whereas `m` is **minute**; `H` is 24-hour clock, `h` is 12-hour clock. One pattern typo can produce wrong output even while the code runs without errors.

For strict ISO date parsing, `uuuu` is usually simpler than `yyyy` when using `ResolverStyle.STRICT`: `u` is proleptic year, while `y` is year-of-era and may need an era to resolve a `LocalDate`. Do not blindly replace `uuuu` with `yyyy` when building a strict formatter.

## 7. `DayOfWeek` and `Month.getDisplayName(TextStyle, Locale)`

Beyond `DateTimeFormatter`, Java 8 lets you retrieve individual component names:

```java
// Illustrative snippet.
Locale vi = Locale.forLanguageTag("vi-VN");
String friday = DayOfWeek.FRIDAY
    .getDisplayName(TextStyle.FULL, vi);

String month = Month.NOVEMBER
    .getDisplayName(TextStyle.FULL, vi);
```

`TextStyle` has these forms:

| `TextStyle` | Semantics |
| --- | --- |
| `FULL` | Full name in normal context |
| `SHORT` | Short/abbreviated name |
| `NARROW` | Narrow form, often used when UI space is constrained |
| `FULL_STANDALONE` | Full name when the component **stands alone** |
| `SHORT_STANDALONE` | Short stand-alone name |
| `NARROW_STANDALONE` | Narrow stand-alone form |

`NARROW` is not guaranteed to be **unique**: multiple weekdays can share the same initial letter in a language. Never use it as an ID, key, or data needing to distinguish weekdays accurately. Use the `DayOfWeek` enum or defined numeric values for logic, then format the name only for UI display.

**Notable:** `TextStyle.FULL_STANDALONE` and pattern `LLLL` differ from `TextStyle.FULL`/`MMMM` in languages with grammatical declension.

## 8. Contextual vs. stand-alone month names: Russian example

Russian clearly illustrates the difference between "month name inside a date" and "month heading."

For **November 6, 2026**:

- When part of a date phrase: **“6 ноября 2026”** (context-dependent inflected month form).
- When the month name stands alone as a calendar header: **“ноябрь”**.

Java 8 provides the patterns:

```java
// Illustrative, date=LocalDate.of(2026,11,6).
Locale ru = Locale.forLanguageTag("ru-RU");

String inDate = date.format(
    DateTimeFormatter.ofPattern("d MMMM uuuu", ru));

String monthHeading = date.format(
    DateTimeFormatter.ofPattern("LLLL", ru));
```

**Do not replace `MMMM` with `LLLL` across every sentence**, because in inflected languages the stand-alone form can be ungrammatical inside a full date phrase. Conversely, `MMMM` may not be the natural month name for a heading without a day number.

In some locales the two forms are not distinguished or locale data may fall back, so both outputs can match. Design around **usage context** instead of expecting every locale to produce two distinct strings.

## 9. Program 2: weekday names, month names, and stand-alone forms

The file **`DayMonthTextDemo.java`** illustrates both Russian and Vietnamese.

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class DayMonthTextDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 6);
        Locale ru = Locale.forLanguageTag("ru-RU");
        Locale vi = Locale.forLanguageTag("vi-VN");

        String russianInDate = date.format(
            DateTimeFormatter.ofPattern("d MMMM uuuu", ru));

        String russianMonthStandalone = date.format(
            DateTimeFormatter.ofPattern("LLLL", ru));

        String russianMonthContext = date.format(
            DateTimeFormatter.ofPattern("MMMM", ru));

        String vietnameseFull = date.format(
            DateTimeFormatter.ofPattern("EEEE, d MMMM uuuu", vi));

        String vietnameseShort = date.format(
            DateTimeFormatter.ofPattern("EEE, d MMM uuuu", vi));

        String fridayVi = DayOfWeek.FRIDAY
            .getDisplayName(TextStyle.FULL, vi);

        String novemberRu = Month.NOVEMBER
            .getDisplayName(TextStyle.FULL_STANDALONE, ru);

        System.out.println("ruDate=" + russianInDate);
        System.out.println("ruContext=" + russianMonthContext);
        System.out.println("ruStandalone=" + russianMonthStandalone);
        System.out.println("ruMonthName=" + novemberRu);
        System.out.println("viDate=" + vietnameseFull);
        System.out.println("viShort=" + vietnameseShort);
        System.out.println("viFriday=" + fridayVi);

        if (russianInDate.isEmpty() || russianMonthStandalone.isEmpty()
                || vietnameseFull.isEmpty() || fridayVi.isEmpty()) {
            throw new AssertionError("localized text");
        }
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 DayMonthTextDemo.java
java DayMonthTextDemo
```

**Observed stdout:**

```text
ruDate=6 ноября 2026
ruContext=ноября
ruStandalone=ноябрь
ruMonthName=ноябрь
viDate=Thứ Sáu, 6 tháng 11 2026
viShort=Th 6, 6 thg 11 2026
viFriday=Thứ Sáu
PASS
```

**Explanation:**

1. `MMMM` in a date phrase produces `"ноября"`; stand-alone `LLLL` produces `"ноябрь"`.
2. `TextStyle.FULL_STANDALONE` gives the month name suitable for standalone display.
3. A pattern with commas placed by **you** does not necessarily match the natural `FULL` format chosen by the JDK.
4. `EEEE` gives the full weekday name; `EEE` gives the short form per locale data, which in this example is `"Th 6"`.
5. The strings above are observed output from the running JDK. Another JDK release might use different abbreviations, spacing, or capitalization and still be valid per its locale provider.

### When to use `getDisplayName` instead of formatting the whole date?

Use `getDisplayName` when the UI needs an **independent label** such as a calendar column header `"Thứ Hai"` or month title `"Tháng Mười Một"`. Use `DateTimeFormatter` for **full dates**, because manually concatenating weekday + day number + month name easily gets grammar or punctuation wrong across locales.

## 10. `Locale` in parsing: not just for output

If input data contains textual month names, the parser must know the `Locale`. For instance, `"6 novembre 2026"` is French; if the parser uses `Locale.US`, it cannot be expected to recognize `novembre`.

A formatter:

```java
// Illustrative.
DateTimeFormatter french = DateTimeFormatter
    .ofPattern("d MMMM uuuu", Locale.FRANCE)
    .withResolverStyle(ResolverStyle.STRICT);
```

can be used for both:

```java
String text = date.format(french);
LocalDate parsed = LocalDate.parse(text, french);
```

**`ResolverStyle.STRICT`** requires consistent calendar information, rejecting invalid dates instead of silently adjusting them. If the pattern includes **weekday name** alongside day/month/year, a weekday mismatch against the date should also be caught during strict parsing.

Several important parsing boundaries:

- `Locale` must match the language of the input text, not just take the server's default.
- The pattern must match the received text structure, including periods/commas/spaces.
- Month and weekday names depend on the locale data provider; if accepting free-form multilingual input, an explicit language policy or separate parser is needed.
- The default parser is not a language detector or normalizer for arbitrary custom abbreviations.
- Parsing does not fix missing time zones: a validly parsed `LocalDate` is still just a calendar date with no time zone.

### Should you parse UI strings from all locales directly with one formatter?

No. If a system supports multiple locales, each request must carry or derive a validated language from the user context. An English formatter is not a general-purpose multilingual parser.

When you control both producer and consumer over an API, exchange dates in ISO format rather than sending localized month names. Parsing text is a **UI or human-entry** requirement, not an optimal machine format.

## 11. Program 3: parsing French months and rejecting mismatched weekdays

The file **`LocaleParsingDemo.java`** demonstrates round-trip with the same `Locale`, wrong `Locale`, and weekday consistency checking with `STRICT`.

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class LocaleParsingDemo {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        LocalDate expected = LocalDate.of(2026, 11, 6);

        DateTimeFormatter french = DateTimeFormatter
            .ofPattern("d MMMM uuuu", Locale.FRANCE)
            .withResolverStyle(ResolverStyle.STRICT);

        String frenchText = expected.format(french);
        LocalDate parsed = LocalDate.parse(frenchText, french);

        boolean wrongLocaleRejected = false;
        try {
            LocalDate.parse(frenchText,
                DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.US));
        } catch (DateTimeParseException ex) {
            wrongLocaleRejected = true;
        }

        DateTimeFormatter strictEnglish = DateTimeFormatter
            .ofPattern("EEEE d MMMM uuuu", Locale.US)
            .withResolverStyle(ResolverStyle.STRICT);

        boolean weekdayConflictRejected = false;
        try {
            LocalDate.parse("Thursday 6 November 2026", strictEnglish);
        } catch (DateTimeParseException ex) {
            weekdayConflictRejected = true;
        }

        check(expected.equals(parsed), "localized round trip");
        check(wrongLocaleRejected, "wrong locale should fail");
        check(weekdayConflictRejected, "wrong weekday should fail");

        System.out.println("frText=" + frenchText);
        System.out.println("parsed=" + parsed);
        System.out.println("wrongLocaleRejected=" + wrongLocaleRejected);
        System.out.println(
            "weekdayConflictRejected=" + weekdayConflictRejected);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocaleParsingDemo.java
java LocaleParsingDemo
```

**Verified stdout:**

```text
frText=6 novembre 2026
parsed=2026-11-06
wrongLocaleRejected=true
weekdayConflictRejected=true
PASS
```

Note: `2026-11-06` is **Friday**, not Thursday. The strict parser catches when the weekday name conflicts with the calendar date in the same input.

### Should `equals` be used to compare dates after parsing?

Yes. `LocalDate.equals` compares date values, not formatted strings. That is the proper way to verify round-trips when formatted strings vary by `Locale`.

### What if flexible upper/lowercase needs to be accepted?

`DateTimeFormatterBuilder.parseCaseInsensitive()` is a current Java 8 API that can be added to a formatter **when the input policy permits**. Do not arbitrarily normalize or translate month names using `String.toLowerCase()` with the default locale; languages have different case-mapping rules. For validity-sensitive inputs, be explicit about flexibility and test it.

## 12. `Locale` and 12/24-hour time formatting

`Locale` also affects how time is represented:

```java
// Illustrative with LocalTime time=LocalTime.of(14,5).
DateTimeFormatter us = DateTimeFormatter
    .ofLocalizedTime(FormatStyle.SHORT)
    .withLocale(Locale.US);

DateTimeFormatter fr = DateTimeFormatter
    .ofLocalizedTime(FormatStyle.SHORT)
    .withLocale(Locale.FRANCE);
```

On a JDK using CLDR, `14:05` can display as `"2:05 PM"` for US and `"14:05"` for France. Do not hardcode `hh:mm a` for every locale if natural display is desired. Conversely, if a product requires **24-hour time regardless of locale**, you can use an explicit `HH:mm` pattern and document the UI policy.

### `Locale` does not replace `ZoneId`

`LocalTime.of(14, 5)` is only a wall-clock time; it does not know whether it is in the US or France. `withLocale(Locale.US)` **does not turn** 14:05 into New York time. If converting an instant across regions, use `Instant`/`ZonedDateTime` and a business-meaningful `ZoneId` first, then format.

### `FULL` time may require a time zone

Some `FULL` time formatters include a time-zone name field, and `LocalTime` does not provide that field. When formatting, the program may throw `DateTimeException`. This is why you must pick a temporal type matching the desired level of detail. If `FULL` datetime with a zone name is needed, pass a `ZonedDateTime` with the appropriate `ZoneId`.

## 13. Program 4: localized time and `FormatStyle.MEDIUM` datetime

File **`LocalizedTimeDemo.java`**:

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class LocalizedTimeDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalTime time = LocalTime.of(14, 5);
        LocalDateTime local = LocalDateTime.of(2026, 11, 6, 14, 5);

        DateTimeFormatter usShort =
            DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(Locale.US);
        DateTimeFormatter frShort =
            DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)
                .withLocale(Locale.FRANCE);
        DateTimeFormatter viDateTime =
            DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
                .withLocale(Locale.forLanguageTag("vi-VN"));

        boolean fullNeedsZone = false;
        try {
            time.format(DateTimeFormatter
                .ofLocalizedTime(FormatStyle.FULL)
                .withLocale(Locale.US));
        } catch (DateTimeException ex) {
            fullNeedsZone = true;
        }

        check(fullNeedsZone, "full localized time generally needs zone");

        System.out.println("usShortTime=" + time.format(usShort));
        System.out.println("frShortTime=" + time.format(frShort));
        System.out.println(
            "viMediumDateTime=" + local.format(viDateTime));
        System.out.println(
            "fullTimeWithoutZoneRejected=" + fullNeedsZone);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocalizedTimeDemo.java
java LocalizedTimeDemo
```

**Stdout observed in the test environment** (the US line may contain a narrow Unicode space before `PM`):

```text
usShortTime=2:05 PM
frShortTime=14:05
viMediumDateTime=14:05:00 6 thg 11, 2026
fullTimeWithoutZoneRejected=true
PASS
```

**Note when copying results:** do not assume from visual appearance that whitespace is always an ASCII space; locale data may use non-breaking space, narrow no-break space, or other Unicode characters. Do not arbitrarily compare against hand-written expected strings when an application must support multiple JDKs/locale providers.

The program demonstrates that:

1. `SHORT` time can differ between 12-hour and 24-hour formats depending on `Locale`.
2. `MEDIUM` datetime combines date and time per the locale's convention, rather than merely concatenating two arbitrary formats.
3. `FULL` time from `LocalTime` can fail due to missing zone; in the test context, this behavior is explicitly asserted.
4. No time-zone conversion takes place in the `withLocale` call.

## 14. Weekday names, week-start conventions, and `WeekFields`

Beyond **displaying weekday names**, `Locale` can also affect week numbering and how "week 1" is determined.

Java 8 provides `WeekFields.of(locale)`:

- `getFirstDayOfWeek()` returns the first day of the week per locale convention.
- `getMinimalDaysInFirstWeek()` returns the minimum number of days required in the first week.
- `weekBasedYear()` and `weekOfWeekBasedYear()` provide week fields under the corresponding convention.

Common conventions:

- US: weeks typically start on **Sunday**, minimum **1 day** to form week 1.
- France: weeks typically start on **Monday**, minimum **4 days** to form week 1.

This **does not change the actual `DayOfWeek` value of the date**. 2021-01-01 is Friday in both locales. However, when computing **week-based-year**, the two locales can produce different week-years.

**Do not confuse `DayOfWeek.getValue()` with a localized weekday number.** `DayOfWeek.MONDAY.getValue()` is 1 under ISO; that does not mean every locale's UI treats Monday as the first day of the week. When localized weeks are needed, use `WeekFields`.

## 15. Program 5: US and France week conventions

File **`WeekFieldsLocaleDemo.java`**:

```java
import java.time.*;
import java.time.format.*;
import java.time.temporal.*;
import java.util.*;

public class WeekFieldsLocaleDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        WeekFields us = WeekFields.of(Locale.US);
        WeekFields fr = WeekFields.of(Locale.FRANCE);
        LocalDate yearBoundary = LocalDate.of(2021, 1, 1);

        check(us.getFirstDayOfWeek() == DayOfWeek.SUNDAY,
              "US starts Sunday");
        check(fr.getFirstDayOfWeek() == DayOfWeek.MONDAY,
              "France starts Monday");
        check(us.getMinimalDaysInFirstWeek() == 1,
              "US min days");
        check(fr.getMinimalDaysInFirstWeek() == 4,
              "France min days");

        int usWeekYear = yearBoundary.get(us.weekBasedYear());
        int frWeekYear = yearBoundary.get(fr.weekBasedYear());
        check(usWeekYear == 2021, "US week year");
        check(frWeekYear == 2020, "FR week year");

        System.out.println("usFirst=" + us.getFirstDayOfWeek());
        System.out.println("frFirst=" + fr.getFirstDayOfWeek());
        System.out.println(
            "usMinDays=" + us.getMinimalDaysInFirstWeek());
        System.out.println(
            "frMinDays=" + fr.getMinimalDaysInFirstWeek());
        System.out.println("usWeekYear=" + usWeekYear);
        System.out.println("frWeekYear=" + frWeekYear);
        System.out.println("date=" + yearBoundary);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 WeekFieldsLocaleDemo.java
java WeekFieldsLocaleDemo
```

**Verified stdout:**

```text
usFirst=SUNDAY
frFirst=MONDAY
usMinDays=1
frMinDays=4
usWeekYear=2021
frWeekYear=2020
date=2021-01-01
PASS
```

Weekly reporting applications can produce different results at **year boundaries** if they use the viewer's locale to determine the week-based-year. Therefore, ask: "which standard defines the report's week?" You can use **fixed ISO rules** or the `WeekFields` of a business locale; never arbitrarily apply the browser's locale to financial figures and cause the same data to fall into two different reporting periods.

This choice relates to `Locale` and regional conventions, yet it is not a matter of "translating weekday names": it affects **data grouping** and requires an explicit business policy.

## 16. Default `Locale`: risk of differing tests and environments

If no `Locale` is specified:

```java
// Illustrative: Locale context depends on environment.
DateTimeFormatter formatter =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL);
```

the formatter uses the default `Locale` for formatting at creation time. This `Locale` can differ across developer machines, CI, servers, containers, or user devices. Consequently, code can display different month/weekday names without any change in date-time logic.

### Writing with explicit semantics

```java
Locale userLocale = Locale.forLanguageTag("vi-VN");
DateTimeFormatter formatter =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
        .withLocale(userLocale);
```

For multilingual products, `Locale` should come from user settings or application rules rather than depending accidentally on the host server.

**Do not use `Locale.setDefault(...)` as a per-request language switch in web apps.** That mutates process-wide state and can affect other requests/threads. Keep the user's `Locale` in request data and pass it explicitly when formatting.

With JDK defaults, one can distinguish `Locale.getDefault(Locale.Category.FORMAT)` and `Locale.getDefault(Locale.Category.DISPLAY)`. Choosing a specific `Locale` via `withLocale` reduces dependence on those defaults.

## 17. `DateTimeFormatter` is immutable and thread-safe

`DateTimeFormatter` is designed to be **immutable and safe for sharing across threads**. Therefore, one formatter can be reused for the same locale/style:

```java
// Illustrative code inside an application class.
private static final DateTimeFormatter DATE_FR =
    DateTimeFormatter
        .ofLocalizedDate(FormatStyle.MEDIUM)
        .withLocale(Locale.FRANCE);
```

There is no need to recreate the formatter in every loop iteration when locale/style are fixed. With many locales, formatters can be cached by locale and style, provided there is a proper memory/scope policy; do not build an unbounded cache simply because all client language tags are valid.

`withLocale(locale)` returns **a new formatter** without changing the original formatter. Similarly, `LocalDate.format(formatter)` only produces a string representation without mutating `LocalDate`.

### When to create a new formatter?

- When the locale changes per user.
- When style changes between a full screen and a compact list.
- When business logic needs a different pattern.
- When you want a different resolver style for parsing or need to attach a zone to the formatter.

Do not synchronize an already-immutable formatter as if it were mutable; what matters is **not mixing request state** into a shared object.

## 18. `FormatStyle` varies with JDK locale data

Month/day names, punctuation, spaces, abbreviations, and some conventions can come from **CLDR** data or the locale provider used by the JDK. Consequently:

- One JDK might display `"Thứ Sáu"`, while another changes an abbreviation.
- Whitespace between time and AM/PM can be a special Unicode character.
- An abbreviated month may or may not have a trailing period depending on locale.
- Day/month/year ordering and punctuation should be treated as **locale provider formatting**, not an invariant canonical application string.
- Rare locales may have limited data or fall back.

**Do not build character-by-character snapshot tests across every JDK and treat every difference as a logic bug.** If a product requires identical presentation everywhere, control the locale data version or use product-managed patterns/localization resources. Conversely, custom patterns must be checked grammatically per language.

The examples in this article print actually observed outputs. Output is evidence of one environment, not a byte-for-byte invariant standard.

## 19. Multilingual UI: `FormatStyle` or separate translation resources?

`FormatStyle` solves **date-times by local convention**, not the product's entire i18n.

For example:

- `"Created on {date}"` is a **message template**, requiring an appropriate localization/resource message system.
- The `{date}` value can be produced by a `Locale`-aware formatter.
- `"Today"`, `"Tomorrow"`, `"Yesterday"` buttons are **relative labels**; `FormatStyle` is not expected to translate them into the product's desired phrasing.
- A calendar screen with month titles uses `Month.getDisplayName(TextStyle.FULL_STANDALONE, locale)`, while full dates use a contextual formatter.
- A machine report or API should use a clear technical date format rather than letting the logged-in user's language alter the schema.

One way to structure this:

1. Domain stores `LocalDate` or `Instant` with true semantics.
2. Presentation receives the viewer's `Locale`.
3. Labels/translated sentences use resource bundles/localization tools.
4. Date-time components use `DateTimeFormatter` with the appropriate `Locale` and style.
5. API/storage use types or ISO strings per contract, never taking UI text as the data source.

## 20. `DateTimeFormatter` does not automatically handle time zones and DST

If you have `LocalDateTime.of(2026, 11, 6, 9, 30)`, choosing `Locale.FRANCE` does not make that date-time an instant in France. `Locale` only affects **formatting**.

When needing to present a real event at a location:

```java
// Illustrative code with Instant event.
ZoneId eventZone = ZoneId.of("Europe/Paris");
ZonedDateTime localizedMoment = event.atZone(eventZone);

String text = localizedMoment.format(
    DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.FULL)
        .withLocale(Locale.FRANCE));
```

**`ZoneId`** determines local time and DST rules, whereas **`Locale`** determines language/presentation. The two can differ: an English-UI user viewing an event in Paris, or a Vietnamese-UI user checking a schedule in Berlin.

Do not use `Locale` to guess `ZoneId`: a country can span multiple time zones, users travel, and a language can be spoken outside its country of origin.

## 21. When to use ISO instead of localized formats?

| Context | Typically suitable choice | Reason |
| --- | --- | --- |
| Display date in regional UI | `ofLocalizedDate(FormatStyle...)` + `Locale` | Readable per user conventions |
| Display full weekday name | `DayOfWeek.getDisplayName` or pattern `EEEE` | Language-specific name |
| Calendar month header | `Month.getDisplayName(FULL_STANDALONE, locale)` | Stand-alone month context |
| Input date with month name | Formatter with explicit `Locale` and resolver | Parser understands month names |
| API passing calendar dates only | `DateTimeFormatter.ISO_LOCAL_DATE` | Stable, well-defined ISO string |
| API passing `Instant` | ISO UTC string with `Z` | No time-zone ambiguity |
| Store `LocalDate` in domain | `LocalDate` type | No semantics lost to `String` |
| Query/sort dates | Compare `LocalDate`/`Instant` values | Never compare month names or UI strings |
| Official weekly reports | `WeekFields` per chosen rules | Avoid period divergence by UI `Locale` |

If an API transfers the ISO date `2026-11-06` and the user wants a French UI, the UI layer can parse it into `LocalDate` and format it with `Locale.FRANCE`. Machine data need not change every time the user switches languages.

## 22. Common mistakes and fixes

| Mistake | Consequence | Fix direction |
| --- | --- | --- |
| Thinking `Locale` is a time zone | Displays wrong regional time | Separate `ZoneId` and `Locale` |
| Omitting `Locale` | Output depends on server/JVM | `withLocale(userLocale)` |
| Calling `Locale.setDefault` per request | Process-wide state; affects other threads | Pass `Locale` explicitly |
| Comparing `dd/MM/yyyy` strings to sort dates | Lexicographical order is not calendar order | Parse `LocalDate` then compare |
| Using `FormatStyle` as an API format | Strings vary by locale/provider | Use ISO / explicit contract |
| Thinking `FULL`/`MEDIUM`/`SHORT` always have fixed patterns | Punctuation/text/spacing vary | Treat them as formatting detail levels |
| Using `MMMM` for stand-alone month names in every language | Wrong grammatical inflection | Use `LLLL`/`FULL_STANDALONE` when appropriate |
| Using `LLLL` inside full date phrases in every language | May be ungrammatical in context | Use `MMMM`/`FormatStyle` |
| Using `NARROW` as weekday identifier | Multiple weekdays share the narrow letter | Use `DayOfWeek` enum |
| Parsing month names with the wrong `Locale` | `DateTimeParseException` | Match input's `Locale` |
| Using `yyyy` unconditionally with STRICT | Year-of-era may lack era | Use `uuuu` when appropriate |
| Formatting `FULL` time from zoneless `LocalTime` | May lack fields required by formatter | Pick a zoned type or suitable style |
| Testing exact localized output literals across all JDKs | Brittle tests due to CLDR/spacing | Test semantics; pin provider if needed |
| Assuming US and France have the same week start | Week periods/year boundaries differ | `WeekFields.of(locale)` or fixed ISO |
| Not checking time zone in local reports | Right language, wrong instant | Resolve `Instant` with `ZoneId` before formatting |
| Using pattern `mm` to represent month | `m` is minute, not month | Use `MM` |
| Using pattern `hh` while forgetting AM/PM | 12-hour ambiguity | Use `h:mm a` or 24-hour `HH:mm` |
| Building date strings by joining weekday and month names | Wrong punctuation/grammar by locale | Prefer localized formatter for the whole date |
| Thinking `java.time` formatters cannot be shared | Unnecessary allocations/synchronization | `DateTimeFormatter` is immutable, thread-safe |

## 23. Localized formatting test matrix

A good test suite should cover both **date semantics** and **locale formats**.

| Test case | What to verify |
| --- | --- |
| Fixed `LocalDate`, `en-US` `FULL` | Contains weekday/month names per locale provider |
| Same `LocalDate`, `fr-FR` `FULL` | Date semantics unchanged |
| Same `LocalDate`, `vi-VN` `FULL` | Diacritic Vietnamese display suits environment |
| `FULL`/`MEDIUM`/`SHORT` | Detail level varies by locale |
| Patterns `EEEE` and `EEE` | Full and short weekday names per locale |
| Patterns `MMMM` and `LLLL` | Contextual vs. stand-alone |
| `TextStyle.FULL`/`NARROW` | Do not use narrow as ID |
| French input with month name | Parses with `Locale.FRANCE` to same `LocalDate` |
| French input parsed with `Locale.US` | Rejects or reports error per contract |
| Weekday mismatching date | STRICT parser detects conflict |
| `LocalTime` `14:05` `en-US` | Displays 12-hour per provider convention |
| `LocalTime` `14:05` `fr-FR` | Displays 24-hour per provider convention |
| `FULL` time missing zone | Verify `DateTimeException` when formatter needs zone |
| `ISO_LOCAL_DATE` | String `2026-11-06` independent of UI locale |
| `WeekFields` US/France | Different week start, minimal days, week-based-year |
| Year start/end dates | Week-based-year may differ from calendar year |
| Different server default `Locale` | Logic unchanged when `Locale` passed explicitly |
| JDK locale data version changes | Business rules do not break over punctuation |
| Different time zone, same `Locale` | `ZoneId` handles instant, `Locale` handles presentation |
| Unicode spacing before AM/PM | Do not assume all spaces are ASCII |
| Storage/API round-trip | Do not use localized text as canonical data |

Test classification:

- **Unit tests on types and logic**: compare `LocalDate`, parse round-trips, `DayOfWeek`/`Month` enums, selected `WeekFields`.
- **Integration/snapshot tests on presentation**: assert exact strings when the JDK/CLDR environment is pinned.
- **Cross-runtime tests**: do not treat punctuation or abbreviation differences across locale providers as bugs if semantics hold and the product has no absolute string constraint.

## 24. Practice exercises

**Exercise 1 — same date, three languages.**  
Need to display 2026-11-06 for US, France, and Vietnam in `FULL`. Should you create three different date objects?

**Answer:** No. Create one `LocalDate.of(2026, 11, 6)` and format it three times with `FormatStyle.FULL` formatters for each `Locale`. The underlying data does not change.

**Exercise 2 — Russian calendar heading.**  
Need to print the month name "November" standing alone in Russian. Use `MMMM` or `LLLL`?

**Answer:** For a month heading context, consider `LLLL` or `Month.NOVEMBER.getDisplayName(TextStyle.FULL_STANDALONE, ru)`. Inside a date phrase like "November 6," `MMMM` can produce a different grammatical form.

**Exercise 3 — parsing `"6 novembre 2026"`.**  
An API receives French text input; which formatter should be used?

**Answer:** Use `DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.FRANCE)` with an explicit resolver policy, then `LocalDate.parse`. Do not use the server's default locale when the input is known to be French.

**Exercise 4 — machine-readable date.**  
An endpoint returns a date string to multiple clients. Should it return `"Thứ Sáu, 6 tháng 11, 2026"` according to the caller's language?

**Answer:** Usually no if it is machine data. Use a typed date or ISO string `2026-11-06` per contract; clients format for presentation themselves.

**Exercise 5 — same Vietnamese UI, two regions.**  
Two events happen in Tokyo and Berlin; the UI uses Vietnamese `Locale` for both. Is `Locale` enough to display the exact local time?

**Answer:** No. You need each event's `ZoneId` to convert the `Instant` to local time, and then use the Vietnamese `Locale` to format.

**Exercise 6 — AM/PM.**  
A screen always wants 24-hour time regardless of `Locale`. Should you just use `FormatStyle.SHORT`?

**Answer:** Not reliably, because `SHORT` in some locales uses 12-hour time. Use pattern `HH:mm` or a product-controlled formatter configuration, and test it.

**Exercise 7 — start of week.**  
A weekly report must follow the ISO standard, yet the user has `Locale.US`. Should you take `WeekFields.of(Locale.US)` to bucket reporting periods?

**Answer:** No if the reporting contract is ISO. Use `WeekFields.ISO` or the agreed week policy; UI `Locale` must not alter business figures.

**Exercise 8 — testing output before `PM`.**  
A unit test compares against `"2:05 PM"`, while the JDK outputs a kind of non-breaking space. What should change?

**Answer:** If testing only formatting logic, avoid exact string matching without pinning the provider; if exact output is required, standardize/pin the locale data source or define a product-specific pattern. Do not conclude the date/time object is wrong.

## 25. Self-check questions

**1. Does `Locale` automatically change the date of a `LocalDate`?**  
No. `Locale` determines presentation and related conventions; `LocalDate` keeps the same value.

**2. Does `Locale.FRANCE` automatically select `Europe/Paris`?**  
No. `Locale` and `ZoneId` are two distinct pieces of information.

**3. Is `FormatStyle.FULL` a fixed string pattern across all locales?**  
No. It describes a level of detail; the actual pattern is decided by locale data.

**4. Why should you call `withLocale`?**  
So output does not depend on the server/JVM default locale and matches the viewer's context.

**5. How does `EEEE` differ from `EEE`?**  
`EEEE` uses the full weekday name; `EEE` uses the locale's abbreviated form.

**6. Why can `MMMM` and `LLLL` differ?**  
One is the month form in a date context, the other is the stand-alone form; some languages have grammatical declension.

**7. Can `NARROW` be used as a weekday identifier key?**  
No, because narrow labels may not be unique.

**8. What is needed to parse a French month name?**  
`Locale.FRANCE` or a `Locale` matching the input language, along with an appropriate pattern and resolver.

**9. Can a weekday mismatching the day/month/year be detected?**  
Yes, when the parser includes the relevant fields and uses a strict resolver.

**10. Why does a locale-dependent `WeekFields` affect numerical reports?**  
Because week-start and week-1 rules differ, which can shift the week-based-year at year boundaries.

**11. Which format should be used for an API passing dates only?**  
Typically `ISO_LOCAL_DATE`, e.g. `2026-11-06`, if the API contract uses ISO.

**12. Is `DateTimeFormatter` safe to reuse across threads?**  
Yes. It is immutable and thread-safe per the Java 8 API.

## Official Java Documentation

- [Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): localized factories, `ofPattern`, `withLocale`, and pattern letters.
- [Java SE 8 — FormatStyle](https://docs.oracle.com/javase/8/docs/api/java/time/format/FormatStyle.html): `FULL`, `LONG`, `MEDIUM`, `SHORT`.
- [Java SE 8 — TextStyle](https://docs.oracle.com/javase/8/docs/api/java/time/format/TextStyle.html): `FULL`/`SHORT`/`NARROW` and `STANDALONE` variants.
- [Java SE 8 — DateTimeFormatterBuilder](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatterBuilder.html): `parseCaseInsensitive`, building specialized formatters.
- [Java SE 8 — Locale](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.html): `Locale`, language tag, `FORMAT`/`DISPLAY` defaults.
- [Java SE 8 — LocalDate](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDate.html), [LocalTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalTime.html), [LocalDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDateTime.html): format-independent date-time data.
- [Java SE 8 — DayOfWeek](https://docs.oracle.com/javase/8/docs/api/java/time/DayOfWeek.html), [Month](https://docs.oracle.com/javase/8/docs/api/java/time/Month.html): retrieving localized names.
- [Java SE 8 — WeekFields](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/WeekFields.html): week fields by locale convention.
- [Java SE 8 — ResolverStyle](https://docs.oracle.com/javase/8/docs/api/java/time/format/ResolverStyle.html): `STRICT`/`SMART`/`LENIENT` when resolving parsed fields.

**Remember:** use `Locale` to determine **language and presentation conventions**, `FormatStyle` to choose **localized detail level**, `TextStyle`/`MMMM`/`LLLL` to display **context-appropriate weekday and month names**, and `DateTimeFormatter` for immutable, thread-safe formatting/parsing. Keep temporal types in the domain and format only at the UI boundary; use explicit ISO for machine communication; never confuse `Locale` with `ZoneId`, never rely on localized strings as keys/sort values, and control locale provider/JDK effects in snapshot tests.