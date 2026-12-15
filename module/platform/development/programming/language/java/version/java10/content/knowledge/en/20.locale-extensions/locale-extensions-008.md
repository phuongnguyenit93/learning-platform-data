# Distinguishing a Key Stored in `Locale` from the API That Actually Consumes It

*Parent topic: Locale Extensions, Java 10. This lesson explains the difference between storing a Unicode locale extension key in `java.util.Locale` and a consumer API actually using that key to alter localization behavior. Examples run on Java 17 or later; only knowledge still applicable in modern Java is used.*

## 1. Core Idea: Having a Key in `Locale` Does Not Mean Having Behavior

A BCP 47 language tag can carry a `-u-` Unicode extension:

```text
en-US-u-ca-japanese-nu-thai
```

It describes a Locale with English language, United States region, and additional preferences:

- `ca=japanese`: Japanese calendar system.
- `nu=thai`: Thai numbering system.

`Locale` stores and reads them back:

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-ca-japanese-nu-thai");

System.out.println(locale.getUnicodeLocaleType("ca")); // japanese
System.out.println(locale.getUnicodeLocaleType("nu")); // thai
```

However, **you cannot deduce that every method accepting `Locale` will automatically use both keys**. `Locale` stores language, region, and localization preferences; behavior is the responsibility of each **consumer API**, such as `Currency`, `WeekFields`, `Chronology`, `NumberFormat`, or `DateTimeFormatter`.

For example:

- `Locale.getUnicodeLocaleType("ca")` simply returns `"japanese"`.
- `Chronology.ofLocale(locale)` can select the Japanese chronology based on `ca`.
- `DateTimeFormatter.withLocale(locale)` stores the Locale for localization lookup without automatically applying all extensions to chronology, zone, and decimal style.
- `DateTimeFormatter.localizedBy(locale)` (Java 10+) is designed to apply extension settings such as `ca`, `nu`, `rg`, and `tz` to the formatter.
- `Currency.getInstance(locale)` is contracted to consider `cu` and `rg`.
- `WeekFields.of(locale)` is contracted to consider `fw` and `rg`.

**Learning principle:** always separate the question **"What is `Locale` storing?"** from the question **"What does the API I call actually use?"**

## 2. Learning Objectives

After this lesson, you will be able to:

1. Read Unicode BCP 47 `-u-` structure.
2. Use `Locale.forLanguageTag`, `Locale.Builder.setUnicodeLocaleKeyword`, `getUnicodeLocaleKeys`, and `getUnicodeLocaleType`.
3. Distinguish Unicode keys like `ca`/`nu` from singleton extension keys `u`/`x`.
4. Understand why a syntactically valid key/type is not guaranteed to be supported by a runtime or formatter.
5. Know the primary consumers of `ca`, `nu`, `cu`, `fw`, `rg`, and `tz`.
6. Compare `DateTimeFormatter.withLocale` and `localizedBy` through code and stdout.
7. Distinguish an empty type value `""` from an absent key (which returns `null`).
8. Avoid mistakes when working with keys `co`, `hc`, `kn`, and `zz`.
9. Design two-layer tests and handle fallbacks, providers, and locale data properly.

## 3. Two Key Levels in BCP 47

```text
en-US-u-ca-japanese-nu-thai
|  |  | |  |       |  |
|  |  | |  |       |  +-- type of nu
|  |  | |  |       +----- Unicode key nu
|  |  | |  +------------- type of ca
|  |  | +---------------- Unicode key ca
|  |  +------------------ extension singleton u
|  +--------------------- region US
+------------------------ language en
```

At the outer level, `Locale.getExtensionKeys()` returns single-character extension singletons, such as `u` (Unicode locale extension) and `x` (private use). Inside the `u` extension, `Locale.getUnicodeLocaleKeys()` returns keywords like `ca` and `nu`.

| API | Result |
| --- | --- |
| `getLanguage()` | Language code of the Locale |
| `getCountry()` | Base region/country of the Locale |
| `getExtension(Locale.UNICODE_LOCALE_EXTENSION)` | Contents string of the `u` extension |
| `getUnicodeLocaleKeys()` | Set of two-character Unicode keys, e.g., `ca`, `nu` |
| `getUnicodeLocaleType("ca")` | Type of `ca`, or `null` if absent |
| `getExtensionKeys()` | Set of singleton extensions such as `u` and `x` |
| `getExtension(Locale.PRIVATE_USE_EXTENSION)` | Contents of the `x` private-use extension |
| `toLanguageTag()` | BCP 47 representation of the Locale |

**Do not call `getUnicodeLocaleType("u")` to query the `u` section.** A Unicode key must be exactly two alphanumeric characters; `u` is an extension singleton at a different level.

### 3.1. A Key with an Empty Type Differs from a Missing Key

```java
var l = java.util.Locale.forLanguageTag("en-US-u-kn");

System.out.println(l.getUnicodeLocaleType("kn").isEmpty()); // true
System.out.println(l.getUnicodeLocaleType("cu") == null);    // true
```

`kn` is present with an empty type `""`. `cu` is not declared, so `getUnicodeLocaleType("cu")` returns `null`. Passing a malformed key name such as `"z"` throws `IllegalArgumentException`; passing `null` throws `NullPointerException`.

## 4. Runnable Example: `Locale` Stores Even Keys Without Guaranteed Consumers

Create **`LocaleStorageDemo.java`**:

```java
import java.util.Locale;
import java.util.TreeSet;

public class LocaleStorageDemo {
    public static void main(String[] args) {
        var locale = Locale.forLanguageTag(
                "en-US-u-ca-japanese-nu-thai-zz-abc");

        System.out.println("tag=" + locale.toLanguageTag());
        System.out.println("country=" + locale.getCountry());
        System.out.println("unicode=" + locale.getExtension(
                Locale.UNICODE_LOCALE_EXTENSION));
        System.out.println("keys="
                + new TreeSet<>(locale.getUnicodeLocaleKeys()));
        System.out.println("ca=" + locale.getUnicodeLocaleType("ca"));
        System.out.println("nu=" + locale.getUnicodeLocaleType("nu"));
        System.out.println("zz=" + locale.getUnicodeLocaleType("zz"));
        System.out.println("missing="
                + (locale.getUnicodeLocaleType("cu") == null));

        var flag = Locale.forLanguageTag("en-US-u-kn");
        System.out.println("flagEmpty="
                + flag.getUnicodeLocaleType("kn").isEmpty());
    }
}
```

Run:

```bash
javac --release 17 LocaleStorageDemo.java
java LocaleStorageDemo
```

Stdout:

```text
tag=en-US-u-ca-japanese-nu-thai-zz-abc
country=US
unicode=ca-japanese-nu-thai-zz-abc
keys=[ca, nu, zz]
ca=japanese
nu=thai
zz=abc
missing=true
flagEmpty=true
```

`Locale` stored `zz=abc`, even though the code knows of no Java consumer that attaches any specific meaning to it. `zz` is two letters and `abc` matches type syntax, yet **there is no rule that every syntactically valid key/type pair alters API behavior**.

`TreeSet` is used only to print keys in deterministic order; do not rely on the iteration order of the set returned by `getUnicodeLocaleKeys()`. `getCountry()` stays `US`: extensions do not overwrite the base country field.

**What is proven here is only "stored and read back,"** not "formatted/processed by a consumer."

## 5. Connection to Java 10: JEP 314

`Locale` has understood BCP 47 / Unicode locale extension syntax since Java 7. Java 10 is notable because **JEP 314: Additional Unicode Language-Tag Extensions** brought additional keys into **Java services that actually consume them**:

- `cu` — currency type.
- `fw` — first day of week.
- `rg` — region override.
- `tz` — time zone.

`ca` (calendar) and `nu` (numbering system) were already supported in relevant APIs before Java 10. Additionally, Java 10 introduced `DateTimeFormatter.localizedBy(Locale)` to apply localization settings including calendar, numbering, region, and time zone per its contract.

The most important takeaway **is not the release date of `-u-` syntax**, but distinguishing *storing a tag* from *consuming an extension*.

### 5.1. Representative Keys and Consumers Table

| Unicode Key | Meaning | Consumer with Related Contract | Do Not Infer |
| --- | --- | --- | --- |
| `ca` | Calendar type | `Chronology.ofLocale`, `DateFormat`, `DateTimeFormatter.localizedBy` | Every `withLocale` changes chronology |
| `nu` | Numbering system | `NumberFormat`, `DecimalStyle.of`, `DateTimeFormatter.localizedBy` | `Integer.toString` changes digits |
| `cu` | Currency type | `Currency.getInstance(Locale)` | All currency APIs convert transaction amounts |
| `fw` | First day of week | `WeekFields.of(Locale)`, related `Calendar` | `LocalDate` dates change |
| `rg` | Region override | Certain `Currency`, `NumberFormat`, `WeekFields`, and formatter APIs | `locale.getCountry()` changes |
| `tz` | Time zone | `DateTimeFormatter.localizedBy`, certain `DateFormat` factories | `ZoneId.systemDefault()` changes |
| `co` | Collation type | Depends on `Collator`/provider and supported types | Every `Collator` supports every `co` |
| `hc` | Hour cycle | Can be represented in Locale | Every time pattern automatically uses `hc` |
| `kn` | Numeric collation | Flag can be stored | `String.compareTo` sorts numerically |
| `zz` | Syntactically valid example key | `Locale` stores/reads it back | Java must have a consumer for this key |

**Limitation:** the `Locale` Javadoc explicitly notes that locale-sensitive services in a Java runtime might not support every Unicode LDML key/type. Each method's own contract determines what actually happens.

## 6. `cu`: Value Lives in Locale; `Currency` Consumes It

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-cu-eur");

System.out.println(locale.getCountry()); // US
System.out.println(locale.getUnicodeLocaleType("cu")); // eur
System.out.println(
        java.util.Currency.getInstance(locale).getCurrencyCode());
// EUR
```

The `getUnicodeLocaleType` call only **reads configuration**. `Currency.getInstance(Locale)` **applies** `cu` and returns the EUR Currency object. `getCountry()` remains US: the extension does not convert the base Locale into a European locale.

If both `cu` and `rg` are present, the `Currency.getInstance` Javadoc specifies that an explicit `cu` takes precedence over the currency inferred from `rg`. However, that is **a rule of `Currency`**, not a universal precedence law applicable across every API.

Applications computing money must store amounts, ISO currency codes, and conversion rules per business logic; a `Locale` with `cu=eur` does not convert transaction data from USD to EUR. Presenting currency and calculating values are two separate problems.

## 7. `fw`: Week-Calculating APIs Apply First Day of Week

```java
var mondayLocale = java.util.Locale.forLanguageTag(
        "en-US-u-fw-mon");

System.out.println(
        java.time.temporal.WeekFields.of(mondayLocale)
                .getFirstDayOfWeek());
// MONDAY
```

`WeekFields.of(Locale)` is documented to honor `fw` and `rg`. If both are present, explicit `fw` takes precedence over the first-day-of-week rule inferred from region. `java.util.Calendar` also has APIs applying first day of week from Locale.

This does not change the meaning of `LocalDate.getDayOfWeek()`: a Monday is still `DayOfWeek.MONDAY`. `fw` alters **week-calculation conventions** in supporting consumers, not actual dates or enums.

## 8. `rg`: Region Override Does Not Alter the Base Country Field

```java
var region = java.util.Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

System.out.println(region.getCountry()); // US
System.out.println(region.getUnicodeLocaleType("rg")); // gbzzzz
System.out.println(
        java.util.Currency.getInstance(region).getCurrencyCode());
// GBP
```

`getCountry()` stays US because that is the Locale's base region. Yet the Currency consumer understands `rg=gbzzzz` and resolves GBP from the overridden region.

Several other services can consult `rg` when selecting localization data, so you should not write code assuming `getCountry()` changes or manually slice the tag string to turn `US` into `GB`. **Base region** and **region override** are two distinct pieces of information.

```java
var combined = java.util.Locale.forLanguageTag(
        "en-US-u-fw-mon-rg-gbzzzz");

System.out.println(
        java.time.temporal.WeekFields.of(combined)
                .getFirstDayOfWeek());
// MONDAY
```

When computing first day of week, `WeekFields` consumes the explicit `fw=mon` instead of falling back to the region override default.

## 9. `tz`: Storing a Time-Zone Code Does Not Change JVM Defaults

```java
var zoneLocale = java.util.Locale.forLanguageTag(
        "en-US-u-tz-usnyc");

System.out.println(zoneLocale.getUnicodeLocaleType("tz"));
// usnyc
```

The call above only returns the Unicode time-zone type. It does not call `TimeZone.setDefault` or alter `ZoneId.systemDefault()`. The consumer `DateTimeFormatter.localizedBy(zoneLocale)` is one place where the JDK can apply `tz` to set an override zone. In the tested example, `tz-usnyc` maps to `America/New_York`.

When a system requires a mandatory business time zone (such as settlement instants, job schedules, or audit logs), retain a separate `ZoneId` or zone policy rather than expecting every API to read a Locale and infer the exact zone.

## 10. `ca` and `nu`: Calendar and Digits

### 10.1. Calendar Type `ca`

```java
var japanese = java.util.Locale.forLanguageTag(
        "ja-JP-u-ca-japanese");

System.out.println(japanese.getUnicodeLocaleType("ca"));
// japanese

System.out.println(
        java.time.chrono.Chronology.ofLocale(japanese).getId());
// Japanese
```

The first line reads metadata; the second invokes the `Chronology` consumer to select the Japanese calendar. Not every `LocalDate` in the application turns into a `JapaneseDate` just because you created a Locale.

### 10.2. Numbering System `nu`

```java
var thai = java.util.Locale.forLanguageTag(
        "th-TH-u-nu-thai");

System.out.println(thai.getUnicodeLocaleType("nu"));
// thai

var number = java.text.NumberFormat.getIntegerInstance(thai);
var formatted = number.format(123);
```

`NumberFormat` is documented to consider `nu`/`rg`. `DecimalStyle.of(thai)` can also select appropriate digits, and `DateTimeFormatter.localizedBy(thai)` can apply that numbering system.

However, `Integer.toString(123)` or `System.out.println(123)` accepts no Locale parameter, so it does not convert `123` to Thai digits. **Numeric data and formatting presentation are two separate layers**.

When testing numbering, inspect `DecimalStyle.getZeroDigit()` or actual formatter output, not just `getUnicodeLocaleType("nu")`. The runtime's CLDR/locale-provider data can also affect formatting details.

## 11. `withLocale` vs. `localizedBy`: Same Locale, Different Effect

This is the most important example for this lesson's core question.

**`DateTimeFormatter.withLocale(locale)`:** returns a new formatter using the Locale for elements like month names or localized patterns, without automatically converting all keys into override chronology, zone, and decimal style.

**`DateTimeFormatter.localizedBy(locale)`:** added in Java 10, returns a new formatter with appropriate localized settings, capable of applying `ca`, `nu`, `rg`, and `tz` to the formatter's specialized properties.

### 11.1. Complete Program: `LocaleConsumersDemo.java`

```java
import java.time.chrono.Chronology;
import java.time.format.DateTimeFormatter;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class LocaleConsumersDemo {
    public static void main(String[] args) {
        var currencyLocale =
                Locale.forLanguageTag("en-US-u-cu-eur");
        var weekLocale =
                Locale.forLanguageTag("en-US-u-fw-mon");
        var japanese =
                Locale.forLanguageTag("ja-JP-u-ca-japanese");

        System.out.println("currency="
                + Currency.getInstance(currencyLocale).getCurrencyCode());
        System.out.println("firstDay="
                + WeekFields.of(weekLocale).getFirstDayOfWeek());
        System.out.println("chronology="
                + Chronology.ofLocale(japanese).getId());

        var formatter = DateTimeFormatter.ofPattern("G y-MM-dd");
        var with = formatter.withLocale(japanese);
        var localized = formatter.localizedBy(japanese);

        System.out.println("withLocaleChronology="
                + with.getChronology());
        System.out.println("localizedByChronology="
                + localized.getChronology().getId());
    }
}
```

Run:

```bash
javac --release 17 LocaleConsumersDemo.java
java LocaleConsumersDemo
```

Stdout:

```text
currency=EUR
firstDay=MONDAY
chronology=Japanese
withLocaleChronology=null
localizedByChronology=Japanese
```

`DateTimeFormatter.ofPattern("G y-MM-dd")` initially has no override chronology. `withLocale(japanese)` retains the Locale without setting a chronology, so its getter is `null`. `localizedBy(japanese)` consumes `ca=japanese` and sets the `Japanese` chronology.

**Do not conclude from `formatter.getLocale()` that every key has taken effect.** To verify that a calendar was applied, query `formatter.getChronology()`; to verify zone, query `getZone()`; for numbering systems, query `getDecimalStyle()`.

### 11.2. Order of Override Method Calls Matters

```java
// Illustrative snippet inside a method:
var japanese = java.util.Locale.forLanguageTag(
        "ja-JP-u-ca-japanese");

var formatter = java.time.format.DateTimeFormatter
        .ofPattern("G y")
        .localizedBy(japanese)
        .withChronology(
                java.time.chrono.IsoChronology.INSTANCE);
```

Here `withChronology` is called afterward and sets the ISO chronology. If the order is reversed, `localizedBy` can apply the Locale's calendar. Therefore, never chain `withLocale`, `localizedBy`, `withZone`, or `withChronology` arbitrarily expecting the semantics to stay the same.

## 12. Complete Program: Region, Zone, and Digits

Create **`RegionAndZoneDemo.java`**:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class RegionAndZoneDemo {
    public static void main(String[] args) {
        var region = Locale.forLanguageTag(
                "en-US-u-rg-gbzzzz");
        var combined = Locale.forLanguageTag(
                "en-US-u-fw-mon-rg-gbzzzz");
        var zone = Locale.forLanguageTag(
                "en-US-u-tz-usnyc");

        System.out.println("baseCountry=" + region.getCountry());
        System.out.println("regionKey="
                + region.getUnicodeLocaleType("rg"));
        System.out.println("regionalCurrency="
                + Currency.getInstance(region).getCurrencyCode());
        System.out.println("firstDayOverride="
                + WeekFields.of(combined).getFirstDayOfWeek());

        var formatter = DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .localizedBy(zone);
        System.out.println("zoneFromExtension=" + formatter.getZone());

        var thai = Locale.forLanguageTag("th-TH-u-nu-thai");
        System.out.println("zeroDigit="
                + (DecimalStyle.of(thai).getZeroDigit()
                   == '\u0E50'));
        System.out.println("localizedZeroDigit="
                + (DateTimeFormatter.ofPattern("yyyy")
                        .localizedBy(thai)
                        .getDecimalStyle().getZeroDigit()
                   == '\u0E50'));
    }
}
```

Run:

```bash
javac --release 17 RegionAndZoneDemo.java
java RegionAndZoneDemo
```

Stdout on a JDK with matching locale data (verified):

```text
baseCountry=US
regionKey=gbzzzz
regionalCurrency=GBP
firstDayOverride=MONDAY
zoneFromExtension=America/New_York
zeroDigit=true
localizedZeroDigit=true
```

The getter results show the consumers actually applying the extensions: `Currency` selects GBP even though the Locale country stays US, `WeekFields` inspects `fw`, `DateTimeFormatter` inspects `tz`, and `DecimalStyle` inspects `nu`. Still, JDK locale/time-zone data or `jlink` runtime images may differ; when accuracy matters in production, test on the actual deployment environment.

## 13. `Locale.Builder` Accepting a Syntactically Valid Key Does Not Guarantee Consumption

```java
var locale = new java.util.Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("zz", "abc")
        .build();
```

`Locale.Builder.setUnicodeLocaleKeyword` validates key/type syntax, lowercases them, and stores them. It **does not** verify that every Java service provides behavior for `zz` or `abc`. When `type == null`, Builder removes the keyword; when type is `""`, it represents a present key with an empty type.

If the key is syntactically malformed, e.g., single-character `"z"`, Builder throws `IllformedLocaleException`. This is a **syntax** error, distinct from a syntactically valid key/type that is simply unsupported by a given API.

### 13.1. Complete Program: `BuilderStorageDemo.java`

```java
import java.util.Currency;
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.TreeSet;

public class BuilderStorageDemo {
    public static void main(String[] args) {
        var config = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("zz", "abc")
                .build();

        System.out.println("stored="
                + config.getUnicodeLocaleType("zz"));
        System.out.println("unchangedCurrency="
                + Currency.getInstance(config).getCurrencyCode());

        var langTag = Locale.forLanguageTag(
                "en-US-u-ca-japanese-x-demo");

        System.out.println("extensionKeys="
                + new TreeSet<>(langTag.getExtensionKeys()));
        System.out.println("privateUse="
                + langTag.getExtension(Locale.PRIVATE_USE_EXTENSION));

        try {
            new Locale.Builder()
                    .setUnicodeLocaleKeyword("z", "abc");
        } catch (IllformedLocaleException ex) {
            System.out.println("invalidKey="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 BuilderStorageDemo.java
java BuilderStorageDemo
```

Stdout:

```text
stored=abc
unchangedCurrency=USD
extensionKeys=[u, x]
privateUse=demo
invalidKey=IllformedLocaleException
```

`stored=abc` proves the metadata was stored properly. `unchangedCurrency=USD` shows that in this scenario the Currency consumer did not change behavior just because `zz` was present. `getExtensionKeys()` holds `u`/`x` at the outer level; `ca` is a Unicode key inside `u`. `privateUse=demo` likewise implies no formatting key was applied.

### 13.2. Validating Externally Received Language Tags

`Locale.forLanguageTag(String)` applies lenient rules on ill-formed tags and may drop invalid parts. If you need to fail immediately on syntactically invalid configuration, consider:

```java
// Illustrative snippet inside a method where inputTag is declared:
var strict = new java.util.Locale.Builder()
        .setLanguageTag(inputTag)
        .build();
```

Builder can throw `IllformedLocaleException`. Even when strict validation succeeds, you **still do not know** whether consumers actually implement the keys/types in that tag.

## 14. Other Keys: Do Not Over-Infer from Unicode LDML

Unicode LDML defines many more keys, such as:

- `co`: collation type.
- `kn`: numeric collation.
- `kf`: upper/lowercase precedence in collation.
- `hc`: hour cycle preference.
- `ms`: measurement system.
- `cf`: currency formatting style.

Locale can represent many syntactically valid keys/types; however, that does not cause:

- `String.compareTo` to honor `co` or `kn`.
- Every `Collator` on every JDK/provider to support every `co` type.
- `DateTimeFormatter.ofPattern("HH:mm")` to switch to 12-hour format merely from `hc=h12`.
- Every third-party library accepting `Locale` to apply all keys identically.

If your product needs specific collation rules, check the documentation for `Collator` and the locale provider (or a library with an explicit contract), then test sorting on real strings. Never turn metadata storage into an unverified promise about sort order.

## 15. Locale/Provider Data and Portability

Formatting behavior also depends on:

- JDK version and CLDR data.
- Locale data provider / Service Provider Interface.
- Stripped-down runtime images, e.g., via `jlink`.
- Whether a specific type value is supported.
- Formatter overrides such as `withZone`, `withChronology`, `withDecimalStyle`.
- Call ordering between `localizedBy` and `withXxx` methods.

Thus, even when Javadoc states that a consumer understands a key, it does not guarantee every JDK/runtime bundles data for every locale/type a user might specify. Test against the **deployment runtime**, and keep a clear fallback when metadata or formatting requests are unsupported.

Mutating the JVM-wide default Locale just for one user's display is not recommended:

```java
var userPreference = java.util.Locale.forLanguageTag(
        "en-US-u-nu-thai");
```

Creating `userPreference` **does not alter** `Locale.getDefault()`. To apply this preference, pass it to the appropriate consumer. Changing the process-wide default can affect other features/threads.

## 16. Two-Layer Testing: Metadata and Consumer

**Layer A — Was metadata preserved?**

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-cu-eur");

if (!"eur".equals(locale.getUnicodeLocaleType("cu"))) {
    throw new AssertionError("Locale did not keep cu");
}
```

**Layer B — Did the consumer execute it?**

```java
var currency = java.util.Currency.getInstance(locale);

if (!"EUR".equals(currency.getCurrencyCode())) {
    throw new AssertionError("Currency did not apply cu");
}
```

These two snippets are illustrative inside a method, not standalone files. Passing Layer A alone can still leave the UI formatting wrongly; Layer B proves the specific method actually applied the value. Beyond Currency, you can check:

- `WeekFields.of(locale).getFirstDayOfWeek()`.
- `Chronology.ofLocale(locale).getId()`.
- `DateTimeFormatter.getChronology()`, `getZone()`, `getDecimalStyle()` after `localizedBy`.
- Formatted values from `NumberFormat` across a test suite matching available locale data.

When you do not need to test exact currency symbols or month names, avoid hardcoding assertions on CLDR-dependent output strings. Property getters are usually easier to maintain. If exact output strings are part of a product contract, adopt a versioned snapshot testing policy.

## 17. Common Misunderstandings

| Misunderstanding | Correct Understanding |
| --- | --- |
| “`Locale` stores `ca`, so every formatter uses that calendar.” | Metadata does not force consumers to apply it; `withLocale` differs from `localizedBy` |
| “Java 10 first introduced `-u-` syntax.” | Syntax existed earlier; Java 10 expanded consumer APIs |
| “If Builder accepts a key, the JDK has a handler for it.” | Builder verifies well-formedness, not semantics |
| “`getUnicodeLocaleKeys()` has a fixed order.” | Do not rely on `Set` order; use `TreeSet` for printing |
| “`getExtensionKeys()` returns `ca`, `nu`.” | It returns singletons like `u`/`x` |
| “A key with an empty type is absent.” | Type `""` differs from `null` |
| “`rg` changes `Locale.getCountry()` automatically.” | Base country stays unchanged; consumers inspect region override |
| “`cu` turns a USD amount into EUR.” | Localization does not perform business FX conversion |
| “`fw` changes the date of a `LocalDate`.” | `WeekFields`/`Calendar` use first-day-of-week rules |
| “`tz` changes the JVM's default time zone.” | No; consumers or explicit `ZoneId` config handle it |
| “`nu` makes `Integer.toString` print Thai digits.” | No; use a supporting formatter |
| “`withLocale` is identical to `localizedBy`.” | `localizedBy` additionally applies chronology/decimal/zone from extensions |
| “All `co`/`hc` types are supported on every JDK.” | No; consult consumer and provider documentation |
| “A successfully parsed tag guarantees correct formatting.” | Parsing, storage, consumption, and rendering are separate steps |
| “A format snapshot passing on JDK A guarantees JDK B matches identically.” | Locale data can vary by version/provider |

## 18. Exercises with Answers

### Exercise 1 — Currency

```java
var l = java.util.Locale.forLanguageTag("en-US-u-cu-eur");
System.out.println(l.getUnicodeLocaleType("cu"));
System.out.println(
        java.util.Currency.getInstance(l).getCurrencyCode());
```

**Answer:** `eur`, then `EUR`. The first line is metadata; the second is the consumer.

### Exercise 2 — Unknown Key

```java
var l = java.util.Locale.forLanguageTag("en-US-u-zz-abc");
System.out.println(l.getUnicodeLocaleType("zz"));
```

**Answer:** `abc`, though this does not prove any formatter will understand `zz`.

### Exercise 3 — Region Override

```java
var l = java.util.Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");
```

**Answer:** `l.getCountry()` remains `US`; `Currency.getInstance(l)` can use `rg` to return GBP as in the example. Do not mutate the country field yourself.

### Exercise 4 — `withLocale` or `localizedBy`?

```java
var l = java.util.Locale.forLanguageTag(
        "ja-JP-u-ca-japanese");
var f = java.time.format.DateTimeFormatter
        .ofPattern("G y")
        .withLocale(l);
```

**Answer:** `f.getLocale()` has `ca=japanese`, yet `f.getChronology()` remains `null` in the example. To apply the calendar, use `localizedBy(l)` or `withChronology(...)` per design.

### Exercise 5 — First Day of Week

```java
var monday = java.util.Locale.forLanguageTag(
        "en-US-u-fw-mon");
```

**Answer:** `WeekFields.of(monday).getFirstDayOfWeek()` returns `MONDAY`. It does not change `LocalDate.getDayOfWeek()`.

### Exercise 6 — Unicode Keys and Extension Keys

```java
var l = java.util.Locale.forLanguageTag(
        "en-US-u-ca-japanese-x-demo");
```

**Answer:** `getExtensionKeys()` returns a set containing `u` and `x`, whereas `getUnicodeLocaleKeys()` contains `ca`. `x-demo` is private use.

### Exercise 7 — Empty Type

```java
var l = java.util.Locale.forLanguageTag("en-US-u-kn");
```

**Answer:** `getUnicodeLocaleType("kn")` is `""`, not `null`. For undeclared `"cu"`, the result is `null`.

### Exercise 8 — Key `hc`

You build `Locale.Builder().setUnicodeLocaleKeyword("hc","h23")`. Does that guarantee every formatter uses 24-hour time?

**Answer:** Not yet. Builder stores a syntactically valid key/type, while the formatting API must have a contract supporting `hc`. For mandatory requirements, choose an explicit format.

### Exercise 9 — Is Testing Metadata Alone Enough?

`getUnicodeLocaleType("cu")` returns `eur`. Can you conclude the screen is displaying Euros?

**Answer:** No. You must invoke the actual Currency/formatter consumer and check its output.

### Exercise 10 — Time Zone

Does `Locale.forLanguageTag("en-US-u-tz-usnyc")` change `ZoneId.systemDefault()`?

**Answer:** No; it only creates a Locale containing a preference. `DateTimeFormatter.localizedBy` can apply the extension, or code can use an explicit `ZoneId`.

## 19. Application Checklist

1. Determine whether you are testing **metadata** or **behavior**.
2. Verify key presence with `getUnicodeLocaleType` when needed.
3. Read the Javadoc of the **specific consumer**.
4. Distinguish `u`/`x` (extension singletons) from `ca`/`nu` (Unicode keys).
5. Distinguish an empty type from an absent key.
6. Validate BCP 47 tags at input boundaries when required.
7. Do not infer from Builder that a key/type pair has an implemented feature.
8. Use `withLocale` or `localizedBy` for its intended purpose.
9. Inspect formatter chronology/zone/decimal style when it matters.
10. Verify Currency and region override per contract.
11. For `fw`, use supporting `WeekFields`/`Calendar`.
12. For `co`, `hc`, `kn`, read provider documentation rather than guessing.
13. Provide a fallback if the runtime lacks support for a type or locale data.
14. Never mutate the process-wide default Locale for a single user's configuration.
15. Separate business currency/zone/instant from presentation preferences.
16. Test at least two layers: stored tag and consumer execution.
17. Do not pin CLDR output strings if data versions can change.
18. Test on the actual JDK/runtime image you will deploy.

**Conclusion:** A Unicode locale extension in `Locale` is **stored preference data**. Methods reading metadata do not perform formatting. Java 10 (JEP 314) added the keys `cu`, `fw`, `rg`, and `tz` to many relevant consumers and provided `DateTimeFormatter.localizedBy`. To get i18n features right, **pick APIs with documented support, verify behavior on the target runtime, and handle unsupported keys/types with a clear policy**.

### Official Documentation

- [Locale — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html)
- [Locale.Builder — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html)
- [JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314)
- [DateTimeFormatter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Currency — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html)
- [WeekFields — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/WeekFields.html)
- [NumberFormat — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html)