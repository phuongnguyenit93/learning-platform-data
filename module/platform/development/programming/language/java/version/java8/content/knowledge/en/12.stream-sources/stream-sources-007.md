# BufferedReader.lines and Files: Creating Streams from Text Files in Java

**Java Streams can ingest data directly from a file or a `BufferedReader`** instead of loading all contents into a `List` first. Two foundational APIs, introduced in **Java 8** and still used in modern Java, are:

- **`BufferedReader.lines()`**: returns a `Stream<String>` reading *remaining lines* from an **already existing reader**. Whoever creates/holds the `BufferedReader` is responsible for managing the reader's lifecycle.
- **`Files.lines(Path)` / `Files.lines(Path, Charset)`**: opens the file at `Path` and returns a `Stream<String>` reading lines **lazily**. The Stream **keeps the file open**, so the stream itself must be closed, best done with **try-with-resources**.

Both feed data into `filter`, `map`, `limit`, `count`, `collect`, etc., yet **resource ownership**, **where charset is chosen**, **exceptions**, and **parallel splitting capability** differ. Understanding these points helps process large files, prevent file descriptor leaks, and avoid mistaking stream creation for having already read the file.

This lesson belongs to **Stream Sources**. The rules below remain applicable today; APIs added after Java 8 are clearly marked. The hands-on program uses **JDK 17+**, creates and cleans up temporary files, and compiles/runs with deterministic stdout.

## 1. Data Flow Overview

~~~text
                  TEXT FILE
                      |
       +--------------+----------------+
       |                               |
 Files.lines(path, UTF_8)      Files.newBufferedReader(path, UTF_8)
       |                               |
 Stream<String>                BufferedReader reader
       |                               |
       |                         reader.lines()
       |                               |
       +---------------+---------------+
                       |
             Stream<String> of lines
                       |
         map / filter / limit / ...
                       |
            terminal operation
           collect / count / reduce
                       |
                    RESULT
~~~

**"Lazily"** means the Stream object normally builds the pipeline first; fetching data happens when a terminal operation consumes elements. It **does not** mean the file has not been opened: `Files.lines(...)` opens the file resource when called and returns a stream holding a reference to that file. Therefore, even a created stream that goes unused still needs to be closed.

### Quick Comparison Table

| Criterion | `BufferedReader.lines()` | `Files.lines(Path, Charset)` |
| --- | --- | --- |
| What exists before the call? | An already-opened `BufferedReader` | A `Path` and charset |
| What is produced? | `Stream<String>` of remaining lines | `Stream<String>` of lines in the file |
| When are lines read? | During the terminal operation | Lazily as the stream is consumed |
| Resource ownership | **Caller must close the reader** | **Caller must close the stream** |
| Standard closing pattern | `try (BufferedReader r = ...) { r.lines()... }` | `try (Stream<String> s = Files.lines(...)) { ... }` |
| Charset | Already decided when reader was created | Pass `Charset` or use default UTF-8 overload |
| Since Java | 8 | 8 |
| I/O exception while reading | Typically wrapped in `UncheckedIOException` by stream operation | Read errors after opening are wrapped in `UncheckedIOException` |
| Error when opening | Depends on reader creation, typically `IOException` | `Files.lines` can throw `IOException` |
| Parallel work splitting | Spliterator is typically hard to split efficiently | Can split better with certain charsets like UTF-8 on current implementations |
| Can use non-file sources? | Yes, via a reader from socket/stream/string depending on context | Opens only from file `Path` |
| Need reader for separate `readLine`? | Reader can be used, but **do not interleave while stream executes** | Does not expose a separate `BufferedReader` to the caller |

**Key takeaway:** When you already have a `BufferedReader` from another I/O workflow, `reader.lines()` is convenient. When you only have a file path and want a line pipeline, `Files.lines(path, charset)` is usually the concise starting point matching your intent.

## 2. How Does `BufferedReader.lines()` Work?

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    long count = reader.lines()
            .filter(line -> !line.isEmpty())
            .count();
    System.out.println(count);
}
~~~

This is an **illustrative snippet inside a method**, requiring imports `java.io.BufferedReader`, `java.nio.file.*`, `java.nio.charset.StandardCharsets`, and a valid `path` declaration. `Files.newBufferedReader` opens a reader with the specified charset; `reader.lines()` creates a Stream source from that reader.

Per the `BufferedReader.lines()` API:

1. Elements are the **remaining lines of text** from the reader's current position.
2. The Stream is populated **lazily**; reading occurs when requested by the terminal operation.
3. While the terminal operation is executing, **do not operate on the reader directly**; if you do, the result is undefined.
4. After the terminal operation, **there is no guarantee the reader sits at a specific character/line position** for speculative further `readLine()` calls.
5. If an I/O error occurs while the Stream reads from the reader, the exception is wrapped in **`UncheckedIOException`** at the operation triggering the read.

### Who Closes `BufferedReader`?

**The owner of the reader must close the reader.** The `BufferedReader.lines()` contract does not state that finishing a terminal operation or calling `Stream.close()` automatically closes the underlying reader. Therefore, do not write:

~~~java
// Do not: lifecycle of reader is not explicitly managed.
BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
reader.lines().forEach(System.out::println);
// reader is not guaranteed to be closed.
~~~

This is an **anti-pattern**, not recommended complete code. Use try-with-resources for `BufferedReader`:

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    reader.lines()
          .map(String::trim)
          .filter(line -> !line.isEmpty())
          .forEach(System.out::println);
}
~~~

`reader.close()` is called upon exiting the try block, even if an exception occurs. This reflects **reader ownership**; if you wrap a reader around a stream/socket owned by another component, clarify who has authority to close the underlying resource to avoid unintended premature closing.

### Can `readLine()` Be Mixed with `lines()`?

Not concurrently **during the Stream's terminal operation**:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    Stream<String> lines = reader.lines();

    // DO NOT do this inside an active callback:
    // lines.forEach(line -> System.out.println(reader.readLine()));

    long count = lines.count();
}
~~~

The comment illustrates an **invalid operation under the contract**: the reader is interfered with while the stream consumes it. Additionally, `reader.readLine()` throws checked `IOException`, so such a direct lambda also runs into checked-exception handling issues.

Once a stream has read from it, relying on "the reader definitely still has n lines left" is unsafe because implementations may buffer ahead. If multiple independent analysis passes are needed, **reopen the reader/create a new stream**. Streams in general are **single-use**; never execute multiple terminal operations on the same stream.

## 3. `Files.lines`: Lines from `Path` with Stream Lifecycle

Pattern to remember:

~~~java
Path path = Paths.get("data.txt");

try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines
            .map(String::trim)
            .filter(line -> !line.isEmpty())
            .count();
    System.out.println("nonEmpty=" + count);
}
~~~

This snippet sits inside a method declaring `throws IOException` or a `catch`, requiring appropriate imports. `Files.lines` **opens the file** and returns a Stream representing its lines. When the try block exits, `Stream.close()` closes the file source held by the Stream.

Two overloads:

~~~java
Files.lines(path);                         // Defaults to UTF-8
Files.lines(path, StandardCharsets.UTF_8); // Explicitly specifies UTF-8
~~~

`Files.lines(Path)` is equivalent to reading with **UTF-8**, independent of the OS/JVM default charset. If the file uses another charset, pass the actual `Charset` using the two-argument overload, such as `StandardCharsets.ISO_8859_1`.

**Do not assume "uses platform default encoding"** and run into bugs with files created under other conventions. In modern systems, specifying encoding explicitly at data I/O boundaries is good practice. When handling BOMs, corrupted bytes, or Unicode normalization, design a dedicated decoding policy; `Files.lines` is not a universal text-format parser.

### Why Must You Close the Stream Even After `count()`?

A terminal operation such as `count()` **does not replace `close()`**. The Stream holds a reference to an opened file; resource-backed streams do not close automatically merely because a terminal operation finished. This differs from streams backed by `List` or `Stream.of(...)`, which normally hold no file handles.

Wrong:

~~~java
long count = Files.lines(path).count();
// Does not guarantee the file is closed promptly.
~~~

Right:

~~~java
long count;
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    count = lines.count();
}
~~~

**Important:** never return a file-backed `Stream<String>` that has already been closed from a method for another caller to consume:

~~~java
// BROKEN LIFECYCLE:
static Stream<String> broken(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines;
    }
}
// Caller receives an already-closed stream.
~~~

If an API must return a Stream, document that the caller owns and must close it, for example:

~~~java
static Stream<String> openLines(Path file) throws IOException {
    return Files.lines(file, StandardCharsets.UTF_8);
}
~~~

This is a valid fragment inside a class, though the API should clearly state **caller must close**; use try-with-resources at the call site. Unless transferring ownership is necessary, **it is better to process the data inside the scope** and return materialized results.

## 4. Distinguishing Lazy Stream Reading from Eager List Reading

`Files.readAllLines(path, charset)` reads contents into a `List<String>` before returning:

~~~java
List<String> lines =
        Files.readAllLines(path, StandardCharsets.UTF_8);
int count = lines.size();
~~~

Meanwhile:

~~~java
long count;
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    count = lines.count();
}
~~~

| Option | Memory | Resource | Result contract |
| --- | --- | --- | --- |
| `Files.readAllLines` | Holds all lines in a List | File is closed inside the operation | Resulting List ready for repeated reads |
| `Files.lines` + terminal reduction | Can retain little data if pipeline/reduction allows | Must close Stream | Single lazy pass through pipeline |
| `BufferedReader.lines` | Can process incrementally from reader | Must close reader | Single Stream source from reader position |
| `Files.lines(...).collect(toList())` | Result still holds all lines in List | Must close Stream | Still yields an eager result after collect |

**Laziness does not mean the program always uses little RAM.** If you call `collect(Collectors.toList())` to store the entire file, you still need memory proportional to line count/data size. Stream advantages shine with terminal operations that aggregate into sums/counts, short-circuit early, process line-by-line, or filter down stored data.

If a file is small and callers need repeated random access by index, `Files.readAllLines` is simpler and more suitable. For large files or continuous inputs, `Files.lines` often avoids buffering all data — though this depends on the specific pipeline. Stages like `sorted()` can still buffer substantially.

### `Files.readString` and `String.lines` Are Not Java 8

Added in **Java 11**:

~~~java
String content = Files.readString(path, StandardCharsets.UTF_8);
Stream<String> lines = content.lines();
~~~

`Files.readString` reads the whole file into a single string; `String.lines()` is a Stream over data **already in memory**, holding no direct file handle. Both are valid options for small inputs when the whole string is meaningful to business logic. If the project targets Java 8, **do not use** these two Java 11 methods.

Do not equate `String.lines()` and `Files.lines()` in terms of **ownership**: String is an in-memory object; `Files.lines` holds an open file.

## 5. How Lines Are Split and Retained

`BufferedReader.readLine()` and `Files.readAllLines` recognize standard line terminators:

- LF: `\n`.
- CR: `\r`.
- CRLF: `\r\n`.

A resulting line string does not contain the line-termination characters. In the example:

~~~text
Lan,12
Binh,7

An,21
~~~

once read, the blank line between `Binh` and `An` is an empty string `""`. Do not confuse an empty line with `null` (the end-of-file sentinel returned by `readLine()`).

Example pipeline removing blank lines and comments:

~~~java
List<String> data;
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    data = lines
            .map(String::trim)
            .filter(line -> !line.isEmpty())
            .filter(line -> !line.startsWith("#"))
            .collect(Collectors.toList());
}
~~~

The steps are clear: **trim surrounding whitespace → drop empty lines → drop comments → collect valid lines**. This is text filtering, **not proper CSV parsing**. If a file is CSV with quotes, embedded commas, or newlines inside quoted fields, one line does not equal one record and a real CSV parser is needed.

### Caution with Trailing Newlines

A file ending with a standard trailing newline **does not necessarily produce an extra empty string element** at the end just because of the final terminator. However, **an actual blank line** between two terminators is still represented. Test specifically against your application's format if distinguishing trailing blank lines matters. If you must preserve **exact bytes and line-ending styles** (CRLF vs. LF), `lines()` is unsuitable because it **strips terminators**; read byte/character streams with a specialized parser.

### `trim` and `strip` Are Not Identical

In Java 8 examples, `String.trim()` is used to strip ordinary whitespace. Since Java 11, `String.strip()` handles whitespace via `Character.isWhitespace`, which is often better for Unicode whitespace but not strictly identical to `trim()`. Choose according to your data contract and target JDK; do not swap them casually in applications handling international text.

## 6. Exceptions: Separating "Opening the File" from "Reading While the Stream Runs"

A trap of lazy I/O is exception timing.

### When Opening `Files.lines`

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    System.out.println(lines.count());
} catch (IOException ex) {
    System.err.println("Failed to open/close file: " + ex.getMessage());
}
~~~

This is an **illustrative pattern**. `Files.lines` declares `throws IOException` when opening the file; `try-with-resources` also ensures closing upon leaving the block. However, read errors **after opening** do not necessarily surface directly as checked `IOException`.

### When the Terminal Operation Reads Data

The Javadoc specifies that I/O errors occurring while fetching lines after the stream is created, or corresponding charset decoding errors, are wrapped into `UncheckedIOException` thrown from the operation triggering the read.

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
} catch (UncheckedIOException ex) {
    System.err.println("Read/decode error after opening: " + ex.getCause());
} catch (IOException ex) {
    System.err.println("File open error: " + ex);
}
~~~

To run this fragment, import `java.io.*`, `java.nio.file.*`, and `java.util.stream.*`. In real applications, choosing to log, return an error to the caller, or retry depends on storage type, idempotency, and integrity of already-processed items.

With `BufferedReader.lines()`, an `IOException` occurring while the Stream reads from the reader is likewise wrapped in `UncheckedIOException`. `reader.lines()` itself does not declare checked `IOException`, enabling callbacks to fit Stream functional interfaces, without eliminating runtime I/O failures.

### Do Not Swallow `UncheckedIOException`

Never write a pipeline that returns partial results while silently dropping errors if the application requires complete data. For instance, summing revenue from a file: if I/O fails halfway through, the partial total **must not** be treated as the full total. If partial-results semantics are wanted, state them explicitly and persist appropriate checkpoints/diagnostics.

### Malformed Input / Charset

If a UTF-8 file contains invalid bytes, processing in `Files.lines(path, UTF_8)` can trigger `UncheckedIOException` when the terminal operation decodes them. `Files.readAllLines` is an eager read so it can report `IOException` directly during that call. Do not assume all decode errors manifest identically across APIs.

Use an explicit charset, validate data sources, and specify an error policy. **Never silently switch to another charset** inside a catch block to "fix" a file without format evidence, as that can silently corrupt data.

## 7. Choosing `Files.newBufferedReader` + `lines` When You Need Reader Control

`Files.newBufferedReader(path, charset)` opens a buffered reader. You can then use both `readLine()` and `lines()`, provided **you do not mix operations while a terminal operation is executing**.

A valid use case is reading a header line **first** and then streaming only the remaining lines:

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String header = reader.readLine();
    if (header == null) {
        throw new IllegalArgumentException("Empty file");
    }

    long dataLines = reader.lines()
            .filter(line -> !line.trim().isEmpty())
            .count();
    System.out.println("header=" + header + ", dataLines=" + dataLines);
}
~~~

This is a fragment inside a method declaring `throws IOException`. `readLine()` consumes **exactly one line before** the Stream is created and run. `lines()` supplies only the **remaining** lines. After the Stream finishes, the try block closes the reader; do not rely on internal reader position afterward.

If you need to parse headers and data in a complex format, use a dedicated parser; the pattern above only illustrates simple line-based file handling.

### `BufferedReader.lines` Works with Non-File Sources Too

A `BufferedReader` can wrap any `Reader`, for example:

~~~java
try (BufferedReader reader =
         new BufferedReader(new StringReader("red\nblue\n"))) {
    reader.lines().forEach(System.out::println);
}
~~~

This is a **self-contained snippet inside a method** with `java.io.*` imports. `StringReader` holds no file handle, yet illustrates that `BufferedReader.lines` can read from any `Reader`. When the underlying source is a socket, HTTP response stream, or pipe, responsibility for closing the underlying resource must be strictly defined.

**Distinction:** `Files.lines` always works with a file path, not an arbitrary `InputStream`. If you already have an `InputStream`, wrap it with `InputStreamReader` using an explicit charset and `BufferedReader`, managing resource ownership properly.

## 8. `Files` Provides Other Stream Sources Too

"Files" in the title does not mean only `Files.lines`. Java NIO.2 offers filesystem Stream factories:

| API | Stream element | Use case |
| --- | --- | --- |
| `Files.lines(path)` | `String` | Lines of a text file |
| `Files.list(dir)` | `Path` | Direct entries inside a directory |
| `Files.walk(start)` | `Path` | Traverse directory tree, including the starting path |
| `Files.walk(start, maxDepth)` | `Path` | Limit tree traversal depth |
| `Files.find(start, maxDepth, matcher)` | `Path` | Walk tree and filter using attributes |
| `Files.readAllLines(path)` | **`List<String>`, not a Stream directly** | Small files where all lines fit in RAM |

`Files.list`, `walk`, and `find` create Stream sources **backed by directory resources**, so they also require **try-with-resources**, just like `Files.lines`.

Example listing direct child entries:

~~~java
try (Stream<Path> children = Files.list(dir)) {
    List<String> names = children
            .map(path -> path.getFileName().toString())
            .sorted()
            .collect(Collectors.toList());
    System.out.println(names);
}
~~~

`Files.list` **is non-recursive**. For all levels, use `Files.walk`; for bounded depth, `Files.walk(dir, 1)` includes "the starting directory and entries one level deep," rather than only children excluding root. Filesystem providers may have specific restrictions/rules; `Files.walk` encountering an I/O error during traversal can throw `UncheckedIOException`.

### `Files.find` / `Files.walk` and Performance

`Files.find(start, maxDepth, matcher)` takes a predicate inspecting both `Path` and `BasicFileAttributes`, helpful for filtering by file type/size without opening file contents. Still, **do not read contents of millions of files using an unbounded parallel stream** when file descriptors, disk throughput, or permissions are constrained. Design batching/resource budgets and explicit error handling.

### When You Need "Lines Across Multiple Files"

You can obtain `Path`s from `Files.list` and open `Files.lines` per file; however, a pipeline like:

~~~java
try (Stream<Path> paths = Files.list(dir)) {
    paths.flatMap(path -> {
        try {
            return Files.lines(path);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }).forEach(System.out::println);
}
~~~

is an **advanced illustrative pattern**. `flatMap` in the Stream API closes each mapped stream once consumed/closed per contract, while the outer pipeline must still close the directory stream. In real code, **filter for regular files** (avoiding directories or unwanted symlinks), define per-file error handling, charset, ordering, cancellation, and risks of opening too many resources simultaneously.

A straightforward loop with separate try-with-resources per file is often better when complex I/O policies apply:

~~~java
try (Stream<Path> paths = Files.list(dir)) {
    List<Path> files = paths
            .filter(Files::isRegularFile)
            .sorted()
            .collect(Collectors.toList());

    for (Path file : files) {
        try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
            lines.forEach(System.out::println);
        }
    }
}
~~~

This is a practical fragment (requiring imports, `dir`, and `throws IOException`), illustrating nested resource scopes: the directory Stream closes in the outer block, and each file Stream closes after one pass. If the file listing is enormous, `collect(toList())` here could use significant memory; choosing direct traversal requires balancing I/O/resources and checked-exception handling.

## 9. Parallel Streams: Not All File Sources Split Equally Well

From a caller's perspective:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long matches = lines.parallel()
            .filter(line -> line.contains("ERROR"))
            .count();
}
~~~

The syntax is valid, but **parallel is not always faster than sequential**. With I/O and decoding, throughput may be bottlenecked by disk, file size, charset, or `Spliterator` splitting.

Per modern Java `Files.lines(Path, Charset)`, implementations may support efficient splitting for "line-optimal" charsets such as **UTF-8, US-ASCII, and ISO-8859-1**. With some other charsets, the spliterator may split poorly, similar to sources from `BufferedReader.lines()`.

**Still, this is an implementation detail mentioned in documentation, not a guarantee that parallel runs always improve latency.** Benchmark against your actual files, filesystem, charset, line sizes, and workload. Functions passed to `map`/`filter` must also avoid interfering with the source or depending on mutable external state.

### What Happens to Order?

If the line-reading pipeline has an encounter order, operations such as `collect(Collectors.toList())` can preserve result order while the stream remains ordered; however, callbacks executed by `parallel` do not necessarily run in exact line order. Do not write audit logs using `parallel().forEach(...)` expecting output in file line order.

If output order truly matters, use sequential processing or `forEachOrdered` while understanding its cost. If the goal is merely computing count, sum, or grouping from stateless functions, many reductions parallelize cleanly per contract; still verify correctness and benchmark.

## 10. Risks of Large Files, Mutating Files, and Data Stability

### Streams Do Not Snapshot Files

`Files.lines` and `BufferedReader.lines` supply data read from the source over time. If the file is modified while the terminal operation is running, **there is no guarantee of a consistent snapshot**. For `Files.lines`, documentation advises against modifying file contents during terminal execution; if modified, results are undefined.

When fixed data is required:
- Coordinate with writers using file naming/atomic rename or a proper publication contract.
- Read from an immutable finalized copy/version.
- Use locking/transactional storage when the environment demands it.
- Retry if file mutation or incomplete data is detected, without silently swallowing errors.

**Do not** attempt to solve this merely by switching from `Files.lines` to `Files.readAllLines` if writers are still modifying the file concurrently while reading; eager reading does not automatically provide an atomic snapshot.

### Large Streams Can Still Produce Large Datasets

Example:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    List<String> all = lines.collect(Collectors.toList());
}
~~~

The result retains every line in a List — consuming just as much memory as `readAllLines`. With large files, if you only need to count valid lines:

~~~java
long validCount;
try (Stream<String> lines = Files.lines(path)) {
    validCount = lines.filter(line -> !line.isEmpty()).count();
}
~~~

This avoids holding every line in a List just to count them. Still, never claim O(1) memory for every pipeline: `sorted`, `distinct`, `groupingBy`, or accumulating collectors retain state.

### Reading Files Outside Trusted Boundaries

If `Path` comes from user input, perform proper access validation and canonicalization/capability checks to prevent path traversal, opening unauthorized paths, or following unintended symlinks. `Files.lines` **does not enforce business access policies**. For large logs/CSVs from untrusted sources, cap file size, line count, line length, charset, and processing budget.

A single gigantic line can still exhaust memory even though the file is streamed lazily, because one `String` element represents **an entire line**. If hard byte/character limits are needed or multi-gigabyte records are possible, use a chunked Reader/parser instead of assuming `lines()` bounds each line.

## 11. Complete Runnable Java 17 Program

This program creates a temporary directory and UTF-8 file, exercises `Files.lines` with an explicit charset, `BufferedReader.lines`, the default UTF-8 overload, `Files.readAllLines`, `Files.list`, and `Files.walk`, then cleans up resources in `finally`. Printing only the **file name** rather than the temporary path keeps stdout deterministic across machines.

Save as **FileLineSourcesDemo.java**:

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

public class FileLineSourcesDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("line-stream-demo-");
        Path file = dir.resolve("records.txt");
        try {
            Files.write(file, Arrays.asList(
                    "# inventory", " Lan,12 ", "Binh,7", "", "An,21"),
                    StandardCharsets.UTF_8);

            try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
                List<String> rows = lines.map(String::trim)
                        .filter(line -> !line.isEmpty() && !line.startsWith("#"))
                        .collect(Collectors.toList());
                System.out.println("rows=" + rows);
            }

            try (BufferedReader reader =
                         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                long count = reader.lines().map(String::trim)
                        .filter(line -> !line.isEmpty() && !line.startsWith("#"))
                        .count();
                System.out.println("bufferedRows=" + count);
            }

            try (Stream<String> lines = Files.lines(file)) {
                System.out.println("utf8Default=" + lines.count());
            }

            List<String> eager = Files.readAllLines(file, StandardCharsets.UTF_8);
            System.out.println("eagerLines=" + eager.size());

            try (Stream<Path> children = Files.list(dir)) {
                List<String> names = children
                        .map(path -> path.getFileName().toString())
                        .sorted()
                        .collect(Collectors.toList());
                System.out.println("children=" + names);
            }

            try (Stream<Path> tree = Files.walk(dir, 1)) {
                System.out.println("walkDepth1=" + tree.count());
            }

            System.out.println("checks=PASS");
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Using JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 FileLineSourcesDemo.java
java FileLineSourcesDemo
~~~

Exact stdout **verified by compilation and execution**:

~~~text
rows=[Lan,12, Binh,7, An,21]
bufferedRows=3
utf8Default=5
eagerLines=5
children=[records.txt]
walkDepth1=2
checks=PASS
~~~

### Reading the Output

1. **`rows`:** the file has five lines: comment, Lan line, Binh line, one blank line, An line. `map(String::trim)` and filtering out comments/blanks leave three strings `Lan,12`, `Binh,7`, `An,21`. `List.toString()` places commas between elements; each sample element also contains a comma between name and number, so visually scanning may make it look like more fields — the actual element count is three.
2. **`bufferedRows=3`:** `BufferedReader.lines()` with the same filter rules returns the same data-line count; the reader is closed via try-with-resources.
3. **`utf8Default=5`:** `Files.lines(file)` uses UTF-8 and does not drop any lines before counting, so it sees all five.
4. **`eagerLines=5`:** `Files.readAllLines` reads all lines into a List; element count matches the five lines in the example file.
5. **`children=[records.txt]`:** `Files.list(dir)` lists direct entries as `Path`; mapping extracts the filename, not file contents.
6. **`walkDepth1=2`:** `Files.walk(dir, 1)` includes the root directory itself (depth 0) and the child file (depth 1), totaling two.
7. **`checks=PASS`:** all operations completed normally. The example does not simulate I/O or charset errors; error branches should be tested separately when high reliability is required.

### Note on finally

`finally` deletes the file and then the directory. In a normal demo run, all I/O resources have already closed before deletion, so cleanup succeeds. If opening/closing failed or the environment forbids deletion, `Files.deleteIfExists` can also throw `IOException`. In production tests, use a temporary-file cleanup utility that handles failures/suppressed exceptions per your test framework standards; do not let cleanup errors completely mask the primary failure cause.

## 12. When to Choose Which API?

| Practical requirement | Suggestion | Reason |
| --- | --- | --- |
| Have `Path` to large text file, want filter/count/sum | `try (Stream<String> s = Files.lines(path, cs))` | Lazy source; closes file with stream |
| Already own a `BufferedReader` from elsewhere | `reader.lines()` inside reader's scope | Reuses reader, manages lifecycle at owner |
| Need to read header then stream remaining lines | `reader.readLine()` first, then `reader.lines()` | Reader retains position after read |
| Small file, need multiple reads/index access | `Files.readAllLines(path, cs)` | Eager List, file closes during call |
| Small file, need entire raw text | `Files.readString(path, cs)` (Java 11+) | Returns string; not a line-based stream |
| String already in memory, want lines | `String.lines()` (Java 11+) | Opens no file |
| List direct files in a directory | `Files.list(dir)` | Stream<Path>, non-recursive |
| Walk a directory tree | `Files.walk(start[,depth])` | Stream<Path>, holds resources; must close |
| Walk and check attributes | `Files.find(...)` | Provides matcher and BasicFileAttributes |
| Want exact CRLF/LF and byte preservation | Custom `InputStream`/`Reader` parser | `lines` strips line terminators |
| Need to parse CSV with quoted newlines | CSV parser supporting multiline records | One line is not always one record |
| Encounter malformed charset | Read with right charset and clear error policy | Never silently swap charsets |
| Must read multiple files sequentially | `Files.list` + separate `Files.lines` in its own try | Clear resource scope |

**You should not** parallelize just because you are using a Stream. For simple sequential I/O with mandatory side effects, a `BufferedReader` and a `readLine` loop can still be more accurate and easier to debug than a complex pipeline. Choose the tool fitting the semantics rather than chasing syntax brevity.

## 13. Common Mistakes to Avoid

| Misconception or anti-pattern | Risk | Right approach |
| --- | --- | --- |
| `Files.lines(path).count()` without closing stream | File descriptor stays open | Try-with-resources for `Stream` |
| Assuming `reader.lines()` closes the reader when done | No such guarantee | Try-with-resources for `BufferedReader` |
| Assuming `Files.lines` "only opens the file at terminal" | File opens when `Files.lines` is called | Close stream even if unconsumed |
| Using `-parameters` or compiler flags to fix file I/O errors | Unrelated | Check Path, charset, permissions, resource scope |
| Mixing `readLine` during stream terminal | Interferes with source state | Read header before creating pipeline; never mix concurrently |
| Treating Stream as reusable | `IllegalStateException` in many cases | Create a fresh stream per pass |
| Calling `Files.lines` assuming system default encoding | Default overload is **UTF-8** | Specify charset explicitly or confirm UTF-8 |
| Assuming `readAllLines` always saves RAM | Loads whole file into List | Stream + reduction when full retention is unneeded |
| Assuming `Files.lines(...).collect(toList())` always uses low RAM | Still accumulates everything | Choose terminal operation matching need |
| Treating every line as a complete CSV record | Quoted newlines/commas may appear | Use a CSV parser |
| Assuming `readLine` preserves `\n`/`\r` | Terminators are stripped | Use byte/char parser if exact endings matter |
| Ignoring `UncheckedIOException` | Read errors happen after opening | Catch/handle read and decode failures properly |
| Using `peek` for mandatory audit logging | Stage may be elided by optimization | Separate business side effects |
| Using `parallelStream` on arbitrary files | Can be slower or break ordering | Benchmark, understand splitting & thread safety |
| Failing to close `Files.walk`/`Files.list` | Directory handles held open | Try-with-resources for Path streams |
| Accessing files outside allowed area | Path traversal/symlinks | Constrain paths under security policy |
| Reading a file being actively written expecting a snapshot | Can yield inconsistent data | Finalize immutable snapshot and coordinate writer |
| Returning a Stream after closing inside method | Caller receives unusable stream | Transfer ownership explicitly, or materialize results first |
| Using `String.lines()` and claiming it is Java 8 | API added in Java 11 | Document version or use Java 8 APIs |
| Relying on `Files.list` order | Order is not committed | `sorted()` when name order is needed |
| Using `count()` and assuming side effects in `map` always run | Stream may elide stages irrelevant to count | Never rely on intermediate side effects for business logic |

## 14. Code Review Checklist

1. **Is the source Path or BufferedReader?** Who is responsible for closing?
2. **Does try-with-resources wrap the owned resource?** `Files.lines` -> Stream; `reader.lines` -> Reader.
3. **Is the charset specified?** The `Files.lines(path)` overload uses UTF-8.
4. **Could the data be large?** Are you storing everything in a List or String?
5. **Do terminal operations perform actual I/O?** Exceptions can arrive late.
6. **Is `UncheckedIOException` caught/handled where needed?** Never ignore missing data.
7. **Is `readLine` mixed in while a stream runs?** If so, fix it.
8. **Is a stream reused?** Each pipeline consumes once.
9. **Are you relying on `Files.list` order or parallel callbacks?** Define ordering contracts.
10. **Must blank lines, line terminators, or exact bytes be preserved?** `lines` has limits.
11. **Are you parsing real CSV/JSON/XML?** One line is not necessarily one record.
12. **Could another thread/process be writing the file?** Ensure a consistent source.
13. **Are Paths constrained by access controls?** Guard against symlinks/path traversal.
14. **Are `Files.list`, `walk`, `find` closed?** They hold resources too.
15. **Do unit tests cover empty files, single lines, multiple lines, CRLF, UTF-8, malformed bytes, and I/O failures?** Test realistic cases.
16. **Are APIs compatible with the target JDK?** `Files.lines`/`BufferedReader.lines` are Java 8; `Files.readString`/`String.lines` are Java 11.
17. **Did you benchmark before parallelizing file I/O?** Performance cannot be guessed from syntax.
18. **Do tests verify resources close even when exceptions are thrown?** Test with temporary files/Readers as needed.

## 15. Practice Exercises

1. Write `long countNonBlank(Path file)` using `Files.lines(file, UTF_8)`; close the Stream properly and handle `IOException`.
2. Write the same function taking a caller-owned `BufferedReader`. Under the contract, which method is permitted to close the reader?
3. Create a file containing `"a\nb\n"` and count lines. Why doesn't the final newline necessarily produce an extra empty element?
4. Create a file with a blank line between two data lines, filter with `String::isEmpty`, and count. To also skip whitespace-only lines, what step should be added?
5. Compare `Files.readAllLines` and `Files.lines` on memory/lifecycle, then explain why `Files.lines(...).collect(toList())` still holds all results.
6. Read a header using `BufferedReader.readLine()` before calling `reader.lines()`; verify the stream contains only the remaining lines.
7. Try calling `reader.readLine()` inside a Stream callback and explain the contract violation; keep this anti-pattern out of production code.
8. Create a Latin-1 file with special characters; read it with `Files.lines(path, ISO_8859_1)`. What happens if you decode it incorrectly as UTF-8?
9. Try opening a nonexistent file and verify `Files.lines` can throw checked `IOException`.
10. Write a custom Reader that throws `IOException` after a few lines; observe how `BufferedReader.lines()` wraps it in `UncheckedIOException` when the terminal operation runs.
11. Use `Files.list` to list direct files in a directory sorted by name; contrast with `Files.walk(dir,1)`.
12. For a directory tree with subfolders, use `Files.walk(dir)` filtered by `Files::isRegularFile`, and close the stream.
13. Compare `Files.lines(path).parallel().count()` with the sequential version on sufficiently large data, benchmarking instead of assuming parallel is faster.
14. Use `try (Stream<String> s = Files.lines(path))` and attempt to invoke a terminal operation after the try block closes; explain why this is invalid.
15. Write a method returning a List of valid lines rather than returning a Stream tied to a closed reader. What are the memory/ownership trade-offs?
16. With a log file containing `ERROR` and `INFO`, count `ERROR` lines using `filter` without retaining all lines.
17. Build a test where a writer modifies a file while it is being read: why shouldn't you rely on stable output? How can you take a safe snapshot?
18. When reading CSV with fields containing newlines inside quotes, why can't `Files.lines` reconstruct records by itself? What kind of parser is appropriate?

## 16. Official Documentation Applicable to Modern Java

- [Oracle Java SE 26 — BufferedReader.lines()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html#lines())
- [Oracle Java SE 26 — Files.lines(Path, Charset)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path,java.nio.charset.Charset))
- [Oracle Java SE 26 — Files.lines(Path)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path))
- [Oracle Java SE 17 — Files and NIO.2](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [Oracle Java SE 17 — Stream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Oracle Java SE 17 — UncheckedIOException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/UncheckedIOException.html)
- [Oracle Java SE 17 — AutoCloseable and try-with-resources](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html)

**Conclusion:** `BufferedReader.lines()` and `Files.lines(...)` both provide **lazy Stream<String> sources** for processing lines of text in Java. **The decisive difference** is ownership: with `BufferedReader.lines()`, close **the reader**; with `Files.lines()`, close **the stream**. Pick the right charset, expect `UncheckedIOException` to surface late, avoid overusing parallel, and never treat `lines()` as a complex format parser or an immutable snapshot. Used within proper scope and contracts, both APIs remain practical tools in modern Java.
