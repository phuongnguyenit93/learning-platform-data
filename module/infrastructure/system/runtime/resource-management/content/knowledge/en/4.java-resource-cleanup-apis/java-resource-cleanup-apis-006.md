# Closing Resource-Holding Streams Such as Files.lines and Files.walk

In Java, not every `Stream` object holds external resources. However, several APIs in `java.nio.file.Files` return Streams tied to open files or directories. Key examples are `Files.lines`, `Files.list`, `Files.walk`, and `Files.find`. When using them, calling a terminal operation such as `forEach`, `count`, `findFirst`, or `collect` only consumes the data; that operation does not automatically close the underlying resource.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module, focusing on managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Properly closing resource-holding Streams ensures file descriptors and directory handles are released on time, especially when traversing large directory trees, processing long files, or terminating early due to filter conditions.

## 1. Why Can a Stream Need Closing?

A Stream in Java is a data-processing pipeline. A pipeline typically consists of a data source, intermediate operations such as `filter` and `map`, and a terminal operation such as `count` or `forEach`.

With in-memory data sources, such as `list.stream()`, the pipeline generally does not own OS resources that need closing. In contrast, `Files.lines(path)` must open the file for reading; `Files.walk(path)` and `Files.list(path)` must access directories and can hold directory streams during traversal.

These Streams implement `AutoCloseable` via `BaseStream`. Calling `close()` runs registered close handlers and releases resources managed by the Stream source. Therefore, they must be placed in a scope with explicit closing responsibility.

| Stream Source | Emitted Data | Resource to Watch |
|---|---|---|
| `Files.lines(path)` | Each line of the file | File open for reading |
| `Files.list(directory)` | Direct entries in the directory | Directory stream used for listing |
| `Files.walk(start)` | Paths in the directory tree | Directory streams opened during traversal |
| `Files.find(start, depth, matcher)` | Paths matching the condition | Directory streams and traversal state |

An important point: emitted elements such as `String` or `Path` are not resources that the Stream closes automatically. `close()` closes the I/O source and traversal resources managed by the API. If each element is a separate resource created by the application, the application must still manage that element's lifecycle.

## 2. Terminal Operations Do Not Replace close()

A common misconception is that a Stream closes itself after running a terminal operation. This is not true for Streams backed by underlying resources.

The following example reads the entire file without closing the Stream:

```java
long lineCount = Files.lines(path).count();
```

`count()` returns a result, but that does not mean the file handle has been closed. If this snippet runs repeatedly or processes many files, the number of open file descriptors can climb until the application hits the operating system limit.

Similarly, short-circuiting operations such as `findFirst()`, `anyMatch()`, or `limit()` can stop reading early, but do not automatically call `close()`. Stopping data consumption and terminating the data source lifecycle are two different things.

```java
Optional<String> first = Files.lines(path)
        .filter(line -> line.contains("ERROR"))
        .findFirst();

// The source Stream still needs to be closed.
```

Use try-with-resources to close the Stream on every exit path:

```java
try (Stream<String> lines = Files.lines(path)) {
    Optional<String> first = lines
            .filter(line -> line.contains("ERROR"))
            .findFirst();

    first.ifPresent(System.out::println);
}
```

When leaving the `try` block, Java calls `close()` whether the block finishes normally, throws an exception, or returns early. This is the default approach to use with Streams created from file APIs.

## 3. Closing Streams from Files.lines

### 3.1. Reading a File Line by Line

`Files.lines(Path)` creates a Stream that reads lines lazily. Content is not necessarily loaded completely into the heap when creating the Stream; data is read as the pipeline consumes it. This suits large files, but the file remains open until the Stream is closed.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    }
}
```

Specify the charset explicitly if the file format mandates a particular encoding. The `Files.lines(path)` overload uses UTF-8; the overload taking a `Charset` directly expresses the application's requirement.

### 3.2. Filtering and Aggregating Without Holding Files Long

Operations on the Stream can be executed inside the Stream's scope:

```java
static long countErrorLines(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
                .filter(line -> line.contains("ERROR"))
                .count();
    }
}
```

The `long` result is returned after the pipeline finishes; the file resource is closed before the method returns. This is straightforward because the method both opens and closes the data source in the same scope.

### 3.3. Handling Read Errors

Errors can arise at two points:

- When calling `Files.lines`, opening the file can fail and throw `IOException`.
- When the Stream is consumed, an I/O error occurring during reading can be wrapped in `UncheckedIOException`.

Thus, handling `IOException` only when opening the file is insufficient if the application needs to classify read errors during traversal.

```java
static long countLinesSafely(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    } catch (UncheckedIOException e) {
        IOException cause = e.getCause();
        logReadFailure(path, cause);
        throw e;
    }
}
```

The example above preserves the unchecked error after logging. Depending on the application's contract, the error can be translated into a business exception or left for the caller to handle. What matters is that the try-with-resources block still guarantees the Stream is closed when reading fails.

### 3.4. Do Not Create a Stream Only to Abandon It

Avoid calling `Files.lines` in an expression without retaining the Stream to manage it:

```java
// Avoid: no explicit closing scope.
Files.lines(path).filter(this::isRelevant).forEach(this::handle);
```

Rewrite as:

```java
try (Stream<String> lines = Files.lines(path)) {
    lines.filter(this::isRelevant)
         .forEach(this::handle);
}
```

If a method opens a Stream, that method must close the Stream or explicitly declare that ownership transfers to the caller. Do not leave closing dependent on the garbage collector or when the JVM reclaims objects.

## 4. Closing Streams from Files.list, Files.walk, and Files.find

### 4.1. Files.list: Listing Direct Entries Only

`Files.list(directory)` emits entries directly inside the directory without recursively traversing the entire directory tree.

```java
static List<Path> listRegularFiles(Path directory)
        throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        return entries
                .filter(Files::isRegularFile)
                .collect(Collectors.toList());
    }
}
```

The method returns a materialized list. When `collect` completes and the try block exits, the directory stream is closed. The list contains `Path` objects and does not keep the directory stream open.

### 4.2. Files.walk: Recursive Traversal

`Files.walk(start)` creates a Stream that traverses the directory tree from the starting path. Traversal happens lazily; directories are opened during consumption. The Stream can hold multiple directory streams while traversing, so it must be closed as soon as it is no longer used.

```java
static List<Path> findLogFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName()
                        .toString()
                        .endsWith(".log"))
                .collect(Collectors.toList());
    }
}
```

By default, `Files.walk` does not follow symbolic links when entering linked directories. If passing the `FileVisitOption.FOLLOW_LINKS` option, the application must consider circular links and `FileSystemLoopException` errors. Choosing whether or not to follow symbolic links is a decision about data scope and traversal safety.

### 4.3. Files.find: Filtering by File Attributes

`Files.find` is similar to `Files.walk`, but the predicate receives both the path and `BasicFileAttributes`. This is useful when checking attributes already fetched during traversal without issuing extra metadata reads for each path.

```java
static List<Path> findLargeFiles(Path root, long minBytes)
        throws IOException {
    try (Stream<Path> paths = Files.find(
            root,
            Integer.MAX_VALUE,
            (path, attributes) ->
                    attributes.isRegularFile()
                    && attributes.size() >= minBytes)) {
        return paths.collect(Collectors.toList());
    }
}
```

`Files.find` still returns a Stream that holds traversal resources. The predicate only decides which elements are emitted; it does not replace closing the Stream.

### 4.4. Short-Circuiting When Traversing a Directory Tree

The following example only needs to find the first configuration file:

```java
static Optional<Path> findFirstConfig(Path root)
        throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName()
                        .toString()
                        .equals("application.yml"))
                .findFirst();
    }
}
```

`findFirst()` can stop traversal before walking the entire tree. The try block still closes the Stream and any directory streams being managed. This is especially important for large directory trees or when the target file frequently appears early.

## 5. Lazy Pipelines and Resource Hold Time

Streams use lazy evaluation for intermediate operations. Calls like `filter`, `map`, `sorted`, or `peek` generally only describe the pipeline; they do not necessarily read the entire data source yet.

Example:

```java
Stream<String> lines = Files.lines(path);
Stream<String> errors = lines.filter(line -> line.contains("ERROR"));
// The file is still open; the pipeline has neither been consumed nor closed.
```

If a pipeline is stored in a field, cache, or callback for later use, the file can remain open longer than expected. Resource hold time depends not only on terminal operation execution time, but also on when the Stream is created and closed.

Apply these principles:

- Open the Stream as close to consumption as possible.
- Place consumption inside the same try-with-resources.
- Avoid storing Streams from `Files.lines` or `Files.walk` in shared fields.
- Avoid returning an unclosed pipeline across multiple layers without clearly specifying ownership.
- When only an aggregated result or list is needed, materialize the result inside the scope and close the Stream.
- For short-circuiting operations, still close the Stream immediately after obtaining the result.

A Stream may never be consumed if logic branches change or an exception occurs before the terminal operation. Therefore, creating a Stream that already opened a resource and only then deciding whether to use it easily causes leaks. When conditions allow, check preconditions before calling `Files.lines` or `Files.walk`.

## 6. Returning a Stream from a Method: Who Owns It?

Sometimes an API needs to return a Stream so the caller can decide how to filter or aggregate. In that case, the method creating the Stream has already opened the resource and must transfer ownership to the caller explicitly.

```java
/**
 * Opens the file and returns a Stream.
 * The caller is responsible for closing the returned Stream.
 */
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
```

The caller must close it:

```java
try (Stream<String> lines = openLines(path)) {
    process(lines.filter(line -> !line.isBlank()));
}
```

Do not close the Stream inside the returning method, as the caller would receive an already-closed Stream. Also do not silently hold the Stream in a registry for later closing, unless the API is designed as a resource manager with its own lifecycle.

If an API only accepts a Stream for synchronous processing and does not own it, clearly document the borrowing contract:

```java
static long countNonBlank(Stream<String> lines) {
    // Method consumes the Stream but does not call close().
    return lines.filter(line -> !line.isBlank()).count();
}

try (Stream<String> lines = Files.lines(path)) {
    long count = countNonBlank(lines);
}
```

Here the caller still owns the Stream and closes it. Consuming the Stream inside the method does not transfer ownership automatically.

If a method accepts a Stream and stores it for later processing, the contract is no longer ordinary synchronous borrowing. Ownership must be transferred, specifying which side closes it when work succeeds, fails, is rejected, or is cancelled.

## 7. Closing Streams During Asynchronous Processing

Never open a Stream in a short scope and send it to a worker if that scope closes before the worker finishes.

Incorrect example:

```java
try (Stream<String> lines = Files.lines(path)) {
    executor.submit(() -> lines.forEach(this::process));
}
// The Stream may already be closed before the worker starts.
```

A generally safer approach is passing `Path` to the worker and letting the worker open and close the Stream within its execution scope:

```java
Future<Long> result = executor.submit(() -> {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
                .filter(line -> line.contains("ERROR"))
                .count();
    }
});
```

This ties the file lifecycle to the worker's processing lifecycle. If opening the Stream fails, the task reports the error via the Future; if reading fails, try-with-resources still closes the Stream.

If an already-open Stream must be passed to a worker, treat it as an ownership transfer. The caller only stops being responsible after the executor confirms the task was accepted. The worker closes the Stream upon completion. If submission is rejected, the caller closes the Stream. If a task can be dropped from the queue before running or cancelled before starting, the task management mechanism must release the Stream; one cannot rely solely on `finally` inside the task because the task might never run.

In most situations, passing `Path` or materialized data is easier to manage than passing a Stream holding an open file across an asynchronous boundary.

## 8. Close Handlers and Wrapped Streams

`BaseStream.onClose` allows registering an action to be invoked when the Stream is closed. This is useful when building a wrapper that needs to clean up related resources.

```java
try (Stream<String> lines = Files.lines(path)
        .onClose(() -> metrics.increment("file_stream_closed"))) {
    consume(lines);
}
```

When try-with-resources calls `close()`, registered close handlers are executed. Registering a handler does not automatically make the Stream close when a terminal operation finishes. It only adds work for the actual closing moment.

If a wrapper creates multiple resources, ensure a single Stream close cleans up all resources belonging to the wrapper in the proper order. If a close handler can throw an exception, consider how cleanup errors interact with primary processing errors. try-with-resources keeps the primary exception and records exceptions thrown during closing as suppressed exceptions.

Suppressed exceptions can be inspected for diagnosis:

```java
try (Stream<String> lines = Files.lines(path)) {
    consume(lines);
} catch (IOException e) {
    for (Throwable suppressed : e.getSuppressed()) {
        logCleanupFailure(suppressed);
    }
    throw e;
}
```

Note that read errors during consumption can be `UncheckedIOException`, while file-open or close errors may be expressed per the corresponding exception contract. Record both processing errors and cleanup errors rather than ignoring either one.

## 9. When to Use APIs Other Than Stream?

Streams are convenient for pipeline processing, but are not always the most appropriate API.

### Files.readAllLines or Files.readString

If the file is small and the application genuinely needs the entire content in memory, `Files.readAllLines` or `Files.readString` can be simpler. These methods read during the call and return materialized data, so the caller does not receive a Stream holding an open file.

In exchange, the heap must have enough room for the content and created objects. For large files, reading everything at once can cause heap pressure or increase GC time. Choose between full reading and streaming based on file size, memory limits, and how data is processed.

### DirectoryStream

`Files.newDirectoryStream` returns a `DirectoryStream<Path>`, which is also a resource that must be closed. Use try-with-resources similarly:

```java
try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.log")) {
    for (Path entry : entries) {
        process(entry);
    }
}
```

This API is appropriate when iterating entries with an iterator and using a glob filter. Never omit `close()` just because it is not named Stream.

### Files.walkFileTree

When fine-grained control over traversal is needed—such as pre/post directory processing or deciding to continue/skip subtrees—`Files.walkFileTree` with `FileVisitor` may be a better fit:

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) throws IOException {
        if (attrs.isRegularFile()) {
            process(file);
        }
        return FileVisitResult.CONTINUE;
    }
});
```

This API does not return a Stream for the caller to close. Synchronous traversal completes within the `walkFileTree` call; errors are reported via `IOException` and visitor callbacks. It still performs I/O and may open directory streams internally, but the API manages traversal lifecycles during the call's execution.

## 10. Impact on Runtime Resources

Failing to close Streams from `Files.lines`, `Files.list`, `Files.walk`, or `Files.find` can have impacts beyond the code snippet creating the Stream.

**Rising file descriptors:** each open file consumes a file descriptor. When descriptor counts approach the process or container limit, opening new files or sockets can fail.

**Long-lived directory handles:** a directory tree traversal can hold directory streams during processing. If a pipeline is retained or exits early without closing, traversal resources can persist longer than needed.

**Accumulation under concurrent load:** a single request may open only one Stream, but hundreds or thousands of concurrent requests can hold a large volume of file and directory handles. The longer they are held, the higher the average open resource count climbs.

**Heap and GC pressure:** Stream pipelines and intermediate elements can allocate objects; however, closing the Stream primarily releases I/O resources managed by the source, and does not replace allocation optimization or releasing still-referenced objects.

Monitor:

| Group | Metrics or Signals | Meaning |
|---|---|---|
| File descriptors | Open descriptor count, file-open errors | Detects accumulation of file/socket handles |
| Active Streams | Open Stream count, close count, lifetime | Detects missing closes or overly long scopes |
| Directory traversal | Concurrent traversal count, traversal duration, I/O errors | Detects excessive traversals or long-held directory handles |
| Threads and tasks | Waiting tasks, reading tasks, processing duration | Detects resources held while waiting |
| JVM/container | Heap, allocation rate, CPU, memory limit | Assesses processing cost and overall impact |

A useful alert does not just count created Streams. Compare open vs. closed Streams, file descriptor counts over time, concurrency levels, and processing duration. A continuously widening gap between opens and closes is a signal requiring investigation.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Files.lines(path).count()` directly | File may remain open after terminal operation | Wrap Stream in try-with-resources |
| Assuming `findFirst()` closes itself | Directory/file handle remains held | Close the Stream even when pipeline short-circuits |
| Creating a Stream then using it on only one branch | Stream opened but neither consumed nor closed | Check conditions before opening, or always use try-with-resources |
| Returning a Stream without stating ownership | Caller does not know whether to close it | Document clearly that caller is responsible for closing |
| Closing a Stream in a borrowing-only method | Caller receives a closed Stream | Separate borrowing contracts from ownership-receiving contracts |
| Sending a Stream to an executor then closing in caller | Worker reads an already-closed resource | Have worker open/close via Path or transfer ownership properly |
| Placing cleanup only in the task body | Tasks dropped before running are not cleaned up | Add cleanup for tasks rejected or cancelled before execution |
| Catching only IOException when opening the file | Misses I/O errors while consuming the Stream | Handle `UncheckedIOException` as well |
| Using full-file reading for large files | Heap spikes, heavy GC | Use a Stream with an explicit closing scope or appropriate traversal API |

## 12. Practice and Testing Workflow

When writing code using `Files` Stream APIs, check in order:

1. Determine whether the Stream source opens a file or directory handle.
2. Choose the entity holding ownership: the creating method, the caller, or an asynchronous worker.
3. Place the open point and close point in the same clearly visible scope.
4. Ensure terminal operations, short-circuiting, exceptions, and early returns all go through the closing path.
5. If returning a Stream, state clearly that the caller must close it; if accepting a Stream, state clearly whether the API borrows or receives ownership.
6. If processing asynchronously, prefer passing `Path` so the worker opens/closes it; if transferring a Stream, handle both rejection and tasks dropped before execution.
7. Choose an alternative API if all data is needed in the heap or fine-grained traversal control is required.
8. Observe file descriptor counts and resource hold times in load tests.

Cases to include in tests:

- Reading a file successfully and verifying the Stream is closed.
- File does not exist or lacks read permission.
- Error occurs during reading, not only during opening.
- Short-circuiting terminal operations like `findFirst` or `anyMatch`.
- Exception thrown inside a consumer or predicate.
- Stream returned to caller and caller closes per contract.
- Asynchronous task accepted, rejected, or cancelled before running.
- Traversing a large directory tree and terminating early.
- Repeating operations across many files to observe whether file descriptor counts return to baseline.

A mock Stream with `onClose` can be created to verify the close handler ran:

```java
AtomicBoolean closed = new AtomicBoolean();

try (Stream<String> stream = Stream.of("a", "b")
        .onClose(() -> closed.set(true))) {
    stream.findFirst();
}

if (!closed.get()) {
    throw new AssertionError("Stream was not closed");
}
```

This is a unit-level check of the closing contract. For real file APIs, supplement with integration tests and OS resource observation, because a close handler running does not by itself prove all external resources were released as intended.

## 13. Code Review Checklist

- [ ] Every Stream created from `Files.lines`, `Files.list`, `Files.walk`, or `Files.find` has an entity responsible for closing it.
- [ ] Streams are closed via try-with-resources or an equivalent lifecycle management mechanism.
- [ ] Neither terminal operations nor short-circuiting are assumed to close the Stream automatically.
- [ ] APIs returning Streams clearly document that the caller must close them.
- [ ] APIs accepting Streams clearly document whether they only borrow or take ownership.
- [ ] Lazy pipelines do not hold file or directory handles longer than necessary.
- [ ] Both file-open errors and I/O errors during consumption are handled.
- [ ] Asynchronous tasks do not use a Stream after the caller's scope has closed.
- [ ] Rejection, cancellation, shutdown, and tasks dropped from queues have cleanup paths.
- [ ] Load tests confirm file descriptor and directory handle counts do not grow continuously.

Properly closing resource-holding Streams is a small yet critical part of runtime management. When ownership is clearly defined and closing is tied to execution scope, applications avoid leaked file descriptors, overly long-lived directory handles, and use-after-close errors. This helps Java I/O APIs operate more stably under concurrent load and during long-running workloads.
