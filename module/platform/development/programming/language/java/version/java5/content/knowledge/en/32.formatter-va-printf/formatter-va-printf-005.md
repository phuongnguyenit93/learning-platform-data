# Numeric and String Format Flags

Java provides unified formatting syntax through `Formatter`, `String.format()`, and the `printf()` methods of `PrintStream`/`PrintWriter`. These APIs date back to Java 5 and remain useful for producing messages, reports, text-based logs, metrics, and user-facing display strings.

A format specifier describes how to convert an argument into text: which conversion to use, whether to show a sign, left or right alignment, minimum width, and how many digits or characters to display. Understanding flags, width, precision, and locale correctly helps prevent data type errors, misaligned columns, and numeric results differing across environments.

## 1. Commonly used formatting APIs

| API | Result | When to use |
| --- | --- | --- |
| `String.format(format, args)` | Creates and returns a `String` | Need a formatted string to store or pass along |
| `String.format(locale, format, args)` | Creates a string with specified locale | Need stable formatting or user language formatting |
| `System.out.printf(format, args)` | Writes formatted string to standard output | Quickly printing information in the console |
| `PrintWriter.printf(format, args)` | Writes formatted string to writer | Writing reports or text output |
| `Formatter` | Formats multiple times into an `Appendable` | Building output across multiple parts or reusing a formatter |

Example:

```java
String name = "worker-7";
int completed = 18;

String message = String.format(
        "Worker %s completed %d tasks",
        name, completed);

System.out.printf("Result: %s%n", message);
```

`String.format()` returns a string; `printf()` writes directly to the output destination. Both use the same format specifier language, so you can learn one syntax and apply it in many places.

## 2. Structure of a format specifier

A format specifier has the general form:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Component | Meaning | Example |
| --- | --- | --- |
| `%` | Starts a format specifier | `%d` |
| `argument_index$` | Selects argument by position, starting from 1 | `%2$s` |
| `flags` | Controls sign, alignment, padding, grouping... | `%-`, `%+`, `%,` |
| `width` | Minimum width of the result | `%10s` |
| `.precision` | Precision or number of characters/digits kept depending on conversion | `%.2f`, `%.8s` |
| `conversion` | Type of conversion from argument to text | `s`, `d`, `f`, `tY` |

Not every component is mandatory. For example, `%d` has only a conversion; `%-12s` has a left-align flag, width 12, and string conversion; `%1$08.2f` selects the first argument, zero-pads, uses width 8, precision 2, and floating-point conversion.

## 3. Conversions for strings and general values

Common general conversions:

| Conversion | Meaning | Behavior |
| --- | --- | --- |
| `%s` | String | Uses string representation of argument; `null` becomes `"null"` |
| `%b` | Boolean | `null` becomes `"false"`; Boolean uses its value; other non-null objects become `"true"` |
| `%h` | Hash code in hexadecimal | Uses object's hash code; `null` becomes `"null"` |
| `%c` | Character | Accepts Character or integer value representing valid character/code point |

Example:

```java
String user = "Lan";
Object absent = null;
Object marker = new Object();

String result = String.format(
        "user=%s, absent=%b, marker=%b, hash=%h",
        user, absent, marker, user);
// user=Lan, absent=false, marker=true, hash=<hex hash>
```

`%b` is not a string-to-boolean parser. A string `"false"` is still a non-null object, so it is formatted as `"true"`. If you need to express boolean state, pass a `boolean` or `Boolean` value.

### 3.1. String precision

With `%s`, precision is the maximum number of characters included in the result:

```java
String.format("|%12s|", "Java");   // |        Java|
String.format("|%-12s|", "Java");  // |Java        |
String.format("|%.3s|", "Java");   // |Jav|
String.format("|%8.3s|", "Java");  // |     Jav|
```

Width is a minimum width so it can create spaces to align columns. Precision of `%s` limits the displayed string length. If the string is longer than width, the result is not truncated simply because width is small.

### 3.2. Character conversion

`%c` can accept `char`/`Character`; integer types such as `int` can also represent valid Unicode code points. Invalid values or incompatible types will cause formatting errors:

```java
String.format("Letter: %c", 'A');
String.format("Code point: %c", 0x1F600);
```

The result of a code point outside the BMP may consist of a UTF-16 code unit pair when represented in a `String`.

## 4. Conversions for integers

Common integer conversions:

| Conversion | Base | Example with 31 |
| --- | --- | --- |
| `%d` | Decimal | `31` |
| `%o` | Octal | `37` |
| `%x` | Lowercase hexadecimal | `1f` |
| `%X` | Uppercase hexadecimal | `1F` |

Example:

```java
int statusCode = 404;
int mask = 31;

System.out.printf(
        "status=%d, mask(oct)=%o, mask(hex)=%#x%n",
        statusCode, mask, mask);
```

For integers, `%d` is typically used for reports and counts; `%x` is useful when displaying bit masks, color codes, or technical values; `%o` is less common but still meaningful when working with octal-represented data.

`%d`, `%o`, and `%x` accept supported integer types such as `Byte`, `Short`, `Integer`, `Long`, and `BigInteger`. Passing `Double` to `%d` is incompatible; Formatter does not automatically round or arbitrarily cast types.

## 5. Conversions for floating-point numbers

| Conversion | Display format | Example |
| --- | --- | --- |
| `%f` | Decimal format with fractional part | `12.50` |
| `%e` / `%E` | Scientific notation | `1.250000e+01` |
| `%g` / `%G` | General format, choosing decimal or scientific | `12.5` |
| `%a` / `%A` | Hexadecimal floating-point format | `0x1.9p3` |

Example:

```java
double ratio = 0.875;
double distance = 12345.6789;

System.out.printf("ratio=%.1f%n", ratio);
System.out.printf("scientific=%.3e%n", distance);
System.out.printf("general=%.4g%n", distance);
System.out.printf("hex-float=%a%n", ratio);
```

With `%f` and `%e`, precision usually indicates the number of digits after the decimal point. With `%g`, precision is the number of significant digits. If precision is omitted, floating-point conversions use Formatter's default precision; therefore, specify precision explicitly when output needs to be stable.

`%e`, `%f`, and `%g` support floating-point types such as `Float`, `Double`, and `BigDecimal`. `%a` is for `Float` and `Double`. Do not use floating-point conversions for an unparsed numeric string.

## 6. Numeric and string format flags

Flags sit between the argument index and width. Flags have different effects depending on the conversion; not every flag is valid with every type.

| Flag | Meaning | Example |
| --- | --- | --- |
| `-` | Left-align within given width | `%-10s` |
| `+` | Always show sign for signed numbers, including positive ones | `%+d` |
| space | Add a space before positive numbers | `% d` |
| `0` | Zero-pad on the left side of the number | `%08d` |
| `,` | Add locale-specific thousands grouping separator | `%,d` |
| `(` | Enclose negative numbers in parentheses | `%(d` |
| `#` | Use alternate form if conversion supports it | `%#x`, `%#.2f` |
| `<` | Reuse argument of previous specifier | `%s / %<s` |

### 6.1. Left and right alignment

By default, values are usually right-aligned within width:

```java
System.out.printf("|%10s|%n", "Java");
System.out.printf("|%-10s|%n", "Java");
```

Imagine the output:

```text
|      Java|
|Java      |
```

The `-` flag requires a width. Using `%-s` is an invalid format because there is no width to left-align within.

### 6.2. Positive and negative signs

```java
System.out.printf("%+d%n", 25);  // +25
System.out.printf("% d%n", 25);  //  25
System.out.printf("%+d%n", -25); // -25
System.out.printf("%(d%n", -25); // (25)
```

`+` requires showing the sign for positive numbers too; the space flag only adds a space before positive numbers. `(` represents negative numbers using parentheses instead of a minus sign. Flags may be mutually incompatible; for example, `+` and space are two alternative sign options.

### 6.3. Zero padding

```java
System.out.printf("%08d%n", 42);     // 00000042
System.out.printf("%+08d%n", 42);    // +0000042
System.out.printf("%08.2f%n", 12.3); // 00012.30
```

Zero padding fills missing positions to reach width. For signed numbers, the sign is placed before the zeros. Do not use `0` with `-`; these two flags express conflicting alignment/padding modes.

### 6.4. Grouping separator

The `,` flag uses locale-specific grouping separators:

```java
System.out.printf(Locale.US, "%,d%n", 123456789);
System.out.printf(Locale.US, "%,.2f%n", 1234567.89);
```

With `Locale.US`, the result is typically:

```text
123,456,789
1,234,567.89
```

Other locales may use different grouping and decimal separators. Do not assume the comma is always the thousands separator.

### 6.5. Alternate form

The `#` flag requests an alternate representation when supported by the conversion:

```java
System.out.printf("%#x%n", 255);   // 0xff
System.out.printf("%#o%n", 8);     // 010
System.out.printf("%#.0f%n", 12.0); // 12.
```

Alternate form does not apply to every conversion. Use it when base prefixes or decimal points are meaningful to the reader.

## 7. Width and precision: two distinct concepts

Width is the minimum number of characters in the result; precision depends on the conversion:

- With `%s`, precision is the maximum number of characters.
- With `%f` and `%e`, precision is the number of digits after the decimal point.
- With `%g`, precision is the number of significant digits.
- With integer conversions such as `%d`, precision is not supported.

Example:

```java
double price = 123.4567;
String label = "subscription";

System.out.printf("|%10.2f|%n", price);
System.out.printf("|%-12.5s|%n", label);
```

Width does not automatically truncate numbers or strings. If a value is longer than width, Formatter still outputs it in full. To limit strings, use precision; to limit digits, choose precision appropriate for the conversion.

## 8. Selecting arguments by position and reusing arguments

Normally arguments are taken in order of appearance:

```java
String.format("%s has %d items", "cache", 12);
```

Arguments can be selected explicitly using a 1-based index:

```java
String.format("%2$s has %1$d items", 12, "cache");
```

The `<` flag reuses the argument of the immediately preceding format specifier:

```java
String.format("%1$s -> %<s", "READY");
// READY -> READY
```

Argument indices are useful when a value appears multiple times or when formatting needs to support translation, where sentence word order can change. The `<` flag is concise for immediately repeating the previous argument; do not use it if the preceding specifier did not select a valid argument.

## 9. Locale and localized formatting

Locale affects how numbers and dates/times are formatted. Use overloads accepting `Locale` when output needs to be stable across developer machines, servers, and user machines:

```java
double amount = 12345.67;

String machineStyle = String.format(
        Locale.US, "%,.2f", amount);

String userStyle = String.format(
        Locale.getDefault(), "%,.2f", amount);
```

`Locale.US` is suitable for example output having decimal dots and comma grouping as an agreed technical format. `Locale.getDefault()` is suitable when output targets the runtime environment's default locale; if the application has per-user locales, pass the user's locale instead of relying on server configuration.

Do not use user-locale-formatted numeric strings as a storage or machine-to-machine communication format. For exchange data, choose a well-defined, locale-independent standard format.

## 10. Formatting dates and times

Formatter supports a conversion group starting with `%t` or `%T`. After `t` is a suffix indicating the date/time component:

| Suffix | Meaning |
| --- | --- |
| `Y` | Four-digit year |
| `y` | Two-digit year |
| `m` | Month |
| `d` | Day of month |
| `H` | Hour in 24-hour system |
| `I` | Hour in 12-hour system |
| `M` | Minute |
| `S` | Second |
| `F` | Date in `yyyy-MM-dd` format |
| `T` | Time in `HH:mm:ss` format |

Example with `Date`:

```java
Date now = new Date();
String timestamp = String.format(
        Locale.US, "%1$tF %1$tT", now);
System.out.println(timestamp);
```

Since Java 8, Formatter also supports `java.time` types implementing `TemporalAccessor`, such as `LocalDate`, `LocalTime`, and `LocalDateTime`:

```java
LocalDateTime createdAt = LocalDateTime.of(2026, 12, 5, 9, 30);
String timestamp = String.format(
        Locale.US, "%1$tF %1$tT", createdAt);
```

The date/time group requires an argument of a supported type. Passing an arbitrary string to `%tF` will not make Formatter automatically parse the string into a date.

## 11. Percent sign and line separator

Two special conversions take no arguments:

- `%%` outputs the `%` character.
- `%n` outputs the line separator appropriate for the current platform.

Example:

```java
System.out.printf("Progress: %d%%%n", 75);
```

The output displays `Progress: 75%` followed by a newline. Use `%n` when producing cross-platform text output; `\n` is a fixed line feed character and is not always the operating system's line separator.

## 12. Reusing Formatter multiple times

`Formatter` can write into an `Appendable`, such as `StringBuilder`, across multiple `format()` calls:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

formatter.format("%-12s %8s%n", "Metric", "Value");
formatter.format("%-12s %8d%n", "requests", 1250);
formatter.format("%-12s %8.2f%n", "latency-ms", 18.75);

String report = output.toString();
formatter.close();
```

If you only need a single string, `String.format()` is simpler. If building a report across multiple lines or parts, a Formatter over a `StringBuilder` helps gather output. `Formatter` is not designed for concurrent calls by multiple threads; create a separate formatter per thread or guard usage with synchronization.

When Formatter wraps a closeable output destination, manage the lifecycle of Formatter and that destination explicitly. Closing Formatter may close the underlying destination if it supports `Closeable`.

## 13. Common formatting errors

Formatter checks format strings and argument types at runtime. Some commonly seen errors:

| Exception | Common cause | Example |
| --- | --- | --- |
| `MissingFormatArgumentException` | Missing argument for specifier | `String.format("%s %d", "x")` |
| `IllegalFormatConversionException` | Conversion incompatible with type | `String.format("%d", 2.5)` |
| `UnknownFormatConversionException` | Unsupported conversion or mistyped format | `%q` |
| `MissingFormatWidthException` | Flag requires width but no width provided | `%-s` |
| `DuplicateFormatFlagsException` | Disallowed repetition of a flag | `String.format("%--10s", "x")` |
| `IllegalFormatPrecisionException` | Precision not supported by conversion | `String.format("%.2d", 7)` |

Validate format strings in code and add tests for important format templates. For dynamically constructed formats, control conversions and argument counts before calling Formatter.

### 13.1. Some logic errors even though formatting still runs

- Using `%b` to parse `"true"`/`"false"` strings; `%b` only checks boolean values or null.
- Using `%d` for `double`; need to choose `%f`, `%e`, or `%g` and decide precision.
- Thinking width truncates strings; width is only a minimum width.
- Forgetting `%%` when wanting to print a percent sign.
- Using default locale for data files needing a stable format.
- Reusing a `Formatter` from multiple threads without synchronization.

## 14. Safety and performance

A format string is data controlling how arguments are inserted into output. Do not accept arbitrary format strings from users and pass them together with sensitive arguments into `String.format()`; the format could re-select arguments by index or print content the application did not intend to display.

Do not put passwords, tokens, secrets, or personal data into formats just because the output is an internal log. Use a structured logger and sensitive-data masking policy if the system needs to log.

`String.format()` allocates a new formatter and result string. For infrequent formatting tasks, readability usually matters more than micro-optimization. In very hot loops, measure before replacing with string concatenation or a reusable formatter; do not share a mutable Formatter across threads.

## 15. Comprehensive example: request report

Example combining argument indices, flags, width, precision, grouping, and locale:

```java
import java.util.Locale;

public class RequestReport {
    public static void main(String[] args) {
        String service = "payment";
        int requests = 1234567;
        int failures = 42;
        double averageLatency = 18.756;
        double successRate = 99.9966;

        String report = String.format(
                Locale.US,
                "Service: %1$-12s%n"
              + "Requests: %2$,12d%n"
              + "Failures: %3$+08d%n"
              + "Avg latency: %4$8.2f ms%n"
              + "Success: %5$7.3f%%%n",
                service,
                requests,
                failures,
                averageLatency,
                successRate);

        System.out.print(report);
    }
}
```

In the format:

- `%1$-12s` left-aligns the service name within 12 characters.
- `%2$,12d` right-aligns the counter and adds locale-based grouping separators.
- `%3$+08d` displays the sign and zero-pads within width 8.
- `%4$8.2f` displays latency with two decimal places.
- `%5$7.3f%%` displays the rate with three decimal places and then prints the `%` character.

## 16. Practice exercises

### Exercise 1 — Aligning a string column

Write a format to display a string in width 10, left-aligned.

**Answer:** `%-10s`.

### Exercise 2 — Two decimal places

A `double` value is `12.345`. To display two digits after the decimal point, which conversion should be used?

**Answer:** `%.2f`; the result is rounded according to formatting rules to `12.35`.

### Exercise 3 — Signed integer with zero padding

To display the positive number 42 with a `+` sign, total width 8, and zero padding, which format should be used?

**Answer:** `%+08d`, producing `+0000042`.

### Exercise 4 — Reusing an argument

To print the same string twice without passing the argument twice, which flag should be used?

**Answer:** the `<` flag, for example `%1$s / %<s`.

### Exercise 5 — Locale

A report needs to always use a dot for decimals and commas for grouping, independent of the running machine. What needs to be done?

**Answer:** pass an explicit locale, for example `String.format(Locale.US, "%,.2f", value)`.

### Exercise 6 — Percent and newline

To print `75%` followed by a newline on all platforms, which format is suitable?

**Answer:** `%d%%%n` with argument `75`; `%%` prints the percent sign and `%n` prints the platform's line separator.

## Takeaways

- Format specifiers have the form `%[argument_index$][flags][width][.precision]conversion`.
- `%s`, `%b`, `%h`, `%c` are for strings/general values; `%d`, `%o`, `%x` for integers; `%f`, `%e`, `%g`, `%a` for floating-point numbers.
- `-`, `+`, space, `0`, `,`, `(`, `#`, and `<` control alignment, signs, padding, grouping, alternate form, and argument reuse.
- Width is a minimum width; precision has different meanings per conversion and can limit strings or digit counts.
- Use 1-based argument indices when explicit positioning is needed; use `<` to reuse the immediately preceding argument.
- Pass an explicit `Locale` when output must be stable or match a user's locale.
- `%t`/`%T` formats date/time; Java 8+ supports `java.time` types implementing `TemporalAccessor`.
- `%%` prints a percent sign and `%n` prints the platform's line separator.
- Formatter is not thread-safe; do not share a mutable instance across multiple threads without synchronization.
- Check argument types, format strings, and sensitive data; formatting errors usually surface at runtime.