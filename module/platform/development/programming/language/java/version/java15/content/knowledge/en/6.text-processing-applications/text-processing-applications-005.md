# Readable Test Data with Text Blocks in Java

## 1. Why Are Text Blocks Useful for Test Data?

In Java testing, input data or expected output is often a multi-line piece of text: JSON, CSV, SQL, HTML, reports, logs, error messages, or API request payloads. Previously, concatenating multiple short literals with `+` and `\n` escapes made it hard for readers to see the actual structure of the data.

A **text block** is a multi-line `String` literal, opened and closed with `"""`. The syntax became official in **Java 15** and remains supported in Java 17+ and modern releases. Test content can be written close to the exact text the real application receives or produces:

```java
String csv = """
        id,name
        1,Lan
        2,Minh
        """;
```

The actual value of `csv` is `"id,name\n1,Lan\n2,Minh\n"`. Text blocks help you:

- See line structure, fields, and data order directly inside test code.
- Easily compare **inputs** and **expected outputs** without long string concatenations.
- Avoid most quote escaping inside JSON or HTML.
- Keep fixture content close to `assertEquals`, so reviewers clearly see the test case's requirements.
- Reduce dependence on whether the source file uses CRLF or LF line endings.

A text block only produces a **character string**: it does not parse JSON, validate SQL, or turn arbitrary text into a domain-accurate fixture on its own. You still must choose representative data and write appropriate assertions.

## 2. Three Fixture Forms Where Text Blocks Work Well

### 2.1. Multi-line JSON Payloads

```java
String requestBody = """
        {
          "user": "Lan",
          "enabled": true,
          "roles": ["author", "reviewer"]
        }
        """;
```

With JSON, `"` inside content generally does not need escaping as in ordinary Java string literals. This keeps fixtures close to payloads sent in HTTP requests or read from files.

Even so, **text that looks like JSON does not guarantee valid JSON**. If the test's goal is JSON content semantics, use the project's JSON parser/serializer to check syntax and structure. If the goal is verifying the exact JSON string produced, full `String` comparison may fit, including whitespace and field order when required by the contract.

### 2.2. CSV, Logs, and Text-Processing Output

```java
String csv = """
        product,quantity
        pen,3
        book,5
        """;

String expectedReport = """
        total=8
        rows=2
        """;
```

This is an input/output pair that is easy to review. Every row and `,` delimiter can be checked at a glance. When running tests, you still need to verify whether the actual output has the exact expected trailing newline, line count, and whitespace.

### 2.3. SQL, HTML, XML, or Message Templates

```java
String sql = """
        SELECT id, title
        FROM articles
        WHERE status = ?
        ORDER BY id
        """;

String html = """
        <section class="result">
          <h2>Success</h2>
          <p>Saved</p>
        </section>
        """;
```

Text blocks suit these examples because they preserve the readable layout of queries and nested tags. In database access code, you still must **bind parameters** (e.g., `PreparedStatement`) rather than interpolating untrusted input directly into SQL. Text blocks do not replace secure data handling rules.

## 3. Understand the Exact `String` Value Before Writing Assertions

Text blocks make source code readable, yet the resulting string does not necessarily include all whitespace visible in the Java file. The compiler processes content according to language rules:

1. CR, LF, and CRLF line terminators in the **text block source** are normalized to LF (`\n`).
2. Common leading indentation is treated as **incidental indentation** and stripped.
3. Escape sequences such as `\n`, `\r`, `\t`, and `\s` are processed afterward.

Example:

```java
String expected = """
        START
          ITEM
        END
        """;
```

Equivalent value:

```java
String expected = "START\n  ITEM\nEND\n";
```

The indentation used to align the text block inside a class or method does not become leading spaces on every line. Only the `ITEM` line retains **two intentional spaces** after stripping the common margin.

### 3.1. Trailing Newline Depends on the Closing Delimiter Position

```java
String withFinalLf = """
        done
        """;
// Value: "done\n"

String withoutFinalLf = """
        done""";
// Value: "done"
```

A closing `"""` on a new line retains the LF after `done`. Placing it immediately after `done` omits the trailing LF. This is an important distinction when testing files, network protocols, or byte-exact reports.

### 3.2. CRLF Source Lines Do Not Produce CRLF in Text Blocks

Even if a `.java` file is saved with CRLF (common on Windows), actual newlines in a text block are normalized to LF. If an output contract strictly requires CRLF, produce that value intentionally:

```java
String expectedLf = """
        A
        B
        """;

String expectedCrlf = expectedLf.replace("\n", "\r\n");
```

This `replace` works cleanly because `expectedLf` contains only LF. For runtime data that might **already contain CRLF**, normalize CRLF/CR to LF before converting to CRLF to avoid creating `\r\r\n`.

### 3.3. When Trailing Line Spaces Are Data Under Test

Java normally strips incidental trailing spaces in text blocks. If a test genuinely requires trailing spaces on a line, you can use the `\s` escape (a single space) to preserve them:

```java
String padded = """
        name:\s\s
        """;
// Value: "name:  \n" (two spaces before LF)
```

Avoid relying on typing trailing spaces at the end of source lines: editors may automatically trim them. Only put such spaces into fixtures when the contract demands them; otherwise, keep tests simple.

## 4. Complete Runnable Example on Java 17+

Create the file `ReadableFixtureDemo.java`. The example uses text blocks for CSV input data and the expected output of a quantity-summarizing method.

```java
import java.util.List;

public class ReadableFixtureDemo {
    public static void main(String[] args) {
        String csv = """
                item,quantity
                apple,3
                banana,5
                """;

        String expected = """
                total=8
                rows=2
                """;

        String actual = summarize(csv);

        if (!expected.equals(actual)) {
            throw new AssertionError("Expected: " + visible(expected)
                    + ", actual: " + visible(actual));
        }

        System.out.println("PASS");
        System.out.println("inputLines=" + csv.lines().count());
        System.out.println("endsWithLF=" + expected.endsWith("\n"));
        System.out.println("exactLength=" + expected.length());
    }

    static String summarize(String csv) {
        List<String> lines = csv.lines().toList();
        int total = 0;

        for (String line : lines.subList(1, lines.size())) {
            String[] fields = line.split(",", -1);
            if (fields.length != 2) {
                throw new IllegalArgumentException("Invalid row: " + line);
            }
            total += Integer.parseInt(fields[1]);
        }

        return "total=" + total + "\nrows=" + (lines.size() - 1) + "\n";
    }

    static String visible(String text) {
        return text.replace("\r", "\\r")
                .replace("\n", "\\n")
                .replace("\t", "\\t");
    }
}
```

Run with JDK 17 or newer:

```bash
javac ReadableFixtureDemo.java
java ReadableFixtureDemo
```

Exact output:

```text
PASS
inputLines=3
endsWithLF=true
exactLength=15
```

**Detailed explanation:**

- `csv` has 3 non-empty lines: the `item,quantity` header and two records.
- `csv.lines()` yields lines **without line terminators**, so `count()` is 3; the trailing newline does not inflate the count to 4 lines.
- `summarize(csv)` sums `3 + 5 = 8`, counts 2 records, and returns `"total=8\nrows=2\n"`.
- `expected.equals(actual)` checks the entire string, including characters, `=`, line order, spaces, and the trailing LF. Even a single-character mismatch fails the check.
- `expected.endsWith("\n")` is `true`; `expected.length()` is 15 UTF-16 code units (`"total=8"` is 7, LF is 1, `"rows=2"` is 6, LF is 1).
- The `visible` helper aids diagnostics by turning literal CR/LF/tabs into visible sequences `\\r`, `\\n`, `\\t`. It is only for error display and **does not modify** the underlying strings being compared.

This example is a standalone Java program requiring no external testing libraries beyond the JDK. Here `summarize` stands in for the code under test; in a real project, replace it with your system's method.

## 5. Using Text Blocks in JUnit Jupiter

If your project uses JUnit Jupiter, you can use the same text block pattern with standard assertions:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CsvReportTest {
    @Test
    void summarizesCsvIntoReadableReport() {
        String csv = """
                item,quantity
                apple,3
                banana,5
                """;

        String expected = """
                total=8
                rows=2
                """;

        String actual = ReadableFixtureDemo.summarize(csv);

        assertEquals(expected, actual);
    }
}
```

**This JUnit snippet requires the JUnit Jupiter dependency and the `ReadableFixtureDemo` class from the previous example**, placed in the same package (or with adjusted visibility and package). It is an example for integration into a test suite, not a standalone program runnable via `java CsvReportTest`.

The advantage of `assertEquals(expected, actual)` is that testing libraries and IDEs display a diff between expected and actual; text blocks keep the expected side readable directly in source. When testing APIs returning JSON where only **structural equivalence** is required, parsing JSON and comparing data trees may be more appropriate than exact string comparison because whitespace and field order may not be part of the contract.

## 6. Choosing a Testing Strategy Based on the Data Contract

| What Needs Verification | Suitable Approach | Why |
| --- | --- | --- |
| CSV files, reports, templates needing character-exact output | `String` comparison with text block via `assertEquals` | Catches LF, spaces, and line order |
| JSON/XML where contract only requires structure | Parse with an appropriate parser and compare structure | Avoids false failures from formatting or indentation |
| HTTP request body requiring exact format verification | Expected text block compared against actual body | Easy to review payload and spot extra characters |
| Individual log lines or messages | Expected text block, or compare line lists if **intentionally** ignoring line endings | Avoids conflating distinct test criteria |
| Test only requiring trailing LF | `assertTrue(actual.endsWith("\n"))` alongside domain assertions | States the requirement clearly instead of vague comparisons |
| Large fixture shared across many tests | UTF-8 file in `src/test/resources` | Easier to manage separately and avoids bloated test classes |

Crucially, **do not normalize data just to make a test PASS**. For example, `expected.strip().equals(actual.strip())` can silently mask a missing trailing newline or lost spaces; if those are part of the requirement, such comparison hides bugs.

When a contract treats CRLF and LF as equivalent, normalize **intentionally**, for example:

```java
static String normalizeNewlines(String text) {
    return text.replace("\r\n", "\n")
               .replace("\r", "\n");
}
```

Then compare the normalized strings and state the reason clearly in the test name or description. Do not use this helper when the test is verifying exact line-ending types.

## 7. Templates with Substituted Values: Use for the Right Purpose

Because a text block is a `String`, you can use `String.formatted(...)` (added in Java 15) or `String.format(...)`:

```java
String template = """
        Hello, %s!
        You have %d new messages.
        """;

String expected = template.formatted("Lan", 2);
```

`expected` evaluates to `"Hello, Lan!\nYou have 2 new messages.\n"`. If static content in a format string needs a literal percent sign, write `%%`.

However, **formatting does not escape for JSON, XML, SQL, or HTML**. For example, a username containing a double quote can break JSON syntax if inserted via `%s`; untrusted values can create vulnerabilities if interpolated into SQL. When building JSON with dynamic data, use the project's serializer; for SQL, use parameter binding.

In tests, prefer fixtures with fixed values whenever that suffices to describe the case; when multiple input variations are needed, use parameterized tests or clearly named factories/helpers rather than building overly complex format templates.

## 8. When Should Fixtures Be Stored in Files?

Text blocks fit when data is **small or medium, specific to a single test, and helpful to read right next to the assertion**. Roughly 5–30 lines of concise CSV/JSON are usually easier to read inline in code.

Conversely, consider files under `src/test/resources` when one or more of these apply:

- Hundreds of lines of JSON/HTML/XML obscure the test logic.
- Multiple tests share the same payload, where duplication would cause drift.
- You need to test **exact bytes**, such as a BOM, native CRLF, or file encoding.
- Input is a large production sample or binary data unsuitable for source code.
- The fixture evolves independently of code or needs editing with dedicated tools.

Text blocks can still hold short expected values even when the input comes from a file. Choose clear names like `inputCsv`, `expectedReport`, and `expectedJson`; avoid names like `a`, `b`, or `text1` when readers need to distinguish roles.

## 9. Common Mistakes with Text Block Fixtures

1. **Confusing source indentation with actual data.** Java strips incidental indentation; to preserve exact spaces, verify with `equals` and check the closing delimiter position.
2. **Forgetting the trailing LF.** A closing delimiter on its own line after content produces a trailing LF; placed right after the last character, it usually omits it.
3. **Assuming CRLF source files produce CRLF strings.** Inside text blocks, source newlines are normalized to LF; tests for CRLF protocols must specify CRLF explicitly.
4. **Reflexively calling `strip()` on both sides of an assertion.** Stripping whitespace can prevent tests from catching formatting bugs visible to real users.
5. **Comparing JSON verbatim when only semantics matter.** Formatters, serializers, and indentation may vary while JSON data remains equivalent; in that case, parse and compare structure.
6. **Using `System.out.println(actual)` to inspect how many newlines exist.** `println` adds its own newline; use `equals`, `endsWith`, `length`, or a `visible` helper instead.
7. **Interpolating unescaped dynamic data into JSON/SQL.** Text blocks do not replace serializers or prepared statements.
8. **Overusing huge inline fixtures in test sources.** When data makes the test harder to read, move it to a clearly named resource file.

## 10. Checklist When Reviewing Tests with Text Blocks

- Does the fixture represent a realistic scenario and meaningful expected output?
- Does the text block have the right closing delimiter, indentation, trailing LF, and significant spaces?
- Is the assertion testing **exact text** or **structural equivalence** per the contract?
- Is the test independent of locale, OS line endings, and unspecified ordering?
- If the fixture uses dynamic data, is value insertion safe and valid for the target format?
- Can a newcomer understand the input and expected output immediately without jumping across many files?
- Does a failing output produce a clear test message that makes the difference easy to spot?

**Key takeaway:** Text blocks make multi-line test data look like its real form, making tests easier for humans to read and review. Correctness still comes from understanding newline/indentation rules, matching the comparison method to the contract, and properly testing the behavior of the code under test.

## Current Reference Documentation

- [Java Language Specification — Text Blocks, §3.10.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): rules for literal content, incidental indentation, newline normalization, and escapes.
- [Oracle Java — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): syntax examples and usage patterns for text blocks.
- [Java String API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `lines()`, `formatted()`, `stripIndent()`, and string operations.
- [JUnit User Guide](https://docs.junit.org/current/user-guide/): organizing tests and using assertions in JUnit Jupiter.

This lesson uses official syntax and APIs actively supported in modern Java; standalone runnable examples target Java 17+.
