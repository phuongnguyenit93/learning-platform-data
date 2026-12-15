# String.formatted() and Format Strings as Receivers

> **Goal:** Understand how to call `String.formatted(Object... args)` on **the format template string itself** in Java; know how to use format specifiers, text blocks, locale control, error handling, and choose the right API. `formatted` has been an official API since **Java 15**, continuing in Java 17, 21, 25, and modern JDKs. This content relies only on standardized features that remain applicable today.

## 1. Concept: The Format String as Receiver

In Java, a **format string** is a text string containing directives starting with `%` such as `%s`, `%d`, or `%.2f`. When formatting, Java uses these directives to convert and insert values from the argument list into the resulting string.

First, look at two ways of writing the same requirement:

```java
String a = String.format("Xin chào %s!", "Mai");
String b = "Xin chào %s!".formatted("Mai");
```

Both `a` and `b` have the value:

```text
Xin chào Mai!
```

The difference is **where the template string appears**:

- `String.format("Xin chào %s!", "Mai")`: `format` is a **static method**; the template string is the first parameter.
- `"Xin chào %s!".formatted("Mai")`: `formatted` is an **instance method**; the template string sits **to the left of the dot** and is the *receiver* of the call.
- `"Mai"` is the argument inserted into `%s` in both cases.

Diagram:

```text
String.format(pattern, value1, value2)
              ^        ^
              template arguments

pattern.formatted(value1, value2)
^                 ^
receiver          arguments
```

The `receiver` can be a literal `"Name: %s"`, a `String template` variable, a value returned from another method, or a multi-line **text block**. This technique often makes code easier to read when templates are long, especially with multi-line messages or documents.

## 2. API Signature and Equivalence Rule

The `java.lang.String` API declares:

```java
public String formatted(Object... args)
```

The official specification confirms that this method is **behaviorally equivalent** to:

```java
String.format(this, args)
```

In the expression `template.formatted("Lan", 20)`, `this` semantically refers to `template`, not the first argument `"Lan"`.

Important consequences:

1. `formatted` uses the **same `java.util.Formatter` mechanism** as `String.format`: the same `%` specifier syntax, width, precision, index, and formatting exception hierarchy.
2. `Object... args` is **varargs**: you can pass 0, 1, or more arguments, each used according to its corresponding format specifier.
3. `String` in Java is **immutable**. Calling `template.formatted(...)` creates a **new resulting string value**; it **does not modify the contents of `template`**.
4. `formatted` only exists as an instance form taking `Object... args`; there is no standard overload taking a separate `Locale`. If you need to format according to an explicit locale, use `String.format(Locale, format, args...)`.
5. Java **does not automatically interpolate variables** using `${name}` or `{name}` syntax in `formatted`. You must use valid `Formatter` format specifiers.

Immutability example:

```java
String template = "Học viên: %s";
String output = template.formatted("Minh");

System.out.println(template);
System.out.println(output);
```

Output:

```text
Học viên: %s
Học viên: Minh
```

If you call `template.formatted("Minh");` without **assigning, printing, or forwarding the return value**, the formatted result is created but discarded.

## 3. How `%` Specifiers Consume Arguments

General form for common conversions:

```text
%[argument_index$][flags][width][.precision]conversion
```

- `argument_index$`: selects the argument position, counted from **1** (`%1$s`, `%2$s`).
- `flags`: alters presentation, such as `-` for left alignment or `0` for zero-padding numbers when valid.
- `width`: the **minimum width** of the formatted field, e.g., `%8s`.
- `.precision`: limits length or precision depending on the conversion, e.g., `%.3s`, `%.2f`.
- `conversion`: the display type, such as `s`, `d`, `f`, `c`, `b`.

| Specifier | Purpose | Example Using Receiver |
| --- | --- | --- |
| `%s` | String representation of the argument | `"Chào %s".formatted("Lan")` |
| `%S` | Uppercase form according to locale rules | `"%S".formatted("java")` |
| `%d` | Decimal integer | `"%d".formatted(42)` |
| `%f` | Floating-point format | `"%.2f".formatted(3.5)` |
| `%c` | Compatible character | `"%c".formatted('A')` |
| `%b` | Boolean conversion per Formatter rules | `"%b".formatted(true)` |
| `%1$s`, `%2$s` | Positional argument selection | `"%2$s - %1$s".formatted("A", "B")` |
| `%<s` | Reuses the argument of the previous format specifier | `"%s / %<s".formatted("Java")` |
| `%%` | Prints a literal `%` sign; consumes no argument | `"100%%".formatted()` |
| `%n` | Platform-specific line separator; consumes no argument | `"A%nB".formatted()` |

**Data type note:** `%d` requires a compatible integer argument; `%f` requires a compatible floating-point type. Passing `"42"` (a `String`) to `%d` **does not** cause Java to automatically parse the string into a number; an `IllegalFormatConversionException` may be thrown.

### Width, Precision, and Alignment

```java
String right = "[%8s]".formatted("Java");
String left = "[%-8s]".formatted("Java");
String shortText = "[%.3s]".formatted("Spring");
```

Output:

```text
[    Java]
[Java    ]
[Spr]
```

- `%8s`: 4 spaces before `Java` to reach width 8.
- `%-8s`: 4 spaces after `Java`.
- `%.3s`: limits the displayed string portion to the first three characters according to `Formatter` rules.

`width` is the **minimum** width, not a command to truncate longer strings. With complex Unicode, the number of characters Java processes and the number of terminal display cells may differ; the examples use Latin characters for easy verification.

### Reordering and Repeating Arguments

```java
String reversed = "%2$s rồi %1$s".formatted("Một", "Hai");
String repeated = "%1$s / %<s".formatted("Java");
```

Output:

```text
Hai rồi Một
Java / Java
```

Indices start at **1**, not 0. The `<` flag reuses the argument used by the previous format specifier. If a referenced argument is missing, Java throws `MissingFormatArgumentException`. Conversely, **extra arguments** are typically ignored, so a running program does not prove you used all arguments.

## 4. Complete Example: Receiver and Return Value

Create a file **`FormattedReceiverDemo.java`** with the following content. The example uses string data so stdout does not depend on the locale's decimal separator.

```java
public class FormattedReceiverDemo {
    public static void main(String[] args) {
        String template = "Xin chào %s, mã %s.";
        String result = template.formatted("Mai", "A-07");

        System.out.println(result);
        System.out.println(template);
        System.out.println(result.equals(
                String.format(template, "Mai", "A-07")));

        System.out.println("[%8s]".formatted("Java"));
        System.out.println("[%-8s]".formatted("Java"));
        System.out.println("[%.3s]".formatted("Spring"));

        System.out.println("%2$s / %1$s".formatted("đầu", "cuối"));
        System.out.println("Hoàn thành 100%%: %s".formatted("OK"));

        String notice = """
                Chào %s,
                Mã khóa học: %s
                """.formatted("Mai", "JV15");

        System.out.print(notice);
    }
}
```

Requires **JDK 17 or later** (e.g., JDK 21 or 25). Open a terminal in the directory containing the file:

```bash
javac -encoding UTF-8 FormattedReceiverDemo.java
java FormattedReceiverDemo
```

**Exact stdout**:

```text
Xin chào Mai, mã A-07.
Xin chào %s, mã %s.
true
[    Java]
[Java    ]
[Spr]
cuối / đầu
Hoàn thành 100%: OK
Chào Mai,
Mã khóa học: JV15
```

Three points to notice:

1. `result` is populated with data, while `template` remains `"Xin chào %s, mã %s."`.
2. `result.equals(String.format(template, ...))` evaluates to `true`: the two forms produce equivalent results.
3. `""".formatted("Mai", "JV15")` shows a **text block as receiver**. The `%s` placeholders inside the text block content are substituted after Java has processed the text block syntax.

Use `System.out.print(notice)` because the text block above already carries a trailing newline due to the placement of its closing delimiter. Using `println(notice)` would add another newline afterward.

## 5. How Does `formatted` Work with Text Blocks?

**Text blocks** are a multi-line `String` syntax standardized since Java 15. They are useful for long templates such as messages, paragraphs, or sample data in exercises:

```java
String email = """
        Xin chào %s,

        Chào mừng bạn đến với khóa học %s.
        Mã xác nhận: %s
        """.formatted("Lan", "Java", "JV-001");
```

In the code above:

- **The entire text block** is the template string, ending at `"""`.
- `.formatted(...)` executes on that `String` itself, so there is no need to pass the text block as an argument to `String.format`.
- Newlines and whitespace in the text block are processed according to Java language rules **before** `formatted` substitutes the format specifiers.
- The `formatted` method **does not automatically strip indentation, remove a trailing newline, or escape data for another format**.

If you need to print the message:

```java
System.out.print(email);
```

This is an **illustrative snippet** to place inside a Java method, not a standalone program with a class and `main`. Section 4 already provides a complete runnable program.

### Reusing One Template Multiple Times

```java
String pattern = "Người học: %s | Môn: %s";
String first = pattern.formatted("Lan", "Java");
String second = pattern.formatted("Minh", "SQL");
```

`pattern` remains unchanged across calls. When you must generate many strings with the same structure, a template avoids repeating fixed text. If the template needs to be used across multiple methods, it can be stored in a `private static final String` constant per class design.

## 6. Locale: What the `formatted` Receiver Cannot Control

According to the API, `String.formatted(args)` behaves identically to `String.format(this, args)`. The `String.format(String, Object...)` form uses the JVM's **default format locale** (`Locale.Category.FORMAT`). This can affect:

- Thousands separators, decimal separators, and digit representation of certain numeric conversions.
- Uppercase rendering when the conversion and locale have special rules.
- Certain date/time conversions and month/day name formatting.

Example:

```java
String pattern = "Tổng: %,.2f";
String result = pattern.formatted(12345.5);
```

`result` may be `"Tổng: 12,345.50"` on an environment using US conventions, but will have different separators in other locales. **Do not write tests hardcoding `"12,345.50"` for `formatted` without controlling the locale.**

`String.formatted` has no `formatted(Locale.US, amount)` overload: a `Locale` passed that way is just the **first format argument**, not a locale option. To specify a locale explicitly, use:

```java
String fixed = String.format(
        java.util.Locale.US, "Tổng: %,.2f", 12345.5);
```

Deterministic result: `Tổng: 12,345.50`.

### Standalone Program to Verify

Create a file **`LocaleFormatDemo.java`**:

```java
import java.util.Locale;

public class LocaleFormatDemo {
    public static void main(String[] args) {
        String pattern = "Tổng: %,.2f";
        double amount = 12345.5;

        String us = String.format(Locale.US, pattern, amount);
        System.out.println(us);

        String local = pattern.formatted(amount);
        System.out.println(local.equals(String.format(pattern, amount)));

        System.out.println(String.format(Locale.US, "Mã: %04d", 12));
    }
}
```

Run:

```bash
javac -encoding UTF-8 LocaleFormatDemo.java
java LocaleFormatDemo
```

**Deterministic stdout**:

```text
Tổng: 12,345.50
true
Mã: 0012
```

The second line compares two formatting calls using **the same default locale**, so the boolean value is `true` even though digit rendering on one machine may differ from another. For data exchanged between systems, reports requiring fixed formatting, and automated tests, **specify `Locale` explicitly at the call site**. Do not change the default locale for **the entire JVM** just for a single formatting operation.

## 7. Distinguishing Similar APIs

| API | Role | Returns | When to Choose |
| --- | --- | --- | --- |
| `"Tên: %s".formatted(name)` | Template string is the **receiver** | `String` | Template is on hand, especially a text block, and concise syntax is desired |
| `String.format("Tên: %s", name)` | Template is a static method parameter | `String` | Familiar static call style or codebase follows this convention |
| `String.format(Locale.US, "%.2f", number)` | Explicit locale specification | `String` | Formatting numbers/dates requiring fixed locale output |
| `System.out.printf("Tên: %s%n", name)` | Writes formatted data to the console | `PrintStream` | Printing directly without keeping a result string |
| `"Tên: " + name` | String concatenation | `String` | Joining a few simple values without needing width/precision formatting |

**Do not equate** `.formatted` with template systems that use `{name}` syntax or automatic interpolation. Java `Formatter` uses format specifiers with `%`, and arguments are passed explicitly. Nor should you rely on preview string templates from older guides to solve this problem.

If you need to concatenate many parts in a loop, `StringBuilder` can be clearer or save allocations in appropriate situations. Do not assume one API is faster than another without measuring the actual case.

## 8. Common Formatting Errors and How to Handle Them

### Missing Arguments or Wrong Type

Two **deliberately incorrect** examples:

```java
"%s - %s".formatted("chỉ có một"); // missing argument for the second %s
"Số: %d".formatted("mười");        // %d does not accept String
```

These cases produce exceptions belonging to the `java.util.IllegalFormatException` hierarchy:

- `MissingFormatArgumentException`: missing referenced argument.
- `IllegalFormatConversionException`: conversion is incompatible with the argument type.
- Other errors exist for invalid syntax, flags, width, precision, or unknown conversions.

Complete example checking exceptions, save as **`FormatErrorDemo.java`**:

```java
import java.util.IllegalFormatException;

public class FormatErrorDemo {
    public static void main(String[] args) {
        try {
            System.out.println("%s - %s".formatted("một"));
        } catch (IllegalFormatException e) {
            System.out.println(e.getClass().getSimpleName());
        }

        try {
            System.out.println("Số: %d".formatted("mười"));
        } catch (IllegalFormatException e) {
            System.out.println(e.getClass().getSimpleName());
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 FormatErrorDemo.java
java FormatErrorDemo
```

Stdout:

```text
MissingFormatArgumentException
IllegalFormatConversionException
```

**In real code:** fix the template and value types properly; only `catch` the exception when intentionally handling configuration or input errors. An invalid format template is usually a programming bug that should be detected and fixed.

### Literal Percent Sign `%`

A single `%` sign inside a **format template** begins a special directive. Therefore:

```java
String invalid = "Hoàn tất 100%".formatted(); // format error
String valid = "Hoàn tất 100%%".formatted();  // "Hoàn tất 100%"
```

`%%` produces a literal percent sign and **consumes no argument**. Do not confuse this with a data string `"An%"` passed to `%s`: a `%` inside an **argument value** is not interpreted as a format specifier again.

### `%n` vs `\n`

- `%n` in a template is the platform-appropriate line separator, typically `System.lineSeparator()`; consumes no argument.
- `\n` in a Java string literal is line feed `U+000A`, even when running on Windows.
- Text blocks are a special case: Java syntax normalizes line terminators in text block content to `\n` per text block rules.

If a receiving system requires a specific newline standard, use that exact standard; if printing text suited to the environment, `%n` is the natural choice.

### Misusing User Input as the Template String

```java
String username = "An%";
String greeting = "Xin chào %s".formatted(username);
```

This is safe regarding **format syntax**, because `username` is data inserted via `%s`: the `%` inside the value is not processed as a formatting code.

Conversely, do not place an arbitrary user-supplied string in the **receiver** position and call `.formatted(...)` on it if that data is just plain text: `%` characters may be interpreted as invalid format specifiers, and externally supplied width/precision values can also produce unexpected results.

**Safety boundary to remember:** `String.formatted` is **not** an HTML/JSON/SQL escaper or encoder. For SQL, use parameterized queries (`PreparedStatement`) instead of string concatenation or inserting `%s` into SQL statements. For HTML/JSON, use an appropriate encoder/serializer.

### Common Errors Table

| Symptom | Cause | Fix |
| --- | --- | --- |
| Called `formatted`, but template still has `%s` | `String` is immutable, return value ignored | Store or use the result of the call |
| Wrong output values | Arguments passed in wrong order | Check order or use `%1$s`, `%2$s` |
| `IllegalFormatConversionException` | Using `%d`, `%f` with incompatible data type | Convert data to the right type before formatting |
| `MissingFormatArgumentException` | Template references more arguments than passed | Supply missing arguments or fix specifiers |
| Template with literal `%` throws an error | Missing percent escape | Use `%%` in the template |
| Numbers show different commas/dots across machines | Different default FORMAT locale | Specify `Locale` with `String.format(Locale,...)` |
| Extra newline when printing text block | Text block already has trailing newline, used `println` | Check text block content and use `print` when appropriate |
| Thinking `formatted` uses `{x}` syntax | Confused formatting systems | Use `Formatter` `printf`-style specifiers |

## 9. Applying in Applications

### Reusing a Notification String Multiple Times

```java
String notification = "Học viên %s đã hoàn thành %s";
String first = notification.formatted("Lan", "Java");
String second = notification.formatted("Minh", "SQL");
```

The `notification` string is a **template defined once**, while `first` and `second` are two independent results. This is where the instance call shines: the template stays in a readable position, and the arguments sit right after `.formatted`.

### Multi-line Text Reports

```java
String report = """
        Học viên: %s
        Chủ đề: %s
        Kết quả: %s
        """.formatted("Mai", "Java", "Đạt");
```

The text block shows the report layout immediately, while `.formatted` fills in the values. If you want no trailing newline or different indentation, adjust how the text block is written; `.formatted` does not alter them automatically.

### Formatting Numbers in a Data Contract

```java
String amount = String.format(
        java.util.Locale.US, "%.2f", 1234.5);
```

The value is `1234.50`, independent of the machine's FORMAT locale. When stable output is required, the static call with an explicit locale is more appropriate than the instance `.formatted`.

The three snippets above are **code snippets** meant to be placed inside a valid Java method or block. They illustrate API usage, whereas Sections 4, 6, and 8 contain standalone programs with filenames/classes, compile commands, and stdout.

## 10. Self-Check Exercises and Solutions

**Exercise 1.** Create the string `Mã: JV-01; học viên: Bình`, where the template string is the receiver.

```java
String value = "Mã: %s; học viên: %s".formatted("JV-01", "Bình");
```

**Exercise 2.** Explain the result:

```java
String pattern = "Xin chào %s";
String result = pattern.formatted("An");
```

`pattern` has value `Xin chào %s`; `result` has value `Xin chào An`. `formatted` returns the formatted value and **does not mutate the receiver**.

**Exercise 3.** What does `"%2$s | %1$s".formatted("trái", "phải")` produce?

```text
phải | trái
```

**Exercise 4.** Which API should be used when you need `1,234.50` in US convention even if the program runs on a machine with a different locale?

```java
String fixed = String.format(java.util.Locale.US, "%,.2f", 1234.5);
```

Do not expect `"%,.2f".formatted(1234.5)` to preserve the same separators across all environments.

**Exercise 5.** Why is `"100%".formatted()` invalid and how should it be fixed?

The `%` sign starts a format specifier, but there is no conversion at the end of the template. Write `"100%%".formatted()`.

**Exercise 6.** Why can't `"SELECT ... '%s'".formatted(userInput)` be used to protect an SQL query?

Because `formatted` only substitutes text into the template; it **does not parameterize SQL** and does not guarantee context-appropriate escaping. Use `PreparedStatement` with typed parameter binding.

### Checklist

- [ ] I know the string before `.formatted` is the **receiver** and the **format string**.
- [ ] I understand the equivalence with `String.format(this, args)`.
- [ ] I use `%s`, `%d`, `%.2f`, width, index, `%%`, and `%n` properly.
- [ ] I understand `String` immutability and use the return value.
- [ ] I know how to call `.formatted` directly on a text block.
- [ ] I know how to specify locale via `String.format(Locale,...)` when fixed formatting is required.
- [ ] I can identify missing/wrong-type argument errors and avoid untrusted format templates.
- [ ] I do not confuse formatting with escaping or SQL parameterization.

## Official Documentation (Still Applicable)

1. [Oracle JDK 25 — `String` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `formatted(Object...)`, `format(...)`, and `String` immutability rules.
2. [Oracle JDK 25 — `java.util.Formatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): `%` syntax, conversions, width, precision, locale, and exceptions.
3. [Oracle JDK 25 — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): text blocks, indentation, and newlines.
4. [Oracle — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/): how to look up APIs for your active JDK version.

**Takeaway:** `"Xin chào %s".formatted("Mai")` means "format **this very string** with the supplied arguments." It is a stable, concise instance API, especially readable with text blocks. If the result requires a fixed locale, choose `String.format(Locale, template, args...)`.