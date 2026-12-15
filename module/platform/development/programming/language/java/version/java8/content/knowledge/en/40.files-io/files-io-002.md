# Files.lines with Charset — Safe Line-by-Line Text File Reading in Java 8+

`Files.lines(Path, Charset)` is a current method in `java.nio.file.Files`, introduced in Java 8, used to **read a file line by line via `Stream<String>`** with an explicitly specified rule for decoding bytes into characters. It is especially useful when processing logs, text data, simple configuration files, or file statistics without holding every line in a `List` upfront.

However, using this API correctly also requires understanding **charset**, **lazy reading**, **closing file handles**, **line-termination rules**, **the difference between exceptions when opening versus iterating**, and **ordering/performance when using parallel streams**. An example that reads fine on a personal machine by relying on an arbitrary encoding, omitting `close()`, or misusing terminal operations may fail only when deployed to production.

This lesson uses only knowledge that **remains supported today**. The core material is Java 8 compatible; APIs added later are marked with their version. The standalone program at the end was compiled and run on JDK 17 with examples covering UTF-8, Latin-1, CRLF/LF/CR, BOM, charset errors, and resource cleanup checks via `try-with-resources`.

## 1. Method Contract

Signature:

~~~java
public static Stream<String> lines(Path path, Charset cs)
        throws IOException
~~~

Meaning:

- `Path path`: path to the file to open; typically created with `Paths.get(...)` in Java 8. This is the file location, not preloaded file data.
- `Charset cs`: how **bytes on disk are decoded into Unicode characters**. Commonly `StandardCharsets.UTF_8`. It is **not** a character filter or a date/unit formatter for the content.
- `Stream<String>`: elements are **the contents of each line**; recognized line terminators do not appear in the resulting strings.
- `IOException`: can occur when **opening** the file; errors during reading/decoding/closing **after the stream has been returned** are typically wrapped in `UncheckedIOException`.

Basic imports:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.stream.Stream;
~~~

Minimal usage pattern:

~~~java
Path path = Paths.get("data", "employees.txt");

try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(s -> !s.trim().isEmpty())
         .forEach(System.out::println);
}
~~~

The example above only runs if the corresponding file exists. It also **intentionally filters blank lines and trims**; not every file should be processed that way. If leading whitespace is meaningful, preserve it.

**Most important:** the `Stream` from `Files.lines` holds a reference to an **open file**. You must close the stream when finished, preferring `try-with-resources`. Calling `count()` or `collect(...)` does not replace the obligation to close; even `findFirst()` or `limit(n)` stopping early still requires closing the file.

## 2. Why Is an Explicit `Charset` Necessary?

A file contains only bytes. To obtain the string `"Tiếng Việt"` accurately, the program must know which encoding produced those bytes. If read with the wrong charset:

1. Bytes invalid under the chosen charset can cause `MalformedInputException`/`UncheckedIOException`.
2. Some byte sequences remain valid under another charset but produce **wrong characters**, often called *mojibake*; an exception is not always thrown.
3. Accented text, delimiters, or Unicode characters can break, causing filter/comparison bugs or logic errors downstream.

### 2.1. `Files.lines`'s Own Default UTF-8

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
}
~~~

`StandardCharsets.UTF_8` is a standard constant since Java 7, always present on JDKs. For application data you control, UTF-8 is generally the preferred storage contract.

Key point to remember: **`Files.lines(Path)` without a `Charset` parameter still uses UTF-8** per Java's own documentation:

~~~java
Files.lines(path);
// Equivalent to Files.lines(path, StandardCharsets.UTF_8).
~~~

Do not claim that `Files.lines(path)` uses `Charset.defaultCharset()` or depends on the console encoding. Still, passing UTF-8 explicitly in code is good practice when you want to emphasize the contract between writer and reader.

### 2.2. Reading Latin-1 Files Must Use Latin-1

~~~java
Path file = Paths.get("data", "legacy-latin1.txt");

try (Stream<String> lines =
        Files.lines(file, StandardCharsets.ISO_8859_1)) {
    lines.forEach(System.out::println);
}
~~~

With `"café"` stored as Latin-1, the final byte `0xE9` represents `é`. A lone byte `0xE9` **is not a valid UTF-8 sequence**. When forced to read as UTF-8, a terminal operation can throw `UncheckedIOException` with cause `MalformedInputException`.

**Do not choose ISO-8859-1 just because "any byte can be read":** Latin-1 cannot represent full Vietnamese characters; for many byte sequences, reading with the wrong charset fails silently and corrupts the data.

### 2.3. Built-in Standard Charsets

| Constant | Meaning | Scenario |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | Unicode UTF-8 | Modern multilingual text data |
| `StandardCharsets.US_ASCII` | 7-bit ASCII | Source guaranteed to contain only ASCII |
| `StandardCharsets.ISO_8859_1` | ISO Latin-1 | Legacy source confirmed to use Latin-1 |
| `StandardCharsets.UTF_16` | UTF-16 with BOM and byte-order rules | Files with a UTF-16 contract |
| `StandardCharsets.UTF_16LE` | UTF-16 little-endian | Source specifying LE byte order |
| `StandardCharsets.UTF_16BE` | UTF-16 big-endian | Source specifying BE byte order |

If a partner system uses an optional encoding like `windows-1252`, you can use `Charset.forName("windows-1252")` when supported by the runtime; charsets outside the required set should be checked for availability. **Do not guess the charset from the `.txt` filename, server locale, or what appears in a console**.

### 2.4. Write Encoding and Read Decoding Must Match

~~~java
String value = "Táo, nho, cam\n";
byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
Files.write(path, bytes);

try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    String restored = lines.findFirst().orElse("");
    // "Táo, nho, cam".
}
~~~

The snippet creates a file in UTF-8 and reads it back with the matching charset, yet the returned line **no longer has the `\n`**. `Files.lines` is suited for reading *lines*, not for reconstructing exact original bytes or line-ending styles.

## 3. Lazy Reading vs. Reading the Entire File

`Files.lines(path, cs)` does **not** build a `List<String>` containing every line upfront. It returns a stream and populates content **as the stream is consumed**.

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = lines
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .count();
    System.out.println(nonBlank);
}
~~~

`map` and `filter` are intermediate operations; `count()` is the terminal operation that triggers traversal. This approach can process files with huge numbers of lines without holding every line in RAM.

However, **lazy does not automatically mean O(1) memory usage**. A single extremely long line still requires memory for its `String`. Operations like `sorted`, `distinct`, `groupingBy`, or `collect(Collectors.toList())` may need to buffer a lot of data. When the goal is only counting or finding one element, prefer an appropriate terminal operation instead of collecting all lines.

Example finding the first line with a prefix:

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    Optional<String> firstError = lines
        .filter(s -> s.startsWith("ERROR:"))
        .findFirst();
}
~~~

`Optional<String>` indicates whether a match was found; do not immediately replace it with `""` if an empty string is also valid data. This snippet requires adding `import java.util.Optional;`.

### A Stream Can Only Be Consumed Once

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
    // Do not call lines.findFirst() here: stream already consumed.
}
~~~

If two independent analyses are needed, you can **reopen the file** with a new `Files.lines` call, or combine them into **one pass** using a suitable accumulator/collector. Do not modify the file in between and expect two reads to see a fixed snapshot.

### Early Termination Does Not Waive Closing the File

`findFirst()`, `anyMatch(...)`, and `limit(...)` can short-circuit to process fewer elements. However, the pipeline may read ahead/buffer part of the file, and `try-with-resources` is still needed to guarantee closing. Do not leave `Files.lines(...).findFirst()` unclosed in frequently executed paths, because the stream must be closed even if only one line is read.

## 4. Line-Splitting Rules for `CRLF`, `LF`, and `CR`

According to the documentation, `Files.lines` recognizes lines using the same set of terminators as `Files.readAllLines`:

| Terminator | Java escape sequence | Unicode character |
| --- | --- | --- |
| LF | `\n` | `U+000A` |
| CRLF | `\r\n` | `U+000D` followed by `U+000A` |
| CR | `\r` | `U+000D` |

The two bytes `\r\n` form **a single terminator**, not split into two blank lines. Returned strings **do not retain** the terminator.

Example:

~~~java
String text = "  táo  \r\ncam\n\nnho\r";
Files.write(path, text.getBytes(StandardCharsets.UTF_8));
~~~

The data will be read as four lines:

~~~text
[0] "  táo  "
[1] "cam"
[2] ""
[3] "nho"
~~~

There is a **real** blank line between `cam` and `nho` because `\n\n` appears. A file ending with a terminator does not get an extra phantom blank line. A final line without a terminator is still returned.

Do not arbitrarily `trim` or `filter` if indentation, blank lines, or whitespace are meaningful data. And do not assume other Unicode characters such as `U+2028` are all currently recognized as line terminators by `Files.lines`; the documentation only guarantees the listed cases, leaving room for future versions to support more.

**Format note:** for CSV with quoted fields containing newlines, multiline JSON, or formats with complex escaping, **a physical line is not always one logical record**. `Files.lines` only supplies a stream of lines; format parsing must use a parser with its own contract.

## 5. Closing Resources with `try-with-resources`

The Javadoc emphasizes that the API **should be used inside try-with-resources or an equivalent construct** so the file is closed promptly.

~~~java
Path file = Paths.get("data", "records.log");

try (Stream<String> lines =
        Files.lines(file, StandardCharsets.UTF_8)) {
    lines.filter(s -> s.contains("WARN"))
         .limit(100)
         .forEach(System.out::println);
}
~~~

Why this is necessary:

- `Files.lines` returns a stream holding a reference to an open file.
- Finishing a terminal operation is **not** a contract to call `close()` automatically.
- Early exit, exceptions, or decoding errors must all go through cleanup.
- In try-with-resources, `close()` is invoked upon leaving the block; if an error occurs during close, it may be represented via `UncheckedIOException`.

**Do not store or return an open stream outside the try scope:**

~~~java
// WRONG: stream is returned after the block has closed it.
Stream<String> loadClosed(Path file) throws IOException {
    try (Stream<String> lines =
            Files.lines(file, StandardCharsets.UTF_8)) {
        return lines;
    }
}
~~~

If you need to return data to the caller, either process it inside the function, return an independent collected container (when size permits), or explicitly design the API so the caller owns closing responsibility. An API returning a `Stream` backed by a file handle requires a clear resource contract; the simplest pattern is to process and close within the same method.

### A Reusable Method That Still Closes Properly

~~~java
static long countMatchingLines(Path file, String token) throws IOException {
    try (Stream<String> lines =
            Files.lines(file, StandardCharsets.UTF_8)) {
        return lines.filter(s -> s.contains(token)).count();
    }
}
~~~

This method snippet requires importing `java.nio.file.*`, `java.nio.charset.StandardCharsets`, `java.util.stream.Stream`, and `java.io.IOException`. The method can throw `IOException` on open, and errors while reading can be `UncheckedIOException`. Do not just add `throws IOException` and believe every error has compile-time checking.

## 6. Distinguishing File-Open Errors from Stream-Consumption Errors

One of the most common mistakes is catching only `IOException` around `Files.lines` and thinking every error is handled.

**When opening**: `Files.lines(path, cs)` can throw `IOException` (such as `NoSuchFileException`, `AccessDeniedException` depending on the environment) before returning the stream. An invalid filename does not always produce the exact same subclass across every filesystem provider.

**After the stream is returned**: I/O failures while reading, malformed bytes, or file-close errors are wrapped in `UncheckedIOException`, typically arising at the terminal operation that triggers reading or during closing.

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
} catch (IOException openError) {
    // Error in the file-open phase; check path/permissions and error policy.
} catch (UncheckedIOException streamIoError) {
    // Error reading/decoding/closing once the stream was open.
    IOException cause = streamIoError.getCause();
    // Record cause and apply the application's error policy.
}
~~~

The example requires `import java.io.UncheckedIOException;`. Handling `IOException` and `UncheckedIOException` in separate branches helps distinguish error sources for telemetry and retries.

**Do not silently swallow `UncheckedIOException` and return 0 or an empty list** without a domain policy. For instance, reading 100 lines and hitting a byte error on line 101, then returning partial results as if the file were complete can lead to incorrect reports. If data accuracy is mandatory, fail the whole task or mark partial results explicitly.

### Decoding Errors May Surface Only When the Terminal Operation Runs

~~~java
try (Stream<String> lines =
        Files.lines(badFile, StandardCharsets.UTF_8)) {
    long count = lines.count(); // May throw UncheckedIOException here.
}
~~~

`Files.lines` creates the stream first; post-open errors are detected during consumption. On the current JDK, a file containing invalid UTF-8 bytes `0xC3 0x28` produces `MalformedInputException` as the cause of `UncheckedIOException` when traversed.

Do not depend on the exact error message text (such as "Input length = 1") in business logic; it may vary across JVMs/providers. Instead inspect the exception class, cause, and take appropriate recovery/logging actions.

## 7. BOM: Do Not Assume It Is Already Handled

**Byte Order Mark (BOM)** is a marker that can appear at the start of a Unicode file. For UTF-8, the BOM byte sequence is typically `EF BB BF`. If you process a source that has a BOM, you must **define a policy**: reject it, strip it at the start of the file, or keep it as a data character.

In actual tests of the program at the end of this lesson on JDK 17, `Files.lines(path, StandardCharsets.UTF_8)` reads a file with a UTF-8 BOM and **the first character of the first line is `\uFEFF`**. Do not quietly assume every reader and every charset strips BOMs identically.

~~~java
String firstLine;
try (Stream<String> lines =
        Files.lines(bomFile, StandardCharsets.UTF_8)) {
    firstLine = lines.findFirst().orElse("");
}
boolean hasBom = !firstLine.isEmpty()
        && firstLine.charAt(0) == '\uFEFF';
~~~

This snippet **only detects** the marker at the first character of the first line; if you want to strip the BOM, **only** remove it when it is at the very beginning of the source per policy—do not remove every `U+FEFF` throughout the file. With a parallel stream pipeline, do not use an `AtomicBoolean` side effect inside `map` to "guess the first line" by callback order: callbacks can run out of encounter order.

With `UTF_16`, BOM semantics and byte order belong to a different charset contract than UTF-8. If the source is UTF-16LE/BE, pick the decoder according to the data, test with real samples, and do not treat merely changing the constant from UTF-8 to UTF-16 as automatic charset detection.

## 8. Choosing the Right File-Reading API

| API | Returns | Loads all? | Who closes the file? | Java |
| --- | --- | --- | --- | --- |
| `Files.lines(path, cs)` | `Stream<String>` | Lazy read; pipeline determines RAM | Caller must close stream | 8+ |
| `Files.lines(path)` | `Stream<String>` | Lazy read, UTF-8 | Caller closes | 8+ |
| `Files.readAllLines(path, cs)` | `List<String>` | All lines in memory | Method closes automatically | 8+ |
| `Files.newBufferedReader(path, cs)` | `BufferedReader` | Buffered reading | Caller closes reader | 8+ |
| `BufferedReader.lines()` | `Stream<String>` | Lazy read from reader | **Caller still closes reader** | 8+ |
| `Files.readString(path, cs)` | `String` | Full content, including terminators | Method closes automatically | **11+** |

### `Files.readAllLines`

~~~java
List<String> lines =
        Files.readAllLines(path, StandardCharsets.UTF_8);
~~~

Suitable for small-to-medium files when you truly need every line in a list. For large files, `Files.lines` or a `BufferedReader` loop is preferable to avoid holding too much data.

### `Files.newBufferedReader`

~~~java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process sequentially line by line.
    }
}
~~~

Useful when you need loop control, reading a header separately, or running a state machine across lines. With `BufferedReader.lines()`, close the surrounding **reader**; do not rely on closing the stream returned by `reader.lines()` to replace the contract of closing the reader.

### `Files.readString` for Java 11+

`Files.readString(path, StandardCharsets.UTF_8)` reads the entire string, including newlines, but **does not exist in Java 8**. Use it only when targeting JDK 11+ and holding the entire file in RAM is appropriate. Also do not confuse `Stream.toList()` (Java 16+) with `Collectors.toList()` (Java 8+): the two APIs differ in version and mutability guarantees of the resulting `List`.

## 9. Should You Use `parallel()` with `Files.lines`?

The answer is **possibly, but it is not automatically better**. Current official Java documentation notes that the `Files.lines` implementation splits well for *line-optimal* charsets:

- `UTF-8`
- `US-ASCII`
- `ISO-8859-1`

The reason is that LF/CR bytes can be conveniently identified when splitting byte regions of the file; for files with uniform line structure, the `Spliterator` can split roughly half the lines.

For certain other charsets (encodings without line-optimal properties), splitting may be poor, similar to an iterator-based spliterator or `BufferedReader.lines()`. **Good splitting does not mean a guaranteed speedup**: it also depends on core count, I/O, line length, parsing cost, terminal operations, and resource contention.

~~~java
List<String> values;
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    values = lines.parallel()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.toList());
}
~~~

For streams with an encounter order, `collect(Collectors.toList())` preserves element order in the result per contract. However, **the execution order of `map`/`filter` may differ from line order**.

Do not use:

~~~java
// Does not promise stdout in file order:
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.parallel().forEach(System.out::println);
}
~~~

If side effects must strictly follow encounter order, you can use `forEachOrdered`, though this may reduce parallel gains and still does not guarantee callbacks run on a single thread:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.parallel().forEachOrdered(System.out::println);
}
~~~

**Benchmark realistically before choosing `parallel()`.** For files on slow disks or very lightweight per-line processing, splitting/merging overhead can outweigh any benefit. Do not mutate a shared `ArrayList` from `parallel().forEach(list::add)`; use `collect` and side-effect-free processing.

## 10. Files Can Change While Being Read: No Free Snapshot

The Javadoc specifies that **the file should not be modified during execution of the terminal stream operation**; if modified, the result of the terminal operation is **undefined**. Do not assume the stream automatically synchronizes, snapshots, or "tails" appended bytes.

Common scenarios:

- Service A creates `Files.lines` on a log file while Service B keeps appending.
- An ETL system reads from a file that is only half-written.
- A file in a shared directory is renamed/replaced during reading.
- A network file system modifies content from outside the process.

If accurate results are required, read **files that have finished writing and been published intact** (e.g., via writing a temp file then renaming appropriately for the filesystem/provider), or apply a snapshot/versioning/locking mechanism at the proper system layer. Do not conclude that just because `Stream<String>` was created, the data is a frozen snapshot at open time.

## 11. Performance and Memory Limits

`Files.lines` is usually well suited for large files when the task can process lines sequentially:

~~~java
long warningCount;
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    warningCount = lines.filter(s -> s.startsWith("WARN ")).count();
}
~~~

Avoid steps that store all lines when only counts or aggregations are needed:

~~~java
// Consumes RAM proportional to total line count:
List<String> all;
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    all = lines.collect(Collectors.toList());
}
~~~

If frequency statistics are needed, `collect(groupingBy(..., counting()))` retains the keys and required state; memory depends on the number of keys. If the number of keys is unbounded or huge, consider chunked processing, a database, external aggregation, or a dedicated streaming system.

**Line length limits**: a file containing a single multi-gigabyte line still causes memory pressure even though `Files.lines` is lazy. For untrusted input, enforce limits on total bytes/file size, per-record length, timeouts, line counts, queue capacity, and abort policies aligned with security goals.

**Do not decode with a "lenient" charset just to force success** if the content is financial data or critical imports. A malformed byte should be detected and handled according to policy rather than silently replaced in a way that makes data unrecoverable.

## 12. Paths and Security Considerations

`Path` is an external system resource parameter, not a trusted string. If a file path comes from a user:

- Restrict valid readable directories; guard against path traversal (`..`), symbolic links, and changes between validation and open.
- Use an allowed root directory, normalize the path, and verify against real filesystem policies; merely checking `normalize().startsWith(root)` can be insufficient against symlinks/races.
- Do not log sensitive contents, secrets, or entire files just for debugging.
- Files on network shares can disconnect mid-read, so handle `UncheckedIOException`.
- Do not delete/overwrite the input file while the stream is still reading.

In multi-tenant applications, **enforce permissions at both the business and filesystem layers**; a syntactically valid path does not mean the user is authorized to read it.

## 13. Standalone Java Program: Testing Charset, Newlines, BOM, and Both Error Types

Create file **`FilesLinesCharsetDemo.java`**. The program uses current APIs and is Java 8 compatible; the example compile command targets JDK 17. To avoid depending on an external file, the program **creates a temporary directory and test data files itself**, then deletes them in `finally`. It verifies 11 conditions via `check(...)`, and the final line `all checks passed` is printed only when every check succeeds.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FilesLinesCharsetDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("files-lines-demo-");
        Path utf8 = dir.resolve("utf8.txt");
        Path latin1 = dir.resolve("latin1.txt");
        Path malformed = dir.resolve("malformed.txt");
        Path bom = dir.resolve("bom.txt");
        try {
            String text = "  táo  \r\ncam\n\nnho\r";
            Files.write(utf8, text.getBytes(StandardCharsets.UTF_8));
            List<String> lines;
            try (Stream<String> input = Files.lines(utf8, StandardCharsets.UTF_8)) {
                lines = input.collect(Collectors.toList());
            }
            System.out.println("utf8 line count: " + lines.size());
            System.out.println("utf8 first: <" + lines.get(0) + ">");
            System.out.println("utf8 blank at index 2: " + lines.get(2).isEmpty());
            System.out.println("utf8 last: <" + lines.get(3) + ">");

            long nonBlank;
            try (Stream<String> input = Files.lines(utf8, StandardCharsets.UTF_8)) {
                nonBlank = input.map(String::trim).filter(s -> !s.isEmpty()).count();
            }
            System.out.println("nonblank after trim: " + nonBlank);

            String defaultFirst;
            try (Stream<String> input = Files.lines(utf8)) {
                defaultFirst = input.findFirst().orElse("");
            }
            System.out.println("default charset UTF-8 agrees: " +
                    defaultFirst.equals(lines.get(0)));

            List<String> orderedParallel;
            try (Stream<String> input = Files.lines(utf8, StandardCharsets.UTF_8)) {
                orderedParallel = input.parallel()
                        .map(String::trim)
                        .filter(s -> !s.isEmpty())
                        .collect(Collectors.toList());
            }
            System.out.println("parallel ordered result: " + orderedParallel);

            Files.write(latin1,
                    "café\nfaçade".getBytes(StandardCharsets.ISO_8859_1));
            String latinFirst;
            try (Stream<String> input = Files.lines(latin1, StandardCharsets.ISO_8859_1)) {
                latinFirst = input.findFirst().orElse("");
            }
            System.out.println("Latin-1 correct charset: " + latinFirst);

            boolean wrongCharsetError = false;
            try (Stream<String> input = Files.lines(latin1, StandardCharsets.UTF_8)) {
                input.forEach(s -> {});
            } catch (UncheckedIOException ex) {
                wrongCharsetError = true;
                System.out.println("Latin-1 bytes as UTF-8: " +
                        ex.getCause().getClass().getSimpleName());
            }

            Files.write(malformed, new byte[]{(byte) 0xC3, (byte) 0x28, (byte) '\n'});
            boolean malformedError = false;
            try (Stream<String> input = Files.lines(malformed, StandardCharsets.UTF_8)) {
                input.count();
            } catch (UncheckedIOException ex) {
                malformedError = true;
                System.out.println("invalid UTF-8: " +
                        ex.getCause().getClass().getSimpleName());
            }

            Files.write(bom, new byte[]{(byte) 0xEF, (byte) 0xBB, (byte) 0xBF,
                    (byte) 'A', (byte) '\n', (byte) 'B'});
            String firstBom;
            try (Stream<String> input = Files.lines(bom, StandardCharsets.UTF_8)) {
                firstBom = input.findFirst().orElse("");
            }
            System.out.println("UTF-8 BOM remains in first line: " +
                    (!firstBom.isEmpty() && firstBom.charAt(0) == '\uFEFF'));

            boolean missingOpen = false;
            try (Stream<String> input = Files.lines(
                    dir.resolve("missing.txt"), StandardCharsets.UTF_8)) {
                input.count();
            } catch (NoSuchFileException ex) {
                missingOpen = true;
                System.out.println("missing at open: NoSuchFileException");
            }

            check(lines.size() == 4, "terminators");
            check(lines.get(0).equals("  táo  "), "UTF-8");
            check(lines.get(2).isEmpty(), "blank lines");
            check(lines.get(3).equals("nho"), "final terminator");
            check(nonBlank == 3L, "filter");
            check(defaultFirst.equals(lines.get(0)), "default UTF-8");
            check(orderedParallel.equals(Arrays.asList("táo", "cam", "nho")),
                    "encounter order");
            check(latinFirst.equals("café"), "Latin-1 decoding");
            check(wrongCharsetError && malformedError, "strict decoding");
            check(!firstBom.isEmpty() && firstBom.charAt(0) == '\uFEFF',
                    "UTF-8 BOM handling");
            check(missingOpen, "missing file");
            System.out.println("all checks passed");
        } finally {
            for (Path file : Arrays.asList(utf8, latin1, malformed, bom)) {
                Files.deleteIfExists(file);
            }
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Run commands:

~~~bash
javac --release 17 -encoding UTF-8 FilesLinesCharsetDemo.java
java FilesLinesCharsetDemo
~~~

**Stdout verified on JDK 17:**

~~~text
utf8 line count: 4
utf8 first: <  táo  >
utf8 blank at index 2: true
utf8 last: <nho>
nonblank after trim: 3
default charset UTF-8 agrees: true
parallel ordered result: [táo, cam, nho]
Latin-1 correct charset: café
Latin-1 bytes as UTF-8: MalformedInputException
invalid UTF-8: MalformedInputException
UTF-8 BOM remains in first line: true
missing at open: NoSuchFileException
all checks passed
~~~

**Explanation by result group:**

1. Four lines are read even though the file mixes CRLF, LF, two consecutive LFs, and CR; line terminators are not retained in the `String` elements. Whitespace around `"  táo  "` is preserved.
2. The blank line at index 2 exists in the data. Only the pipeline with `trim + filter` reduces the result to 3 non-empty lines.
3. `Files.lines(path)` uses UTF-8 by default, so it yields the same accurate first line when the file is actually UTF-8.
4. The `parallel()` pipeline with `collect(toList())` produces a `List` in encounter order; do not infer from this `List` that the `map` callbacks ran in line order.
5. The Latin-1 file with `café` reads properly with `ISO_8859_1`; forcing the same bytes as UTF-8 causes a decoding error during traversal. The malformed UTF-8 file triggers the same kind of cause.
6. The BOM in the UTF-8 test file appears at the beginning of the first line on the tested JDK; if an import accepts BOMs, have an explicit policy instead of assuming automatic removal.
7. A non-existent file throws `NoSuchFileException` at the open step on the tested provider; other providers may throw an appropriate `IOException` subclass for the situation.
8. The 11 final checks verify charset, line endings, blank lines, ordered parallel output, BOM detection, and distinguishing open errors from decoding errors.

The program uses `Files.createTempDirectory`/`Files.write` to create independent inputs and deletes them in `finally`. If the program is forcibly terminated before cleanup, temporary files may remain; in a real system, establish a proper cleanup policy. Do not replace `finally` with an assumption that the filesystem auto-deletes immediately when the JVM exits.

## 14. Applied Example: Large Log Statistics with a Specific Charset

Suppose a UTF-8 file has text log lines:

~~~text
INFO  started
WARN  slow query
INFO  finished
WARN  retry
~~~

To count warnings without loading the whole file:

~~~java
static long countWarnings(Path logFile) throws IOException {
    try (Stream<String> lines =
            Files.lines(logFile, StandardCharsets.UTF_8)) {
        return lines.filter(s -> s.startsWith("WARN ")).count();
    }
}
~~~

When the file opens and bytes are valid, the result from the example data is `2`. If reading fails, propagate the error or apply an explicit fail/retry policy; do not take a partial line count and report it as the final total.

Counting lines containing multiple keywords in a single pass can use a clear collector or accumulator; avoid calling `Files.readAllLines` just to find a few keywords. If the log is being written continuously, `Files.lines` **does not provide `tail -f`** or a consistent snapshot: read finished files or use a dedicated log-ingestion mechanism.

## 15. Common Mistakes and How to Fix Them

| Mistake | Cause/consequence | How to handle |
| --- | --- | --- |
| Using `Files.lines` without closing the stream | File handle remains open | `try-with-resources` |
| Thinking `count()` closes the file automatically | Terminal op does not replace close contract | Close resource block |
| Returning the stream outside a closed `try` | Caller receives a stream whose resource is gone | Process inside, or define ownership clearly |
| Thinking `Files.lines(path)` uses the machine default charset | The API actually specifies UTF-8 | Understand the overload and pass UTF-8 for explicit contracts |
| Using UTF-8 to read a Latin-1 file | Can cause malformed input | Choose charset matching the source |
| Using Latin-1 for all files because it rarely errors | Can silently corrupt characters | Validate source and charset |
| Guessing encoding from the `.txt` extension | Filenames do not contain charset | Use metadata/protocol/import policy |
| Assuming UTF-8 BOM is stripped automatically | `U+FEFF` may remain | Test and handle start of file per policy |
| Treating each `\r\n` as two lines | CRLF is a single terminator | Use line-splitting APIs |
| Assuming all Unicode newlines are supported | Javadoc only guarantees specific terminators | Rely on contract and format-aware parsers |
| Expecting returned lines to keep `\n` | `Files.lines` strips terminators | If needed verbatim, use byte/`readString` APIs |
| Automatically calling `trim` on every line | Loses meaningful indentation/whitespace | Trim only when domain permits |
| Filtering out blank lines in a CSV file | Drops valid records | Parse according to format |
| Using `Files.lines` to parse quoted multiline CSV | Logical records differ from physical lines | Use a CSV parser |
| Catching only `IOException` and missing `UncheckedIOException` | Errors during traversal go unhandled | Distinguish open phase and read phase |
| Swallowing decoder errors and returning partial data as complete | Inaccurate reporting | Fail/retry or explicitly mark partial |
| Calling multiple terminal ops on the same stream | Streams are single-use | Reopen or combine computations |
| Using `collect(toList())` on hundreds of GB | RAM grows with output | Aggregate/stream line by line |
| Using `parallel()` and expecting callbacks in order | Scheduling does not guarantee order | Ordered collector/`forEachOrdered` if needed |
| Using `parallel().forEach(sharedList::add)` | Race conditions and unstable ordering | `collect` |
| Using `parallel` on any charset thinking it is always faster | Spliterator may split poorly | Benchmark and check line-optimal charsets |
| Reading a file concurrently with a writer | Operation result is undefined | Snapshot/publish immutable files |
| Not bounding file/line size from untrusted sources | Risk of exhausting memory, disk, or CPU | Quotas and size policies |
| Using `Files.readString` in Java 8 code | API exists only from Java 11 | Stick to Java 8 APIs or raise target |
| Treating `Stream.toList()` as a Java 8 API | Exists only from Java 16 | Java 8 uses `Collectors.toList()` |
| Using `Charset.defaultCharset()` as a business contract | Can vary across environments | Agree on an explicit charset |

## 16. Practice Exercises and Answers

### Exercise 1 — Read and Print UTF-8 Lines

Write code to read `data/users.txt` with UTF-8, print non-empty lines, and ensure the file is closed.

**Answer:**

~~~java
try (Stream<String> lines =
        Files.lines(Paths.get("data", "users.txt"), StandardCharsets.UTF_8)) {
    lines.filter(s -> !s.trim().isEmpty())
         .forEach(System.out::println);
}
~~~

Include imports and handle `IOException`/`UncheckedIOException` in the enclosing method; do not keep the stream for use after the block ends.

### Exercise 2 — Overload Without Charset

Does `Files.lines(path)` on Java 8 use `Charset.defaultCharset()` or UTF-8?

**Answer:** UTF-8, equivalent to `Files.lines(path, StandardCharsets.UTF_8)` per specification. Do not extrapolate this behavior to other APIs.

### Exercise 3 — Count Non-Empty Lines of a Large File

Can you call `Files.readAllLines(...).size()`? How do you avoid keeping the whole `List`?

**Answer:** You can for small files, but reading everything incurs memory cost. For large files, use `try (Stream<String> lines=Files.lines(path,charset)) { return lines.filter(s->!s.isEmpty()).count(); }`. If the business defines "empty" as all whitespace, apply `trim()`/Unicode checks per your rules.

### Exercise 4 — CRLF and the Last Line

How many lines does a file containing `"a\r\nb\n\nc\r"` have?

**Answer:** Four lines: `"a"`, `"b"`, `""`, `"c"`. `\r\n` is recognized as one terminator, and no extra blank line is created at the end.

### Exercise 5 — Latin-1 File

A file contains `café` in ISO-8859-1, but the code reads it with UTF-8. What happens?

**Answer:** During traversal, the Latin-1 byte for `é` can trigger `UncheckedIOException` with `MalformedInputException`; you must choose `StandardCharsets.ISO_8859_1` when that is the actual charset of the source.

### Exercise 6 — Why Is `try-with-resources` Still Needed After `findFirst`?

**Answer:** Because `findFirst()` stopping early has no contract to auto-close the file handle. `Files.lines` returns a resource-backed stream, so it must always be closed after processing.

### Exercise 7 — Distinguishing Exceptions

Do a non-existent file and a file with invalid UTF-8 bytes necessarily throw the same exception at the same point in the code?

**Answer:** No. Open errors are typically `IOException` such as `NoSuchFileException`; read/decoder errors after the method returns the stream can surface as `UncheckedIOException` at the terminal operation or close.

### Exercise 8 — UTF-8 BOM

A file begins with `EF BB BF`. Can you assume `Files.lines` always strips this marker automatically?

**Answer:** No. In the JDK 17 test program, the marker appears as `\uFEFF` at the beginning of the first line. Define a BOM policy for imported data and test decoder behavior; strip only at the start of the file if required.

### Exercise 9 — Parallel and Ordering

Does `Files.lines(path,UTF_8).parallel().forEach(System.out::println)` print in the original line order?

**Answer:** Not guaranteed. For sources with encounter order, to get an ordered result `List` you can use `collect(Collectors.toList())`, while ordered side effects have `forEachOrdered` (which may reduce parallel benefits).

### Exercise 10 — File Modified by a Writer

A writer appends to the file while a terminal operation on `Files.lines` is reading. Can the result be treated as a snapshot at the time `Files.lines` was called?

**Answer:** No. The Javadoc specifies not to modify the file while the terminal operation is running; if modified, the result is undefined. Use a complete-file publishing workflow, snapshots, or an appropriate ingestion architecture.

### Exercise 11 — Java 8 and `Files.readString`

Is it valid for a project compiled with `--release 8` to call `Files.readString(path)`?

**Answer:** No. `Files.readString` was added in Java 11. Java 8 uses `Files.lines`, `Files.readAllLines`, `Files.newBufferedReader`, or `Files.readAllBytes` with explicit decoding depending on the need.

### Exercise 12 — Large File with One Extremely Long Line

Why can `Files.lines` still consume lots of memory even though it is lazy?

**Answer:** A `String` representing an extremely long line must fit in RAM; terminal operations like `collect(toList())` also retain many lines. Enforce file/record limits and choose appropriate handling for untrusted input.

## 17. Pre-Production Checklist

- [ ] Does the file source have an accurate, explicitly specified charset?
- [ ] Are you using `StandardCharsets.UTF_8` or the actual charset provided by the source, not guessing from the OS?
- [ ] If the source uses a BOM, is the keep/strip/reject behavior defined?
- [ ] Are physical lines distinguished from logical format records?
- [ ] Have CRLF/LF/CR markers, blank lines, and the final line been tested?
- [ ] Are `trim`/`filter` applied only when business rules allow dropping whitespace/blank lines?
- [ ] Is `Files.lines` inside `try-with-resources` so the file closes even on short-circuiting?
- [ ] Does the code avoid returning an already-closed stream from a function?
- [ ] Are `IOException` on open and `UncheckedIOException` on traversal/close both handled?
- [ ] Are malformed/unmappable errors prevented from being swallowed into fake partial results?
- [ ] Could the file be modified while reading? If consistency is required, is a publish/snapshot mechanism in place?
- [ ] Do you avoid holding the whole file in RAM when only count/filter/reduce is needed?
- [ ] Are file and line sizes bounded for untrusted sources?
- [ ] If using parallel, have line-optimal charsets been considered and real performance measured?
- [ ] Do you avoid inferring `forEach` callback order from encounter order?
- [ ] Do you avoid mutating shared containers from parallel `forEach`?
- [ ] Are input paths validated, with permissions and symlinks controlled per threat model?
- [ ] Have APIs in the project been checked against the target version (Java 8 vs. Java 11/16+)?
- [ ] Have code samples been compiled, and stdout, Unicode, and exceptions verified in practice?

**Summary:** `Files.lines(path, charset)` enables lazy line-by-line reading with a developer-specified charset, but **the caller must close the stream**. Data sources should explicitly specify UTF-8 or the true encoding; invalid bytes during traversal can become `UncheckedIOException`, and line splitting **does not retain terminators**. Use `try-with-resources`, choose terminal operations appropriate to data volume, pay attention to BOMs and ordering under `parallel`, and do not read a file being modified when consistent results are required.

### Actively Maintained Official Documentation

- [`Files` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `lines(Path,Charset)`, `lines(Path)`, lazy stream, try-with-resources, `UncheckedIOException`, parallel splitting, and comparison with `readAllLines`.
- [`StandardCharsets` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets `UTF_8`, `US_ASCII`, `ISO_8859_1`, `UTF_16`.
- [`Charset` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html): encoding/decoding rules and required charsets.
- [`Stream` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): intermediate/terminal operations, encounter order, close, and single-use streams.
- [`UncheckedIOException` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html): wrapper for `IOException` during stream operations.
- [`BufferedReader` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html): `readLine` and `lines`, reader resource requiring close.