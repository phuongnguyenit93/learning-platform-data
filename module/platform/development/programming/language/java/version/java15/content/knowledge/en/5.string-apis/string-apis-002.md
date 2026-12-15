# Placeholders, Argument Indices, and Argument Types in Java 15+ String APIs

## 1. The Problem: Inserting Values into a String Template

When you need to build messages, report lines, or display text with multiple changing values, Java lets you put **placeholders** inside a *format string* and pass the corresponding arguments. Since **Java 15**, the instance method `String.formatted(Object... args)` has been an official API; it remains supported in modern Java.

~~~java
String name = "Lan";
int quantity = 7;

String message = "Hello %s, quantity=%d".formatted(name, quantity);
// message is "Hello Lan, quantity=7"
~~~

Here `%s` and `%d` are **format specifiers**. `name` and `quantity` are **format arguments**. The formatter replaces each specifier with the representation of the argument according to its corresponding rules.

Two basic ways to call it:

~~~java
String a = "User=%s, count=%d".formatted("Lan", 7); // Java 15+
String b = String.format("User=%s, count=%d", "Lan", 7);
~~~

Both `a` and `b` are `"User=Lan, count=7"`. According to the API documentation, `pattern.formatted(args)` is equivalent to `String.format(pattern, args)`. Both use `java.util.Formatter` formatting rules and return **a new `String`**, leaving the template string unmodified. Primitive arguments such as `int` are autoboxed when passed via `Object...`.

## 2. Structure of a Placeholder

General form of most format specifiers:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

The square brackets in the line above denote **optional components**, not characters to type into a Java string.

| Component | Role | Example |
| --- | --- | --- |
| `%` | Starts the format specifier | `%s` |
| `argument_index$` | Selects argument by position, **1-based** | `%2$s` selects the second argument |
| `flags` | Controls presentation: left-align, add sign, zero-pad, etc. | `%-8s`, `%05d` |
| `width` | Minimum output width | `%8s` |
| `.precision` | Precision; meaning varies by conversion | `%.2f`, `%.3s` |
| `conversion` | Determines the formatting type | `s`, `d`, `f`, `tF` |

For example, `%2$-10.3s` means: select the **second argument**; format as string (`s`); at most three characters (`.3`); pad with spaces to at least ten characters (`10`); left-align (`-`).

~~~java
String result = String.format("|%2$-10.3s|", "ignored", "Long");
// result is "|Lon       |"
~~~

Not every flag, width, or precision is valid for every conversion. For instance, `%.2f` means rounding a floating-point representation to two decimal places, whereas `%.2d` is **invalid** because `d` does not support precision.

## 3. Conversions and Argument Types

Choose the conversion based on **the actual type of value passed**, not just how the digits look visually.

| Placeholder | Compatible Argument Type / Meaning | Example and Result |
| --- | --- | --- |
| `%s` / `%S` | Any object: string representation; `S` uppercases per locale | `"%s".formatted("Lan")` → `Lan` |
| `%b` / `%B` | Boolean; if non-`Boolean`, `null` → `false`, non-`null` → `true` | `"%b".formatted(false)` → `false` |
| `%d` | Decimal integer: `byte`, `short`, `int`, `long`, `BigInteger` (and corresponding wrappers) | `"%d".formatted(42)` → `42` |
| `%x` / `%X` | Integer in hexadecimal (supported integral types) | `"%x".formatted(255)` → `ff` |
| `%o` | Integer in octal | `"%o".formatted(8)` → `10` |
| `%f` | Decimal floating-point: `float`, `double`, `BigDecimal` | `String.format(Locale.ROOT, "%.2f", 12.5)` → `12.50` |
| `%e` / `%g` | Scientific notation / general floating-point format | `String.format(Locale.ROOT, "%.1e", 12.5)` → `1.3e+01` |
| `%c` / `%C` | `char` character or valid integer Unicode code point | `"%c".formatted('A')` → `A` |
| `%tF` | Date in year-month-day format; date/time argument must support required fields, e.g., `LocalDate` | `String.format(Locale.ROOT, "%tF", LocalDate.of(2026, 11, 8))` → `2026-11-08` |
| `%%` | Literal `%` sign in output; **consumes no argument** | `"rate=50%%".formatted()` → `rate=50%` |
| `%n` | Platform line separator; **consumes no argument** | `"A%nB".formatted()` has two lines |

In the table, `Locale` is in `java.util.Locale` and `LocalDate` is in `java.time.LocalDate`; standalone examples require the corresponding imports.

**Three common type misconceptions:**

- `%s` can accept a number and invoke its string representation, but doing so does not apply the numeric rules of `%d` or `%f`.
- `%d` **does not automatically convert** a `String` containing `"7"` into an integer; `"%d".formatted("7")` throws `IllegalFormatConversionException`. Pass `7` or parse the string with `Integer.parseInt` when the input is truly valid numeric text.
- `%f` **does not accept `Integer`** merely because an integer can be represented as a real number; pass `7.0` if floating-point format is needed. For monetary amounts requiring decimal precision, consider `BigDecimal` and appropriate rounding rules.

`%b` is also not a "truthiness check" for arbitrary objects: for any non-null object other than `Boolean`, the result is `true`, even if it is the string `"false"`.

## 4. Argument Indexing: Ordinary, Explicit, and Relative

### 4.1. Ordinary Indexing

When no index is declared, each specifier consumes arguments in order of appearance:

~~~java
String text = "%s has %d items".formatted("Lan", 3);
// "Lan has 3 items"
~~~

In this example, `%s` uses the first argument and `%d` uses the second. If more arguments are provided than needed, the extra arguments are ignored.

### 4.2. Explicit Indexing: `1$`, `2$`, …

Place `n$` immediately after `%` to select an argument by **1-based index**:

~~~java
String text = "%2$s - %1$s - %2$s".formatted("one", "two");
// "two - one - two"
~~~

- `%2$s` selects `"two"`.
- `%1$s` selects `"one"`.
- `%2$s` reuses the second argument without **passing it a second time**.

The same argument can be used with multiple different representations if all conversions are compatible:

~~~java
String text = "%1$d (hex=%1$x)".formatted(255);
// "255 (hex=ff)"
~~~

### 4.3. Relative Indexing: `<` Reuses the Previous Argument

The `<` flag (e.g., `%<s`, `%<.1f`) reuses **the argument referenced by the preceding argument-taking format specifier**:

~~~java
String text = "%s/%s/%<s".formatted("A", "B");
// "A/B/B"
~~~

`%<s` is a new specifier, yet it reuses `"B"`. If `<` appears with no preceding argument to reuse, Java throws `MissingFormatArgumentException`.

Precision and conversion are still applied according to the new specifier:

~~~java
String text = String.format(Locale.ROOT,
        "price=%1$.2f; again=%<.1f", 12.5);
// "price=12.50; again=12.5"
~~~

### 4.4. Be Careful When Mixing All Three Indexing Modes

**Ordinary indices are counted independently** of explicit and relative indices; they do not simply "continue from the argument just used." Consider:

~~~java
String text = "%2$s|%s|%<s|%s".formatted("A", "B", "C");
// "B|A|A|B"
~~~

Step-by-step explanation:

1. `%2$s` → argument 2: `B`.
2. `%s` → **first ordinary** specifier: argument 1: `A`.
3. `%<s` → reuses the previous specifier's argument: `A`.
4. `%s` → **second ordinary** specifier: argument 2: `B`.

Argument `C` is unused. In complex templates, prefer using explicit indices consistently so readers do not have to recalculate positions.

**`%%` and `%n` neither take nor consume arguments.** A literal `%` character in a template must be written as `%%`; writing a single `%` can cause Java to treat it as invalid format syntax.

## 5. Flags, Width, Precision, and Locale

Options are applied **after selecting the right argument**:

~~~java
String left = String.format("|%-8s|", "Lan");   // "|Lan     |"
String zeros = String.format("%05d", 7);       // "00007"
String decimal = String.format(Locale.ROOT, "%.2f", 12.5); // "12.50"
~~~

- `width` is the **minimum width**, not an upper limit. Use `-` to left-align; default is usually right-aligned when width is set.
- Precision on `%s` can cap the number of characters displayed, e.g., `%.3s` with `"Long"` produces `"Lon"`. Precision on `%f` controls digits after the decimal point. For `%d`, precision is unsupported.
- Flag `0` zero-pads compatible numeric types; `,` requests locale-specific digit grouping; do not apply them arbitrarily to strings.
- `String.formatted(...)` uses the environment's **default format locale**, just like `String.format(pattern, args)`. This can change the decimal point, thousands grouping, or day names.
- When you need consistent numeric output across machines, use `String.format(Locale.ROOT, pattern, args)` or the locale specified by business requirements. **`String.formatted` has no overload taking a `Locale`**.
- `%n` produces the OS-specific line separator. When a protocol specifically requires LF (`\n`), use LF intentionally instead of assuming `%n` is always LF.

## 6. Complete Example: Java 17+ and Actual Output

Create a file **`FormatArgumentsDemo.java`**:

~~~java
import java.time.LocalDate;
import java.util.IllegalFormatException;
import java.util.Locale;

public class FormatArgumentsDemo {
    public static void main(String[] args) {
        String name = "Lan";
        int quantity = 7;
        double unitPrice = 12.5;

        System.out.println("Hello %s, quantity=%d".formatted(name, quantity));
        System.out.println("%2$s - %1$s - %2$s".formatted("one", "two"));
        System.out.println("%s/%s/%<s".formatted("A", "B"));
        System.out.println("%2$s|%s|%<s|%s".formatted("A", "B", "C"));
        System.out.println(String.format(Locale.ROOT, "price=%1$.2f; again=%<.1f", unitPrice));
        System.out.println(String.format(Locale.ROOT, "|%1$-8s|%2$05d|", name, quantity));
        System.out.println("percent=%%, ok=%b, hex=%x".formatted(true, 255));
        System.out.println("null=%s".formatted((Object) null));
        System.out.println(String.format(Locale.ROOT, "date=%tF", LocalDate.of(2026, 11, 8)));

        String report = """
                Customer: %1$s
                Quantity: %2$d
                """.formatted(name, quantity);
        System.out.println(report.replace("\n", "\\n"));

        checkError("wrongType", "%d", "7");
        checkError("missingIndex", "%2$s", "only");
        checkError("badRelativeIndex", "%<s", "A");
        checkError("badPrecision", "%.2d", 7);
    }

    private static void checkError(String label, String pattern, Object arg) {
        try {
            System.out.println(pattern.formatted(arg));
        } catch (IllegalFormatException ex) {
            System.out.println(label + ": " + ex.getClass().getSimpleName());
        }
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 FormatArgumentsDemo.java
java FormatArgumentsDemo
~~~

**Exact stdout output** (verified when compiled at Java 17 level):

~~~text
Hello Lan, quantity=7
two - one - two
A/B/B
B|A|A|B
price=12.50; again=12.5
|Lan     |00007|
percent=%, ok=true, hex=ff
null=null
date=2026-11-08
Customer: Lan\nQuantity: 7\n
wrongType: IllegalFormatConversionException
missingIndex: MissingFormatArgumentException
badRelativeIndex: MissingFormatArgumentException
badPrecision: IllegalFormatPrecisionException
~~~

The line `Customer: Lan\nQuantity: 7\n` displays two characters `\` and `n` instead of actual line breaks because the program calls `replace` before printing. A text block is just a way to write the **template string**; the placeholders are still processed by `formatted` afterward.

## 7. Common Errors and How to Handle Them

Syntax/type formatting errors are represented by exceptions in the `java.util.IllegalFormatException` hierarchy.

| Symptom | Typical Exception | Cause and Fix |
| --- | --- | --- |
| `"%d".formatted("7")` | `IllegalFormatConversionException` | Argument is `String`, not integer. Pass `7` or validly parse to `int` first. |
| `"%2$s".formatted("only")` | `MissingFormatArgumentException` | Accessing second argument when only one was passed. Pass enough arguments or change `%2$s` to `%1$s`. |
| `"%<s".formatted("A")` | `MissingFormatArgumentException` | Using `<` when there is no preceding argument to reference. Use `%s` for the first one. |
| `"%.2d".formatted(7)` | `IllegalFormatPrecisionException` | `%d` does not support precision. Use `%d` or choose a compatible conversion. |
| `"%q".formatted("A")` | `UnknownFormatConversionException` | `q` is not a supported conversion. Choose a conversion defined in `Formatter` docs. |
| Wanting to display `50%` but writing `"50%"` as format string | May throw format error | Write `"50%%"` if the template must go through `formatted`. |
| Decimal numbers differ across machines | Not necessarily a bug | Default format locale differs; specify `Locale` via `String.format` when stable output is needed. |
| Using `%n` then comparing byte-by-byte across OSes | Line endings may differ | Normalize line endings or define LF/CRLF per protocol. |

Do not judge types merely by eye: `"123"` differs from `123`, `7` differs from `7.0`, and `new BigDecimal("7.0")` is a decimal object with its own supported conversions. Nor should you abuse `%s` to dodge type errors if the requirement truly calls for numeric formatting.

## 8. Choosing the Right API and Understanding Placeholder Limits

- **`String.formatted(args)`:** convenient when the current string is already the template, especially with text blocks. Available since Java 15, no preview mode needed.
- **`String.format(Locale, pattern, args)`:** appropriate when locale control is needed, e.g., outputting numbers or dates with fixed conventions.
- **`System.out.printf(pattern, args)`:** same specifier syntax family, but **writes to the output stream** instead of returning a string for further processing.
- **`java.text.MessageFormat`:** uses different syntax such as `{0}`, `{1}` with **0-based** indices. Do not mix `{0}` with `Formatter`'s `%1$s`.
- **Security boundary:** The `%s` placeholder only substitutes text; it **does not automatically escape SQL, JSON, HTML, or URLs**. For SQL, use `PreparedStatement` with bound parameters; for other data formats, use an appropriate encoder/serializer API.

**Practical checklist:** look at `%` → determine argument index (ordinary, `n$`, or `<`) → verify conversion matches argument type → check flags/width/precision → check locale and `%`/newline characters. Following this order diagnoses most formatting issues without guessing the output.

## 9. Authoritative Current Documentation

- [Java SE 27 — `String.formatted(Object... args)` and `String.format`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html)
- [Java SE 26 — `java.util.Formatter`: format specifiers, argument index, conversion, flags](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Formatter.html)

This lesson focuses on **current string formatting APIs**, including `String.formatted` added in Java 15; it does not use experimental syntax or deprecated APIs.