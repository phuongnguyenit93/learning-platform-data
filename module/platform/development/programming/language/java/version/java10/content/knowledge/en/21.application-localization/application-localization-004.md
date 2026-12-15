# Region override `rg` and regional conventions in Java applications

## 1. Why do we need a "region override"?

An application may need a **display language** that differs from **conventions commonly used in a region**. For example, a user wants a US English interface, yet wants certain regional defaults as used in the United Kingdom: default currency in pounds sterling or weeks starting on Monday.

If you only use `Locale.forLanguageTag("en-US")`, localization data is typically drawn from English, United States. If you switch completely to `Locale.forLanguageTag("en-GB")`, you also change the base region component of the Locale. However, there is a third option: **keep the original Locale and add a region override**.

~~~java
Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
~~~

This Locale still has:

- Base language: `en` — English.
- Base region: `US` — United States.
- Unicode locale extension: `rg=gbzzzz` — requests **using defaults belonging to the GB region** in services that support `rg`.

`rg` stands for **Region Override**, a key belonging to the **Unicode locale extension** in BCP 47 language tags. Java **10** added support for the `rg` key in relevant localization APIs; this support continues in modern Java.

**Most important point:** `rg` **does not change `Locale.getCountry()` from `US` to `GB`**. It only adjusts **how certain region-based default values are looked up**. It is not a way to declare which country a user is located in, nor a way to determine nationality, taxes, legal jurisdiction, shipping address, or actual time zone.

### Learning objectives

After this lesson you can:

1. Read and construct tags such as `en-US-u-rg-gbzzzz` properly, or build them with `Locale.Builder`.
2. Explain the difference between a **base region** and a **region override**.
3. Know which APIs support `rg`: `Currency`, `NumberFormat`, `DecimalFormatSymbols`, `WeekFields`, and the corresponding date/time formatters.
4. Distinguish **defaults inferred from `rg`** from **explicit** selections such as `cu` for currency or `fw` for first day of the week.
5. Understand why not every formatting detail changes: language, symbol rendering, and separators can still depend on the base locale and data source.
6. Use `rg` without mutating the JVM-wide default `Locale` and without assigning business-critical values by mistake.
7. Run Java 17+ examples and write tests that do not depend entirely on a single JDK's CLDR formatting patterns.

## 2. Version context: what did Java 10 add?

`java.util.Locale` already supported **IETF BCP 47** language tags before Java 10. What was new in **Java 10** was not creating BCP 47 or `Locale.forLanguageTag`, but expanding **JDK services to understand and apply Unicode locale keys** defined in Unicode LDML/CLDR.

The keys highlighted in the JDK 10 Internationalization documentation:

| Key | Name | Role |
| --- | --- | --- |
| `cu` | Currency type | Explicitly selects a currency, e.g., `jpy`. |
| `fw` | First day of week | Specifies the first day of the week, e.g., `sun` or `mon`. |
| **`rg`** | **Region override** | Uses a substitute region for **certain region-based defaults**. |
| `tz` | Time zone | Specifies a time zone using a Unicode locale extension supported by APIs. |

Other keys such as `ca` (calendar) and `nu` (numbering system) were already supported earlier in their corresponding APIs. Modern Java still uses `rg`; you do not need to look for a "new replacement for `rg`" to achieve this behavior.

**Do not confuse API introduction dates:**

- `Locale.forLanguageTag` and `Locale.Builder` existed before Java 10.
- `Currency.getInstance(Locale)` existed before Java 10, but JDK 10 expanded `rg`/`cu` handling.
- `WeekFields.of(Locale)` existed before Java 10, but extensions such as `rg`/`fw` took effect in Java 10+.
- `DateTimeFormatter.localizedBy(Locale)` was introduced **in Java 10**, applying localized values from Locale extensions.
- `Locale.of(...)` appeared in versions newer than Java 17; the examples in this lesson use `forLanguageTag`/`Builder` to run on **Java 17+**.

## 3. Decoding the tag `en-US-u-rg-gbzzzz`

~~~text
en-US-u-rg-gbzzzz
│  │  │ │  └────── gbzzzz: region GB with suffix zzzz
│  │  │ └───────── rg: Unicode key "region override"
│  │  └─────────── u: Unicode locale extension
│  └────────────── US: base region
└───────────────── en: base language
~~~

Meaning:

- `en-US` identifies the base Locale as English, United States region.
- `-u-` begins the **Unicode extension** in BCP 47.
- `-rg-` is the **region override** key.
- `gbzzzz` specifies **GB** as the region used to obtain certain region defaults; `zzzz` is the standard suffix representing the **entire region**.

Common syntax for a full region:

~~~text
language[-Script][-REGION]-u-rg-<region-code>zzzz
~~~

Where `<region-code>` is usually a valid **two-letter** region code, such as `us`, `gb`, `jp`, `vn`. UTS #35 defines additional rules for valid region codes and subdivisions; applications should not assume every string resembling a region code is supported by all providers.

Some examples:

| Language tag | Interpretation |
| --- | --- |
| `en-US` | English, base region US, no `rg`. |
| `en-GB` | English, base region GB. |
| `en-US-u-rg-gbzzzz` | Base English/US; use certain GB regional defaults. |
| `en-GB-u-rg-uszzzz` | Base English/GB; use certain US regional defaults. |
| `fr-FR-u-rg-uszzzz` | Base French/FR; use certain US region defaults. |
| `vi-VN-u-rg-jpzzzz` | Base Vietnamese/VN; request certain JP regional defaults. |

**Letter case:** BCP 47 tags are case-insensitive in these components. Java normalizes language tags according to `Locale` rules. When reading via `getUnicodeLocaleType("rg")`, you typically receive lowercase `"gbzzzz"`.

**Do not write `en-US-rg-GB`:** it omits `u` and the proper region suffix. `rg` is a Unicode **extension key**, not an arbitrary second region subtag in BCP 47.

## 4. `rg` does not change `getCountry()` — the most important distinction

~~~java
import java.util.Locale;

// Inside a method:
Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(regional.getLanguage());             // en
System.out.println(regional.getCountry());              // US
System.out.println(regional.getUnicodeLocaleType("rg"));// gbzzzz
~~~

The three calls query **three different pieces of information**:

1. `getLanguage()`: the language in the base Locale.
2. `getCountry()`: the **base** region code, which does not automatically change when `rg` is set.
3. `getUnicodeLocaleType("rg")`: the requested region override value, if present.

Thus, an application can retain the identifying locale metadata **en-US** while proposing **GB** regional defaults for operations that support the extension.

**Never infer:**

~~~java
// SEMANTICALLY WRONG:
String actualResidence = regional.getUnicodeLocaleType("rg");
~~~

`rg` is a **presentation/localization preference**, not evidence of physical location, citizenship, residency, IP geolocation, billing country, or shipping address.

If you need a country for tax, legal, KYC, or shipping logic, use a **verified business data field**. Never use a locale preference to determine those attributes.

## 5. Two ways to construct a Locale with `rg`

### 5.1. Approach 1 — `Locale.forLanguageTag`

~~~java
Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
~~~

Suitable when receiving an already standardized BCP 47 tag or storing a text configuration. This form is concise, easy to pass across APIs, and can combine multiple Unicode extensions.

Note that `Locale.forLanguageTag` **is not a complete validator for business preferences**. A language tag may be syntactically valid yet contain a region/value unsupported by a provider, or contain malformed parts handled per the parser's recovery rules. For external input, validate allowed keys/values and actual runtime support.

### 5.2. Approach 2 — `Locale.Builder`

~~~java
Locale regional = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .build();
~~~

This approach works well when language, base region, and region preference come from separate fields.

You can also start from an existing Locale:

~~~java
Locale base = Locale.forLanguageTag("en-US");

Locale regional = new Locale.Builder()
        .setLocale(base)
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .build();
~~~

`Builder` catches **certain syntax errors** early via `IllformedLocaleException` when input is structurally invalid. However, valid syntax **does not mean** the overridden region is accepted by every localization service or has full CLDR data.

### 5.3. Checking the result after creation

~~~java
Locale fromTag = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
Locale fromBuilder = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .build();

System.out.println(fromTag.equals(fromBuilder)); // true
~~~

`Locale` is an immutable value object: the Builder returns a new Locale, **does not modify the base Locale**, and does not alter `Locale.getDefault()`.

You can read `toLanguageTag()` to pass a normalized tag, but do not assume merely because a tag contains `rg` that every API applies the extension. To know whether it takes effect, check the **contract of each API consuming the Locale**.

## 6. Practical support: which APIs react to `rg`?

In Java 10+ and modern JDKs, `rg` is used by several services to choose region-based defaults:

| API | What `rg` can affect | What must not be assumed |
| --- | --- | --- |
| `Currency.getInstance(locale)` | Default currency for the override region. | Does not prove a transaction must be settled in that currency. |
| `NumberFormat.getCurrencyInstance(locale)` | Default currency/relevant formatting rules per provider. | Does not determine monetary amounts or taxes; exact string output is not guaranteed across all JDKs. |
| `NumberFormat.getInstance(locale)` | Regional locale data supported by the provider. | Does not replace all symbols/syntax of the base language. |
| `DecimalFormatSymbols.getInstance(locale)` | Symbol values within the scope of region override. | Does not automatically change every decimal separator to match the override country. |
| `WeekFields.of(locale)` | First day of the week and week rules per region. | Does not change time zones or underlying `LocalDate` values. |
| `Calendar.getInstance(locale)` | Week conventions in a legacy API that still supports it. | `Calendar` should not be preferred as the date-time API for new code. |
| `DateTimeFormatter.localizedBy(locale)` | Localized settings including region/calendar/decimal style/timezone **within the scope of respective extensions**. | Does not automatically alter the application's `ZoneId` solely because `rg` is present. |
| `java.text.DateFormat` | Certain regional calendar/date formatting defaults. | Does not guarantee identical locale patterns across CLDR data versions. |
| `DecimalStyle.of(locale)` | Numeric symbols retrieved from the locale by supporting services. | Does not change numeric units or convert measurement units. |

**Distinguish standard from implementation:** Javadoc across several classes mentions `rg` support, but does not promise that every **key/type**, provider, language–region pair, or locale data value behaves identically. Applications may run on a JDK/CLDR/provider different from your development environment; test critical cases.

### 6.1. There is no single "switch region for all of Java" toggle

`rg` takes effect only when **a specific API understands the extension**. It does not cause general APIs such as `String.length()`, `Math.max()`, `Path.of()`, or networking APIs to alter behavior by region.

Even among localization APIs, some symbols come from the **language** while other defaults come from the **region**. Thus a locale `fr-FR-u-rg-uszzzz` may still display a French decimal comma on a particular JDK/provider; do not treat that as "`rg` is broken."

## 7. Example 1 — default currency from region override

~~~java
import java.util.Currency;
import java.util.Locale;

Locale base = Locale.forLanguageTag("en-US");
Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(Currency.getInstance(base).getCurrencyCode());     // USD
System.out.println(Currency.getInstance(regional).getCurrencyCode());// GBP
~~~

In current JDK data:

- `en-US` defaults to US dollar (**USD**).
- `en-US-u-rg-gbzzzz` requests GB region defaults, so `Currency.getInstance` returns **GBP**.
- `regional.getCountry()` still returns **US**.

This example directly demonstrates that **region override is a preference lookup**, not an operation that changes the base country.

### 7.1. Formatting monetary values

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;

var currencyFormat = NumberFormat.getCurrencyInstance(regional);
String display = currencyFormat.format(new BigDecimal("1234.50"));
~~~

On JDK 24 tested with default CLDR data, `display` is `£1,234.50`. However, **currency text, symbol placement, spacing, number patterns, and display rules** can vary across locale data/providers/JDKs. Never store the `display` string as the source monetary value, and never treat it as an invariant data-interchange format.

### 7.2. Transactions must use an explicit `Currency`

If a user **actually pays in USD**, you must not automatically switch the transaction to GBP just because of `rg=GB`. Keep the **currency code** of the transaction itself in your domain model, e.g., `Currency.getInstance("USD")`.

~~~java
var format = NumberFormat.getCurrencyInstance(regional);
format.setCurrency(Currency.getInstance("USD"));

String shownUsd = format.format(new BigDecimal("1234.50"));
~~~

`setCurrency` adjusts the formatter object to use the selected currency; if exact fraction digits or business rules are required, explicitly verify fraction digits and related settings rather than inferring from `Locale` alone.

**Rule:** `rg` is useful for choosing **display defaults**; transaction currency, exchange-rate conversions, and financial regulations are **separate** data and policies.

## 8. Example 2 — first day of week and week rules

Calendar conventions vary by region. `WeekFields.of(Locale)` is the modern API in `java.time.temporal` for looking up the first day of the week and the minimal days in the first week of the year.

~~~java
import java.time.temporal.WeekFields;
import java.util.Locale;

Locale us = Locale.forLanguageTag("en-US");
Locale ukRules = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(WeekFields.of(us).getFirstDayOfWeek());      // SUNDAY
System.out.println(WeekFields.of(ukRules).getFirstDayOfWeek()); // MONDAY
~~~

On JDK 24 tested:

- US has weeks starting on **Sunday**, with minimal days in the first week equal to **1**.
- GB has weeks starting on **Monday**, with minimal days in the first week equal to **4**.
- `rg=gbzzzz` brings GB week conventions into a base `en-US` locale.

`WeekFields.of(ukRules).getMinimalDaysInFirstWeek()` returns **4** in the example. This is a week-definition rule; it can affect **week-of-year** and **week-based-year** near year boundaries, making it critical in weekly reports.

### 8.1. `fw` overrides the first day of the week implied by `rg`

~~~java
Locale chosenWeek = Locale.forLanguageTag(
        "en-US-u-fw-sun-rg-gbzzzz"
);

System.out.println(
        WeekFields.of(chosenWeek).getFirstDayOfWeek()
); // SUNDAY
~~~

Because `fw=sun` is an **explicit** first-day-of-week specification, it takes precedence over the default first day implied by `rg=GB`.

This **does not mean** all remaining week rules such as minimal days in the first week revert to US. `fw` targets **first day of week**, while other properties continue to be resolved within the applicable locale/region scope.

### 8.2. Week calculations for business data must be consistent

If the UI uses `rg` to display a calendar while the backend uses a fixed week rule (such as ISO weeks), you may end up with two different week numbers near the start or end of the year.

When a **report definition** explicitly mandates "a week always starts on Monday and uses ISO rules," declare that logic explicitly via `WeekFields.ISO` or `WeekFields.of(DayOfWeek.MONDAY, 4)` rather than deriving it from per-user display preferences.

When the goal is a calendar **matching the user's regional convention**, `WeekFields.of(userLocale)` with `rg` is the right expression.

## 9. Example 3 — formatting dates by region while keeping the language

`java.time.format.DateTimeFormatter` supports localized formatters:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale base = Locale.forLanguageTag("en-US");
Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

var date = LocalDate.of(2024, 12, 31);
var shortDate = DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT);

System.out.println(shortDate.localizedBy(base).format(date));
System.out.println(shortDate.localizedBy(regional).format(date));
~~~

**Observed output on JDK 24, default CLDR:**

~~~text
12/31/24
31/12/2024
~~~

The same `LocalDate` is rendered using two different date conventions. With `rg=GB`, day-month-year is formatted with a pattern matching GB region data, while **the Locale's base language remains `en`**.

**Do not hardcode** that every JDK prints these exact two patterns. CLDR and providers can update patterns, zero-padding, or year length. In business tests, focus on **data semantics** and use a stable contract format when exchanging data between systems.

### 9.1. `localizedBy(Locale)` differs from `withLocale(Locale)`

`DateTimeFormatter.localizedBy(locale)` (since Java 10) has a contract to apply localized values from Unicode extensions such as `ca`, `nu`, `rg`, and `tz` to the formatter. `withLocale(locale)` primarily sets the Locale used for subsequent text/pattern lookups.

Per Javadoc, `withLocale` stores the passed Locale **without processing all localized settings at call time**; if the Locale has extensions, parts of them may be used later. `localizedBy` can also change the formatter's **chronology, decimal style, or timezone** according to relevant extensions.

Therefore **do not treat the two methods as completely synonymous**; when the explicit goal is applying `rg` and regional settings to a formatter, check `localizedBy` and the specific formatter's specification.

### 9.2. `rg` is not a time zone

A locale **does not determine a user's exact time zone**. The United States, the United Kingdom, and many other countries have their own time-zone histories and daylight saving rules; a country code is no substitute for `ZoneId`.

~~~java
import java.time.ZoneId;

ZoneId displayZone = ZoneId.of("Europe/London");
~~~

If you need to convert an `Instant` into a local date/time, use an **explicit `ZoneId`** or a defined timezone policy instead of inferring it from `rg`.

The Unicode locale key `tz` is a **separate** key understood by supporting APIs; do not confuse it with `rg`. `rg` provides only region defaults within supported scopes; it has no authority to shift the system clock or modify `ZoneId.systemDefault()`.

## 10. Example 4 — why might the decimal separator not change?

A common mistake is interpreting "region override" as a command to **turn all locale data into another country's data**.

Consider:

~~~java
import java.text.DecimalFormatSymbols;
import java.util.Locale;

Locale french = Locale.forLanguageTag("fr-FR");
Locale frenchWithUsRules =
        Locale.forLanguageTag("fr-FR-u-rg-uszzzz");

System.out.println(
        DecimalFormatSymbols.getInstance(french).getDecimalSeparator()
);
System.out.println(
        DecimalFormatSymbols.getInstance(frenchWithUsRules).getDecimalSeparator()
);
~~~

**On JDK 24, both lines print a comma `,`.**

Reason: only information falling within **region-specific defaults** that a service actually looks up via `rg` is adjusted. Many numeric/symbol conventions can still come from the base language's data or fallback resolution. Here French still influences the decimal separator.

**Conclusion:** `rg=uszzzz` does not mean `fr-FR-u-rg-uszzzz` becomes `en-US` in every respect. A region override **does not replace language** and does not force every separator to become a period.

If business requirements specify "the decimal separator must be a period" or "exchanged numbers must use ASCII and a period," define an explicit **machine format** instead of using `rg` as a way to force all symbols.

### 10.1. Data formats for machine reading must be stable

When transmitting numbers over APIs, JSON, or strictly parsed payloads, never use the output of a locale-dependent `NumberFormat` as the default interchange string. Use the format specified by the protocol or data standard.

For UIs, `NumberFormat` is very helpful; for storing money, calculations, or protocols, use numeric types and explicit currency code fields. **Localize presentation**, do not conflate localized presentation with serialization.

## 11. Precedence order between `rg` and other Unicode locale keys

`rg` typically supplies **implicit defaults** for a substitute region. If a Locale simultaneously carries an **explicit choice for the same property**, the corresponding API may give precedence to that explicit choice.

| Scenario | BCP 47 example | Precedence when supported by API |
| --- | --- | --- |
| `rg` only | `en-US-u-rg-gbzzzz` | GB region defaults instead of US where supported. |
| `cu` + `rg` | `en-US-u-cu-jpy-rg-gbzzzz` | **JPY** is selected explicitly, rather than implicit GBP from GB. |
| `fw` + `rg` | `en-US-u-fw-sun-rg-gbzzzz` | **Sunday** is selected as first day, replacing Monday inferred from GB. |
| `nu` + `rg` | Locale with `nu` and `rg` | Explicit numbering system takes precedence over implicit numbering from region. |
| `ca` + `rg` | Locale with `ca` and `rg` | Explicit calendar type takes precedence over regional default in supporting APIs. |
| `tz` + `rg` | Separate timezone key specified | `rg` is not used to replace an explicitly specified timezone. |

### 11.1. Verifying precedence of `cu`

~~~java
Locale currencyOverride = Locale.forLanguageTag(
        "en-US-u-cu-jpy-rg-gbzzzz"
);

System.out.println(
        java.util.Currency.getInstance(currencyOverride).getCurrencyCode()
); // JPY
~~~

Even though `rg=GB` normally leads to GBP, `cu=JPY` expresses a specific currency choice and therefore takes precedence.

**Do not equate** "the user chose JPY for display" with "an amount was automatically converted from GBP to JPY." `Currency`/`NumberFormat` adjusts the unit/symbol used; converting monetary values requires a separate FX calculation.

### 11.2. Verifying precedence of `fw`

~~~java
Locale weekOverride = Locale.forLanguageTag(
        "en-US-u-fw-sun-rg-gbzzzz"
);

System.out.println(
        java.time.temporal.WeekFields.of(weekOverride)
                .getFirstDayOfWeek()
); // SUNDAY
~~~

`fw=sun` beats the implicit first day from GB. General rule: **never use `rg` to override a specific explicit preference selected by the user**.

## 12. Complete Java 17+ program, compilable and runnable

This example intentionally compares both **regional defaults** and **what stays unchanged**. It does not alter the JVM-wide default `Locale`. Formatting values are tied to the tested JDK's dataset rather than treated as immutable universal laws.

Create file **`RegionOverrideDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class RegionOverrideDemo {
    public static void main(String[] args) {
        Locale base = Locale.forLanguageTag("en-US");
        Locale regional = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
        Locale explicitCurrency =
                Locale.forLanguageTag("en-US-u-cu-jpy-rg-gbzzzz");
        Locale explicitWeek =
                Locale.forLanguageTag("en-US-u-fw-sun-rg-gbzzzz");

        Locale built = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("rg", "gbzzzz")
                .build();

        System.out.println("language=" + regional.getLanguage());
        System.out.println("base country=" + regional.getCountry());
        System.out.println("rg=" + regional.getUnicodeLocaleType("rg"));
        System.out.println("builder equivalent=" + regional.equals(built));
        System.out.println("currency base=" +
                Currency.getInstance(base).getCurrencyCode());
        System.out.println("currency rg=" +
                Currency.getInstance(regional).getCurrencyCode());
        System.out.println("currency cu wins=" +
                Currency.getInstance(explicitCurrency).getCurrencyCode());
        System.out.println("week base=" +
                WeekFields.of(base).getFirstDayOfWeek());
        System.out.println("week rg=" +
                WeekFields.of(regional).getFirstDayOfWeek());
        System.out.println("week fw wins=" +
                WeekFields.of(explicitWeek).getFirstDayOfWeek());
        System.out.println("week rg minimal days=" +
                WeekFields.of(regional).getMinimalDaysInFirstWeek());

        LocalDate date = LocalDate.of(2024, 12, 31);
        DateTimeFormatter shortDate =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT);
        System.out.println(
                "date base=" + shortDate.localizedBy(base).format(date));
        System.out.println(
                "date rg=" + shortDate.localizedBy(regional).format(date));
        NumberFormat currency = NumberFormat.getCurrencyInstance(regional);
        System.out.println("formatter currency=" +
                currency.getCurrency().getCurrencyCode());
        System.out.println("money rg=" +
                currency.format(new BigDecimal("1234.50")));

        Locale french = Locale.forLanguageTag("fr-FR");
        Locale frenchWithUsRules =
                Locale.forLanguageTag("fr-FR-u-rg-uszzzz");
        System.out.println("fr decimal=" +
                DecimalFormatSymbols.getInstance(french).getDecimalSeparator());
        System.out.println("fr rg decimal=" +
                DecimalFormatSymbols.getInstance(frenchWithUsRules)
                        .getDecimalSeparator());
        System.out.println("fr base country=" +
                frenchWithUsRules.getCountry());
    }
}
~~~

Run commands:

~~~bash
javac -encoding UTF-8 RegionOverrideDemo.java
java RegionOverrideDemo
~~~

**Stdout verified on JDK 24 with default locale data/provider:**

~~~text
language=en
base country=US
rg=gbzzzz
builder equivalent=true
currency base=USD
currency rg=GBP
currency cu wins=JPY
week base=SUNDAY
week rg=MONDAY
week fw wins=SUNDAY
week rg minimal days=4
date base=12/31/24
date rg=31/12/2024
formatter currency=GBP
money rg=£1,234.50
fr decimal=,
fr rg decimal=,
fr base country=FR
~~~

### 12.1. Reading each part of stdout

- **`language=en`**: the extension does not change the base language.
- **`base country=US`**: `getCountry()` does not return the override region GB.
- **`rg=gbzzzz`**: `Locale` retains override metadata under Unicode locale keyword `rg`.
- **`builder equivalent=true`**: constructing via language tag or via Builder yields equivalent Locales.
- **`currency base=USD` / `currency rg=GBP`**: the Currency API applies the region default.
- **`currency cu wins=JPY`**: the `cu` key overrides the currency implied by `rg`.
- **`week base=SUNDAY` / `week rg=MONDAY`**: week convention data varies by region.
- **`week fw wins=SUNDAY`**: `fw` overrides the default first day from `rg`.
- **`week rg minimal days=4`**: reflects part of the GB week rules on the tested data.
- **`date base` / `date rg`**: date patterns come from different locale data for the same `LocalDate`.
- **`formatter currency=GBP` / `money rg=£1,234.50`**: formats money per a locale with region override applied.
- **`fr decimal=,` and `fr rg decimal=,`**: region override does not force every decimal separator to a period.
- **`fr base country=FR`**: base region stays unchanged despite `rg=US`.

**Stability scope:** `getCountry()`, `getUnicodeLocaleType("rg")`, and Builder equivalence rely on explicit metadata. Currency/week rules rely on data and Javadoc-supported behavior. **Date patterns, currency text, numeric symbols, grouping, and even regional data can update across CLDR and JDK versions.** This is observed stdout in the tested environment, not a byte-for-byte guarantee for every JDK version.

## 13. Practical application scenarios

### 13.1. User speaks US English but wants UK calendar and display conventions

Requirements:

- UI Language: English (US).
- First day of week: GB rules.
- Default currency display: GBP.
- Country of residence/shipping: **do not infer** from these selections.

You can store the configuration:

~~~text
languageTag = en-US
regionPreference = GB
currencyPreference = not explicitly set
firstDayPreference = not explicitly set
~~~

At the presentation layer, construct:

~~~java
Locale uiLocale = new Locale.Builder()
        .setLanguageTag("en-US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .build();
~~~

Then pass `uiLocale` explicitly to `Currency.getInstance`, `NumberFormat`, `WeekFields`, and `DateTimeFormatter.localizedBy` as needed.

If the user explicitly picks **JPY** and **Sunday**, the configuration can add `cu-jpy` and `fw-sun`; then those explicit choices take precedence in the respective APIs.

### 13.2. Separating display language from address data

A backend API may receive all of:

~~~text
displayLocale = en-US-u-rg-gbzzzz
shippingCountry = VN
paymentCurrency = USD
timeZoneId = Asia/Ho_Chi_Minh
~~~

These fields have **different semantics**:

- `displayLocale`: controls data presentation.
- `shippingCountry`: business country that must come from verified address data.
- `paymentCurrency`: specific currency of the transaction.
- `timeZoneId`: specific time zone used to convert instants.

This structure prevents bugs like "the UI chose GBP so the system switched the payment currency" or "region override is GB so the backend assumes the customer is located in GB."

### 13.3. Do not mutate `Locale.setDefault` per HTTP request

In a server serving multiple users, doing the following easily causes bugs due to shared JVM-wide state:

~~~java
// ANTI-PATTERN in multi-request applications:
Locale.setDefault(userLocale);
var formatter = NumberFormat.getCurrencyInstance();
~~~

`Locale.setDefault` mutates JVM-wide state and can cause concurrent requests to interfere with one another. **Recommended practice:** pass Locale per operation:

~~~java
var formatter = NumberFormat.getCurrencyInstance(userLocale);
~~~

`Locale` is immutable, so it can be shared as a value. However, `NumberFormat` and `java.text` formatters are mutable objects and must not be accessed concurrently without protection. `DateTimeFormatter` in `java.time` is immutable/thread-safe and better suited for new date-time code.

### 13.4. Do not force users to choose a region when unnecessary

If a product does not need regional conventions different from the base locale, use `en-US`, `vi-VN`, or another suitable locale **without adding `rg`**. `rg` is a **customization capability**, not a required field on every Locale.

Adding `rg` unnecessarily complicates configuration and makes it harder for readers to understand why country disagrees with currency and week rules. Use it when there is a clear requirement: "keep base language/locale, use different regional defaults."

## 14. CLDR data, providers, and differences across JDKs

Regional rules are not completely hardcoded inside `java.util.Locale`. The JDK's localization data and associated `LocaleServiceProvider`s supply the resources that formatters consult.

Factors to keep in mind:

1. **JDK/CLDR version**: date/time formats, region names, currency symbols, number grouping, and some conventions can change when data updates.
2. **Locale data present in the runtime image**: custom runtimes packaged with `jlink` may strip unused locale data. Do not assume every image contains the same data scope.
3. **Locale providers**: different providers may use different data sources and extension-support behavior.
4. **Region selection**: the presence of `rg` on a Locale does not prove an obscure region code has valid data across all APIs.
5. **Fallback**: when granular locale data is missing, the JDK/provider may fall back to a parent locale or another region per service rules.

**Testing consequence:** Do not write unit tests requiring exact strings like `"31/12/2024"` or `"£1,234.50"` across all JVMs unless you **pin the JDK, provider, and locale data** or explicitly enforce the application's own pattern.

For problems requiring a stable string contract for inter-system exchange, use `DateTimeFormatter.ISO_LOCAL_DATE` or a protocol-specified format rather than CLDR localization.

### 14.1. Choosing valid and supported regions

BCP 47/Unicode define syntax and valid value sets. However, **just because `Locale.forLanguageTag` accepts a tag** does not mean:

- The region code is an active business country/market.
- The region has complete CLDR data used by the JDK.
- Every Java API honors `rg`.
- A user is authorized to change a region preference arbitrarily in a legally regulated flow.

If input arrives from an HTTP query/header or user profile, validate against an allowlist suited to the product:

~~~java
static Locale withSupportedRegion(
        Locale base, String selectedRegion) {

    String region = java.util.Objects.requireNonNull(selectedRegion)
            .toUpperCase(Locale.ROOT);

    if (!java.util.Set.of("US", "GB", "JP", "VN").contains(region)) {
        throw new IllegalArgumentException("Unsupported preference region");
    }

    return new Locale.Builder()
            .setLocale(base)
            .setUnicodeLocaleKeyword(
                    "rg", region.toLowerCase(Locale.ROOT) + "zzzz")
            .build();
}
~~~

This **illustrates an application allowlist rule**, not the set of regions supported by Java. The method should reside in an appropriate Java class. For another product, the allowed region set should match actual market and business needs.

**Do not rely solely on regex to declare a "valid region"**: regex validates syntax, not whether the region is registered, whether CLDR data is available, or whether the feature is permitted.

## 15. `rg`, `sd`, and base region codes: do not equate them

In Unicode locale identifiers, there are several region-related concepts:

| Component | Meaning | Example |
| --- | --- | --- |
| Base region subtag | Primary region identifier of the Locale | `US` in `en-US`. |
| `rg` | Requests an alternate region for regional defaults in supporting services | `gbzzzz` in `en-US-u-rg-gbzzzz`. |
| `sd` | Unicode subdivision (sub-national division), serving other data scopes | Values such as `usca`. |
| `tz` | Time zone choice via Unicode extension recognized by certain APIs | Separate key, not identical to `rg`. |

Do not automatically turn a subdivision code into `rg` or infer a specific city, province, or state from `rg`. UTS #35 specifies detailed rules for region and subdivision codes; support levels in Java SE vary by API.

For cross-platform Java applications, the clearest and most testable pattern for overriding a **whole region** is the appropriate region code with `zzzz`, such as `gbzzzz` or `uszzzz`.

## 16. Limits regarding measurement units and local rules

Per CLDR/Unicode, a region can influence defaults such as:

- Currency.
- Week rules and first day of the week.
- Date/time display styles and related patterns.
- Measurement systems, paper sizes, or unit hints in localization systems that support them.

However, **never infer that Java SE provides a standard API that automatically converts every measurement unit from `rg` alone**. For instance, a quantity stored as `5 miles` does not convert itself to kilometers simply because a user switches region preferences. Conversion requires a value, source/target units, and explicit conversion logic.

Similarly, a UI using `rg=GB` cannot automatically determine:

- VAT rates.
- Statutory public holidays of that country.
- Discount thresholds or product pricing.
- National ID / document number formats.
- Valid user addresses or phone numbers.
- Business operating schedules.

These domains require **dedicated data sources and models**, not just `Locale`.

## 17. How to test `rg` without writing brittle tests

### 17.1. Testing Locale metadata

~~~java
Locale locale = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

assert "en".equals(locale.getLanguage());
assert "US".equals(locale.getCountry());
assert "gbzzzz".equals(locale.getUnicodeLocaleType("rg"));
~~~

These assertions directly check Locale structure. Enable assertions with `java -ea YourClass` if using `assert` in a Java program.

### 17.2. Testing supported `rg` effects

~~~java
var region = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
var currency = Currency.getInstance(region);
var firstDay = WeekFields.of(region).getFirstDayOfWeek();

System.out.println(currency.getCurrencyCode());
System.out.println(firstDay);
~~~

In the configured/tested JDK 24 environment with default CLDR data, the output is:

~~~text
GBP
MONDAY
~~~

This behavior aligns with the examples and Javadoc. Still, **do not lump all locale-sensitive APIs into one assumption** and do not extrapolate to unsupported regions.

### 17.3. Do not hardcode full formatted patterns in cross-JDK unit tests

If you must test formatted date or currency strings, you can:

- Run integration tests on a **pinned runtime** (JDK, CLDR/provider if controlled by your environment).
- Assert business-level attributes such as currency code, or test format/parse round-trips when supported by the API.
- Avoid using `toString` of locale/formatter objects as an inter-system API contract.
- For protocol-fixed outputs, use ISO formats or explicit patterns instead of default localization.

A test running on JDK 17 does not necessarily produce the **exact same display string** as JDK 24, even though both apply `rg` properly against their own data.

## 18. Common mistakes

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "`rg` makes `Locale.getCountry()` return the override country." | Base country is a separate field. | Read the region override with `getUnicodeLocaleType("rg")`. |
| "`rg=GB` proves the user is located in GB." | It is a presentation preference. | Use verified location/address information separately. |
| "`en-US-u-rg-gbzzzz` is identical to `en-GB`." | Base locale remains `en-US`; fallback/text can differ. | Distinguish base language/region from region defaults. |
| "Every Java API understands `rg`." | Only locale-sensitive APIs supporting the extension apply it. | Check each API's Javadoc. |
| "With `rg`, `DecimalFormatSymbols` always switches every separator." | Many symbols still depend on language/locale data. | Do not treat `rg` as replacing the entire Locale. |
| "To get GBP, you must switch the base country to GB." | `rg` can select region defaults while keeping US as base country. | Construct `en-US-u-rg-gbzzzz`. |
| "If `rg` is present, `cu` has no effect." | Explicit `cu` takes precedence over implicit currency. | Use `cu` when the user explicitly selects a currency. |
| "`fw` is overridden by `rg`." | Explicit `fw` takes precedence for first day. | Keep `fw` if the user has a dedicated preference. |
| "`rg` automatically changes the time zone." | Region is not a specific `ZoneId`. | Separate `ZoneId`/`tz` per API and business policy. |
| "`Locale.forLanguageTag` validates business correctness of region codes." | Parsing tags does not verify policy or full data support. | Validate syntax, allowlist, and locale data. |
| "Calling `Locale.setDefault` per request is convenient." | Global JVM state affects other requests. | Pass Locale explicitly to formatters. |
| "CLDR number/currency formats work as fixed serialization." | Patterns/symbols change across JDKs/providers. | Use interchange formats with an explicit contract. |
| "Setting `rg` converts exchange rates, units, or taxes." | `rg` is only a regional preference lookup. | Implement dedicated calculations/conversions and rules. |
| "Shared `NumberFormat` needs no synchronization because Locale is immutable." | `java.text` formatters are mutable. | Create per-operation formatters or manage thread safety. |
| "GB locale date-time = current London time." | Locale and time zone are distinct. | Use `ZoneId.of("Europe/London")` when that is the real requirement. |
| "All modern JDKs print identical date patterns." | CLDR/providers update over time. | Test in the target environment rather than locking implicit patterns. |

## 19. Practice exercises with answers

**Question 1.** Given:

~~~java
Locale x = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
~~~

What does `x.getCountry()` return? What does `x.getUnicodeLocaleType("rg")` return?

**Answer:** `getCountry()` returns `"US"`; `getUnicodeLocaleType("rg")` returns `"gbzzzz"`. They are two distinct properties.

**Question 2.** Which currency does `Currency.getInstance(x)` select using the example's region defaults?

**Answer:** **GBP** (British pound), because `rg` requests GB regional defaults. This does not mean amounts in the database were converted from USD to GBP.

**Question 3.** If you replace `x` with `Locale.forLanguageTag("en-GB")`, is it completely equivalent?

**Answer:** No. `en-GB` has **base** region GB; `en-US-u-rg-gbzzzz` remains `en-US` with certain region defaults drawn from GB. Some locale-sensitive outputs may match, but the two Locales must not be considered identical values.

**Question 4.** Predict:

~~~java
Locale x = Locale.forLanguageTag("en-US-u-cu-jpy-rg-gbzzzz");
String code = Currency.getInstance(x).getCurrencyCode();
~~~

**Answer:** `"JPY"`. `cu=jpy` is an explicit currency specification, taking precedence over the GBP default from `rg=GB`.

**Question 5.** Predict the first day of the week:

~~~java
Locale x = Locale.forLanguageTag("en-US-u-fw-sun-rg-gbzzzz");
var day = WeekFields.of(x).getFirstDayOfWeek();
~~~

**Answer:** `SUNDAY` because `fw=sun` is explicit. `rg=GB` can still influence other region defaults.

**Question 6.** Why does `fr-FR-u-rg-uszzzz` still produce a decimal comma `,` on JDK 24 in the example?

**Answer:** `rg` does not replace all locale data with `en-US`. Some conventions still depend on French and provider fallback. This does not invalidate region overrides.

**Question 7.** If you need to display `LocalDate.of(2024,12,31)` using GB region defaults while keeping `en-US`, what can you do?

**Answer:** Create `Locale.forLanguageTag("en-US-u-rg-gbzzzz")` and use `DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT).localizedBy(locale)`. On the verified JDK 24 environment, the output is `31/12/2024`; the exact pattern depends on JDK locale data.

**Question 8.** Is `rg=GB` sufficient to determine the user's current time zone?

**Answer:** No. Time zone is a separate attribute; you need a valid `ZoneId` or a timezone-determination policy. Never treat a region override as geographic coordinates or location permission.

**Question 9.** Should you call `Locale.setDefault(userLocale)` in every HTTP request to apply `rg`?

**Answer:** No. The default Locale is JVM-wide shared state, which easily causes cross-request interference. Pass Locale explicitly into formatting APIs.

**Question 10.** If a payment specifies `paymentCurrency="USD"` while the UI preference is `rg=GB`, does the transaction automatically convert to GBP?

**Answer:** No. Transaction currency and exchange rates are domain data; `rg` only selects defaults/formatting in supporting APIs. Keep transaction codes and calculations separate.

**Question 11.** A user sends region preference `"ZZ"`. Does `new Locale.Builder().setUnicodeLocaleKeyword("rg","zzzzzz")` prove it is a valid region?

**Answer:** No. The parser/Builder mainly handles BCP 47 syntax, without proving the value has valid CLDR data or is supported by the business. Validate the region code set and application acceptance rules.

**Question 12.** Why can tests asserting exact date strings `"12/31/24"` or `"31/12/2024"` across all JDKs be fragile?

**Answer:** Formatting patterns depend on JDK/CLDR/providers and can change while the API still works properly. Unit/integration tests should verify contracts and pin the runtime if asserting full strings.

## 20. Checklist for using `rg` in applications

- [ ] I understand **`rg` is a region override**, a Unicode locale extension supported in Java 10+.
- [ ] I construct proper tags like `en-US-u-rg-gbzzzz` or use `Locale.Builder`.
- [ ] I distinguish **`getCountry()`** from **`getUnicodeLocaleType("rg")`**.
- [ ] I do not use `rg` as proof of residency, citizenship, tax jurisdiction, shipping, or address.
- [ ] I know which APIs actually support `rg` and have checked their Javadocs.
- [ ] I let **`cu`, `fw`, `nu`, `ca`** take precedence when supported by the API and explicitly chosen by the user.
- [ ] I do not use `rg` to infer a time zone; `ZoneId` is managed separately.
- [ ] I do not assume `rg` replaces all language, separators, or data patterns.
- [ ] I use `WeekFields` for week conventions and `java.time` for new date/time code.
- [ ] I use `DateTimeFormatter.localizedBy` when applying localized settings from extensions.
- [ ] I do not mutate `Locale.setDefault` per request.
- [ ] I manage `NumberFormat` thread safety rather than assuming it from `Locale`'s immutability.
- [ ] I use the transaction's real currency code rather than taking a locale default for monetary math.
- [ ] I validate incoming region preferences and check available locale data in the runtime.
- [ ] I know formatting output depends on CLDR/provider/JDK and do not hardcode display strings as interchange contracts.
- [ ] I test at least base locale, region override, and explicit overrides like `cu`/`fw`.

## 21. Official references (still applicable)

1. [Oracle — Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): starting in Java 10, added support for `cu`, `fw`, **`rg`**, and `tz` in relevant services.
2. [OpenJDK — JEP 314: Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): goals for supporting Unicode locale extensions per CLDR.
3. [Java SE 25 — `Locale`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): BCP 47, `forLanguageTag`, Unicode locale key/type, language/region structure, and `Locale.Builder`.
4. [Java SE 25 — `Currency.getInstance(Locale)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html#getInstance(java.util.Locale)): support for `rg` and `cu`, currency-type precedence.
5. [Java SE 25 — `NumberFormat`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): currency formatting, relevant Unicode extensions, and locale sensitivity.
6. [Java SE 25 — `DecimalFormatSymbols`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormatSymbols.html): numeric symbols, region overrides, and locale data.
7. [Java SE 25 — `WeekFields.of(Locale)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html#of(java.util.Locale)): `rg` and `fw` behavior for weeks.
8. [Java SE 25 — `DateTimeFormatter.localizedBy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html#localizedBy(java.util.Locale)): localized values from `ca`, `nu`, `rg`, `tz`; method added in Java 10.
9. [Java SE 25 — `DecimalStyle.of(Locale)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DecimalStyle.html#of(java.util.Locale)): numbering system and region override per supported data.
10. [Unicode UTS #35 — Region Override](https://unicode.org/reports/tr35/): definition of `rg` and the `zzzz` suffix in Unicode locale identifiers; scope of regional defaults.
11. [Unicode UTS #35 — Territory-Based Preferences](https://unicode.org/reports/tr35/tr35-info.html): territory influence on currency, week rules, calendars, hour cycles, and other regional choices.
12. [Oracle — Supported Locales in JDK 26](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): list of Unicode extensions still supported by the JDK and dependency on CLDR data.

**Summary:** `rg` allows a Locale to retain its **base language and region** while requesting **certain defaults from another region** in supporting APIs. In Java 10+, `en-US-u-rg-gbzzzz` still has `getCountry() == "US"`, yet can use **GBP** and GB week rules; explicit selections like `cu` and `fw` take precedence within their respective scopes. **Never** turn a region override into physical location data, time zone, transaction currency, or a rule that replaces all locale data.
