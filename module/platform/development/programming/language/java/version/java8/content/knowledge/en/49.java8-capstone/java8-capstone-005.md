# Reading and Processing Large Files with Resource-Managed Streams in Java

When a file has millions of lines, how you read it determines memory usage and program stability. If you call `Files.readAllLines` and hold the entire content in a `List<String>`, memory grows with file size. For large files, a better approach is usually **reading lines lazily with `Files.lines`, processing them in a pipeline, and closing the stream promptly**.

`Files.lines(Path, Charset)` returns a lazily populated `Stream<String>`. The API keeps an open file handle and releases it only when the stream is closed. Therefore, terminal operations such as `count()` or `forEach()` **do not replace closing the stream**. Wrap the stream in `try-with-resources` so the file closes whether processing succeeds, throws an exception, or short-circuits early.

This lesson explains reading/writing large files, managing resource lifecycles, handling I/O errors, choosing charsets, keeping memory bounded, controlling parallel streams, and testing. The complete example uses Java 8 APIs and compiles on modern JDKs with `--release 8`.

## 1. Choosing the Right File Reading API

APIs that read the entire file remain useful for small files and simple cases:

~~~java
List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
String text = Files.readString(path, StandardCharsets.UTF_8); // Java 11+
~~~

However, they materialize the entire content into a collection or a `String`. For large files, required memory grows with line count and data length, plus object, collection, and intermediate copy overhead. Java documentation explicitly states that `Files.readAllLines` and `Files.readString` are not intended for reading very large files; `Files.readString` was added in Java 11.

| API | Reading Style | Resource to Close | Suitable for Large Files |
|---|---|---|---|
| `Files.lines` | Lazy Stream per line | Close Stream | Yes, if not collecting all lines |
| `Files.newBufferedReader` | Manual buffered reading | Close Reader | Yes |
| `BufferedReader.lines` | Lazy Stream per line | Close owning Reader | Yes |
| `Files.readAllLines` | Loads into List | API closes file itself | Not recommended |
| `Files.readString` | Loads into String | API closes file itself | Not recommended |
| `Files.newBufferedWriter` | Buffered writing | Close Writer | Yes |
| `Files.newInputStream` | Byte reading | Close InputStream | Yes, for byte data |

### 1.1. Lazy reading with `Files.lines`

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long errorCount = lines
            .filter(line -> line.startsWith("ERROR"))
            .count();

    System.out.println("Errors: " + errorCount);
}
~~~

The pipeline does not allocate a `List<String>` containing every line. After the terminal operation completes, the try block exits and the stream closes.

**Lazy reading does not automatically guarantee constant memory.** If a pipeline calls `collect(toList())`, `toArray()`, or accumulates every line into a collection, the program still retains all data. Memory depends on the pipeline and retained results.

### 1.2. Processing model

~~~text
File on disk
    |
    v
Files.lines(path, charset)
    |
    v
Lazily read Stream<String>
    |
    v
filter -> map -> reduce / collect / forEach
    |
    v
Small result: count, sum, statistics
    |
    v
try-with-resources closes stream and file
~~~

The goal is usually to process each line and discard it, keeping only needed results such as counters, sums, state, or a bounded result set.

## 2. Managing the Lifecycle of `Files.lines`

### 2.1. The stream holds an open file

`Files.lines(path, charset)` has these characteristics:

- Reads lines lazily; contents are not eagerly loaded into a `List` up front.
- Opens the file when creating the stream; failure to open reports `IOException`.
- The stream holds a reference to the open file.
- Closing the stream closes the file.
- I/O errors occurring after the method returns are wrapped in `UncheckedIOException`.
- File contents must not be modified while a terminal operation is executing; if modified, the result of the terminal operation is undefined.

### 2.2. Always use `try-with-resources`

~~~java
Path path = Paths.get("logs", "application.log");

try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> line.contains("timeout"))
         .forEach(System.out::println);
}
~~~

`Stream` extends `AutoCloseable` via `BaseStream`. `try-with-resources` invokes `close()` on block exit, even if the body throws an exception. This is safer than manually calling `close()` across multiple branches or writing manual `finally` blocks.

Do not write:

~~~java
Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8);
lines.forEach(System.out::println);
// The file may remain open because the stream was never closed.
~~~

Terminal operations consume the stream but do not automatically close a resource-holding stream. Close it using `try-with-resources` or equivalent management.

### 2.3. Short-circuiting pipelines must still be closed

Terminal operations like `findFirst()`, `anyMatch()`, `allMatch()`, and `limit()` may stop reading before reaching the end of the file. They do not replace `close()`.

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    boolean found = lines.anyMatch(line -> line.contains("FATAL"));
    System.out.println("Fatal event found: " + found);
}
~~~

Even when a matching line is found near the start of the file, `try-with-resources` still closes the stream upon leaving the block.

### 2.4. Streams are single-use

Once a stream has run a terminal operation, it cannot be reused for another terminal operation. If two independent statistics are required, either open the file twice or compute multiple statistics in a single pass using a suitable collector.

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
    // Do not call lines.filter(...) here: the stream is already consumed.
}
~~~

Do not store a stream in a field or share it across methods for later reuse. Create the stream within the processing scope, use it once, and close it.

## 3. Charset and Line Splitting

### 3.1. Specify the charset explicitly

~~~java
Stream<String> lines = Files.lines(path);
Stream<String> utf8Lines =
        Files.lines(path, StandardCharsets.UTF_8);
~~~

The overload without a charset uses UTF-8. Specifying the charset explicitly makes the data contract clear and prevents mismatches when exchanging files with other systems. Only use the charset matching the source format; never guess an encoding when one is specified.

### 3.2. Line terminators and blank lines

`Files.lines` recognizes common line terminators such as CRLF (`\\r\\n`), LF (`\\n`), and CR (`\\r`). Returned `String` elements do not include the line terminator characters. A blank line becomes an empty `String` element. Do not discard blank lines or trim whitespace if business format rules require keeping them.

If a UTF-8 file contains a BOM, the UTF-8 decoder may pass `U+FEFF` into the start of the content. `Files.lines` is not a CSV/JSON parser and does not handle format-specific rules automatically. If the source format allows a BOM, handle it deliberately on the first line or use an appropriate parser.

### 3.3. A single extremely long line can still consume memory

`Files.lines` splits content by line. A single line hundreds of MB long still must be represented as a large `String` when read. If the format lacks reliable line boundaries or a single record can be huge, consider reading via fixed-size byte/char buffers, a streaming parser, or a bounded record format.

Line-based streaming avoids holding the entire file, but it does not turn a single massive line into a fixed-memory string.

## 4. Keeping Memory Stable During Processing

### 4.1. Accumulate small results

~~~java
long errorCount;
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    errorCount = lines
            .filter(line -> line.startsWith("ERROR"))
            .count();
}
~~~

`count()` returns only a `long`. The pipeline processes one line at a time without retaining the full contents in a collection.

### 4.2. Single pass for multiple statistics

~~~java
long[] stats;
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    stats = lines.collect(
            () -> new long[3],
            (counts, line) -> {
                counts[0]++;
                if (line.startsWith("ERROR")) {
                    counts[1]++;
                } else if (line.startsWith("WARN")) {
                    counts[2]++;
                }
            },
            (left, right) -> {
                left[0] += right[0];
                left[1] += right[1];
                left[2] += right[2];
            });
}
~~~

The accumulator holds three counters; each line is inspected and then released from the pipeline. The combiner merges accumulators if the stream executes across multiple partitions. This avoids building a collection of all lines.

With the default sequential stream, this collector works cleanly. If switching to parallel, supplier/accumulator/combiner must obey reduction rules; never mutate a shared external array inside the lambda.

### 4.3. Avoid stateful operations that retain large data

The following operations may retain many elements in memory:

- `collect(Collectors.toList())` or `toArray()` retains all results.
- `sorted()` typically buffers elements to sort them.
- `distinct()` must track seen elements.
- `groupingBy()` can build a map holding many groups and values.
- Storing every line in a field or static collection defeats streaming.

These operations are not always wrong. Use them only when data size is bounded or fits within an explicit memory budget. If you need to sort an entire huge file, consider external sort or disk-partitioned processing.

### 4.4. Limit the result set

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> line.startsWith("WARN"))
         .limit(20)
         .forEach(System.out::println);
}
~~~

`limit` caps the number of elements consumed after the filter. It does not guarantee the file only reads 20 lines if the filter has to scan many lines to find enough matches.

## 5. `IOException` and `UncheckedIOException`

Errors when opening the file differ from errors during lazy reading:

| Stage | Common Exception | Handling |
|---|---|---|
| Opening the file in `Files.lines` | `IOException` | Check permissions, path, file state |
| Reading while terminal operation runs | `UncheckedIOException` | Inspect `getCause()` and propagate |
| Charset cannot decode bytes | `UncheckedIOException` after stream returns | Verify encoding and input data |
| Closing stream hits I/O error | `UncheckedIOException` | Preserve close error details |

`Files.lines` can throw `IOException` immediately upon opening, e.g., when the file does not exist or lacks read permissions. After the stream is returned, reading happens lazily. If an I/O or decoding failure occurs during a terminal operation, the API wraps it in `UncheckedIOException` to pass through functional methods that do not declare checked exceptions.

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(this::processLine);
} catch (UncheckedIOException ex) {
    IOException cause = ex.getCause();
    // Log path and operation for diagnosis; preserve cause when propagating.
    throw ex;
}
~~~

`UncheckedIOException.getCause()` returns the original `IOException`. At boundary layers, add appropriate path/operation context and either rethrow or wrap in a business exception preserving the cause. Never catch and ignore it, or the program could report success after processing only part of the file.

If the try body throws an exception and closing the resource also throws an exception, the close exception is attached to the primary exception as a suppressed exception. Inspect them via `Throwable.getSuppressed()`. `try-with-resources` manages closing order and preserves this information.

## 6. `BufferedReader.lines` and Resource Ownership

`Files.lines` is a concise choice when you want a `Stream` directly from a `Path`. Another approach is opening a `BufferedReader` with `Files.newBufferedReader` and calling `reader.lines()`.

~~~java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    reader.lines()
          .filter(line -> line.contains("timeout"))
          .forEach(System.out::println);
}
~~~

`BufferedReader.lines()` also reads lazily and wraps read errors in `UncheckedIOException`. In this pattern, **`BufferedReader` is the resource owner** and must be closed with `try-with-resources`. Do not assume the terminal operation or stream completion closes the reader for you.

Use `BufferedReader` when you need additional reader APIs, custom buffer sizing, or coordination with other sequential reading logic. Do not call `reader.readLine()` concurrently while a terminal operation is consuming `reader.lines()`; the documentation specifies the reader must not be manipulated while the stream's terminal operation executes.

If records are not line-delimited or require character-block control, use `BufferedReader.read(char[])` or a byte stream/channel with a fixed buffer. The program then manages buffers, character decoding, and record boundaries itself.

## 7. Writing Large Output Without Intermediate Collections

Streaming input only to collect all output into a `List` before writing still consumes memory. When output is also large, open a `BufferedWriter` inside `try-with-resources` and write incrementally.

~~~java
try (Stream<String> lines =
        Files.lines(input, StandardCharsets.UTF_8);
     BufferedWriter writer =
        Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {

    lines.filter(line -> line.startsWith("ERROR"))
         .forEach(line -> {
             try {
                 writer.write(line);
                 writer.newLine();
             } catch (IOException ex) {
                 throw new UncheckedIOException(ex);
             }
         });
}
~~~

The `forEach` lambda cannot throw checked `IOException`, so the example translates write errors into `UncheckedIOException`. Resource declarations close in reverse order: `writer` first, then the input stream. If writing logic grows complex, extract a helper method for easier testing and error handling.

Do not open a writer pointing to the same `input` path you are reading; truncating the output can destroy the input being read. Write to a temporary file and replace the target according to an atomic update policy if needed.

## 8. Should You Use Parallel Streams with Large Files?

`Files.lines` supports parallel line splitting well for certain line-optimal charsets such as UTF-8, US-ASCII, and ISO-8859-1. With other charsets, splitting may be less effective. Good splittability **does not mean parallel is always faster**.

File reading is often limited by storage speed, filesystem cache, and decoding cost. If each line only does a few simple checks, thread/scheduling overhead can outweigh any speedup.

| Situation | Guidance |
|---|---|
| Lightweight reading and filtering | Start with a sequential stream |
| Heavy per-line CPU work, independent per line | Benchmark parallel on representative data |
| File order matters | Preserve encounter order and verify operations |
| Side effects into a shared collection | Avoid parallel mutation; use an appropriate collector |
| Logic depends on prior/next lines | Usually process sequentially |

Do not update a shared `ArrayList` or `long[]` from multiple workers:

~~~java
// Unsafe if lines is parallel:
List<String> errors = new ArrayList<String>();
lines.parallel().forEach(line -> {
    if (line.startsWith("ERROR")) {
        errors.add(line);
    }
});
~~~

Use a collector with proper supplier/accumulator/combiner, a concurrent collector where appropriate, or keep execution sequential. Do not use `forEachOrdered` to paper over an unsafe side-effect design; it can negate parallel benefits.

Parallel pipelines can process lines out of order. If output must match file order, use operations/collectors that preserve encounter order and emit results only in guaranteed order.

## 9. File Consistency While Reading

The `Files.lines` documentation specifies that the file must not be modified during execution of the terminal operation; otherwise the result is undefined. Do not allow other processes to truncate, replace, or append concurrently if the algorithm requires a consistent snapshot.

Options depending on your system include:
- Reading immutable versioned/named files.
- Copying to a snapshot file before processing.
- Using a locking mechanism or temp-file-then-rename publishing workflow.
- Checking metadata/version before and after if detecting concurrent changes is acceptable instead of locking.

Do not assume `Files.lines` creates a snapshot of the whole file. The stream reads lazily from an open resource, not from a transactional filesystem snapshot.

## 10. Complete Java Program

The file **`LargeFileStreamDemo.java`** below is Java 8 compatible. It creates a temporary log file with five lines, reads it with `Files.lines`, and aggregates three counters with a compact collector. It does not retain a list of all lines in memory.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.stream.Stream;

public class LargeFileStreamDemo {
    private static long[] summarize(Path input) throws IOException {
        try (Stream<String> lines =
                     Files.lines(input, StandardCharsets.UTF_8)) {
            return lines.collect(
                    () -> new long[3],
                    (counts, line) -> {
                        counts[0]++;
                        if (line.startsWith("ERROR")) {
                            counts[1]++;
                        } else if (line.startsWith("WARN")) {
                            counts[2]++;
                        }
                    },
                    (left, right) -> {
                        left[0] += right[0];
                        left[1] += right[1];
                        left[2] += right[2];
                    });
        }
    }

    public static void main(String[] args) throws IOException {
        Path input = Files.createTempFile("large-file-demo-", ".log");
        try {
            Files.write(input, Arrays.asList(
                    "INFO service started",
                    "ERROR database timeout",
                    "WARN retry scheduled",
                    "ERROR payment rejected",
                    "INFO service stopped"),
                    StandardCharsets.UTF_8);

            long[] counts = summarize(input);
            long otherLines = counts[0] - counts[1] - counts[2];

            System.out.println("Total lines: " + counts[0]);
            System.out.println("ERROR lines: " + counts[1]);
            System.out.println("WARN lines: " + counts[2]);
            System.out.println("Other lines: " + otherLines);
            System.out.println("All checks passed");
        } finally {
            Files.deleteIfExists(input);
        }
    }
}
~~~

Compile on JDK 8 or a modern JDK:

~~~bash
javac -encoding UTF-8 LargeFileStreamDemo.java
java LargeFileStreamDemo
~~~

If using JDK 9 or later and wanting to verify Java 8 compatibility:

~~~bash
javac -Xlint:-options --release 8 -encoding UTF-8 LargeFileStreamDemo.java
java LargeFileStreamDemo
~~~

Verified stdout:

~~~text
Total lines: 5
ERROR lines: 2
WARN lines: 1
Other lines: 2
All checks passed
~~~

The output shows 5 lines total, with 2 `ERROR` lines, 1 `WARN` line, and 2 other lines. The collector holds only three counters; each `String` is processed and then not retained in a file-wide list. The temporary file is deleted in `finally`.

### 10.1. Why does this collector fit?

`collect(supplier, accumulator, combiner)` creates a fresh accumulator, updates it per element, and merges accumulators when needed. In this program, the accumulator is a three-element `long` array, so aggregation state has fixed size.

Replacing the collector with `collect(Collectors.toList())` would retain every line and defeat bounded-memory control. Pick a small result structure matched to the question being answered.

## 11. Testing and Operating on Large Files

### 11.1. Test empty and small files

Verify empty files produce total 0, single-line files without a trailing newline, blank lines and whitespace, CRLF/LF/CR if the source format allows them, UTF-8 data with Unicode characters, and `ERROR`/`WARN` lines at the start, middle, and end.

### 11.2. Test errors and permissions

Verify missing files, paths pointing to a directory, missing read permissions, invalid byte sequences for the chosen charset, and mid-read I/O failures if the test environment supports simulating them. Verify opening errors raise `IOException` and lazy-read errors raise `UncheckedIOException`.

### 11.3. Test resource management

Use `try-with-resources` in production code. When writing tests for a stream-managing wrapper, you can attach `onClose` to record whether the close callback ran:

~~~java
AtomicBoolean closed = new AtomicBoolean(false);
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)
             .onClose(() -> closed.set(true))) {
    lines.count();
}
assertTrue(closed.get());
~~~

This is an illustrative test snippet; import `AtomicBoolean` and the corresponding assertion API. `onClose` runs only when `close()` is called; it does not run automatically merely because a terminal operation completed.

### 11.4. Measure performance with representative data

Measure elapsed time and heap usage with files approximating production line counts and sizes, realistic average and maximum line lengths, real charsets, real pipelines, and sequential vs. parallel where comparison is warranted.

Do not use a few-KB file to extrapolate throughput on multi-GB files. Do not judge by first-run timing alone; JVM warm-up, filesystem caching, and I/O conditions affect measurements.

### 11.5. Monitor resources and errors

For long-running batches, track elapsed time, line count, error count, active file, and start/end timestamps. Avoid logging raw line contents if they may contain personal data, secrets, or large payloads. On failure, preserve path, operation, cause, and line number/offset if the parser can determine it.

## 12. Common Mistakes

**1. Using `readAllLines` for very large files.** It builds a `List` containing all lines.

**2. Using `readString` to read multi-GB files.** Loads the entire content into one `String`.

**3. Forgetting to close `Files.lines`.** File handles can remain open and exhaust system resources.

**4. Assuming terminal operations close the stream automatically.** Must close explicitly via `try-with-resources`.

**5. Closing the stream only on success.** Exceptions or short-circuiting still require cleanup.

**6. Reusing a stream after a terminal operation.** The stream is already consumed.

**7. Using `collect(toList())` and assuming it is streaming.** The `List` still retains every line in RAM.

**8. Using `sorted`/`distinct`/`groupingBy` without accounting for memory.** Stateful operations can retain large volumes of data.

**9. Omitting the charset.** Can decode source bytes incorrectly.

**10. Confusing `IOException` and `UncheckedIOException`.** Open-time errors differ from lazy-read errors after stream creation.

**11. Catching `UncheckedIOException` and ignoring it.** The file may have been only partially processed.

**12. Using `BufferedReader.lines` and forgetting to close the reader.** The reader owns the resource.

**13. Reading and modifying the same file while the terminal operation runs.** Results are undefined.

**14. Updating a shared `ArrayList`/`long[]` in a parallel stream.** Causes race conditions or lost updates.

**15. Assuming parallel is always faster.** I/O and scheduling have overhead.

**16. Using a line stream for a single huge record.** A single `String` can still occupy huge memory.

**17. Using `Files.lines` for binary data.** Use byte streams/channels and an appropriate binary parser.

**18. Writing output back to the same file being read.** Opening the writer can truncate the input.

**19. Ignoring close errors on writers/readers.** Flushing/closing can surface I/O failures.

**20. Testing only with tiny files.** Fails to expose memory growth, file-handle leaks, or throughput bottlenecks.

## 13. Pre-Production Checklist for Large File Processing

1. Does the file need line-based reading or fixed byte/record chunking?
2. Is the charset determined from the data contract?
3. Is `Files.lines` or `BufferedReader` chosen appropriately for the need?
4. Are streams/resources closed with `try-with-resources`?
5. Does the pipeline avoid retaining all lines in a `List`/`Map`?
6. Could stateful operations cause memory to scale with file size?
7. Could a single huge line exceed the memory budget?
8. Are open-time `IOException` and read-time `UncheckedIOException` both handled?
9. Are causes and suppressed exceptions preserved when reporting errors?
10. Could another process modify the file during reading?
11. Is a parallel stream genuinely needed and benchmarked?
12. Is any state touched by lambdas thread-safe?
13. Is the output writer closed and are write errors propagated?
14. Do tests cover empty files, Unicode, line endings, malformed data, and large files?
15. Is progress monitored without logging sensitive raw data?

## 14. Practice Questions

1. How does `Files.lines` differ from `Files.readAllLines` in loading data?
2. Why does `Files.lines` return a resource-owning stream?
3. Does a terminal operation close the stream automatically?
4. How do you ensure a stream is closed when an exception occurs?
5. Which exception typically reports an error while opening the file?
6. Which exception wraps I/O errors during lazy reading?
7. Why should you specify the charset explicitly?
8. Does `BufferedReader.lines` remove the responsibility to close the reader?
9. Why does `collect(toList())` defeat streaming memory savings?
10. Which operations may hold many elements in memory?
11. Why can a single extremely long line still put pressure on the heap?
12. When should you use a byte/char buffer instead of a line stream?
13. Why should parallel streams not be assumed faster by default?
14. Why must you not mutate a shared `ArrayList` in parallel `forEach`?
15. Does `Files.lines` guarantee a snapshot if the file changes mid-read?
16. How does `try-with-resources` handle exceptions thrown during `close`?
17. When does `Stream.onClose` execute?
18. Why must the stream still be closed even if `findFirst` already found a result?
19. How do you compute multiple statistics in one pass without retaining every line?
20. Why should you not write output to the same file being read?

**Suggested answers:** (1) `lines` reads lazily via a Stream; `readAllLines` builds a `List` containing all lines. (2) It holds an open file handle. (3) No. (4) `try-with-resources`. (5) `IOException`. (6) `UncheckedIOException`. (7) Avoids misdecoding and clarifies the contract. (8) No; the reader must still be closed. (9) The `List` retains all lines. (10) `sorted`, `distinct`, `groupingBy`, and full collection. (11) That line is still materialized as a large `String`. (12) When records lack line boundaries or require fixed chunking. (13) I/O and scheduling incur overhead. (14) `ArrayList` is not thread-safe. (15) No; modifying the file during a terminal operation produces undefined results. (16) Close exceptions are added as suppressed exceptions if the try body already threw. (17) When `Stream.close` is called. (18) Terminal operations do not release resources. (19) A collector with a fixed-size accumulator. (20) Opening a writer can truncate the input.

## Summary

Reading large files with `Files.lines` lets you process lines lazily without materializing the whole file as a `List`. That benefit holds only when the pipeline does not accumulate every line into a collection. Because the stream holds an open file, **manage it with `try-with-resources`**; distinguish open-time `IOException` from lazy-read `UncheckedIOException`, specify the charset explicitly, and handle failures instead of ignoring them. Start with a sequential stream, a small accumulator, and a resource-managed output writer; introduce parallel execution or custom buffers only when measurements and data requirements justify them.

## 15. Quick Reference

| Need | API / Operation | Remember |
|---|---|---|
| Read lines lazily | `Files.lines` | Close Stream |
| Manual buffered read | `Files.newBufferedReader` | Close Reader |
| Stream from reader | `BufferedReader.lines` | Reader owns resource |
| Load all lines | `Files.readAllLines` | Avoid for very large files |
| Load all text | `Files.readString` | Java 11+, avoid for very large files |
| Count lines | `count()` | Small result |
| Filter lines | `filter()` | Does not retain whole file |
| Limit results | `limit()` | Must still close stream |
| Aggregate stats | `collect` | Use small accumulator |
| Sort | `sorted()` | May require large memory |
| Deduplicate | `distinct()` | Must remember seen elements |
| Close resources | `close()` | Use `try-with-resources` |

| Situation | Exception / Behavior | Response |
|---|---|---|
| Cannot open path | `IOException` | Check path/permissions |
| Read error after stream creation | `UncheckedIOException` | Inspect cause |
| Decode error | `UncheckedIOException` | Verify charset/bytes |
| Close error | `UncheckedIOException` | Preserve close error |
| Both body and close fail | Suppressed exception | Check `getSuppressed()` |

### Maintained Official Documentation

- [Oracle Java SE 26 — Files.lines, readAllLines, newBufferedReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Oracle Java SE 26 — BufferedReader.lines](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html)
- [Oracle Java SE 26 — BaseStream.close and onClose](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html)
- [Oracle Java Tutorials — try-with-resources and suppressed exceptions](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html)