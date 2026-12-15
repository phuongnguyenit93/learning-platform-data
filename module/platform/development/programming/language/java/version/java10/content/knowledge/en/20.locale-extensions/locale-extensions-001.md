# BCP 47 Language Tags and Unicode Extensions in Java Locale (Java 10+)

## 1. Lesson Objectives

An internationalized application does not only need to know **which language** the user wants, but may also need to know which **numbering system**, **calendar**, **currency**, **first day of week**, **regional conventions**, or **time zone** they prefer.

Java represents this information using `java.util.Locale` along with **BCP 47 language tags**. For example:

```text
vi-VN
en-Latn-US
ja-JP-u-ca-japanese
en-US-u-cu-eur-fw-mon
```

The first tag specifies Vietnamese in Vietnam. The second describes English, Latin script, United States region. The remaining two tags contain **`-u-`**: that is the **Unicode locale extension**, where structured localization preferences are placed.

**Accurate Java 10 Scope:** Java has supported BCP 47 in `Locale` since **Java 7**, including the Unicode keys `ca` (calendar) and `nu` (numbering system). **OpenJDK JEP 314, delivered in Java 10**, added support for four keys—`cu` (currency), `fw` (first day of week), `rg` (region override), and `tz` (time zone)—in the appropriate Java APIs. These mechanisms are **still used in current Java** and are not deprecated APIs.

After this lesson, you will be able to:

1. Analyze BCP 47 tag structure without confusing language, script, and region with Unicode keywords.
2. Create and read `Locale` instances using `forLanguageTag`, `toLanguageTag`, `getUnicodeLocaleType`, and `Locale.Builder`.
3. Understand accurately the four Unicode locale keys for which Java 10 expanded support, and the representative APIs that actually read them.
4. Distinguish between a **syntactically valid tag**, a **keyword stored in `Locale`**, and an **option applied by a localization service**.
5. Write runnable Java 17+ programs and verify behavior while avoiding dependence on `Locale.getDefault()` or display names that vary across JDKs.

## 2. What is BCP 47?

**IETF BCP 47** is the standard specification for language identifiers, comprising RFC 5646 (*Tags for Identifying Languages*) and RFC 4647 (*Matching of Language Tags*). In Java, `Locale` supports representing and exchanging language tags according to BCP 47.

A tag can consist of several parts:

```text
language[-Script][-REGION][-variant...][-extension...]
```

Example:

```text
sr-Latn-RS
│   │    └─ region: RS (Serbia)
│   └────── script: Latn (Latin script)
└────────── language: sr (Serbian)
```

Common components:

| Component | Example | Meaning |
| --- | --- | --- |
| Language | `vi`, `en`, `ja`, `sr` | Language code, typically from ISO 639 |
| Script | `Latn`, `Cyrl`, `Hant` | Writing system, typically an ISO 15924 code |
| Region | `VN`, `US`, `RS`, `TW` | Country/region according to recognized codes |
| Variant | `posix` or a BCP 47-permitted variant | Specific variant, less common |
| Extension singleton | `u`, `x` | Introduces a group of extension information |
| Unicode keyword | `ca-gregory`, `nu-latn` | Key–value pair inside `-u-` |

**The standard delimiter of a language tag is a hyphen `-`**, not the underscore `_` seen in some `Locale.toString()` outputs. If you want to store or exchange a language tag for its intended purpose, use `toLanguageTag()`.

### 2.1. Case Conventions

`Locale` normalizes familiar parts:

- Language: usually lowercase, e.g., `EN` → `en`.
- Script: title case (first letter uppercase), e.g., `latn` → `Latn`.
- Region: uppercase, e.g., `us` → `US`.
- Unicode extension keys and types: converted to lowercase, e.g., `NU-LATN` → `nu-latn`.

BCP 47 does not rely on case differences to distinguish tags. Therefore, do not write business logic based on whether a user wrote `EN-us` or `en-US`; parse it and retrieve `toLanguageTag()` when a consistent representation is needed.

### 2.2. `Locale` Is a Descriptor, Not a Translator

A `Locale` describes cultural/linguistic preferences; it **does not contain all translations** or guarantee that every library will process every extension. Services such as `Currency`, `NumberFormat`, `DateFormat`, `DateTimeFormatter`, or `WeekFields` are what **interpret the relevant preferences** when producing results.

For example:

```java
var locale = java.util.Locale.forLanguageTag("vi-VN-u-fw-mon");
```

`locale` records that the language is Vietnamese, the region is Vietnam, and the Unicode keyword `fw` requests Monday as the first day of the week. However, this snippet **does not automatically change** `Locale.getDefault()`, the system calendar, or the settings of every library.

## 3. How Does the `-u-` Unicode Locale Extension Work?

According to Unicode CLDR/UTS #35, a BCP 47 tag can contain a **Unicode locale extension** with the singleton `u`. Within that extension, **keywords** typically have the structure:

```text
-u-<key>-<type>-<key>-<type>...
```

Example:

```text
en-US-u-ca-gregory-nu-latn
      │ │        │  └─ latn: Latin numbering system digits
      │ └─────── │
      │ gregory: Gregorian calendar type
      │          └─ nu: numbering system keyword
      └─ ca: calendar keyword
```

Reading in order:

- `en-US`: base language/region identifier.
- `-u-`: begins the Unicode locale extension.
- `ca-gregory`: Gregorian calendar preference.
- `nu-latn`: Latin numbering system preference.

A Unicode key typically consists of **two alphanumeric characters**, while the type has its own formal rules. Some keys have types longer than one subtag. Therefore, **do not parse by assuming every two segments form a pair**; use `Locale`/`Locale.Builder` to parse and query.

### 3.1. Extension Query APIs

`java.util.Locale` provides:

```java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-gregory-nu-latn");

locale.getLanguage();               // "en"
locale.getCountry();                // "US"
locale.getUnicodeLocaleType("ca");  // "gregory"
locale.getUnicodeLocaleType("nu");  // "latn"
locale.getExtension(Locale.UNICODE_LOCALE_EXTENSION);
locale.getUnicodeLocaleKeys();
locale.getUnicodeLocaleAttributes();
locale.toLanguageTag();
```

This is an **illustrative snippet inside a method with `import java.util.Locale;`**.

- `getUnicodeLocaleType("ca")` returns the type of key `ca`; if the key is absent, it usually returns `null`.
- `getUnicodeLocaleKeys()` returns the set of Unicode keys currently present.
- `getExtension(Locale.UNICODE_LOCALE_EXTENSION)` retrieves **the value of extension `u`**, without the leading `u-`.
- `getUnicodeLocaleAttributes()` is for Unicode attributes if present; an **attribute** differs from a key–type pair.
- `toLanguageTag()` reconstructs the BCP 47 tag in canonicalized form.

### 3.2. Normalized Key Order

`Locale` can sort Unicode keyword keys alphabetically when formatting into a language tag:

```java
var locale = java.util.Locale.forLanguageTag(
        "EN-latn-us-u-NU-LATN-CA-GREGORY");

System.out.println(locale.toLanguageTag());
```

Result:

```text
en-Latn-US-u-ca-gregory-nu-latn
```

The input writes `nu` before `ca`, but the output orders `ca` before `nu`. This normalization **does not alter the meaning** of the two keywords. When comparing preferences, use `Locale` and its APIs rather than comparing unnormalized input strings.

### 3.3. Extension `u` Differs from `x`

BCP 47 also has the singleton `x` for **private use**. For example:

```text
en-US-x-example
```

That is not a Unicode locale keyword. `Locale.UNICODE_LOCALE_EXTENSION` refers only to `'u'`, not `'x'`. Do not confuse tags containing `-x-` with tags containing `-u-`; the standard library is under no obligation to interpret arbitrary private-use subtags as calendars, currencies, or time zones.

## 4. Key Unicode Keys and Java 10's Contribution

**OpenJDK JEP 314** has a specific focus; it is not that “Java 10 newly added all of BCP 47.”

| Key | Meaning | Example Type and Language Tag | Version Note |
| --- | --- | --- | --- |
| `ca` | Calendar type | `ja-JP-u-ca-japanese`, `en-US-u-ca-gregory` | Already supported in related APIs before Java 10 |
| `nu` | Numbering system | `th-TH-u-nu-thai`, `en-US-u-nu-latn` | Already supported before Java 10 |
| `cu` | Currency type | `en-US-u-cu-eur` | Java 10 expanded support |
| `fw` | First day of week | `en-US-u-fw-mon` | Java 10 expanded support |
| `rg` | Region override | `en-US-u-rg-gbzzzz` | Java 10 expanded support |
| `tz` | Time zone | `en-US-u-tz-usnyc` | Java 10 expanded support |

**Distinguish between two levels of support**:

1. `Locale` can **parse/store/return** a syntactically valid Unicode keyword.
2. A specific localization API **may or may not** interpret that key/type to change its behavior.

JEP 314 added practical support for four keys in **relevant APIs**; it does not guarantee that every formatter from every provider or every version handles every Unicode key in the world. JDK locale data and locale service providers may be updated over time.

### 4.1. `cu`: Selecting the Currency Type

```java
var euroLocale = java.util.Locale.forLanguageTag(
        "en-US-u-cu-eur");

var currency = java.util.Currency.getInstance(euroLocale);
System.out.println(currency.getCurrencyCode()); // EUR
```

The base language/region remains `en-US`. The keyword `cu-eur` requests the Euro currency type in the `Currency.getInstance(locale)` API.

**Distinction:** `cu` does not automatically change the language, `getCountry()` region, or all text formats. It is a **currency preference** interpreted by relevant APIs.

### 4.2. `fw`: Selecting the First Day of the Week

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-fw-mon");

var fields = java.time.temporal.WeekFields.of(locale);
System.out.println(fields.getFirstDayOfWeek()); // MONDAY
```

`fw-mon` requests **Monday** as the first day of the week. `WeekFields.of(locale)` is an API contracted to reflect this preference.

Other default regions may start the week on Sunday or Monday. If an application requires a specific rule, use the Unicode extension or an explicitly configured `WeekFields` instead of relying on the default locale of the host machine.

### 4.3. `rg`: Overriding the Region Used for Localization Data

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

System.out.println(locale.getCountry()); // US
System.out.println(
        java.util.Currency.getInstance(locale).getCurrencyCode());
// GBP
```

`rg-gbzzzz` is a **region override** requesting UK regional data in services that support it. The `rg` type syntax uses the region code `gb` with the `zzzz` suffix per Unicode locale identifier conventions.

Subtlety:

- `locale.getCountry()` **is still `"US"`**, because the region component of the base language tag has not changed.
- `Currency.getInstance(locale)` can apply **`rg=GB`** and return `GBP`.
- `rg` is a directive for **services that read locale data**, not an operation that replaces all fields in `Locale` or turns the object into a new `Locale.UK`.

Do not write code that manually strips `zzzz` and assigns it to `getCountry()`. Use the appropriate API that handles `rg` for the relevant business logic.

### 4.4. `tz`: Specifying a Time Zone via Unicode Short ID

```java
var locale = java.util.Locale.forLanguageTag(
        "en-US-u-tz-usnyc");

var format = java.text.DateFormat.getDateTimeInstance(
        java.text.DateFormat.SHORT,
        java.text.DateFormat.SHORT,
        locale);

System.out.println(format.getTimeZone().getID());
// America/New_York
```

`tz-usnyc` is a **Unicode/CLDR short time-zone ID**, representing the New York time zone in the example. It **does not** use the same syntax as the IANA zone ID `America/New_York`.

Relevant formatting APIs such as `DateFormat.get*Instance` and `DateTimeFormatter.localizedBy(locale)` can use this information. **Do not assume that all time APIs or `ZoneId.systemDefault()` have changed** simply because a `Locale` carries `tz`. When handling actual appointments or instants, determine an appropriate `ZoneId` and manage instants/zone conversions explicitly in your data model.

## 5. Which APIs Received Support in JEP 314?

JEP 314 describes the following key impacts:

| Representative API | Unicode Keywords Considered in JEP 314 |
| --- | --- |
| `java.text.DateFormat.get*Instance` | `ca`, `rg`, `tz` |
| `java.text.DateFormatSymbols.getInstance` | `rg` |
| `java.text.DecimalFormatSymbols.getInstance` | `rg` |
| `java.text.NumberFormat.get*Instance` | `nu`, `rg` |
| `java.time.format.DateTimeFormatter.localizedBy` | `ca`, `rg`, `tz` |
| `java.time.format.DateTimeFormatterBuilder.getLocalizedDateTimePattern` | `rg` |
| `java.time.format.DecimalStyle.of` | `nu`, `rg` |
| `java.time.temporal.WeekFields.of` | `fw`, `rg` |
| `java.util.Calendar` (first day/minimum days) | `fw`, `rg` |
| `java.util.Currency.getInstance` | `cu`, `rg` |

The table above is presented according to the **scope of changes in JEP 314**, not as an exhaustive list of all APIs supporting Unicode extensions across every JDK. Depending on the service, locale data from providers may differ across Java versions.

### 5.1. A Single Keyword Is Interpreted Differently Across Services

For example, `rg-gbzzzz` can affect:

- the region's default currency;
- first-day-of-week rules;
- certain regional number and date/time formatting patterns.

However, the **language** remains `en`, and the **base country** remains `US`. This is an important design distinction: a **locale identifier** and **locale-sensitive service behavior** are not the same data field.

### 5.2. Do Not Bundle "All Options" into One Call and Assume They Are Applied

A `Locale` can simultaneously contain `cu`, `fw`, `rg`, and `tz`. However, each API is responsible for reading the keys relevant to it. For example, `WeekFields.of` is not responsible for changing currency; `Currency.getInstance` does not control the time zone.

Therefore, to test each option, call the **in-scope API** and check the observable result, rather than checking only `locale.getUnicodeLocaleType(...)`.

## 6. Creating a Locale from BCP 47 with Standard APIs

### 6.1. `Locale.forLanguageTag(String)`

This is the concise way when the source is already a language tag:

```java
var locale = java.util.Locale.forLanguageTag(
        "vi-VN-u-fw-mon-nu-latn");
```

`locale` contains language `vi`, region `VN`, and two Unicode keywords `fw` and `nu`. This API has existed since Java 7 and remains a good choice when parsing a BCP 47 tag.

**Note on malformed input:** `Locale.forLanguageTag` is **quite lenient**; if it encounters an invalid subtag, it may discard the erroneous subtag and everything after it. Do not use it as the **sole strict validator** for externally submitted client data when an error should be reported instead of silently truncating information.

### 6.2. `Locale.Builder` for Syntactic Validation

If you want to detect a malformed tag early:

```java
var strict = new java.util.Locale.Builder()
        .setLanguageTag("vi-VN-u-fw-mon")
        .build();
```

`Builder.setLanguageTag` checks syntax and can throw `IllformedLocaleException` when a tag is not well-formed. Unlike `forLanguageTag`, the Builder does not simply drop the bad tail and continue silently.

Example of the two ways of handling the same input:

```java
var lenient = java.util.Locale.forLanguageTag("en-US-@");
System.out.println(lenient.toLanguageTag()); // en-US

try {
    new java.util.Locale.Builder()
            .setLanguageTag("en-US-@")
            .build();
} catch (java.util.IllformedLocaleException ex) {
    System.out.println("strictBuilderRejected=true");
}
```

**Do not confuse strict syntax validation with semantic support:** the Builder checks BCP 47 well-formedness; **it does not verify that all region codes, keywords, or types are registered and fully supported by a locale data provider**.

### 6.3. Building Component by Component Instead of Manual String Concatenation

`Locale.Builder` also supports individual setters:

```java
var locale = new java.util.Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .setUnicodeLocaleKeyword("fw", "mon")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();

System.out.println(locale.toLanguageTag());
// vi-VN-u-fw-mon-nu-latn
```

If there is a script, use `setScript("Latn")` or the appropriate code. To remove a Unicode keyword, calling `setUnicodeLocaleKeyword("fw", null)` on the Builder deletes that keyword (it does not create a key with the literal type `null`).

`Locale.Builder` helps code avoid errors such as misplaced `-` hyphens, duplicate singletons, or mispositioned keywords when assembling a locale from multiple configuration values.

### 6.4. `Locale` Is Immutable

A `Locale` object is **immutable**. When you create a Locale via Builder and want to add or change a keyword, you create a new Locale rather than mutating the existing object directly:

```java
var original = java.util.Locale.forLanguageTag(
        "vi-VN-u-nu-latn");

var extended = new java.util.Locale.Builder()
        .setLocale(original)
        .setUnicodeLocaleKeyword("fw", "mon")
        .build();
```

`original` retains its old tag; `extended` is a Locale carrying the added `fw-mon`. This is the appropriate pattern for per-request configuration adjustments without changing the JVM-wide `Locale.getDefault()`.

### 6.5. What Does `stripExtensions()` Do?

```java
var withExtensions = java.util.Locale.forLanguageTag(
        "vi-VN-u-fw-mon-nu-latn");
var base = withExtensions.stripExtensions();

System.out.println(base.toLanguageTag()); // vi-VN
```

`stripExtensions` returns a Locale without extensions while preserving the corresponding base fields. It is useful when an algorithm genuinely needs only language/script/region. However, **do not strip Unicode extensions merely for simplification if the application needs to preserve currency, calendar, numbering system, or time-zone preferences**.

## 7. Syntactically Valid BCP 47 Does Not Mean Fully Applied

### 7.1. Builder Can Accept Keys Not Understood by Services

For example:

```java
var opaque = java.util.Locale.forLanguageTag(
        "en-US-u-zz-abc");

System.out.println(
        opaque.getUnicodeLocaleType("zz")); // abc
```

Here, `zz` and `abc` have an acceptable key–type shape, so `Locale` can **retain and return** them. That **does not** mean `NumberFormat`, `Currency`, or `DateFormat` will understand `zz` as any valid request.

This is the foundational distinction:

1. **Well-formed:** the tag satisfies the BCP 47 grammar accepted by `Locale`.
2. **Registered/valid:** the subtags/keys/types are registered and conform to the relevant standard.
3. **Supported by a specific service:** the library and locale data actually apply the meaning of that key/type.

**Step 1 does not automatically imply Step 2 or Step 3.**

### 7.2. Locale Data Varies by JDK/Provider

One Java version may supply date/time rules, region names, translated strings, or CLDR data differently from another version. Therefore:

- Do not hardcode every **`getDisplayName()`** output to a specific English string.
- Do not assert that all locale-sensitive formatters understand every Unicode keyword.
- If the application requires a strict convention independent of locale data, construct an explicit business configuration and test on the target runtime.
- If a type is unsupported, the service may use that API's own fallback rules rather than throwing an error when creating the `Locale`.

### 7.3. Do Not Parse Keywords Yourself Using `split("-")`

For some Unicode locale keys, a type can consist of **multiple subtags**. A BCP 47 string can also contain language, script, region, variant, multiple extensions, and private-use parts.

Therefore, do not write an algorithm like "find the letter `u` and take one key and one type at a time" if you want general BCP 47 support. Use:

```java
locale.getUnicodeLocaleType("ca");
locale.getUnicodeLocaleKeys();
locale.getExtension(Locale.UNICODE_LOCALE_EXTENSION);
```

and `Locale.Builder` to set keywords.

## 8. Do Not Confuse Locale, Default Locale, and HTTP Language Negotiation

### 8.1. Specify Locale per Operation

Factories such as `NumberFormat.getInstance(locale)`, `DateFormat.getDateInstance(style, locale)`, and `WeekFields.of(locale)` accept **a specific Locale**.

Prefer passing the user/request Locale where needed instead of calling `Locale.setDefault(...)` in a multi-user server. `setDefault` mutates shared runtime state and can cause concurrent requests to interfere with one another.

If an application wants a fixed format, define the Locale/symbols/zone explicitly. For example, a request from a user in Vietnam may carry language `vi`, region `VN`, and a separate first-day-of-week choice; this should not be inferred solely from the country where the server is hosted.

### 8.2. A Language Tag Is Not the Entire `Accept-Language` Header Value

HTTP may send:

```text
Accept-Language: vi-VN, en-US;q=0.8, en;q=0.6
```

This is a **weighted preference list**, not a single language tag. Do not pass the entire string after the colon into `Locale.forLanguageTag(...)`.

Java has `Locale.LanguageRange.parse(...)` and the `Locale.lookup`/`filter` APIs for matching per RFC 4647. A web application may also use a framework's locale resolution mechanism. **Selecting the best Locale from a language list** is a separate step from **interpreting the Unicode extensions of the selected Locale**.

### 8.3. A Locale Is Neither User Identity nor Physical Address

A user might choose `en-US-u-cu-eur` while living in another region; `rg` is an override for localization data, not proof of residential address. `tz` is a time-zone preference in certain APIs, not physical geolocation. Do not use a language tag to deduce personal information or the user's actual country.

## 9. Standalone Java 17+ Program with Verified Output

Save all of the following code to **`LocaleTagDemo.java`**:

```java
import java.text.DateFormat;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.IllformedLocaleException;
import java.util.Locale;

public class LocaleTagDemo {
    public static void main(String[] args) {
        var tag = Locale.forLanguageTag(
                "EN-latn-us-u-NU-LATN-CA-GREGORY");

        System.out.println("normalized=" + tag.toLanguageTag());
        System.out.println("language=" + tag.getLanguage());
        System.out.println("script=" + tag.getScript());
        System.out.println("country=" + tag.getCountry());
        System.out.println("calendar=" +
                tag.getUnicodeLocaleType("ca"));
        System.out.println("numbers=" +
                tag.getUnicodeLocaleType("nu"));
        System.out.println("unicodeExtension=" +
                tag.getExtension(Locale.UNICODE_LOCALE_EXTENSION));

        var regional = Locale.forLanguageTag(
                "en-US-u-cu-eur-fw-mon-rg-gbzzzz-tz-usnyc");
        System.out.println("regionalTag=" + regional.toLanguageTag());
        System.out.println("baseCountry=" + regional.getCountry());
        System.out.println("currencyKeyword=" +
                regional.getUnicodeLocaleType("cu"));
        System.out.println("firstWeekdayKeyword=" +
                regional.getUnicodeLocaleType("fw"));
        System.out.println("regionKeyword=" +
                regional.getUnicodeLocaleType("rg"));
        System.out.println("zoneKeyword=" +
                regional.getUnicodeLocaleType("tz"));

        System.out.println("currencyOverride=" +
                Currency.getInstance(
                        Locale.forLanguageTag(
                                "en-US-u-cu-eur")).getCurrencyCode());

        System.out.println("regionCurrency=" +
                Currency.getInstance(
                        Locale.forLanguageTag(
                                "en-US-u-rg-gbzzzz")).getCurrencyCode());

        System.out.println("weekStart=" +
                WeekFields.of(
                        Locale.forLanguageTag(
                                "en-US-u-fw-mon")).getFirstDayOfWeek());

        System.out.println("timezone=" +
                DateFormat.getDateTimeInstance(
                        DateFormat.SHORT, DateFormat.SHORT,
                        Locale.forLanguageTag(
                                "en-US-u-tz-usnyc"))
                        .getTimeZone().getID());

        var built = new Locale.Builder()
                .setLanguage("vi")
                .setRegion("VN")
                .setUnicodeLocaleKeyword("nu", "latn")
                .setUnicodeLocaleKeyword("fw", "mon")
                .build();
        System.out.println("builderTag=" + built.toLanguageTag());
        System.out.println("withoutExtensions=" +
                built.stripExtensions().toLanguageTag());
        System.out.println("builderWeekStart=" +
                WeekFields.of(built).getFirstDayOfWeek());

        var opaque = Locale.forLanguageTag("en-US-u-zz-abc");
        System.out.println("unrecognizedKey=" +
                opaque.getUnicodeLocaleType("zz"));

        var lenient = Locale.forLanguageTag("en-US-@");
        System.out.println("lenientTag=" + lenient.toLanguageTag());

        try {
            new Locale.Builder().setLanguageTag("en-US-@").build();
        } catch (IllformedLocaleException expected) {
            System.out.println("strictBuilderRejected=true");
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 LocaleTagDemo.java
java LocaleTagDemo
```

**Verified stdout with the JDK in the test environment:**

```text
normalized=en-Latn-US-u-ca-gregory-nu-latn
language=en
script=Latn
country=US
calendar=gregory
numbers=latn
unicodeExtension=ca-gregory-nu-latn
regionalTag=en-US-u-cu-eur-fw-mon-rg-gbzzzz-tz-usnyc
baseCountry=US
currencyKeyword=eur
firstWeekdayKeyword=mon
regionKeyword=gbzzzz
zoneKeyword=usnyc
currencyOverride=EUR
regionCurrency=GBP
weekStart=MONDAY
timezone=America/New_York
builderTag=vi-VN-u-fw-mon-nu-latn
withoutExtensions=vi-VN
builderWeekStart=MONDAY
unrecognizedKey=abc
lenientTag=en-US
strictBuilderRejected=true
```

### Why Is Each Group of Results Correct?

1. **`normalized`, `language`, `script`, `country`**: Java parses the BCP 47 components and normalizes casing as well as the ordering of the Unicode keywords `ca` and `nu`.
2. **`calendar`, `numbers`, `unicodeExtension`**: these `Locale` accessors return **stored** information, independent of whether any formatter has been called.
3. **`regionalTag` and keywords**: a single Locale holds the four extensions from JEP 314 (`cu`, `fw`, `rg`, `tz`); `getCountry()` remains `US`.
4. **`currencyOverride=EUR`**: `Currency.getInstance` understands `cu-eur`. **`regionCurrency=GBP`**: the same API understands `rg-gbzzzz` to retrieve the default currency for region GB.
5. **`weekStart=MONDAY`**: `WeekFields.of` applies `fw-mon`.
6. **`timezone=America/New_York`**: `DateFormat` applies the short time-zone ID `usnyc` according to the tested JDK's data; the JVM's global time zone is not altered by the example.
7. **`builderTag` and `withoutExtensions`**: Builder produces the canonical tag and `stripExtensions()` keeps the base language/region portion.
8. **`unrecognizedKey=abc`**: `Locale` can retain a syntactically valid keyword even when services do not understand its meaning.
9. **`lenientTag=en-US`**: `forLanguageTag` discards the invalid `@` portion. **`strictBuilderRejected=true`**: Builder reports the syntax error with `IllformedLocaleException`.

The program is designed **not to rely on language-dependent display names**. Nevertheless, values dependent on locale data such as currency/time zone may be affected by runtime/provider support policies; the output above was verified on JDK 17+ with common keys/types.

## 10. Workflow for Real-World Applications

### Step 1 — Receive a Language Tag in Context

For example, a user-selected configuration:

```text
vi-VN-u-fw-mon-nu-latn
```

Do not concatenate subtags out of order manually; when components come from separate input fields, use `Locale.Builder`. When the input is already a language tag, use `Locale.forLanguageTag` and consider `Builder.setLanguageTag` when you need to **reject invalid syntax**.

### Step 2 — Preserve Important Keywords

After parsing, read the preferences by key:

```java
String numbering = locale.getUnicodeLocaleType("nu");
String firstWeekday = locale.getUnicodeLocaleType("fw");
```

This snippet assumes a variable `locale` of type `Locale` already exists. If a keyword is absent, the accessor returns `null`; **do not assume a single value that is always right for every region**. Use a fallback matching the application's requirements.

### Step 3 — Pass the Locale to the Required APIs

For example, creating formatters for the chosen locale:

```java
var numberFormat = java.text.NumberFormat.getInstance(locale);
var weekFields = java.time.temporal.WeekFields.of(locale);
```

If an API does not support a specific keyword, its **unchanged behavior** may conform to its contract. Do not write tests asserting "whenever a tag has `u-xx-yy`, the formatter must use `yy`."

### Step 4 — Verify Outputs and Support Boundaries

In i18n tests, you should test:

- `toLanguageTag` and `getUnicodeLocaleType` for identifier data;
- an API that explicitly supports the key being used, such as `Currency.getInstance` for `cu`;
- differing locale data/provider scenarios when that is an actual requirement;
- malformed BCP 47 inputs; define an acceptance or rejection policy;
- fallback behavior when a key/type exists but is not supported by the service.

If an attribute has a hard business requirement, pass an explicit configuration to the appropriate API and test the output on the supported JDK/framework versions, rather than trusting that a tag alone will handle everything.

## 11. Common Mistakes

**Mistake 1 — Assuming Java 10 was the first release to support BCP 47.**  
False. `Locale` has supported BCP 47 since Java 7. JEP 314 (Java 10) **expanded support** for `cu`, `fw`, `rg`, and `tz` in relevant APIs.

**Mistake 2 — Confusing `getCountry()` with `rg`.**  
`en-US-u-rg-gbzzzz` still has the base country `US`; the region override is interpreted by APIs such as `Currency.getInstance` to use GB regional data.

**Mistake 3 — Using `Locale.toString()` as a language tag.**  
`toString()` is primarily for display/debugging and uses different delimiters. `toLanguageTag()` is the API to use when standard BCP 47 is needed.

**Mistake 4 — Believing every syntactically valid key affects every formatter.**  
False. `Locale` can store a key/type that a specific service does not understand. Separate syntax, registration, and locale provider/API support.

**Mistake 5 — Parsing Unicode keywords with naive splitting.**  
There are multi-subtag types, attributes, and other extensions. Use `getUnicodeLocaleType` and `Locale.Builder` instead of inferring from token positions.

**Mistake 6 — Using `forLanguageTag` as a strict validator.**  
It may drop malformed portions. If malformed input must be rejected, use `Locale.Builder.setLanguageTag` and catch `IllformedLocaleException`.

**Mistake 7 — Treating `tz-usnyc` as an IANA `ZoneId`.**  
`usnyc` is a Unicode short time-zone ID. In a time model, handle the actual `ZoneId` separately and do not mutate the entire JVM time zone from a Locale.

**Mistake 8 — Calling `Locale.setDefault` for every user request.**  
The default Locale is shared state. In multi-user systems, pass an explicit Locale per request to formatters, currency, and week fields.

**Mistake 9 — Passing an entire `Accept-Language` header string as a single language tag.**  
The header contains a list of languages and weights. Parse the preference list before choosing each Locale; use `Locale.LanguageRange` and framework mechanisms.

**Mistake 10 — Attaching user identity or physical location to a `Locale` tag.**  
Language, region, and Unicode overrides are **localization preferences**, not verified address, geolocation, or nationality data.

## 12. Self-Check Exercises

**Question 1.** What parts make up `en-Latn-US-u-nu-latn-ca-gregory`?  
**Answer:** Language `en`, script `Latn`, region `US`; Unicode extension `u` with two key/type pairs: `nu=latn` and `ca=gregory`. `toLanguageTag` may normalize the order to `ca` before `nu`.

**Question 2.** Does `Locale.forLanguageTag("en-US-u-cu-eur")` turn `locale.getCountry()` into a European country?  
**Answer:** No. The base country remains `US`. `cu-eur` is a currency preference supported by `Currency.getInstance`.

**Question 3.** What country and region override does `en-US-u-rg-gbzzzz` have?  
**Answer:** `getCountry()` is `US`; the `rg` keyword is `gbzzzz`, used to override regional data for supporting services such as `Currency`.

**Question 4.** Which API in the Java examples is affected by `fw-mon`?  
**Answer:** `WeekFields.of(locale).getFirstDayOfWeek()` yields `MONDAY` when the key/type is supported.

**Question 5.** Why do `Locale.forLanguageTag("en-US-@")` and Builder behave differently?  
**Answer:** `forLanguageTag` may truncate the malformed portion and return `en-US`. `Locale.Builder.setLanguageTag` checks well-formedness and throws `IllformedLocaleException`.

**Question 6.** If `getUnicodeLocaleType("zz")` returns `"abc"`, does that mean formatters must implement `zz` behavior?  
**Answer:** No. The API can store and return a syntactically valid keyword even when no service supports its meaning.

**Question 7.** Does `tz-usnyc` automatically change `ZoneId.systemDefault()` for all threads?  
**Answer:** No. `Locale` is a descriptor. APIs such as `DateFormat` may use the time-zone extension when creating a formatter, rather than changing the system-wide default time zone.

**Question 8.** Why should you distinguish `Locale.forLanguageTag` from `Locale.LanguageRange.parse`?  
**Answer:** The former creates a Locale from **a single tag**; the latter helps process a **language preference list** such as HTTP `Accept-Language`, after which a suitable Locale is selected.

## 13. Summary

1. **BCP 47** describes language tags with language, script, region, variant, and extensions; Java `Locale` has supported it since Java 7.
2. **Unicode `-u-` extension** expresses attributes and keyword/type pairs such as `ca-gregory` and `nu-latn`.
3. **Java 10 / JEP 314** added support for applying `cu` (currency), `fw` (first weekday), `rg` (region override), and `tz` (time zone) in relevant APIs. This is the Java 10 focus of the lesson.
4. Use `Locale.forLanguageTag` / `toLanguageTag` to exchange tags, `getUnicodeLocaleType` to query keywords, and `Locale.Builder` to construct or strictly validate syntax.
5. **A syntactically valid tag does not mean every keyword is supported by every service.** An API only needs to understand relevant extensions; locale data and providers may vary.
6. `rg` does not change `getCountry()`; `tz` does not automatically change the default time zone; `cu` does not change the language; `fw` is not a currency choice.
7. When designing multilingual applications, pass an **explicit Locale per request**, verify business-meaningful rules, and avoid relying on JDK-data-dependent outputs.

## Official and Still-Applicable References

- OpenJDK **JEP 314 — Additional Unicode Language-Tag Extensions** (Delivered in Java 10): https://openjdk.org/jeps/314
- Oracle **Java 10 Internationalization Enhancements** — four keys `cu`, `fw`, `rg`, `tz`: https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm
- Java SE 26 API — `Locale`: BCP 47, Unicode `u` extension, `forLanguageTag`, `toLanguageTag`, `getUnicodeLocaleType`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html
- Java SE 26 API — `Locale.Builder`: `setLanguageTag`, `setUnicodeLocaleKeyword`, `build`, and syntax errors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html
- Java SE 26 API — `Currency.getInstance(Locale)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Currency.html
- Java SE 26 API — `WeekFields.of(Locale)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/WeekFields.html
- Java SE 26 API — `DateFormat.getDateTimeInstance`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DateFormat.html
- Unicode Consortium — UTS #35, Unicode Locale Identifier: https://unicode.org/reports/tr35/
- IETF RFC 5646 — Tags for Identifying Languages: https://www.rfc-editor.org/rfc/rfc5646
- IETF RFC 4647 — Matching of Language Tags: https://www.rfc-editor.org/rfc/rfc4647
