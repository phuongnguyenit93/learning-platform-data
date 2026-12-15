# Distinguishing Stream Termination from Closing I/O Source Resources

`Stream.toList()` is a terminal operation: it consumes the pipeline and returns a list containing the emitted elements. However, **terminating a pipeline is not the same as closing the underlying resource**. For streams that read files or traverse directories—such as `Files.lines()`, `Files.list()`, and `Files.walk()`—the application must still close the stream, typically with `try-with-resources`.

Distinguish between two states: a stream having been consumed by a terminal operation, and a stream having been closed with `close()`. A stream may have consumed all its data while the I/O resource remains open. Conversely, calling `close()` closes the resource and runs close handlers without processing any remaining elements.

## 1. Terminal operations consume the stream; they do not close it automatically

Operations such as `toList()`, `collect()`, `forEach()`, `count()`, and `findFirst()` are terminal operations. They trigger the pipeline and render the stream unusable afterward.

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> stream = Stream.of("An", "Bình", "Chi");
List<String> names = stream.toList();

System.out.println(names); // [An, Bình, Chi]

// stream has been consumed; it must not be reused.
// Attempting to reuse it may cause the implementation to throw IllegalStateException.
```

The fact that a stream has been consumed does not mean `close()` was called. `Stream` extends `AutoCloseable` through `BaseStream`, so it can be closed explicitly. However, terminal operations do not automatically invoke `close()` upon completion.

For streams backed by collections like `list.stream()`, there is usually no external resource to release. For streams created from files or directories, closing is critical because the stream holds I/O resources open while reading.

## 2. Streams from `Files.lines()` must be closed

`Files.lines()` creates a stream that reads lines of a file. Reading happens lazily as a terminal operation consumes the stream; the stream holds the file open and must be closed after use.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class LineReader {
    static List<String> readAll(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
            return lines.toList();
        }
    }
}
```

When `toList()` completes, the lines have been placed into the list. Then the `try` block exits and `try-with-resources` calls `close()` on the stream, releasing the file resource. The created `List<String>` remains usable after the file is closed because it holds already materialized data.

`Files.lines()` throws `IOException` if the file cannot be opened. If an I/O error occurs while the stream is reading, the error is wrapped in `UncheckedIOException`. Declare `throws IOException` in the example so callers handle file-opening errors according to the application contract.

## 3. Do not write `Files.lines(...).toList()` and omit closing

The following short snippet can read the data, yet fails to close the stream:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

class UnsafeLineReader {
    static List<String> readAll(Path path) throws IOException {
        // Does not manage close() for the file-backed stream.
        return Files.lines(path, StandardCharsets.UTF_8).toList();
    }
}
```

The terminal operation has consumed the stream, but did not call `close()`. The file resource can therefore stay open until explicitly closed or process termination. In long-running applications, neglecting many such streams can hold file descriptors and OS resources longer than necessary.

Wrap the stream in `try-with-resources`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class SafeLineReader {
    static List<String> readAll(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
            List<String> result = lines.toList();
            System.out.println("Line count: " + result.size());
            return result;
        }
    }
}
```

`try-with-resources` calls `close()` when leaving the block, whether the block exits normally or via an exception. This ensures the resource is released on both success and failure paths.

## 4. Early stopping with `findFirst()` or `limit()` also does not replace `close()`

A short-circuiting terminal operation like `findFirst()` can stop reading before the source is fully consumed. However, stopping processing is not the same as closing the resource.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

class FirstLineReader {
    static Optional<String> firstLine(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
            return lines.findFirst();
        }
    }
}
```

Even when `findFirst()` reads only one line, the `try` block still closes the stream and file. The same rule applies to `limit(1).toList()`, `anyMatch()`, and other terminal operations that can finish early.

Do not decide whether closing is needed based on whether the stream read everything. If a stream owns a resource, close it after completing the work.

## 5. `Files.list()` and `Files.walk()` also return streams that must be closed

Directory-traversal APIs also create streams tied to system resources. Manage them with `try-with-resources`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class DirectoryReader {
    static List<Path> listFiles(Path directory) throws IOException {
        try (Stream<Path> paths = Files.list(directory)) {
            return paths
                .filter(Files::isRegularFile)
                .toList();
        }
    }
}
```

`Files.list()` lists only direct entries in the directory. `Files.walk()` traverses the directory tree depth-first, so it may read more entries and keep resources open throughout traversal:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class TreeReader {
    static List<Path> javaFiles(Path root) throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.toString().endsWith(".java"))
                .toList();
        }
    }
}
```

The returned `Path` list remains usable after the stream closes. However, collecting all paths still requires memory proportional to the number of entries; if the directory tree is very large and you only need to handle one file at a time, process inside the `try` block instead of materializing everything.

## 6. Closing the stream even when processing throws an exception

A major advantage of `try-with-resources` is that the resource is closed even if the terminal operation or processing logic throws an exception:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

class FileProcessor {
    static void process(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
            lines.forEach(line -> {
                if (line.isBlank()) {
                    throw new IllegalArgumentException("Line must not be blank");
                }
                System.out.println(line);
            });
        }
    }
}
```

If a blank line is encountered, the lambda throws `IllegalArgumentException` and traversal stops. When exiting the `try` block, the stream is still closed. If closing also throws an exception while a primary exception is active, Java records the close exception as a suppressed exception per `try-with-resources` rules.

Do not manually place `close()` on a separate line after the terminal operation; an exception path can skip that call. `try-with-resources` makes resource lifecycles clearer and safer.

## 7. `onClose()` registers an action for closing, not for terminal operation completion

`onClose()` registers a close handler. The handler runs only when the stream is closed via `close()`; calling `toList()` or `count()` does not trigger the handler.

```java
import java.util.List;
import java.util.stream.Stream;

try (Stream<String> names = Stream.of("An", "Bình")
        .onClose(() -> System.out.println("Stream closed"))) {
    List<String> result = names.toList();
    System.out.println(result); // [An, Bình]
    // Close handler has not run here yet.
}
// Upon exiting try, close() is called and the handler runs.
```

`onClose()` is useful when building abstractions with resources to release or when observing close timing. It does not replace `try-with-resources`: whoever owns the stream must still ensure `close()` is called.

## 8. Distinguishing `toList()`, `close()`, and `try-with-resources`

| Mechanism | Role | Releases I/O resources? |
| --- | --- | --- |
| `toList()` | Consumes the pipeline and collects elements into an unmodifiable list | Does not close the stream automatically. |
| `findFirst()`, `anyMatch()` | Consumes the pipeline; may stop early | Does not close the stream automatically. |
| `close()` | Closes the stream and runs registered close handlers | Yes, if the stream has close handlers managing resources. |
| `onClose(handler)` | Registers an action to run when the stream is closed | Does not close by itself; only registers a handler. |
| `try-with-resources` | Automatically calls `close()` upon exiting scope | Yes, through the resource's `close()`. |

Typical lifecycle of a file-reading stream:

```text
Open I/O source
    |
    v
Create Stream<String>
    |
    v
Execute pipeline (lazy)
    |
    v
Terminal operation: toList() / findFirst() / forEach()
    |
    v
Exit try-with-resources
    |
    v
close() and release resources
```

A terminal operation marks stream consumption. `close()` marks closing the stream. These two steps are related in usage lifecycle, yet are two separate actions.

## 9. Determining who is responsible for closing the stream

When creating and consuming a stream within the same method, that method can manage the resource with `try-with-resources`. When returning a stream outward, clearly establish ownership: the stream creator should typically document whether the caller is responsible for closing it.

Example of a factory opening a file and returning a stream to the caller:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

class FileStreams {
    /** Caller must close the returned stream. */
    static Stream<String> openLines(Path path) throws IOException {
        return Files.lines(path, StandardCharsets.UTF_8);
    }
}
```

The caller must close the stream:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class FileStreamsClient {
    static List<String> readAll(Path path) throws IOException {
        try (Stream<String> lines = FileStreams.openLines(path)) {
            List<String> allLines = lines.toList();
            System.out.println("Line count: " + allLines.size());
            return allLines;
        }
    }
}
```

If a method receives a stream from a caller, it should not close that stream on its own unless the method contract explicitly transfers ownership. Example of a method that only consumes data:

```java
import java.util.List;
import java.util.stream.Stream;

class StreamNormalizer {
    static List<String> normalize(Stream<String> input) {
        return input
            .map(String::trim)
            .toList();
    }
}
```

The `normalize()` method consumes the stream without closing it. The caller that created the stream remains responsible for closing it if the stream is backed by a resource:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class NormalizeClient {
    static List<String> readAndNormalize(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
            List<String> normalized = StreamNormalizer.normalize(lines);
            System.out.println("Line count: " + normalized.size());
            return normalized;
        }
    }
}
```

This rule prevents two bugs: resource leaks when nobody closes the stream, and premature stream closing when a non-owning component calls `close()` on its own.

## 10. Key takeaways

- `toList()` is a terminal operation; it consumes the stream but does not automatically call `close()`.
- Streams from `Files.lines()`, `Files.list()`, and `Files.walk()` must be closed.
- Use `try-with-resources` to close the stream on both normal completion and exception paths.
- Early stopping via `findFirst()`, `anyMatch()`, or `limit()` does not replace closing resources.
- Lists created with `toList()` remain usable after the stream and source file are closed.
- `onClose()` only registers a handler; the handler executes when `close()` is called.
- When returning a stream to a caller, document who is responsible for closing it; when receiving a stream, respect ownership according to the contract.

Treat consuming data and releasing resources as two separate responsibilities. Call `toList()` when a list result is needed; use `try-with-resources` to manage the lifecycle of streams backed by I/O resources. This prevents file descriptor leaks and keeps applications stable when processing files or directories over long periods.

## References

- [Stream.toList() and BaseStream.close() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [BaseStream – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html)
- [Files.lines() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path,java.nio.charset.Charset))
- [Files.list() and Files.walk() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [The try-with-resources Statement – Java Tutorials](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html)
