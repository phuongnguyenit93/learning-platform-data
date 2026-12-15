# Handling Unsupported Values According to API Contracts with Locale Extensions

> **Java 10 Topic — Locale Extensions (JEP 314).** Java 10 expanded the **use** of BCP 47 Unicode locale extensions `cu` (currency), `fw` (first day of week), `rg` (region override), and `tz` (time zone) in relevant i18n APIs. Successfully creating a `Locale` containing a key/value **does not mean** every API will understand or apply it. This lesson focuses on recognizing and handling **unsupported values according to each API's exact contract**: distinguishing syntax errors, absent keys, syntactically valid yet unrecognized values, provider fallbacks, and business errors. These APIs remain applicable on modern JDKs; no outdated Java 10 runtime is required.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish a **syntactically valid (well-formed) locale tag**, a **semantically recognized extension value**, and **whether a specific service applies it**.
2. Accurately name the four extensions supported by JEP 314 since Java 10: `cu`, `fw`, `rg`, `tz`; and know that `ca` and `nu` were supported earlier.
3. Use `Locale.Builder` to validate **syntax** and distinguish it from `Locale.forLanguageTag`, which can discard malformed parts.
4. Handle `Locale.getUnicodeLocaleType` properly: `null` when the keyword is absent, empty string when the keyword is present without a type, and an exception when the lookup key is syntactically invalid.
5. Understand when `Currency.getInstance(String)` throws `IllegalArgumentException`, when `Currency.getInstance(Locale)` can return `null` or throw an error, and why you must not infer a valid currency from every locale.
6. Use `WeekFields.of(Locale)` for `fw` per contract; decide when allowed values must be checked before constructing formatters/locales and choose an explicit fallback.
7. Distinguish `DateTimeFormatter.localizedBy(locale)` from `withLocale(locale)`; never treat a `tz` string as an IANA zone ID.
8. Design **REJECT / FALLBACK / BEST_EFFORT** policies per business need, with tests and logging independent of a single machine's CLDR/JDK setup.
9. Run a standalone Java program producing 18 deterministic stdout lines covering valid, unsupported, and exception cases.

## 2. Java 10 Context: Having an Extension Is Not Enough for Every Service to Support It

IETF BCP 47 includes language tags such as:

```text
en-US-u-cu-jpy
en-US-u-fw-mon
en-US-u-rg-gbzzzz
en-US-u-tz-usnyc
```

- `en-US`: English language and US region in the base locale.
- `u`: Unicode locale extension.
- `cu-jpy`: requests currency type JPY.
- `fw-mon`: requests Monday as the first day of the week.
- `rg-gbzzzz`: requests using GB region for locale data where relevant APIs support region overrides.
- `tz-usnyc`: time-zone type code in the Unicode locale extension; it is **not** the IANA ID string `America/New_York`.

Per OpenJDK **JEP 314**, starting in Java 10 relevant services were enhanced to consider `cu`, `fw`, `rg`, and `tz`. Services described in the JEP include `Currency.getInstance`, `WeekFields.of`, `Calendar`, `DateFormat`, `NumberFormat`, `DateTimeFormatter.localizedBy`, and other formatting APIs. Crucially, **each service cares only about the extensions meaningful to it**.

| Unicode Key | Meaning | Example | Relevant APIs Described in JEP 314 | Notes When Value Is Unsupported |
| --- | --- | --- | --- | --- |
| `cu` | Currency type | `cu-jpy` | `Currency.getInstance(Locale)` | Validate currency codes via `Currency` and business contract; do not treat `cu` in a tag as proof the currency will be picked |
| `fw` | First day of week | `fw-mon` | `WeekFields.of(Locale)`, `Calendar` | A type like `blorp` can satisfy BCP 47 syntax yet not be a known weekday; decide whether to reject or fall back |
| `rg` | Region override for locale data | `rg-gbzzzz` | `WeekFields`, `Currency`, `NumberFormat`, `DateTimeFormatter`... | Do not equate `getCountry()` with every service's effective region; `rg` values must follow Unicode/CLDR rules |
| `tz` | Unicode time-zone type | `tz-usnyc` | `DateTimeFormatter.localizedBy`, `DateFormat` | Not every zone-looking string is a recognized type; validate via registry/app or use `ZoneId.of` for IANA zone IDs |
| `ca` | Calendar type | `ca-japanese` | Relevant formatters/calendars | Only certain calendar types may be supported by a service; consult specific contracts |
| `nu` | Numbering system | `nu-thai` | `NumberFormat`, `DecimalStyle`... | Do not conclude every service must use the numbering system described in the tag |

**Version scope:** `Locale` and BCP 47 existed before Java 10. **Java 10 expanded services' honoring of `cu/fw/rg/tz` types**; `Locale.Builder` and `getUnicodeLocaleType` were not introduced in Java 10.

## 3. Three Verification Layers: Syntax, Semantic Support, and Behavior

A sound design passes through three distinct questions:

```text
Input string from user/config
           |
           v
[1] Is BCP 47 SYNTAX valid?
       | no: IllformedLocaleException or reject
       v
[2] Is the key/type SUPPORTED BY THE APP/API?
       | no: reject / documented fallback
       v
[3] Does the specific service APPLY that type?
       | per Javadoc, provider, CLDR, product policy
       v
Return result to user / save configuration with clear status
```

### 3.1. Valid Syntax Does Not Mean a Value Exists in the Registry

A Unicode locale keyword has a **two-alphanumeric-character key**; the type consists of subtags conforming to BCP 47 syntax. `Locale.Builder.setUnicodeLocaleKeyword(key,type)` checks shape (well-formedness) and normalizes to lowercase.

```java
var locale = new java.util.Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("fw", "blorp")
        .build();

System.out.println(locale.getUnicodeLocaleType("fw")); // blorp
```

`blorp` is a **5-letter** string satisfying Unicode type subtag structure, so Builder accepts it. However, `blorp` is **not** one of the known first-day-of-week types (`sun`, `mon`, `tue`, `wed`, `thu`, `fri`, `sat`).

**Conclusion:** a successful `build()` proves only the well-formedness condition checked by Builder; it does not prove `WeekFields` will understand or apply `fw-blorp`. If the application requires every `fw` configuration to take effect, validate against the permitted value set yourself.

Another example:

```java
var unknown = new java.util.Locale.Builder()
        .setLanguage("en")
        .setUnicodeLocaleKeyword("zz", "alpha")
        .build();

System.out.println(unknown.getUnicodeLocaleType("zz")); // alpha
```

`zz` is a **syntactically valid** key, but not one of the four keys **JEP 314** listed for expanded support in Java 10 APIs. `Locale` can **preserve extension data** without any promise that JDK services will act on that value.

### 3.2. Syntactically Valid but Unsupported: Policy Categories

**REJECT:** When a user supplies a business value that must be exact (such as payment currency or spec-required week start), report that the value is unsupported and request correction. Never silently replace one currency with another without informing the user.

**FALLBACK:** When the need is display convenience (such as calendar week start in UI), the application may allow falling back to a preconfigured locale/value. Fallbacks must be explicit, testable, and surfaced if they affect user experience.

**BEST_EFFORT:** Some i18n services have provider/JDK fallback mechanisms for locales lacking detailed data. That contract **differs** from the application guaranteeing a preference was applied. With best-effort, never promise that every `u-...` takes effect 100% of the time.

There is no universal rule that "for any unsupported value, Java always throws an exception" or "Java always ignores it and returns a default" across every API.

### 3.3. Runtimes and Locale Providers Can Differ

Locale data is supplied by the JDK and `LocaleServiceProvider` implementations. Supported locales/types and formatting behavior can vary by CLDR version, JDK distribution, the `jdk.localedata` module, provider settings, and runtime configuration.

Therefore:
- Do not hardcode all date/month, currency, or time-zone display outputs from a developer machine.
- Do not conclude all extensions are supported just because `Locale.getAvailableLocales()` contains a base locale.
- Distinguish **standard contracts** from **observations on a particular JDK**.
- Use integration tests on the target runtimes when accurate multi-country display is required.

## 4. Syntax Validation: `Builder` Differs from `forLanguageTag`

### 4.1. `Locale.Builder.setLanguageTag` Suits Input Requiring Strict Validation

```java
import java.util.IllformedLocaleException;
import java.util.Locale;

try {
    Locale locale = new Locale.Builder()
            .setLanguageTag("en-US-u-fw-!")
            .build();
} catch (IllformedLocaleException ex) {
    System.out.println("Invalid BCP 47 syntax");
}
```

The snippet above is illustrative code **inside a method**; it properly catches `IllformedLocaleException` because the tag has a syntactically invalid `!` subtag. `Builder` fits when strings from config files must be accepted intact or rejected cleanly.

`setUnicodeLocaleKeyword("f","mon")` also throws `IllformedLocaleException` because key `f` has only one character instead of two. `setUnicodeLocaleKeyword(null,"mon")` throws `NullPointerException`; do not lump it indiscriminately into an "unknown locale" error.

### 4.2. `Locale.forLanguageTag` May Accept a **Prefix**

```java
var parsed = java.util.Locale.forLanguageTag("en-US-u-fw-!");
System.out.println(parsed.toLanguageTag()); // en-US-u-fw (on the tested JDK)
```

According to the Javadoc, if a language tag contains a malformed subtag, `forLanguageTag` **ignores the first malformed subtag and all following subtags** instead of throwing `IllformedLocaleException`. Thus this API suits lenient tag parsing, yet it is **not a complete syntax validator for rejecting invalid configuration**.

Be careful: the example even preserves keyword `fw` with an **empty type**, rather than simply "dropping all extensions." Do not assert that `forLanguageTag("en-US-u-fw-!")` always becomes exactly `en-US`; understand truncation through the contract and real data.

### 4.3. Syntax Checking Does Not Verify the Registry or Locale Data

Even `new Locale.Builder().setLanguageTag("xx-YY").build()` can create a syntactically valid `Locale`, even though codes `xx` and `YY` are not necessarily registered or backed by runtime locale data.

When building internationalized APIs accepting user data, distinguish:
- **Well-formed:** string structure accepted by Java.
- **Valid/registered:** subtag/extension type belongs to the registry or app-recognized list.
- **Service-supported:** the specific API processes this value.
- **Business-allowed:** the product permits this region/currency/time zone in the current feature.

Those four properties are related, yet **not equivalent**.

## 5. Reading a Keyword Properly: `null`, Empty String, and Exceptions

`Locale.getUnicodeLocaleType(String key)` has a specific contract:

| Situation | Result | Meaning |
| --- | --- | --- |
| Locale has `fw-mon`, query `"fw"` | `"mon"` | Keyword has a defined type |
| Locale **lacks** `fw`, query `"fw"` | `null` | Keyword is absent |
| Locale has `fw` with no type, query `"fw"` | `""` | Keyword is present with an empty type |
| Query malformed key like `"f"` | Throws `IllegalArgumentException` | Key must be exactly two alphanumeric characters |
| Query `null` key | Throws `NullPointerException` | Invalid lookup argument |

Example:

```java
var hasNoFw = new Locale.Builder()
        .setLanguage("en").setRegion("US").build();

var hasEmptyFw = new Locale.Builder()
        .setLanguage("en").setRegion("US")
        .setUnicodeLocaleKeyword("fw", "")
        .build();

System.out.println(hasNoFw.getUnicodeLocaleType("fw") == null); // true
System.out.println("".equals(
        hasEmptyFw.getUnicodeLocaleType("fw"))); // true
```

**Do not check only `value != null` and treat it as a supported type.** If the domain requires an explicit first day of week, an empty string must also be treated as missing/invalid. Conversely, if a keyword is optional, `null` can mean **"let the service pick its default,"** not an error.

`Locale.getUnicodeLocaleKeys()` lists the keywords present in the object without verifying whether types are meaningful to services. It does not replace registry validation or checking API contracts.

## 6. `cu`: When Is a Currency Code Unsupported?

### 6.1. Supported Case

```java
var locale = new java.util.Locale.Builder()
        .setLanguage("en").setRegion("US")
        .setUnicodeLocaleKeyword("cu", "JPY")
        .build();

var currency = java.util.Currency.getInstance(locale);
System.out.println(currency.getCurrencyCode()); // JPY
```

`Locale.Builder` normalizes the type to lowercase `jpy`. `Currency.getInstance(Locale)` honors the `cu` Unicode extension per JEP 314 and returns the corresponding currency. `cu` takes precedence over currency inferred from `rg` if both appear, per the `Currency.getInstance(Locale)` Javadoc.

### 6.2. Distinguishing the Two `Currency.getInstance` Overloads

**Overload taking a currency code:**

```java
Currency.getInstance("JPY"); // A Currency with code JPY.
Currency.getInstance("ZZZ"); // IllegalArgumentException if unsupported.
```

Per Javadoc, `Currency.getInstance(String)` throws `IllegalArgumentException` if the code is **not a supported ISO 4217 code**, and `NullPointerException` if the argument is null. This is useful for validating whether a currency code is **available in the runtime** before building formats.

**Overload taking a Locale:**

```java
Currency.getInstance(locale);
```

Per Javadoc, this method can **return `null`** when the territory has no currency, or throw `IllegalArgumentException` if the locale's country code is unsupported. It inspects `cu` and `rg`, yet that **does not guarantee** every syntactically valid `cu` type yields the currency the user intended.

### 6.3. Syntactically Valid Type That Is Not Supported

```java
var candidate = new Locale.Builder()
        .setLanguage("en").setRegion("US")
        .setUnicodeLocaleKeyword("cu", "zzzz")
        .build();

System.out.println(candidate.getUnicodeLocaleType("cu")); // zzzz
```

`zzzz` is a **well-structured** Unicode type subtag (4 letters). `Builder` is not an ISO 4217 catalog and does not throw just because `zzzz` is not a valid currency type. **Do not** interpret the object holding `cu=zzzz` as "Java picked currency zzzz." On a given JDK, a service may ignore an unknown type and use regional data; applications **should not depend on incidental fallback results**.

If you have a separate currency code from the user, validate it using `Currency.getInstance(String)` and domain policy. Example explicit fallback helper inside the lab program:

```java
static Currency chooseCurrency(String code, Currency fallback) {
    if (code == null || !code.matches("[a-zA-Z]{3}")) {
        return fallback;
    }
    try {
        return Currency.getInstance(code.toUpperCase(Locale.ROOT));
    } catch (IllegalArgumentException ex) {
        return fallback;
    }
}
```

**Business note:** Falling back from an unsupported currency code to USD **is valid only when the product explicitly permits it** (e.g., a display preference). For payments, FX rates, ledgers, or contract prices, silently switching to USD is a severe error. In those cases, **reject** and keep the original code for user correction, or apply an approved business rule. `Currency` only describes a currency; it does not convert monetary values.

## 7. `fw`: First Day of Week and Behavior with Unrecognized Types

First-day-of-week types defined in Unicode data include:

```text
sun, mon, tue, wed, thu, fri, sat
```

A supported type:

```java
var locale = java.util.Locale.forLanguageTag("en-US-u-fw-mon");
System.out.println(java.time.temporal.WeekFields
        .of(locale).getFirstDayOfWeek()); // MONDAY
```

Per the `WeekFields.of(Locale)` Javadoc, `fw` and `rg` can influence the first day of week, with `fw` taking precedence over the default inferred from `rg`.

### 7.1. `blorp` Is Syntactically Valid, Not a Day-of-Week Type

```java
var locale = new Locale.Builder()
        .setLanguageTag("en-US-u-fw-blorp")
        .build();

System.out.println(locale.getUnicodeLocaleType("fw")); // blorp
```

Here there is no mandatory syntax error. That does not make `blorp` a meaningful first day of week. Do not write a test with `assertThrows(IllformedLocaleException.class, ...)` for this case. If a specific API falls back on the current runtime, that fallback **is not** proof that `blorp` was recognized as a valid day.

### 7.2. Choosing an Application Contract: Explicit Fallback

A simple policy:

```java
static final Set<String> WEEK_STARTS =
        Set.of("sun","mon","tue","wed","thu","fri","sat");

static Locale chooseWeekLocale(String tag, Locale fallback) {
    if (tag == null) return fallback;

    try {
        Locale candidate = new Locale.Builder()
                .setLanguageTag(tag).build();

        String fw = candidate.getUnicodeLocaleType("fw");
        if (fw != null && !WEEK_STARTS.contains(fw)) {
            return fallback;
        }
        return candidate;
    } catch (IllformedLocaleException ex) {
        return fallback;
    }
}
```

The method is defined in full in the runnable program in section 10. This rule:
- **Accepts** `fw=mon`...`sat` when the tag is well-formed.
- **Returns fallback** when `fw` has another type or an empty type.
- **Returns fallback** when the tag has invalid syntax, such as `en-US-u-fw-!`.
- **Keeps the candidate locale** when `fw` is absent (letting the service use normal locale data).

This is an **application-chosen policy**, not a "default" exception or fallback imposed by `Locale.Builder`. For products requiring an exact first day of week, a **reject** version may be more appropriate—throwing `IllegalArgumentException` with a domain message instead of `return fallback`.

### 7.3. Do Not Overwrite Every Aspect of a Week Implicitly

`WeekFields` comprises both **first day of week** and **minimal days in the first week**, not only the `DayOfWeek` enum. `fw` overrides the first day of week; when you need a fixed week rule set per business contract, construct:

```java
var iso = java.time.temporal.WeekFields.ISO;
var explicit = java.time.temporal.WeekFields.of(
        java.time.DayOfWeek.MONDAY, 4);
```

Both expressions represent ISO week rules in the example, independent of providers. If a user needs "week starting Monday" with a different minimal-days policy, choose the appropriate value rather than blindly setting `4` for every region.

## 8. `rg` and `tz`: Types Need **Semantic** Validity, Not Just Character Patterns

### 8.1. `rg`: Region Override Does Not Necessarily Alter `Locale.getCountry()`

A tag might be:

```java
Locale locale = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
```

This is illustrative code inside a method importing `Locale`. `getCountry()` still represents the base Locale's **region** field (`US` here), whereas services like `WeekFields.of`, `NumberFormat`, and `Currency` can use the `rg` override per contract.

Do not handle this by "seeing `rg-gbzzzz` and rewriting country to GB" unless that is the exact business model required. BCP 47 language tags are multi-layered: language/region identify the base locale, while extensions express per-service preferences.

A structurally valid `rg` string is not guaranteed to be a value recognized by the registry/service. When the application must ensure an effective region, check against Unicode CLDR/registry and the system's allowed region list. Do not treat `Locale.Builder` as a validator for all registered region codes.

### 8.2. `tz`: Unicode Time-Zone Type Is Not an IANA ID

Example:

```java
Locale locale = Locale.forLanguageTag("en-US-u-tz-usnyc");
```

`usnyc` is a Unicode time-zone extension code. It **uses a different code system** from the IANA zone `America/New_York`. Do not assume any `ZoneId` can be obtained by slicing the `tz` string and calling `ZoneId.of`, or vice versa.

For user inputs that are already IANA IDs like `Asia/Ho_Chi_Minh`, the clearer option in `java.time` applications is usually:

```java
import java.time.DateTimeException;
import java.time.ZoneId;

try {
    ZoneId zone = ZoneId.of(userZoneId);
    // Store valid zone per application policy.
} catch (DateTimeException ex) {
    // Reject or ask user to choose another time zone.
}
```

This is an illustrative snippet inside a method with variable `userZoneId`. `ZoneId.of` checks the time-zone ID against the available `ZoneRulesProvider`; it **does not** directly validate Unicode `tz` syntax/types. Do not put IANA codes into `tz` without converting properly to the right registry code.

### 8.3. `localizedBy` Differs from `withLocale`

`DateTimeFormatter.localizedBy(locale)`, added in Java 10, can apply the locale's `ca`, `nu`, `rg`, and `tz` preferences to chronology, decimal style, time zone, and formatting data per contract. `withLocale(locale)` mainly sets the Locale used for localized text/patterns; it is not implicitly identical to applying all overrides.

```java
var formatter = java.time.format.DateTimeFormatter
        .ofLocalizedDateTime(
                java.time.format.FormatStyle.MEDIUM)
        .localizedBy(locale);
```

This illustrative snippet assumes `locale` is declared; **do not pin a single output string** because CLDR/provider and time-zone data can differ across JDKs. When a time zone **must be exact**, validate `ZoneId` separately, configure the formatter with `withZone(zone)` per contract, and test behavior across supported runtime versions.

## 9. Locale Providers, Fallbacks, and Portability

### 9.1. Data Is Supplied per Service

A `Locale` is an **i18n preference descriptor**; it does not contain formatting data for every country, nor guarantee that every extension modifies every API. Services may use:
- CLDR data bundled in the JDK.
- Installed providers via `java.util.spi`.
- Candidate/fallback locales per service contract.

This model explains why a `Locale` can build cleanly and `toLanguageTag()` preserves an extension, yet a given formatter or lookup does not reflect an unsupported type.

### 9.2. `LocaleServiceProvider.isSupportedLocale` Has an Important Limitation

According to the `LocaleServiceProvider` Javadoc, the default implementation of `isSupportedLocale(Locale)` compares provided locales **while ignoring extensions**; a provider wishing to account for extensions must override it appropriately. Therefore:

```java
// Illustrative provider pseudocode, NOT a runnable program.
boolean supported = provider.isSupportedLocale(locale);
```

Even a `true` result from a provider **is not enough** to prove every Unicode key/type requested by the user is supported by the service and that specific provider version. Check the service contract and inspect the keys meaningful to the API.

### 9.3. Do Not Use `getAvailableLocales` as a Complete Type Verification Table

`getAvailableLocales` on `NumberFormat`, `DateFormat`, or a provider describes base locales with data, yet **does not enumerate all Unicode type variants the service will honor**. Do not build a validator saying "every `cu` type is valid if `en-US` is in available locales."

For bounded business values, verify:
- Which keys the product allows (e.g., `fw` has only seven days).
- Which types are recognized in the registry and specific runtime.
- Whether the service actually applies the preference.
- Whether fallback is permitted, or rejection/warnings are required.

### 9.4. Do Not Use the Global Default Locale per Request

`Locale.setDefault(...)` mutates the JVM-wide default locale within the corresponding API scope; in multi-user services, it is unsafe for handling requests with unsupported locales. Each request should carry its own `Locale` into `NumberFormat`/`DateTimeFormatter`/`WeekFields`.

When falling back, return a result object or log "requested / effective / reason" so skipped preferences are observable, rather than silently mutating the JVM default.

## 10. Standalone Java Lab: 18 Deterministic Results

This program verifies **three layers**: creating a Locale, inspecting extension keys/types, and applying business policy when values are unsupported. It does not depend on month names, CLDR digit formats, or time-zone aliases of a specific runtime, so stdout is designed to be stable.

### 10.1. Environment

Use a **vendor-supported JDK with active security updates**, such as JDK 21 or 25 LTS per your organization's policy. The APIs used in the lab remain supported; `cu`/`fw` gained service support via JEP 314 in Java 10.

```bash
java -version
javac -version
```

Save with the exact filename **`LocaleUnsupportedValuesLab.java`**:

```java
import java.util.Currency;
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.Set;
import java.time.DayOfWeek;
import java.time.temporal.WeekFields;

public class LocaleUnsupportedValuesLab {
    private static final Set<String> SUPPORTED_WEEK_STARTS =
            Set.of("sun", "mon", "tue", "wed", "thu", "fri", "sat");

    // Application policy: malformed tag or unrecognized fw
    // uses the caller-supplied fallback; do not guess JDK fallback.
    static Locale chooseWeekLocale(String tag, Locale fallback) {
        if (tag == null) {
            return fallback;
        }
        try {
            Locale candidate = new Locale.Builder()
                    .setLanguageTag(tag).build();
            String value = candidate.getUnicodeLocaleType("fw");
            if (value != null
                    && !SUPPORTED_WEEK_STARTS.contains(value)) {
                return fallback;
            }
            return candidate;
        } catch (IllformedLocaleException ex) {
            return fallback;
        }
    }

    // Illustrative fallback for DISPLAY. Never auto-switch payment/
    // balance/ledger currencies to USD in a real system.
    static Currency chooseCurrency(String code, Currency fallback) {
        if (code == null || !code.matches("[a-zA-Z]{3}")) {
            return fallback;
        }
        try {
            return Currency.getInstance(
                    code.toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        Locale currencyLocale = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setUnicodeLocaleKeyword("cu", "JPY").build();

        System.out.println("normalized cu: "
                + currencyLocale.getUnicodeLocaleType("cu"));
        System.out.println("cu currency code: "
                + Currency.getInstance(currencyLocale)
                        .getCurrencyCode());

        Locale monday =
                Locale.forLanguageTag("en-US-u-fw-mon");
        System.out.println("fw MONDAY: "
                + (WeekFields.of(monday).getFirstDayOfWeek()
                        == DayOfWeek.MONDAY));

        Locale unknownKey = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setUnicodeLocaleKeyword("zz", "alpha")
                .build();

        System.out.println("unknown key retained: "
                + "alpha".equals(
                        unknownKey.getUnicodeLocaleType("zz")));
        System.out.println("absent fw is null: "
                + (unknownKey.getUnicodeLocaleType("fw") == null));

        Locale emptyFw = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setUnicodeLocaleKeyword("fw", "").build();
        System.out.println("present fw empty: "
                + "".equals(
                        emptyFw.getUnicodeLocaleType("fw")));

        Locale unsupportedFw = new Locale.Builder()
                .setLanguageTag("en-US-u-fw-blorp").build();
        System.out.println("unsupported fw retained: "
                + "blorp".equals(
                        unsupportedFw.getUnicodeLocaleType("fw")));

        System.out.println("valid fw selected: "
                + chooseWeekLocale(
                        "en-US-u-fw-mon", Locale.US)
                        .toLanguageTag());
        System.out.println("unsupported fw fallback: "
                + chooseWeekLocale(
                        "en-US-u-fw-blorp", Locale.US)
                        .toLanguageTag());
        System.out.println("malformed fw fallback: "
                + chooseWeekLocale(
                        "en-US-u-fw-!", Locale.US)
                        .toLanguageTag());

        try {
            new Locale.Builder()
                    .setUnicodeLocaleKeyword("f", "mon");
        } catch (IllformedLocaleException ex) {
            System.out.println(
                    "bad key: IllformedLocaleException");
        }

        try {
            new Locale.Builder()
                    .setLanguageTag("en-US-u-fw-!");
        } catch (IllformedLocaleException ex) {
            System.out.println(
                    "bad tag: IllformedLocaleException");
        }

        System.out.println("lenient parser accepted prefix: "
                + Locale.forLanguageTag("en-US-u-fw-!")
                        .toLanguageTag());

        try {
            unknownKey.getUnicodeLocaleType("f");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "bad lookup key: IllegalArgumentException");
        }

        System.out.println("recognized code JPY: "
                + chooseCurrency(
                        "jpy", Currency.getInstance("USD"))
                        .getCurrencyCode());
        System.out.println("unknown code falls back: "
                + chooseCurrency(
                        "ZZZ", Currency.getInstance("USD"))
                        .getCurrencyCode());
        System.out.println("null code falls back: "
                + chooseCurrency(
                        null, Currency.getInstance("USD"))
                        .getCurrencyCode());

        Locale unknownCurrency = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setUnicodeLocaleKeyword("cu", "zzzz").build();
        System.out.println("unknown cu retained: "
                + "zzzz".equals(
                        unknownCurrency.getUnicodeLocaleType("cu")));
    }
}
```

### 10.2. Compile and Run

```bash
javac LocaleUnsupportedValuesLab.java
java LocaleUnsupportedValuesLab
```

### 10.3. Exact Stdout (18 Lines)

```text
normalized cu: jpy
cu currency code: JPY
fw MONDAY: true
unknown key retained: true
absent fw is null: true
present fw empty: true
unsupported fw retained: true
valid fw selected: en-US-u-fw-mon
unsupported fw fallback: en-US
malformed fw fallback: en-US
bad key: IllformedLocaleException
bad tag: IllformedLocaleException
lenient parser accepted prefix: en-US-u-fw
bad lookup key: IllegalArgumentException
recognized code JPY: JPY
unknown code falls back: USD
null code falls back: USD
unknown cu retained: true
```

These lines avoid printing full CLDR-formatted strings, making them more stable than asserting currency symbols, weekday names, or time-zone names across JDKs. `USD`/`JPY` are well-known `Currency` codes; falling back to USD is an **illustrative policy** of the application.

### 10.4. Meaning of Each Output Group

1. **`normalized cu: jpy`:** Builder normalizes the type to lowercase. **`cu currency code: JPY`:** `Currency.getInstance(locale)` applies a valid `cu` extension in the example.
2. **`fw MONDAY: true`:** `WeekFields.of(locale)` honors `fw-mon`, verifying the behavior of a specific service rather than just checking whether the tag contains `"mon"`.
3. **`unknown key retained: true`:** Locale preserves the syntactically valid keyword `zz=alpha`; this is not confirmation that any JDK API supports `zz`.
4. **`absent fw is null: true`** vs. **`present fw empty: true`:** distinguishes an absent keyword from a keyword with an empty type.
5. **`unsupported fw retained: true`:** type `blorp` is preserved even though it is not an allowed day in the policy.
6. **`valid fw selected: en-US-u-fw-mon`:** the helper preserves the locale when the type is valid.
7. **`unsupported fw fallback: en-US`** and **`malformed fw fallback: en-US`:** the helper enforces a clear fallback policy for unsupported types and malformed tags. This is **not** default behavior enforced by `Locale.Builder`.
8. **`bad key` and `bad tag`:** Builder throws `IllformedLocaleException` on invalid syntax.
9. **`lenient parser accepted prefix: en-US-u-fw`:** `forLanguageTag` keeps only the valid prefix per contract without throwing. Never use it to prove an entire input is valid.
10. **`bad lookup key: IllegalArgumentException`:** `getUnicodeLocaleType("f")` has a structurally invalid key.
11. **`recognized code JPY: JPY`:** the helper accepts a supported currency code.
12. **`unknown code falls back: USD`, `null code falls back: USD`:** the fallback choice is **defined by the helper itself**, not by `Currency.getInstance("ZZZ")` defaulting to USD.
13. **`unknown cu retained: true`:** a structurally valid type like `zzzz` can still be stored in a locale; do not confuse storage with a validated currency choice.

## 11. Designing Application APIs That Must Handle Unsupported Values

### 11.1. Choose an Explicit Output Contract

An API accepting i18n configuration might return:

```text
Requested: en-US-u-fw-blorp
Status: UNSUPPORTED_VALUE
Effective: en-US
Reason: fw=blorp is not an allowed week-start type
Policy: FALLBACK_TO_CONFIGURED_LOCALE
```

This is an **illustrative business message**, not text produced automatically by the Java JDK. With a REJECT policy, it can return a configuration error instead of an effective locale.

If the application persists user preferences, store the **raw requested tag** and **effective resolved settings** separately to aid debugging, allow re-evaluation after runtime upgrades, and avoid mistaking an ignored preference for an applied one.

### 11.2. Do Not Apply the Same Fallback to Every API

| Context | Suggested Policy | Why |
| --- | --- | --- |
| Currency used for pricing, payments, accounting | **REJECT** unrecognized codes or codes outside the product allowlist | Falling back to USD/JPY must never alter the meaning of an amount |
| Currency symbol for preview display | FALLBACK with annotation, only if business permits | Display only; original currency must still be known |
| First day of week in calendar UI | FALLBACK to configured locale or REJECT depending on product | Strange values like `blorp` have no usable meaning |
| Business time zone for appointments | **REJECT** invalid IDs, or ask user to re-select | Wrong hours cause real-world harm; validate `ZoneId` |
| Number/date formatting for non-critical content | BEST_EFFORT allowed if documented | Locale providers have candidate fallback mechanisms |
| Unknown extension key like `zz` | Ignore/REJECT per application API contract | Services have no obligation to interpret every key |

Do not "return `Locale.ROOT` by default" if that is not an appropriate fallback, because `ROOT` is a neutral locale that may not reflect the user's language. Fallbacks should be **configured or approved selections**, not a global JVM variable that can shift unexpectedly.

### 11.3. Separate Locale Validation from Currency Validation

```java
Locale request = new Locale.Builder()
        .setLanguageTag(requestedTag)
        .build();

Currency moneyCurrency =
        Currency.getInstance(requestedCurrencyCode);
```

These two illustrative lines sit inside a method with declared inputs and exception handling. The first validates **tag syntax**; the second validates a **JVM-supported currency code**. When currency affects business logic, design the currency source of truth separately instead of looking only at `Locale.getUnicodeLocaleType("cu")`.

### 11.4. When Reporting Errors Instead of Falling Back, Use Exceptions at the Right Layer

You can map:
- `IllformedLocaleException` → "malformed language tag/key/type."
- `IllegalArgumentException` from `Currency.getInstance(String)` → "unsupported currency code."
- `null` from `Currency.getInstance(Locale)` → "region has no currency in current data"; this is not an exception.
- Absent keyword in `getUnicodeLocaleType` → "not requested" if optional.
- Keyword with unfamiliar type → "unsupported by application" if outside the allowlist.
- `DateTimeException` from `ZoneId.of` → "unrecognized time-zone ID."
- Service falls back when a mandatory preference cannot be satisfied → "preference cannot be honored" per app contract; **do not** treat as silent success.

Never catch `RuntimeException` broadly and always return a default locale, as that hides programming bugs and makes services silently return wrong data without traceability.

## 12. Testing Supported and Unsupported Behavior

### 12.1. Syntax Tests

- Input `en-US-u-fw-mon` → `new Locale.Builder().setLanguageTag(...)` does not throw.
- Input `en-US-u-fw-!` → `IllformedLocaleException`.
- Call `setUnicodeLocaleKeyword("f","mon")` → `IllformedLocaleException` due to short key.
- Call `getUnicodeLocaleType("f")` → `IllegalArgumentException` due to invalid lookup key syntax.
- `forLanguageTag` with malformed input means only **lenient parser**; test it separately.

### 12.2. Semantic Value Tests

- `fw=mon` is inside the seven-day allowlist.
- `fw=blorp` is syntactically valid, yet the app must reject/fall back.
- `fw=""` and `fw=null` have distinct meanings; never conflate absent with empty type.
- `cu=jpy` is a type services can understand; `cu=zzzz` is only well-formed and must not be recognized as a valid product currency.
- For `rg`/`tz`, verify against registry/data as required rather than just `startsWith("u-rg-")`.

### 12.3. Per-Service Contract Tests

- For `Currency.getInstance("JPY")`, check `getCurrencyCode().equals("JPY")`.
- For an unsupported code like `"ZZZ"`, expect `IllegalArgumentException` on the String overload.
- For `WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon"))`, check `getFirstDayOfWeek()==MONDAY`.
- For rare locales or missing locale data, do not hardcode a CLDR-dependent month/day string or grouping pattern.
- For user-supplied time zones, test `ZoneId.of` and actual formatter behavior rather than inferring from `tz` presence alone.

### 12.4. Application-Defined Fallback Tests

Test `chooseWeekLocale` passing `Locale.US` as fallback:
- Known `en-US-u-fw-mon` → keeps the tag.
- Unsupported `en-US-u-fw-blorp` → returns `en-US`.
- Malformed `en-US-u-fw-!` → returns `en-US`.

Test `chooseCurrency`:
- `"jpy"` → `JPY`.
- `"ZZZ"` → USD fallback.
- `null` → USD fallback.

These tests are independent of guessing whether the current JDK happens to ignore a given type. **They test application policy**, rather than trying to force JDK internals to match test expectations.

### 12.5. Integration Tests Across Runtimes

For global applications, maintain a matrix of runtimes/JDK distributions/CLDR datasets matching the environments your product commits to. Elements prone to differ include:
- Region names, currency formatting, month/day names.
- Results with rare locales/providers.
- Mappings from Unicode `tz` types to zone data.
- New Unicode/CLDR types updated across JDK versions.
- JDK runtime images trimmed of locale data modules via `jlink`.

Do not turn legitimate localization data differences into unit-test failures asserting "all JDKs must print the exact same formatted string." Unit tests should lock down **contracts and policies**; integration tests verify **locale data on specific runtimes**.

## 13. Common Mistakes and How to Fix Them

| Common Mistake | Consequence | Fix |
| --- | --- | --- |
| `Locale.Builder.build()` succeeded, so treating any `fw/tz/cu` as effective | Type may only be well-formed | Check semantic allowlist and service contract |
| Assuming `Locale.forLanguageTag` always rejects malformed syntax | It can discard the invalid part and everything after it | Use `Builder.setLanguageTag` when strict validation is required |
| Expecting `setUnicodeLocaleKeyword("fw","blorp")` to throw | `blorp` matches Unicode type syntax | Validate the seven valid types at the application layer |
| Treating `getUnicodeLocaleType("fw")==null` the same as empty type | Absent and empty type differ | Check `null` and `""` separately |
| Thinking `getUnicodeLocaleType("zz")` returning a type means providers support `zz` | `Locale` can store keys with no handling service | Check service docs and registries |
| Thinking `getAvailableLocales` lists every supported Unicode key/type | It mainly lists data locales, not all keyword combinations | Verify service-specific support |
| Catching `IOException` for `Currency.getInstance("ZZZ")` | The error is `IllegalArgumentException`, not I/O | Catch the right exception per domain policy |
| Calling `Currency.getInstance(Locale)` and always dereferencing | Can return `null` for territories without a currency | Handle `null` per API contract |
| Silently turning unknown currencies into USD in monetary calculations | Corrupts monetary meaning, risking financial bugs | Reject or apply an approved business rule |
| Using `Locale.getCountry()` to conclude `rg` had no effect | `rg` can affect service data without altering the country field | Test the Locale-accepting API and actual effect |
| Passing `America/New_York` as a `tz` type without mapping codes | Unicode `tz` type does not match IANA Zone IDs | Use proper mapping/registry; `ZoneId.of` for IANA IDs |
| Using `DateTimeFormatter.withLocale` instead of `localizedBy` expecting `tz` zone selection | The two APIs have different contracts | Use `localizedBy` to process extensions, or `withZone` with an explicit `ZoneId` |
| Setting `Locale.setDefault` on every HTTP request | Mutates shared JVM state, risking race conditions | Pass a per-request locale |
| Comparing exact formatted outputs across all JDKs | CLDR/provider data can change | Test contract behavior + integration on target JDKs |
| Catching `RuntimeException` and silently falling back | Masks programming and configuration bugs | Catch documented exceptions and log reasons |
| Returning a fallback without recording the requested input | Impossible to trace ignored preferences | Store requested, effective, and reason separately |

## 14. Exercises (with Answers)

### Exercise 1 — Inferring Builder Behavior

```java
Locale locale = new Locale.Builder()
        .setLanguageTag("en-US-u-fw-blorp")
        .build();
```

**Question:** Must it throw `IllformedLocaleException`?

**Answer:** No. `blorp` conforms syntactically to a type subtag. However, it is not a first-day-of-week type in `sun`...`sat`. Validate semantics at the service or application layer before using it.

### Exercise 2 — Genuine Syntax Error

What happens with `new Locale.Builder().setUnicodeLocaleKeyword("f", "mon")`?

**Answer:** Throws `IllformedLocaleException` because a Unicode locale keyword key must have two alphanumeric characters.

### Exercise 3 — Does the Parser Accept a Prefix?

Is `Locale.forLanguageTag("en-US-u-fw-!")` a strict validating API that raises an error?

**Answer:** No. The API can discard from the first malformed subtag onward and return a Locale representing the valid prefix. Use `Builder.setLanguageTag` when all malformed input must be rejected.

### Exercise 4 — Absent vs. Empty

Does `getUnicodeLocaleType("fw")` return `null` or `""` in the two cases: keyword `fw` absent, and `fw` present with no type?

**Answer:** Keyword absent → `null`; keyword present with empty type → `""`. Do not treat them identically when policy requires an explicit first day of week.

### Exercise 5 — Currency from String

Does `Currency.getInstance("ZZZ")` automatically return USD as a fallback?

**Answer:** No. For unsupported codes, the String overload throws `IllegalArgumentException`. Returning USD in the lab is defined by the `chooseCurrency` helper, not an automatic fallback of that overload.

### Exercise 6 — Currency from Locale

Does `Currency.getInstance(locale)` always return a non-null object?

**Answer:** No. The Javadoc permits returning `null` for regions without a currency; it can also throw `IllegalArgumentException` for unsupported country codes. Handle according to the specific overload.

### Exercise 7 — Locale Already Holds `cu=zzzz`

A `Locale` builds successfully with `cu=zzzz`. Does that prove `Currency.getInstance(locale)` must return a currency named `ZZZZ`?

**Answer:** No. Builder checks keyword syntax; `zzzz` does not equate to a supported ISO 4217 code. Validate the code independently and per business contract.

### Exercise 8 — First Day of Week

What is `WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon")).getFirstDayOfWeek()`?

**Answer:** `MONDAY`, per `fw` support. Do not infer from the US default and ignore the `fw` override.

### Exercise 9 — Both `fw` and `rg` Present

If both `fw` and `rg` appear, does `fw` or the newly inferred region take precedence for first day of week in `WeekFields.of(Locale)`?

**Answer:** The Javadoc specifies that `fw` overrides the default first day of week from `rg`. Other week-definition aspects still come from locale/service data.

### Exercise 10 — Time-Zone Type

Are `"usnyc"` in `u-tz-usnyc` and `"America/New_York"` in `ZoneId.of` the same code format?

**Answer:** No. One is a Unicode locale time-zone type; the other is an IANA time zone. Use the proper API/mapping for each purpose; `ZoneId.of` is not a direct validator for `tz` types.

### Exercise 11 — Fallback Strategy

A user enters `fw=blorp`. The application specifies the policy "if unsupported, use `Locale.US`." What result should be tested?

**Answer:** Test that the helper detects `blorp` is outside the seven-day set and returns `Locale.US`. Do not rely on whether the current JDK happens to ignore `blorp`.

### Exercise 12 — Currency in Checkout

A user supplies an unsupported currency during order creation. Should you silently fall back to USD like in the lab?

**Answer:** No, unless there is an explicit, approved business rule. For transactions, reject, prompt the user to re-select, or follow the actual currency of the price/order; never silently alter the meaning of a monetary amount.

### Exercise 13 — `getAvailableLocales`

`NumberFormat.getAvailableLocales()` includes `en-US`. Can you deduce that every `nu`, `rg`, and `cu` type a user attaches to `en-US` is accepted by the service?

**Answer:** No. The available locales list is not a comprehensive table of supported keywords/types. Consult the Javadoc and the specific runtime/provider.

### Exercise 14 — Portable Testing

A test requires `DateTimeFormatter.localizedBy(en-US-u-tz-...)` to print the exact same time-zone name and date style on every JDK. Is this reasonable?

**Answer:** No, because locale, zone, and CLDR data can differ across versions/providers. Test what the contract guarantees, and use integration tests on organization-supported runtimes when specific display output is required.

## 15. Pre-Production Checklist

- [ ] Clearly identify whether input is a **BCP 47 tag**, **Unicode keyword type**, **ISO 4217 currency code**, or **IANA ZoneId**; never mix code systems.
- [ ] Use `Locale.Builder.setLanguageTag` to check syntax on inputs requiring strictness.
- [ ] Do not use `Locale.forLanguageTag` as a tool to reject all malformed tags.
- [ ] Distinguish syntactically valid keys/types from types meaningful in the Unicode/CLDR registry.
- [ ] Remember Java 10/JEP 314 added `cu`, `fw`, `rg`, and `tz` to relevant services, **not every extension in every API**.
- [ ] Distinguish `null` and `""` from `getUnicodeLocaleType`.
- [ ] Read the separate contracts of `Currency.getInstance(String)` and `Currency.getInstance(Locale)`.
- [ ] Validate currency codes against ISO/runtime and business policy before applying to monetary amounts.
- [ ] For `fw`, validate values against the seven day codes if effectiveness must be guaranteed.
- [ ] For `rg` and `tz`, use proper registry/mapping data; do not treat `getCountry` or `ZoneId.of` as validators for all extensions.
- [ ] Know that `WeekFields.of` honors `fw`/`rg` per Javadoc and `fw` takes precedence when both are present.
- [ ] Use `DateTimeFormatter.localizedBy` when locale extensions genuinely need to affect chronology/decimal style/zone; do not treat `withLocale` as equivalent.
- [ ] Never call `Locale.setDefault` to serve per-request locales in a multi-user server.
- [ ] Define **REJECT/FALLBACK/BEST_EFFORT** based on functional meaning, rather than letting incidental provider behavior decide.
- [ ] Record requested, effective, and reason upon fallback for debugging/auditing.
- [ ] Write tests separating syntax, semantic value, service behavior, business policy, and portability.
- [ ] Run `LocaleUnsupportedValuesLab.java` and verify the **18 lines of stdout**.

## 16. Conclusion

When working with Locale extensions in Java 10+, **"Locale contains a Unicode extension" means only that the requested preference has been represented**, not that the value is recognized and active across every API. The right flow is: **validate syntax → validate domain-specific type → check service contract → apply intentional reject/fallback/best-effort → test on target environments**.

For JEP 314's `cu`, `fw`, `rg`, and `tz`, this distinction is especially critical. Java signals unsupported states in multiple ways: `IllformedLocaleException` for malformed tag syntax, `IllegalArgumentException` in certain lookups, `null` in certain APIs, or fallback via locale provider data. **There is no single exception/fallback rule across all extensions.** Understanding each API accurately makes internationalized applications both technically sound and safe from silently altering user intent.

## Official References

- [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): Java 10 expanded support for `cu`, `fw`, `rg`, `tz` in listed services.
- [Oracle Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): BCP 47, Unicode extensions, `getUnicodeLocaleType`, `forLanguageTag`, `getCountry`.
- [Oracle Java SE 25 — Locale.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.Builder.html): syntax and `IllformedLocaleException`, `setLanguageTag`, `setUnicodeLocaleKeyword`.
- [Oracle Java SE 25 — Currency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): both `getInstance` overloads, `cu`/`rg`, unsupported codes, and `null` results.
- [Oracle Java SE 25 — WeekFields](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html): `fw`/`rg`, precedence order, and `DayOfWeek`.
- [Oracle Java SE 25 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): `localizedBy(Locale)` (Since: 10) vs. `withLocale(Locale)`.
- [Oracle Java SE 25 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): provider data, `isSupportedLocale`, and extensions.
- [Oracle Java SE 25 — ZoneId](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html): IANA-style zone IDs and `DateTimeException`.
- [Oracle — Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): list of four Unicode extensions expanded starting in JDK 10.