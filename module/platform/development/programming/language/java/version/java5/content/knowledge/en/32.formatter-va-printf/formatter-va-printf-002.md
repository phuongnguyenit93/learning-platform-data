# String.format, PrintStream.printf, and Formatter

Java provides three ways to format text that share the same format specifier syntax: `String.format` creates a new string, `PrintStream.printf` writes directly to a stream, and `Formatter` allows formatting into an `Appendable` destination chosen by the application. All three are useful in modern Java when you need to build messages, reports, console output, or readable structured strings.

The key when using this API is understanding `%` syntax, argument ordering, width/precision, locale, and the data types each conversion accepts. A format string that does not match its arguments causes a runtime error; the default locale can cause decimal separators and digit grouping to vary by environment. For machine-readable output, choose a stable locale and format data according to a clear contract.

This lesson belongs to the **Formatter and printf** chapter of the `JAVA_VERSION_JAVA5` module. The `String.format`, `PrintStream.printf`, and `java.util.Formatter` APIs were introduced in Java 5 and still apply. The date/time section also distinguishes `%t`-style formatters from `DateTimeFormatter` in the modern `java.time` API.

## 1. Three APIs, same syntax, different output destinations

| API | Output destination | Return value | Common use cases |
| --- | --- | --- | --- |
| `String.format(...)` | Creates string in memory | `String` | Messages, filenames, content to pass along |
| `PrintStream.printf(...)` | Writes to a stream such as `System.out` | The `PrintStream` itself | Console, output streams |
| `Formatter.format(...)` | Writes to the provided `Appendable` | The `Formatter` itself | StringBuilder, writer, or custom formatting destination |

Example:

```java
String message = String.format("Order %d: %s", 42, "accepted");

System.out.printf("Order %d: %s%n", 42, "accepted");

StringBuilder buffer = new StringBuilder();
Formatter formatter = new Formatter(buffer, Locale.ROOT);
formatter.format("Order %d: %s", 42, "accepted");
String formatted = buffer.toString();
formatter.close();
```

These three approaches share the same conversion rules. Choose the API based on where the result needs to go, instead of formatting into an intermediate string when you can write straight to the destination.

## 2. Format specifier structure

A general format specifier has the form:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Component | Meaning |
| --- | --- |
| `%` | Starts a format specifier |
| `argument_index$` | Specifies the argument by position, starting from 1 |
| `flags` | Controls alignment, sign, padding, grouping, or representation |
| `width` | Minimum width of the result field |
| `.precision` | Precision or maximum number of characters depending on conversion |
| `conversion` | Data type to format |

Example:

```java
String result = String.format(
    "name=%1$-12s score=%2$08d ratio=%3$.2f",
    "Linh",
    73,
    0.875
);
System.out.println(result);
```

Explanation:

- `%1$-12s`: uses the first argument, formats as string, left-aligned in a field at least 12 characters wide.
- `%2$08d`: uses the second argument, formats as decimal integer, minimum width 8, zero-padded on the left.
- `%3$.2f`: uses the third argument, formats as floating-point number with two digits after the decimal point.

Argument indices allow reusing the same value multiple times without passing duplicate arguments.

## 3. Argument index and how to reuse arguments

By default, conversions consume arguments in order of appearance. Positions can be specified explicitly:

```java
String text = String.format(
    "%2$s đã nhận %1$d điểm; tên người nhận: %2$s",
    95,
    "An"
);
```

The result has the same second argument appearing twice. This is useful when a sentence changes word order across languages or when a value must be presented in multiple places.

The relative indexing flag `<` can be used to reuse the most recently referenced argument:

```java
String text = String.format("%s (%<s)", "active");
```

In complex business code, explicit indices are usually easier to read and less error-prone than relative indexing. Avoid mixing multiple referencing styles if the format string becomes hard to follow.

## 4. Commonly used conversions

| Conversion | Representation | Example |
| --- | --- | --- |
| `%s` | String or string form of object | `String.format("%s", "Java")` |
| `%b` | Boolean | `String.format("%b", true)` |
| `%h` | Hash code in hexadecimal | `String.format("%h", "Java")` |
| `%c` | Character | `String.format("%c", 'J')` |
| `%d` | Decimal integer | `String.format("%d", 125)` |
| `%o` | Octal integer | `String.format("%o", 8)` |
| `%x` | Hexadecimal integer | `String.format("%x", 255)` |
| `%e` | Floating-point number in scientific notation | `String.format("%e", 12.5)` |
| `%f` | Floating-point number in decimal form | `String.format("%.2f", 12.5)` |
| `%g` | More compact decimal or scientific form | `String.format("%g", 12.5)` |
| `%a` | Hexadecimal floating-point number | `String.format("%a", 12.5)` |
| `%t` | Date/time with conversion suffix | `String.format("%tF", date)` |
| `%%` | Literal percent character | `String.format("80%%")` |
| `%n` | Platform-specific line separator | `String.format("line 1%nline 2")` |

Some notes:

- `%s` converts an object to string form; for ordinary objects, the result is based on `toString()`. A `null` value is represented as `"null"`.
- `%b` produces `false` when the argument is `null` or `Boolean.FALSE`; other values are represented as `true`.
- `%h` uses the hash code, not a unique identifier. Two different objects may have the same hash code.
- `%d`, `%o`, `%x` are used for compatible integer types such as integral wrappers and `BigInteger`.
- `%f`, `%e`, `%g` support compatible floating-point types and `BigDecimal`; `%a` is for `float`/`double`.
- `%%` and `%n` do not consume arguments.

Uppercase conversions such as `%S`, `%B`, `%H`, `%C`, `%X` produce uppercase forms according to the corresponding locale rules.

## 5. Flags: alignment, sign, padding, and grouping

Common flags:

| Flag | Effect | Example |
| --- | --- | --- |
| `-` | Left-align within specified width | `%-10s` |
| `+` | Always show sign for signed numbers | `%+d` |
| space | Add a space before positive numbers | `% d` |
| `0` | Pad with leading zeros on the left | `%08d` |
| `,` | Use locale-specific grouping separator | `%,d` |
| `(` | Enclose negative numbers in parentheses | `%(d` |
| `#` | Alternate form with supported conversions | `%#x` |
| `<` | Reuse the previous argument | `%s %<s` |

Example:

```java
System.out.printf("|%-12s|%+08d|%,d|%n", "worker", 42, 1234567);
System.out.printf("%(d%n", -250);
System.out.printf("%#x%n", 48879);
```

Some flag combinations are invalid with specific conversions. For example, `-` requires width; `+` only makes sense with appropriate numeric conversions. If flags are combined incorrectly, the formatter throws an exception rather than guessing intent.

## 6. Width and precision

**Width** is the minimum width. If the content is longer than the width, the formatter does not truncate the content just to fit the field.

**Precision** has a meaning depending on the conversion:

- With `%f` and `%e`, precision determines the number of digits after the decimal point.
- With `%g`, precision determines the number of significant digits.
- With `%s`, precision limits the maximum number of characters output.

Example:

```java
System.out.printf("|%8s|%n", "Java");
System.out.printf("|%-8s|%n", "Java");
System.out.printf("|%.3s|%n", "Formatter");
System.out.printf("|%8.2f|%n", 3.14159);
```

Width is not a data length limit. If you need to limit input or truncate strings according to business rules, process the data separately before formatting.

## 7. Number formatting and rounding

Number formatting example:

```java
double ratio = 0.87549;
long population = 123456789L;

System.out.printf("ratio=%.2f%n", ratio);
System.out.printf("population=%,d%n", population);
System.out.printf("scientific=%.3e%n", ratio);
```

`Formatter` rounds numbers to fit precision. If rounding rules are part of financial business logic, perform calculations using `BigDecimal` with an explicitly specified scale and `RoundingMode`, then use a formatter to present the result. Do not rely on display formatting to replace monetary calculation rules.

Example with `BigDecimal`:

```java
BigDecimal amount = new BigDecimal("1234.567");
BigDecimal rounded = amount.setScale(2, RoundingMode.HALF_UP);
String display = String.format(Locale.ROOT, "%.2f", rounded);
```

Strings passed to `BigDecimal` should come from an exact decimal representation, such as string literals or decimal data, rather than creating from `double` if binary inaccuracy needs to be avoided.

## 8. Locale affects results

Locale can change the decimal separator, grouping separator, and display of month/day names. Example:

```java
double amount = 12345.67;

String us = String.format(Locale.US, "%,.2f", amount);
String germany = String.format(Locale.GERMANY, "%,.2f", amount);

System.out.println(us);      // 12,345.67
System.out.println(germany); // 12.345,67
```

If no locale is passed, formatting APIs usually use the JVM's default locale for formatting purposes. Results may differ across developer machines, servers, and containers.

Choose locale by goal:

| Goal | Choice |
| --- | --- |
| Text displayed to users | User's locale or application-selected locale |
| Tests needing stable results | Explicit locale such as `Locale.US` or `Locale.ROOT` |
| Technical strings, logs, or exchange formats | Stable locale, typically `Locale.ROOT`, and a clear schema |
| Content needing localization | Specific locale by language/region |

Do not use localized `printf` output as input for a fixed parser if the locale is not controlled.

## 9. Choosing an explicit locale for each API

`String.format` has an overload accepting `Locale`:

```java
String stable = String.format(Locale.ROOT, "value=%.2f", 12.5);
```

`PrintStream.printf` also has an overload accepting `Locale`:

```java
System.out.printf(Locale.ROOT, "value=%.2f%n", 12.5);
```

`Formatter` can accept a locale upon creation or have a locale passed to each format call:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ROOT);
formatter.format("value=%.2f", 12.5);
```

Setting an explicit locale makes results testable and independent of operating system configuration or process environment variables.

## 10. Formatting dates and times with `%t` conversion

Date/time conversions have prefix `t` or `T`, followed by a suffix specifying the component to display. With `Formatter`, common arguments for this conversion group are `long`/`Long` (milliseconds since Epoch), `Date`, or `Calendar`.

Example:

```java
Date now = new Date();
String timestamp = String.format(
    Locale.US,
    "%1$tF %1$tT %1$tZ",
    now
);
System.out.println(timestamp);
```

Some common suffixes:

| Suffix | Meaning |
| --- | --- |
| `tF` | ISO date format: year-month-day |
| `tD` | Date format month/day/year |
| `tT` | 24-hour time: hour:minute:second |
| `tR` | 24-hour time: hour:minute |
| `tH` | 24-hour hour, two digits |
| `tI` | 12-hour hour, two digits |
| `tM` | Minute |
| `tS` | Second |
| `tL` | Millisecond |
| `tp` | AM/PM indicator |
| `tz` | Time zone offset |
| `tZ` | Time zone name |

A date/time argument can be reused:

```java
Date now = new Date();
System.out.printf(
    Locale.US,
    "date=%1$tF time=%1$tT zone=%1$tZ%n",
    now
);
```

## 11. Using `DateTimeFormatter` for `java.time`

`Formatter` with `%t` conversion was designed for `Date`, `Calendar`, and epoch millisecond time values. Modern types such as `LocalDate`, `LocalDateTime`, `Instant`, and `ZonedDateTime` belong to the `java.time` API; use `DateTimeFormatter` to format them directly.

```java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalDateTime now = LocalDateTime.now();
DateTimeFormatter formatter = DateTimeFormatter.ofPattern(
    "uuuu-MM-dd HH:mm:ss",
    Locale.ROOT
);

String text = now.format(formatter);
```

`DateTimeFormatter` is immutable and thread-safe, so it can be reused as a shared formatter. For absolute instants needing a time zone, choose types like `ZonedDateTime` or `OffsetDateTime` and a pattern with an appropriate offset. `LocalDateTime` contains no time zone or offset; do not interpret it as an absolute instant without time-zone rules.

## 12. `Formatter` writing to `Appendable`

`Formatter` is suitable when you want to format multiple parts into the same destination. Constructors can accept an `Appendable` and a locale:

```java
StringBuilder output = new StringBuilder();

try (Formatter formatter = new Formatter(output, Locale.ROOT)) {
    formatter.format("id=%08d%n", 42);
    formatter.format("name=%s%n", "worker");
    formatter.format("ratio=%.2f%n", 0.875);
}

String report = output.toString();
```

`StringBuilder` is not a resource that needs closing; closing `Formatter` here only terminates the formatter. If the underlying `Appendable` also implements `Closeable`, `Formatter.close()` will close that destination. Therefore, do not wrap `System.out` in a `Formatter` and then close the formatter while the application still needs to continue writing to the console.

`Formatter.format(...)` returns the formatter itself, so calls can be chained:

```java
formatter.format("id=%d ", 42)
         .format("state=%s%n", "ready");
```

## 13. `flush()`, `close()`, and I/O errors

Lifecycle methods:

- `flush()` requests a destination supporting flush to push buffered data out.
- `close()` terminates the formatter and closes the destination if the destination is `Closeable`.
- `ioException()` returns the most recent I/O error recorded by the formatter when writing to the destination.

`Formatter` stores `Appendable` I/O errors in `ioException()` instead of always throwing an I/O exception from each `format()` call. If the destination is a stream or writer and write success matters, check for errors:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ROOT);
formatter.format("result=%s", "ok");

IOException ioFailure = formatter.ioException();
formatter.close();
```

With an ordinary `StringBuilder`, there are no I/O errors to check. With `PrintStream.printf`, `PrintStream` does not throw `IOException` from write operations; you can call `checkError()` to check the error state of the stream.

Do not close `System.out` or `System.err` just to finish a formatting operation. These two streams belong to the process lifecycle. Use `printf` directly or a formatter with an in-memory destination if an intermediate string is needed.

## 14. Exceptions when formatting fails

Format specifiers are checked at runtime. Formatting errors are typically subclasses of `IllegalFormatException`:

| Exception | Common cause |
| --- | --- |
| `UnknownFormatConversionException` | Unsupported conversion |
| `MissingFormatArgumentException` | Format requests an argument that is missing |
| `IllegalFormatConversionException` | Argument type is incompatible with conversion |
| `MissingFormatWidthException` | Flag requires width but width is missing |
| `DuplicateFormatFlagsException` | Flag is illegally repeated |
| `FormatFlagsConversionMismatchException` | Flag is incompatible with conversion |
| `IllegalFormatPrecisionException` | Invalid precision |
| `IllegalFormatWidthException` | Invalid width |

Type error example:

```java
String value = String.format("%d", "forty-two");
```

`%d` requires an appropriate integer argument, but the example passes a `String`; the call throws `IllegalFormatConversionException`.

Do not catch `RuntimeException` broadly around all code just to hide format errors. Test format strings, check argument types, and handle `IllegalFormatException` at boundaries where format strings may change.

## 15. Format strings and untrusted data

A format string is a small formatting program: `%` symbols dictate how arguments are read. If external data may contain `%`, pass it as an argument to a fixed format string:

```java
String userInput = "100% ready";
System.out.printf("message=%s%n", userInput);
```

Do not use external data as the format string:

```java
System.out.printf(userInput); // Có thể ném lỗi vì % trong dữ liệu.
```

Putting input in the argument position causes it to be treated as data. However, `%s` on an object still calls `toString()`; do not directly format objects whose `toString()` exposes tokens, passwords, personal information, or sensitive content. Create controlled strings or mask data before writing.

Do not use `String.format` to assemble SQL statements. Use parameterized queries/prepared statements to separate commands from data. String formatting is not an escaping mechanism for SQL, HTML, or shell.

## 16. When to choose each API?

| Need | Choice |
| --- | --- |
| Need a string to return, store, or pass along | `String.format` |
| Need to print immediately to console or `PrintStream` | `printf` |
| Need to write multiple parts to a custom `Appendable` | `Formatter` |
| Need to format date/time from `java.time` | `DateTimeFormatter` |
| Need to format numbers by dedicated pattern, with locale-aware parsing/formatting | `NumberFormat` or `DecimalFormat` |
| Need logging with levels, context, and deferred placeholders | The application's Logging API |

`String.format` creates a new string, so it should not be used repeatedly in high-performance loops when writing directly to a buffer or using an appropriate API is possible. However, prioritize clarity first; only optimize after profiling shows string formatting is a hotspot.

## 17. Common mistakes and how to avoid them

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `%d` for numeric strings | Throws `IllegalFormatConversionException` | Convert data to a validated numeric type or use `%s` |
| Missing argument | Throws `MissingFormatArgumentException` | Test format strings with real argument sets |
| Not specifying locale | Results may differ across environments | Pass an explicit locale |
| Using formatted output as machine-readable data | Decimal/grouping separators may change | Choose a stable locale and serialization schema |
| Thinking width is a length limit | Long content still overflows width | Validate/truncate data separately as required |
| Using `%t` for `LocalDateTime` | Argument type incompatibility | Use `DateTimeFormatter` |
| Using `%n` for fixed protocol format | Line separator changes by platform | Use the newline characters specified by the protocol |
| Closing a formatter wrapping `System.out` | May close the console stream as well | Do not close shared streams |
| Ignoring write errors | Output may not be completely written | Check `ioException()` or `PrintStream.checkError()` |
| Passing user input as format string | `%` in input may cause errors or unintended interpretation | Use a fixed format string and pass input as an argument |
| Using `%s` on sensitive objects | `toString()` may leak data | Create a safe representation before formatting |
| Using format to build SQL | Prone to quoting bugs and injection | Use prepared statements |

## 18. Practice exercises

### Exercise 1: Reading format specifiers

```java
String result = String.format(
    Locale.ROOT,
    "%1$-10s | %2$06d | %3$.2f",
    "API",
    27,
    3.14159
);
```

**Question:** How are the three arguments formatted?

**Answer:** The first argument is a left-aligned string with a minimum width of 10; the second argument is an integer with width 6 and zero padding; the third argument is a floating-point number with two decimal places.

### Exercise 2: Different locales

**Question:** Why can the same `String.format("%,.2f", 12345.67)` produce different results on two machines?

**Answer:** If no locale is passed, the formatter uses the default locale. Grouping and decimal separators may differ. Use an explicit locale when stable results are needed.

### Exercise 3: Modern date/time

**Question:** Should `%tF` conversion or `DateTimeFormatter` be used for `LocalDate`?

**Answer:** Use `DateTimeFormatter` for `LocalDate`. `Formatter`'s `%t` conversion uses supported date/time types like `Date`, `Calendar`, and epoch milliseconds.

### Exercise 4: Choosing how to write

A method needs to return a multi-line report so the caller can save it to a database.

**Hint:** Use `String.format` for a simple format or `Formatter` writing to a `StringBuilder` when the report consists of multiple parts. Choose a clear locale if the string must have stable results.

### Exercise 5: User input with percent signs

The input is `"100% ready"`. Why is `printf(input)` more dangerous than `printf("%s", input)`?

**Answer:** In the first way, the `%` symbol is interpreted as a format specifier and may cause errors or consume unintended arguments. In the latter way, the input is data for `%s`.

## 19. Rules for applying in modern Java

1. Use `String.format` when you need a string, `PrintStream.printf` when you need to write to a stream, and `Formatter` when you need a custom `Appendable` destination.
2. Understand the structure `%[argument_index$][flags][width][.precision]conversion` and check that the conversion is compatible with the argument type.
3. Use argument indices when you need to reuse values or change display order.
4. Choose width, precision, and flags according to presentation goals; width is a minimum, not an input limit.
5. Pass an explicit locale for output needing stability or intentional localization.
6. Use `DateTimeFormatter` for `java.time` types; use `%t` for date/time types supported by `Formatter`.
7. Manage `Formatter.close()` carefully because the formatter may close the underlying `Closeable` destination.
8. Check `Formatter.ioException()` or `PrintStream.checkError()` when write success is critical.
9. Keep format strings fixed; pass external input as arguments and do not use formatter to build SQL/HTML/shell.
10. Do not let `toString()` leak sensitive data when formatting objects.
11. Use specialized APIs such as `NumberFormat`, `DecimalFormat`, `DateTimeFormatter`, or logging APIs when their contracts are more suitable.

`String.format`, `printf`, and `Formatter` help produce readable output with uniform syntax. The quality of the result depends on choosing the right conversion, managing locale, controlling format strings, and understanding the destination's lifecycle. When formatting becomes part of a data protocol, use schemas and specialized serialization APIs instead of treating presentation strings as a stable exchange format.