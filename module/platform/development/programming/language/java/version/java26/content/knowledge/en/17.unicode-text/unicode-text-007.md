# NumberFormat.setStrict and Locale-Aware Minus Sign Parsing

## 1. Objectives and API Status

`NumberFormat` supports formatting and parsing numbers according to `Locale` conventions. Number strings can vary across locales in decimal separators, grouping separators, digits, currency prefixes/suffixes, and minus signs.

`NumberFormat.setStrict(boolean)` and `isStrict()` control strict parsing mode. Both methods have been available since Java 23 and continue to be supported on JDK 26 and JDK 27. This is a stable Java SE API, not a preview or incubator feature.

The lesson focuses on three points:

- **Lenient parsing** prioritizes reading a value from strings containing trailing content or equivalent characters under loose matching rules.
- **Strict parsing** requires the string to conform to the format's and locale's conventions, such as grouping, prefixes/suffixes, and the minus sign.
- `U+002D HYPHEN-MINUS` and `U+2212 MINUS SIGN` are two different code points even though they often look nearly identical. Lenient parsing may treat them as equivalent; strict parsing enforces the locale's sign.

## 2. NumberFormat Parses Leniently by Default

By default, `NumberFormat` parses in lenient mode. The goal of this mode is to extract a numeric value when the string contains unrelated text or when certain characters can be matched flexibly.

Example with the US locale:

~~~java
NumberFormat currency = NumberFormat.getCurrencyInstance(Locale.US);

Number value = currency.parse("$1,000.00 was paid");
System.out.println(value);
~~~

An implementation may read the value 1000 from a string containing extra text. This is useful when extracting numbers from free-form text, yet unsuitable when the input string must be a complete, valid number according to the locale.

Lenient parsing also allows loose matching of certain characters. An example noted in Java documentation is that an implementation may accept U+2212 in place of U+002D in a negative prefix.

## 3. Enabling Strict Parsing

Strict mode can be configured directly on a format returned by a factory:

~~~java
NumberFormat format = NumberFormat.getNumberInstance(Locale.GERMANY);
format.setStrict(true);

Number value = format.parse("1.234,50");
System.out.println(value);
~~~

`setStrict(true)` instructs the parser to validate the string against the format's conventions. `isStrict()` reports the current state:

~~~java
format.setStrict(true);
System.out.println(format.isStrict()); // true

format.setStrict(false);
System.out.println(format.isStrict()); // false
~~~

Strict mode affects parsing; it does not change how `format()` produces strings.

### 3.1. Notes on NumberFormat implementations

`NumberFormat` is an abstract class. `setStrict()` and `isStrict()` are optional methods: the default implementation on the base class throws `UnsupportedOperationException`. Subclasses must override them if they support strict parsing.

Factory methods return an implementation depending on the installed locale service provider; it is not always `DecimalFormat` or `CompactNumberFormat`. Therefore, code using custom providers should check for support:

~~~java
NumberFormat format = NumberFormat.getNumberInstance(locale);

try {
    format.setStrict(true);
} catch (UnsupportedOperationException ex) {
    throw new IllegalStateException(
            "Locale provider does not support strict parsing", ex
    );
}
~~~

With the default JDK, standard implementations such as `DecimalFormat` support `setStrict`. Do not assume every third-party provider implements this optional method.

## 4. What Does Strict Parsing Check?

With `DecimalFormat`, strict parsing checks whether the string matches the format structure and locale conventions.

| Component | Behavior in strict mode |
|---|---|
| Prefix | Must include the prefix required by the format, e.g., currency symbol $ |
| Suffix | Must include the suffix required by the format, e.g., % |
| Grouping separator | If grouping is enabled, groups must follow the exact grouping size |
| Grouping disabled | Grouping separators are not accepted in the string |
| Grouping after decimal separator | Invalid |
| Unexpected characters | Characters outside allowed symbols/digits in the numeric part are rejected |
| Minus sign | Must follow the negative pattern and sign used by the format |

Example with the US locale and number format:

~~~java
NumberFormat us = NumberFormat.getNumberInstance(Locale.US);
us.setStrict(true);

us.parse("1,234.5");  // Follows US conventions
us.parse("1.234,5");  // Violates US decimal/grouping conventions
~~~

With `Locale.GERMANY`, the period is typically the grouping separator and the comma is the decimal separator:

~~~java
NumberFormat germany =
        NumberFormat.getNumberInstance(Locale.GERMANY);
germany.setStrict(true);

germany.parse("1.234,5"); // Follows Germany conventions
germany.parse("1,234.5"); // Violates Germany conventions
~~~

If grouping is enabled, digit groups must adhere to the format's grouping size. If grouping is disabled via `setGroupingUsed(false)`, strings containing grouping separators are invalid in strict mode.

## 5. ParsePosition and Consuming the Entire String

`parse(String, ParsePosition)` is designed to parse from a starting position and return the index read up to. By the API contract, a successful parse does not necessarily consume the entire string; the remainder may be intended for subsequent parsing.

If the application needs to confirm that the entire input is a valid number, check that `ParsePosition.getIndex()` equals the string's length.

~~~java
import java.text.NumberFormat;
import java.text.ParseException;
import java.text.ParsePosition;

static Number parseEntire(NumberFormat format, String text)
        throws ParseException {

    ParsePosition position = new ParsePosition(0);
    Number value = format.parse(text, position);

    if (value == null || position.getIndex() != text.length()) {
        int errorIndex = position.getErrorIndex() >= 0
                ? position.getErrorIndex()
                : position.getIndex();

        throw new ParseException(
                "Invalid number string or trailing characters remain",
                errorIndex
        );
    }

    return value;
}
~~~

Using it with strict mode:

~~~java
NumberFormat format = NumberFormat.getNumberInstance(Locale.US);
format.setStrict(true);

Number amount = parseEntire(format, "1,234.50");
~~~

If the input is a string with an extra suffix, such as `"1,234.50 USD"`, the helper above rejects it when the parser does not consume the whole string. This makes the validation condition and error position explicit.

## 6. The Minus Sign Is a Locale-Specific Unicode Character

### 6.1. Commonly confused characters

| Character | Code point | Unicode name | Role |
|---|---|---|---|
| - | U+002D | HYPHEN-MINUS | ASCII hyphen/minus commonly used in technical strings |
| − | U+2212 | MINUS SIGN | Mathematical minus sign |
| ‐ | U+2010 | HYPHEN | Hyphen |
| – | U+2013 | EN DASH | Longer dash |

U+002D and U+2212 can look nearly identical yet are not equal in string comparison. U+2010 and U+2013 are also not minus signs merely because they resemble a dash.

### 6.2. Reading the actual minus sign from DecimalFormatSymbols

Do not hard-code the ASCII hyphen-minus to represent every locale. Read the symbol provided by the locale provider:

~~~java
NumberFormat numberFormat =
        NumberFormat.getNumberInstance(Locale.US);

if (numberFormat instanceof DecimalFormat decimalFormat) {
    DecimalFormatSymbols symbols =
            decimalFormat.getDecimalFormatSymbols();

    char minusSign = symbols.getMinusSign();

    System.out.printf(
            "Minus sign: %s, code point: U+%04X%n",
            minusSign,
            (int) minusSign
    );
}
~~~

`DecimalFormatSymbols.getMinusSign()` returns the character that the format uses to represent the minus sign. Other symbols are obtained from the same object:

~~~java
char decimalSeparator = symbols.getDecimalSeparator();
char groupingSeparator = symbols.getGroupingSeparator();
char zeroDigit = symbols.getZeroDigit();
~~~

These symbols can differ by locale, numbering system, and locale provider. Unicode locale extensions such as `nu` can change the numbering system; extension support depends on the locale service provider.

### 6.3. Minus signs in DecimalFormat patterns

In a non-localized pattern, U+002D denotes the position of the negative prefix. When a pattern does not declare a separate negative subpattern, `DecimalFormat` constructs the negative subpattern by prepending the minus sign to the positive pattern.

For example:

~~~java
DecimalFormat format = new DecimalFormat("0.00");
~~~

Negative values are formatted with the minus sign from the format's `DecimalFormatSymbols`. When using locale factories, patterns and symbols are loaded from locale data.

You can define a separate negative subpattern, for instance:

~~~java
DecimalFormat accounting = new DecimalFormat("#,##0.00;(#,##0.00)");
~~~

In this example, negative numbers are represented with parentheses instead of a minus sign. Strict parsing must follow the configured negative prefix/suffix; do not assume every negative number begins with a minus character.

## 7. Lenient vs. Strict with U+2212/U+002D

Suppose a locale's format uses U+002D. Input from a PDF document may contain U+2212. The two strings look nearly identical:

~~~java
String asciiMinus = "-1234.5";        // U+002D
String unicodeMinus = "\u22121234.5"; // U+2212
~~~

In lenient mode, `DecimalFormat` uses LDML loose matching for the minus sign in negative subpatterns. Thus, an implementation may accept U+2212 as a variant of U+002D.

In strict mode, the parser requires the sign prescribed by the format. If the locale uses U+002D, then U+2212 is not the same character; if the locale uses U+2212, then U+002D is not the same character.

Example testing against the actual symbol:

~~~java
Locale locale = Locale.US;

NumberFormat numberFormat = NumberFormat.getNumberInstance(locale);
if (!(numberFormat instanceof DecimalFormat decimalFormat)) {
    throw new IllegalStateException("DecimalFormat required to inspect symbols");
}

DecimalFormatSymbols symbols = decimalFormat.getDecimalFormatSymbols();
decimalFormat.setGroupingUsed(false);

char localeMinus = symbols.getMinusSign();
char decimal = symbols.getDecimalSeparator();

String localeMinusInput =
        "" + localeMinus + "1234" + decimal + "5";

char alternateMinus = localeMinus == '\u2212'
        ? '\u002D'
        : '\u2212';

String alternateInput =
        "" + alternateMinus + "1234" + decimal + "5";

decimalFormat.setStrict(true);
Number strictValue = parseEntire(decimalFormat, localeMinusInput);

// If alternateMinus differs from the locale's sign, strict parsing must reject it.
try {
    parseEntire(decimalFormat, alternateInput);
    throw new AssertionError("Strict mode accepted a non-locale sign");
} catch (ParseException expected) {
    System.out.println("Non-locale minus sign rejected");
}

decimalFormat.setStrict(false);
// Lenient mode may accept alternateMinus via loose matching.
try {
    Number lenientValue = parseEntire(decimalFormat, alternateInput);
    System.out.println("Lenient mode accepted alternate minus sign: " + lenientValue);
} catch (ParseException notAcceptedByProvider) {
    System.out.println("This locale provider does not accept the minus sign variant");
}
~~~

Lenient results depend on the loose-matching implementation and locale data. If an application needs a strict input contract, enable strict mode and accept only the character specified by the format.

Do not replace every Unicode dash with an ASCII hyphen-minus. Blind normalization can turn a hyphen in text into a minus sign. If business rules accept a specific set of variants, explicitly define the allowed code points and normalize only those exact characters before parsing.

## 8. Strict Mode and Grouping/Decimal Separators

The minus sign is not the only locale difference. Grouping and decimal separators also determine valid strings.

| Locale | Localized number example | Decimal separator | Grouping separator |
|---|---|---|---|
| `Locale.US` | 1,234.50 | . | , |
| `Locale.GERMANY` | 1.234,50 | , | . |
| `Locale.FRANCE` | Depends on runtime locale data | Taken from symbols | May be a Unicode space |

Do not manually replace commas with periods using string manipulation. Let the locale-specific parser read the proper symbols.

You can print code points to diagnose input copied from Excel, PDF, browsers, or external systems:

~~~java
static void printSymbols(Locale locale) {
    DecimalFormatSymbols symbols =
            DecimalFormatSymbols.getInstance(locale);

    System.out.printf(
            "%s: minus=U+%04X, decimal=U+%04X, grouping=U+%04X%n",
            locale,
            (int) symbols.getMinusSign(),
            (int) symbols.getDecimalSeparator(),
            (int) symbols.getGroupingSeparator()
    );
}
~~~

Some locales use a non-breaking space or narrow no-break space as a grouping separator. Two space characters can look identical while having different code points. Strict parsing helps detect input that does not adhere to the symbols and grouping conventions used by the format.

## 9. Currency Formats and Accounting Style

Currency formats can have different prefixes/suffixes across locales. Some locales have an accounting style: negative amounts are enclosed in parentheses instead of having a minus sign.

For example:

~~~java
Locale accountingLocale =
        Locale.forLanguageTag("en-US-u-cf-account");

NumberFormat currency =
        NumberFormat.getCurrencyInstance(accountingLocale);

currency.setStrict(true);
~~~

The `cf-account` locale extension requests the accounting currency style if the locale provider supports it. In that case, negative strings may be formatted like `($123.45)` instead of `-$123.45`.

Strict parsing must match the prefix/suffix of the actual currency format. Do not prepend a minus sign to currency strings when the format uses an accounting pattern.

## 10. Returned Number Types and Precision

By default, `DecimalFormat.parse()` may return `Long` if an integer value fits; in other cases it may return `Double`. If exact decimal precision must be preserved, enable `setParseBigDecimal(true)` when the format is `DecimalFormat`:

~~~java
NumberFormat format = NumberFormat.getNumberInstance(Locale.GERMANY);

if (format instanceof DecimalFormat decimalFormat) {
    decimalFormat.setStrict(true);
    decimalFormat.setParseBigDecimal(true);

    Number parsed = parseEntire(decimalFormat, "1.234,50");
    BigDecimal amount = (BigDecimal) parsed;
}
~~~

`setParseBigDecimal` is a method on `DecimalFormat`, not on `NumberFormat`. Check the type before calling it.

There is a special case to note when parsing negative zero:

- `BigDecimal(0)` is returned if `isParseBigDecimal()` is `true`; the negative sign of zero is lost.
- `Long(0)` is returned when parsing integer only.
- `Double(-0.0)` is returned when both BigDecimal parsing and integer-only parsing are disabled.

If business logic needs to distinguish `-0.0` from `0.0`, do not convert the result to `BigDecimal` before preserving the negative-zero sign information.

## 11. Commonly Misunderstood Parsing Configurations

### 11.1. setParseIntegerOnly is not strict validation

`setParseIntegerOnly(true)` only tells the parser to read the integer part and stop at the decimal separator. For example, `123.45` in the US locale can be parsed as `123`.

If business logic requires pure integers, combine strict parsing with full-input consumption checking; do not use `setParseIntegerOnly` as a way to reject fractional parts.

### 11.2. setGroupingUsed(false) also affects parsing

`setGroupingUsed(false)` does not merely turn off grouping separators during formatting. It also makes the parser not expect grouping separators. In strict mode, strings that still contain grouping separators are rejected.

### 11.3. Strict does not replace business validation

Strict parsing validates locale-based syntax, not:

- Whether the value lies within the valid business domain.
- Whether the amount is greater than 0 or within limits.
- Whether the currency unit matches the transaction.
- Whether the number of decimal places meets business rules.
- Whether the data is valid with respect to authorization or provenance.

After parsing, the application still needs to validate range, scale, sign, and business constraints.

### 11.4. NumberFormat is not thread-safe

`NumberFormat` and `DecimalFormat` are generally unsynchronized. Do not share the same instance across multiple threads without external synchronization. It is better to create a dedicated instance per request/thread or use a safe formatter management mechanism.

## 12. Complete Example: Parsing Locale Numbers and Testing Minus Signs

~~~java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.ParseException;
import java.text.ParsePosition;
import java.util.Locale;

public class StrictLocaleNumberParsing {
    static Number parseEntire(NumberFormat format, String input)
            throws ParseException {
        ParsePosition position = new ParsePosition(0);
        Number value = format.parse(input, position);

        if (value == null || position.getIndex() != input.length()) {
            int errorIndex = position.getErrorIndex() >= 0
                    ? position.getErrorIndex()
                    : position.getIndex();

            throw new ParseException("Invalid localized number", errorIndex);
        }

        return value;
    }

    static DecimalFormat newStrictDecimalFormat(Locale locale) {
        NumberFormat format = NumberFormat.getNumberInstance(locale);

        if (!(format instanceof DecimalFormat decimalFormat)) {
            throw new IllegalStateException(
                    "Locale provider did not return a DecimalFormat"
            );
        }

        decimalFormat.setStrict(true);
        decimalFormat.setParseBigDecimal(true);
        return decimalFormat;
    }

    public static void main(String[] args) throws Exception {
        Locale locale = Locale.GERMANY;
        DecimalFormat format = newStrictDecimalFormat(locale);

        DecimalFormatSymbols symbols =
                format.getDecimalFormatSymbols();

        char minus = symbols.getMinusSign();
        char decimal = symbols.getDecimalSeparator();

        String valid = "" + minus + "1234" + decimal + "50";
        BigDecimal value = (BigDecimal) parseEntire(format, valid);

        System.out.println("Locale: " + locale);
        System.out.printf("Locale minus: U+%04X%n", (int) minus);
        System.out.println("Parsed value: " + value);

        String invalidGrouping = "12.34,50";

        try {
            parseEntire(format, invalidGrouping);
            throw new AssertionError("Invalid grouping was accepted");
        } catch (ParseException expected) {
            System.out.println("Invalid grouping rejected");
        }

        String trailingText = valid + " EUR";

        try {
            parseEntire(format, trailingText);
            throw new AssertionError("Trailing characters were accepted");
        } catch (ParseException expected) {
            System.out.println("Trailing characters rejected");
        }
    }
}
~~~

The example uses `Locale.GERMANY` so the parser pulls the minus sign and decimal separator from symbols. Do not assume the code points of the minus sign or separators are identical across runtimes.

## 13. Recommended Test Suite

| Category | Input | Purpose |
|---|---|---|
| Valid locale | 1,234.50 with US | Accept proper grouping/decimal |
| Other locale | 1.234,50 with US | Reject conventions of another locale |
| Invalid grouping | 12,34.50 with US | Reject incorrect grouping size |
| Grouping disabled | Grouping separator in input | Reject when `setGroupingUsed(false)` |
| Locale minus sign | Use `getMinusSign()` | Accept the proper minus sign |
| Non-locale Unicode minus | Swap U+002D ↔ U+2212 | Strict rejects the non-locale sign |
| Lenient minus | Same input with alternate sign | Verify loose matching |
| Prefix/suffix | Currency or percent | Require prefix/suffix per format |
| Trailing literal | 123.45abc | Do not ignore trailing text |
| Negative zero | -0 | Check negative sign preservation requirement |
| Unicode digits | Digits from another numbering system | Verify locale/numbering system |
| Other provider | Custom locale service provider | Verify `setStrict` support |

Locale test results depend on the JDK build and locale service provider. Run tests on the actual production runtime rather than hard-coding output from one development machine as the baseline for all environments.

## 14. Choosing a Parser by Data Type

| Data | Approach |
|---|---|
| User-entered numbers per UI language/locale | Locale-aware `NumberFormat`, strict mode, and full-string validation |
| User-entered currency with symbol | `getCurrencyInstance(locale)` with strict mode |
| CSV import with known locale conventions | Choose an explicit locale, validate grouping and decimal separators |
| JSON/API/wire formats using dot and fixed syntax | Use protocol-format parsers, such as `BigDecimal(String)` for canonical decimals |
| Protocol ASCII integers | Use `Integer.parseInt` or `Long.parseLong` |
| Free text requiring number extraction | Controlled lenient parsing with contextual verification of the result |

Do not use the server's default locale implicitly for stored data or inter-service communication. For machine-to-machine protocols, define an invariant format; for user interfaces, choose the locale per user or business configuration.

## 15. Conclusion

`NumberFormat.setStrict(true)` makes the parser validate numeric strings against the format's and locale's conventions. It is especially important when the application needs to validate entered input rather than merely trying to extract a numeric value from text.

Key points to remember:

- `setStrict` and `isStrict` have been available since Java 23, remain usable on JDK 26/27, and are stable APIs.
- Default lenient parsing permits some loose matching, including U+2212 and U+002D minus variants.
- Strict parsing checks prefixes/suffixes, grouping, separators, characters, and the minus sign per locale.
- Obtain the minus sign from `DecimalFormatSymbols.getMinusSign()`; do not hard-code the ASCII hyphen-minus for all locales.
- U+2212 MINUS SIGN differs from U+002D HYPHEN-MINUS; U+2010 HYPHEN and U+2013 EN DASH are not the same characters either.
- Use `ParsePosition` and check `getIndex()` to ensure the entire input was consumed.
- When exact decimal precision is needed, consider `DecimalFormat.setParseBigDecimal(true)` and understand negative-zero behavior.
- Check whether the provider supports strict mode; unsupported implementations may throw `UnsupportedOperationException`.
- Formatters are not thread-safe; do not share instances across threads without synchronization.

Strict parsing validates numeric syntax according to locale. After a successful parse, the application must still validate value ranges, precision, and business rules.

## Official References

- [NumberFormat — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html)
- [DecimalFormat — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html)
- [DecimalFormatSymbols — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/DecimalFormatSymbols.html)
- [NumberFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html)
- [DecimalFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/DecimalFormat.html)
- [New API List — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/new-list.html)
- [Unicode Locale Data Markup Language (LDML), Numbers](https://www.unicode.org/reports/tr35/tr35-78/tr35-numbers.html)
