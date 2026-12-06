# Closing Streams Backed by I/O Sources with try-with-resources

## 1. Problem: the pipeline finished running, yet the resource may still be open

In Java, the **Stream API** helps design data processing pipelines across filtering, normalization, transformation, and aggregation steps. However, you must distinguish the **stream of elements** (`Stream<T>`) from the **I/O resource** (file, directory, connection...) that supplies elements to that stream.

For example, `Files.lines(path)` lets you read lines of a file lazily, which is suitable when processing logs or large datasets. The returned Stream holds the resource used for reading. A terminal operation such as `count()`, `collect()`, or `findFirst()` **does not automatically call `close()`** on the Stream.

If you open many Streams from files or directories without closing them, the application may hold file descriptors/handles longer than necessary, causing errors as the number of open resources grows or causing file management issues on some operating systems.

Lesson objectives:

- Identify I/O-backed Streams that must be closed, as opposed to Streams over in-memory data.
- Use `try-with-resources` to close a Stream even when the pipeline terminates early or throws an exception.
- Understand who owns the resource when a Stream is created from `Files` or from a `BufferedReader`.
- Design the Stream usage scope appropriately for log file processing, directory traversal, and data aggregation problems.

## 2. Why can a Stream be used with try-with-resources?

`java.util.stream.BaseStream` extends `AutoCloseable`; therefore Stream types such as `Stream<T>`, `IntStream`, `LongStream`, and `DoubleStream` all have a `close()` method.

`try-with-resources` invokes `close()` when exiting the `try` block, regardless of whether the exit is due to normal completion, `return`, or an exception. For a Stream whose source registers resource-cleanup actions, closing the Stream executes those actions.

```mermaid
flowchart TD
    A["Files.lines(path): creates a Stream attached to the file"] --> B["filter / map / limit: builds lazy pipeline"]
    B --> C["Terminal operation: count / collect / findFirst"]
    C --> D["Exit try-with-resources block"]
    D --> E["close(): releases I/O resource"]
    C -. "Terminal operation itself does not call close()" .-> F["Needs try-with-resources block"]
    F --> D
```

**Not every Stream needs external resource management.** Streams from `List.stream()`, `Stream.of(...)`, or `IntStream.range(...)` typically operate only on in-memory data and do not need to be placed in `try-with-resources`.

| Stream source | Example | What needs to be closed? |
| --- | --- | --- |
| Reading lines from a file | `Files.lines(path)` | Close the returned **Stream** |
| Listing a directory | `Files.list(dir)` | Close the returned **Stream** |
| Walking a directory tree | `Files.walk(root)`, `Files.find(...)` | Close the returned **Stream** |
| Lines from a separately created reader | `reader.lines()` | Close the **BufferedReader** that owns the I/O source |
| In-memory collection | `items.stream()` | Typically no closing needed |

Principle: **close the object designated by the API documentation as the resource owner**. Just because an object has type `Stream` does not mean every resource used to create it is automatically closed.

## 3. Standard pattern: reading logs with Files.lines

Suppose the file `application.log` contains log lines; you need to take up to the first 100 error lines, trim leading and trailing whitespace, and return a list.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class LogReader {
    public static List<String> first100Errors(Path logPath) throws IOException {
        try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
            return lines
                    .map(String::trim)
                    .filter(line -> line.startsWith("ERROR"))
                    .limit(100)
                    .collect(Collectors.toList());
        }
    }
}
```

Execution flow:

1. `Files.lines(...)` opens the read source and returns a `Stream<String>`.
2. `map`, `filter`, and `limit` describe the pipeline; data is read when `collect` executes.
3. `limit(100)` can stop reading **before the end of the file** once 100 error lines have been found.
4. When `return` exits the `try` block, Java calls `lines.close()`. The resource is still closed even if the pipeline only consumed part of the input.

Usage example:

```java
Path logPath = java.nio.file.Paths.get("data/application.log");
List<String> errors = LogReader.first100Errors(logPath);
errors.forEach(System.out::println);
```

Here only the `List<String>` **result** leaves the method. The Stream has already been closed inside the method, so the calling code neither needs to nor can continue reading from that Stream.

### Incorrect case: calling a terminal operation and discarding the Stream

```java
// Avoid: the terminal operation does not guarantee closing the file source.
long errorCount = Files.lines(logPath, StandardCharsets.UTF_8)
        .filter(line -> line.startsWith("ERROR"))
        .count();
```

Fix:

```java
long errorCount;
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    errorCount = lines.filter(line -> line.startsWith("ERROR")).count();
}
```

Pipelines using `findFirst()`, `anyMatch()`, or `limit()` need explicit lifecycle boundaries even more, because they can stop reading very early.

## 4. Directory traversal: Files.list, Files.walk, and Files.find

Not only file contents—listing **paths** can also hold I/O resources. `Files.list` iterates over direct entries in a directory; `Files.walk` traverses a directory tree up to a specified depth; `Files.find` combines tree traversal with a filter.

Example collecting `.csv` paths in a directory and at most two child levels:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public static List<Path> discoverCsvFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root, 2)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName().toString().endsWith(".csv"))
                .sorted()
                .collect(Collectors.toList());
    }
}
```

`Files.walk(root, 2)` includes `root` (depth 0), direct entries (depth 1), and entries at the next child level (depth 2). The `Files::isRegularFile` condition excludes directories; `sorted()` gives the read paths a deterministic order.

**Note:** the directory may change during traversal; data processing must decide explicitly whether such changes are acceptable or whether a pre-frozen input list is required. Closing the Stream only releases resources; it does not create a consistent snapshot of the filesystem.

## 5. Processing multiple files: close both outer and inner Streams

A practical data processing pipeline often lists files and then opens each file to aggregate. In this case, **each I/O resource has its own closing scope**.

Example counting total lines containing `ERROR` across `.log` files in a directory (non-recursively):

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public static long countErrorsInLogs(Path directory) throws IOException {
    try (Stream<Path> files = Files.list(directory)) {
        return files
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName().toString().endsWith(".log"))
                .mapToLong(path -> {
                    try (Stream<String> lines =
                                 Files.lines(path, StandardCharsets.UTF_8)) {
                        return lines.filter(line -> line.contains("ERROR")).count();
                    } catch (IOException ex) {
                        // The mapToLong lambda does not declare checked exceptions.
                        throw new UncheckedIOException("Failed to read: " + path, ex);
                    }
                })
                .sum();
    }
}
```

`files` owns the directory-listing resource, while each `lines` owns the resource for reading one file. When each `mapToLong` finishes computing, that file's Stream is closed. Upon completion or error, the directory Stream is also closed.

Do not close a Stream inside a factory method and return it for processing outside:

```java
// Wrong: the returned Stream is already closed before the caller reads it.
public static Stream<String> brokenLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines;
    }
}
```

If an API design *must* return a lazily read Stream, **transfer closing responsibility to the caller** and document the contract explicitly:

```java
// The caller is responsible for closing the returned Stream.
public static Stream<String> openErrors(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8)
            .filter(line -> line.contains("ERROR"));
}

// At the call site:
try (Stream<String> errors = openErrors(logPath)) {
    long count = errors.count();
    System.out.println(count);
}
```

For most batch processing APIs, returning a `List`, `Map`, or aggregated value after closing the I/O source is simpler and less risky.

## 6. Distinguishing Files.lines from BufferedReader.lines

The following two approaches both provide a Stream of text lines, but **the object that needs to be closed is different**.

**Approach A — Files.lines: close the Stream.**

```java
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    System.out.println(lines.count());
}
```

**Approach B — Creating a BufferedReader: close the opened Reader.**

```java
import java.io.BufferedReader;

try (BufferedReader reader =
             Files.newBufferedReader(logPath, StandardCharsets.UTF_8)) {
    long nonBlankLines = reader.lines()
            .filter(line -> !line.trim().isEmpty())
            .count();
    System.out.println(nonBlankLines);
}
```

`BufferedReader.lines()` creates a Stream backed by the Reader; **closing this Stream does not imply closing the Reader**. Because the Reader is opened directly via `Files.newBufferedReader`, the clear approach is to put the Reader into `try-with-resources`. If wrapping a custom source into a Stream, use `onClose(...)` only when cleanup actions need to be declared explicitly and resource ownership is clearly established.

## 7. Errors when opening, reading, and closing resources

A pipeline with an I/O source can fail at multiple points:

| Point | Example | Handling approach |
| --- | --- | --- |
| Opening the source | File does not exist, missing read permission | `Files.lines(...)` may throw `IOException` |
| Iterating over elements | Mid-read error, directory modified | Some Stream I/O APIs may wrap errors as `UncheckedIOException` |
| Closing the source | Closing file or close handler fails | Inspect thrown exception; when a primary exception already exists, close errors may appear as *suppressed exceptions* |

Example when wanting to report read errors explicitly:

```java
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    long count = lines.filter(line -> line.contains("ERROR")).count();
    System.out.println(count);
} catch (IOException ex) {
    System.err.println("Failed to open log source: " + ex.getMessage());
} catch (UncheckedIOException ex) {
    System.err.println("I/O error while reading/closing log source: " + ex.getMessage());
}
```

The example above requires adding `import java.io.UncheckedIOException;`. In practice, log the error with the cause `ex` and decide whether to stop the job, retry, or skip the file according to the pipeline's error-handling policy. Do not catch exceptions and silently return incomplete data without marking the result as incomplete.

`try-with-resources` still attempts to close the resource when the `try` body throws an exception. If both processing and closing fail, the exception from closing typically appears in `ex.getSuppressed()`, preserving the primary cause for diagnostics.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `Files.lines(...).count()` without closing | File handle may remain open | Place the returned Stream in `try-with-resources` |
| Thinking `collect()` or `forEach()` automatically closes the Stream | Confuses computation completion with resource release | Close according to the I/O source lifecycle |
| Returning a Stream from inside a `try-with-resources` block | Caller receives an already-closed Stream | Return the computed result or explicitly transfer closing responsibility |
| Closing a Reader while still consuming its Stream outside the `try` block | Pipeline attempts to read a closed source | Execute the terminal operation while the Reader is still open |
| Closing only the directory traversal Stream, forgetting per-file Streams | Resource leak at the inner level | Use `try-with-resources` for each opened source |
| Assuming `parallel()` manages I/O closing automatically | Parallelism does not replace resource closing | Design explicit `try` scopes; consider bounding concurrently open files |

## 9. Rules for applying to data processing pipelines

1. **Identify the owner of the I/O source:** Is it the Stream returned by `Files.lines/list/walk/find`, or a Reader/other object that opened the source?
2. **Open resources in the narrowest possible scope:** Wrap the Stream in `try-with-resources` right where the terminal operation will execute.
3. **Complete the entire pipeline while the source is open:** Including `filter`, `map`, `groupingBy`, `count`, `findFirst`, and other operations.
4. **Close every additionally opened source:** If a file is opened inside a lambda processing each path, that file needs its own `try-with-resources` block.
5. **Define error and missing-result handling:** Distinguish source-opening errors from lazy-reading errors; never treat an aggregation interrupted by an error as a complete result.

For the **DATA_PROCESSING** module, this rule is foundational when composing normalization, filtering, transformation, grouping, and aggregation operations using **Java Collections and the Stream API**. A pipeline can be computationally right yet unsafe in batch runs across thousands of files if I/O lifecycles are unmanaged. In streaming or distributed systems, the principle of resource ownership remains important, even though mechanisms for source management, time windows, state, and load throttling may differ.

**Remember:** *A terminal operation ends a computation; `try-with-resources` ends a resource's lifecycle.* For Streams backed by I/O sources, you must actively ensure both.
