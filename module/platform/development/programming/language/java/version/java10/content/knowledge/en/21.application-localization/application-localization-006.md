# Distinguishing `DateTimeFormatter.localizedBy(Locale)` from `withLocale(Locale)` in Java 10+

## 1. Two methods that both take `Locale` but have different contracts

When formatting dates and times for users across multiple countries, applications often need to change month/weekday language, formatting patterns, calendar system, numbering system, and time zone. `java.time.format.DateTimeFormatter` has two methods that are very easy to confuse:

```java
DateTimeFormatter a = formatter.withLocale(locale);
DateTimeFormatter b = formatter.localizedBy(locale);
```

This snippet illustrates calls **inside a method**, with `formatter` and `locale` already declared with the proper types.

**Core difference:**

- **`withLocale(locale)`:** returns a new formatter with the **Locale used to look up localized text or formatting patterns**. It stores the passed locale **without automatically configuring chronology (calendar system), time zone, and decimal style from Unicode locale extensions**.
- **`localizedBy(locale)`:** also returns a new formatter using that Locale, **while applying appropriate localized values for calendar/chronology, numbering/decimal style, region, and time zone**. These values can **override configuration already present** on the formatter.

`DateTimeFormatter.localizedBy(Locale)` was introduced in **Java 10** and **still applies in modern Java**; `withLocale(Locale)` has existed since Java 8 and remains in use.

Neither method **mutates the original formatter** because `DateTimeFormatter` is immutable. However, they are not two interchangeable ways of writing the same configuration transformation.

## 2. Quick comparison table

| Property | `withLocale(Locale)` | `localizedBy(Locale)` |
| --- | --- | --- |
| Sets `Locale` on formatter | Yes | Yes |
| Affects month/weekday names and localized text/patterns | Yes, when the formatter uses that info | Yes, when the formatter uses that info |
| Automatically applies Unicode calendar `u-ca-...` to `getChronology()` | **No** | **Yes**, if the extension is supported |
| Automatically applies Unicode numbering `u-nu-...` to `getDecimalStyle()` | **No** | **Yes**, if the extension is supported |
| Automatically applies Unicode timezone `u-tz-...` to `getZone()` | **No** | **Yes**, if the extension is supported |
| Uses region `u-rg-...` when inferring calendar/numbering | Does not proactively alter extension overrides | Can apply region override per contract |
| Updates `DecimalStyle` from an ordinary Locale | No; keeps the formatter's existing decimal style | Can create a localized decimal style |
| Can overwrite previously set chronology/zone/decimal style | Not solely from changing Locale | **Yes**, depending on extensions and locale |
| Call order with `withChronology`, `withZone`, `withDecimalStyle` | Only sets locale; less surprising for other overrides | **Important**: later calls can win |
| Mutates the original instance | No | No |
| Available since | Java 8 | **Java 10** |

Do not oversimplify by saying "`withLocale` only changes language" and "`localizedBy` changes everything in every case." **Which parts of a formatter change depends on the locale, Unicode extensions, provider data, and the formatter type in use.** The difference lies in the **contract for applying overrides**, not a promise that every field always changes.

## 3. Context: `Locale` and Unicode locale extensions

`java.util.Locale` carries language, script, region, variant, and extension information. For date-time handling, important Unicode extensions include:

| Extension in BCP 47 | Meaning | Potential effect in `localizedBy` |
| --- | --- | --- |
| `u-ca-buddhist` | Buddhist calendar system | Selects the appropriate chronology, e.g., `ThaiBuddhistChronology` |
| `u-ca-japanese` | Japanese calendar system | Selects Japanese chronology if supported |
| `u-nu-thai` | Thai numbering system | Configures `DecimalStyle`/numbering system |
| `u-nu-latn` | Latin numbering system | Configures Latin digit rendering when supported |
| `u-tz-usnyc` | Time zone identifier for New York | May set `America/New_York` as zone override |
| `u-rg-gbzzzz` | Region override for Great Britain | May influence calendar/number formatting defaults by region |

Examples creating locales from tags:

```java
Locale buddhist = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist");
Locale thaiDigits = Locale.forLanguageTag(
        "en-US-u-nu-thai");
Locale newYork = Locale.forLanguageTag(
        "en-US-u-tz-usnyc");
```

These are statements inside a method and require importing `java.util.Locale`.

**How to think about it:** `Locale` itself stores/expresses a **request for localization conventions**. It **does not automatically alter** an existing `DateTimeFormatter`. You must call a formatter API to attach the locale and decide whether extensions apply to chronology, zone, and decimal style.

`Locale.forLanguageTag` only parses a **BCP 47 tag**; it does not guarantee every extension value is supported by the formatter, CLDR provider, or JDK version. With untrusted configuration sources, also validate tags with Builder or an appropriate validation mechanism before use.

## 4. `withLocale(Locale)`: changing locale to select text and patterns

A formatter can be created using a **localized date style**:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG);

DateTimeFormatter vietnamese = formatter.withLocale(
        Locale.forLanguageTag("vi-VN"));

DateTimeFormatter english = formatter.withLocale(
        Locale.US);
```

This example is inside a method; it requires importing `DateTimeFormatter`, `FormatStyle`, and `Locale`.

When formatting a `LocalDate`, month names and patterns are selected based on the corresponding locale—such as day–month–year ordering and spelled-out month names. Because locale data can differ across JDKs/providers, **do not hardcode a specific localized output string** in cross-environment tests unless data versions are pinned.

`withLocale` also takes effect on formatters built with `DateTimeFormatter.ofPattern("d MMM uuuu")`: the `MMM` token resolves month names per the Locale. However, a **fixed pattern** such as `"uuuu-MM-dd"` does not automatically reorder its fields just because of `withLocale(Locale.FRANCE)`.

**What `withLocale` does not do:** if the locale carries `u-ca-buddhist` or `u-tz-usnyc`, it **does not automatically assign** them to `getChronology()` or `getZone()`; likewise `u-nu-thai` does not automatically replace `DecimalStyle`. Per Javadoc, extensions may be used later during **text processing**, rather than being converted directly into the overrides above.

This is helpful when the application intentionally preserves **ISO chronology**, **UTC zone**, or **a standardized decimal style**, and only wants to localize text/patterns.

## 5. `localizedBy(Locale)`: applying deeper localization configuration

API signature:

```java
public DateTimeFormatter localizedBy(Locale locale)
```

Introduced in **Java 10**. The Javadoc describes this as returning a copy of the formatter with localized values from **locale, calendar, region, decimal style, and/or timezone**, potentially **superseding** values on the current formatter.

Basic example:

```java
var base = DateTimeFormatter.ofPattern("uuuu-MM-dd")
        .withChronology(IsoChronology.INSTANCE);

var locale = Locale.forLanguageTag("th-TH-u-ca-buddhist");

var with = base.withLocale(locale);
var localized = base.localizedBy(locale);

// with.getChronology().getId()      -> "ISO"
// localized.getChronology().getId() -> "ThaiBuddhist"
```

This illustrative snippet requires importing `DateTimeFormatter`, `IsoChronology`, and `Locale`.

**Why do they differ?**

- `base` explicitly set chronology to `IsoChronology`.
- `withLocale` preserves that ISO chronology even though the locale has `u-ca-buddhist`.
- `localizedBy` picks up the calendar request from the Unicode extension and **overrides** the chronology to Thai Buddhist.

Using `LocalDate.of(2024, 2, 3)`:

```java
LocalDate date = LocalDate.of(2024, 2, 3);

System.out.println(with.format(date));
// 2024-02-03

System.out.println(localized.format(date));
// 2567-02-03
```

The output above was verified in the runnable Java example in Section 12. The years differ due to **calendar-system interpretation**: the same ISO date 2024-02-03 is represented as year 2567 in the Buddhist calendar. **The date data inside `LocalDate` is not modified.**

This is a difference in **date-time semantics**, not merely translating month names.

## 6. Unicode `ca` example: the calendar can change

`DateTimeFormatter` provides related methods:

- `getChronology()`: returns the current chronology override, or `null` if none.
- `withChronology(Chronology)`: returns a new formatter with the chronology override set.
- `withLocale(Locale)`: sets locale without automatically setting chronology from `u-ca`.
- `localizedBy(Locale)`: can set chronology from the Unicode calendar extension.

With the Buddhist calendar:

```java
var locale = Locale.forLanguageTag("th-TH-u-ca-buddhist");

var original = DateTimeFormatter.ofPattern("uuuu-MM-dd")
        .withChronology(IsoChronology.INSTANCE);

var one = original.withLocale(locale);
var two = original.localizedBy(locale);

System.out.println(one.getChronology().getId()); // ISO
System.out.println(two.getChronology().getId()); // ThaiBuddhist
```

**Do not confuse chronology with Locale:**

- Locale `th-TH` is a language and region selection.
- Extension `u-ca-buddhist` requests the Buddhist calendar system.
- Chronology is a `java.time.chrono.Chronology` object defining how date fields are interpreted by calendar rules.
- Formatting or parsing a date with a chronology override can affect year, era, month, etc., and conversion outcomes.

**Testing note:** avoid asserting only month-name strings, as localized text depends on the provider. Inspecting `getChronology()` and key fields cleanly distinguishes the two methods' behaviors. If business formatting requires ISO/Gregorian, apply `withChronology(IsoChronology.INSTANCE)` **after** `localizedBy`, or use `withLocale` when only localized text is needed.

## 7. Unicode `nu` example: numbering system and `DecimalStyle`

`DecimalStyle` holds the symbols needed for formatting numbers, including **zero digit**, positive/negative signs, and decimal separator. `DateTimeFormatter.getDecimalStyle()` reports the current decimal style.

With the tag:

```java
var thaiDigits = Locale.forLanguageTag(
        "en-US-u-nu-thai");

var base = DateTimeFormatter.ofPattern("uuuu")
        .withDecimalStyle(DecimalStyle.STANDARD);

var with = base.withLocale(thaiDigits);
var localized = base.localizedBy(thaiDigits);

System.out.println(
        Integer.toHexString(with.getDecimalStyle().getZeroDigit()));
// 30  => U+0030 (ASCII digit 0)

System.out.println(
        Integer.toHexString(localized.getDecimalStyle().getZeroDigit()));
// e50 => U+0E50 (Thai digit ๐)
```

This snippet is inside a method; import `DateTimeFormatter`, `DecimalStyle`, `Locale`.

**Explanation:**

- `withLocale` does not alter the existing `DecimalStyle.STANDARD`; the zero digit remains `'0'`, Unicode code point `U+0030`.
- `localizedBy` applies the numbering system per `u-nu-thai`; the zero digit becomes the Thai character `U+0E50` on JDKs with supporting data.
- Digits rendered when formatting and digits recognized when parsing can differ according to decimal style.

For formatters requiring a fixed digit set—such as formatting technical identifiers or machine-to-machine payloads—decide explicitly **whether the `nu` extension should be allowed to alter representation**.

Also note: `localizedBy` can change `DecimalStyle` for an **ordinary locale** even without `u-nu`. For example, `Locale.FRANCE` typically uses a comma as its decimal separator. In Java 24 verification, `withLocale(Locale.FRANCE)` kept `getDecimalStyle().getDecimalSeparator()` as `U+002E` (the dot from the initial style), whereas `localizedBy(Locale.FRANCE)` set `U+002C` (comma).

**Do not assume every locale changes the zero digit:** many locales share ASCII digits. Check the exact property needed rather than judging solely by one formatted date's appearance.

## 8. Unicode `tz` example: changing time zone

A formatter can be assigned an explicit time zone via `withZone(ZoneId)`. Changing only the Locale with `withLocale` **does not alter** that time zone override. However, `localizedBy` can read `u-tz-...` and update the zone.

```java
var locale = Locale.forLanguageTag(
        "en-US-u-tz-usnyc");

var base = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm")
        .withZone(ZoneId.of("UTC"));

var with = base.withLocale(locale);
var localized = base.localizedBy(locale);

System.out.println(with.getZone().getId());
// UTC

System.out.println(localized.getZone().getId());
// America/New_York
```

With a fixed instant:

```java
Instant instant = Instant.parse("2024-01-01T00:00:00Z");

System.out.println(with.format(instant));
// 2024-01-01 00:00

System.out.println(localized.format(instant));
// 2023-12-31 19:00
```

This snippet needs imports for `Instant`, `ZoneId`, `DateTimeFormatter`, and `Locale`. The example was verified on JDK 24 with the supported `tz-usnyc` tag pointing to `America/New_York`. Because January is winter in New York (UTC-05:00), the instant `00:00Z` corresponds to `19:00` on the previous day.

**Do not confuse a zone with a fixed offset:** `ZoneId.of("America/New_York")` carries zone rules and daylight saving transitions from tzdb, whereas a specific `ZoneOffset` is just a fixed offset. Formatting must operate on a temporal carrying **instant information or sufficient zone/time fields**, and may require a zone override. The example uses `Instant` because it unambiguously represents a point on the timeline.

When an application requires **always UTC** for logs or machine-to-machine formats, do not let Unicode `tz` accidentally overwrite a pinned zone. In such cases, use `withLocale`, or call `withZone(UTC)` **after** `localizedBy`.

## 9. Unicode `rg` and precedence of `ca`/`nu`

The `rg` extension is a **region override** in Unicode locale keywords; for instance, `u-rg-gbzzzz` selects the GB region for services supporting regional overrides.

The `localizedBy` Javadoc specifies that when a locale carries `ca`, `nu`, `rg`, and/or `tz` extensions, chronology, numbering system, or time zone may be set from those extensions. If both `ca` and `rg` are supplied:

- **`ca` takes precedence** over any chronology value that might be implicitly inferred from `rg`.
- Similarly, **`nu` takes precedence** over any numbering system that might be implicitly inferred from `rg`.

Do not write ad-hoc rules like "region always beats calendar" or "seeing `rg` forces `ZoneId` to change" without consulting the API contract. `rg` represents a regional override; exact affected fields depend on how localization is applied.

Example used to **test semantics** rather than hardcode provider-specific output:

```java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai-rg-gbzzzz");

DateTimeFormatter f =
        DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .localizedBy(locale);

// Check chronology/decimal style against actual supported values:
// f.getChronology(), f.getDecimalStyle()
```

For business requirements demanding a specific calendar or numbering system, **test the formatter's properties directly** and place explicit overrides at the final step rather than relying implicitly on regional configuration.

## 10. Method call order is a design element

This is a point the Javadoc calls out directly: with `localizedBy`, **chaining order with other `withXXXX()` methods can produce different formatters**.

Time zone example:

```java
var tz = Locale.forLanguageTag("en-US-u-tz-usnyc");

var base = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm");

var localeLast = base
        .withZone(ZoneId.of("UTC"))
        .localizedBy(tz);

var zoneLast = base
        .localizedBy(tz)
        .withZone(ZoneId.of("UTC"));

// localeLast.getZone() -> America/New_York
// zoneLast.getZone()   -> UTC
```

This ordering reflects the **override rule**:

- Calling `withZone(UTC)` then `localizedBy(tz)`: the `tz` extension can change the zone to New York.
- Calling `localizedBy(tz)` then `withZone(UTC)`: the explicit zone request in the **later call** wins.
- Calling `withLocale(tz)` on a formatter already set to UTC: keeps UTC because `withLocale` does not apply extensions as zone overrides.

Similarly for chronology:

```java
var ca = Locale.forLanguageTag("th-TH-u-ca-buddhist");

var chronologyLast =
        DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .localizedBy(ca)
                .withChronology(IsoChronology.INSTANCE);

// chronologyLast.getChronology().getId() -> ISO
```

And DecimalStyle:

```java
var nu = Locale.forLanguageTag("en-US-u-nu-thai");

var decimalLast = DateTimeFormatter.ofPattern("uuuu")
        .localizedBy(nu)
        .withDecimalStyle(DecimalStyle.STANDARD);

// decimalLast.getDecimalStyle().getZeroDigit() == '0'
```

**Design tip:** start from a stable template formatter, apply the locale, and **apply mandatory business overrides last**. This avoids subtle discrepancies when chaining calls are refactored.

## 11. When to choose `withLocale` and when to choose `localizedBy`?

| Practical need | Choice | Reason |
| --- | --- | --- |
| Only change month/weekday names or date pattern by language | `withLocale(locale)` | Preserves pinned chronology, zone, and decimal style |
| Log formatter must stay ISO + UTC while month labels can be localized | `withLocale(locale)` plus explicit ISO/UTC overrides | Locale extensions do not silently alter key overrides |
| App needs to honor user's `u-ca-buddhist` | `localizedBy(locale)` | Applies the corresponding chronology |
| App needs to honor `u-nu-thai` | `localizedBy(locale)` | Applies numbering/decimal style |
| App needs to honor timezone in `u-tz-...` | `localizedBy(locale)` | Applies zone from extension |
| Want localized decimal separator per Locale | `localizedBy(locale)` | Can change DecimalStyle per locale |
| Format fixed interchange data independent of locale preferences | Appropriate ISO/standard format with explicit overrides; usually no `localizedBy` | Avoids unintended chronology/zone/numbering shifts |
| Need to honor locale while enforcing UTC or ISO | `localizedBy(locale)` followed by `withZone(UTC)` / `withChronology(ISO)` | Business override placed last |

**Do not treat `getLocale()` as sole proof that `localizedBy` behaved differently from `withLocale`:** both can return the exact same Locale while `getChronology()`, `getZone()`, and `getDecimalStyle()` differ. When debugging a formatter, inspect all attributes relevant to the failing format.

## 12. Complete Java 17+ program: inspecting each property directly

Create file `DateTimeFormatterLocaleDemo.java`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class DateTimeFormatterLocaleDemo {

    static String chronology(DateTimeFormatter f) {
        return f.getChronology() == null
                ? "none"
                : f.getChronology().getId();
    }

    static String zone(DateTimeFormatter f) {
        return f.getZone() == null
                ? "none"
                : f.getZone().getId();
    }

    static String point(char c) {
        return String.format(
                Locale.ROOT, "U+%04X", (int) c);
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // 1. Calendar extension: ISO vs Thai Buddhist
        var date = LocalDate.of(2024, 2, 3);
        var thaiCalendar = Locale.forLanguageTag(
                "th-TH-u-ca-buddhist");

        var dateBase = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withChronology(IsoChronology.INSTANCE);

        var dateWith = dateBase.withLocale(thaiCalendar);
        var dateLocalized = dateBase.localizedBy(thaiCalendar);

        System.out.println("calendar.with="
                + chronology(dateWith));
        System.out.println("calendar.localized="
                + chronology(dateLocalized));
        System.out.println("calendar.base="
                + chronology(dateBase));
        System.out.println("date.with="
                + dateWith.format(date));
        System.out.println("date.localized="
                + dateLocalized.format(date));

        check("ISO".equals(chronology(dateWith)),
                "withLocale changed chronology");
        check("ThaiBuddhist".equals(chronology(dateLocalized)),
                "localizedBy failed chronology");

        // 2. Numbering system extension and decimal style
        var thaiNumbering = Locale.forLanguageTag(
                "en-US-u-nu-thai");

        var digitsBase = DateTimeFormatter
                .ofPattern("uuuu")
                .withDecimalStyle(DecimalStyle.STANDARD);

        var digitsWith = digitsBase.withLocale(thaiNumbering);
        var digitsLocalized = digitsBase.localizedBy(thaiNumbering);

        System.out.println("digits.with.zero="
                + point(digitsWith.getDecimalStyle().getZeroDigit()));
        System.out.println("digits.localized.zero="
                + point(digitsLocalized.getDecimalStyle().getZeroDigit()));
        System.out.println("digits.explicitLast.zero="
                + point(digitsLocalized
                        .withDecimalStyle(DecimalStyle.STANDARD)
                        .getDecimalStyle().getZeroDigit()));

        check(digitsWith.getDecimalStyle().getZeroDigit() == '0',
                "withLocale changed digits");
        check(digitsLocalized.getDecimalStyle().getZeroDigit()
                        == '\u0E50',
                "localizedBy failed Thai numbering");

        // 3. Locale alone may affect decimal separator
        var frenchWith = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .withLocale(Locale.FRANCE);

        var frenchLocalized = DateTimeFormatter
                .ofPattern("uuuu-MM-dd")
                .localizedBy(Locale.FRANCE);

        System.out.println("fr.with.separator="
                + point(frenchWith.getDecimalStyle()
                        .getDecimalSeparator()));
        System.out.println("fr.localized.separator="
                + point(frenchLocalized.getDecimalStyle()
                        .getDecimalSeparator()));

        // 4. Time zone extension and order of overrides
        var newYork = Locale.forLanguageTag(
                "en-US-u-tz-usnyc");

        var clockBase = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm")
                .withZone(ZoneId.of("UTC"));

        var clockWith = clockBase.withLocale(newYork);
        var clockLocalized = clockBase.localizedBy(newYork);
        var clockExplicitLast = clockBase.localizedBy(newYork)
                .withZone(ZoneId.of("UTC"));

        var instant = Instant.parse(
                "2024-01-01T00:00:00Z");

        System.out.println("zone.with=" + zone(clockWith));
        System.out.println("zone.localized="
                + zone(clockLocalized));
        System.out.println("zone.explicitLast="
                + zone(clockExplicitLast));
        System.out.println("time.with="
                + clockWith.format(instant));
        System.out.println("time.localized="
                + clockLocalized.format(instant));
        System.out.println("base.zone=" + zone(clockBase));

        check("UTC".equals(zone(clockWith)),
                "withLocale changed zone");
        check("America/New_York".equals(zone(clockLocalized)),
                "localizedBy failed timezone");
        check("UTC".equals(zone(clockExplicitLast)),
                "explicit zone did not win");
        check("UTC".equals(zone(clockBase)),
                "original formatter was mutated");

        System.out.println("tests=PASS");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac DateTimeFormatterLocaleDemo.java
java DateTimeFormatterLocaleDemo
```

Verified output with Java 24 and a locale/time zone dataset supporting the tags in the example:

```text
calendar.with=ISO
calendar.localized=ThaiBuddhist
calendar.base=ISO
date.with=2024-02-03
date.localized=2567-02-03
digits.with.zero=U+0030
digits.localized.zero=U+0E50
digits.explicitLast.zero=U+0030
fr.with.separator=U+002E
fr.localized.separator=U+002C
zone.with=UTC
zone.localized=America/New_York
zone.explicitLast=UTC
time.with=2024-01-01 00:00
time.localized=2023-12-31 19:00
base.zone=UTC
tests=PASS
```

**Interpretation:**

1. `calendar.with=ISO` vs. `calendar.localized=ThaiBuddhist` confirms the chronology difference when the locale includes `u-ca-buddhist`.
2. `date.with` and `date.localized` differ in year despite the same `LocalDate` input; this comes from the calendar system, not a timezone change.
3. `digits.with.zero=U+0030` (ASCII digit `0`) vs. `digits.localized.zero=U+0E50` (Thai digit `๐`) confirms the `DecimalStyle` difference.
4. `digits.explicitLast.zero=U+0030` demonstrates that a subsequent `withDecimalStyle(STANDARD)` call re-imposes ASCII numeric symbols.
5. `fr.with.separator` and `fr.localized.separator` illustrate that `localizedBy` also localizes `DecimalStyle` for locales without `u-nu`.
6. `zone.with=UTC` vs. `zone.localized=America/New_York` demonstrates that `u-tz-usnyc` is applied by `localizedBy`.
7. `zone.explicitLast=UTC` shows that `withZone(UTC)` called last wins over the timezone request from the locale.
8. `base.zone=UTC` and `calendar.base=ISO` prove these methods return new formatters **without mutating the original instance**.
9. `tests=PASS` is printed only if all critical assertions succeed.

The program uses `point(...)` to print Unicode code points in ASCII so test results do not depend on terminal font support for Thai digits. Availability and mapping of extensions such as `u-tz` and `u-nu` can depend on JDK/provider data; for products requiring portability across JDKs, verify which locales/extensions are actually supported and provide suitable fallbacks.

## 13. Writing unit tests: compare state first, localized output second

A good test should verify **each method's specific contract**, not just compare formatted strings that may depend on locale data.

JUnit Jupiter example, when the project has the appropriate dependencies:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.ZoneId;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DateTimeFormatterLocaleTest {

    @Test
    void withLocaleKeepsExplicitChronology() {
        var base = DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .withChronology(IsoChronology.INSTANCE);
        var locale = Locale.forLanguageTag(
                "th-TH-u-ca-buddhist");

        var result = base.withLocale(locale);

        assertEquals("ISO", result.getChronology().getId());
        assertEquals("ISO", base.getChronology().getId());
        assertEquals(locale, result.getLocale());
    }

    @Test
    void localizedByAppliesCalendarExtension() {
        var base = DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .withChronology(IsoChronology.INSTANCE);

        var result = base.localizedBy(
                Locale.forLanguageTag("th-TH-u-ca-buddhist"));

        assertEquals("ThaiBuddhist",
                result.getChronology().getId());
    }

    @Test
    void explicitZoneAfterLocalizedByWins() {
        var base = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm")
                .withZone(ZoneId.of("UTC"));
        var locale = Locale.forLanguageTag(
                "en-US-u-tz-usnyc");

        var applied = base.localizedBy(locale);
        var overridden = applied.withZone(ZoneId.of("UTC"));

        assertEquals("America/New_York",
                applied.getZone().getId());
        assertEquals("UTC", overridden.getZone().getId());
        assertEquals("UTC", base.getZone().getId());
    }
}
```

This is an illustrative **JUnit Jupiter** file requiring the test library and runner; do not run it directly with `java DateTimeFormatterLocaleTest`. The example uses `assertEquals` on state and avoids coupling to provider-supplied month spellings.

Beyond state tests, if the application requires exact display strings, run integration/formatting tests in an environment with **a pinned JDK version and locale data**, or assert only the formatting properties genuinely mandated by the application. When upgrading the JDK, do not treat CLDR month-name translation changes as business-logic bugs if the product does not commit to exact localized wording.

## 14. Distinguishing Locale, Chronology, ZoneId, and DecimalStyle

These concepts complement one another yet are **not identical**:

| Object | What does it govern? | Example |
| --- | --- | --- |
| `Locale` | Language, region, script, extensions, localization preferences | `vi-VN`, `th-TH-u-ca-buddhist` |
| `Chronology` | How date fields are represented in a calendar system | ISO, ThaiBuddhist, Japanese |
| `ZoneId` | Time zone / conversion rules along the instant timeline | `UTC`, `America/New_York` |
| `DecimalStyle` | Zero digit, decimal point, positive/negative signs for formatting/parsing | ASCII `0`, Thai `๐`, `.`, `,` |
| `DateTimeFormatter` | Parse/format rules and selected overrides | Pattern `uuuu-MM-dd HH:mm` |

A `Locale` can propose a chronology or zone via extensions, but you must invoke the right formatter API and verify support. A `DateTimeFormatter` can use a locale for **text** while preserving ISO chronology and UTC zone for **semantics**.

If the data is an `Instant`, changing zone changes the displayed local date/time but **does not alter the instant**. If the data is a `LocalDate`, changing chronology can change the formatted year/era system without modifying the ISO date stored in the variable.

Therefore, **changing locale does not mean changing time zone**, and **changing chronology does not mean modifying the underlying data**.

## 15. Parsing notes: it does not affect only printing dates

`DateTimeFormatter` uses the same configuration for both **formatting and parsing**. Consequently:

- `withLocale` can affect matching month/weekday names or localized patterns.
- `localizedBy` can additionally affect how calendar, digits, zone, and numeric symbols are interpreted via overrides.
- `withChronology` can affect how a set of fields resolves to a date under the chronology.
- `withZone` can supply a zone override for the parse result or temporal resolution per the specific contract.
- `withDecimalStyle` affects which numeric characters the parser accepts.

Do not parse an ISO-formatted business date string using a formatter that just ran `localizedBy` with an uncontrolled calendar/numbering system, assuming it behaves identically to an ISO parser regardless of locale.

Example when receiving a fixed machine-to-machine value `2024-02-03`:

```java
LocalDate date = LocalDate.parse(
        "2024-02-03",
        DateTimeFormatter.ISO_LOCAL_DATE);
```

Using an ISO formatter with an explicit contract is better than inferring protocol format from the server's default Locale. Use `localizedBy` when **the user or data format genuinely requires** supporting another calendar or numbering system.

For user-provided resources, ensure formatting and parsing regions are symmetric; do not automatically take a browser's locale and apply it to values stored in canonical machine-readable formats.

## 16. Thread safety and impact on multi-user applications

`DateTimeFormatter` is immutable and can be reused across multiple threads once fully configured. Calling `withLocale` or `localizedBy` creates a formatter **based on the original** without mutating it.

Example:

```java
private static final DateTimeFormatter BASE =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

static String display(LocalDate date, Locale locale) {
    DateTimeFormatter perRequest = BASE.withLocale(locale);
    return perRequest.format(date);
}
```

This is a field and method declaration **inside a class**; it requires importing `LocalDate`, `Locale`, and `DateTimeFormatter`.

For multi-request web applications:

1. Obtain the locale belonging to the **specific request/user**.
2. Validate allowed locales and extensions per product requirements.
3. Build the per-request formatter with `withLocale` or `localizedBy`.
4. Apply mandatory business chronology/zone/decimal style overrides in an explicit order.
5. Use the finalized formatter to format/parse; never mutate JVM-wide `Locale.setDefault(...)` per request.

**Never use `Locale.getDefault()` as a reliable proxy for every user's locale.** The default locale depends on the runtime environment and does not necessarily reflect the user's preferences. Changing the default locale in the JVM can affect unrelated components.

Also note that a timezone obtained from a locale extension is not always the **actual device/user time zone**. Timezone data must be collected and verified separately if work schedules, transactions, or appointments depend on the user's time zone.

## 17. Common misconceptions

| Misconception | Why is it wrong? | Appropriate approach |
| --- | --- | --- |
| "`localizedBy` is just another name for `withLocale`." | `localizedBy` can change chronology, zone, and decimal style | Check extensions and active overrides |
| "`withLocale` automatically applies `u-ca-buddhist` as `ThaiBuddhistChronology`." | Javadoc says it only stores locale; it does not set chronology from extensions | Use `localizedBy` when applying calendars |
| "`withLocale` always keeps the exact old formatted string." | Localized text/patterns can change per locale | Distinguish text from chronology/zone state |
| "`localizedBy` always changes every field." | Depends on locale/extension/provider; some values may stay unchanged | Inspect `getChronology/getZone/getDecimalStyle` |
| "Putting `withZone(UTC)` before `localizedBy` guarantees UTC wins." | `u-tz` can overwrite the zone | Put `withZone(UTC)` **after** if UTC is mandatory |
| "`Locale.FRANCE` in `withLocale` changes DecimalStyle's decimal separator." | `withLocale` does not automatically apply a new decimal style | Use `localizedBy` or `withDecimalStyle` purposefully |
| "`u-nu-thai` makes every library print Thai digits." | Extension support belongs to specific formatters/providers | Test behavior and provide fallback |
| "ThaiBuddhist chronology means the input `LocalDate` was modified." | The formatter only picks how the date is interpreted/displayed | Keep ISO data, inspect formatter overrides |
| "`withLocale` mutates the base formatter for all requests." | `DateTimeFormatter` is immutable | Use per-request formatter; base is safe to reuse |
| "Locale accurately determines the user's time zone." | Region/language do not determine timezone; `u-tz` is just an optional tag | Use a business/user-confirmed `ZoneId` |
| "Unit tests should assert exact month-name strings across all JDKs." | CLDR/providers can change | Assert state/contracts or pin environment data |
| "`localizedBy` acts as a BCP 47 validator." | Locale is parsed beforehand; extension support does not imply valid business policy | Validate tags and allowed options separately |
| "Using `withLocale` on `ISO_LOCAL_DATE` turns it into a regional format." | The ISO formatter's pattern is fixed | Use `ofLocalizedDate` when regional styles are needed |
| "Identical `getLocale()` means two formatters are equivalent." | Chronology, zone, and decimal style can differ | Inspect all override properties |

## 18. Self-check exercises

### Question 1: which calendar is applied?

```java
var ca = Locale.forLanguageTag("th-TH-u-ca-buddhist");
var base = DateTimeFormatter.ofPattern("uuuu-MM-dd")
        .withChronology(IsoChronology.INSTANCE);

var a = base.withLocale(ca);
var b = base.localizedBy(ca);
```

**Question:** Do `a.getChronology()` and `b.getChronology()` have the same calendar?

**Answer:** No. `a` retains `ISO`, whereas `b` can receive `ThaiBuddhist` from `u-ca-buddhist`. Both formatters have the same Locale yet different chronology overrides.

### Question 2: changing time zone via chaining order

```java
var tz = Locale.forLanguageTag("en-US-u-tz-usnyc");
var a = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm")
        .withZone(ZoneId.of("UTC"))
        .localizedBy(tz);

var b = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm")
        .localizedBy(tz)
        .withZone(ZoneId.of("UTC"));
```

**Question:** Why can `a` and `b` have different zones?

**Answer:** `localizedBy(tz)` can apply the New York zone from `u-tz-usnyc`, overriding the previously set UTC; `withZone(UTC)` called last on `b` forces UTC again. When a business constraint is mandatory, place it at the final configuration step.

### Question 3: Thai digits and decimal style

```java
var digits = Locale.forLanguageTag("en-US-u-nu-thai");
var base = DateTimeFormatter.ofPattern("uuuu")
        .withDecimalStyle(DecimalStyle.STANDARD);

var a = base.withLocale(digits);
var b = base.localizedBy(digits);
```

**Question:** Can the zero digits of `a` and `b` differ?

**Answer:** Yes. `a` retains `U+0030` from `STANDARD`, while `b` can use `U+0E50` (Thai digit zero) per the extension when supported by the JDK.

### Question 4: same locale, is text output identical?

```java
var base = DateTimeFormatter.ofPattern("d MMM uuuu");
var a = base.withLocale(Locale.FRANCE);
var b = base.localizedBy(Locale.FRANCE);
```

**Question:** Should you conclude the two formatters are completely identical in all attributes just because they share the same Locale?

**Answer:** No. Both may look up French month names, but `localizedBy` can also alter `DecimalStyle` per locale, whereas `withLocale` keeps the existing style. Inspect state as well as format/parse requirements.

### Question 5: application needing ISO/UTC log formatting

**Question:** A log formatter must always use UTC, ISO chronology, and ASCII digits. If locale changes must be allowed for text portions, what should you do?

**Answer:** You can use `withLocale` for text portions while keeping explicit ISO/UTC/`DecimalStyle.STANDARD` overrides. If `localizedBy` must be used, place `withChronology(ISO)`, `withZone(UTC)`, and `withDecimalStyle(STANDARD)` last, and test the log contract.

### Question 6: `DateTimeFormatter` immutability

**Question:** Does calling `base.localizedBy(locale)` modify `base`?

**Answer:** No. Both `localizedBy` and `withLocale` return a formatter derived from the original instance; the original instance is immutable. You can keep `base` as a shared template and derive per-request formatters.

## 19. Application formatter design checklist

1. **Do you need to change only text/patterns, or also calendar/numbering/zone?** This decides between the two methods.
2. **Can incoming Locale inputs include `ca`, `nu`, `rg`, `tz` extensions?** If so, decide whether they are allowed to affect calendar, digits, or time zone.
3. **Are ISO/Gregorian or UTC mandatory?** Place `withChronology`/`withZone` last if using `localizedBy`.
4. **Are fixed digit symbols/decimal style required?** Use `withDecimalStyle` explicitly.
5. **Does the formatter use a localized style or a fixed pattern?** `withLocale` does not convert a fixed pattern into a regional style.
6. **Are you parsing machine-to-machine ISO data?** Use an appropriate standardized formatter, avoiding unintended extension interference.
7. **Are you testing month names/digits across multiple JDKs/providers?** Prefer state/contract assertions; pin the environment when exact strings are required.
8. **Are you reading locales from users or headers?** Validate tags, region/extension support, and fallbacks; never treat JVM default as everyone's preference.
9. **Is a base formatter shared?** Keep the base immutable and create new formatters per request; never touch the process-wide default locale.
10. **Has chaining order been reviewed?** `localizedBy` can overwrite overrides configured prior to it.
11. **Are `ZoneId` vs. offset and `Instant` vs. `LocalDate` distinguished?** Changing zone affects how an instant displays, not the true point in time.
12. **When debugging, did you inspect `getLocale` along with `getChronology`, `getZone`, and `getDecimalStyle`?** Same locale does not guarantee same formatting or semantics.

## Conclusion

`withLocale(Locale)` and `localizedBy(Locale)` **both change the locale of an immutable `DateTimeFormatter`**, yet **they do not have the same localization depth**.

- **`withLocale`:** uses the locale for **localized text/patterns** without automatically applying Unicode locale extensions to override chronology, zone, and decimal style.
- **`localizedBy` (Java 10+):** can use `ca`, `nu`, `rg`, `tz`, and locale data to additionally configure **calendar, numbering/decimal style, and timezone**, including overwriting existing values.

When the requirement is **fixed date-time semantics**—especially ISO chronology and UTC zone—keep explicit overrides in place. When the requirement is **honoring user calendar/digit/timezone preferences**, `localizedBy` is the better fit. Verify chaining order and test formatter state directly to prevent subtle localization bugs.

## Official references

- [Java SE 26 — `DateTimeFormatter.localizedBy(Locale)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html#localizedBy(java.util.Locale)): added in Java 10, documents `ca`/`nu`/`rg`/`tz` handling and chaining-order warning.
- [Java SE 26 — `DateTimeFormatter.withLocale(Locale)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html#withLocale(java.util.Locale)): sets locale for text/patterns without automatically setting chronology/zone/decimal style from extensions.
- [Java SE 26 — `DecimalStyle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DecimalStyle.html): zero digit and localized numeric symbols.
- [Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47 locale tags and Unicode extensions.
- [Java SE 26 — `Chronology`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/Chronology.html): calendars and handling dates outside ISO.
- [Java SE 26 — `ZoneId`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html): time zones and regional rules.
- [Unicode LDML — Unicode Locale Extensions](https://unicode.org/reports/tr35/): definitions of keys such as `ca`, `nu`, `rg`, `tz` and localization data.
