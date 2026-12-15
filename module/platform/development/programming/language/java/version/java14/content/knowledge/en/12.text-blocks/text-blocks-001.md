# Multiline Strings and Reducing Manual Escaping with Text Blocks (Java 15+)

## 1. What Problem Do Text Blocks Solve?

In Java, a traditional string uses double quotes `"..."`. When embedding JSON, HTML, SQL, XML, or a long block of text, developers often have to write many `\n`, `\"`, and `+` concatenation operators:

```java
String json = "{\n" +
        "  \"id\": \"BK-42\",\n" +
        "  \"active\": true\n" +
        "}";
```

This approach is still **completely valid**, but the Java syntax obscures the actual formatting of the data. Editing a single line of JSON may require simultaneously editing escape characters, `\n` positions, and `+` signs. During code review, it is very hard to see the final content of the string at a glance.

A **text block** is a syntax for declaring a **multiline `String`** using three double quotes `"""`. The same JSON above is written as:

```java
String json = """
        {
          "id": "BK-42",
          "active": true
        }""";
```

The two snippets are **two alternative ways** to declare the same variable; do not place both `json` declarations in the same scope. The resulting `String` values are **character-for-character equal**. The text block version is easy to read because the content is laid out close to actual JSON, with no need to escape individual `"` characters or concatenate each line with `+`.

**The goal of text blocks is not "never needing to escape"**, but rather **reducing unnecessary escapes and concatenations** so that source code is easier to read, easier to edit, and less prone to formatting errors.

### Applicable Version Milestones

Text blocks appeared as a *preview* feature in **Java 13 and Java 14**, and were then **standardized in Java 15** under [JEP 378](https://openjdk.org/jeps/378). In **Java 15+**, this syntax is an official feature and does not require `--enable-preview`. This article presents usage that **still applies in modern Java**; the preview milestones are historical context only. The examples run on **Java 17+**, suitable for projects using current JDK releases.

## 2. Syntax: Triple Quotes and Line-Break Rules

A typical text block:

```java
String greeting = """
        Chào bạn,
        Đây là Java text block.
        Hẹn gặp lại!
        """;
```

Its structure consists of:

1. **The opening delimiter `"""`** must be followed by a **source line terminator** before content begins. Do not place content characters immediately after the opening triple quotes.
2. **The body** may span multiple lines containing ordinary `"` characters without needing `\"`.
3. **The closing delimiter `"""`** marks the end. Its position affects the trailing newline character and how indentation is stripped.
4. **The value** is always an object of type `java.lang.String`: you can use `equals`, `length`, `lines`, `formatted`, and all APIs that accept `String`.

### Invalid and Valid Syntax

```java
// WRONG: missing newline after opening delimiter.
// String a = """hello""";

// WRONG: text on the same line as opening delimiter.
// String b = """hello
//             world""";

// CORRECT:
String c = """
        hello
        world
        """;
```

The invalid examples are commented out for illustration. The newline character immediately after the opening delimiter is **syntactically required**, but does not by itself create a blank line at the beginning of the content.

### Is There a Trailing `\n` or Not?

Closing delimiter placed **on its own line**:

```java
String a = """
        one
        two
        """;
```

The value of `a` is equivalent to `"one\ntwo\n"`, **with a trailing newline**.

Closing delimiter placed **at the end of the last content line**:

```java
String b = """
        one
        two""";
```

The value of `b` is equivalent to `"one\ntwo"`, **without a trailing newline**. Both forms are valid. When converting from legacy literals to text blocks, this is a place where the `String` value can easily change unintentionally.

## 3. Complete Java 17+ Program and Verified Output

Create a file named **`TextBlockDemo.java`** with the exact content below:

```java
public class TextBlockDemo {
    private static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        String escaped = "{\n  \"id\": \"BK-42\",\n  \"active\": true\n}";
        String textBlock = """
                {
                  "id": "BK-42",
                  "active": true
                }""";

        check(escaped.equals(textBlock), "old and new JSON differ");
        System.out.println("equivalent=" + escaped.equals(textBlock));
        System.out.println("startsWithBrace=" + textBlock.startsWith("{"));
        System.out.println("endsWithBrace=" + textBlock.endsWith("}"));
        System.out.println("containsQuotes=" + textBlock.contains("\"BK-42\""));

        String paragraph = """
                line one
                line two
                """;
        String inlineClose = """
                line one
                line two""";
        check(paragraph.equals("line one\nline two\n"),
                "expected trailing newline");
        check(inlineClose.equals("line one\nline two"),
                "unexpected trailing newline");
        System.out.println("trailingNewline=" + paragraph.endsWith("\n"));
        System.out.println("paragraphLines=" + paragraph.lines().count());
        System.out.println("inlineCloseNewline=" + inlineClose.endsWith("\n"));

        String joined = """
                alpha \
                beta
                """;
        check(joined.equals("alpha beta\n"), "line continuation failed");
        System.out.println("joined=" + joined.stripTrailing());

        String spaces = """
                A\s\s
                B
                """;
        check(spaces.equals("A  \nB\n"), "space escapes failed");
        System.out.println("spacesFirstLineLength="
                + spaces.substring(0, spaces.indexOf('\n')).length());

        String sql = """
                SELECT id, title
                FROM lesson
                WHERE active = ?
                """;
        System.out.println("sqlLines=" + sql.lines().count());

        String formatted = """
                Hello, %s!
                """.formatted("Java");
        System.out.println("formatted=" + formatted.strip());

        String path = """
                C:\\workspace\\java
                """;
        check(path.strip().equals("C:\\workspace\\java"),
                "backslash escaping failed");
        System.out.println("path=" + path.strip());

        String html = """
                <tag key="value">Text</tag>
                """;
        System.out.println("quoteEscapesNeeded="
                + !html.contains("key=\"value\""));
    }
}
```

**Compile and run** with JDK 17 or higher:

```bash
javac --release 17 -encoding UTF-8 TextBlockDemo.java
java TextBlockDemo
```

No preview flag is needed. The program uses `check` calls to throw `AssertionError` if the content does not match expectations; these checks execute even without `-ea` enabled.

**Exact standard output:**

```text
equivalent=true
startsWithBrace=true
endsWithBrace=true
containsQuotes=true
trailingNewline=true
paragraphLines=2
inlineCloseNewline=false
joined=alpha beta
spacesFirstLineLength=3
sqlLines=3
formatted=Hello, Java!
path=C:\workspace\java
quoteEscapesNeeded=false
```

### Why Do Those Results Occur?

- `equivalent=true`: the string written with `\n`, `\"` and the text block string have the exact same value. `startsWithBrace=true` and `endsWithBrace=true` confirm there is no extra blank line at the start or extra `\n` character after `}`.
- `containsQuotes=true`: the double quotes in the JSON are preserved as data, even though they do not need escaping in the text block source.
- `trailingNewline=true` and `inlineCloseNewline=false`: the position of the closing delimiter itself changes the final character of the string. `String.lines().count()` returns 2 for two lines of content; the trailing newline does not produce a third empty line when iterating with `lines()`.
- `joined=alpha beta`: the backslash at the end of the source line prevents a newline from being emitted between the two parts. The space before the backslash is preserved, so there is exactly one space between `alpha` and `beta`.
- `spacesFirstLineLength=3`: `A\s\s` has a length of three characters before `\n`, consisting of `A` and two spaces.
- `sqlLines=3`: the SQL statement in the example spans three lines; the text block itself does not execute the query.
- `formatted=Hello, Java!`: a text block is still a `String`, so `formatted("Java")` can be called on it. `strip()` is only used when printing so that there is no trailing newline.
- `path=C:\workspace\java`: a backslash intended to appear in the value still needs to be represented as `\\` in Java source.
- `quoteEscapesNeeded=false`: individual `"` characters in HTML do not need `\"` when written in a text block.

## 4. Automatic Indentation: Keeping Useful Layout, Stripping the Excess

A text block **does not simply copy every space verbatim from the editor**. The compiler performs *incidental indentation* processing so that you can place a text block inside a method or code block without having all of the source code indentation added to the actual value.

```java
static String html() {
    return """
            <main>
              <h1>Java</h1>
            </main>
            """;
}
```

The return value of the method looks like:

```text
<main>
  <h1>Java</h1>
</main>
```

The common source-code indentation is stripped, while the **relative indentation** of `<h1>` is preserved. When the closing delimiter `"""` is placed on its own line, **the indentation position of the closing delimiter participates in determining how much whitespace is stripped**. Shifting the closing delimiter left or right can change the resulting `String` value.

**Best practices:**

- Maintain a consistent indentation style and avoid mixing tabs and spaces, because tab width depends on the editor while language rules do not depend on how the editor displays them.
- Do not rely solely on counting spaces visually in the source code to assume the output has that exact number of spaces.
- For data requiring exact whitespace, write `equals` tests or check each line's `length`.
- You can use the compiler option `javac -Xlint:text-blocks` to receive warnings about unusual whitespace formatting in text blocks.
- If you truly want to add an indentation level to a string, consider `String.indent(int)` with explicit tests; avoid adding spaces and assuming the compiler will keep all of them.

### Trailing Whitespace Differs from Indentation

Spaces **at the end of each line** in a text block are generally treated by the compiler as incidental whitespace and removed. This design makes source code less sensitive to editors that automatically strip trailing spaces, but requires attention for fixed-width text table formats.

If trailing spaces on a line are mandatory, use the `\s` escape:

```java
String value = """
        A\s\s
        B
        """;
```

The value is `"A  \nB\n"`. The `\s` escape is translated into a space **after** whitespace stripping, so both spaces are preserved. An alternative is `\040` (octal escape), though `\s` is clearer for expressing a space.

**Do not replace `\s` with the Unicode escape `\u0020` expecting the same behavior:** Unicode escapes are processed earlier when reading source code and do not have the same effect of protecting trailing whitespace.

## 5. Text Blocks Still Process Java Escapes

A text block is **not a raw string**. Therefore, distinguish between what Java lets you write directly more easily and what Java still interprets as escapes.

| Form in Java Source | Meaning in `String` Value | When Needed |
| --- | --- | --- |
| Ordinary `"` | A double quote | Can be written directly in JSON/HTML/XML |
| `\n` | Explicit newline | When a newline is needed at a different position than in the source |
| `\t` | Tab | When formatting requires an actual tab character |
| `\\` | A single backslash | File paths, regexes, or data needing `\` |
| `\s` | A single space | To preserve intentional trailing whitespace |
| Backslash immediately before source newline | **No newline at that boundary** | Splitting a long value line across multiple source lines |
| `\"` | Escaped double quote | Useful when content contains multiple consecutive double quotes |

### Ending a Line with a Backslash to Join Content

```java
String sentence = """
        part one \
        part two
        """;
```

The value is equivalent to `"part one part two\n"`: the backslash at the end of the line omits the newline at that position. This mechanism is useful when **a long source line must wrap** while the target data must stay continuous; do not use it when a newline is actually needed, such as a new line in JSON or SQL.

### Paths and Regexes Still Require Backslash Escapes

```java
String path = """
        C:\\workspace\\java
        """;
```

The value has a single backslash at each position `C:\workspace\java` (and a trailing newline because the closing delimiter is on its own line). Writing `C:\workspace\java` literally in source causes Java to interpret some backslash sequences as escapes or produce a syntax error.

Similarly, a regular expression that needs a `\` in the **regex value** must still be written properly in the Java literal (for example `"\\d+"` if you want regex `\d+`). You cannot drop all escapes just because you are using a text block.

### Three Consecutive Double Quotes Are a Special Case

`"""` denotes the end of a text block. A single `"` or two consecutive `""` in content normally do not need escaping; however, **three consecutive quotes** may be parsed by the compiler as the closing delimiter. When the data itself needs three consecutive double quotes, escape one of the quotes appropriately or construct the string differently. This is completely different from JSON/HTML cases that have many **non-consecutive** double quotes.

## 6. Practical Applications: JSON, SQL, HTML, and Simple Templates

### Readable JSON Still Requires Valid JSON Data Construction

```java
String json = """
        {
          "user": {
            "id": 42,
            "active": true
          },
          "roles": ["reader", "editor"]
        }
        """;
```

The JSON structure now resembles an actual JSON file, useful for examples, fixtures, or documentation. However, **javac does not validate JSON schemas**. When values come from users, do not concatenate them directly while ignoring JSON character escaping rules; use a serializer or JSON builder when appropriate.

If the requirement is **JSON data equivalence** rather than byte/character string equivalence, parse and compare the structure. Two JSON documents can have the same meaning yet differ in whitespace; `String.equals` will return `false`.

### Clear SQL Formatting Does Not Protect Against Injection

```java
String sql = """
        SELECT id, title
        FROM lessons
        WHERE owner_id = ?
          AND active = ?
        ORDER BY id
        """;
```

This is only a `String` containing SQL; there is no database connection or query execution yet. When using JDBC, pass values through a `PreparedStatement`, for example:

```java
// Snippet: assumes Connection connection and long ownerId already exist.
try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
    statement.setLong(1, ownerId);
    statement.setBoolean(2, true);
    try (java.sql.ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

The JDBC snippet is **illustrative code**, not a standalone runnable program. It requires a matching connection, driver, table, and data. **Text blocks do not prevent SQL injection**. Parameter binding remains a security requirement whenever dynamic values are present.

### HTML Keeps Unescaped Double Quotes and Readable Structure

```java
String html = """
        <section class="lesson">
          <h2>Text blocks</h2>
          <p>Java 15+</p>
        </section>
        """;
```

No `\"` is needed for the `class="lesson"` attribute. However, a text block **does not automatically HTML-escape user data**. If dynamic data needs to be interpolated, use an appropriate escaping mechanism or template engine to avoid rendering bugs and HTML/script injection risks.

### Text Blocks Do Not Automatically Interpolate Variables

```java
String name = "Java";
String greeting = """
        Hello, %s!
        """.formatted(name);

System.out.println(greeting.strip()); // Hello, Java!
```

`%s` is only substituted when `String.formatted(...)` is called; it is **not automatically replaced** by the text block syntax. When inserting data into JSON, SQL, or HTML, you must still follow the escaping, serialization, or binding rules of the target format. `formatted` is a `String` formatting tool, not an automatic safety guarantee.

## 7. Refactoring Legacy Strings to Text Blocks Without Changing Behavior

The recommended process for a piece of code containing many `"..." + ` and `\n`:

1. **Capture the legacy string value** via a unit test or comparison check. Identify exact double quotes, newlines, backslashes, spaces, Unicode, and whether there is a trailing newline.
2. **Replace with a text block** having readable content. Use double quotes directly where possible.
3. **Place the closing delimiter in the right position** to keep or omit the trailing `\n`. Do not assume closing on its own line always matches legacy data.
4. **Review the indentation** that the compiler will strip. If there is fixed-width data, add tests for length and indentation.
5. **Preserve necessary escapes** such as `\\`, `\t`, `\s`, and places where three consecutive double quotes must be handled.
6. **Compile and compare** the new string with the old string using `String.equals` if the goal is to preserve exact values; do not just eyeball whether the lines look similar.
7. **Validate against the target format**: parse the JSON, test SQL with parameter binding, or render HTML/XML if the deliverable depends on the actual content.
8. **Do not inadvertently alter dynamic data handling**. Migrating from legacy literals to text blocks does not change security or validation requirements.

A simple regression check:

```java
// Snippet placed inside a method.
String oldValue = "row1\nrow2";
String newValue = """
        row1
        row2""";

if (!oldValue.equals(newValue)) {
    throw new AssertionError("Text block changed the string");
}
```

Here the two strings are character-for-character equal. Simply moving the closing delimiter of `newValue` onto its own line makes the value differ from `oldValue` due to the added trailing newline.

## 8. Common Misconceptions and Pitfalls

| Misconception / Error | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Writing `"""hello"""` on one line | Invalid text block opening syntax | Place a newline after the opening `"""` |
| Thinking text blocks are raw strings | Java still interprets escapes | Keep `\\` for backslash; verify `\n` and `\t` |
| Closing on its own line when no trailing newline is wanted | Java includes the trailing `\n` | Close right after the last content or adjust and verify |
| Shifting the closing delimiter left/right without testing | Can alter incidental indentation | Compare string values and check whitespace |
| Typing trailing spaces in the editor to preserve them | Java may strip them | Use `\s` or an explicit representation |
| Assuming `"` in a text block always needs `\"` | Individual double quotes need no escaping | Write JSON/HTML quotes directly |
| Putting three consecutive double quotes inside the body | May be parsed as the closing delimiter | Escape one quote or restructure |
| Thinking text blocks validate JSON/SQL | `javac` only checks Java literal syntax | Parse or validate the target format separately |
| Concatenating untrusted data directly into SQL | SQL injection still occurs | Use `PreparedStatement` |
| Expecting variables to be interpolated automatically | Text blocks have no built-in variable interpolation | Use `formatted` or a dedicated API |
| Using a text block for a short string with no layout | Can make code more verbose | Keep using `"..."` literal if clearer |
| Only visually inspecting source to assume equality with legacy string | Misses newline/indentation/escape differences | Test `equals` and target-format semantics |

## 9. Self-Check Questions

**1.** Why is `"""hello"""` invalid even though `"hello"` is valid?

Because a text block requires a line terminator immediately after the opening `"""`. A regular `"hello"` literal has no such requirement.

**2.** Are the following two snippets equal?

```java
String a = "hello\nworld";
String b = """
        hello
        world""";
```

Yes. Both equal `"hello\nworld"`. If the closing delimiter of `b` is moved onto its own line, `b` will gain a trailing newline.

**3.** Why can string data in JSON be written just like real JSON, while Windows paths still require attention to `\\`?

Double quotes and ordinary line breaks appear directly in a text block, but backslash remains Java's escape introducer. A text block is not a raw string.

**4.** What problem does `\s` solve?

It produces a space character processed after the incidental whitespace stripping step, making it useful for preserving trailing spaces when exact data is required.

**5.** Is inserting a user value into a SQL text block via `formatted` already safe?

No. Use parameter binding via `PreparedStatement` instead of interpolating input directly into a SQL statement. Text block syntax does not change anti-injection rules.

**6.** When replacing `"..." + ` with a text block, what is the most direct check if exact value preservation is required?

Create both `String` values (old and new) and use `oldValue.equals(newValue)`, combined with tests covering target data cases sensitive to newlines, whitespace, or encoding.

## 10. Official and Current References

- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standardization of text blocks in Java 15.
- [Oracle — Programmer's Guide to Text Blocks (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): syntax, trailing newline, incidental whitespace, escapes, and layout guidelines.
- [Oracle — Text Blocks (Java 26)](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html): updated language documentation on text blocks.
- [Java Language Specification — Text Blocks, `3.10.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): syntax rules and text block values.

**Key takeaway:** text blocks reduce `\n`, `\"`, and `+` when representing multiline strings, yet **they remain `String` values with specific indentation, line-break, and escape rules**. When refactoring, preserve exact values and continue securing dynamic data properly.
