# Traversing Directory Trees and Properly Closing Resource Streams in Java 27

When a Java application needs to find files by extension, calculate the size of a directory, scan a project structure, or process multiple log files, two **independent problems** must be solved:

1. Traversing the exact scope of files/directories and handling file system conditions: subdirectories, depth, access permissions, *symbolic links*, and I/O errors.
2. Managing the lifecycle of resources opened during traversal. A `Stream<Path>` obtained from `Files.walk(...)` is not merely an in-memory sequence of elements: it may hold **directory handles** that must be closed.

In **Java 27**, the `java.nio.file` APIs—`Files.list`, `Files.walk`, `Files.find`, `Files.walkFileTree`, and `DirectoryStream`—are the official Java SE choices. This article focuses on currently applicable APIs without relying on legacy file-traversal mechanisms or preview features.

## 1. API Map: Choosing the Right Tool

| Need | API | How many levels traversed? | Are there resources to close? |
| --- | --- | --- | --- |
| View items directly inside a directory | `Files.list(dir)` | One level; **excludes** `dir` itself | **Yes**: `Stream<Path>`, use try-with-resources |
| Traverse a directory with simple glob filtering | `Files.newDirectoryStream(dir, "*.csv")` | One level | **Yes**: `DirectoryStream<Path>` |
| Traverse subdirectories and combine Stream operations | `Files.walk(root)` | Recursive, includes `root` | **Yes**: `Stream<Path>` |
| Limit traversal depth | `Files.walk(root, maxDepth)` | From `0` to `maxDepth` | **Yes**: `Stream<Path>` |
| Find files using attributes already read during traversal | `Files.find(root, maxDepth, matcher)` | Recursive, filters by `Path` and `BasicFileAttributes` | **Yes**: `Stream<Path>` |
| Control per-directory traversal, error handling, pre/post callbacks | `Files.walkFileTree(root, visitor)` | Recursive; has a depth-limited overload | **No Stream returned**: the API manages closing directories during traversal |
| Read lines of a single file as a Stream | `Files.lines(path, charset)` | Reads content of **one file**, not tree traversal | **Yes**: `Stream<String>` holding a file resource |

`Path` (in `java.nio.file`) represents a path; it does not implicitly guarantee that the target still exists or is readable at the time of use. `Files` is the class providing the corresponding file/directory operations. The order of entries returned within a directory is **not guaranteed by the API to be alphabetical**; sort explicitly when your problem requires stable output.

## 2. Why Must Streams from the File System Be Closed?

`java.util.stream.Stream` extends `AutoCloseable` through `BaseStream`. However, not **every** Stream is tied to an external resource outside the JVM.

- `List.of(1, 2).stream()` or `Stream.of(...)` generally do not own file descriptors or directory handles; calling `close()` after a terminal operation is not a file-handle management requirement.
- `Files.list(...)`, `Files.walk(...)`, and `Files.find(...)` may hold open **directory handles** during traversal.
- `Files.lines(...)` holds a file resource to read lines lazily.

**Terminal operations such as `count()`, `toList()`, `findFirst()`, and `forEach()` do not guarantee calling `close()`.** Even after all elements are consumed, do not wait for the garbage collector to release these resources.

### 2.1. Standard Pattern: try-with-resources

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class DirectoryCountDemo {
    public static void main(String[] args) throws IOException {
        Path dir = args.length == 0 ? Path.of(".") : Path.of(args[0]);

        try (Stream<Path> entries = Files.list(dir)) {
            long count = entries.count();
            System.out.println("Direct entries: " + count);
        } // entries.close() is called automatically
    }
}
```

**How to run** (from the directory containing the source file): compile with JDK 27, then run `java DirectoryCountDemo` or pass a directory path as an argument. `Files.list` counts **direct entries** in the directory; it does not count items deeper in subdirectories.

Because `Stream` is `AutoCloseable`, the `try (...)` syntax guarantees `close()` is invoked after the block completes normally, after a `return`, or when an exception is thrown. For Streams from `Files.walk` and `Files.find`, this is also the mandatory pattern to prefer.

### 2.2. Resource Leak Example to Avoid

```java
// AVOID: does not manage closing the Stream opened by Files.walk.
static long countFilesUnsafe(Path root) throws IOException {
    return Files.walk(root)
            .filter(Files::isRegularFile)
            .count();
}
```

Even though `count()` consumes the entire Stream, this code does not ensure directory handles are closed. Safe version:

```java
static long countFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths.filter(Files::isRegularFile).count();
    }
}
```

The method name `countFilesUnsafe` here is only used to illustrate the **bad pattern to avoid**, not a recommended pattern.

### 2.3. Early Termination Still Requires Closing

```java
static java.util.Optional<Path> firstLog(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root, 4)) {
        return paths
                .filter(path -> Files.isRegularFile(path))
                .filter(path -> path.getFileName()
                        .toString().endsWith(".log"))
                .findFirst();
    }
}
```

`findFirst()` can stop traversal as soon as a matching file is found, while other directories remain unvisited. The `try` block closes the resource even when the pipeline stops early. The return value is an `Optional<Path>` independent of the closed Stream; it is not the file's contents and **does not guarantee the file still exists** when the caller later uses the `Path`.

## 3. Files.list: Single-Level, Non-Recursive Traversal

`Files.list(dir)` returns a `Stream<Path>` containing entries **directly inside** `dir`, including files and subdirectories; it does not descend further and does not emit `dir` itself as an element.

Example showing only regular files directly inside a directory:

```java
// File: ListFilesDemo.java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.stream.Stream;

public class ListFilesDemo {
    public static void main(String[] args) throws IOException {
        Path dir = args.length == 0
                ? Path.of(".").toAbsolutePath().normalize()
                : Path.of(args[0]).toAbsolutePath().normalize();

        try (Stream<Path> entries = Files.list(dir)) {
            entries
                .filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
                .sorted(Comparator.comparing(p -> p.getFileName().toString()))
                .forEach(p -> System.out.println(p.getFileName()));
        }
    }
}
```

In this example:

- `Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS)` accepts only **regular files**, without treating links to files as their targets.
- `sorted(...)` sorts by name for readable output; sorting must retain entries to sort them, which carries a memory cost.
- `toAbsolutePath().normalize()` makes path display/joining more consistent, but **does not** create a security boundary and does not prevent symbolic link or race condition issues.

If you only need to list immediate entries in a directory, `Files.list` is cleaner than traversing an entire tree with `Files.walk`.

### 3.1. Files.newDirectoryStream for Entry-by-Entry Iteration

`DirectoryStream` is an `Iterable<Path>` backed by an external resource, suitable for `for-each` loops and single-level glob filtering:

```java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void printCsvFiles(Path dir) throws IOException {
    try (DirectoryStream<Path> entries =
            Files.newDirectoryStream(dir, "*.csv")) {
        for (Path entry : entries) {
            System.out.println(entry.getFileName());
        }
    }
}
```

`"*.csv"` is a glob matching entry names; it does not descend into subdirectories. `DirectoryStream` is **not** a `java.util.stream.Stream` despite having "Stream" in its name; it supports iteration via an iterator and must be closed with `try-with-resources`.

Each `DirectoryStream` normally provides **only one iterator**; do not reuse it like an in-memory collection. I/O errors occurring **mid-iteration** may be wrapped in `DirectoryIteratorException`, whose cause is an `IOException`. When propagating the error from a method declaring `throws IOException`:

```java
static void printCsvSafely(Path dir) throws IOException {
    try (DirectoryStream<Path> entries =
            Files.newDirectoryStream(dir, "*.csv")) {
        for (Path p : entries) {
            System.out.println(p);
        }
    } catch (java.nio.file.DirectoryIteratorException ex) {
        throw ex.getCause();
    }
}
```

When you need deep traversal, a `maxDepth` limit, or callbacks to handle errors per branch, move to the APIs in the following sections.

## 4. Files.walk: Recursive Traversal with Stream<Path>

`Files.walk(root)` returns a `Stream<Path>` populated **lazily** via depth-first traversal (*depth-first traversal*). Per the Java SE 27 Javadoc:

- **Includes** `root` in the Stream, even when `root` is a file.
- Directories are emitted **before** their children (*preorder*).
- No ordering guarantee among sibling entries.
- By default, **does not follow symbolic links** during traversal.
- `Files.walk(root, maxDepth)` limits levels relative to the root: `root` is depth `0`, direct children are depth `1`, etc.
- `maxDepth < 0` throws `IllegalArgumentException`. Omitting a finite bound can scan very large trees, so specify a limit matching your business scope.

Diagram:

```text
data/                         depth 0
├── report.csv                 depth 1
├── logs/                      depth 1
│   ├── app.log                depth 2
│   └── 2026/                  depth 2
│       └── november.log       depth 3
└── archive/                   depth 1
    └── old.log                depth 2
```

- `Files.list(data)` only yields `report.csv`, `logs`, and `archive`.
- `Files.walk(data, 1)` includes `data` and its three depth-`1` children.
- `Files.walk(data, 2)` also visits `app.log`, `2026`, and `old.log`.
- `Files.walk(data)` has no depth limit and traverses the entire example tree.

### 4.1. Finding Files by Extension Within Up to Three Levels

Standalone program:

```java
// File: SearchTextFiles.java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

public class SearchTextFiles {
    static List<Path> findTextFiles(Path root, int maxDepth)
            throws IOException {
        try (Stream<Path> paths = Files.walk(root, maxDepth)) {
            return paths
                .filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
                .filter(p -> p.getFileName().toString().endsWith(".txt"))
                .map(root::relativize)
                .sorted(Comparator.comparing(Path::toString))
                .toList();
        }
    }

    public static void main(String[] args) throws IOException {
        Path root = args.length == 0
                ? Path.of(".").toAbsolutePath().normalize()
                : Path.of(args[0]).toAbsolutePath().normalize();

        for (Path relativePath : findTextFiles(root, 3)) {
            System.out.println(relativePath);
        }
    }
}
```

`root.relativize(p)` constructs a relative path for display without performing I/O. `sorted(...)` produces a deterministic display order by string representation of `Path`; therefore, the result incurs sorting overhead and accumulates the full list. If processing millions of files, consider streaming traversal instead of calling `toList()` on all paths.

Actual output depends entirely on the directory passed and the operating system; do not assume a fixed list.

### 4.2. Counting Only, Without Retaining Paths

```java
static long countJavaFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths
            .filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
            .filter(p -> p.getFileName().toString().endsWith(".java"))
            .count();
    }
}
```

`count()` returns a number without accumulating all `Path` instances in a `List`. However, the Stream must still be closed when the operation finishes.

### 4.3. When Not to Use Files.walk

`Files.walk` is convenient for filter, map, and count pipelines, but it has no callback to **skip an entire directory branch** or handle a specific error at each step like `walkFileTree`. Calling `Files.walk(root).filter(...)` **does not** prevent descending into unwanted branches: the filter applies only after elements have already been emitted by traversal.

If you need to skip an entire `node_modules` tree, handle an inaccessible directory, collect results in pre/post-order, or terminate traversal based on policy, `Files.walkFileTree` is usually a better fit.

## 5. Files.find: Using Both Path and BasicFileAttributes

`Files.find(root, maxDepth, matcher)` traverses the tree similarly to `Files.walk`, but accepts a `BiPredicate<Path, BasicFileAttributes>`. Basic attributes already read during traversal can be used immediately for filtering without calling `Files.readAttributes(...)` again inside the predicate.

```java
// File: FindLogsDemo.java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class FindLogsDemo {
    public static void main(String[] args) throws IOException {
        Path root = args.length == 0 ? Path.of(".") : Path.of(args[0]);

        try (Stream<Path> logs = Files.find(
                root,
                5,
                (path, attrs) -> attrs.isRegularFile()
                    && path.getFileName().toString().endsWith(".log"))) {

            System.out.println("Log count: " + logs.count());
        }
    }
}
```

Advantage: `attrs.isRegularFile()` and `attrs.size()` use metadata provided by traversal, which can avoid redundant attribute lookups compared to `Files.walk(...).filter(p -> Files.isRegularFile(p))` in many cases. Even so, traversal order is still not guaranteed and results are not a snapshot: files can be modified or deleted right after metadata is read.

**You must close the Stream** returned by `Files.find` just like `Files.walk`. If the root opens successfully but an I/O error occurs mid-traversal, the error typically surfaces as `UncheckedIOException` during the terminal operation.

## 6. Files.walkFileTree: Tree Traversal with FileVisitor

`Files.walkFileTree` provides a callback-based traversal for scenarios requiring **control over the traversal flow**. It returns the starting `Path` upon completion (or throws an error) and **does not return a Stream for the caller to close**. The traversal engine itself is responsible for closing each directory handle once finished with that directory.

`SimpleFileVisitor<Path>` provides default behavior; override only the callbacks you need:

| Callback | Invoked when | Typical work |
| --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before entering a directory | Check conditions and choose to descend or skip |
| `visitFile(file, attrs)` | Upon encountering an entry not descended into as a directory | Process file, read size, record result |
| `visitFileFailed(file, exc)` | An entry cannot be accessed, or a symlink cycle is encountered when following links | Log/continue or throw error |
| `postVisitDirectory(dir, exc)` | After finishing a directory; `exc` may represent an error during traversal | Aggregate after child order, handle errors |

### 6.1. Meaning of FileVisitResult

| Return value | Meaning |
| --- | --- |
| `CONTINUE` | Continue traversal |
| `SKIP_SUBTREE` | Skip children of the **current directory** when returned from `preVisitDirectory` |
| `SKIP_SIBLINGS` | Skip remaining sibling entries; from `preVisitDirectory`, also skips entering the current directory |
| `TERMINATE` | Stop traversal early |

`SKIP_SUBTREE` only has its special subtree-skipping effect when returned by `preVisitDirectory`; do not use `Files.walk`'s `filter` expecting traversal to skip an entire branch. Returning `TERMINATE` is the valid visitor mechanism to stop traversal, not an Exception.

### 6.2. Runnable Example: File Count and Total Size Statistics

```java
// File: TreeStatsDemo.java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

public class TreeStatsDemo {
    record Stats(long regularFiles, long bytes) {}

    private static final class Counter {
        long files;
        long bytes;
    }

    static Stats scan(Path root) throws IOException {
        Counter total = new Counter();

        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {
                if (attrs.isRegularFile()) {
                    total.files++;
                    total.bytes = Math.addExact(total.bytes, attrs.size());
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException exc) throws IOException {
                throw new IOException("Cannot read: " + file, exc);
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException exc) throws IOException {
                if (exc != null) {
                    throw exc;
                }
                return FileVisitResult.CONTINUE;
            }
        });

        return new Stats(total.files, total.bytes);
    }

    public static void main(String[] args) throws IOException {
        Path root = args.length == 0 ? Path.of(".") : Path.of(args[0]);
        Stats stats = scan(root);
        System.out.println("Regular files: " + stats.regularFiles());
        System.out.println("Total bytes: " + stats.bytes());
    }
}
```

How it works:

1. `Files.walkFileTree` opens and traverses each directory under `root` depth-first.
2. `visitFile` receives the already-read `BasicFileAttributes`; for regular files, it accumulates the count and `attrs.size()`.
3. When an entry cannot be read, this example **throws an error and stops**, rather than silently returning an incomplete total.
4. `postVisitDirectory` continues or propagates any I/O error encountered while traversing the directory.
5. No `Stream<Path>` is left open after the method returns.

`Math.addExact(...)` throws `ArithmeticException` if the `long` sum overflows. This is a data-integrity safeguard for reports. Total size reflects only the moment of traversal; files may be written or deleted concurrently, so the sum is not an atomic snapshot of the file system.

### 6.3. Skipping Directories with a Specific Name

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult preVisitDirectory(
            Path dir, BasicFileAttributes attrs) {
        Path name = dir.getFileName();

        if (name != null && name.toString().equals("node_modules")) {
            return FileVisitResult.SKIP_SUBTREE;
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        System.out.println(file);
        return FileVisitResult.CONTINUE;
    }
});
```

`preVisitDirectory` decides **before descending**, so the `node_modules` branch is skipped. In real usage, consider whether you want to skip `root` itself if it happens to have this name; you can add `!dir.equals(root)`.

### 6.4. Error Policy: Fail-Fast or Best-Effort with Reporting?

`SimpleFileVisitor` by default **rethrows** many I/O errors. If an application needs a "best effort" scan (gathering what is readable) and marking the result as **incomplete**, you can override:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc) {
    System.err.println("Skipping " + file + ": " + exc.getMessage());
    return FileVisitResult.CONTINUE;
}
```

This is **part of a visitor**, not a standalone method in an arbitrary class. Never silently return `CONTINUE` without reporting: the statistics will be missing some files. Similarly, when `postVisitDirectory(dir, exc)` receives `exc != null`, the application must consistently log and continue or throw the error.

**Note:** if traversal ends with an unhandled `IOException` or `RuntimeException`, `walkFileTree` stops and does not guarantee returning a complete report.

## 7. Symbolic Links, Depth, and Cycles

### 7.1. Not Following Symbolic Links by Default

`Files.walk`, `Files.find`, and `Files.walkFileTree` by default **do not follow symbolic links when deciding to open subdirectories**. This prevents unexpectedly wandering into another location just because an entry is a link. However, a symbolic link can still appear among the listed or visited entries.

Distinguish:

- `Files.isRegularFile(path)` **may follow links by default** to check the target file.
- `Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)` checks the entry itself without following the link.
- In `Files.find(..., matcher)` or `FileVisitor.visitFile(..., attrs)`, `attrs` is supplied using the traversal's own attribute-reading policy, avoiding redundant checks.

When you must strictly avoid traversing through user-modifiable links, design additional access boundaries. Simply calling `normalize()` or `startsWith(root)` is **not enough** to prevent all symbolic-link traversal or race-condition cases.

### 7.2. FOLLOW_LINKS Is an Intentional Choice

You can ask traversal to follow symbolic links:

```java
import java.nio.file.FileVisitOption;
import java.util.stream.Stream;

try (Stream<Path> paths = Files.walk(
        root, 5, FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(System.out::println);
}
```

When following links, traversal can leave the physical root directory tree, visit duplicate targets via multiple paths, or encounter cycles. The JDK tracks ancestor directories to detect cycles; upon finding one, it reports `FileSystemLoopException`:

- With `walkFileTree`, the error can be delivered to `visitFileFailed` for the visitor to decide.
- With `Files.walk`/`Files.find`, the error during consumption may be wrapped in `UncheckedIOException`.

Enable `FOLLOW_LINKS` only when business requirements genuinely call for it and you have established policies for permissions, depth limits, cycles, and duplicate counting. A finite depth limit bounds the number of traversal levels, but **does not guarantee** avoiding sensitive paths or solve all security issues.

## 8. Handling IOException and UncheckedIOException

For Stream-returning methods on `Files`, errors can arise at two points:

1. **Initial open:** `Files.list(dir)`, `Files.walk(root)`, `Files.find(...)`, and `Files.lines(path)` can throw `IOException` before returning the Stream.
2. **During Stream consumption:** accessing a directory or file can fail after the method has returned. The Javadoc specifies that this I/O error is wrapped in `UncheckedIOException`, a runtime exception; even pipelines with `filter` or `count` can encounter it.

Example rethrowing the underlying I/O cause as a checked exception in an application API:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countEntries(Path dir) throws IOException {
    try (Stream<Path> paths = Files.list(dir)) {
        return paths.count();
    } catch (UncheckedIOException exc) {
        throw exc.getCause();
    }
}
```

The `try-with-resources` block still runs resource cleanup before propagating the exception. `UncheckedIOException.getCause()` supplies the original `IOException` so callers can handle it consistently. Do not catch all `RuntimeException` instances and return an empty list: that can mask permission errors, disk failures, or character decoding errors.

### 8.1. try-with-resources and Suppressed Exceptions

When the `try` block throws an exception and `close()` also throws an exception, Java preserves the exception from the **block body** as the primary error; the exception from closing the resource is attached to `getSuppressed()` on the primary error.

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(System.out::println);
}
```

If an error occurs, inspect both the cause and `getSuppressed()` when investigating resource-closing failures. Closing the Stream when done **does not** mean all I/O errors have been handled; try-with-resources is responsible for *releasing resources*, while business logic is responsible for *error handling*.

### 8.2. Do Not Return Open Directory-Backed Streams Carelessly

Risky design:

```java
// Caller must know and remember to close the resource.
static Stream<Path> openPaths(Path root) throws IOException {
    return Files.walk(root);
}
```

This method **can be valid** if the API contract explicitly states that the caller owns and must close the Stream. However, a reporting API is usually safer when it **consumes and closes** the Stream within the same method:

```java
static long countRegularFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths.filter(Files::isRegularFile).count();
    }
}
```

When you must return a lazy Stream to reduce memory footprint, clearly document ownership requirements and always use `try-with-resources` at the call site.

## 9. Combining Files.walk with Files.lines: Two Resource Levels

`Files.lines(path, charset)` also returns a `Stream<String>` that must be closed. If you traverse many files and read each one, you must manage the lifecycle of **both the traversal Stream and each file-content Stream**.

A clear approach (at the cost of creating an intermediate list of file paths):

```java
// File: CountErrorsDemo.java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class CountErrorsDemo {
    static long countErrors(Path dir) throws IOException {
        List<Path> logFiles;

        // 1. Collect direct file names and close the Directory Stream first.
        try (Stream<Path> entries = Files.list(dir)) {
            logFiles = entries
                .filter(p -> Files.isRegularFile(
                        p, LinkOption.NOFOLLOW_LINKS))
                .filter(p -> p.getFileName()
                        .toString().endsWith(".log"))
                .toList();
        }

        long total = 0;
        // 2. Read each file sequentially, closing each right after counting.
        for (Path file : logFiles) {
            try (Stream<String> lines =
                    Files.lines(file, StandardCharsets.UTF_8)) {
                total = Math.addExact(total,
                    lines.filter(line -> line.contains("ERROR")).count());
            }
        }
        return total;
    }

    public static void main(String[] args) throws IOException {
        Path dir = args.length == 0 ? Path.of(".") : Path.of(args[0]);
        System.out.println(countErrors(dir));
    }
}
```

In this example:

- `Files.list` lists **one level** of files and does not automatically descend into subdirectories.
- `Files.lines` reads lines decoded as UTF-8, producing a file-reading `Stream` that must be closed.
- `Math.addExact` detects `long` overflow.
- The intermediate `List<Path>` closes the directory handle **before** opening individual files. If the file count is huge, use a visitor/streaming approach instead of accumulating everything into a `List`.

For text data not encoded in UTF-8, pass the right `Charset` for the file format. Encoding errors or I/O errors occurring while consuming `lines` can surface as `UncheckedIOException`; handle them according to application policy.

**Do not** open thousands of `Files.lines` streams and store all the Streams in a Collection for later processing; doing so can exhaust file descriptors and system resources.

## 10. Performance, Resources, and Operational Safety

### 10.1. Lazy Does Not Mean "Zero Resource Cost"

`Files.walk` and `Files.find` create Streams lazily: traversal happens incrementally during a terminal operation. Still, traversal can hold open directory handles, read metadata, and allocate many `Path` objects. For deep/large trees, pay attention to:

- Bounding depth reasonably whenever business requirements permit.
- Using `count`/streaming aggregation instead of collecting every `Path` into a `List` if only statistics are needed.
- Avoiding `sorted()` on very large sets unless sorting is genuinely required; sorting must buffer the entire Stream's data.
- Using `walkFileTree` instead of post-filtering when branches need to be skipped.
- Enabling `FOLLOW_LINKS` only after evaluating cycles and path boundaries.

### 10.2. Tree Traversal Does Not Create an Atomic Snapshot

Directory traversal APIs are **weakly consistent**: the tree structure can be altered by other processes while traversal is running. Possible occurrences:

- A file exists when listed but disappears before being opened for reading.
- A file's size changes after `BasicFileAttributes` was read.
- A newly created entry may or may not appear in the same scan.
- Scanning does not guarantee a point-in-time snapshot of the file system.

For business workflows requiring strong consistency (such as backing up live data), you need an external snapshot, locking, or consistency protocol outside the traversal API, rather than relying solely on a Stream.

### 10.3. User-Supplied Paths Need Additional Safeguards

Do not blindly join a user-entered path and assume `normalize()` makes it safe. Factors to consider depending on the application:

- Restricting allowed scan roots via system permissions and policy.
- Controlling symbolic links and file system mount points where appropriate.
- Accounting for race conditions between path checking and opening (*time-of-check/time-of-use*).
- Never automatically deleting or modifying files merely because a traversal found them.

On supported file system providers, `SecureDirectoryStream` can provide operations relative to a directory handle to reduce race-condition risks; verify provider support and design solutions around actual security requirements. This is an advanced topic, not a default security property of `Files.walk`.

### 10.4. When to Choose Visitor over Stream?

Choose `Files.walkFileTree` when you need to:

- Stop early, intentionally skip branches, or limit access per callback.
- Distinguish errors per file/directory and decide between fail-fast or logged continuation.
- Gather statistics without keeping a large list of `Path`s.
- Process directories in **postorder** (for example, when planning operations that depend on children before parents).

Choose `Files.walk`/`find` when natural `filter`/`map`/`count` pipelines fit well and closing the Stream in the same scope is straightforward.

## 11. Common Errors and Fixes

| Error or symptom | Cause | How to fix |
| --- | --- | --- |
| Rising file descriptors, program fails to release directory handles | Not closing `Files.list/walk/find` or `Files.lines` | Always use `try (Stream<?> s = Files....) { ... }` or equivalent closing construct |
| Assuming `count()` or `findFirst()` closed the Stream | Terminal operations only consume the pipeline; they do not manage closing | Close in `finally`/try-with-resources even on early termination |
| `Files.list(dir)` does not see files in subdirectories | `list` traverses only one level | Use `walk`, `find`, or `walkFileTree` |
| `Files.walk(root, 0)` yields one element | `root` is at depth `0` and is emitted into the Stream | Understand depth: 0=root, 1=direct children |
| Filtering out `node_modules` with `Files.walk(...).filter(...)` still takes long traversal time | Stream filter runs only after traversal emits the Path | Use `preVisitDirectory` and `SKIP_SUBTREE` |
| Scan results change order across runs | No ordering guarantee for sibling entries | Sort if deterministic order is needed |
| `UncheckedIOException` when calling `toList()`/`count()` | I/O error occurred **after** the method returned the Stream | Handle `getCause()` and ensure the Stream is closed |
| `DirectoryIteratorException` during for-each iteration | I/O error occurred while iterating `DirectoryStream` | Handle `getCause()` and close with try-with-resources |
| Inaccurate counts when symbolic links exist | `Files.isRegularFile` may follow links by default even when traversal does not follow link directories | Decide an explicit policy; use `NOFOLLOW_LINKS` if appropriate |
| `FileSystemLoopException` when FOLLOW_LINKS is enabled | Symbolic links form an ancestor cycle | Do not follow by default; if needed, handle cycles and skip policies |
| Ignored `visitFileFailed` causes missing files in reports | Callback returns `CONTINUE` without recording | Log/mark incomplete or throw to fail-fast |
| `Files.lines` reports character errors or unreadable data | Wrong charset or I/O error during reading | Use the right `Charset` and handle `UncheckedIOException` |
| OOM when calling `Files.walk(...).toList()` on huge trees | Collecting all paths in memory | Use streaming/visitor aggregation; bound depth |
| Scanning a directory while files change concurrently | Traversal does not produce an atomic snapshot | Design consistency at the filesystem/application level |

## 12. Practice Checklist for Java 27

Before deploying a file-traversal feature to production, verify:

1. **Traversal scope:** single-level or recursive; whether `root` is needed in results or only descendants; what `maxDepth` limit applies.
2. **Resource closing:** every `Files.list`/`walk`/`find`/`lines` is inside try-with-resources, including with `findFirst` and `limit`.
3. **Entry type handling:** distinguish regular files, directories, and symbolic links; decide on `NOFOLLOW_LINKS` or `FOLLOW_LINKS`.
4. **Error policy:** errors at open time vs. during traversal/reading may have different types (`IOException` vs. `UncheckedIOException`).
5. **Ordering:** do not assume alphabetical order within a directory; call `sorted()` only when business logic requires it.
6. **Memory:** do not call `toList()` on an entire tree if only counting; consider `walkFileTree` for large trees or branch skipping.
7. **Consistency:** accept that files may be modified/deleted during scanning, or design snapshots if required.
8. **Input paths:** enforce permissions and root boundaries per security policy; do not treat `normalize` as a symlink-blocking mechanism.
9. **Resource nesting:** if traversal opens multiple file contents, close each file promptly instead of accumulating open handles.
10. **Honest output:** if skipping errors to continue, record failed files or mark the result incomplete.
11. **Real testing:** test empty directories, deep trees, restricted-permission files, symbolic links, early-stopping traversals, and files modified mid-scan.

## Official References

- [`Files` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — `list`, `walk`, `find`, `walkFileTree`, `lines`, `newDirectoryStream`, and resource-closing rules.
- [`DirectoryStream<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/DirectoryStream.html) — iterator, closing directory streams, and `DirectoryIteratorException`.
- [`SimpleFileVisitor<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SimpleFileVisitor.html) — default visitor behavior and error callbacks.
- [`FileVisitResult` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitResult.html) — `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`.
- [`FileVisitOption` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitOption.html) — `FOLLOW_LINKS` configuration.
- [`BasicFileAttributes` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html) — file type, size, and attribute info during traversal.
- [`BaseStream` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/BaseStream.html) — `AutoCloseable`, `close`, and `onClose`.
- [`UncheckedIOException` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/UncheckedIOException.html) — representation of I/O errors occurring during lazy Stream processing.
