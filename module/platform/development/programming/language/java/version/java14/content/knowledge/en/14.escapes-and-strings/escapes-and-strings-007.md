# `String.formatted` for Formatted Replacement Placeholders in Java

> **Scope:** This lesson belongs to **Java 14 → Escapes and Strings**, but covers **knowledge still applicable in current Java**. `String.formatted(Object... args)` has been an official API since **Java 15**, supported in Java 17+; it is not preview syntax and does **not** exist on a Java 14 runtime. Examples use Java 17+ without `--enable-preview`. The focus is writing placeholders per `java.util.Formatter` rules, especially **argument indexing** such as `%2$s`, `%1$d` and **reusing the previous argument** via `%<s`.

## 1. Learning Objectives

After this lesson, you can:

1. Use `template.formatted(args...)` to replace format placeholders in a `String` with values.
2. Explain the structure `%[argument_index$][flags][width][.precision]conversion`; identify conversion type, width, precision, and argument index.
3. Distinguish **ordinary (positional) indexing**, **explicit indexing** (`%2$s`), and **relative indexing** (`%<s`).
4. Print a literal percent sign with `%%`, a platform line break with `%n`, and avoid confusing them with Java escapes `\n` or `\r`.
5. Use `%s`, `%d`, `%f`, `%tF`, width, alignment, and precision with matching data types.
6. Understand that `String.formatted` uses the default FORMAT locale, and when to use `String.format(Locale, ...)` for deterministic output.
7. Read and fix `IllegalFormatException` errors caused by missing arguments, mismatched conversions, or invalid format strings.
8. Combine `formatted` with text blocks without treating `formatted` as an automatic escaping tool for SQL, HTML, or JSON.

## 2. What Is `String.formatted`?

`String.formatted(Object... args)` is an **instance method on `java.lang.String`**. It uses **the receiver string itself** as the *format string*, replaces format specifiers with the supplied arguments, and returns **a new `String`**.

```java
String template = "Xin chào %s, bạn có %d thông báo.";
String output = template.formatted("Lan", 3);

System.out.println(output);
```

Output:

```text
Xin chào Lan, bạn có 3 thông báo.
```

Here:

- `template` contains the **format specifiers** `%s` and `%d`.
- `"Lan"` is the first argument, converted to text by `%s`.
- `3` is the second argument, formatted as a decimal integer by `%d`.
- `formatted` does not modify `template`: `String` is immutable; `output` is the resulting string.

According to the Javadoc, calling:

```java
String result = template.formatted(a, b);
```

is equivalent to:

```java
String result = String.format(template, a, b);
```

Both use the **`java.util.Formatter` formatting system**. There are no new rules unique to `formatted`; valid specifiers and exceptions come from `Formatter`.

**API style differences:**

| Call style | Where the template sits | When to use |
| --- | --- | --- |
| `"Xin chào %s".formatted(name)` | Receiver string of the method | Concise code, especially with text blocks or inline literals. |
| `String.format("Xin chào %s", name)` | First parameter of the static method | Familiar style, natural when the template is a variable. |
| `String.format(Locale.ROOT, "%.2f", price)` | Static method with explicit locale | When formatting numbers/dates with a fixed locale. |

**There is no `template.formatted(Locale, args...)` overload to pick a locale.** If you need a specific locale for locale-sensitive conversions, use `String.format(Locale, template, args...)`. Passing a `Locale` into `args` merely makes it **an ordinary formatted argument**, without changing the formatter's locale.

## 3. Format Specifier Syntax

A typical specifier has the form:

```text
%[argument_index$][flags][width][.precision]conversion
```

Parts in square brackets are **optional**:

| Component | Example | Meaning |
| --- | --- | --- |
| `%` | `%s` | Starts a format specifier. |
| `argument_index$` | `%2$s` | Selects **the 2nd argument** (1-based). |
| `flags` | `%-8s`, `%04d` | Left alignment, zero-padding, or display modifiers per conversion. |
| `width` | `%8s` | **Minimum width** of the formatted field. |
| `.precision` | `%.2f`, `%.4s` | For floating-point: digits after decimal point; for `%s`: max character length per `Formatter` rules. |
| `conversion` | `s`, `d`, `f`, `x`, `tF` | Specifies **conversion type** and presentation. |

Example:

```java
String line = "[%1$-8s] [%2$04d]".formatted("Java", 7);
```

Output:

```text
[Java    ] [0007]
```

Breakdown:

- `%1$-8s` takes **argument 1** (`"Java"`), left-aligns with `-`, sets minimum width 8, and formats as a string.
- `%2$04d` takes **argument 2** (integer `7`), uses width 4, and pads with `0` on the left.

**Not every flag/width/precision works with every conversion.** For instance, precision does not apply to `%d`, and `%n` takes neither width nor arguments. `Formatter` enforces these constraints at runtime and throws an exception on violations.

## 4. Other Useful Supported Conversions

| Format specifier | Typical argument type | Illustrative result | Notes |
| --- | --- | --- | --- |
| `%s` | String, object, any value | `"%s".formatted("Java")` → `Java` | Converts to text, with special handling for `Formattable` and `null`. |
| `%S` | String or object | `"%S".formatted("java")` → `JAVA` | Uppercases per the active locale. |
| `%d` | `byte`, `short`, `int`, `long`, `BigInteger`, or boxed equivalents | `"%d".formatted(42)` → `42` | Does not accept a string `"42"` as an integer. |
| `%x` | Suitable integer type | `"%x".formatted(255)` → `ff` | Lowercase hex. |
| `%f` | `float`, `double`, `BigDecimal`, or boxed equivalents | `String.format(Locale.ROOT, "%.2f", 12.5)` → `12.50` | Depends on locale and precision. |
| `%b` | Boolean, object | `"%b".formatted(true)` → `true` | For non-null non-Boolean objects, always `true`. |
| `%c` | Character or valid code point | `"%c".formatted('A')` → `A` | Does not accept an arbitrary multi-character `String`. |
| `%tF` | Suitable date/time object like `LocalDate` | `2026-11-07` | ISO-like date `yyyy-MM-dd` per `Formatter` rules. |
| `%%` | **Takes no argument** | `"100%%".formatted()` → `100%` | Prints a literal percent sign. |
| `%n` | **Takes no argument** | Platform line separator | Equivalent to `System.lineSeparator()`, not necessarily LF. |

Locale-sensitive example values are written with `Locale.ROOT` when deterministic stdout is required. `%f` or grouping separators can produce different output if run under another default FORMAT locale.

**Note on numbers:** `%d`, `%f`, `%x` do not mean "Java will try to parse any argument." `Formatter` never converts `"7"` to `7` for `%d`. If data arrives as text, parse and validate it before passing it to the formatter.

## 5. Three Ways to Reference Argument Positions

This is the core of **formatted replacement placeholders**. `Formatter` has three argument-selection mechanisms:

### 5.1. Ordinary Indexing — By Order of Appearance

```java
String result = "%s có %d điểm".formatted("Lan", 12);
```

Ordinary specifiers omit an index:

- the first `%s` uses argument 1;
- the next `%d` uses argument 2.

Output:

```text
Lan có 12 điểm
```

If you swap the argument order to `(12, "Lan")`, `%s` can print `12` while `%d` receives a `String` and throws an exception. The Java compiler does not check conversion-to-varargs type compatibility at compile time; `Formatter` checks it at runtime.

### 5.2. Explicit Indexing — Selecting Parameters via `N$`

Indices are **1-based**, not 0-based:

```java
String result = "thứ hai=%2$s, thứ nhất=%1$s".formatted("A", "B");
```

Output:

```text
thứ hai=B, thứ nhất=A
```

When reordering words or translating sentences across languages, explicit indexing lets you pick the right argument without changing method signatures or parameter order:

```java
String vi = "%1$s đã gửi %2$d tài liệu".formatted("Mai", 3);
String en = "%1$s submitted %2$d documents".formatted("Mai", 3);
```

Both keep **argument 1 as the person** and **argument 2 as the count**. If a translation needs `%2$d` before `%1$s`, the new format string can reorder them without swapping arguments at the call site.

One argument can appear multiple times:

```java
String result = "%1$s / %1$s / %2$s".formatted("left", "right");
```

Output:

```text
left / left / right
```

**Common mistake:** writing `%0$s`. Valid argument indices start at 1; 0 is invalid. An index higher than the number of supplied arguments throws `MissingFormatArgumentException`.

### 5.3. Relative Indexing — `%<s` Reuses the Previous Argument

The **`<`** flag lets the current specifier reuse **the argument used by the preceding argument-taking specifier**:

```java
String result =
        "id=%1$s, again=%<s, upper=%<S".formatted("ab-7");
```

Output:

```text
id=ab-7, again=ab-7, upper=AB-7
```

Here:

- `%1$s` uses argument 1;
- `%<s` reuses that argument;
- `%<S` still reuses that argument, formatted in uppercase.

Another example:

```java
String result =
        "second=%2$s, first=%1$s, again=%<s".formatted("A", "B");
```

Output:

```text
second=B, first=A, again=A
```

The final specifier reuses **`%1$s` immediately before it**, so the result is `A`, not `B`. `%<s` does **not** mean "always use argument 1"; it is relative to the argument of the **preceding specifier**.

**Important:** `<` applies only to conversions that take an argument. You cannot start a format string with `%<s` when there is no previous argument to reuse; `Formatter` will report a missing argument.

### 5.4. Mixing Explicit and Ordinary Indexing Has Its Own Rule

Per the `Formatter` Javadoc, **ordinary** indices are counted sequentially **independently** of specifiers with explicit indices.

```java
String mixed = "[%2$s|%s|%<s|%s]".formatted("A", "B");
```

Output:

```text
[B|A|A|B]
```

Step-by-step analysis:

1. `%2$s` takes argument 2 → `B`.
2. The first ordinary `%s` takes argument 1 → `A`, **without** jumping to argument 3 just because `%2$s` already appeared.
3. `%<s` repeats the argument used by the previous specifier → `A`.
4. The second ordinary `%s` takes argument 2 → `B`.

This rule is valid, though confusing when editing templates. **Recommendation:** in complex templates, stick to one clear indexing strategy; if arguments repeat or reorder frequently, use `%1$s`/`%2$s` throughout rather than mixing, even though `Formatter` permits it.

## 6. `%%` and `%n` Consume No Arguments

### 6.1. Writing a Literal Percent Sign

`%` begins a format specifier. If a format string needs a percent sign **as literal text**, write `%%`:

```java
String ratio = "Tiến độ: %d%%".formatted(75);
```

Output:

```text
Tiến độ: 75%
```

Here:

- `%d` consumes `75`;
- `%%` produces one `%` character and **consumes no argument**.

Contrast with a percent sign **inside an already-substituted argument**:

```java
String value = "Tiến độ: %s".formatted("75%");
```

The output is also `Tiến độ: 75%`. `Formatter` **does not run a second parse pass** on `%` characters inside the argument `"75%"`. Only the **format string** is parsed for placeholders.

**Wrong example:** `"Tiến độ 75%".formatted()` can throw `IllegalFormatException` because the lone `%` at the end of the template is not a complete conversion. Write `"Tiến độ 75%%".formatted()` or use a plain string without formatting.

### 6.2. `%n` — Platform Newline, Not the `\n` Escape

In `Formatter`, `%n` inserts the **system line separator**, matching `System.lineSeparator()`.

```java
String message = "first%nsecond".formatted();
boolean same = message.equals(
        "first" + System.lineSeparator() + "second");
System.out.println(same);
```

Output on any compliant Java platform:

```text
true
```

Do not assert that `"first%nsecond".formatted()` always equals `"first\nsecond"`: on many environments `%n` is LF, whereas elsewhere it may be CRLF.

`%n` is a **format conversion**, not a Java escape; conversely, `\n` is converted to LF by Java's lexer/escape processing directly in the string literal:

```java
String platform = "A%nB".formatted();
String fixedLf = "A\nB".formatted();
```

The two values may match or differ depending on the platform. If a protocol requires **fixed LF**, use `\n`. If you want platform-native line breaks in user-facing text messages, `%n` may be appropriate.

**Do not write `%1$n` or `%5n`:** `%n` does not take an argument index, width, or precision like argument-bearing conversions; using unsupported components triggers a `Formatter` exception.

## 7. Distinguishing `%` from Java String `\`

A format string is already a **valid `String` before `formatted` is called**. Thus there are two separate processing layers:

1. **Java processes the literal/text block**: escapes like `\n`, `\r`, `\t`, `\\`, and text block rules.
2. **Formatter processes the runtime format string**: finds `%s`, `%d`, `%2$s`, `%%`, `%n` and consumes the matching arguments.

| Source syntax | Processing layer | Resulting value |
| --- | --- | --- |
| `"\n"` | Java escape | Fixed LF `U+000A` |
| `"\r\n"` | Java escape | CR then LF |
| `"\\n"` | Java escape | Backslash and `n`, not LF |
| `"%n".formatted()` | Formatter | Platform line separator |
| `"%%".formatted()` | Formatter | Literal `%` character |
| `"%s".formatted("A")` | Formatter | `A` |
| `"\\%s".formatted("A")` | Java turns `\\` into backslash; Formatter handles `%s` | Backslash then `A` |

**Do not use `\%`** to escape a percent sign: `\%` is not a valid escape in Java string literals. Inside a **format string**, a literal percent sign requires `%%`.

**Do not mechanically substitute `String.replace("%s", ...)` for a formatter.** `replace` only performs literal substring substitution and understands neither type conversions, width, precision, argument indexing, `%%`, nor `%n`. Pick `replace` when the problem is truly literal text replacement; pick `formatted` when you want the `Formatter` contract.

## 8. `formatted` with Text Blocks

Text blocks are convenient for multiline templates. The compiler produces the text block's `String` value **first**; the `formatted` call substitutes placeholders **afterward**, at runtime.

```java
String template = """
        Name: %s
        Quantity: %03d
        Status: %s
        """;

String output = template.formatted("Mai", 7, "READY");
```

Equivalent value:

```java
"Name: Mai\nQuantity: 007\nStatus: READY\n"
```

If the closing delimiter `"""` sits on its own line, the text block usually has **a trailing LF**. If a format specifier sits inside the text block, it is replaced inside that multiline string; the text block's line-ending normalization and indentation stripping do not re-run after `formatted`.

### 8.1. Why Processing Order Matters

```text
Text block source containing %s, %d, etc.
            |
            v
Compiler: normalize line terminators / stripIndent / translate escapes
            |
            v
Runtime template String containing %s, %d characters
            |
            v
template.formatted(arguments)
            |
            v
New String containing formatted values
```

Because of this order, an argument `"A\nB"` can introduce a newline into `%s`'s output **after** the original text block already stripped indentation. No compiler step re-indents inserted content. If multiline inserted data needs indentation, normalize/indent the argument or use a suitable formatting helper.

### 8.2. Literal Percent Signs in Templates

```java
String template = """
        Completion: %d%%
        """;

String output = template.formatted(75);
```

Value:

```java
"Completion: 75%\n"
```

If a text block contains CSS, SQL, or text with many literal percent signs, inspect every `%` character **in the template**. Non-specifier `%` characters must be escaped as `%%` if the format string goes through `Formatter`. Avoid calling `formatted` unnecessarily on text blocks whose percent signs are not meant for formatting.

## 9. Complete Java 17+ Program with Deterministic Stdout

Save the file as **`FormattedPositionsDemo.java`**:

```java
import java.time.LocalDate;
import java.util.Locale;

public class FormattedPositionsDemo {
    static String visible(String text) {
        return text.replace("\r", "<CR>")
                   .replace("\n", "<LF>");
    }

    public static void main(String[] args) {
        String template = "Hello, %s!";
        String greeting = template.formatted("Mai");
        System.out.println("greeting=" + greeting);
        System.out.println("template=" + template);

        System.out.println("number=" + "code=%04d".formatted(7));
        System.out.println("percent=" + "progress=%d%%".formatted(75));
        System.out.println("position=" +
                "second=%2$s / first=%1$s / repeated=%<s"
                        .formatted("A", "B"));
        System.out.println("mixed=" +
                "[%2$s|%s|%<s|%s]".formatted("A", "B"));

        String card = """
                name=%s
                count=%d
                """.formatted("Mai", 2);
        System.out.println("block=" + visible(card));

        // Specify locale explicitly for floating-point/date examples.
        System.out.println("fixed-locale=" +
                String.format(Locale.ROOT, "price=%.2f", 12.5));
        System.out.println("date=" +
                String.format(Locale.ROOT, "%tF",
                        LocalDate.of(2026, 11, 7)));

        String platform = "A%nB".formatted();
        System.out.println("platform=" +
                platform.equals("A" + System.lineSeparator() + "B"));

        System.out.println("argument-percent=" +
                "value=%s".formatted("50%"));
        System.out.println("literal-percent=" +
                "100%%".formatted());
    }
}
```

Compile and run with JDK 17+ supporting `--release 17`:

```bash
javac --release 17 FormattedPositionsDemo.java
java FormattedPositionsDemo
```

**Stdout:**

```text
greeting=Hello, Mai!
template=Hello, %s!
number=code=0007
percent=progress=75%
position=second=B / first=A / repeated=A
mixed=[B|A|A|B]
block=name=Mai<LF>count=2<LF>
fixed-locale=price=12.50
date=2026-11-07
platform=true
argument-percent=value=50%
literal-percent=100%
```

**Checking each point:**

1. `greeting` is the newly formatted string, while `template` still holds `%s`.
2. `%04d` renders `7` with width 4, padded with three `0` characters.
3. `%d%%` prints `75` followed by a literal `%`; `%%` consumes no argument.
4. In `position`, `%2$s` picks `B`, `%1$s` picks `A`, and `%<s` repeats the just-used argument: `A`.
5. In `mixed`, ordinary indexing runs independently of explicit indexing, yielding `[B|A|A|B]`.
6. `card` is a text block with a trailing physical LF; `visible` replaces control characters with `<LF>` tags so output does not depend on terminal rendering.
7. `fixed-locale` and `date` use `Locale.ROOT`, making them independent of the machine's default locale.
8. `platform` checks only a boolean equality, avoiding the assumption that the OS newline is always a single `\n`.
9. The percent sign inside argument `"50%"` is not re-parsed; `100%%` in the template requires two `%` characters to print one.

**Why not use `"%.2f".formatted(12.5)` with fixed stdout?** Because `formatted` uses the default FORMAT locale. On a machine using a comma as decimal separator, the output would differ from a dot. The program deliberately uses `String.format(Locale.ROOT, ...)` for locale-sensitive portions to guarantee predictable output.

## 10. Locale: Difference Between `formatted` and `String.format(Locale, ...)`

By default, `String.formatted(...)` delegates to `String.format(String, Object...)`, and that locale-free overload uses the Java environment's default **`Locale.Category.FORMAT`** locale. This affects several formats:

- `%,d` may use locale-specific grouping separators.
- `%.2f` may use a comma or a dot as the decimal separator.
- Certain date/time formats and uppercase conversions also depend on locale.
- Number formatting conventions can vary across languages and countries.

Example:

```java
import java.util.Locale;

class LocaleExample {
    static String formatPrice(double value) {
        return String.format(Locale.ROOT, "price=%.2f", value);
    }
}
```

This is an **illustrative class** without `main`. With `value = 12.5`, the result is `price=12.50` under `Locale.ROOT`. When formatting for end users, pick their specific locale, such as `Locale.forLanguageTag("vi-VN")`; when producing machine-readable or test-matched text, pick the locale specified by the **format contract**.

**Do not call `Locale.setDefault(...)` just to force one `formatted` call to emit a dot**: changing the default locale affects other parts of the application. If you need a specific locale, call the overload taking an explicit locale.

**Do not confuse `Locale.ROOT` with universal protocol safety.** Always verify the exact format required by the target, including separators, precision, rounding, encoding, and newlines.

## 11. Argument Types, `null`, and Runtime Errors

`Formatter` validates formatting at runtime. The errors below are common when placeholder counts or argument types do not match the template.

| Format string and arguments | Result | Explanation |
| --- | --- | --- |
| `"%s %d".formatted("A", 2)` | `A 2` | Conversion and argument count match. |
| `"%s %s".formatted("A")` | `MissingFormatArgumentException` | Missing argument for the second `%s`. |
| `"%d".formatted("7")` | `IllegalFormatConversionException` | `%d` does not accept a `String` as an integer. |
| `"%f".formatted(7)` | `IllegalFormatConversionException` | `int` is not in the `%f` floating-point conversion group. |
| `"%1$s %1$s".formatted("A")` | `A A` | One argument used multiple times. |
| `"x".formatted(1, 2)` | `x` | Extra unreferenced arguments are ignored. |
| `"100%%".formatted()` | `100%` | `%%` needs no argument. |
| `"x=%s".formatted((Object) null)` | `x=null` | Cast ensures passing **one null argument**, not a null varargs array. |

`IllegalFormatException` is the superclass for many `Formatter` syntax/argument errors, including `MissingFormatArgumentException` and `IllegalFormatConversionException`.

Do not write `"x=%s".formatted(null)` to pass a single `null` argument without checking overload/varargs resolution. With `Object...` varargs, an uncast `null` can be interpreted as a **null arguments array**, rather than a single null element as intended. Write `.formatted((Object) null)` or `.formatted(new Object[]{null})` to make the intent explicit.

### 11.1. Controlled Error-Inspection Program

Save as **`FormattedErrorsDemo.java`**:

```java
import java.util.IllegalFormatConversionException;
import java.util.IllegalFormatException;
import java.util.MissingFormatArgumentException;

public class FormattedErrorsDemo {
    public static void main(String[] args) {
        try {
            "%d".formatted("7");
        } catch (IllegalFormatConversionException e) {
            System.out.println("type-error=true");
        }

        try {
            "%s/%s".formatted("one");
        } catch (MissingFormatArgumentException e) {
            System.out.println("missing-argument=true");
        }

        try {
            "100%".formatted();
        } catch (IllegalFormatException e) {
            System.out.println("invalid-percent=true");
        }

        System.out.println("null=" +
                "value=%s".formatted((Object) null));
        System.out.println("extra=" +
                "value=%s".formatted("A", "unused"));
    }
}
```

```bash
javac --release 17 FormattedErrorsDemo.java
java FormattedErrorsDemo
```

**Stdout:**

```text
type-error=true
missing-argument=true
invalid-percent=true
null=value=null
extra=value=A
```

This snippet does **not** recommend blindly swallowing errors in production code; it intentionally catches these exceptions to demonstrate how to recognize `Formatter` errors. In real applications, ensure templates are tested and inputs are validated before calling. Never use `catch (Exception)` to turn programming errors into a fake "OK" string.

### 11.2. When to Pass Typed Arguments Instead of `%s` Everywhere?

Using `%s` for every input may still produce output, but forfeits the compiler/test ability to catch semantic data mismatches. If a field has a contract such as "quantity is an integer" or "price rounded to two decimals", use the matching conversion and pass the right type.

Example:

```java
String quantity = "12";
int parsed = Integer.parseInt(quantity);
String message = "count=%d".formatted(parsed);
```

This is an **illustrative snippet inside a method**, not a file with `main`. `Integer.parseInt` can throw `NumberFormatException` if the input is malformed. For untrusted data, validate/handle parsing separately before formatting.

## 12. Formatting Dates, Times, and Numbers Intentionally

### 12.1. Dates with `%tF`

`Formatter` includes **date/time conversions**. `%tF` is one example:

```java
import java.time.LocalDate;
import java.util.Locale;

class DateExample {
    static String isoDate(LocalDate date) {
        return String.format(Locale.ROOT, "%tF", date);
    }
}
```

With `date = LocalDate.of(2026, 11, 7)`, the result is `2026-11-07`. `LocalDate` is a `TemporalAccessor` compatible with the date/time conversions supported by `Formatter`.

You can also call:

```java
String text = "date=%tF".formatted(
        java.time.LocalDate.of(2026, 11, 7));
```

This is valid, though when relying on the default locale, avoid treating locale-dependent displays like month or weekday names across machines as golden outputs unless the project pins the locale.

**Do not confuse `%tF` with `%f`:** `t` is the date/time prefix and `F` is its format suffix, whereas `f` is the floating-point conversion.

### 12.2. Width and Precision Do Not Change the Underlying Value

```java
String id = "id=[%04d]".formatted(7);
String item = "item=[%-6s]".formatted("AB");
```

Values:

```text
id=[0007]
item=[AB    ]
```

Adding padding changes only the resulting string, not the number `7` or the object `"AB"`.

For floating-point numbers, precision controls only **output presentation**; it is not business-logic rounding of source data:

```java
double original = 12.345;
String view = String.format(
        java.util.Locale.ROOT, "value=%.2f", original);
```

`original` remains `12.345`; `view` is the string formatted to precision 2. In financial logic requiring exact currency/rounding rules, use proper numeric types and APIs (such as `BigDecimal` or `NumberFormat` per policy) rather than deriving values back from formatted text.

## 13. `formatted` Is Neither Named Interpolation Nor Safe Escaping

### 13.1. No Automatic Named Placeholders

`String.formatted` understands specifiers like `%1$s` and `%2$d`; it **does not resolve variable names** from source code:

```java
String name = "Lan";
String text = "Hello, %s".formatted(name);
```

This is valid. Conversely, a string containing custom name notation like `{name}` is **not** recognized by `formatted` or replaced with the local variable `name`. It stays literal text since it is not a `Formatter` specifier.

If your project needs named templates, use a suitable template engine/library or your own name-mapping mechanism instead of calling `formatted` expecting variable names to be substituted.

### 13.2. No HTML, JSON, SQL, or URL Escaping

`%s` turns an argument into text, which **does not mean it is escaped for the target context**. Example:

```java
String userText = "<b>hello</b>";
String html = "<p>%s</p>".formatted(userText);
```

The value of `html` contains the literal markup `<b>hello</b>`. It does not automatically turn into safe HTML text. For HTML, apply context-appropriate escaping; for JSON, use a JSON serializer; for URLs, apply proper URL encoding; for parameterized SQL, prefer **`PreparedStatement` with bind parameters** over building SQL directly with `formatted`.

In particular, using user-supplied input as the **format string** can cause invalid specifier errors, unexpected output, or excessive resource usage via huge width/precision values. Keep the template application-controlled; pass user data only as validated **arguments**.

### 13.3. Formats Once, Does Not Recurse Into Arguments

```java
String payload = "%1$s".formatted("%d");
```

The result is the literal characters `%d`, not a second formatting pass. After inserting an argument, `Formatter` does not re-parse the argument's content as a new format string. If your program calls `formatted` a second time on the output, that is **a separate call** initiated by the program, carrying the risk of interpreting data contents as format specifiers.

## 14. Comparison with Other String-Building Approaches

| Approach | Suitable when | Caveats |
| --- | --- | --- |
| `"Hello " + name` | Concatenating a few simple values | No positional specifiers, width, or precision. |
| `"Hello %s".formatted(name)` | Simple templates or text blocks containing placeholders | Uses default FORMAT locale for locale-sensitive conversions. |
| `String.format(locale, template, args)` | You want a fixed or user-selected locale | Uses the same `Formatter` specifier rules. |
| `StringBuilder.append(...)` | Building strings incrementally across many steps/loops | No built-in `Formatter` syntax unless paired with a `Formatter`. |
| `MessageFormat` | Localized templates using `java.text` argument indices | **Different syntax from `Formatter`**; do not mechanically swap `%s` or `%d`. |
| `NumberFormat` / `DateTimeFormatter` | Formatting numbers/dates under specialized policies | Separate contracts; requires choosing locale/format. |

`formatted` is not automatically better than every alternative. For one or two simple concatenations, `+` is very readable. For multi-placeholder templates with number formatting, explicit indexing, or text blocks, `formatted` expresses intent cleanly.

## 15. How to Review Templates with Many Placeholders

Before merging code using `formatted`, verify:

1. **List all specifiers**: do `%s`, `%d`, `%.2f`, `%tF`, `%%`, `%n` match the intended semantics?
2. **Check indices**: `%1$s` is 1-based; which specifier's argument is `%<s` actually reusing?
3. **Count arguments**: are there enough for all argument-taking specifiers? `%%` and `%n` do not consume arguments.
4. **Check types**: is the argument for `%d` truly an integer, and for `%f` a supported floating-point type?
5. **Check locale**: do golden tests or protocols require specific decimal points, grouping, month names, or dates? If so, use `String.format(Locale, ...)`.
6. **Check newlines**: `%n` is platform-dependent; `\n` is fixed LF; text blocks already contain physical LF after compiler normalization. Avoid unintended newlines.
7. **Check literal percent signs**: does the template have `%` outside placeholders? Write `%%`.
8. **Check untrusted input**: never use user input as the format string; never treat `%s` as injection protection.
9. **Test representative cases**: single argument, multiple arguments, reordered positions, repeated arguments, `%` inside data, `null`, negative numbers, and missing/wrong-type cases.
10. **Target the right Java release**: `formatted` was added in Java 15; use stable Java 17+ as required by the lesson, and do not assume Java 14 runtime already has this API.

## 16. Self-Check Exercises

### Exercise 1 — Explicit Indexing

```java
String r = "%2$s-%1$s-%2$s".formatted("ONE", "TWO");
System.out.println(r);
```

**Answer:** `TWO-ONE-TWO`. `%2$s` uses the second argument, `%1$s` uses the first; one argument may appear multiple times.

### Exercise 2 — Reusing with `%<s`

```java
String r = "A=%2$s; B=%1$s; C=%<s".formatted("x", "y");
System.out.println(r);
```

**Answer:** `A=y; B=x; C=x`. `%<s` reuses the argument of the immediately preceding specifier, `%1$s`.

### Exercise 3 — Mixing Ordinary and Explicit Indices

```java
String r = "%2$s|%s|%<s|%s".formatted("x", "y");
System.out.println(r);
```

**Answer:** `y|x|x|y`. Ordinary indexing keeps its own counter and does not advance past explicit indices.

### Exercise 4 — Percent Signs and Argument Counts

```java
String r = "%d%% finished".formatted(90);
System.out.println(r);
```

**Answer:** `90% finished`. Only `%d` requires an argument; `%%` produces one literal percent sign.

### Exercise 5 — How Does `%n` Differ from `\n`?

**Answer:** `%n` is a `Formatter` conversion producing the line separator from `System.lineSeparator()`. `\n` is a Java escape producing fixed LF `U+000A`. On some OSes both values match, though you must not assume they always do.

### Exercise 6 — Predict the Error on Mismatched Type

```java
String r = "count=%d".formatted("10");
```

**Answer:** At runtime it throws `IllegalFormatConversionException` because `%d` does not auto-parse the `String` `"10"`. If a number is needed, parse/validate before formatting.

### Exercise 7 — Text Blocks and Trailing Newline

```java
String r = """
        user=%s
        """.formatted("An");
System.out.println(r.equals("user=An\n"));
```

**Answer:** `true`. The text block has a trailing LF because the closing delimiter is on its own line; `formatted` only replaces `%s` with `"An"` without stripping the newline.

### Exercise 8 — What If an Argument Contains `%`?

```java
String r = "data=%s".formatted("A%B");
System.out.println(r);
```

**Answer:** `data=A%B`. A `%` inside an argument is not re-parsed as a specifier; it is not the `format string`.

### Exercise 9 — Conversions Needing `Locale`

```java
String a = "%.2f".formatted(12.5);
String b = String.format(java.util.Locale.ROOT, "%.2f", 12.5);
```

**Answer:** `b` is `12.50`. For `a`, the decimal separator can vary with the default FORMAT locale; do not assert it is always `12.50` across all machines.

### Exercise 10 — Passing `null` as a Single Argument

```java
String r = "arg=%s".formatted((Object) null);
System.out.println(r);
```

**Answer:** `arg=null`. Casting `(Object) null` clarifies that this is **one element** in varargs, rather than a null `Object[]` array reference.

## 17. Official Documentation Still Applicable

1. [Javadoc Java SE 25 — `String.formatted(Object... args)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#formatted(java.lang.Object...)): instance method contract using the current `String` as the format string, equivalent to `String.format(this, args)`.
2. [Javadoc Java SE 25 — `String.format`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...)): formatting under default FORMAT locale, `Formatter` exceptions, and locale-taking overloads.
3. [Javadoc Java SE 25 — `java.util.Formatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): specifier syntax, conversions, width/precision, explicit/relative/ordinary argument indices, `%%`, and `%n`.
4. [Javadoc Java SE 25 — `java.util.Locale`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): default locale, `FORMAT` category, and choosing locales explicitly.
5. [JLS Java SE 25 — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): when using multiline format strings via text blocks, order of normalizing line endings, indentation, and escapes.
6. [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks are standard syntax since Java 15; use a JDK supporting the target release.
7. [Java SE 17 API — `String.formatted`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#formatted(java.lang.Object...)): reference matching the `javac --release 17` commands in this lesson.

**Remember:** `String.formatted` is a convenient way to invoke **`Formatter`** on an existing `String`. Replacement placeholders can use positional order (`%s`, `%d`), **explicit indices** (`%2$s`, `%1$s`), or **argument reuse** (`%<s`). Use `%%` for literal percent signs and `%n` for platform newlines; use `String.format(Locale, ...)` when a specific locale is required. Always check argument counts and types, and **never treat string formatting as an escaping mechanism for untrusted data**.
