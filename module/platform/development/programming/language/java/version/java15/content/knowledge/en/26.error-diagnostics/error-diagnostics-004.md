# Diagnosing Java Text Blocks Using Compiler Warnings and String Tests

> **Topic:** Java 15 → **Error Diagnostics** → **Diagnosing text blocks via compiler warnings and string testing**. This lesson focuses on finding and fixing **whitespace, indentation, newline, escape, and actual `String` value** bugs in text blocks using `javac -Xlint:text-blocks`, `-Werror`, and **character-by-character** string comparison tests. Text blocks became a **standard Java feature in Java 15** and remain applicable in Java 17, 21, 25, and current JDKs. Runnable examples use **JDK 17+** without legacy preview flags or deprecated internal APIs.

## 1. Common Symptom: Source Looks Right, but the String Value Is Wrong

A Java text block lets you write multiline content without concatenating chains of string literals:

```java
String message = """
    first
    second
    """;
```

The actual value of `message` is:

```text
first\nsecond\n
```

The display line above uses two characters **`\` + `n`** to depict the newline character; the actual `String` value contains **LF (U+000A)** characters, not the two characters `\` and `n`.

When an API checks exact bytes or characters, even a single differing newline or space can break matching:

- **JSON/XML snapshot tests** drift.
- **HTTP request bodies** or signed payloads do not match expected bytes.
- **SQL fixtures** have missing or extra newlines or spaces.
- **Golden-file tests** fail across Windows/Linux machines.
- **Regexes** or paths containing `\` are interpreted by Java as escapes.
- Text blocks contain **mixed TABs and spaces**, aligning visually in the editor while producing shifted `String` values.
- Trailing spaces "look present" in source, yet the compiler **strips** them.
- The last line either has or lacks a newline because of the **closing `"""` delimiter position**.

A text block **is still an ordinary `String`** after compilation. The bugs to diagnose lie in how **source characters are transformed into the string** and how the program **consumes that string**, not in a special runtime-only data type.

Goal of this lesson: inspect a text block, predict the exact `String` Java creates, know when the compiler warns, and write a test proving the exact value instead of relying on `System.out.println`.

## 2. Text Block Syntax and Two Delimiter Positions Not to Confuse

A text block opens with **three double quotes `"""` followed by a line terminator**; content cannot begin on the same line immediately after the opening delimiter.

**Correct:**

```java
String correct = """
    alpha
    beta
    """;
```

**Syntax error — will not compile:**

```java
// ERROR: missing line terminator after opening delimiter.
String invalid = """alpha
    beta
    """;
```

On the invalid example, `javac` can report **`illegal text block open delimiter sequence, missing line terminator`**. That is a **compiler error**, **not** a `-Xlint:text-blocks` warning.

A text block can close in two common ways:

```java
// Closing delimiter on its own line: value HAS a trailing newline.
String withLastLf = """
    red
    blue
    """;

// Closing delimiter at the end of the last content line: NO trailing newline.
String withoutLastLf = """
    red
    blue""";
```

Check:

```java
System.out.println(withLastLf.equals("red\nblue\n"));     // true
System.out.println(withoutLastLf.equals("red\nblue"));    // true
```

These snippets belong inside a method/class with appropriate variable declarations. They demonstrate **two different values**, even though terminal output can make them hard to tell apart. This is a frequent source of failures in **exact-match** string comparisons.

### Is the Line Break Right After the Opening `"""` Added to the String?

**No.** The mandatory line terminator immediately following the opening delimiter is part of the opening syntax and **does not become an initial blank line** in the string. If you want the string to start with a real newline, there must be a **blank line inside the content**:

```java
String beginsWithLf = """

    alpha
    """;
```

The value of `beginsWithLf` is `"\nalpha\n"`. Do not add or remove a blank line in source merely "for aesthetics" and assume the output stays unchanged.

### No Preview Flag Needed

Text blocks have been a standard feature since Java 15; on JDK 17+, the simple commands:

```bash
javac -encoding UTF-8 TextBlockValueTests.java
java TextBlockValueTests
```

suffice. **Do not use `--enable-preview` or `--source 14`** for current text block exercises; pre-Java 15 preview usage is not guidance to apply today.

## 3. Three Steps the Compiler Uses to Turn a Text Block into a String Value

Processing model per the Java Language Specification / JEP 378:

1. **Normalize line terminators** in the source content: CRLF or CR are normalized to **LF `\n`**.
2. **Strip incidental whitespace**: common leading indentation that carries no meaning and trailing whitespace at the ends of lines are removed.
3. **Translate escape sequences**: `\n`, `\t`, `\s`, `\\`, `\"`, line-continuation `\` + line terminator, and other valid escapes are interpreted.

Diagram:

```text
Source text between triple quotes
             |
             v
(1) Normalize line terminators
    CRLF / CR -> LF
             |
             v
(2) Strip incidental whitespace
    common leading indent + trailing blanks
             |
             v
(3) Translate escape sequences
    \s -> U+0020, \t -> TAB, \ + newline -> drop newline
             |
             v
java.lang.String (runtime)
             |
             v
Test with equals / length / code points / bytes
```

**Order matters.** Because escapes are translated **after stripping whitespace**, `\s` placed at the end of a line **protects a trailing space**, whereas a literal space at the right edge is stripped.

### Remember the Role of Unicode Escapes

**Unicode escapes in Java source** such as `\u0020` are translated **very early**, before tokenization. Therefore, **never use `\u0020` instead of `\s`** to keep a trailing space in a text block: the space created from the Unicode escape can be treated as incidental whitespace and stripped.

Similarly, when writing data containing many `\` characters, inspect Java's escape processing layer before assuming the bytes match what you see in the editor.

## 4. Leading Indentation: How Does the Compiler Strip Common Indentation?

Text blocks let you indent content so it is **readable in Java source** without forcing all those spaces into the data.

```java
String html = """
    <html>
        <body>
            <p>Hello</p>
        </body>
    </html>
    """;
```

The value of `html` begins with `<html>` **without four leading spaces**, while the `<body>` and `<p>` lines retain their relative indentation.

Java determines common incidental indentation across **non-blank content lines** together with the closing delimiter's position as a reference margin. Lines are shifted left accordingly while preserving relative indentation differences.

### The Closing Delimiter Participates in Indentation Calculation

Consider:

```java
String aligned = """
    red
      blue
    """;
```

The result equals:

```java
"red\n  blue\n"
```

However, if the closing delimiter is placed **further to the left**:

```java
String keepMargin = """
        red
          blue
    """;
```

The result retains extra spaces:

```java
"    red\n      blue\n"
```

**There is not necessarily a compiler warning.** Both text blocks above are syntactically valid and compile cleanly with `-Xlint:text-blocks`, yet their **values differ**. Thus compiler lint is only one detection layer; **string-comparison unit tests verify the contract**.

### Blank Lines and Indentation

Blank or whitespace-only lines follow the text block incidental-whitespace stripping rules. Do not rely on invisible spaces on blank lines to preserve layout-sensitive data. If the application needs a blank line, represent it as an **intentional newline** and compare the actual `String`.

### TAB Is Not Counted by Visual Column Width

When computing common indentation, Java treats **each whitespace character** as a single character rather than converting one TAB into "four spaces" or "eight spaces" based on editor settings.

For example, one line with 8 spaces and another line with 1 TAB may **align visually in an editor** yet **do not** share the same whitespace character count. After stripping, the result can become misaligned.

This is one of the exact issues `-Xlint:text-blocks` catches.

## 5. Trailing Whitespace: Why Do End-of-Line Spaces Disappear?

In a text block, **literal trailing whitespace** on each line is incidental and stripped by the compiler. Suppose the source looks like:

```text
String s = """
    red··
    green·
    """;
```

In this diagram, **`·` merely represents a space**, not a Java source character to copy. If the real file has two spaces right after `red` and one space right after `green` before LF, **the compiler strips those spaces**.

The value becomes:

```java
"red\ngreen\n"
```

This causes line-ending-sensitive formats—such as Markdown hard breaks with two spaces, certain golden/test files, or fixed-width data—to silently break.

**Do not try to fix it by typing more spaces in the editor.** Choose an explicit representation:

- `\s` for spaces that must be preserved, processed **after** whitespace stripping.
- `\040` (octal escape for ASCII space) when you need to spell out the character explicitly.
- Build the string with concatenation or replacement when trailing blanks are genuinely required.
- Pick a suitable protocol or serialization rather than forcing a text block to carry whitespace-sensitive raw data.

### `\s` Preserves Trailing Spaces Properly

```java
String fixedWidth = """
    red  \s
    green\s
    """;
```

On the `red` line, two literal spaces sit **before the `\s` escape**, so they are not at the end of the line during compiler stripping. After translation, `\s` becomes **one space**. Result:

```java
"red   \ngreen \n"
```

The first line has **3 spaces** after `red`, and the second line has **1 space** after `green`.

**Note:** `\s` is not a marker that "protects all whitespace anywhere." It is an escape for **ASCII space U+0020**; literal whitespace appearing **after** `\s` at the end of a line is still stripped before escapes are translated.

### Why Can't `\u0020` Replace `\s`?

`\u0020` is a Unicode escape processed very early by Java, prior to incidental whitespace stripping. Therefore it does not share the "deferred translation" behavior of `\s` or `\040`.

When you need a trailing space in a text block, use `\s` or `\040` instead of trying to hide a space behind `\u0020`.

## 6. First Diagnostic Tool: `javac -Xlint:text-blocks`

Current `javac` includes the **`text-blocks`** lint category, enabled with:

```bash
javac -encoding UTF-8 -Xlint:text-blocks Example.java
```

On problematic source, two key warnings are:

| Warning | Typical Message | Cause |
| --- | --- | --- |
| `inconsistent white space indentation` | Spaces/TABs are mixed in a way that unbalances indentation | Character-based common indent does not match editor alignment |
| `trailing white space will be removed` | Spaces/TABs at the end of a text block line will be stripped | Compiled value differs from what appears in source |

**Exact wording and line positions may vary across `javac` versions.** Do not build CI checks tied rigidly to exact English phrasing or line numbers across vendors. Both warning types and the lint category name are documented in current Java docs.

### Does Lint Trigger on Every Text Block?

No. A syntactically valid text block with consistent space indentation and no trailing whitespace can compile with **zero warnings**.

That **does not prove the String value matches business expectations**. For instance, a left-shifted closing delimiter can alter indentation without triggering a warning. Unit tests are required.

### Checking Whether `javac` Supports the Category

```bash
javac --help-lint
```

Look for `text-blocks`. This verifies support on the **exact compiler** used in your build environment.

### Can `-Xlint:all` Substitute?

```bash
javac -Xlint:all Example.java
```

It catches more categories, including text-block warnings, but can also emit **unrelated** warnings (unchecked, deprecation, raw types, etc.). To diagnose text blocks specifically, `-Xlint:text-blocks` is the cleanest targeted flag.

## 7. When Do Warnings Become Build Errors? `-Werror`

A `javac warning` by itself **does not fail compilation**. To prevent a CI pipeline from accepting lingering warnings:

```bash
javac -encoding UTF-8 \
    -Xlint:text-blocks -Werror \
    TextBlockValueTests.java
```

**Meaning:**

- `-Xlint:text-blocks` asks the compiler to detect the described issues.
- `-Werror` causes compilation to **fail when any warning occurs**, rather than succeeding.
- If the source has no warnings, the command compiles normally.
- `-Werror` applies to all warnings in the compilation task, not exclusively text-block warnings. If the build tool enables other lint categories, those can trigger failures too.

In CI, `javac` exits with a nonzero exit code when `-Werror` triggers. Do not merely grep console output for the word "warning" while ignoring the exit code.

### Distinguishing `-Werror` from Syntax Errors

| Situation | Without `-Xlint:text-blocks` | With `-Xlint:text-blocks` | Adding `-Werror` |
| --- | --- | --- | --- |
| Missing line terminator after opening `"""` | **Error** | **Error** | Still **error** |
| Invalid escape such as `\q` | **Error** | **Error** | Still **error** |
| Mixed TAB/spaces causing inconsistent indentation | May compile without warning | Compile **warning** | Fails build |
| Literal trailing spaces stripped | May compile without warning | Compile **warning** | Fails build |
| Shifted closing delimiter changes string without violating lint | May compile cleanly | May compile cleanly | May compile cleanly |
| `expected.equals(actual)` test finds mismatch | Outside compiler step | Outside compiler step | Requires **separate test** to fail |

**Do not suppress warnings just to "make CI green" when the string output is part of a protocol.** Fix the whitespace and add exact-string tests.

## 8. Compiler Error vs. Compiler Warning vs. Runtime Mismatch

There are three distinct failure classes to separate:

**Class A — Syntax/lexical errors (compile error):**

```java
// Intentionally invalid; DO NOT place in the same file as runnable examples.
String bad1 = """hello""";  // missing newline right after opening """

String bad2 = """
    broken \q
    """;                     // invalid escape \q
```

With source like this, the compiler produces no class file. `-Xlint` is not a mechanism for "ignoring" syntax errors.

**Class B — Compiler warnings:**

- A syntactically valid text block mixing TAB and space indentation.
- A text block with literal trailing blanks.
- The compiler still emits class files unless `-Werror` is set.

**Class C — Runtime value mismatches:**

- Presence or absence of a trailing newline.
- Extra indentation from shifting the closing delimiter.
- A JSON string holding a real newline instead of the two characters `\` and `n`.
- Unexpected `\r`, `\n`, or `\t` characters.
- A golden file using CRLF while the text block normalizes to LF.

Class C can occur **with zero compiler warnings**. Detecting it requires checking the actual string in unit or integration tests.

## 9. Line Terminators: CRLF/CR and LF Are Normalized

In Java text blocks, source line terminators (CRLF, CR, or LF) are normalized to **LF `\n`**. This makes source compiled on Windows and Linux produce predictable string values.

Example:

```java
String csv = """
    col1,col2
    a,b
    """;
```

The value of `csv` is:

```java
"col1,col2\na,b\n"
```

even if the source file is saved with CRLF (given the same text block content).

### When Real CRLF Is Required

If a protocol requires CRLF, do not rely on the editor or source file having Windows line endings. Construct it explicitly:

```java
String crlf = """
    one
    two
    """.replace("\n", "\r\n");
```

Then `crlf.equals("one\r\ntwo\r\n")` is `true`.

This is an illustrative snippet. Verify the exact protocol: not every format allows blindly converting every newline to CRLF. **Do not replace indiscriminately** when data contains escapes or line breaks with distinct meanings.

### Why Byte Comparison Also Matters

If you write a text block to a file/socket or digitally sign a payload:

```java
byte[] actual = csv.getBytes(StandardCharsets.UTF_8);
```

Import `java.nio.charset.StandardCharsets`. The same `String` encoded with different charsets can yield different bytes. Conversely, two source files with different line endings can produce identical UTF-8 bytes after text-block normalization.

For byte-sensitive protocols, verify both the **string** and the **`byte[]`** under the agreed serialization.

## 10. Escape Sequences: `\s`, `\t`, `\\`, and Line Continuation

Text blocks **are not raw strings**. Standard Java escapes still apply:

| In Text Block Source | Meaning in Actual String | Common Pitfall |
| --- | --- | --- |
| `\n` | One LF U+000A | Not the two characters `\` and `n` |
| `\r` | One CR U+000D | Distinct from LF |
| `\t` | One TAB U+0009 | TAB is not a fixed number of spaces |
| `\s` | One ASCII space U+0020 | Very useful for preserving trailing spaces |
| `\\` | One literal backslash | Paths, JSON, and regexes need careful checks |
| `\"` | One literal double quote | Usually unnecessary for single quotes |
| `\` right before a line terminator | **Suppresses** the line terminator in the String | Joins visual lines into a single data line |
| `\040` | One ASCII space via octal escape | Preserves trailing space because it translates late |

### Line Continuation with a Trailing Backslash

```java
String joined = """
    long \
    line\
    """;
```

Actual value:

```java
"long line"
```

The `\` at the end of a line **removes that newline**. In this example, a space after `long` sits **before** the `\`, so `long` and `line` remain separated by one space.

**If you remove the space before `\`**, the result becomes `"longline"`. This is an easy mistake when reformatting source.

**Avoid trailing spaces after the continuation backslash**: place the backslash syntactically right before the line terminator, and do not let an editor insert trailing blanks at line ends.

### Windows Paths and Regexes

Suppose you want the actual value to contain a Windows path:

```java
String path = """
    C:\\temp\\data
    """;
```

The actual value is `"C:\\temp\\data\n"` in Java string literal notation (two backslashes in source represent one backslash in the value).

For regexes, if you need the expression `\s+` (regex whitespace), the Java text block source **must contain `\\s+`** so the regex engine receives backslash + `s`. Writing `\s+` in a text block makes Java translate `\s` into a **space**, changing the regex meaning. Text blocks do not eliminate Java's escape layer.

## 11. Text Blocks Containing Double Quotes and JSON Strings

An advantage of text blocks is avoiding escaping **every** double quote:

```java
String json = """
    {"name":"Ada","active":true}
    """;
```

The actual value ends with a newline.

However, if content contains **three consecutive double quotes**, it can terminate the delimiter or fail compilation unless escaped per the rules. To embed three double quotes in the value, escape at least one quote so it does not form an unintended closing delimiter.

**Important when building JSON:** text blocks make **JSON templates** readable, not replace a JSON serialization library:

- Java `String` values must still be JSON-escaped if they contain quotes, backslashes, or control characters.
- Interpolating untrusted data into a text block via `formatted(...)` does not guarantee valid JSON.
- For dynamic data, prefer a reliable JSON serializer; test the string/binary payload when signatures or canonical formats are required.

### When a Text Block Contains `\n` for JSON

Two expressions:

```java
// One REAL newline in the Java String value:
String actualLf = """
    A\nB
    """;

// Two characters \ and n in the Java String value:
String escapedForAnotherLayer = """
    A\\nB
    """;
```

Notice they **differ**. In JSON, `\n` inside a JSON string is an escape that the **JSON parser** handles at the next layer; Java must produce the literal two characters backslash + `n` in the JSON source if that is intended.

A pipeline can pass through **two escaping layers**: Java source → Java String → JSON parser. Never judge by eyesight alone when reading a text block.

## 12. Runnable Program: Testing Exact Values of Text Blocks

Create **`TextBlockValueTests.java`**. This is a self-checking Java 17+ program requiring no JUnit or external libraries. It compares **the entire string** rather than printing content for visual inspection.

### 12.1. Full Source Code

```java
import java.util.Objects;

public class TextBlockValueTests {
    private static int tests;

    private static String visible(String s) {
        return s.replace(" ", "·")
                .replace("\t", "\\t")
                .replace("\r", "\\r")
                .replace("\n", "\\n");
    }

    private static void expect(
            String name, String expected, String actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    name + " mismatch\nexpected: "
                    + visible(expected) + "\nactual:   "
                    + visible(actual));
        }
        tests++;
        System.out.println("PASS " + name);
    }

    public static void main(String[] args) {
        String finalBreak = """
            red
            blue
            """;
        expect("final-newline",
                "red\nblue\n", finalBreak);

        String noFinalBreak = """
            red
            blue""";
        expect("no-final-newline",
                "red\nblue", noFinalBreak);

        String extraIndent = """
                left
                  right
            """;
        expect("relative-indent",
                "    left\n      right\n", extraIndent);

        String trailingSpaces = """
            red  \s
            green\s
            """;
        expect("trailing-spaces",
                "red   \ngreen \n", trailingSpaces);

        String joined = """
            long \
            line\
            """;
        expect("line-continuation",
                "long line", joined);

        String tab = """
            A\tB
            """;
        expect("tab-escape",
                "A\tB\n", tab);

        String json = """
            {"name":"Ada","active":true}
            """;
        expect("literal-quotes",
                "{\"name\":\"Ada\",\"active\":true}\n", json);

        String path = """
            C:\\temp\\data
            """;
        expect("backslash-escape",
                "C:\\temp\\data\n", path);

        System.out.println("tests.passed=" + tests);
        System.out.println("trailingSpaces.length="
                + trailingSpaces.length());
    }
}
```

### 12.2. Compile and Run Commands

```bash
javac -encoding UTF-8 -Xlint:text-blocks -Werror TextBlockValueTests.java
java TextBlockValueTests
```

This is a valid Java file on JDK 17+. The text blocks in the program use consistent indentation, have no literal trailing whitespace that would trigger warnings, and protect needed trailing spaces with `\s`.

**Expected stdout:**

```text
PASS final-newline
PASS no-final-newline
PASS relative-indent
PASS trailing-spaces
PASS line-continuation
PASS tab-escape
PASS literal-quotes
PASS backslash-escape
tests.passed=8
trailingSpaces.length=14
```

### 12.3. Explanation of Each Test

- `final-newline`: closing delimiter on its own line, value ends with `\n`.
- `no-final-newline`: closing delimiter at the end of content line, value has no trailing newline.
- `relative-indent`: closing delimiter shifted left of content leaves **4 spaces before "left"**, **6 before "right"**.
- `trailing-spaces`: `\s` preserves required blanks; total value length is `14` characters across two lines.
- `line-continuation`: trailing `\` suppresses the newline, resulting in `"long line"`.
- `tab-escape`: Java translates `\t` into a real TAB; the test checks for TAB rather than spaces.
- `literal-quotes`: standalone `"` characters inside a text block need no escaping, yet **the trailing newline still exists**.
- `backslash-escape`: to put one backslash in the value, write `\\` in Java source.

**Strength of the test:** if an IDE auto-formats the closing delimiter and shifts margins, `expect(...)` throws `AssertionError` with readable whitespace markers. Do not call `strip()` or `trim()` before comparing, because doing so hides the exact bugs this lesson targets.

### 12.4. Why Use `String.equals` Instead of `println`?

`System.out.println(s)` **appends a newline itself**, making two Strings that differ in a trailing newline look nearly identical on screen. Terminals also do not clearly distinguish trailing spaces or TABs.

`expected.equals(actual)` catches every difference. `visible(...)` is used **only on failure** to show `·` (space), `\\t` (TAB), and `\\n` (LF). Those markers are strictly for debugging; they **do not alter** the tested string.

## 13. Runnable Program: Triggering Warnings via `JavaCompiler` Without Relying on Invisible Whitespace

This is a particularly useful verification technique for **compiler warnings**. Instead of asking you to copy a file containing trailing spaces that an editor might strip, the program builds **Java source in memory**, injects a TAB and trailing spaces in exact positions, and invokes the **Java Compiler API `javax.tools`**.

The program writes no `.java` or `.class` files into the project; compiler class output goes into a `ByteArrayOutputStream`. It checks warnings using **`javac`/OpenJDK diagnostic codes**, then runs again with `-Werror`.

### 13.1. File `TextBlockCompilerLintDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class TextBlockCompilerLintDemo {
    private static JavaFileObject sourceFile(String content) {
        return new SimpleJavaFileObject(
                URI.create("string:///WarningFixture.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(
                    boolean ignoreEncodingErrors) {
                return content;
            }
        };
    }

    private static void compile(boolean warningsAsErrors)
            throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Use a full JDK, not a runtime without javac");
        }

        // Deliberately construct content with:
        // 1) 2 real spaces at the end of the alpha line.
        // 2) One space + one TAB before beta.
        String badSource =
                "class WarningFixture {\n"
                + " String value = \"\"\"\n"
                + "        alpha" + "  " + "\n"
                + " " + "\t" + "beta\n"
                + "        gamma\n"
                + "        \"\"\";\n"
                + "}\n";

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager standard =
                    compiler.getStandardFileManager(
                            diagnostics, Locale.ROOT, null);
             JavaFileManager manager =
                    new ForwardingJavaFileManager<
                            StandardJavaFileManager>(standard) {
                        @Override
                        public JavaFileObject getJavaFileForOutput(
                                Location location, String name,
                                JavaFileObject.Kind kind,
                                FileObject sibling) {
                            return new SimpleJavaFileObject(
                                    URI.create("mem:///" + name
                                            + kind.extension), kind) {
                                @Override
                                public OutputStream openOutputStream() {
                                    return new ByteArrayOutputStream();
                                }
                            };
                        }
                    }) {
            List<String> options = warningsAsErrors
                    ? List.of("-Xlint:text-blocks", "-Werror")
                    : List.of("-Xlint:text-blocks");

            boolean success = compiler.getTask(
                    null, manager, diagnostics,
                    options, null, List.of(sourceFile(badSource)))
                    .call();

            boolean inconsistentIndent = diagnostics.getDiagnostics()
                    .stream()
                    .map(Diagnostic::getCode)
                    .anyMatch(code -> code.contains(
                            "inconsistent.white.space"));

            boolean trailingWhitespace = diagnostics.getDiagnostics()
                    .stream()
                    .map(Diagnostic::getCode)
                    .anyMatch(code -> code.contains(
                            "trailing.white.space"));

            String label = warningsAsErrors ? "werror" : "lint";
            System.out.println(label + ".success=" + success);
            System.out.println(label + ".inconsistentIndent="
                    + inconsistentIndent);
            System.out.println(label + ".trailingWhitespace="
                    + trailingWhitespace);
        }
    }

    public static void main(String[] args) throws IOException {
        compile(false);
        compile(true);
    }
}
```

### 13.2. Compile and Run

```bash
javac -encoding UTF-8 TextBlockCompilerLintDemo.java
java TextBlockCompilerLintDemo
```

**Stdout on current OpenJDK/HotSpot `javac`:**

```text
lint.success=true
lint.inconsistentIndent=true
lint.trailingWhitespace=true
werror.success=false
werror.inconsistentIndent=true
werror.trailingWhitespace=true
```

An equivalent run was verified on **OpenJDK 24**: without `-Werror`, the compiler succeeds while reporting both warnings; with `-Werror`, the compilation task returns `false`.

**Scope notes:**

- The class requires a **full JDK** providing `ToolProvider.getSystemJavaCompiler()`. A runtime without a bundled compiler can return `null`.
- The `Diagnostic.getCode()` strings used for classification here follow **`javac`/OpenJDK naming**; no API guarantees every Java compiler vendor keeps identical diagnostic keys. Another compiler may still warn with different code names.
- The example detects warnings without writing generated files into the project, but it does not replace CI compiling the **actual project source**.
- A compilation task with `-Werror` may contain an additional error diagnostic ("warnings and -Werror") alongside the two warnings; the program focuses on success/failure and the two lint categories.

### 13.3. Why Does the Code Build Source via String Concatenation?

`"        alpha" + "  " + "\n"` creates exactly **two real spaces before the line feed** without leaving trailing whitespace in the demo source file itself. `" " + "\t" + "beta\n"` creates a **space + TAB** mix before content. That prevents IDE formatters from accidentally stripping the flaw from the fixture.

This is a clean way to build a **reproducible negative test** for warnings that are notoriously hard to preserve in Markdown or formatted code.

## 14. Diagnosing String Values by Visualizing "Invisible Characters"

When an exact-string test fails, inspect:

- `length()`: count of **UTF-16 code units**, not UTF-8 bytes and not always equal to Unicode code points.
- `isEmpty()`/`isBlank()`: helpful for probing, **not** a substitute for value comparison.
- `charAt(i)` or `codePointAt(i)`: identify the character at a specific index.
- `equals(...)`: compare **full content** character by character.
- `Arrays.equals(expected.getBytes(UTF_8), actual.getBytes(UTF_8))`: verify UTF-8 bytes when the protocol contract is byte-for-byte.
- `startsWith(...)`, `endsWith(...)`: locate leading/trailing newline issues.
- `String.lines()`: helpful for inspecting individual lines, **not** a replacement for trailing-newline checks because line splitting follows its own rules.

### Clearly Displaying Space, TAB, and LF

Snippet:

```java
static String showInvisible(String value) {
    return value.replace(" ", "·")
            .replace("\t", "\\t")
            .replace("\r", "\\r")
            .replace("\n", "\\n");
}
```

This is a method to place inside a class, not a standalone program. Given `"A \tB\n"`, it returns `·` after `A`, the two characters `\` + `t` for TAB, and `\` + `n` for LF.

**Never call `trim()`/`strip()` before diagnosing a mismatch.** Those methods have other purposes and can **mask leading/trailing differences**, making tests pass while bytes sent over the network remain wrong.

### Finding the First Mismatch Index

A diagnostic helper:

```java
static int firstDifference(String a, String b) {
    int n = Math.min(a.length(), b.length());
    for (int i = 0; i < n; i++) {
        if (a.charAt(i) != b.charAt(i)) {
            return i;
        }
    }
    return a.length() == b.length() ? -1 : n;
}
```

This snippet compares **UTF-16 code units**. It returns `-1` if the strings are identical; if they differ only in length with a shared prefix, it returns the shared prefix length.

For data containing surrogate pairs, the returned index may fall inside a UTF-16 pair of one Unicode character; if reporting by code point is needed, use `codePoints()` or `offsetByCodePoints(...)` for a more meaningful position.

## 15. Compiles Cleanly Yet Tests Still Fail: Ordered Checklist

When the compiler emits no warnings yet a string-comparison unit test fails, check sequentially:

1. **Check the opening delimiter:** does content start on the right line? Was an accidental leading blank line introduced?
2. **Check the closing delimiter:** is it on the same line as data or its own line? Should there be a trailing newline?
3. **Check the closing delimiter's column:** did it alter common incidental indentation?
4. **Check leading spaces on each line:** are they data or source indentation?
5. **Check TABs:** an editor renders TABs across columns, while the compiler counts one character.
6. **Check trailing whitespace:** were end-of-line spaces stripped? Should `\s` be used?
7. **Check `\` characters:** is it a Java escape, or do you want two literal characters for JSON/regex?
8. **Check line continuations:** did a trailing `\` suppress a newline?
9. **Check source encoding/line endings:** text blocks normalize source CRLF to LF, while output charset must be chosen explicitly.
10. **Check post-text-block operations:** are `formatted(...)`, `indent(...)`, `stripIndent()`, `replace(...)`, or a serializer altering the value?
11. **Check the receiving side:** does it apply protocol canonicalization, JSON/XML parsing, SQL engine rules, or line-ending conversion?
12. **Write an explicit expected String literal**, run `equals`, and print the first mismatch index before editing code.

**Do not blindly turn on `-Xlint:all` expecting it to catch every content bug.** Lint covers compiler-detectable issues; business correctness is the job of tests and contracts.

## 16. `String.stripIndent()`, `indent()`, and `translateEscapes()`: Using Them in the Right Place

Current `String` methods can be helpful when working with multiline text:

| API | Meaning | Diagnostic Caveat |
| --- | --- | --- |
| `String.stripIndent()` | Strips common incidental indentation of a multiline `String` per API rules | Can alter whitespace; do not call indiscriminately to "fix" expected values |
| `String.indent(int)` | Adds/removes indentation on each line per API contract | Can alter newline structure; test the exact result |
| `String.translateEscapes()` | Interprets valid Java escapes present in a **runtime string** | Text blocks already had escapes translated by the compiler; calling again can alter data |
| `String.formatted(...)` | Formats a text block as a template | Does not escape SQL/JSON or guarantee safety |

Example:

```java
String greeting = """
    Hello, %s!
    """.formatted("Ada");
```

The value equals `"Hello, Ada!\n"`.

**Do not append `translateEscapes()` after a text block** thinking it is needed "so the text block understands `\n`"; the compiler has already processed `\n`. The use case for `translateEscapes()` is when a program **receives a string containing backslashes and escape letters at runtime** and intentionally needs to translate them.

### Is `String.stripIndent()` a Replacement for the Compiler?

No. Text blocks already perform incidental whitespace stripping at compile time. Calling `stripIndent()` afterward can change the value further; do not treat it as a "required" step after every text block. If you have a runtime String **read from a file or external source**, `stripIndent()` may be appropriate, with input/output tests.

### Do Not Use `formatted(...)` to Replace Prepared Statements

For SQL:

```java
String query = """
    SELECT id, name
    FROM customer
    WHERE email = ?
    """;
```

`?` is a **prepared statement parameter**, never to be replaced with `formatted(userInput)` to concatenate untrusted input into SQL. Text blocks provide readable syntax only; they **do not** prevent SQL injection.

## 17. Testing Both Text and Bytes of a Payload

A JSON, XML, HTTP body, Markdown fixture, or digitally signed message must be exact at the byte level. Differences between LF and CRLF or a trailing space can change digests or signatures.

Java 17+ snippet:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String content = """
    action=approve
    version=1
    """;

byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
byte[] expectedBytes =
        "action=approve\nversion=1\n"
                .getBytes(StandardCharsets.UTF_8);

if (!Arrays.equals(expectedBytes, bytes)) {
    throw new AssertionError("Payload bytes changed");
}
```

This is a **snippet** to place inside a method, not a complete Java file with imports mid-method. Convert text blocks to UTF-8 explicitly; never rely ambiguously on the default charset in protocols. If the contract requires CRLF, construct CRLF explicitly before encoding.

### Snapshot / Golden Tests

For cross-platform fixtures:

- **Explicitly** document whether a trailing LF is expected.
- Specify LF or CRLF in output files.
- Test canonicalization if any exists.
- Never use `trim()` to compare "so tests fail less" when whitespace is significant.
- For easier review, render whitespace with visible symbols in failure messages while **keeping the real string** for comparison.
- Optionally verify SHA-256 of bytes where appropriate, without replacing content tests when you need to see why a check failed.

**Do not hard-code a hash** if the pipeline can change encodings or newline policies; a hash is meaningful only when the byte contract is defined.

## 18. Building a CI Pipeline for Text Blocks

A practical verification workflow without external libraries:

```text
1. Compile with explicit JDK target and encoding.
2. Enable -Xlint:text-blocks.
3. Enable -Werror if the project enforces warning policy.
4. Run unit tests comparing exact Strings.
5. Run integration tests for critical payloads/serializations.
6. Run across supported environments.
7. Log diagnostics on failure instead of auto-fixing via trim/strip.
```

Example commands to run the demos in a directory where you **created the source files yourself**:

```bash
javac -encoding UTF-8 \
    -Xlint:text-blocks -Werror \
    TextBlockValueTests.java TextBlockCompilerLintDemo.java

java TextBlockValueTests
java TextBlockCompilerLintDemo
```

**Because `TextBlockCompilerLintDemo` intentionally generates bad source in memory via `JavaCompiler`**, compiling the demo class itself in the first step is clean; only when **running the demo** do the warnings/`-Werror` trigger for its generated fixture source.

If using Gradle/Maven, configure Java compiler args for the project module and appropriate test runner. Never assume flags passed to `java` (runtime) act as compiler flags: `-Xlint:text-blocks` and `-Werror` must be passed to **`javac`**, not as runtime VM arguments.

### Should You Add `--release 17`?

If the build tool runs on a newer JDK and the application targets Java 17, you can use:

```bash
javac --release 17 -encoding UTF-8 \
    -Xlint:text-blocks -Werror \
    TextBlockValueTests.java
```

`--release 17` checks language and API compatibility against Java 17. On JDK 17 `javac`, `--release 17` is also valid. Do not use `--release 15` merely because the feature debuted in Java 15 when the application actually uses Java 17 APIs.

## 19. Quick Diagnostic Table: Error → Evidence → Fix

| Symptom | Evidence to Inspect | Remediation |
| --- | --- | --- |
| `illegal text block open delimiter sequence` | Opening `"""` lacks following LF | Move content down to the next line |
| `unclosed text block` or syntax error | Missing or misaligned closing `"""` | Close delimiter properly; escape quote runs if needed |
| `illegal escape character` | Java source contains `\q` or invalid escape | Escape backslash properly or fix the string |
| `inconsistent white space indentation` | `-Xlint:text-blocks` warning | Use spaces-only or TAB-only, inspect margins, test output |
| `trailing white space will be removed` | `-Xlint:text-blocks` warning | Remove accidental blanks or use `\s`/`\040` if required |
| No warning, yet extra indentation in output | Closing delimiter shifted left | Align closing delimiter properly; test exact String |
| No warning, yet leading spaces missing | Compiler stripped common incidental indent | Set intended margin or use `indent(...)` when appropriate |
| Test off by exactly 1 trailing character | Presence/absence of trailing LF | Inspect closing delimiter placement |
| Windows/Linux results differ vs. golden file | Golden file uses CRLF, text block emits LF | Define newline policy and normalize intentionally |
| JSON parsing fails on newline | Java source produced literal LF inside JSON string | Separate escaping layers; use a serializer |
| Regex fails to match whitespace as expected | `\s` was translated to ASCII space by Java | Use `\\s` for the regex engine |
| Path inside text block is wrong | Backslashes interpreted as escapes | Write `\\` to keep one `\` |
| Text block looks right, signature/hash fails | Charset/newline/trailing space changed bytes | Verify UTF-8 bytes before signing |
| Test passes because of `trim()` | Masked a whitespace mismatch | Compare raw `equals`/bytes |
| `-Werror` fails CI | A text-block or other warning was emitted | Read diagnostics and fix root cause instead of disabling all |
| Output prints fine visually yet `equals` is false | Terminal hides TABs/trailing blanks/LFs | Visualize invisible characters and find first difference |
| Bug appears only after auto-formatting | Formatter altered indentation/closing delimiter | Unit-test exact values and review whitespace diffs |
| `TextBlockCompilerLintDemo` lacks compiler | Runtime lacks Java compiler module | Use a full JDK 17+, not a JRE-only runtime |
| Copied code containing `·` into Java | `·` is a visual space symbol, not data | Use runnable source or construct whitespace explicitly |
| SQL template interpolates untrusted input | Text blocks do not escape SQL | Use `PreparedStatement` and bound parameters |

**Note:** exact `javac` messages and warning behavior can vary by compiler implementation. Trust **test assertions** for business data, and use warnings to catch mistakes within the compiler's static analysis scope.

## 20. Self-Check Questions with Answers

**1.** Can a text block be written as `String s = """hello""";`?

**Answer:** No. The opening delimiter must be followed by a line terminator, so that code is a syntax error.

**2.** Do placing the closing delimiter `"""` on its own line vs. at the end of the last content line produce the same String?

**Answer:** Usually **not** if the last content line should end with LF. Putting the closing delimiter on its own line adds a trailing LF; placing it right after content omits that LF.

**3.** What main issues does `-Xlint:text-blocks` detect?

**Answer:** Inconsistent whitespace indentation (especially mixed TAB/spaces causing misalignment) and trailing whitespace that will be removed.

**4.** If `-Xlint:text-blocks` is enabled and the line terminator after `"""` is missing, is it only a warning?

**Answer:** No. That is a **compile error**, regardless of lint flags.

**5.** Why does the compiler strip leading spaces from lines?

**Answer:** Java computes incidental indentation so text blocks can be indented cleanly in source without injecting shared source margins into the data.

**6.** Can shifting the closing delimiter left change the String without producing a warning?

**Answer:** Yes. Valid indentation alignment can increase leading spaces on every line; exact-string tests are needed.

**7.** How many spaces does a TAB count as in common indentation?

**Answer:** The compiler treats a TAB as **one whitespace character** in the algorithm, without expanding it to 4 or 8 editor columns.

**8.** Why does `\s` preserve a trailing space?

**Answer:** Escapes are translated into spaces **after** trailing whitespace stripping, protecting any literal spaces before `\s` as well.

**9.** Is `\u0020` equivalent to `\s` for protecting a trailing space?

**Answer:** No. Unicode escapes are translated early, so the resulting character can be stripped.

**10.** Does a source file with CRLF line endings make a runtime text block contain CRLF by default?

**Answer:** No. Line terminators inside text block content are normalized to **LF**, unless the developer converts them to CRLF explicitly.

**11.** Does `-Werror` turn warnings into compilation failures?

**Answer:** Yes. A compilation task with warnings fails under `-Werror`.

**12.** Can you enable only `-Werror` and rely on every whitespace bug being caught?

**Answer:** No. You must enable the corresponding lint category, and many value differences are not warnings at all; tests are required.

**13.** Why is `println` insufficient to verify trailing newlines?

**Answer:** `println` appends a newline itself, making differing values look alike; terminals also hide trailing spaces.

**14.** Is calling `String.strip()` before comparison the right fix for failing snapshot tests?

**Answer:** Not by default. It can mask byte mismatches the protocol requires preserving; test the exact value first.

**15.** To pass literal `\s+` to a regex engine, what must you write in a Java text block?

**Answer:** `\\s+` in Java source so the String value holds backslash + `s+`; writing `\s+` causes Java to translate `\s` to a space.

**16.** Should you call `translateEscapes()` after every text block?

**Answer:** No. The compiler already translated escapes when creating the String; calling it again can alter the data a second time.

**17.** What does `TextBlockCompilerLintDemo` use `ToolProvider.getSystemJavaCompiler()` for?

**Answer:** To construct and compile source containing TAB/trailing spaces in memory, collect warnings, and test `-Werror` without relying on invisible characters in the source file.

**18.** Why shouldn't `-Xlint:text-blocks` be relied on to validate an entire JSON payload?

**Answer:** Lint checks only certain whitespace issues in text-block syntax; JSON structure, encoding, and protocol rules require dedicated parsers and tests.

**19.** Does a Java text block with its closing delimiter on its own line automatically start with a newline?

**Answer:** No. The opening delimiter requires an LF, but that LF is not included as the first character of the string; starting with LF requires an explicit blank content line.

**20.** When both Java 17 and Java 25 compile a standard text block, is any preview flag required?

**Answer:** No. Text blocks have been a standard feature since Java 15 and remain supported.

### Pre-Merge Checklist

- [ ] Text block opens with `"""` followed by the required line terminator.
- [ ] Closing delimiter placement is chosen intentionally to control the trailing LF.
- [ ] Source margins / relative indentation match the expected data.
- [ ] Indentation does not mix TABs and spaces in a way that triggers warnings.
- [ ] Accidental trailing spaces are removed; intentional trailing spaces use `\s`/proper escapes.
- [ ] `\u0020` is not used in place of `\s` to protect line endings.
- [ ] `\n`, `\t`, `\\`, line continuations, and escaping layers have been checked.
- [ ] Compiled with `javac -Xlint:text-blocks`; CI uses `-Werror` per policy.
- [ ] Unit tests compare the **raw String**, not cleaned with `trim()`/`strip()`.
- [ ] Tests verify trailing newlines, leading/trailing spaces, and TAB characters.
- [ ] Byte-exact payloads are additionally tested in UTF-8.
- [ ] After any source auto-formatting, exact-string tests are re-run.
- [ ] `--enable-preview` is not used for text blocks on Java 17+.
- [ ] `TextBlockValueTests` passes all 8 checks and reports `tests.passed=8`.
- [ ] `TextBlockCompilerLintDemo` detects both warning categories and fails with `-Werror`.
- [ ] Compiler warnings are not confused with compile errors or runtime business errors.

## 21. Supported Official Documentation

1. [Oracle Java SE 25 — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): syntax, closing delimiters, incidental indentation, trailing whitespace, `-Xlint:text-blocks`, escape translation, and visual examples.
2. [Oracle Java SE 25 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): detailed guide on compiler warnings, tabs/spaces, line normalization, `\s`, and `\` + line terminator.
3. [Java Language Specification, Java SE 25 — `3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): formal language specification for literal formatting and processing.
4. [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standardized in **Java 15**; indentation/whitespace stripping and escape behavior remain foundational.
5. [Oracle Java SE 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-Xlint:text-blocks`, `-Xlint:all`, `-Werror`, `--release`, and `-encoding`.
6. [Oracle Java SE 25 — String API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `equals`, `indent`, `stripIndent`, `translateEscapes`, `formatted`, `getBytes`.
7. [Java SE 25 — Java Compiler API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): programmatic compiler, `DiagnosticCollector`, and `JavaFileManager`.

**Summary:** `javac -Xlint:text-blocks` catches two issues easily missed by eye—**inconsistent whitespace indentation** and **stripped trailing whitespace**. `-Werror` enforces warnings in CI, yet **a clean compile does not prove the `String` is right**: always test exact **trailing newlines, space counts, TABs, escapes, and UTF-8 bytes**. When a text block looks right in source yet produces wrong data, recall the pipeline **normalize line endings → strip incidental whitespace → translate escapes**, then use `equals` and invisible-character visualization to pinpoint the bug.