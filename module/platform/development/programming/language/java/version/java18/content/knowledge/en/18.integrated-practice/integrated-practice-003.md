# Writing Snippets for Success and Exception API Examples and Verifying Them via Compilation and Tests

## 1. Exercise Objective

API documentation often includes sample code, yet not every sample is compiled or executed. When method names, parameter types, visibility, or exception types change, examples in Javadoc can go stale without the team noticing.

**JEP 413 — Code Snippets in Java API Documentation**, available since Java 18, introduces the `{@snippet}` tag. A snippet can live inside a Javadoc comment or be pulled from an **external source file**. The latter is especially valuable: example source can be checked by `javac` and executed by JUnit while the Standard Doclet extracts that exact code for display. This remains the recommended approach on modern JDKs.

This exercise builds an API that reads a greeting from a UTF-8 file and documents three behaviors:

1. **Success:** reads a Vietnamese greeting containing an emoji and preserves the newline.
2. **Business-rule error:** rejects a whitespace-only file with `IllegalArgumentException`.
3. **Encoding error:** rejects malformed UTF-8 bytes with `IOException`.

It then verifies them independently via **compilation**, **JUnit**, and **Javadoc**. Simply checking nicely rendered HTML is not enough: the Standard Doclet **does not compile or run snippets**.

## 2. One Code Source, Three Types of Evidence

```text
             src/main/java/Utf8Greeting.java
                         |
                     API called
                         v
        src/test/java/Utf8GreetingExamplesTest.java
                         |
                +--------+---------+
                |                  |
          javac + JUnit      marker @start/@end
                |                  |
                v                  v
           Test report       javadoc --snippet-path
                                   |
                                   v
                             HTML API docs
```

| Verification Type | Tool | What Is Guaranteed |
| --- | --- | --- |
| Syntactically and type-valid code | Java compiler | Imports, method signatures, and API call sites are valid |
| Success and failure behavior | JUnit 5 | Tests actually run, and assertions on results/exceptions pass |
| Reference and rendering | Javadoc Standard Doclet | File exists, region matches, and HTML contains the expected snippet |
| Content review | Reviewer or targeted HTML check | Snippet has sufficient context and does not misrepresent the contract |

Passing tests do **not** prove the Javadoc tag selected the right region. A passing Javadoc build does **not** prove the exception in the snippet was actually thrown. The pipeline must execute all three gates.

## 3. Defining the API Contract Before Writing Examples

Target API:

```java
public static String readGreeting(Path file) throws IOException
```

Contract:

- Read **the entire file content** as UTF-8.
- Do not guess encoding from the filename or terminal display.
- Preserve Unicode characters and line terminators; do not `strip()` the returned text.
- If the entire content is whitespace, throw `IllegalArgumentException`.
- If malformed/unmappable bytes or file I/O errors occur, throw `IOException`.
- If `file` is `null`, throw `NullPointerException`.
- Reading the entire file into a `String` is appropriate only when the file fits in memory.

| Input | Scenario | Outcome |
| --- | --- | --- |
| `"Xin chào 🌍\n"` written as UTF-8 | Valid | Returns the exact string |
| `" \t\n"` as UTF-8 | Invalid business data | `IllegalArgumentException` |
| Two bytes `C3 28` | Malformed UTF-8 | `IOException` |

The failure cases do not belong to the same category: **business validation** runs after decoding succeeds; **encoding errors** occur during byte-to-character conversion.

## 4. Project Structure

Illustrative layout following Maven conventions:

```text
utf8-snippet-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   └── java/com/example/docs/
│   │       └── Utf8Greeting.java
│   └── test/
│       └── java/com/example/docs/
│           └── Utf8GreetingExamplesTest.java
└── target/
    ├── classes/
    ├── test-classes/
    ├── surefire-reports/
    └── site/apidocs/
```

`Utf8GreetingExamplesTest.java` is a compilable, runnable JUnit class. At the same time, three code regions inside this file are extracted into Javadoc. Do not create a separate snippet file containing a copy of the tests: two copies can drift apart when the API changes.

JUnit 5 is an external dependency outside Java SE; Maven or Gradle must be configured to compile test sources and run JUnit Jupiter on the JUnit Platform. Naming the class with a `Test` suffix also aligns with standard Maven Surefire discovery rules.

## 5. Implementing the API and Referencing Three Snippets in Javadoc

Create `src/main/java/com/example/docs/Utf8Greeting.java`:

```java
package com.example.docs;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

/**
 * Reads a nonblank greeting from a UTF-8 text file.
 *
 * <p>Line terminators are preserved; no charset guessing
 * or automatic BOM removal is performed.
 */
public final class Utf8Greeting {
    private Utf8Greeting() {
    }

    /**
     * Reads a greeting from a UTF-8 file.
     *
     * <p>Successful invocation:
     * {@snippet file="com/example/docs/Utf8GreetingExamplesTest.java"
     *           region="success"}
     *
     * <p>Blank content is rejected:
     * {@snippet file="com/example/docs/Utf8GreetingExamplesTest.java"
     *           region="blank-input"}
     *
     * <p>Malformed UTF-8 is reported as an I/O failure:
     * {@snippet file="com/example/docs/Utf8GreetingExamplesTest.java"
     *           region="malformed-utf8"}
     *
     * @param file the UTF-8 file to read
     * @return the exact decoded text, including line terminators
     * @throws IOException if the file cannot be read or contains
     *         malformed or unmappable byte sequences
     * @throws IllegalArgumentException if the content is blank
     * @throws NullPointerException if file is null
     */
    public static String readGreeting(Path file) throws IOException {
        Objects.requireNonNull(file, "file");

        String text = Files.readString(file, StandardCharsets.UTF_8);

        if (text.isBlank()) {
            throw new IllegalArgumentException(
                    "Greeting must contain non-whitespace text");
        }

        return text;
    }
}
```

Key design decisions:

- `Files.readString(file, StandardCharsets.UTF_8)` does not rely on `Charset.defaultCharset()`.
- `Files.readString` is specified to throw `IOException` on malformed/unmappable bytes.
- `String.isBlank()`, introduced in Java 11, remains available on modern JDKs.
- Line breaks are preserved because the published contract keeps exact content.
- `IOException` is not caught to silently try another charset.
- The three `@throws` tags match the three distinct failure paths in the implementation.
- All three `{@snippet}` tags point to **the same test source file**.

JEP 400 made UTF-8 the standard default charset starting in Java 18, but the code still selects UTF-8 explicitly because it is the payload format, not an accident of the runtime environment.

## 6. Writing External Snippets Inside an Executable Test Source

Create `src/test/java/com/example/docs/Utf8GreetingExamplesTest.java`:

```java
package com.example.docs;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Utf8GreetingExamplesTest {

    @Test
    void readsValidUtf8Greeting(@TempDir Path tempDir) throws IOException {
        // @start region=success
        Path file = tempDir.resolve("greeting.txt");
        String expected = "Xin chào 🌍\n";
        Files.writeString(file, expected, StandardCharsets.UTF_8);

        String actual = Utf8Greeting.readGreeting(file);
        assertEquals(expected, actual);
        // @end region=success
    }

    @Test
    void rejectsBlankGreeting(@TempDir Path tempDir) throws IOException {
        // @start region=blank-input
        Path file = tempDir.resolve("blank.txt");
        Files.writeString(file, " \t\n", StandardCharsets.UTF_8);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> Utf8Greeting.readGreeting(file));

        assertEquals(
                "Greeting must contain non-whitespace text",
                error.getMessage());
        // @end region=blank-input
    }

    @Test
    void rejectsMalformedUtf8(@TempDir Path tempDir) throws IOException {
        // @start region=malformed-utf8
        Path file = tempDir.resolve("malformed.txt");
        Files.write(file, new byte[] {(byte) 0xC3, 0x28});

        assertThrows(
                IOException.class,
                () -> Utf8Greeting.readGreeting(file));
        // @end region=malformed-utf8
    }
}
```

How this differs from presentation-only code:

- The source has full `package`, imports, class, and methods, so the compiler can validate it.
- `@Test` and `@TempDir` are real JUnit 5 APIs; files are created in an isolated test directory rather than personal machine paths.
- `Files.writeString(... UTF_8)` creates a valid file in the declared charset.
- Bytes `C3 28` are known malformed UTF-8 data, rather than a string "guessed" to be wrong from visual rendering.
- `assertThrows` actually invokes the API. If the API fails to throw the expected exception type, the test fails.

Using **the test class itself as the external snippet source** binds the code displayed in the documentation directly to the code that executes.

## 7. How Javadoc Locates Named Regions

In `Utf8Greeting.java`:

```java
{@snippet file="com/example/docs/Utf8GreetingExamplesTest.java"
          region="success"}
```

In `Utf8GreetingExamplesTest.java`:

```java
// @start region=success
Path file = tempDir.resolve("greeting.txt");
String expected = "Xin chào 🌍\n";
Files.writeString(file, expected, StandardCharsets.UTF_8);

String actual = Utf8Greeting.readGreeting(file);
assertEquals(expected, actual);
// @end region=success
```

Here `@start` and `@end` reside inside Java line comments; they are **snippet markup**, not Java annotations. The compiler ignores these comments, while the Standard Doclet uses them to extract the code region.

| Region | Test Method | Purpose |
| --- | --- | --- |
| `success` | `readsValidUtf8Greeting` | Success path |
| `blank-input` | `rejectsBlankGreeting` | Validation error |
| `malformed-utf8` | `rejectsMalformedUtf8` | Decode/I/O error |

Name regions after behaviors, not line numbers. If you rename a region, update both the Javadoc tag and the marker in the test source. Updating only one side causes docs builds to fail with a missing-region error.

Regions can be extracted independently from a single file. Never let a missing marker cause a region to bleed into another method or include unbounded lines.

## 8. Why Do Snippets Need Compilation Context?

The `success` region uses the variable `tempDir` without declaring it inside the region. It still **compiles cleanly in the test file** because the variable is the `@TempDir Path tempDir` parameter of the enclosing method.

When displaying the snippet in documentation, note clearly that:

- `tempDir` is a `Path` injected by JUnit.
- `assertEquals` and `assertThrows` belong to JUnit 5.
- The example targets API testing, not standalone execution outside a test framework.

If your documentation targets readers who do not use JUnit, write a complete `main` class or self-contained example method and extract that region instead. Never claim a context-dependent fragment can be copy-pasted verbatim into any project.

This exercise intentionally selects JUnit fragments to provide **direct test evidence** for both success and exception paths.

## 9. Inline, External, and Hybrid Snippets

Since Java 18, the Standard Doclet supports several ways of supplying snippet content:

| Mode | Advantage | Things to Watch |
| --- | --- | --- |
| Inline | Compact; code lives right inside the comment | Not automatically compiled/tested; must be extracted with context |
| External | Backed by a real source file; easy to run compiler/JUnit | Requires valid paths and named regions |
| Hybrid | Has both inline and external copies for cross-checking | Both parts after processing must match |

Short inline example:

```java
{@snippet lang="java" :
String text = "hello";
String upper = text.toUpperCase(java.util.Locale.ROOT);
}
```

Inline snippets fit short, self-explanatory code. However, because they sit inside a Javadoc comment, inline snippets cannot contain the comment-closing delimiter, `{` and `}` braces must balance, and Unicode escapes in source are processed very early by Java.

For this exercise, exceptions must be triggered by real inputs and verified by a test runner, so **external snippets** are preferable.

## 10. Compiling Code and Verifying Source Charset

The example uses Vietnamese string literals and emoji. Ensure the source files are saved in UTF-8 and specify the encoding explicitly during compilation:

```bash
javac --release 18 -encoding UTF-8 \
  -d target/classes \
  src/main/java/com/example/docs/Utf8Greeting.java
```

Where:

- `--release 18` checks API and language-level compatibility with Java 18.
- `-encoding UTF-8` applies to **Java source files**, not runtime data files.
- `-d` specifies the output directory for generated `.class` files.

This command compiles the **main source**. It does not verify that the test class containing the snippets compiles. Test sources depend on JUnit and thus require the classpath and test runner configured by your build tool.

For a Maven project configured with JUnit Jupiter and Surefire:

```bash
mvn test
```

For Gradle with `useJUnitPlatform()`:

```bash
./gradlew test --tests "com.example.docs.Utf8GreetingExamplesTest"
```

These two commands correspond to different build tools; do not run both if the project uses only one.

## 11. Checking Real Test Results, Not Just BUILD SUCCESS

Expected results in the test report:

```text
Utf8GreetingExamplesTest
  readsValidUtf8Greeting        PASS
  rejectsBlankGreeting         PASS
  rejectsMalformedUtf8         PASS
```

A build can turn green even if tests were skipped or the runner failed to discover them. Always verify the executed test count rather than looking only at the final line in the terminal.

The three tests prove three contracts:

1. Success: returned string equals the expected string, including the newline.
2. Blank input: `isBlank()` leads to `IllegalArgumentException` with the expected message.
3. Malformed input: invalid bytes cause `Files.readString(... UTF_8)` to throw `IOException`.

If an exception test merely uses `try/catch` and ignores missing throws, it can pass even when the API throws nothing. Use `assertThrows` so the test fails in that scenario.

## 12. Generating Javadoc with `--snippet-path`

Javadoc must locate the test source even though documentation is generated for classes under `src/main/java`.

Example command for POSIX shells:

```bash
javadoc \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  --snippet-path src/test/java \
  -sourcepath src/main/java \
  -d target/site/apidocs \
  com.example.docs
```

Options:

| Option | Meaning |
| --- | --- |
| `-encoding UTF-8` | Reads Java sources as UTF-8 |
| `-docencoding UTF-8` | Writes HTML as UTF-8 |
| `--snippet-path src/test/java` | Root directory for locating external snippet files |
| `-sourcepath src/main/java` | Source tree containing classes to document |
| `-d target/site/apidocs` | Destination directory for HTML |
| `com.example.docs` | Package to document |

The path in `file="com/example/docs/Utf8GreetingExamplesTest.java"` is **relative** to the `src/test/java` root.

If using PowerShell, pass all arguments on a single line, or configure them via Maven/Gradle Javadoc tasks instead of POSIX line continuations.

### 12.1. Enabling Stricter Documentation Checks

```bash
javadoc -Werror -Xdoclint:all \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  --snippet-path src/test/java \
  -sourcepath src/main/java \
  -d target/site/apidocs \
  com.example.docs
```

`-Werror` turns warnings into errors; `-Xdoclint:all` broadens documentation checks. They help catch broken comments, tags, or references, yet **still do not execute JUnit**.

## 13. Verifying HTML After the Javadoc Build

After generation, open the `Utf8Greeting` page and verify:

- All three snippets (`success`, `blank-input`, `malformed-utf8`) are present.
- `Files.writeString(... UTF_8)` and `assertEquals` appear in the success example.
- `assertThrows(IllegalArgumentException.class, ...)` appears in the blank-input example.
- Fixture bytes `C3 28` and `assertThrows(IOException.class, ...)` appear in the malformed example.
- `@start`/`@end` markup is not displayed as executable code.
- Vietnamese Unicode characters and emoji show no mojibake.
- There are no file-path errors, mismatched region names, or invalid comments.
- `@throws` clauses in Javadoc accurately match the code's exceptions.

Do not compare entire HTML files byte-for-byte across JDK versions. The Standard Doclet can change CSS or markup structure while snippet contents remain accurate. If writing automated HTML checks, verify meaningful content and regions rather than brittle full-page snapshots.

## 14. Distinguishing Business Errors from Encoding Errors

Both are failure examples, yet their diagnosis differs significantly:

```text
readGreeting(file)
       |
       v
Files.readString(file, UTF_8)
       |
       +-- Malformed bytes --------> IOException
       |
       +-- Decode succeeded
                 |
                 v
             text.isBlank()
                 |
          +------+------+
          |             |
         true          false
          |             |
          v             v
IllegalArgumentException   return text
```

`" \t\n"` is valid UTF-8, so switching charsets will not satisfy the business rule. Conversely, `C3 28` is invalid UTF-8, so you must not silently replace invalid bytes or try Latin-1 just to keep a test green.

`assertThrows(IOException.class, ...)` accepts subtypes of `IOException`, matching the `Files` API contract. Use `assertThrowsExactly` only when a library explicitly guarantees an exact exception class.

## 15. Adding an Independent Byte Fixture to Verify Encoding

The success test in Section 6 is an integration test: the producer uses `Files.writeString(... UTF_8)` and the consumer uses `readGreeting`. When you also need to verify exact byte representations, use a known byte fixture rather than only round-tripping with the same charset.

Example for `Café\n`:

```java
@Test
void readsKnownUtf8Bytes(@TempDir Path tempDir) throws IOException {
    Path file = tempDir.resolve("known-utf8.txt");
    byte[] fixture = {
            0x43, 0x61, 0x66, (byte) 0xC3, (byte) 0xA9, 0x0A
    };
    Files.write(file, fixture);

    assertEquals("Café\n", Utf8Greeting.readGreeting(file));
}
```

This is an extension example; add it **inside the test class** using the imports from Section 6 to run it. The goal is to confirm UTF-8 input against an independent byte fixture.

Do not use terminal screenshots as encoding evidence; assert Unicode strings or bytes in tests.

## 16. Testing Additional Edge Cases

Alongside the three snippets chosen for documentation, the test suite can include:

```java
@Test
void rejectsNullPath() {
    assertThrows(
            NullPointerException.class,
            () -> Utf8Greeting.readGreeting(null));
}

@Test
void reportsMissingFile(@TempDir Path tempDir) {
    Path missing = tempDir.resolve("not-created.txt");

    assertThrows(
            IOException.class,
            () -> Utf8Greeting.readGreeting(missing));
}
```

`null` is a caller argument error; a missing file is a filesystem error; malformed bytes are a decode error; a blank string is a business error. They should not be collapsed into a single generic error if the API needs to let callers handle each appropriately.

If learners add these two tests, place them inside the test class with the proper JUnit imports rather than pasting loose fragments outside the class.

## 17. Keeping Snippets Faithful When Using Presentation Markup

JEP 413 also provides markup tags like `@highlight`, `@replace`, and `@link` to improve readability. However, a highlighted or text-replaced example in HTML does not necessarily match the executed code verbatim.

Risks include:

- Renaming a method only in rendered markup without updating the test source.
- Hiding critical setup lines so an exception appears to lack a cause.
- Replacing a failing literal with an untested literal.
- Rendering examples that reference variables or types absent from real code.

If a presented snippet differs from tested behavior, write a test for that exact snippet. Never use presentation markup to mask drift between the API and documentation.

## 18. Designing a CI Pipeline with All Three Gates

```text
CHECKOUT
   |
   v
COMPILE main + test
   |  fail -> stop
   v
RUN JUnit
   |  fail / 0 tests -> stop
   v
GENERATE Javadoc --snippet-path
   |  fail -> stop
   v
REVIEW HTML / publish docs artifact
```

With a Maven project configured for JUnit 5:

```bash
mvn -q test

javadoc -Werror -Xdoclint:all \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  --snippet-path src/test/java \
  -sourcepath src/main/java \
  -d target/site/apidocs \
  com.example.docs
```

In real CI, you can configure the Maven Javadoc Plugin or Gradle Javadoc task to manage options. What matters is the order and **exit codes** of the steps, not which specific build tool is used.

Verify that the test report shows at least the three success/error tests, the Javadoc build reports no missing regions, and the HTML contains the right examples.

## 19. Troubleshooting Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Javadoc passes, snippet code does not compile | Doclet does not compile examples | Compile test sources separately |
| Build succeeds with 0 tests | Misconfigured JUnit engine/discovery | Check runner config and `*Test` class naming |
| Javadoc cannot find file | Wrong `--snippet-path` or file path | Check root directory and package path |
| Region not found | Wrong region name or missing `@start` | Check markers and tags |
| Exception test passes when API throws nothing | `try/catch` without assertion | Use `assertThrows` |
| Tests fail on CI due to paths | Hard-coded file paths | Use `@TempDir` |
| Garbled Unicode in terminal | Output charset/font mismatch | Assert Unicode/bytes in tests |
| Javadoc displays stale code | Duplicate snippet copy or build cache | Extract directly from current test source |
| Test fails with another subtype | Asserted a narrower exception than the contract | Stick to `IOException` if that is the contract |

## 20. Final Pre-Merge Checklist

- [ ] API defines clear success, validation error, and I/O error contracts.
- [ ] `StandardCharsets.UTF_8` is passed explicitly.
- [ ] Java API source has appropriate Javadoc and `@throws` tags.
- [ ] Test source has complete imports, class, and `@Test` methods.
- [ ] Regions `success`, `blank-input`, and `malformed-utf8` reside in real executable code.
- [ ] Javadoc tags and `@start`/`@end` markers match.
- [ ] Success test asserts Unicode content and newline.
- [ ] Validation test uses `assertThrows(IllegalArgumentException.class, ...)`.
- [ ] Encoding test uses malformed bytes and `assertThrows(IOException.class, ...)`.
- [ ] Test runner executes tests and does not report 0 tests.
- [ ] Main and test sources compile on the target JDK.
- [ ] Javadoc runs with JDK 18+ and `--snippet-path`.
- [ ] Generated HTML has been reviewed for all three snippets.
- [ ] Two independent copies of example code are not maintained.
- [ ] CI fails on compilation, JUnit, or Javadoc errors.

## 21. Common Misconceptions

- **"`{@snippet}` compiles and runs code automatically."** False. The Standard Doclet renders documentation; it does not execute code.
- **"A passing Javadoc build proves exception paths are right."** False. You need tests that supply error-inducing inputs.
- **"Passing tests guarantee HTML extracts the right region."** False. Javadoc can still point to the wrong file or region.
- **"A `throw` statement in an example tests the API's exception."** False. The exception must originate from the API processing input.
- **"`assertThrows` accepts only the exact class, not subtypes."** False. It accepts matching subtypes.
- **"Blank content and malformed UTF-8 are the same error."** False. One is a validation error, the other a decoding error.
- **"Having `@Test` guarantees the runner executes it."** False. JUnit Platform must be configured and the report checked.
- **"Since Java 18 you can omit all charset arguments."** False. Payload encoding is part of the contract, not the JVM default.
- **"If an example renders nicely, you can skip compilation."** False. Examples may contain nonexistent imports or signatures.
- **"Inline snippets are always better than external ones."** Incorrect; external snippets have major advantages when runtime testing is required.

## 22. References

- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet tag introduced in Java 18.
- [Programmer's Guide to Snippets — JDK 18](https://docs.oracle.com/en/java/javase/18/code-snippet/index.html): inline/external snippets, named regions, and testing outside the doclet.
- [Javadoc Documentation Comment Specification — JDK 18](https://docs.oracle.com/en/java/javase/18/docs/specs/javadoc/doc-comment-spec.html): tag and markup syntax.
- [Snippets — JDK 26](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): guidance for modern JDKs.
- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, and decoding errors.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): `@Test`, `@TempDir`, `assertThrows`, and running tests.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): explains the default charset change starting in Java 18.
