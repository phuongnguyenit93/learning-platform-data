# Format String Syntax and Conversion Specifiers

## 1. What are Formatter and printf used for?

`Formatter` provides a way to create structured strings from data using conversion specifiers. Instead of manually concatenating strings, we write a format string describing the position, data type, width, precision, and display format of each argument.

Java 5 introduced `java.util.Formatter` into the standard library. Familiar APIs include:

- `System.out.printf(...)` and `PrintStream.printf(...)` to format and write to output.
- `String.format(...)` to create a formatted string.
- `Formatter.format(...)` to write results to a destination such as `StringBuilder`, a stream, or an `Appendable` object.

All three are based on the formatting syntax of `Formatter`. Understanding a format specifier helps read and write both printf statements and String.format calls.

Example:

~~~java
String name = "An";
int score = 95;

System.out.printf("Hoc vien: %s, diem: %d%n", name, score);

String message = String.format(
    "Hoc vien: %s, diem: %d",
    name,
    score
);
~~~

Format strings make output structure readable and consistent. They are especially useful when generating reports, CLI messages, simple structured logs, displaying metrics, and formatting text for users.

This lesson belongs to the **Formatter and printf** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on conversion specifier structure, conversion groups, argument indexing, flags, width, precision, locale, formatting errors, and how to choose the right API in modern Java.

## 2. General structure of a conversion specifier

A format specifier has the structure:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Components:

| Component | Meaning | Example |
|---|---|---|
| `%` | Starts a format specifier | `%d` |
| `argument_index$` | Selects an argument by position, starting from 1 | `%2$s` |
| `flags` | Controls how the value is displayed | `%-10s`, `%+d` |
| `width` | Minimum width of the result field | `%8d` |
| `.precision` | Precision or maximum number of characters depending on conversion | `%.2f`, `%.5s` |
| `conversion` | Type of conversion to perform | `s`, `d`, `f` |

Not every conversion supports every flag, width, or precision. If an invalid combination is used, `Formatter` throws an exception in the `IllegalFormatException` group.

Example:

~~~java
String product = "Keyboard";
double price = 1250.5;

String line = String.format(
    "%-12s | %10.2f",
    product,
    price
);
~~~

In the example:

- `%-12s`: displays the string in a field with a minimum width of 12 characters, left-aligned.
- `%10.2f`: displays the floating-point number in a field with a minimum width of 10 characters, with 2 digits after the decimal point.
- `|` is a normal character, not a conversion specifier.

Width is a minimum width. If the content is longer than the width, `Formatter` does not automatically truncate the content. Precision has different meanings depending on the conversion: with `%s` it limits the number of characters, while with `%f` it specifies the number of digits after the decimal point.

## 3. Sequential arguments, argument index, and reusing arguments

By default, conversion specifiers consume arguments sequentially in order of appearance:

~~~java
String result = String.format(
    "%s scored %d points",
    "An",
    95
);
~~~

An argument can be selected explicitly using a 1-based index:

~~~java
String result = String.format(
    "%2$d points - %1$s",
    "An",
    95
);
~~~

The result still uses the name in the first argument and the score in the second argument, even though the order of appearance in the format string has been reversed.

The `<` flag can be used to reuse the most recently referenced argument:

~~~java
String result = String.format(
    "%1$s: %2$d; again %<d",
    "An",
    95
);
~~~

`%<d` reuses the most recent integer argument, which is `95`, instead of consuming a new argument.

A format string can mix sequential arguments and explicit indices, but mixing them often makes it hard to read and error-prone when editing. For long messages or those needing word order changes across languages, prefer explicit indices for placeholders.

Rules to remember:

- Argument indices start at `1`, not `0`.
- `<` reuses the most recently referenced argument.
- `<` is not combined with `argument_index$` in the same specifier.
- The `%%` and `%n` specifiers do not consume arguments.

## 4. Width: minimum width of a field

Width specifies the minimum number of characters reserved for the result. If the result is shorter than the width, `Formatter` pads with spaces or zero characters according to the flags. If the result is longer than the width, the result is kept intact.

~~~java
System.out.printf("|%8s|%n", "Java");
System.out.printf("|%-8s|%n", "Java");
System.out.printf("|%5d|%n", 42);
~~~

Sample output:

~~~text
|    Java|
|Java    |
|   42|
~~~

- `%8s`: right-aligned by default.
- `%-8s`: left-aligned.
- `%5d`: integer right-aligned in a field with a minimum width of 5.

Width is useful for creating columns in text reports. It is not a pixel-based alignment mechanism and does not guarantee that a table will align when data contains Unicode characters with different display widths or when terminal fonts have different rendering rules.

## 5. Precision: meaning depends on conversion

Precision always starts with a dot followed by a non-negative integer. Its interpretation depends on the conversion type.

With the `%s` string conversion, precision limits the maximum number of characters:

~~~java
System.out.printf("%.5s%n", "Concurrent");
~~~

The result is `Concu`.

With the `%f` floating-point conversion, precision specifies the number of digits after the decimal point:

~~~java
System.out.printf("%.2f%n", 12.3456);
~~~

The result typically displays `12.35` according to number formatting rounding rules.

With `%e`, precision specifies the number of digits after the decimal point in scientific notation. With `%g`, precision specifies the number of significant digits.

Do not apply precision mechanically:

- `%d`, `%o`, and `%x` do not support precision.
- `%c` does not support precision.
- `%s` uses precision as a character limit.
- `%f`, `%e`, `%g` use precision according to floating-point rules.

When precision is invalid for a conversion, `Formatter` throws `IllegalFormatPrecisionException`.

## 6. Commonly used flags

Flags appear after the argument index and before the width.

| Flag | Common meaning | Example |
|---|---|---|
| `-` | Left-align within width | `%-10s` |
| `+` | Always show sign for signed numbers | `%+d` |
| space | Add a space before positive numbers | `% d` |
| `0` | Pad with leading zeros on the left | `%08d` |
| `,` | Use locale-specific thousands grouping separator | `%,d` |
| `(` | Enclose negative numbers in parentheses | `%(d` |
| `#` | Alternate form for certain conversions | `%#x`, `%#o` |
| `<` | Reuse the previous argument | `%<s` |

Example:

~~~java
System.out.printf("%+d%n", 42);
System.out.printf("%08d%n", 42);
System.out.printf("%,d%n", 1234567);
System.out.printf("%(d%n", -42);
System.out.printf("%#x%n", 255);
~~~

Some flags are mutually exclusive or only valid for a specific group of conversions:

- `+` and space cannot be used together.
- `-` and `0` cannot be used together.
- `,` applies only to certain numeric conversions.
- `#` is only valid with conversions that support an alternate form.
- `<` is an argument reference flag, not a presentation flag.

Do not try to memorize a single flag combination for every conversion. Check the specific conversion and use a small test to verify the format string before putting it into important messages.

## 7. Conversions for strings, booleans, and hash codes

General conversions:

| Conversion | Meaning |
|---|---|
| `%s` / `%S` | Converts argument to string; `%S` uppercases according to locale |
| `%b` / `%B` | Displays boolean value |
| `%h` / `%H` | Displays hash code in hexadecimal |

Example:

~~~java
String user = "An";
Boolean active = Boolean.TRUE;

System.out.printf("user=%s, active=%b%n", user, active);
System.out.printf("USER=%S%n", user);
System.out.printf("hash=%h%n", user);
~~~

With `%s`:

- If the argument implements `Formattable`, `Formatter` invokes that object's formatting protocol.
- Otherwise, the argument is converted via `toString()`.
- If the argument is `null`, the result is the string `null`.

With `%b`:

- A `null` argument produces `false`.
- If the argument is `Boolean`, the result is that boolean value.
- For any non-null argument of another type, the result is `true`.

With `%h`, a null argument produces the string `null`; a non-null argument uses the object's hash code and represents it in hexadecimal. A hash code is not a unique identifier; do not use it in place of a business ID.

Do not pass sensitive objects arbitrarily into `%s`. `toString()` may contain tokens, personal information, or internal data. Define safe representations for logs and messages.

## 8. Conversions for characters

`%c` converts a character value into a Unicode character; `%C` uses the uppercase form according to the locale when appropriate.

~~~java
System.out.printf("%c%n", 'J');
System.out.printf("%c%n", 65);
~~~

Supported integer types must represent a valid code point. If the numeric value is not a valid Unicode code point, `Formatter` may throw `IllegalFormatCodePointException`.

Width can be used to align character columns:

~~~java
System.out.printf("|%4c|%n", 'A');
~~~

Do not use precision with `%c`. If you want to truncate a string to a certain number of characters, use `%s` with precision or process the string explicitly before formatting.

## 9. Conversions for integers

Three commonly used integer conversions:

| Conversion | Display format |
|---|---|
| `%d` | Decimal |
| `%o` | Octal |
| `%x` / `%X` | Hexadecimal |

Example:

~~~java
int value = 255;

System.out.printf("decimal=%d%n", value);
System.out.printf("octal=%o%n", value);
System.out.printf("hex=%x%n", value);
System.out.printf("HEX=%X%n", value);
System.out.printf("prefixed=%#x%n", value);
~~~

`%d` is suitable for counts and ordinary integer values. `%x` is useful when displaying bit masks, color codes, or technical values; `%o` is often used when octal representation is needed.

These conversions accept supported integer types such as `Byte`, `Short`, `Integer`, `Long`, `BigInteger`, and their corresponding primitive types. Passing a `String` or an incompatible type will cause `IllegalFormatConversionException`.

Atomicity of a numeric value is unrelated to how Formatter converts it. If a number is read from a shared variable, synchronization and taking a snapshot must be resolved before formatting.

## 10. Conversions for floating-point numbers

Common conversions:

| Conversion | Display format |
|---|---|
| `%f` | Decimal format |
| `%e` / `%E` | Scientific notation |
| `%g` / `%G` | Compact format based on significant digits |
| `%a` / `%A` | Hexadecimal floating-point format |

Example:

~~~java
double ratio = 0.125;

System.out.printf("%f%n", ratio);
System.out.printf("%.3f%n", ratio);
System.out.printf("%e%n", ratio);
System.out.printf("%.4g%n", ratio);
System.out.printf("%a%n", ratio);
~~~

`%f` defaults to displaying 6 digits after the decimal point if precision is not specified. `%e` also has a default precision according to Formatter's rules. `%g` chooses decimal or scientific format based on the value and precision.

For financial data, do not use `double` just because `%f` is easy to format. Use `BigDecimal` when exact decimal rules are needed, then format with the appropriate conversion:

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("1234.50");
System.out.printf("%.2f%n", amount);
~~~

Do not use a formatted string to perform subsequent calculations. Formatter creates a text representation; it does not replace numeric types and business rounding rules.

## 11. Percent sign and line separator

Two specifiers do not consume arguments:

- `%%` prints a `%` character.
- `%n` prints a platform-appropriate newline character.

~~~java
System.out.printf("Hoan tat: %.1f%%%n", 99.5);
~~~

Result:

~~~text
Hoan tat: 99.5%
~~~

Use `%n` when producing text output that needs to follow platform newline conventions. If formatting a protocol that requires exactly `\n` or `\r\n`, produce the exact string per the protocol specification instead of relying on `%n`.

Do not write a standalone `%` in a format string if you want to print a percent character; it starts a specifier and may cause `UnknownFormatConversionException` or another formatting error.

## 12. Date/time conversions with prefix t or T

Formatter has a date/time conversion group using the `%t` or `%T` prefix, followed by a suffix indicating the component to display.

Some common suffixes:

| Specifier | Meaning |
|---|---|
| `%tH` | 24-hour hour, with leading zero |
| `%tM` | Minute |
| `%tS` | Second |
| `%tL` | Millisecond |
| `%tY` | Four-digit year |
| `%ty` | Two-digit year |
| `%tm` | Numeric month |
| `%td` | Day of month, with leading zero |
| `%te` | Day of month, without required leading zero |
| `%tB` | Full month name |
| `%tb` | Abbreviated month name |
| `%tA` | Full day of week name |
| `%ta` | Abbreviated day of week name |
| `%tF` | Date format year-month-day |
| `%tT` | Time format hour-minute-second |

The `%t`/`%T` group uses date/time data supported by Formatter. In legacy code, you may encounter `Date`, `Calendar`, or `long` timestamps. When building new applications on Java 8+, prefer `java.time` and `DateTimeFormatter` for the modern date/time model; do not choose `Date`/`Calendar` just to take advantage of `%t` syntax.

`%T` uppercases the conversion according to the locale's rules for suffixes that support an uppercase form. Locale affects month names, weekday names, and certain display components.

## 13. Locale affects formatting results

The same number can be displayed differently depending on the locale:

- The decimal separator may be a period or a comma.
- The thousands grouping separator may differ.
- Month names, weekday names, and AM/PM may be localized.
- Some uppercase conversions depend on the locale.

Example:

~~~java
import java.util.Locale;

double amount = 12345.67;

String us = String.format(
    Locale.US,
    "%,.2f",
    amount
);

String germany = String.format(
    Locale.GERMANY,
    "%,.2f",
    amount
);

System.out.println(us);
System.out.println(germany);
~~~

Sample output:

~~~text
12,345.67
12.345,67
~~~

If a format string does not pass an explicit locale, Formatter uses the environment's default locale. This is suitable for user-facing interfaces if the application manages locales properly, but it can cause output to vary between development machines, servers, and deployment environments.

For logs, exchange files, or machine data requiring a fixed convention, specify an explicit locale. For decimal numbers needing a dot, `Locale.US` is an easy-to-understand choice; for machine protocols, it is even better to follow a protocol-specific format rather than using human-display strings.

## 14. Choosing between printf, String.format, and Formatter

| API | When to use | Result |
|---|---|---|
| `System.out.printf` | Print directly to console | Writes to standard output |
| `PrintStream.printf` | Write formatted output to a PrintStream | Returns PrintStream |
| `PrintWriter.printf` | Write formatted output to a PrintWriter | Returns PrintWriter |
| `String.format` | Create a formatted string in one call | Returns String |
| `Formatter` | Write multiple times to a destination or need to manage locale/Appendable | Formatter object |

`String.format` example:

~~~java
String label = String.format(
    "Order %05d",
    42
);
~~~

Example using Formatter with StringBuilder:

~~~java
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

try {
    formatter.format("%-12s %8.2f%n", "Coffee", 2.5);
    formatter.format("%-12s %8.2f%n", "Tea", 1.75);

    String report = output.toString();
    System.out.print(report);
} finally {
    formatter.close();
}
~~~

`Formatter` writes to the provided destination object. When closing Formatter, it may also close the destination if that destination is a `Closeable`; therefore, understand resource ownership before calling `close()`. With `StringBuilder`, there is no I/O resource to release. With streams or writers owned by the caller, avoid accidentally closing resources that the caller still needs.

`Formatter` is a stateful object and should not be shared for concurrent writes across multiple threads without external synchronization. Typically, use a local formatter for a single operation or synchronize explicitly when sharing is truly necessary.

## 15. Common format errors

`Formatter` reports errors using exceptions in the `IllegalFormatException` group. Some common errors:

| Exception | Common cause |
|---|---|
| `UnknownFormatConversionException` | Conversion is not recognized |
| `MissingFormatArgumentException` | Format string needs more arguments |
| `IllegalFormatConversionException` | Argument type is incompatible with conversion |
| `DuplicateFormatFlagsException` | A flag appears repeatedly |
| `IllegalFormatFlagsException` | Invalid flag combination |
| `MissingFormatWidthException` | Flag requires width but none is provided |
| `IllegalFormatPrecisionException` | Invalid precision |
| `FormatFlagsConversionMismatchException` | Flag cannot be used with conversion |
| `IllegalFormatCodePointException` | Value is not a valid Unicode code point |

Type mismatch example:

~~~java
String result = String.format("age=%d", "twenty");
~~~

`%d` requires an integer argument; passing a string will cause `IllegalFormatConversionException`.

Missing argument example:

~~~java
String result = String.format("name=%s, age=%d", "An");
~~~

The format string has two specifiers that consume arguments, but only one argument is passed, resulting in `MissingFormatArgumentException`.

Format errors usually appear at runtime, not at compile time. For fixed format strings, write tests for important formatting paths. When format strings come from configuration or users, validate and handle input errors.

## 16. Safety rules when formatting logs and data

Formatter only converts data into text; it does not automatically ensure the content is suitable for logging, HTML display, or passing into protocols.

Some principles:

- Do not put passwords, access tokens, secrets, or personal data into `%s`.
- Do not assume an object's `toString()` is safe for logging.
- Do not use formatted strings as machine data if locale or rounding may change.
- Do not concatenate untrusted content into a format string.
- When the format string is a constant, pass untrusted data in the argument position.
- If the output goes into HTML, SQL, shell, or URLs, still use escaping/parameterization mechanisms dedicated to that destination.

Safer example when data might contain `%` characters:

~~~java
String userInput = "100% ready";

String message = String.format(
    "User status: %s",
    userInput
);
~~~

The `%` character in the argument is treated as normal data. Conversely, if user input is used directly as the format string, `%` characters can be interpreted as specifiers and cause errors or alter the output.

## 17. Practical example: order report table

Example combining width, precision, grouping, and locale:

~~~java
import java.util.Locale;

public class OrderReport {

    public static void main(String[] args) {
        String[] products = {
            "Coffee",
            "Tea",
            "Notebook"
        };

        double[] prices = {
            2.5,
            1.75,
            12.0
        };

        System.out.printf(
            Locale.US,
            "%-12s | %10s%n",
            "Product",
            "Price"
        );

        for (int i = 0; i < products.length; i++) {
            System.out.printf(
                Locale.US,
                "%-12s | %,10.2f%n",
                products[i],
                prices[i]
            );
        }
    }
}
~~~

The main example shows:

- `%-12s` left-aligns the product name in a column with a minimum width of 12.
- `%,10.2f` uses locale-based grouping, width 10, and two decimal places.
- Locale is passed explicitly so output does not depend on machine configuration.
- `%n` creates a platform-appropriate newline.

Format strings should be placed near the call site or declared as constants with clear names. Avoid building a complex format string by concatenating many hard-to-verify fragments.

## 18. Common design mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Confusing width with precision | Wrong string truncation or column alignment | Width is a minimum; precision depends on conversion |
| Using `%d` for numeric strings | `IllegalFormatConversionException` | Parse data into a numeric type or use `%s` |
| Forgetting `%%` when printing percent | Format string error | Use `%%` |
| Using fixed newline in cross-platform output | Differs from platform newline conventions | Use `%n` for regular text |
| Not specifying locale for machine output | Results differ across environments | Choose an explicit locale or a dedicated serializer |
| Using `%h` as a unique ID | Hash collisions | Use a business ID or UUID |
| Formatting sensitive objects with `%s` | Leakage via `toString()` | Only format fields permitted for display |
| Sharing a `Formatter` across multiple threads | Interleaved output or unsafe shared state | Use separate instances or synchronize |
| Using a user-controlled format string | Unexpected specifiers or runtime errors | Keep the format string fixed, pass input as an argument |
| Using `%f` instead of currency rules | Incorrect business rounding/representation | Choose `BigDecimal` and explicit rounding rules |

## 19. Self-check exercises

### Exercise 1 — Specifier structure

In `%2$-10.3s`, what is the meaning of each component?

**Answer:** `2$` selects the second argument; `-` left-aligns; `10` is the minimum width; `.3` limits to at most three characters for conversion `s`.

### Exercise 2 — Width and precision

How does `%8.2f` differ from `%8s`?

**Answer:** `%8.2f` reserves a minimum width of 8 and displays two digits after the decimal point; `%8s` reserves a minimum width of 8 for a string, and without precision it does not limit the number of characters.

### Exercise 3 — Argument indexing

What result does `String.format("%2$d - %1$s", "An", 95)` produce?

**Answer:** `95 - An`. Argument indices start at 1.

### Exercise 4 — Printing percent sign

Which specifier prints the `%` character without consuming an argument?

**Answer:** `%%`.

### Exercise 5 — Newline

When generating a cross-platform text report, which specifier should be used for newlines?

**Answer:** `%n`. If a protocol requires specific newline bytes, produce the exact newline according to the protocol specification.

### Exercise 6 — Boolean conversion

What boolean result does `String.format("%b", "false")` produce?

**Answer:** `true`, because the argument is a non-null object that is not a `Boolean`. `%b` does not parse the string `"false"` into a boolean.

### Exercise 7 — Locale

Why should an explicit locale be passed when formatting numbers for exchange files?

**Answer:** The default locale can change the decimal separator and grouping separator. Exchange files need a fixed convention, or should use a serializer following the protocol format.

### Exercise 8 — Type error

What happens when passing a string to `%d`?

**Answer:** `IllegalFormatConversionException` because the argument type is incompatible with the integer conversion.

## 20. Takeaways for applying in modern Java

**A conversion specifier has the form `%[argument_index$][flags][width][.precision]conversion`.** Argument index selects arguments starting from 1; flags control alignment and signs; width is the minimum width; precision is interpreted per conversion. `%s`, `%b`, `%h`, `%c`, `%d`, `%o`, `%x`, `%f`, `%e`, `%g`, `%a`, the `%t` group, `%%`, and `%n` serve different display types.

Use `printf` to write directly, `String.format` to create strings, and `Formatter` when you need to write to a destination or direct a locale. Specify an explicit locale for output that needs to be stable; keep format strings fixed and pass untrusted data via arguments. Check argument types, precision, and flags to avoid `IllegalFormatException`.

Formatter is a presentation tool. For date/time in new applications, prefer `java.time` and `DateTimeFormatter`; for machine data, use a protocol-specific serializer; for logs, only log permitted and safe fields. This usage keeps Formatter syntax useful in modern Java without turning display strings into business data formats.