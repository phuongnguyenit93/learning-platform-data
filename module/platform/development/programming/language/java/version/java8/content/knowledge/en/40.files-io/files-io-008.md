# `UncheckedIOException` and Errors Occurring While Traversing Files and Directories in Java

## 1. Real-World Problem: Stream Creation Succeeds, Yet Traversal Fails

Java 8 added ways to read files and traverse directories using `Stream`, such as `Files.lines(path)`, `Files.list(directory)`, `Files.walk(root)`, and `Files.find(root, depth, predicate)`. These APIs are **lazy**: calling the stream-creation method does not mean all file lines or all directory-tree entries have been read. I/O can occur **when the terminal operation runs**, meaning **after the method has already returned the stream**.

Example:

```java
try (Stream<Path> paths = Files.walk(root)) {
    long total = paths.filter(Files::isRegularFile).count();
    System.out.println(total);
}
```

This is a **method snippet**, requiring imports `java.nio.file.Files`, `java.nio.file.Path`, and `java.util.stream.Stream`; `root` is supplied by the application. `Files.walk(root)` may inspect `root` and return a valid stream; when `count()` begins descending deeply, the filesystem can encounter an I/O failure—for instance, a directory is deleted, permissions change, or the device becomes unavailable.

**Question:** `IOException` is a *checked exception*, yet `Stream.filter`, `count`, and `forEach` do not declare `throws IOException`. How are I/O errors occurring while a stream is running represented?

**Answer:** Java uses `java.io.UncheckedIOException`, an **unchecked exception** wrapping an `IOException`. It was introduced in Java 8 and remains in use in modern Java.

- I/O errors **when opening a file/directory**: many factories like `Files.lines`, `Files.list`, and `Files.walk` declare **`throws IOException`**.
- I/O errors **after the stream has been created**, during reading/traversal: the API can throw **`UncheckedIOException`** from the stream operation that triggered reading.
- Business errors or bugs in lambdas: may be `IllegalArgumentException`, `NullPointerException`, or another runtime exception; do not assume every error inside a stream is I/O.

This lesson focuses on that distinction, error classification, resource closing, handling partially traversed results, and safe strategies for reading/traversing files.

## 2. What Class Is `UncheckedIOException`?

Abbreviated declaration in Java:

```java
public class UncheckedIOException extends RuntimeException {
    public UncheckedIOException(IOException cause);
    public UncheckedIOException(String message, IOException cause);
    @Override
    public IOException getCause();
}
```

This is an **API signature overview**, not source code recreating the class. Key points:

1. `UncheckedIOException` is a **`RuntimeException`**, so methods do not have to catch or declare this checked-wrapper exception.
2. It **only accepts an `IOException` as cause** through its standard constructors. `getCause()` is overridden to return `IOException`, not just a generic `Throwable`.
3. Constructors require a **non-null cause**; passing `null` triggers `NullPointerException`.
4. You can pass just the cause or include a contextual message such as the I/O operation name.
5. It is a mechanism to **adapt error propagation** across an API that does not support checked exceptions; it **does not fix the file error**, does not auto-retry, and cannot turn a half-finished traversal into a valid result.

```java
IOException diskError = new IOException("disk failure");
UncheckedIOException wrapper =
    new UncheckedIOException("reading input failed", diskError);

boolean sameCause = wrapper.getCause() == diskError; // true
boolean unchecked = wrapper instanceof RuntimeException; // true
```

This is a method snippet requiring `import java.io.IOException;` and `import java.io.UncheckedIOException;`. Wrapping preserves the cause and stack trace so error-handling layers can act on it instead of swallowing the exception or logging only a string message.

### 2.1. `IOException` and `UncheckedIOException` Do Not Replace Each Other at Every Layer

| Scenario | Typical exception type | How to interpret |
| --- | --- | --- |
| `Files.lines(missingPath)` cannot open the file | `IOException`, possibly `NoSuchFileException` | Failure while **creating/opening** the resource |
| `Files.walk(start)` fails accessing `start` | `IOException` | Factory could not return a valid stream |
| `Files.walk(start)` returned a stream, then deep traversal fails | `UncheckedIOException` | I/O error **during lazy traversal** |
| `Files.list(dir)` returned a stream, then entry reading fails | `UncheckedIOException` | Error reading entries after open |
| `Files.lines(path, charset)` fails reading or decoding invalid bytes after open | `UncheckedIOException` | Error during stream consumption |
| `BufferedReader.lines()` encounters `IOException` in `readLine()` | `UncheckedIOException` | Reader wraps checked error into unchecked |
| Lambda `Integer.parseInt("bad")` | `NumberFormatException` | Data error, **not I/O** |
| Caller passes `null` to a non-null API | Possibly `NullPointerException` | Argument bug, should not be labeled I/O |
| `Files.walkFileTree` and visitor receive `IOException` | Checked `IOException` or custom visitor handling | Callback-based traversal API, not a lazy stream |

**Do not catch every `RuntimeException` and automatically reclassify it as a "file read error".** Doing so masks bugs and can trigger incorrect fallback behavior.

## 3. Why Can Errors Surface Late? Understanding Lazy Streams

A `Stream` has **two distinct phases**:

1. **Source/pipeline setup:** create the stream from a file or directory, attach `filter`, `map`, `peek`. For many APIs, elements have not been pulled yet and lambdas have not run.
2. **Terminal operation:** `forEach`, `collect`, `count`, `reduce`, `findFirst`... begins demanding elements from the source. I/O can fail while executing the terminal operation.

```java
Stream<String> stream = Files.lines(path, StandardCharsets.UTF_8);
Stream<String> filtered = stream.filter(s -> !s.isEmpty());
// No guarantee the entire file content has been read yet.

long nonEmpty = filtered.count();
// UncheckedIOException can arise during this consumption step.
```

This is an **illustrative snippet** without stream closing: production code must place `Files.lines` inside `try-with-resources` in the same scope of use. Requires importing `Files`, `StandardCharsets`, `Stream`, and having `path`.

### 3.1. Catch Placement Determines Whether Errors Are Caught

**Insufficient:** catching only `IOException` around the file-open call and returning the stream outside, leaving the consumer to traverse with no error-handling strategy.

```java
Stream<String> open(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
// Consumer elsewhere may hit UncheckedIOException
// inside forEach/collect/count and also must remember to close the stream.
```

This is a method snippet. In practice, returning a resource-holding stream pushes **closing the file** and **catching traversal errors** onto the consumer, which is easily forgotten.

**Cleaner pattern** when a service owns the entire read:

```java
List<String> loadLines(Path path) throws IOException {
    try (Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        try {
            return lines.collect(Collectors.toList());
        } catch (UncheckedIOException failure) {
            throw failure.getCause(); // convert back to checked IOException
        }
    }
}
```

This is a method snippet requiring imports `List`, `Path`, `Stream`, `Collectors`, `Files`, `StandardCharsets`, `UncheckedIOException`, `IOException`. It **intentionally** exposes a checked `throws IOException` contract for all read-time I/O failures. If another failure occurs such as a bug in a collector, that error propagates as itself.

Note: closing the stream in `try-with-resources` can also raise errors; with `Files.lines` on modern JDKs, stream close errors may be wrapped as `UncheckedIOException`. If an API must **strictly normalize all I/O errors to checked `IOException`**, design the catch scope to surround the closing step as well and decide how to preserve suppressed exceptions, rather than catching only around the terminal operation as above. For many services, keeping the runtime wrapper up to a single boundary layer is simpler.

### 3.2. Intermediate Operations Do Not Necessarily Run Immediately

`Stream.filter`/`map` build a pipeline. `peek` is often used for observation/debugging, yet should not be relied upon to record **every element**: short-circuiting operators like `findFirst`/`anyMatch` or stream optimizations can prevent some elements from passing through the action you expect.

```java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    Optional<String> first = lines.findFirst();
    // Needs only partial data; does not mean the whole file is valid.
}
```

This snippet requires `Optional`. Successfully retrieving the first element **does not prove there are no I/O errors on subsequent lines**. If business logic requires checking the entire file, actually consume the entire content and handle errors per contract.

## 4. `BufferedReader.lines()`: Classic Model of Errors Arising During Traversal

`BufferedReader.lines()` is a Java 8 API returning a `Stream<String>` fed by `readLine()` calls. If an `IOException` occurs while reading, the stream reports **`UncheckedIOException`** from the consuming method.

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    reader.lines().forEach(System.out::println);
} catch (IOException openOrCloseError) {
    // Error may be in opening/closing BufferedReader.
} catch (UncheckedIOException readError) {
    IOException rootCause = readError.getCause();
    // Error while terminal operation consumed lines.
}
```

This is a method snippet requiring `BufferedReader`, `IOException`, `UncheckedIOException`, `Files`, `StandardCharsets`. There are two distinct failure paths: `Files.newBufferedReader` construction/closing and lazy reading through `lines()`. Use both catch branches so neither is missed.

### 4.1. `BufferedReader.lines()` Does Not Own Closing the Reader

`BufferedReader.lines()` returns a stream referencing an open reader; **closing the Stream does not reliably replace closing the `BufferedReader`**, because this API does not promise transferring resource ownership to the stream. Place **`BufferedReader` in `try-with-resources`** as shown, or explicitly attach `onClose` if building an abstraction that manages closing.

Conversely, `Files.lines(path)` returns a stream **owning a reference to the open file**, and the Javadoc requires **closing the stream itself** to release the file. Distinguishing data-source ownership prevents file-descriptor leaks.

### 4.2. Do Not Interact Directly with the Reader While the Stream Is Consuming

The `BufferedReader.lines` Javadoc requires not operating on the reader while the stream's terminal operation is executing; otherwise results are undefined.

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    Stream<String> lines = reader.lines();
    // Do not call reader.readLine() from another thread
    // while lines.forEach(...) is processing.
}
```

This is a snippet. Do not use a single `BufferedReader` as a **concurrent** read source for multiple streams or another thread without dedicated synchronization rules. The Stream API does not turn a sequential file reader into an unconditionally parallel-readable source.

## 5. `Files.lines()`: Open Errors and Data-Read Errors Can Differ in Type

`Files.lines(Path, Charset)` and `Files.lines(Path)` have existed since Java 8. Key traits:

- Calling `Files.lines(...)` **can throw checked `IOException` immediately upon opening the file**.
- Lines are read lazily as the terminal operation needs them; read errors or **undecodable** data after the stream is returned are wrapped in `UncheckedIOException`.
- `Files.lines(path)` defaults to **UTF-8**, though passing `StandardCharsets.UTF_8` explicitly clarifies the service contract.
- The returned stream must be closed with `try-with-resources`; merely collecting all lines into a `List` **does not promise closing the file**.
- Do not modify the file while a terminal operation is consuming it; the API docs warn results are then undefined.

```java
Path path = Paths.get("data", "events.txt");

try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long errors = lines.filter(line -> line.startsWith("ERROR")).count();
    System.out.println(errors);
} catch (UncheckedIOException duringRead) {
    // Error occurred while stream read/closed the file after opening.
} catch (IOException duringOpen) {
    // Could not open the file.
}
```

This snippet requires imports `Paths`, `Path`, `Files`, `StandardCharsets`, `Stream`, `UncheckedIOException`, `IOException`. When using this catch pattern in a service layer, map both cases to meaningful error codes without exposing raw filesystem paths or stack traces externally.

### 5.1. Encoding Errors Are I/O Errors, Not Just One Invalid Business Line

Suppose a file contains bytes that are not valid UTF-8 while the client expects UTF-8. `Files.lines` can report the decoding failure during reading via `UncheckedIOException`. Never catch that error, skip a line, and still claim "the whole file was read cleanly".

If the file format is Windows-1252 or UTF-16, specify the charset per contract using `StandardCharsets` or an appropriate `Charset.forName`; do not switch charsets randomly just to make an exception go away. Input requiring encoding conversion may need its own ingestion step.

### 5.2. `readAllLines` Differs from `lines` in Error Timing and Memory

`Files.readAllLines(path, charset)` reads **the entire content** into a `List<String>` and returns; it declares `throws IOException` and closes the file inside the method. It is simple for small files yet uses significant memory for large ones.

`Files.lines(path, charset)` saves memory in many streaming scenarios, yet callers must **close the stream**, accept errors occurring during traversal, and take care if not consuming all content. Neither API is "universally better"; choose by size and processing needs.

## 6. `Files.list()`: Listing a Directory via Lazy Stream

`Files.list(dir)` returns a stream of **direct entries** under `dir`, **without recursing**. Opening the directory can throw checked `IOException`; after returning the stream, I/O errors when reading entries can be wrapped as `UncheckedIOException`.

```java
try (Stream<Path> entries = Files.list(directory)) {
    entries.forEach(path -> {
        // Process each direct path in directory.
    });
}
```

This is a snippet inside a method with a valid `Path directory` declaring `throws IOException` or catching it; requires `Stream` and `Files`.

**Pitfall:** the filesystem can change while listing is in progress. The stream from `Files.list` is **weakly consistent**: it does not freeze directory contents and may or may not reflect changes made after creation. Thus, the returned list is not a transactional filesystem snapshot.

### 6.1. `Files.list` vs. `Files.walk`

| API | Scope | Notes |
| --- | --- | --- |
| `Files.list(dir)` | Single directory level, lists child entries | Non-recursive, returns stream holding directory open |
| `Files.walk(root)` | Deep tree walk from `root` | Supports `maxDepth`, stream includes `root` |
| `Files.find(root,maxDepth,predicate)` | Walks tree and filters with attributes | Predicate receives both `Path` and `BasicFileAttributes` |
| `Files.walkFileTree(root,visitor)` | Callback/visitor-based traversal | Handles `visitFileFailed`, `postVisitDirectory` per policy |

`Files.list` does not automatically fetch detailed metadata for each entry. An extra call like `Files.size(entry)` inside `map` can itself throw checked `IOException`; that is an error **from the operation inside the lambda**, requiring handling separate from directory listing errors.

## 7. `Files.walk()`: Deep Traversal and Mid-Stream Failures

`Files.walk(start)` returns a `Stream<Path>` populated lazily by walking directories. It normally starts with `start` itself; if `start` is a directory, child entries and descendants appear during consumption.

```java
try (Stream<Path> paths = Files.walk(root)) {
    List<Path> files = paths
        .filter(Files::isRegularFile)
        .collect(Collectors.toList());
}
```

This snippet requires importing `Files`, `Path`, `Stream`, `List`, `Collectors` and having `root`. Opening can throw checked `IOException`; I/O errors arising while opening subdirectories **after the stream is returned** are wrapped in `UncheckedIOException`.

### 7.1. `walk` Does Not "Skip Every Failing Directory" and Continue

If lazy traversal hits an unhandled `IOException`, the stream can terminate with `UncheckedIOException`. **There is no guarantee** this `Stream` will move on to sibling directories and keep going as if nothing happened.

If business logic **must selectively skip failing directories**, use `Files.walkFileTree` with `FileVisitor.visitFileFailed` or a dedicated traversal with a policy. Never catch an error outside `forEach` and try to continue consuming **the same failed stream**; after a terminal operation throws, the stream cannot be reused as new.

### 7.2. `maxDepth` Bounds Scope and Cost

`Files.walk(root,maxDepth)` limits levels:

- `maxDepth=0`: visits only `root`.
- `maxDepth=1`: `root` and direct child entries.
- `maxDepth=Integer.MAX_VALUE`: intends full tree traversal (also the `walk(root)` overload).

```java
try (Stream<Path> paths = Files.walk(root, 1)) {
    long entries = paths.count();
}
```

This snippet requires handling checked `IOException` from the factory. For large directories or untrusted inputs, limits on depth, permitted files, element counts, and deadlines may be required; **`maxDepth` does not limit element count**.

### 7.3. Symbolic Links, Cycles, and Permissions

`Files.walk` **does not follow symbolic links** by default. If `FileVisitOption.FOLLOW_LINKS` is passed, the file tree can contain cycles; the JDK detects cycles and can report `FileSystemLoopException`, a subtype of `FileSystemException`/`IOException`, wrapped via the lazy stream path.

Do not enable `FOLLOW_LINKS` unless the system requires it, especially when walking user-controlled directories. When links must be followed, enforce depth limits, path-safety policies, and loop error handling per contract.

## 8. `Files.find()`: Traversal Combined with Attribute Filtering

`Files.find(start,maxDepth,matcher)` and its options overload return a lazily traversed `Stream<Path>` similar to `Files.walk`. A useful difference is that the matcher receives **`Path` and `BasicFileAttributes`**, avoiding re-querying attributes in a separate `filter` when classifying files.

```java
try (Stream<Path> found = Files.find(
        root, 2,
        (path, attributes) ->
            attributes.isRegularFile() && attributes.size() > 0)) {
    long nonEmptyFiles = found.count();
}
```

This snippet requires importing `Files`, `Path`, `Stream` and having `root`; the enclosing method declares or handles `IOException`. Traversal can still fail with I/O errors after stream creation and wrap them in `UncheckedIOException`.

Do not assume this predicate runs against an immutable filesystem snapshot. During processing, files may be modified or deleted; attribute values can go stale before you open a file. If the application needs consistent state, use a separate transaction/reconciliation design; `Files.find` does not hold filesystem locks on all files.

## 9. Errors from the Stream Source vs. Errors from Per-File Lambdas

Two frequently confused exception sources:

**A. Stream source fails to fetch the next element:**

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(this::recordPath);
}
// If the walker cannot traverse a subdirectory, the source may
// throw UncheckedIOException from the terminal operation.
```

**B. A lambda receives a `Path`, performs further I/O, and hits a checked exception:**

```java
try (Stream<Path> paths = Files.list(root)) {
    paths.map(path -> {
        try {
            return Files.size(path);
        } catch (IOException error) {
            throw new UncheckedIOException(
                "Cannot read file size: " + path.getFileName(),
                error);
        }
    }).forEach(System.out::println);
}
```

Both are snippets inside appropriate classes/methods, requiring `Files`, `Path`, `Stream`, `IOException`, `UncheckedIOException`; snippet A assumes a `recordPath` method. In B, `Stream.map` accepts a `Function<Path,Long>` that does not declare checked `IOException`, so you must catch and **rewrap with context**. That is your own code **explicitly throwing** `UncheckedIOException`, not `Files.list` automatically wrapping `Files.size`'s error.

### 9.1. Java Lambdas Do Not Automatically Accept Checked `IOException`

The following **does not compile** when `Files.size` declares a checked exception:

```java
// Does not compile:
// Stream<Path> paths = ...;
// paths.map(path -> Files.size(path)).forEach(System.out::println);
```

Java does not automatically convert all checked exceptions inside lambdas to unchecked. You need a `try/catch` inside the lambda, a helper with a clear error policy, or sequential processing in a `throws IOException` method. Avoid creating generic "sneaky throws" to bypass checked exceptions, as that obscures I/O contracts.

### 9.2. Helper to Wrap I/O Errors Properly

```java
static long fileSizeUnchecked(Path file) {
    try {
        return Files.size(file);
    } catch (IOException error) {
        throw new UncheckedIOException(
            "Cannot read size: " + file.getFileName(),
            error);
    }
}
```

This is a **method snippet** requiring imports `Path`, `Files`, `IOException`, `UncheckedIOException`. Adding the filename to a technical exception helps internal logs; however, in systems handling sensitive data, **redact** or substitute safe IDs when surfacing messages to clients.

### 9.3. Do Not Wrap Every `RuntimeException` into `UncheckedIOException`

`UncheckedIOException` takes an `IOException` as cause. A `NullPointerException` caused by a code bug is a different class of problem. Do not construct `new IOException(originalRuntime)` and wrap it just to make all failures look like I/O: that destroys taxonomy and causes wrong handling. Keep data errors, configuration errors, I/O errors, and programming bugs separate.

## 10. Mid-Traversal Failures Can Leave Partial Processing

Lazy traversal typically processes each element before fetching the next. If after two successful lines I/O fails on the third line, the first two callbacks may **already have executed**.

```text
Line 1 -> forEach: write DB / increment counter
Line 2 -> forEach: write DB / increment counter
Line 3 -> read hits IOException
       -> UncheckedIOException is thrown
       -> terminal operation aborts abnormally
```

**Do not treat this as a complete success**, and do not assume Java automatically rolls back the callbacks from the first two lines.

### 10.1. `collect` and `forEach` Carry Different Risk Levels

- `collect(toList())` normally **does not return a complete `List` to the caller** if the terminal operation throws. Yet side effects inside `map`/`peek`/custom collectors prior to the error may still have run.
- `forEach` updating a database, sending emails, or mutating an external `list.add` can leave **side effects** before failing.
- With `parallel()`, other tasks may continue or finish after one branch fails; the count of elements with side effects cannot be predicted in linear order.
- `findFirst` can succeed before reaching a corrupted region of the file; that **does not** prove the rest of the file is valid.

Thus, when a file import must be **all-or-nothing**, do not merely write `Files.lines(...).forEach(this::persist)`. Consider reading/validating records into staging or a database transaction, committing only once all required checks pass. For huge files, use batch transactions and explicit partial-import status markers per business contract.

### 10.2. Controlling Side Effects and Retries

If an import processed 2,000 lines and then failed, retrying the whole file can create duplicate data. Systems need one of these policies:

1. **Idempotent import:** each record has a business key / unique constraint, making retries safe.
2. **Staging + commit:** do not publish data until the entire batch is read and validated.
3. **Checkpoint/resume:** store confirmed read offsets in a design supporting resumption.
4. **Best effort:** skip errors per a published policy and **explicitly report missing data**, never calling it a full success.

`UncheckedIOException` only signals **an I/O failure occurred**. Rollback and retry policies belong to business logic and data storage, not the Stream API.

## 11. Resources Must Be Closed Even When Traversal Fails

`Files.lines`, `Files.list`, `Files.walk`, and `Files.find` return streams linked to open file or directory handles. Use `try-with-resources`:

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(System.out::println);
} catch (UncheckedIOException duringTraversal) {
    // Classify cause / fail the job.
} catch (IOException duringOpen) {
    // Could not open root.
}
```

`try-with-resources` calls `close()` upon leaving the block, even when the terminal operation throws. It **does not** turn a half-finished traversal into a success, nor does it return partially traversed files automatically.

### 11.1. Closing a Stream Differs from Exhausting a Stream

`Stream.count()` or `forEach` running through the pipeline **does not replace `close()`** on an I/O source. Pure in-memory streams from a `List` have no external resources to close, whereas the `Files` streams discussed here hold releasable resources. Closing promptly avoids holding file descriptors, directory handles, and causing delete/move errors on some OSes.

### 11.2. When Closing Also Fails

In `try-with-resources`, if code inside throws an exception and `close()` also throws, Java normally **preserves the primary exception** and attaches the close failure to `getSuppressed()`. Therefore, when investigating, inspect both the cause chain and suppressed exceptions (in secure logs) if the outcome is unclear.

For `Files.lines`, I/O errors on `close` may be wrapped as `UncheckedIOException` per Javadoc. With a `BufferedReader` directly owned in try-with-resources, `close` can throw checked `IOException`. Place `catch` blocks around the **entire** `try` block if the goal is uniformly mapping both read and close errors; do not catch only inside lambdas.

### 11.3. Do Not Return a Stream from a Helper and Forget the Resource

```java
Stream<Path> listFiles(Path root) throws IOException {
    return Files.walk(root);
}
```

This snippet **can be valid** if the helper contract explicitly requires the caller to call `close`. Yet handing streams out to callers makes resource management harder to track. For simpler service APIs, consider a **consumer callback** or a method that collects and closes before returning.

Callback-based API example:

```java
void visitPaths(Path root, Consumer<Path> visitor)
        throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        paths.forEach(visitor);
    }
}
```

This snippet requires `Consumer`, `Stream`, `Path`, `Files` and may propagate `UncheckedIOException` at runtime. The helper owns the resource and closes it promptly so callers do not need to remember closing; still, document **both error forms** so callers can classify them.

## 12. Wanting to Continue When One Entry Fails: Choose `walkFileTree` When Appropriate

A `Stream<Path>` from `Files.walk` can abort on a source-retrieval error. When you need a **per-file/directory error policy** capable of skipping certain failures, `Files.walkFileTree` and `FileVisitor` usually express it more clearly:

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error) throws IOException {
        recordSkippedFile(file, error);
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult postVisitDirectory(
            Path dir, IOException error) throws IOException {
        if (error != null) {
            recordDirectoryFailure(dir, error);
        }
        return FileVisitResult.CONTINUE;
    }
});
```

This is an **architectural snippet**, requiring `SimpleFileVisitor`, `FileVisitResult`, `Files`, `Path`, `IOException`, and application-defined `recordSkippedFile`/`recordDirectoryFailure`. The visitor receives errors in `visitFileFailed` or `postVisitDirectory` along the API's traversal path, allowing policy to return **CONTINUE**, **SKIP_SIBLINGS**, or **TERMINATE** as needed.

### 12.1. When Is `throws IOException` Still Needed?

`Files.walkFileTree` declares `throws IOException`; exceptions thrown by the visitor itself, unhandled traversal errors, or underlying failures can still surface. **Never** claim that merely overriding `visitFileFailed` guarantees zero exceptions. If business logic tracks per-file errors, you still need policies for `postVisitDirectory` errors, visitor errors, and non-I/O commit errors.

### 12.2. Not Every Error Should Be Skipped

If walking a directory for a backup requiring a complete manifest, encountering an inaccessible directory and returning `CONTINUE` produces an **incomplete list**. A backup/audit system must mark the job **PARTIAL/FAILED** or stop, never reporting `SUCCESS` just because the visitor finished the accessible parts.

For a thumbnail-search utility where completeness is non-critical, best-effort may be reasonable; still, UI/logs should report skipped counts and potential incompleteness.

### 12.3. Guarding Against Symlink Loops and Path Escapes

`Files.walkFileTree` does not follow symbolic links by default. If `FOLLOW_LINKS` is enabled, the visitor can receive `FileSystemLoopException` in `visitFileFailed`. For user-controlled directories, combine root, depth, symlink, and permission policies before using results for delete/copy operations. Do not treat stream or visitor traversal itself as a path-security sandbox.

## 13. Error-Handling Strategy Patterns by Category

A well-structured handler typically distinguishes:

| Error category | Example | Strategy |
| --- | --- | --- |
| Cannot open input | `NoSuchFileException`, `AccessDeniedException` in `Files.lines` | Report clear input/permission error |
| Lazy traversal failure | `UncheckedIOException` from `Files.walk`/`list` | Mark job `FAILED` or `PARTIAL` per contract, always close stream |
| Connection/device I/O loss | `IOException` as cause | Conditional retry if source supports it and is idempotent |
| Incompatible encoding | Wrapped decode failure | Verify charset/file encoding, do not silently drop lines |
| File modified during traversal | Possible `IOException` or weakly consistent results | Define snapshot/locking/versioning if required |
| Content parsing failure | `NumberFormatException`, JSON/domain error | Report data error, do not convert to I/O |
| Misused `Stream` lifecycle | `IllegalStateException` on stream reuse | Fix code, do not retry filesystem |
| Close failure | `IOException`/`UncheckedIOException` depending on resource | Record both primary and suppressed errors, avoid leaks |

### 13.1. Unwrapping the Real Cause for Classification

```java
try {
    importFile();
} catch (UncheckedIOException failure) {
    IOException io = failure.getCause();
    if (io instanceof NoSuchFileException) {
        // File may have been deleted after listing.
    } else if (io instanceof AccessDeniedException) {
        // Read permissions may have changed.
    } else {
        // Other I/O error: report/record per policy.
    }
}
```

This snippet requires an application-defined `importFile` and imports `IOException`, `UncheckedIOException`, `NoSuchFileException`, `AccessDeniedException`. Specific `IOException` subtypes depend on the filesystem/provider/OS; do not assume every permission failure **must** use `AccessDeniedException`. Keep safe metadata and the cause chain for log diagnostics.

### 13.2. Unwrap Only at Boundaries Where You Want to Change the Contract

`UncheckedIOException.getCause()` returns `IOException`. If a service method declares `throws IOException`, you can rethrow the checked exception to the caller. However, do not unwrap at every internal pipeline method; excessive catch/rethrow hurts maintainability and can lose operational context.

Consider mapping to domain error codes like `IMPORT_IO_ERROR` or `PARTIAL_IMPORT` with job IDs and redacted paths, rather than leaking raw exceptions in HTTP APIs.

### 13.3. Do Not Catch and Return an Empty Collection Everywhere

```java
// Risky approach:
try (Stream<Path> paths = Files.walk(root)) {
    return paths.collect(Collectors.toList());
} catch (IOException | UncheckedIOException error) {
    return Collections.emptyList();
}
```

This is an **anti-pattern snippet** in a method returning `List<Path>`. Returning an empty list makes callers think "no files exist", even though the source failed to open or failed halfway through. Use such a fallback only when **business rules explicitly equate read errors with empty data**; usually it is better to propagate the error or return a result with status `PARTIAL`/`FAILED`.

## 14. Runnable Program: Simulated Lazy Stream Error and Real File Traversal

The following example is written for **Java 8**, using APIs still applicable on modern JDKs. To avoid depending on arbitrary file permissions or file-deletion races, it creates a `FailingReader` that intentionally throws `IOException` on the third `readLine()` call. `BufferedReader.lines()` turns this error into **`UncheckedIOException` during the terminal operation**.

The program also creates a **temporary directory**, writes two small files, uses `Files.lines`/`list`/`walk`/`find`, attempts to open a missing file, and demonstrates **a lambda wrapping checked `IOException` itself**. Finally, it deletes the temporary directory and files without modifying the source repo.

Save as **UncheckedIOExceptionTraversalDemo.java**:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UncheckedIOExceptionTraversalDemo {
    static final class FailingReader extends BufferedReader {
        private final int failAtCall;
        private int readCalls;

        FailingReader(String text, int failAtCall) {
            super(new StringReader(text));
            this.failAtCall = failAtCall;
        }

        @Override
        public String readLine() throws IOException {
            readCalls++;
            if (readCalls == failAtCall) {
                throw new IOException("simulated read failure");
            }
            return super.readLine();
        }
    }

    public static void main(String[] args) throws IOException {
        IOException original = new IOException("disk failure");
        UncheckedIOException wrapper = new UncheckedIOException(
            "wrapped failure", original);
        System.out.println("Wrapper cause is IOException: "
            + (wrapper.getCause() == original));
        System.out.println("Wrapper runtime: "
            + (wrapper instanceof RuntimeException));

        try (BufferedReader normal =
                new BufferedReader(new StringReader("one\ntwo\n"))) {
            System.out.println("Normal reader lines: "
                + normal.lines().count());
        }

        List<String> seen = new ArrayList<>();
        try (BufferedReader broken =
                new FailingReader("alpha\nbeta\ngamma\n", 3)) {
            Stream<String> lines = broken.lines();
            System.out.println("Lazy stream created: true");
            try {
                lines.forEach(seen::add);
            } catch (UncheckedIOException error) {
                System.out.println("Lazy traversal cause: "
                    + error.getCause().getMessage());
            }
        }
        System.out.println("Lines visited before failure: " + seen);
        System.out.println("Traversal did not finish: " + (seen.size() == 2));

        Path root = Files.createTempDirectory("unchecked-io-example-");
        try {
            Path textFile = root.resolve("alpha.txt");
            Path logFile = root.resolve("beta.log");
            Files.write(textFile, Arrays.asList("first", "second"),
                StandardCharsets.UTF_8);
            Files.write(logFile, Arrays.asList("log"),
                StandardCharsets.UTF_8);

            try (Stream<String> lines =
                    Files.lines(textFile, StandardCharsets.UTF_8)) {
                System.out.println("Files.lines count: " + lines.count());
            }
            try (Stream<Path> entries = Files.list(root)) {
                System.out.println("Files.list count: " + entries.count());
            }
            try (Stream<Path> paths = Files.walk(root, 1)) {
                List<String> names = paths
                    .filter(Files::isRegularFile)
                    .map(p -> p.getFileName().toString())
                    .sorted()
                    .collect(Collectors.toList());
                System.out.println("Files.walk names: " + names);
            }
            try (Stream<Path> found = Files.find(
                    root, 1, (path, attributes) ->
                        attributes.isRegularFile())) {
                System.out.println("Files.find count: " + found.count());
            }

            Path missing = root.resolve("missing.txt");
            try (Stream<String> ignored =
                    Files.lines(missing, StandardCharsets.UTF_8)) {
                ignored.count();
            } catch (NoSuchFileException error) {
                System.out.println("Missing file at open: "
                    + error.getClass().getSimpleName());
            }

            AtomicInteger alreadyRead = new AtomicInteger();
            try {
                Stream.of(textFile, missing).mapToLong(path -> {
                    try {
                        long size = Files.size(path);
                        alreadyRead.incrementAndGet();
                        return size;
                    } catch (IOException error) {
                        throw new UncheckedIOException(
                            "Cannot read file size", error);
                    }
                }).sum();
            } catch (UncheckedIOException error) {
                System.out.println("Lambda cause: "
                    + error.getCause().getClass().getSimpleName());
            }
            System.out.println("Files measured before failure: "
                + alreadyRead.get());
        } finally {
            try (Stream<Path> paths = Files.walk(root)) {
                List<Path> toDelete = paths
                    .sorted(Comparator.reverseOrder())
                    .collect(Collectors.toList());
                for (Path path : toDelete) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

Compile and run on a JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 UncheckedIOExceptionTraversalDemo.java
java UncheckedIOExceptionTraversalDemo
```

If running **directly on JDK 8**, omit `--release 8` from `javac`. The program uses Java 8 APIs without `Files.readString`/`writeString` (added after Java 8).

**Deterministic stdout:**

```text
Wrapper cause is IOException: true
Wrapper runtime: true
Normal reader lines: 2
Lazy stream created: true
Lazy traversal cause: simulated read failure
Lines visited before failure: [alpha, beta]
Traversal did not finish: true
Files.lines count: 2
Files.list count: 2
Files.walk names: [alpha.txt, beta.log]
Files.find count: 2
Missing file at open: NoSuchFileException
Lambda cause: NoSuchFileException
Files measured before failure: 1
```

### 14.1. Explaining Each Group of Output

1. **Wrapper and cause:** `new UncheckedIOException(message, original)` preserves the original `IOException` object and is a runtime exception.
2. **Successful reader:** lines `one` and `two` are read normally; count is 2.
3. **Simulated-failure reader:** creating the stream succeeds (`Lazy stream created`). When `forEach` asks for the third line, `readLine` throws checked `IOException`; `BufferedReader.lines` converts it to `UncheckedIOException` with cause message `simulated read failure`.
4. **Partially processed data:** `forEach` had already added `alpha` and `beta` to `seen` before failing. Those two lines are not rolled back. The "2 lines" count in the test is strictly **controlled behavior in the mock reader**, not a fixed element count for real-world failures.
5. **`Files.lines`, `list`, `walk`, `find`:** both valid temporary files are listed/read; `Files.walk(root,1)` includes `root`, yet `filter(Files::isRegularFile)` excludes the root directory. Filenames are sorted for deterministic output.
6. **Error on open:** `Files.lines(missing)` fails **immediately at the factory**, throwing `NoSuchFileException`, a checked `IOException` subtype. No need to wait for a terminal operation to see this error.
7. **Lambda wrapping:** `Stream.of(textFile,missing).mapToLong` calls `Files.size`; the first file reads cleanly, while the second does not exist and throws `NoSuchFileException`. The lambda catches the checked exception and wraps it in `UncheckedIOException`. The counter incremented once before failing.
8. **Closing and cleanup:** `try-with-resources` closes I/O streams; the `finally` block walks the temp directory and deletes children before parents. The demo needs no external files and leaves the repository untouched.

## 15. Testing Error Handling at the Right Stage

### 15.1. Separating Open Failures and Traversal Failures

| Test | Setup | Expectation |
| --- | --- | --- |
| Open missing file | `Files.lines(missing)` | `IOException` (usually `NoSuchFileException`) right at factory |
| Open valid file | `Files.lines(existing)` | Stream created successfully |
| Mid-stream failure | `FailingReader` throws on 3rd `readLine` call | `UncheckedIOException` in terminal operation |
| Verify cause | `exception.getCause()` | The original `IOException` |
| Effects before failure | `forEach(seen::add)` | Already-seen elements may remain in the list |
| Closing after failure | `try-with-resources` or test close wrapper | Must close on both success and failure paths |
| Lambda hits missing file | `Files.size(missing)` inside `map` | Lambda wraps `IOException` into `UncheckedIOException` |
| Data-processing failure | `Integer.parseInt("abc")` in `map` | `NumberFormatException`, not turned into `IOException` |
| `FOLLOW_LINKS` with symlink loop | Test environment supporting symlinks | Handles `FileSystemLoopException`/I/O per contract |
| Visitor choosing `CONTINUE` | `Files.walkFileTree` on tree with failing entry | Reports `PARTIAL`; does not mark full `SUCCESS` |

**Limitation:** tests relying on real file permissions can be unstable across Windows/Linux, containers, CI users, or filesystem providers. Therefore, use **a mock reader failing after N reads** to test control flow, and reserve controlled integration tests for permission, symlink, and platform-specific behavior.

### 15.2. Do Not Depend on JDK Message Text

Never assert exact `getMessage()` strings generated by the filesystem provider for `NoSuchFileException`/`AccessDeniedException`. Paths, separators, and wording vary across OSes and JDKs. Assert **exception class/cause**, application error codes, and job status.

### 15.3. Test That Incomplete Traversals Do Not Report `SUCCESS`

In ingestion systems, after catching `UncheckedIOException`, verify that the business status is `FAILED` or `PARTIAL` per policy. A test checking only "no exception escaped" after catching is insufficient: the code may have silently returned incomplete data.

### 15.4. Use Self-Tracking Resources in Tests

You can build a fake `Reader` that tracks `close()` calls to verify try-with-resources runs even when a terminal operation throws. This is far more deterministic than measuring open OS file descriptors, which depends on the OS and requires external monitoring infrastructure.

## 16. Handling Parallel and Asynchronous Traversal

### 16.1. Parallel Streams Do Not Make I/O Resilient

`Files.walk(root).parallel()` can alter how the pipeline processes elements depending on source splittability; it **does not** turn filesystem operations into a thread-safe snapshot and does not make the source retry on errors.

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.parallel().forEach(this::processOne);
}
```

This is an architectural snippet assuming an application-defined `processOne`. If one task throws `UncheckedIOException`, side effects from other tasks may already have occurred; do not rely on execution order or assume all tasks stopped at the same instant. With blocking I/O, also consider not saturating the Common ForkJoinPool with long waits.

### 16.2. `CompletableFuture` Can Add Another Wrapper Layer

If you read a file inside `CompletableFuture.supplyAsync`:

```java
CompletableFuture<Long> job = CompletableFuture.supplyAsync(() -> {
    try (Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
});
```

This is a method snippet requiring `CompletableFuture`, `Files`, `Path`, `Stream`, `StandardCharsets`, `IOException`, `UncheckedIOException`. Stream-creation I/O errors are wrapped unchecked by your code; I/O errors in the terminal operation may already be `UncheckedIOException` and propagate out.

When the caller invokes `job.join()`, failures from the supplier can be **wrapped further in `CompletionException`**. Inside `exceptionally(error -> ...)`, unwrap the actual layers present rather than checking only `error instanceof UncheckedIOException` at the outermost level.

### 16.3. Choosing an Executor for Blocking I/O

`CompletableFuture.supplyAsync` without an explicit executor normally uses `ForkJoinPool.commonPool` (with JVM configuration caveats). Slow file or network reads can tie up shared workers. In high-load services, consider a **managed I/O executor** or truly non-blocking APIs alongside queue limits, open-file caps, and backpressure.

This is an architectural choice, not a rule that every `Files.lines` call needs a dedicated executor. For a CLI app reading a file step by step, a simple sequential loop can be easier to get right.

## 17. Safety, Performance, and Traversal Volume Control

### 17.1. Bounding Directory Trees and Untrusted Inputs

When `root` comes from a user, verify:

- `root` falls inside the authorized data area, not just an unnormalized string-prefix check.
- `maxDepth` prevents overly deep walks.
- Policies for `FOLLOW_LINKS` and symlink loops.
- Limits on file count, total bytes, and per-file size.
- Deadlines and I/O timeouts if supported by the filesystem/provider.
- Limits on concurrently open file descriptors/streams.
- Policies for files modified or deleted mid-scan.

`Files.walk` does not become a security sandbox on its own. `Files.isRegularFile(path)` checks state at a single moment; the file can change right afterward. If the app needs strong file identity or atomicity guarantees, add provider-specific mechanisms and TOCTOU-resistant designs.

### 17.2. Do Not Read Entire Large Files When Only Statistics Are Needed

`Files.readAllLines`/`collect(toList())` can consume huge memory. `Files.lines` enables streaming processing, though if a full-import transaction is required, you may need staging/batching and separate completeness checks. Make the memory vs. consistency trade-off explicit.

### 17.3. Do Not Use `parallelStream` as the Default for I/O

Parallelism benefits depend on source splittability, I/O latency, OS limits, and contention costs. Many threads opening files concurrently can slow down the service or exhaust file descriptors. Benchmark on real data before increasing parallelism.

### 17.4. Controlled Observability in Logs

Logs can record error codes, job IDs, processed file/row counts, stage (`OPEN`/`ITERATE`/`CLOSE`), cause class, redacted path metadata, and correlation IDs. Never expose raw `IOException.toString()`, internal paths, stack traces, or full file contents in HTTP responses.

For concurrent close/task failures, inspect `getSuppressed()` alongside `getCause()` in technical logs. Avoid firing duplicate alerts for the same failure just because it appears in both primary and suppressed chains.

## 18. Common Mistakes and Fixes

1. **Catching only `IOException` around a terminal operation.** Wrong because lazy traversal can throw `UncheckedIOException`. **Fix:** catch both paths at the appropriate boundary.
2. **Thinking `Files.walk(root)` returning a stream means traversal finished.** Wrong; only `root` may have been checked. **Fix:** remember terminal operations consume the source.
3. **Thinking `Files.lines(path).count()` succeeding means subsequent reads cannot fail.** False if the file changes or is reread. **Fix:** give each read its own error handling and policy.
4. **Forgetting `try-with-resources`.** I/O streams hold resources. **Fix:** close the `Stream` returned by `Files`; for `BufferedReader.lines`, close the reader.
5. **Reusing a stream after a terminal operation or failure.** Invalid lifecycle. **Fix:** create a new stream if retries are allowed and design idempotent policies.
6. **Catching `UncheckedIOException` and returning `Collections.emptyList()`.** Makes callers think the directory was empty. **Fix:** return an error or `PARTIAL`/`FAILED` status.
7. **Turning all lambda errors into `IOException`.** Masks bugs like `NullPointerException`. **Fix:** wrap checked `IOException` into `UncheckedIOException` only for genuine I/O.
8. **Forgetting to inspect `getCause()`.** Loses the filesystem error subtype needed for classification. **Fix:** inspect the `IOException` cause and subtypes rather than parsing messages.
9. **Thinking `UncheckedIOException` retries automatically.** It does not. **Fix:** retry conditionally based on error type, idempotency, and limits.
10. **Assuming `forEach` is transactional.** Side effects already executed do not roll back. **Fix:** use staging/transactions/checkpoints per domain.
11. **Handling one parallel branch's error and reporting overall completion.** Other tasks may still leave side effects. **Fix:** coordinate completion and job status explicitly.
12. **Using `Files.walk` when you need to skip individual failing directories.** The stream may abort on source errors. **Fix:** use `walkFileTree` with `visitFileFailed` and an explicit policy.
13. **Lumping open errors and traversal errors under the same "not found" message.** Cause could be permissions, hardware, or encoding. **Fix:** classify stage, cause, and action.
14. **Using `Files.isRegularFile` as a guarantee the file stays present.** Races exist between check and use. **Fix:** handle I/O errors on the actual operation instead of relying on pre-checks.
15. **Operating directly on the reader while `reader.lines()` runs.** The API guarantees no correct behavior. **Fix:** single owner per reader, no interleaving.
16. **Enabling `FOLLOW_LINKS` without limits.** Risks symlink loops and escaping root. **Fix:** enforce depth, policies, and path checks.
17. **Closing a stream and trying to keep pulling elements.** That is a lifecycle error, not a recovery technique. **Fix:** manage stream scope consistently.
18. **Using real file permissions to test lazy failures across all CI.** Tests break across OSes/runners. **Fix:** use a fake `BufferedReader` or deterministic exception-injecting source.
19. **Marking an import successful merely because an exception was caught.** Does not guarantee completeness. **Fix:** status and processed counts must reflect reality.
20. **Using newer APIs without noting versions:** `Files.readString`/`Files.writeString` arrived in Java 11, outside Java 8. **Fix:** use `Files.lines`/`newBufferedReader`/`Files.write` for Java 8 builds or explicitly state the higher JDK requirement.

## 19. API Decision Table

| Goal | API to consider | Proper error handling |
| --- | --- | --- |
| Read entire small text file | `Files.readAllLines(path,charset)` | Checked `IOException`, file closed inside method |
| Stream large text file | `Files.lines(path,charset)` | Checked on open, `UncheckedIOException` on lazy read, close stream |
| Read via existing reader | `BufferedReader.lines()` | `UncheckedIOException` on terminal read error, close reader |
| List direct entries | `Files.list(dir)` | Checked on open, `UncheckedIOException` during traversal, close stream |
| Simple multi-level traversal | `Files.walk(root,maxDepth)` | Lazy traversal errors can abort; close stream |
| Search files by attributes | `Files.find(root,depth,predicate)` | Lazy errors similar to `walk`, close stream |
| Traverse with per-entry skip/continue error policy | `Files.walkFileTree(root,visitor)` | `visitFileFailed`/`postVisitDirectory` and checked `IOException` |
| Lambda invoking checked I/O | `try/catch IOException` inside lambda | `throw new UncheckedIOException(error)` to propagate |
| Service committing to `throws IOException` | Unwrap `UncheckedIOException.getCause()` at boundary | Handle close errors per policy too |
| Best-effort scan | Visitor/status result with error list | Never hide partial results |
| All-or-nothing import | Staging/transaction | Traversal failure triggers rollback / no commit |
| Input with untrusted symlinks | Walk with explicit depth/options | Prevent loops, path escapes, TOCTOU |
| Deterministic lazy failure testing | Fake `BufferedReader` throwing on Nth read | Assert cause, partial side effects, close |
| High-load multi-file statistics | Bounded-concurrency I/O pipeline | Do not assume parallel stream is optimal |

## 20. Self-Study Questions (with Answers)

**1. Is `UncheckedIOException` a checked or unchecked exception?**  
Unchecked, because it extends `RuntimeException`.

**2. Why can `Files.walk(root)` both declare `throws IOException` and throw `UncheckedIOException`?**  
Initial open/access failures belong to the factory, whereas errors occurring **after returning the stream** during lazy traversal cannot be declared as checked exceptions via the Stream API.

**3. What is the return type of `UncheckedIOException.getCause()`?**  
`IOException`.

**4. Can you construct `new UncheckedIOException((IOException)null)`?**  
No. The constructor requires a non-null cause; passing `null` throws `NullPointerException`.

**5. Has `Files.lines(path, UTF_8).filter(...)` already read the entire file?**  
No. The pipeline is lazy; a terminal operation triggers reading on demand.

**6. If `BufferedReader.lines()` fails on the third line during `forEach`, could the first two lines already have been processed?**  
Yes; callbacks that already ran do not roll back automatically. Side effects must be managed per business contract.

**7. Does `try-with-resources` close the resource when a terminal operation throws an exception?**  
Yes, it runs `close` upon exiting the block; `close` itself can also fail and produce suppressed exceptions.

**8. How do streams from `Files.lines` and `BufferedReader.lines` differ in closing?**  
`Files.lines` returns a stream owning a file resource that requires **closing the stream**; with `BufferedReader.lines`, **close the reader** owned by the app.

**9. Does `Files.list(dir)` descend into subdirectories?**  
No, it lists entries at a single level.

**10. Does `Files.walk(root,1)` include `root`?**  
Yes, starting with `root` and then direct child entries up to depth 1.

**11. What extra capability does `Files.find` provide over `walk`/`filter`?**  
The predicate receives both `Path` and `BasicFileAttributes`, avoiding repeated metadata lookups when filtering by attributes.

**12. Why does the Java compiler reject `map(path -> Files.size(path))`?**  
`Files.size` declares checked `IOException`, whereas `Function.apply` does not allow throwing that checked exception; you must catch/wrap or handle it differently.

**13. Is every `RuntimeException` inside a stream an `UncheckedIOException`?**  
No. Code bugs and data-parsing failures use other exception types.

**14. Can you catch a lazy `Files.walk` error and reuse the same stream to "resume where it stopped"?**  
No. Streams are single-use; the source may be in an inconsistent/failed state with no resume contract.

**15. When is `Files.walkFileTree` more useful than `Files.walk`?**  
When you need fine-grained handling of per-file/per-directory access errors via a visitor and policy-based continue/skip/terminate control.

**16. Should you default to `return Collections.emptyList()` for every `IOException`/`UncheckedIOException`?**  
No. It conflates I/O failures with "no data".

**17. Why can I/O errors under `parallel()` complicate side-effect management?**  
Multiple elements may already have been processed on other threads; when one branch fails, prior side effects do not automatically roll back.

**18. What if a file is checked for existence and then deleted before reading?**  
Handle `IOException`/`NoSuchFileException` on the actual operation; pre-checks do not guarantee future existence.

**19. Should lazy I/O failures be tested using `Thread.sleep()` and file permission changes?**  
Usually no; results vary across OS/CI environments. A fake reader throwing on a specific read count is far more deterministic.

**20. Has `Files.readString` existed since Java 8?**  
No, since Java 11. For the Java 8 module, use compatible APIs or clearly state the required JDK level.

## 21. Official Reference Sources (Currently Applicable APIs)

The APIs studied here were introduced in **Java 8** and remain maintained in modern JDKs. Methods released after Java 8 have been clearly noted to avoid compatibility confusion:

- [`UncheckedIOException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html): constructors, `RuntimeException` inheritance, `IOException getCause()`, non-null cause requirement.
- [`Files` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `lines`, `list`, `walk`, `find`, `walkFileTree`, lazy traversal, stream resources, and two-stage I/O errors.
- [`BufferedReader` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): `lines()`, lazy reading, `IOException` wrapping, and requirement not to operate on the reader concurrently with terminal operations.
- [`FileVisitor` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileVisitor.html): `visitFileFailed`, `postVisitDirectory`, and controlling tree traversal.
- [`SimpleFileVisitor` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): convenience class for selective visitors.
- [`Stream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): lazy pipelines, terminal operations, single-use streams, and close semantics.
- [`IOException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): checked I/O exceptions and cause classification.
- [`NoSuchFileException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/NoSuchFileException.html): subtype used when a file does not exist.
- [`Files` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/nio/file/Files.html): cross-reference for Java 8 compatible APIs.

**Concluding principle:** I/O errors can happen **during traversal, not just on open**. When using Streams with files or directories, anticipate `UncheckedIOException`, preserve the `IOException` cause, close resources, and never mark an incomplete traversal as successful. When you need a policy to continue past individual entry errors, choose a visitor API and record incomplete results explicitly.
