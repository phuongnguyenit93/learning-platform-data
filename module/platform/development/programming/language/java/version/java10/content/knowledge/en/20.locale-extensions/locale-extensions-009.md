# Relationship Between the `ca` and `nu` Keys in Unicode Locale Extensions (Java 10+)

## Lesson Objectives

`java.util.Locale` does more than store language and territory codes such as `vi-VN`, `ja-JP`, or `th-TH`. According to **IETF BCP 47** and **Unicode Locale Data Markup Language (UTS #35/LDML)**, a language tag can include **Unicode locale keywords** to describe how an application prefers to handle calendars, digits, currencies, regional rule overrides, or time zones.

Within this group, two foundational keys are:

- **`ca` — calendar**: calendar system, e.g., `buddhist`, `japanese`, `gregory`.
- **`nu` — numbering system**: digit numbering system used during formatting, e.g., `thai`, `latn`, `arab`.

The two keys are **independent yet composable**. A single locale can request both the **Buddhist calendar** and **Thai digits** simultaneously: `th-TH-u-ca-buddhist-nu-thai`.

Important historical point: **`ca` and `nu` were already supported in Java before Java 10**; specifically, Oracle's internationalization documentation notes that Java SE 9 already supported these two keys. Java 10 expanded support for **`cu`** (currency), **`fw`** (first day of week), **`rg`** (region override), and **`tz`** (time zone), and also introduced **`DateTimeFormatter.localizedBy(Locale)`** to apply localization preferences contained in a locale. `ca` and `nu` should not be presented as features introduced for the first time in Java 10.

After this lesson, you will be able to:

1. Read and construct BCP 47 tags containing `ca`/`nu` pairs.
2. Distinguish the roles of both keys and understand that they do not replace each other.
3. Use `Locale.forLanguageTag`, `Locale.Builder`, `getUnicodeLocaleType`, and `toLanguageTag`.
4. Verify their effects on `Calendar`, `Chronology`, `NumberFormat`, and especially `DateTimeFormatter.localizedBy`.
5. Understand the limitations of `withLocale`, runtime data/provider dependencies, and common i18n pitfalls.
6. Run a Java 17+ example with verified stdout.

## 1. Reading the `-u-ca-...-nu-...` Syntax

A typical BCP 47 language tag has the form:

~~~text
language [-Script] [-Region] -u-[key-type]...
~~~

The **`-u-`** segment opens the *Unicode locale extension*. The following part holds keywords consisting of a **two-character key** and a **type**:

~~~text
th-TH-u-ca-buddhist-nu-thai
│  │  │ │           │
│  │  │ │           └─ nu=thai: use Thai digits when the service supports it
│  │  │ └───────────── ca=buddhist: request the Buddhist calendar system
│  │  └─────────────── u: Unicode locale extension
│  └────────────────── region TH (Thailand)
└───────────────────── language th (Thai)
~~~

More examples:

| Language tag | `ca` | `nu` | Meaning |
| --- | --- | --- | --- |
| `ja-JP-u-ca-japanese` | `japanese` | Unspecified | Japanese/Japan, prefers Japanese calendar |
| `th-TH-u-nu-thai` | Unspecified | `thai` | Selects Thai digits when formatting numbers |
| `th-TH-u-ca-buddhist-nu-thai` | `buddhist` | `thai` | Combines Buddhist calendar and Thai digits |
| `ja-JP-u-ca-japanese-nu-latn` | `japanese` | `latn` | Japanese calendar, Latin digits `0–9` |
| `en-US-u-ca-gregory-nu-thai` | `gregory` | `thai` | English/US, Gregorian calendar, Thai digits |
| `en-US` | Unspecified | Unspecified | Uses locale/provider defaults |

Pairs appear in lowercase in the canonicalized language tag. During serialization, Unicode keys are sorted in **alphabetical order** (for instance, `ca` before `nu`), not the order of API setter calls when constructing the object.

**Do not confuse:**

- `-u-` is an **extension singleton**, not a keyword like `ca`/`nu`.
- `ca` is **calendar type**, not a country code such as `CA` (Canada).
- `nu` is not a language, region, or currency code; it specifies the numbering system.
- `th` and `TH` are the base components; `ca`/`nu` are **additional preferences** for localization services.

## 2. What Does `ca` Control?

`ca` stands for **calendar**, specifying the preferred calendar system for components that handle dates appropriately. Common meaningful types include:

- `gregory`: Gregorian calendar.
- `buddhist`: Thai Buddhist calendar.
- `japanese`: Japanese calendar with eras.

Example:

~~~java
Locale calendarLocale =
        Locale.forLanguageTag("th-TH-u-ca-buddhist");

System.out.println(calendarLocale.getUnicodeLocaleType("ca"));
// buddhist
~~~

When this locale is passed to an API supporting the `ca` key, it can adopt the requested calendar system. In Java:

~~~java
Calendar cal = Calendar.getInstance(calendarLocale);
System.out.println(cal.getCalendarType()); // buddhist on a supporting JDK
~~~

`Calendar.getInstance(Locale)` recognizes `ca`. With `java.time`, you can inspect directly:

~~~java
Chronology chronology = Chronology.ofLocale(calendarLocale);
System.out.println(chronology.getId()); // ThaiBuddhist
~~~

Here `Chronology.ofLocale` selects a **calendar system**. However, `LocalDate` normally remains an ISO date; merely creating a locale does not convert an existing `LocalDate` object's type or date value.

**Distinguish calendar system from time zone:** `ca=japanese` specifies a calendar/era system; it does **not** mean the Japan/Tokyo time zone. Time zone is an independent concept controlled by `ZoneId`, `TimeZone`, or the Unicode key `tz` in supporting APIs.

### A Calendar System Is Not Just How the Year Is Printed

A calendar system can have different year numbering, eras, and date-determination rules. Therefore, do not think `ca` simply adds or subtracts a constant from the ISO year. For instance, `japanese` involves **Japanese eras**, whereas `buddhist` has Buddhist-era year representation. For date business logic, choose the appropriate `Chronology` rather than transforming year numbers with ad-hoc arithmetic.

## 3. What Does `nu` Control?

`nu` is the **numbering system** key: it specifies the digit style or numeral system supported by certain formatting services. Common types:

| `nu` Value | Typical Meaning |
| --- | --- |
| `latn` | Latin/ASCII digits `0 1 2 ... 9` |
| `thai` | Thai digits `๐ ๑ ๒ ... ๙` |
| `arab` | Arabic-Indic digits in appropriate locales/providers |

Example:

~~~java
Locale thaiDigits = Locale.forLanguageTag("th-TH-u-nu-thai");
NumberFormat formatter = NumberFormat.getIntegerInstance(thaiDigits);

String localizedNumber = formatter.format(12345);
// On a JDK with corresponding locale data: "๑๒,๓๔๕"
~~~

The integer value `12345` **does not change**. Only the **text representation** is localized. `nu` does not convert `int`, `long`, `BigDecimal`, or Java arithmetic into another numeric system.

A way to inspect the digit character without depending on the thousands separator:

~~~java
char zero = DecimalFormatSymbols.getInstance(thaiDigits)
        .getZeroDigit();
// On a JDK supporting nu=thai, zero is the character '๐'.
~~~

However, `nu` is not an absolute mandate for **every** library:

- Locale-sensitive APIs such as `NumberFormat` can apply the numbering system.
- `String.valueOf(12345)` or `Integer.toString(12345)` takes no `Locale` and will not convert to Thai digits.
- `DecimalFormatSymbols` and `DateTimeFormatter` have their own digit-configuration mechanisms.
- Support for a given key/type combination can depend on CLDR, providers, and runtime.

Do not use `String.valueOf` output to check whether `nu` was stored in a `Locale`. Use an appropriate formatting service that accepts a Locale.

## 4. The Actual Relationship Between `ca` and `nu`

The two keys represent **two independent localization dimensions**:

| Aspect | `ca` | `nu` |
| --- | --- | --- |
| Controls | Calendar system / chronology | Digit style / numbering system |
| Typical scope | `Calendar`, `Chronology`, supporting date formatters | `NumberFormat`, `DecimalFormatSymbols`, supporting number/date formatters |
| Can exist alone? | Yes | Yes |
| Can be combined? | Yes | Yes |
| Direct effect on numeric arithmetic? | No | No |
| Automatically sets time zone? | No | No |
| Changes `Locale.getLanguage()/getCountry()`? | No | No |

Because they are independent, the same locale can:

- Use the **Buddhist** calendar while formatting numbers in **Latin digits**: `th-TH-u-ca-buddhist-nu-latn`.
- Use the appropriate **ISO/Gregorian** calendar with **Thai** digits: `th-TH-u-ca-gregory-nu-thai`.
- Use the **Japanese** calendar with ordinary **Latin** digits: `ja-JP-u-ca-japanese-nu-latn`.
- Use both the Buddhist calendar and Thai digits together: `th-TH-u-ca-buddhist-nu-thai`.

For ISO date `2024-04-13`, rendering with the Thai Buddhist chronology can display year **2567**; when `nu=thai` is also selected, the rendered digits can be `๒๕๖๗`. The two changes do not conflict: one changes **the calendar system's year field during presentation**, and the other changes **the digit glyphs**.

**Never assert** that `ca` always implies `nu`, or that `nu` always picks a matching calendar. Thailand has cultural defaults in certain APIs, but those are **default/compatibility conventions**, not a mandatory logical link between the two Unicode keywords.

## 5. Creating and Reading a Locale Containing Both Keys

### 5.1. Using `Locale.forLanguageTag`

~~~java
Locale locale =
        Locale.forLanguageTag("th-TH-u-ca-buddhist-nu-thai");

System.out.println(locale.toLanguageTag());
// th-TH-u-ca-buddhist-nu-thai

System.out.println(locale.getUnicodeLocaleType("ca")); // buddhist
System.out.println(locale.getUnicodeLocaleType("nu")); // thai
~~~

`forLanguageTag` is the current API for creating a `Locale` from a BCP 47 language tag. `toLanguageTag()` is the right way to **serialize** a Locale per BCP 47; do not use `Locale.toString()` as an interchange tag across systems because its syntax is designed for debugging/compatibility.

### 5.2. Using `Locale.Builder`

~~~java
Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("nu", "thai")
        .setUnicodeLocaleKeyword("ca", "japanese")
        .build();

System.out.println(locale.toLanguageTag());
// en-US-u-ca-japanese-nu-thai
~~~

Even though `setUnicodeLocaleKeyword("nu",...)` was called before `setUnicodeLocaleKeyword("ca",...)`, the canonicalized tag still shows **`ca` before `nu`** in alphabetical key order.

Builder is useful when choices arrive from separate configuration form fields rather than manually concatenating a language tag.

### 5.3. Distinguishing the `u` Extension from Individual Keywords

~~~java
String extension = locale.getExtension(Locale.UNICODE_LOCALE_EXTENSION);
// "ca-japanese-nu-thai"

String calendarType = locale.getUnicodeLocaleType("ca");
// "japanese"

String numberingType = locale.getUnicodeLocaleType("nu");
// "thai"
~~~

`getExtension('u')` returns the **entire content of the `u` extension**, not a single `ca` value. When you need a specific type, call `getUnicodeLocaleType("ca")` or `getUnicodeLocaleType("nu")`.

`getUnicodeLocaleKeys()` returns the set of Unicode keys on the Locale. If you need to check for both keys, use `contains("ca")` and `contains("nu")`, without relying on the **iteration order** of a `Set`.

### 5.4. What If a Key Is Absent?

~~~java
Locale simple = Locale.forLanguageTag("en-US");
String value = simple.getUnicodeLocaleType("ca"); // null
~~~

- **`null`**: the key is not defined in the Locale.
- **Empty string `""`**: the key is present without a specified type in syntactically valid cases.
- **Type string** such as `"japanese"`: the keyword is declared.

Do not confuse `null` (absent keyword) with `"gregory"` or `"latn"`: when undeclared, a service may select a **default** based on locale/provider rather than a fixed type you assumed.

Builder and Locale check **syntax**, whereas whether a type is **supported by a specific service** is a separate question. A syntactically valid tag does not guarantee a formatter/chronology understands every user-supplied type.

## 6. Impact on `Calendar` and `Chronology`

### `java.util.Calendar`

~~~java
Locale thai =
        Locale.forLanguageTag("th-TH-u-ca-buddhist-nu-thai");

Calendar calendar = Calendar.getInstance(thai);

System.out.println(calendar.getCalendarType());
// buddhist on a supporting JDK
~~~

`Calendar.getInstance` accepts a locale and can pick the calendar type via the `ca` Unicode key. However, `Calendar` also carries a **time zone**, the **current instant**, and other calendar rules. If you only want to inspect the type, call `getCalendarType()` instead of printing the entire object (which includes current time data and depends on time zone).

### `java.time.chrono.Chronology`

~~~java
Chronology chronology = Chronology.ofLocale(thai);
System.out.println(chronology.getId()); // ThaiBuddhist
~~~

`Chronology.ofLocale` can select the chronology corresponding to `ca`. An important difference is:

~~~java
Locale onlyNu = Locale.forLanguageTag("th-TH-u-nu-thai");

System.out.println(Chronology.ofLocale(onlyNu).getId());
// ISO — because ca was not specified
~~~

In `java.time`, when `ca` is absent, `Chronology.ofLocale` normally returns the ISO chronology per its contract. Do not rely on a legacy API habit of picking the Thai Buddhist Calendar for a Thai locale and assume every `java.time` API behaves identically.

When you need an explicit supported calendar system, you can use `ThaiBuddhistChronology.INSTANCE` or `JapaneseChronology.INSTANCE` in `java.time.chrono`. Chronology creation and text formatting should be designed deliberately rather than relying implicitly on country matching.

## 7. Impact on `NumberFormat` and `DecimalFormatSymbols`

`NumberFormat.getInstance(Locale)` and corresponding factories can use **`nu`** to determine digits:

~~~java
Locale thai =
        Locale.forLanguageTag("th-TH-u-ca-buddhist-nu-thai");

NumberFormat nf = NumberFormat.getIntegerInstance(thai);
String result = nf.format(12345);

// With the CLDR data of the verified JDK: "๑๒,๓๔๕"
~~~

Note three points:

1. `NumberFormat` cares about the **numbering system**: `ca=buddhist` does not turn `12345` into `12988` or another value.
2. Digit grouping separators (such as commas) can still depend on locale/provider; do not assume the same grouping separator across all configurations.
3. `NumberFormat` is a stateful mutable formatter and should not be shared unsynchronized across multiple threads simply because `Locale` is immutable.

To verify the Latin-digits variant:

~~~java
Locale japaneseWithLatin =
        Locale.forLanguageTag("ja-JP-u-ca-japanese-nu-latn");

String number = NumberFormat.getIntegerInstance(japaneseWithLatin)
        .format(12345);

// Example verified in the JDK: "12,345".
~~~

The Japanese calendar is selected by `ca`, and Latin digits by `nu`. The two preferences do not "cancel" each other out.

**Do not pass `nu` to an API that does not support it and blame Java.** `String.format`, `NumberFormat`, `DecimalFormat`, `DateTimeFormatter`, and JSON serializers have different contracts. Read the Javadoc of the formatting API actually called.

## 8. Java 10 Spotlight: `DateTimeFormatter.localizedBy(Locale)`

Since **Java 10**, `java.time.format.DateTimeFormatter` provides the method:

~~~java
public DateTimeFormatter localizedBy(Locale locale)
~~~

This method creates **a new formatter** applying the Locale's localization preferences to **calendar/chronology**, **numbering/decimal style**, and attributes like region/time zone where supported. The `ca` and `nu` keys can be applied **in a single call**.

This is the direct bridge between Locale extensions and the API added in Java 10.

### Where Does `localizedBy` Differ from `withLocale`?

The two calls look similar:

~~~java
DateTimeFormatter byLocale = base.withLocale(thai);
DateTimeFormatter fullyLocalized = base.localizedBy(thai);
~~~

However, **they must not be treated as aliases**:

- **`withLocale(locale)`**: changes the formatter's Locale; affects text/pattern localization, without automatically pulling every Unicode keyword to replace the formatter's existing chronology/decimal style.
- **`localizedBy(locale)`**: applies relevant localization components including `ca` → chronology and `nu` → decimal style, as well as region/time zone if requested and supported.

Consider the fixed ISO date **2024-04-13**:

~~~java
Locale thai = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist-nu-thai"
);

LocalDate isoDate = LocalDate.of(2024, 4, 13);
DateTimeFormatter base = DateTimeFormatter.ofPattern(
        "yyyy-MM-dd", Locale.US
);

System.out.println(base.format(isoDate));
// 2024-04-13

System.out.println(base.withLocale(thai).format(isoDate));
// 2024-04-13

System.out.println(base.localizedBy(thai).format(isoDate));
// ๒๕๖๗-๐๔-๑๓ on the verified JDK
~~~

Why:

- The base formatter uses the ISO chronology/decimal style as configured.
- `withLocale(thai)` swaps the locale, yet with a pure numeric pattern here it neither converts the ISO year to a Buddhist year nor changes digit glyphs.
- `localizedBy(thai)` applies **both the Buddhist calendar** and **Thai digits**, so the year is displayed as 2567 in the Buddhist era and numeric glyphs are Thai digits.
- The `isoDate` object itself **is unchanged**. The change occurs in **how the formatter renders the date**.

You can verify formatting intent via API instead of only comparing strings:

~~~java
DateTimeFormatter localized = base.localizedBy(thai);

System.out.println(localized.getChronology().getId());
// ThaiBuddhist

System.out.println(localized.getDecimalStyle().getZeroDigit());
// '๐' on a JDK supporting nu=thai
~~~

**Note on call order:** `localizedBy` can overwrite chronology/decimal style/zone previously set by `withXXXX` methods depending on chaining order. If an application explicitly sets `withChronology`, `withZone`, or `withDecimalStyle`, specify clearly which call takes precedence and verify the final formatter. The `localizedBy` Javadoc explicitly notes that call order can produce different results.

## 9. Complete Java 17+ Program

The following example uses **a fixed date**, independent of the current clock. The checks in the program were executed on a JDK in the test environment with matching locale data.

Save all code into **LocaleCaNuDemo.java**:

~~~java
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.chrono.Chronology;
import java.time.format.DateTimeFormatter;
import java.util.Calendar;
import java.util.Locale;

public class LocaleCaNuDemo {
    public static void main(String[] args) {
        Locale thai = Locale.forLanguageTag(
                "th-TH-u-ca-buddhist-nu-thai"
        );
        Locale japanese = Locale.forLanguageTag(
                "ja-JP-u-ca-japanese-nu-latn"
        );

        Locale built = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("nu", "thai")
                .setUnicodeLocaleKeyword("ca", "japanese")
                .build();

        System.out.println("thai tag: " + thai.toLanguageTag());
        System.out.println("thai ca: "
                + thai.getUnicodeLocaleType("ca"));
        System.out.println("thai nu: "
                + thai.getUnicodeLocaleType("nu"));
        System.out.println("thai extension: "
                + thai.getExtension(Locale.UNICODE_LOCALE_EXTENSION));
        System.out.println("thai calendar type: "
                + Calendar.getInstance(thai).getCalendarType());
        System.out.println("thai chronology: "
                + Chronology.ofLocale(thai).getId());
        System.out.println("thai formatted: "
                + NumberFormat.getIntegerInstance(thai).format(12345));
        System.out.println("thai zero: "
                + DecimalFormatSymbols.getInstance(thai).getZeroDigit());

        System.out.println("japanese tag: " + japanese.toLanguageTag());
        System.out.println("japanese ca: "
                + japanese.getUnicodeLocaleType("ca"));
        System.out.println("japanese nu: "
                + japanese.getUnicodeLocaleType("nu"));
        System.out.println("japanese calendar type: "
                + Calendar.getInstance(japanese).getCalendarType());
        System.out.println("japanese formatted: "
                + NumberFormat.getIntegerInstance(japanese).format(12345));

        System.out.println("builder tag: " + built.toLanguageTag());
        System.out.println("builder ca: "
                + built.getUnicodeLocaleType("ca"));
        System.out.println("builder nu: "
                + built.getUnicodeLocaleType("nu"));
        System.out.println("builder extension: "
                + built.getExtension(Locale.UNICODE_LOCALE_EXTENSION));

        LocalDate date = LocalDate.of(2024, 4, 13);
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "yyyy-MM-dd", Locale.US
        );

        System.out.println("base: " + base.format(date));
        System.out.println("withLocale: "
                + base.withLocale(thai).format(date));
        System.out.println("localizedBy: "
                + base.localizedBy(thai).format(date));
        System.out.println("localized chronology: "
                + base.localizedBy(thai).getChronology().getId());
        System.out.println("localized decimal zero: "
                + base.localizedBy(thai).getDecimalStyle().getZeroDigit());

        Locale onlyNu = Locale.forLanguageTag("th-TH-u-nu-thai");
        System.out.println("no ca: "
                + Chronology.ofLocale(onlyNu).getId());

        Locale latinDigits = Locale.forLanguageTag(
                "th-TH-u-ca-buddhist-nu-latn"
        );
        System.out.println("no thai digits: "
                + NumberFormat.getIntegerInstance(latinDigits).format(12345));
    }
}
~~~

Compile and run:

~~~bash
javac LocaleCaNuDemo.java
java LocaleCaNuDemo
~~~

**Verified stdout on a JDK with matching locale data:**

~~~text
thai tag: th-TH-u-ca-buddhist-nu-thai
thai ca: buddhist
thai nu: thai
thai extension: ca-buddhist-nu-thai
thai calendar type: buddhist
thai chronology: ThaiBuddhist
thai formatted: ๑๒,๓๔๕
thai zero: ๐
japanese tag: ja-JP-u-ca-japanese-nu-latn
japanese ca: japanese
japanese nu: latn
japanese calendar type: japanese
japanese formatted: 12,345
builder tag: en-US-u-ca-japanese-nu-thai
builder ca: japanese
builder nu: thai
builder extension: ca-japanese-nu-thai
base: 2024-04-13
withLocale: 2024-04-13
localizedBy: ๒๕๖๗-๐๔-๑๓
localized chronology: ThaiBuddhist
localized decimal zero: ๐
no ca: ISO
no thai digits: 12,345
~~~

**Why the outputs are right:**

1. `toLanguageTag` returns a canonicalized BCP 47 tag with `ca` and `nu` in alphabetical key order.
2. `getUnicodeLocaleType` reads each keyword's type independently.
3. `getExtension(Locale.UNICODE_LOCALE_EXTENSION)` returns the `u` segment without the `u-` prefix.
4. `Calendar.getInstance(thai)` selects `buddhist`; `Chronology.ofLocale(thai)` selects `ThaiBuddhist`.
5. `NumberFormat` uses Thai digits when `nu=thai`, and Latin digits when `nu=latn`.
6. Builder yields the canonicalized tag matching the requested structure even though `nu` was set before `ca`.
7. `DateTimeFormatter.withLocale` does not apply the chronology/decimal style changes of `localizedBy`; `localizedBy` renders ISO year 2024 as Buddhist year 2567 in Thai digits.
8. `Chronology.ofLocale` with a Locale carrying **only `nu`** returns the ISO chronology, proving `nu` does not automatically select `ca`.

**Reproducibility limits:** digit glyphs, date patterns, separators, and certain calendar types also depend on locale provider/CLDR and runtime configuration. The stdout shown above is the actual result verified on a JDK with matching data; if an environment uses another provider or a minimized runtime image lacking locale data, differences may occur. Use **types/tags** to test Locale creation; test **formatting** on the target environment.

## 10. Relating Java 10 to `cu`, `fw`, `rg`, and `tz`

To situate `ca` and `nu` accurately in Java 10, place them alongside the extensions added in that release:

| Key | Supported in JDK Before Java 10? | Added in JDK 10? | Primary Role |
| --- | --- | --- | --- |
| `ca` | Yes | No | Calendar/chronology selection |
| `nu` | Yes | No | Numbering system selection |
| `cu` | — | **Yes** | Currency type, e.g., `cu-eur`, `cu-jpy` |
| `fw` | — | **Yes** | First day of week, e.g., `fw-mon` |
| `rg` | — | **Yes** | Region override for localization data |
| `tz` | — | **Yes** | Time-zone preference in supporting services |

**Relationships among keys:**

- `ca` and `nu` are two **explicit** choices that can be combined with the newer keys.
- `fw` concerns the first day of week; it is **not** a way to select a calendar system. You can use `ca` and `fw` simultaneously to express two distinct intents.
- `cu` selects the **currency** formatted by supporting services; `nu` selects the **digit numbering system**. Wanting Euro does not imply switching Latin digits to Thai.
- `rg` can influence region-based localization defaults; when **`nu` is explicitly declared**, `NumberFormat` prioritizes digits from `nu` over the implicit numbering implied by `rg`. For `DateTimeFormatter.localizedBy`, the documentation also states that explicit `ca`/`nu` take precedence over corresponding defaults derived from `rg`.
- `tz` controls the time zone in supporting APIs; it does not replace `ca` or `nu`.

Example multi-key structures:

~~~text
en-US-u-ca-japanese-nu-latn
th-TH-u-ca-buddhist-nu-thai
en-US-u-ca-gregory-fw-mon-nu-latn
~~~

Not every service consumes all keys present in the same tag. A `Locale` simply **stores requested preferences**; actual behavior belongs to each API and locale provider.

### Why Is Java 10 Particularly Notable Here?

One prominent addition in JDK 10 is **`DateTimeFormatter.localizedBy(Locale)`**, allowing a formatter to read and apply Unicode Locale preferences simultaneously, including **`ca` and `nu`**. As a result, a single tag can specify both chronology and digit display without forcing the application to configure each property via separate `withChronology`/`withDecimalStyle` calls.

However, if a business contract requires fixed settings, explicitly setting chronology/decimal style/zone remains completely valid and often clearer.

## 11. Note the Differences Between `Calendar` and `java.time`

`java.util.Calendar` remains supported; there is no need to label it a removed API. For new date-time code, however, `java.time` types provide a clearer immutable model.

**With the same `th-TH`, when `ca` is omitted, APIs can use different defaults.** According to `Chronology.ofLocale` documentation, when `ca` is absent the result is normally **ISO**, even though `Calendar.getInstance` follows cultural/compatibility conventions and may pick a different calendar for Thailand.

To avoid guesswork:

~~~java
Locale explicit = Locale.forLanguageTag("th-TH-u-ca-buddhist");
Chronology chronology = Chronology.ofLocale(explicit);
// ThaiBuddhist when supported
~~~

In systems storing dates, prefer keeping date values in a **clear internal standard** (usually ISO `LocalDate` or an `Instant`), then applying calendar/numbering at the presentation layer. Do not convert core data into locale-formatted numeral strings and assume every consumer understands them.

A common mistake:

~~~java
// Business data is still the number 2024:
int year = 2024;

// A localized formatter may display the year as 2567,
// but that does not mean the year variable above changed to 2567.
~~~

Displaying a year in another calendar system can involve eras, month/day shifts, and conversion rules; never blindly add 543 to arbitrary date objects or calendars.

## 12. Notes on Provider Support and Locale Validity

BCP 47 keywords are a **preference-description protocol**, not a guarantee that every runtime/formatter honors every value.

### 12.1. Valid Syntax Does Not Mean Supported Type

~~~java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-japanese-nu-thai"
);
~~~

The tag above is syntactically valid. However, if an application accepts arbitrary types from config or requests, verify that they fall within the set of values/chronologies supported by the target system.

`Locale.Builder` validates syntax and can throw `IllformedLocaleException` on malformed input. It is **not a validator** guaranteeing every calendar/numbering type actually works in every service. For calendar choices, you can check `Calendar.getAvailableCalendarTypes()` or resolve chronologies via the appropriate APIs.

### 12.2. Runtime Images and Locale Providers

In custom JDK builds created with `jlink`, locale data can be trimmed. Locale providers can also differ by environment. Formatting results shown in examples should be tested on the exact runtime where the application deploys.

Even when `getUnicodeLocaleType("nu")` returns `"thai"`, that only proves **the Locale holds the request**, not that every third-party library or formatter emits Thai digit glyphs.

### 12.3. Do Not Omit Per-Operation Locale

~~~java
Locale locale = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist-nu-thai"
);

// The operation's Locale must be passed to the service used:
NumberFormat numbers = NumberFormat.getIntegerInstance(locale);
DateTimeFormatter dates = DateTimeFormatter
        .ofPattern("yyyy-MM-dd", Locale.US)
        .localizedBy(locale);
~~~

Assigning a `Locale` to a variable **does not automatically change** all formatting across the application. APIs that take no `Locale` continue operating under their own contracts.

Calling `Locale.setDefault` mutates JVM-wide default state and can affect other threads/code blocks. Never change the global default just to print one localized value; pass Locale explicitly where needed.

## 13. Common Mistakes

| Mistake or Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| “Java 10 first supported `ca` and `nu`.” | Per Oracle's guide, those two keys were supported before Java 10. | State clearly that Java 10 expanded `cu/fw/rg/tz` and added `DateTimeFormatter.localizedBy`. |
| Using `ca` to request Thai digits | `ca` chooses calendar, not numbering. | Use `nu=thai`. |
| Using `nu` to switch to the Buddhist era | `nu` chooses digit glyphs, not chronology. | Use `ca=buddhist` with a supporting calendar API. |
| Thinking `ca` and `nu` cannot be combined | They are two independent Unicode keywords. | Use a `-u-ca-...-nu-...` tag. |
| Writing `ca-TH` instead of a valid type | `TH` is a region code, not a calendar type. | Use `ca-buddhist`, `ca-japanese`, `ca-gregory` as needed. |
| Using `Locale.toString()` as an interchange tag | `toString` uses debugging/compatibility syntax. | Use `toLanguageTag()`. |
| Thinking `withLocale` always equals `localizedBy` | `localizedBy` applies chronology/decimal style from keywords. | Call the right API and inspect the final formatter. |
| Assuming `th-TH` always means Thai Buddhist in all APIs | `Calendar` and `Chronology.ofLocale` have different defaults. | Declare `ca` explicitly when business logic needs it. |
| Testing digits with `Integer.toString` | Not a locale-sensitive formatter. | Use `NumberFormat` or a configured formatter. |
| Thinking `nu=thai` changes numeric values | Presentation/formatting only, not arithmetic. | Store/compare core values independently of locale. |
| Thinking `Locale.Builder` guarantees every type is supported | Builder primarily checks syntax. | Check runtime/services and have a clear fallback. |
| Hardcoding one date pattern/output string across all providers | CLDR/providers and runtimes can differ. | Test in the deployment environment; check needed properties. |
| Calling `Locale.setDefault` arbitrarily | Mutates JVM-wide default state. | Pass Locale per request/operation. |
| Confusing `ca` with time zone | Calendar system and time zone are separate choices. | Specify `ZoneId`/`tz` when needed. |

## 14. Choosing the Right API by Purpose

| Situation | API to Use | Role of `ca`/`nu` |
| --- | --- | --- |
| Store or pass user locale preferences | `Locale.forLanguageTag`, `toLanguageTag`, `Locale.Builder` | Stores `ca`/`nu` pairs in BCP 47 |
| Query which calendar type a locale requests | `getUnicodeLocaleType("ca")` | Reads the `ca` preference |
| Query which numbering system a locale requests | `getUnicodeLocaleType("nu")` | Reads the `nu` preference |
| Obtain a `Calendar` for a locale | `Calendar.getInstance(locale)` | `ca` can determine Calendar type |
| Obtain a calendar system in `java.time` | `Chronology.ofLocale(locale)` | `ca` selects chronology |
| Format numbers with locale digits | `NumberFormat.getInstance(locale)` | `nu` can determine numbering |
| Format dates with both calendar and digits | `DateTimeFormatter.localizedBy(locale)` | Applies `ca` and `nu` together (Java 10+) |
| Require an invariant chronology | `withChronology(...)` or `ThaiBuddhistChronology` | Does not rely solely on locale preference |
| Require invariant digit formatting | `withDecimalStyle(...)` or `DecimalFormatSymbols` | Can be set explicitly with tight control |
| Store date/time/numbers in machine-readable protocols | `LocalDate`, `Instant`, explicit ISO formats | Prevents display locale from altering machine contracts |

Design principle: **Locale expresses preferences; formatters/chronologies apply those preferences if their contracts permit.** When machine-readable formats must be invariant across locales, never use the output of a localized formatter as a protocol storage standard.

## 15. Self-Check

### Exercise 1 — Identifying Two Keywords

~~~java
Locale x = Locale.forLanguageTag(
        "ja-JP-u-ca-japanese-nu-latn"
);
~~~

Question: What do `x.getUnicodeLocaleType("ca")` and `x.getUnicodeLocaleType("nu")` return?

**Answer:** `"japanese"` and `"latn"`, respectively. This requests the **Japanese calendar** and **Latin digits**. The two preferences are not mutually exclusive.

### Exercise 2 — Only `nu`

~~~java
Locale x = Locale.forLanguageTag("th-TH-u-nu-thai");
Chronology chronology = Chronology.ofLocale(x);
~~~

Question: What is `chronology.getId()` per `Chronology.ofLocale`'s contract?

**Answer:** `ISO`, because the Locale has no `ca`. `nu=thai` does not select the Buddhist chronology on its own.

### Exercise 3 — Only `ca`

~~~java
Locale x = Locale.forLanguageTag("th-TH-u-ca-buddhist");
~~~

Question: Can you assert that every `NumberFormat` must use Thai digits just because `ca=buddhist`?

**Answer:** **No**. `ca` is the calendar key. If the application requires Latin or Thai digits specifically, declare `nu` and use a supporting formatting service.

### Exercise 4 — Java 10's `DateTimeFormatter`

~~~java
Locale x = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist-nu-thai"
);
DateTimeFormatter fmt = DateTimeFormatter
        .ofPattern("yyyy-MM-dd", Locale.US)
        .localizedBy(x);
~~~

Question: Which two settings on `fmt` are applied from the Locale?

**Answer:** Buddhist chronology (`ca=buddhist`) and Thai decimal/numbering style (`nu=thai`). The formatter can display ISO date `2024-04-13` as `๒๕๖๗-๐๔-๑๓` on a runtime with matching data.

### Exercise 5 — Distinguishing Version History

Question: Did Java 10 first introduce `ca` and `nu`, or did it expand other keys?

**Answer:** `ca`/`nu` **already existed earlier**. Java 10 added support for `cu`, `fw`, `rg`, and `tz` in relevant classes and introduced `DateTimeFormatter.localizedBy(Locale)`, making it easier to apply calendar/numbering choices from Unicode locale extensions.

### Exercise 6 — Checking Configuration Errors

A system accepts arbitrary tags from users and checks only `getUnicodeLocaleType("ca")` to validate the calendar. Is this sufficient?

**Answer:** Not yet. That call only reads **the type recorded in the Locale**, without guaranteeing that a given calendar/chronology provider supports it. Validate against the allowed calendar set and test actual service configuration, with an explicit fallback or error.

## 16. Summary and Official Documentation

- **`ca` selects the calendar system; `nu` selects the numbering system.** They are two independent Unicode locale keywords that can appear together inside `-u-`.
- Example syntax: **`th-TH-u-ca-buddhist-nu-thai`**.
- `Locale.forLanguageTag`, `Locale.Builder`, `getUnicodeLocaleType`, and `toLanguageTag` help create, inspect, and exchange Locales explicitly.
- `Calendar` and `Chronology` can read `ca`; `NumberFormat` and `DecimalFormatSymbols` can use `nu`.
- **`DateTimeFormatter.localizedBy(Locale)` from Java 10** is the key API to apply a locale's calendar and numbering system together; **`withLocale` is not equivalent**.
- `ca` and `nu` were not new in Java 10; that release expanded support for **`cu/fw/rg/tz`** in appropriate services.
- Locale expresses preferences, while formatters/providers decide execution. There is no guarantee every type is supported on every runtime.
- Do not mix display formatting with core data; arithmetic and date/time values are not transformed merely by picking a Locale.

References:

- [Oracle — Internationalization Enhancements in JDK 10](https://docs.oracle.com/en/java/javase/17/intl/internationalization-enhancements1.html): distinguishes pre-existing `ca/nu` from `cu/fw/rg/tz` added in Java 10.
- [Java SE 17 — `Locale` and Unicode locale extensions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html)
- [Java SE 17 — `Locale.Builder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html)
- [Java SE 17 — `DateTimeFormatter.localizedBy(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html#localizedBy(java.util.Locale))
- [Java SE 17 — `Chronology.ofLocale(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/chrono/Chronology.html#ofLocale(java.util.Locale))
- [Java SE 17 — `NumberFormat`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html)
- [Java SE 17 — `Calendar.getCalendarType()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Calendar.html#getCalendarType())

**Conclusion:** In Locale extensions, **`ca` is the calendar system and `nu` is the numbering system**. They complement one another and can be combined inside a single BCP 47 tag. The key Java 10 takeaway is **`DateTimeFormatter.localizedBy` and expanded support for additional Unicode keys**; for reliable formatting, pass Locale explicitly, verify which APIs consume the extensions, and test on the target runtime.