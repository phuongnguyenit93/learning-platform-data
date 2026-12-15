# Distinguishing Text Blocks from Raw Strings That Do Not Process Escapes in Java

## 1. Key Point: A Text Block Is **Not** a Raw String

A **text block** in Java is a way to write a multiline `String` using a delimiter of three double quotes `"""`. It makes SQL, JSON, HTML, or message snippets much easier to read, but it **still processes Java escape sequences**.

Example:

```java
String value = """
        First line
        Second line
        """;
```

This is a declaration inside a method. The actual string contains two lines and a trailing newline: `"First line\nSecond line\n"`.

Concept comparison:

- **Java text block**: multiline syntax that strips common indentation (*incidental indentation*), normalizes line terminators, and decodes escape sequences; the resulting type is `java.lang.String`.
- **Raw string literal** in the usual sense found in some other languages: content is kept mostly verbatim, and `\` is not treated as starting a language escape.
- **Java has no standard raw string literal syntax replacing text blocks** across the stable Java 17/21 releases in use. Writing `"""..."""` **does not** turn on a raw mode; `\` inside it still carries Java syntax meaning.

**Java 14 context:** Text blocks were a preview feature in Java 13/14 and became a standard feature in **Java 15** (JEP 378). This lesson uses only stabilized syntax running on JDK 17 or newer, without `--enable-preview` or legacy preview rules.

Keep one sentence in mind: **text blocks change how multiline strings are laid out, not Java's escape mechanism**.

## 2. Two Different Notations Can Produce the Same `String`

Ordinary Java strings use `"..."`; text blocks use `"""` and require a newline after the opening delimiter. Both produce `String` objects, and escapes are still decoded by Java.

```java
String ordinary = "A\nB";
String block = """
        A
        B""";

System.out.println(ordinary.equals(block)); // true
```

Snippet inside a method. Both strings contain `A`, one LF newline character, and then `B`; because the closing delimiter of the text block is right after `B`, the text block has **no** trailing LF.

A text block can also use the `\n` escape instead of a physical line break:

```java
String escaped = """
        A\nB""";

String physical = """
        A
        B""";

System.out.println(escaped.equals(physical)); // true
```

This shows that `\n` inside a text block **is not kept verbatim as two characters** (backslash and `n`): Java turns it into a newline character, just as in an ordinary string literal.

## 3. Table of Escapes to Distinguish

| Java source inside a text block | Meaning when creating the `String` | When you need to keep a literal `\` |
| --- | --- | --- |
| `\n` | One LF character (newline) | Write `\\n` to get the two characters `\` and `n` |
| `\t` | One tab character | Write `\\t` to get backslash and `t` |
| `\r` | One carriage return character | Write `\\r` to get backslash and `r` |
| `\f` | One form feed character | Write `\\f` if the text needs `\f` |
| `\\` | One backslash character | This notation itself is how you keep `\` |
| `\"` | One double quote character | Single `"` inside a text block usually needs no escape |
| `\s` | One U+0020 space | Use when preserving a space, especially at the end of a line |
| `\` immediately before a line terminator | Omits that line terminator (line continuation) | If you want a real backslash character, use `\\` and consider the newline |
| An escape unsupported by Java, e.g. `\d` | **Compile-time error (illegal escape character)** | Write `\\d` to produce the two characters `\` and `d` |

The table describes **source characters** inside a text block; if you copy the first column's characters into an ordinary `String`, their Java escape meaning remains the same.

Note: Java escapes are not the same as JSON, SQL, regex, or other language escapes. If you embed a string across multiple syntax layers, each layer may have its own decoding rules. For example, `\\d` in **Java code** produces a string containing a backslash and `d`, which the **regex** engine will read as `\d` (digit pattern).

### Do Double Quotes Still Need Escaping?

Text blocks make ordinary `"` characters clean and readable:

```java
String json = """
        {"name": "Lan", "active": true}
        """;
```

There is no need for `\"` on every double quote in JSON because one or two `"` characters do not close a text block. However, if the content must include **three consecutive double quotes** that could be parsed as the closing delimiter, you must appropriately escape at least one quote. For that reason as well, a text block is **not** a "totally verbatim" text zone.

## 4. Most Common Pitfall: Windows Paths

Suppose you want to store the path text:

```text
C:\temp\file.txt
```

In Java code, a single backslash in `\t` and `\f` is interpreted as **tab** and **form feed** respectively, rather than directory separators. This example is **semantically wrong** even though both `\t` and `\f` are valid escapes:

```java
String wrongPath = """
        C:\temp\file.txt""";
```

The resulting string no longer resembles the intended path: `\t` becomes a tab, and `\f` becomes a form feed. Paths containing unsupported Java escapes (such as `\U`) will even fail with a **compile-time error**.

Write it properly by **doubling the backslashes in source code**:

```java
String windowsPath = """
        C:\\temp\\file.txt""";

System.out.println(windowsPath.equals("C:\\temp\\file.txt")); // true
```

Here both Java literals produce the exact same value. In memory, `windowsPath` contains **only one `\` character at each separator position**. Having to write `\\` to obtain one backslash clearly proves that text blocks still process escapes.

For actual file paths in an application, prefer `java.nio.file.Path` to represent and manipulate paths rather than manually concatenating OS separators. Text blocks only improve how fixed source literals are written; they do not replace path APIs.

## 5. Regular Expressions: Two Syntax Layers (Java and Regex)

A regex pattern uses `\d` to represent a digit. However, `\d` is **not a valid Java escape**, so you cannot write `\d` directly in a text block and expect Java to leave it intact. This example **intentionally does not compile**:

```java
// String regex = """
//         \d{3}-\d{2}"""; // illegal escape character
```

Correct: write `\\d` in Java source so the resulting string contains `\d` for the regex engine to interpret:

```java
String regex = """
        \\d{3}-\\d{2}""";

System.out.println("123-45".matches(regex)); // true
System.out.println("ABC-DE".matches(regex)); // false
```

We are passing through two layers:

1. **Java source → String:** `\\d` in Java source produces `\d` in the string.
2. **String → regex engine:** `\d` in the regex string is interpreted by the matcher as the digit character class.

Text blocks **do not bypass the first layer**. For complex regexes, consider helper libraries, building patterns from components, or documenting the escaping clearly instead of treating text blocks as raw strings.

## 6. JSON Containing Backslashes: Watch Both Decoding Passes

JSON also has its own escapes. For instance, a **JSON value** representing the path `C:\temp\file.txt` must contain a JSON string whose backslashes are JSON-escaped:

```json
{"path":"C:\\temp\\file.txt","note":"a\nb"}
```

In this JSON example, the `path` string has **two backslashes in the JSON text** at each separator so the JSON decoder produces one actual backslash in the value. `note` contains the JSON escape `\n` so the decoder turns it into a newline character when parsing.

When **writing that JSON text inside Java source**, you must handle an additional Java escape layer:

```java
String json = """
        {"path":"C:\\\\temp\\\\file.txt","note":"a\\nb"}""";
```

Layer-by-layer breakdown:

| What you want to represent | JSON text after creating the `String` | Java code in the text block |
| --- | --- | --- |
| Backslash in the path value | `\\` | `\\\\` |
| Newline in the note value | `\n` | `\\n` |
| Double quote delimiting JSON | `"` | `"` (no separate escape needed) |

Read from **right to left**: Java processes the source code first; the JSON parser processes the JSON text afterward. Missing one escape layer produces invalid JSON or unexpected values.

**Practical recommendation:** If the JSON content is **static and verified**, text blocks are convenient for fixtures/samples. If the JSON includes **dynamic user values**, use a JSON serializer library (such as Jackson in projects configured with it) so the serializer handles JSON character encoding; never concatenate strings manually or call `formatted(...)` assuming text blocks handle JSON escaping.

## 7. Beyond Escapes: Text Blocks Also Process Indentation and Line Terminators

An ideal raw string literal usually implies "keep the typed text verbatim". Java text blocks apply two major transformations **in addition to escape sequences**:

### 7.1. Incidental Indentation

```java
String example = """
        outer
          inner
        """;
```

Equivalent content:

```java
String same = "outer\n  inner\n";
```

Java strips the common left margin so source code can be cleanly indented inside classes and methods. The **two intentional spaces** before `inner` are kept. The closing delimiter's position and blank lines also affect common margin calculation; if exact whitespace matters, write a test on the string.

### 7.2. Line Ending Normalization

Text blocks normalize all line terminator types in source content to **LF** (`\n`). Therefore, the resulting Java content does not necessarily preserve CRLF from the source file. Do not treat line breaks inside a text block as a "raw bytes" mechanism.

If an OS-dependent line separator is needed when emitting text, construct it explicitly at the output stage (e.g., using `System.lineSeparator()` in an appropriate pipeline), though you should not blindly convert all LF to CRLF if the target format requires LF.

### 7.3. The Final Line

```java
String withNewline = """
        hello
        """;

String withoutNewline = """
        hello""";

System.out.println(withNewline.endsWith("\n")); // true
System.out.println(withoutNewline.endsWith("\n")); // false
```

When the closing delimiter sits **on its own line** right after the content line, the string normally ends with LF. When the closing delimiter sits **immediately after the text**, there is no trailing LF from that closing boundary. Check this carefully when building messages, SQL, HTML, or snapshot tests.

## 8. Two Escapes with Special Meaning in Multiline Layout

### 8.1. `\s` Preserves Trailing Spaces

Java strips unintentional trailing whitespace when processing a text block. The `\s` escape is interpreted **after the whitespace-stripping step**, so it can be used to keep a space at the end of a line:

```java
String text = """
        X\s
        """;

System.out.println(text.equals("X \n")); // true
```

`\s` produces one U+0020 space character immediately before `\n`. It is useful when trailing whitespace is meaningful in the target format, though relying on trailing whitespace unnecessarily is usually discouraged because it is hard to spot during code review.

### 8.2. Trailing Backslash Joins Two Physical Lines

Java supports **line continuation** in text blocks: a backslash at the end of a content line causes that line break to be omitted from the result:

```java
String joined = """
        hello\
        world
        """;

System.out.println(joined.equals("helloworld\n")); // true
```

The string contains `helloworld` on a single line followed by the trailing LF of the `world` line. The `\` at the end of the line **does not become a literal backslash** in the output. This behaves completely differently from what one would expect of a raw string.

Use line continuation when you want clean source formatting without a newline in the result; if the output needs two separate lines, **do not put a line-continuation backslash**.

## 9. Standalone Java 17+ Program: Verifying Each Difference

Save the entire code as **`Main.java`**. The program prints strings in an easy-to-inspect form: the `visible` method displays newlines, tabs, and backslashes as text escapes so you do not confuse actual characters with terminal formatting.

```java
public class Main {
    static String visible(String value) {
        return value.replace("\\", "\\\\")
                .replace("\n", "\\n")
                .replace("\t", "\\t")
                .replace("\r", "\\r");
    }

    public static void main(String[] args) {
        String escapedNewline = """
                left\nright""";
        String physicalNewline = """
                left
                right""";

        String tabCharacter = """
                A\tB""";
        String literalBackslashT = """
                A\\tB""";

        String path = """
                C:\\temp\\file.txt""";

        String regex = """
                \\d{3}-\\d{2}""";

        String json = """
                {"path":"C:\\\\temp\\\\file.txt","note":"a\\nb"}""";

        String oneSpace = """
                X\s
                """;

        String joined = """
                hello\
                world
                """;

        System.out.println("LINES_EQUAL=" + escapedNewline.equals(physicalNewline));
        System.out.println("TAB_CHARACTER=" + visible(tabCharacter));
        System.out.println("BACKSLASH_T=" + visible(literalBackslashT));
        System.out.println("PATH=" + visible(path));
        System.out.println("REGEX_MATCH=" + "123-45".matches(regex));
        System.out.println("JSON=" + visible(json));
        System.out.println("TRAILING_SPACE=" + oneSpace.equals("X \n"));
        System.out.println("JOINED=" + visible(joined));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Exact stdout:**

```text
LINES_EQUAL=true
TAB_CHARACTER=A\tB
BACKSLASH_T=A\\tB
PATH=C:\\temp\\file.txt
REGEX_MATCH=true
JSON={"path":"C:\\\\temp\\\\file.txt","note":"a\\nb"}
TRAILING_SPACE=true
JOINED=helloworld\n
```

**Note on reading stdout:** `visible(...)` intentionally turns **one backslash in the original string into two backslashes when printing**. Therefore, `PATH=C:\\temp\\file.txt` does *not* mean the `path` string holds two backslashes at each position; that is only a printing convention to reveal each actual `\`. Similarly, in `TAB_CHARACTER=A\tB`, `\t` is two characters **produced by `visible` to represent one actual tab**; whereas `BACKSLASH_T=A\\tB` shows an original string that already contained a backslash and `t`.

The `JSON=...` line is likewise rendered through `visible`; it is not the raw byte-for-byte JSON content. To genuinely validate the JSON, pass the `json` variable (unprocessed by `visible`) to a JSON parser.

Verified cases:

1. `LINES_EQUAL=true`: a newline written as `\n` and a physical newline are equivalent in this case.
2. `TAB_CHARACTER` differs from `BACKSLASH_T`: `\` alters the content depending on whether it is escaped.
3. `PATH` preserves directory separators because the source uses `\\`.
4. `REGEX_MATCH=true`: Java produces the regex string containing `\d` so the engine matches the digit pattern.
5. `JSON`: the text has the proper backslash layers for the path and the JSON newline escape.
6. `TRAILING_SPACE=true`: the `\s` escape yields a space at the end of the line.
7. `JOINED=helloworld\n`: the trailing backslash removed the physical newline between `hello` and `world`.

## 10. Common Misconceptions and Pitfalls

| Misconception / mistake | Reality | How to fix |
| --- | --- | --- |
| "Triple double quotes are raw strings" | Text blocks still process escapes, indentation, and line endings | Treat it as a multiline `String`, and test actual characters |
| "`\t` in a text block is backslash + letter t" | `\t` becomes a tab | Write `\\t` if you need those two characters |
| "Regex `\d` can be written directly in a text block" | Java does not recognize `\d` as a valid escape | Write `\\d` in source code |
| "Windows paths only need a single `\`" | May produce tab/form feed or an escape error | Write `\\`, and prefer `Path` when working with file paths |
| "JSON inside a text block needs no escaping" | Java and JSON each process escapes in their own layer | Apply all escape layers or use a serializer |
| "Text blocks preserve CRLF from the source file" | Line terminators are normalized | Check for LF in the result |
| "All indentation whitespace is preserved" | Java strips incidental indentation and trailing spaces | Test with `equals`; use `\s` when needed |
| "A trailing backslash is just a visible character" | It can join lines, removing a newline from the result | Do not leave an unintended `\` at the end of a line |
| "Using text blocks makes SQL/HTML safe" | There is no automatic SQL binding or HTML escaping | Use JDBC parameters and contextual HTML escaping |
| "`formatted` turns a text block into a raw template" | `formatted` only substitutes format specifiers after Java creates the `String` | Format and escape data according to the target context |

### Caution with Other Format Layers

- **SQL:** text blocks do not bind parameters and do not prevent SQL injection. Use `PreparedStatement` for dynamic data.
- **HTML:** text blocks do not escape XSS. Use a template engine or contextual escaping and appropriate security policies.
- **Regex:** backslashes can carry meaning for both Java and the regex engine.
- **JSON:** dynamic data requires a JSON serializer; manual string concatenation easily produces malformed escapes.
- **Java Unicode escapes:** Java's `\uXXXX` processing occurs very early in source scanning; this is a separate topic, so avoid assuming text blocks preserve arbitrary sequences starting with `\u` verbatim. When content must retain Unicode escape notation as literal text, verify the exact compiled string.

## 11. When Should You Use Text Blocks?

**Use them** when content spans multiple lines and consists mostly of program-controlled text: SQL queries, static JSON, static HTML, email templates, or message bodies. They reduce `+` concatenation and provide readable source layout.

**Use another tool or strategy** when your goal is to:

- Preserve large numbers of literal backslashes/escapes without doubling them: consider storing a separate text file under `resources` and reading it with an explicit charset, or building the string with a dedicated API/helper. External files are not escape-decoded by the Java compiler like source literals, though file reading itself still requires managing encoding and newlines.
- Generate JSON/HTML/SQL with dynamic data: use a serializer, contextual escaping, or parameter binding accordingly.
- Guarantee exact bytes for signing/digital signatures/protocols: specify the charset and line endings explicitly and test output bytes; a text block represents only a `String`, not a raw byte sequence.

**Remember:** Java text blocks are a multiline `String` syntax, **not raw strings**. `\n`, `\t`, `\\`, `\s`, and line-continuation backslashes still apply; moreover, text blocks normalize line breaks and margins. For paths, regex, and JSON, count the **escape layers** accurately and use dedicated tools whenever data is dynamic or security-sensitive.

### Official Documentation

- [JEP 378 — Text Blocks (Java 15)](https://openjdk.org/jeps/378).
- [Java Language Specification — Text Blocks (§3.10.6)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-3.html#jls-3.10.6).
- [Java Language Specification — Escape Sequences (§3.10.7)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-3.html#jls-3.10.7).
- [Java SE API — String.translateEscapes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#translateEscapes()).
