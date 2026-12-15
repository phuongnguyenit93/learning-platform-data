# Distinguishing String Formatting from Automatic Variable Interpolation in Java

## Objective

When seeing a multiline string like `"""..."""`, many Java learners associate it with template strings in JavaScript or Python: writing a variable name inside the string automatically substitutes its value. **Java text blocks do not work that way.** A text block is simply a way to write a **`String` value**; it does not locate, evaluate, or replace variables inside its content.

When you want to combine fixed text with runtime data, Java provides **explicit** mechanisms such as `+` concatenation, `String.format(...)`, `String.formatted(...)`, `StringBuilder`, and `MessageFormat`. Each has its own syntax, purpose, and processing rules.

After this lesson, you will:

- Distinguish **string literals/text blocks** from **string formatting** and **automatic variable interpolation**.
- Explain why `${name}`, `{name}`, or `%s` inside a text block **do not automatically resolve to variable values**.
- Use `String.formatted(...)` on text blocks and `String.format(Locale, ...)` accurately.
- Understand common format specifiers (`%s`, `%d`, `%.2f`, `%%`, `%n`), argument order, locale, and errors on mismatched argument types.
- Choose `+`, `StringBuilder`, `Formatter`/`formatted`, or `MessageFormat` appropriately; avoid confusing formatting with escaping for JSON/HTML/SQL.
- Recognize the String Templates syntax that appeared in preview releases, while knowing it is **not standard Java syntax in current use**.
- Compile/run Java 17 examples and predict exact output.

**Current version scope:** Text blocks have been an **official feature since Java 15** ([JEP 378](https://openjdk.org/jeps/378)); `String.formatted(Object...)` also dates from Java 15. This lesson uses **Java 17 or newer** syntax, without preview flags or deprecated APIs. The note on String Templates is solely to prevent confusion with a withdrawn experiment.

## 1. Three Distinct Concepts

### 1.1. String Literal and Text Block: Declaring Text

~~~java
String simple = "Hello, world!";

String multiline = """
    Hello, world!
    Welcome to Java.
    """;
~~~

This is **illustrative code** with two `String` variables. Text blocks allow writing multiline text with `"""` delimiters, automatically handling incidental indentation and line terminators according to language rules.

Text blocks **have no mechanism** to evaluate expressions written inside `"""`. To the compiler, many tokens that look like placeholders are simply **ordinary characters**.

~~~java
String name = "Linh";

String text = """
    Hello, ${name}!
    """;
~~~

The value of `text` is `"Hello, ${name}!\n"`, **not** `"Hello, Linh!\n"`. The character pair `${` and `}` has no interpolation meaning in standard Java Strings or text blocks.

### 1.2. Formatting: Applying a Pattern with Programmer-Supplied Arguments

~~~java
String name = "Linh";
int count = 3;

String text = """
    Hello, %s!
    Count: %d
    """.formatted(name, count);
~~~

This is **illustrative code inside a method**, using Java 17+.

The process happens in two distinct steps:

1. The text block produces a `String` containing the two format specifiers `%s` and `%d` (along with the line breaks).
2. Calling `.formatted(name, count)` **actually performs** formatting at runtime and produces a new `String`: `"Hello, Linh!\nCount: 3\n"`.

Without calling `formatted(...)` or `format(...)`, `%s` and `%d` are just ordinary text.

### 1.3. Automatic Interpolation: Expression Values Embedded Directly in Literal Syntax

In some languages, literals have syntax allowing variable/expression references directly inside a string, where expressions are evaluated automatically. **Standard Java text blocks do not do this.**

Therefore, when someone says "variable interpolation" in a Java exercise, clarify whether it refers to:

- An **explicit formatting call**, such as `template.formatted(name)`; or
- A dedicated **template library** with its own placeholder resolver and rules; or
- A standardized language feature (never assume one exists just from seeing preview-era syntax snippets).

Do not use these three terms interchangeably. `String.formatted` is **formatting invoked via a method call**, not the compiler looking up variables matching placeholder names.

## 2. What Happens to Tokens That Look Like Placeholders?

Suppose a method contains:

~~~java
String user = "Linh";

String s1 = """
    Hello, ${user}!
    """;

String s2 = """
    Hello, {user}!
    """;

String s3 = """
    Hello, %s!
    """;
~~~

All three expressions above are **literal text blocks**. The characters `${user}`, `{user}`, and `%s` remain in the string values. No statement invokes `formatted` or a template engine; the outer variable `user` is never read.

Only when an explicit formatting step runs, such as:

~~~java
String s4 = """
    Hello, %s!
    """.formatted(user);
~~~

does `s4` evaluate to `"Hello, Linh!\n"`.

**Common confusion:** `%s` has meaning **only when parsed by `Formatter` inside a formatting call**. The Java compiler does not look at `%s` in a literal and decide which value goes there. Nor is `${user}` valid syntax for `String.formatted(...)`.

## 3. `String.formatted(...)` with Text Blocks

`String.formatted(Object... args)` is an instance method on `java.lang.String`, added in Java 15. Per the JDK documentation, calling:

~~~java
String output = template.formatted(arg1, arg2);
~~~

formats equivalently to:

~~~java
String output = String.format(template, arg1, arg2);
~~~

These are **two illustrative snippets**, assuming `template`, `arg1`, and `arg2` are already declared.

### 3.1. Common Syntax

~~~java
String name = "Linh";
int lessons = 3;

String message = """
    Student: %s
    Completed lessons: %d
    """.formatted(name, lessons);
~~~

Result:

~~~text
Student: Linh
Completed lessons: 3
~~~

The actual string ends with an extra `\n` because the closing delimiter `"""` is on its own line.

**The two `%` specifiers by order of appearance** determine how arguments are matched: `%s` consumes `name`, and `%d` consumes `lessons`. Swapping the argument order without updating the specifiers can produce wrong output or throw an exception when types are incompatible.

### 3.2. Chaining the Method Call Right After the Closing Delimiter

~~~java
String title = "Guide";

String header = """
    <h1>%s</h1>
    """.formatted(title);
~~~

The `"""` closes the literal. The `.formatted(title)` part is **a method call on the `String` created by the literal**, not part of the text block's content.

The text block still processes newlines and indentation first. `formatted(...)` receives **the already-processed string** as its format string and fills in the arguments. Thus, if you need to omit the trailing newline, place the closing delimiter at the end of the last content line or handle the string intentionally; `formatted(...)` itself **does not strip** the trailing LF.

### 3.3. Formatting Does Not Mutate the Original Text Block

`String` in Java is **immutable**. `formatted(...)` returns **a new string**, leaving the template variable unchanged.

~~~java
String template = "Hello, %s";
String one = template.formatted("Linh");
String two = template.formatted("An");
~~~

Here:

- `template` remains `"Hello, %s"`.
- `one` is `"Hello, Linh"`.
- `two` is `"Hello, An"`.

This lets you keep one fixed pattern and reuse it across multiple values, provided the pattern is trusted and conversions match.

## 4. Format Specifiers and Data Types

`String.formatted(...)` and `String.format(...)` use `java.util.Formatter` syntax.

| Token in format string | Primary meaning | Call example |
|---|---|---|
| `%s` | String representation of an object (typically via `toString`) | `"Hi %s".formatted("Linh")` → `"Hi Linh"` |
| `%d` | Decimal integer; requires a compatible integer type | `"Count=%d".formatted(3)` → `"Count=3"` |
| `%f` | Floating-point number in decimal format per `Formatter` rules | `String.format(Locale.US, "%.2f", 12.5)` → `"12.50"` |
| `%.2f` | Floating-point formatted to two decimal digits; rounds during formatting | `"%.2f".formatted(2.345)` (decimal separator depends on locale) |
| `%2$s` | **Second** parameter using 1-based indexing, as a string | `"%2$s - %1$s".formatted("A", "B")` → `"B - A"` |
| `%%` | One literal percent sign in the output | `"100%%".formatted()` → `"100%"` |
| `%n` | **Platform-dependent** newline when formatting | `"A%nB".formatted()` |
| `%t...` | `Formatter` date/time conversions | Requires matching argument and suffix; read Javadoc before using |

**Three distinctions to keep clear:**

1. `%s` **is not a variable name**. It is a conversion type, typically matched positionally to arguments.
2. `%d` does not coerce arbitrary strings into integers. Passing a `String` like `"3"` to `%d` throws `IllegalFormatConversionException`; parse/validate to the proper type first.
3. `%%` and `%n` are special **Formatter** escapes, not Java source escapes like `\n`.

### 4.1. Why Can `%` Cause Errors?

~~~java
String line = "Progress: 100%% (%s)".formatted("done");
~~~

This produces `"Progress: 100% (done)"`. If you want `%` as literal text **inside a format string**, you generally must write `%%`.

Conversely:

~~~java
String raw = "Progress: 100%";
~~~

is just a normal string literal and **does not need `%%`**, because no formatting step runs. Do not replace all percent signs with `%%` when merely storing fixed text.

### 4.2. Reusing One Parameter Multiple Times

~~~java
String result = String.format(
        Locale.US,
        "Product %1$s / ID: %1$s / count: %2$d",
        "BOOK", 3);
~~~

Result: `"Product BOOK / ID: BOOK / count: 3"`. Indices `1$`/`2$` let you **reuse or reorder** parameters without passing duplicates. When localizing messages into multiple languages, argument indices are also useful because word order varies by language.

## 5. `String.format(...)` and Locale Rules

`String.format(String format, Object... args)` uses the default locale for the runtime's **FORMAT category**. This can make numeric and date/time conversions vary across machine configurations.

For example, to format a number **consistently** with a decimal point:

~~~java
import java.util.Locale;

// Illustrative snippet inside a method.
double price = 12.5;
String text = String.format(Locale.US, "Price: %.2f", price);
~~~

The value of `text` is `"Price: 12.50"`. Passing `Locale.US` **explicitly** ensures demo/API contract outputs use `.` regardless of default locale.

**Distinguish these two calls:**

~~~java
String a = "Price: %.2f".formatted(price);  // default locale
String b = String.format(Locale.US, "Price: %.2f", price); // explicit locale
~~~

This is **illustrative code**, assuming `price` has a compatible numeric type. `String.formatted` has no overload taking `Locale` as a separate parameter like `String.format(Locale, ...)`. When locale must be pinned, prefer `String.format(Locale, template, args)`.

**Note on monetary amounts:** `%.2f` is strictly output presentation. Do not use `double` and `String.format` as a substitute for accurate monetary modeling in business logic; currency often requires `BigDecimal`, explicit rounding rules, currency units, and suitable locales. Printing "two neat decimal places" does not make prior floating-point arithmetic exact.

## 6. `+` Concatenation Is Another Explicit Operation

For a few simple values, string concatenation makes code straightforward:

~~~java
String user = "Linh";
String greeting = "Hello, " + user + "!";
~~~

Result: `"Hello, Linh!"`. Java evaluates `user` as an expression **outside the string literal**, then converts it to string form for concatenation. This is still **not** interpolation inside a literal.

Read the delimiters carefully:

~~~java
// Variable name appears as a Java expression outside quotes:
String correct = "Hello, " + user + "!";

// Characters of the variable name sit inside the string, with no concatenation:
String literal = "Hello, ${user}!";
~~~

**When to use `+`?** Great for a few simple text segments where readability is clear. There is no need to replace every concatenation with `formatted` if it makes the template harder to read.

**When to use `StringBuilder`?** If you build a string across **loops or repeated appends** and want to reduce intermediate object allocations, you can use:

~~~java
StringBuilder result = new StringBuilder();
result.append("Hello, ");
result.append(user);
result.append('!');
String greeting = result.toString();
~~~

This is **illustrative code** with `user` already declared. However, modern compilers and JVMs optimize `+` concatenation well; **do not replace `+` with `StringBuilder` everywhere** just assuming it is faster. Pick the readable option first and measure performance where needed.

## 7. `MessageFormat` Differs from `String.format`

`java.text.MessageFormat` uses **patterns with brace-enclosed indexed placeholders**, such as `{0}` and `{1}`, rather than `%s` and `%d`.

~~~java
import java.text.MessageFormat;
import java.util.Locale;

// Illustrative snippet inside a method.
MessageFormat format = new MessageFormat(
        "{0} has {1,number,integer} items", Locale.US);
String message = format.format(new Object[]{"Linh", 3});
~~~

Result: `"Linh has 3 items"`.

Key differences:

- `{0}`, `{1}` are **`MessageFormat` argument positions**, not Java variable names.
- `{1,number,integer}` requests number formatting per `MessageFormat`'s locale and pattern rules.
- `MessageFormat` fits localized message templates where arguments and word order change.
- Single quotes `'` in `MessageFormat` patterns follow **special quoting rules**. Never copy user text containing apostrophes into a pattern assuming all characters stay untouched.
- `MessageFormat` differs from `String.format` and does not interpret `%s`/`%d` under `Formatter` rules.

**Important:** Java does not detect `{0}` inside a text block and automatically run `MessageFormat`. You must explicitly **call** `new MessageFormat(pattern, locale).format(args)` or an equivalent API.

## 8. Complete Runnable Java 17 Example

Create the file **`TextBlockFormattingDemo.java`**:

~~~java
import java.text.MessageFormat;
import java.util.Locale;

public final class TextBlockFormattingDemo {
    static String show(String s) {
        return s.replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String user = "Linh";
        int count = 3;
        double price = 12.5;

        String textBlock = """
                Hello, ${user}!
                Count: %d
                """;
        System.out.println("literal=" + show(textBlock));

        String formatted = """
                Hello, %s!
                Count: %d
                """.formatted(user, count);
        System.out.println("formatted=" + show(formatted));

        String explicit = String.format(
                Locale.US, "Item=%s; price=%.2f", "BOOK", price);
        System.out.println("format=" + explicit);

        String joined = "Hello, " + user + "!";
        System.out.println("joined=" + joined);

        String percent = "Progress 100%% for %s".formatted(user);
        System.out.println("percent=" + percent);

        String reordered = String.format(Locale.US,
                "%2$s: %1$d", count, "items");
        System.out.println("reordered=" + reordered);

        MessageFormat mf = new MessageFormat(
                "{0} has {1,number,integer} items", Locale.US);
        System.out.println("message="
                + mf.format(new Object[]{user, count}));

        try {
            String incorrect = "%d".formatted(user);
            System.out.println(incorrect);
        } catch (java.util.IllegalFormatConversionException ex) {
            System.out.println("badType=" + ex.getClass().getSimpleName());
        }
    }
}
~~~

**Compile and run with JDK 17 or newer:**

~~~bash
javac --release 17 -encoding UTF-8 TextBlockFormattingDemo.java
java TextBlockFormattingDemo
~~~

**Verified exact output:**

~~~text
literal=Hello, ${user}!\nCount: %d\n
formatted=Hello, Linh!\nCount: 3\n
format=Item=BOOK; price=12.50
joined=Hello, Linh!
percent=Progress 100% for Linh
reordered=items: 3
message=Linh has 3 items
badType=IllegalFormatConversionException
~~~

**Line-by-line explanation:**

1. `literal` keeps `${user}` and `%d` verbatim without evaluating `user` or `count`.
2. `formatted` substitutes `Linh` for `%s` and `3` for `%d` because `.formatted(user, count)` is an explicit runtime step.
3. `format` uses `Locale.US`, so `%.2f` yields `12.50`.
4. `joined` uses the `+` operator with the variable name **outside** the literal.
5. `percent` uses `%%` to output an ordinary `%`.
6. `reordered` uses `%2$s` for the second argument and `%1$d` for the first.
7. `message` uses `MessageFormat` with `{0}` and `{1,number,integer}`.
8. `badType` confirms `%d` rejects an arbitrary `String` instead of a compatible integer; mismatched formatting throws `IllegalFormatConversionException`.

In the program, `show(...)` converts **actual LF characters** into two visible characters `\` and `n`. Thus `\n` in the first two output lines represents line breaks **inside the `String` values**, not variable interpolation.

## 9. Preview `String Templates` Is Not Currently Standard Syntax Allowed by Default

There was a language proposal called **String Templates** (JEP 430, JEP 459), tested as a **preview** feature in Java 21 and Java 22. Following evaluation, the feature was **withdrawn**, **does not appear in JDK 23**, and has not been standardized as a text-block interpolation mechanism in the modern production Java releases discussed here.

Therefore:

- **Do not** teach preview String Templates syntax as default Java 17, Java 21 LTS, Java 25, or modern Java syntax.
- **Do not** enable `--enable-preview` merely to obtain automatic interpolation syntax from retired experimental releases.
- If you come across an online example using the `STR` processor or embedded-expression template syntax, check the **exact JDK, JEP, and feature status** before using it.
- For Java 17+ and current application code, stick to **standard, stable APIs** such as `String.formatted`, `String.format`, `+`, or an intentionally chosen template engine.

Confirmation sources: [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-23.html) and [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html). This historical note is solely to **prevent confusion**, not to recommend a withdrawn feature.

## 10. Formatting Does Not Replace Target-Format Escaping/Encoding

This is a critical boundary when using text blocks for JSON, HTML, or SQL.

### 10.1. JSON: `%s` Does Not Auto-Escape Double Quotes

~~~java
// Illustrative snippet: assume user holds external input data.
String json = """
    {"name":"%s"}
    """.formatted(user);
~~~

If `user` contains `"`, `\`, or newlines, substituting `%s` can produce **invalid JSON syntax or corrupted data**. `String.formatted` makes no promise to escape according to JSON grammar.

**Use a JSON serializer library** (e.g., Jackson/Gson in projects configured with one) to serialize objects/maps. Formatting is appropriate only when you control the content and already guarantee context-proper encoding.

### 10.2. HTML: `%s` Does Not Auto-HTML-Escape

~~~java
// Illustrative snippet; do not use directly with user data.
String html = "<p>%s</p>".formatted(user);
~~~

If `user` contains user-entered HTML tags or scripts, inserting it directly without **contextual output encoding** can lead to XSS. Use a template engine or context-aware HTML escaping; never treat `String.format` as a security layer.

### 10.3. SQL: String Substitution Is Not Parameter Binding

~~~java
// DO NOT use with user data:
String sql = "SELECT * FROM users WHERE name = '%s'"
        .formatted(user);
~~~

This embeds data directly into the SQL text. It does **not** create a prepared statement and creates a SQL injection risk.

Use a parameterized query:

~~~java
// Illustrative snippet in a method having Connection connection.
String sql = "SELECT * FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps =
             connection.prepareStatement(sql)) {
    ps.setString(1, user);
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        // Read results; real application code processes rs here.
    }
}
~~~

**Note:** `connection` and `user` are assumed existing variables. This is not a standalone program in the lesson. For dynamic SQL needing variable table or column **identifiers**, bind parameters cannot replace identifiers; restrict allowed choices via an explicit allowlist rather than inserting arbitrary data.

### 10.4. Never Use an Untrusted Format String as the Template

~~~java
// Improper: rawPattern is controlled by the user.
String output = String.format(rawPattern, user);
~~~

If template-controlling input contains malformed `%`/specifiers, formatting can throw `IllegalFormatException` or produce unintended output. Separate **application-controlled templates** from **data arguments**. If users must author templates, use a template tool with clear escaping policies, restricted features, and explicit error handling.

**Distinction:** a `%` inside an **argument value** passed to `%s` is not re-interpreted as a new format specifier. The problem arises when untrusted data becomes **the format string itself** or when formatted output enters a context requiring its own escaping.

## 11. Common Mistakes

| Misconception | Consequence | Right approach |
|---|---|---|
| "Text blocks automatically substitute `${name}`" | Output retains the literal placeholder | Use `%s` and call `.formatted(name)`, or an explicit template engine |
| "Writing `%s` in a text block already formats it" | Output still contains `%s` | Call `formatted(...)` or `String.format(...)` |
| "`String.formatted` is compiler interpolation syntax" | Misunderstanding evaluation timing and runtime errors | Treat it as a normal Java method call |
| "`String.formatted` and `String.format(Locale, ...)` always match on locale" | Number/date output varies by machine | Pass an explicit `Locale` overload when consistent output is needed |
| "`%d` will auto-parse `"3"` as 3" | `IllegalFormatConversionException` | Parse and validate into a number before formatting |
| "`%n` and `\n` are always identical" | `%n` is platform-dependent; LF is a fixed character | Pick newlines per contract; test when sensitive |
| "Using `String.formatted` makes JSON/HTML/SQL safe" | Malformed payloads or injection/XSS | Use serializers, contextual escaping, prepared statements |
| "Seeing `{0}` means Java auto-formats it" | Pattern stays literal unless a proper formatter is called | Call `MessageFormat` explicitly |
| "Seeing `100%` is always an error" | Normal literals are fine; errors only happen through `Formatter` | Inside a format string, write `100%%` |
| "Preview String Templates is a standardized feature" | Code fails to run on delivered modern JDKs | Use standard APIs, not withdrawn preview features |
| "Text blocks drop trailing newlines after formatting" | Snapshots/formatted output contain unwanted LF | Check closing delimiter and string value rather than blaming `formatted` |
| "Use `StringBuilder` for all concatenations" | Longer, less readable code without guaranteed speedup | Use `+` for simple cases, builder for repeated loops where justified |

## 12. Process for Choosing Dynamic String Construction

1. **Completely fixed text?** Use a `"..."` literal, or a `"""..."""` text block if multiline.
2. **Only one or two variables, short message?** Use `+` when clear.
3. **Pattern with placeholders needing padding/numbers/locale?** Use `String.format(Locale, ...)`, or `String.formatted(...)` if default locale fits.
4. **Localized message templates with varying parameter order?** Consider `MessageFormat` or your app's i18n system; verify quoting and locale.
5. **Building strings in loops with many appends?** Consider `StringBuilder`; profile hotspots first.
6. **Output is JSON, HTML, SQL, or another format with escaping/authorization rules?** Use dedicated output builders. Formatting never replaces encoding or data binding.
7. **Template comes from external input?** Verify source trust and suitable template mechanism; never feed it blindly into `String.format`.
8. **Test before deployment:** check literal `${name}` vs. formatted output, trailing newlines, locale, conversion types, and escaping.

## 13. Self-Check Questions

**Question 1.** Given `String name = "An";`, what does the snippet below print?

~~~java
System.out.println("""
    Hi ${name}
    """);
~~~

**Answer:** Prints `Hi ${name}` plus a trailing newline from the text block (in addition to `println`'s newline). It does not substitute `name` with `An`.

**Question 2.** Are these two expressions equivalent?

~~~java
String x = "Hello, %s";
String y = "Hello, %s".formatted("An");
~~~

**Answer:** No. `x` is a string containing literal `%s`; `y` is `"Hello, An"`.

**Question 3.** What happens with `"%d".formatted("3")`?

**Answer:** Throws `IllegalFormatConversionException` because `%d` does not accept a `String` as an integer argument. To print an integer, parse it to `int`/`Integer` and pass a proper number, or use `%s` if only text representation is desired.

**Question 4.** What should you use to guarantee `"Price: 12.50"` across machines with different locales?

**Answer:** `String.format(Locale.US, "Price: %.2f", 12.5)` or the locale specified by contract. `formatted(...)` uses the default locale per `Formatter` rules.

**Question 5.** Why is `String.format("{0} has {1} items", name, count)` the wrong way to use a `MessageFormat` pattern?

**Answer:** Because `String.format` interprets `%s`/`%d` specifiers and does not substitute `{0}` under `MessageFormat` rules. Call the `MessageFormat` API instead.

**Question 6.** Can `"SELECT ... name='%s'".formatted(userInput)` replace a prepared statement?

**Answer:** No. String substitution does not perform SQL parameter binding and can lead to SQL injection. Use `PreparedStatement` and bind parameters.

**Question 7.** If a blog post instructs enabling `--enable-preview` to use Java 21 String Templates, should you drop it directly into a Java 17/modern Java lesson?

**Answer:** No. That was a withdrawn experimental syntax, not a standard Java feature. Use standardized APIs or libraries appropriate for the target JDK.

## Reference Documentation

- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks standardized in Java 15 and **do not directly support string interpolation**.
- [Oracle Java 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): creating text blocks, newlines, indentation, and `formatted(...)`.
- [Java Language Specification SE 17 — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6): syntax and value of text blocks.
- [Java SE 17 API — `String.formatted` / `String.format`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): signatures, locale, exceptions, and `formatted` added in Java 15.
- [Java SE 17 API — `java.util.Formatter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Formatter.html): format specifiers, conversions, argument indexing, and errors.
- [Java SE 17 API — `java.text.MessageFormat`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/MessageFormat.html): `{0}` placeholders, locale, and quoting rules.
- [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-23.html): String Templates withdrawn after Java 21/22 previews.
- [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): language feature status across releases.

**Remember:** `"""..."""` **only creates a `String`**; `${name}` does not auto-interpolate variables, and `%s` is also plain text until you call **`formatted(...)` or `String.format(...)`**. Choose your formatting API intentionally, control locale/argument types, and use serializers/parameter binding when generating data with specific grammars or security requirements.
