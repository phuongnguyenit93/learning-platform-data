# Explicit currency conventions in number display — Locale and Currency (Java 10+)

## 1. Scenario: same monetary amount, different display formats

A system may store **1,234,567.89 USD** as an amount with currency code `USD`, and then display it to users in the United States, Germany, and Vietnam. The three interfaces may require different grouping separators, decimal marks, symbol placements, and whitespace:

- Per `en-US` conventions: `$1,234,567.89`.
- Per `de-DE` conventions: possibly `1.234.567,89 $`.
- Per `vi-VN` conventions: possibly `1.234.567,89 US$`.

These are merely **different representations** of **the same amount in USD**, not three values or three foreign-exchange conversions. The space before a symbol in some locales may be **U+00A0 NO-BREAK SPACE** or another non-breaking space character; locale data from the JDK can change across versions or providers.

A common mistake is letting the locale automatically determine **both the presentation style and the currency**, or changing only the currency code while forgetting the fraction-digit policy:

```java
var formatter = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

formatter.setCurrency(java.util.Currency.getInstance("VND"));

// You cannot assume the formatter automatically changed fraction digits from 2 to 0!
```

Per current Java SE Javadoc, `setCurrency(Currency)` **does not update** `minimumFractionDigits`/`maximumFractionDigits`. If business logic requires printing VND with zero decimal digits, it must be configured explicitly.

Lesson objectives:

1. Separate the **display Locale**, **Currency of the amount**, **monetary value**, and **rounding/precision policy**.
2. Use `NumberFormat.getCurrencyInstance(Locale)` and `Currency.getInstance("USD")`/`"VND"` properly.
3. Define fraction digits and `RoundingMode` when changing currency or when required by business rules.
4. Use `BigDecimal` to store/compute monetary amounts without introducing floating-point errors into financial data.
5. Test multiple locales, multiple currency codes, non-unique symbols, Unicode whitespace, and JDK locale data changes.
6. Design safe API boundaries: do not use formatted strings as source financial data; do not indiscriminately share mutable `NumberFormat` instances across threads.

The following APIs and principles **still apply in modern Java**. The complete program in Section 12 compiles with `javac --release 10` and does not rely on Java features introduced after Java 10.

## 2. Four layers of information that must stay separate

| Component | Java representation | Answers the question |
| --- | --- | --- |
| Monetary amount | `BigDecimal` | "How much?" |
| Currency unit | `Currency`, typically identified by ISO 4217 code | "USD, VND, EUR, or JPY?" |
| Presentation convention | `Locale` | "Which separators, where is the symbol, which language/region formatting?" |
| Digit/rounding policy | `fractionDigits`, `RoundingMode` | "How many decimal digits to display, how to handle remainders?" |

Example of a value in the system:

```java
java.math.BigDecimal amount = new java.math.BigDecimal("1234567.89");
java.util.Currency currency = java.util.Currency.getInstance("USD");
java.util.Locale viewerLocale = java.util.Locale.forLanguageTag("vi-VN");
```

Here:

- `amount` carries no `$` symbol or grouping separator.
- `currency` is **USD** even though the viewer is in Vietnam.
- `viewerLocale` determines **display conventions** for the user; it does not turn the amount "into VND."
- The formatter can display a localized code or symbol suited to the locale–currency combination.

**Do not treat the user's geographic location or language as proof of the transaction's currency.** A Vietnamese user may view prices in USD; a user in Germany may view the same USD amount formatted according to German conventions.

## 3. Explicitly selected Locale

In Java, `Locale` describes language and region/variant information meaningful for localization. One declaration style applicable from before Java 10 through today:

```java
java.util.Locale viVN = java.util.Locale.forLanguageTag("vi-VN");
java.util.Locale enUS = java.util.Locale.forLanguageTag("en-US");
java.util.Locale deDE = java.util.Locale.forLanguageTag("de-DE");
```

At the UI boundary, you can obtain the locale from user preferences, validated request contents, or application policy, and then **pass it directly into the formatter**.

Do not rely on:

```java
// May pick the process default locale, not the viewer's preference:
java.text.NumberFormat.getCurrencyInstance();
```

The no-argument call uses the JVM's default **FORMAT** locale, which may not match each user's preference. A server handling thousands of requests from many countries cannot treat the process default locale as accurate for every request.

**Do not mutate `Locale.setDefault(...)` per request.** It is process-wide state that can concurrently affect other requests or code paths. Pass `Locale` as an argument at the appropriate presentation layer.

### A Locale does not necessarily have a country

A language-only `Locale` such as `"vi"` is insufficient to reliably infer a country or transaction currency. Certain Unicode extensions can also influence formatting choices on supporting providers. When the currency is known, **select `Currency` from the transaction's code**, rather than inferring it from the viewer.

If a locale arrives from an external string, validate/canonicalize it against the locales the system actually supports. `Locale.forLanguageTag` is not an absolute validator for every input tag and may accept/normalize valid portions; do not silently use a wrong locale just because the parser returned an object.

## 4. Currency is a monetary unit, not an exchange-rate type

`java.util.Currency` represents currency codes according to the ISO 4217 rules supported by the JDK:

```java
java.util.Currency usd = java.util.Currency.getInstance("USD");
java.util.Currency vnd = java.util.Currency.getInstance("VND");
java.util.Currency eur = java.util.Currency.getInstance("EUR");

System.out.println(usd.getCurrencyCode()); // USD
System.out.println(vnd.getCurrencyCode()); // VND
```

For an unrecognized/invalid code in the JDK's currency database, `Currency.getInstance(String)` may throw `IllegalArgumentException`. A dedicated validation layer is needed if currency codes come from users or third parties.

**Do not confuse:**

- `Currency.getInstance("USD")`: selects the USD currency unit.
- `Currency.getInstance(Locale.US)`: queries the currency associated with a country/locale in current data; **not the source of truth for a transaction's currency**.
- `currency.getSymbol(locale)`: obtains a **display symbol** for a locale; symbols are not globally unique identifiers.

For instance, the `$` symbol can pertain to many different currencies; a locale may render `US$` to distinguish USD. Therefore APIs, databases, payment messages, and business logs should keep **independent currency codes**.

### Changing Currency does not convert the amount

```java
var f = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

f.setCurrency(java.util.Currency.getInstance("EUR"));
```

These two lines only change the currency convention/symbol displayed by the formatter. They **do not compute an exchange rate** from USD to EUR and **do not change the amount**.

If a USD transaction truly needs to be converted to EUR, the application must have a separate calculation step with an exchange rate, effective timestamp, trusted data source, rounding rules, and business audit trail. Never call `setCurrency("EUR")` and report that the USD amount has been converted.

## 5. Proper use of `NumberFormat.getCurrencyInstance(Locale)`

Basic usage:

```java
var usFormat = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

System.out.println(
        usFormat.format(new java.math.BigDecimal("1234567.89"))
); // e.g., with typical en-US locale: $1,234,567.89
```

`NumberFormat.getCurrencyInstance(locale)` provides a formatter matching the currency conventions of the locale. It may carry a default currency inferred from the locale, but **you should not rely on that inference if the amount already has its own currency code**.

More explicit setup:

```java
java.util.Locale locale =
        java.util.Locale.forLanguageTag("vi-VN");

java.util.Currency currency =
        java.util.Currency.getInstance("USD");

java.text.NumberFormat formatter =
        java.text.NumberFormat.getCurrencyInstance(locale);

formatter.setCurrency(currency);
```

Proper sequence:

1. Create the formatter according to the **presentation locale**.
2. Select the currency according to the **amount's data**.
3. Configure **fraction digits** per currency and business policy.
4. Configure **rounding rules** per application requirements.
5. Call `format(amount)` only at the display boundary.

The formatter typically produces strings with grouping separators, decimal points, and currency marker placement per locale. **Do not manually insert dots, commas, or concatenate `"$" + amount`** for international currency formatting.

### Do not use `NumberFormat.getNumberInstance` for currency

`NumberFormat.getNumberInstance(locale)` is for general numbers, not currency styling. Simply calling `setCurrency` on an arbitrary formatter does not guarantee it switches to a currency pattern if it was originally created for plain numbers. When representing money, start from `getCurrencyInstance(locale)`.

## 6. Critical pitfall: `setCurrency` does not modify fraction digits

The Javadoc for `NumberFormat.setCurrency` and `DecimalFormat.setCurrency` explicitly states that setting the currency **does not update**:

- `minimumFractionDigits`;
- `maximumFractionDigits`.

Example run on a standard US formatter:

```java
var formatter = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

formatter.setCurrency(java.util.Currency.getInstance("VND"));

System.out.println(formatter.getCurrency().getCurrencyCode()); // VND
System.out.println(formatter.getMinimumFractionDigits());     // 2
System.out.println(formatter.getMaximumFractionDigits());     // 2
```

VND has **0** fraction digits per ISO 4217 default fraction digits, yet the formatter created with the US locale can continue keeping **2** fraction digits from its initial pattern. This is not standard rounding for all VND needs.

**Correct approach:** after selecting the currency, actively configure fraction digits:

```java
var format = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

var vnd = java.util.Currency.getInstance("VND");
format.setCurrency(vnd);

int digits = vnd.getDefaultFractionDigits(); // Normally 0 for VND.
if (digits < 0) {
    throw new IllegalArgumentException(
            "Currency requires an explicit fraction policy");
}
format.setMinimumFractionDigits(digits);
format.setMaximumFractionDigits(digits);
```

Both `setMinimumFractionDigits` and `setMaximumFractionDigits` must be set to get a **fixed** number of fractional digits when the desired policy is to display exactly N digits.

For special pseudo-currencies, `Currency.getDefaultFractionDigits()` can return **-1**. Do not pass -1 directly into setters and implicitly assume that is a valid monetary policy. Define your application's rules for those cases.

## 7. A currency's default digits are not the entire business rule

`Currency.getDefaultFractionDigits()` gives the default minor/fraction digits of a currency according to the ISO 4217 data used by the JDK.

Common examples:

| Currency code | Default fraction digits | Common display meaning |
| --- | ---: | --- |
| `USD` | 2 | Two cent digits |
| `EUR` | 2 | Two digits |
| `VND` | 0 | Usually displayed without decimals |
| `JPY` | 0 | Usually displayed without decimals |
| Pseudo-currency like `XXX` | -1 | No standard default fraction-digit policy |

This is **metadata**, not a processing rule for every transaction. Certain situations require more or fewer digits:

- Unit prices in internal calculations may carry more digits than final payment totals.
- Fees, interest, or exchange rates may use high precision to avoid accumulated error.
- Actual settlement may have cash rounding rules that differ from display digits.
- Historical data may be governed by currency policies in effect at the time of the transaction.
- Payment gateways may have their own minor-unit conventions per product or transaction.

Therefore, `getDefaultFractionDigits()` can serve as a **display default**, while business rules must be made explicit when payment, accounting, or reconciliation systems require it.

Do not force a high-precision internal amount down to display fraction digits as soon as you store the data. **Rounding for text formatting** and **rounding a transaction value** are two distinct operations.

## 8. `BigDecimal` to preserve monetary values

`float`/`double` types use binary representation and cannot accurately represent every decimal fraction. For instance, `0.1` has no exact binary floating-point representation.

To store/compute monetary values, prefer `BigDecimal`:

```java
java.math.BigDecimal price =
        new java.math.BigDecimal("1234567.895");
```

Avoid constructing from a decimal `double` via the constructor:

```java
// Can capture binary error of the literal:
java.math.BigDecimal risky = new java.math.BigDecimal(0.1);

// Exact from the original decimal string:
java.math.BigDecimal exact = new java.math.BigDecimal("0.1");

// If the initial data is already a double:
java.math.BigDecimal fromDouble =
        java.math.BigDecimal.valueOf(0.1);
```

`BigDecimal.valueOf(double)` uses the canonical string representation of `double` and is less surprising than the `double` constructor; however, if the number was already rounded or lost precision **earlier**, `BigDecimal` alone cannot recover the original value.

Monetary data should at minimum store **amount + ISO code** as two explicitly typed fields, not merely formatted text like `"$1,000.00"`.

`NumberFormat.format(amount)` produces a presentation string without mutating the underlying `BigDecimal`. However, it **can round the displayed text**, hiding fractional digits on screen. That is why critical calculations must operate on the original amount under an explicit arithmetic policy.

## 9. Explicit rounding configuration

Once the number of fraction digits is decided, you must specify what happens if the amount has more digits. Options in `java.math.RoundingMode` include `HALF_EVEN`, `HALF_UP`, `DOWN`, `CEILING`, `FLOOR`, etc.

Example at an exact *tie* point:

```java
var amount = new java.math.BigDecimal("1.005");

var format = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);

format.setCurrency(java.util.Currency.getInstance("USD"));
format.setMinimumFractionDigits(2);
format.setMaximumFractionDigits(2);

format.setRoundingMode(java.math.RoundingMode.HALF_EVEN);
System.out.println(format.format(amount)); // $1.00

format.setRoundingMode(java.math.RoundingMode.HALF_UP);
System.out.println(format.format(amount)); // $1.01
```

- `HALF_EVEN` rounds toward the nearest even digit on ties. With `1.005` and 2 fraction digits, the displayed value is `1.00`.
- `HALF_UP` rounds ties away from zero, yielding `1.01` in this example.
- When business rules choose a rounding policy, **state it clearly in code and tests**; do not treat "it looks right on my machine" as a contract.

Standard formatters returned by `NumberFormat.getCurrencyInstance` on the JDK support `setRoundingMode` as shown in the runnable example. At the API level, some custom provider `NumberFormat` subclasses may not support certain operations; verify the implementation contract when integrating custom providers.

**Important:** `RoundingMode` applies when rendering or performing rounding operations. If users must pay in another unit increment (for example, cash rounding rules to a specific multiple), setting 0 or 2 digits on `NumberFormat` is **not enough** to implement that full rule.

## 10. Symbols, grouping separators, decimal marks, and whitespace

Currency display has several independent parts:

| Aspect | Can vary by locale? | Impact |
| --- | --- | --- |
| Thousands grouping separator | Yes | `1,234,567` vs. `1.234.567` |
| Decimal separator | Yes | `1,234.56` vs. `1.234,56` |
| Symbol position | Yes | Symbol before or after the number |
| Spacing between number and currency | Yes | Regular space, NBSP, or other form |
| Currency symbol | Yes | `$`, `US$`, `₫`, or other form |
| Fraction digits | Per formatter and policy | Not auto-updated by `setCurrency` |
| Negative number format | Yes | Minus sign or another pattern per locale |
| Digits used for printing | Possibly | Some locales select a different numbering system |

**Do not split formatted strings on commas**, and do not build simple regexes such as allowing only `[0-9,.$]` for all locales. Digits, non-breaking spaces, currency signs, and ordering can vary across systems.

### NBSP and NNBSP in unit tests

Locale data can contain these space characters:

- `U+0020`: regular space.
- `U+00A0`: NO-BREAK SPACE (NBSP).
- `U+202F`: NARROW NO-BREAK SPACE (NNBSP).

Visually they look very similar. A test comparing a string with a regular space against a string with NBSP can fail even if screenshots look identical.

In the complete example, `showSpaces` replaces special spaces with `<NBSP>` or `<NNBSP>` markers **solely for readable console output**. You should not replace them when emitting actual formatted strings to a UI if the goal is to honor locale rules.

### Symbols are not identifiers

`Currency.getSymbol(locale)` may return a locale-dependent symbol; if no suitable symbol is available, it may return the ISO code. Do not use a symbol string to uniquely identify an input currency. If a product displays multiple currencies that could be confused, design the UI to show the **ISO code** or a clear label alongside the price, per UI requirements.

## 11. Explicit helper function for applications

A simple helper:

```java
static java.text.NumberFormat newMoneyFormat(
        java.util.Locale locale,
        java.util.Currency currency,
        int fractionDigits,
        java.math.RoundingMode roundingMode) {

    if (fractionDigits < 0) {
        throw new IllegalArgumentException("Negative fraction digits");
    }

    var formatter = java.text.NumberFormat.getCurrencyInstance(locale);
    formatter.setCurrency(currency);
    formatter.setMinimumFractionDigits(fractionDigits);
    formatter.setMaximumFractionDigits(fractionDigits);
    formatter.setRoundingMode(roundingMode);
    formatter.setGroupingUsed(true);
    return formatter;
}
```

This method can live in a Java class; the complete example in Section 12 includes stricter validation.

At the API boundary:

```java
var amount = new java.math.BigDecimal("1200.50");
var currency = java.util.Currency.getInstance("USD");
var viewerLocale = java.util.Locale.forLanguageTag("vi-VN");

String display = newMoneyFormat(
        viewerLocale, currency, 2,
        java.math.RoundingMode.HALF_EVEN).format(amount);
```

**Requirements to keep the helper safe**:

1. `locale` must be determined by the user or display policy; never substitute `Locale.getDefault()`.
2. `currency` must come from the transaction's currency code, not from the display locale.
3. `fractionDigits` must come from an explicit policy, initialized from `currency.getDefaultFractionDigits()` when appropriate.
4. `roundingMode` is defined by business rules.
5. For concurrent requests, **create a formatter per call or per thread**; do not share a single mutable singleton without synchronization.
6. Do not cache formatters using a key that omits currency/fractionDigits/roundingMode: two requests with the same locale but different currencies **must not overwrite or reuse each other's configuration**.
7. Do not use text output to recalculate amounts or convert currencies.

## 12. Complete Java 10+ program compiled and run

Create the file **`ExplicitCurrencyLocaleDemo.java`** (save source as UTF-8):

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

public final class ExplicitCurrencyLocaleDemo {
    static final class Money {
        final BigDecimal amount;
        final Currency currency;

        Money(String amount, String isoCode) {
            this.amount = new BigDecimal(amount);
            this.currency = Currency.getInstance(isoCode);
        }
    }

    static NumberFormat newFormatter(
            Locale displayLocale, Currency currency,
            int fractionDigits, RoundingMode roundingMode) {
        Objects.requireNonNull(displayLocale);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(roundingMode);
        if (fractionDigits < 0 || fractionDigits > 12) {
            throw new IllegalArgumentException("fractionDigits out of range");
        }
        NumberFormat formatter =
                NumberFormat.getCurrencyInstance(displayLocale);
        formatter.setCurrency(currency);
        formatter.setMinimumFractionDigits(fractionDigits);
        formatter.setMaximumFractionDigits(fractionDigits);
        formatter.setRoundingMode(roundingMode);
        formatter.setGroupingUsed(true);
        return formatter;
    }

    static String showSpaces(String formatted) {
        return formatted.replace("\u00A0", "<NBSP>")
                .replace("\u202F", "<NNBSP>");
    }

    static String show(Money money, Locale locale, int fractionDigits,
                       RoundingMode roundingMode) {
        NumberFormat formatter = newFormatter(
                locale, money.currency, fractionDigits, roundingMode);
        return showSpaces(formatter.format(money.amount));
    }

    public static void main(String[] args) {
        Locale viVN = Locale.forLanguageTag("vi-VN");
        Locale enUS = Locale.forLanguageTag("en-US");
        Locale deDE = Locale.forLanguageTag("de-DE");

        Money usd = new Money("1234567.895", "USD");
        Money vnd = new Money("1234567.5", "VND");

        System.out.println("usdIso=" + usd.currency.getCurrencyCode()
                + ", defaultDigits=" + usd.currency.getDefaultFractionDigits());
        System.out.println("vndIso=" + vnd.currency.getCurrencyCode()
                + ", defaultDigits=" + vnd.currency.getDefaultFractionDigits());

        System.out.println("USD/en-US="
                + show(usd, enUS, 2, RoundingMode.HALF_UP));
        System.out.println("USD/de-DE="
                + show(usd, deDE, 2, RoundingMode.HALF_UP));
        System.out.println("USD/vi-VN="
                + show(usd, viVN, 2, RoundingMode.HALF_UP));
        System.out.println("VND/vi-VN="
                + show(vnd, viVN, 0, RoundingMode.HALF_UP));

        NumberFormat switched = NumberFormat.getCurrencyInstance(enUS);
        switched.setCurrency(vnd.currency);
        System.out.println("switchCurrencyCode="
                + switched.getCurrency().getCurrencyCode());
        System.out.println("fractionDigitsAfterSwitch="
                + switched.getMinimumFractionDigits()
                + "/" + switched.getMaximumFractionDigits());

        Money tie = new Money("1.005", "USD");
        System.out.println("HALF_EVEN=" +
                show(tie, enUS, 2, RoundingMode.HALF_EVEN));
        System.out.println("HALF_UP=" +
                show(tie, enUS, 2, RoundingMode.HALF_UP));

        String us = show(usd, enUS, 2, RoundingMode.HALF_UP);
        String de = show(usd, deDE, 2, RoundingMode.HALF_UP);
        System.out.println("sameAmount=" +
                usd.amount.equals(new BigDecimal("1234567.895")));
        System.out.println("sameCodeDifferentLocale="
                + (!us.equals(de)));
    }
}
```

Compile and run with a JDK supporting `--release 10`:

```bash
javac -encoding UTF-8 --release 10 ExplicitCurrencyLocaleDemo.java
java ExplicitCurrencyLocaleDemo
```

Stdout **verified on this lesson's Java environment**, with NBSP replaced by markers when printing:

```text
usdIso=USD, defaultDigits=2
vndIso=VND, defaultDigits=0
USD/en-US=$1,234,567.90
USD/de-DE=1.234.567,90<NBSP>$
USD/vi-VN=1.234.567,90<NBSP>US$
VND/vi-VN=1.234.568<NBSP>₫
switchCurrencyCode=VND
fractionDigitsAfterSwitch=2/2
HALF_EVEN=$1.00
HALF_UP=$1.01
sameAmount=true
sameCodeDifferentLocale=true
```

**Do not treat the grouping separators, symbols, and space markers in stdout as a hard contract across every JDK/locale provider.** JDK/CLDR may update localization data. What should remain semantically stable are *unchanged amount*, *correctly selected currency code*, *fraction digits when explicitly configured*, and *arithmetic results per rounding policy*.

Explanation of the groups:

1. `USD` reports 2 and `VND` reports 0 default fraction digits, matching currency data in the tested environment.
2. The three `USD/...` lines all use **one BigDecimal amount and currency code USD** while displaying differently by locale; no FX conversion occurs.
3. `VND/vi-VN` configures 0 fraction digits and `HALF_UP`, so `1234567.5` displays as `1.234.568` with the locale-appropriate VND symbol.
4. `switchCurrencyCode=VND` while `fractionDigitsAfterSwitch=2/2` demonstrates that calling only `setCurrency(VND)` **does not update** the fraction digits of a formatter created for US.
5. `HALF_EVEN=$1.00` and `HALF_UP=$1.01` confirm different rounding at the tie point `1.005`. The original `BigDecimal` data is unchanged.
6. `sameAmount=true` proves presentation code does not mutate the amount; `sameCodeDifferentLocale=true` shows the same currency can yield different display strings.

Note that the example restricts `fractionDigits` to 0 through 12 as an **illustrative application rule**, not a general limit of `NumberFormat` or ISO 4217. Real systems should set bounds based on domain and data types.

## 13. When to use default fraction digits and when to override?

You can write a helper that pulls the default from metadata:

```java
static int defaultDigitsFor(java.util.Currency currency) {
    int digits = currency.getDefaultFractionDigits();
    if (digits < 0) {
        throw new IllegalArgumentException(
                "No default fraction digits for currency "
                + currency.getCurrencyCode());
    }
    return digits;
}
```

And use it as:

```java
int digits = defaultDigitsFor(currency);
var fmt = newMoneyFormat(
        userLocale, currency, digits,
        java.math.RoundingMode.HALF_EVEN);
```

The benefit is reducing repetitive configuration for USD/VND/EUR/JPY. However, consider cases where an intentional override is needed:

- Decimal limits dictated by document type or industry regulation.
- Per-unit item prices carrying more decimal places than the final payment total.
- Fees or exchange rates using higher internal precision.
- A payment partner requiring a minor-unit format different from ISO data in a specific context.
- Historical data from a point in time that current policies no longer accurately reflect.

When overriding, document the policy alongside calculation/display rules and tests. Avoid scattering magic constants 0, 2, 3 across different places where their origin is hard to explain.

## 14. Negative numbers, zero, and very large numbers

Monetary UIs often have to handle:

```java
var negative = new java.math.BigDecimal("-1250.50");
var zero = java.math.BigDecimal.ZERO;
var large = new java.math.BigDecimal("12345678901234567890.123456");
```

When testing, pay attention to:

- **Negative numbers:** may use a minus sign or another pattern depending on locale. Do not manually prepend `"-"` before a string that already includes a currency symbol, as sign ordering and placement can be wrong.
- **Zero:** the fraction-digits policy may yield `$0.00` or its locale equivalent. Do not treat zero as "no currency."
- **Large numbers:** avoid coercing `BigDecimal` to `double` before formatting. Many large integers cannot be represented exactly in `double`.
- **Small fractional amounts:** `0.004` may display as `0.00` if only two digits are shown. This **does not prove the stored value is 0**.
- **Negative zero or specialized arithmetic:** display policies for very small negative numbers that round to 0 must align with accounting and presentation rules.

Do not test negative numbers by requiring an ASCII `'-'` as the very first character. Prefix/suffix order and negative signs can come from locale data.

## 15. Formatting is neither persistence nor currency validation

Formatted strings are meant for **human presentation**:

```text
$1,234.50
1.234,50 US$
1.234,50 $
```

They are not a locale-independent canonical storage form, nor sufficient proof to distinguish every currency.

### Storage and data transport

Prefer a structure like:

```json
{
  "amount": "1234.50",
  "currency": "USD"
}
```

This JSON form is only an **example payload design**, not a format mandated by Java SE. `amount` is a canonical decimal string to avoid floating-point risks in systems with JSON numbers; the currency code is separate.

If a system uses integer "minor units," it must explicitly define the scale for each currency/transaction. Never assume every currency has two minor digits.

### Input and parsing

`NumberFormat.parse(...)` can read certain locale-formatted strings, but should not be used as the **sole validator** for financial logic or to safely infer an ISO code from the `$` symbol.

Potential pitfalls include:

- The default parser may accept a **valid prefix** of a string and ignore the trailing remainder due to lenient parsing rules.
- The same separator character can mean decimal or thousands depending on the locale.
- The `$` symbol does not uniquely identify a currency.
- When parsing to a generic `Number`, you must verify the result type and precision before feeding it into `BigDecimal` or financial logic.

If a form allows users to enter monetary amounts, collect a **separate currency code** and parse/validate the amount against a defined locale/contract, verifying that the entire input is consumed as well as range and scale; for machine-to-machine APIs, prefer canonical decimal formats over locale presentation strings.

## 16. Testing: what to assert and what not to hardcode

A good test suite separates **stable behavior** from **updatable localization data**.

| Case | Input | What to verify |
| --- | --- | --- |
| T1 | USD + en-US | Correct currency code, fraction digits, and rounding |
| T2 | USD + de-DE | Amount/currency unchanged; pattern follows German locale |
| T3 | USD + vi-VN | Does not auto-switch USD to VND just because of locale |
| T4 | VND + vi-VN | 0 fraction digits per policy, displayed value rounded |
| T5 | `setCurrency(VND)` on US format | Fraction digits **do not auto-change** |
| T6 | `1.005 USD` with HALF_EVEN/HALF_UP | Intentional difference in rounding results |
| T7 | Large BigDecimal value | No precision loss from `double` coercion |
| T8 | Negative/zero/small values | No manual prefix/suffix concatenation; formatted properly |
| T9 | Invalid currency code | Validation reports a clear error; does not silently substitute another code |
| T10 | Currency with -1 default fraction digits | Explicit policy applied; -1 is not passed as fraction digits |
| T11 | String containing NBSP/NNBSP | UI renders properly; tests do not confuse with U+0020 |
| T12 | Multiple concurrent requests | No shared mutable formatter overwritten across requests |
| T13 | Locale formatting changes across JDK/CLDR | Key contract tests do not depend on rigid symbol strings |
| T14 | Amount + currency payload | Reconstructs amount/code accurately without parsing formatted currency text |

### Example assertion on fraction digits after setting currency

```java
var f = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.US);
f.setCurrency(java.util.Currency.getInstance("VND"));

if (f.getMinimumFractionDigits() != 2
        || f.getMaximumFractionDigits() != 2) {
    throw new AssertionError("Unexpected initial US currency format");
}

f.setMinimumFractionDigits(0);
f.setMaximumFractionDigits(0);
if (f.getMinimumFractionDigits() != 0
        || f.getMaximumFractionDigits() != 0) {
    throw new AssertionError("Currency fraction policy not applied");
}
```

The `2/2` assertion in this example checks an **environment known to use a typical US pattern**. With custom locale providers or different locale data, do not turn that initial number into a universal invariant across all implementations. The critical invariant is that **`setCurrency` is not defined to automatically update min/max fraction digits**; after applying the 0/0 policy, the formatter must reflect that configuration on compliant implementations.

### Locale output expectations must be managed per environment

Golden-output tests can be written for a pinned JDK and locale-provider configuration in the build. If you upgrade JDK/CLDR, symbols, spacing, or negative patterns may change without indicating a business-logic bug. Separate monetary logic tests (code, amount, scale, rounding) from locale display snapshots, or update fixtures deliberately when data versions change.

In display tests, when you need to know the exact space character present, print the string's code points rather than relying on visual inspection.

## 17. Thread safety and lifecycle of `NumberFormat`

`NumberFormat` and implementations such as `DecimalFormat` are **mutable**; the Javadoc recommends against sharing them concurrently without external synchronization.

This is a common web-server bug:

```java
// Unsafe when multiple requests write different currencies/locales:
static final java.text.NumberFormat SHARED =
        java.text.NumberFormat.getCurrencyInstance(
                java.util.Locale.US);
```

One request may call `SHARED.setCurrency(USD)`, another switches to VND, and a third changes fraction digits. Formatted strings may pick up another request's settings or hit race conditions.

Better options:

1. **Create a new formatter** per operation or request (the clearest pattern).
2. When optimization is genuinely needed, manage formatters **per thread** or via a pool with proper ownership and configuration reset; this is a concurrency problem that must be verified rather than prematurely optimized.
3. Never place a mutable `NumberFormat` in a singleton and mutate it per viewer.
4. Cache **immutable policy definitions** (locale tag, currency code, fraction digits, rounding mode) and instantiate formatters from that policy when needed.
5. If a formatter cache is truly used, synchronization and invalidation must ensure mutable state is never improperly shared.

Similarly, mutating `Locale.setDefault` on request threads is not a valid locale isolation strategy. The default locale is **JVM-wide state**.

## 18. Typical mistakes

**Mistake 1 — Thinking Locale.VIETNAM always means VND.** Locale describes only the viewer's display conventions/language/region. Transaction amounts can be USD, EUR, or other units.

**Mistake 2 — Calling no-arg `NumberFormat.getCurrencyInstance()` on a multi-country server.** It does not ensure using the viewer's locale; it relies on the process default.

**Mistake 3 — Calling only `setCurrency(VND)` and expecting fraction digits to drop from 2 to 0.** The Javadoc states min/max fraction digits are not automatically updated. Set them explicitly.

**Mistake 4 — Treating `Currency.getDefaultFractionDigits()` as an absolute transaction rule.** It is default metadata; accounting, payment, or historical requirements may differ.

**Mistake 5 — Mixing `double` and `BigDecimal` carelessly.** This can introduce decimal errors; use `BigDecimal` from `String`/canonical input when handling money.

**Mistake 6 — Assuming formatting as EUR converts from USD.** Currency is only the display unit; a separate FX calculation is required to convert monetary values.

**Mistake 7 — Using `$` as an identifier.** Symbols can be shared or locale-dependent; the ISO code is the business data to preserve separately.

**Mistake 8 — Manually concatenating `"$" + String.format("%.2f", ...)`.** Symbol placement, grouping, decimal marks, negative signs, and currency symbols differ by locale. Use a currency formatter.

**Mistake 9 — Comparing output containing regular spaces with output containing NBSP/NNBSP.** They look alike, but their Unicode code points differ. Tests must distinguish characters accurately.

**Mistake 10 — Parsing formatted output back to `BigDecimal` for storage.** That is UI text, not a canonical representation. Store amount and ISO code separately.

**Mistake 11 — Sharing a mutable formatter across requests.** This risks races and cross-request configuration bleed; create a new formatter or manage ownership explicitly.

**Mistake 12 — Testing only with USD/en-US.** This misses grouping errors, currency placement bugs, and multi-currency issues. Test at least one additional locale and one currency with different default fraction digits.

**Mistake 13 — Confusing two kinds of rounding.** Formatting rounded text does not mean the transaction amount was rounded per accounting policy; the two steps may need to be separated.

**Mistake 14 — Assuming symbols and spacing stay identical across all JDKs.** Locale data can be updated; golden tests need a specific scope.

**Mistake 15 — Forgetting to handle invalid currency codes or special currencies with `-1` default fraction digits.** Never silently fall back to USD or pass -1 as fraction digits.

## 19. Code review checklist

- [ ] Monetary amounts are stored/computed using exact decimal types (e.g., `BigDecimal`), not text with currency signs.
- [ ] Currency codes are explicit data paired with amounts, never inferred from the viewer's locale.
- [ ] Locale is taken from validated preferences/requests and passed directly to `NumberFormat.getCurrencyInstance(locale)`.
- [ ] `Locale.setDefault` is never used to change locale per request.
- [ ] Formatter sets `Currency` from the transaction's ISO 4217 code.
- [ ] Fraction digits are chosen explicitly: from currency metadata or a verifiable business policy.
- [ ] The `getDefaultFractionDigits() == -1` case is handled.
- [ ] `RoundingMode` is decided and tested, especially on tie values.
- [ ] Currency formatting is not confused with exchange-rate conversion.
- [ ] `BigDecimal` is not coerced to `double` when formatting large or high-precision values.
- [ ] Currency code and amount are serialized separately when communicating between systems.
- [ ] For multi-currency displays, potentially ambiguous symbols are addressed in UI design.
- [ ] Tests cover USD, VND, and locales like en-US/de-DE/vi-VN or equivalents.
- [ ] Tests do not blindly depend on U+0020, U+00A0, or U+202F.
- [ ] Mutable `NumberFormat` instances are not shared without synchronization.
- [ ] Tests cover negative values, zero, small values, large values, locale/provider variations, and invalid currency codes.
- [ ] Digit limits in helpers are transparent business rules, not misattributed to Java SE limits.
- [ ] If formatted output is used for legal/accounting documents, policy versioning and locale data are managed accordingly.

## 20. Self-check questions and answers

**1.** A user in Vietnam views a USD order. Does passing only `Locale.forLanguageTag("vi-VN")` to the currency formatter guarantee displaying USD correctly?

**Answer:** No. Locale `vi-VN` may be tied to another default currency. You must set `Currency.getInstance("USD")` from the transaction data.

**2.** Does `setCurrency(VND)` on a US currency formatter automatically change fraction digits from 2 to 0?

**Answer:** No. The Javadoc states `setCurrency` does not automatically update min/max fraction digits. Call `setMinimumFractionDigits(0)` and `setMaximumFractionDigits(0)` per policy if 0 digits are desired.

**3.** Using the same amount `1234.50` and the same USD, can displaying in `en-US` vs. `de-DE` produce two different strings?

**Answer:** Yes. Grouping separators, decimal separators, symbol placement, and symbol rendering can differ. The amount and currency do not change.

**4.** Can extracting a `$` symbol from the UI uniquely identify USD?

**Answer:** No. Many currencies use similar symbols, and the same currency may render differently across locales. Keep the ISO currency code.

**5.** Is `new BigDecimal(0.1)` the same as `new BigDecimal("0.1")`?

**Answer:** Not necessarily. The `double` constructor can capture binary representation error; the `String` constructor preserves the exact decimal value.

**6.** With `1.005 USD`, can `HALF_EVEN` and `HALF_UP` produce two different displayed strings?

**Answer:** Yes. For example, with 2 fraction digits they produce `$1.00` and `$1.01` respectively for the US locale in the demo that was run.

**7.** If `Currency.getDefaultFractionDigits()` returns -1, should you set both min and max fraction digits to -1?

**Answer:** No. That indicates metadata does not supply standard fraction digits for a pseudo-currency; an explicit business policy is needed.

**8.** Does `NumberFormat.format(BigDecimal)` modify the numeric value inside the `BigDecimal` object?

**Answer:** No. It creates a display string; even if the formatter rounds digits, the underlying value remains unchanged.

**9.** A display test encounters a difference between `U+00A0` and `U+0020`; what should you do?

**Answer:** Identify the locale/provider rules in use and inspect code points when debugging; do not alter the formatted string if the UI needs to preserve non-breaking spaces. Golden-output tests must correspond to a controlled environment.

**10.** Two requests share one `NumberFormat`—one switches to USD, the other to VND. Is this safe?

**Answer:** Not without synchronization or separate ownership. `NumberFormat` is mutable and not guaranteed thread-safe; create a separate formatter per operation/request.

**11.** Does calling `setCurrency(EUR)` when the actual amount is USD convert USD→EUR?

**Answer:** No. It only changes the formatting unit/symbol; currency conversion requires an independent FX calculation and transaction rounding policy.

**12.** Is a currency formatter suitable for storing amounts in a database as a string like `"1.234,50 €"`?

**Answer:** No. Store a canonical decimal amount and a separate currency code; locale-formatted strings are for presentation, not stable machine-to-machine formats.

**13.** When a system only has `Locale.forLanguageTag("vi")`, can it call `Currency.getInstance(locale)` and treat it as VND?

**Answer:** No. A language-only locale does not reliably bind to a country or currency unit. Use the currency code from the transaction.

**14.** To minimize test breakage when upgrading JDKs, what should you assert?

**Answer:** Test invariants of amount, currency code, fraction digits, rounding, and unchanged source data separately; keep locale golden-output tests tied to a pinned JDK/CLDR version with an update process when localization data changes.

## 21. Valid official Java documentation

- [Java SE 25 — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): `getCurrencyInstance(Locale)`, locale selection, `setCurrency`, fraction digits, rounding mode, and synchronization.
- [Java SE 25 — DecimalFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormat.html): pattern details, symbols, and specifically that `setCurrency` **does not automatically update fraction digits**.
- [Java SE 25 — Currency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): ISO currency codes, localized symbols, `getDefaultFractionDigits` possibly returning -1, and `BigDecimal` guidance.
- [Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): language/region, language tags, FORMAT locale, and Unicode locale extensions.
- [Java SE 25 — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic and precision/rounding handling.
- [Java SE 25 — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): `HALF_EVEN`, `HALF_UP`, and other modes.
- [Java SE 25 — DecimalFormatSymbols](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormatSymbols.html): grouping separators, decimal marks, and currency symbols by locale.

**Conclusion:** A correct currency string must be produced from **exact amount + transaction currency code + viewer locale + fraction/rounding policy**. `NumberFormat.getCurrencyInstance(locale)` and `Currency.getInstance(code)` provide those pieces in Java 10+; setting a currency **does not automatically update precision** and **does not perform exchange-rate conversion**. Explicit design ensures accurate display across countries, avoids numeric errors, and yields reliable tests.
