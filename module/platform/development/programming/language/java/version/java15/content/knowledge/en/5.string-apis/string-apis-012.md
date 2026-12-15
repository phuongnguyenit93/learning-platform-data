# Distinguishing Text Blocks, Formatting, and Data Interpolation in Java

> **Java 15 and Current Context:** Text blocks and `String.formatted()` were standardized/added in Java 15 and remain present in modern JDKs. This lesson uses only stable syntax and APIs, without relying on withdrawn preview string templates.

## 1. Three Different Operations When Building a String

| Concept | What Problem Does It Solve? | Java Example | What It Does Not Do |
| --- | --- | --- | --- |
| **Text block** | Writing **fixed multi-line text** in source code while preserving readable structure | `String html = """ ... """;` | Does not automatically understand HTML/JSON/SQL or substitute variables |
| **Formatting** | Inserting **argument values** into a string per specifiers and type/locale rules | `String.format("Hi %s", name)`, `"Hi %s".formatted(name)` | Does not automatically escape data per HTML/JSON/SQL rules |
| **Interpolation** | Combining template text with dynamic values or expressions per template syntax/rules | Done via `formatted`, `replace`, or a template engine as needed | Java 15 has no built-in, stable `${name}` interpolation syntax |

**Crucial distinction:** a *text block* is **syntax for constructing a `String`**; *formatting* is an **API operation on a `String`**; *interpolation* is **the goal of inserting dynamic data**, which can be achieved in multiple ways. The three concepts can be combined, but they are not interchangeable names.

In Java, the following snippet creates only static text:

~~~java
String name = "Lan";
String greeting = """
        Hello, ${name}!""";
System.out.println(greeting);
~~~

This is an illustrative snippet **inside a method**, with stdout:

~~~text
Hello, ${name}!
~~~

Java does not automatically look up the variable `name` to replace `${name}`. Regardless of whether another template engine uses such a convention, Java text blocks **do not auto-interpolate**.

## 2. Text Blocks: Multi-Line Literal Syntax, Not a Template Engine

Example:

~~~java
String template = """
        Hello, %s!
        Order count: %d
        Thank you.
        """;
~~~

The text block above has these properties:

1. Opens with three double quotes `"""` and a mandatory line terminator immediately after the opening delimiter.
2. Content has newlines normalized to LF by the compiler, **incidental indentation** stripped, and Java escapes interpreted; the resulting value is an ordinary `String`.
3. The closing delimiter sits on its own line, so the value has a trailing LF.
4. `%s` and `%d` **remain literal characters** inside the template value. They only act as format specifiers when the template is passed to a `Formatter`.

Therefore, right after assignment, printing `template` outputs literal `%s` and `%d`. The compiler does not automatically format or insert variables.

The benefit of text blocks is clearly expressing multi-line HTML, JSON, SQL, Java snippets, or prose; they do not validate embedded data syntax or turn strings into JSON objects or an HTML DOM.

### Text Blocks Can Contain Quotes and Escapes

~~~java
String jsonSample = """
        {
          "enabled": true,
          "name": "Java 15"
        }
        """;
~~~

Individual double quotes in JSON do not need escaping inside a text block. However, `\n`, `\t`, `\\` remain meaningful Java escapes; text blocks are not **raw strings**. When content is JSON, backslashes and newlines also carry meaning at the *JSON layer*.

## 3. Formatting: `String.format` and `String.formatted`

Once you have the `template` string from Section 2, you can plug in data:

~~~java
String result = template.formatted("Lan", 7);
~~~

The resulting value is:

~~~text
Hello, Lan!
Order count: 7
Thank you.
~~~

The LF after `Thank you.` remains from the original text block. The two APIs below produce identical results given the same format template and arguments:

~~~java
String a = String.format("Hello, %s!", "Lan");
String b = "Hello, %s!".formatted("Lan");
boolean same = a.equals(b); // true
~~~

`String.formatted(Object... args)` has existed since **Java 15**; per the specification, it is equivalent to calling `String.format(this, args)`. When writing long content, you can call it directly on the text block:

~~~java
String summary = """
        User: %s
        Items: %d
        """.formatted("Lan", 4);
~~~

`Formatter` processes specifiers at **runtime**, after the compiler has already processed the text block. It does not re-read `.java` source code to run indentation and escape algorithms a second time.

### Common Format Specifiers

| Specifier in Template | Meaning | Example Output |
| --- | --- | --- |
| `%s` | String representation of argument (`toString` per format contract) | `"Hi %s".formatted("An")` → `Hi An` |
| `%d` | Compatible integer | `"id=%d".formatted(7)` → `id=7` |
| `%04d` | Zero-pads to minimum width 4 for positive examples | `"id=%04d".formatted(7)` → `id=0007` |
| `%.2f` | Floating-point number with two decimal places | `String.format(Locale.ROOT, "%.2f", 12.5)` → `12.50` |
| `%%` | One **literal** percent sign | `"%d%%".formatted(80)` → `80%` |
| `%n` | **Runtime platform** line separator | May differ from a text block's LF |
| `%1$s` | References argument number 1 | `"%1$s/%1$s".formatted("A")` → `A/A` |

To use `Locale.ROOT`, import `java.util.Locale` or write `java.util.Locale.ROOT` in full.

Do not confuse `%s` with `${name}`: `%s` is only parsed by the formatter **when the API is called**; whereas `${name}` in a Java text block is literal text, and no default Java formatter turns that name into the variable `name`.

### Locale and Consistent Output

`"%.2f".formatted(12.5)` uses the Java process's default format locale. Depending on the locale, decimals may use a dot or a comma. When formatting for protocols, snapshots, or tests needing stable output, specify the locale explicitly:

~~~java
String output = String.format(
        java.util.Locale.ROOT, "price=%.2f", 12.5);
~~~

`output` is `"price=12.50"`. `String.formatted` has no direct overload accepting `Locale`; choose `String.format(Locale, format, args)` when an explicit policy is needed.

### Common Formatter Mistakes

- `"%d".formatted("Lan")` has an incompatible type for an integer; formatter may throw `IllegalFormatConversionException`.
- `"%s %s".formatted("Lan")` is missing an argument and may throw `MissingFormatArgumentException`.
- When calling a formatter on a template containing ordinary `%` signs, write `%%` for a literal percent sign. For example, `"width: 50%"` is a fine plain string when **not** passed to a formatter, but calling `formatted()` on it throws an error because the formatter treats `%` as starting a format specifier.
- `%n` uses the OS line separator; newlines inside text blocks are normalized to LF. Do not mix the two if an output contract requires exact character-for-character matching.
- Arbitrary objects may have a `toString()` that is not valid JSON, XML, or SQL syntax. `%s` is no substitute for a serializer.

## 4. Interpolation: The Concept of Inserting Dynamic Values and Practical Approaches

In many technologies, `${name}` notation means "look up variable `name` and insert it into text." However, **Java 15 itself does not support this syntax in literals**.

In modern Java, the following snippet uses three real mechanisms:

~~~java
String name = "Lan";

String byPlus = "Hello, " + name + "!";
String byFormatter = "Hello, %s!".formatted(name);
String byReplace = "Hello, ${name}!"
        .replace("${name}", name);
~~~

All three can produce `Hello, Lan!`, but their properties differ:

- The `+` operator is Java syntax for string concatenation; suitable for simple expressions.
- `formatted` takes **positional arguments**, understands `%s`, `%d`, `%.2f`, and `Formatter` rules.
- `replace` performs **literal text replacement**, understanding neither templates nor Java expressions; `${name}` is still just a search string.
- Dedicated template engines can support named variables, loops, conditionals, context-aware escaping policies, and templates separated from code.

One feature mentioned in older materials is **String Templates** with preview syntax like `STR."..."`. It was previewed in Java 21 and Java 22 and then **withdrawn**; do not rely on that preview syntax when teaching or coding stable Java features. `String.formatted`, `String.format`, and text blocks remain the official, relevant choices.

## 5. Combining Text Blocks and Formatters in HTML

Example using **static, trusted** values:

~~~java
String html = """
        <section>
          <h2>%s</h2>
          <p>%s</p>
        </section>
        """.formatted("Java 15", "Text blocks");
~~~

Result:

~~~html
<section>
  <h2>Java 15</h2>
  <p>Text blocks</p>
</section>
~~~

We can separate the layers clearly:

- **Text block:** lays out the three tag pairs in multi-line form, preserving 2-space relative indentation.
- **Formatter:** substitutes the two `%s` specifiers with two values.
- **HTML renderer:** if the string is sent to a browser, the browser parses the HTML tags and text.

`Formatter` only inserts data; it **does not perform context-aware HTML escaping**. This example is not a safe way to render arbitrary `userInput`; use a template engine with auto-escaping or an escaping function matching the HTML text/attribute/URL context.

### Multi-Line Dynamic Values Are Not Re-Indented by Text Blocks

~~~java
String value = "A\nB";
String text = """
        Item: %s""".formatted(value);
~~~

Runtime value:

~~~text
Item: A
B
~~~

Line `B` sits at column 0 because it is part of the **argument inserted at runtime**. The compiler already stripped the text block template's incidental indent beforehand; `formatter` **does not automatically shift** newlines inside arguments to align with `A`. If alignment inside dynamic content is needed, handle it separately before insertion or use an appropriate template tool.

## 6. Dynamic JSON: Needs a Serializer, Not Just `%s` Substitution

A static JSON sample can be written with a text block:

~~~java
String example = """
        {
          "name": "Lan",
          "enabled": true
        }
        """;
~~~

However, the snippet below is **not** how to serialize arbitrary data:

~~~java
// Warning example; do not use directly with arbitrary input.
String json = """
        {"name":"%s"}""".formatted(name);
~~~

If `name` contains double quotes, backslashes, newlines, or control characters, the generated JSON string can become syntactically invalid or hold wrong values. `Formatter` does not perform JSON quoting/escaping.

The sustainable approach is to use the project's maintained **JSON serializer** to convert objects to JSON; text blocks are primarily suited for *fixed* JSON templates/fixtures. The same applies to XML and other structured formats: Java's template syntax does not guarantee valid output in the target language.

### Java Escapes and JSON Escapes Are Two Different Layers

If you want JSON text whose value is `"A\nB"`, meaning JSON contains **two characters `\` and `n`** to represent a newline inside a JSON string:

~~~java
String jsonText = """
        {"message":"A\\nB"}""";
~~~

After Java turns `\\` into a literal backslash, the JSON parser can interpret `\n` within the **JSON data**. Writing a single `\n` in a Java text block produces a real LF inside the JSON string's quotes, making the JSON invalid. Using a serializer is the right approach for dynamic data.

## 7. SQL: Text Blocks for Writing Queries, `PreparedStatement` for Binding Data

Text blocks make SQL queries readable:

~~~java
String sql = """
        SELECT id, display_name
        FROM users
        WHERE email = ?
        """;
~~~

The `?` mark is a **JDBC placeholder**, not a `Formatter` `%s`. In the snippet below, assume `connection` is an open `java.sql.Connection` and `email` is input data:

~~~java
// Snippet inside a method where connection and email are declared.
try (java.sql.PreparedStatement ps =
        connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
~~~

The argument is passed through the API and driver to bind **values**; this prevents SQL injection caused by direct SQL string concatenation. Do not replace it with:

~~~java
// Wrong approach with untrusted email:
String unsafeSql = """
        SELECT id FROM users WHERE email = '%s'
        """.formatted(email);
~~~

`formatted` inserts text into SQL; it **does not bind parameters and does not safely escape for SQL context**. If table/column names must change dynamically, design and validate identifiers separately; value placeholders `?` cannot be used for table/column names.

## 8. Other String APIs That Remain Useful

| API or Approach | Strengths | Notes |
| --- | --- | --- |
| `StringBuilder.append(...)` | Joining many parts in loops or when string structure builds incrementally | Must manage delimiters/newlines/escaping manually |
| `String.replace(...)` | Replacing a specific literal text segment | Does not interpret Java expressions or provide context-aware safety |
| `String.format(...)` | Formatting arguments; has `Locale` overload | Mind specifiers, locale, and `%` signs |
| `String.formatted(...)` | Concise when template is already a `String` or text block | Uses default format locale |
| `java.text.MessageFormat` | Positional message templates `{0}`, `{1}`, useful for UI internationalization | Different syntax from `Formatter`; has special single-quote escaping rules |
| Template engine with auto-escaping | Complex HTML/email templates with dynamic data | Pick a maintained library and escape per context |
| JSON serializer | Produces valid JSON from objects and dynamic data | Cannot be safely replaced by `%s` |
| JDBC `PreparedStatement` | SQL queries with dynamic values, typed binding | Specifically for SQL, not a general text formatting tool |

`MessageFormat` example:

~~~java
String msg = java.text.MessageFormat.format(
        "Hello {0}, items: {1}", "Lan", 3);
~~~

The result is `Hello Lan, items: 3`. `MessageFormat` does not use `%s` or `%d` specifiers. API selection should match requirements for **number/date formatting, display language, number of templates, and trusted-data boundaries**.

## 9. Standalone Java Program, Runnable on Java 17+

Save as **`TextBlockFormattingDemo.java`**:

~~~java
import java.util.Locale;

public class TextBlockFormattingDemo {
    public static void main(String[] args) {
        String template = """
                Hello, %s!
                Total: %.2f
                """;

        String message = String.format(
                Locale.ROOT, template, "Lan", 12.5);
        System.out.print(message);

        String name = "Lan";
        String literal = """
                Hi, ${name}""";
        System.out.println("Literal marker: " + literal);

        String progress = """
                Progress: %d%%
                """.formatted(80);
        System.out.print(progress);

        String twoLines = """
                First
                Second""";
        System.out.println("Line count: " + twoLines.lines().count());

        String byPlus = "Hello, " + name + "!";
        String byFormat = "Hello, %s!".formatted(name);
        System.out.println("Equal result: " + byPlus.equals(byFormat));
    }
}
~~~

Run with JDK 17+:

~~~bash
javac TextBlockFormattingDemo.java
java TextBlockFormattingDemo
~~~

**Exact stdout:**

~~~text
Hello, Lan!
Total: 12.50
Literal marker: Hi, ${name}
Progress: 80%
Line count: 2
Equal result: true
~~~

Step-by-step explanation:

1. `template` is a text block containing `%s` and `%.2f` placeholders; `String.format(Locale.ROOT, ...)` produces output with a stable `.` decimal point.
2. `${name}` consists of literal characters; Java does not turn it into `Lan`.
3. `%d%%` is formatted into `80%`.
4. `twoLines` is a `String` containing 2 lines; `lines().count()` returns `2`.
5. `+` concatenation and `formatted` can yield the same text for simple examples, but their formatting mechanisms differ.

You can verify Java 15 compatibility on a newer JDK if its compiler supports that target:

~~~bash
javac --release 15 TextBlockFormattingDemo.java
~~~

The program uses only features and APIs already stable in Java 15 or earlier. No `--enable-preview` is needed.

## 10. Common Errors and How to Identify Them

| Symptom | Error Category | Fix |
| --- | --- | --- |
| Template lines have extra indent or LF | Text block: closing delimiter position, incidental indentation | Inspect original string value and trailing newline |
| Output still shows `%s` | Formatting not called yet | Call `template.formatted(args)` / `String.format` |
| Output still shows `${name}` | Mistakenly assumed Java has interpolation | Choose formatting API, `replace`, or template engine |
| `IllegalFormatConversionException` | Formatter received incompatible argument type | Match `%d`, `%f`, `%s` to each argument |
| `%` sign in CSS/text breaks formatter | `%` treated as format directive | When formatting, escape literal percent as `%%` |
| Decimal point `.` turns into `,` | Different default locale | Specify `Locale` for fixed formatting |
| Multi-line value inserted into template misaligns | Formatter does not auto-indent dynamic strings | Format multi-line data explicitly |
| Generated JSON breaks when name has quotes/newlines | Formatter does not serialize JSON | Use a JSON serializer |
| HTML inserts untrusted data | Missing context-aware HTML escaping | Use a template engine / context-appropriate escaping |
| User data concatenated directly into SQL | SQL injection | Bind values with `PreparedStatement` |

## 11. Self-Assessment Exercises

**Exercise 1.** For the snippet below, is stdout `%s` or `Mai`?

~~~java
String name = "Mai";
String t = """
        Hi %s!""";
System.out.println(t);
~~~

**Answer:** `Hi %s!`. The text block creates the template string; no formatting step has run yet. Only `t.formatted(name)` produces `Hi Mai!`.

**Exercise 2.** Write a way to produce `Score: 8.50` consistently when the runtime uses different locales.

**Answer:**

~~~java
String result = String.format(
        java.util.Locale.ROOT, "Score: %.2f", 8.5);
~~~

`result` is guaranteed to equal `"Score: 8.50"`.

**Exercise 3.** Why doesn't `"Hello, ${name}"` in a text block automatically pick up the `name` variable?

**Answer:** Java defines no `${...}` interpolation syntax inside standard literals; those are just ordinary characters. You can choose `formatted` with `%s`, `replace`, or an appropriate template library.

**Exercise 4.** For dynamic JSON containing the name `Alice "A"` or a newline, should you use `"{\"name\":\"%s\"}".formatted(name)`?

**Answer:** No. Use a JSON serializer to escape and quote per JSON rules, avoiding syntax errors and corrupted data.

**Exercise 5.** Why should SQL text blocks and user values be kept separate?

**Answer:** Text blocks keep SQL structure readable; `PreparedStatement` binds values via JDBC, preventing characters in data from being interpreted as SQL syntax.

**Exercise 6.** How does `String.format(Locale.ROOT, "%.2f", value)` differ from `"%.2f".formatted(value)`?

**Answer:** Both use `Formatter`, but the first explicitly sets `Locale.ROOT`, while the second uses the runtime's default format locale. In reports requiring environment-independent output, specify the locale.

## 12. Applicable Official Documentation

- **JEP 378 — Text Blocks (Java 15):** https://openjdk.org/jeps/378
- **Java SE 15 — `String` API (`formatted`, `format`, `lines`):** https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html
- **Java SE — `Formatter` API:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Formatter.html
- **Java SE — `MessageFormat` API:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/MessageFormat.html
- **Oracle — Java Language Changes by Release (withdrawal status of String Templates preview):** https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html

**Takeaway:** text blocks **define multi-line template text**; `String.format`/`formatted` **format arguments into a template**; interpolation is **a data-processing goal** that must be performed explicitly using the right API/engine. When outputting dynamic data to HTML, JSON, or SQL, correctness and safety depend on **target-format escaping, serialization, or parameter binding**, not on text blocks themselves.