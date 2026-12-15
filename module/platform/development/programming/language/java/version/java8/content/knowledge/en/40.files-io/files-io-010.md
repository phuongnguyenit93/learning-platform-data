# Testing Permission Errors, Disappearing Files, and Invalid Content in Java 8+

## 1. Goal: Testing I/O Failure Paths, Not Just Happy Paths

Most Java file-reading examples start with an existing, well-formatted, readable file. In real applications, at least three failure categories must be handled properly:

1. **Permission errors (permission denied):** the application is not permitted to open or read the file due to system permissions, ACLs, filesystem policies, or related causes.
2. **Disappearing / missing files:** the path no longer points to a file when opening begins, or the file/content is altered during processing.
3. **Invalid content:** bytes fail to decode under the charset, or decoded text violates business schema/values.

Good tests must verify **the exact failure type, timing, error reporting, resource closing, and that wrong results are never published**. Simply asserting "some exception was thrown" is insufficient to catch contract bugs.

This lesson belongs to Java 8 **Files and I/O**. We use **`java.nio.file.Files`**, **`Path`**, **`BufferedReader`**, **`IOException`**, and **`UncheckedIOException`**, along with APIs still supported in current Java SE. Runnable programs include a Java 17+ version and a Java 8 compatible version, using temporary fixtures to avoid modifying real files.

**Core principle:** test failures against the *observable contract*; do not depend on exception message strings, guesses from `Files.exists`, or permission-tweaking tricks that behave inconsistently across OSes.

## 2. Distinguishing Four Outcome Types

| Outcome | Example | Failure layer | Handling approach |
| --- | --- | --- | --- |
| Read succeeds | File has 2 valid records | Reader + parser | Return complete values |
| Permission denied | Opening file without permission | Filesystem / open step | Classify as I/O, do not treat as missing file |
| File not found | File deleted before open | Filesystem / open step | Classify as missing, allow retry if business rules specify |
| Invalid bytes | File contains byte sequence invalid for UTF-8 | Charset decoder while reading | Report encoding error, never silently alter content |
| Malformed record | `"rice,zero"` instead of `"rice,2"` | Parser / validation | Report invalid data, specify line if safe |
| Mid-stream read error | I/O failure after reading a few lines | Reader or Stream terminal op | Never publish partial data as a complete result |

**A non-existent file** and **denied access** are two distinct states. Never rely on a single `Files.exists(path)` returning `false` to conclude definitively that a file is absent: this API can return `false` when existence cannot be determined or due to permission issues.

**Invalid content** has two separate layers: bytes that fail decoding, and strings that decode cleanly yet violate business rules. Usually these two failures require different messages, metrics, and handling.

## 3. Currently Applicable Java NIO Exception Types

Types available since Java 7/8 and still supported:

| Type | Inheritance | Meaning |
| --- | --- | --- |
| **IOException** | Checked exception | General I/O error |
| **FileSystemException** | `IOException` | Error associated with one or two paths |
| **AccessDeniedException** | `FileSystemException` | Access denied, typically due to permissions or access checks |
| **NoSuchFileException** | `FileSystemException` | Operation on a path with no file |
| **MalformedInputException** | `CharacterCodingException` → `IOException` | Byte/character sequence invalid for charset |
| **UncheckedIOException** | `RuntimeException` | Wrapper around `IOException` for APIs not declaring checked `IOException` |
| **NumberFormatException** | `IllegalArgumentException` → `RuntimeException` | Numeric value in record is invalid |
| **Custom `InvalidRecordException`** | Can be `RuntimeException`/`Exception` | Violates application schema or rules |

**Do not assert that every filesystem/provider must throw the exact specialized subclass.** Some specialized exceptions in the `Files` API are provider-optional; you may observe a broader `IOException`/`FileSystemException` on another platform.

Example of sensible catch ordering when an operation directly declares `throws IOException`:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String first = reader.readLine();
} catch (AccessDeniedException denied) {
    // Permission error specifically recognized.
} catch (NoSuchFileException missing) {
    // File does not exist at open time.
} catch (IOException otherIo) {
    // Remaining open, decode, read, or close errors.
}
~~~

This is an **illustrative snippet inside a method** with imports `java.io.*`, `java.nio.file.*`, `java.nio.charset.*`, and a `path` variable; not a standalone program. Specialized catches must precede the general `IOException` to avoid unreachable catch blocks.

## 4. Why Are Permission Tests Often Unstable?

You could try **`chmod`** or modifying ACLs and calling `Files.newBufferedReader`. However:

- Windows, Linux, macOS, and network filesystems have different permission models.
- On POSIX, permission bits are not the only factor; parent directory permissions, ACLs, or mount options also matter.
- A privileged process can still read a file even if permission bits deny ordinary users.
- A filesystem may not support the POSIX attribute view; `setPosixFilePermissions` can throw `UnsupportedOperationException`.
- On Windows, ACLs, file sharing, and other processes holding handles can affect the outcome.
- Containers, CI/CD runners, and IDEs may run under different identities.
- Relying on message text like `"Permission denied"` is also non-portable: locale, path, and provider vary.

**Distinguish two testing goals:**

1. **Unit testing permission-error handling:** actively inject **`AccessDeniedException`** at the file-open boundary to verify classification, alerting, and cleanup logic; runs OS-independently.
2. **Real permission integration tests:** run only in environments with known identity, ACL/mode, filesystem/provider, user privileges, and sandbox setup; if the environment cannot enforce denial, log a clear skip reason instead of assuming the test passed.

The first fits CI and unit tests. The second adds OS-integration confidence without replacing deterministic testing.

## 5. Placing an Injectable Boundary at the Reader Open Step

A small change lets you test permission failures without mutating real OS permissions:

~~~java
@FunctionalInterface
interface ReaderOpener {
    BufferedReader open(Path path) throws IOException;
}
~~~

This is an **interface inside the demo class**. Production code can use a similar interface or dependency to decouple opening the file from reading, parsing, and error handling.

Real implementation:

~~~java
ReaderOpener real =
        path -> Files.newBufferedReader(path, StandardCharsets.UTF_8);
~~~

Error-injecting implementation:

~~~java
ReaderOpener denied =
        path -> {
            throw new AccessDeniedException(path.toString());
        };
~~~

**Benefit:** we verify that a permission failure from the open step makes the application classify it as `ACCESS_DENIED`, rather than conflating it with a missing file, swallowing the error, or producing fake output.

**Do not claim that throwing a mocked `AccessDeniedException` proves OS ACLs work properly.** It is a unit test for *error handling*, not an operating-system integration test.

A clean boundary can be a factory taking `Path` and returning `BufferedReader`, or a higher abstraction returning read results; pick just enough dependency injection to make tests meaningful.

## 6. Do Not Use `Files.exists` or `Files.isReadable` as Permanent Truth

Anti-pattern example:

~~~java
if (Files.exists(path) && Files.isReadable(path)) {
    return Files.readAllLines(path, StandardCharsets.UTF_8);
}
return Collections.emptyList();
~~~

This is an illustrative snippet, **not recommended error handling**.

Problems:

- `Files.exists(path)` can return `false` if existence cannot be determined.
- `Files.isReadable(path)` can return `false` if the file is absent, permissions forbid it, or readability cannot be determined.
- The result of both checks can become stale immediately.
- Between pre-check and open, the file can be deleted, moved, replaced, or have permissions changed.
- Returning **`emptyList`** for both missing files and permission errors loses business context and complicates operations.

**Attempt the actual operation directly** and handle `IOException` from that operation. Use pre-checks only when they provide supplementary UX/hints, never as a synchronization mechanism or guaranteed permission check.

When path inputs are untrusted, add appropriate path/symlink security policies; checking once and reusing the path still has races.

## 7. Testing Files That Disappear Before Open Time

A reproducible test without thread races:

1. Create an **isolated temporary directory**.
2. Create a file inside it and write test data.
3. Confirm `Files.exists(file)` returns `true` on the freshly created fixture.
4. Call `Files.delete(file)` — the file is removed before opening.
5. Call `Files.newBufferedReader(file, UTF_8)`.
6. Assert `NoSuchFileException` on default providers supporting this specific type; in general helpers, still handle `IOException` broadly.

~~~java
Path directory = Files.createTempDirectory("missing-test-");
Path file = directory.resolve("input.csv");
try {
    Files.write(file, "A,1\n".getBytes(StandardCharsets.UTF_8));
    boolean existed = Files.exists(file);
    Files.delete(file);
    try (BufferedReader reader =
                 Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        reader.readLine();
        throw new AssertionError("Expected missing-file failure");
    } catch (NoSuchFileException expectedMissing) {
        // Tested on the default provider in the demo.
    }
} finally {
    Files.deleteIfExists(file);
    Files.deleteIfExists(directory);
}
~~~

This snippet sits **inside a method declaring `throws IOException`**. The complete program in section 17 contains the matching case.

**Never use a hardcoded path on the user's machine**, such as `C:\data\report.csv`, to delete in tests. Always create isolated fixtures and delete only files created by the test itself.

## 8. Check-Then-Open Race: Present at Check, Gone at Open

An execution trace:

~~~text
T0  Reader: Files.exists(path) => true
T1  Other writer: Files.delete(path)
T2  Reader: Files.newBufferedReader(path, UTF_8)
T3  Reader: NoSuchFileException or corresponding I/O error
~~~

This is **TOCTOU (time-of-check to time-of-use)**.

**Two things to test:**

- Is the logic ready to handle open errors even when `exists`/`isReadable` passed earlier?
- When opening fails, does the application return the proper error state rather than a misleading empty `List`?

In unit tests, you can inject deletion right between the two steps via an abstraction; in integration tests, coordinate two threads with `CountDownLatch`/`Phaser` to enforce **check → delete → open** ordering.

**Never use `Thread.sleep(50)`** hoping the race lines up. Sleep makes tests nondeterministic and flaky under CI load.

Under strict security requirements, checking and opening by path name can fall prey to symlink substitution; design proper filesystem APIs, sandboxes, and trust boundaries rather than merely adding more `Files.exists` calls.

## 9. File Deleted After Being Opened: No Single Portable Outcome

This is a pitfall in many tutorials testing "disappearing files".

Suppose a `Reader` already opened a handle to a file, and then another thread calls `Files.delete(path)`:

- On some POSIX-like systems, the filename can be unlinked while the open handle continues reading the remaining bytes.
- In some Windows cases, deleting an open file is denied due to handle-sharing rules.
- Network filesystems and other providers may have different semantics.
- If the file is truncated or modified while streaming, read contents may change or violate snapshot expectations.

**Therefore, do not assert that "once deleted while a reader is open, `readLine` must throw `NoSuchFileException`".** That is not a universal contract.

Separate the test cases:

1. **Disappearing before open**: ensure the path is gone when open is called, checking missing-file handling per provider.
2. **Read failure after open**: simulate `IOException` on the Nth `readLine` using an error-injecting `Reader`; verify partial read handling, cleanup, and exception propagation.
3. **OS-specific delete-while-open integration**: test your target environment's policy rather than expecting Unix behavior on Windows or vice versa.

This lesson includes a dedicated test throwing `IOException` on the **second `readLine` call** and verifying `BufferedReader` closes on the failure path.

## 10. Invalid Content Testing Has Two Layers

**Layer A — encoding/decoder:** bytes invalid for the charset in use.

For instance, byte sequence **`0xC3, 0x28`** is not valid UTF-8 because `0xC3` requires a continuation byte, yet `0x28` is not a continuation byte. Write these exact two bytes to a temp file:

~~~java
Files.write(badUtf8, new byte[] {(byte) 0xC3, (byte) 0x28});
~~~

When reading as UTF-8, the decoder can throw **`MalformedInputException`** (a checked `IOException`). With **`BufferedReader.lines()`**, the I/O error raised when the terminal operation pulls lines is wrapped in **`UncheckedIOException`**.

**Layer B — logical data:** bytes decode cleanly, yet the record violates schema:

~~~text
milk,3
rice,zero
~~~

The string `"rice,zero"` is valid UTF-8 text. The error is that the parser expects a positive integer, yet receives `"zero"` which cannot be parsed.

**Do not use a single catch reporting `"File unreadable"` for both.** Each layer calls for different user remediation: fixing encoding vs. fixing data/schema.

## 11. Choose Explicit Charsets and Never Silently Replace Bad Bytes with Fake Data

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process line once decoded successfully.
    }
}
~~~

**`Files.newBufferedReader(Path, Charset)`** decodes bytes using the specified charset and signals `IOException` on malformed/unmappable bytes. For invalid UTF-8, you can often catch **`MalformedInputException`**, though if the environment/provider throws another `IOException`, code still needs an `IOException` fallback.

**Never call `new String(bytes, UTF_8)` assuming strict decoding**: some decoding APIs silently substitute invalid bytes with replacement characters. When business rules require rejecting bad bytes, use APIs/decoders configured to report errors.

**Do not rely on the OS default charset** for interchange data. Modern Java follows different default-charset rules from older platforms/versions; file formats should explicitly specify UTF-8 (or the format's true charset).

**BOM, newlines, and Unicode normalization** can affect parsers. If exported files have a BOM or custom delimiters, specify how to handle them. Never assume a file that decodes cleanly is automatically valid per business rules.

## 12. Record Validation: Validate Structure First, Then Convert Types

Suppose the training format is a line **`sku,quantity`**, where:

- There are **exactly two fields**.
- SKU is non-empty after trimming.
- Quantity is a **positive integer**.
- Extra fields or unparseable quantities are disallowed.
- Any bad line rejects the whole file rather than silently returning partial results.

A parser can implement this as:

~~~java
String[] fields = line.split(",", -1);
if (fields.length != 2 || fields[0].trim().isEmpty()) {
    throw new InvalidRecordException("line " + lineNumber);
}
try {
    int quantity = Integer.parseInt(fields[1].trim());
    if (quantity <= 0) {
        throw new InvalidRecordException("line " + lineNumber);
    }
    return new Order(fields[0].trim(), quantity);
} catch (NumberFormatException ex) {
    throw new InvalidRecordException("line " + lineNumber);
}
~~~

This is a **method snippet** referencing `line`/`lineNumber`, `Order`, and `InvalidRecordException` defined in section 17's program.

**`split(",", -1)` preserves trailing empty fields**, catching `"milk,"` instead of silently dropping the field. For `"milk,3,extra"`, length is 3 so it is rejected.

**Never treat comma splitting as a full CSV parser**. Real CSV can contain commas inside quoted fields, escaping, multiline fields, and custom schemas. For standard CSV, use a parser built for that format and enforce size/length limits.

**Do not test only typical rows.** Also test empty files, blank lines, missing fields, zero/negative values, integer overflow, Unicode text, unusual line endings, and multi-line files.

## 13. Never Publish Partial Results as If the Entire File Were Valid

If a program reads and writes 100 rows to a database and then fails on row 101, earlier side effects **do not roll back automatically**.

In these tests, the reading method builds a **local `List`** and returns it only after reading and validating the entire file cleanly. If an exception occurs before returning, the caller receives no list misrepresented as complete.

~~~java
List<Order> load(Path path, ReaderOpener opener) throws IOException {
    try (BufferedReader reader = opener.open(path)) {
        AtomicInteger lineNumber = new AtomicInteger();
        return reader.lines()
                .map(line -> parse(line, lineNumber.incrementAndGet()))
                .toList();
    }
}
~~~

This method belongs to the **Java 17 program**, using `Stream.toList()` (Java 16+) and the defined `parse`/`Order`.

**Memory note:** collecting everything into a `List` fits small test fixtures and files that fit in memory. For large files in production, you can stream in batches; to guarantee business atomicity, combine transactions, staging, idempotency, or an appropriate commit mechanism. A lazy Stream does not automatically make I/O or database writes transactional.

**Never swallow an exception after a few lines and return a partial `List`** unless the API defines an explicit partial-result status along with success counts, failure counts, and recovery rules.

## 14. `BufferedReader.lines()`: `IOException` Surfaces Late

A lazy data source:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    Stream<String> lines = reader.lines();
    long count = lines.count();
}
~~~

Calling **`reader.lines()`** only constructs the Stream. Actual reading happens in the terminal operation **`count()`**.

If **`readLine()`** throws `IOException` while the terminal operation consumes lines, **`BufferedReader.lines()` wraps it into `UncheckedIOException`**. Since it is a `RuntimeException`, it does not appear in `Stream.count`'s `throws` signature.

Handling at the call boundary:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    long count = reader.lines().count();
    System.out.println(count);
} catch (UncheckedIOException ex) {
    IOException cause = ex.getCause();
    // Classify read error from cause.
} catch (IOException ex) {
    // Error opening reader, or close error from try-with-resources.
}
~~~

**Watch out:** application parser errors thrown inside `map(...)`, such as `InvalidRecordException`, are not automatically wrapped in `UncheckedIOException` just for occurring in a Stream pipeline. Distinguish logic errors from I/O errors, and avoid letting wrapper exceptions hide causes in logs.

## 15. Classifying Errors Without Depending on Exception Text

A simple classifier:

~~~java
static String classify(Throwable error) {
    if (error instanceof UncheckedIOException) {
        error = ((UncheckedIOException) error).getCause();
    }
    if (error instanceof AccessDeniedException) return "ACCESS_DENIED";
    if (error instanceof NoSuchFileException) return "MISSING";
    if (error instanceof MalformedInputException) return "BAD_UTF8";
    if (error instanceof InvalidRecordException) return "INVALID_RECORD";
    if (error instanceof IOException) return "READ_IO";
    return "UNEXPECTED";
}
~~~

This is an **illustrative snippet**; `InvalidRecordException` is defined in the complete example. At real API boundaries, prefer an application enum/exception type over strings for compile-time safety.

**Prefer exception types and causes over inspecting `ex.getMessage()`**, because messages vary across Windows/Linux, locales, filesystem providers, and path details.

**Never turn every `IOException` into `MISSING`**. Permission failures, network outages, decoder errors, filesystem issues, disk failures, or close errors need distinct handling. `MISSING` is one specific outcome; `READ_IO` is a general fallback when no specialized category applies.

**Never expose full internal paths or sensitive file contents in client error messages.** Record diagnostic details in secure logs and return stable error codes externally.

## 16. Closing Resources on Both Success and Failure

**Try-with-resources** is the standard way to close `BufferedReader` even if parsing, decoding, or `readLine` throws:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    return parseAll(reader);
}
~~~

This is an illustrative method with application-defined `parseAll` and appropriate `throws`.

When a read error occurs, **`reader.close()` is still invoked**. If closing itself fails while another exception is propagating, Java uses **suppressed exceptions** so the primary error is not lost; inspect `Throwable.getSuppressed` while debugging.

**Do not manually call `close` in every catch block** when try-with-resources already owns the resource. That invites duplicate cleanup or accidentally masking the primary error.

In section 17's program, a mock `BufferedReader` intentionally throws `IOException` on the second `readLine` call. `close` is overridden to update an `AtomicBoolean`; after the failure, **`reader closed on failure: true`** confirms the cleanup path executed.

**Ownership rule:** the function that creates/opens the source and owns the `Reader` is normally responsible for closing it. If returning a `Stream` to a caller, specify who manages its lifetime; never return `reader.lines()` from inside try-with-resources expecting the caller to consume it after the reader has closed.

## 17. Complete Java 17+ Program: Testing 6 Cases with Verification

The following program compiles and runs with **`javac --release 17`**. It exercises the happy path, injected permission denial, a file deleted before open, invalid schema, invalid UTF-8 bytes, and an `IOException` on the second read; finally it verifies the `Reader` closed.

**This is a standalone console test** needing no external test libraries. Using **`record Order`** and **`Stream.toList()`** requires Java 17+; the underlying `Files`, `Path`, `BufferedReader`, and exception APIs have existed since Java 8.

Create file **FileFailureTestsDemo.java**:

~~~java
import java.io.*;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class FileFailureTestsDemo {
    record Order(String sku, int quantity) {}

    @FunctionalInterface
    interface ReaderOpener {
        BufferedReader open(Path path) throws IOException;
    }
    @FunctionalInterface
    interface CheckedAction {
        Object run() throws IOException;
    }
    static final class InvalidRecordException extends RuntimeException {
        InvalidRecordException(String message) {
            super(message);
        }
    }
    static Order parse(String line, int number) {
        String[] fields = line.split(",", -1);
        if (fields.length != 2 || fields[0].trim().isEmpty()) {
            throw new InvalidRecordException("line " + number);
        }
        try {
            int quantity = Integer.parseInt(fields[1].trim());
            if (quantity <= 0) {
                throw new InvalidRecordException("line " + number);
            }
            return new Order(fields[0].trim(), quantity);
        } catch (NumberFormatException ex) {
            throw new InvalidRecordException("line " + number);
        }
    }
    static List<Order> load(Path path, ReaderOpener opener) throws IOException {
        try (BufferedReader reader = opener.open(path)) {
            AtomicInteger lineNumber = new AtomicInteger();
            return reader.lines()
                    .map(line -> parse(line, lineNumber.incrementAndGet()))
                    .toList();
        }
    }
    static BufferedReader utf8(Path path) throws IOException {
        return Files.newBufferedReader(path, StandardCharsets.UTF_8);
    }
    static String type(Throwable error) {
        if (error instanceof UncheckedIOException) {
            error = ((UncheckedIOException) error).getCause();
        }
        if (error instanceof AccessDeniedException) return "ACCESS_DENIED";
        if (error instanceof NoSuchFileException) return "MISSING";
        if (error instanceof MalformedInputException) return "BAD_UTF8";
        if (error instanceof InvalidRecordException) return "INVALID_RECORD";
        if (error instanceof IOException) return "READ_IO";
        throw new AssertionError("unexpected exception: " + error);
    }
    static void expect(String label, String expected, CheckedAction action)
            throws IOException {
        try {
            Object value = action.run();
            if (!"OK".equals(expected)) {
                throw new AssertionError(label + ": expected failure but got " + value);
            }
            System.out.println(label + ": " + value);
        } catch (IOException | UncheckedIOException | InvalidRecordException ex) {
            String actual = type(ex);
            if (!expected.equals(actual)) {
                throw new AssertionError(label + ": " + actual + " != " + expected, ex);
            }
            System.out.println(label + ": " + actual);
        }
    }
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("file-failure-tests-");
        Path good = dir.resolve("good.csv");
        Path missing = dir.resolve("removed.csv");
        Path wrongFormat = dir.resolve("wrong-format.csv");
        Path wrongUtf8 = dir.resolve("wrong-utf8.csv");
        try {
            Files.writeString(good, "milk,3\nrice,2\n", StandardCharsets.UTF_8);
            Files.writeString(missing, "before-delete,1\n", StandardCharsets.UTF_8);
            Files.writeString(wrongFormat, "milk,3\nrice,zero\n",
                    StandardCharsets.UTF_8);
            Files.write(wrongUtf8, new byte[] {(byte) 0xC3, (byte) 0x28});

            expect("valid", "OK", () -> load(good, FileFailureTestsDemo::utf8));

            expect("denied (injected)", "ACCESS_DENIED", () ->
                    load(good, path -> {
                        throw new AccessDeniedException(path.toString());
                    }));

            System.out.println("exists before deletion: " + Files.exists(missing));
            Files.delete(missing);
            expect("removed before open", "MISSING",
                    () -> load(missing, FileFailureTestsDemo::utf8));

            expect("invalid record", "INVALID_RECORD",
                    () -> load(wrongFormat, FileFailureTestsDemo::utf8));

            expect("invalid UTF-8", "BAD_UTF8",
                    () -> load(wrongUtf8, FileFailureTestsDemo::utf8));

            AtomicBoolean readerClosed = new AtomicBoolean();
            expect("read fails after first line", "READ_IO", () ->
                    load(good, path -> new BufferedReader(
                            new StringReader("sku,1\nsku,2\n")) {
                        int readCalls;
                        @Override
                        public String readLine() throws IOException {
                            if (++readCalls == 2) {
                                throw new IOException("injected read failure");
                            }
                            return super.readLine();
                        }
                        @Override
                        public void close() throws IOException {
                            readerClosed.set(true);
                            super.close();
                        }
                    }));
            System.out.println("reader closed on failure: " + readerClosed.get());
        } finally {
            Files.deleteIfExists(good);
            Files.deleteIfExists(missing);
            Files.deleteIfExists(wrongFormat);
            Files.deleteIfExists(wrongUtf8);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Compile and run:

~~~bash
javac FileFailureTestsDemo.java
java FileFailureTestsDemo
~~~

**Verified program stdout:**

~~~text
valid: [Order[sku=milk, quantity=3], Order[sku=rice, quantity=2]]
denied (injected): ACCESS_DENIED
exists before deletion: true
removed before open: MISSING
invalid record: INVALID_RECORD
invalid UTF-8: BAD_UTF8
read fails after first line: READ_IO
reader closed on failure: true
~~~

**Do not confuse test categories:**

- **denied (injected)** tests the `AccessDeniedException` handling branch, **not proving `good.csv` actually lacked permissions**.
- **removed before open** actually creates and deletes the file in a temp directory before `Files.newBufferedReader` is called, testing a path missing at open time.
- **invalid UTF-8** writes genuine invalid bytes and runs the UTF-8 decoder, not injecting a fake encoding error.
- **invalid record** is a schema error from the parser, not an `IOException`.
- **read fails after first line** injects `IOException` on the second `readLine`, modeling mid-stream failure without relying on OS details of deleting an open file.
- **reader closed on failure** verifies try-with-resources executes on the read-failure path.

The program intentionally uses **`List.toList()`** because fixtures are small and easy to assert; do not claim it is a production streaming design for massive files. All test files are created under an isolated temp directory and deleted in `finally`.

## 18. Pure Java 8: Same Failures Read Directly with `readLine`

If a project sets its baseline at Java 8, you can still test `AccessDeniedException`, `NoSuchFileException`, `MalformedInputException`, `BufferedReader`, and try-with-resources.

Create file **FileErrorsJava8Demo.java**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class FileErrorsJava8Demo {
    @FunctionalInterface
    interface ReaderFactory {
        BufferedReader open(Path path) throws IOException;
    }
    static final class BadRow extends IllegalArgumentException {
        BadRow(int number) {
            super("line " + number);
        }
    }
    static List<String> readAndValidate(Path path, ReaderFactory factory)
            throws IOException {
        try (BufferedReader reader = factory.open(path)) {
            List<String> result = new ArrayList<String>();
            String line;
            int row = 0;
            while ((line = reader.readLine()) != null) {
                ++row;
                String[] parts = line.split(",", -1);
                if (parts.length != 2 || parts[0].trim().isEmpty()) {
                    throw new BadRow(row);
                }
                try {
                    if (Integer.parseInt(parts[1].trim()) <= 0) {
                        throw new BadRow(row);
                    }
                } catch (NumberFormatException ex) {
                    throw new BadRow(row);
                }
                result.add(parts[0].trim());
            }
            return result;
        }
    }
    static String classify(Exception ex) {
        if (ex instanceof AccessDeniedException) return "DENIED";
        if (ex instanceof NoSuchFileException) return "MISSING";
        if (ex instanceof MalformedInputException) return "BAD_UTF8";
        if (ex instanceof BadRow) return "BAD_ROW";
        if (ex instanceof IOException) return "OTHER_IO";
        throw new AssertionError("Unexpected: " + ex);
    }
    static void expect(String label, String expected, Path file, ReaderFactory factory)
            throws IOException {
        try {
            List<String> result = readAndValidate(file, factory);
            if (!"OK".equals(expected)) throw new AssertionError(label + " unexpectedly passed");
            System.out.println(label + ": " + result);
        } catch (IOException | BadRow ex) {
            String actual = classify(ex);
            if (!expected.equals(actual)) throw new AssertionError(label + " wrong " + actual);
            System.out.println(label + ": " + actual);
        }
    }
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("file-java8-");
        Path good = dir.resolve("good.csv");
        Path missing = dir.resolve("missing.csv");
        Path badData = dir.resolve("bad-data.csv");
        Path badBytes = dir.resolve("bad-utf8.csv");
        ReaderFactory normal =
                path -> Files.newBufferedReader(path, StandardCharsets.UTF_8);
        try {
            Files.write(good, "A,2\nB,4\n".getBytes(StandardCharsets.UTF_8));
            Files.write(missing, "X,1\n".getBytes(StandardCharsets.UTF_8));
            Files.write(badData, "A,2\nB,nope\n".getBytes(StandardCharsets.UTF_8));
            Files.write(badBytes, new byte[] {(byte) 0xC3, (byte) 0x28});

            expect("valid", "OK", good, normal);
            expect("denial injected", "DENIED", good,
                    path -> { throw new AccessDeniedException(path.toString()); });
            Files.delete(missing);
            expect("missing", "MISSING", missing, normal);
            expect("invalid data", "BAD_ROW", badData, normal);
            expect("invalid encoding", "BAD_UTF8", badBytes, normal);
            System.out.println("missing exists: " + Files.exists(missing));
        } finally {
            Files.deleteIfExists(good);
            Files.deleteIfExists(missing);
            Files.deleteIfExists(badData);
            Files.deleteIfExists(badBytes);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

If using **JDK 17+** to compile Java 8 compatible code:

~~~bash
javac --release 8 FileErrorsJava8Demo.java
java FileErrorsJava8Demo
~~~

If using JDK 8 directly, just run **`javac FileErrorsJava8Demo.java`** (the `--release` flag was added in later JDKs). Very recent JDKs may warn about targeting an old release; that is a compiler warning, **not advice to switch from current APIs to obsolete ones**.

**Verified stdout targeting Java 8:**

~~~text
valid: [A, B]
denial injected: DENIED
missing: MISSING
invalid data: BAD_ROW
invalid encoding: BAD_UTF8
missing exists: false
~~~

**Comparing the two versions:**

- The Java 8 version uses a direct **`readLine()`** loop, so decoder errors are checked `IOException`/`MalformedInputException`.
- The Java 17 version uses **`reader.lines()`** then **`Stream.toList()`**, so `IOException` during stream consumption can be wrapped in `UncheckedIOException`.
- Both inject at the open step for permission errors and create/delete temp fixtures to test missing paths.
- Both distinguish bad encoding from bad record schema and clean up files in `finally`.

**Note:** targeting Java 8 here demonstrates compatibility of currently supported APIs, not a recommendation to run an end-of-life runtime in production. Deploy on a vendor-supported JDK version per organizational policy.

## 19. Real Permission Integration Tests, Avoiding Accidental Root/ACL Effects

A real integration test must run **under the target user identity** on the target filesystem. For example:

- Linux/macOS: verify the file store supports **`PosixFileAttributeView`**; create an isolated fixture and set read permissions appropriately, remembering privileged/root users and ACLs can alter outcomes.
- Windows: configure real ACLs with a test account having defined permissions; do not assume setting a read-only attribute blocks **read access**.
- CI containers: container user privileges may differ from host; a read-only mount does not deny read operations.
- Network filesystems: permissions and messages depend on server/provider and need dedicated fixtures and reporting.

**Never insist unit tests must change real permissions to be "trustworthy"**. Injection unit tests verify logic reliably; integration tests verify deployment-environment behavior.

When writing `chmod`/ACL tests, **restore original permissions in `finally`** on the fixture file before deleting it. If a test runs under an overly privileged account and still reads the file, explicitly record that **the environment is unqualified to assert denial** rather than marking the error-handling code broken.

Never run permission-modifying tests on project directories, user files, or system directories.

## 20. Do "Disappearing File" Tests Require Multiple Threads?

**Not necessarily.** To verify `NoSuchFileException` handling at open time, creating and then deleting the file before opening is deterministic and directly targeted.

If you want to test a specific race between check and open:

1. Use an **isolated temporary directory**.
2. Thread A runs the pre-check and signals a latch.
3. Thread B waits on the latch, deletes the file, and signals back.
4. Thread A waits for the deletion signal, then calls open and asserts the corresponding outcome.
5. Use `Future.get(timeout)` or an explicit timeout so the test cannot hang.
6. Clean up all executors, files, and latches in `finally`.

**Never use `sleep` to "time" a race**; timing does not establish the necessary happens-before relationship.

**Never force delete-after-open scenarios** and demand identical outcomes across every OS. If data must not change during reading, design immutable files, write-then-atomic-move, version checks, file locks, or protocols appropriate for your business logic and filesystem provider.

## 21. Adversarial Input Test Suite You Should Have

| Fixture | Test expectation |
| --- | --- |
| Valid file, 2 lines | Returns 2 complete records |
| Empty file | Per schema: empty `List` valid or explicit error |
| File with only a newline | Whether parser treats blank lines as invalid |
| Missing field `"A,"` | Reports schema/value error |
| Missing delimiter `"A"` | Reports schema error |
| Extra field `"A,2,X"` | Reports schema error |
| Unparseable number `"A,abc"` | Reports data error |
| Zero or negative number | Reports error if positive required |
| Overflow number | `NumberFormatException` or validation error |
| Invalid UTF-8 bytes | Decoder reports error, never substitutes bytes |
| File gone before open | `NoSuchFileException` (default provider) or matching `IOException` |
| Permission denied at open | Injected `AccessDeniedException` branch; integration checks real OS |
| Read failure at line N | Never returns partial result as complete; reader closes |
| Close also fails | Primary error not masked; suppressed exceptions inspected |
| Two threads modifying file | Do not rely on nondeterministic delete-while-open outcome |
| Huge file | Avoid `readAllLines` and full-file `collect` if unsuitable for memory |
| Path is directory/symlink | Responds per policy and filesystem provider |
| Untrusted path | Prevents traversal/access outside allowed scope |

**Bad test data must come from test fixtures**, never a user file with confidential content. Tests should not log entire payloads or potentially sensitive paths.

When testing I/O inside pipelines, distinguish errors occurring **on open** from errors occurring **when the terminal operation begins reading**.

## 22. Mistakes to Avoid

1. **Relying on `Files.exists` and assuming opening is guaranteed to succeed.**
2. **Treating `Files.isReadable=false` as strictly a permission error** — it covers other cases too.
3. **Using `chmod` so unit tests run on every OS** — non-portable and bypassed by high privileges.
4. **Treating injected `AccessDeniedException` tests as real ACL tests** — two distinct goals.
5. **Asserting exception messages against fixed English strings** — locale/provider can differ.
6. **Assuming `NoSuchFileException` is mandatory on every provider** — specialized subtypes can be optional.
7. **Deleting a file while a reader is open and demanding reads throw an exception** — OS-dependent behavior.
8. **Using `sleep` to reproduce races** — flaky; use latches or injection.
9. **Confusing malformed UTF-8 with malformed record schemas** — different layers, different policies.
10. **Using simple `String.split` and claiming full CSV support** — breaks on quoted fields.
11. **Omitting `-1` in `split` when trailing empty fields must be caught** — can miss bad input.
12. **Catching `IOException` yet forgetting `UncheckedIOException` from `BufferedReader.lines()`**.
13. **Swallowing parse exceptions into an empty `List`** — reports false success.
14. **Returning partial results without a partial-result contract** — breaks integrity.
15. **Forgetting try-with-resources or failing to verify close on mid-stream errors**.
16. **Testing failure modes on real files with buggy cleanup** — risks deleting real data.
17. **Using `Files.readAllLines` on unbounded file sizes** — easily exhausts heap.
18. **Returning raw exception messages/paths to clients** — can leak internal information.
19. **Skipping temp-directory cleanup when a test fails** — accumulates CI clutter.
20. **Assuming an existing file's content stays immutable throughout reading** — another writer can alter it.
21. **Failing to test open, read, decode, parse, and close errors separately** — misses failure points.
22. **Using a "passing" test under a root account to prove an app user cannot read** — invalid test assumption.

## 23. Practice Exercises with Solutions

**Exercise 1 — Permission error:** Which unit test verifies that service logic returns `ACCESS_DENIED`?

**Answer:** Inject a `ReaderOpener` throwing `AccessDeniedException`. Assert the service classifies it properly and returns no fake data. Real permission integration is a separate test.

**Exercise 2 — Missing file:** Create a temp file and delete it before `newBufferedReader`; which exception category is expected?

**Answer:** An `IOException` for opening a non-existent path, typically **`NoSuchFileException`** on the default provider. Do not assert every provider always throws that exact subclass.

**Exercise 3 — TOCTOU:** `Files.exists(path)` returns `true`; is the subsequent open guaranteed to succeed?

**Answer:** No. The file can be deleted or have permissions changed right after the check; handle errors at open time.

**Exercise 4 — Delete after open:** Does deleting a path while a stream is open guarantee the next read fails?

**Answer:** No. Unix, Windows, and different providers handle open handles and deletion differently; tests should not depend on a single universal outcome.

**Exercise 5 — Encoding:** Are bytes `0xC3 0x28` valid when decoded as UTF-8?

**Answer:** No. By contract the decoder reports malformed input, typically `MalformedInputException` on direct `Reader` reads.

**Exercise 6 — Stream wrapper:** With `reader.lines().count()`, what wraps an `IOException` thrown in `readLine`?

**Answer:** **`UncheckedIOException`**; inspect `getCause()` to classify the underlying I/O failure.

**Exercise 7 — Schema:** `"rice,zero"` decodes cleanly as UTF-8 yet the parser expects an `int`. Is this an I/O error?

**Answer:** No. It is a **content/validation error**, e.g. `BadRow` or `InvalidRecordException`.

**Exercise 8 — Partial result:** Three lines read cleanly, line four fails. Should you return a `List` of the three lines and call it success?

**Answer:** No, unless the API has an explicit partial-result contract. Keep results local, propagate errors, or use a transactional design.

**Exercise 9 — Resource:** When a Stream callback throws an error, is the `Reader` inside try-with-resources closed?

**Answer:** Yes, try-with-resources calls `close`; verify with a tracking reader in tests.

**Exercise 10 — Cross-platform:** You run `chmod 000` on a temp file and `Files.isReadable` still returns `true`. Is Java broken?

**Answer:** Do not jump to conclusions. The process may have elevated privileges or different ACLs; inspect the exact environment/identity and mark the test unqualified.

**Exercise 11 — Test fixture:** Why use `Files.createTempDirectory` instead of hardcoded paths?

**Answer:** Reduces collisions, prevents deleting real files, and isolates tests. Clean up only the files/directories created by the test.

**Exercise 12 — Retries:** Should you retry indefinitely upon `AccessDeniedException`?

**Answer:** No. Permission failures may not resolve on their own; retries require cause classification, deadlines, attempt caps, and explicit security policies.

**Exercise 13 — Invalid UTF-8:** Is testing with a `String` constructor that replaces bad bytes enough to verify strict decoding?

**Answer:** No. You need a decoder/API in error-reporting mode, like `Files.newBufferedReader` with the proper charset, asserting decode failure on real bad byte fixtures.

**Exercise 14 — Races:** Can you use `CountDownLatch` to enforce `check → delete → open` ordering?

**Answer:** Yes. It cleanly synchronizes ordering between steps; it tests open-time missing behavior without assuming anything about deleting an already-open file.

## 24. Pre-Production Checklist

**Error contract:** distinguish `ACCESS_DENIED`, `MISSING`, `BAD_ENCODING`, `INVALID_DATA`, and `OTHER_IO`; provide structured statuses to callers rather than one generic message.

**Testability:** keep an injectable boundary on open, keep parsing logic separate, and ensure unit tests do not depend on OS permissions.

**I/O:** use `Path`/`Files` with explicit UTF-8; inside Streams, unwrap `UncheckedIOException` when classifying.

**Laziness:** when using `Files.lines` or `reader.lines`, remember errors can surface from the terminal operation rather than just stream creation.

**Cleanup:** every `Reader`/`Stream` has clear ownership; use try-with-resources; clean up temporary files in `finally`; never touch real files.

**Disappearing files:** handle TOCTOU, never rely on `Files.exists`/`isReadable` as guarantees, and never assume delete-while-open is portable.

**Invalid input:** separate malformed bytes from invalid records; enforce strict validation, check numeric overflow/empty fields/schema, and never silently return partial results.

**Cross-platform:** real permission tests require known user identities and filesystems; skip with a reason when unqualified; verify both Windows and Linux if both are supported.

**Security:** never leak private paths/bytes to clients; constrain scope/symlinks for user-provided paths; never rely solely on a race-prone pre-check for protection.

**Operational readiness:** emit metrics by error type, actionable data-fix error details, alerts on abnormal I/O errors, and retry/timeout/idempotency policies where appropriate.

## 25. Summary and Official References

**12 takeaways:**

1. File I/O error testing must cover **open, read, decode, parse, and close**.
2. **`AccessDeniedException`** is a specialized `IOException` for denied access; unit tests can inject it.
3. **`NoSuchFileException`** represents a non-existent file; on many providers this occurs when opening a recently deleted path.
4. **`Files.exists`/`isReadable`** do not lock files and do not guarantee subsequent operations succeed.
5. A file **disappearing before open** differs from **unlinking a filename after a handle is already open**.
6. Permission tests via ACL/`chmod` depend on OS and process identity; never use them as your sole portable unit tests.
7. **`MalformedInputException`** relates to charset/bytes; a schema-invalid `"rice,zero"` record is a different error class.
8. **`BufferedReader.lines`** can wrap `IOException` inside **`UncheckedIOException`** at the terminal operation.
9. **Never rely on exception message text** to classify errors.
10. **Never publish partial results as complete** when parsing or reading fails mid-way.
11. **Try-with-resources** closes the `Reader` when callbacks throw; temporary fixtures must be cleaned up in proper scope.
12. **Use current Java NIO APIs** and test against supported JDK versions.

**Oracle Java SE 26 Documentation (current APIs, no legacy techniques):**

- **Files** — `newBufferedReader`, `write`, `delete`, `exists`, `isReadable`, `Files.lines`, permission checks, and TOCTOU: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html
- **AccessDeniedException** — exception when access permission is denied: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/AccessDeniedException.html
- **NoSuchFileException** — accessing a path where no file exists: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/NoSuchFileException.html
- **FileSystemException** — base class for specific filesystem errors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystemException.html
- **MalformedInputException** — byte or character sequence invalid for charset: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/MalformedInputException.html
- **BufferedReader** — `readLine`, `lines`, resource closing, and `UncheckedIOException`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html
- **UncheckedIOException** — unchecked wrapper around `IOException`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html
- **Java NIO file attribute views** — platform-specific permission testing: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/package-summary.html

**Version scope:** `Path`, `Files`, and the specialized exception classes have applied from Java 7/8 through modern JDKs. The Java 17 program uses `record`, `List.toList`, and `Files.writeString`, so it requires Java 17+. The Java 8 program uses `readLine` directly, `Files.write(byte[])`, and Java 8 APIs; it compiled targeting Java 8.

**Conclusion:** robust file I/O testing does not create random races and hope for failures. Test each failure mode under controlled conditions, keep boundaries injectable, verify exact error types and cleanup, and supplement with real-permission integration tests in the target environment.
