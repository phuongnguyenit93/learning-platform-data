# Java 7 — Walking File Trees: Reading a Directory with DirectoryStream

## 1. Lesson Objectives

`java.nio.file.DirectoryStream<Path>` is an interface in NIO.2 used to **iterate over the direct entries of a directory**. It was introduced in Java 7 and remains a current API, well-suited for use with Java 17+. Instead of requiring the program to immediately build a list of all files, `DirectoryStream` allows accessing entries one by one via a `for-each` loop.

Basic pattern:

```java
Path directory = Path.of("data", "incoming");

try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(directory)) {
    for (Path entry : stream) {
        System.out.println(entry.getFileName());
    }
}
```

This is a **snippet placed inside a method** with imports for `java.nio.file.Path`, `java.nio.file.Files`, `java.nio.file.DirectoryStream`, and `IOException` handling. `Path.of` was introduced in Java 11; when running on JDK 17+, it is completely valid. `DirectoryStream` and `Files.newDirectoryStream` have existed since Java 7.

**Problems this lesson solves:** opening a directory; iterating over direct `Path` entries; filtering with glob; filtering with `DirectoryStream.Filter`; closing resources; handling errors at both the opening and iteration stages; understanding single-use iterators; not relying on ordering; choosing between `DirectoryStream` and `Files.list/walk/walkFileTree`; and avoiding pitfalls related to symbolic links or concurrent directory modifications.

**Remember immediately:** `DirectoryStream` is **not recursive**. If the structure contains `root/a.txt` and `root/sub/b.txt`, opening a stream on `root` only returns the entries `a.txt` and `sub`; it does not automatically descend into `sub` to return `b.txt`.

## 2. How Does DirectoryStream Work?

`DirectoryStream<T>` extends `Iterable<T>` and `Closeable`. With the common overloads of `Files`, the element type is `Path`. These `Path` objects are created as if **the entry name were resolved against the `Path` of the opened directory**.

Suppose we have the directory tree:

```text
demo/
├── a.txt
├── b.log
├── c.txt
└── sub/
    └── deep.txt
```

Reading one level:

```java
try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(Path.of("demo"))) {
    for (Path entry : stream) {
        System.out.println(entry);
    }
}
```

The output includes the corresponding paths `demo/a.txt`, `demo/b.log`, `demo/c.txt`, and `demo/sub`, with **no guaranteed order**. If `demo` is a relative `Path`, the entries may also be relative `Path` objects depending on the provider. There is no automatic I/O step that descends into `demo/sub`.

### 2.1. DirectoryStream Is Not a List

A `DirectoryStream` is not a snapshot list taken at the moment of opening. It has important properties:

- **Provides only one Iterator:** calling `stream.iterator()` a second time on the same stream throws `IllegalStateException`.
- **No guaranteed order:** not sorted by alphabet, creation date, or size by default.
- **Weakly consistent:** changes to the directory during iteration may or may not be visible.
- **Must be closed:** `close()` releases resources associated with the open directory.
- **Iterator does not support `remove()`:** you cannot use the iterator to delete entries.
- **Does not traverse subdirectories:** an entry that is a subdirectory is still just returned as a `Path`.

Therefore, do not write an API that accepts a `DirectoryStream` and iterates over it twice like a `List`; and do not leave a stream open indefinitely waiting for new data.

### 2.2. Returned Path Differs from File Name

`entry` is a structurally complete `Path` (according to the provider and the directory `Path`), not a bare name:

```java
Path fileName = entry.getFileName();
Path parent = entry.getParent();
boolean isDirectory = Files.isDirectory(entry);
```

This is an **illustrative snippet** inside a method that has a `Path entry` variable. `getFileName()` retrieves the last name element, `getParent()` retrieves the syntactic parent, and `Files.isDirectory(entry)` checks the entry type on the filesystem. Attribute-checking methods may need to access the file system, and the result can change immediately after being read.

## 3. Overloads of Files.newDirectoryStream

On Java 17, there are three main ways to call it:

| API | Result |
| --- | --- |
| `Files.newDirectoryStream(dir)` | Iterates over direct entries without application-level filtering |
| `Files.newDirectoryStream(dir, "*.txt")` | Only direct entries **whose names match the glob** |
| `Files.newDirectoryStream(dir, filter)` | Only entries accepted by `DirectoryStream.Filter<? super Path>` |

Every overload returns an **open `DirectoryStream<Path>`**, may throw `IOException` when opened, and must be closed using try-with-resources. If `dir` is a regular file rather than a directory, the open operation will not produce a valid listing stream.

### 3.1. Using the Right Overload in the Right Place

- Need to iterate over every entry in a folder: use the **no-filter** overload.
- Need to match filename extensions or patterns: use the **glob** overload.
- Need to combine name, file type, size, or metadata: use the overload accepting **`Filter<Path>`**.
- Need to traverse an entire tree: switch to `Files.walk`, `Files.walkFileTree`, or controlled recursion; do not mistakenly assume `newDirectoryStream` descends automatically.

## 4. Complete and Tested Java 17+ Program

The program creates a dedicated temporary directory, three direct files, and a subdirectory containing a deeper file. It tests unfiltered listing, glob filtering, conditional filtering, requesting a second iterator, and triggering an `IOException` inside a `Filter`. The results are **sorted by name for deterministic stdout**; `DirectoryStream` itself does not promise any order.

Create the file **`DirectoryStreamDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryIteratorException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

public class DirectoryStreamDemo {
    static List<String> names(DirectoryStream<Path> stream) {
        List<String> result = new ArrayList<>();
        for (Path entry : stream) {
            result.add(entry.getFileName().toString());
        }
        Collections.sort(result);
        return result;
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("directory-stream-demo-");
        try {
            Files.writeString(root.resolve("a.txt"), "alpha",
                    StandardCharsets.UTF_8);
            Files.writeString(root.resolve("b.log"), "log",
                    StandardCharsets.UTF_8);
            Files.writeString(root.resolve("c.txt"), "cat",
                    StandardCharsets.UTF_8);
            Files.createDirectory(root.resolve("sub"));
            Files.writeString(root.resolve("sub").resolve("deep.txt"),
                    "deep", StandardCharsets.UTF_8);

            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(root)) {
                List<String> direct = names(stream);
                System.out.println("direct = " + direct);
                System.out.println("includes nested file = " +
                        direct.contains("deep.txt"));
            }

            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(root, "*.txt")) {
                System.out.println("glob = " + names(stream));
            }

            DirectoryStream.Filter<Path> largeFiles =
                    entry -> Files.isRegularFile(entry) &&
                            Files.size(entry) >= 4;
            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(root, largeFiles)) {
                System.out.println("filter = " + names(stream));
            }

            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(root)) {
                Iterator<Path> first = stream.iterator();
                try {
                    stream.iterator();
                } catch (IllegalStateException expected) {
                    System.out.println("second iterator = " +
                            expected.getClass().getSimpleName());
                }
            }

            DirectoryStream.Filter<Path> failing = entry -> {
                throw new IOException("filter failed");
            };
            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(root, failing)) {
                try {
                    stream.iterator().hasNext();
                } catch (DirectoryIteratorException ex) {
                    System.out.println("filter error cause = " +
                            ex.getCause().getClass().getSimpleName());
                }
            }
        } finally {
            Files.deleteIfExists(root.resolve("sub").resolve("deep.txt"));
            Files.deleteIfExists(root.resolve("sub"));
            Files.deleteIfExists(root.resolve("a.txt"));
            Files.deleteIfExists(root.resolve("b.log"));
            Files.deleteIfExists(root.resolve("c.txt"));
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 DirectoryStreamDemo.java
java DirectoryStreamDemo
```

**Stdout tested on JDK 24:**

```text
direct = [a.txt, b.log, c.txt, sub]
includes nested file = false
glob = [a.txt, c.txt]
filter = [a.txt]
second iterator = IllegalStateException
filter error cause = IOException
```

**Line-by-line analysis:**

1. `direct` has four direct entries and is sorted by name. The file `deep.txt` is inside `sub/`, so it is not in the `List`.
2. `includes nested file = false` confirms that listing is **not recursive**.
3. `glob = [a.txt, c.txt]` because only two direct names end with `.txt`.
4. `filter = [a.txt]` because the filter requires a regular file with size ≥ 4 bytes; `a.txt` contains `alpha` = 5 bytes, the other two files are 3 bytes long, and `sub` is a directory.
5. `second iterator` is `IllegalStateException`: each `DirectoryStream` provides **one Iterator**.
6. The final filter intentionally throws an `IOException`; errors during iteration are **wrapped in `DirectoryIteratorException`**. `getCause()` is `IOException`.

The example only writes inside a temporary directory created by the program itself. The `finally` block attempts to clean up the files and directories. If the operating system denies creating/deleting temporary files, the program may throw `IOException`; the output above was tested in an environment with normal I/O permissions. The code uses `Files.writeString` and `Path.of`, available on JDK 17, although the `DirectoryStream` mechanism itself has existed since Java 7.

## 5. Reading a Directory with try-with-resources

A `DirectoryStream` is an open resource that may hold a handle or file descriptor. If forgotten unclosed, a long-running service can accumulate resources and hit I/O errors after many processing rounds.

Standard pattern:

```java
static void printEntries(Path dir) throws IOException {
    try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
        for (Path entry : stream) {
            System.out.println(entry.getFileName());
        }
    }
}
```

This is an illustrative method inside a class with imports for `Path`, `Files`, `DirectoryStream`, and `IOException`. TWR closes the stream whether the loop completes normally or throws an exception. When reading many directories in a loop, **open and close them within a short scope**, rather than keeping hundreds of streams open simultaneously.

### 5.1. Collecting Data for Use After Closing

If the caller needs multiple passes, build a collection inside the resource scope:

```java
static List<Path> listDirectChildren(Path dir) throws IOException {
    List<Path> result = new ArrayList<>();

    try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
        for (Path entry : stream) {
            result.add(entry);
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }
    return result;
}
```

This is an illustrative method; it requires importing the NIO types, `ArrayList`, and `List`. The stream is closed before returning; the caller receives a `List` and can iterate over it multiple times. However, the `List` only contains **the `Path`s seen during that enumeration pass**. It does not lock files or create an atomic snapshot of the actual state.

### 5.2. Why Not Return a Raw DirectoryStream for Every API?

If a method returns a `DirectoryStream`, the caller must know to **close the resource** and **never request a second iterator**. For a public API, this contract is easy to misuse. You can prefer passing a callback to process entries inside try-with-resources, or returning a `List` after closing if the size is moderate. For extremely large directories, processing each entry lazily uses less memory than collecting everything.

## 6. Glob: Direct Filtering by File Name

Syntax:

```java
try (DirectoryStream<Path> csv =
        Files.newDirectoryStream(dir, "*.csv")) {
    for (Path path : csv) {
        System.out.println(path.getFileName());
    }
}
```

This is a snippet inside a method with `Path dir` and exception handling. The overload accepting `String glob` uses the filesystem provider's glob syntax, similar to how `FileSystem.getPathMatcher("glob:...")` processes patterns.

Some common patterns:

| Glob | Illustrative Meaning |
| --- | --- |
| `*.txt` | Name ending with `.txt` |
| `*.{java,kt}` | Name ending with `.java` or `.kt` |
| `report-??.csv` | Two characters between `report-` and `.csv` |
| `[ab]*.log` | Name starting with `a` or `b`, ending with `.log` |
| `*` | All names matched according to the provider |

**Note:** Glob here matches **entry names within a single directory**; it does not start a recursive traversal. Using `**` in the pattern does not cause `newDirectoryStream` to descend into subdirectories. Furthermore, glob **does not check whether an entry is actually a regular file**; a directory named `old.txt` can also match `*.txt`.

Case sensitivity, escaping, and some pattern details may vary by provider/file system. When a pattern comes from user input, validate its syntax (which may throw `PatternSyntaxException`) and restrict its scope if the data is used for sensitive operations.

## 7. Filter<Path>: Filtering by Attributes and Application Logic

`DirectoryStream.Filter<T>` is an interface with the method `boolean accept(T entry) throws IOException`. With a standard `DirectoryStream`, `T` is `Path`. A lambda can implement any condition appropriate for the business logic.

### 7.1. Getting Regular Files

```java
DirectoryStream.Filter<Path> filesOnly =
        entry -> Files.isRegularFile(entry);

try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir, filesOnly)) {
    for (Path entry : stream) {
        System.out.println(entry.getFileName());
    }
}
```

This is a snippet inside a method with `Path dir`. `Files.isRegularFile(entry)` typically returns `false` when the entry is not a regular file **or its attributes cannot be determined**. If you need to distinguish metadata read errors, use `Files.readAttributes`/the corresponding API and handle the checked `IOException`.

### 7.2. Getting Sufficiently Large Files

```java
DirectoryStream.Filter<Path> bigFiles =
        entry -> Files.isRegularFile(entry)
                && Files.size(entry) >= 8 * 1024L;
```

This is an illustrative snippet. `Files.size` returns **the number of bytes**, not the number of characters. If an entry is deleted or modified between the two calls, the filter may observe a different result or encounter an I/O error. Even though the filter declares checked `IOException` in the `accept` signature, when the iterator runs, that I/O error may be wrapped in `DirectoryIteratorException`.

### 7.3. Subdirectories Only Without Following Symbolic Links

```java
DirectoryStream.Filter<Path> folders =
        entry -> Files.isDirectory(entry, LinkOption.NOFOLLOW_LINKS);
```

This is a snippet inside a method requiring `import java.nio.file.LinkOption`. `NOFOLLOW_LINKS` helps distinguish a symbolic link pointing to a directory from an actual directory entry, though it does not guarantee protection against races when the entry changes after the check.

### 7.4. Filtering by Name Without Using Glob

```java
DirectoryStream.Filter<Path> csvFiles =
        entry -> entry.getFileName().toString().endsWith(".csv")
                && Files.isRegularFile(entry);
```

This is an illustrative snippet. `String.endsWith` is case-sensitive at the `String` level, **not following the file system's case-sensitivity policy**. If the business logic accepts both `.csv` and `.CSV`, design an explicit name-comparison policy.

### 7.5. Do Not Use a Filter for Long-Running Business Operations

A filter should only decide **whether to accept an entry**; avoid deleting files, renaming, making network API calls, or updating a database inside a filter. Such side effects make results unpredictable when iteration uses read-ahead or when the directory changes. It is better to let the filter select candidates and then process them in the `for-each` loop with dedicated error handling and ownership.

## 8. Exceptions at Open Time vs. Iteration Time: They Are Different

### 8.1. When Opening a DirectoryStream

`Files.newDirectoryStream(dir)` may throw `IOException` immediately upon opening:

- `dir` does not exist.
- `dir` is a file, not a directory.
- Insufficient permissions or the provider cannot open a directory handle.
- Temporary file system error.

Some systems throw `NoSuchFileException` or `NotDirectoryException`. The Javadoc describes some subclasses as **optional specific exceptions**, so do not assume every provider reports errors with the exact same subclass. When needed, catch `IOException` and preserve the path context; do not mask the error as an "empty directory".

### 8.2. When the Iterator Reads Entries

If the stream opened successfully but the iterator encounters an I/O error in `hasNext` or `next`, it throws **`DirectoryIteratorException`**, an unchecked exception holding the `IOException` as its cause.

```java
static List<Path> collect(Path dir) throws IOException {
    List<Path> result = new ArrayList<>();
    try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
        for (Path entry : stream) {
            result.add(entry);
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }
    return result;
}
```

This is an illustrative method placed in a class with the required imports. It translates the iteration exception back into the caller API's checked `IOException`. The `catch` block sits outside the TWR so that the stream is closed before the error propagates upward.

### 8.3. When Filter.accept Throws IOException

`Files.newDirectoryStream(dir, filter)` may invoke the filter during iteration. If `filter.accept` throws `IOException`, the API wraps that `IOException` in `DirectoryIteratorException`. The demo in Section 4 illustrates this:

```text
filter error cause = IOException
```

Do not assume `Files.newDirectoryStream(dir, filter)` executes the entire filter immediately upon opening. Other **`RuntimeException`** errors thrown inside a filter usually propagate directly rather than turning into `IOException`.

### 8.4. When close Encounters an Error

`DirectoryStream.close()` can throw `IOException`. Try-with-resources ensures `close` is called; if the `try` body already threw an exception and `close` also fails, the close error may appear in `getSuppressed()` according to Java's mechanism. Do not try to avoid TWR to "skip exceptions"; handle the real cause and preserve the error details.

## 9. Iterator Rules: Single-Use, Read-Ahead, and Closed State

**Single Iterator only:** `iterator()` may only be called once per `DirectoryStream`. A `for-each` loop implicitly calls `iterator()`, so iterating twice over the same stream is invalid.

**No remove support:** `Iterator.remove()` is not supported; it does not delete entries from the filesystem.

**Read-ahead:** `hasNext()` ensures reading ahead by at least one element. According to the Javadoc, if `hasNext()` returns `true` and `next()` is called immediately afterward, `next()` will not fail **due to an I/O error or because the stream was closed** between the two calls. This is a narrow guarantee of the iterator, not a guarantee that the entire traversal is error-free.

**After close:** the iterator may return a few elements already buffered by read-ahead, and then behave as if it has reached the end of the data. Do not rely on this behavior to "keep iterating" after closing. Once the buffer is exhausted, `hasNext()` returns `false` and `next()` throws `NoSuchElementException`.

**Weakly consistent:** the iterator may or may not reflect modifications to the directory made after the stream was created. It does not promise a static snapshot, and thread-safety according to the Javadoc does **not** mean allowing multiple iterators or deterministic ordering across threads.

## 10. Do Not Rely on Directory Ordering

Directory iteration has no specific order. If you want to process files by name, timestamp, or priority, you must **actively sort** them.

```java
static List<String> sortedFileNames(Path dir) throws IOException {
    List<String> names = new ArrayList<>();
    try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
        for (Path p : stream) {
            names.add(p.getFileName().toString());
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }
    Collections.sort(names);
    return names;
}
```

This is an illustrative method requiring `List`, `ArrayList`, `Collections`, and NIO imports. It collects the names observed during the pass and sorts them using `String` comparison. If you want sorting in a "user-friendly order", you need to specify a locale/collator. If the directory changes concurrently, the sorted result does **not** become an atomic snapshot of the entire filesystem.

**Trade-off:** Sorting requires collecting data into RAM; if you only need to process each file individually and do not care about order, use `for-each` directly so memory usage does not grow with the number of entries.

## 11. Differences Between DirectoryStream, Files.list, Files.walk, and walkFileTree

| API | Scope | Return Type | Resource | When to Use |
| --- | --- | --- | --- | --- |
| `Files.newDirectoryStream(dir)` | Single level | `DirectoryStream<Path>` | Close with TWR | `for-each` listing, glob, NIO filter |
| `Files.list(dir)` | Single level | `Stream<Path>` | Close `Stream` | Java 8+ `filter/map/sorted` pipelines |
| `Files.walk(root)` | Multi-level | `Stream<Path>` | Close `Stream` | Pipeline-style deep traversal, depth limit |
| `Files.walkFileTree(root, visitor)` | Multi-level | `FileVisitor` callbacks | API manages traversal | Skipping subtrees, per-branch error handling, deleting/copying trees |

### 11.1. Files.list (Java 8+)

```java
try (var paths = Files.list(dir)) {
    List<Path> files = paths
            .filter(Files::isRegularFile)
            .sorted()
            .toList();
    System.out.println(files.size());
}
```

This is a Java 17+ snippet inside a method with `Path dir` and `IOException`/`UncheckedIOException` handling. `Files.list` is **not recursive** and must also be closed because it holds a directory resource. An I/O error occurring when a terminal operation reads entries may be thrown as `UncheckedIOException`, unlike `DirectoryStream`'s `DirectoryIteratorException`. `Stream.toList()` was introduced in Java 16.

### 11.2. Files.walk (Java 8+)

```java
try (var paths = Files.walk(root, 3)) {
    paths.filter(Files::isRegularFile)
         .forEach(System.out::println);
}
```

This is a Java 17+ snippet with `Path root`. `Files.walk` starts from `root` and can traverse multiple levels up to a specified depth. By default it does not follow symbolic links unless `FOLLOW_LINKS` is specified. The `Stream` must be closed after use. For very large trees, limit the depth and handle errors/cycles according to your contract.

### 11.3. Files.walkFileTree (Java 7+)

If you need control before/after entering a directory, skipping a branch, or handling `visitFileFailed` errors, `Files.walkFileTree` with `FileVisitor` is usually better suited than writing manual recursion with `DirectoryStream`.

**Do not write manual recursion** unless you handle symlink cycles, read permissions at each level, very deep paths, too many open handles, and concurrent modifications. `DirectoryStream` remains great for **a single-pass listing of an individual directory**.

## 12. Concurrency Bugs, Symlinks, and TOCTOU

Suppose an application:

1. Sees `incoming/job.csv` from a `DirectoryStream`.
2. Checks `Files.isRegularFile(entry)` and `Files.size(entry)`.
3. Opens the file with `Files.newBufferedReader(entry, UTF_8)`.
4. Moves the file after processing.

Between each step, another process can delete, rename, or replace the entry with a symbolic link. Filtering once **does not lock the file**. The application must handle `IOException` during the actual open/read/move operations and establish an ownership/idempotency policy if "process a file exactly once" is required.

### 12.1. Following or Not Following Symbolic Links

`Files.isRegularFile(entry)` may follow links by default. If you want to classify **the entry itself** without following symbolic links:

```java
boolean regularWithoutFollowing =
        Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS);
```

This is a snippet importing `java.nio.file.LinkOption` with a `Path entry` variable. It is useful for making filter decisions, though it does not by itself prevent the entry from changing between the check and opening it.

### 12.2. SecureDirectoryStream (Provider-Dependent)

`SecureDirectoryStream<Path>` is a subtype of `DirectoryStream` that provides operations relative to an open directory handle to reduce race risks if the provider supports it. Do not assume every system returns the secure subtype.

```java
try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
    if (stream instanceof SecureDirectoryStream<?>) {
        System.out.println("Secure directory operations available");
    }
}
```

This is a snippet inside a method importing `SecureDirectoryStream`. The output depends on the provider. **Do not** treat `normalize().startsWith(root)`, a `*.csv` glob, or merely reading a `DirectoryStream` as a security sandbox. For untrusted directories, you also need to verify the root, symlink policy, filesystem permissions, and races.

## 13. Performance and Memory

`DirectoryStream` fits cases where you want to **read and process entries sequentially**. For directories with many entries, the application does not have to allocate a large `List` just to `for-each`. Keep in mind, however:

- The provider/OS may buffer and cache; there is no guarantee that the entire path uses strictly O(1) RAM across all implementations.
- A `Filter<Path>` calling `Files.size`, `Files.readAttributes`, or other I/O may incur multiple metadata accesses.
- If you collect all names to sort them, application memory grows with the number of entries.
- If processing each file takes a long time, keeping a `DirectoryStream` open too long can consume resources; consider batching and resource lifetimes.
- Do not use `DirectoryStream` as a continuous event-polling system; if you need to detect changes, consider `WatchService` paired with rescanning and handling potential event loss.

### 13.1. Counting Observed Entries

```java
long count = 0;
try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
    for (Path path : stream) {
        if (Files.isRegularFile(path)) {
            count++;
        }
    }
}
```

This is a snippet inside a method with `Path dir`. `count` only counts the entries seen by the iterator and matching the filter at check time. It does not prove a fixed count if the directory is modified concurrently.

## 14. Designing a Practical File-Processing Workflow

A program importing CSV files from a folder can follow this approach:

1. **Choose a trusted source:** the intake directory `Path` must be configured and have controlled permissions.
2. **List one level:** `newDirectoryStream(dir, "*.csv")`.
3. **Classify:** verify the entry is a regular file (and apply your symlink policy).
4. **Open/validate real data:** handle I/O and format errors directly at read time.
5. **Record result/move:** use file rename/move or a business mechanism ensuring idempotency and handling contention.
6. **Close resource:** close the stream before returning results or exiting the method.
7. **Do not rely on order:** if priority ordering is required, sort by an explicit criterion.
8. **Do not assume the listing is a snapshot:** if items may change or be deleted, prepare dedicated retry/error handling.

Illustrative example **collecting CSV names** without processing contents:

```java
static List<Path> csvCandidates(Path dir) throws IOException {
    List<Path> found = new ArrayList<>();
    try (DirectoryStream<Path> stream =
            Files.newDirectoryStream(dir, "*.csv")) {
        for (Path entry : stream) {
            if (Files.isRegularFile(entry)) {
                found.add(entry);
            }
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }
    found.sort(Path::compareTo);
    return found;
}
```

This is an illustrative method. It returns the `Path`s without copying contents or "claiming ownership" to process the files; permissions and existence must be rechecked at the actual open step. `Path::compareTo` makes sense when entries belong to the same provider; do not blindly use this comparator on `Path` objects from different `FileSystemProvider`s.

## 15. Common Mistakes

**1. Iterating over the same stream twice.** `DirectoryStream` only supports one `Iterator`; the second call throws `IllegalStateException`.

**2. Forgetting to close.** A stream holds a resource; use try-with-resources.

**3. Thinking `newDirectoryStream` automatically traverses the whole tree.** It only reads one level; for recursion use `walk`/`walkFileTree`.

**4. Thinking glob only returns regular files.** Glob matches names; a directory ending in `.txt` can still match.

**5. Trusting iterator order.** There is no ordering guarantee; if determinism is needed, sort explicitly.

**6. Only catching `IOException` on open.** I/O errors during iteration can arrive as `DirectoryIteratorException`.

**7. Misunderstanding errors in Filter.** Checked `IOException` from a filter can be wrapped when the iterator executes.

**8. Using `iterator.remove()` to delete files.** The iterator does not support `remove`; deletion is a separate `Files` operation with its own policy and `IOException`.

**9. Closing the stream and expecting to continue iterating.** Read-ahead items may remain, but it cannot be used as an open stream.

**10. Using `entry.toString()` as a bare filename.** That is the `Path` representation of the entry; `getFileName()` is the final name component.

**11. Thinking a size filter guarantees the file stays unchanged.** The entry can change after the check; handle races when opening it.

**12. Assuming `DirectoryStream` is a snapshot.** It is weakly consistent and may or may not see changes.

**13. Using `Files.list` and forgetting to close the Stream.** `Files.list` also holds a directory resource.

**14. Relying solely on `endsWith(".csv")` to trust valid CSV content.** A filename does not prove file format.

**15. Logging every raw `Path` without considering sensitive data.** Filenames may contain private information; log with control.

**16. Opening too many directories simultaneously.** Close each `DirectoryStream` when finished; file descriptors are finite.

**17. Deleting/moving files based on a just-read list without handling FileNotFound/I/O.** A changing directory can cause an entry to disappear.

**18. Treating `SecureDirectoryStream` as guaranteed on every filesystem.** It is a provider-dependent capability, not a universal guarantee.

## 16. Code Review Checklist

- [ ] Does the problem only need **single-level** listing, or does it actually need **tree** traversal?
- [ ] Is `try-with-resources` used every time a `DirectoryStream` is opened?
- [ ] Is there any accidental request for a **second iterator** or a second `for-each` over the same stream?
- [ ] Is anything relying on an **order** the API does not guarantee?
- [ ] Is a glob filter matching **names** rather than validating file type or content?
- [ ] Does a custom filter properly handle `IOException` and `DirectoryIteratorException`?
- [ ] Are directory-open errors distinguished from mid-iteration read errors?
- [ ] Is there a clear decision when `Files.isRegularFile` cannot determine attributes?
- [ ] Are a symlink policy and `NOFOLLOW_LINKS` applied where needed?
- [ ] Is the case where an entry is modified or deleted between listing and opening handled?
- [ ] Should memory stay bounded for huge directories, or is sorting required?
- [ ] Are provider/`Path` semantics used properly across Windows/Linux/macOS?
- [ ] Are empty directories, regular files, subdirectories, globs, failing Filters, and close exceptions tested?
- [ ] For sensitive processing, are permissions controlled without assuming `DirectoryStream` creates a sandbox?
- [ ] If using `Files.list/walk`, is the `Stream` closed?
- [ ] If recursion is needed, are depth, link cycle, and per-branch error policies in place?
- [ ] When writing/renaming/deleting files, are concurrency, retry, and idempotency policies defined?
- [ ] Does the caller know ownership and lifetime if an API returns the resource directly?

## 17. Self-Assessment Questions

**1.** What does `Files.newDirectoryStream(dir)` return? — An open `DirectoryStream<Path>` for **direct entries**.

**2.** Does this API automatically traverse subdirectories? — **No**; it iterates over a single level.

**3.** Why must try-with-resources be used? — To close the directory resource even when errors occur.

**4.** Can you use two `for-each` loops on the same `DirectoryStream`? — **No**; only one iterator is allowed.

**5.** Does the glob `*.txt` always return regular files? — **No**; it only filters entry names.

**6.** Is alphabetical ordering of entries guaranteed? — **No**; sort explicitly if needed.

**7.** How are I/O errors that occur while the iterator is running reported? — As **`DirectoryIteratorException`** with an `IOException` cause.

**8.** What happens if `Filter.accept` throws an `IOException`? — When the iterator executes the filter, the error can be wrapped in `DirectoryIteratorException`.

**9.** What does `Files.size(entry)` measure? — **Bytes**, not characters.

**10.** Can `Iterator.remove()` delete a file? — **No**, `DirectoryStream`'s iterator does not support `remove`.

**11.** After `close`, is `next()` guaranteed to throw immediately? — **No**, read-ahead elements may remain; that does not make it valid to use a closed stream.

**12.** Does `DirectoryStream` provide a stable snapshot? — **No**, the iterator is weakly consistent.

**13.** How is `Files.list` different? — It returns a `Stream<Path>` for a single level, suitable for pipelines, and still must be closed.

**14.** Want to find files across multiple levels deep? — Use `Files.walk` or `Files.walkFileTree`.

**15.** Why is `getFileName()` useful? — It gets the **entry name**, not the entire `Path` of the entry.

**16.** Can you completely trust `Files.isRegularFile` after filtering? — **No**; there is a race condition if the entry changes between operations.

**17.** When is `SecureDirectoryStream` used? — When the provider supports it and you need handle-relative operations to reduce certain race risks.

**18.** Can you reliably count "all files that existed at the exact start time" using only `DirectoryStream`? — Not guaranteed; it does not snapshot the directory.

## Official Documentation

- [Java SE 17 — DirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/DirectoryStream.html): Single-use iterator, read-ahead, close, weak consistency, unspecified order.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `newDirectoryStream` overloads, glob, filter, `Files.list/walk/walkFileTree`.
- [Java SE 17 — DirectoryIteratorException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/DirectoryIteratorException.html): wraps `IOException` during iteration.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle-relative operations when supported by the provider.
- [Java SE 17 — FileSystem.getPathMatcher](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html#getPathMatcher(java.lang.String)): provider-specific glob syntax.
- [Java SE 17 — FileVisitor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitor.html): callbacks when traversing an entire file tree.

**Takeaway:** `DirectoryStream` is a resource for **iterating directly over each entry of a single directory**. Use `try-with-resources`, request only **one iterator**, do not rely on ordering, understand that globs filter names and a `Filter` can perform I/O, and handle `DirectoryIteratorException` occurring during iteration. If you truly need to traverse an entire tree, choose `Files.walk`/`Files.walkFileTree` and separately address links, depth, and access permissions.