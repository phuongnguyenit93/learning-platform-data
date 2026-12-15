# IllegalFormatException and Invalid Format Data in Java

The `String.format(...)` and `String.formatted(...)` APIs build a string from a **format string**. If the template has invalid syntax, references a nonexistent argument, or uses a conversion incompatible with the supplied argument, Java may throw `java.util.IllegalFormatException`.

`String.formatted(Object... args)` was added in **Java 15**; `String.format(...)` and `java.util.Formatter` existed earlier and continue to work in modern Java. Formatting exceptions are essential knowledge when using modern string APIs. Distinguish clearly between **formatting errors** and **malformed input data or business rule violations**: each occurs at a different stage and has its own handling strategy.

## 1. How Formatted Strings Are Built

Valid example:

```java
import java.util.Locale;

String output = String.format(
        Locale.US, "Age: %d; Balance: %,.2f", 24, 12345.5);
// output = "Age: 24; Balance: 12,345.50"
```

`%d` is a slot for an integer, `%,.2f` is a slot for a floating-point number with thousands grouping and two decimal digits. Tokens starting with `%` are called *format specifiers*.

With `String.formatted`, the receiver string itself is the template:

```java
String message = "User: %s, age: %d".formatted("Lan", 24);
// message = "User: Lan, age: 24"
```

`String.formatted(args)` is equivalent to `String.format(this, args)`. This version uses the default `Locale` context when representing language/region-sensitive values. When consistent numeric separators are needed, use the `String.format(Locale, String, Object...)` overload as in the first example.

**Formatting errors typically appear at runtime**, when `Formatter` parses the template and binds arguments. A program can compile cleanly yet still fail when receiving data of a different type than expected.

## 2. What Kind of Exception Is IllegalFormatException?

`java.util.IllegalFormatException` sits in the branch `RuntimeException → IllegalArgumentException → IllegalFormatException`. It is an **unchecked exception**: callers are not forced to declare `throws` or use `catch`.

It is the **base class of many specific formatting exception classes**, for example:

- `IllegalFormatConversionException`: argument type is incompatible with the conversion.
- `MissingFormatArgumentException`: an argument referenced in the template is missing.
- `UnknownFormatConversionException`: the conversion character is unsupported.
- `IllegalFormatPrecisionException`: precision is invalid or unsupported by the conversion.
- `MissingFormatWidthException`: a flag requiring width was used without a width.
- `FormatFlagsConversionMismatchException`: a flag is incompatible with the conversion.
- `DuplicateFormatFlagsException`: a flag was repeated.

You can catch the superclass when you need to handle all formatting errors uniformly:

```java
import java.util.IllegalFormatException;

try {
    String text = "%d".formatted("24");
    System.out.println(text);
} catch (IllegalFormatException e) {
    System.out.println(e.getClass().getSimpleName());
}
```

Output:

```text
IllegalFormatConversionException
```

`"24"` is a `String`, not an integer. Java does not automatically call `Integer.parseInt` just because the template asks for `%d`. If you use `%s`, the string `"24"` is displayed literally; if numeric computation is needed, parse and validate it beforehand.

## 3. Understanding Format Specifier Structure to Pinpoint Errors

General form of common format specifiers:

```text
%[argument_index$][flags][width][.precision]conversion
```

Parts in square brackets are optional. You can specify argument position, presentation flags, width, precision, and conversion type, but **not every conversion accepts every flag or precision**.

| Syntax | Meaning | Example Argument |
| --- | --- | --- |
| `%s` | String representation of the object | `"Lan"` |
| `%d` | Decimal integer | `42` |
| `%f` | Floating-point number | `3.5` |
| `%.2f` | Floating-point number with two decimal places | `3.5` → `3.50` |
| `%04d` | Integer, minimum width 4, zero-padded on the left | `7` → `0007` |
| `%2$d` | Takes the **second** argument to print as an integer | `String.format("%2$d", 7, 8)` → `8` |
| `%%` | Literal percent sign, consumes no argument | `%%` → `%` |
| `%n` | Platform line separator, consumes no argument | Used in multi-line messages |

A few limits to remember:

- `%d` is not for `String` or `double`; `%f` is for supported floating-point types such as `double`, `float`, `BigDecimal`.
- `%.2d` is wrong because conversion `d` **does not support precision**. To zero-pad an integer, use width and the `0` flag, e.g., `%02d`.
- `%0d` is wrong because flag `0` requires a width; `%03d` is a valid example.
- Argument indices start at **1**. `%2$d` requires at least two arguments, even if only the second argument is referenced.
- `%%` prints a `%` sign from the template. A bare `%` in a template can cause a syntax error.

## 4. Common Error Examples and Fixes

| Statement | Exception | Fix |
| --- | --- | --- |
| `String.format("%d", "12")` | `IllegalFormatConversionException` | Convert data to a valid integer or use `%s` if only displaying |
| `String.format("%d %s", 7)` | `MissingFormatArgumentException` | Add the second argument or remove the extra specifier |
| `String.format("%2$d", 7)` | `MissingFormatArgumentException` | Use `%1$d` or pass at least two arguments |
| `String.format("%q", 7)` | `UnknownFormatConversionException` | Replace `q` with a valid conversion |
| `String.format("%.2d", 7)` | `IllegalFormatPrecisionException` | Remove precision or switch to an appropriate format |
| `String.format("%0d", 7)` | `MissingFormatWidthException` | For example, fix to `%03d` |
| `String.format("%#d", 7)` | `FormatFlagsConversionMismatchException` | Remove the `#` flag |
| `String.format("%--5d", 7)` | `DuplicateFormatFlagsException` | Do not repeat the `-` flag |

In addition to those above, Java also has `IllegalFormatFlagsException`, `IllegalFormatWidthException`, `IllegalFormatCodePointException`, and `UnknownFormatFlagsException`. When troubleshooting, inspect the **actual exception class name**, the offending specifier, and **the argument types passed**. Do not rely on matching a fixed `getMessage()` string, as message text is not a stable business-processing contract.

## 5. Runnable Java 17+ Program and Exact Output

Save the following code as `FormatFailureDemo.java`:

```java
import java.util.IllegalFormatException;
import java.util.Locale;

public class FormatFailureDemo {
    private static void check(String label, String pattern, Object... args) {
        try {
            String value = String.format(Locale.US, pattern, args);
            System.out.println(label + ": OK: " + value);
        } catch (IllegalFormatException e) {
            System.out.println(label + ": " + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        check("type", "%d", "12");
        check("missing", "%d %s", 7);
        check("unknown", "%q", 7);
        check("precision", "%.2d", 7);
        check("width", "%0d", 7);
        check("index", "%2$d", 7);
        check("valid", "Price: %,.2f", 12345.5);

        String formatted = "User: %s, age: %d".formatted("Lan", 24);
        System.out.println("formatted=" + formatted);

        try {
            int parsed = Integer.parseInt("12x");
            System.out.println("parsed=" + parsed);
        } catch (NumberFormatException e) {
            System.out.println("parse: " + e.getClass().getSimpleName());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 FormatFailureDemo.java
java FormatFailureDemo
```

Output (`Locale.US` chosen so number formatting does not depend on the machine):

```text
type: IllegalFormatConversionException
missing: MissingFormatArgumentException
unknown: UnknownFormatConversionException
precision: IllegalFormatPrecisionException
width: MissingFormatWidthException
index: MissingFormatArgumentException
valid: OK: Price: 12,345.50
formatted=User: Lan, age: 24
parse: NumberFormatException
```

The `check` method intentionally tests invalid templates and catches the superclass `IllegalFormatException`, so the program keeps running to demonstrate all cases. The `parse` case uses a separate `catch`, because `NumberFormatException` occurs when **parsing input data**, not when processing a format template. The exception class names and results in this example have been verified against modern JDK behavior.

## 6. Distinguishing Invalid Format from Invalid Data

### Input Is Text, While Template Expects a Number

Information from forms, CSV files, or APIs often arrives as `String`, even when the user enters digits.

Wrong approach when business logic requires age to be an integer:

```java
String ageText = "27";
String output = "Age: %d".formatted(ageText);
// IllegalFormatConversionException
```

The right approach is to parse and validate data **before** formatting:

```java
String ageText = "27";

try {
    int age = Integer.parseInt(ageText);
    if (age < 0 || age > 130) {
        throw new IllegalArgumentException("Age out of allowed range");
    }
    String output = "Age: %d".formatted(age);
    System.out.println(output); // Age: 27
} catch (NumberFormatException e) {
    System.out.println("Please enter a valid integer");
}
```

In this example, `parseInt` verifies **integer syntax**, the `if` statement checks the **application's illustrative age-range rule**, and `formatted` merely presents an already-validated value. The 0–130 rule is set by the application, not a Java limitation.

If you only want to display the user's input string verbatim, using `%s` is reasonable:

```java
String ageText = "27x";
String output = "Input: %s".formatted(ageText);
// output = "Input: 27x"
```

However, if you actually need to compute with or store a valid age, **changing `%d` to `%s` is no substitute for data validation**.

### Parse Errors Are Not IllegalFormatException

`Integer.parseInt("27x")` throws `NumberFormatException`, whereas `String.format("%d", "27x")` throws `IllegalFormatConversionException`. The two operations fail at different stages:

```text
Input string
    |
    v
Parse / validate data       ---> NumberFormatException or business error
    |
    v
Properly typed value
    |
    v
Apply format template       ---> IllegalFormatException and subclasses
    |
    v
Result string
```

Do not use an overly broad `catch (IllegalArgumentException e)` for both steps if the application needs to return accurate error messages; both `IllegalFormatException` and `NumberFormatException` extend `IllegalArgumentException`.

## 7. Using Format Templates and Dynamic Data Safely

**The format template** should be controlled by the application, while **user data** is supplied as arguments to the template.

```java
String userText = "Discount 20%";
String text = "%s".formatted(userText);
// text = "Discount 20%"
```

If you accidentally pass `userText` as the **template** in `String.format(userText)`, `%` characters inside the data will be parsed as part of format syntax and can fail. Use a fixed `%s` template when you only need to display raw data.

When an application must accept templates from configuration, validate and test formatting with representative argument types and counts before putting them into service. If a template is invalid, log the cause and report a clear configuration error instead of silently generating wrong content.

**Extra arguments do not necessarily cause an error**:

```java
String text = String.format("%s", "Lan", 24);
// text = "Lan"; argument 24 is unused
```

`Formatter` can ignore unreferenced arguments. Conversely, a specifier referencing a nonexistent argument causes `MissingFormatArgumentException`. Therefore, check the count and **order** of arguments when editing templates, even if the program reports no error.

**Locale differences do not mean invalid formatting**:

```java
String total = String.format(Locale.US, "%,.2f", 12345.5);
// total = "12,345.50"
```

Decimals may be displayed with different symbols when the locale changes; that can be a valid representation, not an `IllegalFormatException`. Specify a locale when output must remain consistent with a specific convention.

## 8. When Should You Catch IllegalFormatException?

| Context | Handling Approach |
| --- | --- |
| Fixed format template in code | Fix the template, types, and argument count immediately; add tests for the relevant branch |
| Template loaded from editable configuration | Validate configuration on load and report a clear configuration error if the template is invalid |
| Input data from users or APIs | Parse, validate types, and enforce business rules before formatting |
| Must keep a processing flow alive if formatting fails | Catch `IllegalFormatException` at an appropriate boundary, log necessary diagnostic context, and handle the error intentionally |

Example catching formatting errors at a boundary:

```java
import java.util.IllegalFormatException;

try {
    String message = String.format("Items: %d", "unknown");
    System.out.println(message);
} catch (IllegalFormatException e) {
    System.out.println("Format failed: " + e.getClass().getSimpleName());
}
```

Output:

```text
Format failed: IllegalFormatConversionException
```

**Do not use `catch` to mask a broken hardcoded template in the program.** The exception signals that the template or passed values must be fixed. If business requirements compel handling external configuration templates, catch the exception and return an error or verified fallback path.

## 9. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `"42"` works with `%d` because its content is numeric | The Java type is still `String`; parse it or use `%s` for display |
| `%.2d` produces a two-digit integer | `d` does not support precision; use width such as `%02d` when zero-padding is needed |
| `%f` accepts any `Number` object | Each conversion has its own set of supported types |
| Invalid data always leads to `IllegalFormatException` | Parsing numbers can throw `NumberFormatException`; business rules are checked by the application |
| Passing more arguments than the template always fails | Unused extra arguments can be ignored |
| The format template is the user's data | `%` signs in a template are parsed as syntax, so data should be passed as arguments |
| The same template always displays numbers identically everywhere | Default locale can alter separators and formatting |
| Compiling cleanly means every formatting call is safe | Template and argument incompatibilities may only be detected at runtime |

## 10. Self-Check

Predict what string each expression returns or what exception it throws (these are illustrative expressions; to compile inside a class, place them in a method and import `java.util.Locale`):

```java
String a = "%d".formatted(12);
String b = "%d".formatted("12");
String c = "%2$s".formatted("A");
String d = "Completed: %d%%".formatted(50);
String e = String.format(Locale.US, "%.2f", 3.5);
```

**Answers:** `a` returns `"12"`; `b` throws `IllegalFormatConversionException`; `c` throws `MissingFormatArgumentException` because there is no second argument; `d` returns `"Completed: 50%"`; `e` returns `"3.50"`.

**Applicable Official Documentation:**
- [Java SE 26 API — IllegalFormatException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IllegalFormatException.html).
- [Java SE 26 API — Formatter (syntax, conversion types, and errors)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Formatter.html).
- [Java SE 26 API — String.format and String.formatted](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html).