# Text Blocks and Multi-Line String Representation in Java 15+

## Lesson Objectives

After this lesson, you will be able to read and write text blocks to represent multi-line strings in Java; accurately predict the newline characters, whitespace, and quotation marks stored in a `String`; choose between text blocks, traditional string literals, and dynamic string construction; and avoid common pitfalls when embedding JSON, SQL, HTML, or test data.

**Version scope:** Text blocks have been an official Java syntax since **Java 15 (JEP 378)** and continue to be supported in modern Java versions. A text block is a way to write a `java.lang.String` value—it is not a new data type, not a raw string, and does not perform automatic variable interpolation.

## 1. What Problem Do Text Blocks Solve?

With traditional double quotes (`"..."`), a string spanning multiple lines must represent line breaks with `\n` and often must escape embedded `"` characters. Consider the following example inside a method:

```java
String traditional = "{\n" +
                     "  \"name\": \"Lan\"\n" +
                     "}\n";

String textBlock = """
        {
          "name": "Lan"
        }
        """;

System.out.println(traditional.equals(textBlock)); // true
```

Both produce the **exact same `String`**: `"{\n  \"name\": \"Lan\"\n}\n"`. Text blocks preserve multi-line structure directly in source code, which is especially useful for JSON, HTML, SQL, XML, long messages, and sample data. They only change how a string is *represented* in source code; operations such as `length()`, `equals()`, `contains()`, or passing the value to a method work just like with a traditional `String`.

## 2. Opening and Closing Text Block Delimiters

```java
String greeting = """
        Xin chào,
        Chào mừng đến với Java!
        """;
```

A text block has three parts:

1. **Opening delimiter** `"""`, followed only by optional horizontal whitespace and then a **mandatory line terminator**. Therefore, `String s = """hello""";` is a syntax error.
2. **Content** starting on the next line, which may span multiple lines and include ordinary `"` characters without `\"`.
3. **Closing delimiter** `"""`. Its position affects leading indentation and whether there is a trailing newline.

The line terminator immediately after the opening delimiter only ends the opening line syntactically; **it does not add a leading blank line to the value**. In the example above, the actual string is `"Xin chào,\nChào mừng đến với Java!\n"`: there is exactly one `\n` between the two lines and one `\n` after the exclamation mark.

A text block can also represent an empty string:

```java
String empty = """
        """;
System.out.println(empty.isEmpty()); // true
```

For a short single-line string, `String name = "Lan";` is usually easier to read than a text block.

## 3. Three Steps Java Uses to Process Text Block Content

At compile time, Java determines the value of a text block in the following order:

1. **Normalize line terminators** in the source content (`CRLF` or `CR` becomes `LF`, i.e., `\n`). Consequently, a text block's value does not automatically turn into `\r\n` when running on Windows.
2. **Strip incidental indentation and trailing whitespace**. Java examines the common indentation of non-blank content lines and the position of the closing delimiter to separate source-formatting indentation from indentation meant to remain in the data.
3. **Process escape sequences** such as `\n`, `\t`, `\\`, `\s`, and the line continuation backslash `\`. Escapes are processed after whitespace stripping, so they can be used to intentionally preserve trailing spaces.

This order matters: an ordinary space at the end of a line may be stripped, whereas `\s` is translated into a space in the final step and is preserved.

### 3.1. Common Indentation Does Not Become Part of the String

```java
String tree = """
        root
          child
            leaf
        """;

System.out.println(tree.equals("root\n  child\n    leaf\n")); // true
```

The result stored in `tree` is:

```text
root
  child
    leaf
```

The `root` line has no leading spaces; `child` preserves two spaces and `leaf` preserves four spaces according to the hierarchy. The spaces used on the left to align the Java source code are removed.

**Note on the closing delimiter:** The indentation of the line containing `"""` also affects how much whitespace is stripped. Typically, align the closing delimiter with the least-indented content lines. If you intentionally move the closing delimiter to the left, part of the leading indentation of content lines can become part of the string data. Avoid mixing tabs and spaces in the indentation of the same text block because tab display widths can be misleading.

### 3.2. With or Without a Trailing `\n`?

**Has a trailing newline** when the closing delimiter is on its own line after the content:

```java
String withFinalNewline = """
        first
        second
        """;

System.out.println(withFinalNewline.equals("first\nsecond\n")); // true
```

**No trailing newline** if the closing delimiter immediately follows the last character:

```java
String withoutFinalNewline = """
        first
        second""";

System.out.println(withoutFinalNewline.equals("first\nsecond")); // true
```

Alternatively, keep the closing delimiter on its own line and use a **trailing backslash** to suppress that `\n`:

```java
String alsoWithoutFinalNewline = """
        first
        second\
        """;

System.out.println(alsoWithoutFinalNewline.equals("first\nsecond")); // true
```

The `\` must be the last character on the content line; do not place any other character after it. A single `\n` difference can cause `equals()` tests to fail or distort file formats, request bodies, or snapshots.

### 3.3. Splitting Source Lines Without Inserting a Newline

A `\` immediately before a line terminator allows splitting a long line in source code while still producing **a single line of text**:

```java
String sentence = """
        Học Java \
        từ ví dụ thực tế.\
        """;

System.out.println(sentence.equals("Học Java từ ví dụ thực tế.")); // true
```

The space between the two phrases in the result above comes from the space before `\` on the first line. When special line joining is not needed, let lines appear naturally.

### 3.4. Preserving Trailing Whitespace with `\s`

Whitespace typed directly at the end of a text block line is normally stripped. If a format genuinely requires a trailing space, use the `\s` escape, which represents a single space:

```java
String padded = """
        X\s
        Y\s
        """;

System.out.println(padded.equals("X \nY \n")); // true
```

In cases where multiple spaces are needed, you can write multiple `\s` escapes or use the octal space escape `\040`. Do not use `\u0020` as a substitute here: Java Unicode escapes are processed too early to protect trailing whitespace.

## 4. Double Quotes, Backslashes, and Active Escapes

Text blocks reduce the need for escaping, but they are **not raw strings**:

- Single `"` or pairs `""` in content can usually be written directly, which is very convenient for HTML/JSON.
- To represent three consecutive double quotes without ending the text block, escape at least one quote in that sequence; writing `\"\"\"` is an explicit way.
- Standard Java escapes still work: `\n` (LF), `\r` (CR), `\t` (tab), `\\` (backslash), `\"` (double quote), `\s` (space), and `\` before a line terminator (line continuation).
- When a literal backslash character is needed, it must be escaped as `\\`. For example, the Java string literal `"C:\\temp\\logs"` and a text block containing `C:\\temp\\logs` both produce literal backslashes, though a text block is usually not the best choice for a short file path.

Example embedding quotes without escaping HTML attributes:

```java
String html = """
        <a href="https://example.com" title="Java">Đọc thêm</a>
        """;
```

Example when three consecutive double quotes are genuinely needed in the content:

```java
String threeQuotes = """
        Ba dấu nháy kép: \"\"\"
        """;

System.out.println(threeQuotes.endsWith("\"\"\"\n")); // true
```

Be sure to distinguish between ordinary `"` characters in content and the `"""` sequence that can be interpreted as the closing delimiter.

## 5. Practical Applications

### 5.1. Embedding Structured JSON or HTML

```java
String json = """
        {
          "id": 101,
          "name": "Lan",
          "roles": ["reader", "writer"],
          "active": true
        }
        """;
```

JSON double quotes are much more readable than concatenating literals with `+`. The content is still a plain `String`; it is neither parsed nor validated as JSON. If the JSON contains **dynamic or untrusted data**, use a JSON library to serialize and properly escape the data rather than manually interpolating values inside quotes.

### 5.2. Writing Multi-Line SQL Statements

```java
String sql = """
        SELECT id, title
        FROM books
        WHERE category_id = ?
        ORDER BY title
        """;
```

This formatting preserves the query layout. When passing user values into SQL, use `PreparedStatement` and bind parameters to the `?` placeholders. Text blocks only improve code readability; by themselves, they **do not** prevent SQL injection.

### 5.3. Creating Messages with Placeholders

```java
String message = """
        Xin chào, %s!
        Bạn có %d thông báo mới.\
        """.formatted("Lan", 3);

System.out.println(message.equals(
        "Xin chào, Lan!\nBạn có 3 thông báo mới.")); // true
```

`String.formatted(...)` substitutes placeholders according to format specifiers, which is different from automatic variable interpolation. Control input data when generating JSON, HTML, SQL, or text in a structured format because `formatted` does not escape values for target formats.

### 5.4. When Content Must Be Built from Dynamic Lines

If lines come from a list, file, or runtime computation, use an appropriate API such as `String.join("\n", lines)` or `StringBuilder`. Text blocks are best suited when **the layout is largely known at the time of writing source code**.

## 6. Complete Compilable and Runnable Example

Save the following code as `TextBlockDemo.java` (UTF-8). The program checks easily confused differences directly instead of relying on how a terminal displays whitespace.

```java
public class TextBlockDemo {
    public static void main(String[] args) {
        String traditional = "{\n  \"name\": \"Lan\"\n}\n";
        String json = """
                {
                  "name": "Lan"
                }
                """;

        String noFinalNewline = """
                line 1
                line 2\
                """;

        String trailingSpace = """
                X\s
                """;

        String greeting = """
                Hello, %s!\
                """.formatted("Lan");

        System.out.println("same=" + traditional.equals(json));
        System.out.println("endsNL=" + json.endsWith("\n"));
        System.out.println("noFinalNL="
                + noFinalNewline.equals("line 1\nline 2"));
        System.out.println("trailingSpace="
                + trailingSpace.equals("X \n"));
        System.out.println("greeting=" + greeting);
    }
}
```

Compile and run with JDK 15 or later (for example JDK 17, 21, or newer):

```bash
javac -encoding UTF-8 TextBlockDemo.java
java TextBlockDemo
```

**Exact stdout:**

```text
same=true
endsNL=true
noFinalNL=true
trailingSpace=true
greeting=Hello, Lan!
```

What these checks confirm: `same=true` proves a text block and a traditional literal can produce the exact same value; `endsNL=true` demonstrates the trailing newline when the closing delimiter is on its own line; `noFinalNL=true` confirms `\` suppresses the trailing newline; and `trailingSpace=true` confirms `\s` preserves a space. No preview flag is needed because text blocks have been a standard feature since Java 15.

## 7. Common Pitfalls and How to Check

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `String s = """abc""";` reports a syntax error | Opening `"""` must be followed by a line terminator | Move content to a new line after the opening delimiter or use literal `"abc"` |
| Content comparison differs despite looking identical | Trailing `\n` is present or missing | Check `endsWith("\n")` or `equals(...)`; choose closing delimiter/`\` placement intentionally |
| String has too much or too little leading whitespace | Common indentation and closing delimiter indentation affect stripping | Align the closing delimiter with content indentation, use spaces consistently; verify the actual value |
| Trailing space on a line disappears | Java strips trailing whitespace in text blocks | Use `\s` or `\040` when preserving trailing space is genuinely needed |
| Path contains unexpected `\t` or `\n` | Text blocks still process escapes | Escape backslashes as `\\` or use an appropriate literal |
| Need to embed three consecutive `"` characters | The `"""` sequence would close the text block | Escape at least one quote in that sequence |
| Dynamic JSON/SQL content is malformed or unsafe | Text blocks do not automatically serialize/escape/bind | Use an appropriate JSON library or `PreparedStatement` |
| Output mismatches across operating systems | Text blocks normalize newlines to `\n` | Determine whether output requires LF or CRLF; if needed, convert at the output boundary |

To detect inconsistent indentation or unintended stripping of trailing spaces, you can compile with `javac` warnings enabled:

```bash
javac -Xlint:text-blocks -encoding UTF-8 TextBlockDemo.java
```

**Verification tip:** For data where exact bytes or characters matter (snapshots, signed strings, payloads, exported files), compare with `equals` against an expected value or write a unit test; `println` alone can hide trailing spaces. When generating file output, specify newline requirements explicitly rather than relying on editor appearance.

## 8. Choosing the Right String Representation

| Need | Recommendation |
| --- | --- |
| Short, single-line string | String literal `"..."` |
| Static multi-line content with readable JSON/HTML/SQL | Text block `""" ... """` |
| Multiple lines generated dynamically from a list | `String.join`, `StringBuilder`, or a dedicated API |
| Substituting a few placeholders into a simple text template | Text block combined with `.formatted(...)`; manage escaping rules carefully |
| Generating JSON/SQL with external data | JSON serializer or parameterized queries; use text blocks only for static templates |

## Key Takeaways

**A text block is a way to declare a multi-line `String` that has been stable since Java 15.** Always ask yourself: does the string have a trailing `\n`, what indentation is preserved, which escapes are interpreted, and does dynamic content require a dedicated API? Answering those four questions accurately will help you use text blocks consistently in modern Java code.

### Official Documentation

- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378)
- [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html)
- [Oracle — Text Blocks in Java](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html)
- [Java Language Specification — Text Blocks, §3.10.6](https://docs.oracle.com/javase/specs/jls/se26/html/jls-3.html#jls-3.10.6)
