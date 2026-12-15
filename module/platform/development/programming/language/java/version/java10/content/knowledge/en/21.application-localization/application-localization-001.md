# `Currency.getInstance(Locale)` and the Unicode locale extension `cu` — selecting currencies in Java 10+

## 1. Problem: The user's Locale is not always the transaction currency

In internationalized applications, we often need to display monetary amounts in a language and presentation style familiar to the user, yet **the actual currency may differ from the default currency of that country**.

For example:

- A user is using English in the United States (`en-US`), but the invoice is issued in **EUR**, not USD.
- A Vietnamese interface for users in Vietnam (`vi-VN`) may need to display selling prices in **USD**.
- A booking application may display monetary amounts in **JPY** even though the interface uses US English.
- The region used to determine the currency can be specified via the Unicode locale extension `rg`; the user can still choose a different currency using `cu`.

Java provides `java.util.Currency` to represent currencies using **ISO 4217** codes such as `USD`, `EUR`, `JPY`, `VND`. When calling:

```java
Currency currency = Currency.getInstance(Locale.US);
System.out.println(currency.getCurrencyCode()); // USD
```

the API retrieves the default currency associated with the country represented by `Locale`.

Since **Java 10**, `Currency.getInstance(Locale)` handling additionally supports the **Unicode locale extension `cu` (currency type)**, allowing a currency selection request to be embedded directly in the `Locale` object:

```java
Locale locale = Locale.forLanguageTag("en-US-u-cu-eur");
Currency currency = Currency.getInstance(locale);

System.out.println(currency.getCurrencyCode()); // EUR
System.out.println(locale.getCountry());         // US
```

**Core point:** the locale still has language `en` and region `US`, but the `cu-eur` extension causes `Currency.getInstance(locale)` to select **EUR**. There is no need to change the user's country to France or Germany just to select the euro.

> **Important:** `Currency` **does not convert exchange rates** and does not convert a USD amount into EUR. It only describes/selects the currency unit. If the original value is `100 USD`, simply changing the displayed symbol to `€` without applying an exchange rate is **a business logic error**.

This lesson belongs to the **Locale in applications** topic, focusing on the differences among the **base Locale**, the **Unicode extension `cu`**, and **`Currency.getInstance(Locale)`**; it covers only APIs that remain valid in modern Java.

## 2. Learning objectives

After this lesson, you can:

1. Explain why `Currency.getInstance(Locale)` typically returns a currency by country rather than by language alone.
2. Read and construct language tags with `-u-cu-xxx`, such as `en-US-u-cu-eur`.
3. Distinguish among `Locale`, `Currency`, ISO 4217 codes, currency symbols, and monetary amounts.
4. Use `Locale.forLanguageTag(...)` and `Locale.Builder.setUnicodeLocaleKeyword("cu", ...)`.
5. Inspect `locale.getUnicodeLocaleType("cu")` and `locale.toLanguageTag()`.
6. Understand the precedence between `cu` (currency type) and `rg` (region override).
7. Compare `Currency.getInstance(Locale)` with `Currency.getInstance(String)`.
8. Use `NumberFormat.getCurrencyInstance(Locale)` to format monetary amounts and understand the role of `cu`.
9. Know the meaning of `getCurrencyCode()`, `getSymbol(Locale)`, `getDefaultFractionDigits()`, and `getNumericCodeAsString()`.
10. Handle `null`, locales without a valid country, unsupported currency codes, and territories with no currency.
11. Avoid depending on display symbols or currency data that may change across JDK/CLDR versions.
12. Design monetary data flows with `BigDecimal` and an **explicit currency code** instead of guessing from the user.

## 3. What components make up a `Locale`?

A `Locale` represents linguistic, geographic/political/cultural characteristics, and additional preferences that can affect locale-sensitive APIs.

A locale such as:

```text
en-US
│  └─ Region: United States (US)
└──── Language: English (en)
```

has two main pieces of information; they are not currency codes. In Java:

```java
Locale us = Locale.forLanguageTag("en-US");

System.out.println(us.getLanguage()); // en
System.out.println(us.getCountry());  // US
```

When neither `cu` nor `rg` is present, `Currency.getInstance(Locale)` relies primarily on the **country/region** to look up the default currency; **language** and **variant** do not determine the currency code in this method.

```java
System.out.println(Currency.getInstance(
        Locale.forLanguageTag("en-US")).getCurrencyCode()); // USD

System.out.println(Currency.getInstance(
        Locale.forLanguageTag("fr-FR")).getCurrencyCode()); // EUR
```

The two different languages are only part of the example; what changes the default currency here is **US vs. FR**, not `en` vs. `fr` by itself.

### Do not infer currency from language

English is spoken in many countries with different currencies. Therefore, `Locale.forLanguageTag("en")` has only a language, **no country**, and lacks sufficient standard region data to look up a default currency.

**Do not assume** `Currency.getInstance(Locale.ENGLISH)` will return USD. For a locale lacking a country and without an extension specifying a suitable currency, `Currency.getInstance(Locale)` may throw `IllegalArgumentException` by contract.

## 4. What does `Currency` represent?

`java.util.Currency` is a `final` class whose instances represent ISO 4217 currency codes.

Some of the information it provides:

| API | Meaning |
| --- | --- |
| `getCurrencyCode()` | ISO 4217 alphabetic currency code, e.g., `EUR` |
| `getNumericCode()` | ISO 4217 numeric currency code, as `int` |
| `getNumericCodeAsString()` | Three-digit numeric code as `String`, preserving leading zeros |
| `getSymbol(Locale)` | Display symbol in the selected locale; may vary by region/provider |
| `getDisplayName(Locale)` | Currency name for display in the selected locale |
| `getDefaultFractionDigits()` | Default number of decimal digits per currency data; may be `-1` for pseudo-currencies |
| `Currency.getInstance(String)` | Selects a currency by **explicit ISO 4217 code** |
| `Currency.getInstance(Locale)` | Selects a currency based on locale/`cu`/`rg` |

Example:

```java
Currency usd = Currency.getInstance("USD");
Currency jpy = Currency.getInstance("JPY");

System.out.println(usd.getCurrencyCode());        // USD
System.out.println(usd.getDefaultFractionDigits()); // 2
System.out.println(jpy.getDefaultFractionDigits()); // 0
```

**Do not confuse `getDefaultFractionDigits` with an absolute financial rule.** It is default metadata about ISO 4217 minor units provided by the runtime; payment processing, quoted prices, rounding limits, cash handling, or partner requirements may dictate a different precision.

`Currency` holds no monetary amount, stores no balance, and performs no exchange-rate conversion. `Currency.getSymbol(Locale)` is also **display** information, not a reliable unique identifier for a currency.

## 5. BCP 47 syntax of the Unicode extension `cu`

`Locale` supports language tags according to **BCP 47**. A Unicode extension starts with the singleton `u`, followed by **key–type** pairs. For currency:

- Key: `cu` — *currency type*.
- Type: ISO 4217 currency code usually written in lowercase in language tags, e.g., `usd`, `eur`, `jpy`.
- Full form: `<language>-<region>-u-cu-<currency>`.

Example:

```text
en-US-u-cu-eur
│  │  │ │  └── type = eur (euro currency)
│  │  │ └───── key = cu (currency)
│  │  └─────── Unicode extension singleton = u
│  └────────── country = US
└───────────── language = en
```

In Java:

```java
Locale locale = Locale.forLanguageTag("en-US-u-cu-eur");

System.out.println(locale.toLanguageTag());        // en-US-u-cu-eur
System.out.println(locale.getCountry());           // US
System.out.println(locale.getUnicodeLocaleType("cu")); // eur
System.out.println(Currency.getInstance(locale).getCurrencyCode()); // EUR
```

**Note on letter case:** language tags normalize Unicode keywords to lowercase `eur`, whereas the ISO 4217 code returned by `Currency.getInstance(locale).getCurrencyCode()` is `EUR`. These are **two representations of the same currency selection**, not two different currencies.

The `cu` extension is a **preference inside Locale**, not a mechanism to convert exchange rates or alter the meaning of a stored monetary amount.

### Why is this feature associated with Java 10?

`Currency` has existed since older Java versions, but **JEP 314 — Additional Unicode Language-Tag Extensions**, implemented in **Java 10**, added the ability for relevant Java APIs to **recognize** `cu`, `rg`, `fw`, and `tz`. In particular, `Currency.getInstance(Locale)` recognizes `cu`/`rg` from this release onward and continues to support them in current Java releases.

## 6. Creating a Locale with `cu` using `Locale.forLanguageTag`

This is a concise approach that aligns closely with BCP 47 data commonly found in configurations:

```java
var eurosInUsEnglish = Locale.forLanguageTag("en-US-u-cu-eur");
var yenInUsEnglish   = Locale.forLanguageTag("en-US-u-cu-jpy");
var dollarsInVietnam = Locale.forLanguageTag("vi-VN-u-cu-usd");

System.out.println(
        Currency.getInstance(eurosInUsEnglish).getCurrencyCode()); // EUR
System.out.println(
        Currency.getInstance(yenInUsEnglish).getCurrencyCode());   // JPY
System.out.println(
        Currency.getInstance(dollarsInVietnam).getCurrencyCode()); // USD
```

Notes:

- `en-US` does **not** turn into `de-DE` when selecting EUR.
- `vi-VN` does **not** turn into `en-US` when selecting USD.
- Language and country remain useful for display context, while the currency override is an **independent** choice.
- If the language tag input comes from a user or partner, you must verify that the `cu` type is actually a currency code supported by the application; parsing the language tag does not automatically guarantee that the code is accepted by business rules.

### Do not use `-x-...` in place of `-u-cu-...`

BCP 47 distinguishes the standard `u` extension from the *private-use* `x` extension. The tag `en-US-x-cu-eur` is not equivalent to `en-US-u-cu-eur`; applications should not expect `Currency.getInstance` to interpret a currency from an arbitrary `x` extension.

## 7. Creating a Locale with `Locale.Builder`

When building a Locale from separate fields, `Locale.Builder` avoids manual BCP 47 string concatenation:

```java
Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("cu", "eur")
        .build();

System.out.println(locale.toLanguageTag()); // en-US-u-cu-eur
System.out.println(Currency.getInstance(locale).getCurrencyCode()); // EUR
```

`setUnicodeLocaleKeyword` takes two arguments:

- `"cu"` is the **Unicode key**.
- `"eur"` is the selected **type**.

The builder checks key/type syntax according to Locale rules and may throw `IllformedLocaleException` when a component is malformed. **Valid syntax does not mean the currency code is supported**: a three-letter type absent from the Currency data can still pass `Locale.Builder`'s structural checks. If you accept a user-supplied currency code, validate it separately.

### Changing or removing an override in the Builder

```java
Locale withEuro = new Locale.Builder()
        .setLocale(Locale.US)
        .setUnicodeLocaleKeyword("cu", "eur")
        .build();

Locale withoutOverride = new Locale.Builder()
        .setLocale(withEuro)
        .setUnicodeLocaleKeyword("cu", null)
        .build();

System.out.println(Currency.getInstance(withEuro).getCurrencyCode()); // EUR
System.out.println(Currency.getInstance(withoutOverride).getCurrencyCode()); // USD
```

Per `Locale.Builder`, a `null` type **removes the corresponding keyword**. This is a clean design when you need to reset the currency selection back to the region default without manually editing the language or region.

**Remember:** once `build()` is called, `Locale` is an independent locale object; you do not mutate a property on the old Locale directly. To produce a different Locale, use the Builder or another language tag.

## 8. How does `Currency.getInstance(Locale)` select a currency?

For a valid Locale, the straightforward mental model is:

1. If a **valid and supported `cu`** is present, the currency specified in `cu` takes precedence.
2. If no applicable `cu` choice is present, **`rg`** may specify an effective region used to look up the currency instead of the base country.
3. If no override applies, the Locale's base **country** is used to retrieve the corresponding currency.
4. A territory with no currency may return **`null`**; an invalid country may result in **`IllegalArgumentException`**.

With the default currency data of current JDKs:

```java
Currency usd = Currency.getInstance(Locale.US);
Currency euro = Currency.getInstance(
        Locale.forLanguageTag("en-US-u-cu-eur"));

System.out.println(usd.getCurrencyCode());  // USD
System.out.println(euro.getCurrencyCode()); // EUR
```

There is no step that changes `getCountry()` from `US` to a Eurozone country: **`cu` is interpreted by the currency-selection API**.

### When `cu` is not a supported code

Do not assume that a tag with any arbitrary `cu` always creates a new Currency. `Currency` works only with codes supported by the runtime; the Javadoc for `Currency.getInstance(String)` states that an unsupported code throws `IllegalArgumentException`.

For `getInstance(Locale)`, the implementation may ignore an invalid `cu` override and fall back to region logic. **Do not rely on fallback to silently accept malformed user-entered currency data.** In payment workflows, validate the code explicitly with `Currency.getInstance(String)` and store the validated code.

### Check the country before relying on fallback

A language-only Locale such as `en` does not provide an explicit country; do not call `Currency.getInstance(Locale.forLanguageTag("en"))` and assume the result is USD. If the currency is determined by an order, store and use the **order's** currency code rather than guessing from the UI language.

## 9. `rg`: region override and precedence relative to `cu`

Another Unicode locale keyword is **`rg` — region override**. It indicates a substitute region used for region-sensitive behaviors. In a language tag, for example:

```text
en-US-u-rg-gbzzzz
        └─ region override = GB
```

Here `gbzzzz` is an `rg` type form indicating **GB** (United Kingdom) in Unicode syntax. `Locale.getCountry()` remains `US`, but the Currency API can use the override region to determine GBP.

```java
Locale regionOverride =
        Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(regionOverride.getCountry()); // US
System.out.println(regionOverride.getUnicodeLocaleType("rg")); // gbzzzz
System.out.println(
        Currency.getInstance(regionOverride).getCurrencyCode()); // GBP
```

If **both `rg` and `cu`** are present, the Javadoc specifies that the currency from `cu` **takes precedence over** the currency implicitly derived from `rg`:

```java
Locale both = Locale.forLanguageTag(
        "en-US-u-cu-jpy-rg-gbzzzz");

System.out.println(both.getCountry()); // US
System.out.println(both.getUnicodeLocaleType("cu")); // jpy
System.out.println(both.getUnicodeLocaleType("rg")); // gbzzzz

System.out.println(
        Currency.getInstance(both).getCurrencyCode()); // JPY
```

Why not GBP? Because `cu-jpy` **explicitly specifies the currency**, whereas `rg-gbzzzz` only allows deriving the currency from the GB region.

| Locale | Base country | `rg` | `cu` | Currency per API |
| --- | --- | --- | --- | --- |
| `en-US` | US | No | No | USD |
| `en-US-u-cu-eur` | US | No | EUR | EUR |
| `en-US-u-rg-gbzzzz` | US | GB | No | GBP |
| `en-US-u-cu-jpy-rg-gbzzzz` | US | GB | JPY | JPY |
| `vi-VN-u-cu-usd` | VN | No | USD | USD |

**Note:** `rg` can affect many locale-sensitive behaviors beyond Currency. It does not turn `Locale.getCountry()` itself into GB. Do not equate the base country with the effective region chosen by an API.

## 10. Comparing `Currency.getInstance(Locale)` with `Currency.getInstance(String)`

The two overloads return the same `Currency` type but answer different questions:

```java
Currency inferred = Currency.getInstance(Locale.US);
Currency selected = Currency.getInstance("EUR");
```

- `getInstance(Locale.US)`: "What is the default currency for this locale's region?"
- `getInstance("EUR")`: "Get the currency with **ISO 4217 code EUR**."

If you already have the currency code **in order data**, the `String` overload is usually the clearest choice. If you have a Locale with a validated `cu` and want locale-sensitive services to share that preference, the `Locale` overload fits well.

### Example in an e-commerce application

Suppose:

```text
UI locale      = en-US
Order currency = EUR
Order amount   = 125.50 (EUR)
```

You must not take `Currency.getInstance(Locale.US)` (USD) and attach `USD` to the order amount `125.50`. That **changes the unit without changing the numeric value**, producing corrupted data.

Instead:

```java
Currency orderCurrency = Currency.getInstance("EUR");
BigDecimal amount = new BigDecimal("125.50");
```

You can use `Locale.US` as the **display locale** in the formatter while `orderCurrency` remains EUR. Or construct a Locale `en-US-u-cu-eur` when you want to attach the currency preference to the locale.

### Identity and Currency instances

The `Currency` Javadoc states that the class guarantees there is no more than one instance for the same currency code in the runtime. Therefore, calls obtaining EUR from a code and from a locale represent the same Currency:

```java
Currency a = Currency.getInstance("EUR");
Currency b = Currency.getInstance(
        Locale.forLanguageTag("en-US-u-cu-eur"));

System.out.println(a == b); // true
```

Even so, in data exchanged across APIs or databases, **store the ISO 4217 code** rather than relying on JVM object identity representation.

## 11. Using with `NumberFormat.getCurrencyInstance(Locale)`

`Currency.getInstance(Locale)` **selects the Currency**, while `NumberFormat` is the API for **formatting monetary amounts** into text for users.

```java
Locale displayLocale = Locale.forLanguageTag("en-US-u-cu-eur");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(displayLocale);

Currency selectedCurrency =
        Currency.getInstance(displayLocale);

System.out.println(selectedCurrency.getCurrencyCode()); // EUR
System.out.println(formatter.getCurrency().getCurrencyCode()); // EUR
```

On providers that support the Unicode currency extension `cu` (including current Oracle JDKs), `NumberFormat.getCurrencyInstance` can recognize the currency selection from the Locale. Current `NumberFormat` Javadoc documents Unicode extensions including `nu`, `rg`, `cf`, and `cu`. Exact details of symbol and spacing rendering still depend on the provider and locale data.

**Do not hardcode expectations for the entire formatted currency string** such as `"€1,234.50"` across all JDKs/locales/providers. Having the right currency code does not strictly determine symbol placement, spacing, negative-sign pattern, grouping separator, or fraction-digit count in every environment.

### Want to specify Currency while keeping the base display Locale?

```java
Locale uiLocale = Locale.US;
Currency orderCurrency = Currency.getInstance("EUR");
BigDecimal amount = new BigDecimal("1234.50");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(uiLocale);
formatter.setCurrency(orderCurrency);

String rendered = formatter.format(amount);
```

This snippet cleanly separates:

- **Presentation language/region:** `Locale.US`.
- **Data currency unit:** `EUR`.
- **Monetary value:** `BigDecimal("1234.50")`.

This is a sound pattern when the currency comes from a record/order and the locale comes from user preferences. Do not rely on the user's locale to infer the transaction currency.

### Extremely important note on fraction digits

`NumberFormat.setCurrency(Currency)` **does not automatically update** `minimumFractionDigits` and `maximumFractionDigits`. If you switch a formatter created for USD to JPY, do not assume calling `setCurrency(jpy)` alone will automatically change the fraction digits to 0.

When formatting requires exact adherence to a policy, configure it explicitly:

```java
Currency jpy = Currency.getInstance("JPY");
NumberFormat formatter =
        NumberFormat.getCurrencyInstance(Locale.US);

formatter.setCurrency(jpy);
formatter.setMinimumFractionDigits(0);
formatter.setMaximumFractionDigits(0);
```

When real currency policies apply, distinguish default minor units, rounding rules, and business display digits; do not let the formatter decide everything implicitly.

## 12. `getSymbol(Locale)` and `getDisplayName(Locale)` are for display, not identification

The same Currency code can have multiple display forms depending on the locale.

```java
Currency usd = Currency.getInstance("USD");

String symbolForUS = usd.getSymbol(Locale.US);
String symbolForFrance = usd.getSymbol(Locale.FRANCE);
String nameForUS = usd.getDisplayName(Locale.US);
```

The returned values are **display text**. They can vary by region or locale/provider data. If a provider cannot determine an appropriate symbol/name, the API may fall back to the ISO 4217 code.

**Do not use a symbol like `$` as a currency identifier key**: a single symbol may be shared by multiple currencies and may change when rendered in different locales.

Rule:

- **Calculation/storage:** codes `USD`, `EUR`, etc., and amounts using `BigDecimal`.
- **Display:** `currency.getSymbol(userLocale)`, `getDisplayName(userLocale)`, or `NumberFormat.getCurrencyInstance(...)`.
- **Machine-to-machine exchange:** ISO 4217 codes; never use currency symbols or translated names to guess the code.

### `cu` is not a display symbol

`u-cu-eur` selects the **EUR unit**; it does not guarantee that the rendered string will be `€` in all cases. Some locales or providers may choose `EUR`, a longer symbol form, or a different display name. This is why test code should assert `getCurrencyCode()` rather than asserting a literal symbol.

## 13. ISO numeric code, default fraction digits, and metadata limits

`Currency` also provides metadata:

```java
Currency eur = Currency.getInstance("EUR");
Currency usd = Currency.getInstance("USD");
Currency jpy = Currency.getInstance("JPY");

System.out.println(eur.getNumericCodeAsString()); // 978
System.out.println(usd.getNumericCodeAsString()); // 840
System.out.println(jpy.getDefaultFractionDigits()); // 0
```

`getNumericCodeAsString()` returns **three digits** per ISO 4217, including leading zeros. Unlike `getNumericCode()`, which returns an `int`, the `String` API avoids losing zero-padding when storing or displaying numeric codes.

`getDefaultFractionDigits()` returns the default number of decimal digits associated with the currency—for example, USD/EUR typically have 2, JPY has 0. For some pseudo-currencies, the API may return `-1`.

**Do not use this metadata as an exchange-rate table**:

- `getCurrencyCode()` does not tell you how many USD 1 EUR is worth.
- `getNumericCode()` is not a country code, exchange rate, or account number.
- `getDefaultFractionDigits()` does not define the smallest tradable price increment in every system.
- `Currency.getInstance(Locale)` has no transaction-date parameter to query historical currencies or rates.

Currency data and currency-usage rules can change over time. If a business must process historical transactions or currencies no longer in circulation, it must associate effective dates and appropriate business policies rather than relying on a country's **current** default currency to guess historical transaction units.

## 14. Null, invalid countries, and territories with no currency

### 14.1. `Locale` is `null`

```java
// Currency.getInstance((Locale) null); // NullPointerException
```

If a locale comes from a request, configuration, or UI, check for `null` before calling the API. This is an input error, not an indication of "no currency."

### 14.2. Locale with missing or unsupported country

```java
Locale onlyLanguage = Locale.forLanguageTag("en");
// Currency.getInstance(onlyLanguage); // May throw IllegalArgumentException
```

The Javadoc states that `Currency.getInstance(Locale)` throws `IllegalArgumentException` if the locale's country **is not a supported ISO 3166 country code**. For a language-only locale, do not assume the API picks a country automatically. A valid `cu` extension may provide an explicit currency selection; however, **do not build business APIs around silently patching a missing country with an undocumented fallback**.

### 14.3. Territories with no currency

`Currency.getInstance(Locale)` may return **`null`** for a territory that has no currency unit, such as Antarctica (`AQ`). Distinguish among:

- **Normal `null` return**: the territory has no currency in runtime data.
- **`IllegalArgumentException`**: unsupported or invalid country according to the API.
- **`NullPointerException`**: `null` Locale argument.

If code is written as:

```java
Currency currency = Currency.getInstance(locale);
String code = currency.getCurrencyCode();
```

then you must check `currency != null` before calling `getCurrencyCode()` for arbitrary locale inputs.

### 14.4. User-supplied currency codes

`Currency.getInstance(String)` accepts an ISO 4217 code and throws `IllegalArgumentException` when the code is not supported by the runtime. You should:

1. Check `null` and input characters/length per the API contract.
2. Normalize to uppercase using `Locale.ROOT` if there is a valid reason to accept inconsistently cased input.
3. Call `Currency.getInstance(code)` to verify the code is supported by the runtime.
4. Check against the application's own list of **tradable/allowed currencies**, because a code known to the JDK is not necessarily accepted by the business.
5. Use the validated Currency for storage/formatting; do not invent synthetic codes expecting Java to return a valid instance.

Avoid concluding that any three uppercase letters are sufficient to validate ISO 4217. `ABC` is **syntactically** valid, but not necessarily a supported currency code.

## 15. `cu` and `Locale` do not perform currency conversion

Consider this example:

```text
Order:       100.00 USD
UI locale:   en-US
User wants to view in EUR
```

Business logic error:

```java
BigDecimal amount = new BigDecimal("100.00"); // currently USD
Currency displayed = Currency.getInstance(
        Locale.forLanguageTag("en-US-u-cu-eur"));
// Wrong if you display amount with EUR without converting the value!
```

Because `cu` changes the **selected** Currency, not `amount`.

Correct modeling approach:

```java
record Money(BigDecimal amount, Currency currency) {
    Money {
        java.util.Objects.requireNonNull(amount);
        java.util.Objects.requireNonNull(currency);
    }
}

Money original = new Money(
        new BigDecimal("100.00"),
        Currency.getInstance("USD"));
```

This snippet illustrates the model using a record (Java 16+) and imports for `BigDecimal` and `Currency`. To compute EUR, the application needs an **exchange rate** with a defined source, timestamp, rate type, fees, and rounding policy:

```java
// Formula illustration; no real rate supplied:
// BigDecimal converted = original.amount()
//         .multiply(rateUsdToEur)
//         .setScale(2, RoundingMode.HALF_EVEN);
```

Without an input exchange rate, it is **impossible** to know how much `100 USD` equals in EUR. Java `Currency` provides no exchange-rate data, and `getInstance(Locale)` is not a foreign-exchange service.

### Good design rule

Store **`amount` + `currencyCode`** as an inseparable pair. `Locale` is an attribute of the **display context**, not a substitute for the unit of a transaction record.

In multi-currency systems, there may be three distinct values:

- `userLocale`: presentation language/region.
- `sourceCurrency`: original transaction currency.
- `displayCurrency`: desired display currency, used only after an actual currency conversion process has been executed if the two codes differ.

## 16. Standalone Java 17+ example verifying `cu` and `rg` accurately

Create the file **`CurrencyLocaleCuDemo.java`**:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class CurrencyLocaleCuDemo {
    static String currencyCode(Locale locale) {
        Currency currency = Currency.getInstance(locale);
        return currency == null ? "<none>" : currency.getCurrencyCode();
    }

    public static void main(String[] args) {
        Locale us = Locale.US;
        Locale euroOverride =
                Locale.forLanguageTag("en-US-u-cu-eur");
        Locale yenOverride =
                Locale.forLanguageTag("en-US-u-cu-jpy");
        Locale gbRegionOverride =
                Locale.forLanguageTag("en-US-u-rg-gbzzzz");
        Locale bothOverrides =
                Locale.forLanguageTag("en-US-u-cu-jpy-rg-gbzzzz");
        Locale vietnamUsd =
                Locale.forLanguageTag("vi-VN-u-cu-usd");

        System.out.println("baseUS=" + currencyCode(us));
        System.out.println("euroOverride="
                + currencyCode(euroOverride));
        System.out.println("yenOverride="
                + currencyCode(yenOverride));
        System.out.println("gbRegionOverride="
                + currencyCode(gbRegionOverride));
        System.out.println("bothOverrides="
                + currencyCode(bothOverrides));
        System.out.println("vietnamUsd="
                + currencyCode(vietnamUsd));

        System.out.println("countryUnchanged="
                + euroOverride.getCountry());
        System.out.println("languageUnchanged="
                + euroOverride.getLanguage());
        System.out.println("cuType="
                + euroOverride.getUnicodeLocaleType("cu"));
        System.out.println("tag="
                + euroOverride.toLanguageTag());
        System.out.println("rgType="
                + gbRegionOverride.getUnicodeLocaleType("rg"));

        Locale builderLocale = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("cu", "eur")
                .build();
        System.out.println("builderEqual="
                + builderLocale.equals(euroOverride));

        Locale cleared = new Locale.Builder()
                .setLocale(builderLocale)
                .setUnicodeLocaleKeyword("cu", null)
                .build();
        System.out.println("clearedCurrency="
                + currencyCode(cleared));

        Currency eurByCode = Currency.getInstance("EUR");
        Currency eurByLocale = Currency.getInstance(euroOverride);
        System.out.println("sameEuroInstance="
                + (eurByCode == eurByLocale));
        System.out.println("eurNumericCode="
                + eurByCode.getNumericCodeAsString());
        System.out.println("usdNumericCode="
                + Currency.getInstance("USD").getNumericCodeAsString());
        System.out.println("usdFractionDigits="
                + Currency.getInstance("USD").getDefaultFractionDigits());
        System.out.println("jpyFractionDigits="
                + Currency.getInstance("JPY").getDefaultFractionDigits());

        System.out.println("euroSymbolPresent="
                + !eurByCode.getSymbol(Locale.US).isBlank());
        System.out.println("euroNamePresent="
                + !eurByCode.getDisplayName(Locale.US).isBlank());

        NumberFormat formatFromCu =
                NumberFormat.getCurrencyInstance(euroOverride);
        System.out.println("formatFromCuCurrency="
                + formatFromCu.getCurrency().getCurrencyCode());

        NumberFormat explicit =
                NumberFormat.getCurrencyInstance(Locale.US);
        System.out.println("formatBefore="
                + explicit.getCurrency().getCurrencyCode());
        explicit.setCurrency(Currency.getInstance("JPY"));
        System.out.println("formatAfter="
                + explicit.getCurrency().getCurrencyCode());
        explicit.setMinimumFractionDigits(0);
        explicit.setMaximumFractionDigits(0);
        System.out.println("formatFractionDigits="
                + explicit.getMaximumFractionDigits());

        BigDecimal amount = new BigDecimal("1234.50");
        System.out.println("amountUnchanged="
                + amount.toPlainString());

        try {
            Currency.getInstance((Locale) null);
        } catch (NullPointerException expected) {
            System.out.println("nullLocaleRejected=true");
        }

        try {
            Currency.getInstance("ZZZ");
        } catch (IllegalArgumentException expected) {
            System.out.println("unknownCodeRejected=true");
        }

        try {
            Currency.getInstance(Locale.forLanguageTag("en"));
        } catch (IllegalArgumentException expected) {
            System.out.println("missingCountryRejected=true");
        }

        System.out.println("antarcticaNoCurrency="
                + (Currency.getInstance(
                        Locale.forLanguageTag("en-AQ")) == null));
    }
}
```

Compile/run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 CurrencyLocaleCuDemo.java
java CurrencyLocaleCuDemo
```

**Exact expected stdout:**

```text
baseUS=USD
euroOverride=EUR
yenOverride=JPY
gbRegionOverride=GBP
bothOverrides=JPY
vietnamUsd=USD
countryUnchanged=US
languageUnchanged=en
cuType=eur
tag=en-US-u-cu-eur
rgType=gbzzzz
builderEqual=true
clearedCurrency=USD
sameEuroInstance=true
eurNumericCode=978
usdNumericCode=840
usdFractionDigits=2
jpyFractionDigits=0
euroSymbolPresent=true
euroNamePresent=true
formatFromCuCurrency=EUR
formatBefore=USD
formatAfter=JPY
formatFractionDigits=0
amountUnchanged=1234.50
nullLocaleRejected=true
unknownCodeRejected=true
missingCountryRejected=true
antarcticaNoCurrency=true
```

### Explanation of result groups

1. **Region default:** `Locale.US` returns USD.
2. **With `cu`:** `en-US-u-cu-eur` returns EUR, `en-US-u-cu-jpy` returns JPY, `vi-VN-u-cu-usd` returns USD.
3. **With `rg`:** the GB override is used to infer GBP.
4. **With both:** `cu-jpy` takes precedence over GBP inferred from `rg-gbzzzz`; the result is JPY.
5. **Country and language unchanged:** the locale remains `US` and `en`; only the `cu` keyword adds the currency choice.
6. **Builder equivalent to language tag:** `equals` returns `true`; removing `cu` restores the default USD selection.
7. **ISO codes:** EUR has numeric code `978`, USD has `840`; default fraction digits are `2` for USD and `0` for JPY.
8. **Symbol and name:** the program **does not assert literal symbol/name strings**, only checking that display text is non-blank because these can vary by provider.
9. **Formatter:** `NumberFormat.getCurrencyInstance(euroOverride)` selects EUR; you can also create a formatter for `Locale.US` and then `setCurrency` to JPY.
10. **Amount unchanged:** `amountUnchanged=1234.50` even though the formatter can use JPY; selecting a Currency does not change exchange rates.
11. **Input errors:** `null` Locale, unsupported currency code, and language-only locale are distinguished.
12. **Territory with no currency:** `AQ` returns `null` per JDK data.

If run on a JVM using **custom currency data** or modified currency/locale providers, some data-dependent results may differ. In the program above, the common codes USD/EUR/JPY/GBP and the `AQ` example match current standard data.

## 17. Common mistakes

### Mistake A: Using Locale's country to guess the transaction currency

```java
Currency currency = Currency.getInstance(Locale.US); // USD
// Yet the actual invoice may be in EUR!
```

**Fix:** store the order's actual currency unit, using `Currency.getInstance("EUR")` or a Locale with a validated `cu-eur`.

### Mistake B: Thinking `cu` changes `Locale.getCountry()`

```java
Locale l = Locale.forLanguageTag("en-US-u-cu-eur");
System.out.println(l.getCountry()); // US
```

**Fix:** understand `cu` as an override keyword recognized by the API; the base language/country remain unchanged.

### Mistake C: Using `en-US-u-rg-gbzzzz` and still assuming USD

When `rg` is valid, `Currency.getInstance` can infer GBP from the region override; do not look only at `locale.getCountry()`.

**Fix:** use `Currency.getInstance(locale)` to account for extensions and thoroughly test both `cu` and `rg`.

### Mistake D: Having both `cu` and `rg` but selecting currency from `rg`

The Javadoc specifies that `cu` has higher precedence than the currency inferred from `rg`.

**Fix:** treat `cu` as the direct currency choice; `rg` only supplies a region when no `cu` applies.

### Mistake E: Putting `cu` into private-use extension `x`

`en-US-x-cu-eur` is not equivalent to `en-US-u-cu-eur`.

**Fix:** use standard BCP 47 Unicode `u-cu-xxx` or `Locale.Builder.setUnicodeLocaleKeyword`.

### Mistake F: Assuming any three-letter code is valid

`abc` may be syntactically well-formed, yet not necessarily an ISO 4217 code supported by the runtime.

**Fix:** validate currency codes with `Currency.getInstance(String)` and the application's allowed-trading whitelist.

### Mistake G: Using symbol `$` or `€` as a data key

Symbols can collide across multiple currencies and differ by locale.

**Fix:** use `getCurrencyCode()` in stored/exchanged data; use symbol/name only for display.

### Mistake H: Treating `Currency` as an exchange-rate API

Switching `USD` to `EUR` via `cu` does not change `amount`. Never label a USD amount as EUR without converting the value through an actual FX process.

**Fix:** separate `Money(amount,currency)` from the conversion step with rate, timestamp, fees, and rounding.

### Mistake I: Calling only `NumberFormat.setCurrency(jpy)` and thinking fraction digits automatically become 0

`setCurrency` **does not automatically update** minimum/maximum fraction digits.

**Fix:** configure digit counts and rounding rules explicitly according to business requirements.

### Mistake J: Hardcoding `NumberFormat` symbols and spacing

Output can depend on locale data, provider, JDK version, digit grouping, or display context.

**Fix:** test the Currency code, monetary amount, and guaranteed properties; pin literal format strings only when the environment/provider is strictly controlled.

### Mistake K: Calling `getCurrencyCode()` immediately after `getInstance(locale)` without null checking

Some territories have no currency, and `getInstance` returns `null`.

**Fix:** handle `null` explicitly if the locale input is uncontrolled.

### Mistake L: Using the current default currency as the historical currency

A country's currency unit can change over time. `Currency.getInstance(Locale)` is not a service for looking up a transaction's currency on an arbitrary historical date.

**Fix:** store the currency code at the time the transaction occurs and apply historical rules when needed.

### Mistake M: Sharing a mutable formatter across multithreaded requests

`NumberFormat`/`DecimalFormat` hold mutable state and cannot be considered safe for arbitrary concurrent access.

**Fix:** create a separate formatter per task or synchronize if truly shared; do not mutate global `Locale.setDefault` for an individual request.

## 18. Currency internationalization design checklist

Before adding `Currency.getInstance(Locale)` or `cu` to an application:

1. **What is the source of truth for the currency unit?** Order, payment provider, or UI selection?
2. **Which Locale is used for display?** UI language/region may differ from transaction currency.
3. **Is Currency an explicit requirement or a region default?** If explicit, use the code/`cu`.
4. **Is the Locale constructed according to BCP 47?** Verify `u-cu-xxx` structure.
5. **Is user-supplied data validated?** Check the Currency code and business allowlist.
6. **Is the `rg` region override needed?** Do not confuse base country with effective region.
7. **Is it understood that `cu` takes precedence over `rg`?**
8. **Are countryless Locales, `null`, and territories with no currency handled?**
9. **Are ISO 4217 codes stored instead of symbols?**
10. **Are `amount` and `Currency` kept together in one record/data type?**
11. **If converting currencies, what are the exchange-rate source and effective timestamp?**
12. **Can currency data change over time?** Do not infer past currencies backwards from current defaults.
13. **Is `BigDecimal` used for required precision?**
14. **Are rounding/fraction digits defined per business policy?** `setCurrency` does not update fraction digits automatically.
15. **Is the formatter created with the display Locale and the right Currency?**
16. **Are symbols or currency display names hardcoded?** Avoid provider-data dependencies.
17. **Are `cu`, `rg`, and combinations of both extensions tested?**
18. **Is the global default Locale changed between requests?** Avoid doing so in multithreaded servers.
19. **Are tests independent of ordering or unrelated currency data?** Assert codes rather than environment-specific currency lists.
20. **Are the target JDK version and deployed currency/CLDR dataset identified?**

## 19. Exercises and answers

**Question 1.** What currency does `Currency.getInstance(Locale.US)` normally return?

**Question 2.** With `Locale.forLanguageTag("en-US-u-cu-eur")`, what does `getCountry()` return and what code does `Currency.getInstance(...)` return?

**Question 3.** In the language tag `en-US-u-cu-jpy`, what roles do `u`, `cu`, and `jpy` play?

**Question 4.** How does `Locale.Builder.setUnicodeLocaleKeyword("cu","eur")` create currency info in a Locale?

**Question 5.** What code does `Currency.getInstance(Locale.forLanguageTag("en-US-u-rg-gbzzzz"))` return under current JDKs?

**Question 6.** If both `cu-jpy` and `rg-gbzzzz` are present, does Currency choose JPY or GBP?

**Question 7.** How does `Currency.getInstance("EUR")` differ in purpose from `Currency.getInstance(Locale.US)`?

**Question 8.** Can `getSymbol(Locale.US)` replace `getCurrencyCode()` for storing transaction codes?

**Question 9.** Does `Currency.getDefaultFractionDigits()` return exchange rates or enterprise-wide cash rules?

**Question 10.** When can `Currency.getInstance(locale)` return `null`?

**Question 11.** If a locale contains only the language `en`, can you assume Currency is USD?

**Question 12.** Does `NumberFormat.setCurrency(Currency.getInstance("JPY"))` automatically update min/max fraction digits?

**Question 13.** A transaction is `100 USD`, and the UI wants EUR; can you simply use `u-cu-eur` and display `100 EUR`?

**Question 14.** Should you call `Locale.setDefault(Locale.GERMANY)` to handle one request among many others?

**Question 15.** Since which Java version has `cu` been recognized by `Currency.getInstance(Locale)` in the JDK?

**Question 16.** If receiving the string `"ZZZ"` from a client, how should Currency validation be performed?

**Question 17.** Is the result of `Currency.getInstance(Locale)` always suitable for inferring a historical currency?

**Answers:**

1. `USD`.
2. `getCountry()` remains `US`; the selected Currency is `EUR`.
3. `u` opens the Unicode locale extension, `cu` is the currency-type key, and `jpy` is the requested currency code.
4. Builder attaches the Unicode locale key/type; after `build()`, `Currency.getInstance` can interpret `cu`.
5. `GBP` per the `GB` region override.
6. `JPY`, because currency `cu` takes precedence over the currency inferred from `rg`.
7. The `String` overload selects an **explicit** currency code; the `Locale` overload infers from region or extension.
8. No. Symbols are locale-dependent display data and can be ambiguous; use the ISO 4217 code.
9. No. It is only the default number of fraction digits of the currency per metadata.
10. When the locale specifies a territory with no currency, such as `AQ`.
11. No. Language alone does not identify a country or a default currency unit.
12. No. Configure fraction digits and rounding rules explicitly when business logic requires it.
13. No. You must convert the amount using an appropriate exchange rate or keep it in USD.
14. No; changing the global default can affect other requests.
15. Support for Unicode `cu` in relevant APIs was added in **Java 10** under JEP 314.
16. Check well-formedness, normalize where appropriate, call `Currency.getInstance(String)`, handle unsupported codes, and check the allowed list.
17. No. Currency data can change; preserve the code at transaction time and apply historical policies.

## 20. Summary and valid official sources

- `Currency.getInstance(Locale)` selects a currency based on the locale's country/region, taking Unicode extensions into account.
- **`u-cu-xxx`** is the Unicode locale keyword `cu` (*currency type*), e.g., `en-US-u-cu-eur`.
- `Locale.getCountry()` is **not changed** when adding `cu`; the country of `en-US-u-cu-eur` remains US.
- **`cu` takes precedence over the currency implicitly derived from `rg`** when both extensions are active.
- `Locale.forLanguageTag(...)` and `Locale.Builder.setUnicodeLocaleKeyword("cu", ...)` are both proper ways to build a Locale.
- When a transaction already has an explicit unit, **prefer storing `Currency.getInstance(code)` and `BigDecimal amount`**, rather than guessing currency from the UI locale.
- `Currency` provides metadata (ISO code, symbol/name, fraction digits), **not exchange rates**.
- `NumberFormat.getCurrencyInstance(locale)` formats for users; `setCurrency` does not automatically alter min/max fraction digits.
- Handle invalid codes, incomplete locales, territories with no currency, and changes in currency data over time.
- **JEP 314 was released in Java 10**; support for `cu`/`rg` continues to be used in modern Java.

Official documentation:

1. [Java SE 26 — `java.util.Currency`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Currency.html): `getInstance(Locale)`, `cu`/`rg`, null, ISO 4217, symbol, fraction digits.
2. [Java SE 26 — `java.util.Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47 structure and Unicode locale extension `u`.
3. [Java SE 26 — `Locale.Builder.setUnicodeLocaleKeyword`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html#setUnicodeLocaleKeyword(java.lang.String,java.lang.String)): build/modify Unicode key/type.
4. [Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): currency formatting, Unicode extensions, `setCurrency`, and fraction digits.
5. [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): added support for `cu`, `rg`, `fw`, and `tz` in Java 10.
6. [Oracle Java SE 10 — Internationalization Enhancements](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): examples `en-US-u-cu-EUR` and `en-US-u-cu-JPY`.
