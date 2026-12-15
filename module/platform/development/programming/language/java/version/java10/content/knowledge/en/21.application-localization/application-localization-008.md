# Application order of `localizedBy`, `withChronology`, `withDecimalStyle`, and `withZone`

**Topic:** Locale in applications — Java 10 and later.

A single `DateTimeFormatter` object can simultaneously carry **language/region**, **calendar system**, **digit rules**, and **time zone**. In Java 10+, `DateTimeFormatter.localizedBy(Locale)` also reads Unicode locale extensions such as `ca`, `nu`, `tz`, and `rg`. Consequently, **the call order of `localizedBy` relative to `withChronology`, `withDecimalStyle`, and `withZone` can change the final result**. This is not merely a cosmetic difference: the displayed year can shift from 2024 to 2567, ASCII digits can become Thai digits, and the same `Instant` can render in Los Angeles time or UTC.

**Easy rule to apply:** if you want **the application's explicit choices to always take precedence**, generally call `localizedBy(locale)` **first**, and then configure `withChronology(...)`, `withDecimalStyle(...)`, and `withZone(...)`. If you want **Unicode locale extensions to govern the final configuration**, call `localizedBy(locale)` after those overrides. However, do not oversimplify this as "the last call always overwrites everything": **each method only updates the properties within its responsibility**; a locale lacking a `tz` key does not necessarily clear an already-set zone.

`localizedBy(Locale)` was introduced in **Java 10**, remains present in modern Java, and is clearly documented in Java SE 26 Javadoc. The standalone programs in this lesson were compiled with `javac --release 10` and run on **JDK 24.0.2**. Time-zone IDs, localized formatting patterns, and calendar data can depend on the runtime's CLDR/TZDB dataset, so this lesson distinguishes the **API contract** from **stdout observed in the test environment**.

## 1. Four operations, four parts of state

`DateTimeFormatter` is an **immutable** object: each configuration method returns a new formatter without altering the original. The state components to track are:

| Operation | Direct property | Inspection getter | Typical effect |
| --- | --- | --- | --- |
| `localizedBy(Locale)` | Locale and matching localized values, including calendar, numbering system, region, and time zone | `getLocale()`, `getChronology()`, `getDecimalStyle()`, `getZone()` | Can change multiple properties at once |
| `withChronology(Chronology)` | Chronology override | `getChronology()` | Switches calendar system when formatting/parsing dates |
| `withDecimalStyle(DecimalStyle)` | Digit symbols, positive/negative signs, decimal separator | `getDecimalStyle()` | Changes how digits/numbers are formatted and parsed |
| `withZone(ZoneId)` | Zone override | `getZone()` | Selects time zone when formatting `Instant` or parsing requiring a zone |

Also distinguish `withLocale(Locale)`:

~~~java
DateTimeFormatter a = formatter.withLocale(locale);
DateTimeFormatter b = formatter.localizedBy(locale);
~~~

These are **two illustrative lines inside a method** with variables `formatter` and `locale`. `withLocale` primarily stores the locale for looking up localized patterns/text; **it is not equivalent to `localizedBy`** with respect to applying chronology, decimal style, and time zone from Unicode extensions. Javadoc also states that `localizedBy` can yield different results depending on its call order with `withXXXX` methods.

### Example of a Locale carrying all three preferences

~~~java
Locale preferences = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai-tz-uslax");
~~~

This is an illustrative snippet inside a method requiring `import java.util.Locale`.

- `en-US`: English language, United States region.
- `ca-buddhist`: prefers the Buddhist calendar (**ThaiBuddhist** chronology in Java).
- `nu-thai`: prefers the Thai numbering system; digit zero is `๐` (U+0E50), distinct from ASCII `0` (U+0030).
- `tz-uslax`: prefers the Los Angeles time zone via a **CLDR short ID**; the tested formatter resolves it to `America/Los_Angeles`.
- These choices are **independent** of one another: English does not force ISO calendar, Latin digits, or UTC.

Note: the `tz` key holds a **CLDR short ID**, not the literal IANA string `America/Los_Angeles`. When the application already has an explicit `ZoneId`, `withZone(ZoneId.of("America/Los_Angeles"))` is the explicit way to configure the zone rather than trying to pass the short code to `ZoneId.of("uslax")`.

## 2. Precedence rules when changing order

Consider two call chains starting from the same base formatter:

~~~java
DateTimeFormatter localeLast = base
        .withChronology(IsoChronology.INSTANCE)
        .withDecimalStyle(DecimalStyle.STANDARD)
        .withZone(ZoneId.of("UTC"))
        .localizedBy(preferences);

DateTimeFormatter explicitLast = base
        .localizedBy(preferences)
        .withChronology(IsoChronology.INSTANCE)
        .withDecimalStyle(DecimalStyle.STANDARD)
        .withZone(ZoneId.of("UTC"));
~~~

This is an **illustrative snippet inside a method**; `base` is a `DateTimeFormatter` and `preferences` is a Locale containing `ca-buddhist`, `nu-thai`, `tz-uslax`. Imports required: `DateTimeFormatter`, `IsoChronology`, `DecimalStyle`, and `ZoneId`.

In this example, the properties have **explicit conflicts**:

| Property | Chosen by explicit step | Chosen by extension | `localeLast` | `explicitLast` |
| --- | --- | --- | --- | --- |
| Chronology | `IsoChronology.INSTANCE` | `ca-buddhist` | ThaiBuddhist | ISO |
| Digits | `DecimalStyle.STANDARD` | `nu-thai` | Thai digits | Latin/ASCII digits |
| Time zone | `UTC` | `tz-uslax` | Los Angeles | UTC |

This is not just an object-name change: when formatting `2024-01-15T12:00:00Z`, `localeLast` can produce Buddhist year **2567**, Thai digits, and **04:00 -08:00**, whereas `explicitLast` produces ISO year **2024**, ASCII digits, and **12:00 Z**.

**Mechanism explanation:**

1. `withChronology`, `withDecimalStyle`, and `withZone` always return a new formatter with the requested override set, leaving unrelated settings untouched.
2. `localizedBy` applies localization data from the locale, including valid `ca`, `nu`, `tz`; thus it can **overwrite overrides selected in prior steps**.
3. When explicit methods are called **after `localizedBy`**, they replace their own respective properties; the Locale stored inside the formatter may still retain the old extensions.
4. **Do not assume** every `localizedBy` call always changes all three properties: exact behavior depends on extensions, locale, and provider data. Ordering matters most when **two operations both target the same property**.

### Runnable Program 1 — Combined Order Matrix

Save **`FormatterOrderMatrixDemo.java`**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class FormatterOrderMatrixDemo {
    static String details(DateTimeFormatter formatter) {
        String chronology = formatter.getChronology() == null
                ? "none" : formatter.getChronology().getId();
        String digits = formatter.getDecimalStyle().getZeroDigit() == '\u0E50'
                ? "thai" : "latin";
        String zone = formatter.getZone() == null
                ? "none" : formatter.getZone().getId();
        return chronology + "/" + digits + "/" + zone;
    }

    public static void main(String[] args) {
        Locale preferences = Locale.forLanguageTag(
                "en-US-u-ca-buddhist-nu-thai-tz-uslax");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX", Locale.US);
        Instant when = Instant.parse("2024-01-15T12:00:00Z");

        DateTimeFormatter explicitFirst = base
                .withChronology(IsoChronology.INSTANCE)
                .withDecimalStyle(DecimalStyle.STANDARD)
                .withZone(ZoneId.of("UTC"))
                .localizedBy(preferences);

        DateTimeFormatter explicitLast = base
                .localizedBy(preferences)
                .withChronology(IsoChronology.INSTANCE)
                .withDecimalStyle(DecimalStyle.STANDARD)
                .withZone(ZoneId.of("UTC"));

        System.out.println("explicit-first=" + details(explicitFirst));
        System.out.println("explicit-last=" + details(explicitLast));
        System.out.println("first-text=" + explicitFirst.format(when));
        System.out.println("last-text=" + explicitLast.format(when));
        System.out.println("base-unchanged=" + details(base));
        System.out.println("withLocale-only=" +
                details(base.withLocale(preferences)));
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 FormatterOrderMatrixDemo.java
java FormatterOrderMatrixDemo
~~~

**Stdout verified on JDK 24.0.2:**

~~~text
explicit-first=ThaiBuddhist/thai/America/Los_Angeles
explicit-last=ISO/latin/UTC
first-text=๒๕๖๗-๐๑-๑๕ ๐๔:๐๐ -08:00
last-text=2024-01-15 12:00 Z
base-unchanged=none/latin/none
withLocale-only=none/latin/none
~~~

The output clearly proves **order matters**. In the first chain, locale data overwrites the earlier explicit settings. In the second chain, the three trailing explicit settings win. `base` stays unchanged because `DateTimeFormatter` is immutable. `withLocale(preferences)` alone does not establish chronology/zone/digit overrides like `localizedBy`.

The pattern `uuuu-MM-dd HH:mm XXX` is chosen deliberately: `uuuu` represents proleptic year in the active chronology, `HH:mm` is hour/minute, and `XXX` is offset. **Do not use `yyyy` assuming it is always equivalent to `uuuu`**; `yyyy` is *year-of-era* and behaves differently across era transitions.

## 3. `withChronology` before or after `localizedBy`?

`withChronology(Chronology)` sets the **chronology override**. When formatting a date-bearing object (e.g., `LocalDate`), the formatter can convert that date into the specified calendar system. During parsing, chronology also governs how date fields resolve.

Example choosing `ca-buddhist` while the application wants to enforce ISO years:

~~~java
DateTimeFormatter buddhistWins = base
        .withChronology(IsoChronology.INSTANCE)
        .localizedBy(Locale.forLanguageTag("en-US-u-ca-buddhist"));

DateTimeFormatter isoWins = base
        .localizedBy(Locale.forLanguageTag("en-US-u-ca-buddhist"))
        .withChronology(IsoChronology.INSTANCE);
~~~

This snippet is inside a method with `base` as a `DateTimeFormatter` and proper imports. Per test results, `buddhistWins` has chronology `ThaiBuddhist`, while `isoWins` has chronology `ISO`.

**Note on years:** for ISO date `2024-01-15`, the Buddhist calendar used by Java in the example yields year 2567. This is **a different calendar representation of the same day**, not a physical shift of 543 years. If an application stores transactions or timestamps, distinguish **display calendar** from stored temporal values.

### Runnable Program 2 — Chronology Order and Parsing

Save **`ChronologyOrderDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class ChronologyOrderDemo {
    public static void main(String[] args) {
        Locale buddhist = Locale.forLanguageTag("en-US-u-ca-buddhist");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd", Locale.US);

        DateTimeFormatter isoFirst = base
                .withChronology(IsoChronology.INSTANCE)
                .localizedBy(buddhist);
        DateTimeFormatter isoLast = base
                .localizedBy(buddhist)
                .withChronology(IsoChronology.INSTANCE);

        LocalDate date = LocalDate.of(2024, 1, 15);
        System.out.println("first-chronology=" +
                isoFirst.getChronology().getId());
        System.out.println("last-chronology=" +
                isoLast.getChronology().getId());
        System.out.println("first-year=" + isoFirst.format(date));
        System.out.println("last-year=" + isoLast.format(date));
        System.out.println("first-parse=" +
                LocalDate.parse(isoFirst.format(date), isoFirst));
        System.out.println("last-parse=" +
                LocalDate.parse(isoLast.format(date), isoLast));
    }
}
~~~

Run:

~~~bash
javac --release 10 ChronologyOrderDemo.java
java ChronologyOrderDemo
~~~

**Verified stdout:**

~~~text
first-chronology=ThaiBuddhist
last-chronology=ISO
first-year=2567-01-15
last-year=2024-01-15
first-parse=2024-01-15
last-parse=2024-01-15
~~~

Explanation:

- `isoFirst`: `localizedBy` called later applied `ca-buddhist`, so the displayed year is 2567.
- `isoLast`: `withChronology(IsoChronology.INSTANCE)` called later yields ISO year 2024.
- `LocalDate.parse(...)` on both branches yields **the same ISO date `2024-01-15`** when parsed with the same formatter used to create the text. This is not arbitrary year addition/subtraction: chronology resolves the calendar date accurately and converts to `LocalDate`.
- **Never parse a `2567` string with an ISO formatter assuming it means year 2024.** In data interchange systems, agree on chronology and accepted text format.

When formatting dates for display to users, `ca` can be a meaningful preference. For standardized storage or APIs requiring ISO dates, explicit `withChronology(IsoChronology.INSTANCE)` should be applied **after** `localizedBy`.

## 4. `withDecimalStyle` before or after `localizedBy`?

`DecimalStyle` holds symbols used when handling numbers in a formatter: zero digit, positive/negative signs, and decimal separator. `DecimalStyle.STANDARD` uses Latin/ASCII digits; a locale with `nu-thai` can choose Thai digits:

~~~java
Locale thaiDigits = Locale.forLanguageTag("en-US-u-nu-thai");

DateTimeFormatter thaiWins = base
        .withDecimalStyle(DecimalStyle.STANDARD)
        .localizedBy(thaiDigits);

DateTimeFormatter latinWins = base
        .localizedBy(thaiDigits)
        .withDecimalStyle(DecimalStyle.STANDARD);
~~~

This is an illustrative snippet inside a method with `base` as a `DateTimeFormatter`. Both formatters still use language `en-US`, yet **the digit symbols** differ.

Notes on distinctions:

- `getDecimalStyle().getZeroDigit()` returns the zero character per style, e.g., `๐` or `0`.
- `withDecimalStyle` changes **digit/numeric symbols**, not the calendar system or time zone.
- `withChronology` determines **calendar year values**, whereas `withDecimalStyle` determines **how the digits of that year are rendered**.
- The offset sign/digits in a pattern like `XXX` may still render using standard ISO offset syntax even when date/time fields use localized digits; do not rely on a single digit form for **every** text segment.
- Both formatting and **parsing** must use matching decimal styles if text contains localized digits. Never assume a formatter expecting Latin digits can parse the corresponding Thai-digit string.

### Runnable Program 3 — Decimal Style Order and Parsing

Save **`DecimalStyleOrderDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class DecimalStyleOrderDemo {
    public static void main(String[] args) {
        Locale thaiDigits = Locale.forLanguageTag("en-US-u-nu-thai");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd", Locale.US);

        DateTimeFormatter standardFirst = base
                .withDecimalStyle(DecimalStyle.STANDARD)
                .localizedBy(thaiDigits);
        DateTimeFormatter standardLast = base
                .localizedBy(thaiDigits)
                .withDecimalStyle(DecimalStyle.STANDARD);

        LocalDate date = LocalDate.of(2024, 1, 15);
        System.out.println("first-zero=" +
                Integer.toHexString(standardFirst.getDecimalStyle().getZeroDigit()));
        System.out.println("last-zero=" +
                Integer.toHexString(standardLast.getDecimalStyle().getZeroDigit()));
        System.out.println("first-text=" + standardFirst.format(date));
        System.out.println("last-text=" + standardLast.format(date));
        System.out.println("thai-parse=" +
                LocalDate.parse(standardFirst.format(date), standardFirst));
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 DecimalStyleOrderDemo.java
java DecimalStyleOrderDemo
~~~

**Verified stdout:**

~~~text
first-zero=e50
last-zero=30
first-text=๒๐๒๔-๐๑-๑๕
last-text=2024-01-15
thai-parse=2024-01-15
~~~

`Integer.toHexString` prints the code unit of the zero digit: `e50` corresponds to U+0E50 (Thai digit 0), while `30` corresponds to U+0030 (ASCII zero). Thus the lesson does not rely solely on visual glyph inspection.

**Two distinct choices:** if UI needs digits matching user preferences, call `localizedBy` after `DecimalStyle.STANDARD` or omit explicit overrides when unnecessary. If API output requires ASCII, place `withDecimalStyle(DecimalStyle.STANDARD)` **after** `localizedBy`.

## 5. `withZone` before or after `localizedBy`?

`withZone(ZoneId)` sets the **zone override**. When formatting an `Instant`, the formatter converts that absolute instant to local time in that zone. Java 10+ can pick up `tz` from a Locale via `localizedBy`:

~~~java
Locale la = Locale.forLanguageTag("en-US-u-tz-uslax");

DateTimeFormatter localeZoneWins = base
        .withZone(ZoneId.of("UTC"))
        .localizedBy(la);

DateTimeFormatter utcWins = base
        .localizedBy(la)
        .withZone(ZoneId.of("UTC"));
~~~

This snippet is inside a method with `base` using an appropriate date-time pattern. With `tz-uslax` supported by the JDK, `localeZoneWins.getZone()` returns Los Angeles, while `utcWins.getZone()` returns UTC.

The instant `2024-01-15T12:00:00Z` renders as:

- In Los Angeles on Jan 15, 2024: **04:00 -08:00**.
- In UTC: **12:00 Z**.

By July 2024, Los Angeles uses **-07:00** due to DST. Therefore `withZone(ZoneOffset.of("-08:00"))` is **not a long-term equivalent** to `withZone(ZoneId.of("America/Los_Angeles"))`. Use `ZoneId` for regional rules, `Instant` for events, and test DST with fixed dates.

### Runnable Program 4 — Zone Order, DST, `withLocale`

Save **`ZoneOrderDemo.java`**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class ZoneOrderDemo {
    public static void main(String[] args) {
        Locale losAngeles = Locale.forLanguageTag("en-US-u-tz-uslax");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX", Locale.US);

        DateTimeFormatter utcFirst = base.withZone(ZoneId.of("UTC"))
                .localizedBy(losAngeles);
        DateTimeFormatter utcLast = base.localizedBy(losAngeles)
                .withZone(ZoneId.of("UTC"));

        Instant winter = Instant.parse("2024-01-15T12:00:00Z");
        Instant summer = Instant.parse("2024-07-15T12:00:00Z");

        System.out.println("first-zone=" + utcFirst.getZone());
        System.out.println("last-zone=" + utcLast.getZone());
        System.out.println("winter-first=" + utcFirst.format(winter));
        System.out.println("summer-first=" + utcFirst.format(summer));
        System.out.println("winter-last=" + utcLast.format(winter));
        System.out.println("withLocale-zone=" +
                base.withLocale(losAngeles).getZone());
    }
}
~~~

Run:

~~~bash
javac --release 10 ZoneOrderDemo.java
java ZoneOrderDemo
~~~

**Verified stdout:**

~~~text
first-zone=America/Los_Angeles
last-zone=UTC
winter-first=2024-01-15 04:00 -08:00
summer-first=2024-07-15 05:00 -07:00
winter-last=2024-01-15 12:00 Z
withLocale-zone=null
~~~

**Two main takeaways:** (1) `withZone(UTC)` placed after `localizedBy` wins for the zone override; (2) plain `withLocale(losAngeles)` sets no zone override here. Never use `Locale.getCountry()` to guess a user's time zone, as many countries span multiple time zones and user preferences can differ from physical location.

## 6. Lacking Unicode extensions does not mean "nothing changes"

A trap when overgeneralizing **"the last call always wins"**: `localizedBy(Locale)` pulls values **appropriate to the locale**. A Locale **without** `tz` does not necessarily replace an existing zone; however, chronology and decimal style can still be reset from default localization settings.

On JDK 24.0.2 tested, calling `localizedBy(Locale.US)` on a formatter previously configured with **Japanese chronology**, **Arabic digits**, and **UTC zone** yielded:

- Chronology reverted to **ISO**.
- Zero-digit symbol reverted to **ASCII `0`**.
- Zone override **remained UTC**, because `Locale.US` supplies no `tz` preference to replace it.

Meanwhile, `withLocale(Locale.US)` changed only the locale, preserving the example formatter's chronology, decimal style, and zone.

**Takeaway:** never write code assuming "`localizedBy` always resets everything" or "`localizedBy` without extensions is guaranteed to be a no-op." Rely on the Javadoc and the actual values of `getChronology()`, `getDecimalStyle()`, and `getZone()`; with different locale data, exact behavior can vary across providers and JDK versions.

### Runnable Program 5 — Locale without `ca`, `nu`, `tz`

Save **`LocaleWithoutExtensionsDemo.java`**:

~~~java
import java.time.ZoneId;
import java.time.chrono.JapaneseChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class LocaleWithoutExtensionsDemo {
    public static void main(String[] args) {
        Locale english = Locale.US;
        DecimalStyle arabicDigits = DecimalStyle.STANDARD
                .withZeroDigit('\u0660');
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd", Locale.US)
                .withChronology(JapaneseChronology.INSTANCE)
                .withDecimalStyle(arabicDigits)
                .withZone(ZoneId.of("UTC"));

        DateTimeFormatter localized = base.localizedBy(english);
        DateTimeFormatter onlyLocale = base.withLocale(english);

        System.out.println("localized-chronology=" +
                localized.getChronology().getId());
        System.out.println("localized-zero=" +
                Integer.toHexString(localized.getDecimalStyle().getZeroDigit()));
        System.out.println("localized-zone=" + localized.getZone());
        System.out.println("withLocale-chronology=" +
                onlyLocale.getChronology().getId());
        System.out.println("withLocale-zero=" +
                Integer.toHexString(onlyLocale.getDecimalStyle().getZeroDigit()));
        System.out.println("withLocale-zone=" + onlyLocale.getZone());
    }
}
~~~

Commands:

~~~bash
javac --release 10 LocaleWithoutExtensionsDemo.java
java LocaleWithoutExtensionsDemo
~~~

**Stdout on tested JDK:**

~~~text
localized-chronology=ISO
localized-zero=30
localized-zone=UTC
withLocale-chronology=Japanese
withLocale-zero=660
withLocale-zone=UTC
~~~

Here `660` is the hex representation of U+0660 (Arabic-Indic digit zero), while `30` is ASCII zero. The program uses `JapaneseChronology.INSTANCE` to highlight the chronology difference; it does not recommend arbitrarily pairing the Japanese calendar with US data.

**Why check more than `getLocale()`?** Two formatters can share `getLocale()==Locale.US` while holding different chronology, decimal style, or zone. Inspecting "what is the current locale" **is no substitute** for checking active overrides.

## 7. Designing a formatting pipeline for applications

In real applications, there are usually **two sources of decisions**:

1. **Localization preferences** from the user: language, calendar `ca`, numbering system `nu`, timezone `tz`.
2. **Screen/API contract**: e.g., always emit ISO years, Latin digits, and times in an explicitly chosen IANA `ZoneId`.

When a screen/API has **explicit rules that must beat Locale preferences**, configure in this order:

~~~java
DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm XXX", Locale.US)
        .localizedBy(userLocale)
        .withChronology(IsoChronology.INSTANCE)
        .withDecimalStyle(DecimalStyle.STANDARD)
        .withZone(userZone);
~~~

This is an **illustrative snippet inside a method** where `userLocale` has type `Locale` and `userZone` has type `ZoneId`. After calling `localizedBy`, apply every required explicit override. If the domain **wants to honor calendar/numbering/timezone from Locale**, then **do not apply conflicting overrides afterward**, or override only the properties mandated by the contract.

Avoid calling `localizedBy` again in a downstream layer after explicit overrides have been locked in unless you intend to re-apply locale preferences. If you must update the locale in a pipeline, rebuild from a well-managed base, apply the locale first, and apply policy overrides last.

### Runnable Program 6 — Configuring for two users

Save **`UserPreferenceFormatterDemo.java`**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.time.chrono.IsoChronology;
import java.util.Locale;

public class UserPreferenceFormatterDemo {
    static DateTimeFormatter build(Locale locale, ZoneId zone) {
        return DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm XXX", Locale.US)
                .localizedBy(locale)
                .withChronology(IsoChronology.INSTANCE)
                .withDecimalStyle(DecimalStyle.STANDARD)
                .withZone(zone);
    }

    public static void main(String[] args) {
        Locale locale = Locale.forLanguageTag(
                "vi-VN-u-ca-buddhist-nu-thai-tz-uslax");
        ZoneId before = ZoneId.systemDefault();
        Instant when = Instant.parse("2024-07-15T12:00:00Z");

        DateTimeFormatter forVietnam = build(
                locale, ZoneId.of("Asia/Ho_Chi_Minh"));
        DateTimeFormatter forLosAngeles = build(
                locale, ZoneId.of("America/Los_Angeles"));

        System.out.println("vietnam=" + forVietnam.format(when));
        System.out.println("los-angeles=" + forLosAngeles.format(when));
        System.out.println("iso-chronology=" +
                forVietnam.getChronology().getId());
        System.out.println("ascii-digits=" +
                (forVietnam.getDecimalStyle().getZeroDigit() == '0'));
        System.out.println("locale-has-tz=" +
                forVietnam.getLocale().getUnicodeLocaleType("tz"));
        System.out.println("system-default-unchanged=" +
                before.equals(ZoneId.systemDefault()));
        System.out.println("instant-roundtrip=" +
                Instant.from(forVietnam.parse(
                        forVietnam.format(when))).equals(when));
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 UserPreferenceFormatterDemo.java
java UserPreferenceFormatterDemo
~~~

**Verified stdout:**

~~~text
vietnam=2024-07-15 19:00 +07:00
los-angeles=2024-07-15 05:00 -07:00
iso-chronology=ISO
ascii-digits=true
locale-has-tz=uslax
system-default-unchanged=true
instant-roundtrip=true
~~~

Here the Locale still retains `tz=uslax`, `ca=buddhist`, and `nu=thai`, yet the **effective formatter contract** is ISO, ASCII, and the concrete `ZoneId` because overrides were applied **after `localizedBy`**. Thus `forVietnam.getLocale().getUnicodeLocaleType("tz")` still prints `uslax`, whereas **the Vietnam formatter's actual zone is `Asia/Ho_Chi_Minh`**. Inspecting the Locale tag alone is insufficient to know what the final formatter uses.

The roundtrip check uses an `Instant` with zero seconds and sub-seconds, matching the precision of `uuuu-MM-dd HH:mm XXX`. If formatting omits seconds while the input carries nonzero seconds/milliseconds, re-parsing cannot preserve full precision. **Never assume `parse(format(x))` always equals `x` for arbitrary patterns and inputs.**

## 8. `localizedBy` and parsing: same order, semantics to understand

This topic does not affect `format` alone. `DateTimeFormatter` is also used to **parse** text:

- **Chronology override** affects how year–month–day fields combine into a date. For example, text with Buddhist year 2567 is not interpreted as ISO year 2567.
- **Decimal style** affects reading digits and localized numeric symbols. Text with Thai digits should not be parsed using rules accepting only ASCII digits unless converted properly.
- **Zone override** is used during parsing when text omits a complete zone, or to resolve an instant under appropriate rules. If the text itself contains an explicitly parsed zone, Javadoc specifies distinct rules for how the zone override interacts; **never claim `withZone` always overwrites a zone already present in the parsed text**.
- **Language/locale** can also affect month names, weekday names, formatting patterns, and localized resources.

Valid example:

~~~java
DateTimeFormatter th = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.US)
        .localizedBy(Locale.forLanguageTag("en-US-u-nu-thai"));

LocalDate parsed = LocalDate.parse("๒๐๒๔-๐๑-๑๕", th);
~~~

This is an **illustrative snippet inside a method**, requiring `LocalDate`, `DateTimeFormatter`, and `Locale`. In tests, the result is `LocalDate.of(2024,1,15)`.

When exchanging data across systems, **specify format and chronology explicitly** rather than allowing arbitrary locale preferences to replace serialization contracts. For timestamps, prefer standard machine-readable formats with explicit zones/offsets instead of localized text for storage.

## 9. Inspecting the right properties after a configuration chain

Do not merely look at a formatted string and guess why it differs. Getters are quick diagnostic tools:

~~~java
Locale locale = formatter.getLocale();
Chronology chronology = formatter.getChronology();
DecimalStyle style = formatter.getDecimalStyle();
ZoneId zone = formatter.getZone();
~~~

This snippet is **inside a method** with appropriate imports. `getChronology()` or `getZone()` can return `null` if no override was set on the formatter. **A `null` getter does not mean Java lacks a default chronology or time zone**; it only means no override is stored on that formatter.

With JUnit or a testing tool, you can assert:

~~~java
assertEquals(IsoChronology.INSTANCE, formatter.getChronology());
assertEquals('0', formatter.getDecimalStyle().getZeroDigit());
assertEquals(ZoneId.of("UTC"), formatter.getZone());
~~~

This is an **illustrative test snippet**; `assertEquals` comes from a test library, not the Java standard library. All six full programs in this lesson use plain Java and include `javac`/`java` commands.

**Remember three verification levels:** (1) override state via getters; (2) formatting a fixed `Instant` or `LocalDate`; (3) parsing when validating against input text formats.

## 10. Avoiding conflicts when building formatters across layers

A service may apply configurations across multiple layers:

~~~text
Base DateTimeFormatter
  |
  | localizedBy(user's locale)
  v
Formatter with user preferences
  |
  | withChronology(ISO) — if API requires ISO years
  | withDecimalStyle(STANDARD) — if API requires ASCII digits
  | withZone(business-selected zone)
  v
Final formatter for formatting/parsing
~~~

**Recommended design:**

1. **Document precedence order**: do locale preferences or explicit API settings win on conflict?
2. **Build formatters from a clear base**, instead of having each layer call `localizedBy`/`withXXXX` haphazardly.
3. **Apply locale first** if the application uses it as a foundation while retaining final explicit overrides.
4. **Call `withChronology` only when required.** Do not force a user's calendar back to ISO on screens meant to display `ca` calendars.
5. **Call `withDecimalStyle` intentionally.** Standardizing ASCII digits fits machine protocols, not necessarily internationalized UIs.
6. **Call `withZone` from a trusted data source.** If using `tz` from locale, validate supported codes; if using user-selected IANA ZoneIds, validate them and pass explicitly.
7. **Never mutate JVM defaults per request.** `Locale.setDefault`/`TimeZone.setDefault` mutate shared state; instead create separate immutable formatters.
8. **Document version/data dependencies** when testing digits, region names, `ofLocalizedDateTime` patterns, or CLDR/TZDB aliases. Never pin month names, abbreviated zone labels, or provider aliases not guaranteed by contract.
9. **Remember DST and offsets.** For appointments, `ZoneId` and `Instant` mean different things; never substitute a fixed offset for a `ZoneId`.
10. **Test conflict paths**, not just extension-free paths. Only by intentionally testing `ca`, `nu`, and `tz` values that conflict with explicit overrides can you verify true precedence.

### Decision table by goal

| Goal | Recommended order | Why |
| --- | --- | --- |
| Screen honors all user `ca`/`nu`/`tz` preferences | `base.localizedBy(userLocale)`, avoid conflicting overrides afterward | Unicode locale preferences drive output |
| API outputs ISO years and ASCII digits, domain-selected zone | `base.localizedBy(userLocale).withChronology(ISO).withDecimalStyle(STANDARD).withZone(domainZone)` | Explicit API contract wins |
| Change only text language/locale, keep existing overrides | `base.withLocale(userLocale)` | Does not proactively apply calendar/digit/zone values from extensions |
| Want time in user's chosen IANA region | `base.localizedBy(locale).withZone(zone)` | Explicit zone placed last; does not rely on `tz` in locale |
| Want `tz` from locale to beat default UTC | `base.withZone(UTC).localizedBy(localeWithTz)` | Valid `tz` extension can replace UTC |
| Want local language and Buddhist year, yet ASCII digits | `base.localizedBy(localeWithCaNu).withDecimalStyle(STANDARD)` | Keeps `ca` chronology, overrides only digits |

**Important:** `withLocale` cannot replace `localizedBy` when Unicode extensions genuinely need to update chronology, decimal style, and zone. Conversely, `localizedBy` should not be called carelessly after explicit overrides are set, as it can undo explicit constraints.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Order of `localizedBy` and `withXXXX` doesn't matter" | Chronology, digits, time zone unexpectedly overwritten | Define precedence, inspect getters and output |
| "`withLocale` is equivalent to `localizedBy`" | `ca`/`nu`/`tz` fail to apply as expected | Use the right method |
| "Put `withChronology(ISO)` before `localizedBy(ca-buddhist)` and ISO years are guaranteed" | Locale can switch back to ThaiBuddhist | If ISO is a constraint, call `withChronology(ISO)` **after** |
| "Put `DecimalStyle.STANDARD` before `localizedBy(nu-thai)` and ASCII is guaranteed" | Thai digits may be selected | Put `withDecimalStyle(STANDARD)` after |
| "Put `withZone(UTC)` before `localizedBy(tz-uslax)` and UTC is guaranteed" | LA zone can overwrite UTC | Put `withZone(UTC)` last if UTC must win |
| "Every `localizedBy` call clears the previous zone" | A locale lacking `tz` can preserve the existing zone | Check `getZone()` and documentation |
| "A locale without extensions changes nothing" | Chronology/decimal style may still be localized | Test with `Locale.US` and other overrides |
| "`getLocale()` tells you the entire formatter configuration" | Locale may still hold `tz-uslax` after `withZone(UTC)` | Also inspect `getChronology/getDecimalStyle/getZone` |
| "Digit glyphs and calendar values are the same thing" | Year shifting 2024↔2567 confused with font change | Separate `Chronology` and `DecimalStyle` |
| "A zone is always a fixed offset" | Wrong time across DST shifts | Use IANA `ZoneId` |
| "Any output can be parsed with an ISO/ASCII formatter" | Wrong values or exceptions with other calendars/digits | Parse with a formatter matching the data contract |
| "A new formatter mutates the original formatter" | Misunderstands state and cross-request impact | `DateTimeFormatter` is immutable; keep the returned instance |
| "A Locale's time zone changes the JVM default" | Flawed global-state design | Configure formatters per request only |
| "`localizedBy` produces identical strings on every JDK/provider" | Brittle tests against CLDR/TZDB aliases/patterns | Use fixed instants, assert essential config, manage versions |

## 12. QA checklist for a pull request

A reviewer should ask:

1. Can the Locale carry `ca`, `nu`, `tz`, or `rg`? If so, **which value has precedence**?
2. Is `localizedBy` called before or after overrides? Does any downstream layer call it again?
3. Does the final formatter have the right `getChronology()`, `getDecimalStyle()`, and `getZone()`?
4. Are digit glyphs in the required script? Test both ISO 2024 and ThaiBuddhist 2567.
5. Is the time zone accurate for fixed `Instant`s? Check winter and summer in DST-observing zones.
6. Is text parsed with the same calendar/digit/zone rules used for formatting?
7. Is `Locale` used as the language source while an explicit `ZoneId` serves as the time-zone source? Is this documented clearly?
8. Does any code rely on `Locale.US` or language to guess a time zone? Fix if found.
9. Are there any `Locale.setDefault`/`TimeZone.setDefault` calls on request paths?
10. Do tests depend on `now()`, translated zone names, or provider aliases?
11. Is any "ASCII/ISO API output" guarantee broken by a trailing `localizedBy` call?
12. If a locale has unsupported extensions, how does fallback/validation handle it instead of silently emitting unexpected data?

If code constructs formatters across multiple layers, prefer a centralized factory function that enforces precedence. Checking explicit types and state beats guessing from reading chained calls.

## 13. Self-check questions

1. Why does `localizedBy(Locale)` differ from `withLocale(Locale)` when a Locale contains `ca`, `nu`, `tz`?
2. Using `en-US-u-ca-buddhist-nu-thai-tz-uslax`, if the final output must still be ISO calendar, ASCII digits, and UTC, should the three `withXXXX` methods be called before or after `localizedBy`?
3. When the Buddhist calendar preference from Locale must beat `withChronology(ISO)`, what order works?
4. Does `withDecimalStyle(STANDARD)` change chronology or zone?
5. Does `withZone(UTC)` remove the `tz-uslax` keyword from `getLocale()`?
6. If `getZone()==null`, can you conclude the system has no time zone?
7. Does `localizedBy(Locale.US)` without `tz` necessarily clear an existing zone override?
8. What year can `LocalDate.of(2024,1,15)` display under ThaiBuddhist chronology?
9. Why does the same `Instant` in Los Angeles produce different offsets in January vs. July 2024?
10. Why should tests formatting/parsing Thai-digit text inspect the decimal style?
11. Should you call `localizedBy` unintentionally after locking in all explicit policies?
12. When an API must emit timestamps in Vietnam time while the user's Locale still contains `tz-uslax`, should you trust `getLocale()` or `getZone()` on the final formatter?

**Answers:**

1. `withLocale` stores the Locale for later use, whereas `localizedBy` additionally applies localized data from Unicode extensions to the corresponding overrides.
2. **After** `localizedBy` so ISO/ASCII/UTC is the final policy.
3. Call `withChronology(ISO)` before `localizedBy(localeWithCaBuddhist)`, or omit the ISO override if unnecessary.
4. No; it changes only the decimal style.
5. No. The Locale can still carry `tz` even though the explicit zone differs.
6. No; a `null` getter only means the formatter **has no zone override**.
7. No. Behavior depends on the locale and localized values; the tested JDK example kept UTC.
8. Year **2567** for the same ISO date 2024-01-15.
9. Los Angeles has DST rules, using `-08:00` in winter and `-07:00` in summer at the two example timestamps.
10. Because `nu-thai` can produce Thai digits; parsing requires the matching decimal-style rules.
11. No; it can overwrite already-decided chronology, digits, or zone.
12. Inspect **`getZone()`** and final state; `getLocale()` is insufficient to determine the effective zone.

## 14. Current official Java documentation

- **Oracle Javadoc — `DateTimeFormatter.localizedBy(Locale)`, `withLocale`, `withChronology`, `withDecimalStyle`, `withZone`, Java SE 26:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **Oracle Javadoc — `DateTimeFormatter`, Java SE 10 (release introducing `localizedBy`):** https://docs.oracle.com/javase/10/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **OpenJDK — JEP 314, Additional Unicode Language-Tag Extensions:** https://openjdk.org/jeps/314
- **Oracle Javadoc — `Locale` and Unicode locale extensions:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html
- **Oracle Javadoc — `DecimalStyle`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DecimalStyle.html
- **Oracle Javadoc — `Chronology`, `IsoChronology`, `ThaiBuddhistChronology`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/Chronology.html
- **Oracle Javadoc — `ZoneId`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- **Oracle Javadoc — `Instant`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- **Unicode CLDR — Unicode Locale Identifiers and time:** https://www.unicode.org/reports/tr35/

**Remember:** Java 10+'s `localizedBy(locale)` can apply **calendar, digits, and time zone from a locale** to an immutable `DateTimeFormatter`. `withChronology`, `withDecimalStyle`, and `withZone` set **each explicit override**, so **call order must reflect precedence policy**. If an application must keep outputs compliant with ISO/ASCII/IANA `ZoneId`, call `localizedBy` first and apply mandatory overrides afterward. When honoring user `ca`/`nu`/`tz`, avoid overwriting them accidentally. Always verify the final formatter via getters, fixed dates/times, and parsing when needed; never infer solely from language or a `Locale` tag.
