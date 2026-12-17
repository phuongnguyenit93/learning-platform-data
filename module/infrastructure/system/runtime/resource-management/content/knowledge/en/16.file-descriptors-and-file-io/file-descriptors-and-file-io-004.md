# Managing DirectoryStream, Files.list, and Files.walk

## Objectives

Java NIO provides multiple ways to read directory contents and traverse directory trees. `DirectoryStream` allows iterating directly over entries in a single directory; `Files.list` returns a `Stream` for first-level entries; `Files.walk` creates a `Stream` that recursively traverses a directory tree. These APIs are convenient, but all of them can hold operating system file descriptors or handles during traversal.

A common issue is code that closes the stream only after successful processing, returns the stream from a method and loses track of ownership, or uses a short-circuiting terminal operation assuming the resource closes itself automatically. With large directories, deep traversals, or high concurrency, these mistakes can exhaust file descriptors, raise the open-handle count, and cause new file-open operations to fail.

After this lesson, learners can:

- Distinguish `DirectoryStream`, `Files.list`, and `Files.walk`.
- Identify operating system resources held throughout traversal.
- Use try-with-resources to close at the right time, even when exceptions occur.
- Understand laziness, limits, and error behavior of `Stream`s returned by `Files`.
- Control traversal depth, symbolic links, loops, and ordering.
- Choose `Files.walkFileTree` when per-entry handling or fine-grained traversal control is needed.
- Avoid holding too many directory handles and file descriptors in concurrent tasks.

The examples use Java NIO.2 and assume the application already has access permissions to the corresponding paths. Function names such as `processEntry()` or `recordFailure()` represent illustrative logic to be replaced by your application's implementation.

## 1. File Descriptors and Directory Handles During Traversal

On an operating system, a file descriptor or handle represents a resource currently open by a process. Depending on the platform, reading a directory may require holding a directory handle while iterating over entries.

Java NIO APIs can hide OS details, but they do not eliminate resource lifecycles:

- `DirectoryStream` opens a directory iteration stream and must be closed.
- `Files.list` returns a lazy `Stream` bound to directory contents; the `Stream` must be closed.
- `Files.walk` returns a lazy `Stream` traversing a directory tree; the `Stream` must be closed.
- A single traversal may open additional directory handles as it descends into subdirectories.

Do not treat these APIs like collections already residing on the heap. Before a terminal operation finishes or the stream is closed, the underlying data source and backing resources may remain open.

## 2. DirectoryStream: Iterating Over Direct Entries

`DirectoryStream` is a closeable API used to iterate over direct entries in a directory. It does not automatically recurse into subdirectories.

Example:

~~~java
Path directory = Path.of("/var/app/data");

try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
}
~~~

Upon exiting the `try` block, `DirectoryStream` is closed whether the loop completes normally or throws an exception. This is the default usage pattern to choose.

### Filtering Entries When Opening the Stream

You can pass a glob pattern:

~~~java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory, "*.log")) {
    for (Path entry : entries) {
        processLog(entry);
    }
}
~~~

Or pass a `DirectoryStream.Filter`:

~~~java
DirectoryStream.Filter<Path> regularFiles =
    entry -> Files.isRegularFile(entry);

try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory, regularFiles)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
}
~~~

The filter is applied during iteration. It can throw `IOException`; in that case, iteration may throw `DirectoryIteratorException` wrapping the I/O error. Avoid performing heavy work or calling remote services inside the filter because filtering extends how long the directory handle is held.

### Limitations of DirectoryStream

- Provides only direct entries in the opened directory.
- Allows obtaining only a single iterator; do not use multiple independent iterators on the same `DirectoryStream`.
- Return order is not guaranteed.
- The set of entries can change during iteration; do not treat the result as a consistent snapshot.
- `DirectoryStream` must be closed after use.

`DirectoryStream` fits when you only need to iterate over one directory, want to filter at the source, or want lifecycle control via an explicit `AutoCloseable` object.

## 3. Files.list: A Stream of First-Level Entries

`Files.list(directory)` returns a `Stream<Path>` containing direct entries in the directory. The `Stream` is populated lazily and attached to a directory handle; therefore, the caller must close the `Stream`.

Example:

~~~java
try (Stream<Path> entries = Files.list(directory)) {
    entries.forEach(this::processEntry);
}
~~~

There is no need to create a `DirectoryStream` manually inside. `Files.list` provides the `Stream` abstraction, but resource-closing responsibility still belongs to the caller.

### Selecting Only Regular Files

~~~java
try (Stream<Path> entries = Files.list(directory)) {
    List<Path> files = entries
        .filter(Files::isRegularFile)
        .toList();

    files.forEach(this::processFile);
}
~~~

This example materializes the result into a `List` before exiting the `try` block. The `Stream` is closed afterward. The `List` holds `Path` objects on the heap without keeping the directory stream open.

If the directory has millions of entries, calling `toList()` can consume large amounts of heap. When sequential processing suffices, process each entry inside the `try` block rather than accumulating everything.

### Files.list Is Not Recursive

`Files.list` lists only the contents of the passed directory. If an entry is a directory, the stream yields that directory's `Path` without automatically descending into it.

To traverse a directory tree, use `Files.walk` or `Files.walkFileTree`.

## 4. Files.walk: A Lazy Stream Traversing a Directory Tree

`Files.walk(root)` creates a `Stream<Path>` starting from `root` and traverses entries beneath it depth-first. `root` itself is also an element of the stream. Traversal runs lazily as the stream is consumed.

Example:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(this::processPath);
}
~~~

The `Stream` must be closed even if the terminal operation stops early or processing an entry throws an exception. Try-with-resources ensures the traversal source is closed.

### Selecting Only Regular Files

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(this::processFile);
}
~~~

`Files.isRegularFile` checks the attributes of a symbolic link's target by default. If you need to distinguish the symbolic link itself from its target file, use `LinkOption.NOFOLLOW_LINKS` or read `BasicFileAttributes` with the appropriate options.

### Limiting Depth

The `Files.walk(root, maxDepth)` overload limits the number of levels from `root`:

~~~java
try (Stream<Path> paths = Files.walk(root, 2)) {
    paths.forEach(this::processPath);
}
~~~

`maxDepth` of `0` visits only `root`. A value of `1` includes `root` and its direct entries. Limiting depth prevents scanning too deeply or inadvertently entering data areas larger than intended.

## 5. Lazy Evaluation and When Errors Occur

`Files.list` and `Files.walk` return a `Stream` before all contents are read. Creating the stream can fail immediately with `IOException` if the root directory cannot be opened. However, errors occurring during traversal can surface later, when the terminal operation consumes data.

With `Files.list` and `Files.walk`:

- `IOException` when opening or initializing traversal is thrown directly from the `Stream` creation call.
- `IOException` raised while the stream is being consumed is typically wrapped in `UncheckedIOException`.
- `RuntimeException` from callbacks or filters still propagates as a regular runtime exception.
- Resource-closing errors can appear during `close`; try-with-resources preserves the primary error and attaches additional close errors as suppressed exceptions.

Error handling example:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(path -> {
        try {
            processPath(path);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    });
} catch (UncheckedIOException e) {
    IOException cause = e.getCause();
    reportTraversalFailure(cause);
}
~~~

In this example, `IOException` from `processPath` is converted to `UncheckedIOException` to pass through `Consumer`. Traversal I/O errors can also be wrapped similarly. If processing must continue when an individual file fails, catch the error around that entry's operation, record it, and proceed per business policy.

Do not catch every `Exception` externally and ignore it. Distinguish an inability to read a single file from an inability to continue traversing the directory.

## 6. Always Close the Stream Even When Terminal Operations Stop Early

Operations such as `findFirst()`, `anyMatch()`, `limit()`, or a callback throwing an exception can stop the pipeline from consuming data before traversing everything.

A short-circuiting terminal operation does not replace closing the `Stream`.

Example:

~~~java
Optional<Path> firstLog;
try (Stream<Path> entries = Files.list(directory)) {
    firstLog = entries
        .filter(path -> path.toString().endsWith(".log"))
        .findFirst();
}
~~~

Once the first matching entry is found, the stream does not need to read the remaining entries. Yet the directory stream still must be closed with try-with-resources.

Similarly:

~~~java
boolean containsConfig;
try (Stream<Path> paths = Files.walk(root)) {
    containsConfig = paths.anyMatch(
        path -> path.getFileName().toString().equals("config.yml")
    );
}
~~~

If returning the result of a terminal operation directly from inside the `try` block, values such as `Optional` or `boolean` remain valid after the `Stream` closes. Do not return the `Stream` outside if the underlying resource is closed by the same method.

## 7. Do Not Return a Stream That Has Lost Ownership

Error-prone pattern:

~~~java
public Stream<Path> listFiles(Path directory) throws IOException {
    return Files.list(directory);
}
~~~

This pattern transfers ownership to the caller without stating clearly that the caller must close the `Stream`. If the caller forgets to close it, the directory handle can remain held for a long time.

There are two clear design directions:

### Approach 1: Method Consumes and Closes the Stream

~~~java
public List<Path> listFiles(Path directory) throws IOException {
    try (Stream<Path> paths = Files.list(directory)) {
        return paths.filter(Files::isRegularFile).toList();
    }
}
~~~

The caller receives a materialized collection rather than an open resource. This fits when the result count is bounded.

### Approach 2: Transfer Ownership with an Explicit Contract

~~~java
public Stream<Path> openPaths(Path root) throws IOException {
    return Files.walk(root);
}
~~~

If the API truly needs to return a `Stream`, the method documentation must state that the caller owns the `Stream` and is required to close it with try-with-resources. The caller must close it even on short-circuiting or error paths.

When designing internal libraries, prefer callbacks or visitors if you want to keep resource lifecycle control on the API-provider side.

## 8. Symbolic Links and Directory Loops

By default, `Files.walk` does not follow symbolic links. It may yield the `Path` of a symbolic link as an entry, but does not descend into the target directory through that link.

To follow symbolic links, pass `FileVisitOption.FOLLOW_LINKS`:

~~~java
try (Stream<Path> paths = Files.walk(
        root,
        FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(this::processPath);
}
~~~

Following links can cause traversal to leave the expected directory tree or create cycles. For instance, a directory may contain a symbolic link pointing back to a parent directory.

When `FOLLOW_LINKS` is enabled, the API has cycle detection and can throw `FileSystemLoopException`. The error can appear while consuming the `Stream`, wrapped in `UncheckedIOException`.

### Follow Links Only When Explicitly Required

Before enabling `FOLLOW_LINKS`, verify:

- Is it necessary to read the target contents of symbolic links?
- Is leaving `root` permitted?
- Should links to other mounts or volumes be blocked?
- How should cycles and permission errors be handled?
- Are depth or entry-count limits in place to prevent overly large traversals?

If security requires traversing strictly within a base region, checking normalized paths alone may be insufficient against concurrent symlink changes (TOCTOU). With untrusted data, design access control and file operations tailored to the filesystem rather than relying on a single `Path` check.

## 9. Files.walk and Files.find

`Files.find` is similar to `Files.walk`, but allows a predicate taking both `Path` and `BasicFileAttributes`:

~~~java
try (Stream<Path> matches = Files.find(
        root,
        5,
        (path, attrs) ->
            attrs.isRegularFile()
                && attrs.size() > 1024 * 1024)) {
    matches.forEach(this::processLargeFile);
}
~~~

The predicate receives attributes already read during traversal. This can avoid extra `Files.size()` or `Files.isRegularFile()` calls per `Path`, reducing repeated metadata lookups.

`Files.find` still returns a `Stream` that must be closed. It can also raise `IOException` during traversal, wrapped as `UncheckedIOException` during consumption.

Choose `Files.find` when filtering criteria depend on `BasicFileAttributes`. Choose `Files.walk` when you need a flexible `Stream` pipeline or filter only by `Path`.

## 10. When to Use Files.walkFileTree?

`Files.walkFileTree` uses a `FileVisitor` to traverse a directory tree via callbacks. This API fits when you need explicit control before/after entering a directory, per-entry error handling, or conditional termination of traversal.

Example:

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult visitFile(
            Path file,
            BasicFileAttributes attrs) {
        if (attrs.isRegularFile()) {
            processFile(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file,
            IOException exc) {
        recordUnreadablePath(file, exc);
        return FileVisitResult.CONTINUE;
    }
});
~~~

`walkFileTree` runs traversal within the method call and does not return a `Stream` for the caller to manage. It still performs I/O and opens backing resources during traversal, but the API manages the traversal lifecycle inside the call.

Key callbacks:

- `preVisitDirectory`: invoked before processing entries in a directory.
- `visitFile`: invoked for a file or an entry not opened as a directory.
- `visitFileFailed`: invoked when an entry cannot be accessed.
- `postVisitDirectory`: invoked after traversing a directory's contents or upon a traversal error.

`FileVisitResult` options:

- `CONTINUE`: continue traversal.
- `SKIP_SUBTREE`: skip the current directory's contents in the appropriate callback.
- `SKIP_SIBLINGS`: skip remaining sibling entries at the same level.
- `TERMINATE`: stop the entire traversal.

### Example: Skipping a Cache Directory

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult preVisitDirectory(
            Path dir,
            BasicFileAttributes attrs) {
        if (dir.getFileName() != null
                && dir.getFileName().toString().equals("cache")) {
            return FileVisitResult.SKIP_SUBTREE;
        }
        return FileVisitResult.CONTINUE;
    }
});
~~~

### Example: Limiting Depth

~~~java
Files.walkFileTree(
    root,
    EnumSet.noneOf(FileVisitOption.class),
    3,
    new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) {
            processEntry(file);
            return FileVisitResult.CONTINUE;
        }
    }
);
~~~

`walkFileTree` fits when you need `maxDepth`, `FileVisitResult`, `visitFileFailed` handling, before/after directory hooks, or finer-grained traversal error control than a `Stream` pipeline provides.

## 11. Resource Closing and Exception Handling

Try-with-resources is the simplest way to ensure `DirectoryStream` and `Stream` are closed:

~~~java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
} catch (IOException | DirectoryIteratorException e) {
    reportDirectoryReadFailure(e);
}
~~~

With `Files.list` and `Files.walk`:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(this::processPath);
} catch (IOException e) {
    reportOpenFailure(e);
} catch (UncheckedIOException e) {
    reportTraversalFailure(e.getCause());
}
~~~

`IOException` can be thrown directly when creating the `Stream`, such as when opening the root directory. `Stream.close()` does not declare checked `IOException`; I/O errors from the stream's close handler are propagated as unchecked, typically `UncheckedIOException`. I/O errors during traversal are also wrapped in `UncheckedIOException`. With `DirectoryStream`, `close()` declares `IOException`, and try-with-resources can preserve the primary error while attaching additional close errors as suppressed exceptions.

Do not place `close()` only on a separate success branch. If a callback throws an exception, the stream still must be closed.

## 12. Resources and Traversal Depth

`Files.walk` traverses lazily, but deep traversals can hold several directory handles while descending the tree. Actual resource usage depends on the implementation, filesystem, and traversal state; do not assume a single walk uses a fixed single descriptor.

If many `Files.walk` operations run concurrently across multiple roots, directory handles can grow with task count and depth. Dangerous patterns:

- Opening a stream per request and storing it in a collection.
- Creating a stream and never calling `close`.
- Traversing many deep trees in parallel without concurrency limits.
- Inside a traversal's callback, opening another traversal and keeping both alive.
- Using parallel streams without measuring active I/O and handle counts.

Solutions:

- Close streams as early as possible.
- Limit the number of concurrent traversals.
- Use `maxDepth` if business logic does not need to traverse the entire tree.
- Process entries in streaming fashion rather than materializing everything.
- Avoid nesting multiple open traversals.
- Monitor file descriptor/handle counts and stream hold times.

## 13. Do Not Confuse Path Count on Heap with Open Files

A `Path` is an object describing a filesystem location; a `Path` itself is not equivalent to an open file descriptor.

However, a `Stream` from `Files.list` or `Files.walk` can hold directory handles while being consumed. If you collect `Path`s into a `List` and close the `Stream`, the `Path` objects remain usable for subsequent filesystem operations, though opening those files may fail if they are deleted, renamed, or have permissions changed.

If you need to read file contents, open and close each file with its own lifecycle:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(path -> {
             try (BufferedReader reader =
                      Files.newBufferedReader(path)) {
                 processContents(reader);
             } catch (IOException e) {
                 recordFileFailure(path, e);
             }
         });
}
~~~

In this example, `reader` is closed for each file before the callback finishes processing that entry. The outer traversal stream is closed upon completion.

Do not hold many readers or input streams in a collection without concurrency limits and clear ownership.

## 14. Performance and Processing Order

`Files.list` and `Files.walk` do not guarantee entry order. If business logic requires a deterministic order, sort explicitly:

~~~java
try (Stream<Path> paths = Files.list(directory)) {
    paths.sorted(Comparator.comparing(
        path -> path.getFileName().toString()))
        .forEach(this::processEntry);
}
~~~

Sorting requires buffering elements to order them, consuming extra heap and making it unsuitable for extremely large directories without pagination or external sorting strategies.

### Parallel Streams

You can call `parallel()` on a `Stream`, but do not assume parallel traversal will automatically be faster:

- The filesystem may be bottlenecked by I/O, metadata lookups, or storage latency.
- Multiple concurrent callbacks can open more files and connections.
- Processing order is not guaranteed.
- An exception from one worker can fail the pipeline while other tasks have already started.
- It is difficult to cap handle counts accurately if callbacks open resources themselves.

If processing in parallel, use an executor with explicit concurrency limits and ensure each callback closes its own resources. Benchmark against the actual filesystem and directory tree size.

## 15. Traversing a Directory That Changes While Running

`DirectoryStream`, `Files.list`, and `Files.walk` do not provide a consistent snapshot of the filesystem. If another process creates, deletes, or renames entries during traversal, results may reflect states from different points in time.

Consequently:

- An entry may disappear after being listed but before being opened.
- File attributes may change between metadata inspection and processing.
- A newly created directory may not appear in the ongoing traversal results.
- Access permissions may change mid-traversal.

Design processing to tolerate races: check and open the file within the same processing scope, catch `NoSuchFileException` or `AccessDeniedException` per policy, and do not assume a listing proves the file still exists.

If a consistent snapshot is required, use filesystem or application mechanisms such as volume snapshots, manifests/versions, or coordinated locking; standard traversal APIs do not provide such snapshots themselves.

## 16. Large Paths, Permissions, and Operational Limits

Traversal can encounter:

- `AccessDeniedException` when lacking read permission on a directory or entry.
- `NoSuchFileException` when an entry disappears.
- `FileSystemLoopException` when following symbolic links creates a cycle.
- `IOException` caused by storage devices, mounts, or filesystem errors.
- `SecurityException` from a security manager or provider in environments where applicable.
- `UncheckedIOException` when I/O errors occur while consuming a `Stream`.

Set operational limits:

- Explicitly configured and permission-checked root paths.
- Appropriate `maxDepth`.
- Time or entry-count limits where possible.
- Limits on concurrent traversals.
- Policies for permission errors and missing files.
- Metrics for entry counts, duration, errors, and open resources.

Do not log endless repeated stack traces for every denied entry in a large tree. Aggregate error counts by type and log samples while retaining enough context for investigation.

## 17. Diagnosing Held File Descriptors and Directory Handles

When file descriptors or handles grow continuously, check both the open resource count and where they are created. A single point-in-time observation can miss a slow leak; compare multiple samples over time and against load.

On Linux:

~~~bash
lsof -p <pid>
ls -l /proc/<pid>/fd
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

`lsof` helps inspect open files, sockets, or pipes. The `/proc/<pid>/fd` directory lists the process's descriptors; counting entries helps track trends. Access permissions and tools may vary by container, namespace, or system configuration.

On Windows, you can inspect a process's Handle Count via Performance Monitor or Process Explorer. Handle count is the sum of many handle types, not just files; correlate handle types with application stacks or activity before concluding there is a file leak.

In the application, record:

- Number of active traversals and the lifetime of each traversal.
- Root path and maximum depth being traversed.
- Entries processed and error counts by type.
- Files/sockets/connections opened concurrently by callbacks.
- Duration from stream/reader open to close.
- Count of cancellations or exceptions occurring before cleanup.

If the descriptor count increases with active requests and drops when load subsides, that may be normal concurrency. If the descriptor count does not drop after work finishes, check for unclosed `Stream`s, callbacks retaining readers, traversals stored in collections, or abandoned tasks.

Do not forcibly close descriptors from outside the process to fix leaks. Doing so can corrupt application state; fix ownership and cleanup paths where the resource is opened.

## 18. Safe Traversal-Wrapping API Pattern

If multiple components need to process directory trees, create a callback method to keep ownership within a single scope:

~~~java
public void forEachRegularFile(
        Path root,
        Consumer<Path> action) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        paths.filter(Files::isRegularFile)
             .forEach(action);
    } catch (UncheckedIOException e) {
        throw e.getCause();
    }
}
~~~

The example converts `UncheckedIOException` back to `IOException` for the caller. `Consumer` does not declare checked exceptions, so if `action` needs to perform I/O, handle errors inside the callback or use a custom functional interface declaring `throws IOException`.

Another option is using `FileVisitor` when you want callbacks with checked `IOException` and explicit per-entry error policies. Do not design an API that returns a `Stream` without clearly stating who must close it.

## 19. Choosing the Right API for the Requirement

| Requirement | Suitable API | Reason |
| --- | --- | --- |
| Iterate direct entries with explicit lifecycle management | `DirectoryStream` | Explicit iterator and close |
| Use `Stream` for contents of one directory | `Files.list` | `Stream` pipeline, non-recursive |
| Traverse a directory tree with a `Stream` pipeline | `Files.walk` | Lazy traversal and filter/map/limit |
| Filter based on `BasicFileAttributes` | `Files.find` | Predicate receives both `Path` and attributes |
| Control callbacks, per-entry errors, skip subtree, or terminate | `Files.walkFileTree` | `FileVisitor` and `FileVisitResult` |
| Process huge counts without retaining all results | `DirectoryStream`, `Files.walk`, or `walkFileTree` in streaming fashion | Process entry-by-entry, close resources early |

No API eliminates the need to manage file descriptors. The main differences lie in the abstraction, traversal control, and how ownership is expressed.

## 20. Operational Checklist

- [ ] `DirectoryStream` is always inside try-with-resources.
- [ ] `Files.list` and `Files.walk` `Stream`s are always closed.
- [ ] Short-circuiting operations such as `findFirst` or `anyMatch` remain inside the `Stream` closing block.
- [ ] Never return a closed `Stream` or fail to transfer ownership clearly to the caller.
- [ ] Do not materialize an entire directory tree if entry counts are unbounded.
- [ ] Use `maxDepth` when full deep traversal is unnecessary.
- [ ] Understand `Files.walk`'s default of not following symbolic links.
- [ ] Enable `FOLLOW_LINKS` only when required and handle `FileSystemLoopException`.
- [ ] Catch `UncheckedIOException` during `Stream` consumption.
- [ ] Distinguish traversal errors from per-file processing errors.
- [ ] Close each file's reader/input stream inside the callback.
- [ ] Limit concurrent traversals and handle hold times.
- [ ] Do not assume entry ordering or a consistent snapshot.
- [ ] Use `walkFileTree` when needing to skip subtrees, handle `visitFileFailed`, or control traversal in detail.
- [ ] Track metrics for entry counts, duration, errors, and file descriptors/handles.

`DirectoryStream`, `Files.list`, and `Files.walk` all require resource lifecycle management. `DirectoryStream` fits a single directory; `Files.list` provides a `Stream` for first-level entries; `Files.walk` lazily traverses a directory tree and must be closed even if the pipeline stops early. When per-entry error handling or traversal branch control is needed, `Files.walkFileTree` provides a more explicit `FileVisitor`. Closing on time, bounding depth and concurrency, and maintaining clear ownership prevent holding file descriptors or directory handles too long.
