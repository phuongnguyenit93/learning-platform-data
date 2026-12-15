# Java 10 — The `rg` Key for Region Override in `Locale`

## 1. Objectives

An application may need to keep a user's base language and locale information while applying **some defaults from a different region**. For example, the UI stays in English with a base `Locale` of `en-US`, while currency rules, first day of the week, or date patterns are chosen according to the United Kingdom.

Java 10, through **OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions**, added support for the Unicode locale key **`rg` (region override)** in relevant standard internationalization APIs.

Example:

```text
en-US-u-rg-gbzzzz
|____| |_________|
 base   Unicode locale extension
locale  rg: take certain defaults from region GB
```

In `en-US-u-rg-gbzzzz`, the base language `en` and base region `US` remain intact. Regional data is fetched according to GB by **APIs that support `rg`**. This is **not** a command to change `Locale.getCountry()` to `GB`.

This lesson focuses on:

1. The `-u-rg-<region>zzzz` syntax per Unicode BCP 47/LDML;
2. Two ways to create a locale using `Locale.forLanguageTag` and `Locale.Builder`;
3. Distinguishing **base region** from **region override**;
4. Which practical behaviors are affected by `rg`, especially `Currency`, `WeekFields`, and date formatting;
5. Precedence order when `cu` or `fw` is also present;
6. Validation, CLDR/providers, and important limitations;
7. Standalone runnable examples, compile commands, verified stdout, and exercises.

**Version principle:** `rg` has been supported by relevant libraries since **Java 10** and remains useful on modern JDKs. This lesson uses only still-applicable knowledge; all standalone examples were compiled with `javac --release 10`.

## 2. What Does `Locale` Represent?

`java.util.Locale` is a context for language, script, region, and internationalization preferences. A BCP 47 language tag can consist of:

```text
language[-Script][-REGION][-variants...][-u-key-type...]
```

Examples:

| Tag | Meaning |
|---|---|
| `en-US` | English, base region US |
| `en-GB` | English, base region GB |
| `vi-VN` | Vietnamese, base region VN |
| `en-US-u-rg-gbzzzz` | English/US as base; suggests using GB for supported regional defaults |
| `en-GB-u-rg-uszzzz` | English/GB as base; suggests using US for supported regional defaults |
| `en-US-u-cu-eur-fw-sun-rg-gbzzzz` | Base locale en-US; uses GB region defaults but explicitly selects EUR and Sunday |

A `Locale` **does not** verify GPS, IP address, nationality, place of residence, or the actual currency of a transaction. It is **a context for internationalized libraries to select default behaviors**.

### 2.1. Three Distinct Aspects

Consider:

```java
Locale locale = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
```

The snippet requires `import java.util.Locale` and goes inside a method.

| Question | Result | API |
|---|---|---|
| What is the base language? | `en` | `locale.getLanguage()` |
| What is the base region? | `US` | `locale.getCountry()` |
| Is the Unicode key `rg` present? | Yes | `locale.getUnicodeLocaleKeys()` |
| What is the value of `rg`? | `gbzzzz` | `locale.getUnicodeLocaleType("rg")` |
| What is the full tag? | `en-US-u-rg-gbzzzz` | `locale.toLanguageTag()` |

**Conclusion:** `Locale.getCountry()` **does not** return the overridden region. If your code needs the `rg` setting, read `getUnicodeLocaleType("rg")` or the BCP 47 tag itself. If your code needs the locale's base region, use `getCountry()`.

Do not replace `en-US-u-rg-gbzzzz` with `en-GB` merely because the two sometimes produce the same currency or first-day-of-week defaults. They differ in **base region** and can behave differently in services that do not use `rg`.

## 3. Historical Context: What Did JEP 314 Add in Java 10?

Java supported BCP 47 and Unicode locale extensions before Java 10. Keys for calendar (`ca`) and numbering system (`nu`) already had support in certain APIs in earlier JDKs.

**JEP 314, released with JDK 10**, expanded support for four keys:

| Unicode Key | Meaning | Example |
|---|---|---|
| `cu` | Currency type | `u-cu-eur` |
| `fw` | First day of week | `u-fw-mon` |
| **`rg`** | **Region override** | `u-rg-gbzzzz` |
| `tz` | Time-zone preference in supporting APIs | `u-tz-...` |

What is new is **not** the `Locale` class or `Locale.Builder` method being invented for the first time. What is new is that **relevant services actually interpret `rg`** when selecting region-based locale data.

JEP 314 lists representative APIs that use `rg`:

- `Currency.getInstance(Locale)`;
- `WeekFields.of(Locale)`;
- `Calendar.getFirstDayOfWeek()` and `getMinimalDaysInFirstWeek()` when using a locale with extensions;
- `DateFormat.get...Instance(...)` and `DateFormatSymbols.getInstance(Locale)`;
- `NumberFormat.get...Instance(Locale)` and `DecimalFormatSymbols.getInstance(Locale)`;
- `DateTimeFormatter.localizedBy(Locale)`;
- `DateTimeFormatterBuilder.getLocalizedDateTimePattern(...)`;
- `DecimalStyle.of(Locale)`.

Do not assume that **every** API accepting a `Locale` applies `rg`. `rg` is an option **for supported locale-sensitive services**, not a command that mutates all attributes of the object.

## 4. Syntax of `rg`: Why `zzzz`?

A value for an **entire region** is commonly represented as:

```text
<region-code>zzzz
```

Examples:

```text
gbzzzz = GB + zzzz
uszzzz = US + zzzz
```

Unicode CLDR/LDML defines `rg` using an appropriate region/subdivision identifier. When requesting a whole country or territory at the region level, the `zzzz` suffix is typically used to denote **the entire region**.

Tag structure:

```text
en-US-u-rg-gbzzzz
en-US  : base language and region
-u-    : singleton opening the Unicode locale extension
rg     : region override key
gbzzzz : type of the rg key, region GB at whole-region scope
```

**Do not write `rg-gb`** and expect every library to recognize it as a whole-GB override request. The `rg-gbzzzz` form is the standard convention. `zzzz` is not a time zone, not a language code, and not an arbitrary decorative string.

### 4.1. Is It Case-Sensitive?

BCP 47 tags are case-insensitive in the relevant subtags. `Locale` normalizes extension keys and types to lowercase:

```java
Locale loc = Locale.forLanguageTag("en-US-u-rg-GBZZZZ");
System.out.println(loc.getUnicodeLocaleType("rg"));
// gbzzzz
```

This snippet requires importing `Locale`. When storing configuration, use the canonical tag returned by `toLanguageTag()` to reduce string-handling bugs.

### 4.2. Three-Digit Regions and Semantic Validity

Unicode/IETF also has numeric region subtags. However, **a syntactically well-formed string does not guarantee a valid region code or available provider data**.

- Validate syntax first;
- Verify the region code belongs to the set supported by the standard/application;
- Do not treat every two-letter or three-digit string as a valid region;
- Distinguish regular regions from macroregions, special-use codes, or unsupported regions;
- When a product serves only a specific list of regions, use a business allowlist.

`Locale.Builder` enforces certain **syntactic** bounds; it is not a full validator of geographical validity under CLDR or business constraints.

## 5. Two Ways to Create a Locale with Region Override

### 5.1. Using `Locale.forLanguageTag`

```java
Locale base = Locale.forLanguageTag("en-US");

Locale withUkRegionalDefaults =
        Locale.forLanguageTag("en-US-u-rg-gbzzzz");
```

This snippet goes inside a method and requires `import java.util.Locale`.

- `base`: US defaults.
- `withUkRegionalDefaults`: still `en-US`, but adds type `rg-gbzzzz` so supporting APIs fetch GB regional rules.

### 5.2. Using `Locale.Builder.setUnicodeLocaleKeyword`

```java
Locale withUkRegionalDefaults = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .build();
```

`Locale.Builder` and `setUnicodeLocaleKeyword` existed previously, but Java 10 added `rg` support in the APIs listed by JEP 314.

Benefits of Builder:
- Configures language, region, and extensions field by field;
- Easily combines with other preferences;
- Avoids concatenating a BCP 47 tag with unvalidated string operations;
- Can use `setLocale(existingLocale)` to inherit a base locale before adding `rg`.

### 5.3. Reading Metadata After Creation

```java
System.out.println(withUkRegionalDefaults.toLanguageTag());
// en-US-u-rg-gbzzzz

System.out.println(withUkRegionalDefaults.getLanguage());
// en

System.out.println(withUkRegionalDefaults.getCountry());
// US

System.out.println(
        withUkRegionalDefaults.getUnicodeLocaleType("rg"));
// gbzzzz
```

This snippet runs inside a method where the variable is declared. These results can be checked **directly**, without depending on whether CLDR picks a particular currency symbol or date pattern.

## 6. Runnable Program 1: US Base Locale, GB Regional Defaults

Save the file **`RegionOverrideDemo.java`**:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class RegionOverrideDemo {
    public static void main(String[] args) {
        Locale us = Locale.forLanguageTag("en-US");
        Locale usWithUkRegionRules =
                Locale.forLanguageTag("en-US-u-rg-gbzzzz");

        Locale viaBuilder = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("rg", "gbzzzz")
                .build();

        System.out.println("tag="
                + usWithUkRegionRules.toLanguageTag());
        System.out.println("language="
                + usWithUkRegionRules.getLanguage());
        System.out.println("baseCountry="
                + usWithUkRegionRules.getCountry());
        System.out.println("rgType="
                + usWithUkRegionRules.getUnicodeLocaleType("rg"));
        System.out.println("builderEquivalent="
                + viaBuilder.equals(usWithUkRegionRules));

        System.out.println("usCurrency="
                + Currency.getInstance(us).getCurrencyCode());
        System.out.println("overriddenCurrency="
                + Currency.getInstance(usWithUkRegionRules)
                        .getCurrencyCode());

        System.out.println("usFirstDay="
                + WeekFields.of(us).getFirstDayOfWeek());
        System.out.println("overriddenFirstDay="
                + WeekFields.of(usWithUkRegionRules)
                        .getFirstDayOfWeek());

        LocalDate day = LocalDate.of(2024, 12, 5);
        String usShortDate =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                        .localizedBy(us).format(day);
        String overriddenShortDate =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                        .localizedBy(usWithUkRegionRules).format(day);

        System.out.println("datePatternDiffers="
                + !usShortDate.equals(overriddenShortDate));
    }
}
```

Commands:

```bash
javac --release 10 RegionOverrideDemo.java
java RegionOverrideDemo
```

**Verified stdout on a modern JDK with complete US/GB locale data:**

```text
tag=en-US-u-rg-gbzzzz
language=en
baseCountry=US
rgType=gbzzzz
builderEquivalent=true
usCurrency=USD
overriddenCurrency=GBP
usFirstDay=SUNDAY
overriddenFirstDay=MONDAY
datePatternDiffers=true
```

Line-by-line explanation:

1. `tag=en-US-u-rg-gbzzzz`: the region override is stored in the tag.
2. `language=en` and `baseCountry=US`: **the base Locale is unchanged**.
3. `rgType=gbzzzz`: inspects the Unicode keyword directly.
4. `builderEquivalent=true`: both ways of creating the Locale produce structurally equal objects.
5. `usCurrency=USD` vs. `overriddenCurrency=GBP`: `Currency.getInstance(locale)` applies `rg` when fetching the default currency.
6. `WeekFields` for US starts on Sunday, while GB starts on Monday in the tested dataset.
7. `DateTimeFormatter.localizedBy(locale)` uses the corresponding regional data so the date pattern can differ. The example avoids hardcoding exact date strings because local patterns can be updated.

**Note:** the date check only prints `datePatternDiffers=true` for the tested data/runtime; it **does not** claim that every character of a date pattern will never change across CLDR versions. To assert exact formats under a product contract, fix the pattern or export format.

## 7. Why Does `rg` Affect `Currency`, `WeekFields`, and Date Formatting?

Several locale rules are stored **primarily by region** rather than by language. For example:
- A region's default currency unit;
- First day of week and minimal days in the first week of the year;
- Certain date/time patterns and symbols;
- Other defaults placed within `rg` scope by CLDR.

JEP 314 extended the relevant Java APIs so they consider `rg`.

| Group | Commonly Used APIs | What `rg` Affects |
|---|---|---|
| Default currency | `Currency.getInstance(Locale)` | Region used to determine currency code |
| Currency/number formatting | `NumberFormat.getCurrencyInstance(Locale)`, `DecimalFormatSymbols.getInstance(Locale)` | Certain regional formatting data/symbols |
| Weeks | `WeekFields.of(Locale)` | First day of week, minimal days in first week |
| Calendar | `Calendar.getInstance(Locale)` and week-rule getters | Certain regional rules |
| Localized date/time | `DateFormat`, `DateTimeFormatter.localizedBy(Locale)` | Certain locale-specific formatting patterns |
| Number/date symbols | `DecimalStyle.of(Locale)`, `DateFormatSymbols` | Supported locale-sensitive values |

**Limitation:** the table describes **the data areas supported by the JDK**, not "every behavior of every formatter is dictated by `rg`." A class or provider may ignore extensions it does not support.

### 7.1. Default Currency Differs from Transaction Currency

If an actual transaction is **100 USD**, creating:

```java
var style = java.text.NumberFormat.getCurrencyInstance(
        Locale.forLanguageTag("en-US-u-rg-gbzzzz"));
String display = style.format(100);
```

**does not** convert 100 USD to 100 GBP at an exchange rate. The formatter only applies the locale's formatting conventions and default currency; it is **not a currency conversion service**.

In financial logic, store the **actual amount and ISO currency code** separately, format using the actual currency, and convert only when an approved exchange rate and business rule apply. Region override does not replace that information.

### 7.2. Week Rules Differ from Actual Instants

`WeekFields.of(locale).getFirstDayOfWeek()` returns information about **calendar week rules**, without altering the actual date of an `Instant`. If another region uses Monday instead of Sunday, week-number grouping or calendar display can change; the underlying timestamp data is untouched.

### 7.3. DateTimeFormatter and Locale Data

Example Java snippet inside a method:

```java
Locale us = Locale.forLanguageTag("en-US");
Locale ukRules = Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

var date = java.time.LocalDate.of(2024, 12, 5);

String usDate =
        java.time.format.DateTimeFormatter
                .ofLocalizedDate(java.time.format.FormatStyle.SHORT)
                .localizedBy(us).format(date);

String ukRuleDate =
        java.time.format.DateTimeFormatter
                .ofLocalizedDate(java.time.format.FormatStyle.SHORT)
                .localizedBy(ukRules).format(date);
```

`rg` can affect the chosen pattern. However, do not hardcode assertions against the full `usDate`/`ukRuleDate` strings across different JDKs if CLDR patterns may update. When output must be stable for JSON/CSV/protocols, use an application-defined canonical format rather than a default localized pattern.

## 8. Precedence Order: `cu` and `fw` Can Override Defaults from `rg`

A user may want:

- Base language/region **en-US**;
- **GB** regional defaults;
- Currency **EUR** even though GB's default is GBP;
- First day of week **Sunday** even though GB's default is Monday.

BCP 47 tag:

```text
en-US-u-cu-eur-fw-sun-rg-gbzzzz
```

Here:
- `rg-gbzzzz` chooses GB as the default source for relevant regional data;
- `cu-eur` is an **explicit currency preference**, taking precedence over the default inferred from `rg` in APIs supporting `cu`;
- `fw-sun` is an **explicit first-day-of-week preference**, taking precedence over GB's regional default in APIs supporting `fw`;
- `en-US` remains the base locale.

The principle is not "`rg` always beats every other key," but rather: **`rg` supplies region-based defaults; specialized explicit preferences can take precedence over those defaults**. Check the Javadoc for each API when combining other Unicode keys.

## 9. Runnable Program 2: Combining `rg`, `cu`, and `fw`

Save the file **`RegionOverridePriorityDemo.java`**:

```java
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class RegionOverridePriorityDemo {
    public static void main(String[] args) {
        Locale base =
                Locale.forLanguageTag("en-US-u-rg-gbzzzz");

        Locale explicit =
                Locale.forLanguageTag(
                    "en-US-u-cu-eur-fw-sun-rg-gbzzzz");

        System.out.println("baseCurrency="
                + Currency.getInstance(base).getCurrencyCode());
        System.out.println("baseWeekStart="
                + WeekFields.of(base).getFirstDayOfWeek());

        System.out.println("explicitTag=" + explicit.toLanguageTag());
        System.out.println("explicitCountry=" + explicit.getCountry());
        System.out.println("explicitRegion="
                + explicit.getUnicodeLocaleType("rg"));

        System.out.println("explicitCurrency="
                + Currency.getInstance(explicit).getCurrencyCode());
        System.out.println("explicitWeekStart="
                + WeekFields.of(explicit).getFirstDayOfWeek());
    }
}
```

```bash
javac --release 10 RegionOverridePriorityDemo.java
java RegionOverridePriorityDemo
```

**Tested stdout:**

```text
baseCurrency=GBP
baseWeekStart=MONDAY
explicitTag=en-US-u-cu-eur-fw-sun-rg-gbzzzz
explicitCountry=US
explicitRegion=gbzzzz
explicitCurrency=EUR
explicitWeekStart=SUNDAY
```

Explanation:

1. Setting only `rg-gbzzzz`: the example uses GBP and Monday from region GB.
2. Adding `cu-eur`: `Currency.getInstance(explicit)` resolves to EUR.
3. Adding `fw-sun`: `WeekFields.of(explicit)` uses Sunday.
4. Even with three Unicode keys, `getCountry()` remains `US`; custom preferences do not alter the base region.
5. `toLanguageTag()` normalizes the representation of keys in the extension; this tag can be used for i18n configurations where both sides agree on the syntax.

**Do not misuse:** if an order's currency is JPY, do not change it to EUR simply because the locale has `cu-eur`. Domain currency must still come from transaction data.

## 10. Building Region Overrides Dynamically from Configuration

If configuration supplies `"GB"` or `"US"`, you can write a helper to attach the `zzzz` suffix properly and avoid unchecked string concatenation.

```java
static Locale withRegionOverride(Locale base, String region) {
    if (region == null
            || !java.util.regex.Pattern.matches(
                "(?:[A-Za-z]{2}|[0-9]{3})", region)) {
        throw new IllegalArgumentException("region syntax");
    }

    String type = region.toLowerCase(Locale.ROOT) + "zzzz";
    return new Locale.Builder()
            .setLocale(base)
            .setUnicodeLocaleKeyword("rg", type)
            .build();
}
```

This is an illustrative method inside a class, requiring `import Locale`. `Locale.ROOT` ensures ASCII region codes are processed independently of language and default locale.

**Validation limitation:** the regex above only verifies the length/shape of a region code; it **does not** verify that the code is registered in BCP 47/CLDR, that the region has data, or that the application permits that region configuration. In production, add semantic validation and an appropriate allowlist.

`Locale.Builder` may throw `IllformedLocaleException` for invalid syntax; at the same time, there are syntactically valid strings that do not signify a supported region. Therefore, **a successful build is not proof that `rg` will be applied by every service**.

## 11. Runnable Program 3: Building `rg` and Validating

Save the file **`RegionOverrideValidationDemo.java`**:

```java
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;
import java.util.regex.Pattern;

public class RegionOverrideValidationDemo {

    static Locale withRegionOverride(Locale base, String region) {
        if (region == null
                || !Pattern.matches(
                    "(?:[A-Za-z]{2}|[0-9]{3})", region)) {
            throw new IllegalArgumentException("region syntax");
        }

        String type = region.toLowerCase(Locale.ROOT) + "zzzz";
        return new Locale.Builder()
                .setLocale(base)
                .setUnicodeLocaleKeyword("rg", type)
                .build();
    }

    public static void main(String[] args) {
        Locale locale = withRegionOverride(Locale.US, "GB");

        System.out.println("overrideTag=" + locale.toLanguageTag());
        System.out.println("baseStillUS="
                + locale.getCountry().equals("US"));
        System.out.println("overrideIsGB="
                + locale.getUnicodeLocaleType("rg").equals("gbzzzz"));
        System.out.println("currencyIsGBP="
                + Currency.getInstance(locale).getCurrencyCode()
                        .equals("GBP"));
        System.out.println("firstDayIsMonday="
                + WeekFields.of(locale).getFirstDayOfWeek()
                        .toString().equals("MONDAY"));

        try {
            withRegionOverride(Locale.US, "G");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidSyntaxRejected=true");
        }
    }
}
```

```bash
javac --release 10 RegionOverrideValidationDemo.java
java RegionOverrideValidationDemo
```

**Tested stdout:**

```text
overrideTag=en-US-u-rg-gbzzzz
baseStillUS=true
overrideIsGB=true
currencyIsGBP=true
firstDayIsMonday=true
invalidSyntaxRejected=true
```

This exemplifies three kinds of checks:

1. **Locale structure:** base country US is unchanged, and the `rg` type is stored as `gbzzzz`.
2. **Locale-sensitive behavior:** currency and first day of week follow GB region data in the tested runtime.
3. **Configuration:** a syntactically invalid region code like `"G"` is deliberately rejected at the input boundary.

Do not conclude from this program that a regex is a complete region-code validator or that every locale data provider includes every region.

## 12. `rg` Does Not Change Time Zone, User Location, or Nationality

A common misconception is "region override GB will automatically switch the JVM clock to London time." That is **incorrect**.

`rg` does not call `TimeZone.setDefault(...)` or change `ZoneId.systemDefault()`. Nor does it shift stored instants.

```java
Locale preferredFormats =
        Locale.forLanguageTag("en-US-u-rg-gbzzzz");
java.time.ZoneId londonZone =
        java.time.ZoneId.of("Europe/London");
```

This snippet goes inside a method. The two variables solve two different problems:

- `preferredFormats`: requests certain formatting defaults from region GB while keeping base locale `en-US`.
- `londonZone`: specifies time-zone rules, handling daylight-saving time (DST) when used in time calculations/display.

If the application needs to display an `Instant` in London time, it must use `ZoneId`/`ZonedDateTime` or a time API with explicit zone support. Java 10 also supports the Unicode `tz` key in **certain APIs** via JEP 314, but `tz` **is not `rg`**.

Do not use `rg` to:
- Verify which region a user lives in;
- Check transaction permissions based on legal jurisdiction;
- Convert currency exchange rates;
- Determine GPS, IP, time zone, or tax conditions;
- Replace the base `ResourceBundle` locale in all cases;
- Mutate the entire JVM by calling `Locale.setDefault(...)`.

**Good design:** pass an explicit `Locale` to the specific formatter/service that needs it. Do not change the process-wide default locale just so one screen uses different regional rules, as that easily affects other threads.

## 13. CLDR, Locale Data Providers, and Stability

Region-specific defaults come from locale data, typically via CLDR. Java provides locale data provider mechanisms; when packaging a custom runtime with `jlink`, regional data can even be stripped out depending on modules and flags.

Things that can vary across environments:

- JDK/CLDR version;
- Short or long date patterns;
- Currency symbols, whitespace characters, number separators;
- Default week data/specific regions;
- Regions actually supported by providers;
- Interactions among multiple Unicode extension keywords.

**JEP 314 defines the APIs with expanded support**, but does not force future JDK releases to forever keep the exact same formatting dataset for every country.

### 13.1. What Is Stable to Test?

Prefer checking:

```java
Locale loc = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

boolean keepsBaseCountry = "US".equals(loc.getCountry());
boolean storesRegionOverride =
        "gbzzzz".equals(loc.getUnicodeLocaleType("rg"));
boolean setsCurrency =
        "GBP".equals(java.util.Currency.getInstance(loc)
                .getCurrencyCode());
```

This snippet runs inside a method importing `Locale`. The first two conditions test **Locale structure**, independent of CLDR version. The last condition checks **US/GB locale data supported by the runtime**, which must run in an environment that includes the corresponding data.

When exact character-by-character comparison of currency or date strings is required, pin the JDK/provider or the formatter pattern per product contract. Do not hardcode tests against every `NumberFormat.getCurrencyInstance(...)` output across all JDKs if symbols and spacing can update.

### 13.2. Machine Data-Exchange Formats Differ from UI Formats

`rg` is useful for **user interfaces**, whereas an API/CSV/JSON needing stable data should generally use:

- ISO 8601 for protocol date/time;
- `Instant` and appropriate zone information if needed;
- ISO 4217 currency code + separate amount;
- Canonically formatted numbers;
- Explicit standards agreed upon by the sending/receiving systems.

Do not take a Locale-dependent currency/date string and use it as a data key, request signature, or sole accounting representation.

## 14. Common Mistakes and How to Fix Them

| Misconception | Correct Understanding |
|---|---|
| “`rg` changes `getCountry()` from US to GB.” | `getCountry()` always returns the **base** region. |
| “`en-US-u-rg-gbzzzz` is identical to `en-GB`.” | They differ in base information, and services not supporting `rg` may handle them differently. |
| “`rg-gb` is the standard syntax to override all of GB.” | Use `rg-gbzzzz` for whole-region scope. |
| “Builder accepting a two-letter code means it is definitely a valid region.” | Syntax checking does not replace checking recognized values. |
| “`rg` can change language `en` into another language.” | No: it does not change the language subtag. |
| “All APIs taking `Locale` automatically support `rg`.” | Only services that implement support for it do. |
| “`rg` overrides explicit preferences `cu-eur` and `fw-sun`.” | Explicit specialized preferences can take precedence in supporting APIs. |
| “`rg-gbzzzz` automatically sets `ZoneId.systemDefault()` to London.” | No. Time zone is handled separately. |
| “Currency formatter can convert real USD to GBP at an exchange rate.” | No. That is presentation formatting, not currency exchange. |
| “`Locale.Builder` is a new class in Java 10.” | Builder existed earlier; what is new is expanded extension support in relevant services. |
| “Date/currency formats from CLDR never change.” | Locale data can change across JDKs/providers. |
| “A Locale with region GB confirms the user is physically in GB.” | Locale is a preference, not reliable location data. |

## 15. Code Review Guidelines

- [ ] Are base region and `rg` clearly distinguished?
- [ ] Does the `rg` value match `<region>zzzz` syntax?
- [ ] Is the region code validated semantically / against an allowlist, not just regex?
- [ ] Are base language and base region preserved when you only want to change region-specific defaults?
- [ ] Does the called class/API fall within the group that supports `rg`?
- [ ] Do tests use `getUnicodeLocaleType("rg")` to verify the extension?
- [ ] Are explicit `cu` and `fw` preferences handled with the proper precedence?
- [ ] Is an explicit `Locale` passed instead of mutating the JVM-wide default?
- [ ] Is `rg` kept distinct from time zones and actual transaction currencies?
- [ ] Are formatted strings hardcoded to a specific CLDR version without controlling the runtime?
- [ ] For machine-to-machine communication, are canonical formats used instead of locale-dependent display formats?
- [ ] Does the runtime include the needed locale data (when using custom JDK images)?

Good review comment:

> “The requirement is to keep en-US as the base locale while using GB date/currency rules. `Locale.forLanguageTag("en-GB")` would change the base region. Use `en-US-u-rg-gbzzzz`; check that `getCountry()` stays US and `Currency`/`WeekFields` receive GB regional data.”

Incorrect review comment:

> “When `rg-gbzzzz` is set, automatically convert all customer USD amounts to GBP.”

Region override does not determine exchange rates or transaction currency.

## 16. Self-Check Questions

**Question 1.** What does `rg` mean?

**Answer:** Region override in the Unicode locale extension; certain region-based default values are drawn from another region.

**Question 2.** What does `Locale.forLanguageTag("en-US-u-rg-gbzzzz").getCountry()` return?

**Answer:** `US`.

**Question 3.** What is `getUnicodeLocaleType("rg")` in that example?

**Answer:** `gbzzzz`.

**Question 4.** Why does `rg` have the `zzzz` suffix?

**Answer:** It is the standard Unicode region-identifier form used to denote **the entire region** in a region override.

**Question 5.** Can `rg` be used to change language `en` to `fr`?

**Answer:** No. Language belongs to the base locale part.

**Question 6.** What currency can `Currency.getInstance(...)` return for `en-US-u-rg-gbzzzz`?

**Answer:** GBP per GB regional defaults in a runtime with appropriate locale data.

**Question 7.** How can the first day of the week change?

**Answer:** From Sunday (US) to Monday (GB) in `WeekFields.of(Locale)` with the corresponding regional data.

**Question 8.** If you add `cu-eur` to a tag that has `rg-gbzzzz`, what is the currency from `Currency.getInstance`?

**Answer:** EUR per the explicit currency preference in supporting APIs.

**Question 9.** If you add `fw-sun`, must the first day of week be Monday?

**Answer:** No. `fw-sun` requests Sunday in `WeekFields`.

**Question 10.** Does `rg` change `ZoneId.systemDefault()`?

**Answer:** No; time zone is a separate setting.

**Question 11.** Does good syntax guarantee the locale provider has data for that region?

**Answer:** No. Validation and checking runtime locale data are necessary.

**Question 12.** Did `Locale.Builder.setUnicodeLocaleKeyword(...)` first appear in Java 10?

**Answer:** No. Java 10 expanded support for keys such as `rg` in relevant i18n APIs.

**Question 13.** Should you compare full currency/date formatter output byte-for-byte across all JDKs?

**Answer:** No, unless the system pins CLDR/provider data. Patterns and symbols can change.

**Question 14.** Does `rg` verify that the user lives in GB?

**Answer:** No. It is a locale preference.

**Question 15.** To test this feature properly, what kinds of checks should be used?

**Answer:** Test Locale structure (`getCountry`, `getUnicodeLocaleType`), then test supporting services (`Currency.getCurrencyCode`, `WeekFields`) in an environment with appropriate locale data.

## 17. Official Documentation

- [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): feature released in **Java 10**, including `cu`, `fw`, **`rg`**, `tz`, and related APIs.
- [Oracle Java SE 10 — Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): overview of newly supported Unicode language-tag extensions.
- [Oracle Java SE 21 — `Locale`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html): BCP 47 syntax, `getCountry`, Unicode extensions, language tags.
- [Oracle Java SE 21 — `Locale.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.Builder.html): `setUnicodeLocaleKeyword(...)`, `setLocale(...)`, syntax validation.
- [Oracle Java SE 21 — `Currency`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): default currency by locale.
- [Oracle Java SE 21 — `WeekFields`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/temporal/WeekFields.html): first day of week and first week of year.
- [Oracle Java SE 21 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html): `localizedBy(Locale)` and date/time formatting.
- [Unicode CLDR/UTS #35 — Region Override](https://www.unicode.org/reports/tr35/): `rg`, region values, and scope of region-based data.
- [Unicode CLDR BCP47 variant.xml](https://github.com/unicode-org/cldr/blob/main/common/bcp47/variant.xml): declaration of the `rg` key in CLDR.
- [RFC 5646 — BCP 47 language tags](https://www.rfc-editor.org/rfc/rfc5646): language tag structure.

**Key takeaway:** `rg` has been supported since Java 10 in the corresponding i18n services. For example, `en-US-u-rg-gbzzzz` **keeps the base locale `en-US`** while requesting **supported regional defaults** from GB. `getCountry()` remains `US`; `getUnicodeLocaleType("rg")` is `gbzzzz`. When explicit `cu` or `fw` is present, it can take precedence over defaults from `rg`. Do not use `rg` to replace time zones, convert exchange rates, verify geographic location, or produce CLDR-dependent machine exchange formats.