# Traversing Directories and Closing Resources When Listing Files

File-based data storage applications often need to traverse directories to find records, catalog data, run maintenance tasks, or prepare backups. Java NIO.2 provides APIs such as `Files.list`, `Files.walk`, `Files.find`, and `DirectoryStream` for this work.

An important point is that directory listing can hold system resources open during traversal. A `Stream<Path>` is not just a collection of paths already sitting in memory: it can read entries on demand and keep a directory handle open until it is closed. If you forget to close the stream or `DirectoryStream`, the application can leak too many resources, causing errors when opening new files or slowing down operational tasks.

After this lesson, learners will be able to:

- Choose `Files.list`, `Files.walk`, `Files.find`, or `DirectoryStream` based on traversal scope.
- Distinguish direct single-level directory listing from recursive directory tree traversal.
- Close streams and directory handles using `try-with-resources`.
- Recognize errors that occur when opening a directory and errors arising during traversal.
- Deliberately handle symbolic links, traversal depth, and large directory trees.
- Design listing tasks suitable for persistent data storage systems.

## 1. Why Traverse Directories?

An application storing each record in its own file might organize data as follows:

    application-data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
        2025/
          11/
            customer-003.json
      temporary/
      backups/

Common tasks that require listing include:

- Displaying the records present in a directory.
- Finding all JSON files across subdirectories.
- Detecting temporary files left behind after an application crash.
- Calculating data volume by group or by time period.
- Creating a manifest listing the files to include in a backup.
- Finding old files under a retention policy to plan cleanup.

Directory listing is an operation that observes structure at a point in time. While the program is traversing, another process can create, rename, or delete entries. Therefore, the resulting list should not be treated as a transactionally consistent snapshot unless the filesystem provides that guarantee.

## 2. Primary Listing APIs in Java

APIs in `java.nio.file` have different scopes and usage styles:

| API | Scope | Result | When to Use |
| --- | --- | --- | --- |
| `Files.list(dir)` | Direct entries in one directory | `Stream<Path>` | Single-level listing |
| `Files.walk(start)` | Directory tree from starting point | `Stream<Path>` | Recursive traversal with Stream pipelines |
| `Files.find(start, depth, matcher, options...)` | Directory tree up to specified depth | `Stream<Path>` | Filtering by path and basic attributes |
| `Files.newDirectoryStream(dir)` | Direct entries in one directory | `DirectoryStream<Path>` | Iterating entry by entry with a loop |
| `Files.walkFileTree(start, visitor)` | Directory tree via callbacks | Traversal result and callbacks | Need fine-grained control over each traversal phase |

`Files.list`, `Files.walk`, and `Files.find` return streams backed by system resources that must be closed. `DirectoryStream` is also a closeable resource. `Files.walkFileTree` manages opening and closing directories within the scope of that call; the caller does not receive a stream or directory stream to hold onto.

## 3. Listing Direct Entries with Files.list

`Files.list(directory)` creates a `Stream<Path>` containing the direct entries in the specified directory. The method does not automatically descend into subdirectories.

Example:

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    Path recordsDirectory = Path.of("application-data", "records");

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries.forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Could not open directory: " + e.getMessage());
    }

The `try-with-resources` block guarantees `entries.close()` is called when the block finishes normally or throws an exception. Closing the stream releases the directory resource used by the listing operation.

### 3.1. Filtering Files by Type and Extension

You can combine Stream filters to process only matching entries:

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .filter(Files::isRegularFile)
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .forEach(System.out::println);
    }

`Files.isRegularFile(path)` follows symbolic links by default when determining entry type. If you want to check the link entry itself without following the link, pass `LinkOption.NOFOLLOW_LINKS`:

    import java.nio.file.LinkOption;

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .forEach(System.out::println);
    }

The `.json` extension is only a naming convention. If file content is critical to business logic, the application still needs to validate the format when reading.

### 3.2. Ordering and Consistency

The order of entries returned by `Files.list` is not guaranteed. If the UI or report requires deterministic order, sort them:

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .sorted()
            .forEach(System.out::println);
    }

Sorting may require buffering elements in memory before emitting results. For very large directories, consider the memory cost and sort only when business logic truly requires it.

## 4. Recursive Traversal with Files.walk

`Files.walk(start)` traverses the directory tree starting at `start`, including the root path and descendant entries. By default, depth is unlimited and symbolic links are not followed.

    import java.nio.file.LinkOption;

    Path storageRoot = Path.of("application-data", "records");

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Could not start tree traversal: " + e.getMessage());
    }

Unlike `Files.list`, `Files.walk` descends into subdirectories. This is convenient for finding all records regardless of whether they are partitioned by year, month, or ID group.

### 4.1. Limiting Depth

The `Files.walk(start, maxDepth, options...)` overload limits the number of directory levels traversed. A depth of `0` includes only the starting path; a depth of `1` includes the starting point and its direct entries.

    try (Stream<Path> paths = Files.walk(storageRoot, 2)) {
        paths.forEach(System.out::println);
    }

Limiting depth is useful when directory structures can grow unexpectedly deep or a task only needs a certain number of levels. It also reduces the scope of work, though it does not replace bounding item counts or execution time when data scales up.

### 4.2. Symbolic Links During Tree Traversal

By default, `Files.walk` does not follow symbolic links. If `FileVisitOption.FOLLOW_LINKS` is passed, traversal can follow links and exit the starting directory tree. Cyclic links can cause a `FileSystemLoopException`.

Enable `FOLLOW_LINKS` only when business requirements demand following links and you have a policy for handling cycles, permissions, and data boundaries. For record stores that need to traverse within a defined root region, the default of not following symbolic links is generally easier to control.

## 5. Using Files.find When Attributes Are Needed

`Files.find(start, maxDepth, matcher, options...)` is similar to `Files.walk`, except the predicate receives both `Path` and `BasicFileAttributes`. This is convenient when the filter condition relies on entry type or attributes already read during traversal.

Example finding JSON files larger than 1 MiB:

    import java.nio.file.attribute.BasicFileAttributes;

    try (Stream<Path> largeJsonFiles = Files.find(
            storageRoot,
            Integer.MAX_VALUE,
            (path, attributes) ->
                attributes.isRegularFile()
                    && path.getFileName().toString().endsWith(".json")
                    && attributes.size() > 1024L * 1024L)) {
        largeJsonFiles.forEach(System.out::println);
    }

`Files.find` can avoid extra `Files` calls to re-read basic attributes inside the predicate. However, the attributes still reflect state at the time the system read them; the file can change afterward.

The value `Integer.MAX_VALUE` in the example allows traversing to the maximum depth representable by the API. If the directory structure has a business-bounded depth, pass an explicit limit to clarify the scope.

## 6. Single-Level Traversal with DirectoryStream

`Files.newDirectoryStream(directory)` opens a `DirectoryStream<Path>` to iterate over direct entries in a directory. You can use a `for-each` loop:

    import java.io.IOException;
    import java.nio.file.DirectoryStream;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory)) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    } catch (IOException e) {
        System.err.println("Could not list directory: " + e.getMessage());
    }

`DirectoryStream` is a closeable resource. Using `try-with-resources` ensures it is released as soon as the loop finishes or when an error occurs.

### 6.1. Filtering by Glob

You can pass a glob pattern to receive only matching names:

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory, "*.json")) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    }

The pattern is interpreted according to the filesystem provider's glob syntax. For example, `*.json` typically matches names ending in `.json` inside the directory currently being traversed. It does not automatically search inside subdirectories.

If a more complex predicate is needed, you can pass a `DirectoryStream.Filter<Path>`. This filter can throw `IOException`, and errors must be handled during iteration.

### 6.2. When to Choose DirectoryStream?

`DirectoryStream` is suitable when you need to iterate directly entry by entry, use a simple glob, or avoid creating a Stream pipeline. It does not recurse automatically. If multi-level traversal is needed, you can combine operations in a controlled way or use `Files.walkFileTree`.

## 7. Closing Resources Properly

### 7.1. Directory-Listing Streams Hold Resources

Ordinary streams may be purely in-memory data-processing pipelines. However, streams created by `Files.list`, `Files.walk`, and `Files.find` are tied to system resources. Elements are typically fetched lazily as the pipeline runs.

Consequently, calling a terminal operation such as `forEach`, `count`, `findFirst`, or `collect` does not automatically close the stream. The stream must still be closed explicitly.

Correct pattern:

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        long fileCount = paths
            .filter(Files::isRegularFile)
            .count();
        System.out.println("File count: " + fileCount);
    }

Resource-leaking pattern:

    Stream<Path> paths = Files.list(recordsDirectory);
    paths.forEach(System.out::println);
    // Stream is not closed here.

If the second snippet is called repeatedly, directory handles can remain held longer than expected. In a long-running process, the number of open resources can grow until hitting the operating system limit.

### 7.2. Using try-with-resources

Both `Stream` and `DirectoryStream` can be managed with `try-with-resources`. This mechanism calls `close()` automatically, even when the block body throws an exception.

    try (Stream<Path> paths = Files.list(recordsDirectory)) {
        paths.filter(Files::isRegularFile)
            .forEach(this::processFile);
    }

If there are multiple resources, you can declare them in the same `try` statement:

    try (Stream<Path> paths = Files.walk(storageRoot);
         var log = Files.newBufferedWriter(logFile)) {
        paths.filter(Files::isRegularFile)
            .forEach(path -> writePath(log, path));
    }

In a real example, `writePath` must handle or wrap `IOException` appropriately because Stream lambdas do not directly accept checked exceptions. When multiple resources are declared, Java closes them in the reverse order of opening.

### 7.3. Closing Early When a Result Is Found

Even when you only need the first element, the stream still needs to be closed:

    Path firstJson;
    try (Stream<Path> paths = Files.walk(storageRoot)) {
        firstJson = paths
            .filter(Files::isRegularFile)
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .findFirst()
            .orElse(null);
    }

`findFirst()` stops the pipeline once a result is found, but stopping processing does not mean closing the resource. The `try` block ensures the stream is closed after obtaining the result.

### 7.4. onClose Does Not Replace try-with-resources

Streams support `onClose` to register an action to run when the stream is closed. It does not cause the stream to close itself after a terminal operation:

    try (Stream<Path> paths = Files.list(recordsDirectory)
            .onClose(() -> System.out.println("Stream closed"))) {
        paths.forEach(System.out::println);
    }

The message only appears when `close()` is called; in the example, `try-with-resources` takes care of that. Do not use `onClose` as a substitute for resource lifecycle management.

## 8. Handling Errors on Open and During Traversal

Errors can occur at two distinct times:

1. **When opening the stream or directory stream:** for example, the directory does not exist, the path is not a directory, or the account lacks access permissions. Calling `Files.list`, `Files.walk`, `Files.find`, or `Files.newDirectoryStream` can throw `IOException`.
2. **During traversal:** the filesystem may change or an entry may become inaccessible. For listing streams, I/O errors encountered while consuming the stream can be wrapped in `UncheckedIOException`. When iterating a `DirectoryStream`, I/O errors in the iterator can be wrapped in `DirectoryIteratorException`.

Example of handling I/O errors in a pipeline:

    import java.io.UncheckedIOException;

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths.forEach(path -> {
            try {
                processFile(path);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        });
    } catch (UncheckedIOException e) {
        System.err.println(
            "I/O error during traversal: " + e.getCause().getMessage()
        );
    } catch (IOException e) {
        System.err.println(
            "Could not start or close traversal: " + e.getMessage()
        );
    }

In a real application, decide whether an error on a single file should halt the entire task or simply record the error and continue. Do not silently ignore errors, especially when building a backup manifest or checking data integrity.

With `DirectoryStream`, you can handle `DirectoryIteratorException` separately if you need the underlying I/O cause:

    import java.nio.file.DirectoryIteratorException;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory)) {
        for (Path entry : entries) {
            processEntry(entry);
        }
    } catch (DirectoryIteratorException e) {
        IOException cause = e.getCause();
        System.err.println("Error reading directory entry: " + cause.getMessage());
    } catch (IOException e) {
        System.err.println("Could not open or close directory: " + e.getMessage());
    }

`processEntry` in the example must handle its own checked exceptions or translate them according to application policy.

## 9. Traversing Large Trees and Controlling Cost

### 9.1. Streams Are Consumed as Pipelines

`Files.walk` and the stream APIs allow filtering, mapping, or processing each path without proactively building a list of all entries upfront. Nevertheless, operations such as `sorted()` or `collect(toList())` may need to buffer many elements in memory.

For large data stores, prefer processing entry by entry:

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths.filter(Files::isRegularFile)
            .forEach(this::enqueueForBackup);
    }

If `enqueueForBackup` pushes every item into an unbounded queue, memory can still grow. Consider bounding the queue, processing in batches, or using back-pressure at the application layer.

### 9.2. Limiting Scope

Do not traverse an entire drive or shared directory if the task only needs the application's data area. Start from the configured root directory, limit depth where possible, and filter early by type or naming convention.

Do not use `Files.isRegularFile` or `Files.size` in a pipeline without understanding filesystem access cost. On network drives or slow filesystems, each attribute read can incur additional I/O.

### 9.3. Avoid Holding Multiple Nested Streams

A common mistake is opening streams for many directories and keeping them all open to process later. This easily leaks too many directory handles. Finish and close one directory's stream before moving to the next, or use `Files.walkFileTree` so the library coordinates opening and closing during traversal.

### 9.4. Listing Results Are Not Snapshots

If another process concurrently adds or deletes files, a traversal may observe a changing set of entries depending on timing and filesystem. If business logic needs a consistent list, coordinate with locking or snapshots at the application or storage-system level. Simply collecting `Path` items into a `List` does not turn the read into an atomic snapshot.

## 10. Using Files.walkFileTree When Fine-Grained Control Is Needed

`Files.walkFileTree` uses `FileVisitor<Path>` to invoke methods at each stage of traversal. This is the right choice when you need to:

- Act before entering a directory (`preVisitDirectory`).
- Process each file (`visitFile`).
- React when an entry cannot be accessed (`visitFileFailed`).
- Act after finishing a directory (`postVisitDirectory`).
- Stop traversal, skip a subtree, or continue based on the return value.

Example counting regular files and logging access errors:

    import java.io.IOException;
    import java.nio.file.FileVisitResult;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.SimpleFileVisitor;
    import java.nio.file.attribute.BasicFileAttributes;

    public class DirectoryCountExample {
        static class CountingVisitor extends SimpleFileVisitor<Path> {
            private long fileCount;

            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attributes) {
                if (attributes.isRegularFile()) {
                    fileCount++;
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file,
                    IOException exception) {
                System.err.println(
                    "Could not access " + file + ": " + exception.getMessage()
                );
                return FileVisitResult.CONTINUE;
            }

            public long getFileCount() {
                return fileCount;
            }
        }

        public static void main(String[] args) throws IOException {
            Path storageRoot = Path.of("application-data", "records");
            CountingVisitor visitor = new CountingVisitor();
            Files.walkFileTree(storageRoot, visitor);
            System.out.println("File count: " + visitor.getFileCount());
        }
    }

The visitor above continues when an entry is inaccessible. For backup or inventory tasks that require completeness, policy may require stopping or marking the result incomplete rather than merely logging. Choose `CONTINUE`, `SKIP_SUBTREE`, or `TERMINATE` according to business requirements.

`walkFileTree` does not follow symbolic links by default. If `FOLLOW_LINKS` is passed, cycles and link traversal errors must be handled. This API takes responsibility for coordinating traversal and releasing directory resources within the call scope; you do not need to wrap a returned stream because the method does not return a stream.

## 11. Complete Example: Building a Record File Catalog

The following example recursively lists JSON files in the data directory, prints only regular files, and closes the stream immediately upon completion.

    import java.io.IOException;
    import java.io.UncheckedIOException;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    public class RecordCatalog {
        public static void printJsonFiles(Path storageRoot) throws IOException {
            Path recordsRoot = storageRoot.resolve("records");

            try (Stream<Path> paths = Files.walk(recordsRoot, 8)) {
                paths
                    .filter(path ->
                        Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
                    .filter(path ->
                        path.getFileName().toString().endsWith(".json"))
                    .forEach(System.out::println);
            } catch (UncheckedIOException e) {
                throw e.getCause();
            }
        }
    }

The method limits depth to eight levels to avoid traversing deeper than the expected structure. It does not follow symbolic links because `FOLLOW_LINKS` is not enabled, and `NOFOLLOW_LINKS` in the file check prevents treating a symbolic link as a regular file. In real systems, `storageRoot` should come from validated configuration; backup creation tasks may need additional per-item error handling and manifest writing.

## 12. Principles to Remember

- `Files.list` lists only direct entries; `Files.walk` and `Files.find` traverse directory trees.
- `DirectoryStream` fits single-level loops and supports glob filtering.
- Streams returned by `Files.list`, `Files.walk`, and `Files.find` must be closed explicitly.
- Use `try-with-resources`; terminal operations do not automatically close streams.
- Close streams even when stopping early via `findFirst`, `limit`, or another short-circuiting operation.
- By default `Files.walk` does not follow symbolic links; enable `FOLLOW_LINKS` only with a cycle and boundary policy.
- Directory entry ordering is not guaranteed. Sorting has memory and time costs.
- Distinguish directory open errors from I/O errors occurring while consuming the stream or iterator.
- For large trees, limit scope and avoid collecting all paths when unnecessary.
- Listing results can change when another process concurrently modifies the directory.
- Choose `walkFileTree` when you need pre/post directory control and per-entry error handling.
- For backups and integrity checks, record incomplete traversals; never report success if files were missed due to access errors.

When you properly manage the lifecycle of streams and directory handles, applications can traverse file stores reliably over long periods. This forms the foundation for cataloging, backup, recovery, and maintenance tasks in persistent Java data storage.
