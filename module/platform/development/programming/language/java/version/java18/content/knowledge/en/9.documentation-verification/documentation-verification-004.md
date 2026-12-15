# Running Examples as Tests to Verify Results, Exceptions, and Closed Resources

## 1. A Runnable Example Is Only the Starting Point

When writing API documentation, an example may **compile cleanly** yet still return the wrong result, ignore exceptions that should be checked, or forget to close resources. Therefore, after using `javac` to check syntax and types, you need to **execute the example as a test**, with pass/fail conditions that can be determined automatically.

In the **JAVA_VERSION_JAVA18** module, the **Documentation Verification** section applies this mindset to the Javadoc **`{@snippet}`** tag introduced in Java 18 (JEP 413) and still useful on modern JDKs. An **external snippet** can reside in a complete Java class, have a region extracted by Javadoc into HTML, and simultaneously be run to verify the API contract.

Distinguishing three verification layers:

| Step | Verifies | Limitation |
| --- | --- | --- |
| `javac` | Example file has valid syntax, imports, types, and API calls. | Does not know actual runtime values or whether resources are closed. |
| `java` / unit tests | Return values, exceptions, resource state, and observable side effects. | Only verifies the cases explicitly written into tests. |
| `javadoc` | Snippet tags, files, regions, markup, and generated HTML documentation. | Standard Doclet does not compile or run snippets. |

**Learning objectives:** After this lesson, you will be able to write examples that automatically fail on wrong results; assert exact exception types and meaningful messages; prove `close()` is called on both normal and error paths; understand suppressed exceptions via `getSuppressed()`; and integrate these checks into CI.

The examples use only long-supported Java APIs: `Reader`, `BufferedReader`, `IOException`, `StringReader`, `AutoCloseable`, and `try-with-resources`. They require no external testing libraries or preview features.

## 2. The API Contract to Verify

We will build a function that reads the **first line** of a `Reader`. To make resource ownership explicit, the method is named `firstLineAndClose`, and its contract states that **the method takes responsibility for closing the passed-in Reader**.

Behaviors that must be tested:

1. Data present: returns the first line without line-ending characters.
2. No data: returns `null`, matching `BufferedReader.readLine()`'s contract on immediate EOF.
3. On read failure: throws `IOException` to the caller.
4. On completion or when an exception occurs while reading: `close()` on the source is called.
5. If both reading and closing fail: the read error remains the primary exception, and the close error is recorded in **suppressed exceptions**.

Note: Some APIs **do not own** a `Reader` passed by the caller and must not close it themselves. In this lesson, closing is an **explicit public commitment of this sample API**; callers must understand the source can no longer be used after calling the method.

## 3. Organizing an External Snippet into a Self-Contained Test Class

Directory tree relative to `demo/`:

```text
demo/
└── src/
    └── main/
        └── java/
            └── example/
                └── docs/
                    ├── LinePreview.java
                    └── snippet-files/
                        └── LinePreviewExample.java
```

The `snippet-files` directory is where the Standard Doclet looks for external snippets of that package. This name **is not part of the Java package**: both files declare `package example.docs;`.

### 3.1. API — `LinePreview.java`

Create `src/main/java/example/docs/LinePreview.java`:

```java
package example.docs;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.util.Objects;

/**
 * Reads a portion of text content.
 */
public final class LinePreview {
    private LinePreview() {
    }

    /**
     * Reads the first line and closes the supplied Reader, even if reading fails.
     *
     * <p>Verify result and resource closing:</p>
     * {@snippet class=LinePreviewExample region=success}
     *
     * <p>Verify read exception and resource closing:</p>
     * {@snippet class=LinePreviewExample region=readFailure}
     *
     * <p>Verify exceptions when both reading and closing fail:</p>
     * {@snippet class=LinePreviewExample region=suppressed}
     *
     * @param source character source; ownership transfers to this method
     * @return the first line, or null if there are no lines
     * @throws NullPointerException if source is null
     * @throws IOException if reading or closing the source fails
     */
    public static String firstLineAndClose(Reader source) throws IOException {
        Objects.requireNonNull(source, "source");
        try (BufferedReader reader = new BufferedReader(source)) {
            return reader.readLine();
        }
    }
}
```

Meaning of the implementation:

- `Objects.requireNonNull` rejects a `null` source **before** creating any resource. In this case there is no valid object to close.
- `new BufferedReader(source)` wraps `Reader` to read line by line.
- `try (BufferedReader reader = ...)` manages `BufferedReader`; on exiting the `try` block, Java automatically calls `reader.close()`. Closing `BufferedReader` also closes the underlying `Reader`.
- Whether `readLine()` returns normally or throws `IOException`, exiting through `try-with-resources` executes the close step.

`try-with-resources` has been a stable Java mechanism across many releases and remains the recommended way to manage `AutoCloseable` objects. This lesson combines it with Java 18 external snippets to build verified documentation.

### 3.2. Example Class — `LinePreviewExample.java`

Create `src/main/java/example/docs/snippet-files/LinePreviewExample.java`:

```java
package example.docs;

import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.util.Objects;

/**
 * Example that can be compiled and run as a small test.
 */
public final class LinePreviewExample {
    private LinePreviewExample() {
    }

    public static void main(String[] args) throws IOException {
        // @start region=success
        ObservedReader input = new ObservedReader("dòng một\n dòng hai");
        String first = LinePreview.firstLineAndClose(input);
        check(Objects.equals("dòng một", first), "Wrong first line: " + first);
        check(input.closed, "Reader not closed on success");
        // @end region=success

        // @start region=empty
        ObservedReader empty = new ObservedReader("");
        String missing = LinePreview.firstLineAndClose(empty);
        check(missing == null, "Empty input should return null");
        check(empty.closed, "Empty reader not closed");
        // @end region=empty

        // @start region=readFailure
        FailingReader broken = new FailingReader(false);
        IOException readError = expectIOException(broken);
        check("read failed".equals(readError.getMessage()),
                "Unexpected read failure");
        check(broken.closed, "Reader not closed after read failure");
        // @end region=readFailure

        // @start region=suppressed
        FailingReader bothFail = new FailingReader(true);
        IOException mainError = expectIOException(bothFail);
        check("read failed".equals(mainError.getMessage()),
                "Read error should remain primary");
        Throwable[] suppressed = mainError.getSuppressed();
        check(suppressed.length == 1, "Expected one suppressed error");
        check("close failed".equals(suppressed[0].getMessage()),
                "Unexpected suppressed close error");
        check(bothFail.closed, "close() was not called");
        // @end region=suppressed

        System.out.println("PASS: value, EOF, read error, resource close");
    }

    private static IOException expectIOException(Reader source) {
        try {
            LinePreview.firstLineAndClose(source);
            throw new AssertionError("Expected IOException");
        } catch (IOException expected) {
            return expected;
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static final class ObservedReader extends Reader {
        private final StringReader delegate;
        private boolean closed;

        private ObservedReader(String content) {
            delegate = new StringReader(content);
        }

        @Override
        public int read(char[] buffer, int offset, int length)
                throws IOException {
            return delegate.read(buffer, offset, length);
        }

        @Override
        public void close() {
            closed = true;
            delegate.close();
        }
    }

    private static final class FailingReader extends Reader {
        private final boolean failOnClose;
        private boolean closed;

        private FailingReader(boolean failOnClose) {
            this.failOnClose = failOnClose;
        }

        @Override
        public int read(char[] buffer, int offset, int length)
                throws IOException {
            throw new IOException("read failed");
        }

        @Override
        public void close() throws IOException {
            closed = true;
            if (failOnClose) {
                throw new IOException("close failed");
            }
        }
    }
}
```

This is **a complete Java file**. `ObservedReader` and `FailingReader` support testing; they sit outside the regions extracted into documentation. These are examples of **test doubles**: objects with controllable behavior used to verify that the API calls `close()` and responds to errors as promised.

In Javadoc, a region like `success` contains only a few statements. That snippet does not compile standalone because it relies on the helper classes; **the entire `LinePreviewExample.java` file is the unit that gets compiled and executed**. That is why external snippets should be used for examples that require verification.

## 4. Verifying Return Values: Don't Just Print to the Screen

In the `success` region, the API call produces the first line. The check:

```java
check(Objects.equals("dòng một", first), "Wrong first line: " + first);
```

turns a verbal requirement into a machine-verifiable condition. If the value differs from expectation, `check` throws `AssertionError` and the process fails.

The `empty` region checks the EOF contract:

```java
ObservedReader empty = new ObservedReader("");
String missing = LinePreview.firstLineAndClose(empty);
check(missing == null, "Empty input should return null");
check(empty.closed, "Empty reader not closed");
```

These two examples verify different things: one with data present and one hitting EOF immediately. Never check only a single normal input and assume the API is right for all cases.

### Why Use `AssertionError` Instead of the `assert` Keyword?

Java supports:

```java
assert "dòng một".equals(first);
```

However, **assertions written with the `assert` keyword are disabled by default** unless executed with `java -ea` (or an equivalent configuration). If you use `assert` in an example and run `java` normally, the program can print `PASS` even when the condition is false.

Therefore, self-contained examples in this lesson use `if` + `throw new AssertionError` so conditions are **always checked**. In projects using JUnit or another testing framework, you can replace this with `assertEquals`/`assertTrue` from the framework; those checks are executed by the test runner rather than relying on the `-ea` flag.

## 5. Verifying Exceptions Accurately, Avoiding "False-Pass" Tests

Beyond checking that "an error occurred," we must verify:

- **Exception type:** expect `IOException` when the source fails to read.
- **Control path:** if no exception is thrown, the test must fail.
- **Relevant details:** in this example we can match `"read failed"` generated deliberately by our test double; for real APIs, prefer checking types, error codes, or stable properties rather than depending on OS-specific message strings.
- **Resources:** after an error occurs, closing must still happen.

Helper method:

```java
private static IOException expectIOException(Reader source) {
    try {
        LinePreview.firstLineAndClose(source);
        throw new AssertionError("Expected IOException");
    } catch (IOException expected) {
        return expected;
    }
}
```

If the call **does not throw an exception**, the helper itself throws `AssertionError`. It catches only `IOException`, so it will not accidentally treat an unrelated error like `NullPointerException` or `AssertionError` as a pass.

An **error-prone pattern** is:

```java
try {
    someOperation();
} catch (Exception ignored) {
    // Any error is treated as a pass.
}
```

This snippet can finish without verifying that an exception **was actually thrown**, or it might catch an unrelated exception. Always include a failure branch when the expected exception does not occur, and catch the exact expected type.

### Exception Contracts May Require Multiple Cases

For `firstLineAndClose`, passing `null` must trigger `NullPointerException`. This is a distinct case: `Objects.requireNonNull` runs before creating `BufferedReader`, so **there is no actual Reader to close**. You can add a test:

```java
try {
    LinePreview.firstLineAndClose(null);
    throw new AssertionError("Expected NullPointerException");
} catch (NullPointerException expected) {
    // Verified the expected exception type.
}
```

If a contract has different input conditions, test each condition explicitly rather than using a single broad `catch (Exception)`.

## 6. Verifying Resources Are Closed on Both Paths

`ObservedReader` wraps `StringReader` and sets `closed = true` when `close()` is called. For the normal path:

```java
ObservedReader input = new ObservedReader("dòng một\n dòng hai");
String first = LinePreview.firstLineAndClose(input);
check(Objects.equals("dòng một", first), "Wrong first line: " + first);
check(input.closed, "Reader not closed on success");
```

For the read-failure path, `FailingReader.read()` intentionally throws `IOException`. Immediately after catching the exception, check:

```java
FailingReader broken = new FailingReader(false);
IOException readError = expectIOException(broken);
check("read failed".equals(readError.getMessage()),
        "Unexpected read failure");
check(broken.closed, "Reader not closed after read failure");
```

These two checks guard the two branches commonly missed in I/O handling: **normal return** and **error exit**.

**Important limitation to understand:** checking the `closed` flag proves that `close()` on the test object **was invoked**. It does not by itself prove that the operating system released a real file descriptor or network connection. To verify integration with real files, sockets, or databases, use real resources and appropriate observation mechanisms; OS release semantics can vary.

In addition, do not hold onto a `Reader` passed into an API whose contract **transfers ownership** and try to reuse it afterward. If an API should not own a caller-supplied resource, design it differently: for example, let the caller retain close responsibility or accept a `Path` and open/close the file internally. Ownership must be clearly documented in Javadoc.

## 7. When Both Reading and Closing Fail: `getSuppressed()`

`try-with-resources` specifies that if the `try` body throws an exception while reading and `close()` also throws an exception afterward, **the read error remains the primary exception**; the close exception is attached via `Throwable.getSuppressed()`.

In the `suppressed` region:

```java
FailingReader bothFail = new FailingReader(true);
IOException mainError = expectIOException(bothFail);
check("read failed".equals(mainError.getMessage()),
        "Read error should remain primary");
Throwable[] suppressed = mainError.getSuppressed();
check(suppressed.length == 1, "Expected one suppressed error");
check("close failed".equals(suppressed[0].getMessage()),
        "Unexpected suppressed close error");
check(bothFail.closed, "close() was not called");
```

Expected sequence of events:

```text
read()  -> throws IOException("read failed")
close() -> sets closed = true
close() -> throws IOException("close failed")
method  -> throws primary IOException("read failed")
primary.getSuppressed()[0] -> IOException("close failed")
```

| Scenario | Exception received by caller | Close state |
| --- | --- | --- |
| Both read and close succeed | None; receives first line or `null`. | `close()` was called. |
| Read fails, close succeeds | Read exception. | `close()` was called. |
| Read succeeds, close fails | Exception from `close()` becomes the primary error. | Close attempted; do not assume release succeeded. |
| Both read and close fail | Read exception is primary, close error is in `getSuppressed()`. | Close attempted; close error should be checked. |

If a `try-with-resources` block owns multiple resources, Java **closes them in reverse order of creation**. In an in-depth test, you can use test doubles that record the invocation order of `close()`. Do not use `finalize()` or force GC to verify resource closing; that is unreliable and inappropriate for modern resource management.

## 8. Running the Example and Treating Exit Code as the Test Result

### 8.1. Compiling with `javac`

From the `demo/` directory, run with **JDK 18 or later**. The commands below use Bash or POSIX shell syntax:

```bash
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/example/docs/LinePreview.java \
  src/main/java/example/docs/snippet-files/LinePreviewExample.java
```

**Both Java files** must be included in the compilation step. Compiling `LinePreview.java` alone cannot tell you whether the runnable snippet file has valid syntax or calls the API properly.

### 8.2. Executing and Verifying

```bash
java -cp build/classes example.docs.LinePreviewExample
```

Expected output when all checks pass:

```text
PASS: value, EOF, read error, resource close
```

Here, the `PASS` line is printed **only after** checking the return value, EOF, exceptions, and resource close state. If any `check` fails, `AssertionError` halts the program and returns a non-zero exit code. Temporarily altering the example behavior so one condition fails is a simple way to verify that the test can genuinely fail.

To run on PowerShell, you can use:

```powershell
New-Item -ItemType Directory -Force -Path build\classes | Out-Null
javac --release 18 -encoding UTF-8 -d build\classes src\main\java\example\docs\LinePreview.java src\main\java\example\docs\snippet-files\LinePreviewExample.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
java -cp build\classes example.docs.LinePreviewExample
if ($LASTEXITCODE -ne 0) { throw "Example test failed" }
```

Do not just look for the string `PASS`: **CI must rely on the exit code** and never run stale class files after compilation fails. In standard Java, an uncaught `AssertionError` terminates the process with failure; however, if code catches and swallows errors or only logs them, CI could mistake a failure for a pass.

### 8.3. Generating Javadoc After Tests Pass

```bash
javadoc -d build/docs \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/example/docs/LinePreview.java
```

Open `build/docs/example/docs/LinePreview.html` and verify that the `success`, `readFailure`, and `suppressed` regions display accurately. `javadoc` only verifies syntax, location, markup, and generated documentation output; it **does not replace** running `LinePreviewExample`.

## 9. Verification Workflow for CI

```mermaid
flowchart TD
    A["Change API or external snippet"] --> B["javac: compile API and example"]
    B --> C{"Compilation succeeded?"}
    C -- "No" --> D["Fix imports, types, or calls"]
    C -- "Yes" --> E["java: verify value, exceptions, close"]
    E --> F{"All checks passed?"}
    F -- "No" --> G["Inspect failure condition, exception type, suppressed"]
    F -- "Yes" --> H["javadoc: generate HTML and verify regions"]
    H --> I{"Documentation valid?"}
    I -- "No" --> J["Fix tags, paths, markers"]
    I -- "Yes" --> K["Review published content"]
    D --> B
    G --> E
    J --> H
```

Example minimal CI script using a POSIX shell:

```bash
set -eu
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/example/docs/LinePreview.java \
  src/main/java/example/docs/snippet-files/LinePreviewExample.java

java -cp build/classes example.docs.LinePreviewExample

javadoc -d build/docs -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/example/docs/LinePreview.java
```

`set -e` stops the script if any command returns a non-zero exit code. In larger projects, `main` can be replaced with a JUnit test suite or another framework, while keeping all three verification layers: **compiling example sources, running behavioral tests, and generating/checking documentation**.

When setting up CI, use the same version of API and examples from the same commit, clean build outputs as supported by the project, preserve error logs, and specify the target JDK with an appropriate `--release` flag. Never infer that valid documentation automatically guarantees example code runs properly.

## 10. Distinguishing Meaningful Checks from Insufficient Ones

| Check approach | Problem | Improvement |
| --- | --- | --- |
| Only printing results with `System.out.println`. | Humans or pipelines must inspect manually; wrong results still exit 0. | Add `check` or test assertions that fail when wrong. |
| Using `assert` without enabling `-ea`. | Assertion expressions might not run at all. | Use a test framework or explicit checks throwing `AssertionError`. |
| Checking only that some exception occurred. | May catch an unrelated error; may pass even when no error occurs. | Catch the exact type and include a failure branch if no exception is thrown. |
| Checking only the return value on successful reads. | Misses resources leaked during error paths. | Use test doubles recording `close()` on both success and failure branches. |
| Checking only that `close()` was invoked. | Does not prove close succeeded without error or OS released the resource. | Check close/suppressed errors and add integration tests when needed. |
| Running only `javadoc` or `javac`. | Does not verify runtime behavior. | Run the example class itself and check the exit code. |

### Practice Questions and Exercises

1. In `LinePreviewExample`, change the expected `"dòng một"` to `"dòng hai"`. Does the code still compile? At runtime, what causes the test to fail?
2. Remove `check(input.closed, ...)` in the `success` region. What critical condition is no longer guarded?
3. Modify `LinePreview.firstLineAndClose` to return the line without using `try-with-resources`. Which tests fail when the source is left unclosed?
4. Change `FailingReader(false)` to `FailingReader(true)` in the read-failure check. Which error remains primary and which appears in `getSuppressed()`?
5. Modify `expectIOException` to catch any `Exception` without throwing if no exception occurs. Why can the test report a false pass?
6. Suppose the API needs to read a real UTF-8 file. State who owns the `Reader` and why a dedicated integration test is needed beyond checking the `closed` flag.

## 11. Official References

- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): origin of the `{@snippet}` tag in Java 18.
- [Oracle Javadoc Guide — Snippets (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): external snippets and testing scope; the Standard Doclet does not automatically compile or run snippets.
- [Java Language Specification, `14.20.3 — Try-with-resources (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3): resource closing order, primary exceptions, and suppressed exceptions.
- [AutoCloseable (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract and resource management with `try-with-resources`.
- [BufferedReader (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): `readLine()` contract and closing the wrapped reader.

**Key Takeaway:** A trustworthy documentation example needs automated failure conditions. Verify **return values**, **exact exceptions**, and **closed resources** on both normal and error paths, while ensuring the example file is compiled and regions render properly in Javadoc.
