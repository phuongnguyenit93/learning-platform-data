# Text Blocks, Escape Sequences, and String Formatting

In Java 27, `String` remains the foundational type for representing text data. When strings contain multiple lines, double quotes, special characters, or need to present numbers and dates, choosing the right literal syntax and formatting approach directly affects source readability and data correctness.

This lesson focuses on three officially supported tools:

- **String literals** and **escape sequences** to accurately represent characters inside strings.
- **Text blocks** (`"""`) to write multi-line text with clean structure; this is still a `String`, not a new data format.
- **String formatting** through `String.format`, `String.formatted`, `Formatter`, and specialized formatters to insert data into structured text.

The examples use stable syntax in Java 27. When dealing with structured content such as JSON, HTML, or SQL, distinguish between **how a string is written in Java** and **how data is encoded and protected for the target format**.

## 1. String Literals and Escape Sequences

A standard string literal is enclosed in two double quotes:

```java
String title = "Java 27";
String empty = "";
String message = "Hello";
```

To place special characters into a literal, use an **escape sequence** starting with a backslash `\`.

```java
String quoted = "She said: \"Hello\"";
String filePath = "C:\\logs\\today.log";
String twoLines = "Row 1\nRow 2";
String tabSeparated = "Code\tName\tPrice";
```

Common escape sequences per the Java Language Specification:

| Escape | Result | When used |
|---|---|---|
| `\n` | Line feed (LF), U+000A | Newline inside a string |
| `\r` | Carriage return (CR), U+000D | Protocols requiring CR |
| `\t` | Horizontal tab, U+0009 | Tab character |
| `\b` | Backspace, U+0008 | Backspace control character |
| `\f` | Form feed, U+000C | Form feed control character |
| `\"` | Double quote `"` | Including `"` inside a string literal |
| `\'` | Single quote `'` | Allowed in literals, usually unnecessary for `String` |
| `\\` | Backslash `\` | File paths, regular expressions |
| `\s` | A single space U+0020 | Preserving spaces, especially at the end of text block lines |
| `\<line break>` | Line continuation; omits `\` and the line terminator | Joining lines in a text block |

Java also defines **octal escapes**, but they should be avoided when clearer syntax is available. For Unicode characters, save source files in UTF-8 and write characters directly when readable; only use Unicode escapes when representation by code is truly needed.

### Distinguishing a Special Character from Two Printable Characters

```java
String actualNewline = "A\nB";
String visibleBackslashN = "A\\nB";

System.out.println(actualNewline);
System.out.println(visibleBackslashN);
```

Output:

```text
A
B
A\nB
```

The first string contains an actual LF; the second contains a `\` and the letter `n`. This is an important distinction when generating logs, sending protocol payloads, or comparing text.

When working with regex, both Java and regex have their own escape rules:

```java
String digitsRegex = "\\d+";
System.out.println("12345".matches(digitsRegex)); // true
```

In Java source code, `"\d+"` is an invalid literal because `\d` is not a Java escape sequence. You must write `"\\d+"` in source code so the regex engine receives `\d+`. Carefully check **both layers of interpretation** when placing regex inside a String.

### Unicode Escapes Are Processed Very Early

Java processes `\uXXXX` Unicode escapes during source reading, **before** recognizing string literals and text blocks. Therefore, this notation is not entirely equivalent to a runtime `\n` escape.

```java
String letterA = "\u0041"; // Result is "A"
String lineBreak = "\n";   // Escape for LF in String
```

Do not write `\u000a` directly inside a literal to replace `\n`: the compiler can turn it into an actual newline *in the source code* before parsing the literal, causing a syntax error. If you need a string that literally displays `\u0041`, understand the JLS Unicode escape rules rather than assuming backslashes are always kept as ordinary characters.

## 2. Text Blocks: Writing Multi-Line Strings

A text block is syntax for creating a `String` object from a multi-line block of text. The feature was finalized in Java 15 (JEP 378) and continues to be supported in Java 27.

```java
String html = """
        <section>
            <h1>Java 27</h1>
            <p>Text blocks are more readable than long concatenations.</p>
        </section>
        """;

System.out.print(html);
```

String value:

```text
<section>
    <h1>Java 27</h1>
    <p>Text blocks are more readable than long concatenations.</p>
</section>
```

The output text above **includes a trailing LF**, even though it is not visible in the rendered block. Inside a text block, you can write ordinary double quotes without escaping each one with `\"`.

The syntax begins with **three double quotes**, optionally followed by whitespace, and then **must have a line terminator**:

```java
String valid = """
        Welcome to Java 27
        """;

// Invalid: missing line terminator after opening delimiter.
// String invalid = """Hello""";
```

Text blocks do not perform automatic variable interpolation. They produce a static string after compilation; to insert data into a text template, use formatting APIs or an appropriate serialization solution.

### Text Blocks and String Literals Have the Same Type

```java
String regular = "A\nB\n";
String block = """
        A
        B
        """;

System.out.println(regular.equals(block)); // true
```

A text block does not create a `RawString` type or an object with different comparison behavior. Familiar methods such as `length()`, `lines()`, `replace()`, and `formatted()` all work on values obtained from a text block.

## 3. Line Normalization and Indentation Rules

This is the easiest area to get wrong when migrating from string literals to text blocks.

According to JLS §3.10.6, the compiler transforms text block content in three steps **in exact order**:

1. Normalize line terminators in the content to LF (`\n`): CRLF and CR also become LF.
2. Remove incidental indentation and trailing whitespace equivalent to the rules of `String.stripIndent()`.
3. Interpret escape sequences, equivalent to `String.translateEscapes()`.

This order preserves relative indentation in code and allows `\s` to preserve trailing spaces after incidental whitespace has been stripped.

### Closing Delimiter Position Determines Preserved Indentation

```java
String normalized = """
        root
            child
        """;

System.out.println(normalized.equals("root\n    child\n")); // true
```

Here, the spaces used to align the text block in source code are stripped, while the four spaces before `child` are kept.

If you shift the closing delimiter to the left, you can preserve intentional indentation:

```java
String indented = """
        root
            child
    """;
```

The closing delimiter in this example is indented less than the content lines; the result retains the extra leading spaces. Standardize indentation style in your project to avoid unintended changes when formatting code.

### Does the Last Line Have a Newline?

```java
String withFinalLf = """
        first
        second
        """;

String withoutFinalLf = """
        first
        second""";

System.out.println(withFinalLf.endsWith("\n"));     // true
System.out.println(withoutFinalLf.endsWith("\n"));  // false
```

With the closing delimiter on its own line, the LF immediately preceding the closing delimiter is part of the content. If the closing delimiter is placed at the end of the content line, the text block does not add an LF after the last character.

In configuration files, HTTP payloads, or exact-string comparison tests, a single trailing LF can affect the outcome. Verify with `endsWith("\n")` or `equals(...)` when formatting matters.

## 4. Escape Sequences in Text Blocks

Text blocks allow multiple lines and unescaped double quotes, yet they are **not raw strings**. Escape sequences are still interpreted.

### Preserving Trailing Whitespace with \s

Suppose a format requires two spaces after a colon before the newline:

```java
String lines = """
        key:\s\s
        value
        """;
```

The two `\s` escapes at the end of the line are converted to two spaces **after the stripIndent step**, so they are preserved in the final value. Typing two literal spaces at the end of a source line usually does not achieve this because they can be stripped during normalization.

You can check the value:

```java
System.out.println(lines.startsWith("key:  \n")); // true
```

### Line Continuation with Backslash

If you want to break a line in source code while keeping the `String` value continuous, place `\` immediately before the line terminator:

```java
String sentence = """
        Learning Java 27 \
        with text blocks.
        """;

System.out.println(sentence.equals("Learning Java 27 with text blocks.\n")); // true
```

The space after `27` remains a character in the string; the line-continuation escape only removes the backslash and the following line terminator. Avoid adding spaces or other characters **after** the `\` because it is then no longer a valid line-continuation escape.

### Keeping Backslashes and Quotes

```java
String windowsPath = """
        C:\\logs\\server.log
        """;
```

In the snippet above, each `\\` in the text block becomes a single `\` in the resulting value. If you enter `C:\logs` with a single backslash in source code, `\l` is not a valid Java escape.

Single double-quotes can appear directly:

```java
String quoted = """
        The customer said: "I agree"
        """;
```

When the content contains a sequence of three consecutive double quotes, you must escape one quote so it is not interpreted as the closing delimiter of the text block. For complex templates with many special characters, use a separate resource file if doing so improves readability and maintainability.

## 5. Related Text-Processing APIs

Several current APIs in `java.lang.String` support working with multiple lines:

| API | Meaning |
|---|---|
| `lines()` | Returns a stream of text lines, excluding line terminators |
| `stripIndent()` | Removes incidental indentation per the API rules |
| `indent(int)` | Adds or removes leading indentation and normalizes line terminators |
| `translateEscapes()` | Interprets supported escape sequences as in a literal |
| `strip()`, `stripLeading()`, `stripTrailing()` | Removes leading/trailing whitespace per Unicode whitespace |
| `formatted(Object...)` | Applies format specifiers to the receiver string |

Example using `lines()` to extract individual lines:

```java
String messages = """
        alpha
        beta
        gamma
        """;

var normalized = messages.lines()
    .map(String::strip)
    .filter(line -> !line.isEmpty())
    .toList();

System.out.println(normalized); // [alpha, beta, gamma]
```

`String.translateEscapes()` is useful when you need to interpret text containing escapes intentionally supplied by the application:

```java
String encoded = "Line 1\\nLine 2";
String decoded = encoded.translateEscapes();
System.out.println(decoded);
```

Do not call `translateEscapes()` a second time on an already-decoded string if you want to preserve backslashes in the content. The API may throw `IllegalArgumentException` on invalid escapes, and it **does not** replace a JSON decoder or languages with their own escape rules.

## 6. Formatting Strings with String.format

When you need to insert values into a text template, `String.format` uses the syntax of `java.util.Formatter`.

```java
String user = "Lan";
int count = 3;

String message = String.format(
    "Hello %s, you have %d notifications.",
    user, count
);

System.out.println(message);
// Hello Lan, you have 3 notifications.
```

Common format specifiers:

| Specifier | Effect | Example |
|---|---|---|
| `%s` | Formats an object as text | `"Java"` |
| `%d` | Decimal integer | `27` |
| `%f` | Decimal floating-point number | `12.500000` |
| `%.2f` | Displays two digits after the decimal separator | `12.50` |
| `%,.2f` | Includes thousands grouping (locale-dependent) | `12,345.60` in `Locale.US` |
| `%02d` | Minimum width 2, zero-padded on the left | `07` |
| `%-10s` | Left-aligns a string in a field at least 10 wide | Table column |
| `%tF` | ISO 8601 date from a compatible value | `2026-11-27` |
| `%%` | Percent sign `%` | Percentage string |
| `%n` | Platform-specific line separator | Printing a trailing line break |

To display decimal points and grouping consistently as desired, pass an explicit `Locale`:

```java
import java.util.Locale;

double price = 12345.6;

String us = String.format(Locale.US, "Price: %,.2f", price);
System.out.println(us); // Price: 12,345.60
```

Without a locale, `String.format(format, args)` uses the environment's default FORMAT locale. That is fine for some user messages, but can cause output to differ across machines and tests.

### Using Argument Indexes and the Percent Sign

```java
String text = String.format(
    "%2$s scored %1$d points; 100%% rate.",
    95, "Lan"
);

System.out.println(text);
// Lan scored 95 points; 100% rate.
```

Indexes `%2$s` and `%1$d` let you reuse or reorder arguments explicitly when needed. However, in long templates, too many argument indexes and format flags often hurt readability; consider a clearly named message-building method or a templating tool for complex content.

Invalid syntax or incompatible arguments can throw exceptions from the `IllegalFormatException` hierarchy, such as `MissingFormatArgumentException` when an argument is missing. Only use **format patterns controlled or validated by the application** when deterministic output is needed.

## 7. String.formatted: The Format Pattern as a String

The instance method `String.formatted(Object...)` behaves equivalently to `String.format(this, args)`. It is a concise choice when the format pattern is stored in a variable or text block:

```java
String greeting = "Hello %s, order code %s";
String output = greeting.formatted("Lan", "ORD-100");

System.out.println(output);
// Hello Lan, order code ORD-100
```

Combining directly with a text block:

```java
String summary = """
        ORDER: %s
        Customer: %s
        Line items: %d
        """.formatted("ORD-100", "Lan", 3);

System.out.print(summary);
```

Text blocks solve readability for **multi-line structure**; `formatted` solves **binding arguments to format specifiers**. The two features are independent and composable.

Note: `formatted` uses the default locale just like `String.format(String, Object...)`. If a specific locale is required, call `String.format(locale, template, args)`:

```java
String template = """
        Customer: %s
        Amount: %,.2f
        """;

String display = String.format(
    Locale.US, template, "Lan", 12345.6
);
```

## 8. Context-Appropriate Number, Currency, and Date Formatting

For numbers and dates that appear frequently, Java provides dedicated formatters:

- `NumberFormat` and `DecimalFormat` to format numbers and currencies by locale.
- `DateTimeFormatter` to format `java.time` date/time data.
- `String.format` and `Formatter` to align columns and construct messages using format specifiers.

Example of locale-aware currency formatting:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

var formatter = NumberFormat.getCurrencyInstance(Locale.US);
String total = formatter.format(new BigDecimal("1234.50"));
System.out.println(total); // $1,234.50
```

Symbols and separators depend on the locale. Formatting a number as currency does not automatically apply business rules for currency codes, exchange rates, rounding, or calculation precision; those rules must be handled at the monetary data layer.

For dates:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

var date = LocalDate.of(2026, 11, 27);
String iso = date.format(DateTimeFormatter.ISO_LOCAL_DATE);

String localized = date.format(
    DateTimeFormatter.ofPattern("dd MMM uuuu", Locale.US)
);

System.out.println(iso);       // 2026-11-27
System.out.println(localized); // 27 Nov 2026
```

Use formatters with an explicit locale, time zone, or ISO standard when content is stored, exchanged between systems, or used in tests. A user-facing display string and a machine-readable data format may require different rules.

## 9. Building Multi-Part Strings with StringBuilder

`String` is immutable: concatenation produces a new `String` value. For a short expression, the `+` operator remains very readable and is appropriately optimized by the compiler:

```java
String message = "Order " + orderId + " has " + itemCount + " lines.";
```

When generating many lines in a loop, `StringBuilder` is often more convenient because it reduces intermediate values and explicitly manages text assembly:

```java
import java.util.List;

var codes = List.of("A01", "A02", "A03");
var result = new StringBuilder();

for (var code : codes) {
    result.append("- ").append(code).append('\n');
}

String report = result.toString();
System.out.print(report);
```

If the goal is solely joining elements with a delimiter, use `String.join` or `Collectors.joining` for shorter, clearer code:

```java
String csvLine = String.join(",", "A01", "A02", "A03");
// A01,A02,A03
```

`String.join` **is not a CSV encoder**; if values contain commas, quotes, or newlines, use a CSV encoder compliant with the target format.

## 10. Complete Example: Generating a Text Receipt

The following program combines records, text blocks, `StringBuilder`, `String.format`, `Locale`, and `BigDecimal`. Place all the code in `TextFormattingDemo.java` and run it with JDK 27.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class TextFormattingDemo {

    record Item(String sku, int quantity, BigDecimal unitPrice) {
        Item {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (sku.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }

        BigDecimal subtotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record Receipt(String code, LocalDate date, List<Item> items) {
        Receipt {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(date, "date");
            items = List.copyOf(items);
            if (code.isBlank() || items.isEmpty()) {
                throw new IllegalArgumentException("Invalid receipt");
            }
        }

        BigDecimal total() {
            return items.stream()
                    .map(Item::subtotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static String render(Receipt receipt) {
        var rows = new StringBuilder();

        for (var item : receipt.items()) {
            rows.append(String.format(
                Locale.US,
                "  %-8s %3d x %8.2f",
                item.sku(), item.quantity(), item.unitPrice()
            ));
            rows.append('\n');
        }

        String template = """
                RECEIPT: %s
                Date: %s
                ------------------------------
                %sTOTAL: %,.2f
                """;

        return String.format(
            Locale.US,
            template,
            receipt.code(),
            receipt.date().format(DateTimeFormatter.ISO_LOCAL_DATE),
            rows.toString(),
            receipt.total()
        );
    }

    public static void main(String[] args) {
        var receipt = new Receipt(
            "R-100",
            LocalDate.of(2026, 11, 27),
            List.of(
                new Item("BOOK", 2, new BigDecimal("12.50")),
                new Item("PEN", 3, new BigDecimal("3.20"))
            )
        );

        System.out.print(render(receipt));
    }
}
```

Compile and run:

```shell
javac TextFormattingDemo.java
java TextFormattingDemo
```

Expected output:

```text
RECEIPT: R-100
Date: 2026-11-27
------------------------------
  BOOK       2 x    12.50
  PEN        3 x     3.20
TOTAL: 34.60
```

In this example, `StringBuilder` constructs each row; the text block defines the layout of the entire receipt; `String.format(Locale.US, ...)` binds data into the template. Monetary amounts are calculated with `BigDecimal` before formatting; displaying two decimal places does not replace business rounding rules.

The example intentionally uses LF (`'\n'` and text blocks) for document lines. If the goal is printing text tailored to the operating system, consider `%n` or `System.lineSeparator()`; for protocol data, follow the protocol's exact specification rather than depending on the platform.

## 11. Text Blocks Do Not Automatically Make JSON, HTML, or SQL Safe

Text blocks are well suited for presenting multi-line **static content**:

```java
String jsonExample = """
        {
          "service": "java",
          "version": 27,
          "enabled": true
        }
        """;
```

This is a `String` that looks like JSON, without JSON validation or automatic serialization. When dynamic content is inserted, the target format requires its own escaping rules. For example, using `formatted()` to directly insert a name containing quotes into JSON can produce invalid JSON. For dynamic JSON, use a JSON library with valid serialization.

Similarly, when generating HTML, special characters must be handled in the proper HTML context (text nodes, attributes, URLs, etc.). Relying solely on `String.format` does not protect against HTML injection.

**For SQL**, do not concatenate or format user input into statements:

```java
// Unsafe example if username is user-supplied:
// String sql = "SELECT id FROM users WHERE name = '%s'".formatted(username);
```

Use a parameterized query with `PreparedStatement`:

```java
String sql = """
        SELECT id, name
        FROM users
        WHERE name = ?
        """;

try (var statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (var results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getString("name"));
        }
    }
}
```

Here `connection` is a `java.sql.Connection` object established in the data access layer, and `username` is an input variable. The text block simply makes the SQL statement readable; `PreparedStatement` provides the mechanism for binding parameter values without assembling SQL strings.

## 12. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming text blocks are raw strings | `\n`, `\t`, or `\\` are still interpreted | Write escapes accurately and verify the result |
| Overlooking the trailing LF in a text block | String comparisons or output differ by one character | Choose the closing delimiter position appropriately |
| Using trailing spaces on lines to fix layout | The stripIndent step can remove spaces | Use `\s` when spaces need to be preserved |
| Confusing `\n` with `%n` | Line endings vary by platform | Choose fixed LF for protocols; `%n` for platform-native display |
| Formatting numbers with the default locale and comparing hardcoded strings | Number separators change across machines | Pass an explicit `Locale` |
| Wrong format specifier or missing argument | `IllegalFormatException` at runtime | Verify format patterns and arguments |
| Using `String.join` instead of a CSV encoder | Data with commas splits incorrectly | Use a CSV-compliant encoder |
| Using `formatted` to interpolate user SQL | Can introduce SQL injection | Use `PreparedStatement` |
| Using a text block as a JSON serializer | Dynamic values may not be validly escaped | Use a serializer library |
| Using preview `String Templates` that were withdrawn | Code is unsupported in Java 27 | Use `format`/`formatted` APIs and appropriate template libraries |

### About Preview String Templates from Earlier Releases

Java previously experimented with String Templates syntax in JDK 21 and 22; this feature **has been withdrawn** and is not standard Java syntax to use in Java 27. Because this material only covers currently applicable knowledge, this lesson uses `String.format`, `String.formatted`, `Formatter`, `StringBuilder`, and specialized formatters as the appropriate formatting tools.

## 13. Self-Check Questions and Exercises

**Question 1.** Given the declaration:

```java
String value = """
        A
        B
        """;
```

What does the expression `value.equals("A\nB\n")` return?

**Question 2.** Why can `"C:\logs\app.log"` be invalid if written with single backslashes in source code? Rewrite it correctly.

**Question 3.** What is the difference between `String.format(Locale.US, "%.2f", 12.5)` and `"%.2f".formatted(12.5)`?

**Question 4.** When inserting user-supplied data into a multi-line SQL query, why does a text block combined with `formatted()` not prevent SQL injection?

**Question 5.** Write a text block representing two lines `one` and `two` with **no** trailing LF.

**Question 6.** A multi-line text needs to preserve trailing spaces at the end of each line. Which escape sequence should be used to preserve trailing spaces?

**Question 7.** When is `NumberFormat` or `DateTimeFormatter` more appropriate than just using `%s`?

**Suggested Answers**

1. `true`; the closing delimiter is on its own line, so there is a trailing LF.
2. Because `\` starts an escape sequence; for instance, `\l` is invalid. The correct Java source syntax is `"C:\\logs\\app.log"`.
3. The first explicitly passes `Locale.US`; `formatted` uses the default FORMAT locale.
4. Because string interpolation does not separate parameters from SQL statement structure. Use `PreparedStatement` and `setString(...)`.
5. `String value = """` followed by a newline, then `one`, and `two""";` on the next line with consistent alignment.
6. `\s`; the escape is interpreted after text block incidental whitespace removal.
7. When locale rules, dates, currencies, or dedicated display policies are needed, specialized formatters express intent more clearly.

## References

- [Java Language Specification, Java SE 27 — §3.10.5 String Literals](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html#jls-3.10.5): rules for standard string literals.
- [Java Language Specification, Java SE 27 — §3.10.6 Text Blocks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html#jls-3.10.6): text block syntax and content normalization order.
- [Java Language Specification, Java SE 27 — §3.10.7 Escape Sequences](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html#jls-3.10.7): valid escape sequences.
- [Java SE 27 API — String](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): `format`, `formatted`, `stripIndent`, `translateEscapes`, `lines`.
- [Java SE 27 API — Formatter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Formatter.html): format specifier syntax, flags, width, precision, and locale.
- [Java SE 27 API — NumberFormat](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html): locale-aware number and currency formatting.
- [Java SE 27 API — DateTimeFormatter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html): current date and time formatting.
- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): history of text block finalization.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): information on String Templates being withdrawn as of JDK 23.
