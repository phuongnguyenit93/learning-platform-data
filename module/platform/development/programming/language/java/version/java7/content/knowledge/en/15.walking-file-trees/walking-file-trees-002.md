# Closing Directory Streams and Handling DirectoryIteratorException in Java

**Topic:** Java 7 — Walking File Trees  
**Lesson:** Closing Directory Streams and Handling `DirectoryIteratorException`  
**Practice Requirements:** Java 17+; the NIO.2 APIs introduced in Java 7 are still in active use and are not legacy techniques. Examples use temporary directories and clean up data in `finally`, while preferring stdout messages independent of operating system paths.

## 1. Two Distinct Risks When Iterating a Directory

Listing entries in a directory is an I/O task, not just a loop over an existing `List<Path>`. Two responsibilities must be handled side by side:

1. **Closing the open resource:** `Files.newDirectoryStream(dir)` may open and hold a directory handle. If not closed after iteration, the process may hold unnecessary resources, put pressure on handle limits, and cause directory rename/delete operations to fail on some operating systems.
2. **Distinguishing open errors from iteration errors:** when the factory opens a directory, an error can be a checked `IOException`. Once the directory is open, if the iterator encounters an I/O error **during traversal**, it throws an unchecked `DirectoryIteratorException` with the underlying `IOException` in `getCause()`.

Writing only `catch (IOException)` is not enough for iterator errors. Writing only `catch (DirectoryIteratorException)` is not enough for directory-open errors. And catching errors properly without calling `close` is still a design with a resource leak risk.

The most important pattern:

```java
Path dir = Path.of("documents");

try (DirectoryStream<Path> stream =
         Files.newDirectoryStream(dir)) {
    for (Path entry : stream) {
        System.out.println(entry.getFileName());
    }
} catch (DirectoryIteratorException ex) {
    throw ex.getCause();
}
```

This is a **snippet inside a method** declaring `throws IOException`, with imports for `Path`, `Files`, `DirectoryStream`, `DirectoryIteratorException`, and `IOException`. It does not create the `documents` directory itself. With `try-with-resources` (TWR), the directory stream is closed even if processing encounters an error. When an iterator I/O error is wrapped in `DirectoryIteratorException`, the `catch` translates it back into a checked `IOException` matching the method's contract.

**Core value:** handle the *lifecycle* properly and preserve the true *nature of the error cause*.

## 2. What Is DirectoryStream?

`java.nio.file.DirectoryStream<T>` is an interface that extends `Closeable` and `Iterable<T>`. The most common use case is `DirectoryStream<Path>` to read **the direct entries** inside a directory.

`Files` factory methods:

```java
// Iterate over all direct entries:
DirectoryStream<Path> entries =
        Files.newDirectoryStream(dir);

// Filter by glob on filename:
DirectoryStream<Path> textFiles =
        Files.newDirectoryStream(dir, "*.txt");

// Filter with custom logic:
DirectoryStream<Path> regular =
        Files.newDirectoryStream(
            dir, path -> Files.isRegularFile(path));
```

These are **illustrative snippets**, not standalone programs. Every opened `DirectoryStream` must be closed with clear ownership; do not create multiple streams like above and leave them unclosed.

Key properties to remember:

| Property | Behavior |
| --- | --- |
| Open time | `Files.newDirectoryStream` returns an open stream that may hold resources |
| Closing | `close()` or TWR; release the resource at scope exit |
| Iterating entries | `for (Path entry : stream)` via `Iterable` |
| Number of iterators | **A single iterator** per `DirectoryStream` |
| Ordering | No guaranteed entry order |
| Consistency | **Weakly consistent**; directory may change during iteration |
| Depth | Lists **one level**, not automatically recursive |
| I/O error during iteration | `DirectoryIteratorException` with `IOException` as cause |
| Entry existence | A listed `Path` may be deleted/modified immediately afterward |

Do not confuse `DirectoryStream<Path>` with `java.util.stream.Stream<Path>`. They share a similar name, but they have **different interfaces, usage patterns, and exception behavior**.

### 2.1. Differences from List<Path>

A `List<Path>` already collected into memory typically does not hold a directory handle and can provide multiple iterators. By contrast, `DirectoryStream` is tied to the filesystem:

- It allows `iterator()` to succeed **only once**.
- A subsequent `hasNext()` call may perform I/O and throw `DirectoryIteratorException`.
- A stream's iterator should not be returned outside the closed scope.
- It is not a full snapshot of the directory, even if you read all entries without error.

If the application only needs a small or medium list of filenames, you can collect a `List<String>` inside TWR and **return an immutable copy**. If true streaming across multiple layers is required, the API must state clearly that **the caller is responsible for closing** and bound the lifetime.

## 3. Closing Properly with try-with-resources

`DirectoryStream` extends `Closeable`, so it can be used directly:

```java
try (DirectoryStream<Path> stream =
         Files.newDirectoryStream(dir)) {
    for (Path entry : stream) {
        process(entry);
    }
}
```

This is a snippet inside a method that handles `IOException` and has an application-provided `process` method.

**TWR closes the stream when:**

- All entries have been iterated.
- A `break` occurs because a file was found.
- A `return` exits the method.
- The iterator throws `DirectoryIteratorException`.
- `process` throws its own exception.
- Any exception exits the `try` body.

`DirectoryStream.close()` can throw `IOException`. TWR has rules that preserve the primary error and attach **suppressed exceptions** so cleanup failures do not silently mask body errors. Section 8 demonstrates this with a controlled test.

### 3.1. Do Not Return an Iterator Outside the Closed Scope

The following code has a bug:

```java
Iterator<Path> broken(Path dir) throws IOException {
    try (DirectoryStream<Path> stream =
            Files.newDirectoryStream(dir)) {
        return stream.iterator();
    }
}
```

This is an error-demonstration method, not a standalone runnable program. By the time the caller receives the iterator, `stream` is **already closed**. An iterator with read-ahead buffering might still yield a few entries, but there is no guarantee allowing it to be used as an open traversal.

If you need to return a lazy resource, design an `AutoCloseable` type with clear ownership so the caller uses it inside TWR. If you only need a finite result, collect it and return a `List` after closing.

### 3.2. Break Does Not Lose Cleanup

```java
Path first = null;

try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir, "*.csv")) {
    for (Path entry : stream) {
        first = entry;
        break;
    }
}
```

This is a snippet. Even when stopping at the first entry, TWR still calls `close()`. You do not need to read to the end of the directory for the resource to be closed.

### 3.3. Runnable Example: Single Iterator, Proper Scope Closure

Create `DirectoryStreamLifecycleDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class DirectoryStreamLifecycleDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("ds-life-");
        Path a = dir.resolve("a.txt");
        Path b = dir.resolve("b.txt");
        Path other = dir.resolve("skip.log");

        try {
            Files.writeString(a, "A", StandardCharsets.UTF_8);
            Files.writeString(b, "B", StandardCharsets.UTF_8);
            Files.writeString(
                    other, "X", StandardCharsets.UTF_8);

            DirectoryStream<Path> opened =
                    Files.newDirectoryStream(dir, "*.txt");

            try (opened) {
                List<String> names = new ArrayList<>();
                for (Path entry : opened) {
                    names.add(entry.getFileName().toString());
                }
                Collections.sort(names);
                System.out.println("txt=" + names);

                try {
                    opened.iterator();
                    System.out.println("unexpected-second");
                } catch (IllegalStateException ex) {
                    System.out.println(
                            "second-iterator-rejected=true");
                }
            }

            try {
                opened.iterator();
                System.out.println("unexpected-after-close");
            } catch (IllegalStateException ex) {
                System.out.println(
                        "closed-iterator-rejected=true");
            }
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(other);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DirectoryStreamLifecycleDemo.java
java DirectoryStreamLifecycleDemo
```

**Exact stdout:**

```text
txt=[a.txt, b.txt]
second-iterator-rejected=true
closed-iterator-rejected=true
```

Because directories do not guarantee entry order, the example **sorts** the names before printing. `try (opened)` uses an already-declared effectively final variable, valid syntax since Java 9. If using Java 7, declare the resource inside the TWR parentheses.

**Note:** calling `iterator()` a second time throws `IllegalStateException`, which is an **iterator contract** violation, not an I/O error. `DirectoryIteratorException`, on the other hand, indicates an I/O error encountered during iteration. These two exceptions are not interchangeable.

## 4. Distinguishing IOException and DirectoryIteratorException

Navigation table when an application encounters errors:

| Execution Step | Example | Error Type to Prepare For |
| --- | --- | --- |
| Opening directory | `Files.newDirectoryStream(dir)` | Checked `IOException`; may be `NotDirectoryException`, `NoSuchFileException`, etc. |
| Requesting second iterator | `stream.iterator()` | `IllegalStateException` |
| Requesting iterator of closed stream | `stream.iterator()` | `IllegalStateException` |
| Fetching next entry | `iterator.hasNext()`/`next()` | `DirectoryIteratorException` wrapping `IOException` |
| Filter invokes a failing I/O operation | `filter.accept(path)` throws `IOException` | Iterator wraps it in `DirectoryIteratorException` |
| Reading an entry's contents | `Files.readString(path, UTF_8)` | `IOException` **from the file-reading operation**, does not automatically become DIEx |
| Closing directory stream | `stream.close()` | `IOException` or suppressed when body has a primary error |

**Why is DIEx unchecked?** `java.util.Iterator` declares `hasNext()` and `next()` without declaring checked `throws IOException`. When fetching an entry requires I/O and fails, NIO.2 must propagate the error via an exception type compatible with the iterator interface: `DirectoryIteratorException` extends `ConcurrentModificationException`, which is an unchecked exception.

**Do not assume from this that the directory suffered concurrent modification.** Even though DIEx has `ConcurrentModificationException` as its superclass, its purpose here is to represent an I/O error during iteration; inspect `getCause()`.

### 4.1. Pattern for Translating Iterator Errors Back to Checked IOException

```java
static List<Path> collect(Path dir)
        throws IOException {
    List<Path> found = new ArrayList<>();

    try (DirectoryStream<Path> stream =
            Files.newDirectoryStream(dir)) {
        for (Path file : stream) {
            found.add(file);
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }

    return found;
}
```

This is an illustrative method requiring imports for `ArrayList`, `List`, `Path`, `Files`, `DirectoryStream`, `DirectoryIteratorException`, and `IOException`. `DirectoryIteratorException.getCause()` is declared to return **`IOException`**, so it can be rethrown directly in a `throws IOException` method.

If opening the directory fails immediately, the checked `IOException` propagates naturally. If the iterator fails, TWR closes the resource and the `catch` translates the error back into the right checked type.

**Do not use `catch(Exception ex) { return List.of(); }`.** A directory failing during iteration **does not mean the directory is empty**. For backup, indexing, and auditing, returning an empty list can corrupt business results.

### 4.2. Runnable Example: Failure Immediately at Open Time

Create `DirectoryOpenFailureDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class DirectoryOpenFailureDemo {
    public static void main(String[] args)
            throws IOException {
        Path file = Files.createTempFile(
                "not-a-directory-", ".txt");

        try {
            Files.writeString(
                    file, "content", StandardCharsets.UTF_8);

            try (DirectoryStream<Path> opened =
                    Files.newDirectoryStream(file)) {
                System.out.println(
                        "unexpected-open="
                        + opened.iterator().hasNext());
            } catch (IOException ex) {
                System.out.println(
                        "open-failed-as-io=true");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DirectoryOpenFailureDemo.java
java DirectoryOpenFailureDemo
```

```text
open-failed-as-io=true
```

The program passes a **regular file** as the argument when requesting to open a **directory**. The operation fails immediately when calling the factory, so `IOException` is caught. The example avoids hardcoding an exception subtype because providers may report different details. The `try` body references the resource so `-Xlint:all` does not warn about an unused variable.

## 5. DirectoryIteratorException During Iteration

`DirectoryIteratorException` is an exception wrapping an underlying `IOException`:

```java
try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir)) {
    for (Path entry : stream) {
        process(entry);
    }
} catch (DirectoryIteratorException ex) {
    IOException underlying = ex.getCause();
    throw underlying;
}
```

This is a snippet inside a `throws IOException` method. The underlying error could be disk I/O, directory changes, access permissions, a filter failing to read metadata, or another provider issue.

Do not classify every exception thrown inside the `for` body as DIEx:

```java
for (Path entry : stream) {
    String data = Files.readString(
            entry, StandardCharsets.UTF_8);
    validate(data);
}
```

Here you may encounter:

- `DirectoryIteratorException` when the iterator fails to fetch an entry.
- A direct checked `IOException` when `Files.readString` fails to read the file's contents.
- A domain error such as `IllegalArgumentException` from `validate`.

Handling may differ: a corrupted file might be recorded and skipped to continue if policy allows, whereas **a failing directory iterator** may leave the scan incomplete and require stopping or reporting failure.

### 5.1. Filter Errors Are Also Wrapped

`Files.newDirectoryStream(dir, filter)` accepts a `DirectoryStream.Filter<Path>`, which has the method:

```java
boolean accept(Path entry) throws IOException;
```

Because a filter can perform I/O such as `Files.size(entry)` or `Files.readAttributes(entry, ...)`, an `IOException` thrown by `accept` is turned into a `DirectoryIteratorException` by the iterator. If the filter throws another `RuntimeException`, it may propagate as-is.

**Reliable I/O error testing:** instead of changing directory permissions or deleting an entry at an exact moment (which varies between Windows and Linux), you can use a filter that **intentionally throws `IOException`**. That is a valid failure injection according to the Javadoc.

### 5.2. Runnable Example: Filter Throwing IOException and Translating Back to Checked

Create `DirectoryFilterFailureDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryIteratorException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class DirectoryFilterFailureDemo {
    static void translate(Path dir) throws IOException {
        try (DirectoryStream<Path> stream =
                Files.newDirectoryStream(
                    dir, entry -> {
                        throw new IOException("filter-io");
                    })) {
            for (Path ignored : stream) {
                System.out.println("unreachable");
            }
        } catch (DirectoryIteratorException ex) {
            throw ex.getCause();
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("filter-io-");
        Path entry = dir.resolve("entry.txt");

        try {
            Files.writeString(
                    entry, "x", StandardCharsets.UTF_8);

            try (DirectoryStream<Path> stream =
                    Files.newDirectoryStream(
                        dir, path -> {
                            throw new IOException("filter-io");
                        })) {
                for (Path ignored : stream) {
                    System.out.println("unreachable");
                }
            } catch (DirectoryIteratorException ex) {
                System.out.println(
                        "iterator-wrapped=true");
                System.out.println(
                        "cause=" + ex.getCause().getMessage());
            }

            try {
                translate(dir);
            } catch (IOException ex) {
                System.out.println(
                        "translated=" + ex.getMessage());
            }
        } finally {
            Files.deleteIfExists(entry);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DirectoryFilterFailureDemo.java
java DirectoryFilterFailureDemo
```

```text
iterator-wrapped=true
cause=filter-io
translated=filter-io
```

This is an **intentional fault simulation**, not a production filter pattern. The directory has exactly one entry, so the filter is guaranteed to be called during iteration. The first pass prints the wrapper and cause; the second calls `translate` to rethrow `IOException` so a public method can keep a checked contract. In both cases, TWR closes the stream.

**Important:** DIEx originates from **the process of fetching entries**, not from constructing a `Path` or calling `toString()` on a name. When an error occurs, do not assume you can keep reading the rest of the iterator accurately and completely.

## 6. Read-Ahead, Single Iterator, and State After Close

The `DirectoryStream` Javadoc makes non-obvious guarantees:

- The iterator performs **read-ahead** of at least one entry in `hasNext()`.
- If `hasNext()` returns `true` and `next()` is called immediately afterward, `next()` will not fail due to an I/O error or stream closure for that already-prefetched entry.
- An error on the next `hasNext()` call can still occur. Therefore, place the `catch` around **the entire traversal**.
- After `close()`, an iterator **obtained beforehand** may continue returning a few buffered entries. Once the buffer is exhausted, `hasNext()` returns `false` and `next()` throws `NoSuchElementException`.
- Calling `stream.iterator()` a second time (or after close) throws `IllegalStateException`.
- The iterator is weakly consistent, so results may reflect some changes made to the directory while the traversal is running.

**Do not rely on read-ahead as a way to keep using a closed stream.** The number of buffered entries is not guaranteed by the API and may vary across providers. A service using `return stream.iterator()` inside TWR has a lifecycle bug even if it occasionally manages to read a few entries.

**Do not treat traversal order as file creation order** or alphabetical order. When a fixed order is needed, materialize and sort.

### 6.1. An API That Cannot Be Iterated Twice

`DirectoryStream` extends `Iterable`, yet is not like a collection:

```java
try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir)) {
    for (Path file : stream) {
        process(file);
    }
    // Second pass is invalid on the same stream:
    for (Path file : stream) {
        processAgain(file);
    }
}
```

This is an error-demonstration snippet (requiring `process`/`processAgain`). If two passes are needed, reopen a stream for the second pass or collect a snapshot after the first pass. Reopening the stream may see a different state because the directory is not locked like a snapshot.

## 7. Error Policy: Stop, Propagate, or Allow Partial?

A file-traversal system should define its policy upfront:

| Scenario | Typically Reasonable Behavior |
| --- | --- |
| Directory cannot be opened | Fail the operation with context about the directory and cause |
| Iterator cannot read the next entry | Fail or return a clearly marked partial result; **never** report full success |
| An entry's contents cannot be read | Per business rules: fail-fast or record per-file error, never hide it |
| Filter returns false | Intentionally skip that entry |
| Filter throws IOException | Catch DIEx/cause and report error; do not equate with "no match" |
| Close IOException | Do not swallow silently; log/propagate depending on primary/suppressed |
| Entry deleted between list and read | Handle file I/O failure separately; do not treat listing a `Path` as guaranteeing existence |

For example, an application scans a directory for backup: after processing 100 files, the iterator fails on the next file. You cannot claim the backup is complete. You may need to return `PARTIAL` with the processed list and error, or delete staging to fail the whole run.

A simple web UI listing filenames might accept "partial + warning", but it must **display that the list is incomplete**, rather than pretending the directory only contains those files.

### 7.1. Where to Catch?

`try-with-resources` guarantees cleanup before the exception reaches an outer `catch`:

```java
try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir)) {
    for (Path entry : stream) {
        process(entry);
    }
} catch (DirectoryIteratorException ex) {
    // At this point the stream has been closed or close was attempted.
    throw ex.getCause();
}
```

If you need to preserve **the entire exception chain**, you can wrap DIEx instead of throwing only its cause:

```java
try (DirectoryStream<Path> stream =
        Files.newDirectoryStream(dir)) {
    for (Path entry : stream) {
        process(entry);
    }
} catch (DirectoryIteratorException ex) {
    throw new IllegalStateException(
            "Failed listing " + dir, ex);
}
```

Both are snippets. The first keeps a checked `throws IOException` API. The second preserves DIEx in the cause chain while changing the API to an unchecked error. Choose according to your contract; do not arbitrarily change the error type just to hide a problem.

## 8. Suppressed Exceptions When close Also Fails

`DirectoryStream.close()` can throw `IOException`. With TWR, if:

- The `try` body throws `DirectoryIteratorException` (the primary iterator error).
- `close()` subsequently throws `IOException` (an additional cleanup error).

then **the iterator error remains primary**; the close error is placed in `getSuppressed()` on the primary exception.

**Distinguishing cause and suppressed:**

- `DirectoryIteratorException.getCause()` returns the `IOException` that caused the iterator to fail.
- `DirectoryIteratorException.getSuppressed()` may contain additional errors from closing the resource.
- If the `try` body completes normally but `close` fails, the close exception can become the primary exception.

It is not easy to reliably trigger a real close failure across all operating systems. The example below creates a simulated `DirectoryStream` on purpose to verify the TWR and exception contract.

### 8.1. Runnable Example: Primary from Iterator, Suppressed from Close

Create `SuppressedDirectoryFailureDemo.java`:

```java
import java.io.IOException;
import java.nio.file.DirectoryIteratorException;
import java.nio.file.DirectoryStream;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.NoSuchElementException;

public class SuppressedDirectoryFailureDemo {
    static final class FailingStream
            implements DirectoryStream<Path> {

        @Override
        public Iterator<Path> iterator() {
            return new Iterator<>() {
                @Override
                public boolean hasNext() {
                    throw new DirectoryIteratorException(
                            new IOException("iteration-io"));
                }

                @Override
                public Path next() {
                    throw new NoSuchElementException();
                }
            };
        }

        @Override
        public void close() throws IOException {
            throw new IOException("close-io");
        }
    }

    public static void main(String[] args) {
        try (FailingStream stream = new FailingStream()) {
            for (Path unused : stream) {
                System.out.println("unreachable");
            }
        } catch (DirectoryIteratorException ex) {
            System.out.println(
                    "primary=" + ex.getCause().getMessage());
            System.out.println(
                    "suppressed-count="
                    + ex.getSuppressed().length);
            System.out.println(
                    "suppressed-close="
                    + ex.getSuppressed()[0].getMessage());
        } catch (IOException ex) {
            System.out.println("unexpected-close-primary");
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SuppressedDirectoryFailureDemo.java
java SuppressedDirectoryFailureDemo
```

```text
primary=iteration-io
suppressed-count=1
suppressed-close=close-io
```

This is a test with **injected failures**, not how a real `DirectoryStream` is implemented in production. It demonstrates why TWR is preferable to an ad-hoc `finally` calling `close` (which could mask the body error if suppression is not handled properly).

**Note when doing `throw ex.getCause()`:** suppressed exceptions attached to DIEx **do not automatically transfer** onto the rethrown underlying `IOException` object. For systems needing forensic details, log the full DIEx or preserve an appropriate chain. Do not just print `cause.getMessage()` and discard the stack trace and suppressed cleanup error.

## 9. Files.list and Files.walk: Streams Must Also Be Closed

In Java 8+ and especially Java 17+, there are also APIs returning `java.util.stream.Stream<Path>`:

- `Files.list(dir)`: only direct entries of the directory, **not recursive**.
- `Files.walk(root)`: **depth-first** traversal across a file tree, with an overload limiting `maxDepth`.
- `Files.find(root, maxDepth, matcher, options...)`: traversal with a matcher using file attributes.

These streams can hold directory resources. Unlike streams from `List.of(...).stream()`, they **must be closed**, typically with TWR, even after a terminal operation finishes or exits early.

**I/O errors must be handled differently:**

| API | Return Type | Open Error | I/O Error While Consuming | Closing |
| --- | --- | --- | --- | --- |
| `Files.newDirectoryStream` | `DirectoryStream<Path>` | `IOException` | `DirectoryIteratorException` | TWR on `DirectoryStream` |
| `Files.list` | `Stream<Path>` | `IOException` | `UncheckedIOException` | TWR on `Stream` |
| `Files.walk` | `Stream<Path>` | `IOException` | `UncheckedIOException` | TWR on `Stream` |
| `Files.find` | `Stream<Path>` | `IOException` | `UncheckedIOException` | TWR on `Stream` |
| `Files.walkFileTree` | `Path` | `IOException` | Checked `IOException`/visitor policy | Method manages traversal itself |

**Do not catch `DirectoryIteratorException` as the default handler for a `Files.walk` pipeline.** Per the API, I/O errors arising after the stream is returned are typically wrapped in `UncheckedIOException`. And do not treat every `RuntimeException` from the stream as I/O: application-written filters or mappers can also throw logic errors.

### 9.1. Runnable Example: Files.list vs. Files.walk

Create `FilesStreamTraversalDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class FilesStreamTraversalDemo {
    static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args)
            throws IOException {
        Path root =
                Files.createTempDirectory("list-walk-");
        Path nested = root.resolve("nested");
        Path a = root.resolve("alpha.txt");
        Path child = nested.resolve("child.txt");

        try {
            Files.createDirectory(nested);
            Files.writeString(
                    a, "a", StandardCharsets.UTF_8);
            Files.writeString(
                    child, "b", StandardCharsets.UTF_8);

            List<String> top;
            try (Stream<Path> entries = Files.list(root)) {
                top = entries
                        .map(p -> p.getFileName().toString())
                        .sorted()
                        .toList();
            }

            List<String> allFiles;
            try (Stream<Path> entries = Files.walk(root)) {
                allFiles = entries
                        .filter(Files::isRegularFile)
                        .map(root::relativize)
                        .map(FilesStreamTraversalDemo::portable)
                        .sorted()
                        .toList();
            }

            System.out.println("list=" + top);
            System.out.println("walk-files=" + allFiles);
        } finally {
            Files.deleteIfExists(child);
            Files.deleteIfExists(a);
            Files.deleteIfExists(nested);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FilesStreamTraversalDemo.java
java FilesStreamTraversalDemo
```

```text
list=[alpha.txt, nested]
walk-files=[alpha.txt, nested/child.txt]
```

Both streams are closed in proper scope. `Files.list` returns direct entries including the directory `nested`, whereas `Files.walk` descends and also picks up `nested/child.txt`; the filter keeps only regular files. Names are sorted, and the separator is replaced **only for stdout printing**.

### 9.2. Translating UncheckedIOException Back to Checked IOException

Example method serving a `throws IOException` API:

```java
static List<Path> sortedEntries(Path dir)
        throws IOException {
    try (Stream<Path> paths = Files.list(dir)) {
        return paths.sorted().toList();
    } catch (UncheckedIOException ex) {
        throw ex.getCause();
    }
}
```

This is an **illustrative method** with imports for `List`, `Path`, `Files`, `Stream`, `IOException`, and `UncheckedIOException`. An error opening `Files.list` is already a checked `IOException` and propagates naturally; errors inside the terminal pipeline can arrive as `UncheckedIOException`.

**Understand lazy evaluation:** merely creating a `Stream<Path>` or calling `filter`/`map` does not complete the traversal. When the terminal operation executes inside the TWR scope, the directory resource stays open and is closed right afterward.

**Do not do this:**

```java
// Anti-pattern:
Stream<Path> paths = Files.walk(root);
List<Path> data = paths.toList();
// The terminal operation does not replace the responsibility to close.
```

Even after calling `toList()`, proper code needs `try (Stream<Path> paths = Files.walk(root))` to close the I/O resource.

## 10. Files.walkFileTree: Tree-Managing Visitor and Checked Errors

`Files.walkFileTree` has a different contract from `Files.walk`. It performs a synchronous traversal and invokes `FileVisitor<Path>`. Typically `SimpleFileVisitor<Path>` is used with its callbacks:

- `preVisitDirectory(dir, attrs)`: starting to traverse a directory.
- `visitFile(file, attrs)`: visiting a file.
- `visitFileFailed(file, exc)`: unable to visit or read attributes.
- `postVisitDirectory(dir, exc)`: finished a directory; `exc` may carry an I/O error from iterating the directory.

Each callback returns a `FileVisitResult` (`CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, or `TERMINATE` per the corresponding rules) or throws an appropriate exception. `walkFileTree` manages its internal directory streams itself; **the caller does not close a returned `Stream`**, because it returns the `Path` upon completion.

**Do not ignore `exc` in `postVisitDirectory`** if the application requires complete results. An iterator error while walking a directory can be delivered to the visitor through that callback per contract.

### 10.1. Runnable Example: Checked Error and Completion Policy

Create `FileTreeVisitorDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

public class FileTreeVisitorDemo {
    static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args)
            throws IOException {
        Path root =
                Files.createTempDirectory("visitor-");
        Path sub = root.resolve("nested");
        Path rootFile = root.resolve("root.txt");
        Path child = sub.resolve("child.txt");

        try {
            Files.createDirectory(sub);
            Files.writeString(
                    rootFile, "root", StandardCharsets.UTF_8);
            Files.writeString(
                    child, "child", StandardCharsets.UTF_8);

            List<String> visited = new ArrayList<>();
            Path returned = Files.walkFileTree(
                    root, new SimpleFileVisitor<>() {
                        @Override
                        public FileVisitResult visitFile(
                                Path file, BasicFileAttributes attrs) {
                            visited.add(portable(
                                    root.relativize(file)));
                            return FileVisitResult.CONTINUE;
                        }

                        @Override
                        public FileVisitResult visitFileFailed(
                                Path file, IOException exc)
                                throws IOException {
                            throw exc;
                        }

                        @Override
                        public FileVisitResult postVisitDirectory(
                                Path dir, IOException exc)
                                throws IOException {
                            if (exc != null) {
                                throw exc;
                            }
                            return FileVisitResult.CONTINUE;
                        }
                    });

            visited.sort(String::compareTo);
            System.out.println("files=" + visited);
            System.out.println(
                    "returned-root=" + returned.equals(root));

            try {
                Files.walkFileTree(
                        root, new SimpleFileVisitor<>() {
                            @Override
                            public FileVisitResult visitFile(
                                    Path file,
                                    BasicFileAttributes attrs)
                                    throws IOException {
                                throw new IOException("visitor-failure");
                            }
                        });
                System.out.println("unexpected-visitor-success");
            } catch (IOException ex) {
                System.out.println(
                        "visitor-error=" + ex.getMessage());
            }
        } finally {
            Files.deleteIfExists(child);
            Files.deleteIfExists(rootFile);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FileTreeVisitorDemo.java
java FileTreeVisitorDemo
```

```text
files=[nested/child.txt, root.txt]
returned-root=true
visitor-error=visitor-failure
```

This example traverses a tree with transparent handling of `visitFileFailed` and `postVisitDirectory`. The list after traversal is sorted so it does not depend on entry order.

If a visitor explicitly throws `IOException`, `walkFileTree` propagates that error to the caller. If directory traversal itself fails, the visitor receives notice through the appropriate callback and must decide whether to stop or record partial status.

**Do not equate `Files.walkFileTree` with `Files.walk`:**

- `walkFileTree`: callbacks, checked errors, method manages traversal/lifecycle.
- `walk`: lazy `Stream<Path>`, requires TWR and can throw `UncheckedIOException` in the pipeline.

When complex logic is needed—such as skipping subtrees, limiting depth, visitor error policies, or backup/indexing—`walkFileTree` is usually the clearest choice.

## 11. Service API: Never Leave an Iterator Alive After Close

An API serving a UI or service can return an immutable result:

```text
listTxtNames(Path dir) -> List<String> immutable

- Only fetch direct .txt files in the directory.
- Read and close DirectoryStream completely inside the method.
- May propagate IOException on open/iterate/close.
- Sort results for consistent ordering.
- Do not return an iterator/stream still tied to a filesystem handle.
```

### 11.1. Runnable Example: A File-Listing Service

Create `SafeDirectoryListingDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryIteratorException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class SafeDirectoryListingDemo {
    static List<String> listTxtNames(Path dir)
            throws IOException {
        List<String> result = new ArrayList<>();

        try (DirectoryStream<Path> entries =
                Files.newDirectoryStream(dir, "*.txt")) {
            for (Path entry : entries) {
                if (Files.isRegularFile(entry)) {
                    result.add(
                        entry.getFileName().toString());
                }
            }
        } catch (DirectoryIteratorException ex) {
            throw ex.getCause();
        }

        result.sort(String::compareTo);
        return List.copyOf(result);
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("safe-list-");
        Path a = dir.resolve("alpha.txt");
        Path b = dir.resolve("beta.txt");
        Path log = dir.resolve("ignored.log");

        try {
            Files.writeString(a, "a", StandardCharsets.UTF_8);
            Files.writeString(b, "b", StandardCharsets.UTF_8);
            Files.writeString(
                    log, "log", StandardCharsets.UTF_8);

            List<String> names = listTxtNames(dir);
            System.out.println("names=" + names);
            System.out.println("count=" + names.size());

            try {
                names.add("other.txt");
                System.out.println("unexpected-mutable");
            } catch (UnsupportedOperationException ex) {
                System.out.println(
                        "immutable-result=true");
            }
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(log);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SafeDirectoryListingDemo.java
java SafeDirectoryListingDemo
```

```text
names=[alpha.txt, beta.txt]
count=2
immutable-result=true
```

TWR closes the directory stream before returning `List.copyOf(result)`. The caller receives an immutable collection by interface and holds no traversal resources. If the iterator encounters an I/O error, the method throws `IOException` instead of returning an incomplete list.

**Important limitation:** `Files.isRegularFile` may return `false` if attributes cannot be read. If backup or audit requires strictly not missing any file, use `Files.readAttributes` and handle specific errors. If symbolic links are present, `isRegularFile` may follow links by default; security policy must be defined separately.

## 12. Common Mistakes

| Mistake | Consequence | Right Way |
| --- | --- | --- |
| Opening `DirectoryStream` without closing | Directory handle leak | Use TWR |
| Closing only when loop finishes normally | `break`/exceptions leave resources open | TWR auto-closes on every exit path |
| Catching only `IOException` around `for-each` | Misses unchecked DIEx | Catch `DirectoryIteratorException` separately |
| Catching DIEx and returning `List.of()` | Equates scan failure with empty directory | Propagate/mark partial failure |
| Catching generic `ConcurrentModificationException` | Easy to misdiagnose error as concurrency-only | Catch exact DIEx and inspect `getCause()` |
| Calling `iterator()` multiple times | `IllegalStateException` | Single iterator or open another stream |
| Returning iterator inside TWR | Caller gets an already-closed iterator | Return snapshot or transfer ownership |
| Expecting closed iterator's buffer to be empty immediately | Read-ahead may still hold entries | Stop using after close |
| Relying on directory order | Unstable results | Sort when needed |
| Using `DirectoryStream` for recursive traversal | Single level only | `Files.walk`/`walkFileTree` |
| Using `Files.list` without TWR | Java `Stream` still holds directory handle | TWR on `Stream<Path>` |
| Catching DIEx for `Files.walk` | Pipeline usually wraps in `UncheckedIOException` | Catch `UncheckedIOException` |
| Thinking terminal `toList` auto-closes I/O stream | Does not guarantee release at scope exit | TWR |
| Ignoring `postVisitDirectory(exc)` | Fails to report incomplete traversal | Rethrow/record partial |
| Using `Files.isRegularFile` as a zero-error audit | May return `false` when inaccessible | `readAttributes` and handle `IOException` |
| Logging only `getCause().getMessage()` | Loses stack trace/suppressed errors | Preserve exception chain when needed |
| Unit testing via `chmod` or race timing | Unstable across OSes | Inject faults via filter/fake stream |
| Not checking symlinks/TOCTOU | Reading/deleting outside root | Explicit filesystem/permission policy |
| Walking millions of files then calling `sorted().toList()` | Memory grows with entry count | Bounded streaming or different design |

## 13. Security, Resource Limits, and Consistency

Closing `DirectoryStream` properly is a necessary condition, **not a sandbox or authorization**. When traversing a user-selected directory:

- **Trusted root:** control which directories the process is allowed to access; do not let names with `..` or arbitrary absolute paths escape scope.
- **Symlinks and junctions:** an entry may point outside the root; `Files.isRegularFile` may follow symbolic links by default. If policy requires not following them, use APIs with `LinkOption.NOFOLLOW_LINKS` and govern actual operations.
- **TOCTOU:** a file can be modified, deleted, or replaced with a link between listing and opening. To mitigate races where supported by the provider, consider `SecureDirectoryStream` along with directory-handle policies and OS permissions.
- **Weak consistency:** `DirectoryStream` does not freeze the directory. Retries may repeat old entries or see new ones. Define idempotency if each entry triggers side effects.
- **Quotas:** bound depth, file count, total bytes, and duration when scanning untrusted data. `DirectoryStream` enables lazy iteration but does not bound total work.
- **Partial results:** never return `SUCCESS` if an I/O error prevented scanning the whole directory. If partial results are acceptable, explicitly record the processed list and errors.
- **Do not assume `close` immediately interrupts another thread:** the Javadoc does not require `DirectoryStream` to support asynchronous close; one thread blocking in the iterator may cause `close` from another thread to wait.
- **Logging:** paths and filenames can be sensitive data. Log exceptions with control and avoid exposing private server paths in public responses.
- **Recursive resource usage:** do not open hundreds of nested directory streams simultaneously without limits and cleanup. For large trees, `Files.walkFileTree` is usually clearer.

### 13.1. When Using Stream, `sorted` Has a Cost

`Files.list` and `Files.walk` are lazy, but a `sorted().toList()` pipeline may need to hold many entries in memory. If the goal is simply processing a large set of files sequentially, consider `forEach` inside TWR or a visitor, with appropriate error collection. **Proper streaming and closing** do not automatically grant unlimited throughput: I/O bandwidth, handle limits, filesystem latency, and CPU still apply.

## 14. Code Review Checklist

1. Is `Files.newDirectoryStream` placed inside TWR?
2. Can `break`, `return`, or an exception exit the loop mid-way? Does TWR still protect it?
3. Are **open-time errors** and **iterator errors** clearly distinguished?
4. Is `DirectoryIteratorException` caught, `getCause()` read, and the I/O error not hidden?
5. Is it understood that `DirectoryIteratorException` extends `ConcurrentModificationException` yet represents an I/O error?
6. Does the filter call `Files.size`/`readAttributes`, and can it throw `IOException`?
7. Are `IOException`s from per-entry operations kept distinct from iterator errors?
8. Are suppressed close exceptions logged or preserved when needed?
9. Is `iterator()` ever called a second time or used after close?
10. Is a lazy iterator ever returned from a method that already closed the stream?
11. Are unguaranteed order, weak consistency, and directory mutations accounted for?
12. Do `Files.list`/`Files.walk` use TWR and handle `UncheckedIOException`?
13. Does `Files.walkFileTree` have policies for `visitFileFailed` and `postVisitDirectory(exc)`?
14. When a mid-traversal error occurs, is the result marked `FAILED`/`PARTIAL` instead of success?
15. Are entry counts, memory, depth, and operations bounded?
16. Have symlinks, root boundaries, permissions, and TOCTOU been reviewed?
17. Do unit tests use deterministic fault injection instead of relying on `chmod`/OS timing?
18. Does the code stay properly within Java 17+ current APIs without relying on provider-specific quirks?
19. If a service returns a result after TWR, is the result complete and free of held resources?
20. Is the stream guaranteed to close before cleaning up temporary directories on Windows?

## 15. Practice Exercises

**Exercise 1 — Lifecycle.** Run `DirectoryStreamLifecycleDemo`. What risks arise if TWR is removed? Why is calling `iterator()` a second time not like iterating over a `List` again?

**Exercise 2 — Open failure.** Run `DirectoryOpenFailureDemo`. Try pointing to a nonexistent path; compare the `IOException` subtype returned on your filesystem.

**Exercise 3 — Filter IOException.** Run `DirectoryFilterFailureDemo`. Modify the filter to throw `IOException` only when encountering a file named `trigger.txt`. Explain why you should not predict the order or how many files were processed before the error.

**Exercise 4 — Suppression.** Run `SuppressedDirectoryFailureDemo`. Change the fake stream so the body succeeds while `close` throws `IOException`; observe the primary error. Try TWR with two resources and explain why they close in reverse declaration order.

**Exercise 5 — Stream traversal.** Run `FilesStreamTraversalDemo`; add a second subdirectory. Write code to find the first file using `findFirst()` while still closing the resource properly with TWR.

**Exercise 6 — Visitor.** Run `FileTreeVisitorDemo`, adding a `visitFileFailed` branch that records errors and returns `CONTINUE`; compare when a partial result is valid versus when aborting is necessary.

**Exercise 7 — Immutable result.** Run `SafeDirectoryListingDemo`, scale the result list to large data, and analyze memory usage. Why can't you return an iterator after closing a `DirectoryStream`?

**Exercise 8 — Failure policy.** Design a backup for 10,000 files. If iteration fails at file 7,000, define the status, idempotent retry, and how to handle side effects that already occurred.

**Exercise 9 — Security.** Given an entry that is a symlink pointing outside the root, why doesn't proper `try-with-resources` prevent reading an out-of-bounds file? Propose a policy for controlling symlinks and TOCTOU.

## 16. End-of-Lesson Takeaways

- **`DirectoryStream` must be closed** with TWR, even on early loop exit or exceptions.
- **`Files.newDirectoryStream` failures on open** typically throw checked `IOException`.
- **I/O errors while the iterator reads entries** throw unchecked `DirectoryIteratorException`; read `getCause()` to obtain the underlying checked `IOException`.
- **`Filter.accept` may throw `IOException`**, and the iterator wraps that error into `DirectoryIteratorException` per contract.
- **A `DirectoryStream` has only one iterator**, no guaranteed entry order, and is not a directory snapshot.
- **TWR handles suppressed exceptions** when both iteration and `close` fail. Do not discard the cause chain when diagnostics are needed.
- **`Files.list/walk/find` return a `Stream<Path>` that must be closed**, though I/O errors in the pipeline typically arrive as `UncheckedIOException`.
- **`Files.walkFileTree` manages traversal and checked error callbacks**, fitting cases needing tree-level visitor policies.
- **Closing resources does not replace security/path validation**, especially regarding symlinks, TOCTOU, weak consistency, and incomplete scans.
- All of the above knowledge **still applies in Java 17+** and is not an outdated workaround.

## Official Documentation

- [DirectoryStream — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/DirectoryStream.html): lifecycle, single iterator, read-ahead, and `DirectoryIteratorException`.
- [DirectoryIteratorException — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/DirectoryIteratorException.html): unchecked wrapper and `IOException` cause.
- [DirectoryStream.Filter — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/DirectoryStream.Filter.html): filter allowed to throw `IOException`.
- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `newDirectoryStream`, `list`, `walk`, `find`, `walkFileTree`.
- [Stream — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): resource closure and stream lifecycle.
- [JLS `14.20.3 — Try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): primary and suppressed exceptions.