# Currency: Display Names and Numeric Currency Codes in Java

**Topic:** Java 7 — Locale and Unicode  
**Lesson:** Currency: display names and numeric currency codes  
**Version:** Java 17+; the `java.util.Currency.getDisplayName(Locale)` and `getNumericCode()` APIs added in Java 7 remain **current**. `getNumericCodeAsString()` was added in Java 9 and should be preferred when an exact three-character ISO 4217 numeric code is needed. This content avoids deprecated/legacy techniques; examples compile with JDK 17+ without external libraries.

## 1. Distinguish Three Meanings of "Currency Name"

When software displays a monetary amount to a user, there are typically at least three representations related to **the same currency unit**:

1. **ISO 4217 alphabetic code:** e.g. `USD`, `VND`, `AUD`. This is a three-letter identifier suited for data exchange between systems.
2. **ISO 4217 numeric code:** e.g. `840`, `704`, `036`. This is a three-digit identifier, **not a monetary amount, exchange rate, or fraction-digit count**.
3. **Localized display name:** e.g., USD may be displayed as `US Dollar` for `Locale.US` and `Đô la Mỹ` for a Vietnamese locale depending on the running JDK's localization data.

A fourth representation is the **currency symbol** — `$`, `₫`, `¥`, `€`… — yet symbols can be shared across multiple currencies or vary by locale; never use them as IDs.

**`Currency` describes only the currency unit** (ISO code, name/symbol, minor units); it holds no monetary amount, computes no FX rates, and validates no payment transactions. If an application receives "12.50 USD," the number `12.50` belongs in `BigDecimal` or a dedicated money type, while `USD` identifies the `Currency`.

### 1.1. The Right Way to View the Data

```text
                  A Currency: USD
                         |
      +------------------+--------------------+
      |                  |                    |
getCurrencyCode()  getNumericCode()  getDisplayName(locale)
      |                  |                    |
     "USD"              840          "US Dollar" / "Đô la Mỹ" ...
      |                  |                    |
 alphabetic ID       numeric ID       UI display label
      |
      +-- getSymbol(locale) -> context-dependent symbol
      +-- getDefaultFractionDigits() -> suggested minor units, not FX rate
```

**Lesson focus:** understanding `Currency.getDisplayName(Locale)` and **numeric currency codes**, including leading-zero numeric codes, relationships with `Locale` and Unicode, common formatting/storage pitfalls, and proper API usage in modern applications.

## 2. Currently Supported java.util.Currency APIs

`java.util.Currency` is a `final class` in `java.base`. It manages singleton instances per currency code with no public constructor; obtain instances via `Currency.getInstance(...)` factories.

| Method | Result and meaning | Notes |
| --- | --- | --- |
| `getInstance("USD")` | Gets Currency by ISO 4217 alphabetic code | Code must be supported by JDK; invalid input → exception |
| `getInstance(Locale.US)` | Gets currency tied to locale's country/region | Different from translating names; may return `null` for territories without a currency |
| `getCurrencyCode()` | `String` alphabetic code like `USD` | ID for storage and data exchange |
| `getNumericCode()` | `int` like `36` for AUD | Since Java 7; **drops leading zeros** |
| `getNumericCodeAsString()` | Three-digit `String` like `036` | Since Java 9; **preserves all three digits** |
| `getDisplayName()` | Display name per default `DISPLAY` locale | Since Java 7; depends on global display locale |
| `getDisplayName(Locale locale)` | Display name per specified locale | Prefer for per-request/user context |
| `getSymbol(Locale locale)` | Currency symbol in the specified locale | Symbols are not guaranteed unique |
| `getDefaultFractionDigits()` | Default minor-unit decimal digits | Can return `-1` for pseudo-currencies |
| `getAvailableCurrencies()` | Set of codes known to runtime | May contain obsolete or non-transactable codes |
| `toString()` | ISO 4217 alphabetic code | Not a display name |

**Version milestones:** Java 7 introduced `getNumericCode()`, `getDisplayName()`, and `getDisplayName(Locale)`. `getNumericCodeAsString()` appeared **in Java 9** — projects on Java 17+ should use this modern method when an exact three-character string is needed; do not claim in a Java 7 lesson that `getNumericCodeAsString()` existed in Java 7.

### 2.1. Currency Identity Differs from Linguistic Data

`Currency.getInstance("USD")` carries neither English nor Vietnamese. A name appears only when you query `currency.getDisplayName(locale)`. The same Currency has different names across locales, while code `USD` and numeric code `840` never change when display language changes.

### 2.2. Do Not Instantiate Currency with new

There is no public `new Currency(...)`. To obtain a JDK-recognized currency unit, use:

```java
Currency currency = Currency.getInstance("VND");
```

This is a **snippet** inside a class with `import java.util.Currency;`. `Currency` is designed so each currency code has a single factory-managed instance; never craft or deserialize a fake object instead of using the factory.

## 3. Program 1 — Alphabetic Code, Numeric Code, and Currency Identity

Create file `CurrencyBasicDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyBasicDemo {
  public static void main(String[] args) {
    Currency byCode = Currency.getInstance("USD");
    Currency byCountry = Currency.getInstance(Locale.US);
    System.out.println("code=" + byCode.getCurrencyCode());
    System.out.println("numeric=" + byCode.getNumericCode());
    System.out.println("numeric-text=" + byCode.getNumericCodeAsString());
    System.out.println("same-currency-instance=" + (byCode == byCountry));
    System.out.println("toString-is-code=" + byCode.toString().equals("USD"));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyBasicDemo.java
java CurrencyBasicDemo
```

**Verified stdout:**

```text
code=USD
numeric=840
numeric-text=840
same-currency-instance=true
toString-is-code=true
```

**Explanation:**

- `getInstance("USD")` selects USD directly.
- `getInstance(Locale.US)` looks up the currency for region US; in current data that is USD.
- Both factories return the exact same `Currency` instance for the same code.
- `getCurrencyCode()` returns the alphabetic code; `getNumericCode()` returns an integer; `getNumericCodeAsString()` returns a three-character string.
- `toString()` returns code `USD`; **it does not substitute for `getDisplayName(locale)`** in a multilingual UI.

**Do not assume `getInstance(Locale)` always returns a currency**: some territories have no currency, and runtime data can change over time.

## 4. ISO 4217 Numeric Code: Number 36 Is Not String "036"

This is the most critical pitfall when working with numeric currency codes.

ISO 4217 defines **three-digit numeric currency codes**. Some codes start with `0`. Yet an `int` does not retain leading padding: `036` as an integer has value `36`.

Common examples:

| Alphabetic code | Text ISO 4217 numeric code | `getNumericCode()` | `getNumericCodeAsString()` |
| --- | --- | ---: | --- |
| `USD` | `840` | `840` | `"840"` |
| `VND` | `704` | `704` | `"704"` |
| `AUD` | `036` | `36` | `"036"` |
| `JPY` | `392` | `392` | `"392"` |
| `EUR` | `978` | `978` | `"978"` |
| `KWD` | `414` | `414` | `"414"` |
| `XXX` | `999` | `999` | `"999"` |

**The table shows specific codes supported by the tested JDK; any catalog of currencies and country assignments must follow current ISO/JDK updates.** Never hardcode a static table of world currencies permanently.

### 4.1. When to Use int vs. String?

- If an internal API truly defines numeric currency ID as an **integer** and does not require leading zeros, `getNumericCode()` can work.
- If an exchange protocol or database schema requires **exact three ISO digits**, use `getNumericCodeAsString()`.
- On legacy Java 7/8 environments that must be supported, you can zero-pad via `String.format(Locale.ROOT, "%03d", getNumericCode())`; this lesson targets Java 17+, so **legacy workarounds are unnecessary**.
- Never compute `036 + 1` as "the next currency": numeric codes are **identifiers**, not arithmetic sequences.
- Never equate currency numeric codes with ISO 3166 numeric country codes; despite historical ties, **they are two distinct identifier sets**.

### 4.2. Program 2 — Preserving Leading Zeros

Create `CurrencyLeadingZeroDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyLeadingZeroDemo {
  public static void main(String[] args) {
    Currency aud = Currency.getInstance("AUD");
    Currency usd = Currency.getInstance("USD");
    Currency vnd = Currency.getInstance("VND");
    System.out.println("AUD-int=" + aud.getNumericCode());
    System.out.println("AUD-string=" + aud.getNumericCodeAsString());
    System.out.println("USD-string=" + usd.getNumericCodeAsString());
    System.out.println("VND-string=" + vnd.getNumericCodeAsString());
    System.out.println("zero-pad-match=" +
        aud.getNumericCodeAsString().equals(String.format(Locale.ROOT, "%03d", aud.getNumericCode())));
    System.out.println("all-three-digits=" +
        (aud.getNumericCodeAsString().matches("[0-9]{3}") &&
         usd.getNumericCodeAsString().matches("[0-9]{3}")));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyLeadingZeroDemo.java
java CurrencyLeadingZeroDemo
```

**Verified stdout:**

```text
AUD-int=36
AUD-string=036
USD-string=840
VND-string=704
zero-pad-match=true
all-three-digits=true
```

**Why does this matter?** If one system sends `"036"` and the receiver parses it as an `int` then serializes it back as `"36"`, the identifier violates the fixed-width three-digit ISO schema. In XML/JSON, keep numeric codes as **strings** when fixed width is required, and never confuse the three-digit string with a monetary amount.

### 4.3. Avoid Default-Locale Dependence When Formatting Numeric IDs

`String.format("%03d", n)` can be affected by default locale formatting. If manual formatting is ever needed, pass `Locale.ROOT`. On Java 17+, prefer `getNumericCodeAsString()`: it is concise, matches the contract, and does not depend on the system's default display locale.

## 5. getDisplayName(Locale): Names Matching the UI Language

`Currency.getDisplayName(Locale locale)` returns a currency name **suitable for display** in the requested locale. For example, USD can appear differently in English vs. Vietnamese.

**What the API guarantees:** an appropriate display name for the locale if data exists; otherwise **it falls back to the ISO 4217 alphabetic code**. The API does not promise that any exact text string remains identical across all JDKs, locale providers, or years.

### 5.1. Program 3 — Viewing USD Names in English and Vietnamese

Create `CurrencyDisplayNamesDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyDisplayNamesDemo {
  public static void main(String[] args) {
    Currency usd = Currency.getInstance("USD");
    Locale english = Locale.US;
    Locale vietnamese = Locale.forLanguageTag("vi-VN");
    String en = usd.getDisplayName(english);
    String vi = usd.getDisplayName(vietnamese);
    System.out.println("english-name=" + en);
    System.out.println("vietnamese-name=" + vi);
    System.out.println("both-nonempty=" + (!en.isBlank() && !vi.isBlank()));
    System.out.println("identifier-unchanged=" + usd.getCurrencyCode().equals("USD"));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyDisplayNamesDemo.java
java CurrencyDisplayNamesDemo
```

**Verified stdout on a JDK with Vietnamese CLDR data:**

```text
english-name=US Dollar
vietnamese-name=Đô la Mỹ
both-nonempty=true
identifier-unchanged=true
```

**Important:** those two display-name lines are **outputs from the JDK's locale dataset in that test run**, not hardcoded constants to assert across every version. If JDK/CLDR updates terminology, spelling, diacritics, or localization style, the wording can change while the API remains correct. Avoid unit tests like `assertEquals("Đô la Mỹ", usd.getDisplayName(vi))` unless you pin the locale data version and specifically intend to test that data.

### 5.2. Do Not Infer Currency from Display Language

`Locale.forLanguageTag("vi-VN")` may be a Vietnamese user's display locale, yet that user can still pay in USD. Thus:

```java
Currency chargeCurrency = Currency.getInstance("USD");
String label = chargeCurrency.getDisplayName(Locale.forLanguageTag("vi-VN"));
```

is right when you want to **display USD in Vietnamese**. Calling `Currency.getInstance(Locale.forLanguageTag("vi-VN"))` instead selects **VND by region**—that **changes the currency unit**, rather than translating the name.

### 5.3. Display Names Are Not Durable Identifiers

Never store "US Dollar" or "Đô la Mỹ" as a database or payment-routing key. Strings can vary due to:

- Language, region, variant, or Unicode extensions in the locale.
- CLDR translations and JDK/locale data patches.
- Runtime locale provider selection.
- Fallbacks when translations are missing.
- Product copywriting/UI requirements.

Persist `currency.getCurrencyCode()`, and compute display labels in the UI/presentation layer for the user's language.

## 6. No-Arg getDisplayName() and the Default DISPLAY Locale

The no-argument overload:

```java
currency.getDisplayName()
```

is equivalent per Javadoc to:

```java
currency.getDisplayName(Locale.getDefault(Locale.Category.DISPLAY))
```

Likewise, `getSymbol()` uses the **default DISPLAY locale**, which need not match `Locale.Category.FORMAT`. The two categories have different roles:

- `DISPLAY`: names displayed in the UI.
- `FORMAT`: conventions for formatting numbers, dates, and money.

### 6.1. Program 4 — Two Independent Default Locale Categories

Create `CurrencyDisplayDefaultDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyDisplayDefaultDemo {
  public static void main(String[] args) {
    Locale originalDisplay = Locale.getDefault(Locale.Category.DISPLAY);
    Locale originalFormat = Locale.getDefault(Locale.Category.FORMAT);
    try {
      Locale.setDefault(Locale.Category.DISPLAY, Locale.US);
      Locale.setDefault(Locale.Category.FORMAT, Locale.FRANCE);
      Currency usd = Currency.getInstance("USD");
      System.out.println("display-uses-display-category=" +
          usd.getDisplayName().equals(usd.getDisplayName(Locale.US)));
      System.out.println("symbol-uses-display-category=" +
          usd.getSymbol().equals(usd.getSymbol(Locale.US)));
      System.out.println("format-category-remains-france=" +
          Locale.getDefault(Locale.Category.FORMAT).equals(Locale.FRANCE));
      System.out.println("currency-code-stable=" + usd.getCurrencyCode().equals("USD"));
    } finally {
      Locale.setDefault(Locale.Category.DISPLAY, originalDisplay);
      Locale.setDefault(Locale.Category.FORMAT, originalFormat);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyDisplayDefaultDemo.java
java CurrencyDisplayDefaultDemo
```

**Verified stdout:**

```text
display-uses-display-category=true
symbol-uses-display-category=true
format-category-remains-france=true
currency-code-stable=true
```

**Production warning:** `Locale.setDefault(...)` mutates global JVM state and can affect other threads/requests. This demo runs in a single test process and **restores defaults in `finally`**. In multi-user applications, pass `Locale` **explicitly per request** to `getDisplayName(locale)` and formatters instead of mutating the global default inside request handlers.

### 6.2. What Is Locale.ROOT Used For?

`Locale.ROOT` is useful for language-neutral machine formatting/string processing (such as zero-padding IDs). It does **not** mean an immutable standard English display name. To display to US English users, pass `Locale.US`; for Vietnam, pass `Locale.forLanguageTag("vi-VN")`.

## 7. Regional Locales and Unicode Extensions: cu and rg

`Currency.getInstance(Locale)` defaults to selecting a unit by the locale's **country/region**. However, Unicode locale extensions can override that result:

- `u-cu-usd`: currency override, requesting USD.
- `u-rg-uszzzz`: region override, e.g., effective region US when supported by data.
- When **both `cu` and `rg`** are present, currency from `cu` takes precedence when resolving `Currency`.

**Do not confuse:** `getDisplayName(locale)` uses the locale to obtain a display name, whereas `Currency.getInstance(locale)` uses the locale to resolve a `Currency`. The two methods answer different questions.

### 7.1. Program 5 — Unicode cu Takes Precedence Over rg

Create `CurrencyUnicodeExtensionDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyUnicodeExtensionDemo {
  public static void main(String[] args) {
    Locale vietnam = Locale.forLanguageTag("vi-VN");
    Locale chooseUsd = Locale.forLanguageTag("vi-VN-u-cu-usd");
    Locale regionUs = Locale.forLanguageTag("vi-VN-u-rg-uszzzz");
    Locale both = Locale.forLanguageTag("vi-VN-u-cu-jpy-rg-uszzzz");
    System.out.println("country-currency=" + Currency.getInstance(vietnam).getCurrencyCode());
    System.out.println("cu-override=" + Currency.getInstance(chooseUsd).getCurrencyCode());
    System.out.println("rg-override=" + Currency.getInstance(regionUs).getCurrencyCode());
    System.out.println("cu-wins-over-rg=" + Currency.getInstance(both).getCurrencyCode());
    System.out.println("selected-name-localized=" +
        !Currency.getInstance(both).getDisplayName(vietnam).isBlank());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyUnicodeExtensionDemo.java
java CurrencyUnicodeExtensionDemo
```

**Verified stdout:**

```text
country-currency=VND
cu-override=USD
rg-override=USD
cu-wins-over-rg=JPY
selected-name-localized=true
```

**Explaining each case:**

1. `vi-VN` → by region VN, defaults to VND.
2. `vi-VN-u-cu-usd` → explicit currency USD, even though language/country remain vi/VN.
3. `vi-VN-u-rg-uszzzz` → effective region override US, defaults to USD.
4. `vi-VN-u-cu-jpy-rg-uszzzz` → both present, `cu=jpy` wins, yielding JPY.

In business logic, when a request explicitly specifies `USD` in a dedicated field, **never re-derive it** from locale and overwrite it. Unicode extensions can express a presentation or currency preference, while **which currency to charge** must follow the business contract.

### 7.2. BCP 47 and Untrusted Input

`Locale.forLanguageTag(tag)` parses a language tag, yet merely parsing does not mean the tag carries valid country/currency data or is accepted by the application. Validate against a supported locale allowlist/policy; never treat a user locale string as proof of authorization or jurisdiction.

For a locale lacking a valid country, `Currency.getInstance(locale)` throws `IllegalArgumentException`; for a territory with no currency, it returns `null`. Those two outcomes **are distinct**.

## 8. Identifying Invalid Input: NullPointerException and IllegalArgumentException

`Currency.getInstance(String currencyCode)` accepts JDK-supported alphabetic codes. Common invalid inputs:

- `"usd"`: invalid format/case when the contract requires uppercase ISO alphabetic codes.
- `"840"`: this is a **numeric code**, not the alphabetic parameter expected by `getInstance(String)`.
- `"US"`: fewer than three letters.
- `"ZZZ"`: not a code supported by the tested JDK.
- `null`: throws `NullPointerException`.
- `Currency.getInstance((Locale)null)`: throws `NullPointerException`.
- `usd.getDisplayName(null)`: throws `NullPointerException`.
- Locale with unsupported country `ZZ`: `IllegalArgumentException` when looking up Currency.

**Do not call `Currency.getInstance("840")` to "reverse-lookup" a numeric code.** That factory accepts **alphabetic codes**, not numeric code strings. If an incoming protocol sends numeric codes, the application needs a managed, versioned mapping with a clear policy for unrecognized or retired codes.

### 8.1. Program 6 — Testing Error Groups Explicitly

Create `CurrencyInputErrorsDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyInputErrorsDemo {
  public static void main(String[] args) {
    int invalidCodes = 0;
    for (String code : new String[]{"usd", "840", "US", "ZZZ"}) {
      try { Currency.getInstance(code); }
      catch (IllegalArgumentException ex) { invalidCodes++; }
    }
    boolean nullCode = false, nullLocale = false, nullDisplay = false, invalidCountry = false;
    try { Currency.getInstance((String) null); }
    catch (NullPointerException ex) { nullCode = true; }
    try { Currency.getInstance((Locale) null); }
    catch (NullPointerException ex) { nullLocale = true; }
    try { Currency.getInstance("USD").getDisplayName(null); }
    catch (NullPointerException ex) { nullDisplay = true; }
    try { Currency.getInstance(Locale.forLanguageTag("en-ZZ")); }
    catch (IllegalArgumentException ex) { invalidCountry = true; }
    System.out.println("invalid-codes=" + invalidCodes);
    System.out.println("null-code-rejected=" + nullCode);
    System.out.println("null-locale-rejected=" + nullLocale);
    System.out.println("null-display-rejected=" + nullDisplay);
    System.out.println("unsupported-country-rejected=" + invalidCountry);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyInputErrorsDemo.java
java CurrencyInputErrorsDemo
```

**Verified stdout:**

```text
invalid-codes=4
null-code-rejected=true
null-locale-rejected=true
null-display-rejected=true
unsupported-country-rejected=true
```

### 8.2. Catch Specific Exceptions; Never Turn Every Error into USD

An anti-pattern:

```java
try {
    return Currency.getInstance(rawCode);
} catch (Exception ignored) {
    return Currency.getInstance("USD");
}
```

This is a **wrong snippet** if `rawCode` specifies a transaction currency: invalid input silently turns into USD, risking charges in the wrong unit. Return a validation error requiring valid input; fall back to a default currency only if the business contract explicitly allows a default.

### 8.3. Error Messages Need Not Expose Internals

An API can return `{"error":"UNSUPPORTED_CURRENCY_CODE"}` or equivalent. Never leak full classpaths, internal JVM locale data paths, stack traces, or environment configs in public responses. Logs may record the error classification while bounding input length and omitting sensitive payloads.

## 9. Numeric Code Is Unrelated to Fraction Digits

`Currency.getDefaultFractionDigits()` returns **default ISO 4217 minor units**, completely unrelated to `getNumericCode()`.

Examples:

| Currency | Numeric code | Default fraction digits | Meaning |
| --- | ---: | ---: | --- |
| USD | 840 | 2 | Typically 1 USD = 100 cents |
| JPY | 392 | 0 | Yen typically has no fractional minor-unit digits |
| KWD | 414 | 3 | Three decimal digits per ISO minor unit |
| XXX | 999 | -1 | Pseudo-code / no defined minor unit |

These values reflect tested data. Never use minor units to **infer exchange rates**, never assume every settlement service enforces the default precision, and note that cash/rounding rules in some markets can differ from ISO minor units.

### 9.1. Program 7 — Fraction Digits and Pseudo-Currency XXX

Create `CurrencyFractionDemo.java`:

```java
import java.util.Currency;
public class CurrencyFractionDemo {
  public static void main(String[] args) {
    Currency usd = Currency.getInstance("USD");
    Currency jpy = Currency.getInstance("JPY");
    Currency kwd = Currency.getInstance("KWD");
    Currency none = Currency.getInstance("XXX");
    System.out.println("USD-digits=" + usd.getDefaultFractionDigits());
    System.out.println("JPY-digits=" + jpy.getDefaultFractionDigits());
    System.out.println("KWD-digits=" + kwd.getDefaultFractionDigits());
    System.out.println("XXX-digits=" + none.getDefaultFractionDigits());
    System.out.println("XXX-numeric=" + none.getNumericCodeAsString());
    System.out.println("numeric-is-not-fraction-digits=" +
        (usd.getNumericCode() != usd.getDefaultFractionDigits()));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyFractionDemo.java
java CurrencyFractionDemo
```

**Verified stdout:**

```text
USD-digits=2
JPY-digits=0
KWD-digits=3
XXX-digits=-1
XXX-numeric=999
numeric-is-not-fraction-digits=true
```

**Explanation:** `XXX` is the ISO special/pseudo currency code indicating no specific currency. The runtime knowing `XXX` does not make it valid for transactions; if business allows only USD/EUR/VND, enforce an **explicit allowlist**. If `getDefaultFractionDigits()==-1`, never blindly call `setScale(-1)` as a currency rule.

### 9.2. Why Not Assume Every Currency Has Two Decimal Digits?

Many UI demos printing `$12.34` mislead beginners into thinking every currency has 2 decimal places. That is false: `JPY` defaults to 0, `KWD` to 3, and pseudo-currencies can return `-1`. Applications also have domain-specific precision, rounding, and settlement constraints.

## 10. getSymbol(Locale) Differs from getDisplayName(Locale)

A Currency can have:

- Alphabetic code: `USD`.
- Numeric code: `840`.
- Name: `US Dollar`/`Đô la Mỹ` depending on locale.
- Symbol: e.g. `$`/`US$` depending on locale and currency symbol localization.

`currency.getSymbol(locale)` returns the **symbol appropriate** for the locale; Javadoc states that if no symbol can be determined, **it falls back to the ISO 4217 code**. `currency.getDisplayName(locale)` also falls back to the code if no suitable display name exists. However, the two methods serve different UI purposes.

**Never use symbols as identifiers:** `$` can represent USD, CAD, AUD, and several other currencies depending on context. When printing transaction histories or contracts, include the `USD` code as well when ambiguity must be avoided.

### 10.1. Do Not Assume a Fixed English Name

Even within English, naming can vary by regional English locale, CLDR data sources, evolving conventions, and JDK versions. In Vietnamese, Unicode accents, capitalization, spacing, and phrasing can change. **Do not write tests asserting exact translation spelling when the real goal is verifying currency codes and the localization pipeline.**

### 10.2. Unicode and Fonts

Symbols like `₫`, `€`, and `¥` require fonts with matching glyphs. An app may show boxes/tofu if the font lacks support. That is a **font rendering** issue, not `Currency.getCurrencyCode`. Localized names may contain multiple Unicode code points, combining marks, or non-Latin scripts; never truncate labels by UTF-8 byte length or assume `String.length()` equals the number of user-visible characters.

## 11. NumberFormat.getCurrencyInstance and Currency.setCurrency

`NumberFormat.getCurrencyInstance(locale)` creates a currency formatter using the specified **FORMAT locale** conventions. A formatter holds currency settings, grouping, decimal separator, prefix/suffix, fraction digits, and so forth. Display names are a **separate** operation: `currency.getDisplayName(locale)`.

### 11.1. Pitfall: setCurrency Does Not Necessarily Update Fraction Digits

A `NumberFormat` created from `Locale.US` may start with min/max fraction digits of 2. If you call `setCurrency(JPY)`, the `DecimalFormat.setCurrency` Javadoc notes that it **does not automatically update minimum/maximum fraction digits**. To render JPY with zero decimals, configure the fraction-digit policy explicitly.

### 11.2. Program 8 — Separating Currency Unit and Formatter Precision

Create `CurrencyFormatDemo.java`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;
public class CurrencyFormatDemo {
  public static void main(String[] args) {
    NumberFormat formatter = NumberFormat.getCurrencyInstance(Locale.US);
    Currency jpy = Currency.getInstance("JPY");
    int fractionBefore = formatter.getMaximumFractionDigits();
    formatter.setCurrency(jpy);
    int afterCurrencyChange = formatter.getMaximumFractionDigits();
    formatter.setMinimumFractionDigits(0);
    formatter.setMaximumFractionDigits(0);
    formatter.setRoundingMode(RoundingMode.HALF_EVEN);
    String rendered = formatter.format(new BigDecimal("1234"));
    System.out.println("usd-locale-fractions=" + fractionBefore);
    System.out.println("setCurrency-keeps-max-fractions=" + (fractionBefore == afterCurrencyChange));
    System.out.println("configured-jpy-digits=" + (formatter.getMaximumFractionDigits() == 0));
    System.out.println("formatted-nonempty=" + !rendered.isBlank());
    System.out.println("currency-code=" + formatter.getCurrency().getCurrencyCode());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyFormatDemo.java
java CurrencyFormatDemo
```

**Verified stdout with JDK's default locale data:**

```text
usd-locale-fractions=2
setCurrency-keeps-max-fractions=true
configured-jpy-digits=true
formatted-nonempty=true
currency-code=JPY
```

**Note:** the `2` on the first line is the default for `Locale.US` currency format on the tested JDK. Do not assert that every locale/JDK always defaults to two fraction digits. The demo avoids printing the literal `rendered` string because separators, symbols, currency placement, and nonbreaking spaces vary with formatter data.

### 11.3. Never Share a Mutable NumberFormat Across Threads

`NumberFormat`/`DecimalFormat` hold mutable state and **are not thread-safe by default**. Never cache a global `NumberFormat` and call `setCurrency`/`format` concurrently across requests. Create formatters per request, per appropriately scoped thread, or via an immutable strategy.

**`Currency` is a currency-code metadata object, unlike `NumberFormat`**; do not confuse Currency's safety with formatter synchronization.

## 12. BigDecimal for Monetary Amounts: Currency Does Not Store Amounts

For financial values, use `BigDecimal` constructed from **decimal strings**, or an appropriate money library. Binary floating-point types like `double` cannot represent common decimal fractions like `0.1` exactly.

Example:

```java
BigDecimal amount = new BigDecimal("0.10").add(new BigDecimal("0.20"));
```

produces exact decimal `0.30`. Still, never blindly add USD to JPY: **currency units must be verified** at the domain layer, along with rounding/scale policies tied to payment contracts.

### 12.1. Program 9 — Scaling by Minor Units and Failing Fast

Create `CurrencyBigDecimalDemo.java`:

```java
import java.math.*;
import java.util.Currency;
public class CurrencyBigDecimalDemo {
  static BigDecimal scaled(String raw, Currency currency) {
    int digits = currency.getDefaultFractionDigits();
    if (digits < 0) throw new IllegalArgumentException("undefined currency minor unit");
    return new BigDecimal(raw).setScale(digits, RoundingMode.UNNECESSARY);
  }
  public static void main(String[] args) {
    Currency usd = Currency.getInstance("USD");
    BigDecimal sum = scaled("0.10", usd).add(scaled("0.20", usd));
    boolean excessRejected = false, pseudoRejected = false;
    try { scaled("12.345", usd); } catch (ArithmeticException ex) { excessRejected = true; }
    try { scaled("1", Currency.getInstance("XXX")); }
    catch (IllegalArgumentException ex) { pseudoRejected = true; }
    System.out.println("exact-sum=" + sum.toPlainString());
    System.out.println("excess-fraction-rejected=" + excessRejected);
    System.out.println("pseudo-minor-unit-rejected=" + pseudoRejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyBigDecimalDemo.java
java CurrencyBigDecimalDemo
```

**Verified stdout:**

```text
exact-sum=0.30
excess-fraction-rejected=true
pseudo-minor-unit-rejected=true
```

**Explanation:**

- `BigDecimal("0.10")` and `BigDecimal("0.20")` add cleanly to `0.30`.
- `RoundingMode.UNNECESSARY` rejects input whose fractional digits would lose precision rather than silently truncating.
- `XXX` has `-1` fraction digits, so the helper throws instead of blindly calling `setScale(-1)`.

This is a **strict policy example**: some systems permit higher precision in internal calculations and round only at settlement. That is valid when explicitly defined by the domain. Do not treat `getDefaultFractionDigits` as an unbreakable rule for every industry or payment rail.

### 12.2. Currency Does Not Support FX Conversion

`BigDecimal("100.00")` USD and `BigDecimal("100.00")` EUR do not have the same economic value. Never combine amounts across different currency units directly. FX conversion requires exchange rates, rate sources, pricing timestamps, spreads, fees, precision, and reconciliation policies.

## 13. Validating Currency Codes in Two Layers

A string matching `[A-Z]{3}` **is not guaranteed to be a JDK-recognized ISO code**. A JDK-recognized code **is not guaranteed to be accepted for payment by business rules**. Separate clearly:

1. **Syntax:** exact three uppercase Latin letters.
2. **Recognition:** `Currency.getInstance(code)` accepts it.
3. **Business allowlist:** permitted in current operations?
4. **Scope/availability:** region, PSP, payment method, effective date, version, user account, etc. as required.

Never treat `Currency.getAvailableCurrencies()` as an auto-allow-all list, as it can contain obsolete or pseudo codes.

### 13.1. Program 10 — Allowlist Protecting Business Logic

Create `CurrencyCodeGuardDemo.java`:

```java
import java.util.*;
public class CurrencyCodeGuardDemo {
  static Currency accepted(String raw) {
    if (raw == null || !raw.matches("[A-Z]{3}"))
      throw new IllegalArgumentException("expected 3 uppercase letters");
    Currency currency = Currency.getInstance(raw);
    if (!Set.of("USD", "EUR", "VND").contains(currency.getCurrencyCode()))
      throw new IllegalArgumentException("currency not accepted by business");
    return currency;
  }
  public static void main(String[] args) {
    boolean acceptedUsd = accepted("USD").getNumericCodeAsString().equals("840");
    int rejected = 0;
    for (String raw : new String[]{"usd", "840", "ZZZ", "XXX", "US", null}) {
      try { accepted(raw); } catch (IllegalArgumentException ex) { rejected++; }
    }
    System.out.println("accepted-usd=" + acceptedUsd);
    System.out.println("rejected-inputs=" + rejected);
    System.out.println("supported-vnd=" + accepted("VND").getCurrencyCode().equals("VND"));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyCodeGuardDemo.java
java CurrencyCodeGuardDemo
```

**Verified stdout:**

```text
accepted-usd=true
rejected-inputs=6
supported-vnd=true
```

**Why reject `XXX` even though `Currency.getInstance` accepts it?** `XXX` represents the absence of a specific currency; it is inappropriate as a charge unit under this illustrative policy. A company operating with other currencies uses a different allowlist; do not copy `USD/EUR/VND` as "the global valid ISO list."

### 13.2. Should `"usd"` Input Be Uppercased Automatically?

It depends on the protocol. If the API documents case-insensitive input, normalize via `raw.trim().toUpperCase(Locale.ROOT)` **before validation**, while defining whitespace handling, Unicode lookalikes, and security policy. If the API demands canonical ISO codes, rejecting non-canonical input prevents ambiguity.

**Never use `toUpperCase()` without `Locale.ROOT`** in identifier logic that could be altered by the server's default language rules.

## 14. getAvailableCurrencies: Runtime Catalog Does Not Mean Active Catalog

`Currency.getAvailableCurrencies()` returns a `Set<Currency>` of currencies known to the JDK. Per Javadoc, this set **may include obsolete ISO 4217 codes**. Modifying the returned set **does not alter the runtime's internal set of currencies**.

This matters when building a currency dropdown:

- **Do not** display the entire set unfiltered.
- **Do not** assume fixed iteration order.
- **Do not** hardcode the current count as a constant in unit tests.
- **Do not** equate "runtime knows the code" with "able to transact in the code."
- **Do not** build a payment system solely from numeric codes and JDK data.
- For a truly active catalog, use a data source and version explicitly governed by business/PSP/ISO rules.

### 14.1. Program 11 — Modifying the Returned Set Does Not Mutate the Registry

Create `CurrencyAvailableSetDemo.java`:

```java
import java.util.*;
public class CurrencyAvailableSetDemo {
  public static void main(String[] args) {
    Set<Currency> localCopy = Currency.getAvailableCurrencies();
    boolean usdPresent = localCopy.contains(Currency.getInstance("USD"));
    boolean xxxPresent = localCopy.contains(Currency.getInstance("XXX"));
    localCopy.clear();
    Set<Currency> fresh = Currency.getAvailableCurrencies();
    System.out.println("USD-in-available=" + usdPresent);
    System.out.println("XXX-in-available=" + xxxPresent);
    System.out.println("copy-cleared=" + localCopy.isEmpty());
    System.out.println("fresh-still-has-USD=" + fresh.contains(Currency.getInstance("USD")));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyAvailableSetDemo.java
java CurrencyAvailableSetDemo
```

**Verified stdout:**

```text
USD-in-available=true
XXX-in-available=true
copy-cleared=true
fresh-still-has-USD=true
```

**Note:** `clear()` is called only on **the returned set copy** to illustrate the API; in real applications, keep an immutable/sorted copy when building UIs. There is no business reason to call `clear()` on every request.

### 14.2. Do Not Naively Build a Numeric→Alphabetic Reverse Map

ISO 4217 numeric codes are identifiers, yet mapping requires data-version/time context and can involve pseudo or obsolete codes. Building `Map<Integer,Currency>` automatically from all of `getAvailableCurrencies()` can miss historical collisions or retired currencies. Maintain an explicit, versioned, reviewed mapping when converting numeric codes to alphabetic codes.

## 15. Region and Language in Locale: Two Different Things

With `Currency.getInstance(Locale)`:

- The **region** (`VN`, `US`, `JP`) chooses the currency (absent `cu`/`rg` overrides).
- The **language** (`en`, `vi`, `fr`) does not change the territory's currency.
- When calling `currency.getDisplayName(locale)`, the **language** and display locale conventions choose the localized text.

### 15.1. Program 12 — Same VN Region, Two Languages

Create `CurrencyRegionAndLanguageDemo.java`:

```java
import java.util.Currency;
import java.util.Locale;
public class CurrencyRegionAndLanguageDemo {
  public static void main(String[] args) {
    Locale vietEnglish = Locale.forLanguageTag("en-VN");
    Locale vietVietnamese = Locale.forLanguageTag("vi-VN");
    Currency a = Currency.getInstance(vietEnglish);
    Currency b = Currency.getInstance(vietVietnamese);
    Locale antarctica = Locale.forLanguageTag("en-AQ");
    System.out.println("same-region-ignores-language=" + (a == b));
    System.out.println("same-VND-code=" + a.getCurrencyCode().equals("VND"));
    System.out.println("no-currency-AQ=" + (Currency.getInstance(antarctica) == null));
    System.out.println("locale-display-uses-specified-language=" +
        !a.getDisplayName(vietVietnamese).isBlank());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyRegionAndLanguageDemo.java
java CurrencyRegionAndLanguageDemo
```

**Verified stdout:**

```text
same-region-ignores-language=true
same-VND-code=true
no-currency-AQ=true
locale-display-uses-specified-language=true
```

**Do not interpret `no-currency-AQ` as meaning every territory has a currency code:** Javadoc explicitly notes that territories without a currency, such as Antarctica, can return `null`. Calling `Currency.getInstance(locale).getCurrencyCode()` directly without a null check will cause an NPE. In production, handle missing country, unsupported country, and no-currency territory cases.

### 15.2. Country Assignments Change Over Time

Countries can change currencies. The `Currency.getInstance(Locale)` Javadoc notes results may change over time. Never use this method to reconstruct historical "legal tender in country X on date Y" without historical/effective-date tables. Persist the explicit currency code on **every transaction**.

## 16. Unicode: Display Names Are Natural-Language Text, Not IDs

Names like `Đô la Mỹ` contain accented Unicode characters, unlike machine code `USD`. When storing or transmitting UI strings:

- Use UTF-8 encoding for I/O and JSON.
- Do not assume strings are pure ASCII.
- Never classify currencies by comparing display names or casefolding.
- If normalization is needed for UI text comparison, use `java.text.Normalizer` with an intentional normalization form; **never make display names primary keys**.
- Never slice strings by byte count or UTF-16 code units thinking that equals grapheme clusters.
- For Arabic, Hindi, or Vietnamese symbols/names, rely on proper UI layout, fonts, and bidi support.
- Verify font fallback; JDK/CLDR translations can change across versions.

### 16.1. Program 13 — Unicode Normalization Does Not Change Currency Identity

Create `CurrencyUnicodeNormalizationDemo.java`:

```java
import java.text.Normalizer;
import java.util.Currency;
import java.util.Locale;
public class CurrencyUnicodeNormalizationDemo {
  public static void main(String[] args) {
    Currency eur = Currency.getInstance("EUR");
    Locale french = Locale.FRANCE;
    String name = eur.getDisplayName(french);
    String normalized = Normalizer.normalize(name, Normalizer.Form.NFC);
    System.out.println("localized-name-present=" + !name.isBlank());
    System.out.println("normalized-is-nfc=" + Normalizer.isNormalized(normalized, Normalizer.Form.NFC));
    System.out.println("name-not-currency-identity=" + eur.getCurrencyCode().equals("EUR"));
    System.out.println("numeric-not-display-text=" + eur.getNumericCodeAsString().equals("978"));
    System.out.println("unicode-codepoints-positive=" + (normalized.codePointCount(0, normalized.length()) > 0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyUnicodeNormalizationDemo.java
java CurrencyUnicodeNormalizationDemo
```

**Verified stdout:**

```text
localized-name-present=true
normalized-is-nfc=true
name-not-currency-identity=true
numeric-not-display-text=true
unicode-codepoints-positive=true
```

**Limits:** this program only proves the normalization form of the resulting string and that `EUR/978` metadata does not depend on localized names. It **does not** prove every language has a specific translation, or that `String.length()` equals visible graphemes.

### 16.2. Need Exact Brand-Approved Names?

If a product mandates specific copywriting (e.g., short friendly names, catalog labels, or contract wording), maintain versioned translation resources or an ICU message catalog, while **still storing Currency codes** as identifiers and keeping mappings clear. `getDisplayName(locale)` fits general names from JDK locale data, not every legal or marketing requirement.

## 17. Combining Amount and Currency in a Value Object

A clean, low-bug way to represent money is separating **amount** and **currency** into two immutable fields, verifying matching units before adding.

In Java 17, a `record` keeps this logic well-scoped. `Currency` performs no arithmetic itself; the record enforces domain invariants cleanly.

### 17.1. Program 14 — Money Record Checking Currency Mismatch

Create `CurrencyMoneyRecordDemo.java`:

```java
import java.math.*;
import java.util.*;
public class CurrencyMoneyRecordDemo {
  record Money(BigDecimal amount, Currency currency) {
    Money {
      Objects.requireNonNull(amount, "amount");
      Objects.requireNonNull(currency, "currency");
    }
    Money plus(Money other) {
      Objects.requireNonNull(other, "other");
      if (!currency.equals(other.currency))
        throw new IllegalArgumentException("currency mismatch");
      return new Money(amount.add(other.amount), currency);
    }
    String machineCode() { return currency.getCurrencyCode(); }
  }
  public static void main(String[] args) {
    Money first = new Money(new BigDecimal("10.25"), Currency.getInstance("USD"));
    Money second = new Money(new BigDecimal("0.75"), Currency.getInstance("USD"));
    Money sum = first.plus(second);
    boolean mismatch = false;
    try { first.plus(new Money(BigDecimal.ONE, Currency.getInstance("JPY"))); }
    catch (IllegalArgumentException ex) { mismatch = true; }
    System.out.println("sum=" + sum.amount().toPlainString());
    System.out.println("unit=" + sum.machineCode());
    System.out.println("numeric-id=" + sum.currency().getNumericCodeAsString());
    System.out.println("mixed-currencies-rejected=" + mismatch);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyMoneyRecordDemo.java
java CurrencyMoneyRecordDemo
```

**Verified stdout:**

```text
sum=11.00
unit=USD
numeric-id=840
mixed-currencies-rejected=true
```

**Proper interpretation:** in this example, `Money.plus` permits adding only two amounts with the same `Currency`, without converting JPY to USD. The record does not automatically enforce fraction digits, non-negativity, or currency allowlists; add those validations in constructors or use cases per business contract.

### 17.2. Recommended JSON/API Response

Example principled payload:

```json
{
  "amount": "11.00",
  "currency": "USD",
  "numericCurrencyCode": "840",
  "display": {
    "locale": "vi-VN",
    "currencyName": "Đô la Mỹ"
  }
}
```

**Sample data**; `display.currencyName` is illustrative and may change across data/locale versions. Prefer `"amount"` as a decimal string or minor-unit integer per API contract, `"currency"` as the alphabetic ISO code, and `"numericCurrencyCode"` as a **three-digit string** to preserve leading zeros. Never allow clients to pass back `display.currencyName` as a currency ID.

### 17.3. Database Schema

A common layout:

```text
payment_amount_decimal  DECIMAL(...)     -- or minor units per contract
currency_code_alpha     CHAR(3)          -- e.g. USD
currency_code_numeric   CHAR(3)          -- store only if protocol truly requires it
locale_tag              VARCHAR(...)     -- e.g. vi-VN, used for presentation
```

This is an **illustrative schema**, not portable SQL across every database. When only one currency ID is needed, storing the alphabetic code suffices in most systems; storing both codes is not mandatory. Display names are typically **generated at render time**, not persisted with every transaction.

## 18. Building Name/Symbol Tables Across Multiple Locales

A UI may let users select language independently from currency. To build the list:

1. Determine the catalog of Currency codes **supported by the business**.
2. Obtain each `Currency` via `getInstance(String)`.
3. For the UI locale, call `getDisplayName(locale)` and `getSymbol(locale)`.
4. Use the locale's `Collator` when sorting names linguistically rather than by UTF-8 bytes.
5. Keep the ID/code in the option's `value`; the label is strictly for presentation.
6. Avoid using symbols alone as option labels when ambiguous.
7. Test display/code fallbacks when translation data is absent.
8. Cache by locale + code + version if stability is required; never assume labels stay immutable forever.

### 18.1. Program 15 — Display Matrix with Three Locales

Create `CurrencyDisplayMatrixDemo.java`:

```java
import java.util.*;
public class CurrencyDisplayMatrixDemo {
  public static void main(String[] args) {
    List<Locale> views = List.of(Locale.US, Locale.FRANCE, Locale.forLanguageTag("vi-VN"));
    Currency usd = Currency.getInstance("USD");
    int nonEmptyLabels = 0, nonEmptySymbols = 0;
    for (Locale view : views) {
      if (!usd.getDisplayName(view).isBlank()) nonEmptyLabels++;
      if (!usd.getSymbol(view).isBlank()) nonEmptySymbols++;
    }
    System.out.println("view-locales=" + views.size());
    System.out.println("nonempty-display-names=" + nonEmptyLabels);
    System.out.println("nonempty-symbols=" + nonEmptySymbols);
    System.out.println("fixed-identifier=" + usd.getCurrencyCode());
    System.out.println("fixed-numeric-string=" + usd.getNumericCodeAsString());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrencyDisplayMatrixDemo.java
java CurrencyDisplayMatrixDemo
```

**Verified stdout:**

```text
view-locales=3
nonempty-display-names=3
nonempty-symbols=3
fixed-identifier=USD
fixed-numeric-string=840
```

**Unit test property:** specific labels may vary, while **ID `USD` and numeric code `840`** never depend on the display locale. Tests verify that labels/symbols are present without hardcoding full translations.

### 18.2. When Exact UI Rendering Must Be Verified

Actual UI tests must run against the same JDK build, CLDR provider, and locale settings as production. Golden tests can snapshot output **alongside the data version**; when upgrading the JDK, review diffs and update expectations instead of assuming every change is a bug.

## 19. CLDR, ISO, and Data Changes Across JDK Versions

Three conceptual sources must not be conflated:

- **ISO 4217:** standard defining alphabetic codes, numeric codes, and minor units.
- **Locale/CLDR:** localization data for names, symbols, and formatting conventions per language/region.
- **Java runtime/JDK version:** ships the implementation and bundled datasets; may be updated via releases, patches, or configuration.

The `Currency` Javadoc notes that the Java runtime's currency data can be overridden at startup via the `java.util.currency.data` system property. This is a specialized configuration capability, **not advice for applications to arbitrarily override ISO data at runtime**. If a business must use custom currency metadata, maintain proper data governance, versioning, and auditing.

### 19.1. Implications for Testing

- Unit tests for ID logic: assert `USD`, three-character `getNumericCodeAsString()`, and input validation on controlled datasets.
- Unit tests for localization: verify non-empty output, fallback, and locale-aware behavior; avoid exact strings if data can evolve.
- Integration tests: compare behavior on the actual JDK, vendor, and locale providers used in production.
- Snapshot tests can capture localized labels, provided locale data/JDK versions are documented and reviewed on upgrades.
- Currency history: `Currency.getInstance(Locale)` resolves the currency **current in the runtime**, not a historical lookup for an arbitrary past date.

### 19.2. Do Not Derive "Exact Translated Names" from Numeric Codes

No computation turns `840` into "US Dollar" without localization metadata tables. Numeric codes are identifiers; names are looked up from a data provider. Formatting `String.format("%03d",840)` yields `"840"`, **it does not translate the name**. That is why the API separates `getNumericCodeAsString` from `getDisplayName(locale)`.

## 20. Currencies, Locales, and Unicode in Distributed Systems

Suppose Server A runs a JDK whose Vietnamese label is "Đô la Mỹ," whereas Server B upgraded its locale data and uses a different variant. If the database uses the **display name as a key**, the two servers will disagree. If the database stores `USD`, both agree on the identifier and render labels independently.

### 20.1. Safe Rules for Inter-Service Communication

- **Machine payload:** alphabetic ISO code, or **exact three-character string** numeric code if required by contract.
- **Amount payload:** decimal string or typed amount with explicit precision and rounding policy.
- **UI locale:** BCP 47 language tag, independent of currency.
- **Presentation:** display name/symbol/format generated for the specific locale.
- **Versioning:** version schemas and currency directories when historical accuracy matters.
- **Idempotency:** verify currency/amount consistency across retries.
- **Security:** validate currency input against business allowlists; never trust client-submitted translated names.
- **Observability:** log canonical codes instead of only `$` or multilingual names.
- **Privacy:** avoid logging sensitive amounts, tokens, or transaction IDs casually in demos/logs.
- **Fail closed:** never silently turn an unsupported currency into USD to keep going.

### 20.2. Designing a "Select Currency Then Display" API

```text
Client sends currencyCode="AUD", displayLocale="vi-VN"
           |
           v
Validate exact currency code, business allowlist
           |
           v
Currency.getInstance("AUD")   ---> machine code "AUD"
           |
           +-- getNumericCodeAsString() ---> "036"
           |
           +-- getDisplayName(vi-VN) ---> localized text (JDK data)
           |
           +-- getSymbol(vi-VN) ---> localized symbol/fallback code
           |
           +-- Money amount + currency type safety/rounding policy
           |
           v
Return structured payload; keep machine identifiers separate from labels
```

**Decision rule:** never parse a localized label back into a currency code using manual split/replace. Since multiple currencies share symbols and localized names evolve across versions, reverse inference cannot guarantee uniqueness.

## 21. Two Kinds of "Numeric Codes" Frequently Confused

In ISO 4217, a **numeric code** is represented as three decimal characters when serialized as text. That differs from:

1. **ISO 3166 numeric country code:** country identifier, not a currency code.
2. **Minor units:** decimal digits for the currency, e.g., 2 for USD.
3. **Payment gateway internal currency ID:** provider-specific integer that need not match ISO 4217.
4. **FX rate:** price of one currency in another, changing over time.
5. **Monetary amount:** BigDecimal/minor-unit amount, never a code.

A user seeing AUD's code `036` might misread it as "36 cents" or "36 Australia"; business models should use unambiguous field names like `numericCurrencyCode` instead of vague names like `currencyNumber`.

## 22. Common Mistakes and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Calling `getNumericCode()` and serializing `AUD` as `36` when 3 digits are required | Drops leading `0` | `getNumericCodeAsString()` → `"036"` |
| Calling `Currency.getInstance("840")` | Factory takes alphabetic codes, not numeric strings | Use `USD` or a versioned standard mapping |
| Assuming `getDisplayName()` is always English on every server | Uses default DISPLAY locale | `getDisplayName(userLocale)` |
| Storing display name as database primary key | Translations can change | Store `getCurrencyCode()` |
| Assuming symbol `$` is unique | Many currencies share `$` | Include ISO code where needed |
| Assuming all currencies have 2 fraction digits | JPY=0, KWD=3, XXX=-1 | Use metadata + domain policy |
| Confusing numeric code with fraction digits | `840` is not `2` | Separate fields |
| Picking currency from `Locale.forLanguageTag("vi-VN")` instead of explicit charge unit | Switches USD to VND unintentionally | Keep currency field independent of locale |
| Not checking `Currency.getInstance(Locale)` for `null` | Territories without currencies | Handle null/unsupported countries |
| Treating `getAvailableCurrencies()` as PSP-accepted currencies | Contains obsolete/pseudo codes | Enforce business allowlist |
| Ignoring `cu` vs. `rg` distinction | Currency/region overrides exist | Follow Unicode extension precedence |
| Mutating default locale in a request thread | Changes global process state | Pass explicit per-request `Locale` |
| Calling `NumberFormat.setCurrency(JPY)` assuming fraction digits become 0 | Formatter keeps prior min/max digits | Configure fraction digits and rounding |
| Using `double` for money | Binary floating-point inaccuracy | `BigDecimal`/money type |
| Adding USD and JPY directly | Different units | Verify currency; require FX policy to convert |
| Using `String.format("%03d",n)` without locale in ID logic | Locale can affect digits | `getNumericCodeAsString()` |
| Equating "runtime recognizes code" with "allowed to charge" | ISO != business policy | Validate syntax, recognition, and allowlist |
| Treating regex `[A-Z]{3}` as sufficient | `ZZZ` matches pattern yet is unrecognized | `Currency.getInstance` + allowlist |
| Catching all errors and defaulting to USD | Risks charging wrong currency | Fail fast with validation response |
| Hardcoding "Đô la Mỹ" in tests without pinning CLDR | Labels change on JDK upgrades | Test stable properties / versioned snapshots |
| Ignoring Unicode accents/glyphs/bidi | UI rendering glitches | UTF-8/font/bidi and locale-aware testing |
| Parsing symbols into currency codes | Symbols are ambiguous | Option values must be ISO alphabetic codes |
| Treating `getNumericCode` as an exchange rate | Code is an identifier | Dedicated FX service/data policy |
| Using `XXX` for real payments | Pseudo-currency invalid for charging | Block via business policy |
| Neglecting currency history versioning | Country assignments change over years | Store code per transaction + history |
| Sharing mutable `NumberFormat` across threads | Formatting state is not thread-safe | Per-use formatter or synchronization |
| Caching display names forever without locale | Data is localized/version-dependent | Key cache by locale/version; invalidate as needed |

## 23. Pre-Release Review Checklist

1. Are currencies obtained via `Currency.getInstance(String)` from validated alphabetic codes?
2. Are currencies verified to be both JDK-supported and business-accepted?
3. If numeric input/output is used, does the schema preserve **all three digits** including leading `0`?
4. Do you distinguish `getNumericCodeAsString()` (Java 9+) from `getNumericCode()` (Java 7+)?
5. Have you avoided display names and symbols as database keys?
6. Are display labels generated via `getDisplayName(userLocale)`?
7. Are explicit Locales passed instead of relying on process default locales?
8. Are `Locale.Category.DISPLAY` and `FORMAT` clearly separated?
9. Have you verified currency codes remain unchanged when users switch display languages?
10. When using `Currency.getInstance(Locale)`, are country/`cu`/`rg` rules understood?
11. Are missing-country, unsupported-country, and no-currency-territory cases handled?
12. Is amount (`BigDecimal`) kept separate from currency identifier?
13. Are amount scale and rounding validated per domain rules rather than relying solely on default minor units?
14. Are numeric codes kept distinct from fraction digits and exchange rates?
15. Is mixed-currency arithmetic blocked unless converted under an FX policy?
16. If `NumberFormat.setCurrency` is used, are fraction digits configured properly?
17. Are mutable `NumberFormat` instances prevented from being shared across threads?
18. Are Unicode names, accents, glyphs, bidi, and fonts tested in supported UI locales?
19. Are missing translations handled cleanly, falling back to the ISO code?
20. Have exact translated strings been avoided in assertions where JDK locale data can evolve?
21. Are ISO 4217 / JDK currency data updates included in upgrade/release checklists?
22. Are obsolete/pseudo codes excluded from active catalogs by default?
23. Do API schemas use unambiguous names like `currencyCode` and `numericCurrencyCode`?
24. Do you avoid uppercasing codes with the server's default language rules?
25. Is global `Locale.setDefault` avoided inside web requests?
26. Is there a unit test verifying AUD `036` does not turn into `36` during serialization?
27. Do logs record canonical codes instead of `$` symbols alone?
28. Are JDK versions and locale providers documented for snapshot tests?
29. Have you avoided assuming a currency code belongs to a country permanently?
30. Is input validation performed independently of the user's selected UI language?

## 24. Practice Exercises

**Exercise 1 — Currency instance.** Run `CurrencyBasicDemo`. Explain why `getInstance("USD")` and `getInstance(Locale.US)` return the same instance in current data.

**Exercise 2 — Three-digit numeric code.** Run `CurrencyLeadingZeroDemo`; why is `AUD-int=36` while `AUD-string=036`? Write a JSON payload preserving the three-character numeric ID.

**Exercise 3 — Localized names.** Run `CurrencyDisplayNamesDemo` with `Locale.FRANCE`, `Locale.GERMANY`, and `vi-VN`. Why should translations never be used as database keys?

**Exercise 4 — DISPLAY vs FORMAT.** Run `CurrencyDisplayDefaultDemo`. Why does `getDisplayName()` follow the DISPLAY locale while `NumberFormat` can follow the FORMAT locale?

**Exercise 5 — Unicode cu extension.** Run `CurrencyUnicodeExtensionDemo`, replacing `cu-jpy` with `cu-eur`; explain its precedence over `rg-uszzzz`.

**Exercise 6 — Input errors.** Run `CurrencyInputErrorsDemo`, add another unsupported code, and handle NPE/IAE separately. Never swallow exceptions by defaulting to USD.

**Exercise 7 — Fraction digits.** Run `CurrencyFractionDemo`; compare USD/JPY/KWD/XXX. Why can't minor units be derived from numeric codes?

**Exercise 8 — NumberFormat.** Run `CurrencyFormatDemo` and try removing `setMaximumFractionDigits(0)`; observe the output and explain why.

**Exercise 9 — BigDecimal.** Run `CurrencyBigDecimalDemo`. Add a test handling `"12.340"` under `RoundingMode.UNNECESSARY` and explain why no precision is lost.

**Exercise 10 — Allowlist.** Run `CurrencyCodeGuardDemo`, adapt the allowlist to another test catalog, and reject `XXX` and unsupported codes.

**Exercise 11 — Available set.** Run `CurrencyAvailableSetDemo`. Why doesn't mutating the returned copy break `Currency.getInstance("USD")`?

**Exercise 12 — Locale region.** Run `CurrencyRegionAndLanguageDemo`. Explain why an English speaker in VN still defaults to VND, while a Vietnamese speaker in the US can default to USD.

**Exercise 13 — Unicode NFC.** Run `CurrencyUnicodeNormalizationDemo`. Distinguish code points, UTF-16 code units, and visual grapheme clusters.

**Exercise 14 — Money record.** Run `CurrencyMoneyRecordDemo`, add JPY and attempt adding it to USD; design a clear domain error message.

**Exercise 15 — Locale matrix.** Run `CurrencyDisplayMatrixDemo`, adding `Locale.JAPAN` and `Locale.KOREA`. Assert labels are non-blank without pinning exact translation strings.

**Exercise 16 — Numeric code key.** Design a database table using `CHAR(3)` for the numeric currency identifier; prove `"036"` survives round-trip serialization intact.

**Exercise 17 — UI sorting.** Build a currency dropdown list using `Collator.getInstance(locale)` to sort localized display names while keeping the alphabetic code as the option value.

**Exercise 18 — Fallback.** Simulate a locale missing translations and verify the UI falls back to the ISO currency code instead of rendering blank text.

**Exercise 19 — History.** Explain why transaction history must store the explicit currency code instead of re-deriving it from the current country.

**Exercise 20 — Exchange rate.** Design an FX conversion DTO containing source/target ISO codes, rate, timestamp, source, and rounding policy. Never attempt to read exchange rates from `Currency`.

**Exercise 21 — CLDR upgrade test.** Capture a snapshot of display names in three locales on a pinned JDK; when upgrading the JDK, review diffs and approve only expected updates.

**Exercise 22 — Security.** Design a validation pipeline for `currencyCode` and `displayLocale` inputs separating syntax errors, unsupported codes, and business-forbidden codes.

**Exercise 23 — Pseudo-currency.** Use `Currency.getInstance("XXX")` and explain why ISO defines the special code while a PSP should reject charging it.

**Exercise 24 — Multi-threading.** Create concurrent tasks formatting money with separate `NumberFormat` instances per request locale; explain why a mutable formatter must not be shared.

## 25. Summary

- `Currency` is **currency-unit metadata**, not a monetary amount and not an FX rate.
- `getDisplayName(Locale)` returns a localized name **for the UI**; output depends on locale/JDK data and can fall back to the ISO code.
- `getNumericCode()` (Java 7+) returns an `int`; thus `AUD=036` becomes `36` if serialized directly.
- `getNumericCodeAsString()` (Java 9+, available in Java 17) returns a **three-digit string**: the preferred choice for fixed-width ISO numeric IDs.
- `getCurrencyCode()` returns alphabetic codes like `USD`, ideal as canonical storage/API IDs.
- `getSymbol(Locale)` is a presentation symbol and is **not unique**.
- No-arg `getDisplayName()`/`getSymbol()` use default `Locale.Category.DISPLAY`; multi-user apps should pass explicit locales.
- `getInstance(Locale)` relies on country and Unicode `cu`/`rg` overrides; it is not name translation.
- `getDefaultFractionDigits()` indicates default minor units, unrelated to numeric code, and can be `-1` for pseudo-currencies.
- `Currency.getAvailableCurrencies()` may contain obsolete codes; enforce a business allowlist.
- Use `BigDecimal` and explicit monetary policies for amounts; avoid mixing currencies or implicit rounding.
- Translations, Unicode, and CLDR can evolve; test stable properties and manage locale data versions.
- All APIs covered remain **applicable in Java 17+**; no legacy knowledge is needed.

## Official Documentation

- [Currency — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html): `getDisplayName`, `getNumericCode`, `getNumericCodeAsString`, `getInstance`, `getSymbol`, `getDefaultFractionDigits`.
- [Currency — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): current API reference and `since 1.7`/`since 9` milestones.
- [Locale — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html): BCP 47, `Locale.Category`, Unicode `cu`/`rg` extensions, language, and region.
- [NumberFormat — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/NumberFormat.html): currency formatting, min/max fraction digits.
- [DecimalFormat — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/DecimalFormat.html): `setCurrency` not updating min/max fraction digits, formatting, and thread safety.
- [BigDecimal — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic, scale, rounding.
- [Normalizer — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html): Unicode normalization.
- [JDK 21 Supported Locales — Oracle](https://www.oracle.com/java/technologies/javase/jdk21-supported-locales.html): locale data providers, CLDR, and support scope.
- [ISO 4217 currency codes — ISO](https://www.iso.org/iso-4217-currency-codes.html): currency identification standard.