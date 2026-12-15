# Migrating Multi-Line Data to Text Blocks with Tests

**Java 15+ Hands-on Exercise**: migrate multi-line strings currently written using string concatenation and escape characters (`\n`, `\"`, `\\`) to **text blocks**, then write tests to prove that the output data remains character-for-character identical. The content applies to modern JDKs, especially Java 17+; text blocks became an official language feature in **Java 15 (JEP 378)** and continue to be supported.

The goal is not merely to make the code shorter. A compliant migration must preserve **line structure, significant spaces, quotation marks, backslashes, and the trailing newline** according to the application's contract. Minor discrepancies in JSON, SQL, HTML, emails, or test data can cause the program to behave differently from before.

## 1. Learning Outcomes and Scope

After this hands-on exercise, you will be able to:

1. Identify when it is beneficial to convert a fixed multi-line string in Java code into `""" ... """`.
2. Write correct syntax and understand the rules for opening/closing triple-quote delimiters.
3. Accurately predict the string produced by the compiler after line-terminator normalization, incidental indentation removal, and escape processing.
4. Migrate multi-line SQL/JSON from string concatenation to text blocks while preserving the data.
5. Create **regression tests** using `String.equals` comparisons and verify whitespace/escaping cases separately.
6. Distinguish between **literals in source code** and multi-line data read **at runtime** from files/APIs.
7. Identify when `\s`, the line-continuation `\` character, `\\`, and `.formatted(...)` are needed, avoiding unintended content changes in the application.

**Hands-on deliverable:** a standalone Java file `TextBlockMigrationDemo.java`, runnable on Java 17+, printing test status; plus a `JUnit Jupiter` example for integration into projects with a testing framework.

## 2. What Is a Text Block?

A text block is a way of writing a **`String` literal** that can span multiple lines. It still has the type `java.lang.String`, so methods such as `equals`, `length`, `formatted`, and `getBytes` work just like with ordinary strings.

Example of writing a multi-line string before and after migration:

```java
// Written with string literals and concatenation:
String before = "Order:\n"
              + "- ID: 42\n"
              + "- Status: OK\n";

// Written with a text block:
String after = """
    Order:
    - ID: 42
    - Status: OK
    """;

System.out.println(before.equals(after)); // true
```

This is an **illustrative code snippet** placed inside a Java method. Both strings equal `"Order:\n- ID: 42\n- Status: OK\n"`. The opening `"""` must be followed by a **line terminator**, so content cannot be written immediately after the opening delimiter on the same line.

A text block is a literal processed at **compile time**; it does not automatically read files or transform arbitrary data received over the network. If data changes at runtime, keep reading it using `Files.readString`, a reader, or the corresponding API, and use text blocks only for static templates/fixtures in source code.

### 2.1. Three Steps Performed by the Compiler

Semantically, Java processes the content of a text block in order:

1. **Normalize line terminators** in the source: CRLF (`\r\n`) and CR (`\r`) become LF (`\n`).
2. **Remove incidental whitespace**: strip common indentation considered incidental; strip unprotected trailing whitespace on each line.
3. **Interpret escape sequences** such as `\n`, `\t`, `\s`, `\\`, `\"`, and `\` immediately before a line terminator.

The order matters. For example, `\s` is translated into a space **after** trailing whitespace removal, so it can preserve a space at the end of a line.

Example:

```java
String message = """
    A
      B
    """;
```

The actual value is `"A\n  B\n"`: `A` has no leading spaces, `B` has **two** leading spaces, and the string **ends with `\n`**.

### 2.2. The Closing Delimiter Determines Whether There Is a Trailing Newline

If the closing triple quotes stand **on their own line**, the last content line has an LF character:

```java
String withFinalLf = """
    alpha
    beta
    """;
// "alpha\nbeta\n"
```

If the closing delimiter is placed **immediately after the last character**, the string has no trailing LF:

```java
String withoutFinalLf = """
    alpha
    beta""";
// "alpha\nbeta"
```

You can also omit the trailing LF using the line-continuation escape while keeping the closing delimiter on its own line:

```java
String withoutFinalLf = """
    alpha
    beta\
    """;
// "alpha\nbeta"
```

The three examples above are **alternative declarations**; putting them together in the same code block requires renaming the variables to avoid duplicate declarations. Do not assume that `println` or an editor displays trailing differences: you must check `equals`, `endsWith("\n")`, `length()`, or byte output.

### 2.3. Whitespace: Intentional Preservation and Removal

Example with meaningful indentation:

```java
String tree = """
    root
      child
    """;
// "root\n  child\n"
```

The common leading whitespace before `root` and `child` resulting from placement in the source file is stripped, while the two relative spaces before `child` are preserved.

Trailing whitespace on source lines is stripped by default. If the application truly needs a space after the character `X`, use `\s`:

```java
String content = """
    X\s
    """;
// "X \n"
```

For very long lines, a `\` immediately before a line terminator allows joining two source lines into **one line in the value**:

```java
String joined = """
    alpha\
    beta
    """;
// "alphabeta\n"
```

`\s` and line continuation are supported features; use them intentionally and with tests. Do not overuse them merely to shorten code.

### 2.4. Text Blocks Are Not Raw Strings

Text blocks reduce the number of escapes you need to write, but they **still interpret escapes**. Ordinary JSON double quotes can be written directly; a backslash that needs to appear in the data must be escaped:

```java
String json = """
    {"message": "first\\nsecond"}
    """;
```

The Java string value contains the characters `{"message": "first\nsecond"}` from the **perspective of having a backslash and the letter `n`**, not an actual line break inside the JSON string value. In a Java source text block, `\\n` produces the two characters `\` and `n` in JSON. If you write `\n`, Java turns it into an actual LF, which can make the JSON invalid because it contains an unescaped line break inside a string value.

Strings with multiple consecutive double quotes, especially embedded `"""`, may require escaping one quote so as not to accidentally close the text block. Do not blindly strip all `\` characters from legacy data during migration.

## 3. Test-Backed Migration Workflow

Suppose you are maintaining a multi-line SQL query or JSON fixture declared with string concatenation. The hands-on workflow should be as follows:

1. **Document the contract before changing anything:** which lines have leading/trailing spaces; whether there are blank lines; whether LF or CRLF is used; whether the string has a trailing newline; what `\` and `"` characters mean.
2. **Keep the old variable or declaration function as an oracle in the test** and write tests confirming the expected content with an explicit literal. Do not treat an existing buggy output as "correct" just because it currently matches the old code.
3. **Write the text block** with clear opening/closing delimiters, consistent indentation, and exact preservation of data characters. Choose whether to put the closing delimiter on its own line or at the end of the line according to the newline contract.
4. **Compare the actual string** using `expected.equals(actual)` or `assertEquals(expected, actual)`. Add dedicated assertions for line count, whitespace, trailing newline, and escape sequences.
5. **Run automated tests** on the exact JDK and encoding used by the project; only remove the old oracle once an independent fixture/assertion is in place.
6. When the data is a template or SQL, also verify behavior at the **consumer**: can the JSON parser read it, does the database driver accept the SQL statement properly, does the HTML renderer produce the expected output?

Do not use `String.trim()`, `strip()`, `replaceAll("\\s+", " ")`, or `lines().collect(joining(...))` as a way to "make the test pass", because those operations **alter** the content. If the application permits normalization, document the normalization rules explicitly and test the normalized result.

## 4. Complete Hands-on Exercise: Migrating SQL, JSON, and Byte-Exact Testing

Create the file **`TextBlockMigrationDemo.java`** with the following content. The code uses only Java SE with no external libraries. The `same` method throws `AssertionError` on any mismatch; it does not depend on the JVM `-ea` option. The `original...()` methods represent the old declaration style for comparison in the exercise.

```java
public final class TextBlockMigrationDemo {

    private TextBlockMigrationDemo() {
        // Utility class: contains only hands-on examples.
    }

    static String originalSql() {
        return "SELECT id, name\n"
             + "FROM customers\n"
             + "WHERE status = ?\n"
             + "ORDER BY id\n";
    }

    static String sqlTextBlock() {
        return """
            SELECT id, name
            FROM customers
            WHERE status = ?
            ORDER BY id
            """;
    }

    static String originalJson() {
        return "{\n"
             + "  \"message\": \"line1\\nline2\",\n"
             + "  \"enabled\": true\n"
             + "}\n";
    }

    static String jsonTextBlock() {
        return """
            {
              "message": "line1\\nline2",
              "enabled": true
            }
            """;
    }

    static String treeTextBlock() {
        return """
            root
              child
            """;
    }

    static String withoutFinalLf() {
        return """
            alpha
            beta""";
    }

    static String preserveTrailingSpace() {
        return """
            X\s
            """;
    }

    static String joinSourceLines() {
        return """
            alpha\
            beta
            """;
    }

    static String greetingTemplate() {
        return """
            Hello, %s!
            Record count: %d
            """.formatted("Lan", 3);
    }

    private static String visible(String text) {
        return text.replace("\\", "\\\\")
                   .replace("\r", "\\r")
                   .replace("\n", "\\n")
                   .replace(" ", "·");
    }

    private static void same(String name, String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(name
                    + "\nExpected: [" + visible(expected) + "]"
                    + "\nActual:   [" + visible(actual) + "]");
        }
    }

    public static void main(String[] args) {
        String sqlExpected =
                "SELECT id, name\n"
              + "FROM customers\n"
              + "WHERE status = ?\n"
              + "ORDER BY id\n";

        same("SQL baseline", sqlExpected, originalSql());
        same("SQL migrated", sqlExpected, sqlTextBlock());
        same("SQL before/after", originalSql(), sqlTextBlock());
        System.out.println("PASS SQL migration");

        String jsonExpected =
                "{\n"
              + "  \"message\": \"line1\\nline2\",\n"
              + "  \"enabled\": true\n"
              + "}\n";

        same("JSON baseline", jsonExpected, originalJson());
        same("JSON migrated", jsonExpected, jsonTextBlock());
        same("JSON before/after", originalJson(), jsonTextBlock());
        System.out.println("PASS JSON migration");

        same("indentation", "root\n  child\n", treeTextBlock());
        same("without final LF", "alpha\nbeta", withoutFinalLf());
        same("trailing space", "X \n", preserveTrailingSpace());
        same("joined lines", "alphabeta\n", joinSourceLines());
        System.out.println("PASS whitespace and newlines");

        same("formatting", "Hello, Lan!\nRecord count: 3\n",
             greetingTemplate());
        System.out.println("PASS formatted text block");

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile with UTF-8 and enable warnings related to text blocks:

```bash
javac -encoding UTF-8 -Xlint:text-blocks TextBlockMigrationDemo.java
java TextBlockMigrationDemo
```

**Exact stdout when all tests pass:**

```text
PASS SQL migration
PASS JSON migration
PASS whitespace and newlines
PASS formatted text block
ALL CHECKS PASSED
```

If any comparison fails, the program throws an `AssertionError` with a readable representation: LF as `\n`, CR as `\r`, spaces as `·`, and backslashes as `\\`. This makes line-ending or space discrepancies visible where the console would otherwise hide them. `-Xlint:text-blocks` helps detect certain inconsistent indentation patterns or trailing whitespace at risk of being stripped; how tools display warnings may vary across JDKs.

### 4.1. Explaining the Tests in the Example

**SQL:** Both the concatenated version and the text block version contain the `?` parameter placeholder. The test compares character by character including `\n`, rather than just searching for the keyword `SELECT`. In a real application, values for `?` are bound via `PreparedStatement`—**do not** interpolate user data into SQL using `.formatted()` to avoid injection.

**JSON:** The old version has the Java literal `"\\n"` in source; it produces `\n` meaning the **two characters backslash and `n`** in the JSON data. The text block must also write `\\n` to preserve the same content. Double quotes surrounding property names and JSON strings do not need `\"` because they do not close the text block.

**Indentation:** In `treeTextBlock`, the two relative spaces before `child` are real data and must exist. Visually inspecting source code without tests makes it very easy to mistake them for incidental indentation.

**Final newline:** `withoutFinalLf` places the closing delimiter right after `beta`; the test requires the string to end with the character `a`, with no trailing `\n`. Conversely, the text blocks closed on their own line in this exercise have a trailing newline.

**Trailing space:** `preserveTrailingSpace` has `\s` before LF; `same("trailing space", "X \n", ...)` catches it if someone deletes this escape.

**Line continuation:** The `\` at the end of the line after `alpha` joins `alpha` and `beta` into `alphabeta`, while the last line still ends with LF because the closing delimiter is on its own line.

**Formatting:** `.formatted("Lan", 3)` substitutes `%s` and `%d` and returns an ordinary `String`. It uses `java.util.Formatter` formatting, **not** automatic variable interpolation; a literal `%` in the template may need to be written as `%%`.

### 4.2. Verifying Data at the Byte Level When Required

If the file contract requires UTF-8 and LF, in addition to string comparison you can use:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

// Code snippet inside a test method:
byte[] before = originalSql().getBytes(StandardCharsets.UTF_8);
byte[] after = sqlTextBlock().getBytes(StandardCharsets.UTF_8);
if (!Arrays.equals(before, after)) {
    throw new AssertionError("UTF-8 bytes changed");
}
```

**This is an illustrative snippet, not a standalone Java file.** The two `import` statements belong at the top of the file; the two methods in the example belong to `TextBlockMigrationDemo`, so from another class you must call them through the class name or access them appropriately. If two `String` values are equal, encoding them with the same UTF-8 charset naturally produces identical bytes; byte comparison is useful to make integration requirements with files, HTTP, or external systems explicit.

Data read from a source file with CRLF (`\r\n`) is **not automatically equivalent** to a text block using LF. If the contract permits normalization, write an explicit step converting CRLF/CR to LF and test it. If CRLF bytes must be preserved, construct the exact string with `\r\n` or use a resource fixture that preserves the raw content.

## 5. Writing JUnit Jupiter Tests

A `main` method is convenient for learning and quick runs. In a project using JUnit Jupiter, create **`TextBlockMigrationDemoTest.java`** in the test source set under the same package as the example class. The tests below call the package-private `static` methods from the hands-on exercise.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class TextBlockMigrationDemoTest {

    @Test
    void sqlTextBlockMatchesExactBaseline() {
        String expected =
                "SELECT id, name\n"
              + "FROM customers\n"
              + "WHERE status = ?\n"
              + "ORDER BY id\n";

        assertEquals(expected, TextBlockMigrationDemo.originalSql());
        assertEquals(expected, TextBlockMigrationDemo.sqlTextBlock());
        assertTrue(TextBlockMigrationDemo.sqlTextBlock().endsWith("\n"));
    }

    @Test
    void jsonPreservesBackslashAndQuotes() {
        String expected = """
            {
              "message": "line1\\nline2",
              "enabled": true
            }
            """;

        assertEquals(expected, TextBlockMigrationDemo.jsonTextBlock());
        assertTrue(expected.contains("line1\\nline2"));
        assertFalse(expected.contains("line1\nline2"));
    }

    @Test
    void indentationAndFinalLineAreStable() {
        assertEquals("root\n  child\n",
                     TextBlockMigrationDemo.treeTextBlock());
        assertEquals("alpha\nbeta",
                     TextBlockMigrationDemo.withoutFinalLf());
        assertFalse(TextBlockMigrationDemo.withoutFinalLf()
                                       .endsWith("\n"));
    }

    @Test
    void escapeProcessingIsIntentional() {
        assertEquals("X \n",
                     TextBlockMigrationDemo.preserveTrailingSpace());
        assertEquals("alphabeta\n",
                     TextBlockMigrationDemo.joinSourceLines());
        assertEquals("Hello, Lan!\nRecord count: 3\n",
                     TextBlockMigrationDemo.greetingTemplate());
    }
}
```

The assertions verify both the **overall value** and the **error-prone edge cases**. For the JSON test specifically, note that `expected` is also a text block and therefore not a completely independent oracle; in strict projects, add a fixture as an explicit `String` literal, an approved sample file with a verified hash, or a JSON parser to verify syntax and parsed data.

To run JUnit, the project must declare the corresponding dependency and test runner. Example configuration in **Gradle Groovy DSL**:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.13.4'
}

test {
    useJUnitPlatform()
}
```

This is a **syntax example**, not a requirement that the project use that exact version. Pick the appropriate JUnit version from your project's BOM/version catalog. In Maven, configure the corresponding dependency and Surefire/JUnit Platform setup. A standalone JUnit file cannot be compiled with plain `javac` without the library on the classpath.

## 6. Migration Cases Requiring Extra Care

### 6.1. Data with Blank Lines

A blank line between two content lines is still meaningful:

```java
String note = """
    Paragraph one.

    Paragraph two.
    """;
// "Paragraph one.\n\nParagraph two.\n"
```

An appropriate test is `assertEquals("Paragraph one.\n\nParagraph two.\n", note)`. Simply counting lines with `String.lines()` does not fully prove whether a trailing LF exists because this API returns a stream of lines without preserving delimiters.

### 6.2. Data Containing Fixed Whitespace

A protocol file or a fixture representing a fixed-width table may require exact column counts, space counts, and LF characters. Do not rely on invisible trailing whitespace in source code. If a single trailing space is needed, use `\s`; multiple spaces can use multiple `\s`, octal escapes `\040`, or clearly tested alternatives. Mixing tabs and spaces for indentation easily yields unpredictable results because the compiler counts whitespace characters according to language rules, not editor display width.

Example preserving **two** spaces after `A`:

```java
String fixed = """
    A\s\s
    B
    """;
// "A  \nB\n"
```

Do not rely on an editor automatically adding or stripping trailing whitespace to produce fixed-format data without assertions.

### 6.3. Legacy Strings Containing CRLF

The Java compiler normalizes line endings **of a text block in source** to LF. For example, two copies of Java source with CRLF or LF line endings still produce a text block with the same logical line breaks. However, if legacy code explicitly builds `"\r\n"`, migrating to a text block with literal newlines changes them to `"\n"`:

```java
String oldProtocol = "A\r\nB\r\n";
String newProtocol = """
    A
    B
    """;

System.out.println(oldProtocol.equals(newProtocol)); // false
```

To **preserve CRLF**, you can create the text block with LF and replace line endings afterward (when clearly required):

```java
String protocolCrLf = """
    A
    B
    """.replace("\n", "\r\n");
```

The two snippets above are illustrative declarations; do not blindly apply line-ending replacement to data that already contains CRLF or binary data. When working with formats that specify their own line-ending standards, test the byte stream or an actual fixture file.

### 6.4. HTML, JSON, and Content with Many Double Quotes

Text blocks often make HTML/JSON templates easier to read:

```java
String html = """
    <section>
      <p class="notice">Hello</p>
    </section>
    """;
```

Individual `"` characters in HTML do not need escaping. If the content actually contains three consecutive double quotes, check how to escape them so the Java parser does not mistake them for the end of the text block. For JSON, you still must protect JSON escapes (`\\n`, `\\t`, `\\uXXXX` when storing an actual backslash character) as required by the data.

Do not judge a text block as "valid JSON" just because the Java program compiles: `String` tests cannot replace JSON parsing tests, schema validation, or consumer integration tests.

### 6.5. Dynamic Templates with `.formatted(...)`

Example:

```java
String report = """
    Recipient: %s
    Quantity: %d
    """.formatted("Lan", 4);
```

The result is `"Recipient: Lan\nQuantity: 4\n"`. If the template contains a percent sign that must stay literal, use `%%` per `Formatter` rules. Number formatting, dates/times, and locale can affect output; for data requiring exact reproducibility, specify the locale/formatting method explicitly and test it.

**Do not use a text block + `.formatted(userInput)` as a security escaping mechanism for SQL, HTML, or JSON**. `formatted` only inserts text according to a format specifier; it does not bind SQL parameters, encode JSON, or escape HTML. Use bind parameters for SQL, a serializer for JSON, and context-aware escaping for HTML.

### 6.6. Reading Multi-Line Data at Runtime

If the original requirement is to "read multi-line content from a file" and pass it into processing, a text block does not replace the read operation:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Inside a method that declares throws IOException or handles exceptions:
String data = Files.readString(Path.of("input.txt"),
                               StandardCharsets.UTF_8);
```

This is a **snippet that depends on a file and exception handling**, not a standalone program. It reads true runtime data; the data changes when the file changes. Conversely, a text block is stored in source code and packaged with the program. You can use a text block as *expected* test data for a file input, but store large fixtures externally or when they need independent editing.

### 6.7. Text Blocks in Snapshot/Golden File Tests

For outputs such as SQL, emails, or reports, you can write the expected value as a text block for easier review. However, if both the **implementation** and **expected** value are modified at the same time, tests can keep passing even when business behavior has changed incorrectly. Better practices:

- Approve fixtures/golden outputs independently when content is critical.
- Compare meaningful structure with a parser/schema where appropriate, alongside byte/string checks.
- Only intentionally normalize content when the contract permits it; encode the normalization rules in tests.
- Review diffs showing spaces and line endings whenever templates change.

## 7. Minimum Test Suite Before Removing Old String Concatenation

| Test Case | Input/Migrated Value | Required Assertion |
| --- | --- | --- |
| Basic multi-line | Two or more lines of text | `equals` against locked baseline string |
| Double quotes | HTML/JSON with `"..."` | All `"` characters preserved |
| Literal backslash | JSON containing `\\n` in Java source | JSON value preserves **backslash + n** |
| Relative indentation | `root`, `  child` | Two spaces before `child` remain |
| Blank line | Empty line between paragraphs | Two consecutive LF characters |
| Trailing LF | Closing delimiter on its own line | `endsWith("\n") == true` when contract requires it |
| No trailing LF | Closing delimiter flush with last char or line continuation | `endsWith("\n") == false` |
| Intentional trailing space | `X\s` | `"X \n"` |
| Joining two source lines | `alpha\` and `beta` | `"alphabeta\n"` |
| Legacy CRLF input | `"\r\n"` | Explicitly test CRLF preservation or valid normalization |
| Formatted output | `%s`, `%d`, `%%` | Characters, newlines, and substituted values correct |
| Parser/consumer | SQL, JSON, HTML, template | Downstream consumer interprets content properly |

Testing depth should match business impact. Simple display documentation strings may only need content comparison; signed data, protocols, standard exports, or golden files must check encoding/line endings at the byte level if the contract requires it.

## 8. Common Mistakes and How to Fix Them

1. **Putting content immediately after the opening `"""`.** A text block must have a line terminator after the opening delimiter; if there is only one line, a regular string literal may be simpler.
2. **Forgetting the trailing newline.** Closing `"""` on its own line puts an LF after the last data line. Check `endsWith("\n")`.
3. **Wrong indentation from mismatched closing delimiter placement.** The compiler strips incidental indentation based on block structure; use consistent indentation and test the actual content.
4. **Trying to preserve trailing spaces by typing spaces in the editor.** The compiler strips trailing whitespace by default; use a tested escape when a trailing space is truly needed.
5. **Forgetting to escape backslashes in JSON or regex.** A text block is not a raw literal; `\\` is still how to represent one backslash in the value.
6. **Accidentally turning CRLF into LF in protocols.** Source text blocks normalize to LF; test explicitly when migrating from legacy strings containing `\r\n`.
7. **Using `==` to compare content.** `==` compares references; use `String.equals`, `assertEquals`, or byte comparison.
8. **Testing only `contains` on a small snippet.** Tests may miss blank lines, indentation, or trailing characters; include at least one full-string assertion.
9. **Converting runtime data into a hard-coded text block.** When data comes from a file/API/database, keep the runtime loading path.
10. **Misusing `stripIndent()` or `.trim()` in assertions.** These methods alter data; tests must express the normalization policy rather than masking bugs.
11. **Believing text blocks automatically prevent SQL injection/HTML injection.** They are just string syntax; output safety depends on consumer binding/escaping APIs.
12. **Following outdated instructions about preview flags.** Text blocks have been a standard feature since Java 15; on Java 17+, `--enable-preview` is not needed to compile this exercise.

## 9. Exercise Completion Checklist

- [ ] Documented the expected content explicitly, including blank lines, spaces, and trailing LF.
- [ ] Text blocks open/close validly; source file is saved with UTF-8 encoding.
- [ ] SQL/JSON migrations preserve data and required escapes.
- [ ] Tests detect mismatches in `\n`, `\r\n`, backslashes, and trailing spaces.
- [ ] Tests cover relative indentation and a case without a trailing LF.
- [ ] Tests do not use `trim` or improper normalization to ignore differences.
- [ ] Ran `javac`/`java` with JDK 17+ and observed successful output.
- [ ] If using JUnit, the test task enables JUnit Platform and declares the appropriate dependency.
- [ ] Verified the downstream parser or consumer API if integration is required.
- [ ] After migration, redundant original code is removed from application code while baseline fixtures/assertions remain in tests.

## 10. Official References

- [OpenJDK JEP 378 — Text Blocks (finalized in Java 15)](https://openjdk.org/jeps/378).
- [Oracle Java SE 25 — Text Blocks: syntax, incidental whitespace, escapes, line endings](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html).
- [Oracle — Programmer's Guide to Text Blocks: practices and formatting notes](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html).
- [Java Language Specification 25, Text Block literals section](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6).
- [Java SE 25 API: `String` (`formatted`, `stripIndent`, `translateEscapes`)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html).

**Key takeaway upon completion:** text blocks make multi-line data in Java more readable, but migration is only safe when the **actual content is tested**. Treat newlines, whitespace, quotes, and backslashes as data to be preserved, and verify them with runnable assertions.
