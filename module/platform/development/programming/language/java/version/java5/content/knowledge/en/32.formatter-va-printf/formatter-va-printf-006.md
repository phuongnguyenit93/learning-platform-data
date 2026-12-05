# Formatting Integers, Floating-Point Numbers, and BigDecimal

## 1. Why is number formatting needed?

Numeric values in a program often need to be converted into strings for display, logging, exporting reports, or building messages. The same value may need different representations depending on the purpose:

- Integers may need thousands grouping separators or fixed width.
- Floating-point numbers may need a specific number of digits after the decimal point, scientific notation, or significant digits.
- `BigDecimal` needs to preserve clear decimal semantics, especially for monetary amounts and business data.
- User-facing display strings need to follow locale conventions for decimal points and grouping separators.

Java provides `Formatter`, `String.format()`, and `printf()` to format data according to format strings. These APIs were introduced in Java 5 and are still used in modern Java.

Formatting only produces a text representation. It does not alter the original numeric value and does not replace rules for calculation, rounding, or data storage.

## 2. Formatter, String.format, and printf

Three common usage patterns:

| API | Result | When to use |
| --- | --- | --- |
| `String.format(...)` | Returns String | Creating formatted strings to store, log, or pass along |
| `System.out.printf(...)` | Writes directly to PrintStream | Printing information to the console |
| `Formatter` | Writes to an Appendable or other output destination | Needing multiple formats into the same destination |

Example:

~~~java
String message = String.format("Total: %,.2f", 1234567.5);
System.out.printf("Total: %,.2f%n", 1234567.5);
~~~

Both use the same format conversion syntax. `printf` is a direct-write approach, while `String.format` creates a string.

If no explicit Locale is passed, standard overloads use the JVM's default locale. For output needing stability across machines, specify an explicit locale.

Short code snippets in this lesson focus on conversions and results. When assembling into a complete Java class, add imports for the types used, typically `java.util.Locale`, `java.math.BigDecimal`, `java.math.BigInteger`, and `java.math.RoundingMode`.

## 3. Format specifier structure

A format specifier has the general form:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Meaning:

- `%`: starts a format specifier.
- `argument_index$`: selects an argument by position, starting from 1.
- `flags`: controls sign, alignment, grouping, or padding.
- `width`: minimum width of the result field.
- `.precision`: precision or number of digits to display depending on conversion.
- `conversion`: type of data to format, such as `d`, `f`, `e`, `g`.

Example:

~~~java
System.out.printf(Locale.US, "ID=%1$08d, amount=%2$,.2f%n",
        42, 12345.678);
~~~

Result:

~~~text
ID=00000042, amount=12,345.68
~~~

Argument indices allow reusing or reordering arguments without depending on sequential order. Width is a minimum width; if data is longer than width, Formatter still prints all data rather than truncating it.

## 4. Formatting integers with %d

Conversion `d` is used for decimal integers. Common types include `byte`, `short`, `int`, `long`, and their corresponding wrappers; `BigInteger` is also supported.

~~~java
System.out.printf("int=%d, long=%d%n", 125, 9000000000L);
System.out.printf("big=%d%n", new BigInteger("12345678901234567890"));
~~~

Do not use `%d` directly for `BigDecimal`. If business logic requires taking the exact integer part without allowing loss of fractional part, you can convert using `toBigIntegerExact()`; the method will throw ArithmeticException if the value has a non-zero fractional part.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;

BigDecimal quantity = new BigDecimal("125.00");
BigInteger whole = quantity.toBigIntegerExact();

System.out.printf("quantity=%d%n", whole);
~~~

If you need to truncate or round the fractional part before converting, do so explicitly per business rules instead of casting or formatting to hide the fractional part.

## 5. Formatting integers with width and flags

Some useful flags:

| Flag | Meaning | Example |
| --- | --- | --- |
| `+` | Always show plus or minus sign | `%+d` |
| space | Add a space before positive numbers | `% d` |
| `0` | Zero-pad on the left | `%08d` |
| `-` | Left-align within given width | `%-8d` |
| `,` | Use locale-specific grouping separator | `%,d` |
| `(` | Enclose negative numbers in parentheses | `%(d` |

Example:

~~~java
System.out.printf(Locale.US, "%+d%n", 42);
System.out.printf(Locale.US, "%08d%n", 42);
System.out.printf(Locale.US, "%-8d|%n", 42);
System.out.printf(Locale.US, "%,d%n", 123456789);
System.out.printf(Locale.US, "%(d%n", -42);
~~~

Some flags cannot be combined arbitrarily. For example, `+` and space express two different sign choices; `-` and `0` have conflicting padding semantics. Invalid formats may throw exceptions at runtime.

Width is not a length limit. If you need to truncate strings or limit data, process separately before formatting.

## 6. Formatting floating-point numbers with %f

Conversion `f` displays fixed-point decimal notation. Precision specifies the number of digits after the decimal point; if precision is omitted, Formatter defaults to six digits after the decimal point for this conversion.

~~~java
double price = 19.5;

System.out.printf(Locale.US, "%f%n", price);
System.out.printf(Locale.US, "%.2f%n", price);
System.out.printf(Locale.US, "%10.2f%n", price);
System.out.printf(Locale.US, "%,.2f%n", 1234567.891);
~~~

Sample output:

~~~text
19.500000
19.50
     19.50
1,234,567.89
~~~

`%.2f` requests displaying two digits after the decimal point. Formatter may round the printed representation; the original double or BigDecimal value is not modified.

Do not use printing two digits to assume data has been rounded and stored to two decimal places. If business logic requires a fixed scale, normalize the value separately before formatting.

## 7. Scientific notation with %e

Conversion `e` represents numbers in scientific notation with an exponent:

~~~java
double distance = 125000000.0;

System.out.printf(Locale.US, "%e%n", distance);
System.out.printf(Locale.US, "%.3e%n", distance);
~~~

Sample output:

~~~text
1.250000e+08
1.250e+08
~~~

Scientific notation is useful when numbers are very large or very small, or when emphasizing significant digits instead of fixed decimal places.

For data needing to be displayed as ordinary decimals, `%f` is easier to read. For technical or measurement data, `%e` can make magnitude and precision easier to discern.

## 8. General format with %g

Conversion `g` chooses decimal or scientific representation depending on magnitude and precision. The precision of `g` represents the number of significant digits, not the number of digits after the decimal point.

~~~java
double measurement = 12345.6789;

System.out.printf(Locale.US, "%.5g%n", measurement);
System.out.printf(Locale.US, "%.3g%n", measurement);
~~~

Use `%g` when wanting to limit significant digits without fixing the number of decimal places. The choice between standard and scientific forms depends on conversion rules.

Do not confuse `%.3g` with `%.3f`: the former limits significant digits; the latter displays three digits after the decimal point.

## 9. Locale affects decimal points and grouping

Number formatting depends on locale. For example, the same number 12345.67 can be represented with different grouping and decimal separators.

~~~java
double amount = 12345.67;

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.GERMANY, "%,.2f%n", amount);
~~~

Sample output:

~~~text
12,345.67
12.345,67
~~~

Common differences:

- The decimal separator may be a dot or a comma.
- The thousands grouping separator may change.
- Certain conventions for signs and display depend on locale.

For user interfaces, use a locale matching the user's language/region. For logs, exchange files, or output needing stability, pass an explicit locale such as `Locale.US` so it does not depend on the running machine's configuration.

Do not generate machine-readable data using the user machine's default locale. Output with changing decimal separators can cause errors when another system parses the string.

## 10. Passing Locale explicitly

Overloads of `String.format`, `Formatter.format`, and `PrintStream.printf` allow passing Locale:

~~~java
String us = String.format(Locale.US, "%,.2f", 12345.67);
String germany = String.format(Locale.GERMANY, "%,.2f", 12345.67);

System.out.println(us);
System.out.println(germany);
~~~

If Locale is omitted, the application uses the default locale. This can cause the same code to produce different output across developer machines, servers, and production environments.

Pass Locale directly at the formatting point if output has specific requirements. Do not change the JVM-wide default locale just to format one string because it can affect other parts of the application.

## 11. BigDecimal: exact decimal representation

`BigDecimal` represents a decimal number using an unscaled value and a scale. It is suitable for decimal calculations needing precision control, such as currency, rates, or business figures.

Create BigDecimal from strings when needing exact representation of a decimal literal:

~~~java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.08");
~~~

Avoid using the `new BigDecimal(double)` constructor for monetary or decimal literals needing accuracy:

~~~java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal preferred = new BigDecimal("0.1");
~~~

`double` values are stored in binary; many decimal fractions have no finite binary representation. The constructor taking `double` converts that binary value to BigDecimal, which can produce unexpected digits.

`BigDecimal.valueOf(double)` is usually more predictable than the double constructor because it uses the canonical decimal representation of double, but when business data starts from strings or decimal sources, using strings remains clearest.

## 12. Scale and precision of BigDecimal

Two concepts to distinguish:

- **Scale:** the number of digits to the right of the decimal point in the BigDecimal representation.
- **Precision:** the total number of digits in the unscaled value.

~~~java
BigDecimal a = new BigDecimal("12.30");
BigDecimal b = new BigDecimal("12.3");

System.out.println(a.scale());     // 2
System.out.println(b.scale());     // 1
System.out.println(a.precision()); // 4
System.out.println(b.precision()); // 3
~~~

Two values can compare equal arithmetically yet differ in scale. `BigDecimal.equals()` checks both value and scale; `compareTo()` compares arithmetic value.

This affects testing and business logic. If you only care about arithmetic value, use `compareTo()` to compare; if scale is part of the data contract, preserve and check scale explicitly.

## 13. Formatting BigDecimal with %f, %e, and %g

Formatter supports BigDecimal for floating-point conversions such as `f`, `e`, and `g`.

~~~java
BigDecimal amount = new BigDecimal("12345.6789");

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.US, "%.4e%n", amount);
System.out.printf(Locale.US, "%.6g%n", amount);
~~~

- `%,.2f`: fixed decimal form, with grouping and two digits after the decimal point.
- `%.4e`: scientific notation with four digits after the decimal point.
- `%.6g`: general form with six significant digits.

Formatting with limited precision may round the displayed part. It does not modify the scale or content of the original BigDecimal object.

`%d` is not a conversion for BigDecimal. If an integer representation is needed, explicitly determine whether discarding the fractional part is allowed and convert using an appropriate method.

## 14. Business rounding with setScale

When the number of decimal digits is a business rule, round with BigDecimal before formatting. `setScale` returns a new BigDecimal because BigDecimal is immutable.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("19.995");

BigDecimal halfUp = raw.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = raw.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(halfUp.toPlainString());
System.out.println(halfEven.toPlainString());
~~~

Common modes:

| RoundingMode | General meaning |
| --- | --- |
| `UP` | Round away from 0 when digits must be discarded |
| `DOWN` | Truncate toward 0 |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | When exactly halfway, round away from 0 |
| `HALF_DOWN` | When exactly halfway, round toward 0 |
| `HALF_EVEN` | When exactly halfway, choose even last digit |
| `UNNECESSARY` | Rounding not allowed; if rounding is needed, throws ArithmeticException |

The rounding policy must be dictated by business requirements. Do not assume all monetary amounts use HALF_UP or HALF_EVEN.

After normalizing scale, use Formatter to build the string:

~~~java
BigDecimal payable = raw.setScale(2, RoundingMode.HALF_UP);
String text = String.format(Locale.US, "%,.2f", payable);
~~~

Thus, the calculation step and presentation step are separated, easy to test, and easy to change.

## 15. Differences between BigDecimal.toPlainString and Formatter

`BigDecimal.toString()` may use exponential notation depending on precision and scale. `toPlainString()` always returns a decimal representation without using exponents.

~~~java
BigDecimal value = new BigDecimal("1E+6");

System.out.println(value.toString());
System.out.println(value.toPlainString());
~~~

Use `toPlainString()` when needing a full plain decimal representation without requiring locale or thousands grouping.

Use Formatter when needing width, grouping, precision, signs, or locale. The two tools have different goals:

- `toPlainString()`: plain representation of BigDecimal.
- `String.format()`/Formatter: presentation formatting according to format string rules.

Do not use formatted strings as sources for further calculations. Keep BigDecimal as numeric data and only convert to String at display or data export boundaries.

## 16. Grouping, padding, and signs for BigDecimal

Flags used with floating-point conversions are also useful for BigDecimal:

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("-1234567.8");

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.US, "%+,.2f%n", amount);
System.out.printf(Locale.US, "%(,.2f%n", amount);
System.out.printf(Locale.US, "%015,.2f%n", amount);
~~~

Formatting results depend on locale and width. Use grouping when readers need to distinguish thousands; use plus signs when needing signs for positive numbers too; use parentheses if reporting conventions require negative numbers in parentheses.

Do not use zero-padding as a business rule. Padding only changes the display string; it does not change the value or scale.

## 17. Argument index, reuse, and literals

Format strings can reference arguments by position:

~~~java
String line = String.format(
        Locale.US,
        "amount=%1$,.2f, amount-again=%1$.2f, count=%2$d",
        new BigDecimal("1250.50"),
        3
);
~~~

Argument indices start at 1. This is useful when a value appears multiple times in the same string.

Two special symbols:

- `%%`: prints a literal percent character.
- `%n`: newline according to platform convention.

~~~java
System.out.printf(Locale.US, "Progress: %d%%%n", 75);
~~~

The result is `Progress: 75%` and a newline. `%%` takes no arguments; `%n` takes no arguments either.

If you need to format a ratio like 0.75 as 75%, multiply per business rules then format the number and append a percent sign, or use NumberFormat percent when full locale conventions are needed. Do not confuse the literal `%%` symbol with automatic ratio conversion.

## 18. Formatter writing to Appendable

You can create a Formatter to write multiple values into the same StringBuilder:

~~~java
import java.math.BigDecimal;
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

formatter.format("count=%d%n", 12);
formatter.format("amount=%,.2f%n", new BigDecimal("1234.50"));

String result = output.toString();
formatter.close();
~~~

Formatter supports writing to Appendable destinations like StringBuilder. When wrapping a file or stream, manage lifecycle and close Formatter at the proper time; closing Formatter may close the output destination if that destination is a closeable resource.

Do not share the same mutable Formatter across multiple threads without external synchronization. Each thread or operation should have its own formatter, or guard sharing with a lock.

For simple needs, `String.format` is usually more concise and avoids managing a shared Formatter.

## 19. Common formatting errors

Format strings are checked at runtime, so wrong conversions or wrong argument types can throw exceptions.

| Error | Example | How to handle |
| --- | --- | --- |
| Type mismatch with conversion | `"%d", new BigDecimal("10")` | Use an appropriate conversion like `%f` or convert types intentionally |
| Missing argument | `"%d %f", 10` | Pass enough arguments |
| Invalid conversion | `"%q"` | Use a conversion supported by Formatter |
| Invalid precision | Using precision with disallowed conversion | Check conversion rules |
| Incompatible flags | Combining unsupported flags | Only use valid flag combinations |
| Unexpected locale | Using default locale in machine-readable output | Pass an explicit Locale |
| Rounding only at formatting step | Calculation values still retain different precision | Normalize BigDecimal with setScale beforehand |
| Using double for money | May carry binary inaccuracy | Use BigDecimal from strings or decimal sources |

Possible exceptions include `IllegalFormatConversionException`, `MissingFormatArgumentException`, `UnknownFormatConversionException`, `IllegalFormatPrecisionException`, and `FormatFlagsConversionMismatchException`.

Do not broadly catch all RuntimeExceptions and ignore formatting errors. Format strings are usually part of code; inspect and test format strings with corresponding data types.

## 20. Choosing tools by purpose

| Need | Suitable tool |
| --- | --- |
| Printing integers or floating-point numbers with width/precision | Formatter, printf |
| Creating formatted strings | String.format |
| Formatting numbers with a specific locale | String.format(Locale, ...), printf(Locale, ...) |
| Preserving exact decimal values | BigDecimal |
| Normalizing decimal digits per business rules | BigDecimal.setScale and RoundingMode |
| Getting BigDecimal string without exponent | BigDecimal.toPlainString |
| Formatting currency or percentages by locale | NumberFormat |
| Parsing numeric strings by locale | NumberFormat/DecimalFormat with ParsePosition or parse |

Formatter is a flexible presentation tool, but it does not replace BigDecimal for decimal arithmetic, nor does it replace NumberFormat for complex locale-based currency/percent rules.

Separate the three responsibilities: numeric types for computation, rounding rules for determining business values, and formatter for presentation.

## 21. Practice exercises

**Exercise 1 — Integer formatting.** Print an int, long, and BigInteger with `%d`, width, zero-padding, and grouping. Explain why width is a minimum width.

**Exercise 2 — Comparing f/e/g.** Use the same double with `%.2f`, `%.3e`, and `%.5g`. Describe the difference between digits after the decimal point and significant digits.

**Exercise 3 — Locale.** Format 1234567.89 using Locale.US and Locale.GERMANY. Verify the differing decimal and grouping separators.

**Exercise 4 — BigDecimal source.** Compare `new BigDecimal(0.1)`, `BigDecimal.valueOf(0.1)`, and `new BigDecimal("0.1")`. Explain how to choose the source for creating decimal values.

**Exercise 5 — Scale and precision.** Compare BigDecimal "12.30" with "12.3" using equals and compareTo. Record the scale/precision of each value.

**Exercise 6 — Business rounding.** Use setScale with HALF_UP, HALF_EVEN, DOWN, and UNNECESSARY on values exactly halfway between two scale levels. Determine the results and cases throwing exceptions.

**Exercise 7 — Formatting BigDecimal.** Format a monetary amount with `%,.2f`, then normalize with setScale before formatting. Explain why the two steps have different responsibilities.

**Exercise 8 — Testing format strings.** Create cases of type mismatch, missing argument, invalid conversion, and invalid flags. Identify corresponding exceptions and fix the formats.

**Exercise 9 — Choosing APIs.** For machine-readable logs, user interfaces, monetary amounts, and non-exponential decimal strings, choose explicit Locale, Formatter, NumberFormat, or BigDecimal.toPlainString appropriately.

## 22. Takeaways

- `Formatter`, `String.format()`, and `printf()` are Java 5 APIs still applicable for producing text representations of numbers.
- Format specifiers have the structure of argument index, flags, width, precision, and conversion.
- `%d` is for integers; `%f`, `%e`, `%g` are used for floating-point numbers and BigDecimal per conversion contracts.
- Width is a minimum width; precision carries different meanings across conversions, such as digits after the decimal point for `f` and significant digits for `g`.
- Locale affects decimal points and grouping; pass an explicit Locale for output needing stability.
- BigDecimal should be created from strings when exact decimal representation is needed; avoid the double constructor for business literals.
- Scale and precision are two distinct concepts; equals considers scale as well, while compareTo compares arithmetic value.
- Formatter only formats presentation; use setScale and RoundingMode to enforce business rounding rules.
- BigDecimal is immutable; setScale returns a new object. toPlainString does not use exponents, while Formatter supports locale, width, precision, and grouping.
- Choose NumberFormat for locale-based currency/percent and Formatter for general format strings.
