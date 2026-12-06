# Field Width, Precision, and Alignment

## 1. Three properties that shape formatting output

When printing tabular data or creating readable messages, simply choosing a conversion such as `%s`, `%d`, or `%f` is often not enough. We also need to control the minimum width, precision, and alignment of the value.

Java provides these capabilities through `Formatter`, `String.format()`, and `printf()`. These are standard APIs available since Java 5 and still applicable in modern Java. Format syntax separates data presentation from the passed values, allowing the same data to be displayed in multiple layouts.

In this lesson:

- **Width** specifies the minimum number of characters reserved for a value.
- **Precision** specifies the level of detail or maximum number of characters, depending on the conversion.
- **Alignment** determines whether the value sits on the left or right within the field width.
- **Padding** is the fill character added to reach the required width.

After this lesson, you will be able to format text columns, integers, floating-point numbers, handle negative numbers and signs, choose appropriate locales, and avoid common mistakes when pairing format specifiers with arguments.

## 2. Format specifier structure

A format specifier has the general structure:

```text
%[argument_index$][flags][width][.precision]conversion
```

Parts in square brackets are optional:

| Component | Role | Example |
| --- | --- | --- |
| argument_index$ | Selects argument by position, starting from 1 | `%2$s` |
| flags | Controls alignment, sign, padding, digit grouping | `-`, `0`, `+`, `,` |
| width | Minimum width | `%12s` |
| .precision | Precision or character limit | `%.2f`, `%.5s` |
| conversion | Data conversion type | `s`, `d`, `f` |

Example:

```java
String product = "Keyboard";
double price = 1250.5;

System.out.printf("|%12s|%n", product);
System.out.printf("|%10.2f|%n", price);
```

`%12s` reserves at least 12 characters for the string. `%10.2f` reserves at least 10 characters for the floating-point number and displays 2 digits after the decimal point. If the representation is longer than width, Formatter still prints it in full; width does not truncate data.

## 3. Width: minimum space reserved for a value

Width is the minimum number of characters that a conversion produces. If the result is shorter than width, Formatter adds padding. If the result is longer than width, the result is not truncated.

### 3.1. Strings default to right-aligned

With the `%s` conversion, width defaults to right-aligned:

```java
String[] names = {"An", "Binh", "Chi"};

for (String name : names) {
    System.out.printf("|%8s|%n", name);
}
```

Result:

```text
|      An|
|    Binh|
|     Chi|
```

Spaces are added on the left so each value occupies at least 8 characters.

### 3.2. Width is not a fixed length

```java
System.out.printf("|%5s|%n", "Java");
System.out.printf("|%5s|%n", "Concurrency");
```

Result:

```text
| Java|
|Concurrency|
```

`Concurrency` is longer than 5 characters so it is printed intact. If you need to limit the number of displayed characters, you must use precision appropriate for the conversion, such as `%.5s`.

## 4. Left and right alignment

The `-` flag requests left alignment within the width. Without this flag, ordinary conversions are right-aligned:

```java
String[] names = {"An", "Binh", "Concurrency"};

for (String name : names) {
    System.out.printf("|%12s|  |%-12s|%n", name, name);
}
```

Sample output:

```text
|          An|  |An          |
|        Binh|  |Binh        |
| Concurrency|  |Concurrency |
```

For values equal in length to width, there is no padding space. For values longer than width, Formatter still prints them in full.

### 4.1. Alignment when printing tables

A simple table can left-align name columns and right-align number columns:

```java
System.out.printf("%-16s %10s %12s%n",
        "Product", "Quantity", "Unit price");
System.out.printf("%-16s %10d %12.2f%n",
        "Keyboard", 3, 49.90);
System.out.printf("%-16s %10d %12.2f%n",
        "Mouse", 12, 18.50);
```

When formatting tables, choose width based on actual data and accept that overly long strings may push the next column to the right. For data of unbounded length, consider intentionally truncating strings or using an appropriate data export library/layout.

## 5. String precision: limiting maximum characters

With the `%s` conversion, precision limits the maximum number of characters written. If the string is shorter than the limit, the string is kept intact; if longer, the excess is discarded:

```java
String description = "Java concurrency utilities";

System.out.printf("|%.10s|%n", description);
System.out.printf("|%15.10s|%n", description);
System.out.printf("|%-15.10s|%n", description);
```

Result:

```text
|Java concu|
|     Java concu|
|Java concu     |
```

Width and precision work together:

- Precision limits the converted content.
- Width determines the minimum region after the conversion produces content.
- The `-` flag places padding on the right instead of the left.

For example, `%15.10s` has at most 10 characters of content in a field at least 15 characters wide, right-aligned. `%-15.10s` is left-aligned.

Note: precision for `%s` is a limit on characters as processed by Formatter, not a UTF-8 byte count limit. When working with emoji, combining marks, or characters with special display widths, the visible column count on a terminal may differ from the width calculated by the formatter. Do not use width as an exact Unicode column-alignment algorithm across all terminals.

## 6. Floating-point precision

With the `%f` conversion, precision specifies the number of digits after the decimal point. If precision is omitted, the default is 6 digits:

```java
double ratio = 12.3456789;

System.out.printf("%f%n", ratio);
System.out.printf("%.2f%n", ratio);
System.out.printf("%.4f%n", ratio);
```

Result:

```text
12.345679
12.35
12.3457
```

Formatter rounds to produce the number of digits according to precision; it does not simply truncate excess fractional digits. Floating-point formatting results are affected by the binary representation of `double`, so seemingly simple decimal values can sometimes produce unexpected rounding results at boundaries.

### 6.1. Combining width with precision

```java
double amount = 123.456;

System.out.printf("|%10.2f|%n", amount);
System.out.printf("|%-10.2f|%n", amount);
```

Result:

```text
|    123.46|
|123.46    |
```

Here `.2` produces content `123.46`; width `10` adds four spaces; the `-` flag moves the padding to the right.

### 6.2. Precision for other floating-point conversions

Precision has different meanings depending on the conversion:

| Conversion | Precision meaning |
| --- | --- |
| `%f` | Number of digits after the decimal point |
| `%e` | Number of digits after the decimal point in scientific notation |
| `%g` | Number of significant digits |
| `%a` | Number of hexadecimal digits after the decimal point in floating-point hex representation |

Example:

```java
double value = 12345.6789;

System.out.printf("%.2f%n", value);
System.out.printf("%.2e%n", value);
System.out.printf("%.4g%n", value);
```

Do not apply the same understanding of precision across every conversion. Choose the conversion according to the meaning of the data being presented.

## 7. Width and padding for integers

With `%d`, width sets the minimum field for an integer. By default numbers are right-aligned:

```java
int[] values = {7, 42, 1250};

for (int value : values) {
    System.out.printf("|%6d|%n", value);
}
```

The `0` flag can be used to zero-pad on the left:

```java
System.out.printf("|%6d|%n", 42);
System.out.printf("|%06d|%n", 42);
```

Result:

```text
|    42|
|000042|
```

The `0` flag is suitable for numeric conversions that support zero padding. Do not use it to align strings; with `%s`, use spaces and the `-` flag when needed.

### 7.1. Negative numbers and zero padding position

When there is a negative sign, the sign must precede the padding zeros:

```java
System.out.printf("|%08d|%n", -42);
System.out.printf("|%+08d|%n", 42);
```

Result:

```text
|-0000042|
|+0000042|
```

Width includes the sign. The `+` flag requests displaying a plus sign for positive numbers; for negative numbers, the minus sign is still retained. If you only want to add a space before positive numbers, you can use the space flag instead of `+`.

### 7.2. Left alignment and zero padding

Flags `-` and `0` conflict because one flag requests padding on the right while the other requests zero padding on the left. Do not combine these two flags in the same specifier. If you need left-aligned integers, use `%-8d`.

## 8. Signs, digit grouping, and locale

Some useful flags when formatting numbers:

| Flag | Meaning |
| --- | --- |
| `-` | Left-align within width |
| `0` | Zero-pad on the left for supported numeric conversions |
| `+` | Always show sign for positive and negative numbers |
| space | Add a space before positive numbers |
| `,` | Group digits according to locale |
| `(` | Enclose negative numbers in parentheses instead of a minus sign |

Example:

```java
double revenue = -1234567.5;

System.out.printf("%,.2f%n", revenue);
System.out.printf("%(.2f%n", revenue);
System.out.printf("%+,.2f%n", revenue);
```

Specific output depends on the locale in use. Thousands separators and decimal points can vary across regions.

### 8.1. Choosing an explicit Locale

`printf()` and `String.format()` have overloads accepting `Locale`. When generating reports for users, choose a locale matching their language and region:

```java
import java.util.Locale;

double amount = 12345.678;

System.out.println(String.format(Locale.US, "%,.2f", amount));
System.out.println(String.format(Locale.GERMANY, "%,.2f", amount));
```

Typical output:

```text
12,345.68
12.345,68
```

If formatting strings for machine-readable logs, protocols, data files, or snapshot tests, do not rely on the running machine's default locale. Use an explicit locale such as `Locale.ROOT` or the locale specified by the output format. For monetary data requiring business rules and exact rounding, use `BigDecimal` with an appropriate scale/rounding mode instead of relying on `double`.

## 9. Using the same format string across printf, String.format, and Formatter

These APIs share format syntax:

- `System.out.printf(...)` formats and writes to the output stream.
- `String.format(...)` creates a formatted `String`.
- `Formatter` allows writing formatted output to an `Appendable` or specific output destination.

Example:

```java
import java.util.Formatter;
import java.util.Locale;

public class FormatterDestinationDemo {
    public static void main(String[] args) {
        String name = "Cache";
        int entries = 125;
        double hitRate = 0.98765;

        String line = String.format(
                Locale.ROOT, "%-12s %8d %8.2f%%",
                name, entries, hitRate * 100);
        System.out.println(line);

        StringBuilder output = new StringBuilder();
        Formatter formatter = new Formatter(output, Locale.ROOT);
        formatter.format("%-12s %8d %8.2f%%%n",
                name, entries, hitRate * 100);
        formatter.close();
        System.out.print(output);
    }
}
```

When using `Formatter` directly, manage the lifecycle of the formatter and destination. If the destination is a stream or writer holding external resources, closing the formatter may also close the corresponding destination. With `StringBuilder`, there is no system resource to release, but the formatter should still be managed cleanly.

## 10. Choosing maintainable format strings

A format string should read like a layout:

```java
String header = String.format(
        "%-18s %10s %12s",
        "Service", "Requests", "Latency(ms)");

String row = String.format(
        "%-18s %10d %12.2f",
        "catalog-api", 1250, 18.75);
```

When a format string is long, break lines and place each column group on a line of code so readers can easily match conversions to arguments. Argument indices such as `%2$s` can be used when an argument needs to be reused multiple times, but do not overuse them as they reduce readability.

Argument index example:

```java
String message = String.format(
        "user=%1$s, display=%1$-12.12s, attempts=%2$03d",
        "administrator", 7);
System.out.println(message);
```

Here the first argument is used twice; the display part is limited to at most 12 characters and left-aligned within width 12. The second argument is zero-padded to reach width 3.

## 11. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Thinking width limits maximum length | Width is only a minimum width | Use precision if the conversion supports limiting content |
| Confusing `%s` precision with `%f` precision | `%s` limits characters, `%f` specifies digits after the decimal point | Check precision meaning per conversion |
| Using `0` to pad strings | Zero padding does not apply like string alignment | Use width with spaces or the `-` flag |
| Combining `-` and `0` | Two flags request conflicting padding modes | Choose either left alignment or zero padding |
| Forgetting the negative sign takes one width position | The sign is part of the formatted result | Account for the sign when choosing width |
| Assuming precision always truncates without rounding | For floating-point numbers, precision sets digit count and the result is rounded | Check rounding rules and numeric type |
| Relying on default locale | Results may differ across machines | Pass an explicit `Locale` |
| Using `double` for exact currency rules | Binary representation can cause rounding discrepancies | Use `BigDecimal` and an explicit rounding policy |
| Argument type mismatches conversion | Formatter cannot convert value per specifier | Check argument types and order |

Format errors typically appear at runtime, such as `IllegalFormatConversionException`, `MissingFormatArgumentException`, `IllegalFormatWidthException`, or `IllegalFormatPrecisionException`. For format strings taken from configuration or users, validate and handle errors at the input boundary.

## 12. Self-check exercises

1. Print three names of different lengths in a column of width 12, once right-aligned and once left-aligned.
2. Format the string `Java concurrency utilities` using `%.10s`, `%15.10s`, and `%-15.10s`. Explain the padding position.
3. Format the number `12.345678` using `%f`, `%.2f`, and `%10.2f`. Distinguish precision from width.
4. Print the integer `42` using `%6d` and `%06d`. How do the results differ?
5. Print `-42` with `%08d`. Why does the minus sign appear before the zeros?
6. Create a table with left-aligned product names, right-aligned quantities, and prices with two decimal places.
7. Use `Locale.US` and `Locale.GERMANY` to format the same number with digit grouping. Observe the separators.
8. Why should formatting for machine-readable files specify an explicit locale?
9. Write a format string using an argument index to print the same username in two columns with different width/precision.
10. Try passing a `String` to `%d` or omitting an argument. Identify the exception and cause.

## 13. Principles for applying in modern Java

- Use width to create columns of minimum width; do not treat width as a maximum limit.
- Use the `-` flag for left alignment; by default values are usually right-aligned.
- Use precision according to the conversion: character limit for `%s`, digit count for floating-point conversions.
- Use `0` for numeric zero padding when needed and include the sign in the width.
- Do not combine `-` with `0`.
- Choose an explicit `Locale` for output needing stability or user region formatting.
- Use `BigDecimal` with explicit rounding rules for business decimal values such as money.
- Keep format strings and argument lists easy to cross-reference; only use argument indices when increasing reusability.
- Handle formatting errors at the boundary when format strings come from configuration or external sources.
- Use `printf`, `String.format`, or `Formatter` according to the output destination; all three use the standard formatting syntax.

## References

- [Java SE 25 API – Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html) — conversion syntax, flags, width, precision, and locale.
- [Java SE 25 API – String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...)) — creating formatted strings and Locale-accepting overloads.
- [Java SE 25 API – PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...)) — writing formatted data to an output stream.
- [Java SE 25 API – Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html) — specifying regional rules for number formatting.
- [Java SE 25 API – BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html) — decimal number representation and exact rounding rules.