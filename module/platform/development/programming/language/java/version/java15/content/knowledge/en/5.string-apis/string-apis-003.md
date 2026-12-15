# Width, Precision, and the Percent Sign in Java String Formatting

## 1. What Problem Does This Lesson Solve?

In Java, many strings can be built from a **format string** with data substitution slots: names, integers, decimals, percentages, etc. Three components that are very frequently confused are:

- **Width**: the **minimum** number of characters allocated for a formatted value, helping align columns or add padding.
- **Precision**: its meaning depends on the data type; with `%s` it typically limits the number of characters, while with `%f` it specifies digits after the decimal point.
- **Percent sign**: `%%` in a format string displays a literal `%` sign without consuming an additional argument.

This topic belongs to string-handling APIs that remain fully supported in Java. Java 15 added the instance method `String.formatted(Object... args)`; `String.format(...)`, `System.out.printf(...)`, and `java.util.Formatter` are also current APIs, continuing to be used on Java 17+ and newer Java releases.

## 2. Choosing a String Formatting API

Three common ways to use them:

```java
String a = "Hello, %s!".formatted("Java");
String b = String.format("Hello, %s!", "Java");
System.out.printf("Hello, %s!%n", "Java");
```

- Both `a` and `b` are `"Hello, Java!"`. `String.formatted(...)` is semantically equivalent to `String.format(this, args)` and has existed since **Java 15**.
- `System.out.printf(...)` formats and writes to the output stream, whereas the first two return a `String`. `%n` here produces the platform-specific line separator.
- `String.format(Locale.US, format, args...)` lets you choose an explicit `Locale`, very useful when numeric output needs a fixed decimal point. `String.formatted(...)` uses the application's default format locale.

Example with a multi-line text template:

```java
String template = """
        Name: %-10s
        Score: %6.2f%%
        """;

String report = String.format(java.util.Locale.US, template, "Mai", 87.5);
```

The text block makes the multi-line template readable; the **format specifiers** themselves determine alignment, decimal digits, and the percent sign in the resulting string. The `formatted` method also applies directly to a text block when no explicit `Locale` needs to be passed.

## 3. Syntax of a Format Specifier

General form for common conversions:

```text
%[argument_index$][flags][width][.precision]conversion
```

Square brackets in the line above **only denote optional components**, not characters to type. The components:

| Component | Meaning | Example |
| --- | --- | --- |
| `%` | Starts formatting | `%s` |
| `argument_index$` | Selects argument by position, starting at 1 | `%2$s` |
| `flags` | Left-align, zero-pad, show plus sign, etc., per conversion | `%-8s`, `%08.2f` |
| `width` | Minimum output width | `%8s`, `%6d` |
| `.precision` | Precision, depends on conversion | `%.3s`, `%.2f` |
| `conversion` | Conversion type | `s`, `d`, `f`, `g`, `%` |

Some conversions to know for this lesson:

- `%s`: string/object representation; supports width and precision.
- `%d`: decimal integer; supports width, **does not support precision**.
- `%f`: decimal floating-point number; both width and precision are supported.
- `%e`: scientific notation; precision is the number of digits after the decimal point.
- `%g`: general floating-point representation; precision counts significant digits.
- `%%`: inserts a literal `%` symbol, consumes no argument.
- `%n`: inserts the platform's line separator, consumes no argument.

For example, `%8.2f` means: start a specifier, **at least 8 output characters**, keep **2 digits after the decimal point**, applied to a **floating-point number**.

## 4. Width: Minimum Width, Not Maximum Length

`width` specifies how many characters the output must have at a minimum. If the value is already longer than width, Java **does not truncate it**.

```java
String a = "|%8s|".formatted("Java");       // "|    Java|"
String b = "|%8s|".formatted("JavaLanguage"); // "|JavaLanguage|"
```

The value `Java` has 4 characters, so `%8s` adds 4 spaces **on the left**. `JavaLanguage` is longer than 8 so it is kept intact; columns may end up wider than expected.

### 4.1. Right Alignment and Left Alignment

```java
String right = "|%8s|".formatted("Java");  // "|    Java|"
String left  = "|%-8s|".formatted("Java"); // "|Java    |"
```

Without the `-` flag: padding is normally placed on the **left** (right-aligned). With the `-` flag: padding goes on the **right** (left-aligned). The `-` in `%-8s` is the **left-alignment flag**, not a negative width.

### 4.2. Zero-Padding Numeric Values

```java
String n = String.format(java.util.Locale.US, "|%08.2f|", 12.345);
// "|00012.35|"
```

The `0` flag applies to compatible numeric conversions, padding with leading zeros instead of spaces per numeric formatting rules. The width of 8 includes the integer part, the decimal point, and the 2 fractional digits. Distinguish `0` from `-`: do not arbitrarily combine incompatible flags.

### 4.3. What Are the Limits of Width?

- Width must be a positive integer if specified.
- Width is a **minimum**, not a guarantee that columns will stay equal if data is longer.
- Width is measured in Formatter output characters; it does not guarantee equal display cells across all terminals/fonts, especially with wide Unicode characters or combining marks.
- Width cannot be specified for `%n`.

## 5. Precision: Meaning Depends on the Conversion

### 5.1. With `%s`: Maximum Number of Characters

```java
String a = "%.3s".formatted("Java 15");  // "Jav"
String b = "%8.3s".formatted("Java 15"); // "     Jav"
```

`%.3s` takes at most 3 characters for the string representation. `%8.3s` applies **precision first** to produce `"Jav"`, then applies width 8, adding 5 spaces on the left.

Therefore:

- `%8s` is minimum width 8, **does not truncate** long strings.
- `%.3s` limits the output string portion to 3 characters.
- `%8.3s` both limits to 3 characters and pads to reach at least 8 characters.

A precision of 0, e.g., `%.0s`, can produce an empty string portion; width, if given, is still applied.

### 5.2. With `%f`: Digits After the Decimal Point

```java
String a = String.format(java.util.Locale.US, "%.2f", 12.345);
// "12.35"

String b = String.format(java.util.Locale.US, "%8.2f", 12.345);
// "   12.35"

String c = String.format(java.util.Locale.US, "%.0f", 12.5);
// "13"
```

`%.2f` produces 2 fractional digits and rounds according to Formatter rules. `%8.2f` produces `12.35` (5 characters long) and pads with 3 spaces on the left. `%.0f` prints no fractional digits.

Do not confuse **rounding for display** with changing the original variable's value. Especially for financial calculations requiring decimal exactness, consider `BigDecimal` and an explicit rounding policy; formatting is only the presentation step.

### 5.3. Not Every Conversion Supports Precision

```java
String ok = String.format("%5d", 7);  // "    7"
```

However, the example below **throws `IllegalFormatPrecisionException`** at runtime:

```java
// Wrong: %d does not support .precision
String wrong = String.format("%.2d", 7);
```

Similarly, `%.2%` is invalid because the percent conversion does not accept precision. Precision is not used for character, integer, date/time, percent, or line separator conversions in Formatter. For those conversions, read their specific rules rather than assuming precision always works like `%f`.

## 6. The Percent Sign: `%%` and `%` with Width

### 6.1. Why Write Two Percent Signs?

A `%` sign starts a formatting directive; to put a **literal** `%` into the output, use `%%`:

```java
String a = "Progress: 80%%".formatted();  // "Progress: 80%"
String b = "Done: %s%%".formatted("90"); // "Done: 90%"
```

`%%` requires no argument value. If you write a lone `%` at the end of a format string, Java reports a formatting error due to a missing valid conversion.

### 6.2. Width Can Be Used with the Percent Sign

```java
String a = "|%6%|".formatted();  // "|     %|"
String b = "|%-6%|".formatted(); // "|%     |"
```

`%6%` is one `%` sign plus 5 spaces on the left. `%-6%` left-aligns so the 5 spaces sit on the right. The `-` flag and width are valid for the percent conversion; precision is invalid.

### 6.3. Displaying Ratios: Formatter Does Not Multiply by 100 Automatically

```java
double ratio = 0.875;

String shown = String.format(
        java.util.Locale.US,
        "%.1f%%",
        ratio * 100
);
// "87.5%"
```

`%.1f` handles rounding the passed number and `%%` only inserts the literal `%` sign. **Formatter does not automatically interpret `0.875` as 87.5%.** Multiplying by 100 is written explicitly in code, making it easy to verify.

When reading `"%6.2f%%"`, split it into two consecutive specifiers: `%6.2f` for the number and `%%` for the percent sign.

## 7. Complete Example: Java 17+ and Verified Stdout

Create a file `WidthPrecisionPercentDemo.java`:

```java
import java.util.Locale;

public class WidthPrecisionPercentDemo {
    public static void main(String[] args) {
        String labels =
                "|%8s|%-8s|%8.3s|".formatted("Java", "Java", "Java 15");

        String amounts =
                String.format(Locale.US, "|%8.2f|%08.2f|", 12.345, 12.345);

        String percent =
                String.format(Locale.US, "|%6%|%-6%|%.1f%%|", 87.5);

        String template = """
                Course: %-8s
                Score: %6.2f%%
                """;
        String report = String.format(Locale.US, template, "Java", 87.5);

        // Just to make spaces visible: replace space with "_".
        System.out.println(labels.replace(' ', '_'));
        System.out.println(amounts.replace(' ', '_'));
        System.out.println(percent.replace(' ', '_'));
        System.out.print(report.replace(' ', '_'));
    }
}
```

Run:

```bash
javac WidthPrecisionPercentDemo.java
java WidthPrecisionPercentDemo
```

**Exact stdout** (`_` is a replaced space for visibility):

```text
|____Java|Java____|_____Jav|
|___12.35|00012.35|
|_____%|%_____|87.5%|
Course:_Java____
Score:__87.50%
```

What each part demonstrates:

1. `%8s` left-pads, `%-8s` right-pads, `%8.3s` truncates to `Jav` then pads to width 8.
2. `%8.2f` formats `12.35` and pads with spaces; `%08.2f` pads with zeros.
3. `%6%` / `%-6%` aligns `%` in a 6-character field; `%.1f%%` prints `87.5%`.
4. The text block combines `%-8s` and `%6.2f%%`. The `report` value has a trailing newline because the closing delimiter of the text block sits on its own line; `System.out.print` does not add another newline.

The numeric examples use `Locale.US` so output consistently uses `.` as the decimal point across machines with different locales. The string-only part uses `String.formatted` to illustrate the API available since Java 15.

## 8. How Does `%%` Differ from `%n`?

These two conversions take no arguments:

| Specifier | Output | Width | Precision |
| --- | --- | --- | --- |
| `%%` | One `%` sign | Yes; e.g., `%5%`, `%-5%` | No |
| `%n` | Line separator per `System.lineSeparator()` | No | No |

```java
System.out.printf("50%% complete%n");
// Prints: 50% complete, followed by OS-specific line break
```

`%n` differs from the `\n` escape in a Java string literal: `\n` is always the LF character; `%n` uses the platform's line separator. If the output is intended for a file or protocol requiring fixed LF, specify `\n` explicitly rather than relying on `%n`.

## 9. Common Mistakes When Writing Format Strings

| Written As | Problem | Correct Way |
| --- | --- | --- |
| `"Rate: %.1f%"` | Trailing `%` does not form a valid conversion | `"Rate: %.1f%%"` |
| `"%.2d"` | `%d` does not support precision | `"%2d"` for width; `"%02d"` for zero-padding |
| `"%.2%"` | Percent does not support precision | `"%%"` or `"%5%"` |
| `"%5s"` with string longer than 5 | Assuming Java will truncate the string | Use `"%.5s"` if you want to limit length |
| `"%8.2f"` with `String` input | `%f` requires a compatible floating-point type | Pass `double`, `float`, `BigDecimal`, etc. |
| `String.format("%.1f", x)` in tests across locales | Decimal point may become a comma | Specify `Locale.US` when stable output is needed |

Some `java.util.Formatter` exceptions to know are `IllegalFormatConversionException` (wrong argument type), `MissingFormatArgumentException` (missing argument), and `IllegalFormatPrecisionException` (invalid precision). They are runtime formatting errors, even though the Java source compiled successfully.

**Do not use arbitrary text containing `%` directly as a format string.** If the string is user content, pass it as an argument to `%s`, or output it without Formatter:

```java
String comment = "100% done";
String safe = "Comment: %s".formatted(comment);
// "Comment: 100% done"
```

Passing `comment` as an **argument** preserves the percent sign literally; `%` only has special meaning inside the format string.

## 10. Takeaways for Applying This

- Width is **minimum width**; `%-8s` left-aligns, `%8s` right-aligns.
- Precision depends on conversion: `%.3s` limits string characters; `%.2f` gives 2 digits after the decimal point; `%.3g` involves significant digits.
- `%8.3s`: precision processes the value portion, width pads the result.
- `%%` displays a `%` sign; width such as `%6%` can be used, but precision cannot be used with percent.
- `%.1f%%` only displays the number and `%`; to turn a 0–1 ratio into a percentage, multiply by 100 first.
- Choose `String.formatted` for concise syntax since Java 15; use `String.format(Locale, ...)` when fixed numeric formatting rules are needed; use `printf` when writing to a stream.
- When testing column-aligned text, check spaces exactly or replace them with a visible character like `_` as in the demonstration.

## Official Current Documentation

- [Oracle Java SE 26 — `java.util.Formatter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Formatter.html): syntax, width, precision, percent, flags, exceptions.
- [Oracle Java SE 26 — `java.lang.String`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): `String.format`, `String.formatted`, and API contract.
- [Oracle Java SE 15 — `String.formatted` (Since: 15)](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html): confirms when the method was added.

The APIs and rules presented here remain supported on modern Java; this lesson does not rely on expired preview features or legacy APIs.