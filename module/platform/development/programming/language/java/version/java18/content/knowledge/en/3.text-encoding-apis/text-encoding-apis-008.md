# Files.readAllLines() and Files.lines(): Choosing a Charset and Properly Closing the File-Reading Stream

## 1. Two Ways to Read a File Line by Line, Two Different Processing Models

`Files.readAllLines()` and `Files.lines()` both belong to `java.nio.file.Files`, both read text from a `Path` line by line, and both have overloads accepting a `Charset`. However, their memory usage and resource management differ:

- `Files.readAllLines(path)` reads the entire file and returns a `List<String>` containing the lines. The file is closed before the method returns.
- `Files.lines(path)` returns a lazily consumed `Stream<String>`. The file remains open while the stream reads data and must be closed after processing.

Both APIs use **UTF-8 by contract** when calling the overloads without a charset. This behavior has existed since Java 8, before Java 18 made UTF-8 the standard default charset under JEP 400.

````text
Files.readAllLines(path, charset)
       |
       | reads entire file before returning
       v
   List<String>
       |
       v
  process list

Files.lines(path, charset)
       |
       | opens file, does not read all immediately
       v
   Stream<String>
       |
       | terminal operation consumes lazily
       v
  process each line
       |
       | close stream
       v
  close file resource
````

After this lesson, you will be able to pick the model suited to file size, specify the charset according to the source format, handle the right types of read errors, and ensure streams do not keep file handles open unintentionally.

## 2. Overloads and Charsets

### 2.1. `Files.readAllLines`

Main overloads:

````java
List<String> readAllLines(Path path)
List<String> readAllLines(Path path, Charset cs)
````

| Call | Decoding Charset |
| --- | --- |
| `Files.readAllLines(path)` | UTF-8 per API contract |
| `Files.readAllLines(path, StandardCharsets.UTF_8)` | Explicit UTF-8 |
| `Files.readAllLines(path, StandardCharsets.ISO_8859_1)` | ISO-8859-1 |
| `Files.readAllLines(path, charset)` | Passed-in charset |

### 2.2. `Files.lines`

Main overloads:

````java
Stream<String> lines(Path path)
Stream<String> lines(Path path, Charset cs)
````

| Call | Decoding Charset |
| --- | --- |
| `Files.lines(path)` | UTF-8 per API contract |
| `Files.lines(path, StandardCharsets.UTF_8)` | Explicit UTF-8 |
| `Files.lines(path, StandardCharsets.ISO_8859_1)` | ISO-8859-1 |
| `Files.lines(path, charset)` | Passed-in charset |

These APIs have existed since Java 8 and remain usable on modern JDKs. If a file was created in a specific charset, pass that charset to both APIs. Do not use the machine's default charset to guess the file format.

## 3. UTF-8 per Files API Contract Is Not the JVM Default Charset

JEP 400 changed the typical default charset of Java SE starting in Java 18. APIs that actually use `Charset.defaultCharset()` can be affected by runtime settings, such as compatibility modes supported by the JDK.

`Files.readAllLines(path)` and `Files.lines(path)` have their own UTF-8 specification in Javadoc. They do not take their charset from `Charset.defaultCharset()`.

You can distinguish them with the following table:

| API | Charset When No Charset Is Passed |
| --- | --- |
| `Files.readAllLines(path)` | UTF-8 per Files API contract |
| `Files.lines(path)` | UTF-8 per Files API contract |
| `Files.readString(path)` | UTF-8 per Files API contract |
| `Files.newBufferedReader(path)` | UTF-8 per Files API contract |
| `new String(bytes)` | `Charset.defaultCharset()` |
| `text.getBytes()` | `Charset.defaultCharset()` |
| `new InputStreamReader(input)` | `Charset.defaultCharset()` |

Therefore, you cannot apply a rule of "no charset passed means JVM default" to every Java API. Check the contract of the exact overload.

For example, if a partner file is specified as ISO-8859-1:

````java
List<String> rows = Files.readAllLines(
        path, StandardCharsets.ISO_8859_1);

try (Stream<String> rowsStream = Files.lines(
        path, StandardCharsets.ISO_8859_1)) {
    rowsStream.forEach(System.out::println);
}
````

If the format is UTF-8, you can use the no-charset overload or write `StandardCharsets.UTF_8` explicitly for clearer intent. In integrated systems, writing the charset explicitly often helps maintainers see the data contract right where the file is opened.

## 4. `Files.readAllLines`: Reading the Entire File into a List

Basic example:

````java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

Path path = Path.of("users.txt");

try {
    List<String> lines = Files.readAllLines(path);
    for (String line : lines) {
        process(line);
    }
} catch (IOException e) {
    // Error opening/reading file or invalid UTF-8 data.
    throw new IllegalStateException("Cannot read users.txt", e);
}
````

When the method returns successfully, all lines have been read and the file has been closed. You do not need to call `close()` on `List<String>`.

`readAllLines` is suitable when:

- The file size is moderate.
- The number of lines and content can fit safely in the heap.
- You need multiple passes over the list, such as sorting, filtering repeatedly, or indexing.
- You want a simple API and want to handle read errors via `IOException` right at the call site.

In return, all lines are held in memory at once. Required memory grows with total text size and the object overhead of the list and line strings.

### 4.1. Using a Specific Charset

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

Path legacy = Path.of("legacy-data.txt");

List<String> lines = Files.readAllLines(
        legacy, StandardCharsets.ISO_8859_1);
````

Do not change a file's charset just to make an error disappear. If the data was created in UTF-8, it must be decoded as UTF-8; if created in another charset, follow the exact format declared by the producer.

### 4.2. Line Terminators Are Excluded from Each Element

`readAllLines` recognizes `\n`, `\r`, and `\r\n` line terminators. Line-ending characters are not included in the `String` elements of the list.

For example, given a file containing:

````text
alpha\r\n
\r\n
beta\n
````

The resulting list is equivalent to:

````java
List.of("alpha", "", "beta");
````

The blank line in the middle is still represented by an empty string. If the file ends with a line terminator, the API does not append an extra empty element just to represent the trailing separator. If you need to preserve the exact original newline type, use an API that reads the whole content like `Files.readString` or read in character chunks instead of splitting lines.

## 5. `Files.lines`: Lazy Reading with a Stream

Example counting lines containing `ERROR`:

````java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path log = Path.of("application.log");

try (Stream<String> lines = Files.lines(log, StandardCharsets.UTF_8)) {
    long errors = lines
            .filter(line -> line.contains("ERROR"))
            .count();

    System.out.println("Error lines: " + errors);
}
````

`Files.lines` does not load all lines into a `List` before returning. The stream is consumed when executing a terminal operation such as `count()`, `forEach()`, `findFirst()`, or `collect()`.

Key characteristics:

- Opening the file happens when `Files.lines` is called.
- Line data is read lazily during stream consumption.
- The file stays open while the stream uses the underlying reader.
- Closing the stream closes the file resource managed by the stream.
- If an I/O error or invalid byte occurs during lazy reading, the stream operation may throw `UncheckedIOException`.

Because the stream holds a file resource, always place it in try-with-resources when deterministic lifecycle management is required.

### 5.1. Finding the First Matching Line

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

Path log = Path.of("application.log");

try (Stream<String> lines = Files.lines(log, StandardCharsets.UTF_8)) {
    Optional<String> firstError = lines
            .filter(line -> line.contains("ERROR"))
            .findFirst();

    firstError.ifPresent(System.out::println);
}
````

`findFirst()` can short-circuit as soon as a match is found. The try-with-resources block still closes the stream and file after processing finishes.

### 5.2. Filtering and Writing Results Without Holding the Entire List

````java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.stream.Stream;

Path input = Path.of("application.log");
Path output = Path.of("errors.log");

try (Stream<String> lines = Files.lines(input, StandardCharsets.UTF_8);
     BufferedWriter writer = Files.newBufferedWriter(
             output,
             StandardCharsets.UTF_8,
             StandardOpenOption.CREATE,
             StandardOpenOption.TRUNCATE_EXISTING)) {

    lines.filter(line -> line.contains("ERROR"))
            .forEach(line -> {
                try {
                    writer.write(line);
                    writer.newLine();
                } catch (java.io.IOException e) {
                    throw new java.io.UncheckedIOException(e);
                }
            });
}
````

This example reads line by line and writes matching lines. No `List` holds the entire log. `forEach` takes a `Consumer`, so it cannot directly declare checked `IOException`; the example wraps write errors into `UncheckedIOException` to propagate them out. In production code, you can choose an `Iterator` loop or another structure if you want direct, clearer `IOException` handling.

Do not read and overwrite the same file in this way. If output points to input, the writer may truncate the file while the stream is still reading. Use a separate destination file or a temporary-file strategy and replace after reading completes.

## 6. Stream Lifecycle and File Handles

This is the most important difference when switching from `readAllLines` to `lines`.

| API | Who Holds the File Resource? | When Is It Closed? |
| --- | --- | --- |
| `Files.readAllLines(path)` | Internal method | Closed before returning `List` |
| `Files.lines(path)` | Returned stream | When `close()` is called on the stream |
| `Files.newBufferedReader(path)` | Returned reader | When `close()` is called on the reader |
| `Files.readString(path)` | Internal method | Closed before returning `String` |

Do not write:

````java
// Wrong lifecycle: the stream is closed right upon exiting try.
Stream<String> lines;
try (Stream<String> opened = Files.lines(path)) {
    lines = opened;
}

// Cannot consume a closed stream.
long count = lines.count();
````

Also do not return a stream from a method that already closed the stream before returning:

````java
// Wrong: caller receives an already-closed stream.
static Stream<String> readLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank());
    }
}
````

If an API must return `Stream<String>`, transfer resource-closing responsibility to the caller and document it clearly:

````java
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}

// Caller must close the stream:
try (Stream<String> lines = openLines(Path.of("input.txt"))) {
    lines.forEach(System.out::println);
}
````

A simpler pattern in many applications is to provide a method that processes data inside the try-with-resources scope, or return a `List` if the data is small and keeping the entire content is intentional.

### 6.1. Closing When the Pipeline Fails or Ends Early

Try-with-resources guarantees the stream is closed when exiting the block, including when:

- The terminal operation completes normally.
- `findFirst()` or `limit()` stops before reading the entire file.
- A lambda or processing operation throws a runtime exception.
- A read error occurs while consuming the stream.

Do not expect a terminal operation to close the stream automatically. By the `Stream` contract, finishing a pipeline does not replace `close()` for streams backed by resources.

## 7. Distinguishing IOException and UncheckedIOException

The two methods differ in timing and exception types:

| Scenario | `Files.readAllLines` | `Files.lines` |
| --- | --- | --- |
| Path does not exist or cannot be opened | Throws `IOException` immediately in the call | Throws `IOException` when creating the stream |
| I/O error during reading | Throws `IOException` from the call | Throws `UncheckedIOException` when consuming the stream |
| Malformed/unmappable bytes for the charset | Throws `IOException` | Throws `UncheckedIOException` while the stream reads |
| Valid data | Returns `List<String>` | Returns `Stream<String>` |

With `Files.lines`, opening the file occurs before returning the stream; thus, file-open errors are checked `IOException`. Reading each line happens lazily; errors occurring afterward are wrapped in `UncheckedIOException`, whose root cause can be accessed via `getCause()`.

Example of handling errors during consumption:

````java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

try (Stream<String> lines =
        Files.lines(Path.of("input.txt"), StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
} catch (IOException e) {
    // Error when opening the file.
    reportOpenFailure(e);
} catch (UncheckedIOException e) {
    // Lazy read error or invalid bytes.
    reportReadFailure(e.getCause());
}
````

If stream processing performs other I/O inside a lambda, errors from that operation might also be converted into `UncheckedIOException` by application code. Distinguish the error source using the stack trace and cause rather than attributing every `UncheckedIOException` to the decoder.

## 8. Malformed Bytes and Charset Selection

The overloads of `Files.readAllLines` and `Files.lines` use the chosen charset to decode bytes. If bytes are invalid for the charset, the API reports an error instead of guessing another encoding.

For example, a standalone byte `E9` is not a valid UTF-8 sequence:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

Path file = Path.of("partner-data.txt");

try {
    // Default overload uses UTF-8.
    var lines = Files.readAllLines(file);
} catch (IOException e) {
    // May be due to invalid UTF-8 bytes or another I/O error.
    reportInvalidFile(e);
}
````

If the file's contract is truly ISO-8859-1, choose the corresponding overload:

````java
var lines = Files.readAllLines(
        file, StandardCharsets.ISO_8859_1);
````

With `Files.lines`, malformed-byte errors occur while the stream is consumed and are represented by `UncheckedIOException`. Decide the business policy: reject the file, log the error and request retransmission, or convert via a verified migration workflow. Do not automatically try charsets one by one until a plausible-looking string comes out.

## 9. Memory and Performance: Choosing the Right API

| Characteristic | `readAllLines` | `lines` |
| --- | --- | --- |
| Result | `List<String>` | `Stream<String>` |
| Read timing | Reads entire file before returning | Reads lazily as the stream is consumed |
| Memory | Holds all lines in a list | Can process sequentially without holding all lines |
| Resource management | File is closed upon return | Caller must close the stream |
| Multi-pass processing | Can iterate the List multiple times | Stream can only be consumed once |
| Read errors | `IOException` | `UncheckedIOException` during lazy reading |
| Best suited for | Small/medium files needing a list | Large files, line-by-line filtering/aggregation |

`Files.lines` does not mean "always uses constant memory." The stream can materialize if `toList()`/`collect()` is called, or retain intermediate data when using operations like `sorted()`; an extremely long single line also requires memory to allocate its `String`.

The following example still holds all results in memory, even though it uses `Files.lines`:

````java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<String> all = lines.toList();
}
````

If the goal is processing large files, use an incrementally consuming pipeline such as `filter(...).count()` or write results to a writer. Avoid `collect`ing all lines unless genuinely needed.

Do not call `.parallel()` by default to speed things up. File reading is an I/O operation; parallelism gains depend on splitting behavior, filesystem, workload, and per-line processing cost. Benchmark on real data before deciding.

## 10. Comparison with Other File-Reading APIs

| API | Returned Content | Newlines | Default Charset |
| --- | --- | --- | --- |
| `Files.readAllLines(path)` | `List<String>` | Strips separator in each element | UTF-8 |
| `Files.lines(path)` | `Stream<String>` | Strips separator in each line | UTF-8 |
| `Files.readString(path)` | One `String` for entire file | Preserves newline characters | UTF-8 |
| `Files.readAllBytes(path)` | `byte[]` | Raw bytes | No decoding |
| `Files.newBufferedReader(path)` | `BufferedReader` | `readLine()` strips separator | UTF-8 |
| `new BufferedReader(new InputStreamReader(in))` | `BufferedReader` | `readLine()` strips separator | JVM default charset at InputStreamReader layer |

Choose the API based on the shape of data to process:

- Need a list that can be iterated multiple times and the file is moderate: `readAllLines`.
- Need to filter, count, search, or transform line by line in a large file: `lines`.
- Need to preserve newlines or parse the entire text: `readString`.
- Need raw bytes: `readAllBytes` or byte streams.
- Need explicit loop control, buffering, or step-by-step error handling: `newBufferedReader`.

## 11. Practical Example: Counting Error Lines in a Large Log

Suppose a UTF-8 log can be large and you only need to count lines containing `ERROR`. There is no need to allocate a `List<String>`:

````java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class CountErrors {
    public static void main(String[] args) {
        Path log = Path.of("application.log");

        try (Stream<String> lines = Files.lines(log, StandardCharsets.UTF_8)) {
            long count = lines
                    .filter(line -> line.contains("ERROR"))
                    .count();

            System.out.println("ERROR lines: " + count);
        } catch (IOException e) {
            System.err.println("Cannot open log: " + e.getMessage());
        } catch (UncheckedIOException e) {
            System.err.println("Error while reading log: " + e.getCause());
        }
    }
}
````

If you need to write error lines to a new file, you can use `Files.newBufferedWriter` within the same resource-management scope. In that case, choose options for overwrite or append and ensure input is not truncated by accidentally pointing output to the same file.

## 12. Testing Charset Contract and Lifecycle

A simple test can create a UTF-8 file and verify both reading APIs produce equivalent results:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

Path file = Files.createTempFile("lines-check-", ".txt");

try {
    String content = "café\n\nTiếng Việt 🌍\n";
    Files.writeString(file, content, StandardCharsets.UTF_8);

    List<String> eager = Files.readAllLines(file);
    List<String> lazy;

    try (Stream<String> lines = Files.lines(file)) {
        lazy = lines.toList();
    }

    if (!eager.equals(lazy)) {
        throw new AssertionError("readAllLines and lines must produce the same lines");
    }

    if (!eager.equals(List.of("café", "", "Tiếng Việt 🌍"))) {
        throw new AssertionError("Line contents did not match expectations");
    }
} finally {
    Files.deleteIfExists(file);
}
````

The test verifies:

- Both APIs share the same UTF-8 contract when no charset is passed.
- Blank lines in the middle are kept as empty elements.
- A trailing separator at end-of-file does not generate an extra blank line.
- The stream is closed right after consumption.

Add tests for malformed bytes, non-UTF-8 charsets, large files, file-open errors, and early-termination cases like `findFirst()` to verify the stream is still closed.

## 13. Common Misconceptions

- **"`Files.readAllLines(path)` uses the JVM's default charset."** False. The no-charset overload uses UTF-8 per the Files API contract.
- **"`Files.lines(path)` returns a List immediately."** False. It returns a `Stream<String>` and reads lazily upon consumption.
- **"A terminal operation closes the stream automatically."** False. You must call `close()`, typically via try-with-resources.
- **"If no line matches, `findFirst()` closes the file."** False. The pipeline terminates, but the caller must still close the stream.
- **"`Files.lines` uses no memory."** False. It buffers data and allocates Strings per line; the pipeline may also materialize results.
- **"Read errors in `Files.lines` are always IOException."** False. Opening the file throws `IOException`; errors during lazy stream reading throw `UncheckedIOException`.
- **"`readAllLines` preserves newlines."** False. Separators are not included in each element.
- **"Using `Files.lines(...).toList()` saves more memory than `readAllLines`."** No. Both end up holding all lines in memory.

## 14. Official References

- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): contracts for `readAllLines`, `lines`, charsets, lazy streams, and exceptions.
- [Stream — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): terminal operations, stream lifecycle, and `close()`.
- [UncheckedIOException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html): unchecked representation of I/O errors.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset from Java 18 and scope of impact.
- [StandardCharsets — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets such as UTF-8 and ISO-8859-1.
