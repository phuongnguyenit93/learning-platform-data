# The `cu` Key for Currency Type in Unicode Locale Extensions (Java 10+)

## 1. What Is `cu`, and Why Did Java 10 Add Support for It?

A `Locale` in Java describes language, region, and local conventions. Normally, the default currency is inferred from the **region**: `en-US` typically maps to `USD`, `ja-JP` to `JPY`, and `vi-VN` to `VND`. In practice, however, an application may need to **keep the user's display language/region** while choosing a different currency to read or present prices.

**The `cu` key** (*currency type*) is a key belonging to the **Unicode locale extension** in an IETF **BCP 47** language tag. It instructs internationalization services that support this key to use **the specified currency type**, rather than solely inferring the default currency from the locale's region.

Examples:

~~~text
en-US             → English, United States region
en-US-u-cu-eur    → English, United States region, requesting EUR currency
en-US-u-cu-jpy    → English, United States region, requesting JPY currency
vi-VN-u-cu-usd    → Vietnamese, Vietnam region, requesting USD currency
~~~

Support for the **`cu` key in relevant services** was added in **Java 10**, as part of **JEP 314 — Additional Unicode Language-Tag Extensions**. Alongside `cu`, Java 10 also added appropriate support for `fw`, `rg`, and `tz`. This capability **remains supported in modern Java**, so it is not a legacy technique.

**Key takeaways:**

- `cu` is a **currency type selector**, **not an exchange rate**.
- `cu` **does not change the base language or region code** of a `Locale`.
- `cu` can affect the result of `Currency.getInstance(locale)` and currency formatting services that support the extension.
- Not every service that accepts a `Locale` is required to understand every Unicode extension; inspect the API contract and note JDK data/providers.
- Specifying `EUR` on an `en-US` locale **does not automatically convert a USD amount into EUR**.

## 2. Reading the `-u-cu-...` Syntax in BCP 47

The language tag:

~~~text
en-US-u-cu-eur
~~~

can be broken down into parts:

| Component | Meaning |
| --- | --- |
| `en` | Language code: English |
| `US` | Region: United States |
| `u` | Introduces the **Unicode locale extension** |
| `cu` | Unicode locale key: **currency type** |
| `eur` | Desired currency type: **EUR** |

General structure:

~~~text
<language>-<region>-u-cu-<currency-type>
~~~

This is a simplified diagram; real BCP 47 tags may include script, variant, and multiple extensions. In this lesson's examples, `currency-type` is a three-letter currency code such as `usd`, `eur`, `jpy`, `vnd`, or `gbp`.

**Two representations across two layers:**

- In the **language tag**, written in canonicalized BCP 47 form, usually lowercase: `en-US-u-cu-eur`.
- When calling `Currency.getCurrencyCode()`, you receive the **uppercase ISO 4217 code**: `EUR`.

The key `cu` stands for **currency type**. It is not an arbitrary variable name invented by Java; the key's semantics belong to the Unicode/CLDR locale identifier system.

### Do Not Use `toString()` to Parse BCP 47

~~~java
import java.util.Locale;

// Code snippet inside a method:
Locale locale = Locale.forLanguageTag("en-US-u-cu-eur");

System.out.println(locale.toLanguageTag());
// en-US-u-cu-eur
~~~

`toLanguageTag()` is the right API for emitting a BCP 47 tag. `Locale.toString()` uses Java's historical compatibility format and **should not be split on `-` as if it were a language tag**.

## 3. Creating a Locale with `cu` via `Locale.forLanguageTag`

The most concise approach when you already have a BCP 47 tag:

~~~java
import java.util.Currency;
import java.util.Locale;

// Illustrative snippet placed inside a method:
Locale us = Locale.forLanguageTag("en-US");
Locale usEuro = Locale.forLanguageTag("en-US-u-cu-eur");

System.out.println(
        Currency.getInstance(us).getCurrencyCode()); // USD

System.out.println(
        Currency.getInstance(usEuro).getCurrencyCode()); // EUR
~~~

**Explanation:**

1. `Locale.forLanguageTag(...)` creates a `Locale` object from a BCP 47 string.
2. `Currency.getInstance(us)` retrieves the currency unit for the United States region: `USD`.
3. `Currency.getInstance(usEuro)` recognizes the `cu=eur` extension and retrieves `EUR`.
4. The `en-US` part **is not changed**: the locale still carries language `en` and region `US`.

You can query individual components:

~~~java
System.out.println(usEuro.getLanguage()); // en
System.out.println(usEuro.getCountry());  // US
System.out.println(usEuro.getUnicodeLocaleType("cu")); // eur
~~~

`getUnicodeLocaleType("cu")` returns **the value of the Unicode key** in the locale, such as `eur`. If the locale does not have this key, the result is `null`, which is different from the region's default currency being empty.

**Do not confuse:** `Locale.forLanguageTag` constructs and stores the language tag components; **`Currency.getInstance(locale)` is what resolves the currency object** using the locale information and relevant extensions.

## 4. Creating a Locale with `Locale.Builder`

When the language, region, and currency code come from separate variables, `Locale.Builder` is a clear option that also checks the **syntax** of the components:

~~~java
import java.util.Locale;
import java.util.Currency;

// Example inside a method:
Locale vietnameseWithUsd = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .setUnicodeLocaleKeyword("cu", "usd")
        .build();

System.out.println(vietnameseWithUsd.toLanguageTag());
// vi-VN-u-cu-usd

System.out.println(
        vietnameseWithUsd.getUnicodeLocaleType("cu")); // usd

System.out.println(
        Currency.getInstance(vietnameseWithUsd).getCurrencyCode());
// USD
~~~

`setUnicodeLocaleKeyword("cu", "usd")` takes two arguments:

- `"cu"`: the Unicode locale key code.
- `"usd"`: the requested currency type value.

`Locale.Builder` automatically normalizes casing appropriately for keys/types. For example, the code is lowercased in the tag; the `Currency` object still has code `USD`.

### Which Creation Method Should You Choose?

| Scenario | Appropriate Creation Approach |
| --- | --- |
| Already have a valid BCP 47 tag from configuration | `Locale.forLanguageTag("en-US-u-cu-eur")` |
| Have separate language/region/currency fields | `new Locale.Builder().setLanguage(...).setRegion(...).setUnicodeLocaleKeyword("cu", ...).build()` |
| Only need a currency unit without a Locale | `Currency.getInstance("EUR")` |
| Already have a Locale and want to add a `cu` key | `new Locale.Builder().setLocale(existing).setUnicodeLocaleKeyword("cu", "eur").build()` |

**Do not use the old `new Locale(...)` constructors** in new examples. Modern Java encourages factories like `Locale.forLanguageTag`, `Locale.of` (since Java 19), or `Locale.Builder`. For code that must run **on Java 10+**, `Locale.forLanguageTag` and `Locale.Builder` are sufficient and remain current.

### When You Want to Remove the `cu` Key

According to the Javadoc for `Locale.Builder.setUnicodeLocaleKeyword`, passing `null` as the type removes the corresponding Unicode key from the builder:

~~~java
Locale withoutCurrencyOverride = new Locale.Builder()
        .setLocale(vietnameseWithUsd)
        .setUnicodeLocaleKeyword("cu", null)
        .build();

System.out.println(
        withoutCurrencyOverride.getUnicodeLocaleType("cu")); // null
~~~

After removing the override, currency services will fall back to the region information and any remaining extensions per their API rules.

## 5. How Does `Currency.getInstance(Locale)` Actually Handle `cu`?

`Currency` in `java.util` represents **a currency**. For `Currency.getInstance(locale)`, the usual logic is based on the locale's region; since Java 10, this method also recognizes both `cu` and `rg` when valid extensions are supported.

~~~java
import java.util.Currency;
import java.util.Locale;

// Example inside a method:
Locale base = Locale.forLanguageTag("en-US");
Locale euro = Locale.forLanguageTag("en-US-u-cu-eur");
Locale yen = Locale.forLanguageTag("en-US-u-cu-jpy");

Currency baseCurrency = Currency.getInstance(base);
Currency euroCurrency = Currency.getInstance(euro);
Currency yenCurrency = Currency.getInstance(yen);

System.out.println(baseCurrency.getCurrencyCode()); // USD
System.out.println(euroCurrency.getCurrencyCode()); // EUR
System.out.println(yenCurrency.getCurrencyCode());  // JPY
~~~

**It is not that the `Locale` was "moved to Europe or Japan":** all three examples still have `getCountry()` equal to `US`. What differs is **the requested currency type**.

Example table:

| BCP 47 Locale | Base Language/Region | `cu` Request | Expected Currency Code on a Supporting JDK |
| --- | --- | --- | --- |
| `en-US` | `en`/`US` | None | `USD` |
| `en-US-u-cu-eur` | `en`/`US` | `eur` | `EUR` |
| `en-US-u-cu-jpy` | `en`/`US` | `jpy` | `JPY` |
| `vi-VN-u-cu-usd` | `vi`/`VN` | `usd` | `USD` |
| `ja-JP-u-cu-eur` | `ja`/`JP` | `eur` | `EUR` |

**Data history note:** the currency associated with a country can change over time. The `Currency.getInstance(Locale)` Javadoc explicitly notes that region-based results can change when countries change currencies; therefore, **do not hardcode all region–currency mappings as permanent laws**. Explicit `cu` overrides are useful when an application truly needs a specific currency code instead of inferring it from the region.

### Currency Is Not a Monetary Amount

~~~java
Currency currency = Currency.getInstance("EUR");

String isoCode = currency.getCurrencyCode(); // EUR
~~~

`Currency` **does not store a monetary quantity**; it describes the unit. A transaction normally needs both an **amount** (for example `BigDecimal`) and a **Currency code**. Do not take the result of `Currency.getInstance(locale)` and assume Java has computed a new monetary value.

## 6. Precedence Between `cu` and `rg`

The Unicode key `rg` (*region override*) can request using rules from a region different from the tag's base region. In a currency context, `Currency.getInstance(Locale)` since Java 10 supports both `cu` and `rg`.

For example, a locale with `en-US` that requests `GB` regional rules:

~~~java
Locale britishRules = Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

System.out.println(
        Currency.getInstance(britishRules).getCurrencyCode());
// GBP (per current GB regional data)
~~~

The value `gbzzzz` is the standard format used for the `rg` key: **region code `GB` followed by the suffix `zzzz`**. This is **not** a currency code. It requests applying GB regional conventions in APIs that support this extension.

When **both `cu` and `rg`** are present, **`cu` takes precedence** in determining the currency unit:

~~~java
Locale combined = Locale.forLanguageTag(
        "en-US-u-cu-jpy-rg-gbzzzz");

System.out.println(
        Currency.getInstance(combined).getCurrencyCode()); // JPY
~~~

Here:

1. The base locale is `en-US`.
2. `rg=gbzzzz` requests GB regional rules.
3. `cu=jpy` requests JPY currency.
4. **The result is `JPY`**, not `USD` or `GBP`.

This precedence rule is stated in the current Java SE Javadoc: if both `cu` and `rg` appear, the `cu` value **overrides the implicit currency implied by `rg`**.

**Do not infer** that `cu` eliminates all effects of `rg` on other locale data. `cu` focuses on **currency**; `rg` can still affect other regional conventions in supporting APIs.

## 7. `NumberFormat.getCurrencyInstance` and the `cu` Key

`Currency.getInstance(locale)` retrieves the **currency unit**; `NumberFormat.getCurrencyInstance(locale)` creates a **currency value formatter** according to locale rules.

~~~java
import java.text.NumberFormat;
import java.util.Locale;

// Inside a method:
Locale locale = Locale.forLanguageTag("en-US-u-cu-eur");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(locale);

System.out.println(
        formatter.getCurrency().getCurrencyCode()); // EUR
~~~

With locale services supporting `cu` in current JDKs, a formatter created via `NumberFormat.getCurrencyInstance(locale)` can use the currency unit specified by `cu`. Distinguish carefully:

- **Currency unit:** `formatter.getCurrency()`.
- **Presentation rules:** symbol, thousands separator, decimal point, spacing, display pattern, etc. still depend on the locale and internationalization data.
- **Amount:** the value passed to `formatter.format(amount)` **undergoes no exchange-rate conversion**.

Example:

~~~java
NumberFormat formatter = NumberFormat.getCurrencyInstance(
        Locale.forLanguageTag("en-US-u-cu-eur"));

String formatted = formatter.format(1234.50);
// The formatted string is affected by the provider/CLDR.
// Do not hardcode a single literal to test across all JDKs/locales.
~~~

A given JDK with specific CLDR data may display the euro symbol in its own way. **Do not write tests requiring an exact symbol or space placement** if the goal is to verify that `cu` selected the right currency unit. Use:

~~~java
String code = formatter.getCurrency().getCurrencyCode();
System.out.println(code.equals("EUR")); // true
~~~

### `cu` Differs from `cf`

Modern Java also has the `cf` key related to **currency format style**, for example `cf=account` to request accounting-style negative display when supported by the provider.

- **`cu`**: selects the **currency type** (`EUR`, `USD`, `JPY`, ...).
- **`cf`**: selects the **currency format style**; does not determine the currency unit itself.
- **`nu`**: selects the **numbering system**; does not determine the currency itself.
- **`rg`**: requests **regional rules** for supporting services.

Do not confuse these keys because they can appear together under the `-u-` extension. This lesson focuses on **`cu`**, whose support was expanded in Java 10; the other keys are mentioned to distinguish current capabilities.

### `NumberFormat.setCurrency` Is Not Equivalent to Creating a New Formatter

~~~java
NumberFormat existing =
        NumberFormat.getCurrencyInstance(Locale.US);

existing.setCurrency(Currency.getInstance("JPY"));
~~~

`setCurrency` changes **the currency unit associated** with the formatter, but the Javadoc explicitly notes that this method **does not automatically update the minimum/maximum fraction digits**. If the goal is to format currency according to all rules of a new locale, create a new formatter from the appropriate locale or configure those details intentionally.

This is why selecting a currency unit does not automatically mean every formatting rule updates the way you might expect.

## 8. Choosing Valid Currency Codes and Handling Untrusted Data

A `cu` value in Unicode locale data typically uses a three-letter ISO 4217 currency code or a code defined in Unicode/CLDR data.

~~~text
usd   eur   jpy   vnd   gbp
~~~

However, you must distinguish **syntactic validity** from **semantic support by the runtime**:

- `Locale.Builder.setUnicodeLocaleKeyword` validates **well-formedness** of the Unicode extension key/type, not whether every currency code is currently active.
- `Locale.forLanguageTag` parses a BCP 47 language tag, not a business ISO 4217 validator.
- `Currency.getInstance(String)` requires a **currency code supported by Java**; an unsupported code causes `IllegalArgumentException`.
- Currency data, current/historical code status, and providers can vary across JDK versions.

If a user enters a currency code as a string, you can normalize and validate it **before** building the Locale:

~~~java
import java.util.Currency;
import java.util.Locale;

// Inside a method:
String inputCode = "eur"; // Example coming from trusted configuration.

String canonicalCode =
        inputCode.trim().toUpperCase(Locale.ROOT);

Currency selected = Currency.getInstance(canonicalCode);
// If the code is unsupported, may throw IllegalArgumentException.

Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword(
                "cu",
                selected.getCurrencyCode().toLowerCase(Locale.ROOT))
        .build();
~~~

**Do not just check the regex `[A-Za-z]{3}`** and treat it as a Java-supported currency code. Three-letter length is a common syntactic condition, not proof of a registered code. In payment applications, you must also validate against **the list of currencies your business actually supports**, not just Java's check.

For untrusted input, catch and handle input errors deliberately. Do not silently pick a fallback currency code if doing so could alter the currency unit of a transaction.

### Avoid Assuming "Every Locale Always Has a Currency"

The `Currency.getInstance(Locale)` Javadoc states that some regions **have no currency**, so the result can be **`null`**. It can also throw `IllegalArgumentException` when the region is unsupported and `NullPointerException` when the locale argument is null. Therefore, when working with dynamic/uncommon locales, do not blindly dereference the result.

~~~java
Currency resolved = Currency.getInstance(locale);

if (resolved == null) {
    // The application decides how to handle regions with no currency.
}
~~~

The snippet above is illustrative inside a method where `locale` already exists and has valid data. A locale with a valid `cu` can explicitly request a unit; nonetheless, invalid configuration data cases must still be handled properly.

## 9. Complete Program: `cu`, `rg`, Builder, and NumberFormat

Save the following code as **`CurrencyCuDemo.java`**. The example uses APIs present in Java 10 or earlier and runs cleanly on **JDK 17+**.

~~~java
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class CurrencyCuDemo {

    public static void main(String[] args) {
        Locale us = Locale.forLanguageTag("en-US");
        Locale eur = Locale.forLanguageTag("en-US-u-cu-eur");
        Locale jpy = Locale.forLanguageTag("en-US-u-cu-jpy");

        Locale viUsd = new Locale.Builder()
                .setLanguage("vi")
                .setRegion("VN")
                .setUnicodeLocaleKeyword("cu", "usd")
                .build();

        Locale rg = Locale.forLanguageTag(
                "en-US-u-rg-gbzzzz");

        Locale both = Locale.forLanguageTag(
                "en-US-u-cu-jpy-rg-gbzzzz");

        System.out.println("base=" + us.toLanguageTag());
        System.out.println("euTag=" + eur.toLanguageTag());
        System.out.println(
                "cuType=" + eur.getUnicodeLocaleType("cu"));

        System.out.println("usCurrency="
                + Currency.getInstance(us).getCurrencyCode());
        System.out.println("overrideEUR="
                + Currency.getInstance(eur).getCurrencyCode());
        System.out.println("overrideJPY="
                + Currency.getInstance(jpy).getCurrencyCode());

        System.out.println("vnTag=" + viUsd.toLanguageTag());
        System.out.println("vnCurrency="
                + Currency.getInstance(viUsd).getCurrencyCode());

        System.out.println("rgCurrency="
                + Currency.getInstance(rg).getCurrencyCode());
        System.out.println("combinedCurrency="
                + Currency.getInstance(both).getCurrencyCode());

        // Check unit code; do not depend on currency symbol strings.
        System.out.println("formatterEUR="
                + NumberFormat.getCurrencyInstance(eur)
                        .getCurrency().getCurrencyCode());
        System.out.println("formatterJPY="
                + NumberFormat.getCurrencyInstance(jpy)
                        .getCurrency().getCurrencyCode());
        System.out.println("formatterVNUSD="
                + NumberFormat.getCurrencyInstance(viUsd)
                        .getCurrency().getCurrencyCode());

        System.out.println("sameLocaleCountry="
                + us.getCountry().equals(eur.getCountry()));

        System.out.println("selectedCode="
                + Currency.getInstance("EUR").getCurrencyCode());
    }
}
~~~

Compile and run:

~~~bash
javac CurrencyCuDemo.java
java CurrencyCuDemo
~~~

**`stdout` tested on JDK 24 with standard locale data:**

~~~text
base=en-US
euTag=en-US-u-cu-eur
cuType=eur
usCurrency=USD
overrideEUR=EUR
overrideJPY=JPY
vnTag=vi-VN-u-cu-usd
vnCurrency=USD
rgCurrency=GBP
combinedCurrency=JPY
formatterEUR=EUR
formatterJPY=JPY
formatterVNUSD=USD
sameLocaleCountry=true
selectedCode=EUR
~~~

How to read the results:

1. `euTag=en-US-u-cu-eur` and `cuType=eur`: `Locale` stored the `cu` extension per BCP 47.
2. `usCurrency=USD`: the US locale without override infers USD from the region.
3. `overrideEUR=EUR`, `overrideJPY=JPY`: the `cu` key selects a different currency unit, **without changing the US region**.
4. `vnTag=vi-VN-u-cu-usd` and `vnCurrency=USD`: `Locale.Builder` builds the `cu` extension accurately.
5. `rgCurrency=GBP`: with `rg=gbzzzz`, GB regional rules select GBP in the current dataset.
6. `combinedCurrency=JPY`: when both `rg` and `cu` are present, **`cu` takes precedence** in choosing the currency unit.
7. The three `formatter...` lines read **the code of the Currency used by NumberFormat**, avoiding reliance on display symbols and spacing across countries.
8. `sameLocaleCountry=true` proves `cu` does not alter the base region field of Locale.
9. `selectedCode=EUR` shows you can obtain a `Currency` directly from an ISO 4217 code without building a Locale when no regional context is needed.

**Limitations of `stdout`:** These results reflect the standard dataset and locale provider of the tested JDK. `NumberFormat` documentation notes that providers might not support every extension; one should not promise that every customized Java version/implementation has identical symbols, patterns, or fraction digits. Specifically, the `cu` mechanism and `cu`/`rg` precedence order are based on the current Java specification.

## 10. The `cu` Key Does Not Perform Exchange-Rate Conversion

A dangerous misconception in financial applications is treating switching from `USD` to `EUR` via `cu` as a currency conversion.

~~~java
Locale displayLocale =
        Locale.forLanguageTag("en-US-u-cu-eur");

NumberFormat format =
        NumberFormat.getCurrencyInstance(displayLocale);

String displayed = format.format(100);
// This FORMATS the number 100 with the selected unit.
// There is no automatic step converting 100 USD to the equivalent EUR amount.
~~~

**`cu` only selects the unit for currency presentation**; it does not store or look up exchange rates, nor compute a new unit quantity.

Business example: the system already has a price of **100 USD**. To represent the equivalent amount in **EUR**, you must:

1. Determine the source and timestamp of the `USD → EUR` exchange rate per business policy.
2. Compute using an appropriate numeric type (commonly `BigDecimal`).
3. Apply rounding/minor-unit rules appropriate to the result.
4. Explicitly attach `Currency` `EUR` to the converted value.
5. Use an appropriate locale/formatter to **present** that value.

If you skip the conversion step and only change `cu=eur`, the program may display **100 EUR** when the underlying data is still **100 USD**, causing a serious monetary error.

### Use `BigDecimal` for Money

~~~java
import java.math.BigDecimal;
import java.util.Currency;

// This is illustrative modeling data, not a market exchange rate.
BigDecimal amount = new BigDecimal("100.00");
Currency unit = Currency.getInstance("USD");
~~~

`BigDecimal` handles decimal numbers more accurately than `double` for many monetary calculations. However, it also **does not automatically perform exchange-rate conversion** or know accounting rules. Full business design is still required.

## 11. `cu` Codes, Symbols, Fraction Digit Rules, and Locale Providers

### Do Not Confuse ISO Codes with Display Symbols

`USD` and `EUR` are **currency codes**; symbols `$` and `€` are display data. Symbols can vary by locale or by disambiguation rules when multiple currencies share a symbol.

~~~java
Currency currency = Currency.getInstance("EUR");

String code = currency.getCurrencyCode(); // EUR
String symbol = currency.getSymbol(Locale.US);
// symbol depends on the locale's display data.
~~~

For transmitting data between systems, **currency codes** are generally clearer than symbols. A symbol is not a unique identifier across all currencies.

### Fraction Digits Are Not Exchange Rates

`Currency.getDefaultFractionDigits()` returns the default number of decimal digits for a Currency in runtime data, for example **USD is typically 2**, **JPY is typically 0**. That is a minor-unit presentation rule; **it does not mean JPY is 100 times USD** or anything similar.

~~~java
Currency usd = Currency.getInstance("USD");
Currency jpy = Currency.getInstance("JPY");

// Example based on common data:
System.out.println(usd.getDefaultFractionDigits()); // 2
System.out.println(jpy.getDefaultFractionDigits()); // 0
~~~

For payment applications, cross-check rounding rules, fraction digits, and currency data actually supported by the business. Some special currencies may not have conventional fraction digit values.

### Results Can Depend on Locale Data

Java uses locale data providers, typically including **CLDR** data. The version of this data can change across JDKs, and installed providers can affect symbols and formatting patterns. Trimming locale data modules in a custom runtime can also alter formatting capabilities for a specific locale.

**Therefore:** if you want to verify `cu`, prefer reading `getUnicodeLocaleType("cu")` and `Currency.getCurrencyCode()` rather than hardcoding formatted strings containing symbols, spaces, and decimal separators in tests that do not control the provider.

## 12. Application Usage Notes

### Do Not Mutate the Global `Locale` Just to Format One Value

~~~java
// No need to change the JVM-wide default Locale:
Locale requested = Locale.forLanguageTag("en-US-u-cu-eur");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(requested);
~~~

Prefer passing an **explicit `Locale`** to the API that needs it. Calling `Locale.setDefault(...)` changes the JVM default and can affect other code in the same process, especially in multi-user services.

### `Locale` and `Currency` Are Not Places to Store Rapidly Changing State

`Locale` and `Currency` objects describe internationalization properties and currency units. Do not use them as an exchange-rate cache or a place to hold fluctuating prices.

### `NumberFormat` Is Not Guaranteed Thread-Safe

According to the Javadoc, `NumberFormat` instances are generally **not synchronized**. If multiple threads share an instance and perform reads or configuration changes, synchronization must be controlled. The simpler approach is to **create a separate formatter per thread/request** or follow a safe instance-management protocol.

### Validate Currency Decisions Against Business Rules

A user might choose locale `vi-VN-u-cu-usd` to view price quotes in USD. That only specifies **the requested display unit**. The system must still verify:

- Is the transaction currency permitted in that specific market/product?
- What is the original price currency?
- Are exchange rates, taxes, fees, and currency-specific rounding needed?
- Is the display unit consistent with the settlement/stored unit?
- Did the locale come from user input of an untrusted source?

Do not trust a `cu` string from the client as proof of the actual settlement unit. Currency identity must be confirmed from transaction data in business processing.

## 13. Common Mistakes

| Misconception | Correct Explanation |
| --- | --- |
| “`cu` is a country name.” | `cu` selects the currency type; it does not change `getCountry()`. |
| “`en-US-u-cu-eur` means English in Europe.” | The base region remains `US`; it only requests EUR currency. |
| “`cu` performs exchange-rate conversion.” | No; it neither computes nor stores exchange rates. |
| “`getUnicodeLocaleType("cu")` returns `EUR`.” | Usually returns `eur` per tag conventions; the `Currency` code via `getCurrencyCode()` is `EUR`. |
| “`rg` takes precedence over `cu` when choosing currency.” | Per `Currency.getInstance(Locale)`, `cu` **takes precedence** over the implicit currency from `rg`. |
| “A Locale has `cu`, so every i18n API must understand `cu`.” | Support contracts depend on the API/provider; do not generalize blindly. |
| “`Locale.Builder` can validate all ISO currency codes.” | Builder validates syntax; validate runtime support/business rules separately. |
| “`NumberFormat` will print identical symbols on every JDK.” | Patterns/symbols depend on locale and data/providers. |
| “Calling `formatter.setCurrency` automatically updates fraction digits.” | Javadoc explicitly states it does not update min/max fraction digits. |
| “You should use `new Locale("en", "US")` in new Java code.” | That constructor is deprecated in modern Java; use `forLanguageTag`/`Builder` or appropriate factories. |
| “Every Locale tag always implies a currency.” | Some regions have no currency; invalid configurations can also occur. |
| “You can use the `$` symbol instead of ISO 4217 codes in transaction data.” | Symbols can be ambiguous; store explicit currency codes. |

## 14. Self-Check Exercises

### Question 1: What Does `cu` Change?

~~~java
Locale locale = Locale.forLanguageTag("en-US-u-cu-jpy");
~~~

**Answer:** The base locale remains `en-US`, and the `cu` key requests `JPY` currency for supporting APIs. `locale.getCountry()` still returns `US`. There is no automatic conversion from a USD amount to JPY.

### Question 2: Same Region, Different Currency

~~~java
Locale us = Locale.forLanguageTag("en-US");
Locale usEuro = Locale.forLanguageTag("en-US-u-cu-eur");
~~~

What are the `Currency.getInstance(...)` results for the two objects?

**Answer:** `USD` and `EUR` per current standard data. `getCountry()` for both is `US`.

### Question 3: When Both `cu` and `rg` Appear

~~~java
Locale locale = Locale.forLanguageTag(
        "en-US-u-cu-jpy-rg-gbzzzz");
~~~

Which currency takes precedence, and what is the Currency code?

**Answer:** `cu=jpy` takes precedence over the currency implied by `rg=gbzzzz`, so `Currency.getInstance(locale).getCurrencyCode()` is `JPY`.

### Question 4: Reading Extension Values

~~~java
Locale locale = Locale.forLanguageTag("vi-VN-u-cu-usd");
System.out.println(locale.getUnicodeLocaleType("cu"));
~~~

**Answer:** Prints `usd`. This method reads the extension type; if you want the uppercase ISO currency code, use `Currency.getInstance(locale).getCurrencyCode()` and get `USD`.

### Question 5: Has a Number Formatted as EUR Been Converted?

The application has an original price of `100 USD` and calls `NumberFormat.getCurrencyInstance(Locale.forLanguageTag("en-US-u-cu-eur")).format(100)`. Has this calculated the equivalent EUR amount?

**Answer:** **No.** The formatter simply presents the number `100` using the selected currency conventions. Business exchange-rate conversion must be performed before displaying an amount actually priced in EUR.

### Question 6: Choosing a Locale Creation API

When a system has three variables `language="vi"`, `region="VN"`, `currency="USD"` and needs Java 10+ code, how can the Locale be created?

~~~java
var locale = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .setUnicodeLocaleKeyword("cu", "usd")
        .build();
~~~

**Answer:** Correct; `toLanguageTag()` yields `vi-VN-u-cu-usd`. Uses the current builder, without needing deprecated Locale constructors.

### Question 7: What Should Be Tested for `cu`?

**Answer:** Check `getUnicodeLocaleType("cu")`, `Currency.getInstance(locale).getCurrencyCode()`, and when needed `NumberFormat.getCurrencyInstance(locale).getCurrency().getCurrencyCode()`. Do not assume identical `$`/`€` symbol strings with spaces or separators across all providers.

## 15. Summary

- **`cu` is the Unicode locale extension key for `currency type`**, with support expanded in Java 10 via **JEP 314**, and it remains usable in modern Java.
- A tag like **`en-US-u-cu-eur`** keeps the base language/region `en-US` while requesting **EUR** instead of the US region's default currency.
- Create locales with **`Locale.forLanguageTag`** or **`Locale.Builder.setUnicodeLocaleKeyword("cu", "...")`**; read the key with **`getUnicodeLocaleType("cu")`**.
- **`Currency.getInstance(Locale)`** recognizes `cu`; **when both `cu` and `rg` are present, `cu` takes precedence** in determining the currency unit.
- **`NumberFormat.getCurrencyInstance(locale)`** can use that currency in supporting environments, though display styles and symbols depend on the locale/provider.
- **Do not confuse selecting a currency with currency conversion**; `Currency` holds no amount, and `cu` does not change numeric values.
- **Validate Currency codes and business rules**, prefer explicit ISO codes, and account for CLDR data and formatter management in multithreaded applications.

### Official and Current References

1. [OpenJDK — JEP 314: Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314) — origin of `cu`/`rg` support from Java 10.
2. [Java SE 26 — `Currency.getInstance(Locale)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Currency.html#getInstance(java.util.Locale)) — `cu`/`rg` rules and precedence order.
3. [Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html) — language tags, Unicode extensions, `getUnicodeLocaleType`.
4. [Java SE 26 — `Locale.Builder.setUnicodeLocaleKeyword`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html#setUnicodeLocaleKeyword(java.lang.String,java.lang.String)) — creating and modifying Unicode keys.
5. [Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html) — locale extensions, currency formatting, providers, and synchronization.
6. [Unicode UTS #35 — Unicode Currency Identifier](https://unicode.org/reports/tr35/) — definition of the `cu` key in CLDR/LDML.
7. [Oracle — Supported Locales in JDK 26](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html) — supported providers and Unicode locale extensions.
