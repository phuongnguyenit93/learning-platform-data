# Inner Stream Lifecycle in flatMapping

In the Stream API, `flatMap()` turns each element of a source stream into an inner stream and concatenates the elements of those inner streams into a result stream. A crucial part of the API contract is that **each inner stream returned by the mapper is closed after its contents have been placed into the result stream**.

This rule is especially useful when the inner stream manages resources such as files. For example, `Files.lines(path)` returns a `Stream<String>` that reads a file lazily and keeps the file resource open until the stream is closed. When this stream is returned from a `flatMap()` mapper, `flatMap()` automatically closes it after finishing processing the corresponding source element. An outer stream such as `Files.list(directory)` remains the closing responsibility of the code that created it.

`flatMap()` has been available since Java 8 and remains a current API in Java 9+. The content below focuses on the applicable stream lifecycle contract without relying on internal implementation details.

## Objectives

- Understand the roles of the source stream, inner stream, and result stream in `flatMap()`.
- Know when the mapper is invoked and when the inner stream is closed.
- Distinguish responsibility for closing inner streams from responsibility for closing the outer stream.
- Use `Files.lines()` and `Files.list()` safely in pipelines.
- Handle checked exceptions inside the mapper and understand I/O errors during lazy reading.
- Avoid manually closing, reusing, or retaining references to an inner stream after `flatMap()` has consumed it.

## 1. Three Streams to Distinguish

A pipeline using `flatMap()` can involve three stream layers:

| Component | Role | Example |
| --- | --- | --- |
| Source stream (outer/source stream) | Provides each input element to the mapper | `Files.list(directory)` provides `Path` instances |
| Inner stream (inner/mapped stream) | Created or returned by the mapper for each source element | `Files.lines(path)` provides the lines in a file |
| Result stream (flattened stream) | Concatenates elements from inner streams into a single pipeline | `paths.flatMap(path -> Files.lines(path))` |

As a data example: if the source stream has elements `A` and `B`, and the mapper creates inner streams `[a1, a2]` for `A` and `[b1, b2]` for `B`, then the flattened result is `[a1, a2, b1, b2]` as the pipeline traverses them.

Remember: the result stream is not a pre-built collection. It is still a lazy pipeline; elements are normally processed only when a terminal operation such as `collect()`, `forEach()`, `count()`, `findFirst()`, or `reduce()` runs.

## 2. Inner Stream Closing Contract of `flatMap()`

The Javadoc for `Stream.flatMap()` specifies that each mapped stream is closed after its contents have been placed into the result stream. If the mapper returns `null`, that value is treated as an empty stream.

For each source element, processing can be visualized as follows:

1. A terminal operation begins consuming the pipeline; the mapper is not invoked before this point because the pipeline is lazy.
2. `flatMap()` receives a source element and invokes the mapper for that element.
3. The mapper returns an inner stream.
4. `flatMap()` traverses the elements of the inner stream and passes them down to the next stage of the pipeline.
5. When traversal of the inner stream finishes, `flatMap()` closes the inner stream.
6. The pipeline continues with the next source element.

Thus, if the mapper returns a stream with an `onClose()` handler, that handler runs when the inner stream is closed after its consumption. Code calling `flatMap()` does not need to call `close()` manually on the inner stream.

### 2.1. Inner Streams Are Closed Immediately After Processing Each Source Element

An inner stream does not wait until the entire outer stream finishes to be closed. Each inner stream is closed once its own contents have been processed. Therefore, a pipeline processing thousands of files can open and close each file one by one instead of keeping all files open simultaneously.

### 2.2. Short-Circuiting Terminal Operations

With terminal operations that can stop early, such as `findFirst()`, `anyMatch()`, or `limit()` in the pipeline, traversal of an inner stream may finish before reading all of its elements. The inner stream currently being consumed by `flatMap()` is still closed when that traversal ends.

You should not rely on every element of the inner stream having been read. What is guaranteed here is the closing lifecycle of the inner stream, not full consumption of its data when downstream can short-circuit.

### 2.3. Mapper Returning `null`

If the mapper returns `null`, `flatMap()` treats it as an empty stream. Nevertheless, a clearer way to write it is usually to return `Stream.empty()` to state the intent explicitly and avoid an unclear null value:

~~~java
Stream<String> names = users.flatMap(user -> {
    List<String> aliases = user.aliases();
    return aliases == null ? Stream.empty() : aliases.stream();
});
~~~

In this snippet, `Stream.empty()` makes it explicit that no elements are emitted.

## 3. Inner Streams and I/O Resources

`Stream<T>` extends `BaseStream<T, Stream<T>>`, and `BaseStream` implements `AutoCloseable`. Several I/O APIs return streams backed by external resources:

- `Files.lines(path)` and `Files.lines(path, charset)` read file contents lazily; the stream must be closed to release the file.
- `Files.list(directory)` lists directory entries and keeps a directory stream open; the stream must be closed.
- `Files.walk(path)` also returns a stream managing directory-tree traversal resources; the stream must be closed.

When an I/O stream is returned as the result of a `flatMap()` mapper, it is an inner stream and is closed by `flatMap()` after consumption. An I/O source stream does not automatically become an inner stream just because it precedes `flatMap()`; the caller that created the source stream must still manage closing it.

### 3.1. Example with `Files.lines()`

~~~java
try (Stream<Path> paths = Files.list(directory)) {
    List<String> lines = paths
        .flatMap(path -> {
            try {
                return Files.lines(path, StandardCharsets.UTF_8);
            } catch (IOException exception) {
                throw new UncheckedIOException(exception);
            }
        })
        .collect(Collectors.toList());
}
~~~

In this example:

- `paths` is the source stream created by `Files.list()`. The try-with-resources block closes `paths` when exiting the block.
- Each time the mapper is invoked, `Files.lines()` creates an inner stream for one file.
- `flatMap()` consumes and closes that inner stream after finishing processing the corresponding file.
- `collect()` consumes the pipeline; the terminal operation itself does not close the source stream.

Do not wrap `Files.lines()` in another try-with-resources inside the mapper and return the stream out of it. If the stream is closed before being returned, `flatMap()` will receive an already-closed stream and cannot read the data.

### 3.2. The Outer Stream Is Not Closed Automatically Just Because the Pipeline Finishes

A terminal operation completes data consumption, but it does not automatically call `close()` on the stream. This applies to outer streams holding I/O resources. Close the outer stream using try-with-resources or call `close()` within a clear lifecycle-management construct.

For example, `Files.list(directory)` must be closed by the code that called it, even though each `Files.lines(path)` inside is automatically closed by `flatMap()`.

### 3.3. Avoid Reusing Inner Streams

A stream can be consumed only once. Moreover, an inner stream returned from the mapper will be closed by `flatMap()` per the contract. Do not store the inner stream in a shared variable to keep reading after the mapper returns, and do not return the same stream instance repeatedly across multiple source elements.

If you need to read the data again, create a new stream from the corresponding source or materialize the data into a collection if size and memory requirements permit.

## 4. Exceptions in the Mapper and During Reading

### 4.1. Checked Exceptions When Opening the Inner Stream

The `flatMap()` mapper accepts a `Function`, whose `apply()` method does not declare checked exceptions. Meanwhile, `Files.lines()` declares `IOException`. Therefore, when opening a stream inside the mapper, you must handle the checked exception there or wrap it into an unchecked exception.

~~~java
paths.flatMap(path -> {
    try {
        return Files.lines(path, StandardCharsets.UTF_8);
    } catch (IOException exception) {
        throw new UncheckedIOException(exception);
    }
});
~~~

`UncheckedIOException` preserves the original cause in `getCause()`. The caller can catch `UncheckedIOException` around the terminal operation to handle I/O errors.

### 4.2. Errors Occurring During Lazy Reading

`Files.lines()` opens the file and returns a stream for lazy reading. Some I/O errors may appear only when the terminal operation actually traverses the lines. Those errors are reported as `UncheckedIOException` during stream processing.

Consequently, catching `IOException` only inside the mapper is not enough to handle all read errors. If you need to translate errors into a business message or log them, consider catching `UncheckedIOException` around the terminal operation and inspecting the cause.

### 4.3. Inner Streams Are Still Closed When Processing Fails

Closing the inner stream is part of the `flatMap()` contract. When inner stream traversal terminates due to an error, the managed inner stream is also closed. If the close operation fails, suppressed exception rules similar to try-with-resources may apply to the primary error and the close error.

Do not catch and silently ignore resource-closing errors. If `close()` can report errors important to application correctness, let the error propagate or handle it according to an explicit error policy.

## 5. Complete Example: Two Resource Layers

This example creates a temporary directory with two files. `Files.list()` provides the outer stream of paths. The mapper uses `Files.lines()` to open an inner stream for each file. Each inner stream has an `onClose()` handler to observe when `flatMap()` closes it; the outer stream has its own handler and closes only when the try-with-resources block exits.

**File:** `FlatMapResourceLifecycleDemo.java`

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FlatMapResourceLifecycleDemo {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("flatmap-lifecycle-");
        Path first = directory.resolve("01.txt");
        Path second = directory.resolve("02.txt");

        try {
            Files.write(first, Arrays.asList("alpha", "beta"), StandardCharsets.UTF_8);
            Files.write(second, Arrays.asList("gamma", "delta"), StandardCharsets.UTF_8);

            try (Stream<Path> paths = Files.list(directory).onClose(
                    () -> System.out.println("outer stream closed"))) {
                List<String> lines = paths
                    .sorted()
                    .flatMap(path -> {
                        try {
                            return Files.lines(path, StandardCharsets.UTF_8).onClose(
                                () -> System.out.println(
                                    "inner stream closed: " + path.getFileName()
                                )
                            );
                        } catch (IOException exception) {
                            throw new UncheckedIOException(exception);
                        }
                    })
                    .collect(Collectors.toList());

                System.out.println(lines);
            }
        } finally {
            Files.deleteIfExists(first);
            Files.deleteIfExists(second);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 FlatMapResourceLifecycleDemo.java
java FlatMapResourceLifecycleDemo
~~~

Output:

~~~text
inner stream closed: 01.txt
inner stream closed: 02.txt
[alpha, beta, gamma, delta]
outer stream closed
~~~

Order explanation:

1. `paths.sorted()` sorts file names so the example has deterministic output instead of depending on filesystem directory-listing order.
2. When `flatMap()` finishes reading `01.txt`, its inner stream is closed and the handler prints `inner stream closed: 01.txt`.
3. Then the inner stream of `02.txt` is closed similarly.
4. `collect()` creates the result list and the program prints the list.
5. On exiting the try-with-resources block, the outer stream from `Files.list()` is closed and its handler prints `outer stream closed`.

The example demonstrates that closing the two kinds of streams happens at different times and is managed by two separate parties.

## 6. Flattening Variants

The Stream API provides primitive variants:

- `flatMapToInt()` maps each element to an `IntStream` and concatenates the `int` values.
- `flatMapToLong()` maps to a `LongStream`.
- `flatMapToDouble()` maps to a `DoubleStream`.

They share the same goal of flattening primitive inner streams. When a mapper returns a primitive inner stream with a close handler, apply the mapped-stream lifecycle principles and check the corresponding API contract.

## 7. Common Mistakes

| Mistake | Cause | How to Fix |
| --- | --- | --- |
| Forgetting to close `Files.list()` | Assuming `flatMap()` also closes the source stream | Manage the outer stream with try-with-resources |
| Closing the inner stream manually before returning | Mapper returns an already-closed stream | Return an open stream; let `flatMap()` close it after consumption |
| Keeping the inner stream to reuse it | A stream can be consumed only once and `flatMap()` closes mapped streams | Create a new stream or collect the data you need to keep |
| Using one inner stream for multiple source elements | Multiple mapper invocations return the same consumed/closed instance | Create a new stream for each source element |
| Catching `IOException` only when opening the file | Lazy read errors may occur in the terminal operation as `UncheckedIOException` | Handle both open-time errors and consumption-time errors |
| Assuming `collect()` automatically closes the outer stream | Terminal operations only consume the pipeline | Close resource-backed streams with try-with-resources |
| Returning `null` from the mapper | Less readable output and obscures the no-data case | Return `Stream.empty()` to express intent clearly |
| Using `peek()` to call `close()` manually | Mixes resource-management logic into element processing and may close at the wrong time | Rely on `flatMap()`'s automatic closing contract for inner streams |

## 8. Best Practices

1. Clearly identify which stream is the source and which stream is created by the mapper.
2. Whenever the mapper returns a stream, assume that stream will be consumed and closed by `flatMap()`.
3. Each source element should create a new inner stream; never share an already-used stream.
4. Close resource-backed outer streams with try-with-resources, even after the terminal operation completes.
5. Do not close the inner stream before returning it from the mapper.
6. With `Files.lines()`, handle `IOException` on open and account for `UncheckedIOException` during lazy reads.
7. Use `Stream.empty()` when a source element produces no child data.
8. When observing the lifecycle, use `onClose()` in tests or diagnostics; do not depend on internal implementation details.

## 9. Self-Check

- Does `flatMap()` close each inner stream returned by the mapper? Yes, after the contents of the mapped stream have been placed into the result stream.
- If the mapper returns `null`, how does `flatMap()` handle it? It treats it as an empty stream.
- Does `flatMap()` automatically close the outer stream created by `Files.list()`? No. The code that created the outer stream must still close it.
- Does the terminal operation `collect()` automatically call `close()` on the stream? No. The terminal operation consumes the data; closing must be managed separately.
- Why shouldn't you return the same stream instance for multiple source elements? Because a stream can only be consumed once and a mapped stream is closed after use.
- Why does `Files.lines()` inside the mapper need to wrap `IOException` into an unchecked exception? Because the mapper function does not declare checked exceptions.
- When can file reading errors occur? They can occur when the terminal operation consumes the stream, because `Files.lines()` reads data lazily.
- In the example, why does the inner stream close before the outer stream? `flatMap()` closes each mapped stream after processing a file; try-with-resources closes the outer stream when exiting the block.

Core takeaway: **`flatMap()` is responsible for closing each inner stream returned by the mapper; the code that creates the source stream is responsible for closing the outer stream.** Separating these two lifecycles ensures files and directory streams are released on time, even if the pipeline short-circuits or throws an error.